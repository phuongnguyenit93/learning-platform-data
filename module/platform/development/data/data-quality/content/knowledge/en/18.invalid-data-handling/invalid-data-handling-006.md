# Imputing Missing Values and Assessing Bias Risk

An order report has 20 rows, 4 of which lack `amount_kvnd` (amount in **thousands of VND**). The report author decides to replace `NULL` with the **mean of the remaining rows** to avoid dropping records. As a result, all 20 rows now have an amount, yet that **does not mean the source data is more complete or accurate**: if the missing rows are concentrated among low-value orders, the overall mean after imputation can be biased upward.

**Imputation** is a technique that produces **estimated values** at unobserved positions to serve an approved analytical, modeling, or computational purpose. It **does not magically recover truth**. Some missing fields can be recovered from an authoritative source; some should never be filled because they involve identifiers, payments, or compliance; others should simply be represented as `UNKNOWN`, `NOT_APPLICABLE`, or held awaiting data arrival.

The lesson **"Imputing Missing Values and Assessing Bias Risk"** belongs to the **Invalid Data Handling** chapter in the **`DATA_QUALITY`** module. Learners will distinguish missingness mechanisms (**MCAR/MAR/MNAR**), handling strategies, and risks of **selection bias, artificial variance reduction, data leakage, and group-level skew**, practice with **PostgreSQL/Java 17**, and design monitoring, reconciliation, and provenance-backed release of derived data.

This lesson aligns with **`DATA_QUALITY`**: evaluating data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than format checks alone. **Post-imputation non-NULL rate must never substitute for raw completeness**, and filled values must never masquerade as verified source-document values.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **truly missing**, **late-arriving**, **not applicable**, **privacy-redacted**, **sentinel**, and **invalid values**.
2. Explain **MCAR, MAR, and MNAR** assumptions; understand why missingness mechanisms cannot be proven solely from observed data.
3. Decide when to **recover from an authoritative source**, when to **keep NULL/quarantine**, and when to generate **estimated values** in a derived layer.
4. Compare **constant/default, mean/median/mode, group-wise, forward-fill, time interpolation, model-based, and multiple imputation** alongside their applicability conditions.
5. Accurately compute **raw missing rate**, **available-case mean**, **group-imputed mean**, **imputation coverage**, and distribution shifts after filling.
6. Analyze a **20-order** dataset where WEB is missing **4/10** and STORE has zero missing; demonstrate why global-mean imputation introduces bias when missingness is imbalanced.
7. Work through and explain **two hidden ground-truth scenarios**, showing how a method that excels in one scenario can perform worse in another.
8. Write **PostgreSQL** SQL to create test tables, measure group missingness, compute baselines, and output `imputed` columns and metadata while **keeping raw intact**.
9. Write **Java 17** to compute corresponding statistics and handle groups lacking a baseline without inventing arbitrary defaults.
10. Design **validation against independent labels, controlled masking, sensitivity analysis, downstream impact evaluation, versioning, and rollback**.

## 2. Not Every NULL Is a Defect to Fill

In data systems, `NULL` can carry many distinct meanings:

| Situation | Example | Handling to consider |
|---|---|---|
| **Truly missing** | Staff forgot to enter a required item quantity | Recover from source/document; may require review |
| **Late arrival** | Payment data has not landed in current partition | Wait for SLA/watermark, flag provisional |
| **Not applicable** | `refund_reason` for an unrefunded order | Keep not applicable; **do not** fill fake reasons |
| **Unknown by design** | User skipped optional info | Keep `UNKNOWN` or NULL per contract |
| **Redacted/withheld** | Address masked under privacy policy | Never "guess" withheld values |
| **Failed parse** | String `"1,2O0"` with letter O instead of 0 | Keep raw; handle **invalid format** separately |
| **Sentinel** | `-999`, `1900-01-01`, `"N/A"` | Convert to missing only per source catalog |
| **Not yet calculated** | Metric computed after order completion | Represent workflow state, never fabricate |
| **Parent value absent** | Invoice customer not found | Check integrity; never synthesize customer IDs |
| **Deleted/tombstone** | CDC marks record deleted | Follow CDC contract; do not impute into existence |

**Zero is not automatically missing.** Zero quantity, zero balance, or zero discount may be completely valid. Conversely, a source might define `0` as an invalid sentinel for a specific attribute. Read the **business/data contract**, never rely on guesswork.

Likewise, **not every NULL counts toward "completeness error rate"**. If an attribute does not apply to a record type, exclude `NOT_APPLICABLE` from the denominator per contract. If missing due to privacy, guessing to make data "complete" may violate permitted usage.

### 2.1. One Missing Field Can Have Multi-Dimensional Consequences

For example, `customer_id` is missing on an invoice:

- **Completeness:** missing a required key.
- **Referential integrity:** cannot verify parent key when ID is absent.
- **Accuracy:** no basis to identify the true customer.
- **Consistency:** downstream tables may contradict each other.
- **Uniqueness:** unknown which entity the invoice belongs to for dedupe checks.
- **Timeliness:** lookup source data may arrive late.

Filling `customer_id` with the mode eliminates NULLs yet **breaks the remaining dimensions**. This illustrates why data quality **never optimizes one ratio blindly**.

## 3. Distinguishing True Source Repair from Statistical Imputation

| Approach | Nature | Trust level and limits |
|---|---|---|
| **Source recovery / reconciliation** | Retrieve true value from documents, CDC, or authoritative systems | Can be an **evidenced correction**, not statistical imputation |
| **Deterministic derivation** | Compute from verified fields via meaning-preserving rules | Usable if deterministic and independent of missing values |
| **Statistical imputation** | Predict/estimate from other observations or models | **Uncertain derived value**; never treated as ground truth |
| **Leave missing / quarantine** | Keep NULL or isolate record from sensitive decisions | Preserves honesty; may reduce usable row count |
| **Drop rows / complete-case analysis** | Analyze only rows with all required fields present | Simple yet can introduce severe selection bias |
| **Missingness indicator** | Add `was_missing`, `missing_reason` flags | Preserves trail; supplies no actual value |

A deterministic derivation must have **all verified inputs**. For instance, `subtotal = qty × unit_price` works if both inputs and rounding policy are reliable; you cannot infer an invoice's `amount` from the average of other orders and call it **invoice recovery**.

**Clearly separate data layers:**

~~~text
Raw/source            : amount_kvnd = NULL
Validated/canonical   : amount_kvnd = NULL, missing_reason = SOURCE_ABSENT
Derived_for_analytics : amount_kvnd_imputed = 150,
                        imputation_method = CHANNEL_MEAN_V1
Scoring/review        : source_completeness = FAIL,
                        derived_availability = AVAILABLE_ESTIMATE
Authoritative correction: mutate canonical only with evidence
                          and approved correction workflow
~~~

Never overwrite source data via `UPDATE orders SET amount=mean` just to make a dashboard look 100% populated.

## 4. MCAR, MAR, and MNAR: Assumptions Directly Shape Bias

Let \(X\) be the target value and \(M=1\) when \(X\) is missing, \(M=0\) when present.

### 4.1. MCAR — Missing Completely At Random

Under **MCAR**, missingness probability **does not depend** on \(X\) or variables related to \(X\):

\[
P(M=1\mid X,Z)=P(M=1).
\]

For instance, assume a purely random transmission glitch drops some rows independently of channel and transaction value. If the assumption holds and sample size suffices, observed rows can represent the original distribution.

**Yet MCAR is a strong assumption** and cannot be confirmed merely because a missing-rate chart looks steady.

### 4.2. MAR — Missing At Random (Conditional on Observed Variables)

Under **MAR**, missingness depends on **observed variables** such as `channel` or `source_system`, yet has no further dependence on the missing value **after conditioning on those observed variables**.

For example, WEB lacks amounts more often than STORE, yet **within each channel**, observed amounts are representative of unrecorded amounts. Then conditional imputation or modeling by channel reduces bias compared to a global mean.

Saying **"MAR means missing completely at random" is wrong**. MAR states only that missingness is explainable by **observed** information under appropriate assumptions.

### 4.3. MNAR — Missing Not At Random

Under **MNAR**, missingness depends on the **unobserved value itself** or unobserved factors, even after conditioning on available fields.

For example, WEB specifically drops amounts on **high-value orders** due to a different promotional workflow. If missing rows truly have higher values than observed ones, filling with the WEB mean **underestimates** WEB revenue.

**MNAR cannot be conclusively diagnosed from observed data alone.** It requires source reconciliation, workflow inspection, supplementary labels, or **sensitivity analysis** under multiple assumptions.

### 4.4. Comparison of Missingness Mechanisms

| Mechanism | Dependence of missingness | Evaluation strategy |
|---|---|---|
| MCAR | Independent of values/related variables | Compare observed samples, check independence from observed variables |
| MAR | Depends on observed variables | Stratify/conditional models, evaluate by group |
| MNAR | Still depends on missing value/hidden variables | Out-of-sample evidence, sensitivity models, bounds analysis |
| **Unknown** | Insufficient information | Never label MCAR/MAR with certainty |

Checking missingness across sources/cohorts helps **refute naive assumptions** or pinpoint areas to investigate, yet **never proves MAR or MCAR absolutely**.

## 5. Processing Contract Before Filling a Cell

An imputation policy must lock down **intended usage** before selecting an algorithm.

| Component | Illustrative contract |
|---|---|
| `field` | `order_amount_kvnd` |
| `entity_grain` | One order by `source,tenant,order_id` |
| `purpose` | **Internal descriptive analytics**, never replacing settlement amounts |
| `missing_semantics` | Truly missing NULLs after excluding `NOT_APPLICABLE` |
| `validity_gate` | Observed amounts must be numeric and > 0 |
| `unit/currency` | Thousands of VND, canonical unit |
| `cohort` | `channel=WEB/STORE` |
| `method` | Global mean or channel mean **for comparison** |
| `baseline` | Approved snapshot, separating fit and application |
| `min_support` | At least 5 observed values per group **in this example** |
| `maximum_missing_share` | E.g., 25% per cohort for auto-release consideration |
| `forbidden_fields` | Account ID, tax ID, beneficiary, legal identity, authoritative payment |
| `status` | OBSERVED / IMPUTED_ESTIMATE / NO_BASELINE / INVALID |
| `provenance` | Raw, method/version, n, `baseline_id`, source, as-of |
| `review_owner` | Data owner and report rule owner |
| `post-check` | KPI bias, impact, validation labels, rollback |

**The thresholds of 5 observations and 25% missingness are illustrative conventions**, not universal statistical standards. Real policies must consider uncertainty, group distributions, business consequences, and source reliability.

In this lesson's dataset, WEB is missing **40%**, exceeding the illustrative 25% limit. Thus the imputations shown are **for learning and comparing bias risk**, not for automatic approval in financial reports or claiming complete data.

### 5.1. Fields That Must Never Be Statistically Imputed

- **Personal identifiers, tax IDs, payment account numbers, beneficiaries.**
- **Reference keys** needing verification from authoritative systems.
- **Legal values** in contracts, invoices, or posted ledger entries.
- **Entitlement-determining business statuses** when evidence is absent.
- **Legally significant timestamps**, such as signature approval or actual payment time.

When missing, use **quarantine, source retry, manual review, or `UNKNOWN`**. Filling these with mean, mode, or last known value fabricates a fact **that never existed**.

## 6. Choosing an Imputation Method

| Method | How it works | Appropriate when | Main risks |
|---|---|---|---|
| **Constant/default** | Fill a fixed value | Contract states default is genuinely meaningful | Sentinels mistaken for real data; high bias |
| **Mean** | Fill mean of available observations | Fairly symmetric, low missingness, non-sensitive decisions | Shrinks variance, shifts group means, sensitive to outliers |
| **Median** | Fill median | Skewed numeric or outliers present | Creates spike at median; still fails to preserve correlations |
| **Mode** | Fill most frequent value | Categorical mode has real meaning | Hides rare categories, distorts proportions |
| **Group-wise** | Mean/median by channel, region, SKU, etc. | Groups have distinct distributions and sufficient sample size | Small cohorts, overfitting, within-group MNAR |
| **Forward-fill (LOCF)** | Carry latest valid past value | State/sensor **validly persists** for a bounded duration | Stale values, look-ahead if misordered, unsuitable for independent events |
| **Interpolation** | Interpolate across continuous time points | Sensors or signals with suitable continuity | Fabricates unobserved values, uses future data |
| **KNN / regression / ML model** | Predict from multiple observed variables | Reliable training data and proper validation exist | Leakage, bias, out-of-domain predictions, loss of explainability |
| **Multiple imputation** | Generate multiple plausible datasets, pool estimates | Analysis must reflect **uncertainty** | Requires sound assumptions and pooling methodology |
| **Leave NULL + flag** | Do not estimate; record missing state | Critical keys; correctness takes priority | Some downstream analyses fail directly on NULL |
| **Source reconciliation** | Re-ingest value from authoritative source | True source exists with access rights | Requires reconciling versions, event times, privacy |

**One method never fits all columns.** Missing **income** differs from missing **address**, **payment time**, **inventory state**, or **sensor readings**.

### 6.1. Mean/Median Do Not Preserve Distributions

Filling every missing cell with the same mean/median piles probability mass onto a single point. Even if a group mean stays unchanged, **variance, quantiles, correlations, and shape** of derived data typically distort. Never cite a "clean post-fill chart" as proof of better data.

### 6.2. Do Not Misunderstand Forward Fill

If a device reports status **ON** at 09:00 and drops at 09:05, business policy might carry ON forward briefly. Yet you cannot take an earlier order's amount to fill a new order just because they share a customer.

Forward fill requires:

- **Entity key** and trustworthy **event-time** ordering.
- **Time limit** (TTL/max gap) and reset policy.
- Distinguishing **persisting states** from **newly measured quantities**.
- Never using **future** events in outputs published for an earlier timestamp.
- Preserving `source_event_id` and `source_event_time` of the carried value.

## 7. Main Example: 20 Orders, Missingness Concentrated in WEB

Sample data consists of **10 WEB orders and 10 STORE orders** on the same business day, with `amount_kvnd` in **thousands of VND**. There are no other invalid values; all four NULLs belong to WEB.

### 7.1. WEB Channel

| Order | `amount_kvnd` | Status |
|---|---:|---|
| W01 | 100 | OBSERVED |
| W02 | 120 | OBSERVED |
| W03 | 140 | OBSERVED |
| W04 | 160 | OBSERVED |
| W05 | 180 | OBSERVED |
| W06 | 200 | OBSERVED |
| **W07** | **NULL** | MISSING |
| **W08** | **NULL** | MISSING |
| **W09** | **NULL** | MISSING |
| **W10** | **NULL** | MISSING |

Six observed WEB values:

\[
100,\ 120,\ 140,\ 160,\ 180,\ 200.
\]

Sum **900** (thousand VND), observed mean:

\[
\overline x_{\mathrm{WEB,obs}}
=\frac{900}{6}=\boxed{150}.
\]

WEB missing rate:

\[
\frac4{10}\times100=\boxed{40\%}.
\]

### 7.2. STORE Channel

| Order | `amount_kvnd` | Status |
|---|---:|---|
| S01 | 300 | OBSERVED |
| S02 | 320 | OBSERVED |
| S03 | 340 | OBSERVED |
| S04 | 360 | OBSERVED |
| S05 | 380 | OBSERVED |
| S06 | 400 | OBSERVED |
| S07 | 420 | OBSERVED |
| S08 | 440 | OBSERVED |
| S09 | 460 | OBSERVED |
| S10 | 480 | OBSERVED |

Total STORE value:

\[
300+320+\cdots+480=\boxed{3900}
\]

(thousand VND), mean:

\[
\overline x_{\mathrm{STORE,obs}}
=\frac{3900}{10}=\boxed{390}.
\]

Zero missing values in STORE.

### 7.3. Profiling Before Imputation

| Metric | WEB | STORE | ALL |
|---|---:|---:|---:|
| Total rows | 10 | 10 | **20** |
| Valid observed amount | 6 | 10 | **16** |
| Missing | **4** | 0 | **4** |
| Missing rate | **40.00%** | **0.00%** | **20.00%** |
| **Observed** total, thousand VND | 900 | 3900 | **4800** |
| Mean **over observed rows** | 150 | 390 | **300** |
| Observed record rate | 60% | 100% | **80%** |

Global mean across available values:

\[
\overline x_{\mathrm{obs}}
=\frac{900+3900}{6+10}
=\frac{4800}{16}
=\boxed{300}.
\]

Key insight: each channel holds **10/20 = 50% of total orders**, yet among the **16 orders with observed amounts**, STORE makes up **10/16 = 62.5%**. Because STORE orders are larger than WEB orders, the observed-case mean **skews toward STORE**. Even without knowing the true values of the four NULLs, we can already diagnose **cohort selection bias**.

## 8. Strategy A: Filling All NULLs with Global Mean

Choose:

\[
\widehat x_{\mathrm{global}}
=\overline x_{\mathrm{obs}}=\boxed{300}.
\]

Fill W07, W08, W09, and W10 all with **300 thousand VND**.

WEB total after filling:

\[
900+4\times300=\boxed{2100}.
\]

WEB mean after filling:

\[
2100/10=\boxed{210}.
\]

ALL mean after filling:

\[
\frac{4800+4\times300}{20}
=\boxed{300}.
\]

| Metric after global mean imputation | WEB | STORE | ALL |
|---|---:|---:|---:|
| Rows with derived value | 10 | 10 | 20 |
| Derived mean (thousand VND) | **210** | **390** | **300** |
| Derived total (thousand VND) | **2100** | **3900** | **6000** |
| Imputed value count | **4** | 0 | **4** |

This preserves the **mean of observed values** at 300 because every NULL is replaced with that exact mean. Yet that **does not prove the true mean of all 20 orders is 300**. The WEB mean gets inflated from 150 in observed orders up to 210 solely by borrowing statistics from another population.

**Business warning:** the `6000` total is an **estimate-containing derived total**; never book it as accounting revenue or verified payment amounts.

## 9. Strategy B: Filling by Channel Mean

Given `channel` is known and business-meaningful, choose:

\[
\widehat x_g
=\mathrm{AVG}(X\mid M=0,\ channel=g).
\]

On the sample data:

- WEB: observed mean **150**.
- STORE: observed mean **390**, with zero NULLs to fill.

Fill W07–W10 with **150**.

WEB total:

\[
900+4\times150=\boxed{1500}.
\]

WEB mean after filling:

\[
1500/10=\boxed{150}.
\]

ALL mean:

\[
\frac{1500+3900}{20}
=\boxed{270}.
\]

| Metric | Raw observed-case | Global mean | Channel mean |
|---|---:|---:|---:|
| Mean over used values | **300** (16 rows) | **300** (20 rows) | **270** (20 rows) |
| WEB mean | 150 (6 rows) | **210** (10 rows) | **150** (10 rows) |
| STORE mean | 390 (10 rows) | 390 (10 rows) | 390 (10 rows) |
| Amount total (thousand VND) | **4800 observed** | **6000 estimated** | **5400 estimated** |
| Source NULL count | **4** | **4** | **4** |
| Derived values generated | 0 | **4** | **4** |

Assuming **missingness is explained by `channel` and observed values within each channel represent missing values in that channel**, channel-wise imputation has a sounder basis than global mean. Yet the bolded clause is an **assumption**, not something verified from observed data.

### 9.1. Decomposing Cohort-Mix Bias

The mean over orders **with amounts** is weighted by **observed sample sizes**:

\[
\overline x_{\mathrm{observed}}
=\frac6{16}\times150+\frac{10}{16}\times390
=\boxed{300}.
\]

The mean when **each channel represents half the order population** and observed group means are assumed representative:

\[
\widehat\mu_{\mathrm{stratified}}
=0.5\times150+0.5\times390
=\boxed{270}.
\]

The **30 thousand VND/order** gap arises because **observed sample counts do not reflect true cohort proportions**. This is imbalanced sample selection, common when one source stream drops fields more often than another.

**Do not conclude `stratified mean = 270` is "the true answer".** If the missing WEB orders differ from the observed WEB distribution, the estimate remains biased.

## 10. Two Hidden Ground-Truth Scenarios: Why Imputation Alone Cannot Prove Truth

To illustrate **bias risk**, suppose a later audit recovers the true values of W07–W10. At imputation time, **these values are completely unknown** and **never used to fit baselines**.

### 10.1. Scenario A: Fairly Representative Missingness Within WEB

Suppose the four true values are:

\[
W07..W10=(120,\ 140,\ 160,\ 180).
\]

Sum of the four values: **600**. True mean of all 20 orders:

\[
\mu_{\mathrm{true,A}}
=\frac{4800+600}{20}
=\boxed{270}.
\]

| Estimator | Overall mean | Bias vs. 270 |
|---|---:|---:|
| Available-case mean | 300 | **+30** |
| Global mean imputation | 300 | **+30** |
| Group mean imputation | **270** | **0** |

In Scenario A, the four missing amounts average **150**, matching observed WEB orders. This aligns with missingness **introducing no further skew inside WEB**. Channel imputation recovers the overall mean **exactly in this example**, though it still does not recover individual order amounts.

### 10.2. Scenario B: Higher WEB Amounts Drop More Often

Suppose the true values are:

\[
W07..W10=(220,\ 240,\ 260,\ 280).
\]

Sum of the four values: **1000**. True mean:

\[
\mu_{\mathrm{true,B}}
=\frac{4800+1000}{20}
=\boxed{290}.
\]

| Estimator | Overall mean | Bias vs. 290 |
|---|---:|---:|
| Available-case mean | 300 | **+10** |
| Global mean imputation | 300 | **+10** |
| Group mean imputation | 270 | **−20** |

In **Scenario B**, global mean happens to be **closer to truth** on overall mean bias, even though it ignores the missingness mechanism. Group mean **underestimates** missing WEB amounts because missingness still depends on value inside WEB.

**Takeaways:**

1. No method is **guaranteed always accurate** from available data alone.
2. Grouping reduces **cohort-mix** bias, yet cannot fix all forms of MNAR.
3. When missingness cannot be verified, use **sensitivity analysis** or **plausible value intervals**, not just one point estimate.
4. Matching the overall mean in one scenario **does not make individual imputed values ground truth**.

### 10.3. Sensitivity to the Mean of Missing Cells

Let \(m\) be the **true yet unknown mean of the four missing cells**. The overall mean across 20 orders is:

\[
\mu_{\mathrm{all}}(m)
=\frac{4800+4m}{20}
=\boxed{240+0.2m}.
\]

If domain knowledge indicates \(m\) could range from **100 to 300** (illustrative assumption—must be justified in practice), then:

\[
\mu_{\mathrm{all}}\in
[240+0.2\times100,\ 240+0.2\times300]
=\boxed{[260,300]}.
\]

Allowing higher \(m\) shifts the interval. **Never treat `[100,300]` as a universal data bound**; establish bounds from contracts, historical data, or source investigation.

For risk reporting, an **interval with explicit assumptions** is usually more honest than a single number presented as an exact measurement.

## 11. "Fully Populated" Data Can Distort Distributions

A less obvious consequence is that **mean imputation shrinks dispersion**.

The six observed WEB values:

\[
100,120,140,160,180,200
\]

have mean **150**. Sum of squared deviations around the mean:

\[
(100-150)^2+(120-150)^2+\cdots+(200-150)^2
=\boxed{7000}.
\]

Sample variance across the six observed values:

\[
s^2_{\mathrm{WEB,observed}}
=7000/(6-1)=\boxed{1400}.
\]

Replacing all four NULLs with **150** produces 10 values where the four new points contribute **0** to squared deviations. Sample variance becomes:

\[
s^2_{\mathrm{WEB,imputed}}
=7000/(10-1)
\approx\boxed{777.78}.
\]

**Variance drops from 1400 down to 777.78** with zero evidence that shopping behavior actually became less variable. Moreover, medians, quantiles, and histogram shapes acquire an **artificial spike at 150**.

Downstream consequences can include:

- **Artificially narrow** confidence intervals if imputation uncertainty is ignored.
- Predictive models **over-learning the mean value**.
- Attenuated or distorted correlations between amount and other variables.
- Drift detectors spotting a new spike because the same value was filled repeatedly.
- Artificially lowered shares of orders exceeding business thresholds.
- Transaction counts, monetary totals, and group distributions losing semantic equivalence between **raw** and **derived**.

### 11.1. The "Imputed" Label Is Part of the Data

Always keep at minimum:

~~~text
record_id
amount_raw
amount_imputed
was_imputed
imputation_method
imputation_rule_version
baseline_id
baseline_group
baseline_sample_n
source_snapshot_id
evaluated_at
imputed_at
imputation_status
missing_reason
~~~

Downstream consumers must be able to request **"observed actual amounts only"**, **"derived amounts with distinguishing flags"**, or **"reject estimated values"**.

## 12. Choosing Baselines and Preventing Data Leakage

Mean/model imputation must be **fit** on an approved dataset, then **applied** to new data. If tooling includes future rows or test sets when fitting and evaluates predictions on them, it causes **data leakage**.

### 12.1. Proper Sequence for Predictive Modeling

~~~mermaid
flowchart TD
    A["Raw + source contract + snapshot"] --> B["Classify missing, invalid, not-applicable"]
    B --> C["Split train/validation/test by time/entity"]
    C --> D["Fit imputer ONLY on permitted train set"]
    D --> E["Freeze baseline, group stats, encoder, version"]
    E --> F["Apply to validation/test/production"]
    F --> G["Retain imputed flag + provenance + uncertainty"]
    G --> H["Evaluate downstream and cohort bias"]
    H --> I["Review/approve or rollback"]
~~~

**Never fit on test data** and evaluate model performance on that same test set as if unseen. In time series, never use observations **after event time** to backfill a record and publish a real-time prediction for the earlier timestamp.

**The lesson example** fits on observed amounts **within the same snapshot** purely to demonstrate statistical computations and selection bias—**not as a production predictive pipeline**. Real deployments must explicitly decide whether current batches are allowed for **retrospective descriptive analytics** or whether a **frozen historical baseline** is mandatory.

### 12.2. Group Baselines and Fallbacks

A policy:

1. Select a baseline matching **metric, currency/unit, source/cohort, and effective time**.
2. If the cohort has sufficient `sample_n`, apply the approved estimator.
3. If sample size is too small, **do not fall back automatically to global mean** since global distributions may differ.
4. Optionally use an **approved parent cohort verified for similarity** or historical baseline with authorization.
5. If no reliable baseline exists, keep NULL and `NO_BASELINE/NEEDS_REVIEW`.
6. Report **unimputable rate**, `fallback_level`, and **repeated source-error counts**.

Some cases cannot be imputed because **no valid business logic exists**, not for lack of a cleverer algorithm.

## 13. PostgreSQL: Creating Reproducible Example Data

The statements below use **`TEMP TABLE`s** in one PostgreSQL session; production data is untouched.

Assume `business_date=2026-12-09` and fixed `loaded_at` to illustrate a reproducible snapshot. `amount_kvnd` is **thousands of VND**, not VND. All present values are `> 0` per contract.

~~~sql
CREATE TEMP TABLE dq_demo_orders_missing (
    order_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL CHECK (
        channel IN ('WEB','STORE')
    ),
    amount_kvnd NUMERIC(12,2),
    business_date DATE NOT NULL,
    loaded_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_demo_orders_missing
    (order_id,channel,amount_kvnd,business_date,loaded_at)
VALUES
('W01','WEB',100,'2026-12-09','2026-12-10 08:00+07'),
('W02','WEB',120,'2026-12-09','2026-12-10 08:00+07'),
('W03','WEB',140,'2026-12-09','2026-12-10 08:00+07'),
('W04','WEB',160,'2026-12-09','2026-12-10 08:00+07'),
('W05','WEB',180,'2026-12-09','2026-12-10 08:00+07'),
('W06','WEB',200,'2026-12-09','2026-12-10 08:00+07'),
('W07','WEB',NULL,'2026-12-09','2026-12-10 08:00+07'),
('W08','WEB',NULL,'2026-12-09','2026-12-10 08:00+07'),
('W09','WEB',NULL,'2026-12-09','2026-12-10 08:00+07'),
('W10','WEB',NULL,'2026-12-09','2026-12-10 08:00+07'),

('S01','STORE',300,'2026-12-09','2026-12-10 08:00+07'),
('S02','STORE',320,'2026-12-09','2026-12-10 08:00+07'),
('S03','STORE',340,'2026-12-09','2026-12-10 08:00+07'),
('S04','STORE',360,'2026-12-09','2026-12-10 08:00+07'),
('S05','STORE',380,'2026-12-09','2026-12-10 08:00+07'),
('S06','STORE',400,'2026-12-09','2026-12-10 08:00+07'),
('S07','STORE',420,'2026-12-09','2026-12-10 08:00+07'),
('S08','STORE',440,'2026-12-09','2026-12-10 08:00+07'),
('S09','STORE',460,'2026-12-09','2026-12-10 08:00+07'),
('S10','STORE',480,'2026-12-09','2026-12-10 08:00+07');

CREATE TEMP VIEW dq_demo_orders_scoped AS
SELECT *
FROM dq_demo_orders_missing
WHERE business_date = DATE '2026-12-09'
  AND loaded_at <= TIMESTAMPTZ
      '2026-12-10 12:00+07';
~~~

**Snapshot consistency:** the lesson uses one single `as_of` timestamp. In real systems, if a source updates an order later, durable snapshots or CDC state are needed; filtering `loaded_at <= as_of` on a mutable current table **cannot** reproduce history if rows are updated in place.

### 13.1. Measuring Missingness Before Filling

~~~sql
SELECT
    channel,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd IS NULL
    ) AS missing_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd IS NOT NULL
          AND amount_kvnd <= 0
    ) AS invalid_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd > 0
    ) AS observed_valid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE amount_kvnd IS NULL
        ) / NULLIF(COUNT(*),0), 2
    ) AS raw_missing_pct,
    SUM(amount_kvnd) FILTER (
        WHERE amount_kvnd > 0
    ) AS observed_sum_kvnd,
    ROUND(
        AVG(amount_kvnd) FILTER (
            WHERE amount_kvnd > 0
        ), 2
    ) AS observed_mean_kvnd
FROM dq_demo_orders_scoped
GROUP BY channel
ORDER BY channel;
~~~

Output:

| channel | total_rows | missing_rows | invalid_rows | observed_valid_rows | raw_missing_pct | observed_sum_kvnd | observed_mean_kvnd |
|---|---:|---:|---:|---:|---:|---:|---:|
| STORE | 10 | 0 | 0 | 10 | **0.00** | **3900** | **390.00** |
| WEB | 10 | 4 | 0 | 6 | **40.00** | **900** | **150.00** |

**Never use `COUNT(amount_kvnd)` as total record count** because `COUNT(col)` ignores NULLs. Use `COUNT(*)` as the raw missing-rate denominator after scoping to records **expected to have an amount**.

## 14. PostgreSQL: Global Baseline vs. Channel Baseline

In an **illustrative same-batch comparison**, we compute means from **only present and valid values**. When real pipelines must fit from history, replace the `eligible` CTE with an approved, versioned baseline table.

~~~sql
WITH eligible AS (
    SELECT channel, amount_kvnd
    FROM dq_demo_orders_scoped
    WHERE amount_kvnd > 0
),
global_stats AS (
    SELECT
        COUNT(*) AS n,
        AVG(amount_kvnd) AS mean_kvnd,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS median_kvnd
    FROM eligible
),
channel_stats AS (
    SELECT
        channel,
        COUNT(*) AS n,
        AVG(amount_kvnd) AS mean_kvnd,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS median_kvnd
    FROM eligible
    GROUP BY channel
)
SELECT
    c.channel,
    c.n AS channel_support_n,
    ROUND(c.mean_kvnd,2) AS channel_mean,
    ROUND(c.median_kvnd::NUMERIC,2) AS channel_median,
    g.n AS global_support_n,
    ROUND(g.mean_kvnd,2) AS global_mean
FROM channel_stats AS c
CROSS JOIN global_stats AS g
ORDER BY c.channel;
~~~

Output:

| channel | channel_support_n | channel_mean | channel_median | global_support_n | global_mean |
|---|---:|---:|---:|---:|---:|
| STORE | 10 | **390.00** | **390.00** | 16 | **300.00** |
| WEB | 6 | **150.00** | **150.00** | 16 | **300.00** |

**Median happens to equal mean in this dataset because each group is a symmetric progression.** That does not mean the two methods are equivalent on real or skewed distributions.

### 14.1. Using Historical Baselines in Production

A reference table can store:

~~~text
baseline_id
field_name
unit
currency
source_system
cohort_key
train_window_start
train_window_end
fitted_at
fit_snapshot_id
sample_n
missing_n
mean_value
median_value
method_version
eligibility_rule_version
approved_at
valid_from
valid_to
baseline_status
~~~

When applying, select **the exact baseline active at evaluation time**, rather than recomputing means on every partial load. In streaming, avoid letting **means shift by ingestion time** so two records from the same day do not receive unexplained differing estimates.

## 15. PostgreSQL: Outputting Two Imputation Options Without Overwriting Raw

Create a `TEMP VIEW` to **compare** global mean and channel mean. Present, valid values are **preserved unchanged**. For groups with fewer than **5 observed samples**, keep NULL and emit `NO_BASELINE` rather than defaulting to global mean.

~~~sql
CREATE TEMP VIEW dq_demo_imputation_results AS
WITH scoped AS (
    SELECT *
    FROM dq_demo_orders_scoped
),
eligible AS (
    SELECT *
    FROM scoped
    WHERE amount_kvnd > 0
),
global_baseline AS (
    SELECT
        COUNT(*) AS support_n,
        AVG(amount_kvnd) AS mean_kvnd
    FROM eligible
),
group_baseline AS (
    SELECT
        channel,
        COUNT(*) AS support_n,
        AVG(amount_kvnd) AS mean_kvnd
    FROM eligible
    GROUP BY channel
)
SELECT
    s.order_id, s.channel, s.business_date,
    s.amount_kvnd AS amount_raw_kvnd,
    (s.amount_kvnd IS NULL) AS was_missing,
    gb.support_n AS channel_support_n,
    gb.mean_kvnd AS channel_baseline_mean,
    all_b.support_n AS global_support_n,
    all_b.mean_kvnd AS global_baseline_mean,

    CASE
        WHEN s.amount_kvnd > 0
            THEN s.amount_kvnd
        WHEN s.amount_kvnd IS NULL
          AND all_b.support_n >= 5
            THEN all_b.mean_kvnd
        ELSE NULL
    END AS amount_after_global,

    CASE
        WHEN s.amount_kvnd > 0
            THEN s.amount_kvnd
        WHEN s.amount_kvnd IS NULL
          AND gb.support_n >= 5
            THEN gb.mean_kvnd
        ELSE NULL
    END AS amount_after_channel,

    CASE
        WHEN s.amount_kvnd IS NOT NULL
         AND s.amount_kvnd <= 0 THEN 'INVALID_VALUE'
        WHEN s.amount_kvnd IS NOT NULL
            THEN 'OBSERVED_VALID'
        WHEN gb.support_n >= 5
            THEN 'IMPUTED_ESTIMATE'
        ELSE 'NO_BASELINE'
    END AS channel_imputation_status,

    CASE
        WHEN s.amount_kvnd IS NULL
          AND gb.support_n >= 5
            THEN 'CHANNEL_MEAN_DEMO_V1'
        WHEN s.amount_kvnd IS NOT NULL
            THEN 'NONE'
        ELSE 'NOT_APPLIED'
    END AS channel_method,

    'dq-demo-20261210T1200'::TEXT
        AS source_snapshot_id,
    'in-batch-demo-v1'::TEXT
        AS baseline_id,
    TIMESTAMPTZ '2026-12-10 12:00+07'
        AS evaluated_at

FROM scoped AS s
LEFT JOIN group_baseline AS gb
  ON gb.channel = s.channel
CROSS JOIN global_baseline AS all_b;
~~~

Inspect originally missing rows:

~~~sql
SELECT
    order_id, channel, amount_raw_kvnd,
    ROUND(amount_after_global,2) AS global_imputed,
    ROUND(amount_after_channel,2) AS channel_imputed,
    channel_support_n,
    channel_method, channel_imputation_status
FROM dq_demo_imputation_results
WHERE was_missing
ORDER BY order_id;
~~~

Output:

| order_id | raw | global_imputed | channel_imputed | channel_support_n | channel_method | status |
|---|---|---:|---:|---:|---|---|
| W07 | NULL | **300** | **150** | 6 | CHANNEL_MEAN_DEMO_V1 | IMPUTED_ESTIMATE |
| W08 | NULL | **300** | **150** | 6 | CHANNEL_MEAN_DEMO_V1 | IMPUTED_ESTIMATE |
| W09 | NULL | **300** | **150** | 6 | CHANNEL_MEAN_DEMO_V1 | IMPUTED_ESTIMATE |
| W10 | NULL | **300** | **150** | 6 | CHANNEL_MEAN_DEMO_V1 | IMPUTED_ESTIMATE |

**Output is a derived estimate, not a correction.** The four original amounts stay NULL in the source table.

### 15.1. Computing Sums/Means Post-Fill

~~~sql
SELECT
    channel,
    COUNT(*) AS record_n,
    COUNT(*) FILTER (
        WHERE was_missing
    ) AS source_missing_n,
    ROUND(AVG(amount_raw_kvnd),2) AS observed_mean,
    ROUND(AVG(amount_after_global),2) AS global_mean,
    ROUND(AVG(amount_after_channel),2) AS channel_mean,
    ROUND(SUM(amount_raw_kvnd),2) AS observed_sum,
    ROUND(SUM(amount_after_global),2) AS global_sum,
    ROUND(SUM(amount_after_channel),2) AS channel_sum
FROM dq_demo_imputation_results
GROUP BY channel
ORDER BY channel;
~~~

Output:

| channel | record_n | source_missing_n | observed_mean | global_mean | channel_mean | observed_sum | global_sum | channel_sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| STORE | 10 | 0 | 390 | 390 | 390 | 3900 | 3900 | 3900 |
| WEB | 10 | 4 | 150 | 210 | 150 | 900 | 2100 | 1500 |

Overall population summary:

~~~sql
SELECT
    COUNT(*) AS total_records,
    COUNT(amount_raw_kvnd) AS observed_count,
    COUNT(*) FILTER (
        WHERE was_missing
    ) AS missing_count,
    COUNT(amount_after_global) AS usable_global_count,
    COUNT(amount_after_channel) AS usable_channel_count,
    ROUND(AVG(amount_raw_kvnd),2) AS observed_mean,
    ROUND(AVG(amount_after_global),2) AS global_mean,
    ROUND(AVG(amount_after_channel),2) AS channel_mean,
    ROUND(SUM(amount_raw_kvnd),2) AS observed_sum,
    ROUND(SUM(amount_after_global),2) AS global_sum,
    ROUND(SUM(amount_after_channel),2) AS channel_sum
FROM dq_demo_imputation_results;
~~~

Output:

| total_records | observed_count | missing_count | usable_global_count | usable_channel_count | observed_mean | global_mean | channel_mean | observed_sum | global_sum | channel_sum |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **20** | **16** | **4** | **20** | **20** | **300** | **300** | **270** | **4800** | **6000** | **5400** |

**Never interpret `usable_channel_count=20` as raw completeness = 100%.** That is the **count of usable derived values under this illustrative method**; raw completeness remains **16/20 = 80%**.

### 15.2. Post-Imputation KPIs Must Preserve the Initial Denominator

~~~sql
SELECT
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
        WHERE amount_raw_kvnd IS NULL
    ) AS source_missing_rows,
    COUNT(*) FILTER (
        WHERE channel_imputation_status = 'IMPUTED_ESTIMATE'
    ) AS imputed_rows,
    COUNT(*) FILTER (
        WHERE channel_imputation_status = 'NO_BASELINE'
    ) AS no_baseline_rows,
    COUNT(*) FILTER (
        WHERE channel_imputation_status = 'OBSERVED_VALID'
    ) AS observed_valid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE amount_raw_kvnd IS NULL
        ) / NULLIF(COUNT(*),0),2
    ) AS raw_missing_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE channel_imputation_status = 'IMPUTED_ESTIMATE'
        ) / NULLIF(COUNT(*),0),2
    ) AS population_imputation_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE channel_imputation_status = 'IMPUTED_ESTIMATE'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE amount_raw_kvnd IS NULL
        ),0),2
    ) AS missing_cells_imputed_pct
FROM dq_demo_imputation_results;
~~~

Output:

| input_rows | source_missing_rows | imputed_rows | no_baseline_rows | observed_valid_rows | raw_missing_pct | population_imputation_pct | missing_cells_imputed_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **20** | **4** | **4** | **0** | **16** | **20.00** | **20.00** | **100.00** |

**100% of missing cells having an estimate** does not mean source data was 100% recovered or the model achieved 100% accuracy. It states only that **4/4 missing cells received a derived value from this method**.

## 16. When a Group Is Too Small: Do Not Auto-Fallback to Global Mean

Suppose a new `PARTNER` channel has 3 observed orders and 12 missing orders. Taking a within-group mean carries high uncertainty. Yet taking the WEB/STORE combined mean may be even worse because the new source differs in business behavior.

A transparent policy:

| Condition | Outcome | Action |
|---|---|---|
| Raw has valid value | OBSERVED_VALID | Keep unchanged |
| Raw missing, group has enough n, policy allows | IMPUTED_ESTIMATE | Produce derived value; save baseline/method |
| Group lacks sample size | NO_BASELINE | Keep NULL; consider historical baseline or approved parent cohort |
| Raw invalid domain/parse error | INVALID_VALUE | Do not label MISSING; fix/reconcile separately |
| Missing due to `NOT_APPLICABLE` | NOT_APPLICABLE | Do not fill |
| Missing on imputation-forbidden field | BLOCKED_BY_POLICY | Quarantine/review; never fabricate values |
| Snapshot unfinalized | PROVISIONAL_WAIT_SOURCE | Wait for authoritative data or watermark |
| Missing mechanism unknown | UNKNOWN_BIAS_RISK | Run sensitivity analysis and restrict usage |

In the example, even though WEB has **6 samples** exceeding `min_support=5`, **40% missingness** can still trigger a policy block on auto-release. **Having enough n to compute a number ≠ having enough evidence to publish sensitive outputs.**

## 17. Bounded Forward Fill: A Different Case from Order Amounts

**Never apply forward fill to order `amount`** in the example because each order is an independent transaction. However, a **state-persisting sensor metric** can follow different rules.

Suppose device D1 measures `temperature_c`:

| Device | Time | Raw value |
|---|---|---:|
| D1 | 09:00 | 21.0 |
| D1 | 09:15 | NULL |
| D1 | 10:00 | NULL |
| D1 | 12:30 | NULL |
| D2 | 09:00 | 30.0 |
| D2 | 10:00 | NULL |

Under a **monitoring-only** contract:

- Allow carry-forward for **at most 30 minutes**.
- Only from the **same device**, same unit, and verified configuration.
- Use **past** sources `source_time < target_time`.
- Never carry invalid or reset samples.
- Beyond 30 minutes, keep NULL and `STALE_NO_FILL`.

~~~sql
CREATE TEMP TABLE dq_demo_sensor (
    device_id TEXT NOT NULL,
    measured_at TIMESTAMPTZ NOT NULL,
    temperature_c NUMERIC(6,2),
    PRIMARY KEY (device_id,measured_at)
);

INSERT INTO dq_demo_sensor VALUES
('D1','2026-12-09 09:00+07',21.0),
('D1','2026-12-09 09:15+07',NULL),
('D1','2026-12-09 10:00+07',NULL),
('D1','2026-12-09 12:30+07',NULL),
('D2','2026-12-09 09:00+07',30.0),
('D2','2026-12-09 10:00+07',NULL);

SELECT
    s.device_id, s.measured_at,
    s.temperature_c AS raw_temperature,
    prev.temperature_c AS previous_valid,
    prev.measured_at AS previous_time,
    CASE
        WHEN s.temperature_c IS NOT NULL THEN s.temperature_c
        ELSE prev.temperature_c
    END AS derived_temperature,
    CASE
        WHEN s.temperature_c IS NOT NULL THEN 'OBSERVED'
        WHEN prev.measured_at IS NOT NULL THEN 'FORWARD_FILLED'
        ELSE 'STALE_NO_FILL'
    END AS result_code
FROM dq_demo_sensor AS s
LEFT JOIN LATERAL (
    SELECT
        p.temperature_c, p.measured_at
    FROM dq_demo_sensor AS p
    WHERE p.device_id = s.device_id
      AND p.measured_at < s.measured_at
      AND p.measured_at >=
          s.measured_at - INTERVAL '30 minutes'
      AND p.temperature_c IS NOT NULL
    ORDER BY p.measured_at DESC
    LIMIT 1
) AS prev ON TRUE
ORDER BY s.device_id,s.measured_at;
~~~

Output:

- D1/09:15 is filled with **21.0** from D1/09:00 (15 minutes gap).
- D1/10:00 is **not** filled because the valid 09:00 reading was 60 minutes earlier.
- D1/12:30 is **not** filled.
- D2/10:00 is **not** filled because 09:00 was 60 minutes earlier.

**Never use a forward-filled row as a new source to extend validity.** The query pulls only genuinely observed `temperature_c`, preventing one 09:00 sample from turning into a "fresh source" at 09:15 and chaining endlessly across consecutive NULLs.

If ambient temperature changes rapidly or safety requirements apply, **even 30 minutes may be too long**. TTLs and volatility rules must be approved by the domain owner.

## 18. Java 17: Preserving Raw and Comparing Two Methods

The Java 17 program below reproduces the 20 rows. It:

1. Counts raw missingness by channel.
2. Computes **global mean** over observed values.
3. Computes **channel mean** over observed values within each group.
4. Never mutates original `Order` objects.
5. **Skips imputation** for groups below `minSupport=5`.
6. Records derived outputs with `status`, `method`, `supportN`, and `wasMissing` flag.
7. Computes totals/means per method and reports raw completeness separately.

For testability, `amountKvnd` uses `Long` in whole thousands of VND, and means use `double`. **This is an analytical simulation**, not financial ledger accounting; real money must use `NUMERIC`/`BigDecimal` and explicit rounding rules.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class MissingValueImputation {
    record Order(String id, String channel, Long amountKvnd) {}

    record Baseline(int sampleN, double meanKvnd) {}

    record Derived(
        String orderId,
        String channel,
        Long raw,
        Double globalAmount,
        Double channelAmount,
        boolean wasMissing,
        String status,
        String method,
        int baselineSampleN
    ) {}

    static Baseline fit(List<Long> observed) {
        if (observed.isEmpty()) {
            throw new IllegalArgumentException("No observed amounts");
        }
        double mean = observed.stream()
            .mapToLong(Long::longValue)
            .average()
            .orElseThrow();
        return new Baseline(observed.size(), mean);
    }

    static List<Order> input() {
        return List.of(
            new Order("W01","WEB",100L),
            new Order("W02","WEB",120L),
            new Order("W03","WEB",140L),
            new Order("W04","WEB",160L),
            new Order("W05","WEB",180L),
            new Order("W06","WEB",200L),
            new Order("W07","WEB",null),
            new Order("W08","WEB",null),
            new Order("W09","WEB",null),
            new Order("W10","WEB",null),

            new Order("S01","STORE",300L),
            new Order("S02","STORE",320L),
            new Order("S03","STORE",340L),
            new Order("S04","STORE",360L),
            new Order("S05","STORE",380L),
            new Order("S06","STORE",400L),
            new Order("S07","STORE",420L),
            new Order("S08","STORE",440L),
            new Order("S09","STORE",460L),
            new Order("S10","STORE",480L)
        );
    }

    static void summary(
        String name, List<Derived> output,
        String channel
    ) {
        int count = 0, rawObserved = 0, imputed = 0;
        double globalSum = 0, channelSum = 0;

        for (Derived d : output) {
            if (!"ALL".equals(channel)
                    && !channel.equals(d.channel())) {
                continue;
            }
            count++;
            if (d.raw() != null) rawObserved++;
            if (d.wasMissing()
                    && "IMPUTED_ESTIMATE".equals(d.status())) {
                imputed++;
            }
            if (d.globalAmount() != null) {
                globalSum += d.globalAmount();
            }
            if (d.channelAmount() != null) {
                channelSum += d.channelAmount();
            }
        }

        // Sample data has sufficient baselines, so both denominators equal count.
        System.out.printf(Locale.ROOT,
            "%s n=%d raw_observed=%d raw_missing=%d "
            + "imputed=%d global_sum=%.2f global_mean=%.2f "
            + "channel_sum=%.2f channel_mean=%.2f%n",
            name, count, rawObserved, count-rawObserved,
            imputed, globalSum, globalSum/count,
            channelSum, channelSum/count);
    }

    public static void main(String[] args) {
        List<Order> records = input();
        final int minSupport = 5;

        List<Long> globalObserved = new ArrayList<>();
        Map<String, List<Long>> observedByChannel =
            new TreeMap<>();

        for (Order row : records) {
            Long amount = row.amountKvnd();
            if (amount != null && amount > 0) {
                globalObserved.add(amount);
                observedByChannel.computeIfAbsent(
                    row.channel(), ignored -> new ArrayList<>()
                ).add(amount);
            }
        }

        Baseline global = fit(globalObserved);
        Map<String, Baseline> groupBaselines = new HashMap<>();
        for (var e : observedByChannel.entrySet()) {
            groupBaselines.put(e.getKey(), fit(e.getValue()));
        }

        List<Derived> results = new ArrayList<>();
        for (Order row : records) {
            Long raw = row.amountKvnd();
            Baseline local = groupBaselines.get(row.channel());

            boolean missing = raw == null;
            boolean invalid = raw != null && raw <= 0;

            Double globalAmount = null;
            Double channelAmount = null;
            String status;
            String method;

            if (invalid) {
                status = "INVALID_VALUE";
                method = "NOT_APPLIED";
            } else if (!missing) {
                globalAmount = raw.doubleValue();
                channelAmount = raw.doubleValue();
                status = "OBSERVED_VALID";
                method = "NONE";
            } else {
                if (global.sampleN() >= minSupport) {
                    globalAmount = global.meanKvnd();
                }
                if (local != null
                        && local.sampleN() >= minSupport) {
                    channelAmount = local.meanKvnd();
                    status = "IMPUTED_ESTIMATE";
                    method = "CHANNEL_MEAN_DEMO_V1";
                } else {
                    status = "NO_BASELINE";
                    method = "NOT_APPLIED";
                }
            }

            results.add(new Derived(
                row.id(), row.channel(), raw,
                globalAmount, channelAmount, missing,
                status, method,
                local == null ? 0 : local.sampleN()
            ));
        }

        System.out.printf(Locale.ROOT,
            "global observed_n=%d mean=%.2f%n",
            global.sampleN(), global.meanKvnd());
        for (var entry : new TreeMap<>(groupBaselines).entrySet()) {
            System.out.printf(Locale.ROOT,
                "%s observed_n=%d mean=%.2f%n",
                entry.getKey(), entry.getValue().sampleN(),
                entry.getValue().meanKvnd());
        }

        for (Derived d : results) {
            if (d.wasMissing()) {
                System.out.printf(Locale.ROOT,
                    "%s status=%s raw=null global=%.2f "
                    + "by_channel=%.2f support_n=%d%n",
                    d.orderId(), d.status(), d.globalAmount(),
                    d.channelAmount(), d.baselineSampleN());
            }
        }

        summary("WEB", results, "WEB");
        summary("STORE", results, "STORE");
        summary("ALL", results, "ALL");
    }
}
~~~

Expected output:

~~~text
global observed_n=16 mean=300.00
STORE observed_n=10 mean=390.00
WEB observed_n=6 mean=150.00
W07 status=IMPUTED_ESTIMATE raw=null global=300.00 by_channel=150.00 support_n=6
W08 status=IMPUTED_ESTIMATE raw=null global=300.00 by_channel=150.00 support_n=6
W09 status=IMPUTED_ESTIMATE raw=null global=300.00 by_channel=150.00 support_n=6
W10 status=IMPUTED_ESTIMATE raw=null global=300.00 by_channel=150.00 support_n=6
WEB n=10 raw_observed=6 raw_missing=4 imputed=4 global_sum=2100.00 global_mean=210.00 channel_sum=1500.00 channel_mean=150.00
STORE n=10 raw_observed=10 raw_missing=0 imputed=0 global_sum=3900.00 global_mean=390.00 channel_sum=3900.00 channel_mean=390.00
ALL n=20 raw_observed=16 raw_missing=4 imputed=4 global_sum=6000.00 global_mean=300.00 channel_sum=5400.00 channel_mean=270.00
~~~

### 18.1. Safety Boundaries of the Example Code

- `globalAmount` and `channelAmount` are **estimated values**, not authoritative `amount`.
- The program handles `status=NO_BASELINE` for small cohorts; `summary` divides by `count` only because **every cell in this specific dataset has an estimate**. With real data, take `COUNT` of non-NULL derived values and report **coverage** separately rather than assuming denominator equals input count.
- Never use `double` for settlement money; `BigDecimal`/`NUMERIC` with explicit rounding rules is appropriate.
- Fitting on same-batch observations merely **illustrates the math**; production predictive models require train/validation/test splits and time-effective baselines.
- Do not process `NOT_APPLICABLE` through generic NULL logic; add `missing_reason`, usage rights, and contract eligibility.
- If raw has `amount <= 0`, the code marks `INVALID_VALUE` and skips imputation; invalid inputs must be handled separately.
- Pin **source snapshot**, **model/baseline version**, **method policy**, `evaluated_at`, and rule-owner approval.

## 19. Evaluating Imputation Quality: What Is Measurable and What Is Not?

You cannot compute \(\mathrm{MAE}\) on **truly unknown** values. Evaluation requires **verified ground-truth values** or controlled experiments.

### 19.1. Artificial Masking on Observed Data

Procedure:

1. Select rows with **verified ground-truth values** as a holdout set.
2. **Mask** values in a subset following a **documented masking design** for the imputer to predict.
3. Fit only on the **unmasked** portion; never leak holdout values into the baseline.
4. Compare predictions against holdout ground truth.
5. Repeat across multiple folds/times/sources to check stability.
6. Publish **group-level errors**, raw missingness profiles, confidence intervals, and representativeness bounds.

Example **leave-one-out** check on the six observed WEB rows. Masking W02=120 gives a remaining five-row mean:

\[
(100+140+160+180+200)/5=\boxed{156}.
\]

Absolute error on W02:

\[
|156-120|=\boxed{36}.
\]

Masking W05=180 gives a remaining five-row mean:

\[
(100+120+140+160+200)/5=\boxed{144},
\]

and absolute error:

\[
|144-180|=\boxed{36}.
\]

Both checks show **mean imputation does not recover individual orders accurately**, even when the group mean is well estimated. They **do not prove** the error on W07–W10 because true missingness may differ from **simulated random masking**.

### 19.2. Evaluation Metrics

| KPI | Formula / measurement | Denominator and limits |
|---|---|---|
| **MAE** | \(\frac1n\sum|\hat x_i-x_i|\) | Only on ground-truth labeled data |
| **RMSE** | \(\sqrt{\frac1n\sum(\hat x_i-x_i)^2}\) | Sensitive to large errors; same unit as data |
| **Median absolute error** | Median of \(|\hat x_i-x_i|\) | More robust to outliers than RMSE |
| **Group bias** | Mean of \(\hat x-x\) by channel/cohort | Sign shows over/underestimation |
| **Distribution distance** | Quantile/PSI/KS/JSD gap between reference and derived data | Needs matching scope/method; does not directly measure accuracy |
| **Downstream metric change** | Predicted revenue, conversion, model score when swapping imputers | Evaluate empirically without leakage |
| **Imputation coverage** | Estimated missing cells / eligible missing cells | Measures fill rate, **not correctness** |
| **No-baseline rate** | Missing lacking reliable baseline / eligible missing | Report reason and cohort |
| **Source raw completeness** | Valid observed raw / records requiring field | **Unchanged** post-imputation |
| **Provenance completeness** | Derived records with full method/version/source/time / derived records | Protects audit and rollback |

### 19.3. Evaluation Bias from Unrepresentative Masking

If true missingness occurs on **high-value orders**, while artificial masking samples randomly from observed orders, the imputer may score great MAE on masked tests yet suffer **severe bias on actual missing cells**.

Recommendations:

- Inspect missing rates across **source, channel, device, time, and value proxies**.
- Run stress scenarios, e.g., assuming missing cells are **20%, 50%, or 100%** higher than the group mean.
- Reconcile a sample against an **authoritative secondary source** if lawful and feasible.
- Apply sampling weights when verified labels do not represent the population.
- Publish **uncertainty/assumptions** rather than a single confident accuracy figure.

**A missingness mechanism cannot be "fixed" merely by swapping algorithms.** When missingness is systemic, fixing the root cause at the source usually yields far more value than tuning a fancier imputation model.

## 20. Multiple Imputation and Uncertainty

Single imputation (filling one value) tempts downstream users into treating \(\hat x\) as a real observation. **Multiple imputation** offers an alternative for statistical analysis:

1. Generate **multiple plausible completed datasets** under a stated model and missingness assumptions.
2. Run the **same analysis** on each dataset.
3. Pool results to reflect both within-imputation and between-imputation variance.

This is an approach for **managing uncertainty** in statistical estimates, **not proving cell-level accuracy**. Outcomes depend on the model, MAR/MNAR assumptions, predictors, and pooling rules. Where true receipts/IDs are required, multiple imputation still cannot turn simulated guesses into truth.

When reporting, present **central estimates + uncertainty bounds** instead of a single "complete" number. Deterministic KPIs such as **actual issued invoice count** must still rely strictly on **verified sources**, never simulation expectations.

### 20.1. Missingness Indicators Carry Signal Too

A `was_missing` flag can be informative for models: for example, a missing `address` may correlate with a distinct onboarding flow. However:

- Including an indicator in models requires checking for **operational workflow leakage**.
- Indicators can proxy protected customer groups or source systems; monitor group fairness as permitted.
- Never discard the indicator post-imputation, lest models and reviewers lose track of real vs. estimated values.
- Never use missingness flags for discriminatory decisions or inferring intentionally withheld private attributes.

## 21. Risk-Based Workflow for Missing Data

~~~mermaid
flowchart TD
    A["Raw record + source snapshot"] --> B["Check grain, schema, time, missing semantics"]
    B --> C{"Is value truly missing?"}
    C -- "No" --> D["OBSERVED / INVALID / NOT_APPLICABLE per contract"]
    C -- "Yes" --> E{"Recoverable from authoritative source?"}
    E -- "Yes" --> F["SOURCE_RECOVERY + evidence + correction version"]
    E -- "No" --> G{"Field/output permits estimation?"}
    G -- "No" --> H["NO_IMPUTATION + quarantine/review"]
    G -- "Yes" --> I["Pick matching as-of/cohort baseline + fit version"]
    I --> J{"Sufficient support and policy?"}
    J -- "No" --> K["NO_BASELINE / PROVISIONAL"]
    J -- "Yes" --> L["Derived imputation + was_missing + provenance"]
    L --> M["Validate: bias, MAE/holdout, distribution, downstream"]
    M --> N{"Approved for this purpose?"}
    N -- "Yes" --> O["Publish derived view + risk labeling"]
    N -- "No" --> H
    F --> P["Re-evaluate quality + source lineage"]
    O --> P
    K --> P
    H --> P
~~~

**Priority action order:**

1. Identify **why it is missing**: not applicable, late source, parse error, missing source document, or intentional deletion?
2. Check whether **true data can be recovered**.
3. For critical fields, consider **blocking, quarantine, review, or `UNKNOWN`**.
4. Where estimation is permitted, choose an evidenced method and cohort.
5. Keep **raw and imputed in two distinct columns/layers**.
6. Measure **coverage, bias, imputation uncertainty, and downstream impact**.
7. Lock **owner, version, SLA, rollback, and re-evaluation rules when late data arrives**.

## 22. Late Data, Backfills, and History Preservation

A value missing at 10:00 may arrive from the source system at 15:00. If the pipeline imputed at 10:30, then:

- Keep `raw_as_of_10_30=NULL`, `imputed_as_of_10_30=...`, `method_version`.
- When the authoritative value arrives, record `observed_at=15:00` or the matching CDC event time.
- Create a **new result version**, prioritizing evidenced values for permitted purposes.
- Mark the earlier estimate **`SUPERSEDED`** without deleting the trail.
- Recompute downstream aggregates/models/reports that consumed the estimate if needed.
- If published reports were impacted, execute an appropriate **restatement** workflow.

**Never use the value arriving at 15:00 to pretend the 10:30 pipeline already knew it.** Retrospective evaluation may compare later-arriving labels to **audit past estimate errors**, provided both **prediction as-of** and **label as-of** are preserved.

### 22.1. Snapshot of an Imputation Result

A result record can include:

~~~text
imputation_event_id: imp-20261210-0007
source_record_id: W07
source_snapshot_id: orders-asof-20261210T1200
field_name: amount_kvnd
raw_value: null
derived_value: 150.00
derived_value_unit: thousand_VND
was_missing: true
missing_reason: SOURCE_ABSENT
imputation_method: CHANNEL_MEAN
imputation_method_version: v1
cohort_key: WEB
baseline_snapshot_id: demo-same-batch-v1
baseline_support_n: 6
evaluated_at: 2026-12-10T12:00:00+07:00
result_status: IMPUTED_ESTIMATE
allowed_purpose: internal_analytics_demo
approved_for_financial_ledger: false
result_version: 1
superseded_by: null
~~~

This is an example of **derived-record metadata**, not an instruction to edit lesson YAML files. When the real source value arrives, link `superseded_by` and issue a new result version.

## 23. Post-Imputation Monitoring

Dashboards should report **raw quality and derived usability side by side**:

| KPI | Formula or measurement | What to watch |
|---|---|---|
| **Raw missing rate** | Missing count / records in required scope | **Never artificially reduced by imputation** |
| **Missing by cohort** | Raw missing by channel/source/time | Surfaces systemic source outages |
| **Imputation coverage** | Missing given estimate / eligible missing | Not accuracy |
| **Derived availability** | Usable observed+imputed / total required | Derived usability only |
| **No-baseline rate** | Missing lacking reliable baseline / eligible missing | Cold start, small cohorts |
| **Invalid-rate** | Raw failing domain/parse / eligible inputs | Never impute mixed with missing |
| **Imputed share by feature** | Estimated count / total records | Guards over-reliance on synthetic values |
| **Baseline support n** | Observed samples used to fit | Stability of mean/median |
| **Source-vs-derived drift** | Mean/quantile/variance shift before vs after fill | Detects distribution flattening |
| **MAE/RMSE on holdout** | Compare estimates against evidence/holdouts | Depends on masking/label mechanism |
| **Bias by cohort** | Mean error by group when labels exist | Prevents hiding skewed cohorts |
| **Downstream KPI sensitivity** | Metrics under observed-only, global, group, scenarios | Exposes sensitivity to assumptions |
| **Estimate supersession rate** | Estimates replaced by late-arriving raw truth | Measures source recovery |
| **Correction latency** | Time from missing detection to true value arrival | Remediation timeliness |
| **Version mismatch** | Derived rows using expired baseline/rule versions | Prevents incomparable comparisons |

**Illustrative risk-based alerts:**

- **CRITICAL:** imputed amounts used for ledger posting or settlement despite policy ban.
- **HIGH:** a source's missing rate exceeds approved threshold or shows systemic failure.
- **HIGH:** a model used post-as-of data or validation/test sets during fitting.
- **WARNING:** imputed share in a cohort spikes or model baseline approaches expiration.
- **UNKNOWN:** insufficient labels to estimate bias, with signs of MNAR missingness.

**Never declare "good" just because derived NULL counts dropped.** Handling quality is measured by **transparency, traceability, post-review bias, and fitness for the business decision**.

## 24. Common Pitfalls

| Pitfall | Consequence | Right practice |
|---|---|---|
| Replacing every NULL with 0 | Creates fake business values, skews means/sums | Classify missingness, inspect domain |
| Global mean fill when cohorts differ | Selection bias; WEB mean inflated upward | Group missingness profiling, validated group baselines |
| Assuming group mean is always better | Still biased under within-group MNAR | Sensitivity analysis, independent validation |
| Overwriting raw with mean/median | Destroys evidence and accuracy | Derived columns + provenance |
| Filling `customer_id` with mode | Wrong entity assignment, privacy/financial risk | No-impute; trace source or review |
| Imputing amounts for ledger close | Turns estimates into real transactions | Hard gates/purpose restrictions |
| Using future data to fill past | Look-ahead / data leakage | Temporal splits and as-of boundaries |
| Fitting imputer on test data too | Over-optimistic downstream evaluation | Fit train-only |
| Unbounded or cross-entity ffill | Stale values, breaks temporal consistency | Same entity + TTL + reset policy |
| Using imputed rows as new ffill sources | Extends stale values past TTL | Carry only observed source values |
| Picking overly tiny cohorts | Wildly unstable means | Min n, fallback/NO_BASELINE |
| Auto-falling back to global on small groups | Masks distributional differences | Fallbacks require evidence and approval |
| Treating derived non-null as raw completeness | Fake 100% quality reporting | Report raw missing rate separately |
| Concluding MNAR is safe from random-masking MAE | Unrepresentative evaluation sample | Stress tests, secondary source verification |
| Dropping `was_missing` after filling | Unauditable; models lose track of estimates | Keep indicator and method |
| Omitting mean/baseline version | Historical results unreproducible | Snapshots, fit versions, result versions |
| Filling not-applicable fields | Invents nonexistent events, adds bias | Never impute `NOT_APPLICABLE` |
| Mixing parse failures with NULL | Obscures root causes | Separate validity gates |
| Ignoring variance/correlations | Flattens data silently | Check distributions and downstream sensitivity |
| Checking only overall mean | Hides bias in smaller groups | Group-level metrics |
| Deleting missing findings after filling | Makes source appear fixed | Keep raw findings and lineage |
| Summing imputed values into authoritative reports | Overstates/mistakes estimates for revenue | Use reconciled actual data |

## 25. Practice Exercises

A data team needs to fill missing `amount` **for simulation research only**; accounting use is prohibited. There are 10 orders across channels A and B.

| Record | Channel | amount |
|---|---|---:|
| A1 | A | 10 |
| A2 | A | 20 |
| A3 | A | 30 |
| A4 | A | NULL |
| A5 | A | NULL |
| B1 | B | 70 |
| B2 | B | 80 |
| B3 | B | 90 |
| B4 | B | 100 |
| B5 | B | 110 |

Both channels have equal record counts, yet only A has missingness. Use **mean of present values**; there are no invalid values.

### Questions

1. How many records, observed amounts, and NULL amounts exist? Compute overall raw completeness/missing rate.
2. Compute raw missing rate for channels A and B.
3. Compute observed means for A, B, and all present amounts combined.
4. If both A4/A5 are filled with the **global mean**, what are A's post-fill total and mean?
5. If A4/A5 are filled with **channel A's mean**, what are A's post-fill total and mean?
6. Compute the overall 10-record mean under both methods; what is the difference?
7. If a later audit reveals A4=15 and A5=25, what is the true overall mean? Which method gave the more accurate overall mean?
8. If instead A4=45 and A5=55, what is the true overall mean? How biased is each estimate?
9. If group A had 80% missingness and only one observation, should you auto-fill the group mean? Why?
10. Why does mean imputation shrink variance even when the group mean is exact?
11. Why does `COUNT(amount)` differ from `COUNT(*)` when computing raw missing rate?
12. When late-arriving data supplies the true value after imputation, what must change in lineage and reports?
13. Name three fields that **should not be statistically imputed** and explain the consequences.
14. Write PostgreSQL SQL computing channel means and using `COALESCE` into a **derived column** without overwriting raw; what safety conditions apply?
15. Propose at least **10 metadata fields** needed to reproduce an imputed value one month later.

### 25.1. Suggested Answers

**Questions 1–3.**

- Total records: **10**.
- Raw observed: **8**, missing: **2**.
- Raw completeness \(=8/10=\boxed{80\%}\), missing rate \(=2/10=\boxed{20\%}\).
- A: **2/5 = 40% missing**, 3 observations summing to 60, mean \(\boxed{20}\).
- B: **0/5 = 0% missing**, 5 observations summing to 450, mean \(\boxed{90}\).
- Global observed mean:

\[
(60+450)/8=\boxed{63.75}.
\]

**Question 4.** Global mean 63.75 for A4/A5. A total:

\[
60+2\times63.75=\boxed{187.50},
\]

A mean \(187.50/5=\boxed{37.50}\).

**Question 5.** Group A mean is 20. A total:

\[
60+2\times20=\boxed{100},
\]

A mean \(100/5=\boxed{20}\).

**Question 6.** Global-imputed total \(510+2(63.75)=637.50\), mean \(637.50/10=\boxed{63.75}\). Group-imputed total \(510+2(20)=550\), mean \(550/10=\boxed{55}\). Difference **8.75** units/record.

**Question 7.** If true values are 15 and 25, true total:

\[
510+15+25=\boxed{550},
\]

true mean = **55**. Group mean imputation hits the true overall mean in this scenario; global mean is **+8.75 higher**.

**Question 8.** If true values are 45 and 55, true total \(510+100=610\), true mean \(\boxed{61}\). Global mean **63.75** has bias **+2.75**; group mean **55** has bias **−6**. Neither method always wins when hidden values are unknown.

**Question 9.** Do not auto-fill. One value cannot establish a stable group mean; gather source evidence/reconcile, check historical baselines, approved parent cohorts, or leave `NO_BASELINE`.

**Question 10.** New cells sit right at the mean, adding zero squared deviation while increasing observation count; sample variance shrinks and distribution shape distorts artificially.

**Question 11.** `COUNT(amount)` skips NULLs while `COUNT(*)` counts all rows in scope; missing rate needs **NULL count / expected total records**, after excluding `NOT_APPLICABLE` per contract.

**Question 12.** Keep old raw/snapshot, old estimate, and method version; emit a new result record with the evidenced observed value, `observed_at`, `source_correction_id`, `result_version`, `supersedes_result_id`, and re-evaluate metrics/downstream and restate if needed.

**Question 13.** Examples: `customer_id`, `beneficiary_bank_account`, `invoice_total_for_ledger`. Filling with mode/mean risks wrong entity links, misdirected payments, or corrupted ledgers. Reconcile source, block, or review instead.

**Question 14.** Sketch:

~~~sql
WITH means AS (
    SELECT channel, COUNT(*) AS observed_n,
           AVG(amount) AS mean_amount
    FROM orders
    WHERE amount IS NOT NULL AND amount > 0
    GROUP BY channel
)
SELECT
    o.order_id, o.channel,
    o.amount AS amount_raw,
    CASE
        WHEN o.amount > 0 THEN o.amount
        WHEN o.amount IS NULL
         AND m.observed_n >= 5 THEN m.mean_amount
        ELSE NULL
    END AS amount_imputed,
    (o.amount IS NULL) AS was_missing
FROM orders AS o
LEFT JOIN means AS m
  ON m.channel = o.channel;
~~~

This SQL assumes `orders` is scoped to valid statistical inputs. Production must **fit baselines from permitted historical training/snapshots**, matching unit/source/cohort/time, checking sample size, missingness reason, purpose, and versions without overwriting raw. `COALESCE(o.amount,m.mean_amount)` can also build a derived column, yet `CASE` **separates invalid `amount<=0` from missing** before filling.

**Question 15.** Examples: `record_id`, `field_name`, `raw_value`, `derived_value`, `was_missing`, `missing_reason`, `source_system`, `source_snapshot_id`, `cohort_key`, `baseline_snapshot_id`, `baseline_support_n`, `imputation_method`, `imputation_rule_version`, `fit_window_start/end`, `evaluated_at`, `result_status`, `allowed_purpose`, `approved_by`, `result_version`, `superseded_by`.

## 26. Implementation Checklist

- [ ] Distinguished **MISSING / NOT_APPLICABLE / REDACTED / INVALID / LATE** per contract.
- [ ] Defined **grain, unit, source, cohort, snapshot, and purpose** for the attribute.
- [ ] Prioritized **source recovery** over statistical imputation whenever an authoritative source exists.
- [ ] Prohibited automatic imputation on **identifiers, reference keys, and authoritative monetary amounts** lacking evidence.
- [ ] Assessed **MCAR/MAR/MNAR** risks rather than assuming missingness is random.
- [ ] Measured **raw missing rates by cohort** using proper denominators.
- [ ] Selected **mean/median/group/model/ffill** based on explicit rules and validation.
- [ ] Separated **train/validation/test or fixed baselines/as-of**, preventing leakage.
- [ ] Enforced **min support, max imputation share, `NO_BASELINE`, and approved fallbacks**.
- [ ] Stored **raw value + derived value + `was_missing` + method/version + baseline provenance**.
- [ ] Measured **bias, MAE, distribution/variance shift, and downstream sensitivity**.
- [ ] Tested **multiple hidden-value scenarios**, especially MNAR risks and cohort differences.
- [ ] Kept **raw completeness** separate from **derived availability**, avoiding fake improvement claims.
- [ ] Established **owner, review SLA, late-arrival handling, correction/backfill, and rollback**.
- [ ] Separated **PROVISIONAL/ESTIMATE** from **AUTHORITATIVE** in reporting.
- [ ] Applied **privacy, access control, and retention** policies to source data, models, and estimates.

## 27. Key Takeaways

- **Imputation creates estimates**, not recovered truth. **Raw completeness never changes** after adding an imputed column.
- Distinguish **truly missing, late-arriving, not applicable, redacted, and invalid values**.
- **MCAR/MAR/MNAR** are critical assumptions about missingness mechanisms; MAR/MNAR cannot be proven from observed data alone.
- Global means can introduce **cohort selection bias**: e.g., 20 orders with WEB 40% missing and STORE 0% missing have raw observed mean 300; global fill yields overall mean **300**, whereas channel fill yields **270**.
- **No method is guaranteed right** when the four true WEB values are unknown. Use sensitivity analysis and source evidence.
- Filling a single mean repeatedly **shrinks variance and distorts correlations**, even when the group mean happens to match truth in one scenario.
- **Forward fill applies only when semantics permit**, on the exact entity, in valid event-time order, with a TTL; never borrow prior records to fill independent transactions.
- **Evidenced source reconciliation** differs fundamentally from **statistical imputation**; critical fields usually require repair, quarantine, or review.
- SQL/Java must preserve **raw values, method/version, baseline/as-of, `was_missing` flag, cohort, and status**, never mutating raw to make dashboards look clean.
- Validate via **holdouts/independent labels, cohort metrics, and stress scenarios**; never cite masking scores on observed rows as proof of zero bias on real missing values.

In **`DATA_QUALITY`**, missing-value imputation is a **conditional decision governed by purpose and risk**, not a sweep to make NULLs vanish. A trustworthy pipeline both works to **recover real data when evidence exists** and leaves raw intact when only estimates exist—tracking **completeness and bias by source/cohort/time**, without trading away **validity, accuracy, consistency, uniqueness, and timeliness** just to boost non-NULL cell counts. Only when every estimate carries provenance, usage limits, and a rollback path can derived data support analytics without undermining business truth verification.
