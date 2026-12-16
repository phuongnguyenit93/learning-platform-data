# Evaluating False Positives, False Negatives, and Impact

An anomaly detection system can send **hundreds of alerts every day**. Yet high alert volume does not guarantee better data quality: false alarms waste investigation effort, while missed defects can corrupt reports, settlements, or business decisions. A dashboard merely stating **"8 anomalies found"** fails to answer more critical questions:

- **Out of those 8 alerts, how many actually point to data defects?**
- **How many real defects occurred without any system alert?**
- **Could a missed defect carry a larger impact than all detected ones combined?**
- **How many records have been verified to provide a sound basis for these rates?**
- **Should we raise sensitivity to cut misses if false alarms rise?**

This lesson, **"Evaluating False Positives, False Negatives, and Impact"**, belongs to the **Anomalous Data** chapter, **DATA_QUALITY** module. It explains how to construct **ground-truth label sets**, compute **true positive / false positive / false negative / true negative**, measure **precision, recall, F1, false positive rate, false negative rate, and label coverage**, and quantify **business impact** instead of counting rows alone. Learners work through hand calculations and implementations in **PostgreSQL and Java 17**, control review-selection bias, choose thresholds, and monitor pipeline quality.

DATA_QUALITY aims for **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Anomaly detection supports all six dimensions, yet **a statistical anomaly never proves defective data by itself**. This lesson underscores separating **"detector alerting"** from **"verified defect conclusions"**.

## 1. Learning Objectives

After this lesson, learners can:

1. Clearly define **prediction target**, **positive event**, **evidenced ground truth**, **impact unit**, and label freeze timing.
2. Classify records into **TP, FP, FN, TN** without calling **unverified** rows TN.
3. Compute **precision, recall/sensitivity, specificity, FPR, FNR, F1, accuracy, and NPV** with exact numerators and denominators.
4. Distinguish **alert rate** from **true defect rate**, **false positive rate** from **false discovery rate**, and **label coverage** from **evaluation coverage**.
5. Measure impact via **error magnitude, affected customers/records, detection latency, and business criticality**, not defect counts alone.
6. Recognize **alert-only review bias** and design sampling that includes unflagged records.
7. Compare two detection threshold options by **false-alarm cost, miss cost, review capacity, and risk level**.
8. Write PostgreSQL SQL and Java 17 for a sample dataset of **30 observations: 24 verified, 6 pending**, accurately computing confusion matrices, coverage, and impact-weighted recall.
9. Design a workflow of detect → investigate → preserve evidence → tune rules → publish versioned outcomes.

## 2. First Define What "True" Means

An IQR algorithm flags a 1,900,000 VND transaction as an **outlier**. Yet audited invoices confirm it is a genuine corporate order. Under the objective **"find data defects needing correction"**, that alert is a **false positive (FP)**. Conversely, a 100,000 VND transaction sitting inside the normal distribution yet ingested **twice** is a real defect missed by IQR; under that same objective, it is a **false negative (FN)**.

If the problem statement differed—for instance, **"find all rare values even when valid"**—the ground-truth labels would change accordingly. Every evaluation therefore requires a **label contract**:

| Component | Illustrative Contract |
|---|---|
| `target_event` | An order row with a **data quality defect needing investigation/fix** |
| Evaluation unit | One `record_id` in the snapshot, not one alert click |
| `predicted_positive` | Detector emitted an alert for that record |
| `ground_truth_positive` | Reviewer verified a defect under the approved definition |
| `ground_truth_negative` | Reviewer verified no defect within evaluation scope |
| `unverified` | Insufficient evidence or review unfinished; **not negative** |
| `impact_vnd` | **Verified** discrepancy/exposure amount for a true defect |
| `evaluated_at` | Data snapshot timestamp, rule version, and review state |
| `label_policy_version` | Definition of what constitutes a defect and verdict criteria |
| Scope | Sources, timeframe, channels, transaction types, and business exceptions |

**Separate at least three conclusion layers:**

1. **Statistical detection:** `ANOMALY_FLAG` or `NO_FLAG`.
2. **Quality verification:** `CONFIRMED_ERROR`, `CONFIRMED_VALID`, `PENDING_REVIEW`.
3. **Action:** `CORRECTION_APPROVED`, `ACCEPTED_ANOMALY`, `NO_ACTION`, `NEEDS_EVIDENCE`.

Never edit or delete a row solely for crossing an IQR fence; reconcile **documents, authoritative sources, business rules, and lineage**. Conversely, an unflagged row is **not guaranteed accurate**.

### 2.1. Ground Truth Must Be Independent of Alert Output

If a reviewer concludes "error" merely because the algorithm flagged the row, ground truth is not independent and precision becomes **circular**. Reliable verification sources include:

- Original transaction documents and approved revisions.
- Reconciliation against independent business systems or ledgers.
- Duplicate evidence on business keys.
- Approved data contracts and domain rules.
- Correction logs, investigation records, and data-owner sign-offs.

When disputed, use **two independent reviewers, adjudication, and `UNKNOWN/PENDING` states**. If evidence is insufficient, **never force a negative label** just to complete a tidy spreadsheet.

## 3. Confusion Matrix: TP, FP, FN, and TN

Define:

- **Positive prediction:** detector **alerts**.
- **Negative prediction:** detector **does not alert**.
- **Actual positive:** defect **verified present**.
- **Actual negative:** data **verified error-free** under the label contract.

| | **Actually Defective** | **Actually Error-Free** |
|---|---|---|
| **Alerted** | **TP – True Positive:** correctly caught defect | **FP – False Positive:** false alarm; valid value flagged |
| **Not Alerted** | **FN – False Negative:** missed real defect | **TN – True Negative:** silent and actually valid |

### 3.1. Business Examples per Cell

| Type | Scenario | Main Impact |
|---|---|---|
| **TP** | Pipeline flags unit-error order; docs prove amount was multiplied 1,000x | Defect caught; still needs fix and downstream check |
| **FP** | High-value wholesale order flagged by IQR yet docs confirm valid | Wastes reviewer time; risks blocking good rows |
| **FN** | Order double-loaded with normal row amounts; detector stays silent | Downstream reports, settlements, or decisions err unnoticed |
| **TN** | Ordinary order, unflagged, verified valid in audit sample | Avoids needless investigation |

**FN matters because it hides in the unflagged group.** If a system examines only alerted rows, it observes TP/FP yet remains **blind to FN/TN**, leaving no valid basis to claim "99% recall".

### 3.2. Do Not Force Every Record Into Four Cells Without Labels

An unreviewed record may have `flag=true` or `flag=false`. Both have **ground truth UNKNOWN**, and **do not belong in the verified 2×2 matrix**.

Example:

| predicted_flag | ground_truth | How to Store |
|---|---|---|
| TRUE | TRUE | TP |
| TRUE | FALSE | FP |
| FALSE | TRUE | FN |
| FALSE | FALSE | TN |
| TRUE | NULL/PENDING | **UNVERIFIED_ALERT** |
| FALSE | NULL/PENDING | **UNVERIFIED_NON_ALERT** |

Always report **unlabeled record counts** and coverage balance between **alerted** and **unalerted** groups. Never silently drop pending rows and pretend metrics on 24 reviewed rows automatically represent millions of production records.

## 4. Precision: How Many Alerts Are Correct?

\[
\text{Precision}=\frac{TP}{TP+FP}.
\]

This is the sample estimate of the probability that **an alert actually indicates a defect**. With TP = 5, FP = 3:

\[
\text{Precision}=\frac{5}{8}=\boxed{62.50\%}.
\]

Out of 8 labeled alerts, 5 are true defects and 3 are false alarms.

A closely related measure is **False Discovery Rate (FDR)**:

\[
\text{FDR}=\frac{FP}{TP+FP}
=1-\text{Precision}
=\frac{3}{8}=\boxed{37.50\%}.
\]

FDR answers **"out of all alerts, what fraction are false alarms?"** This is **not** the same formula as **FPR (false positive rate)**, explained below.

If **zero alerts fire** (\(TP+FP=0\)), precision is **undefined/N/A**, never auto-set to 100% just for having zero false positives. A detector that never alerts achieves 0 FPs while **missing all real defects**.

### 4.1. When Does Precision Matter?

Low precision can:

- Cause **alert fatigue**, leading reviewers to ignore critical alerts too.
- Block valid transactions or delay report publishing.
- Increase operational, customer-support, and reconciliation costs.
- Erode trust in the monitoring system.

Yet a **high-precision** detector can still miss many defects: alerting only on one obvious defect achieves `precision=100%` while dozens of defects go undetected.

## 5. Recall: How Many Real Defects Were Caught?

\[
\text{Recall}=\text{Sensitivity}=\text{TPR}
=\frac{TP}{TP+FN}.
\]

With TP = 5, FN = 1:

\[
\text{Recall}=\frac{5}{6}=\boxed{83.33\%}.
\]

Meaning **out of six verified real defects**, the detector flagged five and missed one.

**False Negative Rate (FNR)**:

\[
\text{FNR}=\frac{FN}{TP+FN}
=1-\text{Recall}
=\frac{1}{6}=\boxed{16.67\%}.
\]

If there are **zero real defects** in the labeled set (\(TP+FN=0\)), recall is also **N/A**, never auto-set to 100%.

### 5.1. Missing Defects Does Not Mean a Detector Is Useless

An IQR outlier detector catches **extreme magnitudes** well, yet is not designed to catch **duplicate business keys**, **uniform batch-wide unit multipliers**, **overlapping effective histories**, or **missing data partitions**.

When facing an FN, investigate:

1. **Scope/contract:** is the defect in the class the rule promised to catch?
2. **Signal:** did the defect create a statistical trace on the field the detector inspects?
3. **Cohort/baseline:** were disparate distributions mixed or baselines too wide?
4. **Input data:** were timestamps, types, units, partitions, and sources complete?
5. **Rules and thresholds:** were thresholds too loose? Was the right version deployed?
6. **Delivery:** did an alert fire yet get dropped in queues, suppression, or SLA delays?

When a defect sits outside the current detector's scope, add a **complementary rule** rather than blindly tightening IQR fences.

## 6. Specificity, FPR, NPV, Accuracy, and F1

### 6.1. Specificity and False Positive Rate

\[
\text{Specificity}=\text{TNR}
=\frac{TN}{TN+FP};
\qquad
\text{FPR}=\frac{FP}{FP+TN}=1-\text{Specificity}.
\]

With TN = 15, FP = 3:

\[
\text{Specificity}=15/18=\boxed{83.33\%};
\quad
\text{FPR}=3/18=\boxed{16.67\%}.
\]

**FPR is the false-alarm rate among truly valid records.** Meanwhile, **FDR=37.50%** is the false-alarm share among **what was alerted**. Their denominators differ sharply:

| Metric | Denominator | Question |
|---|---|---|
| **FDR** | TP + FP = all labeled alerts | How trustworthy are alerts? |
| **FPR** | FP + TN = all truly valid cases | How many valid rows are disrupted? |
| **FNR** | FN + TP = all real defects | How many defects are missed? |

Never display just "false positive rate" without specifying the formula. In business dashboards, "false alarm rate" sometimes refers to FDR; state **full names and numerator/denominator**.

### 6.2. Negative Predictive Value (NPV)

\[
\text{NPV}=\frac{TN}{TN+FN}.
\]

NPV answers: **"among unalerted cases, how many were verified valid?"**

With TN=15, FN=1:

\[
\text{NPV}=15/16=\boxed{93.75\%}.
\]

High NPV does not prove a detector is completely safe. When defects are rare, most data is valid to begin with, keeping NPV high even when recall is poor.

### 6.3. Overall Accuracy and Its Limits Under Class Imbalance

\[
\text{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}.
\]

With TP=5, TN=15, total 24:

\[
\text{Accuracy}=20/24=\boxed{83.33\%}.
\]

If real defects are only **1%**, a detector that **never alerts** achieves ~99% accuracy with **0% recall**. Never pick a detector based on accuracy alone, especially in quality monitoring where most records are normal.

### 6.4. F1 and Balanced Accuracy

F1 balances precision and recall via harmonic mean:

\[
F_1=\frac{2PR}{P+R}
=\frac{2TP}{2TP+FP+FN}.
\]

In the example:

\[
F_1=\frac{10}{10+3+1}
=\boxed{71.43\%}.
\]

Balanced accuracy averages sensitivity across both classes:

\[
\mathrm{BalancedAccuracy}
=\frac{\mathrm{Recall}+\mathrm{Specificity}}{2}.
\]

In the example: \((83.33\%+83.33\%)/2=83.33\%\).

F1 ignores TN directly and **does not measure defect severity**. One FN worth billions of VND can outweigh many FPs costing only minutes of review. Beyond row counts, this lesson therefore measures **impact-weighted recall and risk/cost**.

## 7. A Labeled Dataset: 24 Verified Records and Six Pending

We construct a **synthetic** scenario, not real figures from any organization. WEB and STORE sources already run detector A (current threshold). Alternative B is **more sensitive**, flagging three additional verified rows.

Contract:

- Each row is **one distinct record** in the evaluation snapshot.
- `flag_A=true` means detector A emitted an alert.
- `flag_B=true` means detector B emitted an alert; **B is a superset of A** in this sample dataset.
- `truth_error=true` means **reviewer-verified quality defect**; `false` means verified defect-free; `NULL` means unverified.
- `impact_vnd` is the **verified discrepancy or exposure value** for real defects in the example. It **does not equal realized cash loss**, and is unused for pending rows.
- False positives have `impact_vnd=0` **with respect to quality defects**, yet still incur **review cost**.

### 7.1. WEB Group: 12 Verified Rows

| ID | Alert A | Alert B | Real Defect? | impact_vnd if Defect | A's Classification |
|---|---|---|---|---:|---|
| W01 | Yes | Yes | Yes | 150,000 | TP |
| W02 | Yes | Yes | Yes | 80,000 | TP |
| W03 | Yes | Yes | Yes | 500,000 | TP |
| **W04** | **No** | Yes | **Yes** | **2,500,000** | **FN** |
| W05 | Yes | Yes | No | 0 | FP |
| W06 | Yes | Yes | No | 0 | FP |
| W07 | No | Yes | No | 0 | TN |
| W08 | No | No | No | 0 | TN |
| W09 | No | No | No | 0 | TN |
| W10 | No | No | No | 0 | TN |
| W11 | No | No | No | 0 | TN |
| W12 | No | No | No | 0 | TN |

In WEB, A has **TP=3, FP=2, FN=1, TN=6**. W04 is a special case: row amount may **stay inside IQR fences**, yet document reconciliation caught a duplication or mis-linking causing major discrepancy. Detector B (illustrating an added strategy) catches W04 while falsely alerting on W07.

### 7.2. STORE Group: 12 Verified Rows

| ID | Alert A | Alert B | Real Defect? | impact_vnd if Defect | A's Classification |
|---|---|---|---|---:|---|
| S01 | Yes | Yes | Yes | 40,000 | TP |
| S02 | Yes | Yes | Yes | 200,000 | TP |
| S03 | Yes | Yes | No | 0 | FP |
| S04 | No | Yes | No | 0 | TN |
| S05 | No | No | No | 0 | TN |
| S06 | No | No | No | 0 | TN |
| S07 | No | No | No | 0 | TN |
| S08 | No | No | No | 0 | TN |
| S09 | No | No | No | 0 | TN |
| S10 | No | No | No | 0 | TN |
| S11 | No | No | No | 0 | TN |
| S12 | No | No | No | 0 | TN |

In STORE, A has **TP=2, FP=1, FN=0, TN=9**. B additionally alerts on S04, which labels confirm **valid**.

### 7.3. Six Unlabeled Rows: Never Treat as TN/FP

| ID | Channel | Alert A | Alert B | Status |
|---|---|---|---|---|
| P01 | WEB | Yes | Yes | PENDING_REVIEW |
| P02 | WEB | No | No | PENDING_REVIEW |
| P03 | WEB | Yes | Yes | PENDING_REVIEW |
| P04 | STORE | No | No | PENDING_REVIEW |
| P05 | STORE | Yes | Yes | PENDING_REVIEW |
| P06 | STORE | No | No | PENDING_REVIEW |

There are **30 input observations**: **24 verified** and **6 pending**. Detector A emits **11 total alerts**: 8 verified and 3 pending. There are **19 non-alerts**: 16 verified and 3 pending.

**The TP/FP/FN/TN matrix uses strictly the 24 reliably labeled rows.** Yet **label coverage** KPIs use denominator **30**, and the alerted group specifically must surface the 3 unreviewed alerts.

## 8. Computing Detector A's Matrix and Metrics

Combining both verified channels:

| Channel | TP | FP | FN | TN | Labeled |
|---|---:|---:|---:|---:|---:|
| WEB | 3 | 2 | 1 | 6 | 12 |
| STORE | 2 | 1 | 0 | 9 | 12 |
| **ALL** | **5** | **3** | **1** | **15** | **24** |

### 8.1. Metrics Over 24 Labeled Rows

| Metric | Calculation | Value |
|---|---|---|
| Precision | 5/(5+3) | **62.50%** |
| False discovery rate | 3/(5+3) | **37.50%** |
| Recall/TPR | 5/(5+1) | **83.33%** |
| False negative rate | 1/(5+1) | **16.67%** |
| Specificity/TNR | 15/(15+3) | **83.33%** |
| False positive rate | 3/(3+15) | **16.67%** |
| Negative predictive value | 15/(15+1) | **93.75%** |
| Accuracy | (5+15)/24 | **83.33%** |
| F1 | 10/(10+3+1) | **71.43%** |

**Never interpret 83.33% recall as "caught 83.33% of all production defects"** if those 24 rows were purposively sampled. The accurate statement is **83.33% within the stated verification set**; out-of-sample estimation requires knowing sampling design, coverage, and source/time shifts.

### 8.2. WEB vs. STORE Breakdown

| Channel | Precision | Recall | FPR | Accuracy |
|---|---:|---:|---:|---:|
| WEB | 3/5 = **60.00%** | 3/4 = **75.00%** | 2/8 = **25.00%** | 9/12 = **75.00%** |
| STORE | 2/3 = **66.67%** | 2/2 = **100.00%** | 1/10 = **10.00%** | 11/12 = **91.67%** |
| ALL | **62.50%** | **83.33%** | **16.67%** | **83.33%** |

Do not look at STORE's 100% Recall and declare the detector flawless: **STORE only had two verified defects**. Missing just one more defect shifts recall sharply. Report **label counts, uncertainty bounds, and generalizability**.

### 8.3. Label Coverage

\[
\text{Label coverage}=\frac{24}{30}=\boxed{80.00\%}.
\]

Broken down by detector A's prediction:

\[
\text{Flagged label coverage}=\frac{8}{11}
\approx\boxed{72.73\%}.
\]

\[
\text{Unflagged label coverage}=\frac{16}{19}
\approx\boxed{84.21\%}.
\]

**Three alerts remain inconclusive**; they cannot be called TP or FP. If a team only prioritizes reviewing alerts without sampling unflagged records, FN/TN remain unknown and **recall cannot be reliably estimated**.

## 9. When FNs Are Few in Count Yet Huge in Impact

Detector A missed **just one defect: W04**. Yet W04's verified exposure is **2,500,000 VND**. Detected defects had values:

| Real Defect | Detector A | Verified Impact (VND) |
|---|---|---:|
| W01 | TP | 150,000 |
| W02 | TP | 80,000 |
| W03 | TP | 500,000 |
| W04 | **FN** | **2,500,000** |
| S01 | TP | 40,000 |
| S02 | TP | 200,000 |
| **Total** | 5 TP + 1 FN | **3,470,000** |

Total impact of detected real defects:

\[
I_{TP}=150000+80000+500000+40000+200000
=\boxed{970000\text{ VND}}.
\]

Total impact of missed real defects:

\[
I_{FN}=\boxed{2500000\text{ VND}}.
\]

**Record-based recall** is 83.33%, yet **impact-weighted recall**, weighting by verified impact, is only:

\[
R_{\text{impact}}
=\frac{I_{TP}}{I_{TP}+I_{FN}}
=\frac{970000}{3470000}
\approx\boxed{27.95\%}.
\]

Meaning the detector caught **5/6 defects**, yet those alerted defects cover only **27.95% of verified total impact in the sample**. A single missed defect accounts for **72.05% of impact**.

**Cautious interpretation:**

- This weights by **evidenced impact/exposure assigned in the simulated scenario**.
- It **is not automatically net financial loss, lost revenue, recovered cash, or collectability**.
- Impacts across different defect types may **not be additive** if overlapping: one amount could simultaneously be duplicated and wrong-unit.
- Privacy, legal, or safety failures can be critical even when **no sensible VND figure applies**.

Always report **record-weighted recall** and **impact-weighted recall** together, documenting impact definitions and sources.

### 9.1. Impact Goes Beyond Money

Findings can be prioritized across multiple dimensions:

| Impact Dimension | Question |
|---|---|
| **Financial value** | How much money is misstated or at risk, in which unit? |
| **Downstream reach** | How many reports, invoices, customers, or records consumed the data? |
| **Criticality** | Does it affect settlement, compliance, core operations, or safety? |
| **Detection latency** | How long did the defect persist before detection? |
| **Recoverability** | Does lineage/CDC allow backfill and reconciliation? |
| **Blast radius** | Across how many systems was the defect copied? |
| **Label certainty** | Is evidence verified or still a hypothesis? |
| **Recurrence** | One-off glitch or recurring pipeline bug? |

Do not blindly multiply `severity × likelihood × impact` scores without an explicit scale-conversion policy. A risk matrix with a **rubric, owner, and approval thresholds** is clearer than an arbitrary "risk score".

## 10. Costs of FP and FN: Choosing Thresholds by Impact

**False positives (FP)** and **false negatives (FN)** incur different kinds of costs.

- **FP:** reviewer time, investigation backlog, blocking valid data, pipeline delays, eroded trust.
- **FN:** defective data entering reports/ML/BI, misaccounting, customer harm, SLA/compliance breaches, expensive retroactive fixes.
- **TP:** also incurs review/remediation cost; **detecting does not mean all harm was prevented**.
- **TN:** avoids review cost yet still needs audit sampling to measure FN.

### 10.1. Illustrative Cost Model

Assume the **incremental cost of one FP** is **25,000 VND** (a review-effort proxy), and **FN exposure** serves as a **prioritization proxy**.

\[
C_{\text{proxy}}
=FP\times25000+\sum_{\text{FN}} I_i.
\]

For detector A on the 24 labeled rows:

\[
C_A=3\times25000+2500000
=\boxed{2575000\text{ VND}}.
\]

However, this is strictly a **proxy index to compare options**, not actual loss accounting. It omits TP review costs, avoidability/recoverability, handling time, defect dependencies, and realized impact probabilities. Never treat it as real cash KPIs without an approved financial methodology.

If computing **triage/review cost for every alert** at 25,000 VND per alert, detector A generated **8 labeled alerts** → **200,000 VND** equivalent review load, of which **75,000 VND** stems from three false positives. The two figures serve **different questions** and must never share the same label.

## 11. Option B: Does Reducing Misses Raise False Alarms?

Option B illustrates a **more sensitive** rule. On the **exact same 24 labeled rows**, B additionally flags:

- **W04**: a previously missed real defect → **flips from FN to TP**.
- **W07**: a valid WEB row → **flips from TN to FP**.
- **S04**: a valid STORE row → **flips from TN to FP**.

Ground-truth labels **do not change**.

| Metric | Detector A | Detector B |
|---|---|---|
| TP | 5 | **6** |
| FP | 3 | **5** |
| FN | 1 | **0** |
| TN | 15 | **13** |
| Alerts on 24 labeled rows | 8 | **11** |
| Precision | **62.50%** | **54.55%** |
| Recall | **83.33%** | **100.00%** |
| FPR | **16.67%** | **27.78%** |
| F1 | **71.43%** | **70.59%** |
| Accuracy | **83.33%** | **79.17%** |
| Impact-weighted recall | **27.95%** | **100.00%** |
| FP-cost + missed-impact proxy | **2,575,000 VND** | **125,000 VND** |

**B has slightly lower F1 than A** yet catches the 2,500,000 VND exposure defect. If financial risk weighs heavily and review capacity suffices, B may be preferable. Conversely, if false alarms block legitimate transactions, real FP cost can far exceed 25,000 VND and flip the choice.

**Never pick B solely because it looks good on a small already-seen sample.** Validate on **holdout or fresh unseen data**, segment by source, and measure review load, stability, and label drift over time.

### 11.1. Thresholds, Precision–Recall, and Alert Budgets

With a suspicion score where higher means more anomalous, lower thresholds typically emit **more alerts**. Yet monotonicity holds only when rules compare on **the same data, same score, and same thresholding** without quotas/suppression dropping pairs.

Frame the decision problem as:

\[
\text{Maximize recall of severe defects}
\quad\text{subject to}\quad
\text{alert volume}\le\text{review capacity}.
\]

You can combine:

1. **Hard business rules** for immediately provable critical defects, e.g., `amount<0` where positive is mandatory.
2. **Anomaly scores** for suspicious values needing review.
3. **Fast-track routing** for high-impact exposure even when scores are moderate.
4. **Alert grouping/dedup** so one root cause does not generate thousands of duplicate tickets.
5. **Control sampling** of unalerted records to measure false negatives.

Never lower thresholds without verifying review capacity or when blocking valid data harms more than missing defects.

## 12. Class Imbalance: Why Precision Shifts Even When Recall Stays Constant

In production, real defects are far rarer than in our sample (which had **6/24 = 25%** real defects). Consider a hypothetical system with:

- True defect prevalence **1%**.
- Fixed recall **83.33%**.
- Fixed FPR **16.67%**.

Expected precision by Bayes' rule is:

\[
PPV
=\frac{TPR\cdot\pi}
{TPR\cdot\pi+FPR\cdot(1-\pi)}.
\]

With \(\pi=0.01\):

\[
PPV
\approx\frac{0.8333\times0.01}
{0.8333\times0.01+0.1667\times0.99}
\approx\boxed{4.81\%}.
\]

Meaning **holding conditional rates fixed**, in a population with 1% true defects, most alerts can be false alarms. This is a **hypothetical calculation** illustrating the base-rate effect, **not a production estimate** from 24 sample rows.

Hence:

- **Precision depends on prevalence**; never compare it directly across two sources with vastly different defect rates without context.
- **Recall and FPR** help characterize class-conditional detector behavior, provided cohorts/snapshots stay fixed.
- **Accuracy** can look very high simply by predicting the majority class, even when missing many defects.
- When defects are rare, **precision–recall curves** and **alert volumes** are more informative than overall accuracy.
- When calibrating scores to probabilities, verify **calibration**—never equate raw anomaly scores with verified defect probabilities.

## 13. Severe Pitfall: Reviewing Alerts Only

A common evaluation mistake:

1. Detector flags 1,000 rows.
2. Operators review **only those 1,000 flagged rows**.
3. They find 600 real defects and 400 valid rows.
4. They report `precision=600/1000=60%`, then **assume recall=100%** because "every alert was handled".

The last inference is **false**: we have no idea how many defects hide in **unflagged rows**.

Measuring FN/TN requires an **audited sample from the unalerted region too**, or an independent ground-truth source covering the full scope.

### 13.1. Stratified Sampling With Known Probabilities

Suppose one day has:

- **1,000 flagged** and **10,000 unflagged** rows.
- Randomly sample **100 flagged** for review (10% of the stratum).
- Randomly sample **200 unflagged** for review (2% of the stratum).

In the reviewed sample, suppose:

| Stratum | Real Defect | Valid |
|---|---:|---:|
| 100 sampled flagged | 60 | 40 |
| 200 sampled unflagged | 4 | 196 |

If sampling **within each stratum is representative random** with no missing-label bias, we can **estimate population counts**:

- \(\widehat{TP}=60/0.10=600\).
- \(\widehat{FP}=40/0.10=400\).
- \(\widehat{FN}=4/0.02=200\).
- \(\widehat{TN}=196/0.02=9800\).

From estimated counts:

\[
\widehat{Precision}=600/(600+400)=60\%.
\]

\[
\widehat{Recall}=600/(600+200)=75\%.
\]

These are **design-based estimates**, not a full-population review. With **only four positives in the unflagged sample**, FN/recall variance can be substantial. Disclose **sampling probabilities, sample sizes, confidence intervals**, and key strata such as source, risk tier, and time.

If high-severity items are oversampled or reviewers pick convenient cases without proper weights, **simple scaling above is invalid**.

### 13.2. General Weighted Formula

With known sampling probabilities \(p_i>0\), inverse-probability weights \(\,w_i=1/p_i\) estimate cell counts:

\[
\widehat{TP}=\sum_{i\in\text{sample}}
w_i\,\mathbf{1}\{\hat y_i=1,y_i=1\},
\]

and similarly for FP, FN, and TN. This is **inverse-probability weighting**; operations must watch **non-random missingness, extreme weights, and estimator variance**.

**Crucial:** if reviewers cherry-pick "suspicious-looking" rows inside strata, selection probability depends on unmodeled features and estimates break. Enforce a **documented sampling policy** and independent label audits.

## 14. PostgreSQL: Creating a Reproducible Evaluation Dataset

Examples use a **TEMP table** in **one PostgreSQL session** without touching production. The illustrative dataset has 30 rows, two detector versions, reviewer labels, and VND impact values.

~~~sql
CREATE TEMP TABLE dq_demo_alert_review (
    record_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL CHECK (channel IN ('WEB', 'STORE')),
    flag_a BOOLEAN NOT NULL,
    flag_b BOOLEAN NOT NULL,
    truth_error BOOLEAN,
    impact_vnd BIGINT,
    review_status TEXT NOT NULL
        CHECK (review_status IN ('VERIFIED', 'PENDING')),
    CHECK (NOT flag_a OR flag_b),
    CHECK (
        (
            review_status = 'VERIFIED'
            AND truth_error IS NOT NULL
            AND (
                (truth_error IS TRUE AND impact_vnd > 0)
                OR (truth_error IS FALSE AND impact_vnd = 0)
            )
        )
        OR (
            review_status = 'PENDING'
            AND truth_error IS NULL
            AND impact_vnd IS NULL
        )
    )
);

INSERT INTO dq_demo_alert_review
(record_id,channel,flag_a,flag_b,truth_error,
 impact_vnd,review_status)
VALUES
('W01','WEB',TRUE,TRUE,TRUE,150000,'VERIFIED'),
('W02','WEB',TRUE,TRUE,TRUE,80000,'VERIFIED'),
('W03','WEB',TRUE,TRUE,TRUE,500000,'VERIFIED'),
('W04','WEB',FALSE,TRUE,TRUE,2500000,'VERIFIED'),
('W05','WEB',TRUE,TRUE,FALSE,0,'VERIFIED'),
('W06','WEB',TRUE,TRUE,FALSE,0,'VERIFIED'),
('W07','WEB',FALSE,TRUE,FALSE,0,'VERIFIED'),
('W08','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),
('W09','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),
('W10','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),
('W11','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),
('W12','WEB',FALSE,FALSE,FALSE,0,'VERIFIED'),

('S01','STORE',TRUE,TRUE,TRUE,40000,'VERIFIED'),
('S02','STORE',TRUE,TRUE,TRUE,200000,'VERIFIED'),
('S03','STORE',TRUE,TRUE,FALSE,0,'VERIFIED'),
('S04','STORE',FALSE,TRUE,FALSE,0,'VERIFIED'),
('S05','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S06','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S07','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S08','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S09','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S10','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S11','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),
('S12','STORE',FALSE,FALSE,FALSE,0,'VERIFIED'),

('P01','WEB',TRUE,TRUE,NULL,NULL,'PENDING'),
('P02','WEB',FALSE,FALSE,NULL,NULL,'PENDING'),
('P03','WEB',TRUE,TRUE,NULL,NULL,'PENDING'),
('P04','STORE',FALSE,FALSE,NULL,NULL,'PENDING'),
('P05','STORE',TRUE,TRUE,NULL,NULL,'PENDING'),
('P06','STORE',FALSE,FALSE,NULL,NULL,'PENDING');
~~~

**Constraint check:** `truth_error=NULL` is restricted to PENDING rows. Verified rows cannot lack labels; if `truth_error=false`, defect impact equals 0 in the synthetic dataset. This prevents confusing NULL with FALSE at ingest.

In real systems, `impact_vnd` might remain unverified even after a defect label is set; **never force impact=0** then. Include **`impact_status=UNKNOWN`**, evidence tiers, and report **impact measurement coverage** separately. The constraint above serves strictly an **example where all real defects have verified impact values**.

### 14.1. Tagging Each Cell on Verified Rows

~~~sql
SELECT
    record_id, channel, flag_a, truth_error,
    impact_vnd,
    CASE
        WHEN flag_a AND truth_error THEN 'TP'
        WHEN flag_a AND NOT truth_error THEN 'FP'
        WHEN NOT flag_a AND truth_error THEN 'FN'
        ELSE 'TN'
    END AS confusion_cell
FROM dq_demo_alert_review
WHERE review_status = 'VERIFIED'
ORDER BY channel, record_id;
~~~

Notable rows:

| record_id | flag_a | truth_error | confusion_cell |
|---|---|---|---|
| W04 | FALSE | TRUE | **FN** |
| W05 | TRUE | FALSE | **FP** |
| W06 | TRUE | FALSE | **FP** |
| S03 | TRUE | FALSE | **FP** |
| W01/W02/W03/S01/S02 | TRUE | TRUE | **TP** |
| Remaining VERIFIED rows | FALSE | FALSE | **TN** |

Never let `truth_error=NULL` flow through that `CASE` into `ELSE TN`: SQL three-valued logic makes `UNKNOWN` not TRUE, causing `ELSE` to misassign rows. The query filters **`review_status='VERIFIED'` and schema constraints ensure non-NULL truth**.

## 15. PostgreSQL: Matrix, Precision, Recall, FPR, FNR, F1

The query uses `GROUP BY ROLLUP(channel)` to compute **WEB, STORE, and ALL** together. `GROUPING(channel)=1` identifies the subtotal row without colliding with any real channel value.

~~~sql
WITH verified AS (
    SELECT *
    FROM dq_demo_alert_review
    WHERE review_status = 'VERIFIED'
),
matrix AS (
    SELECT
        CASE WHEN GROUPING(channel) = 1
             THEN 'ALL' ELSE channel END AS segment,
        COUNT(*) AS verified_n,
        COUNT(*) FILTER (
            WHERE flag_a AND truth_error
        ) AS tp,
        COUNT(*) FILTER (
            WHERE flag_a AND NOT truth_error
        ) AS fp,
        COUNT(*) FILTER (
            WHERE NOT flag_a AND truth_error
        ) AS fn,
        COUNT(*) FILTER (
            WHERE NOT flag_a AND NOT truth_error
        ) AS tn
    FROM verified
    GROUP BY ROLLUP(channel)
)
SELECT
    segment, verified_n, tp, fp, fn, tn,
    ROUND(100.0 * tp / NULLIF(tp + fp, 0), 2)
        AS precision_pct,
    ROUND(100.0 * tp / NULLIF(tp + fn, 0), 2)
        AS recall_pct,
    ROUND(100.0 * fp / NULLIF(fp + tn, 0), 2)
        AS fpr_pct,
    ROUND(100.0 * fn / NULLIF(tp + fn, 0), 2)
        AS fnr_pct,
    ROUND(100.0 * tn / NULLIF(tn + fp, 0), 2)
        AS specificity_pct,
    ROUND(100.0 * tn / NULLIF(tn + fn, 0), 2)
        AS npv_pct,
    ROUND(100.0 * (tp + tn)
        / NULLIF(verified_n, 0), 2)
        AS accuracy_pct,
    ROUND(100.0 * (2.0 * tp)
        / NULLIF(2 * tp + fp + fn, 0), 2)
        AS f1_pct
FROM matrix
ORDER BY
    CASE WHEN segment = 'ALL' THEN 2 ELSE 1 END,
    segment;
~~~

Core results:

| segment | verified_n | tp | fp | fn | tn | precision_pct | recall_pct | fpr_pct | f1_pct |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| STORE | 12 | 2 | 1 | 0 | 9 | 66.67 | 100.00 | 10.00 | 80.00 |
| WEB | 12 | 3 | 2 | 1 | 6 | 60.00 | 75.00 | 25.00 | 66.67 |
| ALL | 24 | 5 | 3 | 1 | 15 | 62.50 | 83.33 | 16.67 | 71.43 |

`NULLIF(denominator,0)` keeps rates **N/A** when no valid denominator exists. Never replace NULL with 0 or 100 without policy backing, as those represent different statistical claims.

### 15.1. Label Coverage Split by Flagged vs. Unflagged

~~~sql
SELECT
    COUNT(*) AS all_records,
    COUNT(*) FILTER (
        WHERE review_status = 'VERIFIED'
    ) AS verified_records,
    COUNT(*) FILTER (
        WHERE review_status = 'PENDING'
    ) AS pending_records,
    COUNT(*) FILTER (
        WHERE flag_a
    ) AS flagged_a_all,
    COUNT(*) FILTER (
        WHERE flag_a
          AND review_status = 'VERIFIED'
    ) AS flagged_a_verified,
    COUNT(*) FILTER (
        WHERE NOT flag_a
    ) AS unflagged_a_all,
    COUNT(*) FILTER (
        WHERE NOT flag_a
          AND review_status = 'VERIFIED'
    ) AS unflagged_a_verified,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE review_status = 'VERIFIED'
        ) / NULLIF(COUNT(*),0), 2
    ) AS overall_label_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE flag_a AND review_status = 'VERIFIED'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE flag_a
        ),0), 2
    ) AS flagged_label_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE NOT flag_a AND review_status = 'VERIFIED'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE NOT flag_a
        ),0), 2
    ) AS unflagged_label_coverage_pct
FROM dq_demo_alert_review;
~~~

Results:

| all_records | verified_records | pending_records | flagged_a_all | flagged_a_verified | unflagged_a_all | unflagged_a_verified | overall_label_coverage_pct | flagged_label_coverage_pct | unflagged_label_coverage_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 | 24 | 6 | 11 | 8 | 19 | 16 | 80.00 | 72.73 | 84.21 |

Real review programs should also report `label_age`, `review_pending_over_sla`, and pending breakdowns by **source, threshold, alert type, and severity**. If labels arrive systematically late, KPIs on recent cohorts may not yet be stable.

## 16. PostgreSQL: Measuring Impact and Comparing Two Detectors

### 16.1. Impact-Weighted Recall

~~~sql
WITH impact AS (
    SELECT
        COALESCE(SUM(impact_vnd) FILTER (
            WHERE truth_error AND flag_a
        ),0)::NUMERIC AS captured_impact_vnd,
        COALESCE(SUM(impact_vnd) FILTER (
            WHERE truth_error AND NOT flag_a
        ),0)::NUMERIC AS missed_impact_vnd
    FROM dq_demo_alert_review
    WHERE review_status = 'VERIFIED'
)
SELECT
    captured_impact_vnd,
    missed_impact_vnd,
    captured_impact_vnd + missed_impact_vnd
        AS verified_total_impact_vnd,
    ROUND(
        100.0 * captured_impact_vnd
        / NULLIF(
            captured_impact_vnd + missed_impact_vnd, 0
        ),2
    ) AS impact_weighted_recall_pct
FROM impact;
~~~

Results:

| captured_impact_vnd | missed_impact_vnd | verified_total_impact_vnd | impact_weighted_recall_pct |
|---:|---:|---:|---:|
| **970000** | **2500000** | **3470000** | **27.95** |

Since only **real defects'** impacts are summed, the three FPs contribute neither to numerator nor denominator of impact recall. They still incur **investigation cost** under a separate metric.

### 16.2. A/B Comparison on the Same Label Set

Using `CROSS JOIN LATERAL ... VALUES` unpivots both flag columns into **two variants per record** without duplicating tables:

~~~sql
WITH predictions AS (
    SELECT
        r.record_id, r.truth_error, r.impact_vnd,
        p.variant, p.flagged
    FROM dq_demo_alert_review AS r
    CROSS JOIN LATERAL (
        VALUES
            ('A'::TEXT, r.flag_a),
            ('B'::TEXT, r.flag_b)
    ) AS p(variant, flagged)
    WHERE r.review_status = 'VERIFIED'
),
matrix AS (
    SELECT
        variant,
        COUNT(*) FILTER (
            WHERE flagged AND truth_error
        ) AS tp,
        COUNT(*) FILTER (
            WHERE flagged AND NOT truth_error
        ) AS fp,
        COUNT(*) FILTER (
            WHERE NOT flagged AND truth_error
        ) AS fn,
        COUNT(*) FILTER (
            WHERE NOT flagged AND NOT truth_error
        ) AS tn,
        COALESCE(SUM(impact_vnd) FILTER (
            WHERE flagged AND truth_error
        ),0)::NUMERIC AS caught_vnd,
        COALESCE(SUM(impact_vnd) FILTER (
            WHERE NOT flagged AND truth_error
        ),0)::NUMERIC AS missed_vnd
    FROM predictions
    GROUP BY variant
)
SELECT
    variant, tp, fp, fn, tn,
    ROUND(100.0 * tp / NULLIF(tp+fp,0),2)
        AS precision_pct,
    ROUND(100.0 * tp / NULLIF(tp+fn,0),2)
        AS recall_pct,
    ROUND(100.0 * (2.0*tp)
        / NULLIF(2*tp+fp+fn,0),2) AS f1_pct,
    ROUND(100.0 * caught_vnd
        / NULLIF(caught_vnd+missed_vnd,0),2)
        AS weighted_recall_pct,
    (25000 * fp + missed_vnd)
        AS illustrative_cost_proxy_vnd
FROM matrix
ORDER BY variant;
~~~

Results:

| variant | TP | FP | FN | TN | precision_pct | recall_pct | f1_pct | weighted_recall_pct | illustrative_cost_proxy_vnd |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A** | 5 | 3 | 1 | 15 | 62.50 | 83.33 | 71.43 | 27.95 | 2575000 |
| **B** | 6 | 5 | 0 | 13 | 54.55 | 100.00 | 70.59 | 100.00 | 125000 |

**Interpretation boundary:** detector B was designed illustratively on the same labeled dataset; this does not prove B outperforms A in the real world. FN exposure does not automatically equal cash savable via early detection. Deployment decisions require **holdouts, representative samples, real operational costs, review SLAs, and formal sign-off**.

### 16.3. Storing Versioned Results Instead of Overwriting

When production updates `alert_rule_version` or `label_policy_version`, store:

~~~text
evaluation_id: dq-anomaly-eval-20261210-01
dataset_id: orders-2026-12-09
data_snapshot_id: source-snapshot-20261210T1200
alert_rule_version: anomaly-detector-A-v1
label_policy_version: confirmed-dq-error-v1
label_snapshot_id: review-snapshot-20261210T1200
business_timezone: Asia/Ho_Chi_Minh
evaluated_at: 2026-12-10T12:00:00+07:00
total_rows: 30
verified_rows: 24
pending_rows: 6
tp: 5
fp: 3
fn: 1
tn: 15
verified_impact_caught_vnd: 970000
verified_impact_missed_vnd: 2500000
review_cost_model_version: fp-review-25000-demo
evaluation_status: PROVISIONAL
~~~

This is an **illustrative metadata example**, not YAML to commit into a repository. `evaluation_status=PROVISIONAL` reflects the 6 unlabeled rows; per contract, provisional metrics may still publish with interpretation caveats. As more labels are verified, emit a **new evaluation version** while keeping prior versions to explain trends.

## 17. Java 17: Computing Cells and Metrics Without Treating Pending as TN

The program reproduces all **30 synthetic rows**. It uses boxed `Boolean` for ground truth so pending rows hold `null`; `impactVnd` is populated only when labels are verified.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.function.Predicate;

public final class AnomalyAlertEvaluation {
    record Example(
        String id, String channel,
        boolean flagA, boolean flagB,
        Boolean truthError, Long impactVnd
    ) {}

    record Stats(
        int tp, int fp, int fn, int tn,
        long caughtImpact, long missedImpact
    ) {
        int verified() {
            return tp + fp + fn + tn;
        }
    }

    static Example known(
        String id, String channel,
        boolean flagA, boolean flagB,
        boolean error, long impact
    ) {
        if ((error && impact <= 0)
                || (!error && impact != 0)) {
            throw new IllegalArgumentException(
                "Inconsistent verified impact");
        }
        return new Example(
            id, channel, flagA, flagB, error, impact);
    }

    static Example pending(
        String id, String channel,
        boolean flagA, boolean flagB
    ) {
        return new Example(
            id, channel, flagA, flagB, null, null);
    }

    static Stats evaluate(
        List<Example> input, Predicate<Example> detector,
        String cohort
    ) {
        int tp = 0, fp = 0, fn = 0, tn = 0;
        long caught = 0, missed = 0;

        for (Example row : input) {
            if (!cohort.equals("ALL")
                    && !cohort.equals(row.channel())) {
                continue;
            }
            if (row.truthError() == null) {
                continue; // NEVER assign pending to TN/FP.
            }
            boolean flagged = detector.test(row);
            boolean error = row.truthError();
            if (flagged && error) {
                tp++;
                caught += row.impactVnd();
            } else if (flagged) {
                fp++;
            } else if (error) {
                fn++;
                missed += row.impactVnd();
            } else {
                tn++;
            }
        }
        return new Stats(tp, fp, fn, tn, caught, missed);
    }

    static String pct(double numerator, double denominator) {
        if (denominator == 0.0) return "N/A";
        return String.format(
            Locale.ROOT, "%.2f%%",
            100.0 * numerator / denominator);
    }

    static void print(String name, Stats s) {
        long proxyCost =
            25_000L * s.fp() + s.missedImpact();
        System.out.printf(
            Locale.ROOT,
            "%s n=%d TP=%d FP=%d FN=%d TN=%d "
                + "precision=%s recall=%s FPR=%s "
                + "F1=%s impact_recall=%s proxy_cost=%d%n",
            name, s.verified(),
            s.tp(), s.fp(), s.fn(), s.tn(),
            pct(s.tp(), s.tp() + s.fp()),
            pct(s.tp(), s.tp() + s.fn()),
            pct(s.fp(), s.fp() + s.tn()),
            pct(2.0*s.tp(), 2.0*s.tp()+s.fp()+s.fn()),
            pct(s.caughtImpact(),
                s.caughtImpact() + s.missedImpact()),
            proxyCost);
    }

    public static void main(String[] args) {
        List<Example> rows = List.of(
            known("W01","WEB",true,true,true,150000),
            known("W02","WEB",true,true,true,80000),
            known("W03","WEB",true,true,true,500000),
            known("W04","WEB",false,true,true,2500000),
            known("W05","WEB",true,true,false,0),
            known("W06","WEB",true,true,false,0),
            known("W07","WEB",false,true,false,0),
            known("W08","WEB",false,false,false,0),
            known("W09","WEB",false,false,false,0),
            known("W10","WEB",false,false,false,0),
            known("W11","WEB",false,false,false,0),
            known("W12","WEB",false,false,false,0),

            known("S01","STORE",true,true,true,40000),
            known("S02","STORE",true,true,true,200000),
            known("S03","STORE",true,true,false,0),
            known("S04","STORE",false,true,false,0),
            known("S05","STORE",false,false,false,0),
            known("S06","STORE",false,false,false,0),
            known("S07","STORE",false,false,false,0),
            known("S08","STORE",false,false,false,0),
            known("S09","STORE",false,false,false,0),
            known("S10","STORE",false,false,false,0),
            known("S11","STORE",false,false,false,0),
            known("S12","STORE",false,false,false,0),

            pending("P01","WEB",true,true),
            pending("P02","WEB",false,false),
            pending("P03","WEB",true,true),
            pending("P04","STORE",false,false),
            pending("P05","STORE",true,true),
            pending("P06","STORE",false,false)
        );

        long verified = rows.stream()
            .filter(r -> r.truthError() != null).count();
        long flaggedA = rows.stream()
            .filter(Example::flagA).count();
        long verifiedFlaggedA = rows.stream()
            .filter(r -> r.flagA()
                && r.truthError() != null).count();
        long unflaggedA = rows.size() - flaggedA;
        long verifiedUnflaggedA = verified - verifiedFlaggedA;

        System.out.printf(
            Locale.ROOT,
            "all=%d verified=%d pending=%d "
                + "label_coverage=%s "
                + "flagged_label_coverage=%s "
                + "unflagged_label_coverage=%s%n",
            rows.size(), verified, rows.size()-verified,
            pct(verified, rows.size()),
            pct(verifiedFlaggedA, flaggedA),
            pct(verifiedUnflaggedA, unflaggedA));

        print("WEB/A",
            evaluate(rows, Example::flagA, "WEB"));
        print("STORE/A",
            evaluate(rows, Example::flagA, "STORE"));
        print("ALL/A",
            evaluate(rows, Example::flagA, "ALL"));
        print("ALL/B",
            evaluate(rows, Example::flagB, "ALL"));
    }
}
~~~

Key output:

~~~text
all=30 verified=24 pending=6 label_coverage=80.00% flagged_label_coverage=72.73% unflagged_label_coverage=84.21%
WEB/A n=12 TP=3 FP=2 FN=1 TN=6 precision=60.00% recall=75.00% FPR=25.00% F1=66.67% impact_recall=22.60% proxy_cost=2550000
STORE/A n=12 TP=2 FP=1 FN=0 TN=9 precision=66.67% recall=100.00% FPR=10.00% F1=80.00% impact_recall=100.00% proxy_cost=25000
ALL/A n=24 TP=5 FP=3 FN=1 TN=15 precision=62.50% recall=83.33% FPR=16.67% F1=71.43% impact_recall=27.95% proxy_cost=2575000
ALL/B n=24 TP=6 FP=5 FN=0 TN=13 precision=54.55% recall=100.00% FPR=27.78% F1=70.59% impact_recall=100.00% proxy_cost=125000
~~~

For WEB, caught impact is **730,000 VND** and missed impact is **2,500,000 VND**, giving weighted recall = \(730000/3230000\approx22.60\%\). Verify sums and impact definitions before using this metric to drive operational decisions.

### 17.1. Limitations of the Sample Program

- Evaluates a **synthetic labeled set**; omits anomaly-score/IQR calculation and automated ground-truth ingestion.
- `Boolean truthError` uses `null` for pending labels; production needs `review_status`, `reviewer`, `evidence_ref`, `label_snapshot`, and defect-definition version.
- `impactVnd` is `long` assuming whole VND; multi-currency/fractional money needs currency, unit, `BigDecimal`, and conversion rules.
- Code does not apply stratified sample weights. Never treat results from an alert-biased review sample as population-representative without a sampling design.
- Do not tune threshold B after looking at labels and then publish metrics on that same set as **independent validation**.
- If cohorts differ in defect types, units, or impact, stratify properly before comparing metrics.

## 18. Assessing Impact Magnitude and Triage Priority

A detector typically emits **many alert types**: unusual values, sudden volume shifts, duplicate records, missing partitions, broken foreign-key relations, stale updates. Not all types can be valued by the **same monetary amount**.

### 18.1. An Explainable Prioritization Model

Each finding can carry:

| Criterion | Illustrative Example | How Used |
|---|---|---|
| **Business severity** | CRITICAL/HIGH/MEDIUM/LOW | Data owner approves based on impact |
| **Confirmed vs. suspected** | VERIFIED_ERROR/PENDING | Distinguishes fact from hypothesis |
| **Financial exposure** | 2,500,000 VND | Quantifies measurable portion |
| **Downstream reach** | 3 reports, 2 systems | Measures propagation scope |
| **Age** | 18 hours undetected | Investigation timeliness |
| **Reversibility** | Backfillable from CDC | Prioritizes handling and recovery path |
| **Affected people/entities** | 80 customers | Avoids reducing everything to money |
| **Legal/regulatory impact** | Mandatory notification or evidence retention | May prioritize despite small monetary amounts |
| **Confidence/label coverage** | 20% of alerts still lack docs | Manages uncertainty |

**FP impact:** is not simply 0 just because data is error-free. A false alert can block valid transactions, delay SLAs, or trigger wrong operator actions. Fully costing FPs requires measuring **handling time, held rows, latency, and indirect harm** where evidenced.

**FN impact:** compounds over time. A formula bug corrupting 1,000 rows/day for 10 days multiplies FN rows, affected customers, and broken reports from **a single root cause**. Separate **finding counts**, **record counts**, **root-cause incident counts**, and **downstream entity counts**.

### 18.2. Do Not Double-Count Impact

Suppose one order is **double-ingested** and also flagged by an **amount outlier** check. Two detectors emit two findings for one source bug. Summing `impact_vnd` twice per finding **inflates impact** on dashboards.

Use `incident_id`, `business_key`, `root_cause_id`, and **finding dedup/correlation** rules. Measure impact at the **right grain** (transaction, invoice, customer, or reporting period), then sum only non-overlapping amounts/entities.

## 19. Precision–Recall When Labels Arrive Late and Data Evolves

An alert raised at 10:00 may wait until 16:00 for reconciliation to confirm TP/FP. An unalerted defect may be caught **days later** during an audit. Evaluating at 10:30 shows far more incomplete labels than at 17:00.

Track two axes:

- **Event/evaluation time:** when data and detector were observed, under fixed rule version and snapshot.
- **Label time:** when reviewers reached conclusions, including evidence and approval timestamps.

Metrics should persist:

| Field | Purpose |
|---|---|
| `data_snapshot_id` | Reproduces the data the detector saw |
| `detector_version`, `threshold_version` | Identifies which rules fired |
| `evaluation_at` | Detector execution timestamp |
| `label_snapshot_id`, `labeled_at` | Tracks which labels existed |
| `label_policy_version` | Defect definition at evaluation time |
| `review_due_at`, `review_status` | Monitors delayed labels |
| `evidence_ref`, `approved_by` | Proves conclusions are sourced |
| `result_version` | Prevents silent overwrites of old outcomes |
| `cohort`, `sampling_probability` | Documents evaluation scope and weights |
| `impact_method_version` | Keeps impact calculations consistent |

If a correction arrives after period close, retain **evaluation v1** at the original as-of and emit an explained **evaluation v2**. Never use future labels to pretend the detector knew about defects back then. Conversely, during post-hoc audits, later-verified labels may evaluate past predictions **provided `label as-of` is stated** and those labels were never used to make the original predictions.

## 20. Dashboards and Alerts for the Detector Itself

Beyond per-record rates, monitor **detection-system health**:

| KPI | Suggested Formula | Alert Worth Watching |
|---|---|---|
| **Alert volume** | Flagged records/pairs per day | Burst from source schema changes |
| **Verified precision** | TP/(TP+FP) on labeled set | Drops as false alarms rise |
| **Verified recall** | TP/(TP+FN) on audited set | Misses climb, especially in high-risk groups |
| **FPR/FNR** | FP/(FP+TN), FN/(FN+TP) | Separates false-alarm vs. miss drivers |
| **Label coverage** | VERIFIED/total scope | Distrust metrics when pending is high |
| **Unflagged audit coverage** | Reviewed non-alerts / total non-alerts | Prevents blindness to FNs |
| **Impact-weighted recall** | TP impact / (TP+FN) impact | One big FN can dominate averages |
| **Review backlog** | Pending alerts by age and SLA | Review timeliness |
| **Alert handling time** | Time from flag to disposition | Operator capacity |
| **False-alert operational cost** | Evidenced FP cost | Do not equate with FP count |
| **Population drift** | Quantiles, true defect rate, cohort mix | Old thresholds may go stale |
| **Duplicate finding rate** | Same-root-cause findings / total findings | Prevents inflating incident counts |
| **Downstream error exposure** | Affected value/entities per incident | Prioritizes real consequences |

**Sample alerts (not default thresholds):**

- **CRITICAL:** post-hoc audit uncovers a material FN in a regulated/financial group.
- **HIGH:** recall in a sensitive cohort drops significantly vs. sufficiently sized holdout/baseline.
- **WARNING:** verified precision drops sharply while alert backlog rises.
- **UNKNOWN:** most labels are incomplete, sampling policy is missing, or labels conflict.

Set alert thresholds per **risk contracts and handling capacity**, not one universal ratio. A dashboard boasting high precision while lacking unflagged labels can still miss a huge FN incident.

## 21. Workflow for Handling an Alert or a Missed Defect

~~~mermaid
flowchart TD
    A["Data snapshot + detector version"] --> B["Emit alerts / non-alerts"]
    B --> C["Sample reviews: both flagged and unflagged"]
    C --> D["Independent verification + evidence"]
    D --> E{"Labels sufficient?"}
    E -- "Not yet" --> U["PENDING / UNKNOWN; monitor SLA"]
    E -- "Yes" --> F["Assign TP, FP, FN, or TN"]
    F --> G["Compute metrics by source, cohort, rule"]
    G --> H["Measure impact, review cost, downstream reach"]
    H --> I{"Real defect needing correction?"}
    I -- "Yes" --> J["Record correction with provenance + backfill"]
    I -- "No" --> K["Close review / record accepted anomaly"]
    J --> L["Review thresholds and regression tests"]
    K --> L
    U --> M["Update label snapshot when evidence arrives"]
    L --> N["Publish metrics/result_version + audit"]
    M --> N
~~~

A single review cycle should follow:

1. **Capture original prediction:** rule, threshold, score, input version, timestamp, and baseline group.
2. **Gather independent evidence:** source business data, contracts, transaction logs, documents, reconciliation.
3. **Assign label and reason:** real defect, valid, or inconclusive.
4. **Measure impact at the right grain:** no double counting, with units, scope, and certainty.
5. **Fix the true root cause:** corrections with lineage rather than deleting legitimate outliers.
6. **Evaluate FNs in unflagged records:** sample verifiable records rather than watching only the alert queue.
7. **Trial new detector variants:** keep identical snapshots and holdout labels; report precision/recall/impact/trade-offs.
8. **Approve rollout or rollback:** record version, alert budget, SLAs, and monitoring rules.
9. **Recompute post-correction:** persist evaluation versions and point to superseded outcomes.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating outliers as true defects | Inflates FP, corrupts valid data | Define label contract + evidence |
| Reviewing alerts only | Blind to FN/TN, illusory recall | Sample non-alerts too |
| Treating pending as defect-free | Inflates TN, skews metrics | Record UNKNOWN/PENDING outside matrix |
| Confusing FPR with FDR | Misleading dashboards | Publish numerators/denominators |
| Using accuracy when defects are rare | Never-alert detector looks great | Precision, recall, FPR/FNR, and base rate |
| Ignoring impact | One giant FN masked by small TPs | Weighted recall + risk review |
| Setting FP cost to 0 | Overlooks review load and wrongful blocks | Track review cost and latency |
| Summing impact across duplicate findings | Exaggerates damage | Deduplicate by incident/business grain |
| Summing impacts across incompatible units | Meaningless risk scores | Policy-backed conversion or multi-axis reporting |
| Tuning thresholds on test sets and reporting test scores | Overfitting / selection bias | Separate validation and independent holdout |
| Ignoring source breakdowns | Small-source defects hidden | Segment by source/cohort |
| Comparing metrics across changed label policies | Artificial trends | Version labels/detectors/snapshots |
| Reporting precision without label coverage | Delayed reviews make numbers look good | Report coverage, pending age, review SLA |
| Treating defects outside IQR scope as threshold issues | Raises FPs while still missing duplicates/gaps | Combine rules per quality dimension |
| Editing raw data to "pass the detector" | Destroys accuracy/provenance | Evidenced corrections, preserve raw |
| Using post-as-of labels for earlier predictions | Look-ahead bias | Separate prediction snapshots from label snapshots |

## 23. Practice Exercises

An operations team evaluates detector **ANOM-01** on **40 reviewer-verified records** split into two groups:

| Group | TP | FP | FN | TN |
|---|---:|---:|---:|---:|
| **X** | 4 | 3 | 1 | 12 |
| **Y** | 2 | 6 | 3 | 9 |
| **Total** | **6** | **9** | **4** | **21** |

There are also **10 PENDING records** lacking labels, excluded from the table above. The team wants to know if the detector is ready for release.

Assume **verified** impact across the 10 real defects in the 40 rows:

| Scope | Impact of Detected Defects | Impact of Missed Defects |
|---|---:|---:|
| **X** | 500,000 VND | **4,000,000 VND** |
| **Y** | 300,000 VND | **700,000 VND** |
| **Total** | **800,000 VND** | **4,700,000 VND** |

Assume an incremental FP cost of **20,000 VND** for the exercise; this is a **proxy model**, not realized losses.

### Questions

1. Compute **precision, recall, FPR, FNR, specificity, F1, accuracy, and NPV** for group X.
2. Compute the same metrics for group Y.
3. Compute **precision, recall, FPR, FNR, F1, and accuracy** across all 40 verified records.
4. Compute **label coverage** if the full scope has 50 records with 10 pending.
5. Compute **impact-weighted recall** across verified defects in both groups combined.
6. Compute proxy cost \(=FP\times20,000+\sum I_{FN}\) for both groups combined.
7. Which group has lower recall? Which has larger FN exposure? Can prioritization rely solely on recall?
8. If only the **15 flagged records** in the verified group were reviewed, could recall across the 40 records be computed?
9. A new detector raises TP from 6 to 8 by catching **two FN defects**, yet creates **four extra FPs** on the same 40 rows. Compute the new TP, FP, FN, TN, precision, and recall.
10. If one of the two newly caught FNs carried huge impact, what metric besides F1 should be tracked?
11. List at least **eight metadata fields** needed to reproduce an evaluation after a backfill or threshold update.
12. Describe a sampling design to detect defects in the unalerted group without review bias.
13. When an alert is verified valid despite diverging from the distribution, should we edit the raw data or update/record rules—and how?

### 23.1. Suggested Answers

**Group X:** 5 real defects and 15 valid cases across 20 records.

- Precision \(=4/(4+3)=\boxed{57.14\%}\).
- Recall \(=4/(4+1)=\boxed{80.00\%}\).
- FPR \(=3/(3+12)=\boxed{20.00\%}\).
- FNR \(=1/(4+1)=\boxed{20.00\%}\).
- Specificity \(=12/(12+3)=\boxed{80.00\%}\).
- F1 \(=8/(8+3+1)=\boxed{66.67\%}\).
- Accuracy \(=(4+12)/20=\boxed{80.00\%}\).
- NPV \(=12/(12+1)\approx\boxed{92.31\%}\).

**Group Y:** 5 real defects and 15 valid cases across 20 records.

- Precision \(=2/(2+6)=\boxed{25.00\%}\).
- Recall \(=2/(2+3)=\boxed{40.00\%}\).
- FPR \(=6/(6+9)=\boxed{40.00\%}\).
- FNR \(=3/(2+3)=\boxed{60.00\%}\).
- Specificity \(=9/(9+6)=\boxed{60.00\%}\).
- F1 \(=4/(4+6+3)\approx\boxed{30.77\%}\).
- Accuracy \(=(2+9)/20=\boxed{55.00\%}\).
- NPV \(=9/(9+3)=\boxed{75.00\%}\).

**All 40 verified:**

\[
TP=6,\ FP=9,\ FN=4,\ TN=21.
\]

- Precision \(=6/15=\boxed{40.00\%}\).
- Recall \(=6/10=\boxed{60.00\%}\).
- FPR \(=9/30=\boxed{30.00\%}\).
- FNR \(=4/10=\boxed{40.00\%}\).
- F1 \(=12/(12+9+4)=\boxed{48.00\%}\).
- Accuracy \(=(6+21)/40=\boxed{67.50\%}\).
- Label coverage \(=40/50=\boxed{80.00\%}\).

**Impact and cost:**

\[
\text{Impact recall}
=\frac{800000}{800000+4700000}
=\frac{800000}{5500000}
\approx\boxed{14.55\%}.
\]

\[
C_{\text{proxy}}=9\times20000+4700000
=\boxed{4880000\text{ VND}}.
\]

Group **Y** has lower recall (40% vs. 80%), yet group **X** has larger FN exposure (4,000,000 vs. 700,000 VND). You cannot prioritize by recall alone; also consider **impact, defect age, root cause, recoverability, and review cost**.

**Question 8:** No. Reviewing **only flagged** rows estimates precision (over labeled alerts), yet cannot verify FN/TN among unflagged rows, leaving recall unknown.

**Question 9:** Two FNs become TPs and four TNs become FPs:

\[
TP'=8,\quad FP'=13,\quad FN'=2,\quad TN'=17.
\]

New precision \(=8/(8+13)=\boxed{38.10\%}\); new recall \(=8/(8+2)=\boxed{80.00\%}\). Recall rises while precision drops; weigh the impact of the two rescued FNs against the four added FPs.

**Question 10:** Also track **impact-weighted recall**, detected/missed discrepancy amounts, severity, detection latency, and downstream affected rows. A small number of FNs can still be critically severe.

**Question 11:** Examples: `run_id`, `data_snapshot_id`, `record_id`, `source_system`, `cohort`, `score`, `threshold`, `detector_version`, `predicted_flag`, `label`, `label_policy_version`, `label_status`, `label_snapshot_id`, `labeled_at`, `evidence_ref`, `impact_vnd`, `impact_method_version`, `evaluated_at`, `result_version`, `review_owner`.

**Question 12:** Stratify records by **flagged/unflagged**, source, and risk tier; sample randomly within each stratum using **known sampling probabilities**; conduct independent reviews and apply weights when estimating full-population metrics.

**Question 13:** Preserve raw values and mark `CONFIRMED_VALID/ACCEPTED_ANOMALY` with evidence. Revisit cohorts, thresholds, business exceptions, or rule versions; never cap or delete valid data just to lower FPs.

## 24. Implementation Checklist

- [ ] Locked **positive label**, prediction unit, grain, scope, and timing.
- [ ] Separated **anomaly predictions** from **evidenced data defects**.
- [ ] Built **TP/FP/FN/TN** strictly over VERIFIED rows; pending remains UNKNOWN.
- [ ] Published **numerators/denominators** for precision, recall, FPR, FNR, FDR, F1, and accuracy.
- [ ] Reported overall, flagged, and unflagged **label coverage**.
- [ ] Implemented **audit sampling of non-alerts** to avoid missing FNs.
- [ ] Segmented metrics by **source, cohort, time, and defect type**, showing sample sizes.
- [ ] Measured **impact-weighted recall**, FP costs, review latency, and downstream reach.
- [ ] Prevented **double-counting impact** and mixing incompatible impact units.
- [ ] Compared thresholds/rules on **identical snapshots** with separate holdouts for selection.
- [ ] Persisted **rule version, label policy, baseline, snapshot, evidence, as-of, and result version**.
- [ ] Built **quarantine/review/correction/backfill/rollback** workflows with owners and SLAs.

## 25. Key Takeaways

- **TP:** alerted and genuinely defective; **FP:** alerted yet valid; **FN:** silent yet defective; **TN:** silent and verified valid.
- **Pending/unknown is neither TN nor FP.** Reviewing alerts alone can never yield trustworthy recall.
- **Precision = TP/(TP+FP)** measures alert trustworthiness; **recall = TP/(TP+FN)** measures defect capture.
- **FDR = FP/(TP+FP)** differs from **FPR = FP/(FP+TN)**; **FNR = FN/(TP+FN)** measures missed defects.
- **Accuracy and F1 do not capture every risk.** Always weigh base rates, sample sizes, delayed labels, and business costs.
- **A single FN can dominate total impact**, so measure both record-based recall and **impact-weighted recall**.
- More sensitive detectors **cut FNs yet increase FPs**. Tune thresholds to risk, sources, review capacity, and holdout validation.
- Preserve **raw data, evidence, detector/label versions, snapshots, and decision logs**; never edit valid values simply because they triggered an alert.

In **DATA_QUALITY**, evaluating false positives, false negatives, and impact shifts focus from "how many alerts fired" to **"how many real defects were caught, how many slipped through, how much effort it cost, and what risks remain?"** When ground truth is governed, confusion matrices show transparent denominators, audit samples cover non-alerts, and impact is measured at the right grain, monitoring systems measurably improve **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
