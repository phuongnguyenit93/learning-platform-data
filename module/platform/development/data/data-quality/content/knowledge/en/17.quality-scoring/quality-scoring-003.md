# Selecting Weights Based on Data Materiality

**Chapter:** Quality Scoring  
**Module:** `DATA_QUALITY`

A payments table has **99% completeness** and **99% validity**, yet one transaction was **recorded twice and charged twice**. Meanwhile, an internal article catalog table is missing illustrative images on 20% of its rows. If you simply average rule pass rates across the two tables, the payments table could receive a higher score, even though the business risk of **a single payment defect** far exceeds that of missing images.

The point is not to assign low scores to every component. The point is to **score what matters**, use **justified weights**, and enforce **blocking constraints** on defects that must never be "offset" by passing other checks.

In `DATA_QUALITY`, a useful *data quality score* must reflect all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—and tie directly to *data profiling*, data sources, rules, defect rates, pipelines, and usage purpose. A score is a **decision-support and monitoring tool**, not automatic proof that data is truthful or safe to use.

This lesson focuses on **how to select weights based on materiality**, not merely how to compute a weighted average. Learners move from business requirements to weighting policies, multi-tier formulas, blocking gates, PostgreSQL/Java implementation, sensitivity testing, and change governance.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **data asset materiality**, **defect severity**, **rule scores**, **dimension scores**, and **composite scores**.
2. Tie weights to **business consequences, usage frequency, blast radius, timing sensitivity, governance obligations, and measurement reliability**.
3. Normalize weights at each level—**rule → dimension → asset → portfolio**—without summing incompatible denominators.
4. Design **hard gates/floors** so critical defects cannot be masked by a high overall score.
5. Keep `NO_DATA`, `PENDING`, `CHECK_ERROR`, and `NOT_APPLICABLE` distinct from 0 or 100.
6. Analyze **denominators, low-support cohorts, rule dependencies, and Simpson's paradox** during aggregation.
7. Write **reproducible** SQL/Java scoring code carrying policy versions, snapshots, rule traces, and block reasons.
8. Test **weight sensitivity**, thresholds, drift, late data, multi-source setups, and decision fitness.

## 1. A Quality Score Is Not a Single Truth

### 1.1. Scoring Levels

| Level | Example | Question | Denominator / Reference |
| --- | --- | --- | --- |
| **Rule** | Share of orders with a valid foreign key. | Among orders **that must be checked**, how many passed? | Eligible orders checked. |
| **Dimension** | `completeness`, `uniqueness`. | How are the rules in this dimension performing? | Rule scores and **within-dimension weights**. |
| **Data asset** | Payments table, customer dataset, log table. | Is this asset fit for its intended use? | Six dimension scores and **the asset's dimension weights**. |
| **Data product** | Daily revenue report. | Do all required input tables meet service levels? | Policy dependencies and gates, not just a mean. |
| **Portfolio** | All data governed by a department. | Which assets carry the overall risk? | Asset scores and **approved** portfolio weights. |

A `96/100` on a payments table and a `96/100` on a marketing report **are not necessarily equivalent in usability**. They may have **different weights, blocking thresholds, rule sets, and SLAs**.

### 1.2. Two Questions That Must Stay Separate

1. **How high is the measured data quality?** → Direct indicators, pass rates, latency, reconciliation deltas, defect counts, confidence.
2. **Is that quality sufficient to permit using the data for a specific decision?** → Context, materiality, thresholds, hard gates, access permissions, and input sufficiency.

**Never let a high score override mandatory requirements.** A reconciliation discrepancy on a single critical transaction may force a financial report to **BLOCK**, even when nearly all other records pass.

### 1.3. Identify the Usage Purpose First

| Purpose | Key Characteristics | Typical Weight / Gate Focus |
| --- | --- | --- |
| **Payments and ledger** | Wrong amounts, duplicate transactions, or lost events carry financial impact. | Accuracy, uniqueness, completeness, and reconciliation gates are vital; weights alone are insufficient. |
| **Customer identity** | Merging two people wrongly breaks access control and data integrity. | Identity matching, referential integrity, uniqueness, accuracy; false-merge risks must block. |
| **Daily revenue reporting** | Right period, right sources, right totals, complete on time. | Timeliness/completeness and deadline reconciliation; late fixes require restatements. |
| **Product recommendations** | Many descriptive attributes can be missing while models still work. | Completeness/validity based on model impact, distributions, and drift. |
| **Internal operations reporting** | Some fields are informational; others are mandatory identifiers. | Field-based weights, with gates on critical fields. |

These are **illustrative guidelines**, not universal weight tables for every organization. Data Owners, process owners, risk governance, and data consumers must align on **actual business impact**.

## 2. "Materiality" Must Be Evaluated With Explainable Criteria

### 2.1. Factors Determining Materiality

| Factor | Verifiable Question | Example |
| --- | --- | --- |
| **Impact of error** | Can a wrong value cause financial loss, compliance breach, customer harm, or bad decisions? | A duplicated payment can double-charge a customer. |
| **Blast radius** | How many customers, processes, or systems depend on this data? | Customer ID shared across 8 services. |
| **Usage frequency** | Is the data used continuously or read once at month-end? | Fraud detection requires near-real-time data. |
| **Time sensitivity** | How soon after delay does the data lose value? | Payment confirmation must be ready before shipping. |
| **Recoverability / reconciliation** | Does an authoritative ledger exist to fix errors later? | Descriptive logs can be backfilled; settlement errors are hard to unwind. |
| **Legal, contractual, safety obligations** | Are there non-negotiable limits? | Sensitive data access restrictions, regulatory deadlines. |
| **Measurement confidence** | Were enough observations checked to assert the rule passed? | 100% on 2 samples is less certain than 99.9% on 100,000. |
| **Direct actionability** | Does an error trigger irreversible actions? | Sending financial notices to the wrong recipient. |

**Materiality differs from observed defect rates.** Never adjust weights routinely just because a dimension scored poorly today. Tuning weights after seeing results to "hit an SLA" turns the score into a manipulable metric.

### 2.2. Impact Matrix and Priority Scoring Example

You can start with a structured discussion rubric:

| Level | Business Impact | Example | Control Approach |
| --- | --- | --- | --- |
| **5 — Critical** | Can cause major financial loss, PII exposure, legal violations, or irreversible wrong decisions. | Transferring money to the wrong recipient; mislinking identity profiles. | Usually requires **hard gates, sign-off, and incident SLAs**. |
| **4 — High** | Directly impacts customers or key reports. | Missing a portion of end-of-day transactions. | High priority, strict thresholds, and reconciliation. |
| **3 — Medium** | Affects analytics or process efficiency. | Some product codes missing category tags. | Appropriate weights, time-bound remediation. |
| **2 — Low** | Degrades experience with minimal financial risk. | Missing secondary descriptions. | Some level of missingness may be tolerable. |
| **1 — Very low** | Minor, easily recoverable impact. | Punctuation in free-text comments. | Track in aggregate; do not auto-block pipelines. |

Do not interpret level 5 as literally **5 times the financial consequence** of level 1: this is an **ordinal decision-aid scale**, not a linear monetary measure.

### 2.3. Should Factors Be Multiplied to Derive Weights?

An illustrative prioritization table might use:

\[
\operatorname{Priority}_i
=\operatorname{ImpactLevel}_i
\times\operatorname{ExposureLevel}_i
\times\operatorname{TimeCriticalityLevel}_i.
\]

Example:

| Rule / Field | Impact | Exposure | Time Criticality | Raw Priority |
| --- | ---: | ---: | ---: | ---: |
| Payment amount reconciliation | 5 | 4 | 4 | 80 |
| Delivery contact phone check | 4 | 3 | 3 | 36 |
| Optional display badge missing | 1 | 2 | 1 | 2 |

This is **only** a way to structure discussion. 1–5 scales are subjective; multiplication implicitly assumes linearity and independent factors. Poorly calibrated scales can turn `80:36:2` into overly extreme weight skews.

**Safe approach:** Treat raw priority as a **suggested input** for the owner, cross-check against real incidents and downstream impact, cap extreme ratios, and **explicitly approve the final weights**. For unacceptable errors, use a **hard gate** instead of just pushing weight toward 100%.

## 3. Where Do Weights Apply in a Multi-Tier Structure?

### 3.1. General Formula

Suppose data asset \(a\) has six dimensions \(d\in D\), each with rule set \(R_d\).

Rule score \(q_{a,d,r}\) lies in \([0,100]\). Within-dimension rule weight is \(v_{a,d,r}\); asset-level dimension weight is \(w_{a,d}\).

\[
\boxed{\displaystyle
Q_a=\sum_{d\in D}w_{a,d}
\left(\sum_{r\in R_d}v_{a,d,r}q_{a,d,r}\right)}
\]

with:

\[
w_{a,d}\ge0,\quad \sum_{d\in D}w_{a,d}=1,
\qquad
v_{a,d,r}\ge0,\quad
\sum_{r\in R_d}v_{a,d,r}=1.
\]

**Conditions for publishing \(Q_a\):** All mandatory rules in the policy version must have **evaluable** results; denominators and snapshots must be valid; no unresolved `CHECK_ERROR/PENDING/NO_DATA`; valid weight configuration; and **gates** evaluated independently.

If only part of the data has scores, you may compute a **diagnostic score** on the measured portion **accompanied by coverage**, but never call it an **official full score** when policy requires all components.

### 3.2. Rule Scores Must Share the Same Direction

Examples of "higher is better" rule definitions:

\[
q_\text{required\_id}
=100\frac{\#\text{records with valid required ID}}
{\#\text{records required to have ID}},
\]

\[
q_\text{duplicate\_free}
=100\left(1-\frac{\#\text{logical entities violating uniqueness}}
{\#\text{logical entities checked}}\right).
\]

For latency rules, define the transformation explicitly:

\[
q_\text{on\_time}
=100\frac{\#\text{records ready before deadline}}
{\#\text{records due before deadline}}.
\]

**Never sum metrics with opposite directions** such as "lower-is-better defect rate" and "higher-is-better pass rate." Normalize onto a consistent-direction score \(q\), stating **numerator, denominator, scope, and state**.

### 3.3. Not All Rules Share the Same Denominator

| Rule | Correct Denominator | Common Mistake |
| --- | --- | --- |
| Required key completeness | Records **expected** to carry the key. | Counting only arrived rows, missing lost sources. |
| Domain validity | Eligible records subject to domain checks, including policy-invalid values. | Filtering out invalid rows before computing the rate, inflating the score. |
| Referential integrity | Facts required to reference a parent, at matching snapshot/as-of. | Marking late-arriving parents as permanently orphaned. |
| Uniqueness | Events or entities at the defined **business grain**. | Counting physical receipts, turning retries into logical duplicates. |
| Timeliness | Records **due** before SLA, including unready backlog. | Measuring only ready records, hiding late arrivals. |
| Accuracy | Values with a **trusted reference** and eligible for check. | Calling "valid syntax" "truthfully accurate." |

**There is no single denominator shared across all six dimensions.** Rule scores may share a 0–100 scale, yet each must be backed by its original counts.

## 4. From Materiality to Weights: A Six-Step Process

### Step 1 — Select the Asset and Usage Purpose

Specify asset name, owner, downstream consumers, impacted decisions, entity grain, tenant/source, and required timing. Example: `payment_settlement_daily` used to confirm collected amounts and perform end-of-day reconciliation.

### Step 2 — Inventory Expected Rules

Do not list only already-coded rules. Identify **missing checks that should exist**: lacking ledger reconciliation, customer consent checks, expected-source manifests, or uniqueness rules can make reported scores look **artificially optimistic**.

Each rule should record:

~~~text
rule_id
asset_id / tenant / entity_grain
dimension_code
business_definition / eligibility / numerator / denominator
source_owner / authoritative_source
criticality / downstream_impact
rule_weight / dimension_weight
minimum_required_pct / hard_gate
source_snapshot_id / policy_version / effective_from
missing_and_error_policy / remediation_owner
~~~

### Step 3 — Assess Impact per Rule and Dimension

For each rule, determine:

- **Defect type:** Missing data, wrong value, broken relationship, lateness, duplication, inconsistency.
- **Potential consequence:** Wrong money, data leak, wrong report, service outage, compliance issue.
- **Trustworthy source:** Can it verify truth, or only syntax?
- **Recoverability:** Can it be fixed before impact, or must downstream effects be unwound?
- **Applicability scope:** All records, a purpose-specific subset, or a critical customer tier.

### Step 4 — Propose and Normalize Weights

Initial weights can be proposed in an owner workshop, then normalized:

\[
w_i=\frac{\rho_i}{\sum_j\rho_j},
\]

where \(\rho_i>0\) is the approved priority among **same-tier** components. If \(\sum_j\rho_j=0\), never default everything to 0 and call the score valid; return **POLICY_INVALID**.

**Rule weights are compared/normalized strictly within their dimension**; dimension weights within their asset; asset weights within the defined portfolio. Avoid accidentally letting **check count** replace **customer/consequence materiality**.

### Step 5 — Add Hard Gates and Minimum Floors

Examples:

- Count of **double-processed payment transactions with real monetary impact** > 0 → **BLOCK**, regardless of score.
- Identity data in a source group showing confirmed severe false merges → **QUARANTINE/REVIEW**.
- Timeliness below commitment, e.g., **90%** for an approved SLA cutoff → **GATE_FAILED**.
- Mandatory payment source manifest unreadable → **CHECK_ERROR/INCOMPLETE**, **never** auto-pass via an average.

**Weights answer "how much does this contribute to the composite score"**; gates answer **"is there a non-compensable prohibition?"** Both serve distinct purposes and should be published separately.

### Step 6 — Backtest and Approve

Before letting a score govern pipelines:

1. Compute across historical snapshots with labeled incidents and normal periods.
2. Inspect **asset rankings, block counts, false alerts, and missed incidents** across weight variations.
3. Perturb critical dimensions by ±5/10 percentage points while **keeping weight sum = 1**.
4. Check low-volume cohorts and small high-impact segments.
5. Align thresholds with SLAs, contracts, and real consequences.
6. Record **owner, approver, rationale, policy version, and effective date**, with rollback capability.

Never silently tune weights on the **very dataset you want to "pass"** just to get a nicer number.

## 5. Full Example: Same Composite Score, Different Usability

Suppose `payment_settlement_daily` has one representative rule per dimension (for hand calculation), measured over eligible populations.

| Dimension | Representative Rule | Score \(q_d\) | Weight \(w_d\) | Contribution |
| --- | --- | ---: | ---: | ---: |
| **Completeness** | Expected payment facts present. | 97 | 0.20 | 19.40 |
| **Validity** | Schema, format, domain valid. | 99 | 0.10 | 9.90 |
| **Accuracy** | Amounts/transaction types reconciled to source. | 99 | 0.25 | 24.75 |
| **Consistency** | CRM/payment/ledger statuses aligned. | 92 | 0.15 | 13.80 |
| **Uniqueness** | Payment business key and idempotency. | 100 | 0.20 | 20.00 |
| **Timeliness** | Ready before deadline. | 88 | 0.10 | 8.80 |
| **Total** | | | **1.00** | **96.65** |

Calculation:

\[
\begin{aligned}
Q_\text{payment}
&=0.20(97)+0.10(99)+0.25(99)\\
&\quad+0.15(92)+0.20(100)+0.10(88)\\
&=\boxed{96.65}.
\end{aligned}
\]

If the owner requires **timeliness of at least 90%** to publish the report, then despite the composite score of **96.65**, the status is:

~~~text
weighted_quality_score = 96.65
score_computable       = true
timeliness_score       = 88
timeliness_floor       = 90
gate_failed            = true
decision_state         = GATE_FAILED
publish_allowed        = false
reason                 = TIMELINESS_BELOW_APPROVED_FLOOR
~~~

**Never tweak the formula to "offset" timeliness** by raising accuracy's weight. Score and publication decision are **two independent outputs**.

### 5.1. Adding a Critical Defect on a Single Record

Suppose the idempotency rule passes 99.99% of checked records, yet **one double-charged payment** is confirmed. Even though the composite score barely moves, `critical_violation_count > 0` still triggers a **hard gate** and an incident.

Blocking thresholds must be confirmed with the business, never assuming all duplicates have equal impact: a physical retry handled idempotently may be **normal**, whereas a duplicated business payment side effect is a **critical defect**.

### 5.2. Never Auto-Score Rules With Missing Data

Suppose the accuracy reconciliation source fails to load. If accuracy has weight 0.25, **never**:

- Set accuracy = 100 because "no errors were found."
- Set accuracy = 0 and declare it a confirmed data defect.
- Drop accuracy and **renormalize** the remaining 0.75 weights to 1, calling the new number official.

The proper state is **INCOMPLETE/CHECK_ERROR**, reporting unmeasured weight \(\ge0.25\) while preserving the snapshot and reason. A **diagnostic partial score** may be displayed, explicitly labeled **not for decision-making**.

## 6. Rule, Dimension, and Asset Weights: Avoiding Double Counting

### 6.1. Two Rules Are Not Necessarily Two Independent Signals

Examples:

- `full_name_not_null` and `full_name_nonblank` test nearly the same failure.
- `email_matches_regex` and `email_contains_at` are heavily dependent.
- `order_amount_matches_ledger` and `order_amount_matches_reporting_copy` may compare against copies of the same source.
- `customer_id_not_null` and `customer_fk_exists` span both completeness and referential integrity.

If one dimension has **10 nearly identical rules** while another has **1 critical rule**, "one rule, one equal vote across the entire catalog" **biases toward rule-heavy dimensions**.

Solution:

1. Map rules intentionally to **dimensions and logical failure modes**.
2. Normalize **within dimensions first**, then aggregate across dimensions.
3. Track lineage/overlap and test dependencies; down-weight near-duplicate rule groups if needed.
4. Use gates for critical errors rather than duplicating the same rule into multiple score slots.

### 6.2. One Defect Can Span Multiple Dimensions

For example, a NULL foreign key touches **completeness**, **referential integrity**, and **consistency**. Define clearly:

- Completeness rule: `customer_id` is present per contract.
- Referential integrity rule: present, valid values resolve to a parent at the **matching snapshot**.
- Consistency rule: order/customer relationship does not contradict an authoritative system.

Each rule gets its own **denominator, error scope, and provenance**. Never accidentally count **the same physical defect three times** with three weights as if you had three independent pieces of evidence.

### 6.3. Non-Applicable Rules and Policy Variants

A B2B-focused table may **not need** `customer_birth_date`. That is `NOT_APPLICABLE` for the approved purpose; **not** `NO_DATA`.

When excluding a non-applicable rule from scoring:

- Maintain an approved **policy variant** for that asset type/context.
- Reallocate weights **according to the variant definition**, never dynamically at runtime due to missing data.
- Record variant/version and **never compare scores directly** against assets using a different rule set without explanation.

## 7. Measurement Quality Is Also a Requirement

### 7.1. States to Persist

| Rule State | Meaning | Should \(q\) Enter the Score? |
| --- | --- | --- |
| `COMPLETE` | Checked exact eligible set, right snapshot, positive denominator. | **Yes**, if other metric conditions hold. |
| `NO_DATA` | No matching observations, zero denominator, or measure uncomputable. | **No**; verify whether data was supposed to exist. |
| `PENDING` | Watermark/batch/deadline not yet finalized. | **No**; never assume pass. |
| `CHECK_ERROR` | Query, schema, registry, source, or calculation failed. | **No**; neither 0% nor 100% quality. |
| `NOT_APPLICABLE` | Rule outside scope **with owner approval**. | Only excluded if a policy variant predefines it. |
| `INVALID_CONTEXT` | Wrong tenant, grain, version, rule definition, or source scope. | **No**; fix data/configuration. |

If `COMPLETE` occurs with `checked_count=0`, that is a **measurement contract error** for rate formulas or an ill-defined state; never evaluate \(0/0\).

### 7.2. Measurement Coverage Is Its Own Metric

For a policy with defined components, let effective weight \(u_{d,r}=w_dv_{d,r}\).

\[
\operatorname{MeasuredWeightCoverage}
=\sum_{d,r}u_{d,r}
\cdot\mathbf1\{\text{rule has valid score}\}.
\]

When all weights are normalized, coverage lies in \([0,1]\). If accuracy (weight **0.25**) is unmeasured while all other dimensions complete, maximum coverage is **0.75**.

**Coverage = 0.75 does not mean data quality = 75%.** It only means **75% of required policy weight was validly measured**. Nor does it replace completeness of the data itself.

### 7.3. Diagnostic Partial Scores Can Mislead

A calculation:

\[
Q_\text{observed}
=\frac{\sum_{i\in\text{measured}}u_iq_i}
{\sum_{i\in\text{measured}}u_i}
\]

is a **score over the measured subset**, not a full policy score. If only easy-to-pass rules succeeded while critical rules errored out, the partial score can look very high.

If you must present it, display:

~~~text
diagnostic_observed_score = 97.2 / 100
measured_weight_coverage = 0.75
official_score           = NULL
decision_state           = INCOMPLETE
missing_rules            = [ACC_LEDGER_RECONCILIATION]
~~~

Never "estimate" an official score from a partial score without an approved inference method, uncertainty quantification, sign-off, and usage guardrails.

## 8. Group Scoring: Micro/Macro and Small-Cohort Risks

### 8.1. Two Calculations Answer Two Questions

Suppose a completeness rule across two segments:

| Group | Pass | Checked | Rate |
| --- | ---: | ---: | ---: |
| **VIP — small cohort** | 1 | 2 | 50.0% |
| **Standard — large cohort** | 999 | 1,000 | 99.9% |

**Micro rate** (equal weight per record):

\[
q_\text{micro}
=100\frac{1+999}{2+1000}
\approx\mathbf{99.80\%}.
\]

**Macro rate** (equal weight per group):

\[
q_\text{macro}=\frac{50+99.9}{2}
=\mathbf{74.95\%}.
\]

Both can be **mathematically valid** while answering different questions: micro measures per-record rates; macro weights each group equally. **Do not automatically treat macro as superior to micro** just because it highlights the small group; a 2-record cohort carries high statistical uncertainty.

For VIP cohorts with severe consequences, use **cohort-specific rules/gates** or a **justified risk-weighted cohort policy** while displaying sample counts, rather than secretly altering denominator weights to force a desired score.

### 8.2. Simpson's Paradox and Scoring

An aggregate rate can worsen even as every individual group improves if **record mix** shifts toward higher-error groups. If you score solely on record totals without tracking mix and within-group rates, operations teams may chase problems in the wrong place.

Report alongside each other:

1. **Raw rate** under the current mix to see real-world impact.
2. **Within-group rates** by tenant, source, segment, and rule.
3. **Standardized rate** using approved fixed group weights to track within-group improvement.
4. **Group mix** and sample sizes to reveal distribution shifts.

If a subgroup has zero samples or its mapping changed, standardized rates may be **NOT_COMPARABLE**; never invent a 0 rate to fill a vanished group.

### 8.3. Low Support Is Not a Defect, Yet Permits No High-Certainty Conclusion

A **100% PASS rate on 2 records** has very different uncertainty from **99.9% PASS on 100,000 records**. Under low support:

- Report `LOW_SUPPORT` alongside numerator/denominator.
- Use appropriate confidence intervals (e.g., Wilson intervals for binomial rates) or justified hierarchical models.
- Avoid auto-passing or auto-blocking solely on extrapolated rates without sufficient evidence.
- Still escalate any **confirmed critical absolute violation** immediately, even on 1 record.

**Weights cannot substitute for uncertainty assessment**; both must be managed separately.

## 9. Portfolio Scoring: Critical Assets Must Not Be Diluted

A portfolio has three assets, each fully evaluated under policy:

| Asset | Portfolio Weight | Asset Score | Contribution |
| --- | ---: | ---: | ---: |
| **Payments** | 0.60 | 96.65 | 57.99 |
| **Marketing contacts** | 0.30 | 90.00 | 27.00 |
| **Experimental staging data** | 0.10 | 60.00 | 6.00 |
| **Total** | **1.00** | | **90.99** |

\[
Q_\text{portfolio}
=0.60(96.65)+0.30(90)+0.10(60)
=\boxed{90.99}.
\]

**Critical:** If Payments has `GATE_FAILED` due to timeliness, **the portfolio must still flag "a critical asset is blocked."** An overall score of 90.99 **does not authorize publishing products that depend on Payments**.

### 9.1. What If the Staging Asset Has No Result?

Suppose staging scores `CHECK_ERROR`—**never** substitute 60 or 0. The measured share has weight \(0.60+0.30=0.90\). Diagnostic score if needed:

\[
Q_\text{known}
=\frac{0.60(96.65)+0.30(90)}{0.90}
=\frac{84.99}{0.90}
\approx94.43.
\]

Official output should be:

~~~text
portfolio_official_score = NULL
diagnostic_known_score   = 94.43
portfolio_weight_covered = 90%
portfolio_state          = INCOMPLETE
missing_asset            = Experimental staging data
payments_gate_failed     = true
~~~

Never use `94.43` to claim the portfolio improved over `90.99`. Losing measurement on an asset must never **reward** the portfolio with a higher score.

### 9.2. Weighting Assets by Revenue Alone Is Not Always Enough

A dataset holding sensitive identifiers may have few transactions yet carry steep regulatory obligations. A small reference lookup table can break joins across an entire financial report.

Asset weights should consider **business impact, downstream dependencies, blast radius, recoverability, compliance requirements, and data entitlements**—not just row count, storage size, or revenue.

## 10. Data Model for Reproducible Scoring

The following PostgreSQL example assumes **one result per rule × asset × run × policy version**. For illustration, weights use `NUMERIC` and scores use 0–100 percentages.

~~~sql
CREATE TABLE dq_dimension_policy (
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    dimension_code TEXT NOT NULL CHECK (
        dimension_code IN (
            'COMPLETENESS', 'VALIDITY', 'ACCURACY',
            'CONSISTENCY', 'UNIQUENESS', 'TIMELINESS'
        )
    ),
    dimension_weight NUMERIC(12, 8) NOT NULL CHECK (
        dimension_weight >= 0 AND dimension_weight <= 1
    ),
    dimension_floor_pct NUMERIC(6, 3) CHECK (
        dimension_floor_pct BETWEEN 0 AND 100
    ),
    dimension_is_gate BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (policy_version, asset_id, dimension_code)
);

CREATE TABLE dq_rule_policy (
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    dimension_code TEXT NOT NULL,
    rule_weight NUMERIC(12, 8) NOT NULL CHECK (
        rule_weight >= 0 AND rule_weight <= 1
    ),
    min_rule_score_pct NUMERIC(6, 3) CHECK (
        min_rule_score_pct BETWEEN 0 AND 100
    ),
    rule_is_gate BOOLEAN NOT NULL DEFAULT FALSE,
    critical_violation_gate BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (policy_version, asset_id, rule_id),
    FOREIGN KEY (policy_version, asset_id, dimension_code)
        REFERENCES dq_dimension_policy (
            policy_version, asset_id, dimension_code
        )
);

CREATE TABLE dq_rule_results (
    run_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    evaluation_state TEXT NOT NULL CHECK (
        evaluation_state IN (
            'COMPLETE', 'NO_DATA', 'PENDING', 'CHECK_ERROR'
        )
    ),
    checked_count BIGINT,
    passed_count BIGINT,
    critical_violation_count BIGINT,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, policy_version, asset_id, rule_id
    ),
    FOREIGN KEY (policy_version, asset_id, rule_id)
        REFERENCES dq_rule_policy (
            policy_version, asset_id, rule_id
        ),
    CHECK (
        checked_count IS NULL OR checked_count >= 0
    ),
    CHECK (
        passed_count IS NULL OR passed_count >= 0
    ),
    CHECK (
        critical_violation_count IS NULL
        OR critical_violation_count >= 0
    ),
    CHECK (
        checked_count IS NULL OR passed_count IS NULL
        OR passed_count <= checked_count
    ),
    CHECK (
        checked_count IS NULL OR critical_violation_count IS NULL
        OR critical_violation_count <= checked_count
    )
);
~~~

### 10.1. Mandatory Assumptions

1. `rule_id` represents a rule whose **grain, denominator, eligibility criteria, rule version, and "PASS" definition** are governed in a registry. Changing semantics requires bumping version, not editing SQL in place.
2. `run_id` maps to a finalized **snapshot/as-of, tenant/cohort, source manifest, and policy config**. This concise DDL omits the run metadata table; real systems must store and verify a **consistent `source_snapshot_id`** across the run.
3. `COMPLETE` applies only when sources are reconciled and `checked_count > 0`; other states produce no score. This business rule is enforced in the query.
4. `NOT_APPLICABLE` is absent from the results table because **rules excluded from this policy variant must be excluded upfront in the approved registry**, not dropped at runtime on difficult data.
5. `critical_violation_count` counts only violations **verified as critical under the rule**. Never treat every raw retry as a payment duplication incident.
6. Within an asset, `dimension_weight` must sum to **1**; within each dimension, `rule_weight` must sum to **1**. Cross-row invariants require validation queries, triggers, or policy release checks.
7. If a rule has `evaluation_state='CHECK_ERROR'`, `checked_count` might hold stale/partial numbers; **never use it** for scoring until `COMPLETE`.
8. Real data may contain PII or sensitive transactions: **never store sensitive raw fields/values** in the score dashboard; store evidence in an access-controlled store.

### 10.2. Policy Versions Must Never Be Edited in Place

Whenever weights or gates change:

- Create a new `policy_version` and record approver and effective date.
- Re-run on the same set of snapshots to compare **old vs new policy**.
- Separate **data drift** from **policy drift**: a score shift caused by different weights does not prove data improved or degraded.
- Log the change in an audit trail and notify downstream consumers using the score as a release condition.
- Define rollback and re-evaluation procedures for affected runs.

## 11. PostgreSQL: Validating Policy Before Scoring

### 11.1. Dimension Weights Must Sum to 1

~~~sql
SELECT
    policy_version, asset_id,
    COUNT(*) AS dimension_count,
    SUM(dimension_weight) AS total_dimension_weight
FROM dq_dimension_policy
WHERE policy_version = 'PAYMENT-SV-v1'
GROUP BY policy_version, asset_id
HAVING COUNT(*) <> 6
    OR ABS(SUM(dimension_weight) - 1.0) > 0.000001;
~~~

An asset missing one dimension while the remaining five sum to 1 **is still caught** by `COUNT(*) <> 6` under this example's mandatory six-dimension policy. If an organization uses another policy variant, adjust the condition accordingly rather than silently dropping dimensions.

### 11.2. Rule Weights Within Each Dimension Must Sum to 1

~~~sql
SELECT
    policy_version, asset_id, dimension_code,
    COUNT(*) AS rules,
    SUM(rule_weight) AS total_rule_weight
FROM dq_rule_policy
WHERE policy_version = 'PAYMENT-SV-v1'
GROUP BY policy_version, asset_id, dimension_code
HAVING ABS(SUM(rule_weight) - 1.0) > 0.000001;
~~~

This query only sees dimensions **that have at least one rule**. To catch dimensions configured in policy with **zero rules**, check from the dimension table:

~~~sql
SELECT
    d.asset_id, d.dimension_code,
    COUNT(r.rule_id) AS configured_rules
FROM dq_dimension_policy AS d
LEFT JOIN dq_rule_policy AS r
  ON r.policy_version = d.policy_version
 AND r.asset_id = d.asset_id
 AND r.dimension_code = d.dimension_code
WHERE d.policy_version = 'PAYMENT-SV-v1'
GROUP BY d.asset_id, d.dimension_code
HAVING COUNT(r.rule_id) = 0;
~~~

**Do not score** if any config check fails; never `COALESCE` missing weights to 0 and skip that dimension.

Also check for gates enabled **without a floor threshold** (excluding gates driven solely by critical violation counts):

~~~sql
SELECT asset_id, rule_id, 'RULE_FLOOR_MISSING' AS issue
FROM dq_rule_policy
WHERE policy_version = 'PAYMENT-SV-v1'
  AND rule_is_gate = TRUE
  AND min_rule_score_pct IS NULL
UNION ALL
SELECT asset_id, dimension_code, 'DIMENSION_FLOOR_MISSING'
FROM dq_dimension_policy
WHERE policy_version = 'PAYMENT-SV-v1'
  AND dimension_is_gate = TRUE
  AND dimension_floor_pct IS NULL;
~~~

If this query returns rows, **fix the policy and approve a new version** before scoring. A rule with `critical_violation_gate=TRUE` and `rule_is_gate=FALSE` can still block independently based on verified critical violations.

### 11.3. Detecting Anomalous Rule Results

~~~sql
SELECT
    r.run_id, r.asset_id, r.rule_id,
    r.evaluation_state,
    r.checked_count, r.passed_count,
    r.critical_violation_count,
    CASE
        WHEN r.evaluation_state = 'COMPLETE'
         AND (
             r.checked_count IS NULL
             OR r.checked_count = 0
             OR r.passed_count IS NULL
             OR r.critical_violation_count IS NULL
         ) THEN 'COMPLETE_WITH_INVALID_MEASUREMENT'
        WHEN r.evaluation_state = 'NO_DATA'
            THEN 'NO_DATA'
        WHEN r.evaluation_state = 'PENDING'
            THEN 'PENDING'
        WHEN r.evaluation_state = 'CHECK_ERROR'
            THEN 'CHECK_ERROR'
        ELSE 'MEASUREMENT_READY'
    END AS check_state
FROM dq_rule_results AS r
WHERE r.run_id = 'RUN-20261205'
  AND r.policy_version = 'PAYMENT-SV-v1'
ORDER BY r.asset_id, r.rule_id;
~~~

If a `dq_rule_results` row is completely absent, this query **cannot detect it**. You must **`LEFT JOIN` from `dq_rule_policy`** (Section 12) to surface `MISSING_RESULT`; coverage cannot be evaluated solely from results that ran.

## 12. PostgreSQL: Computing Scores With Gates and Coverage

### 12.1. Query Principles

1. **Join from the policy registry** so every required rule appears even if its result is missing.
2. Compute a rule score only when `COMPLETE` with `checked > 0`, valid `passed`, and valid `critical_violation_count`.
3. Within-dimension rule weights must sum to 1 across all six configured dimensions.
4. Compute dimension scores from rule weights; asset score from dimension weights.
5. If any rule is missing → **official score NULL**; still display `measured_weight_coverage`.
6. If data is complete but breaches a hard gate or dimension floor → **GATE_FAILED**; the score may still be displayed diagnostically.
7. If both measurement gaps and verified gate violations occur → **BLOCKED_WITH_GAPS** (never hide violations behind incomplete status).

### 12.2. Illustrative Aggregation SQL

~~~sql
WITH policy_scopes AS (
    SELECT
        d.policy_version, d.asset_id, d.dimension_code,
        d.dimension_weight,
        d.dimension_floor_pct, d.dimension_is_gate,
        p.rule_id, p.rule_weight,
        p.min_rule_score_pct, p.rule_is_gate,
        p.critical_violation_gate
    FROM dq_dimension_policy AS d
    JOIN dq_rule_policy AS p
      ON p.policy_version = d.policy_version
     AND p.asset_id = d.asset_id
     AND p.dimension_code = d.dimension_code
    WHERE d.policy_version = 'PAYMENT-SV-v1'
),
per_rule AS (
    SELECT
        p.*,
        r.evaluation_state, r.checked_count,
        r.passed_count, r.critical_violation_count,
        CASE
            WHEN r.evaluation_state = 'COMPLETE'
             AND r.checked_count > 0
             AND r.passed_count IS NOT NULL
             AND r.passed_count BETWEEN 0 AND r.checked_count
             AND r.critical_violation_count IS NOT NULL
             AND r.critical_violation_count BETWEEN 0
                                               AND r.checked_count
            THEN (100.0 * r.passed_count / r.checked_count)
            ELSE NULL
        END AS rule_score_pct
    FROM policy_scopes AS p
    LEFT JOIN dq_rule_results AS r
      ON r.policy_version = p.policy_version
     AND r.asset_id = p.asset_id
     AND r.rule_id = p.rule_id
     AND r.run_id = 'RUN-20261205'
),
per_dimension AS (
    SELECT
        policy_version, asset_id, dimension_code,
        MAX(dimension_weight) AS dimension_weight,
        MAX(dimension_floor_pct) AS dimension_floor_pct,
        BOOL_OR(dimension_is_gate) AS dimension_is_gate,
        COUNT(*) AS rule_count,
        COUNT(*) FILTER (
            WHERE rule_score_pct IS NULL
        ) AS unmeasured_rule_count,
        COUNT(*) FILTER (
            WHERE rule_is_gate = TRUE
              AND min_rule_score_pct IS NULL
        ) AS invalid_rule_gate_config_count,
        SUM(rule_weight) AS rule_weight_sum,
        SUM(rule_weight * rule_score_pct) AS partial_dim_score,
        SUM(
            CASE WHEN rule_score_pct IS NOT NULL
                 THEN rule_weight ELSE 0 END
        ) AS measured_rule_weight,
        BOOL_OR(
            (rule_is_gate
             AND min_rule_score_pct IS NOT NULL
             AND rule_score_pct IS NOT NULL
             AND rule_score_pct < min_rule_score_pct)
            OR
            (critical_violation_gate
             AND evaluation_state = 'COMPLETE'
             AND rule_score_pct IS NOT NULL
             AND critical_violation_count > 0)
        ) AS any_rule_gate_failed
    FROM per_rule
    GROUP BY policy_version, asset_id, dimension_code
),
dimension_results AS (
    SELECT
        *,
        CASE
            WHEN unmeasured_rule_count = 0
             AND ABS(rule_weight_sum - 1.0) <= 0.000001
            THEN partial_dim_score
            ELSE NULL
        END AS dimension_score_pct
    FROM per_dimension
),
asset_results AS (
    SELECT
        policy_version, asset_id,
        COUNT(*) AS dimensions_configured,
        SUM(dimension_weight) AS dimension_weight_sum,
        SUM(unmeasured_rule_count) AS unmeasured_rule_count,
        SUM(invalid_rule_gate_config_count)
            AS invalid_rule_gate_configs,
        COUNT(*) FILTER (
            WHERE ABS(rule_weight_sum - 1.0) > 0.000001
               OR rule_count = 0
        ) AS invalid_rule_weight_dimensions,
        COUNT(*) FILTER (
            WHERE dimension_is_gate = TRUE
              AND dimension_floor_pct IS NULL
        ) AS invalid_dimension_gate_configs,
        COUNT(*) FILTER (
            WHERE dimension_score_pct IS NULL
        ) AS unmeasured_or_invalid_dimensions,
        SUM(dimension_weight * dimension_score_pct)
            AS partial_weighted_score,
        SUM(dimension_weight * measured_rule_weight)
            AS measured_weight_coverage,
        BOOL_OR(
            COALESCE(any_rule_gate_failed, FALSE)
            OR
            (dimension_is_gate
             AND dimension_floor_pct IS NOT NULL
             AND dimension_score_pct IS NOT NULL
             AND dimension_score_pct < dimension_floor_pct)
        ) AS gate_failed
    FROM dimension_results
    GROUP BY policy_version, asset_id
)
SELECT
    policy_version, asset_id,
    dimensions_configured,
    unmeasured_rule_count,
    ROUND(measured_weight_coverage, 4)
        AS measured_weight_coverage,
    CASE
        WHEN dimensions_configured = 6
         AND ABS(dimension_weight_sum - 1.0) <= 0.000001
         AND invalid_rule_weight_dimensions = 0
         AND invalid_rule_gate_configs = 0
         AND invalid_dimension_gate_configs = 0
         AND unmeasured_or_invalid_dimensions = 0
        THEN ROUND(partial_weighted_score, 2)
        ELSE NULL
    END AS official_score_pct,
    COALESCE(gate_failed, FALSE) AS gate_failed,
    CASE
        WHEN dimensions_configured <> 6
          OR ABS(dimension_weight_sum - 1.0) > 0.000001
          OR invalid_rule_weight_dimensions > 0
          OR invalid_rule_gate_configs > 0
          OR invalid_dimension_gate_configs > 0
            THEN 'INVALID_POLICY'
        WHEN unmeasured_or_invalid_dimensions > 0
         AND gate_failed
            THEN 'BLOCKED_WITH_GAPS'
        WHEN unmeasured_or_invalid_dimensions > 0
            THEN 'INCOMPLETE'
        WHEN gate_failed
            THEN 'GATE_FAILED'
        ELSE 'MEETS_POLICY'
    END AS decision_state
FROM asset_results
ORDER BY asset_id;
~~~

### 12.3. What Must Be Verified Before Using This Query

- **The policy must pass Section 11 checks.** The main query detects rule weight sums != 1 and gates missing floors, yet cannot replace a full validator if a **configured dimension has zero rules** (absent from `policy_scopes`). When a dimension policy lacks rules, release must be blocked with `INVALID_POLICY`, not just inspected via `measured_weight_coverage`.
- `SUM(rule_weight * rule_score_pct)` in PostgreSQL ignores NULLs, which is why **`unmeasured_rule_count=0`** is required before accepting the dimension score.
- `measured_weight_coverage` is the **weight share of measured checks**, not a data score.
- `critical_violation_count > 0` triggers a gate **only when the rule is COMPLETE and measurements are valid**. Production needs rules verifying that **critical counts come from trusted sources**; counts from a `CHECK_ERROR` run should not auto-declare a data incident.
- `dimension_floor_pct` applies only where `dimension_is_gate=TRUE`. If `is_gate=TRUE` with a missing floor, **policy must raise a config error** prior to scoring.
- The query uses `rule_score_pct` from `passed/checked`. Never directly sum latency, monetary totals, or variances unless **mapped to an explicit 0–100 score**.
- Retain **run manifests**, snapshots/as-of, rule semantic versions, eligibility/denominators, owners, and code versions for reproducibility. If `dq_rule_results` lacks a source snapshot or has wrong run metadata, mark `CHECK_ERROR`.
- When scores exist only for cohorts with data, you still need an **expected cohort grid** and a missing-source rule; `LEFT JOIN` on policy will not catch an expected source omitted from an incomplete source registry.

### 12.4. Severity Rules When Multiple States Co-Occur

If a critical rule has a verified violation while another rule lacks results, **never** return `MEETS_POLICY` or plain `INCOMPLETE` masking the violation:

~~~text
critical_gate_failed = true
unmeasured_rule_count = 2
official_score = NULL
decision_state = BLOCKED_WITH_GAPS
reasons = [PAYMENT_DOUBLE_SIDE_EFFECT, ACCURACY_SOURCE_CHECK_ERROR]
~~~

Handle the incident immediately by severity while restoring full measurement capability.

## 13. PostgreSQL: Tracking Score Changes Over Time

A materialized summary table should store:

~~~text
run_id
asset_id
policy_version
metric_definition_version
source_snapshot_id
as_of
official_score_pct
decision_state
measured_weight_coverage
gate_failure_codes
evaluated_at
~~~

To separate **data-driven score changes** from **weight changes**, join across periods **on the same `policy_version`** and display score/dimension breakdowns.

~~~sql
SELECT
    current.asset_id,
    current.policy_version,
    previous.official_score_pct AS previous_score,
    current.official_score_pct AS current_score,
    CASE
        WHEN previous.official_score_pct IS NOT NULL
         AND current.official_score_pct IS NOT NULL
        THEN current.official_score_pct
           - previous.official_score_pct
        ELSE NULL
    END AS change_points,
    previous.decision_state AS previous_state,
    current.decision_state AS current_state,
    current.measured_weight_coverage AS current_coverage
FROM dq_asset_score_history AS current
JOIN dq_asset_score_history AS previous
  ON previous.asset_id = current.asset_id
 AND previous.policy_version = current.policy_version
 AND previous.run_id = 'RUN-20261204'
WHERE current.run_id = 'RUN-20261205';
~~~

This query illustrates **querying a pre-populated summary table**; `dq_asset_score_history` has no DDL in this lesson. To run it standalone, create the summary table with the listed columns and a unique key on `(run_id, asset_id, policy_version)`.

**Notes:**

- Never subtract two scores from **different policies** and label the difference data quality drift.
- When `official_score_pct=NULL` in either period, `change_points=NULL`; never `COALESCE(NULL,0)` to report a fake 96-point drop.
- Even when score rises, `decision_state` can switch to **GATE_FAILED**. Always display status and failing gate codes.
- When backfills create new snapshots, retain old snapshot results to analyze **timeliness and restatements**.

## 14. Java 17+: Weighted Scoring, Gates, and Missing Results

The following example uses one rule per dimension for clarity while supporting multiple rules per dimension in its data model. Java receives an **approved policy** and results **verified by the integration layer to share run/snapshot**.

### 14.1. Data Model

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

enum QualityDimension {
    COMPLETENESS, VALIDITY, ACCURACY,
    CONSISTENCY, UNIQUENESS, TIMELINESS
}

enum MeasurementState {
    COMPLETE, NO_DATA, PENDING, CHECK_ERROR
}

enum QualityDecisionState {
    MEETS_POLICY, GATE_FAILED, INCOMPLETE,
    BLOCKED_WITH_GAPS
}

record DimensionWeight(
        QualityDimension dimension,
        BigDecimal weight,
        BigDecimal floorPct,
        boolean floorIsGate) {}

record RuleWeight(
        String ruleId,
        QualityDimension dimension,
        BigDecimal withinDimensionWeight,
        BigDecimal minScorePct,
        boolean scoreIsGate,
        boolean criticalViolationIsGate) {}

record RuleMeasurement(
        String ruleId,
        MeasurementState state,
        long checked,
        long passed,
        long criticalViolations) {}

record QualityAssessment(
        QualityDecisionState state,
        BigDecimal officialScorePct,
        BigDecimal measuredWeightCoverage,
        boolean gateFailed,
        int missingRuleCount,
        List<String> reasons) {}
~~~

These records contain no raw PII. Production DTOs and persistence layers should add `assetId`, `runId`, `snapshotId`, `policyVersion`, and `metricDefinitionVersion`.

### 14.2. Scorer With Policy Validation and Fail-Closed Behavior

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

final class WeightedQualityScorer {
    private static final BigDecimal ZERO = BigDecimal.ZERO;
    private static final BigDecimal ONE = BigDecimal.ONE;
    private static final BigDecimal HUNDRED =
            BigDecimal.valueOf(100);
    private static final BigDecimal TOLERANCE =
            new BigDecimal("0.000001");

    private static BigDecimal requireWeight(BigDecimal weight) {
        if (weight == null
                || weight.compareTo(ZERO) < 0
                || weight.compareTo(ONE) > 0) {
            throw new IllegalArgumentException(
                    "Weight must be within [0,1]");
        }
        return weight;
    }

    private static void requireSumOne(
            BigDecimal sum, String label) {
        if (sum.subtract(ONE).abs().compareTo(TOLERANCE) > 0) {
            throw new IllegalArgumentException(
                    "Weight sum invalid: " + label);
        }
    }

    private static BigDecimal validateFloor(
            BigDecimal floor, boolean isGate) {
        if (isGate && floor == null) {
            throw new IllegalArgumentException(
                    "Gate requires an explicit score floor");
        }
        if (floor != null
                && (floor.compareTo(ZERO) < 0
                    || floor.compareTo(HUNDRED) > 0)) {
            throw new IllegalArgumentException(
                    "Score floor outside [0,100]");
        }
        return floor;
    }

    static QualityAssessment score(
            List<DimensionWeight> dimensions,
            List<RuleWeight> rules,
            List<RuleMeasurement> measurements) {
        if (dimensions == null || rules == null
                || measurements == null) {
            throw new IllegalArgumentException(
                    "Policy and measurements required");
        }

        Map<QualityDimension, DimensionWeight> byDimension =
                new EnumMap<>(QualityDimension.class);
        BigDecimal dimSum = ZERO;
        for (DimensionWeight d : dimensions) {
            if (d == null || d.dimension() == null
                    || byDimension.putIfAbsent(
                        d.dimension(), d) != null) {
                throw new IllegalArgumentException(
                        "Null or duplicated dimension policy");
            }
            dimSum = dimSum.add(requireWeight(d.weight()));
            validateFloor(d.floorPct(), d.floorIsGate());
        }
        if (byDimension.size() != QualityDimension.values().length) {
            throw new IllegalArgumentException(
                    "All six dimensions are required");
        }
        requireSumOne(dimSum, "dimension weights");

        Map<QualityDimension, List<RuleWeight>> rulesByDim =
                new EnumMap<>(QualityDimension.class);
        Map<String, RuleWeight> rulesById = new HashMap<>();
        for (RuleWeight r : rules) {
            if (r == null || r.ruleId() == null
                    || r.ruleId().isBlank()
                    || r.dimension() == null
                    || !byDimension.containsKey(r.dimension())
                    || rulesById.putIfAbsent(r.ruleId(), r) != null) {
                throw new IllegalArgumentException(
                        "Null, unknown or duplicate rule");
            }
            requireWeight(r.withinDimensionWeight());
            validateFloor(r.minScorePct(), r.scoreIsGate());
            rulesByDim.computeIfAbsent(
                r.dimension(), key -> new ArrayList<>()).add(r);
        }
        for (QualityDimension dimension :
                QualityDimension.values()) {
            List<RuleWeight> part = rulesByDim.get(dimension);
            if (part == null || part.isEmpty()) {
                throw new IllegalArgumentException(
                        "Dimension has no rule: " + dimension);
            }
            BigDecimal ruleSum = ZERO;
            for (RuleWeight r : part) {
                ruleSum = ruleSum.add(r.withinDimensionWeight());
            }
            requireSumOne(ruleSum, dimension.name());
        }

        Map<String, RuleMeasurement> measured = new HashMap<>();
        for (RuleMeasurement m : measurements) {
            if (m == null || m.ruleId() == null
                    || !rulesById.containsKey(m.ruleId())
                    || measured.putIfAbsent(m.ruleId(), m) != null) {
                throw new IllegalArgumentException(
                        "Unknown or duplicate measurement");
            }
            if (m.checked() < 0 || m.passed() < 0
                    || m.passed() > m.checked()
                    || m.criticalViolations() < 0
                    || m.criticalViolations() > m.checked()
                    || m.state() == null) {
                throw new IllegalArgumentException(
                        "Invalid rule counts/state");
            }
        }

        BigDecimal weightedTotal = ZERO;
        BigDecimal covered = ZERO;
        boolean gateFailed = false;
        int missing = 0;
        List<String> reasons = new ArrayList<>();

        for (DimensionWeight d : dimensions) {
            BigDecimal dimScore = ZERO;
            boolean allMeasuredInDimension = true;
            for (RuleWeight r : rulesByDim.get(d.dimension())) {
                RuleMeasurement m = measured.get(r.ruleId());
                if (m == null || m.state() != MeasurementState.COMPLETE
                        || m.checked() == 0) {
                    missing++;
                    allMeasuredInDimension = false;
                    reasons.add("UNMEASURED:" + r.ruleId());
                    continue;
                }

                BigDecimal pct = HUNDRED.multiply(
                        BigDecimal.valueOf(m.passed()))
                        .divide(BigDecimal.valueOf(m.checked()),
                                10, RoundingMode.HALF_UP);
                BigDecimal effectiveWeight =
                        d.weight().multiply(
                            r.withinDimensionWeight());
                covered = covered.add(effectiveWeight);
                dimScore = dimScore.add(
                        r.withinDimensionWeight().multiply(pct));

                if (r.scoreIsGate()
                        && pct.compareTo(r.minScorePct()) < 0) {
                    gateFailed = true;
                    reasons.add("RULE_FLOOR:" + r.ruleId());
                }
                if (r.criticalViolationIsGate()
                        && m.criticalViolations() > 0) {
                    gateFailed = true;
                    reasons.add("CRITICAL_VIOLATION:"
                            + r.ruleId());
                }
            }
            if (allMeasuredInDimension) {
                weightedTotal = weightedTotal.add(
                        d.weight().multiply(dimScore));
                if (d.floorIsGate()
                        && dimScore.compareTo(d.floorPct()) < 0) {
                    gateFailed = true;
                    reasons.add("DIMENSION_FLOOR:"
                            + d.dimension().name());
                }
            }
        }

        // If any rule is missing: score NULL; never auto-normalize
        // partial measured weights into an official score.
        BigDecimal official = missing == 0
                ? weightedTotal.setScale(2, RoundingMode.HALF_UP)
                : null;

        QualityDecisionState state;
        if (missing > 0 && gateFailed) {
            state = QualityDecisionState.BLOCKED_WITH_GAPS;
        } else if (missing > 0) {
            state = QualityDecisionState.INCOMPLETE;
        } else if (gateFailed) {
            state = QualityDecisionState.GATE_FAILED;
        } else {
            state = QualityDecisionState.MEETS_POLICY;
        }

        return new QualityAssessment(
                state, official,
                covered.setScale(4, RoundingMode.HALF_UP),
                gateFailed, missing, List.copyOf(reasons));
    }
}
~~~

**Limitations to understand clearly:**

1. Input `dimensions/rules` must belong to **a single asset and policy version**. `measurements` must share **run, snapshot, metric definition, and cohort**. The code omits these keys for conciseness; the integration layer must verify them rather than trusting `ruleId` names alone.
2. The code throws on invalid policy instead of falling back to default weights. In a pipeline, classify this as **CONFIG_ERROR/CHECK_ERROR** and never emit a score.
3. Only `COMPLETE` with `checked > 0` computes a rate. `NO_DATA`, `PENDING`, and `CHECK_ERROR` yield official score = NULL. Division uses `BigDecimal` and rounds **only at the final score**.
4. A verified gate violation in completed rules while other rules are missing returns **BLOCKED_WITH_GAPS**. If the critical check itself is `CHECK_ERROR`, do not assume it passed or violated.
5. `covered` is the sum of measured **effective weights**, not data completeness or pass score.
6. For measurements on tiny cohorts, `COMPLETE` does not prove statistical support. The policy layer must check **minimum exposure / uncertainty** separately before auto-decisions.
7. A weight of 0 may appear in illustrative configs, yet a 0-weight rule **is still required to be measured**; production policies may prohibit 0 weights for required rules with owners. Gates operate independently of weight.
8. This Java class performs no DB access, historical overwrite prevention, data entitlement checks, or PII auditing; those belong in the operational layer.

### 14.3. Sample Invocation and Output

~~~java
import java.math.BigDecimal;
import java.util.List;

List<DimensionWeight> dims = List.of(
    new DimensionWeight(
        QualityDimension.COMPLETENESS, new BigDecimal("0.20"),
        null, false),
    new DimensionWeight(
        QualityDimension.VALIDITY, new BigDecimal("0.10"),
        null, false),
    new DimensionWeight(
        QualityDimension.ACCURACY, new BigDecimal("0.25"),
        null, false),
    new DimensionWeight(
        QualityDimension.CONSISTENCY, new BigDecimal("0.15"),
        null, false),
    new DimensionWeight(
        QualityDimension.UNIQUENESS, new BigDecimal("0.20"),
        null, false),
    new DimensionWeight(
        QualityDimension.TIMELINESS, new BigDecimal("0.10"),
        new BigDecimal("90.0"), true)
);

List<RuleWeight> rules = List.of(
    new RuleWeight("R_C", QualityDimension.COMPLETENESS,
        BigDecimal.ONE, null, false, false),
    new RuleWeight("R_V", QualityDimension.VALIDITY,
        BigDecimal.ONE, null, false, false),
    new RuleWeight("R_A", QualityDimension.ACCURACY,
        BigDecimal.ONE, null, false, false),
    new RuleWeight("R_K", QualityDimension.CONSISTENCY,
        BigDecimal.ONE, null, false, false),
    new RuleWeight("R_U", QualityDimension.UNIQUENESS,
        BigDecimal.ONE, null, false, true),
    new RuleWeight("R_T", QualityDimension.TIMELINESS,
        BigDecimal.ONE, null, false, false)
);

List<RuleMeasurement> results = List.of(
    new RuleMeasurement("R_C", MeasurementState.COMPLETE,
        100, 97, 0),
    new RuleMeasurement("R_V", MeasurementState.COMPLETE,
        100, 99, 0),
    new RuleMeasurement("R_A", MeasurementState.COMPLETE,
        100, 99, 0),
    new RuleMeasurement("R_K", MeasurementState.COMPLETE,
        100, 92, 0),
    new RuleMeasurement("R_U", MeasurementState.COMPLETE,
        100, 100, 0),
    new RuleMeasurement("R_T", MeasurementState.COMPLETE,
        100, 88, 0)
);

QualityAssessment assessment =
        WeightedQualityScorer.score(dims, rules, results);

// assessment.officialScorePct() = 96.65
// assessment.measuredWeightCoverage() = 1.0000
// assessment.gateFailed() = true
// assessment.state() = GATE_FAILED (timeliness 88 < 90)
// assessment.reasons() contains DIMENSION_FLOOR:TIMELINESS
~~~

This example uses **100 records per rule purely to match the arithmetic**; in practice, **each rule has its own business denominator**. Never interpret 100 records as a general rule for measuring all six dimensions.

## 15. Weight Sensitivity and Rank-Reversal Risk

### 15.1. Changing Weights Changes Scores Even When Data Does Not Change

In the Payments example:

~~~text
Accuracy = 99, weight 0.25
Timeliness = 88, weight 0.10
Total Q = 96.65
~~~

Shifting **0.10** weight from accuracy to timeliness:

~~~text
Accuracy weight:   0.25 -> 0.15
Timeliness weight: 0.10 -> 0.20
Other weights: unchanged
New Q = 96.65 - 0.10*99 + 0.10*88 = 95.55
~~~

Shifting **0.10** from timeliness to accuracy:

~~~text
Accuracy weight:   0.25 -> 0.35
Timeliness weight: 0.10 -> 0.00
New Q = 96.65 + 0.10*99 - 0.10*88 = 97.75
~~~

**The score swings from 95.55 to 97.75 without a single data record changing.** Across all three configurations, timeliness remains **88 < 90**: the gate must still FAIL. A weight of 0 **must never disable a hard gate**.

Therefore:

- Govern weights as part of **policy**, not ad-hoc dashboard sliders.
- Report **dimension scores** alongside composite scores so actual improvements are visible.
- Compare historical scores under the **same policy version**, or re-score both periods under a common policy for analysis.
- Check for **rank reversal** across assets: changing weights alone can flip which asset looks best.

### 15.2. Deployable Scenario Tests

| Scenario | Action | What to Watch |
| --- | --- | --- |
| Accuracy weight increases | Shift 5–10 percentage points from another dimension, keeping sum 1. | Score/rank, gates, missed incidents. |
| Timeliness degrades | Hold weights fixed, drop timeliness score by 10 points. | How fast composite score shifts and publication state. |
| New critical rule added | Add to policy v2, reallocate within-dimension weights. | Are we penalizing the asset for better measurement or worse data? |
| Measurement source lost | Set rule to `CHECK_ERROR`. | Official score NULL, coverage drops; never PASS. |
| Single critical defect | `critical_violation_count = 1` on a gate rule. | BLOCK even if impact on mean is tiny. |
| Small critical cohort | 1 failure in 2 events. | Escalate on severity while flagging rate uncertainty. |
| New source added | Add cohort/source per contract. | Group mix, missing/coverage, and policy applicability. |

## 16. Blocking Conditions, Quarantine, and Reversible Decisions

### 16.1. Use at Least Three Decision Layers

| Layer | Example | Meaning |
| --- | --- | --- |
| **Informational** | `Q=96.65`, accuracy=99, timeliness=88. | Quantitative, versioned summary. |
| **Measurement readiness** | Source manifest COMPLETE? Any rule CHECK_ERROR? | Is there **sufficient basis** to compute/finalize the score? |
| **Gate / usage** | Timeliness floor 90, payment duplication critical 0. | Is publishing/using for this specific purpose permitted? |

Never replace all three with a single `score >= 90` flag. If a downstream system only reads a numeric score, expose **decision_state, failed_gate_codes, measured_weight_coverage, snapshot/as_of, and policy_version** alongside it.

### 16.2. Severity Is Not the Same as Weight

A rule with weight 0.01 that detects **identity leakage** may need to block immediately. Conversely, an informational field missing 20% with weight 0.20 might lower the score without halting the entire pipeline.

Never turn a hard gate into a "subtract 100 points penalty" when the business needs a clear **BLOCK** state. Negative scores or forced zeros distort the 0–100 scale and confuse readers.

### 16.3. When Defects Are Detected

1. Identify **rule ID, dimension, asset, tenant/source, snapshot/as-of, numerator/denominator, and affected keys**.
2. Separate **confirmed defects** from **anomaly candidates**; a low score does not automatically pinpoint which records are wrong.
3. For verified critical gate breaches, **halt/restrict publication of the affected scope** per policy and open an incident.
4. Preserve raw data and lineage; never delete anomalous records before verification.
5. Fix source/ETL/mapping, remediate bad records, and perform **idempotent backfill/replay**.
6. Re-run rules on a **new versioned snapshot** and reconcile before/after; retain old results for auditability.
7. Check downstream consumers that already read bad data to issue corrections/reconciliations.

## 17. End-to-End Weight Selection Workflow

~~~mermaid
flowchart TD
    A[Define asset, usage purpose, tenant/grain] --> B[Inventory expected rules and six dimensions]
    B --> C[Assess impact, blast radius, and SLA]
    C --> D[Propose rule, dimension, and asset weights]
    D --> E{Weight sums and policy valid?}
    E -->|No| F[INVALID_POLICY: return to owner]
    E -->|Yes| G[Define hard gates and min floors]
    G --> H[Finalize policy version and backtest]
    H --> I[Measure on snapshot/as-of and expected sources]
    I --> J{Rule results complete and valid?}
    J -->|No| K[INCOMPLETE / CHECK_ERROR, no official score]
    J -->|Yes| L[Compute rule -> dimension -> asset scores]
    L --> M{Any gate violated?}
    M -->|Yes| N[GATE_FAILED: block per usage purpose]
    M -->|No| O[MEETS_POLICY]
    K --> P[Restore measurement, keep evidence]
    N --> Q[Investigate, fix source, idempotent backfill]
    P --> R[Re-evaluate with new run/snapshot]
    Q --> R
    O --> S[Monitor drift, incidents, and policy versions]
    R --> S
~~~

### 17.1. Preserve Historical State on Re-Runs

If a backfill increases passing records, publish a **new run/snapshot result**—never overwrite historical scores to make past SLAs appear met on time. For timeliness, a record arriving today for yesterday's business date **must never turn into "arrived on time"** in the old snapshot.

## 18. Dashboards and Weight Governance

### 18.1. Metrics to Monitor Together

| Indicator | Definition | Purpose |
| --- | --- | --- |
| `official_quality_score` | 0–100 score only when all required rules are measured. | Policy-aligned quality summary. |
| `dimension_score_*` | Per-dimension score under the same policy. | Diagnose which dimension drove score shifts. |
| `measured_weight_coverage` | Sum of effective weights of validly measured rules. | Prevent rewarding score when measurement sources fail. |
| `gate_failed_count` | Count of assets/runs failing hard gates/floors. | Prevent averages from hiding critical errors. |
| `critical_violation_count` | Count of verified critical violations. | Incident prioritization. |
| `missing_required_rule_count` | Policy rules lacking a result row. | Surface measurement blind spots. |
| `no_data/pending/check_error_count` | Rule counts by measurement state. | Distinguish data loss from tooling failures. |
| `score_delta_same_policy` | Score change across periods under the same version. | Track genuine data shifts. |
| `policy_change_delta` | Same data, score shift between policy v1 and v2. | Isolate weight-change effects. |
| `low_support_rule_count` | Rules/cohorts with insufficient sample sizes. | Prevent false confidence. |
| `rule_denominator_drift` | Daily/group shift in checked/expected counts. | Detect lost sources or changed eligibility. |
| `incident_detection_latency` | Time from defect occurrence to alert. | Measure DQ control timeliness. |
| `remediation_backlog_age` | Age of unresolved DQ issues. | Measure remediation effectiveness. |
| `score_policy_version_coverage` | % of assets evaluated under current approved policy. | Prevent apples-to-oranges comparisons. |

### 18.2. Denominators and Thresholds Cannot Hide Inside Formulas

A dashboard showing only `94.5` fails to answer:

- Which source, tenant, and business day is this data from?
- How many expected records **have not arrived**?
- How many rules out of **mandatory rules** were actually scored?
- How many rules had insufficient data, errors, or `NOT_APPLICABLE`?
- When were weights and gates approved?
- Is `94.5` cleared for **financial reporting**?

Provide detail cards by **asset, dimension, rule, numerator/denominator, weight, state, gate, and evidence link**. Never leave users with just red/green colors without knowing whether data is safe to consume.

### 18.3. Policy Change Management

| Event | Handling |
| --- | --- |
| Mandatory rule added | Policy v2; record rule set and denominator; backtest on same data. |
| Dimension weight changed | Policy v2; output both v1/v2 on same snapshot to isolate policy effect. |
| Authoritative source changed | Update data contract, rule definition/version, and approvals. |
| Schedule / SLA changed | Update timeliness rule and calendar version; never rewrite history silently. |
| Field deprecated | Review applicability and policy variant; never drop silently to boost rates. |
| Double-counting found across rules | Audit lineage, update versioned policy, re-evaluate thresholds. |
| Asset ownership changed | Review risks, approve new accountability, retain audit trail. |

The person changing weights should never be the sole approver declaring an asset "passing" afterward. For critical data, require joint sign-off from **data owner, risk/compliance, or data consumers**.

## 19. Common Mistakes

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| Weighting all rules equally. | High rule count drowns out critical risks. | Hierarchical risk-based weighting and rule grouping. |
| Judging materiality solely by row count. | Small reference tables break many downstream systems. | Business impact and blast radius. |
| Giving accuracy a high weight and skipping hard gates. | One payment defect gets buried in the mean. | Hard gates independent of score. |
| Tweaking weights while FAILing to hit KPIs. | Metric gaming; measures nothing real. | Versioning/approval, old vs new comparison on same data. |
| Mixing error rates and pass rates without inverting. | Inverted score semantics. | Normalize to 0–100 where higher is better. |
| Treating NULL or missing results as 100% PASS. | Lost measurement sources inflate scores. | INCOMPLETE/CHECK_ERROR with separate coverage. |
| Treating NULL as 0% true data quality. | False incidents and obscured tooling bugs. | Separate data quality from measurement quality. |
| Auto-renormalizing when a rule fails to run. | Hard rules disappear; partial score looks high. | Official score NULL; diagnostic scores must carry coverage. |
| Failing to verify weight sum = 1. | Scores exceed 100 or drop below scale. | Validate policy before computing. |
| Monitoring only the composite score. | Blind to which dimension degraded. | Dimension/rule breakdown and gate codes. |
| Computing rules over "arrived rows" without expected universe. | Losing an entire source still scores well. | Manifests, cadences, and expected grids. |
| Counting physical retries as business duplicates. | False uniqueness incidents. | Define logical keys and side effects. |
| Summing near-identical rules as independent evidence. | Double-weighted failure modes. | Correlation and lineage reviews. |
| Treating valid email regex as accuracy. | Valid syntax can still belong to the wrong person. | Format validity ≠ factual truth. |
| Macro-averaging a 2-record group with a 1,000-record group. | Highly noisy score. | Support/uncertainty flags and cohort-critical gates. |
| Using only micro rates for small critical groups. | Critical minority groups get drowned out. | Segment-specific monitoring and hard gates. |
| Comparing scores across policy versions as data drift. | Misdiagnosed root cause. | Re-score same snapshot under same policy. |
| Treating score 95 as legal compliance proof. | Specific controls replaced by an average. | Dedicated legal/compliance gates. |
| Auto-quarantining on minor score dips. | Can break legitimate operations. | Severity, evidence, review, and policy. |
| Omitting provenance on scoring runs. | Scores cannot be reproduced during investigations. | Run, snapshot, source, rule, owner, and weight versions. |

## 20. Boundary Test Suite

| Case | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Six dimensions as in Payments table; weight sum 1 | Score **96.65**. |
| T02 | Timeliness 88, gate floor 90 | `GATE_FAILED` despite score 96.65. |
| T03 | Accuracy 99, yet result `CHECK_ERROR` | Official score NULL, coverage drops by 0.25. |
| T04 | Policy rule has no result row | `INCOMPLETE/MISSING_RESULT`, never auto-pass. |
| T05 | Rule `COMPLETE` with checked=0 | INVALID_MEASUREMENT or NO_DATA, no division by 0. |
| T06 | Rule checked=100, passed=101 | Invalid input, rejected. |
| T07 | Negative checked count | Invalid input, no score. |
| T08 | Dimension weights sum to 1.1 | INVALID_POLICY, never emit >100 score. |
| T09 | Missing one dimension while remaining 5 sum to 1 | INVALID_POLICY under six-dimension contract. |
| T10 | Dimension has two rule weights 0.5 and 0.6 | INVALID_POLICY. |
| T11 | Dimension has weight 0 and fails hard gate | Gate still FAILs. |
| T12 | Single critical duplicated payment side-effect | BLOCK per policy despite tiny defect rate. |
| T13 | Physical retry with no duplicate side-effect | Not auto-flagged as critical duplicate payment. |
| T14 | 1/2 VIP records valid, other group 999/1,000 | Micro ≈99.80%; macro =74.95%; requires context. |
| T15 | Two rules both checking nonblank name | Control correlation; do not sum as independent evidence. |
| T16 | Accuracy and syntax validity sharing proxy | Never call valid syntax true accuracy. |
| T17 | One source disappears completely with 0 rows | Expected registry detects it; cannot score 100%. |
| T18 | Portfolio asset (10% weight) is `CHECK_ERROR` | Portfolio official NULL; covered weight 90%. |
| T19 | Portfolio has Payments gate fail despite 90.99 score | Asset gate still blocks dependent products. |
| T20 | Shift 0.10 weight from accuracy to timeliness | Score shifts 96.65→95.55, data unchanged. |
| T21 | Shift 0.10 weight from timeliness to accuracy | Score 97.75; timeliness gate still FAILs. |
| T22 | Policy changed between periods and scores subtracted directly | NOT_COMPARABLE for data drift conclusions. |
| T23 | Data is `NOT_APPLICABLE` under approved policy variant | Score under variant/version, never auto-renormalize. |
| T24 | Result is `PENDING` with temporary 98/100 pass | Do not publish official score before finalization. |
| T25 | Accuracy observed only from biased sample | Report sampling design/uncertainty; do not extrapolate. |
| T26 | Confirmed critical violation while another rule loses source | `BLOCKED_WITH_GAPS`, masking neither condition. |
| T27 | Rule score changes after late backfill | New snapshot; preserve old as-of results and SLAs. |
| T28 | Same snapshot, same policy run twice | Identical results, statuses, traces; no duplicate rows. |
| T29 | Negative weight floor or >100 | INVALID_POLICY. |
| T30 | Rounding rule scores at each intermediate step | Result can drift; keep precision and **round at the end**. |

## 21. Practice Exercises

### Scenario A: Computing Score and Checking Gates

A payments table has six dimensions as in Section 5:

| Dimension | Score | Weight |
| --- | ---: | ---: |
| Completeness | 97 | 0.20 |
| Validity | 99 | 0.10 |
| Accuracy | 99 | 0.25 |
| Consistency | 92 | 0.15 |
| Uniqueness | 100 | 0.20 |
| Timeliness | 88 | 0.10 |

**Tasks:**

1. Verify weight sum and compute the weighted score.
2. If timeliness requires at least 90%, what is `decision_state`? Should the report be released before the business deadline?
3. If accuracy is `CHECK_ERROR`, what are the score and measured coverage?
4. If one payment was double-charged with real financial impact, why is increasing uniqueness weight alone insufficient?
5. If 0.10 weight shifts from accuracy to timeliness, what is the new score? Does the gate change?
6. If a uniqueness rule is `PENDING`, can we compute a score from a temporary 99.9 result?

### Scenario B: Selecting Weights by Materiality

A product team has three fields:

- **settlement_amount**: One wrong value can cause wrong payouts or broken reconciliations.
- **shipping_phone**: Wrong values cause delivery failures; requires current data and proper consent.
- **optional_display_badge**: Wrong values only make a UI badge look awkward.

**Tasks:**

1. Propose a materiality ranking and explain at least three factors covering impact, blast radius, and recoverability.
2. If using impact × exposure × time criticality, explain why raw priority is not yet the final approved weight share.
3. Given illustrative priority totals of 80, 36, and 2, compute the directly normalized shares (rounded to 2 decimal places in %).
4. What gates should accompany `settlement_amount` beyond weight?
5. `optional_display_badge` has 1,000 errors in 1,500 records, while settlement has one critical violation in one million transactions. Which should block publication, and why?
6. If `shipping_phone` was erased upon a valid user request, may we restore it from an older source to boost completeness score?

### Scenario C: Portfolio and Measurement Failures

Three assets have weights/scores as in Section 9: Payments 0.60/96.65; Marketing 0.30/90; Staging 0.10/60.

**Tasks:**

1. Compute the portfolio score when all three are fully evaluated.
2. If Staging is `CHECK_ERROR`, compute the **known score** over the remaining 90% measured weight. May it be published as the official portfolio score?
3. If Payments is `GATE_FAILED`, can a downstream product depending on Payments pass because portfolio > 90?
4. If weights change to 0.40/0.50/0.10 while data stays identical, what changes and how must it be versioned?
5. List five metadata fields needed to reproduce a portfolio decision.

### Scenario D: Designing Policy and Tests Yourself

You own data quality for `customer_identity` and `order_events`. The two tables have different materiality; both must be scored across six dimensions on a shared dashboard.

**Tasks:**

1. Propose a set of **dimension weights summing to 1** for each table, with concrete rationale tied to usage purpose.
2. Choose two **hard gates** per table; distinguish real identity defects from missing optional fields.
3. Write a SQL query verifying weight sums and rule results before scoring.
4. List required statuses for `NO_DATA/PENDING/CHECK_ERROR/NOT_APPLICABLE` and missing rule results.
5. Show how to avoid counting a "blank email" defect twice across two near-identical rules.
6. Propose three sensitivity/false-alert tests and explain how to prevent comparing scores across incompatible policy versions.
7. Outline the remediation workflow upon discovering duplicate logical payments after a backfill.

### Suggested Answers

**Scenario A**

1. Weight sum \(=1\). \(Q=0.20(97)+0.10(99)+0.25(99)+0.15(92)+0.20(100)+0.10(88)=\boxed{96.65}\).
2. **GATE_FAILED** (88 < 90). Do not release timeliness-dependent outputs required by policy/SLA; resolve the late source or obtain an audited exception approval.
3. Official score **NULL**, measured-weight coverage **0.75** (assuming all other rules completed). Never default accuracy to 0 or 100.
4. Because critical errors **cannot be compensated** by other dimensions; you need a **critical violation gate** or business block.
5. \(96.65-0.10×99+0.10×88=\boxed{95.55}\). The gate still FAILs because timeliness remains 88.
6. **No.** `PENDING` is unfinalized; temporary scores must not authorize publication.

**Scenario B**

1. Suggested order: `settlement_amount` > `shipping_phone` > `optional_display_badge`. Settlement carries direct financial consequences and wide downstream impact; phone affects customers and fulfillment; badge is purely visual.
2. Because the three 1–5 scales are subjective, not necessarily linear, and potentially correlated; owner approval, testing, and gates for non-compensable defects are required.
3. Total \(80+36+2=118\). Shares: \(80/118≈\mathbf{67.80\%}\), \(36/118≈\mathbf{30.51\%}\), \(2/118≈\mathbf{1.69\%}\). These are **only** numeric outputs of an initial proposal, not auto-applied to production.
4. Examples: settlement-to-ledger reconciliation must complete; **zero payment double-charge side-effects**, or any policy-approved critical discrepancy limit.
5. The critical settlement violation must **BLOCK/escalate**, even for a single transaction; missing badges lower the score without halting payments. Decisions follow consequences, not defect row counts.
6. **No.** Explicit deletion/erasure/consent must be respected; never restore PII merely to raise a completeness score.

**Scenario C**

1. \(0.60×96.65+0.30×90+0.10×60=\mathbf{90.99}\).
2. \(Q_\text{known}=(0.60×96.65+0.30×90)/0.90≈\mathbf{94.43}\); coverage **90%** and official score **NULL/INCOMPLETE**.
3. **No.** Asset-level gates still block dependent products regardless of portfolio score.
4. The score changed due to policy weights, not data. Create a new policy version and run old/new comparisons on the same snapshot.
5. Examples: `run_id`, `policy_version`, `asset_weights`, `asset_score/state`, `snapshot/as_of`, `missing_asset`, `gate_codes`, `scorer_version`.

**Scenario D**

1. No single answer; e.g., `customer_identity` prioritizes accuracy, uniqueness, consistency, and completeness; `order_events` prioritizes timeliness, uniqueness, completeness, and consistency. Each set must sum to 1 with business justification.
2. Identity: verified false merges; authoritative legal ID conflicts. Order events: duplicated payment side effects; missing mandatory settlement events past deadline. Never make missing nicknames a critical gate unless business requires it.
3. Check dimension sum=1 with all six dimensions present, within-dimension rule weights sum=1, and `LEFT JOIN` policy to results for missing rows, states, and denominators.
4. `NO_DATA` has no score; `PENDING` awaits finalization; `CHECK_ERROR` is a measurement error; `NOT_APPLICABLE` only under an approved policy variant; missing rule result → `INCOMPLETE`, never PASS.
5. Group by failure mode, assign rules deliberately, use within-dimension weights, and check overlap/correlation; never duplicate a single blank email into multiple "independent" signals.
6. Perturb weights up/down, drop critical dimension scores, simulate missing rules/sources, check false alerts on labeled history; compare within same policy or re-score the same snapshot.
7. Verify logical payment key vs retry, isolate affected scope, block/quarantine per policy, investigate side effects, fix idempotency, replay/backfill, reconcile ledger, and preserve old/new snapshots.

## Key Takeaways

- **Weights reflect business materiality, not rule counts or row volume.** They require owners, defined usage purposes, consequence assessments, and formal approval.
- Scoring requires **two-tier normalization**: rule weights within dimensions and dimension weights within assets; portfolios maintain separate asset weights. Every tier's weights must sum per policy.
- **Hard gates/floors block non-compensable violations.** A score of 96.65 can still be **GATE_FAILED** if timeliness is 88 below a 90 floor or a critical payment defect exists.
- **Missing measurements are neither 0% nor 100%.** `NO_DATA/PENDING/CHECK_ERROR` make the official score **NULL/INCOMPLETE**, reported separately via `measured_weight_coverage`.
- **Denominators, grain, cohorts, snapshots, rule versions, and source manifests** matter as much as arithmetic. Never let arrived sources hide missing expected sources.
- Avoid **double-counting** dependent rules; distinguish micro vs macro, low-support groups, and high-impact minority cohorts.
- Score changes from **weight/policy updates** do not mean data improved. Backtest, run sensitivity checks, approve, version, and prepare rollbacks before letting scores drive decisions.
- In `DATA_QUALITY`, a trustworthy score sits alongside **all six dimensions—completeness, validity, accuracy, consistency, uniqueness, and timeliness**—plus gate codes, provenance, and usability status, never as a lone aggregate number.
