# Validating JSON Documents and Nested Structures

An order service receives orders as JSON. A document may **parse successfully**, yet the `customer` field might be `null`, `items` might be an object instead of an array, a line item might have `qty="2"` as a string, or two elements might share the same `lineNo`. If the system only checks "valid JSON" and lets it pass, inventory reports, order amounts, and customer joins can be wrong even without any syntax error.

The lesson **"Validating JSON Documents and Nested Structures"** belongs to the **Hierarchical Data** chapter of the **DATA_QUALITY** module. Learners will validate from the **JSON syntax → tree type and shape → per-element rules → cross-field relationships → business-aligned reference and quality checks** layers. The output must clearly identify **which document, which path, which rule was violated, and which rules could not be evaluated due to missing prerequisites**.

The lesson includes an example of **12 source JSON records**: 11 are parseable and one has a syntax error; among the 11 parseable records, there are missing nested fields, `null` in invalid positions, empty arrays, wrong array types, wrong numeric types, duplicate line keys, mismatched totals, invalid currencies, and a reused `documentId`. Under the illustrative policy, **2 records pass and 10 records have findings requiring handling**. Learners will build a traceable check using **PostgreSQL `jsonb`** and a **Java 17 program using Jackson**, then practice calculating metrics, classifying errors, retaining raw data, quarantining, and versioning schemas.

In **DATA_QUALITY**, "parseable JSON" must not be equated with "high-quality data". You must evaluate **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; whether a field has the right string/number type is only one layer of evidence. Nested JSON documents often cause these errors to **hide deep inside the tree or in relationships across multiple elements**.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish **JSON syntax validation**, **schema/shape validation**, **domain validation**, **cross-field validation**, **reference validation**, and **source reconciliation**.
2. Accurately distinguish **non-existent properties**, **JSON `null`**, **SQL `NULL`**, empty strings, empty arrays, empty objects, and a wrong-type value.
3. Validate nested objects/arrays, required properties, `minItems`, per-element types, cardinality, enum values, precision, and cross-node constraints.
4. Use path representations such as **JSONPath**, **JSON Pointer**, and PostgreSQL `#>`, `#>>` without confusing array indices.
5. Detect **two elements sharing the same `lineNo`** even when the two objects are not identical, and distinguish this from duplicate `documentId` across documents.
6. Understand the risk of **duplicate keys** inside a single JSON object when parsers select the last value, as well as the difference between PostgreSQL `json` and `jsonb`.
7. Build the 12-record dataset and explain why there are **11 parseable, 1 syntax error, 2 PASS, and 10 FAIL** under the policy.
8. Write controlled PostgreSQL SQL parsing, iterate elements via `jsonb_array_elements`, emit findings with path/rule, and compute total amounts only when prerequisites are valid.
9. Write Java 17 code with Jackson to perform strict parsing, validate the nested tree, detect duplicate JSON keys, verify monetary amounts accurately using `BigInteger/BigDecimal`, and record errors per record/path.
10. Distinguish **`FAIL`**, **`UNKNOWN`**, and **`NOT_EVALUATED`** in a dependent rule chain, avoiding multiplying a parent error into many child errors.
11. Design schema versioning, unknown-field policies, extensible arrays, depth/size limits, and protection against resource abuse during parsing.
12. Build KPIs for **parse success, structural validity, nested completeness, item-level validity, document uniqueness, evaluation coverage, accuracy, and quarantine**.
13. Design a processing flow of **immutable raw → validation findings → review/correction → publish derived canonical**, without overwriting source documents without evidence.
14. Practice exercises with data and solutions, covering edge cases of **arrays with zero elements**, **omitted properties**, **`null`**, and **JSON number types**.

## 2. JSON Is a Data Tree, Not a Flat Table

JSON has six basic value types:

| JSON Type | Example | Validation Notes |
|---|---|---|
| **object** | `{"a":1}` | Contains property-name and value pairs; needs a contract for required/unknown properties |
| **array** | `[{"sku":"A"},{"sku":"B"}]` | Must validate **each element**, ordering, length, and cross-element constraints |
| **string** | `"VN"` | Not automatically a date/UUID/number just because it matches the format |
| **number** | `120000`, `2.0`, `1e3` | Needs arithmetic bounds, precision, and integer/decimal semantics |
| **boolean** | `true`, `false` | Distinct from `"true"` as a string |
| **null** | `null` | Property is present with a null value, distinct from **property absence** |

**A JSON root is not required to be an object according to JSON syntax.** `null`, `[]`, `123`, or `"hello"` can still be valid JSON. If an API contract requires an **order object**, the parser may succeed, yet **root schema validation must FAIL**.

Minimal order object example for this lesson:

~~~json
{
  "documentId": "ORD-101",
  "schemaVersion": "1.0",
  "customer": {
    "customerId": "C-101",
    "address": {
      "countryCode": "VN",
      "postalCode": "700000"
    }
  },
  "items": [
    {
      "lineNo": 1,
      "sku": "SKU-01",
      "qty": 2,
      "unitPrice": 120000
    },
    {
      "lineNo": 2,
      "sku": "SKU-02",
      "qty": 1,
      "unitPrice": 60000
    }
  ],
  "summary": {
    "currency": "VND",
    "totalAmount": 300000
  },
  "createdAt": "2026-12-09T09:00:00+07:00"
}
~~~

In this document, the order has **two line items**, not two orders; the grain is **one root document / one order**, while the grain of the `items` table is **one line within one order**.

\[
\mathrm{totalAmount}
=2\times120000+1\times60000
=\boxed{300000\ \mathrm{VND}}.
\]

In some cases, JSON `items` may contain multi-level **subitems** (for example, product configurations or a category tree), whereas this schema only allows **one level of item objects**. Do not automatically flatten or recurse across every array if the contract does not specify it.

## 3. Six Independent Yet Dependent Validation Layers

| Layer | Question | Sample Error | Result / Action |
|---|---|---|---|
| **1. Syntax/parse** | Is the character string valid JSON? | Missing `}` brace | `JSON_SYNTAX`, quarantine raw |
| **2. Root/shape** | Is root an object, `customer` an object, `items` an array? | `"items": {}` | `ITEMS_ARRAY_REQUIRED` |
| **3. Field/type** | Are required paths present? Correct types? | `"qty": "2"` | `ITEM_QTY_INVALID` |
| **4. Domain/cardinality** | Are values in enum/range? Does array have enough elements? | `items=[]`, currency USD | `ITEMS_MIN_COUNT`, `CURRENCY_INVALID` |
| **5. Cross-field/within-document** | Are line items non-duplicate, do totals match? | `lineNo=1` repeated, `totalAmount` off | `ITEM_LINE_NO_DUPLICATE`, `TOTAL_MISMATCH` |
| **6. Cross-document/reference** | Is `documentId` unique? Do Customer/SKU really exist? | Same `documentId` in two payloads; SKU does not exist | `DUPLICATE_DOCUMENT_ID`, `REFERENCE_MISSING` |

**Accuracy cannot be proven solely by JSON shape.** A JSON document with `qty=2`, `unitPrice=120000`, and `totalAmount=240000` satisfies the total calculation, yet could still have **the wrong price compared to an authoritative price list or invoice**. Cross-field checking only proves **internal consistency**, not external source truth.

A **rule graph** is needed so child rules are not scored when the parent is invalid:

~~~mermaid
flowchart TD
  A["Raw UTF-8 bytes"] --> B{"Valid JSON parse?"}
  B -- "No" --> C["JSON_SYNTAX; keep raw, do not traverse nodes"]
  B -- "Yes" --> D{"Root object?"}
  D -- "No" --> E["ROOT_OBJECT_REQUIRED"]
  D -- "Yes" --> F["Validate required paths, types"]
  F --> G["Validate items array + each item"]
  G --> H{"Item/summary prerequisites met?"}
  H -- "No" --> I["TOTAL_CHECK = NOT_EVALUATED"]
  H -- "Yes" --> J["SUM(qty*unitPrice) vs totalAmount"]
  F --> K["Cross-document ID uniqueness"]
  J --> L["Findings + metrics + publish gate"]
  I --> L
  K --> L
~~~

### 3.1. FAIL, UNKNOWN, and NOT_EVALUATED Are Not Synonymous

- `FAIL`: there is evidence that the rule was violated, for example `qty` is a string instead of a number.
- `NOT_EVALUATED`: a **dependent** rule cannot run, for example total calculation when `items` is not an array. This is not itself a **second error**.
- `UNKNOWN`: reference data is insufficient or the process failed, for example the SKU master table is unreachable. Do not mark `PASS` or `FAIL_REFERENCE_MISSING` automatically if the reference source is not ready.
- `NOT_APPLICABLE`: a field or rule does not apply to the identified document type.
- `PASS`: the rule was actually executed on the **right input, scope, and version** and found no violations.

A document with a **parent FAIL** may leave many child rules un-evaluated. Do not report "15 errors" just because the validator threw 15 `NullPointerException`s trying to traverse deeply into `customer=null`.

## 4. Missing Property Differs from JSON null and Empty Value

Consider the path `$.customer.address.countryCode`:

~~~json
{"customer":{"address":{}}}
~~~

Here `countryCode` **does not exist**; classify as `MISSING_REQUIRED_PATH` if the parent `address` is valid.

~~~json
{"customer":{"address":{"countryCode":null}}}
~~~

Here `countryCode` **is present** but has a **JSON null value**. If the schema requires the string `"VN"`, this is `NULL_NOT_ALLOWED`/type failure.

~~~json
{"customer":{"address":{"countryCode":""}}}
~~~

Here is an **empty string**, a value that is **present but fails the domain**. A `minLength` or enum rule is required.

~~~json
{"customer":{"address":{"countryCode":"VN"}}}
~~~

A valid value under the demo set's contract.

### 4.1. Comparison Table

| Input at a property `x` | Does property exist? | JSON type | Valid if required nonblank string? |
|---|---|---|---|
| Omitted | No | No node | No |
| `"x":null` | Yes | null | No |
| `"x":""` | Yes | string | No |
| `"x":" "` | Yes | string | No after trim/whitespace policy |
| `"x":0` | Yes | number | No |
| `"x":"0"` | Yes | string | Possibly valid, depends on domain |
| `"x":false` | Yes | boolean | No |
| `"x":"VN"` | Yes | string | Yes per contract |

**Be careful with SQL `NULL`:** PostgreSQL `jsonb` has a **JSON null value** `'null'::jsonb` distinct from **SQL NULL**. Accessing a non-existent path may return SQL NULL, whereas a JSON null node still has `jsonb_typeof(...)= 'null'`. Calling `COALESCE` too early can erase this boundary.

### 4.2. Nullable and Optional Fields Have Different Meanings

- **Required + nonnullable**: the property must exist and must not be JSON null.
- **Required + nullable**: the property must exist but may be JSON null, if allowed by the contract.
- **Optional + nonnullable when present**: may be omitted, but if present must have the right type.
- **Optional + nullable**: both omit and null are valid, though they may carry two different business meanings.

JSON Schema `required` only checks **that the property name is present**; to forbid `null`, the property's schema must exclude `null` from `type`.

## 5. JSONPath, JSON Pointer, and Accessing Nested Nodes

Paths can be expressed in different ways:

| Purpose | Representation | Example |
|---|---|---|
| Common JSONPath | `$.items[0].qty` | First element, qty field |
| JSON Pointer (RFC 6901) | `/items/0/qty` | Used in APIs, schema errors, patch |
| PostgreSQL path array | `'{items,0,qty}'` | With `#>` or `#>>` |
| Java Jackson | `root.at("/items/0/qty")` | Access via JSON Pointer, returns MissingNode if absent |

**Array indices in these representations usually start at 0**. However, `lineNo` in business logic may start at 1; this is a **field value**, not an array position. `items[1].lineNo=1` can be detected as a duplicate of `items[0].lineNo=1`, even though the two nodes are at two different positions.

JSON Pointer requires escaping `~` as `~0` and `/` as `~1` in property names. JSONPath requires its own quoting if keys contain `.`, brackets, or spaces. When storing findings with paths in production, choose **one canonical standard** to avoid path ambiguity.

### 5.1. Avoid Confusing PostgreSQL `->` and `->>`

~~~sql
SELECT
    ('{"x":null}'::jsonb -> 'x')
        AS json_null_value,
    jsonb_typeof('{"x":null}'::jsonb -> 'x')
        AS json_type_null,
    ('{"x":null}'::jsonb ->> 'x')
        AS text_value_null,

    ('{"x":null}'::jsonb ? 'x') AS key_exists,
    ('{"x":null}'::jsonb ? 'y') AS other_key_exists,

    ('{"a":{"b":3}}'::jsonb #> '{a,b}')
        AS nested_json,
    ('{"a":{"b":3}}'::jsonb #>> '{a,b}')
        AS nested_text;
~~~

In the example:

- `->` preserves the **JSONB type**; `->>` returns text or SQL NULL.
- `jsonb_typeof(...)` returns `'null'` on JSON null; if the path does not exist, the result is **SQL NULL**.
- `?` checks whether a top-level object key exists; `? 'x'` is TRUE even when `x:null`.
- `#>`/`#>>` traverse a nested path; when it does not exist, no node is fabricated.

Do not use `doc->>'qty'` and cast to numeric **before checking the type**; if the string is `"two"` or an object, casting can raise a SQL error and break the entire validation batch.

## 6. Schema Contract for the Order Document

The lesson's rule set uses a **MINIMAL V1** contract:

| Path | Type / Condition | When Failed |
|---|---|---|
| `$` | Root must be an object | ROOT_OBJECT_REQUIRED |
| `$.documentId` | Required string matching `ORD-[0-9]{3}`, nonblank | DOCUMENT_ID_INVALID |
| `$.schemaVersion` | Required string `"1.0"` | SCHEMA_VERSION_UNSUPPORTED |
| `$.customer` | Required object | CUSTOMER_OBJECT_REQUIRED |
| `$.customer.customerId` | Required nonblank string | CUSTOMER_ID_INVALID |
| `$.customer.address` | Required object | ADDRESS_OBJECT_REQUIRED |
| `$.customer.address.countryCode` | Required string `"VN"` | COUNTRY_CODE_INVALID |
| `$.items` | Required array, minimum one item | ITEMS_ARRAY_REQUIRED / ITEMS_MIN_COUNT |
| `$.items[i]` | Object | ITEM_OBJECT_REQUIRED |
| `$.items[i].lineNo` | Positive integer, unique within items | ITEM_LINE_NO_INVALID / ITEM_LINE_NO_DUPLICATE |
| `$.items[i].sku` | Nonblank string | ITEM_SKU_INVALID |
| `$.items[i].qty` | Positive integer | ITEM_QTY_INVALID |
| `$.items[i].unitPrice` | Nonnegative integer **VND** | ITEM_UNIT_PRICE_INVALID |
| `$.summary` | Required object | SUMMARY_OBJECT_REQUIRED |
| `$.summary.currency` | Required `"VND"` | CURRENCY_INVALID |
| `$.summary.totalAmount` | Nonnegative integer VND | TOTAL_AMOUNT_INVALID |
| `$.createdAt` | Datetime string with timezone offset, parseable | CREATED_AT_INVALID |
| `items` set ↔ `summary` | \(\sum qty\times unitPrice=totalAmount\) when prerequisites met | TOTAL_MISMATCH |
| Whole source | `documentId` unique per source/tenant/scope | DUPLICATE_DOCUMENT_ID |

In this lesson, **VND is modeled as an integer**, without thousand-dong scaling. Another system might allow `unitPrice` as a decimal with a fixed number of decimal places, but must use **exact decimal**, rounding/tax rules, and a currency contract. **Do not automatically coerce `"2"` to 2**: coercion may be valid in a separate normalization step with provenance, but this validator only scores raw types.

### 6.1. Conditions Intentionally Not Yet Asserted

This example does **not** automatically prove:

- That `customerId` exists in the customer master and belongs to the right tenant.
- That `sku` is an actually sellable product or valid at `createdAt`.
- That `unitPrice` matches a price list or reference invoice.
- That `createdAt` is a business-valid timestamp, not just parseable.
- That `documentId` is **system-wide** unique if sources have separate namespaces.
- Whether the total amount already includes VAT, shipping fees, discounts, or refunds if a real contract requires those components.

Those checks belong to **accuracy/referential integrity/consistency/timeliness**, which require authoritative sources and additional rules. The lesson chooses **total = sum(qty × unitPrice)** purely because the illustrative policy dataset has no tax/fees/discounts.

## 7. Setting Validation Boundaries for Each Array Element

Two documents with `items` of the same element count can still differ in quality:

~~~json
{
  "items": [
    {"lineNo":1,"sku":"SKU-A","qty":1,"unitPrice":100000},
    {"lineNo":1,"sku":"SKU-B","qty":2,"unitPrice":30000}
  ]
}
~~~

There are two type-valid items, and the sum of the two lines is **160,000**, but `lineNo=1` **is duplicated**. The error is **ITEM_LINE_NO_DUPLICATE**; do not rely solely on `uniqueItems:true` to catch it, because the two objects are **not equal** and JSON Schema `uniqueItems` only checks whether entire elements are identical.

If the array contains a `null` element:

~~~json
{"items":[{"lineNo":1,"sku":"A","qty":1,"unitPrice":50000},null]}
~~~

the second element violates `ITEM_OBJECT_REQUIRED`. Rules for fields `qty/sku/lineNo` inside that null element should be **NOT_EVALUATED** so as not to generate four duplicate errors from a single shape cause.

If the array is empty:

~~~json
{"items":[],"summary":{"currency":"VND","totalAmount":0}}
~~~

it has a total of 0 that is mathematically valid under addition, **yet still violates `minItems=1`**. Do not pass it just because `SUM(empty)=0`.

### 7.1. Arrays Are Ordered; Object Properties Have No Business Order

- `items[0]` and `items[1]` are **two distinct positions**.
- In an object, whether `"qty"` appears before or after `"sku"` must not be used as a basis for deciding quality.
- If line item order matters, use `lineNo` or a contracted ordering field; do not depend on a JSON serializer preserving key order.
- Two lists with the same items in different orders may still be equivalent in total amount; however, **ordering** can matter for workflows/events (for example, multiple steps executed sequentially).

## 8. Duplicate JSON Object Keys and Duplicate Business IDs Are Two Different Errors

Consider raw JSON:

~~~json
{"customerId":"C-100","customerId":"C-999"}
~~~

This is not a meaningful way to represent **two customers**. The JSON standard states that **names within an object should be unique**; parser behavior on duplicate keys varies: some take the last value, some take the first, or reject. Therefore, **checking after converting into a tree/map may be too late**: the fact that the raw input had two keys has already been lost.

In PostgreSQL, the `jsonb` type normalizes objects and **does not retain duplicate keys**; if raw data is ingested into `jsonb` first and checked afterward, it may no longer be possible to detect this violation. You must **keep raw text/bytes** and use a **strict parser with duplicate-key detection** before normalization if the contract forbids it. Java Jackson supports this mode; the Java section will enable this check.

Conversely:

~~~text
Record doc01: {"documentId":"ORD-101", ...}
Record doc10: {"documentId":"ORD-101", ...}
~~~

each object may **have no internal duplicate keys**, yet two documents **share a duplicate business `documentId`**. This is a **cross-record uniqueness** problem: it requires a `(source,tenant,documentId)` key, window/as-of, and a policy for choosing the authoritative record, rather than treating two submissions as a different order by default.

### 8.1. Identical Payloads vs. Valid Versions

The same `documentId` appearing twice may be:

- **Redelivery/retry** with the same event ID/payload: handle idempotently.
- **Conflict**: two different payloads sharing the key, without a valid `version`.
- **Correction/versioned document**: same ID, but with clear `documentVersion`, `effectiveAt`, `replaces`, evidence, and ordering.
- **Namespace collision**: same ID across two different tenants/sources.

The demo dataset intentionally has no `documentVersion`; it classifies the **later-arriving** record reusing `ORD-101` as **DUPLICATE_DOCUMENT_ID**. **First-wins in the demo is a classification rule for counting**, not a safe default policy for production.

## 9. Choosing Strict Schema, Open Schema, and Versioning

Both extremes carry risks:

- **Too loose:** the parser allows any field and any type; the system discovers errors only during computation/reporting.
- **Too strict:** a new optional field from a producer fails the entire document, even though old consumers could safely ignore it.

A versioned design:

| Component | Illustrative Contract |
|---|---|
| `schemaVersion` | `"1.0"` |
| Required fields | documentId, schemaVersion, customer, items, summary, createdAt |
| Allowed extra fields | Accept new properties **that do not change the meaning of existing fields** |
| Nested extra fields | Allow `customer.loyaltyTier`, `items[i].note` if policy permits |
| Forbidden breaking change | Changing `items` from array to object, `qty` from number to string |
| Evolution policy | Schema 1.1 may add optionals; schema 2.0 requires a contract/migration |
| Consumer strategy | Select validator by `schemaVersion`, do not default new versions to 1.0 |
| Canonical normalization | Record source schema version and transformation version |
| Error strategy | Unknown schema version → `UNSUPPORTED_SCHEMA`, do not parse and blindly coerce |

In the sample dataset, **doc12** has `sourceTag`, `customer.loyaltyTier`, and `items[0].note` and still **PASSES**, because V1 schema in the lesson **allows unknown optional properties**. If the business needs a **closed schema**, it must publish the allowed property list and return an error on unknown fields; do not adopt a "forbid all new fields" policy without a backward-compatibility plan.

## 10. Which Part of the Problem Does JSON Schema Solve?

JSON Schema is a declarative way to specify a document's **structure, required/optional, type, enum, pattern, minItems, and numeric bounds**. Illustrative example in **JSON Schema Draft 2020-12** for the V1 set:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderDocumentV1",
  "type": "object",
  "required": [
    "documentId", "schemaVersion",
    "customer", "items", "summary", "createdAt"
  ],
  "properties": {
    "documentId": {
      "type": "string",
      "pattern": "^ORD-[0-9]{3}$"
    },
    "schemaVersion": {
      "const": "1.0"
    },
    "customer": {
      "type": "object",
      "required": ["customerId", "address"],
      "properties": {
        "customerId": {
          "type": "string",
          "minLength": 1
        },
        "address": {
          "type": "object",
          "required": ["countryCode"],
          "properties": {
            "countryCode": {
              "const": "VN"
            },
            "postalCode": {
              "type": "string"
            }
          },
          "additionalProperties": true
        }
      },
      "additionalProperties": true
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": [
          "lineNo", "sku", "qty", "unitPrice"
        ],
        "properties": {
          "lineNo": {
            "type": "integer",
            "minimum": 1
          },
          "sku": {
            "type": "string",
            "minLength": 1
          },
          "qty": {
            "type": "integer",
            "minimum": 1
          },
          "unitPrice": {
            "type": "integer",
            "minimum": 0
          }
        },
        "additionalProperties": true
      }
    },
    "summary": {
      "type": "object",
      "required": ["currency", "totalAmount"],
      "properties": {
        "currency": {
          "const": "VND"
        },
        "totalAmount": {
          "type": "integer",
          "minimum": 0
        }
      },
      "additionalProperties": true
    },
    "createdAt": {
      "type": "string",
      "format": "date-time"
    }
  },
  "additionalProperties": true
}
~~~

**Limitations to declare:**

1. JSON Schema **does not automatically reconcile** \(\sum qty\times unitPrice\) against `summary.totalAmount` using these basic keywords; a custom validator or separate business rule is needed.
2. `uniqueItems` checks **whole-element equality**, not uniqueness of `lineNo` by a single field.
3. It does not automatically verify whether `customerId`/SKU exists in reference tables or whether an invoice is accurate.
4. Checking behavior for `format: "date-time"` may **depend on the validator/format-assertion mode**; do not rely on an annotation without testing the configuration.
5. `minLength:1` accepts whitespace-only strings; a normalization/trim policy or custom nonblank rule is required.
6. The ability to prevent **duplicate object keys** depends on the parser running **before** JSON Schema validation.
7. Requires a **schema registry/version pinning**; do not pull an unpinned "latest schema" to re-score historical data.

JSON Schema can be used as the **contract layer**, supplemented by **business checks** on eligible nodes. The SQL/Java sections below implement the logic manually to make every rule and dependency explicit; production can combine a tested JSON Schema engine with custom rules.

## 11. Practice Dataset: 12 Raw Documents

The data grain is `source_record_id` — each incoming raw document has its own ID (`doc01` to `doc12`). `documentId` **resides inside the JSON** and is checked for uniqueness **within the same source/tenant/demo scope**.

| Raw ID | `documentId` in JSON | Notable Content | Primary Finding |
|---|---|---|---|
| **doc01** | ORD-101 | Two valid items, total 300,000 | **PASS** |
| **doc02** | ORD-102 | Has `address={}`, missing `countryCode` | COUNTRY_CODE_INVALID |
| **doc03** | ORD-103 | `customer=null` | CUSTOMER_OBJECT_REQUIRED |
| **doc04** | ORD-104 | `items=[]` | ITEMS_MIN_COUNT |
| **doc05** | ORD-105 | `items` is an object, not an array | ITEMS_ARRAY_REQUIRED |
| **doc06** | ORD-106 | `items[0].qty="2"` string | ITEM_QTY_INVALID |
| **doc07** | ORD-107 | Two items share `lineNo=1` | ITEM_LINE_NO_DUPLICATE |
| **doc08** | ORD-108 | Two units × 90,000 but `totalAmount=150000` | TOTAL_MISMATCH |
| **doc09** | ORD-109 | `summary.currency="USD"` in VND source | CURRENCY_INVALID |
| **doc10** | **ORD-101** | New source record reuses doc01's ID | DUPLICATE_DOCUMENT_ID |
| **doc11** | Unparseable | Missing closing brace in raw JSON | JSON_SYNTAX |
| **doc12** | ORD-112 | All required present, plus some new optional properties | **PASS** |

### 11.1. Pre-Processing Expected KPIs

| Metric | Expected Result |
|---|---:|
| Raw documents received | **12** |
| Successful JSON parses | **11** |
| JSON syntax errors | **1** |
| Documents with at least one FAIL finding | **10** |
| Documents PASS under full policy | **2** |
| Distinct `documentId`s among 11 parseable | **10** |
| Duplicate `documentId` record **arriving later** by ingest order | **1** |
| Classified findings in demo dataset | **10** |
| Parse success rate | **11/12 ≈ 91.67%** |
| Document pass rate (over all raw) | **2/12 ≈ 16.67%** |
| Document fail rate (over all raw) | **10/12 ≈ 83.33%** |

**Counting by grain:** the same document can have **multiple findings** if multiple independent rules fail; in the demo dataset, each faulty document intentionally has **one primary finding**, so `10 findings = 10 affected documents` **holds only for this dataset**. On real data, **finding count** must never substitute for **affected-document count**.

For `doc11`, **parse failed**, so nested schema evaluation cannot run; do not emit mass errors like "missing customer/items/summary" on bytes that did not form a JSON tree. For `doc03`, `customer=null` makes rules under `customer` **NOT_EVALUATED** instead of generating extra errors for `customerId` and address.

### 11.2. Note on Independence Between Source Quality and Parser

JSON can be **structurally valid yet factually wrong**. Even though `doc01` and `doc12` PASS under the **current validation policy**, that outcome does not verify the actual transacted price or whether the customer/SKU exists in master data. Clearly state the **scope of PASS**: passing the illustrative check suite under the stated references/assumptions, **not "perfect data"**.


## 12. PostgreSQL: Storing Raw JSON Text Before Converting to JSONB

The examples run in **a single PostgreSQL session** using `TEMP TABLE`; do not modify production tables. Always retain raw text/bytes: casting every message directly to `jsonb` allows a single malformed document to fail the entire INSERT; information about **duplicate object keys** is also normalized away.

~~~sql
CREATE TEMP TABLE dq_demo_json_raw (
    ingest_seq INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_record_id TEXT NOT NULL UNIQUE,
    source_system TEXT NOT NULL DEFAULT 'ORDER_API',
    tenant_id TEXT NOT NULL DEFAULT 'T1',
    raw_payload TEXT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL
      DEFAULT TIMESTAMPTZ '2026-12-10 08:00+07'
);
~~~

### 12.1. Loading the 12 Sample Documents

The literals here are **SQL strings**. `doc11` intentionally omits the closing brace of the root object and is kept only in raw text. All `createdAt` properties carry a timezone offset; all parseable documents share `schemaVersion="1.0"`.

~~~sql
INSERT INTO dq_demo_json_raw
    (source_record_id,raw_payload)
VALUES
('doc01',
 '{"documentId":"ORD-101","schemaVersion":"1.0",
 "customer":{"customerId":"C-101","address":{"countryCode":"VN","postalCode":"700000"}},
 "items":[{"lineNo":1,"sku":"SKU-01","qty":2,"unitPrice":120000},
          {"lineNo":2,"sku":"SKU-02","qty":1,"unitPrice":60000}],
 "summary":{"currency":"VND","totalAmount":300000},
 "createdAt":"2026-12-09T09:00:00+07:00"}'),
('doc02',
 '{"documentId":"ORD-102","schemaVersion":"1.0",
 "customer":{"customerId":"C-102","address":{}},
 "items":[{"lineNo":1,"sku":"SKU-03","qty":1,"unitPrice":80000}],
 "summary":{"currency":"VND","totalAmount":80000},
 "createdAt":"2026-12-09T09:01:00+07:00"}'),
('doc03',
 '{"documentId":"ORD-103","schemaVersion":"1.0",
 "customer":null,
 "items":[{"lineNo":1,"sku":"SKU-04","qty":1,"unitPrice":110000}],
 "summary":{"currency":"VND","totalAmount":110000},
 "createdAt":"2026-12-09T09:02:00+07:00"}'),
('doc04',
 '{"documentId":"ORD-104","schemaVersion":"1.0",
 "customer":{"customerId":"C-104","address":{"countryCode":"VN"}},
 "items":[],
 "summary":{"currency":"VND","totalAmount":0},
 "createdAt":"2026-12-09T09:03:00+07:00"}'),
('doc05',
 '{"documentId":"ORD-105","schemaVersion":"1.0",
 "customer":{"customerId":"C-105","address":{"countryCode":"VN"}},
 "items":{"lineNo":1,"sku":"SKU-05","qty":1,"unitPrice":50000},
 "summary":{"currency":"VND","totalAmount":50000},
 "createdAt":"2026-12-09T09:04:00+07:00"}'),
('doc06',
 '{"documentId":"ORD-106","schemaVersion":"1.0",
 "customer":{"customerId":"C-106","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-06","qty":"2","unitPrice":50000}],
 "summary":{"currency":"VND","totalAmount":100000},
 "createdAt":"2026-12-09T09:05:00+07:00"}'),
('doc07',
 '{"documentId":"ORD-107","schemaVersion":"1.0",
 "customer":{"customerId":"C-107","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-07","qty":1,"unitPrice":100000},
          {"lineNo":1,"sku":"SKU-08","qty":2,"unitPrice":30000}],
 "summary":{"currency":"VND","totalAmount":160000},
 "createdAt":"2026-12-09T09:06:00+07:00"}'),
('doc08',
 '{"documentId":"ORD-108","schemaVersion":"1.0",
 "customer":{"customerId":"C-108","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-09","qty":2,"unitPrice":90000}],
 "summary":{"currency":"VND","totalAmount":150000},
 "createdAt":"2026-12-09T09:07:00+07:00"}'),
('doc09',
 '{"documentId":"ORD-109","schemaVersion":"1.0",
 "customer":{"customerId":"C-109","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-10","qty":1,"unitPrice":75000}],
 "summary":{"currency":"USD","totalAmount":75000},
 "createdAt":"2026-12-09T09:08:00+07:00"}'),
('doc10',
 '{"documentId":"ORD-101","schemaVersion":"1.0",
 "customer":{"customerId":"C-110","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-11","qty":1,"unitPrice":120000}],
 "summary":{"currency":"VND","totalAmount":120000},
 "createdAt":"2026-12-09T09:09:00+07:00"}'),
('doc11',
 '{"documentId":"ORD-111","customer":{"customerId":"C-111"}'),
('doc12',
 '{"documentId":"ORD-112","schemaVersion":"1.0",
 "customer":{"customerId":"C-112",
             "address":{"countryCode":"VN"},"loyaltyTier":"GOLD"},
 "items":[{"lineNo":1,"sku":"SKU-12","qty":3,
           "unitPrice":40000,"note":"promotion"}],
 "summary":{"currency":"VND","totalAmount":120000},
 "createdAt":"2026-12-09T09:11:00+07:00","sourceTag":"WEB"}');
~~~

**Additional metadata recommended in production raw:** tenant/source, partition/offset, event/message ID, payload hash, raw schema version, file name, checksum, encoding, received time, producer contract, and retention. `source_record_id` is the message ingestion ID, **not** the business `documentId`.

## 13. PostgreSQL: Controlled Parsing and Distinguishing JSON null

An illustrative function catching only JSON syntax errors so one malformed record does not halt validation of the entire batch:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.try_parse_jsonb(
    p_raw TEXT
)
RETURNS JSONB
LANGUAGE plpgsql
AS $fn$
BEGIN
    RETURN p_raw::JSONB;
EXCEPTION
    WHEN invalid_text_representation THEN
        RETURN NULL;
END
$fn$;

CREATE TEMP VIEW dq_demo_json_parsed AS
SELECT
    r.ingest_seq,
    r.source_record_id,
    r.source_system,
    r.tenant_id,
    r.raw_payload,
    pg_temp.try_parse_jsonb(r.raw_payload) AS doc
FROM dq_demo_json_raw AS r;
~~~

In production, log the **SQLSTATE/position/parse error reason** and handle cases where a JSON number exceeds `jsonb` range. Do not use `WHEN OTHERS THEN NULL` to disguise infrastructure failures as corrupt data.

~~~sql
SELECT
    COUNT(*) AS raw_documents,
    COUNT(doc) AS parseable_documents,
    COUNT(*) FILTER (WHERE doc IS NULL)
        AS parse_errors,
    ROUND(100.0 * COUNT(doc) / NULLIF(COUNT(*),0),2)
        AS parse_success_pct
FROM dq_demo_json_parsed;
~~~

| raw_documents | parseable_documents | parse_errors | parse_success_pct |
|---:|---:|---:|---:|
| **12** | **11** | **1** | **91.67** |

**The JSON literal `null` parses successfully**, represented by the value `'null'::jsonb`, distinct from SQL NULL. If the root contract requires an object, that is **ROOT_OBJECT_REQUIRED** rather than `JSON_SYNTAX`.

~~~sql
SELECT
    ('{"x":null}'::jsonb ? 'x') AS has_x,
    jsonb_typeof('{"x":null}'::jsonb->'x')
        AS type_of_x,
    ('{"x":null}'::jsonb ? 'y') AS has_y,
    jsonb_typeof('{"x":null}'::jsonb->'y')
        AS type_of_missing_y;
~~~

The result is `has_x=TRUE`, `type_of_x='null'`, `has_y=FALSE`; `type_of_missing_y` is SQL NULL. Both cases can return SQL NULL when extracting text with `->>`, yet their DQ meanings differ.

## 14. PostgreSQL: Helpers for Checking JSON Integers and Datetimes

In the sample set, `unitPrice/totalAmount` use **integer VND**. Check the JSON type before converting to `NUMERIC`. `"2"` (string) must not be silently coerced to 2, while JSON number `2.0` is mathematically an integer.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.is_positive_integer(
    p_value JSONB
)
RETURNS BOOLEAN LANGUAGE plpgsql IMMUTABLE
AS $fn$
DECLARE v_number NUMERIC;
BEGIN
    IF COALESCE(jsonb_typeof(p_value),'missing')
       <> 'number' THEN
        RETURN FALSE;
    END IF;
    v_number := p_value::TEXT::NUMERIC;
    RETURN v_number>0 AND v_number=trunc(v_number);
END
$fn$;

CREATE OR REPLACE FUNCTION pg_temp.is_nonnegative_integer(
    p_value JSONB
)
RETURNS BOOLEAN LANGUAGE plpgsql IMMUTABLE
AS $fn$
DECLARE v_number NUMERIC;
BEGIN
    IF COALESCE(jsonb_typeof(p_value),'missing')
       <> 'number' THEN
        RETURN FALSE;
    END IF;
    v_number := p_value::TEXT::NUMERIC;
    RETURN v_number>=0 AND v_number=trunc(v_number);
END
$fn$;
~~~

Function checking ISO datetime with timezone offset **to whole seconds per the lesson contract**:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.valid_iso_offset(
    p_text TEXT
)
RETURNS BOOLEAN LANGUAGE plpgsql
AS $fn$
BEGIN
    IF p_text IS NULL
       OR p_text !~ (
          '^[0-9]{4}-[0-9]{2}-[0-9]{2}T'
          || '[0-9]{2}:[0-9]{2}:[0-9]{2}'
          || '(Z|[+-][0-9]{2}:[0-9]{2})$'
       )
    THEN
        RETURN FALSE;
    END IF;
    PERFORM p_text::TIMESTAMPTZ;
    RETURN TRUE;
EXCEPTION
    WHEN invalid_datetime_format
      OR datetime_field_overflow THEN
        RETURN FALSE;
END
$fn$;
~~~

This is a **format/parse validity gate**; it does not prove `createdAt` is business-accurate, that clocks are not skewed, or that the order is within SLA. If producers emit milliseconds/fractional seconds, the regex must change according to the schema version.

## 15. PostgreSQL: Generating Findings by Path and Rule

~~~sql
CREATE TEMP TABLE dq_demo_json_findings (
    source_record_id TEXT NOT NULL
        REFERENCES dq_demo_json_raw(source_record_id),
    json_path TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    outcome TEXT NOT NULL DEFAULT 'FAIL'
        CHECK (outcome='FAIL'),
    reason TEXT NOT NULL,
    PRIMARY KEY (source_record_id,json_path,rule_id)
);
~~~

Each finding has **grain `(source_record_id,json_path,rule_id)`**. Production needs additional `run_id`, `rule_version`, `schema_version`, severity, evidence, evaluated_at, source snapshot, and owner; do not use unstable exception text as a reason code.

### 15.1. Syntax and Root Type

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$','JSON_SYNTAX',
       'Raw document cannot be parsed as JSONB'
FROM dq_demo_json_parsed
WHERE doc IS NULL;

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$','ROOT_OBJECT_REQUIRED',
       'Root must be JSON object'
FROM dq_demo_json_parsed
WHERE doc IS NOT NULL
  AND jsonb_typeof(doc)<>'object';
~~~

`doc11` gets `JSON_SYNTAX`; do not generate "missing customer/items" errors when JSON has not been parsed.

### 15.2. Top-Level Fields and Customer

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.documentId',
       'DOCUMENT_ID_INVALID',
       'Required documentId must match ORD-[0-9]{3}'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND NOT COALESCE(
    jsonb_typeof(doc->'documentId')='string'
    AND (doc->>'documentId') ~ '^ORD-[0-9]{3}$',
    FALSE
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.schemaVersion',
       'SCHEMA_VERSION_UNSUPPORTED',
       'Expected schemaVersion string 1.0'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND NOT COALESCE(
    jsonb_typeof(doc->'schemaVersion')='string'
    AND (doc->>'schemaVersion')='1.0',
    FALSE
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.customer',
       'CUSTOMER_OBJECT_REQUIRED',
       'customer must be JSON object'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND jsonb_typeof(doc->'customer')
      IS DISTINCT FROM 'object';

-- Evaluate child rules only when parent customer is an object.
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.customer.customerId',
       'CUSTOMER_ID_INVALID','Required nonblank string'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'customer')='object'
  AND NOT COALESCE(
    jsonb_typeof(doc#>'{customer,customerId}')='string'
    AND btrim(doc#>>'{customer,customerId}')<>'',
    FALSE
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.customer.address',
       'ADDRESS_OBJECT_REQUIRED','address must be object'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'customer')='object'
  AND jsonb_typeof(doc#>'{customer,address}')
      IS DISTINCT FROM 'object';

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,
       '$.customer.address.countryCode',
       'COUNTRY_CODE_INVALID','Expected string VN'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc#>'{customer,address}')='object'
  AND NOT COALESCE(
    jsonb_typeof(
      doc#>'{customer,address,countryCode}'
    )='string'
    AND (doc#>>'{customer,address,countryCode}')='VN',
    FALSE
  );
~~~

Result: `doc02` has **COUNTRY_CODE_INVALID**, `doc03` has **CUSTOMER_OBJECT_REQUIRED**. When `customer=null`, child rules must be **NOT_EVALUATED**, avoiding false error multiplication.

### 15.3. Items, Summary, and createdAt

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.items','ITEMS_ARRAY_REQUIRED',
       'items must be array'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND jsonb_typeof(doc->'items')
      IS DISTINCT FROM 'array';

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.items','ITEMS_MIN_COUNT',
       'items must not be empty'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND CASE
    WHEN jsonb_typeof(doc->'items')='array'
      THEN jsonb_array_length(doc->'items')=0
    ELSE FALSE
  END;

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.summary',
       'SUMMARY_OBJECT_REQUIRED','summary must be object'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND jsonb_typeof(doc->'summary')
      IS DISTINCT FROM 'object';

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.summary.currency',
       'CURRENCY_INVALID','Expected VND'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'summary')='object'
  AND NOT COALESCE(
    jsonb_typeof(doc#>'{summary,currency}')='string'
    AND (doc#>>'{summary,currency}')='VND',FALSE
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.summary.totalAmount',
       'TOTAL_AMOUNT_INVALID',
       'Expected nonnegative integer VND'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'summary')='object'
  AND NOT pg_temp.is_nonnegative_integer(
    doc#>'{summary,totalAmount}'
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.createdAt',
       'CREATED_AT_INVALID',
       'Expected datetime with timezone offset'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND NOT CASE
    WHEN jsonb_typeof(doc->'createdAt')='string'
      THEN pg_temp.valid_iso_offset(doc->>'createdAt')
    ELSE FALSE
  END;
~~~

In the demo set, `doc04` violates **ITEMS_MIN_COUNT**, `doc05` violates **ITEMS_ARRAY_REQUIRED**, and `doc09` violates **CURRENCY_INVALID**. Having a validly typed `totalAmount=0` in `doc04` does **not** allow the empty `items=[]` array to pass.


## 16. PostgreSQL: Iterating Over Each Element of the items Array

A check examining only `items[0]` may miss faulty elements at `items[1]` or beyond. Use `jsonb_array_elements` to iterate over **every element**, capturing positions as **0-based** indices.

To avoid throwing exceptions when `items` is an object/null/missing, expand only nodes whose JSON type is genuinely `array`; shape errors have already been recorded as `ITEMS_ARRAY_REQUIRED` in the previous step.

~~~sql
CREATE TEMP VIEW dq_demo_json_items AS
SELECT
    p.source_record_id,
    e.ordinality::INTEGER-1 AS item_index,
    e.item
FROM dq_demo_json_parsed AS p
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(p.doc->'items')='array'
        THEN p.doc->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(item,ordinality)
WHERE jsonb_typeof(p.doc)='object';
~~~

### 16.1. Element Is Not a JSON Object

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    source_record_id,
    format('$.items[%s]',item_index),
    'ITEM_OBJECT_REQUIRED',
    'Every item must be JSON object'
FROM dq_demo_json_items
WHERE jsonb_typeof(item)<>'object';
~~~

If the array contains `null`, `"abc"`, or a number instead of an object, create only the **ITEM_OBJECT_REQUIRED** finding at that position; rules for `qty/lineNo/sku/unitPrice` inside that element should be `NOT_EVALUATED`.

### 16.2. Fields on Each Item Object

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    i.source_record_id,
    format('$.items[%s].%s',i.item_index,r.field_name),
    r.rule_id,r.reason
FROM dq_demo_json_items AS i
CROSS JOIN LATERAL (
    VALUES
    (
      'lineNo','ITEM_LINE_NO_INVALID',
      pg_temp.is_positive_integer(i.item->'lineNo'),
      'lineNo must be positive integer'
    ),
    (
      'sku','ITEM_SKU_INVALID',
      COALESCE(
        jsonb_typeof(i.item->'sku')='string'
        AND btrim(i.item->>'sku')<>'',FALSE
      ),
      'sku must be nonblank string'
    ),
    (
      'qty','ITEM_QTY_INVALID',
      pg_temp.is_positive_integer(i.item->'qty'),
      'qty must be positive integer'
    ),
    (
      'unitPrice','ITEM_UNIT_PRICE_INVALID',
      pg_temp.is_nonnegative_integer(i.item->'unitPrice'),
      'unitPrice must be nonnegative integer VND'
    )
) AS r(field_name,rule_id,is_valid,reason)
WHERE jsonb_typeof(i.item)='object'
  AND NOT r.is_valid;
~~~

Result: `doc06` gets finding `$.items[0].qty` with **ITEM_QTY_INVALID** because `"2"` is a string. `doc05` produces no false item errors: its root `items` is not an array, so the expansion query has no elements to check.

### 16.3. Checking Duplicate lineNo per Document

~~~sql
WITH valid_lines AS (
    SELECT
        source_record_id,
        (item->>'lineNo')::NUMERIC AS line_no,
        item_index
    FROM dq_demo_json_items
    WHERE jsonb_typeof(item)='object'
      AND pg_temp.is_positive_integer(item->'lineNo')
),
duplicates AS (
    SELECT
        source_record_id,line_no,
        COUNT(*) AS occurrences
    FROM valid_lines
    GROUP BY source_record_id,line_no
    HAVING COUNT(*)>1
)
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    source_record_id,'$.items',
    'ITEM_LINE_NO_DUPLICATE',
    format('lineNo %s appears %s times',
           line_no,occurrences)
FROM duplicates;
~~~

Result: `doc07` gets **ITEM_LINE_NO_DUPLICATE** because two items share `lineNo=1`. Even though each item has a different `sku` and price, **`lineNo` values must be unique per order**. If the same `lineNo` appears three times, the number of duplicate pairs may exceed one; metrics must state clearly whether they count **duplicate value groups**, **elements in groups**, or **duplicate pairs**.

## 17. PostgreSQL: Reconciling Total Amount Only When Prerequisites Are Met

A document with `qty="2"` lacks **properly typed** data to evaluate the total rule. Do not replace the invalid string with 0 and report `TOTAL_MISMATCH`, as that counts **one type error as two errors**. Instead, record **ITEM_QTY_INVALID=FAIL** and **TOTAL_CHECK=NOT_EVALUATED**.

### 17.1. Computing Validity Flags and Line Amounts

~~~sql
CREATE TEMP VIEW dq_demo_json_item_checks AS
SELECT
    i.source_record_id,i.item_index,i.item,
    COALESCE(
      jsonb_typeof(i.item)='object'
      AND pg_temp.is_positive_integer(i.item->'lineNo')
      AND COALESCE(
        jsonb_typeof(i.item->'sku')='string'
        AND btrim(i.item->>'sku')<>'',FALSE
      )
      AND pg_temp.is_positive_integer(i.item->'qty')
      AND pg_temp.is_nonnegative_integer(
        i.item->'unitPrice'
      ),
      FALSE
    ) AS item_is_valid,
    CASE
      WHEN pg_temp.is_positive_integer(i.item->'qty')
       AND pg_temp.is_nonnegative_integer(
           i.item->'unitPrice'
       )
      THEN
        (i.item->>'qty')::NUMERIC
        * (i.item->>'unitPrice')::NUMERIC
      ELSE NULL
    END AS computed_line_amount_vnd
FROM dq_demo_json_items AS i;
~~~

**`CASE` guards the numeric cast**: multiply only when the validator has confirmed suitable JSON numbers. Do not run `COALESCE((item->>'qty')::numeric,0)` on every node, because non-numeric strings can cause SQL errors or be coerced improperly against business rules.

### 17.2. Comparing Totals When All Items Are Valid

~~~sql
WITH rollup AS (
    SELECT
        source_record_id,
        COUNT(*) AS item_count,
        COUNT(*) FILTER (
          WHERE NOT item_is_valid
        ) AS invalid_item_count,
        SUM(computed_line_amount_vnd)
          AS calculated_total_vnd
    FROM dq_demo_json_item_checks
    GROUP BY source_record_id
),
eligible AS (
    SELECT
        p.source_record_id,
        r.calculated_total_vnd,
        (p.doc#>>'{summary,totalAmount}')::NUMERIC
          AS declared_total_vnd
    FROM dq_demo_json_parsed AS p
    JOIN rollup AS r
      ON r.source_record_id=p.source_record_id
    WHERE jsonb_typeof(p.doc->'items')='array'
      AND r.item_count>0
      AND r.invalid_item_count=0
      AND jsonb_typeof(p.doc->'summary')='object'
      AND pg_temp.is_nonnegative_integer(
          p.doc#>'{summary,totalAmount}'
      )
)
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    source_record_id,
    '$.summary.totalAmount',
    'TOTAL_MISMATCH',
    format(
      'Calculated %s VND but declared %s VND',
      calculated_total_vnd,declared_total_vnd
    )
FROM eligible
WHERE calculated_total_vnd<>declared_total_vnd;
~~~

Result: only `doc08` has **TOTAL_MISMATCH**:

\[
2\times90000=180000\text{ VND}
\]

yet `totalAmount=150000`; a discrepancy of **30,000 VND**.

For `doc07`, although `lineNo` is duplicated, each line has valid types and the sum \(\,100000+2\times30000=160000\,\) matches, so the only error is **duplicate line by key**. If policy considers a duplicate `lineNo` to render the sum meaningless for business, TOTAL_CHECK can be assigned `NOT_EVALUATED` instead of PASS; dependencies must be explicitly defined.

**Limitation:** in real systems with VAT, discounts, fees, refunds, or multiple currencies, `totalAmount` does not necessarily equal \(\sum qty\times unitPrice\). You must pin the **formula version, unit/currency, and rounding policy**; this example chooses one simple formula for illustration.

## 18. PostgreSQL: Detecting Duplicate documentId Across Documents

Raw `doc01` and `doc10` share `documentId="ORD-101"` with different contents. This is a **business key uniqueness conflict between two raw records**, not a duplicate JSON object key.

**Illustrative counting** policy: the later arrival by `ingest_seq` receives the finding; the earlier one is kept as a candidate. Production must compare source version, idempotency key, event time, authority, and correction intent before selecting which record is canonical.

~~~sql
WITH ranked AS (
    SELECT
        source_record_id,
        doc->>'documentId' AS document_id,
        ROW_NUMBER() OVER (
          PARTITION BY source_system,tenant_id,
                       doc->>'documentId'
          ORDER BY ingest_seq
        ) AS occurrence_rank
    FROM dq_demo_json_parsed
    WHERE jsonb_typeof(doc)='object'
      AND jsonb_typeof(doc->'documentId')='string'
      AND (doc->>'documentId') ~ '^ORD-[0-9]{3}$'
)
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    source_record_id,
    '$.documentId','DUPLICATE_DOCUMENT_ID',
    'Later arrival reuses documentId in same source/tenant'
FROM ranked
WHERE occurrence_rank>1;
~~~

Result: `doc10` receives **DUPLICATE_DOCUMENT_ID**. If a KPI counts **every record participating in a duplicate ID group**, the record count is **2** (`doc01`, `doc10`); if it counts **excess later occurrences**, the count is **1**. Choose the right grain and sample denominator.

**Do not use `DISTINCT documentId` to silently drop duplicates**: this hides conflicts and may discard a valid correction.

## 19. PostgreSQL: Findings and KPIs After All Steps

~~~sql
SELECT
    source_record_id,json_path,rule_id,reason
FROM dq_demo_json_findings
ORDER BY source_record_id,rule_id;
~~~

Expected result:

| source_record_id | json_path | rule_id |
|---|---|---|
| doc02 | `$.customer.address.countryCode` | COUNTRY_CODE_INVALID |
| doc03 | `$.customer` | CUSTOMER_OBJECT_REQUIRED |
| doc04 | `$.items` | ITEMS_MIN_COUNT |
| doc05 | `$.items` | ITEMS_ARRAY_REQUIRED |
| doc06 | `$.items[0].qty` | ITEM_QTY_INVALID |
| doc07 | `$.items` | ITEM_LINE_NO_DUPLICATE |
| doc08 | `$.summary.totalAmount` | TOTAL_MISMATCH |
| doc09 | `$.summary.currency` | CURRENCY_INVALID |
| doc10 | `$.documentId` | DUPLICATE_DOCUMENT_ID |
| doc11 | `$` | JSON_SYNTAX |

### 19.1. Generating Quality Status per Raw Record

~~~sql
CREATE TEMP VIEW dq_demo_json_document_status AS
SELECT
    r.source_record_id,
    p.doc IS NOT NULL AS parse_success,
    COUNT(f.rule_id) AS finding_count,
    CASE
      WHEN COUNT(f.rule_id)=0 THEN 'PASS'
      ELSE 'FAIL'
    END AS quality_status
FROM dq_demo_json_raw AS r
JOIN dq_demo_json_parsed AS p
  ON p.source_record_id=r.source_record_id
LEFT JOIN dq_demo_json_findings AS f
  ON f.source_record_id=r.source_record_id
GROUP BY r.source_record_id,p.doc;

SELECT *
FROM dq_demo_json_document_status
ORDER BY source_record_id;
~~~

`doc01` and `doc12` PASS; the others FAIL. **This aggregation is specific to the demo dataset** where all necessary rules ran and no reference source failed. In production, **zero findings does not automatically equal PASS** if the validator lacks coverage, did not run enough rules, or external references were unavailable. You must store evaluation manifest/run status and distinguish UNKNOWN and NOT_EVALUATED.

### 19.2. Measuring Parse Success and Document Pass

~~~sql
SELECT
    COUNT(*) AS raw_documents,
    COUNT(*) FILTER (
      WHERE parse_success
    ) AS parsed_count,
    COUNT(*) FILTER (
      WHERE quality_status='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
      WHERE quality_status='FAIL'
    ) AS fail_count,
    SUM(finding_count) AS finding_total,
    ROUND(
      100.0 * COUNT(*) FILTER (WHERE parse_success)
      / NULLIF(COUNT(*),0),2
    ) AS parse_success_pct,
    ROUND(
      100.0 * COUNT(*) FILTER (
          WHERE quality_status='PASS'
      ) / NULLIF(COUNT(*),0),2
    ) AS document_pass_pct
FROM dq_demo_json_document_status;
~~~

Result:

| raw_documents | parsed_count | pass_count | fail_count | finding_total | parse_success_pct | document_pass_pct |
|---:|---:|---:|---:|---:|---:|---:|
| **12** | **11** | **2** | **10** | **10** | **91.67** | **16.67** |

**The PASS rate over all raw** is \(2/12\approx16.67\%\). The **conditional pass rate** over parseable documents is \(2/11\approx18.18\%\). The two denominators differ; do not publish only the prettier number while omitting malformed records.

~~~sql
SELECT
    rule_id,
    COUNT(*) AS findings,
    COUNT(DISTINCT source_record_id)
      AS affected_documents
FROM dq_demo_json_findings
GROUP BY rule_id
ORDER BY rule_id;
~~~

The sample set has **10 distinct `rule_id`s**, one finding per rule. In practice, one document may fail multiple elements and multiple independent rules; **finding count** and **affected-document count** are usually unequal.

### 19.3. Mapping to Quality Dimensions

| Rule group | Quality dimension |
|---|---|
| JSON_SYNTAX, ROOT_OBJECT_REQUIRED | Validity/structural integrity |
| CUSTOMER/COUNTRY_CODE/ITEMS_MIN_COUNT | Completeness + validity |
| ITEM_QTY, ITEM_UNIT_PRICE, CURRENCY | Validity/domain |
| ITEM_LINE_NO_DUPLICATE, DUPLICATE_DOCUMENT_ID | Uniqueness |
| TOTAL_MISMATCH | Cross-field consistency |
| External Customer/SKU reference | Referential integrity + accuracy |
| CREATED_AT, freshness | Timeliness |
| External master unavailable | UNKNOWN, evaluation coverage |

When building a quality score, one structural error cause should not be penalized multiple times for producing a chain of `NOT_EVALUATED` child rules. Scoring requires declaring **error grain, severity, and dependencies**, rather than just summing finding counts.

## 20. PostgreSQL JSONPath and Indexing Limits

PostgreSQL provides `jsonb_path_exists`, `jsonb_path_query`, `jsonb_array_elements`, and `jsonb_object_keys`. They are useful for profiling but do not replace full custom business validation.

### 20.1. Finding Elements Where qty Is a String

~~~sql
SELECT source_record_id
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'items')='array'
  AND jsonb_path_exists(
    doc,
    '$.items[*] ? (@.qty.type() == "string")'
  )
ORDER BY source_record_id;
~~~

Expected: only `doc06`. When using JSONPath, verify **lax/strict semantics**, configuration, and how missing paths are handled; do not treat "no match" as proof that all fields are valid if the query does not cover shape errors.

### 20.2. Checking Root Properties Outside the Catalog

~~~sql
SELECT
    p.source_record_id,
    k.key_name AS unexpected_root_key
FROM dq_demo_json_parsed AS p
CROSS JOIN LATERAL jsonb_object_keys(
    CASE
      WHEN jsonb_typeof(p.doc)='object'
        THEN p.doc
      ELSE '{}'::jsonb
    END
) AS k(key_name)
WHERE k.key_name NOT IN (
    'documentId','schemaVersion',
    'customer','items','summary','createdAt'
)
ORDER BY p.source_record_id,k.key_name;
~~~

Result: `doc12/sourceTag`. **This is not a FAIL** under the lesson's open V1 schema. For a closed schema, you must state `additionalProperties=false`, version the field catalog, and test backward compatibility before turning on a hard gate.

### 20.3. Indexes Do Not Guarantee JSON Correctness

GIN indexes support certain containment/path queries, expression indexes speed up filtering frequently used properties, and a unique index on the canonical layer's business key can prevent duplicates within a defined scope. However:

- No index automatically proves `sum(qty*unitPrice)=totalAmount`.
- An index on `doc->>'documentId'` does not cover raw malformed records.
- Indexes cannot recover duplicate JSON object keys already normalized away by `jsonb`.
- Creating indexes on arbitrary paths can sharply increase ingestion/storage overhead and cardinality.
- Validation must still read the right **snapshot/version/source/tenant**.

## 21. Nested Data Requires As-Of Accuracy and Reference Checks

Even schema-valid JSON can be wrong in reality:

| Rule | Required Reference Source | Risk if Omitted |
|---|---|---|
| `customerId` exists | Customer master for right tenant/as-of | Wrong customer attribution |
| `sku` valid | Product catalog / effective interval | Expired/discontinued SKU |
| `unitPrice` accurate | Price history, promotions, currency | Internal math matches, price is wrong |
| `totalAmount` accurate | Tax/discount/shipping/rounding contract | Misreported revenue |
| `createdAt` accurate | Source event time, timezone, SLA | Wrong partition/time window |
| `documentId` unique | Source + tenant + document/version | Wrongly merging corrections |

If a reference source is absent, accuracy/referential integrity rules should be `UNKNOWN`, not automatically PASS. If a new schema adds `discounts`, total calculation must use the new **formula version** instead of continuing to apply \(\sum qty\times unitPrice\) to every document.

**Versioning workflow:** retain `raw_schema_version`, `validation_policy_version`, `normalization_version`, `reference_snapshot_id`, `evaluation_run_id`, and `effective_at`. When revalidating historical data under a new rule, create a **new evaluation version**; do not overwrite old decisions in a way that makes reports irreproducible.


## 22. Java 17: Strict Parsing and JSON Tree Validation

**JDK 17 does not provide a full JSON tree parser in its standard library**. This example uses **Jackson 2.x** as an external dependency to:

- Parse JSON via `ObjectMapper.readTree`.
- Enable **STRICT_DUPLICATE_DETECTION** right in the parser, before building a `Map/JsonNode`.
- Preserve numbers via `BigDecimal` and compute amounts with `BigInteger` to avoid `double` in monetary checks.
- Distinguish `MissingNode/null`, wrong types, and omitted fields.
- Emit `Finding(path,ruleId)` without generating child errors when the parent has the wrong shape.
- Classify duplicate `documentId`s by raw order within an assumed **single source/tenant**.

Example Maven dependency:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.3</version>
  </dependency>
</dependencies>
~~~

This is an **illustrative version**; in real runs use an organization-approved Jackson version, check security advisories, and pin versions via BOM/dependency lock. The Java class below assumes a fixed source/tenant `ORDER_API/T1` for all 12 raw documents; multi-tenant environments must include the namespace in the uniqueness key.

### 22.1. Java 17 Validator and Sample Data

Save the `NestedJsonQualityDemo.java` class in a project with the Jackson dependency.

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigInteger;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class NestedJsonQualityDemo {
    static final ObjectMapper MAPPER = new ObjectMapper(
        JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build());

    static {
        MAPPER.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
    }

    static final Pattern DOC_ID =
        Pattern.compile("^ORD-[0-9]{3}$");

    static final Pattern OFFSET_TIME = Pattern.compile(
        "^[0-9]{4}-[0-9]{2}-[0-9]{2}T" +
        "[0-9]{2}:[0-9]{2}:[0-9]{2}" +
        "(Z|[+-][0-9]{2}:[0-9]{2})$");

    record Raw(String recordId, String json) {}
    record Finding(String path, String ruleId) {}

    record Verdict(
        boolean parsed, boolean totalEvaluated,
        List<Finding> findings
    ) {
        Verdict {
            findings = List.copyOf(findings);
        }
        boolean pass() {
            return findings.isEmpty();
        }
    }

    static void add(
        List<Finding> errors, String path, String rule
    ) {
        errors.add(new Finding(path,rule));
    }

    static boolean textNotBlank(JsonNode n) {
        return n != null && n.isTextual()
            && !n.asText().isBlank();
    }

    static BigInteger integerOrNull(JsonNode n) {
        if (n == null || !n.isNumber()) {
            return null;
        }
        try {
            return n.decimalValue().toBigIntegerExact();
        } catch (ArithmeticException ex) {
            return null;
        }
    }

    static boolean positive(JsonNode n) {
        BigInteger x = integerOrNull(n);
        return x != null && x.signum() > 0;
    }

    static boolean nonnegative(JsonNode n) {
        BigInteger x = integerOrNull(n);
        return x != null && x.signum() >= 0;
    }

    static boolean dateWithOffset(JsonNode n) {
        if (n == null || !n.isTextual()
            || !OFFSET_TIME.matcher(n.asText()).matches()) {
            return false;
        }
        try {
            OffsetDateTime.parse(
                n.asText(),DateTimeFormatter.ISO_OFFSET_DATE_TIME);
            return true;
        } catch (DateTimeParseException ex) {
            return false;
        }
    }

    static Verdict validate(Raw raw, Set<String> seenIds) {
        List<Finding> errors = new ArrayList<>();
        JsonNode root;
        try {
            root = MAPPER.readTree(raw.json());
        } catch (JsonProcessingException ex) {
            add(errors,"$","JSON_PARSE_REJECTED");
            return new Verdict(false,false,errors);
        }

        if (root == null || !root.isObject()) {
            add(errors,"$","ROOT_OBJECT_REQUIRED");
            return new Verdict(true,false,errors);
        }

        JsonNode docId = root.get("documentId");
        if (!textNotBlank(docId)
            || !DOC_ID.matcher(docId.asText()).matches()) {
            add(errors,"$.documentId","DOCUMENT_ID_INVALID");
        } else if (!seenIds.add(docId.asText())) {
            add(errors,"$.documentId","DUPLICATE_DOCUMENT_ID");
        }

        JsonNode schema = root.get("schemaVersion");
        if (schema == null || !schema.isTextual()
            || !"1.0".equals(schema.asText())) {
            add(errors,"$.schemaVersion",
                "SCHEMA_VERSION_UNSUPPORTED");
        }

        JsonNode customer = root.get("customer");
        if (customer == null || !customer.isObject()) {
            add(errors,"$.customer","CUSTOMER_OBJECT_REQUIRED");
        } else {
            if (!textNotBlank(customer.get("customerId"))) {
                add(errors,"$.customer.customerId",
                    "CUSTOMER_ID_INVALID");
            }

            JsonNode address = customer.get("address");
            if (address == null || !address.isObject()) {
                add(errors,"$.customer.address",
                    "ADDRESS_OBJECT_REQUIRED");
            } else {
                JsonNode country = address.get("countryCode");
                if (country == null || !country.isTextual()
                    || !"VN".equals(country.asText())) {
                    add(errors,
                        "$.customer.address.countryCode",
                        "COUNTRY_CODE_INVALID");
                }
            }
        }

        JsonNode items = root.get("items");
        boolean canCheckTotal = false;
        BigInteger computed = BigInteger.ZERO;

        if (items == null || !items.isArray()) {
            add(errors,"$.items","ITEMS_ARRAY_REQUIRED");
        } else if (items.size() == 0) {
            add(errors,"$.items","ITEMS_MIN_COUNT");
        } else {
            canCheckTotal = true;
            Set<BigInteger> lineNumbers = new HashSet<>();

            for (int i=0; i<items.size(); i++) {
                JsonNode item = items.get(i);
                String path = "$.items[" + i + "]";

                if (!item.isObject()) {
                    add(errors,path,"ITEM_OBJECT_REQUIRED");
                    canCheckTotal = false;
                    continue;
                }

                JsonNode line = item.get("lineNo");
                if (!positive(line)) {
                    add(errors,path+".lineNo",
                        "ITEM_LINE_NO_INVALID");
                    canCheckTotal = false;
                } else if (!lineNumbers.add(integerOrNull(line))) {
                    add(errors,"$.items",
                        "ITEM_LINE_NO_DUPLICATE");
                }

                if (!textNotBlank(item.get("sku"))) {
                    add(errors,path+".sku","ITEM_SKU_INVALID");
                    canCheckTotal = false;
                }

                JsonNode qty = item.get("qty");
                JsonNode price = item.get("unitPrice");
                boolean qtyValid = positive(qty);
                boolean priceValid = nonnegative(price);

                if (!qtyValid) {
                    add(errors,path+".qty","ITEM_QTY_INVALID");
                    canCheckTotal = false;
                }
                if (!priceValid) {
                    add(errors,path+".unitPrice",
                        "ITEM_UNIT_PRICE_INVALID");
                    canCheckTotal = false;
                }
                if (qtyValid && priceValid) {
                    BigInteger lineAmount =
                        integerOrNull(qty).multiply(
                            integerOrNull(price));
                    computed = computed.add(lineAmount);
                }
            }
        }

        JsonNode summary = root.get("summary");
        boolean validDeclaredTotal = false;
        BigInteger declared = null;

        if (summary == null || !summary.isObject()) {
            add(errors,"$.summary",
                "SUMMARY_OBJECT_REQUIRED");
        } else {
            JsonNode currency = summary.get("currency");
            if (currency == null || !currency.isTextual()
                || !"VND".equals(currency.asText())) {
                add(errors,"$.summary.currency",
                    "CURRENCY_INVALID");
            }

            JsonNode amount = summary.get("totalAmount");
            validDeclaredTotal = nonnegative(amount);
            if (!validDeclaredTotal) {
                add(errors,"$.summary.totalAmount",
                    "TOTAL_AMOUNT_INVALID");
            } else {
                declared = integerOrNull(amount);
            }
        }

        boolean totalEvaluated =
            canCheckTotal && validDeclaredTotal;

        if (totalEvaluated && !computed.equals(declared)) {
            add(errors,"$.summary.totalAmount",
                "TOTAL_MISMATCH");
        }

        if (!dateWithOffset(root.get("createdAt"))) {
            add(errors,"$.createdAt","CREATED_AT_INVALID");
        }

        return new Verdict(true,totalEvaluated,errors);
    }

    // Fixture helpers for known constant data only.
    // Do not use string concatenation with untrusted raw input.
    static String customer(
        String id,String addressJson,String extra
    ) {
        return "{\"customerId\":\"" + id +
            "\",\"address\":" + addressJson + extra + "}";
    }

    static String item(
        int lineNo,String sku,String qtyJson,
        long price,String extra
    ) {
        return "{\"lineNo\":" + lineNo +
            ",\"sku\":\"" + sku +
            "\",\"qty\":" + qtyJson +
            ",\"unitPrice\":" + price + extra + "}";
    }

    static String items(String... elements) {
        return "[" + String.join(",",elements) + "]";
    }

    static String doc(
        String id,String customerJson,String itemJson,
        String currency,long total,int minute,String extra
    ) {
        String created = String.format(
            Locale.ROOT,
            "2026-12-09T09:%02d:00+07:00",minute);
        return "{\"documentId\":\"" + id +
            "\",\"schemaVersion\":\"1.0\"" +
            ",\"customer\":" + customerJson +
            ",\"items\":" + itemJson +
            ",\"summary\":{\"currency\":\"" +
            currency + "\",\"totalAmount\":" + total + "}" +
            ",\"createdAt\":\"" + created + "\"" +
            extra + "}";
    }

    static List<Raw> fixtures() {
        String vn = "{\"countryCode\":\"VN\"}";
        return List.of(
            new Raw("doc01",doc(
                "ORD-101",
                customer("C-101",
                    "{\"countryCode\":\"VN\"," +
                    "\"postalCode\":\"700000\"}",""),
                items(
                    item(1,"SKU-01","2",120000,""),
                    item(2,"SKU-02","1",60000,"")),
                "VND",300000,0,"")),

            new Raw("doc02",doc(
                "ORD-102",customer("C-102","{}",""),
                items(item(1,"SKU-03","1",80000,"")),
                "VND",80000,1,"")),

            new Raw("doc03",doc(
                "ORD-103","null",
                items(item(1,"SKU-04","1",110000,"")),
                "VND",110000,2,"")),

            new Raw("doc04",doc(
                "ORD-104",customer("C-104",vn,""),
                items(),"VND",0,3,"")),

            new Raw("doc05",doc(
                "ORD-105",customer("C-105",vn,""),
                item(1,"SKU-05","1",50000,""),
                "VND",50000,4,"")),

            new Raw("doc06",doc(
                "ORD-106",customer("C-106",vn,""),
                items(item(1,"SKU-06","\"2\"",50000,"")),
                "VND",100000,5,"")),

            new Raw("doc07",doc(
                "ORD-107",customer("C-107",vn,""),
                items(
                    item(1,"SKU-07","1",100000,""),
                    item(1,"SKU-08","2",30000,"")),
                "VND",160000,6,"")),

            new Raw("doc08",doc(
                "ORD-108",customer("C-108",vn,""),
                items(item(1,"SKU-09","2",90000,"")),
                "VND",150000,7,"")),

            new Raw("doc09",doc(
                "ORD-109",customer("C-109",vn,""),
                items(item(1,"SKU-10","1",75000,"")),
                "USD",75000,8,"")),

            new Raw("doc10",doc(
                "ORD-101",customer("C-110",vn,""),
                items(item(1,"SKU-11","1",120000,"")),
                "VND",120000,9,"")),

            new Raw("doc11",
                "{\"documentId\":\"ORD-111\"," +
                "\"customer\":{\"customerId\":\"C-111\"}"),

            new Raw("doc12",doc(
                "ORD-112",customer("C-112",vn,
                    ",\"loyaltyTier\":\"GOLD\""),
                items(item(1,"SKU-12","3",40000,
                    ",\"note\":\"promotion\"")),
                "VND",120000,11,
                ",\"sourceTag\":\"WEB\""))
        );
    }

    public static void main(String[] args) {
        Set<String> seenIds = new LinkedHashSet<>();
        int rawCount = 0, parsed = 0, passed = 0;
        int findingCount = 0, totalChecked = 0;

        for (Raw raw : fixtures()) {
            Verdict v = validate(raw,seenIds);
            rawCount++;

            if (v.parsed()) parsed++;
            if (v.pass()) passed++;
            if (v.totalEvaluated()) totalChecked++;
            findingCount += v.findings().size();

            System.out.println(
                raw.recordId() + " " +
                (v.pass() ? "PASS " : "FAIL ") +
                v.findings().stream()
                    .map(Finding::ruleId)
                    .toList());
        }

        System.out.printf(
            Locale.ROOT,
            "raw=%d parsed=%d pass=%d fail=%d " +
            "findings=%d total_check_evaluated=%d " +
            "total_check_not_evaluated=%d%n",
            rawCount,parsed,passed,rawCount-passed,
            findingCount,totalChecked,rawCount-totalChecked);
    }
}
~~~

### 22.2. Expected Output

~~~text
doc01 PASS []
doc02 FAIL [COUNTRY_CODE_INVALID]
doc03 FAIL [CUSTOMER_OBJECT_REQUIRED]
doc04 FAIL [ITEMS_MIN_COUNT]
doc05 FAIL [ITEMS_ARRAY_REQUIRED]
doc06 FAIL [ITEM_QTY_INVALID]
doc07 FAIL [ITEM_LINE_NO_DUPLICATE]
doc08 FAIL [TOTAL_MISMATCH]
doc09 FAIL [CURRENCY_INVALID]
doc10 FAIL [DUPLICATE_DOCUMENT_ID]
doc11 FAIL [JSON_PARSE_REJECTED]
doc12 PASS []
raw=12 parsed=11 pass=2 fail=10 findings=10 total_check_evaluated=8 total_check_not_evaluated=4
~~~

**Intentional difference:** SQL names doc11's error `JSON_SYNTAX`, whereas Java uses `JSON_PARSE_REJECTED` covering both syntax errors and **duplicate object keys rejected by the strict parser**. In production, use deeper classification codes (`JSON_SYNTAX`, `DUPLICATE_JSON_OBJECT_KEY`, `UNSUPPORTED_NUMBER`, `LIMIT_EXCEEDED`) based on the parser error type, rather than substring matching on exception messages.

### 22.3. Comparing Java and PostgreSQL

| Aspect | PostgreSQL | Java 17 / Jackson |
|---|---|---|
| Syntax/tree | `try_parse_jsonb` | `readTree` |
| Duplicate keys inside an object | `jsonb` normalizes, full evidence lost | `STRICT_DUPLICATE_DETECTION` before tree construction |
| Nested paths | `#>`, `#>>`, `jsonb_array_elements` | `get`, `at`, array iteration |
| Numeric | `NUMERIC` | `BigInteger/BigDecimal` |
| Missing/null | `?`, `jsonb_typeof`, SQL NULL | `get==null`, `isNull()` |
| Cross-document uniqueness | `ROW_NUMBER` per scope, DB unique index on canonical | In-memory `Set` for single demo run only |
| Dependency | WHERE/CASE to block invalid child calculations | Parent shape guard and `totalEvaluated` |
| Production durability | DB transaction/outbox | Requires DB/sink transaction, not just in-memory |

Both yield **12 raw, 11 parseable, 2 PASS, 10 FAIL, 10 findings**. Java has **8 documents meeting prerequisites to evaluate the total**, with 4 documents `NOT_EVALUATED` for this rule (`doc04`, `doc05`, `doc06`, `doc11`). **`NOT_EVALUATED` does not mean `TOTAL_MISMATCH` FAIL**.

### 22.4. Test Case for Duplicate Object Key

Test a separate input:

~~~json
{"customerId":"C-100","customerId":"C-999"}
~~~

Jackson in strict mode must **reject at parse time**, because the object contains the same property name twice. PostgreSQL `jsonb` no longer retains full duplicate-key evidence after conversion; if forbidden by the contract, check directly at the raw/parser layer.

### 22.5. Limitations of the Illustrative Code

- An in-memory `Set` in Java is not synchronized across multiple processes/workers and **does not guarantee system-wide uniqueness**. A canonical unique key by `source,tenant,documentId,version` is needed.
- No depth/bytes/numeric-digit limits are enforced in the fixture; production must configure **parser constraints/size budgets** to prevent memory/CPU exhaustion.
- Does not handle stream backpressure, retries, reference outages, or multi-tenant namespaces in the demo program.
- Do not treat a successful schema check run as proof of **reference accuracy**.
- The `doc()` string-concatenation helper is only for **constant lesson fixtures**; when generating JSON from real input, use a serializer rather than string concatenation prone to escaping/injection bugs.
- Financial figures use integer VND per the lesson contract; decimals or other currencies must have a versioned unit/scale/rounding policy.


## 23. JSON Depth, Large Arrays, and Resource Safety

A JSON document can contain thousands of nested objects, millions of array elements, or a very long number. **A logically correct validator can still cause operational failures** without input size/structure controls.

| Risk | Consequence | Control |
|---|---|---|
| **Deep nesting** | Parser/recursive validator may exhaust stack or CPU | Max nesting depth, traversal budget |
| **Very long array** | Many rows after `jsonb_array_elements`, memory/spill | Max elements, streaming parse, chunking |
| **Very long string** | Inflated heap/log size; sensitive data exposure | Max code points/bytes and redaction |
| **Numbers with huge exponents** | Numeric overflow, CPU/memory cost | Limit numeric magnitude/digits |
| **Duplicate keys inside object** | Value overwritten by parser / ambiguity | Strict parser directly on raw |
| **Unknown property names** | Schema drift or unvalidated nested objects | Unknown-field policy/version |
| **Unbounded recursion** | Validator loops over many steps, timeout | Depth/visit budget, cancellation |
| **High-cardinality paths** | Findings and metrics explode | Cap findings, group reason codes |
| **Over-compressed payload** | Decompression causes resource exhaustion | Limit decompressed bytes, compression ratio |
| **Wrong input encoding** | JSON parse/Unicode corruption | UTF-8 contract, byte-level check |
| **Path injection in logs** | Hard-to-query logs/search, PII exposure risk | Canonical JSON Pointer, safe encoding |
| **Unbounded quarantine** | Rising storage and security cost | Retention, sampling, owner, and quota |

### 23.1. JSON Object Tree vs. Reference Graph

A parsed JSON tree contains no pointer cycles like an object graph in the Java heap: it is a finite hierarchical structure. However, a document can contain `parentId`, `childIds`, or references to other records, creating a **logical relationship graph** that may contain cycles:

~~~json
{
  "nodes": [
    {"id":"A","parentId":"B"},
    {"id":"B","parentId":"A"}
  ]
}
~~~

Both nodes have valid shapes, yet the hierarchy has a cycle. To check **acyclic ancestry**, build the graph by ID and verify reachability/cycles or use a recursive query with a visited set; **JSON Schema type string alone is insufficient**. Define handling for dangling parents, multi-parents, root count, max depth, and business hierarchy boundaries.

### 23.2. Do Not Use Regex to Parse JSON

A regex searching for `"qty":` can fail when:

- The field sits inside another nested object.
- A string contains escaped quotes, backslashes, or literal text `"qty":`.
- `qty` appears multiple times with different meanings.
- Whitespace formatting, newlines, or key order changes.
- The input has duplicate JSON keys where regex lacks parser semantics.

Regex is only appropriate for **string values after parsing** (such as `documentId` pattern matching), not as a replacement for a full-document parser and schema validator.

### 23.3. Minimum Production Budgets

A policy may declare:

~~~text
max_document_bytes
max_decompressed_bytes
max_nesting_depth
max_array_elements
max_total_nodes
max_string_length
max_numeric_digits
max_validation_millis
max_findings_per_document
max_quarantine_storage_bytes
~~~

These fields are illustrative configuration; actual values must be determined through workload tests and SLAs. When a budget is exceeded, report **LIMIT_EXCEEDED** (or **UNKNOWN** if rules did not complete); **do not** automatically mark PASS just because no error was found before timeout.

## 24. Post-Validation Processing Design and Recoverability

~~~mermaid
flowchart TD
    A["Raw JSON bytes + source metadata"] --> B["Parser limits + strict duplicate key"]
    B -- "Syntax/parse rejected" --> Q["Quarantine raw + parser reason"]
    B -- "Parsed" --> C["Schema and nested structural checks"]
    C --> D["Item/cardinality/uniqueness checks"]
    D --> E["Cross-field consistency checks"]
    E --> F{"External reference available?"}
    F -- "No" --> U["UNKNOWN + retry/reference SLA"]
    F -- "Yes" --> G["Domain accuracy + temporal reference"]
    G --> H{"Required rules complete/pass?"}
    H -- "No" --> R["Findings + remediation review"]
    H -- "Yes" --> P["Approved canonical version + lineage"]
    R --> S["Source correction or reviewed normalization"]
    S --> B
    U --> F
    P --> M["Quality metrics + downstream monitoring"]
~~~

**Do not alter raw JSON just to make dashboards hit 100%**. A processing flow should:

1. Preserve raw bytes/encoding and source identity unchanged.
2. Parse within limits, attaching parser version and error class.
3. Validate schema according to `schemaVersion`, from parent to child.
4. Evaluate cross-field checks only when prerequisites are met.
5. Verify external references as-of if required by the contract.
6. Emit findings with `rule_id`, `json_path`, reason, and severity.
7. Record `PASS/FAIL/UNKNOWN` decisions along with **rule coverage**.
8. Keep failing records in quarantine, not exposed as canonical PASS.
9. When the source sends a fix or an approved correction arrives, create a **new canonical/evaluation version**.
10. If downstream has already consumed an old version, backfill/restate along lineage.

### 24.1. Minimum Metadata

~~~text
raw_record_id
source_system
tenant_id
source_offset_or_message_id
raw_payload_hash
ingested_at
parsed_document_id
raw_schema_version
parser_version
validator_policy_version
normalization_version
reference_snapshot_id
validation_run_id
evaluated_at
validation_status
evaluated_rule_count
required_rule_count
not_evaluated_rules
finding_ids
canonical_document_version
approved_by
published_at
supersedes_version
~~~

**Audit and retention must not be tied to cache/parser TTL.** Retained raw data may require protection under privacy/legal retention; derived results can be reproduced per snapshot/rule version; a temporary JSONB cache can expire earlier without deleting evidence.

### 24.2. Format Repair Differs from Guessing Facts

If a producer sends `"qty":"2"`:

- The parser sees a JSON string, so the numeric rule **FAILS**.
- A **contracted normalization** step may convert digit strings to integer 2, while retaining raw `"2"`, method/version, and audit trail.
- If the value is `"2O"` with the letter O or `"two"`, do not guess 20 or 2.
- If the field is a **payment amount, tax number, or beneficiary ID**, do not impute/guess to substitute for business evidence.
- When `countryCode` is omitted, do not default to `VN` just because most orders come from Vietnam if the schema requires real customer information.

**Automated rules should prioritize provable corrections with a rollback path.** Completeness improvements on derived columns must not be reported as raw-source completeness.

## 25. Quality Metrics and Evaluation Scope

| KPI | Formula / Unit | Denominator and Limitations |
|---|---|---|
| **Parse success rate** | Parseable raw / total raw | Includes malformed raw in denominator |
| **Root-shape validity** | Object roots / parsed roots | Does not imply all nested fields are valid |
| **Structural pass rate** | Docs passing schema/shape / scored docs | State policy and reference scope |
| **Document overall pass rate** | PASS docs / all eligible raw docs | Requires complete rule coverage |
| **Nested required-field completeness** | Present & valid required paths / expected required paths | Must define parent-not-applicable |
| **Items array validity** | Documents with valid `items` array / scoped docs | Empty array is a separate cardinality violation |
| **Item element validity** | Items passing type/domain / actually evaluated items | Missing/unparsed elements must not vanish |
| **Duplicate lineNo group rate** | Documents/groups with duplicate lineNo / scoped documents/groups | Distinct from duplicate object keys |
| **Duplicate document IDs** | Duplicate business keys / distinct business keys | Or count excess late arrivals; state grain clearly |
| **Cross-field total mismatch** | TOTAL_MISMATCH / docs eligible for total check | Excludes NOT_EVALUATED |
| **External reference coverage** | Docs with reliable master snapshot / docs needing reference | Missing reference → UNKNOWN |
| **Evaluation coverage** | Required rules evaluated / applicable required rules | Not synonymous with PASS |
| **Quarantine rate** | Held raw docs / received raw docs | Separate syntax/structure/business |
| **Schema version drift** | Unsupported version / raw docs | By source/producer |
| **Nested-path error P95** | Distribution of findings / affected document | Can be skewed by parent error cascades |
| **Time-to-repair** | Resolution time − detection time | Error handling timeliness |
| **Downstream revalidation coverage** | Retested outputs / affected outputs | Not just current table |

### 25.1. KPIs from the 12-Document Example

\[
\mathrm{ParseSuccess}
=\frac{11}{12}\times100
=\boxed{91.67\%}.
\]

\[
\mathrm{DocumentPass}
=\frac{2}{12}\times100
=\boxed{16.67\%}.
\]

\[
\mathrm{ConditionalPassGivenParsed}
=\frac2{11}\times100
\approx\boxed{18.18\%}.
\]

Total `items` actually expanded from documents containing an array is **11 elements**. Only **one item** has a wrong `qty` type in this set (`doc06`); `doc07` has a duplicate `lineNo` across **two items**, though each individual element is type-valid. An item-level type metric might be **10/11 items meeting type/domain conditions**, yet that does not mean **10/11 items satisfy all uniqueness/cross-field rules**.

The total-amount rule has **8/12 documents meeting prerequisites**, with **1/8 detecting TOTAL_MISMATCH**; the remaining four documents are **NOT_EVALUATED** for the total rule (`doc04`, `doc05`, `doc06`, `doc11`). Reporting `1/12` as the total mismatch rate without **8/12 coverage** can mislead readers about reliability.

**Do not count one parent-invalid document as dozens of child missing errors.** For dashboard comparison, separately define `required`, `evaluable`, `evaluated`, and `passed` denominators.

### 25.2. Dashboards Must Group by Source and Version

Overall parse pass can mask a new producer breaking all of its payloads. Monitor:

- Source/tenant/endpoint.
- `schemaVersion` and deployment version.
- Business partition/event time and ingestion time.
- Document size/depth/array cardinality.
- `rule_id`/reason code/JSON path.
- Rates of `UNKNOWN`, `NOT_EVALUATED`, `LIMIT_EXCEEDED`.
- Affected documents vs. findings count.
- Last-known-good baseline and cohort drift.
- Incident owner/SLA and post-correction closure rate.

If a new version adds the optional property `sourceTag` in `doc12` and policy permits it, that is **not a schema regression**. If `items` changes from an array to an object like `doc05`, that is **breaking structural drift** requiring an alert.

## 26. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| Treating `JSON.parse` success alone as PASS | Wrong nested shapes/business values slip through | Schema + nested + semantic checks |
| Treating missing properties the same as `null` | Wrong completeness and reason codes | Check existence and type separately |
| Using `#>>` and forgetting to check JSON type | String `"2"` gets coerced into a number | Type gate before casting |
| Checking only `items[0]` | Misses errors in later elements | Iterate through the entire array |
| Not checking empty arrays | `items=[]` passes because sum is 0 | Enforce `minItems` per contract |
| Using `uniqueItems` to catch `lineNo` | Two distinct objects with same `lineNo` slip through | Group by `lineNo` |
| Ingesting into JSONB before checking duplicate object keys | Parser already discarded duplicate info | Raw + strict parser |
| Using `DISTINCT documentId` to drop conflicts | Loses redelivery/version evidence | Scope, version, payload comparison |
| Implicitly treating `"USD"` as VND | Wrong currency unit and totals | Currency enum + conversion policy |
| Using `double` to sum money | Floating-point/rounding inaccuracies | NUMERIC/BigDecimal/BigInteger |
| Calculating total after invalid `qty` type | Causes SQL error or false finding | Parent/dependency gating |
| Calling `NOT_EVALUATED` a PASS | Masks missing evaluation coverage | Track run/rule coverage |
| Null parent producing dozens of child errors | Skews scores and triage | Emit parent FAIL, child SKIP |
| No limits on nesting/array size | CPU/memory exhaustion | Parsing budgets |
| Treating enum pass as accuracy pass | Values may contradict source truth | External authority/reference |
| Picking latest schema for old documents | Replay is non-reproducible | Pin schema/policy/as-of |
| Rejecting all extra fields | Breaks backward compatibility | Unknown-field policy/version |
| Accepting all extra fields without observing | Schema drift goes unnoticed | Monitor field/path evolution |
| Overwriting raw JSON after repair | Source evidence lost | Immutable raw + canonical version |
| Logging raw PII into findings | Security and privacy risk | Safe reason/path/hash, ACL |
| Dropping malformed records from denominator | Artificially inflated parse/pass rates | Use raw population as denominator |
| Skipping cross-worker uniqueness checks | Duplicate business documents | Canonical unique constraints/idempotency |
| Conflating parse errors with unavailable references | Unclear if source is broken or dependency failed | Separate FAIL vs. UNKNOWN clearly |
| Not reconciling downstream after fixes | Reports still read stale version | Lineage/retest/restatement |

## 27. Practice Exercises

A system receives **8 raw JSON documents** under a simplified contract:

- Root is an object with `documentId` string matching `INV-[0-9]{2}`.
- `customer` must be an object (inner details not evaluated in this exercise).
- `items` is an array of **at least one element**, each item having positive integer `lineNo` unique within the array, positive integer `qty`, and nonnegative integer VND `unitPrice`.
- `summary.totalAmount` is nonnegative integer VND, equal to \(\sum qty\times unitPrice\) when prerequisites are met.
- `documentId` is unique within the same source/tenant (later arrivals are flagged).
- JSON parse errors halt nested checks; parent shape errors halt child checks.
- Each raw record has its own source ID from X01 to X08.

| Raw record | Payload Summary | Hint |
|---|---|---|
| **X01** | INV-01, customer object, items [(lineNo1,qty2,price40000),(lineNo2,qty1,price20000)], total100000 | Likely valid |
| **X02** | INV-02, customer object, `items=[]`, total0 | Check cardinality |
| **X03** | INV-03, customer object, qty `"3"` (string), price10000, total30000 | Type differs from value |
| **X04** | INV-04, customer object, items [(lineNo1,qty1,price50000),(lineNo1,qty2,price20000)], total90000 | Check `lineNo` uniqueness |
| **X05** | INV-05, `customer=null`, valid item (qty1,price70000), total70000 | Wrong parent type |
| **X06** | Raw text missing closing `}` of root | Parse error |
| **X07** | **INV-01** appears a second time, customer/items/total internally consistent | Cross-document duplicate |
| **X08** | INV-08, customer object, item qty2 × price35000, total60000 | Cross-field mismatch |

Assume all other fields in parseable payloads are valid, match the schema, and have no additional errors; `X06` is the only unparseable raw record.

### 27.1. Questions

1. How many raw records, parseable documents, and syntax errors are there?
2. Which document(s) PASS the entire policy? Compute the PASS rate over all raw records.
3. Is X02 a **type**, **cardinality**, or **total mismatch** error? Why?
4. For X03, should the total check be scored `TOTAL_MISMATCH`? Why?
5. How many items and how many duplicate `lineNo` groups does X04 have? Do the totals match?
6. How many `customer`-related findings should X05 record when only the customer object rule applies? Should an error for `customerId` be added?
7. With X07, how many distinct `documentId`s are there among the 7 parseable documents? How many **later arrivals are flagged duplicate**?
8. By how many VND is X08's total off?
9. How many documents **meet the prerequisites to evaluate total**? How many are `NOT_EVALUATED` for the total rule?
10. State the differences between JSON `null`, SQL NULL, and a missing property.
11. A raw document has two `"qty"` properties with the same name but different values. Why is checking after `jsonb` insufficient?
12. If the producer adds an optional `customer.loyaltyTier`, must it FAIL under an open schema?
13. Write SQL using `jsonb_array_elements` to iterate all elements without throwing an exception when `items` is not an array.
14. Write a SQL expression or pseudocode checking that `qty` is a positive integer JSON number without coercing the string `"3"`.
15. Distinguish `FAIL`, `UNKNOWN`, and `NOT_EVALUATED` when the product catalog cannot be queried.
16. If `customerId` has a valid format but does not exist in master data, what additional rule is needed?
17. Why should `double` not be used for JSON monetary calculations?
18. List at least **12 metadata fields** of a finding or evaluation record to allow reproduction six months later.
19. Propose six edge-case tests for a production validator.
20. If schema V2 allows decimal prices and nested discounts, how do you avoid applying the V1 formula to all historical data?

### 27.2. Suggested Answers

**Question 1.** There are **8 raw**, **7 parseable**, and **1 syntax error** (`X06`). Parse success rate \(=7/8=\boxed{87.5\%}\).

**Question 2.** Only **X01 PASSES**. The others fail cardinality, type, uniqueness, customer shape, parsing, document ID, or total respectively. Pass rate \(1/8=\boxed{12.5\%}\); fail rate \(7/8=\boxed{87.5\%}\). There are **7 affected documents** and **7 primary findings** under the simplified dataset.

**Question 3.** X02 is **ITEMS_MIN_COUNT**: `items` **has the right array type** but is empty. A total of 0 does not make the array meet the minimum-one-item requirement. The total rule is **not evaluated** due to insufficient items.

**Question 4.** `qty="3"` is a string; **ITEM_QTY_INVALID=FAIL**, while total check is **NOT_EVALUATED**. Do not coerce the string to 3 inside the raw validator without a normalization contract.

**Question 5.** X04 has **2 items**, **1 duplicate `lineNo` group** (value 1). Calculated total \(1\times50000+2\times20000=\boxed{90000}\), matching declared total. The error is **ITEM_LINE_NO_DUPLICATE**, not TOTAL_MISMATCH.

**Question 6.** Only one finding **CUSTOMER_OBJECT_REQUIRED** at `$.customer`; child rules `customerId/address` are **NOT_EVALUATED** because the parent is not an object. Do not turn one parent error into multiple false errors.

**Question 7.** There are 7 parseable records, yet two documents use `INV-01`, so **6 distinct document IDs**, with **1 later arrival receiving a duplicate finding**. If counting all records participating in the duplicate ID group, the count is **2**.

**Question 8.** \(\,2\times35000=70000\,\); declared = 60000. \(\,70000-60000=\boxed{10000\text{ VND}}\,\).

**Question 9.** Total check prerequisites are met in **X01, X04, X05, X07, X08 = 5** documents. **X02, X03, X06 = 3** documents are NOT_EVALUATED for total. Out of 5 evaluations, **1 TOTAL_MISMATCH** (X08), corresponding to **1/5 = 20%** conditional mismatch on the sample set.

**Question 10.** JSON `null` is a present node carrying a null value; SQL NULL is the absence of a SQL value; a missing property means the key **does not exist** in the object. PostgreSQL `jsonb` `?` or Jackson `get/isMissingNode` helps distinguish them rather than relying solely on text casts.

**Question 11.** Once `jsonb` is created, identical object keys are typically **merged according to parser behavior**; raw text must be preserved with **strict duplicate-key detection** enabled before normalization. Do not treat two keys as two array elements.

**Question 12.** Under an open schema allowing optional properties, it does **not FAIL**; monitor schema drift and versions. Under a closed schema, policy and backward-compatibility tests are required.

**Question 13.** Example:

~~~sql
SELECT
    p.source_record_id,
    e.ordinality-1 AS item_index,
    e.item
FROM parsed AS p
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(p.doc->'items')='array'
      THEN p.doc->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(item,ordinality);
~~~

This is a sketch against a `parsed` table; full runnable code with demo data is in Section 16. **Record a separate finding for invalid `items` shape** because the query produces no elements in that case.

**Question 14.** Condition: `jsonb_typeof(qty)='number'` and after converting to numeric, `qty>0 AND qty=trunc(qty)`. Place the type guard before casting, for example using the `pg_temp.is_positive_integer` helper in Section 14.

**Question 15.** `FAIL` when there is clear evidence the SKU does not exist in a finalized master snapshot; `UNKNOWN` when the master service is unavailable or reference snapshot is missing; `NOT_EVALUATED` when SKU cannot be checked because `items` is not an array or an item lacks a properly typed SKU.

**Question 16.** Add rule **CUSTOMER_REFERENCE_EXISTS** (plus tenant/effective-time matching) reconciled against a trusted customer master; regex format `C-...` only verifies validity, not accuracy.

**Question 17.** IEEE floating point cannot accurately represent many decimal fractions, leading to total comparisons/rounding diverging from business rules. Use `NUMERIC` in SQL and `BigDecimal/BigInteger` in Java, pinning currency/scale/rounding.

**Question 18.** Examples: `source_record_id`, `source_system`, `tenant_id`, `ingest_offset`, `raw_payload_hash`, `raw_schema_version`, `parser_version`, `validation_policy_version`, `reference_snapshot_id`, `validation_run_id`, `json_path`, `rule_id`, `rule_outcome`, `reason_code`, `severity`, `evaluated_at`, `source_event_at`, `finding_id`, `review_status`, `correction_id`, `canonical_version`, `supersedes_version`.

**Question 19.** Examples: root is `null`; required property omitted; property present as JSON `null`; `items=[]`; item is a number instead of object; `qty="3"`; duplicate `lineNo`; duplicate object property name; huge array / very deep nesting; wrong total; external reference unavailable; same `documentId` across two different tenants. Each test needs expected **FAIL/UNKNOWN/NOT_EVALUATED** and the proper path.

**Question 20.** Select the validator by `schemaVersion` and effective time; version total formulas, currency/rounding, and references. Retain V1 evaluations historically, creating V2 evaluations for V2 documents or approved revalidations. If restatement is needed, record a new correction/canonical version and downstream lineage instead of silently altering published figures.

## 28. Implementation Checklist

- [ ] Defined **source/tenant/document grain, raw ID, and business `documentId`** accurately.
- [ ] Preserved **raw bytes/text**, without casting away evidence before parse checks.
- [ ] Used a parser with **duplicate object key detection** if forbidden by the contract.
- [ ] Distinguished **root object, missing property, JSON null, SQL NULL, empty string, empty array**.
- [ ] Selected **schema version** accurately by producer, scope, and as-of.
- [ ] Checked **required/optional, nullable, type, enum, pattern, and nested object shape**.
- [ ] Iterated **all array elements**, not just `items[0]`.
- [ ] Checked **minItems/maxItems**, item shape, and `lineNo/sku/qty/unitPrice`.
- [ ] Distinguished **unique `lineNo`** from `uniqueItems` and source-wide unique `documentId`.
- [ ] Evaluated cross-field totals using **exact numerics** and only when prerequisites pass.
- [ ] Blocked **uncontracted coercion** from strings to numeric/identity values.
- [ ] Verified references and accuracy by **correct tenant/as-of/source authority**.
- [ ] Stored **FAIL/UNKNOWN/NOT_EVALUATED** with reasons and evaluation coverage.
- [ ] Computed KPIs over **raw documents, parseable documents, items, and affected documents** with clear denominators.
- [ ] Published policy on **unknown optional fields/closed schema** and compatibility plan.
- [ ] Enforced **size/depth/array/number limits** against untrusted inputs.
- [ ] Recorded **source snapshot, rule/schema version, raw hash, path, finding ID, and audit**.
- [ ] Designed **quarantine, correction review, canonical version, and rollback**.
- [ ] Enforced access control on **PII logging/quarantine retention**, without copying sensitive raw data into errors.
- [ ] Tested **malformed JSON, duplicate keys, nulls, empty arrays, recursive depth, huge numbers, and schema drift**.
- [ ] Planned **downstream retest/restatement** after corrections and reference updates.
- [ ] Distinguished **schema pass** from **business accuracy pass** in every report.

## 29. Key Takeaways

- Successful JSON parsing **does not prove** a document has the right shape, complete properties, business validity, or accuracy.
- **Missing property, JSON null, SQL NULL, empty array, and wrong type are distinct states**; classify them before computing KPIs.
- Validate **from parent to child**: if `customer=null` or `items` is not an array, child rules become **NOT_EVALUATED** instead of creating multiple false errors.
- Validate **every element of an array**, including count, type, range, field-level uniqueness, and cross-item relationships.
- **Duplicate JSON object keys differ from duplicate business `documentId`s**; parsers/JSONB can lose internal duplicate-key evidence.
- Evaluate **`totalAmount`** only when prerequisites are met and under the **right formula, currency, scale, and rounding policy**.
- Use **PostgreSQL JSONB + JSONPath/array elements** for profiling and nested checks; use **Java 17/strict Jackson** when validating raw payloads and catching duplicate object keys.
- **JSON Schema** is useful for structure/types, yet does not automatically prove **totals, field-based `lineNo` uniqueness, external references, or source accuracy**.
- In the 12 raw document dataset, **11 are parseable, 10 documents have findings, 2 PASS**, with **10 findings** by intentional design.
- **Quality is measured over the raw population with full evaluation coverage**, not merely over the remaining documents after dropping malformed ones.
- With schema/version, raw hash, rule results, paths, quarantine, correction evidence, and lineage, validation results become reproducible, explainable, and recoverable.

In **DATA_QUALITY**, validating JSON documents and nested structures is not a single check that **a string looks like JSON**. It is a control chain spanning **raw bytes, syntax, shape, per-item domain, cross-field consistency, uniqueness, external references, and timing**, operated with **rule dependencies, evaluation coverage, provenance, and evidence-backed remediation**. When a pipeline knows **why a path FAILS, why another rule is NOT_EVALUATED, and under which schema/version a record PASSES**, the system can accurately assess the **completeness, validity, accuracy, consistency, uniqueness, and timeliness** of hierarchical data without hiding defects inside deeply nested objects and arrays.
