# Validating Required Fields by Document Type

> **Chapter:** Hierarchical Data  
> **Module:** DATA_QUALITY  
> **Objective:** Design conditional required-field validation rules for JSON/XML documents or hierarchical payloads based on `document_type`, `schema_version`, and business context. Learners distinguish absent fields, `null`, blank strings, wrong structures, empty arrays, and array elements missing fields; practice error detection, properly scoped coverage calculation, PostgreSQL `jsonb`, Java 17, quarantine routing, and pipeline monitoring without conflating missing data with formatting errors.

## 1. Why Can't Every Document Share One Required-Field List?

A commerce platform receives JSON data from multiple business flows:

- **`INVOICE`**: must have a buyer, amount, currency, and line items; tax ID may be mandatory when the buyer is a business in Vietnam.
- **`CREDIT_NOTE`**: must identify which original invoice is being adjusted, the reason, and the adjustment lines.
- **`SHIPMENT_NOTICE`**: if delivered by courier (`COURIER`), requires packages and tracking codes; if picked up at a store (`PICKUP`), requires a pickup location, while tracking codes may not apply.

A program checking that every document contains `buyer.tax_id` will falsely flag shipment notices and individual buyers. Conversely, checking only common fields such as `document_id` and `issued_at` will miss `original_invoice.id` on `CREDIT_NOTE` or `packages[].tracking_code` on `SHIPMENT_NOTICE`.

### 1.1. Three Short Payloads to Compare

**Business invoice, valid under illustrative required fields:**

```json
{
  "document_type": "INVOICE",
  "schema_version": "v1",
  "document_id": "INV-1001",
  "issued_at": "2026-12-09T10:00:00+07:00",
  "country": "VN",
  "buyer": {
    "id": "B-42",
    "kind": "BUSINESS",
    "tax_id": "0312345678"
  },
  "currency": "VND",
  "total": {"amount": 1700000},
  "lines": [
    {"line_id": "L1", "sku": "P-11", "quantity": 2},
    {"line_id": "L2", "sku": "P-12", "quantity": 1}
  ]
}
```

**Credit note missing link to original invoice:**

```json
{
  "document_type": "CREDIT_NOTE",
  "schema_version": "v1",
  "document_id": "CN-1002",
  "issued_at": "2026-12-10T09:00:00+07:00",
  "original_invoice": {},
  "reason_code": "RETURN",
  "adjustments": [
    {"line_id": "L1", "amount": -250000}
  ]
}
```

**Courier shipment notice with one package missing a code:**

```json
{
  "document_type": "SHIPMENT_NOTICE",
  "schema_version": "v1",
  "document_id": "SHP-1003",
  "issued_at": "2026-12-10T11:00:00+07:00",
  "delivery_mode": "COURIER",
  "packages": [
    {"package_id": "PK-1", "tracking_code": "TRK-887"},
    {"package_id": "PK-2", "tracking_code": "  "}
  ]
}
```

**Takeaway from the three examples:** the required-field list must be selected by **document type**, **contract version**, and sometimes **conditions inside the payload**. Array checks must verify **every element**, not merely that the array exists.

### 1.2. Data Quality Does Not Stop at JSON Parseability

A document that parses cleanly and contains the `buyer` key may still lack data:

```json
{
  "document_type": "INVOICE",
  "buyer": {
    "id": null,
    "kind": "BUSINESS",
    "tax_id": ""
  },
  "lines": [],
  "total": {"amount": null}
}
```

The JSON above is **syntactically readable**, yet lacks `schema_version`, `document_id`, `issued_at`, `buyer.id`, `buyer.tax_id`, line items, and `total.amount` under the illustrative contract. In addition, validity requires checking that `amount` is numeric and `kind` belongs to an enum; accuracy requires reconciling against source invoices/records; uniqueness requires detecting duplicate document emissions; timeliness requires tracking issue and receipt timestamps. **Never treat a `valid_json=true` flag as PASS quality.**

## 2. Two Keys Selecting the Rule Set: `document_type` and `schema_version`

### 2.1. `document_type` Is the Discriminator

In a polymorphic document, the discriminator indicates which rule branch makes sense. Example:

```text
document
├── document_type = INVOICE
│   ├── buyer.id
│   ├── lines[].sku
│   └── total.amount
├── document_type = CREDIT_NOTE
│   ├── original_invoice.id
│   ├── reason_code
│   └── adjustments[].amount
└── document_type = SHIPMENT_NOTICE
    ├── delivery_mode = COURIER
    │   └── packages[].tracking_code
    └── delivery_mode = PICKUP
        └── pickup_location.id
```

If `document_type` is missing or unsupported, **do not guess the type** from whichever fields happen to be present to enforce required rules. Record a validity/completeness error on the discriminator, while type-specific rules remain **`INSUFFICIENT_DATA`** until the applicable branch is known.

### 2.2. `schema_version` Selects the Contract Over Time

Suppose:

- `INVOICE/v1` requires `buyer.id`, `lines[].sku`, `lines[].quantity`, `currency`, and `total.amount`.
- `INVOICE/v2` keeps all v1 requirements and **adds `seller.id`**.
- `CREDIT_NOTE/v1` requires `original_invoice.id` and `adjustments[].line_id/amount`.
- `SHIPMENT_NOTICE/v1` branches on `delivery_mode`.

A historical v1 invoice must not be marked FAIL for lacking `seller.id` newly mandated in v2, unless an approved migration/restatement policy applies. Conversely, stamping `schema_version=v1` on a payload actually using v2 to bypass checks is a **contract violation**, requiring verification against producer/schema registry and effective dates.

### 2.3. Not All Versions Are Compatible

A v2 revision may **change the meaning** of `buyer.id` (from internal customer ID to global customer key) or change `total.amount` from gross to net. Mere key presence does not guarantee identical semantics. Records must carry:

```text
source_system
tenant_id
document_type
schema_version
document_id / event_id
event_at / issued_at
payload_hash
contract_version / rule_set_version
```

Record `schema_version` in the payload and verify against the source contract/registry; never apply "today's latest version" to score all historical documents.

### 2.4. Unknown Document Type and Rule Scope

| Situation | Rule `DOCUMENT_TYPE_REQUIRED` | Rule `CREDIT_NOTE_ORIGINAL_INVOICE_REQUIRED` |
| --- | --- | --- |
| `document_type` completely absent | FAIL completeness if required | U because we do not yet know if it is `CREDIT_NOTE`. |
| `document_type=null` | FAIL completeness/validity | U. |
| `document_type="CREDIT_NOTE"` | PASS | Applies; evaluate `original_invoice.id`. |
| `document_type="INVOICE"` | PASS | N/A with proof of another type. |
| `document_type="OLD_CREDIT"` not in registry | May FAIL validity unsupported enum | U; do not apply unapproved mapping. |

Never use `N/A` to mask **inability to classify the document**; N/A requires positive proof that the rule does not apply to a validly recognized type.

## 3. What Does "Required Field" Mean Exactly?

### 3.1. Five Critical States of a Path

Example checking `buyer.id`:

| JSON | Condition | Interpretation |
| --- | --- | --- |
| `{"buyer":{"id":"B-42"}}` | Has value | May PASS presence; validity/accuracy checked separately. |
| `{"buyer":{}}` | Path does not exist | FAIL completeness if required and parent has right structure. |
| `{"buyer":{"id":null}}` | Key present, JSON `null` | Usually FAILS required-value (unless contract permits `null`). |
| `{"buyer":{"id":""}}` | Empty string | Usually FAILS because no usable value exists. |
| `{"buyer":{"id":"   "}}` | Whitespace-only | Usually FAILS after Unicode/whitespace normalization per policy. |
| `{"buyer":"B-42"}` | Wrong parent type | FAIL structural validity; do not assume `buyer.id` was checked normally. |

Do not apply one "NULL equals absent" rule everywhere: auditing and schema evolution need to distinguish **missing path** from **explicit `null`**, even when both fail required-value checks. When logging errors, record `error_kind=MISSING_PATH`, `EXPLICIT_NULL`, `BLANK_STRING`, `WRONG_PARENT_TYPE` to guide remediation accurately.

### 3.2. Presence, Non-Null, Non-Blank, and Type Are Four Layers

| Check Layer | Example Criteria | Primary DQ Dimension |
| --- | --- | --- |
| **Path presence** | `buyer.id` exists under `buyer` object. | Completeness/structure. |
| **Non-null** | `buyer.id` is not JSON `null`. | Completeness. |
| **Non-blank** | String ID contains non-whitespace characters after normalization. | Completeness/validity per contract. |
| **Type + domain** | ID is a valid string, `buyer.kind∈{BUSINESS,PERSON}`. | Validity. |
| **Reference existence** | `buyer.id` resolves in registry at business time. | Referential integrity, possibly accuracy. |
| **Truth confirmation** | Matches actual buyer on source document. | Accuracy. |

An error `buyer.id=123` may be **non-empty** yet wrong-type if the contract mandates a string. Separate results to avoid counting one record five times and misreading "5 errors" as "5 failing records."

### 3.3. Empty Arrays and Empty Objects

`lines=[]`: key exists and is an array, yet may FAIL `MIN_ITEMS_1` for an invoice. `lines=[{}]`: non-empty array, yet first line lacks `sku/quantity`. `lines=null`: missing data; `lines={}`: structural validity type error. **`jsonb_array_length(lines)>0` does not prove elements are complete.**

### 3.4. Zero, `false`, and String `"0"` Are Not Default Missing

- `total.amount=0`: field has a value; validity depends on business rules (free invoice, refund, discount).
- `quantity=0`: may FAIL domain/range rules, **not** missing-value.
- `is_gift=false`: boolean `false` is still a declared value.
- `tax_id="0"`: non-empty yet may FAIL format/domain; do not use JavaScript-style generic `isFalsy()` for required checks.

Required-field rules must clarify **"must be present"** vs. **"must have a usable value"**, and whether `null`, zero, empty maps/arrays, and whitespace are permitted.

## 4. Business Conditions Change Required Fields

### 4.1. Invoices and Buyer Tax ID

Illustrative rule:

```text
IF document_type = INVOICE
AND country = VN
AND buyer.kind = BUSINESS
THEN buyer.tax_id REQUIRED_NON_BLANK_STRING
```

With `buyer.kind=PERSON` and `country=VN`: the specific rule `BUYER_TAX_ID_REQUIRED_FOR_BUSINESS_VN` is **N/A**, while `buyer.id` remains mandatory. If `buyer.kind` is absent, the condition cannot be decided: the tax ID rule = **U**, while `BUYER_KIND_REQUIRED` = **FAIL** (assuming contract selection has sufficient proof). If `country` is unknown, the tax ID rule may also be U; do not guess `VN` from IP address.

### 4.2. Shipment Notices: `COURIER` vs. `PICKUP`

```text
IF document_type = SHIPMENT_NOTICE
AND delivery_mode = COURIER
THEN packages MIN_ITEMS 1
AND FOR_EACH packages[i] REQUIRE package_id, tracking_code

IF document_type = SHIPMENT_NOTICE
AND delivery_mode = PICKUP
THEN pickup_location.id REQUIRED_NON_BLANK_STRING
```

In `PICKUP` mode, `packages[].tracking_code` must not be flagged "missing" if the contract does not require packages. In `COURIER` mode, never PASS just because the first element has a tracking code; **every required element** must be checked by index.

### 4.3. Credit Notes: Links and Lines

```text
IF document_type = CREDIT_NOTE
THEN original_invoice.id REQUIRED_NON_BLANK_STRING
AND reason_code REQUIRED_NON_BLANK_STRING
AND adjustments MIN_ITEMS 1
AND FOR_EACH adjustments[i]:
    line_id REQUIRED_NON_BLANK_STRING
    amount REQUIRED_NUMBER
```

`amount=-250000` is present and numeric, not a completeness FAIL merely for being negative; business domain/approval rules must be checked separately. Presence of `original_invoice.id` likewise does not prove the original invoice exists or belongs to the right tenant.

### 4.4. When Conditions Lack Data

A rule depending on `country` and `buyer.kind` must not emit `FAIL tax_id` when `country` is missing, unless policy establishes a default/country scope with independent proof. Model:

```text
condition = TRUE  -> evaluate required target field.
condition = FALSE -> NOT_APPLICABLE with condition evidence.
condition = UNKNOWN -> INSUFFICIENT_DATA + reason.
```

This is three-valued logic for **applicability**, separated from quality outcomes PASS/FAIL/U/N/A. Never turn UNKNOWN into FALSE and assign N/A, as that skips a field that may actually be mandatory.

## 5. Hierarchical Structure and Rule Scope

### 5.1. Paths Are Structural, Not String Searches

Paths:

```text
$.buyer.id
$.lines[*].sku
$.lines[*].quantity
$.original_invoice.id
$.packages[*].tracking_code
$.pickup_location.id
```

Distinguish:

- `buyer.id` is one field inside the buyer object.
- `lines[*].sku` is a field **for every line item**.
- `packages[*].tracking_code` applies only when document type and delivery mode match.

Never check JSON using `LIKE '%"tax_id"%'`: it can match keys inside comments/strings, wrong nesting levels, or similarly named fields under seller instead of buyer.

### 5.2. Rules at Document, Object, and Array-Item Levels

| Grain | Rule | Denominator Unit |
| --- | --- | --- |
| Document | `DOCUMENT_ID_REQUIRED` | Documents required to be checked. |
| Document subtype | `INVOICE_TOTAL_AMOUNT_REQUIRED` | Applicable `INVOICE` documents. |
| Object | `BUYER_ID_REQUIRED` | Invoices with buyer object needing evaluation. |
| Array | `INVOICE_LINES_MIN_1` | Invoices required to have at least 1 line. |
| Array item | `INVOICE_LINE_SKU_REQUIRED` | Total **line items** across invoices with valid line arrays. |
| Conditional item | `COURIER_PACKAGE_TRACKING_REQUIRED` | Packages inside `COURIER` shipments with valid `packages`. |

If reporting "10 errors out of 100," state clearly whether that is **10 document failures/100 documents** or **10 invalid line items/100 expected items**. One invoice with three lines missing SKU is still **one failing invoice**, not three failing invoices.

### 5.3. Wrong Parent Type: How to Check Without Creating Junk Alerts

`buyer = "B-42"` violates `BUYER_OBJECT_REQUIRED` or structural validity. When `buyer.id` cannot be traversed because the parent is not an object:

1. Classify `WRONG_PARENT_TYPE` and record **one structural rule** FAIL.
2. Set dependent leaf rules = U/not evaluated per policy; **do not mark N/A** because the invoice still needs a buyer ID.
3. Once `buyer` is corrected to an object, re-run leaf rules.

In systems needing a single combined FAIL outcome for `BUYER_ID_REQUIRED`, parent/leaf errors can be rolled up under one rule, provided distinct `reason_code`s are kept without double-counting. This lesson chooses to **separate structural rules and leaf rules** for clarity.

### 5.4. Arrays with `null` or Wrong-Type Elements

```json
{
  "document_type": "INVOICE",
  "lines": [
    {"sku": "P-11", "quantity": 2},
    null,
    "P-13",
    {"quantity": 1}
  ]
}
```

- Item 0: has illustrative required fields.
- Item 1: `null`, FAILS item structural validity, leaf cannot be evaluated normally.
- Item 2: string, FAILS item structural validity.
- Item 3: object missing `sku` → FAILS required SKU.

Never run `jsonb_array_elements` blindly on `lines` when it is not an array, or SQL will error. Check type first and expand only in the valid branch.

### 5.5. Duplicate Keys in JSON and Parser Risks

JSON text can contain two `"buyer"` keys in the same object. Many parsers pick the last value; PostgreSQL `jsonb` normalizes object keys and loses any trace of duplicate keys from raw text. If a source prohibits/allows duplicate keys, **check the raw payload at the ingest/parser layer before casting to `jsonb`** or use a parser configured to reject duplicates. Never assert structural uniqueness solely from post-parse JSONB.

## 6. Writing Testable and Traceable Data Contracts

### 6.1. Approved Required-Field Matrix

| `document_type` | `schema_version` | Common Requirements | Type-Specific Requirements |
| --- | --- | --- | --- |
| Every valid type | supported v1/v2 | `document_type`, `schema_version`, `document_id`, `issued_at`. | Check corresponding branch. |
| `INVOICE` | v1 | Same as above | `buyer.id`, `buyer.kind`, `country`, `currency`, `total.amount`, `lines[]` at least 1 element; each line has `line_id,sku,quantity`. |
| `INVOICE` | v2 | Same as above | All v1 requirements, plus `seller.id`. |
| `CREDIT_NOTE` | v1 | Same as above | `original_invoice.id`, `reason_code`, `adjustments[]` at least 1 element; each adjustment has `line_id,amount`. |
| `SHIPMENT_NOTICE` | v1 | Same as above | `delivery_mode`; if `COURIER`, non-empty `packages[]` where each package has `package_id,tracking_code`; if `PICKUP`, `pickup_location.id`. |

**Additional invoice condition:** `buyer.tax_id` is mandatory **only** if `country=VN` and `buyer.kind=BUSINESS`. Fields not listed in this table may be **optional**, yet still must obey validity/security rules when present. The matrix is an **illustrative contract**, not a legal statement of actual invoicing regulations in Vietnam; real systems must follow applicable laws and active policies.

### 6.2. When `issued_at` Has a Value but Invalid Date

`"issued_at": "yesterday"` has both path and non-blank string, yet is not a timestamp per the `date-time` contract. Required-value presence may PASS, while **format validity FAILS**. `"issued_at": null` lacks a value and fails required-value. When the parser fails or cannot read the payload, record execution/parse status rather than defaulting every field to FAIL without valid data to evaluate.

### 6.3. Use JSON Schema, Without Treating It as All of DQ

JSON Schema declaratively describes requiredness, types, and structural conditions. The example below is an **illustrative schema for INVOICE v1**, using standard JSON Schema 2020-12 keywords:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/invoice-v1",
  "type": "object",
  "required": [
    "document_type",
    "schema_version",
    "document_id",
    "issued_at",
    "country",
    "buyer",
    "currency",
    "total",
    "lines"
  ],
  "properties": {
    "document_type": {"const": "INVOICE"},
    "schema_version": {"const": "v1"},
    "document_id": {"type": "string", "minLength": 1},
    "issued_at": {"type": "string", "format": "date-time"},
    "country": {"type": "string", "minLength": 1},
    "currency": {"type": "string", "minLength": 1},
    "buyer": {
      "type": "object",
      "required": ["id", "kind"],
      "properties": {
        "id": {"type": "string", "minLength": 1},
        "kind": {"enum": ["BUSINESS", "PERSON"]},
        "tax_id": {"type": "string", "pattern": "\\S"}
      }
    },
    "total": {
      "type": "object",
      "required": ["amount"],
      "properties": {
        "amount": {"type": "number"}
      }
    },
    "lines": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["line_id", "sku", "quantity"],
        "properties": {
          "line_id": {"type": "string", "minLength": 1},
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "number"}
        }
      }
    }
  },
  "allOf": [
    {
      "if": {
        "required": ["country", "buyer"],
        "properties": {
          "country": {"const": "VN"},
          "buyer": {
            "type": "object",
            "required": ["kind"],
            "properties": {
              "kind": {"const": "BUSINESS"}
            }
          }
        }
      },
      "then": {
        "properties": {
          "buyer": {
            "required": ["tax_id"]
          }
        }
      }
    }
  ]
}
```

**Key points to understand:**

1. `required` only requires **the key to exist**; to forbid `null`, add a `type` or equivalent constraint.
2. `minItems: 1` does not validate `sku` on each item without `items`.
3. `minLength: 1` does not forbid whitespace-only strings; add `pattern: "\\S"` or normalize/trim at check time while preserving raw input.
4. `format: "date-time"` may be treated merely as an **annotation** depending on validator/vocabulary/configuration; verify format assertion is actually enabled.
5. An `if` branch must include `required` for condition fields, otherwise `properties`-only conditions can **vacuously pass** when properties are absent and wrongly trigger `then`.
6. This schema **does not yet forbid** extra fields or define all business truth; extensibility/compatibility needs explicit `additionalProperties/unevaluatedProperties` policies per schema.
7. `quantity` is defined as `number` to illustrate type; `quantity > 0` is a separate validity domain rule—do not confuse range failures with missing fields.

### 6.4. Selecting Schema via a Validated Discriminator

A multi-type schema can use `oneOf` or `if/then` keyed off `document_type`. Two caveats apply:

- When the discriminator is unrecognized, the system needs a **clear error code**, not dozens of errors from every failed branch.
- Across versions, pick **exactly one `(type,version)`**; never apply v2 to v1 just because they share fields.

Typical registry:

```text
registry_key = (tenant/source contract, document_type, schema_version)
registry_value = schema + DQ rule set + effective_from
status = ACTIVE / DEPRECATED / BLOCKED
```

A schema may be deprecated yet still valid for historical data per policy; a new producer continuing to send a deprecated version past deadline can FAIL **contract-timeliness/version policy**, rather than scoring individual fields against v2.

### 6.5. Version Migration Must Not Break Historical Reconciliation

Before switching v1→v2:

1. Archive v1 schema and approved v1 fixtures for historical re-evaluation.
2. Define the parallel-support grace window.
3. Verify producer/consumer compatibility with schema v2.
4. Make `seller.id` mandatory **only** for v2 per contract.
5. Track rates of `UNKNOWN_SCHEMA_VERSION`, `SCHEMA_REGISTRY_NOT_READY`, and v2 missing fields.
6. Run shadow validation before enabling hard gates on sensitive rollouts.
7. Attach `rule_set_version` and `schema_version` to every decision so old PASS verdicts are never reused under new policies.

## 7. P/F/U/N/A Outcomes for Required-Field Checks

### 7.1. Quality States of a Rule Instance

| Outcome | Condition | Example |
| --- | --- | --- |
| `PASS` | Schema present, rule applies, and evidence proves field meets required-value. | `INVOICE/v1` has properly typed `buyer.id="B-42"`. |
| `FAIL` | Evaluable, proof rule applies, and field fails requirement. | `CREDIT_NOTE` missing `original_invoice.id` inside valid object. |
| `INSUFFICIENT_DATA` | Missing data/contract to decide, or wrong parent structure prevents reliable leaf evaluation. | `buyer.kind` absent; tax ID applicability undecided. |
| `NOT_APPLICABLE` | Proven via type/version/condition that the rule does not apply. | Tracking rule does not apply to `SHIPMENT_NOTICE/PICKUP`. |

When **a rule could not execute due to timeout/parser exception**, do not automatically log data FAIL. Record `execution_status=TIMEOUT/FAILED` and `MISSING_RESULT` in the expected-vs-actual table. When **a JSON payload fails to parse**, `JSON_PARSEABLE` may FAIL validity while conditional field checks stay **blocked/unassessable** per policy, avoiding hundreds of false field errors.

### 7.2. Three-Valued Conditions and Four-State Outcomes

```mermaid
flowchart TD
    A["Select contract: type + schema version"] --> B{"Contract and discriminator sufficient?"}
    B -->|No| U["INSUFFICIENT_DATA for type-specific rules; separate discriminator rule FAIL"]
    B -->|Yes| C{"Does rule apply?"}
    C -->|FALSE with proof| N["NOT_APPLICABLE"]
    C -->|UNKNOWN| U2["INSUFFICIENT_DATA + reason/recheck"]
    C -->|TRUE| D{"Parent structure valid?"}
    D -->|No| S["Structural FAIL; dependent leaf U/blocked"]
    D -->|Yes| E{"Required field has contract-valid value?"}
    E -->|Yes| P["PASS"]
    E -->|No| F["FAIL + exact path/error kind"]
```

**Do not conflate `NOT_APPLICABLE` with `INSUFFICIENT_DATA`.** Tax ID inapplicable on a verified PERSON invoice is N/A; tax ID unassessable because `buyer.kind` is missing is U.

### 7.3. Record Status and Individual Rule Status Are Not Synonymous

```text
document_id       = INV-1002
type/version      = INVOICE/v1
execution_status  = SUCCEEDED

DOCUMENT_ID_REQUIRED         = PASS
BUYER_KIND_REQUIRED          = PASS
BUYER_ID_REQUIRED            = PASS
BUYER_TAX_ID_BUSINESS_VN     = FAIL
INVOICE_LINES_MIN_1          = PASS
INVOICE_LINE_SKU_REQUIRED    = FAIL at $.lines[1].sku
SHIPMENT_TRACKING_REQUIRED   = NOT_APPLICABLE

document_publish_gate        = BLOCKED
```

This is still **one faulty document** with two violations in the example. Never report "2 bad invoices" when there is actually only one invoice.

### 7.4. Evaluable Presence Without Reference

`buyer.id` has a value, so required-field PASSES; the **reference existence** check on `buyer.id` may be U if the customer registry is not finalized, or FAIL referential integrity if the finalized snapshot lacks the key. Never flip `BUYER_ID_REQUIRED` to U just because **another rule** needs a reference. Conversely, finding the buyer in the registry does not prove `tax_id` is accurate on the physical document.

### 7.5. Actionable Error Reporting

A violation should include:

```json
{
  "document_id": "SHP-1003",
  "document_type": "SHIPMENT_NOTICE",
  "schema_version": "v1",
  "rule_id": "COURIER_TRACKING_REQUIRED",
  "rule_version": "1.0",
  "json_path": "$.packages[1].tracking_code",
  "item_index": 1,
  "quality_outcome": "FAIL",
  "error_kind": "BLANK_STRING",
  "reason_code": "REQUIRED_NON_BLANK_TRACKING",
  "evidence_ref": "payload-sha256:...",
  "evaluated_at": "2026-12-10T12:00:00+07:00"
}
```

In practice, `evidence_ref` must be a key/hash/pointer to an access-controlled evidence store; `...` here is purely illustrative notation, not a real SHA-256. For sensitive fields like tax IDs, **never print raw values** into public logs. Log sufficient path, reason, type/version, hash, and controlled access pointers to the original.

## 8. Data Profiling Before Enabling Hard Gates

### 8.1. Profile by Proper Document Cohort

Never compute the missing rate of `original_invoice.id` across **all 10 million documents** and report 99% missing: most are not `CREDIT_NOTE`s. Profile by:

```text
(tenant, source_system, document_type, schema_version,
 business_date / ingestion cohort)
```

For each cohort, track: expected documents, parseability, discriminator coverage, parent-object validity, path missing/null/blank, array cardinality, per-item failures, rule applicability, N/A/U/MISSING, and consumer/publish status.

### 8.2. Metrics to Keep Separate

| Metric | Denominator | Interpretation |
| --- | --- | --- |
| `parse_success_share` | All expected raw documents. | Share syntactically readable. |
| `recognized_type_share` | Parsed documents. | Discriminator/type registry coverage. |
| `known_schema_version_share` | Documents with readable type/version. | Ability to select contract. |
| `buyer_id_presence_share` | Invoices eligible for buyer rule. | Excludes credit notes/shipments. |
| `buyer_tax_id_required_coverage` | Verified BUSINESS/VN invoices. | Avoids false fails on PERSON or unknown. |
| `line_item_completeness_share` | Expected line items in invoices with valid arrays. | Not synonymous with document completeness. |
| `mandatory_rule_decision_coverage` | Rule instances expected to apply. | Only conclude P/F with proof; expose U/MISSING. |
| `document_gate_pass_share` | Scoped expected documents. | Reduced by hard FAIL or missing evidence. |

If an invoice has `lines=null`, the `line_item_completeness_share` denominator may have **zero items to inspect**, yet `INVOICE_LINES_ARRAY_REQUIRED` already FAILED at the document level. Report **parent failure count** alongside to avoid a fake 100% per-item completeness score.

### 8.3. Independent Evidence for the Denominator

If a source was supposed to send 1,000 `INVOICE/v1` documents in a partition yet only 950 arrived, 950 records passing required fields does not prove overall completeness. Check the 50 missing documents using a producer manifest/sequence/range or independent source ledger. **Never construct the expected set solely from successfully ingested records**, or absent sources vanish from dashboards.

### 8.4. Distribution Anomalies Differ from Verified Errors

A spike in missing `buyer.tax_id` from 1% to 20% could stem from:

- A producer bug dropping the field.
- A cohort shift from BUSINESS to PERSON.
- Incompatible v2 schema rollout.
- Change in regulations or valid invoice subtypes.
- One slow source shifting the denominator.
- Detector or whitespace-normalization version change.

That is an **investigation signal**, not automatic proof that 20% of invoices are defective. Compare within identical type/version/conditional applicability and source readiness; accuracy requires independent evidence.

### 8.5. Regression Fixtures Before Hard-Gate Activation

Build fixtures covering at least: missing key, JSON `null`, empty/blank, valid zero/false, wrong parent type, empty array, `null` array item, item missing field, unknown type/version, conditional unknown, positive and negative subtypes, v1 vs. v2. Run rules in **shadow mode** and review both alerted and non-alerted samples with reviewers to measure false positives/negatives. Never enable a hard gate solely because a regex looks right.

## 9. PostgreSQL: Sample Data and Core JSONB Operations

The examples below use **PostgreSQL** in schema `dq_doc`; table names are practice models and require no external files. Each row is a **document version already parsed to JSONB**. Unparseable raw payloads must be retained/quarantined in a separate ingest layer with the parse FAIL reason; because they do **not** appear in the JSONB table, they must not disappear from the expected source denominator.

### 9.1. Creating the Documents Table

```sql
CREATE SCHEMA IF NOT EXISTS dq_doc;

CREATE TABLE dq_doc.documents (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    document_key text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    business_date date NOT NULL,
    payload jsonb NOT NULL,
    payload_hash text NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (
        tenant_id, source_system, document_key, source_revision
    )
);

CREATE INDEX doc_type_version_idx
ON dq_doc.documents (
    tenant_id,
    source_system,
    business_date,
    (payload ->> 'document_type'),
    (payload ->> 'schema_version')
);
```

`document_key` is the ID from the **envelope/source ledger**—do not immediately trust `payload.document_id` as accurate. Multiple `source_revision` rows can be valid updates to the same document; when scoring **current state**, select one authoritative revision per logical key instead of counting every revision as a separate document. `payload_hash` is meaningful only when canonicalization/hash algorithm is contracted.

### 9.2. Inserting Valid and Faulty Documents

```sql
INSERT INTO dq_doc.documents (
    tenant_id, source_system, document_key, source_revision,
    business_date, payload, payload_hash
) VALUES
(
    'T1','ERP_A','INV-1001',1,'2026-12-09',
    '{
      "document_type":"INVOICE",
      "schema_version":"v1",
      "document_id":"INV-1001",
      "issued_at":"2026-12-09T10:00:00+07:00",
      "country":"VN",
      "buyer":{"id":"B-42","kind":"BUSINESS",
               "tax_id":"0312345678"},
      "currency":"VND",
      "total":{"amount":1700000},
      "lines":[
        {"line_id":"L1","sku":"P-11","quantity":2},
        {"line_id":"L2","sku":"P-12","quantity":1}
      ]
    }'::jsonb,
    'hash-inv1001'
),
(
    'T1','ERP_A','INV-1002',1,'2026-12-09',
    '{
      "document_type":"INVOICE",
      "schema_version":"v1",
      "document_id":"INV-1002",
      "issued_at":"2026-12-09T11:00:00+07:00",
      "country":"VN",
      "buyer":{"id":"B-43","kind":"BUSINESS"},
      "currency":"VND",
      "total":{"amount":800000},
      "lines":[
        {"line_id":"L1","sku":"P-21","quantity":1},
        {"line_id":"L2","quantity":2}
      ]
    }'::jsonb,
    'hash-inv1002'
),
(
    'T1','ERP_A','CN-1003',1,'2026-12-10',
    '{
      "document_type":"CREDIT_NOTE",
      "schema_version":"v1",
      "document_id":"CN-1003",
      "issued_at":"2026-12-10T09:00:00+07:00",
      "original_invoice":{},
      "reason_code":"RETURN",
      "adjustments":[
        {"line_id":"L1","amount":-250000}
      ]
    }'::jsonb,
    'hash-cn1003'
),
(
    'T1','WMS_A','SHP-1004',1,'2026-12-10',
    '{
      "document_type":"SHIPMENT_NOTICE",
      "schema_version":"v1",
      "document_id":"SHP-1004",
      "issued_at":"2026-12-10T11:00:00+07:00",
      "delivery_mode":"COURIER",
      "packages":[
        {"package_id":"PK-1","tracking_code":"TRK-887"},
        {"package_id":"PK-2","tracking_code":"  "}
      ]
    }'::jsonb,
    'hash-shp1004'
),
(
    'T1','WMS_A','SHP-1005',1,'2026-12-10',
    '{
      "document_type":"SHIPMENT_NOTICE",
      "schema_version":"v1",
      "document_id":"SHP-1005",
      "issued_at":"2026-12-10T12:00:00+07:00",
      "delivery_mode":"PICKUP",
      "pickup_location":{"id":"STORE-07"}
    }'::jsonb,
    'hash-shp1005'
),
(
    'T1','ERP_A','INV-1006',1,'2026-12-10',
    '{
      "document_type":"INVOICE",
      "schema_version":"v2",
      "document_id":"INV-1006",
      "issued_at":"2026-12-10T13:00:00+07:00",
      "country":"VN",
      "buyer":{"id":"B-44","kind":"PERSON"},
      "currency":"VND",
      "total":{"amount":0},
      "lines":[{"line_id":"L1","sku":"GIFT","quantity":1}]
    }'::jsonb,
    'hash-inv1006'
),
(
    'T1','ERP_A','INV-1007',1,'2026-12-10',
    '{
      "document_type":"INVOICE",
      "schema_version":"v1",
      "document_id":"INV-1007",
      "issued_at":"2026-12-10T14:00:00+07:00",
      "country":"VN",
      "buyer":"B-45",
      "currency":"VND",
      "total":{"amount":50000},
      "lines":[]
    }'::jsonb,
    'hash-inv1007'
),
(
    'T1','ERP_A','DOC-1008',1,'2026-12-10',
    '{
      "document_type":"UNKNOWN_TYPE",
      "schema_version":"v1",
      "document_id":"DOC-1008",
      "issued_at":"2026-12-10T15:00:00+07:00"
    }'::jsonb,
    'hash-doc1008'
);
```

Hashes starting with `hash-...` are **illustrative placeholders**, not real SHA-256 digests. Timestamps/countries are likewise for learning purposes. In production, raw and staged data require lineage/ACL, timezones, trusted hashes, and unparseable records must not be excluded from source statistics.

### 9.3. Inspecting Type/Version Before Running Rules

```sql
SELECT
    payload ->> 'document_type' AS document_type,
    payload ->> 'schema_version' AS schema_version,
    COUNT(*) AS source_revisions_in_sample,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(payload) <> 'object'
    ) AS wrong_root_type_count,
    COUNT(*) FILTER (
        WHERE payload ->> 'document_id' IS NULL
    ) AS no_document_id_value_count
FROM dq_doc.documents
GROUP BY
    payload ->> 'document_type',
    payload ->> 'schema_version'
ORDER BY document_type, schema_version;
```

This is a profile of **existing source revisions**, not logical document count if multiple revisions exist. When `current` is needed, apply source sequence/recorded cutoff and version precedence. Never blindly `DISTINCT(document_key)` if sources reuse IDs across tenants/systems or effective dates.

### 9.4. Key JSONB Operators to Remember

| Syntax | Meaning | Watch Out For |
| --- | --- | --- |
| `payload ? 'buyer'` | Key `buyer` exists at top-level object. | Does not verify usable value. |
| `payload -> 'buyer'` | Returns JSONB value or SQL NULL if path absent. | JSON `null` remains JSONB `null`. |
| `payload ->> 'document_type'` | Extracts value as text. | Loses JSON number/string distinction unless type is checked. |
| `payload #> '{buyer,id}'` | Gets JSONB at nested path. | SQL NULL if path absent. |
| `payload #>> '{buyer,id}'` | Gets text at nested path. | Pair with `jsonb_typeof` when string is required. |
| `jsonb_typeof(value)` | Returns `object,array,string,number,boolean,null`. | Given SQL NULL input, returns SQL NULL. |
| `jsonb_array_length(array)` | Element count of array. | Do not call on object/string/null. |
| `jsonb_array_elements(array)` | Expands elements. | Guard type; use `WITH ORDINALITY` to preserve index. |

### 9.5. Missing Path Differs from JSON `null`

```sql
SELECT
    document_key,
    payload #> '{buyer,id}' IS NULL
        AS buyer_id_path_absent,
    jsonb_typeof(payload #> '{buyer,id}')
        AS buyer_id_json_type,
    payload #>> '{buyer,id}' AS buyer_id_text
FROM dq_doc.documents
WHERE payload ->> 'document_type' = 'INVOICE';
```

**Do not** use `payload #>> '{buyer,id}' IS NULL` alone to tell absent key apart from JSON `null`, because both become SQL NULL as text. When exact `error_kind` is needed, check path existence, `jsonb_typeof`, and then `BTRIM`.

## 10. PostgreSQL: Checking Common Fields and Branching by Document Type

### 10.1. Identifying an Evaluable Contract

```sql
SELECT
    tenant_id,
    source_system,
    document_key,
    payload ->> 'document_type' AS declared_type,
    payload ->> 'schema_version' AS declared_schema,
    CASE
        WHEN jsonb_typeof(payload) <> 'object'
            THEN 'INVALID_ROOT_STRUCTURE'
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR BTRIM(payload ->> 'document_type') = ''
            THEN 'DOCUMENT_TYPE_MISSING_OR_INVALID'
        WHEN payload ->> 'document_type'
                NOT IN (
                    'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
                )
            THEN 'UNSUPPORTED_DOCUMENT_TYPE'
        WHEN jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'SCHEMA_VERSION_MISSING_OR_INVALID'
        WHEN payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'UNKNOWN_SCHEMA_VERSION'
        WHEN payload ->> 'schema_version' = 'v2'
         AND payload ->> 'document_type' <> 'INVOICE'
            THEN 'UNSUPPORTED_TYPE_VERSION_PAIR'
        ELSE 'CONTRACT_READY'
    END AS contract_state
FROM dq_doc.documents
ORDER BY source_system, document_key;
```

In production, never hardcode an ever-growing version list inside SQL: JOIN a registry by tenant/source/type/version/effective time and assign `REGISTRY_NOT_READY` when references are unfinalized. `UNKNOWN_SCHEMA_VERSION` may be a verified validity FAIL or U if the registry has not updated yet; choosing the outcome depends on catalog evidence, not just the string `v3`.

### 10.2. Checking Common `document_id` and `issued_at`

```sql
SELECT
    document_key,
    payload ->> 'document_type' AS declared_type,
    CASE
        WHEN jsonb_typeof(payload) <> 'object'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload -> 'document_id' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(payload -> 'document_id')
                = 'null'
            THEN 'FAIL_EXPLICIT_NULL'
        WHEN jsonb_typeof(payload -> 'document_id')
                <> 'string'
            THEN 'FAIL_WRONG_VALUE_TYPE'
        WHEN BTRIM(payload ->> 'document_id') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS'
    END AS document_id_required_outcome,
    CASE
        WHEN jsonb_typeof(payload) <> 'object'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload -> 'issued_at' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(payload -> 'issued_at')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_NOT_A_STRING'
        WHEN BTRIM(payload ->> 'issued_at') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS_VALUE_PRESENT'
    END AS issued_at_value_presence
FROM dq_doc.documents
ORDER BY document_key;
```

**`PASS_VALUE_PRESENT` does not prove a valid date-time**: a separate parser/validator is required for timezone, format, and future-date policy. Presence of `payload.document_id` also does not guarantee it matches envelope `document_key`; reconciling the two IDs is a separate consistency/identity rule.

### 10.3. Checking Object Structure Before Traversing Deeper

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
          OR payload ->> 'document_type' NOT IN (
              'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
          )
          OR (
              payload ->> 'document_type' = 'INVOICE'
              AND payload ->> 'schema_version'
                    NOT IN ('v1','v2')
          )
          OR (
              payload ->> 'document_type' IN (
                  'CREDIT_NOTE','SHIPMENT_NOTICE'
              )
              AND payload ->> 'schema_version' <> 'v1'
          )
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
            THEN 'NOT_APPLICABLE'
        WHEN jsonb_typeof(payload -> 'buyer') = 'object'
            THEN 'PASS'
        WHEN payload -> 'buyer' IS NULL
            THEN 'FAIL_BUYER_MISSING'
        WHEN jsonb_typeof(payload -> 'buyer') = 'null'
            THEN 'FAIL_BUYER_NULL'
        ELSE 'FAIL_BUYER_NOT_OBJECT'
    END AS buyer_object_rule,
    CASE
        WHEN payload ->> 'document_type' <> 'INVOICE'
            THEN 'NOT_APPLICABLE'
        WHEN jsonb_typeof(payload -> 'total') = 'object'
            THEN 'PASS'
        ELSE 'FAIL_TOTAL_OBJECT_REQUIRED'
    END AS total_object_rule
FROM dq_doc.documents
ORDER BY document_key;
```

In this query, the first branches intentionally verify discriminator/schema and supported pairs: missing or invalid type/version yields U, **avoiding false FAIL on buyer/total** or arbitrary N/A. In production, select `contract_state='CONTRACT_READY'` via a governed registry before emitting type-specific check instances; when new versions arrive, update the policy registry rather than hardcoding unchecked.

### 10.4. Different Types Have Different Parent Structures

- `INVOICE` needs `buyer` object, `total` object, and `lines` array.
- `CREDIT_NOTE` needs `original_invoice` object and `adjustments` array.
- `SHIPMENT_NOTICE` `COURIER` needs `packages` array; `PICKUP` needs `pickup_location` object.

A standard parser can still read `"packages": {}`; yet structural validation must FAIL because the array type is wrong. Never call `jsonb_array_elements` on an object "to see if any items exist."

## 11. PostgreSQL: Checking Conditional Required Fields by Type and Condition

### 11.1. Tax ID Mandatory Only for `INVOICE/BUSINESS/VN`

This illustrative query **does not mark tax ID FAIL** when `buyer.kind` or `country` is unclear, and does not mark `INVOICE` N/A when the condition is undetermined:

```sql
WITH typed AS (
    SELECT
        document_key,
        payload,
        payload ->> 'document_type' AS doc_type,
        payload ->> 'schema_version' AS schema_ver,
        payload ->> 'country' AS country_code,
        payload #>> '{buyer,kind}' AS buyer_kind
    FROM dq_doc.documents
)
SELECT
    document_key,
    doc_type,
    schema_ver,
    country_code,
    buyer_kind,
    CASE
        WHEN jsonb_typeof(payload) IS DISTINCT FROM 'object'
          OR jsonb_typeof(payload -> 'document_type')
                    IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                    IS DISTINCT FROM 'string'
          OR doc_type NOT IN (
              'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
          )
          OR (
              doc_type = 'INVOICE'
              AND schema_ver NOT IN ('v1','v2')
          )
          OR (
              doc_type IN ('CREDIT_NOTE','SHIPMENT_NOTICE')
              AND schema_ver IS DISTINCT FROM 'v1'
          )
            THEN 'INSUFFICIENT_DATA'
        WHEN doc_type <> 'INVOICE'
            THEN 'NOT_APPLICABLE'
        WHEN jsonb_typeof(payload -> 'buyer')
                    IS DISTINCT FROM 'object'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'country')
                    IS DISTINCT FROM 'string'
          OR BTRIM(country_code) = ''
          OR jsonb_typeof(payload #> '{buyer,kind}')
                    IS DISTINCT FROM 'string'
          OR buyer_kind NOT IN ('BUSINESS','PERSON')
            THEN 'INSUFFICIENT_DATA'
        WHEN country_code <> 'VN'
          OR buyer_kind = 'PERSON'
            THEN 'NOT_APPLICABLE'
        WHEN payload #> '{buyer,tax_id}' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(payload #> '{buyer,tax_id}')
                    = 'null'
            THEN 'FAIL_EXPLICIT_NULL'
        WHEN jsonb_typeof(payload #> '{buyer,tax_id}')
                    <> 'string'
            THEN 'FAIL_WRONG_VALUE_TYPE'
        WHEN BTRIM(payload #>> '{buyer,tax_id}') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS'
    END AS buyer_tax_id_required_result
FROM typed
ORDER BY document_key;
```

**Note on `NULL` and SQL three-valued logic:** `doc_type NOT IN (...)` evaluates to UNKNOWN when `doc_type IS NULL`, and `schema_ver NOT IN ('v1','v2')` is also UNKNOWN if schema is absent. Thus the SQL **checks the types of both discriminator and `schema_version` with `IS DISTINCT FROM` before comparing value sets**. In production, a cleaner approach is executing each rule after a contract/registry selection gate has PASSED, rather than repeating version-recognition logic.

### 11.2. Missing Path When Condition Is Unknown

| Document | `country` | `buyer.kind` | `buyer.tax_id` | Tax-ID-Required Outcome |
| --- | --- | --- | --- | --- |
| INVOICE/v1 | VN | BUSINESS | `"031..."` | PASS. |
| INVOICE/v1 | VN | BUSINESS | Absent | FAIL. |
| INVOICE/v1 | VN | PERSON | Absent | N/A. |
| INVOICE/v1 | US | BUSINESS | Absent | N/A **per illustrative policy**. |
| INVOICE/v1 | Absent | BUSINESS | Absent | U; separate country rule FAILS. |
| INVOICE/v1 | VN | Absent | Absent | U; separate buyer-kind rule FAILS. |
| CREDIT_NOTE/v1 | — | — | Absent | N/A. |
| UNKNOWN_TYPE | — | — | Absent | U; discriminator validity FAILS. |

**Do not count all N/As as PASS** in a single score. A BUSINESS/VN invoice missing tax ID is an error even if `buyer.id` is present; whereas a PERSON/VN invoice without tax ID must **not** be included in the "tax ID required" denominator.

### 11.3. Version v2 Adds `seller.id`

```sql
SELECT
    document_key,
    payload ->> 'schema_version' AS schema_version,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' = 'v1'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v2'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'seller')
                IS DISTINCT FROM 'object'
            THEN 'FAIL_SELLER_OBJECT_REQUIRED'
        WHEN jsonb_typeof(payload #> '{seller,id}')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_SELLER_ID_MISSING_NULL_OR_WRONG_TYPE'
        WHEN BTRIM(payload #>> '{seller,id}') = ''
            THEN 'FAIL_SELLER_ID_BLANK'
        ELSE 'PASS'
    END AS invoice_v2_seller_id_rule
FROM dq_doc.documents
ORDER BY document_key;
```

In the sample data, `INV-1006` is `INVOICE/v2` missing `seller`, so it FAILS under v2; `INV-1001` is `INVOICE/v1`, so it is N/A for the **newly added v2 rule** rather than falsely failing. When `seller` has the wrong type, separating structural validity FAIL from dependent leaf required-value U (as in Section 5.3) is cleaner; the combined query here returns one reason at the `SELLER_OBJECT_AND_ID_REQUIRED` rule level.

### 11.4. Beware of SQL `CASE` and Unknown Semantics

In SQL, comparing against `NULL` yields `UNKNOWN`, not FALSE. Therefore, the `CASE` statements above use `jsonb_typeof(...) IS DISTINCT FROM 'string'` to reject non-string discriminators/schemas, and validate the type catalog **before** assigning N/A to another type's rule. If a value is an empty string, the contract registry must return invalid/unknown accordingly. **The safest pattern** is running type-specific rules **after contract selection has PASSED**, rather than relying on ad-hoc version expressions that can miss conditions.

## 12. PostgreSQL: `CREDIT_NOTE` and `SHIPMENT_NOTICE`

### 12.1. `CREDIT_NOTE` Requires an Original Invoice

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' = 'INVOICE'
         AND payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'CREDIT_NOTE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'original_invoice')
                IS DISTINCT FROM 'object'
            THEN 'FAIL_ORIGINAL_INVOICE_PARENT'
        WHEN payload #> '{original_invoice,id}' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(
                payload #> '{original_invoice,id}'
            ) IS DISTINCT FROM 'string'
            THEN 'FAIL_NULL_OR_WRONG_TYPE'
        WHEN BTRIM(payload #>> '{original_invoice,id}') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS'
    END AS original_invoice_required_rule
FROM dq_doc.documents
ORDER BY document_key;
```

`CN-1003` returns `FAIL_MISSING_PATH` because `original_invoice={}`. Even if the field holds `"INV-0000"`, required-value may PASS while **referential existence/accuracy** still must verify the original invoice across tenant/source/time—never equate ID presence with correctness.

### 12.2. Validating `delivery_mode` Before Selecting a Branch

```sql
SELECT
    document_key,
    payload ->> 'delivery_mode' AS delivery_mode,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' = 'INVOICE'
         AND payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'SHIPMENT_NOTICE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'delivery_mode')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_REQUIRED_DELIVERY_MODE'
        WHEN payload ->> 'delivery_mode'
                NOT IN ('COURIER','PICKUP')
            THEN 'FAIL_UNSUPPORTED_DELIVERY_MODE'
        ELSE 'PASS'
    END AS delivery_mode_rule
FROM dq_doc.documents
ORDER BY document_key;
```

`delivery_mode="OTHER"` **has the field** so it must not be called missing, yet it FAILS validity if the contract allows only `COURIER/PICKUP`. Dependent tracking/pickup rules must be U when mode is invalid/unknown; never automatically mark all branches N/A.

### 12.3. `PICKUP` Requires Pickup Location; `COURIER` Does Not

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' = 'INVOICE'
         AND payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'SHIPMENT_NOTICE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'delivery_mode')
                IS DISTINCT FROM 'string'
          OR payload ->> 'delivery_mode'
                NOT IN ('COURIER','PICKUP')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'delivery_mode' = 'COURIER'
            THEN 'NOT_APPLICABLE'
        WHEN jsonb_typeof(payload -> 'pickup_location')
                IS DISTINCT FROM 'object'
            THEN 'FAIL_PICKUP_LOCATION_PARENT'
        WHEN jsonb_typeof(payload #> '{pickup_location,id}')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_PICKUP_LOCATION_ID_MISSING_OR_NULL'
        WHEN BTRIM(payload #>> '{pickup_location,id}') = ''
            THEN 'FAIL_PICKUP_LOCATION_ID_BLANK'
        ELSE 'PASS'
    END AS pickup_location_id_required_rule
FROM dq_doc.documents
ORDER BY document_key;
```

In the sample data, `SHP-1005` is `PICKUP` with complete `pickup_location.id`, so this rule PASSES; `SHP-1004` is `COURIER`, so it is N/A **for the pickup rule alone**, which does not mean the whole shipment PASSES (since one package has a blank tracking code).

### 12.4. Validating `packages` Array Under `COURIER`

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' = 'INVOICE'
         AND payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'SHIPMENT_NOTICE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'delivery_mode' = 'PICKUP'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'delivery_mode' IS DISTINCT FROM 'COURIER'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'packages')
                IS DISTINCT FROM 'array'
            THEN 'FAIL_PACKAGES_NOT_ARRAY'
        WHEN jsonb_array_length(payload -> 'packages') = 0
            THEN 'FAIL_PACKAGES_EMPTY'
        ELSE 'PASS_ARRAY_PRESENT_AND_NONEMPTY'
    END AS courier_packages_array_rule
FROM dq_doc.documents
ORDER BY document_key;
```

`PASS_ARRAY_PRESENT_AND_NONEMPTY` only verifies the parent array; it **has not yet checked `packages[*].tracking_code`**. When a source provides expected package counts in a manifest, you must also reconcile package counts/key sets and uniqueness (not just array length).

## 13. PostgreSQL: Validating Every Array Element by Exact Index

### 13.1. Invoice Line Items: Never Skip the Second Element

```sql
WITH invoice_items AS (
    SELECT
        d.tenant_id,
        d.source_system,
        d.document_key,
        d.source_revision,
        (li.ordinality - 1)::integer AS item_index,
        li.item_payload
    FROM dq_doc.documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'lines') = 'array'
                THEN d.payload -> 'lines'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS li(item_payload, ordinality)
    WHERE d.payload ->> 'document_type' = 'INVOICE'
      AND d.payload ->> 'schema_version' IN ('v1','v2')
)
SELECT
    document_key,
    item_index,
    FORMAT('$.lines[%s].sku', item_index) AS json_path,
    CASE
        WHEN jsonb_typeof(item_payload) <> 'object'
            THEN 'FAIL_WRONG_ITEM_STRUCTURE'
        WHEN item_payload -> 'sku' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(item_payload -> 'sku')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_NULL_OR_WRONG_TYPE'
        WHEN BTRIM(item_payload ->> 'sku') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS'
    END AS item_sku_result,
    CASE
        WHEN jsonb_typeof(item_payload) <> 'object'
            THEN 'INSUFFICIENT_DATA_ITEM_NOT_OBJECT'
        WHEN jsonb_typeof(item_payload -> 'quantity')
                IS DISTINCT FROM 'number'
            THEN 'FAIL_QUANTITY_MISSING_OR_WRONG_TYPE'
        ELSE 'PASS_VALUE_PRESENT'
    END AS item_quantity_required_result
FROM invoice_items
ORDER BY document_key, item_index;
```

In the sample data, `INV-1002` has `lines[1]` missing `sku` → error path **`$.lines[1].sku`**. The `quantity` check only verifies a number is present, not yet `quantity > 0` or integer type; that is a **separate validity/range rule**. An empty `lines=[]` produces zero item rows, so **`INVOICE_LINES_MIN_1` must exist at the document level**. Never report 100% SKU PASS on an empty array.

### 13.2. Difference Between Arrays Containing `null` and Absent Arrays

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'lines') = 'array'
            THEN jsonb_array_length(payload -> 'lines')
        ELSE NULL
    END AS line_count_if_array,
    jsonb_typeof(payload -> 'lines') AS lines_json_type
FROM dq_doc.documents
WHERE payload ->> 'document_type' = 'INVOICE';
```

| JSON | `lines_json_type` | Conclusion |
| --- | --- | --- |
| `"lines":[]` | `array`, length 0 | FAIL `MIN_ITEMS_1`. |
| `"lines":null` | `null` | FAIL array required-value. |
| No `lines` | SQL NULL | FAIL missing array path. |
| `"lines":{}` | `object` | FAIL structural type. |
| `"lines":[null]` | `array`, length 1 | Parent count PASS, **item structural FAIL**. |
| `"lines":[{"sku":"X"}]` | `array`, length 1 | Item SKU PASS, item quantity FAIL. |

Never coerce all of these to `ARRAY_LENGTH=0`: you destroy the evidence distinguishing absent, `null`, and wrong type.

### 13.3. Checking Tracking Code for Every Package in `COURIER`

```sql
WITH courier_packages AS (
    SELECT
        d.document_key,
        (p.ordinality - 1)::integer AS package_index,
        p.package_payload
    FROM dq_doc.documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'packages') = 'array'
                THEN d.payload -> 'packages'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS p(package_payload, ordinality)
    WHERE d.payload ->> 'document_type' = 'SHIPMENT_NOTICE'
      AND d.payload ->> 'schema_version' = 'v1'
      AND d.payload ->> 'delivery_mode' = 'COURIER'
)
SELECT
    document_key,
    package_index,
    FORMAT(
        '$.packages[%s].tracking_code',
        package_index
    ) AS json_path,
    CASE
        WHEN jsonb_typeof(package_payload) <> 'object'
            THEN 'FAIL_PACKAGE_NOT_OBJECT'
        WHEN package_payload -> 'tracking_code' IS NULL
            THEN 'FAIL_MISSING_TRACKING'
        WHEN jsonb_typeof(package_payload -> 'tracking_code')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_NULL_OR_WRONG_TYPE'
        WHEN BTRIM(package_payload ->> 'tracking_code') = ''
            THEN 'FAIL_BLANK_TRACKING'
        ELSE 'PASS'
    END AS tracking_required_result
FROM courier_packages
ORDER BY document_key, package_index;
```

`SHP-1004` has package 0 PASS, package 1 `FAIL_BLANK_TRACKING`. Also check `package_id` per item and detect duplicate package IDs. If a contract allows certain carriers to omit tracking, the condition must include `carrier_service_type`/effective policy; never automatically treat every missing tracking code as N/A.

### 13.4. `CREDIT_NOTE`: Every Adjustment Needs `line_id` and `amount`

```sql
WITH credit_adjustments AS (
    SELECT
        d.document_key,
        (a.ordinality - 1)::integer AS adjustment_index,
        a.adjustment_payload
    FROM dq_doc.documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'adjustments') = 'array'
                THEN d.payload -> 'adjustments'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS a(adjustment_payload, ordinality)
    WHERE d.payload ->> 'document_type' = 'CREDIT_NOTE'
      AND d.payload ->> 'schema_version' = 'v1'
)
SELECT
    document_key,
    adjustment_index,
    CASE
        WHEN jsonb_typeof(adjustment_payload) <> 'object'
            THEN 'FAIL_ITEM_NOT_OBJECT'
        WHEN jsonb_typeof(adjustment_payload -> 'line_id')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_LINE_ID_MISSING_OR_WRONG_TYPE'
        WHEN BTRIM(adjustment_payload ->> 'line_id') = ''
            THEN 'FAIL_LINE_ID_BLANK'
        ELSE 'PASS'
    END AS line_id_required_result,
    CASE
        WHEN jsonb_typeof(adjustment_payload) <> 'object'
            THEN 'INSUFFICIENT_DATA_ITEM_NOT_OBJECT'
        WHEN jsonb_typeof(adjustment_payload -> 'amount')
                IS DISTINCT FROM 'number'
            THEN 'FAIL_AMOUNT_MISSING_OR_WRONG_TYPE'
        ELSE 'PASS'
    END AS amount_required_result
FROM credit_adjustments
ORDER BY document_key, adjustment_index;
```

`amount=0` is still considered **present**. Whether 0 is permitted or whether the sign/credit cap is reasonable belongs to business validity/accuracy and requires an authoritative source.

### 13.5. Reconciling Element Counts Against Source

An array with 5 items where 4 have all fields cannot be called "document complete" just because the first element PASSED. Summary:

```text
expected_items_from_manifest = 5
observed_array_items = 5
verified_item_required_pass = 4
verified_item_required_fail = 1

item_required_pass_share = 4/5 = 80%
document_has_mandatory_fail = true
```

**However**, if the source actually expected 6 items and the payload sent only 5, you also have **one completely absent item**. `jsonb_array_elements(payload)` cannot detect it; you need expected line IDs/counts from a manifest/source order or independent source ledger. Different counts must keep separate denominators.

## 14. PostgreSQL: Storing Rule Instances, Failures, and Coverage

### 14.1. Rules Are Versioned Data, Not Just `CASE` Expressions

A rule entry:

```yaml
rule_id: INVOICE_LINE_SKU_REQUIRED
rule_version: "v1.0"
contract_key:
  document_type: "INVOICE"
  schema_version: ["v1", "v2"]
scope: "FOR_EACH_ITEM"
parent_path: "$.lines"
target_path: "$.lines[*].sku"
parent_requirement: "NONEMPTY_ARRAY"
target_requirement: "NON_BLANK_STRING"
severity: "BLOCK_PUBLISH"
owner: "invoice-data-steward"
effective_from: "2026-11-01"
```

From the rule catalog, generate **expected check instances**, including document-level and per-item rows when the parent array is valid. If the parent array is missing/wrong-type, the expected **parent structural check** must still exist; never report all items passing simply because zero item checks were generated.

### 14.2. Expected-vs-Actual Model with Stable Keys

```sql
CREATE TABLE dq_doc.expected_checks (
    verification_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    document_key text NOT NULL,
    source_revision bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    item_path text NOT NULL DEFAULT '$',
    mandatory boolean NOT NULL DEFAULT true,
    hard_gate boolean NOT NULL DEFAULT false,
    PRIMARY KEY (
        verification_run_id, tenant_id, source_system,
        document_key, source_revision, rule_id, item_path
    ),
    FOREIGN KEY (
        tenant_id, source_system, document_key, source_revision
    ) REFERENCES dq_doc.documents (
        tenant_id, source_system, document_key, source_revision
    )
);

CREATE TABLE dq_doc.rule_results (
    verification_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    document_key text NOT NULL,
    source_revision bigint NOT NULL,
    rule_id text NOT NULL,
    item_path text NOT NULL,
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'SUCCEEDED','FAILED','TIMEOUT','NOT_STARTED'
        )
    ),
    quality_outcome text CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    reason_code text,
    error_kind text,
    evidence_ref text,
    evaluated_payload_hash text,
    applicability_verified boolean NOT NULL DEFAULT false,
    evaluated_at timestamptz,
    PRIMARY KEY (
        verification_run_id, tenant_id, source_system,
        document_key, source_revision, rule_id, item_path
    ),
    FOREIGN KEY (
        verification_run_id, tenant_id, source_system,
        document_key, source_revision, rule_id, item_path
    ) REFERENCES dq_doc.expected_checks (
        verification_run_id, tenant_id, source_system,
        document_key, source_revision, rule_id, item_path
    )
);
```

`item_path` is `$` for a document rule or `$.lines[1].sku` for an item-level rule. If array lines have a stable `line_id`, store **`line_id`** in addition to index to trace across reorders; index is the position in the **evaluated payload version**, not a permanent identity. When a source reorders lines, never use the old index to match the same business line between two revisions.

### 14.3. Reconciling Every Expected Check

```sql
WITH checks AS (
    SELECT
        e.verification_run_id,
        e.document_key,
        e.source_revision,
        e.rule_id,
        e.rule_version,
        e.item_path,
        e.mandatory,
        e.hard_gate,
        r.execution_status,
        r.quality_outcome,
        r.reason_code,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.evaluated_payload_hash
                 IS DISTINCT FROM d.payload_hash
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_result
    FROM dq_doc.expected_checks AS e
    JOIN dq_doc.documents AS d
      ON d.tenant_id = e.tenant_id
     AND d.source_system = e.source_system
     AND d.document_key = e.document_key
     AND d.source_revision = e.source_revision
    LEFT JOIN dq_doc.rule_results AS r
      ON r.verification_run_id = e.verification_run_id
     AND r.tenant_id = e.tenant_id
     AND r.source_system = e.source_system
     AND r.document_key = e.document_key
     AND r.source_revision = e.source_revision
     AND r.rule_id = e.rule_id
     AND r.item_path = e.item_path
    WHERE e.verification_run_id = :run_id
)
SELECT
    document_key,
    source_revision,
    rule_id,
    item_path,
    mandatory,
    hard_gate,
    execution_status,
    quality_outcome,
    effective_result,
    reason_code
FROM checks
ORDER BY document_key, rule_id, item_path;
```

If an expected rule lacks a result, it surfaces as **`MISSING_RESULT`**. `TIMEOUT` is also never assigned quality FAIL. If a `PASS` from a previous revision was reused with a mismatched payload hash, the result is marked MISSING. **An N/A result without evidence** must not enter verified N/A just because a producer claimed it "needed no check."

### 14.4. Aggregating Rule Results Does Not Equal Counting Documents

Reuse CTE `checks` from Section 14.3, replacing the final SELECT with:

```sql
SELECT
    COUNT(*) AS expected_rule_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'PASS'
    ) AS pass_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'FAIL'
    ) AS fail_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'INSUFFICIENT_DATA'
    ) AS insufficient_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'MISSING_RESULT'
    ) AS missing_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'NOT_APPLICABLE'
    ) AS verified_na_instances,
    COUNT(*) FILTER (
        WHERE mandatory IS TRUE
          AND effective_result NOT IN (
              'PASS','NOT_APPLICABLE'
          )
    ) AS mandatory_not_satisfied,
    COUNT(*) FILTER (
        WHERE hard_gate IS TRUE
          AND effective_result = 'FAIL'
    ) AS hard_fail_instances
FROM checks;
```

These are **rule instance counts**, of which a single document may have many. To report "failing documents," aggregate separately by `(tenant,source,document_key,source_revision)`, for instance `COUNT(DISTINCT (tenant_id, source_system, document_key, source_revision)) FILTER (WHERE effective_result='FAIL')` over a CTE retaining all key columns. Never use `COUNT(*)` of an item-checks table as the document count.

### 14.5. Denominator Gaps Caused by Unparsed Documents

As written, `expected_checks` has a foreign key to already-parsed `documents`. That means it **cannot automatically detect completely missing documents or unparseable raw payloads**. To verify true pipeline completion:

1. Obtain `expected_documents` from an independent producer/source manifest.
2. JOIN to raw ingest receipts and parsed documents to classify `MISSING_SOURCE/UNPARSABLE/READY`.
3. For `READY`, generate expected rules per contract and score P/F/U/N/A.
4. Only when all steps above are complete, calculate document-level quality scores and publish gates.

A source with 1,000 expected documents where only 900 parse can score 100% PASS on those 900 **yet still FAIL completeness/parseability across all 1,000**. Never advertise 100% data quality from a subset that filtered out failures.

### 14.6. Calculating Rates with Clear Units

Suppose 100 `BUSINESS/VN` invoices are complete in the manifest:

```text
tax_rule_expected_invoices = 100
tax_id_pass = 86
tax_id_fail = 10
tax_id_insufficient = 4
tax_id_verified_n_a = 0

verified_tax_presence_pass_share
    = 86 / 100 = 86%

tax_rule_decision_coverage
    = (86 + 10) / 100 = 96%
```

If there are an additional 200 `PERSON` invoices verified as N/A, **do not** add those 200 into the denominator of 100 for the tax-ID-required rule. If the 4 UNKNOWNs are later verified as `BUSINESS/VN`, update the denominator and decision history under the manifest version, never flipping UNKNOWN to N/A merely because tax ID is absent.

## 15. Java 17: Validating Required Fields by Type/Version and Hierarchical Paths

Java 17 does not include a standard JSON parser in the JDK. The example below accepts a `Map<String,Object>` produced by a **trusted JSON decoder** from the raw payload. The decoder must distinguish absent keys (`containsKey=false`) from JSON `null` (`containsKey=true, get=null`), preserve lists/objects, and enforce numeric/string policies. **Never parse JSON using string splitting or regex.**

### 15.1. Result Model with Exact Paths

The Java class below makes no database calls, publishes to no brokers, and mutates no source data. It is a **pure validator** demonstrating the contract; production needs a schema registry/version/effective-date lookup, owner, and raw parser layer.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class RequiredDocumentFields {

    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Finding(
        String ruleId,
        String jsonPath,
        Outcome outcome,
        String reasonCode
    ) {}

    public static List<Finding> evaluate(
        Map<String, Object> document
    ) {
        List<Finding> findings = new ArrayList<>();

        if (document == null) {
            findings.add(new Finding(
                "DOCUMENT_STRUCTURE",
                "$",
                Outcome.INSUFFICIENT_DATA,
                "PARSED_DOCUMENT_NOT_AVAILABLE"
            ));
            return List.copyOf(findings);
        }

        requiredString(
            findings, document, "document_type",
            "DOCUMENT_TYPE_REQUIRED", "$.document_type"
        );
        requiredString(
            findings, document, "schema_version",
            "SCHEMA_VERSION_REQUIRED", "$.schema_version"
        );
        requiredString(
            findings, document, "document_id",
            "DOCUMENT_ID_REQUIRED", "$.document_id"
        );
        requiredString(
            findings, document, "issued_at",
            "ISSUED_AT_REQUIRED", "$.issued_at"
        );

        Object typeRaw = document.get("document_type");
        Object versionRaw = document.get("schema_version");
        if (!(typeRaw instanceof String type)
                || type.isBlank()
                || !(versionRaw instanceof String version)
                || version.isBlank()) {
            findings.add(new Finding(
                "DOCUMENT_CONTRACT_READY",
                "$",
                Outcome.INSUFFICIENT_DATA,
                "DISCRIMINATOR_OR_VERSION_NOT_DECIDABLE"
            ));
            return List.copyOf(findings);
        }

        boolean supported = switch (type) {
            case "INVOICE" ->
                "v1".equals(version) || "v2".equals(version);
            case "CREDIT_NOTE", "SHIPMENT_NOTICE" ->
                "v1".equals(version);
            default -> false;
        };
        if (!supported) {
            findings.add(new Finding(
                "DOCUMENT_CONTRACT_SUPPORTED",
                "$",
                Outcome.FAIL,
                "UNSUPPORTED_TYPE_VERSION_PAIR"
            ));
            findings.add(new Finding(
                "TYPE_SPECIFIC_RULES",
                "$",
                Outcome.INSUFFICIENT_DATA,
                "NO_APPROVED_RULE_SET_FOR_DOCUMENT"
            ));
            return List.copyOf(findings);
        }

        findings.add(new Finding(
            "DOCUMENT_CONTRACT_SUPPORTED",
            "$",
            Outcome.PASS,
            "SUPPORTED_TYPE_AND_SCHEMA_VERSION"
        ));

        switch (type) {
            case "INVOICE" ->
                validateInvoice(document, version, findings);
            case "CREDIT_NOTE" ->
                validateCreditNote(document, findings);
            case "SHIPMENT_NOTICE" ->
                validateShipment(document, findings);
            default -> throw new IllegalStateException(
                "Previously validated discriminator"
            );
        }

        return List.copyOf(findings);
    }

    private static void validateInvoice(
        Map<String, Object> d,
        String schemaVersion,
        List<Finding> out
    ) {
        requiredString(
            out, d, "country",
            "INVOICE_COUNTRY_REQUIRED", "$.country"
        );
        requiredString(
            out, d, "currency",
            "INVOICE_CURRENCY_REQUIRED", "$.currency"
        );

        Map<?, ?> buyer = requiredObject(
            out, d, "buyer",
            "INVOICE_BUYER_OBJECT", "$.buyer"
        );
        if (buyer != null) {
            requiredString(
                out, buyer, "id",
                "INVOICE_BUYER_ID", "$.buyer.id"
            );
            requiredString(
                out, buyer, "kind",
                "INVOICE_BUYER_KIND", "$.buyer.kind"
            );
        }
        checkConditionalBuyerTaxId(d, buyer, out);

        Map<?, ?> total = requiredObject(
            out, d, "total",
            "INVOICE_TOTAL_OBJECT", "$.total"
        );
        if (total != null) {
            requiredNumber(
                out, total, "amount",
                "INVOICE_TOTAL_AMOUNT", "$.total.amount"
            );
        }

        List<?> lines = requiredNonEmptyArray(
            out, d, "lines",
            "INVOICE_LINES_NONEMPTY", "$.lines"
        );
        if (lines != null) {
            for (int i = 0; i < lines.size(); i++) {
                String path = "$.lines[" + i + "]";
                Map<?, ?> line = itemObject(
                    out, lines.get(i), "INVOICE_LINE_OBJECT", path
                );
                if (line == null) {
                    continue;
                }
                requiredString(
                    out, line, "line_id",
                    "INVOICE_LINE_ID", path + ".line_id"
                );
                requiredString(
                    out, line, "sku",
                    "INVOICE_LINE_SKU", path + ".sku"
                );
                requiredNumber(
                    out, line, "quantity",
                    "INVOICE_LINE_QUANTITY",
                    path + ".quantity"
                );
            }
        }

        if ("v2".equals(schemaVersion)) {
            Map<?, ?> seller = requiredObject(
                out, d, "seller",
                "INVOICE_V2_SELLER_OBJECT", "$.seller"
            );
            if (seller != null) {
                requiredString(
                    out, seller, "id",
                    "INVOICE_V2_SELLER_ID", "$.seller.id"
                );
            }
        } else {
            out.add(new Finding(
                "INVOICE_V2_SELLER_ID",
                "$.seller.id",
                Outcome.NOT_APPLICABLE,
                "INVOICE_V1_CONTRACT"
            ));
        }
    }

    private static void checkConditionalBuyerTaxId(
        Map<String, Object> document,
        Map<?, ?> buyer,
        List<Finding> out
    ) {
        String rule = "INVOICE_BUSINESS_VN_TAX_ID";
        String path = "$.buyer.tax_id";
        if (buyer == null) {
            out.add(new Finding(
                rule, path, Outcome.INSUFFICIENT_DATA,
                "BUYER_OBJECT_INVALID"
            ));
            return;
        }

        Object countryRaw = document.get("country");
        Object kindRaw = buyer.get("kind");
        if (!(countryRaw instanceof String country)
                || country.isBlank()
                || !(kindRaw instanceof String kind)
                || (!"BUSINESS".equals(kind)
                    && !"PERSON".equals(kind))) {
            out.add(new Finding(
                rule, path, Outcome.INSUFFICIENT_DATA,
                "CONDITIONAL_APPLICABILITY_UNKNOWN"
            ));
            return;
        }
        // The caller must independently verify canonical country
        // and buyer kind code sets before treating this condition as proof.
        if (!"VN".equals(country)
                || "PERSON".equals(kind)) {
            out.add(new Finding(
                rule, path, Outcome.NOT_APPLICABLE,
                "BUSINESS_VN_CONDITION_FALSE"
            ));
            return;
        }
        requiredString(
            out, buyer, "tax_id", rule, path
        );
    }

    private static void validateCreditNote(
        Map<String, Object> d,
        List<Finding> out
    ) {
        Map<?, ?> original = requiredObject(
            out, d, "original_invoice",
            "CREDIT_ORIGINAL_INVOICE_OBJECT",
            "$.original_invoice"
        );
        if (original != null) {
            requiredString(
                out, original, "id",
                "CREDIT_ORIGINAL_INVOICE_ID",
                "$.original_invoice.id"
            );
        }
        requiredString(
            out, d, "reason_code",
            "CREDIT_REASON_CODE", "$.reason_code"
        );
        List<?> adjustments = requiredNonEmptyArray(
            out, d, "adjustments",
            "CREDIT_ADJUSTMENTS_NONEMPTY",
            "$.adjustments"
        );
        if (adjustments == null) {
            return;
        }
        for (int i = 0; i < adjustments.size(); i++) {
            String path = "$.adjustments[" + i + "]";
            Map<?, ?> a = itemObject(
                out, adjustments.get(i),
                "CREDIT_ADJUSTMENT_OBJECT", path
            );
            if (a == null) {
                continue;
            }
            requiredString(
                out, a, "line_id",
                "CREDIT_ADJUSTMENT_LINE_ID",
                path + ".line_id"
            );
            requiredNumber(
                out, a, "amount",
                "CREDIT_ADJUSTMENT_AMOUNT",
                path + ".amount"
            );
        }
    }

    private static void validateShipment(
        Map<String, Object> d,
        List<Finding> out
    ) {
        requiredString(
            out, d, "delivery_mode",
            "SHIPMENT_DELIVERY_MODE",
            "$.delivery_mode"
        );
        Object modeRaw = d.get("delivery_mode");
        if (!(modeRaw instanceof String mode)) {
            out.add(new Finding(
                "SHIPMENT_DELIVERY_MODE_ALLOWED",
                "$.delivery_mode",
                Outcome.INSUFFICIENT_DATA,
                "DELIVERY_MODE_NOT_USABLE_FOR_BRANCH"
            ));
            return;
        }
        if (!"COURIER".equals(mode)
                && !"PICKUP".equals(mode)) {
            out.add(new Finding(
                "SHIPMENT_DELIVERY_MODE_ALLOWED",
                "$.delivery_mode",
                Outcome.FAIL,
                "DELIVERY_MODE_OUTSIDE_ALLOWED_SET"
            ));
            out.add(new Finding(
                "SHIPMENT_BRANCH_REQUIRED_FIELDS",
                "$",
                Outcome.INSUFFICIENT_DATA,
                "CANNOT_SELECT_BRANCH_FOR_INVALID_MODE"
            ));
            return;
        }

        if ("PICKUP".equals(mode)) {
            out.add(new Finding(
                "COURIER_TRACKING_REQUIRED",
                "$.packages[*].tracking_code",
                Outcome.NOT_APPLICABLE,
                "PICKUP_MODE"
            ));
            Map<?, ?> pickup = requiredObject(
                out, d, "pickup_location",
                "PICKUP_LOCATION_OBJECT",
                "$.pickup_location"
            );
            if (pickup != null) {
                requiredString(
                    out, pickup, "id",
                    "PICKUP_LOCATION_ID",
                    "$.pickup_location.id"
                );
            }
            return;
        }

        out.add(new Finding(
            "PICKUP_LOCATION_ID",
            "$.pickup_location.id",
            Outcome.NOT_APPLICABLE,
            "COURIER_MODE"
        ));
        List<?> packages = requiredNonEmptyArray(
            out, d, "packages",
            "COURIER_PACKAGES_NONEMPTY", "$.packages"
        );
        if (packages == null) {
            return;
        }
        for (int i = 0; i < packages.size(); i++) {
            String path = "$.packages[" + i + "]";
            Map<?, ?> p = itemObject(
                out, packages.get(i),
                "COURIER_PACKAGE_OBJECT", path
            );
            if (p == null) {
                continue;
            }
            requiredString(
                out, p, "package_id",
                "COURIER_PACKAGE_ID",
                path + ".package_id"
            );
            requiredString(
                out, p, "tracking_code",
                "COURIER_TRACKING_REQUIRED",
                path + ".tracking_code"
            );
        }
    }

    private static Map<?, ?> requiredObject(
        List<Finding> out,
        Map<?, ?> parent,
        String name,
        String rule,
        String path
    ) {
        Object value = parent.get(name);
        if (value instanceof Map<?, ?> obj) {
            out.add(new Finding(
                rule, path, Outcome.PASS, "OBJECT_PRESENT"
            ));
            return obj;
        }
        out.add(new Finding(
            rule, path, Outcome.FAIL,
            !parent.containsKey(name)
                ? "MISSING_OBJECT"
                : value == null
                    ? "EXPLICIT_NULL_OBJECT"
                    : "WRONG_PARENT_TYPE"
        ));
        return null;
    }

    private static Map<?, ?> itemObject(
        List<Finding> out,
        Object value,
        String rule,
        String path
    ) {
        if (value instanceof Map<?, ?> obj) {
            out.add(new Finding(
                rule, path, Outcome.PASS, "ITEM_OBJECT_PRESENT"
            ));
            return obj;
        }
        out.add(new Finding(
            rule, path, Outcome.FAIL,
            value == null ? "NULL_ARRAY_ITEM" : "WRONG_ITEM_TYPE"
        ));
        return null;
    }

    private static List<?> requiredNonEmptyArray(
        List<Finding> out,
        Map<?, ?> parent,
        String name,
        String rule,
        String path
    ) {
        Object value = parent.get(name);
        if (!(value instanceof List<?> items)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL,
                !parent.containsKey(name)
                    ? "MISSING_ARRAY"
                    : value == null
                        ? "NULL_ARRAY"
                        : "WRONG_ARRAY_TYPE"
            ));
            return null;
        }
        if (items.isEmpty()) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "EMPTY_ARRAY"
            ));
            return items;
        }
        out.add(new Finding(
            rule, path, Outcome.PASS, "ARRAY_NONEMPTY"
        ));
        return items;
    }

    private static void requiredString(
        List<Finding> out,
        Map<?, ?> parent,
        String name,
        String rule,
        String path
    ) {
        if (!parent.containsKey(name)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "MISSING_PATH"
            ));
        } else if (parent.get(name) == null) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "EXPLICIT_NULL"
            ));
        } else if (!(parent.get(name) instanceof String s)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "WRONG_VALUE_TYPE"
            ));
        } else if (s.strip().isEmpty()) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "BLANK_STRING"
            ));
        } else {
            out.add(new Finding(
                rule, path, Outcome.PASS, "STRING_VALUE_PRESENT"
            ));
        }
    }

    private static void requiredNumber(
        List<Finding> out,
        Map<?, ?> parent,
        String name,
        String rule,
        String path
    ) {
        Object value = parent.get(name);
        if (!parent.containsKey(name)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "MISSING_PATH"
            ));
        } else if (value == null) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "EXPLICIT_NULL"
            ));
        } else if (!(value instanceof Number)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "WRONG_VALUE_TYPE"
            ));
        } else {
            out.add(new Finding(
                rule, path, Outcome.PASS, "NUMBER_VALUE_PRESENT"
            ));
        }
    }
}
```

### 15.2. Assumptions That Must Not Be Overlooked

1. `Map<String,Object>` is an **already-parsed** result; if the decoder throws an exception, record `parse_status=FAILED`, retain raw evidence, and never call `evaluate(null)` as a completeness conclusion for all paths.
2. `Map.containsKey` distinguishes **absent path** from JSON `null`, whereas `Map.get` does not; the example uses both.
3. Java `String.strip()` strips many Unicode whitespaces yet does not cover every invisible/zero-width character variant; when used as a legal hard gate, normalize under an explicit policy, retain raw bytes, and test Unicode.
4. `Number` represents a numeric value; however, `Double.NaN` or infinity from a custom decoder, out-of-range numbers, or improper precision/currency scale must not PASS validity by default. Use `BigDecimal` for money and check type/precision/range separately.
5. Countries other than `VN` take the N/A tax-ID branch once read as a string; in a real system, **the country code must pass validity/reference checks as a trusted code** before serving as applicability proof. Otherwise, an invalid country type/code must yield U for the conditional rule, not N/A.
6. When `delivery_mode` is missing/null/wrong type, the required rule FAILS and branch selection is U. When it is a string outside `COURIER/PICKUP`, the code emits a **domain FAIL** for `SHIPMENT_DELIVERY_MODE_ALLOWED` and U for dependent fields; do not mark them N/A.
7. A wrong-type parent object emits a FAIL on the **structural rule** without generating leaf checks; the aggregation layer must understand that leaves were **not evaluated due to parent failure**, rather than treating 0 leaf results as 100% PASS.
8. `NOT_APPLICABLE` in Java is trustworthy only if parser/contract selection and condition fields were verified; never allow a client to self-declare `PERSON` to dodge tax ID requirements when the business verified it as `BUSINESS`.
9. The code only validates **basic presence/type**; it does not yet perform referential lookup, date-time parsing, uniqueness, sum-of-lines, sign/amount semantics, or downstream sync. Those belong to other DQ rules.

### 15.3. Why Return Results by `jsonPath` Instead of a Single Boolean?

An invoice can have 500 lines. Returning only `false` leaves reviewers unaware which line lacked SKU or whether a parent object had the wrong type. `Finding(ruleId,jsonPath,outcome,reasonCode)` enables:

- Navigating straight to the faulty element, e.g. `$.lines[371].sku`.
- Using `ruleId + item_path` as the check instance key.
- Tracking failing item counts and failing document counts separately.
- Comparing pre-/post-fix payloads by exact `source_revision` and `payload_hash`.
- Routing remediation/quarantine to the owner of that document type.

If an array is reordered, **indices in the path change**, so a stable `line_id` is also needed to reconcile the same business line across revisions. Never use index as the sole identity of an issued invoice line.

## 16. Integrating Required-Field Checks into Batch and Stream Pipelines

### 16.1. Control Architecture from Source to Publication

```mermaid
flowchart TD
    A["Expected source manifest + raw document"] --> B{"Parse JSON/XML into structure?"}
    B -->|No| C["PARSE_FAIL + quarantine raw + reason"]
    B -->|Yes| D["Validate discriminator/type/version"]
    D -->|Unknown| E["Contract U/FAIL + steward review"]
    D -->|Known| F["Structural paths: object/array/item"]
    F --> G["Conditional required fields by type/version"]
    G --> H["Validity / reference / accuracy / uniqueness"]
    H --> I{"Mandatory gate + coverage complete?"}
    I -->|FAIL/unknown| J["Quarantine or pending evidence + owner"]
    I -->|Pass| K["Versioned curated output + publish"]
    J --> L["Correct source or transform with version"]
    L --> M["Replay / re-evaluate same expected scope"]
    M --> F
    K --> N["Consumer reconciliation + SLA"]
```

**Never let the JSONB `documents` table replace the raw source ledger.** A payload with broken JSON creates no JSONB row, yet still belongs to the source expected manifest; checking only `dq_doc.documents` drops all parse failures from the figures.

### 16.2. Independent Quality Gates

| Gate | Condition | If Failed |
| --- | --- | --- |
| **Arrival** | Expected raw document IDs/partitions arrived at source watermark. | Source incomplete → U or completeness FAIL after deadline/manifest lock. |
| **Parse** | Raw readable by approved parser, no policy-violating duplicate keys. | Parse validity FAIL; quarantine raw bytes/evidence. |
| **Contract selection** | Valid discriminator type/version, registry/scope sufficient. | Unsupported type/version FAIL or U if registry unready. |
| **Structure** | Parent objects/arrays have right types and array cardinality passes. | Structural FAIL; dependent leaf checks blocked/U. |
| **Conditional required** | Applicable fields hold usable values for right type/version/condition. | FAIL by path or U when condition unknown. |
| **Reference/business truth** | IDs/codes/amounts match finalized authoritative source. | U if reference unready; FAIL if evidence proves error. |
| **Publish** | Hard gates pass, expected checks accounted for, owner/waiver clear. | Do not auto-publish records lacking sufficient evidence. |
| **Consumer** | Required targets applied right revision and reconciled payload. | Replay/rebuild/incident; never treat "event sent" as done. |

A document with complete fields can still violate **accuracy**, and a report passing only required-field checks must never be called "passing all six data quality dimensions."

### 16.3. Selecting One Authoritative Revision on Re-Run

Suppose `INV-1002` revision 1 lacks tax ID, and revision 2 supplies it with evidence:

```text
key = (T1, ERP_A, INV-1002)
rev1: tax_id missing; rule FAIL; decision version D1
rev2: tax_id supplied; rule PASS; decision version D2
```

Workflow:

1. Source owner approves the fix and increments `source_revision`; raw rev1 is kept per retention.
2. Processor ingests rev2 via event/CDC with stable document key, source sequence, and payload hash.
3. Re-run **the exact `rule_set/schema_version`** on rev2; never copy rev1's PASS/F onto rev2.
4. Append to the decision ledger D2 `supersedes D1`, upserting current projection only by proven revision/version.
5. Emit outbox revision event; consumers deduplicate and prevent rev1 from overwriting rev2.
6. Reconcile derived results, invoices/reports, and any external side effects.

If source rev2 is a correction yet carries `schema_version=v2`, that is a **contract/semantics change**—pin the matching rule set rather than comparing `tax_id` alone and assuming everything is fine.

### 16.4. Partial Document Updates and JSON Patches

A message shaped like:

```json
{
  "document_id": "INV-1002",
  "revision": 2,
  "patch": {
    "buyer": {"tax_id": "0311112222"}
  }
}
```

is a **partial update**, not a complete invoice. Running invoice required-field rules directly on `patch` will falsely flag dozens of missing fields simply because they **were not changed**.

Right design:

1. Identify `message_type=PATCH` and the update protocol contract.
2. Ensure base document revision, edit permissions, and expected old version exist.
3. Apply the patch with deterministic merge rules (distinguishing field deletion, setting `null`, merging objects, and replacing arrays).
4. After assembling the **full-state document rev2**, run required-field rules on rev2.
5. Audit old/new diff, publish rev2, and evaluate downstream impact.

**Never assume JSON Merge Patch, JSON Patch, and an object containing a `patch` field share the same semantics.** Each protocol defines `null`, arrays, and replacement differently; pick one per source contract and verify with tests.

### 16.5. Late-Arriving Nested Children

A producer sends an invoice header first, with line items arriving from another source minutes later. If the contract marks headers **provisional** until `document_finalized_at`, running `lines MIN_ITEMS 1` on an unfinalized header should yield `INSUFFICIENT_DATA/PENDING_SOURCE` at the lifecycle gate rather than prematurely calling the invoice incomplete. Once finalization/manifest is complete and `lines` is still empty, then FAIL completeness.

Conversely, if the contract promises each `INVOICE_CREATED` is full-state final, missing `lines` can FAIL immediately. **Never infer "partial vs. final" from missing fields**: require a source-proven message/document lifecycle stage.

### 16.6. Quarantine Must Have a Fix and Re-Check Path

A quarantine entry should hold:

```yaml
case_id: "DQ-INV-1002-20261210"
tenant_id: "T1"
source_system: "ERP_A"
document_key: "INV-1002"
source_revision: 1
document_type: "INVOICE"
schema_version: "v1"
rule_id: "INVOICE_BUSINESS_VN_TAX_ID"
item_path: "$.buyer.tax_id"
outcome: "FAIL"
reason_code: "MISSING_PATH"
evidence_ref: "restricted-payload-reference"
owner: "invoice-data-steward"
resolution_state: "AWAITING_SOURCE_CORRECTION"
```

Quarantine does not mean "handled." When source rev2 arrives with proof, create a new decision; never delete case rev1 without an audit trail. **Never write plaintext tax IDs** into uncontrolled logs/queues/quarantine metadata.

### 16.7. When Are Exceptions Allowed?

Some documents lack a field due to a valid business exception, such as a jurisdiction/legal rule conditionally exempting a field. Never turn FAIL into PASS by faking JSON:

- Record `exception_id`, applicability conditions, owner/approver, effective window, and rationale.
- Preserve the **true rule outcome**, storing a separate **decision waiver** if policy permits publication.
- Never apply a waiver tenant-wide when only one document/cohort was approved.
- Monitor waiver coverage and expiry, re-evaluating when policies expire.

**N/A** is for **rules that do not apply under the contract**; a **waiver** is an approved risk/exception acceptance for a rule that legitimately FAILS. The two are not the same.

## 17. Hierarchical Edge Cases Beyond the JSON Example

### 17.1. XML: Namespaces and Elements/Attributes

In XML, two paths:

```xml
<Invoice xmlns="urn:example:invoice:v1">
  <Buyer id="B-42">
    <Kind>BUSINESS</Kind>
  </Buyer>
</Invoice>
```

- `Buyer/@id` is an **attribute**.
- `Buyer/Kind/text()` is **element content**.
- The default namespace on `Invoice/Buyer/Kind` must be handled properly in XPath (bind a prefix or use a namespace-aware API).

An XPath lacking a namespace may match nothing even when the element exists; that is a **selector/check bug**, not a missing source field. Rules distinguishing absent elements, empty elements `<Kind/>`, `xsi:nil="true"`, and whitespace must be defined. When converting XML to JSON, preserve attribute/namespace mappings and cardinality.

### 17.2. Multi-Level Nested Arrays

An order has `shipments[].packages[].items[].sku`:

```json
{
  "shipments": [
    {
      "shipment_id": "S-1",
      "packages": [
        {
          "package_id": "PK-1",
          "items": [
            {"sku": "A"},
            {}
          ]
        }
      ]
    }
  ]
}
```

An error needs the path `$.shipments[0].packages[0].items[1].sku`. Validate **every array level**: if `packages` is legitimately empty per business policy, do not synthesize item rules for an inapplicable list; if `items` is empty when at least one item is required, that is a parent cardinality FAIL. Ensure flattening/joins do not cross-multiply item counts when multiple independent arrays exist.

### 17.3. Field Aliases and Renames Across Versions

`customer_no` in v1 might rename to `buyer.id` in v2. Checking only the v2 path on a v1 document falsely FAILS it. Mapping contracts should specify:

```text
type=INVOICE, version=v1 -> $.customer_no
type=INVOICE, version=v2 -> $.buyer.id
```

If both fields appear simultaneously with different values, do not arbitrarily pick one "preferred" field: check consistency, source priority/effective policy, and retain evidence. If using a fallback alias to cover missing fields, log `ALIAS_RESOLUTION_USED` and the applicable type/version rather than silently widening the contract.

### 17.4. Right Field Name at the Wrong Level

`buyer.tax_id` differs from `seller.tax_id`. A payload containing `seller.tax_id` does not make `buyer.tax_id` PASS. Similarly, `line_id` on an invoice line cannot substitute for `original_invoice.id` on a credit note. A JSON path engine must check the **exact structural location**, not recursive key search `$..tax_id`, when the contract requires a fixed path.

### 17.5. Document Lifecycle State

`DRAFT` may be permitted to omit certain fields; `APPROVED`/`ISSUED` requires completeness. If `lifecycle_state` is an extra condition:

```text
REQUIRE buyer.id
  IF document_type=INVOICE
  AND lifecycle_state IN (ISSUED, APPROVED)
```

If `lifecycle_state` is unclear, do not default to N/A. Such conditions should be versioned by type/version with a producer contract and transition history. Simply having `issued_at` does not prove a document is `ISSUED` if producers populate the field ahead of issuance.

### 17.6. Enums, Locales, and Unicode

`"BUSINESS"`, `"Business"`, and `"DOANH_NGHIEP"` may convey the same meaning under an approved mapping, yet never auto-normalize to `BUSINESS` without a governed code set. For Unicode identifiers, `strip()` or `BTRIM()` may miss invisible spacing characters; normalization/case-folding requires a contract and tests so two distinct IDs never collide into one.

### 17.7. Link Field Present Yet Target Missing

`original_invoice.id="INV-7777"` makes required-value PASS for `CREDIT_NOTE`. If the original invoice is missing in the registry, **referential integrity** may FAIL once sources are finalized, or be U if the target batch has not arrived yet. Never collapse required-field checks and orphan-reference checks into one error type.

### 17.8. Duplicate Array Elements or Changed Ordering

`lines[]` has `line_id` on every element, yet two lines share the same `line_id` in one invoice; required-value PASSES, while **uniqueness FAILS**. When a producer reorders lines, path indices change while logical `line_id` stays constant; before/after comparisons must key on `(invoice, line_id)` rather than index alone.

### 17.9. Sensitive Data and Traceability

Tax IDs, identity documents, and addresses may be sensitive data by policy. Retain `rule_id`, `json_path`, `reason_code`, `source_revision`, `payload_hash`, `evidence_ref`, restricting raw values to authorized systems. Unsalted/unkeyed hashes over small domains can be brute-forced; never assume hashing equals anonymization.

### 17.10. Locked Records That Cannot Be Directly Edited

An already-issued invoice may require a credit note/reversal under business rules and applicable law, rather than mutating the issued payload to pass validation. The DQ system must report the failure, link the case, preserve the original, and evaluate the valid correction document. A PASS on the new correction document never erases the historical FAIL on the old document.

## 18. Monitoring Required-Field Quality and Runbook

### 18.1. KPIs to Measure with Explicit Denominators

| KPI | Formula / Denominator | Purpose |
| --- | --- | --- |
| `raw_arrival_coverage` | Received raw logical documents / expected documents from source manifest. | Detects completely missing sources. |
| `parseable_share` | Parseable JSON/XML / received raw documents. | Retains documents that create no JSONB row. |
| `type_classification_coverage` | Recognized type/version / parsed documents. | Measures rule-set selection coverage. |
| `parent_structure_pass_share` | Valid parent objects/arrays / expected parent instances. | Catches structural errors blocking leaf checks. |
| `conditional_rule_applicability_coverage` | Rule instances with proven TRUE/FALSE condition / instances needing decision. | Prevents fake N/A when condition is UNKNOWN. |
| `mandatory_field_presence_share` | Required-value PASS / applicable expected checks. | Measures completeness, separating U/MISSING and N/A. |
| `per_item_required_pass_share` | Item-field checks PASS / evaluable item-field checks. | Measures fine-grained array quality. |
| `document_gate_pass_share` | Expected documents cleared to publish / scoped expected documents. | Reflects all hard gates/coverage. |
| `unknown_rule_share` | Mandatory U + missing result / expected mandatory instances. | Shows inconclusive evaluation share. |
| `wrong_type_rate` | Wrong-type fields/containers / expected field/container instances. | Detects schema drift. |
| `type_specific_missing_rate` | Documents missing a specific mandatory field / documents where rule applies. | Tracks defects by type/version/cohort. |
| `correction_recheck_coverage` | Rechecked affected revisions / expected revisions needing recheck. | Ensures fixes are not missed. |
| `consumer_revision_lag` | Source/current decision revision − consumer-applied revision per logical key. | Measures post-replay consistency. |

For every KPI, publish `grain, cohort, source checkpoint, contract version, rule version, evaluated_at`. Never sum sample sizes of `buyer.id`, `lines[].sku`, and `packages[].tracking_code` as if they all counted documents.

### 18.2. Numerical Example of Three Different Denominators

Suppose one day has **1,200 expected documents** from the source manifest:

```text
expected_documents = 1200
received_raw_documents = 1160
parseable_documents = 1120
recognized_type_and_schema = 1100

invoice_business_vn_applicable = 200
tax_id_required_pass = 180
tax_id_required_fail = 15
tax_id_rule_unknown_or_missing = 5
```

Calculations:

```text
source_arrival_coverage = 1160/1200 ≈ 96.67%
parse_success_among_received = 1120/1160 ≈ 96.55%
contract_recognition_among_parsed = 1100/1120 ≈ 98.21%
tax_rule_pass_among_applicable = 180/200 = 90%
tax_rule_decision_coverage = (180+15)/200 = 97.5%
```

**Never infer that 90% of all 1,200 documents have valid tax IDs.** Only **200** belong to the verified `BUSINESS/VN` branch, while other documents failed parsing or classification. Proven N/As on `PERSON`/other types are excluded from the 200; U/missing must be surfaced rather than silently dropped. Knowing end-to-end completion requires arrival/parse/contract coverage alongside other rule outcomes.

### 18.3. Why a Drop in Missing Rate After a Fix Still Doesn't Guarantee Better Quality

```text
Before: 100 documents missing field / 1000 expected = 10%
After:   20 documents missing field /  700 received = 2.86%
```

If 300 documents from the next period have not arrived yet, 2.86% covers only the received subset. If a new rule exempted that field on another subtype, errors dropped due to **applicability**, not improved source quality. Compare within identical type/version/cohort, complete sources, and stable rules (or restate per policy). **Never treat fewer alerts as proof of improved accuracy.**

### 18.4. Root-Cause Alerts

| Alert | Signal | Investigation Path |
| --- | --- | --- |
| `DOCUMENT_SOURCE_MISSING` | Manifest expects record, raw never arrived. | Producer, partition, CDC/watermark, source SLA. |
| `PARSE_FAILURE_SPIKE` | Raw arrived, parser cannot read. | Schema drift/encoding/duplicate keys. |
| `UNKNOWN_DOCUMENT_TYPE` | Discriminator missing from registry. | Producer contract, taxonomy, registration. |
| `SCHEMA_VERSION_UNSUPPORTED` | Type/version not yet approved. | Rollout, compatibility, effective time. |
| `PARENT_STRUCTURE_INVALID` | `buyer` became string or `lines` became object. | Producer/transform mapping, branch tests. |
| `CONDITIONAL_APPLICABILITY_UNKNOWN` | `country/buyer.kind` missing or invalid. | Recover condition data; never auto-N/A. |
| `REQUIRED_FIELD_FAIL_SPIKE` | Spike in FAILs for same rule/path/cohort. | Source defect, batch regression, hard gate/quarantine. |
| `ARRAY_ITEM_MISSING_SPIKE` | Lines or packages missing fields. | Index/line-ID lineage, producer child ingestion. |
| `EXPECTED_CHECK_MISSING` | Expected rule lacks a reliable result. | Validator timeout, pipeline failure, retry. |
| `CORRECTION_NOT_RECHECKED` | New source revision, quality run still uses old hash. | Re-evaluate, stale current projection. |
| `CONSUMER_REVISION_LAG` | Consumer has not applied corrected revision. | Outbox/inbox/checkpoint, replay, and reconciliation. |

A good alert includes `tenant/source/type/schema/version/rule/path/error kind, count, denominator, window, evidence_ref, owner, SLA`. Avoid putting raw tax IDs/PII in shared notifications.

### 18.5. Runbook: From Triage to Closing the Feedback Loop

**Phase A — Identify the Issue**

1. Verify all expected raw arrived per manifest/partition; never investigate only surviving JSONB rows.
2. Capture `tenant/source/document_key/source_revision` and `document_type/schema_version`.
3. Distinguish parse error, wrong root, unsupported contract, parent structural FAIL, leaf missing/null/blank, conditional U, and array item FAIL.
4. Verify effective policy/version and discriminator validity; never guess type from body fields.
5. Assess blast radius: how many expected documents, children/items, consumers, and reports used bad data.

**Phase B — Contain and Remediate**

1. Apply hard gates/quarantine per severity and recoverability without deleting raw.
2. Only the source/transform owner modifies fields per field ownership; record approval and version.
3. For full-state source errors, fix at source and emit a new revision with key/idempotency.
4. For partial patches, reconstruct full-state on the right base version before validating.
5. For new schemas/contracts, version rules and test compatibility; do not mutate historical v1 blindly.
6. For late-arriving source children, wait for finalization/manifest per SLA before declaring missing.

**Phase C — Re-Verify and Replay**

1. Re-run structural and conditional required rules **on the exact revision**.
2. Run remaining DATA_QUALITY rules: validity, accuracy, consistency, uniqueness, timeliness, overall completeness.
3. Verify expected rule instance counts, item paths, P/F/U/N/A, and execution missing counts.
4. Reconcile fixed sources with curated/golden snapshots and downstream outputs.
5. Persist the new decision version and outbox; consumers replay idempotently without letting old revisions overwrite new ones.
6. Close quarantine cases only with full evidence and owner sign-off, without erasing historical failures.

**Phase D — Prevent Recurrence**

1. RCA distinguishing source bug, serializer, schema mapping, validation gap, or arrival gap.
2. Add contract tests/fixtures for type/version/conditional unknown/nested arrays.
3. Review schema rollout, rollback, and source completeness monitoring.
4. Assign owner, deadline, acceptance criteria, and observation window for preventive actions.
5. Monitor false positives/false negatives using reviewers and independent source evidence.

### 18.6. Exit Criteria for Closing a Missing-Required-Field Incident

Never just check `files_written` or `validation_job_success`. Verify:

- Expected documents/partitions are complete per source manifest.
- In-scope FAILs are fixed or covered by valid waivers/risk acceptance; never fake outcomes to PASS.
- Remaining mandatory U/MISSING rules have owners/deadlines or explicit policy, never silently dropped from denominators.
- Raw/source/curated/consumer versions reconcile at a compatible checkpoint.
- Derived reports/aggregates are rebuilt if affected revisions changed outcomes.
- RCA/tests/monitoring have follow-up tasks and appropriate audit/retention.

**Closing an incident does not erase old FAIL decisions.** Retain versions, evidence, approver, and timestamps; if a new correction reintroduces the failure, reopen or link a new incident per policy.

## 19. Practice Exercises with Answers

### Exercise 1 — Selecting the Right Required-Field List

A batch has three JSON documents: `INVOICE`, `CREDIT_NOTE`, and `SHIPMENT_NOTICE`. An engineer applies `{document_id,issued_at,buyer.id,original_invoice.id,tracking_code}` as required across **all of them**.

**Question:** What are at least three design flaws in this check?

**Answer:** (1) `buyer.id` applies only to `INVOICE` in the sample contract; (2) `original_invoice.id` is mandatory only on `CREDIT_NOTE`; (3) `tracking_code` is mandatory **per package** only on `SHIPMENT_NOTICE/COURIER`; (4) ignoring type/version and `buyer.kind/country` triggers false positives on `PERSON`/`PICKUP` and misses invoice line items. Rule sets must be chosen by `document_type + schema_version + condition`.

### Exercise 2 — Missing, Null, Blank, or Wrong Type?

Checking `buyer.id` in an `INVOICE/v1`:

```json
[
  {"buyer": {}},
  {"buyer": {"id": null}},
  {"buyer": {"id": "   "}},
  {"buyer": {"id": 123}},
  {"buyer": {"id": "B-42"}}
]
```

**Answers respectively:** `MISSING_PATH` → FAIL; `EXPLICIT_NULL` → FAIL; `BLANK_STRING` → FAIL; `WRONG_VALUE_TYPE` → FAIL if contract requires string; `PASS` required-value. In the fourth case, a value **is present** but wrong-type, requiring a distinct reason rather than calling it missing. In practice, each array element here is an illustrative payload fragment, not a full invoice.

### Exercise 3 — Zero and `false`

`total.amount=0`, `quantity=0`, and `is_gift=false`. A generic validator runs an expression equivalent to `if (!value) FAIL_REQUIRED`.

**Answer:** Wrong, because `0` and `false` are **declared values**. `total.amount=0` may PASS presence and then be checked against free-invoice policy; `quantity=0` may FAIL range/domain; `is_gift=false` is a valid boolean when boolean is expected. Use existence/type checks rather than truthy/falsy checks.

### Exercise 4 — Tax ID for a `PERSON` Buyer

`INVOICE/v1` has `country=VN`, `buyer.kind=PERSON`, `buyer.id=B-44`, and no `buyer.tax_id`.

**Answer:** `BUYER_ID_REQUIRED=PASS`, `BUYER_TAX_ID_BUSINESS_VN=NOT_APPLICABLE` with evidence for `PERSON/VN` under the illustrative contract. Do not add N/A to FAIL or require individuals to have tax IDs when policy does not require it.

### Exercise 5 — Unknown Condition

`INVOICE/v1` is missing `buyer.kind` and `buyer.tax_id`, while `country=VN`.

**Answer:** `BUYER_KIND_REQUIRED=FAIL` if `buyer` object structure is valid, while `BUYER_TAX_ID_BUSINESS_VN=INSUFFICIENT_DATA` because we cannot tell whether the buyer is `BUSINESS` or `PERSON`. Never turn U into N/A just because `tax_id` is absent.

### Exercise 6 — V1/V2 Cannot Be Checked Against the Same Field Set

`INV-1001` is `INVOICE/v1` without `seller.id`; `INV-1006` is `INVOICE/v2` also without `seller.id`.

**Answer:** `INVOICE_V2_SELLER_ID` on v1 is **N/A by version**, and on v2 is **FAIL** (or structural parent FAIL + dependent leaf U under the split-error model). A newly mandated rule must not retroactively fail v1 documents without a migration/restatement policy.

### Exercise 7 — `CREDIT_NOTE` Missing Original Link

`CN-1003` has `original_invoice={}`, `reason_code="RETURN"`, adjustments with `line_id` and `amount=-250000`.

**Answer:** `original_invoice.id` FAILS `MISSING_PATH`; `reason_code` and adjustment `amount` PASS required-value. Negative amounts **are not missing**. Once the original invoice ID is supplied, referential integrity/authorization/source-of-truth must still be verified separately.

### Exercise 8 — `COURIER` vs. `PICKUP`

`SHP-1004` `COURIER` has 2 packages, second package `tracking_code="  "`. `SHP-1005` `PICKUP` has valid `pickup_location.id`, no `packages`.

**Answer:** `SHP-1004`: `packages MIN_1=PASS`; `tracking_code` at `$.packages[1].tracking_code` FAILS blank. `SHP-1005`: pickup location rule PASSES; courier package/tracking rule is **N/A** per verified mode. Never mark `PICKUP` as "shipment FAIL due to missing packages."

### Exercise 9 — Empty Array vs. Empty Item

Compare `"lines":[]` with `"lines":[{}]`.

**Answer:** `[]` FAILS parent `MIN_ITEMS_1`, with no items to inspect—**not 100% item PASS**. `[{}]` PASSES parent non-empty array, yet item 0 lacks `line_id,sku,quantity` so each required item field FAILS. Report document errors and item errors separately.

### Exercise 10 — Wrong Parent Type

An invoice sends `"buyer":"B-42"` instead of an object.

**Answer:** `BUYER_OBJECT_REQUIRED` FAILS structurally. When splitting rules, `BUYER_ID_REQUIRED` leaf is blocked/U because a valid object cannot be traversed; do not mark N/A because an invoice still needs a buyer ID. Fix the transform/producer to send `{"buyer":{"id":"B-42",...}}` and re-check the proper revision.

### Exercise 11 — Java Validator and Array Paths

`lines` data:

```json
[
  {"line_id":"L1","sku":"A","quantity":1},
  null,
  {"line_id":"L3","quantity":2}
]
```

**Answer:** item 0 has required fields; item 1 FAILS structural `$.lines[1]` with dependent leaves not evaluated; item 2 FAILS `$.lines[2].sku`. Java `RequiredDocumentFields` can return a `Finding` for each error. Never use `itemIndex` to identify the same line across reorders; use `line_id` when present and unique.

### Exercise 12 — SQL Nested Path Absent vs. Null

Compare:

```sql
SELECT
    '{"buyer":{}}'::jsonb
        #> '{buyer,id}' AS absent_path,
    '{"buyer":{"id":null}}'::jsonb
        #> '{buyer,id}' AS json_null_value,
    jsonb_typeof(
        '{"buyer":{"id":null}}'::jsonb
            #> '{buyer,id}'
    ) AS explicit_null_type;
```

**Answer:** `absent_path` is **SQL NULL** (path does not exist), `json_null_value` is JSONB literal `null` (not SQL NULL), `explicit_null_type` returns text `"null"`. Changing both to `#>>` produces SQL NULL for both, losing the distinction. Record `error_kind` from `#>`/`jsonb_typeof` before reading text values.

### Exercise 13 — JSON Schema `if` Missing `required`

A schema uses:

```json
{
  "if": {
    "properties": {
      "buyer": {
        "properties": {
          "kind": {"const": "BUSINESS"}
        }
      }
    }
  },
  "then": {
    "properties": {
      "buyer": {"required": ["tax_id"]}
    }
  }
}
```

**Question:** Why can the condition evaluate to true when `buyer` or `kind` is absent?

**Answer:** In JSON Schema, `properties` validates properties **only if they exist**; omitting `required` inside `if` makes the condition **vacuously true** when absent and wrongly activates `then`. Add `required:["buyer"]` at the outer object and `required:["kind"]` inside the buyer branch (alongside type checks). Even if schema emits multiple errors, the DQ system must distinguish condition UNKNOWN from truly N/A per policy.

### Exercise 14 — XML Namespace

XPath `/Invoice/Buyer/Kind` fails to match an XML with `xmlns="urn:example:invoice:v1"`, even though the element exists.

**Answer:** Use namespace-aware XPath, e.g. register a prefix for the URI and query with prefixes. **Never conclude the element is missing** when the selector lacks the namespace. Afterward check absent, empty, and `xsi:nil` per the XML contract.

### Exercise 15 — Source Denominator and JSONB

A manifest expects 1,000 raw documents; 950 arrive, of which 30 fail to parse; 920 are parseable; 900 have recognized type/version; across all 900, every executed required-rule PASSES.

**Answer:**

```text
source_arrival_coverage = 950/1000 = 95%
parse_success_among_received = 920/950 ≈ 96.84%
contract_recognition_among_parsed = 900/920 ≈ 97.83%
```

Never declare "100% of source documents meet quality" simply because rules on the 900 parsed/recognized documents reported zero FAILs. There remain 50 unarrived documents, 30 parse FAILs, and 20 unrecognized contracts. Also verify expected rules actually produced results rather than equating "0 reported errors" with PASS.

### Exercise 16 — Missing Rows in Rule Results Table

An `INVOICE/v2` has 8 mandatory rule instances: 5 PASS, 1 FAIL, 1 U, and 1 rule worker `TIMEOUT` leaving no reliable result.

**Answer:** `expected=8`, `PASS=5`, `FAIL=1`, `INSUFFICIENT_DATA=1`, `MISSING_RESULT=1`. Decision coverage over P/F is `6/8=75%` if all 8 apply. The hard gate does not pass with an unresolved FAIL, and U/MISSING need recheck/owners. Never turn a timeout into a data quality FAIL or N/A to inflate scores.

### Exercise 17 — Partial Patch and Historical Revision

Source sends `document_key=INV-1002`, `revision=2` containing only `{"patch":{"buyer":{"tax_id":"031..."}}}`. A developer runs `INVOICE_REQUIRED_FIELDS` directly on `patch` and gets dozens of FAILs.

**Answer:** Wrong, because `patch` is not a full-state document. Identify the patch protocol, base revision, and expected version/CAS, assemble full invoice rev2, and re-run rules on rev2; store revision/decision history and reconcile consumers. Never carry rev1's PASS onto rev2 just because the document key matches.

### Exercise 18 — End-to-End Real-World Implementation Exercise

An enterprise receives 5,000 documents/day. After a new schema rollout:

- One source starts sending `INVOICE/v2` missing `seller.id`.
- A batch of `CREDIT_NOTE/v1` sends `original_invoice.id=null`.
- The WMS sends `SHIPMENT_NOTICE/COURIER`, with 3% of packages lacking `tracking_code`.
- Some documents arrive initially as headers/partial payloads, with bodies or items arriving later.
- The dashboard reports 0 errors on parsed documents, while the raw manifest shows 400 documents have not arrived.

**Prompt:** Propose a pipeline, outcome classification, metrics, and prevention plan.

**Verified Suggested Answer:**

1. **Scope:** lock the source manifest by `tenant/source/type/version/date`, counting expected 5,000 and child/item groups; never use only the parsed subset as denominator.
2. **Parser:** preserve raw immutably with parse status and duplicate-key policy; missing raw documents never vanish from source coverage.
3. **Contract selection:** validate `document_type/schema_version`, registry/effective date, classifying unsupported pairs with evidence.
4. **Structural rules:** buyer/seller/original_invoice objects, `lines`/`adjustments`/`packages` arrays with `minItems`, and item object types.
5. **Conditional required:** v2 `seller.id` FAILS if final full document omits it; credit original ID explicit `null` FAILS; COURIER tracking FAILS per item with exact path.
6. **Partial lifecycle:** while finalization/manifest is incomplete, hold U/pending for unarrived fields; if source promises full-state or is finalized and fields are missing, mark FAIL.
7. **Evidence:** rule P/F/U/N/A, reasons/paths, schema+rule versions, payload hash, execution status, and source revision.
8. **Quarantine:** block hard-FAIL records per policy, retain raw, route to owners to fix source/transform, never fabricate required fields.
9. **Recovery:** after correction, re-run on the new full-state revision; emit versioned decisions/outbox, consumers deduplicate and reconcile.
10. **Metrics:** source arrival, parse coverage, recognized contract, parent and item completeness, mandatory decision coverage, verified N/A/U/MISSING, consumer revision lag.
11. **RCA:** contract compatibility tests for v2, fixtures for `CREDIT_NOTE` explicit `null`, COURIER per-item tracking, partial-final lifecycle, and source manifest alarms.
12. **Closure:** all affected scopes have policy-compliant outcomes/evidence, downstream targets are updated, and residual risks have owners/approvals; never close merely because validator exit code = 0.

**Key takeaway:** required fields in hierarchical data must be validated for the **right structure, right document type, right version, and right completeness timestamp**. Only when denominators, lineage, and insufficient-evidence states remain explicit can quality scores safely drive operational decisions.

## 20. Pre-Deployment Checklist and Key Takeaways

### 20.1. Contract and Rule Design

- [ ] Source owner and governed **`document_type` discriminator** exist; never guess types from random keys.
- [ ] **`schema_version` and rule-set version**, effective-time semantics, and compatibility/migration policies exist.
- [ ] Rules clearly separate **always required**, **conditionally required**, **optional**, and **not applicable** fields.
- [ ] Applicability TRUE/FALSE/UNKNOWN is defined separately; UNKNOWN is never flipped to N/A.
- [ ] Absent path, explicit JSON `null`, empty/blank, wrong type, zero/false, and invalid enums are distinguished.
- [ ] Parent objects/arrays validate type, `minItems`, and dependent leaf rules.
- [ ] Every array item is validated at its exact path, index, and stable business item ID when available.
- [ ] Tested against `lines=[]`, `lines=[null]`, item `{}`, wrong parent type, and right field at wrong level.
- [ ] Field aliases, version renames, lifecycle states, jurisdictions/countries, and reference readiness have policies.
- [ ] JSON Schema `if/then` includes `required` inside conditions properly, and validator enables format checking when needed.
- [ ] Raw XML/JSON duplicate keys, namespaces/attributes, and parser behavior are checked before normalization when applicable.

### 20.2. SQL/Java Implementation and Quality Assessment

- [ ] SQL JSONB checks `jsonb_typeof` before `jsonb_array_elements`/`jsonb_array_length`.
- [ ] SQL distinguishes `#>` (preserves JSON `null`) from `#>>` (text) when classifying `error_kind`.
- [ ] All type-specific queries execute only after **contract selection** is verified.
- [ ] Java decoder preserves `Map.containsKey` to distinguish missing from `null`, without falsy checks on `0`/`false`.
- [ ] Monetary/decimal fields use contract-appropriate types and precision; boolean presence never substitutes for validity.
- [ ] P/F/U/N/A is classified per **rule instance** with evidence and owner.
- [ ] Rule worker timeouts or missing expected results are logged as **`MISSING_RESULT`**, separate from DQ FAIL/U.
- [ ] An empty `expected_checks` table is never treated as 100% PASS if catalog/source manifest is unfinalized.
- [ ] Persist `tenant/source/document_key/revision/payload_hash/rule_id/rule_version/item_path/evaluated_at` for reproducibility.
- [ ] For documents with multiple item FAILs, report item-instance counts **and** distinct document failures separately.

### 20.3. Batch/Stream Operations and Remediation

- [ ] An independent **source expected manifest** separate from parsed JSONB surfaces missing/unparseable documents.
- [ ] Headers/partial patches are separated from finalized full-state documents before required-field validation.
- [ ] Quarantine records reason, path, owner, source revision, and correction/recheck workflow without deleting raw.
- [ ] Hard gates are enabled only after measuring false positives/negatives and approving exception policies.
- [ ] Source corrections increment revision/version idempotently; old decisions are never deleted.
- [ ] Re-verification runs on the new full-state revision without reusing PASS from old revisions/hashes.
- [ ] Consumers apply revisions/decisions with version guards/inbox; affected aggregates/reports are recomputed.
- [ ] Monitor source/parse/contract/conditional applicability/field/item/consumer coverage and timeliness.
- [ ] PII-bearing evidence is access-controlled and encrypted/retention-bounded per policy.
- [ ] RCA/tests/regressions/monitors have owners and deadlines; incidents close only upon evidence and approval.

### 20.4. Key Takeaways

- **A field is mandatory only under the right conditions.** `document_type`, `schema_version`, business context, and document lifecycle determine which rules apply; never apply one flat list of fields to every JSON payload.
- **Parseable does not mean complete.** `buyer.id` may be missing, `null`, blank, or wrong-type; `lines[]` may exist with zero elements, or contain an item missing SKU. Check structure, values, and every item independently.
- **`PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` are not interchangeable.** N/A requires proof the rule does not apply; U applies when conditions/references are unknown; FAIL requires violation evidence; worker timeouts or missing results are separate execution/collection issues.
- **The right denominator determines KPI meaning.** Count expected raw documents from manifests, recognized contracts, conditional rule instances, and array items at their exact grains. Never report 100% when sources, parents, or children are completely absent.
- **Document remediation requires versioning and re-verification.** Partial updates must rebuild full state first; source revisions, rule versions, and decision evidence must be preserved. Re-runs and consumer replays must be idempotent without erasing historical records.
- In **DATA_QUALITY**, combine profiling, PostgreSQL `jsonb`, Java 17, rule catalogs, quarantine, monitoring, and runbooks to govern the **completeness, validity, accuracy, consistency, uniqueness, and timeliness** of hierarchical data rather than merely confirming valid JSON syntax.
