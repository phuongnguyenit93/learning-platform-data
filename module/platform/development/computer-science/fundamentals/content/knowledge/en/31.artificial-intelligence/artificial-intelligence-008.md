# Choosing Metrics by Objective and Cost of Prediction Errors

Suppose two fraud-detection models are evaluated on the same dataset. The first model achieves **99.2% accuracy**, while the second reaches only **98%**. Which model should be deployed? If missed fraudulent transactions cause major financial loss, the answer may be **the model with lower accuracy**. Conversely, if false alarms lock thousands of legitimate customers out of their transactions, an overly aggressive model can also cause harm.

Therefore, in artificial intelligence (AI), **evaluation metrics must reflect decision objectives and the consequences of errors**. Understanding data, labels, algorithms, operating constraints, and handling costs is part of computer science thinking, not merely an afterthought after training.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **true positives, false positives, false negatives, and true negatives**, along with their corresponding harms.
2. Compute and interpret accuracy, precision, recall, specificity, and F1; recognize when a metric can mislead.
3. Build a **cost matrix**, calculate total cost for two options, and explain why model choice must depend on operational goals.
4. Understand how a **decision threshold** trades off false alarms against missed detections; distinguish ranking quality, probability quality, and decision effectiveness.
5. Select appropriate metrics for classification, regression, and capacity-constrained alert-handling tasks.
6. Design reliable evaluations on held-out data unused during model selection, accounting for distribution shift and uncertainty.

## 1. Starting from the Real-World Decision

A model does not merely emit numbers; its outputs typically drive **an action**. Distinguish these layers:

| System Layer | Question to Answer | Fraud Detection Example |
|---|---|---|
| **Business objective** | What does real success look like? | Reduce fraud losses while preserving customer experience |
| **True label** | What counts as right/wrong? | Whether a transaction was genuinely fraudulent per verified criteria |
| **Model output** | What does the system estimate? | Fraud score or estimated probability |
| **Decision rule** | What action follows from the output? | Allow, request extra verification, or route to human review |
| **Evaluation metric** | Which decision impact is measured? | Missed fraud count, false alarms, total cost, handling time |

Two systems can use the exact same predictive model yet choose different decision thresholds. Two different models can also end up with comparable total cost. Hence, **choosing a model**, **choosing a metric**, and **choosing an action rule** are connected yet not identical.

Before choosing a metric, answer five questions:

1. **What is the unit of prediction?** A transaction, user, patient, daily demand, or document?
2. **At what moment is the prediction made?** Which data, labels, and actions are already available when deciding?
3. **What counts as positive?** Fraud, disease, spam, late order, or another rare event?
4. **What harm comes from errors in each direction?** Missing a real event and raising a false alarm on a non-event can carry very different costs.
5. **Are there operational limits?** Can staff review at most 100 alerts per day, must latency stay under 200 ms, is review budget fixed, or must false-block rate stay below a cap?

Without these answers, a metric may be mathematically valid yet meaningless for decision making.

## 2. Confusion Matrix: Four Outcomes of Binary Classification

In binary classification, we establish the convention:

- **Positive class:** the event we want to detect, e.g., *fraud*.
- **Negative class:** absence of that event, e.g., *not fraud*.

The labels *positive* and *negative* are purely problem conventions and do not automatically mean good or bad. Four outcomes arise:

| | **Actually Positive** | **Actually Negative** |
|---|---|---|
| **Predicted Positive** | **TP** (true positive): fraud correctly detected | **FP** (false positive): normal transaction falsely flagged |
| **Predicted Negative** | **FN** (false negative): fraud missed | **TN** (true negative): normal transaction rightly passed |

Example: a system inspects **10,000 transactions** comprising 100 actual frauds and 9,900 normal transactions. One model produces:

| Outcome Type | Transactions | Meaning |
|---|---:|---|
| TP | 80 | Correctly caught 80 fraudulent transactions |
| FN | 20 | Missed 20 fraudulent transactions |
| FP | 180 | Falsely flagged 180 normal transactions |
| TN | 9,720 | Correctly passed 9,720 normal transactions |
| **Total** | **10,000** | 100 actual positives + 9,900 actual negatives |

Always verify consistency:

\[
N=TP+FP+FN+TN,
\]

\[
N_{\text{actual pos}}=TP+FN,\qquad
N_{\text{actual neg}}=FP+TN.
\]

These simple sums help catch inverted labels, double counting, or wrong dataset slices when writing evaluation code.

## 3. Classification Metrics Answer Different Questions

From the confusion matrix, we derive common metrics:

| Metric | Formula | Question Answered |
|---|---|---|
| **Accuracy** | \(\frac{TP+TN}{TP+FP+FN+TN}\) | What fraction of samples were predicted correctly? |
| **Precision** | \(\frac{TP}{TP+FP}\) | Among positive alerts, how many are truly positive? |
| **Recall / Sensitivity / TPR** | \(\frac{TP}{TP+FN}\) | Among actual positive events, how many were caught? |
| **Specificity / TNR** | \(\frac{TN}{TN+FP}\) | Among actual negative samples, how many were rightly ignored? |
| **False positive rate (FPR)** | \(\frac{FP}{FP+TN}\) | Among actual negatives, how many triggered false alarms? |
| **False negative rate (FNR)** | \(\frac{FN}{FN+TP}\) | Among actual positives, how many were missed? |
| **F1-score** | \(\frac{2PR}{P+R}=\frac{2TP}{2TP+FP+FN}\) | How balanced are precision and recall by harmonic mean? |

Here \(P\) is precision and \(R\) is recall. Whenever a denominator is 0, the formula is **undefined**; programs must explicitly define handling rather than silently outputting an arbitrary ratio.

For the 10,000 transactions above:

\[
\begin{aligned}
\text{Accuracy}&=\frac{80+9720}{10000}=98\%,\\
\text{Precision}&=\frac{80}{80+180}\approx30.77\%,\\
\text{Recall}&=\frac{80}{80+20}=80\%,\\
\text{Specificity}&=\frac{9720}{9720+180}\approx98.18\%,\\
\text{FPR}&=\frac{180}{9900}\approx1.82\%,\\
\text{FNR}&=\frac{20}{100}=20\%,\\
F_1&=\frac{160}{160+180+20}\approx44.44\%.
\end{aligned}
\]

The same model reaches **98% accuracy** and **80% recall**, yet only about **30.77% of positive alerts are true**. There is no contradiction: fraud is rare, so even a small false-alarm rate across 9,900 normal transactions generates substantial FPs.

### Accuracy Can Hide Failure on Rare Classes

In 10,000 transactions with 100 frauds, a system that always predicts **not fraud** achieves:

\[
\text{Accuracy}=\frac{9900}{10000}=99\%.
\]

Yet this system has \(TP=0\), \(FN=100\), giving **0% recall for fraud**. It detects none of the target events. When labels are imbalanced, always inspect **class prevalence** and per-class metrics.

For multi-class problems, use a multi-dimensional confusion matrix and compute per-class precision/recall/F1. **Macro average** averages classes equally; **weighted average** weights by class sample count; **micro average** pools all decisions before computing. State the aggregation method explicitly and always inspect critical classes, because an average can hide an overlooked class.

### Choosing Metrics by Measurement Goal

| Primary Concern | Metrics to Inspect | Why |
|---|---|---|
| Catching most dangerous or high-loss events | Recall, FNR | Missing events is the key risk |
| Limiting false alarms and review effort | Precision, FP count, FPR | False alarms consume resources or annoy users |
| Avoiding blocking many normal samples | Specificity, FPR, and daily FP count | Negatives dominate traffic |
| Balancing precision and recall without detailed unit prices | F1 or \(F_\beta\) | Combines both rates into one score |
| Concrete costs per action and error type | Expected cost, total cost, net benefit | Directly reflects optimization target |
| Capacity to inspect only \(k\) cases | Precision@k, Recall@k, top-k benefit | Reflects review bandwidth cap |

**F1 is not a cost metric**: F1 treats FP and FN via a fixed formula, unaware that one error costs 10,000 VND while the other costs 500,000 VND. \(F_\beta\) adjusts emphasis on recall versus precision:

\[
F_\beta=(1+\beta^2)\frac{PR}{\beta^2P+R}.
\]

When \(\beta>1\), recall is emphasized more; when \(0<\beta<1\), precision is emphasized more. Even so, choosing \(\beta\) does not replace estimating actual costs.

## 4. From Confusion Matrix to Cost Matrix

A **cost matrix** assigns consequences to each prediction outcome. Depending on the application, cost may be money, time, manual effort, user-experience impact, or an agreed-upon common unit.

Illustrative example for fraud detection: each **FP** incurs an estimated review and friction cost of **10,000 VND**; each **FN** causes an estimated loss of **500,000 VND**. Temporarily assume additional costs for TP and TN are 0 to highlight the difference.

| | Actually Fraud | Actually Normal |
|---|---:|---:|
| Flagged Fraud | TP: 0 VND | FP: 10,000 VND |
| Passed Normal | FN: 500,000 VND | TN: 0 VND |

Total cost under these assumptions is:

\[
C=TP\cdot C_{TP}+FP\cdot C_{FP}+FN\cdot C_{FN}+TN\cdot C_{TN},
\]

\[
\text{or when }C_{TP}=C_{TN}=0:\quad
C=10\,000\cdot FP+500\,000\cdot FN.
\]

Comparing two options A and B on the **same 10,000 transactions** with 100 actual frauds:

| Result | Option A | Option B |
|---|---:|---:|
| TP | 80 | 60 |
| FN | 20 | 40 |
| FP | 180 | 40 |
| TN | 9,720 | 9,860 |
| Alert count \(TP+FP\) | 260 | 100 |
| Accuracy | 98.0% | 99.2% |
| Precision | 30.77% | 60.0% |
| Recall | 80.0% | 60.0% |
| FP cost | 1,800,000 VND | 400,000 VND |
| FN cost | 10,000,000 VND | 20,000,000 VND |
| **Total cost** | **11,800,000 VND** | **20,400,000 VND** |

Option **B** has higher accuracy and precision, yet **A** has **8,600,000 VND** lower total cost under the stated assumptions. Reason: A misses fewer frauds, and each missed fraud costs far more than a false alarm.

However, if the team can review **at most 120 alerts** per period, Option A generates 260 alerts and is **infeasible under the current workflow**. We must then examine other thresholds, add review capacity, introduce an automated verification tier, or pick an option meeting both cost and capacity. **The lowest calculated-cost option is not always operationally feasible.**

### Real-World Costs Are Often More Complex

The example above is simplified for learning comparisons. In real systems:

- **TP** can also incur review, verification, or intervention costs.
- **FN** losses vary widely by transaction value, risk level, and recovery likelihood.
- **FP** can drive user churn, support tickets, or customer-service overload.
- A decision can trigger **multiple actions**—soft warning, extra authentication, or blocking—requiring a multi-action cost matrix rather than two labels.
- Costs can be nonlinear: exceeding review capacity can spike response times rather than scaling linearly per alert.

Cost figures must be estimated from operational data and reviewed with stakeholders. When not every consequence can be priced in money, optimize **subject to constraints**—for example, minimizing FN while keeping FPR below 1% and alerts under 120/day. Always present constraints alongside metrics.

## 5. Decision Thresholds Shift Error Types

Many classifiers output a **score** \(s(x)\) or **estimated probability** \(p(x)\) rather than a single hard label. Given threshold \(t\):

\[
\hat y=
\begin{cases}
1,&s(x)\ge t,\\
0,&s(x)<t.
\end{cases}
\]

Raising the threshold typically yields **fewer positive alerts**. Lowering the threshold typically yields **more positive alerts**. On the same dataset and scores:

- **Lower threshold:** usually increases TP and FP, decreases FN and TN.
- **Higher threshold:** usually decreases TP and FP, increases FN and TN.

Changes in **precision** do not necessarily vary monotonically across all datasets; compute them from actual outcomes at each threshold.

~~~mermaid
flowchart TD
    A["New sample"] --> B["Model computes score s(x)"]
    B --> C{"Score meets threshold t?"}
    C -->|Yes| D["Alert / verify"]
    C -->|No| E["Pass / monitor"]
    F["Labeled validation data"] --> G["Test thresholds and compute TP, FP, FN, TN"]
    G --> H["Compute costs and check constraints"]
    H --> I["Select threshold"]
    I --> C
~~~

A **sound workflow** trains the model on train, picks the threshold on **validation**, and measures final performance once on a **test** set untouched during model or threshold selection. Never tune thresholds repeatedly directly on test and report that as an independent result.

### With Trustworthy Probabilities and Fixed Costs

Suppose \(p\) is a **properly calibrated fraud probability**, with only two actions: flag or pass. FP costs \(C_{FP}\), FN costs \(C_{FN}\), and TP/TN costs are assumed 0.

- If **flagging**, expected cost is \((1-p)C_{FP}\).
- If **passing**, expected cost is \(pC_{FN}\).

Flag when:

\[
(1-p)C_{FP}<pC_{FN}
\quad\Longleftrightarrow\quad
p>\frac{C_{FP}}{C_{FP}+C_{FN}}.
\]

With \(C_{FP}=10{,}000\) VND and \(C_{FN}=500{,}000\) VND, the threshold under this simple cost model is:

\[
t^*=\frac{10\,000}{10\,000+500\,000}\approx0.0196
\quad(\text{about }1.96\%).
\]

This does not mean `1.96%` automatically optimizes a live system. The formula assumes **calibrated probabilities**, **accurate stable costs**, **no review capacity cap**, **no third action**, and independent per-sample decisions. When TP/TN costs are non-zero, compute full expected cost for each action.

A **risk score of 0.7** does not automatically mean a **70% probability of fraud**. Only apply probability-based formulas when outputs can be interpreted as probabilities and calibration has been verified on relevant data.

## 6. Measuring Ranking Ability and Probability Quality

**Threshold selection** needs costs and operational limits. **Ranking evaluation** asks whether the model places positive samples ahead of negative ones. **Probability evaluation** asks whether predicted probabilities match actual empirical frequencies. These are three distinct questions.

### ROC and PR Curves

Sweeping across thresholds lets us plot:

- **ROC curve:** horizontal axis is FPR, vertical axis is TPR/recall. **ROC-AUC** measures discrimination/ranking across thresholds; a high value does not guarantee low cost at a specific operating threshold.
- **Precision–Recall curve (PR curve):** shows precision versus recall as the threshold varies. **PR-AUC** or **Average Precision (AP)** is informative when positives are rare; these two summary calculations do not always yield identical numbers, so specify which one is used.

In rare-event tasks, ROC-AUC remains informative yet can mask huge raw FP counts. For instance, **1% FPR** on one million negatives yields **10,000 false alerts**. Read FPR alongside negative counts, reviewable alerts, and precision at the deployment threshold.

### Calibration: Are Probabilities Trustworthy?

A model is **well-calibrated** when, across many cases assigned a predicted probability near 20%, roughly 20% actually turn out positive given sufficient data. Check this via binned probability tables, **reliability diagrams**, **Brier score**, or **log loss**.

| Question | Suitable Metric or Tool |
|---|---|
| Are high-risk items ranked above low-risk items? | ROC-AUC, AP/PR curve, ranking metrics |
| At the deployment threshold, how many alerts are right vs. missed? | Precision, recall, FPR, FN/FP counts, confusion matrix |
| Does a score of 0.8 genuinely correspond to ~80% probability? | Calibration plot, Brier score, log loss |
| How much total harm does the decision cause? | Expected / total cost, net benefit, operational constraints |

A model can **rank well yet be poorly calibrated**, or be reasonably calibrated without sharply separating the two classes. Measure the exact property the decision depends on.

## 7. When Resources Can Only Handle the Top-k Cases

Suppose analysts can investigate at most **100 transactions per day**. Optimizing all alerts around a fixed threshold may not capture the true goal. An alternative is sorting transactions by descending risk score and inspecting the **top 100**.

Two common metrics:

\[
\text{Precision@}k=\frac{\text{actual positives in top-}k}{k},
\]

\[
\text{Recall@}k=\frac{\text{actual positives in top-}k}
{\text{total actual positives}}.
\]

For example, suppose there are 50 actual frauds today, and among the top 100 investigated transactions, 30 are fraud. Then:

- **Precision@100** = \(30/100=30\%\): of 100 reviewed transactions, 30 are truly fraudulent.
- **Recall@100** = \(30/50=60\%\): investigation covered 60% of all frauds.

When loss amounts vary across transactions, **ranking by preventable expected loss** is often more useful than ranking by fraud probability alone. When investigation costs differ, the goal may be maximizing **net benefit under time or budget limits**.

Note the unit of measurement: **transaction-level** evaluation does not automatically answer **customer-level** questions. If one customer generates many transactions, standardize aggregation rules so a few heavy customers do not skew statistics.

## 8. Regression: Choosing How to Penalize Numeric Errors

Classification distinguishes FP/FN error types. In **regression**, a model predicts a numeric value \(\hat y\), with error:

\[
e_i=\hat y_i-y_i.
\]

Here \(e_i>0\) is an **over-prediction** and \(e_i<0\) is an **under-prediction**.

| Metric | Formula | Characteristics and Use Cases |
|---|---|---|
| **MAE** | \(\frac{1}{n}\sum_i|e_i|\) | Easy to interpret in original units; penalizes linearly with error size |
| **MSE** | \(\frac{1}{n}\sum_i e_i^2\) | Penalizes large errors heavily; units are squared original units |
| **RMSE** | \(\sqrt{\frac{1}{n}\sum_i e_i^2}\) | Sensitive to large errors while matching original target units |
| **Median absolute error** | Median of \(|e_i|\) | Less dominated by extreme outliers; hides tail losses |
| **Bias / Mean error** | \(\frac{1}{n}\sum_i e_i\) | Detects systematic over/under-prediction; opposite errors cancel out |
| **MAPE** | \(\frac{100\%}{n}\sum_i\left|\frac{e_i}{y_i}\right|\) | Intuitive percentage when denominators suit; undefined if \(y_i=0\), unstable near 0 |

Suppose three absolute errors are \(0,\ 2,\ 8\) units:

\[
\text{MAE}=\frac{0+2+8}{3}\approx3.33,
\]

\[
\text{RMSE}=\sqrt{\frac{0^2+2^2+8^2}{3}}
\approx4.76.
\]

RMSE exceeds MAE because squaring amplifies the largest error. Therefore:

- **MAE** fits when cost grows roughly linearly with error magnitude.
- **RMSE** fits when very large errors are especially harmful, though check whether quadratic penalties match true consequences.
- **MAPE** is unsuitable when targets equal or approach 0, and can distort comparisons across differently scaled products. When reporting percentages, state denominators and handling of small/negative values clearly.

### Over-Prediction and Under-Prediction Can Carry Different Costs

In inventory demand forecasting, **under-forecasting** causes stockouts and lost sales; **over-forecasting** raises holding costs. If each short unit costs \(c_{\text{short}}\) and each excess unit costs \(c_{\text{excess}}\), a simple cost function is:

\[
C(\hat y,y)=
c_{\text{short}}\max(y-\hat y,0)
+c_{\text{excess}}\max(\hat y-y,0).
\]

Example: forecasting 80 units when true demand is 100; if shortage costs 50,000 VND per unit, missing 20 units costs **1,000,000 VND**. Forecasting 120 units for the same demand of 100; if excess costs 10,000 VND per unit, holding 20 extra units costs **200,000 VND**. Both plans have the **same MAE (20)** yet differ in cost by **5×**.

When unit shortage and excess costs are stable, forecasting connects to **quantile loss (pinball loss)** rather than MAE/MSE alone. Under simple assumptions, the target quantile level is:

\[
\tau=\frac{c_{\text{short}}}
{c_{\text{short}}+c_{\text{excess}}}.
\]

If \(c_{\text{short}}=50{,}000\) and \(c_{\text{excess}}=10{,}000\), then \(\tau=5/6\approx83.3\%\). That means the model should predict a **high quantile** of demand rather than just the mean when shortages cost more than overstocking. The formula relies on linear cost assumptions; warehouse caps, perishability, supply limits, or fixed costs make real problems richer.

## 9. Python Example: Selecting a Threshold Under Cost and Capacity Limits

The pure-Python snippet below illustrates computing confusion matrices from **labels and scores on a hypothetical validation set**. We evaluate three thresholds, compute total cost, and pick the best option within a cap of at most five alerts per period. Data and costs are solely for learning the mechanics.

~~~python
# 1 = fraud, 0 = normal
y_true = [1, 0, 0, 1, 0, 0, 1, 0, 0, 0]

# Model scores for the same transaction order
diem = [0.95, 0.80, 0.65, 0.62, 0.55,
        0.40, 0.35, 0.25, 0.10, 0.05]

chi_phi_fp = 10_000
chi_phi_fn = 500_000
gioi_han_canh_bao = 5

def danh_gia(nguong):
    du_doan = [int(s >= nguong) for s in diem]

    tp = sum(y == 1 and p == 1 for y, p in zip(y_true, du_doan))
    fp = sum(y == 0 and p == 1 for y, p in zip(y_true, du_doan))
    fn = sum(y == 1 and p == 0 for y, p in zip(y_true, du_doan))
    tn = sum(y == 0 and p == 0 for y, p in zip(y_true, du_doan))

    so_canh_bao = tp + fp
    chi_phi = fp * chi_phi_fp + fn * chi_phi_fn
    precision = tp / (tp + fp) if tp + fp > 0 else None
    recall = tp / (tp + fn) if tp + fn > 0 else None

    return {
        "nguong": nguong,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "so_canh_bao": so_canh_bao,
        "chi_phi": chi_phi,
        "precision": precision,
        "recall": recall,
    }

ket_qua = [danh_gia(t) for t in [0.30, 0.60, 0.90]]

for kq in ket_qua:
    print(
        f"Threshold={kq['nguong']:.2f}, "
        f"TP={kq['tp']}, FP={kq['fp']}, FN={kq['fn']}, "
        f"alerts={kq['so_canh_bao']}, "
        f"cost={kq['chi_phi']:,} VND"
    )

hop_le = [
    kq for kq in ket_qua
    if kq["so_canh_bao"] <= gioi_han_canh_bao
]

tot_nhat = min(hop_le, key=lambda kq: kq["chi_phi"])
print("Selected threshold:", tot_nhat["nguong"])
~~~

Counts across those scores:

| Threshold | TP | FP | FN | TN | Alerts | Cost |
|---|---:|---:|---:|---:|---:|---:|
| 0.30 | 3 | 4 | 0 | 3 | 7 | 40,000 VND |
| 0.60 | 2 | 2 | 1 | 5 | 4 | 520,000 VND |
| 0.90 | 1 | 0 | 2 | 7 | 1 | 1,000,000 VND |

Threshold **0.30** achieves the lowest cost on these ten illustrative samples, yet raises **7 alerts**, exceeding the limit of 5. Between the two valid options, **0.60** has lower cost and is selected.

This illustrates writing a **constrained optimization** check; one cannot infer a production threshold from ten samples. In practice, use sufficiently large representative validation data, test a sensible grid of thresholds, verify stability, and measure final performance on an **independent test set**. If no option satisfies the constraints, the program must report the issue or adjust the workflow rather than picking an arbitrary invalid threshold.

## 10. Designing Evaluations So Results Are Meaningful

### 10.1. Set Goals and Constraints Upfront

Example: "Within target transactions, minimize **expected fraud loss**, while handling at most 120 alerts/day and keeping false-block rates within acceptable bounds." This phrasing provides concrete criteria to compare options.

Always define a **baseline**: predicting the majority class, current business rules, a simple model, or the existing workflow. Operational costs and gains should be measured relative to that baseline.

### 10.2. Separate Train, Validation, and Test

- **Train:** learn model parameters and data-driven preprocessing.
- **Validation:** choose architectures, hyperparameters, thresholds, and operational rules.
- **Test:** final evaluation on data unused for selection; report complete metrics, costs, and limits.

When samples have dependencies, choose matching splits. For instance, forecasting future transactions should evaluate **chronologically**; multiple transactions from the same customer may require appropriate grouping to avoid overlapping entities across sets. For rare labels, ensure evaluation sets contain enough positive cases to estimate metrics reliably. Stratified splitting helps on independent rows, yet must never break vital temporal order or group boundaries.

**Data leakage** occurs when information unavailable at prediction time, or information from validation/test, enters training or selection. For example, never use post-transaction investigation outcomes as features to predict before investigation.

### 10.3. Report Both Rates and Raw Counts

A useful report includes:

- Positive prevalence, total samples, measurement window, label source, and label maturity timing.
- Confusion matrix at deployment threshold; precision, recall, FPR, FNR, and alerts per time unit.
- Cost description, estimation source, capacity limits, and baseline comparison.
- Breakdowns across relevant segments such as transaction type, device, time window, or region, where data and permissions allow.
- Uncertainty of estimates, especially when positives are rare; use confidence intervals or appropriate bootstraps accounting for sample dependence.

For instance, 90% recall across **9 of 10** positive cases carries very different certainty than 90% recall across **9,000 of 10,000** positive cases. When positives are scarce, avoid over-interpreting fractional percentages as precise estimates.

### 10.4. Check Sensitivity to Deployment Changes

Shifts in **actual fraud rate (base rate / prevalence)** can alter precision even while recall and specificity stay nearly constant. A conditional probability relationship is:

\[
\text{Precision}=
\frac{\text{TPR}\cdot\pi}
{\text{TPR}\cdot\pi+\text{FPR}\cdot(1-\pi)},
\]

where \(\pi\) is true positive prevalence. As \(\pi\) drops, precision typically falls if TPR and FPR remain fixed. Also monitor **data drift**, **concept drift**, feedback-label quality, and business cost shifts; any of these can invalidate old thresholds or models.

If detailed labels are collected only for flagged transactions, the system may **lack trustworthy labels for passed transactions**. Estimating FN/recall then becomes biased if all unreviewed transactions are assumed normal. Verification sampling or dedicated audit workflows are needed to avoid selection bias.

## 11. Misleading Metric Choices

| Misconception | Problem | Remedy |
|---|---|---|
| "Highest accuracy means best model" | Accuracy is dominated by majority class | Inspect confusion matrix, costs, and constraints |
| "High precision means great detection" | Model may flag only a few obvious cases and miss many events | Check recall, FN, and alert volume |
| "100% recall is always ideal" | Achievable by flagging everything, flooding FPs | Check FPR, precision, FP cost, and review capacity |
| "F1 balances all trade-offs" | F1 ignores error magnitudes and case severity | Use a cost matrix or business constraints |
| "High ROC-AUC means any threshold works" | AUC aggregates ranking across all thresholds | Re-measure metrics and costs at the deployment threshold |
| "A score of 0.9 means 90% probability" | Raw scores may not be calibrated probabilities | Check calibration and output units |
| "Pick threshold on test and publish test score" | Test was used for optimization; evaluation is no longer independent | Select on validation, keep test for final measurement |
| "Missing by 20 up or down causes equal harm" | Under- and over-forecasting can have different costs | Measure asymmetric cost or use matching loss |

A metric is only useful when **label definitions**, **data units**, **prediction timestamps**, **aggregation rules**, and **error costs** are specified consistently. These details tie computational thinking, conditional logic, optimization algorithms, and data structures (summary tables, confusion matrices, score lists) directly to real program behavior.

## 12. Self-Practice Scenarios

### Scenario 1 — Comparing Precision and Recall

A model inspects 1,000 messages, of which 50 are spam. It correctly catches 40 spam messages and falsely flags 20 normal messages. Compute TP, FP, FN, TN, precision, recall, and accuracy.

**Suggested answer:**

- \(TP=40\), \(FP=20\), \(FN=50-40=10\), \(TN=950-20=930\).
- Precision \(=40/(40+20)\approx66.67\%\).
- Recall \(=40/(40+10)=80\%\).
- Accuracy \(=(40+930)/1000=97\%\).

Accuracy looks very high, yet over one-third of messages flagged as spam are actually normal.

### Scenario 2 — Choosing by Cost

Two models are evaluated on the same dataset. Model X yields \(FP=30\), \(FN=2\). Model Y yields \(FP=5\), \(FN=8\). One FP costs 2,000 VND and one FN costs 100,000 VND. Assume TP and TN add zero cost. Which model should be chosen?

**Suggested answer:**

\[
C_X=30(2\,000)+2(100\,000)=260\,000\text{ VND},
\]

\[
C_Y=5(2\,000)+8(100\,000)=810\,000\text{ VND}.
\]

X costs 550,000 VND less under these assumptions. Before deploying, still check alert-volume caps and whether real costs vary across cases.

### Scenario 3 — Inventory Demand

Actual demand is 100 units. Model A forecasts 80; Model B forecasts 120. Shortage costs 50,000 VND per unit; excess inventory costs 10,000 VND per unit. Both have an absolute error of 20. Which model is better by cost?

**Suggested answer:** A is short 20 units, costing 1,000,000 VND. B has 20 excess units, costing 200,000 VND. Under this simple cost model, **B is better** despite identical MAE.

### Scenario 4 — Changing Event Rate

A model has 90% recall and 2% FPR. When true positive prevalence drops from 10% to 1%, how does precision change if those two rates remain constant?

**Suggested answer:** Using the formula from Section 10:

\[
P_{10\%}=
\frac{0.9\cdot0.1}{0.9\cdot0.1+0.02\cdot0.9}
\approx83.33\%,
\]

\[
P_{1\%}=
\frac{0.9\cdot0.01}{0.9\cdot0.01+0.02\cdot0.99}
\approx31.25\%.
\]

Precision drops sharply even though recall and FPR stay unchanged. Therefore, when evaluating rare-event models, **class prevalence in evaluation data must match operational reality** or results must be adjusted and interpreted carefully.

## 13. Pre-Deployment Checklist

1. Have **prediction unit, prediction timestamp, positive label definition, and post-prediction action** been documented?
2. Have consequences of **FP and FN** (plus TP/TN costs if relevant) been defined and compared against a baseline?
3. Was a **primary metric** chosen per objective, alongside secondary metrics and operational limits?
4. Were **thresholds, alert caps, or top-k** selected on validation, then verified on an independent test set?
5. Were **confusion matrix, raw counts, class prevalence, uncertainty, and critical segments** reported?
6. If probabilities drive expected-cost calculations, has **calibration** been checked?
7. Is monitoring defined for **data distribution, label quality, costs, and review capacity** post-deployment?

**Core principle:** there is no single best metric for every AI task. Start from the decision to be made, quantify or bound the harm of each error type, and then pick metrics and thresholds suited to the data and operating constraints. A model that makes fewer statistical errors is not automatically the model that drives **the most useful decisions**.
