# Distinguishing Missing Properties, Null Values, and Empty Arrays

## Learning Objectives

In the **Hierarchical Data** chapter of the **DATA_QUALITY** module, a JSON document may **omit a property**, **contain the property with a `null` value**, or **contain the property with an empty array `[]`**. These three states are not automatically synonymous. Coercing all of them into an empty list can cause a `PATCH` command that does not mention the list to be misinterpreted as a request to delete the list; a source that has not yet sent data can be misreported as "confirmed zero elements."

This lesson situates these distinctions within the assessment of **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Learners will practice **data profiling, P/F/UNKNOWN rules and metrics, anomaly detection, error record handling, pipeline monitoring, SQL/PostgreSQL, and Java 17**.

After completing this lesson, learners can:

1. Distinguish **missing property, explicit JSON null, empty array, non-empty array, wrong type**, and **SQL NULL**.
2. Explain why meaning depends on the **contract, nested path, message kind, and source finalization time**.
3. Design rules for **full snapshots** and **partial PATCHes** without automatically turning missing/null into `[]`.
4. Validate empty arrays, arrays containing `null`, wrong-type elements, and paths whose parent is `null`/missing.
5. Use **JSON Schema** in its proper role: required, nullable, type, `minItems`, and item validation.
6. Write **PostgreSQL JSONB** queries to check presence, type, size, nested paths, P/F/UNKNOWN, and batch gates.
7. Write **Java 17 + Jackson** code to check `get/has/isNull/isArray` and apply PATCHes without data loss.
8. Evaluate **12 messages** into **6 PASS, 4 FAIL, 2 UNKNOWN** with explicit denominators.
9. Build **quarantine, source finalization, idempotent replay, contract versioning, and monitoring**.

> **Principle:** Treat a missing property or JSON `null` as an empty array only when the **data contract has a rule and source evidence** permitting that inference.

## 1. Five States in Hierarchical JSON

### 1.1. Distinguishing from Syntax to Meaning

Suppose an order has a `labels` field representing a list of tags.

| State | JSON | Observed Information |
|---|---|---|
| **MISSING** | `{"order_id":"O1"}` | Key `labels` does not exist in the object |
| **EXPLICIT_NULL** | `{"labels":null}` | Key `labels` exists, value is JSON `null` |
| **EMPTY_ARRAY** | `{"labels":[]}` | Key is present, array has 0 elements |
| **NONEMPTY_ARRAY** | `{"labels":["vip"]}` | Key is present, array has elements |
| **WRONG_TYPE** | `{"labels":"vip"}` | Key is present, wrong type (not array) |

**Missing** only indicates that the document **says nothing** about the field at the time of observation. **JSON `null`** is an explicitly transmitted value, which might mean **unknown, not applicable, intentional deletion**, or be forbidden — all depending on the contract. **`[]`** usually expresses an explicitly transmitted empty list, but is only trustworthy once the source is verified.

There is no universal business rule that `null` equals `[]`. If a producer switches from `[]` to `null` after changing serializers, that may be **schema drift** rather than clean data.

### 1.2. An Array Containing `null` Is Not an Empty Array

~~~json
{"labels":[]}
{"labels":[null]}
{"labels":["vip",null]}
{"labels":["vip"]}
~~~

- **`[]`:** 0 elements.
- **`[null]`:** 1 element, whose value is JSON `null`.
- **`["vip",null]`:** 2 elements, one of which may be invalid.
- **`["vip"]`:** 1 string element.

A non-empty array does not guarantee passing rules: you must also check **item type, value domain, uniqueness, ordering, and referential relationships** if required by the business.

### 1.3. Empty Object and JSON-Like Strings Are Not Arrays

~~~json
{"labels":{}}
{"labels":"[]"}
{"labels":"null"}
{"labels":[]}
{"labels":null}
~~~

Object **`{}`** is an empty set of properties, not an array. Strings **`"[]"`** and **`"null"`** are just strings; written appearance cannot substitute for JSON type. A reliable JSON parser distinguishes these situations properly.

### 1.4. Whole-Document Parse Failure Is a Different Category

~~~text
{"labels":[
~~~

This is broken JSON; you cannot conclude whether `labels` is missing/null/empty because parsing has not succeeded. You must record **FAIL_INVALID_JSON** at the envelope/parse gate and retain the raw payload for handling; if file record boundaries are lost, you may have to halt the file/batch.

### 1.5. JSON `null` Differs from SQL `NULL`

- **JSON `null`** is a valid value inside a JSON document.
- **SQL `NULL`** is a null value in the SQL model, for example when accessing a JSON path yields no result.
- **A `NULL` SQL JSONB column** means the entire table cell has no document at all, distinct from the document **`{"labels":null}`**.
- Text extraction in SQL can return SQL `NULL` for **both a missing key and JSON `null`**, so that extraction alone must not be used to infer state.

The PostgreSQL section below practices **checking key existence first, then checking data type**.

## 2. SNAPSHOT and PATCH Have Different Semantics

### 2.1. Illustrative Data Contract for `labels`

In this lesson, there are two message kinds:

- **SNAPSHOT:** full state of an order; `labels` **must be an array**, which may have 0 elements.
- **PATCH:** sends only properties intended for change; missing `labels` means **keep the old value**.

| `labels` state | SNAPSHOT | PATCH |
|---|---|---|
| MISSING | **UNKNOWN_WAITING_LABELS** if source not FINAL; **FAIL_MISSING_LABELS** after FINAL | **PASS_NO_CHANGE_LABELS** |
| JSON `null` | **FAIL_NULL_LABELS** | **UNKNOWN_NULL_PATCH_INTENT** because no approved business action exists |
| `[]` | **PASS_SNAPSHOT_EMPTY_LABELS** | **PASS_CLEAR_LABELS** |
| `["vip"]` | **PASS_SNAPSHOT_NONEMPTY_LABELS** if items valid | **PASS_REPLACE_LABELS** |
| string/number/object | **FAIL_TYPE_LABELS** | **FAIL_TYPE_LABELS** |

This is the **example's specific contract**, not a mandatory convention for every API. Some PATCH protocols define `null` as deleting a property; if using such a protocol, record the **versioned** rule instead of mechanically copying `UNKNOWN_NULL_PATCH_INTENT`.

### 2.2. Why Can a SNAPSHOT Missing `labels` Be UNKNOWN?

A snapshot aggregated from multiple sources may be emitted **provisionally** before all partitions/lookups are ready. If the manifest indicates the source is not yet FINAL, missing `labels` does not prove the producer permanently omitted the field.

~~~text
SNAPSHOT + labels MISSING + source PROVISIONAL
  => UNKNOWN_WAITING_LABELS
SNAPSHOT + labels MISSING + source FINAL
  => FAIL_MISSING_LABELS
SNAPSHOT + labels JSON null
  => FAIL_NULL_LABELS
SNAPSHOT + labels []
  => PASS_EMPTY_LABELS
~~~

**Source FINAL status** must be confirmed from an independent metadata/watermark/manifest, not inferred simply because existing rows have finished reading. Without this confirmation, do not automatically promote `UNKNOWN` to `PASS`.

### 2.3. Do Not Delete Old Lists Because a PATCH Omits `labels`

Initial state:

~~~json
{"order_id":"O7","labels":["vip","fragile"]}
~~~

PATCHes:

~~~text
{}                           => keep ["vip","fragile"]
{"labels":[]}                => replace with []
{"labels":["priority"]}      => replace with ["priority"]
{"labels":null}              => HOLD/REVIEW, do not modify automatically under lesson policy
~~~

If a helper converts all missing/null values into an empty list, the system will delete data unintentionally. Update logic must **check presence first, then type, then business intent**.

### 2.4. When Is `[]` Invalid?

Each array path can have a different **`minItems`** rule:

- **`labels`:** `minItems=0`, `[]` is valid because some orders have no tags.
- **`items`:** `minItems=1` in a full snapshot of a confirmed order; `[]` is **FAIL_EMPTY_ITEMS**.
- **`customer.addresses`:** may allow `[]`, yet a physical delivery needs a **specific shipping address**; cannot be inferred solely from this array.
- **`payments`:** may allow `[]` before payment, yet is invalid for a FINAL `PAID` state per contract.

Thus, the right question is not "is an empty array an error?", but **"which array, in which business state, under which contract version?"**

## 3. Nested Paths and Missing/Null Parents

### 3.1. Example: `customer.contact.email`

~~~json
{"customer":{"contact":{"email":"a@example.test"}}}
{"customer":{"contact":{"email":null}}}
{"customer":{"contact":{}}}
{"customer":{}}
{"customer":{"contact":null}}
{}
~~~

| Data | Path Condition |
|---|---|
| `email` is string | Leaf exists, needs domain check |
| `email` is JSON `null` | Leaf exists but is null |
| `contact = {}` | Parent object exists, leaf missing |
| `customer = {}` | `contact` missing |
| `contact = null` | Explicit null parent, cannot infer empty email |
| root `{}` | `customer` missing |

A query extracting only `email_value` often returns SQL `NULL` across many rows in this table. For data profiling to distinguish them, you must check **presence and type at every level**: `customer`, `contact`, `email`.

### 3.2. Data Absent Differs from Known Absent

- **Absent in document:** no data observed in the document.
- **Known absent:** authoritative source confirms there truly is no value.
- **Unknown:** missing source, before cutoff, or unverified.
- **Not applicable:** field does not apply to the business situation.
- **Explicit JSON `null`:** producer sent `null`; contract is required to know why.

If `null` has multiple reasons, consider a separate **`status/reason_code`** field instead of forcing consumers to guess.

### 3.3. An Empty Parent Object Is Not Equivalent to an Empty Child Array

~~~json
{"customer":{"contact":{}}}
{"customer":{"contact":null}}
{"customer":{"addresses":[]}}
{"customer":{}}
~~~

**`contact={}`** is an object with no fields; **`contact=null`** is an explicit null; **`addresses=[]`** is an explicitly sent empty array; **`customer={}`** provides no information about child fields. Rules must be applied at the **exact JSON path**, without drawing conclusions from a whole-object check.

## 4. Versioned Data Contracts

### 4.1. A JSON Schema for SNAPSHOT

The illustrative contract requires a root JSON object, a `labels` array (which may be empty), and an `items` array with at least one element, each item having valid `sku` and `qty`. The `notes` field may be omitted or JSON `null`.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["labels", "items"],
  "properties": {
    "labels": {
      "type": "array",
      "items": {"type": "string", "minLength": 1},
      "uniqueItems": true
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "qty"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "qty": {"type": "integer", "minimum": 1}
        }
      }
    },
    "notes": {"type": ["string", "null"]}
  }
}
~~~

**JSON Schema validates shape at evaluation time.** If a non-FINAL SNAPSHOT omits `labels`, the schema validator will still report a `required` violation; the operational layer in this lesson temporarily places the message into **UNKNOWN_WAITING_LABELS**, waiting for cutoff to conclude `FAIL_MISSING_LABELS`. The two outputs serve **different purposes** and should not be conflated.

### 4.2. PATCH Needs Its Own Schema

For PATCH, `labels` is an optional property. At the shape level, the lesson allows `null` through so it can be classified as **UNKNOWN_NULL_PATCH_INTENT** (no clear policy yet); that does not mean replacing `labels` with `null` is allowed.

~~~json
{
  "type": "object",
  "properties": {
    "labels": {
      "type": ["array", "null"],
      "items": {"type": "string"}
    }
  }
}
~~~

If the business decides `null` means **REMOVE** or **SET_NULL**, update the contract and test existing consumers; do not change semantics silently.

### 4.3. Minimum Metadata

| Metadata | Example | Purpose |
|---|---|---|
| **message_kind** | SNAPSHOT/PATCH | Determines meaning of missing |
| **schema_version** | order-json-v1 | Version of shape/required |
| **field_path** | labels, items, customer.contact.email | Applies to the right path |
| **presence_policy** | SNAPSHOT required, PATCH optional | Distinguishes non-transmission from violation |
| **null_policy** | SNAPSHOT FAIL, PATCH UNKNOWN | Prevents treating `null` as `[]` |
| **array_policy** | labels minItems=0, items minItems=1 | `[]` may PASS or FAIL |
| **item_policy** | labels string, items sku/qty | Validates elements, not just length |
| **source_final/cutoff** | PROVISIONAL/FINAL | Manages UNKNOWN |
| **publication_rule** | HOLD if material FAIL/UNKNOWN | Prevents wrong reports |
| **owner, snapshot, rule_version** | Audit metadata | Auditability |

Do not use a default "null/missing becomes `[]`" function across all JSON paths, because each field has its **own semantics**.


## 5. End-to-End Example: 12 JSON Messages

### 5.1. Sample Dataset Contract

Batch **B-JSON-01** has exactly **12 messages** per an independent manifest:

- **S01–S06:** SNAPSHOT; `labels` must be an array (`[]` allowed), `items` must have at least one item.
- **P07–P12:** PATCH; if `labels` is absent, **do not change** the existing list.
- PATCH `labels=null` goes to **UNKNOWN_NULL_PATCH_INTENT**, because the source has not approved clear vs. set-null.
- The `notes` field is optional; `notes=null` is accepted in the example and does not change `labels`.
- **S04 `source_final=false`**; all other messages are confirmed finalized.
- The audited data product requires **zero material FAILs or UNKNOWNs** before publishing.

### 5.2. Data for Each Message

| ID | Kind | `source_final` | Main Content | Verdict |
|---|---|---|---|---|
| **S01** | SNAPSHOT | true | `labels=["new","online"]`, `items=[{sku:"A",qty:1}]` | PASS |
| **S02** | SNAPSHOT | true | `labels=[]`, `items=[{sku:"B",qty:2}]` | PASS |
| **S03** | SNAPSHOT | true | `labels=null`, `items=[{sku:"C",qty:1}]` | **FAIL_NULL_LABELS** |
| **S04** | SNAPSHOT | **false** | `labels` missing, `items=[{sku:"D",qty:1}]` | **UNKNOWN_WAITING_LABELS** |
| **S05** | SNAPSHOT | true | `labels=["vip"]`, **`items=[]`** | **FAIL_EMPTY_ITEMS** |
| **S06** | SNAPSHOT | true | **`labels="vip"`**, `items=[{sku:"E",qty:1}]` | **FAIL_TYPE_LABELS** |
| **P07** | PATCH | true | `labels=[]` | PASS_CLEAR_LABELS |
| **P08** | PATCH | true | **`labels=null`** | **UNKNOWN_NULL_PATCH_INTENT** |
| **P09** | PATCH | true | `{}` | PASS_NO_CHANGE_LABELS |
| **P10** | PATCH | true | `labels=["priority"]` | PASS_REPLACE_LABELS |
| **P11** | PATCH | true | **`labels=42`** | **FAIL_TYPE_LABELS** |
| **P12** | PATCH | true | `notes=null`, `labels` missing | PASS_NO_CHANGE_LABELS |

JSON list in order from S01 to P12:

~~~json
{"labels":["new","online"],"items":[{"sku":"A","qty":1}]}
{"labels":[],"items":[{"sku":"B","qty":2}]}
{"labels":null,"items":[{"sku":"C","qty":1}]}
{"items":[{"sku":"D","qty":1}]}
{"labels":["vip"],"items":[]}
{"labels":"vip","items":[{"sku":"E","qty":1}]}
{"labels":[]}
{"labels":null}
{}
{"labels":["priority"]}
{"labels":42}
{"notes":null}
~~~

In operations, store **`message_id`, `kind`, `received_at`, `event_at`, `source`, `schema_version`, `source_final`, and `batch_id`** outside the JSON body. Do not fabricate `source_final` based on a hunch that "reading is done."

### 5.3. Profiling `labels` Before Business Assessment

| `labels` State | IDs | Message Count |
|---|---|---:|
| **MISSING** | S04, P09, P12 | **3** |
| **JSON_NULL** | S03, P08 | **2** |
| **EMPTY_ARRAY** | S02, P07 | **2** |
| **NONEMPTY_ARRAY** | S01, S05, P10 | **3** |
| **WRONG_TYPE_STRING** | S06 | **1** |
| **WRONG_TYPE_NUMBER** | P11 | **1** |
| **Total** | | **12** |

By pure JSON type: **3 missing, 2 null, 5 array, 1 string, 1 number**. Among the 5 arrays, there are **2 empty arrays** and **3 non-empty arrays**.

### 5.4. P/F/UNKNOWN Results

~~~text
PASS (6):
  S01 SNAPSHOT labels nonempty, valid items
  S02 SNAPSHOT labels [], valid items
  P07 PATCH labels [] (clear)
  P09 PATCH {} (no change)
  P10 PATCH labels ["priority"] (replace)
  P12 PATCH notes:null, labels absent (no change)

FAIL (4):
  S03 snapshot explicit null labels
  S05 snapshot empty items, minItems=1
  S06 snapshot labels is string
  P11 patch labels is number

UNKNOWN (2):
  S04 snapshot missing labels, source not FINAL
  P08 patch null without business intent
~~~

\[
D=PASS+FAIL+UNKNOWN=6+4+2=\mathbf{12}
\]

\[
\text{Strict pass}=\frac6{12}=\mathbf{50.00\%}
\]

\[
\text{Confirmed fail}=\frac4{12}=\mathbf{33.33\%}
\]

\[
\text{Unknown}=\frac2{12}=\mathbf{16.67\%}
\]

Across the 10 messages with conclusive PASS/FAIL verdicts alone, verified-only pass is **6/10=60%**. However, dropping the two UNKNOWNs from overall reporting obscures what has not been fully verified.

### 5.5. Complete Manifest Yet Batch Cannot Publish

~~~text
Expected raw messages       = 12
Observed raw messages       = 12
Physical row coverage       = 100%
PASS                        = 6
FAIL                        = 4
UNKNOWN                     = 2
Held                        = 6
Held rate                   = 50%
Primary batch verdict       = FAIL_RECORD_VALIDATION
Publication                 = BLOCKED
~~~

Because the data product requires complete reporting, the **six PASS records are only clean candidates**, not automatically published as 12 verified messages. Even when the source delivers all physical rows, JSON semantics may still be incomplete or contradictory.

### 5.6. Accidental Deletion of `labels` During Normalization

Initial state of order O7 has `labels=["vip","fragile"]`.

~~~text
PATCH P09 {}                         => keep both tags
PATCH P07 {"labels":[]}              => replace with []
PATCH P08 {"labels":null}            => HOLD, intent unclear
PATCH P10 {"labels":["priority"]}    => replace with ["priority"]
~~~

If code treats all of P07/P08/P09 as "empty array," it will **erase tags even when no update was requested**. If another system defines `null=clear`, document the **contract version** explicitly and test consumers before applying.


## 6. PostgreSQL JSONB: Checking Presence, Type, and Array Length

The statements use **PostgreSQL** with temporary tables/views; execute sequentially in the same session. Syntactically broken JSON must be retained in raw staging before casting to JSONB. Do not normalize missing/null properties into `[]` before profiling.

### 6.1. Loading the 12 JSON Documents

~~~sql
CREATE TEMP TABLE dq_nested_messages (
    message_id text PRIMARY KEY,
    batch_id text NOT NULL,
    message_kind text NOT NULL CHECK (
        message_kind IN ('SNAPSHOT', 'PATCH')
    ),
    source_final boolean NOT NULL,
    doc jsonb NOT NULL CHECK (
        jsonb_typeof(doc) = 'object'
    )
);

INSERT INTO dq_nested_messages (
    message_id, batch_id, message_kind, source_final, doc
)
VALUES
('S01','B-JSON-01','SNAPSHOT',true,
 '{"labels":["new","online"],"items":[{"sku":"A","qty":1}]}'::jsonb),
('S02','B-JSON-01','SNAPSHOT',true,
 '{"labels":[],"items":[{"sku":"B","qty":2}]}'::jsonb),
('S03','B-JSON-01','SNAPSHOT',true,
 '{"labels":null,"items":[{"sku":"C","qty":1}]}'::jsonb),
('S04','B-JSON-01','SNAPSHOT',false,
 '{"items":[{"sku":"D","qty":1}]}'::jsonb),
('S05','B-JSON-01','SNAPSHOT',true,
 '{"labels":["vip"],"items":[]}'::jsonb),
('S06','B-JSON-01','SNAPSHOT',true,
 '{"labels":"vip","items":[{"sku":"E","qty":1}]}'::jsonb),
('P07','B-JSON-01','PATCH',true,
 '{"labels":[]}'::jsonb),
('P08','B-JSON-01','PATCH',true,
 '{"labels":null}'::jsonb),
('P09','B-JSON-01','PATCH',true,
 '{}'::jsonb),
('P10','B-JSON-01','PATCH',true,
 '{"labels":["priority"]}'::jsonb),
('P11','B-JSON-01','PATCH',true,
 '{"labels":42}'::jsonb),
('P12','B-JSON-01','PATCH',true,
 '{"notes":null}'::jsonb);
~~~

**`source_final`** and the manifest must come from an independent source. Production requires a raw payload pointer, source snapshot ID, schema version, `received_at`, `event_at`, and data partitioning.

### 6.2. Key Existence Differs from JSON `null` Value

~~~sql
SELECT
    message_id,
    doc ? 'labels' AS labels_key_exists,
    jsonb_typeof(doc -> 'labels') AS labels_json_type,
    (doc -> 'labels') IS NULL AS arrow_is_sql_null,
    ((doc -> 'labels') = 'null'::jsonb) IS TRUE
        AS is_explicit_json_null,
    ((doc -> 'labels') = '[]'::jsonb) IS TRUE
        AS is_empty_json_array,
    doc ->> 'labels' AS labels_as_text
FROM dq_nested_messages
ORDER BY message_id;
~~~

Expected findings:

- **S04/P09/P12:** `labels_key_exists=false` and property extraction returns **SQL NULL**.
- **S03/P08:** `labels_key_exists=true` and `jsonb_typeof` returns the type-name string **`null`** (JSON null).
- **S02/P07:** `labels_key_exists=true`, JSON type=`array`, value `[]`.
- **S06:** string; **P11:** number.
- Text extraction via **`->>`** causes both missing and JSON `null` to become SQL NULL.

The **`?`** operator checks keys on the current object only; it does not automatically traverse nested paths.

### 6.3. Do Not Call `array_length` on Wrong-Type Values

~~~sql
SELECT
    message_id,
    CASE
        WHEN jsonb_typeof(doc -> 'labels') = 'array'
            THEN jsonb_array_length(doc -> 'labels')
        ELSE NULL
    END AS label_count_when_array
FROM dq_nested_messages
ORDER BY message_id;
~~~

Only **S02/P07** have `label_count=0`. S01=2; S05/P10=1. Other rows return SQL NULL because they are **not arrays**, which does not mean "array with zero elements." Calling `jsonb_array_length` directly on null/string/number can raise an error.

### 6.4. View Checking P/F/UNKNOWN by Message Kind

~~~sql
CREATE TEMP VIEW dq_nested_audit AS
WITH field_signals AS (
    SELECT
        message_id,
        batch_id,
        message_kind,
        source_final,
        doc,
        doc ? 'labels' AS has_labels,
        CASE
            WHEN doc ? 'labels'
                THEN jsonb_typeof(doc -> 'labels')
            ELSE 'missing'
        END AS labels_type,
        CASE
            WHEN jsonb_typeof(doc -> 'labels') = 'array'
                THEN jsonb_array_length(doc -> 'labels')
            ELSE NULL
        END AS labels_count,
        CASE
            WHEN doc ? 'items'
                THEN jsonb_typeof(doc -> 'items')
            ELSE 'missing'
        END AS items_type,
        CASE
            WHEN jsonb_typeof(doc -> 'items') = 'array'
                THEN jsonb_array_length(doc -> 'items')
            ELSE NULL
        END AS items_count
    FROM dq_nested_messages
),
classified AS (
    SELECT
        *,
        CASE
            WHEN message_kind = 'SNAPSHOT'
             AND labels_type = 'missing'
             AND source_final IS NOT TRUE
                THEN 'UNKNOWN_WAITING_LABELS'
            WHEN message_kind = 'SNAPSHOT'
             AND labels_type = 'missing'
                THEN 'FAIL_MISSING_LABELS'
            WHEN message_kind = 'SNAPSHOT'
             AND labels_type = 'null'
                THEN 'FAIL_NULL_LABELS'
            WHEN message_kind = 'SNAPSHOT'
             AND labels_type <> 'array'
                THEN 'FAIL_TYPE_LABELS'
            WHEN message_kind = 'SNAPSHOT'
             AND items_type <> 'array'
                THEN 'FAIL_ITEMS_TYPE'
            WHEN message_kind = 'SNAPSHOT'
             AND items_count = 0
                THEN 'FAIL_EMPTY_ITEMS'
            WHEN message_kind = 'SNAPSHOT'
             AND labels_count = 0
                THEN 'PASS_SNAPSHOT_EMPTY_LABELS'
            WHEN message_kind = 'SNAPSHOT'
                THEN 'PASS_SNAPSHOT_NONEMPTY_LABELS'
            WHEN message_kind = 'PATCH'
             AND labels_type = 'missing'
                THEN 'PASS_NO_CHANGE_LABELS'
            WHEN message_kind = 'PATCH'
             AND labels_type = 'null'
                THEN 'UNKNOWN_NULL_PATCH_INTENT'
            WHEN message_kind = 'PATCH'
             AND labels_type <> 'array'
                THEN 'FAIL_TYPE_LABELS'
            WHEN message_kind = 'PATCH'
             AND labels_count = 0
                THEN 'PASS_CLEAR_LABELS'
            ELSE 'PASS_REPLACE_LABELS'
        END AS reason_code
    FROM field_signals
)
SELECT
    message_id, batch_id, message_kind, source_final,
    has_labels, labels_type, labels_count,
    items_type, items_count, reason_code,
    CASE
        WHEN left(reason_code, 5) = 'PASS_' THEN 'PASS'
        WHEN left(reason_code, 5) = 'FAIL_' THEN 'FAIL'
        ELSE 'UNKNOWN'
    END AS row_verdict
FROM classified;
~~~

**`CASE` ordering is policy:** non-FINAL S04 stays UNKNOWN; SNAPSHOT explicit null S03 is FAIL; PATCH missing P09 is NO_CHANGE; PATCH explicit null P08 has unclear intent so UNKNOWN.

The code checks shape/length without yet iterating individual item sku/qty or duplicate tags, so production still requires JSON Schema, element validation, and multiple parallel reason codes.

### 6.5. Viewing Each Row with Reason

~~~sql
SELECT
    message_id, message_kind, source_final,
    has_labels, labels_type, labels_count,
    items_type, items_count,
    row_verdict, reason_code
FROM dq_nested_audit
ORDER BY message_id;
~~~

~~~text
S01: array, count=2, PASS_SNAPSHOT_NONEMPTY_LABELS
S02: array, count=0, PASS_SNAPSHOT_EMPTY_LABELS
S03: null, FAIL_NULL_LABELS
S04: missing, source_final=false, UNKNOWN_WAITING_LABELS
S05: items_count=0, FAIL_EMPTY_ITEMS
S06: string, FAIL_TYPE_LABELS
P07: array, count=0, PASS_CLEAR_LABELS
P08: null, UNKNOWN_NULL_PATCH_INTENT
P09: missing, PASS_NO_CHANGE_LABELS
P10: array, count=1, PASS_REPLACE_LABELS
P11: number, FAIL_TYPE_LABELS
P12: missing, notes=null, PASS_NO_CHANGE_LABELS
~~~

**P12 `notes=null` does not make `labels` null.** Check the exact field path rather than inferring an object's state from another child property.


### 6.6. Data Profiling by JSON Type and Array Length

~~~sql
SELECT
    labels_type,
    count(*) AS messages,
    count(*) FILTER (
        WHERE labels_type = 'array' AND labels_count = 0
    ) AS empty_arrays,
    count(*) FILTER (
        WHERE labels_type = 'array' AND labels_count > 0
    ) AS nonempty_arrays
FROM dq_nested_audit
GROUP BY labels_type
ORDER BY labels_type;
~~~

Expected:

~~~text
array    messages=5, empty_arrays=2, nonempty_arrays=3
missing  messages=3
null     messages=2
number   messages=1
string   messages=1
~~~

To measure arrays that truly have zero elements, **check `type=array` and `count=0`**. To measure the rate of producer-transmitted properties, use **`has_labels`** over the expected population.

### 6.7. Aggregating P/F/UNKNOWN by `message_kind`

~~~sql
SELECT
    message_kind,
    count(*) AS total_messages,
    count(*) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS passed,
    count(*) FILTER (
        WHERE row_verdict = 'FAIL'
    ) AS failed,
    count(*) FILTER (
        WHERE row_verdict = 'UNKNOWN'
    ) AS unknown
FROM dq_nested_audit
GROUP BY message_kind
ORDER BY message_kind;
~~~

~~~text
PATCH     total=6 PASS=4 FAIL=1 UNKNOWN=1
SNAPSHOT  total=6 PASS=2 FAIL=3 UNKNOWN=1
TOTAL     total=12 PASS=6 FAIL=4 UNKNOWN=2
~~~

~~~sql
SELECT
    count(*) AS observed_messages,
    count(*) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS pass_messages,
    count(*) FILTER (
        WHERE row_verdict = 'FAIL'
    ) AS fail_messages,
    count(*) FILTER (
        WHERE row_verdict = 'UNKNOWN'
    ) AS unknown_messages,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict <> 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS held_pct
FROM dq_nested_audit;
~~~

Expected **12/6/4/2**, **`strict_pass_pct=50.00`**, **`held_pct=50.00`**. All raw documents must be assigned a verdict; if `PASS+FAIL+UNKNOWN` does not equal the source count, rows may have been lost in a JOIN, unnest, or filter.

### 6.8. Checking Manifest and Blocking Whole-Batch Release

~~~sql
CREATE TEMP TABLE dq_nested_manifest (
    batch_id text PRIMARY KEY,
    expected_messages integer NOT NULL
        CHECK (expected_messages >= 0),
    schema_version text NOT NULL
);

INSERT INTO dq_nested_manifest
VALUES ('B-JSON-01', 12, 'order-json-v1');

CREATE TEMP VIEW dq_nested_batch_gate AS
WITH counts AS (
    SELECT
        batch_id,
        count(*) AS observed_messages,
        count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) AS pass_messages,
        count(*) FILTER (
            WHERE row_verdict = 'FAIL'
        ) AS fail_messages,
        count(*) FILTER (
            WHERE row_verdict = 'UNKNOWN'
        ) AS unknown_messages
    FROM dq_nested_audit
    GROUP BY batch_id
)
SELECT
    m.batch_id,
    m.expected_messages,
    coalesce(c.observed_messages, 0) AS observed_messages,
    coalesce(c.pass_messages, 0) AS pass_messages,
    coalesce(c.fail_messages, 0) AS fail_messages,
    coalesce(c.unknown_messages, 0) AS unknown_messages,
    CASE
        WHEN coalesce(c.observed_messages, 0)
             <> m.expected_messages
            THEN 'FAIL_MANIFEST_COUNT'
        WHEN coalesce(c.fail_messages, 0) > 0
            THEN 'FAIL_RECORD_VALIDATION'
        WHEN coalesce(c.unknown_messages, 0) > 0
            THEN 'HOLD_UNRESOLVED_UNKNOWN'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM dq_nested_manifest AS m
LEFT JOIN counts AS c
  ON c.batch_id = m.batch_id;
~~~

~~~sql
SELECT * FROM dq_nested_batch_gate;
~~~

~~~text
batch_id=B-JSON-01
expected_messages=12
observed_messages=12
pass_messages=6
fail_messages=4
unknown_messages=2
batch_verdict=FAIL_RECORD_VALIDATION
~~~

The gate has no authority to automatically "cure" 4 FAIL and 2 UNKNOWN. A primary batch verdict may be `FAIL_RECORD_VALIDATION`, yet the dashboard must still display **simultaneously the 2 UNKNOWNs** and the list of affected IDs. The manifest must come from an independent source; inferring `expected=observed` fails to catch messages lost before staging.

**Limitation:** in production, if every message ID is mandatory, you must also reconcile the **set of expected IDs** rather than only COUNT; one missing message and one duplicated message can leave COUNT unchanged.

### 6.9. Checking Each Item Without Letting Empty Arrays Disappear

~~~sql
SELECT
    m.message_id,
    item.ordinality AS item_position,
    item.value AS item_payload,
    jsonb_typeof(item.value) AS item_json_type,
    item.value ->> 'sku' AS sku_text,
    item.value ->> 'qty' AS qty_text
FROM dq_nested_messages AS m
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(m.doc -> 'items') = 'array'
            THEN m.doc -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS item(value, ordinality)
WHERE m.message_kind = 'SNAPSHOT'
ORDER BY m.message_id, item.ordinality;
~~~

With **S05 `items=[]`**, the unnest returns **0 rows**. If you only validate elements after unnesting, S05 **drops out of the evaluated set**, leading to a false PASS on completeness. You must check **parent array existence, type, and length** before or alongside checking individual items.

The item query above extracts `sku`/`qty` as text for profiling only. Production needs checks that each item is an object, `sku` is a valid string, `qty` is an integer >0, line identity is unique, and safe parsing occurs before casting.

### 6.10. Accessing Nested Paths While Distinguishing Parent Null/Missing

~~~sql
WITH examples(case_id, doc) AS (
    VALUES
    ('E1','{"customer":{"contact":{"email":"a@example.test"}}}'::jsonb),
    ('E2','{"customer":{"contact":{"email":null}}}'::jsonb),
    ('E3','{"customer":{"contact":{}}}'::jsonb),
    ('E4','{"customer":{}}'::jsonb),
    ('E5','{"customer":{"contact":null}}'::jsonb),
    ('E6','{}'::jsonb)
)
SELECT
    case_id,
    doc ? 'customer' AS customer_present,
    jsonb_typeof(doc -> 'customer') AS customer_type,
    CASE
        WHEN jsonb_typeof(doc -> 'customer') = 'object'
            THEN (doc -> 'customer') ? 'contact'
        ELSE false
    END AS contact_present,
    jsonb_typeof(
        doc #> '{customer,contact}'
    ) AS contact_type,
    CASE
        WHEN jsonb_typeof(
            doc #> '{customer,contact}'
        ) = 'object'
            THEN (doc #> '{customer,contact}') ? 'email'
        ELSE false
    END AS email_present,
    jsonb_typeof(
        doc #> '{customer,contact,email}'
    ) AS email_type,
    doc #>> '{customer,contact,email}' AS email_text
FROM examples
ORDER BY case_id;
~~~

Only **E2** has an explicit JSON `null` leaf `email`. **E3** is missing `email` inside the `contact` object; E4 is missing `contact`; E5 has `contact` explicit `null`; E6 is missing `customer`. Looking only at SQL `NULL` `email_text` conflates these errors. In production, a wrong-type parent needs its own reason: **FAIL_PARENT_TYPE**, not just `UNKNOWN_MISSING_EMAIL`.

### 6.11. COALESCE and Stripping JSON Null Can Break Semantics

~~~sql
SELECT
    message_id,
    doc -> 'labels' AS raw_labels,
    coalesce(
        doc -> 'labels',
        '[]'::jsonb
    ) AS default_missing_to_empty
FROM dq_nested_messages
WHERE message_id IN ('S02','S03','S04');
~~~

- **S04 missing**: key lookup yields SQL NULL; `COALESCE` turns it into `[]`.
- **S03 JSON null**: JSONB `null` **is not SQL NULL**, so `COALESCE` does not turn it into `[]`.
- **S02 `[]`**: already `[]`.

Using text extraction **`->>`** followed by `COALESCE` merges **missing and JSON null**, because both produce SQL NULL. Also be cautious with **`jsonb_strip_nulls`**: it strips explicit null object properties, turning **JSON_NULL** into **MISSING** before profiling.

**Store raw first, check presence/type/intent, and perform versioned normalization only after data owner approval.**


## 7. Hierarchical Data Updates Must Not Lose Information

### 7.1. Distinguishing Patch Intent from Final Value

When a valid PATCH enters the stream, validation **not only decides whether the row has the right type**, it must also identify the **action**:

| PATCH `labels` Data | Observed Signal | Example Action |
|---|---|---|
| No `labels` | MISSING | **NO_CHANGE** |
| `labels=[]` | EMPTY_ARRAY | **CLEAR** |
| `labels=["priority"]` | NONEMPTY_ARRAY | **REPLACE** |
| `labels=null` | JSON_NULL | **HOLD_UNKNOWN_INTENT**, leave state untouched |
| `labels=42` | WRONG_TYPE | **REJECT_TYPE**, leave state untouched |

This must execute **after verifying authorization, source identity, entity version, and event ordering**. A shape-valid `PATCH labels=[]` that is stale must not overwrite a newer list.

### 7.2. Illustrative SQL Applying PATCH to a Current Document

Given state:

~~~json
{"order_id":"O7","labels":["vip","fragile"]}
~~~

A safe list update must check **key existence and `type=array`**. Logic-testing example, not to be run with side effects on production:

~~~sql
WITH input AS (
    SELECT
        '{"order_id":"O7","labels":["vip","fragile"]}'::jsonb
            AS previous_doc,
        '{"labels":[]}'::jsonb AS patch_doc
)
SELECT
    CASE
        WHEN NOT (patch_doc ? 'labels')
            THEN previous_doc
        WHEN jsonb_typeof(patch_doc -> 'labels') = 'array'
            THEN jsonb_set(
                previous_doc,
                '{labels}',
                patch_doc -> 'labels',
                true
            )
        ELSE previous_doc
    END AS candidate_after_patch,
    CASE
        WHEN NOT (patch_doc ? 'labels')
            THEN 'NO_CHANGE'
        WHEN jsonb_typeof(patch_doc -> 'labels') = 'null'
            THEN 'HOLD_UNKNOWN_NULL_INTENT'
        WHEN jsonb_typeof(patch_doc -> 'labels') <> 'array'
            THEN 'REJECT_WRONG_TYPE'
        WHEN jsonb_array_length(patch_doc -> 'labels') = 0
            THEN 'CLEAR'
        ELSE 'REPLACE'
    END AS patch_action
FROM input;
~~~

The `labels=[]` input produces **candidate `labels=[]`**, `action=CLEAR`. If `patch_doc` is **`{}`**, the `NO_CHANGE` branch keeps the old list. If `patch_doc` is **`{"labels":null}`**, the HOLD branch keeps the old state, **with no authority to publish** until business intent is verified.

**Note:** the expression above is a **diagnostic calculation**, not a concurrency-safe update mechanism. Applying to real tables requires **version checks, idempotency, transactions, and appropriate locking**, not unguarded read-modify-write subject to race conditions.

### 7.3. PATCH Without `labels` but with Other Fields

~~~json
{"notes":null}
~~~

This is case **P12**. It may update **`notes`** under its own rule while **leaving `labels` unchanged**. If an application uses a DTO whose `labels` defaults to an empty list and writes the entire DTO to the database, it can accidentally clear `labels` even though the original JSON never contained the key.

Therefore, PATCH DTOs should use a **presence-aware** model, or retain the JSON tree/set of transmitted fields during processing. A standard Java property bound to **`null`** cannot reliably distinguish "omitted" from "sent JSON null."

### 7.4. Which PATCH Protocol Applies?

Distinguish between:

- **Custom partial update** in this lesson: `labels` missing=NO_CHANGE; `null`=UNKNOWN; array `[]` is CLEAR.
- **JSON Merge Patch** if that standard is chosen: JSON `null` is typically a signal to **remove the property**; completely different from the illustrative policy.
- **JSON Patch** uses an array of operations such as add/replace/remove, not an object holding updated fields.
- **Full replace/PUT** usually replaces the entire representation per contract, so omitted fields may be deleted or reported missing.

Before processing, explicitly record **message kind + protocol + version**. Do not use the same parser and defaulting logic for all four operation types.

## 8. Java 17 + Jackson: Preserving Missing, Null, and `[]`

### 8.1. Why Use a JSON Library?

Standard Java 17 **does not provide a general-purpose JSON tree parser in its standard library**. The example chooses **Jackson Databind**, a library commonly used in Java services, to inspect actual JSON via **`JsonNode`** and **`ObjectNode`**.

Illustrative Maven dependency:

~~~xml
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.2</version>
</dependency>
~~~

The version is simply a concrete version to reproduce the snippet; in real projects use a version aligned with your dependency/BOM and current security policy. The example is **Java 17 with Jackson**, not a JDK-only program.

### 8.2. Java Program Evaluating the 12 Messages

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;

public final class NestedJsonPresenceInspector {
    enum Kind { SNAPSHOT, PATCH }

    enum FieldState {
        MISSING,
        JSON_NULL,
        ARRAY_EMPTY,
        ARRAY_NONEMPTY,
        WRONG_TYPE
    }

    enum Verdict { PASS, FAIL, UNKNOWN }

    enum PatchAction {
        NO_CHANGE, CLEAR, REPLACE, HOLD_UNKNOWN_INTENT, REJECT_TYPE
    }

    record Message(
        String id,
        Kind kind,
        boolean sourceFinal,
        String json
    ) {}

    record Audit(
        String id,
        Kind kind,
        FieldState labels,
        FieldState items,
        Verdict verdict,
        String reason
    ) {}

    static FieldState fieldState(JsonNode object, String name) {
        JsonNode value = object.get(name);

        // JsonNode.get returns Java null if the key is ABSENT.
        // This is not Jackson's NullNode for JSON null.
        if (value == null) {
            return FieldState.MISSING;
        }
        if (value.isNull()) {
            return FieldState.JSON_NULL;
        }
        if (!value.isArray()) {
            return FieldState.WRONG_TYPE;
        }
        return value.size() == 0
            ? FieldState.ARRAY_EMPTY
            : FieldState.ARRAY_NONEMPTY;
    }

    static Audit result(
            Message m, FieldState labels,
            FieldState items, Verdict verdict,
            String reason) {
        return new Audit(
            m.id(), m.kind(), labels, items, verdict, reason);
    }

    static Audit assess(Message m, ObjectMapper mapper)
            throws Exception {
        JsonNode doc = mapper.readTree(m.json());
        if (doc == null || !doc.isObject()) {
            throw new IllegalArgumentException(
                "Not a JSON object: " + m.id());
        }

        FieldState labels = fieldState(doc, "labels");
        FieldState items = fieldState(doc, "items");

        if (m.kind() == Kind.SNAPSHOT) {
            if (labels == FieldState.MISSING) {
                return result(
                    m, labels, items,
                    m.sourceFinal()
                        ? Verdict.FAIL : Verdict.UNKNOWN,
                    m.sourceFinal()
                        ? "FAIL_MISSING_LABELS"
                        : "UNKNOWN_WAITING_LABELS"
                );
            }
            if (labels == FieldState.JSON_NULL) {
                return result(m, labels, items, Verdict.FAIL,
                    "FAIL_NULL_LABELS");
            }
            if (labels == FieldState.WRONG_TYPE) {
                return result(m, labels, items, Verdict.FAIL,
                    "FAIL_TYPE_LABELS");
            }
            if (items != FieldState.ARRAY_EMPTY
                    && items != FieldState.ARRAY_NONEMPTY) {
                return result(m, labels, items, Verdict.FAIL,
                    "FAIL_ITEMS_TYPE");
            }
            if (items == FieldState.ARRAY_EMPTY) {
                return result(m, labels, items, Verdict.FAIL,
                    "FAIL_EMPTY_ITEMS");
            }

            return result(m, labels, items, Verdict.PASS,
                labels == FieldState.ARRAY_EMPTY
                    ? "PASS_SNAPSHOT_EMPTY_LABELS"
                    : "PASS_SNAPSHOT_NONEMPTY_LABELS");
        }

        // Kind PATCH: missing means NO_CHANGE.
        if (labels == FieldState.MISSING) {
            return result(m, labels, items, Verdict.PASS,
                "PASS_NO_CHANGE_LABELS");
        }
        if (labels == FieldState.JSON_NULL) {
            return result(m, labels, items, Verdict.UNKNOWN,
                "UNKNOWN_NULL_PATCH_INTENT");
        }
        if (labels == FieldState.WRONG_TYPE) {
            return result(m, labels, items, Verdict.FAIL,
                "FAIL_TYPE_LABELS");
        }
        if (labels == FieldState.ARRAY_EMPTY) {
            return result(m, labels, items, Verdict.PASS,
                "PASS_CLEAR_LABELS");
        }
        return result(m, labels, items, Verdict.PASS,
            "PASS_REPLACE_LABELS");
    }

    static PatchAction applyLabelPatch(
            ObjectNode current, JsonNode patch) {
        if (patch == null || !patch.isObject()) {
            throw new IllegalArgumentException(
                "Patch must be JSON object");
        }
        JsonNode next = patch.get("labels");

        // Key absent, so do not delete old labels.
        if (next == null) {
            return PatchAction.NO_CHANGE;
        }
        if (next.isNull()) {
            return PatchAction.HOLD_UNKNOWN_INTENT;
        }
        if (!next.isArray()) {
            return PatchAction.REJECT_TYPE;
        }

        // Use a copy of the validated JSON tree.
        current.set("labels", next.deepCopy());
        return next.size() == 0
            ? PatchAction.CLEAR
            : PatchAction.REPLACE;
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        List<Message> messages = List.of(
            new Message("S01", Kind.SNAPSHOT, true,
                "{\"labels\":[\"new\",\"online\"],"
              + "\"items\":[{\"sku\":\"A\",\"qty\":1}]}"),
            new Message("S02", Kind.SNAPSHOT, true,
                "{\"labels\":[],"
              + "\"items\":[{\"sku\":\"B\",\"qty\":2}]}"),
            new Message("S03", Kind.SNAPSHOT, true,
                "{\"labels\":null,"
              + "\"items\":[{\"sku\":\"C\",\"qty\":1}]}"),
            new Message("S04", Kind.SNAPSHOT, false,
                "{\"items\":[{\"sku\":\"D\",\"qty\":1}]}"),
            new Message("S05", Kind.SNAPSHOT, true,
                "{\"labels\":[\"vip\"],\"items\":[]}"),
            new Message("S06", Kind.SNAPSHOT, true,
                "{\"labels\":\"vip\","
              + "\"items\":[{\"sku\":\"E\",\"qty\":1}]}"),
            new Message("P07", Kind.PATCH, true,
                "{\"labels\":[]}"),
            new Message("P08", Kind.PATCH, true,
                "{\"labels\":null}"),
            new Message("P09", Kind.PATCH, true, "{}"),
            new Message("P10", Kind.PATCH, true,
                "{\"labels\":[\"priority\"]}"),
            new Message("P11", Kind.PATCH, true,
                "{\"labels\":42}"),
            new Message("P12", Kind.PATCH, true,
                "{\"notes\":null}")
        );

        Map<Verdict, Integer> counts =
            new EnumMap<>(Verdict.class);
        for (Verdict v : Verdict.values()) {
            counts.put(v, 0);
        }

        int missing = 0, jsonNull = 0;
        int emptyArray = 0, nonemptyArray = 0;
        int wrongType = 0;

        for (Message m : messages) {
            Audit a = assess(m, mapper);
            counts.merge(a.verdict(), 1, Integer::sum);

            switch (a.labels()) {
                case MISSING -> missing++;
                case JSON_NULL -> jsonNull++;
                case ARRAY_EMPTY -> emptyArray++;
                case ARRAY_NONEMPTY -> nonemptyArray++;
                case WRONG_TYPE -> wrongType++;
            }

            System.out.printf(
                "%s %s labels=%s items=%s verdict=%s reason=%s%n",
                a.id(), a.kind(), a.labels(), a.items(),
                a.verdict(), a.reason());
        }

        check(counts.get(Verdict.PASS) == 6, "PASS");
        check(counts.get(Verdict.FAIL) == 4, "FAIL");
        check(counts.get(Verdict.UNKNOWN) == 2, "UNKNOWN");

        check(missing == 3, "MISSING");
        check(jsonNull == 2, "JSON_NULL");
        check(emptyArray == 2, "ARRAY_EMPTY");
        check(nonemptyArray == 3, "ARRAY_NONEMPTY");
        check(wrongType == 2, "WRONG_TYPE");

        // Reproduce PATCH onto an existing state.
        ObjectNode current = (ObjectNode) mapper.readTree(
            "{\"order_id\":\"O7\","
          + "\"labels\":[\"vip\",\"fragile\"]}");

        PatchAction action = applyLabelPatch(
            current, mapper.readTree("{}"));
        check(action == PatchAction.NO_CHANGE, "P09 action");
        check(current.path("labels").size() == 2,
            "Missing must not clear labels");

        action = applyLabelPatch(
            current, mapper.readTree("{\"labels\":null}"));
        check(action == PatchAction.HOLD_UNKNOWN_INTENT,
            "P08 action");
        check(current.path("labels").size() == 2,
            "JSON null must not silently clear labels");

        action = applyLabelPatch(
            current, mapper.readTree("{\"labels\":[]}"));
        check(action == PatchAction.CLEAR, "P07 action");
        check(current.path("labels").isArray()
                && current.path("labels").size() == 0,
            "Empty array must clear labels");

        action = applyLabelPatch(
            current,
            mapper.readTree("{\"labels\":[\"priority\"]}"));
        check(action == PatchAction.REPLACE, "P10 action");
        check(current.path("labels").size() == 1
                && current.path("labels").get(0)
                    .asText().equals("priority"),
            "Nonempty array must replace labels");

        action = applyLabelPatch(
            current, mapper.readTree("{\"notes\":null}"));
        check(action == PatchAction.NO_CHANGE, "P12 action");
        check(current.path("labels").size() == 1,
            "Unrelated notes must not update labels");

        System.out.printf(
            "PASS=%d FAIL=%d UNKNOWN=%d%n",
            counts.get(Verdict.PASS),
            counts.get(Verdict.FAIL),
            counts.get(Verdict.UNKNOWN));
        System.out.printf(
            "MISSING=%d NULL=%d EMPTY=%d NONEMPTY=%d WRONG=%d%n",
            missing, jsonNull, emptyArray, nonemptyArray, wrongType);
        System.out.println("BATCH_VERDICT=FAIL_RECORD_VALIDATION");
        System.out.println("PUBLISH_BLOCKED");
    }
}
~~~

### 8.3. Expected Final Output

~~~text
S01 SNAPSHOT labels=ARRAY_NONEMPTY items=ARRAY_NONEMPTY verdict=PASS
S02 SNAPSHOT labels=ARRAY_EMPTY items=ARRAY_NONEMPTY verdict=PASS
S03 SNAPSHOT labels=JSON_NULL items=ARRAY_NONEMPTY verdict=FAIL
S04 SNAPSHOT labels=MISSING items=ARRAY_NONEMPTY verdict=UNKNOWN
S05 SNAPSHOT labels=ARRAY_NONEMPTY items=ARRAY_EMPTY verdict=FAIL
S06 SNAPSHOT labels=WRONG_TYPE items=ARRAY_NONEMPTY verdict=FAIL
P07 PATCH labels=ARRAY_EMPTY items=MISSING verdict=PASS
P08 PATCH labels=JSON_NULL items=MISSING verdict=UNKNOWN
P09 PATCH labels=MISSING items=MISSING verdict=PASS
P10 PATCH labels=ARRAY_NONEMPTY items=MISSING verdict=PASS
P11 PATCH labels=WRONG_TYPE items=MISSING verdict=FAIL
P12 PATCH labels=MISSING items=MISSING verdict=PASS

PASS=6 FAIL=4 UNKNOWN=2
MISSING=3 NULL=2 EMPTY=2 NONEMPTY=3 WRONG=2
BATCH_VERDICT=FAIL_RECORD_VALIDATION
PUBLISH_BLOCKED
~~~

Each line actually also prints the reason code. The illustrative code intentionally **does not publish** and does not update a source database.

### 8.4. Pitfalls When Binding JSON to Java DTOs

- **Java `null`** on a normal field can result from either **an absent key** or **JSON `null`**; a presence-aware model is required.
- **`get(field)`** on `JsonNode` returns Java `null` if the property is missing; Jackson **`NullNode`** represents JSON `null`.
- **`path(field)`** returns `MissingNode` when absent; however, calling **`asText(default)`**, **`asInt(0)`**, or `convertValue` too early erases the distinction.
- **`has(field)`** reports the property as present even when it is JSON `null`; **`hasNonNull(field)`** excludes `null` yet still cannot distinguish `null` from missing using a single boolean.
- **`isArray()` and `size()`** distinguish `[]` from null/missing; do not use `size()=0` alone because non-array nodes can also return `size=0`.
- **Java's `List.of()` and `Map.of()` forbid `null` elements**; do not arbitrarily turn JSON `null` into a list containing `null`.
- **`ObjectMapper.readTree()` can accept valid JSON that is not an object**; always verify root type before checking properties.
- **Duplicate keys inside the same JSON object** require a policy at the raw parser: for example, a document containing `labels` twice might have the parser keep only the last value and lose evidence. Configure strict duplicate-key detection at ingest if forbidden by the contract.
- **Schema evolution:** when renaming fields or changing an object into an array, use schema/rule versioning and tested migrations rather than marking all new rows PASS via a default `[]`.
- **Identical schema shape does not mean identical semantics:** whether PATCH `null` is UNKNOWN or CLEAR must be defined by the data owner, not decided by Jackson.

The Java code checks **presence/type/array length** consistently with SQL; inspecting individual labels/items and blocking invalid payloads requires additional validators per JSON Schema and business rules before applying real PATCHes.


## 9. Controlling Hierarchical Data Quality in Pipelines

### 9.1. Safe Path from Raw to Published Output

~~~mermaid
flowchart TD
    A["Receive raw JSON + envelope/manifest"] --> B{"Valid JSON parse and root type?"}
    B -->|No| X["FAIL_INVALID_JSON / quarantine raw"]
    B -->|Yes| C["Store raw, schema version, source maturity"]
    C --> D["Check presence and type per JSON path"]
    D --> E["Check minItems, element rules, domain"]
    E --> F{"PASS / FAIL / UNKNOWN?"}
    F -->|PASS| G["Clean candidate / patch intent"]
    F -->|FAIL| H["Quarantine + reason codes"]
    F -->|UNKNOWN| I["Pending source/policy review"]
    G --> J["Batch gate: manifest, quality, reconciliation"]
    H --> J
    I --> J
    J --> K{"All publication conditions met?"}
    K -->|Yes| L["Atomic publish"]
    K -->|No| M["BLOCKED + correction + replay"]
    M --> C
~~~

**Raw, clean candidate, and published output** are three distinct states. For batch B-JSON-01, six PASS rows sit in staging but are **not six published rows** when the contract requires the full batch.

### 9.2. Storing Reason Codes per Field Path

A single record can have multiple simultaneous issues:

~~~json
{
  "labels": [null, "vip", "vip"],
  "items": [
    {"sku": "", "qty": 0}
  ],
  "customer": {
    "contact": null
  }
}
~~~

Rules to separate:

| JSON path | Rule | Possible Result |
|---|---|---|
| `labels` | `type=array` | PASS_TYPE |
| `labels[0]` | item must be nonempty string | FAIL_NULL_ARRAY_ITEM |
| `labels[*]` | uniqueness if required by contract | FAIL_DUPLICATE_LABEL |
| `items` | `minItems=1` | PASS_MIN_ITEMS |
| `items[0].sku` | nonempty string | FAIL_SKU_EMPTY |
| `items[0].qty` | integer ≥1 | FAIL_QTY_RANGE |
| `customer.contact` | parent object if required | FAIL_CONTACT_PARENT_NULL |

Storing only a generic "invalid JSON" reason makes it impossible to know whether to fix **formatting, missing data, null, an array element, or a business value**. The system should retain a **list of reason codes**, severity, field path, and source evidence per row, alongside one primary verdict for reporting.

### 9.3. Classifying Error Levels by Blast Radius

- **One-field FAIL:** a negative `items.qty` or wrong-type `labels`; typically quarantine the row if grain/snapshot remains identifiable.
- **UNKNOWN field:** source not yet finalized or PATCH `null` intent unclear; hold the row pending verification.
- **Parent object wrong type:** can render many child paths unreadable; separate root cause from downstream symptoms.
- **Schema drift:** producer switches `labels` array to an object across the whole stream; requires a circuit breaker/contract rollback.
- **Batch completeness failure:** manifest is missing partitions or required child arrays are missing across many records; may require holding the entire batch.
- **Parser/framing failure:** cannot identify document boundaries; must halt the file or partition.
- **Business reconciliation failure:** `items` array has valid types yet total quantity/amount fails source reconciliation; still must not be published.

**One type-valid field does not prove the entire object is valid.** Conversely, an omitted optional field may be completely valid for a PATCH and must not automatically become a batch-level error.

## 10. Metrics and Denominators to Monitor

### 10.1. Different Metrics Answer Different Questions

| Metric | Numerator / Denominator | Meaning |
|---|---|---|
| **FIELD_PRESENCE_RATE** | Docs with property / eligible docs | Whether the producer sent the field |
| **JSON_NULL_RATE** | Docs with property=JSON null / eligible docs | Frequency of explicit `null` |
| **EMPTY_ARRAY_RATE** | Docs with array length=0 / eligible docs | Frequency of explicitly sent empty lists |
| **NONEMPTY_ARRAY_RATE** | Docs with array length>0 / eligible docs | Properly typed elements present |
| **WRONG_TYPE_RATE** | Docs with wrong-type property / eligible docs | Schema shape violation |
| **ARRAY_ITEM_INVALID_RATE** | Items failing domain/type / observed items | Per-element quality |
| **REQUIRED_FIELD_MISSING_RATE** | Required missing in snapshot / expected snapshots | Contract completeness |
| **UNKNOWN_SOURCE_RATE** | Docs awaiting source/rule / expected docs | Level of inconclusiveness |
| **STRICT_RECORD_PASS_RATE** | PASS / all scoped messages | Composite record-level quality |
| **CONFIRMED_FAIL_RATE** | FAIL / scoped messages | Verified errors |
| **MANIFEST_COVERAGE** | Received raw messages / expected messages | Physical completeness |
| **BATCH_RELEASE_RATE** | Batches passing gate / expected batches | Publishability |
| **QUARANTINE_BACKLOG** | Unresolved FAIL/UNKNOWN rows | Operational debt |
| **QUARANTINE_AGE_P95** | P95 age of unresolved records | SLA |
| **SCHEMA_VERSION_DRIFT_RATE** | Docs failing contract version / observed docs | Detects producer schema changes |

Do not compute **JSON_NULL_RATE** over rows already filtered to field-present and compare it directly against `FIELD_PRESENCE_RATE` over all raw rows unless you state the **denominator** of each rate. Record **conditional null among present** separately if needed:

\[
P(\mathrm{JSON\ null}\mid\mathrm{present})
=\frac{\mathrm{null\ count}}{\mathrm{present\ count}}
\]

In the sample set: `null count=2`, `present count=9`, so **2/9 ≈ 22.22%**. The null rate across all 12 messages is **2/12 ≈ 16.67%**. The two numbers differ because the denominators differ, not due to miscalculation.

### 10.2. Do Not Treat UNKNOWN as PASS or Drop It from Coverage

In the fixture:

~~~text
Expected/observed messages = 12/12
PASS                       = 6
FAIL                       = 4
UNKNOWN                    = 2

Strict pass                = 6/12 = 50.00%
Confirmed fail             = 4/12 = 33.33%
Unknown                    = 2/12 = 16.67%
Held (FAIL + UNKNOWN)      = 6/12 = 50.00%
Verified-only pass         = 6/10 = 60.00%

labels missing             = 3
labels JSON null           = 2
labels []                  = 2
labels nonempty []         = 3
labels wrong type          = 2

Publication                = BLOCKED
~~~

Two missing states in PATCH **P09/P12** are accepted, whereas missing in SNAPSHOT **S04** is inconclusive. Hence **`MISSING_RATE` is not automatically `FAIL_RATE`**.

If the manifest expects 12 yet only 11 arrive, even if all 11 have valid `labels` arrays, report **manifest coverage=11/12**; do not quietly change `expected=11` to inflate PASS.

### 10.3. Grouping by Path, Message Kind, and Version

A 10% null rate in **PATCH `labels`** and 10% in **SNAPSHOT `items`** have very different impacts. Dashboards should slice by:

- **`source_system/tenant/producer_version`**;
- **`message_kind`** (SNAPSHOT/PATCH/MERGE);
- **`schema_version`, `rule_version`, JSON path**;
- **source maturity FINAL/PROVISIONAL**;
- **event-time date and received-time date**;
- **business status** (PAID, DRAFT, CANCELLED);
- **partition/region/category**;
- **reason code and downstream consumer**.

A new serializer suddenly shifting **`[]` → `null`** can spike `JSON_NULL_RATE` and drop `EMPTY_ARRAY_RATE` after a deploy. This is a **contract drift signal**, not evidence that customer behavior changed.

### 10.4. Evaluation History Must Preserve Causes

~~~text
evaluation_run_id
batch_id / source_snapshot_id / source_manifest_id
message_id / entity_id / event_id / message_kind
schema_version / rule_version / contract_version
json_path / has_property / json_type / array_count
item_invalid_count / reason_codes / severity
source_final / source_watermark / evaluated_at / as_of
row_verdict / primary_reason / unknown_reason
expected_messages / observed_messages
pass_count / fail_count / unknown_count
batch_gate / publication_state
quarantine_reference / owner / next_retry_at
correction_version / replay_run_id / supersedes_run_id
~~~

A subsequent run after source finalization may transition S04 from **UNKNOWN_WAITING_LABELS** to **FAIL_MISSING_LABELS** or PASS if the source supplies `labels`. **Never silently overwrite old run history**; create a new run with explicit snapshot, `as_of`, and revision.

## 11. Common Incidents and Remediation Runbooks

### 11.1. Dangerous "Convenient Normalization" Mistakes

| Practice | Data Altered | Consequence |
|---|---|---|
| Default missing to `[]` | PATCH `{}` interpreted as clear | **Loss of existing data** |
| Default `null` to `[]` | PATCH `null` of unclear intent cleared | **Turns UNKNOWN into action** |
| `jsonb_strip_nulls` before audit | Explicit `null` turned into missing | **Loss of source evidence** |
| Text extraction followed by `COALESCE` | Missing/null both become default | Cannot distinguish errors |
| Directly unnesting array and checking only child rows | Parent `[]` yields 0 rows | **Hides empty required array error** |
| Using `size=0` on any `JsonNode` | Object/missing/nonarray can return 0 | **False `PASS_EMPTY`** |
| Deserializing JSON into DTO with default `List.empty` | Cannot tell if field was transmitted | **Accidental deletion on PATCH** |
| Checking `required` without `minItems` | `items=[]` treated as valid | Violates business rule |
| Checking length without checking elements | `[null]` treated as having 1 valid item | Validity/accuracy failure |
| Overwriting schema version | Cannot reproduce old logic | Audit/backfill errors |

### 11.2. Runbook for S04 Missing `labels` When Source Is Not FINAL

1. Record **`message_id`, source, schema version, raw payload**, and verdict `UNKNOWN_WAITING_LABELS`.
2. Check **watermark/manifest, expected source partitions, event time, and SLA**.
3. Do not substitute `labels` with `[]`.
4. Once source is complete, re-evaluate the snapshot: if `labels` arrives as a valid array, transition to PASS in a new run.
5. If the source is FINAL and `labels` is still missing, transition to **FAIL_MISSING_LABELS** and assign to the source owner.
6. Re-evaluate the batch gate and impacted consumers.
7. Store **revision, reason, verifier, and timestamp**.

### 11.3. Runbook for P08 Explicit `null` When PATCH Is Unapproved

1. Confirm the payload genuinely contains **key `labels` with JSON `null`**, rather than a missing field after serialization.
2. Check protocol: custom PATCH vs. JSON Merge Patch, contract version, and source owner.
3. If a new contract defines `null=remove`, update the versioned rule and deploy compatible consumers.
4. If `null` indicates unknown, keep pending; do not route to automatic clear tools.
5. If `null` violates the finalized contract, classify as `FAIL_NULL_PATCH_LABELS` and request a source correction.
6. **Do not alter old state** without an approved action.
7. Replay idempotently by message ID/version; verify impacts in both the database and downstream.

### 11.4. Runbook for Mass Data-Type Shifts

If after a deployment 80% of SNAPSHOTs change `labels` from `[]` to `null` or string:

- Group the incident by **`producer_version/schema_version`**, rather than opening individual tickets per record.
- Compare pre-/post-deploy raw payloads, serializer configs, and schema registry.
- Prevent automatic fallback to `[]` without an explicit policy.
- If the data product requires a strict `labels` array, **block publication** of the affected slice.
- Roll back the mapping/serializer or coordinate an approved contract migration.
- Revalidate from the raw snapshot, verifying manifest and all affected paths.
- Issue revisions/backfills if consumers already ingested bad data.

### 11.5. Replay and Immutable Source Data

A PATCH may be redelivered or replayed after correction. Never apply the same **clear** or **replace** command onto a wrong-version state if ordering changed. Required:

- Stable **event/message ID** and idempotency key.
- **Entity version/sequence** to guard against out-of-order updates.
- Retain original raw and correction events without overwriting the original source.
- Apply transformations inside a transaction/atomic publication.
- When replaying a full period, **rebuild an isolated projection and atomic-swap** rather than accumulating deltas.
- Tag P/F/UNKNOWN results with **`rule_version` and `source_snapshot`**.

Even though CLEAR is an idempotent value operation, re-emitting notifications/audits or creating new revisions can cause side effects; idempotency is still mandatory.

### 11.6. Privacy and Storage Limits

Hierarchical JSON can hold emails, addresses, phone numbers, or transaction details. Keep raw data in an access-controlled zone, mask PII in logs, use **raw pointer/hash/version** in alerts, and follow retention/erasure policies. Do not expose an entire nested customer object on a dashboard just to describe a `labels` error.


## 12. Practice Exercises

### Exercise 1 — Identifying the Five States

Classify `labels` in the five following documents: **`{}`**, **`{"labels":null}`**, **`{"labels":[]}`**, **`{"labels":["vip"]}`**, and **`{"labels":"vip"}`**. Identify which cases definitely contain the key and which case genuinely contains a 0-element array.

### Exercise 2 — Array Containing `null`

Compare **`labels=[]`** with **`labels=[null]`**. If the contract requires `labels` to be an array of nonempty strings, which case can PASS? Why is checking `length > 0` insufficient?

### Exercise 3 — Missing in SNAPSHOT Before and After FINAL

A snapshot requires `labels=array`, yet the `labels` key is absent. While the manifest is not FINAL, which verdict is appropriate? After the source becomes FINAL and `labels` is still missing, what should it change to? May you modify the old run history?

### Exercise 4 — PATCH Omitting a Property

Current state is `labels=["vip","fragile"]`. A consumer receives `PATCH {}`. If it binds to a DTO defaulting `labels=[]` and persists the whole DTO to the database, what can go wrong? What is the proper check?

### Exercise 5 — PATCH `null` vs. `[]`

Starting from `labels=["vip"]`, state the illustrative actions for `PATCH {"labels":null}` and `PATCH {"labels":[]}`. Should they be treated as the same clear command?

### Exercise 6 — Two Empty Arrays, Two Different Verdicts

Why does S02 have `labels=[]` and non-empty `items` and PASS, whereas S05 has `items=[]` and valid `labels` and FAILS? Does the difference lie in the JSON type or the data contract?

### Exercise 7 — Counting P/F/UNKNOWN

Compute from the 12-message set: counts of PASS, FAIL, UNKNOWN; strict pass rate; confirmed fail rate; unknown rate; held rate; verified-only pass rate. Why must you not use the 10 conclusive messages as the denominator for the entire batch?

### Exercise 8 — Presence Rate and Null Rate

Across 12 messages, `labels` missing=3, explicit null=2, empty array=2, nonempty array=3, and wrong type=2. Compute **presence rate**, **overall null rate**, **conditional null among present**, and **overall empty-array rate**.

### Exercise 9 — SQL NULL and JSON `null`

Explain the outputs of **`doc -> 'labels' IS NULL`**, **`doc ? 'labels'`**, and **`jsonb_typeof(doc -> 'labels')`** on **`{}`** and **`{"labels":null}`**. Why does relying solely on text extraction cause confusion?

### Exercise 10 — `COALESCE` Alters Semantics

Give the result of **`coalesce(doc -> 'labels', '[]'::jsonb)`** for three documents: **`{}`**, **`{"labels":null}`**, and **`{"labels":[]}`**. If text extraction is used before `COALESCE`, which distinction can be lost?

### Exercise 11 — JSON Schema `required` and `nullable`

A schema requires field `labels` of type `array` with `minItems=0`. Does SNAPSHOT **`{"labels":null}`** pass? Does **`{"labels":[]}`** pass? Does **`{}`** pass? If JSON Schema sets `type=["array","null"]`, what changes, and what still requires a business rule?

### Exercise 12 — When Unnest Drops the Parent Row

S05 has `items=[]`. Why can a `CROSS JOIN jsonb_array_elements(items)` query return zero rows for S05? If data is validated only after `UNNEST`, what kind of error gets missed?

### Exercise 13 — Nested JSON

For **`contact` missing**, **`contact` null**, **`contact={}`**, and **`contact={"email":null}`**, determine whether parent/leaf exist and why a SQL NULL `email_text` is insufficient to describe the source.

### Exercise 14 — String Is Not an Array

A producer sends **`{"labels":"[]"}`** instead of **`{"labels":[]}`**. May you automatically parse the inner string to rescue the data and mark PASS? What conditions are needed if the business wants to support the legacy format?

### Exercise 15 — Duplicate Keys in a JSON Object

A raw document contains two properties both named `labels`, one with `[]` and one with `null`. If the parser or JSONB keeps only one version, what is the DQ risk? At which step should this be handled?

### Exercise 16 — `null` Allowed on Another Field

P12 has **`notes=null`** and no `labels`. Should P12 be counted in `labels_json_null_count`? Under the lesson's PATCH policy, how should `labels` change?

### Exercise 17 — Comparing Records After Source Fix

After S04 supplies `labels=[]` and is verified FINAL, S04 transitions from UNKNOWN to PASS. The batch still has four FAILs and one UNKNOWN. Can it publish yet? What metadata must be retained to audit the change?

### Exercise 18 — Records Exceeding Threshold

A contract allows at most 5% of records to be held, yet a 12-message batch has 4 FAILs and 2 UNKNOWNs. Compute the held rate and explain why converting the two UNKNOWNs to `[]` without evidence is wrong.

### Exercise 19 — Java DTO Losing Information

A service deserializes JSON into a Java record with a `List<String> labels` field and always defaults `null` to `List.of()`. When receiving `PATCH {}` and `PATCH {"labels":null}`, both cases turn into an empty list. Propose an alternative model to preserve presence/type.

### Exercise 20 — Source Lag and Timeliness

The producer has sent valid `items`, yet snapshot `labels` have not arrived because a reference source is lagging. Which timestamps, cutoffs, and states must you track to distinguish a data quality FAIL from a temporary UNKNOWN?

### Exercise 21 — Controlling JSON Schema Evolution

Version v1 uses a `labels` array. Version v2 changes `labels` into an object containing a `values` array field. How should the pipeline be updated so v2 records are not automatically treated as missing `labels` or `[]` under v1?

### Exercise 22 — Writing Contract Tests

Propose at least eight test cases for both SQL and Java to check missing, `null`, `[]`, `[null]`, wrong type, SNAPSHOT vs. PATCH differences, non-FINAL source, and nested paths.

### Exercise 23 — Item-Level Validation

A SNAPSHOT has `labels=["vip",null,"vip"]` and `items=[{"sku":"","qty":0}]`. Why are both arrays non-empty yet the data fails? Which reason codes should be recorded?

### Exercise 24 — Designing Metrics and a Publication Contract

Design the **`NESTED_LABELS_PRESENCE_DQ`** metric: grain, key, path, snapshot/patch scope, expected population, presence/type/null/empty counts, P/F/UNKNOWN, thresholds, owner, source maturity, schema/rule versions, and publication gate.

### Answers and Guidance

1. Respectively: **MISSING, JSON_NULL, EMPTY_ARRAY, NONEMPTY_ARRAY, WRONG_TYPE**. The last four cases all contain the key; only **`[]`** has array length=0.
2. `[]` has 0 items; `[null]` has **1 JSON `null` item**, violating the nonempty-string rule. If `labels` allows `[]` then `[]` PASSES; `length > 0` does not check item types.
3. Before FINAL → **UNKNOWN_WAITING_LABELS**. Once FINAL and still missing → **FAIL_MISSING_LABELS**. Create a **new evaluation run** and link the history; do not silently overwrite the old run.
4. Defaulting to `[]` will **unintentionally erase old `labels`**. Check **key presence** before binding the payload to a DTO or before applying; a PATCH omitting `labels` means `NO_CHANGE`.
5. Under the example contract, `null` → **HOLD_UNKNOWN_INTENT**, no update; `[]` → **CLEAR**. Treat them as the same action only when a different contract has been explicitly approved.
6. Both have valid `array` type. **`labels` has `minItems=0`**, whereas **`items` has `minItems=1`** in SNAPSHOT; the difference is a business/schema constraint.
7. PASS=**6**, FAIL=**4**, UNKNOWN=**2**; strict=**50%**, fail=**33.33%**, unknown=**16.67%**, held=**50%**; verified-only pass=**6/10=60%**. The expected population remains 12; UNKNOWNs must not be hidden.
8. Presence=**9/12=75%**; overall null=**2/12≈16.67%**; null among present=**2/9≈22.22%**; overall empty array=**2/12≈16.67%**.
9. For **`{}`**, `doc->labels` is SQL NULL, `presence=false`, and `jsonb_typeof` is SQL NULL. For **`{"labels":null}`**, `presence=true`, `doc->labels` is JSON `null`, and `jsonb_typeof` returns the type name **`null`**. Text extraction can return SQL NULL for both.
10. For **`{}`**, `COALESCE` gives `[]`; for explicit JSON `null`, it remains JSON `null`; for `[]`, it remains `[]`. If **`->>`** is used first, missing and `null` both become SQL NULL and both get defaulted.
11. `labels=null` **FAILS** the `array` type; `labels=[]` **PASSES** if `minItems=0`; `{}` **FAILS `required`**. Adding type `null` permits explicit `null` at the shape level, yet a **business rule** is still needed to interpret its meaning.
12. Unnesting `[]` produces **0 child rows**, causing S05 to disappear from the child table. Checking only the child table misses **FAIL_EMPTY_ITEMS** and may falsely report full completeness.
13. `contact` missing differs from `contact` `null`; `contact={}` has the object but `email` is missing; `contact.email=null` has an explicit `null` leaf. You must check **presence/type at each parent and leaf**; `email_text` alone is insufficient.
14. **Do not automatically mark PASS** just because a string looks like JSON. To support a legacy format, you need a source version, a controlled conversion parser, validation, and raw/normalized auditing.
15. Duplicate field names can cause the parser to keep one value and **lose conflicting evidence**. Enforce **strict duplicate-key detection at raw ingress** and versioned schema rules; do not rely solely on parsed JSONB.
16. **No.** P12 `notes=null` is not `labels=null`. `labels` is missing in the PATCH, so **NO_CHANGE**; P12 is marked PASS under the sample policy.
17. **Not publishable yet.** After fixing S04, **4 FAIL + 1 UNKNOWN** remain. Retain original/new snapshots, schema/rule version, `source_final`, run ID, `as_of`, reason, revision, and owner.
18. Held=**6/12=50%**, exceeding 5%. Converting UNKNOWN to `[]` automatically is **altering data without evidence**, risking deleting `labels` and distorting metrics.
19. Use a **`JsonNode` tree / presence-aware `FieldState`**, or a three-state wrapper **`Absent/ExplicitNull/Value`** with type and version; do not default both cases to `List.of()`.
20. Track **`event_at`, `source_received_at`, `processing_at`, source watermark, cutoff, `source_final`, expected partitions, and evaluation `as_of`**. Not yet finalized → UNKNOWN; finalized yet missing per contract → FAIL.
21. Attach **`schema_version` v2**, build a separate parser/migration and compatibility tests, and keep v1/v2 outputs auditable; do not use a default `[]` to silently turn the v2 shape into v1.
22. At minimum: `labels` missing SNAPSHOT FINAL/PROVISIONAL, `labels` `null` SNAPSHOT, `[]` SNAPSHOT, `labels` string, PATCH missing, PATCH `null`, PATCH `[]`, PATCH nonempty array, array containing `null`, `items=[]`, nested parent `null`/missing.
23. `labels` has a **`null` item and duplicate tags**; `items` has an **empty `sku` and out-of-range `qty`**. Record `FAIL_NULL_ARRAY_ITEM`, `FAIL_DUPLICATE_LABEL`, `FAIL_SKU_EMPTY`, `FAIL_QTY_RANGE` with field paths; do not check array length alone.
24. Store **`metric_id`/version, `grain=message_id+field_path`, `message_kind`, source snapshot, JSON type/presence, null/empty/nonempty/wrong counts, expected denominator, `source_final`, reason codes, P/F/UNKNOWN, owner, SLA, publish gate, and replay/audit lineage**.

## 13. Checklist Before Moving Hierarchical JSON Checks to Production

- [ ] **`message_kind`, `schema_version`, consumer, and grain** are known for every message.
- [ ] An **immutable raw payload** is retained before parsing and normalization.
- [ ] JSON parsing and root type are checked before evaluating properties.
- [ ] **MISSING, JSON_NULL, EMPTY_ARRAY, NONEMPTY_ARRAY, and WRONG_TYPE** are distinguished.
- [ ] A single Java `null` / SQL `NULL` value is not used to represent all states.
- [ ] Rules exist for **`required`, `nullable`, `minItems`, and array item validation**.
- [ ] SNAPSHOT and PATCH have explicitly documented **presence semantics**.
- [ ] Missing in PATCH is handled as **NO_CHANGE** when defined by the contract.
- [ ] `null` in PATCH is treated as CLEAR/REMOVE only when **approved by the business/protocol contract**.
- [ ] Missing/`null` is not coerced to `[]` before DQ measurement.
- [ ] Presence/type are checked at **every nested path level**, including parent objects.
- [ ] **Empty arrays are checked at the parent** before unnesting; no source rows are dropped.
- [ ] **Array items, `null` items, uniqueness, domain, and referential integrity** are validated.
- [ ] Array length is not called on non-arrays, nor are JSON strings cast without protection.
- [ ] Caution is exercised with **`COALESCE`, `jsonb_strip_nulls`, and DTO `List.empty` defaults**.
- [ ] Policies exist for **duplicate property names, schema drift, and version migrations**.
- [ ] **Source manifest/cutoff/watermark** exist; source FINAL status is never inferred from received rows alone.
- [ ] **P/F/UNKNOWN and expected/observed denominators** are tracked; UNKNOWNs are never silently dropped.
- [ ] A batch gate exists and blocks publishing clean candidates when the full set fails.
- [ ] **Quarantine includes field path, reason codes, owner, SLA, and raw pointer**.
- [ ] **Idempotent replay, entity version, revisions, and historical audit** are implemented.
- [ ] Dashboards slice by **`message_kind`, `schema_version`, path, type, and source maturity**.
- [ ] **PostgreSQL SQL and Java/Jackson** are tested against the same fixture.
- [ ] **Completeness, validity, accuracy, consistency, uniqueness, and timeliness** are all assessed; valid JSON type does not imply business validity.

**Conclusion:** In hierarchical data, **a missing property, JSON `null`, and an empty array are three distinct observations**. They may only be converted into one another under an **approved business semantics**, especially when combining SNAPSHOTs, PATCHes, and late-arriving sources. Retaining raw payloads, checking presence/type before extracting values, validating at item level, separating P/F/UNKNOWN, gating batches, and replaying by version prevent **DATA_QUALITY** from turning unknown data into "zero data" or accidentally deleting valid records.
