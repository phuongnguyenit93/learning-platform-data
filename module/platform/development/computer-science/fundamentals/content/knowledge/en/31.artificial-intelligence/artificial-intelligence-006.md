# Training, Validation, Test Sets, and Data Leakage

An artificial intelligence (AI) model can predict very accurately on data it has already seen yet fail when deployed in an application. Often the reason is not that the algorithm is too simple: how the data is split, how the model is selected, or information that inadvertently enters during training can inflate evaluation scores above actual capability.

Three datasets—**training**, **validation**, and **test**—help answer three distinct questions:

- **What did the model learn from the examples provided?**
- **Which configuration is likely to perform well on data not used for learning?**
- **Once selection is complete, is the solution's performance trustworthy on new data?**

This lesson clarifies each set's role, how to organize splits across time and groups, validation methods, the phenomenon of **data leakage**, and how to build a consistent evaluation workflow. These concepts connect directly to algorithmic thinking, data representation, databases, operating systems, and how AI programs run in production systems.

## 1. Why Must Data Be Split?

Suppose an online learning platform wants to predict on Sunday evening whether a learner will complete next week's quiz. Each example contains features of learning activity **before prediction time** and a "completed/not completed" label confirmed afterward.

If a model is evaluated on the exact examples used to tune its parameters, it may memorize past cases. What we actually need to know is **generalization**: performance on future cases the system was never allowed to use for learning or configuration selection.

In supervised learning, data can be represented as:

\[
D=\{(x_i,y_i)\}_{i=1}^{n},
\]

where `x_i` is the input feature set and `y_i` is the target label. After splitting, we typically obtain `D_{\text{train}}`, `D_{\text{val}}`, and `D_{\text{test}}`.

Under standard record-level splitting, they share no records:

\[
D_{\text{train}}\cap D_{\text{val}}=\varnothing,\quad
D_{\text{train}}\cap D_{\text{test}}=\varnothing,\quad
D_{\text{val}}\cap D_{\text{test}}=\varnothing.
\]

However, **disjoint records are not enough for independence**. Two records might be repeated measurements of the same person, two near-identical photos of the same object, or two passages from the same document. Splitting by record alone can still produce overly optimistic evaluations.

### 1.1. Three Datasets and Usage Permissions

| Dataset | Purpose | Permitted Operations | Operations to Avoid |
|---|---|---|---|
| **Training (train)** | Estimate parameters, learn patterns from data | `fit` model, learn scaling statistics, vocabulary, encoders, imputation parameters | Assuming train score equals final quality |
| **Validation (validation/dev)** | Select models, hyperparameters, decision thresholds, and data-processing choices | Compare configurations trained on train | Fitting model parameters directly on validation while still treating it as independent |
| **Test (test/holdout)** | Estimate final performance after locking the workflow | Evaluate once according to the finalized plan; report metrics and errors | Using test scores to keep tweaking models, features, or thresholds while still claiming an independent test |

Here, "validation" refers to **validation in machine learning**, and "test" refers to **testing on the final held-out set**. Terminology can vary across literature, yet the roles of the two sets must stay clearly separated.

For example, given 1,000 independent records, an illustrative split is 70% train (700), 15% validation (150), 15% test (150). This is **not a mandatory ratio**: small datasets may use cross-validation, while temporal or user-grouped tasks must prioritize splitting aligned with deployment conditions over neat percentages.

### 1.2. Proper Evaluation Flow

```mermaid
flowchart TD
    A["Dataset and prediction goal"] --> B["Split data by appropriate independent unit"]
    B --> C["TRAIN"]
    B --> D["VALIDATION"]
    B --> E["TEST — kept separate"]
    C --> F["Fit preprocessing and train"]
    F --> G["Evaluate on VALIDATION"]
    D --> G
    G --> H{"Configuration selected?"}
    H -->|"No"| F
    H -->|"Yes"| I["Lock pipeline; optionally retrain on train + validation"]
    C --> I
    D --> I
    I --> J["Final evaluation on TEST"]
    E --> J
    J --> K["Report, deploy, and monitor"]
```

"Locking the pipeline" means finalizing model family, feature list, processing steps, hyperparameters, decision threshold, and primary metrics before viewing test results. If those choices change after seeing test results, test has become a feedback source for development; another final evaluation set or a new evaluation plan is needed for an independent estimate.

## 2. Choosing a Split Based on the Real-World Question

The most important question is not "which random split function should I call?", but rather: **at deployment, for which entities, at what point in time, and with what available information will the system predict?**

### 2.1. Random Splitting

When examples are approximately independent and drawn from the same distribution as upcoming cases, records can be randomly assigned to train/validation/test. Fix `random_state` so results are reproducible.

For classification, a **stratified split** attempts to keep class proportions similar across sets. This helps when a class is rare, though it does not fix leakage from shared users or time ordering. If data has group structure, handle group independence first; combined group-and-stratified methods can be considered where appropriate.

### 2.2. Group Splitting

If a learner has multiple exercise attempts, or a patient has multiple measurements, records from the same individual correlate. To measure performance for **brand-new users**, ensure any single user appears in only **one** set.

Similarly, in image recognition, multiple photos of the same object or from the same photo session should be treated as one group if the goal is predicting on unseen objects/sessions.

Example:

| Record | Learner ID | Attempt | Label |
|---|---|---|---|
| A | U01 | 1 | 0 |
| B | U01 | 2 | 1 |
| C | U02 | 1 | 1 |
| D | U03 | 1 | 0 |

If A is in train and B is in test, the model may exploit U01-specific traits. If evaluating on unseen learners, keep both A and B in the same split. Conversely, if the product always serves **existing users** and predicts their future interactions, splitting chronologically **within each user** may match the objective better. The split must mirror real-world usage.

### 2.3. Time-Based Splitting

For forecasting demand, prices, system incidents, or future learning outcomes, chronological order must be preserved:

```text
Past                                             Future
│--------------------│-----------│--------------------│
        TRAIN             VALIDATION         TEST
               cutoff 1           cutoff 2
```

Train on an earlier period, tune on the following period, and test on the final period. When labels materialize after a **forecast horizon** (e.g., "will drop out within the next 14 days?"), we must also account for label maturity and potentially introduce a **gap/embargo** near boundaries so target windows do not overlap and labels unknown at training time are not used.

A more stable evaluation is **rolling/forward validation**: using multiple time cutoffs and measuring across consecutive future periods. This helps detect models that only fit one favorable time span.

### 2.4. Comparing Split Strategies

| Deployment Scenario | Typically Appropriate Split | What to Verify |
|---|---|---|
| Classifying independent, identically distributed examples | Random, optionally stratified by class | Class balance, duplicate records, and data sources |
| Predicting for new users, devices, or documents | Grouped by entity identifier | No shared entity or near-duplicates across splits |
| Predicting future events | Time-based, optionally rolling validation | Features and labels truly exist prior to prediction cutoff |
| Forecasting for unseen geographic regions | Grouped by appropriate region/spatial unit | Whether neighboring regions introduce strong correlation |
| Multiple users across multiple timestamps | Combine grouping and time per product goal | Whether goal targets new users, new timestamps, or both |

No split strategy is universally optimal. A good split is one that faithfully reproduces the uncertainty the program will face in production.

## 3. How Does the Validation Set Help Select Models?

**Parameters** are values learned by the algorithm from training data, such as logistic regression weights. **Hyperparameters** are choices controlling learning, such as regularization strength, tree count, tree depth, or learning rate. Validation compares those choices.

Suppose three models are trained and F1 is measured on the same validation set:

| Configuration | Train F1 | Validation F1 | Observation |
|---|---:|---:|---|
| A: too simple | 0.69 | 0.67 | Possible underfitting |
| B: moderate | 0.91 | 0.86 | Strong candidate in this example |
| C: too complex | 0.99 | 0.74 | Signs of overfitting |

These numbers are **illustrative**, not experimental findings. Looking only at train, C appears best; considering generalization via validation, B is preferable.

Note: testing too many variants against the same validation set can gradually **overfit to validation**. Track experiments, prioritize grounded hypotheses, and keep test outside the selection loop.

### 3.1. Cross-Validation

When data is small, a single validation split can be noisy. **K-fold cross-validation** divides the development data into `K` parts. Each round holds out one fold for validation and trains on the remaining `K-1` folds.

\[
\widehat{M}_{CV}=\frac{1}{K}\sum_{j=1}^{K}M_j,
\]

where `M_j` is the validation score on fold `j`. This is the mean across folds; also examine variance, sample counts, and independence across folds.

Example for `K=5`:

```text
Fold 1   VAL  | TRAIN | TRAIN | TRAIN | TRAIN
Fold 2   TRAIN| VAL   | TRAIN | TRAIN | TRAIN
Fold 3   TRAIN| TRAIN | VAL   | TRAIN | TRAIN
Fold 4   TRAIN| TRAIN | TRAIN | VAL   | TRAIN
Fold 5   TRAIN| TRAIN | TRAIN | TRAIN | VAL
```

A final test set should still be held out separately if an independent post-selection estimate is needed. For grouped data, use group-aware folds; for time series, use chronological folds. Random K-fold is not automatically valid for every problem.

When comparing many hyperparameters and seeking a less biased estimate on small data, **nested cross-validation** can be considered: an inner loop selects configurations, and an outer loop estimates overall selection-procedure performance. Compute cost is higher, yet it cleanly separates the two roles.

### 3.2. Choosing Appropriate Metrics

Validation and test sets are meaningful only when metrics reflect the real goal:

| Problem Type | Example Metrics | Notes |
|---|---|---|
| Classification | Precision, recall, F1, ROC-AUC, PR-AUC | When positives are very rare, pay attention to precision/recall and PR-AUC |
| Regression | MAE, RMSE | RMSE penalizes large errors more strongly |
| Probability forecasting | Log loss, Brier score, calibration | Distinguish class prediction from trustworthy probability estimates |
| Sequential decision systems | Total reward, success rate, safety violations | Test across diverse scenarios and operating conditions |

In classification, the **threshold** converting probabilities into labels (e.g., from 0.5 to 0.7) is also a modeling choice; if tuned, tune it on validation, never on test.

## 4. What Is Data Leakage?

**Data leakage in machine learning** occurs when training, model selection, or feature construction uses information that the real prediction pipeline or an independent evaluation **is not permitted to have**. The usual consequence is artificially high test metrics followed by sharp drops in production.

This concept primarily concerns **flaws in model learning and evaluation**. It differs from personal data exposure or security breaches, although a system can suffer from both.

### 4.1. Target or Look-Ahead Leakage

Example: predicting whether a learner will pass Friday's exam using the feature "number of exam retakes until passing." That variable contains information occurring **after** the outcome being predicted. The model will look highly accurate on historical tables yet cannot access that variable on Sunday night before the exam.

Warning signs:

- Features aggregated over a time window extending past prediction time.
- Fields updated by the system only after the label occurs (e.g., `resolution_status` after an incident closes).
- Aggregations, statistics, or joins incorporating future records.
- A feature directly or indirectly encoding the label, even when the column name does not reveal it.

**Rule:** write down the exact prediction timestamp `t_0`. Every feature must be collectable and ready at or before `t_0`; when an event occurs in reality does not always match when the system records it.

### 4.2. Preprocessing Leakage Before Splitting

A common mistake is scaling, imputing missing values, selecting features, or transforming data using the **entire dataset** before splitting into train/validation/test.

Consider standardization with mean `\mu` and standard deviation `\sigma`:

\[
z=\frac{x-\mu}{\sigma}.
\]

If `\mu` and `\sigma` are computed across test as well, statistical information from test influences learning. Even without reading test labels directly, evaluation is no longer purely independent.

**Correct approach:** split data first, learn all parameterized transforms from each round's training set, and then only **apply** the learned transforms to validation and test.

Operations to watch carefully:

| Operation | Risk | Proper Organization |
|---|---|---|
| Scaling, imputation, PCA | Statistics or axes are influenced by validation/test | `fit` on train, `transform` on remaining splits |
| Feature selection by label correlation | Test labels indirectly influence feature subset | Select features inside train and each fold; use validation to compare setups |
| Target encoding | Label information leaks into features, even within train | Encode out-of-fold; avoid using a row's own label |
| Oversampling / SMOTE | Synthetic samples and original rows may land in both train and test | Split first; resample only inside each fold's training portion |
| Building vocabularies or embeddings from full eval data | Undisclosed dependence on data to be evaluated | Specify permitted training data scope clearly; version pre-trained models |

Strictly fixed transformations that learn no parameters from data (e.g., converting Celsius to Fahrenheit by formula) do not cause this statistical leakage. The issue is **where information is learned from and when it is used**.

### 4.3. Leakage from Duplicates, Group Ties, and Collection Sources

Typical cases:

- Multiple rows from the same person, device, customer, or patient spanning splits.
- Near-duplicate images, code snippets sharing a source, or copied texts appearing across sets.
- Train and test records built from overlapping time windows.
- Identical labels repeated across strongly correlated rows.
- Data collected across multiple survey waves where random splitting lets the model learn wave-specific artifacts instead of the target pattern.

To prevent this, identify the **true independent unit** such as user, session, source document, or time window. Design splits around that unit and check for both exact and near-duplicates when needed.

### 4.4. Leakage via Repeatedly Inspecting Test Scores

Suppose a team tries 50 feature-engineering ideas, checks the test score each time, and keeps the highest-scoring option. They have indirectly optimized against the test set, even if the code never called `fit(X_test, y_test)`. This is **test contamination** or "overfitting to the test set."

A test set is a finite resource. One final evaluation following a fixed protocol preserves its role. If multiple improvement iterations happen after viewing results, disclose that transparently and prepare a fresh independent evaluation.

## 5. Hands-On Example: User-Grouped Split and Safe Preprocessing

The Python snippet below uses `scikit-learn` to illustrate a train–validation–test pipeline without using real user data. Each group contains six rows; groups are split independently. Data and labels are **synthetic**, so the F1 score does not represent real-world system performance.

```python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# 100 groups; each group has 6 records.
X, y = make_classification(
    n_samples=600,
    n_features=8,
    n_informative=5,
    n_redundant=1,
    random_state=42,
)
groups = np.repeat(np.arange(100), 6)

# 1) Hold out 20% of groups for final testing.
test_split = GroupShuffleSplit(
    n_splits=1, test_size=0.20, random_state=42
)
trainval_idx, test_idx = next(
    test_split.split(X, y, groups=groups)
)

# 2) From the remaining 80% of groups, take 25% for validation.
# Overall split: roughly 60% train, 20% val, 20% test.
validation_split = GroupShuffleSplit(
    n_splits=1, test_size=0.25, random_state=11
)
train_local, val_local = next(
    validation_split.split(
        X[trainval_idx],
        y[trainval_idx],
        groups=groups[trainval_idx],
    )
)
train_idx = trainval_idx[train_local]
val_idx = trainval_idx[val_local]

assert set(groups[train_idx]).isdisjoint(set(groups[val_idx]))
assert set(groups[train_idx]).isdisjoint(set(groups[test_idx]))
assert set(groups[val_idx]).isdisjoint(set(groups[test_idx]))

# 3) Tune hyperparameter on validation.
best_C, best_f1 = None, -1.0

def build_model(C):
    # StandardScaler is fit ONLY on data passed to fit().
    return Pipeline([
        ("scale", StandardScaler()),
        ("model", LogisticRegression(C=C, max_iter=1000)),
    ])

for C in [0.1, 1.0, 10.0]:
    candidate = build_model(C)
    candidate.fit(X[train_idx], y[train_idx])
    val_f1 = f1_score(y[val_idx], candidate.predict(X[val_idx]))
    if val_f1 > best_f1:
        best_f1, best_C = val_f1, C

# 4) Configuration locked: retrain on train + val.
final_model = build_model(best_C)
final_model.fit(X[trainval_idx], y[trainval_idx])

# 5) Only now use the test set.
test_f1 = f1_score(y[test_idx], final_model.predict(X[test_idx]))
print("Selected C:", best_C)
print("Validation F1:", round(best_f1, 3))
print("Test F1:", round(test_f1, 3))
```

Inside the `Pipeline`, `StandardScaler` learns means and standard deviations exclusively from the rows passed into `fit`, while `predict` applies that same transformation to new inputs. This prevents the common mistake of scaling the full table once before splitting.

Key details in this example:

1. **Group split first:** records sharing a group ID never appear across multiple splits.
2. **Optimize on validation:** logistic regression `C` is chosen by validation `F1`; the test set is untouched.
3. **Retrain after selection:** the final model uses all of train + validation to estimate parameters; this is valid once selection decisions are locked before viewing test.
4. **Independent testing:** `test_f1` is measured on groups never seen during model construction.

To evaluate a real task, replace synthetic data with properly labeled data, choose splits matching product goals, and check for post-prediction features. Group splitting alone does not automatically prevent temporal leakage.

## 6. Databases and Information Availability Time

In real software, features are often produced by SQL queries, ETL jobs, or APIs to other services. Leakage can originate from **data-joining logic**, not the ML library.

Distinguish:

- **`event_time`:** when an event occurred in the real world.
- **`available_time`:** when the system actually received, processed, and could use the data.
- **`prediction_time`:** when the prediction must be made.

Suppose an event occurred at 08:00 but only synced at 10:00. If the system predicts at 09:00, that record **must not** appear in features, even though `event_time` is before 09:00.

Example time-aware query:

```sql
-- Count only events that occurred AND were available at prediction time.
SELECT COUNT(*) AS completed_events
FROM learning_events
WHERE user_id = :user_id
  AND event_time < :prediction_time
  AND available_time <= :prediction_time;
```

In production, use **point-in-time joins** to pair each training record with the feature version effective and available at its corresponding prediction timestamp. A plain join on `user_id` alone can accidentally attach today's latest values to training rows from months ago.

### 6.1. Distinguishing Valid vs. Leaked Features

Goal: at 20:00 on Sunday, predict whether a learner will complete next Friday's assessment.

| Data Field | Usable at 20:00 Sunday? | Explanation |
|---|---|---|
| Practice exercises completed by 19:59 Sunday and already synced | Yes | Information existing at prediction time |
| Accuracy rate on last week's questions | Yes, if already updated | Must check data availability timestamp |
| Number of retakes on Friday's assessment | No | Occurs after prediction cutoff |
| "Passed" status updated after the exam | No | Future information close to the label |
| Monthly average score across all users computed at month-end | Do not use raw value for Sunday cutoff | May incorporate events occurring after Sunday |

The principle "knowable at prediction time" must be expressed as concrete data conditions and verified via tests or automated queries.

## 7. Evaluation Quality vs. Deployment Quality

Even without leakage, a test result is still only an **estimate on a sample** of the scenarios represented by the test set. Also consider:

- **Distribution shift:** new users, new content, or changed event logging can alter performance.
- **Small samples and rare classes:** scores can fluctuate widely; report per-class sample counts and confidence intervals or variance when appropriate.
- **Conditional independence:** if many examples come from the same person or session, confidence intervals assuming full independence can be overly optimistic.
- **Metric suitability:** high accuracy can be meaningless when nearly all cases belong to the negative class.
- **Reproducibility:** data, code versions, random seeds, preprocessing configs, models, and criteria must be recorded.

In production, monitor input feature statistics, missingness rates, inference latency, and quality once true labels arrive. When labels are delayed, never misinterpret newly arrived unlabeled predictions as "wrong predictions."

### 7.1. Connecting the Workflow to Computer Science Systems

```mermaid
flowchart LR
    A["Databases and event logs"] --> B["Create point-in-time snapshots"]
    B --> C["Split train / validation / test"]
    C --> D["Preprocessing pipeline + model training"]
    D --> E["Evaluate and version"]
    E --> F["Prediction service via API"]
    F --> G["Application consumes output"]
    G --> H["Log feedback, monitor quality"]
    H --> A
```

Building this connects to several foundational areas:

| Computer Science Concept | Role in the Workflow |
|---|---|
| **Information representation** | Defining what a row, label, feature, and availability timestamp mean |
| **Logic and conditions** | Expressing filter predicates, cutoff timestamps, and data-usage permissions |
| **Algorithms and data structures** | Splitting sets, sampling, building folds, indexing, detecting duplicates |
| **Complexity** | K-fold with `K` training passes multiplies cost over one run; every extra configuration tried adds cost |
| **Databases** | Snapshots, group keys, temporal queries, tracking data lineage across stages |
| **Operating systems and networks** | Managing CPU/GPU, memory, training processes, API connections, and data delivery lag |

With `K` folds and `H` candidate configurations, straightforward cross-validation can require around `K \times H` `fit` runs (excluding final retraining). That is why experiments should be purposeful, results logged, and valid data/transforms reused where appropriate.

## 8. Pre-Release Leakage Audit Checklist

Use this checklist in every AI project:

| Audit Question | Required Evidence |
|---|---|
| Are the prediction target and prediction timestamp defined? | Description of label, cutoff time, and forecast horizon |
| Does the dataset represent deployment conditions? | Rationale for random, grouped, temporal, or hybrid split |
| Does the same entity or near-duplicate appear across splits? | Checks on group keys, duplicates, and provenance |
| Is every feature available at prediction time? | Audit of `event_time`, `available_time`, and feature queries |
| Does preprocessing learn parameters from validation/test? | Pipeline restricting `fit` solely to each round's train |
| Are resampling, feature selection, and target encoding inside training folds? | Fold-level pipeline configuration and inspection |
| Were primary metrics, thresholds, and configs chosen before viewing test? | Recorded test plan, hyperparameters, and final evaluation log |
| Are results reproducible? | Stored data version, code, environment, seeds, and saved model |
| Were key subgroups and operating conditions evaluated? | Results by time, group, rare classes, and baseline comparison |

When leakage is discovered, do not merely drop one suspect column and keep the old test score. Identify **at which step leakage entered**, rebuild affected datasets and training steps, and re-evaluate on an appropriate independent set. If the test set has already been inspected repeatedly to tune choices, state that limitation openly and prepare a fresh evaluation.

## 9. Three Scenarios to Analyze

**Scenario A — Imputing missing values:** A developer computes mean age across all 10,000 rows to fill missing ages, then splits train/test. This is **statistical leakage from test** because the mean depends on rows reserved for evaluation. Fix by splitting first, computing the mean on train, and applying that value to test.

**Scenario B — Same device:** Sensor readings from a single machine are logged continuously and split randomly by second. Predicting the next second on that same machine may be a valid task, yet it does not prove performance on **new machines**. If the goal is new machines, split by machine ID and test on unseen machines.

**Scenario C — Forecasting past events with today's updated table:** A model predicts Monday server failures using a `server_status` table exported on Friday. A "repaired on Tuesday" field can reflect the aftermath of Monday's outage. Build point-in-time snapshots as of prediction time and join only states already available beforehand.

These three examples show that controlling leakage is a problem of **data semantics and experimental design**, not just library calls.

## 10. Conclusion: Building Confidence in Model Results

**Train** lets the algorithm learn parameters. **Validation** helps developers select workflows and configurations. **Test** provides one final evaluation on data kept independent from selection decisions. If test scores are still used to revise the model, it can no longer be treated as a fully independent evaluation.

**Data leakage** arises when future information, target labels, test data, duplicate entities, or preprocessing steps enter learning/evaluation beyond permitted boundaries. Prevention begins with defining **the right timestamp, the right independent unit, and the right information permissions**, followed by choosing split strategies, structuring pipelines, and measuring metrics.

This skill underpins every trustworthy AI system: understanding how a reported measurement was produced and whether it genuinely predicts what happens when the program runs in the real world.
