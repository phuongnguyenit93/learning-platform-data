# Recording Error Locations by Field and Element Path

## 1. Why Are Error Locations Part of Data Quality?

A **DATA_QUALITY** system ingests JSON orders containing customer details, shipping addresses, item lists, and deeply nested attributes. When an order fails, an alert saying `order-002: INVALID_DATA` tells you **which record failed**, yet fails to tell you **which field, which element index, why it failed, or what source needs fixing**.

Instead, the system needs an actionable finding:

```json
{
  "documentId": "order-002",
  "ruleId": "DQ-ITEM-QUANTITY",
  "ruleVersion": "v1",
  "outcome": "FAIL",
  "reasonCode": "NON_POSITIVE_QUANTITY",
  "instanceLocation": "/items/1/quantity",
  "parentLocation": "/items/1",
  "arrayIndex": 1,
  "message": "Quantity must be an integer greater than 0",
  "evidenceRef": "dq-evidence://restricted/case-42"
}
```

The path `/items/1/quantity` pinpoints **the `quantity` field on the second array element** (0-based indexing). It is a coordinate within a **specific document version**, neither a durable product identifier nor proof that the overall document passed or failed every rule.

Within the **Hierarchical Data** chapter, this lesson explains how to record error locations in JSON/object/array trees, preserve path meaning across parsing and transforms, and leverage that evidence for profiling, SQL/Java validation, error handling, and pipeline monitoring. A data quality system evaluates **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, not merely whether JSON braces match.

### Learning Objectives

Learners will be able to:

1. Distinguish **instance location**, **rule/schema location**, **physical source coordinates**, and **record identity**.
2. Generate and parse **JSON Pointer (RFC 6901)**, escape field names containing `~`/`/`, and apply **0-based array indexing**.
3. Log findings for missing attributes, JSON null values, wrong-type parent objects, and array elements without emitting fake child errors.
4. Design an error ledger holding **rule/version/outcome/reason/instance snapshot/provenance** without leaking PII.
5. Write PostgreSQL `jsonb` queries and Java 17 code outputting error locations with evidence over a golden dataset with verifiable counts.
6. Separate **document failure rate**, **field/element error counts**, **evaluation coverage**, and **downstream disposition**.
7. Handle array reordering, CDC revisions, duplicate keys, path migrations, and auditable correction/replay flows.

## 2. Four Coordinate Types That Must Not Be Conflated

| Type | Example | Question answered |
|---|---|---|
| **Instance location** | `/items/1/quantity` | Which node inside **this JSON instance** is being inspected? |
| **Parent location** | `/items/1` | Which parent object is observable when a field is missing? |
| **Rule/schema location** | `/$defs/item/properties/quantity/minimum` | Where is the rule defined within a specific schema version? |
| **Source location** | `topic=orders,partition=2,offset=5087` | Which receipt/file/event delivered the JSON payload? |

Some parsers also record **line/column/byte spans** in raw payloads to pinpoint physical origins. However:

- A **missing attribute** has no byte span because it does not exist in raw bytes.
- JSON whitespace, Unicode escapes, UTF-8 encoding, key ordering, and pretty-printing alter byte offsets and lines.
- PostgreSQL `jsonb` preserves neither object key order, duplicate keys, nor original raw formatting.
- After transformation/normalization, paths in the output instance may **differ** from source paths.

JSON Pointer is therefore a **logical position inside a tree**, whereas byte offsets and source refs are **physical/provenance coordinates** managed separately. Never deduce raw byte offsets by counting characters in re-serialized JSON.

### 2.1. Locations Always Need Record Scope

`/items/1/quantity` can appear across millions of orders. An error location is meaningful only when paired with:

```text
(source_system, tenant_id, source_document_id,
 source_document_version / event_version,
 instance_snapshot_ref, coordinate_space,
 instance_location)
```

To identify a **rule evaluation**, include `evaluation_run_id, rule_id, rule_version, outcome, reason_code`. A broker redelivery must not fabricate a new logical error. A correction altering `items` may shift index 1 to point at **a completely different product**.

### 2.2. Root, Object, and Array Differ

Given JSON:

```json
{
  "customer": {"id": "C-10"},
  "items": [
    {"sku": "A", "quantity": 2},
    {"sku": "B", "quantity": 0}
  ]
}
```

We obtain:

| JSON Pointer | Meaning |
|---|---|
| `""` (empty string) | Entire root value. |
| `/customer` | The `customer` object. |
| `/customer/id` | The customer's `id`. |
| `/items` | The `items` array. |
| `/items/0` | First array element. |
| `/items/1/quantity` | `quantity` of the second element. |

**The Root Pointer is `""`, not `"/"`.** `"/"` addresses a property with an **empty-string name** on the root object. If the root itself is a string when the contract expects an object, report the fault at root `""` instead of fabricating dozens of unevaluable child errors.

## 3. JSON Pointer (RFC 6901): Writing Exact Paths

### 3.1. Pointer Tokens

A JSON Pointer is a string of reference tokens separated by `/`:

```text
""                         root
"/customer"                customer property
"/items/0/sku"             sku of the first element
"/items/1/quantity"        quantity of the second element
```

When the parent is an **object**, the token is the **exact property name**, including numeric names, empty names, or Unicode names. When the parent is an **array**, the token is a **0-based index** in canonical decimal form (`0` or digits with no leading zeros). Token `01` is **invalid for dereferencing an array index**, yet valid as an object property named `"01"`.

**Never assume token `0` is always an array index** before checking the parent node's type. For example, `/attributes/0` may reference key `"0"` on an object.

### 3.2. Escaping Field Names Containing `~` and `/`

Each property token encodes special characters as:

| Original character in token | Replacement |
|---|---|
| Tilde `~` | `~0` |
| Slash `/` | `~1` |

Example:

```json
{
  "metadata": {
    "shelf/row": {
      "~label": [
        {"id": ""}
      ]
    }
  }
}
```

The pointer to `id` is `/metadata/shelf~1row/~0label/0/id`.

If a field is named `"a~/b"`, the token becomes `a~0~1b`. When **encoding**, replace `~` → `~0` **first**, then `/` → `~1`. When **decoding**, replace `~1` → `/` **first**, then `~0` → `~`. Ignoring this order corrupts sequences such as `~01`.

### 3.3. URI Fragments Differ From JSON Pointer Strings

```text
Pointer string:    /metadata/shelf~1row/~0label/0/id
Fragment form:     #/metadata/shelf~1row/~0label/0/id
Pointer key a b:   /a b
Fragment form:     #/a%20b
```

URI fragment representation prepends `#` and applies URI percent-encoding. If your error schema defines `instanceLocation` as a **pointer string**, do not prepend `#` or percent-encode spaces as URLs. Only apply URI fragment encoding when generating URLs. Avoid **double escaping**.

### 3.4. Special Cases

| Expression | Meaning |
|---|---|
| `""` | Root instance. |
| `"/"` | Property named `""` (empty string) on root. |
| `"/items/0"` | First element if `items` is an array. |
| `"/items/01"` | Invalid canonical array index; valid object key `"01"`. |
| `"/items/-"` | Append token `-` in JSON Patch; **does not reference an existing readable node** in JSON Pointer. |
| `"/a~1b"` | Property named `a/b`. |
| `"/a~0b"` | Property named `a~b`. |
| `"/a~2b"` | Invalid escape `~2`. |
| `"$['items'][1]['sku']"` | Example of JSONPath, **not JSON Pointer**. |

### 3.5. JSONPath, Dot Notation, and Pointers Are Not Fully Interchangeable

```text
JSON Pointer:       /items/1/quantity
Illustrative JSONPath:  $.items[1].quantity
Dot notation:       items[1].quantity
```

These point to the same node in simple cases. Yet **JSONPath varies across dialects**, wildcards/filters match multiple nodes, and dot notation lacks standardized escaping for dots, brackets, or slashes inside key names. JSON Pointer stores **one exact coordinate inside one specific instance**.

If a rule queries via JSONPath `$.items[*].quantity`, emit **concrete instance locations** for each failure such as `/items/0/quantity` and `/items/5/quantity`. Never store a raw wildcard expression as the location of a single violation.

For user-supplied field names, avoid naive string concatenation into SQL or JSONPath. Use parameter binding or arrays of path segments with verified escaping functions.

### 3.6. Array Indices Are Stable Only Within the Same Snapshot

Suppose version 1 has:

```text
items[0] = item A
items[1] = item B  (error /items/1/quantity)
```

Inserting item X at the front in version 2 yields:

```text
items[0] = item X
items[1] = item A
items[2] = item B  (same defect, now at /items/2/quantity)
```

Thus **array index is a snapshot coordinate, not business identity**. Retain `document_version, snapshot_ref, array_index`, and `item_id/sku` to link issues across revisions. If a list provides no stable ID, locations bind strictly to the **old revision** rather than automatically translating onto nodes in the new revision.

## 4. Recording Paths for Missing Fields, JSON Nulls, and Wrong-Type Containers

### 4.1. Present Field With Invalid Value

```json
{"customer": {"id": ""}}
```

Result:

```text
instanceLocation: /customer/id
locationKind: EXISTING_VALUE
reasonCode: BLANK_CUSTOMER_ID
parentLocation: /customer
```

The `id` node exists. Evidence may log type, length, hash, or masked forms if sensitive; never emit raw customer IDs into public logs.

### 4.2. Missing Field

```json
{"customer": {}}
```

Under this lesson's convention:

```text
instanceLocation: /customer/id
locationKind: EXPECTED_MISSING_PROPERTY
parentLocation: /customer
missingProperty: id
reasonCode: MISSING_CUSTOMER_ID
```

Here `/customer/id` is an **expected path** that **cannot resolve a value in the instance**. Some JSON Schema validators emit `required` failures at the **parent object `/customer`** with the missing key inside `params`. Either convention works provided you **publish and enforce one convention** so UIs never misalign.

### 4.3. JSON Null Differs From Missing Field

```json
{"items": [{"sku": "A", "quantity": null}]}
```

`quantity` **exists**, yet fails positive-integer typing. Log `locationKind=EXISTING_VALUE` with `INVALID_QUANTITY_TYPE` or `NULL_NOT_ALLOWED`. In contrast:

```json
{"items": [{"sku": "A"}]}
```

`quantity` is **absent**, so log `MISSING_QUANTITY` at the **expected pointer** `/items/0/quantity`. Never lump both together when profiling needs to separate completeness from validity.

PostgreSQL distinguishes them:

```sql
SELECT
    ('{"quantity":null}'::jsonb ? 'quantity')
       AS has_field,
    jsonb_typeof('{"quantity":null}'::jsonb -> 'quantity')
       AS explicit_json_null_type,
    ('{}'::jsonb ? 'quantity') AS field_missing;
-- true, 'null', false
```

`jsonb_typeof` returns **`'null'`** for JSON null, whereas `->` on a missing key yields **SQL NULL**. Handle three-valued SQL logic via `IS NULL` / `IS DISTINCT FROM`, never `= NULL`.

### 4.4. Wrong-Type Parent: Do Not Emit Bogus Child Errors

```json
{"customer": null, "items": "oops"}
```

Rules require a customer object and an items array. Emit:

```text
/customer    EXPECTED_CUSTOMER_OBJECT
/items       EXPECTED_ITEMS_ARRAY
```

**Never** emit `/customer/id MISSING` or `/items/0/sku MISSING` when parents are not the right container types. Mark child rules `NOT_EVALUATED_DUE_TO_PARENT` when tracking applicability instead of fabricating accuracy FAILs.

### 4.5. Empty Arrays and Wrong-Type Items

| JSON input | Location | Reason |
|---|---|---|
| `{"items":[]}` | `/items` | `EMPTY_ITEMS` |
| `{"items":null}` | `/items` | `EXPECTED_ITEMS_ARRAY` |
| `{"items":[null]}` | `/items/0` | `EXPECTED_ITEM_OBJECT` |
| `{"items":[{"quantity":0}]}` | `/items/0/quantity` | `NON_POSITIVE_QUANTITY` |
| `{"items":[{"sku":"A"}]}` | `/items/0/quantity` | `MISSING_QUANTITY` |

**Use 0-based indices in pointers** even though SQL `WITH ORDINALITY` yields **1-based ordinals**. Always subtract `1` before formatting SQL ordinals into JSON Pointers.

### 4.6. Evaluation Ordering Should Prevent "Cascade Errors"

```mermaid
flowchart TD
    A["Raw document + provenance"] --> B{"Parse & root type valid?"}
    B -->|"No"| C["Root error; skip children"]
    B -->|"Yes"| D{"Required containers properly typed?"}
    D -->|"No"| E["Report at parent path"]
    D -->|"Yes"| F["Traverse keys & 0-based items"]
    F --> G["Field-level outcomes + concrete paths"]
    G --> H["Cross-field / reference rules per dependencies"]
    C --> I["Persist error ledger + disposition"]
    E --> I
    H --> I
```

When a validator stops at a wrong-type parent, it may log **unassessed child reasons** for rule coverage tracking, yet must never inflate FAIL counts for children that could not be reached.

## 5. Golden Dataset: Four Orders, Nine Pinpointed Defects

This lab uses four JSON documents with independent `documentId`s inside batch `B-2026-12-09`, tenant `training`, source `ORDER_API`, schema/rule version `order-v1`. For illustration, inputs are assumed parsed successfully with **no duplicate raw object keys** and intact array order.

### 5.1. Simple Rule Contract

| Rule | Condition | Error location |
|---|---|---|
| `DQ-CUSTOMER-OBJECT` | `customer` must exist and be an object. | `/customer`. |
| `DQ-CUSTOMER-ID` | Given customer object: `id` must exist as a nonblank string after whitespace check. | `/customer/id`. |
| `DQ-ITEMS-ARRAY` | `items` must be a non-empty array. | `/items`. |
| `DQ-ITEM-OBJECT` | Each `items` element must be an object. | `/items/i`. |
| `DQ-ITEM-SKU` | Each item object must have nonblank string `sku`. | `/items/i/sku`. |
| `DQ-ITEM-QUANTITY` | `quantity` must be a **positive integer JSON number**. | `/items/i/quantity`. |
| `DQ-ITEM-PRICE` | `unitPrice` must be a **non-negative integer/numeric JSON number**. | `/items/i/unitPrice`. |
| `DQ-SHIPPING` | `shipping.address` must be an object containing `zip` with **5 ASCII digits**. | Wrong parent container or `/shipping/address/zip`. |

**Business note:** price `0` is allowed in *these illustrative rules*; production contracts may require positive amounts/prices, specific scales, currencies, and thresholds. Postal codes are validated as strings rather than integers so leading zeros survive. Matching regex format does not verify deliverability or street existence—that belongs to separate reference/accuracy rules.

### 5.2. Four Payloads

**order-001 — valid under the stated rules**

```json
{
  "orderId": "O-001",
  "customer": {"id": "C-1"},
  "items": [
    {"sku": "A", "quantity": 2, "unitPrice": 100},
    {"sku": "B", "quantity": 1, "unitPrice": 50}
  ],
  "shipping": {"address": {"zip": "70000"}},
  "metadata": {"shelf/row": {"~label": "premium"}}
}
```

`metadata` illustrates field names carrying slashes and tildes. The pointer to `premium` is `/metadata/shelf~1row/~0label`. The current rule catalog **does not** evaluate `metadata`, so that attribute is neither scored PASS nor FAIL.

**order-002 — six field/element defects**

```json
{
  "orderId": "O-002",
  "customer": {},
  "items": [
    {"sku": "", "quantity": 0, "unitPrice": 30},
    {"sku": "B", "quantity": -2, "unitPrice": -5}
  ],
  "shipping": {"address": {"zip": "70A00"}}
}
```

**order-003 — three defects, two on parent containers**

```json
{
  "orderId": "O-003",
  "customer": null,
  "items": "not-an-array",
  "shipping": {"address": {}}
}
```

**order-004 — valid under the stated rules**

```json
{
  "orderId": "O-004",
  "customer": {"id": "C-4"},
  "items": [
    {"sku": "C", "quantity": 1, "unitPrice": 80},
    {"sku": "D", "quantity": 3, "unitPrice": 0}
  ],
  "shipping": {"address": {"zip": "10000"}}
}
```

### 5.3. Nine Expected Errors

| # | Document | Instance location | Reason code | Layer |
|---:|---|---|---|---|
| 1 | order-002 | `/customer/id` | `MISSING_CUSTOMER_ID` | Missing property, parent `/customer`. |
| 2 | order-002 | `/items/0/sku` | `BLANK_SKU` | Field on first item. |
| 3 | order-002 | `/items/0/quantity` | `NON_POSITIVE_QUANTITY` | Field on first item. |
| 4 | order-002 | `/items/1/quantity` | `NON_POSITIVE_QUANTITY` | Field on second item. |
| 5 | order-002 | `/items/1/unitPrice` | `NEGATIVE_UNIT_PRICE` | Field on second item. |
| 6 | order-002 | `/shipping/address/zip` | `INVALID_ZIP_PATTERN` | Nested object field. |
| 7 | order-003 | `/customer` | `EXPECTED_CUSTOMER_OBJECT` | Wrong-type parent container. |
| 8 | order-003 | `/items` | `EXPECTED_ITEMS_ARRAY` | Wrong-type parent container. |
| 9 | order-003 | `/shipping/address/zip` | `MISSING_ZIP` | Missing property, parent `/shipping/address`. |

**Do not add** `/customer/id` for order-003: `customer` is null. **Do not add** `/items/0/...` errors for order-003: `items` is a string, not an array. That avoids cascading errors across rule prerequisites.

### 5.4. Per-Document Outcomes

| Document | Error count | Document disposition | Interpretation |
|---|---:|---|---|
| order-001 | **0** | PASS evaluated rules | Optional metadata unscored. |
| order-002 | **6** | QUARANTINE / FAIL | Contains missing, blank, non-positive, negative, and pattern errors. |
| order-003 | **3** | QUARANTINE / FAIL | Wrong-type parents; no child error cascades. |
| order-004 | **0** | PASS evaluated rules | Zero unit price valid per demo rule. |
| **Total** | **9** | **2 PASS, 2 FAIL documents** | **4 documents** and **9 issue occurrences** inhabit different grains. |

Metrics:

\[
\mathrm{DocumentFailureRate}
=\frac{2}{4}=50\%.
\]

\[
\mathrm{IssueOccurrencesPerDocument}
=\frac{9}{4}=2.25.
\]

**Never** call `9/4` a "225% record failure rate": it measures **issue density** per document and can exceed 1. **Never** add 2 FAIL documents and 9 issue occurrences into "11 errors." Measuring field-rule evaluation coverage requires **eligible rule evaluations** and **`NOT_EVALUATED` parent blocks**, not merely a FAIL ledger.

### 5.5. Similar-Looking Paths With Different Natures

`order-002 /customer/id` and `order-003 /shipping/address/zip` point to **missing attributes**. In the live JSON tree, both pointers **fail to resolve**; UIs rely on `parentLocation` and `missingProperty` to highlight where the attribute is missing.

Conversely, `order-003 /customer` and `order-003 /items` reference **existing nodes** of the wrong type. UIs can directly highlight `null` or `"not-an-array"` (when visibility permissions permit).

### 5.6. Different Quality Dimensions at the Same Path

`/items/1/unitPrice` can trigger:

- **Validity FAIL:** negative number, wrong type, or out-of-domain scale.
- **Accuracy FAIL:** differs from authoritative catalog price at effective `as_of`.
- **Consistency FAIL:** price × quantity fails to reconcile with invoice line total.
- **Timeliness FAIL:** stale reference price or data arrived past SLA.

Even sharing `instanceLocation`, they require **distinct rule IDs, dimensions, reason codes, reference snapshots, and evidence**. A location alone captures none of the rule logic and must not collapse disparate errors into one.

## 6. Error Record Schema and Durable Identity

### 6.1. Recommended Error Record Shape

```json
{
  "runId": "dq-run-example-001",
  "sourceSystem": "ORDER_API",
  "tenantId": "training",
  "sourceDocumentId": "order-002",
  "documentVersion": "v1",
  "instanceSnapshotRef": "snapshots://B-2026-12-09/order-002/v1",
  "coordinateSpace": "CANONICAL_JSON_POINTER_RFC6901",
  "instanceLocation": "/items/1/quantity",
  "locationKind": "EXISTING_VALUE",
  "parentLocation": "/items/1",
  "fieldName": "quantity",
  "arrayIndex": 1,
  "ruleId": "DQ-ITEM-QUANTITY",
  "ruleVersion": "v1",
  "dimension": "VALIDITY",
  "outcome": "FAIL",
  "reasonCode": "NON_POSITIVE_QUANTITY",
  "observedJsonType": "number",
  "severity": "HIGH",
  "detectedAt": "2026-12-09T11:00:00Z",
  "evidenceRef": "dq-evidence://restricted/case-42",
  "reviewStatus": "OPEN"
}
```

Values above are **illustrative training fixtures**, not live records or accessible evidence links. `detectedAt` is simulated metadata; production validators must record authoritative system/transaction timestamps.

### 6.2. Required vs. Optional Attributes

| Group | Attributes | Purpose |
|---|---|---|
| Source identity | `sourceSystem,tenantId,sourceDocumentId,documentVersion` | Disambiguate documents, tenants, and versions. |
| Evaluation | `runId,ruleId,ruleVersion,dimension,outcome,reasonCode` | Reproduce rules and classify failures. |
| Location | `coordinateSpace,instanceLocation,locationKind,instanceSnapshotRef` | Pinpoint the evaluated tree at check time. |
| Parent/token | `parentLocation,fieldName,arrayIndex` | Aid missing-field handling and UI highlights. |
| Schema/reference | `schemaVersion,keywordLocation,referenceSnapshotId` | Explain expected domains and reference truth. |
| Provenance | `rawObjectRef,topic,partition,offset,recordByteSpan` | Trace raw bytes and transport origins. |
| Operations | `severity,detectedAt,status,owner,firstSeenAt,lastSeenAt` | Drive quarantine, SLAs, triage, and monitoring. |
| Protection | `accessClass,evidenceRef,redactionPolicy` | Keep raw PII out of logs and dashboards. |

Not every error carries `arrayIndex` or `fieldName`: root faults, array-level type checks, and cross-field invariants may not bind to one slot. **Never fake `arrayIndex=0`** when a violation is outside arrays.

### 6.3. Multiple Related Locations per Issue

Rule `lineTotal = quantity × unitPrice` spans:

```text
/items/1/quantity
/items/1/unitPrice
/items/1/lineTotal
```

Do not pick one arbitrarily and discard the others. Capture:

```json
{
  "primaryLocation": "/items/1/lineTotal",
  "relatedLocations": [
    "/items/1/quantity",
    "/items/1/unitPrice"
  ],
  "reasonCode": "LINE_TOTAL_MISMATCH"
}
```

`primaryLocation` focuses operators on the mismatched output while `relatedLocations` captures dependencies. For cross-record mismatches (e.g., order item ↔ product catalog), **references inside another document** must carry separate document/ref metadata rather than faking an intra-order pointer into the catalog.

### 6.4. Idempotency Keys for Issues and Occurrence History

A clean design defines:

```text
current_issue_key:
  source, tenant, document_id, document_version,
  coordinate_space, instance_location,
  rule_id, rule_version, reason_code

occurrence_key:
  current_issue_key + evaluation_run_id + evaluation_attempt_id
```

**Excluding `detectedAt` and receipt ID from the logical issue key** prevents broker redeliveries from inflating logical error counts. Conversely, errors at the same path under a new document version or rule version remain distinct findings. If multiple independent violations of the same rule can occur at the exact same path, include a documented **violation instance discriminator** rather than colliding keys.

Stability note: index-based paths break across array reordering; link workflow tickets across revisions using **item/business keys and lineage** without overwriting historical instance snapshot coordinates.

### 6.5. Outcome, Disposition, and Severity Must Stay Independent

- **Rule outcome:** `PASS, FAIL, NOT_EVALUATED, NOT_APPLICABLE`.
- **Document disposition:** `ACCEPTED, QUARANTINED, RETRY_SCHEDULED, REVIEW_PENDING` per policy.
- **Severity:** `CRITICAL/HIGH/MEDIUM/LOW` based on risk and downstream impact.
- **Workflow status:** `OPEN, ASSIGNED, CORRECTED, REEVALUATED, WAIVED`.

A document with 6 error occurrences still counts as **one document** in document failure rates. A waived issue (`WAIVED`) preserves its historical `FAIL` outcome and evidence rather than silently flipping to `PASS`. If a reference service is down, dependent rules emit `NOT_EVALUATED`, not false `FAIL`s.

### 6.6. Sensitive Data in Paths and Error Ledgers

Never embed raw PII inside user-supplied pointer tokens, alert messages, or URLs:

```text
Avoid:  /customers/real-email@example.com/paymentAccount
Better: tokenized documentId + instanceLocation /customer/paymentAccount
```

If an object uses dynamic map keys containing emails or account numbers, **the pointer itself contains PII**. Store raw locations inside access-restricted evidence stores while surfacing masked/hashed displays, reason codes, and opaque refs on dashboards. Masking must allow authorized traceability without altering raw coordinates used to patch source errors.

## 7. PostgreSQL: Extracting Field and Element Error Locations

PostgreSQL supplies `jsonb`, `jsonb_typeof`, `?` for key existence, `->`/`#>` for traversal, and `jsonb_array_elements(...) WITH ORDINALITY` for array expansion. The challenge is not reading values—it is ensuring we:

1. **Retain PASS documents** and documents missing `items`.
2. **Guard casts** so strings/nulls never crash SQL batch queries.
3. **Subtract 1 from 1-based `ordinality`** to generate 0-based JSON Pointers.
4. **Skip child errors** when parent containers hold the wrong type.
5. **Separate JSON null from missing keys**.
6. **Recognize JSONB neither preserves duplicate keys nor raw byte offsets**.

### 7.1. Standalone Self-Contained Query Across Four Documents

Tested for PostgreSQL 12+ using core JSONB functions. All rows are inline exercise fixtures runnable directly with zero setup tables. Rules evaluate deterministically without mutating inputs.

```sql
WITH
docs(doc_id,payload) AS (
    VALUES
    ('order-001'::text,
      '{
        "orderId":"O-001","customer":{"id":"C-1"},
        "items":[
          {"sku":"A","quantity":2,"unitPrice":100},
          {"sku":"B","quantity":1,"unitPrice":50}
        ],
        "shipping":{"address":{"zip":"70000"}},
        "metadata":{"shelf/row":{"~label":"premium"}}
      }'::jsonb),
    ('order-002',
      '{
        "orderId":"O-002","customer":{},
        "items":[
          {"sku":"","quantity":0,"unitPrice":30},
          {"sku":"B","quantity":-2,"unitPrice":-5}
        ],
        "shipping":{"address":{"zip":"70A00"}}
      }'::jsonb),
    ('order-003',
      '{
        "orderId":"O-003","customer":null,
        "items":"not-an-array",
        "shipping":{"address":{}}
      }'::jsonb),
    ('order-004',
      '{
        "orderId":"O-004","customer":{"id":"C-4"},
        "items":[
          {"sku":"C","quantity":1,"unitPrice":80},
          {"sku":"D","quantity":3,"unitPrice":0}
        ],
        "shipping":{"address":{"zip":"10000"}}
      }'::jsonb)
),
root_checks AS (
    SELECT
        doc_id, ''::text AS instance_location,
        CASE WHEN jsonb_typeof(payload) <> 'object'
             THEN 'EXPECTED_ROOT_OBJECT'
             ELSE NULL::text END AS reason_code
    FROM docs
),
objects AS (
    SELECT doc_id,payload
    FROM docs
    WHERE jsonb_typeof(payload)='object'
),
customer_container AS (
    SELECT
        doc_id, '/customer'::text AS instance_location,
        CASE
            WHEN NOT (payload ? 'customer')
                THEN 'MISSING_CUSTOMER'
            WHEN jsonb_typeof(payload->'customer')
                     IS DISTINCT FROM 'object'
                THEN 'EXPECTED_CUSTOMER_OBJECT'
            ELSE NULL::text
        END AS reason_code
    FROM objects
),
customer_id AS (
    SELECT
        doc_id, '/customer/id'::text AS instance_location,
        CASE
            WHEN NOT ((payload->'customer') ? 'id')
                THEN 'MISSING_CUSTOMER_ID'
            WHEN jsonb_typeof(payload #> '{customer,id}')
                     IS DISTINCT FROM 'string'
                THEN 'INVALID_CUSTOMER_ID_TYPE'
            WHEN btrim(payload #>> '{customer,id}') = ''
                THEN 'BLANK_CUSTOMER_ID'
            ELSE NULL::text
        END AS reason_code
    FROM objects
    WHERE jsonb_typeof(payload->'customer')='object'
),
items_container AS (
    SELECT
        doc_id, '/items'::text AS instance_location,
        CASE
            WHEN NOT (payload ? 'items') THEN 'MISSING_ITEMS'
            WHEN jsonb_typeof(payload->'items')
                     IS DISTINCT FROM 'array'
                THEN 'EXPECTED_ITEMS_ARRAY'
            WHEN (
                CASE WHEN jsonb_typeof(payload->'items')='array'
                     THEN jsonb_array_length(payload->'items')
                     ELSE NULL END
                )=0 THEN 'EMPTY_ITEMS'
            ELSE NULL::text
        END AS reason_code
    FROM objects
),
item_nodes AS (
    SELECT
        d.doc_id,
        el.item,
        (el.ordinality-1)::bigint AS zero_based_index,
        '/items/' || (el.ordinality-1)::text AS item_location
    FROM objects AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE WHEN jsonb_typeof(d.payload->'items')='array'
             THEN d.payload->'items'
             ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS el(item,ordinality)
),
item_object AS (
    SELECT
        doc_id,item_location AS instance_location,
        CASE WHEN jsonb_typeof(item)<>'object'
             THEN 'EXPECTED_ITEM_OBJECT'
             ELSE NULL::text END AS reason_code
    FROM item_nodes
),
item_fields AS (
    SELECT *
    FROM item_nodes
    WHERE jsonb_typeof(item)='object'
),
sku_checks AS (
    SELECT
        doc_id,item_location || '/sku' AS instance_location,
        CASE
            WHEN NOT (item ? 'sku') THEN 'MISSING_SKU'
            WHEN jsonb_typeof(item->'sku')
                     IS DISTINCT FROM 'string'
                THEN 'INVALID_SKU_TYPE'
            WHEN btrim(item->>'sku') = '' THEN 'BLANK_SKU'
            ELSE NULL::text
        END AS reason_code
    FROM item_fields
),
quantity_checks AS (
    SELECT
        doc_id,
        item_location || '/quantity' AS instance_location,
        CASE
            WHEN NOT (item ? 'quantity')
                THEN 'MISSING_QUANTITY'
            WHEN jsonb_typeof(item->'quantity')
                     IS DISTINCT FROM 'number'
                THEN 'INVALID_QUANTITY_TYPE'
            WHEN (item->>'quantity')::numeric <= 0
                THEN 'NON_POSITIVE_QUANTITY'
            WHEN (item->>'quantity')::numeric
                    <> trunc((item->>'quantity')::numeric)
                THEN 'NON_INTEGER_QUANTITY'
            ELSE NULL::text
        END AS reason_code
    FROM item_fields
),
price_checks AS (
    SELECT
        doc_id,
        item_location || '/unitPrice' AS instance_location,
        CASE
            WHEN NOT (item ? 'unitPrice')
                THEN 'MISSING_UNIT_PRICE'
            WHEN jsonb_typeof(item->'unitPrice')
                     IS DISTINCT FROM 'number'
                THEN 'INVALID_UNIT_PRICE_TYPE'
            WHEN (item->>'unitPrice')::numeric < 0
                THEN 'NEGATIVE_UNIT_PRICE'
            ELSE NULL::text
        END AS reason_code
    FROM item_fields
),
shipping_checks AS (
    SELECT
        doc_id,
        CASE
            WHEN NOT (payload ? 'shipping')
              OR jsonb_typeof(payload->'shipping')
                    IS DISTINCT FROM 'object'
                THEN '/shipping'
            WHEN NOT ((payload->'shipping') ? 'address')
              OR jsonb_typeof(
                    payload #> '{shipping,address}'
                 ) IS DISTINCT FROM 'object'
                THEN '/shipping/address'
            ELSE '/shipping/address/zip'
        END::text AS instance_location,
        CASE
            WHEN NOT (payload ? 'shipping')
                THEN 'MISSING_SHIPPING'
            WHEN jsonb_typeof(payload->'shipping')
                     IS DISTINCT FROM 'object'
                THEN 'EXPECTED_SHIPPING_OBJECT'
            WHEN NOT ((payload->'shipping') ? 'address')
                THEN 'MISSING_ADDRESS'
            WHEN jsonb_typeof(
                    payload #> '{shipping,address}'
                 ) IS DISTINCT FROM 'object'
                THEN 'EXPECTED_ADDRESS_OBJECT'
            WHEN NOT (
                (payload #> '{shipping,address}') ? 'zip'
            ) THEN 'MISSING_ZIP'
            WHEN jsonb_typeof(
                    payload #> '{shipping,address,zip}'
                 ) IS DISTINCT FROM 'string'
                THEN 'INVALID_ZIP_TYPE'
            WHEN (payload #>> '{shipping,address,zip}')
                    !~ '^[0-9]{5}$'
                THEN 'INVALID_ZIP_PATTERN'
            ELSE NULL::text
        END AS reason_code
    FROM objects
),
all_checks AS (
    SELECT * FROM root_checks
    UNION ALL SELECT * FROM customer_container
    UNION ALL SELECT * FROM customer_id
    UNION ALL SELECT * FROM items_container
    UNION ALL SELECT doc_id,instance_location,reason_code
              FROM item_object
    UNION ALL SELECT doc_id,instance_location,reason_code
              FROM sku_checks
    UNION ALL SELECT doc_id,instance_location,reason_code
              FROM quantity_checks
    UNION ALL SELECT doc_id,instance_location,reason_code
              FROM price_checks
    UNION ALL SELECT * FROM shipping_checks
),
issues AS (
    SELECT doc_id,instance_location,reason_code
    FROM all_checks
    WHERE reason_code IS NOT NULL
)
SELECT
    d.doc_id,
    CASE WHEN i.reason_code IS NULL
         THEN 'PASS' ELSE 'FAIL' END AS finding_outcome,
    i.instance_location,
    i.reason_code,
    CASE
        WHEN i.reason_code LIKE 'MISSING_%'
            THEN 'EXPECTED_MISSING_PROPERTY'
        WHEN i.reason_code IS NULL THEN NULL
        ELSE 'EXISTING_VALUE'
    END AS location_kind,
    CASE WHEN i.instance_location IS NOT NULL
         THEN regexp_replace(
            i.instance_location,'/[^/]*$',''
         )
         ELSE NULL END AS parent_location,
    COUNT(i.reason_code) OVER (
        PARTITION BY d.doc_id
    ) AS issue_count_in_document
FROM docs AS d
LEFT JOIN issues AS i
  ON i.doc_id=d.doc_id
ORDER BY d.doc_id,i.instance_location,i.reason_code;
```

### 7.2. Expected Output

The query returns **11 result rows**: 2 `PASS` summary rows for clean documents and **9 `FAIL` rows** for the remaining documents. PASS documents carry `instance_location=NULL` in this **query result row** because no error occurred; this is **not** root JSON Pointer `""` nor a stored issue record.

| Document | Finding outcome | Instance location | Reason |
|---|---|---|---|
| order-001 | PASS | *NULL* | *NULL* |
| order-002 | FAIL | `/customer/id` | `MISSING_CUSTOMER_ID` |
| order-002 | FAIL | `/items/0/quantity` | `NON_POSITIVE_QUANTITY` |
| order-002 | FAIL | `/items/0/sku` | `BLANK_SKU` |
| order-002 | FAIL | `/items/1/quantity` | `NON_POSITIVE_QUANTITY` |
| order-002 | FAIL | `/items/1/unitPrice` | `NEGATIVE_UNIT_PRICE` |
| order-002 | FAIL | `/shipping/address/zip` | `INVALID_ZIP_PATTERN` |
| order-003 | FAIL | `/customer` | `EXPECTED_CUSTOMER_OBJECT` |
| order-003 | FAIL | `/items` | `EXPECTED_ITEMS_ARRAY` |
| order-003 | FAIL | `/shipping/address/zip` | `MISSING_ZIP` |
| order-004 | PASS | *NULL* | *NULL* |

Across `order-002` rows, `issue_count_in_document=6`; across `order-003` rows, **3**; on `order-001`/`004`, **0**. **Never `SUM(issue_count_in_document)` across all 11 rows**, as repeated window counts inflate totals. Count total issues via the **9 FAIL rows**, and count failed documents via **distinct `doc_id`s with FAIL** (2 of 4 docs).

### 7.3. Why Guard With `CASE` and Parent Type Checks Before Casting?

If `quantity` is string `"oops"`, unconditionally executing `(item->>'quantity')::numeric` throws a SQL error and **crashes the entire validation batch**. `CASE` casts only after `jsonb_typeof(...)='number'`, returning `INVALID_QUANTITY_TYPE` cleanly for wrong types.

Likewise, `jsonb_array_elements` must run only on JSON arrays:

```sql
jsonb_array_elements(
  CASE
    WHEN jsonb_typeof(payload->'items')='array'
      THEN payload->'items'
    ELSE '[]'::jsonb
  END
)
```

This is **not data "cleansing"**: wrong-type `items` was already logged at **`/items`**; substituting `[]` here is merely a **traversal-safe guard** to avoid walking children of malformed containers.

### 7.4. Accessing Keys With Slashes Safely Without String Splitting

`metadata` in `order-001` contains `shelf/row` and `~label`. In SQL, address nodes using **path segment arrays**:

```sql
SELECT
    '/metadata/' ||
    replace(
      replace('shelf/row','~','~0'),
      '/','~1'
    ) || '/' ||
    replace(
      replace('~label','~','~0'),
      '/','~1'
    ) AS instance_location,
    '{
      "metadata":{"shelf/row":{"~label":"premium"}}
    }'::jsonb #> ARRAY[
      'metadata','shelf/row','~label'
    ] AS value_at_location;
-- /metadata/shelf~1row/~0label
-- "premium" (JSONB string value)
```

`#> ARRAY[...]` never misinterprets slashes inside `shelf/row` as path separators. When emitting canonical pointers, escape **each token** using `~0`/`~1`.

### 7.5. `WITH ORDINALITY` Differs From JSON Pointer Indexing

```sql
SELECT
    el.ordinality AS sql_ordinality,
    el.ordinality-1 AS json_array_index,
    '/items/' || (el.ordinality-1)::text AS pointer
FROM jsonb_array_elements(
    '[{"sku":"A"},{"sku":"B"}]'::jsonb
) WITH ORDINALITY AS el(item,ordinality);
-- 1  0  /items/0
-- 2  1  /items/1
```

Forgetting `- 1` reports `/items/1` for the first item and `/items/2` for the second—causing unresolvable pointers or pointing operators at the wrong record (**off-by-one bug**).

### 7.6. Testing Nulls, Non-Integers, and Invalid Array Items

The inputs below are outside the main golden dataset yet belong in test suites:

```json
{
  "customer": {"id": null},
  "items": [
    {"sku": "A", "quantity": 1.5, "unitPrice": 0},
    null
  ],
  "shipping": {"address": {"zip": "01234"}}
}
```

Outcomes:

- `/customer/id` → `INVALID_CUSTOMER_ID_TYPE` (node present, JSON null).
- `/items/0/quantity` → `NON_INTEGER_QUANTITY`.
- `/items/1` → `EXPECTED_ITEM_OBJECT`; **no** bogus child findings emitted under item 1.
- `/shipping/address/zip` holds five ASCII digits, **PASSING the format rule**, though physical address verification is a separate rule.
- `unitPrice=0` PASSES under the demo contract—never silently convert it to FAIL.

### 7.7. Boundaries of `jsonb`

Queries over `jsonb` cannot catch every **raw JSON text** defect:

- Syntax errors happen **before** `::jsonb` casting; running an unguarded batch cast fails the statement on a single bad payload. Use raw staging with per-record safe parsing/quarantine.
- **Duplicate keys** in an object are normalized by `jsonb`, typically retaining only the last value and erasing prior occurrences needed to log `DUPLICATE_OBJECT_KEY`. Detect duplicates in a strict raw parser **before** converting to JSONB.
- `jsonb` preserves neither key order nor raw byte spans. Record line/column/byte offsets from the raw parser on **raw bytes** rather than reconstructing from serialized JSONB.
- SQL queries validate **locations on canonical parsed JSON** without guaranteeing source event/business key uniqueness; enforce source/tenant/version + ingestion lineage separately.
- Regex `^[0-9]{5}$` illustrates formatting only; production requires country/territory/reference rules and proper Unicode/locale policies per contract.

## 8. Java 17: Object/Array Tree Validator and JSON Pointer Builder

JDK 17 lacks a general-purpose standard JSON parser supporting arbitrary strict configurations. To keep the example **self-contained in pure JDK**, the code models a **parsed JSON tree** using `Map<String,Object>`, `List<?>`, `String`, `BigDecimal`, and Java `null`. In production, replace tree construction with a JSON parser enforcing **depth/size caps, duplicate-key detection, and raw source byte spans** without dropping source provenance.

Algorithm:

1. Check root first.
2. Validate container types; halt child traversal if parent has wrong type.
3. Each time you descend into an object/array, **extend the pointer by appending an escaped token**, never concatenating unescaped field names containing slashes.
4. Emit each `Issue` with document ID, instance location, parent location, location kind, rule ID, and reason code.
5. Never auto-repair bad inputs or pretend a missing property resolves to a value.

### 8.1. Complete Program `NestedLocationValidator.java`

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class NestedLocationValidator {
    public record Document(String documentId, Object tree) {}

    public record Issue(
        String documentId,
        String instanceLocation,
        String parentLocation,
        String locationKind,
        String ruleId,
        String reasonCode
    ) {}

    public record Resolution(boolean exists, Object value) {}

    private NestedLocationValidator() {}

    // RFC 6901: escape each reference token, NEVER the entire path.
    public static String escapeToken(String token) {
        Objects.requireNonNull(token);
        return token.replace("~", "~0").replace("/", "~1");
    }

    public static String append(String parent, String token) {
        Objects.requireNonNull(parent);
        return parent + "/" + escapeToken(token);
    }

    public static String appendIndex(String parent, int index) {
        if (index < 0) {
            throw new IllegalArgumentException("NEGATIVE_ARRAY_INDEX");
        }
        return append(parent, Integer.toString(index));
    }

    private static String parentOf(String pointer) {
        if (pointer.isEmpty()) return null; // root has no parent
        int slash = pointer.lastIndexOf('/');
        return pointer.substring(0, slash); // /customer -> ""
    }

    private static void issue(
        List<Issue> out,
        String docId,
        String pointer,
        String ruleId,
        String reasonCode
    ) {
        String kind = reasonCode.startsWith("MISSING_")
            ? "EXPECTED_MISSING_PROPERTY"
            : "EXISTING_VALUE";
        out.add(new Issue(
            docId, pointer, parentOf(pointer), kind,
            ruleId, reasonCode));
    }

    private static BigDecimal asNumber(Object v) {
        // Parsers should supply BigDecimal/BigInteger for money;
        // demo accepts Number and rejects NaN/Infinity.
        if (!(v instanceof Number n)) return null;
        if (n instanceof Double d && !Double.isFinite(d)) return null;
        if (n instanceof Float f && !Float.isFinite(f)) return null;
        try {
            return new BigDecimal(n.toString());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private static boolean positiveInteger(BigDecimal n) {
        return n.signum() > 0
            && n.stripTrailingZeros().scale() <= 0;
    }

    public static List<Issue> validate(Document document) {
        Objects.requireNonNull(document);
        String id = Objects.requireNonNull(
            document.documentId());
        List<Issue> out = new ArrayList<>();

        if (!(document.tree() instanceof Map<?, ?> root)) {
            issue(out,id,"","DQ-ROOT","EXPECTED_ROOT_OBJECT");
            return List.copyOf(out);
        }

        // CUSTOMER: verify parent first; inspect id only on objects.
        String customerPath = append("", "customer");
        if (!root.containsKey("customer")) {
            issue(out,id,customerPath,
                "DQ-CUSTOMER-OBJECT","MISSING_CUSTOMER");
        } else if (!(root.get("customer") instanceof Map<?, ?> c)) {
            issue(out,id,customerPath,
                "DQ-CUSTOMER-OBJECT","EXPECTED_CUSTOMER_OBJECT");
        } else {
            String idPath = append(customerPath,"id");
            if (!c.containsKey("id")) {
                issue(out,id,idPath,
                    "DQ-CUSTOMER-ID","MISSING_CUSTOMER_ID");
            } else if (!(c.get("id") instanceof String value)) {
                issue(out,id,idPath,
                    "DQ-CUSTOMER-ID","INVALID_CUSTOMER_ID_TYPE");
            } else if (value.isBlank()) {
                issue(out,id,idPath,
                    "DQ-CUSTOMER-ID","BLANK_CUSTOMER_ID");
            }
        }

        // ITEMS: never emit child defects when items is not an array.
        String itemsPath = append("","items");
        if (!root.containsKey("items")) {
            issue(out,id,itemsPath,
                "DQ-ITEMS-ARRAY","MISSING_ITEMS");
        } else if (!(root.get("items") instanceof List<?> items)) {
            issue(out,id,itemsPath,
                "DQ-ITEMS-ARRAY","EXPECTED_ITEMS_ARRAY");
        } else if (items.isEmpty()) {
            issue(out,id,itemsPath,
                "DQ-ITEMS-ARRAY","EMPTY_ITEMS");
        } else {
            for (int i=0; i<items.size(); i++) {
                String itemPath = appendIndex(itemsPath,i);
                if (!(items.get(i) instanceof Map<?, ?> item)) {
                    issue(out,id,itemPath,
                        "DQ-ITEM-OBJECT","EXPECTED_ITEM_OBJECT");
                    continue;
                }

                String skuPath = append(itemPath,"sku");
                if (!item.containsKey("sku")) {
                    issue(out,id,skuPath,
                        "DQ-ITEM-SKU","MISSING_SKU");
                } else if (!(item.get("sku") instanceof String sku)) {
                    issue(out,id,skuPath,
                        "DQ-ITEM-SKU","INVALID_SKU_TYPE");
                } else if (sku.isBlank()) {
                    issue(out,id,skuPath,
                        "DQ-ITEM-SKU","BLANK_SKU");
                }

                String qtyPath = append(itemPath,"quantity");
                if (!item.containsKey("quantity")) {
                    issue(out,id,qtyPath,
                        "DQ-ITEM-QUANTITY","MISSING_QUANTITY");
                } else {
                    BigDecimal qty = asNumber(item.get("quantity"));
                    if (qty == null) {
                        issue(out,id,qtyPath,
                            "DQ-ITEM-QUANTITY","INVALID_QUANTITY_TYPE");
                    } else if (qty.signum() <= 0) {
                        issue(out,id,qtyPath,
                            "DQ-ITEM-QUANTITY","NON_POSITIVE_QUANTITY");
                    } else if (!positiveInteger(qty)) {
                        issue(out,id,qtyPath,
                            "DQ-ITEM-QUANTITY","NON_INTEGER_QUANTITY");
                    }
                }

                String pricePath = append(itemPath,"unitPrice");
                if (!item.containsKey("unitPrice")) {
                    issue(out,id,pricePath,
                        "DQ-ITEM-PRICE","MISSING_UNIT_PRICE");
                } else {
                    BigDecimal price = asNumber(item.get("unitPrice"));
                    if (price == null) {
                        issue(out,id,pricePath,
                            "DQ-ITEM-PRICE","INVALID_UNIT_PRICE_TYPE");
                    } else if (price.signum() < 0) {
                        issue(out,id,pricePath,
                            "DQ-ITEM-PRICE","NEGATIVE_UNIT_PRICE");
                    }
                }
            }
        }

        // SHIPPING: validate each container level.
        String shippingPath = append("","shipping");
        if (!root.containsKey("shipping")) {
            issue(out,id,shippingPath,
                "DQ-SHIPPING","MISSING_SHIPPING");
        } else if (!(root.get("shipping") instanceof Map<?, ?> shipping)) {
            issue(out,id,shippingPath,
                "DQ-SHIPPING","EXPECTED_SHIPPING_OBJECT");
        } else {
            String addressPath = append(shippingPath,"address");
            if (!shipping.containsKey("address")) {
                issue(out,id,addressPath,
                    "DQ-SHIPPING","MISSING_ADDRESS");
            } else if (!(shipping.get("address") instanceof Map<?, ?> a)) {
                issue(out,id,addressPath,
                    "DQ-SHIPPING","EXPECTED_ADDRESS_OBJECT");
            } else {
                String zipPath = append(addressPath,"zip");
                if (!a.containsKey("zip")) {
                    issue(out,id,zipPath,
                        "DQ-SHIPPING","MISSING_ZIP");
                } else if (!(a.get("zip") instanceof String zip)) {
                    issue(out,id,zipPath,
                        "DQ-SHIPPING","INVALID_ZIP_TYPE");
                } else if (!zip.matches("[0-9]{5}")) {
                    issue(out,id,zipPath,
                        "DQ-SHIPPING","INVALID_ZIP_PATTERN");
                }
            }
        }

        out.sort(
            Comparator.comparing(Issue::instanceLocation)
                .thenComparing(Issue::reasonCode));
        return List.copyOf(out);
    }

    // Resolver separates missing nodes from JSON null.
    public static Resolution resolve(Object tree, String pointer) {
        Objects.requireNonNull(pointer);
        if (pointer.isEmpty()) return new Resolution(true,tree);
        if (!pointer.startsWith("/")) {
            throw new IllegalArgumentException("INVALID_JSON_POINTER");
        }

        Object node = tree;
        String[] encodedTokens = pointer.substring(1).split("/",-1);
        for (String encoded : encodedTokens) {
            // Reject invalid ~ escapes instead of guessing field names.
            for (int j=0;j<encoded.length();j++) {
                if (encoded.charAt(j) == '~') {
                    if (j+1 >= encoded.length()
                      || (encoded.charAt(j+1) != '0'
                       && encoded.charAt(j+1) != '1')) {
                        throw new IllegalArgumentException(
                            "INVALID_POINTER_ESCAPE");
                    }
                    j++;
                }
            }
            String token = encoded.replace("~1","/")
                                  .replace("~0","~");
            if (node instanceof Map<?, ?> object) {
                if (!object.containsKey(token)) {
                    return new Resolution(false,null);
                }
                node = object.get(token);
            } else if (node instanceof List<?> array) {
                if (!token.matches("0|[1-9][0-9]*")) {
                    throw new IllegalArgumentException(
                        "INVALID_ARRAY_INDEX");
                }
                final int index;
                try {
                    index = Integer.parseInt(token);
                } catch (NumberFormatException e) {
                    return new Resolution(false,null);
                }
                if (index >= array.size()) {
                    return new Resolution(false,null);
                }
                node = array.get(index);
            } else {
                return new Resolution(false,null);
            }
        }
        return new Resolution(true,node);
    }

    // Map builder for golden dataset; Map.of rejects null values.
    public static Map<String,Object> obj(Object... keyValues) {
        if (keyValues.length % 2 != 0) {
            throw new IllegalArgumentException("ODD_KEY_VALUE_COUNT");
        }
        Map<String,Object> out = new LinkedHashMap<>();
        for (int i=0;i<keyValues.length;i+=2) {
            String key = (String) keyValues[i];
            if (out.containsKey(key)) {
                throw new IllegalArgumentException("DUPLICATE_OBJECT_KEY");
            }
            out.put(key,keyValues[i+1]);
        }
        return out;
    }
}
```

### 8.2. Golden Dataset and `main` Program

Save the class above as `NestedLocationValidator.java` and the following as `NestedLocationDemo.java`. Both run on pure Java 17.

```java
import java.math.BigDecimal;
import java.util.List;

class NestedLocationDemo {
    static BigDecimal n(String value) {
        return new BigDecimal(value);
    }

    public static void main(String[] args) {
        var d1 = new NestedLocationValidator.Document(
            "order-001",
            NestedLocationValidator.obj(
                "orderId","O-001",
                "customer",NestedLocationValidator.obj("id","C-1"),
                "items",List.of(
                    NestedLocationValidator.obj(
                        "sku","A","quantity",n("2"),
                        "unitPrice",n("100")),
                    NestedLocationValidator.obj(
                        "sku","B","quantity",n("1"),
                        "unitPrice",n("50"))
                ),
                "shipping",NestedLocationValidator.obj(
                    "address",NestedLocationValidator.obj(
                        "zip","70000")),
                "metadata",NestedLocationValidator.obj(
                    "shelf/row",NestedLocationValidator.obj(
                        "~label","premium"))
            )
        );

        var d2 = new NestedLocationValidator.Document(
            "order-002",
            NestedLocationValidator.obj(
                "orderId","O-002",
                "customer",NestedLocationValidator.obj(),
                "items",List.of(
                    NestedLocationValidator.obj(
                        "sku","","quantity",n("0"),
                        "unitPrice",n("30")),
                    NestedLocationValidator.obj(
                        "sku","B","quantity",n("-2"),
                        "unitPrice",n("-5"))
                ),
                "shipping",NestedLocationValidator.obj(
                    "address",NestedLocationValidator.obj(
                        "zip","70A00"))
            )
        );

        var d3 = new NestedLocationValidator.Document(
            "order-003",
            NestedLocationValidator.obj(
                "orderId","O-003",
                "customer",null,
                "items","not-an-array",
                "shipping",NestedLocationValidator.obj(
                    "address",NestedLocationValidator.obj())
            )
        );

        var d4 = new NestedLocationValidator.Document(
            "order-004",
            NestedLocationValidator.obj(
                "orderId","O-004",
                "customer",NestedLocationValidator.obj("id","C-4"),
                "items",List.of(
                    NestedLocationValidator.obj(
                        "sku","C","quantity",n("1"),
                        "unitPrice",n("80")),
                    NestedLocationValidator.obj(
                        "sku","D","quantity",n("3"),
                        "unitPrice",n("0"))
                ),
                "shipping",NestedLocationValidator.obj(
                    "address",NestedLocationValidator.obj(
                        "zip","10000"))
            )
        );

        var documents = List.of(d1,d2,d3,d4);
        int issueCount = 0;
        int documentFailureCount = 0;
        for (var d : documents) {
            var issues = NestedLocationValidator.validate(d);
            System.out.println(d.documentId() + ": " + issues.size()
                               + " issues");
            issues.forEach(System.out::println);
            issueCount += issues.size();
            if (!issues.isEmpty()) documentFailureCount++;
        }
        System.out.println("issues=" + issueCount);
        // 9
        System.out.println("failedDocuments=" + documentFailureCount);
        // 2

        var specialPointer = NestedLocationValidator.append(
            NestedLocationValidator.append(
                NestedLocationValidator.append("","metadata"),
                "shelf/row"),
            "~label");
        System.out.println(specialPointer);
        // /metadata/shelf~1row/~0label
        System.out.println(
            NestedLocationValidator.resolve(
                d1.tree(),specialPointer).value());
        // premium

        System.out.println(
            NestedLocationValidator.resolve(
                d2.tree(),"/customer/id").exists());
        // false (missing property)
        var nullNode = NestedLocationValidator.resolve(
            d3.tree(),"/customer");
        System.out.println(nullNode.exists()
                           + " / " + nullNode.value());
        // true / null (field present as JSON null)
    }
}
```

### 8.3. Invariants Protected by the Java Code

| Invariant | Implementation |
|---|---|
| JSON Pointer escaping | `append` escapes each token via `~0` then `~1`. |
| 0-based arrays | `appendIndex` expects 0-based indices. |
| Parent existence | Traverses fields only when parent is properly typed `Map`/`List`. |
| Missing vs null | `containsKey` and `Resolution.exists` differ; nodes may exist with `null` values. |
| Numeric validation | Uses `BigDecimal` to check sign and integrality without coercing strings to numbers. |
| Root errors | Uses pointer `""` for wrong-type root. |
| Reproducibility | Sorts results by pointer/reason, independent of `Map` iteration order. |
| Result immutability | Returns `List.copyOf`, stopping callers from mutating findings post-check. |

Production also requires tying `documentId` to source/tenant/version, raw snapshots, rule versions, reference cutoffs, and pipeline stage. The demo emits **logical `Issue` objects** over parsed trees and **does not** independently handle raw byte verification, parser-level duplicate object keys, late/temporal arrival windows, ACLs, or DB transactions.

### 8.4. Minor Java vs. SQL Differences Resolved by Policy

Java `String.isBlank()` and PostgreSQL `btrim(text)` differ on which Unicode whitespace characters count as blank. On inputs with NBSP or zero-width spaces, two engines can disagree on whether an `sku` is empty. When **exact cross-engine parity** matters:

1. Specify whitespace, Unicode normalization, and casing rules per **field and schema version**.
2. Use equivalent libraries/logic with Unicode tests and documented semantics.
3. Persist `normalization_policy_version`, raw value refs, and canonical snapshots.
4. Never strip diacritics, meaningful characters, or non-ASCII codepoints indiscriminately as "cleanup."
5. Test SQL and Java against golden fixtures featuring Unicode/`/~` keys, JSON nulls, array indices, and decimals.

**SQL and Java validators producing the same error count `9` do not prove parity** if their reason codes or instance locations diverge. Golden tests must compare full **`(documentId,instanceLocation,ruleId,reasonCode)` tuples**, not totals alone.

### 8.5. Minimal Path Resolver Checks

```java
import java.util.List;

class PointerResolverChecks {
    public static void main(String[] args) {
        var tree = NestedLocationValidator.obj(
            "items",List.of(
                NestedLocationValidator.obj("quantity",1),
                NestedLocationValidator.obj("quantity",null)),
            "a/b",NestedLocationValidator.obj("~key","ok"),
            "", "empty-name-key"
        );

        assert NestedLocationValidator.resolve(
            tree,"/items/0/quantity").exists();
        assert NestedLocationValidator.resolve(
            tree,"/items/1/quantity").exists();
        assert NestedLocationValidator.resolve(
            tree,"/items/1/quantity").value() == null;
        assert !NestedLocationValidator.resolve(
            tree,"/items/2/quantity").exists();
        assert "ok".equals(
            NestedLocationValidator.resolve(
                tree,"/a~1b/~0key").value());
        assert "empty-name-key".equals(
            NestedLocationValidator.resolve(tree,"/").value());
        assert NestedLocationValidator.resolve(
            tree,"").exists();
        System.out.println("pointer checks passed");
    }
}
```

To enable `assert` checks in the example, launch the JVM with `-ea`. **Never** use Java `assert` statements for production validation, as assertions are disabled by default and toggled via runtime flags. Use explicit checks, exceptions, and QA unit tests instead.

## 9. Preserving Accurate Paths Across Parsing, Transforms, and Schema Evolution

Error locations are trustworthy only when readers know **which exact data tree** was evaluated. Across `ingestion → normalization → flattening → enrichment → publishing`, a single value can sit at multiple paths.

### 9.1. Raw Path vs. Canonical Path

Source payload:

```json
{
  "lines": [
    {"product_code": "A", "qty": -2}
  ]
}
```

After transform v2:

```json
{
  "items": [
    {"sku": "A", "quantity": -2}
  ]
}
```

If rules evaluate the canonical tree, `instanceLocation` is `/items/0/quantity`. In the raw source tree, that value lived at `/lines/0/qty`. Record:

```json
{
  "coordinateSpace": "CANONICAL_JSON_POINTER_RFC6901",
  "instanceLocation": "/items/0/quantity",
  "instanceSnapshotRef": "canonical://order-77/v2",
  "originLocations": [
    {
      "rawSnapshotRef": "raw://order-77/v1",
      "rawPointer": "/lines/0/qty"
    }
  ],
  "transformVersion": "normalize-order-v2",
  "reasonCode": "NON_POSITIVE_QUANTITY"
}
```

**Never assume a canonical path equals a raw path.** When transforms rename, flatten, or reorder, preserve field-level **source maps/lineage**. When transforms aggregate multiple inputs, `originLocations` holds multiple refs; for derived attributes lacking one raw node, record the expression and input dependencies instead of inventing a bogus raw pointer.

### 9.2. Flattening Changes Grain

A target table:

```text
order_id | item_index | sku | quantity
O-002    | 0          | ""  | 0
O-002    | 1          | B   | -2
```

loses full nested structure on its own. To map `/items/1/quantity` back to source, flattened rows must preserve:

- `source_document_id` and `source_document_version`.
- `source_event_id` or raw/source snapshot ref.
- `item_index_at_source_snapshot` and a **stable item ID** if provided.
- `source_field_pointer` or transform mapping metadata.
- `normalization_version` and `lineage_ref`.

**Never generate pointers from row numbers of a sorted table**: sorting target items by `sku` disconnects row positions from `items[1]` in raw source. Array indices derive strictly from **array order in the source snapshot**, never un-ordered or re-sorted SQL output.

### 9.3. What Happens When Arrays Reorder?

Source v1:

```text
/items/0  itemId=L-10
/items/1  itemId=L-11  <- quantity error
```

Source v2 after reordering:

```text
/items/0  itemId=L-11  <- same item, new path
/items/1  itemId=L-10
```

Retain the v1 historical finding at `/items/1/quantity`; upon re-evaluating v2, emit the new finding at `/items/0/quantity` or close it if repaired. Group workflow tickets by `(source_order_id,itemId,ruleId)`. **Never overwrite** v1's path with v2's path and break reproducibility of old evidence screenshots.

If no stable item ID exists, use composite business keys per contract or reviewed entity matching. Never treat `sku` as a unique item ID if an order permits multiple lines sharing an SKU.

### 9.4. Other Structural Shapes: Map Keys, Deep Arrays, Unions

For deeply nested arrays:

```json
{
  "shipments": [
    {
      "packages": [
        {"scans": [{"status": "OK"}, {"status": ""}]}
      ]
    }
  ]
}
```

Empty `status` in the second scan:

```text
/shipments/0/packages/0/scans/1/status
```

For dynamic maps:

```json
{
  "attributes": {
    "brand/name": {
      "~display": null
    }
  }
}
```

Location of null:

```text
/attributes/brand~1name/~0display
```

**Prerequisite:** the traversed nodes actually are JSON objects/arrays. For Avro, Protobuf, or nested Parquet, JSON Pointer applies only through an explicit **JSON-compatible projection**. Protobuf field numbers or union branch tags may require native identifiers; record `coordinateSpace` and schema mappings instead of assuming JSON paths fit every binary encoding automatically.

### 9.5. JSON Schema Validators and Multiple Output Formats

JSON Schema output modes (**basic/detailed/verbose**) commonly emit:

- `instanceLocation`: path inside the evaluated instance.
- `keywordLocation`: path to the failing schema keyword/rule.
- `absoluteKeywordLocation`: full schema URI/pointer where available.
- `error` or nested `details` depending on validator/output format.

**Verify your specific draft and library implementation** since validators differ in message formatting, `required`/`additionalProperties` attribution, and extensions. Never regex-parse human error strings like `"Property 'id' is required"` when structured output exists; message phrasing varies by locale and version.

For missing properties under `required`, a validator may report the **container `instanceLocation`** (`/customer`). If the UI expects `/customer/id`, **build an enriched expected pointer** while preserving `schemaOriginalInstanceLocation`, `parentLocation`, and `missingProperty` instead of overwriting original validator provenance.

### 9.6. Duplicate JSON Object Keys Must Be Caught Before Information Is Lost

Raw:

```json
{
  "items": [
    {"quantity": 2, "quantity": -2}
  ]
}
```

A JSON object tree represents only one value per key. Depending on the parser, duplicate keys may be **rejected** or **silently resolved to first/last value**; PostgreSQL `jsonb` does not retain both entries. Therefore:

1. Preserve controlled raw byte/receipt references.
2. Enable **strict duplicate-key detection** in your parser when forbidden by contract.
3. Emit `DUPLICATE_OBJECT_KEY` with **raw source span or parser context** when available; one logical pointer cannot distinguish two colliding keys by itself.
4. When the parser rejects the whole document, record `parseStage=RAW_JSON`, root/source span, reason, and authenticated envelope event ID if reliable.
5. Never report "quantity -2 was the sole value transmitted" if raw held two colliding entries.

If parsing fails before building an instance tree, a **byte-span/raw-stage** failure legitimately lacks a valid JSON Pointer. Keep it pointerless rather than inventing a bogus `instanceLocation`.

### 9.7. Never Let Locations Replace Rule Evidence

`/items/1/unitPrice` states only **where to look**. Explaining "price mismatch" also requires:

```text
rule_id + rule_version
expected price source + reference snapshot
currency + scale + timestamp cutoff
business product/order-line identity
observed vs expected comparison (redacted if sensitive)
source/schema/transform version
```

Paths navigate operators to the field, yet **never replace business verification**.

## 10. Storing Error Ledgers in SQL and Reconciling Denominators

### 10.1. Suggested Ledger DDL

Illustrative PostgreSQL application schema (**not required to execute Section 7's standalone CTE**):

```sql
CREATE TABLE dq_document_evaluations (
    evaluation_run_id text NOT NULL,
    source_system     text NOT NULL,
    tenant_id         text NOT NULL,
    document_id       text NOT NULL,
    document_version  text NOT NULL,
    instance_ref      text NOT NULL,
    rule_set_version  text NOT NULL,
    overall_status    text NOT NULL,
    evaluated_at      timestamptz NOT NULL,
    PRIMARY KEY (
      evaluation_run_id,source_system,tenant_id,
      document_id,document_version
    )
);

CREATE TABLE dq_validation_issues (
    evaluation_run_id text NOT NULL,
    source_system     text NOT NULL,
    tenant_id         text NOT NULL,
    document_id       text NOT NULL,
    document_version  text NOT NULL,
    coordinate_space  text NOT NULL,
    instance_ref      text NOT NULL,
    instance_location text NOT NULL,
    location_kind     text NOT NULL,
    parent_location   text,
    rule_id           text NOT NULL,
    rule_version      text NOT NULL,
    reason_code       text NOT NULL,
    severity          text NOT NULL,
    evidence_ref      text,
    created_at        timestamptz NOT NULL,
    PRIMARY KEY (
      evaluation_run_id,source_system,tenant_id,
      document_id,document_version,
      coordinate_space,instance_location,
      rule_id,rule_version,reason_code
    )
);
```

**Practical key consideration:** the PK above permits at most one issue per `(doc version,rule,path,reason)` within a run. If multiple meaningful violations of the same rule/path/reason can occur independently, include `violation_instance_id` or adopt a surrogate key alongside a domain unique constraint. Persist retry attempts in a separate table so broker redeliveries never bloat the logical issue ledger.

`instance_location` is `text NOT NULL` so **root path `""`** stays distinct from **SQL NULL**. Pre-tree parse errors belong in a **dedicated parse-error table/stage** with `rawSpan` rather than stuffing fake JSON Pointers here.

### 10.2. One Issue Row per Occurrence; One Count per Document

Suppose the golden dataset's **9 issue rows** load into `dq_validation_issues`. Compute document-level quality over the document-grain table:

```sql
SELECT
    COUNT(*) AS evaluated_documents,
    COUNT(*) FILTER (
        WHERE e.overall_status='FAIL'
    ) AS failed_documents,
    COUNT(*) FILTER (
        WHERE e.overall_status='PASS'
    ) AS passed_documents
FROM dq_document_evaluations AS e
WHERE e.evaluation_run_id=:run_id
  AND e.source_system=:source_system
  AND e.tenant_id=:tenant_id;
```

On the golden dataset: **4 evaluated, 2 FAIL, 2 PASS**. Never `JOIN` evaluations directly to the issue ledger and run `COUNT(*)`, since `order-002` has six issue rows and `order-003` has three—joining multiplies document counts.

Count issue occurrences separately:

```sql
SELECT reason_code,COUNT(*) AS issue_occurrences
FROM dq_validation_issues
WHERE evaluation_run_id=:run_id
  AND source_system=:source_system
  AND tenant_id=:tenant_id
GROUP BY reason_code
ORDER BY issue_occurrences DESC,reason_code;
```

Example:

| Reason | Occurrences |
|---|---:|
| `NON_POSITIVE_QUANTITY` | **2** |
| `BLANK_SKU` | 1 |
| `MISSING_CUSTOMER_ID` | 1 |
| `NEGATIVE_UNIT_PRICE` | 1 |
| `INVALID_ZIP_PATTERN` | 1 |
| `EXPECTED_CUSTOMER_OBJECT` | 1 |
| `EXPECTED_ITEMS_ARRAY` | 1 |
| `MISSING_ZIP` | 1 |
| **Total** | **9** |

### 10.3. Group by Path Template, Not Raw Array Index

Two defects:

```text
/items/0/quantity
/items/1/quantity
```

share **rule path template** `/items/*/quantity`. Grouping solely by raw `instance_location` fragments metrics across arbitrary indices. Validators should also emit:

```text
instance_location: /items/1/quantity
rule_path_template: /items/*/quantity
schema_rule_id: DQ-ITEM-QUANTITY
array_index: 1
```

**Never blindly regex-replace every numeric token with `*`**: `/attributes/2026/rate` can be an object property `"2026"`, not an array index. Build templates **during schema traversal**, knowing which parents are arrays. Furthermore, dynamic map keys may contain PII, so dashboards should group by template/rule rather than broadcasting raw instance locations.

### 10.4. Distinct Denominators Across Quality Checks

| Metric | Formula | Dataset result |
|---|---|---|
| Documents with any FAIL | Distinct failed docs / evaluated docs | **2/4 = 50%** |
| Mean issues per document | Issue occurrences / evaluated docs | **9/4 = 2.25** |
| Quantity violations on reachable item objects | Quantity FAIL / item quantity evaluations | **2/6 ≈ 33.33%** |
| Price violations on reachable item objects | Price FAIL / item price evaluations | **1/6 ≈ 16.67%** |
| SKU violations on reachable item objects | SKU FAIL / item SKU evaluations | **1/6 ≈ 16.67%** |
| Shipping ZIP errors on address objects | ZIP FAIL / ZIP evaluations | **2/4 = 50%** |

There are **6 reachable item objects**: 2 in `order-001`, 2 in `order-002`, 0 in `order-003` (wrong container type), and 2 in `order-004`. Quantity checks therefore ran **6 times**; never emit a phantom quantity FAIL on `order-003`. Measuring **rule applicability coverage across expected data** additionally requires an expected item population/schema and parent-dependency tracking—`6/6 reachable` alone does not prove full expected item coverage.

### 10.5. Never-Arrived Records Have No Instance Location

Suppose a source manifest expects **5 documents**, yet ingestion receives only the 4 golden docs. The fifth document **has no JSON tree to inspect**. Never attach `/customer/id FAIL` or fabricated missing-field errors to it.

Track two metrics separately:

\[
\mathrm{SourceDocumentPresence}=\frac{4}{5}=80\%.
\]

\[
\mathrm{DocumentFailureRateAmongEvaluated}=\frac{2}{4}=50\%.
\]

One measures **source completeness**, the other **quality among evaluated documents**. Never compute `2/5` and call it the failure rate of evaluated documents. Missing arrivals belong in **manifest/presence alerts** carrying source ID and cutoff, not the field-error ledger.

### 10.6. Combining Profiling, Windows, and Alerts

Group metrics by `source_system,tenant_id,schema_version,rule_id,reason_code,rule_path_template,window_start` and publish:

- Total observed/evaluated document counts.
- Unique documents with at least one issue.
- Issue occurrences by reason/template.
- Parent-type error rates and counts of unassessed child rules.
- Null vs. missing property counts.
- Max nesting depth, array length distributions, and error index ranges.
- Quarantine/review backlog, aging, and top impacted consumers.
- Source expected presence and pipeline lag by partition/cutoff.
- Error location coverage: % of FAIL issues carrying valid coordinate spaces + snapshot refs.

A dashboard showing "errors dropped" may actually reflect **more skipped documents**, a blocked parent validator, or a disabled rule. Always show **source coverage, evaluation coverage, and issue counts** together.

## 11. Path-Guided Error Handling and Correction Lifecycle

### 11.1. Exact Paths Aid Remediation Without Granting Auto-Fix Authority

A pipeline must never coerce:

```text
order-002 /items/1/quantity = -2
```

into a positive number via `ABS(-2)` or overwrite `quantity=1` merely because it found the path. Location states **where the defect occurred**; correcting it requires:

- Source of truth: the originating sales/order system.
- Rule version, input snapshot, and attested source value.
- Authorized business owner/reviewer.
- Correction mode: source resend, authorized patch, versioned re-evaluation, or governed waiver.
- Downstream impact check: order totals, inventory, shipping, invoicing, and customer notifications.

When a bad value risks corrupting billing, shipping, or stock reservations, gates can **HOLD/QUARANTINE the entire document**, even for a single field error. If policy permits publishing clean portions, define independent units and partial-acceptance contracts explicitly rather than publishing broken orders whole.

### 11.2. Preserving Before-and-After Audit History

Suppose `order-002` receives a source fix for item B's quantity:

```text
before:
  documentVersion=v1
  location=/items/1/quantity
  observed=-2
  outcome=FAIL
  reason=NON_POSITIVE_QUANTITY

after:
  documentVersion=v2
  location=/items/1/quantity
  observed=2 (source-confirmed)
  outcome=PASS for quantity rule

audit:
  parentEvaluationRun, newEvaluationRun
  approvedCorrectionRef, sourceEventVersion
  correctedAt, reviewer, ruleVersion
```

Never delete `FAIL v1`. If v2 reorders arrays, locations shift; link via item identity and lineage rather than applying v1 paths directly onto v2 payloads.

### 11.3. Guarding Against Patching the Wrong Node After Data Changes

A UI displays `/items/1/quantity` from snapshot v1. While a reviewer inspects it, the source emits v2 inserting a new item at index 0. Sending `replace /items/1/quantity` blindly against **v2** patches the wrong product.

Safe workflow:

1. Issue forms always bind `sourceDocumentId,documentVersion,instanceSnapshotRef`.
2. On submission, the server verifies an **optimistic version/ETag or digest precondition**.
3. If the version changed, reject with **`VERSION_CONFLICT`**, reload the snapshot, and remap issues via business item ID/lineage after review.
4. When patching is authorized, validate the pointer and expected prior value/type within the matched snapshot.
5. The source of truth commits a new correction version and emits an event with an idempotency key.
6. Re-run DQ on the new version while keeping prior validation history.

JSON Patch includes `test` operations to enforce node-level preconditions, yet **testing a single scalar never replaces document version checks** when business identity or array ordering can change. For sensitive attributes, enforce authorization on both document and target field, not pointer syntax alone.

### 11.4. Triaging by Remediability

| Signal | Example location | Handling path |
|---|---|---|
| Missing required field | `/customer/id` | Source correction or contract FAIL—never fabricate IDs. |
| Wrong parent type | `/items` | Check producer schema/version; quarantine. |
| Deterministic bad value | `/items/1/unitPrice` | Source correction backed by evidence. |
| Unready reference | `/items/0/sku` | Rule dependency `NOT_EVALUATED` + bounded retry; do not conclude SKU is invalid yet. |
| Item ID conflict | `/items/1` within same version | Review/quarantine; never pick an arbitrary winner. |
| Pre-tree parse failure | Raw byte span, no pointer | Parser/transport staging retaining raw evidence. |
| Late source event | Source event/window ID | Timeliness/correction tracking; not automatically a field validity failure. |
| Cross-record reconciliation | One or more related locations | Carry provenance of both records and reference snapshots. |

### 11.5. Versioned Re-Evaluation Flow

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> ACCEPTED: Required rules pass
    VALIDATING --> QUARANTINED: Deterministic FAIL
    VALIDATING --> REVIEW_PENDING: Ambiguous conflict
    VALIDATING --> NOT_EVALUATED: Missing dependency/reference
    QUARANTINED --> CORRECTION_PENDING: Owner notified
    REVIEW_PENDING --> CORRECTION_PENDING: Approved source resolution
    CORRECTION_PENDING --> REEVALUATING: New source/document version
    REEVALUATING --> ACCEPTED: New run passes
    REEVALUATING --> QUARANTINED: Still fails
    NOT_EVALUATED --> REEVALUATING: Dependency ready
    ACCEPTED --> [*]
```

**This state machine governs evidence/decision lifecycles**, never deleting outcomes from earlier runs. Identical broker redeliveries without a new revision deduplicate against source identity/version so physical redeliveries never multiply logical issue occurrences.

### 11.6. Routing Tickets by Path

A routing table may map:

| Rule path template | Severity | Suggested owner team | Illustrative SLA |
|---|---|---|---|
| `/customer/id` | HIGH | Order ingestion/API owner | Prior to publish. |
| `/items/*/quantity` | HIGH | Order domain owner | Prior to inventory reservation. |
| `/items/*/unitPrice` | CRITICAL | Pricing/finance owner | Prior to settlement. |
| `/shipping/address/zip` | MEDIUM/HIGH | Shipping data owner | Prior to label printing. |
| `/items` type/shape | HIGH | Source schema owner | Fix producer/schema contract. |

Severities and SLAs are **illustrative**; owners set thresholds based on downstream consumer impact. Never infer low severity merely from deep paths or single-element counts—one bad element can halt an entire transaction.

## 12. Safe Operations: Parsing, Performance, Logging, and Location Quality

### 12.1. Guarding Inputs Before Deep Traversal

Hierarchical validation poses distinct operational hazards:

- **Deeply nested** JSON causes stack overflow under unbounded recursion.
- Million-element arrays explode issue rows, memory, and storage.
- Objects carry huge or sensitive dynamic keys.
- Duplicate keys, invalid UTF-8, or JSON syntax errors must be caught at the raw stage.
- Invalid source timestamps/versions undermine reproducible path audits.
- Divergent Unicode/numeric rules across parsers and validators cause SQL/Java mismatches.

Enforce **`max_payload_bytes`, `max_depth`, `max_array_length`, and `max_issue_count_per_document`**, returning structured outcomes such as `VALIDATION_LIMIT_EXCEEDED` at the nearest existing container/root when exceeded. **Never emit PASS** simply because scanning stopped at 100 issues. When caps block full evaluation, record `PARTIAL_EVALUATION/NOT_EVALUATED_REMAINDER` with coverage figures.

### 12.2. Crucial Constraint: Error Paths Cannot Recover Lost Raw Bytes

Some pipelines run:

```text
raw UTF-8 bytes -> JSON parser -> canonical JSONB
-> flattened table -> validation issue paths
```

If the parser substitutes replacement characters, normalizes/drops fields, or discards duplicate keys, pointers on canonical JSON **cannot reconstruct raw input**. Retain raw object refs + digests, parser modes/versions, transformation versions, and source offsets, governed by matching retention and ACL rules.

When raw bytes expire per retention policy, record **source evidence unavailable** rather than promising replay or patching from a logical pointer alone without source data.

### 12.3. Separating Four Ingestion Failure Stages

| Stage | Example | Location representation |
|---|---|---|
| **Transport/envelope** | Missing event ID; pre-parse encoding failure. | Topic/partition/offset, raw receipt ID, source span if available. |
| **Syntax/parser** | Unmatched braces, strict-parser duplicate raw key. | Parse stage, line/column/byte span; legitimately **pointerless**. |
| **Schema/tree** | `items` is a string, `customer.id` missing. | JSON Pointer to node or expected slot, parent, and location kind. |
| **Business/reference** | Item price disagrees with catalog. | Primary/related JSON Pointers + reference record/snapshot/cutoff. |

Never stuff pre-tree failures into `fieldName='unknown'` and boast "100% location coverage." **Lacking a pointer because no tree was built** is semantically accurate; use `coordinateSpace=RAW_BYTE_SPAN` backed by authoritative receipts.

### 12.4. Measuring Location Quality Itself

Once an error pipeline emits findings, audit the **error ledger itself**:

1. **Source reference present:** issues carry source, tenant, document ID/version, and snapshot ref.
2. **Valid pointer syntax:** conforms to JSON Pointer with proper escaping and canonical array indices.
3. **Consistent location kind:** `EXPECTED_MISSING_PROPERTY` is never reported as an existing resolved node.
4. **Existing-value pointers resolve:** when `locationKind=EXISTING_VALUE`, the pointer resolves inside its target snapshot.
5. **Parent pointers resolve:** for missing attributes, the parent exists and is an object.
6. **Rule applicability tracked:** valid rule IDs/versions; zero child FAILs emitted under broken parents.
7. **No unexplained duplicates:** one logical finding never duplicates across retries.
8. **Evidence access controls:** raw refs enforce ACLs; public paths/messages leak zero PII.
9. **Lineage versions present:** canonical paths link to transform versions and source origins where applicable.
10. **Temporal reproducibility:** carries input snapshot/as-of, source/ref cutoffs, and run version.

A validator that flags the right bad value under the wrong pointer breaks operations: operators patch wrong attributes, dashboards group incorrectly, and replays break.

### 12.5. How Many "Unassessed Child Rules" Exist Under a Parent Type Failure?

On `order-003`, `items` is a string. Rules for `sku`, `quantity`, and `unitPrice` **cannot run on item objects that do not exist**, nor do we know an expected array length to claim "three child errors." Depending on policy:

- Emit one issue: `/items EXPECTED_ITEMS_ARRAY`.
- Record rule-set applicability `ITEM_CHILD_VALIDATION_BLOCKED_BY_PARENT` as **one container-level reason**, never inflating into N fake errors.
- If an external manifest/schema declares **expected item IDs** with evidence, completeness checks can detect missing items—that is a **separate rule over a different population**, not inferred from a string alone.

**Never equate issue occurrences with "total broken fields in the source"** when a parent error blocks child rules from executing.

### 12.6. Record- and Batch-Level DQ Gates

Illustrative gate framework:

| Gate | Condition | Action |
|---|---|---|
| `PARSE_GATE` | Raw parse succeeds; duplicate-key policy satisfied. | Fail → raw quarantine. |
| `ROOT_SHAPE_GATE` | JSON root and required containers match types. | Fail → halt deeper traversal, quarantine. |
| `CRITICAL_FIELD_GATE` | IDs, quantities, and prices satisfy contracts. | Critical FAIL → HOLD affected order. |
| `REFERENCE_GATE` | Cross-record checks have available reference/cutoff data. | Unavailable reference → `NOT_EVALUATED`, hold/retry. |
| `LOCATION_EVIDENCE_GATE` | Required issue metadata/path/parent/evidence complete. | Missing coordinate → ops alert. |
| `SOURCE_PRESENCE_GATE` | Expected document/event coverage meets manifest. | Source gap past SLA → incident. |
| `PUBLICATION_GATE` | Consumer rules, rule versions, and owner sign-off satisfied. | Fail → BLOCK/HOLD/labeled provisional. |

In the golden dataset, **`order-002` and `order-003`** are held by mandatory rules; **`order-001` and `order-004`** PASS only **the rules actually executed**, never certifying untested dimensions like catalog accuracy or global uniqueness.

### 12.7. Alerting by Path Template Instead of Millions of Individual Locations

Dashboards can report:

```text
source=ORDER_API tenant=training
schema=order-v1 rule=DQ-ITEM-QUANTITY
path_template=/items/*/quantity
issue_occurrences=2
affected_documents=1
reachable_item_objects=6
evaluation_coverage=6/6 of reachable objects
source_document_coverage=4/4 in this example
```

**`affected_documents=1`** because both quantity violations reside inside `order-002`. While the quantity violation rate across reachable item objects is `2/6≈33.33%`, the **document failure rate** is `2/4=50%`. Keep every metric bound to its own denominator.

If schema evolution changes `/items/*/quantity` to `/lines/*/qty`, trending requires **versioned schema/transform mappings**. Never celebrate falling error counts caused merely by field renames or disabled rules.

### 12.8. Secure Logging and Leakage Prevention

**Never** log full raw JSON/PII on every FAIL; emit instead:

```text
runId + hashed/tokenized document identity
ruleId + reasonCode + pathTemplate
redacted instanceLocation when dynamic keys hold sensitive data
severity + source partition + error count
opaque evidenceRef (ACL, TTL, and audited)
```

When error paths sit beneath user-supplied map keys containing emails or account numbers, pointers themselves become PII. Encrypt evidence stores, enforce tenant isolation, restrict log retention, and avoid placing raw pointers with PII inside URL query parameters logged by reverse proxies or browser histories.

### 12.9. Reproducibility and Idempotent Retries After Corrections

When a producer submits `order-002 v2`:

1. Ingest v2 with explicit source/version while preserving v1's raw ref under retention policies.
2. Execute parser and field rules under approved rule versions.
3. Create a **new evaluation run** emitting error locations on the **v2 tree**.
4. Reconcile issues v1→v2 via business item ID/lineage rather than exact pointer strings alone.
5. Record resolved, still-open, and newly introduced issues, owners/approvals, and downstream impacts.
6. Never overwrite historical v1 FAIL outcomes.

Under at-least-once delivery, pipelines may receive v2 multiple times; deduplicate so logical issue rows do not multiply. Downstream sinks/outboxes publishing corrections require stable operation IDs and version-aware consumers so corrections never double-count revenue.

## 13. Practice Exercises

Exercises use the **four-document golden dataset** from Section 5. Payload changes in each prompt are **independent scenarios** unless stated cumulative. Include `documentId`, **instance snapshot/coordinate space**, location, reason, denominator, and rule applicability conditions in your answers.

### Exercise 1 — Writing and Reading JSON Pointers

Given JSON:

```json
{
  "": "empty-key",
  "a/b": {"~key": 5},
  "items": [
    {"sku": "A", "quantity": 2},
    {"sku": "B", "quantity": 0}
  ],
  "metadata": {
    "shelf/row": {
      "~label": "premium"
    }
  }
}
```

1. Write the JSON Pointer to the entire root.
2. Write the pointer to the empty-string property on root.
3. Write the pointer to value `5` inside `a/b → ~key`.
4. Write the pointer to `quantity` of the **second item**.
5. Write the pointer to value `premium`.
6. Encode property name `a~/b` as a pointer token.
7. Is `/items/01/sku` valid when `items` is an array? What if the parent is an object containing key `"01"`?
8. Why is `/items/-` not an existing element address for reading?
9. What form does pointer string `/a b` take as a URI fragment?

### Exercise 2 — Missing Fields, JSON Nulls, and Wrong-Type Parents

Given a rule requiring `customer.id` to be a nonblank string, determine `instanceLocation,locationKind,reasonCode,parentLocation` for:

1. `{"customer":{"id":""}}`.
2. `{"customer":{}}`.
3. `{"customer":null}`.
4. `{}`, missing `customer` altogether.
5. `{"customer":{"id":null}}`.
6. `{"customer":{"id":0}}`.
7. If root is a JSON array yet schema requires an object, what should the error location be?
8. Why should `MISSING_CUSTOMER_ID` not be emitted when `customer` is a string or null?

### Exercise 3 — Counting Accurately on the Golden Dataset

1. List all **nine findings** with document, pointer, and reason.
2. Which documents PASS the active rules, and which are held?
3. Calculate the document failure rate.
4. Calculate issue occurrences per document and explain why this ratio can exceed 100%.
5. How many **reachable item objects** exist, and how many quantity checks FAIL?
6. Calculate the quantity violation rate across actually evaluated item objects.
7. How many ZIP checks were evaluated, and how many FAILED?
8. If the manifest expected five documents yet received only the four above, compute source presence and explain why the fifth document **cannot** have field-level pointers.

### Exercise 4 — Fixing One Defect and Tracking Metric Shifts

The following modifications are independent:

1. Fix `order-002`'s `customer.id` to `"C-2"` leaving everything else intact. What are total issues, `order-002` issues, and failed documents?
2. Fix only `order-002/items/1/unitPrice` from `-5` to `0`. Which issue disappears and how many total issues remain?
3. Fix only `order-002`'s ZIP from `"70A00"` to `"70000"`. How many total issues remain?
4. Change `order-003.items` from a string to empty array `[]`. Does the error at `/items` vanish? What is the new reason?
5. Change `order-003.items` to `[null]`. Where is the error? Should three child errors be added for item 0?
6. If **all six defects** on `order-002` are fixed with source approval while `order-003` stays unchanged, what are the new failed document count and total issue occurrences?
7. If the two items on `order-002` are merely reordered without fixing values, how do the paths of the four item-level defects move?

### Exercise 5 — SQL JSONB and Off-by-One Indexing

1. Run the Section 7.1 `WITH docs(...)` query. Why does it return **11 rows** instead of 9?
2. Which rows show `finding_outcome=PASS` and `instance_location=NULL`? Does this NULL mean root pointer `""`?
3. Why does `WITH ORDINALITY` return `1` for the first element while pointers need `0`?
4. Change `order-002`'s first item into `"bad-item"`. How many issues remain on `order-002`, and what new location appears?
5. Replace `order-003`'s `items` with `[{"sku":"C","quantity":1.5,"unitPrice":0}]`. Which item-related issues appear on `order-003`?
6. Why must `jsonb_typeof(payload->'customer')` be verified before reading `id`?
7. Why does the query guard against casting `(item->>'quantity')::numeric` upfront?
8. For key `shelf/row`, why must we avoid splitting strings by slashes like simple field names?
9. A raw JSON object carries two `quantity` keys. Does PostgreSQL JSONB retain enough information to pinpoint **both occurrences** by byte span?

### Exercise 6 — Java Validator and Resolver

1. Run `NestedLocationDemo` on Java 17. Verify `issues=9` and `failedDocuments=2`.
2. What does the resolver return for `order-002` `/customer/id`?
3. What does the resolver return for `order-003` `/customer`?
4. Why must `append` escape **each token** rather than replacing `/` across the whole path?
5. Can Java `Map.of` construct an object holding `"customer":null`? Why use the custom `obj` builder?
6. If `quantity=1.5`, what reason does Java return?
7. If `unitPrice=0`, does Java FAIL under the demo rules?
8. What should `resolve` do for `/items/01` when `items` is a `List`?
9. Why are Java `assert` statements unsuitable for production validation?
10. If SQL and Java both report 9 total issues, yet one outputs `/items/0/quantity` and the other `/items/1/quantity` for the same fault, have they achieved parity?

### Exercise 7 — Deeply Nested Arrays and Dynamic Map Keys

Given:

```json
{
  "shipments": [
    {
      "packages": [
        {
          "scans": [
            {"status": "OK"},
            {"status": ""}
          ]
        }
      ]
    }
  ],
  "attributes": {
    "brand/name": {"~display": null}
  }
}
```

1. Write the pointer to the empty `status` in the second scan.
2. Write the pointer to the null `~display`.
3. What are the immediate parent pointers of both defects?
4. If a new scan is prepended to `scans`, how does the `status` error path shift?
5. If a cross-field rule inspects both `/items/1/quantity` and `/items/1/unitPrice`, how do you structure primary and related locations?
6. If a transform aggregates two shipments into one row, can you invent a single raw pointer for the derived aggregate?

### Exercise 8 — Schema Evolution and Safe Corrections

1. Raw v1 has `/lines/0/qty`; canonical v2 has `/items/0/quantity`. How should locations and provenance be persisted?
2. How can array reordering in a newer version cause an old error pointer to target the wrong item?
3. A UI displays order v1 while the source has already submitted v2. What server precondition is needed before accepting a patch?
4. Does JSON Patch `test` alone remove the need for document version checks?
5. If `e02/v2` is a valid correction, may all `FAIL` records from `e02/v1` be deleted?
6. If a broker redelivers a duplicate receipt with identical source/version/payload, should the error ledger multiply logical issues?
7. Under JSON Schema keyword `required`, where might a validator report `instanceLocation` compared to an enriched missing pointer?

### Exercise 9 — Security, Parsing, and Observability

1. When JSON syntax fails before tree construction, how should locations be recorded?
2. If raw contains duplicate object keys, at which stage must detection run?
3. If an object's dynamic key is an email address, can the pointer itself expose sensitive data?
4. Propose at least ten metadata fields for an auditable error ledger.
5. Why must `sourceSnapshotRef` or raw digests accompany pointers?
6. If issue occurrences drop sharply alongside a 90% drop in received source documents, what must alert?
7. If a validator aborts after 100 issues due to resource caps, may the document report PASS on unchecked fields?
8. If a reference catalog is unavailable, should an SKU-existence rule emit `FAIL` or `NOT_EVALUATED`? How does that differ from an absent SKU in the payload?
9. Give two examples illustrating `NOT_APPLICABLE` vs. `NOT_EVALUATED_DUE_TO_PARENT`.

### Exercise 10 — Ticket Design and Quality Gates

1. An order fails with 6 issues. Do you count 6 failed documents or 1 failed document with 6 issue occurrences?
2. If both quantity violations belong to `order-002`, calculate `affectedDocuments` and `issueOccurrences` for template `/items/*/quantity`.
3. Why must you avoid replacing every numeric token with a `*` wildcard via regex without checking schema types?
4. If a single field fails with severity `CRITICAL`, may quality gates bypass it because 99% of other fields PASS?
5. If one field is malformed yet the parser/transform omitted raw source refs, can old evidence still be reliably reprocessed?
6. Does an approved waiver on `order-002`'s item B quantity erase its historical FAIL?
7. Draft a concise operational notice separating **document count**, **issue count**, **missing source documents**, and **rule coverage**.
8. Write a minimal checklist verifying that a stored error pointer remains valid against its source snapshot.

## 14. Answers and Solutions

### 14.1. Exercise 1 — RFC 6901

| Prompt | Answer |
|---|---|
| Root | `""` (empty string). |
| Empty-name property on root | `/`. |
| Value 5 under `a/b → ~key` | `/a~1b/~0key`. |
| Quantity of second item | `/items/1/quantity`. |
| `premium` under metadata | `/metadata/shelf~1row/~0label`. |
| Encode name `a~/b` | `a~0~1b`. |
| `/items/01` on array | Invalid canonical array index; valid object key `"01"`. |
| `/items/-` | No readable `-` slot; JSON Patch uses `-` to append. |
| Fragment for key `"a b"` | `#/a%20b`. |

Key rule: encode tokens individually as `~ → ~0` then `/ → ~1`, without percent-encoding raw pointer strings inside error records. URI fragments add their own encoding layer. When the parent is an object, `"0"` is not an array index just because it looks numeric.

### 14.2. Exercise 2 — Missing/Null/Container Errors

| Payload | Instance location | Location kind | Reason | Parent |
|---|---|---|---|---|
| `{"customer":{"id":""}}` | `/customer/id` | EXISTING_VALUE | BLANK_CUSTOMER_ID | `/customer` |
| `{"customer":{}}` | `/customer/id` | EXPECTED_MISSING_PROPERTY | MISSING_CUSTOMER_ID | `/customer` |
| `{"customer":null}` | `/customer` | EXISTING_VALUE | EXPECTED_CUSTOMER_OBJECT | `""` |
| `{}` | `/customer` | EXPECTED_MISSING_PROPERTY | MISSING_CUSTOMER | `""` |
| `{"customer":{"id":null}}` | `/customer/id` | EXISTING_VALUE | INVALID_CUSTOMER_ID_TYPE | `/customer` |
| `{"customer":{"id":0}}` | `/customer/id` | EXISTING_VALUE | INVALID_CUSTOMER_ID_TYPE | `/customer` |

Root JSON array under an object schema → `instanceLocation=""`, reason `EXPECTED_ROOT_OBJECT`, no parent. Null/string `customer` fails the `customer object` rule; child `id` rules are **not evaluated**, preventing spurious `MISSING_CUSTOMER_ID` findings.

Some JSON Schema validators attribute `required` to the parent object instead of an expected child pointer. This lesson adopts **expected child pointer + parentLocation + locationKind** for missing fields without dictating every library's native format.

### 14.3. Exercise 3 — Nine Findings, Four Documents

`order-002` holds:

```text
/customer/id           MISSING_CUSTOMER_ID
/items/0/sku           BLANK_SKU
/items/0/quantity      NON_POSITIVE_QUANTITY
/items/1/quantity      NON_POSITIVE_QUANTITY
/items/1/unitPrice     NEGATIVE_UNIT_PRICE
/shipping/address/zip  INVALID_ZIP_PATTERN
```

`order-003` holds:

```text
/customer              EXPECTED_CUSTOMER_OBJECT
/items                 EXPECTED_ITEMS_ARRAY
/shipping/address/zip  MISSING_ZIP
```

`order-001` and `order-004` PASS **active catalog rules**, while `order-002/003` FAIL/quarantine. Totals:

\[
\mathrm{FailedDocs}=2,\quad
\mathrm{AllDocs}=4,\quad
\mathrm{DocFailRate}=2/4=50\%.
\]

\[
\mathrm{IssueOccurrences}=6+3=9,\qquad
\mathrm{IssuesPerDoc}=9/4=2.25.
\]

**2.25 issues/document** is an arithmetic mean, not a probability or a 225% document failure rate.

There are **6 reachable item objects** (2 in `order-001`, 2 in `order-002`, 0 in `order-003` due to container failure, 2 in `order-004`). Quantity fails **2/6≈33.33%**. Shipping address objects are valid in all four documents, giving **4** ZIP evaluations and **2** FAILs (`order-002` format and `order-003` missing), i.e., **2/4=50%**.

If the manifest expects **5 docs** yet 4 arrive, source presence is `4/5=80%`. The fifth doc lacks a JSON instance; report a **missing source document** on the manifest without inventing null/missing/wrong-type field defects.

### 14.4. Exercise 4 — Corrections and Reordering

Independent updates over the golden dataset:

| Change | `order-002` issues | `order-003` issues | Total issues | Failed documents |
|---|---:|---:|---:|---:|
| Fix `order-002` `customer.id` | **5** | 3 | **8** | 2 |
| Change `order-002` item 1 `unitPrice` to 0 | **5** | 3 | **8** | 2 |
| Fix `order-002` ZIP to 70000 | **5** | 3 | **8** | 2 |
| Change `order-003` `items` string to `[]` | 6 | **3** | **9** | 2 |
| Change `order-003` `items` string to `[null]` | 6 | **3** | **9** | 2 |
| Fix all six `order-002` issues | **0** | 3 | **3** | **1** |

When `order-003.items` becomes `[]`, the reason at `/items` shifts **`EXPECTED_ITEMS_ARRAY` → `EMPTY_ITEMS`** without passing. When set to `[null]`, **`EXPECTED_ITEM_OBJECT`** at `/items/0` replaces the container error without adding child SKU/quantity/price failures.

Reordering the two items in `order-002`:

```text
Before:
  /items/0/sku          BLANK_SKU
  /items/0/quantity     NON_POSITIVE_QUANTITY (qty=0)
  /items/1/quantity     NON_POSITIVE_QUANTITY (qty=-2)
  /items/1/unitPrice    NEGATIVE_UNIT_PRICE

After:
  /items/0/quantity     NON_POSITIVE_QUANTITY (qty=-2)
  /items/0/unitPrice    NEGATIVE_UNIT_PRICE
  /items/1/sku          BLANK_SKU
  /items/1/quantity     NON_POSITIVE_QUANTITY (qty=0)
```

Total errors remain **unchanged**, yet **per-item pointers shift**. Preserve document versions and item identities when linking tickets across revisions.

### 14.5. Exercise 5 — SQL and JSONB

The query outputs **9 issue rows** and **2 PASS summary rows** via `LEFT JOIN docs→issues`, totaling **11 rows**. PASS documents are `order-001` and `order-004`; `instance_location=NULL` on summary rows indicates **zero findings**, not root pointer `""`.

`WITH ORDINALITY` outputs 1-based ordinals (first item=1); JSON Pointer indices start at 0. Subtract 1 to avoid pointing to the wrong element.

Replacing `order-002` item 0 with a string:

- Both `/items/0/sku` and `/items/0/quantity` disappear because the item is no longer an object.
- One new finding `/items/0 EXPECTED_ITEM_OBJECT` appears.
- `order-002` drops from **6 to 5 issues**; overall dataset drops from **9 to 8**.

Setting `order-003.items` to `[{"sku":"C","quantity":1.5,"unitPrice":0}]` removes `/items EXPECTED_ITEMS_ARRAY` and introduces `/items/0/quantity NON_INTEGER_QUANTITY`. `order-003` retains 3 issues overall while customer and ZIP remain broken.

Validators must verify parent objects/arrays prior to inspecting children. Casting `::numeric` on an unverified field fails on string `"oops"`; `CASE` and `jsonb_typeof` safely catch typed defects without crashing batches. Key `shelf/row` is a single **token** when navigating objects, never split at the slash; access via `#> ARRAY['metadata','shelf/row','~label']`. `jsonb` strips raw duplicate-key occurrences and byte spans; detect those in a parser **before** casting to `jsonb`.

### 14.6. Exercise 6 — Java

`NestedLocationDemo` computes **9 issues and 2 failed documents**. Resolving `order-002 /customer/id` yields `exists=false,value=null` (missing key); resolving `order-003 /customer` yields `exists=true,value=null` (explicit JSON null).

`append` escapes only the new token; replacing `/` across the **entire pointer** would corrupt level separators. `Map.of` forbids null values, so the custom `obj` helper models JSON nulls safely.

`quantity=1.5` ⇒ `NON_INTEGER_QUANTITY`; `unitPrice=0` PASSES under demo rules. `resolve("/items/01")` rejects `INVALID_ARRAY_INDEX` on a `List`; on a `Map` containing key `"01"`, it resolves a valid object property.

Java assertions can be disabled at runtime and are unsuitable for production validation. Two validators outputting total=9 with mismatched pointers (e.g., off-by-one array indices) **do not achieve parity**: operators may patch the wrong item. Compare `(document ID,rule ID,instance location,reason)` tuples over matching snapshots/versions.

### 14.7. Exercise 7 — Nested Arrays

Pointer to the empty `status` in scan 2:

```text
/shipments/0/packages/0/scans/1/status
```

Immediate parent is `/shipments/0/packages/0/scans/1`. Pointer to null on the dynamic key:

```text
/attributes/brand~1name/~0display
```

Parent is `/attributes/brand~1name`. Prepending a new scan shifts the old `status` finding from index 1 to index 2, becoming `/shipments/0/packages/0/scans/2/status` in the **new version** if that scan persists.

A cross-field rule can report `primaryLocation=/items/1/lineTotal` and `relatedLocations=[/items/1/quantity,/items/1/unitPrice]`; without `lineTotal`, choose a policy-defined primary location while keeping all dependencies attached. Derived values aggregated across **two shipments** have no single raw pointer; persist multiple origin locations alongside transform/aggregation lineage.

### 14.8. Exercise 8 — Versions and Corrections

For raw v1 `/lines/0/qty` and canonical v2 `/items/0/quantity`, record **`canonical instance location` + `canonical snapshot`** alongside **`origin raw pointer`/`raw snapshot`** and transform version. Array reordering changes indices; rely on stable item IDs, source versions, and lineage.

UI patches must enforce document ETags/versions and authorization; upon version conflict, reject, reload, and rebind to business item identity. JSON Patch `test` verifies old values yet cannot guard against array reordering that swaps business identities. Correction `e02/v2` records under a new run/version **without deleting `FAIL v1`**. Identical broker redeliveries create zero new logical issues, incrementing transport receipt counts only.

In JSON Schema, `required` errors typically attach to the **parent object**; when UIs require expected child pointers, store them as enriched locations carrying kind, parent, and missing property without erasing original validator output.

### 14.9. Exercise 9 — Parsing, Security, and Monitoring

Syntax errors happen before tree construction ⇒ store raw receipt refs, parse stages, and byte spans / line-columns if supplied by the parser; **never fabricate a JSON Pointer**. Duplicate raw object keys need strict parser/ingestion checks prior to JSONB. Dynamic object keys carrying emails or account numbers embed PII inside pointers; dashboards must use redacted displays / path templates backed by ACL-protected evidence stores.

Minimum metadata: `source,tenant,documentId,documentVersion,runId,ruleId,ruleVersion,instanceSnapshotRef,coordinateSpace,instanceLocation,locationKind,parentLocation,reasonCode,outcome,detectedAt,evidenceRef,severity,owner` (plus source offset and schema/reference cutoffs when present).

Snapshot/raw digests prove pointers bind to the **exact evaluated version**; without version pinning, updates or reordering invalidate pointers. Issues dropping simultaneously with a 90% plunge in incoming documents warrants a **source presence alert**, never an automatic quality celebration.

Validators halting at 100 issues must emit `VALIDATION_LIMIT_EXCEEDED` and partial-evaluation status, never PASS on skipped nodes. An unready catalog sets SKU-reference checks to **`NOT_EVALUATED`**, distinct from payload-omitted SKUs (**completeness FAIL**). Examples: `NOT_APPLICABLE` for skipping ZIP checks on digital-only orders per contract; `NOT_EVALUATED_DUE_TO_PARENT` when `items` is a string and item quantity checks have zero reachable item objects.

### 14.10. Exercise 10 — Tickets, Templates, and Gates

An order with six defects counts as **one failed document with six issue occurrences**. For `order-002`'s quantity violations:

```text
rule_path_template=/items/*/quantity
issue_occurrences=2
affected_documents=1
reachable_item_objects=6
quantity_rule_failure_rate=2/6≈33.33%
```

Never wildcard every numeric token via regex, as an object key `"2026"` is legitimate and not an array index; derive templates from **schema node types**. A single CRITICAL failure blocks release even if 99% of other fields PASS; severity and consumer risk are never averaged out.

Without raw source refs, pointers only address a surviving canonical snapshot and cannot prove or reprocess true raw bytes. Approved waivers preserve historical `FAIL` findings alongside scope, approver, expiry, and permissions.

Suggested notice:

> "The ORDER_API batch currently has four evaluated documents, of which two contain failures, totaling nine detected occurrences across specific fields and elements; these represent two distinct grains. Against a five-document manifest, source presence stands at 4/5=80%, leaving the fifth document unevaluated for field rules. Several child rules in `order-003` were blocked by wrong-type containers, requiring separate tracking of evaluation coverage before certifying batch quality."

Checklist for validating stored error pointers:

1. Exact `source/tenant/document ID` and document version match.
2. `instanceSnapshotRef` remains accessible under proper authorization.
3. `coordinateSpace` cleanly distinguishes raw vs. canonical alongside transform version.
4. Pointer syntax/escaping complies with RFC 6901.
5. For `EXISTING_VALUE`, the pointer resolves inside the specified instance snapshot.
6. For `EXPECTED_MISSING_PROPERTY`, the parent resolves as an object lacking the missing property.
7. Array indices are 0-based and point to exact elements in that snapshot.
8. Rule ID/version and reason match outcome, with parent prerequisites evaluated.
9. Evidence/ref snapshots and raw lineage suffice for reproduction, or limitations are noted.
10. Displays/logs enforce data-classification redaction without mutating stored pointer evidence.

## 15. Implementation Checklist for Recording Error Locations in DATA_QUALITY Pipelines

### 15.1. Source and Instance Identity

1. **Complete source identity:** source, tenant, document ID, event/version, and run/batch.
2. **Separate raw vs. canonical snapshots:** preserve source refs/digests, coordinate spaces, and transform lineage.
3. **Explicit input parser policy:** UTF-8 handling, duplicate keys, max depth/size, non-standard JSON, and parse error stages.
4. **Never invent pointers on parse failure:** record raw byte spans / line-columns instead of nonexistent JSON Pointers.
5. **Exact root pointer:** `""` is root; `"/"` is an empty-name property.
6. **Persist schema/rule versions:** never store locations detached from the rules and definitions that evaluated them.

### 15.2. JSON Pointer and Nested Traversal

7. **Escape per token:** `~→~0` first, then `/→~1`.
8. **Avoid double-escaping URI fragments:** raw pointer strings and `#` fragments have distinct contracts.
9. **0-based arrays:** subtract 1 from SQL `WITH ORDINALITY`; never derive indices from re-sorted table row positions.
10. **Parent type guards:** descend into objects/arrays only after verifying types; prevent cascading child FAILs.
11. **Missing vs. null:** use key existence flags and actual JSON types rather than equating both to `value==null`.
12. **Expected missing locations carry kind:** store parent pointer and missing property rather than pretending nodes exist.
13. **Numeric tokens aren't automatically indices:** verify parent runtime type so key `"0"` differs from array slot `0`.
14. **Retain related locations:** cross-field and cross-record invariants depend on multiple nodes.
15. **Safely encode dynamic keys:** handle slashes, tildes, Unicode, and data classification.

### 15.3. Rule Evaluation and Error Ledger

16. **Separate outcomes:** `PASS`, `FAIL`, `NOT_EVALUATED`, `NOT_APPLICABLE`, and missing results.
17. **Carry rule ID/version, reason, and dimension:** pointers alone never explain violations.
18. **Document disposition ≠ issue count:** one document can carry many issue occurrences while counting as one logical document.
19. **Idempotency:** broker retries must not multiply logical issues; record evaluation attempts separately.
20. **Prevent cascades:** wrong-type parents emit parent findings only while blocking/not evaluating child rules.
21. **Never assume every field ran:** when traversal is blocked, log rule coverage or blocking reasons.
22. **Store primary/related locations and evidence:** capture multi-field rules and reference snapshots cleanly.
23. **Assign owners to quarantine/review/backfill:** prevent stalled queues or silent dashboard drops.
24. **Waivers never delete FAILs:** version scope, approvers, effective windows, and audit trails.

### 15.4. Quality, Monitoring, and Security

25. **Exact denominators:** keep evaluated documents, field-rule evaluations, issue occurrences, manifest expected documents, and receipts distinct.
26. **Group by schema-aware path templates:** never blindly wildcard numeric tokens without checking node types.
27. **Critical rules still block:** never allow low overall defect rates to override risky critical violations.
28. **Never infer source completeness from 0 issues:** verify against independent manifests, heartbeats, and watermarks.
29. **Never log raw sensitive values:** dynamic-key pointers themselves can carry PII.
30. **Enforce ACL/retention on evidence stores:** UI operators access only authorized scopes.
31. **Enforce resource limits:** max payload/depth/array/issues with explicit partial-evaluation outcomes.
32. **Audit location quality:** existing pointers must resolve, missing pointers must resolve object parents, and root/array/escaping rules must hold.
33. **Test SQL/Java parity per finding:** compare document+path+rule+reason tuples, not total counts alone.
34. **Version-aware corrections:** enforce document version/digest preconditions, source approvals, and before–after audit trails.
35. **Preserve historical verdicts:** never overwrite old paths/FAILs when arrays reorder in newer snapshots.

### 15.5. Four Quick Verification Questions

**Question 1:** A JSON object has `customer={}`. Can `/customer/id` resolve to a value?

**Answer:** No. It is an **expected missing location**; parent `/customer` exists and logs missing property `id`.

**Question 2:** SQL `WITH ORDINALITY` returns `2` for the second array item. Should the JSON Pointer say `/items/2` or `/items/1`?

**Answer:** `/items/1`, because JSON Pointer array indices are **0-based**.

**Question 3:** After an array reorders, is an old `/items/1/quantity` pointer enough to patch the right item?

**Answer:** No. You need source document version/snapshot and stable item identity; if the version changed, enforce preconditions and remap.

**Question 4:** Two documents contain nine total issues. What is the document failure rate if four documents were evaluated?

**Answer:** `2/4=50%`. `9/4=2.25` is issues per document, **not 225% failed documents**.

## 16. Summary: What Makes an Error Location Trustworthy?

A useful finding in `DATA_QUALITY` requires at least four information layers:

| Layer | Components | Role |
|---|---|---|
| **Identity** | Source/tenant/document/version/instance snapshot | Pinpoints **which exact dataset version** was checked. |
| **Coordinates** | JSON Pointer + coordinate space + location kind/parent | Pinpoints **which exact node** or **missing expected attribute**. |
| **Evidence** | Rule/version/reason/outcome/reference snapshots | Explains **why it FAILED** and enables reproduction. |
| **Remediation** | Severity, owner, disposition, correction/waiver, audit | Guides **next steps** and quantifies downstream impact. |

Decisive rules:

- **Once a JSON tree parses:** emit JSON Pointers (RFC 6901) to nodes/expected locations; escape `/~` in keys and use 0-based array indices.
- **If parsing fails before tree construction:** log raw source spans / parse-stage evidence without inventing pointers.
- **When a field is missing:** record parent pointer and location kind; never claim the pointer resolves.
- **When a parent has the wrong type:** halt child traversal without multiplying errors.
- **When arrays reorder or transforms reshape trees:** persist snapshot/version/lineage rather than treating old pointers as durable business keys.
- **When monitoring pipeline-wide quality:** keep source presence, document failure rates, field-rule coverage, issue occurrences, and downstream gates strictly separated.

**Key Takeaway:** **Accurate error-path reporting is itself a quality requirement of the data quality control system.** `/items/1/quantity` holds value only alongside **the right document version, RFC 6901 escaping, rule context, and evidence**; missing fields must explicitly flag expected coordinates, while broken parent nodes point at the parent without fabricating child faults. In our lab, **4 documents yield 9 issue occurrences yet only 2 FAIL documents**, and the two error-free documents PASS **evaluated rules only**. Combining **PostgreSQL JSONB, Java 17, provenance-backed error records, parser caps, quality gates, and correction audits** lets **DATA_QUALITY** pipelines steer operators straight to the root defect without erasing history, miscounting denominators, or patching the wrong item.
