# Evaluating the Impact of Sample Size and Sampling Strategy

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **target population**, **sampling frame**, **sampling unit**, **analysis unit**, **sample**, **observation window**, and **coverage** in data quality assessment.
2. Explain two distinct risks: **random uncertainty from finite samples** and **systematic bias from unrepresentative sampling**; understand why increasing sample size alone never fixes selection bias.
3. Compute and interpret defect rates, **confidence intervals**, **margins of error**, rare-defect miss probabilities, reference sample sizes, **finite population correction**, and **effective sample size** under appropriate assumptions.
4. Compare **simple random, stratified, cluster, systematic, time-window, and purposive sampling**; know when weights are required and when sample results cannot be extrapolated to the full population.
5. Build data profiling and compare **distributions/drift** across cohorts, snapshots, and cutoffs; separate **practical shift magnitude**, **sampling uncertainty**, and **operational causes**.
6. Use **PostgreSQL** to draw reproducible samples, stratify, compute weighted defect rates, reconcile samples against populations, and generate windowed drift results.
7. Use **Java 17+** to compute rates, Wilson intervals, rare-defect detection probabilities, and stratified weights cleanly with input validation.
8. Design **evidence, monitoring metrics, alerts, error verification, sampling versions, and rollbacks** for SQL/Java data quality control.

**Context:** This lesson belongs to the **Distribution and Drift** chapter of the **DATA_QUALITY** module. The module evaluates quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, not just format checks. Learners practice data profiling, rules/metrics, anomaly detection, defective-record handling, pipeline monitoring, and quality control. This lesson focuses on **how trustworthy conclusions drawn from a sampled subset really are**, not how to cherry-pick numbers to make reports look good.

**Core message:** Finding zero errors in a sample **does not prove** the entire dataset is clean. Finding many errors in a sample still requires checking whether it came from the right population, over-sampled defective sources, or double-counted records. Concluding data drift requires evaluating **sample size, sampling strategy, shift magnitude, coverage, and business context** together.

## 1. Opening example: same data, two sampling strategies, two stories

An order-processing system receives two sources on the same business day:

| Source | Grain-valid records | Rule-violating records | True source defect rate |
| --- | ---: | ---: | ---: |
| A — web app | 8,000 | 80 | 1.0% |
| B — partner import | 2,000 | 240 | 12.0% |
| **Full population** | **10,000** | **320** | **3.2%** |

Here, the **finite population** is 10,000 eligible record versions in one snapshot; 320 defects are assumed verified on full inspection. The learner is designing a **sampling check** without knowing that full count upfront.

### 1.1. A 200-row sample, split evenly at 100 rows per source

A stratified sample draws 100 records from A and 100 from B. Suppose we observe:

```text
Sample A: n_A = 100, defects k_A = 1    => 1.0%
Sample B: n_B = 100, defects k_B = 12   => 12.0%
```

If we take a naive unweighted average over all 200 sampled rows:

\[
\hat p_{\mathrm{unweighted}}
=\frac{1+12}{100+100}=6.5\%.
\]

The **6.5%** figure is the defect rate **inside the balanced sample**, **not** a proper estimate for a population composed of 80% A and 20% B. Estimating the population rate requires **re-weighting back to the population mix**:

\[
\hat p_{\mathrm{stratified}}
=\frac{8000}{10000}\cdot\frac1{100}
 +\frac{2000}{10000}\cdot\frac{12}{100}
=3.2\%.
\]

**Both rates come from the exact same 200 rows**, yet answer two different questions:

- **6.5%:** within the *sample* intentionally drawn equally from each source, how many rows failed?
- **3.2%:** given valid random sampling *within each source*, what is the estimated defect rate for an 8,000/2,000 population?

**Warning:** The counts `1` and `12` are fixed for this illustrative scenario. They are not guaranteed outcomes of a single random draw; repeated draws yield varying rates. **Weighting corrects sample allocation**, not guaranteeing exact match to the true rate in every draw.

### 1.2. What if you only sample 200 rows from source A?

The sample may report ~**1%** defects, revealing nothing about source B's defect rate. Even a huge sample of 5,000 rows from A alone **cannot represent** the 2,000 B rows missing from the sampling frame.

That is **coverage bias/selection bias**, not random sampling noise curable by inspecting more rows from A.

### 1.3. What if you sample 10 rows and find zero errors?

The probability that a small sample misses defects can remain high even when the population contains real errors. The right conclusion is **"no defects detected in the sample under the stated design"**, never "100% clean data".

## 2. Define population, grain, and sampling frame before computing

| Concept | Meaning in DATA_QUALITY | Example |
| --- | --- | --- |
| **Target population** | Set we intend to draw conclusions about | All effective payment orders on the day |
| **Sampling frame** | List/source of units eligible to be sampled | Snapshot/manifest table of received payment versions |
| **Sampling unit** | Unit selected during drawing | Payment, merchant, file, partition, or day |
| **Analysis unit** | Unit over which defects/rates are computed | Logical payment, not individual retries |
| **Sample** | Units selected under the design | 200 payment versions with sampling version |
| **Stratum** | Subgroups controlled during sampling | Source A/B, tenant, country |
| **Cluster** | Group selected together | One import file, one merchant, or one day |
| **Eligibility** | Criteria to participate in a rule | Completed transaction matching schema and scope |
| **Nonresponse/unassessable** | Selected yet unretrievable/unevaluable | Corrupted file, encrypted/unparsed raw payload |
| **Inclusion probability** | Probability a unit is selected | `\pi_i=n_h/N_h` in SRS without replacement per stratum |
| **Design weight** | Weight adjusting for selection probability | `w_i=1/\pi_i=N_h/n_h` |

**Align the grain.** One payment retried 5 times is not 5 independent records for measuring payment defect rates. Conversely, if the goal is measuring **API-attempt reliability**, each attempt is a valid analysis unit. There is no "correct sample size" until the unit is defined.

### 2.1. Two denominators easily confused

Suppose a snapshot has:

```text
raw rows received                 = 10,500
distinct eligible logical records = 10,000
records selected for check        = 200
records evaluated successfully    = 190
records with confirmed rule error = 9
records pending/failed evaluation = 10
```

You can state **9/190** is the defect rate *among evaluated records*, yet cannot call **9/200** the full-sample defect rate when 10 rows have unknown outcomes. Nor is **9/10,000** the population rate if 9 came solely from a sample. Report **sample evaluation coverage = 190/200** separately, and verify whether the extra 500 raw rows are retries, out-of-scope items, or errors.

### 2.2. When the sampling frame omits target elements

If ingestion drops hard-to-parse files **before** building the sampling frame, a perfect sample from the loaded table will miss every defect in those dropped files. To evaluate **end-to-end input quality**, track:

1. Source manifests/expected files, source offsets, and unparsed receipts.
2. **Frame coverage** relative to source-expected units.
3. Dedicated sampling or checks at the **raw layer** prior to filtering successful records.
4. `NOT_APPLICABLE` separately from `INGESTION_FAILURE` and `MISSING_SOURCE`.

A sample can have tiny random error yet still be **severely wrong due to an incomplete frame**.

## 3. Finite-sample noise vs. selection bias

### 3.1. Sampling variability — random fluctuation

Under proper random sampling, two samples of size `n` typically yield slightly different rates. If the true population defect rate is 3%, a 200-row sample may show 3, 6, or 9 defects simply from **random unit selection**.

Increasing `n` reduces uncertainty, but precision improves only **with the square root** in simple models. Halving standard error roughly requires **4x the sample size**, not 2x.

### 3.2. Selection bias — bias from selection mechanism

Examples:

- Drawing only `status='SUCCESS'` rows and concluding the pipeline has low defects.
- Sampling daytime rows only and skipping overnight batches.
- Sampling one high-revenue tenant and generalizing to all tenants.
- Sampling from a table with `NULL`s stripped, erasing completeness errors.
- Taking the tail of a time-sorted file, biasing toward recent data.
- Selecting only transactions already reconciled successfully.

These biases **never vanish simply because `n` is huge**. Nor can weights fix groups that had **zero chance of selection** (`\pi_i=0`) or unknown missingness mechanisms.

### 3.3. Measurement bias and bad labels

A sample can be representative while evaluation rules are flawed, e.g.:

- A parser turns `"00123"` into `123` and treats two distinct IDs as identical.
- Applying current policy to flag historical records prior to its effective date.
- SQL and Java disagree on `NULL`/Unicode handling.
- Reviewers inspect one field without seeing external authoritative evidence.

**Sample size cannot cure flawed measurement definitions.** Verify rule versions, ground-truth/reference sources, label agreement, and reproducibility before optimizing `n`.

## 4. Sampling designs and trade-offs

| Design | Mechanism | Advantages | Risks / conditions |
| --- | --- | --- | --- |
| **Simple random sampling (SRS)** without replacement | Every subset of `n` units from frame has equal probability | Baseline analysis, uniform weights | Can miss small segments; full-frame scan cost |
| **Systematic** | Random start, then every `k`-th unit | Cheap when frame has stable ordering | **Periodicity/ordering** aligned with `k` causes severe bias |
| **Stratified** | Partition frame into disjoint strata, sample randomly per stratum | Guarantees coverage of key segments | Needs known `N_h` and weights if non-proportional |
| **Cluster sampling** | Draw a few clusters, inspect all/part inside | Saves I/O; aligns with file/merchant audits | Intra-cluster correlation lowers effective `n` |
| **Multi-stage** | Sample merchants, then sample transactions | Practical for distributed stores | Requires multi-stage inclusion probabilities |
| **Time-window** | Sample hours/days/partitions | Captures temporal incidents; diagnostic value | Single hour does not represent full day/week |
| **Reservoir** | Random sample from a stream of unknown length | Single-pass streaming | Must handle retries, stream order, snapshots/cutoffs |
| **Convenience/purposive** | Target severe errors or suspect sources | Great for **investigation** | Cannot extrapolate to population without selection probabilities |
| **Adaptive/oversampling** | Draw heavier from high-defect/rare groups | Boosts rare-defect detection | Inflates overall rate without weights/design adjustments |

### 4.1. Stratified sampling vs. cluster sampling

**Stratified:** draw a few units **from every group A, B, C** to ensure every group is represented. **Cluster:** pick a few **entire files/merchants/days**, then inspect items inside; rows in the same file often share a producer bug and are **strongly correlated**.

For instance, given 100 files of 1,000 rows each, sampling 10 files (10,000 rows) is **not equivalent** to sampling 10,000 rows uniformly across 100,000 rows if defects are file-dependent. For file-level exporter bugs, 10 files provide only **10 independent source units** for between-file variance.

### 4.2. Time-based sampling requires calendars and cutoffs

A 24-hour pipeline sampled only during 09:00–17:00 misses a 02:00 batch bug. If Mondays behave differently from Saturdays, a single-day sample misrepresents the week. Consider `(weekday,hour,source_system)` strata or explicitly allocated random windows, avoiding over-stratifying into empty cells.

Distinguish `event_at` (business timestamp), `ingested_at` (receipt timestamp), and `as_of` (known cutoff). Measuring timeliness requires tracking records that arrived **late** or **have not arrived yet** via expected manifests, not just what sits in storage at cutoff.

### 4.3. Diagnostic hunting vs. rate estimation

- **Diagnostic/enriched sample:** intentionally targets anomalous records. Useful for root-cause discovery and rule authoring; **never** extrapolate directly to population rates.
- **Probability sample:** every unit in the frame has a known nonzero selection probability, enabling design-based rate and uncertainty estimation.
- **Verification/ground-truth sample:** can combine a representative random slice with a risk-targeted slice; keep sample-type labels separate so KPIs never mix them.

## 5. Defect rates and confidence intervals for simple random samples

Under near-independent SRS from a large population, each record gets a binary outcome under the **same deterministic rule**:

\[
\hat p=\frac{k}{n},
\]

where `k` is verified defects and `n` is **evaluable** sampled records.

Under an independent Bernoulli model and large `n`, approximate standard error is:

\[
\operatorname{SE}(\hat p)
\approx\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

The textbook Wald interval `\hat p\pm1.96\,\operatorname{SE}` is **unsuitable by default** when `k` is near 0 or `n` is small: it can go negative and has poor actual coverage.

### 5.1. 95% Wilson interval for binary proportions

A generally better-behaved alternative to Wald is the **Wilson score interval**. With `z=1.96` and `\hat p=k/n`:

\[
\mathrm{center}
=\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}},
\]

\[
\mathrm{halfwidth}
=\frac{z}{1+\frac{z^2}{n}}
\sqrt{\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}}.
\]

The interval is `[center-halfwidth, center+halfwidth]`. Clamp bounds to `[0,1]` and round only at display, not prematurely.

**Example:** Inspecting `n=100` rows yields `k=3` defects:

- Point estimate `\hat p=3\%`.
- 95% Wilson interval is approximately **1.0%–8.5%** (depending on rounding).
- Never announce "the overall defect rate is exactly 3%"; uncertainty remains substantial.

**Interpreting 95%:** When the sampling design and model hold, the interval procedure captures the true parameter in **roughly 95% of repeated samples**. Under frequentist interpretation, it **does not mean** there is a 95% probability the true parameter lies inside one already-realized fixed interval.

**Wilson limitations:** This formula assumes **binary labels and near-iid/binomial sampling**. It **does not apply directly** to heavily weighted samples, cluster samples, time-correlated streams, or defect-conditioned draws. Those require design-consistent variances such as stratified variance, replicate weights, or cluster bootstrapping.

### 5.2. Zero observed defects does not mean zero rate

If `k=0`, `n=100`, the point estimate is 0%, yet the two-sided 95% Wilson upper bound is still ~**3.7%**. A rough heuristic called the **"rule of three"** for zero defects approximates the **one-sided 95%** upper bound under iid/binomial as `3/n`, or ~**3%** at `n=100`.

These numbers **do not contradict each other** because they use **different interval types** (two-sided vs. one-sided). Never mix a one-sided upper bound with a two-sided interval without stating which is used.

### 5.3. Reference sample sizes for target margin of error

Under near-iid SRS, to target margin `e` for proportion `p` at confidence multiplier `z`:

\[
n_0\approx \frac{z^2\,p(1-p)}{e^2}.
\]

When `p` is unknown, `p=0.5` gives **maximum binary variance**:

| Approximate 95% target | `p` used | Rounded-up `n_0` |
| --- | --- | ---: |
| ±5 percentage points | 0.5 | 385 |
| ±3 percentage points | 0.5 | 1,068 |
| ±2 percentage points | 0.5 | 2,401 |
| ±1 percentage point | 0.5 | 9,604 |

These are **rough SRS population-level planning figures**, not mandatory sample sizes for every drift check. Checking **per source, per tenant, or rare defects** requires dedicated allocation; 385 company-wide rows might miss a critical small segment completely.

### 5.4. Finite populations and sampling without replacement

If a finite population has `N` units sampled **without replacement**, variance shrinks by the **finite population correction (FPC)**:

\[
\operatorname{Var}(\hat p)
\approx
\frac{\hat p(1-\hat p)}{n}
\frac{N-n}{N-1}
\quad\text{(approximate notation)}.
\]

This is a **product** of two factors:

\[
\operatorname{Var}(\hat p)
\approx
\frac{\hat p(1-\hat p)}{n}
\times\frac{N-n}{N-1}.
\]

Given a large-population target `n_0`, the adjusted sample size is approximately:

\[
n_{\mathrm{FPC}}
\approx\frac{n_0}{1+(n_0-1)/N}.
\]

For `N=1,000` and `n_0=385`, `n_{\mathrm{FPC}}\approx278.2`, rounding up to **279**. **Do not** apply FPC to unbounded streams, sampling with replacement, or unknown finite frames.

## 6. Rare defects: probability a sample misses any sign

Suppose a defect occurs independently with probability `p` in a huge population. Drawing `n` independent rows:

\[
P(\text{zero defects observed})=(1-p)^n,
\]

\[
P(\text{at least one defect detected})
=1-(1-p)^n.
\]

**Rare defect example `p=0.1%=0.001`:**

| Sample size `n` | Approx. probability of detecting ≥1 defect |
| ---: | ---: |
| 100 | 9.52% |
| 500 | 39.36% |
| 1,000 | 63.23% |
| 3,000 | 95.03% |

To achieve ≥95% detection probability when `p=0.001` under this model, solve:

\[
n\ge
\frac{\ln(1-0.95)}{\ln(1-0.001)}
\approx2994.2.
\]

Since `n` must be an integer, at least **2,995** independent draws are required under this approximation.

**Do not equate "detecting at least one defect" with "accurately estimating the true defect rate".** Targeted sampling from high-risk sources raises detection odds, yet without selection probabilities its sample rate cannot estimate the overall population rate.

### 6.1. Sampling without replacement from a finite population

In a population of `N` rows with exactly `K` defective rows sampled **without replacement** (`n` draws), the zero-defect probability is:

\[
P(0\text{ defects})
=\frac{\binom{N-K}{n}}{\binom Nn}
\quad\text{if }n\le N-K,
\]

and 0 when `n>N-K`. This is the **hypergeometric** model, not independent binomial. In operations, `K` is usually **unknown**—these formulas guide **design/interpretation** under assumed `K` or `p`, never proving remaining defect counts.

### 6.2. Defects clustered by source

If all defects live inside **5 out of 10,000 files**, drawing 10,000 rows from a few files can miss the faulty files completely. Detection probability depends on **file selection unit, number of files drawn, file sizes, and within-file correlation**. Never treat 10,000 rows from 10 files as 10,000 independent binomial trials.

## 7. Stratification: disproportionate sampling and re-weighting

Given `H` disjoint strata each of size `N_h` with `n_h` units drawn SRS without replacement, let `\hat p_h=k_h/n_h` be the stratum sample defect rate and `W_h=N_h/N`.

Population rate estimator:

\[
\hat p_{\mathrm{st}}
=\sum_{h=1}^{H}W_h\hat p_h,
\qquad
\sum_hW_h=1.
\]

Under SRS within each stratum, selection probability in stratum `h` is `\pi_i=n_h/N_h`, and design weight is `w_i=N_h/n_h`. Equivalently:

\[
\hat p_{\mathrm{st}}
=\frac{\sum_{i\in sample}w_i y_i}{\sum_{i\in sample}w_i},
\]

**provided** the sample covers all frame strata using weights `N_h/n_h`, where `\sum_iw_i=\sum_h N_h=N`. With nonresponse, calibration weights, or multi-stage sampling, adjust formulas to match the actual design.

### 7.1. Stratified design variance

When strata use independent SRS without replacement:

\[
\widehat{\mathrm{Var}}(\hat p_{\mathrm{st}})
=\sum_{h=1}^H W_h^2
\left(1-\frac{n_h}{N_h}\right)
\frac{s_h^2}{n_h},
\]

where `s_h^2` is the within-stratum sample variance:

\[
s_h^2=\frac{1}{n_h-1}
\sum_{i\in s_h}(y_i-\hat p_h)^2
=\frac{n_h}{n_h-1}\hat p_h(1-\hat p_h),
\quad n_h>1.
\]

**Stratum variance cannot be computed from `n_h=1`** with this expression. Enforce minimum samples in key strata or use an explicitly documented alternative model/assumption. Moreover, `\hat p_{\mathrm{st}}\pm z\sqrt{\widehat{\mathrm{Var}}}` is only a **normal approximation** that behaves poorly for rare defects or small strata; never call it a Wilson interval for the full sample.

### 7.2. Why oversampling small groups makes sense

Source B is only 20% of the population yet has high defect rates. Proportional `n=200` gives `n_B≈40` and `n_A≈160`. To **diagnose Source B thoroughly**, intentionally draw 100 from B and 100 from A. Then:

- **Report per-source rates** via `k_h/n_h` with uncertainty.
- **Report overall rate** via `W_A\hat p_A+W_B\hat p_B`.
- **Never** report `(k_A+k_B)/(n_A+n_B)` as the population rate when allocation is disproportionate and group rates differ.

**Neyman allocation** takes the approximate form `n_h\propto N_h\sigma_h` when unit costs are equal and the goal is minimizing overall variance. However, `\sigma_h` requires pilot estimates, and guaranteeing rare-defect detection in small segments can dictate a different allocation.

### 7.3. What if a stratum has zero sampled rows?

When `N_h>0` yet `n_h=0`, that stratum's defect rate estimate **does not exist in the sample**. Never set `\hat p_h=0` and report it clean. If all key strata must be reported, **enforce minimum observations per stratum**, or label missing strata `NOT_ESTIMABLE` and withhold claims of full-population coverage.

## 8. Clustering, weights, and effective sample size

Rows sharing a merchant, file, device, or batch can be correlated. If one producer version fails, every record in that file fails. Even when `n` is large, **independent information is smaller**.

### 8.1. Design effect from intra-cluster correlation

For clusters of roughly size `m` and intra-cluster correlation `\rho`, a common approximation is:

\[
\mathrm{DEFF}
\approx1+(m-1)\rho.
\]

For example, `m=20` and `\rho=0.10`:

\[
\mathrm{DEFF}\approx1+19(0.10)=2.9.
\]

A 1,000-row sample has precision roughly equivalent to `1,000/2.9≈345` independent observations under simplified assumptions. **This is an illustration**, not an exact `n_\mathrm{eff}` for every cluster design. Varying cluster sizes, stratification, multi-stage sampling, or unequal probabilities require **design-specific variance**.

### 8.2. Weight-only effective sample size

A common diagnostic for weight dispersion is:

\[
n_{\mathrm{eff,weights}}
=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

It equals `n` when weights are uniform and drops when a few records carry huge weights. This is **Kish's weight-dispersion indicator** under approximations; it **does not account for** cluster correlation, frame bias, nonresponse, or the actual variance of the target metric. Never treat it as a general trick to plug into Wilson formulas for complex CIs.

### 8.3. Cluster bootstrap and design-based inference

When sampling by merchant:

- Resample **merchants**, never individual transactions as if independent.
- Preserve **stratification** when the sampling design uses strata.
- For daily/weekly series with autocorrelation, use **block bootstrapping** or time-series variance procedures instead of iid row bootstrapping.
- With very few clusters, even bootstrapping can be unstable; document limits and inspect whole clusters or sample more clusters.

**No "magic confidence interval" fixes selection bias.** A narrow CI on a biased frame still misses the target population rate.

## 9. How sample size shapes drift interpretation

**Data drift** is a shift in the distribution of one or more fields/features between two defined sets, e.g., **baseline** and **current**. Before attributing shifts to upstream sources or business behavior, rule out changes in **grain, composition, sampling design, completeness, and normalization**.

### 9.1. Observed shifts vs. statistical evidence

Suppose the `status='UNKNOWN'` rate across two windows is:

| Scenario | Baseline | Current | Difference |
| --- | --- | --- | --- |
| 1,000 independent random samples/period | 50/1,000 = 5% | 70/1,000 = 7% | +2 pp |
| 100,000 independent random samples/period | 5,000/100,000 = 5% | 7,000/100,000 = 7% | +2 pp |

**Both observe +2 percentage points**, yet uncertainty differs drastically. For two independent proportions under near-iid binomial/SRS:

\[
\widehat{\mathrm{SE}}(\hat p_2-\hat p_1)
\approx
\sqrt{\frac{\hat p_1(1-\hat p_1)}{n_1}
+\frac{\hat p_2(1-\hat p_2)}{n_2}}.
\]

- At `n_1=n_2=1,000`, difference SE ≈ **1.06 pp**; the approximate 95% halfwidth around **+2 pp** is ~**2.08 pp**, so 0 is not cleanly ruled out under this approximation.
- At `n_1=n_2=100,000`, SE ≈ **0.106 pp**; halfwidth ≈ **0.208 pp**, giving much stronger statistical evidence for the same +2 pp shift.

**Conditions:** independent samples, consistent defect labeling, identical cohort/unit, and no omitted weights, clustering, or time dependence. When tracking the same record versions across periods (**paired samples**), account for covariance rather than adding variances as if independent.

**Distinguish statistical and practical significance:** At huge `n`, a 0.01 pp difference can be statistically significant yet unworthy of an incident. Conversely, a small source with 20% severe errors at low `n` may demand urgent action despite wide uncertainty. Set thresholds by **risk, severity, and error cost**, not p-values alone.

### 9.2. Sample composition drift

Returning to sources A and B with unchanged within-source rates `p_A=1%`, `p_B=12%`:

```text
Baseline:
  A is 80%, B is 20%
  p_overall = 0.8*1% + 0.2*12% = 3.2%

Current:
  A is 50%, B is 50%
  p_overall = 0.5*1% + 0.5*12% = 6.5%
```

**Overall defect rate doubled from 3.2% to 6.5%**, even though **within each source** there is no evidence of defect-rate drift. This is a **source-mix shift**, operationally important yet **not proof that source A/B rules degraded**.

To explain drift, report **all three**:

1. **Overall observed distribution:** actual rate under each period's composition.
2. **Within-stratum distributions:** compare identical sources/segments.
3. **Standardized distribution:** re-weight both periods to a **published fixed reference mix** to isolate intrinsic quality shifts.

**Do not hide real operational impact:** When high-risk Source B grows in share, overall defects experienced by users genuinely increase. Reference-mix standardization is a **root-cause diagnostic**, never a replacement for overall operational KPIs.

### 9.3. Drift detection does not always require sampling

When datasets are manageable and full finalized snapshots can be scanned safely, **computing on the full population** eliminates sampling error. Even then:

- **Coverage bias** can still exist (missing sources, decoder failures).
- Comparisons to historical baselines or stochastic expectations still exhibit random noise even on "full" runs.
- **Composition shifts, seasonality, or policy/schema changes** can still occur without defects.

Never sample solely out of habit; use sampling when cost, privacy, or manual verification demand it, and state its limits explicitly.

## 10. Measuring distribution shifts: KS, PSI, JSD, and sample size

These metrics describe **observed distribution differences**, without identifying root causes on their own.

### 10.1. Kolmogorov–Smirnov (KS) for numerics

For two empirical CDFs `\hat F_1(x)` and `\hat F_2(x)`:

\[
D_{KS}=\sup_x |\hat F_1(x)-\hat F_2(x)|.
\]

`D_{KS}` is the **maximum vertical gap between CDFs**. Under independent sampling, continuous distributions, and valid assumptions, a two-sample KS test applies. However:

- For **discrete variables or many ties**, standard continuous KS p-values are inaccurate.
- For **weighted samples**, cluster samples, or time-dependent streams, standard KS p-values do not apply directly.
- `D_{KS}` is unitless; sample size affects **uncertainty and p-values**, not the definition of `D_{KS}`.
- Comparing unaligned currencies or units is **meaningless**, regardless of how tiny the p-value is.

### 10.2. DKW bound: uncertainty of an empirical CDF

For one iid sample of `n` observations from distribution `F`, the Dvoretzky–Kiefer–Wolfowitz inequality gives:

\[
P\big(\sup_x|\hat F_n(x)-F(x)|>\epsilon\big)
\le2e^{-2n\epsilon^2}.
\]

At confidence level `1-\alpha`, an upper bound is:

\[
\epsilon=\sqrt{\frac{\ln(2/\alpha)}{2n}}.
\]

For `n=1,000` and `\alpha=0.05`, `\epsilon\approx0.0429`, or roughly **4.29 percentage points** on the CDF scale under this conservative bound. This is a **simultaneous CDF band under iid**, not a universal drift threshold or a CI for a specific defect rate.

With two samples, account for **uncertainty in both empirical CDFs**; never apply DKW to one period and treat the other sampled period as error-free.

### 10.3. Population Stability Index (PSI)

Over `B` consistent bins with baseline shares `q_b` and current shares `p_b`:

\[
\mathrm{PSI}=
\sum_{b=1}^{B}(p_b-q_b)\ln\frac{p_b}{q_b}.
\]

Example: baseline `70%/30%` and current `60%/40%`:

\[
\mathrm{PSI}
=(0.6-0.7)\ln(0.6/0.7)
+(0.4-0.3)\ln(0.4/0.3)
\approx0.0442.
\]

**PSI caveats:**

- Both periods must share **identical bin edges and cohorts**. Recomputing quantile bins separately per period keeps shares flat even when values shift.
- When `p_b=0` or `q_b=0`, the log is undefined; use versioned smoothing, justified bin merging, or an explicit policy—never inject an undocumented epsilon.
- At small sample sizes, sparse bins make PSI noisy.
- Common rule-of-thumb PSI levels are **not universal standards** and fail across varying segments, bin counts, `n`, and risk profiles.
- PSI measures divergence and **provides no built-in valid p-value**; use design-aware bootstrapping/permutation when uncertainty estimates are needed.

### 10.4. Jensen–Shannon divergence (JSD)

For two discrete distributions `P,Q` over the same domain, `M=(P+Q)/2`:

\[
\mathrm{JSD}(P,Q)
=\tfrac12\mathrm{KL}(P\Vert M)
+\tfrac12\mathrm{KL}(Q\Vert M).
\]

JSD is symmetric; under natural log, `0\le\mathrm{JSD}\le\ln2`. It tracks categorical distribution shifts and handles zero-probability cells better than raw PSI via `0\ln0=0`. Nonetheless, **JSD estimated from small samples still carries uncertainty**, especially with many rare categories. Never interpret JSD as a defect probability.

### 10.5. Small samples and testing too many metrics

Suppose a dashboard tests **100 fields/cohorts** at `\alpha=0.05`. Even when all null hypotheses are true and test assumptions hold, **expected false positives are 5**, since `100×0.05=5`. Tests may be correlated; linearity of expectation still holds, though the variance/distribution of false-alarm counts depends on correlation.

Mitigations:

- Eliminate arbitrary comparisons; focus on contract-critical metrics.
- Control **family-wise error** (e.g., Bonferroni `\alpha/m`) or **false discovery rate** using valid methods and assumptions.
- Combine **effect sizes, confidence, minimum sample sizes, severity**, cooldowns, and multi-window confirmation against alert storms.
- For **continuous monitoring** after every batch, repeated peeking/optional stopping inflates false alarms; use proper sequential/change-detection thresholds.

A "small p-value" **never proves a data error on its own**, especially if cohorts or field definitions shifted.

## 11. Reproducible sampling design in pipelines

A `sampling_contract` should record:

| Field | Meaning |
| --- | --- |
| `sampling_design_id` / `version` | Selection method, unit, strata, algorithm |
| `target_population_definition` | Grain, eligible states, tenant/source, period |
| `source_snapshot_id` / `manifest_id` | Frozen source dataset |
| `frame_snapshot_id` / `as_of` | Eligible pool at cutoff |
| `stratum_definition` | Disjoint, exhaustive frame partitions |
| `N_h` / `n_h` | Actual population and sample sizes per stratum |
| `seed_or_salt` | Reproducible selection rule, protected if sensitive |
| `selection_probability` / `design_weight` | Inclusion probability and weight |
| `record_version_id` | Unique drawn unit; never fragile row ordinals |
| `evaluated_status` / `evidence_ref` | Evaluable, defect, review, technical error |
| `rule_id` / `rule_version` | Exact defect definition |
| `publication_status` | DRAFT/FINALIZED/REVOKED; exclude partial samples from KPIs |

**Sampling design is part of lineage.** Logging only "sampled 200 rows" without storing the **exact selected record IDs, snapshot, and version** makes it impossible to audit why today's rate differs from yesterday's.

### 11.1. Pitfalls when sampling in SQL

- `ORDER BY random() LIMIT 200` gives a convenience sample that is **unreproducible** unless selected IDs are saved; sorting full frames is also expensive.
- PostgreSQL `TABLESAMPLE SYSTEM` samples **data pages/blocks**, not individual rows. Tables clustered by source/time return correlated rows; adjust design and variance accordingly.
- `TABLESAMPLE BERNOULLI(p)` gives pseudo-random per-row probabilities, yet **sample size fluctuates** and small sources are not guaranteed coverage.
- `LIMIT 200` without random ordering is **not** SRS.
- Stable hashing over a **qualified record-version ID** can yield **reproducible** pseudo-random ordering, provided the hash spreads well, IDs are unmanipulated, and **MD5 is never used for security/signatures**.
- For sensitive data, never publish raw hashes of emails/phones claiming anonymization: use internal IDs, access controls, and security policies.
- If the frame changes (backfill, deletes, grain shift), **the same salt selects different members** as ranks shift; for replay, persist both the **frame snapshot and selected membership**.

### 11.2. Time windows and sample counts

On a quiet day, `n=200` might be nearly the full population; on a 5-million-tx peak day, 200 is tiny. **Never compare sampling fractions `n/N` without inspecting uncertainty and segmentation**, while also never hiding tiny coverage.

When comparing drift across two days with `N_1\neq N_2` and `n_1\neq n_2`:

- Disclose **all four counts**, sampling design, and observation ratios.
- Set precision/coverage targets for **each period**, not just combined totals.
- If a cohort is tiny in current, never drop it silently and report overall from the remainder without flagging `NOT_ESTIMABLE`.
- Never use current baseline-driven targeting to pick current samples and then evaluate against that baseline without adjusting for selection effects.

## 12. PostgreSQL: reference schema for frame, selection, and evaluation

The tables below are **illustrative training models**. Production requires permissions, indexes, partitions, transactions, retention, event history, and guards preventing conflicting overwrites of logical results.

```sql
CREATE TABLE dq_sampling_frame (
    snapshot_id          TEXT NOT NULL,
    record_version_id    TEXT NOT NULL,
    source_system        TEXT NOT NULL,
    tenant_id            TEXT NOT NULL,
    event_at             TIMESTAMPTZ,
    available_at         TIMESTAMPTZ,
    raw_evidence_ref     TEXT,
    PRIMARY KEY (snapshot_id, record_version_id)
);

CREATE TABLE dq_frame_manifest (
    snapshot_id          TEXT NOT NULL,
    source_system        TEXT NOT NULL,
    expected_record_n    BIGINT NOT NULL CHECK (expected_record_n >= 0),
    snapshot_status      TEXT NOT NULL,
    manifest_version     TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, source_system)
);

CREATE TABLE dq_sampling_membership (
    sampling_design_id   TEXT NOT NULL,
    frame_snapshot_id   TEXT NOT NULL,
    record_version_id    TEXT NOT NULL,
    source_system        TEXT NOT NULL,
    population_n_h      BIGINT NOT NULL CHECK (population_n_h > 0),
    realized_sample_n_h BIGINT NOT NULL CHECK (realized_sample_n_h > 0),
    design_weight       NUMERIC(24,8) NOT NULL
        CHECK (design_weight > 0),
    selection_rank      BIGINT NOT NULL CHECK (selection_rank > 0),
    PRIMARY KEY (
        sampling_design_id, frame_snapshot_id, record_version_id
    ),
    FOREIGN KEY (frame_snapshot_id, record_version_id)
        REFERENCES dq_sampling_frame(snapshot_id, record_version_id)
);

CREATE TABLE dq_sample_rule_outcomes (
    evaluation_run_id    TEXT NOT NULL,
    frame_snapshot_id   TEXT NOT NULL,
    record_version_id   TEXT NOT NULL,
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    outcome             TEXT NOT NULL,
    evidence_ref        TEXT,
    evaluated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        evaluation_run_id, frame_snapshot_id,
        record_version_id, rule_id, rule_version
    )
);
```

**Conventions:** `dq_sampling_frame` is the **finalized frame** at one target record-version grain, not raw intake. `dq_frame_manifest` reconciles expected source counts. `dq_sampling_membership` records membership and design weights. `dq_sample_rule_outcomes` holds one effective conclusion per record and rule in a run; separate execution attempts and conflicts rather than silently `UPDATE`-ing outcomes.

`design_weight` is stored with finite precision for convenience; during estimation, recompute `population_n_h::numeric/realized_sample_n_h` for exact design consistency. **Never** use prematurely rounded weights to assert exact population totals to the single record.

## 13. PostgreSQL: checking coverage before sampling

Suppose the target is snapshot `orders-20261209-final-v1` with sources A and B. The manifest must hold `expected_record_n` at the **same grain**, and loaded record versions must have `available_at` respecting the cutoff. If Source B is completely missing, never sample A alone and report 100% frame completeness.

```sql
WITH params AS (
    SELECT
        'orders-20261209-final-v1'::text AS snapshot_id,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
frame_counts AS (
    SELECT
        f.snapshot_id,
        f.source_system,
        COUNT(*) AS actual_frame_n
    FROM dq_sampling_frame AS f
    CROSS JOIN params AS p
    WHERE f.snapshot_id = p.snapshot_id
      AND f.available_at <= p.as_of
    GROUP BY f.snapshot_id, f.source_system
)
SELECT
    m.snapshot_id,
    m.source_system,
    m.manifest_version,
    m.snapshot_status,
    m.expected_record_n,
    COALESCE(f.actual_frame_n, 0) AS actual_frame_n,
    CASE
        WHEN m.snapshot_status <> 'FINALIZED'
            THEN 'MANIFEST_NOT_FINALIZED'
        WHEN COALESCE(f.actual_frame_n, 0) <> m.expected_record_n
            THEN 'FRAME_COUNT_MISMATCH'
        ELSE 'FRAME_COUNT_MATCH'
    END AS frame_check_outcome
FROM dq_frame_manifest AS m
CROSS JOIN params AS p
LEFT JOIN frame_counts AS f
  ON f.snapshot_id = m.snapshot_id
 AND f.source_system = m.source_system
WHERE m.snapshot_id = p.snapshot_id
ORDER BY m.source_system;
```

**Interpretation:**

- Counts cover **loaded record versions available before cutoff**. If `available_at=NULL`, rows are excluded; monitor missing metadata separately.
- If the manifest expects B yet frame has 0 rows for B, `FRAME_COUNT_MISMATCH` surfaces. Never replace 0 rows of B with 0% B defects.
- If the frame contains **an extra source unlisted in the manifest**, a manifest-driven query will miss it. Add a **frame records without manifest** or expected-source catalog check before certifying coverage.
- Matching counts **do not prove record identities match**. One missing record and one duplicate can cancel in total count; check source locators/record IDs, uniqueness, and source lists.
- If a manifest was created **after cutoff** or unapproved, never treat it as "truth at cutoff". Enforce effective/recorded/as-of semantics on `manifest_version`.

## 14. PostgreSQL: reproducible stratified sampling

Goal: select up to `100` records each from sources A and B within the snapshot. Ordering is deterministically hashed from **qualified record-version ID**, avoiding `random()` so selected records are auditable.

```sql
WITH params AS (
    SELECT
        'orders-20261209-final-v1'::text AS snapshot_id,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of,
        'SOURCE_BALANCED_V1'::text AS sampling_design_id,
        'sampling-salt-v1'::text AS sampling_salt
),
frame AS (
    SELECT
        f.snapshot_id,
        f.record_version_id,
        f.source_system
    FROM dq_sampling_frame AS f
    CROSS JOIN params AS p
    JOIN dq_frame_manifest AS m
      ON m.snapshot_id = f.snapshot_id
     AND m.source_system = f.source_system
    WHERE f.snapshot_id = p.snapshot_id
      AND f.available_at <= p.as_of
      AND m.snapshot_status = 'FINALIZED'
      AND f.source_system IN ('A', 'B')
),
stratum_sizes AS (
    SELECT source_system, COUNT(*) AS population_n_h
    FROM frame
    GROUP BY source_system
),
stratum_targets AS (
    SELECT
        source_system, population_n_h,
        LEAST(
            population_n_h,
            CASE source_system
                WHEN 'A' THEN 100::bigint
                WHEN 'B' THEN 100::bigint
            END
        ) AS intended_sample_n_h
    FROM stratum_sizes
),
ranked AS (
    SELECT
        f.*,
        t.population_n_h,
        t.intended_sample_n_h,
        ROW_NUMBER() OVER (
            PARTITION BY f.source_system
            ORDER BY md5(
                p.sampling_salt || '|'
                || f.snapshot_id || '|'
                || f.source_system || '|'
                || f.record_version_id
            ), f.record_version_id
        ) AS selection_rank
    FROM frame AS f
    JOIN stratum_targets AS t
      ON t.source_system = f.source_system
    CROSS JOIN params AS p
),
chosen AS (
    SELECT
        *,
        COUNT(*) OVER (
            PARTITION BY source_system
        ) AS realized_sample_n_h
    FROM ranked
    WHERE selection_rank <= intended_sample_n_h
)
SELECT
    p.sampling_design_id,
    c.snapshot_id AS frame_snapshot_id,
    c.record_version_id,
    c.source_system,
    c.population_n_h,
    c.realized_sample_n_h,
    c.selection_rank,
    c.population_n_h::numeric
        / NULLIF(c.realized_sample_n_h, 0)
        AS design_weight
FROM chosen AS c
CROSS JOIN params AS p
ORDER BY c.source_system, c.selection_rank;
```

**How it works:**

1. `frame` locks snapshot, cutoff, and sources A/B. Before calling this sample representative, require **Section 13's coverage check to pass**, confirming all expected sources/strata exist.
2. `population_n_h` is counted from the **finalized frame**, never from raw rows ignoring cutoff.
3. `intended_sample_n_h` takes fewer than 100 if a source has fewer than 100 items; a full census of a stratum gets weight 1.
4. `ROW_NUMBER` orders by `md5(salt|snapshot|source|record)`, breaking ties by `record_version_id`. Given unique IDs and a frozen frame, output is **reproducible**. MD5 is used strictly as a **pseudo-random scatter ordering**, never for authentication or tamper-proofing.
5. `realized_sample_n_h` counts **actually drawn rows per stratum**, then `design_weight=N_h/n_h`.
6. When `N_A=8,000, N_B=2,000` and `n_A=n_B=100`, an A row gets weight `80` and a B row gets weight `20`.

**Randomness boundaries:** Hash ordering produces **reproducible pseudo-random** sampling, not true probabilistic SRS if the salt is fixed and IDs are structured or adversarial. To support probability inference, manage salt/seed generation by design, guard record IDs against manipulation, verify hash uniformity, and keep selection audit logs. In **adversarial/fraud** scenarios, never use public MD5 so data emitters cannot predict and game selection.

**Never rerun and overwrite published sample memberships** after frame updates. Persist **selected record IDs, frame version, design version, policy-controlled salt/seed**, and `FINALIZED` state. For post-backfill evaluation, create a new snapshot/design run.

### 14.1. Reconciling sample distributions against the frame

Suppose Section 14's output is saved into `dq_sampling_membership` with `sampling_design_id='SOURCE_BALANCED_V1'`. Reconcile sample vs. frame and weights:

```sql
WITH population AS (
    SELECT source_system, COUNT(*) AS population_n
    FROM dq_sampling_frame
    WHERE snapshot_id = 'orders-20261209-final-v1'
      AND available_at
          <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
    GROUP BY source_system
),
sample AS (
    SELECT source_system,
           COUNT(*) AS sample_n,
           MIN(population_n_h) AS saved_population_n_h,
           MAX(population_n_h) AS max_saved_population_n_h,
           MIN(realized_sample_n_h) AS saved_sample_n_h,
           MAX(realized_sample_n_h) AS max_saved_sample_n_h
    FROM dq_sampling_membership
    WHERE sampling_design_id = 'SOURCE_BALANCED_V1'
      AND frame_snapshot_id = 'orders-20261209-final-v1'
    GROUP BY source_system
)
SELECT
    COALESCE(p.source_system, s.source_system) AS source_system,
    p.population_n,
    s.sample_n,
    s.saved_population_n_h,
    s.max_saved_population_n_h,
    s.saved_sample_n_h,
    s.max_saved_sample_n_h,
    ROUND(
        100.0 * s.sample_n / NULLIF(p.population_n, 0),
        3
    ) AS sampled_pct
FROM population AS p
FULL OUTER JOIN sample AS s
  ON s.source_system = p.source_system
ORDER BY source_system;
```

If `MIN(population_n_h)≠MAX(population_n_h)` inside a stratum, membership metadata is inconsistent. If `sample_n≠saved_sample_n_h`, records were dropped/duplicated or the contract changed. If snapshot population differs from saved `N_h`, check whether **the frame changed** or filters shifted rather than adjusting weights to hide the mismatch.

### 14.2. Fixed samples vs. late-updating sources

A record with `event_at` Dec 09 yet `available_at` Dec 11 **did not exist in the frame at the Dec 10 cutoff**. To measure quality **as of Dec 10**, never sneak late rows into Dec 10's sample. To evaluate **completeness/timeliness after full arrival**, create a new run/snapshot with `supersedes` if an earlier report needs restatement.

## 15. PostgreSQL: weighted defect estimation without hiding unevaluated rows

After saving fixed membership, run rules on **every selected member**. `dq_sample_rule_outcomes` (Section 12) stores one effective outcome per record and rule.

Assumptions:

- `PASS`: evaluated and rule satisfied.
- `FAIL`: evaluated and rule violated under approved policy.
- `REVIEW`, `EVALUATION_ERROR`, `MISSING_EVIDENCE`, or **no outcome row**: official label unknown; **never** enter the defect denominator as PASS.
- Each stratum used valid SRS or an accepted pseudo-random design for estimation.

```sql
WITH assessed AS (
    SELECT
        m.source_system,
        m.record_version_id,
        m.population_n_h,
        m.realized_sample_n_h,
        o.outcome
    FROM dq_sampling_membership AS m
    LEFT JOIN dq_sample_rule_outcomes AS o
      ON o.frame_snapshot_id = m.frame_snapshot_id
     AND o.record_version_id = m.record_version_id
     AND o.evaluation_run_id = 'dq-orders-check-20261210-v1'
     AND o.rule_id = 'DQ.ORDER.REQUIRED_FIELDS'
     AND o.rule_version = '1.0.0'
    WHERE m.sampling_design_id = 'SOURCE_BALANCED_V1'
      AND m.frame_snapshot_id = 'orders-20261209-final-v1'
),
per_stratum AS (
    SELECT
        source_system,
        MAX(population_n_h) AS n_population,
        COUNT(*) AS n_selected,
        COUNT(*) FILTER (
            WHERE outcome = 'PASS'
        ) AS n_pass,
        COUNT(*) FILTER (
            WHERE outcome = 'FAIL'
        ) AS n_fail,
        COUNT(*) FILTER (
            WHERE outcome NOT IN ('PASS', 'FAIL')
               OR outcome IS NULL
        ) AS n_unknown
    FROM assessed
    GROUP BY source_system
),
overall AS (
    SELECT
        SUM(n_population) AS population_n,
        SUM(n_selected) AS sample_n,
        SUM(n_pass) AS pass_n,
        SUM(n_fail) AS fail_n,
        SUM(n_unknown) AS unknown_n,
        SUM(
            n_population::numeric * n_fail
            / NULLIF(n_selected, 0)
        ) AS estimated_fail_total,
        SUM(n_population::numeric) AS total_weighted_population
    FROM per_stratum
)
SELECT
    population_n, sample_n, pass_n, fail_n, unknown_n,
    CASE
        WHEN unknown_n = 0 AND sample_n > 0
        THEN ROUND(
            100 * estimated_fail_total
            / NULLIF(total_weighted_population, 0),
            3
        )
        ELSE NULL
    END AS weighted_fail_pct_only_if_complete,
    CASE
        WHEN sample_n = 0 THEN 'NO_SAMPLE'
        WHEN unknown_n > 0 THEN 'NOT_FULLY_EVALUATED'
        ELSE 'READY_FOR_DESIGN_BASED_ESTIMATION'
    END AS estimate_status
FROM overall;
```

**Example:** With 100 rows sampled per source, 1 FAIL in A and 12 FAIL in B, `estimated_fail_total=8,000×1/100+2,000×12/100=320`; weighted rate is `320/10,000=3.2%`. `estimated_fail_total` is an **estimated defect total**, not 320 directly observed defects.

**What to avoid:**

1. If even one row is `REVIEW`, overall status must read **`NOT_FULLY_EVALUATED`** rather than reporting a weighted rate as if all outcomes were known. You can compute logical bounds or nonresponse sensitivity separately under explicit assumptions.
2. `per_stratum` uses `MAX(population_n_h)` and `COUNT(*)` over membership. Verify `N_h/n_h` consistency per Section 14.1 first; if membership has duplicates or gaps, do not use the estimate.
3. **Never treat failures from a buggy rule as ground truth.** `FAIL` counts reflect the applied rule/version and evidence.
4. **Confidence intervals must use stratified variance** as in Section 7.1; this query returns a **point estimate**, not a naive CI from `sample_n` or Wilson on `13/200`.
5. If outcomes have multiple revisions/attempts, pick one finalized revision; if two conflicting outcomes share a logical key, flag a conflict instead of multiplying rows in a join.
6. A source completely absent from membership will not appear in `per_stratum`; reconcile against the **required-source manifest** before emitting `READY_FOR_DESIGN_BASED_ESTIMATION`.

### 15.1. Reporting defects per stratum, not just one overall rate

```sql
SELECT
    m.source_system,
    COUNT(*) AS sampled_n,
    COUNT(*) FILTER (WHERE o.outcome = 'FAIL') AS fail_n,
    COUNT(*) FILTER (WHERE o.outcome = 'PASS') AS pass_n,
    COUNT(*) FILTER (
        WHERE o.outcome IS NULL
           OR o.outcome NOT IN ('PASS', 'FAIL')
    ) AS not_evaluable_n,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE o.outcome = 'FAIL'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE o.outcome IN ('PASS', 'FAIL')
            ), 0
        ), 2
    ) AS fail_pct_among_evaluable
FROM dq_sampling_membership AS m
LEFT JOIN dq_sample_rule_outcomes AS o
  ON o.frame_snapshot_id = m.frame_snapshot_id
 AND o.record_version_id = m.record_version_id
 AND o.evaluation_run_id = 'dq-orders-check-20261210-v1'
 AND o.rule_id = 'DQ.ORDER.REQUIRED_FIELDS'
 AND o.rule_version = '1.0.0'
WHERE m.sampling_design_id = 'SOURCE_BALANCED_V1'
  AND m.frame_snapshot_id = 'orders-20261209-final-v1'
GROUP BY m.source_system
ORDER BY m.source_system;
```

**`fail_pct_among_evaluable` describes only the evaluable slice of each stratum**, not an unbiased stratum estimate when nonresponse correlates with defects. For example, the worst-corrupted records are precisely the ones yielding `EVALUATION_ERROR`; dividing only by easily parsed rows underestimates defect rates.

### 15.2. Design-consistent interval estimation

When each stratum has at least 2 known binary PASS/FAIL outcomes, compute variance via `W_h^2(1-n_h/N_h)s_h^2/n_h`. For very low defect rates, avoid displaying normal intervals that go negative or lack support; consider survey-design intervals, Bayesian intervals with disclosed priors, replicate weights, or reporting **bounded uncertainty** instead of false precision.

When comparing **baseline vs. current** under two different designs, compute each period's variance, account for covariance if units overlap/pair, and annotate weight changes.

## 16. PostgreSQL: tracking drift while preserving denominators and composition

Suppose you have **aggregated, versioned summary tables** per period:

```text
dq_stratum_period_metrics(
    period_id TEXT,       -- BASELINE / CURRENT
    source_system TEXT,
    population_n BIGINT,
    sampled_n BIGINT,
    evaluated_n BIGINT,
    failed_n BIGINT,
    rule_id TEXT,
    rule_version TEXT,
    sampling_design_id TEXT,
    snapshot_id TEXT
)
```

The query below separates:

- Overall rate under **each period's actual composition** (evaluating the real system in that period).
- Rate **standardized to the baseline composition** (evaluating within-source defect shifts after removing composition effects).

```sql
WITH params AS (
    SELECT
        'DQ.ORDER.REQUIRED_FIELDS'::text AS rule_id,
        '1.0.0'::text AS rule_version
),
scope AS (
    SELECT m.*
    FROM dq_stratum_period_metrics AS m
    CROSS JOIN params AS p
    WHERE m.rule_id = p.rule_id
      AND m.rule_version = p.rule_version
      AND m.period_id IN ('BASELINE', 'CURRENT')
      AND m.sampled_n > 0
      AND m.sampled_n = m.evaluated_n
),
population_totals AS (
    SELECT period_id,
           SUM(population_n) AS total_population_n
    FROM scope
    GROUP BY period_id
),
rates AS (
    SELECT
        s.period_id, s.source_system,
        s.population_n, s.sampled_n, s.failed_n,
        t.total_population_n,
        s.failed_n::numeric / NULLIF(s.sampled_n, 0)
            AS estimated_stratum_rate,
        s.population_n::numeric
            / NULLIF(t.total_population_n, 0)
            AS observed_population_weight
    FROM scope AS s
    JOIN population_totals AS t
      ON t.period_id = s.period_id
),
baseline_weights AS (
    SELECT source_system,
           observed_population_weight AS reference_weight
    FROM rates
    WHERE period_id = 'BASELINE'
)
SELECT
    r.period_id,
    ROUND(
        100 * SUM(
            r.observed_population_weight * r.estimated_stratum_rate
        ), 3
    ) AS overall_fail_pct_by_period_composition,
    ROUND(
        100 * SUM(
            b.reference_weight * r.estimated_stratum_rate
        ), 3
    ) AS standardized_pct_at_baseline_composition
FROM rates AS r
JOIN baseline_weights AS b USING (source_system)
GROUP BY r.period_id
ORDER BY r.period_id;
```

**Do not use this query verbatim when sources appear or vanish:** `JOIN baseline_weights` drops sources absent from baseline. Before running, verify **both periods share identical strata**, every stratum has complete samples/evaluations, `population_n` comes from a full manifest, and rows are not duplicated by period/source. If a new stratum appears, report **NEW_STRATUM_NOT_COMPARABLE** or apply an approved alternate standardization policy instead of dropping it silently.

Additionally:

- The query assumes per-stratum rates equal `failed_n/sampled_n` under stratified SRS without replacement and 100% evaluated samples. For cluster, multi-stage, or nonresponse-adjusted designs, substitute the appropriate estimators and variances.
- `overall_fail_pct` can change when source mix changes, **even when per-source defect rates stay flat**.
- `standardized_pct` reflects a hypothetical **baseline mix**, not the real defect rate in current; report both to avoid masking the business impact of composition drift.
- The query computes no CIs; include per-period variances and covariance handling before asserting statistical significance.

## 17. Java 17+: rates, Wilson, detection probability, and stratified variance

The code below is a **standalone compilable Java 17+ example**. It:

- Uses `Stratum(populationN, sampleN, failedN)` and **computes only when samples have complete binary outcomes**.
- Computes **population-weighted** defect rates and **stratified SRS-without-replacement** standard error.
- Computes Wilson intervals for a **single iid/near-binomial sample**, avoiding mechanical application of Wilson to disproportionate stratified 200-row samples.
- Computes probability of detecting ≥1 defect under independent draws with prevalence `p`, and required draws for target detection probability.
- Computes Kish weight-only `n_eff` and standard error for differences of two **independent** proportions.

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class SamplingUncertaintyExample {
    private static final double Z_95 = 1.96;

    record Interval(double lower, double upper) {}

    record Stratum(
        String name,
        long populationN,
        long sampleN,
        long failedN
    ) {
        Stratum {
            Objects.requireNonNull(name);
            if (populationN <= 0
                    || sampleN <= 0
                    || sampleN > populationN
                    || failedN < 0
                    || failedN > sampleN) {
                throw new IllegalArgumentException(
                    "Invalid population/sample/failure counts"
                );
            }
        }

        double errorRate() {
            return (double) failedN / sampleN;
        }

        double designWeight() {
            return (double) populationN / sampleN;
        }
    }

    static Interval wilson(long failed, long sampled, double z) {
        if (sampled <= 0 || failed < 0 || failed > sampled
                || !Double.isFinite(z) || z <= 0) {
            throw new IllegalArgumentException(
                "Invalid Wilson inputs"
            );
        }
        double n = sampled;
        double p = (double) failed / n;
        double z2 = z * z;
        double denominator = 1.0 + z2 / n;
        double center = (p + z2 / (2.0 * n))
            / denominator;
        double half = z / denominator
            * Math.sqrt(
                p * (1.0 - p) / n
                + z2 / (4.0 * n * n)
            );
        return new Interval(
            Math.max(0.0, center - half),
            Math.min(1.0, center + half)
        );
    }

    static double stratifiedEstimate(List<Stratum> strata) {
        if (strata == null || strata.isEmpty()) {
            throw new IllegalArgumentException("No strata");
        }
        double totalN = 0.0;
        double estimatedFailedN = 0.0;
        for (Stratum h : strata) {
            totalN += h.populationN();
            estimatedFailedN +=
                h.populationN() * h.errorRate();
        }
        return estimatedFailedN / totalN;
    }

    static double stratifiedStandardError(
        List<Stratum> strata
    ) {
        if (strata == null || strata.isEmpty()) {
            throw new IllegalArgumentException("No strata");
        }
        double populationN = strata.stream()
            .mapToDouble(Stratum::populationN).sum();
        double variance = 0.0;

        for (Stratum h : strata) {
            double N = h.populationN();
            double n = h.sampleN();
            double W = N / populationN;
            double samplingFraction = n / N;

            if (h.sampleN() == h.populationN()) {
                // Full census of stratum => zero sampling error.
                continue;
            }
            if (h.sampleN() < 2) {
                // Cannot estimate within-stratum variance with n=1.
                throw new IllegalArgumentException(
                    "Need >=2 draws per non-census stratum: "
                    + h.name()
                );
            }
            double p = h.errorRate();
            double sampleVariance =
                (n / (n - 1.0)) * p * (1.0 - p);
            variance += W * W
                * (1.0 - samplingFraction)
                * sampleVariance / n;
        }
        return Math.sqrt(variance);
    }

    static double kishWeightEffectiveN(
        List<Stratum> strata
    ) {
        if (strata == null || strata.isEmpty()) {
            throw new IllegalArgumentException("No strata");
        }
        double sumW = 0.0;
        double sumSquaredW = 0.0;
        for (Stratum h : strata) {
            double w = h.designWeight();
            sumW += h.sampleN() * w;
            sumSquaredW += h.sampleN() * w * w;
        }
        return sumW * sumW / sumSquaredW;
    }

    static double detectionProbability(
        double prevalence, long independentDraws
    ) {
        if (!Double.isFinite(prevalence)
                || prevalence < 0.0
                || prevalence > 1.0
                || independentDraws < 0) {
            throw new IllegalArgumentException(
                "Invalid prevalence/draw count"
            );
        }
        if (prevalence == 1.0) {
            return independentDraws == 0 ? 0.0 : 1.0;
        }
        // Numerically stable for tiny prevalence:
        // 1 - (1-p)^n = -expm1(n*log1p(-p)).
        return -Math.expm1(
            independentDraws * Math.log1p(-prevalence)
        );
    }

    static long requiredDrawsToDetect(
        double prevalence, double targetProbability
    ) {
        if (!Double.isFinite(prevalence)
                || prevalence <= 0.0
                || prevalence > 1.0
                || !Double.isFinite(targetProbability)
                || targetProbability <= 0.0
                || targetProbability >= 1.0) {
            throw new IllegalArgumentException(
                "Invalid detection design parameters"
            );
        }
        if (prevalence == 1.0) return 1L;
        double required = Math.log1p(-targetProbability)
            / Math.log1p(-prevalence);
        if (!Double.isFinite(required)
                || required > Long.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Required sample too large"
            );
        }
        return (long) Math.ceil(required);
    }

    static long worstCaseSampleSize(
        double margin, double z
    ) {
        if (!Double.isFinite(margin)
                || margin <= 0.0
                || margin >= 1.0
                || !Double.isFinite(z) || z <= 0.0) {
            throw new IllegalArgumentException("Invalid margin/z");
        }
        double required = z * z * 0.25
            / (margin * margin);
        if (required > Long.MAX_VALUE) {
            throw new IllegalArgumentException("Too many draws");
        }
        return (long) Math.ceil(required);
    }

    static double independentDifferenceSe(
        long failed1, long n1, long failed2, long n2
    ) {
        if (n1 <= 0 || n2 <= 0 || failed1 < 0
                || failed2 < 0
                || failed1 > n1 || failed2 > n2) {
            throw new IllegalArgumentException(
                "Invalid independent proportion counts"
            );
        }
        double p1 = (double) failed1 / n1;
        double p2 = (double) failed2 / n2;
        return Math.sqrt(
            p1 * (1.0 - p1) / n1
            + p2 * (1.0 - p2) / n2
        );
    }

    public static void main(String[] args) {
        List<Stratum> strata = List.of(
            new Stratum("A", 8000, 100, 1),
            new Stratum("B", 2000, 100, 12)
        );

        double sampleRate = 13.0 / 200.0;
        double weightedRate = stratifiedEstimate(strata);
        double designSe = stratifiedStandardError(strata);
        double kishN = kishWeightEffectiveN(strata);

        System.out.printf(
            Locale.ROOT,
            "Unweighted sample error rate: %.2f%%%n",
            100.0 * sampleRate
        ); // 6.50%
        System.out.printf(
            Locale.ROOT,
            "Population-weighted estimate: %.2f%%%n",
            100.0 * weightedRate
        ); // 3.20%
        System.out.printf(
            Locale.ROOT,
            "Stratified approximate SE: %.3f pp%n",
            100.0 * designSe
        );
        System.out.printf(
            Locale.ROOT,
            "Weight-only effective n: %.1f%n",
            kishN
        ); // ~147.1, excludes cluster correlation

        Interval ci = wilson(3, 100, Z_95);
        System.out.printf(
            Locale.ROOT,
            "Wilson 3/100: [%.2f%%, %.2f%%]%n",
            100.0 * ci.lower(),
            100.0 * ci.upper()
        );

        double detect = detectionProbability(0.001, 100);
        long needed = requiredDrawsToDetect(0.001, 0.95);
        System.out.printf(
            Locale.ROOT,
            "Detect >=1 rare defect, n=100: %.2f%%%n",
            100.0 * detect
        ); // ~9.52%
        System.out.println("Draws for 95% detect: " + needed);
        // 2995 under the independent-draw model

        System.out.println(
            "Worst-case n for +/-5pp: "
            + worstCaseSampleSize(0.05, Z_95)
        ); // 385

        double seDiff = independentDifferenceSe(
            50, 1000, 70, 1000
        );
        System.out.printf(
            Locale.ROOT,
            "SE of 7%% - 5%%: %.3f pp%n",
            100.0 * seDiff
        ); // ~1.061 pp
    }
}
```

### 17.1. When NOT to reuse a formula

| Java method | Valid when | Do NOT apply directly when |
| --- | --- | --- |
| `wilson(k,n,z)` | Near-iid/binomial binary sample, unweighted proportion | Oversampled strata, clustered, correlated streams |
| `stratifiedEstimate` | Known `N_h`, valid random draws per stratum, complete outcomes | Zero-probability strata, biased nonresponse |
| `stratifiedStandardError` | SRS without replacement per stratum, ≥2 draws in non-census strata | Multi-stage, cluster, adaptive selection |
| `kishWeightEffectiveN` | Describing uneven weight dispersion | Treating as a CI or claiming it fixes selection bias |
| `detectionProbability` | Independent draws, stable assumed prevalence `p` | Defects clustered by file, finite frame without replacement |
| `independentDifferenceSe` | Two nearly independent unweighted groups | Paired records, shared frame, sequential/time-correlated |

**Real-world check:** If the same payment appears multiple times due to retries, observations are non-independent and `n` is inflated. If sources A/B run different policy versions, their defect rates cannot be combined under one rule without aligning definitions.

### 17.2. Why Java does not "repair" bad records

This is the **measurement layer**, not the remediation layer. When a record fails a check, preserve:

```text
sample_record_version_id
evaluation_rule_id/version
outcome = FAIL/REVIEW/EVALUATION_ERROR/PASS
evidence_ref
source_snapshot_id
sampling_design_id
review_status
```

Never flip `FAIL` to `PASS` simply because confidence intervals are wide or samples are small. **Uncertainty about the population rate** is distinct from **proof on a specific record**. If an authoritative rule confirms 1 row is invalid, that row remains invalid even if the population CI is wide.

## 18. Building drift monitoring aware of sampling error

A pipeline must track not just `drift_score`, but also **input reliability and sampling design health**:

```mermaid
flowchart TD
    A["Expected manifest + raw snapshot"] --> B["Eligibility/grain/coverage"]
    B --> C{"Frame complete?"}
    C -->|"No"| D["FRAME_INCOMPLETE / investigate"]
    C -->|"Yes"| E["Sampling design + stratification"]
    E --> F["Persist sample IDs + weights + versions"]
    F --> G["Apply versioned DQ rules"]
    G --> H{"Evaluation coverage complete?"}
    H -->|"No"| I["REVIEW/ERROR/INCOMPLETE_ESTIMATE"]
    H -->|"Yes"| J["Weighted metrics + design variance"]
    J --> K["Compare comparable baseline/current cohorts"]
    K --> L["Effect size + uncertainty + drift metric"]
    L --> M{"Impact threshold reached?"}
    M -->|"Yes"| N["Alert with evidence and owner"]
    M -->|"No"| O["Monitor, do not claim perfect quality"]
    N --> P["Validate upstream, release, seasonality"]
    P --> Q["Remediation/re-evaluate under new run"]
```

### 18.1. Classifying incidents by actual root cause

| Observation | What to check before concluding |
| --- | --- |
| Overall defect rate rises while each source stays flat | Source/merchant/tenant composition changed |
| A small source has 2/5 defects | Wide uncertainty; sample more or inspect full source |
| 0 defects in 100 samples | Upper confidence bound is not 0 |
| Drift score spikes while sample shrinks | Sample noise, empty bins, wrong frame |
| An overnight batch is missing | Manifest, timeliness, sampling frame coverage |
| `COUNT(DISTINCT)` differs across periods | Grain, normalization, NULL/duplicate, source mix |
| 1 bad import file corrupts many rows | Cluster correlation, batch-level incident |
| Sudden spike in weird values post-release | Schema/mapping change and producer version |
| SQL and Java return different rates | Rules, null policy, join multiplicity, weights, rounding |

### 18.2. Writing actionable alerts

An **illustrative** monitoring payload:

```json
{
  "run_id": "dq-drift-20261210-1200",
  "rule_id": "DQ.ORDER.REQUIRED_FIELDS",
  "rule_version": "1.0.0",
  "snapshot_id": "orders-20261209-final-v1",
  "frame_manifest_version": "manifest-v3",
  "sampling_design_id": "SOURCE_BALANCED_V1",
  "sampling_scope": {
    "entity_grain": "one_eligible_order_version",
    "source_systems": ["A", "B"]
  },
  "population_n": 10000,
  "sample_n": 200,
  "sample_by_source": {
    "A": {"population_n": 8000, "sample_n": 100, "fail_n": 1},
    "B": {"population_n": 2000, "sample_n": 100, "fail_n": 12}
  },
  "estimated_fail_pct_weighted": "3.2",
  "unweighted_sample_fail_pct": "6.5",
  "evaluation_unknown_n": 0,
  "estimate_status": "READY_FOR_DESIGN_BASED_ESTIMATION",
  "as_of": "2026-12-10T05:00:00Z",
  "evidence_refs": [
    "restricted:sample-membership-20261210",
    "restricted:sample-rule-outcomes-20261210"
  ],
  "owner": "order-data-quality-steward",
  "publication_status": "FINALIZED"
}
```

**Read the fields carefully:** `estimated_fail_pct_weighted=3.2` is an **estimate** in the example, not a certainty and not an assertion that 320 defects were observed. If adding a CI to JSON, include **`interval_type`, `assumptions`, `variance_method`, `confidence_level`** from design-consistent calculations—never tack on a Wilson interval over `13/200` and pretend it is stratified variance.

### 18.3. Conditions before firing a drift alert

A trigger should check multiple dimensions:

1. **Frame completeness:** are all sources/snapshots complete per manifest?
2. **Evaluation completeness:** are there unresolved missing/ERROR/REVIEW items?
3. **Sampling quality:** design followed, `N_h/n_h` valid, small sources covered?
4. **Comparability:** did grain, rules, schema, normalization, timezone, cohort, or policy change?
5. **Effect:** how large is the shift in business units (percentage points, currency, estimated defects)?
6. **Uncertainty:** does the uncertainty interval match the actual sampling mechanism?
7. **Severity:** what downstream or regulatory impact occurs if this is a real bug?
8. **Context:** do campaigns, source releases, calendars, backfills, or concept drift partially explain it?

If a precondition fails, emit **`INSUFFICIENT_EVIDENCE`** or **`DATA_PIPELINE_ISSUE`** instead of asserting `DISTRIBUTION_DRIFT_CONFIRMED`.

## 19. Source governance, privacy, and reproducibility

### 19.1. Evidence retention workflow

Every run should store **at least**:

```text
source_snapshot_id
expected_manifest_id + as_of
sampling_design_id/version
sampling_frame_version
sampled_record_version_ids (restricted)
stratum_population_counts N_h
stratum_selected_counts n_h
selection_algorithm + seed/salt reference
inclusion_probability/design_weight
evaluation_rule_id/version
outcome, reason_code, evaluation_status
reference_data_snapshot_id
baseline_version and baseline window
metric_definition and denominator
uncertainty_method + assumptions
run_id / attempt_id / publication_status
evidence_ref and owner
```

**Protect raw access:** A sampled record ID can link to PII; sample membership and evidence require access controls and retention limits. Never dump customer lists, account numbers, or phone numbers into public alerts. Hashing alone does not anonymize PII.

### 19.2. Reruns, retries, and policy changes

When re-running on the same snapshot/design/rule:

- **Read the finalized membership**, never redraw a new sample and label it the same run.
- Separate **logical run ID** from **execution attempt ID**; retries must not duplicate results.
- If a sampled record is deleted/corrected post-cutoff, retain **point-in-time evidence** within retention policy; otherwise explicitly flag limited replayability.
- If frame/policy/salt changes, create a **new design version** with rationale; compare side-by-side if needed.
- Never flip `REVIEW`/`EVALUATION_ERROR` to `PASS` just to publish KPIs.

A useful audit log answers **which records were sampled, under which rules, and at which cutoff**, not merely "data check ran at 12:00".

### 19.3. Tailoring to data-product risk tiers

- **Exploratory monitoring:** high-risk samples surface bugs fast, yet dashboards must display **DIAGNOSTIC_ONLY** if unrepresentative.
- **Contractual/SLA KPIs:** require defined sampling frames, designs, confidence/margin targets, rule versions, missing/error policies, and finalization deadlines.
- **Financial/healthcare/access reconciliation:** may require **100% inspection of critical records**, with sampling purely as an early check; never use a "clean sample" to excuse critical defects.
- **Drift model monitoring:** requires windowing, uncertainty bounds, segmentation, independence checks, and multiple-testing controls.

No single **"n=385"** number satisfies every tier above.

## 20. Common mistakes when evaluating distributions and drift

| Mistake | What goes wrong? | How to prevent |
| --- | --- | --- |
| Taking 10 clean rows and declaring the whole set clean | Misses rare defects | Report `k/n`, interval type, sampling design, and limits |
| Increasing `n` only inside a low-defect source | Source precision improves, population **coverage bias** remains | Define target/frame and represent all sources |
| Drawing 100 per source and reporting `13/200` globally | Oversampling small sources skews the overall rate | Weight by `N_h/n_h` per stratified design |
| Using Wilson on weighted pooled counts | Violates binomial assumption | Use design-based variance/CI |
| Using `COUNT(*)` on retry attempts instead of payments | Inflates `N` and `n` | Enforce keys/grain and idempotency before sampling |
| Sampling only successfully parsed rows | Hides ingestion and completeness errors | Use manifest/raw frame; report coverage |
| Sampling via `ORDER BY created_at LIMIT 200` | Time/ordering bias, not SRS | Select via a defined random mechanism |
| Sampling one night partition to represent a month | Seasonality/time selection bias | Stratify weekday/hour or sample windows |
| `TABLESAMPLE SYSTEM` with iid CIs | Page/block correlation | Pick proper design or cluster variance |
| Picking 10 files, 100k rows, treating `n=100k` as iid | Underestimates SE due to within-file correlation | Cluster/multistage variance, sample more files |
| Setting rate=0 when `N_h>0, n_h=0` | Hides unassessed segments | `NOT_ESTIMABLE` / raise quota |
| Dropping `REVIEW` rows from denominator and marking PASS | Severe nonresponse bias | Report evaluation coverage, resolve pending |
| Treating `0/100` as upper bound 0 | Misunderstands rare-defect uncertainty | CIs and detection probabilities |
| Mixing VND/EUR in the same raw numeric distribution | Currency-mix shifts look like drift | Unify units via authoritative conversion snapshots |
| Comparing baseline/current across unmapped schema changes | Schema change mistaken for defect | Versioned schemas/normalization + parity |
| Current frame includes post-cutoff data | Temporal leakage | `as_of`, source/manifest history |
| Watching overall rise without source-mix analysis | Misses composition effects | Overall + within-source + standardized |
| Alerting PSI swings on bins with 1–2 rows | False alerts from sparse bins | Inspect bins, min `n`, versioned smoothing |
| Using fixed PSI/KS thresholds regardless of `n` | Wrong alerts on small or huge samples | Assess effect, CI, `n`, and error cost |
| Testing hundreds of metrics hourly at `p<0.05` | Multiple-testing/optional-stopping false alarms | Multiple-testing/sequential policies |
| Reusing the same seed after frame updates | Sample membership shifts | Freeze snapshot and persist membership |
| Using MD5 sample hashes as security proof | Predictable hash, easily gamed | Secure selection when adversaries exist |
| Logging sample IDs/PII in readable logs | Widens data exposure | Evidence refs, access controls, retention |
| Editing raw data to lower defect rates | Destroys evidence and source integrity | Versioned remediation, audit, and replay |

## 21. Practice exercises

### 21.1. Problem A — Defect rate when oversampling high-risk sources

A warehouse has three sources in the same snapshot with finalized logical record lists. Samples are drawn via SRS without replacement **within each source**, with complete PASS/FAIL outcomes:

| Source | `N_h` population | `n_h` sample | `k_h` detected defects |
| --- | ---: | ---: | ---: |
| A | 6,000 | 150 | 3 |
| B | 3,000 | 75 | 9 |
| C | 1,000 | 100 | 20 |
| **Total** | **10,000** | **325** | **32** |

**Questions:**

1. Compute the **unweighted** sample defect rate.
2. Compute `W_A, W_B, W_C` and per-source defect rates.
3. Compute the **population-weighted** overall defect rate estimate.
4. What is `estimated_fail_total`? Can it be called the verified defect count?
5. If stratum C drew only 1 record out of `N_C=1000`, do you have enough data to estimate SRS variance for stratum C alone?
6. If 5/100 C rows hit `EVALUATION_ERROR` from a corrupted file, can you drop those 5 rows, keep `N_C/n_C`, and declare C's rate unbiased?

### 21.2. Problem B — Rare defects and confidence intervals

An identifier validation rule finds **0 defects** in a near-iid random sample `n=100`.

7. What is the observed defect rate? Is "zero defects in the population" valid?
8. Roughly what is the **two-sided 95% Wilson** upper bound? Compare against the **one-sided** rule of three.
9. If a rare defect occurs independently at `p=0.001`, what is the probability of catching ≥1 defect in 100 rows?
10. For the same `p=0.001` and a 95% detection target, how many independent draws are required?
11. If all 10,000 rows came from **one file** while defects occur only in a few other files, why is the row-level binomial formula misleading?

### 21.3. Problem C — Sample size and finite populations

A KPI tracks defect rate in a finite population of `N=1,000` record versions via SRS without replacement.

12. With unknown `p`, for a ±5 pp margin at 95% confidence under the approximation, what is the large-population `n_0`?
13. After finite population correction, roughly what is the reference sample size?
14. When should finite population correction NOT be applied?
15. If sampling by merchant with intra-merchant correlation `\rho=0.1` and cluster size `m=20`, roughly what is the design effect?
16. With `n=1000` sampled rows and `DEFF≈2.9`, what is the heuristic iid-equivalent row count? Can this serve as an exact answer for every statistic?

### 21.4. Problem D — Comparing two periods and composition drift

Both periods share the same rule and grain, while source mix shifts:

```text
Baseline:
  Source A: 80% volume, error rate 1%
  Source B: 20% volume, error rate 12%

Current:
  Source A: 50% volume, error rate 1%
  Source B: 50% volume, error rate 12%
```

17. Compute overall defect rate in both periods. Why did overall rise while per-source rates stayed flat?
18. Standardizing to the **80% A / 20% B** mix for both periods, what is each period's rate?
19. Should you publish only the standardized rate to hide the higher current overall rate?
20. If baseline had 50/1,000 defects and current had 70/1,000 across two near-independent samples, compute the difference and approximate SE. Is there strong evidence of degradation under an ~95% interval?
21. If both periods scale from 1,000 to 100,000 samples with rates remaining 5% vs. 7%, what changes about uncertainty? What **does not automatically change** about business significance?

### 21.5. Problem E — Sampling and monitoring

22. Write PostgreSQL SQL selecting 100 record versions per source ordered deterministically by `md5(salt|snapshot|source|record_id)` and computing `N_h/n_h`.
23. Design a check catching **Source B expecting 2,000 rows while frame holds 0 rows of B**.
24. If `dq_sampling_membership` saved 200 record IDs and a backfill later adds 50 records to the frame, should you re-sample and overwrite the same `sampling_design_id`?
25. Baseline has 1,000 rows and current has only 20 rows. Is high PSI enough to declare meaningful drift? What else is needed?
26. A dashboard monitors 100 fields hourly at p-value 0.05. When null hypotheses are true and tests are valid, what is the expected false-alarm count per sweep?
27. A 200-row sample has 9 FAIL, 10 `REVIEW/EVALUATION_ERROR`, and 181 PASS. Can you immediately publish `9/200` as the complete sample defect rate? What remains unknown?
28. Design an evidence JSON payload for a drift metric carrying `frame_snapshot_id`, `sampling_design_id`, `rule_version`, `n_h/N_h`, uncertainty method, cutoff, sample IDs/evidence refs, and publication state.
29. Name two cases where **you should not replace full inspection with sampling**, and why.
30. Build a SQL–Java parity test suite for stratified sampling covering empty strata, census strata, missing outcomes, out-of-order retries, different sample salts, and new rule versions.

### 21.6. Guided answers

**Problem A (Questions 1–6):**

- `\hat p_{\mathrm{sample}}=32/325≈9.85%`.
- Population weights `W_A=0.6`, `W_B=0.3`, `W_C=0.1`.
- Per-source defect rates: A `3/150=2%`; B `9/75=12%`; C `20/100=20%`.
- Stratified estimate:

\[
\hat p_{\mathrm{st}}
=0.6\times0.02+0.3\times0.12+0.1\times0.20
=0.068=6.8\%.
\]

- Estimated defect total `10,000×0.068=680`. **Only 32 defects in the sample were directly observed**; 680 is a design-based extrapolation, not 680 individual defect proofs.
- A non-census stratum with `n_h=1` cannot estimate stratum sample variance via `s_h^2/(n_h)`. Draw more samples or use an explicitly assumed model.
- If 5 C rows are unevaluated, handle nonresponse/coverage explicitly rather than altering `n_h` or dropping those 5 rows and claiming unbiasedness. Weighting by `N_C/100` cannot fix **bias if corrupted files correlate with FAIL probability**.

**Problem B (Questions 7–11):**

- `0/100=0%` is the observed rate; it **does not** prove zero population defects.
- **Two-sided 95%** Wilson upper bound is ~`3.7%`, while the one-sided rule-of-three bound is ~`3%`. Always state the interval type.
- Probability of detecting at least one defect:

\[
1-(1-0.001)^{100}\approx9.52\%.
\]

- Minimum draws for ≥95% detection under iid is roughly **2,995**.
- When defects cluster in a few files, rows within a file **are correlated**, so file-selection odds dominate row counts; sample more files and estimate using cluster design.

**Problem C (Questions 12–16):**

- `n_0≈385` for `p=0.5`, `z=1.96`, and `e=0.05`.
- For `N=1,000`, finite correction yields `n≈279` rounded up.
- Never apply FPC to streaming data without a finite frame, sampling with replacement, or unknown `N`.
- `DEFF≈1+(20-1)×0.1=2.9`. `n_\mathrm{eff}≈1000/2.9≈345` heuristically; not exact for multi-stage or unequal-cluster designs.

**Problem D (Questions 17–21):**

- Overall baseline `0.8×1%+0.2×12%=3.2%`.
- Overall current `0.5×1%+0.5×12%=6.5%`.
- Standardized to baseline mix stays `3.2%` for both periods because within-source rates stayed flat. This **explains composition drift** without erasing the higher actual defect rate users experienced in current.
- Difference `7%-5%=+2` pp. For two near-independent samples of `n=1000`, `SE≈1.06` pp, 95% halfwidth ≈`2.08` pp, so the approximate interval still covers 0.
- At `n=100,000` per period, `SE≈0.106` pp and halfwidth ≈`0.208` pp, sharpening statistical precision **if** sampling assumptions hold. The practical shift remains **+2 pp**.

**Problem E (Questions 22–30):**

- Section 14 provides the hash-ranked sampling query and `N_h/n_h` weights. **Persist membership**, not just the seed.
- When Source B is missing from frame, `dq_frame_manifest` reconciliation must return `FRAME_COUNT_MISMATCH` and **block full-coverage claims**.
- Backfills alter the frame; preserve old samples and snapshots for audit, and create a new `frame_snapshot_id/sampling_design_version` for new runs without overwriting.
- High PSI on current `n=20` can stem from sparse bins/noise; inspect cohorts, uncertainty, history, variance method, and impact thresholds.
- For 100 tests at `\alpha=0.05`, expected false positives are **5 per sweep** if assumptions hold and nulls are true; address multiple testing and sequential monitoring.
- In a 200-row sample with 9 FAIL, 181 PASS, and 10 unverified, `9/200` is only the **verified FAIL share over all selected rows**, **not the complete sample defect rate**. In the simple unweighted case, the full-sample rate lies between **9/200=4.5% and 19/200=9.5%** depending on the 10 unknown rows; those are **logical bounds on the selected sample**, not a population CI.
- Evidence should capture `snapshot/manifest/sampling frame/rule/baseline/as-of`, `N_h/n_h` and member refs, outcome coverage, interval method, versions, and owner. Protect member refs for sensitive data.
- Never replace full checks with sampling when a severe defect carries unacceptable consequences or when reconciliation/compliance mandates checking every transaction.
- SQL–Java parity tests must reconcile membership, `N_h,n_h,k_h,w_h`, point estimates, variances, NULL/REVIEW handling, and retry/version mechanics; when frames or policies update, test historical replay instead of comparing "current" against old outputs.

## 22. Checklist before publishing sample-based distribution and drift metrics

- [ ] Define **target population, frame, grain, period, tenant/source, eligibility, and as-of**.
- [ ] Reconcile sampling frame against expected manifest, including unparsed, late, or missing sources.
- [ ] Confirm whether **sampling unit** matches **analysis unit**; never count retries/duplicates as independent observations.
- [ ] Choose **SRS, stratified, cluster, time-window**, or diagnostic sampling purposefully; never extrapolate purposive samples directly to population rates.
- [ ] Disclose **`N, n, N_h, n_h`** and per-stratum selection probabilities/weights.
- [ ] Persist sample membership, seed/salt reference, frame snapshot, and algorithm version for replay.
- [ ] Enforce minimum quotas for critical small cohorts; when `n_h=0`, emit `NOT_ESTIMABLE`.
- [ ] Separate PASS/FAIL/REVIEW/ERROR/MISSING_INPUT and disclose evaluation coverage.
- [ ] Never turn unevaluated records into PASS or drop them silently from denominators.
- [ ] Use **design-appropriate** CIs/variances; reserve Wilson for binary proportions meeting assumptions.
- [ ] For rare defects, compute the probability of **missing all defects** even when assumed prevalence is positive.
- [ ] Apply finite population correction when sampling without replacement from finite frames.
- [ ] Account for cluster correlation, design effects, weighting, and effective `n`; never treat nominal `n` as all independent.
- [ ] Keep **identical rules/schemas/normalization/grain/cohorts** across baseline and current, or record approved mappings.
- [ ] Publish **overall**, **within-stratum**, and **standardized** rates when composition drift occurs.
- [ ] Report both **effect size and uncertainty**, never p-value/PSI/KS alone.
- [ ] For PSI/JSD, keep domains/bins fixed and handle zero/sparse bins with versioned policies.
- [ ] Control multiple testing, sequential monitoring, and seasonality to prevent alert storms.
- [ ] Store baseline window, source snapshot, `training_data_as_of`, and evaluation cutoff to prevent temporal leakage.
- [ ] Alert by severity/impact/data product; never treat a statistical signal as automatic proof of a business bug.
- [ ] Never treat sampling hashes as security proofs or anonymization; protect PII in membership/evidence.
- [ ] Maintain owner, review, remediation, and versioned rerun capability, **never overwriting raw data or historical runs**.
- [ ] Test SQL–Java parity on identical fixtures covering small tiers, zero errors, cluster correlation, missing outcomes, replay, and policy updates.

## Key Takeaways

**Sample size governs sampling uncertainty; sampling strategy governs whether results represent the target population.** Larger samples narrow random error under proper assumptions, yet **cannot fix omitted sources, measurement defects, selective nonresponse, or correlated rows within files/merchants**. When a distribution shifts, ask whether the shift stems from **real data changes, source-mix changes, or sampling-design artifacts**. In **DATA_QUALITY**, PostgreSQL and Java enable reproducible sampling, rate estimation, and uncertainty measurement, while **grain, manifests, weights, source cutoffs, versioned rules, cohort comparability, and audit evidence** determine how trustworthy conclusions about data quality and drift truly are.
