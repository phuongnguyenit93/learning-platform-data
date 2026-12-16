# Preserving Raw Data and Tracing Every Transformation

## Learning Objectives

After this lesson, learners can:

1. Explain why **raw data** must be retained in a verifiable form rather than overwritten during trimming, Unicode normalization, unit conversion, code mapping, or value inference.
2. Distinguish **data provenance**, **data lineage**, **transformation audit**, and **record version history**, knowing which question each answers.
3. Design a **`raw → parsed → canonical → published`** flow with identifying keys, rules, code versions, and **before/after** evidence for every transformation.
4. Properly handle one-to-one, many-to-one, one-to-many, late-arriving data, retries, and rule changes without severing links to inputs.
5. Implement storage and query models in **PostgreSQL**, auditable transformations in **Java 17+**, and enforce determinism, idempotency, and reproducibility.
6. Build metrics tracking lineage coverage, modified record rates, transformation failures, canonical key collisions, and compliant security, retention, and deletion policies.

**Context:** This lesson belongs to the **Data Standardization** chapter in the **DATA_QUALITY** module. The module evaluates quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining data profiling, rule/metric design, anomaly detection, error-record handling, and pipeline monitoring with SQL/Java. Here the focus is not merely producing "pretty" standardized outputs, but **explaining how every value was formed and recovering pre-transformation context**.

## 1. Scenario: Data Looks Clean After Cleaning Yet Lacks Evidence

A sales platform ingests a CSV file from a partner. Illustrative input row:

```text
source_file = orders_2026-12-09.csv
source_line = 218
raw_order_id = " 00123 "
raw_currency = "VND"
raw_amount = "1.250.000"
raw_status = "paid "
raw_created_at = "09/12/2026 23:58"
```

A cleaning job runs:

```text
1. order_id: TRIM -> "00123"
2. order_id: CAST INTEGER -> 123
3. amount: strip "." -> "1250000" -> NUMERIC 1250000
4. status: TRIM + UPPER -> "PAID"
5. created_at: parse date-time and attach UTC -> 2026-12-09T23:58:00Z
```

The outputs look convenient, yet at least **three operations risk breaking business semantics**:

- `order_id="00123"` is an **identifier**, potentially distinct from `"123"`. Casting to integer drops leading zeros and risks linking wrong transactions.
- `amount="1.250.000"` may denote 1,250,000 under one locale, yet requires an explicit **decimal/grouping contract**. Simply "stripping all dots" is unsafe across all sources.
- `created_at` carries no offset or IANA timezone; treating partner local time as **UTC** shifts the true instant by hours. If the source contract confirms `Asia/Ho_Chi_Minh`, the right instant for `23:58 +07` is `16:58Z`, **not `23:58Z`**.

If the job **overwrites raw**, an investigator later sees only `order_id=123`, `amount=1250000`, `created_at=23:58Z`. They cannot tell:

- Which source file and line generated the value?
- What was the original value, and did it have spaces or invisible characters?
- Which rule and version were applied?
- How was the input decoded, and did parsing encounter errors?
- Is this the initial run or a retroactively patched value?
- Can it be re-executed identically under the rules active at that time?

**Principle:** Standardization must produce **evidenced derived records**, never replacing source history with an unexplainable result.

### 1.1. The Same Raw Input Can Produce Two Different Canonicals

Suppose after an investigation, the data owner updates the order ID policy:

| Component | Version A | Version B |
| --- | --- | --- |
| `raw_order_id` | `" 00123 "` | `" 00123 "` |
| Policy | Trim, then cast to integer | Trim outer ASCII SPACE only |
| Result | `"123"` | `"00123"` |
| Observation | Risks losing identity | Preserves leading zeros |

If only the "latest" value is stored, you cannot explain why join keys, uniqueness metrics, or prior-period reports shifted. Storing **raw, policy versions, transformation runs, output versions, and links between them** enables v1–v2 impact analysis and proper restatement reporting.

## 2. Four Concepts Easily Conflated

| Concept | Answers Question | Evidence Example |
| --- | --- | --- |
| **Raw preservation** | What was the exact original input? | Raw artifact, byte digest, CSV row, payload/snapshot |
| **Data provenance** | Who/where did the value come from, when, and how? | `source_system`, `source_event_id`, file/offset, source commit ID |
| **Data lineage** | Which steps and source–target links did the data traverse? | `input_record_version_id → transformation → output_record_version_id` |
| **Transformation audit** | Which transformation ran, before/after, and who/what executed it? | `rule_id`, `code_version`, `field_path`, `before/after`, reason |
| **Version history** | Across runs/snapshots, how did results evolve? | `run_id`, `snapshot_id`, `as_of`, `supersedes` |

A column stating `source_system='CRM'` is **not complete lineage**. A log storing `old_value` and `new_value` without record/version IDs is **insufficient to trace a chain of transforms**. A matching hash proves **identical byte representations** under a given algorithm, **not factual correctness**.

### 2.1. "Keeping Raw" Has Multiple Tiers

1. **Raw bytes/artifact:** received file, message, or byte block with encoding metadata, size, and checksum; essential when proving inputs prior to decoding.
2. **Parsed raw record:** record extracted from an artifact by a parser; preserves source character values post-confirmed decoding, alongside `source_locator`.
3. **Normalized/canonical record:** record derived under approved rules.
4. **Published record:** record ready for downstream consumption, potentially filtered, merged, or aggregated at a different grain.

The two raw tiers **do not replace each other**. When UTF-8 decoding fails or CSV quoting/escaping breaks, `parsed raw` has already lost information relative to source bytes. When audits cover parser bugs, retain raw artifacts or equivalent byte evidence under proper security controls.

### 2.2. Keeping Raw Does Not Mean Keeping Forever

Within allowed retention periods, raw data should be **immutable, versioned, and never silently updated**. Still, "immutable raw forever" cannot override privacy regulations, retention schedules, contracts, or valid deletion requests.

- Define **retention windows**, data owners, access permissions, and legal/policy bases.
- Support **controlled deletion** across raw, derived records, indexes, backups, and related evidence per policy.
- Retain **minimal permitted audit metadata**: processed subject refs, deletion task ID, timestamp, reason, and status—never keeping personal values in violation of deletion requests.
- Hashing emails/phones/IDs does not automatically anonymize them: on small domains, attackers can brute-force inputs. Assess risks and enforce access controls.

**Immutability within retention** is a commitment about how corrections occur (creating new versions with audits), not a license to hoard all data indefinitely.

## 3. Lifecycle from Raw to Serving Data

```mermaid
flowchart TD
    A["Source file / event / snapshot"] --> B["Raw artifact + source locator + digest"]
    B --> C["Decode / parse + evidence"]
    C --> D["Parsed raw record version"]
    D --> E["Rules: trim / Unicode / date / numeric / mapping"]
    E --> F{"Evaluation outcome"}
    F -->|"ACCEPT / NORMALIZED"| G["Canonical record version"]
    F -->|"REVIEW / REJECT / ERROR"| H["Quarantine + reason + restricted evidence"]
    G --> I["Uniqueness / completeness / reference checks"]
    I -->|"Pass"| J["Published dataset snapshot"]
    I -->|"Needs action"| H
    E --> K["Transformation events + input/output links"]
    G --> K
    J --> K
    H --> K
    K --> L["Lineage query / metrics / audit / replay"]
```

**Systems need not deploy four separate databases.** These layers represent **logical boundaries**; they can live in object storage, versioned tables, event logs, and result stores. What matters is defining **inputs, outputs, and evidence records** for each operation.

### 3.1. Identifying Keys That Should Stay Separate

| Key | Identifies | Example | Why Needed? |
| --- | --- | --- | --- |
| `source_artifact_id` | Received source file/message/batch | `file-20261209-v1` | Pins raw bytes or snapshot |
| `source_locator` | Record position inside artifact | `file=...;record=218` | Locates exact record even if business ID is missing |
| `source_event_id` | Logical event emitted by producer, if any | `event-8192` | Detects retries/redeliveries |
| `business_key` | Business entity within namespace | `tenant=A;order=00123` | Joins and uniqueness checks per grain |
| `raw_record_version_id` | Immutable parsed raw version | `rawrec-001-v1` | Prevents conflating multiple ingests/fixes |
| `transform_event_id` | One recorded transformation step | `txevent-00017` | Makes every step explainable |
| `canonical_record_version_id` | Standardized output record | `canonrec-001-v2` | Preserves history when policies evolve |
| `run_id` / `attempt_id` | Logical run vs. execution attempt | `run-20261210` / `try-02` | Prevents double-counting on retries |
| `dataset_snapshot_id` | Fixed set of published records | `orders-dwh-20261210-v2` | Reproduces metrics at a point in time |

**Note:** `source_locator` can shift if files are re-compressed or sorted. For long-term proof, combine **artifact ID + byte/record offset + parser version** with source publication metadata. If a source lacks stable event IDs, never pretend it has them: use delivery/record version IDs and document dedup limitations.

### 3.2. Identity and Version Are Not the Same

Order `order_id=00123` remains the same **business entity** across snapshots while passing through **state versions**:

```text
Raw v1:  status = "PAID"
Raw v2:  status = "REFUNDED"
Canonical v1: status = PAID       -- from Raw v1
Canonical v2: status = REFUNDED   -- from Raw v2
```

This is not automatically "two duplicate rows to delete." A **current-state** table holds one current row per key; a **history/event log** validly retains all versions. For reproducibility, keep **source event version, effective date, and recorded time as needed**, not just the order key and latest `updated_at`.

## 4. What Makes a Transformation Contract Complete?

Never specify rules loosely as "clean strings" or "normalize money." A minimum **transformation contract** includes:

| Component | Question | Illustration |
| --- | --- | --- |
| `transform_id` / `rule_id` | Which transformation? | `DQ.ORDER.ID_TRIM_ASCII` |
| `transform_version` | Which logic version? | `1.0.0` |
| `input_dataset`, `input_schema_version` | Which input data? | `orders_raw` v3 |
| `input_field_path` / `output_field_path` | Which attribute is touched? | `$.order_id` |
| `applicability` | When does it run? | Only for partner orders confirming outer whitespace is noise |
| `operation` | Exact transformation? | Trim **U+0020** edges, preserve leading zeros |
| `normalization_policy_version` | Which canonical policy? | `ORDER_ID_POLICY_V2` |
| `null/error_policy` | What on null, parse failure, odd chars? | `MISSING_INPUT`/`REVIEW`/`REJECT` |
| `output_type` and `unit` | Output data type? | `TEXT`; never cast to integer |
| `dependencies` | Which catalogs/mappings are needed? | `status-map-v4`, `currency-meta-v2` |
| `runtime_fingerprint` | What runtime details affect output? | Code commit, JDK/Unicode/tzdb/locale versions |
| `approver`, `effective_from` | Who approved and since when? | Data owner, activation date |
| `evidence_policy` | How to store before/after and sensitive data? | Field diffs without PII leaks, restricted refs |

**Illustrative** configuration (not a mandatory engine format):

```yaml
transform_id: DQ.ORDER.ID_TRIM_ASCII
transform_version: "2.0.0"
field: order_id
input_type: TEXT
output_type: TEXT
applicability:
  source_system: partner-vn-a
operation:
  type: trim_edges
  codepoints: ["U+0020"]
  preserve_leading_zeros: true
outcome_on_missing_input: MISSING_INPUT
outcome_on_unapproved_character: REVIEW
collision_policy: QUARANTINE_GROUP
raw_preservation: restricted_artifact_and_record_version
owner: order-domain
```

**Rule version** differs from **implementation code version**. PostgreSQL and Java might both claim `ORDER_ID_POLICY_V2` while handling Unicode differently; test parity, code fingerprints, and engine logs to catch divergence.

### 4.1. A Transformation Should Return an Explainable Result

Instead of:

```text
String clean(String x)
```

design as:

```text
TransformResult apply(
    RawFieldValue input,
    ApprovedPolicy policy,
    EvaluationContext context
)

TransformResult:
    outcome
    canonical_candidate
    reason_codes
    value_changed
    input_version_id
    output_version_id
    transformation_event_id
    evidence_reference
```

Useful outcomes:

| Outcome | Meaning | Publishable? |
| --- | --- | --- |
| `UNCHANGED` | Eligible input, canonical equals raw under defined comparison | Yes, if other rules pass |
| `NORMALIZED` | Approved transformation, output differs from raw | Yes, after collision and quality checks |
| `MISSING_INPUT` | Field absent, cannot transform | Contract-dependent; usually disallowed for mandatory keys |
| `REVIEW` | Ambiguous/risky case, cannot safely pick output | Do not publish canonical as verified value |
| `REJECT` | Explicit rule violation or unrepresentable | Quarantine per policy |
| `ERROR` | Engine/library/parser crashed | Never treat as verified business defect |
| `NOT_APPLICABLE` | Rule does not apply to this source/field type | Do not count as PASS for this rule |

A single record may be `NORMALIZED` on status yet `REVIEW` on identifier. **Record-level publication gates** must know which fields are mandatory and usable, rather than looking at one arbitrary outcome.

### 4.2. "Unchanged Value" Is Still an Important Event

A step running and returning `UNCHANGED` differs from "the step never ran." Logging events only when values change makes it impossible to:

- Prove a rule evaluated the entire dataset.
- Separate PASS from ERROR/timeout producing no output.
- Measure coverage and version-upgrade impact.

Depending on cost, store **batch-level manifests with counts/checksums** for `UNCHANGED` rows and **row-level details** for modifications/errors, ensuring you can still verify **which records passed through the step** with appropriate confidence. Never infer "every record standardized cleanly" from "no error logs."

## 5. Tracing Every Operation: Transformation Events and Lineage Graphs

Suppose an order row passes through four steps:

```text
raw order:
  order_id  = " 00123 "
  amount    = "1.250.000"
  status    = "paid "
  created_at= "09/12/2026 23:58"

T1: trim ASCII edges(order_id)        -> "00123"
T2: locale-aware parse(amount)        -> 1250000 VND
T3: trim+map status(status)            -> "PAID"
T4: parse datetime using Asia/Ho_Chi_Minh
                                       -> 2026-12-09T16:58:00Z
```

**The result after four steps** is only part of the story. Lineage must let you trace T4, T3, T2, T1, each step's policy version, and **each step's input value**.

A transformation-level event can contain:

```json
{
  "transform_event_id": "tr-20261210-001-004",
  "run_id": "normalize-orders-20261210-a",
  "attempt_id": "attempt-01",
  "rule_id": "DQ.ORDER.CREATED_AT_LOCAL_TO_INSTANT",
  "transform_version": "1.1.0",
  "input_record_version_id": "rec-candidate-001-step3",
  "output_record_version_id": "rec-canonical-001-v1",
  "field_path": "$.created_at",
  "operation": "PARSE_LOCAL_DATETIME_AND_RESOLVE_ZONE",
  "input_value": "09/12/2026 23:58",
  "output_value": "2026-12-09T16:58:00Z",
  "input_format": "dd/MM/yyyy HH:mm",
  "business_zone": "Asia/Ho_Chi_Minh",
  "outcome": "NORMALIZED",
  "reason_code": "PARSED_WITH_APPROVED_SOURCE_ZONE",
  "source_artifact_id": "partner-vn-a-20261209-v1",
  "source_locator": "record:218",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:02:00Z",
  "code_version": "git:approved-commit-id",
  "normalization_policy_version": "DATETIME_PARTNER_V3"
}
```

In production, if values contain PII/secrets, never put raw `input_value`/`output_value` into general logs. Substitute **`input_value_ref` and `output_value_ref`** pointing to an access-controlled evidence store with minimal diagnostic metadata.

### 5.1. Lineage Is a Graph, Not Just One `previous_id` Column

```mermaid
flowchart LR
    A["Raw file F1 / record 218"] --> B["Parsed raw R1"]
    B --> T1["T1: trim order_id"]
    T1 --> C1["Intermediate C1"]
    C1 --> T2["T2: parse amount"]
    T2 --> C2["Intermediate C2"]
    C2 --> T3["T3: map status"]
    T3 --> C3["Intermediate C3"]
    C3 --> T4["T4: parse datetime"]
    T4 --> O["Canonical O1"]
    O --> P["Published snapshot S1"]
    B --> E["Source evidence refs"]
    T1 --> L["Transformation event log"]
    T2 --> L
    T3 --> L
    T4 --> L
```

When **one source row splits into multiple rows**, lineage is **one-to-many**. When **multiple rows aggregate into one sum**, lineage is **many-to-one**. A single `source_record_id` column fails in both cases.

### 5.2. Tracing Merges, Joins, and Aggregations

Suppose a warehouse summarizes orders per day:

```text
source_order_lines:
  order=O-1, line=1, amount=100000
  order=O-1, line=2, amount=200000

published_order_total:
  order=O-1, total=300000
```

Output `total=300000` depends on **both source lines** and the **SUM rule**. Lineage must store **two input→output edges** and the aggregation step ID, or a manifest listing the complete input ID set.

Saving only `source_line_id=1` omits line 2 from audits. Saving only `source_dataset='order_lines'` names the table without proving which rows contributed to the total.

At large scale, you don't have to stuff every ID into one JSON blob: store an **edge table** or input-set manifest in access-controlled storage alongside `input_count`, `input_set_digest`, and `input_set_ref`. Set digests must specify ordering, encoding, canonicalization, and hashing algorithm; never treat hashes as the source of truth.

### 5.3. "Field Changed" Differs from "Record Version Changed"

A step might update **metadata** without changing a field value (e.g., attaching provenance and policy version). Conversely, an update alters `status` while leaving `order_id` intact. Separate:

- **`value_changed`:** before/after field values differ per defined comparison/canonicalization.
- **`record_version_changed`:** output receives a new record version, possibly due to another field or metadata change.
- **`business_state_changed`:** business semantics transitioned, e.g., PAID → REFUNDED.
- **`policy_recalculated`:** re-ran the same raw data with a new rule version, even if output happened to stay unchanged.

Never collapse all of these into `updated=true`; when investigating "who changed the amount?" you need to isolate which step actually changed that field.

## 6. Time and Versioning: Conditions for Reproducibility

A transformation can depend on multiple clocks:

| Timestamp | Purpose | Example |
| --- | --- | --- |
| `event_at` | Which business period the event belongs to | Order created Dec 09 |
| `source_committed_at` | When source committed the change | Partner system commit time |
| `ingested_at` | When warehouse received the data | Pipeline ingested file Dec 10 |
| `valid_from`/`valid_to` | When catalog/mapping was effective | Status code changed meaning Dec 01 |
| `recorded_from`/`recorded_to` | When the system learned of that mapping version | Correction entered retroactively |
| `as_of` | Which versions were visible at check time | Report cut off at 12:00 Dec 10 |
| `evaluated_at` | When the engine executed the check | 12:02 Dec 10 |

When normalizing against a **time-bounded reference table** (e.g., partner status codes), enforce both:

```text
event_at in [valid_from, valid_to)
as_of    in [recorded_from, recorded_to)
```

Half-open intervals `[start,end)` avoid boundary overlaps. When an end timestamp is `NULL` per contract, it denotes open-ended validity. Multiple reference versions matching at the same `event_at`/`as_of` must raise **`AMBIGUOUS_REFERENCE`**, never picking `MAX(updated_at)` arbitrarily.

### 6.1. Why `as_of` Fails When Tables Are Overwritten

If a mapping table keeps only **current values** and gets `UPDATE`d in place, storing `as_of='2026-12-10T05:00:00Z'` in results **cannot reproduce what was read on Dec 10**. You need version history tables, immutable snapshots, or reference CDC logs, while recording the exact applied mapping version ID.

If a source publishes data **after cutoff** carrying an old `event_at`, reports at the earlier cutoff must not retroactively pretend the data had arrived. During backfills, create a **new run or revision** while retaining earlier conclusions.

### 6.2. Replay and Idempotency

A scheduler retry may invoke the same `run_id` multiple times. If each attempt inserts duplicate `transform_event` rows as new defects, dashboards overcount errors.

Strategy:

1. Separate **logical run** from **execution attempt**.
2. Assign a **deterministic `event_id`** to a logical transformation evaluated with the same input version, rule version, field/path, and step; record attempt ID in execution metadata.
3. Enforce unique constraints or safe conditional upserts per event identity **only when payloads match**.
4. If two attempts yield different outputs for the **same logical key**, flag `NON_DETERMINISTIC_REPLAY`/conflict and investigate; **never overwrite one result to mask discrepancies**.
5. When intentionally re-evaluating with a new rule/source version, create a **new event/run/version**; never reuse old IDs to spoof prior runs.

Idempotency does not mean "one row per business ID for all eternity": an order legitimately has multiple source events/versions. Define clear grains for **transform events**, **input record versions**, and **business entities**.

## 7. Reproducibility Requires More Than Code and Raw Data

A typical audit question asks:

> "Why did the Dec 10 report show this amount, whereas today's report shows a different one?"

You need the complete **reproducibility context**:

```text
raw artifact / record version
    + parser / decoder config
    + schema version
    + ordered transformation plan
    + rule/policy version and parameters
    + code build/dependency fingerprint
    + reference snapshot(s) or as-of versions
    + locale/timezone/tzdb/Unicode behavior where applicable
    + cutoff and business scope
    + selected run/attempt and publication snapshot
    = reproducibility context
```

If any step fetches the "latest" exchange rate from an API or calls `now()` without recording **applied values, versions, timestamps, and sources**, re-runs can diverge even with identical raw inputs and code.

Other sources of non-determinism:

- `LIMIT 1` without deterministic `ORDER BY` when reading references.
- Relying on undefined iteration orders of `HashMap`s or file listings.
- Differing default rounding between PostgreSQL and Java.
- String comparisons affected by collation/locale or Unicode runtime versions.
- Aggregating unfinalized input sets subject to late-arriving events.
- Hashing non-canonical JSON serializations (field ordering, numeric formatting, nulls).

**Realistic goal:** reproduce results **within retention bounds and captured dependencies**, verify output digests, and explain variances. For external systems beyond control or data deleted per retention policy, document **reproducibility limits** rather than promising eternal replay.

### 7.1. Digests Do Not Prove Factual Accuracy

`SHA-256(raw_bytes)` or row fingerprints detect modifications since capture. However:

- Matching hashes **do not prove source business data is accurate**.
- Mismatched hashes can stem from **serialization** differences despite identical logical values.
- Hashes of PII still need protection; never treat them as public.
- Document algorithms and canonicalization; never rely on default runtime `hash()` for long-term evidence.
- When authenticating artifact provenance, a plain checksum does not prove sender identity. Use trusted channels, digital signatures, or proper authentication.

## 8. Evidence Model: From Records to Individual Transformation Steps

A three-layer design:

| Layer | Unit | Attributes to Retain |
| --- | --- | --- |
| **Source artifact / raw record** | A file, message, or record version | Source ID, locator, raw ref, byte digest, parser config, ingest metadata |
| **Transformation run/event** | One evaluated step on a field or record | Rule/version, input refs, output refs, outcome, reason, code/runtime, timestamps |
| **Published snapshot / lineage edge** | Output version or input–output edge | Dataset/snapshot, grain, evidence, parent edges, approval/revision |

Example contract storing **one field standardization event**:

```json
{
  "transform_event_id": "txe-000218-order-id-v2",
  "run_id": "orders-vn-20261210-v2",
  "attempt_id": "attempt-01",
  "source_artifact_id": "partner-a-file-20261209-v1",
  "source_locator": "record:218",
  "input_record_version_id": "raw-order-218-v1",
  "output_record_version_id": "canon-order-218-v2",
  "rule_id": "DQ.ORDER.ID_TRIM_ASCII",
  "transform_version": "2.0.0",
  "field_path": "$.order_id",
  "outcome": "NORMALIZED",
  "reason_code": "TRIMMED_APPROVED_EDGE_SPACES",
  "value_changed": true,
  "raw_value_ref": "restricted:raw-order-218-id",
  "canonical_value": "00123",
  "policy_version": "ORDER_ID_POLICY_V2",
  "code_fingerprint": "sha256:approved-build-fingerprint",
  "source_snapshot_id": "partner-a-20261209-final",
  "dataset_snapshot_id": "orders-20261210-published-v2",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:02:00Z"
}
```

Here `code_fingerprint` and `canonical_value` illustrate structure; production uses **real stored artifact/version digests**. For PII or sensitive keys, route `canonical_value` to a restricted store instead of open dashboards.

### 8.1. Metadata Alone Fails Without Resolvable Evidence Paths

`source_artifact_id` must resolve to an accessible artifact/version within authorized permissions. `raw_value_ref` needs verification of existence; if purged by retention, mark `EVIDENCE_EXPIRED` instead of leaving dead links labeled "verified."

When a rule depends on a catalog, record **`reference_snapshot_id` or `reference_record_version_id`** alongside `rule_version`. Writing just `country_codes` does not tell which version ran.

### 8.2. Distinguishing Empty Output from Unpublishable Output

An operation may yield a technically valid empty string `""` that **fails completeness** for an order ID, return `null` due to **missing input**, or withhold **approved output** due to `REVIEW`. Storing only `canonical_value=NULL` conflates all three.

Record explicitly:

```text
outcome = NORMALIZED / MISSING_INPUT / REVIEW / REJECT / ERROR
candidate_value = nullable
publishable_value_ref = nullable
reason_code = ...
evaluation_completed = true/false
```

For example: `raw_order_id="   "` → trims to `""` (candidate). If non-empty keys are required, standardization may report `NORMALIZED`, yet completeness fails (`FAIL`), blocking publication as a valid ID. If normalization lacks context, `REVIEW` blocks publication even when a candidate exists.

## 9. PostgreSQL: Storing Raw Data, Outcomes, and Lineage Edges

The SQL below is a **reference design**, not direct commands for live production systems. PostgreSQL holds **metadata/parsed values**; large raw byte payloads belong in **versioned, access-controlled, retention-managed** object storage referenced via `artifact_uri`/`object_version`. Choose data types and indexes suited for production scale.

### 9.1. Illustrative Schema

```sql
-- PostgreSQL: illustrative schema for test environments only.
CREATE TABLE raw_artifacts (
    artifact_id         TEXT PRIMARY KEY,
    source_system       TEXT NOT NULL,
    artifact_uri        TEXT NOT NULL,
    object_version      TEXT NOT NULL,
    content_sha256_hex  TEXT NOT NULL,
    content_byte_size   BIGINT NOT NULL CHECK (content_byte_size >= 0),
    original_encoding   TEXT,
    captured_at         TIMESTAMPTZ NOT NULL,
    retention_class     TEXT NOT NULL,
    evidence_state      TEXT NOT NULL,
    UNIQUE (artifact_uri, object_version)
);

CREATE TABLE raw_record_versions (
    raw_version_id      TEXT PRIMARY KEY,
    artifact_id         TEXT NOT NULL REFERENCES raw_artifacts(artifact_id),
    source_record_locator TEXT NOT NULL,
    source_event_id     TEXT,
    source_event_version TEXT,
    tenant_id           TEXT,
    business_order_id   TEXT,
    parsed_payload      JSONB,       -- only if policy allows retention
    parser_version      TEXT NOT NULL,
    ingested_at         TIMESTAMPTZ NOT NULL,
    source_committed_at TIMESTAMPTZ,
    UNIQUE (artifact_id, source_record_locator, parser_version)
);

CREATE TABLE transformation_runs (
    run_id              TEXT PRIMARY KEY,
    source_snapshot_id  TEXT NOT NULL,
    output_snapshot_id  TEXT,
    as_of               TIMESTAMPTZ NOT NULL,
    transform_plan_version TEXT NOT NULL,
    code_fingerprint    TEXT NOT NULL,
    reference_manifest_id TEXT,
    run_status          TEXT NOT NULL,
    started_at          TIMESTAMPTZ NOT NULL,
    finished_at         TIMESTAMPTZ
);

CREATE TABLE record_versions (
    record_version_id   TEXT PRIMARY KEY,
    dataset_name        TEXT NOT NULL,
    snapshot_id         TEXT NOT NULL,
    source_record_ref   TEXT,
    payload_ref         TEXT NOT NULL,
    version_created_at  TIMESTAMPTZ NOT NULL,
    publish_state       TEXT NOT NULL
);

CREATE TABLE transformation_events (
    transform_event_id  TEXT PRIMARY KEY,
    run_id              TEXT NOT NULL REFERENCES transformation_runs(run_id),
    input_record_version_id  TEXT NOT NULL,
    output_record_version_id TEXT,
    step_number         INTEGER NOT NULL CHECK (step_number > 0),
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    field_path          TEXT NOT NULL,
    operation_code      TEXT NOT NULL,
    outcome             TEXT NOT NULL,
    reason_code         TEXT,
    value_changed       BOOLEAN,
    before_value_ref    TEXT,
    after_value_ref     TEXT,
    evidence_ref        TEXT,
    evaluated_at        TIMESTAMPTZ NOT NULL,
    UNIQUE (run_id, input_record_version_id,
            step_number, field_path, rule_version)
);

CREATE TABLE lineage_edges (
    transform_event_id  TEXT NOT NULL
        REFERENCES transformation_events(transform_event_id),
    input_record_version_id  TEXT NOT NULL,
    output_record_version_id TEXT NOT NULL,
    relation_type       TEXT NOT NULL,
    PRIMARY KEY (
        transform_event_id,
        input_record_version_id,
        output_record_version_id
    )
);
```

**Keys and limitations explained:**

- `raw_record_versions` binds each parsed raw record to a **specific artifact**, locator, and parser version. If a new parser version extracts a different structure from the same bytes, insert a new parsed version instead of overwriting.
- `record_versions` holds **immutable output versions**. In production, `payload_ref` can point to data tables, objects, or versioned columns; verify permissions and resolvability.
- `transformation_events` identifies one evaluation of **one step/field**. The illustrative unique key suits cases where `run_id` is a single logical evaluation with stable step ordering. Systems with branching/loops or diverging retry outcomes need a richer model.
- `lineage_edges` allows multiple `input_record_version_id`s to feed one output, avoiding forcing many-to-one relationships into a single `source_id` column.
- `input_record_version_id`/`output_record_version_id` on events can reference parsed raw, intermediate, or canonical versions. In production, unify a **central registry across all record versions**, add foreign keys, and enforce consistency between events and edges. This example omits cross-store FKs for brevity.
- `content_sha256_hex` fingerprints the **exact bytes of an object version**, not sender authority or business accuracy. Validate digest format/length and verify object/versions in storage.
- Enforce **insert-only or append-version** semantics via application privileges, audited status transitions, and data protection. DDL alone **does not guarantee immutability** if accounts hold raw `UPDATE/DELETE` permissions.

### 9.2. Writing Events by Run/Attempt to Prevent Double Counting

Suppose `raw-order-218-v1` passes through trimming then monetary parsing. On retry, avoid creating duplicate logical events just because `attempt-01` and `attempt-02` executed the same step.

Sound event-recording pattern:

```sql
-- Example: a deterministic logical transform_event_id assigned by the job.
INSERT INTO transformation_events (
    transform_event_id,
    run_id,
    input_record_version_id,
    output_record_version_id,
    step_number,
    rule_id,
    rule_version,
    field_path,
    operation_code,
    outcome,
    reason_code,
    value_changed,
    before_value_ref,
    after_value_ref,
    evidence_ref,
    evaluated_at
) VALUES (
    'orders-v2:raw-order-218-v1:step-01',
    'orders-vn-20261210-v2',
    'raw-order-218-v1',
    'order-218-after-step1-v2',
    1,
    'DQ.ORDER.ID_TRIM_ASCII',
    '2.0.0',
    '$.order_id',
    'TRIM_ASCII_SPACE_AT_EDGES',
    'NORMALIZED',
    'APPROVED_EDGE_SPACE_REMOVED',
    true,
    'restricted:raw-218-order-id',
    'restricted:canonical-218-order-id-v2',
    'restricted:event-218-step1-v2',
    TIMESTAMPTZ '2026-12-10 12:02:00+07'
);
```

In production, writes should:

1. Use **one atomic transaction** (or recoverable outbox/commit protocol) across events, edges, and output versions to avoid orphaned metadata.
2. Check whether `transform_event_id` already exists; if present with consistent payload, the retry is **idempotent**; if payload differs, raise **`CONFLICTING_REPLAY`** rather than `ON CONFLICT DO UPDATE` hiding differences.
3. Log `execution_attempt_id` and technical status separately to observe retries without inflating logical defect counts.
4. Never embed `evaluated_at` inside the logical ID, or a retry at a later timestamp generates a fresh ID and inflates counts.

### 9.3. Counting Raw Rows Missing Processing Evidence

Given a `run_id` where every raw record requires at least one transform event for `DQ.ORDER.ID_TRIM_ASCII`, use `LEFT JOIN` to catch rows **lacking evidence**:

```sql
WITH raw_scope AS (
    SELECT r.raw_version_id, r.artifact_id
    FROM raw_record_versions AS r
    WHERE r.artifact_id = 'partner-a-file-20261209-v1'
),
status AS (
    SELECT
        r.raw_version_id,
        r.artifact_id,
        COUNT(e.transform_event_id) AS matching_step_events
    FROM raw_scope AS r
    LEFT JOIN transformation_events AS e
      ON e.run_id = 'orders-vn-20261210-v2'
     AND e.rule_id = 'DQ.ORDER.ID_TRIM_ASCII'
     AND e.rule_version = '2.0.0'
     AND e.input_record_version_id = r.raw_version_id
    GROUP BY r.raw_version_id, r.artifact_id
)
SELECT
    COUNT(*) AS expected_raw_records,
    COUNT(*) FILTER (
        WHERE matching_step_events = 0
    ) AS missing_evaluation_evidence,
    COUNT(*) FILTER (
        WHERE matching_step_events = 1
    ) AS exactly_one_evaluation,
    COUNT(*) FILTER (
        WHERE matching_step_events > 1
    ) AS unexpected_multiple_evaluations
FROM status;
```

**Critical limitation:** this assumes step 1 consumes **`raw_version_id` directly**. For step 2, input is an **intermediate version**, so traverse lineage or use a raw-to-run mapping table to measure coverage rather than falsely attaching every step to raw IDs.

If `raw_scope` is empty, counts are 0 yet **do not imply 100% coverage**; check the period's source manifest to distinguish legitimately empty windows from missed ingestion. If a job has status `ERROR`, zero error events never implies success.

### 9.4. Recording Many-to-One Lineage Edges

Two order lines contributing to one total:

```sql
INSERT INTO lineage_edges (
    transform_event_id,
    input_record_version_id,
    output_record_version_id,
    relation_type
) VALUES
(
    'aggregate-order-O1-v1', 'line-O1-1-v1',
    'order-O1-total-v1', 'AGGREGATE_INPUT'
),
(
    'aggregate-order-O1-v1', 'line-O1-2-v1',
    'order-O1-total-v1', 'AGGREGATE_INPUT'
);
```

This assumes `aggregate-order-O1-v1` is already committed in `transformation_events`. Edges cannot be inserted before their parent event. The edges table records **contribution links**, while monetary values and summation logic live in the event rule and input snapshots. If a source line is amended later, output version `order-O1-total-v1` must **continue pointing to the two old versions**, never silently repointed to the new line version.

### 9.5. Tracing Ancestors of an Output

A recursive query surfaces record versions contributing to `order-O1-total-v1`:

```sql
WITH RECURSIVE ancestors (
    record_version_id, depth, visited_path
) AS (
    SELECT
        'order-O1-total-v1'::text AS record_version_id,
        0 AS depth,
        ARRAY['order-O1-total-v1']::text[] AS visited_path
    UNION ALL
    SELECT
        e.input_record_version_id,
        a.depth + 1,
        a.visited_path || e.input_record_version_id
    FROM ancestors AS a
    JOIN lineage_edges AS e
      ON e.output_record_version_id = a.record_version_id
    WHERE a.depth < 20
      AND NOT e.input_record_version_id = ANY(a.visited_path)
)
SELECT record_version_id, MIN(depth) AS closest_depth
FROM ancestors
GROUP BY record_version_id
ORDER BY closest_depth, record_version_id;
```

**This is an exploratory query**, capped at depth 20 to guard against runaway traversal. It does not display the event/rule on each edge or verify every path in branching DAGs; for deep audits, join `transformation_events` and store versioned traversal manifests. A valid lineage graph must be **acyclic without backward temporal dependencies**; build dedicated cycle checks rather than treating the depth cap of 20 as proof of graph validity.

### 9.6. Finding Edges/Events Missing Input or Output Evidence

When all record versions sit in a unified `record_versions` registry, verify:

```sql
SELECT
    e.transform_event_id,
    e.input_record_version_id,
    e.output_record_version_id,
    CASE
        WHEN i.record_version_id IS NULL
            THEN 'MISSING_REGISTERED_INPUT'
        WHEN o.record_version_id IS NULL
            THEN 'MISSING_REGISTERED_OUTPUT'
        ELSE 'OK'
    END AS lineage_integrity_outcome
FROM lineage_edges AS e
LEFT JOIN record_versions AS i
  ON i.record_version_id = e.input_record_version_id
LEFT JOIN record_versions AS o
  ON o.record_version_id = e.output_record_version_id
WHERE i.record_version_id IS NULL
   OR o.record_version_id IS NULL;
```

This query is valid only if **both raw and intermediate versions** are registered in the shared registry. Under Section 9.1's illustrative schema, `raw_record_versions` is a separate table, so running this query directly would **falsely** flag raw versions absent from `record_versions` as errors. Either unify the registry or union the contracted ID tables explicitly. **An integrity check misaligned with the schema produces floods of false positives.**

## 10. PostgreSQL: Tracking Per-Step Transformations and Comparing Policy Versions

### 10.1. Creating Sample Data and Recording Field Diffs

Suppose the owner confirms order IDs in partner A's namespace **may trim only outer ASCII SPACEs**, remaining strings preserving leading zeros. Use a CTE to compute **candidates** without `UPDATE`ing raw:

```sql
WITH raw_input (
    raw_version_id, source_system, raw_order_id, raw_status
) AS (
    VALUES
        ('r1', 'partner-a', ' 00123 ', 'paid '),
        ('r2', 'partner-a', '00123',   'PAID'),
        ('r3', 'partner-a', ' 00456 ', 'waiting '),
        ('r4', 'partner-a', NULL,     'paid ')
),
step1 AS (
    SELECT
        *,
        CASE
            WHEN raw_order_id IS NULL
                THEN NULL
            ELSE btrim(raw_order_id, ' ')
        END AS canonical_order_id
    FROM raw_input
),
evaluated AS (
    SELECT
        raw_version_id, source_system,
        raw_order_id, canonical_order_id,
        CASE
            WHEN raw_order_id IS NULL
                THEN 'MISSING_INPUT'
            WHEN canonical_order_id = ''
                THEN 'REVIEW'
            WHEN raw_order_id IS DISTINCT FROM canonical_order_id
                THEN 'NORMALIZED'
            ELSE 'UNCHANGED'
        END AS outcome
    FROM step1
)
SELECT
    raw_version_id,
    raw_order_id,
    canonical_order_id AS candidate_value,
    outcome,
    raw_order_id IS DISTINCT FROM canonical_order_id
        AS candidate_differs_from_raw,
    'DQ.ORDER.ID_TRIM_ASCII' AS rule_id,
    '2.0.0' AS rule_version
FROM evaluated
ORDER BY raw_version_id;
```

**Result interpretation:**

- `r1`: `" 00123 "` becomes `"00123"`, `NORMALIZED`.
- `r2`: `"00123"` stays unchanged, `UNCHANGED`.
- `r3`: `" 00456 "` becomes `"00456"`.
- `r4`: `NULL` gets `MISSING_INPUT`, never coerced to an empty string.

`candidate_differs_from_raw` is a SQL **change-detection flag**, not permission to publish. In `r4`, `IS DISTINCT FROM` returns `false` because both sides are null, yet the outcome is **not `UNCHANGED`**. Classification must prioritize **missing/ineligible inputs** before comparing values.

### 10.2. Checking Canonical-Key Collisions Post-Standardization

Two differently formatted raw IDs can yield one canonical ID. This query intentionally **deletes no rows** and preserves record references:

```sql
WITH raw_input(raw_version_id, tenant_id, raw_order_id) AS (
    VALUES
        ('r1', 'A', ' 00123 '),
        ('r2', 'A', '00123'),
        ('r3', 'A', '00456'),
        ('r4', 'B', '00123'),
        ('r5', 'A', NULL)
),
eligible AS (
    SELECT
        raw_version_id, tenant_id, raw_order_id,
        btrim(raw_order_id, ' ') AS canonical_order_id
    FROM raw_input
    WHERE tenant_id IS NOT NULL
      AND raw_order_id IS NOT NULL
      AND btrim(raw_order_id, ' ') <> ''
),
groups AS (
    SELECT
        tenant_id, canonical_order_id,
        COUNT(*) AS row_count,
        COUNT(DISTINCT raw_order_id) AS raw_variant_count,
        ARRAY_AGG(raw_version_id ORDER BY raw_version_id)
            AS evidence_raw_version_ids
    FROM eligible
    GROUP BY tenant_id, canonical_order_id
)
SELECT *,
    CASE
        WHEN row_count > 1 AND raw_variant_count > 1
            THEN 'CANONICAL_COLLISION_DIFFERENT_RAW'
        WHEN row_count > 1
            THEN 'DUPLICATE_CANONICAL_ID'
        ELSE 'NO_COLLISION_OBSERVED'
    END AS collision_outcome
FROM groups
ORDER BY tenant_id, canonical_order_id;
```

**Limitations:** identical canonical `00123` across tenants A and B is **not automatically a duplicate** when identifiers are tenant-scoped. Within tenant A, two distinct raw inputs yielding one canonical could be a replay or two accidentally merged entities; consult an authoritative source. `COUNT(DISTINCT raw_order_id)` skips `NULL`, so `eligible` separates missing keys. Never conclude "drop extra rows" without knowing grain and event history.

### 10.3. Comparing Two Policies on the **Same Raw Snapshot**

Compare v1 and v2 **read-only** over the same raw dataset:

```sql
WITH raw_input(raw_version_id, raw_order_id) AS (
    VALUES
        ('r1', ' 00123 '),
        ('r2', '00123'),
        ('r3', ' 00042 '),
        ('r4', '  ')
),
shadow AS (
    SELECT
        raw_version_id,
        raw_order_id,
        -- Assumed buggy v1: casts to bigint, losing leading zeros.
        CASE
            WHEN btrim(raw_order_id, ' ') ~ '^[0-9]+$'
                THEN btrim(raw_order_id, ' ')::bigint::text
            ELSE NULL
        END AS candidate_v1,
        -- Approved v2: trims outer ASCII SPACE only.
        btrim(raw_order_id, ' ') AS candidate_v2
    FROM raw_input
)
SELECT
    raw_version_id,
    raw_order_id,
    candidate_v1,
    candidate_v2,
    candidate_v1 IS DISTINCT FROM candidate_v2
        AS changed_between_policies
FROM shadow
ORDER BY raw_version_id;
```

**This simulates a flawed v1**, not a recommendation to cast IDs to integers. When real data has digit strings exceeding `bigint` bounds, casting crashes; resilient shadow runs should validate length/bounds and return `ERROR/REVIEW` instead of blindly casting. The key takeaway is that policy upgrades **must evaluate against original raw snapshots**. Feeding v1's output (which lost leading zeros) into v2 can never reconstruct `00123` from `123`.

## 11. Java 17+: Standardization with an Evidence Chain

The snippet below illustrates three versioned transforms: ID trimming, ASCII status mapping, and VND amount parsing per approved grammar. For conciseness, inputs are strings; amounts use `BigDecimal`, never `double`. Java records **an event per step**, including `UNCHANGED`, and blocks publication if any required step yields `REVIEW` or `MISSING_INPUT`.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

public class TracedOrderStandardizer {
    enum Outcome {
        UNCHANGED, NORMALIZED, MISSING_INPUT, REVIEW
    }

    record RawOrder(
        String rawVersionId,
        String tenantId,
        String orderId,
        String status,
        String amountText
    ) {}

    record StepEvent(
        String eventId,
        String inputVersionId,
        String outputVersionId,
        String ruleId,
        String ruleVersion,
        String fieldPath,
        Outcome outcome,
        String reasonCode,
        String beforeValue,
        String afterValue
    ) {}

    record Output(
        String rawVersionId,
        String finalVersionId,
        String canonicalOrderId,
        String canonicalStatus,
        BigDecimal amountVnd,
        boolean publishable,
        List<StepEvent> events
    ) {}

    // Trim U+0020 only per the example's order ID contract.
    static String trimAsciiSpace(String value) {
        if (value == null) return null;
        int begin = 0;
        int end = value.length();
        while (begin < end && value.charAt(begin) == ' ') begin++;
        while (end > begin && value.charAt(end - 1) == ' ') end--;
        return value.substring(begin, end);
    }

    static boolean safeOrderId(String value) {
        return value != null
            && value.matches("[A-Za-z0-9-]+");
    }

    static String mapStatus(String rawStatus) {
        if (rawStatus == null) return null;
        String candidate =
            trimAsciiSpace(rawStatus).toUpperCase(Locale.ROOT);
        return Set.of("PAID", "PENDING", "REFUNDED")
            .contains(candidate) ? candidate : null;
    }

    static BigDecimal parseVnd(String rawAmount) {
        if (rawAmount == null) return null;
        String value = trimAsciiSpace(rawAmount);
        // Partner contract: dots strictly denote three-digit groups.
        if (!value.matches(
            "(?:[0-9]+|[0-9]{1,3}(?:\\.[0-9]{3})+)"
        )) {
            return null;
        }
        return new BigDecimal(value.replace(".", ""));
    }

    static Outcome decide(
        String before, String candidate, boolean accepted
    ) {
        if (before == null) return Outcome.MISSING_INPUT;
        if (!accepted) return Outcome.REVIEW;
        return Objects.equals(before, candidate)
            ? Outcome.UNCHANGED : Outcome.NORMALIZED;
    }

    static Output transform(RawOrder raw, String runId) {
        Objects.requireNonNull(raw);
        Objects.requireNonNull(runId);
        Objects.requireNonNull(raw.rawVersionId());

        List<StepEvent> steps = new ArrayList<>();
        String previousVersion = raw.rawVersionId();
        String id = trimAsciiSpace(raw.orderId());
        Outcome idOutcome = decide(
            raw.orderId(), id, safeOrderId(id)
        );
        String v1 = runId + ":" + raw.rawVersionId() + ":step1";
        steps.add(new StepEvent(
            v1, previousVersion, v1,
            "DQ.ORDER.ID_TRIM_ASCII", "2.0.0",
            "$.order_id", idOutcome,
            idOutcome == Outcome.REVIEW
                ? "UNAPPROVED_ID_CHARACTER"
                : "ID_TRIM_CHECK",
            raw.orderId(), id
        ));

        String status = mapStatus(raw.status());
        Outcome statusOutcome = decide(
            raw.status(), status, status != null
        );
        String v2 = runId + ":" + raw.rawVersionId() + ":step2";
        steps.add(new StepEvent(
            v2, v1, v2,
            "DQ.ORDER.STATUS_MAP", "1.0.0",
            "$.status", statusOutcome,
            statusOutcome == Outcome.REVIEW
                ? "UNKNOWN_STATUS"
                : "APPROVED_ASCII_STATUS_MAPPING",
            raw.status(), status
        ));

        BigDecimal amount = parseVnd(raw.amountText());
        String amountCandidate =
            amount == null ? null : amount.toPlainString();
        Outcome amountOutcome = decide(
            raw.amountText(), amountCandidate, amount != null
        );
        String v3 = runId + ":" + raw.rawVersionId() + ":step3";
        steps.add(new StepEvent(
            v3, v2, v3,
            "DQ.ORDER.VND_AMOUNT_PARSE", "3.0.0",
            "$.amount", amountOutcome,
            amountOutcome == Outcome.REVIEW
                ? "INVALID_APPROVED_AMOUNT_FORMAT"
                : "VND_NUMERIC_NORMALIZATION",
            raw.amountText(), amountCandidate
        ));

        boolean publishable = steps.stream()
            .noneMatch(s -> s.outcome() == Outcome.MISSING_INPUT
                || s.outcome() == Outcome.REVIEW);
        return new Output(
            raw.rawVersionId(), v3,
            publishable ? id : null,
            publishable ? status : null,
            publishable ? amount : null,
            publishable, List.copyOf(steps)
        );
    }

    public static void main(String[] args) {
        RawOrder raw = new RawOrder(
            "raw-order-218-v1", "A",
            " 00123 ", "paid ", "1.250.000"
        );
        Output out = transform(raw, "normalize-orders-v2");
        System.out.println(out.publishable()); // true
        System.out.println(out.canonicalOrderId()); // 00123
        System.out.println(out.canonicalStatus()); // PAID
        System.out.println(out.amountVnd()); // 1250000
        for (StepEvent event : out.events()) {
            System.out.println(
                event.ruleId() + " " + event.outcome()
                + " " + event.inputVersionId()
                + " -> " + event.outputVersionId()
            );
        }
        // Every step has its own input/output versions and outcome.
        // Production: use restricted refs for before/after if sensitive.
    }
}
```

### 11.1. Reading the Example Within Proper Scope

- `trimAsciiSpace` strips **only** outer `U+0020`. It never removes NBSP, ZWSP, tabs, or invisible format characters inside IDs; those fail `safeOrderId`, returning `REVIEW`.
- `safeOrderId` is an **illustrative** whitelist for one source. Do not reuse blindly on partner codes allowing underscores, valid Unicode, or other specs.
- `mapStatus` maps only permitted ASCII codes. Production often needs versioned lookups per partner, source state, and effective time.
- `parseVnd` validates non-negative integer strings and dot thousands groups per contract, then constructs `BigDecimal`. It **does not** accept negatives, decimal commas, or currency symbols; if refunds are permitted, adopt a separate policy. The regex allows ungrouped integer digits or exact three-digit dot groups, blocking erratic dots.
- `beforeValue`/`afterValue` are included in events for readability. **In production**, replace them with restricted refs or redacted evidence, especially for PII, account numbers, or tokens.
- IDs `v1,v2,v3` illustrate **logical version nodes**, not necessarily persisting every intermediate payload. Full step-by-step replay requires storing each node's output or enough inputs/formulas to reconstruct it alongside lineage edges.
- Date-time parsing requires its own rule capturing **format, source timezone, offset policy, and tzdb version**. When missing a zone without a contract, return `REVIEW` instead of assuming UTC.
- The code handles one `RawOrder`; large datasets require streaming/partitioning, memory bounds, idempotent evidence writes, and transaction controls.

### 11.2. Same Run Yielding Different Outputs Signals a Bug

Suppose for identical `rawVersionId`, `runId`, rule, and references, attempt 1 of `parseVnd` yields `1250000` while attempt 2 yields `1250`. If dependencies were truly identical, that is an **execution inconsistency** requiring action:

```text
logical_key = (run_id, raw_version_id, step_number, rule_version)
attempt_01.output = 1250000
attempt_02.output = 1250
=> NON_DETERMINISTIC_REPLAY / IMPLEMENTATION_CONFLICT
```

Never resolve this by picking the latest attempt's output. Inspect locales, parsers, configs, reference versions, code builds, and snapshot isolation. If the two attempts actually read different dependencies, the logical key is missing a component—fix the **run/lineage definition** rather than hiding the mismatch.

## 12. DATA_QUALITY Metrics for Traceability and Transformation Coverage

To confirm standardization is truly controlled, observe **both results and explainability**. A pipeline with zero-null canonical outputs still fails auditability if input versions or transform events are missing.

| Metric | Definition | Risk If Ignored |
| --- | --- | --- |
| `expected_input_records` | Raw records in finalized manifest/snapshot | Cannot tell how many source records were lost |
| `evaluated_input_records` | Raw records with a valid logical rule evaluation result | Cannot measure rule coverage |
| `changed_records` | Raw records with at least one approved value transform | Blind to scope of modified data |
| `changed_field_events` | Field-level transform events with `value_changed=true` | One row can alter multiple fields; not row count |
| `review_records` | Records with at least one `REVIEW` needing action | Ambiguous data may leak into publication |
| `reject_records` | Records rejected per policy | Need root causes and impact bounds |
| `evaluation_error_records` | Records hitting technical evaluation failures | Must not count as PASS or confirmed business defects |
| `lineage_complete_outputs` | Outputs traceable to expected inputs and complete manifest | Cannot reproduce certain outputs |
| `unresolved_input_refs` | Source references failing to resolve within active retention | Evidence may be lost/missing |
| `canonical_collision_groups` | Standardized key groups with multiple candidates per grain | Uniqueness/foreign-key hazard |
| `non_deterministic_replay_count` | Logical ops producing different outputs on identical dependencies | Threatens reproducibility |
| `policy_version_distribution` | Record breakdown by transform policy version | Dashboards silently mix incompatible policies |
| `quarantine_backlog_age` | Volume and age of records awaiting owner triage | Breaches remediation SLAs |

### 12.1. Formulas Must Disclose Denominators

Let `N` be raw records in a finalized manifest, `V` be records evaluated by the rule with a conclusion, `C` be records with at least one changed field, `Q` be records with review/reject, and `O` be published output versions. Example metrics:

\[
\text{Evaluation coverage}=\frac{V}{N},\quad N>0.
\]

\[
\text{Changed-input share}=\frac{C}{V},\quad V>0.
\]

\[
\text{Review/reject share}=\frac{Q}{V},\quad V>0.
\]

\[
\text{Lineage-complete published share}
=\frac{O_{\mathrm{lineage\ complete}}}{O},
\quad O>0.
\]

**Limitation:** `changed-input share` does not count "number of transformations." A raw record changing four fields contributes **1 record** to `C`, whereas `changed_field_events` records **4 steps**; never sum those 4 events claiming four raw records changed.

If `N=0`, check the manifest to separate validly empty windows from unready sources. Never report `evaluation_coverage=100%` on zero inputs.

When `ERROR` or `NOT_APPLICABLE` occurs, contracts must define whether they enter `V`. One clean convention:

- `V` includes only `UNCHANGED`, `NORMALIZED`, `REVIEW`, `REJECT`, `MISSING_INPUT` on raw records the rule **was supposed to evaluate**.
- Report `ERROR` separately as `evaluation_error_records`; exclude `NOT_APPLICABLE` from `eligible`.
- `REVIEW` steps are never "publishable completed standardizations" even though technical evaluation finished.

### 12.2. Denominator and Impact Scenario

A batch has **1,000 finalized raw records**. The ID standardization rule applies to 950 records; 50 records from another source are out of scope. Across the 950 records:

- 800 `UNCHANGED`.
- 100 `NORMALIZED`.
- 30 `REVIEW`.
- 15 `MISSING_INPUT`.
- 5 `ERROR`.

Under this example:

| Metric | Calculation | Result |
| --- | --- | ---: |
| Input scope | `1000` | 1,000 |
| Applicable input | `1000 - 50` | 950 |
| Non-technical-error conclusions | `800+100+30+15` | 945 |
| Evaluation coverage on applicable | `945/950` | ~99.47% |
| Changed share on concluded set | `100/945` | ~10.58% |
| Review share on concluded set | `30/945` | ~3.17% |
| Missing input within applicable | `15/950` | ~1.58% |
| Execution error | `5/950` | ~0.53% |
| Not applicable | `50/1000` | 5% |

Never say "100/1000=10% defect records," because `NORMALIZED` is an **approved change**, not automatically an error, while `REVIEW/MISSING_INPUT/ERROR` mean distinct things. Nor should published output counts substitute for expected raw counts when **fan-out** or **aggregation** changes the grain.

### 12.3. SQL Aggregating Rule Results Separating Outcomes and Denominators

Assuming `transformation_events` holds one active outcome per logical step in `run_id`, count **distinct input records** per rule:

```sql
WITH per_input AS (
    SELECT
        run_id,
        rule_id,
        rule_version,
        input_record_version_id,
        BOOL_OR(outcome = 'NORMALIZED') AS has_normalization,
        BOOL_OR(outcome = 'REVIEW') AS needs_review,
        BOOL_OR(outcome = 'REJECT') AS rejected,
        BOOL_OR(outcome = 'ERROR') AS has_engine_error,
        BOOL_OR(outcome = 'MISSING_INPUT') AS input_missing,
        BOOL_OR(outcome IN (
            'UNCHANGED', 'NORMALIZED', 'REVIEW',
            'REJECT', 'MISSING_INPUT'
        )) AS has_business_evaluation
    FROM transformation_events
    WHERE run_id = 'orders-vn-20261210-v2'
    GROUP BY run_id, rule_id, rule_version,
             input_record_version_id
)
SELECT
    rule_id,
    rule_version,
    COUNT(*) AS observed_input_versions,
    COUNT(*) FILTER (
        WHERE has_business_evaluation
    ) AS evaluated_input_versions,
    COUNT(*) FILTER (
        WHERE has_normalization
    ) AS changed_input_versions,
    COUNT(*) FILTER (
        WHERE needs_review
    ) AS review_input_versions,
    COUNT(*) FILTER (
        WHERE rejected
    ) AS rejected_input_versions,
    COUNT(*) FILTER (
        WHERE has_engine_error
    ) AS error_input_versions,
    COUNT(*) FILTER (
        WHERE input_missing
    ) AS missing_input_versions
FROM per_input
GROUP BY rule_id, rule_version
ORDER BY rule_id, rule_version;
```

**Read SQL carefully:**

- The query groups by **the step's input version**, which may be **intermediate**, not automatically the original raw record. To compute `changed_records` across multiple steps, trace back to raw ancestors or use a contracted input-to-raw mapping table.
- `BOOL_OR` flags are **not mutually exclusive** when the same input version runs multiple fields/outcomes. `review_input_versions` + `changed_input_versions` can exceed `observed_input_versions`; never sum flag counts into total defective records.
- `observed_input_versions` covers only inputs with events; it **cannot detect inputs lacking events**. Obtain `expected` denominators from finalized manifests and raw registries, as in Query 9.3.
- `run_status` must be `FINALIZED` (or equivalent) before publishing audit metrics. `RUNNING`, `FAILED`, or aborted jobs may have incomplete event sets.
- Events from **failed attempts** must be excluded or flagged by selected revision; the SQL assumes one active revision per logical step.

## 13. Quality of the Traceability System Itself

Lineage and audit records are **data** too, subject to all DQ dimensions:

| Quality Dimension | Checks on the Traceability System |
| --- | --- |
| **Completeness** | Every published output has full input lineage refs per contract; every run has manifests and code/rule versions |
| **Validity** | Outcomes belong to catalog, timestamps parse, digests match format, refs follow valid structures |
| **Accuracy** | Extract/verify raw bytes against permitted artifacts and source proof; never infer factual accuracy from hashes alone |
| **Consistency** | Events/edges/output versions align; next step's `before` matches prior step's output when policy mandates |
| **Uniqueness** | No two active events share the same logical event key with conflicting payloads |
| **Timeliness** | Audit events/manifests persist prior to publication or audit deadlines |

Suppose `order-218-v2` has a published canonical record yet lacks `transformation_events` because a separate job writes events later. Even if output values look right, **audit coverage fails**. Use transactional patterns, outboxes, or publish gates requiring committed evidence.

### 13.1. Ensuring Unbroken Before/After Chains

For a three-step chain:

```text
Raw R0 --T1--> R1 --T2--> R2 --T3--> R3
```

Checks:

1. `T1.output_record_version_id == T2.input_record_version_id`.
2. `T2.output_record_version_id == T3.input_record_version_id`.
3. Every version exists and its payload/evidence resolves under permissions.
4. Events in the same run use aligned plan/reference versions.
5. Each step modifies only fields permitted by its contract; untouched fields never mutate silently (except allowed metadata/versions).
6. No output version claims **two conflicting transformation histories** without a valid merge/version mechanism.

For multi-input aggregations, never demand a linear chain; model a DAG preserving **all contributing input edges**.

### 13.2. Idempotence and Re-Runnability

Three claims often confused:

- **Transformation idempotence:** `normalize(normalize(x)) = normalize(x)` under the same policy for accepted inputs. Not all business transformations are idempotent—for instance, adding an amount to a running balance on every execution is non-idempotent and needs safeguards.
- **Ingestion idempotency:** retrying the same source event never multiplies published entities/rows unexpectedly.
- **Audit write idempotency:** retrying event/evidence persistence never duplicates logical outcomes or hides conflicts.

These require **three separate test suites**. An idempotent trim helper does not stop a consumer from inserting duplicate rows when redelivering a message.

## 14. Sensitive Data Governance, Retention, and Traceability Access

Recording detailed before/after values can **amplify privacy risk**:

- Person-name standardization may expose raw full names simultaneously across **raw tables, staging, event logs, debug logs, and dashboards**.
- Field diffs may capture phone numbers, emails, addresses, or tokens prior to masking.
- Raw CSVs may hold extra columns outside the business schema yet preserved inside artifacts.
- `source_locator` and `business_key` alone can sometimes identify individuals even without names.

Policies should:

1. **Classify fields** by sensitivity and processing purpose.
2. Store raw/evidence in **encrypted, role/tenant-restricted, access-audited** zones.
3. Put `evidence_ref` in metrics/alerts instead of raw payloads; expose only **field paths, reason codes, code points, deltas, or masked snippets** where appropriate.
4. Define retention across **raw, canonical, events, indexes, caches, backups, and downstream copies**. Never exempt audit copies from valid deletion rules.
5. For valid deletion requests, **propagate deletion/retention limits** across lineage, keeping only permitted status metadata and deletion-audit proof.
6. When using digests/HMACs, govern keys, rotation, and access; **hashes do not prove identity and do not automatically anonymize**.
7. Never write raw passwords/tokens into `before_value`/`after_value` or user-facing exceptions.
8. Gate **reverse lineage queries**: tracing outputs back to raw can also expose sensitive data.

### 14.1. Accurately Reporting Proof Capability After Retention Expiry

Suppose raw bytes were lawfully purged after retention expiry, while transformation event metadata may persist:

```text
raw_evidence_state = EXPIRED_BY_RETENTION
transformation_event_state = AVAILABLE
output_version_state = AVAILABLE
replay_capability = LIMITED
```

Never show a "view full raw" button when the object is gone, or promise exact replay when dependencies are purged. Distinguish:

- **Lineage metadata available:** transformation path and versions are known.
- **Verification evidence available:** authorized users can still open source artifacts.
- **Sufficient for replay:** raw and all required dependencies, code, and runtimes remain intact.

Some systems retain audit metadata longer than raw payloads; follow **approved policies**, rather than unilaterally storing raw forever.

## 15. Operational Workflow When Transformation Issues Arise

```mermaid
flowchart TD
    A["Raw snapshot / artifact + manifest"] --> B["Evaluate ordered rules"]
    B --> C["Transformation events + lineage edges"]
    C --> D["Metrics: outcomes, coverage, collisions"]
    D --> E{"Safe to publish?"}
    E -->|"PASS/approved"| F["Publish canonical snapshot"]
    E -->|"REVIEW/REJECT"| G["Quarantine by field/record"]
    E -->|"ERROR/no evidence"| H["Fail/retry run; do not mark PASS"]
    F --> I["Downstream quality checks"]
    G --> J["Owner inspects raw & policy version"]
    H --> J
    I -->|"Defective old rule"| J
    J --> K["Approve correction / new policy"]
    K --> L["Shadow run on fixed raw snapshot"]
    L --> M["Check collisions, lineage, diff v1/v2"]
    M --> N["Publish new version + issue restatement"]
    N --> O["Keep old results & link remediation"]
```

### 15.1. Never Overwrite When Fixing Defects

Suppose an earlier published version cast `"00123"` to `"123"`. Upon discovery:

1. **Scope:** locate every raw record processed by the buggy rule version using lineage and run metadata.
2. **Confirm:** order-key owner confirms leading zeros must be preserved.
3. **Shadow run:** execute the new rule on **original raw record versions**, never feeding `"123"` as input.
4. **Assess impact:** count changed canonical IDs, collisions, orphaned FKs, revenue report shifts, and downstream joins.
5. **Publish:** emit a new canonical snapshot with `supersedes_snapshot_id` and revision reason.
6. **Reconcile:** verify source/target counts, lineage, completeness/uniqueness, and related contract rules.
7. **Notify downstream:** finalized reports affected require restatement notices; never silently alter prior-period numbers.
8. **Keep audit:** the earlier buggy `NORMALIZED` event remains **evidence of what occurred**, linked to the correction and remediation state.

### 15.2. Alerts Must Provide Actionable Context

Example useful alert:

> `DQ.ORDER.ID_TRIM_ASCII` v2 — partner A Dec 09 snapshot, 20,000 raw records expected; 19,950 evaluated; 100 `NORMALIZED`, 35 `REVIEW`, 5 `ERROR`; 3 canonical collision groups. 40 unsafe records withheld from publication; owner must inspect source refs in restricted store.

These are **illustrative figures**, not universal thresholds. Alerts should carry `as_of`, `source_snapshot_id`, `rule_version`, `run_status`, denominator, owner, severity, and access-controlled evidence links. Never attach full customer raw files inside alert messages.

## 16. Common Design Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `UPDATE` raw directly during cleaning | Destroys original evidence, blocks rollback | Keep immutable raw versions, derive canonical |
| Storing only `last_modified_at` | Unknown which rule ran or before/after values | Transformation events and rule/version |
| Logging only when values change | Cannot measure rule coverage | Events/manifests for `UNCHANGED` too or equivalent coverage proof |
| Storing `source_system` without locator | Cannot find specific source record | Artifact ID, record locator, parser version |
| Using business key as row version ID | Overwrites valid historical versions | Separate business key from record version |
| Single `source_id` on aggregated outputs | Drops inputs on aggregates/merges | Edge tables, input-set manifests |
| Casting IDs to integer to "normalize" | Drops leading zeros, breaks JOINs | Keep `TEXT` when identifiers are strings |
| Using `now()` or live rates on replay | Old runs fail to reproduce | Store `as_of` and reference versions |
| Omitting parser/schema version | Same raw bytes parse differently | Artifact + parser/version + tests |
| Replacing actual values with hashes | Unknown source value, unreadable raw | Digests verify integrity; keep source evidence |
| Hashing PII and calling it anonymous | Predictable on small domains | Classify/restrict access and enforce policies |
| Retries appending identical logical events | Dashboards inflate error counts | Idempotency keys + attempt separation |
| Retries yielding different outputs overwritten via upsert | Masks nondeterminism | Compare payloads/dependencies, raise conflicts |
| Mixing transform event counts with raw record counts | One row editing multiple fields gets double-counted | Measure at distinct grains using scoped distincts |
| Feeding lossy output as raw for v2 | Cannot recover original identifiers | Reprocess from true raw |
| Omitting mapping/source snapshots | Evaluating history under current rules skews past | Versioned/bitemporal references by `as_of` |
| Quarantining and dropping from denominators | Fake-pretty quality metrics | Report target, eligible, review/error, and coverage |
| Ungoverned evidence retention | Data leaks or dead links | Retention, access controls, evidence states |
| Promising eternal replay for everything | Conflicts with purged data/lost dependencies | State true replay capability tier |

## 17. Practice Exercise

### 17.1. Input Scenario

A pipeline receives four records from partner A in the same finalized source snapshot. Active standardization rule `ORDER_ID_POLICY_V2` trims only outer ASCII SPACEs from IDs while preserving leading zeros. Status `paid` maps to `PAID` via an approved catalog.

| Raw Version | Raw Order ID | Raw Status | Raw Amount | Note |
| --- | --- | --- | --- | --- |
| R1 | `" 00123 "` | `"paid "` | `"1.250.000"` | Matches partner parse format |
| R2 | `"00123"` | `"PAID"` | `"1250000"` | Potentially same entity as R1 |
| R3 | `" 00456 "` | `"waiting "` | `"500.000"` | Unmapped status |
| R4 | `NULL` | `"paid "` | `"100.000"` | Missing required ID |

Assume dots denote three-digit thousands groups per contract and currency is integer VND; there is no evidence authorizing merging R1/R2 into one transaction from ID alone. Each raw record has its own `artifact_id`, `source_locator`, and `raw_version_id`.

### 17.2. Questions

1. For R1, list each step to execute and record **before/after, rule ID/version, outcome, input/output version refs**.
2. If rule v1 cast IDs to integer, R1 would become `"123"`. Why **must** v2 never take `"123"` as input to try recovering `"00123"`?
3. For R3, should we auto-map `waiting` to `PENDING` because they "seem synonymous"? Which outcome fits when lacking an authoritative mapping?
4. For R4, the `value_changed` flag on ID may be false—why must it return `MISSING_INPUT` rather than `UNCHANGED`?
5. R1 and R2 share canonical order ID `00123`. Is this a **canonical-key collision**, a **duplicate business entity**, or an investigation candidate? What extra facts are needed?
6. If two line items `L1=100000` and `L2=200000` contribute to total `300000`, how many input edges does the output lineage need? When one line changes, how do you know which outputs to recompute?
7. Run A and Run B use identical raw and rule versions, yet B picks up an updated mapping table. Which dependency difference must the two runs store to stay reproducible?
8. Out of 950 applicable records, there are 800 `UNCHANGED`, 100 `NORMALIZED`, 30 `REVIEW`, 15 `MISSING_INPUT`, and 5 `ERROR`. Compute evaluation coverage and changed share over the concluded set.
9. Explain the difference between `changed_records` and `changed_field_events` when 10 raw records have 27 field edits total.
10. Once v2 is approved, should you **UPDATE canonical v1 rows directly** or emit a new snapshot/version? How do you publish history and link corrections?
11. Why doesn't `SHA-256(raw_bytes)` prove `amount_vnd` is factually true? Which sources are required to assess accuracy?
12. When raw artifacts lawfully expire past retention while event metadata persists, how should the system present **lineage** and **replay capability**?
13. A job retries 3 times and inserts duplicate transform events. Can `COUNT(*)` report "3 errors"? How should identity/attempts be designed?
14. Write SQL to find raw versions **lacking** an ID-trim event in the current run, then distinguish a validly empty window from a job that failed to run.
15. Design test cases for `NFC`, Unicode spaces, leading-zero IDs, zoneless timestamps, null inputs, ambiguous reference mappings, collisions, and one-to-many outputs.

### 17.3. Guiding Answers

- **R1:** trim ID `" 00123 " → "00123"`, map status `"paid " → "PAID"`, parse amount `"1.250.000" → 1250000` VND. Each step logs its event/rule and version; intermediate values are stored or reconstructible.
- **R2:** ID `"00123"` unchanged; status `PAID` unchanged; amount `"1250000"` parses into numeric with exact type/unit.
- **R3:** ID trims; `waiting` lacks an approved mapping → `REVIEW/UNKNOWN_STATUS`, **never** infer `PENDING`; do not publish canonical records when required fields remain unverified.
- **R4:** NULL ID → `MISSING_INPUT`. `null→null` not changing does not mean the rule passed.
- **R1/R2:** shared canonical ID is an **identity-conflict candidate** within that tenant/snapshot; inspect grain, event IDs, source versions, retries, and receipts/manifests before merging or dropping rows.
- **Aggregate:** output needs **two edges** from L1 and L2 plus the aggregation transform/event. When L1 receives a new version, impact-query lineage to find every output referencing the old L1 version.
- **Run/version:** record mapping/reference snapshots or valid/recorded versions; identical code with different references produces different outputs, which is not nondeterminism if the run contract permits updated references.
- **Metrics:** `(800+100+30+15)/950 = 945/950 ≈ 99.47%` evaluation coverage on applicable; `100/945 ≈ 10.58%` changed share on concluded set. Report the `5` `ERROR` rows separately.
- **Rows vs. field events:** 10 modified raw records spanning 27 field edits → `changed_records=10` and `changed_field_events=27`, never mixing grains.
- **Correction:** retain raw and v1 results, run v2 into a new snapshot/version, record `supersedes` and remediation links, and verify downstream joins/uniqueness prior to publication.
- **Digests and accuracy:** digests prove raw bytes remained unchanged; proving monetary amounts true requires receipts, ledgers, or authoritative sources matching semantics and timestamps.
- **Retention:** metadata may survive after raw expires → the transformation path is known, **do not promise full replay**; comply strictly with deletion workflows.

## Implementation Checklist

- [ ] Distinguished **grain, business key, and record version ID**; never used `row_id`/`ingest_at` as business keys.
- [ ] Recorded raw artifacts/versions, source locators, parser/decoder configs, and evidence states before standardization.
- [ ] Prohibited overwriting raw via `TRIM`, `CAST`, `UPPER`, or new mappings.
- [ ] Approved rules per field and source; stored `rule_id`, `rule_version`, policy, references, and temporal context.
- [ ] Returned explainable outcomes separating `UNCHANGED/NORMALIZED/MISSING_INPUT/REVIEW/REJECT/ERROR/NOT_APPLICABLE`.
- [ ] Preserved input→transform→output links for **every step**; used DAGs/edge tables for many-to-one or one-to-many.
- [ ] Stored `as_of`, source/reference snapshots, code/runtime builds, and all dependencies affecting output.
- [ ] Separated logical runs and execution attempts; enforced idempotency and caught nondeterminism on retries.
- [ ] Blocked output publication when mandatory evidence was missing or critical `REVIEW/ERROR` states remained.
- [ ] Measured expected raw, rule coverage, changed records, field events, review/error counts, and lineage-complete outputs with clear denominators.
- [ ] Checked canonical-key collisions, uniqueness, and referential integrity prior to merging or updating keys.
- [ ] Maintained resolvable `before/after` or restricted evidence refs; omitted sensitive payloads from public logs.
- [ ] Audited immutability during retention, access controls, retention schedules, and lawful data deletion propagation.
- [ ] Shadow-ran policy updates on **the same raw snapshot**, compared v1–v2 outputs/metrics, and tested SQL–Java parity.
- [ ] Published new snapshots with `supersedes` and remediation history instead of silently altering closed reports.
- [ ] Avoided treating checksums/hashes, standardized strings, or multi-source matches as automatic proof of accuracy.
- [ ] Verified audit coverage and reported replay limits whenever evidence expired or was lawfully deleted.

## Key Takeaways

**Preserving raw data and tracing every transformation** is the prerequisite for responsible data standardization: raw data carries **source, version, and evidence**; every transformation carries **input, output, rule, version, reason, outcome, and timestamp**; published data carries a **lineage trail back to every truly contributing input**. That makes it possible to detect when standardization stripped leading zeros from IDs, misparsed timestamps, merged keys without grounds, or replayed the wrong reference version. In the **DATA_QUALITY** module, SQL and Java execute the mechanics, while **transparent denominators, auditability, access controls, proper retention, and unhidden revision histories** make data genuinely trustworthy to use and recover.
