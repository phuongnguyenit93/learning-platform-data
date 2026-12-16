# Handling Missing, Not-Applicable, and Insufficient-Data Indicators

> **Chapter:** Quality Scoring  
> **Module:** DATA_QUALITY  
> **Objective:** Distinguish **unproduced results**, **evidenced non-applicability**, and **insufficient data to evaluate**; build explicit denominator, weight, and coverage policies; compute **lower and upper bounds of the quality score**; prevent gaming scores by dropping hard rules; practice PostgreSQL/Java 17; design hard gates and auditable pipeline monitoring.

## 1. The Problem: A High Score May Simply Mean Data Was Never Evaluated

A dashboard displays a quality score of **92/100** for `orders_daily`. In reality:

- `completeness` ran and passed.
- `validity` ran with some violating rows.
- `accuracy` did not run because the invoice reconciliation source arrived late.
- `uniqueness` ran and passed.
- `timeliness` does not apply to a historical cohort granted an approved real-time SLA exemption.
- `consistency` was supposed to run, but the worker timed out and emitted no result.

If you average **only the indicators that produced results**, the dashboard reports a flattering score even though a sizable share of weight **was never checked**. If you replace missing values with 0, the system declares the whole dataset low quality due to a measurement outage. If you replace missing values with 100, it treats unchecked data as passing.

**None of those three shortcuts is valid on its own** without explicit policies for applicability, evidence, denominators, and risk. A proper score must also answer: **which rules ran, how much weight remains undecided, which rules were legitimately exempted, and did any hard rule fail?**

### 1.1. Distinguish Four Statements

| Statement | Meaning | What Must **Not** Be Inferred |
| --- | --- | --- |
| "Indicator measured and passed" | Backed by rule, scope, version, and evidence. | Does not prove other dimensions passed. |
| "Indicator not applicable" | Evidence confirms the rule is meaningless or unrequired in this scope. | Does not mean the rule errored or data is missing. |
| "Insufficient data to evaluate" | Rule applies, yet evidence, reference, or sample is lacking to conclude. | Cannot be treated as PASS, FAIL, or N/A. |
| "Indicator result missing" | A result that **ought to exist** was not received/recorded for this run. | Insufficient evidence to know if the rule truly PASSes/FAILs/is U. |

In this lesson, the fourth state is modeled explicitly as `MISSING_RESULT` at the **result-collection layer**; during scoring its weight enters the **unknown** portion, without erasing the original operational reason ("job failed to run or persist").

## 2. Five Outcomes to Govern Instead of Just PASS/FAIL

### 2.1. Rule-Layer Quality Outcomes

| Outcome | When Used? | Enters Score Denominator? | Known Score Contribution? |
| --- | --- | --- | --- |
| `PASS` | Rule executed under valid conditions and evidence confirms compliance. | **Yes** | Full weight (in binary model). |
| `FAIL` | Evidence confirms rule violation. | **Yes** | 0 weight (in binary model). |
| `INSUFFICIENT_DATA` | Rule applies, yet reference, data, sample, or readiness is lacking. | **Yes**, in unknown part | Cannot confirm 0 or full. |
| `NOT_APPLICABLE` | Rule genuinely does not apply **per proven policy**. | **No**, excluded from applicable weight | Must never be recorded as PASS. |
| `MISSING_RESULT` | No result received from a rule **expected to run**. | **Yes**, in unknown part | Cannot confirm 0 or full. |

`MISSING_RESULT` need not live inside the core DQ enum `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`. It is an **aggregation/orchestration state** derived by comparing actuals against an **expected evaluation manifest**. Maintain a separate `execution_status` field to distinguish unstarted jobs, timeouts, persistence failures, and successful runs that returned `U`.

### 2.2. Three Examples Commonly Mislabeled

**Example A — Missing required value:** `customer_id=NULL` on a finalized order where the contract requires a customer. The completeness rule checked full evidence → **FAIL**, not "metric missing."

**Example B — Missing reference for reconciliation:** An order has `customer_id`, yet the `customers` snapshot has not reached the watermark. Referential integrity applies, yet parent existence cannot be verified → **INSUFFICIENT_DATA**, never auto-flagged as orphan or N/A.

**Example C — Legitimately exempted rule:** For `HEARTBEAT` events that have no `order_amount` concept, `ORDER_AMOUNT_POSITIVE` is **NOT_APPLICABLE** when `event_type=HEARTBEAT` is verified within an approved scope. If `event_type` is **NULL**, applicability is unknown → **INSUFFICIENT_DATA**, **never auto-N/A**.

### 2.3. A Rule Can PASS While Overall Dataset Quality Remains Unscored

A validity rule may PASS on **arrived records** while 30% of source event IDs have not been ingested. Saying "validity PASSed on received rows" is accurate; concluding "the entire dataset meets quality standards" is false. Scoring must state **scope** and check **arrival coverage** independently.

## 3. Three Orthogonal Axes That Must Not Be Conflated

Each evaluation should record:

1. **Applicability:** `APPLICABLE`, `NOT_APPLICABLE_VERIFIED`, `APPLICABILITY_UNKNOWN`.
2. **Quality evaluation:** `PASS`, `FAIL`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE`.
3. **Execution/collection:** `SUCCEEDED`, `FAILED`, `TIMEOUT`, `NOT_STARTED`, `RESULT_MISSING`.

Never force `execution_status=FAILED` into `quality_outcome=FAIL`. The checking pipeline can break even when source data is clean. Conversely, `execution_status=SUCCEEDED` only says the rule engine ran—**not** that the data passed.

| Applicability | Execution | Evidence | Usable Outcome for Scoring |
| --- | --- | --- | --- |
| Applicable | Succeeded | Sufficient, rule satisfied | `PASS`. |
| Applicable | Succeeded | Sufficient, rule violated | `FAIL`. |
| Applicable | Succeeded | Reference source not ready | `INSUFFICIENT_DATA`. |
| Verified not applicable | Succeeded | Scope, rule version, and exemption proof present | `NOT_APPLICABLE`. |
| Applicable | Timeout | No trustworthy evaluation result | `MISSING_RESULT` + execution `TIMEOUT`. |
| Applicability unknown | Succeeded | Missing `event_type`/contract to decide applicability | `INSUFFICIENT_DATA`, **not** N/A. |
| Expected evaluation absent | Unknown | No result row | `MISSING_RESULT`, investigate orchestration. |

### 3.1. "Missing Metric" Can Mean Four Different Things

- **Missing data value:** `amount=NULL` is a rule input; may FAIL completeness.
- **Empty sample/batch:** Dataset has 0 records in the window; could be a valid holiday, delayed batch, or total source loss.
- **Missing measurement result:** Rule engine returned no result; must be caught against the expected evaluation manifest.
- **Meaningless measurement:** Computing order amount on heartbeat events; may be evidenced N/A.

A single `missing=true` boolean loses critical decision context and causes mis-scoring.

### 3.2. Zero Result Rows Does Not Mean "Zero Errors"

If `UNIQUENESS` returns **0 violations**, it ran properly and proved zero duplicates within scope, assuming complete inputs. **Having no result row at all** is completely different. A `COUNT(*)` over existing result rows misses jobs that never ran.

Generate **expected rule instances** upfront from the rule catalog, policy, manifest, and schedule, then **`LEFT JOIN`** actual results to catch missing evaluations.

## 4. Defining Scope for a Metric

At minimum, an evaluation/metric must specify:

| Field | Role |
| --- | --- |
| `run_id`, `dataset_version` | Evaluation run and data snapshot. |
| `tenant_id`, `source_system`, `partition_day`, `cohort` | Scope; prevents mixing arrived cohorts with absent ones. |
| `rule_id`, `rule_version` | Reproducible rule and conditions. |
| `dimension` | Completeness/validity/accuracy/consistency/uniqueness/timeliness... |
| `weight` and `policy_version` | Approved aggregation weights and definitions. |
| `expected_scope` and `applicability_policy` | When the rule applies and N/A criteria. |
| `evaluated_at`, `reference_version` | Evaluation timestamp and reference data version. |
| `quality_outcome` and `reason_code` | Explicit conclusion and reason. |
| `execution_status` | Whether the engine succeeded or failed. |
| `evidence_ref`, `owner`, `recheck_at` | Auditability and follow-up for unknowns. |

### 4.1. Rules at Different Grains Must Not Be Mixed Mindlessly

- `NOT_NULL_CUSTOMER_ID`: typically **per-row/field**.
- `REFERENTIAL_CUSTOMER_EXISTS`: per record–reference snapshot pair.
- `PARTITION_DELIVERY_SLA`: per partition/source/period.
- `EXPECTED_SOURCE_ARRIVAL`: per source listed in manifest, even if a source received **0 rows**.
- `ENTITY_UNIQUENESS`: per entity grain or key group.

If a **row-level rule's** weight is summed across 10 million records while a partition rule has 1 result, row volume dominates the score rather than policy. Choose the aggregation unit upfront—**rule instance, record, cohort, dimension, source, or dataset**—and match weights to that unit.

### 4.2. N/A Results Must Carry Applicability Evidence

For `ORDER_AMOUNT_POSITIVE`:

```text
rule_applies_when = event_type IN ('SALE', 'ORDER_CONFIRMED')

event_type = HEARTBEAT -> NOT_APPLICABLE (if HEARTBEAT verified)
event_type = SALE, amount NULL -> FAIL (if amount required)
event_type = NULL -> INSUFFICIENT_DATA (unable to determine scope)
job not yet run -> MISSING_RESULT / execution_status=NOT_STARTED
```

Never mark a rule N/A simply because the dataset lacks a field, timed out, lacks a reference, or is hard to pass. **Legitimate N/A differs from an impossible check.**

## 5. Denominator: What Are We Scoring Against?

A score is typically **passing weight over applicable weight**. To preserve uncertainty, define:

- `P`: sum of weights of **PASS** rule instances.
- `F`: sum of weights of **FAIL** rule instances.
- `U`: sum of weights of **INSUFFICIENT_DATA**.
- `M`: sum of weights of **MISSING_RESULT**.
- `N`: sum of weights of **verified NOT_APPLICABLE**.

Definitions:

\[
\begin{aligned}
W_{\mathrm{configured}} &= P+F+U+M+N,\\
W_{\mathrm{applicable}} &= P+F+U+M,\\
W_{\mathrm{decided}} &= P+F,\\
W_{\mathrm{unknown}} &= U+M.
\end{aligned}
\]

**The rule-set score denominator is `W_applicable`**, not `W_configured` when legitimate N/As exist. Weights for U/M remain within applicable scope and **must never be dropped from the denominator** merely because outcomes are unknown.

### 5.1. Decision Coverage

\[
\mathrm{decision\_coverage}
=\frac{P+F}{P+F+U+M}
\]

Compute this ratio only when the denominator is positive. If `W_applicable=0` because **every rule is evidenced N/A**, the composite score is not 100%; its status is **`NOT_APPLICABLE` for that score**. If expected rule instances could not be generated, you cannot infer "all rules N/A"; that is a **missing manifest/policy**.

### 5.2. Ratios Commonly Confused

| Ratio Name | Formula | Interpretation |
| --- | --- | --- |
| `configured_coverage` | `(P+F+U+M+N) / expected_weight` | Share of configured rules reconciled into the run; requires a trusted manifest. |
| `decision_coverage` | `(P+F)/(P+F+U+M)` | Share of **applicable** weight resolved to P/F. |
| `scoring_execution_coverage` | Weight of succeeded rule jobs / weight of expected rule jobs | Engine health, not pass rate. |
| `pass_share_decided` | `P/(P+F)` | Quality **among decided checks**, subject to selection bias when U/M are non-random. |
| `unknown_weight_share` | `(U+M)/(P+F+U+M)` | Share of weight whose quality cannot yet be asserted. |

Never divide `PASS` row counts by **rule definition counts** when one rule runs across multiple partitions; never compare ratios with different denominators without stating their grain.

### 5.3. Denominators When Entire Sources Are Missing

Suppose 10 sources are in the manifest, yet only 8 send data. If quality is computed **solely over the 8 arrived sources**, the score may look high despite missing 20% of the system. You must:

1. Generate expected sources/partitions from an independent catalog.
2. Count arrived/missing groups per scope.
3. Put **source completeness/timeliness** rules in policy with hard gates if needed.
4. Never let an absent source **vanish from every denominator** simply because it emitted zero rows.

## 6. Scoring With Bounds When Part of the Data Is Unknown

### 6.1. Lower and Upper Bounds

For binary rules (PASS=1, FAIL=0), unknowns have potential scores in `[0,1]`:

\[
\mathrm{score}_{\mathrm{lower}}
=100\frac{P}{P+F+U+M}
\]

\[
\mathrm{score}_{\mathrm{upper}}
=100\frac{P+U+M}{P+F+U+M}
\]

These two bounds represent **worst-case all unknowns FAIL** and **best-case all unknowns PASS**; they are **not statistical confidence intervals** or probability forecasts. Interval width:

\[
\mathrm{uncertainty\_width}
=100\frac{U+M}{P+F+U+M}.
\]

Lower coverage widens the gap. It can only be narrowed by **measuring and gathering evidence** or confirming policy-backed N/A—never by filling in 0 or 100.

### 6.2. Conditional Score on Measured Portion

\[
\mathrm{score}_{\mathrm{decided\_only}}
=100\frac{P}{P+F}
\]

Display only when `P+F>0` and label explicitly **"score on decided portion only."** It is not the dataset-wide quality score while U/M remain. Unmeasured portions could hide severe defects or be completely clean.

### 6.3. Score When Every Rule Is Undecided

For example, `P=F=0`, `U+M>0`:

- `decision_coverage = 0%`.
- Bounds `score_lower=0`, `score_upper=100` simply express **total ignorance**, not a real score of 0/100.
- `score_decided_only` is **NULL/unpublished**, because the denominator is 0.
- Status is `SCORE_UNRESOLVED`; no quality certification granted.

If `P=F=U=M=0` because all rules are verified N/A, report `NOT_APPLICABLE`. If **the expected rule manifest is absent**, report `POLICY_OR_EXPECTED_SCOPE_MISSING` instead of N/A.

### 6.4. Bounds Do Not Replace Hard Gates

A dataset with `score_lower=95` where a **privacy-protection** or regulatory key rule **FAILs** may still be **ineligible for publication** despite a high score. Gates should be evaluated separately on mandatory rules:

```text
if verified_hard_fail:
    publish_gate = BLOCK
else if mandatory_evidence_unknown:
    publish_gate = HOLD_OR_REVIEW_PER_POLICY
else if score_meets_approved_threshold
        and coverage_meets_minimum
        and required_sources_complete:
    publish_gate = ELIGIBLE
else:
    publish_gate = REVIEW_OR_REMEDIATE
```

`ELIGIBLE` does not mean every consumer has published successfully; execution state and downstream checkpoints remain separate.

## 7. Example With Missing, N/A, and Insufficient-Data Indicators

Suppose a policy has six dimensions with fixed weights summing to **1.00**:

| Rule / Dimension | Weight | Outcome | Reason |
| --- | ---: | --- | --- |
| Completeness | 0.30 | `PASS` | Mandatory fields/manifest verified for this scope. |
| Validity | 0.20 | `FAIL` | Codes outside finalized domain. |
| Accuracy | 0.20 | `INSUFFICIENT_DATA` | Reconciliation source documents have not arrived. |
| Uniqueness | 0.15 | `PASS` | Keys valid at finalized grain and source. |
| Timeliness | 0.10 | `NOT_APPLICABLE` | Scope is historical backfill with approved real-time SLA exemption. |
| Consistency | 0.05 | `MISSING_RESULT` | Job timed out; no result row. |

Weight totals:

```text
P = 0.30 + 0.15 = 0.45
F = 0.20
U = 0.20
M = 0.05
N = 0.10

configured_weight = 1.00
applicable_weight = P + F + U + M = 0.90
decided_weight = P + F = 0.65
unknown_weight = U + M = 0.25

score_lower = 100 * 0.45 / 0.90 = 50.00
score_upper = 100 * (0.45 + 0.25) / 0.90 = 77.78
score_decided_only = 100 * 0.45 / 0.65 ≈ 69.23
decision_coverage = 100 * 0.65 / 0.90 ≈ 72.22%
unknown_weight_share = 100 * 0.25 / 0.90 ≈ 27.78%
```

**Responsible presentation:** **"Unfinalized quality score: 50.00–77.78/100; 72.22% of applicable weight decided; validity FAIL; accuracy missing reference; consistency job timeout."** Never publish a lone `69.23/100` as if every rule had been checked.

### 7.1. Why Was N/A Timeliness Excluded From the Denominator?

Only because policy confirmed **the real-time delivery rule does not apply to backfills**. Other timing rules—such as historical data arriving by a backfill deadline—**may still apply**. Never use an exemption on one rule to drop the entire timeliness dimension.

### 7.2. If the Consistency Job Re-Runs and PASSes

`M` drops by 0.05 and `P` rises by 0.05; applicable denominator stays 0.90:

```text
P = 0.50; F = 0.20; U = 0.20; M = 0; N = 0.10
lower = 100 * 0.50 / 0.90 ≈ 55.56
upper = 100 * 0.70 / 0.90 ≈ 77.78
coverage = 100 * 0.70 / 0.90 ≈ 77.78%
```

**The lower bound rises** while the upper bound stays constant (since consistency could previously have passed). This is expected: finishing measurements **reduces uncertainty**.

### 7.3. If Accuracy Is Confirmed FAIL

`U` drops by 0.20 and `F` rises by 0.20, with all other rules unchanged and consistency still missing:

```text
P = 0.45; F = 0.40; U = 0; M = 0.05; N = 0.10
lower = 50.00; upper = 100 * 0.50/0.90 ≈ 55.56
```

The score cannot stay at `77.78` just because we previously hoped the unknown part might pass.

## 8. Dimension Scores, Weights, and Hard Gates

### 8.1. Two-Tier Aggregation

A typical design has:

1. **Rule → dimension:** Rules within one dimension (e.g., completeness) carry `rule_weight` and aggregate per scope.
2. **Dimension → dataset score:** Each dimension carries `dimension_weight` in policy (completeness, validity, accuracy, consistency, uniqueness, timeliness).

Do not **multiply dimension weight into each rule and then multiply it a second time** during aggregation. Pick one place to apply weights, version the policy, and keep SQL, Java, and dashboards aligned.

### 8.2. Two Strategies for N/A

**Strategy A — Renormalize for genuinely N/A rules:** Remove the weight from the **same scope's** denominator. Suitable for a rule meaningless on that cohort, if policy permits and evidence exists.

**Strategy B — Keep weight untransferred:** If a dimension is mandatory dataset-wide yet some rules do not apply, policy may require **replacement rules** to still cover that dimension. Never transfer N/A weight silently to other dimensions. Define replacement rules/coverage before publishing scores.

Section 7's example uses **Strategy A**. Production must document the policy and compare history whenever the N/A share shifts.

### 8.3. Never Let Weights Shift Dynamically Based on What Got Measured

If accuracy often loses its reference and gets **dropped from the denominator** instead of marked `U`, dashboard scores will climb whenever the accuracy checker breaks. That is **selection bias / metric gaming**. Good policy must:

- Keep `U/M` in applicable weight.
- Require N/A evidence and owner/source confirmation.
- Report weighted coverage by source, dimension, and full dataset.
- Enforce minimum coverage thresholds and hard gates on critical rules.
- Monitor sudden N/A rate spikes after policy changes or deployments.

### 8.4. Per-Dimension vs Per-Source Scores

Consider a table with 10 partitions where each has a `completeness_score` yet expected record counts vary widely. Two aggregations are not equivalent:

- **Equal-partition weighting:** Every partition carries equal weight; suited for per-partition SLAs.
- **Expected-record weighting:** Weighted by expected logical records; suited for record-level quality targets.

Choose per contract and report both if helpful. **Never use observed row count** as a weight when data loss is the problem: a missing partition gets weight 0 and vanishes from the score.

## 9. PostgreSQL: Defining the Evaluation Manifest and Results

The SQL below is a **PostgreSQL learning model** without assuming pre-existing tables. It scores at the grain of **one expected rule instance per `run_id + scope_key + rule_id`**. If the same rule runs across multiple partitions, each partition gets its own `scope_key`; policy changes use new run/policy versions.

### 9.1. Expected Scopes and Rule Instances Tables

```sql
CREATE SCHEMA IF NOT EXISTS dq_scoring;

-- Scopes that OUGHT to be evaluated: generated from manifest,
-- rule schedule / data contract, NEVER from actual results.
CREATE TABLE dq_scoring.expected_scopes (
    run_id text NOT NULL,
    scope_key text NOT NULL,
    dataset_version text NOT NULL,
    policy_version text NOT NULL,
    expected_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, scope_key)
);

-- An expected rule instance with locked weight.
CREATE TABLE dq_scoring.expected_rules (
    run_id text NOT NULL,
    scope_key text NOT NULL,
    rule_id text NOT NULL,
    dimension text NOT NULL,
    rule_version text NOT NULL,
    policy_version text NOT NULL,
    weight numeric(12,6) NOT NULL CHECK (weight > 0),
    hard_gate boolean NOT NULL,
    PRIMARY KEY (run_id, scope_key, rule_id),
    FOREIGN KEY (run_id, scope_key)
        REFERENCES dq_scoring.expected_scopes(run_id, scope_key)
);
```

A policy may assign one weight per dimension across six dimensions, as in Section 7. If a dimension has multiple rules, `weight` in this table should store the **final allocated weight per expected instance**, rather than entering `dimension_weight` and multiplying twice.

**Data preconditions to verify:** Each scope needs a policy-approved set of expected rules, non-negative weights summing to the standard target (e.g., 1.00), and no missing rule IDs during manifest export. Primary keys guarantee uniqueness; they **do not guarantee the expected rule list is complete** if the input catalog is wrong.

### 9.2. Actual Results Table: Separating Execution and Quality

```sql
CREATE TABLE dq_scoring.actual_rule_results (
    run_id text NOT NULL,
    scope_key text NOT NULL,
    rule_id text NOT NULL,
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
    applicability_verified boolean NOT NULL DEFAULT false,
    reason_code text,
    evidence_ref text,
    evaluated_at timestamptz,
    reference_version text,
    PRIMARY KEY (run_id, scope_key, rule_id)
);
```

`quality_outcome` can be `NULL` when a job fails to complete. Never set `NOT_APPLICABLE` just because a rule did not run. To block bogus outputs, the write path needs business validation: PASS/FAIL requires confirmed evidence; N/A requires applicability evidence; U requires a reason and recheck schedule per rule policy. The SQL below normalizes non-compliant rows to `MISSING_RESULT` at the **scoring layer** while preserving raw results for investigation.

### 9.3. Finding Expected Scopes With Zero Rules

```sql
SELECT
    s.run_id,
    s.scope_key,
    s.policy_version,
    s.dataset_version
FROM dq_scoring.expected_scopes AS s
WHERE s.run_id = :run_id
  AND NOT EXISTS (
      SELECT 1
      FROM dq_scoring.expected_rules AS e
      WHERE e.run_id = s.run_id
        AND e.scope_key = s.scope_key
  );
```

When this query returns rows, it indicates **an expected-config bug or a fully exempted scope lacking recorded evidence**. Never assign 100 points or assume `NOT_APPLICABLE`. Any dataset absent even from `expected_scopes` must also be reconciled against an **external dataset/source manifest**; zero rows in this table do not prove zero scopes need evaluation.

### 9.4. Checking Policy Weights and Unexpected Rules

```sql
SELECT
    run_id, scope_key,
    COUNT(*) AS expected_rule_count,
    SUM(weight) AS configured_weight
FROM dq_scoring.expected_rules
WHERE run_id = :run_id
GROUP BY run_id, scope_key
HAVING ABS(SUM(weight) - 1.0::numeric) > 0.000001;
```

`1.00` here is an **example policy convention**; some systems use other weight scales. The alert condition is **deviating from the declared policy sum**, not necessarily the number 1.

```sql
-- Actual results outside the expected list must be investigated;
-- never auto-include them in the run's score.
SELECT
    r.run_id, r.scope_key, r.rule_id, r.execution_status
FROM dq_scoring.actual_rule_results AS r
LEFT JOIN dq_scoring.expected_rules AS e
  ON e.run_id = r.run_id
 AND e.scope_key = r.scope_key
 AND e.rule_id = r.rule_id
WHERE r.run_id = :run_id
  AND e.rule_id IS NULL;
```

Unexpected results can stem from a worker running a mismatched policy version or replaying into the wrong run. Investigate root cause rather than injecting them into the score and shifting weights across runs.

## 10. PostgreSQL: Detecting Missing Results, Unverified N/As, and True Us

### 10.1. Never Start From Actual Results

To catch unrun rules, start from **`expected_rules`** and `LEFT JOIN` actuals:

```sql
WITH evaluations AS (
    SELECT
        e.run_id,
        e.scope_key,
        e.rule_id,
        e.dimension,
        e.policy_version,
        e.weight,
        e.hard_gate,
        r.execution_status,
        r.quality_outcome,
        r.applicability_verified,
        r.reason_code,
        r.evidence_ref,
        r.reference_version,
        CASE
            WHEN r.rule_id IS NULL
                THEN 'MISSING_RESULT'
            WHEN r.execution_status IS DISTINCT FROM 'SUCCEEDED'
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
        END AS effective_outcome
    FROM dq_scoring.expected_rules AS e
    LEFT JOIN dq_scoring.actual_rule_results AS r
      ON r.run_id = e.run_id
     AND r.scope_key = e.scope_key
     AND r.rule_id = e.rule_id
    WHERE e.run_id = :run_id
)
SELECT
    run_id, scope_key, rule_id, dimension, weight,
    hard_gate, execution_status, quality_outcome,
    effective_outcome, reason_code, evidence_ref
FROM evaluations
ORDER BY scope_key, dimension, rule_id;
```

### 10.2. Why Are "N/A Without Evidence" Rows Not Excluded?

An actual row:

```text
quality_outcome         = NOT_APPLICABLE
applicability_verified  = false
evidence_ref            = NULL
execution_status        = SUCCEEDED
```

lacks exemption evidence, so `effective_outcome=MISSING_RESULT` ensures scoring **does not drop its weight from the denominator**. Still retain the original `quality_outcome` and raise `INVALID_NA_EVIDENCE` operationally so teams fix or prove it. Here "missing" means **a trustworthy result is missing**, not that the physical row is absent.

### 10.3. Late Reference Data Does Not Become N/A

```text
Rule: CUSTOMER_EXISTS_IN_VERIFIED_REGISTRY
Reference: customers_snapshot_v12
Reference readiness: false (watermark not yet reached)
Quality outcome: INSUFFICIENT_DATA
Execution: SUCCEEDED
Action: RECHECK when reference ready
```

The rule clearly **applies to orders with customers**; it simply cannot be checked until the registry completes. Using N/A here would falsely inflate the score. A separate readiness/timeliness rule can FAIL if the registry misses its SLA.

### 10.4. Missing Due to Job Errors vs Evidenced U

| Case | Result Row | Quality | Execution | Effective for Score |
| --- | --- | --- | --- | --- |
| Worker never started | No | — | NOT_STARTED inferred from orchestration | `MISSING_RESULT`. |
| Worker timed out before writing | Yes or No | NULL or stale | TIMEOUT | `MISSING_RESULT`. |
| Worker ran, detected unfinalized source | Yes | U with reason | SUCCEEDED | `INSUFFICIENT_DATA`. |
| Worker returned N/A without verified scope | Yes | N/A lacking evidence | SUCCEEDED | `MISSING_RESULT` + metadata alert. |
| Worker ran and rule FAILed with proof | Yes | FAIL | SUCCEEDED | `FAIL`. |

**Never overwrite U to MISSING just because it needs a recheck**: `U` is a valid result accurately reflecting indeterminacy. Conversely, never report a missing result as source-side `U` without evidence from the run.

## 11. PostgreSQL: Computing Score Bounds, Coverage, and Hard Gates

Built on `expected_rules` and `actual_rule_results` from Section 9, compute `P/F/U/M/N` over the same scope. This SQL repeats the outcome normalization logic so it stands as a **self-contained readable example**:

```sql
WITH normalized AS (
    SELECT
        e.run_id,
        e.scope_key,
        e.rule_id,
        e.dimension,
        e.weight,
        e.hard_gate,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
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
        END AS effective_outcome
    FROM dq_scoring.expected_rules AS e
    LEFT JOIN dq_scoring.actual_rule_results AS r
      ON r.run_id = e.run_id
     AND r.scope_key = e.scope_key
     AND r.rule_id = e.rule_id
    WHERE e.run_id = :run_id
),
weights AS (
    SELECT
        run_id,
        scope_key,
        SUM(weight) AS configured_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'PASS'
        ), 0::numeric) AS pass_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'FAIL'
        ), 0::numeric) AS fail_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'INSUFFICIENT_DATA'
        ), 0::numeric) AS insufficient_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'MISSING_RESULT'
        ), 0::numeric) AS missing_weight,
        COALESCE(SUM(weight) FILTER (
            WHERE effective_outcome = 'NOT_APPLICABLE'
        ), 0::numeric) AS na_weight,
        COUNT(*) FILTER (
            WHERE effective_outcome = 'MISSING_RESULT'
        ) AS missing_result_rules,
        COUNT(*) FILTER (
            WHERE hard_gate IS TRUE
              AND effective_outcome = 'FAIL'
        ) AS hard_fail_count,
        COUNT(*) FILTER (
            WHERE hard_gate IS TRUE
              AND effective_outcome IN (
                  'MISSING_RESULT','INSUFFICIENT_DATA'
              )
        ) AS hard_unknown_count
    FROM normalized
    GROUP BY run_id, scope_key
),
totals AS (
    SELECT
        *,
        pass_weight + fail_weight
          + insufficient_weight + missing_weight
            AS applicable_weight,
        pass_weight + fail_weight AS decided_weight,
        insufficient_weight + missing_weight AS unknown_weight
    FROM weights
)
SELECT
    run_id,
    scope_key,
    configured_weight,
    applicable_weight,
    pass_weight,
    fail_weight,
    insufficient_weight,
    missing_weight,
    na_weight,
    missing_result_rules,
    hard_fail_count,
    hard_unknown_count,
    ROUND(
        100 * pass_weight
        / NULLIF(applicable_weight, 0), 2
    ) AS score_lower,
    ROUND(
        100 * (pass_weight + unknown_weight)
        / NULLIF(applicable_weight, 0), 2
    ) AS score_upper,
    ROUND(
        100 * pass_weight
        / NULLIF(decided_weight, 0), 2
    ) AS score_decided_only,
    ROUND(
        100 * decided_weight
        / NULLIF(applicable_weight, 0), 2
    ) AS decision_coverage_percent,
    CASE
        WHEN applicable_weight = 0
            THEN 'NOT_APPLICABLE'
        WHEN unknown_weight > 0
            THEN 'SCORE_PARTIAL'
        ELSE 'SCORE_COMPLETE'
    END AS scoring_status,
    CASE
        WHEN hard_fail_count > 0
            THEN 'BLOCK'
        WHEN applicable_weight = 0
            THEN 'NOT_APPLICABLE'
        WHEN hard_unknown_count > 0
            THEN 'HOLD_REQUIRED_EVIDENCE'
        WHEN unknown_weight > 0
            THEN 'REVIEW_PARTIAL_COVERAGE'
        WHEN 100 * pass_weight
             / NULLIF(applicable_weight, 0) >= :minimum_score
            THEN 'ELIGIBLE'
        ELSE 'REMEDIATE_LOW_SCORE'
    END AS publish_gate_proposal
FROM totals
ORDER BY run_id, scope_key;
```

### 11.1. Reading the SQL Correctly

- `NULLIF(...,0)` prevents division by zero. `score_lower/upper=NULL` when applicable weight is zero, **never defaulting to 100**.
- `MISSING_RESULT` and `U` **stay inside `applicable_weight`**; only verified N/A leaves the denominator.
- `score_decided_only` is auxiliary. **Never treat it as the dataset-wide score** while `SCORE_PARTIAL`.
- `hard_fail_count` is an independent signal that cannot be hidden by a high average.
- `publish_gate_proposal` is an illustrative policy proposal; production must also check true mandatory hard rules, deadlines, expected sources, minimum coverage, and release approvals.
- `SCORE_COMPLETE` only means zero unknowns remain in the **expected rule set**; it **does not mean quality passed**—there may be many FAILs.
- The CTE starts from `expected_rules`. Any expected scope with **zero expected rules** **will not appear here**: catch it using Section 9.3's query and block aggregate scoring.
- The SQL assumes at most **one actual result per key**. If joins multiply rows or policy lacks uniqueness, scores will be miscomputed.

### 11.2. Detecting Score Gaming via N/A

When N/A spikes unexpectedly:

```sql
SELECT
    run_id,
    scope_key,
    COUNT(*) FILTER (
        WHERE quality_outcome = 'NOT_APPLICABLE'
    ) AS na_declared_rows,
    COUNT(*) FILTER (
        WHERE quality_outcome = 'NOT_APPLICABLE'
          AND (
              applicability_verified IS DISTINCT FROM TRUE
              OR NULLIF(BTRIM(evidence_ref), '') IS NULL
          )
    ) AS na_without_verified_evidence
FROM dq_scoring.actual_rule_results
WHERE run_id = :run_id
GROUP BY run_id, scope_key;
```

Still reconcile against `expected_rules` to catch rules **with no actual row at all**; this actual-only query intentionally checks only **submitted N/A metadata quality**, never overall coverage.

## 12. Java 17: Scoring That Preserves Unknown States

The Java snippet below scores **one scope within one run** from pre-built expected rule instances. It performs no DB queries, rule selection, or ledger writes; the caller must fetch the proper snapshot/policy, create instances with `submittedOutcome=null` when actuals **are missing**, and pass them in.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class QualityScoreWithUnknowns {
    private static final BigDecimal ZERO = BigDecimal.ZERO;
    private static final BigDecimal HUNDRED =
        BigDecimal.valueOf(100);

    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA,
        NOT_APPLICABLE, MISSING_RESULT
    }

    public enum Execution {
        SUCCEEDED, FAILED, TIMEOUT, NOT_STARTED
    }

    public record RuleInstance(
        String ruleId,
        String dimension,
        BigDecimal weight,
        boolean hardGate,
        Execution execution,
        Outcome submittedOutcome,
        boolean applicabilityVerified,
        String evidenceRef,
        String reasonCode
    ) {}

    public record ScoreResult(
        String scoringStatus,
        String publishGateProposal,
        BigDecimal configuredWeight,
        BigDecimal applicableWeight,
        BigDecimal passWeight,
        BigDecimal failWeight,
        BigDecimal insufficientWeight,
        BigDecimal missingWeight,
        BigDecimal naWeight,
        BigDecimal lower,
        BigDecimal upper,
        BigDecimal decidedOnly,
        BigDecimal decisionCoverage,
        int hardFailCount,
        int hardUnknownCount
    ) {}

    public static ScoreResult score(
        List<RuleInstance> expected,
        BigDecimal minimumPassingScore
    ) {
        Objects.requireNonNull(expected, "expected");
        Objects.requireNonNull(
            minimumPassingScore, "minimumPassingScore"
        );
        if (minimumPassingScore.compareTo(ZERO) < 0
                || minimumPassingScore.compareTo(HUNDRED) > 0) {
            throw new IllegalArgumentException(
                "Score threshold must be in [0,100]");
        }

        // Missing manifest is neither all N/A nor score 100.
        if (expected.isEmpty()) {
            return new ScoreResult(
                "MISSING_EXPECTED_RULES", "BLOCK_CONFIGURATION",
                ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, ZERO,
                null, null, null, null, 0, 0
            );
        }

        BigDecimal configured = ZERO;
        BigDecimal pass = ZERO;
        BigDecimal fail = ZERO;
        BigDecimal insufficient = ZERO;
        BigDecimal missing = ZERO;
        BigDecimal na = ZERO;
        int hardFail = 0;
        int hardUnknown = 0;
        Set<String> ruleIds = new HashSet<>();

        for (RuleInstance item : expected) {
            Objects.requireNonNull(item, "rule instance");
            if (blank(item.ruleId())
                    || blank(item.dimension())
                    || item.weight() == null
                    || item.weight().compareTo(ZERO) <= 0
                    || !ruleIds.add(item.ruleId())) {
                throw new IllegalArgumentException(
                    "Invalid or duplicate expected rule instance");
            }
            BigDecimal weight = item.weight();
            configured = configured.add(weight);
            Outcome effective = normalize(item);

            switch (effective) {
                case PASS -> pass = pass.add(weight);
                case FAIL -> {
                    fail = fail.add(weight);
                    if (item.hardGate()) hardFail++;
                }
                case INSUFFICIENT_DATA -> {
                    insufficient = insufficient.add(weight);
                    if (item.hardGate()) hardUnknown++;
                }
                case MISSING_RESULT -> {
                    missing = missing.add(weight);
                    if (item.hardGate()) hardUnknown++;
                }
                case NOT_APPLICABLE -> na = na.add(weight);
            }
        }

        BigDecimal unknown = insufficient.add(missing);
        BigDecimal decided = pass.add(fail);
        BigDecimal applicable = decided.add(unknown);
        BigDecimal lower = percent(pass, applicable);
        BigDecimal upper = percent(
            pass.add(unknown), applicable);
        BigDecimal decidedOnly = percent(pass, decided);
        BigDecimal coverage = percent(decided, applicable);

        String scoringStatus;
        if (applicable.signum() == 0) {
            scoringStatus = "NOT_APPLICABLE";
        } else if (unknown.signum() > 0) {
            scoringStatus = "SCORE_PARTIAL";
        } else {
            scoringStatus = "SCORE_COMPLETE";
        }

        String gate;
        if (hardFail > 0) {
            gate = "BLOCK";
        } else if (applicable.signum() == 0) {
            gate = "NOT_APPLICABLE";
        } else if (hardUnknown > 0) {
            gate = "HOLD_REQUIRED_EVIDENCE";
        } else if (unknown.signum() > 0) {
            gate = "REVIEW_PARTIAL_COVERAGE";
        } else if (lower.compareTo(minimumPassingScore) >= 0) {
            gate = "ELIGIBLE";
        } else {
            gate = "REMEDIATE_LOW_SCORE";
        }

        return new ScoreResult(
            scoringStatus, gate,
            configured, applicable,
            pass, fail, insufficient, missing, na,
            lower, upper, decidedOnly, coverage,
            hardFail, hardUnknown
        );
    }

    // Normalize trusted outcomes for scoring. Keep submitted
    // and execution originals in the ledger for investigation.
    private static Outcome normalize(RuleInstance r) {
        if (r.execution() != Execution.SUCCEEDED
                || r.submittedOutcome() == null) {
            return Outcome.MISSING_RESULT;
        }
        return switch (r.submittedOutcome()) {
            case NOT_APPLICABLE ->
                r.applicabilityVerified()
                    && !blank(r.evidenceRef())
                    ? Outcome.NOT_APPLICABLE
                    : Outcome.MISSING_RESULT;
            case PASS, FAIL ->
                !blank(r.evidenceRef())
                    ? r.submittedOutcome()
                    : Outcome.MISSING_RESULT;
            case INSUFFICIENT_DATA ->
                !blank(r.reasonCode())
                    ? Outcome.INSUFFICIENT_DATA
                    : Outcome.MISSING_RESULT;
            case MISSING_RESULT -> Outcome.MISSING_RESULT;
        };
    }

    private static BigDecimal percent(
        BigDecimal numerator, BigDecimal denominator
    ) {
        if (denominator.signum() == 0) {
            return null;
        }
        return numerator.multiply(HUNDRED).divide(
            denominator, 2, RoundingMode.HALF_UP
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 12.1. Why Does the Code Take Only Expected Instances, Not an Actual List?

In practice, the caller reads **expected instances** and maps results by `run_id + scope_key + rule_id`. Even when actual results are absent, the expected instance **must remain in the list**. If callers pass only rules that ran, the scorer cannot spot missing rules and will publish inflated scores.

### 12.2. Limitations to Address in Production

- The function checks duplicate `ruleId` within **one scope**; callers must validate matching dataset version, scope, rule version, source, and policy version beforehand.
- It does not verify `configuredWeight` matches the policy-approved total weight; add **manifest checksums, rule catalog reconciliation**, and weight-change checks.
- `evidenceRef` is currently checked only for **non-blank**, which does not prove the document is trustworthy; an evidence service must verify permissions, contents, versions, and validity.
- `MISSING_RESULT` is kept distinct from `U`; to investigate specifics, retain `executionStatus`, timeout reasons, and worker IDs in the ledger.
- `ELIGIBLE` is only a **proposal** from the scorer. Production must still verify source completeness, SLAs, hard gates, and policy risk tiers before publishing.
- If a rule produces a **continuous score from 0 to 1**, you cannot use the binary PASS/FAIL formula verbatim: define contribution `weight * verified_score`, possible bounds for unknowns, and follow the same denominator rules.
- Rules with uncertain applicability must never auto-become N/A. Cohort exemptions require catalog/contract proof valid at the evaluation timestamp.
- For monetary ratios, do not abuse `BigDecimal` as a substitute for measurement validation; here `BigDecimal` ensures stable **weights and ratio division**.

### 12.3. Mandatory Test Cases

| Scenario | Result |
| --- | --- |
| 0.30 PASS, 0.20 FAIL, 0.20 U, 0.15 PASS, 0.10 N/A, 0.05 missing | Bounds `50.00–77.78`; coverage `72.22%`. |
| N/A with `applicabilityVerified=false` | Converted to `MISSING_RESULT` for scoring; weight retained. |
| Rule PASS with `execution=TIMEOUT` | Untrusted stale PASS ignored; `MISSING_RESULT`. |
| Evidenced FAIL on hard-gate rule | `publishGateProposal=BLOCK` even when score is high. |
| All rules validly N/A | `scoringStatus=NOT_APPLICABLE`, lower/upper NULL. |
| Empty expected list | `MISSING_EXPECTED_RULES`, gate `BLOCK_CONFIGURATION`. |
| All rules U/M, no P/F | Bounds `0–100`, `decidedOnly=NULL`, coverage 0. |
| Negative/zero weight or duplicate rule ID | Input rejected, no score published. |
| U resolves to PASS on recheck | Lower bound rises/stays non-decreasing; upper need not rise. |
| U resolves to FAIL on recheck | Upper bound drops/stays non-increasing; lower unchanged. |

## 13. Insufficient-Data Rules: When to Recheck vs When to Fail SLA?

### 13.1. U Reasons Should Be Explicitly Coded

| Reason Code | Meaning | Event Unlocking Re-Evaluation |
| --- | --- | --- |
| `REFERENCE_NOT_READY` | Parent/registry snapshot not yet finalized. | Reference watermark reached and version published. |
| `SOURCE_NOT_COMPLETE` | Expected event IDs/partitions not yet complete. | Source manifest reconciliation passes. |
| `MIN_SAMPLE_NOT_MET` | Sample size insufficient for policy-grade conclusion. | Additional valid windows arrive or cohort switches per policy. |
| `MISSING_BUSINESS_CONTEXT` | Event type, timezone, or applicability unknown. | Missing fields/semantics populated or reviewer confirmed. |
| `CONFLICTING_EVIDENCE` | Reference sources contradict one another. | Approved adjudication or trust hierarchy resolves conflict. |
| `OUTDATED_REFERENCE_VERSION` | Compatible reference version unavailable. | Rebuilt/snapshotted per policy. |
| `SCOPE_UNVERIFIED` | Unclear which tenant/cohort metric applies to. | Scope confirmed in catalog. |

Every `U` must record `owner`, `reason_code`, evaluation time, reference/snapshot version, and `recheck_at`. Once overdue, do not infer "time elapsed so data FAILed"; use a **separate freshness/timeliness rule or operational SLA** to decide whether waiting past deadline constitutes a violation.

### 13.2. Missing Results Require Execution Tracking

When a worker times out:

- Never write `quality_outcome=FAIL` solely due to execution failure.
- You may **hold publication** under a fail-closed policy for high-risk systems, though HOLD does not mean data FAILed.
- Log execution failures, retry budgets, batch IDs, job attempts, reasons, and owners.
- Block using **stale results from an older run** as if they were fresh checks.
- When retries succeed, emit a new versioned/audited decision; never silently overwrite an already-published snapshot without lineage.

### 13.3. N/A Scenario With Effective Dates

A new source is exempted from `REALTIME_5_MINUTES_SLA` during an approved backfill until date D. After date D, data switches to real-time ingestion and the rule begins applying.

```text
Until effective date D:
  rule = REALTIME_5_MINUTES_SLA
  applicability = NOT_APPLICABLE_VERIFIED
  evidence_ref = approved-backfill-exemption

From D:
  same rule now APPLICABLE for live events
  missing result -> MISSING_RESULT
  watermark unavailable -> INSUFFICIENT_DATA
  verified late -> FAIL
```

An old N/A result must not persist forever due to cached decisions. Policies need `effective_from/effective_to`, scope, rule version, and exemption expiration checks.

## 14. Operating an Auditable Scoring Pipeline

### 14.1. Evaluation Flow Without Losing Expected Rules

```mermaid
flowchart TD
    A["Catalog + policy version + source manifest"] --> B["Expected scopes & rule instances"]
    B --> C["Schedule rules by scope"]
    C --> D["Rule runner + reference readiness"]
    D --> E["Actual rule results + execution metadata"]
    B --> F["LEFT JOIN expected to actual"]
    E --> F
    F --> G{"Valid outcome/evidence?"}
    G -->|Yes| H["PASS/FAIL/U/N/A verified"]
    G -->|No| I["MISSING_RESULT + metadata alert"]
    H --> J["Weighted P/F/U/M/N + lower/upper bounds"]
    I --> J
    J --> K["Hard gates + source arrival coverage"]
    K --> L["Score snapshot + evidence ledger"]
    L --> M["Dashboard score/coverage/status"]
    I --> N["Retry/recheck + owner + SLA"]
    H --> N
    N --> E
```

Each retry must carry `run_id/scope_key/rule_id/attempt_id`. Which attempt becomes the scoring output must follow an **explicit final-result selection policy** (e.g., latest succeeded attempt as of cutoff); never multiply rows by joining multiple attempts.

### 14.2. Run Completion Does Not Equal Quality Completion

To avoid hiding details, represent states clearly:

```text
collection_status  = ALL_EXPECTED_RESULTS_ACCOUNTED_FOR
execution_status   = PARTIAL_FAILURE
scoring_status     = SCORE_PARTIAL
quality_gate       = HOLD_REQUIRED_EVIDENCE
source_readiness   = SOURCE_INCOMPLETE
```

Or when the pipeline succeeded yet the reference has not arrived:

```text
collection_status  = ALL_EXPECTED_RESULTS_ACCOUNTED_FOR
execution_status   = SUCCEEDED
scoring_status     = SCORE_PARTIAL (rule U)
quality_gate       = HOLD_REQUIRED_EVIDENCE
source_readiness   = REFERENCE_NOT_READY
```

Both cases yield partial scores, yet their root causes and owners **differ**. A successful job returning `U` may be **measurably correct behavior** waiting for inputs; a job timeout requires engineering to fix execution.

### 14.3. Immutable Snapshots and Re-Computation

Score outputs must retain `score_version`, `as_of`, `policy_version`, `expected_rule_manifest_hash`, `reference_version`, `result_attempt_version`, and N/A/U/M handling. When a late reference arrives, compute a **new score version** with the new evidence. Never erase old score bounds—users need to see why yesterday's dashboard showed 60% coverage while today's rose to 100%.

If consumers already acted on the older score downstream, maintain lineage and update/correction workflows rather than overwriting finalized reports as if the earlier score never existed.

## 15. Dashboards: Displaying Scores Alongside Confidence

### 15.1. Scores Need Status Labels

A dashboard tile saying only `84/100` misleads users when 40% of weight is unmeasured. Display:

| Field | Example | Purpose |
| --- | --- | --- |
| `score_lower–upper` | `50.00–77.78` | Interval supported by known and unknown portions. |
| `scoring_status` | `SCORE_PARTIAL` | Score is not finalized. |
| `decision_coverage` | `72.22%` | Share of applicable weight resolved to P/F. |
| `PASS / FAIL / U / M / N` | `0.45 / 0.20 / 0.20 / 0.05 / 0.10` | Separates root causes. |
| `hard_fail_count` | `0` or `1` | Blocking decision independent of score. |
| `source_coverage` | `97%` | Separates unarrived sources from quality on arrived rows. |
| `policy_version` | `quality-score-v4` | Ensures same-policy comparisons. |
| `last_evaluated_at` | `2026-12-10T10:30+07:00` | Timeliness of conclusion. |
| `next_recheck_at` | `2026-12-10T14:00+07:00` | Tells operators when updates are expected. |

Never color `SCORE_PARTIAL` green or mark it "passing" just because `score_decided_only` is high. Drill-down tables must list every U/M/N rule and its owner.

### 15.2. Actionable Alerts

| Alert | Condition | Action |
| --- | --- | --- |
| `MISSING_RESULT_SPIKE` | Weight `M` spikes vs operational baseline. | Investigate scheduler, executors, permissions, write paths. |
| `NA_SHARE_SPIKE` | N/A spikes per policy/source post-deploy. | Check applicability/evidence and approver. |
| `INSUFFICIENT_DATA_OVER_SLA` | Rule `U` misses recheck deadline. | Check reference/source readiness and SLAs. |
| `LOW_DECISION_COVERAGE` | Coverage below threshold. | Withhold certification/publication if required by policy. |
| `HARD_RULE_FAILED` | Mandatory rule FAIL verified. | Block or reprocess to proper destination. |
| `POLICY_MANIFEST_GAP` | Expected scopes/rules missing or weight sum invalid. | Block scoring; fix catalog/manifest. |
| `SCORE_VERSION_DRIFT` | Comparing scores across different policies/weights. | Mark non-comparable or run approved restatement. |

**Never treat "fewer alerts" as the primary goal** if it tempts teams to overuse N/A or drop hard rules to boost scores.

### 15.3. Key Metrics for the Scoring Process Itself

\[
\mathrm{evidence\_coverage}
=\frac{\text{weight of PASS + FAIL with trusted evidence}}
{\text{total applicable weight}}
\]

Also track: `mean_recheck_latency`, `time_to_resolve_U`, `execution_success_share`, `result_collection_coverage`, `na_evidence_validity_share`, missing source/partition counts, pending score duration, and score volatility upon reference updates.

Another key measure is **weighted coverage of critical dimensions**: 95% total coverage where the missing 5% sits on sensitive-data protection rules may still be unsafe.

## 16. Edge Cases and Scoring Traps

### 16.1. No Data Due to an Approved Holiday

A store is closed on Sunday per an approved calendar, and an independent manifest expects **0 orders**. `NO_MISSING_EXPECTED_ORDERS` can **PASS**: zero missing orders as expected. However, `AVERAGE_ORDER_AMOUNT` has denominator 0, so its outcome is **NOT_APPLICABLE** or **INSUFFICIENT_DATA** depending on metric definition and contract; **never default mean=0** and treat 0 as a meaningful business metric.

Conversely, if the manifest expects 2,000 orders and 0 arrive past cutoff, completeness can `FAIL`, and record-level accuracy rules **cannot use the absence of records** as proof of PASS.

### 16.2. Missing Measurement When Reference Is Unfinalized

`CUSTOMER_REFERENCE_EXISTS` applies to every order with a customer ID. If the customer snapshot arrives late, never mark it `NOT_APPLICABLE` out of convenience. Record `INSUFFICIENT_DATA` + `REFERENCE_NOT_READY`, keep the weight in the denominator, wait for the watermark, and recheck. If past deadline, fire a separate timeliness/source SLA rule to drive action.

### 16.3. New Scope Without Historical Data

A source/segment launched on day D has no baseline yet. `DISTRIBUTION_DRIFT_PSI` may be `INSUFFICIENT_DATA` due to short history, or N/A if **policy explicitly exempts drift checks until N approved periods exist**. Meanwhile, completeness, schema validity, uniqueness, and freshness still apply. Never exempt an entire "quality" chapter just because PSI cannot run.

### 16.4. Rising N/A Makes Scores Look Higher

Last period, 10 rules applied: 8 PASS, 2 FAIL → score 80%. Next period, the 2 FAIL rules are switched to N/A **without evidence**, leaving 8 PASS → naive dashboard reports 100%.

**Correct:** Unverified N/As are rejected; those two rules stay unknown/invalid metadata and are reconciled against policy. Even if N/A is genuine due to a scope change, scores across the two periods are **not directly comparable** because the applicable rule set changed; report N/A weight, coverage, and use a common benchmark for trend analysis.

### 16.5. Rule Fails Due to Scheduler While Old Score Exists

A worker produces a score for run `R1` at 10:00 and times out on run `R2` at 11:00. Never copy R1's PASS into R2 as if it were checked. If policy allows a **stale evidence grace period**, explicitly publish it as a time-bounded fallback carrying `evidence_as_of`/`staleness` and risk bounds—never forge `execution_status=SUCCEEDED` for R2.

### 16.6. Multiple Executions on the Same Rule

A rule first returns `U`, a retry returns `PASS`, and a delayed replay emits `U` again. Writing into the same table without a version/attempt protocol can regress the state. Require:

- `attempt_id`, `decision_version`, `reference_version`, `evaluated_at`.
- An approved policy for selecting the authoritative outcome across versions.
- Idempotency keys to avoid double-writing or double-counting retries.
- Updating materialized views only after the ledger records history.
- Never relying on "last message wins" when delivery order is unguaranteed.

### 16.7. Do Not Average Scores Across Incompatible Denominators

Two groups:

```text
Source A: weight_applicable = 0.90, PASS weight = 0.90
Source B: weight_applicable = 0.10, PASS weight = 0.00

Equal-group average = (100% + 0%) / 2 = 50%
Weighted by applicable policy weight = 0.90 / (0.90+0.10) = 90%
```

These answer **two different questions**. To measure "each source matters equally," choose policy-backed equal-source weighting. To measure "share of applicable rule weight passed," use weighted composition. Never use **observed rows** as weights when a source can drop an entire batch; rely on expected manifests.

### 16.8. Scores From Different Policies Are Not Directly Comparable

Period W1 uses weights 30/20/20/15/10/5; W2 raises accuracy weight from 20% to 40% and lowers others. W2 may score lower on identical data. You must:

- Attach `policy_version` to every score.
- Compare within the same policy or run **restatements** across both periods under one approved policy while keeping originals.
- Flag scores `NOT_COMPARABLE` when rule sets, weights, or grains change.
- Publish change rationale, effective dates, and owners without deleting history.

### 16.9. Limitations of Score Bounds

Lower and upper bounds assume each unknown rule contributes **between 0 and its full weight**. They do not state that unknown rules are independent, estimate actual defect probabilities, or serve as confidence intervals. Where business constraints prevent an unknown rule from passing simultaneously with another rule, the upper bound is simply a **wide outer bound**, not an exact achievable state. Use bounds to **avoid hiding uncertainty**, not as a substitute for ground-truth or correlation analysis.

## 17. Practice Exercises With Solutions

### Exercise 1 — Classify Seven Scenarios

Classify:

| Scenario | Answer | Reason |
| --- | --- | --- |
| `customer_id=NULL` on finalized order, mandatory per contract | `FAIL` completeness | Required data missing and rule has full evidence. |
| Order has customer ID, `customers` snapshot unfinalized | `INSUFFICIENT_DATA` | Rule applies, yet reference is missing. |
| Amount check on `HEARTBEAT` event within scope | `NOT_APPLICABLE` | Metric meaningless; requires event-type evidence. |
| Validity worker timed out before writing | `MISSING_RESULT` | Trusted result missing; execution `TIMEOUT`. |
| Worker succeeded, 0 duplicates in finalized snapshot | `PASS` uniqueness | Evidenced conclusion at proper grain. |
| Event type NULL, unclear whether amount rule applies | `INSUFFICIENT_DATA` | No evidence to exempt the rule. |
| Rule returned N/A with applicability flag false | Invalid N/A → unknown/`MISSING` | Do not remove weight from denominator. |

**Remember:** Never default to N/A just because a field or reference table is missing.

### Exercise 2 — Score Six Dimensions With Missing Results

Given weights and outcomes:

```text
Completeness  0.30 PASS
Validity      0.20 FAIL
Accuracy      0.20 INSUFFICIENT_DATA
Uniqueness    0.15 PASS
Timeliness    0.10 NOT_APPLICABLE verified
Consistency   0.05 MISSING_RESULT
```

**Answer:**

```text
P=0.45, F=0.20, U=0.20, M=0.05, N=0.10
applicable=0.90, decided=0.65, unknown=0.25
score_lower=50.00
score_upper≈77.78
score_decided_only≈69.23
decision_coverage≈72.22%
```

**Question:** May we report overall quality as 69.23/100? You may report **69.23 on the decided portion only**, accompanied by the bounds and coverage; never publish it as the finalized score for the entire dataset.

### Exercise 3 — False N/As Inflate Scores

Four rules each weighted 0.25: A/B PASS, C FAIL, D FAIL. Someone changes C/D to `NOT_APPLICABLE` without evidence.

**Answer:** True score with full evidence is **50/100**. Reject unverified N/As; at scoring, C/D become unknown, giving bounds `50–100` with `50%` coverage—**never publish 100/100**. If C/D were already confirmed FAIL on the same data/version, submitting a new N/A result must not erase prior FAIL evidence; audit and check conflict/decision versioning.

### Exercise 4 — All Rules N/A vs Missing Manifest

**Case A:** 5 expected rule instances exist, and all 5 are verified N/A within scope. **Answer:** Overall score is `NOT_APPLICABLE`, lower/upper NULL; not 100.

**Case B:** Zero rows exist in the expected rule manifest. **Answer:** `MISSING_EXPECTED_RULES` or config error; unknown whether rules ought to run. Never infer N/A from an empty catalog.

### Exercise 5 — All Rules U/M

3 applicable rules with weights 0.50/0.30/0.20 yield U/M/M.

**Answer:** `P=F=0`, `U+M=1`, bounds `0–100`, coverage `0%`, `score_decided_only=NULL`. Classify causes into reference readiness vs timeout; never assign 0 or 100 as a final score.

### Exercise 6 — Impact of a Retry

In Exercise 2, consistency (0.05) moves from MISSING to PASS; accuracy stays U.

**Answer:** `P=0.50`, `F=0.20`, `U=0.20`, `M=0`, `N=0.10`, bounds `55.56–77.78`, coverage `77.78%`. New evidence narrows uncertainty without altering policy weights. Record a new score version and retain the old version for audit.

### Exercise 7 — Hard Gate Overrides Weighted Score

A dataset has 19 PASS rules totaling 0.95 weight; one sensitive-data protection rule (weight 0.05, hard gate) FAILs. Weighted mean is 95/100.

**Answer:** `publish_gate=BLOCK` because the hard rule failed despite a high overall score. Release/certification depends on mandatory policies and entitlements, not just weighted averages.

### Exercise 8 — SQL to Find Rules Missing Results

Write a query pulling all expected rules for a run and finding rows absent from actuals:

```sql
SELECT
    e.run_id, e.scope_key, e.rule_id, e.weight,
    COALESCE(r.execution_status, 'NOT_STARTED')
        AS execution_status
FROM dq_scoring.expected_rules AS e
LEFT JOIN dq_scoring.actual_rule_results AS r
  ON r.run_id = e.run_id
 AND r.scope_key = e.scope_key
 AND r.rule_id = e.rule_id
WHERE e.run_id = :run_id
  AND r.rule_id IS NULL
ORDER BY e.scope_key, e.rule_id;
```

**Explanation:** Never use `INNER JOIN`, which drops unexecuted jobs. This query catches **physically missing rows**; `execution=TIMEOUT` rows and N/As lacking evidence need explicit checks like Section 10.1.

### Exercise 9 — Missing Source Partition and Missing Score

A manifest expects 12 partitions, yet only 10 have data. The scorer on those 10 partitions records all PASS.

**Answer:** PASS across 10 partitions **does not represent 12 partitions**. Report `arrival_partition_coverage=10/12≈83.33%` plus completeness/timeliness rules for the 2 missing partitions; if past SLA with a finalized manifest, they can `FAIL`. Never use observed counts as the denominator, allowing lost sources to disappear.

### Exercise 10 — Invalid Java Inputs

With `QualityScoreWithUnknowns`, test:

1. Negative or zero weight: input rejected.
2. Duplicate `ruleId` within the same scope: rejected to prevent double-counting.
3. Score threshold <0 or >100: rejected.
4. Rule N/A without evidence: normalized to `MISSING_RESULT`.
5. `execution=FAILED` with `submittedOutcome=PASS`: stale PASS ignored.
6. Empty expected list: `MISSING_EXPECTED_RULES`, never auto-N/A.
7. All rules verified N/A: lower/upper NULL and `NOT_APPLICABLE`.

**Takeaway:** The code validates inputs for one scope, yet callers must still verify **policy/manifest/version** and source trustworthiness prior to scoring.

### Exercise 11 — Comparing Two Policy Versions

Week W1 uses `policy-v1` with 6 rules; W2 uses `policy-v2` adding a stricter accuracy rule and shifting weights. W1=90, W2=80.

**Answer:** You cannot claim quality "dropped 10 points" when rules and weights differ. You should:

- Preserve original scores and policy versions.
- Re-run/evaluate both periods under the **same policy** where data allows, publishing restated scores.
- Check whether sources, samples, and applicability are compatible.
- If same-policy comparison is impossible, mark `NOT_COMPARABLE` and document definition changes.

### Exercise 12 — Choosing Action When Reference Is Late

An accuracy rule (weight 0.30) expects the customer registry by 18:00. At 17:00 the reference is unfinalized; at 18:30 it is still missing.

**Answer:** At 17:00, accuracy is `INSUFFICIENT_DATA` (`REFERENCE_NOT_READY`), partial score; not N/A. After 18:00, a separate **reference delivery SLA** rule may `FAIL` past deadline with evidence, while accuracy stays `U` until the reference finalizes. HOLD/ALERT actions follow risk policy; **never confuse an SLA delay with every customer record being factually wrong**.

### Exercise 13 — What Must the Dashboard Say?

A dataset has `score_decided_only=97` with weighted coverage only 40%, as accuracy and timeliness are `U`. The owner needs to decide on exposing an end-of-day customer dashboard.

**Answer guide:** Display `score_lower–upper`, `SCORE_PARTIAL`, 40% coverage, the list of `U` rules, and recheck deadlines. Never treat 97 as a "quality certificate." Gates depend on hard rules, SLAs, complete sources, and consumer policy; if finalized data is required, HOLD until sufficient evidence arrives.

## 18. Implementation Checklist and Acceptance Criteria

Before releasing a composite score to business consumers, verify:

- [ ] Correct **entity/grain**, dataset snapshot, tenant/source/partition, and `as_of`.
- [ ] Expected rule instances sourced from **independent policy + manifest**, with checksums/versions.
- [ ] No unexplained expected scopes with zero rules.
- [ ] Rule weights non-negative, not double-multiplied by dimension weights, summing per configuration.
- [ ] PASS/FAIL have policy evidence; U has reason/owner/recheck; N/A has scope/approval.
- [ ] Missing results caught via `LEFT JOIN`, never excluded from denominators.
- [ ] Execution failures and data quality outcomes recorded on **two separate axes**.
- [ ] Only evidenced N/A excluded from applicable weight; U/M retained.
- [ ] `score_lower`, `score_upper`, `decision_coverage`, and `scoring_status` reported.
- [ ] Never emit 100 when all rules are N/A or expected manifest is absent.
- [ ] Hard-gate failures, unknown mandatory evidence, and source completeness checked independently.
- [ ] Per-dimension/source/partition scores use **grain-appropriate weights**, not observed rows when sources can drop.
- [ ] Cross-period scores compared directly only when **policy, rules, applicability, and grain match**.
- [ ] Full audit trail and versioning for scores, policies, evidence, and retries.
- [ ] Dashboard supports U/M/N drill-down with reasons, owners, deadlines, and never marks partial scores "PASS."
- [ ] Retry/recheck workflows, N/A spike alerts, missing-result alerts, SLAs, and consumer reconciliations defined.

**A high-value integration test:** Intentionally force a worker timeout on a heavily weighted accuracy rule. The score must not jump, it must not become N/A, coverage must drop, and status must become `SCORE_PARTIAL`. Once the worker recovers with PASS evidence, the lower bound rises; with FAIL evidence, the upper bound drops. Both cases retain the prior score version for reconciliation.

## 19. Key Takeaways

- **A missing result differs from "not applicable," and both differ from "insufficient data."** Expected checks yielding no result are `MISSING_RESULT`, N/A requires applicability evidence, and `U` marks applicable rules lacking decisive evidence.
- **Never assign 0 or 100 to U/M or drop them silently from denominators.** With PASS=1/FAIL=0, retain U/M in applicable weight and compute **`score_lower`, `score_upper`, and `decision_coverage`**. Exclude only evidenced, policy-backed N/A.
- **Never treat a conditional decided-only score as a finalized dataset-wide score.** When coverage is low, publish `SCORE_PARTIAL` and uncertainty; if all rules are evidenced N/A, report N/A—**not 100**; if manifest is missing, report a configuration error.
- **Hard gates, incomplete source windows, and reference deadlines** must be checked independently of weighted scores. A failing check pipeline does not prove data is wrong; a high score cannot excuse a hard-rule FAIL.
- In `DATA_QUALITY`, combine **data profiling, manifests, PostgreSQL, Java 17, evidence ledgers, monitoring, idempotent retries, and versioned policies** to publish responsible scores across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than flattering scores by ignoring unknowns.
