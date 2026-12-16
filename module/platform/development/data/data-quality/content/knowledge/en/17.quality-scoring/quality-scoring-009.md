# Score Sensitivity Analysis to Thresholds and Weights

## Learning Objectives

After this lesson, you can:

1. Distinguish **dimension quality scores**, **weighted composite scores**, **passing thresholds**, **warning thresholds**, and **hard gates**.
2. Analyze **weight sensitivity** using the exact formula when transferring weight between two dimensions, rather than changing weights arbitrarily to make a score look better.
3. Analyze **threshold sensitivity**, measure the distance to a threshold (*margin*), and recognize that a decision can flip abruptly even when the data does not change.
4. Understand the impact of **numerators, denominators, missing data, small-sample groups, reference sources, coverage**, and rule versions on score stability.
5. Perform one-at-a-time **what-if analysis**, weight–threshold matrices, and joint-change scenarios, while separating **policy** changes from **actual data** changes.
6. Use **PostgreSQL** to create a dataset, compute the six quality dimensions, simulate multiple weights/thresholds, and apply hard gates on **unrounded scores**.
7. Write **Java 17** code to verify the six metrics, weight sum, thresholds, unscorable states, and boundary cases with `BigDecimal`.
8. Design **decision robustness** metrics, golden tests, dashboards, SLOs, and a policy-change approval process.
9. Never let a score mask risks across the six dimensions of the **DATA_QUALITY** module: completeness, validity, accuracy, consistency, uniqueness, and timeliness.

## 1. Why Is Score Sensitivity Analysis an Important Skill?

In the **DATA_QUALITY** module, learners not only check formatting, but also measure and monitor **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, detect anomalies, reconcile sources, and remediate pipelines.

A scorecard can be mathematically correct yet still **lead to unstable decisions**:

- Changing the timeliness weight from 40% to 30% can push the exact same data over the threshold.
- Changing the passing threshold from 85.00 to 85.35 can turn a PASS status into REVIEW without changing a single record.
- Accuracy has 6/7 matching records; just one record changing status can jump the metric by **14.29 percentage points**.
- A metric is displayed as **85.35**, while the true score is only **85.349206…**, so comparing against a threshold of 85.35 must return **FAIL**, not PASS.
- A system lacking a reference source sets accuracy=100%, artificially inflating the score.
- A weighted score reaches 96/100 yet still has **an incorrect statutory code**; a hard gate may require blocking immediately.

**Sensitivity analysis** answers: "If we vary the assumptions that are allowed to vary, how much will the score and decision change? What makes the conclusion prone to flipping?"

> A good scorecard must answer **what the score is**, **why**, **which records it is based on**, **which use case it passes for**, and **how robust the conclusion is under the underlying assumptions**.

### 1.1. Two Objectives That Must Be Kept Separate

1. **Measuring policy sensitivity:** hold the data and dimension scores fixed, and vary **weights/thresholds/gates** across approved options.
2. **Measuring data sensitivity:** hold the policy fixed, and vary **rule outcomes/coverage/record counts** according to a valid improvement or data-missingness scenario.

Do not interpret a score change caused by **policy** as a data quality improvement. Do not modify a policy solely to clear an alert.

### 1.2. Sensitivity Analysis Is Not Automatic Score Optimization

Wrong objective:

~~~text
Try all kinds of weights + thresholds
→ pick the set that passes the most datasets
→ call that a quality improvement.
~~~

Right objective:

~~~text
Fix risk constraints, hard gates, and evidence requirements
→ design a set of explainable scenarios
→ compute reproducible score/decision changes
→ discuss trade-offs with the data owner and consumer
→ approve a versioned policy
→ only then use it officially.
~~~

If you "optimize" a score by setting the accuracy weight for settlement data to 0, the system may report nicer numbers, but the business risk **does not disappear**.

## 2. Glossary of Quantities to Distinguish

| Term | Meaning | What to Store? |
|---|---|---|
| **Dimension score** `s_d` | PASS rate within the eligible set for dimension d, on a 0–100 scale | Numerator, denominator, coverage, rule version |
| **Weight** `w_d` | Contribution of dimension d to the composite score for a use case | Non-negative, sums to 1, policy version |
| **Weighted score** `S` | Weighted sum of the dimension scores | **Unrounded** value and display value |
| **Score threshold** `τ_S` | Minimum composite score required to satisfy a condition | Value, operator `>=` or `>` |
| **Dimension floor** `τ_d` | Minimum threshold specific to a dimension | Can be a gate or a warning |
| **Evidence coverage** | Share of the population with sufficient evidence to be evaluated | Expected denominator and evaluable count |
| **Hard gate** | Mandatory condition; failure blocks publication even if weighted score is high | Rule ID, severity, owner, reason |
| **Margin** | Unrounded score minus threshold | Signed value and score units |
| **Policy scenario** | Simulated set of weights/thresholds/gates | Scenario ID, approval source |
| **Decision flip** | Decision differs from the reference policy | Which scenario, what changed, root cause |
| **Robustness** | Stability of the conclusion across valid assumption ranges | Variation range, scenario count, status |
| **Unscorable** | Cannot be scored due to missing evidence/denominator/rule | Never default to 0 or 100 |

### 2.1. Three Non-Equivalent Comparisons

- `score >= threshold`: a threshold on the **composite score**.
- `accuracy >= accuracy_floor`: a dedicated threshold on **a single dimension**.
- `critical_mismatch_count = 0`: a **hard gate on critical errors**, independent of average rates.

For monetary settlement systems, all three may need to pass **simultaneously**. A misplaced `OR` could authorize publication because the composite score is high even though a severe error remains.

## 3. Mathematical Representation of a Scorecard

Assume the set of dimensions:

\[
D=\{C,V,A,K,U,T\},
\]

where C = Completeness, V = Validity, A = Accuracy, K = Consistency, U = Uniqueness, and T = Timeliness. They are expressed in **percentage points on a 0–100 scale**.

For each dimension d:

\[
s_d=100\frac{p_d}{n_d},\qquad n_d>0,
\]

where `p_d` is the number of PASS evaluations and `n_d` is the number of objects **evaluable under the contract**. **UNKNOWN** must be stored if `n_d=0` or the mandatory expected universe is missing.

For use case u:

\[
S_u(\mathbf w,\mathbf s)=\sum_{d\in D}w_{u,d}s_d,
\]

and:

\[
w_{u,d}\ge0,\qquad \sum_{d\in D}w_{u,d}=1.
\]

### 3.1. The Composite Score Is Linear When Data Is Fixed

When no dimension is UNKNOWN and data is fixed, the weighted score is linear in the weights. For example, transferring a weight amount `δ` from dimension j to dimension i:

\[
w_i'=w_i+\delta,\qquad
w_j'=w_j-\delta.
\]

Holding the other dimensions constant with `0≤δ≤w_j`:

\[
\boxed{\Delta S=\delta(s_i-s_j)}.
\]

This is the central formula of **weight sensitivity analysis**. You cannot increase one weight without decreasing another if the weights must sum to 1. Therefore, saying "the derivative of S with respect to w_i equals s_i" while forgetting the sum-to-1 constraint can lead to misinterpretation.

### 3.2. What If a Dimension Score Changes?

Holding weights fixed and changing only dimension k by `Δs_k`:

\[
\boxed{\Delta S=w_k\Delta s_k}.
\]

If accuracy increases by 5 percentage points and the accuracy weight is 30%, the composite score increases by **1.5 points** — *only when the other dimensions truly remain unchanged*.

In real data, fixing one row can simultaneously change **validity, accuracy, consistency, uniqueness, timeliness**, and their denominators, so the single-dimension formula is only a **local/simulated analysis** and does not replace re-running from raw data.

### 3.3. The Decision Function Is Discontinuous

A policy may define:

\[
\operatorname{Decision}=
\begin{cases}
\mathrm{UNSCORABLE}, &\text{missing mandatory evidence},\\
\mathrm{HOLD},&\text{fails an evidence hard gate},\\
\mathrm{PASS\_WITH\_WARNINGS},&
S\ge\tau_S\land C\ge\tau_C\land V\ge\tau_V
\land T\ge\tau_T,\\
\mathrm{REVIEW},&\text{otherwise}.
\end{cases}
\]

A tiny score fluctuation near `τ_S` can **completely flip** the decision, even though the score itself is a continuous function. That is why we must track **margin**, not only PASS counts.

## 4. Hands-On Input: 10 Expected Orders, 10 Deliveries

To compare weights and thresholds meaningfully, we use **an immutable dataset** across policy scenarios. The scope is a sample order source, date **2026-12-09**, currency unit **integer VND**, deadline **10:15 UTC**, evaluation cutoff **11:00 UTC**.

### 4.1. Source Manifest and Reference

| Order ID | Reconciled Amount (VND) | Deadline |
|---|---:|---|
| O01 | 100,000 | 10:15 UTC |
| O02 | 250,000 | 10:15 UTC |
| O03 | 300,000 | 10:15 UTC |
| O04 | 400,000 | 10:15 UTC |
| O05 | 100,000 | 10:15 UTC |
| O06 | 600,000 | 10:15 UTC |
| O07 | 700,000 | 10:15 UTC |
| O08 | 800,000 | 10:15 UTC |
| O09 | 900,000 | 10:15 UTC |
| O10 | 1,000,000 | 10:15 UTC |

In this lesson, the reference source is assumed to be authoritative. In practice, you must guarantee independence, versioning, and temporal validity; never copy the data under test to serve as its own reference.

### 4.2. Received Physical Deliveries

| Delivery | Order ID | amount_raw | status | Received Time UTC | Observation |
|---|---|---|---|---|---|
| D01 | O01 | `100000` | SETTLED | 10:01 | Valid |
| D02 | O02 | `250000` | SETTLED | 10:02 | Valid |
| D03 | O03 | `300000` | SETTLED | 10:03 | First delivery |
| D04 | O03 | `300000` | SETTLED | 10:04 | **Duplicate delivery** |
| D05 | O04 | `oops` | SETTLED | 10:05 | **Invalid amount format** |
| D06 | O05 | `100000` | CANCELLED | 10:06 | **Status–amount conflict** |
| D07 | O06 | `999000` | SETTLED | 10:07 | **Amount mismatch vs. reference** |
| D08 | O07 | `700000` | SETTLED | 10:08 | Valid |
| D09 | O08 | `800000` | SETTLED | 10:09 | Valid |
| D10 | O09 | `900000` | SETTLED | 10:21 | **Arrived late** |
| — | O10 | No row | — | — | **Missing expected ID** |

There are **10 expected business IDs**, **10 physical deliveries**, yet only **9 distinct received business IDs**. One key (O03) was delivered twice, and O10 never arrived. O09 had its first delivery after the deadline; O10 was also overdue by cutoff.

**This is synthetic data for learning sensitivity analysis techniques**, not data from a real production system.

### 4.3. Grain and Evaluable Sets per Dimension

| Dimension | Primary Population | Convention in This Lesson |
|---|---|---|
| Completeness | 10 expected order IDs | An ID with ≥1 delivery counts as received |
| Validity | 10 physical deliveries | Amount and status conform to contract |
| Accuracy | IDs with exactly 1 delivery, valid parsed amount, and reference | Do not arbitrarily pick one record from a duplicate group |
| Consistency | Deliveries eligible for amount–status relation check | Unparseable amount → UNKNOWN |
| Uniqueness | 9 observed business keys | Exactly 1 physical delivery for the key is PASS |
| Timeliness | 10 expected IDs past due | First delivery ≤ deadline; missing ID is overdue |

These are **six metrics with different denominators**, not "six PASS checks over the same 10 rows." Therefore, never sum all PASS counts and divide by all evaluated items to invent an ad-hoc overall score.

## 5. The Six Baseline Metrics and Evidence Coverage

### 5.1. Completeness: 9/10 = 90%

O01–O09 are present; O10 never arrived. D04 is an extra delivery for O03 and therefore does not increase the count of received business IDs:

\[
C=100\times9/10=\mathbf{90}.
\]

### 5.2. Validity: 9/10 = 90%

D05 contains `amount_raw="oops"`, which is not an integer VND amount per contract:

\[
V=100\times9/10=\mathbf{90}.
\]

Both D03 and D04 have valid formatting, even though they share a duplicate business key.

### 5.3. Accuracy: 6/7 ≈ 85.7143%

Only the seven IDs with **a single delivery and a valid amount** are compared against the reference: O01, O02, O05, O06, O07, O08, O09. O06 has the wrong amount relative to the source of truth; the remaining six match:

\[
A=100\times6/7\approx\mathbf{85.7143}.
\]

**Accuracy evidence coverage** at the expected-ID grain:

\[
E_A=100\times7/10=\mathbf{70\%}.
\]

These two numbers mean different things: `A` reflects correctness **within the comparable set**; `E_A` reflects the share of **expected IDs with eligible comparison evidence**.

### 5.4. Consistency: 8/9 ≈ 88.8889%

Illustrative contract:

- SETTLED → `settled_amount_vnd > 0`.
- CANCELLED → `settled_amount_vnd = 0`.

D05 has an unparseable amount, so its consistency is **UNKNOWN**. Nine deliveries are eligible; D06 is CANCELLED with a positive amount (FAIL), and the other eight PASS:

\[
K=100\times8/9\approx\mathbf{88.8889}.
\]

### 5.5. Uniqueness: 8/9 ≈ 88.8889%

Among the 9 observed logical keys, O03 has two deliveries. The other eight keys appear exactly once:

\[
U=100\times8/9\approx\mathbf{88.8889}.
\]

If the physical delivery denominator were chosen instead, the metric would be 8/10=80%. **Do not mix metrics with different grains** when comparing scenarios.

### 5.6. Timeliness: 8/10 = 80%

O01–O08 have their first delivery on time. O09 arrived late, and O10 is missing past the deadline:

\[
T=100\times8/10=\mathbf{80}.
\]

This is **delivery timeliness**, not "records settleable on time." D05 arrived on time despite having an invalid format.

### 5.7. Baseline Snapshot

| Dimension | PASS / evaluated | Score 0–100 | Evidence / Notes |
|---|---:|---:|---|
| C – Completeness | 9/10 | 90.0000 | Manifest has 10 IDs |
| V – Validity | 9/10 | 90.0000 | D05 invalid format |
| A – Accuracy | 6/7 | 85.7143 | Evidence coverage 7/10 |
| K – Consistency | 8/9 | 88.8889 | D05 UNKNOWN; D06 FAIL |
| U – Uniqueness | 8/9 | 88.8889 | O03 duplicated key |
| T – Timeliness | 8/10 | 80.0000 | O09 late, O10 missing |

These figures serve as **immutable inputs** for the weight/threshold sensitivity analysis. When switching to **data sensitivity**, you must recompute all affected metrics from raw data rather than silently keeping old denominators.

## 6. Two Weight Policies and Reference Decisions

### 6.1. Finance and Internal Monitoring Weights

| Dimension | FINANCE_SETTLEMENT | EXPLORATORY_MONITORING |
|---|---:|---:|
| C | 20% | 20% |
| V | 15% | 10% |
| A | 30% | 10% |
| K | 15% | 10% |
| U | 15% | 10% |
| T | 5% | 40% |
| **Total** | **100%** | **100%** |

FINANCE_SETTLEMENT is a **settlement use case requiring strict controls**. EXPLORATORY_MONITORING is for **internal technical observation and investigation only** and must not be treated as authoritative data to finalize payouts or customer-facing decisions.

### 6.2. Baseline Composite Scores

Finance:

\[
S_F=
0.20(90)+0.15(90)+0.30(85.7142857)
+0.15(88.8888889)+0.15(88.8888889)
+0.05(80)
\approx\mathbf{87.880952}.
\]

Exploratory:

\[
S_E=
0.20(90)+0.10(90)+0.10(85.7142857)
+0.10(88.8888889)+0.10(88.8888889)
+0.40(80)
\approx\mathbf{85.349206}.
\]

The scorecard displays **87.88** and **85.35**, respectively, but policy checks must use the **unrounded numbers**.

### 6.3. Illustrative Hard Gates

**FINANCE_SETTLEMENT** must satisfy all of the following simultaneously:

- Score ≥95.
- Completeness ≥99%.
- Accuracy ≥99%.
- Accuracy evidence coverage ≥95%.
- Uniqueness =100%.
- Timeliness ≥99%.
- No unmatched critical amount, duplicate conflict, or unresolved data-usage permission error.

Current result: **BLOCKED** for multiple reasons. A score of 87.88 cannot override hard gates.

**EXPLORATORY_MONITORING** for non-authoritative internal monitoring:

- Score ≥85.
- Completeness ≥85%.
- Validity ≥85%.
- Timeliness ≥75%.
- Must surface all exceptions and **must not** use the score directly to auto-correct or publish monetary amounts.

Baseline result: **PASS_WITH_WARNINGS**; the score margin is only about **+0.349206 points**. This is a **near-threshold** situation that requires sensitivity analysis.

**All thresholds are illustrative examples for learning**, not general policy recommendations. Statutory, financial, and access-controlled data may require stricter gates.

## 7. Weight Sensitivity: Constrained Transfer Formula

### 7.1. Rule for Shifting 10 Weight Percentage Points

For two dimensions i and j:

\[
\Delta S=\delta(s_i-s_j),\qquad \delta=0.10.
\]

Note that **10 weight percentage points** differs from a "10% relative weight increase." If dimension A initially has a 10% weight, a **10-percentage-point** increase makes it 20%, whereas a **10% relative** increase only makes it 11%. Always state the unit of change explicitly.

### 7.2. Scenario E1 — Transfer 10 Percentage Points of Weight from T to A

Exploratory initially has `w_T=0.40`, `w_A=0.10`. After the transfer:

~~~text
w_T: 0.40 -> 0.30
w_A: 0.10 -> 0.20
All other weights unchanged.
~~~

Score change:

\[
\Delta S=0.10(85.7142857-80)
\approx +0.571429.
\]

New score:

\[
S_{E1}\approx85.349206+0.571429
=\mathbf{85.920635}.
\]

However, **accuracy evidence coverage is still only 70%**, and the duplicate and missing records have not disappeared. The score rose solely because more importance was assigned to dimension A, which currently scores higher than T.

### 7.3. Scenario E2 — Transfer 10 Percentage Points of Weight from C to T

~~~text
w_C: 0.20 -> 0.10
w_T: 0.40 -> 0.50
All other weights unchanged.
~~~

\[
\Delta S=0.10(80-90)=-1.0,
\]

so:

\[
S_{E2}=\mathbf{84.349206}.
\]

With a threshold of ≥85, scenario E2 **fails**, while the underlying data and all six dimension scores remain completely unchanged.

### 7.4. Weight Sensitivity Table

| Scenario | Weight Change | Unrounded Score (approx.) | Delta vs. E0 | Decision with score≥85 and base floors |
|---|---|---:|---:|---|
| E0 – BASE | Unchanged | 85.349206 | 0 | PASS_WITH_WARNINGS |
| E1 – T_TO_A_10PP | T −10pp, A +10pp | 85.920635 | +0.571429 | PASS_WITH_WARNINGS |
| E2 – C_TO_T_10PP | C −10pp, T +10pp | 84.349206 | −1.000000 | **REVIEW** |

None of these scenarios make the data more accurate. These shifts are used as **stress tests**, not weight sets cleared for immediate operational use.

### 7.5. Weight-Transfer Impact Matrix

With `δ=0.10`, transferring weight from source dimension j to target dimension i:

| 10pp Transfer | Formula | Score Delta |
|---|---|---:|
| T → C | 0.1 × (90−80) | +1.000000 |
| T → A | 0.1 × (85.7143−80) | +0.571429 |
| K → A | 0.1 × (85.7143−88.8889) | −0.317460 |
| C → T | 0.1 × (80−90) | −1.000000 |
| A → T | 0.1 × (80−85.7143) | −0.571429 |

A weight transfer is only **valid** if the source dimension has enough weight (for instance, Finance T only has 5%, so **you cannot transfer 10pp out of T**). Beyond non-negativity bounds, policies also impose permission/criticality constraints. Never treat every mathematically valid shift as a governance proposal.

## 8. Threshold Sensitivity: Scores Stay Fixed, Statuses Can Flip

### 8.1. Margin Measures Distance to the Boundary

Define:

\[
M=S-\tau_S.
\]

- `M>0`: score exceeds the threshold.
- `M=0`: barely passes if the operator is `>=`, but fails if the operator is `>`.
- `M<0`: fails the threshold.

For E0:

| Score Threshold | Unrounded E0 Score | Margin | Score Gate Outcome |
|---:|---:|---:|---|
| 84.50 | 85.349206… | +0.849206… | PASS |
| 85.00 | 85.349206… | +0.349206… | PASS |
| 85.25 | 85.349206… | +0.099206… | PASS |
| **85.35** | **85.349206…** | **−0.00079365…** | **FAIL** |
| 85.50 | 85.349206… | −0.150794… | FAIL |
| 86.00 | 85.349206… | −0.650794… | FAIL |

### 8.2. The Trap of Rounding Before Comparing

Wrong:

~~~text
raw_score = 85.349206349...
display_score = ROUND(raw_score, 2) = 85.35
display_score >= 85.35  -> TRUE (wrong decision)
~~~

Right:

~~~text
raw_score = 85.349206349...
raw_score >= 85.35      -> FALSE
display_score = 85.35   -> for DISPLAY only
~~~

This is a tiny numerical difference, yet it can change the decision. Near a threshold, you must use **unrounded numbers at the specified precision**; avoid feeding a UI-formatted dashboard percentage into a gate check.

**You do not need "infinite decimal places"**: rational numbers like `6/7`, `8/9` and decimal weights can be stored in `NUMERIC`/`BigDecimal` with sufficient precision to decide accurately. What matters is **not truncating to 2 decimals before comparison**.

### 8.3. Strict vs. Inclusive Inequalities Differ

- `score >= 85.00`: passes when equal to 85.00.
- `score > 85.00`: fails when equal to 85.00.

Conditions should be **specified with an explicit operator**, not merely written as "threshold 85." For a rule like `duplicate_count=0`, the operator must be tested explicitly.

### 8.4. Dimension Floors Can Flip Decisions Independently of Score

E0 has Timeliness = **80%**:

- `T≥75%`: passes floor.
- `T≥80%`: still passes because it equals the threshold.
- `T≥80.01%`: fails.
- `T≥85%`: fails.

Raising the timeliness floor from 75 to 85 turns E0 into **REVIEW**, even though the weighted score 85.349206… does not change.

Similarly, Completeness = 90%:

- `C≥90%`: passes.
- `C≥90.01%`: fails.

In a sample of only 10 expected IDs, the step size for **one order** is **10 percentage points**, so specifying a threshold to two decimal places does not imply the decision is meaningful at that resolution.

## 9. Hard Gates and Evidence: Why They Cannot Be "Traded Off"?

### 9.1. Four Distinct Control Types

| Type | Example | Role |
|---|---|---|
| **Weighted threshold** | Score ≥85 | Composite quality filter |
| **Dimension floor** | Timeliness ≥75 | Prevents a weak dimension from being masked |
| **Evidence gate** | Accuracy comparable ≥80% expected | Prevents high scores from scoring only easy items |
| **Critical rule gate** | No unverified money mismatch | Blocks non-negotiable business risk |

A single use case may use all four. Do not "fold the accuracy gate into the weights" and remove the gate; a single statutory monetary error can have major consequences even on a small sample.

### 9.2. Raising the Coverage Threshold Also Triggers Decision Flips

E0 has `AccuracyEvidenceCoverage=70%`, while its accuracy score is 85.7143/100 across seven IDs.

- Internal monitoring policy **only warns on coverage**: E0 can be `PASS_WITH_WARNINGS`.
- If `accuracy_coverage≥80%` is required: result becomes **HOLD_EVIDENCE**, even though weights and score are unchanged.
- Finance requires coverage ≥95%: ineligible for settlement.

When raising coverage requirements, consider the intended use and reference availability; never shrink the expected denominator down to 7 just to make coverage 100%.

### 9.3. Hard Gates Are Discontinuous and Carry Asymmetric Risk

Suppose 1 order out of 10 has a monetary error:

- In an exploratory dashboard, that is an alert to investigate.
- In a financial reconciliation release, that may be a **critical block** for the entire period.

The condition `critical_amount_mismatch_count=0` cannot be "offset" by 99.99% of other records passing. Sensitivity analysis must keep hard gates active across **every business-meaningful scenario**, not just run the weighted score formula.

### 9.4. Result Tables Must Surface Root Causes

~~~text
scenario_id: EXPLORATORY_SCORE_THRESHOLD_85_35
weighted_score_raw: 85.349206349...
weighted_score_display: 85.35
score_gate: FAIL
completeness_floor: PASS
validity_floor: PASS
timeliness_floor: PASS
evidence_coverage: 70% (warning)
final_decision: REVIEW
reason_code: WEIGHTED_SCORE_BELOW_RAW_THRESHOLD
~~~

A displayed score of 85.35 and a threshold of 85.35 do **not contradict** a REVIEW decision; the rule operates on the unrounded score.

## 10. Designing an Auditable Sensitivity Scenario Suite

### 10.1. One-at-a-Time (OAT)

Hold all conditions fixed, and turn one knob at a time:

1. Vary **only the score threshold**: 84.50 → 85.00 → 85.35 → 85.50.
2. Hold threshold at 85, shift only **10pp weight T→A**.
3. Hold weights/threshold at 85, raise only the **timeliness floor** to 85%.
4. Hold weights/threshold, require **evidence coverage ≥80%**.

OAT helps identify **which condition flips the decision**. However, it misses interactions when multiple assumptions change simultaneously.

### 10.2. Weight × Threshold Matrix (Grid)

Use the three weight scenarios E0/E1/E2 and five threshold scenarios:

| Threshold Scenario | Score Floor | Timeliness Floor | Accuracy Coverage Floor |
|---|---:|---:|---:|
| BASE | 85.00 | 75% | 0% (warning only) |
| SCORE_85_35 | 85.35 | 75% | 0% |
| SCORE_85_50 | 85.50 | 75% | 0% |
| TIMELINESS_85 | 85.00 | 85% | 0% |
| COVERAGE_80 | 85.00 | 75% | 80% |

Every scenario still requires Completeness≥85% and Validity≥85%. That produces **15 evaluations** on **the same data**.

| Weight | BASE | SCORE_85_35 | SCORE_85_50 | TIMELINESS_85 | COVERAGE_80 |
|---|---|---|---|---|---|
| E0: 85.3492 | PASS_WITH_WARNINGS | **REVIEW** | **REVIEW** | **REVIEW** | **HOLD_EVIDENCE** |
| E1: 85.9206 | PASS_WITH_WARNINGS | PASS_WITH_WARNINGS | PASS_WITH_WARNINGS | **REVIEW** | **HOLD_EVIDENCE** |
| E2: 84.3492 | **REVIEW** | **REVIEW** | **REVIEW** | **REVIEW** | **HOLD_EVIDENCE** |

The composite score changes only across **weight scenarios**; the decision can flip across both weights and thresholds/gates. When the evidence policy tightens, all combinations go to HOLD because coverage is 70%.

### 10.3. Joint Analysis of Multiple Assumptions

Sometimes a joint scenario is needed:

~~~text
Weight: T 40% -> 30%, A 10% -> 20%
Threshold: 85.00 -> 85.50
Evidence floor: unchanged
Timeliness floor: unchanged
Data snapshot: unchanged
~~~

The E1 score≈85.9206 still passes the 85.50 score threshold. If the timeliness floor is simultaneously raised to 85, the decision becomes **REVIEW**, since T=80.

Joint-change analyses should carry a **scenario ID, proposer, rationale, and version**. Never attribute a combined outcome solely as the "individual impact of the threshold" when weights also changed.

### 10.4. Creating Bounded *Adversarial* Scenarios

To stress-test policies against gaming, you can test:

- Shifting weight toward the highest-scoring dimension **within allowed bounds**.
- Relaxing the score threshold while keeping all critical gates intact.
- Raising the evidence threshold and excluding UNKNOWN metrics from the published set.
- Flipping the PASS/FAIL rule on a critical CDE.
- Shrinking the sample size while keeping the PASS rate constant.
- Applying a new policy to a historical snapshot labeled **RESTATED**.

Stress tests require **risk bounds** and must never turn into automated searches for weights that maximize the PASS rate.

## 11. Sensitivity When Records and Denominators Change

### 11.1. One Object Flips from FAIL to PASS

For metric `p/n`, holding n fixed and flipping one FAIL to PASS:

\[
\Delta s=\frac{100}{n}\text{ percentage points}.
\]

For example, Accuracy is at 6/7:

- Current: 85.7143.
- If O06 is **verified and corrected to the right amount** while the compared set remains 7 IDs: 7/7 = 100.
- Accuracy increases by **14.2857 points**.
- With Finance weight A=30%, the score increases locally by **≈4.2857 points**.
- With Exploratory weight A=10%, the score increases locally by **≈1.4286 points**.

Holding all other dimensions unchanged, the Finance score becomes ≈**92.1667** and the Exploratory score becomes ≈**86.7778**. Finance **still fails** multiple other hard gates.

This is a **fixed-denominator** scenario; it is not license to edit data when the reference source has not been verified.

### 11.2. Changing the Denominator Without New Quality

If someone removes O10 from the expected manifest and claims only 9 orders were needed:

- Completeness becomes **9/9=100%** without receiving any additional record.
- Timeliness might change its denominator from 10 to 9: **8/9≈88.89%** even though O09 is still late.
- The composite score rises, but the cause is a **population contract change**, not a more complete upstream delivery.

You may change the expected universe only with a **proven, versioned, and audited source correction**. If O10 was genuinely expected, shrinking the denominator just to hit a target score is masking an error.

### 11.3. One Fix Can Affect Multiple Dimensions

If duplicate O03 is resolved via justified deduplication:

- Physical delivery count in the published layer may drop; **raw is not deleted**.
- Logical-key uniqueness can improve from 8/9 → 9/9.
- Accuracy for O03 may become eligible for comparison.
- Validity and consistency, if computed over **published deliveries**, get a new denominator.
- First-delivery timeliness may stay unchanged.
- Downstream KPI reconciliation after deduplication may reveal revenue impacts.

Therefore, never simply add "+11.11 uniqueness points" onto the old score while assuming everything else stays constant. You must **recompute the entire scorecard from a versioned output snapshot and consistent population contract**.

### 11.4. UNKNOWN States and Evidence Coverage

A metric reports 100% because 1/1 PASSED, while 99 items remain unevaluated. If those 99 UNKNOWN items gain evidence:

- The score may drop sharply even though the data did not get worse; the system simply **knows more**.
- Coverage rises from 1% to 100%.
- Newly uncovered FAILs must not be interpreted as bugs that just appeared at scoring time.

You must monitor both **rate and coverage**, distinguishing *newly detected* from *newly introduced*.

### 11.5. Small Samples and Uncertainty

With Accuracy n=7, a single changed observation shifts the score by **14.29 percentage points**. Printing four decimal places like 85.7143 **does not mean the quality estimate is accurate to 0.0001%**.

When inferring about a larger population from a sample, use appropriate confidence/uncertainty intervals (e.g., Wilson intervals for binomial proportions under suitable conditions), stratify the sample, and check for bias. When the dataset is the **entire expected universe**, small n still causes threshold decisions to "step in discrete jumps," even if statistical inference to another population is not needed.

## 12. Decision Stability: Going Beyond a Single Score

### 12.1. Stability Margin

For E0 and score threshold 85:

\[
M_{score}=85.349206\ldots-85
\approx+0.349206.
\]

The margin is positive yet **very small**. Varying weights or policy thresholds within a narrow band can flip the decision. Flag it as **NEAR_THRESHOLD** under appropriate data-product guardrails rather than assuming a PASS label is robust.

### 12.2. Decision Flip Rate Across a Scenario Suite

Given a **predefined** list of scenarios on the same data source, you can measure:

\[
\operatorname{FlipRate}=
\frac{\#\{\text{scenarios with decision different from baseline}\}}
{\#\{\text{eligible scenarios in test suite}\}}.
\]

In the 3×5 grid, baseline E0/BASE is `PASS_WITH_WARNINGS`. Across the matrix:

- PASS_WITH_WARNINGS: **4** cells.
- REVIEW: **8** cells.
- HOLD_EVIDENCE: **3** cells.
- Differs from baseline: **11/15 ≈73.33%**.

**This is not a 73.33% probability of a wrong decision.** The scenario suite was purposefully constructed, not drawn from a calibrated random distribution. Adding many ultra-strict scenarios increases the flip rate without changing the data.

### 12.3. Classifying Which Factor Caused Each Flip

Group flips by cause:

- **WEIGHT_SENSITIVITY:** weights changed.
- **SCORE_THRESHOLD_SENSITIVITY:** score floor changed.
- **DIMENSION_GATE_SENSITIVITY:** C/V/T floors changed.
- **EVIDENCE_GATE_SENSITIVITY:** coverage requirement changed.
- **DATA_SENSITIVITY:** numerator/denominator or source evidence changed.
- **CONTRACT_SENSITIVITY:** metric definition/population or version changed.

Do not report a blanket "11/15 flips" and conclude they are all due to weights. Some flips occur because a hard gate tightened, which **cannot be fixed by optimizing the weighted score**.

### 12.4. Scores and Decisions Must Be Reported Together

A minimal sensitivity report payload:

~~~text
snapshot_id
source_manifest_id
rule_set_version
metric_definition_version
use_case
baseline_policy_version
weight_scenario_id
threshold_scenario_id
dimension_scores_and_denominators
evidence_coverage
weighted_score_raw
weighted_score_display
score_margin_raw
dimension_floor_margins
hard_gate_failures
decision
decision_changed_vs_baseline
reason_codes
~~~

Use a **fixed snapshot and rule set** for policy what-if analyses; create a new run/snapshot for data-driven sensitivity. Never mix both while calling it a single-variable comparison.

## 13. PostgreSQL: Building Base Data and Manifest for Sensitivity Runs

All SQL below uses **PostgreSQL** with `TEMP TABLE`s within a single session. Tables are prefixed `dq_sens_*` to avoid external dependencies. They **do not mutate raw data per scenario**; the sensitivity step only varies weights and policy thresholds after metrics are computed.

### 13.1. Expected Universe and Reference Amounts

~~~sql
CREATE TEMP TABLE dq_sens_expected (
    order_id TEXT PRIMARY KEY,
    reference_amount_vnd NUMERIC(18,0) NOT NULL,
    deadline_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_sens_expected
  (order_id, reference_amount_vnd, deadline_at)
VALUES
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

In production, `dq_sens_expected` must come from an explicit manifest/snapshot with provenance, FINAL status, and version. Without an expected universe, Completeness and Timeliness cannot be asserted; **zero rows in a table does not prove expected=0**.

### 13.2. Raw Deliveries

~~~sql
CREATE TEMP TABLE dq_sens_deliveries (
    delivery_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    amount_raw TEXT,
    order_status_raw TEXT,
    delivered_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_sens_deliveries VALUES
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

`delivery_id` is the physical key, and `order_id` is the business key. Both D03 and D04 are retained to **detect duplication**; never use `SELECT DISTINCT` to silently mask the defect.

### 13.3. Checking Grain and Row Conservation

~~~sql
SELECT
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT order_id) AS received_business_ids,
    (
      SELECT COUNT(*) FROM dq_sens_expected
    ) AS expected_business_ids
FROM dq_sens_deliveries;

SELECT order_id, COUNT(*) AS copies
FROM dq_sens_deliveries
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Results: physical=**10**, distinct received=**9**, expected=**10**; the duplicate query returns **O03, copies=2**.

Checking out-of-manifest rows:

~~~sql
SELECT d.delivery_id, d.order_id
FROM dq_sens_deliveries AS d
LEFT JOIN dq_sens_expected AS e
  ON e.order_id = d.order_id
WHERE e.order_id IS NULL;
~~~

In this example, there are no out-of-manifest rows. If production has out-of-manifest rows, classify them by source cutoff/late correction and referential integrity rather than dropping them to make metrics look cleaner.

## 14. PostgreSQL: Computing the Six Dimensions on a Fixed Snapshot

### 14.1. Safe Amount Parsing and Consistency Checks

The amount contract in this lesson accepts **1–12 ASCII digits** representing non-negative integer VND; status must be either SETTLED or CANCELLED.

~~~sql
CREATE TEMP VIEW dq_sens_validated AS
WITH prepared AS (
    SELECT
        delivery_id,
        order_id,
        delivered_at,
        NULLIF(BTRIM(amount_raw), '') AS amount_text,
        UPPER(NULLIF(BTRIM(order_status_raw), ''))
            AS status_text
    FROM dq_sens_deliveries
),
typed AS (
    SELECT
        p.*,
        COALESCE(
            amount_text ~ '^[0-9]{1,12}$',
            FALSE
        ) AS amount_shape_ok
    FROM prepared AS p
),
parsed AS (
    SELECT
        t.*,
        CASE WHEN amount_shape_ok
          THEN amount_text::numeric(18,0)
        END AS amount_vnd
    FROM typed AS t
)
SELECT
    delivery_id, order_id, delivered_at,
    amount_text, amount_vnd, status_text,
    CASE
      WHEN amount_text IS NULL
        THEN 'MISSING_AMOUNT'
      WHEN NOT amount_shape_ok
        THEN 'INVALID_AMOUNT_FORMAT'
      WHEN status_text IS NULL
        THEN 'MISSING_STATUS'
      WHEN status_text NOT IN ('SETTLED','CANCELLED')
        THEN 'INVALID_STATUS'
      ELSE 'VALID'
    END AS validity_status,
    CASE
      WHEN amount_shape_ok
       AND status_text IN ('SETTLED','CANCELLED')
        THEN (
          (status_text='SETTLED' AND amount_vnd>0)
          OR
          (status_text='CANCELLED' AND amount_vnd=0)
        )
      ELSE NULL
    END AS consistency_pass
FROM parsed;
~~~

Here `"oops"` is preserved as raw data rather than crashing the whole batch on cast. For D05, `consistency_pass` is NULL, meaning **unevaluable**, not PASS. For D06, `consistency_pass=FALSE`.

### 14.2. One Row per Expected Business Key

~~~sql
CREATE TEMP VIEW dq_sens_rollup AS
SELECT
    e.order_id,
    e.reference_amount_vnd,
    e.deadline_at,
    COUNT(d.delivery_id) AS delivery_count,
    MIN(d.delivered_at) AS first_arrival
FROM dq_sens_expected AS e
LEFT JOIN dq_sens_deliveries AS d
  ON d.order_id=e.order_id
GROUP BY
    e.order_id,
    e.reference_amount_vnd,
    e.deadline_at;
~~~

The view must have exactly **10 rows**, including O10 with `delivery_count=0`. Verification:

~~~sql
SELECT
    COUNT(*) AS expected_rows,
    COUNT(*) FILTER (
      WHERE delivery_count>0
    ) AS received_ids,
    COUNT(*) FILTER (
      WHERE delivery_count=1
    ) AS single_delivery_ids,
    COUNT(*) FILTER (
      WHERE delivery_count>1
    ) AS duplicate_id_groups
FROM dq_sens_rollup;
~~~

Expected result: expected_rows=10, received_ids=9, single_delivery_ids=8, duplicate_id_groups=1.

### 14.3. Unrounded Dimension Metrics View

~~~sql
CREATE TEMP VIEW dq_sens_metrics AS
WITH comparable AS (
    SELECT
        r.order_id,
        v.amount_vnd,
        r.reference_amount_vnd
    FROM dq_sens_rollup AS r
    JOIN dq_sens_validated AS v
      ON v.order_id=r.order_id
    WHERE r.delivery_count=1
      AND v.validity_status='VALID'
),
counts AS (
    SELECT 'COMPLETENESS'::text AS dimension,
           COUNT(*) FILTER (
             WHERE delivery_count>0
           )::numeric AS passed,
           COUNT(*)::numeric AS evaluated
    FROM dq_sens_rollup

    UNION ALL
    SELECT 'VALIDITY',
           COUNT(*) FILTER (
             WHERE validity_status='VALID'
           )::numeric,
           COUNT(*)::numeric
    FROM dq_sens_validated

    UNION ALL
    SELECT 'ACCURACY',
           COUNT(*) FILTER (
             WHERE amount_vnd=reference_amount_vnd
           )::numeric,
           COUNT(*)::numeric
    FROM comparable

    UNION ALL
    SELECT 'CONSISTENCY',
           COUNT(*) FILTER (
             WHERE consistency_pass IS TRUE
           )::numeric,
           COUNT(*) FILTER (
             WHERE consistency_pass IS NOT NULL
           )::numeric
    FROM dq_sens_validated

    UNION ALL
    SELECT 'UNIQUENESS',
           COUNT(*) FILTER (
             WHERE delivery_count=1
           )::numeric,
           COUNT(*) FILTER (
             WHERE delivery_count>0
           )::numeric
    FROM dq_sens_rollup

    UNION ALL
    SELECT 'TIMELINESS',
           COUNT(*) FILTER (
             WHERE first_arrival<=deadline_at
           )::numeric,
           COUNT(*)::numeric
    FROM dq_sens_rollup
)
SELECT
    dimension, passed, evaluated,
    CASE
      WHEN evaluated=0 THEN NULL
      ELSE 100::numeric*passed/evaluated
    END AS score_pct_raw
FROM counts;
~~~

**Why avoid rounding during calculation:** Accuracy 6/7 and Consistency/Uniqueness 8/9 are repeating decimals. The view preserves full numeric precision for weight multiplication and threshold comparisons. Only apply `ROUND` in a presentation `SELECT`.

~~~sql
SELECT
    dimension,
    passed,
    evaluated,
    ROUND(score_pct_raw,4) AS score_pct_display
FROM dq_sens_metrics
ORDER BY dimension;
~~~

Expected output:

~~~text
ACCURACY      6 / 7   85.7143
COMPLETENESS  9 / 10  90.0000
CONSISTENCY   8 / 9   88.8889
TIMELINESS    8 / 10  80.0000
UNIQUENESS    8 / 9   88.8889
VALIDITY      9 / 10  90.0000
~~~

### 14.4. Coverage Must Be Computed and Stored Separately

~~~sql
SELECT
    m.evaluated AS accuracy_compared_ids,
    e.expected_n,
    CASE WHEN e.expected_n=0 THEN NULL
      ELSE 100::numeric*m.evaluated/e.expected_n
    END AS accuracy_evidence_coverage_pct
FROM dq_sens_metrics AS m
CROSS JOIN (
    SELECT COUNT(*)::numeric AS expected_n
    FROM dq_sens_expected
) AS e
WHERE m.dimension='ACCURACY';
~~~

Result: comparable=**7**, expected=**10**, coverage=**70%**. If no source of truth exists or the manifest is not final, emit a separate UNAVAILABLE/UNKNOWN status rather than letting SQL compute `0/0` or assign 100 coverage.

## 15. PostgreSQL: Declaring Scenario Weights Without Touching Raw Data

### 15.1. Creating the Weight Scenarios Table

Constrain the six dimensions to the allowed domain, enforce `0≤weight≤1`, and key by scenario:

~~~sql
CREATE TEMP TABLE dq_sens_weights (
    use_case TEXT NOT NULL,
    weight_case TEXT NOT NULL,
    dimension TEXT NOT NULL CHECK (
      dimension IN (
        'COMPLETENESS','VALIDITY','ACCURACY',
        'CONSISTENCY','UNIQUENESS','TIMELINESS'
      )
    ),
    weight NUMERIC(8,5) NOT NULL CHECK (
      weight>=0 AND weight<=1
    ),
    PRIMARY KEY (use_case,weight_case,dimension)
);

-- Internal monitoring, E0 (BASE).
INSERT INTO dq_sens_weights VALUES
 ('EXPLORATORY_MONITORING','E0_BASE','COMPLETENESS',0.20),
 ('EXPLORATORY_MONITORING','E0_BASE','VALIDITY',0.10),
 ('EXPLORATORY_MONITORING','E0_BASE','ACCURACY',0.10),
 ('EXPLORATORY_MONITORING','E0_BASE','CONSISTENCY',0.10),
 ('EXPLORATORY_MONITORING','E0_BASE','UNIQUENESS',0.10),
 ('EXPLORATORY_MONITORING','E0_BASE','TIMELINESS',0.40);

-- E1: transfer 10 percentage points from T to A.
INSERT INTO dq_sens_weights VALUES
 ('EXPLORATORY_MONITORING','E1_T_TO_A','COMPLETENESS',0.20),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','VALIDITY',0.10),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','ACCURACY',0.20),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','CONSISTENCY',0.10),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','UNIQUENESS',0.10),
 ('EXPLORATORY_MONITORING','E1_T_TO_A','TIMELINESS',0.30);

-- E2: transfer 10 percentage points from C to T.
INSERT INTO dq_sens_weights VALUES
 ('EXPLORATORY_MONITORING','E2_C_TO_T','COMPLETENESS',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','VALIDITY',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','ACCURACY',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','CONSISTENCY',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','UNIQUENESS',0.10),
 ('EXPLORATORY_MONITORING','E2_C_TO_T','TIMELINESS',0.50);

-- Finance: same data, different policy.
INSERT INTO dq_sens_weights VALUES
 ('FINANCE_SETTLEMENT','F_BASE','COMPLETENESS',0.20),
 ('FINANCE_SETTLEMENT','F_BASE','VALIDITY',0.15),
 ('FINANCE_SETTLEMENT','F_BASE','ACCURACY',0.30),
 ('FINANCE_SETTLEMENT','F_BASE','CONSISTENCY',0.15),
 ('FINANCE_SETTLEMENT','F_BASE','UNIQUENESS',0.15),
 ('FINANCE_SETTLEMENT','F_BASE','TIMELINESS',0.05);
~~~

The scenario suite is predefined; never run arbitrary optimization to select weights that pass the threshold most often without business justification.

### 15.2. Computing Scores and Verifying All Six Dimensions

~~~sql
CREATE TEMP VIEW dq_sens_weighted AS
WITH aggregated AS (
    SELECT
        w.use_case,
        w.weight_case,
        COUNT(*) AS provided_dimensions,
        COUNT(m.dimension) AS matched_dimensions,
        COUNT(*) FILTER (
          WHERE m.score_pct_raw IS NULL
        ) AS unknown_dimensions,
        SUM(w.weight) AS weight_sum,
        SUM(w.weight*m.score_pct_raw) AS weighted_raw
    FROM dq_sens_weights AS w
    LEFT JOIN dq_sens_metrics AS m
      ON m.dimension=w.dimension
    GROUP BY w.use_case,w.weight_case
)
SELECT
    use_case, weight_case,
    provided_dimensions, matched_dimensions,
    unknown_dimensions, weight_sum,
    CASE
      WHEN provided_dimensions<>6
        OR matched_dimensions<>6
        OR unknown_dimensions>0
        OR weight_sum<>1.0
        THEN NULL
      ELSE weighted_raw
    END AS weighted_score_raw,
    CASE
      WHEN provided_dimensions<>6
        OR matched_dimensions<>6
        OR unknown_dimensions>0
        OR weight_sum<>1.0
        THEN 'UNSCORABLE'
      ELSE 'SCORED'
    END AS score_status
FROM aggregated;
~~~

Never use `COALESCE(score_pct_raw,100)`; any missing or unevaluable dimension must make the scenario **UNSCORABLE** when policy requires all six dimensions. Validate the weight sum **after** grouping by scenario, not only on individual rows.

### 15.3. Inspecting Scores Without Feeding Rounded Numbers into Gates

~~~sql
SELECT
    use_case, weight_case,
    weight_sum,
    score_status,
    ROUND(weighted_score_raw,6) AS score_6dp,
    ROUND(weighted_score_raw,2) AS score_display
FROM dq_sens_weighted
ORDER BY use_case,weight_case;
~~~

Results:

~~~text
EXPLORATORY_MONITORING E0_BASE     85.349206 -> 85.35
EXPLORATORY_MONITORING E1_T_TO_A   85.920635 -> 85.92
EXPLORATORY_MONITORING E2_C_TO_T   84.349206 -> 84.35
FINANCE_SETTLEMENT     F_BASE      87.880952 -> 87.88
~~~

The two display columns are **for viewing only**. The decision queries below use `weighted_score_raw`.

### 15.4. Direct Verification of the 85.35 Trap

~~~sql
SELECT
    weight_case,
    ROUND(weighted_score_raw,2) AS display_score,
    weighted_score_raw >= 85.35::numeric
        AS correct_raw_gate,
    ROUND(weighted_score_raw,2) >= 85.35::numeric
        AS unsafe_display_gate
FROM dq_sens_weighted
WHERE use_case='EXPLORATORY_MONITORING'
  AND weight_case='E0_BASE';
~~~

Expected output:

~~~text
E0_BASE | display_score=85.35
correct_raw_gate=FALSE
unsafe_display_gate=TRUE
~~~

This is an **important regression test**: a seemingly minor change in UI/formatting logic can alter the decision.

## 16. PostgreSQL: Threshold × Weight Matrix and Hard Gates

### 16.1. Declaring Threshold Scenarios

~~~sql
CREATE TEMP TABLE dq_sens_thresholds (
    threshold_case TEXT PRIMARY KEY,
    min_weighted_score NUMERIC(10,4) NOT NULL,
    min_completeness NUMERIC(10,4) NOT NULL,
    min_validity NUMERIC(10,4) NOT NULL,
    min_timeliness NUMERIC(10,4) NOT NULL,
    min_accuracy_coverage NUMERIC(10,4) NOT NULL,
    CHECK (min_weighted_score BETWEEN 0 AND 100),
    CHECK (min_completeness BETWEEN 0 AND 100),
    CHECK (min_validity BETWEEN 0 AND 100),
    CHECK (min_timeliness BETWEEN 0 AND 100),
    CHECK (min_accuracy_coverage BETWEEN 0 AND 100)
);

INSERT INTO dq_sens_thresholds VALUES
 ('BASE',85.00,85,85,75,0),
 ('SCORE_85_35',85.35,85,85,75,0),
 ('SCORE_85_50',85.50,85,85,75,0),
 ('TIMELINESS_85',85.00,85,85,85,0),
 ('COVERAGE_80',85.00,85,85,75,80);
~~~

The threshold columns have clear names rather than `threshold_1`, `threshold_2`; the **>=** comparison is part of the definition. These illustrative policies represent a **non-authoritative** monitoring environment.

### 16.2. Evaluating All 15 Combinations

~~~sql
CREATE TEMP VIEW dq_sens_grid AS
WITH dimension_pivot AS (
    SELECT
      MAX(score_pct_raw) FILTER (
        WHERE dimension='COMPLETENESS'
      ) AS completeness,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='VALIDITY'
      ) AS validity,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='TIMELINESS'
      ) AS timeliness,
      MAX(evaluated) FILTER (
        WHERE dimension='ACCURACY'
      ) AS accuracy_compared
    FROM dq_sens_metrics
),
evidence AS (
    SELECT
        p.*,
        100::numeric*p.accuracy_compared
          / NULLIF(e.expected_n,0)
          AS accuracy_coverage
    FROM dimension_pivot AS p
    CROSS JOIN (
      SELECT COUNT(*)::numeric AS expected_n
      FROM dq_sens_expected
    ) AS e
)
SELECT
    w.use_case,
    w.weight_case,
    t.threshold_case,
    w.weighted_score_raw,
    t.min_weighted_score,
    w.weighted_score_raw-t.min_weighted_score
      AS score_margin_raw,
    p.completeness, p.validity,
    p.timeliness, p.accuracy_coverage,
    CASE
      WHEN w.score_status<>'SCORED'
        OR w.weighted_score_raw IS NULL
        OR p.completeness IS NULL
        OR p.validity IS NULL
        OR p.timeliness IS NULL
        OR p.accuracy_coverage IS NULL
        THEN 'UNSCORABLE'
      WHEN p.accuracy_coverage
           < t.min_accuracy_coverage
        THEN 'HOLD_EVIDENCE'
      WHEN w.weighted_score_raw
            >= t.min_weighted_score
       AND p.completeness>=t.min_completeness
       AND p.validity>=t.min_validity
       AND p.timeliness>=t.min_timeliness
        THEN 'PASS_WITH_WARNINGS'
      ELSE 'REVIEW'
    END AS decision
FROM dq_sens_weighted AS w
CROSS JOIN dq_sens_thresholds AS t
CROSS JOIN evidence AS p
WHERE w.use_case='EXPLORATORY_MONITORING';
~~~

### 16.3. Inspecting the Results

~~~sql
SELECT
    weight_case, threshold_case,
    ROUND(weighted_score_raw,2) AS score_display,
    ROUND(score_margin_raw,6) AS margin_6dp,
    decision
FROM dq_sens_grid
ORDER BY weight_case,threshold_case;
~~~

Key outcomes:

~~~text
E0_BASE / BASE            85.35  PASS_WITH_WARNINGS
E0_BASE / SCORE_85_35     85.35  REVIEW
E0_BASE / SCORE_85_50     85.35  REVIEW
E0_BASE / TIMELINESS_85   85.35  REVIEW
E0_BASE / COVERAGE_80     85.35  HOLD_EVIDENCE

E1_T_TO_A / BASE          85.92  PASS_WITH_WARNINGS
E1_T_TO_A / SCORE_85_35   85.92  PASS_WITH_WARNINGS
E1_T_TO_A / SCORE_85_50   85.92  PASS_WITH_WARNINGS
E1_T_TO_A / TIMELINESS_85 85.92  REVIEW
E1_T_TO_A / COVERAGE_80   85.92  HOLD_EVIDENCE

E2_C_TO_T / BASE          84.35  REVIEW
E2_C_TO_T / SCORE_85_35   84.35  REVIEW
E2_C_TO_T / SCORE_85_50   84.35  REVIEW
E2_C_TO_T / TIMELINESS_85 84.35  REVIEW
E2_C_TO_T / COVERAGE_80   84.35  HOLD_EVIDENCE
~~~

The E0 score displays **85.35** for both BASE and SCORE_85_35, yet the correct decisions differ because the **raw score** is compared.

### 16.4. Counting Decision Flips Across the Grid

~~~sql
WITH baseline AS (
    SELECT decision AS baseline_decision
    FROM dq_sens_grid
    WHERE weight_case='E0_BASE'
      AND threshold_case='BASE'
)
SELECT
    COUNT(*) AS scenarios,
    COUNT(*) FILTER (
      WHERE g.decision='PASS_WITH_WARNINGS'
    ) AS passed,
    COUNT(*) FILTER (
      WHERE g.decision='REVIEW'
    ) AS reviewed,
    COUNT(*) FILTER (
      WHERE g.decision='HOLD_EVIDENCE'
    ) AS evidence_hold,
    COUNT(*) FILTER (
      WHERE g.decision<>b.baseline_decision
    ) AS changed_vs_baseline
FROM dq_sens_grid AS g
CROSS JOIN baseline AS b;
~~~

Expected: `scenarios=15`, `passed=4`, `reviewed=8`, `evidence_hold=3`, `changed_vs_baseline=11`.

**Do not call 11/15 an error probability.** This is the flip rate over a **human-selected suite of stress tests**.

### 16.5. Finance: Strict Hard Gates Remain BLOCKED

~~~sql
WITH p AS (
    SELECT
      MAX(score_pct_raw) FILTER (
        WHERE dimension='COMPLETENESS'
      ) AS completeness,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='ACCURACY'
      ) AS accuracy,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='UNIQUENESS'
      ) AS uniqueness,
      MAX(score_pct_raw) FILTER (
        WHERE dimension='TIMELINESS'
      ) AS timeliness,
      MAX(evaluated) FILTER (
        WHERE dimension='ACCURACY'
      ) AS comparable
    FROM dq_sens_metrics
)
SELECT
    w.weight_case,
    ROUND(w.weighted_score_raw,2) AS score_display,
    CASE
      WHEN w.score_status<>'SCORED'
        OR p.comparable IS NULL
        THEN 'UNSCORABLE'
      WHEN w.weighted_score_raw>=95
       AND p.completeness>=99
       AND p.accuracy>=99
       AND p.uniqueness=100
       AND p.timeliness>=99
       AND 100::numeric*p.comparable /
           NULLIF(
             (SELECT COUNT(*) FROM dq_sens_expected),
             0
           ) >= 95
        THEN 'APPROVED'
      ELSE 'BLOCKED'
    END AS decision
FROM dq_sens_weighted AS w
CROSS JOIN p
WHERE w.use_case='FINANCE_SETTLEMENT'
  AND w.weight_case='F_BASE';
~~~

Result: **87.88 / BLOCKED**. This didactic SQL only models numeric gates; production also requires **zero-unresolved-critical-error**, permissions, sign-offs, and dedicated exception rules.

## 17. PostgreSQL: Data-Driven What-Ifs and Counterexamples

### 17.1. Simulating **One FAIL Turning into PASS** with a Fixed Denominator

If O06 is verified/corrected to the right amount and **all other metrics stay unchanged**, Accuracy goes from `6/7` to `7/7`. Computed **without modifying raw data**:

~~~sql
SELECT
    w.use_case,
    w.weight_case,
    ROUND(w.weighted_score_raw,4)
      AS original_score,
    ROUND(
      w.weighted_score_raw
        + a.weight*(100-ac.score_pct_raw),
      4
    ) AS hypothetical_score
FROM dq_sens_weighted AS w
JOIN dq_sens_weights AS a
  ON a.use_case=w.use_case
 AND a.weight_case=w.weight_case
 AND a.dimension='ACCURACY'
CROSS JOIN dq_sens_metrics AS ac
WHERE ac.dimension='ACCURACY'
  AND (
    (w.use_case='FINANCE_SETTLEMENT'
     AND w.weight_case='F_BASE')
    OR
    (w.use_case='EXPLORATORY_MONITORING'
     AND w.weight_case='E0_BASE')
  )
ORDER BY w.use_case;
~~~

Expected output:

~~~text
EXPLORATORY_MONITORING E0_BASE
    85.3492 -> 86.7778

FINANCE_SETTLEMENT F_BASE
    87.8810 -> 92.1667
~~~

**This is only a conditional local bound**, not a prediction of all dimensions after a full correction run. Finance still has failing gates (completeness, uniqueness, timeliness, accuracy coverage…).

### 17.2. Simulating "Improvement" by Shrinking the Expected Denominator Is Dangerous

If O10 is deleted from the expected manifest, completeness becomes 9/9 and timeliness becomes 8/9. A scorecard can rise with **no new delivery**.

This scenario is a **population-change**, not a `FIXED_POLICY_DATA_CORRECTION`. It must be reported separately:

~~~text
scenario_type: CONTRACT_POPULATION_CHANGE
changed_field: expected_order_universe
previous_expected_count: 10
new_expected_count: 9
approval: REQUIRED
historical_comparability: BROKEN_WITHOUT_RESTATEMENT
~~~

Never fold this scenario into a "percentage improvement after bug fixes" table without verification from the source owner.

### 17.3. Invariants When Replaying What-Ifs

- **Data-only:** keep weights/gates/rule versions fixed; swap in the corrected snapshot and **re-run all six dimensions**.
- **Policy-only:** keep data/manifest/reference/cutoff and dimension metrics fixed; vary only weights/thresholds.
- **Both changed:** label as a composite scenario; do not attribute causality without controlled experiments.
- **Invalid/UNKNOWN evidence:** never fabricate scores to simulate a "pass."
- **Critical error:** still HOLD/BLOCK if required by a gate, even if the weighted score increases.

## 18. Java 17: Computing Scores and Testing Near-Boundary Thresholds

The Java 17 example uses the **six verified PASS/evaluated pairs** from SQL rather than repeating parsing over the 10 deliveries. Separating responsibilities this way tests the **policy sensitivity** layer independently and avoids conflating it with raw-data validation.

Use `BigDecimal` for weights and thresholds to preserve decimal precision when comparing `85.349206…` against `85.35`. Ratios like 6/7 and 8/9 are computed with `MathContext.DECIMAL128`; rounding is applied only when rendering reports.

### 18.1. Complete Program

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class QualityScoreSensitivity {
    private static final MathContext MC =
        MathContext.DECIMAL128;
    private static final BigDecimal ONE =
        BigDecimal.ONE;
    private static final BigDecimal HUNDRED =
        new BigDecimal("100");

    enum Dimension {
        COMPLETENESS, VALIDITY, ACCURACY,
        CONSISTENCY, UNIQUENESS, TIMELINESS
    }

    record Metric(long passed, long evaluated) {
        Metric {
            if (passed < 0 || evaluated < 0
                || passed > evaluated) {
                throw new IllegalArgumentException(
                    "Invalid PASS/evaluated counts");
            }
        }

        BigDecimal score() {
            if (evaluated == 0) return null;
            return HUNDRED.multiply(
                BigDecimal.valueOf(passed)
            ).divide(BigDecimal.valueOf(evaluated), MC);
        }
    }

    record WeightScenario(
        String useCase,
        String name,
        Map<Dimension, BigDecimal> weights
    ) {}

    record ThresholdScenario(
        String name,
        BigDecimal scoreFloor,
        BigDecimal completenessFloor,
        BigDecimal validityFloor,
        BigDecimal timelinessFloor,
        BigDecimal accuracyCoverageFloor
    ) {}

    private static BigDecimal bd(String decimal) {
        return new BigDecimal(decimal);
    }

    static EnumMap<Dimension, Metric> sampleMetrics() {
        EnumMap<Dimension, Metric> m =
            new EnumMap<>(Dimension.class);
        m.put(Dimension.COMPLETENESS,
            new Metric(9,10));
        m.put(Dimension.VALIDITY,
            new Metric(9,10));
        m.put(Dimension.ACCURACY,
            new Metric(6,7));
        m.put(Dimension.CONSISTENCY,
            new Metric(8,9));
        m.put(Dimension.UNIQUENESS,
            new Metric(8,9));
        m.put(Dimension.TIMELINESS,
            new Metric(8,10));
        return m;
    }

    static WeightScenario weightCase(
        String useCase,
        String name,
        String c, String v, String a,
        String k, String u, String t
    ) {
        EnumMap<Dimension, BigDecimal> w =
            new EnumMap<>(Dimension.class);
        w.put(Dimension.COMPLETENESS, bd(c));
        w.put(Dimension.VALIDITY, bd(v));
        w.put(Dimension.ACCURACY, bd(a));
        w.put(Dimension.CONSISTENCY, bd(k));
        w.put(Dimension.UNIQUENESS, bd(u));
        w.put(Dimension.TIMELINESS, bd(t));
        return new WeightScenario(useCase, name, w);
    }

    static ThresholdScenario threshold(
        String name,
        String score, String c, String v,
        String t, String coverage
    ) {
        return new ThresholdScenario(
            name, bd(score), bd(c), bd(v),
            bd(t), bd(coverage)
        );
    }

    static BigDecimal calculate(
        Map<Dimension, Metric> metrics,
        Map<Dimension, BigDecimal> weights
    ) {
        if (!metrics.keySet().equals(
                EnumSet.allOf(Dimension.class))
            || !weights.keySet().equals(
                EnumSet.allOf(Dimension.class))) {
            return null;
        }

        BigDecimal weightSum = BigDecimal.ZERO;
        BigDecimal result = BigDecimal.ZERO;
        for (Dimension d : Dimension.values()) {
            BigDecimal weight = weights.get(d);
            Metric metric = metrics.get(d);
            if (weight == null || metric == null
                || weight.signum() < 0
                || weight.compareTo(ONE) > 0) {
                return null;
            }
            BigDecimal value = metric.score();
            if (value == null) {
                return null;
            }
            weightSum = weightSum.add(weight);
            result = result.add(
                weight.multiply(value, MC), MC
            );
        }

        if (weightSum.compareTo(ONE) != 0) {
            return null;
        }
        return result;
    }

    static String decision(
        BigDecimal rawScore,
        Map<Dimension, Metric> metrics,
        BigDecimal evidenceCoverage,
        ThresholdScenario t
    ) {
        if (rawScore == null
            || evidenceCoverage == null
            || metrics.size() != Dimension.values().length) {
            return "UNSCORABLE";
        }

        Metric cMetric = metrics.get(Dimension.COMPLETENESS);
        Metric vMetric = metrics.get(Dimension.VALIDITY);
        Metric tMetric = metrics.get(Dimension.TIMELINESS);
        if (cMetric == null || vMetric == null
            || tMetric == null) {
            return "UNSCORABLE";
        }

        BigDecimal c = cMetric.score();
        BigDecimal v = vMetric.score();
        BigDecimal time = tMetric.score();
        if (c == null || v == null || time == null) {
            return "UNSCORABLE";
        }

        // Evidence gate is evaluated independently.
        if (evidenceCoverage.compareTo(
                t.accuracyCoverageFloor()) < 0) {
            return "HOLD_EVIDENCE";
        }

        boolean pass =
            rawScore.compareTo(t.scoreFloor()) >= 0
            && c.compareTo(t.completenessFloor()) >= 0
            && v.compareTo(t.validityFloor()) >= 0
            && time.compareTo(t.timelinessFloor()) >= 0;
        return pass ? "PASS_WITH_WARNINGS" : "REVIEW";
    }

    static String display(BigDecimal rawScore) {
        if (rawScore == null) return "UNSCORABLE";
        return rawScore.setScale(
            2, RoundingMode.HALF_UP
        ).toPlainString();
    }

    public static void main(String[] args) {
        Map<Dimension, Metric> metrics = sampleMetrics();

        List<WeightScenario> exploratory = List.of(
            weightCase(
                "EXPLORATORY_MONITORING", "E0_BASE",
                ".20",".10",".10",".10",".10",".40"
            ),
            weightCase(
                "EXPLORATORY_MONITORING", "E1_T_TO_A",
                ".20",".10",".20",".10",".10",".30"
            ),
            weightCase(
                "EXPLORATORY_MONITORING", "E2_C_TO_T",
                ".10",".10",".10",".10",".10",".50"
            )
        );

        WeightScenario finance = weightCase(
            "FINANCE_SETTLEMENT", "F_BASE",
            ".20",".15",".30",".15",".15",".05"
        );

        List<ThresholdScenario> thresholds = List.of(
            threshold("BASE", "85","85","85","75","0"),
            threshold("SCORE_85_35",
                "85.35","85","85","75","0"),
            threshold("SCORE_85_50",
                "85.50","85","85","75","0"),
            threshold("TIMELINESS_85",
                "85","85","85","85","0"),
            threshold("COVERAGE_80",
                "85","85","85","75","80")
        );

        // Seven of ten expected orders have comparable evidence.
        BigDecimal coverage = bd("70");

        BigDecimal baseline = calculate(
            metrics, exploratory.get(0).weights());
        System.out.printf(
            Locale.ROOT,
            "baseline_raw=%s baseline_display=%s%n",
            baseline.toPlainString(),
            display(baseline)
        );
        System.out.println(
            "raw_gate_85_35="
            + (baseline.compareTo(bd("85.35")) >= 0)
        );
        System.out.println(
            "UNSAFE_display_gate_85_35="
            + (bd(display(baseline))
                .compareTo(bd("85.35")) >= 0)
        );

        int total = 0;
        int pass = 0;
        int review = 0;
        int hold = 0;
        for (WeightScenario w : exploratory) {
            BigDecimal score = calculate(
                metrics, w.weights()
            );
            for (ThresholdScenario t : thresholds) {
                String result = decision(
                    score, metrics, coverage, t
                );
                total++;
                switch (result) {
                    case "PASS_WITH_WARNINGS" -> pass++;
                    case "REVIEW" -> review++;
                    case "HOLD_EVIDENCE" -> hold++;
                    default -> throw new IllegalStateException(
                        "Unexpected: " + result);
                }

                BigDecimal margin = score.subtract(
                    t.scoreFloor(), MC
                );
                System.out.printf(
                    Locale.ROOT,
                    "%s / %s score=%s margin=%s => %s%n",
                    w.name(), t.name(), display(score),
                    margin.toPlainString(), result
                );
            }
        }

        System.out.printf(
            Locale.ROOT,
            "grid total=%d pass=%d review=%d hold=%d%n",
            total, pass, review, hold
        );

        BigDecimal financeScore = calculate(
            metrics, finance.weights()
        );
        System.out.println(
            "finance_score=" + display(financeScore)
            + " finance_decision=BLOCKED"
        );

        // Only for an isolated fixed-denominator what-if:
        BigDecimal previousAccuracy =
            metrics.get(Dimension.ACCURACY).score();
        BigDecimal afterAccuracy = HUNDRED;
        BigDecimal deltaAccuracy =
            afterAccuracy.subtract(previousAccuracy, MC);

        for (WeightScenario policy : List.of(
                exploratory.get(0), finance)) {
            BigDecimal old = calculate(
                metrics, policy.weights());
            BigDecimal added = policy.weights()
                .get(Dimension.ACCURACY)
                .multiply(deltaAccuracy, MC);
            BigDecimal hypothetical = old.add(added, MC);
            System.out.printf(
                Locale.ROOT,
                "%s hypothetical_accuracy_fix=%s%n",
                policy.useCase(),
                display(hypothetical)
            );
        }
    }
}
~~~

### 18.2. Key Output

~~~text
baseline_raw=85.349206349206349...
baseline_display=85.35
raw_gate_85_35=false
UNSAFE_display_gate_85_35=true

E0_BASE / BASE ... => PASS_WITH_WARNINGS
E0_BASE / SCORE_85_35 ... => REVIEW
E1_T_TO_A / SCORE_85_50 ... => PASS_WITH_WARNINGS
E2_C_TO_T / BASE ... => REVIEW
E0_BASE / COVERAGE_80 ... => HOLD_EVIDENCE
...

grid total=15 pass=4 review=8 hold=3
finance_score=87.88 finance_decision=BLOCKED
EXPLORATORY_MONITORING hypothetical_accuracy_fix=86.78
FINANCE_SETTLEMENT hypothetical_accuracy_fix=92.17
~~~

The `baseline_raw` value may print with many digits due to `DECIMAL128`; differences in the trailing digits do not alter the conclusion. The program **prints the Finance decision as a fixed illustrative label** because the Finance hard gates were checked in SQL Section 16.5; when integrating into a real application, implement all Finance gates directly instead of relying on a hardcoded label.

### 18.3. Why Is `BigDecimal` Appropriate?

The Accuracy score 6/7 has a non-terminating repeating decimal representation. When multiplying weights and comparing against 85.35, we need decimal arithmetic with **fixed, sufficiently high precision** rather than using values rounded for UI rendering.

`BigDecimal.compareTo` compares accurately according to the stored value. However, it does not automatically guarantee that **numerator/denominator definitions** are right; if input metrics are miscomputed or missing evidence is marked PASS, decimal arithmetic will still produce a mathematically exact answer on wrong data.

### 18.4. Controls Required Before Taking Code to Production

- Java receives **six reconciled metric aggregates**; it does not yet validate raw deliveries or the manifest.
- Missing policy registry/approval/effective time, identity/authorization, source/reference versions, and audit logging.
- Demo thresholds must never be copied into use cases with statutory/financial requirements.
- Sampling uncertainty, segment-level intervals/coverage, and policy drift tests are not yet implemented.
- `MathContext.DECIMAL128` is an illustrative precision level; production should specify exact scale/rounding and near-boundary regression tests.
- Composite scores must never substitute for critical hard gates.
- Keep sensitivity scenarios separate from the **production-approved** policy; never use E1/E2 outputs to overwrite official weight tables directly.

## 19. Time, Versioning, and Historical Comparability

### 19.1. A Score Is Always Tied to a Methodology Version

For two results to be comparable, record at least:

~~~text
data_product
business_period
source_manifest_snapshot_id
data_snapshot_id
reference_snapshot_id
evaluation_cutoff
metric_definition_version
rule_set_version
weight_policy_version
threshold_policy_version
use_case
score_raw
score_display
dimension_scores_and_denominators
coverage
hard_gate_results
final_decision
simulation_scenario_id (if what-if)
~~~

Given the same snapshots and all the same policy versions, re-evaluation must yield **the exact same result**. Losing versions makes score drift reports uninterpretable.

### 19.2. Policy Changes Differ from Data Changes

Suppose last month score=85.35 under policy A; next month score=85.92 under policy B. You cannot conclude quality improved by 0.57 points if both the data and the weights changed.

Present **two views**:

- **As-published:** the score under the policy actually in effect at publication time.
- **Restated-on-common-policy:** re-running historical snapshots under **a single versioned policy**, explicitly labeled "restated."

If evidence sources were corrected late, you also need an **as-was-known data snapshot** alongside the restated snapshot. Never overwrite history just to smooth out a trend.

### 19.3. Be Careful with Retroactive Restatements

Record O10 may arrive after the 11:00 cutoff:

- Status at 11:00: Completeness 9/10, Timeliness 8/10.
- Status after late arrival: Completeness may become 10/10 if policy permits restatement; Timeliness must still not become on-time.

Do not recompute historical scores while ignoring the correction type, deadline impact, and update reason. **Arriving completely** and **arriving on time** are two separate properties.

### 19.4. Never Cherry-Pick Time Windows Just to Optimize Scores

Pushing the evaluation cutoff from 11:00 to 12:00 captures more late arrivals and may boost completeness, yet it does not improve timely delivery. Cutoffs must follow an **approved SLO**, never shifted period-by-period to whenever the score looks best.

## 20. Dashboards, Sensitivity Reporting, and Guardrails

### 20.1. Recommended Dashboard Components

| Component | Content | Why It Is Needed |
|---|---|---|
| Snapshot header | Data product, source, period, cutoffs, FINAL/PENDING | Fixes evaluation scope |
| Six dimension rows | PASS/evaluated, score, coverage, trend | Prevents masking weak dimensions |
| Weighted score | Raw + display, use case/weight version | Separates evaluation from presentation |
| Score margin | Unrounded `S-τ_S` | Shows proximity to boundary |
| Gate results | PASS/FAIL/UNKNOWN + reason | Prevents trading gates for averages |
| Scenario matrix | Weight case × threshold case | Reveals flips and interactions |
| Decision flip list | Cases that flip from baseline | Prioritizes policy investigation |
| Evidence panel | Manifest, comparable IDs, rule failures | Prevents UNKNOWN from becoming PASS |
| Bounded worst-case | Valid weight scenario yielding lowest score | Assesses robustness, not bypass optimization |
| Exception queue | Owner, severity, age, source records | Turns analysis into remediation |

### 20.2. SLIs and SLOs for the **Scorecard Itself**

Beyond DATA_QUALITY dimensions, the scoring system also requires operational quality:

- **Coverage of score computation:** share of dataset-windows having all six dimension metrics and source evidence.
- **Policy version completeness:** share of scores carrying full rule/weight/threshold versions.
- **Deterministic replay rate:** rate at which replaying the same snapshot/version produces identical results.
- **Boundary test coverage:** number of near-boundary thresholds covered by golden tests.
- **Hard-gate bypass count:** number of times a pipeline publishes despite a FAIL gate (target may be 0).
- **Unscorable count and age:** number of cohorts unable to be scored due to missing manifest/reference.
- **Scenario approval audit rate:** share of weight/threshold changes with owner approval.
- **Time-to-triage p95:** investigation latency for policy/data exceptions.
- **Correction propagation lag:** time from verified evidence correction to dashboard/consumer update.

Quantitative targets must match risk, source, volume, and SLAs; never assume "any score below 90 is always a failure."

### 20.3. Do Not Substitute Color Badges for Information

If a dashboard displays "85.35 — Pass" when the raw threshold 85.35 actually failed, fix the **logic so it uses the raw score** and display the margin clearly. A single colored badge does not explain the outcome.

For settlement data, display **BLOCKED: unresolved critical amount mismatch**, even when the weighted score looks good. Never place a prominent "great composite score" box that leads viewers to overlook failed gates.

### 20.4. Policy Robustness by Cohort

A policy can pass in aggregate while failing on a low-volume source:

- Entire dataset score=95.
- One tenant with 200 orders has accuracy=70.
- The overall weighted average does not make that tenant's defects disappear.

Run sensitivity analysis by **source, tenant, country, day/shift, CDE, and pipeline version**, with dedicated gates for critical segments. Do not attach sensitive IDs or high-cardinality values as metric labels; store details in an access-controlled exceptions table.

## 21. Governance: Controlled Policy Changes

### 21.1. Weight/Threshold Approval Workflow

1. **Define the business decision**: does the use case use the score to alert, delay publication, or block transactions?
2. **Identify CDEs**: which fields require mandatory evidence, and which carry statutory/financial impact?
3. **Review historical data**: scores, coverage, verified incidents, and false alerts.
4. **Propose changes**: specific weights/thresholds/gates, before and after, without silently altering metric definitions.
5. **Define scenario set**: include boundary and adverse cases, not just cases expected to pass.
6. **Run sensitivity**: impact on scores, decision flips, per-cohort outcomes, and critical exceptions.
7. **Check consequences**: would any materially defective dataset PASS after the policy change?
8. **Obtain approvals**: data owner, risk/compliance (if needed), consumer owner, and engineering.
9. **Freeze version**: effective time, rollback plan, audit log, and backtest results.
10. **Deploy canary/shadow**: run old and new policies in parallel before switching live gates.
11. **Monitor post-release**: alerts, publish holds, false positives, and bad-data incidents.
12. **Recover if needed**: roll back the policy if a bypass or regression is detected.

### 21.2. Scores Must Be Governed Like a Decision Model

Even a simple formula is a **consequential decision system**. It requires:

- Input contracts and data-usage permissions.
- Versioning and result explainability.
- A designated owner for each gate.
- Rules for handling missing evidence.
- Change approvals and history.
- Metrics to track scorecard drift.
- Reproducibility of published decisions.
- Impact assessments across critical source/data groups.

A score must never override permissions/consent/governance. A dataset with a 100% quality rate may still be **prohibited from use** for a specific purpose.

### 21.3. Weight Optimization Never Replaces Upstream Fixes

When Finance is BLOCKED due to the O06 mismatch, O03 duplicate, and O10 missing order, the proper actions are:

- Reconcile O06's amount against the authoritative source and correct it with an audit trail.
- Handle O03 replay/deduplication at the proper grain while preserving raw records.
- Investigate why O10 is missing or late and fix ingestion.
- Inspect the D05 parser and D06 status semantics.
- Recompute all six dimensions and hard gates on the corrected snapshot.

Never lower the accuracy weight or selectively raise/lower thresholds to ignore these issues.

## 22. Sensitivity Pitfalls and How to Prevent Them

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Changing weights without keeping sum=1 | Score loses its 0–100 scale | Validate simplex and weight bounds |
| Increasing weight i without lowering another weight | Mistaken for a valid perturbation | Perform constrained weight transfers |
| Confusing 10pp with 10% relative | Completely different computed impact | State units and before/after values |
| Comparing `ROUND(...,2)` score against threshold | Decision flips at 85.35 | Compare raw score; round only for display |
| Omitting `>=` vs `>` | Boundary equality cases misinterpreted | Specify operator in rule contract |
| Raising threshold to get more FAILs and calling data worse | Confusing policy with data change | Compare on identical data; cite scenario |
| Lowering threshold to get more PASSes | Hides real incidents | Owner approval and hard gates |
| Setting `UNKNOWN=100` | Artificial score inflation when evidence drops | UNSCORABLE and coverage |
| Setting `UNKNOWN=0` without a rule | Wrongly penalizes or mixes pipeline faults | Dedicated state and evidence SLOs |
| Computing accuracy on a few easy records | Survivorship bias | Pair pass rate with comparable/expected |
| Dropping O10 from expected to boost completeness | Manipulated denominator | Manifest version and proof |
| Fixing duplicate and only updating uniqueness | Misses shifts in other metrics | Recompute from corrected snapshot |
| Comparing scores across different use cases directly | Weights carry different meanings | Compare within policy or restated |
| Dropping hard gates because weighted score is high | Critical issues bypassed | Keep gates independent of averages |
| Mixing threshold and weight changes | Unclear what caused flip | Use OAT and joint scenario IDs |
| Calling grid flip rate an error probability | No sampling model | Label scenarios as stress tests |
| Sample n=7 presented to 4 decimals as precision | Misleads on resolution and uncertainty | Show counts and intervals when appropriate |
| Running retrospective checks with future reference and calling it realtime | Leakage | Enforce cutoffs and as-was-known snapshots |
| Not versioning mappings/rules | Unreproducible trends | Version policies, metrics, and data snapshots |
| Skipping source/tenant stratification | Small cohorts get masked | Segment gates and cohort monitoring |
| Evaluating only accepted records | Invalids/duplicates vanish from denominator | Raw + manifest + exception views |
| Using score 85.35 as proof of accuracy | Exceeds scope of a score | Evidence, rule outputs, and audit logs |
| Turning a score threshold into legal permission | Governance violation | Dedicated permission gate |

## 23. Worked Exercises

### Exercise A — Recompute the Baseline Score

The six dimension scores are C=90, V=90, A=600/7, K=800/9, U=800/9, T=80. Exploratory weights in order are 0.20, 0.10, 0.10, 0.10, 0.10, 0.40.

**Question:** compute the weighted score **before rounding** and the two-decimal display score.

**Solution:**

\[
S=0.2(90)+0.1(90)+0.1(600/7)
+0.1(800/9)+0.1(800/9)+0.4(80)
\approx\mathbf{85.349206349}.
\]

The two-decimal display score is **85.35**. Policy comparisons must use **85.349206…**.

### Exercise B — Constrained Weight Transfer

From Exploratory E0, transfer 10 percentage points of weight from T to A.

**Task:** compute `ΔS` and the new score; verify the weight sum.

**Solution:** T weight 0.40→0.30, A weight 0.10→0.20, sum remains 1. Score changes by \(\Delta S=0.1(85.7142857-80)\approx+0.571429\). New score **≈85.920635**. No record was modified.

### Exercise C — Weight Transfer That Loses PASS

Transfer 10 percentage points from C to T while keeping the threshold score≥85.

**Solution:** \(\Delta S=0.1(80-90)=-1\). New score **≈84.349206**, hence **REVIEW** on the score threshold; baseline C/V/T floors still pass. This is a policy change, not evidence of worsening quality.

### Exercise D — Rounding Trap at 85.35

Raw E0 score is 85.349206…, displayed as 85.35. Threshold is raised to **85.35**, operator `>=`.

**Solution:** The raw score is **less than 85.35**, yielding **FAIL/REVIEW**. Comparing on the rounded display score would wrongly return **PASS**. Golden tests must use raw numeric/BigDecimal values.

### Exercise E — Independent Timeliness Gate

E1 has weighted score≈85.920635, yet T=80%. A policy sets score≥85.50 and timeliness floor≥85%.

**Solution:** Score gate **PASS**, timeliness floor **FAIL**, overall decision remains **REVIEW**. Increasing the Accuracy weight cannot compensate for T failing its floor.

### Exercise F — Coverage Blocks Publication

E1 still has AccuracyEvidenceCoverage=7/10=70%. A policy requires coverage≥80%.

**Solution:** **HOLD_EVIDENCE** even though score≈85.92 and other floors pass. You must add verified evidence/manifest/source reconciliation; never shrink the expected denominator.

### Exercise G — Effect of Fixing One Accuracy FAIL

Accuracy rises from 6/7 to 7/7, holding all other dimensions fixed. Finance A weight is 0.30; Exploratory A weight is 0.10.

**Solution:** Accuracy rises by **14.285714 points**. Finance score increases by **4.285714** to roughly **92.166667**; Exploratory score increases by **1.428571** to roughly **86.777778**. This is only a local calculation; after a real data fix, recompute all metrics and hard gates.

### Exercise H — Changing the Denominator Without New Deliveries

There are 9/10 expected IDs. An engineer unilaterally removes O10 from the manifest because "there is no data for it."

**Solution:** Completeness falsely becomes **9/9=100%**, yet that is a population contract change rather than a data improvement. Owner-backed evidence is required to adjust a manifest; report policy/data versions separately rather than logging a silent correction.

### Exercise I — Counting Flips in the Matrix

Build three weight scenarios and five threshold scenarios as in Section 10; E0/BASE is PASS_WITH_WARNINGS.

**Solution:** There are **15** combinations: **4 PASS_WITH_WARNINGS**, **8 REVIEW**, **3 HOLD_EVIDENCE**. Different from baseline: **11/15≈73.33%**. Do not interpret this as a probability of a wrong decision; the scenario list was purposefully chosen.

### Exercise J — Metric with Zero Denominator

No eligible reference exists, so Accuracy has evaluated=0. Other dimensions still have valid scores.

**Solution:** `Accuracy=UNKNOWN/NO_EVALUABLE_DATA`, weighted score is **UNSCORABLE** if the policy requires Accuracy. Do not fill in 100, and do not drop the Accuracy weight and renormalize without a versioned, approved policy.

### Exercise K — High Scorecard Yet Finance Is BLOCKED

A team fixes formatting issues, raising Validity to 100%; however, O06 still has the wrong amount and O03 is still duplicated.

**Solution:** The weighted score may rise, yet **Finance remains BLOCKED** due to hard gates on amount/uniqueness and other floors. Do not declare "passed" based on an average; fix the CDE defects.

### Exercise L — Comparing Trends Across Two Policy Versions

November score=85.35 under weights A; December score=85.92 under weights B, with different data.

**Solution:** You cannot attribute the 0.57-point shift to data quality changes. Compare history under a common policy via **restated scoring**, and display as-published results separately.

### Exercise M — Accuracy Rate Sensitive to Small n

One cohort has Accuracy 1/1=100%, another has 600/700≈85.71%; however, 99 expected IDs in the first cohort are unevaluated.

**Solution:** Do not claim the first cohort is "more reliable" because of 100%. Its coverage is very low; check expected population, sample sufficiency, evidence quality, and uncertainty. A single PASS can swing the score by **100 percentage points** if it flips to FAIL.

### Exercise N — Invalid Weight Transfer

Finance has `w_T=0.05`. A scenario requests transferring 10pp from T to Accuracy.

**Solution:** `w_T'=-0.05`, violating `w≥0`, so it is an **INVALID_WEIGHT_SCENARIO**. Never compute a score or use it as a live policy. Validate bounds **before** simulation.

### Exercise O — Scorecard Looks Better When Data Goes Missing

An ingestion bug drops 20% of hard-to-reconcile records from the Accuracy set; the PASS rate on the remainder jumps from 85% to 95%.

**Solution:** Accuracy has not been proven to improve. Inspect comparable/expected coverage, missing/invalid sources, the population contract, and late-arriving data. The score rise may stem from **survivorship/selection bias**. If mandatory evidence is missing, the decision must be HOLD or UNSCORABLE per policy.

## 24. Golden Tests and Pre-Production Checklist

### 24.1. Golden Test Vectors

| Test | Condition | Expected Outcome |
|---|---|---|
| Correct base metrics | C9/10 V9/10 A6/7 K8/9 U8/9 T8/10 | Six scores in Section 5 |
| Exploratory weighted | Weights E0 | 85.349206… |
| Finance weighted | Weights F0 | 87.880952… |
| E1 transfer T→A | δ=0.10 | 85.920635… |
| E2 transfer C→T | δ=0.10 | 84.349206… |
| E0 score threshold85 | `>=85` | PASS_WITH_WARNINGS |
| E0 score threshold85.35 | `>=85.35` on raw | REVIEW |
| Display-rounding trap | display=85.35 | Do not use for gate |
| E1 score threshold85.5 | `>=85.5` | PASS_WITH_WARNINGS |
| Timeliness floor85 | T=80 | REVIEW |
| Evidence coverage floor80 | E_A=70 | HOLD_EVIDENCE |
| Base accuracy coverage | 7 comparable/10 expected | 70% |
| Fixed-denominator accuracy fix | 6/7→7/7 | Finance +4.285714; Explore +1.428571 |
| Weight sum invalid | Sum 0.99 or 1.01 | UNSCORABLE |
| Weight negative | One weight <0 | INVALID_SCENARIO |
| Missing dimension | Missing Accuracy metric | UNSCORABLE |
| Zero evaluated | Accuracy 0/0 | UNKNOWN, no weighted score |
| Current decision matrix | 3 weight ×5 threshold | PASS4 REVIEW8 HOLD3 |
| Missing expected O10 | 10 expected, 9 received | Completeness9/10, timely8/10 |
| Duplicate O03 | Two physical deliveries | Uniqueness8/9 |
| Invalid amount D05 | `oops` | Validity FAIL, Consistency UNKNOWN |
| Inconsistent D06 | CANCELLED amount>0 | Consistency FAIL |
| Accuracy mismatch O06 | 999000 vs 600000 | Accuracy FAIL |
| Late D10 | 10:21 after 10:15 | Timeliness FAIL |
| Same snapshot/version rerun | All inputs fixed | Same metrics/scores/decisions |
| Policy version changed | Only threshold or weights differ | Classify as POLICY_CHANGE |
| Data changed | One correction | Recompute all affected metric denominators |
| Finance critical gate | Weighted score improves but duplicate exists | BLOCKED |

### 24.2. Operational Checklist

- [ ] Clearly define **use case, decision, business risk, and CDEs** before selecting weights.
- [ ] Each metric carries **numerator, denominator, grain, evidence source, cutoff, status, and rule version**.
- [ ] Maintain an independent expected manifest capable of detecting missing IDs and unarrived windows.
- [ ] Distinguish raw deliveries, logical keys, comparable IDs, and expected IDs.
- [ ] Separate validity, accuracy, consistency, uniqueness, completeness, and timeliness; never merge arbitrarily.
- [ ] Track **evidence coverage** separately; never let a clean PASS rate hide unscored populations.
- [ ] Never treat UNKNOWN/NOT_APPLICABLE/PENDING/ERROR_EVALUATING as PASS.
- [ ] Under policies requiring all six dimensions, any missing dimension → **UNSCORABLE**.
- [ ] Weights are non-negative, sum to 1, and respect policy criticality constraints.
- [ ] Weight transfers specify **percentage points vs. relative percentage**.
- [ ] Thresholds specify units, `>=`/`>` operator, warning bands, and owners.
- [ ] Compare thresholds using **unrounded raw scores**; round only for UI.
- [ ] Hard gates for critical errors, coverage, and data-usage permissions are **independent of the weighted score**.
- [ ] Scenario design includes baseline, one-at-a-time, grid, and stress tests within approved bounds.
- [ ] Every scenario clearly states **data-only, policy-only, or mixed**.
- [ ] Never fabricate reference data or shrink denominators merely to cross a threshold.
- [ ] Sensitivity outputs include **score margin, flip reasons, sample sizes, and versions**.
- [ ] Never call a grid flip rate an error probability.
- [ ] For small samples, note the 100/n step resolution and uncertainty where appropriate.
- [ ] New weights/thresholds require approval, effective time, canary rollout, and rollback plan.
- [ ] Historical trends record **as-published** and, for common-policy comparison, **restated** views.
- [ ] Include tests near thresholds, at exact thresholds, at denominator=0, with negative weights, and for hard gates.
- [ ] After real data corrections, re-run **all affected dimensions and downstream reconciliation**.
- [ ] Dashboards display score, decision, reasons, coverage, owner, and critical incidents.
- [ ] Track decision robustness, yet never use sensitivity to rationalize bypassing gates.
- [ ] Control **completeness, validity, accuracy, consistency, uniqueness, and timeliness** simultaneously.

## Key Takeaways

- **Weight sensitivity**: when transferring weight `δ` from j to i while holding scores constant, \(\Delta S=\delta(s_i-s_j)\). The total weight must remain 1 and no weight may be negative.
- **Threshold sensitivity**: the composite score may stay fixed while the decision flips. E0 has **85.349206…**, displays **85.35**, yet **fails the raw 85.35 threshold**.
- **Hard gates and evidence coverage cannot be "bought" with weights.** An 85.71% accuracy over 7/10 expected IDs does not mean all 10 orders are reconciled; Finance remains **BLOCKED**.
- **Data sensitivity** differs from policy sensitivity. Fixing a source, duplicate, or manifest can alter **multiple numerators/denominators simultaneously**; always recompute from versioned data.
- A trustworthy DATA_QUALITY scorecard requires **six-dimension metrics, sound denominators/coverage, raw scores, explicit thresholds/gates, approved scenarios, history, SQL/Java golden tests, alerting, and auditing**.
