# Building a Scorecard by Quality Dimension and Usage Need

## Learning Objectives

After this lesson, you will be able to:

1. Explain how a **data quality scorecard** differs from a single composite score.
2. Design indicators with **numerator, denominator, grain, cohort, cutoff time, evidence source, and PASS/FAIL/UNKNOWN status** for the six dimensions of the **DATA_QUALITY** module: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
3. Select different **Critical Data Elements (CDE)**, datasets, and rules by **usage purpose**; distinguish blocking rules (hard gates) from reference targets and weights.
4. Compute dimension scores, weighted composite scores, and **evidence coverage**, without turning unevaluated data into a 100% score.
5. Explain why a score of 90/100 may still be **ineligible for publication**, especially when key errors, financial reconciliation mismatches, or missing expected records exist.
6. Practice **PostgreSQL** to create raw tables and manifests, run format checks, compute each dimension, apply weights across two use cases, and evaluate blocking conditions.
7. Implement the core calculations in **Java 17**, keeping identifiers as strings, VND amounts as exact integers, and returning an unscorable status when evidence is missing.
8. Build scorecards by source, data product, time, and entity group; track trends, SLOs, error budgets, root causes, and remediation plans.
9. Test for common pitfalls: **miscounting denominators, duplicate deliveries, survivorship bias, UNKNOWN metrics, overall averages masking critical errors, and comparing two different rule versions**.

## 1. Why Do We Need a Data Quality Scorecard?

A pipeline may pass schema checks, yet the data still has serious issues:

- There are 10 orders according to the source manifest, but only 9 orders appear.
- One order was delivered twice, risking double-counting revenue.
- One monetary value has an invalid format.
- The monetary amount matches the supporting document, but the business status is contradictory.
- One order arrived past the contractual deadline.
- One monetary amount is validly formatted, yet **differs from the amount verified by the authoritative system**.

Counting total errors is not enough to decide whether a report is usable. If 1,000 records contain one critical regulatory tax-code error, a "99.9% pass" rate may still be **unsafe** for financial publication. Conversely, a missing optional display field may have little impact on an aggregate traffic report.

A **scorecard** combines indicators **separated by dimension, entity, point in time, and usage purpose**, helping answer:

1. **To what extent** has the data been checked?
2. How is each dimension performing, and **against what denominator**?
3. How many records or rules **could not be evaluated**?
4. Which dimensions are **mandatory conditions** for this consumer?
5. Is the composite score reliable enough to **allow use, allow use with warnings, or block**?
6. Which defects require action, who is responsible, and by when must they be remediated?

> **A score is a conditional summary, not a certification that data is correct.** Do not use a green number to hide critical exceptions, missing evidence, or unarrived source data.

### 1.1. A Scorecard Is Not a Leaderboard

A simple leaderboard might show `Dataset A = 92`, `Dataset B = 89`, without revealing that:

- A was checked across six dimensions; B was only checked across two.
- A received data against a complete manifest; B only measured rows that arrived.
- A used new thresholds; B used an older rule version.
- A has few records with a high score; B has millions of records.
- A is regulatory data; B is an experimental dashboard.
- A has errors not yet verified by the source owner; B has been fully reconciled.

Only compare scores when **definitions, eligible populations, periods, versions, coverage, and use cases are compatible**. Otherwise, the two scores describe different objectives.

## 2. Decision Layers in a Trustworthy Scorecard

A scorecard should have at least four layers:

| Layer | Question | Example |
|---|---|---|
| **Rule results** | Which rules PASS, FAIL, or are UNKNOWN on which objects? | `amount_parse_valid` FAIL on delivery D05 |
| **Dimension indicators** | What are the per-dimension rates and their denominators? | Completeness = 9/10 expected orders |
| **Use-case policy** | What are the targets, weights, and hard gates? | Settlement must have zero duplicate keys |
| **Publication decision** | Can the data be used, and with what restrictions? | `BLOCKED` for reconciliation report; `PASS_WITH_WARNINGS` for sandbox |

Do not collapse all four layers into a single field `score=87.88`. A score may be stored for trend tracking, but the **usage decision** also depends on blocking conditions, coverage, and context.

~~~mermaid
flowchart LR
    A["Raw + manifest + authoritative sources"] --> B["Profiling & rule evaluations"]
    B --> C["PASS / FAIL / UNKNOWN & provenance"]
    C --> D["Indicators across 6 dimensions"]
    D --> E["Use-case policy: CDE / weights / SLO"]
    E --> F{"Hard gates and evidence coverage"}
    F -->|Met| G["Publish / publish with warnings"]
    F -->|Not met| H["BLOCK / HOLD / REVIEW"]
    G --> I["Dashboard + trend + audit"]
    H --> I
~~~

### 2.1. Separating Row-Level and Dataset-Level Scores

A record may pass 4/5 rules, but **4/5** does not directly state the completeness rate of the entire dataset. Quality operates at multiple grains:

- **Cell/field:** Does `customer_id` have a verified value?
- **Row/delivery:** Is `amount_raw` validly formatted?
- **Business entity:** Does order O03 have exactly **one** accepted version?
- **Expected ID/window:** Has order O10 arrived yet?
- **Dataset/snapshot:** Rates and distributions of rules across the period.
- **Consumer/use case:** Does the dataset meet settlement or exploratory needs?

Computing `COUNT(*) FILTER (WHERE passed) / COUNT(*)` over **deliveries** does not necessarily answer questions about **expected business orders**. A scorecard must explicitly declare the grain of each metric.

## 3. The Six Quality Dimensions and How to Measure Them

### 3.1. Completeness

**Question:** Have all orders or fields that **ought to be present** been received/supplied?

With an expected ID manifest:

\[
C=\frac{\#\{\text{expected IDs received at least once}\}}
{\#\{\text{expected IDs}\}}.
\]

This differs from the non-NULL rate of a field:

\[
C_{\mathrm{field}}=
\frac{\#\{\text{eligible records with required value present}\}}
{\#\{\text{eligible records that must have the field}\}}.
\]

These two metrics are different. An undelivered order **does not appear as a row with NULL**; you need a source manifest, snapshot source, or list of expected keys.

**Risk:** Counting only received orders and reporting completeness=100%, completely missing O10.

### 3.2. Validity

**Question:** Does the data conform to types, syntax, domain, format, enum, and mandatory rules?

A metric on deliveries:

\[
V=\frac{\#\{\text{deliveries with valid payload}\}}
{\#\{\text{deliveries checked}\}}.
\]

For example, `amount_raw="oops"` cannot be parsed into an integer VND amount per contract. However, `amount_raw="999000"` being format-valid **does not prove the amount is accurate**.

Each check must declare: source, schema version, applicability conditions, numeric syntax, unit, timezone, and missing-value classification.

### 3.3. Accuracy

**Question:** Do the values match independent evidence from a **source of truth**?

\[
A=
\frac{\#\{\text{records matching reference}\}}
{\#\{\text{records actually comparable}\}}.
\]

Accuracy **cannot be known** from schema alone or by comparing against an average. It requires an authoritative source/document, version, effective time, and proper identity mapping. If no reference source is available, the metric must be **UNKNOWN/NOT_EVALUATED**, never defaulted to 100%.

**Risk:** Reporting accuracy=100% when only 1/1 record was verified and 999 records lack evidence. You must also publish **comparison coverage**.

### 3.4. Consistency

**Question:** Do fields/tables/systems obey consistent business relationships?

Examples:

- `status=SETTLED` must have a positive amount.
- `status=CANCELLED` requires the amount reported in `settled_amount` to be 0, per this example's contract.
- `net_amount=gross_amount-discount_amount` if no other tax/fee components exist.
- `currency` on item lines matches the order header when required by contract.

\[
K=\frac{\#\{\text{eligible objects satisfying the relationship}\}}
{\#\{\text{eligible evaluable objects}\}}.
\]

If `amount_raw` fails to parse, the amount-vs-status rule may be **UNKNOWN**, which differs from FAIL. **Never turn a parse failure into a consistency PASS.**

### 3.5. Uniqueness

**Question:** Are there multiple deliveries for the same business key?

There are several valid denominators that are **not interchangeable**:

\[
U_{\mathrm{keys}}=
\frac{\#\{\text{business keys with exactly 1 delivery}\}}
{\#\{\text{observed business keys}\}}.
\]

\[
U_{\mathrm{deliveries}}=
\frac{\#\{\text{deliveries belonging to a unique key group}\}}
{\#\{\text{deliveries}\}}.
\]

For example, 9 business keys are observed; one key has two deliveries, and the other eight have one delivery each → `U_keys=8/9` whereas `U_deliveries=8/10`. You must choose and name the metric clearly.

Do not blindly apply `SELECT DISTINCT` to hide retries or conflicting payloads. You need to classify **identical replays** vs **conflicting duplicates** and establish idempotent publishing conditions.

### 3.6. Timeliness

**Question:** Were expected objects **delivered before the deadline**?

With a finalized manifest and a deadline per ID:

\[
T=\frac{\#\{\text{expected IDs arriving on time}\}}
{\#\{\text{expected IDs due in cohort}\}}.
\]

An ID that **has not arrived** past the deadline must be counted as **not on time**, not excluded from the denominator. An ID that arrived on time with an invalid format can still be **on time in terms of delivery**; those are two separate dimensions. If the SLO requires **usable & on-time**, you need a separate intersection metric requiring both validity and timeliness.

**Warning:** Future data that has not yet matured must not be counted as late; you must define `deadline_at`, `evaluation_cutoff`, and a `PENDING` state.

### 3.7. Referential Integrity and Anomalies as Supporting Indicators

Beyond the six core dimensions, a data product often measures:

- Rate of foreign keys with a valid parent.
- Rate of identifiable source and lineage.
- Rate of records remediated after quarantine.
- Count of anomaly alerts, distribution drift, and exception age.
- Freshness and end-of-pipeline latency.
- Rate of breaking schema contract changes.

Do not arbitrarily merge every metric into a single dimension just to compute a score. You can map **referential integrity** to consistency/validity by policy, or create a separate **operational health panel**, while documenting the classification to avoid double-counting.

## 4. Selecting Usage Scope and CDEs by Usage Need

### 4.1. One Data Source, Multiple Different Needs

Suppose the same order dataset serves:

| Need | Data Usage Decision | CDEs / Priorities |
|---|---|---|
| **FINANCE_SETTLEMENT** | Finalize amounts to reconcile and publish | Order ID, amount, status, uniqueness, reconciliation evidence |
| **EXPLORATORY_MONITORING** | Preview data quality and pipeline trends in an internal analytics environment | Coverage, on-time arrival rate, format errors, warning labels |
| **CUSTOMER_SUPPORT** | Look up specific order status for customers | Correct identity, status, freshness, access permissions |
| **RISK_OR_COMPLIANCE** | Make decisions with legal/regulatory impact | Hard gates, lineage, supporting documents, approval status |

In particular, **EXPLORATORY_MONITORING is not an authoritative output for financial settlement or automated customer-facing actions**. A result suitable for error analysis may be completely inadequate for FINANCE_SETTLEMENT.

### 4.2. Do Not Just Change Weights; Review the Rules

In practice, two use cases may require **different sets of fields and expected IDs**. For instance, marketing attribution might require `channel_code`, whereas financial settlement mandates `settled_amount` and reference keys.

Process:

1. List the consumer's decisions or tasks.
2. Identify the dataset, grain, sources, and period.
3. Flag CDEs with high impact if incorrect.
4. Define rules, evidence sources, and denominators for each CDE.
5. Set **hard gates**, minimum coverage, thresholds, and SLAs.
6. Only then choose explainable weights.
7. Record the policy version and approver.
8. Test threshold scenarios and failure modes.

The example below uses **the same six metrics** to make the impact of weights easy to see; in production, adjust **rule scope and eligibility** per use case as well.

### 4.3. Do Not Confuse Criticality with Weight

A mandatory field may carry a **small weight** in a weighted average yet still act as a **hard gate**: missing a critical customer ID can block publication. Weight reflects priority for improvement ranking, not blocking authority.

## 5. Designing a Correct Metric Before Thinking About a Total Score

### 5.1. Minimum Metric Contract

~~~yaml
metric_id: DQ-COMPLETENESS-ORDER-001
metric_version: v1
dimension: COMPLETENESS
population: expected_orders_due_by_cutoff
grain: business_order_id
source_system: ORDER_PORTAL
period: 2026-12-09
numerator: expected_order_ids_with_at_least_one_delivery
denominator: all_expected_order_ids_matured_by_cutoff
unknown_policy: no_manifest_means_UNSCORABLE
source_of_truth: versioned_order_manifest
cutoff: 2026-12-09T11:00:00Z
target: 99.5_percent
owner: Data Product Owner
~~~

For every metric, fully declare:

- **Name/definition:** What is being measured and which dimension it belongs to.
- **Population:** The expected or eligible set.
- **Grain:** Field, raw delivery, logical key, relationship, or window.
- **Numerator/denominator:** Explicit PASS/eligible counts.
- **Evaluation timing:** Batch/version/cutoff and finality rules.
- **Evidence:** What data suffices to assert PASS/FAIL.
- **UNKNOWN/NOT_APPLICABLE:** Conditions under which it cannot be evaluated and how it is reported.
- **Rule/version/owner:** Who owns changes and investigations.
- **Threshold/gate/alert:** Impact on publication.
- **Lineage:** Raw IDs, reference sources, SQL/model version.

### 5.2. Three-Valued Logic for Rules

Do not store only a boolean `is_valid`:

| Status | Meaning | How It Is Counted |
|---|---|---|
| **PASS** | Evaluated and passed | Included in numerator and denominator |
| **FAIL** | Evaluated and failed | Included in denominator, not in numerator |
| **UNKNOWN** | Insufficient evidence or rule could not be evaluated | Grouped separately, never defaulted to PASS |
| **NOT_APPLICABLE** | Rule genuinely does not apply per contract | Excluded from denominator **with justification** |
| **PENDING** | Not yet matured / waiting on source with a deadline | Reported separately, not treated as final |
| **ERROR_EVALUATING** | The rule or pipeline itself failed | Not treated as passing data |

The rate:

\[
r_d=\frac{\text{PASS}_d}{\text{PASS}_d+\text{FAIL}_d}
\]

only describes the **evaluated set**. You should also publish:

\[
\operatorname{EvidenceCoverage}_d=
\frac{\text{PASS}_d+\text{FAIL}_d}
{\text{expected applicable objects}_d}
\]

when an expected universe exists. Never compare `r=100%` between a cohort with 10% coverage and one with 100% coverage as if they were equally reliable.

**When denominator=0**, the metric is **NO_EVALUABLE_DATA**; do not default to 0% or 100% without an explicit policy. Never use `COALESCE(PASS/NULLIF(total,0),1)` to turn missing data into perfection.

### 5.3. Denominators Can Differ Across Dimensions

| Dimension | Example Valid Denominator | Grain |
|---|---|---|
| Completeness | Manifest expected IDs | Logical order |
| Validity | Deliveries received and checked | Raw delivery |
| Accuracy | Unambiguous records with authoritative amount | Comparable logical order |
| Consistency | Valid payloads sufficient for cross-field rules | Evaluated delivery |
| Uniqueness | Distinct observed business keys | Logical key |
| Timeliness | Expected IDs whose deadline has passed | Logical order |

Dimension scores **are not identical ratios over the same 10 rows**. That is normal if the contract is transparent; what is dangerous is summing raw numerators and denominators across six dimensions and claiming "x% of rows are correct."

## 6. Aggregating Dimension and Use-Case Scores

### 6.1. Dimension Score

For dimension \(d\):

\[
S_d=100\times\frac{N_{pass,d}}{N_{evaluated,d}},
\]

when \(N_{evaluated,d}>0\). If evidence is missing, `S_d` is **UNKNOWN**, not 100.

If a dimension comprises multiple rules, decide upfront:

- **All-rules-pass:** An object passes the dimension only when all mandatory rules pass.
- **Rule-average:** Average across rules, though this can mask critical errors.
- **CDE-weighted:** Use only with an explicit weight allocation policy and double-count prevention.
- **Gate-first:** A critical rule failure blocks regardless of the average.

Do not mix rule failure counts with record counts: one record with five errors produces five rule failures, yet remains **one record** at the record grain.

### 6.2. Weighted Composite Score

For use case \(u\), the six dimensions have weights \(w_{u,d}\ge0\) summing to 1:

\[
S_u=\sum_{d\in D}w_{u,d}\times S_d,
\qquad \sum_{d\in D}w_{u,d}=1.
\]

Compute this formula only when:

1. All six dimensions required by policy are present.
2. No required dimension is **UNKNOWN**.
3. The sum of weights is verified to equal 1.
4. All metrics come from the stated snapshot/version/cutoff.
5. Source data reconciliation and minimum evidence coverage are satisfied.

**Never** let `SUM` skip a NULL dimension and silently renormalize into a flattering score. If a non-applicable dimension is allowed to be omitted, it requires an explicit, versioned policy.

### 6.3. Separating Score from Decision Status

A decision engine may return:

~~~text
use_case = FINANCE_SETTLEMENT
weighted_score = 87.88
hard_gate_status = FAIL
decision = BLOCKED
reason = accuracy_mismatch, duplicate_key, manifest_gap

use_case = EXPLORATORY_MONITORING
weighted_score = 85.35
hard_gate_status = PASS_FOR_NON_AUTHORITATIVE_USE
decision = PASS_WITH_WARNINGS
warning = incomplete, duplicate, inaccurate_amount
~~~

**Meeting a numeric threshold is not certification.** Some policies require owner review and evidence coverage regardless of the score.

### 6.4. Scoring Is Not Adding Incompatible Units

Do not add P95 latency (ms) to 90% completeness and divide by two. Quantitative metrics must be mapped to an **explicit score/utility scale** with clear good/bad directionality before aggregation. In this lesson, all six dimensions are **0–100 PASS rates** to avoid unit mismatches.

## 7. Practice Dataset: 10 Expected Orders, 10 Deliveries

Suppose the `ORDER_PORTAL` data product emits order status summary messages on **2026-12-09**. The source has a finalized manifest of **10 business order IDs**; each order must be delivered before **10:15 UTC**.

This is a synthetic teaching dataset. The goal is to see how a record can pass one dimension while failing another.

### 7.1. Manifest and Reference Source

| Order ID | Reference Amount (VND) | Deadline UTC |
|---|---:|---|
| O01 | 100,000 | 10:15 |
| O02 | 250,000 | 10:15 |
| O03 | 300,000 | 10:15 |
| O04 | 400,000 | 10:15 |
| O05 | 100,000 | 10:15 |
| O06 | 600,000 | 10:15 |
| O07 | 700,000 | 10:15 |
| O08 | 800,000 | 10:15 |
| O09 | 900,000 | 10:15 |
| O10 | 1,000,000 | 10:15 |

Reference values are assumed to be confirmed by an authoritative system. **Reconciling the amount** does not prove the **order status** is correct; those are two separate rules.

### 7.2. Received Deliveries

| Delivery | Order ID | amount_raw | status | delivered_at UTC | Notes |
|---|---|---|---|---|---|
| D01 | O01 | `100000` | SETTLED | 10:01 | Valid |
| D02 | O02 | `250000` | SETTLED | 10:02 | Valid |
| D03 | O03 | `300000` | SETTLED | 10:03 | First delivery |
| D04 | O03 | `300000` | SETTLED | 10:04 | **Duplicate delivery** |
| D05 | O04 | `oops` | SETTLED | 10:05 | **Invalid amount format** |
| D06 | O05 | `100000` | CANCELLED | 10:06 | **Status–amount contradiction** |
| D07 | O06 | `999000` | SETTLED | 10:07 | **Differs from reference amount** |
| D08 | O07 | `700000` | SETTLED | 10:08 | Valid |
| D09 | O08 | `800000` | SETTLED | 10:09 | Valid |
| D10 | O09 | `900000` | SETTLED | 10:21 | **Late arrival** |
| — | O10 | No delivery | — | — | **Missing business order** |

Thus we have:

- **10 expected business IDs** (O01–O10).
- **10 physical deliveries** (D01–D10).
- **9 distinct IDs** actually received (O01–O09).
- **1 missing ID** (O10).
- **1 duplicated logical key** (O03 has two deliveries).
- **1 invalid format** (D05).
- **1 inconsistent status** (D06).
- **1 accuracy mismatch** on the valid comparable set (O06).
- **1 late ID** (O09) and **1 overdue missing ID** (O10).

The shared deadline is 10:15; the evaluation cutoff is **11:00 UTC** on the same day, meaning all 10 orders have matured for timeliness evaluation. In production, record source manifest ID, timezone, policy version, and allowed-lateness rules.

### 7.3. Why Not Lump Every Issue Into a Single Error Count?

- O03 was delivered twice, **yet both payloads are validly formatted**.
- O04 has a message arriving on time, **yet its amount format is invalid**.
- O05 has an amount matching the reference, **yet `CANCELLED` + positive `settled_amount` violates the contract**.
- O06 has a valid status/format, **yet its amount disagrees with the reference**.
- O09 is format-valid and matches the amount, **yet arrived late**.
- O10 has no payload, so you cannot score format/status on a non-existent row.

Saying "there are six errors out of ten rows, score 40%" is a calculation **with no grain, no policy, and a high risk of double-counting**.

## 8. Hand Calculation of the Six Dimensions: Correct Numerators and Denominators

### 8.1. Completeness — 9/10

O01–O09 are present; O10 is missing:

\[
C=\frac{9}{10}\times100=\mathbf{90\%}.
\]

The duplicate delivery of O03 does not increase completeness: O03 is already present, so receiving O03 again does not turn 9 IDs into 10 IDs.

### 8.2. Validity — 9/10 on Physical Deliveries

Out of 10 deliveries, D05 has `amount_raw="oops"`, which fails format validation. All statuses are in the valid enum:

\[
V=\frac{9}{10}\times100=\mathbf{90\%}.
\]

Both deliveries of O03 are counted because **the validity grain in this example is physical delivery**, not distinct key. This is an intentional choice that must be disclosed; if you want validity at the logical-order level, you must define duplicate resolution upfront.

### 8.3. Accuracy — 6/7 on Unambiguous Comparable IDs

To reconcile amounts, use only business IDs that:

1. Have **exactly one** physical delivery for that ID.
2. Have a validly parsed amount.
3. Have a verified reference.

O03 is excluded from the **unique-amount comparison set** due to duplicate deliveries; O04 is excluded due to invalid format; O10 has no data. Seven orders remain: **O01, O02, O05, O06, O07, O08, O09**.

Six orders match the reference amount, while O06 differs:

\[
A=\frac{6}{7}\times100\approx\mathbf{85.71\%}.
\]

**Evidence coverage for accuracy** across the 10 expected IDs is:

\[
Coverage_A=\frac{7}{10}\times100=\mathbf{70\%}.
\]

Do not report "85.71% accuracy across all orders" without stating that only 7/10 were comparable under policy. `accuracy_pass_rate` and `accuracy_evidence_coverage` answer **two different questions**.

### 8.4. Consistency — 8/9 on Format-Valid Deliveries

Illustrative contract for `settled_amount_vnd`:

- `SETTLED`: amount **greater than 0**.
- `CANCELLED`: amount **equal to 0**.

D05 fails amount parsing → cross-field rule is **UNKNOWN**, not PASS/FAIL. Nine deliveries have valid formats. D06 has status CANCELLED with a positive amount → FAIL; the other eight deliveries PASS:

\[
K=\frac{8}{9}\times100\approx\mathbf{88.89\%}.
\]

O03 is evaluated twice in **delivery-grain consistency**, so the duplicate must be noted explicitly; a logical-order scorecard may choose a different denominator.

### 8.5. Uniqueness — 8/9 Observed Keys

Out of 9 observed business keys, O03 has two deliveries; the other 8 keys have exactly one:

\[
U=\frac{8}{9}\times100\approx\mathbf{88.89\%}.
\]

If measured as "physical deliveries belonging to a single-delivery key," it would be **8/10 = 80%**. The two numbers have **different definitions**; never cherry-pick the higher one.

### 8.6. Timeliness — 8/10 Expected IDs

At the 11:00 cutoff:

- O01–O08: have at least one on-time delivery.
- O09: first delivery at 10:21, after the 10:15 deadline.
- O10: no delivery despite being past deadline.

\[
T=\frac{8}{10}\times100=\mathbf{80\%}.
\]

This measures **first delivery arrival** only, without requiring a verified payload. If the requirement is **publishing usable data on time**, build a separate intersection rule combining **validity, accuracy, uniqueness, and timeliness**, rather than calling 80% usable-on-time.

### 8.7. Dimension Summary Table

| Dimension | PASS / evaluated | Score | Must Read Alongside |
|---|---:|---:|---|
| COMPLETENESS | 9 / 10 expected IDs | **90.00** | Missing ID O10 |
| VALIDITY | 9 / 10 deliveries | **90.00** | D05 format fail |
| ACCURACY | 6 / 7 comparable IDs | **85.71** | Coverage 7/10; O06 mismatch |
| CONSISTENCY | 8 / 9 evaluable deliveries | **88.89** | D05 UNKNOWN; D06 fail |
| UNIQUENESS | 8 / 9 observed keys | **88.89** | O03 duplicated |
| TIMELINESS | 8 / 10 due expected IDs | **80.00** | O09 late, O10 overdue missing |

**Warning:** This table spans multiple grains and denominators, not a single statement like "86.9% of records are correct." Aggregation serves **prioritization and policy decisions**, not replacing detailed evidence.

## 9. Two Usage Needs and Weight Selection

### 9.1. Illustrative Weights

| Dimension | FINANCE_SETTLEMENT | EXPLORATORY_MONITORING |
|---|---:|---:|
| COMPLETENESS | 20% | 20% |
| VALIDITY | 15% | 10% |
| ACCURACY | 30% | 10% |
| CONSISTENCY | 15% | 10% |
| UNIQUENESS | 15% | 10% |
| TIMELINESS | 5% | 40% |
| **Total** | **100%** | **100%** |

Financial settlement emphasizes amount accuracy, uniqueness, and completeness; internal monitoring prioritizes timeliness to surface issues quickly for engineering triage. **Weights are illustrative choices, not industry standards.**

### 9.2. Computing Weighted Scores

Finance:

\[
\begin{aligned}
S_F={}&0.20(90)+0.15(90)+0.30(85.7143)\\
&+0.15(88.8889)+0.15(88.8889)+0.05(80)\\
\approx{}&\mathbf{87.88}/100.
\end{aligned}
\]

Exploratory:

\[
\begin{aligned}
S_E={}&0.20(90)+0.10(90)+0.10(85.7143)\\
&+0.10(88.8889)+0.10(88.8889)+0.40(80)\\
\approx{}&\mathbf{85.35}/100.
\end{aligned}
\]

**Do not rank Finance "better" than Exploratory because 87.88 > 85.35**: the two numbers use different weights for different purposes. They are not a universal scale for comparing teams; the same underlying data yields different composite scores without a single row being fixed.

### 9.3. Hard Gates: Composite Score Does Not Decide Everything

Example policy:

**FINANCE_SETTLEMENT**

- Weighted score ≥ **95**.
- Completeness ≥ **99%**.
- Accuracy ≥ **99%** and evidence coverage ≥ **95%**.
- Uniqueness = **100%** on observed business keys.
- Timeliness ≥ **99%**.
- Zero unresolved critical amount mismatches or duplicates.

The example dataset is **BLOCKED** because mandatory conditions fail, even though a score of **87.88** can be computed.

**EXPLORATORY_MONITORING** in a **non-authoritative internal observation and analysis** environment, not for settlement or customer-facing actions:

- Weighted score ≥ **85**.
- Completeness ≥ **85%**.
- Validity ≥ **85%**.
- Timeliness ≥ **75%**.
- Surface all missing, duplicate, and accuracy exceptions; never patch amounts from the score; never expose as authoritative data.

The example dataset qualifies for **PASS_WITH_WARNINGS** for this **narrow** purpose because the score **85.35** and key thresholds are met. That **does not** permit using it for settlement or as an authoritative amount source.

### 9.4. What If a Dimension Is UNKNOWN?

If accuracy lacks a reference source, instead of letting the score silently become:

~~~text
FINANCE score = weighted average of 5 remaining dimensions
~~~

return:

~~~text
ACCURACY = UNKNOWN_NO_AUTHORITATIVE_REFERENCE
FINANCE weighted_score = NULL / UNSCORABLE
FINANCE decision = HOLD
reason = MISSING_REQUIRED_EVIDENCE
~~~

A policy may **allow** excluding a `NOT_APPLICABLE` dimension and reallocating weights, but this must be approved, versioned, and **never compared directly against a full six-dimension score**.

## 10. PostgreSQL: Creating the Manifest and Deliveries

All examples below run in PostgreSQL within **a single connection session**, using temporary tables. Table names are practice fixtures, not standardized production tables.

### 10.1. Expected Manifest, Reference Amounts, and Deadlines

~~~sql
CREATE TEMP TABLE dq_score_manifest (
    order_id TEXT PRIMARY KEY,
    amount_reference_vnd NUMERIC(18,0) NOT NULL,
    deadline_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_score_manifest VALUES
 ('O01',100000,'2026-12-09 10:15:00+00'),
 ('O02',250000,'2026-12-09 10:15:00+00'),
 ('O03',300000,'2026-12-09 10:15:00+00'),
 ('O04',400000,'2026-12-09 10:15:00+00'),
 ('O05',100000,'2026-12-09 10:15:00+00'),
 ('O06',600000,'2026-12-09 10:15:00+00'),
 ('O07',700000,'2026-12-09 10:15:00+00'),
 ('O08',800000,'2026-12-09 10:15:00+00'),
 ('O09',900000,'2026-12-09 10:15:00+00'),
 ('O10',1000000,'2026-12-09 10:15:00+00');
~~~

Reference amounts belong to an authoritative system **under the lesson's assumption**. Production requires proof/version, as-of validity, jurisdiction/currency, and source ownership. Never fabricate a reference by copying the amount under test, as that is not independent reconciliation.

### 10.2. Physical Deliveries Table

~~~sql
CREATE TEMP TABLE dq_score_deliveries (
    delivery_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    amount_raw TEXT,
    order_status_raw TEXT,
    delivered_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_score_deliveries VALUES
 ('D01','O01','100000','SETTLED',
  '2026-12-09 10:01:00+00'),
 ('D02','O02','250000','SETTLED',
  '2026-12-09 10:02:00+00'),
 ('D03','O03','300000','SETTLED',
  '2026-12-09 10:03:00+00'),
 ('D04','O03','300000','SETTLED',
  '2026-12-09 10:04:00+00'),
 ('D05','O04','oops','SETTLED',
  '2026-12-09 10:05:00+00'),
 ('D06','O05','100000','CANCELLED',
  '2026-12-09 10:06:00+00'),
 ('D07','O06','999000','SETTLED',
  '2026-12-09 10:07:00+00'),
 ('D08','O07','700000','SETTLED',
  '2026-12-09 10:08:00+00'),
 ('D09','O08','800000','SETTLED',
  '2026-12-09 10:09:00+00'),
 ('D10','O09','900000','SETTLED',
  '2026-12-09 10:21:00+00');
~~~

**Design point:** The raw table keeps **both D03 and D04**. `delivery_id` is the physical key; `order_id` is the business key. Do not put `UNIQUE(order_id)` on raw and drop duplicate messages without preserving evidence.

### 10.3. Checking for Unexpected Deliveries Outside the Manifest

~~~sql
SELECT
    d.delivery_id,
    d.order_id
FROM dq_score_deliveries AS d
LEFT JOIN dq_score_manifest AS m
  ON m.order_id = d.order_id
WHERE m.order_id IS NULL;
~~~

On this sample set, the result is **0 rows**. In production, unmatched source IDs must go to an exception table and be checked for referential integrity, never silently dropped just because they are absent from the current manifest if valid late windows or corrections exist.

## 11. PostgreSQL: Validation, Consistency, and Uniqueness

### 11.1. Safe Amount Parsing Before Scoring

Lesson contract: `amount_raw` is a **non-negative integer VND, 1–12 ASCII digits**, with no thousand separators; status is `SETTLED` or `CANCELLED`.

~~~sql
CREATE TEMP VIEW dq_score_validated AS
WITH surface AS (
    SELECT
        delivery_id,
        order_id,
        delivered_at,
        NULLIF(BTRIM(amount_raw), '') AS amount_text,
        UPPER(NULLIF(BTRIM(order_status_raw), ''))
            AS order_status
    FROM dq_score_deliveries
),
checked AS (
    SELECT
        s.*,
        COALESCE(
            amount_text ~ '^[0-9]{1,12}$', FALSE
        ) AS amount_shape_ok
    FROM surface AS s
),
typed AS (
    SELECT
        c.*,
        CASE
          WHEN amount_shape_ok
            THEN amount_text::numeric(18,0)
        END AS amount_vnd
    FROM checked AS c
)
SELECT
    t.delivery_id,
    t.order_id,
    t.delivered_at,
    t.amount_text,
    t.order_status,
    t.amount_vnd,
    CASE
      WHEN t.amount_text IS NULL
        THEN 'MISSING_AMOUNT'
      WHEN NOT t.amount_shape_ok
        THEN 'INVALID_AMOUNT_FORMAT'
      WHEN t.order_status IS NULL
        THEN 'MISSING_STATUS'
      WHEN t.order_status NOT IN (
        'SETTLED','CANCELLED'
      ) THEN 'INVALID_STATUS'
      ELSE 'VALID'
    END AS validity_status,
    CASE
      WHEN t.amount_shape_ok
       AND t.order_status IN ('SETTLED','CANCELLED')
        THEN (
          (t.order_status = 'SETTLED'
              AND t.amount_vnd > 0)
          OR
          (t.order_status = 'CANCELLED'
              AND t.amount_vnd = 0)
        )
      ELSE NULL
    END AS consistency_pass
FROM typed AS t;
~~~

Key behaviors:

- D05 retains raw text `oops` and is flagged `INVALID_AMOUNT_FORMAT`; the batch does not fail on cast.
- D06 has a valid amount, so the consistency rule is evaluated and returns **FALSE**.
- D05 has no valid amount to check against status → `consistency_pass=NULL`, **never** treated as PASS.
- D07's amount `999000` is a valid integer, **yet its accuracy is unknown** until reconciled against the reference.
- Do not include negative or contract-violating amounts in the score just to inflate the denominator.

### 11.2. Logical-Grain Manifest Rollup

~~~sql
CREATE TEMP VIEW dq_score_manifest_rollup AS
SELECT
    m.order_id,
    m.amount_reference_vnd,
    m.deadline_at,
    COUNT(d.delivery_id) AS delivery_count,
    MIN(d.delivered_at) AS first_delivered_at
FROM dq_score_manifest AS m
LEFT JOIN dq_score_deliveries AS d
  ON d.order_id = m.order_id
GROUP BY
    m.order_id,
    m.amount_reference_vnd,
    m.deadline_at;
~~~

The view returns **10 rows**: O03 has `delivery_count=2`, O10 has 0, and the rest have 1. `MIN(delivered_at)` selects the **earliest delivery** for timeliness under this lesson's contract, not the best verified payload.

### 11.3. Inspecting Duplicated Keys

~~~sql
SELECT order_id, delivery_count
FROM dq_score_manifest_rollup
WHERE delivery_count > 1
ORDER BY order_id;
~~~

Expected: O03, count=2. In real data, compare payload hashes, source sequences, transaction IDs, and validity to distinguish an **identical replay** from a **conflicting duplicate**. Two identical deliveries must not double-count revenue, even if handled as a valid replay in a separate layer.

### 11.4. Classifying Timeliness by Expected ID

~~~sql
SELECT
    order_id,
    delivery_count,
    first_delivered_at,
    deadline_at,
    CASE
      WHEN delivery_count = 0 THEN 'MISSING_OVERDUE'
      WHEN first_delivered_at <= deadline_at THEN 'ON_TIME'
      ELSE 'LATE'
    END AS delivery_status
FROM dq_score_manifest_rollup
ORDER BY order_id;
~~~

Expected: 8 `ON_TIME`, 1 `LATE` (O09), and 1 `MISSING_OVERDUE` (O10). This evaluation assumes the 11:00 cutoff has passed after the deadline. With a manifest containing future windows, filter to IDs that **have matured** or separate a `PENDING_NOT_DUE` status.

## 12. PostgreSQL: Computing Six Dimensions Without Mixing Denominators

### 12.1. Creating the Dimension Metrics View

~~~sql
CREATE TEMP VIEW dq_score_dimension_metrics AS
WITH comparable AS (
    SELECT
        v.order_id,
        v.amount_vnd,
        r.amount_reference_vnd
    FROM dq_score_validated AS v
    JOIN dq_score_manifest_rollup AS r
      ON r.order_id = v.order_id
    WHERE r.delivery_count = 1
      AND v.validity_status = 'VALID'
),
counts AS (
    SELECT
        'COMPLETENESS'::text AS dimension,
        COUNT(*) FILTER (
          WHERE delivery_count > 0
        )::numeric AS passed,
        COUNT(*)::numeric AS evaluated
    FROM dq_score_manifest_rollup

    UNION ALL
    SELECT
        'VALIDITY',
        COUNT(*) FILTER (
          WHERE validity_status = 'VALID'
        )::numeric,
        COUNT(*)::numeric
    FROM dq_score_validated

    UNION ALL
    SELECT
        'ACCURACY',
        COUNT(*) FILTER (
          WHERE amount_vnd = amount_reference_vnd
        )::numeric,
        COUNT(*)::numeric
    FROM comparable

    UNION ALL
    SELECT
        'CONSISTENCY',
        COUNT(*) FILTER (
          WHERE consistency_pass IS TRUE
        )::numeric,
        COUNT(*) FILTER (
          WHERE consistency_pass IS NOT NULL
        )::numeric
    FROM dq_score_validated

    UNION ALL
    SELECT
        'UNIQUENESS',
        COUNT(*) FILTER (
          WHERE delivery_count = 1
        )::numeric,
        COUNT(*) FILTER (
          WHERE delivery_count > 0
        )::numeric
    FROM dq_score_manifest_rollup

    UNION ALL
    SELECT
        'TIMELINESS',
        COUNT(*) FILTER (
          WHERE first_delivered_at <= deadline_at
        )::numeric,
        COUNT(*)::numeric
    FROM dq_score_manifest_rollup
)
SELECT
    dimension,
    passed,
    evaluated,
    CASE
      WHEN evaluated = 0 THEN NULL
      ELSE ROUND(100 * passed / evaluated, 4)
    END AS score_pct
FROM counts;
~~~

**Intentional limitation of the example:** The manifest is verified and all 10 IDs are due. If a period has no expected manifest, do not compute completeness/timeliness from an empty set and assign 100. If raw contains unexpected order IDs, you need a separate policy for referential integrity and proper population evaluation.

### 12.2. Viewing the Dimension Rates

~~~sql
SELECT dimension, passed, evaluated, score_pct
FROM dq_score_dimension_metrics
ORDER BY dimension;
~~~

Result:

~~~text
ACCURACY      6 / 7   = 85.7143
COMPLETENESS  9 / 10  = 90.0000
CONSISTENCY   8 / 9   = 88.8889
TIMELINESS    8 / 10  = 80.0000
UNIQUENESS    8 / 9   = 88.8889
VALIDITY      9 / 10  = 90.0000
~~~

**Do not compute** `SUM(passed)/SUM(evaluated)` as a six-dimension composite score: that arbitrarily pools expected IDs, physical deliveries, and comparable logical IDs, giving larger-denominator dimensions weights never approved by the data owner.

### 12.3. Accuracy Evidence Coverage

~~~sql
SELECT
    m.evaluated AS comparable_orders,
    (
      SELECT COUNT(*) FROM dq_score_manifest
    ) AS expected_orders,
    ROUND(
      100 * m.evaluated /
      NULLIF((
        SELECT COUNT(*) FROM dq_score_manifest
      ),0), 2
    ) AS accuracy_evidence_coverage_pct
FROM dq_score_dimension_metrics AS m
WHERE m.dimension = 'ACCURACY';
~~~

Result: comparable **7**, expected **10**, coverage **70%**.

This metric must sit alongside `accuracy_pass_rate=85.71%`; it is not multiplied into the accuracy score by default unless policy explicitly defines how to combine them.

### 12.4. Retaining Reasons and Records for Remediation

~~~sql
SELECT
    delivery_id,
    order_id,
    amount_text,
    amount_vnd,
    validity_status,
    consistency_pass
FROM dq_score_validated
WHERE validity_status <> 'VALID'
   OR consistency_pass IS FALSE
ORDER BY delivery_id;
~~~

Returns D05 and D06. However, O06's amount mismatch and O03's duplicate **do not appear in this query**—you must maintain a **per-rule results table** or multi-grain exception log so accuracy and uniqueness issues are not missed.

### 12.5. Investigating Amount Mismatches on the Comparable Set

~~~sql
SELECT
    v.order_id,
    v.delivery_id,
    v.amount_vnd AS observed_amount_vnd,
    m.amount_reference_vnd,
    v.amount_vnd - m.amount_reference_vnd
      AS difference_vnd
FROM dq_score_validated AS v
JOIN dq_score_manifest_rollup AS m
  ON m.order_id = v.order_id
WHERE m.delivery_count = 1
  AND v.validity_status = 'VALID'
  AND v.amount_vnd IS DISTINCT FROM
      m.amount_reference_vnd
ORDER BY v.order_id;
~~~

Expected O06: observed **999000**, reference **600000**, difference **+399000 VND**. This difference must not be overwritten with the reference without a formal correction and audit workflow; first verify the authoritative source, effective time, and version.

## 13. PostgreSQL: Weights, Composite Score, and Hard Gates

### 13.1. Storing Weights by Use Case

~~~sql
CREATE TEMP TABLE dq_score_weights (
    use_case TEXT NOT NULL,
    dimension TEXT NOT NULL,
    weight NUMERIC(8,5) NOT NULL CHECK (
        weight >= 0 AND weight <= 1
    ),
    PRIMARY KEY (use_case, dimension)
);

INSERT INTO dq_score_weights VALUES
 ('FINANCE_SETTLEMENT','COMPLETENESS',0.20),
 ('FINANCE_SETTLEMENT','VALIDITY',0.15),
 ('FINANCE_SETTLEMENT','ACCURACY',0.30),
 ('FINANCE_SETTLEMENT','CONSISTENCY',0.15),
 ('FINANCE_SETTLEMENT','UNIQUENESS',0.15),
 ('FINANCE_SETTLEMENT','TIMELINESS',0.05),

 ('EXPLORATORY_MONITORING','COMPLETENESS',0.20),
 ('EXPLORATORY_MONITORING','VALIDITY',0.10),
 ('EXPLORATORY_MONITORING','ACCURACY',0.10),
 ('EXPLORATORY_MONITORING','CONSISTENCY',0.10),
 ('EXPLORATORY_MONITORING','UNIQUENESS',0.10),
 ('EXPLORATORY_MONITORING','TIMELINESS',0.40);
~~~

Production requires `effective_from`, `effective_to`, `policy_version`, `approved_by`, severity/guardrails, and a **non-overlapping validity window** constraint across versions. The example table is an approved snapshot without historical versioning.

### 13.2. Computing Scores Without Swallowing NULL Dimensions

~~~sql
CREATE TEMP VIEW dq_score_use_case_results AS
WITH weighted AS (
    SELECT
        w.use_case,
        COUNT(*) AS supplied_dimensions,
        COUNT(*) FILTER (
          WHERE m.dimension IS NULL
             OR m.score_pct IS NULL
        ) AS unknown_dimensions,
        SUM(w.weight) AS weight_sum,
        SUM(w.weight * m.score_pct) AS weighted_sum
    FROM dq_score_weights AS w
    LEFT JOIN dq_score_dimension_metrics AS m
      ON m.dimension = w.dimension
    GROUP BY w.use_case
)
SELECT
    use_case,
    supplied_dimensions,
    unknown_dimensions,
    weight_sum,
    CASE
      WHEN supplied_dimensions <> 6
        OR unknown_dimensions > 0
        OR ABS(weight_sum - 1.0) > 0.00001
        THEN NULL
      ELSE ROUND(weighted_sum, 2)
    END AS weighted_score_pct,
    CASE
      WHEN supplied_dimensions <> 6
        OR unknown_dimensions > 0
        OR ABS(weight_sum - 1.0) > 0.00001
        THEN 'UNSCORABLE'
      ELSE 'SCORED'
    END AS score_status
FROM weighted;
~~~

Characteristics:

- Weights must sum to **1**, covering all six dimensions.
- If a dimension is missing or denominator=0 yields `score_pct=NULL`, the composite score returns **NULL/UNSCORABLE**.
- Never use `COALESCE(m.score_pct, 100)`.
- Never drop NULL dimensions and **renormalize** the remaining weights.
- Metrics should still share snapshot/cutoff and policy version before joining in production; the teaching SQL simplifies that metadata.

### 13.3. Viewing the Composite Scores

~~~sql
SELECT
    use_case,
    weight_sum,
    score_status,
    weighted_score_pct
FROM dq_score_use_case_results
ORDER BY use_case;
~~~

Expected result:

~~~text
EXPLORATORY_MONITORING  1.00000  SCORED  85.35
FINANCE_SETTLEMENT      1.00000  SCORED  87.88
~~~

### 13.4. Evaluating Hard Gates Independently of Score

~~~sql
WITH pivot AS (
    SELECT
        MAX(score_pct) FILTER (
          WHERE dimension = 'COMPLETENESS'
        ) AS completeness,
        MAX(score_pct) FILTER (
          WHERE dimension = 'VALIDITY'
        ) AS validity,
        MAX(score_pct) FILTER (
          WHERE dimension = 'ACCURACY'
        ) AS accuracy,
        MAX(score_pct) FILTER (
          WHERE dimension = 'UNIQUENESS'
        ) AS uniqueness,
        MAX(score_pct) FILTER (
          WHERE dimension = 'TIMELINESS'
        ) AS timeliness,
        MAX(evaluated) FILTER (
          WHERE dimension = 'ACCURACY'
        ) AS accuracy_compared
    FROM dq_score_dimension_metrics
),
coverage AS (
    SELECT
        ROUND(
          100.0 * p.accuracy_compared
          / NULLIF(
              (SELECT COUNT(*) FROM dq_score_manifest),0
            ),
          2
        ) AS accuracy_coverage_pct
    FROM pivot AS p
)
SELECT
    r.use_case,
    r.weighted_score_pct,
    CASE
      WHEN r.score_status <> 'SCORED'
        OR r.weighted_score_pct IS NULL
        THEN 'UNSCORABLE'

      WHEN r.use_case = 'FINANCE_SETTLEMENT'
        AND r.weighted_score_pct >= 95
        AND p.completeness >= 99
        AND p.accuracy >= 99
        AND c.accuracy_coverage_pct >= 95
        AND p.uniqueness = 100
        AND p.timeliness >= 99
        THEN 'APPROVED'

      WHEN r.use_case = 'FINANCE_SETTLEMENT'
        THEN 'BLOCKED'

      WHEN r.use_case = 'EXPLORATORY_MONITORING'
        AND r.weighted_score_pct >= 85
        AND p.completeness >= 85
        AND p.validity >= 85
        AND p.timeliness >= 75
        THEN 'PASS_WITH_WARNINGS'

      ELSE 'REVIEW'
    END AS use_case_decision
FROM dq_score_use_case_results AS r
CROSS JOIN pivot AS p
CROSS JOIN coverage AS c
ORDER BY r.use_case;
~~~

Result:

~~~text
EXPLORATORY_MONITORING | 85.35 | PASS_WITH_WARNINGS
FINANCE_SETTLEMENT     | 87.88 | BLOCKED
~~~

**Note:** The FINANCE conditions in SQL are **illustrative threshold checks**; production requires zero critical mismatches, no conflicting duplicates, exception age checks, owner approval, privacy/entitlement gates, and explicit CDE checks. In particular, 100% uniqueness does not guarantee the absence of other identity defects.

### 13.5. What If There Is No Manifest?

If the expected IDs table has not been received:

- Record-level completeness or timeliness cannot be verified.
- Never assume `COUNT(raw)>0` is sufficient.
- Mark the affected dimensions as `UNKNOWN_NO_EXPECTED_UNIVERSE`.
- If those dimensions are required, set `weighted_score_pct=NULL` and decision `HOLD/UNSCORABLE`.

An aggregate query over an empty table may return 0; **a count of 0 does not prove the expected universe is actually 0**. You must verify source manifest status before scoring.

## 14. Java 17: Stateful Weighted Scorer

The Java 17 example uses the same manifest of 10 IDs and 10 deliveries. Monetary amounts use **long integer VND** because the contract's 12-digit limit fits safely in `long`; IDs are always **String** to preserve leading zeros. Multi-currency, fractional, or larger amounts require `BigDecimal`/exact types and currency metadata.

### 14.1. Complete Java 17 Code

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class QualityScorecardExample {
    private static final Pattern AMOUNT =
        Pattern.compile("[0-9]{1,12}");

    private static final List<String> DIMENSIONS = List.of(
        "COMPLETENESS", "VALIDITY", "ACCURACY",
        "CONSISTENCY", "UNIQUENESS", "TIMELINESS"
    );

    record Expected(
        String orderId,
        long referenceAmountVnd,
        Instant deadline
    ) {}

    record Delivery(
        String deliveryId,
        String orderId,
        String rawAmount,
        String rawStatus,
        Instant arrivedAt
    ) {}

    record Validated(
        Delivery delivery,
        Long amountVnd,
        String status,
        String validity,
        Boolean consistencyPass
    ) {}

    record Metric(
        String dimension,
        long passed,
        long evaluated
    ) {
        Double pct() {
            return evaluated == 0
                ? null : 100.0 * passed / evaluated;
        }
    }

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T" + hhmm + ":00Z");
    }

    static Expected expected(String id, long vnd) {
        return new Expected(id, vnd, at("10:15"));
    }

    static Delivery delivery(
        String id, String order, String amount,
        String status, String hhmm
    ) {
        return new Delivery(
            id, order, amount, status, at(hhmm)
        );
    }

    // Mirrors PostgreSQL BTRIM for ASCII spaces in this contract.
    static String trimOuterSpaces(String raw) {
        if (raw == null) return null;
        int a = 0;
        int b = raw.length();
        while (a < b && raw.charAt(a) == ' ') a++;
        while (b > a && raw.charAt(b - 1) == ' ') b--;
        return a == b ? null : raw.substring(a, b);
    }

    static Validated validate(Delivery delivery) {
        String amountText =
            trimOuterSpaces(delivery.rawAmount());
        String status =
            trimOuterSpaces(delivery.rawStatus());
        if (status != null) {
            status = status.toUpperCase(Locale.ROOT);
        }

        if (amountText == null) {
            return new Validated(
                delivery, null, status,
                "MISSING_AMOUNT", null
            );
        }
        if (!AMOUNT.matcher(amountText).matches()) {
            return new Validated(
                delivery, null, status,
                "INVALID_AMOUNT_FORMAT", null
            );
        }
        if (status == null) {
            return new Validated(
                delivery, null, null,
                "MISSING_STATUS", null
            );
        }
        if (!status.equals("SETTLED")
            && !status.equals("CANCELLED")) {
            return new Validated(
                delivery, null, status,
                "INVALID_STATUS", null
            );
        }

        long amount = Long.parseLong(amountText);
        boolean consistent =
            (status.equals("SETTLED") && amount > 0)
            || (status.equals("CANCELLED") && amount == 0);

        return new Validated(
            delivery, amount, status,
            "VALID", consistent
        );
    }

    static Map<String, Metric> evaluate(
        List<Expected> expected,
        List<Delivery> received
    ) {
        Map<String, Expected> manifest = new HashMap<>();
        for (Expected item : expected) {
            if (item.orderId() == null
                || manifest.putIfAbsent(
                    item.orderId(), item) != null) {
                throw new IllegalArgumentException(
                    "Duplicate/missing expected order ID");
            }
        }

        Set<String> deliveryIds = new HashSet<>();
        Map<String, List<Validated>> byOrder =
            new HashMap<>();
        List<Validated> rows = new ArrayList<>();

        long validPhysical = 0;
        long consistentCompared = 0;
        long consistentPassed = 0;

        for (Delivery input : received) {
            if (input.deliveryId() == null
                || !deliveryIds.add(input.deliveryId())) {
                throw new IllegalArgumentException(
                    "Duplicate/missing physical delivery ID");
            }
            if (!manifest.containsKey(input.orderId())) {
                throw new IllegalArgumentException(
                    "Unmapped order ID: " + input.orderId());
            }

            Validated v = validate(input);
            rows.add(v);
            byOrder.computeIfAbsent(
                input.orderId(), key -> new ArrayList<>()
            ).add(v);

            if (v.validity().equals("VALID")) {
                validPhysical++;
            }
            if (v.consistencyPass() != null) {
                consistentCompared++;
                if (v.consistencyPass()) {
                    consistentPassed++;
                }
            }
        }

        long found = 0;
        long uniqueKeys = 0;
        long timely = 0;
        long accuracyCompared = 0;
        long accuracyPassed = 0;

        for (Expected item : expected) {
            List<Validated> matches = byOrder.getOrDefault(
                item.orderId(), List.of()
            );
            if (matches.isEmpty()) continue;
            found++;

            Instant firstArrival = matches.stream()
                .map(row -> row.delivery().arrivedAt())
                .min(Instant::compareTo)
                .orElseThrow();
            if (!firstArrival.isAfter(item.deadline())) {
                timely++;
            }

            if (matches.size() == 1) {
                uniqueKeys++;
                Validated only = matches.get(0);
                if (only.validity().equals("VALID")) {
                    accuracyCompared++;
                    if (only.amountVnd()
                        == item.referenceAmountVnd()) {
                        accuracyPassed++;
                    }
                }
            }
        }

        Map<String, Metric> metrics = new LinkedHashMap<>();
        metrics.put("COMPLETENESS", new Metric(
            "COMPLETENESS", found, manifest.size()));
        metrics.put("VALIDITY", new Metric(
            "VALIDITY", validPhysical, rows.size()));
        metrics.put("ACCURACY", new Metric(
            "ACCURACY", accuracyPassed, accuracyCompared));
        metrics.put("CONSISTENCY", new Metric(
            "CONSISTENCY",
            consistentPassed, consistentCompared));
        metrics.put("UNIQUENESS", new Metric(
            "UNIQUENESS", uniqueKeys, found));
        metrics.put("TIMELINESS", new Metric(
            "TIMELINESS", timely, manifest.size()));
        return metrics;
    }

    static Double weightedScore(
        Map<String, Metric> metrics,
        Map<String, Double> weights
    ) {
        if (!weights.keySet().equals(
            new HashSet<>(DIMENSIONS))) {
            return null;
        }

        double totalWeights = 0;
        double score = 0;
        for (String dimension : DIMENSIONS) {
            Metric m = metrics.get(dimension);
            Double w = weights.get(dimension);
            if (m == null || m.pct() == null
                || w == null || !Double.isFinite(w)
                || w < 0 || w > 1) {
                return null;
            }
            totalWeights += w;
            score += w * m.pct();
        }
        if (Math.abs(totalWeights - 1.0) > 1e-9) {
            return null;
        }
        return score;
    }

    static Map<String, Double> weights(
        double c, double v, double a,
        double k, double u, double t
    ) {
        Map<String, Double> result = new LinkedHashMap<>();
        result.put("COMPLETENESS", c);
        result.put("VALIDITY", v);
        result.put("ACCURACY", a);
        result.put("CONSISTENCY", k);
        result.put("UNIQUENESS", u);
        result.put("TIMELINESS", t);
        return result;
    }

    static String decide(
        String useCase, Double score,
        Map<String, Metric> metrics,
        double accuracyCoveragePct
    ) {
        if (score == null) return "UNSCORABLE";
        double c = metrics.get("COMPLETENESS").pct();
        double v = metrics.get("VALIDITY").pct();
        double a = metrics.get("ACCURACY").pct();
        double u = metrics.get("UNIQUENESS").pct();
        double t = metrics.get("TIMELINESS").pct();

        if (useCase.equals("FINANCE_SETTLEMENT")) {
            boolean gates = score >= 95.0
                && c >= 99.0
                && a >= 99.0
                && accuracyCoveragePct >= 95.0
                && u == 100.0
                && t >= 99.0;
            return gates ? "APPROVED" : "BLOCKED";
        }
        if (useCase.equals("EXPLORATORY_MONITORING")) {
            boolean gates = score >= 85.0
                && c >= 85.0
                && v >= 85.0
                && t >= 75.0;
            return gates
                ? "PASS_WITH_WARNINGS" : "REVIEW";
        }
        return "UNKNOWN_USE_CASE";
    }

    public static void main(String[] args) {
        List<Expected> expected = List.of(
            expected("O01",100000),
            expected("O02",250000),
            expected("O03",300000),
            expected("O04",400000),
            expected("O05",100000),
            expected("O06",600000),
            expected("O07",700000),
            expected("O08",800000),
            expected("O09",900000),
            expected("O10",1000000)
        );

        List<Delivery> raw = List.of(
            delivery("D01","O01","100000",
                "SETTLED","10:01"),
            delivery("D02","O02","250000",
                "SETTLED","10:02"),
            delivery("D03","O03","300000",
                "SETTLED","10:03"),
            delivery("D04","O03","300000",
                "SETTLED","10:04"),
            delivery("D05","O04","oops",
                "SETTLED","10:05"),
            delivery("D06","O05","100000",
                "CANCELLED","10:06"),
            delivery("D07","O06","999000",
                "SETTLED","10:07"),
            delivery("D08","O07","700000",
                "SETTLED","10:08"),
            delivery("D09","O08","800000",
                "SETTLED","10:09"),
            delivery("D10","O09","900000",
                "SETTLED","10:21")
        );

        Map<String, Metric> metrics = evaluate(expected, raw);
        for (String dimension : DIMENSIONS) {
            Metric m = metrics.get(dimension);
            System.out.printf(
                Locale.ROOT,
                "%s %d/%d => %.4f%%%n",
                dimension, m.passed(), m.evaluated(),
                m.pct()
            );
        }

        Map<String, Double> finance = weights(
            .20,.15,.30,.15,.15,.05
        );
        Map<String, Double> exploratory = weights(
            .20,.10,.10,.10,.10,.40
        );

        double coverage = 100.0
            * metrics.get("ACCURACY").evaluated()
            / expected.size();

        for (var policy : Map.of(
            "FINANCE_SETTLEMENT", finance,
            "EXPLORATORY_MONITORING", exploratory
        ).entrySet()) {
            Double score = weightedScore(
                metrics, policy.getValue());
            String decision = decide(
                policy.getKey(), score, metrics, coverage
            );
            System.out.printf(
                Locale.ROOT,
                "%s score=%s decision=%s"
                  + " accuracy_coverage=%.2f%%%n",
                policy.getKey(),
                score == null ? "UNSCORABLE"
                    : String.format(
                        Locale.ROOT, "%.2f", score),
                decision, coverage
            );
        }
    }
}
~~~

### 14.2. Expected Output

~~~text
COMPLETENESS 9/10 => 90.0000%
VALIDITY 9/10 => 90.0000%
ACCURACY 6/7 => 85.7143%
CONSISTENCY 8/9 => 88.8889%
UNIQUENESS 8/9 => 88.8889%
TIMELINESS 8/10 => 80.0000%

EXPLORATORY_MONITORING score=85.35
  decision=PASS_WITH_WARNINGS accuracy_coverage=70.00%
FINANCE_SETTLEMENT score=87.88
  decision=BLOCKED accuracy_coverage=70.00%
~~~

The iteration order of the two use-case lines from `Map.of` is not guaranteed. The percentages and decisions must match the SQL output.

### 14.3. Why This Implementation Preserves Semantics

- **Long VND** is used for exact equality comparisons under the integer contract; never compare monetary amounts with `double`.
- **String ID** preserves business keys; never cast to integer or synthesize keys for missing IDs.
- `raw` and `validated` are separate layers, enabling full traceability to D05.
- Completeness and timeliness are evaluated against the **manifest**, so O10 does not disappear.
- Uniqueness counts by **logical key**, without silently dropping D04.
- Accuracy only compares **single-delivery valid keys**, never picking an arbitrary value from a duplicate group.
- Consistency returns **null/UNKNOWN** when data is insufficient, never defaulting to PASS.
- Composite score returns **null** when a dimension is missing, weights are invalid, or denominator is 0.
- Hard gates live **outside `weightedScore`**.

### 14.4. Limitations to Address in Production

- The Java example runs on an in-memory snapshot without CDC, backfill, transaction concurrency, immutable source manifests, or correction versions.
- Reference data is assumed authoritative; real systems must verify coverage, effective times, and source authority.
- Hard gates in Java are academic threshold examples; they do not yet cover all CDEs and exception reasons.
- It does not distinguish impact across sources/tenants/segments or assign ownership.
- There is no security, privacy, or entitlement audit.
- It does not verify consumer authorization to use the dataset; permission is a **gate independent of quality score**.
- Multi-currency or decimal amounts require explicit decimal types, rounding policies, conversion, and separate reconciliation.
- For millions of rows, compute metrics in the database/engine and pass trusted, versioned contract outputs to Java.

## 15. Designing a Scorecard That Users Understand and Act On

A dashboard can present:

### 15.1. Use-Case-Specific Header

~~~text
Data product: ORDER_PORTAL / SETTLEMENT_EVENTS
Purpose: FINANCE_SETTLEMENT
Snapshot: 2026-12-09 (FINAL, cutoff=11:00 UTC)
Metric contract: v1
Policy: finance-v1
Expected orders: 10
Delivered physical messages: 10
Distinct received orders: 9

Weighted score: 87.88 / 100
Decision: BLOCKED
Main blockers:
  - 1 expected order missing
  - 1 order with duplicate deliveries
  - 1 amount reference mismatch
  - accuracy evidence coverage only 70%
  - late expected order
~~~

**Never display only `87.88` in a neutral or green color**; always show the decision, blocking conditions, and drill-down by dimension, reason code, source, and record.

### 15.2. Detail Table With Denominators and Coverage

| Dimension | Passed / Evaluated | Score | Applicable Policy | Investigation |
|---|---:|---:|---|---|
| Completeness | 9/10 | 90.00 | Finance ≥99 | O10 missing |
| Validity | 9/10 | 90.00 | Format/domain | D05 invalid |
| Accuracy | 6/7 | 85.71 | Finance ≥99 + coverage ≥95 | O06 mismatch; 7/10 evidence |
| Consistency | 8/9 | 88.89 | Amount–status rule | D06 fail |
| Uniqueness | 8/9 | 88.89 | Finance =100 | O03 duplicate |
| Timeliness | 8/10 | 80.00 | Finance ≥99 | O09 late, O10 overdue |

When reporting over time, show **trend bands** and per-period sample sizes; a 2/2 rate must not be presented with the same confidence as 20 million / 20 million.

### 15.3. Separating Score, Data Coverage, and Confidence

Three information layers:

1. **Performance:** Among evaluated eligible objects, how many passed?
2. **Coverage:** How many expected rows/fields/relations were actually verified?
3. **Confidence/evidence:** Is the evidence independent, current, and reliable? Are sample sizes small, sources missing, or policies changed?

Coverage is a computable number; **confidence is not necessarily a percentage derived directly from coverage**. Do not invent "confidence=70%" just because accuracy evidence coverage=70% without a verified quantitative model.

### 15.4. Alerting When Composite Score Rises While Critical Quality Drops

Suppose a team fixes optional formatting errors, raising validity from 90 to 99, while critical ledger amount discrepancies increase. The weighted score may rise, yet the accuracy hard gate still triggers **BLOCK**.

The dashboard should surface:

- `critical_failures_count` and unresolved status.
- `policy_gates_failed`.
- `score_delta_by_dimension` and weighted contribution.
- Evidence coverage and rule versions.
- Actual count of affected IDs, customers, or orders.
- Exception remediation deadlines and owners.

Blocking conditions can never be replaced by a weighted average.

## 16. SLI/SLO, Error Budgets, and Setting Thresholds

### 16.1. SLI Is the Measurement, SLO Is the Target

- **SLI (Service Level Indicator):** For example, 9/10 expected orders delivered, 8/10 on time.
- **SLO (Service Level Objective):** For example, ≥99.5% expected orders on time over a matured month.
- **Error budget:** The permissible shortfall based on the target and population.

If the timely coverage SLO is \(99.5\%\) across 100,000 finalized expected IDs, the proportional budget is:

\[
B=(1-0.995)\times100000=\mathbf{500\ IDs}.
\]

This is a **proportional target budget**, not a license to ignore a critical failure. Hard gates on monetary amounts, compliance, or access control can be **zero tolerance** regardless of remaining budget.

### 16.2. Do Not Calibrate SLOs From Academic Datasets

In the 10-order example, one missing and one late order yield **8/10 = 80%** on-time, which swings sharply with a single ID. Do not use a one-day sample of n=10 to calibrate production SLOs.

When setting targets:

1. Examine multi-period history, event-time windows, and cohort maturity.
2. Separate source outages, late events, schema drift, replays, and confirmed wrong values.
3. Assess consumer impact and regulatory/financial constraints.
4. Choose targets with explicit owners and evaluation windows.
5. Backtest false positives and the cost of false blocks.
6. Define escalation paths when hard gates fail.
7. Version policies and support rollback/recovery.

### 16.3. Alerting Metrics Should Include UNKNOWN

| Metric | Why It Is Needed |
|---|---|
| `dq_score_by_dimension` | Prevent composite score from masking weak dimensions |
| `dq_weighted_score_by_use_case` | Match consumer decisions |
| `dq_hard_gate_fail_count` | Track blocking conditions |
| `dq_unknown_metric_count` | Track unevaluated rules/metrics |
| `dq_evidence_coverage_pct` | Track proportion with verified evidence |
| `dq_expected_manifest_coverage` | Avoid dropping unarrived records |
| `dq_duplicate_keys_count` | Catch logical business-grain violations |
| `dq_accuracy_mismatch_count` | Track discrepancies against source of truth |
| `dq_late_expected_ids` | Track timeliness/late deliveries |
| `dq_quarantine_age_p95` | Track age of records awaiting remediation |
| `dq_policy_version_changes` | Track changes in scoring logic |
| `dq_snapshot_restatement_count` | Track historical correction frequency |

Never put customer IDs or order IDs in global metric labels—that causes massive cardinality and data exposure risks. Keep granular drill-downs in an access-controlled audit store.

## 17. Designing Evaluations That Are Reproducible Over Time

### 17.1. Scorecards Must Be Pinned to Snapshots and Versions

Each result record should attach:

~~~text
data_product
source_system / tenant / domain
business_date
source_manifest_snapshot_id
data_snapshot_id
expected_population_definition
rule_set_version
metric_definition_version
use_case_policy_version
reference_snapshot_id
evaluation_cutoff
evaluated_at
published_at
evidence_coverage
dimension_scores
hard_gate_results
use_case_decision
correction_version
owner
~~~

Given identical raw data, expected universe, reference, and all versions, re-running must produce **the exact same numerators, denominators, scores, and decisions**.

### 17.2. Late Arrivals and Corrections

Suppose O10 arrives after the 11:00 finalized scorecard. There are two questions:

- **As-was-known at 11:00:** At cutoff, 9/10 orders were present and O10 was missing.
- **Restated after delivery:** Now all 10 IDs are present, so completeness on the restated snapshot may increase, yet O10 was past deadline and **timeliness does not retroactively become PASS**.

Never overwrite old scorecards without preserving history. When fixing O06's amount against the reference and resolving O03's duplicate:

1. Preserve raw data and prior decisions.
2. Record the correction event, source, and effective time.
3. Recompute the affected dimensions accurately.
4. Store a new version, delta details, and downstream impact.
5. Never use the "greener" restated scorecard as proof that the original source had no error.

### 17.3. Comparing Two Periods Requires the Same Policy

If Finance uses a 30% accuracy weight in November and changes it to 50% in December, a score shift may be caused by **policy**, not data quality. You should:

- Report scores under the **policy version in effect at the time**.
- For consistent trend analysis, **re-score history** under the same new policy, labeled as restated.
- Separate variance caused by data changes from variance caused by rule/weight changes.
- Never splice raw scores from different policies into one unannotated trend line.

### 17.4. Scorecard Results and Data Usage Rights

A high scorecard does not override access control, consent, retention, or publication regulations. **Data quality** and **data governance/privacy** are separate gates. An accurate and complete dataset may still be prohibited for a given purpose.

## 18. Pitfalls That Make Scores Misleading and Preventive Measures

| Pitfall | Consequence | Appropriate Practice |
|---|---|---|
| Counting received rows instead of expected | O10 vanishes; falsely high completeness | Manifest and source reconciliation |
| Counting physical deliveries as logical orders | O03 duplicate inflates coverage | Count DISTINCT expected IDs; keep duplicate metric |
| Using `COUNT(column)` as denominator | Silently excludes NULLs from denominator | Define population; use `COUNT(*)` where appropriate |
| Failing to distinguish UNKNOWN from PASS | Missing evidence turns into "passing" data | Three-valued status and evidence coverage |
| Comparing amount against the tested source itself | Fake 100% accuracy | Independent authoritative reference |
| Dropping invalid rows from accuracy without reporting coverage | Accuracy looks great on a few comparable rows | Evaluated count + expected coverage |
| Scoring financial quality using format validity rate | Valid format but wrong monetary amounts | Separate accuracy/reconciliation checks |
| Using `SELECT DISTINCT` to handle duplicates | Hides replays/conflicts | Audited uniqueness and idempotency checks |
| Unweighted average of six rates | Implicitly chooses 1/6 weights with no owner | Approved policy and explicit weights |
| Letting weighted score override hard gates | Critical failures masked by average | Gate-first decision |
| Weights do not sum to 1 | Out-of-scale score | Validate weight sum |
| Auto-reallocating weight of a NULL dimension | Score loses consistent meaning | UNSCORABLE / versioned applicability |
| Comparing composite scores across use cases | Different purposes use different weights | Compare within policy or explain differences |
| Publishing only 87.88 | Users assume settlement is approved | Display BLOCKED and reasons |
| Small sample size with green dashboard | Overconfident conclusions | Counts, coverage, confidence notes |
| Changing thresholds during an open incident | Hides defects instead of fixing them | Change approval and historical backtesting |
| Confusing delivery timeliness with usable-on-time | On-time but invalid rows "pass" | Multi-dimensional intersection metric by goal |
| Marking unmatured data as late | False alarms | Watermarks, cutoffs, and finality |
| Late corrections overwriting old scores silently | Loss of decision history | As-was-known and restated versions |
| No breakdown by source/tenant | A broken source is hidden by the average | Segmented drill-downs |
| Summing rule failures as record failures | Multi-error records get double-counted | Clear grain and separate metrics |
| Calling a high score legal certification | Misuse outside authorized scope | Separate permission, legal, and governance gates |

## 19. Runbook When Scorecard Drops or Spikes Unexpectedly

1. **Identify use case and decision:** What decision does the data serve, and did any hard gate fail? Do not react solely to the composite number.
2. **Check versions:** Did source schema, metric definitions, rule sets, weights, policy version, or snapshot/cutoff change?
3. **Check the manifest:** Are expected IDs and windows complete and matured, and are any sources missing?
4. **Classify root causes:** Missing, invalid, accuracy mismatch, conflict, duplicate, late, or rule evaluation error.
5. **Verify denominators:** Are raw deliveries, distinct keys, expected IDs, comparable records, and UNKNOWN counts consistent?
6. **Verify evidence:** Source of truth, supporting documents, event IDs, reference version, matching aliases, and actual business events.
7. **Prioritize by CDE/impact:** Monetary amounts, customer identity, compliance, access permissions, or display labels?
8. **Make the publication decision:** BLOCK/HOLD, publish with warnings, or allow non-authoritative analytical use per policy.
9. **Fix upstream or rules with approval:** Never impute amounts, delete outliers, add `DISTINCT`, or drop rules just to raise the score.
10. **Replay idempotently:** Avoid creating new duplicates; record correction events and affected IDs.
11. **Re-reconcile:** Across all six dimensions, same manifest and sources; verify historical snapshots and downstream KPIs.
12. **Record audit and review alert quality:** Owner, incident ID, root cause, fix version, affected object count, and time to recover.

### 19.1. Sample Exception Record

~~~text
rule_id: DQ-ACCURACY-AMOUNT-001
rule_version: v1
data_product: ORDER_PORTAL
business_date: 2026-12-09
use_case: FINANCE_SETTLEMENT
order_id: O06
delivery_id: D07
observed_amount_vnd: 999000
authoritative_amount_vnd: 600000
difference_vnd: 399000
rule_state: FAIL
dimension: ACCURACY
criticality: HIGH
publication_decision: BLOCKED
source_manifest_snapshot: demo-2026-12-09
evaluation_cutoff: 2026-12-09T11:00:00Z
investigation_owner: Settlement Data Owner
remediation: AWAIT_SOURCE_RECONCILIATION
~~~

In production, sensitive person/order details must be stored in an access-controlled system, never exposed in public metric labels.

### 19.2. Mapping Actions to Each Dimension

| Dimension | Common Investigation Actions |
|---|---|
| Completeness | Check manifest, missing partitions, retries, upstream outages, source cutoffs |
| Validity | Fix parser/schema contract; never coerce invalid data silently |
| Accuracy | Reconcile with authoritative source, inspect versions/documents, apply audited fixes |
| Consistency | Review cross-field rules, status mappings, and grain |
| Uniqueness | Distinguish replays from conflicts, enforce idempotent upserts and dedup keys |
| Timeliness | Measure stage latencies, queues, watermarks, backfills, and overdue items |
| UNKNOWN evidence | Restore reference/manifest, check source permissions and freshness |

## 20. Practice Exercises With Solutions

### Exercise A — Completeness and Uniqueness Differ

A source expects 10 IDs. There are 10 deliveries, but O03 appears twice and O10 does not appear.

**Question:** What are completeness, the number of distinct IDs, and uniqueness on observed logical keys?

**Answer:** There are **9 distinct IDs**, so completeness = **9/10 = 90%**. Among the 9 observed keys, 8 appear exactly once, so uniqueness = **8/9 ≈ 88.89%**. Counting deliveries=10 does not make completeness 100%.

### Exercise B — Does Accuracy Require Evidence?

Out of 10 expected IDs, only 7 IDs have exactly one valid payload and a trusted reference. Six amounts match, and one differs.

**Question:** What are the accuracy pass rate and evidence coverage?

**Answer:** Accuracy = **6/7 ≈ 85.71%**; evidence coverage over expected = **7/10 = 70%**. Never interpret accuracy as a metric verified across all 10 orders.

### Exercise C — Consistency UNKNOWN Is Not FAIL

One delivery has `amount_raw="oops"` and `status=SETTLED`. Another delivery has amount 100000 and status CANCELLED.

**Question:** What are the outcomes of the status–amount relationship rule for these two deliveries?

**Answer:** The first delivery is **UNKNOWN** for the cross-field rule because the amount cannot be parsed, while simultaneously **FAILing validity**. The second delivery **FAILs consistency** because a positive amount contradicts CANCELLED status under the example contract. Never assign UNKNOWN as PASS.

### Exercise D — Weighted Finance Scoring

Use six scores: C=90, V=90, A=85.7143, K=88.8889, U=88.8889, T=80. Finance weights: 20%, 15%, 30%, 15%, 15%, 5%.

**Solution:** \(S_F\approx\mathbf{87.88}/100\). However, **decision=BLOCKED** because it misses the 95 composite target, accuracy/uniqueness/completeness thresholds, and 70% accuracy coverage is below 95%. Never use the score to authorize settlement.

### Exercise E — Weighted Exploratory Scoring

Weights: 20%, 10%, 10%, 10%, 10%, 40% for C, V, A, K, U, T.

**Solution:** \(S_E\approx\mathbf{85.35}/100\). Under illustrative thresholds score≥85, completeness≥85, validity≥85, timeliness≥75, the outcome is **PASS_WITH_WARNINGS** for **non-authoritative internal monitoring**, not for settling money or modifying orders.

### Exercise F — UNKNOWN Accuracy

A pipeline loses read access to the reference system, so accuracy cannot be evaluated; the other five dimensions score 99%.

**Question:** Can we compute a composite score by dropping accuracy and normalizing the remaining weights?

**Answer:** **No.** Accuracy is required by Finance policy, resulting in `UNSCORABLE/HOLD`. If another policy permits dropping a genuinely `NOT_APPLICABLE` dimension, it must be versioned and never compared directly against a full six-dimension score.

### Exercise G — Metric With Denominator=0

No finalized manifest exists for the new period. The query returns `COUNT(*)=0`.

**Question:** Is completeness 100%, 0%, or UNKNOWN?

**Answer:** **UNKNOWN_NO_EXPECTED_UNIVERSE** in this case. Without a trusted expected universe, you cannot prove 0 IDs were expected. Check manifest source, heartbeats, and cutoff before scoring.

### Exercise H — Arriving On Time Does Not Mean Usable

O04 arrives at 10:05 (before the 10:15 deadline), but `amount_raw="oops"`.

**Question:** Can O04's timeliness and validity differ simultaneously?

**Answer:** Yes. O04 is **on time for delivery**, yet **FAILs validity**. If the SLO is "usable orders published on time," evaluate the intersection of validity/accuracy/uniqueness/timeliness rather than first arrival alone.

### Exercise I — Weights Change While Data Stays Unchanged

On Dec 1, Finance increases accuracy weight from 30% to 50% and lowers other weights, while data and rules remain unchanged.

**Question:** Can the before/after score differ, and how should trends be reported?

**Answer:** Yes, **purely due to policy**. Record the policy version. To compare data quality over time, replay history using a single consistent set of weights/rules labeled as restated; never splice two differently defined scores into one unannotated trend line.

### Exercise J — Does Error Budget Permit Monetary Errors?

With a timely delivery SLO of 99.5% over 100,000 IDs, what is the proportional budget? Can remaining budget be used to accept one critical settlement monetary error?

**Answer:** The proportional budget is **500 IDs** missing the timeliness SLO. **No:** accuracy and financial control hard gates are independent and may require zero unresolved critical errors.

### Exercise K — Score Rises Because the Denominator Shrinks

After a parser bug, 20% of payloads cannot be evaluated. Validity score on the remaining 80% rises from 90 to 99, while coverage drops.

**Question:** Can we claim quality improved?

**Answer:** **Insufficient basis.** Inspect validity pass on the evaluable set, evidence/coverage against expected, `ERROR_EVALUATING` counts, and missing source segments. The score increase may be **survivorship bias** from excluding difficult rows.

### Exercise L — Picking Metrics to Diagnose Root Cause

In a new period, completeness is 90% while timeliness is 80%, revealing O09 late and O10 missing.

**Question:** Which metrics and traces distinguish the two causes?

**Answer:** Manifest expected IDs, per-ID first delivery timestamp, deadline, cutoff, `LATE` and `MISSING_OVERDUE` states, per-stage latencies, source logs, and source batch watermarks. A single composite score cannot tell you whether to fix queue lag or recover lost records.

## 21. Golden Tests and Pre-Production Checklist

### 21.1. Golden Tests

| Test | Input | Expected Result |
|---|---|---|
| Expected vs received | 10 expected, 9 IDs received | Completeness=9/10 |
| Duplicate physical | O03 has two deliveries | Uniqueness 8/9; completeness unchanged |
| Invalid amount | D05 "oops" | Validity FAIL; consistency UNKNOWN |
| Contradictory status | D06 CANCELLED amount=100000 | Consistency FAIL |
| Authoritative mismatch | O06 999000 vs ref 600000 | Accuracy FAIL, delta 399000 |
| Missing evidence | O03 duplicate, O04 invalid, O10 missing | Accuracy comparable 7/10 |
| Timely delivery | O01–O08 on time | Timeliness 8/10 |
| Late ID | O09 first at 10:21 | Misses 10:15 deadline |
| Missing due | O10 never arrives | Timeliness fail after cutoff |
| Zero denominator | Metric has no population | UNKNOWN, not score=100 |
| Incomplete dimension set | Missing accuracy metric | Composite score UNSCORABLE |
| Incorrect weights | Sum 0.95 or 1.05 | UNSCORABLE |
| Hard gate | Weighted 87.88 with duplicate | Finance BLOCKED |
| Different use-case policy | Finance vs Exploratory | 87.88 vs 85.35; different decisions |
| Currency exactness | Integer VND amounts | Never use double for amount comparison |
| Reference mapping | Source order ID missing from manifest | Report unmatched/reference issue |
| Re-run same snapshot | Same raw/manifest/versions | Same numerator/denominator/decision |
| Late arrival | O10 arrives after 11:00 | Audited restatement |
| Rule version changes | Different weights/rules | Never compare trends directly |
| Partial evaluation | Parser/reference outage | Separate UNKNOWN/ERROR_EVALUATING |

### 21.2. Checklist

- [ ] Defined **data product, consumer/use case, and supported decision**.
- [ ] Maintained a list of **CDEs, severity, owners, and evidence sources**.
- [ ] Every rule specifies **grain, population, numerator, denominator, cutoff, status, version**.
- [ ] Expected manifest or expected universe exists so unarrived records are not lost.
- [ ] Separated **physical deliveries, distinct logical IDs, comparable IDs**, and expected IDs.
- [ ] NULL/invalid/unknown data is reported explicitly, never defaulted to PASS.
- [ ] Accuracy uses an **independent authoritative reference**, with coverage reported.
- [ ] Consistency checks business relationships without replacing validity or accuracy.
- [ ] Uniqueness has a replay/conflict policy and never uses DISTINCT to hide errors.
- [ ] Timeliness uses **deadlines and cohort maturity**, not just arrived IDs.
- [ ] Defined states for **NOT_APPLICABLE, PENDING, ERROR_EVALUATING**.
- [ ] Dimension scores are 0–100 rates accompanied by **sample counts** and status.
- [ ] Use-case weights are **non-negative, sum to 1**, and have owner/approval/version.
- [ ] Never drop NULL dimensions and silently renormalize without policy.
- [ ] Hard gates and permission/governance gates are **independent** of weighted score.
- [ ] Dashboard displays **score, gate result, reasons, evidence coverage, and owner**.
- [ ] Trends segmented by source, tenant, period, segment, and consistent policy version.
- [ ] Supports **restated historical scoring** when policies change.
- [ ] SLI/SLO and error budgets separated from zero-tolerance critical rules.
- [ ] Incident runbook, quarantine/correction, audit, and idempotent replay in place.
- [ ] SQL and Java covered by golden tests for all denominators, states, and thresholds.
- [ ] Reports never claim "data quality passed" solely due to a high composite score.
- [ ] Simultaneously monitors **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## Key Takeaways

- **A good scorecard measures each dimension with exact denominators and evidence.** The same order set yields completeness 9/10, validity 9/10, accuracy 6/7, consistency 8/9, uniqueness 8/9, and timeliness 8/10.
- **Composite scores are outputs of use-case policies.** For example, Finance ≈87.88 and Exploratory ≈85.35 on the same data; never compare them on a generic leaderboard.
- **Hard gates outweigh weighted averages** for high-impact CDEs. A high score cannot erase duplicate keys, financial mismatches, missing expected orders, or data entitlement violations.
- **UNKNOWN is not PASS.** Coverage, manifests, sources of truth, and denominator=0 must be reported separately; unverified data never defaults to 100%.
- PostgreSQL and Java 17 can compute scores, but operating DATA_QUALITY requires **versioned policies, lineage, SLOs, monitoring, corrections, audits, usage permissions, and control across all six quality dimensions**.
