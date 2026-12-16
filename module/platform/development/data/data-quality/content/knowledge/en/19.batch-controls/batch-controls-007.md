# Detecting Schema Drift and Semantic Drift in Source Data

An order source keeps emitting valid JSON, `amount_minor` remains an integer, the record count is complete, and the pipeline throws no errors. Yet after a deployment, the source changes the meaning of `amount_minor` from **net amount used for settlement** to **gross amount including tax**. A check suite watching only field names and data types lets the batch pass, while financial reports can end up systematically wrong.

In another change, the source adds an optional `promotion_code` field. The data structure changed, yet consumers reading only the legacy fields can keep running safely if the contract permits it and no security risk arises. **Not every structural change causes a failure; not every semantic change alters the structure.**

The lesson **"Detecting Schema Drift and Semantic Drift in Source Data"** belongs to the **Batch Controls** chapter of the **DATA_QUALITY** module. In this module, data quality is assessed across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than format checks alone. Learners practice data profiling, defining rules and metrics, detecting anomalies, handling error records, monitoring pipelines, and building controls in **SQL/PostgreSQL and Java**.

> **Principle:** Structural checks answer **"can the data be parsed in the expected format?"** Semantic checks answer **"does this value still carry the same meaning for consumer use?"** Both questions require **separate contracts, evidence, and control gates**, tied to the exact same batch snapshot.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **schema drift**, **semantic drift**, **distribution drift**, a **data-quality incident**, and an **approved business change**.
2. Design a **schema contract** and a **semantic contract** with versions, grain, scope, effective time, units, and owners.
3. Detect added, removed, or renamed fields, type changes, required/optional shifts, nested path changes, enums, decimal precision, and timestamp format changes.
4. Detect silent changes in **monetary definitions, status codes, units, timezones, business keys, NULLs, population scope, and metric formulas**.
5. Evaluate **backward/forward compatibility** per consumer instead of assuming a new schema is inherently good or bad.
6. Place checkpoints at **intake, staging, and output**, prioritizing business invariants and key-level reconciliation.
7. Distinguish statistical signals (ratios, distributions, anomalies) from **evidence verifying meaning**.
8. Write PostgreSQL queries to manage schema contracts, profile JSON batch fields, diff structures, and reconcile amounts against an authoritative source.
9. Write Java 17+ code to aggregate checks into **PASS, READY_WITH_LIMITATIONS, BLOCK, and UNKNOWN** without silently ignoring missing evidence.
10. Design change-approval workflows, dual-read/dual-write, canary rollouts, replay, restatement, monitoring, and worked exercises.

## 2. Nature of Different Change Types

| Change Type | Example | Typically Detected By | Default Conclusion |
|---|---|---|---|
| **Schema drift** | `amount_minor` from number to string | Schema diff, type profiling | Needs compatibility/parser review |
| **Schema drift** | Adding optional `promotion_code` | Field-set diff, field descriptor | Potentially allowed under contract |
| **Schema drift** | Removing required `currency_code` | Required-field check | Usually BLOCK |
| **Semantic drift** | `amount_minor` from net to gross | Semantic contract, ledger/reference | Not detected by JSON type alone |
| **Semantic drift** | `PAID` changes from captured to payment-request-created | Status taxonomy/effective date | Legacy consumers may misread |
| **Semantic drift** | `event_at` shifts from UTC event time to local server time | Time contract, cross-check | Can corrupt ordering and SLAs |
| **Distribution drift** | `CASH` drops from 60% to 20% | Data profiling, TVD, PSI | Signal, not proven error |
| **Operational/source scope** | One partition drops while remaining rows match schema | Manifest/key reconciliation | Missing data, not schema drift |
| **Approved change** | Launching a new payment method | Change approval + enum mapping | Needs versioning, not auto-labeled error |

**Schema drift** is a change in the shape, type, or readability of data. **Semantic drift** is a change in the meaning consumers assign to a value, formula, domain, timestamp, or entity population. **Distribution drift** is a statistical shift in observed values; it can hint at semantic drift, yet it **does not prove** semantic drift.

### 2.1. Distinguish "No Change Detected" from "No Change Occurred"

A structural check sees only:

```json
{
  "event_id": "E101",
  "amount_minor": 110000,
  "currency_code": "VND"
}
```

If the contract specifies only that `amount_minor` is a JSON number, this record **passes structurally**. To know whether 110,000 means **net**, **gross**, **post-discount amount**, **pre-refund amount**, or **minor units of which currency**, you need a semantic contract and independent evidence.

### 2.2. Why Semantic Errors Are More Dangerous Than Many Structural Errors

Obvious structural defects like a missing required field usually break the parser or intake gate. Changing the meaning of a field that stays type-valid can **slip cleanly through parsing, normalization, table loading, and dashboards**. Figures become systematically wrong and hard to spot without:

- versioned business definitions;
- business invariant checks;
- reconciliation against an independent reference source;
- distribution profiling and unexpected-shift alerts;
- domain-owner rulings on effective dates for changes.

Do not wait until wrong dollar amounts show up on executive reports to trace back a source change.

## 3. Running Example: Minor Schema Change, Severe Semantic Change

Suppose source `ORDER_API` sends a batch of **10,000 orders**, each with the same illustrative values:

| Attribute | Contract v1 | New Batch After Deployment |
|---|---|---|
| `event_id` | Required string, unique per source | Unchanged |
| `amount_minor` | Integer; **net amount for settlement** | Integer; **gross amount including tax** |
| `currency_code` | `VND`, required | `VND`, unchanged |
| `status` | `PAID` means payment confirmed | Unchanged in this example |
| `promotion_code` | Did not exist | Added nullable/optional field |
| `tax_minor` | Ledger tracks 10,000 VND/order separately | Not broken out by source via `amount_minor` |

Assume **no refunds, extra fees, or discounts**, and an authoritative ledger confirms per order:

```text
net_amount_minor   = 100000 VND
tax_minor          =  10000 VND
gross_amount_minor = 110000 VND
```

The old batch held `amount_minor = 100000`; the new batch holds `amount_minor = 110000`, while the Finance consumer **still interprets it as net**. This example is deliberately simplified to check arithmetic; **in production never assume `gross - tax = net`** when fees, refunds, rounding, or other components exist.

### 3.1. Two Distinct Signals

**Structural signal:** the new field `promotion_code` appears. This is **`EXTRA_FIELD`**; it can be compatible for readers that ignore extra fields, provided security/PII controls pass.

**Semantic signal:** `amount_minor` keeps its name and type while changing meaning. Schema checks may report no error, yet per-`event_id` reconciliation against the net ledger flags **10,000 key mismatches** in this illustrative batch.

Totals:

\[
\begin{aligned}
\mathrm{Net}_{\mathrm{ledger}}
 &=10{,}000\times100{,}000
 =1{,}000{,}000{,}000\ \text{VND},\\
\mathrm{Amount}_{\mathrm{source,new}}
 &=10{,}000\times110{,}000
 =1{,}100{,}000{,}000\ \text{VND}.
\end{aligned}
\]

The discrepancy is **100,000,000 VND**, or **10% above the ledger net total**. Observing a 10% increase **is not enough to prove tax is the cause**: promotions, population shifts, JOIN bugs, or other factors could also explain it. Decisive proof comes from **contract definitions, release tickets, and per-key/unit reconciliation**.

### 3.2. Per-Consumer Decision

| Consumer | Fields Needed | Risk | Illustrative Decision |
|---|---|---|---|
| **FINANCE_SETTLEMENT** | `amount_minor` as net, reconciled per order | Wrong settlement | **BLOCK**; cannot interpret new amount as net |
| **OPS_ORDER_COUNT** | Only `event_id`, `status`, counting orders under same definition | Can proceed if source is complete, status holds, and invalid fields are withheld | **READY_WITH_LIMITATIONS** after approval + safe projection only |
| **DATA_EXPLORATION** | May inspect new schema | Needs version label and caveats on amount interpretation | Labeled exploratory use only; excluded from official monetary reports |

**Never "relax" the Finance contract just to clear the gate.** If the business genuinely switches to gross, publish a new field or semantic version, migrate consumers with testing, and preserve net definitions for consumers that require net.

## 4. Two Contracts: Schema Contract and Semantic Contract

### 4.1. Schema Contract Describes Shape

Example:

```yaml
dataset_id: orders
source_system: ORDER_API
schema_version: orders-json-v2
format: json-object
fields:
  event_id:       {type: string, required: true}
  order_id:       {type: string, required: true}
  amount_minor:   {type: integer, required: true}
  currency_code:  {type: string, required: true}
  status:         {type: string, required: true}
  promotion_code: {type: string, required: false}
additional_fields_policy: reviewed-optional-only
```

A schema contract must specify **nested paths**, field names/casing, JSON types, parsing rules, nullability, lengths, decimal scales, requiredness, enums, and extensibility. On PostgreSQL JSONB, `jsonb_typeof` returns `number` for both integers and decimals; therefore you also need **integer/precision validation**, not type checks alone.

### 4.2. Semantic Contract Describes Meaning

```yaml
dataset_id: orders
semantic_version: orders-finance-v1
grain: (tenant_id, source_system, event_id)
event_id_meaning: source-immutable-event-identifier
amount_minor:
  meaning: net_settled_amount
  unit: VND_minor
  currency_source: currency_code
  rounding: exact_integer_minor_units
  tax_policy: tax_excluded
  refund_policy: approved-business-rules
status:
  PAID: funds-captured-and-confirmed
time:
  event_at: business-event-time-UTC
effective_from: 2026-01-01T00:00:00Z
consumer_owner: finance-data-owner
```

This is an **illustrative content template**, not a config file created by this task. Each `meaning` value must match the actual producer and consumer agreement.

### 4.3. Essential Metadata

1. **Dataset/source/tenant** and population selection rules.
2. **Grain and business key**: one order, one order line, an update event, or a monetary transaction?
3. **Schema version** with full field list and nullability.
4. **Semantic version** and business glossary/calculation definitions.
5. **Unit/precision/currency** and effective time range.
6. **Enum/taxonomy/reference version** and temporal mappings.
7. **Null/default policy**: do `NULL`, `0`, and `UNKNOWN` mean different things?
8. **Security and purpose**: could a new field carry PII; is reading/storing it authorized?
9. **Compatibility policy** per consumer.
10. **Evidence**: manifest, source release ticket, domain approval, and descriptor hash.
11. **Time semantics**: timezone, event time, processing time, and late-data SLAs.
12. **Owner, effective date, deprecation, and rollback plan**.

A contract lacking a business definition for monetary fields cannot prove **semantic accuracy** even if every field type checks out.

## 5. Versioning and Compatibility: What Changed and Who Breaks?

### 5.1. Backward and Forward Compatibility

In producer/consumer communication:

- **Backward compatibility (new reader reads old data):** a new reader/application version can still process data produced under the old contract.
- **Forward compatibility (old reader reads new data):** an old reader can still process data produced under the new version.
- **Full compatibility:** both directions within declared bounds and constraints.

Always specify **which reader/writer**, which format/registry, and how unknown fields, defaults/nulls, and enum validation behave. These terms mean little without naming the **specific consumer policy**.

### 5.2. Typical Change Matrix

| Change | Potentially Compatible? | Key Condition | Warning |
|---|---|---|---|
| Add optional field | Usually yes, for readers ignoring unknown fields | No sensitive data leaked; clear null/default behavior | Strict readers may still fail |
| Add required field | New reader reads old data only with migration/default | Proper defaults or backfill | Do not blindly claim backward compatible |
| Remove optional field | Possibly, if unused by consumers | Usage inventory and approved defaults | Readers expecting the field will fail |
| Remove required field | Usually breaking | Consumer/schema updates needed | BLOCK without migration |
| `integer → string` | Not automatically compatible | Versioned parser and conversion rules | Data loss or precision errors |
| `int32 → int64` | Depends on format/reader domain | Can old readers handle large values? | Potential overflow |
| Rename field | Breaking without alias/migration | Dual-read and timeline | Can undercount or merge wrongly |
| Enum adds `REFUNDED` | Depends on how readers handle "unknown enum" | Effective-date rules, safe fallback | Never map arbitrarily to `PAID` |
| Change `amount_minor` net → gross | **Semantically breaking** despite identical shape | New semantic version and consumer migration | Schema score may still PASS |
| Change timezone/timestamp origin | **Semantically breaking** | Approved canonical instant/UTC mapping | Latency and windowing break |
| Change grain event → order | **Breaking on population/keys** | Rebuild metrics and reconciliations | Fake duplicates or missing counts |

**Never judge compatibility by field names alone.** Changing a numeric field from "cents" to "dollars" or from "net" to "gross" is a breaking contract change even though its JSON type stays `number`.

### 5.3. Semantic Version Separate From Schema Version

A single deployment can:

- Bump `schema_version` **without** changing semantics: adding optional `promotion_code`.
- Bump `semantic_version` **without** changing schema: switching `amount_minor` from net to gross.
- Bump both: splitting `amount_minor` into `net_amount_minor` and `gross_amount_minor`.
- Bump neither despite altering meaning: **undeclared drift**, caught only by invariants and evidence.

Thus, **comparing declared versions is only one layer**. A producer forgetting to bump a version does not erase the underlying change.

## 6. Checkpoint 1 — Intake: Source Shape and Manifest

At the first boundary, prioritize checking **evidence trustworthiness** before analyzing payloads.

### 6.1. What to Know Before Parsing

```text
batch_id, source_system, tenant_id
expected_unique_events / source manifest
source_snapshot_id, window_start/end
declared_schema_version, declared_semantic_version
content_type, format, encoding, compression
producer_build, deploy_id, release_ticket
source_watermark, manifest_closed, manifest_verified
raw_body_hash / signed checksum, as_of
```

If an unexpected field appears after a release, `producer_build` and `release_ticket` speed up root-cause tracing. If the source omits a manifest, **never report `coverage = 100%` because `observed = observed`**.

### 6.2. Message/File-Level Checks

- Are JSON/CSV/Avro/Parquet readable with the expected encoding/version?
- Are columns missing/duplicated, keys case-mismatched, or nested paths altered?
- Did CSV header order, delimiter, quoting, or escaping change?
- Does JSON contain duplicate object keys or keys colliding across case?
- Do existing/new fields share a name yet differ in type, scale, or nullability?
- Are the schema ID/registry entry and **descriptor fingerprint approved**?
- Did broker/file retries emit **multiple event IDs or conflicting payloads**?
- Does the source file belong to the expected partition, cutoff, snapshot, and tenant?

**PostgreSQL JSONB note:** JSONB normalizes certain details and discards parts of the raw payload (such as key order, numeric token formatting, and duplicate object keys). To investigate parser/schema drift accurately, retain **raw bytes or immutable object storage + hash**; do not treat `jsonb` as sufficient standalone origin evidence for all forensic audits.

### 6.3. Fingerprints Require a Stable Canonical Definition

A sound fingerprint canonicalizes the descriptor:

```text
field path, declared type, required/optional
nullability, precision/scale, nested structure
array item schema, enum constraints
format-specific properties
```

Sort and normalize in a **versioned manner** before hashing. A differing hash triggers a diff inspection; never log only `hash_mismatch` without identifying which field changed. Identical hashes do not prove identical semantics when the descriptor **carries no business meaning**.

### 6.4. Checkpoint 1 States

| Condition | Suggested State |
|---|---|
| Manifest/schema version backed by evidence, required fields present, valid types | `PASS_RECEIPT_SHAPE` |
| Approved additive optional field appears without impacting readers | `WARN_ADDITIVE_FIELD`, proceed under control |
| Required field missing or type cannot safely convert | `BLOCK_SCHEMA` |
| Producer declares an unapproved version | `BLOCK_UNAPPROVED_CONTRACT` or `UNKNOWN` per cause |
| Unreadable payload or conflicting identities | `BLOCK_RAW_INTEGRITY` |
| Missing manifest/schema descriptor or batch not sealed | `UNKNOWN_CONTRACT/NOT_FINAL` |

CP1 can **PASS shape** even when `amount_minor` switched from net to gross; evaluation must continue through CP2 and CP3.

## 7. Checkpoint 2 — Staging: Checking Contracts and Business Invariants

Staging converts raw inputs into typed canonical values, binds versions, and evaluates rules.

### 7.1. Parse Exact Types and Domains

For `amount_minor`, for example:

- JSON type must be `number` per contract.
- Value must be an **integer** in the allowed domain; `1.25` must never be silently truncated to `1`.
- Unit `VND_minor` is confirmed; never confused with VND whole units, thousands, or USD cents.
- `NULL` differs from `0`; zero may be valid depending on transaction type.
- Constraints linking amount, tax, discount, and refund carry formulas and effective dates.
- Codes like `status`, `currency_code`, and `merchant_type` resolve against versioned taxonomies/references.
- `event_id`/`order_id` respect the defined grain; multiple CDC events per order may be valid.

**Successful parsing does not prove business invariants hold.**

### 7.2. Invariants That Catch Semantic Drift

Examples:

| Invariant | Required Data | Signal |
|---|---|---|
| `source_amount_net = ledger_net` by `event_id, currency` | Authoritative ledger | Gross/net swapped, monetary error |
| `status = PAID` only with confirmed capture event | Payment/reference events | Status meaning changed |
| `event_at` reflects a valid UTC instant | Event log/clock reference | Timezone or definition shift |
| `unit_price × quantity ± adjustments = total` | Source components, rule version | Total interpretation changed |
| `canonical_enum(code, event_at)` resolves uniquely | SCD/reference mapping | New code or broken mapping |
| `country_code` active in master reference on business date | Master reference data | Code or format shift |
| `event grain` and key uniqueness stable | Source IDs/CDC metadata | Population definition changed |

**The reference source must be genuinely independent.** If the net ledger was itself derived from the suspect `amount_minor` column, both sides match merely by **being wrong together**, proving nothing about semantic correctness.

### 7.3. Check Time-Effective References

If `PAID` changed meaning on Dec 01, events on Nov 20 and Dec 05 may need different mappings. Join using **event time / business-effective time** per contract; never join against `NOW()` and silently rewrite history.

If two SCD rows match the same event, return `AMBIGUOUS_REFERENCE` rather than using `LIMIT 1` to pick arbitrarily or multiplying rows.

### 7.4. Monitor the Quality of Measurement Itself

A semantic check can return:

- `PASS`: sufficient reference exists, compared at the same grain, unit, currency, and effective date.
- `FAIL`: invariant confirmed violated, identifying exact mismatched keys/values.
- `UNKNOWN`: reference absent, ambiguous mapping, or insufficient evidence.
- `NOT_APPLICABLE`: invariant excluded by approved policy.

Never turn `UNKNOWN` into `PASS` simply because comparison data is missing. For Finance, missing a ledger key for a transaction normally **prevents release**, even if grand totals look plausible.

## 8. Checkpoint 3 — Output: What Meaning Does the Reader Actually Receive?

A batch with a valid schema and passing staging checks can still fail at output if:

- Consumers read `amount_minor` as net settlement while the source switched to gross.
- An analytics table defaults `UNKNOWN` status codes into `PAID` due to a missing enum entry.
- An ETL switches milliseconds to seconds while keeping column name `latency_ms`.
- A producer adds a sensitive field and downstream exports use `SELECT *`.
- An adapter casts/rounds values, dropping decimals, currency, or timezone.
- A JOIN multiplies rows and monetary sums even though the source sent one event.

CP3 must verify **output aligns with the specific consumer contract**, not merely that "output matches staging."

### 8.1. Consumer-Specific Gates

| Gate | Finance | Ops Count-Only |
|---|---|---|
| Complete source keys and unique event grain | Mandatory | Mandatory at approved threshold |
| Compatible reader/adapter schema | Mandatory | Mandatory |
| `amount_minor` preserves net meaning | **Mandatory** | Column unused |
| Per-key net mismatches | **0** | Must exclude/not compute unverified amounts |
| `status` preserves capture-confirmed meaning | Mandatory if filtering monetary totals | Mandatory if counting PAID orders |
| Does new field contain PII? | Check permissions/classification | Check permissions/classification |
| Provisional publication | Usually disallowed for settlement | Possible with owner, disclosure, expiry |

For Ops, **"does not use amount" must be enforced via projection/API contract**, not just a wiki note. If dashboards retain a full-table export button, the wrong field can still be used silently, so it cannot be considered safe.

## 9. Statistical Semantic Detection: Signals, Not Verdicts

When a complete ledger is unavailable, profiling surfaces suspicious shifts:

- **NULL/missing rate:** a field exists yet becomes 80% NULL after deployment.
- **Distinct/top-k/entropy:** new status codes appear, legacy codes vanish, `UNKNOWN` spikes.
- **Minimum/maximum/percentiles:** amounts jump uniformly by 10%, timestamps shift hours, units scale by 100×.
- **PSI/TVD/KS:** distributional shift on the same population; zero-count bin handling must be explicit.
- **Ratio invariants:** `gross/net`, `tax/net`, `amount/unit_price` within appropriate segments.
- **Cross-field consistency:** e.g., `status = REFUNDED` while `refund_amount_minor = NULL`.
- **Business-key/record-volume drift:** source shifts from one event/order to multiple events/order.

### 9.1. Rule Out Population and Seasonality Shifts First

A promotional campaign can lift median amount. If the source concurrently shifts tenants, sales channels, seasonality, or payment mixes, **distributions can shift with zero semantic change**.

Before concluding semantic drift, confirm:

1. Identical source, tenant, event type, business cohort, and grain.
2. Identical window length; finalized batch with complete manifest.
3. Identical rule/reference versions, or policy-adjusted normalization.
4. No record multiplication or loss from retries, CDC, or JOINs.
5. No mixed currencies, units, or timezones.
6. Independent corroboration: contract, release notes, reference data, ledger, or domain review.

### 9.2. Example: A +10% Shift Alone Does Not Prove Meaning Changed

Simplified example:

```text
Baseline: 10,000 events × 100,000 net = 1,000,000,000
Current:  10,000 events × 110,000 sent = 1,100,000,000

Observed shift = (1,100,000,000 / 1,000,000,000) - 1
               = 10%
```

Hypotheses to test: gross tax-inclusive amounts, genuine price increases, population mix shift, wrong currency mapping, multiplied events, or unit changes. **Only after verifying per-key meaning and contract definitions** can you confirm a semantic error.

### 9.3. Metrics to Report Together

```text
source_snapshot_id, batch_id, baseline_id
expected_rows, observed_unique_rows, missing_rows
raw_field_presence, explicit_null_rate, type_change_count
new_fields, removed_fields, incompatible_fields
status_new_value_share, top_k_shift
amount_median_baseline/current, amount_sum_baseline/current
ledger_matched_keys, ledger_missing_keys
semantic_mismatch_keys, net_amount_difference
schema_version, semantic_version, rule_version
data_contract_version, profiling_as_of, evidence_status
```

**Never report "semantic drift = 0" without a trustworthy semantic measurement.** That case is `NOT_MEASURED/UNKNOWN`.

## 10. Batch Contracts and Immutable Versioning

Persist manifests and contracts so every comparison is reproducible:

```text
dataset_id, source_system, tenant_id
batch_id, source_snapshot_id, business_window
source_manifest_id, expected_unique_rows, watermark
declared_schema_version, declared_semantic_version
approved_contract_version, effective_date_range
schema_descriptor_hash, producer_build, deploy_ticket
rule_version, reference_version, adapter_version
raw_payload_hash, immutable_raw_location
source_of_truth_version, ledger_snapshot_id
evaluated_at, as_of, policy_version
checkpoint_status, reasons, evidence_refs
owner, approval_ref, consumer_impact
```

Versions must be **pinned for each evaluation**. If a source corrects historical data, create a **new snapshot/run version** instead of silently recomputing and overwriting prior audit records.

### 10.1. Controlled Transition

When a legitimate business change is approved:

```text
SOURCE v1 → adapter v1 → contract net_v1 → Finance
        \
         \→ SOURCE v2 (gross + optional promotion)
                   │
                   ├→ adapter v2, approved semantic mapping
                   │       ├→ net_amount_minor → Finance v1
                   │       └→ gross_amount_minor → consumer v2
                   │
                   └→ canary + shadow diff + audit
```

**Never assume net can be derived from gross via one universal subtraction.** When tiered taxes, refunds, rounding, discounts, and fees exist, building an adapter requires **approved rules + full component source fields + references + sign-off**.

### 10.2. Never Reuse a Column Name for a New Meaning

Recommended pattern once a change is verified:

- Keep `net_amount_minor` for the net contract.
- Introduce `gross_amount_minor` for gross values.
- Attach `currency_code`, `tax_minor`, amount meaning version, and effective date.
- If a generic name `amount_minor` must remain, consumers must bind to a specific contract version; never label it compatible with the old meaning.
- Block or halt consumers lacking an approved adapter.
- Maintain a migration window, dual-read, comparison telemetry, and rollback readiness.

## 11. PostgreSQL 15+: Contract Tables and Source Batches

The examples below target **PostgreSQL 15+** to illustrate metadata storage and evaluation. SQL queries here are instructional templates; production requires verified source manifests, access controls, rule approvals, consistent snapshots, and concurrency guards.

### 11.1. Schema and Semantic Contract Tables

```sql
CREATE TABLE dq_source_contract (
    dataset_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    semantic_version TEXT NOT NULL,
    amount_meaning TEXT NOT NULL,
    amount_unit TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        dataset_id, source_system, contract_version
    ),
    CHECK (amount_meaning IN (
        'NET_SETTLED', 'GROSS_ORDER', 'NOT_APPLICABLE'
    )),
    CHECK (BTRIM(approved_by) <> '')
);

CREATE TABLE dq_contract_field (
    dataset_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    field_name TEXT NOT NULL,
    expected_json_type TEXT NOT NULL,
    is_required BOOLEAN NOT NULL,
    PRIMARY KEY (
        dataset_id, source_system, contract_version, field_name
    ),
    FOREIGN KEY (dataset_id, source_system, contract_version)
        REFERENCES dq_source_contract(
            dataset_id, source_system, contract_version
        ),
    CHECK (expected_json_type IN (
        'string', 'number', 'boolean', 'object', 'array'
    )),
    CHECK (BTRIM(field_name) <> '')
);
```

`expected_json_type` provides only **JSON-level structural checking**; it does not enforce integer precision, decimal scale, or enum domains. Production needs nested paths and specialized constraints rather than collapsing all numbers into one interchangeable type.

### 11.2. Manifest and Raw Snapshot

```sql
CREATE TABLE dq_batch_manifest (
    batch_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    declared_contract_version TEXT NOT NULL,
    declared_semantic_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    raw_snapshot_verified BOOLEAN NOT NULL,
    producer_build TEXT,
    release_ticket TEXT,
    CHECK (window_end > window_start),
    CHECK (expected_unique_events >= 0)
);

CREATE TABLE dq_raw_order_payload (
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL,
    raw_sha256 TEXT NOT NULL,
    PRIMARY KEY (batch_id, event_id),
    CHECK (jsonb_typeof(payload) = 'object'),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(raw_sha256) <> '')
);
```

`dq_raw_order_payload` stores **safely deduplicated event keys**, not every raw delivery attempt. A separate receipt layer must capture raw bytes/logs and detect conflicting duplicate payloads before selecting unique events. `raw_sha256` is meaningful only when computed from **canonical raw bytes**, stored immutably, and verified; DDL alone does not validate hashes.

### 11.3. Independent Authoritative Source for Semantic Verification

```sql
CREATE TABLE dq_authoritative_net_amount (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_net_minor NUMERIC(24,0) NOT NULL,
    currency_code TEXT NOT NULL,
    ledger_snapshot_id TEXT NOT NULL,
    verified BOOLEAN NOT NULL,
    PRIMARY KEY (batch_id, event_id)
);
```

This must be **independent evidence** per event key and currency—never populated by copying the field under inspection. If the ledger is unfinalized or shares the same broken logic as the source, semantic validation must report `UNKNOWN`.

Refunds and adjustments require different amount rules. Never apply a blanket `NET_SETTLED` contract across all event types without separating cohorts and business rules.

## 12. SQL: Detecting Structural Changes Against the Contract

### 12.1. Approved Descriptor Fingerprint

```sql
SELECT
    dataset_id, source_system, contract_version,
    MD5(
        STRING_AGG(
            field_name || ':' || expected_json_type
              || ':' || is_required::TEXT,
            '|' ORDER BY field_name
        )
    ) AS field_descriptor_fingerprint
FROM dq_contract_field
WHERE dataset_id = 'orders'
  AND source_system = 'ORDER_API'
GROUP BY dataset_id, source_system, contract_version;
```

This illustrative fingerprint covers only **names, JSON types, and requiredness**. It does not verify semantics, nested shapes, precision, or provenance; production requires richer descriptors and a versioned canonicalization algorithm.

**Here `MD5` is a convenience fingerprint for comparing descriptors, not cryptographic tamper evidence.** Where integrity protection against intentional modification is needed, use hashing/signatures suited to your threat model and storage layer.

### 12.2. Count Field Presence and Observed JSON Types

`$1` is `batch_id`. This query profiles **every field appearing in raw JSON** and compares it against the manifest's declared contract.

```sql
WITH m AS (
    SELECT *
    FROM dq_batch_manifest
    WHERE batch_id = $1
),
raw_rows AS (
    SELECT r.payload
    FROM dq_raw_order_payload AS r
    WHERE r.batch_id = $1
),
n AS (
    SELECT COUNT(*)::BIGINT AS raw_events
    FROM raw_rows
),
observed AS (
    SELECT
        k.field_name,
        COUNT(*)::BIGINT AS present_rows,
        COUNT(*) FILTER (
            WHERE JSONB_TYPEOF(r.payload -> k.field_name) = 'null'
        )::BIGINT AS explicit_json_null_rows,
        ARRAY_AGG(DISTINCT
            JSONB_TYPEOF(r.payload -> k.field_name)
        ) AS observed_types
    FROM raw_rows AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        r.payload
    ) AS k(field_name)
    GROUP BY k.field_name
),
expected AS (
    SELECT
        f.field_name,
        f.expected_json_type,
        f.is_required
    FROM m
    JOIN dq_contract_field AS f
      ON f.dataset_id = m.dataset_id
     AND f.source_system = m.source_system
     AND f.contract_version = m.declared_contract_version
)
SELECT
    COALESCE(e.field_name, o.field_name) AS field_name,
    e.expected_json_type,
    e.is_required,
    COALESCE(o.present_rows, 0) AS present_rows,
    COALESCE(o.explicit_json_null_rows, 0)
        AS explicit_json_null_rows,
    o.observed_types,
    n.raw_events,
    CASE
        WHEN e.field_name IS NULL
            THEN 'EXTRA_FIELD'
        WHEN n.raw_events = 0
            THEN 'UNKNOWN_EMPTY_BATCH'
        WHEN o.field_name IS NULL AND e.is_required
            THEN 'REQUIRED_FIELD_ABSENT'
        WHEN e.is_required
         AND (
            o.present_rows < n.raw_events
            OR o.explicit_json_null_rows > 0
         )
            THEN 'REQUIRED_FIELD_INCOMPLETE'
        WHEN o.field_name IS NOT NULL
         AND NOT (
            o.observed_types
            <@ ARRAY[e.expected_json_type, 'null']::TEXT[]
         )
            THEN 'TYPE_DRIFT'
        ELSE 'COMPATIBLE_SHAPE'
    END AS structure_signal
FROM expected AS e
FULL OUTER JOIN observed AS o
  ON o.field_name = e.field_name
CROSS JOIN n
ORDER BY field_name;
```

**Interpretation:**

- `EXTRA_FIELD`: present in raw yet **undeclared** in the selected contract. Could be a valid additive change after review; **never auto-PASS**.
- `REQUIRED_FIELD_ABSENT`: required field never appears in **any raw event**.
- `REQUIRED_FIELD_INCOMPLETE`: missing in some events or holds explicit JSON `null`.
- `TYPE_DRIFT`: JSON value type deviates from contract.
- `COMPATIBLE_SHAPE`: passes **raw presence/type screening only**; proves neither semantics nor compatibility for every downstream reader.

**Why does the type expression permit `'null'`?** Optional fields may contain JSON null. Required fields have already been caught for NULL prior to reaching the type branch. If your contract allows **required yet nullable** fields, split `is_required` (key must exist) from `is_nullable` (value may be null). This sample schema assumes "required means present and non-null."

### 12.3. What Must Still Be Checked Beyond This Query

1. Confirm the manifest declares an **approved** contract; otherwise comparing against a bogus contract yields bogus passes.
2. Verify the source actually released that schema version against the registry/release manifest.
3. JSONB loses some raw details; duplicate keys and exact numeric formatting belong on **raw bytes**.
4. A nested object can alter inner fields while staying top-level `object`; validate nested paths explicitly.
5. `number` covers integers and fractions; enforce range, scale, precision, and rounding rules.
6. A field whose semantics changed while keeping its type is invisible to this query.
7. If the batch is not sealed, raw events are incomplete; do not promote signals into a final gate yet.
8. If a contract omits field entries altogether, this query misses them: **contract coverage is its own gate**.

## 13. SQL: Checking Numeric Domain and Semantic Drift via Authoritative Reference

### 13.1. Safely Parse Amounts

When the source specifies `amount_minor` as an **integer**, never run `(payload->>'amount_minor')::BIGINT` across untrusted payloads where one bad value aborts the query. Cast only tokens matching the rule:

```sql
WITH parsed AS (
    SELECT
        batch_id,
        event_id,
        payload ->> 'currency_code' AS currency_code,
        CASE
            WHEN JSONB_TYPEOF(payload -> 'amount_minor')
                    = 'number'
             AND payload ->> 'amount_minor'
                    ~ '^-?[0-9]{1,18}$'
            THEN (payload ->> 'amount_minor')::NUMERIC
            ELSE NULL
        END AS amount_minor,
        CASE
            WHEN JSONB_TYPEOF(payload -> 'amount_minor')
                    = 'number'
             AND payload ->> 'amount_minor'
                    ~ '^-?[0-9]{1,18}$'
            THEN 'VALID_INTEGER_TOKEN'
            ELSE 'INVALID_AMOUNT_TOKEN'
        END AS amount_parse_status
    FROM dq_raw_order_payload
    WHERE batch_id = $1
)
SELECT
    COUNT(*) AS raw_events,
    COUNT(*) FILTER (
        WHERE amount_parse_status <> 'VALID_INTEGER_TOKEN'
    ) AS invalid_amount_tokens,
    COUNT(*) FILTER (
        WHERE amount_minor < 0
    ) AS negative_amount_values,
    SUM(amount_minor) FILTER (
        WHERE amount_parse_status = 'VALID_INTEGER_TOKEN'
    ) AS sum_of_parseable_amount_minor
FROM parsed;
```

This is illustrative **integer-token syntax/range screening** on `jsonb`. Very large integers can be reformatted by JSONB; production systems require unified numeric contracts and parsers. **`negative_amount` is not automatically an error**: refunds/adjustments can legitimately be negative; apply domain rules per event type.

### 13.2. Reconcile Net per Event Key

`$1` is the batch suspected of monetary semantic drift. Compare only when the ledger is verified and shares scope and currency.

```sql
WITH raw_parsed AS (
    SELECT
        r.batch_id,
        r.event_id,
        r.payload ->> 'currency_code'
            AS received_currency,
        CASE
            WHEN JSONB_TYPEOF(r.payload -> 'amount_minor')
                    = 'number'
             AND r.payload ->> 'amount_minor'
                    ~ '^-?[0-9]{1,18}$'
            THEN (r.payload ->> 'amount_minor')::NUMERIC
            ELSE NULL
        END AS received_amount
    FROM dq_raw_order_payload AS r
    WHERE r.batch_id = $1
),
truth AS (
    SELECT *
    FROM dq_authoritative_net_amount
    WHERE batch_id = $1
),
joined AS (
    SELECT
        COALESCE(r.event_id, t.event_id) AS event_id,
        r.event_id AS raw_key,
        t.event_id AS truth_key,
        r.received_currency,
        t.currency_code AS truth_currency,
        r.received_amount,
        t.expected_net_minor,
        t.verified AS truth_verified,
        CASE
            WHEN r.event_id IS NULL THEN 'TRUTH_WITHOUT_RAW'
            WHEN t.event_id IS NULL THEN 'RAW_WITHOUT_TRUTH'
            WHEN t.verified IS DISTINCT FROM TRUE
                THEN 'UNVERIFIED_TRUTH'
            WHEN r.received_amount IS NULL
                THEN 'INVALID_AMOUNT_TOKEN'
            WHEN r.received_currency IS DISTINCT FROM
                 t.currency_code
                THEN 'CURRENCY_MISMATCH'
            WHEN r.received_amount IS DISTINCT FROM
                 t.expected_net_minor
                THEN 'NET_SEMANTIC_MISMATCH'
            ELSE 'MATCH'
        END AS compare_status
    FROM raw_parsed AS r
    FULL OUTER JOIN truth AS t
      ON t.batch_id = r.batch_id
     AND t.event_id = r.event_id
)
SELECT
    COUNT(*) AS union_event_keys,
    COUNT(*) FILTER (
        WHERE compare_status = 'MATCH'
    ) AS net_matched_keys,
    COUNT(*) FILTER (
        WHERE compare_status = 'NET_SEMANTIC_MISMATCH'
    ) AS net_mismatch_keys,
    COUNT(*) FILTER (
        WHERE compare_status = 'TRUTH_WITHOUT_RAW'
    ) AS raw_missing_keys,
    COUNT(*) FILTER (
        WHERE compare_status = 'RAW_WITHOUT_TRUTH'
           OR compare_status = 'UNVERIFIED_TRUTH'
    ) AS unverified_or_missing_reference_keys,
    COUNT(*) FILTER (
        WHERE compare_status IN (
            'INVALID_AMOUNT_TOKEN','CURRENCY_MISMATCH'
        )
    ) AS invalid_or_currency_mismatch_keys,
    SUM(received_amount) FILTER (
        WHERE compare_status IN (
            'MATCH','NET_SEMANTIC_MISMATCH'
        )
    ) AS comparable_received_sum,
    SUM(expected_net_minor) FILTER (
        WHERE compare_status IN (
            'MATCH','NET_SEMANTIC_MISMATCH'
        )
    ) AS comparable_truth_net_sum
FROM joined;
```

**Reading the output:**

- `NET_SEMANTIC_MISMATCH`: matching key/currency, verified truth exists, amount differs from expected net.
- `TRUTH_WITHOUT_RAW`: reference has the key while raw lacks it; potential **missing source data** needing a receipt gate.
- `RAW_WITHOUT_TRUTH`: raw has the key while truth lacks it; **missing evidence**, never assume raw is right.
- `UNVERIFIED_TRUTH`: reference is unconfirmed; **UNKNOWN**, never classify as `MATCH`.
- `CURRENCY_MISMATCH`: do not compare numbers until currency/unit mismatch is resolved.

On the `10,000`-order sample with a complete verified ledger, you observe:

```text
net_mismatch_keys      = 10000
comparable_received_sum= 1100000000
comparable_truth_net_sum=1000000000
difference             = 100000000
```

**The aggregate difference is a symptom; stronger evidence is the 10,000 key pairs failing net reconciliation.** If two opposite key errors cancel out, total sums can look identical while key mismatches remain positive.

### 13.3. "Two Sources Match" Is Not Always Enough

If the ledger itself is built from the drifted amount column, evidence independence fails. Verify:

- Authoritative source-of-truth identity, version, timestamp, and owner.
- Consistent key mappings and currencies.
- Ledger is final, not derived circularly from the batch under test.
- Missing keys are never dropped from comparison.
- NULL is never silently coerced to 0.
- Both pipelines do not share the same broken mapping before claiming independent reconciliation.

## 14. SQL: Using Profiling to Pinpoint When Drift Began

Across multiple batches, you can track median shifts, NULL rates, and distinct value counts. The query below illustrates **median of parsed integer values** per batch, strictly after verifying scope and window alignment.

```sql
WITH amounts AS (
    SELECT
        r.batch_id,
        CASE
            WHEN JSONB_TYPEOF(r.payload -> 'amount_minor')
                    = 'number'
             AND r.payload ->> 'amount_minor'
                    ~ '^-?[0-9]{1,18}$'
            THEN (r.payload ->> 'amount_minor')::NUMERIC
            ELSE NULL
        END AS amount_minor
    FROM dq_raw_order_payload AS r
),
profile AS (
    SELECT
        batch_id,
        COUNT(*) AS raw_rows,
        COUNT(amount_minor) AS parseable_amount_rows,
        SUM(amount_minor) AS total_amount_minor,
        AVG(amount_minor) AS avg_amount_minor,
        PERCENTILE_DISC(0.5) WITHIN GROUP (
            ORDER BY amount_minor
        ) AS median_observed_amount_minor
    FROM amounts
    GROUP BY batch_id
)
SELECT *
FROM profile
ORDER BY batch_id;
```

`PERCENTILE_DISC(0.5)` returns an **observed value**, preserving `NUMERIC` precision. It differs from `PERCENTILE_CONT(0.5)`, which interpolates across even-sized groups. Since `PERCENTILE_DISC` ignores NULLs, always display `parseable_amount_rows/raw_rows` alongside it.

A median jump `100000 → 110000` is a **`DRIFT_SIGNAL`**, not a **`CONFIRMED_SEMANTIC_ERROR`**. Evaluate source changes, seasonality, population, promotions, volume, contracts, and independent reconciliation.

### 14.1. When Combining PSI or TVD

For distribution drift, you can use:

\[
TV=\frac12\sum_{v\in V}|p_{\mathrm{baseline}}(v)-
p_{\mathrm{current}}(v)|
\]

where `V` is the **union of categories/buckets** and both distributions share **the same population and rules**. TVD lies in `[0,1]` yet is purely descriptive. For continuous monetary amounts, **define fixed, versioned bins** before comparing categorical distributions; never regenerate custom bins per batch and claim TVD is comparable.

A schema addition such as a new optional field can shift category/NULL proportions **without altering legacy field meanings**. Conversely, net → gross semantic drift can create **zero new categories**, appearing only in invariants and ledger comparisons.

## 15. SQL: Persisting Change Assessments and Release Gates

### 15.1. Per-Batch / Per-Consumer Assessment Table

```sql
CREATE TABLE dq_batch_change_assessment (
    evaluation_id TEXT NOT NULL,
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    consumer_use_case TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    manifest_verified BOOLEAN,
    schema_contract_verified BOOLEAN,
    semantic_contract_verified BOOLEAN,
    access_approved BOOLEAN,
    approved_additive_fields BOOLEAN,
    amount_excluded_from_consumer BOOLEAN,
    scope_reconciled BOOLEAN,
    incompatible_schema_fields BIGINT,
    new_unapproved_fields BIGINT,
    net_mismatch_keys BIGINT,
    unknown_truth_keys BIGINT,
    publisher_key_mismatches BIGINT,
    evidence_ref TEXT,
    PRIMARY KEY (evaluation_id, consumer_use_case),
    CHECK (incompatible_schema_fields IS NULL
        OR incompatible_schema_fields >= 0),
    CHECK (new_unapproved_fields IS NULL
        OR new_unapproved_fields >= 0),
    CHECK (net_mismatch_keys IS NULL
        OR net_mismatch_keys >= 0),
    CHECK (unknown_truth_keys IS NULL
        OR unknown_truth_keys >= 0),
    CHECK (publisher_key_mismatches IS NULL
        OR publisher_key_mismatches >= 0)
);
```

`dq_batch_change_assessment` records **computed check results**, never manually zeroed out by operators. Every metric must trace to a dedicated query/source evidence record sharing snapshot, policy, and version.

Example policy:

- `FINANCE_SETTLEMENT` **requires per-key net reconciliation**; a single mismatch is a hard failure.
- `OPS_ORDER_COUNT` must not expose amounts and reads only verified fields; monetary semantic mismatches can be recorded as a **limitation** if the owner approves and the amount column is strictly stripped from all consumer outputs.

In production, policy applicability must be verified against a registry, version, and approval record rather than consumer names alone.

### 15.2. Illustrative Policy Evaluation Query

```sql
WITH a AS (
    SELECT
        x.*,
        m.manifest_closed,
        m.manifest_verified AS source_manifest_verified,
        m.raw_snapshot_verified,
        m.source_snapshot_id AS manifest_snapshot_id,
        CASE
            WHEN x.consumer_use_case = 'FINANCE_SETTLEMENT'
                THEN TRUE
            ELSE FALSE
        END AS requires_net_amount,
        CASE
            WHEN x.consumer_use_case = 'OPS_ORDER_COUNT'
                THEN TRUE
            ELSE FALSE
        END AS may_use_limited_projection
    FROM dq_batch_change_assessment AS x
    JOIN dq_batch_manifest AS m
      ON m.batch_id = x.batch_id
    WHERE x.evaluation_id = $1
),
flags AS (
    SELECT
        a.*,
        (
            access_approved IS FALSE
            OR incompatible_schema_fields > 0
            OR new_unapproved_fields > 0
            OR publisher_key_mismatches > 0
            OR scope_reconciled IS FALSE
            OR source_snapshot_id <> manifest_snapshot_id
            OR (
                requires_net_amount
                AND net_mismatch_keys > 0
            )
            OR (
                NOT requires_net_amount
                AND net_mismatch_keys > 0
                AND NOT (
                    may_use_limited_projection
                    AND amount_excluded_from_consumer IS TRUE
                    AND approved_additive_fields IS TRUE
                )
            )
        ) IS TRUE AS known_failure,
        (
            manifest_closed IS DISTINCT FROM TRUE
            OR source_manifest_verified IS DISTINCT FROM TRUE
            OR raw_snapshot_verified IS DISTINCT FROM TRUE
            OR manifest_verified IS DISTINCT FROM TRUE
            OR schema_contract_verified IS DISTINCT FROM TRUE
            OR semantic_contract_verified IS DISTINCT FROM TRUE
            OR access_approved IS NULL
            OR scope_reconciled IS NULL
            OR incompatible_schema_fields IS NULL
            OR new_unapproved_fields IS NULL
            OR publisher_key_mismatches IS NULL
            OR (
                requires_net_amount
                AND (
                    net_mismatch_keys IS NULL
                    OR unknown_truth_keys IS NULL
                    OR unknown_truth_keys > 0
                )
            )
            OR (
                NOT requires_net_amount
                AND net_mismatch_keys IS NULL
            )
            OR evidence_ref IS NULL
            OR BTRIM(evidence_ref) = ''
        ) IS TRUE AS missing_evidence
    FROM a
)
SELECT
    batch_id,
    consumer_use_case,
    policy_version,
    known_failure,
    missing_evidence,
    CASE
        WHEN known_failure THEN 'BLOCK'
        WHEN missing_evidence THEN 'UNKNOWN'
        WHEN net_mismatch_keys > 0
         AND may_use_limited_projection
         AND amount_excluded_from_consumer IS TRUE
            THEN 'READY_WITH_LIMITATIONS'
        WHEN approved_additive_fields IS TRUE
         AND new_unapproved_fields = 0
            THEN 'PASS'
        ELSE 'UNKNOWN'
    END AS gate_decision
FROM flags
ORDER BY consumer_use_case;
```

**Important note:** This query **intentionally illustrates gate logic** rather than serving as an enterprise-complete policy engine. Booleans like `approved_additive_fields`, `semantic_contract_verified`, and `amount_excluded_from_consumer` must originate from **approval, adapter, and access evidence**, never hard-coded TRUE to clear a check. Any rule lacking sufficient evidence must evaluate to **UNKNOWN**.

**Do not let a count-only policy accidentally re-expose the amount field.** Enforce projections, export permissions, and signed outputs per approved policy. Readiness thresholds must also encompass **manifest source coverage, timeliness, uniqueness, and severity**, beyond just the schema/semantic gates illustrated here.

### 15.3. Pitfalls to Avoid in the Sample Query

- If `evaluation_id` matches no rows, the query returns **0 rows**: callers must treat that as `UNKNOWN_EVALUATION`, never defaulting to PASS.
- If the referenced `policy_version` is unapproved, **BLOCK/UNKNOWN** before running this query.
- When non-amount fields shift meaning, add dedicated invariants rather than inferring overall semantic health from net reconciliation alone.
- If new types/precisions break parsing, `incompatible_schema_fields` must come from a **full schema validator**, not top-level JSONB checks alone.
- If `source_snapshot_id` differs from manifest, that is a **scope/version error**; never override it with statistical scores.
- `READY_WITH_LIMITATIONS` requires an owner, disclosure, expiry, field exclusion, and consumer acceptance; SQL emits a **recommendation**, not unilateral publication.

## 16. Java 17+: Validating Two Contract Layers Before Deciding

The Java snippet has zero third-party JSON dependencies. It consumes a **parser-verified field profile** instead of pretending Java parses arbitrary JSON/Avro/Parquet; production requires real parsers and registries.

### 16.1. Metrics Model from the Profiler

- `ExpectedField`: contract JSON type and requiredness.
- `ObservedField`: present row count, explicit JSON null count, and observed types set.
- `BatchFacts`: expected/observed unique rows, manifest flags, declared semantic version, reconciled amount mismatches, and source/publisher evidence.
- `ConsumerPolicy`: whether the consumer requires net or uses an amount-free limited projection.
- `GateResult`: final state plus lists of failures, unknowns, and limitations.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SourceChangeGate {
    public enum State {
        PASS, READY_WITH_LIMITATIONS, BLOCK, UNKNOWN
    }

    public record FieldSpec(
        String jsonType, boolean required
    ) {}

    public record FieldProfile(
        long presentRows,
        long explicitNullRows,
        Set<String> observedTypes
    ) {}

    public record Contract(
        String schemaVersion,
        String semanticVersion,
        String amountMeaning,
        Map<String, FieldSpec> fields
    ) {}

    public record ConsumerPolicy(
        String useCase,
        boolean requiresNetAmount,
        boolean allowExtraOptionalFields,
        boolean limitedProjectionApproved,
        boolean excludesAmountField
    ) {}

    public record BatchFacts(
        String batchId,
        String declaredSemanticVersion,
        Long expectedRows,
        Long observedUniqueRows,
        Long conflictingEventIds,
        Long netMismatchKeys,
        Long missingTruthKeys,
        Long publicationMismatchKeys,
        Boolean manifestClosed,
        Boolean manifestVerified,
        Boolean profileVerified,
        Boolean semanticTruthVerified,
        Boolean accessApproved,
        Map<String, FieldProfile> observedFields
    ) {}

    public record GateResult(
        State state,
        BigDecimal receiptCoverage,
        List<String> failures,
        List<String> unknowns,
        List<String> limitations
    ) {}

    private static void missing(
            String code, Object value, List<String> unknowns) {
        if (value == null) unknowns.add(code + "_UNKNOWN");
    }

    private static void nonnegative(
            String code, Long value, List<String> failures) {
        if (value != null && value < 0)
            failures.add(code + "_NEGATIVE");
    }

    public static GateResult evaluate(
            Contract contract,
            ConsumerPolicy policy,
            BatchFacts facts) {
        Objects.requireNonNull(contract);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(facts);
        Objects.requireNonNull(contract.fields());

        List<String> failures = new ArrayList<>();
        List<String> unknowns = new ArrayList<>();
        List<String> limitations = new ArrayList<>();

        missing("EXPECTED_ROWS", facts.expectedRows(), unknowns);
        missing("OBSERVED_ROWS", facts.observedUniqueRows(), unknowns);
        missing("CONFLICTS", facts.conflictingEventIds(), unknowns);
        missing("PUBLICATION_MISMATCH",
                facts.publicationMismatchKeys(), unknowns);
        missing("PROFILE", facts.observedFields(), unknowns);
        missing("DECLARED_SEMANTIC",
                facts.declaredSemanticVersion(), unknowns);

        if (!Boolean.TRUE.equals(facts.manifestClosed()))
            unknowns.add("MANIFEST_NOT_CLOSED");
        if (!Boolean.TRUE.equals(facts.manifestVerified()))
            unknowns.add("MANIFEST_NOT_VERIFIED");
        if (!Boolean.TRUE.equals(facts.profileVerified()))
            unknowns.add("PROFILE_NOT_VERIFIED");
        if (!Boolean.TRUE.equals(facts.accessApproved())) {
            if (Boolean.FALSE.equals(facts.accessApproved()))
                failures.add("ACCESS_DENIED");
            else
                unknowns.add("ACCESS_UNKNOWN");
        }

        nonnegative("EXPECTED", facts.expectedRows(), failures);
        nonnegative("OBSERVED",
                    facts.observedUniqueRows(), failures);
        nonnegative("CONFLICTS",
                    facts.conflictingEventIds(), failures);
        nonnegative("NET_MISMATCH",
                    facts.netMismatchKeys(), failures);
        nonnegative("MISSING_TRUTH",
                    facts.missingTruthKeys(), failures);
        nonnegative("PUBLICATION_MISMATCH",
                    facts.publicationMismatchKeys(), failures);

        BigDecimal coverage = null;
        if (facts.expectedRows() != null
                && facts.expectedRows() == 0)
            unknowns.add("EMPTY_BATCH_REQUIRES_POLICY");

        if (facts.expectedRows() != null
                && facts.expectedRows() > 0
                && facts.observedUniqueRows() != null
                && facts.observedUniqueRows() >= 0) {
            coverage = BigDecimal.valueOf(
                facts.observedUniqueRows()
            ).divide(
                BigDecimal.valueOf(facts.expectedRows()),
                12, RoundingMode.HALF_UP
            );
            // Illustrative requirement: full source event coverage.
            if (facts.observedUniqueRows().longValue()
                    != facts.expectedRows().longValue()) {
                failures.add("SOURCE_COVERAGE_MISMATCH");
            }
        }

        if (facts.conflictingEventIds() != null
                && facts.conflictingEventIds() > 0)
            failures.add("CONFLICTING_EVENT_PAYLOAD");
        if (facts.publicationMismatchKeys() != null
                && facts.publicationMismatchKeys() > 0)
            failures.add("OUTPUT_KEY_VALUE_MISMATCH");

        if (facts.observedFields() != null
                && facts.observedUniqueRows() != null
                && facts.observedUniqueRows() >= 0) {

            for (Map.Entry<String, FieldSpec> e
                    : contract.fields().entrySet()) {
                String name = e.getKey();
                FieldSpec spec = e.getValue();
                FieldProfile profile =
                    facts.observedFields().get(name);

                if (profile == null) {
                    if (spec.required())
                        failures.add(
                            "REQUIRED_FIELD_ABSENT:" + name
                        );
                    continue;
                }
                if (profile.presentRows() < 0
                        || profile.explicitNullRows() < 0
                        || profile.presentRows() >
                           facts.observedUniqueRows()
                        || profile.explicitNullRows() >
                           profile.presentRows()
                        || profile.observedTypes() == null) {
                    failures.add("INVALID_FIELD_PROFILE:" + name);
                    continue;
                }

                if (spec.required()
                        && (profile.presentRows() <
                            facts.observedUniqueRows()
                            || profile.explicitNullRows() > 0)) {
                    failures.add(
                        "REQUIRED_FIELD_INCOMPLETE:" + name
                    );
                }

                for (String type : profile.observedTypes()) {
                    if (!type.equals(spec.jsonType())
                            && !type.equals("null")) {
                        failures.add(
                            "TYPE_DRIFT:" + name + ":" + type
                        );
                    }
                }
            }

            for (String field : facts.observedFields().keySet()) {
                if (!contract.fields().containsKey(field)) {
                    if (policy.allowExtraOptionalFields())
                        limitations.add("REVIEW_EXTRA_FIELD:" + field);
                    else
                        failures.add("UNAPPROVED_EXTRA_FIELD:" + field);
                }
            }
        }

        // Self-declared version is supporting evidence, never a substitute
        // for invariant checks against an independent ledger.
        boolean semanticVersionChanged =
            facts.declaredSemanticVersion() != null
            && !facts.declaredSemanticVersion()
                     .equals(contract.semanticVersion());

        boolean semanticMismatchFound =
            facts.netMismatchKeys() != null
            && facts.netMismatchKeys() > 0;

        if (policy.requiresNetAmount()) {
            if (!"NET_SETTLED".equals(contract.amountMeaning()))
                failures.add("CONTRACT_NOT_NET");
            if (semanticVersionChanged)
                failures.add("DECLARED_SEMANTIC_VERSION_CHANGED");
            missing("NET_MISMATCH",
                    facts.netMismatchKeys(), unknowns);
            missing("TRUTH_MISSING",
                    facts.missingTruthKeys(), unknowns);
            if (!Boolean.TRUE.equals(
                    facts.semanticTruthVerified()))
                unknowns.add("NET_TRUTH_NOT_VERIFIED");
            if (semanticMismatchFound)
                failures.add("NET_AMOUNT_MISMATCH");
            if (facts.missingTruthKeys() != null
                    && facts.missingTruthKeys() > 0)
                unknowns.add("TRUTH_COVERAGE_INCOMPLETE");
        } else if (semanticVersionChanged
                   || semanticMismatchFound) {
            if (policy.limitedProjectionApproved()
                    && policy.excludesAmountField()) {
                limitations.add("AMOUNT_SEMANTICS_EXCLUDED");
            } else {
                failures.add("UNCONTROLLED_SEMANTIC_CHANGE");
            }
        }

        if (policy.requiresNetAmount()
                && facts.netMismatchKeys() != null
                && facts.netMismatchKeys() == 0
                && facts.missingTruthKeys() != null
                && facts.missingTruthKeys() == 0
                && Boolean.TRUE.equals(
                    facts.semanticTruthVerified())) {
            // Confirms only that the measured net invariant passed;
            // does not imply the entire semantic contract passed.
        }

        State state;
        if (!failures.isEmpty())
            state = State.BLOCK;
        else if (!unknowns.isEmpty())
            state = State.UNKNOWN;
        else if (!limitations.isEmpty())
            state = State.READY_WITH_LIMITATIONS;
        else
            state = State.PASS;

        return new GateResult(
            state, coverage,
            List.copyOf(failures),
            List.copyOf(unknowns),
            List.copyOf(limitations)
        );
    }

    public static void main(String[] args) {
        Contract expected = new Contract(
            "orders-json-v1", "orders-finance-v1", "NET_SETTLED",
            Map.of(
                "event_id", new FieldSpec("string", true),
                "amount_minor", new FieldSpec("number", true),
                "currency_code", new FieldSpec("string", true),
                "status", new FieldSpec("string", true)
            )
        );

        // Legacy fields remain type-valid and complete.
        // Nullable promotion_code was added; amount meaning changed.
        Map<String, FieldProfile> profile = Map.of(
            "event_id",
            new FieldProfile(10000, 0, Set.of("string")),
            "amount_minor",
            new FieldProfile(10000, 0, Set.of("number")),
            "currency_code",
            new FieldProfile(10000, 0, Set.of("string")),
            "status",
            new FieldProfile(10000, 0, Set.of("string")),
            "promotion_code",
            new FieldProfile(
                10000, 2000, Set.of("string", "null")
            )
        );

        // Producer still declares old semantic version (silent drift).
        // Independent ledger confirms 10,000 net mismatches.
        BatchFacts current = new BatchFacts(
            "batch-D2", "orders-finance-v1",
            10000L, 10000L, 0L, 10000L, 0L, 0L,
            true, true, true, true, true, profile
        );

        ConsumerPolicy finance = new ConsumerPolicy(
            "FINANCE_SETTLEMENT",
            true, true, false, false
        );
        ConsumerPolicy ops = new ConsumerPolicy(
            "OPS_ORDER_COUNT",
            false, true, true, true
        );

        GateResult financeResult =
            evaluate(expected, finance, current);
        GateResult opsResult =
            evaluate(expected, ops, current);

        System.out.println(financeResult.state());
        // BLOCK: NET_AMOUNT_MISMATCH
        System.out.println(opsResult.state());
        // READY_WITH_LIMITATIONS, if projection is approved
        System.out.println(financeResult.receiptCoverage());
        // 1.000000000000
        System.out.println(opsResult.limitations());
        // REVIEW_EXTRA_FIELD:promotion_code,
        // AMOUNT_SEMANTICS_EXCLUDED
    }
}
```

### 16.2. What the Java Demo Does Not Guarantee on Its Own

1. A real profiler must scan an **immutable raw snapshot** and certify `FieldProfile`. This demo uses neither a JSON parser nor a schema registry.
2. `Set<String> observedTypes` is aggregated; nested paths, enums, precision, integer ranges, and array item types require **dedicated validators**.
3. `netMismatchKeys` must be computed against a finalized **independent ledger** per key and currency; self-reported figures prove nothing.
4. `Policy.limitedProjectionApproved = true` must reflect an active approval, not a boolean hard-coded by the ingestion job.
5. The Ops consumer must genuinely **strip amount from APIs, exports, and derived metrics**; otherwise limited status must not permit release.
6. The sample enforces 100% coverage for both to spotlight schema/semantics; production may set distinct thresholds alongside manifest/source severity.
7. When `expected = 0`, the code emits `UNKNOWN`; policy must define rules for legitimately empty windows backed by manifest proof.
8. Never infer net/gross purely from `+10%`; confirmation still demands the business owner, release record, and ledger.
9. The demo neither updates facts, opens transactions, nor writes audits; the executor must provide **versioning, idempotency, and rollback**.

### 16.3. Interpreting the Demo Output

`receiptCoverage = 1.0` and every legacy field has the right type. Yet:

- Finance returns **`BLOCK`** because the ledger confirmed 10,000 keys violate net semantics.
- Ops can return **`READY_WITH_LIMITATIONS`** because it reads only count/status and **an approved adapter** stripped out the amount column. New fields require sensitive-data review and schema compatibility checks.

If `semanticTruthVerified` were null/false and Finance lacked sufficient ledger coverage, the verdict must be **`UNKNOWN`** even if zero mismatches were observed. If `accessApproved = false`, **BLOCK** applies to both.

## 17. Change Workflow: Detect → Classify → Approve → Migrate

### 17.1. Upon Detection

1. **Pin batch/snapshot:** prevent raw data from changing during measurement.
2. **Reconcile manifest:** verify source completeness, watermark, identities, and unique event count.
3. **Diff schema:** field names, paths, types, requiredness, nullability, enums, and precision.
4. **Diff semantics:** meaning, units, timezones, defaults, grain, mappings, and metric formulas.
5. **Profile vs baseline:** detect shifts per source, cohort, and batch.
6. **Run independent invariants:** ledger, references, key/amount proofs.
7. **Map blast radius:** impacted fields, consumers, historical slices, and downstream systems.
8. **Halt sensitive consumers** if a violation is confirmed; if evidence is insufficient, withhold official release.
9. **Create incident ticket and assign owner:** record hypotheses, evidence, and severity.
10. **Persist all results** even when the final gate rolls up to one flag.

### 17.2. Before Accepting a Change

Answer clearly:

- Is this a **producer bug fix**, an **authentic business change**, or a **broken transform**?
- From what timestamp do the new semantics take effect? Is it retroactive?
- Which consumers read the field directly or indirectly?
- Can **net and gross coexist in parallel** during migration?
- Which adapters, dual-write/dual-read flows, defaults, or reference mappings are needed?
- Does the change introduce **new PII, permission gaps, or retention issues**?
- Which tests catch failures against frozen real data?
- Across which version pairs can producer and consumer **roll back**?

### 17.3. Canary / Dual-Read / Dual-Write Rollout

Safe progression:

```text
Contract v1 in production
       │
       ▼
New schema/semantic proposal + domain approval
       │
       ▼
Shadow parse on identical raw snapshot
       ├── old reader / old semantics
       └── new reader / explicit new semantics
       │
       ▼
Diff field-level, key-level, amount, status, latency
       │
       ▼
Scoped canary + monitored gates
       │
       ▼
Dual-write or versioned adapter, never mutate legacy column meaning
       │
       ▼
Consumer migration + proof + owner sign-off
       │
       ▼
Cutover with rollback, monitoring, and restatement if needed
```

**Never reset statistical baselines immediately so drift alerts vanish.** Retain prior baselines and contracts long enough to distinguish real incidents from intentionally approved migrations.

### 17.4. When to Reprocess or Backfill

- Old parser misread type/numeric scale while raw bytes remain intact: versioned reparse, retaining attempts and reconciliations.
- Old enum/reference mapping was wrong: replay affected keys with proper effective dates.
- Source emitted gross in the net column across prior batches: identify the **historical key set**, apply **evidence-backed** remediation, and flag reports needing restatement.
- Change affects only a new consumer: never rewrite all previously published data for legacy consumers unless policy specifies.
- Fixing a published field: issue a **new publication version**, mark supersedes, and notify consumers; never overwrite history.

A technically successful replay **does not prove downstream recovery**. Reconcile raw through accepted/quarantined to published by business key and meaningful values.

## 18. Status Table, Quality Gates, and Consumer Readiness

### 18.1. Recommended Statuses

| Status | Condition | Action |
|---|---|---|
| `PASS` | Approved contract, compatible schema, key semantic invariants pass, full evidence | Proceed per policy |
| `WARN_REVIEW` | New optional field or statistical shift without proven defect | Review, monitor, set expiry |
| `BLOCK_SCHEMA` | Required field missing, incompatible type, lossy parse | Quarantine / halt |
| `BLOCK_SEMANTIC` | Semantic error confirmed via independent evidence or unapproved breaking version | Block affected consumers |
| `BLOCK_SECURITY` | New field leaks unauthorized data or permissions fail | Halt unauthorized publications |
| `UNKNOWN_EVIDENCE` | Missing manifest, truth, rule version, or unfinalized snapshot | Withhold official release |
| `READY_WITH_LIMITATIONS` | Only verified fields/purposes permitted, with clear owner, approval, expiry | Publish **restricted projection** |
| `NOT_APPLICABLE` | Check skipped per approved contract | Log reason under policy |

**Never equate WARN with ACCEPTED across all consumers.** An extra field can be harmless to a narrow projection API yet break downstream jobs running `SELECT *` or schema-inferring ETLs.

### 18.2. Evaluation Across Three Checkpoints

| Gate | Receipt | Staging | Published |
|---|---|---|---|
| Manifest, source coverage, raw hash | Required | Pin snapshot | Guarantee immutability |
| Schema version/type/field set | Preliminary diff | Deep parse + validation | Reader/API compatibility |
| Semantic version/meaning | Check producer claim | Invariants + reference | Consumer-specific meaning |
| Volume, uniqueness | Unique events, retries/conflicts | One decision per event | Fact grain and key lineage |
| Currency/timezone/unit | Metadata + raw values | Versioned canonicalization | Reconciliation and SLA |
| Security/PII | Source permissions | Quarantine/exposure | Export/API field controls |
| Drift/anomaly | Initial profile | Per-cohort validation | Consumer impact |
| Audit/rollback | Raw evidence | Rule/ref attempt history | Publication version/restatement |

Specifically, a **schema fingerprint is only an intake signal**; never skip semantic checks because fingerprints match.

## 19. Production Monitoring and Alerting

### 19.1. Essential Metric Suite

| Metric | Definition | Risk Detected |
|---|---|---|
| `unknown_schema_version_count` | Batches declaring unapproved schema versions | Off-contract producer deploy |
| `added_field_count` | New fields compared to approved descriptor | Schema expansion, unexpected PII |
| `removed_required_field_count` | Missing required fields | Parser/consumer breakage |
| `field_type_mismatch_count` | Observed field types outside contract | Bad casts/parsing |
| `required_field_missing_rate` | `(Missing + explicit null) / valid raw rows` | Completeness degradation |
| `enum_new_value_share` | Rows with unseen codes / eligible rows | Taxonomy drift |
| `amount_median_shift` | Current vs baseline median in same cohort | Scale/meaning alert |
| `semantic_mismatch_keys` | Keys differing from authoritative truth | Semantic correctness |
| `truth_missing_key_count` | Raw keys lacking trusted truth | Unknown / coverage gap |
| `source_coverage` | Unique raw / expected manifest | Missing source rows |
| `event_key_duplicate_conflict` | Event IDs carrying conflicting payloads | Raw identity integrity error |
| `contract_version_mismatch` | Producer vs approved consumer contract | Missing transformation |
| `unreviewed_semantic_change_count` | Unapproved semantic change tickets | Governance gap |
| `blocked_consumer_count` | Consumers halted by hard gates | Exposure/risk |
| `provisional_expired_count` | Expired limited projections still active | Prolonged reliance on degraded data |
| `restate_publication_count` | Published outputs requiring replacement | Change stability |

Every metric requires `dataset`, `source`, `tenant`, `batch_id`, `snapshot`, `as_of`, `rule_version`, `contract_version`, and the right **denominator**. Never build a dashboard showing only "schema match %" without exposing population, mandatory fields, and semantic check execution.

### 19.2. Prioritize Alerts by Consequence

- **Block immediately:** Finance per-key monetary mismatch, sensitive-data exposure, removed required field, source identity conflict, unapproved semantically breaking contract.
- **Investigate promptly:** new enum values in critical fields, unexpected 10% median shift, rising NULL rates, or sudden volume swings.
- **Notify release/migration:** approved additive optional field, new taxonomy version, canary adapter rollout.
- **Time-bounded UNKNOWN:** missing ledger, missing manifest, or skipped profiling; never let missing-evidence states vanish from KPI charts.

Thresholds for statistical drift must be **calibrated to baselines, seasonality, consumer risk, and sample size**, never a single blanket percentage across every field.

### 19.3. Do Not Optimize Scores to Hide Semantic Drift

A system can report:

```text
schema_compatibility_score = 100%
parse_success_rate         = 100%
source_receipt_coverage    = 100%
finance_net_mismatch_keys  = 10000
finance_readiness          = BLOCK
```

Three green scores cannot offset a failed settlement invariant. **A quality score is a signal; readiness is a fit-for-purpose conditional decision.**

## 20. Practice Exercises With Solutions

### 20.1. Exercise A — Classify Drift Types

A source makes four changes:

1. Adds nullable `promotion_code`.
2. Drops required `currency_code`.
3. Keeps `amount_minor` as a JSON number while switching net to gross.
4. `EXPRESS` share drops from 40% to 30% due to real demand shifts.

**Task:** Classify each change and specify the appropriate checks.

**Answer A:**

1. **Additive schema drift**; potentially compatible for tolerant readers; review security/PII and contract.
2. **Breaking schema drift**; block via required-field rules and reader compatibility checks.
3. **Semantic drift**; requires a semantic contract, per-event-key ledger reconciliation, release evidence, and a Finance hard gate.
4. **Distribution drift / business mix change**; measure by cohort and baseline, not sufficient alone to declare data invalid.

### 20.2. Exercise B — Counting Mismatches When Types Stay Identical

The prior batch had 10,000 orders, each 100,000 VND net. The new batch keeps identical keys and amount types yet sends 110,000 VND gross per order; the ledger still expects 100,000 VND net.

**Questions:**

1. Calculate total net, total new raw, and difference.
2. Number of mismatched keys in the sample batch.
3. Can you conclude schema drift broke the monetary column?
4. Does knowing total rose by 10% prove net → gross happened?
5. Which consumer must be blocked?

**Answer B:**

1. Net `10000 × 100000 = 1,000,000,000` VND; new raw `10000 × 110000 = 1,100,000,000` VND; difference **100,000,000 VND**.
2. **10,000 key mismatches** assuming complete ledger coverage, matching currency, and verified truth.
3. **No.** `amount_minor` retained its name and type; this is **semantic drift**.
4. **No.** A 10% jump is a statistical signal; you need key reconciliation and release/contract evidence.
5. **Finance** must be BLOCKED until an accurate contract/adapter is ready; a count-only consumer may be considered for restricted release using an explicit projection.

### 20.3. Exercise C — "Unchanged" Schema With Broken Units

A source keeps `weight` as a number. Last week its unit was `kg`; this week it is `g`, with no field rename or semantic version bump. A real parcel weighs **2 kg**.

**Questions:** What values did the source send last week vs this week? What happens if a consumer still reads it as `kg`? How do you detect and handle this?

**Answer C:** Last week the source sends `2`; this week it sends `2000`. If a consumer reads 2000 as kg, calculations are off by a factor of **1,000**. Check units and effective dates in the semantic contract, monitor min/median distributions, cross-check against authoritative logistics/scale records, block sensitive consumers, add explicit `weight_grams` or an approved adapter version. Never blindly divide every record by 1,000 if mixed units exist.

### 20.4. Exercise D — NULL Rate and Denominator

A batch has **5,000** raw rows. `order_id` is required. **4,950** rows have a non-null `order_id`, **30** rows have explicit JSON `null`, and **20** rows omit the `order_id` key entirely.

**Question:** What are the presence rate, non-null required rate, and violation count?

**Answer D:**

```text
field key present = 4950 + 30 = 4980
field key absent  = 20

presence rate      = 4980 / 5000 = 99.6%
non-null rate      = 4950 / 5000 = 99.0%
required violations= 30 + 20     = 50
```

`JSONB_TYPEOF(payload->'order_id')` returns `'null'` for explicit JSON null and SQL `NULL` when the key is absent; distinguish both during profiling. Never divide `4950 / 4980` when measuring **completeness across all 5,000 raw events**.

### 20.5. Exercise E — New Source Version vs Legacy Consumers

The source adds `promotion_code` without altering existing field meanings; consumer A ignores unknown JSON fields, while consumer B rejects any field outside schema v1.

**Question:** Is this change "backward compatible" for both consumers? What rollout steps are needed?

**Answer E:** **You cannot declare it compatible for both.** Consumer A can continue reading new payloads (forward compatibility: old reader → new writer) assuming no security/semantic issue. Consumer B will fail strict validation. Audit consumer usage, test against raw canary payloads, upgrade B's schema/adapter or expose a v1 projection. Review PII/classification of the new field before permitting rollout.

### 20.6. Exercise F — Can Incomplete Truth Still PASS?

Raw holds 10,000 events, the manifest confirms 10,000, and schema fingerprints match. However, the net ledger verifies only **9,700 keys**, leaving **300 keys** without reference evidence.

**Questions:**

1. Can you report `net_mismatch_keys = 0` and mark Finance READY?
2. Which status fits?
3. What extra checks are needed?

**Answer F:** **No.** "Zero mismatches seen" across 9,700 keys does not validate all 10,000. Finance gets **`UNKNOWN_TRUTH_COVERAGE`**, withheld from official release; log `truth_missing_keys = 300` and list missing keys. Verify ledger finality/snapshot, currency, full event key set, and amounts across the same population. If mismatches were also found among the 9,700 keys, status is **BLOCK** alongside the unknown reasons.

### 20.7. Exercise G — Two Monetary Errors Canceling Out in the Sum

Ledger net:

```text
E1 = 900000
E2 = 100000
Total = 1000000
```

Raw:

```text
E1 = 100000
E2 = 900000
Total = 1000000
```

**Question:** Does comparing SUM detect the error? How should you compare? How many keys mismatch?

**Answer G:** SUMs match, so **it misses the defect**. Comparing by `event_id + currency` catches **2 mismatch keys**. Finance data must be **BLOCKED** until verified and repaired. Across multi-currency batches, compare per currency and unified unit rather than summing VND with USD.

### 20.8. Exercise H — Design a Schema and Semantic Versioning Migration Plan

A source announces switching `amount_minor` from net to gross and adding `promotion_code` on Dec 15. Finance still requires net, while Ops dashboards need only order counts.

**Task:** Propose at least eight steps for a safe rollout.

**Suggested Answer H:**

1. Confirm old/new definitions, effective timestamp, and scope by tenant/event type.
2. Approve distinct `schema_version` and `semantic_version`, owner, and change ticket.
3. Inventory all consumers referencing amount, status, or promotion fields, especially `SELECT *` users.
4. Expose explicit `gross_amount_minor`, `net_amount_minor`, currency, and verified tax/discount components.
5. Retain raw bytes, snapshot, hash, and manifest for reproducibility.
6. Shadow-compare v1 and v2 readers/adapters on identical event keys, diffing fields, values, and per-key amounts.
7. Run a scoped canary by source/tenant monitoring drift, NULLs, types, currency, SLAs, and coverage.
8. Block Finance until the net adapter and ledger reconciliation pass; allow Ops restricted release only via a verified projection with approval and expiry.
9. Maintain dual-read/dual-write through transition without silently mutating legacy column meanings.
10. Review security/PII classification, field-level access, and export policies for new fields.
11. Publish new versions, notify consumers, update documentation/taxonomies, and keep rollback ready.
12. If prior batches were affected, replay exact impacted keys, reconcile, and restate with audit trails rather than overwriting past reports.

### 20.9. Exercise I — Type Drift Hidden Inside JSON `number`

The contract requires `quantity` as an **integer ≥ 0**. The source sends:

```json
{"event_id":"E7","quantity":1.25}
```

`jsonb_typeof` returns `number`, so coarse JSON structure checks may PASS.

**Question:** Why is that insufficient? What checks are required?

**Answer I:** `jsonb_typeof` does not separate integers from fractions inside JSON `number`. `quantity = 1.25` violates the **integer domain rule** even though its JSON type is `number`. Parse and cast safely with explicit precision, scale, range, business rules, and rounding policy. **Never silently truncate `1.25` to `1`** to force a gate PASS; if the source legitimately shifted from whole counts to fractional units, issue a new semantic version and contract.

## 21. Common Mistakes to Avoid

| Mistake | Consequence | Prevention |
|---|---|---|
| Comparing only field names and types | Misses net→gross, kg→g, timezone shifts | Semantic contract + invariants |
| Blocking every schema addition | Halts harmless optional extensions | Per-reader compatibility policy |
| Auto-passing every new field | Leaks PII or crashes strict readers | Security review, canary, explicit projections |
| Trusting JSONB parse success | Loses raw duplicate keys, precision, meaning | Retain raw bytes + schema/semantic checks |
| Relying 100% on producer-declared versions | Undeclared semantic drift slips past | Independent truth + cross-field invariants |
| Treating a +10% median jump as tax proof | Misdiagnoses business shifts | Same cohort + ledger/release evidence |
| Treating matching SUMs as complete correctness | Opposite per-key errors cancel out | Key-level reconciliation |
| Computing mismatches only on keys in ledger | Artificial clean scores when truth is short | Truth-coverage gate and `UNKNOWN` |
| Joining latest SCD mapping for all events | Corrupts historical attributes | Event-time validity + versions |
| Keeping `SELECT *` when fields appear | Exposes PII or drifted columns | Explicit projections + access control |
| Reusing a net column name for gross | Legacy reports misinterpret figures | Dual fields, semantic versions, migration |
| Weakening past policy to pass a gate | Breaks historical auditability | Immutable policies; issue new versions |
| Using parser errors as unverified coercions | Silently distorts data | Approved conversions + dry-run checks |
| Job success ⇒ data ready | Semantic errors survive ETL | Separate checkpoints + consumer readiness |
| Immediately updating drift baselines | Incidents vanish from monitors | Freeze baselines + shadow comparisons |
| Overwriting raw/published outputs on replay | Erases history and accounting proof | Versioned raw, replay, and restatements |
| Treating `UNKNOWN` as 0 errors | Releases without evidence | Explicit `UNKNOWN`, fail-closed on high-risk uses |

## 22. Key Takeaways

**Detecting schema drift and semantic drift in source data** requires **two contract layers** and **three batch checkpoints**. At intake, verify the manifest, schema descriptor, types, and raw integrity; in staging, enforce safe parsing, enums/references, units, timestamps, business keys, and **semantic invariants backed by independent evidence**; at output, validate consumer-specific meaning, key/value reconciliation, and release authorization. A field can **change shape safely**, or **keep its shape while breaking meaning and causing severe distortion**. Never substitute **schema scores, job success, or statistical distributions** for semantic correctness. Persist **raw snapshots, manifests, schema/semantic versions, field profiles, ledger/reference evidence, owners, approvals, gate decisions, and publication versions** so every change is detected, classified, audited, recovered, and released **fit for purpose**.
