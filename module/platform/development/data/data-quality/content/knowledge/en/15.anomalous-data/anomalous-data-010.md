# Deciding Whether to Alert, Quarantine, or Keep Anomalous Data

> **Chapter:** Anomalous Data  
> **Module:** DATA_QUALITY  
> **Objective:** Distinguish *anomaly signals* from *evidence of defective data*, design policies choosing **KEEP**, **ALERT**, or **QUARANTINE** by context and impact, preserve raw data, track decisions in PostgreSQL SQL / Java 17, evaluate false alarms vs. misses, and govern replayable pipelines.

## 1. Should an Anomalous Record Be Blocked?

At 10:00, a sales system receives six orders:

| Order | Amount | Detector Signal | Other Evidence | Situation |
| --- | ---: | --- | --- | --- |
| `O101` | 800,000 VND | Normal | Mandatory rules pass. | Ordinary transaction. |
| `O102` | 480,000,000 VND | Very anomalous | Verified corporate customer placed a bulk order. | Huge value yet likely valid. |
| `O103` | -50,000 VND | Detector did not alert | Mandatory `amount >= 0` rule breached for this order type. | Clear contract error, even though missed by detector. |
| `O104` | 72,000,000 VND | Above peer norm | No reconciliation docs yet; ops report unfinalized. | Needs extra check; not proven wrong. |
| `O105` | 18,000,000 VND | Very anomalous | In a sensitive commission stream; source unverified. | May need temporary quarantine to prevent wrong payouts. |
| `O106` | 1,100,000 VND | Unscored | Source baseline table is partially loaded. | Insufficient evidence, not automatic `PASS`. |

**If the policy is "drop every high score", `O102` is lost despite being completely accurate. If the policy is "only block high scores", contract-violating `O103` slips through.** The challenge is not finding one magic score threshold, but designing a policy combining **business rules, source evidence, risk, and pipeline readiness**.

The three actions have distinct meanings:

- **KEEP:** allow downstream flow per policy; monitoring signals may still be stored without raising operational alerts.
- **ALERT:** allow flow **with tags/warnings**, monitor/investigate without blocking publishing under policy. Does not mean data is proven accurate.
- **QUARANTINE:** hold data in a controlled zone, **blocking publishing to restricted targets**, investigate and re-verify before release. This is neither deleting data nor assuming the record is wrong by default.

**Principle:** the handling action is a **risk-governance decision**, whereas the quality label is an **evidenced evaluation result**. Both must be stored separately.

## 2. Anomalies, Data Defects, and Legitimate Business Exceptions

### 2.1. An Anomaly Is a Signal

An *anomaly* may be a single point far from contextual peers, a sudden shift in an event sequence, a rare pattern, or an unusual combination of fields. It can arise from:

1. **Rare real events:** large corporate orders, peak sales campaigns, promotional traffic spikes.
2. **Legitimate business changes:** updated price lists, new branches, new products, changed batch schedules.
3. **Technical bugs:** `G` mis-multiplied to `KG`, wrong timezone, repeated replays, dropped records, schema changes.
4. **Factual inaccuracies:** transaction amount disagrees with documents, wrong customer/order recorded, quantity disagrees with authoritative source.
5. **Missing contextual data:** baseline trained solely on retail customers yet applied to corporate customers.

A detector **has no authority to infer "wrong" from "rare"**. Even high-precision detectors emit false positives and miss defects.

### 2.2. Independent Checks

| Check | Question | Conclusion Not to Infer |
| --- | --- | --- |
| **Validity** | Does the value fall inside permitted domain/format/range? | Domain-valid does not guarantee factually right. |
| **Completeness** | Are expected fields, records/partitions present? | Complete fields on received rows do not prove no batch was lost. |
| **Accuracy** | Does it match reality / verified reference sources? | Statistical signals never replace ground truth. |
| **Consistency** | Do representations/systems contradict each other? | Discrepancies may stem from snapshots, timezones, or differing semantics. |
| **Uniqueness** | Are there duplicates per allowed key/grain? | Multiple deliveries of one event are not multiple real transactions. |
| **Timeliness** | Did data arrive and publish within deadlines? | Recent `MAX(ingested_at)` does not guarantee every group arrived. |
| **Anomaly detection** | How does a row/group deviate from baseline? | Not final proof of a defect. |

A row can `PASS` validity yet be `SUSPECT` under an anomaly detector; a row can `FAIL` validity despite a low anomaly score. Record **distinct rule IDs**, rather than collapsing into a generic "bad data" tag that erases root causes.

### 2.3. Legitimate Business Exceptions

A 480M VND order can be rare yet completely compliant with B2B policy. Once verified against contracts/documents, record `VERIFIED_LEGITIMATE_OUTLIER`. Action can be **KEEP**, while retaining the signal for detector monitoring and updating baselines **after owner approval**.

Never auto-raise thresholds upon seeing one outlier: doing so masks real future errors.

## 3. Identifying Target Scope and Decision Timing

**Whom does a decision apply to?**

- **Record/event:** one order, one sensor reading, one transaction.
- **Business group:** payment source, enterprise customer, tenant, device type.
- **Batch/partition:** an entire finalized day, hour, or dataset slice.
- **Table/snapshot:** a data release awaiting publication.

Never let one anomalous row automatically quarantine an entire table; likewise, never pass an entire batch just because most rows look normal.

### 3.1. Timestamps to Retain

| Field | Meaning |
|---|---|
| `event_at` | When the business event actually occurred. |
| `ingested_at` | When the pipeline received the record. |
| `scored_at` | When the detector scored it, and against which baseline. |
| `evaluated_at` | Fixed DQ evaluation timestamp of the run. |
| `reference_watermark` | How far reference/reconciliation tables cover. |
| `decision_at` | When policy decided KEEP/ALERT/QUARANTINE. |
| `review_due_at` | Deadline for operators/sources to resolve pending cases. |
| `released_at` | When a quarantined record was released, and under which decision. |

A score computed on last week's baseline may no longer fit when a source shifts sales models. Reconciliation at 09:00 might miss documents arriving at 09:05. On re-evaluation, keep **the old verdict**, recording new versions and evidence instead of erasing history.

### 3.2. Deciding Before or After Publish?

- **Pre-ingest/staging:** withhold from curated layers on hard-rule breaches or unacceptable risk.
- **Pre-publish:** preserve raw, score, and gate each group/partition per policy.
- **Post-publish:** anomaly detected after consumers read the data; alert, assess impact, and fix/restate outputs.
- **Online low-latency:** tight latency budgets cannot wait indefinitely for human review. Define fallbacks when models/references are missing.

Actions depend on **execution timing**. "QUARANTINE" pre-publish differs from **recalling/restating** already-published data.

## 4. Designing Three Actions With Clear Consequences

| Action | Raw Data | Curated/Consumer Layer | Investigation and Audit Trail |
| --- | --- | --- | --- |
| **KEEP** | Preserve raw and lineage. | Forwarded per contract; no mandatory block reason. | Store detector/model/policy version, evidence, and keep-reason if an outlier. |
| **ALERT** | Preserve raw. | May proceed, yet must **attach status/warnings** or caveats if unverified. | Create signal/ticket with threshold, owner, deadline; may trigger post-publish remediation. |
| **QUARANTINE** | Preserve raw; never delete payload. | Excluded from **policy-blocked targets**; other consumers must see status. | Store cause, snapshot, versions, review/appeal, TTL, rechecks, and release/reject decision. |

**ALERT does not mean "every consumer uses it blindly".** Dashboards displaying alerted data must distinguish `PROVISIONAL`, `VERIFIED`, or data tiers. For financial reporting, provisional consumption requires explicit owner approval; never apply a sandbox stream's laxity to sensitive streams.

### 4.1. KEEP Does Not Mean "Unchecked"

KEEP fits when:

- The record is verified accurate, even with a high anomaly score.
- Signal is weak, hard rules pass, sources/scores are sufficient, and risk is policy-accepted.
- No significant anomaly appears, required evidence is present, and no other rule blocks.
- An anomaly rule is explicitly exempted for that group; all other quality rules still run.

A `KEEP` record still retains `anomaly_score` for FP tracking and distribution monitoring.

### 4.2. ALERT Is a Conditional Path

ALERT fits when:

- Anomaly score crosses the alert threshold yet **lacks error proof** and impact allows post-handling.
- Distribution drifted; rule/baseline investigation is needed instead of blocking all rows.
- Evidence is insufficient to finalize a rule, yet policy permits **labeled** provisional publishing and follow-up.
- A group logs multiple anomaly signals below the threshold for blocking the entire batch.

ALERT should produce **actionable alerts**: dataset, group, rule/model version, score, timestamps, owner, severity, sample/evidence ref, and deadline. Avoid firing separate alerts per delivery retry for the same incident.

### 4.3. QUARANTINE Is a Controlled Zone, Not a Trash Can

QUARANTINE fits when:

- A **verified hard-rule FAIL** occurs and output must exclude violating data.
- Independent reconciliation proves factual or linkage inaccuracies.
- A strong anomaly signal on a high-risk stream triggers an **approved temporary-hold policy**.
- Required data/evidence is unavailable prior to publish on a mandatory fail-closed stream.

Quarantine must have **deadlines, owners, and recovery paths**. Never leave records quarantined forever, nor auto-release on timeout unless release conditions are satisfied.

### 4.4. Decisions Also Have an **Action Scope**

If `O105` is quarantined because it feeds commission calculations, policy may block **`commission_mart`** while keeping the record in raw for investigation. Never interpret `QUARANTINE` as deleting from **every** data layer. Record explicitly:

```text
action = QUARANTINE
blocked_destinations = ["commission_mart", "finance_close"]
allowed_destinations = ["raw_audit", "dq_investigation"]
```

These destinations are examples only. Real systems require owner approval and access controls for these lists.

## 5. Separating Quality Conclusions From Operational Actions

### 5.1. Three Independent Axes

**Per-rule quality axis:**

- `PASS`: rule ran with sufficient preconditions and passed.
- `FAIL`: evidenced rule breach.
- `INSUFFICIENT_DATA`: missing inputs, reference, or context to conclude.
- `NOT_APPLICABLE`: rule exempted under proven applicability conditions.

**Detector signal axis:**

- `FLAGGED`: anomaly detection score/condition triggered.
- `NOT_FLAGGED`: scored within thresholds.
- `NOT_SCORED`: no usable result; distinguish technical failures from missing data.

**Action axis:**

- `KEEP`, `ALERT`, `QUARANTINE`.

For example, `FLAGGED` + accuracy `PASS` (verified true) can yield `KEEP`. Conversely, `NOT_FLAGGED` + mandatory validity `FAIL` can yield `QUARANTINE`. `INSUFFICIENT_DATA` requires risk-based policy rather than turning into `PASS`.

### 5.2. Illustrative Decision Matrix

| Hard Rules | Accuracy Evidence | Detector | Risk/Policy | Suggested Action |
| --- | --- | --- | --- | --- |
| `PASS` | Verified correct | High score | Any, no other blocking rule | **KEEP**, tag `VERIFIED_LEGITIMATE_OUTLIER`. |
| Mandatory `FAIL` | Any | Low/high score | Target forbids errors | **QUARANTINE**. |
| `PASS` | Verified incorrect | Any | Evidenced accuracy error | **QUARANTINE**. |
| `PASS` | Unverified | Moderate/high score | Stream allows provisional publish | **ALERT** with caveat. |
| `PASS` | Unverified | Very high score | Finance stream with approved hold policy, reference/score ready | **Temporary QUARANTINE**, *do not mark accuracy FAIL*. |
| `INSUFFICIENT_DATA` | Unclear | Any or unscored | High risk, fail-closed | **QUARANTINE** pending evidence. |
| `INSUFFICIENT_DATA` | Unclear | Unscored | Low-risk stream with provisional label | **ALERT** and recheck. |
| `PASS` | Not verified wrong | Not flagged | Sufficient evidence/policy, acceptable risk | **KEEP**. |

This matrix is an **illustrative policy**, not a mandatory standard across industries. Set thresholds and responsibilities via risk assessment, FP/FN costs, and consumer contracts. Some systems add `MANUAL_HOLD` as a workflow state; this lesson models it via `QUARANTINE` + `review_status`.

### 5.3. When Is Evidence Insufficient?

- Baseline lacks data or uses the wrong group; score validity unknown.
- Reference/manifest data unfinalized; cannot confirm transaction authenticity.
- Monetary amount may have wrong unit conversion; unclear if `VND` or `USD`.
- Missing event time or timezone; comparison window indeterminable.
- Detector failed due to technical error; record **`execution status`** separately.
- Reviewer has not verified supporting documents despite high model score.

In these cases, a **provisional action** may still be required by SLA, while **quality outcome** remains strictly `INSUFFICIENT_DATA`. Never label data wrong just because the system could not inspect it.

## 6. Mandatory Step: Context-Accurate Profiling and Baselines

### 6.1. Comparing Within Appropriate Groups

B2B order values naturally exceed retail ones. A table-wide threshold floods false positives on B2B while missing strange orders in smaller segments.

Baseline specifications should capture:

| Component | Example |
| --- | --- |
| **Grain** | One confirmed order, not every delivery retry. |
| **Grouping dimensions** | `source_system, customer_segment, currency_code, region`. |
| **Timeframe** | 28 same-weekday days or approved window. |
| **Metric** | `amount_minor` standardized in currency, consistent tax/discount semantics. |
| **Sample set** | Events verified / sufficient quality to enter baseline. |
| **Minimum thresholds** | Sample count, spread, coverage, unevaluated record rate. |
| **Versions** | `baseline_version`, `model_version`, `policy_version`. |
| **Expiration** | `baseline_valid_until`, drift/retraining policy. |

**Never use data from the exact batch under suspicion to adjust the baseline and then claim the batch has no anomalies.** Online systems require training windows and model cutoffs separate from evaluation sets.

### 6.2. IQR Example for Signal Generation

For a group with verified historical values, compute:

```text
IQR = Q3 - Q1
lower_fence = Q1 - 1.5 * IQR
upper_fence = Q3 + 1.5 * IQR

If value > upper_fence: FLAGGED_HIGH
If value < lower_fence: FLAGGED_LOW
```

This is a **statistical candidate-generation rule**, not "out-of-bounds means wrong". When `IQR=0`, sample counts are low, values tie heavily, or distributions are multi-modal, fences destabilize. Emit `NOT_SCORED` when preconditions fail rather than inventing noisy fences.

### 6.3. Other Anomaly Patterns

- **Point anomaly:** unusual monetary/volume value on one record.
- **Contextual anomaly:** same value unusual by hour, segment, or device type.
- **Collective anomaly:** individually normal signals whose aggregate is unusual (hundreds of small transactions in one minute).
- **Change point/drift:** distribution shifts after a release or config change.
- **Missingness anomaly:** group/partition disappears; invisible to row-level scorers alone.

Row-level scores alone can never detect **entire missing tables**, **missing partitions**, or **pipeline delays**. Require manifests/expected groups, watermarks, and dedicated timeliness checks.

## 7. Assessing Consequences to Set Action Thresholds

Decisions must never rely solely on `score >= 0.90`. Analyze:

1. **Likelihood the anomaly is a real defect:** backed by verified truth labels or only a heuristic?
2. **Cost of letting an error pass (*miss cost*):** corrupted financial reports, wrong commission payouts, operational harm.
3. **Cost of blocking valid data (*false quarantine cost*):** lost sales, delayed settlements, service disruption.
4. **Recoverability:** can we fix and replay safely, or did it cause irreversible external side effects?
5. **Business deadlines:** is there time left to wait for documents/sources?
6. **Detector reliability:** is the model approved, group-matched, and free of staleness/drift?
7. **Blast radius:** one record, a revenue group, one tenant, or the entire batch?
8. **Quarantine/review budget:** are volume and triage throughput feasible?

### 7.1. Expected Cost of Alerting vs. Quarantining

For an unverified case, suppose:

- `p_error`: **calibrated** probability that data is wrong (not an arbitrary similarity score).
- `C_allow_error`: cost of letting a defect pass.
- `C_block_correct`: cost of blocking valid data.

A simple model:

```text
expected_loss_allow = p_error * C_allow_error
expected_loss_block = (1 - p_error) * C_block_correct
                      + C_review_and_delay
```

Quarantine may be warranted if blocking loss is lower than allowing loss, **while** still obeying hard safety constraints, authority limits, and fairness/operational requirements. **If a detector is uncalibrated, `anomaly_score=0.95` cannot be plugged directly in as `p_error=0.95`.**

### 7.2. Testing Three Thresholds Without "Equating Probabilities"

A hypothetical policy might define:

```text
alert_threshold      = 0.70
quarantine_threshold = 0.95
high_risk            = finance_close / commission
normal_risk          = operational_dashboard
```

- Score 0.80 in normal risk → **ALERT**, do not block.
- Score 0.97 in high risk, model/baseline approved → temporary **QUARANTINE**.
- Score 0.97 yet verified accurate with docs → **KEEP**, mark legitimate outlier.
- Score 0.10 yet hard rule clearly fails → **QUARANTINE**.
- Unscored detector in high risk requiring scores → **QUARANTINE** pending recheck; in low risk → **ALERT**.

Thresholds 0.70/0.95 are **pedagogical examples only**. Pick thresholds using labeled data, costs, and segmented impact testing. Never port thresholds across models with different scales/semantics.

### 7.3. Risk Tiers Must Be Pre-Approved

Never let a worker self-downgrade `risk_tier=LOW` to cut quarantine counts. Risk tiers and publish rights must come from approved versioned policies with owners. If policy is unavailable, critical streams may **fail-closed** with monitoring to prevent indefinite stalls; other streams may alert under approved fallbacks.

## 8. Priority-Ordered Decision Flow

```mermaid
flowchart TD
    A["Raw record + source policy + evidence"] --> B{"Policy/scope/mandatory inputs valid?"}
    B -->|No| C["HOLD per fallback: high risk quarantine, else alert"]
    B -->|Yes| D{"Hard rule FAIL or verified incorrect?"}
    D -->|Yes| E["QUARANTINE: confirmed rule breach"]
    D -->|No| F{"Hard rule inconclusive?"}
    F -->|Yes| C
    F -->|No| G{"Verified correct with evidence?"}
    G -->|Yes| H["KEEP + monitor legitimate outlier"]
    G -->|No| I{"Model/baseline/score ready & right version?"}
    I -->|No| C
    I -->|Yes| J{"Score >= quarantine threshold, high risk?"}
    J -->|Yes| K["Temporary QUARANTINE, pending review"]
    J -->|No| L{"Score >= alert threshold?"}
    L -->|Yes| M["ALERT + provisional label"]
    L -->|No| N["KEEP"]
    E --> O["Decision ledger + outbox + review"]
    K --> O
    C --> O
    M --> O
    H --> O
    N --> O
```

**Ordering matters critically:** a hard rule `FAIL` must never be bypassed because an anomaly score is low; an evidenced accurate outlier must not be blocked solely for a high score, unless another independent **mandatory rule** applies.

### 8.1. What Is a Hard Rule?

Example: for normal `SALE`, amount must be non-negative, currency within the allowed set, and order key required. For `REFUND`, negative amounts may be valid; rules need **applicability predicates** rather than banning negatives across every row.

Separate:

- `hard_rule_outcome = FAIL`: proven violation under active policy.
- `hard_rule_outcome = INSUFFICIENT_DATA`: missing currency, order type, or catalog to check.
- `hard_rule_outcome = NOT_APPLICABLE`: row evidenced outside rule scope.

Never turn `INSUFFICIENT_DATA` into `FAIL` just to trigger quarantine; the action may quarantine **via fail-closed policy** while quality evidence remains insufficient.

### 8.2. When Is Score-Driven Quarantine Temporary?

When score is extreme yet ground truth is absent, record:

```text
action           = QUARANTINE
action_reason    = HIGH_RISK_ANOMALY_PENDING_VERIFICATION
accuracy_outcome = INSUFFICIENT_DATA
anomaly_state    = FLAGGED
review_status    = PENDING
```

Never set `accuracy_outcome=FAIL` merely because of quarantine. Once documents arrive, outcome can transition to accuracy `PASS` and release, while preserving quarantine history to measure false positives.

### 8.3. Batch-Level Decisions: Don't Just Count Rows

If a 10,000-row batch has 100 high-score rows, those 100 can be quarantined and 9,900 published when the contract permits **partial publish**. Yet if those 100 rows belong to a snapshot aggregate requiring full completeness, publishing the rest yields wrong totals. In that case:

- Gate the **entire partition** or tag `PARTIAL/PROVISIONAL`.
- Record `expected_records`, `released_records`, `quarantined_records`, `unresolved_records`.
- Never report numbers as 100% complete.
- Define how aggregates recompute once records are released.

Actions require **grain and destination scope**, not just a row flag.

## 9. PostgreSQL: Profiling Anomaly Signals by Group

Suppose the illustrative pipeline has:

```text
raw_order_events(
    run_id text,
    raw_row_id text,
    tenant_id text,
    source_system text,
    customer_segment text,
    order_id text,
    event_at timestamptz,
    ingested_at timestamptz,
    amount_minor bigint,
    currency_code text,
    event_type text
)
```

**One row** represents one received input event. If the same `order_id` arrives multiple times, an `event_id` or idempotency key is needed to distinguish retries from distinct events. Never use `COUNT(*)` to count **real orders** before locking grain and uniqueness.

### 9.1. Basic Profiling Before Scoring

```sql
SELECT
    source_system,
    customer_segment,
    currency_code,
    event_type,
    COUNT(*) AS delivery_rows,
    COUNT(*) FILTER (
        WHERE amount_minor IS NULL
    ) AS missing_amount_rows,
    COUNT(*) FILTER (
        WHERE amount_minor < 0
    ) AS negative_amount_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NULL
    ) AS missing_event_time_rows,
    MIN(amount_minor) AS min_known_amount_minor,
    MAX(amount_minor) AS max_known_amount_minor,
    AVG(amount_minor::numeric) AS mean_known_amount_minor
FROM raw_order_events
WHERE run_id = :run_id
GROUP BY source_system, customer_segment, currency_code, event_type
ORDER BY source_system, customer_segment, currency_code, event_type;
```

Grouped `AVG` makes sense only when rows share currency units/transaction types without duplicate retries; never average `VND` with `USD`. `MIN/MAX/AVG` skip `NULL`, so count missing separately. Negative values may be valid refunds; `negative_amount_rows` is profiling only, **not an error count yet**.

### 9.2. IQR on a Locked Baseline

Suppose `dq_baseline_orders` holds quality-verified events with `baseline_version`, `source_system`, `customer_segment`, `currency_code`, `amount_minor`. Below is **statistical calculation**, not quarantine policy:

```sql
WITH baseline_stats AS (
    SELECT
        source_system,
        customer_segment,
        currency_code,
        COUNT(*) AS sample_count,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount_minor
        ) AS q1,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount_minor
        ) AS q3
    FROM dq_baseline_orders
    WHERE baseline_version = :baseline_version
      AND amount_minor IS NOT NULL
    GROUP BY source_system, customer_segment, currency_code
),
scored_candidates AS (
    SELECT
        r.run_id,
        r.raw_row_id,
        r.source_system,
        r.customer_segment,
        r.currency_code,
        r.amount_minor,
        b.sample_count,
        b.q1,
        b.q3,
        CASE
            WHEN b.sample_count < 30
              OR b.sample_count IS NULL
              OR b.q1 IS NULL
              OR b.q3 IS NULL
              OR b.q3 <= b.q1
              OR r.amount_minor IS NULL
                THEN 'NOT_SCORED'
            WHEN r.amount_minor < b.q1 - 1.5 * (b.q3 - b.q1)
              OR r.amount_minor > b.q3 + 1.5 * (b.q3 - b.q1)
                THEN 'FLAGGED'
            ELSE 'NOT_FLAGGED'
        END AS anomaly_state
    FROM raw_order_events AS r
    LEFT JOIN baseline_stats AS b
      ON b.source_system = r.source_system
     AND b.customer_segment = r.customer_segment
     AND b.currency_code = r.currency_code
    WHERE r.run_id = :run_id
)
SELECT *
FROM scored_candidates
ORDER BY source_system, customer_segment, raw_row_id;
```

**`sample_count >= 30` is only an illustrative threshold**, not a guarantee of statistical reliability. Check seasonality, drift, source readiness, baseline representativeness, and distribution-appropriate metrics. `NOT_SCORED` is not `NOT_FLAGGED`; measure unscorable share separately.

### 9.3. Why IQR Baselines Alone Cannot Authorize Blocking

IQR may catch genuine B2B orders, miss subtle wrong orders sitting in the normal range, and knows nothing of document validity. Scores or `FLAGGED` from Section 9.2 are strictly **one input** to the decision engine. Policy-based quarantine further requires risk tiers, mandatory-rule states, and evidence.

## 10. PostgreSQL: Deciding KEEP / ALERT / QUARANTINE

Assume system-controlled metadata tables with **unique constraints**:

```text
dq_run_context(
    run_id text PRIMARY KEY,
    evaluated_at timestamptz NOT NULL
)

dq_order_signals(
    run_id text,
    raw_row_id text,
    anomaly_score numeric,
    scored_at timestamptz,
    model_version text,
    score_status text
)

dq_order_evidence(
    run_id text,
    raw_row_id text,
    hard_rule_outcome text,
    accuracy_evidence text,
    evidence_ref text,
    evidence_verified boolean
)

dq_action_policy(
    policy_version text,
    source_system text,
    customer_segment text,
    risk_tier text,
    alert_threshold numeric,
    quarantine_threshold numeric,
    max_score_age_seconds integer,
    model_version text,
    approved boolean
)
```

**Pre-execution contract:**

1. `raw_order_events` has one row per `(run_id,raw_row_id)`; `dq_order_signals` and `dq_order_evidence` have at most one row per key; `dq_action_policy` has **exactly one row** per `policy_version + source_system + customer_segment`.
2. `risk_tier` is strictly `HIGH` or `STANDARD` in the example; `STANDARD` allows provisional flow when unscored, whereas `HIGH` requires checking before publish.
3. `hard_rule_outcome` is `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`, produced by rules scoped to **exact `event_type`/currency**—never set by the detector itself.
4. `accuracy_evidence` is `VERIFIED_CORRECT`, `VERIFIED_INCORRECT`, or `UNRESOLVED`, marked verified only with independent evidence for the **exact row/version**.
5. `score_status = 'SCORED'`, `model_version` matches policy, `scored_at` is valid, and score lies in `[0,1]`; models using other scales **require redesign** rather than applying these thresholds directly.
6. `evaluated_at` is fixed across the run. `max_score_age_seconds` comes from policy, never calling `NOW()` per row.
7. Missing/invalid policy triggers **temporary QUARANTINE under the example's conservative fallback**, alerting owners. Production policies may use different pre-approved fallbacks.

### 10.1. Evidence-Prioritized Decision Query

```sql
WITH inputs AS (
    SELECT
        r.run_id,
        r.raw_row_id,
        r.tenant_id,
        r.source_system,
        r.customer_segment,
        c.evaluated_at,
        p.policy_version,
        p.risk_tier,
        p.alert_threshold,
        p.quarantine_threshold,
        p.max_score_age_seconds,
        p.model_version AS approved_model_version,
        p.approved AS policy_approved,
        s.score_status,
        s.anomaly_score,
        s.scored_at,
        s.model_version AS scored_model_version,
        COALESCE(e.hard_rule_outcome, 'INSUFFICIENT_DATA')
            AS hard_rule_outcome,
        COALESCE(e.accuracy_evidence, 'UNRESOLVED')
            AS accuracy_evidence,
        e.evidence_verified
    FROM raw_order_events AS r
    JOIN dq_run_context AS c ON c.run_id = r.run_id
    LEFT JOIN dq_order_signals AS s
      ON s.run_id = r.run_id
     AND s.raw_row_id = r.raw_row_id
    LEFT JOIN dq_order_evidence AS e
      ON e.run_id = r.run_id
     AND e.raw_row_id = r.raw_row_id
    LEFT JOIN dq_action_policy AS p
      ON p.policy_version = :policy_version
     AND p.source_system = r.source_system
     AND p.customer_segment = r.customer_segment
    WHERE r.run_id = :run_id
),
validated AS (
    SELECT
        i.*,
        (
            i.policy_version IS NOT NULL
            AND i.policy_approved IS TRUE
            AND i.risk_tier IN ('HIGH','STANDARD')
            AND i.alert_threshold BETWEEN 0 AND 1
            AND i.quarantine_threshold BETWEEN 0 AND 1
            AND i.quarantine_threshold >= i.alert_threshold
            AND i.max_score_age_seconds >= 0
            AND i.approved_model_version IS NOT NULL
        ) AS policy_ready,
        (
            i.score_status = 'SCORED'
            AND i.anomaly_score BETWEEN 0 AND 1
            AND i.scored_at IS NOT NULL
            AND i.scored_at <= i.evaluated_at
            AND EXTRACT(EPOCH FROM (
                i.evaluated_at - i.scored_at
            )) <= i.max_score_age_seconds
            AND i.scored_model_version = i.approved_model_version
        ) AS score_usable
    FROM inputs AS i
),
decisions AS (
    SELECT
        v.*,
        CASE
            WHEN v.policy_ready IS DISTINCT FROM TRUE
                THEN 'QUARANTINE'
            WHEN v.hard_rule_outcome = 'FAIL'
                THEN 'QUARANTINE'
            WHEN v.accuracy_evidence = 'VERIFIED_INCORRECT'
             AND v.evidence_verified IS TRUE
                THEN 'QUARANTINE'
            WHEN v.hard_rule_outcome NOT IN ('PASS','NOT_APPLICABLE')
                THEN CASE
                    WHEN v.risk_tier = 'HIGH'
                        THEN 'QUARANTINE'
                    ELSE 'ALERT'
                END
            WHEN v.accuracy_evidence = 'VERIFIED_CORRECT'
             AND v.evidence_verified IS TRUE
                THEN 'KEEP'
            WHEN v.score_usable IS DISTINCT FROM TRUE
                THEN CASE
                    WHEN v.risk_tier = 'HIGH'
                        THEN 'QUARANTINE'
                    ELSE 'ALERT'
                END
            WHEN v.risk_tier = 'HIGH'
             AND v.anomaly_score >= v.quarantine_threshold
                THEN 'QUARANTINE'
            WHEN v.anomaly_score >= v.alert_threshold
                THEN 'ALERT'
            ELSE 'KEEP'
        END AS action,
        CASE
            WHEN v.policy_ready IS DISTINCT FROM TRUE
                THEN 'POLICY_UNAVAILABLE'
            WHEN v.hard_rule_outcome = 'FAIL'
                THEN 'MANDATORY_RULE_FAILED'
            WHEN v.accuracy_evidence = 'VERIFIED_INCORRECT'
             AND v.evidence_verified IS TRUE
                THEN 'VERIFIED_INACCURATE'
            WHEN v.hard_rule_outcome NOT IN ('PASS','NOT_APPLICABLE')
                THEN 'MANDATORY_RULE_UNRESOLVED'
            WHEN v.accuracy_evidence = 'VERIFIED_CORRECT'
             AND v.evidence_verified IS TRUE
                THEN 'VERIFIED_LEGITIMATE_EVENT'
            WHEN v.score_usable IS DISTINCT FROM TRUE
                THEN 'SCORE_NOT_TRUSTWORTHY'
            WHEN v.risk_tier = 'HIGH'
             AND v.anomaly_score >= v.quarantine_threshold
                THEN 'HIGH_RISK_ANOMALY_PENDING_VERIFICATION'
            WHEN v.anomaly_score >= v.alert_threshold
                THEN 'ANOMALY_ALERT_THRESHOLD'
            ELSE 'NO_BLOCKING_SIGNAL'
        END AS action_reason
    FROM validated AS v
)
SELECT
    run_id, raw_row_id, tenant_id,
    source_system, customer_segment, evaluated_at,
    hard_rule_outcome, accuracy_evidence,
    anomaly_score, score_usable,
    action, action_reason,
    policy_version, approved_model_version
FROM decisions
ORDER BY source_system, customer_segment, raw_row_id;
```

### 10.2. Key Takeaways From the Query

- **Hard rule FAIL takes priority:** a low anomaly score never turns a confirmed breach into `KEEP`.
- **Verified incorrect requires `evidence_verified=true`:** unverified claims are not ground truth.
- **Verified correct allows `KEEP` only after hard rules concluded:** documents confirming *amount* must not skip an unevaluated hard rule.
- **Model/version/time must match:** missing models, out-of-scale scores, future timestamps, or stale scores must not authorize keeping data.
- **Missing policy → conservative QUARANTINE fallback:** requires production approval since it can trigger mass holds.
- **Standard risk, high score only emits `ALERT`** in the example policy; score alone cannot block.
- **High risk, score ≥ quarantine threshold** → *temporary* `QUARANTINE`; **never turns accuracy outcome into FAIL**.
- **Reference/evidence readiness** must be verified by the source system. The query checks `evidence_verified` for accuracy labels without validating every attribute of reference snapshots; production needs `evidence_scope, reference_version, readiness, event_time`, and full uniqueness constraints.
- If a hard rule holds an unexpected value outside `P/F/U/N/A`, the query falls into the unresolved branch rather than `KEEP`. Production should **reject schema-invalid metadata** and log a policy incident.
- `score_usable` checks technical semantics; an **uncalibrated model** can emit technically valid scores poorly aligned with thresholds. Validate calibration and group coverage prior to policy approval.

### 10.3. Never Derive DQ Status From Action

**Wrong:**

```sql
-- DO NOT apply:
-- CASE WHEN action = 'QUARANTINE' THEN 'FAIL' ELSE 'PASS' END
```

**Right conceptually:** persist `hard_rule_outcome`, `accuracy_outcome`, and `anomaly_state` independently; `action` and `action_reason` are operational policy decisions. `QUARANTINE` can stem from `INSUFFICIENT_DATA` + high risk; `ALERT` can also stem from uninspected data.

## 11. PostgreSQL: Persisting Replayable Decisions and Quarantines

### 11.1. Decision Ledger and Quarantine Cases

A simplified schema:

```sql
CREATE SCHEMA IF NOT EXISTS dq_ops;

CREATE TABLE dq_ops.decision_ledger (
    decision_id uuid PRIMARY KEY,
    run_id text NOT NULL,
    raw_row_id text NOT NULL,
    decision_version integer NOT NULL CHECK (decision_version > 0),
    policy_version text NOT NULL,
    action text NOT NULL CHECK (
        action IN ('KEEP','ALERT','QUARANTINE')
    ),
    action_reason text NOT NULL,
    hard_rule_outcome text,
    accuracy_outcome text,
    anomaly_score numeric,
    model_version text,
    evidence_ref text,
    evaluated_at timestamptz NOT NULL,
    decided_at timestamptz NOT NULL,
    actor_ref text NOT NULL,
    supersedes_decision_id uuid NULL,
    decision_payload jsonb NOT NULL,
    UNIQUE (run_id, raw_row_id, decision_version)
);

CREATE TABLE dq_ops.quarantine_cases (
    case_id uuid PRIMARY KEY,
    decision_id uuid NOT NULL UNIQUE
        REFERENCES dq_ops.decision_ledger(decision_id),
    run_id text NOT NULL,
    raw_row_id text NOT NULL,
    status text NOT NULL CHECK (
        status IN ('OPEN','UNDER_REVIEW','RELEASED',
                   'REJECTED','REMEDIATION_REQUIRED')
    ),
    owner text NOT NULL,
    review_due_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL,
    resolved_at timestamptz,
    resolution_decision_id uuid
);

CREATE TABLE dq_ops.outbox (
    event_id uuid PRIMARY KEY,
    decision_id uuid NOT NULL
        REFERENCES dq_ops.decision_ledger(decision_id),
    destination text NOT NULL,
    event_type text NOT NULL,
    event_payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    delivered_at timestamptz,
    UNIQUE (decision_id, destination, event_type)
);
```

**Limitations:** `decision_ledger` must be protected by permissions/triggers or append-only mechanisms; the DDL alone does not block `UPDATE/DELETE`. `raw_order_events` must reside in safe raw storage with access control, encryption, and retention policies. Never abuse `decision_payload` to copy personal data widely.

### 11.2. Transaction Rules

Inside a single PostgreSQL transaction:

1. Write the decision with `run_id,raw_row_id,decision_version` and policy/evidence snapshots.
2. If action is `QUARANTINE`, open a `quarantine_case` linked to the same `decision_id`, owner, and deadline.
3. Write **outbox** events for affected destinations.
4. Commit, then consumers read the outbox and apply idempotently.

**Operational skeleton** (IDs/versions validated and supplied by the application):

```sql
BEGIN;

INSERT INTO dq_ops.decision_ledger (
    decision_id, run_id, raw_row_id,
    decision_version, policy_version,
    action, action_reason, hard_rule_outcome,
    accuracy_outcome, anomaly_score, model_version,
    evidence_ref, evaluated_at, decided_at,
    actor_ref, supersedes_decision_id, decision_payload
) VALUES (
    :decision_id, :run_id, :raw_row_id,
    :decision_version, :policy_version,
    :action, :action_reason, :hard_rule_outcome,
    :accuracy_outcome, :anomaly_score, :model_version,
    :evidence_ref, :evaluated_at, :decided_at,
    :actor_ref, :supersedes_decision_id, :payload::jsonb
);

-- INSERT only when :action = 'QUARANTINE'.
-- Application/stored procedure must enforce this condition.
-- INSERT INTO dq_ops.quarantine_cases (...);

INSERT INTO dq_ops.outbox (
    event_id, decision_id, destination, event_type, event_payload
) VALUES (
    :event_id, :decision_id, :destination,
    :event_type, :event_payload::jsonb
);

COMMIT;
```

**Do not execute verbatim with undeclared placeholders**: those are driver/application bind parameters; this skeleton omits full duplicate/idempotency checks and conditional inserts. Production should use stored procedures or transaction coordinators checking every precondition, and **rollback** if mandatory case/quarantine/outbox inserts fail.

### 11.3. Releasing After Review Is a New Decision

Suppose `O105` was quarantined by score; later a reviewer verifies documents proving it valid:

```text
Decision v1:
  action = QUARANTINE
  reason = HIGH_RISK_ANOMALY_PENDING_VERIFICATION

Decision v2:
  action = KEEP
  reason = VERIFIED_LEGITIMATE_OUTLIER
  supersedes_decision_id = decision v1
  evidence_ref = approved-verification-...
```

Closing `quarantine_case` updates **operational state**; never delete decision v1. Consumers receive v2's release event via the outbox. On replay, use `decision_version` and idempotency keys to avoid double publishing. If documents prove a defect, status becomes `REMEDIATION_REQUIRED` or `REJECTED` per policy; **never delete raw** to cover up an incident.

### 11.4. Quarantine With TTL and Closure Conditions

Each case needs:

- `case_id`, source record key, object/partition, reason, severity.
- `first_seen_at`, `review_due_at`, owner, escalation.
- `model_version`, `policy_version`, `baseline_version`, reference snapshot.
- Current evidence, unchecked conditions, and how to supply them.
- Recheck count, `last_reviewed_at`, new decision.
- `blocked_destinations`, impact, and consumer state.

**TTL must never mean auto-releasing upon expiration.** Expiration must escalate or transition per policy. Conversely, data subject to privacy/retention mandates must be purged/archived on approved schedules rather than retained forever in the name of "investigation".

## 12. Java 17: Decision Engine Separating Signals and Actions

The code below illustrates the same **priority order** as Section 10's SQL for a single row. It neither calls the database nor publishes directly. `RuleOutcome` and `Truth` arrive from versioned checks, never invented by models.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class AnomalyDispositionDecider {
    public enum Action {
        KEEP, ALERT, QUARANTINE
    }

    public enum RuleOutcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public enum Truth {
        VERIFIED_CORRECT, VERIFIED_INCORRECT, UNRESOLVED
    }

    public enum RiskTier {
        HIGH, STANDARD
    }

    public record Policy(
        String policyVersion,
        String modelVersion,
        RiskTier riskTier,
        double alertThreshold,
        double quarantineThreshold,
        Duration maxScoreAge,
        boolean approved
    ) {}

    public record Evidence(
        RuleOutcome hardRule,
        Truth truth,
        boolean truthVerified,
        String evidenceRef
    ) {}

    public record Score(
        Double value,
        String modelVersion,
        Instant scoredAt,
        boolean scored
    ) {}

    public record Disposition(
        Action action,
        String reasonCode,
        RuleOutcome hardRule,
        Truth truth,
        boolean scoreUsable
    ) {}

    public static Disposition decide(
        Policy policy,
        Evidence evidence,
        Score score,
        Instant evaluatedAt
    ) {
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");

        RuleOutcome hard = evidence == null || evidence.hardRule() == null
            ? RuleOutcome.INSUFFICIENT_DATA : evidence.hardRule();
        Truth truth = evidence == null || evidence.truth() == null
            ? Truth.UNRESOLVED : evidence.truth();
        boolean truthVerified = evidence != null
            && evidence.truthVerified()
            && evidence.evidenceRef() != null
            && !evidence.evidenceRef().isBlank();

        if (!validPolicy(policy)) {
            return result(
                Action.QUARANTINE, "POLICY_UNAVAILABLE",
                hard, truth, false);
        }
        if (hard == RuleOutcome.FAIL) {
            return result(
                Action.QUARANTINE, "MANDATORY_RULE_FAILED",
                hard, truth, false);
        }
        if (truth == Truth.VERIFIED_INCORRECT && truthVerified) {
            return result(
                Action.QUARANTINE, "VERIFIED_INACCURATE",
                hard, truth, false);
        }
        if (hard != RuleOutcome.PASS
                && hard != RuleOutcome.NOT_APPLICABLE) {
            return fallback(
                policy.riskTier(), "MANDATORY_RULE_UNRESOLVED",
                hard, truth);
        }
        if (truth == Truth.VERIFIED_CORRECT && truthVerified) {
            return result(
                Action.KEEP, "VERIFIED_LEGITIMATE_EVENT",
                hard, truth, false);
        }

        boolean usable = validScore(score, policy, evaluatedAt);
        if (!usable) {
            return fallback(
                policy.riskTier(), "SCORE_NOT_TRUSTWORTHY",
                hard, truth);
        }
        if (policy.riskTier() == RiskTier.HIGH
                && score.value() >= policy.quarantineThreshold()) {
            return result(
                Action.QUARANTINE,
                "HIGH_RISK_ANOMALY_PENDING_VERIFICATION",
                hard, truth, true);
        }
        if (score.value() >= policy.alertThreshold()) {
            return result(
                Action.ALERT, "ANOMALY_ALERT_THRESHOLD",
                hard, truth, true);
        }
        return result(
            Action.KEEP, "NO_BLOCKING_SIGNAL",
            hard, truth, true);
    }

    private static boolean validPolicy(Policy p) {
        return p != null
            && p.approved()
            && p.policyVersion() != null
            && p.modelVersion() != null
            && p.riskTier() != null
            && Double.isFinite(p.alertThreshold())
            && Double.isFinite(p.quarantineThreshold())
            && p.alertThreshold() >= 0.0
            && p.quarantineThreshold() <= 1.0
            && p.quarantineThreshold() >= p.alertThreshold()
            && p.maxScoreAge() != null
            && !p.maxScoreAge().isNegative();
    }

    private static boolean validScore(
        Score s, Policy p, Instant now
    ) {
        return s != null
            && s.scored()
            && s.value() != null
            && Double.isFinite(s.value())
            && s.value() >= 0.0
            && s.value() <= 1.0
            && Objects.equals(
                s.modelVersion(), p.modelVersion()
            )
            && s.scoredAt() != null
            && !s.scoredAt().isAfter(now)
            && Duration.between(
                s.scoredAt(), now
            ).compareTo(p.maxScoreAge()) <= 0;
    }

    private static Disposition fallback(
        RiskTier risk, String reason,
        RuleOutcome hard, Truth truth
    ) {
        Action action = risk == RiskTier.HIGH
            ? Action.QUARANTINE : Action.ALERT;
        return result(action, reason, hard, truth, false);
    }

    private static Disposition result(
        Action action, String reason,
        RuleOutcome hard, Truth truth, boolean usable
    ) {
        return new Disposition(
            action, reason, hard, truth, usable
        );
    }
}
```

### 12.1. Java Premises

- `Policy` is already resolved by **source/group/event type** and version prior to calling `decide`. This code **does not check policy scope itself**.
- `Evidence` has `truthVerified=true` only when independent documents are approved for the exact record/period; a non-blank `evidenceRef` alone does not prove trustworthiness.
- `Score` uses scale `[0,1]` per defined policy; scores are not defect probabilities.
- `RuleOutcome.NOT_APPLICABLE` means **one specific hard rule does not apply**, never exempting other rules. Executors must aggregate across all mandatory rules rather than letting one N/A override a `FAIL`.
- `Action.QUARANTINE` does not automatically open cases or block consumers; transactions/outboxes/gates in the pipeline enforce that.
- Illustrative code validates score freshness, yet omits checking `baseline_version`, model calibration, or coverage. Production must check those before setting `scored=true`.
- `truthVerified` reflects factual accuracy only; if another hard rule remains unchecked, never auto-`KEEP`.

### 12.2. Decision Test Suite

| Input | Expected Result |
| --- | --- |
| Hard `FAIL`, score 0.02 | `QUARANTINE` – mandatory rule failed. |
| Hard `PASS`, truth `VERIFIED_INCORRECT` with evidence | `QUARANTINE` – verified inaccurate. |
| Hard `PASS`, truth `VERIFIED_CORRECT`, score 0.99 | `KEEP` – legitimate unusual event. |
| Hard `PASS`, HIGH risk, score 0.98, threshold 0.95 | Temporary `QUARANTINE`, accuracy not yet FAIL. |
| Hard `PASS`, STANDARD risk, score 0.98 | `ALERT`, does not auto-block in example policy. |
| Hard `PASS`, STANDARD, score 0.45, alert threshold 0.70 | `KEEP`. |
| Hard `INSUFFICIENT_DATA`, HIGH risk | `QUARANTINE`, while retaining U on the rule. |
| Hard `INSUFFICIENT_DATA`, STANDARD | `ALERT`, attach provisional label. |
| Missing/stale score, HIGH risk, hard PASS | `QUARANTINE` per fallback. |
| Missing/stale score, STANDARD, hard PASS | `ALERT`. |
| Unapproved policy | `QUARANTINE` per example; alert policy owner. |

### 12.3. Changing Records Must Never Overwrite History

Example: run 1 emits `QUARANTINE` for high-risk anomaly; run 2 emits `KEEP` after verifying accuracy. The application must record **two versioned decisions**, rather than updating the old row to KEEP and erasing false-positive observability.

## 13. Evaluating Policy via False Positives, Misses, and Cost

### 13.1. Confusion Matrix on Labeled Data

Given a detector where **positive = predicted to need investigation for anomaly**, and truth = **real actionable data defect** verified independently:

| | Actually Defective | Actually Valid |
| --- | ---: | ---: |
| Detector flagged | `TP` | `FP` |
| Detector not flagged | `FN` | `TN` |

Example over 1,000 independently labeled records:

```text
TP = 50
FP = 150
FN = 25
TN = 775

precision = 50 / (50 + 150) = 25%
recall = 50 / (50 + 25) ≈ 66.67%
false_positive_rate = 150 / (150 + 775) ≈ 16.22%
false_negative_rate = 25 / (25 + 50) ≈ 33.33%
```

These are **detector statistics** under the stated label definition, **not the false-quarantine rate** if the action engine also incorporates hard rules, risk tiers, and verified evidence. Measure **detector** effectiveness and **decision policy** effectiveness separately.

### 13.2. False Alarms Can Be Very Costly

A large legitimate B2B order quarantined for 12 hours delays fulfillment. Conversely, letting a wrong-amount record into commission payouts distorts settlements. Therefore track:

- `false_alert_rate`: alerting on data that is actually right.
- `false_quarantine_rate`: quarantining a verified-correct record (within the right cohort).
- `missed_error_rate`: real defects passing through unalerted/unblocked.
- `time_to_release_legitimate`: time from quarantine until a valid record is released.
- `time_to_detect_error`: time from defect occurrence until alert/evidence arrives.

Never infer false positives solely from `review_result=LEGITIMATE` inside reviewed cases if unreviewed records follow a different distribution. Measure coverage and sampling bias.

### 13.3. Truth Labels Must Be Independent

A flawed evaluation:

```text
if action == QUARANTINE:
    label = ERROR
else:
    label = CORRECT
```

This is **circular labeling**: every quarantine becomes a TP by definition, every KEEP a TN. Truth must come from documents, reference sources, audits, or independent policy-backed reviews—never from the system's own actions.

### 13.4. Precision/Recall by Group

If a detector works well on retail yet repeatedly false-alerts on enterprise customers, aggregate accuracy/precision hides unequal impact. Evaluate by **source, tenant, segment, transaction type, region, and device type** when samples suffice and data processing is authorized. Never use sensitive attributes to create harmful policies; assess change impact and document justifications.

### 13.5. A/B and Shadow Mode Before Real Blocking

To adjust thresholds:

1. Run **shadow mode**: compute projected actions without actually blocking.
2. Measure projected quarantine counts, SLA impact, false positives, and review capacity.
3. Compare against truth labels with coverage across risk groups.
4. Approve policy/threshold version.
5. Roll out canary by small source/group with rollback ready.
6. Monitor sudden quarantine spikes post-deploy.

Never use one low-volume day as proof that a new threshold is better.

## 14. Measuring Coverage and Action Rates With Exact Denominators

### 14.1. Distinct Counts Must Be Tracked Separately

A run can track:

| Metric | Denominator / Meaning |
| --- | --- |
| `expected_event_ids` | Expected events from an independent manifest. |
| `received_distinct_event_ids` | Actually received events post-dedup, at contract grain. |
| `scored_event_ids` | Events with valid scores from ready models/versions. |
| `not_scored_event_ids` | Events lacking usable scores. |
| `flagged_event_ids` | Scored events exceeding detector thresholds. |
| `kept/alerted/quarantined` | **Actions** recorded on the same cohort/decision version. |
| `quality_pass/fail/u/na` | Per-rule results, **not** actions. |
| `reviewed_cases` | Cases with post-review truth labels. |
| `released_cases` | Cases meeting release criteria and reconciled by consumers. |

### 14.2. Coverage Calculation Example

An independent manifest expects 10,000 events. The warehouse received 9,700 distinct event IDs. Among the 9,700:

- 9,200 events have valid scores.
- 500 events are `NOT_SCORED`.
- Decision engine yields: 8,700 `KEEP`, 800 `ALERT`, 200 `QUARANTINE`.
- Out of 200 quarantine cases, 120 are reviewed and 80 remain pending.

```text
arrival_coverage = 9700 / 10000 = 97.00%
scoring_coverage = 9200 / 9700 ≈ 94.85%
quarantine_share_received = 200 / 9700 ≈ 2.06%
alert_share_received = 800 / 9700 ≈ 8.25%
quarantine_review_coverage = 120 / 200 = 60.00%
```

Never claim "98% of data passed quality" because non-quarantined data still contains `ALERT` rows or `U/FAIL` on other rules, plus 300 expected events never arrived. Keep rate **is not** accuracy rate.

### 14.3. Denominators Under P/F/U/N/A Rules

Suppose one hard rule runs on the 9,700 events:

```text
PASS = 9200
FAIL = 100
INSUFFICIENT_DATA = 300
NOT_APPLICABLE = 100

applicable_candidates = 9200 + 100 + 300 = 9600
decided = 9200 + 100 = 9300
decision_coverage = 9300 / 9600 ≈ 96.88%
pass_share_decided = 9200 / 9300 ≈ 98.92%
```

`98.92%` is strictly the PASS share among **decided records for that specific rule**. One `FAIL` on that rule may overlap with a quarantine case, yet **never add two groups together** without matching keys/intersections.

### 14.4. Resilience KPIs

- Quarantine backlog, max case age, P50/P95 review latency.
- Received raw rows lacking decision records; decision execution errors.
- Events/cases retried and deduplicated via stable keys.
- Share of valid cases released post-review and wrongful-hold duration.
- Failed replay rates, consumer checkpoint lag, missing records post-publish.
- Detector/baseline drift by source/segment; anomaly-count shifts post-release.
- Share of ownerless alerts or expired unresolved alerts.

**0 quarantined records** could mean healthy data or a crashed scorer; always pair it with scoring coverage and pipeline health.

## 15. Proper Quarantine: Preservation, Permissions, Recheck, and Replay

### 15.1. Logical Storage Structure

```text
raw_immutable/
  dataset=sales.orders/run=.../event-key=...      (source and lineage)

dq_decisions/
  run=.../decision-version=...                    (audit)

quarantine/
  case-id=.../record-ref=...                       (points to raw only)

curated/
  dataset=sales.orders/version=...                (permitted subset)
```

This is a **logical layout**, not instructions for physical directory creation. Where raw holds sensitive data, enforce encryption, access controls, and retention. Never copy private payloads into tickets/alerts merely for debugging convenience.

### 15.2. What Does a Quarantine Case Need?

| Attribute | Purpose |
| --- | --- |
| `case_id, run_id, raw_row_id, event_id` | Stable identity preventing retry duplication. |
| `action_reason, rule_id, policy_version` | Explains why it was blocked. |
| `anomaly_score, model_version, baseline_version` | Reproduces detection and decision. |
| `evidence_status, evidence_ref` | Distinguishes proven errors from suspicion. |
| `risk_tier, blocked_destinations` | Defines blocking scope and severity. |
| `review_owner, review_due_at, escalation` | Prevents forgotten cases. |
| `resolution, resolution_decision_id` | Records final outcome and superseding decision. |
| `replay_attempts, downstream_checkpoint` | Verifies idempotency and proper downstream delivery. |

### 15.3. Release Criteria

A record may be released when:

1. No unresolved **hard rule FAIL** remains on gated destinations.
2. Evidence-requiring rules have concluded or policy allows provisional release with appropriate caveats.
3. Reviewer/source reconciliation confirms validity, **or** data is fixed via an approved new record/version.
4. A `release_decision_id` exists with owner and reason.
5. Consumers enforce idempotency keys and accept the new version without double-counting.
6. If data already entered aggregates, a rebuild/restatement plan exists.

**Never alter raw `event_time` to "now" to hide lateness**, nor tweak raw amounts to fit detectors without evidence. Corrections are new events/records or governed versions.

### 15.4. When Defects Are Caught Post-Publish

Quarantine cannot recall already-published copies. You need to:

- Identify consumers and which `data_version` they read.
- Assess impact on reports, transactions, and entitlements.
- Emit correction/retraction events per contract.
- Recompute aggregates in affected partitions/periods.
- Store restatements/audits without deleting original conclusion histories.
- Track `applied_correction_version` and reconcile consumers.

Never rely on untraceable bulk deletes as a default fix.

### 15.5. Prevent Quarantine From Clogging the Pipeline

A buggy detector can flag 90% of a batch, overwhelming review capacity. Implement:

- **Sudden anomaly-rate caps** acting as model/policy alarms, never auto-raising thresholds.
- Capacity planning for storage, review staff, and retention.
- Owner-approved batch-level circuit breakers: pause sensitive publishing rather than blind-releasing the batch.
- Investigation of model drift, source/schema changes, or missing baselines.
- Canary rollouts and **policy version** rollbacks post-review.
- Impact-based case prioritization rather than blind FIFO by arrival time.

## 16. Practice Exercises

### Exercise 1 — Choosing KEEP, ALERT, or QUARANTINE

Assume illustrative policy:

```text
alert_threshold = 0.70
quarantine_threshold = 0.95
HIGH risk -> quarantine when score >= 0.95
STANDARD -> alert when score >= 0.70
hard FAIL -> quarantine regardless of score
verified correct + hard rules decided passed -> keep
```

| Record | Hard Outcome | Accuracy Evidence | Score | Risk | Answer |
| --- | --- | --- | ---: | --- | --- |
| A | PASS | VERIFIED_CORRECT | 0.98 | HIGH | **KEEP**, legitimate outlier. |
| B | FAIL | UNRESOLVED | 0.03 | STANDARD | **QUARANTINE**, hard fail. |
| C | PASS | UNRESOLVED | 0.98 | HIGH | **Temporary QUARANTINE**, do not conclude inaccurate yet. |
| D | PASS | UNRESOLVED | 0.82 | STANDARD | **ALERT**, do not auto-block. |
| E | PASS | UNRESOLVED | 0.12 | STANDARD | **KEEP**. |
| F | INSUFFICIENT_DATA | UNRESOLVED | 0.30 | HIGH | **QUARANTINE** per fallback. |
| G | PASS | UNRESOLVED | Unscored | STANDARD | **ALERT**, wait for scorer/evidence. |

**Question:** For C, may we store `accuracy_outcome=FAIL`? **No**, because no truth source exists yet; quarantine came from risk policy.

### Exercise 2 — Anomaly Score Is Not Error Probability

A model outputs `anomaly_score = 0.99` for a B2B order. No reconciliation docs exist, and the model is uncalibrated for probabilities.

**Answer:** You cannot claim "99% chance the order is wrong". The score only reflects ranking under the rule/model; probability interpretation requires calibration and truth labels. It may trigger ALERT/QUARANTINE per approved risk policy, never auto-assigning accuracy FAIL.

### Exercise 3 — Negative Amounts

A source has two event types: `SALE` and `REFUND`. A `SALE` record has `amount_minor = -5000`; a `REFUND` record has `amount_minor = -5000`.

**Answer:** If the contract requires `SALE >= 0`, the SALE record `FAIL`s validity/hard rules and may enter QUARANTINE. Negative REFUND records may be valid, needing distinct rules and transaction reconciliation; never apply one global non-negative rule across every event type.

### Exercise 4 — IQR and Actions

A retail segment has `Q1=100,000`, `Q3=300,000` VND:

```text
IQR = 200000
upper_fence = 300000 + 1.5*200000 = 600000 VND
lower_fence = 100000 - 1.5*200000 = -200000 VND
```

An 850,000 VND order is `FLAGGED` against this baseline. **What next?** Check event type, group context, risk policy, hard rules, and documents. Never infer `850,000` is wrong. If the baseline mixed B2B and retail, fix segmentation before setting thresholds.

### Exercise 5 — Computing Coverage and Actions

A source expects 10,000 events and receives 9,700; 9,200 have valid scores. Among the 9,700 received events: 8,700 KEEP, 800 ALERT, 200 QUARANTINE. Of 200 quarantined cases, 120 are reviewed.

**Answer:**

```text
arrival_coverage = 9700/10000 = 97%
scoring_coverage = 9200/9700 ≈ 94.85%
quarantine_share_received = 200/9700 ≈ 2.06%
review_coverage_quarantine = 120/200 = 60%
```

**Never** compute `(8700+800)/9700` as a "quality pass rate": KEEP/ALERT are actions, not truth/accuracy labels.

### Exercise 6 — PostgreSQL Reconciliation

Tasks:

1. Write a query finding rows **expected** yet absent from `raw_order_events`, starting from a manifest of expected event IDs.
2. Compute `COUNT(DISTINCT event_id)` instead of `COUNT(*)` when the source replays, while checking missing keys separately.
3. Use `dq_order_signals` to find stale scores (`scored_at` too old) or future scores relative to `evaluated_at`.
4. Build a hard rule conditioned on `event_type` and `currency_code`.
5. Count records lacking a decision ledger entry for the same run and policy version.
6. Simulate a broken policy threshold (`alert_threshold > quarantine_threshold`) and ensure records do not auto-`KEEP`.

**Hint:** every JOIN to policy/score/evidence tables needs exact keys and unique constraints. If joins multiply rows, KPIs and quarantine counts break.

### Exercise 7 — Java and Priority Order

Using `AnomalyDispositionDecider`, test:

- Hard `FAIL` and truth `VERIFIED_CORRECT`: hard `FAIL` must still be handled, unmasked by score/accuracy evidence.
- `Double.NaN`, `Double.POSITIVE_INFINITY`, negative scores, and scores > 1: scores unusable.
- Score computed after `evaluatedAt`: never use "future" scores for the check.
- Model version mismatching policy: stay on fallback.
- `INSUFFICIENT_DATA` and `HIGH` risk → `QUARANTINE` while retaining U.
- Retries sharing `decision_id`: must not create duplicate quarantine cases.

**Explanation:** Stable priority ordering prevents accidentally letting a confirmed rule failure slip through as `KEEP`.

### Exercise 8 — Release Workflow

A transaction is quarantined on score; a reviewer verifies documents valid 20 minutes later.

**Task:** design the persisted records:

```text
decision v1 = QUARANTINE + pending verification
decision v2 = KEEP + verified evidence + reference version
case status = RELEASED
consumer replay = idempotent under new decision_version
```

**Answer:** retain both v1/v2, review evidence, and timestamps without deleting raw or old check results. Outbox emits the release decision; consumers apply once using checkpoints. Feed the case into **false quarantine** evaluation once independent truth confirms accuracy.

### Exercise 9 — Impact of Partial Publishing

An expenditure table expects 20,000 orders; 100 are quarantined. A dashboard reports total spend from 19,900 orders with no caveat.

**Answer:** That total must not be presented as a complete period-close figure. If the contract mandates completeness, block period publish or mark `PRELIMINARY` and disclose the 100 pending orders. Upon release, recompute aggregates/restate and preserve prior result versions.

### Exercise 10 — True/False Assessment

| Statement | True/False | Explanation |
| --- | --- | --- |
| "A high score always proves defective data." | **False** | Legitimate outliers exist; truth evidence is needed. |
| "A hard rule FAIL with a low score may still require quarantine." | **True** | Contract hard rules take precedence. |
| "QUARANTINE means deleting the raw record." | **False** | Preserve source, lineage, and fix/replay capability. |
| "ALERT always means data is verified accurate." | **False** | May be provisional publishing with caveats. |
| "INSUFFICIENT_DATA and QUARANTINE can both be right simultaneously." | **True** | One is a quality outcome, the other a policy action. |
| "0 quarantines proves a great detector." | **False** | Detector may be down or missing inputs. |
| "Detector false-positive rate and false-quarantine rate are always equal." | **False** | Decision engine also weighs risk, hard rules, and evidence. |
| "Releasing from quarantine should create a new decision version." | **True** | Preserves audit trail and idempotency. |
| "Thresholds from model A can be copied straight to model B." | **False** | Scores, scales, and calibrations differ. |
| "Manifests are needed to catch groups with zero arrived records." | **True** | Without rows, row-level scorers see nothing. |

## 17. Key Takeaways

- **Anomalous does not mean wrong.** A rare outlier can be right; clearly defective data can look statistically unremarkable. Pair detectors with **hard rules, reference sources, timing, semantics, and completeness**.
- **KEEP / ALERT / QUARANTINE** are **operational actions**, separate from `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` and `FLAGGED/NOT_FLAGGED/NOT_SCORED`. Risk-based quarantine never manufactures an accuracy FAIL label.
- **Never delete raw data when quarantining.** Store raw records, model/baseline/policy versions, evidence, owners, deadlines, superseding decisions, and consumer states; support idempotent replay and post-release reconciliation.
- **Do not optimize alert counts alone.** Measure false positives/negatives, false quarantines, missed errors, review latency, arrival/scoring coverage, backlogs, and impact per group/destination.
- In DATA_QUALITY, combine **data profiling, PostgreSQL SQL, Java 17, manifests, rule versioning, pipeline monitoring, and evidenced exception handling** to uphold **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, instead of just validating formats or mislabeling every anomaly as wrong.
