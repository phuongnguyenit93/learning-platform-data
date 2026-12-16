# Handling New Fields, Unrecognized Fields, and Multiple Versions

A pipeline receives nested JSON orders. Yesterday, every item had an integer `quantity` field. Today, a producer adds `customer.contact.email`, another event arrives with an undeclared `customer.contact.national_id`, and the next version permits `quantity="1.50"` paired with `unit_code="KG"`. If the pipeline **rejects every new field**, compatible changes needlessly halt processing. If it **silently ignores every unknown field**, a typo like `quanlity` can drop quantities, a sensitive field can be published unlawfully, or a value with the wrong unit can be summed into revenue.

The lesson **"Handling New Fields, Unrecognized Fields, and Multiple Versions"** belongs to the **Hierarchical Data** chapter of the **DATA_QUALITY** module. The module evaluates data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking format alone; learners practice data profiling, rule and metric design, anomaly detection, error-record handling, pipeline monitoring, and controls using **SQL/Java**.

This lesson focuses on **nested JSON/objects and arrays of objects**. Equivalent principles apply to Avro, Protobuf, XML, or Parquet, though each format defines its own schema evolution, encoding, and compatibility rules. The content centers on **versioned data contracts, unrecognized-field policies, canonical transformation, and audit evidence**.

> **Principle:** **Never treat "new field = error" by default, and never assume "unknown field = safe to drop."** First identify the **contract version, full path, type, semantics, security classification, and consumers**; then decide whether to **accept, retain as evidence, review, or quarantine**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **newly approved fields**, **unrecognized fields**, **missing required fields**, **present-but-NULL fields**, and **right-name fields with the wrong type or wrong semantics**.
2. Navigate nested structures via paths such as `$.customer.contact.email` and `$.items[*].quantity`; never confuse a full path with its leaf field name.
3. Manage **v1/v2/v3 schemas** concurrently within a single batch using **source-verified versions** instead of guessing versions from present fields.
4. Assess **backward/forward compatibility** and support/deprecation windows per reader and consumer.
5. Apply `STRICT / PRESERVE_AND_REVIEW / APPROVED_EXTENSION` policies according to **risk**, preventing overlooked typos or PII leaks.
6. Specify constraints on **arrays, objects, optional/nullable semantics, numeric precision, enums, business keys, and units**.
7. Build a **canonical representation** carrying provenance to compare multi-version records under one unified business contract.
8. Use **PostgreSQL 15+** to register schemas, inventory nested paths, uncover unregistered fields, check required/type rules, and reconcile monetary totals.
9. Use **Java 17+** to validate versioned objects/arrays, emit reason codes, and convert quantities with `BigDecimal`.
10. Design checkpoints, metrics, release/rollback/replay procedures, and exercises for catching multi-version defects.

## 2. Vocabulary: Commonly Conflated States

| Case | Definition | Example | Right response |
|---|---|---|---|
| **New approved field** | New field declared in a valid schema version | v2 adds `$.customer.contact.email` | Validate type, nullability, purpose |
| **Unknown field** | Path present in payload yet absent from the **record's selected schema** | v2 contains `$.customer.contact.national_id` | Record path, assess risk, never expose value |
| **Missing required field** | Contract requires field yet key is absent | `items[*].quantity` is misspelled | QUARANTINE; never auto-fill 0 |
| **Explicit JSON null** | Key exists with value `null` | `"email": null` | Check against `nullable`; distinct from missing |
| **Type mismatch** | Key matches yet JSON type differs | v1 `"quantity":"2"` instead of number | BLOCK or apply approved adapter |
| **Semantic mismatch** | Type matches yet meaning changes | `quantity` shifts from pieces to kg | Semantic version, unit, and rule |
| **Unknown schema version** | Producer declares unregistered/invalid version | `order-v99` | Never guess fallback; quarantine |
| **Unknown enum value** | Known path, value outside active taxonomy | `status="WAITING_FUNDS"` | Check enum/reference, not an unknown field |
| **Duplicate field name** | Raw object repeats a key or has ambiguous casing | Two `quantity` keys in one JSON object | Detect in raw parser, do not trust normalized JSONB |
| **Unknown nested branch** | Entire object subtree is unregistered | `$.customer.biometric` | Quarantine/review entire branch; never auto-publish |

An unrecognized field **does not automatically prove the field is invalid in business terms**. Yet without an established contract, the data **lacks sufficient evidence for automated use**. Separate **shape evaluation**, **data risk**, and **publication authorization**.

### 2.1. Missing Differs From Null, Zero, and Default

```json
{"quantity": 0}
```

differs from:

```json
{"quantity": null}
```

and differs from:

```json
{"sku": "P1"}
```

In the last case, **`quantity` is absent**. Applying `COALESCE(quantity,0)` turns a missing-quantity error into a bogus zero-revenue line. Apply defaults only when the contract **explicitly permits and defines the meaning** of the filled value. For required fields, track `missing_count` and `explicit_null_count` separately.

## 3. Running Example: Three Coexisting Versions

Suppose source `ORDER_API` emits 5 order events in batch `B1`. **Grain:** one order event, each containing an array of line items. Examples use VND minor units as **integers**; the illustrative formula is `total_minor = Σ(quantity × unit_price_minor − discount_minor)`, **excluding taxes, fees, refunds, or complex rounding**.

### 3.1. Schema v1 — Integer Piece Quantities

```json
{
  "event_id": "E101",
  "customer": {
    "id": "C101",
    "name": "An"
  },
  "items": [
    {
      "sku": "P01",
      "quantity": 2,
      "unit_price_minor": 50000
    }
  ],
  "total_minor": 100000,
  "currency_code": "VND"
}
```

**Contract `order-v1`:** `quantity` is a positive integer counting **pieces**, mapped to `unit_code="EA"`; `discount_minor` did not exist yet, so **defaulting to 0 is an approved v1 contract decision**, not a license to backfill arbitrary missing fields.

### 3.2. Schema v2 — Adding Contact, Promotion, and Discount

```json
{
  "event_id": "E102",
  "customer": {
    "id": "C102",
    "name": "Bình",
    "contact": {
      "email": "example@example.invalid"
    }
  },
  "items": [
    {
      "sku": "P02",
      "quantity": 2,
      "unit_price_minor": 65000,
      "discount_minor": 10000
    }
  ],
  "promotion": {
    "code": "WELCOME"
  },
  "total_minor": 120000,
  "currency_code": "VND"
}
```

**Contract `order-v2`** adds optional paths `$.customer.contact`, `$.customer.contact.email`, `$.promotion`, `$.promotion.code`, and `$.items[*].discount_minor`. Correct calculation in the example:

\[
2\times65{,}000-10{,}000=120{,}000.
\]

Adding a field **does not imply authorization to use or publish all values in it**: email is personal data requiring data classification, access, and retention policies.

### 3.3. Schema v3 — Changing Quantity Representation and Unit

```json
{
  "event_id": "E103",
  "customer": {"id": "C103"},
  "items": [
    {
      "sku": "P03",
      "quantity": "1.50",
      "unit_code": "KG",
      "unit_price_minor": 80000,
      "discount_minor": 0
    }
  ],
  "total_minor": 120000,
  "currency_code": "VND"
}
```

In **`order-v3`**, `quantity` is a **decimal string constrained to at most three decimal places**, paired with a required `unit_code`. `unit_price_minor` means **price per unit_code**, here 80,000 VND **per kg**.

\[
1.50\ \mathrm{KG}\times80{,}000\
\mathrm{VND/KG}=120{,}000\ \mathrm{VND}.
\]

This is both a **structural and semantic change**. Truncating `"1.50"` to integer `1` understates the amount by 40,000. Never fix this with `CAST(quantity AS INT)` or assume every record after a deployment timestamp is v3.

### 3.4. Two Intentional Error Records

**E104** declares v2, yet one line misses required `quantity` due to typo `quanlity`, and contact carries an unregistered `national_id`:

```json
{
  "event_id": "E104",
  "customer": {
    "id": "C104",
    "contact": {
      "national_id": "REDACTED-EXAMPLE"
    }
  },
  "items": [
    {
      "sku": "P04",
      "quanlity": 1,
      "unit_price_minor": 50000
    }
  ],
  "total_minor": 50000,
  "currency_code": "VND"
}
```

**E105** shares v1's payload shape, yet its envelope declares `order-v99`—an **unregistered** version. Relying on shape alone to fall back to v1 is dangerous: v99 could alter monetary semantics, units, enums, or privacy.

Expected results for the exercise:

| Event | Envelope version | Status | Primary reason |
|---|---|---|---|
| E101 | order-v1 | ACCEPTED | Normalized 2 EA |
| E102 | order-v2 | ACCEPTED | Discount valid, new fields registered |
| E103 | order-v3 | ACCEPTED | 1.50 KG processed accurately |
| E104 | order-v2 | QUARANTINED | Missing required quantity, unknown paths, and PII risk |
| E105 | order-v99 | QUARANTINED | UNKNOWN_SCHEMA_VERSION |

**3 accepted, 2 quarantined**; total `total_minor` of the three accepted events is **100,000 + 120,000 + 120,000 = 340,000 VND**. This is **not** a complete official revenue reconciliation; never roll quarantined orders into accepted totals or erase them from source counts.

## 4. Version Identification: Never Guess From Payload Content

The version should live in **source-verified envelope/metadata**, for example:

```text
tenant_id = T1
source_system = ORDER_API
event_id = E103
schema_id = order-v3
semantic_version = order-quantity-unit-v3
source_snapshot_id = source-B1-v1
event_at = 2026-12-10T08:03:00Z
raw_payload_hash = sha256-of-original-bytes
producer_build = checkout-2026-12-10-01
```

Never determine version via heuristics:

```text
if payload.items[0].quantity is string:
    assume v3
else:
    assume v1
```

Heuristics mask bugs: a v2 producer sending a bad string or a v3 event with an empty array will be misclassified as another version. Proper workflow:

1. Authenticate source, tenant, envelope, and schema ID.
2. Look up the approved **version registry**.
3. Verify version eligibility for the source, effective period, and deprecation policy.
4. Parse/validate **using that exact version's validator**.
5. Transform into the canonical model via a tested adapter.
6. Record `source_version, adapter_version, rule_version, provenance` in output.

### 4.1. Schema Version Differs From Semantic Version

A release adding `promotion.code` while keeping existing field meanings unchanged alters **schema without changing core semantics**. `order-v3` converts piece counts into unitized quantities: **both schema and semantics change**. Therefore track:

- `schema_version`: path, type, requiredness, nullability, structure.
- `semantic_version`: units, business meaning, formulas, reference domains, and effective periods.
- `adapter_version`: transformation logic to canonical form.
- `rule_version`: validity criteria and quality gates.

**A schema can parse cleanly while a semantic adapter is wrong.** Never treat a schema match as proof of business accuracy.

## 5. Field Paths in Hierarchical Trees

The name `id` appears in `$.customer.id` and may also appear in `$.items[*].id`: those are **two distinct paths**. Registries should key on **full paths**, not merely leaf names.

| Path | Data level | Type v1 | Type v2 | Type v3 |
|---|---|---|---|---|
| `$.event_id` | Root | string, required | Same | Same |
| `$.customer` | Root object | object, required | Same | Same |
| `$.customer.id` | Customer | string, required | Same | Same |
| `$.customer.name` | Customer | string, optional | Same | Same |
| `$.customer.contact` | Nested object | Absent | object, optional | Same |
| `$.customer.contact.email` | Nested scalar | Absent | string, optional | Same |
| `$.items` | Root collection | array, required | Same | Same |
| `$.items[*].sku` | Array element | string, required | Same | Same |
| `$.items[*].quantity` | Array element | number, integer | number, integer | string, decimal |
| `$.items[*].unit_code` | Array element | Absent; implicit EA per contract | Absent; implicit EA | string, required |
| `$.items[*].unit_price_minor` | Array element | number, integer | Same | Same |
| `$.items[*].discount_minor` | Array element | Absent; default 0 | number, optional | number, optional |
| `$.promotion` | Root object | Absent | object, optional | Same |
| `$.promotion.code` | Promotion | Absent | string, optional | Same |
| `$.total_minor` | Root | number, integer | Same | Same |
| `$.currency_code` | Root | string, required | Same | Same |

The `[*]` notation is a **per-element schema path**; it does not permit collapsing all elements into one record. During validation, preserve **array index or line ID**, e.g., `items[2].quantity`, to pinpoint errors accurately.

### 5.1. Empty Arrays and NULL Elements

`"items":[]` has valid array type, yet if the contract requires orders to have at least one line item it still raises **INVALID_EMPTY_ITEMS**. `"items":[null]` is a valid array yet provides no line object on which to check `sku/quantity`.

Therefore:

- Verify `items` is **present**.
- Verify JSON type is **array**.
- Verify element count falls within allowed bounds, e.g., at least 1.
- Verify **each** element is an object.
- Verify required paths and types inside **every** element.
- Check `sku/line_id` uniqueness only if required by business rules; never assume duplicate SKUs are errors when lines differ by promotion or warehouse.

### 5.2. Dynamic Keys Require a Distinct Contract

An `attributes` map with flexible keys might use a **namespaced pattern** like `x_vendor_*`, yet still requires:

- naming rules, length bounds, and max field count caps;
- allowed value types and JSON depth/size caps;
- data classification and access rules;
- schema ID and producer owner;
- extension expiration and versioning;
- prohibitions against overriding reserved fields like `event_id` or `currency_code`.

**"Open map" never means every nested key flows straight into fact tables or APIs.**

## 6. Policies for Handling Unrecognized Fields

| Policy | When to use | Pros | Risks/conditions |
|---|---|---|---|
| **STRICT_REJECT** | Money transactions, PII, identifiers, low-churn systems | Catches contract violations early | Can block harmless new-field rollouts |
| **PRESERVE_AND_REVIEW** | Need continuous ingestion while holding usage | Zero raw loss, review queue maintained | Must restrict access and block unknown outputs |
| **APPROVED_EXTENSION** | Approved extension namespace/subschema | Enables controlled extensibility | Needs type, length, PII, and consumer policies |
| **IGNORE_FOR_PROJECTION** | Reader uses fixed old fields with verified compatibility | Non-disruptive to readers | Must still **emit metrics, store raw, and screen risks** |
| **QUARANTINE_RECORD** | Unknown touches keys, money, required fields, or sensitive risks | Protects downstream | Needs SLAs and owners to avoid backlog buildup |

Never treat `additionalProperties: true` as a blank check to pass new fields to consumers. For external sources or multi-tenant APIs, the **safe default** is: retain raw in a restricted zone, **do not map unapproved fields into canonical/output**, and classify by risk level.

### 6.1. Never Silently Drop Unknown Fields

If a producer sends `quanlity` instead of `quantity`, a parser that ignores unknown fields and fills `quantity=0` turns an error record into a bogus zero-amount or miscounted order. Check **both sides**:

- `UNKNOWN_PATH: $.items[*].quanlity`.
- `MISSING_REQUIRED: $.items[*].quantity`.

A new field like `contact.national_id` may also carry personal data. Logs should record **path, version, count, reason, hash/reference**—never print unvetted values directly.

### 6.2. Four Distinct Decisions

1. **Accept ingress:** store raw bytes for traceability?
2. **Accept schema:** recognized/compatible with declared version?
3. **Accept canonical transformation:** sufficient type/unit/semantic evidence to normalize?
4. **Publish/use:** consumer authorized for those specific fields under policy?

**Storing raw** unrecognized records does not equal **accepted into fact**, and **accepted into fact** does not automatically authorize exposing arbitrary fields.

## 7. Writer–Reader Compatibility Matrix

In this document:

- **Backward compatibility:** newer readers can read older writers' data.
- **Forward compatibility:** older readers can read newer writers' data.
- **Full compatibility:** both directions within a defined contract scope.

| Change | Can old reader read new writer? | Can new reader read old writer? | Notes |
|---|---|---|---|
| Add optional scalar | Possibly, if reader ignores unknown fields | Usually yes | Audit data exposure |
| Add required field to new schema | Not guaranteed | May require default/migration | Old writer omits field |
| Remove required field | Usually breaking | Usually breaking without default | Never fabricate data |
| Change `quantity` number→string | Not guaranteed | Not guaranteed | Versioned adapter needed |
| Change integer→decimal + unit | Semantically breaking | Must normalize unit properly | Never coerce silently |
| Add enum value | Depends on reader's unknown-enum policy | Possibly | Never map unknown values arbitrarily |
| Change `customer.id` to object | Breaks nested path | Versioned adapter needed | Check beyond top-level |
| Add `contact.email` | May be compatible | May be compatible | PII/security gate required |
| Change grain item→order | System-wide breaking change | No automatic compatibility | Rebuild metrics and keys |

**Compatibility is a property of a specific producer/consumer pair, not a static badge on the dataset.** A strict unknown-field-rejecting reader behaves differently from a tolerant fixed-projection reader.

### 7.1. Multi-Version Coexistence Windows

Never force every component to upgrade simultaneously:

```text
              Producer v1 ──────────────┐
              Producer v2 ──────────────┼──► Version router
              Producer v3 ──────────────┘       │
                                                ├── validator v1
                                                ├── validator v2
                                                └── validator v3
                                                       │
                                                       ▼
                                           Canonical order vC1
                                                       │
                                           Field-level provenance
                                                       │
                                               Consumer policies
```

One batch can hold **v1, v2, and v3 simultaneously** if supported by contract; each record must be checked under its own version. Never apply the "latest" schema across an entire batch and flag v1 records for missing v3 fields.

### 7.2. Deprecation Does Not Mean Disabling Historical Reads

When v1 stops receiving **new** producer traffic, replaying older v1 events may still require the v1 validator. Distinguish:

- `accept_new_event_until`: cutoff for newly generated events.
- `historical_read_supported_until`: historical read/replay window.
- `effective_from/to`: semantic applicability window.
- `producer_approval` and `consumer_migration_status`.

Never delete the v1 validator before retention, audit, and historical replay requirements expire.

## 8. Semantics and Accuracy When Normalizing Across Versions

A canonical model may look like:

```text
CanonicalOrder {
  tenant_id, source_system, event_id
  source_schema_version
  source_semantic_version
  canonical_schema_version
  event_at, customer_id
  currency_code
  lines: [
    {sku, quantity_decimal, unit_code,
     unit_price_minor_per_unit, discount_minor,
     line_amount_minor}
  ]
  total_minor
  normalization_rule_version
  input_hash, provenance_refs
}
```

**Normalization examples:**

| Event | Version | Raw quantity | Canonical unit | Line amount |
|---|---|---|---|---:|
| E101 | v1 | `2` (number) | EA | 100,000 |
| E102 | v2 | `2` (number) | EA | 120,000 |
| E103 | v3 | `"1.50"` (string) | KG | 120,000 |

Never **sum 2 EA and 1.50 KG** into one total quantity. You can sum **line amounts** if all three share VND, monetary semantics, tax/discount policy, and verified sources. For quantities, group by **unit_code, sku, and metric definition** or convert via authoritative reference tables.

### 8.1. Verifying Exact Money Without Hidden Rounding

For minor-unit money, use `NUMERIC`/`BigDecimal`. If `1.25 KG × 1,999 VND/KG = 2,498.75 VND`, an **approved rounding rule** is required before storing an integer minor amount. Never truncate to 2,498 or round to 2,499 without explicit policy.

In this lesson's examples, every calculation yields **exact integer minor units**, permitting exact equality checks. When taxes, refunds, or allocated discounts enter the picture, line totals hold only if the full business contract specifies them.

### 8.2. Provenance for Critical Fields

A canonical field such as `quantity_decimal` should trace back to:

```text
input_path       = $.items[0].quantity
source_version   = order-v3
input_json_type  = string
raw_value_ref    = restricted-raw-event-E103
normalizer       = quantity-decimal-v3
unit_source_path = $.items[0].unit_code
semantic_unit    = KG
output_field     = canonical.lines[0].quantity_decimal
```

Keep sensitive values out of logs. Under security policy, log **references/hashes/masked tokens** for sensitive inputs and enforce role-based access to evidence.

## 9. Checkpoint 1 — Raw Ingress and Version Verification

At the ingestion boundary, check:

1. **Source and tenant:** authenticate producer/namespace rather than blindly trusting self-declared headers.
2. **Event ID and payload hash:** deduplicate identical-ID/identical-hash retries; flag same-ID differing payloads as conflicts.
3. **Source snapshot/manifest:** expected unique events, partitions, event windows, watermarks, finalization state.
4. **Version claim:** schema ID exists in the approved registry and is active for that event/producer.
5. **Raw integrity:** size, encoding, compliant JSON parsing, and byte checksums.
6. **Depth/size guards:** cap nesting depth, string length, array sizes, and object sizes.
7. **Duplicate JSON object keys:** detect at the raw parser before creating JSONB.
8. **Access/security:** confirm files land in the appropriately restricted zone.
9. **Traceability:** record `event_id, schema_version, raw_ref, hash, producer_build`.

**Never infer version from field counts or file order.** When version is unrecognized, emit `UNKNOWN_SCHEMA_VERSION` and hold raw in restricted storage per policy; never normalize using an approximate version.

### 9.1. JSONB Does Not Replace Raw Bytes

PostgreSQL `jsonb` canonicalizes representations, dropping lexical traits of raw JSON and potentially erasing **duplicate object keys**. If a source transmits:

```json
{"quantity": 1, "quantity": 100}
```

a parser or JSONB typically retains only one value. You cannot reliably catch duplicate-key anomalies by calling `jsonb_object_keys` **after parsing**. Check at the raw parser/ingress layer, store immutable raw bytes (or object ref + checksum), and record the finding prior to normalization.

## 10. Checkpoint 2 — Version- and Path-Aware Validator

Per-record check flow:

```text
Envelope+raw
   │
   ├── verify schema version / effective time
   ├── choose version-specific descriptor
   ├── type-check root object
   ├── traverse object/arrays with bounded depth
   │      ├── required vs missing
   │      ├── explicit null vs nullable
   │      ├── registered vs unknown path
   │      └── JSON type / numeric domain
   ├── enforce cross-field and semantic invariants
   ├── check reference/PII/security policy
   ├── normalize to canonical with field provenance
   └── ACCEPTED / QUARANTINED / REVIEW with reason codes
```

### 10.1. Required Fields Must Be Checked Under the Proper Parent

`$.customer.id` is required when `customer` is present and an object; if `customer=null` and you only traverse children, a validator might miss the absent `id`. Therefore:

- Verify `customer` is a **non-null** object.
- Only then traverse `customer.id`.
- For `items[*]`, verify **every element is an object** before running required-field rules.
- If `items` is empty, run minItems checks separately because no elements exist to fail item field rules.

### 10.2. Unknown Fields Need Not Mark an Entire Subtree Unknown

If `$.customer.contact` is registered in v2 and `$.customer.contact.national_id` arrives inside it, **the parent path is valid while the child path is unrecognized**. Emit `UNKNOWN_PATH: $.customer.contact.national_id` rather than flagging all of `customer` as unknown.

If **`customer.contact` itself is unregistered** in v1, emit one `UNKNOWN_SUBTREE_ROOT` without walking deeply to harvest unapproved values. Log **key count/depth and reference** to avoid unnecessary PII logging.

### 10.3. Cross-Field Rules Must Be Version-Scoped

Examples:

- v1/v2: positive integer quantity, implicit EA unit per contract.
- v2/v3: `discount_minor` optional; if **missing**, an **approved** default of 0 may apply.
- v3: decimal string `quantity`; required `unit_code` within active taxonomy.
- All versions: `total_minor` must reconcile with line sums per business rules; currency/sku/event ID must pass reference checks.
- Never equate `discount_minor=null` with missing unless the contract explicitly enables nullability.

Rules must log `schema_version, semantic_version, rule_version, effective_at` to reproduce historical outcomes.

## 11. Checkpoint 3 — Consumer-Driven Outputs, Not Raw Source Echoing

A consumer counting **order volume** does not need `customer.contact.email`. Yet running `SELECT *` from JSONB into an API can leak **email or national_id** even when the consumer "never meant to read it."

Publish-time checks:

- Adapters emit only **explicitly allowlisted canonical fields**.
- Data usage is authorized by tenant, purpose, and classification.
- Unknown/unsafe paths **never enter output** under automatic aliasing.
- Accepted→fact reconciles at **event/line grain**.
- Amounts, currencies, and quantities match units; no line duplication from joining nested arrays.
- Source schema/semantic/canonical versions and publication version are recorded.
- Consumers approved any schema, projection, or deprecation updates.
- Lineage/audit trails support replay and restatement when bugs surface later.

**Successful ingestion does not equal authorized publication.**

## 12. PostgreSQL 15+: Versioned Contracts and Raw Events

The examples below target **PostgreSQL 15+**. They illustrate path/JSON-type validation and metrics; production requires raw-byte storage, access controls, detailed enum/decimal checks, concurrency control, approvals, source identity verification, and regression tests.

### 12.1. Manifest and Raw Table

```sql
CREATE TABLE dq_hier_batch_manifest (
    batch_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    expected_unique_events BIGINT,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    CHECK (
        expected_unique_events IS NULL
        OR expected_unique_events >= 0
    )
);

CREATE TABLE dq_hier_raw_event (
    batch_id TEXT NOT NULL
        REFERENCES dq_hier_batch_manifest(batch_id),
    event_id TEXT NOT NULL,
    declared_version TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL,
    raw_sha256 TEXT NOT NULL,
    raw_ref TEXT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    CHECK (jsonb_typeof(payload) = 'object'),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(raw_sha256) <> ''),
    CHECK (BTRIM(raw_ref) <> '')
);
```

This raw table retains **one event ID after safe deduplication**. The underlying raw delivery log must preserve retries and confirm **matching event ID + hash** prior to insertion; never mask differing payloads behind `ON CONFLICT DO NOTHING`.

### 12.2. Schema Registry and Field Paths

```sql
CREATE TABLE dq_hier_schema_version (
    schema_version TEXT PRIMARY KEY,
    semantic_version TEXT NOT NULL,
    approval_status TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_to TIMESTAMPTZ,
    CHECK (
        approval_status IN (
            'APPROVED','DEPRECATED','REVOKED'
        )
    ),
    CHECK (
        effective_to IS NULL OR effective_to > effective_from
    )
);

CREATE TABLE dq_hier_field_rule (
    schema_version TEXT NOT NULL REFERENCES
        dq_hier_schema_version(schema_version),
    field_path TEXT NOT NULL,
    json_type TEXT NOT NULL,
    is_required BOOLEAN NOT NULL,
    is_nullable BOOLEAN NOT NULL,
    data_class TEXT NOT NULL,
    PRIMARY KEY (schema_version,field_path),
    CHECK (json_type IN (
        'string','number','object','array','boolean'
    )),
    CHECK (data_class IN (
        'BUSINESS','PERSONAL','SENSITIVE'
    ))
);
```

**Note:** This registry covers **JSON type/path rules**. It does not enforce decimal precision, enum sets, conditional requiredness, nested array invariants, schema migrations, or semantic validity—those require additional **rule registries/versioned validators**. A schema's `effective_to` does not dictate the cutoff for **reading historical data**.

### 12.3. Coexisting Active Versions

```sql
INSERT INTO dq_hier_schema_version (
    schema_version,semantic_version,approval_status,
    approved_by,effective_from,effective_to
)
VALUES
('order-v1','quantity-each-v1','APPROVED',
 'data-owner','2026-01-01T00:00:00Z',NULL),
('order-v2','quantity-each-v2','APPROVED',
 'data-owner','2026-11-01T00:00:00Z',NULL),
('order-v3','quantity-unit-v3','APPROVED',
 'data-owner','2026-12-01T00:00:00Z',NULL);
```

A batch arriving on Dec 10 may mix v1, v2, and v3 when allowed by **producer/consumer support policies**. Deprecating v1 for new writes uses a **separate support policy** without destroying the ability to read raw v1 for audits or replays.

### 12.4. Registering Shared and Version-Specific Paths

```sql
-- Fields common to all three versions. Quantity is
-- registered separately because v3 changes JSON type and meaning.
INSERT INTO dq_hier_field_rule (
    schema_version,field_path,json_type,
    is_required,is_nullable,data_class
)
SELECT
    v.schema_version,
    f.field_path,
    f.json_type,
    f.is_required,
    f.is_nullable,
    f.data_class
FROM (
    VALUES ('order-v1'),('order-v2'),('order-v3')
) AS v(schema_version)
CROSS JOIN (
    VALUES
      ('$.event_id','string',TRUE,FALSE,'BUSINESS'),
      ('$.customer','object',TRUE,FALSE,'BUSINESS'),
      ('$.customer.id','string',TRUE,FALSE,'BUSINESS'),
      ('$.customer.name','string',FALSE,TRUE,'PERSONAL'),
      ('$.items','array',TRUE,FALSE,'BUSINESS'),
      ('$.items[*].sku','string',TRUE,FALSE,'BUSINESS'),
      ('$.items[*].unit_price_minor','number',
       TRUE,FALSE,'BUSINESS'),
      ('$.total_minor','number',TRUE,FALSE,'BUSINESS'),
      ('$.currency_code','string',TRUE,FALSE,'BUSINESS')
) AS f(
    field_path,json_type,is_required,
    is_nullable,data_class
);

INSERT INTO dq_hier_field_rule VALUES
('order-v1','$.items[*].quantity',
 'number',TRUE,FALSE,'BUSINESS'),
('order-v2','$.items[*].quantity',
 'number',TRUE,FALSE,'BUSINESS'),
('order-v3','$.items[*].quantity',
 'string',TRUE,FALSE,'BUSINESS'),
('order-v3','$.items[*].unit_code',
 'string',TRUE,FALSE,'BUSINESS');

INSERT INTO dq_hier_field_rule VALUES
('order-v2','$.customer.contact',
 'object',FALSE,TRUE,'PERSONAL'),
('order-v2','$.customer.contact.email',
 'string',FALSE,TRUE,'PERSONAL'),
('order-v2','$.promotion',
 'object',FALSE,TRUE,'BUSINESS'),
('order-v2','$.promotion.code',
 'string',FALSE,TRUE,'BUSINESS'),
('order-v2','$.items[*].discount_minor',
 'number',FALSE,FALSE,'BUSINESS'),
('order-v3','$.customer.contact',
 'object',FALSE,TRUE,'PERSONAL'),
('order-v3','$.customer.contact.email',
 'string',FALSE,TRUE,'PERSONAL'),
('order-v3','$.promotion',
 'object',FALSE,TRUE,'BUSINESS'),
('order-v3','$.promotion.code',
 'string',FALSE,TRUE,'BUSINESS'),
('order-v3','$.items[*].discount_minor',
 'number',FALSE,FALSE,'BUSINESS');
```

Registering `$.customer.contact.email` in v2/v3 **does not authorize exposing email**. Field-level access is an independent gate. `discount_minor` is optional yet **non-nullable**: missing is permitted and defaults to 0 under semantic rules; explicit null **is not** treated as default.

## 13. PostgreSQL: Five-Event Test Dataset

```sql
INSERT INTO dq_hier_batch_manifest VALUES (
    'B1','T1','ORDER_API','source-B1-v1',
    5,TRUE,TRUE
);

INSERT INTO dq_hier_raw_event (
    batch_id,event_id,declared_version,event_at,
    payload,raw_sha256,raw_ref
)
VALUES
(
 'B1','E101','order-v1','2026-12-10T08:01:00Z',
 '{
   "event_id":"E101",
   "customer":{"id":"C101","name":"An"},
   "items":[{"sku":"P01","quantity":2,
             "unit_price_minor":50000}],
   "total_minor":100000,"currency_code":"VND"
 }'::JSONB,
 'h101','restricted://raw/B1/E101'
),
(
 'B1','E102','order-v2','2026-12-10T08:02:00Z',
 '{
   "event_id":"E102",
   "customer":{"id":"C102","name":"Binh",
               "contact":{"email":"example@example.invalid"}},
   "items":[{"sku":"P02","quantity":2,
             "unit_price_minor":65000,
             "discount_minor":10000}],
   "promotion":{"code":"WELCOME"},
   "total_minor":120000,"currency_code":"VND"
 }'::JSONB,
 'h102','restricted://raw/B1/E102'
),
(
 'B1','E103','order-v3','2026-12-10T08:03:00Z',
 '{
   "event_id":"E103",
   "customer":{"id":"C103"},
   "items":[{"sku":"P03","quantity":"1.50",
             "unit_code":"KG","unit_price_minor":80000,
             "discount_minor":0}],
   "total_minor":120000,"currency_code":"VND"
 }'::JSONB,
 'h103','restricted://raw/B1/E103'
),
(
 'B1','E104','order-v2','2026-12-10T08:04:00Z',
 '{
   "event_id":"E104",
   "customer":{"id":"C104",
               "contact":{"national_id":"REDACTED-EXAMPLE"}},
   "items":[{"sku":"P04","quanlity":1,
             "unit_price_minor":50000}],
   "total_minor":50000,"currency_code":"VND"
 }'::JSONB,
 'h104','restricted://raw/B1/E104'
),
(
 'B1','E105','order-v99','2026-12-10T08:05:00Z',
 '{
   "event_id":"E105",
   "customer":{"id":"C105"},
   "items":[{"sku":"P05","quantity":1,
             "unit_price_minor":90000}],
   "total_minor":90000,"currency_code":"VND"
 }'::JSONB,
 'h105','restricted://raw/B1/E105'
);
```

Hashes `h101`... and `restricted://raw/...` are **placeholder symbols**, not actual computed SHA-256 digests or real URIs. Production must persist verified raw-byte hashes and secure references rather than treating placeholder strings as evidence.

## 14. SQL: Catching Unknown Schema Versions First

```sql
SELECT
    r.batch_id,
    r.event_id,
    r.declared_version,
    CASE
        WHEN v.schema_version IS NULL
            THEN 'UNKNOWN_SCHEMA_VERSION'
        WHEN v.approval_status <> 'APPROVED'
            THEN 'SCHEMA_NOT_APPROVED'
        WHEN r.event_at < v.effective_from
          OR (
              v.effective_to IS NOT NULL
              AND r.event_at >= v.effective_to
          )
            THEN 'SCHEMA_OUTSIDE_EFFECTIVE_PERIOD'
        ELSE 'VERSION_OK'
    END AS version_gate
FROM dq_hier_raw_event AS r
LEFT JOIN dq_hier_schema_version AS v
  ON v.schema_version = r.declared_version
WHERE r.batch_id = 'B1'
ORDER BY r.event_id;
```

On the sample data: E101–E104 `VERSION_OK`; **E105 → UNKNOWN_SCHEMA_VERSION**.

**Never downgrade E105 to v1 simply because its payload resembles v1.** Without v99's contract, codes, units, or updated meanings remain unknown. If the producer sent the wrong header, obtain an evidenced correction or approval and launch a new run—never silently alter source evidence.

### 14.1. Version Conflicts Are Also Identity Issues

If the same `event_id` arrives in two deliveries claiming `order-v2` and `order-v3` with differing payloads, never pick one arbitrarily. Inspect **source event version, payload hash, producer build, and authoritative corrections**; it may be a payload conflict rather than standard schema evolution.

## 15. SQL: Inventorying Nested Paths and Unregistered Fields

The query below **extracts root paths**, direct keys inside `customer`, `customer.contact`, and every object inside `items[]`. The `[*]` syntax folds array indices into **one schema path**; impacted events are measured by `COUNT(DISTINCT event_id)`, not total appearances across array items.

```sql
WITH src AS (
    SELECT r.*
    FROM dq_hier_raw_event AS r
    JOIN dq_hier_schema_version AS v
      ON v.schema_version = r.declared_version
     AND v.approval_status = 'APPROVED'
     AND r.event_at >= v.effective_from
     AND (
         v.effective_to IS NULL
         OR r.event_at < v.effective_to
     )
    WHERE r.batch_id = 'B1'
),
paths AS (
    SELECT
        r.event_id,
        r.declared_version,
        '$.' || k.key AS field_path
    FROM src AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        r.payload
    ) AS k(key)

    UNION ALL

    SELECT
        r.event_id,r.declared_version,
        '$.customer.' || k.key
    FROM src AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        CASE
          WHEN JSONB_TYPEOF(r.payload->'customer')='object'
          THEN r.payload->'customer'
          ELSE '{}'::JSONB
        END
    ) AS k(key)

    UNION ALL

    SELECT
        r.event_id,r.declared_version,
        '$.customer.contact.' || k.key
    FROM src AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        CASE
          WHEN JSONB_TYPEOF(
              r.payload #> '{customer,contact}'
          )='object'
          THEN r.payload #> '{customer,contact}'
          ELSE '{}'::JSONB
        END
    ) AS k(key)

    UNION ALL

    SELECT
        r.event_id,r.declared_version,
        '$.items[*].' || k.key
    FROM src AS r
    CROSS JOIN LATERAL JSONB_ARRAY_ELEMENTS(
        CASE
          WHEN JSONB_TYPEOF(r.payload->'items')='array'
          THEN r.payload->'items'
          ELSE '[]'::JSONB
        END
    ) AS line(item_json)
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        CASE
          WHEN JSONB_TYPEOF(line.item_json)='object'
          THEN line.item_json
          ELSE '{}'::JSONB
        END
    ) AS k(key)

    UNION ALL

    SELECT
        r.event_id,r.declared_version,
        '$.promotion.' || k.key
    FROM src AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        CASE
          WHEN JSONB_TYPEOF(r.payload->'promotion')='object'
          THEN r.payload->'promotion'
          ELSE '{}'::JSONB
        END
    ) AS k(key)
)
SELECT
    p.declared_version,
    p.field_path,
    COUNT(DISTINCT p.event_id)
        AS affected_unique_events
FROM paths AS p
LEFT JOIN dq_hier_field_rule AS f
  ON f.schema_version = p.declared_version
 AND f.field_path = p.field_path
WHERE f.field_path IS NULL
GROUP BY p.declared_version,p.field_path
ORDER BY p.declared_version,p.field_path;
```

**Expected findings:**

```text
order-v2 | $.customer.contact.national_id | 1
order-v2 | $.items[*].quanlity          | 1
```

E105 **does not enter the path check** because its schema version is unregistered; it was blocked at Section 14. Mixing E105 into unknown-field metrics would spuriously flag all of its paths because no v99 descriptor exists.

### 15.1. Limitations of This Sample Path Walker

- The query traverses only **pre-declared branches**, not arbitrary-depth JSON Schema validation.
- Deeper keys, arrays within arrays, or dynamic-key maps require a **depth- and size-bounded walker**.
- A known path with the wrong JSON type **is not flagged as unknown by this query**: measure type mismatches separately.
- If `customer` is a string instead of an object, child keys are skipped; emit **`TYPE_MISMATCH`** at the parent path.
- An invalid-type array element lacks object keys to list, so raise **`INVALID_ARRAY_ELEMENT`**.
- Never write unknown field values into shared metric tables or logs; for PII, log only path/reason and authorized raw references.

## 16. SQL: Checking Required, Nullable, and Types Per Item

To validate `$.items[*]`, use **WITH ORDINALITY** to track element positions. The query matches each record against its `declared_version`, avoiding enforcing `unit_code` on v1 records.

```sql
WITH valid_version AS (
    SELECT r.*
    FROM dq_hier_raw_event AS r
    JOIN dq_hier_schema_version AS v
      ON v.schema_version=r.declared_version
     AND v.approval_status='APPROVED'
    WHERE r.batch_id='B1'
),
items AS (
    SELECT
        r.event_id,
        r.declared_version,
        a.ordinality AS item_index,
        a.item_json
    FROM valid_version AS r
    CROSS JOIN LATERAL JSONB_ARRAY_ELEMENTS(
        CASE
          WHEN JSONB_TYPEOF(r.payload->'items')='array'
          THEN r.payload->'items'
          ELSE '[]'::JSONB
        END
    ) WITH ORDINALITY AS a(item_json,ordinality)
),
checks AS (
    SELECT
        i.event_id,i.declared_version,i.item_index,
        f.field_path,
        f.is_required,f.is_nullable,f.json_type,
        SUBSTR(
            f.field_path,
            LENGTH('$.items[*].') + 1
        ) AS field_name,
        i.item_json
    FROM items AS i
    JOIN dq_hier_field_rule AS f
      ON f.schema_version=i.declared_version
     AND f.field_path LIKE '$.items[*].%'
)
SELECT
    event_id,declared_version,item_index,field_path,
    CASE
        WHEN JSONB_TYPEOF(item_json)<>'object'
            THEN 'INVALID_ARRAY_ELEMENT'
        WHEN NOT (item_json ? field_name)
         AND is_required
            THEN 'MISSING_REQUIRED'
        WHEN NOT (item_json ? field_name)
            THEN 'OPTIONAL_ABSENT'
        WHEN item_json->field_name='null'::JSONB
         AND NOT is_nullable
            THEN 'NULL_NOT_ALLOWED'
        WHEN item_json->field_name='null'::JSONB
            THEN 'NULL_ALLOWED'
        WHEN JSONB_TYPEOF(item_json->field_name)
             <> json_type
            THEN 'TYPE_MISMATCH'
        ELSE 'TYPE_OK'
    END AS field_status
FROM checks
ORDER BY event_id,item_index,field_path;
```

In the example:

- E101/v1: `quantity` JSON number → `TYPE_OK`, `unit_code` not required.
- E102/v2: `discount_minor` declared → `TYPE_OK`.
- E103/v3: `quantity` string and `unit_code` string → `TYPE_OK`.
- E104/v2: `quantity` **MISSING_REQUIRED**, while `quanlity` was already caught at Section 15.

**Note:** This query does not yet verify `quantity>0`, integer vs decimal domains, decimal precision, monetary domains, empty `items`, container JSON types, or `customer.id`. Those are **separate mandatory rules**; `TYPE_OK` does not imply acceptance.

### 16.1. Validating Root and Customer Separately

```sql
SELECT
    event_id,declared_version,
    CASE
      WHEN NOT (payload ? 'customer')
        THEN 'MISSING_CUSTOMER'
      WHEN JSONB_TYPEOF(payload->'customer') <> 'object'
        THEN 'INVALID_CUSTOMER_TYPE'
      WHEN NOT ((payload->'customer') ? 'id')
        THEN 'MISSING_CUSTOMER_ID'
      WHEN JSONB_TYPEOF(payload #> '{customer,id}')
           <> 'string'
        THEN 'INVALID_CUSTOMER_ID_TYPE'
      ELSE 'CUSTOMER_SHAPE_OK'
    END AS customer_check,
    CASE
      WHEN NOT (payload ? 'items')
        THEN 'MISSING_ITEMS'
      WHEN JSONB_TYPEOF(payload->'items') <> 'array'
        THEN 'INVALID_ITEMS_TYPE'
      WHEN JSONB_ARRAY_LENGTH(payload->'items') = 0
        THEN 'EMPTY_ITEMS'
      ELSE 'ITEMS_CONTAINER_OK'
    END AS items_check
FROM dq_hier_raw_event
WHERE batch_id='B1'
ORDER BY event_id;
```

You must also check that payload `event_id` matches the envelope and is non-blank, check `total_minor`/currency consistency, length bounds, array element objectness, and security. If `customer.id=""`, JSON type is string yet the **business rule still fails**.

## 17. SQL: Normalizing Quantities, Units, and Reconciling Money

An illustrative query that **must run only after schema/semantic/security gates**. It enforces type/regex checks prior to casting, refusing to turn `"1.50"` into an integer or replace NULL with 0.

```sql
WITH src AS (
    SELECT r.*
    FROM dq_hier_raw_event AS r
    JOIN dq_hier_schema_version AS v
      ON v.schema_version=r.declared_version
     AND v.approval_status='APPROVED'
    WHERE r.batch_id='B1'
      AND r.event_id IN ('E101','E102','E103')
),
lines AS (
    SELECT
        r.event_id,r.declared_version,
        r.payload,
        a.ordinality AS item_index,
        a.item_json
    FROM src AS r
    CROSS JOIN LATERAL JSONB_ARRAY_ELEMENTS(
        r.payload->'items'
    ) WITH ORDINALITY AS a(item_json,ordinality)
),
parsed AS (
    SELECT
        event_id,declared_version,item_index,
        CASE
          WHEN declared_version IN ('order-v1','order-v2')
           AND JSONB_TYPEOF(item_json->'quantity')
                = 'number'
           AND item_json->>'quantity'
                ~ '^[1-9][0-9]{0,8}$'
          THEN (item_json->>'quantity')::NUMERIC

          WHEN declared_version='order-v3'
           AND JSONB_TYPEOF(item_json->'quantity')
                = 'string'
           AND item_json->>'quantity'
                ~ '^(0|[1-9][0-9]*)(\.[0-9]{1,3})?$'
          THEN (item_json->>'quantity')::NUMERIC
          ELSE NULL
        END AS quantity_value,

        CASE
          WHEN declared_version IN ('order-v1','order-v2')
          THEN 'EA'
          WHEN declared_version='order-v3'
          THEN item_json->>'unit_code'
          ELSE NULL
        END AS unit_code,

        CASE
          WHEN JSONB_TYPEOF(item_json->'unit_price_minor')
                ='number'
           AND item_json->>'unit_price_minor'
                ~ '^[0-9]{1,18}$'
          THEN (item_json->>'unit_price_minor')::NUMERIC
          ELSE NULL
        END AS unit_price_minor,

        CASE
          WHEN declared_version='order-v1' THEN 0::NUMERIC
          WHEN NOT (item_json ? 'discount_minor')
            THEN 0::NUMERIC
          WHEN JSONB_TYPEOF(item_json->'discount_minor')
                ='number'
           AND item_json->>'discount_minor'
                ~ '^[0-9]{1,18}$'
          THEN (item_json->>'discount_minor')::NUMERIC
          ELSE NULL
        END AS discount_minor
    FROM lines
),
calculated AS (
    SELECT
        *,
        quantity_value*unit_price_minor-discount_minor
            AS line_amount_minor
    FROM parsed
)
SELECT
    event_id,declared_version,
    COUNT(*) AS line_count,
    COUNT(*) FILTER (
        WHERE quantity_value IS NULL
           OR quantity_value <= 0
           OR unit_code IS NULL
           OR unit_price_minor IS NULL
           OR discount_minor IS NULL
           OR line_amount_minor IS NULL
           OR line_amount_minor < 0
           OR line_amount_minor
                <> TRUNC(line_amount_minor)
    ) AS invalid_line_count,
    SUM(line_amount_minor) AS calculated_total_minor
FROM calculated
GROUP BY event_id,declared_version
ORDER BY event_id;
```

Results for the three valid records:

| Event | Version | Line count | Invalid lines | Calculated total |
|---|---|---:|---:|---:|
| E101 | v1 | 1 | 0 | 100,000 |
| E102 | v2 | 1 | 0 | 120,000 |
| E103 | v3 | 1 | 0 | 120,000 |

**Critical:** Before publishing, reconcile `calculated_total_minor` against `payload.total_minor` under **matching currency and approved contract**; a `SUM` over rows containing invalid lines must never PASS even if it happens to match the source total. The query does not yet verify whether `unit_code` belongs to an active taxonomy (e.g., KG/EA) or whether price matches that unit; add an effective-time taxonomy gate.

### 17.1. Checking Decimal Domains Differs From Checking JSON Types

`jsonb_typeof` returns `number` for any JSON numeric literal; it **does not prove quantity is an integer**. In the example, v1/v2 accept only numeric tokens whose text form matches a positive integer regex; v3 accepts only **JSON strings** formatted as decimals with up to three fractional digits.

**JSONB limitation:** Original numeric lexemes may be normalized upon parsing. If the contract requires lexically distinguishing `2` from `2.0`, enforce that in the **raw parser** instead of treating JSONB regexes as byte-level proof.

### 17.2. Key-Level Total Reconciliation, Not Just Batch Sums

```sql
-- Assumes staging has passed schema + normalization
-- with event_id, currency_code, derived_total_minor,
-- declared_version, invalid_line_count.
SELECT
    n.event_id,n.declared_version,
    n.derived_total_minor,
    r.payload->>'total_minor' AS source_total_text,
    CASE
      WHEN n.invalid_line_count > 0
        THEN 'BLOCK_INVALID_LINES'
      WHEN JSONB_TYPEOF(r.payload->'total_minor') <> 'number'
        THEN 'BLOCK_TOTAL_TYPE'
      WHEN r.payload->>'total_minor'
           !~ '^[0-9]{1,18}$'
        THEN 'BLOCK_TOTAL_DOMAIN'
      WHEN n.derived_total_minor
           <> (r.payload->>'total_minor')::NUMERIC
        THEN 'BLOCK_TOTAL_MISMATCH'
      ELSE 'PASS_TOTAL'
    END AS total_gate
FROM dq_hier_normalized_staging AS n
JOIN dq_hier_raw_event AS r
  ON r.batch_id=n.batch_id
 AND r.event_id=n.event_id
WHERE n.batch_id='B1';
```

`dq_hier_normalized_staging` is a **hypothetical staging table** omitted from Section 12's DDL; populate it from the normalizer's output before executing this query. Cast only after domain checks, and specifically test every `BLOCK...` branch against malformed inputs. Production should use a **safe parsing function or validated staging** so out-of-domain values cannot crash casts.

## 18. Tracking Multi-Version Quality With SQL

Metrics must distinguish **source records**, **field occurrences**, **version cohorts**, and **paths**.

### 18.1. Volume by Version

```sql
SELECT
    r.declared_version,
    COUNT(*) AS raw_unique_events,
    COUNT(*) FILTER (
      WHERE v.schema_version IS NULL
         OR v.approval_status <> 'APPROVED'
    ) AS unknown_or_unapproved_version_events
FROM dq_hier_raw_event AS r
LEFT JOIN dq_hier_schema_version AS v
  ON v.schema_version=r.declared_version
WHERE r.batch_id='B1'
GROUP BY r.declared_version
ORDER BY r.declared_version;
```

**Expected output:**

```text
order-v1  1 event  0 unknown version
order-v2  2 events 0 unknown version
order-v3  1 event  0 unknown version
order-v99 1 event  1 unknown version
```

If a batch requires all events before cutoff, reconciling `expected manifest=5` against `raw unique=5` gives **100% receipt completeness**. Yet **accepted=3/quarantined=2** shows only 3 events are usable; never equate receipt completeness with accepted data quality.

### 18.2. Unknown Path Share With the Right Denominator

\[
\text{unknown-path affected event rate}_v =
\frac{\text{unique events version }v\text{ with ≥1 unknown path}}
     {\text{unique events version }v\text{ evaluated}}
\]

In the example, version v2 has two events: E102 has zero unknown paths and E104 has two unknown paths:

- `unknown path occurrences` for E104 is **2**.
- `affected unique events` is **1**.
- `unknown-path affected event rate` for v2 is **1/2=50%**.

Never confuse `2 paths / 2 events = 100%` with the affected-record rate: one record can contain multiple unknown paths. For v99, an unknown-path rate is **meaningless** because no descriptor exists; report the **unknown version** metric separately.

### 18.3. Minimum Metric Set

| Metric | Definition | What it reveals |
|---|---|---|
| `version_distribution` | Event counts per schema version | Uneven rollouts, lingering legacy versions |
| `unknown_schema_version_count` | Events claiming invalid versions | Source/header drift |
| `unknown_path_affected_events` | Events containing unregistered paths per version | Additive drift, typos |
| `unknown_path_occurrences` | Path appearances across objects/arrays | Scale of new branches |
| `required_missing_rate` | Events missing required fields / eligible events | Completeness |
| `explicit_null_rate` | Observed nulls / eligible field instances | Nullability |
| `type_mismatch_count` | Field instances with wrong JSON type | Schema correctness |
| `array_element_invalid_count` | Array elements violating object/contract | Nested integrity |
| `invalid_quantity_domain_count` | Invalid integer/decimal/unit per version | Validity/accuracy |
| `unknown_enum_value_count` | Codes outside active taxonomy | Reference consistency |
| `canonical_conversion_failure_count` | Events failing evidenced normalization | Data usability |
| `total_reconciliation_mismatch` | Events whose derived total differs from source/ledger | Financial accuracy |
| `sensitive_unknown_path_count` | Unrecognized paths suspected of PII/secrets | Security gate |
| `quarantine_backlog_age` | Age of unresolved quarantined events | Timeliness |
| `accepted_publication_key_diff` | Accepted keys missing/extra in fact | Pipeline reconciliation |
| `schema_deprecation_violations` | Producers emitting expired versions for new data | Governance |

**Never publish a single aggregate "schema pass rate" without segmenting by version and risk.** A low-volume version can harbor critical financial bugs masked by high-volume clean versions.

## 19. Java 17+: Versioned Nested Validator

The Java snippet below **requires no external JSON library**: it takes pre-parsed structures as `Map<String,Object>`, `List<?>`, `String`, and `BigDecimal`. In production, the parser itself must **safely ingest raw payloads**, detect duplicate JSON keys, preserve evidence, and cap depth/size.

The code demonstrates:

- Validation keyed by **envelope version**.
- Deep traversal across objects and arrays using paths like `$.items[*].quantity`.
- Capturing unknown paths without silently skipping them; reporting path **without logging values**.
- Distinguishing missing required fields, explicit NULL, and wrong JSON type.
- Converting v1/v2 integer quantities→EA and v3 decimal strings→`unit_code` via `BigDecimal`.
- Checking per-event totals without unauthorized minor-unit rounding.
- Returning `ACCEPTED/QUARANTINED` decisions with reason codes.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

public final class VersionedHierarchicalDataGate {
    enum Kind { OBJECT, ARRAY, STRING, NUMBER, BOOLEAN }

    record FieldRule(
        Kind kind, boolean required, boolean nullable
    ) {}

    record Schema(
        String version,
        Map<String, FieldRule> rules
    ) {}

    record Envelope(
        String eventId, String declaredVersion
    ) {}

    record Violation(String code, String path) {}

    record CanonicalLine(
        String sku, BigDecimal quantity, String unitCode,
        BigDecimal unitPriceMinor, BigDecimal discountMinor,
        BigDecimal lineAmountMinor
    ) {}

    record CanonicalOrder(
        String eventId, String sourceVersion,
        String currency, BigDecimal totalMinor,
        List<CanonicalLine> lines
    ) {}

    record Decision(
        String status, CanonicalOrder canonical,
        List<Violation> violations
    ) {}

    private static final Pattern DECIMAL_V3 = Pattern.compile(
        "^(0|[1-9][0-9]*)(\\.[0-9]{1,3})?$"
    );

    private static Map<String,Object> obj(Object... entries) {
        if (entries.length % 2 != 0)
            throw new IllegalArgumentException("Odd entries");
        Map<String,Object> m = new LinkedHashMap<>();
        for (int i = 0; i < entries.length; i += 2) {
            m.put((String)entries[i], entries[i + 1]);
        }
        return m;
    }

    private static void add(
            Map<String,FieldRule> r, String path,
            Kind kind, boolean required, boolean nullable) {
        r.put(path, new FieldRule(kind, required, nullable));
    }

    private static Map<String,Schema> schemas() {
        Map<String,Schema> all = new LinkedHashMap<>();

        for (String version : List.of(
                "order-v1","order-v2","order-v3")) {
            Map<String,FieldRule> r = new LinkedHashMap<>();

            add(r, "$.event_id",Kind.STRING,true,false);
            add(r, "$.customer",Kind.OBJECT,true,false);
            add(r, "$.customer.id",Kind.STRING,true,false);
            add(r, "$.customer.name",Kind.STRING,false,true);
            add(r, "$.items",Kind.ARRAY,true,false);
            add(r, "$.items[*].sku",Kind.STRING,true,false);
            add(r, "$.items[*].unit_price_minor",
                Kind.NUMBER,true,false);
            add(r, "$.total_minor",Kind.NUMBER,true,false);
            add(r, "$.currency_code",
                Kind.STRING,true,false);

            add(r, "$.items[*].quantity",
                version.equals("order-v3")
                    ? Kind.STRING : Kind.NUMBER,
                true,false);

            if (!version.equals("order-v1")) {
                add(r, "$.customer.contact",
                    Kind.OBJECT,false,true);
                add(r, "$.customer.contact.email",
                    Kind.STRING,false,true);
                add(r, "$.promotion",
                    Kind.OBJECT,false,true);
                add(r, "$.promotion.code",
                    Kind.STRING,false,true);
                add(r, "$.items[*].discount_minor",
                    Kind.NUMBER,false,false);
            }
            if (version.equals("order-v3")) {
                add(r, "$.items[*].unit_code",
                    Kind.STRING,true,false);
            }
            all.put(version, new Schema(version, Map.copyOf(r)));
        }
        return Map.copyOf(all);
    }

    private static boolean matches(Kind kind, Object value) {
        return switch (kind) {
            case OBJECT -> value instanceof Map<?,?>;
            case ARRAY -> value instanceof List<?>;
            case STRING -> value instanceof String;
            // Reject Double/Float to prevent precision loss.
            case NUMBER -> value instanceof BigDecimal
                || value instanceof Long
                || value instanceof Integer;
            case BOOLEAN -> value instanceof Boolean;
        };
    }

    private static String parentPath(String path) {
        int index = path.lastIndexOf('.');
        return index < 0 ? "" : path.substring(0,index);
    }

    private static String lastField(String path) {
        return path.substring(path.lastIndexOf('.') + 1);
    }

    private static void scanObject(
            Map<?,?> map, String path, Schema schema,
            List<Violation> errors, int depth) {
        if (depth > 12) {
            errors.add(new Violation("MAX_DEPTH_EXCEEDED",path));
            return;
        }

        for (Map.Entry<String,FieldRule> expected
                : schema.rules().entrySet()) {
            if (!parentPath(expected.getKey()).equals(path)
                    || !expected.getValue().required())
                continue;

            String field = lastField(expected.getKey());
            if (!map.containsKey(field))
                errors.add(new Violation(
                    "MISSING_REQUIRED",expected.getKey()
                ));
        }

        for (Map.Entry<?,?> entry : map.entrySet()) {
            if (!(entry.getKey() instanceof String name)) {
                errors.add(new Violation(
                    "NON_STRING_OBJECT_KEY",path
                ));
                continue;
            }
            String childPath = path.equals("$")
                ? "$." + name : path + "." + name;
            FieldRule rule = schema.rules().get(childPath);

            if (rule == null) {
                errors.add(new Violation(
                    "UNKNOWN_PATH",childPath
                ));
                // Do not traverse or log values inside unapproved subtrees.
                continue;
            }
            Object value = entry.getValue();
            if (value == null) {
                if (!rule.nullable())
                    errors.add(new Violation(
                        "NULL_NOT_ALLOWED",childPath
                    ));
                continue;
            }

            if (!matches(rule.kind(),value)) {
                errors.add(new Violation(
                    "TYPE_MISMATCH",childPath
                ));
                continue;
            }

            if (rule.kind() == Kind.OBJECT) {
                scanObject(
                    (Map<?,?>)value,
                    childPath,schema,errors,depth+1
                );
            } else if (rule.kind() == Kind.ARRAY) {
                List<?> array = (List<?>)value;
                if (array.isEmpty()) {
                    errors.add(new Violation(
                        "EMPTY_ITEMS_OR_ARRAY",childPath
                    ));
                }
                if (array.size() > 1000) {
                    errors.add(new Violation(
                        "ARRAY_TOO_LARGE",childPath
                    ));
                    continue;
                }
                for (int i=0; i<array.size(); i++) {
                    Object item = array.get(i);
                    if (!(item instanceof Map<?,?> itemMap)) {
                        errors.add(new Violation(
                            "INVALID_ARRAY_ELEMENT",
                            childPath + "[" + i + "]"
                        ));
                        continue;
                    }
                    scanObject(
                        itemMap, childPath+"[*]",
                        schema,errors,depth+1
                    );
                }
            }
        }
    }

    private static BigDecimal decimal(Object raw) {
        if (raw instanceof BigDecimal n) return n;
        if (raw instanceof Long n)
            return BigDecimal.valueOf(n);
        if (raw instanceof Integer n)
            return BigDecimal.valueOf(n);
        throw new IllegalArgumentException("Not exact numeric");
    }

    private static BigDecimal wholeMinorUnits(Object raw) {
        BigDecimal n = decimal(raw);
        if (n.signum() < 0
                || n.stripTrailingZeros().scale() > 0)
            throw new IllegalArgumentException(
                "Invalid nonnegative minor units"
            );
        return n;
    }

    private static BigDecimal positiveQuantity(
            String version, Object raw) {
        BigDecimal q;
        if (version.equals("order-v3")) {
            if (!(raw instanceof String text)
                    || !DECIMAL_V3.matcher(text).matches())
                throw new IllegalArgumentException(
                    "Invalid v3 decimal string"
                );
            q = new BigDecimal(text);
        } else {
            q = decimal(raw);
            if (q.stripTrailingZeros().scale() > 0)
                throw new IllegalArgumentException(
                    "v1/v2 quantity must be integer"
                );
        }
        if (q.signum() <= 0)
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        return q;
    }

    public static Decision evaluate(
            Envelope envelope, Map<String,Object> payload,
            Map<String,Schema> registry) {
        Objects.requireNonNull(envelope);
        Objects.requireNonNull(payload);
        Objects.requireNonNull(registry);

        Schema schema = registry.get(
            envelope.declaredVersion()
        );
        if (schema == null) {
            return new Decision(
                "QUARANTINED",null,
                List.of(new Violation(
                    "UNKNOWN_SCHEMA_VERSION","$schema"
                ))
            );
        }

        List<Violation> errors = new ArrayList<>();
        if (!Objects.equals(
                envelope.eventId(), payload.get("event_id"))) {
            errors.add(new Violation(
                "ENVELOPE_PAYLOAD_ID_MISMATCH","$.event_id"
            ));
        }
        scanObject(payload,"$",schema,errors,0);

        if (!errors.isEmpty()) {
            return new Decision(
                "QUARANTINED",null,List.copyOf(errors)
            );
        }

        try {
            String version = schema.version();
            String currency =
                (String)payload.get("currency_code");
            if (!"VND".equals(currency))
                throw new IllegalArgumentException(
                    "Unsupported currency in demo"
                );

            List<?> rawItems = (List<?>)payload.get("items");
            List<CanonicalLine> lines = new ArrayList<>();
            BigDecimal derived = BigDecimal.ZERO;

            for (Object rawItem : rawItems) {
                Map<?,?> item = (Map<?,?>)rawItem;
                String sku = (String)item.get("sku");
                if (sku == null || sku.isBlank())
                    throw new IllegalArgumentException(
                        "Invalid SKU"
                    );

                BigDecimal qty = positiveQuantity(
                    version,item.get("quantity")
                );
                String unit = version.equals("order-v3")
                    ? (String)item.get("unit_code") : "EA";
                if (!("EA".equals(unit) || "KG".equals(unit))
                        || (version.equals("order-v3")
                            && !"KG".equals(unit)
                            && !"EA".equals(unit)))
                    throw new IllegalArgumentException(
                        "Invalid unit code"
                    );

                BigDecimal price = wholeMinorUnits(
                    item.get("unit_price_minor")
                );
                BigDecimal discount = BigDecimal.ZERO;
                if (!version.equals("order-v1")
                        && item.containsKey("discount_minor")) {
                    discount = wholeMinorUnits(
                        item.get("discount_minor")
                    );
                }
                BigDecimal amount = qty.multiply(price)
                    .subtract(discount);
                if (amount.signum() < 0
                        || amount.stripTrailingZeros().scale() > 0)
                    throw new IllegalArgumentException(
                        "Nonintegral or negative line amount"
                    );

                lines.add(new CanonicalLine(
                    sku,qty,unit,price,discount,amount
                ));
                derived = derived.add(amount);
            }

            BigDecimal declared = wholeMinorUnits(
                payload.get("total_minor")
            );
            if (derived.compareTo(declared) != 0)
                throw new IllegalArgumentException(
                    "Total mismatch"
                );

            return new Decision(
                "ACCEPTED",
                new CanonicalOrder(
                    envelope.eventId(),version,currency,
                    declared,List.copyOf(lines)
                ),
                List.of()
            );

        } catch (RuntimeException ex) {
            // Never log raw values or PII from exceptions.
            return new Decision(
                "QUARANTINED",null,
                List.of(new Violation(
                    "NORMALIZATION_OR_SEMANTIC_ERROR","$"
                ))
            );
        }
    }

    public static void main(String[] args) {
        Map<String,Schema> registry = schemas();

        Map<String,Object> e101 = obj(
            "event_id","E101",
            "customer",obj("id","C101","name","An"),
            "items",List.of(obj(
                "sku","P01","quantity",new BigDecimal("2"),
                "unit_price_minor",new BigDecimal("50000")
            )),
            "total_minor",new BigDecimal("100000"),
            "currency_code","VND"
        );
        Map<String,Object> e102 = obj(
            "event_id","E102",
            "customer",obj(
                "id","C102",
                "contact",obj(
                    "email","example@example.invalid"
                )
            ),
            "items",List.of(obj(
                "sku","P02","quantity",new BigDecimal("2"),
                "unit_price_minor",new BigDecimal("65000"),
                "discount_minor",new BigDecimal("10000")
            )),
            "promotion",obj("code","WELCOME"),
            "total_minor",new BigDecimal("120000"),
            "currency_code","VND"
        );
        Map<String,Object> e103 = obj(
            "event_id","E103",
            "customer",obj("id","C103"),
            "items",List.of(obj(
                "sku","P03","quantity","1.50",
                "unit_code","KG",
                "unit_price_minor",new BigDecimal("80000"),
                "discount_minor",new BigDecimal("0")
            )),
            "total_minor",new BigDecimal("120000"),
            "currency_code","VND"
        );
        Map<String,Object> e104 = obj(
            "event_id","E104",
            "customer",obj(
                "id","C104",
                "contact",obj(
                    "national_id","REDACTED-EXAMPLE"
                )
            ),
            "items",List.of(obj(
                "sku","P04","quanlity",new BigDecimal("1"),
                "unit_price_minor",new BigDecimal("50000")
            )),
            "total_minor",new BigDecimal("50000"),
            "currency_code","VND"
        );
        Map<String,Object> e105 = obj(
            "event_id","E105",
            "customer",obj("id","C105"),
            "items",List.of(obj(
                "sku","P05","quantity",new BigDecimal("1"),
                "unit_price_minor",new BigDecimal("90000")
            )),
            "total_minor",new BigDecimal("90000"),
            "currency_code","VND"
        );

        List<Decision> decisions = List.of(
            evaluate(new Envelope("E101","order-v1"),
                     e101,registry),
            evaluate(new Envelope("E102","order-v2"),
                     e102,registry),
            evaluate(new Envelope("E103","order-v3"),
                     e103,registry),
            evaluate(new Envelope("E104","order-v2"),
                     e104,registry),
            evaluate(new Envelope("E105","order-v99"),
                     e105,registry)
        );

        for (int i=0; i<decisions.size(); i++) {
            Decision d = decisions.get(i);
            System.out.println(
                "E10"+(i+1)+": "+d.status()+
                " "+d.violations()
            );
        }
        // E101: ACCEPTED []
        // E102: ACCEPTED []
        // E103: ACCEPTED []
        // E104: QUARANTINED [UNKNOWN_PATH, MISSING_REQUIRED,...]
        // E105: QUARANTINED [UNKNOWN_SCHEMA_VERSION]

        BigDecimal acceptedAmount = BigDecimal.ZERO;
        int accepted=0,quarantined=0;
        for (Decision d : decisions) {
            if (d.status().equals("ACCEPTED")) {
                accepted++;
                acceptedAmount = acceptedAmount.add(
                    d.canonical().totalMinor()
                );
            } else quarantined++;
        }
        System.out.println(
            accepted+"/"+quarantined+
            " acceptedTotal="+acceptedAmount
        );
        // 3/2 acceptedTotal=340000
    }
}
```

### 19.1. Limitations to Remember Before Taking This Java Code to Production

1. `Map` already drops **duplicate JSON keys** if the parser silently overwrites them. Check raw bytes/parser prior to populating a `Map`.
2. The in-code registry is **illustrative**; production needs approvals, effective periods, signatures/versions, producer namespaces, and deprecation policies.
3. `scanObject` caps depth yet does not cap **total node/byte count** or guard against oversized strings; enforce resource budgets and backpressure.
4. The code accepts `BigDecimal` or integer types; a parser producing `Double` can lose precision. Configure parsers for exact numeric decoding.
5. Domain v3 syntactically allows `EA` and `KG`, yet production must verify **sku/unit compatibility** and unit/effective-date pricing tables.
6. Schema checks verify only type; email format validation, usage purpose, and access rights are separate controls. Never expose email merely because the schema validates.
7. `DEFAULT discount=0` applies only when the **optional field is absent**. If present and `NULL`, the validator raises `NULL_NOT_ALLOWED`.
8. The code verifies totals via a simplified demo formula. Production requires authoritative tax, fee, refund, and pricing/rounding rules.
9. There are no transactions, database unique keys, append-only attempt logs, or raw lineage; distributed workers need idempotency and monotonic generations.
10. An `ACCEPTED` verdict here proves only that **the simulated gate passed**—it grants no publication authority for downstream consumers.

## 20. Quarantine, Auditing, and Reprocessing After Registry Updates

Unprocessable records must carry reasons and raw refs, **never deleted** or "cured" by dropping unknown fields.

```text
batch_id, tenant, source, event_id
declared_schema_version, semantic_version
raw_payload_hash, restricted_raw_ref
decision=QUARANTINED
reason_codes=[
  UNKNOWN_PATH:$.customer.contact.national_id,
  UNKNOWN_PATH:$.items[*].quanlity,
  MISSING_REQUIRED:$.items[*].quantity
]
rule_version, policy_version, assessed_at
owner, severity, issue_ticket, next_review_at
```

**Never log raw national ID values into unsecured logs or metrics.** Reason codes + paths + restricted references usually suffice to route remediation, while payload access stays governed by RBAC/ABAC and purpose constraints.

### 20.1. When to Replay

- **Newly approved field:** deploy updated schema/semantic versions and reader/adapter, then re-evaluate **affected events**.
- **Producer typo:** source submits an evidenced correction under a new identity version, or an **approved explicit migration rule** applies; never rewrite `quanlity` to `quantity` globally across history.
- **Unknown version v99:** have the producer clarify/publish the contract; never guess from shape.
- **Bad reference/unit:** fix effective-time mapping, replay scoped keys, and verify canonical totals.
- **Erroneously published data:** **restate under a new publication version** without overwriting audit logs.

### 20.2. Replaying Without Creating Duplicate Records

1. Pin the source snapshot / raw payload hash and affected event keys.
2. Record `replay_plan_id, new rule/registry version, approval, effective period`.
3. Dry-run comparing old vs new decisions and canonical values.
4. Append attempt audit entries under a new `run_id` without deleting old decisions.
5. Update current decision using a **monotonically increasing generation/version**, blocking stale retries from overwriting newer decisions.
6. Upsert fact tables at the **right business grain** using an idempotency key.
7. Reconcile raw→accepted/quarantined and accepted→published by key, currency, and amount.
8. If consumers already read prior publications, issue a `supersedes` restatement and confirm downstream intake.

**Never replay the entire pipeline just because an unknown path appeared in a few events.** First scope affected versions, sources, tenants, paths, and consumers.

## 21. Choosing Policies by Consumer and Risk Level

| Condition | Finance/settlement | Order-count-only dashboard |
|---|---|---|
| Unknown schema version | **BLOCK** | **BLOCK/UNKNOWN** until contract exists |
| Missing `items[*].quantity` | **BLOCK** | Do not auto-pass; depends on metric and trust contract |
| Unknown `national_id` in payload | **BLOCK security review** | Do not export; review storage/retention rights |
| v2 adds approved `promotion.code` | Acceptable if monetary meaning unchanged | Acceptable |
| v3 decimal/unit quantity | Needs exact adapter and price/total reconciliation | Event count usable if source/schema validity suffices |
| Non-sensitive allowlisted unknown field | Only under approved policy/version | May qualify for `READY_WITH_LIMITATIONS` |
| Accepted↔fact amount/key mismatch | Hard BLOCK | Hard BLOCK if metric uses affected fields |
| Incomplete manifest/source coverage | UNKNOWN/NOT_READY | Limited per policy, never auto-PASS |
| Unresolved quarantine | Requires full source / disposition policy | May use provisional figures with disclosure and expiry |

**`READY_WITH_LIMITATIONS` is not a loophole to dodge hard gates.** If a consumer excludes a field, enforce it via an explicit **projection/access contract** so the field never leaks through exports, schema inference, or `SELECT *`.

### 21.1. PASS, WARN, BLOCK, and UNKNOWN

- **PASS:** approved schema/version, nested required/type/domain checks pass, semantics/reconciliation pass, sufficient evidence.
- **WARN / REVIEW:** new field permitted under extension policy with owner and bounds; does not grant official publication by itself.
- **BLOCK:** unknown sensitive path, missing critical field, unknown version, wrong amount/unit/key, payload identity conflict, or invalid permissions.
- **UNKNOWN:** missing schema registry/evidence, unfinalized manifest, incomplete reference tables, or unmeasured mandatory rule.

If a **hard failure is already confirmed** alongside missing evidence, the final status can be **BLOCK**, while still retaining `UNKNOWN_*` reasons for thorough investigation.

## 22. Runbook for Nested Schema Changes in Production

1. **Receive alert/notice:** dataset, producer, tenant, source build, schema version, new path, start time.
2. **Freeze evidence:** immutable raw ref/hash, manifest, source/partition samples, reference versions.
3. **Classify change:** approved additive, typo, type drift, semantic unit drift, unknown sensitive, unknown version, missing required.
4. **Assess compatibility:** reader/writer matrix, consumer field usage, downstream joins, exports, and CDC grain.
5. **Security screening:** PII/secrets/tenant boundaries; log metadata only, restrict raw access.
6. **Measure blast radius:** distinct affected events per version/path/source—never count path occurrences as event count.
7. **Obtain approvals:** data producer + domain/data owner + security when needed; document effective date and rollback plan.
8. **Publish new schema version:** never edit old descriptors in place to make history look valid.
9. **Test parser/validator/normalizer:** missing/null/type, nested arrays, decimals, money, unknown paths, unknown versions.
10. **Canary/dual-read:** execute v1/v2/v3 over the same snapshot, comparing canonical keys/values and runtime cost.
11. **Scoped release:** block unknown fields from consumers, sync policies/projections, keep historical readers active.
12. **Reconcile and monitor:** source→raw, raw→decisions, accepted→fact, amounts, drift, and quarantine backlog.
13. **Replay/restate if needed:** versioned, idempotent, approved, with consumer notification.
14. **Close incident:** archive case, regression evidence, owner, and migration/deprecation timeline.

### 22.1. When to Halt Immediately

- An unrecognized path likely holds **personal identifiers, passwords, tokens, or prohibited data**.
- A critical key/money/unit field changed type or meaning without an adapter.
- A producer declares an unregistered or revoked version.
- Objects carry duplicate keys across which parsers extract differing values.
- Array elements fail structural contracts or validation skips invalid elements.
- Source snapshot/manifest disagrees with the baseline used for decisions.
- One event ID carries payload/version conflicts.
- Fact tables publish before schema/semantic reconciliation finishes.

## 23. Guided Practice Exercises With Answers

### 23.1. Exercise A — New Field or Unrecognized?

Schema v1 lacks `promotion.code`. Schema v2 registers `promotion.code` as an optional string. Two records contain the **exact same `promotion: {code:"WELCOME"}` object**, while their envelopes declare v1 and v2 respectively.

**Prompt:** What is the path status on each record? Should v1 be auto-inferred as v2?

**Answer A:** Under v1, `$.promotion` is an **unknown subtree**; under v2, `$.promotion` and `$.promotion.code` are **registered optional fields** requiring type/security validation. **Never** overwrite version from payload shape; if the producer misdeclared the header, obtain an evidenced correction or approved migration rule.

### 23.2. Exercise B — Missing, Explicit Null, and Zero

A schema requires `items[*].quantity` to be a positive integer. Three line items contain `{"quantity":0}`, `{"quantity":null}`, and `{"quanlity":2}`.

**Answer B:**

- `quantity=0`: field is **present with valid JSON type** yet raises **`DOMAIN_INVALID_QUANTITY`** because it must exceed 0.
- `quantity=null`: **`EXPLICIT_NULL / NULL_NOT_ALLOWED`**, not missing.
- `quanlity=2`: triggers both **`UNKNOWN_PATH:quanlity`** and **`MISSING_REQUIRED:quantity`**. Never default quantity=0 or silently rewrite typos.

### 23.3. Exercise C — Multiple Versions in One Batch

Batch B1 contains 5 events: E101/v1, E102/v2, E103/v3, defective E104/v2, and E105/v99. No duplicate deliveries exist, and the manifest expects 5.

**Prompt:** Compute receipt coverage, accepted/quarantined counts, and accepted total from the example.

**Answer C:** Receipt coverage is **5/5 = 100%**. **3 accepted** (E101, E102, E103) and **2 quarantined** (E104, E105). Accepted total is `100000+120000+120000=340000` VND. Complete receipt never converts the 2 failed events into ready data.

### 23.4. Exercise D — Values With Different Units

v1 supplies `quantity=2` (implicit unit EA); v3 supplies `quantity="1.50"` and `unit_code="KG"`.

**Prompt:** Can quantities be summed to 3.50 to report "total units sold"? When can amounts be summed?

**Answer D:** **Never add 2 EA and 1.50 KG** without a verified conversion rule and shared metric definition. Line amounts can be computed as `quantity × unit_price_minor_per_unit − discount_minor` and summed **within the same currency and semantic contract**, after checking rounding, promotions, and source truth.

### 23.5. Exercise E — Unknown-Field Rate With the Right Denominator

Among 200 v2 events, 10 carry unknown field `$.customer.extra`; one of those 10 also carries two other unknown paths. That gives 12 unknown path appearances if each path appears once in the example.

**Prompt:** Compute the **affected-event rate** and path appearance count.

**Answer E:** Affected-event rate is **10/200=5%**. Path appearances total **12**, not 12 affected events. If measuring distinct paths, count **distinct path names** separately from total occurrences. One record can carry multiple faults.

### 23.6. Exercise F — JSONB Hides Raw Duplicate Keys

A source sends raw bytes:

```json
{"event_id":"E9","quantity":2,"quantity":200}
```

After casting to JSONB, queries see only a single `quantity` field.

**Answer F:** You cannot prove the absence of raw duplicate keys from JSONB. Enforce **duplicate-key policy in the raw parser** and retain immutable raw bytes/hashes for forensic audit. When keys govern money or quantity, ambiguity warrants **`BLOCK_RAW_INTEGRITY`** rather than picking an arbitrary value.

### 23.7. Exercise G — v3 Adapter Truncates Decimals

A v3 source provides `quantity="1.50" KG`, `unit_price_minor=80000`, discount 0. An adapter coerces quantity to integer 1.

**Prompt:** What are the right result, wrong result, and delta?

**Answer G:** Right result is **1.50×80000=120000 VND**; the broken adapter yields **1×80000=80000 VND**, missing **40,000 VND**. Use `BigDecimal` and versioned units; reconcile event totals prior to publishing.

### 23.8. Exercise H — Optional Differs From Nullable

v2 defines `discount_minor` as optional yet **non-nullable**. Two lines:

```json
{"sku":"P1","quantity":1,"unit_price_minor":100000}
```

```json
{"sku":"P2","quantity":1,"unit_price_minor":100000,
 "discount_minor":null}
```

**Answer H:** The first line **may default discount=0** under policy because the field is **absent**. The second line includes the key set to explicit NULL, violating `NULL_NOT_ALLOWED`; never mask it with `COALESCE(null,0)`. If the business intends NULL to mean zero discount, update the semantic/schema contract with tests and versioning.

### 23.9. Exercise I — New Field Contains PII

A valid producer adds `customer.contact.national_id`. A dashboard does not use it, yet an ETL runs `SELECT *` and exports raw JSON downstream.

**Prompt:** Can we set `IGNORE_UNKNOWN_FIELD` and keep publishing?

**Answer I:** **No.** The unknown path poses PII risk and requires **security classification, storage/retention checks, explicit output projections, export audits**, and schema/version approval. Raw may be retained in restricted zones per contract; never expose unapproved fields to consumers or log their values. `SELECT *` leaks data even if a dashboard displays only counts.

### 23.10. Exercise J — Planning the v3 Rollout

A producer plans to introduce v3 with decimal-string quantity + `unit_code`, while 70% of producers still emit v1 and 30% emit v2.

**Prompt:** Propose at least eight rollout steps to avoid corrupting historical data and reports.

**Reference Answer J:**

1. Approve v3 schema and **semantic unit version** separately; record effective dates.
2. Inventory producers/readers and fields consumed by downstream products.
3. Register per-version paths, nullability, enums, units, and numeric bounds.
4. Retain v1/v2 validators during mixed-source windows and for historical replay.
5. Route via trusted envelope schema IDs rather than inferring version from payload shape.
6. Build canonical adapters handling decimal quantity + `unit_code` with field provenance.
7. Enforce raw parser checks for duplicate keys, recursion/array size, and security.
8. Shadow-run v1/v2/v3 over identical snapshots, tracking drift per version/cohort.
9. Reconcile derived line amounts against source/ledger by key+currency; verify rounding.
10. Canary by tenant/producer build with bounded blast radius.
11. Enforce allowlisted projections, blocking auto-export of unknown fields.
12. Monitor unknown version/path rates, invalid arrays, and quarantine backlog.
13. Run versioned, idempotent, audited backfill/replay without overwriting prior outcomes.
14. Keep historical v1 readers active until retention expires even after deprecating v1 writes.

### 23.11. Exercise K — Record With Unrecognized Version

E105 declares `order-v99`, yet its payload looks identical to v1. The producer suggests "temporarily run the v1 validator and verify later."

**Answer K:** **BLOCK/QUARANTINE `UNKNOWN_SCHEMA_VERSION`.** Identical shape never guarantees matching monetary semantics, statuses, units, security rules, or source policies. Require a formal contract/approval or a producer correction carrying identity/version evidence. If deploying a new compatible adapter, version it, regression-test it, and replay only approved scoped keys.

## 24. Common Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Guessing schema version from `quantity` type | Masks producer mislabeling versions | Trust-but-verify envelope/schema registry |
| Treating every new field as an error | Breaks valid optional evolutions | Per-version compatibility policies |
| Silently ignoring every unknown field | Drops typos, leaks PII, corrupts data | Unknown-path inventory + risk gates |
| Checking only leaf field names | Confuses `customer.id` and `item.id` | Full nested paths |
| Validating only the root object | Misses defects inside arrays/nested objects | Per-element traversal |
| Assuming `jsonb_typeof=number` implies integer | Lets `1.25` violate integer domains | Numeric scale/range rules |
| Using `COALESCE(NULL,0)` for all optional fields | Hides missing vs explicit null | Versioned default policies |
| Casting v3 `"1.50"` to integer | Misstates quantities and revenue | `BigDecimal` + unit |
| Counting path appearances as defective records | Distorts event-level metrics | `COUNT(DISTINCT event_id)` |
| Treating v99 as v1 due to shape similarity | Breaks semantics/security | Unknown-version hard gate |
| Ignoring data classification of new fields | Leaks email/national ID | RBAC, projections, redaction |
| Running `SELECT *` after schema expansion | Unknown fields leak downstream | Explicit allowlists |
| Leaving depth/array/size unbounded | Resource exhaustion and parser abuse | Bounded walkers and payload budgets |
| Deleting raw payloads upon quarantine | Destroys debugging and replayability | Immutable raw + restricted refs |
| Editing published schema v1 in place | Breaks historical reproducibility | Immutable new schema versions |
| Halting entire system on valid additive paths | Unnecessary downtime | Approved additive changes + canaries |
| Reporting a single aggregate schema PASS rate | Hides high-risk/low-volume version errors | Per-version/risk metrics |
| Reporting Accepted=3/5 as "source missing 2" | Confuses validation errors with missing arrivals | Manifest→raw→decision reconciliation |
| Replaying without idempotency/versioning | Duplicates facts, flips decisions | Attempt history + monotonic generations |
| Treating parser success as accuracy proof | Prices or units may still be wrong | Business invariants + source truth |

## 25. Key Takeaways

**Handling new fields, unrecognized fields, and multiple versions** combines **schema evolution, hierarchical structures, semantic governance, and access control**. For every record, verify its **source-authenticated schema version**, traverse the **exact nested paths and array elements**, separate **missing, explicit null, type mismatch, unknown field, and unknown version**, enforce domain bounds, and normalize through **versioned semantic adapters**. Approved additive fields can remain compatible; unrecognized fields must never flow unchecked into fact tables or APIs—especially under security risks. Preserve immutable raw payloads, field provenance, reason codes, and versioned decisions; monitor metrics **by version, path, source, and consumer** instead of a single blended schema score. Data is production-ready only when **receipts are evidenced, validation matches version, canonical values match units, accepted↔published reconciles cleanly, and publication permissions are approved**, backed by auditable replay and restatement.
