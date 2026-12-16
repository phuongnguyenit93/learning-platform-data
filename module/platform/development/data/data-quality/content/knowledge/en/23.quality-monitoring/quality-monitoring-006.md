# Detecting Failures in the Quality Checking System Itself

A dashboard reporting **100% of orders passed checks** does not automatically mean data improved. Perhaps the job stopped reading a broken partition; the monetary check rule got disabled; `UNKNOWN` outcomes turned into `PASS`; counters only increment when results arrive; or the monitor is using the same faulty source to certify itself. In such cases, **the data quality checking system itself** is a failure point that must be monitored.

This lesson, **“Detecting Failures in the Quality Checking System Itself”**, belongs to the **Quality Monitoring** chapter in the **DATA_QUALITY** module. The goal is building an adequately independent control layer answering: **did the checker run, did it check sufficient data and rules, did it make right decisions on known ground-truth cases, did it publish the right snapshot, and did alerts reach their owners?**

This is **monitoring the monitor**: tracking health, coverage, correctness, freshness, lineage, output delivery, and responsiveness of the checking system itself. We use **canary/golden records**, reconcile expected vs. actual evaluations, detect **false PASS**, **false FAIL**, duplicate evaluation rows, missing rules, stale results, and count discrepancies across layers. The lesson includes **PostgreSQL** and **Java 17** examples alongside evidence sets, worked exercises, and implementation runbooks.

DATA_QUALITY goes beyond format validation: data must be evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. If the checker breaks, every conclusion about those dimensions can be wrong even while dashboards look “green”.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why a **quality checker** is itself a software/data system requiring monitoring.
2. Distinguish **source data quality** from **reliability of the quality measurement**.
3. Classify **checker stopped, missing input, rule not evaluated, silent PASS, false rejection, duplicate evaluation, stale baseline, version mismatch**, and **lost alert**.
4. Design an evaluation event contract carrying `source_record_id`, `rule_id`, `run_id`, `policy_version`, `outcome`, and input lineage.
5. Establish **expected evaluations** from an independent manifest, computing coverage, missing pairs, duplicate rows, and freshness.
6. Use **positive canaries** to catch false FAILs and **negative canaries** to catch false PASSes.
7. Compute a checker confusion matrix over golden fixtures with approved ground truth.
8. Separate **source DQ pass rate** from **defect-detection sensitivity** and **check coverage**.
9. Avoid circular validation where the monitor uses checker output itself as its oracle.
10. Write PostgreSQL SQL simulating **8 canaries × 2 required rules = 16 expected checks** with injected checker faults.
11. Write Java 17 reconciling the same canaries, catching missing/duplicate/false-PASS results, and asserting healthy runs.
12. Spot discrepancies across **ingestion, scheduler, evaluator, persistence, dashboard, and alerting**.
13. Design SLIs/SLOs and alert thresholds with proper sample sizes, timeframes, and severities.
14. Recommend fail-closed/hold/provisional publication when checker health cannot be confirmed.
15. Build shadow evaluation, golden replay, and mutation/chaos testing for rule engines.
16. Maintain runbooks for triage, recovery, revalidation, and downstream restatement.
17. Distinguish **0 genuine defects** from **0 detected defects**.

## 2. Two Independent Questions: Is Data Healthy or Is the Measurer Healthy?

Suppose the system reports:

~~~text
orders_processed = 100000
quality_findings = 0
quality_pass_rate = 100.00%
job_status = SUCCESS
~~~

These numbers do not suffice to conclude data is valid. Check:

- **Do 100,000 records match the manifest/offset total?**
- **Was every record checked against all mandatory rules, or did only one rule run?**
- **Does job success mean all evaluations persisted/published?**
- **Were hard-to-parse records filtered out, or did a partition/timezone mismatch occur?**
- **Which policy, SQL/Java engine, config, and reference snapshot produced these results?**
- **Did intentionally broken golden records get caught by the checker?**
- **Were exceptions swallowed, dead-lettered, timed out, or turned into `UNKNOWN` outcomes?**
- **Did alerts reach their destination and accountable owners?**

| Metric Group | Question | Example |
|---|---|---|
| **Source DQ** | Does source data pass? | 98% order validity |
| **Evaluation coverage** | Did everything requiring checks get checked? | 99.8% required record-rule pairs |
| **Checker correctness** | On known-answer cases, did it decide accurately? | 100% negative canaries detected |
| **Operational health** | Are jobs/processes/stores running on time? | Checkpoint lag, exception rate |
| **Publication integrity** | Did downstream receive the right decisions? | Sink counts, outbox ACKs |
| **Alert reliability** | Do alerts fire and reach owners? | Synthetic alert delivery test |

**Source DQ metrics never replace checker health metrics.** A completely hung checker can keep displaying yesterday's high-PASS dashboard; that is a **stale result**, not fresh success.

## 3. Map of Where Checkers Can Break

~~~mermaid
flowchart TD
  A["Source data + independent manifest"] --> B["Ingestion + raw store"]
  B --> C["Scheduler / window / snapshot"]
  C --> D["Rule catalog + config + reference snapshots"]
  D --> E["Evaluator SQL / Java"]
  E --> F["Evaluation events + findings"]
  F --> G["Quality metrics / dashboard"]
  G --> H["Alerts / owners / action"]
  I["Synthetic canary + golden oracle"] --> E
  I --> J["Independent reconciliation"]
  A --> J
  C --> J
  D --> J
  F --> J
  H --> J
  J --> K{"Self-monitor health gate"}
  K -- "Degraded" --> L["Hold publish / incident / revalidate"]
  K -- "Verified" --> M["Allow policy-based publication"]
~~~

Typical failure modes:

| Location | Checking System Defect | Strong Detection Signal |
|---|---|---|
| Ingestion | Skips corrupt files/partitions | Manifest count/checksum/offset mismatch |
| Scheduler | Skips window or non-idempotent rerun | Missing heartbeat, run gap, duplicate run |
| Rule catalog | Critical rule disabled | Expected manifest rules vs. loaded rules |
| Schema/parse | CAST drops malformed rows silently | Raw vs. parsed vs. quarantined counts |
| Evaluator | Inverted predicate, broken NULL semantics | Golden positive/negative canaries |
| Reference | Stale master snapshot / outage | Reference age, snapshot ID, UNKNOWN |
| Persistence | Sink drops or duplicates evaluation rows | Expected key reconciliation, duplicates |
| Aggregation | Wrong denominator or UNKNOWN rolled into PASS | Independent ledger recomputation |
| Dashboard | Stale cache, wrong timezone/cohort | Data timestamp, as-of, independent query |
| Alerting | Route silent or suppressed | Synthetic alert probe + ACK |
| Remediation | Backlog ignored, silent raw edits | Audit logs, quarantine age, replay |

## 4. Rule Outcome and Run Health Are Two Independent Axes

A `PASS` verdict holds value only if **the rule actually ran with full inputs, matching snapshot, and right policy**.

**Rule outcome axis:** `PASS`, `FAIL`, `UNKNOWN`, `NOT_EVALUATED`, `NOT_APPLICABLE`.

**Evaluation pipeline axis:** `SCHEDULED`, `STARTED`, `COMPLETED`, `PARTIAL`, `TIMED_OUT`, `FAILED`, `STALE`.

| Situation | Rule Outcome | Pipeline Status | Reason |
|---|---|---|---|
| Amount -10, checker catches | FAIL | COMPLETED | Violation proof present |
| Amount 100, checker runs fully | PASS | COMPLETED | Rule preconditions met |
| Master reference unavailable | UNKNOWN | PARTIAL/COMPLETED | Reference truth lacking |
| Broken JSON root, child rule cannot run | NOT_EVALUATED | PARTIAL | Missing valid parent |
| Rule inapplicable for event type | NOT_APPLICABLE | COMPLETED | Distinct from missing check |
| Job crashes before writing outcome | No evaluation row | FAILED/TIMED_OUT | Missing pair |
| Cache holds only prior window's result | Old result | STALE | Cannot prove current window |

**Never default NULL or missing results to `PASS`.** Confirming PASS requires an outcome event, valid rule ID, run ID, policy version, and matching evidence. Results from a different snapshot must never feed the current period.

### 4.1. Minimum Evaluation Event Contract

~~~text
evaluation_id
run_id
source_system, tenant_id
source_record_id
input_snapshot_id, input_hash
entity_grain, entity_key
rule_id, rule_policy_version, rule_config_hash
required_applicable
outcome, reason_code, evidence_ref
evaluated_at, published_at
engine_build_id
reference_snapshot_id
~~~

A **logical required-check key** can be:

\[
K=(\mathrm{runId},\mathrm{sourceRecordId},
\mathrm{entityKey},\mathrm{ruleId},\mathrm{policyVersion}).
\]

If two emissions occur for the same key due to retries, detect **idempotent duplicates** or **conflicting results**; never count them as two required checks. For corrections/revalidations, explicitly advance run ID / snapshot / evaluation version.

## 5. Four Relatively Independent Evidence Layers

### 5.1. Independent Input Control

Reconcile against **source manifests, broker offsets, immutable raw stores, or CDC high-watermarks**, never taking expected record counts from the checker itself. If the source declares 20,000 IDs yet the checker reads 19,500, PASS rate over 19,500 **does not measure checking completeness**. Unseen records neither PASS nor FAIL business rules automatically; their status is **`UNOBSERVED`**.

### 5.2. Golden Oracle / Canary

Feed data with **known answers** through the **exact same validation path**:

- **Positive canary:** valid values expecting PASS; FAIL indicates false rejection or contract drift.
- **Negative canary:** intentional rule violations expecting FAIL; PASS is a dangerous **false PASS**.
- **Boundary canary:** zero, NULL, empty arrays, decimals/large integers, timezones.
- **Unknown canary:** simulates unavailable references expecting `UNKNOWN`, never PASS.
- **N/A canary:** rule inapplicable expecting `NOT_APPLICABLE`.

Oracles must come from **independently reviewed golden fixtures**. Using the same buggy validator library to generate expected labels allows checker and test to **agree silently while wrong**.

### 5.3. Shadow / Second Implementation

Run an independent check over samples or partitions—for example, **PostgreSQL cross-checking Java**—comparing `entity, rule, outcome, evidence` under identical input snapshot, policy, and as-of. Shadow execution is not absolute truth: two engines reading the same partition-truncated input still agree erroneously. Pair it with an **independent source manifest**.

### 5.4. Verify the Alerting Path Too

A rule catching a violation whose notification never reaches the owner is still a failure. Run labeled **synthetic alert probes**, verifying `fired_at → delivered_at → acknowledged_at` in approved test channels without spamming emergency pagers or causing side effects. Monitor **mute/silence TTLs**, escalations, and silence owners.

## 6. Running Canary Suite: 8 Records × 2 Rules

This is a **synthetic canary set with an independent oracle**, not real production orders. Canaries measure **checker detection capability** and **evaluation pipeline completeness**; never mix them into financial records, customer analytics, or real data-quality KPIs.

Two required rules in policy `CANARY-DQ-V1`:

- `CUSTOMER_PRESENT`: `customer_id` must be **non-NULL, non-empty, and non-blank**.
- `AMOUNT_NONNEG`: `amount_vnd` must be **non-NULL and `>= 0`**. VND is currency; **0 is valid**.

Every canary must emit **exactly one outcome per rule** per **run**:

\[
E_{\mathrm{expected}} =
8\ \mathrm{canaries}\times2\ \mathrm{rules}
=\boxed{16\ \mathrm{required\ pairs}}.
\]

### 6.1. Canary Inputs and Golden Expectations

| Canary | `customer_id` | `amount_vnd` | Expected `CUSTOMER_PRESENT` | Expected `AMOUNT_NONNEG` |
|---|---|---:|---|---|
| **a01** | C001 | 100 | PASS | PASS |
| **a02** | NULL | 50 | **FAIL** | PASS |
| **a03** | C003 | -10 | PASS | **FAIL** |
| **a04** | C004 | 75 | PASS | PASS |
| **a05** | C005 | 0 | PASS | PASS |
| **a06** | NULL | -5 | **FAIL** | **FAIL** |
| **a07** | C007 | 10 | PASS | PASS |
| **a08** | C008 | 20 | PASS | PASS |
| **Total** | 8 canaries | | **6 PASS / 2 FAIL** | **6 PASS / 2 FAIL** |

The oracle contains **12 expected PASS** and **4 expected FAIL** across 16 pairs. These are **synthetic fixture labels**, not production data quality rates.

### 6.2. What Did Checker `run-bad` Emit?

| Canary | `CUSTOMER_PRESENT` emitted | `AMOUNT_NONNEG` emitted | Divergence from Oracle |
|---|---|---|---|
| a01 | PASS | PASS | Exact match |
| a02 | **PASS** | PASS | **False PASS** on `CUSTOMER_PRESENT` |
| a03 | PASS | FAIL | Exact match |
| a04 | PASS | PASS | Exact match |
| a05 | PASS | PASS | Exact match |
| a06 | FAIL | **PASS** | **False PASS** on `AMOUNT_NONNEG` |
| a07 | PASS | **No evaluation** | **Missing required pair** |
| a08 | PASS | **PASS, PASS** | **Duplicate emission for same key** |

Hence:

- **16 emitted rows** — superficially matching 16 required checks.
- Yet only **15 unique `(canary,rule)` pairs**.
- **1 missing pair**: `(a07,AMOUNT_NONNEG)`.
- **1 duplicate group and 1 extra row**: `(a08,AMOUNT_NONNEG)`.
- **2 false PASSes** against oracle: `(a02,CUSTOMER_PRESENT)` and `(a06,AMOUNT_NONNEG)`.
- **0 false FAILs** among evaluated pairs.
- **2 actual violation detections** out of **4 negative oracle cases**.

**Core trap:** `COUNT(emitted)=COUNT(expected)=16` **does not prove 100% coverage**, because one extra emission offsets one missing evaluation. Compare **sets of logical expected keys vs. actual keys**, then verify uniqueness/idempotency.

## 7. Checker Self-Monitoring Formulas

### 7.1. Key-Based Coverage Rather Than Row Counts

\[
\mathrm{PairCoverage}
=\frac{\#\mathrm{expectedPairsWithAtLeastOneResult}}
{\#\mathrm{expectedPairs}}
=\frac{15}{16}
=\boxed{93.75\%}.
\]

\[
\mathrm{MissingPairs}=16-15=\boxed{1}.
\]

\[
\mathrm{DuplicateExtraRows}=
\sum_{k\in\mathrm{ObservedKeys}}\max(n_k-1,0)=\boxed{1}.
\]

Here emitted rows = 16 and unique pairs = 15, so their difference happens to equal 1. **Never use `COUNT(rows)-COUNT(expected)` as a general duplicate metric**: one missing pair and one duplicate extra cancel out in that subtraction.

### 7.2. Confusion Matrix Treating Target Defects as the Positive Class

| Oracle / Checker | Checker FAIL | Checker PASS | Missing |
|---|---:|---:|---:|
| **Oracle FAIL** (4 pairs) | **2 TP** | **2 FN: false PASS** | 0 |
| **Oracle PASS** (12 pairs) | **0 FP: false FAIL** | **11 TN** | **1** |

Here duplicate a08 counts as **one pair**, while missing a07 stays a **coverage failure** rather than being forced into TN.

\[
\mathrm{Recall}_{\mathrm{bad}}=
\frac{TP}{TP+FN}=\frac24=\boxed{50\%}.
\]

\[
\mathrm{FalsePassRate}_{\mathrm{negativeCanaries}}=
\frac{FN}{TP+FN}=\frac24=\boxed{50\%}.
\]

\[
\mathrm{Precision}_{\mathrm{flaggedBad}}=
\frac{TP}{TP+FP}=\frac22=\boxed{100\%}.
\]

**100% precision does not mean a good checker**: it missed half the intentionally injected violations. Never judge checking quality from a single metric.

### 7.3. Emitted PASS Rates Can Mislead

Across 16 emitted rows, the checker printed **14 PASS and 2 FAIL**: raw emitted PASS share = `14/16=87.5%`. Deduplicated by pair, **13 PASS and 2 FAIL** over 15 pairs: `13/15≈86.67%`. Oracle has **12 PASS/16=75%**. Three ratios span three populations, and **none represents source production quality** because all inputs are synthetic canaries.

### 7.4. Never Fold “Unchecked” Quietly Into Data States

A missing pair is an **evaluation coverage** defect. Confirming that a checker never executed a rule provides **zero proof that source values are valid or invalid**. A rule running and returning `UNKNOWN` on reference timeout also differs from a wholly missing evaluation event. Maintain distinct SLIs:

\[
\mathrm{CompletionCoverage}=
\frac{\mathrm{requiredPairsWithTerminalDecisions}}
{\mathrm{requiredApplicablePairs}}.
\]

\[
\mathrm{UnknownShare}=
\frac{\mathrm{UNKNOWN\ required\ evaluations}}
{\mathrm{requiredApplicablePairs}}.
\]

\[
\mathrm{StaleResultShare}=
\frac{\mathrm{resultsOlderThanAllowedFreshness}}
{\mathrm{resultsExpectedInWindow}}.
\]

Define **terminal decision** by policy: some systems treat `UNKNOWN` as evaluation completion **without quality verdict completion**. Never give both “execution completion” and “final decision coverage” the same name.

## 8. Rule Suite to Monitor the Validator Itself

| Control ID | Signal | Alert Condition |
|---|---|---|
| `CHECKER_HEARTBEAT` | Per-instance/run pulse | Overdue or duplicated heartbeat |
| `INPUT_RECONCILIATION` | Manifest/offset vs. checker input | Missing partitions/records |
| `REQUIRED_PAIR_COVERAGE` | Distinct required pairs / manifest | Incomplete evaluations |
| `DUPLICATE_EVALUATIONS` | Duplicate key groups and extra rows | Non-idempotent sink retries |
| `CANARY_NEGATIVE_RECALL` | Negative oracles marked FAIL | False PASS |
| `CANARY_POSITIVE_ACCEPTANCE` | Positive oracles marked PASS | False FAIL |
| `POLICY_CONFIG_INTEGRITY` | Expected config hash vs. loaded rules | Disabled rules / changed thresholds |
| `EVALUATION_FRESHNESS` | As-of vs. `evaluated_at` | Stale run |
| `RUN_COMPLETENESS` | Persisted + reconciled + finished | Job SUCCESS yet missing rows |
| `REFERENCE_HEALTH` | Snapshot age/reachability | Mass `UNKNOWN` outcomes |
| `ALERT_DELIVERY` | Synthetic alert delivery/ACK | Broken routing / unwanted mute |
| `OUTPUT_CONSISTENCY` | Ledger vs. metrics/dashboard | Wrong KPI/denominator |
| `REPLAY_PARITY` | Golden or shadow rerun | Logic/version drift |
| `QUARANTINE_AGE` | Age of unresolved failures | Stalled remediation |

**Never let a metrics store self-certify.** Keep at least one cross-check rooted in **raw/manifests/evaluation ledgers/golden fixtures** via an independent operational path.

## 9. Designing Auditable Control Runs

A run defines an ordered, metadata-rich scope:

~~~text
run_id
source_system, tenant_id, environment
business_window_start, business_window_end, timezone
input_snapshot_id, source_manifest_id
expected_input_count
required_rule_catalog_version
required_rule_ids
expected_record_rule_pair_count
checker_engine_build_id
expected_policy_hash, loaded_policy_hash
started_at, due_at, completed_at
state = RUNNING | COMPLETED | PARTIAL | FAILED
raw_input_count, accepted_input_count
emitted_evaluation_rows
unique_evaluated_pairs
missing_pairs, duplicate_extra_rows
outcome_counts_per_rule
canary_oracle_match_count
notification_delivery_state
publication_decision
~~~

**Why is `run_id` essential?** When re-evaluating after a correction, prior-run outcomes must never fill missing pairs in the new run. Likewise, `policy_version` and `input_snapshot_id` must align: a PASS under an old rule cannot certify a new rule ran.

### 9.1. Run Completeness Requires More Than a Heartbeat

A process can send heartbeats every 30 seconds while failing to read its queue; a run can transition to `COMPLETED` even if the sink transaction rolled back. Verify:

\[
\mathrm{RunReady}
=
\mathrm{SchedulerHealthy}
\land\mathrm{InputReconciled}
\land\mathrm{RequiredPairsComplete}
\land\mathrm{UniqueResults}
\land\mathrm{CanaryPassed}
\land\mathrm{PublishSinkReconciled}.
\]

This is an **illustrative logical gate**, not a mandate that every organization halt releases whenever an optional monitoring widget degrades. Blocking criteria scale with criticality and impact, though a **canary false PASS on a mandatory financial rule** typically demands immediate blocking/investigation.

## 10. PostgreSQL: Building Canaries and an Independent Oracle

These SQL scripts use **`TEMP TABLE`/`VIEW`** and execute sequentially in **one PostgreSQL session**. Never modify production. Monetary amounts are integer **VND**; canaries are synthetic. Never run canary counts against real order/customer tables or emit synthetic events to side-effecting consumers.

### 10.1. Input Fixtures: Keeping Both Valid and Invalid Cases

~~~sql
CREATE TEMP TABLE dq_monitor_canary (
    canary_id TEXT PRIMARY KEY,
    customer_id TEXT,
    amount_vnd NUMERIC(18,0) NOT NULL
);

INSERT INTO dq_monitor_canary
    (canary_id,customer_id,amount_vnd)
VALUES
('a01','C001', 100),
('a02',NULL,     50),
('a03','C003', -10),
('a04','C004',  75),
('a05','C005',   0),
('a06',NULL,    -5),
('a07','C007',  10),
('a08','C008',  20);
~~~

Canaries should flow under a `synthetic=true` namespace with clear lineage: the exact same validator rules, scheduler, and sink execute as in production, while **publication and downstream side effects remain strictly isolated**.

### 10.2. Golden Oracle Table Independent of Checker Output

Rather than calling the same checker UDF to compute expected outcomes, the oracle below is **declared explicitly and reviewed like test data**. Every one of the 16 pairs carries an independent label.

~~~sql
CREATE TEMP TABLE dq_monitor_oracle (
    canary_id TEXT NOT NULL REFERENCES dq_monitor_canary(canary_id),
    rule_id TEXT NOT NULL,
    expected_outcome TEXT NOT NULL
        CHECK (expected_outcome IN ('PASS','FAIL')),
    PRIMARY KEY (canary_id,rule_id)
);

INSERT INTO dq_monitor_oracle
    (canary_id,rule_id,expected_outcome)
VALUES
('a01','CUSTOMER_PRESENT','PASS'),
('a01','AMOUNT_NONNEG','PASS'),
('a02','CUSTOMER_PRESENT','FAIL'),
('a02','AMOUNT_NONNEG','PASS'),
('a03','CUSTOMER_PRESENT','PASS'),
('a03','AMOUNT_NONNEG','FAIL'),
('a04','CUSTOMER_PRESENT','PASS'),
('a04','AMOUNT_NONNEG','PASS'),
('a05','CUSTOMER_PRESENT','PASS'),
('a05','AMOUNT_NONNEG','PASS'),
('a06','CUSTOMER_PRESENT','FAIL'),
('a06','AMOUNT_NONNEG','FAIL'),
('a07','CUSTOMER_PRESENT','PASS'),
('a07','AMOUNT_NONNEG','PASS'),
('a08','CUSTOMER_PRESENT','PASS'),
('a08','AMOUNT_NONNEG','PASS');
~~~

~~~sql
SELECT COUNT(*) AS required_pairs,
       COUNT(*) FILTER (WHERE expected_outcome='PASS')
          AS positive_controls,
       COUNT(*) FILTER (WHERE expected_outcome='FAIL')
          AS negative_controls
FROM dq_monitor_oracle;
~~~

Results: **16, 12, 4**. Here `expected_outcome=FAIL` labels **intentionally defective canaries**. Negative controls are not accidental defects discovered in production.

### 10.3. Metadata for Two Test Runs

~~~sql
CREATE TEMP TABLE dq_monitor_runs (
    run_id TEXT PRIMARY KEY,
    input_snapshot_id TEXT NOT NULL,
    expected_policy TEXT NOT NULL,
    declared_state TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ
);

INSERT INTO dq_monitor_runs
    (run_id,input_snapshot_id,expected_policy,
     declared_state,started_at,due_at,completed_at)
VALUES
(
  'run-bad','canary-snapshot-01','CANARY-DQ-V1',
  'SUCCESS',
  TIMESTAMPTZ '2026-12-10 09:00:00+07',
  TIMESTAMPTZ '2026-12-10 09:03:00+07',
  TIMESTAMPTZ '2026-12-10 09:01:00+07'
),
(
  'run-good','canary-snapshot-01','CANARY-DQ-V1',
  'SUCCESS',
  TIMESTAMPTZ '2026-12-10 09:00:00+07',
  TIMESTAMPTZ '2026-12-10 09:03:00+07',
  TIMESTAMPTZ '2026-12-10 09:01:00+07'
);
~~~

Both runs share the input snapshot so logic compares apples to apples; `run-good` represents a healthy control run after fixing the checker. **Both have `declared_state=SUCCESS`** to demonstrate that job status alone never proves health.

## 11. PostgreSQL: Simulating Output from a Broken Checker

Storing actual outputs in a table lacking a unique constraint on the logical pair is **solely to simulate duplicate emissions**. Production should use **idempotent upserts + unique keys** or an audited deduplicated ledger so duplicates never inflate denominators.

~~~sql
CREATE TEMP TABLE dq_monitor_evaluations (
    evaluation_id BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES dq_monitor_runs(run_id),
    canary_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    outcome TEXT NOT NULL
        CHECK (outcome IN (
            'PASS','FAIL','UNKNOWN','NOT_EVALUATED'
        )),
    policy_version TEXT NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_monitor_evaluations
    (run_id,canary_id,rule_id,outcome,
     policy_version,evaluated_at)
VALUES
('run-bad','a01','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a01','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

-- FALSE PASS: a02 customer is SQL NULL.
('run-bad','a02','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a02','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a03','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a03','AMOUNT_NONNEG','FAIL',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a04','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a04','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a05','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a05','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a06','CUSTOMER_PRESENT','FAIL',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
-- FALSE PASS: amount -5.
('run-bad','a06','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),

('run-bad','a07','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
-- MISSING: a07/AMOUNT_NONNEG is intentionally absent.

('run-bad','a08','CUSTOMER_PRESENT','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
('run-bad','a08','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07'),
-- DUPLICATE: same logical pair was emitted again.
('run-bad','a08','AMOUNT_NONNEG','PASS',
 'CANARY-DQ-V1','2026-12-10 09:01:00+07');
~~~

Note that SQL comments inside the `VALUES` list do not affect syntax. `run-bad` emits exactly **16 rows** even though one expected pair lacks a result.

### 11.1. Comparing Total Row Counts Misses Failures

~~~sql
SELECT
    COUNT(*) AS emitted_rows,
    COUNT(DISTINCT (canary_id,rule_id))
        AS observed_logical_pairs,
    COUNT(*) FILTER (WHERE outcome='PASS')
        AS emitted_pass,
    COUNT(*) FILTER (WHERE outcome='FAIL')
        AS emitted_fail
FROM dq_monitor_evaluations
WHERE run_id='run-bad';
~~~

Result: **`emitted_rows=16`**, **`observed_logical_pairs=15`**, **`emitted_pass=14`**, **`emitted_fail=2`**. Comparing only `16 emitted` against `16 expected` misleads you into assuming full coverage.

### 11.2. A Healthy Control Run

~~~sql
INSERT INTO dq_monitor_evaluations
    (run_id,canary_id,rule_id,outcome,
     policy_version,evaluated_at)
SELECT
    'run-good',
    o.canary_id,
    o.rule_id,
    o.expected_outcome,
    'CANARY-DQ-V1',
    TIMESTAMPTZ '2026-12-10 09:01:00+07'
FROM dq_monitor_oracle AS o;
~~~

`run-good` has **16 unique expected pairs**, zero missing, zero duplicates, and zero mismatches. **Never copy directly from the oracle to fabricate production outputs:** this INSERT simply seeds a **reference result set**; in live operations the checker executes independently while the oracle stays isolated to verify outputs.

## 12. PostgreSQL: Key-Level Reconciliation Between Expected and Actual

### 12.1. Never Use INNER JOIN That Drops Missing Pairs

An `INNER JOIN` between oracle and emitted results returns 15 pairs for `run-bad`; computing `COUNT(matched)/COUNT(joined)` then produces a **fake 100%**. Start from **all expected pairs**, then `LEFT JOIN` results grouped by logical key.

~~~sql
CREATE TEMP VIEW dq_monitor_pair_comparison AS
WITH actual_pairs AS (
    SELECT
        run_id,canary_id,rule_id,
        COUNT(*) AS emitted_count,
        (ARRAY_AGG(outcome ORDER BY evaluation_id))[1]
            AS first_outcome,
        COUNT(DISTINCT outcome)
            AS distinct_outcome_count
    FROM dq_monitor_evaluations
    GROUP BY run_id,canary_id,rule_id
)
SELECT
    r.run_id,
    o.canary_id,
    o.rule_id,
    o.expected_outcome,
    COALESCE(a.emitted_count,0) AS emitted_count,
    a.first_outcome AS actual_outcome,
    COALESCE(a.distinct_outcome_count,0)
        AS distinct_outcome_count
FROM dq_monitor_runs AS r
CROSS JOIN dq_monitor_oracle AS o
LEFT JOIN actual_pairs AS a
  ON a.run_id=r.run_id
 AND a.canary_id=o.canary_id
 AND a.rule_id=o.rule_id;
~~~

`CROSS JOIN` builds the **expected universe: every run × every canary-rule pair**. It never uses raw emitted events to guess which rules ought to run.

### 12.2. Detailed Breakdown of Discrepancies

~~~sql
SELECT
    run_id,canary_id,rule_id,
    expected_outcome,actual_outcome,
    emitted_count,distinct_outcome_count,
    CASE
      WHEN emitted_count=0 THEN 'MISSING_EVALUATION'
      WHEN emitted_count>1
       AND distinct_outcome_count>1
        THEN 'CONFLICTING_DUPLICATE'
      WHEN emitted_count>1
        THEN 'DUPLICATE_EVALUATION'
      WHEN actual_outcome IS DISTINCT FROM expected_outcome
        THEN 'ORACLE_MISMATCH'
      ELSE 'MATCH'
    END AS primary_check_result
FROM dq_monitor_pair_comparison
WHERE run_id='run-bad'
  AND (
    emitted_count<>1
    OR actual_outcome IS DISTINCT FROM expected_outcome
  )
ORDER BY canary_id,rule_id;
~~~

Expect **4 rows**:

| Canary | Rule | Expected | Actual | Count | Reason |
|---|---|---|---|---:|---|
| a02 | `CUSTOMER_PRESENT` | FAIL | PASS | 1 | `ORACLE_MISMATCH` / false PASS |
| a06 | `AMOUNT_NONNEG` | FAIL | PASS | 1 | `ORACLE_MISMATCH` / false PASS |
| a07 | `AMOUNT_NONNEG` | PASS | NULL | 0 | `MISSING_EVALUATION` |
| a08 | `AMOUNT_NONNEG` | PASS | PASS | 2 | `DUPLICATE_EVALUATION` |

When one pair suffers both duplication and an outcome mismatch, the query orders **duplicate** first as primary reason. In operations, record **all reasons** so a duplicate never hides a false PASS behind it.

### 12.3. Aggregating SLIs per Run

~~~sql
CREATE TEMP VIEW dq_monitor_run_kpis AS
SELECT
    run_id,
    COUNT(*) AS expected_pairs,
    COUNT(*) FILTER (
      WHERE emitted_count>0
    ) AS observed_pairs,
    COUNT(*) FILTER (
      WHERE emitted_count=0
    ) AS missing_pairs,
    COUNT(*) FILTER (
      WHERE emitted_count>1
    ) AS duplicate_groups,
    SUM(GREATEST(emitted_count-1,0))
      AS duplicate_extra_rows,
    COUNT(*) FILTER (
      WHERE emitted_count>0
        AND actual_outcome IS DISTINCT FROM expected_outcome
    ) AS oracle_mismatches,
    COUNT(*) FILTER (
      WHERE expected_outcome='FAIL'
        AND actual_outcome='PASS'
    ) AS false_passes,
    COUNT(*) FILTER (
      WHERE expected_outcome='PASS'
        AND actual_outcome='FAIL'
    ) AS false_failures,
    COUNT(*) FILTER (
      WHERE expected_outcome='FAIL'
        AND actual_outcome='FAIL'
    ) AS detected_bad_cases,
    COUNT(*) FILTER (
      WHERE expected_outcome='FAIL'
    ) AS expected_bad_cases
FROM dq_monitor_pair_comparison
GROUP BY run_id;
~~~

~~~sql
SELECT
    run_id,
    expected_pairs,observed_pairs,missing_pairs,
    duplicate_groups,duplicate_extra_rows,
    oracle_mismatches,false_passes,false_failures,
    detected_bad_cases,expected_bad_cases,
    ROUND(
      100.0*observed_pairs/
      NULLIF(expected_pairs,0),2
    ) AS pair_coverage_pct,
    ROUND(
      100.0*detected_bad_cases/
      NULLIF(expected_bad_cases,0),2
    ) AS negative_recall_pct
FROM dq_monitor_run_kpis
ORDER BY run_id;
~~~

| Run | Expected | Observed pairs | Missing | Dup groups | Extra rows | Mismatch | False PASS | False FAIL | Negative recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **run-bad** | 16 | 15 | **1** | **1** | **1** | **2** | **2** | 0 | **50%** |
| **run-good** | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | **100%** |

Pair coverage is **93.75%** for `run-bad` and **100%** for `run-good`. Both runs declared `SUCCESS`, yet **only `run-good` passes self-monitor controls**.

### 12.4. Detecting Unexpected Evaluations Outside the Expected Universe

A misspelled rule name, alien canary ID, or misrouted run ID will not show up in the `LEFT JOIN` above. Always check **actual entries outside the manifest**:

~~~sql
SELECT
    e.run_id,e.canary_id,e.rule_id,
    COUNT(*) AS unexpected_rows
FROM dq_monitor_evaluations AS e
LEFT JOIN dq_monitor_oracle AS o
  ON o.canary_id=e.canary_id
 AND o.rule_id=e.rule_id
WHERE o.canary_id IS NULL
GROUP BY e.run_id,e.canary_id,e.rule_id;
~~~

Demo output: **0 rows**. Production must verify `tenant`, `entity_grain`, `policy_version`, and `input_snapshot_id`—not just `canary_id/rule_id`. When an evaluator renames a rule, you see both a **missing expected rule** and an **unexpected new rule**: that is drift, not passing data.

### 12.5. Policy Version Mismatches and Conflicting Duplicates

~~~sql
SELECT e.run_id,e.canary_id,e.rule_id,
       e.policy_version,r.expected_policy
FROM dq_monitor_evaluations AS e
JOIN dq_monitor_runs AS r
  ON r.run_id=e.run_id
WHERE e.policy_version<>r.expected_policy;
~~~

Demo output: **0 rows**. Ensure the checker loads the right `policy_hash` at runtime; trusting a version string copied from the scheduler is unsafe if the worker holds stale config in memory.

~~~sql
SELECT run_id,canary_id,rule_id,
       COUNT(*) AS emission_count,
       COUNT(DISTINCT outcome) AS distinct_outcomes
FROM dq_monitor_evaluations
GROUP BY run_id,canary_id,rule_id
HAVING COUNT(*)>1;
~~~

Result: **`run-bad/a08/AMOUNT_NONNEG`** has two PASS emissions (`distinct_outcomes=1`). If `distinct_outcomes>1`, the same key holds **conflicting decisions**, demanding higher severity and blocking arbitrary selection for publication.

## 13. PostgreSQL: Self-Monitor Publication Gate

A scheduler `SUCCESS` is insufficient. The illustrative policy gate demands **all 16 pairs present exactly once, zero oracle mismatches, matching rule catalog, and on-time completion**.

~~~sql
SELECT
    r.run_id,
    r.declared_state,
    k.expected_pairs,
    k.observed_pairs,
    k.missing_pairs,
    k.duplicate_extra_rows,
    k.false_passes,
    k.false_failures,
    CASE
      WHEN r.declared_state<>'SUCCESS'
        THEN 'HOLD_RUN_STATE'
      WHEN r.completed_at IS NULL
        OR r.completed_at>r.due_at
        THEN 'HOLD_NOT_COMPLETED_ON_TIME'
      WHEN k.missing_pairs>0
        THEN 'HOLD_MISSING_CHECKS'
      WHEN k.duplicate_extra_rows>0
        THEN 'HOLD_DUPLICATE_CHECKS'
      WHEN k.oracle_mismatches>0
        THEN 'HOLD_GOLDEN_MISMATCH'
      ELSE 'SELF_MONITOR_PASS'
    END AS self_monitor_gate
FROM dq_monitor_runs AS r
JOIN dq_monitor_run_kpis AS k
  ON k.run_id=r.run_id
ORDER BY r.run_id;
~~~

Result:

~~~text
run-bad  SUCCESS  16  15  1  1  2  0  HOLD_MISSING_CHECKS
run-good SUCCESS  16  16  0  0  0  0  SELF_MONITOR_PASS
~~~

**Note:** `HOLD_MISSING_CHECKS` fires first due to `CASE` precedence, even while `run-bad` **also suffers duplicates and false PASSes**. Production should persist multi-reason correlation links so a prior condition never obscures the severity of false PASSes.

### 13.1. “Exactly One Row” Does Not Equal “One Valid Publishable Decision”

Even when `emitted_count=1`, a pair may still be unpublishable if:

- `outcome=UNKNOWN` or `NOT_EVALUATED` for a required final rule.
- `policy_version` or config hash mismatches.
- `input_snapshot_id` mismatches the run.
- `evaluated_at` passed the deadline or fell outside the window.
- `reference_snapshot_id` is stale.
- Output originated from an unapproved engine/build.
- Evidence path/reason is missing or mis-masked.
- Results lack sink ACKs (reading uncommitted transient state).

Track **emission coverage**, **valid evaluation coverage**, **final-decision coverage**, and **publication consistency** separately. The SQL gate above illustrates core principles, not a complete production framework.

## 14. Java 17: Independent Auditor for Checker Emissions

This example uses **pure JDK 17** with no JSON library because inputs are **already parsed evaluation event records**. It does not replace production SQL/Java checkers; it acts as an **independent monitor** auditing emitted results against **explicitly declared golden labels**.

Four design requirements:

1. Distinguish **expected pair count** from **emitted row count**.
2. Detect **missing, duplicate, unexpected, and policy-mismatched** records on the exact logical pair key.
3. Count false PASS and false FAIL against a separate oracle; missing labels never count as PASS.
4. Any **false PASS/duplicate/missing** in mandatory canaries triggers **`HOLD`** per demo policy.

### 14.1. `CheckerSelfMonitorDemo.java` Class

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class CheckerSelfMonitorDemo {
    static final String CUSTOMER = "CUSTOMER_PRESENT";
    static final String AMOUNT = "AMOUNT_NONNEG";
    static final String POLICY = "CANARY-DQ-V1";

    record Canary(
        String id, String customerId, BigInteger amountVnd
    ) {}

    record Pair(String canaryId, String ruleId) {}

    record Emission(
        String runId,
        String canaryId,
        String ruleId,
        String outcome,
        String policyVersion
    ) {
        Pair pair() {
            return new Pair(canaryId, ruleId);
        }
    }

    record Report(
        String runId,
        int expectedPairs,
        int emittedRows,
        int observedPairs,
        int missingPairs,
        int duplicateGroups,
        int duplicateExtraRows,
        int conflictingDuplicateGroups,
        int unexpectedPairs,
        int policyMismatches,
        int oracleMismatches,
        int falsePasses,
        int falseFailures,
        int expectedNegativeCases,
        int detectedNegativeCases
    ) {
        boolean healthy() {
            return expectedPairs == observedPairs
                && missingPairs == 0
                && duplicateGroups == 0
                && unexpectedPairs == 0
                && policyMismatches == 0
                && oracleMismatches == 0
                && expectedNegativeCases > 0
                && detectedNegativeCases == expectedNegativeCases;
        }

        String decision() {
            return healthy()
                ? "SELF_MONITOR_PASS" : "HOLD";
        }

        double pairCoveragePercent() {
            return expectedPairs == 0
                ? Double.NaN
                : 100.0 * observedPairs / expectedPairs;
        }

        double negativeRecallPercent() {
            return expectedNegativeCases == 0
                ? Double.NaN
                : 100.0 * detectedNegativeCases
                    / expectedNegativeCases;
        }
    }

    static List<Canary> canaries() {
        return List.of(
            new Canary("a01","C001",BigInteger.valueOf(100)),
            new Canary("a02",null,BigInteger.valueOf(50)),
            new Canary("a03","C003",BigInteger.valueOf(-10)),
            new Canary("a04","C004",BigInteger.valueOf(75)),
            new Canary("a05","C005",BigInteger.ZERO),
            new Canary("a06",null,BigInteger.valueOf(-5)),
            new Canary("a07","C007",BigInteger.TEN),
            new Canary("a08","C008",BigInteger.valueOf(20))
        );
    }

    // Explicit oracle, never invoking production checker code.
    static Map<Pair,String> oracle() {
        Map<Pair,String> result = new LinkedHashMap<>();

        result.put(new Pair("a01",CUSTOMER),"PASS");
        result.put(new Pair("a01",AMOUNT),"PASS");

        result.put(new Pair("a02",CUSTOMER),"FAIL");
        result.put(new Pair("a02",AMOUNT),"PASS");

        result.put(new Pair("a03",CUSTOMER),"PASS");
        result.put(new Pair("a03",AMOUNT),"FAIL");

        result.put(new Pair("a04",CUSTOMER),"PASS");
        result.put(new Pair("a04",AMOUNT),"PASS");

        result.put(new Pair("a05",CUSTOMER),"PASS");
        result.put(new Pair("a05",AMOUNT),"PASS");

        result.put(new Pair("a06",CUSTOMER),"FAIL");
        result.put(new Pair("a06",AMOUNT),"FAIL");

        result.put(new Pair("a07",CUSTOMER),"PASS");
        result.put(new Pair("a07",AMOUNT),"PASS");

        result.put(new Pair("a08",CUSTOMER),"PASS");
        result.put(new Pair("a08",AMOUNT),"PASS");

        return result;
    }

    static Emission result(
        String run, String canary, String rule, String outcome
    ) {
        return new Emission(
            run,canary,rule,outcome,POLICY);
    }

    static List<Emission> badRun() {
        String r = "run-bad";
        return List.of(
            result(r,"a01",CUSTOMER,"PASS"),
            result(r,"a01",AMOUNT,"PASS"),

            result(r,"a02",CUSTOMER,"PASS"),
            result(r,"a02",AMOUNT,"PASS"),

            result(r,"a03",CUSTOMER,"PASS"),
            result(r,"a03",AMOUNT,"FAIL"),

            result(r,"a04",CUSTOMER,"PASS"),
            result(r,"a04",AMOUNT,"PASS"),

            result(r,"a05",CUSTOMER,"PASS"),
            result(r,"a05",AMOUNT,"PASS"),

            result(r,"a06",CUSTOMER,"FAIL"),
            result(r,"a06",AMOUNT,"PASS"),

            result(r,"a07",CUSTOMER,"PASS"),
            // Missing a07 / AMOUNT.
            result(r,"a08",CUSTOMER,"PASS"),
            result(r,"a08",AMOUNT,"PASS"),
            result(r,"a08",AMOUNT,"PASS")
        );
    }

    // Generate a GOOD run from oracle purely for demonstration.
    // Production outputs must come from the real validator.
    static List<Emission> goodRun(Map<Pair,String> expected) {
        List<Emission> result = new ArrayList<>();
        for (Map.Entry<Pair,String> entry : expected.entrySet()) {
            Pair p = entry.getKey();
            result.add(
                result(
                    "run-good",
                    p.canaryId(),p.ruleId(),entry.getValue()
                )
            );
        }
        return List.copyOf(result);
    }

    static Report audit(
        String runId,
        Map<Pair,String> expected,
        List<Emission> emissions
    ) {
        Map<Pair,List<Emission>> byPair = new HashMap<>();
        int emittedRows = 0;
        int policyMismatches = 0;

        for (Emission e : emissions) {
            if (!runId.equals(e.runId())) {
                continue; // Ignore results from other runs.
            }
            emittedRows++;

            if (!POLICY.equals(e.policyVersion())) {
                policyMismatches++;
            }

            byPair.computeIfAbsent(
                e.pair(), key -> new ArrayList<>()
            ).add(e);
        }

        int duplicateGroups = 0;
        int duplicateExtraRows = 0;
        int conflictingDuplicateGroups = 0;
        int unexpectedPairs = 0;

        for (Map.Entry<Pair,List<Emission>> entry
             : byPair.entrySet()) {
            List<Emission> records = entry.getValue();

            if (!expected.containsKey(entry.getKey())) {
                unexpectedPairs++;
            }

            if (records.size() > 1) {
                duplicateGroups++;
                duplicateExtraRows += records.size()-1;

                Set<String> decisions = new HashSet<>();
                for (Emission e : records) {
                    decisions.add(e.outcome());
                }
                if (decisions.size() > 1) {
                    conflictingDuplicateGroups++;
                }
            }
        }

        int observedPairs = 0;
        int missingPairs = 0;
        int oracleMismatches = 0;
        int falsePasses = 0;
        int falseFailures = 0;
        int expectedNegativeCases = 0;
        int detectedNegativeCases = 0;

        for (Map.Entry<Pair,String> entry
             : expected.entrySet()) {
            String golden = entry.getValue();

            if ("FAIL".equals(golden)) {
                expectedNegativeCases++;
            }

            List<Emission> rows = byPair.get(entry.getKey());

            if (rows == null || rows.isEmpty()) {
                missingPairs++;
                continue;
            }

            observedPairs++;

            // Inspect only first outcome for mismatch diagnosis.
            // Duplicates still force HOLD, never arbitrary publish.
            String actual = rows.get(0).outcome();

            if (!golden.equals(actual)) {
                oracleMismatches++;
            }
            if ("FAIL".equals(golden)
                && "PASS".equals(actual)) {
                falsePasses++;
            }
            if ("PASS".equals(golden)
                && "FAIL".equals(actual)) {
                falseFailures++;
            }
            if ("FAIL".equals(golden)
                && "FAIL".equals(actual)) {
                detectedNegativeCases++;
            }
        }

        return new Report(
            runId,
            expected.size(),
            emittedRows,
            observedPairs,
            missingPairs,
            duplicateGroups,
            duplicateExtraRows,
            conflictingDuplicateGroups,
            unexpectedPairs,
            policyMismatches,
            oracleMismatches,
            falsePasses,
            falseFailures,
            expectedNegativeCases,
            detectedNegativeCases
        );
    }

    static void print(Report report) {
        System.out.printf(
            Locale.ROOT,
            "%s expected=%d emitted=%d observed=%d " +
            "missing=%d dup_groups=%d extra=%d " +
            "mismatches=%d false_pass=%d false_fail=%d " +
            "coverage=%.2f%% negative_recall=%.2f%% " +
            "decision=%s%n",
            report.runId(),
            report.expectedPairs(),
            report.emittedRows(),
            report.observedPairs(),
            report.missingPairs(),
            report.duplicateGroups(),
            report.duplicateExtraRows(),
            report.oracleMismatches(),
            report.falsePasses(),
            report.falseFailures(),
            report.pairCoveragePercent(),
            report.negativeRecallPercent(),
            report.decision()
        );
    }

    public static void main(String[] args) {
        Map<Pair,String> expected = oracle();

        if (canaries().size() != 8 || expected.size() != 16) {
            throw new AssertionError(
                "Golden fixture or required rule catalog changed");
        }

        Report bad = audit("run-bad",expected,badRun());
        Report good = audit(
            "run-good",expected,goodRun(expected));

        print(bad);
        print(good);

        if (bad.emittedRows()!=16
            || bad.observedPairs()!=15
            || bad.missingPairs()!=1
            || bad.duplicateExtraRows()!=1
            || bad.oracleMismatches()!=2
            || bad.falsePasses()!=2
            || bad.healthy()) {
            throw new AssertionError(
                "Broken checker should be detected");
        }

        if (good.emittedRows()!=16
            || good.observedPairs()!=16
            || !good.healthy()) {
            throw new AssertionError(
                "Healthy checker should pass");
        }
    }
}
~~~

### 14.2. Expected Output

~~~text
run-bad expected=16 emitted=16 observed=15 missing=1 dup_groups=1 extra=1 mismatches=2 false_pass=2 false_fail=0 coverage=93.75% negative_recall=50.00% decision=HOLD
run-good expected=16 emitted=16 observed=16 missing=0 dup_groups=0 extra=0 mismatches=0 false_pass=0 false_fail=0 coverage=100.00% negative_recall=100.00% decision=SELF_MONITOR_PASS
~~~

**Program limitations:** Java audits two simulated result lists; it **does not connect to a production checker**, read raw data from Kafka/PostgreSQL, or test external Alertmanager/master references. Here `run-good` is generated from the oracle strictly to verify the **reconciliation function itself**; production must ingest evaluation rows from the **real checker**, keep the oracle independent, bind source/canary identities, and forbid unreviewed golden-label edits.

### 14.3. Production Extensions

- Store run metadata and expected manifests in an access-restricted store.
- Read an immutable evaluation ledger rather than a dashboard cache.
- Enforce `(run_id,entity_key,rule_id,policy_version)` uniqueness at the canonical sink or deduplicate transactionally.
- Validate `outcome` against allowed enums and `reason_code` against rule definitions; unexpected values must HOLD.
- Count `unknown`, `not_evaluated`, and `stale` separately from PASS/FAIL.
- Verify `engine_build_id`, `loaded_rule_hash`, `input_snapshot_id`, and `reference_snapshot_id` against manifests.
- Audit **conflicting duplicate decisions** rather than arbitrarily publishing the first row.
- Exclude labeled synthetic canaries from production populations.
- Route monitor outputs into a protected alerting pipeline measuring delivery and acknowledgment.
- At large scale, distribute checks via keyed tables/checkpoints rather than retaining all canary/production evaluations permanently in an in-memory `Map`.

## 15. Beyond Canaries: Independent Monitoring of Inputs, Rules, and Outputs

Canaries prove a checker recognizes **predefined test cases**. They do not prove all production inputs were read or every rule covers every real-world edge case. Add three reconciliations.

### 15.1. Source → Checker: Reconciling Input Volume

A batch source carries a manifest:

~~~text
source = ORDER_API
tenant = T1
business_date = 2026-12-09
manifest_version = 7
expected_files = 8
expected_records = 100000
checksum_index = sha256-index-v7
source_closed = TRUE
~~~

If the checker reports `records_processed=99500`, investigate the **500 unprocessed input records**, even if all 99,500 PASSed. Those 500 records are not necessarily “invalid”—causes include missing partitions, schema parse exceptions, throttling, permissions, or skipped checkpoints. Track:

\[
\mathrm{InputCoverage}=
\frac{\mathrm{distinctSourceRecordsAcknowledgedByChecker}}
{\mathrm{expectedSourceRecords}}
\]

with `expectedSourceRecords` taken from an **independent manifest/source authority**. The denominator becomes final only once source closure/watermarks are confirmed; until then display `PROVISIONAL/PENDING`.

Reconcile **beyond raw row counts**. Dropping the first 500 records while reading the last 500 twice still sums to 100,000. Compare **source ID sets, partition offsets/ranges, payload hashes, or Merkle/digest proofs** where scale and security permit.

### 15.2. Input → Required Rule Evaluations

Applicable rules can vary per entity:

~~~text
order 123:
    COMPLETENESS_CUSTOMER_ID     required
    VALIDITY_TOTAL_AMOUNT        required
    CONSISTENCY_ORDER_TOTAL      required
    REFERENTIAL_CUSTOMER_MASTER  required
    TIMELINESS_EVENT_AT          required

order 124 (correction event):
    COMPLETENESS_CUSTOMER_ID     required
    VALIDITY_TOTAL_AMOUNT        required
    CONSISTENCY_ORDER_TOTAL      not_applicable
    REFERENTIAL_CUSTOMER_MASTER  required
    TIMELINESS_EVENT_AT          required
~~~

Expected evaluation count is not always `records × total_catalog_rules`. The true formula is:

\[
E_{\mathrm{required}}
=\sum_{e\in\mathrm{EligibleEntities}}
|\mathrm{RequiredApplicableRules}(e,\mathrm{policyVersion})|.
\]

The 8×2 suite is simple because **both rules apply to all 8 canaries**. Production needs an **applicability manifest** keyed by entity type, business context, and policy version. Report both `NOT_APPLICABLE` and `NOT_EVALUATED` so denominators never grow or shrink invisibly.

### 15.3. Evaluation Ledger → Metrics Store → Downstream

A pipeline may emit 100,000 evaluation events yet persist only 99,800 into the quality mart. Check:

- Source-ledger identity/sequences and expected sink commits.
- Sink/outbox acknowledgments, transactions/versions, and watermarks.
- Distinct logical key counts per run/policy.
- Rows rejected by constraints, dead-lettered, or broken by schema drift.
- Independent checksum/aggregation recomputation.
- Dashboard query freshness and filter correctness.
- Downstream application/projection reconciliation.
- Difference between **decided and published** vs. **evaluated yet uncommitted**.

For example, committing PASS while dropping its linked finding during a partial failure leaves dashboards missing proof. Use **transactional outboxes**, atomic sink commits, or idempotent reconciliation/replay; never claim “exactly once” merely because a broker advertises delivery semantics.

## 16. Monitoring Rule Catalog and Policy/Config Drift

Many incidents stem not from bad algorithms, but from **rules never executing**:

- Rule disabled during deployment via a bad flag.
- Rule renamed while dashboards still group by the old ID.
- Threshold configs loaded from a stale cache.
- Rule mapped to the wrong source/tenant/partition.
- Null behavior flipped from `IS NULL` to `= NULL`.
- Query filters `WHERE valid_amount` before counting invalid rows.
- Reference snapshot drifted as-of, breaking accuracy checks.
- Parser shifted a field path so the UDF reads NULL yet returns PASS.

### 16.1. Using Manifests/Hashes to Catch Config Drift

An expected rule manifest contains:

~~~text
catalog_version=2026.12
source=SALES_API
tenant_scope=T1
rule_id=CUSTOMER_PRESENT
enabled=TRUE
mandatory=TRUE
applicable_grains=[ORDER]
rule_semantics_hash=sha256-...
configured_threshold=NONBLANK
null_policy=FAIL
unknown_policy=HOLD
effective_from=2026-12-09T00:00:00+07:00
owner=DataQualityTeam
~~~

At startup and runtime, checkers emit **`loaded_config_hash`**, **`rule_catalog_version`**, **`engine_build_id`**, and **source partition scope**. The monitor cross-checks these against the expected manifest from an independent control plane. Never rely on a process self-reporting `enabled=true` as proof a rule executed: verify **key-level evaluation evidence**.

### 16.2. Canaries Must Cover Real Policies

If production runs 200 rules while canaries test only 2, `100% golden accuracy` over those two **proves nothing about the other 198**. Build a risk-driven canary suite:

| Rule Group | Required Canaries | Priority |
|---|---|---|
| Required field / null semantics | Positive nonblank, negative NULL/empty/blank | High |
| Numeric type/range | 0, -1, min/max, decimals, numeric strings | High |
| Cross-field totals | Exact match, 1 VND mismatch, missing input | High |
| Uniqueness | Duplicate key, idempotent redelivery | High |
| Reference integrity | Exists, absent, master outage | High |
| Timeliness | On time, late, missing `eventAt`, stale watermark | High |
| Distribution/anomaly | Stable cohort, injected outlier, missing baseline | Risk-based |
| Security/privacy | Malformed/oversized input, unauthorized fields | Risk-based |

Track **`canary_suite_version`** and **critical rule coverage**. Outdated negative canaries misaligned with new policies cause false alarms; update oracles via independent review rather than copying production actuals.

## 17. SLIs/SLOs for the Checking System Itself

Key SLIs you can design:

| SLI | Formula | Risk If Viewed Alone |
|---|---|---|
| Input acceptance | Distinct accepted source IDs / manifest IDs | Accepted does not prove checked |
| Required-pair coverage | Pairs with evaluation / expected pairs | Emitted results may still be wrong |
| Golden negative recall | Negative canaries marked FAIL / evaluated negative canaries | Dropping missing controls fakes perfection |
| Golden positive acceptance | Positive canaries marked PASS / expected positive canaries | May ignore negative controls |
| Missing pair count | Required pairs lacking events | Never infer solely from emitted row count |
| Duplicate extra count | Total extra emissions per logical key | Duplicate outcomes might still conflict |
| Outcome consistency | `1 − mismatch / oracle-evaluable pairs` | Requires independent oracle |
| Freshness | Age of **latest required completed window** | Job heartbeat does not equal data age |
| Reference freshness | Age/validity of applied snapshot | Fresh reference is not automatically accurate |
| Alert delivery latency | `delivered − fired` | Delivered alert might remain unacknowledged |
| Rule execution latency | p95/p99 per rule/cohort | Slow runs cause timeouts/skips |
| Publish reconciliation | Committed outputs / expected final decisions | Could publish wrong results |

### 17.1. Illustrative SLO Policy, Not Universal Constants

A payment platform might choose **strict risk controls**:

~~~text
canary_false_passes == 0                   # hard gate
canary_false_failures == 0                 # required suite
required_pair_coverage == 100%            # at window close
duplicate_conflicting_decisions == 0
loaded_policy_hash == approved_policy_hash
latest_required_run_on_time == TRUE
reference_health != BLOCKING_UNKNOWN
alert_delivery_probe_recent == TRUE
~~~

These thresholds are **illustrative**, not defaults for every organization. Non-blocking monitoring or lower-tier sources may allow retry windows prior to HOLD. Yet **never convert `UNKNOWN` into PASS to hit an SLO target**.

### 17.2. Freshness Requires Schedules and As-Of Context

Suppose the 09:00 evaluation window is due by 09:03. At **09:04**:

- 09:00 run finished at 09:01 with all required pairs → **on time**.
- Only 08:00 exists despite an active process heartbeat → **09:00 window missing**, not a freshness PASS.
- 09:00 run persisted results at 09:01 yet dashboard cache shows 08:00 → **stale dashboard**.
- 09:00 closed before source-close watermark → check **watermark/source contract**; may lack basis for finality.

For periodic batch, measure latency and freshness against **committed schedules/windows**. For streaming, use **event-time watermarks, processing-time lag, and late-arrival policies**—never replace event time with ingest time when judging business timeliness.

### 17.3. Alerts Should Not Rely Solely on Percentages

One false PASS on a monetary canary can be **critical even at huge denominators**. Conversely, 1/1 canary failure in a one-sample suite carries completely different statistical uncertainty than 1/1,000. Combine:

- **Absolute critical counts** (false PASS, missing rules).
- Numerators/denominators and minimum sample sizes.
- Severity and affected rule/source/tenant scope.
- Historical baselines once versions stabilize.
- Time since first failure and detection latency.
- Outcome of the latest truly completed run.
- Mute/silence ownership and expiration.
- Audited publish/hold actions.

**A passing canary never proves the entire population PASSes**; it serves as an **early indicator** paired with reconciliation and shadow testing.

## 18. Distinguishing Source Defects from Checker Defects

| Observation | Likely Source Data Issue | Likely Checker Issue | What to Reconcile |
|---|---|---|---|
| DQ fail rate rises | Producer sends more genuine defects | Rule threshold changed / bug | Raw samples + policy hash + reference |
| Fail rate suddenly drops to 0 | Producer fixed upstream | Rule disabled or missing input | Required-pair coverage + negative canaries |
| Missing partitions increase | Source failed to deliver | Ingestion skipped partition | Broker/source manifests |
| Negative canary PASSes | Canary oracle outdated/invalid | Broken predicate/dispatch | Independent review + replay |
| Positive canary FAILs | Golden label outdated | False rejection / strict schema drift | Contract version + expectations |
| Evaluations drop while inputs stay flat | Contract-backed applicability shift | Rule unscheduled / sink loss | Rule applicability manifest |
| Dashboard 100% PASS, ledger FAILs | Mart/dashboard cache/filter | Metric aggregation bug | Recompute from ledger |
| Replay result flips | Source reference snapshot shifted | Non-determinism / version drift | Pin input/reference/policy |
| Same logical pair holds PASS and FAIL | Unversioned correction | Retries / races / conflicting writes | Run/snapshot/policy identity |
| Alerts silent despite incidents | Severity below alert threshold | Broken route / mute / counter bug | Synthetic delivery probe |

**Never blame every spike in errors on “worse data”.** Fixing a false-PASS bug simply surfaces previously missed defects. Conversely, higher pass rates never mean cleaner data if the checker lost detection ability. Correlate **deploy dates, policy/version hashes, source distributions, oracle outcomes, and coverage**.

### 18.1. Contradictory Signals to Investigate First

- `quality_pass_rate=100%` while `required_pair_coverage<100%`.
- `quality_findings=0` while negative canary returns `PASS`.
- `job_status=SUCCESS` while persisted sink evaluations fall short of manifest.
- `dashboard_latest_at` is fresh while `underlying_input_snapshot_id` is stale.
- `replay outcome` shifts despite identical input hash, policy hash, and reference snapshot.
- Corrected/late input arrived without generating a new evaluation version.
- `alert_fired` exists without `delivery_ack` or valid silence TTL.

These are **self-monitor invariant violations**: investigate them before interpreting any source quality KPI.

## 19. Runbook: When the Quality Checking System Flags Itself

A `SELF_MONITOR_FAIL` alert must drive **concrete actions**, not merely sit as a red tile on a dashboard.

### 19.1. Sequential Response Steps

| Step | Responsible Party | Action | Evidence to Preserve |
|---|---|---|---|
| **1. Confirm signal** | DQ on-call | Verify run ID, rule, scope, time, canary/reconciliation failure | Alert ID, `first_seen`, summary |
| **2. Bound blast radius** | DQ + Data Platform | Identify impacted sources/tenants/partitions/policies | Source IDs, offsets, windows, policy hash |
| **3. Protect downstream** | Data owner + Incident lead | HOLD or restrict publication per risk policy | Decision, approval, consumer scope |
| **4. Gather evidence** | Platform engineer | Raw hashes, manifests, evaluation ledger, exceptions, config diffs | Immutable snapshots |
| **5. Run cross-checks** | DQ engineer | Golden replay, SQL/Java shadow runs, source/ledger reconciliation | Key-level expected vs. actual |
| **6. Isolate root cause** | Rule owner + Platform | Locate fault in code/config/registry/reference/sink/alerting | Root cause and change ID |
| **7. Controlled recovery** | Pipeline owner | Fix/rollback, pass canary suite, revalidate impacted records | New run/evaluation version |
| **8. Reconcile republication** | Data owner | Restate/quarantine, verify downstream ACKs, close incident | Lineage, publication version, approval |

### 19.2. Specific Procedure for Critical False PASSes

When an intentionally defective **negative canary PASSes**, do not immediately flip all source records to FAIL. Instead:

1. Mark **`checker health=UNTRUSTED`** for the impacted scope.
2. If the rule governs critical gates (finance, identity, compliance), **block dependent decisions/publications** per policy.
3. Preserve raw inputs, policy/config snapshots, and the evaluation ledger; never tamper with evidence to paint dashboards green.
4. Trace propagation: identify the commit/build, sources/tenants, and evaluations using the faulty predicate.
5. Run shadow rules / independent validators on samples and the full impacted scope where feasible.
6. Record a **new evaluation run** capturing revalidation reason, fresh outcomes, and links to prior results.
7. If downstream acted on false PASSes, run **impact assessment and business compensation/retraction/restatement**.
8. Reopen the gate only after negative/positive canaries, reconciliation, and sink ACKs pass.

**Never auto-flip all PASSes to FAIL:** that creates false rejections and obscures provenance. Where proof is missing, set `UNVERIFIED/UNKNOWN` (or equivalent) rather than falsely accusing source data.

### 19.3. Specific Procedure for Missing / Duplicate Evaluations

If an input manifest lists records absent from checker evaluations:

- Inspect ingestion, partitions, and offsets first.
- Check applicability policy/version: was the rule **genuinely mandatory** for those records?
- Inspect scheduler/job states, exceptions, and checkpoints.
- Inspect sink transactions, message acknowledgments, and dead-letter queues.
- Verify output belongs to the right run ID and snapshot rather than backfilling from old runs.
- Requeue/revalidate with explicit idempotency keys and run versions.
- Verify unique pair coverage post-reprocessing.

For duplicates, classify **same-outcome retry**, **conflicting run writes**, or **two valid evaluations across versions**. Never “just keep the latest by timestamp” without source authority rules and audit trails.

## 20. Testing the Self-Monitor Itself

A self-monitor cannot be trusted if never tested against controlled faults. **Test the detector**, not just quality rules.

| Fault Injected Into Test Environment | Required Self-Monitor Response |
|---|---|
| Disable a mandatory rule | Missing pairs / policy hash mismatch |
| Force checker to always return PASS | Negative canary false PASS, HOLD |
| Force checker to always return FAIL | Positive canary false FAIL, HOLD |
| Drop one canary input before validator | Input manifest mismatch |
| Drop one evaluation event at sink | Missing required pair |
| Duplicate one evaluation emission | Duplicate group + extra row |
| Emit PASS then FAIL for same key | Conflicting duplicate |
| Route output to wrong run ID | Missing current-run pair + unexpected-run event |
| Load stale policy version | Policy mismatch |
| Freeze dashboard cache on prior window | Dashboard freshness violation |
| Induce registry/master outage | Accurate `UNKNOWN` reason, zero false PASS |
| Mix tenant/partition scopes | Scope/hash/manifest reconciliation failure |
| Break test alert receiver | Delivery failure + escalation |
| Set indefinite alert mute | Expired/unauthorized silence violation |
| Send oversized/deep JSON payload | Clear `LIMIT_EXCEEDED`, no silent drop |
| Delay sink commit past job SUCCESS | Run incomplete / publish reconciliation failure |
| Deploy semantic code edit keeping rule name | Rule hash/diff + golden mismatch |

**Never inject faults directly into live customer production data** without strict isolation and approval. Synthetic controls require `synthetic=true`, dedicated canary namespaces/tenants, audits, rate limits, and **must never trigger real payments, emails, invoices, or customer creation**.

### 20.1. Property-Based and Mutation Testing for Validators

Key invariants to assert:

- Increasing `amount_vnd` from 0 to positive still PASSes `AMOUNT_NONNEG`.
- Changing amount from 0 to -1 must flip `PASS → FAIL`.
- Changing nonblank customer to NULL/blank must flip `PASS → FAIL`.
- Permuting record order leaves logical-key outcomes unchanged.
- Retrying the same key never increments unique evaluated pair counts.
- Dropping a required evaluation always lowers coverage; duplicates never compensate.
- Changing mandatory policy/snapshot IDs isolates evaluation scopes cleanly.
- Missing negative canaries never count as true positives.
- Unknown references never coerce into PASS.
- SQL and Java monitors must agree on **counts and key sets** over matching input snapshots.

Limitation of property tests: if the oracle derives from the very production function being mutated, both break together. Maintain at least one **human-reviewed golden suite** independent of implementation.

### 20.2. How Sentinel Injection, Replay, Shadowing, and Chaos Differ

- **Sentinel/canary injection:** checks whether the live pipeline catches known cases.
- **Golden replay:** runs a candidate build/policy over historical positive/negative corpora against fixed labels.
- **Shadow evaluation:** runs an alternative implementation over the same snapshot and compares outcomes/evidence.
- **Chaos experiments:** induces controlled failures in schedulers, caches, networks, sinks, or alert routes to prove detection and recovery.
- **Mutation testing:** deliberately mutates rule predicates in test suites (e.g., flipping `amount>=0`) to verify tests kill the mutant.

No single technique replaces the others. Canaries can pass while production drops a partition; shadow runs agree erroneously if reading the same pre-filtered input; heartbeats stay green while sinks drop rows.

## 21. Designing Alerts to Prevent Both Silence and Alert Storms

### 21.1. Grouping Severity by Impact

| Illustrative Severity | Condition | Response |
|---|---|---|
| **SEV1 / Critical** | False PASS on mandatory financial canary rule; wrong monetary publish | Hold impacted publication, page owner |
| **SEV2 / High** | Missing required evaluations post-cutoff, conflicting duplicates, policy hash drift | On-call triage, quarantine/replay |
| **SEV2 / High** | Broken alert delivery, silent self-monitor signal | Secondary control / escalation |
| **SEV3 / Warning** | Stale dashboard while ledger is healthy, rising latency | Investigate within SLA |
| **Info** | Optional rule enabled per approved change plan | Audit / update baseline |

These are **illustrative priorities**, not universal severity standards. Each owning organization defines what constitutes financial harm, legal exposure, or customer blocking.

### 21.2. Deduplication and Correlation

When a single sink outage triggers 8,000 missing-pair alerts, maintain:

- **Incident key** by source, environment, run/window, failure class, and impacted dependency.
- Total affected entities/pairs, not just one sample ID.
- Full evidence retention: every finding remains in the audit ledger.
- Reasonable alert deduplication windows, escalating on volume/severity growth.
- Fingerprints free of PII or raw payloads.
- Recovery notifications once signals and coverage stabilize.
- Audited silences storing reason, owner, `created_at`, `expires_at`, and approval.

**Never deduplicate by rule ID alone across tenants/sources** when doing so conflates multi-domain outages; keep explicit scopes.

### 21.3. Separating “Defect Caught” from “Control Broken”

When a negative canary is flagged FAIL, that is **accurate—the checker is healthy**, not a customer-facing incident. Conversely, a negative canary returning PASS is a checker failure. Separate routing channels:

~~~text
synthetic_canary_result -> self-monitor oracle comparator
production_rule_result  -> business quality findings
self_monitor_incident   -> platform/DQ on-call
business_dq_incident    -> data owner/producer
publish_hold_decision   -> downstream data contract owner
~~~

Intentionally bad canaries must never inflate production fail rates or open fake data-quality incidents; they exclusively test the checker.

## 22. Lineage, Security, and Trustworthiness of the Control Plane

A self-monitor can be neutralized if one person or pipeline can alter **rules**, **oracles**, **monitors**, and **dashboards** without audit trails.

### 22.1. Operational Principles

- **Separation of duties:** whoever deploys checkers cannot unilaterally rewrite golden labels and silence alerts.
- **Immutable raw/evaluation evidence:** retain input hashes, policy hashes, run IDs, source IDs, and versions.
- **Golden review:** modifying oracle labels demands peer review, tickets, and rationale—never copy actuals to expected.
- **Independent alerting channel:** at least one alert path independent of the metrics store/job being monitored.
- **Synthetic isolation:** canaries contain zero real PII, trigger zero real side effects, and obey explicit TTLs/retention.
- **Scope-aware secrets:** monitors access necessary metadata only; never log raw tokens, passwords, or sensitive identifiers.
- **Tamper evidence:** config/threshold edits, silences, and publication decisions preserve audit histories.
- **High availability:** losing one monitor instance never defaults data to PASS; rely on heartbeats and secondary checks.
- **Controlled fail-open/fail-closed:** explicitly approved per workflow, never accidental code defaults.
- **Recovery drills:** regularly test restores and replays rather than trusting unverified backups.

### 22.2. Risk of Self-Reference

Anti-pattern example:

~~~sql
-- Methodologically broken: using actual results as expected.
SELECT
   COUNT(*) FILTER (WHERE outcome='PASS')
     = COUNT(*) AS checker_is_healthy
FROM quality_rule_results;
~~~

This query returns TRUE whenever **existing rows all PASS**, even if every violation was dropped or other records never arrived. It validates neither expected inputs, missing rules, nor false PASSes.

A sound monitor must be able to **falsify** “the checker is healthy” using evidence not generated by the checker itself. That is the practical meaning of **observability** and **falsifiability** in data quality control.

### 22.3. Limits of Canary Conclusions

Even when `run-good` PASSes, never declare the entire production engine 100% bug-free. Canaries test predefined scenarios; bugs can still lurk in Unicode, huge volumes, timezones, race conditions, cross-record joins, or rules outside the suite. Accurate health statements read:

> **Evidence confirms the checker satisfied mandatory canary and coverage checks for this specific snapshot, rule suite, and timestamp**—not a blanket guarantee for all future data and rules.

Maintain a **risk-based coverage map**, periodic historical replays, shadow checks, and incident-driven regression expansion.

## 23. Practice Exercise: Self-Checking Another Validator

A new system executes **5 canary records** and **3 required rules** under policy `CONTROL-V2`:

- `CUSTOMER_PRESENT`: customer present, non-NULL/non-blank.
- `AMOUNT_NONNEG`: amount non-NULL and non-negative.
- `EVENT_AT_OFFSET`: timestamp carries a valid timezone offset.

All rules apply to every canary in run `run-X`. The independent control oracle approves:

| Canary | `CUSTOMER_PRESENT` | `AMOUNT_NONNEG` | `EVENT_AT_OFFSET` |
|---|---|---|---|
| **b01** | PASS | PASS | PASS |
| **b02** | **FAIL** | PASS | PASS |
| **b03** | PASS | **FAIL** | PASS |
| **b04** | PASS | PASS | **FAIL** |
| **b05** | **FAIL** | **FAIL** | PASS |

The checker emits:

| Canary | `CUSTOMER_PRESENT` emitted | `AMOUNT_NONNEG` emitted | `EVENT_AT_OFFSET` emitted |
|---|---|---|---|
| b01 | PASS | PASS | PASS |
| b02 | **PASS** | PASS | PASS |
| b03 | PASS | FAIL | PASS |
| b04 | PASS | PASS | **No result** |
| b05 | FAIL | **PASS** | PASS, PASS |

Operators report job `SUCCESS`. Zero `UNKNOWN` or `NOT_EVALUATED` rows exist in emitted outputs, and no unexpected rule IDs appear in the fixture.

### 23.1. Questions

1. How many expected record-rule pairs exist in one run?
2. How many PASS and FAIL outcomes exist in the oracle?
3. How many raw evaluation rows did the checker emit?
4. How many distinct observed pairs exist?
5. How many required pairs are missing? Name the exact key.
6. How many duplicate groups and extra duplicate rows exist?
7. Why can counting raw emitted rows yield wrong coverage conclusions?
8. Compute pair coverage over distinct expected keys.
9. Identify every false PASS and its corresponding rule.
10. Are there any false FAILs?
11. How many true violations did the checker detect?
12. How many negative oracle cases received a result vs. no result?
13. Compute defect-detection recall over **negative oracle cases having results**.
14. Compute detected-bad coverage over **all negative oracle cases**, including the missing pair.
15. Compute the false PASS rate among **negative oracle cases having results**.
16. Compute the checker's raw emitted PASS share and explain its limitations.
17. Construct the confusion matrix, preserving a separate missing column.
18. Is job `SUCCESS` sufficient to open the publish gate? Why?
19. What detection recall on negative canaries does an always-PASS checker achieve?
20. Sketch SQL to count missing expected pairs without `INNER JOIN`.
21. Sketch SQL to count duplicate extras per logical key.
22. If one pair emits both PASS and FAIL, how should it be handled?
23. If `run-X`'s rule catalog loads only two of the three rules, which independent signal catches it?
24. If a customer master outage turns 1,000 evaluations into `UNKNOWN`, should those 1,000 records be called defective?
25. While a source partition remains unclosed, at what point should completeness be judged?
26. If dashboards show rising quality pass rates while negative canaries start returning PASS, where should you investigate?
27. If one source ID spans two valid runs after an authorized correction, is that duplicate evaluations?
28. List 12 mandatory metadata fields to revalidate outputs six months later.
29. Name six faults you can inject to test the self-monitor without causing production side effects.
30. Outline a minimal runbook when a negative payment-rule canary PASSes.
31. Distinguish `UNKNOWN`, `NOT_EVALUATED`, and **absent evaluation row**.
32. Why is using the same checker UDF to compute expected labels unreliable?
33. If canaries are small and cover only non-negative amounts, can you declare the whole DQ system sound?
34. Explain how to test **alert delivery** separately from rule predicates.
35. Identify which layers need reconciliation if broker input counts match yet dashboards miss 2% of evaluations.

## 24. Suggested Answers and Analysis

**Question 1.** Each of five canaries requires three rules: \(5\times3=\boxed{15}\) expected pairs.

**Question 2.** Oracle FAILs on b02 CUSTOMER, b03 AMOUNT, b04 EVENT_AT, b05 CUSTOMER, and b05 AMOUNT: **5 FAIL**, leaving **10 PASS**.

**Question 3.** Checker emits b01=3, b02=3, b03=3, b04=2, b05=4, totaling **15 emitted rows**.

**Question 4.** Among 15 emitted rows, `b05 EVENT_AT_OFFSET` repeats twice, leaving **14 distinct observed pairs**.

**Question 5.** Missing **1 pair** `(b04,EVENT_AT_OFFSET)`; this happens to be an unevaluated negative oracle case.

**Question 6.** There is **1 duplicate group** `(b05,EVENT_AT_OFFSET)` with 2 emissions: **1 extra row**.

**Question 7.** Because emitted count = 15 coincidentally matches expected count = 15, as one duplicate row masked one missing pair. Compare **key sets**, never just `COUNT(*)`.

**Question 8.** Pair coverage \(14/15=\boxed{93.33\%}\). Coverage is incomplete despite job `SUCCESS`.

**Question 9.** **Two false PASSes**: b02 `CUSTOMER_PRESENT` (oracle FAIL, checker PASS) and b05 `AMOUNT_NONNEG` (oracle FAIL, checker PASS).

**Question 10.** Zero false FAILs among evaluated pairs, since no golden PASS returned FAIL.

**Question 11.** The checker detected **2 true violations**: b03 `AMOUNT_NONNEG` and b05 `CUSTOMER_PRESENT`.

**Question 12.** Out of 5 negative oracle cases, **4 have results** (**2 detected**, **2 false PASS**) and **1 is missing** (`b04 EVENT_AT_OFFSET`). Missing is neither false PASS nor true detection.

**Question 13.** Conditional negative recall across the 4 negative cases with results:

\[
\frac{2}{2+2}=\boxed{50\%}.
\]

Note this ratio **excludes the unchecked negative canary**.

**Question 14.** End-to-end detected-bad coverage over the entire negative oracle population:

\[
\frac{2}{5}=\boxed{40\%}.
\]

This stricter **end-to-end** SLI should appear alongside conditional recall rather than swapping their names.

**Question 15.** False PASS rate among **four evaluated negative cases** \(=2/4=\boxed{50\%}\). If reporting \(2/5=40\%\), explicitly label it **false-PASS fraction over all expected negative pairs**, never substituting for the conditional rate because 1 pair was missing.

**Question 16.** The checker emitted **13 PASS** and **2 FAIL** over 15 emitted rows, so raw emitted PASS share is \(13/15\approx\boxed{86.67\%}\). It **does not measure production source DQ**, ignores missing coverage, and double-counts `b05 EVENT_AT_OFFSET`.

**Question 17.** Confusion matrix by unique pairs:

| Oracle / Checker | Checker FAIL | Checker PASS | Missing |
|---|---:|---:|---:|
| Oracle FAIL (5) | 2 TP | 2 FN | 1 |
| Oracle PASS (10) | 0 FP | 10 TN | 0 |

Keep missing separate rather than folding into TN or FP; duplicate pair b05 compares against the oracle once and raises a duplication error separately.

**Question 18.** **No.** Job success guarantees neither coverage, correctness, nor uniqueness. `run-X` has one missing pair, one duplicate, and two false PASSes, so mandatory-rule health gates must report HOLD/DEGRADED.

**Question 19.** An always-PASS checker detects **0** negative canaries, yielding **0%** defect recall on a populated negative oracle—while still reporting “100%” pass rates.

**Question 20.** SQL sketch:

~~~sql
SELECT e.canary_id,e.rule_id
FROM expected_pairs AS e
LEFT JOIN (
  SELECT DISTINCT canary_id,rule_id
  FROM emitted_results
  WHERE run_id='run-X'
) AS a
  ON a.canary_id=e.canary_id
 AND a.rule_id=e.rule_id
WHERE a.canary_id IS NULL;
~~~

Tables here are exercise sketches; complete runnable code for a01–a08 sits in Sections 10–13. Using `INNER JOIN` would hide missing rows.

**Question 21.** Key each emission by `(run_id,canary_id,rule_id,policy_version)` under consistent policies:

~~~sql
WITH per_key AS (
  SELECT run_id,canary_id,rule_id,policy_version,
         COUNT(*) AS n
  FROM emitted_results
  GROUP BY run_id,canary_id,rule_id,policy_version
)
SELECT
  COUNT(*) FILTER (WHERE n>1) AS duplicate_groups,
  SUM(GREATEST(n-1,0)) AS duplicate_extra_rows
FROM per_key
WHERE run_id='run-X';
~~~

Never merge two distinct valid correction runs into one duplicate count.

**Question 22.** That is a **conflicting duplicate**: keep both rows, hold publication or resolve via an approved post-investigation rule comparing input hashes, snapshots, policies, and transactions. Never blindly pick the latest timestamp without authority rules.

**Question 23.** An independent rule manifest declares three mandatory rule IDs; inspecting loaded rule IDs/hashes or the expected record-rule pair universe immediately flags the missing third rule. Heartbeats cannot confirm catalog completeness.

**Question 24.** No. Master outage yields **`UNKNOWN`** on reference accuracy checks; evidence is insufficient to declare records invalid. Increment `UNKNOWN` counts, retry within SLA, and hold quality gates if references are mandatory.

**Question 25.** Judge based on **source close/watermarks and event-time cutoffs**; prior to sealing report `PROVISIONAL`/`PENDING`. Past SLA with gaps, score timeliness/completeness per contract; late arrivals require a new evaluation version.

**Question 26.** Treat **false PASS** as an acute checker hazard: inspect predicates, config hashes, policy versions, filtering predicates, and downstream publications before claiming source quality improved.

**Question 27.** Not necessarily: if `run_id/input_snapshot_id/policy_version` differ due to an authorized correction, those are **two evaluation versions**. True duplicates are multiple emissions for the **same logical check key within the same run/version**.

**Question 28.** Examples: `run_id`, `source_system`, `tenant_id`, `source_record_id`, `entity_key`, `rule_id`, `policy_version`, `loaded_config_hash`, `engine_build_id`, `input_snapshot_id`, `raw_payload_hash`, `reference_snapshot_id`, `outcome`, `reason_code`, `evaluated_at`, `published_at`, `manifest_version`, `run_window`, `evaluation_version`, `alert_id`, and `approval`.

**Question 29.** Examples: drop a canary input; disable a rule; change `amount>=0` to always TRUE; double an emission; block the sink; alter policy hash; misroute run ID; inject conflicting PASS/FAIL; freeze dashboard cache; sever test-channel alert delivery. Inject only inside isolated test namespaces.

**Question 30.** Log incident ID and affected scope; mark checker `UNTRUSTED`; HOLD critical publications; preserve raw/evaluation/config evidence; run golden replay and shadow engine; pinpoint deploy/config diffs; fix/rollback; revalidate affected snapshots; verify downstream restatement and ACKs; reopen gate only after control checks pass.

**Question 31.** `UNKNOWN` means the rule executed yet lacked information to conclude (e.g., reference outage); `NOT_EVALUATED` means the rule could not run because prerequisites/parent checks failed; **no evaluation row** indicates job/sink loss requiring pair reconciliation rather than guessing an outcome.

**Question 32.** If the checker UDF has a bug, it generates equally wrong expected labels matching actuals—self-monitoring appears green while both are wrong. Use independently reviewed static golden labels or a separate second implementation.

**Question 33.** No. Small amount-only canaries verify just a narrow path under one snapshot/policy. Uniqueness, accuracy, timeliness, nulls/Unicode, or other sources can still fail. Use risk-based coverage maps, shadow testing, and incident-derived regression cases.

**Question 34.** Fire labeled synthetic alert probes through approved test routes verifying `fired_at`, `delivered_at`, `acknowledged_at`, escalations, and silence TTLs. This tests **routing/notification**, separate from rule predicates tested by canary data.

**Question 35.** Reconcile source/broker IDs → ingestion receipts → scheduler run manifests → expected rule pairs → evaluator emissions → sink commits → warehouse transforms/aggregations → dashboard/cache → alert channels. Pinpoint the first layer diverging from broker counts and inspect run/version/as-of metadata.

## 25. Implementation Checklist for Self-Monitoring the Quality System

### 25.1. Scope, Identity, and Evidence

- [ ] Define explicit **source/tenant/entity grain, rule grain, logical evaluation key, and business window**.
- [ ] Maintain **raw input manifests/offsets/snapshots** relatively independent of the checker.
- [ ] Distinguish **received, accepted, eligible, evaluated, completed, and published**.
- [ ] Record **`run_id`, `input_snapshot_id`, `policy_version`, rule config hash, and `engine_build_id`**.
- [ ] Version **`reference_snapshot_id`** for accuracy and integrity rules.
- [ ] Retain **raw hashes, evaluation ledger, reasons/paths, and publication identities** per retention policy.
- [ ] Maintain an independent **required/applicable rule manifest** rather than inferring expected rules from executed checks.
- [ ] Separate **PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE** from **missing result rows**.
- [ ] Detect evaluation duplicates on **logical keys within the same run/version** without merging valid corrections.
- [ ] Detect **unexpected rule IDs, unexpected entity IDs, and scope mismatches**.

### 25.2. Checker Correctness and Coverage

- [ ] Include **positive golden controls** to catch false FAILs.
- [ ] Include **negative golden controls** to catch false PASSes.
- [ ] Include **boundary controls** for NULL/blank, zero, negative, Unicode, timezones, and numeric precision.
- [ ] Maintain independently reviewed **golden labels**, never invoking production predicates as oracles.
- [ ] Route canaries through the **same rule evaluation path** without production side effects.
- [ ] Tag synthetic inputs/outputs and **exclude them from business source-DQ KPIs**.
- [ ] Track **expected pairs, observed unique pairs, missing pairs, and duplicate extra rows** separately.
- [ ] Measure **false PASS, false FAIL, negative recall, and positive acceptance** over the right denominators.
- [ ] Report missing negative canaries as **coverage failures**, never true negatives.
- [ ] Run **independent shadow checkers** or periodic golden replays on critical rules.
- [ ] Verify **loaded rule catalog/config hashes** against expected control manifests.
- [ ] Enforce the invariant **never let checker output certify the checker itself**.
- [ ] Keep regression tests for wrong keys, missing results, duplicates, conflicts, staleness, and unknowns.
- [ ] Explicitly test **0 findings** caused by **0 / insufficient checks actually running**.

### 25.3. Operations, Dashboards, and Release

- [ ] Track run heartbeats **separately** from required-pair completion.
- [ ] Track **deadlines/windows/watermarks/as-of** to catch stale runs.
- [ ] Reconcile end-to-end: source → checker → evaluation ledger → metrics → downstream.
- [ ] Verify **sink ACKs / outbox commits**, never trusting job `SUCCESS` alone.
- [ ] Display **quality pass rate** right next to **evaluation coverage / canary health**.
- [ ] Display **numerators, denominators, scope, snapshot, policy version, and timestamps** on KPIs.
- [ ] Group alerts by **severity, source, tenant, run, owner, and impact**.
- [ ] Test **delivery + acknowledgment + silence expiry** using synthetic alert probes.
- [ ] Avoid sharing every dependency between checkers and self-monitors wherever feasible.
- [ ] Define **HOLD/DEGRADED/PASS** per data criticality and business risk.
- [ ] Never blindly **flip PASS to FAIL** when checkers are suspect; mark `UNVERIFIED/UNKNOWN` with evidence.
- [ ] Maintain runbooks for false PASSes, lost inputs, duplicate/conflicting results, stale dashboards, and reference outages.
- [ ] Support idempotent replays/corrections, **new evaluation versions**, lineage, and downstream restatement.
- [ ] Practice **rollback/restore/replay** against simulated incidents.
- [ ] Enforce resource budgets for bytes, depth, arrays, numeric precision, timeouts, and quarantine backlogs.
- [ ] Restrict permissions for editing golden oracles, policies/configs, alert silences, and publication gates.
- [ ] Never log raw PII or credentials in self-monitor findings.
- [ ] Track **critical rule coverage** and expand golden suites after real incidents.

## 26. Takeaways and Final Mental Model

1. **A dashboard showing high PASS can reflect a broken checker**, not cleaner source data.
2. Systems must prove **full inputs arrived, required rules ran, verdicts are right, and outputs published completely**.
3. **Heartbeats and job `SUCCESS` do not prove evaluation completeness.**
4. **`COUNT(emitted)=COUNT(expected)` does not guarantee coverage**: missing pairs and duplicates offset each other.
5. Trustworthy checkers require **relatively independent oracles/golden controls**, including **negative canaries** to catch false PASSes.
6. **False PASS** is often more dangerous than false FAIL on financial gates because defective data flows silently unalerted.
7. **Checker precision/recall** belongs to ground-truth test populations; never present it as production source quality.
8. **PASS/FAIL/UNKNOWN/NOT_EVALUATED/missing row** are distinct states that must never be merged to flatter KPIs.
9. **Raw records, expected evaluations, unique evaluated pairs, emitted rows, and published decisions** have distinct grains.
10. The fixture holds **8 canaries × 2 rules = 16 expected pairs**; `run-bad` emitted **16 rows yet only 15 pairs**, hiding **1 missing, 1 duplicate extra, and 2 false PASSes**.
11. On negative canaries, the checker caught only **2/4 violations = 50% recall**; despite **100% FAIL precision**, health must stay HOLD.
12. **`run-good`** must satisfy exact pair coverage, uniqueness, oracle agreement, and version/snapshot correctness before reporting PASS.
13. **PostgreSQL** reconciles key sets and KPIs via `LEFT JOIN` from expected manifests; **Java 17** audits via independent golden maps and assertions.
14. **Independent manifests, shadow validation, canonical ledgers, and synthetic alert probes** eliminate self-referential blind spots.
15. When checkers fail trust criteria, contain blast radius, protect downstream, preserve evidence, fix/replay with versioning, and verify restatements.
16. Canaries prove **tested cases** for a specific snapshot/policy, never guaranteeing every future rule and dataset.

**Core Mindset:** Never ask only *“How much data passed checks?”*—always ask **“What proof shows the checks themselves ran completely and reached the right verdict?”** Within **DATA_QUALITY**, this control layer protects our ability to measure **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. A quality metric is trustworthy only when **the measurement process itself proves coverage, accuracy, timeliness, and auditability**.
