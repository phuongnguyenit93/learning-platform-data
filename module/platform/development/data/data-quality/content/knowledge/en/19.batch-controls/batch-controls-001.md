# Placing Checkpoints at Ingestion, Staging, and Data Output

A pipeline ingests **10,000 order events** from a source into an analytics table. The job finishes successfully, and the target table has **9,950 rows**. Has the batch data quality passed? You cannot conclude that from the job status or from the output row count alone. It is possible that **20 events never arrived from the source**, **30 events arrived but were quarantined due to errors**, or there was a failure writing to the target table. These three cases require **different checkpoints**, different evidence, and different remediation.

The lesson **"Placing Checkpoints at Ingestion, Staging, and Data Output"** belongs to the **Batch Controls** chapter of the **DATA_QUALITY** module. The module evaluates data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking format alone. Learners practice data profiling, defining rules/metrics, anomaly detection, error record handling, pipeline monitoring, and quality control using **SQL/Java**. This lesson designs checks across three main boundaries: **ingestion → staging/validation → published output**.

> **Principle:** A checkpoint only confirms **the conditions of that boundary**. A match in `raw → staging` does not prove `source → raw` is complete; a match in `accepted → published` does not prove quarantined records are valid; equal row counts between two tables do not prove **the same key set and the same values**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **ingestion checkpoints**, **staging checkpoints**, and **output checkpoints** by responsibility, scope, and timing.
2. Identify **grain, event keys, manifests, time windows, watermarks, and finalized period evidence** before running checks.
3. Measure **expected/observed coverage**, retries, duplicate attempts, conflicting payloads, and event uniqueness.
4. Classify **ACCEPTED/QUARANTINED**, control validity, completeness, uniqueness, and reference errors, and fully account for evaluation results.
5. Reconcile **key sets, row counts, and values** between accepted and published without losing or duplicating transactions.
6. Design **PASS/WARN/BLOCK/UNKNOWN** and **READY_WITH_LIMITATIONS** statuses based on consumer risk.
7. Use PostgreSQL SQL to build control tables and compute metrics for the three checkpoints.
8. Use Java 17+ to aggregate check results without automatically converting missing values into PASS.
9. Design safe **gating, batch states, idempotency, auditing, replay, and restatement**.
10. Calculate and explain batch check scenarios through worked exercises with answers.

## 2. Why Place Checkpoints at Multiple Boundaries?

An illustrative architecture:

```text
                 SOURCE SYSTEM
            expected batch manifest
                       │
                       ▼
         ┌─────────────────────────┐
         │ CP1 — INGESTION         │
         │ event IDs, coverage,    │
         │ duplicate deliveries,   │
         │ schema, watermark       │
         └────────────┬────────────┘
                      │
                      ▼
             RAW — IMMUTABLE
                      │
                      ▼
         ┌─────────────────────────┐
         │ CP2 — STAGING           │
         │ parsing, rules, keys,   │
         │ reference, accepted vs  │
         │ quarantine, coverage    │
         └────────────┬────────────┘
                      │
                ┌─────┴────────┐
                ▼              ▼
             ACCEPTED       QUARANTINE
                │              │
                ▼              └─► versioned repair/replay
         ┌─────────────────────────┐
         │ CP3 — OUTPUT            │
         │ accepted↔published keys │
         │ count/amount, freshness,│
         │ consumer readiness      │
         └────────────┬────────────┘
                      │
                      ▼
           PUBLISHED SNAPSHOT
          dashboard / finance / ML
```

| Checkpoint | What does it prove? | What does it not prove on its own? |
|---|---|---|
| **CP1 — Ingestion** | Were events from the source received, identified, and durably recorded according to contract? | Whether the data is business-valid or published |
| **CP2 — Staging** | Was every raw event evaluated, classified, and kept with a complete reason? | Whether raw covers the entire source or whether the output fact matches |
| **CP3 — Output** | Does published have the exact accepted set eligible for release, with correct values and within deadline? | Whether the source is complete, quarantined items are resolved, or all consumers may use it |

Results of each checkpoint must be **recorded independently**, then aggregated into a **release decision**. Do not turn a `PASS` at CP3 into a `PASS` for the entire pipeline.

## 3. Batch Contract: Without a Denominator, There Is No Completeness

A batch contract requires at minimum:

```text
batch_id                 = orders-web-2026-12-09-v1
dataset_id               = order_fact
tenant_id                = T1
source_system            = WEB
event_grain              = (tenant, source, event_id)
business_grain           = (tenant, order_id)  [e.g., 1 event/order]
window                   = [2026-12-09T00:00Z, 2026-12-10T00:00Z)
manifest_expected_events = 10000 (unique event IDs)
manifest_version         = manifest-v1
source_watermark         = end_of_window + allowed_lateness
schema_version           = order-event-v4
rules_version            = order-rules-v7
reference_version        = mappings-v3
as_of                    = 2026-12-10T08:00Z
source_snapshot_id       = raw-snapshot-D-v1
consumer_policy_version  = varies by consumer
```

### 3.1. Choosing the Right Grain

The **event-level grain** in the example is one row per `(batch_id,event_id)` after applying the source namespace. `delivery_id` identifies a **message delivery attempt**, which can differ when the broker retries the same event.

In practice, one `order_id` can generate `CREATE`, `UPDATE`, and `CANCEL`. In that case, **multiple events for one order are valid**, whereas the `order_fact` table typically holds **one current state** per order. When so:

- Do not require `COUNT(raw_events)=COUNT(order_fact)`.
- There must be an event→order contract specifying CDC ordering, versions, and cancellations.
- Reconcile using **the set of applied events, lineage tables, resulting state, and monetary totals with the same semantics**.

The SQL examples below intentionally assume **one event corresponds to one fact row** to clearly illustrate the three checkpoints. Do not copy a 1:1 condition directly into systems with aggregation or multi-event CDC.

### 3.2. Closing a Period Does Not Mean Full Receipt

`manifest_closed=TRUE` means the source has confirmed the period scope and expected count under the contract. If the source reports 10,000 events while raw only has 9,980 unique events, **20 are still missing**. Conversely, an open window with 9,980 events cannot be said to be missing **exactly** 20 if the expected manifest has not yet reliably finalized.

Distinguish among:

- **Event time:** which business period the event occurred in.
- **Ingestion time:** when the event arrived at the system.
- **Window end/cutoff:** the boundary defining the event set.
- **Watermark:** the progress level of the source and the accepted lateness threshold.
- **Finalization:** finalized evidence (manifest, source checkpoint, reconciliation).
- **Evaluation `as_of`:** the specific point in time at which check metrics are computed.

**Never use raw counts as both numerator and denominator** to claim 100% coverage.

## 4. Running Example: 10,000 Expected, 9,950 Published

The WEB source sends data for batch D with the following verified numbers:

| Metric | Value | Interpretation |
|---|---:|---|
| `expected_unique_events` | 10,000 | Confirmed by the source per manifest |
| `received_delivery_attempts` | 10,020 | Total delivery attempts, including retries |
| `received_unique_events` | 9,980 | Unique raw events by event key |
| `retry_delivery_attempts` | 40 | `10020−9980` identified duplicate deliveries |
| `conflicting_event_payloads` | 0 | No same event ID with different payload hashes |
| `stage_accepted_events` | 9,950 | Passed rules, valid output |
| `stage_quarantined_events` | 30 | Has raw record and reason code, not published |
| `published_fact_events` | 9,950 | Written to fact once per event key |
| `accepted_without_fact` | 0 | No accepted event lost during publication |
| `fact_without_accepted` | 0 | No fact outside the accepted set |
| `value_mismatch_keys` | 0 | Amount/currency for the same key matches |
| `p95_publication_latency` | 8 minutes | Duration measured over eligible events |

Calculations:

\[
\text{Receipt coverage}=\frac{9980}{10000}=99.8\%
\]

\[
\text{Stage decision coverage}=\frac{9950+30}{9980}=100\%
\]

\[
\text{Accepted share of raw}=\frac{9950}{9980}\approx99.6994\%
\]

\[
\text{Quarantine share of raw}=\frac{30}{9980}\approx0.3006\%
\]

\[
\text{Published share of expected}=\frac{9950}{10000}=99.5\%
\]

Thus, **20 events never reached raw** and **30 events arrived but were quarantined**. Under a 1:1 contract where all accepted records are published, the total difference between expected and published is **50**:

```text
10000 expected
  - 20 missing at receipt
  - 30 quarantined after validation
= 9950 published
```

**Do not call these 50 rows "50 errors of the same kind."** The 20 missing rows may stem from source/ingestion issues; the 30 quarantined rows have **raw data and specific reasons**. The 40 retries are also not 40 business-duplicate events, because they were deduplicated by event ID and payload. If two deliveries share an event ID but have **different payloads**, that is a conflict to block, not a safe retry.

### 4.1. Distinguishing Checkpoint PASS from Readiness

With the numbers above:

- CP1 detects **99.8% source coverage**, which can be `WARN` or `BLOCK` depending on the consumer and source.
- CP2 can be `PASS_PARTITION`: all 9,980 raw events were decided exactly once; **30 quarantined items** still must be managed.
- CP3 can be `PASS_RECONCILIATION`: all 9,950 accepted events are present in the fact table with correct values; however, it **does not confirm** all 10,000 source events arrived.
- **Finance** policy requires 100% source coverage, 0 quarantine, p95 ≤ 5 minutes → **NOT_READY**.
- **Ops dashboard** policy allows at least 99.5% raw/published coverage, quarantine at most 0.5%, p95 ≤ 15 minutes, non-critical errors only, with disclosure/owner/expiry → can be **READY_WITH_LIMITATIONS**.

Two consumers have **different usage permissions**, not two arbitrary definitions of "right/wrong data."

## 5. Checkpoint 1 — Ingestion: Did the Source Arrive Completely and Uniquely?

CP1 runs upon receiving files, message batches, micro-batches, or partitions. Check in order:

1. **Correct batch identification**: batch ID, tenant, source, window, and schema version.
2. **Authoritative manifest**: expected unique event count, checksum or expected key list, source, closing date, and signature/approval.
3. **File/message integrity**: checksum, encoding, compression, size, parsing, and record framing.
4. **Idempotent deliveries**: multiple deliveries with the same event ID and same payload do not produce a second raw event.
5. **Conflicting payloads**: same event ID but different hashes → block or investigate; do not arbitrarily apply `DISTINCT ON`.
6. **Timestamp/watermark**: correct period, no timezone confusion, late arrivals, and finalization.
7. **Scope and authorization**: is this source/tenant authorized to send and store this data type?
8. **Raw immutability**: store original input, ingestion metadata, and lineage for replay.
9. **Source completeness**: observed unique vs expected, missing partitions/keys, and valid `expected=0` events with separate evidence.

### 5.1. Denominator of Receipt Coverage

\[
R_{\mathrm{receipt}}
=\frac{\text{observed unique source keys}}
       {\text{manifest expected unique source keys}}
\]

Compute only when `expected>0` and the contract is verified. If `observed>expected`, do not let the ratio exceed 100% and conclude "over-complete": this is **OVER_DELIVERY / SCOPE_MISMATCH** requiring investigation.

If there is no manifest, the status is **UNKNOWN_EXPECTED**, not `observed/observed=100%`.

### 5.2. Periods with Zero Events

A batch with zero transactions can be **valid** if the source confirms **expected=0**, the watermark is closed, and policy permits empty periods. In that case, `0/0` is undefined; return `EMPTY_VALID` or `NOT_APPLICABLE` with evidence, rather than defaulting coverage to 100% or failing.

If a dataset **should emit heartbeats** yet no events are observed, silence must be checked via an **expected slots/heartbeat contract**, not by treating "no data" as proof that "everything passed."

### 5.3. Duplicate Retries vs Business Duplicates

```text
Delivery-001: event E17, hash H1
Delivery-002: event E17, hash H1  ← idempotent retry
Delivery-003: event E17, hash H2  ← payload conflict

Event E18: order O5 (UPDATE)
Event E19: order O5 (CANCEL)     ← can be two valid events
```

Do not use `COUNT(DISTINCT order_id)` as the event count when CDC permits multiple events per order. **Source duplicate event IDs with different payloads** require checking sequence/version or collision bugs; do not automatically pick the "latest copy" unless the contract allows it.

## 6. Checkpoint 2 — Staging: Is Every Raw Event Processed with Explanation?

At the staging checkpoint, the goal is to **evaluate each raw event** without losing rejected data.

### 6.1. Rule Groups

| DQ Dimension | Illustrative staging rule | Outcome on violation |
|---|---|---|
| Completeness | `order_id`, `event_at`, currency, amount required | QUARANTINE or request source fix |
| Validity | `amount_minor≥0` for appropriate order types; delivery code in catalog | QUARANTINE, versioned reason |
| Accuracy | Reconcile order/amount against authoritative source or verification sample | REVIEW/QUARANTINE depending on confidence |
| Consistency | Currency/amount/status match reference tables at the same effective time | BLOCK/QUARANTINE on contradiction |
| Uniqueness | One decision per event key; business key matches fact grain | Do not emit duplicate rows |
| Timeliness | Staging processed before deadline, no use of not-yet-effective reference | WARN/BLOCK per SLA |

### 6.2. Separating ACCEPTED and QUARANTINED

Each raw event in the finalized snapshot has exactly **one** current decision:

\[
|\text{RAW}|=|\text{ACCEPTED}|+|\text{QUARANTINED}|
\]

This equality is only strong enough when **key sets** are also checked, because equal counts can still hide a missing raw key offset by a non-raw key inserted into the decision table. Measure:

- `raw_without_stage` = number of raw events with no decision.
- `stage_without_raw` = decisions with no raw input.
- `multiple_decisions_per_event` = events with multiple current statuses (must equal 0).
- `rule_version_mismatch` and `reference_version_mismatch`.
- `quarantine_missing_reason` or missing owner/expiry.
- `accepted_invalid_key`, `duplicate_business_keys` at the fact grain.

### 6.3. Quarantine Is Managed Data, Not Deleted Data

Each quarantined record needs:

```text
batch_id, tenant_id, source_system, event_id
source_snapshot_id, raw_payload_hash
rule_version, reference_version
decision=QUARANTINED
reason_codes (can be multiple)
observed_values, evidence_ref
quarantine_created_at, owner, severity
repair_plan_id, retry_count, next_action_at
```

Do not exclude error records from all reports and claim `accepted_quality=100%` is sufficient. The accepted rate speaks only to the **received set**, not **missing source records**. Quarantine rates must be tracked by **reason, severity, source, and backlog age**.

### 6.4. Rules and References Must Be Effective at the Right Time

If the catalog code `PICK_UP` is added effective Dec 10, do not apply it to a Dec 01 event simply because the batch ran on Dec 11. Use **event time or business-effective time** per contract, recording rule/reference versions and effective windows. When a rule changes, perform a versioned replay and retry records with relevant reasons; do not silently overwrite old states.

A **reference JOIN** returning two rows for one event can multiply accepted counts. Before deciding, count valid matches:

- `0`: no mapping → `UNKNOWN_REFERENCE`.
- `1`: can be evaluated.
- `>1`: `AMBIGUOUS_REFERENCE`, block or quarantine.

Do not use `LIMIT 1` to hide overlapping reference data.

## 7. Checkpoint 3 — Output: Does Published Contain Exactly What Is Eligible?

The output checkpoint executes **before or inside the publication transaction** and must be re-verified after commit.

### 7.1. Three Reconciliation Layers

1. **Key set reconciliation**: event IDs from accepted eligible for publish must appear in fact, and fact must contain no unaccepted events.
2. **Value reconciliation**: amount, currency, tenant, order_id, event version, and critical business fields must match **on the same key**.
3. **Aggregate reconciliation**: total amount, order count, revenue, partitions, and group totals must match where the contract permits comparison.

Equal counts or monetary totals are **not enough**. For example, accepted has two orders `A=1,000,000`, `B=100,000`; fact has `A=100,000`, `B=1,000,000`. The sum is still **1,100,000**, yet both orders are recorded wrong. Values must be checked by **event/business key**.

### 7.2. Freshness, Latency, and Consumer Readiness

- `publication_latency`: elapsed time from a meaningful source milestone until consumers can read the data.
- `batch_deadline`: hard release cutoff, e.g., before 09:00.
- `data_age`: how old the newest data is at the time the consumer reads it.
- `source_coverage`: whether enough source data arrived, independent of fact matching accepted.
- `quarantine_impact`: how many rows/amount/entities could not be published.

A good `p95 latency` **does not prove** every batch met its deadline; if a settlement publication arrives late, a separate hard deadline is needed. Do not average `p95` across multiple batches and call it pipeline-wide p95.

### 7.3. Snapshots and Release Authorization

Even when facts reconcile properly, publication requires:

- Schema/API contract matching the consumer version.
- Approved access permissions and tenant/purpose restrictions.
- Reproducible publication snapshot/version without un-audited overwrites of old data.
- Upsert keyed at the right grain, outbox/transaction to avoid double emission under retry.
- Mark **PUBLISHED** only when the transaction completes and evidence exists.
- Consumers receive `READY`/`PROVISIONAL` metadata along with limitations or expiry if applicable.

If the fact table is an **aggregation of multiple events**, do not apply event↔fact key-set equality; maintain a reconcilable lineage/ledger and aggregate rules instead.

## 8. All Three Checkpoints Must Link to the Same Run and Snapshot

An evaluation identity should include:

```text
batch_id, dataset_id
tenant_id, source_system, business_window
source_snapshot_id, manifest_id
as_of, evaluation_run_id
schema_version, rule_version, reference_version
consumer_use_case, policy_version
checkpoint_name, checkpoint_status
reason_codes, evidence_refs
assessed_at, decision_valid_until
```

For each batch, do not take CP1 from snapshot v1, CP2 from v2, and CP3 from v3 and conclude the whole chain passed. If a checkpoint runs after backfill, **re-evaluate dependent checkpoints** against the new snapshot or prove compatibility under contract.

### 8.1. Check Dependency Graph

```text
Source manifest finalized
       │
       ▼
CP1 identity + dedup + receipt counts
       │
       ▼
Frozen raw unique snapshot
       │
       ▼
CP2 rule/ref validation + accepted/quarantine
       │
       ▼
Frozen accepted input
       │
       ▼
CP3 fact key/value reconciliation + publication gate
       │
       ▼
Consumer-use-case readiness
```

**Pipeline job state** (`SUCCESS`, `FAILED`) differs from **data quality state** (`PASS`, `WARN`, `BLOCK`, `UNKNOWN`). A job can succeed while data is missing, or a retried job can recover while old checkpoints must be superseded.

## 9. PASS, WARN, BLOCK, and UNKNOWN: Evidence-Based States

| Status | When? | Impact |
|---|---|---|
| **PASS** | Sufficient evidence, all checkpoint hard gates pass | Permits next checkpoint |
| **WARN** | Discrepancy accepted by policy, no hard gate violated | Proceed conditionally, attach evidence and monitor |
| **BLOCK** | Verified mandatory violation: event conflict, missing keys, wrong money, wrong access | Halt publication / remediate per runbook |
| **UNKNOWN** | Missing manifest, metric, snapshot finalization, hash, or check did not run | Do not treat as PASS; collect evidence |

### 9.1. A Gate Can Have Both Hard Failures and Missing Evidence

Example:

```text
duplicate_business_key_excess = 3  (KNOWN FAILURE)
manifest_verified             = NULL (UNKNOWN)
```

Store **both reasons**. The final decision is **BLOCK** due to the known violation, while the dashboard still surfaces the missing manifest so investigation is not incomplete. Conversely, if there are no known errors but CP1 lacks a manifest, the status is **UNKNOWN**, not PASS or BLOCK based on "0 error rows."

### 9.2. Precedence and Automation Limits

A safe precedence order:

```text
KNOWN HARD FAILURE        → BLOCK / NOT_READY
NO HARD FAILURE + UNKNOWN → UNKNOWN / NOT_MEASURABLE
PASS MINIMUM + LIMITATION → WARN / READY_WITH_LIMITATIONS
ALL REQUIRED GATES PASS   → PASS / READY
```

**Do not turn a checkpoint WARN into READY for every consumer.** Finance may mandate 100% source coverage, while Ops may use provisional figures at 99.5% coverage with explicit disclosure.

## 10. Thresholds Must Be Tied to Consumer and Impact

Illustrative policies for the batch in Section 4:

| Condition | Finance settlement | Operations dashboard |
|---|---|---|
| Receipt coverage | 100% | ≥99.5% |
| Published/expected coverage | 100% | ≥99.5% |
| Quarantine share/raw | 0% | ≤0.5% if non-critical errors only |
| Duplicate delivery attempts | Allowed if same event+payload, properly deduped | Same |
| Conflicting event payload | **0**, hard BLOCK | **0**, hard BLOCK |
| Accepted↔fact key/value mismatch | **0**, hard BLOCK | **0**, hard BLOCK |
| Business key/permission critical violation | **0**, hard BLOCK | **0**, hard BLOCK |
| p95 publication latency | ≤5 minutes | ≤15 minutes |
| Partial data allowed | No | Requires **owner, banner, expiry, repair plan** |

With the example data: Finance is **NOT_READY** due to missing source data, quarantine, and 8-minute latency vs. the 5-minute threshold; Ops **can be READY_WITH_LIMITATIONS** because the gap is allowed by policy, **provided the 30 quarantined items contain no mandatory-block errors** and provisional publication conditions are satisfied.

**The thresholds 99.5%, 0.5%, and 5/15 minutes are pedagogical numbers only.** Production must consider regulatory obligations, financial risk, customer/tenant segments, per-row impact, and actual deadlines. Do not game averages by loosening policies after seeing the results.

## 11. PostgreSQL: Three-Checkpoint Control Data Model

Examples use **PostgreSQL 15+**. To illustrate the mechanics, assume **one standardized raw event corresponds to one accepted or quarantined row; one accepted event corresponds to one fact row**. When data involves multi-event CDC per order, design grain and reconciliation differently.

### 11.1. Manifest and Deliveries

```sql
CREATE TABLE dq_batch_manifest (
    batch_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    source_watermark TIMESTAMPTZ,
    schema_version TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    manifest_ref TEXT NOT NULL,
    CHECK (expected_unique_events >= 0),
    CHECK (window_end > window_start),
    CHECK (BTRIM(manifest_ref) <> '')
);

CREATE TABLE dq_ingest_delivery (
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    delivery_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    raw_payload JSONB NOT NULL,
    PRIMARY KEY (batch_id, delivery_id),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(payload_hash) <> '')
);
```

At the delivery layer, **`delivery_id` is unique** per batch, yet multiple deliveries may exist for an `event_id`. To compute the unique raw event set, you must **verify that identical event IDs carry identical payloads** or have an approved source versioning mechanism. On hash conflict, **do not arbitrarily pick one delivery**.

### 11.2. Staging Decisions

```sql
CREATE TABLE dq_stage_decision (
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    order_id TEXT,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    decision_status TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    amount_minor NUMERIC(24,0),
    currency_code TEXT,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id, event_id),
    CHECK (decision_status IN ('ACCEPTED','QUARANTINED')),
    CHECK (
        decision_status <> 'ACCEPTED'
        OR (
            order_id IS NOT NULL
            AND amount_minor IS NOT NULL
            AND currency_code IS NOT NULL
            AND reason_code = 'OK'
        )
    )
);
```

For `QUARANTINED` decisions, raw payloads and full reasons may reside in separate audit/violation tables. A single primary `reason_code` keeps the example concise; production needs multiple reasons, severity, owner, policy version, and remediation status. `PRIMARY KEY (batch_id,event_id)` prevents an event from having two **current** decisions in a batch, but an **append-only attempt history** is needed to retain prior check results on replay.

### 11.3. Published Output

```sql
CREATE TABLE dq_published_order_fact (
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    amount_minor NUMERIC(24,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_version TEXT NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,event_id)
);
```

**Additions required for production:** properly namespaced global event/order keys across batches, publication history versions, access controls, source→fact lineage, and audit logs. A batch-scoped PK does not automatically prevent **the same event** from reappearing in another batch; that belongs to pipeline-wide idempotency rules.

### 11.4. Consumer Policies

```sql
CREATE TABLE dq_batch_consumer_policy (
    dataset_id TEXT NOT NULL,
    use_case TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    min_receipt_coverage NUMERIC(8,6) NOT NULL,
    min_published_coverage NUMERIC(8,6) NOT NULL,
    max_quarantine_share NUMERIC(8,6) NOT NULL,
    max_p95_latency_ms BIGINT NOT NULL,
    allow_provisional BOOLEAN NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (dataset_id,use_case,policy_version),
    CHECK (min_receipt_coverage > 0
           AND min_receipt_coverage <= 1),
    CHECK (min_published_coverage > 0
           AND min_published_coverage <= 1),
    CHECK (max_quarantine_share BETWEEN 0 AND 1),
    CHECK (max_p95_latency_ms >= 0)
);

INSERT INTO dq_batch_consumer_policy (
    dataset_id, use_case, policy_version,
    min_receipt_coverage, min_published_coverage,
    max_quarantine_share, max_p95_latency_ms,
    allow_provisional, approved_by, approved_at
)
VALUES
('order_fact','FINANCE_SETTLEMENT','finance-v1',
 1.000000,1.000000,0.000000,300000,FALSE,
 'finance-owner','2026-12-01T00:00:00Z'),
('order_fact','OPS_DASHBOARD','ops-v1',
 0.995000,0.995000,0.005000,900000,TRUE,
 'ops-owner','2026-12-01T00:00:00Z');
```

Policies require **scope/tenant, effective period, owner/approval, hard rules, and immutable versioning**. Do not overwrite policy v1 after decisions have been published; when changing thresholds, create v2 and shadow-compare on the same snapshot.

## 12. SQL Checkpoint 1: Counting Retries, Unique Events, and Conflicts

`$1` is `batch_id`. The query keeps one row per event and distinguishes **repeated deliveries** from **conflicting payloads**.

```sql
WITH per_event AS (
    SELECT
        batch_id,
        event_id,
        COUNT(*)::BIGINT AS deliveries,
        COUNT(DISTINCT payload_hash)::BIGINT
            AS payload_variants
    FROM dq_ingest_delivery
    WHERE batch_id = $1
    GROUP BY batch_id, event_id
),
counts AS (
    SELECT
        COALESCE(SUM(deliveries),0)::BIGINT
            AS delivery_attempts,
        COUNT(*)::BIGINT AS unique_events,
        COALESCE(SUM(deliveries - 1),0)::BIGINT
            AS duplicate_delivery_attempts,
        COUNT(*) FILTER (WHERE payload_variants > 1)
            AS conflicting_event_keys
    FROM per_event
)
SELECT
    m.batch_id,
    m.expected_unique_events,
    c.delivery_attempts,
    c.unique_events,
    c.duplicate_delivery_attempts,
    c.conflicting_event_keys,
    m.manifest_closed,
    m.manifest_verified,
    CASE
        WHEN m.expected_unique_events > 0
        THEN ROUND(
            c.unique_events::NUMERIC
            / m.expected_unique_events, 6
        )
        ELSE NULL
    END AS receipt_coverage,
    CASE
        WHEN m.manifest_closed IS FALSE
          OR m.manifest_verified IS FALSE
            THEN 'UNKNOWN_NOT_FINAL'
        WHEN c.conflicting_event_keys > 0
            THEN 'BLOCK_PAYLOAD_CONFLICT'
        WHEN c.unique_events > m.expected_unique_events
            THEN 'BLOCK_OVER_DELIVERY'
        WHEN m.expected_unique_events = 0
            THEN 'EMPTY_NEEDS_POLICY'
        WHEN c.unique_events < m.expected_unique_events
            THEN 'GAP_NEEDS_CONSUMER_POLICY'
        ELSE 'PASS_RECEIPT'
    END AS receipt_precheck
FROM dq_batch_manifest AS m
CROSS JOIN counts AS c
WHERE m.batch_id = $1;
```

For the running example:

```text
expected_unique_events        = 10000
delivery_attempts             = 10020
unique_events                 = 9980
duplicate_delivery_attempts   = 40
conflicting_event_keys        = 0
receipt_coverage              = 0.998000
receipt_precheck              = GAP_NEEDS_CONSUMER_POLICY
```

**Important:**

- `duplicate_delivery_attempts=40` is the count of repeated deliveries per event ID; this can be normal in at-least-once systems **if payloads are unchanged and deduplication is accurate**.
- `conflicting_event_keys>0` must be investigated: an event ID with multiple differing payloads is no longer a safe retry.
- `COUNT(*)` on the delivery table **is not the unique source event count**.
- `manifest_closed=true` and `manifest_verified=true` are gating conditions, but must be set from real source evidence.
- If no manifest row exists, the query returns 0 rows; the workflow must treat this as `UNKNOWN_MANIFEST`, not PASS.
- When `expected=0`, handle **empty-valid** separately with evidence; do not divide by 0.

### 12.1. Unique Raw Snapshot Must Be Frozen Before Staging

To pick one representative per event ID **after confirming no conflicting payloads exist**, you can use:

```sql
SELECT DISTINCT ON (batch_id, event_id)
    batch_id, event_id, payload_hash, raw_payload, received_at
FROM dq_ingest_delivery
WHERE batch_id = $1
ORDER BY batch_id, event_id, received_at, delivery_id;
```

Do not use this query **in place of preflight**: `DISTINCT ON` still picks one row even when two payloads differ, masking errors. In production, create an immutable raw snapshot, record its hash/snapshot ID, and use proper event keys and versions so downstream checkpoints do not read a mutating set.

## 13. SQL Checkpoint 2: Checking the Accepted/Quarantine Partition

From the unique `raw_keys` set and the decision table, identify **raw events missing a decision** and **decisions without raw input**. Do not merely compare two counts.

```sql
WITH raw_keys AS (
    SELECT DISTINCT batch_id, event_id
    FROM dq_ingest_delivery
    WHERE batch_id = $1
),
stage AS (
    SELECT *
    FROM dq_stage_decision
    WHERE batch_id = $1
),
summary AS (
    SELECT
        (SELECT COUNT(*) FROM raw_keys)
            AS raw_unique,
        (SELECT COUNT(*) FROM stage)
            AS stage_decisions,
        (SELECT COUNT(*) FROM stage
         WHERE decision_status = 'ACCEPTED')
            AS accepted_count,
        (SELECT COUNT(*) FROM stage
         WHERE decision_status = 'QUARANTINED')
            AS quarantined_count,
        (SELECT COUNT(*)
         FROM raw_keys r
         LEFT JOIN stage s
           ON s.batch_id = r.batch_id
          AND s.event_id = r.event_id
         WHERE s.event_id IS NULL)
            AS raw_without_decision,
        (SELECT COUNT(*)
         FROM stage s
         LEFT JOIN raw_keys r
           ON r.batch_id = s.batch_id
          AND r.event_id = s.event_id
         WHERE r.event_id IS NULL)
            AS decision_without_raw,
        (SELECT COUNT(*) FROM stage
         WHERE decision_status = 'QUARANTINED'
           AND (reason_code IS NULL
             OR BTRIM(reason_code) = ''))
            AS quarantined_without_reason
)
SELECT
    *,
    CASE
        WHEN raw_without_decision > 0
          OR decision_without_raw > 0
          OR stage_decisions <> raw_unique
          OR quarantined_without_reason > 0
            THEN 'BLOCK_STAGE_RECONCILIATION'
        ELSE 'PASS_STAGE_PARTITION'
    END AS stage_precheck
FROM summary;
```

**Expected output in the example:** `raw_unique=9980`, `stage_decisions=9980`, `accepted_count=9950`, `quarantined_count=30`, with both key-set differences equal to 0.

However, this query **is not sufficient for release** if staging used unapproved rules/references, amounts/currencies are wrong, business keys are duplicated, or source input has payload conflicts. Those checks must be added to the gate per the **rule registry and business contract**; do not use `PASS_STAGE_PARTITION` to hide other failures.

### 13.1. Computing Quarantine Rate Without Denominator Traps

```sql
SELECT
    COUNT(*) FILTER (
        WHERE decision_status = 'QUARANTINED'
    ) AS quarantined_rows,
    COUNT(*) AS evaluated_raw_events,
    ROUND(
        COUNT(*) FILTER (
            WHERE decision_status = 'QUARANTINED'
        )::NUMERIC
        / NULLIF(COUNT(*),0), 6
    ) AS quarantined_share
FROM dq_stage_decision
WHERE batch_id = $1;
```

The share `30/9980≈0.003006` = **0.3006%**. If `evaluated_raw_events=0`, the ratio is `NULL`, not automatically 0%. If staging is still missing decisions, dividing by `COUNT(stage)` does not represent all raw events: **block comparisons** until stage coverage is complete.

### 13.2. Checking Business Keys Separate from Event Keys

Assuming **each order has only one accepted event** in the batch:

```sql
SELECT
    order_id,
    COUNT(*) AS accepted_rows
FROM dq_stage_decision
WHERE batch_id = $1
  AND decision_status = 'ACCEPTED'
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Every returned row is a **candidate duplicate business key** under the assumed grain and must be verified. If the source permits multiple events per order, the query may validly return multiple rows: adjust the grain or check only the appropriate latest state/version. Do not confuse duplicate delivery attempts with duplicate business keys.

## 14. SQL Checkpoint 3: Reconciling Key Sets and Values

A fact table with exactly 9,950 rows can still be wrong if keys were swapped or amounts were multiplied. The query below detects **missing, extra, and key-level value mismatches**.

```sql
WITH accepted AS (
    SELECT
        batch_id, event_id, order_id,
        amount_minor, currency_code
    FROM dq_stage_decision
    WHERE batch_id = $1
      AND decision_status = 'ACCEPTED'
),
fact AS (
    SELECT
        batch_id, event_id, order_id,
        amount_minor, currency_code
    FROM dq_published_order_fact
    WHERE batch_id = $1
),
diff AS (
    SELECT
        a.event_id AS accepted_event_id,
        f.event_id AS fact_event_id,
        CASE
            WHEN a.event_id IS NULL
                THEN 'FACT_WITHOUT_ACCEPTED'
            WHEN f.event_id IS NULL
                THEN 'ACCEPTED_NOT_PUBLISHED'
            WHEN a.order_id IS DISTINCT FROM f.order_id
              OR a.amount_minor IS DISTINCT FROM f.amount_minor
              OR a.currency_code IS DISTINCT FROM f.currency_code
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS comparison_status
    FROM accepted a
    FULL OUTER JOIN fact f
      ON f.batch_id = a.batch_id
     AND f.event_id = a.event_id
)
SELECT
    (SELECT COUNT(*) FROM accepted) AS accepted_events,
    (SELECT COUNT(*) FROM fact) AS published_events,
    COUNT(*) FILTER (
        WHERE comparison_status = 'ACCEPTED_NOT_PUBLISHED'
    ) AS accepted_without_fact,
    COUNT(*) FILTER (
        WHERE comparison_status = 'FACT_WITHOUT_ACCEPTED'
    ) AS fact_without_accepted,
    COUNT(*) FILTER (
        WHERE comparison_status = 'VALUE_MISMATCH'
    ) AS value_mismatch_keys,
    (SELECT SUM(amount_minor)
     FROM accepted) AS accepted_amount_minor,
    (SELECT SUM(amount_minor)
     FROM fact) AS published_amount_minor
FROM diff;
```

In the example, all three **key/value differences equal 0**, accepted count and fact count are both 9,950, and accepted amount = published amount **over the same key set and valid currency**.

**Limitations to note:**

- `SUM(amount_minor)` is typed `NUMERIC` per the schema, avoiding `BIGINT` addition overflow. If multiple currencies are stored, reconcile **per currency**—never add USD and VND.
- Equality between accepted and fact values does not prove **both match the authoritative source**; additional accuracy/reference reconciliation is required.
- If an accepted event does not produce a one-to-one fact row due to contract aggregation, replace the event-to-event `FULL OUTER JOIN` with lineage/aggregate-specific checks.
- Publication timeliness and release authorization are **separate gates**, not inferred from key-set match results.

### 14.1. Do Not Confuse Equal Total Amounts with Correct Per-Key Values

```text
ACCEPTED:
  O1 = 1000000
  O2 =  100000

PUBLISHED:
  O1 =  100000
  O2 = 1000000

SUM of both = 1100000, yet 2/2 orders have wrong amounts.
```

Therefore, **count reconciliation and sum reconciliation are aggregate checks only**. **Key-wise amount/currency/payload reconciliation** is required to identify which records are wrong and prevent offsetting errors.

## 15. SQL: Persisting Verified Metrics for Consumer Decisions

To avoid combining scattered measurements from multiple snapshots, create **one measurement record per evaluation**. Metrics must be computed/verified by CP1–CP3 against the same source snapshot, rule, reference, and publication versions; do not trust numbers self-reported by a job.

```sql
CREATE TABLE dq_batch_gate_measure (
    evaluation_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    source_snapshot_id TEXT NOT NULL,
    assessed_at TIMESTAMPTZ NOT NULL,
    delivery_attempts BIGINT,
    raw_unique_events BIGINT,
    conflicting_event_keys BIGINT,
    raw_without_decision BIGINT,
    decision_without_raw BIGINT,
    accepted_events BIGINT,
    quarantined_events BIGINT,
    critical_quarantine_events BIGINT,
    duplicate_business_key_excess BIGINT,
    published_events BIGINT,
    accepted_without_fact BIGINT,
    fact_without_accepted BIGINT,
    value_mismatch_keys BIGINT,
    accepted_amount_minor NUMERIC(24,0),
    published_amount_minor NUMERIC(24,0),
    p95_publication_latency_ms BIGINT,
    receipt_final BOOLEAN,
    stage_verified BOOLEAN,
    publication_committed BOOLEAN,
    evidence_verified BOOLEAN,
    schema_compatible BOOLEAN,
    access_approved BOOLEAN,
    evidence_ref TEXT,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    publication_version TEXT NOT NULL
);
```

`NULL` fields are allowed to **detect unmeasured metrics**, not to `COALESCE(NULL,0)` and falsely claim zero errors. Once ready to persist metrics in production, add `CHECK (value>=0)`, policy keys, scope FKs, owners, and corresponding measurement evidence; this script focuses on gate semantics.

### 15.1. Computing Readiness on a Single Evaluation Instead of a Generic Score

Suppose `$1` is `evaluation_id` and policies are approved for the target dataset/consumer. The example below checks **known hard failures first**, then classifies unknown and provisional states.

```sql
WITH m AS (
    SELECT
        g.*,
        b.dataset_id,
        b.expected_unique_events,
        b.manifest_closed,
        b.manifest_verified
    FROM dq_batch_gate_measure AS g
    JOIN dq_batch_manifest AS b
      ON b.batch_id = g.batch_id
    WHERE g.evaluation_id = $1
),
scoped AS (
    SELECT
        m.*,
        p.use_case,
        p.policy_version,
        p.min_receipt_coverage,
        p.min_published_coverage,
        p.max_quarantine_share,
        p.max_p95_latency_ms,
        p.allow_provisional,
        CASE
            WHEN expected_unique_events > 0
             AND raw_unique_events IS NOT NULL
            THEN raw_unique_events::NUMERIC
                 / expected_unique_events
            ELSE NULL
        END AS receipt_coverage,
        CASE
            WHEN expected_unique_events > 0
             AND published_events IS NOT NULL
            THEN published_events::NUMERIC
                 / expected_unique_events
            ELSE NULL
        END AS published_coverage,
        CASE
            WHEN raw_unique_events > 0
             AND quarantined_events IS NOT NULL
            THEN quarantined_events::NUMERIC
                 / raw_unique_events
            ELSE NULL
        END AS quarantine_share
    FROM m
    JOIN dq_batch_consumer_policy p
      ON p.dataset_id = m.dataset_id
),
flags AS (
    SELECT
        s.*,
        (
            access_approved IS FALSE
            OR schema_compatible IS FALSE
            OR conflicting_event_keys > 0
            OR raw_unique_events > expected_unique_events
            OR raw_without_decision > 0
            OR decision_without_raw > 0
            OR accepted_events + quarantined_events
                <> raw_unique_events
            OR duplicate_business_key_excess > 0
            OR critical_quarantine_events > 0
            OR accepted_without_fact > 0
            OR fact_without_accepted > 0
            OR value_mismatch_keys > 0
            OR published_events <> accepted_events
            OR accepted_amount_minor
                <> published_amount_minor
            OR receipt_coverage < min_receipt_coverage
            OR published_coverage < min_published_coverage
            OR quarantine_share > max_quarantine_share
            OR p95_publication_latency_ms
                > max_p95_latency_ms
        ) IS TRUE AS known_failure,
        (
            manifest_closed IS DISTINCT FROM TRUE
            OR manifest_verified IS DISTINCT FROM TRUE
            OR receipt_final IS DISTINCT FROM TRUE
            OR stage_verified IS DISTINCT FROM TRUE
            OR publication_committed IS DISTINCT FROM TRUE
            OR evidence_verified IS DISTINCT FROM TRUE
            OR schema_compatible IS NULL
            OR access_approved IS NULL
            OR evidence_ref IS NULL
            OR BTRIM(evidence_ref) = ''
            OR expected_unique_events <= 0
            OR delivery_attempts IS NULL
            OR raw_unique_events IS NULL
            OR conflicting_event_keys IS NULL
            OR raw_without_decision IS NULL
            OR decision_without_raw IS NULL
            OR accepted_events IS NULL
            OR quarantined_events IS NULL
            OR critical_quarantine_events IS NULL
            OR duplicate_business_key_excess IS NULL
            OR published_events IS NULL
            OR accepted_without_fact IS NULL
            OR fact_without_accepted IS NULL
            OR value_mismatch_keys IS NULL
            OR accepted_amount_minor IS NULL
            OR published_amount_minor IS NULL
            OR p95_publication_latency_ms IS NULL
        ) IS TRUE AS missing_evidence
    FROM scoped AS s
),
classified AS (
    SELECT
        *,
        CASE
            WHEN known_failure THEN 'NOT_READY'
            WHEN missing_evidence THEN 'UNKNOWN'
            WHEN (
                raw_unique_events < expected_unique_events
                OR quarantined_events > 0
            ) AND allow_provisional
                THEN 'READY_WITH_LIMITATIONS'
            WHEN (
                raw_unique_events < expected_unique_events
                OR quarantined_events > 0
            ) THEN 'NOT_READY'
            ELSE 'READY'
        END AS readiness_status
    FROM flags
)
SELECT
    batch_id, source_snapshot_id,
    use_case, policy_version,
    ROUND(receipt_coverage,6) AS receipt_coverage,
    ROUND(published_coverage,6) AS published_coverage,
    ROUND(quarantine_share,6) AS quarantine_share,
    known_failure, missing_evidence,
    readiness_status,
    CASE
        WHEN readiness_status = 'READY_WITH_LIMITATIONS'
        THEN expected_unique_events - raw_unique_events
        ELSE 0
    END AS disclosed_missing_at_receipt,
    CASE
        WHEN readiness_status = 'READY_WITH_LIMITATIONS'
        THEN quarantined_events
        ELSE 0
    END AS disclosed_quarantine_count
FROM classified
ORDER BY use_case, policy_version;
```

**Gate interpretation:**

- **Known failure** includes payload conflicts, accepted/fact key-set or value mismatches, unauthorized access, and consumer threshold violations.
- **Missing evidence** includes missing manifests, unfinalized states, missing metrics, or missing evidence references.
- `(...) IS TRUE` avoids bugs caused by SQL three-valued logic with `NULL`; missing metrics are tracked separately.
- `READY_WITH_LIMITATIONS` appears only when **policy allows it**, minimum thresholds are met, and source/quarantine gaps require disclosure.
- The output remains an **evaluation proposal**; the executor must verify approval, disclosure, limitation owner, expiry, effective policy, and transactions before publishing.

**Production additions needed:** guard against negative/overflowing metrics, policy effective dates, exactly one policy version per consumer, verifying all rows share the same snapshot/rule/ref, exact current vs expected key reconciliation, hard deadlines, purpose-based security, and auditing. The metric table must be **populated from verification queries**, not from values manually adjusted by operators to pass thresholds.

### 15.2. Source-Wide Thresholds Do Not Replace Segment Checks

`receipt_coverage=99.8%` can hide all 20 events of a critical merchant or a missing source partition. When risk is concentrated, also check:

- `expected/received` by tenant/region/merchant/partition.
- Key list of missing events when the source can provide it.
- Sensitive transaction sets and total amounts by finalized source.
- Input/output deltas by currency and business date.
- Late events by source, covering full periods and deadlines.

Do not simply relax overall thresholds to inflate the number of `READY` batches.

## 16. Batch States and Atomic Publication

Checkpoints do not merely produce metrics; they must **control the publication flow**.

```text
BATCH_CREATED
   → INGESTING
   → RECEIPT_CHECKED
   → STAGING_CHECKED
   → OUTPUT_PREPARED
   → OUTPUT_RECONCILED
   → PUBLISH_APPROVED
   → PUBLISHED
   → CONSUMER_ACKNOWLEDGED
   → COMPLETED

Side paths:
   BLOCKED / WAITING_FOR_SOURCE / QUARANTINED_PARTIAL
   REPLAYING / RESTATING / ROLLED_BACK / SUPERSEDED
```

### 16.1. Pre-Commit and Post-Commit Checks

**Pre-commit:**

1. Pin the source snapshot, accepted set, and policy version.
2. Compute output in a **staging table/temporary partition**.
3. Reconcile keys, values, counts, currency, and deadline.
4. Evaluate hard gates and release permissions.
5. Commit or atomically swap partitions/outbox only when all conditions pass.

**Post-commit:**

1. Confirm the exact `publication_version`, hash/checkpoint, and actual fact counts.
2. Reconcile consumption/consumer acknowledgment.
3. Record checkpoint results with `run_id, policy_version, evidence_ref`.
4. If the consumer reads a different snapshot than the one checked, **do not reuse the old checkpoint**; re-verify.
5. When post-commit checks fail, freeze/rollback or publish a versioned fix; do not delete old audit trails.

### 16.2. Avoiding TOCTOU: Checked Before, Mutated Later

**Time-of-check to time-of-use** occurs when a snapshot is verified at 08:00, yet before commit at 08:05 another job backfills or alters the accepted set. CP3's result then **no longer reflects the data being released**.

Mitigations:

- Use transaction/snapshot isolation, immutable input manifests, and locked partition swaps.
- Bind decisions to `input_snapshot_id` and `output_candidate_hash`.
- Verify generation/version immediately before commit.
- Block concurrent writers on the same scope or use optimistic compare-and-swap.
- Use outbox/transactional commits to avoid "DB committed but message not sent" or vice versa.

**"Exactly once"** in output effects does not happen merely because a broker delivers a message once. It requires idempotency keys, unique constraints, and appropriate atomicity.

## 17. Java 17+: An Evaluator Aggregating Three Checkpoints

The Java snippet illustrates the **measured contract** from ingestion/staging/output without accessing a DB or reading files directly. It uses `BigDecimal` for ratios and `BigInteger` to avoid overflow when summing counts. When a metric is unmeasured, it returns `UNKNOWN` rather than defaulting to 0 errors.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class BatchCheckpointGate {
    enum State {
        READY, READY_WITH_LIMITATIONS, NOT_READY, UNKNOWN
    }

    record Policy(
        String useCase,
        BigDecimal minReceiptCoverage,
        BigDecimal minPublishedCoverage,
        BigDecimal maxQuarantineShare,
        long maxLatencyMs,
        boolean allowProvisional
    ) {
        public Policy {
            Objects.requireNonNull(useCase);
            Objects.requireNonNull(minReceiptCoverage);
            Objects.requireNonNull(minPublishedCoverage);
            Objects.requireNonNull(maxQuarantineShare);
            if (useCase.isBlank()
                    || minReceiptCoverage.signum() <= 0
                    || minReceiptCoverage.compareTo(BigDecimal.ONE) > 0
                    || minPublishedCoverage.signum() <= 0
                    || minPublishedCoverage.compareTo(BigDecimal.ONE) > 0
                    || maxQuarantineShare.signum() < 0
                    || maxQuarantineShare.compareTo(
                        BigDecimal.ONE) > 0
                    || maxLatencyMs < 0)
                throw new IllegalArgumentException(
                    "Invalid consumer policy"
                );
        }
    }

    record Evidence(
        Boolean manifestClosed,
        Boolean manifestVerified,
        Boolean receiptFinal,
        Boolean stageVerified,
        Boolean publicationCommitted,
        Boolean evidenceVerified,
        Boolean schemaCompatible,
        Boolean accessApproved,
        String evidenceRef
    ) {}

    record Counts(
        Long expected,
        Long deliveryAttempts,
        Long rawUnique,
        Long conflictingPayloadIds,
        Long rawWithoutDecision,
        Long decisionWithoutRaw,
        Long accepted,
        Long quarantined,
        Long criticalQuarantine,
        Long duplicateBusinessKeyExcess,
        Long published,
        Long acceptedWithoutFact,
        Long factWithoutAccepted,
        Long valueMismatchKeys,
        BigInteger acceptedAmountMinor,
        BigInteger publishedAmountMinor,
        Long p95LatencyMs
    ) {}

    record Result(
        State state,
        BigDecimal receiptCoverage,
        BigDecimal publishedCoverage,
        BigDecimal quarantineShare,
        List<String> failures,
        List<String> unknowns,
        List<String> limitations
    ) {}

    static void missing(
            String name, Object value, List<String> unknowns) {
        if (value == null)
            unknowns.add(name + "_UNKNOWN");
    }

    static void nonNegative(
            String name, Long value, List<String> failures) {
        if (value != null && value < 0)
            failures.add(name + "_NEGATIVE");
    }

    static BigDecimal share(long n, long d) {
        return BigDecimal.valueOf(n)
            .divide(BigDecimal.valueOf(d),
                    12, RoundingMode.HALF_UP);
    }

    static Result evaluate(Policy policy, Evidence e, Counts c) {
        Objects.requireNonNull(policy);
        Objects.requireNonNull(e);
        Objects.requireNonNull(c);

        List<String> failures = new ArrayList<>();
        List<String> unknowns = new ArrayList<>();
        List<String> limitations = new ArrayList<>();

        missing("EXPECTED", c.expected(), unknowns);
        missing("DELIVERIES", c.deliveryAttempts(), unknowns);
        missing("RAW_UNIQUE", c.rawUnique(), unknowns);
        missing("PAYLOAD_CONFLICT", c.conflictingPayloadIds(),
                unknowns);
        missing("RAW_WITHOUT_STAGE", c.rawWithoutDecision(), unknowns);
        missing("STAGE_WITHOUT_RAW", c.decisionWithoutRaw(), unknowns);
        missing("ACCEPTED", c.accepted(), unknowns);
        missing("QUARANTINED", c.quarantined(), unknowns);
        missing("CRITICAL_QUARANTINE",
                c.criticalQuarantine(), unknowns);
        missing("BUSINESS_DUPLICATES",
                c.duplicateBusinessKeyExcess(), unknowns);
        missing("PUBLISHED", c.published(), unknowns);
        missing("ACCEPTED_NOT_PUBLISHED",
                c.acceptedWithoutFact(), unknowns);
        missing("FACT_WITHOUT_ACCEPTED",
                c.factWithoutAccepted(), unknowns);
        missing("VALUE_MISMATCH", c.valueMismatchKeys(), unknowns);
        missing("ACCEPTED_AMOUNT", c.acceptedAmountMinor(), unknowns);
        missing("FACT_AMOUNT", c.publishedAmountMinor(), unknowns);
        missing("LATENCY", c.p95LatencyMs(), unknowns);

        if (!Boolean.TRUE.equals(e.manifestClosed()))
            unknowns.add("MANIFEST_NOT_CLOSED");
        if (!Boolean.TRUE.equals(e.manifestVerified()))
            unknowns.add("MANIFEST_NOT_VERIFIED");
        if (!Boolean.TRUE.equals(e.receiptFinal()))
            unknowns.add("RECEIPT_NOT_FINAL");
        if (!Boolean.TRUE.equals(e.stageVerified()))
            unknowns.add("STAGE_NOT_VERIFIED");
        if (!Boolean.TRUE.equals(e.publicationCommitted()))
            unknowns.add("PUBLICATION_NOT_COMMITTED");
        if (!Boolean.TRUE.equals(e.evidenceVerified()))
            unknowns.add("EVIDENCE_NOT_VERIFIED");
        missing("SCHEMA", e.schemaCompatible(), unknowns);
        missing("ACCESS", e.accessApproved(), unknowns);
        if (e.evidenceRef() == null || e.evidenceRef().isBlank())
            unknowns.add("EVIDENCE_REF_MISSING");

        if (Boolean.FALSE.equals(e.schemaCompatible()))
            failures.add("SCHEMA_INCOMPATIBLE");
        if (Boolean.FALSE.equals(e.accessApproved()))
            failures.add("ACCESS_DENIED");

        nonNegative("EXPECTED", c.expected(), failures);
        nonNegative("DELIVERIES", c.deliveryAttempts(), failures);
        nonNegative("RAW_UNIQUE", c.rawUnique(), failures);
        nonNegative("PAYLOAD_CONFLICT",
                c.conflictingPayloadIds(), failures);
        nonNegative("RAW_WITHOUT_STAGE",
                c.rawWithoutDecision(), failures);
        nonNegative("STAGE_WITHOUT_RAW",
                c.decisionWithoutRaw(), failures);
        nonNegative("ACCEPTED", c.accepted(), failures);
        nonNegative("QUARANTINED", c.quarantined(), failures);
        nonNegative("CRITICAL_QUARANTINE",
                c.criticalQuarantine(), failures);
        nonNegative("BUSINESS_DUPLICATES",
                c.duplicateBusinessKeyExcess(), failures);
        nonNegative("PUBLISHED", c.published(), failures);
        nonNegative("ACCEPTED_NOT_PUBLISHED",
                c.acceptedWithoutFact(), failures);
        nonNegative("FACT_WITHOUT_ACCEPTED",
                c.factWithoutAccepted(), failures);
        nonNegative("VALUE_MISMATCH",
                c.valueMismatchKeys(), failures);
        nonNegative("LATENCY", c.p95LatencyMs(), failures);

        BigDecimal receiptCoverage = null;
        BigDecimal publishedCoverage = null;
        BigDecimal quarantineShare = null;

        if (c.expected() != null && c.expected() == 0)
            unknowns.add("ZERO_EXPECTED_NEEDS_EMPTY_POLICY");
        if (c.expected() != null && c.expected() > 0) {
            if (c.rawUnique() != null && c.rawUnique() >= 0) {
                receiptCoverage =
                    share(c.rawUnique(), c.expected());
                if (receiptCoverage.compareTo(BigDecimal.ONE) > 0)
                    failures.add("OVER_DELIVERY");
                if (receiptCoverage.compareTo(
                        policy.minReceiptCoverage()) < 0)
                    failures.add("RECEIPT_BELOW_POLICY");
            }
            if (c.published() != null && c.published() >= 0) {
                publishedCoverage =
                    share(c.published(), c.expected());
                if (publishedCoverage.compareTo(
                        policy.minPublishedCoverage()) < 0)
                    failures.add("PUBLISHED_BELOW_POLICY");
            }
        }
        if (c.rawUnique() != null && c.rawUnique() > 0
                && c.quarantined() != null
                && c.quarantined() >= 0) {
            quarantineShare =
                share(c.quarantined(), c.rawUnique());
            if (quarantineShare.compareTo(
                    policy.maxQuarantineShare()) > 0)
                failures.add("QUARANTINE_ABOVE_POLICY");
        } else if (c.rawUnique() != null && c.rawUnique() == 0) {
            unknowns.add("EMPTY_RAW_NEEDS_POLICY");
        }

        if (c.deliveryAttempts() != null
                && c.rawUnique() != null
                && c.deliveryAttempts() < c.rawUnique())
            failures.add("DELIVERIES_BELOW_UNIQUE");
        if (c.conflictingPayloadIds() != null
                && c.conflictingPayloadIds() > 0)
            failures.add("CONFLICTING_EVENT_PAYLOAD");
        if (c.rawWithoutDecision() != null
                && c.rawWithoutDecision() > 0)
            failures.add("RAW_WITHOUT_STAGE");
        if (c.decisionWithoutRaw() != null
                && c.decisionWithoutRaw() > 0)
            failures.add("STAGE_WITHOUT_RAW");
        if (c.accepted() != null && c.quarantined() != null
                && c.rawUnique() != null) {
            BigInteger stageTotal = BigInteger.valueOf(c.accepted())
                .add(BigInteger.valueOf(c.quarantined()));
            if (!stageTotal.equals(
                    BigInteger.valueOf(c.rawUnique())))
                failures.add("STAGE_PARTITION_MISMATCH");
        }
        if (c.criticalQuarantine() != null
                && c.criticalQuarantine() > 0)
            failures.add("CRITICAL_QUARANTINE");
        if (c.duplicateBusinessKeyExcess() != null
                && c.duplicateBusinessKeyExcess() > 0)
            failures.add("DUPLICATE_BUSINESS_KEY");
        if (c.acceptedWithoutFact() != null
                && c.acceptedWithoutFact() > 0)
            failures.add("ACCEPTED_WITHOUT_FACT");
        if (c.factWithoutAccepted() != null
                && c.factWithoutAccepted() > 0)
            failures.add("FACT_WITHOUT_ACCEPTED");
        if (c.valueMismatchKeys() != null
                && c.valueMismatchKeys() > 0)
            failures.add("VALUE_MISMATCH");
        if (c.published() != null && c.accepted() != null
                && !c.published().equals(c.accepted()))
            failures.add("ACCEPTED_PUBLISHED_COUNT_MISMATCH");
        if (c.acceptedAmountMinor() != null
                && c.publishedAmountMinor() != null
                && !c.acceptedAmountMinor()
                    .equals(c.publishedAmountMinor()))
            failures.add("AMOUNT_RECONCILIATION_MISMATCH");
        if (c.p95LatencyMs() != null
                && c.p95LatencyMs() > policy.maxLatencyMs())
            failures.add("LATENCY_EXCEEDED");

        boolean partialSource = receiptCoverage != null
            && receiptCoverage.compareTo(BigDecimal.ONE) < 0;
        boolean quarantined = c.quarantined() != null
            && c.quarantined() > 0;
        if (partialSource || quarantined) {
            if (policy.allowProvisional()) {
                if (partialSource)
                    limitations.add("SOURCE_GAP_REQUIRES_DISCLOSURE");
                if (quarantined)
                    limitations.add("QUARANTINE_REQUIRES_DISCLOSURE");
            } else {
                failures.add("INCOMPLETE_BATCH_NOT_PERMITTED");
            }
        }

        State state;
        if (!failures.isEmpty())
            state = State.NOT_READY;
        else if (!unknowns.isEmpty())
            state = State.UNKNOWN;
        else if (!limitations.isEmpty())
            state = State.READY_WITH_LIMITATIONS;
        else
            state = State.READY;

        return new Result(
            state, receiptCoverage, publishedCoverage,
            quarantineShare, List.copyOf(failures),
            List.copyOf(unknowns), List.copyOf(limitations)
        );
    }

    public static void main(String[] args) {
        Evidence evidence = new Evidence(
            true, true, true, true, true, true,
            true, true, "source-manifest-and-gate-evidence"
        );
        Counts counts = new Counts(
            10000L, 10020L, 9980L, 0L,
            0L, 0L, 9950L, 30L, 0L, 0L,
            9950L, 0L, 0L, 0L,
            new BigInteger("1240000000"),
            new BigInteger("1240000000"),
            480000L
        );
        Policy finance = new Policy(
            "FINANCE_SETTLEMENT",
            new BigDecimal("1.000000"),
            new BigDecimal("1.000000"),
            BigDecimal.ZERO,
            300000L, false
        );
        Policy ops = new Policy(
            "OPS_DASHBOARD",
            new BigDecimal("0.995000"),
            new BigDecimal("0.995000"),
            new BigDecimal("0.005000"),
            900000L, true
        );

        Result financeResult = evaluate(finance, evidence, counts);
        Result opsResult = evaluate(ops, evidence, counts);

        System.out.println(financeResult.state());
        // NOT_READY
        System.out.println(opsResult.state());
        // READY_WITH_LIMITATIONS
        System.out.println(opsResult.receiptCoverage());
        // 0.998000000000
        System.out.println(opsResult.publishedCoverage());
        // 0.995000000000
        System.out.println(opsResult.quarantineShare());
        // Approx 0.003006012024
        System.out.println(opsResult.limitations());
        // SOURCE_GAP_REQUIRES_DISCLOSURE,
        // QUARANTINE_REQUIRES_DISCLOSURE
    }
}
```

### 17.1. Limitations of the Java Evaluator

- The code **receives pre-computed metrics**; it does not itself verify that 9,980 event IDs are unique at the source or that 9,950 accepted keys match the fact table. The `...Without...` metrics must come from **actual key-set reconciliation SQL**.
- `Boolean.TRUE` for manifest/evidence/access is meaningful only if supplied by an authoritative verification service; a worker must not self-assign TRUE to pass the gate.
- `BigDecimal` is used to compare thresholds; ratios are rounded to 12 decimal places for gating. For razor-thin thresholds, compare exactly via **cross-multiplication with BigInteger** or check error bounds per policy.
- It is not a legal decision engine: separate versioned policies and hard gates are needed for sensitive data, privacy, hard deadlines, business amounts, and minimum accuracy samples.
- `READY_WITH_LIMITATIONS` is a **proposal**. The executor must verify the banner, owner, expiry, and authorization for provisional use before exposing it to consumers.
- `NOT_APPLICABLE/EMPTY_VALID` can be added for batches with `expected=0` and a complete manifest; this example intentionally returns UNKNOWN to avoid automatically allowing unverified empty periods.
- It does not update databases or publish; writes require **transactions, idempotency, and auditing**.

## 18. Operational Design: Small Checkpoints with Evidence

### 18.1. Result and Audit Tables

Each checkpoint should store:

```text
evaluation_id, batch_id, checkpoint_name
source_snapshot_id, input_partition_hash
as_of, started_at, completed_at
policy_version, schema_version
rule_version, reference_version
manifest_ref, expected_keys_ref
raw_count, accepted_count, quarantine_count, fact_count
key_diff_count, value_mismatch_count, duplicate_conflict_count
metric_status, gate_status, reason_codes
evidence_ref, owner, approved_by
publication_version, supersedes_evaluation_id
```

**Reason codes** should be structured, e.g., `RECEIPT_MISSING_SOURCE`, `STAGE_UNDECIDED_EVENT`, `OUTPUT_KEY_MISMATCH`, `LATENCY_EXCEEDED`. Do not store only a single `quality_score=99.5` field: it tells neither which checkpoint failed nor how to recover.

### 18.2. Dashboard Metrics

| Metric | Denominator / Definition | Purpose |
|---|---|---|
| `batch_expected_count` | Number of batches per schedule/source manifest | Detect missing batches |
| `manifest_coverage` | Batches with trustworthy manifest / expected batches | Completeness evidence |
| `receipt_coverage` | Unique received / expected unique | Missing raw |
| `retry_attempts` | Delivery attempts − unique event IDs | At-least-once behavior |
| `conflicting_event_keys` | Event IDs with multiple payload hashes | Raw identity risk |
| `stage_decision_coverage` | Keys with decision / raw unique keys | Detect dropped events |
| `quarantine_share` | Quarantine / raw unique | Remediation load and risk |
| `critical_quarantine_count` | Mandatory-block severity errors | Prevent averaging out |
| `accepted_without_fact` | Accepted keys missing from fact | Output data loss |
| `fact_without_accepted` | Facts without accepted lineage | Unauthorized publication |
| `value_mismatch_keys` | Keys with amount/currency/business mismatch | Accuracy/consistency |
| `p95_publication_latency` | p95 over events with complete timestamps | Timeliness |
| `deadline_breach_count` | Batches missing consumer deadline | SLA |
| `provisional_expired_count` | Provisional publications past `valid_until` | Avoid stale data usage |
| `replay_restate_count` | Number of times corrections had to be released | Pipeline stability |

Count **batches**, **delivery attempts**, **event keys**, **business keys**, and **fact rows** separately; never mix denominators of different grains into one ambiguous metric.

### 18.3. When an Error Occurs, Isolate the Exact Boundary

- CP1 fail: check source, manifest, missing partitions, broker delivery, raw identity, and lateness.
- CP2 fail: check rule/reference versions, parser/schema, nulls, quarantine, decision keys/dedup.
- CP3 fail: check JOINs, upserts, CDC ordering, fact keys, currency/amount, commit/outbox, deadline.
- Consumer fail: check permissions, publication metadata, scope, readiness policy, expiry, and consumer acknowledgment.

**Do not reflexively replay the entire pipeline** when only a small part failed: determine the blast radius, freeze inputs, dry-run, and fix only within the scope supported by evidence.

## 19. Worked Exercises with Answers

### 19.1. Exercise A — Which Checkpoint Catches Which Error?

A batch has:

```text
expected_unique_events = 10000
delivery_attempts      = 10020
raw_unique             = 9980
accepted               = 9950
quarantined            = 30
published              = 9950
payload_conflicts      = 0
accepted_without_fact  = 0
fact_without_accepted  = 0
value_mismatch_keys    = 0
```

**Questions:**

1. Calculate missing events at CP1.
2. Calculate duplicate delivery attempts.
3. Calculate coverage at CP1, decision coverage at CP2, and published coverage vs expected.
4. What is the quarantine rate over raw?
5. Can the whole batch be called 100% complete?

**Answer A:**

1. `10000−9980=20` events not seen at receipt.
2. `10020−9980=40` duplicate delivery attempts; safe retries only if payload hashes/identities match.
3. CP1 `9980/10000=99.8%`. CP2 `(9950+30)/9980=100%`. Published/expected `9950/10000=99.5%`.
4. `30/9980≈0.3006%`.
5. **No.** CP2 classifying all raw events and CP3 publishing all accepted events still do not compensate for 20 missing source events and 30 quarantined items.

### 19.2. Exercise B — Equal Counts, Wrong Key Set

Staging accepted has keys `{A,B,C,D}`. Fact has keys `{A,B,C,E}`; both have 4 rows, and total amounts happen to be equal.

**Question:** Which two checks detect the issue? Can the output checkpoint PASS?

**Answer B:** `accepted_without_fact={D}` gives count=1; `fact_without_accepted={E}` gives count=1. Must **BLOCK_OUTPUT_KEY_MISMATCH**. Equal monetary totals/row counts cannot prove identical datasets. Then reconcile amounts/currencies and why E appeared in fact.

### 19.3. Exercise C — Normal Retry or Payload Conflict?

Three deliveries:

```text
d1: event_id=E7, payload_hash=H1
d2: event_id=E7, payload_hash=H1
d3: event_id=E7, payload_hash=H2
```

**Questions:**

1. How many delivery attempts, unique event keys, and duplicate attempts are there?
2. How many conflicting event keys are there?
3. Can `DISTINCT ON(event_id)` be used to pass CP1?
4. What must be checked before replay?

**Answer C:** There are **3 delivery attempts**, **1 unique event key**, **2 duplicate delivery attempts**, and **1 conflicting event key**. You **cannot** arbitrarily pick one payload. Inspect source event version/sequence, raw contract, hash, and why two payloads occurred; approve remediation, keep the full delivery log, and build the raw snapshot only after resolution.

### 19.4. Exercise D — Same Checkpoints, Different Consumers

For the batch in Exercise A, p95 publication latency is **8 minutes**. Finance requires 100% receipt/published coverage, 0 quarantine, p95 ≤ 5 minutes. Ops allows receipt/published coverage ≥ 99.5%, quarantine ≤ 0.5% if no critical errors, p95 ≤ 15 minutes, with disclosure/owner/expiry.

**Question:** Determine readiness for both consumers and explain why.

**Answer D:**

- **Finance:** **NOT_READY** because receipt 99.8% < 100%, published 99.5% < 100%, quarantine > 0, and p95 8 > 5 minutes.
- **Ops:** can be **READY_WITH_LIMITATIONS** if manifest/snapshot/CP2–CP3/security are all verified, there are no critical quarantines, and there is a **provisional banner, 20 missing raw + 30 quarantine disclosed, owner, expiry, and backfill plan**.
- If `access_approved=FALSE` or any PII event is exposed, **both must BLOCK** under hard rules regardless of coverage percentages.

### 19.5. Exercise E — Wrong Payment Key with Unchanged Total

Accepted:

```text
Order O1 amount_minor = 1000000
Order O2 amount_minor =  100000
```

Fact:

```text
Order O1 amount_minor =  100000
Order O2 amount_minor = 1000000
```

**Question:** Compute each side's total, the number of key mismatches, and why output must BLOCK.

**Answer E:** Both sides total **1,100,000 minor units**, counts are both 2, yet there are **2 key-value mismatches**. For settlement, it must **BLOCK** because each order's amount is wrong. Comparing SUM alone misses two mutually offsetting errors.

### 19.6. Exercise F — Unclosed Batch and Unmeasured Metric

A pipeline has `manifest_closed=FALSE`, `expected_unique_events=NULL` because the manifest has not arrived, `raw_unique=300`, and staging recorded 300 decisions.

**Questions:**

1. Can receipt coverage be computed as 300/300 = 100%?
2. Does 100% CP2 coverage mean the whole batch is ready?
3. What is the status before receiving the manifest?
4. What must be done when the source finally confirms expected=350?

**Answer F:**

1. **No.** The numerator is raw unique, but the denominator **expected is unknown**; do not use raw as a self-referential denominator.
2. **No.** CP2 only knows all received raw events were evaluated; the source may still send more events.
3. `UNKNOWN/WAITING_FOR_MANIFEST`; do not officially release.
4. Finalize the manifest and source watermark, recompute receipt `300/350≈85.7143%`, locate the 50 missing event keys/partitions, and re-run dependent checkpoints as supplemental data arrives.

### 19.7. Exercise G — Backfill After Provisional Publication

Ops published a provisional release with `9950/10000` facts. Later, the source sends the exact **20 missing events** and the team fixes the **30 quarantined items**; all events are accepted without duplicate keys, and the final fact table has 10,000 valid events.

**Question:** Should the old CP1/CP2/CP3 results be overwritten to PASS? What steps are needed to close out?

**Answer G:** **Do not overwrite history.** Create a new source snapshot and evaluation/publication version, idempotently replay the 20 source events and 30 quarantined events under approved rules/references, preserve reason and attempt history, reconcile expected→raw→stage→fact, keys/values/currency, freshness/deadline; notify consumers, mark the provisional release `SUPERSEDED`, and save audit logs. Having the right row count **does not automatically prove** accuracy unless other gates pass.

### 19.8. Exercise H — Propose a Regression Test Suite

A pipeline team plans to upgrade the parser and reference JOIN while optimizing batch performance. Design at least eight regression cases across the three checkpoints.

**Sample Answer H:**

1. Missing or unclosed manifest → `UNKNOWN`, never auto-PASS.
2. Expected=0 with evidence → `EMPTY_VALID` per policy, no division by 0.
3. Duplicate delivery with same event ID/hash → dedup, do not increment raw unique.
4. Same event ID with different hash → `BLOCK_CONFLICT`.
5. Raw event without staging decision → `BLOCK_STAGE_RECONCILIATION`.
6. Reference mapping returns two valid rows → `AMBIGUOUS_REFERENCE`, do not multiply accepted.
7. Stage quarantines 30 records with reasons, not dropped from reconciliation.
8. Accepted key missing in fact despite matching total count → `BLOCK_OUTPUT`.
9. Two offsetting wrong amounts with equal total → key-wise value mismatch.
10. Publication retry for same batch/key creates no duplicate facts.
11. Unauthorized consumer → hard BLOCK despite 100% coverage.
12. Backfill occurs between check and commit → generation/hash guard blocks snapshot change.
13. Provisional past expiry → no longer READY_WITH_LIMITATIONS indefinitely.
14. Good P95 yet missed hard deadline → hard SLA breach per contract.

## 20. Boundary Implementation Checklist and Runbook

### 20.1. Before Running a Batch

- Lock **dataset, tenant, source, grain, business window, and schema**.
- Confirm the manifest/expected keys source, watermark, and handling for `expected=0` batches.
- Publish rule/reference versions and effective schedules.
- Generate `batch_id`, `source_snapshot_id`, `evaluation_id`, and idempotency scope.
- Configure owners, hard gates, warning thresholds, consumer policies, and provisional expiry.
- Ensure raw quarantine/audit storage, proper grain keys, and non-overwriting history.

### 20.2. When Running and Finalizing Each Checkpoint

1. **CP1**: verify manifest, ingestion completeness, duplicate delivery attempts vs payload conflicts, freeze unique raw snapshot.
2. **CP2**: run validation/reference checks per event, store accepted/quarantine with reasons; reconcile raw keys and uniqueness.
3. **CP3**: build output candidate, compare keys/values/currency, verify deadline/permissions, versioned commit, post-verify publication.
4. **Readiness**: combine evidence/hard gates and consumer limits; never use a single total score as release authorization.
5. **Audit**: store input hashes, rule/policy versions, checkpoint statuses, owners, and reason codes.

### 20.3. When a Checkpoint Fails

- **CP1 missing**: inspect source manifest, connector, partitions, watermark, late events, retries; never fabricate expected=observed.
- **CP1 conflict**: block arbitrary dedup, investigate same event ID with different payloads and version ordering.
- **CP2 invalid/quarantine**: verify root cause, fix rules/references **with approval**, replay affected keys, and keep attempt history.
- **CP2 missing decision**: inspect parser/transaction errors, re-run idempotently, and reconcile event keys.
- **CP3 missing/extra fact**: inspect JOINs, upserts, CDC ordering, outbox/checkpoint; avoid releasing non-compliant data.
- **CP3 value mismatch**: inspect currency conversions, rounding, business keys, source-of-truth; do not look only at SUM.
- **Consumer expired provisional**: remove or mark data unusable, perform restatement, and notify consumers.
- **Post-commit incident**: preserve prior publication, freeze evidence, release a versioned fix, and confirm consumer updates.

**Do not unconditionally re-run the entire batch.** Scope the impact, pin the source snapshot, dry-run when changing rules/references or outputs; replay idempotently, ensure rollback capability, monitor consumer impact, and re-verify affected checkpoints.

## 21. Key Takeaways

**Placing checkpoints at ingestion, staging, and data output** turns a pipeline into a chain of **evidence-backed boundaries**. CP1 measures **what the source expects vs. what actually arrived** and separates retries from conflicts; CP2 verifies **every raw event is classified into accepted/quarantine with reasons, proper keys, and rule/reference versions**; CP3 reconciles **accepted against published by key set, values, amounts, and deadlines**. Always preserve **manifest, source snapshot, as_of, checkpoint status, reason codes, evidence, policy version, and publication version** to distinguish missing-source issues, staging processing errors, and publication failures. A PASS at one checkpoint does not replace the end-to-end pipeline verdict; a high aggregate score does not compensate for lost transactions, wrong monetary values, or missing permissions. Data should be used only when **fit for purpose, backed by sufficient evidence, within approved risk limits, and auditable, replayable, and recoverable**.
