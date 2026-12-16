# Testing False Positives, False Negatives, and Threshold Stability

## Lesson Objectives

In **DATA_QUALITY** systems, an anomaly-flagging or record-quarantine rule frequently relies on a **risk score** and a **decision threshold**. For instance, whenever risk score is 75/100 or higher, the system flags the record for investigation. Yet the question “is threshold 75 good?” **cannot** be answered solely by how many records were flagged, the PASS rate, or whether the code runs without error.

At least three distinct issues must be separated:

1. **False positive (FP):** the data actually **meets requirements**, yet the system flags it as **requiring error handling**.
2. **False negative (FN):** the data actually **has an issue**, yet the system **fails to flag it**.
3. **Threshold stability:** when adjusting the threshold slightly, switching observation periods, switching tenants, or experiencing data distribution shifts, do decisions and error rates swing too violently?

This lesson belongs to the **Quality Testing** chapter on the topic **“Testing False Positives, False Negatives, and Threshold Stability.”** Its content connects directly to the core goal of the **DATA_QUALITY** module: evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, alongside hands-on profiling, rules, metrics, anomaly detection, record quarantine, and quality gates in **SQL/Java**.

After this lesson, learners can:

- Define independent **ground truth / adjudication**, the positive class, applicability scope, grain, and snapshot before computing FP/FN.
- Compute **TP, FP, FN, TN**, precision, recall, FPR, FNR, specificity, accuracy, and **balanced accuracy** using exact denominators.
- Avoid confusing **unverified records** with TN, or **out-of-scope** records with PASS.
- Test **thresholds including inclusive boundary points**, missing scores, and missing scope, ensuring rule implementations strictly match specifications.
- Compare candidate thresholds **70, 75, and 80** across quality metrics, error costs, and sensitivity rather than optimizing an arbitrary number.
- Distinguish **decision stability under threshold changes** from **quality stability across time/cohorts**.
- Reproduce a PostgreSQL scenario with **30 source cases**: **24 audit-labeled**, **4 pending verification**, and **2 out-of-scope**, distributed across periods W1/W2.
- Practice **Java 17** to apply a threshold accurately and perform independent confusion-matrix analysis; design CI tests, shadow evaluations, monitoring, incident playbooks, and 40+ exercises.

**Note:** All scores, labels, cost weights, and dates in this lesson are **synthetic educational fixtures**. Risk scores alone do not prove data is bad; audit labels are assumed to come from an **independent verification source**. Production requires authoritative evidence, reviewer permissions, label reliability controls, and versioned audits.

---

## 1. “False Positives” and “False Negatives” Have Meaning Only Against Ground Truth

An anomaly-detection pipeline might flag an event because:

- A required field is missing a value.
- A monetary amount diverges significantly from a reference record.
- A value falls outside its historical distribution range.
- Arrival frequency spikes unexpectedly.
- A record appears potentially duplicated.
- A composite score built from multiple quality signals exceeds the threshold.

**Being flagged does not automatically prove the data is bad.** Legitimate business exceptions exist: promotional campaigns, approved zero-price items, newly onboarded tenants, seasonal patterns, or volume spikes when an upstream source expands.

Likewise, **not being flagged does not guarantee the data is valid**. A defective event may carry a low risk score because input features lacked signal, rules missed a use case, reference data was flawed, or the threshold was set too high.

### 1.1. Two Label Types Must Remain Separate

| Label | Who / what determines it? | Purpose |
| --- | --- | --- |
| **Prediction**: `FLAG` / `NO_FLAG` | Rule engine based on score, threshold, version, and scope. | Operational decision: triage, quarantine, alerting. |
| **Ground truth**: `BAD` / `GOOD` | Reviewer / authoritative source with snapshot evidence. | Proves whether a decision was a false alert or a miss. |
| **PENDING_TRUTH** | Sufficiently reliable conclusion not yet available. | Tracks the unverified region excluded from FP/FN counts. |
| **NOT_APPLICABLE** | Policy places the record outside this rule's population. | Excluded from the rule's confusion matrix. |
| **UNKNOWN_SCORE** | Missing input signals needed to score the case. | HOLD / inspect inputs; never default to `NO_FLAG`. |

Creating labels by setting truth to `BAD` whenever **score >= threshold** produces circular self-validation. The system then looks FP/FN-free even when the rule breaks business reality. **Truth must be independent** of predictions.

### 1.2. Defining the Positive Class

Throughout this lesson:

- **Positive truth** = `BAD`: the record genuinely violates quality requirements per the verification source.
- **Positive prediction** = `FLAG`: the system requests investigation or handling.
- **Negative truth** = `GOOD`: the record is confirmed valid.
- **Negative prediction** = `NO_FLAG`.

Switching the positive class to “valid record” inverts the meanings of TP/FP/FN. Always declare the positive class explicitly in every dashboard, query, and test record.

### 1.3. The Confusion Matrix

| | Truth = BAD | Truth = GOOD |
| --- | ---: | ---: |
| Prediction = **FLAG** | **TP**: true defect detected | **FP**: false alert |
| Prediction = **NO_FLAG** | **FN**: missed defect | **TN**: true negative |

For an audit set with complete labels:

\[
N_{\mathrm{audited}}=TP+FP+FN+TN.
\]

These four cells count **only** records that are **in scope, carry evidence-backed BAD/GOOD labels, and have valid predictions**. Cases awaiting audit, missing scores, or outside rule scope are tracked **separately**.

### 1.4. Examples of a False Positive and a False Negative

Assume rule `R-RISK-001:v1` uses threshold 75:

- **W105** has score **85**, prediction **FLAG**, yet audit confirms `GOOD` ⇒ **FP**.
- **W104** has score **73**, prediction **NO_FLAG**, yet audit confirms `BAD` ⇒ **FN**.
- **W101** has score **92**, truth `BAD` ⇒ **TP**.
- **W111** has score **55**, truth `GOOD` ⇒ **TN**.

**Technical distinction:** These outputs can follow the **threshold formula 100% accurately** and still be FP/FN **against business truth**. This is not necessarily a bug in the `>=` comparison; it can reflect weak signals, an unsuitable threshold, or unmodeled business exceptions.

## 2. Metrics and Denominators: Never Swap Denominators to Look Better

### 2.1. Precision, Recall, and Miss Rate

\[
\mathrm{Precision}=\frac{TP}{TP+FP}.
\]

Among labeled alerts, what fraction are genuinely `BAD`?

\[
\mathrm{Recall}\ (\mathrm{TPR})=\frac{TP}{TP+FN}.
\]

Among verified `BAD` cases, what fraction did the system catch?

\[
\mathrm{FNR}=\frac{FN}{TP+FN}=1-\mathrm{Recall}.
\]

**FNR** captures the **miss rate** across audited `BAD` records. When `BAD` is rare, absolute `FN` counts may look small while carrying severe business cost. Never report `FN=1` alone without `TP+FN`.

### 2.2. False-Positive Rate and Specificity

\[
\mathrm{FPR}=\frac{FP}{FP+TN},\qquad
\mathrm{Specificity}=\frac{TN}{FP+TN}.
\]

**FPR** is the proportion of **GOOD records wrongly flagged**, not `FP / total alerts`. The ratio `FP/(TP+FP)` is the **false discovery proportion** (`1 - precision`) among labeled alerts.

For example, `FP = 5` means very different things when:

- There are 10 GOOD ⇒ FPR = 50%.
- There are 1,000 GOOD ⇒ FPR = 0.5%.

Therefore, never evaluate `FP` in isolation from `GOOD`.

### 2.3. Accuracy and Balanced Accuracy

\[
\mathrm{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}.
\]

\[
\mathrm{BalancedAccuracy}
=\frac{\mathrm{Recall}+\mathrm{Specificity}}{2}.
\]

If 99.9% of source records are `GOOD`, a rule that always outputs `NO_FLAG` scores nearly 99.9% accuracy yet achieves **0% recall on BAD**. Never select thresholds by accuracy alone—especially when true defect prevalence varies across sources or tenants.

### 2.4. Zero Denominators

- Zero labeled alerts (`TP+FP=0`) ⇒ **precision is undefined**, not 100%.
- Zero audited BAD (`TP+FN=0`) ⇒ **recall/FNR are undefined**.
- Zero audited GOOD (`FP+TN=0`) ⇒ **FPR/specificity are undefined**.
- Zero labels ⇒ **FP/FN cannot be determined**.
- Rule skipped due to timeout ⇒ **RULE_NOT_EXECUTED**, never default to `NO_FLAG`.

Use `NULLIF(denominator,0)` in SQL; APIs and dashboards should render **N/A / INSUFFICIENT_EVIDENCE** alongside the raw numerator and denominator.

### 2.5. Audit Coverage and Applicability Coverage

Suppose we observe:

- 30 source records.
- 2 records out of scope for the rule.
- 28 records in scope.
- 24 records with `BAD`/`GOOD` truth.
- 4 records pending verification.

Then:

\[
\mathrm{AuditCoverage}
=\frac{24}{28}\approx85.71\%.
\]

And:

\[
\mathrm{ApplicabilityCoverage}
=\frac{28}{30}\approx93.33\%.
\]

**85.71% audit coverage does not prove labels are random or representative.** If reviewers audit only `FLAG` alerts, precision over reviewed alerts can be estimated, yet **recall cannot be inferred** because `NO_FLAG` cases lack verification.

### 2.6. Flag Rate Is Not True Defect Detection Rate

\[
\mathrm{FlagRate}=\frac{N_{\mathrm{FLAG\ on\ in\_scope}}}
{N_{\mathrm{in\_scope\ with\ valid\ score}}}.
\]

Flag rate requires **no ground truth**. It measures **operational review/quarantine load**, not alert accuracy. While unlabeled data remains, `FlagRate` includes unverified alerts, whereas precision should be measured only on the **audited set**.

## 3. Threshold Contract for DATA_QUALITY

### 3.1. Example Rule Specification

Rule ID: `R-RISK-001:v1`.

- Grain: one source `case_id` at `source_snapshot_id`; exclude technical retries.
- Scope: `applicable=true` under the stream's data contract.
- Score: integer **0–100**, where **higher score indicates higher data risk**.
- Initial operating threshold: **75**.
- Comparison: **`risk_score >= threshold`** yields `FLAG`.
- If `risk_score < threshold`, yield `NO_FLAG`.
- If `applicable=false` ⇒ `NOT_APPLICABLE` regardless of score.
- If scope metadata is missing ⇒ `UNKNOWN_SCOPE`.
- If score is missing or out of domain ⇒ `UNKNOWN_SCORE/INVALID_SCORE`.
- If threshold is missing or out of domain ⇒ `INVALID_POLICY`, do not publish.
- Ground truth is assigned `BAD/GOOD` by **independent adjudication**.
- Candidate thresholds to evaluate: **70, 75, and 80**.
- Threshold, scoring, label, and snapshot versions must all be persisted and auditable.

### 3.2. Two Separate Contracts

**Rule implementation contract:** given `score=75`, `threshold=75`, `applicable=true`, return `FLAG`. Given `score=74`, return `NO_FLAG`. Given `applicable=false`, even `score=96` must return `NOT_APPLICABLE`. This can be **verified via golden test cases without ground truth**.

**Business quality evaluation contract:** compare engine predictions against independent `BAD/GOOD` labels across a representative dataset; measure FP/FN, precision, recall, FPR, and drift. This **cannot be proved merely by golden tests of comparison syntax**.

### 3.3. Never Apply a Shared Threshold Without Evidence

A score of 75 in tenant A need not match 75 in tenant B when:

- Source systems, schemas, or scoring versions differ.
- `BAD` base rates differ.
- Quality rules carry different business criticality.
- One tenant provides extra features or has high `UNKNOWN` field rates.
- Financial values, data sensitivity, or error consequences differ.
- Scores are uncalibrated across cohorts.

Depending on the contract, thresholds may vary by **rule/source/tenant/risk tier**, yet avoid “over-tuning to a few known incidents” that overfits or neglects smaller groups. Any segmentation requires **rationale, sufficient sample size, an owner, and stability tests**.

## 4. Before Looking at Metrics: How to Collect Ground Truth

### 4.1. Adjudication Must Be Independent

A trustworthy review workflow:

1. Fixes **population, snapshot/as-of, tenant, and grain** prior to sampling.
2. Samples deliberately across both **FLAG and NO_FLAG**; near-threshold cases may be oversampled.
3. Gives reviewers **independent business evidence**: authoritative sources, documents, master references, mappings, and effective dates.
4. Keeps scores/predictions **blinded from reviewers whenever feasible** to reduce confirmation bias.
5. Provides **`BAD/GOOD/UNRESOLVED`** choices rather than forcing guesses without evidence.
6. Supports second-reviewer arbitration or escalation for disagreements and critical records.
7. Persists `review_version`, `evidence_ref`, review timestamp, and labeling guidelines.
8. Stores selection probabilities / stratum weights when estimating rates over larger populations.
9. Keeps test fixtures, tuning sets, holdouts, and production shadow samples strictly separated.
10. Supports correcting reviewer errors while **preserving full audit history**.

**Never** define ground truth as `truth_label = (risk_score >= 75)`, and never treat unreviewed records as `GOOD` merely because the detector did not flag them.

### 4.2. Selection Bias and Verification Bias

If a team only audits alerts, the labeled pool consists primarily of `FLAG` cases. Then:

- Precision **among reviewed alerts** can be estimated if selection within alerts is representative.
- Recall and FNR cannot be accurately estimated without auditing `NO_FLAG` records.
- FPR cannot be accurately compared without knowing how many `GOOD` records lie inside `NO_FLAG`.
- Thresholds look artificially strong when computed purely on model-selected cases.

To evaluate the full stream, **audit non-alerts as well**, using stratified probability sampling and proper weights. Whenever near-threshold cases or rare `BAD` cases are oversampled, unweighted sample ratios do not represent true population rates.

### 4.3. Do Not Automatically Equate Anomalies with Business Defects

A price-anomaly transaction formally approved by finance may be `GOOD` under business truth. A low-score transaction with a duplicate ID and missing source lineage may be `BAD`. An “anomaly risk” rule supplies **signals**, not final authority.

Examples across all six quality dimensions:

| Quality dimension | Ground truth likely required |
| --- | --- |
| **Completeness** | Manifests, source IDs, required fields, and eligibility rules. |
| **Validity** | Domains, schemas, value contracts, and policy versions. |
| **Accuracy** | Authoritative source records, invoices, and master data. |
| **Consistency** | Cross-field, cross-system, temporal, and currency alignment. |
| **Uniqueness** | Business keys, event IDs, source versions, and canonical state. |
| **Timeliness** | Event/ingestion/publication times, deadlines, watermarks, and SLAs. |

**A risk-score threshold cannot substitute for hard validation rules** on known structural/integrity violations such as missing critical primary keys or forbidden cross-tenant references.

## 5. Illustrative Dataset: Two Periods, Two Tenants, Three Thresholds

The fixture uses two **independent observation periods**:

- **W1:** December 1, 2026.
- **W2:** December 8, 2026.

Each period contains **15 cases**: 12 verified `BAD`/`GOOD`, two pending labels, and one out-of-scope. Two tenants **A/B** appear in the source.

There are **exactly 30 unique `case_id` values**, with no technical retries modeled here. Each period contains:

- **6 verified BAD**.
- **6 verified GOOD**.
- **2 PENDING_TRUTH**.
- **1 NOT_APPLICABLE**.

The **24 BAD/GOOD labels** were assigned independently of scores; a 50% `BAD` rate in the audited set is an **educational fixture design**, not an assumption about production defect prevalence.

### 5.1. List of 24 Verified Cases

| ID | Period | Tenant | Truth | Score | Prediction at threshold 75 |
| --- | --- | --- | --- | ---: | --- |
| W101 | W1 | A | BAD | 92 | FLAG / TP |
| W102 | W1 | A | BAD | 82 | FLAG / TP |
| W103 | W1 | A | BAD | 76 | FLAG / TP |
| W104 | W1 | A | BAD | 73 | NO_FLAG / FN |
| W105 | W1 | A | GOOD | 85 | FLAG / FP |
| W106 | W1 | A | GOOD | 74 | NO_FLAG / TN |
| W107 | W1 | B | BAD | 88 | FLAG / TP |
| W108 | W1 | B | BAD | 69 | NO_FLAG / FN |
| W109 | W1 | B | GOOD | 81 | FLAG / FP |
| W110 | W1 | B | GOOD | 72 | NO_FLAG / TN |
| W111 | W1 | B | GOOD | 55 | NO_FLAG / TN |
| W112 | W1 | B | GOOD | 20 | NO_FLAG / TN |
| W201 | W2 | A | BAD | 95 | FLAG / TP |
| W202 | W2 | A | BAD | 83 | FLAG / TP |
| W203 | W2 | A | BAD | 78 | FLAG / TP |
| W204 | W2 | A | BAD | 74 | NO_FLAG / FN |
| W205 | W2 | A | GOOD | 84 | FLAG / FP |
| W206 | W2 | A | GOOD | 76 | FLAG / FP |
| W207 | W2 | B | BAD | 89 | FLAG / TP |
| W208 | W2 | B | BAD | 71 | NO_FLAG / FN |
| W209 | W2 | B | GOOD | 79 | FLAG / FP |
| W210 | W2 | B | GOOD | 73 | NO_FLAG / TN |
| W211 | W2 | B | GOOD | 58 | NO_FLAG / TN |
| W212 | W2 | B | GOOD | 30 | NO_FLAG / TN |

At threshold 75, **FP IDs** = W105, W109, W205, W206, W209; **FN IDs** = W104, W108, W204, W208. Tracing concrete IDs clarifies exactly why metrics shift across thresholds.

### 5.2. Six Cases Excluded from the Confusion Matrix

| ID | Period | Tenant | Score | Status | Verdict at threshold 75 |
| --- | --- | --- | ---: | --- | --- |
| W113 | W1 | A | 75 | In scope, no truth yet | FLAG / PENDING_TRUTH |
| W114 | W1 | B | 65 | In scope, no truth yet | NO_FLAG / PENDING_TRUTH |
| W115 | W1 | B | 96 | Out of scope | NOT_APPLICABLE |
| W213 | W2 | A | 80 | In scope, no truth yet | FLAG / PENDING_TRUTH |
| W214 | W2 | B | 72 | In scope, no truth yet | NO_FLAG / PENDING_TRUTH |
| W215 | W2 | B | 90 | Out of scope | NOT_APPLICABLE |

Two important points:

- W113 has score **equal to 75** ⇒ `FLAG` under **`>=`**, though **it is not yet known whether it is TP or FP**.
- W115/W215 have very high scores yet are **out of scope** ⇒ **not** flagged by this rule. Skipping applicability checks generates spurious alerts outside the rule's population.

---

## 6. PostgreSQL 14+: Separating Scoring Data from Truth Sources

The SQL uses **temporary tables/views** in **a single session**, requiring no extensions or streaming brokers. This is a synthetic illustration of measurement mechanics, **not** a statistical model trained on company data.

### 6.1. Creating the Case and Independent Audit Tables

~~~sql
CREATE TEMP TABLE scored_cases (
    case_id text PRIMARY KEY,
    period_id text NOT NULL
        CHECK (period_id IN ('W1','W2')),
    tenant_id text NOT NULL
        CHECK (tenant_id IN ('A','B')),
    applicable boolean NOT NULL,
    risk_score integer NOT NULL
        CHECK (risk_score BETWEEN 0 AND 100)
);

CREATE TEMP TABLE independent_audits (
    case_id text PRIMARY KEY
        REFERENCES scored_cases(case_id),
    truth_label text NOT NULL
        CHECK (truth_label IN ('BAD','GOOD')),
    evidence_ref text NOT NULL,
    review_version text NOT NULL
);

CREATE TEMP TABLE candidate_thresholds (
    threshold integer PRIMARY KEY
        CHECK (threshold BETWEEN 0 AND 100)
);

INSERT INTO candidate_thresholds VALUES
    (70),(75),(80);
~~~

`independent_audits` stores **truth** from the assumed authoritative reviewer/source; `scored_cases` stores detector scores. Keeping them separate prevents predicted `FLAG` outputs from leaking into ground truth.

### 6.2. Seeding All 30 Source Cases

~~~sql
INSERT INTO scored_cases (
    case_id,period_id,tenant_id,applicable,risk_score
)
VALUES
    ('W101','W1','A',TRUE,92),
    ('W102','W1','A',TRUE,82),
    ('W103','W1','A',TRUE,76),
    ('W104','W1','A',TRUE,73),
    ('W105','W1','A',TRUE,85),
    ('W106','W1','A',TRUE,74),
    ('W107','W1','B',TRUE,88),
    ('W108','W1','B',TRUE,69),
    ('W109','W1','B',TRUE,81),
    ('W110','W1','B',TRUE,72),
    ('W111','W1','B',TRUE,55),
    ('W112','W1','B',TRUE,20),
    ('W113','W1','A',TRUE,75),
    ('W114','W1','B',TRUE,65),
    ('W115','W1','B',FALSE,96),

    ('W201','W2','A',TRUE,95),
    ('W202','W2','A',TRUE,83),
    ('W203','W2','A',TRUE,78),
    ('W204','W2','A',TRUE,74),
    ('W205','W2','A',TRUE,84),
    ('W206','W2','A',TRUE,76),
    ('W207','W2','B',TRUE,89),
    ('W208','W2','B',TRUE,71),
    ('W209','W2','B',TRUE,79),
    ('W210','W2','B',TRUE,73),
    ('W211','W2','B',TRUE,58),
    ('W212','W2','B',TRUE,30),
    ('W213','W2','A',TRUE,80),
    ('W214','W2','B',TRUE,72),
    ('W215','W2','B',FALSE,90);
~~~

Check:

~~~sql
SELECT period_id,
       COUNT(*) AS source_rows,
       COUNT(*) FILTER (WHERE applicable)
           AS in_scope,
       COUNT(*) FILTER (WHERE NOT applicable)
           AS out_of_scope
FROM scored_cases
GROUP BY period_id
ORDER BY period_id;
~~~

Each period has **15 source rows**, **14 in-scope**, and **1 out-of-scope**. Overall: **30, 28, 2**.

### 6.3. Seeding the 24 Audit Labels

~~~sql
INSERT INTO independent_audits (
    case_id,truth_label,evidence_ref,review_version
)
VALUES
    ('W101','BAD','review:W101','audit-v1'),
    ('W102','BAD','review:W102','audit-v1'),
    ('W103','BAD','review:W103','audit-v1'),
    ('W104','BAD','review:W104','audit-v1'),
    ('W105','GOOD','review:W105','audit-v1'),
    ('W106','GOOD','review:W106','audit-v1'),
    ('W107','BAD','review:W107','audit-v1'),
    ('W108','BAD','review:W108','audit-v1'),
    ('W109','GOOD','review:W109','audit-v1'),
    ('W110','GOOD','review:W110','audit-v1'),
    ('W111','GOOD','review:W111','audit-v1'),
    ('W112','GOOD','review:W112','audit-v1'),

    ('W201','BAD','review:W201','audit-v1'),
    ('W202','BAD','review:W202','audit-v1'),
    ('W203','BAD','review:W203','audit-v1'),
    ('W204','BAD','review:W204','audit-v1'),
    ('W205','GOOD','review:W205','audit-v1'),
    ('W206','GOOD','review:W206','audit-v1'),
    ('W207','BAD','review:W207','audit-v1'),
    ('W208','BAD','review:W208','audit-v1'),
    ('W209','GOOD','review:W209','audit-v1'),
    ('W210','GOOD','review:W210','audit-v1'),
    ('W211','GOOD','review:W211','audit-v1'),
    ('W212','GOOD','review:W212','audit-v1');
~~~

**Do not insert fabricated labels for W113/W114/W213/W214** merely because scores exist. References like `review:Wxxx` are **synthetic placeholders**; production systems must point to ACL-protected documents or case records so truth tables cannot be edited arbitrarily.

### 6.4. Checking Label Completeness and Scope Integrity

~~~sql
SELECT
    c.period_id,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE c.applicable)
        AS applicable_rows,
    COUNT(a.case_id) AS audited_rows,
    COUNT(*) FILTER (
        WHERE c.applicable AND a.case_id IS NULL
    ) AS pending_truth,
    COUNT(*) FILTER (WHERE NOT c.applicable)
        AS not_applicable,
    COUNT(*) FILTER (WHERE a.truth_label='BAD')
        AS truth_bad,
    COUNT(*) FILTER (WHERE a.truth_label='GOOD')
        AS truth_good
FROM scored_cases c
LEFT JOIN independent_audits a
  ON a.case_id=c.case_id
GROUP BY c.period_id
ORDER BY c.period_id;

-- No audit label should be attached to an out-of-scope case.
SELECT c.case_id
FROM scored_cases c
JOIN independent_audits a ON a.case_id=c.case_id
WHERE NOT c.applicable;
~~~

Each period: **15 total, 14 applicable, 12 audited, 2 pending, 1 N/A, 6 BAD, 6 GOOD**. The final anti-check returns **0 rows**. In production, this acts as a preflight preventing out-of-scope labels from distorting confusion matrices.

## 7. Testing Threshold Implementation with Separate Golden Cases

There are **two distinct testing activities**:

- **Golden threshold tests:** input `(score, scope, threshold)` produces an explicitly specified **FLAG / NO_FLAG / UNKNOWN / NOT_APPLICABLE / INVALID** output.
- **FP/FN evaluation:** compares **FLAG/NO_FLAG** against independent **BAD/GOOD truth**.

Never treat `BAD/GOOD` labels as expected outputs of a threshold comparison rule: a rule perfectly faithful to spec can still incur FP/FN against business truth.

### 7.1. Set of 14 Golden Cases

~~~sql
CREATE TEMP TABLE threshold_goldens (
    test_id text PRIMARY KEY,
    applicable boolean,
    risk_score integer,
    threshold integer,
    expected_prediction text NOT NULL
);

INSERT INTO threshold_goldens VALUES
    ('G01',TRUE,74,75,'NO_FLAG'),
    ('G02',TRUE,75,75,'FLAG'),
    ('G03',TRUE,76,75,'FLAG'),
    ('G04',TRUE, 0,75,'NO_FLAG'),
    ('G05',TRUE,100,75,'FLAG'),
    ('G06',FALSE,96,75,'NOT_APPLICABLE'),
    ('G07',TRUE,70,70,'FLAG'),
    ('G08',TRUE,80,80,'FLAG'),
    ('G09',TRUE,79,80,'NO_FLAG'),
    ('G10',NULL,85,75,'UNKNOWN_SCOPE'),
    ('G11',TRUE,NULL,75,'UNKNOWN_SCORE'),
    ('G12',TRUE,75,NULL,'INVALID_POLICY'),
    ('G13',TRUE,101,75,'INVALID_SCORE'),
    ('G14',TRUE,75,-1,'INVALID_POLICY');
~~~

The last four cases test evidence and policy errors rather than letting the detector emit `NO_FLAG`. In `scored_cases`, table constraints reject out-of-range scores; `threshold_goldens` **intentionally permits them** to exercise malformed-input branches.

### 7.2. One Shared Implementation Across Golden and Observed Data

First construct a unified input view; golden rows retain `expected_prediction`, while observed rows carry independent `truth_label`.

~~~sql
CREATE TEMP VIEW threshold_inputs AS
SELECT
    'GOLDEN'::text AS population,
    g.test_id AS case_id,
    NULL::text AS period_id,
    NULL::text AS tenant_id,
    g.applicable,
    g.risk_score,
    g.threshold,
    g.expected_prediction,
    NULL::text AS truth_label
FROM threshold_goldens g

UNION ALL

SELECT
    'OBSERVED'::text AS population,
    c.case_id,
    c.period_id,
    c.tenant_id,
    c.applicable,
    c.risk_score,
    t.threshold,
    NULL::text AS expected_prediction,
    a.truth_label
FROM scored_cases c
CROSS JOIN candidate_thresholds t
LEFT JOIN independent_audits a
  ON a.case_id=c.case_id;

CREATE TEMP VIEW threshold_decisions AS
SELECT
    i.*,
    'R-RISK-001:v1'::text AS rule_version,
    CASE
        WHEN applicable IS NULL
            THEN 'UNKNOWN_SCOPE'
        WHEN NOT applicable
            THEN 'NOT_APPLICABLE'
        WHEN risk_score IS NULL
            THEN 'UNKNOWN_SCORE'
        WHEN threshold IS NULL
          OR threshold NOT BETWEEN 0 AND 100
            THEN 'INVALID_POLICY'
        WHEN risk_score NOT BETWEEN 0 AND 100
            THEN 'INVALID_SCORE'
        WHEN risk_score >= threshold
            THEN 'FLAG'
        ELSE 'NO_FLAG'
    END AS prediction
FROM threshold_inputs i;
~~~

**Rule precedence:** `NOT_APPLICABLE` takes precedence over score/policy validation in this example; production jobs can also validate policy configuration once at run level before any records so an invalid policy blocks the entire job. Values inside `candidate_thresholds` are guaranteed to lie in 0–100. Never coalesce `UNKNOWN_SCORE` into `NO_FLAG`.

### 7.3. Running the 14 Golden Cases

~~~sql
SELECT
    COUNT(*) AS golden_cases,
    COUNT(*) FILTER (
        WHERE prediction=expected_prediction
    ) AS matched,
    COUNT(*) FILTER (
        WHERE prediction IS DISTINCT FROM expected_prediction
    ) AS mismatched
FROM threshold_decisions
WHERE population='GOLDEN';

SELECT test_id,score,expected_prediction,prediction
FROM (
    SELECT
        case_id AS test_id,
        risk_score AS score,
        expected_prediction,
        prediction
    FROM threshold_decisions
    WHERE population='GOLDEN'
) x
WHERE prediction IS DISTINCT FROM expected_prediction;
~~~

Expected: **14 golden cases, 14 matched, 0 mismatched**, and the second query returns zero rows. `G02` tests **inclusive boundary equality at 75**, `G06` confirms out-of-scope cases are never flagged even at `score=96`, and `G11` proves missing scores do not silently turn negative.

**14/14 golden matches ≠ zero false positives or false negatives.** Golden tests verify only policy implementation; FP/FN are measured below on verified cases.

## 8. Classifying TP/FP/FN/TN from Independent Labels

### 8.1. Mapping to Confusion Classes

~~~sql
CREATE TEMP VIEW threshold_evaluations AS
SELECT
    d.*,
    CASE
        WHEN population='GOLDEN'
         AND prediction=expected_prediction
            THEN 'TEST_MATCH'
        WHEN population='GOLDEN'
            THEN 'TEST_MISMATCH'
        WHEN prediction='NOT_APPLICABLE'
            THEN 'NOT_APPLICABLE'
        WHEN prediction NOT IN ('FLAG','NO_FLAG')
            THEN 'UNKNOWN_PREDICTION'
        WHEN truth_label IS NULL
            THEN 'PENDING_TRUTH'
        WHEN truth_label='BAD' AND prediction='FLAG'
            THEN 'TP'
        WHEN truth_label='BAD' AND prediction='NO_FLAG'
            THEN 'FN'
        WHEN truth_label='GOOD' AND prediction='FLAG'
            THEN 'FP'
        WHEN truth_label='GOOD' AND prediction='NO_FLAG'
            THEN 'TN'
        ELSE 'UNCLASSIFIED'
    END AS evidence_class
FROM threshold_decisions d;
~~~

Two columns easily confused:

- `prediction` is the rule output (`FLAG` / `NO_FLAG`).
- `evidence_class` evaluates that prediction **against truth** (`TP`/`FP`/`FN`/`TN`), or `PENDING_TRUTH` / `NOT_APPLICABLE`.

A `PENDING_TRUTH` case can be `FLAG` yet stay **PENDING_TRUTH**—never count it as TP simply due to a high score. Likewise, `NO_FLAG` never turns an `UNKNOWN` or pending case into `TN`.

### 8.2. Inspecting Every Record at Threshold 75

~~~sql
SELECT
    period_id,tenant_id,case_id,risk_score,
    prediction,truth_label,evidence_class
FROM threshold_evaluations
WHERE population='OBSERVED'
  AND threshold=75
ORDER BY period_id,case_id;
~~~

Records worth inspecting:

- **FP:** W105, W109, W205, W206, W209.
- **FN:** W104, W108, W204, W208.
- **PENDING_TRUTH:** W113, W114, W213, W214.
- **NOT_APPLICABLE:** W115 and W215 (despite scores of 96 and 90).

There are **13 audited alerts** at threshold 75 (**8 TP + 5 FP**). Yet **total physical alerts** across the 28 applicable cases equal **15** because W113 and W213 are also flagged while awaiting truth.

Therefore **precision = 8/13**, **not** 8/15; the two unverified alerts must be tracked in a separate pending metric.

### 8.3. Building Confusion Matrices by Period and Overall

~~~sql
CREATE TEMP VIEW confusion_by_period AS
SELECT
    CASE
        WHEN GROUPING(period_id)=1 THEN 'ALL'
        ELSE period_id
    END AS period_scope,
    threshold,
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (WHERE evidence_class='TP')
        AS tp,
    COUNT(*) FILTER (WHERE evidence_class='FP')
        AS fp,
    COUNT(*) FILTER (WHERE evidence_class='FN')
        AS fn,
    COUNT(*) FILTER (WHERE evidence_class='TN')
        AS tn,
    COUNT(*) FILTER (
        WHERE evidence_class='PENDING_TRUTH'
    ) AS pending_truth,
    COUNT(*) FILTER (
        WHERE evidence_class='NOT_APPLICABLE'
    ) AS not_applicable
FROM threshold_evaluations
WHERE population='OBSERVED'
GROUP BY GROUPING SETS (
    (period_id,threshold),
    (threshold)
);

SELECT *
FROM confusion_by_period
ORDER BY period_scope,threshold;
~~~

**Per-period** results:

| Period | Threshold | TP | FP | FN | TN | Pending truth | N/A |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 | **70** | 5 | 4 | 1 | 2 | 2 | 1 |
| W1 | **75** | 4 | 2 | 2 | 4 | 2 | 1 |
| W1 | **80** | 3 | 2 | 3 | 4 | 2 | 1 |
| W2 | **70** | 6 | 4 | 0 | 2 | 2 | 1 |
| W2 | **75** | 4 | 3 | 2 | 3 | 2 | 1 |
| W2 | **80** | 3 | 1 | 3 | 5 | 2 | 1 |

**Combined two-period** results:

| Threshold | TP | FP | FN | TN | Audited = TP+FP+FN+TN |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **70** | **11** | **8** | **1** | **4** | **24** |
| **75** | **8** | **5** | **4** | **7** | **24** |
| **80** | **6** | **3** | **6** | **9** | **24** |

Across all three thresholds, **24 audited + 4 pending + 2 N/A = 30 source cases**. Never sum rows across the three thresholds into 90 business records: those represent **three policy evaluations on the same 30 cases** for sensitivity comparison.

### 8.4. Computing Metrics in SQL with Safe Denominators

~~~sql
CREATE TEMP VIEW threshold_metrics AS
SELECT
    period_scope,threshold,observed_rows,
    tp,fp,fn,tn,pending_truth,not_applicable,
    (tp+fp+fn+tn) AS audited,
    ROUND(100.0*tp/NULLIF(tp+fp,0),2)
        AS precision_pct,
    ROUND(100.0*tp/NULLIF(tp+fn,0),2)
        AS recall_pct,
    ROUND(100.0*fn/NULLIF(tp+fn,0),2)
        AS fnr_pct,
    ROUND(100.0*fp/NULLIF(fp+tn,0),2)
        AS fpr_pct,
    ROUND(100.0*tn/NULLIF(fp+tn,0),2)
        AS specificity_pct,
    ROUND(
        100.0*(tp+tn)/NULLIF(tp+fp+fn+tn,0),
        2
    ) AS accuracy_pct,
    ROUND(
        50.0*tp/NULLIF(tp+fn,0)
        + 50.0*tn/NULLIF(fp+tn,0),
        2
    ) AS balanced_accuracy_pct,
    (8*fn + fp) AS loss_fn8_fp1,
    (fn + 4*fp) AS loss_fn1_fp4
FROM confusion_by_period;

SELECT *
FROM threshold_metrics
ORDER BY period_scope,threshold;
~~~

All rates use **audited BAD/GOOD labels**. If either `BAD` or `GOOD` is absent, `NULLIF` yields NULL rather than fabricating 100%.

## 9. Analyzing Three Thresholds on the Same Dataset

### 9.1. Combined Two-Period Metrics

| Metric | Threshold 70 | Threshold 75 | Threshold 80 |
| --- | ---: | ---: | ---: |
| TP | **11** | **8** | **6** |
| FP | **8** | **5** | **3** |
| FN | **1** | **4** | **6** |
| TN | **4** | **7** | **9** |
| Precision | **57.89%** | **61.54%** | **66.67%** |
| Recall / TPR | **91.67%** | **66.67%** | **50.00%** |
| FNR | **8.33%** | **33.33%** | **50.00%** |
| FPR | **66.67%** | **41.67%** | **25.00%** |
| Accuracy | **62.50%** | **62.50%** | **62.50%** |

**Key takeaway:** All three thresholds have **the exact same 62.50% accuracy**, yet:

- Threshold **70** misses only **1 BAD**, at the cost of flagging **8 GOOD** wrongly.
- Threshold **75** misses **4 BAD** and falsely flags **5 GOOD**.
- Threshold **80** misses **6 BAD**, leaving just **3 FP**.

Anyone picking a threshold by “highest accuracy” has **zero basis to decide** here. Decisions require weighing **error costs, max tolerable recall/FPR, hard-rule tiers, and alert review capacity**.

### 9.2. No Threshold Satisfies Every Constraint Simultaneously

Suppose a consumer enforces:

- **FNR ≤ 20%** to avoid missing too many `BAD` records.
- **FPR ≤ 40%** to curb false alerts sent to operations.

Check:

| Threshold | FNR ≤ 20%? | FPR ≤ 40%? | Verdict |
| --- | --- | --- | --- |
| 70 | 8.33% ⇒ pass | 66.67% ⇒ fail | **HOLD** |
| 75 | 33.33% ⇒ fail | 41.67% ⇒ fail | **HOLD** |
| 80 | 50.00% ⇒ fail | 25.00% ⇒ pass | **HOLD** |

**No candidate qualifies** under this contract. The proper response is to **improve signals/models/rules, add hard deterministic checks, tier reviews, or revisit business-approved error budgets**—never tweak denominators or relax limits arbitrarily and mark it “passed.”

### 9.3. Cost-Sensitive Risk Trade-offs

When `FN` and `FP` carry unequal impacts, define an **illustrative loss function**:

\[
L(t)=C_{\mathrm{FN}}\cdot FN(t)+
C_{\mathrm{FP}}\cdot FP(t).
\]

**Scenario A:** missing a severe defect costs more than a false alert: `C_FN=8` and `C_FP=1`.

| Threshold | Loss = 8×FN + FP |
| --- | ---: |
| 70 | **16** |
| 75 | **37** |
| 80 | **51** |

Among **these three candidates** under these illustrative weights, threshold **70** minimizes total loss, **yet still violates the `FPR ≤ 40%` constraint** above.

**Scenario B:** manual false-alert triage is expensive: `C_FN=1`, `C_FP=4`:

| Threshold | Loss = FN + 4×FP |
| --- | ---: |
| 70 | **33** |
| 75 | **24** |
| 80 | **18** |

Threshold **80** yields the lowest loss among the three candidates. **This is not a production deployment recommendation**: these weights are purely didactic; real threshold selection demands stakeholder approval, representative data, critical-tier verification, alert budgets, and holdout validation.

### 9.4. Optimizing Cost Can Still Miss Critical Records

W108 has truth `BAD` with score only **69**. Thresholds 70, 75, and 80 all miss W108. If W108 represents a cross-tenant foreign-key violation or critical financial error, lowering the threshold endlessly to “catch everything” is not the answer. Check instead:

- Which scoring features were missing or dropped?
- Should a hard validation rule `BLOCK` it regardless of risk score?
- Did the reference source use the right version and as-of timestamp?
- Would a **two-stage decision** (hard rules + risk score + manual review) work better?
- Is W108's audit label reliable and unambiguous?

Whenever `GOOD` scores overlap or exceed `BAD` scores, **no single threshold can cleanly separate the classes**. Improve the underlying rules and models instead of endlessly tuning the threshold knob.

## 10. Testing Decision Stability Under Threshold Changes

### 10.1. Defining “Small Threshold Shift, Large Impact”

For a rule `score >= t`, compare two policies over the **same cases and scoring version**:

\[
\mathrm{DecisionFlipRate}(t_1,t_2)
=
\frac{\#\{i:\hat y_i(t_1)\ne \hat y_i(t_2)\}}
{\#\{\text{in-scope cases with valid score}\}}.
\]

This measures **policy decision sensitivity**, not which threshold is right. To see how many flips affect FP vs FN, **independent ground truth** is required.

Moving from **70 to 80** flips audited cases with `70 ≤ score < 80` from `FLAG` to `NO_FLAG`:

- W1: **W103, W104, W106, W110** (4/12 audited).
- W2: **W203, W204, W206, W208, W209, W210** (6/12 audited).

Combined: **10/24 audited ≈ 41.67%** change verdicts. Across **all in-scope** scored cases, the two `PENDING_TRUTH` cases at scores 75 and 72 also flip, yielding **12/28 ≈ 42.86%**. Both fractions are exact on **different populations**; name the population explicitly.

### 10.2. SQL: Listing Cases Sensitive Between Two Thresholds

~~~sql
WITH paired AS (
    SELECT
        case_id,period_id,tenant_id,truth_label,
        MAX(risk_score) AS risk_score,
        MAX(prediction) FILTER (
            WHERE threshold=70
        ) AS decision_70,
        MAX(prediction) FILTER (
            WHERE threshold=80
        ) AS decision_80
    FROM threshold_evaluations
    WHERE population='OBSERVED'
      AND applicable
    GROUP BY
        case_id,period_id,tenant_id,truth_label
)
SELECT
    case_id,period_id,tenant_id,risk_score,
    truth_label,decision_70,decision_80
FROM paired
WHERE decision_70<>decision_80
ORDER BY period_id,case_id;
~~~

Output contains **12 in-scope rows** flipping verdict: **10 audited + 2 pending truth**. To restrict to FP/FN impact analysis, filter `truth_label IN ('BAD','GOOD')` for the **10 rows**.

### 10.3. Measuring the ±2 Boundary Band

At threshold 75, define the near-threshold band:

\[
\lvert score-75\rvert\le2.
\]

Audited cases inside this band: **W103 (76), W104 (73), W106 (74), W204 (74), W206 (76), W210 (73)**—that is, **6/24 = 25%**.

~~~sql
SELECT
    period_id,
    COUNT(*) AS audited_rows,
    COUNT(*) FILTER (
        WHERE ABS(risk_score-75)<=2
    ) AS near_threshold_rows,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE ABS(risk_score-75)<=2
        )/NULLIF(COUNT(*),0),2
    ) AS near_threshold_pct
FROM threshold_evaluations
WHERE population='OBSERVED'
  AND threshold=75
  AND truth_label IN ('BAD','GOOD')
GROUP BY period_id
ORDER BY period_id;
~~~

Each period has **3/12 = 25%** audited cases within ±2 of 75. This is a **descriptive figure on the fixture**, not a forecast probability. For integer thresholds, always specify whether bounds are inclusive or exclusive.

### 10.4. Flip Rate Is Not Error Rate

A `GOOD` record flipping from `FLAG` at 70 to `NO_FLAG` at 80 **eliminates an FP**. A `BAD` record flipping the same way **creates an FN**. Break flips down by **ground truth**:

- Among the 10 audited flips: **5 BAD** (W103, W104, W203, W204, W208) turn into **misses** when moving from 70 to 80; **5 GOOD** (W106, W110, W206, W209, W210) are spared false alerts.
- W1 shifts **2 BAD + 2 GOOD**; W2 shifts **3 BAD + 3 GOOD**.
- Cases with scores outside `[70, 80)` keep identical predictions across both thresholds, though they may still be FP/FN at both.

Total errors `(FP + FN)` across the 24 cases stays **9** at 70, 75, and 80, yet **the error composition shifts markedly**.

## 11. Temporal Stability Differs from Threshold Stability

### 11.1. Holding Threshold 75 Fixed Between W1 and W2

| Metric | W1 | W2 |
| --- | ---: | ---: |
| Audited BAD / GOOD | 6 / 6 | 6 / 6 |
| TP | 4 | 4 |
| FP | **2** | **3** |
| FN | 2 | 2 |
| TN | **4** | **3** |
| Precision | **66.67%** | **57.14%** |
| Recall | **66.67%** | **66.67%** |
| FPR | **33.33%** | **50.00%** |
| FNR | **33.33%** | **33.33%** |
| Accuracy | **66.67%** | **58.33%** |

This shows **metric variation over time while holding the policy fixed**. FPR rises from 2/6 to 3/6, yet each period contains only **12 audited cases**. **Never claim statistically significant drift** from two tiny cohorts; collect more observations, compute confidence intervals, control cohort mix, and inspect label consistency.

### 11.2. Measuring Stability Within vs. Across Cohorts

**Threshold sensitivity:** hold data, scoring version, and audit labels fixed; vary threshold 70/75/80. Measures **policy sensitivity**.

**Temporal stability:** hold threshold and scoring version fixed; compare W1 vs W2 on independent cohorts. Exposed to **data, label, and population drift**.

**Code stability:** hold inputs, threshold, and rule version fixed; do repeated runs return identical decisions? Verifies determinism, idempotency, rounding, and absence of race conditions.

**Operational stability:** under upstream lag, missing scores, delayed watermarks, or pending labels, do alert and quarantine counts remain interpretable? Measure **availability and evidence coverage** separately from score accuracy.

**Hysteresis stability:** when scores oscillate 74 ↔ 76 over time, a static threshold-75 rule flaps on and off repeatedly. An “alert at ≥ 80, clear below 70” policy requires persisted state and sequence tests—it is **not equivalent** to a static threshold of 75.

### 11.3. Never Mistake a Rule-Version Change for “Data Improvement”

If last month ran threshold 70 and this month uses 80, a drop in flag rate does not prove cleaner data. Always:

1. Pin a shared source snapshot when comparing rule versions.
2. Run old and new thresholds in shadow mode with explicit versions.
3. Compare confusion metrics across the **exact same audited labels**.
4. Check whether sources, tenants, channels, or volume patterns shifted.
5. Track label corrections or review-version changes.
6. Preserve historical verdicts and issue corrected revisions if needed.

Whenever changing thresholds, record `threshold_policy_version`; whenever changing score formulas, record `scoring_model_version`. A score of 75 in a new model need **not mean the same thing** as 75 in the old model.

## 12. Stratifying by Tenant: Aggregates Hide Affected Subgroups

Stream-wide evaluation is only one lens. When sources A and B differ in **prevalence, score distribution, and business behavior**, one global threshold can swamp one group with false alerts while missing defects in another.

### 12.1. SQL: Confusion Matrix by Tenant

~~~sql
SELECT
    tenant_id,
    threshold,
    COUNT(*) FILTER (WHERE evidence_class='TP')
        AS tp,
    COUNT(*) FILTER (WHERE evidence_class='FP')
        AS fp,
    COUNT(*) FILTER (WHERE evidence_class='FN')
        AS fn,
    COUNT(*) FILTER (WHERE evidence_class='TN')
        AS tn
FROM threshold_evaluations
WHERE population='OBSERVED'
  AND truth_label IN ('BAD','GOOD')
GROUP BY tenant_id,threshold
ORDER BY tenant_id,threshold;
~~~

At threshold **75**:

| Tenant | Truth BAD | Truth GOOD | TP | FP | FN | TN | FPR | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 8 | 4 | **6** | **3** | **2** | **1** | **75.00%** | **75.00%** |
| B | 4 | 8 | **2** | **2** | **2** | **6** | **25.00%** | **50.00%** |

In this synthetic audit set, tenant A has more `BAD` cases while tenant B has more `GOOD`. **Precision, FPR, and recall differ sharply by tenant**, yet each group has just **12 labeled records**. Do not allege bias or unfair thresholding without checking **selection bias, reference truth, sample sizes, sources, and cohort policies**.

### 12.2. Simpson's Paradox and Composition-Adjusted Metrics

If tenant A's share of traffic grows, the global flag rate can rise **even if quality inside every tenant remains constant**. Conversely, aggregate precision can appear to improve purely from source-mix shifts rather than better detection.

To compare W1 and W2 fairly:

- Report **counts and rates per tenant, source, and channel**.
- Compare under identical **audit policies, truth definitions, and scoring versions**.
- Use macro/weighted metrics with **meaningful business weights** instead of assuming equal cohort size.
- Separate base-rate shifts from rule shifts.
- Never use a deliberately balanced 50/50 BAD/GOOD audit sample to estimate raw production prevalence.

If a cohort lacks sufficient verified samples, report **INSUFFICIENT_EVIDENCE** rather than forcing fragile estimates.

## 13. Statistical Uncertainty: Point Estimates Are Not Enough

### 13.1. Why Two Small Periods Do Not Prove Drift

At threshold 75, W1 has FPR **2/6 = 33.33%** and W2 has **3/6 = 50.00%**—a **16.67-percentage-point** swing from a sample of just **six audited GOOD cases** each. Flipping one record moves FPR substantially.

In production:

- Compute appropriate proportion confidence intervals (e.g., **Wilson** intervals under independent random sampling).
- With stratified or oversampled audits, incorporate **sampling weights / inclusion probabilities** and matching uncertainty estimators rather than naive IID formulas.
- Bootstrap by **business key, source partition, or correlated cluster** so retries or related records are not falsely treated as independent.
- Always publish raw `BAD/GOOD` sample sizes alongside percentages.
- Track **multiple consecutive periods**, seasonality, release calendars, and schema/source shifts.
- Never claim “proven stable” merely because statistical power was too low to reject change.

A wide confidence interval means **insufficient evidence**, not “threshold stability guaranteed.”

### 13.2. Which Metrics Shift When Prevalence Shifts?

Even with identical sensitivity (recall) and specificity (1 − FPR), **precision depends heavily on BAD base rate**. Illustrative example:

- Recall = 80%.
- FPR = 10%.
- At 1% BAD prevalence:
  \[
  \mathrm{Precision}
  =\frac{0.8\times0.01}
         {0.8\times0.01+0.1\times0.99}
  \approx7.48\%.
  \]
- At 20% BAD prevalence:
  \[
  \mathrm{Precision}
  =\frac{0.8\times0.2}
         {0.8\times0.2+0.1\times0.8}
  \approx66.67\%.
  \]

Both scenarios share **identical recall and FPR** yet show vastly different precision. That is a mathematical property of predictive value, **not** a code bug. Never transplant precision measured on a balanced 50/50 audit sample directly into a rare-defect production stream without adjusting for **prevalence and sampling scheme**.

### 13.3. Tuning–Validation–Holdout Separation

Never select a threshold and evaluate its final fitness solely on the exact same labels used to pick it.

A disciplined workflow:

1. **Define loss weights and minimum quality bounds** with the business owner before inspecting test results.
2. **Development/tuning set:** propose candidate thresholds.
3. **Validation set:** compare candidates, check false-alarm/recall bounds, inspect subgroups.
4. **Temporal or source holdout:** unlock only once a candidate is frozen; measure generalization.
5. **Shadow deployment:** run the proposed threshold without affecting live publications.
6. **Canary with rollback:** monitor alert volume, findings, and SLAs.
7. **Production monitoring:** watch prevalence shifts, score drift, reviewer disagreement, and calibration.
8. **Versioning / effective dates:** trace exactly which threshold produced which decision in each period.

Tuning on the fixture's 24 labels makes comparisons among 70/75/80 **purely descriptive on this fixture**, not proof of future performance.

### 13.4. Calibration vs. Thresholding

A risk score of 80/100 **does not automatically mean** an 80% probability of `BAD`. If scores come from heuristic weighted sums, probabilistic interpretation requires a **calibration study** against independent truth (reliability diagrams, Brier score, expected calibration error under policy).

Updating a scoring model version can shift the entire score distribution even when source data is unchanged. Never carry `threshold=75` blindly across model versions as if the scale stayed fixed.

## 14. Java 17: Testing Thresholds and Independent Confusion Matrix Analysis

The code below uses **Java 17 standard libraries only**. It implements a pure `predict` function, runs **14 golden boundary tests**, and evaluates a **separate observed population** with synthetic independent audit labels to compute TP/FP/FN/TN.

**This is an algorithmic demo, not connected to PostgreSQL.** Fixture rows match the SQL dataset for cross-verification, while production systems need storage access layers, integrity checks, source/adjudication versions, and environment-parity integration tests.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class FalseAlertsMissesThresholdStability {

    enum Decision {
        FLAG, NO_FLAG, NOT_APPLICABLE,
        UNKNOWN_SCOPE, UNKNOWN_SCORE,
        INVALID_POLICY, INVALID_SCORE
    }

    enum Truth { BAD, GOOD }

    record Golden(
        String id, Boolean applicable, Integer score,
        Integer threshold, Decision expected
    ) {}

    record CaseRow(
        String id, String period, String tenant,
        boolean applicable, int score
    ) {}

    record Evaluation(
        CaseRow row, Decision prediction,
        String evidenceClass
    ) {}

    static Decision predict(
        Boolean applicable, Integer score, Integer threshold
    ) {
        if (applicable == null)
            return Decision.UNKNOWN_SCOPE;
        if (!applicable)
            return Decision.NOT_APPLICABLE;
        if (score == null)
            return Decision.UNKNOWN_SCORE;
        if (threshold == null
                || threshold < 0 || threshold > 100)
            return Decision.INVALID_POLICY;
        if (score < 0 || score > 100)
            return Decision.INVALID_SCORE;
        return score >= threshold
            ? Decision.FLAG : Decision.NO_FLAG;
    }

    static List<Golden> goldenCases() {
        return List.of(
            new Golden("G01",true,74,75,Decision.NO_FLAG),
            new Golden("G02",true,75,75,Decision.FLAG),
            new Golden("G03",true,76,75,Decision.FLAG),
            new Golden("G04",true,0,75,Decision.NO_FLAG),
            new Golden("G05",true,100,75,Decision.FLAG),
            new Golden("G06",false,96,75,Decision.NOT_APPLICABLE),
            new Golden("G07",true,70,70,Decision.FLAG),
            new Golden("G08",true,80,80,Decision.FLAG),
            new Golden("G09",true,79,80,Decision.NO_FLAG),
            new Golden("G10",null,85,75,Decision.UNKNOWN_SCOPE),
            new Golden("G11",true,null,75,Decision.UNKNOWN_SCORE),
            new Golden("G12",true,75,null,Decision.INVALID_POLICY),
            new Golden("G13",true,101,75,Decision.INVALID_SCORE),
            new Golden("G14",true,75,-1,Decision.INVALID_POLICY)
        );
    }

    static List<CaseRow> observedCases() {
        return List.of(
            new CaseRow("W101","W1","A",true,92),
            new CaseRow("W102","W1","A",true,82),
            new CaseRow("W103","W1","A",true,76),
            new CaseRow("W104","W1","A",true,73),
            new CaseRow("W105","W1","A",true,85),
            new CaseRow("W106","W1","A",true,74),
            new CaseRow("W107","W1","B",true,88),
            new CaseRow("W108","W1","B",true,69),
            new CaseRow("W109","W1","B",true,81),
            new CaseRow("W110","W1","B",true,72),
            new CaseRow("W111","W1","B",true,55),
            new CaseRow("W112","W1","B",true,20),
            new CaseRow("W113","W1","A",true,75),
            new CaseRow("W114","W1","B",true,65),
            new CaseRow("W115","W1","B",false,96),

            new CaseRow("W201","W2","A",true,95),
            new CaseRow("W202","W2","A",true,83),
            new CaseRow("W203","W2","A",true,78),
            new CaseRow("W204","W2","A",true,74),
            new CaseRow("W205","W2","A",true,84),
            new CaseRow("W206","W2","A",true,76),
            new CaseRow("W207","W2","B",true,89),
            new CaseRow("W208","W2","B",true,71),
            new CaseRow("W209","W2","B",true,79),
            new CaseRow("W210","W2","B",true,73),
            new CaseRow("W211","W2","B",true,58),
            new CaseRow("W212","W2","B",true,30),
            new CaseRow("W213","W2","A",true,80),
            new CaseRow("W214","W2","B",true,72),
            new CaseRow("W215","W2","B",false,90)
        );
    }

    static Map<String,Truth> independentAudit() {
        Map<String,Truth> result = new HashMap<>();

        for (String id : List.of(
                "W101","W102","W103","W104","W107","W108",
                "W201","W202","W203","W204","W207","W208"
        )) {
            result.put(id,Truth.BAD);
        }

        for (String id : List.of(
                "W105","W106","W109","W110","W111","W112",
                "W205","W206","W209","W210","W211","W212"
        )) {
            result.put(id,Truth.GOOD);
        }

        return Map.copyOf(result);
    }

    static String classify(
        Decision prediction, Truth truth
    ) {
        if (prediction == Decision.NOT_APPLICABLE)
            return "NOT_APPLICABLE";
        if (prediction != Decision.FLAG
                && prediction != Decision.NO_FLAG)
            return "UNKNOWN_PREDICTION";
        if (truth == null)
            return "PENDING_TRUTH";
        if (truth == Truth.BAD)
            return prediction == Decision.FLAG ? "TP" : "FN";
        return prediction == Decision.FLAG ? "FP" : "TN";
    }

    static class Confusion {
        int tp, fp, fn, tn, pending, notApplicable, unknown;

        void add(String cls) {
            switch (cls) {
                case "TP" -> tp++;
                case "FP" -> fp++;
                case "FN" -> fn++;
                case "TN" -> tn++;
                case "PENDING_TRUTH" -> pending++;
                case "NOT_APPLICABLE" -> notApplicable++;
                default -> unknown++;
            }
        }

        int audited() { return tp+fp+fn+tn; }
        int sourceRows() {
            return audited()+pending+notApplicable+unknown;
        }
        int expectedLoss(int fnCost, int fpCost) {
            return fn*fnCost+fp*fpCost;
        }

        String rate(int numerator, int denominator) {
            if (denominator == 0) return "N/A";
            return String.format(
                Locale.ROOT,"%.2f%%",
                100.0*numerator/denominator
            );
        }

        String summary(String label) {
            return label
                + " TP=" + tp + " FP=" + fp
                + " FN=" + fn + " TN=" + tn
                + " PENDING=" + pending
                + " NA=" + notApplicable
                + " precision=" + rate(tp,tp+fp)
                + " recall=" + rate(tp,tp+fn)
                + " FPR=" + rate(fp,fp+tn)
                + " FNR=" + rate(fn,tp+fn)
                + " loss(8,1)=" + expectedLoss(8,1);
        }
    }

    static Confusion evaluate(
        List<CaseRow> rows,
        Map<String,Truth> audited,
        int threshold,
        String periodFilter
    ) {
        Confusion result = new Confusion();
        for (CaseRow row : rows) {
            if (periodFilter != null
                    && !periodFilter.equals(row.period()))
                continue;

            Decision predicted =
                predict(row.applicable(),row.score(),threshold);
            String cls = classify(
                predicted,audited.get(row.id())
            );
            result.add(cls);
        }
        return result;
    }

    static void require(
        boolean condition, String message
    ) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<String> goldenMismatches = new ArrayList<>();
        for (Golden g : goldenCases()) {
            Decision actual = predict(
                g.applicable(),g.score(),g.threshold()
            );
            if (actual != g.expected()) {
                goldenMismatches.add(g.id());
            }
        }
        System.out.println(
            "GOLDEN=" + goldenCases().size()
            + " mismatches=" + goldenMismatches
        );
        require(goldenMismatches.isEmpty(),"GOLDEN_FAILED");

        List<CaseRow> rows = observedCases();
        Map<String,Truth> audits = independentAudit();
        require(rows.size() == 30,"SOURCE_SIZE");
        require(audits.size() == 24,"AUDIT_SIZE");

        int[] thresholds = {70,75,80};
        int[][] expected = {
            // threshold, TP,FP,FN,TN,PENDING,NA,loss(8,1)
            {70,11,8,1,4,4,2,16},
            {75,8,5,4,7,4,2,37},
            {80,6,3,6,9,4,2,51}
        };

        for (int i=0;i<thresholds.length;i++) {
            Confusion m = evaluate(
                rows,audits,thresholds[i],null
            );
            System.out.println(m.summary(
                "threshold=" + thresholds[i]
            ));

            require(
                m.tp==expected[i][1]
                && m.fp==expected[i][2]
                && m.fn==expected[i][3]
                && m.tn==expected[i][4]
                && m.pending==expected[i][5]
                && m.notApplicable==expected[i][6]
                && m.sourceRows()==30
                && m.expectedLoss(8,1)==expected[i][7],
                "CONFUSION_MISMATCH_" + thresholds[i]
            );
        }

        Confusion w1 = evaluate(rows,audits,75,"W1");
        Confusion w2 = evaluate(rows,audits,75,"W2");
        require(
            w1.tp==4 && w1.fp==2 && w1.fn==2 && w1.tn==4,
            "W1_MISMATCH"
        );
        require(
            w2.tp==4 && w2.fp==3 && w2.fn==2 && w2.tn==3,
            "W2_MISMATCH"
        );

        int flipAll=0,flipAudited=0,nearAudited=0;
        for (CaseRow row:rows) {
            if (!row.applicable()) continue;
            boolean changed = predict(true,row.score(),70)
                != predict(true,row.score(),80);
            if (changed) {
                flipAll++;
                if (audits.containsKey(row.id())) flipAudited++;
            }
            if (audits.containsKey(row.id())
                    && Math.abs(row.score()-75)<=2) {
                nearAudited++;
            }
        }
        System.out.println(
            "flipsAll=" + flipAll
            + " flipsAudited=" + flipAudited
            + " nearAudited=" + nearAudited
        );
        require(
            flipAll==12 && flipAudited==10 && nearAudited==6,
            "THRESHOLD_SENSITIVITY_MISMATCH"
        );

        System.out.println(
            "RULE_TESTS_PASS_BUT_BUSINESS_ERRORS_REMAIN"
        );
    }
}
~~~

### 14.1. Interpreting the Java Output Semantically

- **`GOLDEN=14 mismatches=[]`**: `predict` matches all 14 contract expectations.
- Threshold 70: **TP 11, FP 8, FN 1, TN 4**, loss(8,1)=16.
- Threshold 75: **TP 8, FP 5, FN 4, TN 7**, loss(8,1)=37.
- Threshold 80: **TP 6, FP 3, FN 6, TN 9**, loss(8,1)=51.
- There are **4 PENDING_TRUTH** and **2 NOT_APPLICABLE** across all thresholds; neither enters TP/FP/FN/TN.
- Flips between 70 and 80: **12/28 in-scope**, including **10/24 audited**.
- Within ±2 of threshold 75: **6/24 audited**.
- `require` verifies consistency on the **synthetic fixture**, not risk-model accuracy in production.

**Java limitations:** Does not read live evidence, verify reviewer independence, compute confidence intervals or sampling weights, handle retries/CDC, emit Kafka events, or persist transactional sinks. Real deployments require **source snapshots, scoring model versions, audit authority, quality gates, and lineage**.

## 15. What Should a Threshold Test Suite Cover?

### 15.1. Boundary and Unknown-State Tests

| Test class | Example | Expected |
| --- | --- | --- |
| **Below threshold** | score=74, threshold=75 | NO_FLAG |
| **Equal to threshold** | score=75, threshold=75 | FLAG |
| **Above threshold** | score=76, threshold=75 | FLAG |
| **Lower score bound** | score=0 | NO_FLAG if in scope |
| **Upper score bound** | score=100 | FLAG when threshold ≤ 100 |
| **Out of scope** | applicable=false, score=96 | NOT_APPLICABLE |
| **Unknown scope** | applicable=NULL | UNKNOWN_SCOPE |
| **Missing score** | score=NULL | UNKNOWN_SCORE |
| **Out-of-domain score** | score=101 | INVALID_SCORE |
| **Threshold NULL** | threshold=NULL | INVALID_POLICY |
| **Out-of-domain threshold** | threshold=-1 | INVALID_POLICY |
| **Idempotent replay** | same input/snapshot/version | Identical prediction and zero extra side effects |
| **New scoring version** | score changes across models | Compare per version, never side-by-side blindly |
| **Policy change** | 70 → 80 on same cohort | Flips only records in sensitive band |
| **Out-of-scope high score** | score=90, N/A | Excluded from FP/TP |

### 15.2. Metamorphic and Property-Based Tests

Several properties can be verified without ground truth:

**Score monotonicity:** For fixed `scope=true` and threshold, increasing score can only transition `NO_FLAG → FLAG`, never the reverse.

**Threshold monotonicity:** For fixed `scope=true` and score, raising threshold can only transition `FLAG → NO_FLAG`, never the reverse.

**Inclusivity:** `score = threshold` must yield `FLAG`. Changing `>=` to `>` fails golden cases G02/G07/G08.

**N/A invariance:** With `applicable=false`, varying score from 0 to 100 keeps `NOT_APPLICABLE` under v1.

**Label independence:** Toggling audit truth `BAD ↔ GOOD` must never alter `prediction`; only `evidence_class` changes. If labels influence predictions, **data leakage** is likely present.

**Conservation:** `TP + FP + FN + TN + PENDING + N/A + UNKNOWN_PREDICTION` must equal total in-scope and out-of-scope snapshot cases—no dropped rows.

**Determinism:** Identical rule version, score inputs, and threshold produce identical predictions on replay. If scores use rolling/streaming state, pin as-of timestamps and source/reference versions.

**Cross-language parity:** SQL and Java must yield matching predictions with identical `NULL`/unknown semantics and inclusive boundary rules.

**Never substitute metamorphic tests for ground truth**: an implementation can be perfectly monotonic while still generating excessive FP/FN because the underlying score fails to separate `BAD` from `GOOD`.

### 15.3. High-Value Mutation Tests

| Deliberate defect | Golden or invariant that catches it |
| --- | --- |
| Replace `>=` with `>` | G02, G07, G08 |
| Skip applicability check | G06 and N/A high scores W115/W215 |
| Use `COALESCE(score,0)` | G11 |
| Silently accept NULL threshold | G12 |
| Silently clamp score 101 to 100 | G13 |
| Drop negative-threshold validation | G14 |
| Treat `PENDING` as `GOOD`/`TN` | Confusion conservation, `pending=4` |
| Sum the same 30 cases across 3 thresholds into 90 rows | Conservation per policy, business grain |
| Silently flip the positive class | Expected FP/FN IDs and confusion check |
| Compute FPR as `FP / total alerts` | Golden metric denominator tests |
| Pick threshold solely by accuracy | Three candidates share identical accuracy yet differ in cost |

A solid suite catches **code bugs**, while also testing **score inputs, truth integrity, versioning, and population boundaries**.

## 16. Quality Gates: Governance Policy Differs from Metrics

### 16.1. Conditions That Should BLOCK Immediately

- Score computation failed to run, critical inputs are missing, or unknown rates exceed policy limits.
- Source snapshot or manifest is missing, making the target population unverifiable.
- Same logical key has conflicting payloads/versions, risking mislabeling or duplicated outputs.
- Rule version or threshold lacks approval and effective date.
- Policy imposes **max FNR/FPR** constraints that no candidate meets on reliable validation data.
- Critical fields violate hard integrity rules (e.g., cross-tenant FK, missing key, negative monetary domain), regardless of risk score.
- Evaluation outputs contain duplicate audit IDs or unresolved label conflicts.
- `FLAG/NO_FLAG/UNKNOWN/N/A` partitioning breaks at unique event grain.

### 16.2. When to HOLD Instead of Auto-Deciding?

| Condition | Appropriate gate |
| --- | --- |
| Scores exist yet required evaluation cases lack truth | **HOLD_EVALUATION_EVIDENCE** for FP/FN conclusions. |
| Threshold has low FP yet FN exceeds tolerance | **HOLD_THRESHOLD_POLICY**. |
| Labels sampled only from alerts; non-alerts unaudited | **HOLD_RECALL_ESTIMATE**. |
| Drift reported on tiny sample sizes | **WATCH / INSUFFICIENT_SAMPLE**; avoid asserting root cause yet. |
| Candidate looks good on tuning yet lacks temporal holdout | **HOLD_RELEASE_VALIDATION**. |
| Source lacks verified manifest | **HOLD_SOURCE_COMPLETENESS**. |
| Unresolved critical records remain in quarantine | **HOLD_DATA_PUBLICATION** or BLOCK per policy. |

**A failing threshold report must never be “turned into PASS” by changing denominators or dropping hard cases from the audit sample.** Owners must address signals, rules, or business acceptance criteria.

### 16.3. A Cost- and Constraint-Aware Decision Gate

Illustrative policy example:

~~~text
threshold_policy=R-RISK-001:v1
candidate_thresholds=[70,75,80]
positive_truth=BAD
positive_prediction=FLAG
min_audited_BAD=6
min_audited_GOOD=6
max_FNR=20%
max_FPR=40%
cost_FN=8_units
cost_FP=1_unit
ground_truth_policy=audit-v1
decision=HOLD_THRESHOLD_POLICY
reason=NO_CANDIDATE_MEETS_BOTH_FNR_AND_FPR_LIMITS
fallback=DO_NOT_AUTOPUBLISH_WITH_UNVALIDATED_THRESHOLD
next_action=improve_signals_and_collect_independent_holdout
~~~

This block illustrates **one policy example**, not universal constants for all systems. Production minimum sample sizes must have statistical grounding, owner-approved cost weights/risk appetite, and a rollback plan.

## 17. Observability and Monitoring in the Pipeline

A **DATA_QUALITY** dashboard should separate **tested rule correctness**, **predictions on live traffic**, and **quality against audited truth**.

| Metric | Formula / scope | What to avoid |
| --- | --- | --- |
| `threshold_golden_match_rate` | Matched goldens / all expected goldens | Do not call it precision. |
| `in_scope_case_count` | Cases where the rule applies | Exclude out-of-scope records. |
| `valid_score_coverage` | In-scope valid score / in-scope | Missing score ≠ NO_FLAG. |
| `flag_rate` | FLAG / in-scope scored | Do not call it true defect rate. |
| `pending_truth_count` | In-scope lacking authoritative label | Never convert into TN. |
| `audit_coverage` | Labeled / in-scope | Do not equate with representative sampling. |
| `TP/FP/FN/TN` | Audited BAD/GOOD + valid predictions only | Never count unreviewed alerts as TP. |
| `precision/recall` | TP/(TP+FP); TP/(TP+FN) | Exact denominators required. |
| `FPR/FNR` | FP/(FP+TN); FN/(TP+FN) | Never call FP/alerts the FPR. |
| `critical_FN_count` | Missed critical BAD cases | Do not bury inside averages. |
| `near_threshold_share` | Scores within defined band | State ±width and population. |
| `threshold_flip_rate` | Verdicts flipping across candidates | Separate audited vs all in-scope. |
| `false_alert_cost` | FP × approved unit cost | Do not treat synthetic cost weights as real money. |
| `temporal_metric_delta` | Same threshold/version across periods | Account for intervals, sample size, and mix. |
| `score_distribution_drift` | Quantiles / PSI / KS comparisons | Drift ≠ certain defect. |
| `truth_prevalence` | BAD / labeled in audit sample | Balanced samples do not reflect production prevalence. |
| `reviewer_disagreement` | Label disputes, pending evidence | Label quality is a prerequisite. |
| `rule_execution_lag` | As-of until evaluation completes | Track timeliness separately from accuracy. |
| `quarantine_backlog_age` | Age of pending/quarantined alerts | Operational impact. |
| `source_manifest_coverage` | Received / expected once closed | Never infer expected from received. |
| `policy_revision_count` | Threshold / scoring revisions | Separate policy drift from data drift. |

### 17.1. Evidence-Rich Alert Payload

~~~text
DATA_QUALITY / THRESHOLD_EVALUATION
dataset=quality_risk_demo
source_snapshot=fixture-2026-12
as_of=2026-12-10T09:00:00+07:00
rule_id=R-RISK-001
rule_version=v1
audit_version=audit-v1
threshold=75
positive_truth=BAD
positive_prediction=FLAG
observed_source_cases=30
in_scope=28
audited=24
pending_truth=4
out_of_scope=2
TP=8
FP=5
FN=4
TN=7
precision=61.54%
recall=66.67%
FPR=41.67%
FNR=33.33%
accuracy=62.50%
near_threshold_plus_minus_2=6/24
flip_70_vs_80_audited=10/24
constraint_FNR_max=20%
constraint_FPR_max=40%
gate=HOLD_THRESHOLD_POLICY
reason=BOTH_CONSTRAINTS_NOT_MET_AT_75
next_action=review_FN_cases_and_FP_cost_then_validate_new_candidate
~~~

Never put PII, sensitive payloads, proprietary contract values, or unredacted access-controlled evidence references into public metric labels.

### 17.2. Post-Deployment Verification Monitoring

Once a threshold is approved in a real scenario:

1. Monitor in-scope counts by source, tenant, date, and version.
2. Monitor alert triage throughput against SLAs and reviewer capacity.
3. Audit **random non-alerts** continuously to surface hidden FNs.
4. Audit alerts for false alarms and inter-reviewer agreement.
5. Track score histograms, percentiles, missing-feature rates, and drift.
6. Capture before/after snapshots across model or threshold changes.
7. Whenever trends move, diagnose **data drift, concept drift, label drift, selection bias, or pipeline defects**.
8. Shadow-test new candidates; never silently change production thresholds.
9. Record outcomes and correction versions when false alerts are exonerated or missed FNs are added.
10. Escalate critical FNs immediately even if average FNR stays within tolerance.

## 18. Incident Response for False Alerts, Misses, and Flapping Thresholds

### 18.1. When False Alerts Spike

- Identify exact `rule_version, scoring_model_version, threshold`, and source snapshot/as-of.
- Confirm flagged records are genuinely `GOOD` under authoritative truth rather than reviewers relying on outdated contracts.
- Compare score distributions, NULL features, source schemas, currency mappings, and timezones.
- Check legitimate exceptions: promotions, source migrations, expected spikes, seasonal campaigns.
- Measure FP rates by tenant, source, channel, and severity—not just globally.
- Distinguish scoring bugs, data drift, and missing rule exceptions.
- Never delete alerts from audit logs merely to make precision look better.
- Propose feature/rule fixes or threshold adjustments; add golden/regression tests.
- Shadow-evaluate on holdout data and check FN impact before cutting alert load.

### 18.2. When a Critical Defect Is Missed

- Confirm the `BAD` label against the authoritative source and effective timestamp.
- Trace input features and scoring calculations step by step for that record.
- Inspect missing source fields, NULL imputations, format conversions, and temporal joins.
- Verify threshold version, inclusive boundaries, and applicability scope.
- Check hard rules: should this known failure type `BLOCK` unconditionally regardless of risk score?
- Sample `NO_FLAG` records sharing similar patterns to uncover other hidden FNs.
- Determine whether downstream consumers already ingested or copied the bad data; assess blast radius.
- Quarantine/repair and publish versioned corrections within SLA.
- Add a regression test so the pattern cannot recur silently.
- Do not merely drop the threshold by 1 point if scores fail to separate `GOOD` from `BAD`.

### 18.3. When Alerts Flap Near the Threshold

Suppose the same source key receives updated scores:

~~~text
as_of=10:00  score=74  -> NO_FLAG
as_of=10:01  score=76  -> FLAG
as_of=10:02  score=74  -> NO_FLAG
as_of=10:03  score=76  -> FLAG
~~~

A stateless rule can fire **two opens and two closes** within three minutes. Mitigation options:

- Separate **per-record classification** from **notification policy**.
- Apply *debounce* or require N consecutive breaching windows **only when justified by business semantics**.
- Use **hysteresis**: open alert at `score ≥ 80`, clear only when `score < 70`.
- Key notification idempotency on `(source_key, rule_version, incident_episode)`.
- Persist prior state, timestamps, watermark/late arrivals, and corrections.
- Test **event ordering, replays, duplicate deliveries, state TTL, and restarts**—not isolated single events.
- For verified critical defects, never delay a hard `BLOCK` due to drift-oriented debounce/hysteresis rules.

**Never use a static threshold-75 confusion matrix to claim a hysteresis policy has been tested.** Hysteresis depends on time sequences and state, requiring dedicated sequence tests.

### 18.4. Post-Incident Reporting

After resolution, report:

- Original verdict, ground-truth evidence, and FP/FN outcome.
- Exact threshold, rule, source, and model versions applied.
- Denominators before/after remediation and any newly added labels.
- Affected case counts, consumer impacts, and verified financial/operational loss.
- Quality corrections, late resolutions, and source manifest verification.
- New golden tests, shadow/holdout metrics, and rollback decisions.
- Owner, deadline, approver, and audit trail.

**Never rewrite historical FP as TP via unverified label edits**, nor erase a reported FN after repairing the data. Issue a **revised adjudication** with explicit reason and version whenever new evidence emerges.

## 19. Common Analytical Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Labeling every `FLAG` as `BAD` | False positives vanish from metrics. | Independent `BAD`/`GOOD` truth. |
| Labeling every `NO_FLAG` as `GOOD` | False negatives stay hidden; inflated recall. | Audit non-alerts too. |
| Generating truth from the same score | Circular validation / data leakage. | Independent reviewers & evidence. |
| Auditing alerts only | Impossible to estimate FN or recall. | Include `NO_FLAG` sampling. |
| Calling `FP/(TP+FP)` the FPR | Wrong denominator. | `FPR = FP/(FP+TN)`. |
| Optimizing accuracy alone | Ignores unequal costs and class imbalance. | Track recall, FPR, cost + hard gates. |
| Counting `PENDING` as `TN` | Artificially inflated specificity/accuracy. | Keep `PENDING_TRUTH` separate. |
| Skipping scope check on high scores then counting FP | Wrong population metrics. | Evaluate applicability before prediction. |
| Reporting precision without checking base rate | Unportable across production streams. | Track prevalence, weights, and validation. |
| Tuning and reporting on the exact same labels | Overfitting and optimistic bias. | Separate tuning/holdout/shadow sets. |
| Carrying thresholds across model versions | Unaligned score scales. | Freeze scoring version or recalibrate. |
| Comparing W1/W2 under different thresholds | Confuses policy changes with data drift. | Pairwise shadow checks on same snapshot. |
| Using static thresholds to test hysteresis | Misses stateful notification/replay bugs. | Stateful event-sequence tests. |
| Reporting `%` without `n` | Small samples create false certainty. | Show numerator, denominator, uncertainty. |
| Deleting high-FPR alerts | Destroys evidence and masks logic bugs. | Authoritative sample audits. |
| Lowering thresholds to chase a critical FN | Floods FP while missing other errors. | Hard rules plus stronger features. |
| Defaulting `UNKNOWN_SCORE` to `NO_FLAG` | Missing-feature defects slip past undetected. | Route to HOLD/unknown channel. |
| Using `>` when spec requires `>=` | Off-by-one boundary defect. | Inclusive golden boundary tests. |
| Summing confusion counts across 3 thresholds | Triple-counts every record. | Keep `(case, policy_version)` grain. |
| Failing to pin model/rule snapshots | Results become non-reproducible. | Full versioning, lineage, and audit. |

## 20. Hands-On Exercises

Execute the views and tables in order: `scored_cases`, `independent_audits`, `candidate_thresholds`, `threshold_goldens`, `threshold_inputs`, `threshold_decisions`, `threshold_evaluations`, `confusion_by_period`, and `threshold_metrics`.

1. **Definitions:** explain the difference between prediction `FLAG` and ground truth `BAD`.
2. **Positive class:** with `positive = BAD`, describe TP, FP, FN, and TN using an order-data example.
3. **FP case:** why is W105 (`score=85`) an FP at threshold 75?
4. **FN case:** why is W104 (`score=73`) an FN at threshold 75?
5. **Test vs. evaluation:** G02 (`score=75`) expects `FLAG`; does that prove a real record is `BAD`?
6. **Boundary:** when `score = threshold = 75`, is the operator `>=` or `>`?
7. **N/A:** why does W115 (`score=96`) not produce an alert?
8. **Pending truth:** W113 (`score=75`) is `FLAG` yet unreviewed; why is it excluded from TP?
9. **Missing score:** what must `predict` return when `applicable=true` and `score=NULL`?
10. **Invalid policy:** may threshold `-1` be clamped silently to `0` and executed?
11. **Source counts:** verify each period has 15 rows, 14 in-scope, and 1 out-of-scope.
12. **Audit coverage:** compute `24/28` and explain why coverage alone does not prove representativeness.
13. **Confusion W1:** at 75, verify `TP=4, FP=2, FN=2, TN=4`.
14. **Confusion W2:** at 75, verify `TP=4, FP=3, FN=2, TN=3`.
15. **Combined periods:** at 75, why do we report `TP=8, FP=5, FN=4, TN=7` without adding `PENDING`?
16. **Precision:** compute `8/(8+5)` and explain the denominator.
17. **Recall/FNR:** compute `8/12` and `4/12` and interpret their meaning for missed defects.
18. **FPR/Specificity:** compute `5/12` and `7/12`, and contrast FPR with `1 - precision`.
19. **Accuracy:** show that all three thresholds share `15/24 = 62.5%` accuracy.
20. **Cost A:** compute losses under `FN cost = 8, FP cost = 1` for thresholds 70, 75, and 80.
21. **Cost B:** compute losses under `FN cost = 1, FP cost = 4` across the three candidates.
22. **Constraints:** test `FNR ≤ 20%` and `FPR ≤ 40%`; does any candidate satisfy both?
23. **FN IDs:** list all FNs at threshold 75 and suggest missing source/reference evidence to investigate.
24. **FP IDs:** list all FPs at threshold 75 and suggest valid business exceptions that could trigger false alerts.
25. **Threshold sensitivity:** why do only scores in `[70, 80)` flip verdicts between thresholds 70 and 80?
26. **Flip rate:** distinguish `10/24` audited flips from `12/28` in-scope flips.
27. **Near boundary:** verify `6/24` audited cases lie within ±2 points of 75.
28. **Threshold trade-off:** why does raising the threshold from 70 to 80 reduce FP while increasing FN?
29. **Temporal stability:** at threshold 75, why are W1 `FPR = 33.33%` and W2 `FPR = 50%` insufficient to prove drift?
30. **Tenant stratification:** compute TP/FP/FN/TN per tenant A/B at threshold 75.
31. **Composition:** if tenant A's volume share rises, why can the global alert rate shift even if per-tenant rules stay fixed?
32. **Prevalence:** explain why precision measured on a 50%-BAD sample cannot be applied unmodified to rare-BAD production data.
33. **Holdout:** explain how to split tuning, validation, and temporal holdout sets when selecting a threshold.
34. **Calibration:** does a risk score of 80 guarantee an 80% probability of `BAD`? What study is required?
35. **Golden cases:** run all 14 golden tests in SQL and Java; verify zero mismatches.
36. **Mutation test:** replace `>=` with `>`; which golden IDs catch the bug?
37. **Property test:** within fixed scope and threshold, can raising score ever change `FLAG` to `NO_FLAG`?
38. **Missing truth:** if reviewers lack evidence, should they default to `GOOD` so metrics are non-NULL?
39. **Reviewer bias:** when auditing `FLAG` only, which metrics remain estimable and which do not?
40. **Six dimensions:** give an example of a `NO_FLAG` record that still violates uniqueness or referential integrity.
41. **Hysteresis:** design a sequence test `74 → 76 → 74 → 76` and compare static vs enter-80/exit-70 policies.
42. **CI vs. runtime:** distinguish the golden rule-implementation gate from the quality-threshold acceptance gate.
43. **Critical FN:** why does W108 (`score=69`) warrant a dedicated rule rather than arbitrarily dropping the threshold?
44. **Source coverage:** if a manifest expects 1,000 rows yet only 700 arrive, does a clean confusion matrix permit publication?
45. **Incident:** when FPs jump after deploying model v2, list the artifacts and versions to capture immediately.
46. **Monitoring:** design a dashboard tracking flag rate, audit coverage, precision/recall/FPR/FNR, near-threshold share, policy drift, and quarantine SLA.
47. **Business approval:** draft a threshold decision proposal when no candidate satisfies both constraints simultaneously.
48. **Final summary:** write a report separating “threshold comparison code verified,” “sample FP/FN measured,” “generalization unverified,” and “current publication gate status.”

### Quick-Check Answers

- **Population:** 30 cases, 28 in-scope, 2 N/A, 24 audited `BAD/GOOD`, 4 `PENDING`. `AuditCoverage = 24/28 ≈ 85.71%`.
- **Goldens:** 14 test cases, **14 matched / 0 mismatched** for inclusive `score >= threshold`; **does not** mean FP = FN = 0.
- **Threshold 70:** **TP 11, FP 8, FN 1, TN 4**, precision **57.89%**, recall **91.67%**, FPR **66.67%**, FNR **8.33%**.
- **Threshold 75:** **TP 8, FP 5, FN 4, TN 7**, precision **61.54%**, recall **66.67%**, FPR **41.67%**, FNR **33.33%**.
- **Threshold 80:** **TP 6, FP 3, FN 6, TN 9**, precision **66.67%**, recall **50%**, FPR **25%**, FNR **50%**.
- **Accuracy across all three:** `15/24 = 62.50%`; accuracy cannot break the tie.
- **Cost FN=8, FP=1:** threshold 70 → **16**, 75 → **37**, 80 → **51**.
- **Cost FN=1, FP=4:** threshold 70 → **33**, 75 → **24**, 80 → **18**.
- **Constraints FNR ≤ 20% and FPR ≤ 40%:** **no candidate satisfies both**; gate is **HOLD_THRESHOLD_POLICY**.
- **W1 at 75:** TP 4, FP 2, FN 2, TN 4; **W2 at 75:** TP 4, FP 3, FN 2, TN 3.
- **By tenant at 75:** A: TP 6, FP 3, FN 2, TN 1; B: TP 2, FP 2, FN 2, TN 6.
- **FP IDs at 75:** W105, W109, W205, W206, W209. **FN IDs:** W104, W108, W204, W208.
- **12/28 in-scope** flip verdicts moving from 70 to 80, including **10/24 audited**. **6/24 audited** fall within ±2 of 75.
- **UNKNOWN/N/A** never produce TP/FP/FN/TN. Precision/recall cannot be inferred over unverified cases.
- **Balanced BAD/GOOD audit sample** is strictly pedagogical; real deployments require probability sampling, holdouts, and uncertainty bounds.
- **Critical rules and source completeness** must still run independently; a low risk score never grants immunity to invalid data.

## Key Takeaways

**Testing false alerts and misses requires independent ground truth, explicit positive-class definitions, and exact denominators.** A threshold can pass every golden boundary test yet still trigger excessive FP/FN in practice. **Stability** goes far beyond steady overall accuracy: it requires tracking **decision flips under threshold shifts, FP/FN across periods and tenants, sample sizes, prevalence shifts, score drift, unknown coverage, and cost impacts**. Only when PostgreSQL/Java pipelines combine versioned rules, principled audit sampling, hard quality gates, and evidence-backed corrections can a **DATA_QUALITY** platform select and operate thresholds reliably.