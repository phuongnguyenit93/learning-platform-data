# Testing Structural Errors and Data Schema Versioning

An order event system receives events in JSON format. Version 1.0 stores the monetary amount in the field `amountVnd`, version 1.1 adds an attribute for the originating source, and version 2.0 moves the amount into `money.amount` and the customer ID into `customer.id`. Payloads from all three versions can be **syntactically valid JSON**, yet a consumer that only understands V1 can misread or lose data from V2. Conversely, a new schema requiring too many fields can also reject valid older V1 records.

The lesson **“Testing Structural Errors and Data Schema Versioning”** belongs to the **Quality Testing** chapter in the **DATA_QUALITY** module. Its focus is designing tests that prove **malformed or non-conforming data is caught for the right reason; valid data is accepted; contract changes are classified accurately by compatibility level; and the pipeline still handles mixed producer/consumer versions safely**.

Unlike a “JSON parses without error” check, this hands-on lesson tests end-to-end from **bytes → syntax → version routing → root/field/array types → business constraints → monetary reconciliation → canonical mapping → quality gate → post-release monitoring**. The running example consists of **14 raw events**, of which **13 parse successfully**, **12 use a supported schema version**, **6 PASS**, **6 FAIL contract**, **1 is UNSUPPORTED_VERSION**, and **1 is PARSE_ERROR**. Both PostgreSQL SQL scripts and a Java 17 program are provided to cross-check the exact same dataset.

Within **DATA_QUALITY**, quality assessment must consider **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking format alone. A strong quality test suite must simultaneously measure **defect detection sensitivity, avoidance of false rejections, rule coverage, version compatibility, and reliability during recovery/backfill**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **syntax tests, structural/schema tests, domain/semantic tests, cross-field tests, referential tests, migration tests**, and **compatibility tests**.
2. Establish version-control contracts: **writer schema, reader schema, canonical schema, version dispatch**, and the **unsupported** state.
3. Classify **additive/optional, required, rename, type change, enum extension, representation change, nesting, cardinality, and semantic changes**; avoid labeling every field addition as safe.
4. Explain **backward/forward/full compatibility** in terms of **actual readers**, not just version labels.
5. Build test matrices for **old writer → new reader** and **new writer → old reader**, including strict readers and readers that ignore unknown fields.
6. Test **missing fields, JSON null, SQL NULL, empty arrays, wrong types, numeric precision, timezones, duplicate object keys**, and input limits.
7. Design positive/negative/boundary/mutation test suites keyed by **rule ID and error path**, avoiding tests that only check “HTTP 400 or not”.
8. Test **nested arrays** and constraints `qty>0`, `unitPrice>=0`, `sum(lines)=total`, without coercing strings to numbers when no normalization policy exists.
9. Construct the running fixture of 14 raw events and accurately compute **parse coverage, supported-version share, contract-pass rate, and end-to-end publish rate**.
10. Write PostgreSQL queries to store raw `TEXT`, parse safely, traverse arrays with type safety, detect violations, and compute KPIs at the proper grain.
11. Write Java 17 (Jackson) code to test version dispatch, produce outputs with stable rule codes, and compare against SQL.
12. Verify **canonical migration across V1/V1.1/V2** so outputs preserve identical currency units, lineage metadata, and semantics.
13. Recognize **duplicate event IDs, redelivery, correction versions, out-of-order/late data** and their impact on test outcomes.
14. Design **CI/contract gates, consumer-driven contract tests, canary/shadow mode, rollback, and historical revalidation**.
15. Track quality KPIs separately from **validation coverage** and stratify by schema/producer/tenant/cohort.
16. Complete hands-on exercises with worked solutions and apply a production SQL/Java checklist.

## 2. Six Non-Interchangeable Testing Layers

| Layer | Test question | Example error | Expected outcome |
|---|---|---|---|
| **Parse/encoding** | Is the raw input syntactically valid JSON with valid encoding? | Missing `}`, invalid UTF-8 | PARSE_ERROR |
| **Version routing** | Is this schema supported by the reader? | Unregistered `schemaVersion=3.0` | UNSUPPORTED_VERSION, do not coerce to V2 |
| **Structure/type** | Do root, objects, arrays, and fields have the right shape? | `items={}`, `amountVnd="100000"` | Contract FAIL at path |
| **Domain** | Do values satisfy enum/range/format rules? | `qty=0`, `status=CANCELLED` in V1.1 | Contract FAIL |
| **Cross-field** | Are fields consistent under business formulas? | Total differs from \(\sum qty\times price\) | TOTAL_MISMATCH when preconditions hold |
| **Reference/source truth** | Does data match master/ledger/as-of truth? | SKU missing from catalog | Reference FAIL/UNKNOWN per source |

**Accuracy cannot be inferred from a schema pass.** A selling price of 120,000 VND may have the right type, be non-negative, and reconcile arithmetically, yet still disagree with the issued invoice. Assessing true accuracy requires an authoritative source at the proper point in time.

### 2.1. Data Testing Differs from Pure Software Testing

A contract test case should specify at least:

~~~text
case_id
input_bytes_or_fixture_ref
writer_schema_version
consumer_reader_version
expected_parse_outcome
expected_contract_outcome
expected_primary_rule_id
expected_json_path
expected_canonical_fields_if_pass
expected_publish_decision
validation_policy_version
~~~

If a test only asserts “received HTTP 200,” structurally invalid data can still slip into the pipeline. If a test only asserts “threw an exception,” the validator might reject valid payloads too; test suites require both **positive controls and negative controls**.

## 3. Understanding Compatibility by Writer and Reader

The **writer** is the producer emitting data under a specific schema. The **reader** is the consumer/validator reading that data. **Compatibility** is a property of the **writer–reader pair, parser configuration, and semantic contract**, not a standalone good/bad label.

| Term | Practical question | Example |
|---|---|---|
| **Backward compatible reader** | Can the new reader read old writer data? | R1.1 reads W1 payloads when `sourceChannel` is optional |
| **Forward compatible reader** | Can the old reader read new writer data? | R1 reads W1.1 if it ignores extra fields and accepts the version marker |
| **Full** | Both directions above hold | Additive optional field + tolerant reader + unchanged semantics |
| **Breaking** | A supported consumer cannot read or interpret the data correctly | `amountVnd` changes to `money.amount` |
| **Transitive** | Compatible with **all** still-supported versions, not just the immediately preceding one | R3 verifies W1, W1.1, and W2 |

A change classified as “non-breaking” under JSON Schema **is not necessarily safe at runtime**: some consumers strictly reject unknown properties, always compare `schemaVersion=="1.0"`, deserialize into DTOs that reject new fields, or misinterpret default values.

### 3.1. Common Schema Changes

| Change | When it can be compatible | When it is breaking |
|---|---|---|
| Add optional `sourceChannel` | Old reader ignores extras; new reader does not require it | Strict unknown-fields or new reader enforces it as required |
| Add a required field | New reader has a valid fallback for historical data; or migration exists | New reader rejects W1 missing the field |
| Change `amountVnd` from number to string | Approved adapter/canonicalizer exists, precision preserved | Old validator requires a JSON number |
| Change `customerId` to `customer.id` | Reader supports both in parallel/via adapter | Old reader only accesses `customerId` |
| `items` to `lines` | Explicit version dispatcher and mapping | Old reader sees a missing array |
| Change `unitPriceVnd` to an amount/currency object | Dual read + unit mapping | Old reader casts the object as a number |
| Add enum value `CANCELLED` | Old reader has an unknown-safe fallback **permitted by contract** | Exhaustive switch/closed enum does not recognize the value |
| Relax nullability | Reader does not rely on non-null and policy accepts null | Null crashes processing or loses required truth |
| Change timezone/currency unit | Proven conversion/version+as-of handling | Both sides share string/number type but differ in meaning |
| Change field meaning without changing schema | **Cannot be deemed safe** solely because type matches | Semantic drift is the hardest change to detect |

**Never conclude “the schema is JSON, so it is automatically forward-compatible.”** Every consumer pair needs actual contract tests covering default values, unknown fields, and enum interpretation.

## 4. Contract of the Example Suite: V1, V1.1, and V2

The demo suite uses `ORDER_EVENT` events from source `SALES_API` and tenant `T1`. Each raw record has a distinct **receipt_id** (`r01`–`r14`), distinct from the payload's **eventId**. When all rules PASS, all three schemas are mapped into a unified **canonical order event**.

### 4.1. V1.0: Flat Structure

~~~json
{
  "eventId": "EVT-001",
  "schemaVersion": "1.0",
  "orderId": "ORD-001",
  "customerId": "C001",
  "items": [
    {"sku": "A", "qty": 2, "unitPriceVnd": 50000}
  ],
  "amountVnd": 100000,
  "eventAt": "2026-12-09T09:00:00+07:00",
  "status": "CREATED"
}
~~~

V1 Contract:

- Root is an object; fields `eventId, schemaVersion, orderId, customerId, items, amountVnd, eventAt, status` are **required and non-null**.
- `eventId` matches `^EVT-[0-9]{3}$`; `orderId` matches `^ORD-[0-9]{3}$`; `customerId` is a nonblank string.
- `items` is an array with **at least one element**; each element is an object with nonblank `sku`, positive integer JSON number `qty`, and non-negative integer JSON number `unitPriceVnd`.
- `amountVnd` is a non-negative integer JSON number; **numeric strings are not allowed**.
- `amountVnd = SUM(items[*].qty × items[*].unitPriceVnd)`, evaluated in exact VND when preconditions hold.
- `eventAt` is an ISO datetime with timezone offset at whole-second precision in the demo.
- `status` accepts only `CREATED` or `PAID`.
- Extra fields: a **tolerant** V1 reader may ignore unknown properties; a strict reader may reject them. Which mode applies must be stated explicitly.

### 4.2. V1.1: Additive Optional Field Only

~~~json
{
  "eventId": "EVT-005",
  "schemaVersion": "1.1",
  "orderId": "ORD-005",
  "customerId": "C005",
  "items": [
    {"sku": "C", "qty": 1, "unitPriceVnd": 80000}
  ],
  "amountVnd": 80000,
  "eventAt": "2026-12-09T09:04:00+07:00",
  "status": "PAID",
  "sourceChannel": "WEB"
}
~~~

V1.1 **preserves all V1 required fields and VND currency semantics**, adding an **optional** `sourceChannel` with enum `WEB|APP` when present. V1.1 **does not** add `CANCELLED` to `status`; that value only exists in V2. A V1 reader tolerant of `1.x` version markers can read W1.1; a strict V1 reader checking `schemaVersion == "1.0"` is **incompatible** even though the new field is optional.

### 4.3. V2.0: Explicit Structural Changes

~~~json
{
  "eventId": "EVT-009",
  "schemaVersion": "2.0",
  "orderId": "ORD-009",
  "customer": {"id": "C009"},
  "lines": [
    {
      "sku": "E",
      "quantity": 3,
      "unitPrice": {"amount": 40000, "currency": "VND"}
    }
  ],
  "money": {"amount": 120000, "currency": "VND"},
  "eventAt": "2026-12-09T09:08:00+07:00",
  "status": "CREATED"
}
~~~

V2 requires a `customer` object containing `id`, a `lines` array with at least one line, where each line contains a positive integer `quantity` and a `unitPrice` object with a non-negative integer `amount` and `currency="VND"`. Root `money` also has a non-negative integer `amount` and `currency="VND"`. V2 widens `status` to `CREATED|PAID|CANCELLED`, with optional `sourceChannel` as in V1.1. The summation rule compares:

\[
\mathrm{money.amount}=
\sum_{\ell\in\mathrm{lines}}
\ell.\mathrm{quantity}\times\ell.\mathrm{unitPrice.amount}.
\]

**V2 is not directly compatible with V1/V1.1 DTOs** without an adapter: renames, nesting changes, and enum extensions can all be breaking. V1/V1.1 payloads must be **dispatched by version** and then mapped to the canonical contract, rather than casting root `money` as if it were root `amountVnd`.

### 4.4. Canonical Representation and Lineage

After validation, a canonical event can carry:

~~~text
source_receipt_id
event_id
writer_schema_version
reader_policy_version
order_id
customer_id
status
amount_vnd
currency_code=VND
item_count
computed_item_total_vnd
event_at
source_channel_optional
canonical_mapping_version
raw_payload_hash
validation_run_id
~~~

Canonicalization must preserve **exact arithmetic, unit, timestamp, source event identity, and version**. If the unit changed from VND to thousands of VND, numbers could still pass “number type checks” while **accuracy is off by 1,000x**. That is a semantic change that schema type checkers cannot detect on their own.

## 5. The Reader/Writer Matrix Must Be Part of Testing

This table describes **valid payloads conforming to the writer contract** (not the negative fixtures shown later):

| Consumer/reader | W1.0 | W1.1 | W2.0 | Condition |
|---|---|---|---|---|
| **R1 tolerant** | PASS | Conditional PASS | FAIL | Ignores extras, allows 1.x marker; V2 changes structure |
| **R1 strict** | PASS | FAIL if version/extra prohibited | FAIL | Exact version, closed schema |
| **R1.1 multi-reader** | PASS | PASS | FAIL | Dispatches 1.0/1.1, optional channel |
| **R2-only** | FAIL | FAIL | PASS | Understands V2 nested only |
| **R-multi + canonical adapter** | PASS | PASS | PASS | Dedicated parser/validator/adapter per version |

**R-multi does not imply FULL schema compatibility by default:** it is a **runtime upgrade strategy** backed by adapters. If a producer sends an undefined version 3.0 payload, R-multi must return **UNSUPPORTED_VERSION**, not assume it is equivalent to V2.

### 5.1. Two Change Types Requiring Extra Vigilance

**Syntactic change preserving meaning:** renaming `amountVnd` → `money.amount`, with VND unit unchanged. Adapters can preserve arithmetic if mappings are thoroughly tested.

**Semantic change preserving syntax:** keeping `amount` as a number while switching from VND to “thousands of VND,” changing the default timezone, or redefining `PAID` as “payment request created.” Structural checks may still PASS; **semantic contract tests / known-value golden cases** and explicit versioning are required.

## 6. Test Strategy: From Valid Samples to Deliberate Faults

A comprehensive test suite combines **positive fixtures**, **negative fixtures**, **boundary values**, **mutation/property-based tests**, and **historical replay fixtures**.

| Category | Input | Assertion |
|---|---|---|
| Positive | V1 all fields valid, sum matches | PASS, canonical amount correct |
| Positive optional | V1.1 with and without sourceChannel | Both PASS |
| Positive breaking | Valid nested V2 | PASS via V2 adapter |
| Syntax negative | Raw missing closing brace | PARSE_ERROR, child rules not executed |
| Unsupported version | `schemaVersion=3.0` | UNSUPPORTED_VERSION, do not guess schema |
| Missing/null | `customerId` absent or JSON null | Required-field FAIL, exact path |
| Wrong type | `amountVnd="100000"` | AMOUNT_TYPE_FAIL, no coercion |
| Wrong shape | `items={}` or `lines=null` | ARRAY_REQUIRED, children NOT_EVALUATED |
| Cardinality | `items=[]` | ITEMS_EMPTY, do not sum(empty) to PASS |
| Range | `quantity=0`, `unitPrice=-1` | Domain FAIL |
| Enum | `CANCELLED` on V1.1 | STATUS_ENUM_FAIL |
| Time | `eventAt` without timezone | EVENT_AT_INVALID |
| Precision | Decimal/huge numeric | Reject or handle per contract, no double |
| Cross-field | Total off by 1 VND | TOTAL_MISMATCH |
| Uniqueness | Same event ID with different payload | CONFLICT per scoped identity |
| Mixed versions | V1/V1.1/V2 events in the same batch | Route properly, do not apply latest schema to all |

### 6.1. Dependency Graph Preventing Error Cascades

~~~mermaid
flowchart TD
  A["Raw bytes + receipt ID"] --> B{"Valid JSON parse?"}
  B -- "No" --> C["PARSE_ERROR; child NOT_EVALUATED"]
  B -- "Yes" --> D{"Root object and schemaVersion recognized?"}
  D -- "No" --> E["ROOT/UNSUPPORTED_VERSION"]
  D -- "Yes" --> F["Select validator for V1/V1.1/V2"]
  F --> G["Required fields + nested shape/type"]
  G --> H{"All arithmetic preconditions valid?"}
  H -- "No" --> I["TOTAL_CHECK=NOT_EVALUATED"]
  H -- "Yes" --> J["SUM(line amount) == declared amount"]
  I --> K["Rule results + coverage + gate"]
  J --> K
  E --> K
  C --> K
  K --> L["Canonical mapping for PASS only"]
~~~

Do not emit `TOTAL_MISMATCH` from a string amount or a mistyped items array. At that point a **type/shape FAIL** has already occurred, and the total rule is **NOT_EVALUATED**. Avoiding false findings makes quality reports and investigations much more trustworthy.

## 7. Fixed Dataset: 14 Raw Events

Each row has `receipt_id`, `raw_payload`, and expected outcome. **Receipt_id is the raw ingestion key**, not the business eventId; the demo intentionally does not construct duplicate business eventId scenarios for deduplication testing. Versions represent the **writer schema version** inside each payload, dispatched by the reader per contract.

| Receipt | Version | Key variant | Expected outcome |
|---|---|---|---|
| **r01** | 1.0 | Standard V1, 2 × 50,000 = 100,000 | **PASS** |
| **r02** | 1.0 | `amountVnd="100000"` as string | **FAIL_AMOUNT_TYPE** |
| **r03** | 1.0 | `items=[]` | **FAIL_ITEMS_EMPTY** |
| **r04** | 1.0 | Standard V1, 1 × 200,000 | **PASS** |
| **r05** | 1.1 | Optional `sourceChannel="WEB"` | **PASS** |
| **r06** | 1.1 | Omit optional sourceChannel | **PASS** |
| **r07** | 1.1 | `status="CANCELLED"` only valid in V2 | **FAIL_STATUS_ENUM** |
| **r08** | 1.1 | `eventAt` missing timezone offset | **FAIL_EVENT_AT** |
| **r09** | 2.0 | V2 nested money, 3 × 40,000 | **PASS** |
| **r10** | 2.0 | `money.amount="120000"` string | **FAIL_MONEY_AMOUNT_TYPE** |
| **r11** | 2.0 | Valid V2, 1 × 90,000 | **PASS** |
| **r12** | 2.0 | `lines[0].quantity=0` | **FAIL_LINE_QUANTITY** |
| **r13** | **3.0** | Unsupported version, V2-like payload | **UNSUPPORTED_VERSION** |
| **r14** | Unreadable | Truncated raw JSON | **PARSE_ERROR** |

Each invalid fixture introduces **one dominant fault** so outcomes are easy to verify without noise from multiple failing rules at once. This **does not imply** real-world documents have at most one error each.

### 7.1. Dataset Summary Breakdown

| Group | Count |
|---|---:|
| Raw arrivals | **14** |
| Successful JSON parse | **13** |
| Parse error | **1** |
| Parsed but unsupported version | **1** |
| Documents with supported writer version | **12** |
| Supported documents PASS | **6** |
| Supported documents with contract FAIL | **6** |
| Ready-to-publish per demo hard gate | **6** |

\[
\mathrm{parseSuccessRate}=\frac{13}{14}\times100
=\boxed{92{,}86\%}.
\]

\[
\mathrm{supportedAmongParsed}=\frac{12}{13}\times100
\approx\boxed{92{,}31\%}.
\]

\[
\mathrm{contractPassGivenSupported}=\frac6{12}
=\boxed{50\%}.
\]

\[
\mathrm{endToEndPublishReady}=\frac6{14}\times100
\approx\boxed{42{,}86\%}.
\]

**Different denominators serve different purposes.** Reporting only 50% or 92.31% without raw/publish coverage can hide blocked `UNSUPPORTED_VERSION` and `PARSE_ERROR` arrivals. In production, **ready-to-publish also depends on reference checks, deduplication, approval, and source close**; 6/14 reflects only the gates defined in this lesson.


## 8. PostgreSQL: Storing Raw Data and Creating Six Positive Fixtures

The examples use PostgreSQL with **TEMP TABLEs** inside **a single session**, leaving production untouched. Raw payloads must be stored as `TEXT` before parsing so one malformed event is never lost or causes the entire ingest batch to fail.

~~~sql
CREATE TEMP TABLE dq_contract_raw (
    receipt_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL DEFAULT 'SALES_API',
    tenant_id TEXT NOT NULL DEFAULT 'T1',
    raw_payload TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL
      DEFAULT TIMESTAMPTZ '2026-12-10 08:00:00+07'
);
~~~

### 8.1. Six Intentionally Passing Events

The JSON literals use PostgreSQL dollar-quoted strings; whitespace between the delimiter and the opening brace **does not alter JSON semantics**.

~~~sql
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
VALUES
(
 'r01',
 $j$ {
   "eventId":"EVT-001","schemaVersion":"1.0",
   "orderId":"ORD-001","customerId":"C001",
   "items":[
     {"sku":"A","qty":2,"unitPriceVnd":50000}
   ],
   "amountVnd":100000,
   "eventAt":"2026-12-09T09:00:00+07:00",
   "status":"CREATED"
 }$j$
),
(
 'r04',
 $j$ {
   "eventId":"EVT-004","schemaVersion":"1.0",
   "orderId":"ORD-004","customerId":"C004",
   "items":[
     {"sku":"B","qty":1,"unitPriceVnd":200000}
   ],
   "amountVnd":200000,
   "eventAt":"2026-12-09T09:03:00+07:00",
   "status":"PAID"
 }$j$
),
(
 'r05',
 $j$ {
   "eventId":"EVT-005","schemaVersion":"1.1",
   "orderId":"ORD-005","customerId":"C005",
   "items":[
     {"sku":"C","qty":1,"unitPriceVnd":80000}
   ],
   "amountVnd":80000,
   "eventAt":"2026-12-09T09:04:00+07:00",
   "status":"PAID","sourceChannel":"WEB"
 }$j$
),
(
 'r06',
 $j$ {
   "eventId":"EVT-006","schemaVersion":"1.1",
   "orderId":"ORD-006","customerId":"C006",
   "items":[
     {"sku":"D","qty":2,"unitPriceVnd":60000}
   ],
   "amountVnd":120000,
   "eventAt":"2026-12-09T09:05:00+07:00",
   "status":"CREATED"
 }$j$
),
(
 'r09',
 $j$ {
   "eventId":"EVT-009","schemaVersion":"2.0",
   "orderId":"ORD-009","customer":{"id":"C009"},
   "lines":[
      {"sku":"E","quantity":3,
       "unitPrice":{"amount":40000,"currency":"VND"}}
   ],
   "money":{"amount":120000,"currency":"VND"},
   "eventAt":"2026-12-09T09:08:00+07:00",
   "status":"CREATED"
 }$j$
),
(
 'r11',
 $j$ {
   "eventId":"EVT-011","schemaVersion":"2.0",
   "orderId":"ORD-011","customer":{"id":"C011"},
   "lines":[
      {"sku":"F","quantity":1,
       "unitPrice":{"amount":90000,"currency":"VND"}}
   ],
   "money":{"amount":90000,"currency":"VND"},
   "eventAt":"2026-12-09T09:10:00+07:00",
   "status":"PAID","sourceChannel":"APP"
 }$j$
);
~~~

V1, V1.1, and V2 each have **two positive seeds**. Keep fixture bytes, schema version, and expected outcome intact in automated testing; using JSONB in the next step to generate invalid variants is purely a **test mutation** technique and must never be used to silently alter real source payloads.


### 8.2. Six Negative Fixtures with Single-Field Mutations

Taking a positive seed and mutating a single node verifies fault detection without ambiguity over **which of several defects caused the validator to reject**.

~~~sql
-- V1: amountVnd from number to string.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r02',
       jsonb_set(
         raw_payload::jsonb,
         '{amountVnd}',
         to_jsonb('100000'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r01';

-- V1: empty items array, must FAIL minItems.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r03',
       jsonb_set(
         raw_payload::jsonb,
         '{items}',
         '[]'::jsonb
       )::text
FROM dq_contract_raw WHERE receipt_id='r01';

-- V1.1: CANCELLED is not yet in version 1.x enum.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r07',
       jsonb_set(
         raw_payload::jsonb,
         '{status}',
         to_jsonb('CANCELLED'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r05';

-- V1.1: eventAt missing timezone offset.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r08',
       jsonb_set(
         raw_payload::jsonb,
         '{eventAt}',
         to_jsonb('2026-12-09T09:07:00'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r06';

-- V2: money.amount has JSON type string.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r10',
       jsonb_set(
         raw_payload::jsonb,
         '{money,amount}',
         to_jsonb('120000'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r09';

-- V2: line quantity=0, fails positive integer check.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r12',
       jsonb_set(
         raw_payload::jsonb,
         '{lines,0,quantity}',
         '0'::jsonb
       )::text
FROM dq_contract_raw WHERE receipt_id='r11';
~~~

These mutations **preserve the eventId** of their positive seeds within the test set. That is intentional so each raw record's structure is tested **independently**; **they must not be treated as 12 distinct business events**. When adding uniqueness tests or loading into a production-like canonical store, choose an explicit scope/idempotency policy and handle collisions clearly. At this stage, all KPIs use **raw receipt_id**, without deduplicating by eventId.

### 8.3. One Unsupported Version and One Malformed Raw Event

~~~sql
-- r13: switch version marker to 3.0.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r13',
       jsonb_set(
         raw_payload::jsonb,
         '{schemaVersion}',
         to_jsonb('3.0'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r09';

-- r14: preserve unclosed JSON string to test parser.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
VALUES (
    'r14',
    '{"eventId":"EVT-014","schemaVersion":"1.0",'
);

SELECT receipt_id,octet_length(raw_payload) AS raw_bytes
FROM dq_contract_raw
ORDER BY receipt_id;
~~~

There are now **14 raw receipts**: r01–r13 are parseable JSON, and r14 is syntactically invalid. Records generated with `jsonb_set` cannot be used to test raw duplicate-object-key detection because JSONB already normalizes objects; a dedicated raw-text fixture is needed for that fault class.

## 9. PostgreSQL: Safe Parsing and Routing by schemaVersion

The `try_jsonb` function catches only **SQLSTATE invalid_text_representation** for this demo. Production must record **error class, byte offset, input size, source offset, parser/version**, and distinguish malformed JSON from numeric/encoding/limit errors. Do not use `WHEN OTHERS THEN NULL` to disguise infrastructure errors as bad data.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.try_jsonb_contract(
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

CREATE TEMP VIEW dq_contract_parsed AS
SELECT
    r.receipt_id,r.source_system,r.tenant_id,
    r.received_at,r.raw_payload,
    pg_temp.try_jsonb_contract(r.raw_payload) AS doc
FROM dq_contract_raw AS r;

SELECT
    COUNT(*) AS raw_count,
    COUNT(doc) AS parse_success_count,
    COUNT(*) FILTER (WHERE doc IS NULL)
        AS parse_fail_count
FROM dq_contract_parsed;
~~~

Expected: **14 raw, 13 parse success, 1 parse fail**.

**JSON root `null` parses successfully:** `'null'::jsonb` is a JSONB value distinct from SQL NULL. Root `null` must receive **ROOT_OBJECT_REQUIRED**, rather than being treated as PARSE_ERROR just because it lacks properties.

### 9.1. Select the Reader Before Accessing Nested Nodes

~~~sql
CREATE TEMP VIEW dq_contract_routed AS
SELECT
    p.*,
    CASE
      WHEN jsonb_typeof(doc)='object'
       AND jsonb_typeof(doc->'schemaVersion')='string'
        THEN doc->>'schemaVersion'
      ELSE NULL
    END AS writer_version,
    CASE
      WHEN doc IS NULL THEN 'PARSE_ERROR'
      WHEN jsonb_typeof(doc) IS DISTINCT FROM 'object'
        THEN 'ROOT_OBJECT_REQUIRED'
      WHEN jsonb_typeof(doc->'schemaVersion')
           IS DISTINCT FROM 'string'
        THEN 'SCHEMA_VERSION_REQUIRED'
      WHEN doc->>'schemaVersion'
           NOT IN ('1.0','1.1','2.0')
        THEN 'UNSUPPORTED_VERSION'
      ELSE 'SUPPORTED'
    END AS route_outcome
FROM dq_contract_parsed AS p;

SELECT receipt_id,writer_version,route_outcome
FROM dq_contract_routed
ORDER BY receipt_id;
~~~

Expected: r01–r12 are `SUPPORTED`, r13 is `UNSUPPORTED_VERSION`, and r14 is `PARSE_ERROR`. An event with an unknown schema version **must not be coerced into the V2 validator** merely because V2 is the latest version.

### 9.2. Handling Unknown Versions

`UNSUPPORTED_VERSION` should lead to **quarantine/delay/retry after registry update** with clear ownership; do not classify V3 data as a business error or default it to PASS. If the schema registry/version endpoint is unreachable, that is **validation UNKNOWN due to dependency outage**; distinguish it from a version that is genuinely **unsupported** according to the running reader's manifest.


## 10. PostgreSQL: Helpers for JSON Numbers and Timezones

This lesson uses **integer VND**. Check `jsonb_typeof` before casting to numeric so a string `"100000"` is not silently coerced to 100000. PostgreSQL `NUMERIC` preserves exact decimal precision within supported limits; do not use `double precision` for monetary math.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.positive_json_int(v JSONB)
RETURNS BOOLEAN
LANGUAGE plpgsql IMMUTABLE
AS $fn$
DECLARE n NUMERIC;
BEGIN
    IF COALESCE(jsonb_typeof(v),'missing')<>'number' THEN
        RETURN FALSE;
    END IF;
    n := v::TEXT::NUMERIC;
    RETURN n>0 AND n=trunc(n);
END
$fn$;

CREATE OR REPLACE FUNCTION pg_temp.nonnegative_json_int(v JSONB)
RETURNS BOOLEAN
LANGUAGE plpgsql IMMUTABLE
AS $fn$
DECLARE n NUMERIC;
BEGIN
    IF COALESCE(jsonb_typeof(v),'missing')<>'number' THEN
        RETURN FALSE;
    END IF;
    n := v::TEXT::NUMERIC;
    RETURN n>=0 AND n=trunc(n);
END
$fn$;
~~~

The JSON number literal `2.0` has an **integral mathematical value** and is accepted by this helper; if a producer requires a **lexical integer without a decimal point**, that is a separate policy that must be enforced at the raw/parser level. A `jsonb` number exceeding PostgreSQL `numeric` limits can fail during parsing; production systems should classify numeric-limit faults separately rather than lumping them into business errors.

The demo contract's timestamp function requires an ISO date-time with an **explicit timezone offset** at second precision:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.valid_offset_at(v JSONB)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $fn$
DECLARE s TEXT;
BEGIN
    IF COALESCE(jsonb_typeof(v),'missing')<>'string' THEN
        RETURN FALSE;
    END IF;
    s := v #>> '{}';
    IF s !~
       '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})$'
    THEN
        RETURN FALSE;
    END IF;
    PERFORM s::TIMESTAMPTZ;
    RETURN TRUE;
EXCEPTION
    WHEN invalid_datetime_format
      OR datetime_field_overflow THEN
        RETURN FALSE;
END
$fn$;
~~~

This is a **format/validity rule**, not verification that `eventAt` matches business truth or arrived on time. Real schemas may permit fractional seconds, leap-second handling, or other formats; version the contract and test boundaries accordingly. Never attach the server's local timezone automatically to a string missing an offset.

## 11. PostgreSQL: Version-Specific Node Extraction

This stage runs only on raw rows with **route outcome=SUPPORTED**. Semantically equivalent nodes are extracted from each version's path **without normalizing bad values**: if V2 has `money.amount` as a string, the node remains a JSON string so the checker detects it.

~~~sql
CREATE TEMP VIEW dq_contract_nodes AS
SELECT
    r.receipt_id,
    r.writer_version,
    r.doc,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN r.doc->'customerId'
      ELSE r.doc#>'{customer,id}'
    END AS customer_node,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN r.doc->'items'
      ELSE r.doc->'lines'
    END AS line_array_node,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN r.doc->'amountVnd'
      ELSE r.doc#>'{money,amount}'
    END AS declared_amount_node,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN TRUE
      ELSE COALESCE(
        jsonb_typeof(r.doc->'money')='object'
        AND jsonb_typeof(r.doc#>'{money,currency}')='string'
        AND r.doc#>>'{money,currency}'='VND',
        FALSE
      )
    END AS money_currency_ok
FROM dq_contract_routed AS r
WHERE r.route_outcome='SUPPORTED';
~~~

### 11.1. Validating Common Header Fields

~~~sql
CREATE TEMP VIEW dq_contract_headers AS
SELECT
    n.*,
    COALESCE(
      jsonb_typeof(doc->'eventId')='string'
      AND (doc->>'eventId') ~ '^EVT-[0-9]{3}$',
      FALSE
    ) AS event_id_ok,
    COALESCE(
      jsonb_typeof(doc->'orderId')='string'
      AND (doc->>'orderId') ~ '^ORD-[0-9]{3}$',
      FALSE
    ) AS order_id_ok,
    COALESCE(
      jsonb_typeof(customer_node)='string'
      AND btrim(customer_node#>>'{}')<>''
      AND (
        writer_version IN ('1.0','1.1')
        OR jsonb_typeof(doc->'customer')='object'
      ),
      FALSE
    ) AS customer_ok,
    COALESCE(
      jsonb_typeof(doc->'status')='string'
      AND (
        (writer_version IN ('1.0','1.1')
         AND (doc->>'status') IN ('CREATED','PAID'))
        OR
        (writer_version='2.0'
         AND (doc->>'status')
             IN ('CREATED','PAID','CANCELLED'))
      ),
      FALSE
    ) AS status_ok,
    pg_temp.valid_offset_at(doc->'eventAt')
      AS event_at_ok,
    COALESCE(
      jsonb_typeof(line_array_node)='array',
      FALSE
    ) AS line_array_ok,
    pg_temp.nonnegative_json_int(declared_amount_node)
      AS declared_amount_ok,
    CASE
      WHEN writer_version='1.0'
        THEN TRUE
      ELSE COALESCE(
        NOT (doc ? 'sourceChannel')
        OR (
          jsonb_typeof(doc->'sourceChannel')='string'
          AND (doc->>'sourceChannel') IN ('WEB','APP')
        ),
        FALSE
      )
    END AS channel_ok
FROM dq_contract_nodes AS n;
~~~

`sourceChannel` may be omitted in V1.1/V2, but **when present** it must have string type and belong to the enum. For V1.0, this checker **does not reject extras** (matching the tolerant reader policy described earlier), though **one must not infer that every V1 reader is tolerant**. If legacy consumers are strict, add contract tests for unknown fields.

### 11.2. Traversing Lines/Items Safely Without Dropping Invalid Elements

~~~sql
CREATE TEMP VIEW dq_contract_lines AS
SELECT
    h.receipt_id,
    h.writer_version,
    l.ordinality::INTEGER-1 AS line_index,
    l.line_node,
    CASE
      WHEN h.writer_version IN ('1.0','1.1')
        THEN l.line_node->'qty'
      ELSE l.line_node->'quantity'
    END AS qty_node,
    CASE
      WHEN h.writer_version IN ('1.0','1.1')
        THEN l.line_node->'unitPriceVnd'
      ELSE l.line_node#>'{unitPrice,amount}'
    END AS price_node,
    CASE
      WHEN h.writer_version IN ('1.0','1.1') THEN TRUE
      ELSE COALESCE(
        jsonb_typeof(l.line_node->'unitPrice')='object'
        AND jsonb_typeof(
          l.line_node#>'{unitPrice,currency}'
        )='string'
        AND l.line_node#>>'{unitPrice,currency}'='VND',
        FALSE
      )
    END AS line_currency_ok
FROM dq_contract_headers AS h
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN h.line_array_ok THEN h.line_array_node
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS l(line_node,ordinality);
~~~

When `items` or `lines` is not an array, this view emits zero elements; **ARRAY_REQUIRED** must be reported on the parent. When an element is `null` or a scalar, **an observed row is still produced**, allowing **LINE_OBJECT_REQUIRED** to be reported rather than silently dropping it from the denominator.

### 11.3. Per-Line Rules and Conditional Total Computation

~~~sql
CREATE TEMP VIEW dq_contract_line_checks AS
SELECT
    l.*,
    CASE
      WHEN jsonb_typeof(line_node) IS DISTINCT FROM 'object'
        THEN 'FAIL_LINE_OBJECT'
      WHEN NOT COALESCE(
        jsonb_typeof(line_node->'sku')='string'
        AND btrim(line_node->>'sku')<>'',
        FALSE
      ) THEN 'FAIL_LINE_SKU'
      WHEN NOT pg_temp.positive_json_int(qty_node)
        THEN 'FAIL_LINE_QUANTITY'
      WHEN writer_version='2.0'
       AND jsonb_typeof(line_node->'unitPrice')
           IS DISTINCT FROM 'object'
        THEN 'FAIL_LINE_PRICE_OBJECT'
      WHEN NOT pg_temp.nonnegative_json_int(price_node)
        THEN 'FAIL_LINE_PRICE'
      WHEN NOT line_currency_ok
        THEN 'FAIL_LINE_CURRENCY'
      ELSE 'PASS'
    END AS line_rule,
    CASE
      WHEN pg_temp.positive_json_int(qty_node)
       AND pg_temp.nonnegative_json_int(price_node)
      THEN
        qty_node::TEXT::NUMERIC
        * price_node::TEXT::NUMERIC
      ELSE NULL
    END AS line_total_vnd
FROM dq_contract_lines AS l;
~~~

The `CASE` computes line totals only when nodes have valid types and ranges; it does not turn `quantity=0` into a valid line. If a price specifies a currency other than VND, the line must fail **FAIL_LINE_CURRENCY**, even though arithmetic multiplication would still succeed. Business logic involving taxes or discounts requires a new formula and formula version.

### 11.4. Per-Receipt Rollup Preserving Document Grain

~~~sql
CREATE TEMP VIEW dq_contract_line_rollup AS
SELECT
    receipt_id,
    COUNT(*) AS line_count,
    COUNT(*) FILTER (
      WHERE line_rule='PASS'
    ) AS valid_line_count,
    SUM(line_total_vnd) AS computed_total_vnd,
    (
      ARRAY_AGG(line_rule ORDER BY line_index)
      FILTER (WHERE line_rule<>'PASS')
    )[1] AS first_line_failure
FROM dq_contract_line_checks
GROUP BY receipt_id;
~~~

Each receipt has **at most one row** in the rollup. If the array is empty, the receipt has no rollup row; when performing a LEFT JOIN, distinguish a **truly empty array** from a **wrong parent type** using `line_array_ok` first. Never apply `COALESCE(SUM(...),0)` to silently convert an unevaluable sum into 0.


## 12. PostgreSQL: One Final Result per Raw Receipt

The output must contain **all 14 rows**, including r13 and r14 whose children cannot be evaluated. The illustrative priority order for reason codes is: route → common fields → array shape/cardinality → money fields → item checks → cross-field sum. When multiple independent faults occur, production should store **all findings**, treating `primary_outcome` strictly as the main display reason.

~~~sql
CREATE TEMP VIEW dq_contract_results AS
SELECT
    r.receipt_id,
    r.writer_version,
    r.route_outcome,
    CASE
      WHEN r.route_outcome<>'SUPPORTED'
        THEN r.route_outcome
      WHEN NOT h.event_id_ok
        THEN 'FAIL_EVENT_ID'
      WHEN NOT h.order_id_ok
        THEN 'FAIL_ORDER_ID'
      WHEN NOT h.customer_ok
        THEN 'FAIL_CUSTOMER'
      WHEN NOT h.status_ok
        THEN 'FAIL_STATUS_ENUM'
      WHEN NOT h.event_at_ok
        THEN 'FAIL_EVENT_AT'
      WHEN NOT h.channel_ok
        THEN 'FAIL_SOURCE_CHANNEL'
      WHEN NOT h.line_array_ok
        THEN 'FAIL_ITEMS_ARRAY'
      WHEN COALESCE(s.line_count,0)=0
        THEN 'FAIL_ITEMS_EMPTY'
      WHEN NOT h.money_currency_ok
        THEN 'FAIL_MONEY_CURRENCY'
      WHEN NOT h.declared_amount_ok
        THEN CASE
          WHEN r.writer_version='2.0'
            THEN 'FAIL_MONEY_AMOUNT_TYPE'
          ELSE 'FAIL_AMOUNT_TYPE'
        END
      WHEN COALESCE(s.valid_line_count,0)
           <> COALESCE(s.line_count,0)
        THEN s.first_line_failure
      WHEN s.computed_total_vnd <>
           h.declared_amount_node::TEXT::NUMERIC
        THEN 'FAIL_TOTAL_MISMATCH'
      ELSE 'PASS'
    END AS primary_outcome,
    CASE
      WHEN r.route_outcome='SUPPORTED'
       AND h.line_array_ok
       AND COALESCE(s.line_count,0)>0
       AND COALESCE(s.valid_line_count,0)
           = COALESCE(s.line_count,0)
       AND h.declared_amount_ok
       AND h.money_currency_ok
      THEN TRUE
      ELSE FALSE
    END AS total_rule_evaluable,
    CASE
      WHEN h.line_array_ok
        THEN COALESCE(s.line_count,0)
      ELSE NULL
    END AS observed_lines
FROM dq_contract_routed AS r
LEFT JOIN dq_contract_headers AS h
  ON h.receipt_id=r.receipt_id
LEFT JOIN dq_contract_line_rollup AS s
  ON s.receipt_id=r.receipt_id;
~~~

**Limitation of `primary_outcome`:** a single record may violate multiple fields; a CASE-based verdict surfaces only **the highest-priority error**. Other rules must not be assumed to have PASSED. Production systems should record `rule_evaluations` and `findings` tables across all executed rules, including rules marked **NOT_EVALUATED** due to missing preconditions.

### 12.1. Reproducible Results

~~~sql
SELECT
    receipt_id,writer_version,
    route_outcome,primary_outcome,
    total_rule_evaluable,observed_lines
FROM dq_contract_results
ORDER BY receipt_id;
~~~

| receipt_id | writer version | primary_outcome |
|---|---|---|
| r01 | 1.0 | PASS |
| r02 | 1.0 | FAIL_AMOUNT_TYPE |
| r03 | 1.0 | FAIL_ITEMS_EMPTY |
| r04 | 1.0 | PASS |
| r05 | 1.1 | PASS |
| r06 | 1.1 | PASS |
| r07 | 1.1 | FAIL_STATUS_ENUM |
| r08 | 1.1 | FAIL_EVENT_AT |
| r09 | 2.0 | PASS |
| r10 | 2.0 | FAIL_MONEY_AMOUNT_TYPE |
| r11 | 2.0 | PASS |
| r12 | 2.0 | FAIL_LINE_QUANTITY |
| r13 | 3.0 | UNSUPPORTED_VERSION |
| r14 | NULL | PARSE_ERROR |

Records `r02` and `r10` have **amounts as strings**, so total reconciliation **lacks valid preconditions** and does not emit an extra `FAIL_TOTAL_MISMATCH`. Likewise `r03` has an empty array and `r12` has `quantity=0`. Whenever a rule cannot run, record its status separately as **NOT_EVALUATED**, never PASS.

## 13. PostgreSQL: Assertions to Prevent Regression

Store expected outcomes in an independent test table. If a validator change causes any case to flip between PASS and FAIL or changes its rule code, the query returns the **mismatched cases**.

~~~sql
CREATE TEMP TABLE dq_contract_expected (
    receipt_id TEXT PRIMARY KEY,
    expected_outcome TEXT NOT NULL
);

INSERT INTO dq_contract_expected
    (receipt_id,expected_outcome)
VALUES
('r01','PASS'),
('r02','FAIL_AMOUNT_TYPE'),
('r03','FAIL_ITEMS_EMPTY'),
('r04','PASS'),
('r05','PASS'),
('r06','PASS'),
('r07','FAIL_STATUS_ENUM'),
('r08','FAIL_EVENT_AT'),
('r09','PASS'),
('r10','FAIL_MONEY_AMOUNT_TYPE'),
('r11','PASS'),
('r12','FAIL_LINE_QUANTITY'),
('r13','UNSUPPORTED_VERSION'),
('r14','PARSE_ERROR');

SELECT
    e.receipt_id,
    e.expected_outcome,
    r.primary_outcome AS actual_outcome
FROM dq_contract_expected AS e
FULL JOIN dq_contract_results AS r
  ON r.receipt_id=e.receipt_id
WHERE e.expected_outcome
      IS DISTINCT FROM r.primary_outcome
ORDER BY e.receipt_id;
~~~

**Expected: 0 rows.** Using `FULL JOIN` also catches receipts that were **dropped or added outside the golden set**. In real CI, convert “any mismatched row” into a **test failure**, rather than merely printing a table while keeping the pipeline green.

An example fail gate can be implemented as follows:

~~~sql
DO $test$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM dq_contract_expected AS e
        FULL JOIN dq_contract_results AS r
          ON r.receipt_id=e.receipt_id
        WHERE e.expected_outcome
              IS DISTINCT FROM r.primary_outcome
    ) THEN
        RAISE EXCEPTION
          'Contract regression: actual != golden outcomes';
    END IF;
END
$test$;
~~~

This is a **runnable test template once fixtures are prepared**, not a claim that CI was executed while authoring this lesson.

### 13.1. Invariants Independent of Specific Error Codes

The test suite should also include invariant assertions:

~~~sql
SELECT
    COUNT(*) AS raw_count,
    COUNT(*) FILTER (
      WHERE route_outcome<>'PARSE_ERROR'
    ) AS parse_success_count,
    COUNT(*) FILTER (
      WHERE route_outcome='SUPPORTED'
    ) AS supported_count,
    COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) AS passed_count,
    COUNT(*) FILTER (
      WHERE primary_outcome LIKE 'FAIL_%'
    ) AS contract_failed_count,
    COUNT(*) FILTER (
      WHERE primary_outcome='UNSUPPORTED_VERSION'
    ) AS unsupported_count,
    COUNT(*) FILTER (
      WHERE primary_outcome='PARSE_ERROR'
    ) AS parse_failed_count
FROM dq_contract_results;
~~~

Expected: **14, 13, 12, 6, 6, 1, 1**.

In particular, tests should catch **unclassified outcomes** or missing rows. For example:

~~~sql
SELECT receipt_id,primary_outcome
FROM dq_contract_results
WHERE primary_outcome IS NULL
   OR primary_outcome NOT IN (
     'PASS',
     'FAIL_EVENT_ID',
     'FAIL_ORDER_ID',
     'FAIL_CUSTOMER',
     'FAIL_STATUS_ENUM',
     'FAIL_EVENT_AT',
     'FAIL_SOURCE_CHANNEL',
     'FAIL_ITEMS_ARRAY',
     'FAIL_ITEMS_EMPTY',
     'FAIL_MONEY_CURRENCY',
     'FAIL_AMOUNT_TYPE',
     'FAIL_MONEY_AMOUNT_TYPE',
     'FAIL_LINE_OBJECT',
     'FAIL_LINE_SKU',
     'FAIL_LINE_QUANTITY',
     'FAIL_LINE_PRICE_OBJECT',
     'FAIL_LINE_PRICE',
     'FAIL_LINE_CURRENCY',
     'FAIL_TOTAL_MISMATCH',
     'PARSE_ERROR',
     'ROOT_OBJECT_REQUIRED',
     'SCHEMA_VERSION_REQUIRED',
     'UNSUPPORTED_VERSION'
   );
~~~

Expected **0 rows**. Whenever adding a new rule ID, update the versioned **catalog and test manifest** rather than letting dashboards silently ignore the new status category.

## 14. PostgreSQL: Metrics with Proper Denominators and Versions

~~~sql
SELECT
    COUNT(*) AS raw_count,
    COUNT(*) FILTER (
      WHERE route_outcome<>'PARSE_ERROR'
    ) AS parseable_count,
    COUNT(*) FILTER (
      WHERE route_outcome='SUPPORTED'
    ) AS supported_count,
    COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
      WHERE primary_outcome LIKE 'FAIL_%'
    ) AS contract_fail_count,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE route_outcome<>'PARSE_ERROR'
      ) / NULLIF(COUNT(*),0),2
    ) AS parse_success_pct,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE primary_outcome='PASS'
      ) / NULLIF(COUNT(*),0),2
    ) AS end_to_end_ready_pct
FROM dq_contract_results;
~~~

Result: **14 raw, 13 parseable, 12 supported, 6 PASS, 6 contract FAIL**, parse rate **92.86%**, and ready-to-publish rate **42.86%** within the demo scope.

~~~sql
SELECT
    writer_version,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) AS passed_rows,
    COUNT(*) FILTER (
      WHERE primary_outcome LIKE 'FAIL_%'
    ) AS failed_rows
FROM dq_contract_results
GROUP BY writer_version
ORDER BY writer_version NULLS LAST;
~~~

| writer_version | raw_rows | passed_rows | failed_rows |
|---|---:|---:|---:|
| 1.0 | 4 | 2 | 2 |
| 1.1 | 4 | 2 | 2 |
| 2.0 | 4 | 2 | 2 |
| 3.0 | 1 | 0 | 0 (unsupported separately) |
| NULL | 1 | 0 | 0 (parse error separately) |

**Version-specific pass rate** must be computed over records **supported by the reader and having complete rule coverage**; do not conceal unsupported versions or parse errors when reporting end-to-end source performance.

### 14.1. Rule Coverage Metrics

A dashboard needs not just **failing rule counts**, but also counts of rules that were:

- Evaluated (`EVALUATED`).
- Marked `PASS`.
- Marked `FAIL`.
- Marked `NOT_EVALUATED` because parent shape/type failed.
- Marked `UNKNOWN` due to reference unavailability, timeout, or registry outage.
- Marked `NOT_APPLICABLE` by version or entity type.

For instance, the total-rule evaluator in this example only has preconditions satisfied on receipts with a supported schema, non-empty array, valid lines, and properly typed amount/currency. **Do not report 6/14 overall PASS as 6/14 total-rule PASS**. Those two validation layers have different applicability domains and denominators.


## 15. PostgreSQL: Comparing Canonical Outputs Across V1/V1.1/V2

A schema migration is not finished simply because the parser accepts multiple shapes. You must prove that **the same business event retains equivalent meaning after mapping to the canonical representation**.

After filtering for PASS records, create the canonical view:

~~~sql
CREATE TEMP VIEW dq_contract_canonical AS
SELECT
    r.receipt_id,
    r.writer_version,
    r.doc->>'eventId' AS event_id,
    r.doc->>'orderId' AS order_id,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN r.doc->>'customerId'
      ELSE r.doc#>>'{customer,id}'
    END AS customer_id,
    h.declared_amount_node::TEXT::NUMERIC
        AS amount_vnd,
    'VND'::TEXT AS currency_code,
    s.line_count AS item_count,
    s.computed_total_vnd,
    (r.doc->>'eventAt')::TIMESTAMPTZ
        AS event_at,
    r.doc->>'status' AS business_status,
    r.doc->>'sourceChannel' AS source_channel
FROM dq_contract_routed AS r
JOIN dq_contract_results AS v
  ON v.receipt_id=r.receipt_id
 AND v.primary_outcome='PASS'
JOIN dq_contract_headers AS h
  ON h.receipt_id=r.receipt_id
JOIN dq_contract_line_rollup AS s
  ON s.receipt_id=r.receipt_id;
~~~

~~~sql
SELECT receipt_id,writer_version,
       customer_id,amount_vnd,
       item_count,computed_total_vnd
FROM dq_contract_canonical
ORDER BY receipt_id;
~~~

| Receipt | Version | Customer | amount_vnd | item_count | computed_total_vnd |
|---|---|---|---:|---:|---:|
| r01 | 1.0 | C001 | 100000 | 1 | 100000 |
| r04 | 1.0 | C004 | 200000 | 1 | 200000 |
| r05 | 1.1 | C005 | 80000 | 1 | 80000 |
| r06 | 1.1 | C006 | 120000 | 1 | 120000 |
| r09 | 2.0 | C009 | 120000 | 1 | 120000 |
| r11 | 2.0 | C011 | 90000 | 1 | 90000 |

All six PASS records satisfy `amount_vnd=computed_total_vnd` in **currency VND**. The sum across the six events is **710,000 VND**, but this number is solely a fixture verification check; it must not be interpreted as real revenue since both the demo source data and business statuses are synthetic.

~~~sql
SELECT
    COUNT(*) AS canonical_events,
    SUM(amount_vnd) AS declared_sum_vnd,
    SUM(computed_total_vnd) AS calculated_sum_vnd,
    COUNT(*) FILTER (
       WHERE amount_vnd<>computed_total_vnd
    ) AS canonical_mismatches
FROM dq_contract_canonical;
~~~

Result: **6 events, 710000, 710000, 0 mismatches**.

### 15.1. Verifying Post-Migration Equivalence with Golden Business Values

Also test a **semantically equivalent** event represented once in V1 and once in V2:

~~~text
V1: customerId=C100,
    item qty=2 x unitPriceVnd=75000,
    amountVnd=150000

V2: customer.id=C100,
    line quantity=2 x unitPrice.amount=75000,
    money.amount=150000, currency=VND
~~~

After canonicalization, both records must preserve `customer_id=C100`, `amount_vnd=150000`, `item_count=1`, `currency=VND`, timestamp, and business status. **Do not reuse the same business event ID for both records on a live pipeline without an idempotency/version policy**; this pair serves solely as a migration equivalence test.

### 15.2. Cross-Field Mutation Testing Without Altering the 14-Raw Population

To verify `TOTAL_MISMATCH` in a **standalone test**, take seed `r01` and create a variant with `amountVnd=99999` (still a non-negative JSON number). This is an **auxiliary test case excluded from the 14-raw table**.

~~~sql
SELECT
    jsonb_set(
      raw_payload::jsonb,
      '{amountVnd}',
      '99999'::jsonb
    )::TEXT AS cross_field_mutant
FROM dq_contract_raw
WHERE receipt_id='r01';
~~~

That mutant should fail with `FAIL_TOTAL_MISMATCH` because **2×50000=100000** differs from **99999**. To assert it through the SQL validator, place it in a **separate test session/fixture population**, CTE (`WITH`), or test harness—do not insert it into the active table while still claiming `raw_count=14`.

## 16. Compatibility Assessment Checklist by Rollout Pattern

| Rollout state | Condition to test | Decision |
|---|---|---|
| No new consumer yet | R1 reads W1 only | V1 baseline tests |
| Introducing W1.1 optional field | R1 tolerant vs R1 strict | Enable W1.1 only once all required consumers tolerate it |
| Deploy R1.1 before W1.1 | R1.1 must reread historical W1 fixtures | Test old payloads before enabling producer |
| Prepare V2 | R-multi has V1/V1.1/V2 adapters | Run compatibility matrix and golden canonical tests |
| Dual-write/dual-read | Prevent publishing the same business event twice | Idempotency, shadow-read diff, dedup scope |
| V2 canary | By source/tenant/version cohort | Monitor parse/contract/canonical mismatches |
| Producer rollback | V1/V1.1 readers can still operate | Do not remove old adapters before replay horizon expires |
| Historical revalidation | Pin raw schema + rule version + reference snapshot | Do not use “latest schema” to re-score all raw data |
| Registry outage | Cannot fetch schema reference | UNKNOWN/retry, fail closed per policy |
| Unsupported V3 | No decoder/validator exists | UNSUPPORTED_VERSION + isolation |

**Never treat the parser's ability to accept a new version as proof of downstream safety.** Consumers may parse the JSON yet misassign amounts, drop important new fields, or recompute reports under outdated semantics.


## 17. Java 17: Multi-Version Validator and Golden Regression Assertions

**JDK 17 does not include a complete JSON tree parser in its standard library.** The example below uses **Jackson 2.x** to preserve JSON types, detect **duplicate object keys at parse time**, validate integers using `BigInteger`, and dispatch V1/V1.1/V2.

Illustrative Maven dependency:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.3</version>
  </dependency>
</dependencies>
~~~

**Do not treat the illustrative version as a dependency-pinning mandate:** real projects must use an organizational BOM/dependency-lock, trusted artifact repositories, security advisory checks, and Java/Jackson compatibility reviews.

### 17.1. Java 17 Code

Save in `ContractEvolutionDemo.java` inside a Java project with the Jackson dependency. The fixture builders concatenate only **hardcoded test literals**; production code processing untrusted input must use a proper JSON serializer/parser rather than string concatenation.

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
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class ContractEvolutionDemo {
    static final ObjectMapper MAPPER = new ObjectMapper(
        JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build()
    );

    static {
        MAPPER.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
    }

    static final Pattern EVENT_ID =
        Pattern.compile("^EVT-[0-9]{3}$");

    static final Pattern ORDER_ID =
        Pattern.compile("^ORD-[0-9]{3}$");

    static final Pattern OFFSET_DATE = Pattern.compile(
        "^[0-9]{4}-[0-9]{2}-[0-9]{2}T" +
        "[0-9]{2}:[0-9]{2}:[0-9]{2}" +
        "(Z|[+-][0-9]{2}:[0-9]{2})$");

    record Case(
        String receiptId, String raw, String expected
    ) {}

    record Canonical(
        String eventId,
        String orderId,
        String customerId,
        BigInteger amountVnd,
        int itemCount,
        String status,
        String eventAt,
        String channel,
        String writerVersion
    ) {}

    record Verdict(
        String receiptId,
        String writerVersion,
        String outcome,
        Canonical canonical
    ) {
        boolean pass() {
            return "PASS".equals(outcome);
        }
    }

    static Verdict reject(
        Case c, String version, String reason
    ) {
        return new Verdict(c.receiptId(),version,reason,null);
    }

    static String stringOrNull(JsonNode node) {
        return node != null && node.isTextual()
            ? node.asText() : null;
    }

    static boolean nonblank(JsonNode node) {
        String s = stringOrNull(node);
        return s != null && !s.isBlank();
    }

    static BigInteger integerOrNull(JsonNode node) {
        if (node == null || !node.isNumber()) {
            return null;
        }

        try {
            return node.decimalValue().toBigIntegerExact();
        } catch (ArithmeticException ex) {
            return null;
        }
    }

    static boolean positive(JsonNode node) {
        BigInteger n = integerOrNull(node);
        return n != null && n.signum()>0;
    }

    static boolean nonnegative(JsonNode node) {
        BigInteger n = integerOrNull(node);
        return n != null && n.signum()>=0;
    }

    static boolean offsetTimestamp(JsonNode node) {
        String s = stringOrNull(node);
        if (s == null || !OFFSET_DATE.matcher(s).matches()) {
            return false;
        }

        try {
            OffsetDateTime.parse(
                s,DateTimeFormatter.ISO_OFFSET_DATE_TIME);
            return true;
        } catch (DateTimeParseException ex) {
            return false;
        }
    }

    static Verdict validate(Case c) {
        JsonNode root;

        try {
            root = MAPPER.readTree(c.raw());
        } catch (JsonProcessingException ex) {
            // Syntax error or duplicate object field name.
            // Production classifies these two faults separately.
            return reject(c,null,"PARSE_ERROR");
        }

        if (root == null || !root.isObject()) {
            return reject(c,null,"ROOT_OBJECT_REQUIRED");
        }

        JsonNode versionNode = root.get("schemaVersion");
        String version = stringOrNull(versionNode);

        if (version == null) {
            return reject(c,null,"SCHEMA_VERSION_REQUIRED");
        }
        if (!Set.of("1.0","1.1","2.0").contains(version)) {
            return reject(c,version,"UNSUPPORTED_VERSION");
        }

        boolean v2 = "2.0".equals(version);
        JsonNode eventId = root.get("eventId");
        JsonNode orderId = root.get("orderId");

        if (!nonblank(eventId)
            || !EVENT_ID.matcher(eventId.asText()).matches()) {
            return reject(c,version,"FAIL_EVENT_ID");
        }
        if (!nonblank(orderId)
            || !ORDER_ID.matcher(orderId.asText()).matches()) {
            return reject(c,version,"FAIL_ORDER_ID");
        }

        JsonNode customer = v2
            ? root.path("customer").path("id")
            : root.get("customerId");

        if (!nonblank(customer)
            || (v2 && !root.path("customer").isObject())) {
            return reject(c,version,"FAIL_CUSTOMER");
        }

        String status = stringOrNull(root.get("status"));
        boolean statusOk = status != null
            && (
                status.equals("CREATED")
                || status.equals("PAID")
                || (v2 && status.equals("CANCELLED"))
            );

        if (!statusOk) {
            return reject(c,version,"FAIL_STATUS_ENUM");
        }

        if (!offsetTimestamp(root.get("eventAt"))) {
            return reject(c,version,"FAIL_EVENT_AT");
        }

        JsonNode channelNode = root.get("sourceChannel");
        if (!"1.0".equals(version)
            && channelNode != null
            && !(channelNode.isTextual()
                 && Set.of("WEB","APP")
                    .contains(channelNode.asText()))) {
            return reject(c,version,"FAIL_SOURCE_CHANNEL");
        }

        JsonNode lines = v2
            ? root.get("lines")
            : root.get("items");

        if (lines == null || !lines.isArray()) {
            return reject(c,version,"FAIL_ITEMS_ARRAY");
        }
        if (lines.isEmpty()) {
            return reject(c,version,"FAIL_ITEMS_EMPTY");
        }

        JsonNode money = root.get("money");

        if (v2 && (money == null || !money.isObject()
                   || !"VND".equals(
                       stringOrNull(money.get("currency"))))) {
            return reject(c,version,"FAIL_MONEY_CURRENCY");
        }

        JsonNode declaredNode = v2
            ? money.get("amount")
            : root.get("amountVnd");

        if (!nonnegative(declaredNode)) {
            return reject(
                c,version,
                v2 ? "FAIL_MONEY_AMOUNT_TYPE"
                   : "FAIL_AMOUNT_TYPE");
        }

        BigInteger calculated = BigInteger.ZERO;

        for (JsonNode line : lines) {
            if (line == null || !line.isObject()) {
                return reject(c,version,"FAIL_LINE_OBJECT");
            }

            if (!nonblank(line.get("sku"))) {
                return reject(c,version,"FAIL_LINE_SKU");
            }

            JsonNode quantity = v2
                ? line.get("quantity")
                : line.get("qty");

            if (!positive(quantity)) {
                return reject(c,version,"FAIL_LINE_QUANTITY");
            }

            JsonNode unitPriceObject = line.get("unitPrice");

            if (v2 && (unitPriceObject == null
                       || !unitPriceObject.isObject())) {
                return reject(
                    c,version,"FAIL_LINE_PRICE_OBJECT");
            }

            JsonNode unitPrice = v2
                ? unitPriceObject.get("amount")
                : line.get("unitPriceVnd");

            if (!nonnegative(unitPrice)) {
                return reject(c,version,"FAIL_LINE_PRICE");
            }

            if (v2 && !"VND".equals(
                    stringOrNull(unitPriceObject.get("currency")))) {
                return reject(c,version,"FAIL_LINE_CURRENCY");
            }

            calculated = calculated.add(
                integerOrNull(quantity).multiply(
                    integerOrNull(unitPrice)));
        }

        BigInteger declared = integerOrNull(declaredNode);

        if (!calculated.equals(declared)) {
            return reject(c,version,"FAIL_TOTAL_MISMATCH");
        }

        Canonical canonical = new Canonical(
            eventId.asText(),
            orderId.asText(),
            customer.asText(),
            declared,
            lines.size(),
            status,
            root.get("eventAt").asText(),
            stringOrNull(channelNode),
            version
        );

        return new Verdict(
            c.receiptId(),version,"PASS",canonical);
    }

    // ---------- Fixtures: hardcoded literals only ----------
    static String v1Item(
        String sku,String qtyJson,String priceJson
    ) {
        return "{\"sku\":\"" + sku +
            "\",\"qty\":" + qtyJson +
            ",\"unitPriceVnd\":" + priceJson + "}";
    }

    static String v1(
        String suffix,String version,String itemsJson,
        String amountJson,String at,String status,String extra
    ) {
        return "{\"eventId\":\"EVT-" + suffix +
            "\",\"schemaVersion\":\"" + version +
            "\",\"orderId\":\"ORD-" + suffix +
            "\",\"customerId\":\"C" + suffix +
            "\",\"items\":" + itemsJson +
            ",\"amountVnd\":" + amountJson +
            ",\"eventAt\":\"" + at +
            "\",\"status\":\"" + status + "\"" +
            extra + "}";
    }

    static String v2Line(
        String sku,String quantityJson,String priceJson
    ) {
        return "{\"sku\":\"" + sku +
            "\",\"quantity\":" + quantityJson +
            ",\"unitPrice\":{\"amount\":" + priceJson +
            ",\"currency\":\"VND\"}}";
    }

    static String v2(
        String suffix,String linesJson,String amountJson,
        String at,String status,String extra
    ) {
        return "{\"eventId\":\"EVT-" + suffix +
            "\",\"schemaVersion\":\"2.0\"" +
            ",\"orderId\":\"ORD-" + suffix +
            "\",\"customer\":{\"id\":\"C" + suffix + "\"}" +
            ",\"lines\":" + linesJson +
            ",\"money\":{\"amount\":" + amountJson +
            ",\"currency\":\"VND\"}" +
            ",\"eventAt\":\"" + at +
            "\",\"status\":\"" + status + "\"" +
            extra + "}";
    }

    static List<Case> fixtures() {
        String itemA = v1Item("A","2","50000");

        String r01 = v1(
            "001","1.0","[" + itemA + "]","100000",
            "2026-12-09T09:00:00+07:00","CREATED","");

        String r04 = v1(
            "004","1.0",
            "[" + v1Item("B","1","200000") + "]",
            "200000",
            "2026-12-09T09:03:00+07:00","PAID","");

        String r05 = v1(
            "005","1.1",
            "[" + v1Item("C","1","80000") + "]",
            "80000",
            "2026-12-09T09:04:00+07:00","PAID",
            ",\"sourceChannel\":\"WEB\"");

        String r06 = v1(
            "006","1.1",
            "[" + v1Item("D","2","60000") + "]",
            "120000",
            "2026-12-09T09:05:00+07:00","CREATED","");

        String r09 = v2(
            "009","[" + v2Line("E","3","40000") + "]",
            "120000",
            "2026-12-09T09:08:00+07:00","CREATED","");

        String r11 = v2(
            "011","[" + v2Line("F","1","90000") + "]",
            "90000",
            "2026-12-09T09:10:00+07:00","PAID",
            ",\"sourceChannel\":\"APP\"");

        return List.of(
            new Case("r01",r01,"PASS"),

            new Case(
                "r02",
                r01.replace(
                    "\"amountVnd\":100000",
                    "\"amountVnd\":\"100000\""),
                "FAIL_AMOUNT_TYPE"),

            new Case(
                "r03",
                r01.replace(
                    "\"items\":[" + itemA + "]",
                    "\"items\":[]"),
                "FAIL_ITEMS_EMPTY"),

            new Case("r04",r04,"PASS"),
            new Case("r05",r05,"PASS"),
            new Case("r06",r06,"PASS"),

            new Case(
                "r07",
                r05.replace(
                    "\"status\":\"PAID\"",
                    "\"status\":\"CANCELLED\""),
                "FAIL_STATUS_ENUM"),

            new Case(
                "r08",
                r06.replace(
                    "2026-12-09T09:05:00+07:00",
                    "2026-12-09T09:07:00"),
                "FAIL_EVENT_AT"),

            new Case("r09",r09,"PASS"),

            new Case(
                "r10",
                r09.replace(
                    "\"money\":{\"amount\":120000",
                    "\"money\":{\"amount\":\"120000\""),
                "FAIL_MONEY_AMOUNT_TYPE"),

            new Case("r11",r11,"PASS"),

            new Case(
                "r12",
                r11.replace(
                    "\"quantity\":1",
                    "\"quantity\":0"),
                "FAIL_LINE_QUANTITY"),

            new Case(
                "r13",
                r09.replace(
                    "\"schemaVersion\":\"2.0\"",
                    "\"schemaVersion\":\"3.0\""),
                "UNSUPPORTED_VERSION"),

            new Case(
                "r14",
                "{\"eventId\":\"EVT-014\"," +
                "\"schemaVersion\":\"1.0\",",
                "PARSE_ERROR")
        );
    }

    public static void main(String[] args) {
        int raw = 0, parsed = 0, supported = 0;
        int passed = 0, contractFailed = 0;
        int unsupported = 0, parseFailed = 0;

        List<Canonical> canonical = new ArrayList<>();

        for (Case c : fixtures()) {
            Verdict result = validate(c);
            raw++;

            if (!"PARSE_ERROR".equals(result.outcome())) {
                parsed++;
            }

            if (result.writerVersion() != null
                && Set.of("1.0","1.1","2.0")
                    .contains(result.writerVersion())) {
                supported++;
            }

            if (result.pass()) {
                passed++;
                canonical.add(result.canonical());
            } else if (result.outcome().startsWith("FAIL_")) {
                contractFailed++;
            } else if ("UNSUPPORTED_VERSION".equals(
                           result.outcome())) {
                unsupported++;
            } else if ("PARSE_ERROR".equals(result.outcome())) {
                parseFailed++;
            }

            System.out.println(
                c.receiptId() + "=" + result.outcome());

            if (!c.expected().equals(result.outcome())) {
                throw new AssertionError(
                    c.receiptId() +
                    " expected=" + c.expected() +
                    " actual=" + result.outcome());
            }
        }

        BigInteger totalVnd = canonical.stream()
            .map(Canonical::amountVnd)
            .reduce(BigInteger.ZERO,BigInteger::add);

        if (raw!=14 || parsed!=13 || supported!=12
            || passed!=6 || contractFailed!=6
            || unsupported!=1 || parseFailed!=1
            || !totalVnd.equals(BigInteger.valueOf(710000))) {
            throw new AssertionError(
                "Regression in fixture counts or canonical totals");
        }

        System.out.printf(
            Locale.ROOT,
            "raw=%d parsed=%d supported=%d pass=%d " +
            "contract_fail=%d unsupported=%d parse_fail=%d " +
            "canonical_total_vnd=%s%n",
            raw,parsed,supported,passed,
            contractFailed,unsupported,parseFailed,totalVnd);
    }
}
~~~

### 17.2. Expected Output

~~~text
r01=PASS
r02=FAIL_AMOUNT_TYPE
r03=FAIL_ITEMS_EMPTY
r04=PASS
r05=PASS
r06=PASS
r07=FAIL_STATUS_ENUM
r08=FAIL_EVENT_AT
r09=PASS
r10=FAIL_MONEY_AMOUNT_TYPE
r11=PASS
r12=FAIL_LINE_QUANTITY
r13=UNSUPPORTED_VERSION
r14=PARSE_ERROR
raw=14 parsed=13 supported=12 pass=6 contract_fail=6 unsupported=1 parse_fail=1 canonical_total_vnd=710000
~~~

This Java program asserts each receipt's exact outcome and **throws an AssertionError if a regression alters an expected result**. The fixture sources intentionally share `eventId` values between seeds and mutants for independent structural tests; do not treat this mutation suite as clean data for system-wide uniqueness checks.

### 17.3. Limitations to Keep Transparent

- The program is a **single-process simulation** with no DB state, distributed ID uniqueness, or transaction/stream checkpoints.
- Jackson is configured for **strict duplicate-field detection**; the main fixture set does not yet include a dedicated duplicate field-name case, so add a negative test for that fault.
- When the parser rejects raw input, the demo uses a generic `PARSE_ERROR`; production should classify **SYNTAX, DUPLICATE_JSON_KEY, DEPTH_LIMIT, NUMERIC_LIMIT** separately.
- Values beyond standard `int` ranges are still represented via `BigInteger`, but parser/resource limits and precision budgets must be configured by contract.
- Input payloads can be schema-valid yet **wrong on business accuracy**; the Java code is not connected to customer/product/price master references.
- All monetary math in Java uses `BigInteger`; use floating point only when formatting KPI percentages if needed, never `double` for money calculations.
- The version check only validates supported writer schemas; genuine **reader/consumer compatibility tests** must still exercise each consumer's actual DTOs, runtime, and configuration.
- Do not run a V2 schema validator on raw V1 payloads merely because V2 is newer; dispatching by `writerVersion` is what keeps historical data valid.


## 18. JSON Schema: Expressing Contracts and Schema Validation Limits

**JSON Schema** describes required fields, types, patterns, enums, `minItems`, `minimum`, and nested structures. It helps automate positive/negative schema tests, but cannot replace checks for **monetary sums, external references, duplicate event IDs, or source accuracy**.

### 18.1. V1.1 Contract in Draft 2020-12

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderEventV1_1",
  "type": "object",
  "required": [
    "eventId", "schemaVersion", "orderId", "customerId",
    "items", "amountVnd", "eventAt", "status"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^EVT-[0-9]{3}$"
    },
    "schemaVersion": {"const": "1.1"},
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[0-9]{3}$"
    },
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "qty", "unitPriceVnd"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "qty": {"type": "integer", "minimum": 1},
          "unitPriceVnd": {
            "type": "integer", "minimum": 0
          }
        },
        "additionalProperties": true
      }
    },
    "amountVnd": {
      "type": "integer", "minimum": 0
    },
    "eventAt": {
      "type": "string", "format": "date-time"
    },
    "status": {
      "enum": ["CREATED", "PAID"]
    },
    "sourceChannel": {
      "enum": ["WEB", "APP"]
    }
  },
  "additionalProperties": true
}
~~~

**Mandatory implementation notes:**

- `required` only verifies **property key presence**, without automatically forbidding JSON null; you must specify the proper `type` or an enum excluding null.
- `minLength:1` accepts a single space; nonblank after trimming is a **custom rule** if the contract demands it.
- `format:"date-time"` may be treated merely as an **annotation** depending on validator, draft, and configuration. Enable format assertion or validate timestamps with an explicit rule.
- JSON Schema's `integer` type generally checks **mathematical integer value**; lexical JSON `2.0` may be accepted. If the producer forbids decimal lexical syntax, enforce that separately at the raw/parser layer.
- `additionalProperties:true` is an open-schema choice and does not guarantee a **strict** consumer DTO tolerates extra fields.
- Schema alone does not verify \(\sum qty\times unitPriceVnd = amountVnd\).
- `uniqueItems` checks **whole-element** equality, which is insufficient to catch duplicate business `lineNo` values or event IDs.
- Parsers may silently overwrite duplicate object keys before the schema validator sees them. To reject duplicates, enable a strict raw parser.

### 18.2. V2 Has Genuine Structural Differences

An **excerpt** of V2:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["schemaVersion", "customer", "lines", "money"],
  "properties": {
    "schemaVersion": {"const": "2.0"},
    "customer": {
      "type": "object",
      "required": ["id"],
      "properties": {
        "id": {"type": "string", "minLength": 1}
      }
    },
    "lines": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity", "unitPrice"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "integer", "minimum": 1},
          "unitPrice": {
            "type": "object",
            "required": ["amount", "currency"],
            "properties": {
              "amount": {"type": "integer", "minimum": 0},
              "currency": {"const": "VND"}
            }
          }
        }
      }
    },
    "money": {
      "type": "object",
      "required": ["amount", "currency"],
      "properties": {
        "amount": {"type": "integer", "minimum": 0},
        "currency": {"const": "VND"}
      }
    }
  }
}
~~~

This is only an **excerpt highlighting changed fields** and does not completely define `eventId/orderId/eventAt/status/sourceChannel` from the full lesson contract. Do not use it as a complete production schema. Combine version-specific schemas with shared definitions and custom semantic rules.

### 18.3. Registry Compatibility Does Not Replace Consumer-Driven Contract Tests

Even if a schema registry accepts V1.1 as backward-compatible, you still must verify:

1. Does the reader ignore unknown fields?
2. Does the reader accept the `1.1` version marker or hardcode `"1.0"`?
3. Does the DTO/ORM/SQL projection depend on field order?
4. Do canonical outputs preserve VND amounts, timezone, and status?
5. Can historical V1 records still be read after the consumer upgrades?
6. Might V2 payloads be misread by a V1 consumer without raising an error?

A schema registry acts as a **structural compatibility gate**, but final correctness still requires **actual readers, integration tests, business invariants, and consumer acceptance**.

## 19. Structural Testing Is Not Only for JSON

| Format | Risky change patterns | Tests to run |
|---|---|---|
| JSON/REST/events | Renames, nested types, missing/null, enum expansion | Schema + semantics + reader matrix |
| CSV | Column reordering, headers, delimiters, escaping | Header-name reader vs positional reader |
| SQL tables/views | Adding required columns, renames/drops, type casts | DB migration + query contracts + backfill |
| Avro | Writer/reader schema resolution, defaults/unions | Registry mode + actual reader decoding |
| Protobuf | Field-number reuse, unknown enums, JSON mapping | Wire/runtime compatibility, reserved numbers |
| Parquet | Optional/repeated nesting, precision/scale, logical types | File schemas and physical readers |
| XML/XSD | Namespaces, repeated nodes, optional fields | XSD + XPath/semantic tests |
| CDC envelopes | Changes to before/after, operation enum | Snapshot/change-event routing and replay |

### 19.1. CSV: Even Reordering Columns Can Be Breaking

~~~text
V1:
order_id,amount_vnd,status

V1.1:
order_id,status,amount_vnd,source_channel
~~~

A reader **keyed by header name** can remap column positions safely. A reader **keyed by column index** could read `status` as `amount_vnd`. Test the actual parser, quoting/delimiters, encoding, null sentinels, and values containing commas or quotes—not just column name diffs.

### 19.2. SQL DDL: Expand → Migrate → Contract

Suppose `amount_vnd` is renamed to `money_amount_vnd`:

1. **Expand:** add the new column as nullable while keeping the old column.
2. **Dual compatibility:** updated readers/writers support both representations with a contracted precedence order.
3. **Backfill:** populate historical data with checkpoints, row counts, and checksums/totals.
4. **Shadow compare:** reconcile by business key, timestamp, currency, and version.
5. **Deploy consumers:** verify every query, report, ORM, ETL job, and downstream consumer has switched to the new column.
6. **Contract:** drop the old column only after the replay/rollback horizon passes and compatibility evidence is complete.

Even `ALTER TABLE ... ADD COLUMN` can break a consumer using `SELECT *` with positional mapping. An “additive-only” change still needs **actual runtime semantic tests**, not just a DDL diff.

### 19.3. Avro, Protobuf, Parquet: Format-Specific Traps

- **Avro:** test writer–reader schema resolution, default values, field/union evolution, and registry compatibility modes. Never assume runtime safety from a single “schema compatible” registry response.
- **Protobuf:** keep field numbers stable, `reserve` retired numbers, and test unknown fields/enums across supported language runtimes. Renaming a field preserves wire bytes yet can still break JSON mappings or generated code.
- **Parquet:** logical/physical type differences, decimal precision/scale, nested optional/repeated structs, and partition schemas can break multi-version file queries even when each individual file reads fine.

**Summary rule:** compatibility is a relationship among **format + writer + reader + version policy + business meaning**; there is no universal “additive is always safe” rule across all formats.


## 20. Mutation Testing and Property-Based Testing

Fixed golden fixtures catch regressions, but **boundary/mutation/property-based tests** are also needed to cover shapes not present in the 14-record set.

| Mutation | Expected outcome | Rule/dimension protected |
|---|---|---|
| Remove `customerId` in V1 | FAIL_CUSTOMER | Completeness |
| Change `customerId` to JSON null | FAIL_CUSTOMER | Missing vs null distinction |
| Change `amountVnd` from number to string | FAIL_AMOUNT_TYPE | Type validity |
| Change `items` array to object | FAIL_ITEMS_ARRAY | Parent shape |
| `items=[]` | FAIL_ITEMS_EMPTY | Cardinality |
| Set `items=[null]` | FAIL_LINE_OBJECT | Child type |
| `qty=0` or `qty=-1` | FAIL_LINE_QUANTITY | Lower bound |
| `unitPriceVnd=-1` | FAIL_LINE_PRICE | Non-negativity |
| `amountVnd=99999` instead of 100000 | FAIL_TOTAL_MISMATCH | Cross-field |
| `sourceChannel=null` in V1.1 | FAIL_SOURCE_CHANNEL | Optional does not mean nullable |
| `sourceChannel` omitted in V1.1 | PASS | Backward optional |
| `status=CANCELLED` in V1.1 | FAIL_STATUS_ENUM | Closed enum |
| `status=CANCELLED` in V2 | Domain PASS if other fields valid | Policy-governed enum widening |
| `eventAt` drops timezone | FAIL_EVENT_AT | Time representation |
| Change V1 `customerId` to `customer.id` while keeping V1 marker | FAIL_CUSTOMER | Breaking rename |
| Add duplicate object property key | Strict parse reject | Duplicate-key ambiguity |
| `schemaVersion=3.0` | UNSUPPORTED_VERSION | Version dispatch |
| Root JSON scalar `42` | ROOT_OBJECT_REQUIRED | Root contract |
| Change currency VND → USD in V2 | FAIL_MONEY_CURRENCY or FAIL_LINE_CURRENCY | Unit semantics |
| Huge numeric unit price | Transparent limit/precision outcome | Parser robustness |

### 20.1. Mandatory Positive Controls

If you build only negative cases, a validator that **always returns FAIL** would still score 100% “defect detection.” Positive controls are essential to catch **false rejections**:

- Valid V1 with all required fields and matching total.
- Valid V1.1 with `sourceChannel` and V1.1 omitting `sourceChannel`: both PASS.
- Valid V2 nested money/customer/lines with matching total.
- `unitPrice=0` with `qty>0` PASSES when free items are permitted.
- Reordering object properties or changing whitespace does not alter verdicts.
- Reordering items leaves totals unchanged if business rules impose no sequencing requirement; if ordering matters, test sequence semantics separately.

Every test must assert **rule code, JSON path, outcome, evaluation coverage, and canonical amount** when PASS, not just HTTP status codes or thrown exceptions.

### 20.2. Generators and Shrinkable Counterexamples

~~~text
generate_valid_event(writer_version):
  choose exact versioned schema
  generate required ids and proper timestamp
  generate nonempty items or lines
  generate qty positive, price nonnegative
  declared_total := exact_sum(qty * price)
  choose status in version's enum
  return PASS fixture

mutate_one_field(seed,target_rule):
  mutate exactly one property/type/relationship
  preserve other constraints
  expect target rule to fail
  verify no false secondary total finding
~~~

When a property-based fuzzer finds a bug, **shrink** it to the smallest payload that still reproduces the failure and save it into the golden regression corpus. Bound generator depth, document size, string length, element count, and numeric magnitude so the test runner does not suffer resource exhaustion.

### 20.3. Metamorphic Invariants

Transformations that **normally should not** alter outcomes under the current contract: reordering object properties, adding whitespace between JSON tokens, using equivalent character escapes, adding valid optional fields, or converting V1 → V2 via an adapter preserving canonical fields.

Transformations that **must** alter outcomes: removing a required field, converting a number to a string, stripping timezone offsets, changing currency, altering nested layout without updating `schemaVersion`, or introducing an enum value unsupported by that version.

**Do not overwrite positive seeds with mutants and lose evidence.** Record seed ID, mutation ID, expected rule/path, and policy version; mutation data exists solely for testing and must never be mixed with real business events.


## 21. Writer–Reader Test Matrix and Consumer-Driven Contracts

Testing only the latest schema can break **older consumers** or historical data. Run a reproducible **matrix of active/archived writers × supported readers**.

| Test target | Writer fixture | Reader | Expected |
|---|---|---|---|
| Baseline | W1 | R1 tolerant | PASS |
| Optional addition | W1.1 | R1 tolerant | PASS **if** reader ignores extra fields and allows 1.x marker |
| Strict reader | W1.1 | R1 strict | Expected rejection or consumer upgrade required |
| Backward read | W1 | R1.1 multi-reader | PASS |
| Current read | W1.1 | R1.1 multi-reader | PASS |
| Breaking shape | W2 | R1/R1.1-only | Clear rejection, no silent data loss |
| New reader | W2 | R2-only | PASS |
| Historical replay | W1/W1.1 | R-multi | PASS with canonical values preserved |
| Mixed stream | W1, W1.1, W2 | R-multi | Correct dispatch per message |
| Unsupported future | W3 | R-multi | UNSUPPORTED_VERSION |
| Malformed raw | No valid writer version | All | PARSE_ERROR |
| Registry unavailable | Schema reference unreachable | Contract service | UNKNOWN/degraded, never fake PASS |
| Migration equivalence | V1 and V2 with identical business values | Canonical adapters | Equal business fields |

### 21.1. Consumer-Driven Contracts

Each critical consumer must declare what it actually requires:

~~~text
consumer = FINANCIAL_REPORT
supported_writer_versions = [1.0, 1.1]
required_canonical_fields =
  [order_id, amount_vnd, currency_code, event_at]
unknown_field_policy = IGNORE
unknown_enum_policy = REJECT
timestamp_semantics = OFFSET_AWARE
on_unsupported_version = QUARANTINE
~~~

Another consumer requiring `sourceChannel` needs an appropriate reader version or defined fallback; historical V1 records must not be **retroactively** flagged as invalid merely because V1 never made that field required. **Matrix tests must follow each consumer's contract**, rather than projecting every new consumer's requirements onto historical schemas.

### 21.2. CI/CD Gating

An ordered test pipeline covers:

1. Parser, schema, and business rules for **every supported writer version**.
2. Golden positive/negative/boundary fixtures asserting **outcome + reason/path**.
3. Consumer DTO/runtime tests with actual **strict/tolerant** configurations.
4. Canonical equivalence tests for amounts, currency, status, timestamps, and event IDs.
5. Version routing, unsupported version, and missing version tests.
6. Reference/source-of-truth tests against pinned snapshots.
7. DDL/file migration tests whenever the physical data model changes.
8. Historical replay and forward compatibility tests.
9. Numeric overflow, payload size, nesting depth, performance, and timeout tests.
10. Idempotency, duplicate delivery, and rollback/restore tests.
11. KPI numerator/denominator checks and schema adoption baselines.
12. Canary/shadow production verification and rollback readiness.

In CI, `NOT_RUN`, `UNKNOWN`, or **tests skipped due to dependency outages** must never default to PASS; enforce an explicit gate policy for required suites. If a product requires full reader/writer compatibility, a failure in the registered matrix should **block merge**, even if thousands of other unit tests pass.

## 22. Rollout Strategy: Expand Before Contracting

A V1 → V2 transition should follow this sequence:

~~~mermaid
flowchart TD
  A["Freeze V1 golden fixtures"] --> B["Deploy multi-reader/adapters"]
  B --> C["Replay old payloads + canonical compare"]
  C --> D{"Compatibility matrix PASS?"}
  D -- "No" --> E["Block rollout"]
  D -- "Yes" --> F["Canary W2 by producer/cohort"]
  F --> G["Shadow validate + version KPIs"]
  G --> H{"Error budget/semantic invariants PASS?"}
  H -- "No" --> I["Rollback/correct + quarantine"]
  H -- "Yes" --> J["Scale rollout, keep historical readers"]
  J --> K["Retire old readers after replay horizon"]
~~~

### 22.1. Dual-Write and Dual-Read Must Not Cause Double Business Effects

When an order event is emitted **simultaneously in V1 and V2** for comparison:

- Keep business event ID, writer version, and source transaction identity consistent.
- When two representations carry the same business event, **only one** may trigger production consumer side effects.
- Isolate shadow topics/sinks from canonical publication, or enforce a **scoped idempotency key**.
- Compare canonical payloads by business fields and timestamps, not by raw JSON byte equality across versions.
- Do not conflate duplicate transport redelivery with a valid new correction version.
- Persist event/source offsets, payload hashes, versions, and reconciliation results.
- Retire the old representation only after consumer migration and the replay/rollback window close.

**Rollback is more than flipping a feature flag.** If a database already dropped V1 columns or a new writer changed field semantics in ways old code does not understand, rolling back application code alone can corrupt data. Coordinate rollback across **readers, storage schemas, queued events, and downstream commitments** as one unified plan.

### 22.2. Historical Replay and Restatement

When replaying historical data:

~~~text
raw_payload_hash
writer_schema_version
schema_registry_id_or_contract_hash
reader_policy_version
normalization_version
reference_snapshot_id
evaluation_as_of
replay_run_id
canonical_version
publication_generation
idempotency_scope
~~~

A V1 event valid under its historical contract **does not suddenly become invalid** because V2 introduced new required fields. To re-evaluate under newer rules, create a **new evaluation version** recording both policy and source snapshot. If updated canonical results or corrections affect published reports, execute an approved downstream restatement rather than silently overwriting historical assessments.

## 23. Monitoring Schema Drift and Post-Deploy Quality

| KPI | Denominator/grain | Meaning |
|---|---|---|
| **Parse success** | Parseable raw / all raw arrivals | Encoding/syntax integrity |
| **Known version coverage** | Supported version raw / parsed raw | Which schemas readers recognize |
| **Contract pass conditional** | PASS / supported & fully evaluated | Contract correctness on evaluable portion |
| **End-to-end readiness** | Publish-ready / all raw arrivals | Proportion safe to deliver downstream |
| **Unsupported version rate** | UNSUPPORTED / parsed raw | Producer drift / registry mismatch |
| **Schema shape failure** | Structural FAIL / scoped supported | Type/required/cardinality defects |
| **Invalid field path count** | Findings by JSON path/rule | Pinpoints which paths changed |
| **Evaluation coverage** | Rules executed / required rules | Ensures skipped checks are visible |
| **Unknown-reference share** | UNKNOWN required rules / applicable rules | Master/registry outage impact |
| **Canonical discrepancy** | Canonical value mismatches / comparable pairs | Migration semantic bugs |
| **Duplicate logical event IDs** | Duplicate groups/counts per namespace | Uniqueness/idempotency health |
| **Late event coverage** | Late arrivals reviewed / late arrivals | Timeliness adjustments |
| **Drift by writer version** | Cohort counters per version | Canary/rollout isolation |
| **Rollback/restore success** | Replay consistent decisions | Recovery correctness |
| **Processing latency** | Parse/validate timings by version | Resource usage / SLO |

### 23.1. Demo Numerators and Denominators

\[
\mathrm{parseRate}=\frac{13}{14}
=\boxed{92{,}86\%}.
\]

\[
\mathrm{supportedGivenParse}=\frac{12}{13}
\approx\boxed{92{,}31\%}.
\]

\[
\mathrm{contractPassGivenSupported}=\frac{6}{12}
=\boxed{50\%}.
\]

\[
\mathrm{publishReadyRawRate}=\frac{6}{14}
\approx\boxed{42{,}86\%}.
\]

**Never mix these ratios:** `6/12` measures supported contract checks only; `6/14` captures parse and unsupported-version losses as well. In real data, `reference UNKNOWN` records must reduce publish readiness whenever reference checks are required gates, even if structural validation passed.

### 23.2. Stratified Alerting to Avoid Simpson's Paradox

Suppose V1 has a 99% pass rate and V2 has only 70%; if V2 traffic is just 1%, aggregate metrics still look healthy. Report **by writer version, producer, tenant, endpoint, business date, and canonical mapping version**, alongside absolute counts. As traffic shifts across cohorts, aggregate rates can move due to **traffic mix** rather than any individual producer improving or degrading.

Alert severity should account for sample size and impact:

- **CRITICAL:** incorrect canonical amount/currency, publishing an unsupported schema as PASS, duplicate financial side effects.
- **HIGH:** new-version error rate exceeds canary threshold, sharp jump in missing required fields, impactful canonical diff.
- **HIGH:** sudden spike in parse failures/unsupported versions, or registry outage driving excessive UNKNOWN outcomes.
- **WARNING:** latency increases, newly observed optional fields surging, coercion/rewrite rates climbing.
- **DEGRADED/UNKNOWN:** insufficient rule coverage or unresponsive reference sources.

Thresholds must reflect business SLAs and risk; **never treat the test dataset's 50% pass rate as an operational production threshold**.

### 23.3. Performance Budgets and Resource Limits

Parsers and validators should enforce limits on:

~~~text
max_raw_bytes
max_json_nesting_depth
max_total_nodes
max_items_per_event
max_numeric_digits
max_string_length
max_validation_duration_ms
max_findings_per_event
max_replay_messages_per_run
~~~

When budgets are exceeded, record **LIMIT_EXCEEDED or UNKNOWN**, preserve raw input safely, and quarantine; never default to PASS simply because a validator timed out before spotting an error. For deeply nested JSON, enforce parser limits on **raw input**, not after constructing `jsonb` and allocating memory.


## 24. Hands-On Exercise: Contract Upgrade for a Payment Feed

Another feed sends **10 raw events** across the same three schemas V1, V1.1, and V2. The rules match the earlier suite, though this dataset uses distinct receipt IDs. Unmentioned fields are valid, and events have distinct `eventId`/`orderId` values with no duplicate business IDs.

| Raw | Writer version | Data/variant | Outcome to determine |
|---|---|---|---|
| **C01** | 1.0 | Valid V1, 1 item qty 1 × 100,000, total 100,000 | ? |
| **C02** | 1.0 | `items=[]`, amountVnd=0 | ? |
| **C03** | 1.1 | Valid V1.1, 1 item qty 2 × 100,000, total 200,000; omit sourceChannel | ? |
| **C04** | 1.1 | `sourceChannel=null` | ? |
| **C05** | 1.1 | `status="CANCELLED"` | ? |
| **C06** | 2.0 | Valid nested money/lines, qty 2 × 75,000, money.amount=150,000 | ? |
| **C07** | 2.0 | `money.currency="USD"`, all other fields VND | ? |
| **C08** | 2.0 | `lines[0].quantity="2"` string, total still 150,000 | ? |
| **C09** | **3.0** | Parseable JSON, V2-like structure, unsupported by reader | ? |
| **C10** | Unknown | Raw JSON missing closing brace | ? |

Assume writers and consumers agreed that `sourceChannel` is optional-but-nonnullable in V1.1; currency is fixed to VND; and the sum check does not run when `qty` has the wrong type. No external reference check is required in this question set.

### 24.1. Questions

1. Classify the primary outcome of each C01–C10 by rule code or status.
2. How many raw events, parseable events, and parse errors are there?
3. How many raw events parse successfully but have an unsupported version?
4. How many supported events are there? How many PASS and how many contract FAIL?
5. Compute the **parse success rate**, stating the exact denominator.
6. Compute the **supported-given-parsed rate**.
7. Compute the **contract-pass-given-supported rate**.
8. Compute the **end-to-end ready-to-publish rate** over all raw arrivals.
9. What is the canonical total amount in VND across PASS events?
10. Why does C02 still FAIL even though `amountVnd=0`?
11. How does omitting `sourceChannel` in C03 differ from `sourceChannel=null` in C04?
12. Can a V2 consumer accept C05 solely because V2 supports `CANCELLED`?
13. Why must C08 not coerce `"2"` to a number and report PASS?
14. Should `TOTAL_MISMATCH` also be emitted for C08?
15. Should C09 be classified as `UNSUPPORTED_VERSION` or `FAIL_LINE_PRICE`? Why?
16. Can C10 immediately be flagged for `missing customerId` or `items=[]`?
17. Count raw events blocked from publishing; distinguish contract FAIL from parse/unsupported.
18. Would a strict exact-version V1 reader necessarily accept C03? Explain.
19. Write one SQL query computing PASS counts by writer version and another finding raw events omitted from validation results.
20. Outline a mutation test proving `amountVnd=99999` must trigger `TOTAL_MISMATCH` when items sum to 100,000.
21. Propose a test ensuring migrating C01 from V1 to V2 preserves amount, customer ID, status, and event time.
22. If a V2 canary raises canonical mismatches from 0% to 1% while JSON parsing stays at 100%, how should you respond?
23. If the source reference master suffers an outage, can a structurally valid event receive a FINAL PASS for accuracy?
24. List at least six cases required when testing backward/forward compatibility.
25. Does a historically valid V1 event automatically fail when V2 adds a required `customer` object?
26. If a producer dual-writes the same business event in V1 and V2, should the two records count as two business orders?
27. Name at least 12 essential metadata fields needed to reproduce an evaluation six months later.
28. Define the three outcome categories `FAIL`, `UNKNOWN`, and `NOT_EVALUATED`.
29. List at least six resource/robustness tests for parsers and nested validation.
30. Design a **deploy-blocking** criterion when compatibility matrix results fail.

## 25. Suggested Answers and Explanations

### 25.1. Outcome Classification per Raw Event

| Raw | Outcome | Reason |
|---|---|---|
| C01 | **PASS** | Valid V1 and sum reconciles |
| C02 | **FAIL_ITEMS_EMPTY** | Empty array violates `minItems=1` |
| C03 | **PASS** | Omitting `sourceChannel` is allowed in V1.1 |
| C04 | **FAIL_SOURCE_CHANNEL** | Property is present as JSON null, outside enum |
| C05 | **FAIL_STATUS_ENUM** | V1.1 allows only CREATED/PAID |
| C06 | **PASS** | Valid V2 nested schema and matching amount |
| C07 | **FAIL_MONEY_CURRENCY** | Root currency is not VND |
| C08 | **FAIL_LINE_QUANTITY** | JSON string `"2"` instead of integer number |
| C09 | **UNSUPPORTED_VERSION** | Reader has no V3 contract |
| C10 | **PARSE_ERROR** | Malformed raw input; no JSON tree produced |

**Questions 2–4.** There are **10 raw**, **9 parseable**, and **1 parse error (C10)**; among the 9 parseable records, **1 is unsupported (C09)**. There are **8 supported** events (C01–C08), comprising **3 PASS** (C01, C03, C06) and **5 contract FAIL**.

**Question 5.** Parse success \(9/10=\boxed{90\%}\) across **all raw arrivals**. Never exclude C10 before forming the denominator.

**Question 6.** Supported given parsed \(8/9\approx\boxed{88{,}89\%}\). This reflects post-parse coverage, not publish readiness.

**Question 7.** Contract pass among supported \(3/8=\boxed{37{,}5\%}\). C09 is excluded from this denominator because the reader lacks a validator for it, not because it was verified as a contract FAIL.

**Question 8.** Ready-to-publish in the demo scope \(3/10=\boxed{30\%}\). This accounts for parse errors, unsupported versions, and contract FAILs combined.

**Question 9.** Canonical sum for the three PASS events:

\[
100000+200000+150000
=\boxed{450000\ \mathrm{VND}}.
\]

Never sum monetary values from FAIL records into revenue totals; those figures may lack valid evidence.

**Question 10.** C02 has `items=[]`, violating **cardinality** even though 0 matches the empty-sum mathematical convention. The hard gate requires at least one item; **vacuous truth over an empty array does not make an order valid**.

**Question 11.** C03 **omits the `sourceChannel` property**, which is valid because it is optional. C04 **includes the property** with JSON null, which is outside `WEB|APP`; optional does not mean nullable.

**Question 12.** No. **C05 declares `schemaVersion` 1.1**, so it must be validated under the V1.1 contract. V2's wider enum allowing `CANCELLED` does not make a raw V1.1 payload valid or turn it into V2 without an explicit valid migration/version event.

**Question 13.** `"2"` is a JSON string; the V2 contract requires a JSON integer number. Coercion creates ambiguity and masks producer regressions. If an approved normalization policy exists, preserve raw data and record the transformation version, then re-validate canonically; never coerce silently inside the validator.

**Question 14.** No. C08 has an invalid line quantity type, so the summation rule is **NOT_EVALUATED** for lack of preconditions. The evidenced fault is `FAIL_LINE_QUANTITY`; do not synthesize a secondary mismatch from invalid operands.

**Question 15.** C09 should be **UNSUPPORTED_VERSION**, because the reader does not know V3's contract. Even if the payload resembles V2 today, the reader has no authority to declare V3 valid or invalid under V2 rules. Isolate/quarantine it, clarify the contract, or upgrade the reader.

**Question 16.** No. C10 failed parsing, so no reliable nested structure exists. The error is **PARSE_ERROR**, and field rules are **NOT_EVALUATED**. Do not multiply faults by emitting “missing child” errors after a parse failure.

**Question 17.** **7 raw events are blocked from publishing**: 5 contract FAIL, 1 unsupported, and 1 parse error. This **blocked raw count = 7/10** differs from “5 contract-invalid events.” Do not conflate unsupported versions with proven business failures.

**Question 18.** Not necessarily. A strict V1 reader may reject `schemaVersion` `1.1` or unknown properties even when optional. Only a reader tolerant of `1.x` markers/dispatch and compatible semantics will accept it; verify via runtime testing.

**Question 19.** Outline:

~~~sql
SELECT
    writer_version,
    COUNT(*) FILTER (WHERE primary_outcome='PASS')
      AS pass_count,
    COUNT(*) FILTER (
      WHERE primary_outcome LIKE 'FAIL_%'
    ) AS contract_fail_count
FROM validation_results
GROUP BY writer_version;

SELECT raw.receipt_id
FROM raw_events AS raw
LEFT JOIN validation_results AS v
  ON v.receipt_id=raw.receipt_id
WHERE v.receipt_id IS NULL;
~~~

Both queries use **hypothetical table names** `validation_results/raw_events`; in the demo environment these map to `dq_contract_results/dq_contract_raw`. The second query is vital to detect raw receipts dropped from evaluation coverage when a JOIN or cast silently omits rows.

**Question 20.** Starting from a V1 seed with `qty=2 × price=50000 = 100000`, mutate `amountVnd` to JSON number **99999** (preserving numeric type), expecting **FAIL_TOTAL_MISMATCH** with a **1 VND** discrepancy. The golden test must assert the rule code and path, not merely “rejected.”

**Question 21.** Construct a semantically paired fixture: V1 `customerId=C100, amountVnd=150000`; V2 `customer.id=C100, money.amount=150000, currency=VND`. After canonicalization, compare `customer_id, order_id, amount_vnd, currency_code, status, event_at`, and item count; pass only when all essential canonical fields match.

**Question 22.** **Halt canary expansion** immediately and investigate the canonical mismatches; roll back or quarantine V2 according to impact. 100% JSON parsing only proves syntax validity—not that amounts or statuses map accurately. Inspect by source, tenant, version, and snapshot, and verify whether downstream side effects occurred.

**Question 23.** If accuracy against reference truth is a required rule, **no** FINAL PASS can be granted solely from schema checks. During a master outage, the accuracy rule is **UNKNOWN**, and the publication gate must hold the record or require explicit risk acceptance per policy. Do not label it `FAIL_REFERENCE_MISSING` when the reference source was unreachable.

**Question 24.** Examples: (1) R1 strict with W1.1; (2) R1 tolerant with W1.1; (3) R1.1 reading historical W1; (4) R1.1 reading W1.1; (5) R1-only receiving W2; (6) R2-only receiving W1; (7) R-multi reading all three; (8) any reader encountering unknown V3. Each pair must specify expected `PASSED/REJECTED`.

**Question 25.** No. Historical V1 records are validated against the **V1 contract** (or via an R-multi adapter); V2's required `customer` object cannot retroactively declare V1 missing unless a dedicated revalidation/migration policy is defined.

**Question 26.** No. Two representations of the same business event require a single idempotency scope and **one business side effect**. Two raw deliveries and two schema validations may be logged, but logical order counts must follow business identity, version, and source authority—never double-counted.

**Question 27.** Suggested fields: `receipt_id, source_system, tenant_id, source_event_id, source_partition, source_offset, raw_payload_hash, raw_writer_schema_version, schema_registry_id, reader_policy_version, normalization_version, validation_run_id, evaluated_at, business_event_at, reference_snapshot_id, status, reason_code, json_path, canonical_version, publication_generation, supersedes_version, approval, downstream_ack`.

**Question 28.** `FAIL`: a rule actually ran on input satisfying preconditions and observed a violation. `UNKNOWN`: insufficient external evidence or runtime/registry outage prevented evaluation. `NOT_EVALUATED`: a child rule did not execute because the parent failed parsing, shape, or dependency preconditions. Neither `UNKNOWN` nor `NOT_EVALUATED` may enter the pass numerator.

**Question 29.** Examples: oversized raw bytes; arrays with millions of elements; extreme nesting depth; numbers with excessive digits/exponents; long strings / Unicode edge cases; duplicate object keys; malformed escapes/encodings; parser timeouts; retry storms overwhelming quarantine. Each test requires an expected **LIMIT_EXCEEDED/ERROR CLASS** and resource budget, never a silent PASS.

**Question 30.** If any required compatibility-matrix row shifts from PASS to an unapproved rejection, any canonical business value diverges, any required test is `NOT_RUN`/`UNKNOWN`, or a regression mutation rule FAIL goes uncaught, **block the merge/deploy**. Log the consumer, writer version, schema hash, fixture, and reason. Rollout resumes only once compatibility contracts are repaired/approved and full verification evidence passes.


## 26. Common Pitfalls

| Pitfall | Why it is dangerous | Control |
|---|---|---|
| Parser succeeds means data PASSES | Wrong types, nulls, domain bugs, and sum mismatches slip through | Combine schema + business rules |
| Applying the latest schema to all raw data | Historical V1 gets rejected or V3 gets coerced to V2 | Version dispatch + historical fixtures |
| Testing only new writer with new reader | Un-upgraded consumers break | Full writer–reader matrix |
| Making a newly added optional field required in new reader | Old writers lacking the field fail | Backward compatibility tests |
| Assuming additive fields are always safe | Strict parsers/DTOs may reject extra fields | Consumer runtime tests |
| Widening enums without testing exhaustive switches | Old consumers crash or hit unsafe defaults | Enum compatibility assertions |
| Changing `amount` from VND to thousands of VND while keeping number type | Monetary error passes schema checks | Golden semantic values + unit policy |
| Coercing JSON string `"2"` to number `2` | Hides producer regressions | Type gate, versioned normalization |
| Summing totals when qty/price are invalid | False TOTAL_MISMATCH or query exceptions | Rule dependency tracking |
| Treating empty arrays as ALL PASS | Vacuous truth bug | minItems / non-empty guards |
| Conflating JSON missing with JSON null | Wrong reason codes and completeness metrics | Distinct property-presence + type checks |
| Casting raw to JSONB before checking duplicate keys | Parser silently discards duplicate evidence | Raw-preserving strict parser |
| Using `DISTINCT eventId` and erasing mutants/collisions | Loses raw evidence and distorts denominators | Separate raw receipt vs logical event grain |
| Using `WHEN OTHERS` and labeling everything syntax error | Masks DB/service/resource outages | Classify SQLSTATE / exception types |
| Not asserting reason code and JSON path | Always-failing validators pass negative suites | Positive + negative + exact outcomes |
| Testing only new fixtures | Historical replay regressions go unseen | Golden legacy-version corpus |
| Returning PASS when registry is offline | Unverified schema admitted downstream | UNKNOWN / quarantine |
| Hiding unsupported versions from dashboards | Artificially inflates contract pass rate | Track coverage + unsupported metrics |
| Reporting `6/12` instead of `6/14` | Masks unvalidated/unpublished arrivals | Report both conditional and end-to-end denominators |
| Dual-writing V1/V2 causing double side effects | Duplicate orders/payments | Idempotency + shadow sink isolation |
| Dropping old columns/readers right after canary | Breaks rollback and historical replay | Expand-migrate-contract |
| Leaving input size/depth unbounded | CPU/memory exhaustion | Parser budgets and isolation |
| Logging raw PII verbatim in findings | Data-leak exposure | Log safe reason/path/hash with ACLs |
| Overwriting historical verdicts after rule changes | Old reports become unreproducible | Versioned evaluations/restatements |
| Ignoring `NOT_RUN` test counts | Creates falsely green test suites | Required evidence coverage gate |

## 27. Implementation Checklist for Structural & Schema-Evolution Testing

- [ ] Identify **producer, consumer, source, tenant, and business entity grain**.
- [ ] Record both **raw writer version** and **reader/validator policy version**.
- [ ] Maintain a versioned **schema registry or contract manifest**; never pick latest blindly.
- [ ] Classify clearly into **PARSE_ERROR, ROOT_INVALID, UNSUPPORTED_VERSION, CONTRACT_FAIL, UNKNOWN, NOT_EVALUATED, and PASS**.
- [ ] Preserve raw payloads/hashes and source offsets to reproduce failed records.
- [ ] Distinguish **required, optional, nullable, missing, JSON null, and SQL NULL**.
- [ ] Validate **nested object/array shapes** before child rules and numeric casts.
- [ ] Validate array cardinality, element types, enums, ranges, and timezone-aware timestamps.
- [ ] Maintain positive fixtures covering **all supported versions**.
- [ ] Maintain negative fixtures for syntax, wrong types, missing fields, nulls, empty arrays, out-of-range values, and invalid enums.
- [ ] Include boundary tests for `qty=0`, `unitPrice=0`, decimals, numeric limits, and timezones.
- [ ] Run mutation, property-based, and metamorphic tests with shrinkable regression fixtures.
- [ ] Enforce business cross-field checks tied to the right **formula/currency/rounding version**.
- [ ] Do not emit total mismatches when **preconditions fail**; record `NOT_EVALUATED`.
- [ ] Test duplicate raw object keys using a strict parser.
- [ ] Test duplicate event IDs, idempotent redeliveries, and correction versions.
- [ ] Run an **old/new writer × old/new reader** matrix covering strict and tolerant configurations.
- [ ] Maintain consumer-driven tests for runtime DTOs, schema projections, config, and enums.
- [ ] Maintain canonical equivalence tests for **amount, currency, status, identity, and event time**.
- [ ] Include tests for **historical replay**, backfill, and snapshot/version selection.
- [ ] Test DB/CSV/Avro/Protobuf/Parquet schema evolution if used by the system.
- [ ] Track validation coverage and run status; **never count NOT_RUN/UNKNOWN as PASS**.
- [ ] Report KPIs for raw parse rate, supported-version share, conditional contract pass, and end-to-end readiness.
- [ ] Stratify KPIs by **writer version, producer, tenant, business date, and cohort**.
- [ ] Enforce byte-size, nesting-depth, node/element, numeric-digit, and timeout budgets against resource exhaustion.
- [ ] Maintain quarantine/retry paths for malformed, unsupported, and reference-outage records.
- [ ] Follow an **expand → dual-read → shadow → canary → rollback → retire old** rollout plan.
- [ ] Guard dual-writes with idempotency so business side effects are never duplicated.
- [ ] Keep a unified rollback plan covering storage schemas, code, queued events, and downstream consumers.
- [ ] Record audit trails: schema hash, raw hash, policy version, golden case ID, and result.
- [ ] Maintain source reference/as-of contracts to separate schema correctness from accuracy.
- [ ] Require review/approval for breaking or semantic changes.
- [ ] Never mutate or delete historical evaluations without versioning.
- [ ] Declare quality PASS only once **required rule coverage is complete** under policy.

## 28. Key Takeaways

- **Parseable data is not automatically valid data.** Structure, type, domain, cross-field arithmetic, and reference checks are distinct validation layers.
- **Schema versions are contracts between writers and readers.** Renames, nesting changes, type changes, enum extensions, and semantic shifts can be breaking even when JSON remains syntactically valid.
- **Adding only an optional field in V1.1** is compatible only if readers tolerate the version marker and unknown fields; never assume safety across all runtimes.
- **Moving from `amountVnd`/`items` in V1 to `money`/`lines` in V2** requires version dispatch and adapters; never force V1 data through a V2 schema.
- **Positive + negative + boundary + mutation + historical replay** tests are all necessary; one-sided testing misses either false rejections or silent acceptance.
- **Golden assertions must verify reason codes, paths, and canonical values**, not merely whether an exception occurred.
- **Correct shape does not prove accuracy**; monetary figures and identifiers still need trusted as-of reference/ledger verification.
- **When child rules lack preconditions, conclude `NOT_EVALUATED`**—neither fabricating a secondary mismatch nor counting it as PASS.
- In the running dataset there are **14 raw arrivals, 13 parseable, 12 supported, 6 PASS, 6 contract FAIL, 1 unsupported, and 1 parse error**.
- **6/12 = 50%** is conditional contract pass; **6/14 ≈ 42.86%** is raw end-to-end readiness. Denominators are part of the KPI definition.
- **Canonicalization must preserve currency units, event times, identities, statuses, and source versions**; semantic bugs can be far costlier than parser errors.
- **Canaries, shadow diffs, idempotency, and rollbacks** protect data integrity when producers and consumers roll out out of lockstep.
- **Unknown versions, registry outages, parser limits, and missing references** must never silently become PASS.
- **STEP 4 completes technical content; domain Content QA runs in a dedicated review step**—described test fixtures must not be treated as proof that code was executed during authoring.

Within **DATA_QUALITY**, testing structural errors and data schema versioning protects **business meaning across the entire schema lifecycle**, rather than merely diffing two lists of field names. When pipelines preserve raw evidence, route by writer version, check every rule layer, report coverage transparently, verify canonical semantics, and roll out via consumer matrices with rollback readiness, organizations preserve **completeness, validity, accuracy, consistency, uniqueness, and timeliness** even as data and applications evolve.