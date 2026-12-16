# Tracking Data Loss and Duplication During Structural Flattening

## Learning Objectives

After this lesson, learners will be able to:

1. Identify the **grain** (unit of observation) of hierarchical data before and after flattening; never confuse an order, a line item, a discount, and a shipment.
2. Detect **missing elements, lost parent records, duplication due to fan-out/joins, event replay, incorrect casting, accidental NULL drops**, and silent changes when processing JSON/array/map structures.
3. Distinguish **missing attributes**, **JSON `null`**, **empty arrays `[]`**, **`null` elements inside an array**, **arrays containing invalid objects**, and **wrong-type values**, instead of conflating them all into "0 rows".
4. Design **lineage based on element paths and array positions**, parent–child source identifiers, and record versions to trace every flattened row back to its source.
5. Build **cardinality reconciliation and quality metrics**: preserved parents, expected array positions, materialized positions, valid/invalid elements, duplicated groups, and multiplied counts.
6. Use **PostgreSQL JSONB, LATERAL, WITH ORDINALITY, anti-joins, and pre-join aggregations** to separate parent–child relationships without creating unintended Cartesian products.
7. Use **Java 17+** to flatten sample object trees, preserve positions/paths, retain invalid elements as evidence, and report **INCOMPLETE/REVIEW** when correct inference is not possible.
8. Explain the impact of loss/duplication across the six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—and distinguish source duplicates from transformation defects.
9. Design tests, pipeline monitoring, error-record controls, replay/backfill, and release policies based on verifiable **snapshot–rule–run–artifact** lineage.

**Context:** This is an independent lesson in the **Hierarchical Data** chapter of the **DATA_QUALITY** module. Data quality is evaluated across completeness, validity, accuracy, consistency, uniqueness, and timeliness—not merely whether JSON parses cleanly. Learners practice profiling, building rules and metrics, anomaly detection, error-record management, and stream/batch controls using **SQL and Java**. The core focus of this lesson is **proving that flattening does not silently lose or duplicate data units**.

> **Guiding Principle:** Flattening is a **structural transformation**, not a license to alter data meaning. Every transformed row must carry **provenance, grain, structural position, version, and evidence**, and every unconvertible element must be **recorded as a finding or insufficient-evidence state**, never disappearing from the denominator.

## 1. Real-World Scenario: One Order Turns Into Six Rows

Suppose a source emits:

```json
{
  "order_id": "O-100",
  "currency": "VND",
  "items": [
    {
      "sku": "A",
      "quantity": 2,
      "unit_price_minor": 1000,
      "discounts": [
        {"code": "D10", "amount_minor": 100},
        {"code": "LOYALTY", "amount_minor": 50}
      ]
    },
    {
      "sku": "B",
      "quantity": 1,
      "unit_price_minor": 2000,
      "discounts": []
    }
  ],
  "shipments": [
    {"shipment_id": "S-1"},
    {"shipment_id": "S-2"}
  ]
}
```

**Counting by grain:**

| Grain | Correct unit count | Identifying key in example |
| --- | ---: | --- |
| Order | 1 | `order_id=O-100` + source version |
| Line item (item position) | 2 | `O-100/items/0`, `O-100/items/1` |
| Item-level discount | 2 | `O-100/items/0/discounts/0` and `.../1` |
| Shipment | 2 | `O-100/shipments/0`, `O-100/shipments/1` |

Someone writes SQL to build a single `orders_flat` table, using **LEFT JOIN to items**, then independently **LEFT JOIN discounts** and **LEFT JOIN shipments**. Resulting row counts:

```text
Item A: 2 discounts × 2 shipments = 4 rows
Item B: 0 discounts -> one LEFT JOIN placeholder × 2 shipments = 2 rows
Total final joined rows = 6
```

In those six rows, **there are not six real line items**. Taking `SUM(quantity)` on the fanned-out table yields:

```text
Correct quantity at item grain:
  item A 2 + item B 1 = 3

Naive quantity summed after nested + sibling joins:
  item A 2 repeated 4 times = 8
  item B 1 repeated 2 times = 2
  total naive = 10  (wrong)
```

The two discounts on item A are also **doubled by the two shipments**: the correct total discount is `100 + 50 = 150` minor currency units; summing on the joined table yields `(100+50)×2=300`.

What makes this dangerous is that **the query still succeeds, every row looks valid, and no parser error is raised**. Yet quantities, revenue, transaction counts, and uniqueness/consistency metrics can all be wrong.

### 1.1. Data Loss Is the Flip Side of the Problem

A query using `CROSS JOIN jsonb_array_elements(items)` produces **0 item rows** for `items=[]`. If the flattened table is the only downstream source, **the entire parent order can disappear**. If `items` is missing or JSON null and we silently substitute `[]`, "genuinely having no items" gets mixed with **unknown items due to a source error**.

**Two simultaneous failure modes:** (1) **parent loss / missing elements** during explode, filtering, casting, or inner joins; (2) **duplication** when joining multiple sibling arrays, during retries/replays, or when choosing keys that fail to distinguish positions.

### 1.2. Three Questions to Answer Before Writing `flatten`

1. **At what grain is the target table defined?** Orders, order_items, item_discounts, or shipments?
2. **For each source, how many units are expected at that grain?** Derived from an authoritative source structure/snapshot, not from a faulty output table.
3. **How do we trace every row back to its exact source element path?** At minimum, we need parent ID, version, array position/path, and rule/run version.

## 2. Understanding Grain, Cardinality, and Tree Relationships

### 2.1. One Tree Contains Multiple Relationship Types

```mermaid
flowchart TD
    O["Order O-100 (1 parent)"] --> I0["items[0]: A"]
    O --> I1["items[1]: B"]
    O --> S0["shipments[0]: S-1"]
    O --> S1["shipments[1]: S-2"]
    I0 --> D0["discounts[0]: D10"]
    I0 --> D1["discounts[1]: LOYALTY"]
    I1 --> DE["discounts: empty []"]
```

Relationships:

- `order → items`: **1:n** (possibly 0).
- `item → discounts`: **1:m** (possibly 0) and nested **inside that specific item**.
- `order → shipments`: **1:k**, a **sibling** branch to `items`, **not** a child of each individual item.

**Never fabricate a relationship between items and shipments merely because they belong to the same order.** Associating an item with a shipment requires explicit allocation keys/quantities or a genuine business mapping, never a Cartesian product masquerading as a business relationship.

### 2.2. Normalized Tables by Grain

| Target table | Grain | Suggested identifier/key | Must retain |
| --- | --- | --- | --- |
| `orders_parent` | One source order version | `batch_id,source_order_id,source_version_id` | Source document ref, missing/empty/null states |
| `order_item_positions` | One position in `items` array | Parent key + `item_pos_0` | Raw node ref, path, type/validation |
| `item_discount_positions` | One `discounts` position of an item | Parent + item_pos + discount_pos | Parent item line, amount/reason |
| `order_shipment_positions` | One `shipments` position | Parent + shipment_pos | Shipment ref, business mapping if present |
| `dq_findings` | One rule finding by source path | Run + source version + rule + path | Reason code, severity, evidence |

**Why use array position instead of `sku` as the unique key?** The same SKU can appear on two distinct line items due to promotions, prices, or warehouses. Using `DISTINCT sku` drops a real line item. Array positions are only stable **within the same document version**; if the source prepends an element in a new version, all positions shift. Tracking history across versions requires a **source business line ID**, if available and verified reliable, or dedicated mapping/reconciliation.

### 2.3. Expected Count Formula Over Valid Arrays

Given a source with `N` parent records. For parent `p`, `n_items(p)` is the number of positions in the items array **if the items field is actually an array**:

\[
N_{\text{item positions}}
=\sum_{p \in P_{\text{valid-array}}} n_{\text{items}}(p).
\]

However, **this formula does not account for** parents whose `items` is **missing, null, or wrong-type**; they should **not** enter the sum as valid zeros. A separate state breakdown is needed:

```text
parent with valid array      -> count known, including 0
parent with missing items    -> count unknown / policy-defined
parent with JSON null        -> count unknown or explicit N/A only if approved
parent with wrong type       -> invalid source structure
array with null element      -> position exists; item content invalid
```

Rigorous data control requires a **two-layer denominator**: (1) expected parents from the source manifest; (2) expected child positions from structurally trusted arrays, plus **the count of parents with undetermined cardinality**. Never use only layer (2) to report 100% when many parents are malformed.

### 2.4. Parent–Child Keys and Relationship Completeness

For every materialized item row:

```text
parent source version must exist;
item_pos_0 must be within actual source items array;
raw element at that position must match recorded version;
there must not be two materialized rows with same
  (run_id, parent_version, item_pos_0);
even invalid/null array element must have a tracked position.
```

A **FOREIGN KEY** only proves "an item row has a parent in the DB." It **does not prove** that **every item position from the source JSON** has a row in the output. You must reconcile `expected positions vs materialized positions` and run-level coverage.

## 3. Six States to Distinguish Before Flattening

Suppose the contract requires `items` to be an array, which may be empty (`[]`) when an order genuinely has no line items. Cases:

| Payload | Source state | Expectation for item positions table |
| --- | --- | --- |
| `{"items":[{"sku":"A"}]}` | Array with one object | One item position |
| `{"items":[]}` | **Valid empty array** | **0 positions**, but retain **parent row** |
| `{"items":null}` | **Explicit JSON null** | **UNKNOWN/INVALID** if contract requires array; do not replace with [] |
| `{}` | **Missing items attribute** | **MISSING_ATTRIBUTE**, do not infer [] |
| `{"items":{"sku":"A"}}` | **Wrong type: object instead of array** | **WRONG_TYPE**, retain source evidence |
| `{"items":[null,{"sku":"B"}]}` | Array with position 0 as JSON null | **2 positions**, position 0 invalid; do not drop |
| `{"items":[42,{"sku":"B"}]}` | Array with position 0 as scalar | **2 positions**, position 0 invalid |
| `{"items":[{},{"sku":"B"}]}` | Object position missing sku | **2 positions**, validity rule FAILS at position 0 |

### 3.1. Container State vs. Element State

Two-level outcome model:

```text
items_container_state:
  ARRAY_NONEMPTY | ARRAY_EMPTY | MISSING_ATTRIBUTE
  | EXPLICIT_JSON_NULL | WRONG_TYPE

item_position_state:
  VALID | INVALID_ELEMENT_TYPE | MISSING_REQUIRED_FIELD
  | INVALID_NUMERIC_FIELD | REFERENCE_NOT_READY | ...
```

If container `items=[]`, there are no item positions to FAIL on item fields; the parent may still fail a **business rule** requiring at least one item. If `items=null`, we cannot tell whether zero items is valid or the source is missing data without checking the **schema/contract**.

### 3.2. SQL NULL Is Different From JSON null

In PostgreSQL JSONB:

```sql
SELECT
    ('{}'::jsonb ? 'items') AS missing_has_key,
    ('{}'::jsonb -> 'items') IS NULL AS missing_sql_null,
    ('{"items":null}'::jsonb ? 'items') AS json_null_has_key,
    jsonb_typeof('{"items":null}'::jsonb -> 'items')
        AS json_null_type;
```

**Expected:** missing_has_key=false; missing_sql_null=true; json_null_has_key=true; json_null_type='null'. `->>` normally converts both JSON null and missing attributes to SQL NULL in scalar extraction contexts, so **you cannot rely solely on `payload->>'items' IS NULL`** to classify states.

### 3.3. Never Skip Invalid Positions

Example `items:[null,{"sku":"B"}]`: if a mapper does:

```java
// Provenance error if invalid positions are silently dropped.
// items.stream().filter(Objects::nonNull).toList();
```

The result has one item B, but if position 0 is assigned from the filtered sequence, B **shifts position** from 1 to 0. When fixing raw data, a pointer to `items[0]` will point to the wrong element. Always assign the **array ordinal** before validation and retain a **finding** for the null position.

### 3.4. Array Ordering Rules

JSON arrays are ordered; many business sources rely on this order to identify line items or fulfillments. When flattening, record `item_pos_0` and **never assume SQL row order is deterministic** without `ORDER BY`. PostgreSQL `WITH ORDINALITY` starts at **1**; to record a zero-based JSON path, use `ordinality-1`.

**JSON object key order** is not element identity; JSONB may normalize object key order. Never use object property order to build source paths or application checksums.

## 4. Four Commonly Missed Forms of Loss and Duplication

### 4.1. Fan-Out From Joining Sibling Arrays

With `items` having two elements and `shipments` having two elements, joining on `parent_id` without a genuine item↔shipment relationship multiplies row count to **2×2=4**. Joining discounts via LEFT JOIN as well brings the total to **6**, as in Section 1.

**Symptoms:** `COUNT(*)`, `SUM(quantity)`, and `SUM(amount_minor)` inflate; `COUNT(DISTINCT order_id)` remains 1, so a dashboard checking only order counts **will miss the bug**.

### 4.2. Parent Record Loss From Exploding

`CROSS JOIN LATERAL jsonb_array_elements('[]')` returns **0 rows**, which is right at **item grain**, but if the parent table is omitted, no evidence remains that an order with zero items existed. Maintain an independent parent table, or if producing an order-level report, use `LEFT JOIN LATERAL` and **distinguish SQL NULL placeholders from JSON array null elements**.

### 4.3. Element Loss From Filtering/Casting

```sql
-- Anti-pattern: filtering directly for non-null sku makes
-- null/wrong-type/missing-sku positions vanish from the denominator.
WHERE item_elem ->> 'sku' IS NOT NULL
```

If an item lacks `sku`, that is a **validity failure** requiring quarantine and evidence, not a non-existent element. When casting prices with `::numeric` hits malformed text, never swallow exceptions and drop rows. Row-level DQ must record `CAST_ERROR` tied to the exact source path.

### 4.4. Duplication From Retries, Replays, and Insufficient Business Keys

A source event is retried three times after a sink timeout. If the sink lacks an idempotency key and payload/version comparison, it may write three flat item copies with the same source path. Conversely, `SELECT DISTINCT sku` can delete **two genuine line items** that share the same SKU.

**Distinguish three phenomena:**

| Phenomenon | Evidence | Handling |
| --- | --- | --- |
| **Duplicate in raw source** | Two real source positions/versions with same business key | Business DQ uniqueness rule |
| **Duplicate introduced by flatten/join** | Same source version+path appears across multiple output rows | Fan-out / idempotency transform bug |
| **Duplicate delivery attempt** | Same source offset/version redelivered, different attempt IDs | Idempotent processing, retain attempt history |

Never use a blanket `DISTINCT` over all columns to "clean up" all three: it hides duplication bugs, deletes valid source rows, and destroys attempt history.

## 5. End-to-End Control Model

```mermaid
flowchart TD
    A["Authoritative raw source manifest / snapshot"] --> B["Parent envelopes with immutable versions"]
    B --> C["Classify containers: array/empty/missing/null/wrong type"]
    C --> D["Enumerate every array position with original ordinal"]
    D --> E["Validate each node and record findings"]
    D --> F["Flatten child tables at separate grains"]
    E --> G["Expected-vs-output cardinality reconciliation"]
    F --> G
    B --> G
    G --> H{"Missing or duplicated positions?"}
    H -->|"Yes"| I["BLOCK / quarantine / diagnose source or transform"]
    H -->|"No"| J{"Required fields / cross-table checks complete?"}
    J -->|"No"| K["INDETERMINATE / REVIEW with evidence"]
    J -->|"Yes"| L["Approve publish with run/lineage version"]
    I --> M["Correction/backfill -> new snapshot and run"]
    K --> M
    M --> C
```

### 5.1. Minimum Evidence Recorded per Layer

| Layer | Minimum evidence |
| --- | --- |
| **Raw envelope** | Source namespace, parent ID/version, raw object ref, digest provenance, schema version, as-of |
| **Container classification** | JSON path (`$.items`), present flag, type, declared length if array, status |
| **Materialized position** | Parent version, path `$.items[0]`, 0-based ordinal, raw element type/ref |
| **Validation** | Rule ID/version, offending field path, reason code, outcome/attempt |
| **Relationship** | Parent↔child FK, separate sibling arrays, business allocation if present |
| **Reconciliation** | Expected vs captured parent count, expected positions, materialized positions, duplicate positions |
| **Release** | Run ID, policy, blocking/unknown reasons, coverage/quality metrics, authorized release version |

### 5.2. Three Types of "Incompleteness"

1. **Expected parent missing:** The source manifest states 100 order documents, yet only 99 were captured. Flattening those 99 accurately still **loses one parent**.
2. **Position missing:** Raw `items` has 3 positions, yet the output item table has only 2. This is a **transform or filter defect**, unless contract policy excludes it with explicit accounting.
3. **Value invalid:** All 3 position rows exist, yet one element lacks SKU. **Adequate cardinality** does not imply **passing validity/accuracy**; rule findings and disposition decisions are still required.

### 5.3. Never Compute Metrics on Filtered Sets and Report 100% Completeness

Suppose raw has 100 item positions and 10 invalid ones are dropped before computation:

```text
incorrect validity rate = 90 valid / 90 surviving = 100%
correct source-position validity = 90 valid / 100 positions = 90%
lost-position count = 10 (if no evidence rows for dropped positions)
```

If those 10 errors are **materialized as invalid-position evidence**, then `output_valid_items=90` is accurate for the valid-items table, yet **the pipeline must still track 100 source positions and 10 rejected**. A data product may publish **90 valid items** under policy; that is distinct from claiming **raw input is 100% valid**.

## 6. Essential Reconciliation Checks

### 6.1. Counting Parents, Children, and Invalid Positions

Given snapshot `S` and expected parent set `P`:

\[
\mathrm{ParentCoverage}
=\frac{\#\mathrm{CapturedDistinctParentVersions}}
{\#\mathrm{ExpectedDistinctParentVersions}},
\]

\[
\mathrm{PositionCoverage}
=\frac{\#\mathrm{MaterializedDistinctSourcePositions}}
{\sum_{p:\mathrm{itemsArrayValid}}|\mathrm{items}(p)|},
\]

\[
\mathrm{PositionValidity}
=\frac{\#\mathrm{ValidItemPositions}}
{\#\mathrm{KnownItemPositions}}.
\]

**Interpretation condition:** PositionCoverage is meaningful only over **parents with confirmed items arrays**; you must also report **`unknown_container_parent_n`** and **parent coverage**. If parents are missing, never report 100% merely because 4/4 positions from surviving sources materialized.

### 6.2. Verifying Each Source Position Appears Exactly Once

With `output_key=(run_id,source_parent_version,array_path,item_pos_0)`:

```text
expected_occurrences_per_position = 1
actual_occurrences_per_position   = 1
```

If output has 2 rows sharing `source_position`, that is **duplication from transform/retry/join** (unless the table is at another grain, in which case rename it and its metrics). Checks needed:

- **Missing positions:** `expected_source_positions LEFT JOIN output_positions WHERE output IS NULL`.
- **Duplicate positions:** `GROUP BY source_position HAVING COUNT(*)>1`.
- **Unexpected positions:** output positions that do not exist in the source/version.
- **Content drift:** same source position, yet extracted fields differ from the source node/snapshot.

### 6.3. Conservation Without Wrong-Grain `SUM`

There is no single "`COUNT(*)` must match" rule across arbitrary table pairs:

```text
Parent table:             1 row / order version
Item positions:           Σ item_array_length rows
Discount positions:       Σ discount_array_length over each valid item
Shipment positions:       Σ shipment_array_length / order version
Joined presentation:      may be larger due to fanout
```

If the business needs `total_quantity`, **compute it at item grain** first, then join the aggregate to the parent. If it needs `shipment_count`, **aggregate separately at shipment grain**. Never sum amounts or quantities from a joined presentation table that repeats items.

### 6.4. Ratios That Must Stay Separate

| Metric | Numerator | Denominator | Risk if wrong |
| --- | --- | --- | --- |
| `parent_capture_pct` | Captured parent versions | Expected manifest parent versions | Missing entire source records |
| `known_array_parent_pct` | Parents with items array | Captured parent versions | Missing/null/wrong-type |
| `item_position_materialization_pct` | Distinct materialized item positions | Positions from valid arrays | Drop/fan-out |
| `valid_item_position_pct` | Valid item positions | Known item positions | Filtering errors out of denominator |
| `discount_position_materialization_pct` | Distinct discount positions | Valid discount arrays | Lost nested children |
| `duplicate_source_position_n` | Positions with >1 output row | Avoid ratio unless defined | Transform duplicates |
| `unexpected_output_position_n` | Output rows absent from source | Total output positions/rows per policy | Phantom/incorrect version |

**With a zero denominator:** Do not default to 100%. If there are no items because all parents legitimately have `items=[]`, `item_position_materialization_pct` is **N/A (zero expected positions)**; parent completeness and empty-array evidence must still exist. If expected positions are **unknown** due to missing/null/wrong-type, the outcome must be **INDETERMINATE/INVALID_SOURCE**, never converted into valid empty.

## 7. PostgreSQL: Creating Source Data and Expected Manifest

The SQL examples in the hands-on sections use **PostgreSQL JSONB**. They are educational models, not a full production ingestion system. Specifically:

- `raw_doc` here is an **already-parsed JSONB value**; it may have lost certain **byte-level** traits of the raw JSON (whitespace, object key order, or duplicate object keys). To verify raw-byte fidelity, store **immutable raw bytes/source refs** separately, use a parser with an explicit duplicate-key policy, and compute digests over that exact committed representation.
- `run_id` belongs to an evaluation run; when source corrections or rule updates occur, create a **new run**. Never mutate finalized history.
- `source_order_id` is the **authoritative source envelope key**, which does not guarantee `raw_doc->>'order_id'` is always valid. Check that they match; if not, raise a mismatch instead of silently overwriting IDs.

### 7.1. An Evaluation Run and Independent Parent Manifest

```sql
CREATE TABLE dq_hier_runs (
    run_id               TEXT PRIMARY KEY,
    batch_id             TEXT NOT NULL,
    source_manifest_ref  TEXT NOT NULL,
    source_manifest_state TEXT NOT NULL
        CHECK (source_manifest_state IN (
            'DRAFT', 'FINALIZED', 'REVOKED'
        )),
    schema_version       TEXT NOT NULL,
    flatten_rule_version TEXT NOT NULL,
    evaluation_as_of     TIMESTAMPTZ NOT NULL,
    run_state            TEXT NOT NULL
        CHECK (run_state IN (
            'CREATED', 'RUNNING', 'FINALIZED',
            'FAILED', 'REVOKED'
        )),
    finalized_at         TIMESTAMPTZ
);

CREATE TABLE dq_hier_expected_parents (
    run_id               TEXT NOT NULL
        REFERENCES dq_hier_runs(run_id),
    source_order_id      TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    expected_ref         TEXT NOT NULL,
    PRIMARY KEY (
        run_id, source_order_id, source_version_id
    )
);

CREATE TABLE dq_hier_raw_documents (
    run_id               TEXT NOT NULL
        REFERENCES dq_hier_runs(run_id),
    source_order_id      TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    raw_doc              JSONB NOT NULL
        CHECK (jsonb_typeof(raw_doc) = 'object'),
    source_raw_ref       TEXT NOT NULL,
    ingested_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, source_order_id, source_version_id
    )
);
```

**Why does the raw table not enforce a mandatory FK to `dq_hier_expected_parents`?** We also need to detect **unexpected source envelopes** (present in raw, absent from manifest). Blocking unmanifested sources with an FK can be a valid production design, provided anomalies are routed to a **quarantine/arrival ledger** so unmanifested files or parents are never hidden.

### 7.2. Six-Order Fixture With Both Valid and Invalid Arrays

```sql
INSERT INTO dq_hier_runs (
    run_id, batch_id, source_manifest_ref,
    source_manifest_state, schema_version,
    flatten_rule_version, evaluation_as_of,
    run_state, finalized_at
) VALUES (
    'H1', 'orders-20261209',
    'restricted:manifest/orders-20261209-v1',
    'FINALIZED', 'orders-json-v2',
    'flatten-v3',
    TIMESTAMPTZ '2026-12-10 00:00:00+00',
    'FINALIZED',
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
);

INSERT INTO dq_hier_expected_parents (
    run_id, source_order_id,
    source_version_id, expected_ref
)
SELECT 'H1', source_order_id, 'V1',
       'restricted:manifest/H1/' || source_order_id
FROM (VALUES
    ('O-100'), ('O-101'), ('O-102'),
    ('O-103'), ('O-104'), ('O-105')
) AS expected(source_order_id);

INSERT INTO dq_hier_raw_documents (
    run_id, source_order_id, source_version_id,
    raw_doc, source_raw_ref, ingested_at
) VALUES
(
    'H1','O-100','V1',
    '{
      "order_id":"O-100",
      "currency":"VND",
      "items":[
        {
          "sku":"A","quantity":2,
          "unit_price_minor":1000,
          "discounts":[
            {"code":"D10","amount_minor":100},
            {"code":"LOYALTY","amount_minor":50}
          ]
        },
        {
          "sku":"B","quantity":1,
          "unit_price_minor":2000,
          "discounts":[]
        }
      ],
      "shipments":[
        {"shipment_id":"S-1"},
        {"shipment_id":"S-2"}
      ]
    }'::jsonb,
    'restricted:raw/H1/O-100/V1',
    TIMESTAMPTZ '2026-12-10 00:00:10+00'
),
(
    'H1','O-101','V1',
    '{
      "order_id":"O-101",
      "currency":"VND",
      "items":[],
      "shipments":[]
    }'::jsonb,
    'restricted:raw/H1/O-101/V1',
    TIMESTAMPTZ '2026-12-10 00:00:11+00'
),
(
    'H1','O-102','V1',
    '{
      "order_id":"O-102",
      "currency":"VND",
      "items":null,
      "shipments":[{"shipment_id":"S-3"}]
    }'::jsonb,
    'restricted:raw/H1/O-102/V1',
    TIMESTAMPTZ '2026-12-10 00:00:12+00'
),
(
    'H1','O-103','V1',
    '{
      "order_id":"O-103",
      "currency":"VND",
      "shipments":[]
    }'::jsonb,
    'restricted:raw/H1/O-103/V1',
    TIMESTAMPTZ '2026-12-10 00:00:13+00'
),
(
    'H1','O-104','V1',
    '{
      "order_id":"O-104",
      "currency":"VND",
      "items":[
        {
          "sku":"C","quantity":1,
          "unit_price_minor":3000,
          "discounts":null
        },
        null
      ],
      "shipments":[]
    }'::jsonb,
    'restricted:raw/H1/O-104/V1',
    TIMESTAMPTZ '2026-12-10 00:00:14+00'
),
(
    'H1','O-105','V1',
    '{
      "order_id":"O-105",
      "currency":"VND",
      "items":{"sku":"D","quantity":1},
      "shipments":[]
    }'::jsonb,
    'restricted:raw/H1/O-105/V1',
    TIMESTAMPTZ '2026-12-10 00:00:15+00'
);
```

**Intentional test cases in the fixture:**

| Parent | `items` | Known item positions | `shipments` |
| --- | --- | ---: | --- |
| O-100 | Array of 2 valid items | 2 | Array of 2 shipments |
| O-101 | Empty array `[]` | 0 | Empty array |
| O-102 | JSON null | **Unknown**, not 0 | Array of 1 shipment |
| O-103 | Missing attribute | **Unknown** | Empty array |
| O-104 | Array of 2 positions: C and JSON null | 2, including 1 invalid element | Empty array |
| O-105 | Object instead of array | **Unknown/wrong-type** | Empty array |

At **parent grain**, there are **6 expected and 6 captured**. For **items containers that are actually arrays**, there are **4 expected item positions** total (2+0+2), consisting of **3 valid object items** and **1 invalid null array element**. **The remaining three parents** (O-102/O-103/O-105) **lack reliable items cardinality**.

### 7.3. Checking That Expected Parents Are Not Lost

```sql
SELECT
    e.source_order_id,
    e.source_version_id,
    e.expected_ref
FROM dq_hier_expected_parents AS e
LEFT JOIN dq_hier_raw_documents AS r
  ON r.run_id = e.run_id
 AND r.source_order_id = e.source_order_id
 AND r.source_version_id = e.source_version_id
WHERE e.run_id = 'H1'
  AND r.source_order_id IS NULL
ORDER BY e.source_order_id;
```

**Expected:** no rows. If a raw row is omitted (in a **separate test fixture**, never modifying a finalized run), the query must surface the missing parent. **Capturing all 6 parents in the dataset does not prove an incomplete manifest is valid**; the manifest itself must be verified against an authoritative source registry, calendar, or commitment.

### 7.4. Detecting Present-but-Unexpected Parents

```sql
SELECT
    r.source_order_id, r.source_version_id,
    r.source_raw_ref
FROM dq_hier_raw_documents AS r
LEFT JOIN dq_hier_expected_parents AS e
  ON e.run_id = r.run_id
 AND e.source_order_id = r.source_order_id
 AND e.source_version_id = r.source_version_id
WHERE r.run_id = 'H1'
  AND e.source_order_id IS NULL
ORDER BY r.source_order_id;
```

**Fixture expectation:** 0 rows. Never silently append unmanifested parents into the main result and rewrite expected counts to match actuals; investigate source/period/tenant drift or wrong manifest versions.

## 8. PostgreSQL: Structural Profiling Before Exploding Children

### 8.1. Classifying Containers Directly From Raw

```sql
CREATE VIEW dq_hier_container_profile AS
SELECT
    r.run_id, r.source_order_id,
    r.source_version_id, r.source_raw_ref,
    CASE
        WHEN NOT (r.raw_doc ? 'items')
            THEN 'MISSING_ATTRIBUTE'
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'null'
            THEN 'EXPLICIT_JSON_NULL'
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'array'
         AND jsonb_array_length(r.raw_doc -> 'items') = 0
            THEN 'ARRAY_EMPTY'
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'array'
            THEN 'ARRAY_NONEMPTY'
        ELSE 'WRONG_TYPE'
    END AS items_state,
    CASE
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'array'
            THEN jsonb_array_length(r.raw_doc -> 'items')
        ELSE NULL
    END AS expected_item_positions,
    CASE
        WHEN NOT (r.raw_doc ? 'shipments')
            THEN 'MISSING_ATTRIBUTE'
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'null'
            THEN 'EXPLICIT_JSON_NULL'
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'array'
         AND jsonb_array_length(r.raw_doc -> 'shipments') = 0
            THEN 'ARRAY_EMPTY'
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'array'
            THEN 'ARRAY_NONEMPTY'
        ELSE 'WRONG_TYPE'
    END AS shipments_state,
    CASE
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'array'
            THEN jsonb_array_length(r.raw_doc -> 'shipments')
        ELSE NULL
    END AS expected_shipment_positions,
    CASE
        WHEN NULLIF(BTRIM(r.raw_doc ->> 'order_id'),'')
             IS NULL
            THEN 'MISSING_ORDER_ID'
        WHEN r.raw_doc ->> 'order_id' <> r.source_order_id
            THEN 'ORDER_ID_MISMATCH'
        ELSE 'ORDER_ID_MATCH'
    END AS parent_identity_state
FROM dq_hier_raw_documents AS r;
```

**Core point:** `expected_item_positions=NULL` means **no valid expected count exists yet** (items missing/null/wrong-type); `expected_item_positions=0` means **verified empty array**. Never apply `COALESCE(expected_item_positions,0)` and claim parents with missing arrays are valid.

### 8.2. Inspecting States and Expected Element Counts

```sql
SELECT
    source_order_id, items_state,
    expected_item_positions,
    shipments_state, expected_shipment_positions,
    parent_identity_state
FROM dq_hier_container_profile
WHERE run_id = 'H1'
ORDER BY source_order_id;
```

**Expected:**

| Parent | items_state | Expected items | shipments_state | Expected shipments |
| --- | --- | ---: | --- | ---: |
| O-100 | ARRAY_NONEMPTY | 2 | ARRAY_NONEMPTY | 2 |
| O-101 | ARRAY_EMPTY | 0 | ARRAY_EMPTY | 0 |
| O-102 | EXPLICIT_JSON_NULL | NULL | ARRAY_NONEMPTY | 1 |
| O-103 | MISSING_ATTRIBUTE | NULL | ARRAY_EMPTY | 0 |
| O-104 | ARRAY_NONEMPTY | 2 | ARRAY_EMPTY | 0 |
| O-105 | WRONG_TYPE | NULL | ARRAY_EMPTY | 0 |

Total known item positions **4**, total known shipment positions **3**. Yet **6 parents** remain preserved, and **3 parents** have items containers violating the contract. Those are **structural errors or missing source data**, **not** orders containing 0 items.

### 8.3. Aggregating Container Types

```sql
SELECT
    items_state,
    COUNT(*) AS parent_n,
    SUM(expected_item_positions) AS known_item_positions
FROM dq_hier_container_profile
WHERE run_id = 'H1'
GROUP BY items_state
ORDER BY items_state;
```

**Expected:** `ARRAY_NONEMPTY` 2 parents, 4 item positions; `ARRAY_EMPTY` 1 parent, 0 positions; `EXPLICIT_JSON_NULL` 1, `MISSING_ATTRIBUTE` 1, `WRONG_TYPE` 1, with `known_item_positions=NULL` on the latter groups because counts are unknown.

### 8.4. Identifying Containers Without Known Expectations

```sql
SELECT
    source_order_id, source_version_id,
    items_state, source_raw_ref
FROM dq_hier_container_profile
WHERE run_id = 'H1'
  AND items_state NOT IN (
      'ARRAY_NONEMPTY', 'ARRAY_EMPTY'
  )
ORDER BY source_order_id;
```

**Expected:** O-102, O-103, O-105. Never fabricate synthetic item records with `item_pos=0` to replace an unknown array. A review/correction policy may decide a NULL field maps to `NOT_APPLICABLE` with evidence under a specific schema; that must be an **explicit documented policy**, never the default.

## 9. PostgreSQL: Extracting Every Item Position Using LATERAL and Ordinality

First extract **every element of array-typed containers** without filtering by field validity:

```sql
CREATE VIEW dq_hier_item_positions AS
SELECT
    r.run_id,
    r.source_order_id,
    r.source_version_id,
    r.source_raw_ref,
    (i.ordinal_1 - 1)::bigint AS item_pos_0,
    format('$.items[%s]', i.ordinal_1 - 1)
        AS source_json_path,
    i.item_node,
    jsonb_typeof(i.item_node) AS item_node_type
FROM dq_hier_raw_documents AS r
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'array'
            THEN r.raw_doc -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS i(item_node, ordinal_1);
```

**Explaining `CASE`:** We avoid calling `jsonb_array_elements` on JSON null, objects, or SQL NULL because array expansion does not apply to those values. **However**, substituting an empty array for non-arrays is **only a technical guard inside the positions view**—it does **not** turn missing/null/wrong-type containers into valid empty arrays: `dq_hier_container_profile` **must be evaluated alongside it**.

### 9.1. Inspecting Output, Including Null Elements

```sql
SELECT
    source_order_id,
    item_pos_0,
    source_json_path,
    item_node_type,
    item_node ->> 'sku' AS sku_candidate
FROM dq_hier_item_positions
WHERE run_id = 'H1'
ORDER BY source_order_id, item_pos_0;
```

**Expected four rows:**

| Parent | item_pos_0 | Path | Node type | SKU candidate |
| --- | ---: | --- | --- | --- |
| O-100 | 0 | `$.items[0]` | object | A |
| O-100 | 1 | `$.items[1]` | object | B |
| O-104 | 0 | `$.items[0]` | object | C |
| O-104 | 1 | `$.items[1]` | null | NULL |

These are the **4 positions** from validly typed arrays; they are **not** 4 valid business items. The last row must be preserved in the **source-position and finding ledger**, even though it does not enter the valid business-items table.

### 9.2. Avoiding Casts That Fail Queries or Silently Drop Rows

For an illustrative extraction under an **integer minor units** contract, do not blindly coerce `"12.5"` or `"free"` into numbers:

```sql
CREATE VIEW dq_hier_item_validated AS
WITH parsed AS (
    SELECT
        p.*,
        NULLIF(BTRIM(p.item_node ->> 'sku'),'')
            AS sku_value,
        CASE
            WHEN jsonb_typeof(p.item_node -> 'quantity') = 'number'
             AND (p.item_node ->> 'quantity')
                 ~ '^[0-9]{1,12}$'
            THEN (p.item_node ->> 'quantity')::bigint
            ELSE NULL
        END AS quantity_value,
        CASE
            WHEN jsonb_typeof(p.item_node -> 'unit_price_minor')
                 = 'number'
             AND (p.item_node ->> 'unit_price_minor')
                 ~ '^[0-9]{1,12}$'
            THEN (p.item_node ->> 'unit_price_minor')::bigint
            ELSE NULL
        END AS unit_price_minor_value
    FROM dq_hier_item_positions AS p
)
SELECT
    run_id, source_order_id, source_version_id,
    source_raw_ref, item_pos_0, source_json_path,
    item_node_type, item_node,
    sku_value, quantity_value, unit_price_minor_value,
    CASE
        WHEN item_node_type <> 'object'
            THEN 'INVALID_ELEMENT_TYPE'
        WHEN sku_value IS NULL
            THEN 'MISSING_OR_EMPTY_SKU'
        WHEN quantity_value IS NULL
          OR quantity_value <= 0
            THEN 'INVALID_QUANTITY'
        WHEN unit_price_minor_value IS NULL
            THEN 'INVALID_UNIT_PRICE_MINOR'
        ELSE 'VALID'
    END AS item_state
FROM parsed;
```

**Why is this cast safe?** `CASE` only casts digit strings of up to 12 characters to `bigint`; text, negative numbers, decimals, or objects are treated as **failing the illustrative contract** and mapped to an error status. Other monetary contracts may permit negative numbers, decimal scales, or zero prices; author matching rule versions accordingly. Do not treat exercise thresholds as universal rules.

### 9.3. Querying Valid/Invalid While Preserving the Denominator

```sql
SELECT
    source_order_id, item_pos_0, source_json_path,
    sku_value, quantity_value, unit_price_minor_value,
    item_state
FROM dq_hier_item_validated
WHERE run_id = 'H1'
ORDER BY source_order_id, item_pos_0;
```

**Expected:** A, B, and C are `VALID`; O-104/`items[1]` has `INVALID_ELEMENT_TYPE`. If a `valid_items` table is created with `WHERE item_state='VALID'`, it legitimately holds **3 rows**, yet the **positions and findings tables** must retain **4 rows**. The validity rate over known source positions is **3/4=75%**, not **3/3=100%**.

### 9.4. Never Use SKU to "Deduplicate" Positions

```sql
-- Key check by source position.
SELECT
    run_id, source_order_id,
    source_version_id, item_pos_0,
    COUNT(*) AS position_n
FROM dq_hier_item_validated
GROUP BY
    run_id, source_order_id,
    source_version_id, item_pos_0
HAVING COUNT(*) > 1;
```

**Expected:** 0 rows because each array element is emitted once. However, if another pipeline joins shipments before writing to staging, the same position may appear in multiple rows; always check directly on **staging/target** rather than using this source view to declare the output clean.

## 10. PostgreSQL: Nested Discounts and Sibling Shipments Must Keep Separate Grains

### 10.1. Discount Container States Per Item

An item object may have `discounts=[]`, `discounts=null`, a missing field, or wrong-type discounts. Never attribute a similarly named discount object from item B to item A; preserve the **parent item position**.

```sql
CREATE VIEW dq_hier_discount_container_profile AS
SELECT
    i.run_id,
    i.source_order_id,
    i.source_version_id,
    i.item_pos_0,
    i.source_json_path AS item_source_path,
    CASE
        WHEN i.item_node_type <> 'object'
            THEN 'PARENT_ITEM_NOT_OBJECT'
        WHEN NOT (i.item_node ? 'discounts')
            THEN 'MISSING_ATTRIBUTE'
        WHEN jsonb_typeof(i.item_node -> 'discounts') = 'null'
            THEN 'EXPLICIT_JSON_NULL'
        WHEN jsonb_typeof(i.item_node -> 'discounts') = 'array'
         AND jsonb_array_length(i.item_node -> 'discounts') = 0
            THEN 'ARRAY_EMPTY'
        WHEN jsonb_typeof(i.item_node -> 'discounts') = 'array'
            THEN 'ARRAY_NONEMPTY'
        ELSE 'WRONG_TYPE'
    END AS discounts_state,
    CASE
        WHEN jsonb_typeof(i.item_node -> 'discounts') = 'array'
            THEN jsonb_array_length(i.item_node -> 'discounts')
        ELSE NULL
    END AS expected_discount_positions
FROM dq_hier_item_positions AS i;
```

**Expected:**

| Parent/item path | discounts_state | Expected positions |
| --- | --- | ---: |
| O-100/`items[0]` | ARRAY_NONEMPTY | 2 |
| O-100/`items[1]` | ARRAY_EMPTY | 0 |
| O-104/`items[0]` | EXPLICIT_JSON_NULL | NULL |
| O-104/`items[1]` | PARENT_ITEM_NOT_OBJECT | NULL |

A business policy may allow `discounts=null` to mean "no discount applied." Yet that is a **rule requiring formal approval and a schema version**; if the current contract expects an array, record **UNKNOWN/INVALID** rather than replacing it with 0 without justification.

### 10.2. Preserving Discount Positions

```sql
CREATE VIEW dq_hier_discount_positions AS
SELECT
    i.run_id,
    i.source_order_id,
    i.source_version_id,
    i.item_pos_0,
    (d.discount_ord_1 - 1)::bigint AS discount_pos_0,
    format(
        '$.items[%s].discounts[%s]',
        i.item_pos_0, d.discount_ord_1 - 1
    ) AS source_json_path,
    d.discount_node,
    jsonb_typeof(d.discount_node) AS discount_node_type,
    NULLIF(BTRIM(d.discount_node ->> 'code'),'')
        AS discount_code,
    CASE
        WHEN jsonb_typeof(
            d.discount_node -> 'amount_minor'
        ) = 'number'
         AND (d.discount_node ->> 'amount_minor')
             ~ '^[0-9]{1,12}$'
        THEN (d.discount_node ->> 'amount_minor')::bigint
        ELSE NULL
    END AS amount_minor
FROM dq_hier_item_positions AS i
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(
            i.item_node -> 'discounts'
        ) = 'array'
            THEN i.item_node -> 'discounts'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS d(discount_node, discount_ord_1);
```

**Expected:** 2 rows, both belonging to O-100/`items[0]`, with `amount_minor` values 100 and 50. Confirming valid discount objects requires rules checking `discount_node_type='object'`, code, currency unit, and amount; this view **retains every position** without dropping any.

### 10.3. Shipments Are an Independent Order Branch

```sql
CREATE VIEW dq_hier_shipment_positions AS
SELECT
    r.run_id,
    r.source_order_id,
    r.source_version_id,
    (s.shipment_ord_1 - 1)::bigint AS shipment_pos_0,
    format('$.shipments[%s]', s.shipment_ord_1 - 1)
        AS source_json_path,
    s.shipment_node,
    jsonb_typeof(s.shipment_node) AS shipment_node_type,
    NULLIF(BTRIM(s.shipment_node ->> 'shipment_id'),'')
        AS shipment_id
FROM dq_hier_raw_documents AS r
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'array'
            THEN r.raw_doc -> 'shipments'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS s(shipment_node, shipment_ord_1);
```

**Expected:** three rows: O-100 has S-1/S-2, O-102 has S-3. **Valid shipments do not prove items are valid** on O-102; they are two separate containers.

### 10.4. SQL Anti-Pattern: Joining Multiple Arrays Then Aggregating Directly

For O-100:

```sql
SELECT
    i.source_order_id,
    COUNT(*) AS joined_row_n,
    SUM(v.quantity_value) AS wrong_total_quantity,
    SUM(d.amount_minor) AS wrong_total_discount_minor
FROM dq_hier_item_positions AS i
JOIN dq_hier_item_validated AS v
  ON v.run_id = i.run_id
 AND v.source_order_id = i.source_order_id
 AND v.source_version_id = i.source_version_id
 AND v.item_pos_0 = i.item_pos_0
LEFT JOIN dq_hier_discount_positions AS d
  ON d.run_id = i.run_id
 AND d.source_order_id = i.source_order_id
 AND d.source_version_id = i.source_version_id
 AND d.item_pos_0 = i.item_pos_0
LEFT JOIN dq_hier_shipment_positions AS s
  ON s.run_id = i.run_id
 AND s.source_order_id = i.source_order_id
 AND s.source_version_id = i.source_version_id
WHERE i.run_id = 'H1'
  AND i.source_order_id = 'O-100'
GROUP BY i.source_order_id;
```

**Expected:** `joined_row_n=6`, `wrong_total_quantity=10`, `wrong_total_discount_minor=300`, whereas the source has **2 item positions**, **quantity=3**, **discount=150**. Item B with no discount becomes a **SQL NULL placeholder** in the LEFT JOIN; thus `SUM(d.amount_minor)` adds nothing on B's rows, yet item B **is still multiplied by two shipments**.

### 10.5. Correct SQL: Aggregate Each Branch at Its Own Grain Before Joining

```sql
WITH item_totals AS (
    SELECT
        run_id, source_order_id, source_version_id,
        COUNT(*) AS item_position_n,
        COUNT(*) FILTER (
            WHERE item_state = 'VALID'
        ) AS valid_item_n,
        SUM(quantity_value) FILTER (
            WHERE item_state = 'VALID'
        ) AS valid_total_quantity
    FROM dq_hier_item_validated
    GROUP BY
        run_id, source_order_id, source_version_id
),
discount_totals AS (
    SELECT
        run_id, source_order_id, source_version_id,
        COUNT(*) AS discount_position_n,
        SUM(amount_minor) AS known_discount_minor
    FROM dq_hier_discount_positions
    GROUP BY
        run_id, source_order_id, source_version_id
),
shipment_totals AS (
    SELECT
        run_id, source_order_id, source_version_id,
        COUNT(*) AS shipment_position_n
    FROM dq_hier_shipment_positions
    GROUP BY
        run_id, source_order_id, source_version_id
)
SELECT
    p.source_order_id,
    p.items_state,
    p.expected_item_positions,
    COALESCE(i.item_position_n, 0)
        AS observed_item_position_n,
    COALESCE(i.valid_item_n, 0)
        AS valid_item_n,
    i.valid_total_quantity,
    COALESCE(d.discount_position_n, 0)
        AS known_discount_position_n,
    d.known_discount_minor,
    COALESCE(s.shipment_position_n, 0)
        AS observed_shipment_position_n
FROM dq_hier_container_profile AS p
LEFT JOIN item_totals AS i
  ON i.run_id = p.run_id
 AND i.source_order_id = p.source_order_id
 AND i.source_version_id = p.source_version_id
LEFT JOIN discount_totals AS d
  ON d.run_id = p.run_id
 AND d.source_order_id = p.source_order_id
 AND d.source_version_id = p.source_version_id
LEFT JOIN shipment_totals AS s
  ON s.run_id = p.run_id
 AND s.source_order_id = p.source_order_id
 AND s.source_version_id = p.source_version_id
WHERE p.run_id = 'H1'
ORDER BY p.source_order_id;
```

For **O-100**, `item_position_n=2`, `valid_item_n=2`, `valid_total_quantity=3`, `known_discount_position_n=2`, `known_discount_minor=150`, `shipment_position_n=2`—no multiplication. The query returns **one row per parent**.

**Boundary note:** `COALESCE(i.item_position_n,0)` here means only **no item-position rows came from the view**, **not** that `items_state` is valid. Display **`items_state` and `expected_item_positions`** alongside it so O-102/O-103/O-105 are not misread as having 0 valid items. `known_discount_minor=NULL` can mean either no discount rows or no measured amounts depending on the contract; never use it to conclude all discounts are 0 when parent/item containers remain unverified.

### 10.6. If Items Truly Need to Be Paired With Shipments

Suppose the business specifies a quantity allocation table per shipment and item:

```text
shipment_line_allocation:
  source_order_version
  shipment_position
  item_position
  allocated_quantity
```

This must be a **dedicated business relationship**, with FKs, checks, and per-item allocation sum validation. Never use `JOIN ON order_id` between items and shipments to fake an allocation absent from the source.

## 11. PostgreSQL: Exposing Loss and Duplication Even When Row Totals Match

A defect that often slips past naive checks is **losing one position while duplicating another**: the total row count still equals the expected count.

### 11.1. Staging Table Recording Attempt-Level Emissions

```sql
CREATE TABLE dq_hier_item_emissions (
    emission_id          TEXT PRIMARY KEY,
    run_id               TEXT NOT NULL,
    source_order_id      TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    item_pos_0           BIGINT NOT NULL
        CHECK (item_pos_0 >= 0),
    source_json_path     TEXT NOT NULL,
    source_raw_ref       TEXT NOT NULL,
    item_state           TEXT NOT NULL,
    sku_value            TEXT,
    quantity_value       BIGINT,
    transform_attempt_id TEXT NOT NULL,
    evidence_ref         TEXT NOT NULL
);
```

**Why does staging not yet have UNIQUE on source position?** To **observe and prove duplicate emissions across multiple attempts**. The final target table should enforce a unique key `(run_id,source_order_id,source_version_id,item_pos_0)` with conflict detection; never silently overwrite or drop. If multiple attempts must coexist in staging, `emission_id/attempt_id` must identify the exact source event and rule version.

### 11.2. Creating a One-Missing, One-Duplicated Defect Fixture

```sql
INSERT INTO dq_hier_item_emissions (
    emission_id, run_id, source_order_id,
    source_version_id, item_pos_0,
    source_json_path, source_raw_ref,
    item_state, sku_value, quantity_value,
    transform_attempt_id, evidence_ref
)
SELECT
    'EM-' || source_order_id || '-' || item_pos_0::text,
    run_id, source_order_id, source_version_id,
    item_pos_0, source_json_path, source_raw_ref,
    item_state, sku_value, quantity_value,
    'attempt-A1',
    'restricted:emissions/H1/' ||
        source_order_id || '/' || item_pos_0::text
FROM dq_hier_item_validated
WHERE run_id = 'H1'
  AND NOT (
      source_order_id = 'O-104'
      AND item_pos_0 = 1
  );

-- Intentionally re-emit position O-100/items[0] in attempt A2.
INSERT INTO dq_hier_item_emissions (
    emission_id, run_id, source_order_id,
    source_version_id, item_pos_0,
    source_json_path, source_raw_ref,
    item_state, sku_value, quantity_value,
    transform_attempt_id, evidence_ref
)
SELECT
    'EM-RETRY-O-100-0',
    run_id, source_order_id, source_version_id,
    item_pos_0, source_json_path, source_raw_ref,
    item_state, sku_value, quantity_value,
    'attempt-A2',
    'restricted:emissions/H1/O-100/0/retry-A2'
FROM dq_hier_item_validated
WHERE run_id = 'H1'
  AND source_order_id = 'O-100'
  AND item_pos_0 = 0;
```

**Expected staging:** 4 rows—2 rows for O-100/pos0, 1 row for O-100/pos1, 1 row for O-104/pos0, and **0 rows for O-104/pos1**. The staging row count equals the **4 known positions**, yet only **3 distinct positions** exist—**one missing and one duplicated**.

### 11.3. Total Counts Alone Are Insufficient to Detect This

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_hier_item_positions
     WHERE run_id = 'H1') AS source_positions_n,
    (SELECT COUNT(*)
     FROM dq_hier_item_emissions
     WHERE run_id = 'H1') AS emission_rows_n,
    (SELECT COUNT(*)
     FROM (
         SELECT DISTINCT
             run_id, source_order_id,
             source_version_id, item_pos_0
         FROM dq_hier_item_emissions
         WHERE run_id = 'H1'
     ) AS distinct_positions
    ) AS distinct_emitted_positions_n;
```

**Expected:** source positions=4, emission rows=4, **distinct emitted positions=3**. Thus the invariant `COUNT(source_positions)=COUNT(output_rows)` gives a **false pass**.

### 11.4. Anti-Join to Find Every Missing Position

```sql
SELECT
    s.run_id,
    s.source_order_id,
    s.source_version_id,
    s.item_pos_0,
    s.source_json_path,
    s.item_node_type
FROM dq_hier_item_positions AS s
LEFT JOIN dq_hier_item_emissions AS o
  ON o.run_id = s.run_id
 AND o.source_order_id = s.source_order_id
 AND o.source_version_id = s.source_version_id
 AND o.item_pos_0 = s.item_pos_0
WHERE s.run_id = 'H1'
  AND o.emission_id IS NULL
ORDER BY s.source_order_id, s.item_pos_0;
```

**Expected:** O-104/`items[1]`—the JSON null position was silently dropped. Even if it cannot yield a valid business item, it **must still have source-position evidence or a finding**.

### 11.5. Group-By to Find Repeatedly Emitted Positions

```sql
SELECT
    run_id, source_order_id, source_version_id,
    item_pos_0, COUNT(*) AS output_rows_for_position,
    ARRAY_AGG(
        transform_attempt_id ORDER BY emission_id
    ) AS attempts
FROM dq_hier_item_emissions
WHERE run_id = 'H1'
GROUP BY
    run_id, source_order_id,
    source_version_id, item_pos_0
HAVING COUNT(*) > 1
ORDER BY source_order_id, item_pos_0;
```

**Expected:** O-100/pos0 has 2 rows from `attempt-A1` and `attempt-A2`. That is a **duplicate emission**, not two items A at the same source position. Do not simply delete one staging row and call the audit complete; preserve attempts/evidence and resolve idempotent replay per policy.

### 11.6. Detecting "Phantom" Positions Absent From Raw

```sql
SELECT
    o.emission_id,
    o.source_order_id,
    o.source_version_id,
    o.item_pos_0,
    o.source_json_path
FROM dq_hier_item_emissions AS o
LEFT JOIN dq_hier_item_positions AS s
  ON s.run_id = o.run_id
 AND s.source_order_id = o.source_order_id
 AND s.source_version_id = o.source_version_id
 AND s.item_pos_0 = o.item_pos_0
WHERE o.run_id = 'H1'
  AND s.item_pos_0 IS NULL
ORDER BY o.emission_id;
```

**Expected:** 0 rows in the fixture. If a worker generates `O-100/items[9]` or uses the wrong version, the query detects an **unexpected output position**. Production also needs raw content/value fingerprint verification: a row at the **right position** with corrupted extracted values is still a transform bug.

### 11.7. Business Aggregate Skew Caused by Duplication

```sql
SELECT
    (SELECT SUM(quantity_value)
     FROM dq_hier_item_validated
     WHERE run_id='H1'
       AND item_state='VALID')
       AS source_valid_quantity,
    (SELECT SUM(quantity_value)
     FROM dq_hier_item_emissions
     WHERE run_id='H1'
       AND item_state='VALID')
       AS staged_valid_quantity;
```

**Expected:** `source_valid_quantity=4` (A=2, B=1, C=1); `staged_valid_quantity=6` (A is repeated once). Meanwhile, O-104's JSON null source position is lost. **Simultaneous loss and duplication can keep the total row count exact while corrupting aggregates.**

## 12. PostgreSQL: Per-Parent Reconciliation, Not Just Batch Totals

### 12.1. Combining Expected Containers With Output Positions

```sql
WITH output_by_parent AS (
    SELECT
        run_id, source_order_id, source_version_id,
        COUNT(*) AS emission_n,
        COUNT(DISTINCT item_pos_0)
            AS distinct_emission_pos_n
    FROM dq_hier_item_emissions
    WHERE run_id = 'H1'
    GROUP BY
        run_id, source_order_id, source_version_id
)
SELECT
    p.source_order_id,
    p.items_state,
    p.expected_item_positions,
    COALESCE(o.emission_n,0) AS emission_n,
    COALESCE(o.distinct_emission_pos_n,0)
        AS distinct_emission_pos_n,
    CASE
        WHEN p.expected_item_positions IS NULL
            THEN 'SOURCE_CARDINALITY_UNKNOWN'
        WHEN COALESCE(o.distinct_emission_pos_n,0)
             < p.expected_item_positions
            THEN 'MISSING_SOURCE_POSITIONS'
        WHEN COALESCE(o.distinct_emission_pos_n,0)
             > p.expected_item_positions
            THEN 'UNEXPECTED_OR_DUPLICATED_POSITIONS'
        WHEN COALESCE(o.emission_n,0)
             <> COALESCE(o.distinct_emission_pos_n,0)
            THEN 'DUPLICATED_SOURCE_POSITIONS'
        ELSE 'CARDINALITY_COUNTS_MATCH'
    END AS preliminary_state
FROM dq_hier_container_profile AS p
LEFT JOIN output_by_parent AS o
  ON o.run_id = p.run_id
 AND o.source_order_id = p.source_order_id
 AND o.source_version_id = p.source_version_id
WHERE p.run_id = 'H1'
ORDER BY p.source_order_id;
```

**Expected:**

| Parent | Expected positions | Emission rows | Distinct positions | Preliminary state |
| --- | ---: | ---: | ---: | --- |
| O-100 | 2 | 3 | 2 | DUPLICATED_SOURCE_POSITIONS |
| O-101 | 0 | 0 | 0 | CARDINALITY_COUNTS_MATCH |
| O-102 | NULL | 0 | 0 | SOURCE_CARDINALITY_UNKNOWN |
| O-103 | NULL | 0 | 0 | SOURCE_CARDINALITY_UNKNOWN |
| O-104 | 2 | 1 | 1 | MISSING_SOURCE_POSITIONS |
| O-105 | NULL | 0 | 0 | SOURCE_CARDINALITY_UNKNOWN |

**The word "preliminary" matters:** Distinct ordinal counts can still match if the output substitutes a **phantom position for a real one**. For example, expected positions 0 and 1 vs. output positions 0 and 9 both count to 2, yet are wrong. **Always run two-way anti-joins** as in Sections 11.4 and 11.6 to confirm **exact key-set parity**.

### 12.2. Multi-Layer Audit Without Collapsing Into One Ratio

```sql
WITH parents AS (
    SELECT
        COUNT(*) AS captured_parent_n,
        COUNT(*) FILTER (
            WHERE expected_item_positions IS NOT NULL
        ) AS known_item_array_parent_n,
        COUNT(*) FILTER (
            WHERE expected_item_positions IS NULL
        ) AS unknown_item_array_parent_n,
        SUM(expected_item_positions)
            AS known_expected_item_positions
    FROM dq_hier_container_profile
    WHERE run_id = 'H1'
),
source_positions AS (
    SELECT
        COUNT(*) AS derived_source_position_n,
        COUNT(*) FILTER (
            WHERE item_node_type <> 'object'
        ) AS invalid_node_type_n
    FROM dq_hier_item_positions
    WHERE run_id = 'H1'
),
emissions AS (
    SELECT
        COUNT(*) AS emitted_row_n,
        COUNT(*) AS all_attempt_rows_n
    FROM dq_hier_item_emissions
    WHERE run_id = 'H1'
),
unique_emissions AS (
    SELECT COUNT(*) AS unique_position_n
    FROM (
        SELECT DISTINCT
            run_id, source_order_id,
            source_version_id, item_pos_0
        FROM dq_hier_item_emissions
        WHERE run_id = 'H1'
    ) AS x
)
SELECT *
FROM parents CROSS JOIN source_positions
             CROSS JOIN emissions
             CROSS JOIN unique_emissions;
```

**Expected:** captured parents=6, parents with known items array=3, unknown=3, known expected positions=4, derived positions=4, invalid node type=1, emitted rows=4, distinct emitted positions=3. **These numbers must not offset one another.** To include `expected_parent_n`, query `dq_hier_expected_parents` separately (6 here), rather than taking `captured_parent_n` as expected.

### 12.3. Discrepancies by Source Path

Findings can be standardized with reason codes:

| Layer | Reason code | Source path |
| --- | --- | --- |
| Parent | `MISSING_ITEMS_ATTRIBUTE` | `$.items` |
| Parent | `EXPLICIT_NULL_ITEMS` | `$.items` |
| Parent | `ITEMS_WRONG_TYPE` | `$.items` |
| Item node | `ITEM_NOT_OBJECT` | `$.items[1]` |
| Transform | `MISSING_ITEM_POSITION_IN_OUTPUT` | `$.items[1]` |
| Transform | `DUPLICATE_SOURCE_POSITION_EMISSION` | `$.items[0]` |
| Nested | `DISCOUNTS_NULL_NOT_ALLOWED` | `$.items[0].discounts` |
| Nested | `MISSING_DISCOUNT_POSITION` | `$.items[0].discounts[1]` |
| Relationship | `INVALID_ITEM_SHIPMENT_MAPPING` | Has separate allocation ref |

One parent can have multiple concurrent findings. For instance, O-104 has a **null item node** and the transform **failed to materialize that position**; those are **two distinct errors**. Dropping either finding obscures the root cause.

## 13. PostgreSQL: Storing Auditable Findings and Evidence

### 13.1. Minimal Findings Schema

```sql
CREATE TABLE dq_hier_findings (
    run_id               TEXT NOT NULL
        REFERENCES dq_hier_runs(run_id),
    finding_id           TEXT NOT NULL,
    source_order_id      TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    source_json_path     TEXT NOT NULL,
    rule_id              TEXT NOT NULL,
    rule_version         TEXT NOT NULL,
    reason_code          TEXT NOT NULL,
    finding_scope        TEXT NOT NULL
        CHECK (finding_scope IN (
            'PARENT', 'ITEM_POSITION',
            'NESTED_POSITION', 'TRANSFORM', 'RELATIONSHIP'
        )),
    observed_state       TEXT NOT NULL,
    evidence_ref         TEXT NOT NULL,
    detected_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, finding_id)
);
```

In production, `finding_id` can be a **deterministic hash** of `(run_id,source version,rule/version,source path,reason code,instance key)` under explicit canonicalization; hashing does not replace **unique constraints and compare-on-conflict**. If the same logical finding key is written again with a different payload, record conflict diagnostics rather than blindly applying `DO NOTHING`.

### 13.2. Recording Findings for Missing/Wrong-Type Containers

```sql
INSERT INTO dq_hier_findings (
    run_id, finding_id, source_order_id,
    source_version_id, source_json_path,
    rule_id, rule_version, reason_code,
    finding_scope, observed_state, evidence_ref, detected_at
)
SELECT
    run_id,
    'F-CONTAINER-' || source_order_id,
    source_order_id,
    source_version_id,
    '$.items',
    'DQ.HIER.ITEMS_ARRAY_REQUIRED','1.0.0',
    CASE items_state
        WHEN 'MISSING_ATTRIBUTE'
            THEN 'MISSING_ITEMS_ATTRIBUTE'
        WHEN 'EXPLICIT_JSON_NULL'
            THEN 'EXPLICIT_NULL_ITEMS'
        ELSE 'ITEMS_WRONG_TYPE'
    END,
    'PARENT',
    items_state,
    source_raw_ref,
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
FROM dq_hier_container_profile
WHERE run_id = 'H1'
  AND items_state NOT IN ('ARRAY_EMPTY','ARRAY_NONEMPTY');
```

**Expected:** three findings for O-102, O-103, and O-105, all carrying the parent version's source ref. A parent with `items=[]` does not emit a structural finding under the **items must be an array** rule, even though a business rule requiring **at least one item** may FAIL separately.

### 13.3. Recording Findings for Invalid Item Elements

```sql
INSERT INTO dq_hier_findings (
    run_id, finding_id, source_order_id,
    source_version_id, source_json_path,
    rule_id, rule_version, reason_code,
    finding_scope, observed_state, evidence_ref, detected_at
)
SELECT
    run_id,
    'F-ITEM-' || source_order_id
       || '-' || item_pos_0::text,
    source_order_id,
    source_version_id,
    source_json_path,
    'DQ.HIER.ITEM_NODE_VALID','2.0.0',
    item_state,
    'ITEM_POSITION',
    item_node_type,
    source_raw_ref,
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
FROM dq_hier_item_validated
WHERE run_id = 'H1'
  AND item_state <> 'VALID';
```

**Expected:** one finding `F-ITEM-O-104-1` at `$.items[1]` with code `INVALID_ELEMENT_TYPE`. **Never** dump raw invalid payloads into logs or alert messages; authorized users follow `source_raw_ref` to inspect evidence during investigation.

### 13.4. Findings for Transform Loss and Duplication

```sql
INSERT INTO dq_hier_findings (
    run_id, finding_id, source_order_id,
    source_version_id, source_json_path,
    rule_id, rule_version, reason_code,
    finding_scope, observed_state, evidence_ref, detected_at
)
SELECT
    s.run_id,
    'F-MISSING-' || s.source_order_id
      || '-' || s.item_pos_0::text,
    s.source_order_id,
    s.source_version_id,
    s.source_json_path,
    'DQ.HIER.POSITION_PRESERVED','1.0.0',
    'MISSING_ITEM_POSITION_IN_OUTPUT',
    'TRANSFORM','OUTPUT_ROW_ABSENT',
    s.source_raw_ref,
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
FROM dq_hier_item_positions AS s
LEFT JOIN dq_hier_item_emissions AS o
  ON o.run_id = s.run_id
 AND o.source_order_id = s.source_order_id
 AND o.source_version_id = s.source_version_id
 AND o.item_pos_0 = s.item_pos_0
WHERE s.run_id = 'H1'
  AND o.emission_id IS NULL;

INSERT INTO dq_hier_findings (
    run_id, finding_id, source_order_id,
    source_version_id, source_json_path,
    rule_id, rule_version, reason_code,
    finding_scope, observed_state, evidence_ref, detected_at
)
SELECT
    run_id,
    'F-DUPLICATED-' || source_order_id
      || '-' || item_pos_0::text,
    source_order_id,
    source_version_id,
    MIN(source_json_path),
    'DQ.HIER.POSITION_UNIQUE','1.0.0',
    'DUPLICATE_SOURCE_POSITION_EMISSION',
    'TRANSFORM',
    'EMITTED_' || COUNT(*)::text || '_TIMES',
    MIN(source_raw_ref),
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
FROM dq_hier_item_emissions
WHERE run_id = 'H1'
GROUP BY
    run_id, source_order_id,
    source_version_id, item_pos_0
HAVING COUNT(*) > 1;
```

**Expected:** one missing finding for O-104/pos1 and one duplicated finding for O-100/pos0. Total is now **6 findings**: 3 container, 1 invalid element, 1 missing output, 1 duplicate output. **Never divide 6 findings by 6 parents to conclude 100% of orders failed**: a single parent can generate multiple findings, and each finding operates at its own grain.

### 13.5. Affected Parent Count Differs From Findings Count

```sql
SELECT
    COUNT(*) AS finding_n,
    COUNT(DISTINCT (
        source_order_id, source_version_id
    )) AS distinct_affected_parent_versions_n,
    COUNT(*) FILTER (
        WHERE finding_scope = 'TRANSFORM'
    ) AS transform_finding_n
FROM dq_hier_findings
WHERE run_id = 'H1';
```

**Expected:** **6 findings**, **5 distinct affected parent versions** (O-100, O-102, O-103, O-104, O-105), and **2 transform findings**. O-104 has two findings yet counts as one parent in `COUNT(DISTINCT ...)`. A dashboard showing only "6 errors" without grain misleads readers into assuming six orders failed; publish both finding counts and affected parent counts explicitly.

### 13.6. Never Treat Evidence Refs as Byte Proof by Themselves

A source ref like `restricted:raw/H1/O-104/V1` must point to an **immutable object version** with metadata, digest, and access controls. A TEXT column alone does not prove the raw payload is still retrievable or matches its version. When an artifact's valid retention expires, record `EVIDENCE_EXPIRED/REPLAY_LIMITED`; **never** silently pull the latest version or restore data in violation of retention policy.

## 14. Quality Rules Across the Six Dimensions After Flattening

Flattening can impact **all** quality dimensions, not just uniqueness.

| Dimension | Flatten-related failure examples | Evidence to preserve |
| --- | --- | --- |
| **Completeness** | Parent dropped, item position filtered out, unknown array silently treated as [] | Parent manifest, container states, expected vs emitted positions |
| **Validity** | Item node is `null`/number, wrong quantity type, decimal amount outside contract | Node types, field paths, rule versions, sanitized evidence |
| **Accuracy** | Mis-parsed price/quantity, currency unit confusion, discount pulled from wrong item | Raw snapshot, numeric units, item↔discount lineage |
| **Consistency** | Item sum ≠ header, allocated shipments mismatch items | Same-grain aggregates, currency, business invariants |
| **Uniqueness** | Same item source path emitted twice or genuine business ID collision | Source position key, attempt IDs, business key namespace |
| **Timeliness** | Late-arriving child/correction absent from snapshot, latest-join drift | Event/arrival/as-of times, source/release versions, window state |

### 14.1. Catching "Right Count, Wrong Data" via Fingerprinting

When extracting an item, the output can retain the right `item_pos_0` while swapping SKU/quantity:

```text
raw $.items[0] = {sku:A, quantity:2}
flat $.items[0] = {sku:B, quantity:2}
position coverage = 100%
content fidelity   = FAIL
```

A **canonicalization contract** and fingerprint computed over **the exact same representation of the raw element** (or field-by-field comparison under schema version) are required. JSONB does not preserve all original JSON bytes; never hash `raw_doc::text` and claim it is the SHA-256 of the raw byte payload when representations differ.

### 14.2. Monetary Discrepancies: Never Multiply at the Wrong Grain

For O-100:

```text
gross item amount:
  A: 2 × 1000 = 2000 minor units
  B: 1 × 2000 = 2000 minor units
  gross = 4000 minor units

discounts:
  D10 = 100, LOYALTY = 50
  total_discount = 150 minor units

net (if contract applies discounts once):
  4000 - 150 = 3850 minor units
```

Joining with fan-out and then summing gross, quantity, and discounts inflates all totals. **Never use a broken join output to test header invariants** and blame the raw order for inconsistency. Aggregate **per grain in the right currency minor units**, then compare against header/source truth.

### 14.3. Reconciling Parent Headers When Totals Exist

If raw includes `header_total_minor`, an illustrative query:

```sql
WITH item_amounts AS (
    SELECT
        run_id, source_order_id, source_version_id,
        SUM(
            quantity_value * unit_price_minor_value
        ) AS gross_minor
    FROM dq_hier_item_validated
    WHERE item_state = 'VALID'
    GROUP BY
        run_id, source_order_id, source_version_id
),
discount_amounts AS (
    SELECT
        run_id, source_order_id, source_version_id,
        SUM(amount_minor) AS discount_minor
    FROM dq_hier_discount_positions
    WHERE discount_node_type = 'object'
      AND amount_minor IS NOT NULL
    GROUP BY
        run_id, source_order_id, source_version_id
)
SELECT
    r.source_order_id,
    i.gross_minor,
    d.discount_minor,
    i.gross_minor - COALESCE(d.discount_minor,0)
        AS known_net_minor
FROM dq_hier_raw_documents AS r
LEFT JOIN item_amounts AS i
  ON i.run_id = r.run_id
 AND i.source_order_id = r.source_order_id
 AND i.source_version_id = r.source_version_id
LEFT JOIN discount_amounts AS d
  ON d.run_id = r.run_id
 AND d.source_order_id = r.source_order_id
 AND d.source_version_id = r.source_version_id
WHERE r.run_id = 'H1';
```

**Warning on `known_net_minor`:** This is the **sum of validly parsed data**, **not automatically the final net total** whenever items are null/wrong-type, discounts are null, or emitted positions are missing. For O-100 (no container errors), known net=3850. For O-104, the discounts container is null and one item is null: **never conclude that net computed by this formula is complete**. Require an **`all_required_children_valid` gate** before using totals for accuracy/consistency decisions.

### 14.4. Timeliness When Structure Evolves Over Time

An order may arrive first with one item and later receive a correction adding a second item:

```text
event_at             = 2026-12-09 22:50+07
raw version V1       = items[0] only
correction V2        = adds items[1] at 2026-12-10 07:20+07
evaluation cutoff R1 = 2026-12-10 07:00+07
evaluation cutoff R2 = 2026-12-10 07:30+07
```

R1 and R2 have **different source versions and expected positions**. Never use raw V2 to retroactively rewrite R1's 07:00 evidence. A post-deadline correction may bring **final completeness to pass**, while the historical **lateness/SLA failure must still remain recorded**.

## 15. Java 17+: Flattening While Preserving Positions, Data Types, and Evidence

The Java example below runs on **Java 17+ with pure JDK**, accepting already-parsed **Maps/Lists** to focus on traversal logic without pretending JDK 17 ships a built-in standard JSON parser. In real systems, use an **approved JSON parser with explicit duplicate-key and numeric handling** and preserve **immutable raw bytes/source refs**. The `Map` instances in this demo must not be used to prove byte-level integrity.

The example:

1. **Retains all six parent envelopes**, including parents with missing/null/wrong-type `items`.
2. Classifies containers as **MISSING, JSON_NULL, WRONG_TYPE, EMPTY_ARRAY, NONEMPTY_ARRAY**.
3. Assigns **zero-based ordinals** to every item/discount/shipment **before validation**, keeping invalid-type nodes (including `null`) as position records.
4. Keeps sibling shipments out of the items table; attaches nested discounts to the **item position**.
5. Enforces integer minor units instead of silently converting `Double` or monetary strings and losing precision.
6. Carries **source path + source version** on every finding so errors cannot be "filtered clean."
7. Reconciles an emissions set intentionally **missing O-104/1 and duplicating O-100/0**, even though total output rows equal expected positions.

### 15.1. Complete Java Code

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class HierarchicalFlattenAuditDemo {
    enum ContainerState {
        ARRAY_NONEMPTY,
        ARRAY_EMPTY,
        MISSING_ATTRIBUTE,
        EXPLICIT_JSON_NULL,
        WRONG_TYPE,
        PARENT_ITEM_NOT_OBJECT
    }

    enum NodeState {
        VALID,
        INVALID_ELEMENT_TYPE,
        MISSING_OR_EMPTY_SKU,
        INVALID_QUANTITY,
        INVALID_UNIT_PRICE_MINOR,
        MISSING_DISCOUNT_CODE,
        INVALID_DISCOUNT_AMOUNT,
        MISSING_SHIPMENT_ID
    }

    record SourceDoc(
        String orderId,
        String version,
        String sourceRawRef,
        Map<String, Object> root
    ) {}

    record Container(
        ContainerState state,
        List<?> positions,
        Integer knownPositionCount
    ) {}

    record ContainerEvidence(
        String orderId,
        String version,
        String path,
        ContainerState state,
        Integer knownPositions,
        String sourceRawRef
    ) {}

    record PositionKey(
        String runId,
        String orderId,
        String version,
        int itemPos0
    ) {}

    record ItemPosition(
        PositionKey key,
        String sourceJsonPath,
        String sourceRawRef,
        NodeState state,
        String sku,
        Long quantity,
        Long unitPriceMinor
    ) {}

    record DiscountPosition(
        PositionKey itemKey,
        int discountPos0,
        String sourceJsonPath,
        NodeState state,
        String code,
        Long amountMinor
    ) {}

    record ShipmentPosition(
        String runId,
        String orderId,
        String version,
        int shipmentPos0,
        String sourceJsonPath,
        NodeState state,
        String shipmentId
    ) {}

    record Finding(
        String orderId,
        String version,
        String sourceJsonPath,
        String reasonCode,
        String sourceRawRef
    ) {}

    record FlattenResult(
        List<SourceDoc> parents,
        List<ContainerEvidence> containers,
        List<ItemPosition> items,
        List<DiscountPosition> discounts,
        List<ShipmentPosition> shipments,
        List<Finding> findings
    ) {}

    record Emission(
        PositionKey sourcePosition,
        String transformAttemptId
    ) {}

    record Reconciliation(
        long expectedPositions,
        long outputRows,
        long distinctOutputPositions,
        long missingPositions,
        long duplicatedKeys,
        long extraDuplicateRows,
        long unexpectedPositions
    ) {}

    static Container inspect(
        Map<?, ?> node, String property
    ) {
        if (node == null) {
            return new Container(
                ContainerState.PARENT_ITEM_NOT_OBJECT,
                List.of(), null
            );
        }
        if (!node.containsKey(property)) {
            return new Container(
                ContainerState.MISSING_ATTRIBUTE,
                List.of(), null
            );
        }
        Object value = node.get(property);
        if (value == null) {
            return new Container(
                ContainerState.EXPLICIT_JSON_NULL,
                List.of(), null
            );
        }
        if (!(value instanceof List<?> list)) {
            return new Container(
                ContainerState.WRONG_TYPE,
                List.of(), null
            );
        }
        return new Container(
            list.isEmpty()
                ? ContainerState.ARRAY_EMPTY
                : ContainerState.ARRAY_NONEMPTY,
            list, list.size()
        );
    }

    static boolean hasKnownPositions(Container c) {
        return c.knownPositionCount() != null;
    }

    static String requiredText(
        Map<?, ?> node, String property
    ) {
        if (node == null) return null;
        Object value = node.get(property);
        if (!(value instanceof String s)) return null;
        String trimmed = s.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    static Long integerMinor(
        Map<?, ?> node, String property, long minValue
    ) {
        if (node == null) return null;
        Object value = node.get(property);
        BigDecimal numeric;
        if (value instanceof Integer n) {
            numeric = BigDecimal.valueOf(n.longValue());
        } else if (value instanceof Long n) {
            numeric = BigDecimal.valueOf(n);
        } else if (value instanceof BigDecimal n) {
            numeric = n;
        } else {
            // Never auto-convert Double, String, or Boolean
            // into money/integers in this demo.
            return null;
        }
        try {
            long result = numeric.longValueExact();
            return result >= minValue ? result : null;
        } catch (ArithmeticException invalidNumeric) {
            return null;
        }
    }

    static void addContainerEvidence(
        List<ContainerEvidence> output,
        SourceDoc source,
        String path,
        Container c
    ) {
        output.add(new ContainerEvidence(
            source.orderId(), source.version(),
            path, c.state(), c.knownPositionCount(),
            source.sourceRawRef()
        ));
    }

    static void addFinding(
        List<Finding> output,
        SourceDoc source,
        String path,
        String reason
    ) {
        output.add(new Finding(
            source.orderId(), source.version(),
            path, reason, source.sourceRawRef()
        ));
    }

    static FlattenResult flatten(
        String runId, List<SourceDoc> input
    ) {
        Objects.requireNonNull(runId);
        Objects.requireNonNull(input);
        if (runId.isBlank()) {
            throw new IllegalArgumentException(
                "runId is required"
            );
        }

        List<SourceDoc> parents = new ArrayList<>();
        List<ContainerEvidence> containers = new ArrayList<>();
        List<ItemPosition> items = new ArrayList<>();
        List<DiscountPosition> discounts = new ArrayList<>();
        List<ShipmentPosition> shipments = new ArrayList<>();
        List<Finding> findings = new ArrayList<>();
        Set<List<String>> sourceVersions = new HashSet<>();

        for (SourceDoc source : input) {
            if (source == null
                    || source.root() == null
                    || source.orderId() == null
                    || source.version() == null
                    || source.sourceRawRef() == null) {
                throw new IllegalArgumentException(
                    "Source envelope is missing provenance"
                );
            }

            List<String> parentKey = List.of(
                source.orderId(), source.version()
            );
            if (!sourceVersions.add(parentKey)) {
                // Never silently deduplicate two source envelopes
                // with differing payloads under the same ID/version.
                throw new IllegalStateException(
                    "DUPLICATE_SOURCE_VERSION"
                );
            }
            parents.add(source);

            String inDocumentId = requiredText(
                source.root(), "order_id"
            );
            if (!source.orderId().equals(inDocumentId)) {
                addFinding(
                    findings, source, "$.order_id",
                    "PARENT_IDENTITY_MISMATCH"
                );
            }

            Container itemContainer = inspect(
                source.root(), "items"
            );
            addContainerEvidence(
                containers, source, "$.items", itemContainer
            );
            if (!hasKnownPositions(itemContainer)) {
                addFinding(
                    findings, source, "$.items",
                    "ITEMS_" + itemContainer.state()
                );
            }

            // Only valid arrays yield positions; even null nodes
            // inside an array still produce an ItemPosition.
            for (int i = 0; i <
                    itemContainer.positions().size(); i++) {
                Object itemNode =
                    itemContainer.positions().get(i);
                String path = "$.items[" + i + "]";
                PositionKey key = new PositionKey(
                    runId, source.orderId(),
                    source.version(), i
                );

                Map<?, ?> map = itemNode instanceof Map<?, ?> m
                    ? m : null;
                String sku = requiredText(map, "sku");
                Long quantity = integerMinor(
                    map, "quantity", 1
                );
                Long price = integerMinor(
                    map, "unit_price_minor", 0
                );

                NodeState state;
                if (map == null) {
                    state = NodeState.INVALID_ELEMENT_TYPE;
                } else if (sku == null) {
                    state = NodeState.MISSING_OR_EMPTY_SKU;
                } else if (quantity == null) {
                    state = NodeState.INVALID_QUANTITY;
                } else if (price == null) {
                    state = NodeState.INVALID_UNIT_PRICE_MINOR;
                } else {
                    state = NodeState.VALID;
                }

                items.add(new ItemPosition(
                    key, path, source.sourceRawRef(),
                    state, sku, quantity, price
                ));
                if (state != NodeState.VALID) {
                    addFinding(
                        findings, source, path, state.name()
                    );
                }

                // Nested container scoped to the exact item position.
                Container discountContainer = inspect(
                    map, "discounts"
                );
                String discountPath = path + ".discounts";
                addContainerEvidence(
                    containers, source,
                    discountPath, discountContainer
                );
                if (!hasKnownPositions(discountContainer)) {
                    addFinding(
                        findings, source, discountPath,
                        "DISCOUNTS_" + discountContainer.state()
                    );
                }

                for (int d = 0; d <
                        discountContainer.positions().size(); d++) {
                    Object discountNode =
                        discountContainer.positions().get(d);
                    Map<?, ?> discountMap =
                        discountNode instanceof Map<?, ?> m
                            ? m : null;
                    String discountCode = requiredText(
                        discountMap, "code"
                    );
                    Long amount = integerMinor(
                        discountMap, "amount_minor", 0
                    );
                    NodeState discountState;
                    if (discountMap == null) {
                        discountState =
                            NodeState.INVALID_ELEMENT_TYPE;
                    } else if (discountCode == null) {
                        discountState =
                            NodeState.MISSING_DISCOUNT_CODE;
                    } else if (amount == null) {
                        discountState =
                            NodeState.INVALID_DISCOUNT_AMOUNT;
                    } else {
                        discountState = NodeState.VALID;
                    }
                    String childPath =
                        discountPath + "[" + d + "]";
                    discounts.add(new DiscountPosition(
                        key, d, childPath, discountState,
                        discountCode, amount
                    ));
                    if (discountState != NodeState.VALID) {
                        addFinding(
                            findings, source, childPath,
                            discountState.name()
                        );
                    }
                }
            }

            // Shipments are a sibling array of items:
            // never join or multiply them inside the item loop.
            Container shipmentContainer = inspect(
                source.root(), "shipments"
            );
            addContainerEvidence(
                containers, source,
                "$.shipments", shipmentContainer
            );
            if (!hasKnownPositions(shipmentContainer)) {
                addFinding(
                    findings, source, "$.shipments",
                    "SHIPMENTS_" + shipmentContainer.state()
                );
            }
            for (int s = 0; s <
                    shipmentContainer.positions().size(); s++) {
                Object shipmentNode =
                    shipmentContainer.positions().get(s);
                Map<?, ?> shipmentMap =
                    shipmentNode instanceof Map<?, ?> m
                        ? m : null;
                String shipmentId = requiredText(
                    shipmentMap, "shipment_id"
                );
                NodeState state;
                if (shipmentMap == null) {
                    state = NodeState.INVALID_ELEMENT_TYPE;
                } else if (shipmentId == null) {
                    state = NodeState.MISSING_SHIPMENT_ID;
                } else {
                    state = NodeState.VALID;
                }
                String shipmentPath =
                    "$.shipments[" + s + "]";
                shipments.add(new ShipmentPosition(
                    runId, source.orderId(), source.version(),
                    s, shipmentPath, state, shipmentId
                ));
                if (state != NodeState.VALID) {
                    addFinding(
                        findings, source, shipmentPath,
                        state.name()
                    );
                }
            }
        }
        return new FlattenResult(
            List.copyOf(parents),
            List.copyOf(containers),
            List.copyOf(items),
            List.copyOf(discounts),
            List.copyOf(shipments),
            List.copyOf(findings)
        );
    }

    static Reconciliation reconcile(
        List<ItemPosition> sourcePositions,
        List<Emission> emissions
    ) {
        Set<PositionKey> expected = new HashSet<>();
        for (ItemPosition item : sourcePositions) {
            if (!expected.add(item.key())) {
                throw new IllegalStateException(
                    "SOURCE_POSITION_REPEATED"
                );
            }
        }
        Map<PositionKey, Long> occurrences = new HashMap<>();
        for (Emission e : emissions) {
            occurrences.merge(
                e.sourcePosition(), 1L, Long::sum
            );
        }

        long missing = expected.stream()
            .filter(k -> !occurrences.containsKey(k))
            .count();
        long unexpected = occurrences.keySet().stream()
            .filter(k -> !expected.contains(k))
            .count();
        long duplicateKeys = occurrences.values().stream()
            .filter(n -> n > 1)
            .count();
        long excessRows = occurrences.values().stream()
            .mapToLong(n -> Math.max(0, n - 1))
            .sum();

        return new Reconciliation(
            expected.size(), emissions.size(),
            occurrences.size(), missing,
            duplicateKeys, excessRows, unexpected
        );
    }

    static SourceDoc source(
        String orderId, Map<String, Object> root
    ) {
        return new SourceDoc(
            orderId, "V1",
            "restricted:raw/H1/" + orderId + "/V1",
            root
        );
    }

    static Map<String, Object> order(
        String id, boolean includeItems, Object items,
        Object shipments
    ) {
        Map<String, Object> result =
            new LinkedHashMap<>();
        result.put("order_id", id);
        if (includeItems) result.put("items", items);
        result.put("shipments", shipments);
        return result;
    }

    public static void main(String[] args) {
        Map<String, Object> itemA = Map.of(
            "sku", "A",
            "quantity", 2,
            "unit_price_minor", 1000,
            "discounts", List.of(
                Map.of("code", "D10", "amount_minor", 100),
                Map.of(
                    "code", "LOYALTY", "amount_minor", 50
                )
            )
        );
        Map<String, Object> itemB = Map.of(
            "sku", "B",
            "quantity", 1,
            "unit_price_minor", 2000,
            "discounts", List.of()
        );
        Map<String, Object> itemC = new LinkedHashMap<>();
        itemC.put("sku", "C");
        itemC.put("quantity", 1);
        itemC.put("unit_price_minor", 3000);
        itemC.put("discounts", null);

        // ArrayList permits an intentional null element.
        // List.of(...) forbids null.
        List<Object> items104 = new ArrayList<>();
        items104.add(itemC);
        items104.add(null);

        List<SourceDoc> documents = List.of(
            source("O-100", order(
                "O-100", true,
                List.of(itemA, itemB),
                List.of(
                    Map.of("shipment_id", "S-1"),
                    Map.of("shipment_id", "S-2")
                )
            )),
            source("O-101", order(
                "O-101", true, List.of(), List.of()
            )),
            source("O-102", order(
                "O-102", true, null,
                List.of(Map.of("shipment_id", "S-3"))
            )),
            source("O-103", order(
                "O-103", false, null, List.of()
            )),
            source("O-104", order(
                "O-104", true, items104, List.of()
            )),
            source("O-105", order(
                "O-105", true,
                Map.of("sku","D","quantity",1),
                List.of()
            ))
        );

        FlattenResult flat = flatten("H1", documents);
        long validItems = flat.items().stream()
            .filter(i -> i.state() == NodeState.VALID)
            .count();
        long unknownItemsContainers =
            flat.containers().stream()
                .filter(c -> "$.items".equals(c.path()))
                .filter(c -> c.knownPositions() == null)
                .count();

        System.out.println(
            "parents=" + flat.parents().size()
        ); // parents=6
        System.out.println(
            "known_item_positions=" + flat.items().size()
        ); // known_item_positions=4
        System.out.println(
            "valid_items=" + validItems
        ); // valid_items=3
        System.out.println(
            "unknown_item_containers=" +
                unknownItemsContainers
        ); // unknown_item_containers=3
        System.out.println(
            "discount_positions=" + flat.discounts().size()
        ); // discount_positions=2
        System.out.println(
            "shipment_positions=" + flat.shipments().size()
        ); // shipment_positions=3

        List<Emission> faultyOutput = new ArrayList<>();
        for (ItemPosition i : flat.items()) {
            if (i.key().orderId().equals("O-104")
                    && i.key().itemPos0() == 1) {
                continue; // Intentionally simulate transform DROP.
            }
            faultyOutput.add(
                new Emission(i.key(), "attempt-A1")
            );
        }
        faultyOutput.add(new Emission(
            new PositionKey("H1","O-100","V1",0),
            "attempt-A2" // Intentionally simulate duplicate emission.
        ));
        Reconciliation check = reconcile(
            flat.items(), faultyOutput
        );
        System.out.println(check);
        // expectedPositions=4, outputRows=4,
        // distinctOutputPositions=3, missingPositions=1,
        // duplicatedKeys=1, extraDuplicateRows=1,
        // unexpectedPositions=0.
    }
}
```

### 15.2. Meaning of the Java States

| Case | What the program retains | What must not be inferred |
| --- | --- | --- |
| O-101 `items=[]` | Parent + ContainerEvidence ARRAY_EMPTY, known 0 | "Business-valid order" if business requires ≥1 item |
| O-102 `items=null` | Parent + EXPLICIT_JSON_NULL + finding | Array with 0 valid items |
| O-103 items missing | Parent + MISSING_ATTRIBUTE + finding | Field present with null value |
| O-105 items object | Parent + WRONG_TYPE + finding | One item at position 0 |
| O-104 items[1]=null | ItemPosition at pos1 + INVALID_ELEMENT_TYPE | Drop the position and renumber C as pos1 |
| O-104 items[0].discounts=null | ContainerEvidence + DISCOUNTS_EXPLICIT_JSON_NULL | 0 discounts without verified contract |
| O-100 with two shipments | Two ShipmentPositions in separate table | Duplicate items to pair with shipments |
| Staging output has 1 missing + 1 duplicate | Reconciliation reports each category | `COUNT(output)=COUNT(source)` means correctness |

### 15.3. Limitations of the Example and Required Additions

- **No built-in JSON parser:** `Map/List` assumes schema-aware deserialization; real systems must handle raw UTF-8, duplicate object keys, parser limits, schema versions, and JSON number semantics. If the parser drops malformed elements before building `Map`, this Java flattener **cannot detect prior losses**.
- **No independent manifest in code:** `parents=6` merely counts source envelopes in the list; it does not prove the producer expected 6. Production uses an approved source manifest to reconcile parent IDs/versions before evaluating child coverage.
- **No immutable raw bytes:** `sourceRawRef` is an illustrative string; there is no SHA-256 or versioned object-store verification in the demo. Never use `Map.toString()` as a canonical digest.
- **Array position is not cross-version business identity:** When the source reorders elements, positions change. A business line ID or mapping/correction lineage is needed to reconcile V1 against V2.
- **No transactional/idempotent sink:** `Emission` here is an in-memory object; production requires a staging attempt ledger, unique final output keys, compare-on-conflict, immutable run snapshots, and checkpoint/outbox patterns.
- **Narrow money/unit contract:** Accepts only non-negative `long`-range `Integer,Long,BigDecimal` for minor units. Production must track currency, scale/rounding, and guard against overflow when multiplying quantity×price.
- **An invalid item can have multiple defects:** The demo code selects one prioritized `NodeState`; production validators should emit **multiple rule findings** for the same position when applicable instead of erasing details behind a single status.
- **Unknown container does not automatically mean source corruption:** `discounts=null` may be valid under another contract. Status must be judged against **schema/version and policy** before declaring BLOCKED.
- **No sibling fan-out:** Java builds two separate lists, avoiding cross-join duplication; when downstream joins those lists, it must still **enforce grain/keys and avoid `SUM` across 1:n×1:m**.

### 15.4. Rules for Routing Data Into Business Tables

A pipeline may route records as follows:

```text
source position ledger: ALL positions including invalid/null nodes
valid business items:   ONLY positions that satisfy required checks
quarantine/findings:    invalid positions and reasons
parent/array evidence:  retained for empty/missing/null/wrong-type
release decision:       based on expected source + positions + gates
```

When 100 source positions include 10 invalid ones, a 90-row valid-items table **does not represent 10 lost positions** provided the **quarantine ledger tracks all 10 with complete evidence**. If 10 positions vanish **without trace** prior to accounting, that is **transform data loss**. Separate **accounted selective publishing** from **unaccounted loss**.

## 16. Challenging Structural Shapes: Object Maps, Deep Nesting, and JSON Pointer

### 16.1. JSON Arrays and Object Maps Have Different Identities

Two structures can represent lists of items:

```json
{
  "items": [
    {"sku":"A"},
    {"sku":"B"}
  ],
  "item_by_id": {
    "line/a": {"sku":"A"},
    "line~b": {"sku":"B"}
  }
}
```

- For an **array**, identity within a snapshot usually includes the **integer index**; two elements with identical field values can both be valid.
- For an **object map**, member identity typically relies on the **original key**; member order must not be used as identity. Once parsed into JSONB, key ordering is not guaranteed to be preserved.
- If a map has **duplicate object keys** in raw JSON text, many parsers and JSONB keep one value and discard the other. Therefore, **check duplicate keys on raw tokens or with a strict parser prior to converting to JSONB**, if forbidden by the contract.

**Never reuse one flatten function across arrays and objects without checking grain.** For example, object map `item_by_id` has keys `line/a` and `line~b`, not array positions 0/1.

### 16.2. Using JSON Pointer for Unambiguous Paths

For keys containing `/` or `~`, RFC 6901 JSON Pointer escapes them as:

```text
original key:  line/a  -> pointer token: line~1a
original key:  line~b  -> pointer token: line~0b

path to item_by_id["line/a"]:
  /item_by_id/line~1a

path to array items[0]:
  /items/0
```

Expressions like `$.items[0]` in this lesson are **illustrative paths with fixed field names**. For dynamic JSON keys, standardize on **properly escaped JSON Pointer or JSONPath** and store `path_format_version`. Otherwise, an object key containing dots, brackets, Unicode characters, or `/` may be misparsed into multiple hierarchy levels.

### 16.3. Array Reordering and Cross-Version Joins

```text
Version V1:
  items[0] = line_id L-A
  items[1] = line_id L-B

Version V2 (producer reorders):
  items[0] = line_id L-B
  items[1] = line_id L-A
```

Comparing `(order_id,item_pos_0)` across V1/V2 makes the system think both items changed values. **Position identifies a slot within one source version only.** To reconcile across versions, use `line_id` **if the producer guarantees uniqueness and stability**, or a verified entity/line matching step. Never treat `sku` as identity since the same SKU can repeat.

### 16.4. Deeply Nested Arrays

Example:

```json
{
  "departments": [
    {
      "department_id": "D1",
      "teams": [
        {
          "team_id": "T1",
          "members": [
            {"member_id":"M1"},
            {"member_id":"M2"}
          ]
        }
      ]
    }
  ]
}
```

Member grain requires the full **ancestor path**:

```text
(source_version, department_pos, team_pos, member_pos)
```

Storing only `member_pos=0` without department/team positions causes members on different branches to **collide on keys** and get overwritten or wrongly deduplicated. In deep hierarchies, keys must capture the **entire ancestry path** (e.g., escaped JSON Pointer), not just the leaf index.

### 16.5. Multi-Level Fan-Out Formulas

For a true nested branch:

\[
\mathrm{LeafPositions}
=\sum_{\mathrm{department}}
   \sum_{\mathrm{team\ in\ department}}
   \#\mathrm{members(team)}.
\]

This is a **sum over genuine child ownership**, never an arbitrary product of total departments × total teams × total members.

When joining **independent sibling branches** within one record, row counts can grow up to:

\[
\mathrm{RowsPerParent}
=\prod_{b\in \mathrm{SiblingArrays}}
\max(1,n_b)
\]

under **LEFT JOIN expansions** assuming valid array branches joined by parent. The factor `max(1,n_b)` reflects the **LEFT JOIN placeholder**, not a real child when `n_b=0`. This formula illustrates **fan-out potential in a joined table**, not the expected count of business entities.

### 16.6. Resource Limits for Hierarchical Data

A single document with 500,000 array items each holding 20,000 children can explode into **billions of output positions**. Controls needed:

- Bound **raw bytes, depth, array length, total node count, string length**, and parse time.
- Avoid materializing the full tree in RAM for large inputs; consider a **streaming parser** with a bounded ancestry/path stack.
- Never allow one parent document to exhaust DB connections, memory, or batch lock durations.
- Check fan-out **before** joining; pre-aggregate branches at their respective grains.
- When protective caps trip, emit `RESOURCE_LIMIT_EXCEEDED / EVALUATION_ERROR` and retain the source ref for safe handling; **never** report business data invalidity merely because the evaluator ran out of capacity.

## 17. JSON Schema Evolution, Partial Updates, and Late-Arriving Data

### 17.1. Schema Versions Change the Meaning of Missing Attributes

Example:

| Schema | Rule for `discounts` | Implication if null is seen |
| --- | --- | --- |
| V1 | `discounts` optional; missing means no promotions sent | May be NOT_APPLICABLE under contract |
| V2 | `discounts` required array, `[]` permitted | Null is invalid |
| V3 | `discounts` is an object keyed by ID | Do not apply V2 array parser |

**Never mix schema versions in a single metric without segmentation.** A normalization step may translate V1→canonical V3, but must retain `source_schema_version`, `canonical_schema_version`, rule/mapping version, and field-level lineage. Never classify valid contract migrations as producer defects.

### 17.2. Partial Updates Differ From Full Snapshots

A CDC/event stream may send:

```json
{
  "order_id": "O-200",
  "operation": "PATCH",
  "patch": {
    "items": [
      {"line_id":"L2","quantity":3}
    ]
  }
}
```

Depending on the PATCH schema, this could **replace the whole items array**, **update only item L2**, or **append an item**. Never assume a patch fragment is the **complete snapshot** and conclude "items absent from the patch were deleted."

Requirements:

1. Capture `operation_type` (UPSERT/REPLACE/PATCH/DELETE), `base_version`, `new_version`, ordering/sequence, and idempotency key.
2. Apply **approved merging semantics**, never guessing from field names.
3. Run **snapshot completeness checks** only after reconstructing a complete contract-compliant parent version.
4. Preserve **source event lineage** per field/child and the mutation log.
5. For tombstones/deletes, close/retract prior output positions per policy so no orphan children remain.

### 17.3. Out-of-Order Delivery and Policy Corrections

If V2 arrives before V1:

```text
source sequence=102 (V2) received first
source sequence=101 (V1) arrives later
```

Using only `received_at` to select latest can cause data to **regress to older content**, omit children, or double-count. Enforce source version ordering, monotonic sequence/transaction semantics, deduplication, and explicit late/reordering handlers.

**Late-arriving events do not automatically mean the source is corrupt**, yet they affect **timeliness, as-of completeness, and publication state**. A post-finalization retraction must produce revision/change history under the data product contract.

### 17.4. Classifying Data Loss by Boundary

```text
producer emits fewer children than business expected
    -> SOURCE_COMPLETENESS / ACCURACY incident

raw bytes contain child but JSON parser drops it
    -> PARSER/STRUCTURE/TRANSFORM loss

parser preserves child but mapping filters it without evidence
    -> FLATTEN_MATERIALIZATION_LOSS

mapping produces duplicate path in output
    -> TRANSFORM_DUPLICATE_EMISSION

replay writes same version twice
    -> IDEMPOTENCY / CHECKPOINT failure

correction adds child in new source version after deadline
    -> TIMELINESS + VERSIONED RE-EVALUATION
```

Root cause must be verified using **raw→parser→transform→target→publication evidence**, never guessed from `COUNT(*)` alone.

## 18. Idempotency, Checkpointing, and Output Ownership

### 18.1. One Deduplication Key Cannot Fix All Duplicate Types

Suggested keys by grain:

```text
source envelope:
  (source_namespace,batch_id,parent_id,source_version_id)

source item position:
  (source_envelope,item_array_path,item_pos_0)

source discount position:
  (source_item_position,discount_pos_0)

transform attempt:
  (run_id,worker_id,attempt_id)

settled output:
  (run_id,source_position,flatten_rule_version)
```

**Retrying the same logical position + identical fingerprint** confirms an idempotent replay. **Same key + differing output content** is **`CONFLICTING_TRANSFORM_RESULT`**, which must not be swallowed via `ON CONFLICT DO NOTHING`. To distinguish versioned corrections, always include source version and run/rule version in keys.

### 18.2. Risk of Checkpointing Before Durable Output

```text
1. Read raw source version and enumerate expected positions.
2. Persist container states and source-position ledger.
3. Materialize flat rows and invalid-position findings.
4. Persist reconciliation result + evidence refs.
5. Finalize run/partition release decision via transaction/outbox.
6. Advance durable input checkpoint or ack per handoff contract.
```

Committing the source checkpoint at step 2 and losing power before steps 3–4 can leave **no replay path for unpersisted positions**. If raw is durably captured and handoff maintains a separate ledger, early source commit may be valid under a **different contract**, yet the DQ checkpoint must still reflect unverified portions. Never claim "exactly once" across two systems using a single offset commit and an uncoordinated DB transaction.

### 18.3. Multi-Sink Reconciliation

A pipeline may write to multiple destinations:

```text
valid_item_output  -> 3 business items
invalid_item_store -> 1 invalid item position
parent_evidence    -> 6 parent envelopes
container_findings -> 3 invalid/missing item containers
transform_findings -> 2 loss/duplicate findings
```

These are **different grains**—never add `3+1+6+3+2` to get "15 records" and compare against source counts. For item positions, the proper invariant is:

\[
\mathrm{KnownSourceItemPositions}
=\mathrm{ValidPositionDispositions}
 +\mathrm{InvalidPositionDispositions}
 +\mathrm{PendingPositionDispositions}
\]

**only when the three disposition buckets are mutually exclusive**, counted over **distinct source position IDs** with zero gaps. A position may trigger multiple findings yet belong to **one** final disposition at cutoff.

### 18.4. Scope-Aware Release Gating

A trustworthy release decision verifies:

- Source manifest/parents are **FINALIZED** at the right as-of timestamp.
- Container types/array cardinalities are **measured or have valid N/A reasons**.
- Every source position has **exactly one disposition**, with no unexpected or duplicate output.
- Required field/relationship/business invariants have evidence (not merely row counts).
- Nested child arrays have coverage; unknown containers are **not replaced with 0**.
- All quarantined/deferred records have **source ref, reason, owner, and remediation plan**.
- No blocking critical rule FAILS; if unknowns remain, status is **INDETERMINATE** or **policy-governed PROVISIONAL**, never FINAL PASS.
- Publication is a **separate step** requiring approval and downstream lineage; a finalized run does not automatically publish.

**For fixture H1:** Container errors, an invalid item, one missing position, and one duplicate emission exist; **final release must be BLOCKED** under policies requiring completeness/uniqueness/type validity. `ParentCoverage=6/6` or `COUNT(output)=COUNT(source positions)=4` **is not sufficient** for publication.

## 19. Evidence Envelopes, Monitoring, and Alerting

### 19.1. Evidence for a Flattening Run

```json
{
  "run_id": "H1",
  "data_product": "daily_order_items",
  "batch_id": "orders-20261209",
  "source_manifest_ref": "restricted:manifest/orders-20261209-v1",
  "source_manifest_state": "FINALIZED",
  "source_snapshot": "orders-raw-H1",
  "flatten_rule_version": "flatten-v3",
  "source_schema_version": "orders-json-v2",
  "evaluation_as_of": "2026-12-10T00:00:00Z",
  "parent_expected": 6,
  "parent_captured": 6,
  "known_items_array_parent_count": 3,
  "unknown_items_container_parent_count": 3,
  "known_expected_item_positions": 4,
  "output_emission_rows": 4,
  "distinct_output_item_positions": 3,
  "missing_output_positions": 1,
  "duplicated_source_position_keys": 1,
  "extra_duplicate_rows": 1,
  "unexpected_output_positions": 0,
  "invalid_item_source_positions": 1,
  "confirmed_transform_loss": true,
  "confirmed_transform_duplication": true,
  "release_decision": "BLOCKED_MANDATORY",
  "blocking_reasons": [
    "MISSING_ITEM_POSITION_IN_OUTPUT",
    "DUPLICATE_SOURCE_POSITION_EMISSION",
    "INVALID_ITEM_NODE",
    "UNKNOWN_ITEMS_CONTAINER"
  ],
  "lineage_artifact_ref": "restricted:evidence/H1/item-position-audit-v1",
  "decision_artifact_ref": "restricted:evidence/H1/decision-v1"
}
```

**All figures in the JSON are illustrative fixture data**, not a production attestation. `output_emission_rows=4` yet `distinct_output_item_positions=3`; counting output rows hides both missing and duplicate items. `known_expected_item_positions=4` applies only to confirmed array containers while 3 parents remain unknown. If a real artifact uses SHA-256, record **raw object version, authoritative expected digest, representation/algorithm, artifact digest, permissions, and retention period**—not merely the `lineage_artifact_ref` string.

### 19.2. Metrics to Display Side by Side

| Metric | Grain/unit | Meaning |
| --- | --- | --- |
| `expected_parent_version_n` | Parent versions | Independent expected source count |
| `captured_parent_version_n` | Parent versions | Actually received parents |
| `missing_parent_version_n` | Parent versions | Lost prior to parse/flatten |
| `array_container_valid_pct` | Parents/containers | Share of containers with valid type |
| `array_container_missing_n` | Containers | Missing attribute |
| `array_container_explicit_null_n` | Containers | Present key with JSON null |
| `wrong_container_type_n` | Containers | Object/scalar instead of array |
| `known_expected_child_position_n` | Source positions | Sum of lengths across validly typed arrays |
| `materialized_distinct_child_position_n` | Source positions | Source positions with same-grain output |
| `missing_child_position_n` | Source positions | Unmaterialized positions / lacking disposition |
| `duplicate_emission_source_position_n` | Source-position keys | Keys appearing >1 time |
| `extra_duplicate_emission_row_n` | Output rows | Sum of `count-1` over duplicated keys |
| `unexpected_child_position_n` | Output keys | Output positions absent from source snapshot |
| `invalid_child_node_n` | Positions | Null/scalar/schema-invalid node |
| `valid_business_child_n` | Positions | Passes required business validity rules |
| `child_lineage_coverage_pct` | Output rows | Has verified source path/version/raw ref |
| `parent_to_child_reconstruction_n` | Parents | Parents accurately reconstructible within retention |
| `aggregate_delta_by_currency` | Currency minor units | Same-grain quantity/amount diff without fan-out |
| `fanout_factor_by_transform` | Output rows per source position | Detects join multiplication |
| `schema_version_distribution` | Source documents | Prevents mixing V1/V2/V3 semantics |
| `late_source_version_n` | Corrected versions | Timeliness and revision risk |
| `flatten_evaluation_error_n` | Attempts/runs | Infrastructure/parser resource errors, not invalid data |
| `quarantined_child_position_n` | Positions | Has error disposition and evidence |
| `unaccounted_source_position_n` | Positions | Untracked data loss risk |
| `release_without_required_reconciliation_n` | Releases | Critical quality incident |

### 19.3. Separating Counts From Denominators

```text
Known items array parents:         3 / 6 parents
Source positions from known arrays: 4
Valid item source positions:        3 / 4
Distinct output positions:          3 / 4
Output emission rows:               4
Missing positions:                  1
Duplicated source position keys:    1
Parents with unknown items count:   3 / 6
```

Ratios in the example:

- **Parent capture coverage:** `6/6=100%`, assuming the source manifest is accurate.
- **Container type-known coverage:** `3/6=50%`.
- **Validity over known item positions:** `3/4=75%`.
- **Position materialization coverage:** `3/4=75%` **over known positions**.
- **Naive emission count coverage:** `4/4=100%`—**methodologically invalid for drawing conclusions**.

**Never conclude "the entire dataset is 75% valid."** These metrics measure different scopes and dimensions. The 75% validity over known positions **excludes** parents whose arrays could not be inspected, and says nothing about accuracy or timeliness.

### 19.4. Risk-Based Alerting

| Signal | Action and owner |
| --- | --- |
| Source manifest parent missing | Upstream producer/ingest owner; inspect source ledger |
| `items_state` shifts from ARRAY to WRONG_TYPE after deploy | Schema owner; block unapproved version |
| `MISSING_ATTRIBUTE` rate spikes | Producer mapping/contract review |
| `expected_positions=4, distinct_emissions=3` | Flatten engine owner; investigate filter/drop |
| One source path emits two output rows | Transform/idempotency incident |
| Staged SUM(quantity) rises while source valid qty stays flat | Fan-out/join grain alert |
| Source `discounts` null while discount metric reports 0 | Contract/null semantics incident |
| Parser drops malformed JSON prior to raw ledger | Ingestion audit failure |
| Nested branch suddenly hits length 100,000 | Resource/shape anomaly review, bounded processing |
| Source order version changes while run_id stays unchanged | Snapshot/version governance incident |
| Parent capture 100% yet invalid item positions high | Source data validity; do not offset with capture coverage |
| DQ view PASSES yet missing-source anti-join has rows | Release gate/audit consistency incident |
| Transform uses `SELECT DISTINCT sku` to fix duplicates | Data loss risk; review implementation |
| Audit artifact/lineage irretrievable | Evidence service/retention owner |

Group alerts by `run_id,batch_id,source_system,rule_id,reason_code,source_schema_version`. A generic alert saying "10,000 bad items" cannot replace **source versions + paths + evidence refs** during remediation.

## 20. Runbook: Investigating Item Count Drops or Spikes After Flattening

### Step 1 — Define Scope and Grain

Record `run_id, source manifest, cutoff, schema, rule version, parent IDs, and target table grain`. Clarify whether the mismatch involves:

- Parent documents?
- Item **array positions**?
- Valid business item rows?
- Discount positions?
- Shipments?
- Joined presentation rows?
- Distinct business SKUs?
- Processing attempts?

If one system compares **distinct SKUs** against **item positions**, a difference may be semantically valid rather than data loss. Conversely, `COUNT(DISTINCT order_id)` cannot detect duplication at item grain.

### Step 2 — Reconcile the Source First

1. Confirm the finalized source manifest has authority/version.
2. Anti-join expected parent IDs/versions against captured raw.
3. Inspect duplicate source envelopes/retries and raw object versions.
4. Compare raw bytes vs parser output if the parser may be dropping malformed records.
5. Inspect anomalous files/partitions/days/tenants: losing an entire source leaves no child paths in output tables to clue you in.

If parents are missing prior to flattening, **do not blame item expansion** before investigating producer/ingestion.

### Step 3 — Inspect Raw Structure Without Silently Coercing Nulls

```text
items array nonempty / empty / missing / JSON null / wrong type
discounts for each item
shipments at parent level
scalar validity / parse failures
raw schema version and path format version
```

Parents O-102, O-103, and O-105 require distinct reasons. Never lump them into a single `"items=0"` bucket.

### Step 4 — Reconcile Source Positions

Run:

1. Expected parent vs captured parent anti-join.
2. Container profile/expected positions.
3. Expected position vs output anti-join.
4. Output duplicate source position `HAVING COUNT(*)>1`.
5. Output unexpected position anti-join.
6. Field extraction validity and content fidelity against raw node/version.
7. Nested discount and sibling shipment cardinalities separately.
8. Business aggregates **before** cross-grain joins.

For H1, you must surface **O-104/items[1] missing in staging** and **O-100/items[0] emitted twice**. Never run `COUNT(*)` and close the incident because `4=4`.

### Step 5 — Distinguish Root Causes

```text
Finding: MISSING_ITEM_POSITION_IN_OUTPUT
Hypothesis A: filter WHERE sku IS NOT NULL
Hypothesis B: malformed element silently skipped
Hypothesis C: transaction failed on one child row

Finding: DUPLICATE_SOURCE_POSITION_EMISSION
Hypothesis A: retry after ack lost
Hypothesis B: item × shipment join fan-out
Hypothesis C: sink idempotency key missing version
```

Gather **SQL plans/transform builds, source paths, attempts/checkpoints, staging rows, and sanitized logs** to verify. **A detected reason code is not itself the root cause.**

### Step 6 — Controlled Remediation and Re-Reconciliation

- If raw is defective, the producer issues a correction/new version or signed manifest amendment.
- If the transform is defective, fix the mapping/SQL/Java **under a new rule version**, creating a new run against the **pinned raw snapshot** to measure differences.
- If retries caused duplicates, fix idempotency/commit ordering and log conflict/replay evidence.
- If nested joins caused fan-out, split tables by grain or pre-aggregate, and add regression tests.
- If business data is invalid, retain source positions + quarantine dispositions and clear publication policies.
- Reconcile parents/positions/nested children, numeric totals, uniqueness, schema, timeliness, and impacted downstream datasets.

Never overwrite a FINALIZED run H1. Create H2/R2 with `supersedes_run_id` comparing **same source + rule** or documenting what changed; notify consumers if a prior release needs correction/retraction.

### Step 7 — Postmortem

Record **exact grain-specific impact**: lost parents, missing child positions, excess multiplied rows, misstated quantities/amounts, affected business users, and start/end windows. Add regression tests for the triggering shape, not only for always-nonempty `items` arrays.

## 21. Security, Provenance, and Reproducibility

### 21.1. Unvalidated Sources May Contain PII

Never log full JSON trees or serialized error rows into alerts:

```java
// Anti-pattern:
// log.error("Invalid nested JSON: " + completeRawPayload);
// metrics.tag("customer_email", rawEmail);
```

Replace with:

```json
{
  "run_id": "H1",
  "source_order_ref": "restricted:raw/H1/O-104/V1",
  "source_json_path": "$.items[1]",
  "rule_id": "DQ.HIER.ITEM_NODE_VALID",
  "reason_code": "INVALID_ELEMENT_TYPE",
  "affected_source_position_n": 1,
  "evidence_ref": "restricted:findings/H1/F-ITEM-O-104-1"
}
```

Depending on the system, paths themselves may embed **sensitive key names**; source refs and record IDs may also carry internal identifiers. Broad dashboards need only counts, reason codes, and authorized refs; raw access must go through **RBAC/ABAC, audit logs, and retention controls**.

### 21.2. Integrity Evidence Must Match Representation

```text
source raw bytes + immutable object version
    -> raw SHA-256 from authorized manifest
    -> parser build and JSON tokenization policy
    -> normalized JSON tree + canonicalization version
    -> source-position ledger with path
    -> flattened outputs + evidence fingerprints
    -> expected-vs-output reconciliation
    -> release decision
```

**A self-computed SHA-256 proves neither business accuracy nor legitimate origin.** Digests must bind to **source authority, snapshot, representation, and signature/attestation when required**. Parsing raw JSON into JSONB may canonicalize/drop byte-level details; comparing two hashes is valid only when **both sides hash the exact same representation**.

### 21.3. Conditions for Reproducibility

Re-running H1 requires:

```text
source manifest and expected parent identities
immutable raw files/versions and allowed access
parser/normalizer build + schema versions
flatten SQL/Java build and rule versions
reference tables and applicable policies as-of
array position/path semantics
run ID, cutoff and source ledger
output staging/final dispositions + findings/artifacts
```

Once raw data exceeds valid retention, explanations can rely only partially on surviving aggregate evidence. Record **`REPLAY_LIMITED/EVIDENCE_EXPIRED`** rather than promising exact replay or unlawfully restoring deleted data.

### 21.4. Separating Rule Changes From Release Authority

If an operator can flip `filter_invalid_items=true`, shrink the denominator, and publish immediately without policy review, dashboards can artificially jump to "100% valid." Segregate roles:

- **Source producer:** authorized to publish/correct versioned raw data.
- **Data engineer:** implements tested transforms in CI, cannot silently alter approved rules.
- **Data steward:** reviews findings and proposes dispositions.
- **Policy owner:** approves grain, null semantics, and mandatory gates.
- **Release approver:** signs off on full or provisional scope conditions.
- **Auditor:** inspects authorized history per purpose, cannot alter evidence.

## 22. PostgreSQL: Evidence-Based Quality Decisions

A metrics table showing `parent_coverage=100%` and `emission_count=expected_position_count` may look great, yet wrong container types or duplicated source positions make it **unfit for release**. We must compare **independent lines of evidence** and emit an explicit blocking outcome.

### 22.1. Run-Level Decision With Structural Hard Gates

```sql
WITH parent_capture AS (
    SELECT
        COUNT(*) AS expected_parent_n,
        COUNT(*) FILTER (
            WHERE r.source_order_id IS NULL
        ) AS missing_parent_n
    FROM dq_hier_expected_parents AS e
    LEFT JOIN dq_hier_raw_documents AS r
      ON r.run_id = e.run_id
     AND r.source_order_id = e.source_order_id
     AND r.source_version_id = e.source_version_id
    WHERE e.run_id = 'H1'
),
container_quality AS (
    SELECT
        COUNT(*) FILTER (
            WHERE expected_item_positions IS NULL
        ) AS unknown_item_container_parent_n
    FROM dq_hier_container_profile
    WHERE run_id = 'H1'
),
item_quality AS (
    SELECT
        COUNT(*) AS known_item_position_n,
        COUNT(*) FILTER (
            WHERE item_state <> 'VALID'
        ) AS invalid_item_position_n
    FROM dq_hier_item_validated
    WHERE run_id = 'H1'
),
missing_positions AS (
    SELECT COUNT(*) AS missing_item_position_n
    FROM dq_hier_item_positions AS s
    LEFT JOIN dq_hier_item_emissions AS o
      ON o.run_id = s.run_id
     AND o.source_order_id = s.source_order_id
     AND o.source_version_id = s.source_version_id
     AND o.item_pos_0 = s.item_pos_0
    WHERE s.run_id = 'H1'
      AND o.emission_id IS NULL
),
duplicate_positions AS (
    SELECT COUNT(*) AS duplicate_source_position_n
    FROM (
        SELECT
            run_id, source_order_id,
            source_version_id, item_pos_0
        FROM dq_hier_item_emissions
        WHERE run_id = 'H1'
        GROUP BY
            run_id, source_order_id,
            source_version_id, item_pos_0
        HAVING COUNT(*) > 1
    ) AS d
),
unexpected_positions AS (
    SELECT COUNT(*) AS unexpected_item_position_n
    FROM dq_hier_item_emissions AS o
    LEFT JOIN dq_hier_item_positions AS s
      ON s.run_id = o.run_id
     AND s.source_order_id = o.source_order_id
     AND s.source_version_id = o.source_version_id
     AND s.item_pos_0 = o.item_pos_0
    WHERE o.run_id = 'H1'
      AND s.item_pos_0 IS NULL
)
SELECT
    r.run_id,
    p.expected_parent_n, p.missing_parent_n,
    c.unknown_item_container_parent_n,
    i.known_item_position_n,
    i.invalid_item_position_n,
    m.missing_item_position_n,
    d.duplicate_source_position_n,
    u.unexpected_item_position_n,
    CASE
        WHEN p.missing_parent_n > 0
          OR c.unknown_item_container_parent_n > 0
          OR i.invalid_item_position_n > 0
          OR m.missing_item_position_n > 0
          OR d.duplicate_source_position_n > 0
          OR u.unexpected_item_position_n > 0
            THEN 'BLOCKED_MANDATORY'
        WHEN p.expected_parent_n = 0
          OR r.source_manifest_state <> 'FINALIZED'
          OR r.run_state <> 'FINALIZED'
            THEN 'INDETERMINATE_CONTEXT_NOT_READY'
        ELSE 'STRUCTURE_GATES_PASSED_PENDING_OTHER_DQ'
    END AS structure_decision
FROM dq_hier_runs AS r
CROSS JOIN parent_capture AS p
CROSS JOIN container_quality AS c
CROSS JOIN item_quality AS i
CROSS JOIN missing_positions AS m
CROSS JOIN duplicate_positions AS d
CROSS JOIN unexpected_positions AS u
WHERE r.run_id = 'H1';
```

**Fixture expectation:** `expected_parent_n=6`, `missing_parent_n=0`, `unknown_item_container_parent_n=3`, `known_item_position_n=4`, `invalid_item_position_n=1`, `missing_item_position_n=1`, `duplicate_source_position_n=1`, `unexpected_item_position_n=0`; verdict **`BLOCKED_MANDATORY`**.

**Important limitation:** This query encodes an **assumed policy**: every parent must have a valid `items` array, every item position must be a valid business object, and each must materialize exactly once. An organization might quarantine invalid items while publishing valid ones under an explicit scope/label; in that case, policies and metrics must separate **dispositions vs published valid-items**. Never treat this query as a complete final release gate, as it omits hard gates for **discounts/shipments, schema/field fidelity, identity/currency/timeliness, artifact verification, permissions, and approvals**. Clean runs intentionally return **`STRUCTURE_GATES_PASSED_PENDING_OTHER_DQ`**.

### 22.2. Good Reconciliation Cannot "Self-Pass"

Wrong:

```sql
SELECT
    COUNT(*) AS expected_items,
    COUNT(*) AS actual_items
FROM already_flattened_items;
```

Both columns read from **the exact same output table**, so they always match. Correct:

```text
Expected parents <- signed source manifest/source ledger
Expected child positions <- raw immutable snapshot (array lengths)
Actual emitted positions <- transform staging/target and attempts
Actual values <- parsed/materialized rows and raw field provenance
Final disposition <- policy + expected rule evidence coverage
```

This is **independent reconciliation against an authoritative source**, not self-validation from output.

### 22.3. Release Decisions Must Preserve Unknown Reasons Too

Suppose a run shows:

```text
confirmed duplicate position = 1
confirmed missing position = 1
unknown parent array cardinality = 3
confirmed invalid element = 1
```

The system may return `BLOCKED_MANDATORY` due to the two verified transform failures, while **still preserving the three unknown parents** and the invalid node. Never drop secondary reason codes just because a hard gate already FAILED. If a run has only unknowns and no confirmed FAILs, the proper status is **INDETERMINATE**, not PASS or silently `unknown=0`.

## 23. Applying These Controls to XML, Avro, Protobuf, and Nested Parquet

**The core problem is not JSON-specific.** Many formats feature trees, repeated fields, maps, nullability, and evolution rules. Preserve cardinality/grain/lineage under **the source format's exact semantics** rather than mechanically copying `jsonb_array_elements` syntax.

| Format | Where elements get lost or duplicated | Appropriate control |
| --- | --- | --- |
| **XML** | Repeated elements, namespaces, attributes vs element text, empty elements, mixed content | Namespace-aware parser, XPath/source position, exact element count, raw refs |
| **Avro** | Arrays/maps/unions, nullable union branches, writer–reader schema evolution | Writer/reader schema IDs, array ordinals, union branch, compatibility evidence |
| **Protobuf** | Repeated fields, `oneof`, proto presence semantics, map fields | Descriptor/version, field presence policy, repeated index/key, unknown-field handling |
| **Parquet nested** | LIST/MAP groups, definition/repetition levels, row-group filtering, null vs empty arrays | Physical schema/version, row/element counts, full/partial scan evidence |
| **Document databases** | Embedded documents, arrays, change streams, upserts | Document revision, source key, positional lineage, CDC operation semantics |
| **Graph/tree exports** | Nodes with multiple parents, cycles, or shared references | Graph identity, explicit edge list, cycle policy; do not assume single-parent tree |

### 23.1. XML: An Empty Element Is Not an Absent Element

```xml
<order id="O-300">
  <items/>
</order>
```

This is a **present-yet-empty `items` element**, distinct from omitting `<items>`. However, one XML schema may define `<items/>` as a **0-child container**, while another XML mapper converts it to an empty string. Record **schema/namespace/version and parser policy** so converting XML to JSON before flattening does not erase that distinction.

### 23.2. Avro/Protobuf: Field Presence and Default Values

An omitted field may be returned by the reader as a schema **default value**. If a mapper sees `0` or `[]` after deserialization, it may not know whether that value was **actually transmitted** or **filled by default**. Understand **presence semantics**, union/oneof branches, and schema versions; never evaluate field completeness solely off defaulted objects.

### 23.3. Parquet Nested: Row Counts Do Not Count Elements

A Parquet file has 100 **parent rows**, each containing variable-length arrays. `row_count=100` from metadata **does not mean 100 item positions**. For LIST/MAP, verify definition/repetition levels, null/empty semantics, and exact **physical/logical schemas**. Reading the footer successfully does not guarantee every page/row group is readable; explicitly distinguish **full parse vs sampled/metadata-only**.

### 23.4. Not Every Nested Structure Is a True Tree

A graph with shared nodes:

```text
Parent A -> Node X
Parent B -> Node X
```

Flattening every path emits Node X **twice at edge/path grain**, yet it is **one entity by node identity**. Either count can be valid once grain is defined; the mistake is claiming "X was duplicated" without knowing whether you are counting **edges** or **distinct nodes**. For cycles, enforce depth/visited-set guards per contract rather than expanding infinitely.

## 24. Test Suite to Catch Loss and Duplication When Flattening

Tests should run across **raw capture/parser**, **flatten staging**, **final target**, **reconciliation**, and **release policy**—never just a single `COUNT(*)` query on the final table.

| ID | Scenario | Expected outcome / criterion |
| --- | --- | --- |
| T01 | Manifest has 6 parents, all 6 captured | Parent coverage=6/6, yet child quality remains open |
| T02 | Manifest has 6 parents, raw captures 5 | Expected-parent anti-join catches missing source version |
| T03 | Raw contains unmanifested parent | Unexpected source parent alerted, denominator not auto-adjusted |
| T04 | Parent has `items=[]` | Retain parent; known item positions=0 |
| T05 | Parent has `items=null` | EXPLICIT_JSON_NULL, do not report "0 valid items" |
| T06 | Parent omits `items` | MISSING_ATTRIBUTE, distinct from JSON null |
| T07 | Parent has `items={}` | WRONG_TYPE, do not treat as one item or empty array |
| T08 | Parent has `items:[null]` | One source position, node INVALID_ELEMENT_TYPE |
| T09 | Parent has `items:[42]` | One source position, invalid node, not filtered out |
| T10 | Parent has `items:[{}]` | One position, missing required fields emit findings |
| T11 | Array has item A at pos0, B at pos1 | Position IDs 0/1; SQL WITH ORDINALITY minus 1 |
| T12 | Source has two items with same SKU | Two valid source positions, no `DISTINCT sku` |
| T13 | `quantity="2"` when contract allows only JSON number | INVALID_QUANTITY, no silent text cast |
| T14 | Quantity=2.5 or -1 under positive integer contract | INVALID_QUANTITY |
| T15 | Minor-unit amount overflows integer range | Safe parse/check without overflow; finding or resource-safe error |
| T16 | Item has empty discount array | Expected discount positions=0, retain item |
| T17 | Item `discounts=null` | Distinct state; N/A only if allowed by contract |
| T18 | Item not an object yet holds array position | Retain item position; nested discount container does not become [] |
| T19 | Discounts array contains JSON null element | Retain discount position and invalid finding |
| T20 | Discounts has 2 positions under item A | Both discount rows linked to item A's `item_pos` |
| T21 | Two sibling arrays items=2, shipments=2 | Parent-only join fans out to 4 rows, not 4 real items |
| T22 | Item A has 2 discounts, B has 0, shipments=2 | Three-way LEFT JOIN yields 6 rows, fan-out alert |
| T23 | Sum O-100 quantity at source item grain | 3, not 10 |
| T24 | Sum O-100 discounts at discount grain | 150, not 300 |
| T25 | O-100 gross/discount/net | 4000/150/3850 minor units under assumed contract |
| T26 | Join per-grain aggregates for items/discounts/shipments | One row per order, zero multiplication |
| T27 | Staging drops O-104/items[1] | Expected→output anti-join returns exact path |
| T28 | Staging double-emits O-100/items[0] | `HAVING COUNT(*)>1` detects 2 attempts |
| T29 | One missing + one duplicate yields output rows=expected=4 | Totals-only test fails to catch; set-based reconciliation FAILS |
| T30 | Output contains source pos9 when source only has pos0..1 | Output→expected anti-join flags unexpected |
| T31 | Output has pos0 right yet wrong extracted SKU | Content fidelity check FAILS even if position coverage PASSES |
| T32 | Source pos0 emits two rows with different quantities | Conflict and comparison flagged; no silent dedup |
| T33 | Retry same run/source pos with identical content | Idempotent replay; does not multiply findings or final rows |
| T34 | Retry same key with differing SHA256/fingerprint | CONFLICTING_TRANSFORM_RESULT |
| T35 | `DISTINCT sku` deletes two genuine items sharing SKU | Test confirms source position loss |
| T36 | Parent missing while remaining items all materialize | Parent capture FAILS, do not report end-to-end 100% |
| T37 | 3 parents have unknown item-container and 4 known positions | Keep unknown parent count separate; never coerce to 0 positions |
| T38 | `expected_positions=0` from valid empty arrays | Position coverage N/A per policy, not auto 100% |
| T39 | `expected_positions=NULL` from missing items | INDETERMINATE/INVALID, distinct from valid empty |
| T40 | One item has two findings on same source path | Finding count differs from distinct affected position count |
| T41 | Same source event version arrives in 3 attempts | Source record count does not triple |
| T42 | Raw JSON contains duplicate object keys | Detected per parser/raw policy prior to JSONB canonicalization |
| T43 | JSON object map has key `line/a` | JSON Pointer escapes to `line~1a` |
| T44 | JSON object map has key `line~b` | JSON Pointer escapes to `line~0b` |
| T45 | Array reorders V1→V2, stable business line IDs | Never compare ordinals across versions as stable entity IDs |
| T46 | Multi-branch nested departments→teams→members | Leaf key includes full ancestry, not only `member_pos` |
| T47 | Document with massive array | Resource limits + evidence/controlled abort, no OOM |
| T48 | Valid JSON payload yet schema V3 turns items into a map | Version-aware mapping, do not run V2 array rules |
| T49 | CDC PATCH event updates only item L2 | Never treat patch as full snapshot missing other items |
| T50 | Late correction adds item after cutoff | New run/source snapshot, preserve original timeliness evidence |
| T51 | CDC tombstone deletes parent | Retract/close children under versioned policy |
| T52 | V2 arrives before V1 | Source sequence/ordering prevents latest from regressing |
| T53 | XML `<items/>` vs absent element | Parser/schema distinguishes presence vs empty |
| T54 | Protobuf default 0 when field absent | Presence semantics verified via descriptor/version |
| T55 | Parquet parent rows=100, nested arrays vary in length | Never use 100 as child row count |
| T56 | Graph node X has two edges from two parents | Distinct node vs edge/path grain counted accurately |
| T57 | Output artifact irretrievable or retention expired | INCOMPLETE_EVIDENCE/REPLAY_LIMITED, never false PASS |
| T58 | Raw contains PII inside invalid nested node | Alerts sanitized, raw refs enforce ACL/retention |
| T59 | Run FINALIZED then correction arrives | New run with supersession; never overwrite history |
| T60 | All structure gates PASS yet business accuracy unrun | `STRUCTURE_GATES_PASSED_PENDING_OTHER_DQ`, hold final publish |

### 24.1. Testing SQL and Java on the Same Fixture

To guarantee parity between implementations, use identical **approved source document versions** and rules:

1. Same `run_id=H1`, six parent envelopes, schema `orders-json-v2`, and cutoff.
2. Same `items` container breakdown: **2 NONEMPTY, 1 EMPTY, 1 MISSING, 1 JSON_NULL, 1 WRONG_TYPE**.
3. Same 4 item source positions: O-100/0, O-100/1, O-104/0, O-104/1.
4. Same 3 valid item business nodes, 1 invalid null node.
5. Same 2 discount positions, 3 shipment positions, kept in two separate branches.
6. Same extraction contract: nonblank SKU string; positive integer quantity; non-negative integer minor-unit price.
7. Same staging defect: 4 emission rows, 3 distinct source positions, 1 missing, 1 duplicate key, 1 extra duplicate row, 0 unexpected.
8. Same valid quantity sum computed at **source item grain** rather than on a fanned-out presentation.
9. Same rule versions, source path format, and provenance; differences in JSON number/Unicode/NULL handling must be surfaced, never picking whichever engine reports fewer errors.
10. If SQL views and Java flatteners disagree, emit `PARSER_OR_FLATTEN_PARITY_MISMATCH` with paths/versions/evidence prior to publishing.

**Hands-on limitation:** The Java demo uses hand-constructed Maps/Lists, whereas the SQL fixture uses JSONB. They demonstrate **post-parse logic parity**, not byte-for-byte parser parity over raw JSON bytes. To test byte-level parser parity, use raw fixtures and a dedicated parser/decoder verified against the source format policy.

### 24.2. Property-Based and Mutation Tests

A robust test suite can automatically generate:

- Random arrays of length 0…N, null entries, wrong types, and omitted fields.
- Deeply nested levels and sibling arrays with independent cardinalities.
- Element reordering preserving raw version; altered business IDs across versions.
- Duplicate delivery attempts and conflicting payloads under the same key.
- Output mutated to intentionally **drop one position**, **duplicate one position**, **swap two values**, or **inject a phantom position**.
- Source corrections altering array lengths and element ordering between runs.

**Properties** to assert:

```text
For each source array with valid type:
  number of enumerated source positions
  == array length (including null/invalid entries).

For each settled position output:
  source parent version/path exists,
  and exactly one final disposition is recorded.

For each invalid/unparsed position:
  source identity and reason evidence survive.

For separate sibling arrays:
  per-grain totals do not change merely because
  another sibling array gets more elements.

For retry of same source position:
  logical outcome is idempotent or conflict is raised;
  no silent extra business rows.
```

An essential mutation test: **add a new shipment to O-100 while keeping items unchanged**. `item_position_n`, `SUM(item.quantity)`, and `SUM(discount.amount)` **must remain identical**. If they change, downstream is aggregating at the **wrong grain** or multiplying via joins.

## 25. Practice Exercises

### 25.1. Problem A — Reading Source and Denominators Correctly

Given PostgreSQL fixture `H1` (O-100…O-105) and a policy requiring `items` to be an array:

1. How many parent versions are expected and captured? What is the parent capture coverage?
2. Which parents have `items` as ARRAY_NONEMPTY, ARRAY_EMPTY, EXPLICIT_JSON_NULL, MISSING_ATTRIBUTE, and WRONG_TYPE?
3. What is the total count of **known item positions**? Why is it not the parent count?
4. How many item positions are valid at business-item grain? Which position is invalid, and at what source path?
5. Compute **known-container parent coverage**, **valid item position percentage**, and **unknown-container parent count**.
6. If O-101 has `items=[]`, does that mean an order is allowed to have zero items, or only that `items`'s schema type is valid?
7. Why must O-102 (`items=null`) and O-103 (missing `items` field) be kept as separate states even though `->>` returns SQL NULL for both?
8. For O-105 where `items` is an object, can we "auto-fix" it by wrapping the object in a one-element array? When is such a conversion permissible?

### 25.2. Problem B — Preventing Fan-Out in SQL

For O-100 with 2 items (A quantity 2, B quantity 1), A having 2 discounts (100, 50), and the order having 2 shipments:

9. If we LEFT JOIN items→discounts and shipments by parent, why are there 6 rows?
10. What is `SUM(quantity)` on that joined table, and what is the true value at item grain?
11. What is `SUM(discount.amount_minor)` on that joined table, and what is the true discount total?
12. What are the gross item amount and net amount in minor units if discounts apply once?
13. Write SQL calculating the right quantity at item grain without joining shipments/discounts beforehand.
14. Write SQL aggregating shipments in a separate CTE by parent before joining shipment counts onto item aggregates.
15. If shipment S-3 is added to O-100, do the true quantity and total discount change? If a report changes, what is the likely cause?
16. If SKU A appears at two distinct item positions, can `SELECT DISTINCT sku` fix duplication?

### 25.3. Problem C — Staging Drops One, Duplicates One

Table `dq_hier_item_emissions` intentionally holds four rows yet only three distinct source positions:

17. List the source positions in raw and the positions in staging.
18. Why can `COUNT(*)` equal 4 in both source and staging while errors still exist?
19. Which source position was lost? Write an expected-positions LEFT JOIN staging query to catch it.
20. Which position was duplicated? Write a `GROUP BY ... HAVING COUNT(*)>1` query.
21. How many excess duplicate emission rows, distinct output positions, and unexpected positions exist?
22. Write an output LEFT JOIN source query to catch "phantom" positions.
23. If output keeps all four keys yet alters O-100/pos0's quantity from 2 to 20, will cardinality checks catch it? What else is needed?
24. If output retains only `item_state='VALID'` rows, how do you prove an invalid item was not silently lost?

### 25.4. Problem D — Lineage, Versioning, and Lifecycle

25. From fixture `dq_hier_findings`, how many findings, affected parent versions, and transform findings exist? Why do those numbers differ?
26. If one source item has two field errors, it can generate two findings—how many distinct affected item positions does it count as?
27. Specify the keys needed for an item source position and a discount source position. Why is SKU alone insufficient?
28. If a producer reorders items in V2, should `item_pos_0` be compared across V1 and V2 as a stable entity ID?
29. When a JSON object map has keys `line/a` and `line~b`, how does JSON Pointer escape each key?
30. If raw JSON text contains duplicate object keys before casting to JSONB, where must the control check occur?
31. If a consumer retries the same source position with identical content, how is it handled? What if content differs?
32. When a source correction changes an order after the deadline, may evidence from the earlier deadline's run be overwritten?

### 25.5. Problem E — Quality System Design

33. A batch has 100 source item positions: 90 valid, 10 invalid fully quarantined and traced. The valid-items output has 90 rows; is this data loss?
34. A transform has 100 expected positions, 100 output rows, and 95 distinct output positions, where 5 were lost and 5 others duplicated. Which metrics expose the exact incident?
35. A set of parents all have verified `items=[]`. How do you display `PositionCoverage` when denominator=0?
36. Compare `MISSING_ATTRIBUTE`, `EXPLICIT_JSON_NULL`, and `ARRAY_EMPTY` regarding the ability to conclude "0 items", taking schema/contracts into account.
37. A CDC `PATCH` event carries only one item. Why must you not conclude other items were deleted from the full snapshot?
38. How can a Protobuf field receiving default `0` or an empty XML element cause data confusion? What evidence must be preserved?
39. A Parquet file has 100 parent rows whose repeated fields vary in length. Why can `row_count=100` not substitute for `item_position_count`?
40. Design a minimal evidence JSON for flatten run H1, including parent/position coverage, missing/duplicate findings, source, rule versions, cutoff, and release decision.

## 26. Guided Answers and Explanations

### 26.1. Problem A — Questions 1–8

1. Manifest expects **6 parent versions**, raw captures **6**: `parent_capture=6/6=100%`. This measures **parent ingestion only**, not item structure validity.
2. `ARRAY_NONEMPTY`: O-100 and O-104. `ARRAY_EMPTY`: O-101. `EXPLICIT_JSON_NULL`: O-102. `MISSING_ATTRIBUTE`: O-103. `WRONG_TYPE`: O-105. Classified via `?` and `jsonb_typeof`.
3. **4 known item positions**: O-100 has 2, O-101 has 0, O-104 has 2. Item position count is the sum of lengths across **valid arrays**, not the order count.
4. **3 valid item positions**: O-100/pos0 (A), O-100/pos1 (B), O-104/pos0 (C). **1 invalid position**: O-104/`$.items[1]` is JSON null. Never drop that position.
5. Known-container parent coverage `3/6=50%`; valid item positions `3/4=75%`; unknown/invalid item-container parents **3**. These metrics describe **different scopes**; do not combine them or state overall "quality=75%."
6. `items=[]` only means **the field is an array of 0 positions**. If a business rule demands at least one item, the order still FAILS that business rule even if schema validity PASSES.
7. O-102 has key `items` set to JSON null; O-103 **lacks the key**. That difference matters for patching, defaults, and producer accountability; check `raw_doc ? 'items'` together with `jsonb_typeof`.
8. Never auto-wrap an object into an array while the contract requires an array. Such normalization is permitted only under an **approved schema evolution/mapping rule**, preserving source version, transform provenance, and clear expected-position rules alongside raw evidence.

### 26.2. Problem B — Questions 9–16

9. Item A has 2 discounts × 2 shipments = 4 joined rows; B has 0 discounts, so LEFT JOIN produces one placeholder × 2 shipments = 2; total **6**. That reflects **cross-grain joining**, not 6 items.
10. Wrong sum is `A quantity 2×4 + B quantity 1×2 = 10`. Correct item-grain sum is `2+1=3`.
11. Discounts 100 and 50 are doubled by the two shipments, joined sum=**300**, while true=**150**.
12. Gross `2×1000 + 1×2000 = 4000` minor units. Assuming discounts apply once, net `4000−150=3850` minor units.
13. Aggregate at item grain only:

```sql
SELECT
    source_order_id,
    SUM(quantity_value) AS total_quantity
FROM dq_hier_item_validated
WHERE run_id = 'H1'
  AND source_order_id = 'O-100'
  AND item_state = 'VALID'
GROUP BY source_order_id;
```

Expected `total_quantity=3`.

14. Aggregate shipments separately before joining:

```sql
WITH items AS (
    SELECT run_id, source_order_id, source_version_id,
           SUM(quantity_value) AS total_quantity
    FROM dq_hier_item_validated
    WHERE item_state = 'VALID'
    GROUP BY run_id, source_order_id, source_version_id
),
shipments AS (
    SELECT run_id, source_order_id, source_version_id,
           COUNT(*) AS shipment_count
    FROM dq_hier_shipment_positions
    GROUP BY run_id, source_order_id, source_version_id
)
SELECT
    i.source_order_id,
    i.total_quantity,
    COALESCE(s.shipment_count,0) AS shipment_count
FROM items AS i
LEFT JOIN shipments AS s
  ON s.run_id = i.run_id
 AND s.source_order_id = i.source_order_id
 AND s.source_version_id = i.source_version_id
WHERE i.run_id='H1' AND i.source_order_id='O-100';
```

Expected **quantity=3** and **shipment_count=2**; zero fan-out.

15. Adding S-3 without changing items or discounts leaves **quantity at 3 and discount at 150**. If reports shift, suspect a sibling-array join or a post-join `SUM`.
16. No. Two item positions sharing an SKU can be **two genuine line items**. `DISTINCT sku` causes source position loss; rely on parent version + ordinal or a producer-verified business line ID.

### 26.3. Problem C — Questions 17–24

17. Raw positions: `O-100/0`, `O-100/1`, `O-104/0`, `O-104/1`. Staging: `O-100/0` **twice**, `O-100/1` once, `O-104/0` once, **no O-104/1**.
18. One **duplicate** masks one **missing**: total rows remain 4. Reconciliation must verify the **set of source-position IDs**, not row totals alone.
19. Anti-join:

```sql
SELECT
    s.source_order_id,
    s.item_pos_0,
    s.source_json_path
FROM dq_hier_item_positions AS s
LEFT JOIN dq_hier_item_emissions AS o
  ON o.run_id = s.run_id
 AND o.source_order_id = s.source_order_id
 AND o.source_version_id = s.source_version_id
 AND o.item_pos_0 = s.item_pos_0
WHERE s.run_id='H1'
  AND o.emission_id IS NULL;
```

Expected O-104/pos1.

20. Group-by:

```sql
SELECT
    source_order_id, source_version_id,
    item_pos_0, COUNT(*) AS emission_n
FROM dq_hier_item_emissions
WHERE run_id='H1'
GROUP BY source_order_id, source_version_id, item_pos_0
HAVING COUNT(*) > 1;
```

Expected O-100/pos0 with `emission_n=2`.

21. **1 extra duplicate row**, **3 distinct output positions**, **0 unexpected positions**. There is **1 duplicated position key**, distinct from the 2 rows carrying that key.
22. Reverse anti-join:

```sql
SELECT
    o.emission_id, o.source_order_id,
    o.source_version_id, o.item_pos_0
FROM dq_hier_item_emissions AS o
LEFT JOIN dq_hier_item_positions AS s
  ON s.run_id = o.run_id
 AND s.source_order_id = o.source_order_id
 AND s.source_version_id = o.source_version_id
 AND s.item_pos_0 = o.item_pos_0
WHERE o.run_id='H1'
  AND s.item_pos_0 IS NULL;
```

Expected **0 rows** in the fixture.

23. No. Cardinality/set matching still PASSES even with wrong values. **Source-element fidelity** is needed: verify quantity/SKU against the exact raw node/path and schema version, or check an authoritative canonical-representation fingerprint plus rule findings.
24. Keep a **source positions ledger** covering both valid and invalid positions plus **quarantine findings** for invalid ones. The valid-items business table has 3 rows, while the ledger proves 4 source positions existed and documents the invalid disposition at O-104/pos1.

### 26.4. Problem D — Questions 25–32

25. **6 findings**, **5 affected parent versions** (O-100, O-102, O-103, O-104, O-105), **2 transform findings** (missing O-104/pos1 and duplicated O-100/pos0). O-104 triggers more than one finding, so finding count differs from affected parent count.
26. One source item position with two field errors remains **1 distinct affected position**, though it may generate **2 findings**. Metrics must state their grain.
27. Item key: `(run_id,parent_source_version,items_array_path,item_pos_0)`. Discount key: item key + `discount_pos_0`. SKU alone fails because identical SKUs can appear at multiple positions.
28. No. Ordinals are stable only within **the same source version**; V2 can reorder them. Use a verified line/business ID or provenance-tracked mapping across versions.
29. `line/a` becomes `line~1a`, `line~b` becomes `line~0b`. Paths become `/item_by_id/line~1a` and `/item_by_id/line~0b`.
30. Detection and policy enforcement must run **before parser/JSONB canonicalization strips duplicate object keys**. Store raw bytes/digest, parser version, and reason code; typically reject or review per contract.
31. Same logical key with **identical source/output content fingerprints** is an idempotent retry. **Differing payload/outcome/fingerprint** is a conflict requiring investigation—never silently `ON CONFLICT DO NOTHING` or overwrite.
32. No. Retain the prior deadline's run with its source version, as-of timestamp, and outcome, and open a **new run/snapshot** linked by supersession; historical timeliness SLA remains intact.

### 26.5. Problem E — Questions 33–40

33. Not necessarily transform loss if **all 100 distinct source positions are accounted for**—90 valid dispositions and 10 invalid/quarantined dispositions with evidence—and policy authorizes valid-only publishing. However, **100% raw validity** is false; raw validity is 90/100.
34. At least `expected_position_n=100`, `output_row_n=100`, `distinct_output_position_n=95`, `missing_source_position_n=5`, `duplicated_source_position_key_n=5`, `extra_duplicate_emission_rows=5`, and `unexpected_position_n`. Seeing only 100=100 misses the incident.
35. `PositionCoverage=N/A` when **expected known positions legitimately equal 0**. Retain empty-array parent evidence; never auto-report 100% or FAIL due to division by zero.
36. `MISSING_ATTRIBUTE`: key absent; `EXPLICIT_JSON_NULL`: key present with null; `ARRAY_EMPTY`: verified length-0 array. Only `ARRAY_EMPTY` proves **0 positions in the source array**; interpreting the first two as N/A/0 requires an authoritative schema/policy.
37. A PATCH is **a delta**, not automatically a full snapshot. Operation semantics, `base_version`, and sequence are needed to merge properly or close prior versions; never delete items absent from a single-item update fragment.
38. **Protobuf:** default 0 may come from absence under field presence semantics; keep descriptor/version/presence evidence. **XML:** `<items/>` is a present empty element, distinct from omission; keep namespace/schema/parser policy and source path.
39. Parquet row counts only count parent rows; nested LISTs contain **0, 1, or n positions per parent** alongside null/empty levels. Definition/repetition semantics, full/partial parse evidence, and expected element counts are required.
40. A minimal evidence envelope (replace mock refs with authoritative refs in production):

```json
{
  "run_id": "H1",
  "batch_id": "orders-20261209",
  "source_manifest_ref": "restricted:manifest/orders-20261209-v1",
  "source_manifest_state": "FINALIZED",
  "source_snapshot_ref": "restricted:raw-snapshot/H1",
  "source_schema_version": "orders-json-v2",
  "flatten_rule_version": "flatten-v3",
  "evaluation_as_of": "2026-12-10T00:00:00Z",
  "expected_parents": 6,
  "captured_parents": 6,
  "known_item_array_parents": 3,
  "unknown_item_array_parents": 3,
  "known_expected_item_positions": 4,
  "output_emission_rows": 4,
  "distinct_output_source_positions": 3,
  "missing_output_positions": 1,
  "duplicated_source_position_keys": 1,
  "invalid_source_item_positions": 1,
  "unexpected_output_positions": 0,
  "decision": "BLOCKED_MANDATORY",
  "blocking_reasons": [
    "ITEMS_CONTAINER_NOT_ARRAY",
    "INVALID_ITEM_ELEMENT",
    "MISSING_OUTPUT_SOURCE_POSITION",
    "DUPLICATE_OUTPUT_SOURCE_POSITION"
  ],
  "finding_refs": [
    "restricted:findings/H1/missing-O104-pos1",
    "restricted:findings/H1/duplicate-O100-pos0"
  ],
  "evaluation_evidence_ref": "restricted:reconciliation/H1",
  "publication_allowed": false
}
```

**Note:** This JSON holds **mock metadata**. In real products, specify `source object versions/digests`, parser/normalizer builds, expected check rule sets, incident owners, artifact integrity/permissions/retention, and decision actor/approval. Inspecting a JSON blob or self-generated hash alone never proves every source element was verified.

## 27. Implementation Checklist for Loss and Duplication Controls During Flattening

- [ ] Define **business source, batch/snapshot, parent grain, and child grain** before writing transforms.
- [ ] Maintain an **authoritative source manifest** and expected parent versions independent of captured raw or output.
- [ ] Attach source ref, schema version, parser contract, and as-of to raw bytes / immutable object versions.
- [ ] Never treat JSONB canonical text as the raw byte digest if representations differ.
- [ ] Detect duplicate JSON object keys under parser/raw policy **before normalization drops them**.
- [ ] Record full `run_id,rule_version,source_version,raw_ref,cutoff` in evidence.
- [ ] Distinguish **missing attribute, explicit JSON null, empty array, wrong type, and nonempty array**.
- [ ] Never use `COALESCE(NULL,0)` to silently convert unknown cardinality into valid zero.
- [ ] For validly typed arrays, enumerate **all array positions**, including null/wrong-type entries.
- [ ] Assign **0-based ordinals/paths before filtering/validating**; subtract 1 from SQL `WITH ORDINALITY`.
- [ ] Never rely on SQL row order without `ORDER BY`.
- [ ] For dynamic keys, escape JSON Pointer/JSONPath properly and store path format/version.
- [ ] Identify children by **parent source version + full ancestry path/ordinal**, never SKU alone.
- [ ] When cross-revision business IDs are needed, verify namespace, uniqueness, and stability first.
- [ ] Retain a **parent evidence row** even when child arrays are empty or structurally invalid.
- [ ] Never inner-explode and drop `items=[]` parents from parent-level reporting.
- [ ] Use `CROSS JOIN LATERAL` in child-grain views alongside a separate parent profile; if using `LEFT JOIN LATERAL`, track placeholders explicitly.
- [ ] Keep **items, nested discounts, and sibling shipments** in separate grain-specific tables.
- [ ] Never `SUM` quantity/amount directly across a 1:n×1:m join lacking genuine business allocation.
- [ ] Aggregate each branch before joining back to parent or use an authoritative relationship table.
- [ ] Define versioned policies for currency, minor units, numeric scale, and casting/overflow.
- [ ] Never silently drop wrong-type nodes, missing SKUs, or parse failures; retain source-position dispositions/findings.
- [ ] Measure **parent capture coverage** separately from **known-array coverage** and **position coverage**.
- [ ] Measure **distinct source positions**, not merely `COUNT(output rows)`.
- [ ] Anti-join **expected→output** to uncover lost positions.
- [ ] Anti-join **output→expected** to uncover phantom positions.
- [ ] Run `GROUP BY source_position HAVING COUNT(*)>1` to detect duplicate emissions.
- [ ] Verify field fidelity / raw-node fingerprints when counts/keys match yet values might drift.
- [ ] Keep `invalid_position_n` and `unknown_container_parent_n` separate; never auto-report 100% validity.
- [ ] Display `N/A` per policy for valid zero denominators, and `INDETERMINATE` for unknown denominators.
- [ ] Distinguish **source business duplicates**, **transform fan-out**, and **retry duplicates**.
- [ ] Never hide cardinality defects behind `DISTINCT sku` or `DISTINCT` across all columns.
- [ ] Keep attempt IDs and evidence in staging to diagnose duplicates; enforce unique source-position keys and compare-on-conflict in final sinks.
- [ ] Raise a conflict incident instead of `DO NOTHING` when the same logical key carries different content.
- [ ] Log every rule finding with parent source version, full path, reason code, scope/grain, and evidence ref.
- [ ] Count **distinct affected parents/positions** separately from total findings and attempts.
- [ ] Validate nested containers against their exact parent position; never merge discounts from other items.
- [ ] For source object maps, preserve member keys and never treat map key order as identity.
- [ ] For PATCH/CDC sources, apply operation semantics and version ordering before running full-snapshot checks.
- [ ] Tombstones/deletes/retractions must update child lineage and versioned downstream outputs per policy.
- [ ] Late source corrections trigger new snapshots/runs; never mutate FINALIZED history.
- [ ] Govern source/transform schema evolution; never run V2 mappings on V3 sources without migration.
- [ ] For XML/Avro/Protobuf/Parquet, handle field presence, repeated/list/map semantics, and parser limitations.
- [ ] Enforce limits on raw bytes, nesting depth, total nodes, array length, memory, and parser timeout.
- [ ] Never confuse evaluator resource errors with business-validity FAILs.
- [ ] Advance checkpoints per handoff contract only after raw/output/findings/reconciliation are durable or tracked in a durable DQ ledger.
- [ ] Ensure idempotent retry/backfill and transactional/outbox writes so crashes neither drop positions nor multiply output.
- [ ] Require source, position, relationship, and field gates in release policy prior to final publication.
- [ ] For partial valid-only outputs, store **quarantine dispositions** and scope/quality caveats; never claim raw is 100% valid.
- [ ] Dashboards segmented by source/tenant/schema version must show parent coverage, known positions, invalid, missing, duplicates, fan-out, and numeric deltas.
- [ ] Alerts must emit sanitized `run_id,rule_id,source path,reason_code,evidence_ref` with zero raw PII.
- [ ] Evidence storage must enforce versioning, ACL/RBAC, access auditing, and appropriate retention.
- [ ] Report `REPLAY_LIMITED` once valid raw/evidence retention expires rather than claiming full replayability.
- [ ] Add regression tests covering empty/missing/null, sibling arrays, nested discounts, repeated SKUs, retries, reordered arrays, and partial updates.
- [ ] Test **one missing + one duplicated** where total row count still equals expected to guard against fake checks.
- [ ] Test SQL–Java parity against **identical source snapshots and schema/rule versions**, not merely overall scores.
- [ ] Record explicit evidence-backed approvals before publishing or republishing corrections.

## 28. Key Takeaways

**Flattening hierarchical data has no single universal `COUNT(*)` conservation law.** Each source requires clear **grain** definitions: one parent, one item position, one discount position, one shipment position, or one graph edge. Only when **expected element counts, full paths, versions, and relationship rules** are known can we separate **real data loss, accounted filtering, join multiplication, retry duplicates, and source business duplicates**.

Within **DATA_QUALITY**, uphold the chain: **authoritative raw/manifest → per-container state → every array position → valid/error findings → grain-separated outputs → two-way source–target reconciliation → evidence and release decision**. PostgreSQL `LATERAL + WITH ORDINALITY` enumerates positions and anti-joins expose losses/duplicates; Java 17 enables traversal carrying source paths, node states, and reconciliation; and lineage, idempotency, security, and version governance make everything auditable. **Effective flattening does not merely yield queryable tables—it proves no element disappeared or multiplied without reason and evidence.**
