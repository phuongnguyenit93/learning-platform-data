# Designing Check Results with Rule IDs, Evidence, and Failure Scope

## Learning objectives

After this lesson, learners can:

1. Design **structured data quality check results** instead of returning a bare boolean or plain error message string.
2. Assign **stable rule IDs**, versions, quality dimensions, severities, and semantically accurate outcome statuses.
3. Record **verifiable evidence**: observed values, expected conditions, entity keys, reference sources, timestamps, versions, and evaluation methods.
4. Pinpoint **failure scope** at field, record, key group, partition, time window, dataset, or cross-system relationship levels.
5. Aggregate metrics from check results without double-counting, distorting denominators, or turning **unevaluated** cases into “passes.”
6. Implement the result model and result-generation examples in **SQL/PostgreSQL** and **Java** to support record quarantine, alerting, and pipeline monitoring.

**Context:** In the **DATA_QUALITY** module, data quality is assessed across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, going beyond format checks. After data profiling and rule design, the system must explain **which rules ran, where they failed, on what evidence, how much data was impacted, and who must act**. This is the goal of this lesson in the **Quality Rules** chapter.

## 1. Why a bare PASS/FAIL result is not enough

Suppose an order pipeline emits:

```text
shipping_address_check = false
```

This result does not tell us which orders lack addresses, what condition made the address mandatory, which batch the data belongs to, which rule version ran, or whether reliable evidence even existed. With 10,000 orders, a batch-wide `false` makes identifying affected orders even harder.

A useful result must answer:

| Question | Required information |
| --- | --- |
| **What is being checked?** | `rule_id`, `rule_version`, expected description, and quality dimension |
| **What subject is evaluated?** | Dataset, grain, row/group key, field, and time scope |
| **What is the conclusion?** | `PASS`, `FAIL`, `SKIPPED`, `INDETERMINATE`, `ERROR` per published semantics |
| **Why was it concluded?** | Comparison condition, measured values, threshold, evidence, and reference source |
| **How far does the error reach?** | Which field/record, key set, partition, window, dataset, or consuming system |
| **Is it reproducible?** | `run_id`, `snapshot_id`, `as_of`, `rule_version`, run time, and data source |
| **Who is accountable?** | Rule owner, source owner, severity, remediation action, and resolution state |

Check results must serve **engineers finding root causes**, **operators remediating issues**, **analysts reading metrics**, and **auditors reproducing conclusions**. A single `is_valid` column cannot serve those needs.

## 2. Distinguishing rules, runs, results, evidence, and incidents

Related but distinct concepts:

- **Rule definition:** contract specifying business condition, inputs, applicability scope, code, version, and handling level.
- **Evaluation run:** one execution of a rule set over a data version at a defined time; carries `run_id` and run status.
- **Rule result:** conclusion of **one rule on one evaluated subject or group** in a run; carries outcome, scope, and evidence.
- **Evidence:** data/sources proving the check conclusion; may be stored directly in safe form or linked to an access-controlled evidence store.
- **Incident/violation case:** record tracking and remediating one or more failure results, potentially grouped across multiple runs.
- **Metric:** aggregated figure such as failure rate, defective record count, or coverage, computed from results with explicit denominators.

For example, an order missing an address across three consecutive runs may generate **three rule results** (one per `run_id`), while the incident system only needs **one open case** for the same root cause and entity. Conversely, a single run may emit thousands of failure results while a dashboard metric displays one summary line.

```mermaid
flowchart TD
    A["Rule definition + version"] --> C["Evaluation run + snapshot"]
    B["Dataset + reference data"] --> C
    C --> D["Rule results: outcome + scope + evidence"]
    D --> E["Metrics: counts / rates / coverage"]
    D --> F["Quarantine / incident / remediation"]
    F --> G["Fix + re-evaluation"]
    G --> D
    E --> H["Monitoring + alert"]
```

## 3. Stable rule IDs and versioning

**`rule_id`** is a stable identifier for the **meaning of a rule** in the system; never generate it dynamically from run sequence or row numbers. An illustrative naming convention:

```text
DQ.<DOMAIN>.<ENTITY>.<ASSERTION>

DQ.ORDER.DELIVERY_ADDRESS_REQUIRED
DQ.ORDER.UNIQUE_CURRENT_ORDER_ID
DQ.PAYMENT.AMOUNT_MATCHES_SETTLEMENT
DQ.PIPELINE.EVENT_AVAILABLE_WITHIN_SLA
```

IDs should be readable enough to link to documentation, yet **never substitute an ID name for the full rule specification**. A rule contract should define:

| Rule definition field | Example | Role |
| --- | --- | --- |
| `rule_id` | `DQ.ORDER.DELIVERY_ADDRESS_REQUIRED` | Stable link across runs |
| `rule_version` | `1.2.0` | Pinpoints exact logic and parameters at execution |
| `dimension` | `COMPLETENESS` | Completeness; or VALIDITY, ACCURACY, CONSISTENCY, UNIQUENESS, TIMELINESS |
| `target` and `grain` | `orders_current`, one row per order | Defines the checked subject |
| `applicability` | Order requires shipping and is eligible for dispatch | Defines when the rule truly applies |
| `expected_condition` | `shipping_address` non-empty after approved normalization | Pass/fail predicate |
| `reference_policy` | No external reference source needed | If referencing external sources, specify source/version and effective time |
| `severity_policy` | `HIGH` if blocking shipment creation | Handling guidance by real impact |
| `owner` | Order Management Team | Owner responsible for resolution |
| `effective_from`, `effective_to` | Rule validity window | Prevents silently evaluating historical data with new logic |

**When to bump version?** Whenever changing “eligible for shipping,” SLA thresholds, rounding rules, code catalogs, or normalization rules that could alter outcomes, bump the version and preserve history. If a change alters the fundamental meaning, issue a new `rule_id`; two rules sharing an ID with different interpretations ruin historical trends.

Never bind `rule_id` to a single record: the same code applies across many subjects. A unique identifier for each **rule result** can be derived from `run_id + rule_id + rule_version + scope_type + scope_key` using canonical, unique encoding. `rule_id` does not replace `result_id`.

## 4. Check result contract: core fields

A flexible model separates **fields mandatory for every result** from **scope-dependent fields**. The table below is a **recommended schema for practice**, not a mandatory standard across all tools:

| Group | Field | Meaning |
| --- | --- | --- |
| Identity | `result_id` | Result identifier, unique in the result store; deterministically derivable from run/rule/scope |
| Identity | `run_id`, `rule_id`, `rule_version` | Links evaluation run and exact rule logic |
| Classification | `dimension`, `severity` | Quality dimension and impact; severity is independent of outcome |
| Input | `dataset`, `data_snapshot_id`, `source_system` | Evaluated data source and version |
| Input | `event_window_start`, `event_window_end`, `as_of` | Half-open business window and evaluation cutoff |
| Scope | `scope_type`, `scope_key`, `grain` | Granularity level and key identifying the checked region |
| Scope | `affected_field`, `affected_ids_ref` | Impacted field and pointer to failing record IDs if needed |
| Conclusion | `outcome`, `reason_code` | Outcome and code explaining failure or why evaluation could not complete |
| Conclusion | `observed_value`, `expected_condition`, `threshold` | Observed vs. expected/threshold, strongly typed |
| Evaluated set | `total_count`, `eligible_count`, `evaluated_count`, `failed_count` | Denominator/numerator for aggregate results; not mandatory on row-level results |
| Evidence | `evidence_ref`, `evidence_summary`, `reference_version` | Traceable proof, optionally stored in a protected vault |
| Traceability | `evaluated_at`, `engine_version`, `query_or_code_version` | Explains results and ensures reproducibility |
| Remediation | `owner`, `remediation_state` | Coordinates resolution; may live in a separate incident system |

**Data types should be explicit.** Timestamps need time zones; money needs decimal/NUMERIC; `scope_key` can be a JSON object with documented key names or structured columns. If using JSON, enforce types and canonical key ordering when hashing IDs; never rely on arbitrary serialization formatting for durable hashes.

A field-level result may not have `failed_count`; a batch-level result may not have `affected_field`; an under-evidenced reference check must not fabricate `observed_value = 0` just to satisfy a schema. Non-applicable fields must be clearly specified and use `null` appropriately rather than invented values.

### Example FAIL result structure

**Illustrative** JSON. Record `O-102` in the evaluated batch is a paid delivery order with a blank shipping address:

```json
{
  "result_id": "run-20261210-a|DQ.ORDER.DELIVERY_ADDRESS_REQUIRED|1.2.0|row-102",
  "run_id": "run-20261210-a",
  "rule_id": "DQ.ORDER.DELIVERY_ADDRESS_REQUIRED",
  "rule_version": "1.2.0",
  "dimension": "COMPLETENESS",
  "severity": "HIGH",
  "dataset": "orders_current",
  "data_snapshot_id": "orders-snapshot-20261210-1200",
  "scope_type": "FIELD",
  "scope_key": {
    "source_system": "checkout",
    "order_row_id": 102,
    "order_id": "O-102",
    "field": "shipping_address"
  },
  "outcome": "FAIL",
  "reason_code": "REQUIRED_FIELD_EMPTY",
  "expected_condition": "Nonblank address for a paid delivery order",
  "observed_value": {
    "is_null": false,
    "blank_after_trim": true
  },
  "evidence_summary": {
    "delivery_method": "SHIP",
    "order_status": "PAID",
    "field_path": "shipping_address"
  },
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "owner": "order-data-owner"
}
```

`observed_value` contains only **attributes proving the field is blank**, without copying raw personal addresses into quality results. In production, `order_id`, `source_system`, and row identifiers must also obey access policies.

## 5. Designing outcome states: how certain is the conclusion?

A result model should distinguish at least five outcomes:

| `outcome` | Meaning | Example |
| --- | --- | --- |
| `PASS` | Evaluated under proper condition and satisfied | Delivery order has a complete address per rule |
| `FAIL` | Evaluated and violated condition | Paid delivery order has a blank address |
| `SKIPPED` | Rule does not apply per defined condition | In-store pickup order needs no shipping address |
| `INDETERMINATE` | Rule may apply yet lacks evidence/context to conclude | Unknown delivery method, missing reference source, stale reference |
| `ERROR` | Could not run/evaluate properly due to technical failure | Query failure, timeout, failed reading reference table |

For empty batches, store an aggregate `INDETERMINATE` result with `reason_code=NO_DATA` or a dedicated batch `NO_DATA` status. Never auto-report `PASS` when there are zero eligible items without evidence confirming an empty batch was expected.

**`severity` is not an outcome.** A `FAIL` can carry `LOW` severity if impact is minor, `HIGH` when blocking fulfillment, or `CRITICAL` when risking misdirected funds. Conversely, an `ERROR` on an essential rule can still trigger a critical alert because pipeline visibility is lost.

**`reason_code` does not replace outcome.** Two `INDETERMINATE` outcomes—one missing ID (`MISSING_BUSINESS_KEY`), one waiting on references (`REFERENCE_NOT_READY`)—require different remediation paths.

Never fold `SKIPPED`, `INDETERMINATE`, and `ERROR` into `PASS` to inflate rates. When a rule applies only to a subset, compute `eligible_count` from the **applicability condition** before calculating pass rates.

### Illustrative conditional classification

Rule: “`SHIP` orders that are `PAID` or `READY_TO_SHIP` must have a non-blank shipping address.”

| Row | `delivery_method` | `status` | `shipping_address` | Outcome |
| --- | --- | --- | --- | --- |
| O-1 | `SHIP` | `PAID` | `123 Example St` | `PASS` |
| O-2 | `SHIP` | `PAID` | `NULL` | `FAIL` |
| O-3 | `PICKUP` | `PAID` | `NULL` | `SKIPPED` |
| O-4 | `SHIP` | `READY_TO_SHIP` | `"   "` | `FAIL` |
| O-5 | `SHIP` | `CANCELLED` | `NULL` | `SKIPPED` |
| O-6 | `SHIP` | `READY_TO_SHIP` | `48 Sample Rd` | `PASS` |
| O-7 | `SHIP` | `NULL` | `NULL` | `INDETERMINATE` |
| O-8 | `PICKUP` | `READY_TO_SHIP` | `NULL` | `SKIPPED` |

In this example, the truly evaluated set has **4** rows (`PASS=2`, `FAIL=2`), so the failure rate over evaluated rows is **2/4 = 50%**. There are **3** intentionally skipped rows and **1** row with indeterminate applicability. The batch-wide rate `2/8 = 25%` answers a different question; never publish it as “delivery order address error rate” when the denominator of 8 includes orders that do not require delivery.

## 6. Failure scope: where is the defect and how far does it reach?

**Scope** carries two layers of information:

1. **Evaluation scope:** what boundary the rule ran across—e.g., Dec 09 paid-orders batch.
2. **Failure scope:** within that boundary, **which exact fields, records, or groups** violated the rule; these are the targets to fix or verify.

Storing only `dataset=orders` without row or group keys leaves operators unable to locate bad records. Storing only `order_id` when the rule actually measured an entire day misleads readers into thinking every failure maps to one order.

| `scope_type` | Result grain | Example failure | Minimum evidence/scope |
| --- | --- | --- | --- |
| `FIELD` | One field in one record | Blank `shipping_address` | Row key, field path, null/blank flags |
| `ROW` | One logical record | Negative `amount_vnd` on a collection order | Record key, business status, violated condition |
| `KEY_GROUP` | Group of rows sharing a key checked for uniqueness | Two current records sharing `order_id` | Key, row count, row ID list or evidence ref |
| `RELATIONSHIP` | Link between two sources/sets | `order.customer_id` missing in active customers | Relationship key, target source, timestamp, join outcome |
| `PARTITION` | One physical/logical partition | Ingest partition missing vs. manifest | Partition key, expected/observed count, ready status |
| `WINDOW` | A time interval | p95 event-to-available exceeds SLA | `[start,end)`, timezone, denominator, p95, threshold |
| `DATASET` | Entire dataset/snapshot | Invalid status code rate exceeds 2% | Snapshot, aggregate rule, numerator/denominator, threshold |
| `PIPELINE` | End-to-end flow or run | Table refreshed later than target | Job/run ID, checkpoint, update time, expected schedule |

**Do not infer every record in an aggregate scope is defective.** If a 10,000-row partition has a 3% out-of-domain rate, a `PARTITION`-level `FAIL` only means **the partition's threshold rule failed**. It does not mean all 10,000 rows are bad. Provide evidence showing the 300 bad rows and a pointer to their IDs; mark only genuinely violating rows if row-level evaluation ran.

A 3-row duplicate key group represents **3 rows in the violating group** yet only **2 excess rows** when expecting one row per key. Use distinct metric names for the two figures:

```text
duplicate_key_groups = 1
rows_in_duplicate_groups = 3
excess_rows = 3 - 1 = 2
```

For `RELATIONSHIP`, preserve keys on **both sides** and relevant source versions. A join returning multiple rows due to a valid one-to-many relation is not automatically a duplicate defect; confirm **grain and expected cardinality**.

### Cross-source and temporal failure scopes

An event with `event_at` on Dec 09 and `available_at` on Dec 10 belongs to **business window Dec 09** and **ingest partition Dec 10**. Retain both when needed for investigation. Use half-open intervals `[start,end)` to avoid double-counting boundary events across adjacent windows.

Events that never reached the target **have no target row key**; row-level evidence cannot come solely from target tables. Use **source manifests/ID lists** or reconciliation results to emit `MISSING_AT_DESTINATION` for the expected IDs. When only aggregate source counts exist, report conclusions at aggregate scope without fabricating missing IDs.

## 7. Evidence: sufficient to explain, safe to store

Evidence must prove three things:

- **Observation:** what was actually in the data at measurement time? E.g., `shipping_address` was blank or a key appeared three times.
- **Expectation:** why was that a violation? E.g., `PAID` + `SHIP` under that rule version requires an address.
- **Lineage:** where did data come from, at what version, compared against what reference, and using what logic?

| Evidence category | Example | Storage guidance |
| --- | --- | --- |
| Observed attributes | `is_null=true`, row count = 3, lag = 37 min | Strongly typed values; avoid stringifying everything |
| Expected condition | `required_when=SHIP_AND_PAID`, `max_latency_minutes=30` | Attach `rule_version` and parameters |
| Affected rows/groups | `order_row_id=102`, `duplicate_key=O-9` | Access-controlled keys; ID lists can be stored separately |
| Reference evidence | Confirmed gateway transaction, approved code catalog | `reference_source`, ID, snapshot, and effective timestamp |
| Pipeline trace | `run_id`, `source_partition`, `job_commit_id`, offset | Reconstruct flow and locate failure stage |
| Aggregate evidence | `failed_count=25` out of `eligible_count=1000` | Attach window, cutoff, query version, and filters |

**A reference source is not automatically ground truth.** Comparing orders against a replica of the same orders table only proves the two copies are consistent. To verify **monetary accuracy**, use an authoritative evidence source such as confirmed/reconciled payment events at **matching key, timestamp, and net/gross amount definition**.

### Avoid storing sensitive data in evidence unnecessarily

For addresses, emails, phone numbers, government IDs, or transactions:

- Prefer storing **null/blank flags, lengths, violation types, masked values, or appropriate hashes** instead of raw values.
- When raw values are strictly required for investigation, use a **separate evidence store** with access control, encryption, access audit logs, and retention limits.
- Never expose sensitive values in alert messages, metric labels, exceptions, public dashboards, or logs.
- **Hashing does not automatically de-identify personal data**; for small or predictable value spaces, values can still be inferred. Consider HMAC/salts, policies, and intended use.

For aggregate evidence across millions of rows, do not embed every failing row inside one JSON blob: store `failed_count` and an `evidence_ref` pointing to an access-controlled ID list or query snapshot. Include a **documented sampling method** for fast triage, though samples never replace exact totals or full ID lists when full remediation is required.

## 8. Designing results to compute metrics without miscounting

A rule can execute at multiple levels. Decide upfront **what entity each result represents** and **whether one entity can emit multiple results**.

### 8.1. Row-level rules

If a rule checks 1,000 rows and writes one outcome per row, compute:

\[
\text{Evaluated count}=\text{PASS count}+\text{FAIL count}
\]

\[
\text{Failure rate}_{evaluated}=
\frac{\text{FAIL count}}{\text{PASS count}+\text{FAIL count}}\times100\%
\]

Publish `SKIPPED`, `INDETERMINATE`, and `ERROR` alongside it. Never label `failure_rate_evaluated` as “total dataset failure rate” if a sizable portion of data **was not evaluated**.

You can add:

\[
\text{Evaluation coverage}=
\frac{\text{PASS count}+\text{FAIL count}}{\text{Total rows in target set}} \times100\%.
\]

Note that `evaluation_coverage` here is **evaluation coverage**, distinct from **source-to-target arrival coverage**. If the metric uses a denominator of **applicable rows**, define `eligible_count` and how unknown-applicability rows are handled.

### 8.2. One row violating multiple rules

Suppose `O-102` lacks an address and has an invalid `amount_vnd`. Two rules emit **two FAIL results**, yet only **one distinct row is affected**. Therefore:

- `failed_rule_results = 2`: failing `(rule, row)` pairs.
- `distinct_failed_rows = 1`: unique rows with at least one defect.

Never sum `failed_count` across rules and call it “dirty records”; that double-counts. Rule-level metrics serve defect-type breakdown; entity-level metrics require `COUNT(DISTINCT business_key)` or an appropriate technical key.

### 8.3. Aggregate threshold rules

A `PARTITION` rule requiring “out-of-domain status rate < 0.5%” should record:

```text
eligible_count = 10000
failed_row_count = 70
observed_invalid_rate = 0.7%
threshold = 0.5%
outcome = FAIL
scope_type = PARTITION
```

Here **`failed_row_count=70`** is the number of rows violating the row condition; **`outcome=FAIL`** is the conclusion on the **partition threshold**. Never extrapolate this as “10,000 FAIL results.” If the partition is not ready or references are stale, the proper outcome may be `INDETERMINATE` with `reason_code=REFERENCE_NOT_READY`.

### 8.4. Correlating with business impact

Severity and remediation priority should also account for **critical entities, consuming systems, and downstream actions at risk**. One monetary error on a settled payout can matter more than thousands of capitalization typos in descriptions. Link violations to revenue, fulfillment, reconciliation, or reports when evidence supports it, without blindly equating every `FAIL` to direct financial loss.

## 9. SQL/PostgreSQL: generating field-level check results

Suppose `orders_current` is a **one-row-per-order snapshot** with columns:

```text
orders_current(
    order_row_id BIGINT PRIMARY KEY,
    order_id TEXT,
    source_system TEXT,
    ingestion_batch_id TEXT,
    delivery_method TEXT,
    status TEXT,
    shipping_address TEXT,
    data_snapshot_id TEXT
)
```

In this example, `delivery_method` is `SHIP` or `PICKUP`; `status` includes `PAID`, `READY_TO_SHIP`, and `CANCELLED`. If `delivery_method` or `status` is missing, **applicability context is insufficient**. Once confirmed `PICKUP` or `CANCELLED`, the shipping-address rule is `SKIPPED`. These choices reflect **assumed business semantics** and must be replaced with actual contracts in production.

### 9.1. Emitting one outcome per row with safe evidence

```sql
-- PostgreSQL. One result per row in the snapshot/batch.
WITH params AS (
    SELECT
        'batch-20261210-01'::text AS batch_id,
        'run-20261210-a'::text AS run_id,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
scoped AS (
    SELECT o.*, p.run_id, p.as_of
    FROM orders_current AS o
    CROSS JOIN params AS p
    WHERE o.ingestion_batch_id = p.batch_id
),
classified AS (
    SELECT
        s.*,
        CASE
            WHEN delivery_method IS NULL OR status IS NULL
                THEN 'INDETERMINATE'
            WHEN delivery_method <> 'SHIP'
              OR status NOT IN ('PAID', 'READY_TO_SHIP')
                THEN 'SKIPPED'
            WHEN shipping_address IS NULL
              OR BTRIM(shipping_address) = ''
                THEN 'FAIL'
            ELSE 'PASS'
        END AS outcome
    FROM scoped AS s
)
SELECT
    run_id,
    'DQ.ORDER.DELIVERY_ADDRESS_REQUIRED'::text AS rule_id,
    '1.2.0'::text AS rule_version,
    'COMPLETENESS'::text AS dimension,
    'FIELD'::text AS scope_type,
    jsonb_build_object(
        'source_system', source_system,
        'order_row_id', order_row_id,
        'order_id', order_id,
        'field', 'shipping_address'
    ) AS scope_key,
    data_snapshot_id,
    as_of,
    outcome,
    CASE
        WHEN outcome = 'FAIL' THEN 'REQUIRED_FIELD_EMPTY'
        WHEN outcome = 'INDETERMINATE'
            THEN 'MISSING_APPLICABILITY_CONTEXT'
        WHEN outcome = 'SKIPPED' THEN 'RULE_NOT_APPLICABLE'
        ELSE 'CONDITION_SATISFIED'
    END AS reason_code,
    'Nonblank address when SHIP and status is PAID or READY_TO_SHIP'
        AS expected_condition,
    jsonb_build_object(
        'address_is_null', shipping_address IS NULL,
        'address_blank_after_trim',
            shipping_address IS NOT NULL
            AND BTRIM(shipping_address) = ''
    ) AS observed_value,
    jsonb_build_object(
        'delivery_method', delivery_method,
        'status', status,
        'column', 'shipping_address'
    ) AS evidence_summary
FROM classified
ORDER BY order_row_id;
```

**Key points:**

1. Results carry **`scope_type=FIELD`** with row key and field name; raw addresses need not be exposed.
2. `INDETERMINATE` triggers when required context is missing. Systems with additional rules can emit `MISSING_DELIVERY_METHOD`/**`MISSING_STATUS`** under dedicated rules to explain root cause.
3. `SKIPPED` means rule not applicable, never `PASS`. `PASS` is recorded only when applicability is confirmed and the address satisfies the rule.
4. `shipping_address='  '` is treated as blank after `BTRIM`. Checking Unicode whitespace or real-world address validity requires different logic and a new version; this rule checks **completeness**, not real-world deliverability.
5. `data_snapshot_id` assumes an immutable or reproducible snapshot. Storing `as_of` alone is insufficient if data is mutated in place.

An operational step can persist this SELECT into `dq_rule_results` per the published schema. Never blindly `INSERT` on every retry without a unique/idempotency key on `(run_id,rule_id,rule_version,scope_type,scope_key)`; otherwise a single failing row generates duplicate results and inflates violation counts.

### 9.2. Aggregating outcomes over the proper denominator

Suppose row results are stored in:

```text
dq_rule_results(
    run_id TEXT,
    rule_id TEXT,
    rule_version TEXT,
    scope_type TEXT,
    scope_key JSONB,
    outcome TEXT,
    reason_code TEXT
)
```

Aggregation query for one rule in a run:

```sql
SELECT
    run_id,
    rule_id,
    COUNT(*) AS total_results,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE outcome = 'SKIPPED') AS skipped,
    COUNT(*) FILTER (
        WHERE outcome = 'INDETERMINATE'
    ) AS indeterminate,
    COUNT(*) FILTER (WHERE outcome = 'ERROR') AS errors,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS failure_pct_on_evaluated
FROM dq_rule_results
WHERE run_id = 'run-20261210-a'
  AND rule_id = 'DQ.ORDER.DELIVERY_ADDRESS_REQUIRED'
  AND scope_type = 'FIELD'
GROUP BY run_id, rule_id;
```

This query assumes **exactly one result per subject for the rule/run**. If the store contains multiple versions, reruns, or append-only events, filter to the active `rule_version` and latest valid result before counting. When `PARTITION` and `FIELD` results coexist in the same table, always filter by `scope_type` and grain; otherwise an aggregate conclusion can be mixed with thousands of child row results.

## 10. SQL: detecting duplicate key groups with group-level evidence

Suppose `orders_current` enforces **one current row per `(source_system,order_id)` within a snapshot**. Duplicate `order_id` is a uniqueness violation here, whereas in an event log multiple rows per `order_id` can be completely valid.

```sql
WITH duplicate_groups AS (
    SELECT
        source_system,
        data_snapshot_id,
        order_id,
        COUNT(*) AS row_count,
        ARRAY_AGG(order_row_id ORDER BY order_row_id) AS row_ids
    FROM orders_current
    WHERE data_snapshot_id = 'orders-snapshot-20261210-1200'
      AND order_id IS NOT NULL
      AND BTRIM(order_id) <> ''
    GROUP BY source_system, data_snapshot_id, order_id
    HAVING COUNT(*) > 1
)
SELECT
    'DQ.ORDER.UNIQUE_CURRENT_ORDER_ID'::text AS rule_id,
    '1.0.0'::text AS rule_version,
    'UNIQUENESS'::text AS dimension,
    'KEY_GROUP'::text AS scope_type,
    jsonb_build_object(
        'source_system', source_system,
        'snapshot_id', data_snapshot_id,
        'order_id', order_id
    ) AS scope_key,
    'FAIL'::text AS outcome,
    'DUPLICATE_BUSINESS_KEY'::text AS reason_code,
    row_count,
    row_count - 1 AS excess_rows,
    to_jsonb(row_ids) AS evidence_row_ids
FROM duplicate_groups
ORDER BY row_count DESC, order_id;
```

Output has one row per **duplicate key group**, not per order or per copy. When `row_count=3`, there is **1 failing group**, **3 rows in duplicate groups**, and **2 excess rows** assuming one row expected. For very large tables, avoid `ARRAY_AGG` of millions of IDs into a single JSON value; store `row_count` and an `evidence_ref` to an access-controlled ID list, or cap samples with an explicit sample size.

Missing `order_id` values are excluded above so `NULL` rows do not merge into one fake duplicate entity. Maintain a **separate key-completeness rule**; otherwise keyless rows vanish from quality reports. If identical IDs legitimately appear across two independent sources, include `source_system` in the scope as shown, or enforce an explicit cross-source shared-key policy.

## 11. SQL: batch- or partition-level threshold checks

Suppose an aggregated partition-metrics table exists:

```text
dq_partition_metrics(
    snapshot_id TEXT,
    partition_key DATE,
    source_system TEXT,
    eligible_count BIGINT,
    failed_count BIGINT,
    computed_at TIMESTAMPTZ
)
```

Illustrative rule: **out-of-domain status rate must not exceed 0.5%** on partitions with at least 100 eligible rows. Threshold and minimum sample size are examples that must be set by business policy.

```sql
WITH measured AS (
    SELECT
        snapshot_id, partition_key, source_system,
        eligible_count, failed_count, computed_at,
        CASE
            WHEN eligible_count > 0
                THEN failed_count::numeric / eligible_count
            ELSE NULL
        END AS invalid_rate
    FROM dq_partition_metrics
    WHERE snapshot_id = 'ingest-snapshot-20261210-1200'
)
SELECT
    'DQ.ORDER.STATUS_DOMAIN_RATE'::text AS rule_id,
    '1.0.0'::text AS rule_version,
    'PARTITION'::text AS scope_type,
    jsonb_build_object(
        'source_system', source_system,
        'partition_key', partition_key,
        'snapshot_id', snapshot_id
    ) AS scope_key,
    eligible_count,
    failed_count,
    ROUND(invalid_rate * 100, 3) AS observed_pct,
    0.5::numeric AS threshold_pct,
    CASE
        WHEN eligible_count = 0 THEN 'INDETERMINATE'
        WHEN eligible_count < 100 THEN 'INDETERMINATE'
        WHEN invalid_rate > 0.005 THEN 'FAIL'
        ELSE 'PASS'
    END AS outcome,
    CASE
        WHEN eligible_count = 0 THEN 'NO_DATA'
        WHEN eligible_count < 100 THEN 'INSUFFICIENT_SAMPLE'
        WHEN invalid_rate > 0.005 THEN 'THRESHOLD_EXCEEDED'
        ELSE 'WITHIN_THRESHOLD'
    END AS reason_code
FROM measured
ORDER BY partition_key, source_system;
```

This assumes `eligible_count` and `failed_count` were aggregated under **matching definitions and grain**, `failed_count <= eligible_count`, no negative counts exist, and only snapshot-processed partitions appear. Before relying on this for decisions, validate the quality of the **input metrics table** itself; if `failed_count > eligible_count` or versions are missing, do not emit `PASS`/`FAIL` as valid outcomes.

A partition absent from the metrics table will also **be absent** from this SELECT. To detect missing partitions, LEFT JOIN against an `expected_partitions`/schedule table and emit `NO_DATA` or `MISSING_PARTITION` per policy. Never mistake “no metrics row” for “zero errors.”

## 12. Java 17+: typed result model and safe evidence

Java can run checks in APIs, consumers, or pipelines. The example below uses `record`, `enum`, and `Map` to specify rule ID, outcome, scope, and safe evidence:

```java
import java.time.Instant;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class DeliveryAddressRule {
    enum Outcome { PASS, FAIL, SKIPPED, INDETERMINATE, ERROR }
    enum ScopeType { FIELD, ROW, KEY_GROUP, PARTITION, WINDOW, DATASET }

    record Order(
        long rowId,
        String orderId,
        String sourceSystem,
        String deliveryMethod,
        String status,
        String shippingAddress
    ) {}

    record RuleResult(
        String runId,
        String ruleId,
        String ruleVersion,
        ScopeType scopeType,
        Map<String, String> scopeKey,
        Outcome outcome,
        String reasonCode,
        Map<String, Boolean> observedFlags,
        Instant evaluatedAt
    ) {}

    private static final String RULE_ID =
        "DQ.ORDER.DELIVERY_ADDRESS_REQUIRED";
    private static final String RULE_VERSION = "1.2.0";
    private static final Set<String> REQUIRED_STATES =
        Set.of("PAID", "READY_TO_SHIP");

    static RuleResult evaluate(Order order, String runId, Instant at) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(runId);
        Objects.requireNonNull(at);

        boolean addressNull = order.shippingAddress() == null;
        boolean addressBlank = !addressNull
            && order.shippingAddress().isBlank();

        Outcome outcome;
        String reason;
        if (order.deliveryMethod() == null || order.status() == null) {
            outcome = Outcome.INDETERMINATE;
            reason = "MISSING_APPLICABILITY_CONTEXT";
        } else if (!"SHIP".equals(order.deliveryMethod())
                || !REQUIRED_STATES.contains(order.status())) {
            outcome = Outcome.SKIPPED;
            reason = "RULE_NOT_APPLICABLE";
        } else if (addressNull || addressBlank) {
            outcome = Outcome.FAIL;
            reason = "REQUIRED_FIELD_EMPTY";
        } else {
            outcome = Outcome.PASS;
            reason = "CONDITION_SATISFIED";
        }

        // Never place raw addresses in evidence or logs.
        return new RuleResult(
            runId,
            RULE_ID,
            RULE_VERSION,
            ScopeType.FIELD,
            Map.of(
                "rowId", Long.toString(order.rowId()),
                "field", "shipping_address",
                "source", Objects.toString(order.sourceSystem(), "UNKNOWN")
            ),
            outcome,
            reason,
            Map.of(
                "addressIsNull", addressNull,
                "addressBlankAfterTrim", addressBlank
            ),
            at
        );
    }

    public static void main(String[] args) {
        Order order = new Order(
            102L, "O-102", "checkout", "SHIP", "PAID", "   "
        );
        RuleResult result = evaluate(
            order, "run-20261210-a", Instant.parse("2026-12-10T05:01:00Z")
        );
        System.out.println(result.outcome());    // FAIL
        System.out.println(result.reasonCode()); // REQUIRED_FIELD_EMPTY
    }
}
```

The example uses `String.isBlank()` (Java 11+) to detect Java-recognized whitespace strings, whereas the SQL sample uses `BTRIM`. **These two normalization routines are not guaranteed identical across all Unicode characters**; when running two engines, establish a shared normalization contract and test edge cases. `REQUIRED_STATES` is only an exercise rule; production requires catalog versions, configuration sources, and effective dates.

In large systems, separate responsibilities:

- **Rule evaluator** takes data and reference context, returning outcomes in a uniform type.
- **Result writer** handles idempotency, batching, and audit persistence.
- **Evidence service** manages evidence pointers and masks sensitive fields.
- **Metric aggregator** rolls up results by exact grain and scope.
- **Incident handler** opens cases and coordinates remediation.

Avoid mixing shipping business logic, reference-table queries, alert dispatch, and email sending inside a single `evaluate` method. Separation of concerns makes checks repeatable and prevents unintended side effects on job retries.

## 13. From check results to remediation and monitoring

An effective operational flow:

```mermaid
flowchart TD
    A["Receive batch / snapshot / event window"] --> B["Verify rule version & reference"]
    B --> C["Execute rules at defined grain"]
    C --> D["Persist result + scope + evidence"]
    D --> E["Aggregate metrics, coverage, defects"]
    D --> F{"Outcome / severity?"}
    F -->|Severe FAIL| G["Quarantine / block risky operations"]
    F -->|Low FAIL| H["Flag + schedule remediation"]
    F -->|INDETERMINATE / ERROR| I["Investigate context or check engine"]
    F -->|PASS / SKIPPED| J["Proceed per policy"]
    G --> K["Verify, fix source, backfill"]
    H --> K
    I --> K
    K --> L["Re-evaluate with new version + snapshot"]
    E --> M["Dashboard / SLA / alert"]
```

### Idempotent result persistence

A rerun can produce identical records; without deduplication, dashboards report rising defect counts even when data is unchanged. Use a canonical unique key on `(run_id, rule_id, rule_version, scope_type, scope_key)` with `UPSERT`/`MERGE` or immutable event versions. When running against a **new snapshot**, assign a new `run_id`/`snapshot_id` to preserve accurate history.

**Never delete past violation history when a record is fixed.** When a new run returns `PASS`, the incident ticket can transition to `RESOLVED` after downstream reconciliation; the old `FAIL` result remains point-in-time audit evidence. When a rule changes version, distinguish “data was fixed” from “check criteria changed.”

### Tracking distinct metrics

| Metric | Question answered | Notes |
| --- | --- | --- |
| `failed_rule_results` | How many checks failed? | One record can emit multiple FAILs |
| `distinct_failed_rows` | How many unique records have at least one defect? | Requires exact grain key |
| `evaluation_coverage` | How many target subjects reached PASS/FAIL? | Exclude SKIPPED/INDETERMINATE/ERROR |
| `indeterminate_count` | How many subjects lacked a conclusion? | Investigate references, missing context, lateness |
| `rule_execution_error_count` | How many evaluations failed technically? | Never interpret as bad input data |
| `quarantine_backlog` | How many open defective cases remain unhandled? | Distinguish new defects from repeated detections across runs |
| `time_to_detect` / `time_to_resolve` | How long did detection and remediation take? | Depends on clear start/end timestamp definitions |
| `reopen_count` | How many resolved defects recurred? | Traces persistent logic or source bugs |

Alerting on a **single failure rate** triggers false alarms when denominators are tiny, batches are incomplete, or versions just changed. Attach `rule_id`, version, source/partition, time window, denominator, failure count, trend, severity, owner, and an access-controlled evidence link to every alert.

## 14. Pitfalls to avoid

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Using `is_valid=false` with no rule ID | Unclear which condition failed; hard to fix | Stable `rule_id`/version and reason codes |
| Deriving rule IDs from row position or temp job names | IDs shift across runs | Governed, versioned rule registry |
| Folding `SKIPPED`/`INDETERMINATE` into `PASS` | Overstates quality rates | Separate outcomes and compute coverage |
| Treating all `ERROR` outcomes as data defects | Masks check-engine outages | Separate execution failures from data violations |
| Storing only table name without row/group keys | Cannot locate affected records | Record `scope_type`, `scope_key`, evidence ref |
| Emitting partition FAIL and flagging every row as bad | Exaggerates failure blast radius | Separate threshold conclusion from individual FAIL rows |
| Storing full raw PII as evidence | Raises data-exposure risk | Minimize, control access, encrypt, enforce retention |
| Copying checked data as the reference source | Checks PASS while data remains wrong | Choose independent evidence sources per purpose |
| Storing run time without snapshot/version | Cannot reproduce after updates/backfills | Store snapshot, as-of, and reference versions |
| Summing FAILs across rules as corrupted-row count | Double-counts multi-rule failing rows | Aggregate by distinct row/business key |
| Deduplicating source rows before measuring duplicates | Destroys duplicate and retry evidence | Measure both physical and logical rows per grain |
| Retaining only a few error samples as the whole set | Cannot remediate all affected cases | Store exact totals and evidence ref to full error set |
| Conflating current-state tables with event logs | Flags valid multi-event orders as duplicates | Lock grain and business key before validating |

## 15. Practice exercise

A pipeline receives **2,000 physical rows** in batch `B-27`. After checking valid event IDs:

- There are **20 excess rows** from resent duplicate event IDs.
- There are **10 rows missing event IDs**, so it is unknown whether they duplicate one another.
- After picking one row per valid ID and retaining the 10 ID-less rows, **1,980 subjects** are evaluated by a mandatory rule.
- Results for that rule: `PASS=1,920`, `FAIL=30`, `SKIPPED=20`, `INDETERMINATE=10`, `ERROR=0`.
- Among the 30 FAIL results, 5 cases also violate a separate amount rule.

**Questions:**

1. Can we state there are **2,000 unique events**? Explain the difference between `received_rows`, excess rows, and missing-ID records.
2. Compute the FAIL rate over subjects reaching `PASS` or `FAIL`; state the denominator.
3. Why cannot the sum of FAIL results across two rules be treated as the number of unique defective records?
4. Design a `scope_key` for a missing-address violation; which values belong directly in the key and which belong in an access-controlled evidence store?
5. If the amount-accuracy check could not run because the payment table was not ready, choose `FAIL`, `SKIPPED`, `INDETERMINATE`, or `ERROR`? State the criteria distinguishing the last two states.
6. If a dashboard reports `FAIL=30` at row scope and `FAIL=1` at partition scope due to threshold breach, can it report “31 defective records”?
7. List the fields required to audit `B-27` results three months later after both rules and source data have been updated.

**Self-check hints:**

- FAIL rate on evaluated set = `30/(1,920+30) = 30/1,950 ≈ 1.5385%`. `SKIPPED` and `INDETERMINATE` are excluded from this denominator.
- The 20 excess rows were deduplicated by valid key; the 10 missing-ID rows **do not prove** 10 distinct events. State uncertainty explicitly.
- 5 rows failing two rules increase **rule-level FAIL count**, not unique **defective records**, since they are already within the 30.
- Missing payment table **because reference data is not ready** usually maps to `INDETERMINATE` with `REFERENCE_NOT_READY`; if query/code crashes abnormally while reading the source, use `ERROR` with an execution error code.
- One partition-level FAIL is **one threshold conclusion**, not an extra defective row.

## Pre-production rule-result design checklist

- [ ] Stable `rule_id`, `rule_version`, and implementation definitions with clear owners.
- [ ] Quality dimension, applicability, authoritative source, and thresholds match business needs.
- [ ] `run_id`, snapshot/cutoff, window, source, and data versions are traceable.
- [ ] `scope_type`, `scope_key`, and grain accurately identify failure scope.
- [ ] Outcomes distinguish `PASS`, `FAIL`, `SKIPPED`, `INDETERMINATE`, `ERROR`.
- [ ] Reason codes state why it failed or why no conclusion was possible.
- [ ] Evidence includes observed/expected, reference source, timestamps/versions; no sensitive data leaked.
- [ ] Denominators, numerators, coverage, and error counts avoid double-counting across rules or scopes.
- [ ] Partition/window outcomes are never extrapolated as all rows failing.
- [ ] When sampling evidence, record sampling method and pointer to full error set if needed.
- [ ] Handles retries/idempotency and retains pre-/post-fix or backfill result history.
- [ ] Clear owner, severity, remediation path, reproducibility, and SLA-based alerts.

## Key takeaways

A useful data quality check result answers **which rule**, **what was checked**, **what was concluded**, **on what evidence**, **at what failure scope**, and **against which data/rule versions it can be verified**. **Rule IDs** provide stable identity; **evidence** explains conclusions; **failure scope** targets remediation to the exact records or groups affected. In **DATA_QUALITY**, designing these three into a structured contract underpins SQL/Java validation, data profiling, tracking the six quality dimensions, pipeline monitoring, and controlled remediation.
