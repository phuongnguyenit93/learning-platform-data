# Validating Element Counts, Nesting Depth, and Size Limits

**Chapter:** Hierarchical Data  
**Module:** `DATA_QUALITY`

An order ingestion service receives JSON containing 12,000 line items instead of a maximum of 500, each with deeply nested promotion lists, while another data stream sends a category tree only 6 levels deep yet millions of elements wide. Both payloads may be **syntactically valid JSON**. Yet they can violate business assumptions, exhaust parsing resources, cause joins to explode into millions of rows, or crash the pipeline before any quality rule runs.

A third event has `items=[]`. That may be **valid** for a draft cart, yet **incomplete** for a paid order. Another document omits the `items` field entirely: that is a different situation from an empty array. Measuring only `COUNT(*)` or checking JSON parse success lets both issues slip through.

This lesson focuses on three control layers for hierarchical structures (JSON, XML, event trees, documents/arrays):

1. **Element counts (*cardinality*):** direct array elements, object properties, total tree nodes, and post-normalization business entities.
2. **Nesting depth:** maximum depth, root-to-node path length, and tree/graph complexity.
3. **Size limits:** wire bytes, decompressed bytes, string sizes, digit counts, element counts, and parse/processing resource consumption.

In `DATA_QUALITY`, the goal is not merely "valid JSON" but evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Learners will practice data profiling, defining rules and metrics, anomaly detection, handling faulty data, pipeline monitoring, and controls using **PostgreSQL/SQL and Java 17+**. Thresholds in examples are **training assumptions** that must be approved by data owners per asset/usage before production rollout.

## Learning Objectives

After completing this lesson, you can:

1. Distinguish **empty arrays, absent properties, `null`, wrong types, and legitimately zero-element collections**.
2. Clearly define **root depth**, **container depth**, **maximum node depth**, array length, object property count, total nodes, and total descendants.
3. Build cardinality rules by **path, entity kind, business status, and schema version** instead of applying one number to every array.
4. Measure tree depth/size without confusing **node depth** with **JSONPath length** or ORM mapping depth.
5. Distinguish **raw wire bytes**, **uncompressed bytes**, **UTF-8 string bytes**, **document serialization size**, **storage size**, and **heap memory**.
6. Recognize risks from **compression bombs, excessive nesting, overly wide arrays, excessive fields, join fanout, and duplicate object keys**.
7. Design a validation sequence from **gateway/stream admission → parser limits → structural DQ rules → business DQ gates**.
8. Write PostgreSQL queries to profile JSONB trees and detect cardinality/depth violations, stating the limits of in-database measurement.
9. Write Java code to inspect hierarchical structures via **iterative traversal**, avoiding unbounded recursion.
10. Build evidence, `PASS/FAIL/PENDING/CHECK_ERROR` decisions, safe quarantine/reprocessing, and recovery test cases.

## 1. Three Distinct Quantities Must Have Exact Definitions

### 1.1. Cardinality: Counting "Elements" at Which Grain?

Consider an object:

~~~json
{
  "order_id": "O-1001",
  "items": [
    {"sku": "A", "quantity": 2},
    {"sku": "B", "quantity": 1}
  ]
}
~~~

Multiple counts are valid yet answer different questions:

| Measurement | Value | Unit |
| --- | ---: | --- |
| Direct properties of root object | 2 | Object properties: `order_id`, `items`. |
| Direct elements of `items` array | 2 | JSON array elements. |
| Total goods by `quantity` | 3 | Business quantity, not equal to JSON item count. |
| Distinct SKUs | 2 | Unique business keys within order scope. |
| Order records | 1 | Business entities at root grain. |

**`jsonb_array_length(items)` = 2 does not prove actual item quantity equals 2 or 3.** A line with `quantity=100` is still **one** array element. Conversely, two items with the same `sku` may be a uniqueness violation if the contract mandates one line per SKU — or two valid lines if an order allows splitting by warehouse/batch.

### 1.2. Depth: Does the Root Have Depth 0 or 1?

In this lesson, we adopt the convention:

- **Root node has depth = 0**.
- Each parent-to-child edge increases depth by **1**.
- **Max node depth** is the maximum depth of **any node**, including scalar leaves.
- **Max container depth** is the maximum depth of **objects or arrays**.
- `depth_limit=5` means **nodes at depth 5 are still permitted**, while nodes at depth 6 violate the limit.

Another engine/parser may define **nesting depth as the number of simultaneously open containers** (root object has container depth 1). Therefore, never compare `max_depth=5` in this lesson directly against a library's `maxNestingDepth(5)` without verifying matching tests/definitions.

### 1.3. Size: Which Bytes Are Being Bounded?

| Metric | Meaning | Easily Confused With |
| --- | --- | --- |
| `transport_wire_bytes` | Actual payload bytes transmitted over transport per contract (may be compressed). | Uncompressed JSON. |
| `decompressed_bytes` | Bytes after decompression, before parsing. | Wire bytes. |
| `raw_json_utf8_bytes` | UTF-8 bytes of the actual input JSON text. | Java `char` count or `jsonb::text`. |
| `max_string_utf8_bytes` | UTF-8 bytes of a specific string value. | `String.length()` in Java. |
| `max_number_digits` | Digit count / lexical length limit on a numeric token. | Business domain min/max value. |
| `serialized_canonical_bytes` | Length after serialization/canonicalization. | Original source payload bytes. |
| `database_storage_bytes` | PostgreSQL storage size after internal format/TOAST/compression. | Network/heap/JSON format. |
| `heap_memory_bytes` | Process memory consumed during parsing and transformation. | Raw bytes; object trees carry overhead. |

For example, the string `"Đà Nẵng"` has different UTF-8 byte counts and Java `char` counts; an escape sequence `"\\u0110"` in raw JSON also has a different raw length than the decoded character. **Byte limits** and **character limits** must be named separately.

## 2. Hierarchical JSON Example and Hand-Calculated Metrics

Consider the data:

~~~json
{
  "id": "R-1",
  "groups": [
    {
      "name": "A",
      "members": [
        {"id": "U1"},
        {"id": "U2"}
      ]
    },
    {
      "name": "B",
      "members": []
    }
  ],
  "metadata": {
    "tags": ["x", "y"]
  }
}
~~~

### 2.1. Tree Illustration and Depth Convention

~~~text
root {}                                  depth 0
├── id = "R-1"                           depth 1
├── groups []                            depth 1
│   ├── group A {}                       depth 2
│   │   ├── name = "A"                   depth 3
│   │   └── members []                   depth 3
│   │       ├── member U1 {}             depth 4
│   │       │   └── id = "U1"            depth 5
│   │       └── member U2 {}             depth 4
│   │           └── id = "U2"            depth 5
│   └── group B {}                       depth 2
│       ├── name = "B"                   depth 3
│       └── members []                   depth 3
└── metadata {}                          depth 1
    └── tags []                          depth 2
        ├── "x"                          depth 3
        └── "y"                          depth 3
~~~

### 2.2. Structural Count Results

| Quantity | Result | Explanation |
| --- | ---: | --- |
| Root object properties | 3 | `id`, `groups`, `metadata`. |
| `groups` length | 2 | Two group objects A and B. |
| `groups[0].members` length | 2 | U1 and U2. |
| `groups[1].members` length | 0 | Empty array, not a missing property. |
| `metadata.tags` length | 2 | Two string elements. |
| Total **direct elements across all arrays** | 6 | `2+2+0+2`. |
| Number of **object nodes** | 6 | Root 1, group 2, member 2, metadata 1. |
| Number of **array nodes** | 4 | `groups` 1, `members` 2, `tags` 1. |
| Number of **scalar nodes** | 7 | `R-1`, `A`, `B`, `U1`, `U2`, `x`, `y`. |
| **Total nodes** | 17 | `6 + 4 + 7`. |
| Max node depth | **5** | Both scalars `U1`, `U2`. |
| Max container depth | **4** | Member objects holding `id`. |
| Max array length | 2 | `groups`, `A.members`, `tags`. |
| Max object property count | 3 | Root has three keys. |

**Total array elements = 6 does not equal total nodes = 17.** Array elements can be objects containing many descendants. Counting each kind prevents wrong comparisons and controls `UNNEST` row explosion.

### 2.3. An Empty Array Is Not Necessarily Invalid

If a business rule states:

~~~text
groups[*].members:
  minItems = 1
  maxItems = 200
~~~

then group B violates **`minItems`** (0-element array). If this is a group **permitted to have no members yet**, `minItems=0` and group B is valid. Thresholds depend on **intended usage, node kind, and business status**.

Never apply `minItems=1` blindly to every array; `discounts=[]` or `attachments=[]` are often valid states. Conversely, on a `PAID` order, `items=[]` can cause severe completeness/accuracy errors.

## 3. Distinct Cases of Presence and Data Types

### 3.1. Missing, Null, Empty, Wrong Type, and Unknown

Suppose the contract requires `items` to be an array:

| Input Value | Structural State | Example Assessment |
| --- | --- | --- |
| **No `items`** | `MISSING_PROPERTY`. | FAIL completeness if required. |
| `"items": null` | Field present, explicit `null`. | FAIL if `nullable=false`, distinct from missing. |
| `"items": []` | Valid array with **0 elements**. | PASS if `minItems=0`; FAIL if `minItems≥1`. |
| `"items": {}` | Object instead of array. | FAIL type validity. |
| `"items": "[]"` | String containing two brackets. | FAIL type; do not double-parse unless contracted. |
| `"items": [null]` | Array length=1 yet element is `null`. | Must validate `items[*]` type/required fields. |
| `"items": [{"sku":null}]` | Array length=1, business SKU invalid. | Cardinality PASS can still FAIL validity. |
| Payload unreadable due to decompressor timeout | `CHECK_ERROR`, items unknown. | Never assign `length=0`. |
| Array emitted across multiple pages without final page | `PENDING` completeness. | Do not count page 1 as the entire array. |

An **absent field** is not equal to a field with `null`; an array containing one `null` **is not** one valid business element. Under data governance, `SUPPRESSED` is also distinct from pipeline-lost missing data.

### 3.2. Counting Valid Elements vs. All Elements?

Example:

~~~json
{
  "items": [
    {"sku": "A", "quantity": 2},
    null,
    {"sku": "", "quantity": 1},
    {"sku": "B", "quantity": 0}
  ]
}
~~~

In this case:

- **Structural array length = 4**.
- Entries that are JSON objects = **3**.
- Entries with non-empty SKU = **2** (A and B).
- Entries satisfying *all business rules* (assuming `quantity > 0` and non-blank SKU) = **1**.

Do not call `len(items)=4` "4 valid products." Report `array_item_count=4`, `typed_item_count=3`, `valid_business_line_count=1`, and per-rule statuses in parallel.

### 3.3. Duplicate Object Keys and Parser Issues

Input:

~~~json
{"status":"PAID","status":"CANCELLED"}
~~~

Many parsers retain the **last value** or behave differently on repeated object keys. Once converted to `jsonb`, information about two occurrences of the same key is typically **gone** from the normalized representation. Therefore:

- Require **parser-level duplicate-key detection** if the contract forbids duplicate keys.
- Retain raw bytes/hashes/provenance for investigation; never store only transformed JSONB.
- Never infer from "object has 1 property" that the source lacked duplicate keys.
- Never use `Object.size()` on a parsed tree as proof of how many times a property appeared in raw source.

This is a **validity and consistency** issue that must be checked at **ingest time**; it cannot be recovered from a JSONB table that discarded the tokens.

## 4. Distinguishing Business Limits from Resource Protection Limits

### 4.1. Two Separate Policy Layers

| Limit Kind | Goal | Example | When Exceeded |
| --- | --- | --- | --- |
| **Resource admission limits** | Protect systems from huge/deep/wide documents and decompression bombs. | Max wire bytes, max uncompressed bytes, max parser nesting, max token length. | Reject / technical quarantine before unsafe allocation. |
| **Structural/business DQ rules** | Enforce business contracts and data semantics. | `order.items minItems=1` when `PAID`; `maxItems=500`; `address.lines maxItems=4`. | FAIL or QUARANTINE per policy, retaining evidence. |

A document with 501 items well under a 20,000-item resource cap is a **data contract violation**, not an attack. A document with 3 million nodes may need to be **blocked at the gateway/parser** before running business validators to avoid OOM.

### 4.2. Example Versioned Threshold Table

| Target / Path | Illustrative Condition | Illustrative Threshold | Violation Status |
| --- | --- | --- | --- |
| Entire JSON request | Raw decoded UTF-8 payload | `≤ 4 MiB`. | `SIZE_LIMIT_EXCEEDED`; stop parsing. |
| Compressed request | Raw transport wire bytes | `≤ 1 MiB`. | Admission reject/hold per source contract. |
| Decompression | Uncompressed bytes and ratio | `≤ 4 MiB`, bounded expansion ratio. | `DECOMPRESSION_LIMIT`. |
| Whole JSON document | Total nodes | `≤ 50,000`. | `NODE_BUDGET_EXCEEDED`. |
| Whole JSON document | Max node depth (root=0) | `≤ 20`. | `NODE_DEPTH_LIMIT`. |
| Every array | Max direct elements | `≤ 10,000`. | Resource cap; path-specific business max may be lower. |
| Every object | Max direct property count | `≤ 500`. | `OBJECT_WIDTH_LIMIT`. |
| Every string | UTF-8 bytes | `≤ 16 KiB`. | `STRING_SIZE_LIMIT`. |
| Each numeric token | Lexical digits/length | `≤ 64 digits` (per parser policy). | `NUMBER_LENGTH_LIMIT`. |
| `$.items` when `status=PAID` | Business line count | `1–500`. | Business DQ FAIL/QUARANTINE. |
| `$.items[*].discounts` | Per-line discounts | `0–10`. | Business DQ FAIL. |
| `$.addresses` | Addresses per profile | `0–5`. | Business DQ WARN/FAIL by asset. |

**All thresholds above are illustrative only.** They are not industry-wide standards. A 20,000-sample telemetry payload may be valid, whereas 500 checkout lines may pose a risk in another domain. Base limits on profiling, historical data, source contracts, SLAs, capacity tests, security risks, business owners, and impact.

### 4.3. Naming Rules to Avoid Unit Confusion

~~~text
raw_wire_bytes_limit
uncompressed_bytes_limit
max_document_node_count
max_node_depth_root_zero
max_container_depth_root_zero
max_direct_array_elements
max_object_property_count
max_string_utf8_bytes
max_numeric_token_chars
max_business_line_count
max_nested_line_discount_count
max_decompression_ratio
~~~

Never write a vague `maxSize=1000` without stating the unit. A policy specifying `maxDepth=10` where the parser counts 10 **open containers** while the DQ engine counts 10 **edges from root to scalar leaf** produces conflicting results. Test boundaries `limit−1`, `limit`, and `limit+1`.

## 5. Rule Sets by Path and Context

### 5.1. A Rule Must Specify Exactly "What Is Counted"

A well-designed rule includes:

~~~text
rule_id / rule_version
asset_id / intended_usage / source_contract_version
path_expression (JSON Pointer/JSONPath with fixed semantics)
expected_node_type = ARRAY | OBJECT | STRING | NUMBER
presence_policy = REQUIRED | OPTIONAL
null_policy = ALLOW | FORBID
cardinality_metric = DIRECT_ARRAY_LENGTH | OBJECT_PROPERTY_COUNT
min_inclusive / max_inclusive
applicability_condition (e.g., status == PAID)
missing/unknown handling
severity / action / owner
evidence_fields / policy_version / effective_from
~~~

If `$.groups[*].members` matches multiple arrays, define whether to **validate each group** or **the total members across all groups**. The two formulas answer different questions:

- `∀g: 1 ≤ len(g.members) ≤ 200`.
- `1 ≤ Σg len(g.members) ≤ 5,000`.

Never call `jsonb_array_length` on one node and generalize to the entire tree.

### 5.2. Wildcard Paths: Each Match Is One Instance

Example:

~~~json
{
  "groups": [
    {"id":"G1","members":["U1","U2"]},
    {"id":"G2","members":[]}
  ]
}
~~~

Under rule `groups[*].members minItems=1`:

| Instance path | Length | Result |
| --- | ---: | --- |
| `/groups/0/members` | 2 | PASS. |
| `/groups/1/members` | 0 | FAIL. |

Taking only the sum (2) **misses the empty group `G2`**. Evidence must include the **full path or an opaque instance reference**, not just `rule_id`.

### 5.3. Business Object Count After Flattening Differs from JSON Node Count

An order has 10 `items`, each with 5 `discounts`. If SQL `JOIN`s all discounts and runs `COUNT(*)`, it produces 50 rows. **50 is not 50 order items**. You must:

1. Define the **output grain** (order, line, discount, event).
2. Record original counts `len(items)=10` and per-line discounts.
3. After exploding, reconcile `COUNT(DISTINCT order_line_key)` against expected 10.
4. Never use `COUNT(DISTINCT sku)` if SKUs can legitimately repeat across lines.
5. On empty arrays, choose `LEFT JOIN LATERAL` when parents must remain, because `CROSS JOIN` drops them.

Counting at the right grain is a matter of **completeness and uniqueness**, not just SQL tuning.

## 6. Size and Compression: Block Before Tree Allocation

### 6.1. Why Checking Size **After Parsing** Is Too Late

If a consumer receives a 300 KiB compressed payload that decompresses to 300 MiB, the parser tree can consume several multiples of that in heap memory. Checking `payloadJson.toString().length()` **after building the object tree** already paid the CPU/RAM cost before catching the breach.

A safe flow uses multiple gates:

~~~text
Transport/gateway:
  check authenticated source + declared length (do not trust blindly)
  cap actual compressed/wire bytes by bounded reader
         |
         v
Decompressor:
  stream decode with cap actual decompressed bytes
  cap expansion ratio / time / CPU resource
         |
         v
JSON/XML parser:
  limits on nesting, string/number token length, tokens/nodes
  reject duplicate keys where contract requires
         |
         v
Structural DQ:
  per-path min/maxItems, widths, depth, total node budgets
         |
         v
Business DQ:
  type, unique key, referential integrity, accuracy, timeliness
         |
         v
Decision/curated or durable quarantine with evidence
~~~

### 6.2. Do Not Trust `Content-Length`, Compression Ratio Headers, or Client Counts

A client can declare `Content-Length=1024` yet stream more bytes, or use chunked transfer encoding. Therefore:

- Measure **actual bytes read**, aborting immediately upon exceeding the cap.
- Measure **decompressed bytes** independently of the wire-byte cap.
- Enforce timeouts/backpressure and CPU limits during decompression; ratio alone is insufficient since even a small-ratio payload can be expensive.
- Never allocate buffers sized from untrusted client-declared byte counts without bounds.
- With archives/object stores, check **individual object sizes** and total assembled size across fragments.

A small compressed payload **does not prove** safe input. Set caps by **source, environment, and business usage**.

### 6.3. JSONB and Raw Source Do Not Share the Same Byte Representation

In PostgreSQL, `jsonb` normalizes key order, numeric storage, whitespace, and duplicate keys. Thus:

~~~sql
-- Only the UTF-8 byte count of text re-serialized
-- from JSONB, NOT the raw JSON bytes received over the wire.
SELECT octet_length(
    convert_to(
        '{"b":2,"a":1}'::jsonb::text,
        'UTF8'
    )
) AS jsonb_reserialized_utf8_bytes;
~~~

Never use this value to claim compliance with `raw_wire_bytes_limit`. Raw byte count, content encoding, original charset, and archive checksum must be captured at the intake layer **before** converting to JSONB.

### 6.4. XML and Sources with References / Graphs

For XML, additionally guard against **entity expansion / XXE**, external DTDs, attribute counts, nested elements, and DOM memory; disable unnecessary external entities and enforce parser limits before building a DOM. For event formats with `$ref`, JSON graphs, or parent-child tables, distinguish **tree structures from cyclic graphs**:

- Pure JSON trees have no internal identity sharing or pointer cycles after standard parsing.
- Reference graphs can contain **cycles** or shared references to the same node.
- An unguarded traversal can loop forever; use a visited set, max traversal steps/nodes, and reference-sharing policies.
- Never equate **unique entities by ID** with **node references in the expanded tree**.

That is why separate budgets for **depth, fanout, node count, and expansion** must be defined.

## 7. Evidence Model and Structural Validation Results

### 7.1. Separating Receipts, Document Snapshots, Measurements, and Decisions

A system should maintain four independent entities:

| Entity | Grain and Role | Example |
| --- | --- | --- |
| **Raw intake receipt** | One per physical transport reception; records byte counts, content encoding, raw hash, archive ref. | `receipt-501`. |
| **Document snapshot** | One readable/parseable version by logical ID + source revision; retries do not create new events. | `O-1001/rev3/snapshot-9`. |
| **Measurement** | Measurement result keyed by `(snapshot, measurement-rule-version, evaluation-id)`. | `total_nodes=17, max_depth=5`. |
| **Decision** | `PASS/FAIL/CHECK_ERROR/PENDING` per policy/usage; carries owner, evidence, and release conditions. | `STRUCTURE_FAIL: group B empty`. |

Never use `processing_run_id` as a business document ID: backfilling the same source under a new run ID does not create a new business document. Conversely, a new source revision must be revalidated with history preserved.

### 7.2. Evidence for a Cardinality Rule

~~~json
{
  "documentId": "R-1",
  "documentSnapshotId": "snapshot-R1-v1",
  "sourceContractVersion": "group-v2",
  "policyVersion": "HIER-DQ-v3",
  "measurementRuleId": "GROUP_MIN_MEMBERS",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "reasonCode": "ARRAY_BELOW_MIN_ITEMS",
  "path": "/groups/1/members",
  "observedType": "array",
  "observedCount": 0,
  "minInclusive": 1,
  "maxInclusive": 200,
  "rootDepthConvention": 0,
  "rawObjectRef": "secure-ref:raw/receipt-501",
  "referenceSnapshotId": "group-source-snapshot-v7"
}
~~~

**Illustrative data only.** Path parameters and results contain no PII. In production, also attach actor/evaluation time, tenant/source identity, rule version, business status (when thresholds depend on status), classification/access scope, and raw checksum.

### 7.3. Three Measurement States That Are Not Interchangeable

| `measurement_state` | When? | Is a reliable final measurement available? |
| --- | --- | --- |
| `COMPLETE` | Parser and validator finished the entire permitted scope. | Yes; can be PASS/FAIL. |
| `PENDING` | Pages/chunks remain unarrived or source unfinalized; whole-document measure undecided. | Not yet; never report 0 or PASS. |
| `CHECK_ERROR` | Decompressor/parser/reference store failed, or measurement aborted due to technical outage. | Not yet; **one limit breach** may be confirmed on the observed prefix, yet **no full profile exists**. |

An **early-detected limit breach** can validly record `outcome=FAIL` even if traversal stopped before producing a full profile. Keep two dimensions separate: `decision_outcome=FAIL` and `profile_complete=false`. Never record `max_depth=limit+1` as "true full-document max depth" if the parser halted there.

### 7.4. A Missing Rule Must Never Default to PASS

Suppose a policy has three mandatory checks:

~~~text
R1 DOCUMENT_BYTE_LIMIT     PASS
R2 MAX_NODE_DEPTH          PASS
R3 MAX_NODE_COUNT          <no result>
~~~

This is **`MISSING_RESULT`**, not "3/3 PASS." A rule registry must pin versions and the **list of expected checks**, not store only FAILs. If the parser stopped at the byte limit before depth rules ran, record **R1 FAIL** and **R2/R3 `NOT_EVALUATED_DUE_TO_EARLY_BLOCK`**, rather than fabricating values for them.

## 8. From Source Contracts to Control Policies

### 8.1. Identify Usage and Status Before Picking Thresholds

Order example:

| Path | `DRAFT` | `PAID` | Meaning |
| --- | --- | --- | --- |
| `/items` | min 0; max 500. | min 1; max 500. | Draft carts may be empty; paid orders must contain items. |
| `/items/*/discounts` | 0–10 per line. | 0–10 per line. | Prevent thousands of discounts on a single line. |
| `/addresses` | 0–5. | 1–5 **if** physical delivery needs an address. | Depends on fulfilment type and contract. |
| `/metadata/tags` | 0–30. | 0–30. | Optional tagging; never enforce min 1. |

If a `PAID` order delivers a digital product, a physical shipping address may be **optional**. The rule must include condition `fulfilment_type='PHYSICAL'`; never conclude an address is missing solely from `PAID` status.

### 8.2. Document-Wide Node/Depth Rules Do Not Replace Per-Path Rules

A document with `max_depth=3` and `total_nodes=20` can still fail because `items=[]`, even when every **resource limit** PASSES. Likewise:

~~~text
document.total_nodes     = 1,000 <= 50,000 -> PASS
document.max_node_depth  = 6 <= 20        -> PASS
order.items.length       = 0, min=1       -> FAIL
~~~

**Resource limits** evaluate whether the system may safely continue processing; **business cardinality rules** evaluate whether the document satisfies the contract for its intended usage.

### 8.3. Severity and Actions Upon Breach

| Violation | Evidence | Illustrative Action |
| --- | --- | --- |
| Wire bytes exceed gateway hard cap | Actual received bytes counted. | Reject intake / technical quarantine with raw provenance per policy. |
| Uncompressed bytes exceed cap | Decompressor recorded actual byte breach. | Stop decompression, block parsing, ops/security alert if abusive. |
| Parser depth exceeds cap | Parser reported breach mid-stream. | `LIMIT_FAIL`, store partial evidence; skip full-tree profiling. |
| `items=[]` on `PAID` order | Parsed cleanly and business state known. | Business `FAIL/QUARANTINE` or REJECT per contract. |
| One `groups[*].members` empty | Exact instance path and `observed count=0`. | Rule FAILS on that specific group; never aggregate totals. |
| Optional `tags` exceeds advisory max | Measured count and scope. | WARN/QUARANTINE depending on usage. |
| Parser service times out before measuring depth | No depth conclusion. | `CHECK_ERROR`/hold; never flag confirmed deep nesting. |

**A processing-safety hard cap** usually cannot be waived by averaging quality scores: a 100,000,000-node payload must still be blocked even if its parsed fields look valid.

## 9. PostgreSQL: Sample Tables for Profiling and Rule Evidence

PostgreSQL is well-suited for **analyzing documents that already passed admission checks and safe parsing**. It **does not replace** gateway/parser limits for untrusted inputs. The SQL below assumes raw payloads were safely stored and only eligible JSONB enters `dq_hierarchy_documents`.

### 9.1. Intake Size Ledger

~~~sql
CREATE TABLE dq_hierarchy_receipts (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT,
    source_revision BIGINT CHECK (
        source_revision IS NULL OR source_revision >= 1
    ),
    content_encoding TEXT NOT NULL,
    wire_bytes BIGINT NOT NULL CHECK (wire_bytes >= 0),
    decompressed_bytes BIGINT CHECK (
        decompressed_bytes IS NULL
        OR decompressed_bytes >= 0
    ),
    raw_sha256 TEXT NOT NULL,
    raw_object_ref TEXT NOT NULL,
    ingestion_state TEXT NOT NULL CHECK (
        ingestion_state IN (
            'RECEIVED', 'LIMIT_BLOCKED',
            'PARSE_FAILED', 'PARSED', 'CHECK_ERROR'
        )
    ),
    received_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE dq_hierarchy_documents (
    document_snapshot_id TEXT PRIMARY KEY,
    receipt_id TEXT NOT NULL UNIQUE
        REFERENCES dq_hierarchy_receipts(receipt_id),
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_object_id TEXT NOT NULL,
    business_object_revision BIGINT NOT NULL CHECK (
        business_object_revision >= 1
    ),
    source_contract_version TEXT NOT NULL,
    transformation_version TEXT NOT NULL,
    payload JSONB NOT NULL,
    parsed_at TIMESTAMPTZ NOT NULL,
    CHECK (jsonb_typeof(payload) = 'object')
);
~~~

**Notes on the sample schema:**

- `receipt_id UNIQUE` in the documents table means each snapshot links to **one selected receipt**. When replaying the same business document via a new receipt, maintain a **logical identity/version index or reconciliation** above it; never treat a new receipt as a new business document.
- `payload` starts as a root object per the lesson contract; if an application legitimately receives a **top-level array**, change the rule/schema rather than wrapping it in a synthetic object that distorts depth.
- `decompressed_bytes=NULL` means unmeasured or never reached decompression; never default to 0. A separate `byte_measurement_state` can clearly separate `NOT_APPLICABLE` from `CHECK_ERROR`.
- DB `CHECK` constraints cannot stop ingesting a giant JSONB before checking; enforce caps in **streaming intake/parsers**.
- Production requires versioned business keys, cross-table tenant consistency, retention/ACL, expected-source registries, and immutable snapshots.

### 9.2. Structural Limit Registry by Asset/Usage

~~~sql
CREATE TABLE dq_hierarchy_rule_limits (
    rule_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    intended_usage TEXT NOT NULL,
    source_contract_version TEXT NOT NULL,
    path_expression TEXT NOT NULL,
    metric_name TEXT NOT NULL CHECK (
        metric_name IN (
            'DIRECT_ARRAY_LENGTH',
            'OBJECT_PROPERTY_COUNT',
            'TOTAL_NODE_COUNT',
            'MAX_NODE_DEPTH',
            'STRING_UTF8_BYTES'
        )
    ),
    min_inclusive BIGINT CHECK (
        min_inclusive IS NULL OR min_inclusive >= 0
    ),
    max_inclusive BIGINT CHECK (
        max_inclusive IS NULL OR max_inclusive >= 0
    ),
    applicability_code TEXT NOT NULL,
    severity TEXT NOT NULL,
    on_fail TEXT NOT NULL CHECK (
        on_fail IN ('WARN', 'REJECT', 'QUARANTINE')
    ),
    mandatory BOOLEAN NOT NULL,
    PRIMARY KEY (rule_id, policy_version),
    CHECK (
        min_inclusive IS NULL
        OR max_inclusive IS NULL
        OR min_inclusive <= max_inclusive
    )
);
~~~

`path_expression` needs standardized **semantics and versioning**: `$.groups[*].members` is only a pattern description and does not itself specify whether SQL checks each array or their sum. Production should add `evaluation_scope='PER_INSTANCE'|'AGGREGATE'`, null/presence policies, declared node types, and owners/approvals.

### 9.3. Measurements and Decisions Are Two Separate Tables

~~~sql
CREATE TABLE dq_hierarchy_measurements (
    evaluation_id TEXT NOT NULL,
    document_snapshot_id TEXT NOT NULL
        REFERENCES dq_hierarchy_documents(document_snapshot_id),
    policy_version TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    node_path TEXT NOT NULL,
    measurement_state TEXT NOT NULL CHECK (
        measurement_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR',
            'NOT_EVALUATED'
        )
    ),
    observed_type TEXT,
    observed_value BIGINT,
    min_inclusive BIGINT,
    max_inclusive BIGINT,
    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'PASS', 'FAIL', 'UNKNOWN', 'NOT_APPLICABLE'
        )
    ),
    reason_code TEXT,
    evidence_ref TEXT,
    measured_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        evaluation_id, rule_id, node_path
    ),
    CHECK (
        (
            measurement_state = 'COMPLETE'
            AND outcome IN (
                'PASS', 'FAIL', 'NOT_APPLICABLE'
            )
        )
        OR (
            measurement_state <> 'COMPLETE'
            AND outcome = 'UNKNOWN'
        )
    )
);
~~~

`node_path` can be an escaped JSON Pointer or an opaque instance reference; never concatenate names with dots arbitrarily if field names contain dots or slashes. A wildcard rule can yield **multiple result rows**, one per node instance. When a limit breach is detected early in the parser, store a **separate admission-limit finding** with `profile_complete=false` rather than forcing it into a `COMPLETE` whole-document measurement.

## 10. PostgreSQL: Safely Checking Top-Level Cardinality

### 10.1. Never Call `jsonb_array_length` on Non-Array Types

~~~sql
SELECT
    d.document_snapshot_id,
    d.business_object_id,
    CASE
        WHEN NOT (d.payload ? 'groups')
            THEN 'MISSING_PROPERTY'
        WHEN jsonb_typeof(d.payload -> 'groups') = 'null'
            THEN 'EXPLICIT_NULL'
        WHEN jsonb_typeof(d.payload -> 'groups') <> 'array'
            THEN 'WRONG_TYPE'
        WHEN jsonb_array_length(d.payload -> 'groups') = 0
            THEN 'EMPTY_ARRAY'
        ELSE 'NONEMPTY_ARRAY'
    END AS groups_state,
    CASE
        WHEN jsonb_typeof(d.payload -> 'groups') = 'array'
            THEN jsonb_array_length(d.payload -> 'groups')
        ELSE NULL
    END AS groups_direct_count
FROM dq_hierarchy_documents AS d;
~~~

**Never use `COALESCE(jsonb_array_length(...),0)`** for wrong-type/missing: it can both trigger SQL errors and falsely merge "unknown" into "empty array." The query guards with `jsonb_typeof` and separates `MISSING_PROPERTY` from `EXPLICIT_NULL`.

### 10.2. Validating Each `groups[*].members`

~~~sql
WITH group_instances AS (
    SELECT
        d.document_snapshot_id,
        d.business_object_id,
        (g.group_index - 1)::BIGINT AS group_index_zero,
        g.group_node
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'groups') = 'array'
                THEN d.payload -> 'groups'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS g(group_node, group_index)
)
SELECT
    document_snapshot_id,
    business_object_id,
    '/groups/' || group_index_zero || '/members' AS node_path,
    CASE
        WHEN jsonb_typeof(group_node) <> 'object'
            THEN 'GROUP_NOT_OBJECT'
        WHEN NOT (group_node ? 'members')
            THEN 'MEMBERS_MISSING'
        WHEN jsonb_typeof(group_node -> 'members') <> 'array'
            THEN 'MEMBERS_WRONG_TYPE'
        WHEN jsonb_array_length(group_node -> 'members') = 0
            THEN 'MEMBERS_EMPTY'
        WHEN jsonb_array_length(group_node -> 'members') > 200
            THEN 'MEMBERS_TOO_MANY'
        ELSE 'PASS'
    END AS members_cardinality_state,
    CASE
        WHEN jsonb_typeof(group_node -> 'members') = 'array'
            THEN jsonb_array_length(group_node -> 'members')
        ELSE NULL
    END AS members_direct_count
FROM group_instances
ORDER BY document_snapshot_id, group_index_zero;
~~~

In example `R-1`, group A has `members=2` → PASS; group B has `members=0` → `MEMBERS_EMPTY` when min=1. **Other conditions must be checked separately**: if root `groups` has the wrong type, `CROSS JOIN LATERAL` returns 0 group instances, so **never conclude root PASSED**; combine with query 10.1 or root parser/validator rules.

### 10.3. Difference Between `LEFT JOIN LATERAL` and `CROSS JOIN LATERAL`

~~~sql
WITH group_instances AS (
    SELECT
        d.document_snapshot_id,
        (g.idx - 1)::BIGINT AS group_index,
        g.group_node
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'groups') = 'array'
                THEN d.payload -> 'groups'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS g(group_node, idx)
)
SELECT
    g.document_snapshot_id, g.group_index,
    COUNT(m.member_node) AS actual_array_elements,
    COUNT(*) AS joined_rows_including_empty_parent
FROM group_instances AS g
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(g.group_node -> 'members') = 'array'
            THEN g.group_node -> 'members'
        ELSE '[]'::jsonb
    END
) AS m(member_node) ON TRUE
GROUP BY g.document_snapshot_id, g.group_index
ORDER BY g.document_snapshot_id, g.group_index;
~~~

For empty group B, `COUNT(m.member_node)=0` while `COUNT(*)=1` because `LEFT JOIN` preserves one parent row. **Reporting business item count via `COUNT(*)` here would be wrong**.

If a group has `members:[null]`, `m.member_node` is the JSONB value `null` (distinct from SQL NULL), so `COUNT(m.member_node)=1`. That is **correct for structural element count**, yet does not prove a **valid member object**. To count valid members, add `jsonb_typeof(m.member_node)='object'` and ID field rules.

### 10.4. Checking Member ID Uniqueness Does Not Replace Cardinality

~~~sql
WITH members AS (
    SELECT
        d.document_snapshot_id,
        g.pos - 1 AS group_index,
        m.member_node ->> 'id' AS member_id
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'groups') = 'array'
                THEN d.payload -> 'groups'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS g(group_node, pos)
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(g.group_node -> 'members') = 'array'
                THEN g.group_node -> 'members'
            ELSE '[]'::jsonb
        END
    ) AS m(member_node)
)
SELECT
    document_snapshot_id, group_index, member_id,
    COUNT(*) AS repeated_member_occurrences
FROM members
WHERE member_id IS NOT NULL
GROUP BY document_snapshot_id, group_index, member_id
HAVING COUNT(*) > 1;
~~~

Duplicate member ID counts measure **per-group uniqueness**. Elements missing `id` or having the wrong type are filtered out in this query, so **separate completeness/type rules must exist**; never treat 0 duplicates here as proof that every member is valid.

## 11. PostgreSQL: Iterative SQL Traversal of the Full JSONB Tree

### 11.1. Recursive CTE to Inspect Nodes, Depth, and Paths

The query below must only run on **documents that already passed admission limits**. It creates one row per visited node, with `depth=0` at root and `path_parts` as a text array of path segments:

~~~sql
WITH RECURSIVE walk AS (
    SELECT
        d.document_snapshot_id,
        ARRAY[]::TEXT[] AS path_parts,
        0::INTEGER AS node_depth,
        d.payload AS node
    FROM dq_hierarchy_documents AS d
    WHERE d.document_snapshot_id = 'snapshot-R1-v1'

    UNION ALL

    SELECT
        w.document_snapshot_id,
        w.path_parts || child.path_piece,
        w.node_depth + 1,
        child.child_node
    FROM walk AS w
    CROSS JOIN LATERAL (
        SELECT
            entry.key AS path_piece,
            entry.value AS child_node
        FROM jsonb_each(
            CASE
                WHEN jsonb_typeof(w.node) = 'object'
                    THEN w.node
                ELSE '{}'::jsonb
            END
        ) AS entry(key, value)

        UNION ALL

        SELECT
            (arr.ordinality - 1)::TEXT AS path_piece,
            arr.value AS child_node
        FROM jsonb_array_elements(
            CASE
                WHEN jsonb_typeof(w.node) = 'array'
                    THEN w.node
                ELSE '[]'::jsonb
            END
        ) WITH ORDINALITY AS arr(value, ordinality)
    ) AS child
    WHERE w.node_depth < 30
)
SELECT
    document_snapshot_id,
    path_parts,
    node_depth,
    jsonb_typeof(node) AS node_type,
    CASE
        WHEN jsonb_typeof(node) = 'array'
            THEN jsonb_array_length(node)
        ELSE NULL
    END AS array_direct_length
FROM walk
ORDER BY node_depth, path_parts;
~~~

**How to read the output:** `path_parts=ARRAY[]::text[]` is the root; `{groups,0,members,1,id}` points to scalar `U2` at depth 5. The `path_parts` array is not yet an RFC 6901 JSON Pointer. If a key contains `/` or `~`, escape `~ → ~0` and `/ → ~1` when formatting the pointer; never join path strings with dots as an absolute identifier.

**Do not treat depth cap 30 as the true whole-document max depth.** `WHERE w.node_depth<30` simply truncates traversal; if a node at depth 30 still has children, the profile is **truncated**. On very wide data, a recursive CTE still materializes many rows before hitting the limit; it is **not** a denial-of-service defense. Parser-side caps and SQL runtime limits are mandatory.

### 11.2. Aggregating Node Count and Depth with an Incompleteness Flag

~~~sql
WITH RECURSIVE walk AS (
    SELECT
        d.document_snapshot_id,
        0::INTEGER AS node_depth,
        d.payload AS node
    FROM dq_hierarchy_documents AS d
    WHERE d.document_snapshot_id = 'snapshot-R1-v1'
    UNION ALL
    SELECT
        w.document_snapshot_id,
        w.node_depth + 1,
        child.child_node
    FROM walk AS w
    CROSS JOIN LATERAL (
        SELECT value AS child_node
        FROM jsonb_each(
            CASE WHEN jsonb_typeof(w.node) = 'object'
                THEN w.node ELSE '{}'::jsonb END
        )
        UNION ALL
        SELECT value AS child_node
        FROM jsonb_array_elements(
            CASE WHEN jsonb_typeof(w.node) = 'array'
                THEN w.node ELSE '[]'::jsonb END
        )
    ) AS child
    WHERE w.node_depth < 30
)
SELECT
    document_snapshot_id,
    COUNT(*) AS visited_node_count,
    MAX(node_depth) AS visited_max_node_depth,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(node) = 'object'
    ) AS visited_object_nodes,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(node) = 'array'
    ) AS visited_array_nodes,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(node) NOT IN ('object', 'array')
    ) AS visited_scalar_nodes,
    MAX(
        CASE WHEN jsonb_typeof(node) = 'array'
            THEN jsonb_array_length(node) END
    ) AS visited_max_array_length,
    BOOL_OR(
        node_depth = 30
        AND (
            (jsonb_typeof(node) = 'array'
             AND node <> '[]'::jsonb)
            OR
            (jsonb_typeof(node) = 'object'
             AND node <> '{}'::jsonb)
        )
    ) AS traversal_cutoff_has_children
FROM walk
GROUP BY document_snapshot_id;
~~~

If `traversal_cutoff_has_children=TRUE`, **`visited_node_count` is not `total nodes`** and `visited_max_node_depth` is not the true maximum depth. When FALSE, traversal in the example was not truncated by the depth cap, yet you still must ensure the source snapshot is stable and the query finished without errors. On an empty/missing document row, the aggregate yields no rows; never default missing sources to 0.

### 11.3. Measuring Direct Properties on Each Object Node

~~~sql
WITH RECURSIVE walk AS (
    SELECT
        d.document_snapshot_id,
        ARRAY[]::TEXT[] AS path_parts,
        0::INTEGER AS node_depth,
        d.payload AS node
    FROM dq_hierarchy_documents AS d
    WHERE d.document_snapshot_id = 'snapshot-R1-v1'
    UNION ALL
    SELECT
        w.document_snapshot_id,
        w.path_parts || child.path_piece,
        w.node_depth + 1,
        child.child_node
    FROM walk AS w
    CROSS JOIN LATERAL (
        SELECT key AS path_piece, value AS child_node
        FROM jsonb_each(
            CASE WHEN jsonb_typeof(w.node) = 'object'
                THEN w.node ELSE '{}'::jsonb END
        )
        UNION ALL
        SELECT (ordinality - 1)::TEXT, value
        FROM jsonb_array_elements(
            CASE WHEN jsonb_typeof(w.node) = 'array'
                THEN w.node ELSE '[]'::jsonb END
        ) WITH ORDINALITY AS a(value, ordinality)
    ) AS child
    WHERE w.node_depth < 30
)
SELECT
    w.document_snapshot_id,
    w.path_parts,
    w.node_depth,
    COUNT(k.key) AS object_direct_properties
FROM walk AS w
LEFT JOIN LATERAL jsonb_each(
    CASE WHEN jsonb_typeof(w.node) = 'object'
        THEN w.node ELSE '{}'::jsonb END
) AS k(key, value) ON TRUE
WHERE jsonb_typeof(w.node) = 'object'
GROUP BY
    w.document_snapshot_id, w.path_parts, w.node_depth
ORDER BY object_direct_properties DESC, path_parts;
~~~

With JSONB, `COUNT(k.key)` is the **number of unique keys retained after parsing**, not how many times keys appeared in raw JSON. Duplicate-key detection must happen in the parser. When computing average branching factor, keep the exact **object instance** or **array instance** grain; never divide total nodes by the wrong unit.

### 11.4. Limiting SQL Profiling Cost

- Process only **admission-checked document samples**; never run recursive CTEs over all untrusted raw payloads.
- Apply `statement_timeout`, size/window caps, batching, and monitor `work_mem`, CPU, and rows produced; settings must be operations-approved.
- If a query times out, record `CHECK_ERROR`; never treat partial rows as final results.
- If a breach is **confirmed** at the depth cap yet full profiling failed, persist the violation evidence with `profile_complete=false`.
- Placing `LIMIT 100` outside a recursive CTE **does not guarantee** reduced cost for earlier steps; enforce parser/tree-walker budgets first and process in batches.

## 12. PostgreSQL: Raw Sizes, JSONB, and Distributions

### 12.1. Comparing Input Bytes Without Fabricating Missing Measurements

~~~sql
SELECT
    receipt_id,
    tenant_id, source_system,
    content_encoding,
    wire_bytes,
    decompressed_bytes,
    CASE
        WHEN wire_bytes > 1048576
            THEN 'WIRE_LIMIT_EXCEEDED'
        WHEN decompressed_bytes IS NULL
            THEN 'DECOMPRESSED_SIZE_UNKNOWN'
        WHEN decompressed_bytes > 4194304
            THEN 'UNCOMPRESSED_LIMIT_EXCEEDED'
        ELSE 'BYTE_LIMIT_PASS'
    END AS byte_limit_state,
    CASE
        WHEN decompressed_bytes IS NOT NULL
         AND wire_bytes > 0
            THEN ROUND(
                decompressed_bytes::NUMERIC
                / wire_bytes::NUMERIC, 2
            )
        ELSE NULL
    END AS observed_expansion_ratio
FROM dq_hierarchy_receipts;
~~~

`wire_bytes=0` or `decompressed_bytes=NULL` needs explanation per content encoding/intake state. Never default division by zero to a ratio of 0. A high decompression ratio is a signal to monitor, **not automatic proof of an attack**; conversely, a small-ratio payload can still exceed an absolute size cap.

### 12.2. Comparing Re-Serialized JSONB Bytes Without Conflating with Wire Size

~~~sql
SELECT
    d.document_snapshot_id,
    r.wire_bytes,
    r.decompressed_bytes,
    octet_length(
        convert_to(d.payload::TEXT, 'UTF8')
    ) AS jsonb_reserialized_utf8_bytes,
    pg_column_size(d.payload) AS jsonb_datum_storage_bytes
FROM dq_hierarchy_documents AS d
JOIN dq_hierarchy_receipts AS r
  ON r.receipt_id = d.receipt_id;
~~~

**No column here measures "parse RAM."** `jsonb_reserialized_utf8_bytes` is the text length of JSONB converted back to text; `pg_column_size` reflects PostgreSQL datum storage size, not raw input bytes. An input with duplicate keys or heavy whitespace can have more raw bytes than its JSONB re-serialization.

### 12.3. Data Profiling by Source and Period

~~~sql
SELECT
    tenant_id, source_system,
    (received_at AT TIME ZONE
        'Asia/Ho_Chi_Minh')::DATE AS receipt_date,
    COUNT(*) AS physical_receipts,
    COUNT(*) FILTER (
        WHERE ingestion_state = 'PARSED'
    ) AS parsed_receipts,
    COUNT(*) FILTER (
        WHERE ingestion_state = 'LIMIT_BLOCKED'
    ) AS blocked_by_admission_limits,
    COUNT(*) FILTER (
        WHERE ingestion_state = 'CHECK_ERROR'
    ) AS technical_check_errors,
    MAX(wire_bytes) AS max_wire_bytes,
    ROUND(AVG(wire_bytes)::NUMERIC, 0)
        AS avg_wire_bytes,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY wire_bytes
    ) AS p95_wire_bytes,
    MAX(decompressed_bytes)
        AS max_decompressed_bytes
FROM dq_hierarchy_receipts
GROUP BY tenant_id, source_system, receipt_date
ORDER BY tenant_id, source_system, receipt_date;
~~~

This is **physical receipt profiling by receipt date**, not completed business documents per business date. A retry creates a new receipt, while a completely missing source will not appear in this query at all. To claim source completeness, **`LEFT JOIN` an expected source registry/manifest**, rather than just `GROUP BY` observed rows.

### 12.4. Teaching Thresholds Must Never Be Hardcoded Permanently

Values `1048576` and `4194304` are simply `1 MiB` and `4 MiB` for the example. Production should look up approved **policy version/asset/tenant/source/context**, recording the rule ID and threshold in evidence. When raising limits, benchmark capacity and watch downstream impact; never tweak policies to hide abnormal source data.

## 13. Java 17+: Counting Bytes and Streaming JSON Before Tree Construction

**Java SE 17 provides no general-purpose JSON parser in its standard library**. This example uses **Jackson Core 2.15+** for token streaming (ensure a tested, security-patched library version) and the Java standard library for byte limits. This is architecturally illustrative code; build/dependencies, logging, metrics, and error handlers must be added in real applications.

### 13.1. `InputStream` with a Hard Limit on Actual Bytes Read

~~~java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

public final class HardByteLimitInputStream
        extends FilterInputStream {
    private final long maxBytes;
    private long bytesRead;

    public HardByteLimitInputStream(
            InputStream source, long maxBytes) {
        super(Objects.requireNonNull(source));
        if (maxBytes <= 0 || maxBytes == Long.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "A positive finite byte cap is required");
        }
        this.maxBytes = maxBytes;
    }

    public long bytesRead() {
        return bytesRead;
    }

    @Override
    public int read() throws IOException {
        int next = in.read();
        if (next == -1) return -1;
        if (bytesRead >= maxBytes) {
            throw new IOException(
                    "BYTE_LIMIT_EXCEEDED:" + maxBytes);
        }
        bytesRead++;
        return next;
    }

    @Override
    public int read(byte[] b, int off, int len)
            throws IOException {
        Objects.checkFromIndexSize(off, len, b.length);
        if (len == 0) return 0;

        // Allow reading 1 byte past the limit to detect
        // payloads exceeding maxBytes, then fail immediately.
        long remainingPlusOne =
                (maxBytes - bytesRead) + 1;
        int requested = (int) Math.min(
                (long) len, remainingPlusOne);
        int n = in.read(b, off, requested);
        if (n <= 0) return n;
        if (bytesRead + n > maxBytes) {
            throw new IOException(
                    "BYTE_LIMIT_EXCEEDED:" + maxBytes);
        }
        bytesRead += n;
        return n;
    }

    // Do not allow skip to bypass byte counting.
    @Override
    public long skip(long n) throws IOException {
        if (n <= 0) return 0;
        long skipped = 0;
        byte[] buffer = new byte[4096];
        while (skipped < n) {
            int count = (int) Math.min(
                    (long) buffer.length, n - skipped);
            int received = read(buffer, 0, count);
            if (received < 0) break;
            if (received == 0) break;
            skipped += received;
        }
        return skipped;
    }

    // Reset could rewind old bytes and break the counter.
    @Override
    public boolean markSupported() {
        return false;
    }

    @Override
    public void mark(int readlimit) {
        // Disallow mark/reset on a bounded stream.
    }

    @Override
    public void reset() throws IOException {
        throw new IOException(
                "mark/reset disabled on limited stream");
    }
}
~~~

**How it works:** if the cap is 100 bytes and the stream has exactly 100 bytes, reading to EOF returns `-1` and **PASSES**. On byte 101, the wrapper throws `BYTE_LIMIT_EXCEEDED`. Never use `InputStream.available()` as total payload size; that is not its contract.

**Guarantee boundary:** the wrapper tracks **actual bytes read through this wrapper itself**. If another component reads the source directly, or data was already decompressed/allocated before entering the wrapper, it **no longer protects that stage**. Place wrappers at the **exact layers** before and after the decompressor; gateways may also enforce separate request framing, connection timeouts, and memory caps.

### 13.2. Streaming Parser with Token/Container Limits

This example wraps both sides of `GZIPInputStream` with `HardByteLimitInputStream`, while counting **nodes** and **direct entries** in objects/arrays without constructing an object tree. Detailed paths for each finding can be attached from the parsing context in real implementations.

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.StreamReadConstraints;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.zip.GZIPInputStream;

public final class StreamingJsonAdmission {
    private StreamingJsonAdmission() {}

    private static final long MAX_WIRE_BYTES =
            1L * 1024 * 1024;
    private static final long MAX_DECODED_BYTES =
            4L * 1024 * 1024;
    private static final long MAX_NODE_COUNT = 50_000;
    private static final int MAX_NODE_DEPTH = 20;
    private static final int MAX_ARRAY_ENTRIES = 10_000;
    private static final int MAX_OBJECT_FIELDS = 500;

    private static final class Frame {
        final boolean array;
        int directCount;

        Frame(boolean array) {
            this.array = array;
        }
    }

    public record Result(
            long wireBytes,
            long decodedBytes,
            long totalNodes,
            int maxNodeDepth,
            int maxArrayLength,
            int maxObjectProperties) {}

    private static IOException limitFailure(String reason) {
        return new IOException("JSON_LIMIT_FAIL:" + reason);
    }

    public static Result scan(
            InputStream source, boolean gzipped)
            throws IOException {

        JsonFactory factory = JsonFactory.builder()
                .streamReadConstraints(
                    StreamReadConstraints.builder()
                        // Parser nesting counts open containers,
                        // NOT node depth (root=0).
                        .maxNestingDepth(MAX_NODE_DEPTH + 1)
                        .maxStringLength(16_384)
                        .maxNumberLength(64)
                        .build())
                .build();

        try (
            HardByteLimitInputStream wire =
                new HardByteLimitInputStream(
                    source, MAX_WIRE_BYTES);
            InputStream expanded = gzipped
                    ? new GZIPInputStream(wire)
                    : wire;
            HardByteLimitInputStream decoded =
                new HardByteLimitInputStream(
                    expanded, MAX_DECODED_BYTES);
            JsonParser parser = factory.createParser(decoded)
        ) {
            parser.enable(
                JsonParser.Feature.STRICT_DUPLICATE_DETECTION);

            Deque<Frame> active = new ArrayDeque<>();
            long nodes = 0;
            int maxDepth = 0;
            int maxArray = 0;
            int maxObjectFields = 0;
            int roots = 0;

            JsonToken token;
            while ((token = parser.nextToken()) != null) {
                if (token == JsonToken.FIELD_NAME) {
                    Frame frame = active.peek();
                    if (frame == null || frame.array) {
                        throw new IOException(
                                "FIELD_OUTSIDE_OBJECT");
                    }
                    if (++frame.directCount
                            > MAX_OBJECT_FIELDS) {
                        throw limitFailure("OBJECT_WIDTH");
                    }
                    maxObjectFields = Math.max(
                            maxObjectFields,
                            frame.directCount);
                    continue;
                }

                if (token == JsonToken.END_OBJECT
                        || token == JsonToken.END_ARRAY) {
                    if (active.isEmpty()) {
                        throw new IOException(
                                "UNBALANCED_JSON_STRUCTURE");
                    }
                    Frame closed = active.pop();
                    if ((token == JsonToken.END_ARRAY)
                            != closed.array) {
                        throw new IOException(
                                "UNBALANCED_CONTAINER_KIND");
                    }
                    continue;
                }

                boolean startsObject =
                        token == JsonToken.START_OBJECT;
                boolean startsArray =
                        token == JsonToken.START_ARRAY;
                boolean isNode = startsObject
                        || startsArray
                        || token.isScalarValue();
                if (!isNode) {
                    throw new IOException(
                            "UNEXPECTED_JSON_TOKEN");
                }

                int depth = active.size();
                if (depth > MAX_NODE_DEPTH) {
                    throw limitFailure("NODE_DEPTH");
                }
                maxDepth = Math.max(maxDepth, depth);

                if (active.isEmpty()) {
                    if (++roots > 1) {
                        throw new IOException(
                                "MULTIPLE_TOP_LEVEL_VALUES");
                    }
                    if (!startsObject) {
                        throw new IOException(
                                "EXPECTED_ROOT_OBJECT");
                    }
                } else if (active.peek().array) {
                    Frame array = active.peek();
                    if (++array.directCount
                            > MAX_ARRAY_ENTRIES) {
                        throw limitFailure("ARRAY_WIDTH");
                    }
                    maxArray = Math.max(
                            maxArray, array.directCount);
                }

                nodes = Math.addExact(nodes, 1L);
                if (nodes > MAX_NODE_COUNT) {
                    throw limitFailure("NODE_COUNT");
                }

                if (startsObject || startsArray) {
                    active.push(new Frame(startsArray));
                }
            }

            if (roots != 1 || !active.isEmpty()) {
                throw new IOException("INCOMPLETE_JSON");
            }

            return new Result(
                    wire.bytesRead(),
                    decoded.bytesRead(),
                    nodes, maxDepth,
                    maxArray, maxObjectFields);
        }
    }
}
~~~

### 13.3. Limitations of the Streaming Example

1. **Root contract** in this code requires a JSON object; if an asset permits top-level arrays, update the root check per source contract and adjust depth/metrics accordingly.
2. Jackson `maxNestingDepth` enforces parser **container nesting**; `depth=active.size()` counts **root-0 node depth**. Their units differ; test exact boundary values carefully.
3. Jackson `maxStringLength` enforces **string length per API/library version**, not automatically "UTF-8 bytes of the string." Enforcing `max_string_utf8_bytes` needs bounded byte measurement (avoiding materializing huge strings before limits), e.g., combining parser token caps with post-parse bounded checks.
4. `nodes` counts **object, array, and scalar nodes**, **excluding `FIELD_NAME` tokens as nodes**. Object width counts `FIELD_NAME`; array width counts each value/container element.
5. Duplicate-key detection is enabled via `STRICT_DUPLICATE_DETECTION`. Exact behavior and library settings must be tested on your deployment version.
6. If the parser fails mid-stream, **no complete `Result` profile exists**. Callers must store `FAIL/ERROR` with reason, byte counters read so far (if measured), raw provenance, and `profile_complete=false`. Never store default zero counts as PASS.
7. A payload **interrupted mid-parse** by timeout/external dependency may be `CHECK_ERROR`; an observed limit breach is a **confirmed limit breach**. Classify the cause before issuing rule outcomes.
8. `scan` only inspects the caller-supplied `InputStream`; it does not archive raw, check identity/ACL, publish to Kafka/DB, or coordinate offset transactions. Those belong to the intake pipeline.
9. When `wire` and `expanded` point to the same underlying stream when `gzipped=false`, closing via try-with-resources is safe on standard `InputStream`s, yet real implementations must verify stream lifecycle behavior.
10. Threshold order, `MAX_*` constants, and limits are **illustrative**. Run performance/fuzz tests, pin patched library versions, and standardize error mapping before production.

### 13.4. Distinguishing "Unknown" vs. "Confirmed Exceeded"

Example:

~~~text
Payload A:
  actual decompressed bytes = 4 MiB + 1
  parser scanner stopped right when byte exceeded limit
  observed_violation = DECOMPRESSED_BYTE_LIMIT
  full_profile_complete = false
  action = BLOCK / QUARANTINE (per policy)

Payload B:
  decompressor timed out after 2 MiB
  no sign of exceeding 4 MiB yet
  observed_violation = NONE_CONFIRMED
  measurement_state = CHECK_ERROR
  full_profile_complete = false
  action = HOLD / TECHNICAL_RETRY
~~~

Never lump both into `byte_limit_fail=true`; conversely, **never let A through** just because the scanner stopped before reading the whole document.

## 14. Java 17+: Iterative Tree Traversal Without Recursion

Once the **parser/gateway has cleared admission**, the system may hold an in-memory tree of `Map<String,Object>`, `List<?>`, and valid scalars. This section demonstrates a **non-recursive** inspector bounding node count, depth, width, and string UTF-8 bytes during traversal.

**Do not misunderstand:** an already-parsed tree means memory for that tree **has already been allocated**. The tree walker is a **second structural DQ/profiling layer**, not a substitute for the streaming parser limits in Section 13.

### 14.1. JSON-Like Tree Inspector with an Explicit Stack

~~~java
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class HierarchyTreeInspector {
    private HierarchyTreeInspector() {}

    public record Limits(
            int maxNodeDepthRootZero,
            long maxNodes,
            int maxArrayElements,
            int maxObjectProperties,
            int maxStringUtf8Bytes) {
        public Limits {
            if (maxNodeDepthRootZero < 0
                    || maxNodes < 1
                    || maxArrayElements < 0
                    || maxObjectProperties < 0
                    || maxStringUtf8Bytes < 0) {
                throw new IllegalArgumentException(
                        "Invalid structural limits");
            }
        }
    }

    public record Finding(
            String reasonCode,
            String jsonPointer,
            long observed,
            long limit) {}

    public record Inspection(
            boolean fullProfileComplete,
            long visitedNodeCount,
            int maxVisitedNodeDepth,
            long directArrayElementsVisited,
            int maxArrayWidthSeen,
            int maxObjectWidthSeen,
            List<Finding> findings) {
        public boolean structurallyWithinLimits() {
            return fullProfileComplete
                    && findings.isEmpty();
        }
    }

    private record Frame(
            Object node,
            int depth,
            String pointer) {}

    private static String escapePointer(String key) {
        return key.replace("~", "~0").replace("/", "~1");
    }

    private static Inspection violation(
            long nodes, int depth, long arrayElements,
            int maxArray, int maxObject, String reason,
            String pointer, long observed, long limit) {
        return new Inspection(
                false, nodes, depth, arrayElements,
                maxArray, maxObject,
                List.of(new Finding(
                        reason, pointer, observed, limit)));
    }

    public static Inspection inspect(
            Object root, Limits limits) {
        Objects.requireNonNull(limits);

        Deque<Frame> work = new ArrayDeque<>();
        work.push(new Frame(root, 0, ""));

        long nodes = 0;
        long arrayElements = 0;
        int maxDepth = 0;
        int maxArrayWidth = 0;
        int maxObjectWidth = 0;

        while (!work.isEmpty()) {
            Frame frame = work.pop();
            nodes = Math.addExact(nodes, 1);
            maxDepth = Math.max(maxDepth, frame.depth());

            if (nodes > limits.maxNodes()) {
                return violation(
                        nodes, maxDepth, arrayElements,
                        maxArrayWidth, maxObjectWidth,
                        "MAX_NODE_COUNT", frame.pointer(),
                        nodes, limits.maxNodes());
            }
            if (frame.depth()
                    > limits.maxNodeDepthRootZero()) {
                return violation(
                        nodes, maxDepth, arrayElements,
                        maxArrayWidth, maxObjectWidth,
                        "MAX_NODE_DEPTH", frame.pointer(),
                        frame.depth(),
                        limits.maxNodeDepthRootZero());
            }

            Object value = frame.node();
            if (value instanceof Map<?, ?> object) {
                int width = object.size();
                maxObjectWidth = Math.max(
                        maxObjectWidth, width);
                if (width > limits.maxObjectProperties()) {
                    return violation(
                            nodes, maxDepth, arrayElements,
                            maxArrayWidth, maxObjectWidth,
                            "MAX_OBJECT_PROPERTIES",
                            frame.pointer(), width,
                            limits.maxObjectProperties());
                }

                // Width is already within cap; sort for stable
                // first-finding path across runs.
                List<Map.Entry<?, ?>> entries =
                        new ArrayList<>(object.entrySet());
                for (Map.Entry<?, ?> entry : entries) {
                    if (!(entry.getKey() instanceof String)) {
                        return violation(
                                nodes, maxDepth, arrayElements,
                                maxArrayWidth, maxObjectWidth,
                                "NON_JSON_OBJECT_KEY",
                                frame.pointer(), 1, 0);
                    }
                }
                entries.sort(
                        Comparator.comparing(
                                e -> (String) e.getKey()));
                for (int i = entries.size() - 1; i >= 0; i--) {
                    Map.Entry<?, ?> entry = entries.get(i);
                    String escaped = escapePointer(
                            (String) entry.getKey());
                    work.push(new Frame(
                            entry.getValue(), frame.depth() + 1,
                            frame.pointer() + "/" + escaped));
                }
            } else if (value instanceof List<?> array) {
                int width = array.size();
                maxArrayWidth = Math.max(maxArrayWidth, width);
                if (width > limits.maxArrayElements()) {
                    return violation(
                            nodes, maxDepth, arrayElements,
                            maxArrayWidth, maxObjectWidth,
                            "MAX_ARRAY_ELEMENTS",
                            frame.pointer(), width,
                            limits.maxArrayElements());
                }
                arrayElements = Math.addExact(
                        arrayElements, width);
                for (int i = width - 1; i >= 0; i--) {
                    work.push(new Frame(
                            array.get(i), frame.depth() + 1,
                            frame.pointer() + "/" + i));
                }
            } else if (value instanceof String str) {
                int utf8Bytes = str.getBytes(
                        StandardCharsets.UTF_8).length;
                if (utf8Bytes > limits.maxStringUtf8Bytes()) {
                    return violation(
                            nodes, maxDepth, arrayElements,
                            maxArrayWidth, maxObjectWidth,
                            "MAX_STRING_UTF8_BYTES",
                            frame.pointer(), utf8Bytes,
                            limits.maxStringUtf8Bytes());
                }
            } else if (
                    value == null
                    || value instanceof Number
                    || value instanceof Boolean) {
                // JSON scalar.
            } else {
                return violation(
                        nodes, maxDepth, arrayElements,
                        maxArrayWidth, maxObjectWidth,
                        "UNSUPPORTED_PARSED_NODE_TYPE",
                        frame.pointer(), 1, 0);
            }
        }

        return new Inspection(
                true, nodes, maxDepth,
                arrayElements, maxArrayWidth,
                maxObjectWidth, List.of());
    }
}
~~~

### 14.2. Reading Results Without Treating Truncated Profiles as Complete

- When no violations occur, `fullProfileComplete=true`; total nodes, max depth, and direct array elements reflect **the entire input tree**.
- On violation, the code **fails fast** and sets `fullProfileComplete=false`. `visitedNodeCount` is only the count visited **before stopping** and must never be persisted as final `total_node_count`.
- `MAX_ARRAY_ELEMENTS` reports array width exceeding the limit **before traversing descendants**, protecting downstream CPU/memory.
- `MAX_NODE_DEPTH` measures **all nodes from root depth 0**, including scalars; this differs from parser container-nesting limits.
- `maxStringUtf8Bytes` measures bytes on the **parsed string value**, not raw JSON escaped string length. Huge strings must be stopped by the parser before allocation; `getBytes` also allocates a copy while measuring.
- Root can be any Java object in this method; enforce root object/array types per source contract **before or in a separate rule**.
- A tree produced by a JSON parser has no cycles; if a caller supplies a hand-built Java object graph with **cycles/shared container references**, the loop runs until hitting the node/depth budget. If reference graphs must be supported, add a visited set and distinguish node occurrences from distinct entities.
- `NON_JSON_OBJECT_KEY` is a **representation/caller-context error** when passing a non-JSON `Map`; do not label the JSON source invalid if the adapter caused it.
- Numeric lexical length, duplicate JSON keys, wire bytes, and decompression **cannot be recovered** from parsed Maps/Lists; handle them at parser/admission.

### 14.3. Testing on Sample Tree R-1

~~~java
// Place inside a method or test in the same package.
import java.util.List;
import java.util.Map;

Object tree = Map.of(
    "id", "R-1",
    "groups", List.of(
        Map.of(
            "name", "A",
            "members", List.of(
                Map.of("id", "U1"),
                Map.of("id", "U2"))),
        Map.of(
            "name", "B",
            "members", List.of())),
    "metadata", Map.of(
        "tags", List.of("x", "y"))
);

HierarchyTreeInspector.Limits limits =
    new HierarchyTreeInspector.Limits(
        5, 17, 2, 3, 100);

HierarchyTreeInspector.Inspection report =
    HierarchyTreeInspector.inspect(tree, limits);

// Expected results:
// fullProfileComplete     = true
// visitedNodeCount        = 17
// maxVisitedNodeDepth     = 5
// directArrayElements     = 6
// maxArrayWidthSeen       = 2
// maxObjectWidthSeen      = 3
// structurallyWithinLimits = true

// If business rule groups[*].members min=1,
// R-1 STILL fails because group B is empty. Tree limits PASS
// does not replace per-path business cardinality.
~~~

In a real Java file, place `import` statements at the top of the file and the execution snippet inside `main` or a test method; never put `import` inside a method. The snippet merely illustrates **invocation and expected outcomes**, without claiming execution inside the learner's environment.

### 14.4. Boundary Tests on Thresholds

| Test | Policy | Input | Result |
| --- | --- | --- | --- |
| `depth=5` | max depth 5. | Leaf at depth 5. | PASS. |
| `depth=6` | max depth 5. | Leaf at depth 6. | `MAX_NODE_DEPTH`. |
| `nodes=17` | max nodes 17. | Tree R-1. | PASS. |
| `nodes=18` | max nodes 17. | Add scalar `note` to group B (width still within cap). | `MAX_NODE_COUNT`. |
| `array_len=2` | max 2. | `members=["U1","U2"]`. | PASS. |
| `array_len=3` | max 2. | Add `"U3"`. | `MAX_ARRAY_ELEMENTS`. |
| `object_props=3` | max 3. | Root R-1. | PASS. |
| `object_props=4` | max 3. | Add root field `notes`. | `MAX_OBJECT_PROPERTIES`. |
| `string_bytes=3` | max 3 bytes. | `"abc"`. | PASS. |
| `string_bytes=4` | max 3 bytes. | `"Đab"` (2+1+1 bytes). | `MAX_STRING_UTF8_BYTES`. |

**Important note:** in UTF-8, `"Đa"` consists of `Đ` (2 bytes) and `a` (1 byte) → **3 bytes**, passing limit 3; appending `b` produces `"Đab"` → **4 bytes**, failing `max=3`. Always check actual bytes rather than character counts or `String.length()`.

## 15. Pipeline Control Flow and Routing

### 15.1. Diagram from Raw Bytes to Decision

~~~mermaid
flowchart TD
    A[Receive payload with tenant/source identity] --> B[Count actual bytes, enforce wire limit]
    B --> C{Wire size valid?}
    C -->|Exceeded| D[LIMIT_FAIL + raw/provenance evidence]
    C -->|Passed| E[Decompress with byte/rate caps and timeout]
    E --> F{Decompressed within cap?}
    F -->|Size exceeded| D
    F -->|Timeout/error| G[CHECK_ERROR: technical hold]
    F -->|Passed| H[Streaming parser: limits, duplicate keys, token counts]
    H --> I{Parser / structural admission?}
    I -->|Malformed/confirmed limit| J[REJECT or QUARANTINE with evidence]
    I -->|Checker outage| G
    I -->|Passed| K[JSON/tree snapshot and per-path cardinality rules]
    K --> L{Mandatory structural rules complete?}
    L -->|PENDING/CHECK_ERROR| G
    L -->|FAIL| J
    L -->|PASS| M[Business validity/accuracy/consistency/uniqueness/timeliness]
    M --> N{Product/record gates pass?}
    N -->|No| J
    N -->|Yes| O[Curated staging + audit]
    O --> P[Source/Batch/Stream release gate]
    P --> Q{Source, policy, permissions, and snapshot complete?}
    Q -->|Yes| R[Publish controlled version]
    Q -->|No| S[HOLD, never default PASS]
    D --> T[Quarantine/case store, preserve raw if required by policy]
    J --> T
    G --> U[Bounded retry or incident]
    U --> V[Re-evaluate new version]
    T --> V
    V --> K
~~~

The diagram is a **decision pattern**: you may use Kafka transactions or DB intake/outbox, yet **never commit the source offset** before a durable state is persisted per your reliability contract. If the raw archive fails, never mark "safely quarantined" and drop the replay path.

### 15.2. Evidence When the Parser Stops Early

Example payload exceeding the 50,000-node limit when the scanner sees node 50,001:

~~~text
tenant/source              = A / ORDER_API
receipt_id                 = r-501
source_event_id/revision   = E-501 / 1 (if reliably parsed)
raw_object_ref             = secure-ref:raw/r-501
raw_sha256_full            = UNKNOWN unless full raw archive verified
wire_bytes                 = 250000
decompressed_bytes         = 370000
max_nodes_policy           = 50000
visited_nodes_at_failure   = 50001
observed_breach            = MAX_NODE_COUNT
full_profile_complete      = false
max_node_depth_full        = UNKNOWN
decision                   = LIMIT_FAIL / QUARANTINE
policy_version             = HIER-DQ-v3
~~~

Do not fill `max_node_depth_full=0` since traversal stopped before knowing. You may record `max_depth_observed_so_far` annotated as a **lower bound**, never as the final measurement.

### 15.3. When Parser-Layer Errors Do Not Fully Determine Root Cause

| Observation | Confirmed? | Action |
| --- | --- | --- |
| Actual received bytes exceed hard cap. | Yes, `SIZE_LIMIT_EXCEEDED`. | Block, retain minimum evidence and reason. |
| Gzip stream has bad CRC / truncated data. | Confirmed invalid decompression; classify source vs. transport. | Parse/transport error with raw ref; never fabricate content cardinality. |
| Invalid JSON syntax after complete decompression. | Confirmed syntax invalid per parser/schema. | REJECT/technical quarantine per contract. |
| Parser library crash from bug/outage. | Not certain source is faulty. | `CHECK_ERROR`/incident; do not blindly count confirmed invalid. |
| SQL recursive CTE timeout. | No full profile from SQL. | `CHECK_ERROR`; never log `nodes=0` or depth PASS. |
| Parent reference not yet arrived. | Structural limits may PASS; consistency `PENDING`. | Hold release until mandatory reference completes. |

### 15.4. A Document Can PASS Structure Yet FAIL Business Rules

~~~text
resource_admission = PASS
total_nodes = 100
max_depth = 5
items.length = 3
items[*].discounts.length <= 10

business_accuracy = FAIL (total_amount != sum(line_totals))
business_uniqueness = FAIL (duplicate payment_operation_id)

final_decision = QUARANTINE / REJECT per policy
~~~

**Structural PASS is not equivalent to `DATA_QUALITY` PASS**. A small, shallow document can still fail accuracy, relationships, or timeliness.

## 16. Rules by Business Status: Draft vs. Paid Orders

### 16.1. Never Apply the Same `minItems` to Every Order

Consider:

~~~json
{
  "order_id": "O-901",
  "status": "PAID",
  "fulfilment_type": "PHYSICAL",
  "items": [],
  "addresses": []
}
~~~

Under an illustrative policy:

- `items` must be an array with **1–500 lines** when `status=PAID`.
- `addresses` must have **1–5 addresses** when `status=PAID` and `fulfilment_type=PHYSICAL`.
- When `status=DRAFT`, both arrays may be empty.
- When `status` is invalid or missing, **never default to `DRAFT`** to bypass `minItems`.

### 16.2. Illustrative SQL Query

~~~sql
WITH examined AS (
    SELECT
        document_snapshot_id,
        business_object_id,
        payload,
        payload ->> 'status' AS order_status,
        payload ->> 'fulfilment_type'
            AS fulfilment_type,
        jsonb_typeof(payload -> 'items')
            AS items_type,
        jsonb_typeof(payload -> 'addresses')
            AS addresses_type,
        CASE
            WHEN jsonb_typeof(payload -> 'items') = 'array'
                THEN jsonb_array_length(payload -> 'items')
            ELSE NULL
        END AS item_count,
        CASE
            WHEN jsonb_typeof(payload -> 'addresses') = 'array'
                THEN jsonb_array_length(
                    payload -> 'addresses'
                )
            ELSE NULL
        END AS address_count
    FROM dq_hierarchy_documents
)
SELECT
    document_snapshot_id, business_object_id,
    order_status, fulfilment_type,
    items_type, item_count,
    addresses_type, address_count,
    CASE
        WHEN order_status IS NULL
            THEN 'STATUS_MISSING_OR_NULL'
        WHEN order_status NOT IN ('DRAFT', 'PAID')
            THEN 'INVALID_ORDER_STATUS'
        WHEN items_type IS DISTINCT FROM 'array'
            THEN 'ITEMS_MISSING_NULL_OR_WRONG_TYPE'
        WHEN item_count > 500
            THEN 'ITEMS_ABOVE_MAX'
        WHEN order_status = 'PAID'
             AND item_count < 1
            THEN 'PAID_ORDER_NO_ITEMS'
        ELSE 'PASS'
    END AS items_rule_state,
    CASE
        WHEN fulfilment_type IS NULL
            THEN 'FULFILMENT_TYPE_MISSING'
        WHEN fulfilment_type NOT IN (
            'PHYSICAL', 'DIGITAL'
        ) THEN 'INVALID_FULFILMENT_TYPE'
        WHEN addresses_type IS DISTINCT FROM 'array'
            THEN 'ADDRESSES_MISSING_NULL_OR_WRONG_TYPE'
        WHEN address_count > 5
            THEN 'ADDRESSES_ABOVE_MAX'
        WHEN order_status = 'PAID'
         AND fulfilment_type = 'PHYSICAL'
         AND address_count < 1
            THEN 'PHYSICAL_PAID_NO_ADDRESS'
        ELSE 'PASS'
    END AS addresses_rule_state
FROM examined;
~~~

**Read cautiously:** the query returns **preliminary states per group**. If `order_status` is invalid, `addresses_rule_state` may still show PASS because the physical-paid requirement did not trigger; that **is not a whole-record PASS**. The decision layer must combine **all mandatory rules** and never interpret one local PASS as a valid business document.

Furthermore, `items_type IS DISTINCT FROM 'array'` collapses missing/null/wrong-type into one quick-block bucket. When detailed evidence is needed, record separate outcomes for `MISSING_PROPERTY`, `EXPLICIT_NULL`, and `WRONG_TYPE` as in Section 10.1.

### 16.3. Checking Individual Elements After Cardinality

An array with 10 items where one item has `sku=null` or `quantity=0` can still make the order **invalid**, even though `minItems/maxItems` passed. To inspect:

~~~sql
SELECT
    d.document_snapshot_id,
    i.ordinality - 1 AS item_index,
    jsonb_typeof(i.item_node) AS item_type,
    i.item_node ->> 'sku' AS sku,
    i.item_node ->> 'quantity' AS quantity_text,
    CASE
        WHEN jsonb_typeof(i.item_node) <> 'object'
            THEN 'ITEM_NOT_OBJECT'
        WHEN NOT (i.item_node ? 'sku')
            THEN 'SKU_MISSING'
        WHEN NULLIF(BTRIM(i.item_node ->> 'sku'), '') IS NULL
            THEN 'SKU_BLANK_OR_NULL'
        WHEN jsonb_typeof(i.item_node -> 'quantity') <> 'number'
            THEN 'QUANTITY_NOT_NUMBER'
        ELSE 'STRUCTURAL_FIELDS_PRESENT'
    END AS preliminary_item_state
FROM dq_hierarchy_documents AS d
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(d.payload -> 'items') = 'array'
            THEN d.payload -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS i(item_node, ordinality);
~~~

`STRUCTURAL_FIELDS_PRESENT` **does not prove `quantity` is a positive integer**. Add rules for non-fractional numeric type, range/domain, and amount consistency. Never cast client-supplied data straight to `::integer` before guarding type/range, as SQL casts can throw; use a proper validator and detailed evidence.

## 17. Detecting Join Fanout When Flattening Nested JSON to Tables

### 17.1. Why Can Post-Explode Row Counts Rise Rightly or Wrongly?

Suppose an order has:

~~~text
items = 100 line objects
each item.discounts = 10 discounts
each item.taxes = 5 tax allocations
~~~

If a query joins **discounts and taxes simultaneously on the same item**:

\[
100 \times 10 \times 5 = 5,000\ \text{joined rows}.
\]

Yet the count of **valid order lines** remains **100**, not 5,000. A `COUNT(*)` report after joining can inflate line items, revenue, or violation rates.

### 17.2. An Intentional Cross-Product Query for Illustration

~~~sql
WITH items AS (
    SELECT
        d.document_snapshot_id,
        i.ordinality - 1 AS item_index,
        i.item_node
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'items') = 'array'
                THEN d.payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS i(item_node, ordinality)
)
SELECT
    i.document_snapshot_id,
    i.item_index,
    COUNT(*) AS joined_rows
FROM items AS i
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(
            i.item_node -> 'discounts'
        ) = 'array'
            THEN i.item_node -> 'discounts'
        ELSE '[]'::jsonb
    END
) AS disc(discount_node)
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(
            i.item_node -> 'taxes'
        ) = 'array'
            THEN i.item_node -> 'taxes'
        ELSE '[]'::jsonb
    END
) AS tax(tax_node)
GROUP BY i.document_snapshot_id, i.item_index;
~~~

An item with an **empty `discounts` or `taxes` array** disappears completely due to `CROSS JOIN`, causing **false incompleteness**. An item where both arrays have multiple elements suffers row multiplication. This query merely demonstrates the grain mistake; **never use its output to count order lines**.

### 17.3. Counting Each Branch Before Joining

~~~sql
WITH items AS (
    SELECT
        d.document_snapshot_id,
        i.ordinality - 1 AS item_index,
        i.item_node
    FROM dq_hierarchy_documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'items') = 'array'
                THEN d.payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS i(item_node, ordinality)
)
SELECT
    document_snapshot_id, item_index,
    CASE
        WHEN jsonb_typeof(item_node -> 'discounts') = 'array'
            THEN jsonb_array_length(
                item_node -> 'discounts')
        ELSE NULL
    END AS discount_count,
    CASE
        WHEN jsonb_typeof(item_node -> 'taxes') = 'array'
            THEN jsonb_array_length(
                item_node -> 'taxes')
        ELSE NULL
    END AS tax_count,
    CASE
        WHEN jsonb_typeof(item_node -> 'discounts') = 'array'
         AND jsonb_typeof(item_node -> 'taxes') = 'array'
            THEN
                jsonb_array_length(
                    item_node -> 'discounts')::BIGINT
                * jsonb_array_length(
                    item_node -> 'taxes')::BIGINT
        ELSE NULL
    END AS estimated_cross_join_rows
FROM items;
~~~

This estimates **row count when both arrays are non-empty and cross-joined completely**, not business entity count or actual rows if filters apply. Compute with `BIGINT` to avoid `integer` overflow; with many branches and huge sizes, use `NUMERIC`/checked multiplication or a **budgeted product** so numbers do not overflow before blocking.

### 17.4. Designing Child Tables at the Right Grain

Instead of joining every branch at once:

~~~text
orders:
  (tenant_id, order_id, source_revision)

order_lines:
  (tenant_id, order_id, line_id)

order_line_discounts:
  (tenant_id, order_id, line_id, discount_index)

order_line_taxes:
  (tenant_id, order_id, line_id, tax_index)
~~~

Each child table should have proper PKs, FK/relationship checks, and count checks:

\[
\#\text{order lines expected}
=\sum_{\text{orders}}\operatorname{len}(\text{items}).
\]

With `line_index` alone, inserting/reordering items during corrections shifts identity; prefer a **stable source line ID** when available. If the source lacks line IDs, define versioned position semantics and explicit duplicate/merge checks.

## 18. Paginated Arrays, Chunked Data, and Whole-Structure Completeness

### 18.1. One Page Having Enough Elements Does Not Prove Full Document Receipt

Suppose an API returns 2,500 members across pages:

~~~text
page 1: 1,000 members, next_token=token-2
page 2: 1,000 members, next_token=token-3
page 3:   500 members, next_token=null
manifest: total_unique_members=2,500 (with source snapshot)
~~~

If the job stops after page 2, `page_items.length ≤ 1000` PASSES on both pages yet **the document is missing 500 members**. Two layers are required:

- **Per-page safety:** cap bytes, elements, and depth of each response to prevent DoS.
- **Cross-page completeness:** stable source snapshot ID, next tokens/final marker, page sequence, expected total/unique keys, duplicate page keys, and checksum/manifest.

### 18.2. Four Situations That Must Not Be Conflated

| Situation | Appropriate State | Reason |
| --- | --- | --- |
| Page 3 has not arrived and `token-3` is still active. | `PENDING`. | Full document not yet finalized. |
| Source confirms complete yet page 3 is absent. | `MISSING_PAGE/INCOMPLETE`. | Evidence shows expected source slice is missing. |
| API times out before fetching final marker. | `CHECK_ERROR`. | Unknown whether page set is complete. |
| Source manifest `COMPLETE_ZERO` with zero data pages. | `COMPLETE_ZERO`. | Evidenced empty set, not a source reception failure. |

Never treat `next_token=null` as "complete set" if APIs can bug out, pagination snapshots drift, or source manifests are unconfirmed. For critical datasets, reconcile expected distinct IDs and snapshot watermarks.

### 18.3. Two Pages Containing the Same Elements Do Not Increase Completeness

~~~text
page1: IDs A, B, C
page2: IDs C, D, E
physical page item count = 6
distinct member IDs     = 5
~~~

If expected unique IDs = 6, completeness = `5/6`, **not 6/6**. Equally, never delete one occurrence of `C` if the source contract treats **two occurrences as meaningful** (such as timeseries measurements): pick the **identity grain** before using `DISTINCT`.

### 18.4. Too Many Chunks Is Also a Size Risk

100,000 pages of 100 KiB each can blow the total budget even though every page is under the per-page limit. Enforce:

~~~text
max_page_wire_bytes
max_page_decompressed_bytes
max_pages_per_snapshot
max_distinct_business_keys
max_aggregate_uncompressed_bytes
max_total_nodes_after_assembly
max_total_processing_time
~~~

For file manifests/batch streams, set similar limits on **shard count, file count, total bytes, total nodes, and TTL**. Never cap only individual messages.

## 19. Distribution Profiling: Spotting Anomalies Without Misreading Thresholds

### 19.1. What Quantities Should Be Profiled?

Per tenant/source/asset/schema version:

- `array_length` distribution on meaningful paths (p50/p95/p99/max).
- **Max node depth**, total nodes, max direct branch width distributions.
- `wire_bytes`, `decompressed_bytes`, and expansion ratio distributions.
- Rates of **missing**, explicit `null`, empty, wrong type per field.
- Documents exceeding `minItems/maxItems` or parser admission caps.
- Rates of `CHECK_ERROR/PENDING` and **measurement coverage**.
- Ratio of **flattened rows / original logical entities** and duplicate keys.
- Documents containing "never-before-seen" paths after schema/source deploys.

### 19.2. Simple SQL Histogram for Top-Level Arrays

~~~sql
WITH profiled AS (
    SELECT
        d.tenant_id,
        d.source_system,
        d.source_contract_version,
        d.document_snapshot_id,
        CASE
            WHEN jsonb_typeof(d.payload -> 'items') = 'array'
                THEN jsonb_array_length(d.payload -> 'items')
            ELSE NULL
        END AS items_length
    FROM dq_hierarchy_documents AS d
)
SELECT
    tenant_id, source_system, source_contract_version,
    COUNT(*) AS parsed_document_snapshots,
    COUNT(items_length) AS measurable_item_arrays,
    COUNT(*) FILTER (
        WHERE items_length IS NULL
    ) AS item_array_missing_or_wrong_type,
    MIN(items_length) AS min_items,
    MAX(items_length) AS max_items,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY items_length
    ) AS p50_items,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY items_length
    ) AS p95_items,
    COUNT(*) FILTER (
        WHERE items_length > 500
    ) AS item_arrays_above_business_max
FROM profiled
GROUP BY tenant_id, source_system,
         source_contract_version
ORDER BY tenant_id, source_system,
         source_contract_version;
~~~

**Never treat `measurable_item_arrays / parsed_document_snapshots` as overall source completeness**: the table holds only **parsed** documents. Receipts blocked by byte/depth caps **do not appear here**. Combine with intake receipts, required-source registries, and business-period denominators. `PERCENTILE_CONT` ignores NULLs, so it describes **measurable groups**, not unparseable documents.

### 19.3. Is a High Percentile Always an Error?

No. For example, p99 depth jumping from 7 to 12 might reflect:

- A new feature adding valid metadata.
- A different source schema version.
- A producer accidentally double-wrapping layers.
- Abuse or multi-encoded/nested payloads.
- A different customer/source mix in the new cohort.

A drift alert is an **investigation signal**. Check policies, source deploys, schema versions, sample sizes, expected workloads, and authoritative sources before declaring a confirmed FAIL. Conversely, **hard resource caps** must still block breaches even if the source offers a business explanation.

### 19.4. The Unmeasured Rate Is Also a Metric

If 30% of documents have unmeasurable `items_length` due to wrong-type or absent `items`, p95 across the remaining 70% can look spotless. A good dashboard displays side-by-side:

~~~text
expected_docs / observed_docs
admission_pass / limit_blocked / parse_failed / check_error
items_present / explicit_null / empty / wrong_type
items_array_length_p50 / p95 / p99
max_node_depth_p95 / max
total_node_count_p95 / max
measurement_coverage
rule_fail_count / rule_fail_rate with stated denominator
~~~

Never beautify numbers by dropping all `CHECK_ERROR`s from the table while showing a 100% PASS rate.

## 20. Risks Across the Six Quality Dimensions

| Dimension | Hierarchical Issue | Substantive Control |
| --- | --- | --- |
| **Completeness** | Missing `items` or last page; empty array when business needs ≥1. | Presence/null/`minItems`, pagination manifest, expected keyset. |
| **Validity** | Array field becomes string, depth/numeric limits exceeded, duplicate JSON keys. | Parser rules + type/path constraints, schema version. |
| **Accuracy** | Item quantities or total amounts wrong despite right element count. | Per-line arithmetic and authoritative reconciliation source. |
| **Consistency** | Child reference mismatches parent; sibling sum disagrees with header. | FK/parent-child checks, source snapshot, aggregate consistency. |
| **Uniqueness** | Duplicate line keys or join fanout creating multiple business records. | Business key uniqueness and projection count controls. |
| **Timeliness** | Last page backfilled past deadline, parser overload adds lag. | Event/ready times, watermarks, SLAs, capacity/latency metrics. |

**Element counts, nesting depth, and size** are **structural and operational** metrics; they do not replace business quality checks. A small, shallow document can still fail accuracy; a large, deep document can be valid for an asset designed around that structure.

## 21. Decision Contract: Which Results Qualify to Proceed?

### 21.1. Explainable Status Structure

A finding should retain at least:

~~~text
document_snapshot_id / source_event_id / source_revision
tenant_id / source_system / source_contract_version
raw_receipt_id / raw_reference / content_encoding
policy_version / rule_id / rule_version
node_path / path_semantics_version / expected_node_type
metric_name / unit / depth_convention
min_inclusive / max_inclusive
measurement_state / outcome / reason_code
observed_value (if measured)
profile_complete / partial_lower_bound (if stopped early)
evidence_ref / evaluator_build / evaluation_as_of
owner_team / severity / handling_action
~~~

`measurement_state=COMPLETE` can pair with `outcome=FAIL`. When **node 50,001** is encountered against limit 50,000, that is a **confirmed limit violation**, even without measuring the rest of the document. Persist `limit_breach_confirmed=true` and `profile_complete=false`, rather than claiming `total_nodes=50,001` as exact for the whole document.

### 21.2. Never Conflate Unmeasured States with Zero

| State | Value to Display | Consequence |
| --- | --- | --- |
| Array genuinely empty | `observed_count=0`, `measurement=COMPLETE`. | May PASS or FAIL depending on `minItems`. |
| Array absent from document | `observed_count=NULL`, `MISSING_PROPERTY`. | Presence rule decides. |
| Array is JSON `null` | `observed_count=NULL`, `EXPLICIT_NULL`. | Null policy decides. |
| Array wrong type | `observed_count=NULL`, `WRONG_TYPE`. | Type validity FAIL. |
| Not all pages received | `observed_count=NULL` for full set, `PENDING`. | Hold final release. |
| Decompressor timeout | `observed_count=NULL`, `CHECK_ERROR`. | Technical retry/hold. |
| Width seen exceeding cap | `observed_count_at_least=cap+1`, `LIMIT_FAIL`. | Evidenced block; no need to scan further. |

### 21.3. Final Decision Matrix

| Signal | Record-Level Verdict | Release |
| --- | --- | --- |
| Admission caps PASS, all mandatory structural/business rules PASS. | `ACCEPT`. | Must still clear source/product/security gates. |
| Minor optional rule FAILS and usage permits. | `WARN`. | Conditional; retain warning/evidence. |
| Confirmed required `minItems/maxItems` FAIL. | `REJECT/QUARANTINE` per policy. | No. |
| Confirmed parser cap breach. | `LIMIT_FAIL`/technical quarantine. | No. |
| Parser/checker outage; insufficient data to measure. | `CHECK_ERROR`. | No for mandatory rules. |
| Pagination unfinalized, watermark incomplete. | `PENDING`. | Do not finalize whole set. |
| Source/manifest completely absent. | `MISSING_SOURCE/UNKNOWN`. | Never publish 100% completeness. |
| Data legitimately suppressed/erased. | `SUPPRESSED`. | Never re-publish, even if all rules PASS. |
| Confirmed duplicate payment side effect. | `CRITICAL_GATE_FAIL`. | Block and incident. |

### 21.4. Discrepancies Between Parser and SQL Must Be Flagged

If the streaming parser records:

~~~text
full_profile_complete = true
node_count = 17
max_depth_root_zero = 5
source_snapshot = S1
canonicalization_version = C1
~~~

yet PostgreSQL on **the same document S1, contract C1** measures `visited_node_count=16`, potential causes include:

- A field dropped during transformation.
- Parser duplicate-key semantics differing from JSONB.
- Different `null`/missing handling.
- Recursive query truncated by a cap or error.
- Source snapshot or normalized payload not actually identical.

Never arbitrarily default to "smaller is safer" or "the database count is more trustworthy." Retain both pieces of evidence, diff raw/canonical snapshots, and investigate why definitions or payloads diverged.

## 22. Safe Handling When Limits Are Exceeded or Checks Fail

### 22.1. Handling Categories to Separate

| Category | Example | Handling Path |
| --- | --- | --- |
| **Hard-size limit** | Uncompressed payload > max. | Abort stream read/parse per budget; reject/quarantine metadata with source. |
| **Hard-depth/node limit** | Parser sees depth > limit or node cap+1. | Limit violation confirmed; avoid allocating large tree "just to measure." |
| **Business cardinality fail** | `PAID items=[]`. | Quarantine/reject with path+rule evidence, producer correction. |
| **Wrong type/missing field** | `items="[]"` or no `items`. | Separate type/presence rule FAIL. |
| **Technical parser/checker error** | Abnormal parser library failure or SQL timeout. | `CHECK_ERROR`, bounded technical hold/retry, no blind data FAIL. |
| **Incomplete assembly** | Page 3 unarrived, expected manifest unfinalized. | `PENDING`, never treat observed partial as complete set. |
| **Source drift** | Line items surge 10× after schema deploy. | Profiling/alert; verify before changing limits. |
| **Security/suppression** | Raw holds secrets or restricted data. | Privacy/security workflow takes priority; never expose payload. |

### 22.2. Evidence When Full Raw Bytes Could Not Be Read

If the stream aborts immediately when wire bytes exceed the cap, the system may only hold a **prefix** and source metadata. Never claim `raw_sha256` is the hash of the **entire payload** if the whole stream was not read. Design:

~~~text
bytes_observed_before_stop = 1048577
wire_size_limit = 1048576
observed_breach = WIRE_SIZE_LIMIT
full_raw_document_available = false
raw_sha256_full = UNKNOWN
prefix_sha256 = hash of prefix (if policy permits)
broker/source reference = stable locator
decision = LIMIT_FAIL
profile_complete = false
~~~

Only when an **independent secure channel archives the full raw payload** may `raw_sha256_full` be recorded from that archive after integrity checks. Storing huge payloads in quarantine purely for forensics can break the very hard caps protecting the system; policy must specify **bounded secure capture** and retention.

### 22.3. Quarantine Cases Must Not Multiply on Retries

~~~text
physical_receipt_id       = receipt-501
logical_event_key         = A/ORDER_API/E-501/rev1
document_snapshot_id      = snapshot-E501-r1
policy_version            = HIER-DQ-v3
case_key                  = A/ORDER_API/E-501/r1/HIER-DQ-v3
reason                    = MAX_NODE_COUNT
observed_lower_bound      = 50001
limit                     = 50000
~~~

A broker redelivery with the same logical event/revision and fingerprint must not create a **new invalid business case** merely because `receipt_id`/offset changed. If the **same key/revision arrives with a different fingerprint**, log **`KEY_PAYLOAD_CONFLICT`** and preserve both pieces of evidence rather than silently overwriting the old case.

### 22.4. Retries Are Only for Recoverable Causes

- **Timeout/dependency outage:** retry with backoff, cap, and owner.
- **Confirmed business `minItems` FAIL:** retrying the exact same bytes rarely fixes it; require a producer correction with source revision or approved contract change.
- **Confirmed gzip bomb/oversize:** never blindly deserialize on a larger worker; handle via formal contract review / capacity change if the payload is legitimate.
- **Missing pages:** wait/re-fetch exact page/snapshot, guarding against duplicate page keys and late arrivals.
- **Parser library bug:** record `CHECK_ERROR` and fix the tool rather than closing the case as "invalid data."

Upon hitting retry cap, **escalate/quarantine with an owner**; never drop raw evidence or auto-release.

### 22.5. Releasing After Correction

A record blocked by `PAID_ORDER_NO_ITEMS` may publish only when:

1. An **authoritative correction event/source snapshot**, source revision, or valid fix protocol arrives.
2. **Byte admission/depth/node/width** are re-measured on the new payload, rather than patching `items` in the database and bypassing the parser.
3. `items[*]` types, quantities, prices, unique line keys, and totals pass.
4. Mandatory rules for **completeness, validity, accuracy, consistency, uniqueness, timeliness** re-run per usage.
5. Privacy/consent and source manifests, plus batch/product gates, verify cleanly.
6. New decision, evidence/owner/approval are recorded while retaining historical failures.
7. An idempotent snapshot/side effect is published without re-issuing already-executed payments.

**Never erase history** once a record is fixed; old/new decisions explain quality evolution over time and prevent SLA whitewashing.

## 23. Recovery, Replay, and Versioning Policies

### 23.1. Replay with Same Input and Different Run ID Is Not a New Document

~~~text
event_identity    = A/ORDER_API/E-501/rev1
input_fingerprint = F1
first_run         = stream-run-20261210-A
replay_run        = backfill-run-20261212-B
~~~

With the same logical key/revision and identical canonical payload, do not create duplicate business documents, cases, or financial side effects. However, a **new evaluation** may need to be recorded if:

- Parser/library build fixed a bug.
- Rule policy/version changed.
- A new reference snapshot became authoritative.
- Source correction/eligibility changed.

When comparing before vs. after, explicitly state whether it is **same baseline or changed policy**. An unchanged dataset can produce different violation counts if `maxItems` rises from 500 to 700.

### 23.2. Backfill with a Different Parser Version

Suppose raw JSON contains a duplicate `"items"` key. The old parser kept the last key, while the new parser enables strict duplicate detection:

~~~text
same raw_sha256
old parser: accepted normalized JSONB
new parser: DUPLICATE_PROPERTY_FAIL
~~~

This may be an **improvement in defect detection**, not evidence that the source suddenly broke today. Retain historical evidence, source contract, parser version, issue impact, and restatement if old data was published.

### 23.3. Changing Depth Conventions

Never change "root depth 0" to "root depth 1" under the same metric key while still writing `max_node_depth=5`. Version it:

~~~text
metric_name = max_node_depth_root_zero
metric_definition_version = 2
observed_value = 5
unit = edges
~~~

The parser library can keep its own metric:

~~~text
metric_name = max_open_container_nesting
observed_value = 5
unit = simultaneously_open_containers
~~~

These two metrics must never be compared as the same unit; write mapping tests verifying across root types and scalar leaves.

### 23.4. Never Loosen Limits Just to Make a Backfill Succeed

A backfill payload 200 levels deep against limit 20:

- Might reflect a valid source schema change requiring **review of capacity, parser limits, security, and downstream schemas**.
- Might be a producer bug generating infinite wrapper loops.
- Might be abuse or a structure forbidden by the contract.

**Never tweak production limits ad hoc just to push a job through**, and never drop old incident logs/evidence. Follow change control: change request, owner approval, testing on representative data, new version rollout, and downstream checks.

### 23.5. Preserve Historical Timeliness State

If the last page arrives on 12/12 instead of the 10/12 deadline, completeness on the new snapshot may rise, yet `on_time_coverage_at_deadline` for 10/12 **does not retroactively increase**. Store:

~~~text
event_time
source_commit_time
ingest_time
document_assembled_at
measurement_completed_at
ready_at
business_deadline
verification_as_of
publication_time
~~~

Never overwrite `ready_at` with source `event_time` to hide lag caused by parsing, oversize rejections, or reprocessing.

## 24. Security and Protection Against Resource Abuse

### 24.1. Parser Limits Are Part of the Trust Boundary

An authenticated source **is not guaranteed** to always emit safe data: application bugs, re-ingested corrupt raw data, or attackers abusing input sources can occur. Defend in depth:

- Gateway/transport byte limits and authenticated tenancy.
- Decompression with **decoded byte caps, CPU/time budgets, and ratio alerts**.
- JSON/XML parser depth/token limits and duplicate-key semantics.
- Avoid deserializing into unbounded object graphs.
- Tree walkers with node/width budgets.
- Downstream flatten/joins with **fanout/row budgets**.
- Bounded queues, rate limits, retry caps, and backpressure on quarantine/outbox.
- Metrics free of high-cardinality PII and immune to unbounded client-controlled labels.

### 24.2. Never Leak Faulty Payloads via Logging

Suppose an event holds `email`, `phone`, account number, or token. Never dump the full document into `error_message` on size violations; log:

~~~text
receipt_id
source/tenant trusted identity
reason_code
observed_bytes_at_stop
configured_limit
policy_version
safe evidence ref (if available)
trace_id (opaque, no PII)
timestamp
~~~

Raw content belongs only in an **access-controlled, retention-governed store**, not shared error topics. Even hashes of emails/phones can be dictionary-attacked and require access protection.

### 24.3. Distinguish Security Blocks from Data-Quality Failures

A 500 MiB payload exceeding the cap may be a malformed source or a DoS; `SIZE_LIMIT_EXCEEDED` alone does not prove an attack. Conversely, if a system detects leaked credentials inside a payload, trigger a **security workflow** alongside DQ rather than emitting just a `WARN` row.

If data is subject to **erasure/suppression**, reprocessing/backfills must never resurrect it merely because it passed parser limits. Tombstones and data rights must apply across raw, staging, curated, quarantine, backups, and serving per policy.

### 24.4. Legitimately Huge Data Can Be Split Safely

When the business genuinely requires 1 million samples, the answer is not necessarily "raise max JSON array to 1 million." Alternatives:

- Split into pages/chunks with snapshots/manifests and stable IDs.
- Offload large data blocks to access-controlled object storage while events carry references.
- Streaming parsers/iterators instead of full tree materialization.
- Separate metadata from large binary attachments.
- Transmit total counts / expected IDs via a signed control manifest.

**Changing transport shapes must still preserve completeness/uniqueness/ordering**: splitting a large array into 100 chunks and losing chunk 99 does not make the whole document complete just because the other 99 chunks were small and valid.

## 25. Boundary Test Suite

Separate tests into:

- **Unit:** verify depth/width/node conventions and policy outcomes.
- **Parser/integration:** verify byte limits, duplicate JSON keys, compression, memory budgets, and DB JSONB measurements.
- **Pipeline/E2E:** verify source completeness, retry/backfill, quarantine, idempotency, and release gates.

Each test must assert **expected state, measured value (if any), rule version, source snapshot, and evidence completeness**, not just HTTP status.

| Case | Input / Situation | Expected Verification |
| --- | --- | --- |
| **T01** | `items` absent from payload, field required. | `MISSING_PROPERTY`, not `length=0`. |
| **T02** | `"items":null`. | `EXPLICIT_NULL`, not treated as empty array. |
| **T03** | `"items":[]`, `DRAFT` allows `min=0`. | Cardinality PASS. |
| **T04** | `"items":[]`, `PAID` requires `min=1`. | `PAID_ORDER_NO_ITEMS` confirmed FAIL. |
| **T05** | `"items":{}`. | `WRONG_TYPE`, never call `jsonb_array_length` directly. |
| **T06** | `"items":"[]"`. | `WRONG_TYPE`, never auto-parse string into array. |
| **T07** | `"items":[null]`. | Structural `length=1`; element type FAIL. |
| **T08** | `items` has one object with empty SKU. | Structural cardinality may PASS, SKU validity FAILS. |
| **T09** | `items` has two objects with same SKU when source allows multiple lots. | Uniqueness by **line identity**; never dedupe blindly. |
| **T10** | `items` has 500 elements, `max=500`. | PASS at inclusive max boundary. |
| **T11** | `items` has 501 elements, `max=500`. | Business cardinality FAIL even though parser is safe. |
| **T12** | `discounts=[]`, `min=0`. | PASS, parent not dropped from report. |
| **T13** | Group A has 2 members, B has 0, per-group `min=1`. | A PASS, B FAIL with exact path. |
| **T14** | Total members=2, group B empty. | Aggregate ≥1 does not satisfy `∀group minItems`. |
| **T15** | `groups` wrong type, guarded `jsonb_array_elements` yields 0 instances. | Root type FAIL; never infer all groups PASS. |
| **T16** | Root object has 3 properties, `max=3`. | PASS. |
| **T17** | Root object has 4 properties, `max=3`. | Object width FAIL. |
| **T18** | Raw JSON has two `status` keys. | Strict parser duplicate detection; post-parse JSONB cannot prove absence. |
| **T19** | Root depth 0, leaf depth 5, max depth 5. | PASS. |
| **T20** | Leaf depth 6, max depth 5. | Node depth FAIL. |
| **T21** | Parser nesting counts open containers; DQ depth uses root 0. | Test convention mapping; never compare raw integers blindly. |
| **T22** | Tree R-1 has exact 17 nodes, `maxNodes=17`. | PASS and `fullProfileComplete`. |
| **T23** | Tree R-1 + one scalar = 18 nodes, `maxNodes=17`. | `NODE_COUNT_FAIL`; profile partial. |
| **T24** | Tree walker returns `visitedNodes=18` after fail-fast. | Never record final `total_nodes=18` if descendants remain. |
| **T25** | Array 10,000 entries, cap 10,000. | PASS admission width (other gates independent). |
| **T26** | Array 10,001 entries, cap 10,000. | `ARRAY_WIDTH_LIMIT`. |
| **T27** | One object with 501 properties, parser object cap 500. | Blocked before large materialization. |
| **T28** | String `"Đa"` with UTF-8 byte limit 3. | PASS (2+1 bytes). |
| **T29** | String `"Đab"` with byte limit 3. | FAIL (4 bytes). |
| **T30** | JSON escaped `"\\u0110"` vs. literal `"Đ"`. | Raw byte sizes differ; decoded semantic strings may match. |
| **T31** | Non-BMP emoji, Java `String.length()`. | UTF-16 code units differ from codepoints/UTF-8 bytes. |
| **T32** | Raw input 1 MiB exact cap, EOF immediately after. | PASS. |
| **T33** | Raw input 1 MiB + 1 byte. | Fails upon reading byte over cap; no unbounded allocation. |
| **T34** | `Content-Length` claims 1 KiB, stream sends 3 MiB. | Count actual bytes and block; ignore untrusted header. |
| **T35** | Compressed wire 300 KiB, decoded 300 MiB. | Decompressed cap stops before parsing. |
| **T36** | Small expansion ratio yet decoded bytes exceed absolute cap. | Still block; ratio does not override absolute cap. |
| **T37** | Gzip CRC/truncation error. | Parse/decompression error with raw provenance; never set `items.length=0`. |
| **T38** | Decompressor times out before hitting hard cap. | `CHECK_ERROR`; never conclude `SIZE_LIMIT_FAIL`. |
| **T39** | Parser saw node 50,001 against cap 50,000. | Confirmed node-cap breach, `full_profile=false`. |
| **T40** | Raw archive lacks full bytes when parser stopped. | Never fabricate full `raw_sha256`. |
| **T41** | JSONB re-serialization bytes smaller than raw bytes. | Compare metrics by unit; never substitute for wire size. |
| **T42** | `pg_column_size(payload)` small due to compression. | Never infer heap/wire limits PASSED. |
| **T43** | Recursive CTE stops at depth cap while nodes still have children. | `traversal_cutoff_has_children=true`; counts partial. |
| **T44** | Recursive SQL times out. | `CHECK_ERROR`; never return full node/depth profile PASS. |
| **T45** | One order has 100 items, each with 10 discounts × 5 taxes. | Cross join 5,000 rows, business lines remain 100. |
| **T46** | `LEFT JOIN LATERAL` with empty array. | `COUNT(*)=1` for parent, `COUNT(child)=0`. |
| **T47** | `items:[null]` via LATERAL. | JSON `null` is one array element; valid business count may be 0. |
| **T48** | Two source revisions of the same order. | Current grain does not multiply orders; history retains revisions. |
| **T49** | Backfill same event/revision with new run ID. | Deduplicate logical identity; never duplicate curated cases/side effects. |
| **T50** | Same event/revision with different canonical fingerprint. | `KEY_PAYLOAD_CONFLICT`, keep both pieces of evidence. |
| **T51** | Required source has zero receipts. | Expected registry/manifest detects gap; no fake 0% defects. |
| **T52** | Manifest `COMPLETE_ZERO` and empty output. | Evidenced empty; record rate N/A. |
| **T53** | API 2,500 members, received 2 pages × 1,000 with next token remaining. | `PENDING`/incomplete, not "complete." |
| **T54** | Page 3 arrives with 500 IDs, snapshot stable. | Keyset/cross-page checks before locking 2,500. |
| **T55** | Two pages share a duplicate member ID. | Physical element count differs from distinct key count. |
| **T56** | 100,000 pages each below per-page cap. | Aggregate pages/bytes/node budgets block when exceeded. |
| **T57** | A page returns a different hash for the same page key/snapshot. | Page payload conflict; never silently overwrite. |
| **T58** | `WARN` in analytics yet settlement requires exact items. | Decision follows intended usage, not one global flag. |
| **T59** | Source document arrived on time yet parser overload delayed readiness. | Timeliness breach; keep event/ready times separate. |
| **T60** | Active privacy erasure, backfill from old raw. | Suppression still applies; never re-publish prohibited data. |

### 25.1. Integration Test: JSON and Byte Limits

~~~text
Given:
  hard wire cap = 1,048,576 bytes
  decoded cap   = 4,194,304 bytes
  max node count = 50,000

Case A:
  exactly 1,048,576 wire bytes and valid JSON
  EXPECT: byte boundary PASS; structural result depends on content.

Case B:
  1,048,577 wire bytes
  EXPECT: WIRE_LIMIT_FAIL, no unbounded parse.

Case C:
  gzip wire 300 KiB, decoded 5 MiB
  EXPECT: DECOMPRESSED_LIMIT_FAIL, no tree materialization.

Case D:
  syntactically valid JSON with >50,000 nodes
  EXPECT: NODE_COUNT_LIMIT, profile_complete=false.
~~~

Do not test `Case A` solely via "HTTP 200" when the document may violate business rules; **byte PASS** is not **record ACCEPT**.

### 25.2. Integration Test: Raw vs. JSONB

~~~text
Raw1: {"a":1,"b":2}
Raw2: { "b" : 2, "a" : 1 }

EXPECTED:
  raw_sha256 may differ
  canonical JSONB text may be equal
  JSONB node count/depth equal
  byte wire count may differ
  no false payload conflict solely because raw bytes differ
  if source contract compares raw signatures: respect contract
~~~

### 25.3. Integration Test: Fanout Does Not Break Completeness

~~~text
Root order id O-1001
items = 100
each item discounts = 10
each item taxes = 5

EXPECTED:
  order logical count = 1
  item logical count = 100
  discounts = 1,000
  taxes = 500
  naive discounts x taxes joined rows = 5,000
  report business item_count stays 100
~~~

### 25.4. Integration Test: End-of-Period Incomplete Pagination

~~~text
Manifest expected member IDs = 2,500
page 1 = 1,000 IDs, next=token-2
page 2 = 1,000 IDs, next=token-3
page 3 = NOT_RECEIVED

EXPECTED:
  structurally safe each page
  observed IDs at most 2,000 distinct
  overall member completeness <= 80%
  assembly state = PENDING before completion deadline
  no final release
~~~

If the manifest is missing or untrusted, **never treat 2,500 as true expected** merely because the client sent a header. Verify source and snapshot.

### 25.5. Property-Based Tests

For a fully parsed pure tree:

\[
\text{totalNodes}
=\text{objectNodes}
+\text{arrayNodes}
+\text{scalarNodes}.
\]

Under root depth 0:

\[
0\le \max\text{Depth}
\le \text{totalNodes}-1\quad\text{if totalNodes}\ge1.
\]

For each array:

\[
0\le\operatorname{len}(\text{array})
\le\operatorname{maxArrayLengthSeen}.
\]

These invariants apply only when the **profile is complete**. When parser/traversal halts early, only **lower bounds** remain meaningful. Tests must verify code never uses partial metrics to claim full coverage.

## 26. Practice Scenarios

### Scenario A — Counting Nodes, Depth, and Array Elements Accurately

Use JSON `R-1` from Section 2:

~~~json
{
  "id": "R-1",
  "groups": [
    {
      "name": "A",
      "members": [
        {"id": "U1"},
        {"id": "U2"}
      ]
    },
    {
      "name": "B",
      "members": []
    }
  ],
  "metadata": {"tags": ["x", "y"]}
}
~~~

**Prompts:**

1. Compute object nodes, array nodes, scalar nodes, and total nodes.
2. Compute root object property count, max array length, and total direct array elements.
3. Compute max node depth and max container depth under root=0.
4. Under rule `groups[*].members minItems=1, maxItems=200`, which instances FAIL?
5. If a member `{"id":"U3"}` is added to group B, how do total nodes, direct array elements, and max depth change?
6. If a scalar field `"note":"ok"` is added to group B's object instead of adding a member, which metrics change?
7. If policy only checks `maxDepth≤5` and `totalNodes≤20`, can we conclude all business rules PASS?

### Scenario B — Missing/Null/Empty and Status-Dependent Cardinality

An order service receives four payloads:

~~~json
{"order_id":"O1","status":"DRAFT","items":[]}
~~~

~~~json
{"order_id":"O2","status":"PAID","items":[]}
~~~

~~~json
{"order_id":"O3","status":"PAID","items":null}
~~~

~~~json
{"order_id":"O4","status":"PAID","items":[null]}
~~~

Policy: `DRAFT` allows 0–500 lines; `PAID` requires 1–500 lines **and every line must be an object with non-blank SKU and positive integer quantity**.

**Prompts:**

1. Determine structural array length (or why unmeasurable) for O1–O4.
2. Give min/maxItems outcomes for each order.
3. Why does O4 have length=1 yet still FAIL?
4. If a payload omits `items`, may it be defaulted to `[]` and marked PASS under `DRAFT` policy?
5. List the reason codes to record, and which node path each attaches to.
6. If the parser times out before knowing whether `items` is an array, which state should be recorded?
7. If `items` has 501 valid elements, distinguish **business FAIL** from **resource cap**.

### Scenario C — Wire Bytes, Decoded Bytes, and Parser Depth

Gateway has example limits: wire≤1 MiB, decoded≤4 MiB, max node depth root0≤20, total nodes≤50,000, per-array width≤10,000.

Consider:

~~~text
Payload P1:
  wire = 700 KiB, decoded = 5 MiB, depth = unknown

Payload P2:
  wire = 1 MiB + 1 byte, decoded = unknown

Payload P3:
  wire = 200 KiB, decoded = 350 KiB
  parser saw node 50,001, did not finish payload

Payload P4:
  wire = 300 KiB, decoded = 400 KiB
  parser service timed out mid-read
  no observed limit breach
~~~

**Prompts:**

1. Classify each payload as a confirmed limit breach or technical `CHECK_ERROR`, naming the exact limit.
2. Can `max_depth=0` be recorded for P1–P4 when parsing did not finish?
3. When P3 stops at node 50,001, which values are **lower bounds**, and which cannot be asserted?
4. Why does checking only wire bytes fail to protect against compression bombs?
5. If raw source was halted mid-stream, may full `raw_sha256` be recorded?
6. Explain the difference between `String.length()`, UTF-8 byte length, and raw JSON literal bytes with Unicode escapes.
7. Design retry/hold handling for P4 without turning a checker outage into a confirmed data FAIL.

### Scenario D — Post-Flatten Row Counts and Multiplication Risks

An order has 120 items. Each item has 2 discounts and 3 tax allocations. Business rules allow at most **100 order lines** and at most **5 discounts per line**. A query currently does:

~~~text
orders
 -> CROSS JOIN items
 -> CROSS JOIN discounts
 -> CROSS JOIN taxes
 -> COUNT(*)
~~~

**Prompts:**

1. Compute true order line count and post-cross-join row count.
2. Compute total discount entries and tax allocation entries.
3. Does `maxItems=100` PASS? Does `maxDiscountsPerLine=5` PASS?
4. If an item has `discounts=[]`, what happens to that item in `CROSS JOIN`?
5. Explain how to retain parents with `LEFT JOIN LATERAL` and the difference between `COUNT(*)` and `COUNT(child)`.
6. Propose PKs/unique keys for `orders`, `order_lines`, `line_discounts`, and `line_taxes`.
7. Why does `COUNT(DISTINCT sku)` not necessarily equal order line count?
8. Beyond cardinality/depth, which other DQ dimensions must be checked before settlement?

### Scenario E — Paginated Data and Source Missingness

An API returns members in a snapshot whose manifest confirms **2,500 unique member IDs**. Day 1:

~~~text
page1: 1000 entries, all unique
page2: 1000 entries, of which 100 IDs already appeared in page1
next_token=page3
page3: not yet received
~~~

Next day, page 3 returns 500 **new unique IDs** with a final marker.

**Prompts:**

1. How many physical array entries arrived on Day 1, and how many distinct IDs?
2. Compute Day 1 keyset coverage against expected 2,500 IDs.
3. After page 3, what are total physical entries and distinct IDs? What is keyset coverage?
4. Does the final marker alone prove the keyset reached all 2,500?
5. If page 2 is resent with the same page key yet different contents, how should it be handled?
6. Without a trusted expected manifest/source snapshot, can 100% completeness be published solely because `next_token=null`?
7. Does every page staying under its per-page size cap guarantee the whole document stays within total size/node/time budgets?
8. If all 2,500 IDs arrive tomorrow, does yesterday's timeliness deadline automatically PASS?

### Scenario F — Production Control Design

A system has 40 tenants and multiple sources sending hierarchical JSON. Some arrays reach 10,000 elements; some sources send XML, data requires PII protection, and there are corrections and nightly backfills. The pipeline runs Java 17+ and PostgreSQL, and must meet product SLAs without crashing on abnormal payloads.

**Prompts:**

1. Propose **control layers** from ingress byte limits to product release.
2. Define metrics and **units**: wire bytes, decoded bytes, max node depth, total nodes, array width, object width, valid business lines.
3. Describe how to store the rule registry by asset/source/schema version/usage and wildcard paths.
4. Design evidence when the parser stops early or SQL times out; distinguish `LIMIT_FAIL` from `CHECK_ERROR`.
5. Explain handling for JSON duplicate keys, XML entity expansion, and graph cycles.
6. Propose a receipt/document snapshot/measurement/decision/quarantine model with clear identity and provenance.
7. Which limits should be checked **per page**, and which over the **entire assembled snapshot**?
8. List at least 10 test cases covering byte caps, depth, cardinality, missing/null/empty, replay, fanout, unknown measurement, and privacy.
9. Explain how to prevent duplicate business side effects during backfills.
10. Explain why a "100% schema valid" report is not yet `DATA_QUALITY PASS`.

## 27. Suggested Answers and Verification

### Answer A — Hand Calculation on R-1

1. **6 object nodes, 4 array nodes, 7 scalar nodes, total 17 nodes**. Objects are root, two groups, two member objects, and metadata.
2. Root has **3 properties**. Max array length **2**. Total direct elements across four arrays: `2+2+0+2=6`.
3. **Max node depth = 5**, **max container depth = 4** under root=0.
4. `/groups/0/members` length 2 PASSES; `/groups/1/members` length 0 FAILS when `minItems=1`.
5. Adding member `U3` to B adds **one object and one scalar**, so nodes increase from **17 to 19**; total direct array elements from **6 to 7**; max node depth remains **5**.
6. Adding scalar field `note:"ok"` to group B adds **one scalar node**, nodes go from **17 to 18**; group B's direct object property count rises from 2 to 3; tree-wide max object property count stays **3** (root already has 3); array elements stay 6; max depth stays 5.
7. **No.** Resource caps PASS, yet `groups[1].members minItems=1` still FAILS. Check per-path cardinality, types, member IDs, and other DQ dimensions.

### Answer B — Separating Type, Presence, and Business Status

1. O1 = array length 0; O2 = array length 0; O3 = explicit null, **no array length**; O4 = array length 1.
2. O1 min0/max500 **PASS**; O2 min1 **FAIL**; O3 **type/null FAIL**, valid length unassessable; O4 min1/max500 **PASSES for structural element count**.
3. O4 contains **JSON `null`**, not an item object with SKU and quantity. `ITEM_NOT_OBJECT` at `/items/0`; cardinality PASS alone is insufficient.
4. No. `MISSING_PROPERTY` differs from `EMPTY_ARRAY`. Default to empty array only if the source contract permits, and never use defaults to hide a required field on `PAID`.
5. O2: `PAID_ORDER_NO_ITEMS` at `/items`; O3: `ITEMS_EXPLICIT_NULL` at `/items`; O4: `ITEM_NOT_OBJECT` at `/items/0`. O1 violates no `minItems` rule in the example.
6. `measurement_state=CHECK_ERROR`, `observed_length=UNKNOWN`; never record 0/FAIL without evidence.
7. `501` violates **business `maxItems=500`**. If the resource max array width is 10,000, the payload is **safe to parse yet contract-invalid**. If the resource cap were also 500, block it at parser/admission to protect resources. Separate reason codes and stages.

### Answer C — Admission Order and Measurement States

1. P1 **`DECOMPRESSED_LIMIT_FAIL`** (5 MiB > 4 MiB); P2 **`WIRE_LIMIT_FAIL`** (1 MiB + 1 > 1 MiB); P3 **`NODE_COUNT_LIMIT_FAIL`** (saw node 50,001 > 50,000); P4 **`CHECK_ERROR`** from parser timeout with no cap breach observed.
2. **No.** When depth is unmeasured, report `max_depth_full=NULL/UNKNOWN`; `0` is a meaningful measurement for a root-only scalar/empty value, never a substitute for missing.
3. Definitely known: **visited at least 50,001 nodes**, so `total_nodes≥50,001`. Unknown: final total, true tree max depth, or downstream instances. Set `profile_complete=false`.
4. Small compressed bytes can expand hugely; measure **actual uncompressed bytes**, bound CPU/time, and bound parser resources independently.
5. No, unless a **verified complete raw archive** exists via a separate channel. When retaining only a prefix, record `prefix_hash` and `full_raw_hash=UNKNOWN`.
6. `String.length()` counts **UTF-16 code units**, Unicode codepoints are distinct, and UTF-8 bytes are distinct again. Raw JSON literals may contain escape sequences, whitespace, quotes, or encodings differing from decoded values.
7. Bounded retry with backoff, preserve raw/provenance and checker build, `CHECK_ERROR`/technical hold, block releasing unexecuted mandatory checks; upon recovery create a new evaluation with reliable results.

### Answer D — Fanout and Right Grain

1. **120 order lines**, yet `120×2×3=720` rows after cross-joining.
2. **240 discount entries** and **360 tax allocation entries**.
3. `maxItems=100` **FAILS** since 120 > 100; `maxDiscountsPerLine=5` **PASSES** since each line has 2 discounts, assuming valid types.
4. An item with `discounts=[]` **disappears from the result** of `CROSS JOIN discounts`, causing false incompleteness at the order-line grain.
5. `LEFT JOIN LATERAL ... ON TRUE` preserves the parent; when child is empty, `COUNT(*)` may be 1 while `COUNT(child)` is 0. With JSONB `null` elements, distinguish **SQL NULL** from **JSON `null`**.
6. Example PKs: `orders(tenant,order_id)`; `order_lines(tenant,order_id,line_id)`; `line_discounts(tenant,order_id,line_id,discount_id_or_index)`; `line_taxes(tenant,order_id,line_id,tax_id_or_index)`. If using index as key, version reorder semantics and check stable identity.
7. One SKU can appear on multiple valid order lines (by warehouse, lot, price, fulfillment), so `COUNT(DISTINCT sku)` can be smaller than line count.
8. At minimum: SKU/quantity validity, amount accuracy, child–parent referential consistency, duplicate operation/line uniqueness, expected source completeness, and timeliness.

### Answer E — Incomplete Pagination and Duplicate Keys

1. Day 1 received **2,000 physical array entries**; page 2 overlaps 100 IDs with page 1, leaving **1,900 distinct IDs**.
2. Day 1 keyset coverage `1,900/2,500 = 76%`.
3. Page 3 adds 500 new IDs, so total physical entries **2,500**, distinct IDs **2,400**, keyset coverage `2,400/2,500 = 96%`. Still **missing 100 unique expected IDs**, even though physical item count equals 2,500.
4. **No.** A final marker only evidences completion of one pagination stream; you must still reconcile expected distinct keys/manifest and snapshot consistency.
5. **`PAGE_PAYLOAD_CONFLICT`** keyed by `(tenant,source,snapshot,page_key)`, preserving both pieces of evidence and verifying with source; never silently `ON CONFLICT DO NOTHING` or overwrite.
6. No. `next_token=null` may be a valid final response, yet does not prove all expected business IDs arrived without a trusted control manifest.
7. No. Enforce **`max_pages`, `total_bytes`, `total_nodes`, `total_distinct_keys`, `total_time`** across the whole assembled document.
8. No. Backfilling improves completeness on the new snapshot yet must never alter historical **`ready_at`/as-of-deadline** status.

### Answer F — Implementation Plan

1. **Ingress** source auth/byte limits → **decompression caps/timeouts** → **stream parser limits/duplicate detection** → **path cardinality/tree profile** → **business DQ/lineage** → **source/product/security gates** → **atomic publish**.
2. State units explicitly: wire bytes; decoded bytes; max node depth (root-0 edges); total nodes; direct array elements; direct object properties; per-path valid business lines. Retain full/partial flags and policy version.
3. Registry keyed by asset/source/contract/usage/path/metric/min/max/null policy/applicability; wildcard rules must specify **`PER_INSTANCE`** or **`AGGREGATE`** semantics.
4. When hitting a cap, log **confirmed limit breach** and lower bound with `profile_complete=false`. On parser/SQL outage before conclusion, log `CHECK_ERROR` rather than zero counts or blind data FAILs.
5. Enable duplicate-key detection **before JSONB**, configure XML parsers against entity expansion/XXE with resource caps; if working on reference graphs, add cycle detection/visited sets/budgets by identity.
6. Receipt by transport identity + raw ref/hash; document by source business identity/revision/snapshot; measurement by evaluation/rule/path; decision by policy/usage; quarantine by logical identity/evidence with ACL/owner/SLA. Never substitute run ID for business ID.
7. Per page: bytes, decoded size, depth, width, parse validity. Whole snapshot: total pages/bytes/nodes, keyset completeness, duplicate pages/IDs, total business counts, source manifest, and deadline.
8. Examples: size `limit−1`/`limit`/`limit+1`, gzip bomb, nested depth cap, array empty vs. missing/null, duplicate JSON key, malformed XML, SQL timeout, 100,000 pages, fanout, same-key retry, missing source, privacy suppression.
9. Idempotent event/operation identities, unique constraints, transactional outbox/inbox, provider tokens, and `UNKNOWN_EFFECT` reconciliation; releases never trigger payments/emails twice.
10. Because schema validity only proves one set of structural rules; data can still miss sources/keys, have wrong values, break relationships, duplicate operations, arrive late, or face usage restrictions.

## 28. Pre-Production Checklist for Hierarchical Limits

### Definitions and Policies

- [ ] Asset, source, tenant, intended usage, contract/schema version, and owner are defined.
- [ ] Documented **root depth convention**, counted node types, byte units, and meaning of array counts.
- [ ] `minItems/maxItems` set per path, business status, and applicability; never one max for all arrays.
- [ ] Separate policies exist for missing property, `null`, empty array, wrong type, and `NOT_APPLICABLE`.
- [ ] **Resource caps** and **business DQ thresholds** are separated, both with policy versions/effective dates.
- [ ] Limits defined for node count, depth, direct width, string/numeric tokens, wire/decoded bytes, page count, and total assembly budget.
- [ ] Thresholds are validated via profiling, load tests, and data owner/security approval; never loosened blindly on job failures.

### Ingress and Parsers

- [ ] Measure **actual wire bytes**, not just `Content-Length`.
- [ ] Bound **actual decompressed bytes** and decompression time/CPU.
- [ ] Parser enforces nesting/token/string/number caps and handles duplicate object keys per contract.
- [ ] Never materialize the full tree before resource admission checks.
- [ ] Stop early when hard limits breach; store lower bound and `profile_complete=false`.
- [ ] Parser timeout/OOM/SQL checker outages are distinguished from confirmed data violations.
- [ ] Raw archive/provenance is securely managed; never fabricate full hashes for unread raw streams.
- [ ] Backpressure/quotas/retry caps protect against oversized and poison messages.

### Structural and Business Measurement

- [ ] Total nodes, max node depth, array width, and object properties are counted under matching definitions.
- [ ] Every path instance has evidence; wildcard rules are not evaluated by sums when per-instance applies.
- [ ] SQL calling JSONB functions uses type guards without equating missing/null to empty.
- [ ] Recursive SQL profiling runs only on bounded documents; truncations/timeouts never pass as full.
- [ ] Java tree walker uses bounded iterative traversal without unbounded recursion.
- [ ] Per-element validity, unique business keys, and parent–child consistency are checked.
- [ ] Flattening prevents fanout; orders/lines/discounts/taxes have separate grains/keys.
- [ ] Paginated/chunked sources verify full snapshots/manifests and duplicate page IDs.

### Decisions and Monitoring

- [ ] Registry tracks **expected mandatory rules**; missing rule results never default to PASS.
- [ ] Measurement states and decision outcomes are persisted independently when needed.
- [ ] Violations include rule/version, instance path, observed value/lower bound, limit, reason code, and evidence ref.
- [ ] Quarantine/reject/technical holds have owners/SLAs, revalidation, and audits.
- [ ] Replay/backfill never multiplies logical documents, cases, or business side effects.
- [ ] Dashboards separate physical receipts, parsed documents, source expected, and full/partial profiles.
- [ ] Metrics include p50/p95/p99/max, measurement coverage, limit failures, `CHECK_ERROR`, and pending counts.
- [ ] As-of/deadline history is preserved; late backfills never rewrite old SLAs.
- [ ] Suppression/erasure rights and sensitive payload retention are checked before publish/replay.
- [ ] Tested boundary ±1 cases, gzip bombs, deep/wide trees, missing/null/empty, pagination, races, and critical errors.

## Key Takeaways

- **Cardinality, nesting depth, and byte size are three distinct quantities**: a 2-element array does not equal 2 business records; a 17-node tree can be 5 levels deep; raw bytes do not equal JSONB storage bytes.
- **Root depth conventions are part of the contract.** Explicitly state root=0, whether scalar leaves or only containers count, and verify alignment with parser libraries.
- **Missing fields, `null`, empty arrays, and wrong types must never be coerced to the same zero.** `items=[]` can PASS in `DRAFT` and FAIL in `PAID`.
- **Measure before allocating huge structures**: enforce actual wire bytes, actual decoded bytes, and parser nesting/token budgets before business cardinality checks.
- **JSONB does not preserve every raw JSON trait**, notably whitespace, key ordering, and duplicate object keys. Keep proper raw references/hashes and check duplicates at the parser when contracted.
- **Per-path rules and full-tree budgets complement each other**. Passing resource caps does not prove group/member/item business rules pass.
- **Flattening and pagination require grain and cross-page completeness checks**: joins can multiply rows, while many small pages can still miss members or exceed aggregate budgets.
- **An early-halted profile is not a complete profile.** An observed breach is FAIL evidence; unmeasured values must remain `UNKNOWN`/partial rather than 0 or PASS.
- **Reruns, replays, and backfills must preserve identity/version, evidence, permissions, and timeliness history** without multiplying side effects or erasing error trails.
- In `DATA_QUALITY`, hierarchical structures are reliable only when count, depth, and size controls pair with **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, backed by auditable source and product gates.
