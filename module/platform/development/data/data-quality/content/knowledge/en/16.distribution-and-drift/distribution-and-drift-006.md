# Detecting Data Drift Against a Baseline

An order pipeline still runs on schedule, the `amount` column is still numeric, records are not duplicated, and the `NULL` rate looks acceptable. Yet over the past ten days, the **share of high-value orders doubled** compared to the reference period. That could be a successful sales campaign, a customer-mix shift, a currency-unit conversion bug, missing low-value transactions, or a change in how the source system emits data.

The question of **data drift monitoring** is not immediately **"is the data right or wrong?"**, but rather:

> **"How much does the current data distribution differ from the chosen baseline distribution, on which attributes and groups, is the change reliable, and does it require action?"**

This lesson, **"Detecting Data Drift Against a Baseline"**, belongs to the **Distribution and Drift** chapter of the **DATA_QUALITY** module. Learners will build a scoped, versioned baseline, compare value-interval shares, quantiles, and missingness rates, compute the **Population Stability Index (PSI)**, detect distortions caused by group mixing and late-arriving data, practice with **PostgreSQL/Java 17**, and design alerts and investigation workflows.

In **DATA_QUALITY**, drift monitoring complements data profiling and checks for **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Drift is a **distribution-shift signal**, not automatically synonymous with a failure on any quality dimension.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **data drift**, **concept drift**, **label/target drift**, **schema drift**, and changes in **data quality metrics**.
2. Build a **baseline contract** specifying attribute, grain, population, source, group, unit, time window, timezone, snapshot, and cutoff timestamp.
3. Compare **numeric, categorical, and missing/invalid** distributions using proper metrics rather than comparing averages alone.
4. Design **fixed bins/intervals** from the baseline, compute bin probabilities and **PSI**, and handle zero-frequency bins.
5. Explain **PSI, Jensen–Shannon divergence, KS statistic, and quantile shifts**, along with threshold and p-value limitations.
6. Compute the worked example with **100 valid values per period**, bin shares shifting `50/30/20 → 30/30/40`, **PSI ≈ 0.240795**, and rising missingness.
7. Write **PostgreSQL SQL** to generate data, compute histograms, quantiles, PSI, and completeness changes with proper denominators.
8. Write **Java 17** code to compute distributions and PSI per contract without hiding missing-data slices.
9. Recognize shifts driven by **cohort mix**, seasonality, sample size, stale reference windows, late arrivals, retroactive restatements, and whole-batch drift.
10. Design a **detect → verify → classify → act → re-monitor** workflow with evidence, owners, versions, and reproducibility.

## 2. What is data drift, and what is it not?

**Data drift** is a shift in the distribution of input features/attributes over time or between two datasets. If \(X\) is the monitored attribute, we compare:

\[
P_{\mathrm{base}}(X)\quad\text{vs.}\quad
P_{\mathrm{current}}(X).
\]

The *baseline* is a reference distribution chosen under an **evaluation contract**; *current* is the dataset under inspection at the current evaluation point.

For example, in the baseline, **20%** of valid orders were at least 500 thousand VND; in current, **40%** are. The **+20 percentage-point (pp)** difference is a form of order-amount distribution drift. However, it **does not by itself prove** that 20% of current orders are wrong.

### 2.1. Distinguishing commonly confused phenomena

| Phenomenon | Nature | Example | What can be concluded? |
|---|---|---|---|
| **Data drift / covariate drift** | \(P(X)\) changes | Share of high-value orders rises | Needs investigation of the difference; not enough to flag an error |
| **Concept drift** | Relationship \(P(Y\mid X)\) changes | Same shopping behavior yields different fraud probability | Requires labels and model-behavior evaluation |
| **Label/target drift** | Distribution \(P(Y)\) changes | Refund rate increases | Requires reliable labels/targets and aligned scope |
| **Schema drift** | Structure/type/encoding changes | `amount_vnd` becomes `amount_kvnd`; enum adds a new code | Primarily a contract/representation change |
| **Quality-metric drift** | Quality metrics like NULL, duplicate, freshness change | NULL rate rises from 5% to 17% | Potential completeness issue requiring verification |
| **Operational drift** | Data flow, source mix, or ingestion timing changes | A pipeline stops sending the WEB partition | Can cause false data drift due to lost source data |

A schema change can **cause** data drift if units or codes are misread. A completeness error can skew the current distribution by dropping a transaction group. Yet data drift can also be **completely valid**, such as order growth during a promotion.

In particular, **concept drift cannot be proven from the distribution of a single feature X alone**. If \(P(X)\) stays flat while \(P(Y\mid X)\) shifts, a detector watching only \(X\) may see nothing. Conversely, a change in \(P(X)\) does not automatically prove model accuracy dropped.

### 2.2. Drift vs. outliers

- **Outlier:** one or a few unusual observations relative to a group/baseline.
- **Drift:** **the overall shape or shares of the distribution** differ from the reference.

Suppose an entire source scales prices by 1,000 due to a unit bug: computing IQR inside the **current batch alone** keeps many rows inside the fences because the entire distribution shifted. Compared against the **pre-incident baseline**, the distribution shift is huge.

Conversely, a single billion-VND order can be an outlier without noticeably shifting a histogram of millions of orders.

## 3. Baseline contract: what determines conclusion quality

There is no single "right" baseline for every question. Before running any comparison, define **what the baseline represents**.

| Contract field | Lesson example | Why it is needed |
|---|---|---|
| `metric_id/rule_version` | `dq.order_amount_drift.v1` | Ensures consistent comparison rules |
| **Grain** | One unique sales order | Prevents duplication from product-line joins |
| **Attribute and unit** | `amount_kvnd`, **thousand VND** | Prevents mixing VND and thousand VND |
| **Population** | Valid orders, **WEB** channel | Prevents comparing differently defined sets |
| **Baseline window** | `[2026-11-01 00:00+07, 2026-11-11 00:00+07)` | Explicit reference bounds |
| **Current window** | `[2026-12-01 00:00+07, 2026-12-11 00:00+07)` | Explicit inspection bounds |
| **Business timezone** | `Asia/Ho_Chi_Minh` (UTC+07) | Defines business periods and day boundaries |
| **As-of** | `2026-12-11 12:00+07` | Prevents post-snapshot arrivals from leaking in |
| **Eligibility** | `amount_kvnd > 0`; NULL/invalid tracked separately | Prevents skewing valid histograms |
| **Fixed bins** | `[0,100)`, `[100,500)`, `[500,+∞)` | Both periods must use identical boundaries |
| **Method** | PSI with natural log; no smoothing when all shares > 0 | Ensures reproducible metrics |
| **Minimum sample** | `n_valid >= 30` per period **in example** | Avoids concluding from a handful of rows |
| **Accompanying KPIs** | Missing rate, sample size, median/Q3, group counts | Explains drift |
| **Status** | PROVISIONAL/FINAL/UNKNOWN, review status | Prevents premature closure when sources are incomplete |
| **Owner and action** | Data steward + WEB channel owner | Establishes accountability for verifying change |

**The minimum threshold of 30 is solely a teaching convention for this dataset**, not a universal statistical standard. Practical stability depends on bin count, rare-bin share, alert thresholds, and the cost of wrong decisions.

### 3.1. Why choosing a baseline is a business decision

A sound baseline must:

1. Share the same **transaction type**, **channel**, **currency**, and **unit** definitions.
2. Have **complete data** and a trustworthy schema version.
3. Never come from a period with known severe defects.
4. Contain enough representative samples rather than unusually low-volume days.
5. Account for **seasonality, day of week, campaigns, and billing cycles** when they affect distributions.
6. Be reconstructible via **snapshots, as-of timestamps, watermarks/manifests, and rule versions**.

Choosing a "healthy" baseline from a different population causes alerts to reflect **population mismatch** rather than an upstream anomaly.

## 4. Common baseline types

| Baseline type | Selection method | Strengths | Risks |
|---|---|---|---|
| **Fixed/approved reference** | One approved snapshot held constant across comparisons | Easy to reconcile and audit; never drifts with incidents | Can go stale after valid business changes |
| **Rolling window** | Most recent qualifying historical window | Adapts to gradual trends | Can "absorb" prolonged bugs into normal |
| **Seasonally matched** | Same weekday/hour/season last year or matching weeks | Reduces cyclical false alarms | Needs long history and seasonality definitions |
| **Segment-specific** | Separate baseline per source, channel, region, order type | Compares homogeneous populations | Small groups yield unstable baselines |
| **Versioned challenger** | New baseline run in parallel with main baseline | Validates migrations/policy shifts | Both metrics must record their version |
| **Policy/reference distribution** | Business-approved target distribution | Useful for greenfield systems | May not match actual initial behavior |

With rolling windows, do not **swap the baseline daily without versioning**: a slowly growing bug gets absorbed into "normal" after a few weeks. You can anchor on a **fixed baseline** while using rolling/seasonal baselines to explain changes.

### 4.1. Avoiding "look-ahead" and time mismatches

- **Event time** is the record's business timestamp, used to assign windows.
- **Ingestion time** is when the pipeline received the record.
- **Evaluated at** is when the comparison ran.
- **Baseline snapshot version** is the exact data image used.

Never pick the "best baseline" after looking at current and claim an independent test. Never use corrections **known tomorrow** to simulate what a report computed today, unless explicitly labeled a **retrospective restatement**.

When late arrivals are still expected, tag results **PROVISIONAL**; mark **FINAL** only once source completion criteria (manifests/checkpoints and grace periods) are satisfied.

## 5. Distribution components that must be monitored

Data drift can happen while **the mean stays unchanged**. Never compare only mean or max.

| Data type | Metrics to check | Issues surfaced |
|---|---|---|
| **Numeric** | Count, min/max, mean, median, Q1/Q3, histogram, PSI, KS, quantile changes | Center, tail, variance, and shape shifts |
| **Categorical** | Per-code shares, new/retired codes, PSI/JS divergence, entropy | Mix shifts in status, order type, source |
| **Boolean** | True/false shares, missingness | Activity-rate changes |
| **Date/time** | Hour/day/lag distributions, event vs. ingestion | Processing shift changes, lateness, missing partitions |
| **Text** | Length, language, blank rate, tokens, policy-compliant embeddings | New inputs, encoding bugs, template changes |
| **Join/reference** | Matched-key rate, orphan rate | Referential integrity drift |
| **Data quality** | NULL, invalid, duplicate, accepted/rejected, freshness | Pipeline/source defect drift |

**Store separately** at least three layers:

1. **Volume/population:** total rows and source-group shares.
2. **Quality eligibility:** missing, invalid, sentinel, parse errors.
3. **Distribution within eligible set:** bin shares and quantiles.

If NULL rates climb, computing histograms solely on **non-NULL** values hides completeness degradation. Yet putting NULLs into a numeric bin blurs **business drift** and **data quality incidents**. In this lesson, we **compute PSI over 100 valid values per period** and **measure the missing rate separately**.

## 6. Main example: two periods with 100 valid values each

A **WEB** order segment tracks `amount_kvnd` (**thousand VND**) across reference and current periods. Contract-fixed bins:

- **LOW**: \([0,100)\).
- **MID**: \([100,500)\).
- **HIGH**: \([500,+\infty)\).

Assume valid values in the example take only `75`, `250`, and `650` for easy hand calculation. This is a **synthetic dataset for learning formulas**, not a full model of real order distributions.

| Bin | Representative value used | Baseline: count | Baseline: share | Current: count | Current: share | Delta (pp) |
|---|---:|---:|---:|---:|---:|---:|
| LOW | 75 | **50** | **50%** | **30** | **30%** | **−20 pp** |
| MID | 250 | **30** | **30%** | **30** | **30%** | 0 pp |
| HIGH | 650 | **20** | **20%** | **40** | **40%** | **+20 pp** |
| **Valid total** | | **100** | **100%** | **100** | **100%** | 0 pp |

Visualized:

~~~text
                 BASELINE                          CURRENT
LOW   50%   █████████████████████████     30%   ███████████████
MID   30%   ███████████████               30%   ███████████████
HIGH  20%   ██████████                    40%   ████████████████████
~~~

In current, the HIGH share **rose from 20% to 40%**, i.e., **+20 percentage points** or **doubled in share**. It does not mean **40% of records are wrong**.

### 6.1. Additional NULLs outside the histogram

Simultaneously, the source has records missing `amount_kvnd`:

| Metric | Baseline | Current |
|---|---:|---:|
| Rows with positive/eligible amount | 100 | 100 |
| Rows with NULL amount | **5** | **20** |
| Total input | **105** | **120** |
| Missing rate | **5/105 ≈ 4.76%** | **20/120 ≈ 16.67%** |
| Missing rate delta | | **+11.90 percentage points** |

Two separate messages:

1. **The distribution of eligible amounts shifted.**
2. **Amount completeness also degraded.**

Never report PSI without NULL counts, and never coerce NULLs to 0 to artificially inflate the LOW bin. If negative or malformed amounts appear, assign them to a dedicated **`INVALID_VALUE` bucket**, never using them to fit valid sales histograms.

## 7. Computing PSI by hand over three bins

**Population Stability Index (PSI)** compares two distributions discretized over the **same bin set**. For bin \(i\):

- \(p_i\): baseline share.
- \(q_i\): current share.

\[
\boxed{\mathrm{PSI}
=\sum_{i=1}^{K}(q_i-p_i)
\ln\left(\frac{q_i}{p_i}\right)}
\]

Use the **natural logarithm \(\ln\)**. Each term is non-negative when \(p_i,q_i>0\), because \(q_i-p_i\) and \(\ln(q_i/p_i)\) share the same sign. Total PSI is **non-negative** and equals 0 when shares match.

### 7.1. Per-bin calculation

**LOW:** \(p=0.50\), \(q=0.30\).

\[
(0.30-0.50)\ln(0.30/0.50)
=(-0.20)\ln(0.6)
\approx\boxed{0.102165}.
\]

**MID:** \(p=q=0.30\).

\[
(0.30-0.30)\ln(1)=\boxed{0}.
\]

**HIGH:** \(p=0.20\), \(q=0.40\).

\[
(0.40-0.20)\ln(0.40/0.20)
=0.20\ln(2)
\approx\boxed{0.138629}.
\]

\[
\boxed{\mathrm{PSI}
=0.102165+0+0.138629
\approx0.240795}.
\]

| Bin | \(p_i\) | \(q_i\) | PSI contribution |
|---|---:|---:|---:|
| LOW | 0.500000 | 0.300000 | **0.102165** |
| MID | 0.300000 | 0.300000 | **0.000000** |
| HIGH | 0.200000 | 0.400000 | **0.138629** |
| **Total** | 1.000000 | 1.000000 | **0.240795** |

**PSI = 0.240795 does not mean "24.0795% of data drifted"**, nor is it an error probability or invalid-data rate. It is a **unitless divergence index** built from bin shares and logarithms.

### 7.2. Interpreting PSI levels

Some teams or guides use **reference benchmarks** such as:

| PSI | Suggested interpretation, not a mandatory standard |
|---|---|
| \(\mathrm{PSI}<0.1\) | No strong evidence of major shift under common convention |
| \(0.1\le\mathrm{PSI}<0.25\) | Notable; inspect context |
| \(\mathrm{PSI}\ge0.25\) | Prioritize investigation per common policy |

The **0.1 / 0.25 cutoffs are heuristics**, not statistical significance levels, with no universal guarantee across sample sizes, bin counts, or business consequences. With **PSI ≈ 0.240795**, the example sits near the 0.25 boundary; the reasonable conclusion is **a relatively clear shift warranting root-cause and impact checks**, not "definitely defective".

**Never apply the same threshold to every dataset.** A small PSI can be critical on compliance fields or small segments; a large PSI can be valid during a major sales strategy change.

## 8. Beyond PSI: how mean, median, and quantiles change

Because valid values are only 75, 250, and 650 thousand VND, we can compute these additional statistics.

### 8.1. Mean

Baseline:

\[
\mu_B
=\frac{50(75)+30(250)+20(650)}{100}
=\boxed{242.5\text{ thousand VND}}.
\]

Current:

\[
\mu_C
=\frac{30(75)+30(250)+40(650)}{100}
=\boxed{357.5\text{ thousand VND}}.
\]

A difference of **+115 thousand VND** per valid order in the simulated data. This is a shift in mean value; it **does not identify the cause by itself**.

### 8.2. Quantiles via PERCENTILE_CONT

With \(n=100\) and `PERCENTILE_CONT`:

- Q1 interpolates between positions 25 and 26.
- Median interpolates between positions 50 and 51.
- Q3 interpolates between positions 75 and 76.

| Metric | Baseline | Current | Change |
|---|---:|---:|---:|
| Q1 / P25 | 75 | 75 | 0 |
| **Median / P50** | **162.5** | **250** | **+87.5** |
| **Q3 / P75** | **250** | **650** | **+400** |
| Mean | 242.5 | 357.5 | +115 |
| HIGH share | 20% | 40% | +20 pp |

*Units for mean and quantiles: thousand VND.*

Because baseline has **50 rows equal to 75**, `PERCENTILE_CONT` median lies midway between position 50 (75) and position 51 (250), giving **162.5**. Current has 30 rows of 75 and 30 rows of 250, so both positions 50 and 51 equal 250.

**Many tied values** cause quantiles to move in discrete jumps. That is a property of the data, not an interpolation bug. A monitoring system should store **percentile method, precision, and sample_n**.

### 8.3. PSI and quantiles complement each other

- **Bin-based PSI** clearly explains shifts in shares across value regions.
- **Median/Q3** show how much the center and upper distribution moved in currency units.
- **Missing rate** shows whether observability of `amount` degraded.
- **Count/volume** detects row-count changes even when bin shares stay flat.
- **Outlier rate** tracks extreme values against a threshold; it does not replace drift.
- **Source/cohort mix** shows whether changes stem from within-group behavior or group composition.

A strong dashboard offers **multiple linked perspectives**, rather than collapsing everything into one opaque "drift score".

## 9. Choosing bins and handling zero probabilities

### 9.1. Bins must share identical boundaries across periods

For numeric data, e.g.:

\[
[0,100),\ [100,500),\ [500,+\infty).
\]

Boundaries must be **non-overlapping** and **cover the full eligible domain**. Exactly **100** goes into MID; exactly **500** goes into HIGH. Never use closed `BETWEEN` bounds that let a point match two bins.

**Bins must remain fixed within a comparison.** If baseline splits on Q1/Q2/Q3 while current **recomputes new Q1/Q2/Q3** for itself, histograms no longer compare equivalent intervals. One approach is deriving quantile bin edges **from the finalized baseline** and applying those **exact edges** to current.

If bins are too wide, within-bin drift becomes **invisible**; if too narrow, sparse bins make metrics noisy.

### 9.2. Zero bins and logarithm terms

When \(p_i=0\) or \(q_i=0\), \(\ln(q_i/p_i)\) is not finite; you cannot apply the raw PSI formula and coerce infinity to 0.

Handling rules must be predefined:

1. **Dedicated new-category alert:** if a code unseen in baseline appears, emit `NEW_CATEGORY` and its share rather than hiding it inside PSI.
2. **Count smoothing** with pseudo-count \(\alpha>0\):

\[
\widetilde p_i
=\frac{n_{B,i}+\alpha}{N_B+K\alpha},
\qquad
\widetilde q_i
=\frac{n_{C,i}+\alpha}{N_C+K\alpha}.
\]

Then use \(\widetilde p_i,\widetilde q_i\) in PSI. The **same K bins** and \(\alpha\) rule must apply to both periods.
3. **Merge rare bins** under a pre-approved policy; avoid merging post-hoc just to shrink PSI.
4. **UNKNOWN/NOT_COMPARABLE** when samples are missing, taxonomies diverged, or no valid shared bin set exists.

**Never unconditionally apply `COALESCE(p,0)` or `GREATEST(p,0.001)`** and still treat the result as a valid probability distribution: shares may no longer sum to 1, and the metric depends on an arbitrary epsilon.

### 9.3. Categoricals, new codes, and sentinels

For order statuses `NEW,PAID,SHIPPED,CANCELLED`, use a **normalized, versioned canonical code catalog**. If current sees a new code `RETURNED`:

- Distinguish a **permitted business change** from an **unmapped source code**.
- Record `new_category_count/share`.
- If an `OTHER` grouping policy exists, verify it does not mask a major new code.
- Never use alphabetical order of categories to compute "distance" between codes.
- Also monitor **schema/code-set version**; a new taxonomy can make PSI across periods incomparable directly.

## 10. Identical within-cohort distributions can still yield overall drift

Suppose there are two channels:

- WEB: every order is **100 thousand VND**, completely unchanged.
- STORE: every order is **1,000 thousand VND**, completely unchanged.

Baseline has **80% WEB, 20% STORE**; current shifts to **20% WEB, 80% STORE**.

| Component | Baseline | Current |
|---|---:|---:|
| Mean within WEB | 100 | 100 |
| Mean within STORE | 1,000 | 1,000 |
| WEB share | 80% | 20% |
| STORE share | 20% | 80% |
| **Overall mean** | \(0.8(100)+0.2(1000)=280\) | \(0.2(100)+0.8(1000)=820\) |

Overall mean **nearly tripled**, yet **neither cohort changed**. This is a **population composition shift**, not drift in conditional distributions within channels.

Therefore a system must measure:

1. **Population-mix drift:** did shares across channels/tenants/customer types shift?
2. **Within-cohort drift:** did the amount distribution **within the same channel** shift?
3. **Overall drift:** how much did the combined distribution differ?
4. **Cohort coverage:** did any group appear or disappear?

**Never lump all causes into one alert.** Channel-mix change can be a valid business shift, while unit changes inside a channel are suspect technical signals.

At the same time, never fragment cohorts into tiny groups just to make drift vanish: each group needs **`sample_n` and explainability**, plus a fallback policy when data is too sparse.

## 11. Drift measures beyond PSI

### 11.1. Jensen–Shannon divergence (JSD)

JSD compares two discrete distributions \(P,Q\) via their midpoint:

\[
M=\frac{P+Q}{2},
\qquad
JSD(P,Q)=\tfrac12 KL(P\Vert M)+\tfrac12 KL(Q\Vert M).
\]

With natural log, JSD ranges from **0 to \(\ln2\)**. With base-2 log, JSD lies in **[0,1]**. Never compare natural-log JSD against thresholds calibrated for \(\log_2\) without converting.

The example \((0.5,0.3,0.2)\) and \((0.3,0.3,0.4)\) has:

\[
JSD\approx\boxed{0.029623\text{ nats}}
\]

under natural log. Unlike PSI, JSD on a shared bin set remains finite when one bin has 0 share via \(0\ln0=0\). Still, **binning, sample size, and data semantics** must be governed.

### 11.2. Kolmogorov–Smirnov statistic (KS)

For numeric features, KS measures:

\[
D=\sup_x
\left|F_{\mathrm{base}}(x)-F_{\mathrm{current}}(x)\right|,
\]

the maximum distance between two **empirical cumulative distribution functions**. In our discrete example, right after 75:

\[
F_B(75)=0.50,\qquad F_C(75)=0.30,
\]

so **\(D=0.20\)**. Across other intervals, the gap never exceeds 0.20 here.

KS is helpful for numerics, but:

- A large KS statistic does not mean a high defect rate.
- **p-values** require suitable assumptions/test methods. This example has many **tied values**; classical continuous KS p-values can be invalid if discreteness is ignored.
- Testing thousands of attributes daily requires **multiple testing** controls.
- At huge `n`, tiny differences become statistically significant yet operationally irrelevant.
- At small `n`, tests lack power; a large p-value cannot prove "no drift".

### 11.3. Wasserstein distance / Earth Mover’s Distance

For numeric values in **matching units**, 1-Wasserstein distance measures the "work" required to move probability mass along the number line from one distribution to another. It is interpretable in **amount units**, though sensitive to outliers, scale, and tails.

Never apply Wasserstein directly to **unordered/unscaled categories** like `NEW,PAID,CANCELLED`.

### 11.4. Comparing metrics by purpose

| Metric | Best suited for | Strengths | Limitations |
|---|---|---|---|
| **PSI** | Binned numerics, aligned categoricals | Simple, decomposes per-bin contributions | Sensitive to binning, zeros, sample size |
| **JSD** | Discrete distributions on same domain | Finite and symmetric; handles zeros | Does not replace root-cause evidence |
| **KS statistic** | Ordered numerics | Computes `D` without fixed bins | p-values need assumptions; ties/serial dependence |
| **Wasserstein** | Numerics with valid units/distances | Captures magnitude of shift in units | Sensitive to scale/tails; unsuitable for categories |
| **Quantile delta** | Numerics | Easy explanation of center/tail | Can miss changes between tracked quantiles |
| **Missing/invalid-rate delta** | Data quality | Directly detects completeness/validity shifts | Does not describe valid-value shape |

**No metric replaces source investigation.** Use **PSI as a detector**, quantiles and missing rates as **supporting evidence**, segment breakdowns to locate causes, and only then judge whether a data quality issue occurred.

## 12. Sample size, uncertainty, and regression testing

Before firing alerts, guard these conditions:

- **Sample minimum:** both windows meet contract counts; never trust a histogram of 1–2 rows.
- **Bin counts:** sparse bins make PSI swing; consider merged bins, smoothing, or UNKNOWN status.
- **Dependence:** daily records from the same customer may not be independent; tests must consider cluster/serial correlation where needed.
- **Multiple testing:** monitoring 5,000 columns daily creates chance alerts if unadjusted significance cutoffs are used.
- **Practical significance:** missingness rising from 4% to 5% can matter for compliance data even when amount PSI is near 0.
- **Stability across windows:** a single-day spike differs from a three-week trend.
- **Source coverage:** if a partition drops, histograms can drift even when remaining transactions are normal.

You can use **properly designed bootstrapping** to estimate quantile/metric confidence intervals, or simulate under the baseline to calibrate false-alarm rates. Resampling must respect **independent units and source groups**; row-level bootstrapping when records repeat per customer yields overly narrow intervals.

**Set `UNKNOWN/INSUFFICIENT_SAMPLE`** when a reliable comparison is impossible, never marking PASS simply because code failed to compute an index.

## 13. PostgreSQL: building a runnable dataset

The examples below run in **one PostgreSQL session** using **TEMP TABLE**s without modifying production tables. Data is generated from **deterministic counts** without randomness so everyone gets identical results.

Each record has:

- `window_name` = `baseline` or `current`.
- `cohort` = `WEB`.
- `amount_kvnd` = 75, 250, 650, or NULL.
- `event_at` falling within the corresponding **10-day window**.
- `ingested_at` = event time + 1 hour.

~~~sql
CREATE TEMP TABLE dq_demo_drift_orders (
    event_id TEXT PRIMARY KEY,
    window_name TEXT NOT NULL
        CHECK (window_name IN ('baseline','current')),
    cohort TEXT NOT NULL,
    amount_kvnd NUMERIC(12,0),
    event_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL
);

WITH spec(window_name, bin_name, n_rows, amount_kvnd) AS (
    VALUES
      ('baseline','LOW',50,75::NUMERIC),
      ('baseline','MID',30,250::NUMERIC),
      ('baseline','HIGH',20,650::NUMERIC),
      ('baseline','MISSING',5,NULL::NUMERIC),
      ('current','LOW',30,75::NUMERIC),
      ('current','MID',30,250::NUMERIC),
      ('current','HIGH',40,650::NUMERIC),
      ('current','MISSING',20,NULL::NUMERIC)
),
expanded AS (
    SELECT
        format(
            '%s-%s-%s',
            s.window_name, s.bin_name, g.i
        ) AS event_id,
        s.window_name,
        'WEB'::TEXT AS cohort,
        s.amount_kvnd,
        (
            CASE
                WHEN s.window_name = 'baseline'
                    THEN TIMESTAMPTZ '2026-11-01 12:00+07'
                ELSE TIMESTAMPTZ '2026-12-01 12:00+07'
            END
            + ((g.i - 1) % 10) * INTERVAL '1 day'
        ) AS event_at
    FROM spec AS s
    CROSS JOIN LATERAL
        GENERATE_SERIES(1, s.n_rows) AS g(i)
)
INSERT INTO dq_demo_drift_orders
    (event_id, window_name, cohort,
     amount_kvnd, event_at, ingested_at)
SELECT
    event_id, window_name, cohort, amount_kvnd,
    event_at, event_at + INTERVAL '1 hour'
FROM expanded;

-- Fixed as-of scope for this lesson. In production,
-- obtain source confirmation of each period's completeness.
CREATE TEMP VIEW dq_demo_drift_scoped AS
SELECT *
FROM dq_demo_drift_orders
WHERE cohort = 'WEB'
  AND ingested_at <=
      TIMESTAMPTZ '2026-12-11 12:00+07'
  AND (
    (
      window_name = 'baseline'
      AND event_at >= TIMESTAMPTZ '2026-11-01 00:00+07'
      AND event_at < TIMESTAMPTZ '2026-11-11 00:00+07'
    )
    OR
    (
      window_name = 'current'
      AND event_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
      AND event_at < TIMESTAMPTZ '2026-12-11 00:00+07'
    )
  );
~~~

**Why use both event time and ingestion time?** A record must belong to the proper business period and **be present in the evaluation's as-of snapshot**. Filtering solely on `ingested_at` could misassign a late November event arriving in December to December business activity.

In practice, `window_name` should be derived from the calendar and window contract rather than blindly trusting a source-supplied label. This lesson uses the column for readability, yet the view still verifies **`event_at`** bounds for each window.

## 14. PostgreSQL: profiling before computing drift

First, check **counts, NULLs, validity conditions, and denominators**:

~~~sql
SELECT
    window_name,
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd IS NULL
    ) AS missing_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd <= 0
    ) AS invalid_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd > 0
    ) AS valid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE amount_kvnd IS NULL
        ) / NULLIF(COUNT(*),0), 2
    ) AS missing_rate_pct
FROM dq_demo_drift_scoped
GROUP BY window_name
ORDER BY window_name;
~~~

Results:

| window_name | input_rows | missing_rows | invalid_rows | valid_rows | missing_rate_pct |
|---|---:|---:|---:|---:|---:|
| baseline | **105** | **5** | 0 | **100** | **4.76** |
| current | **120** | **20** | 0 | **100** | **16.67** |

**Never divide NULL counts by valid row counts.** Current missing rate is **20/120**, not **20/100**. If a source drops records upstream of ingestion, NULL rates can stay healthy; therefore, where expected volume/manifests exist, also measure **record/partition completeness**.

### 14.1. SQL for quantiles and mean

~~~sql
WITH eligible AS (
    SELECT window_name,
           amount_kvnd::DOUBLE PRECISION AS amount
    FROM dq_demo_drift_scoped
    WHERE amount_kvnd > 0
)
SELECT
    window_name,
    COUNT(*) AS valid_n,
    ROUND(AVG(amount)::NUMERIC, 2) AS mean_kvnd,
    ROUND(
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount
        )::NUMERIC, 2
    ) AS q1_kvnd,
    ROUND(
        PERCENTILE_CONT(0.50) WITHIN GROUP (
            ORDER BY amount
        )::NUMERIC, 2
    ) AS median_kvnd,
    ROUND(
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount
        )::NUMERIC, 2
    ) AS q3_kvnd
FROM eligible
GROUP BY window_name
ORDER BY window_name;
~~~

Results:

| window_name | valid_n | mean_kvnd | q1_kvnd | median_kvnd | q3_kvnd |
|---|---:|---:|---:|---:|---:|
| baseline | **100** | **242.50** | **75.00** | **162.50** | **250.00** |
| current | **100** | **357.50** | **75.00** | **250.00** | **650.00** |

**PostgreSQL note:** `PERCENTILE_CONT` is an ordered-set aggregate requiring `WITHIN GROUP`. Casting to `DOUBLE PRECISION` works for small integers here; for real currency values near boundaries, define **precision/rounding** policies and test `NUMERIC` in storage/reporting.

These are **batch-level statistics**; they cannot identify which individual transactions are erroneous.

## 15. PostgreSQL: fixed histogram and PSI

Use the three finalized bins. Note **NULL and invalid values are excluded** from the valid-amount histogram.

~~~sql
WITH bins(bin_name, bin_order) AS (
    VALUES
        ('LOW'::TEXT, 1),
        ('MID'::TEXT, 2),
        ('HIGH'::TEXT, 3)
),
classified AS (
    SELECT
        window_name,
        CASE
            WHEN amount_kvnd < 100 THEN 'LOW'
            WHEN amount_kvnd < 500 THEN 'MID'
            ELSE 'HIGH'
        END AS bin_name
    FROM dq_demo_drift_scoped
    WHERE amount_kvnd > 0
),
counts AS (
    SELECT
        window_name, bin_name,
        COUNT(*)::NUMERIC AS n
    FROM classified
    GROUP BY window_name, bin_name
),
totals AS (
    SELECT
        window_name,
        COUNT(*)::NUMERIC AS total_n
    FROM classified
    GROUP BY window_name
),
probabilities AS (
    SELECT
        b.bin_name, b.bin_order,
        COALESCE(cb.n, 0) AS baseline_count,
        COALESCE(cc.n, 0) AS current_count,
        COALESCE(cb.n, 0)
            / NULLIF(tb.total_n, 0) AS p_base,
        COALESCE(cc.n, 0)
            / NULLIF(tc.total_n, 0) AS p_current
    FROM bins AS b
    LEFT JOIN counts AS cb
      ON cb.bin_name = b.bin_name
     AND cb.window_name = 'baseline'
    LEFT JOIN counts AS cc
      ON cc.bin_name = b.bin_name
     AND cc.window_name = 'current'
    LEFT JOIN totals AS tb
      ON tb.window_name = 'baseline'
    LEFT JOIN totals AS tc
      ON tc.window_name = 'current'
),
contributions AS (
    SELECT
        *,
        CASE
            WHEN p_base > 0 AND p_current > 0
                THEN (p_current-p_base)
                     * LN(p_current/p_base)
            ELSE NULL
        END AS psi_part
    FROM probabilities
)
SELECT
    bin_name,
    baseline_count, current_count,
    ROUND(p_base, 6) AS p_base,
    ROUND(p_current, 6) AS p_current,
    ROUND(psi_part, 6) AS psi_part,
    CASE
      WHEN COUNT(*) FILTER (
          WHERE p_base IS NULL OR p_current IS NULL
             OR p_base = 0 OR p_current = 0
      ) OVER () > 0
        THEN NULL
      ELSE ROUND(SUM(psi_part) OVER (), 6)
    END AS psi_total
FROM contributions
ORDER BY bin_order;
~~~

Results:

| bin_name | baseline_count | current_count | p_base | p_current | psi_part | psi_total |
|---|---:|---:|---:|---:|---:|---:|
| LOW | 50 | 30 | 0.500000 | 0.300000 | 0.102165 | **0.240795** |
| MID | 30 | 30 | 0.300000 | 0.300000 | 0.000000 | **0.240795** |
| HIGH | 20 | 40 | 0.200000 | 0.400000 | 0.138629 | **0.240795** |

**Why does this SQL avoid `COALESCE(psi_part,0)` for the total?** If any bin has zero share on one side, the log formula is undefined. Treating its contribution as 0 **hides drift**, especially when a new category appears. The query returns **NULL PSI** if valid totals are missing or any bin is zero; production can apply contracted **pseudo-count smoothing** and recompute.

**Why `LEFT JOIN` against the bin catalog?** So bins with zero observations in one window **do not vanish from the report**. An `INNER JOIN` between observed bins could drop the very new or disappeared categories/bins you need to see.

### 15.1. Persisting histograms as run artifacts

A result table schema can include:

~~~text
run_id
dataset_id
baseline_snapshot_id
current_snapshot_id
cohort_key
feature_name
unit
bin_version
bin_id
bin_lower_inclusive
bin_upper_exclusive
baseline_count
current_count
baseline_valid_n
current_valid_n
baseline_share
current_share
psi_contribution
psi_total
smoothing_alpha
rule_version
evaluated_at
evaluation_status
~~~

Storing only `PSI=0.2408` without **bins, counts, bounds, and versions** prevents reviewers from knowing how drift occurred and makes runs unreproducible.

## 16. Two-dimensional SQL monitoring: drift and completeness

A pipeline reporting a drift score should pair it with **change in missing rate**, sample size, and evaluation status. The SQL below computes missingness delta **in percentage points**:

~~~sql
WITH rates AS (
    SELECT
        window_name,
        COUNT(*) AS all_n,
        COUNT(*) FILTER (
            WHERE amount_kvnd IS NULL
        ) AS missing_n,
        100.0 * COUNT(*) FILTER (
            WHERE amount_kvnd IS NULL
        ) / NULLIF(COUNT(*),0) AS missing_pct
    FROM dq_demo_drift_scoped
    GROUP BY window_name
),
joined AS (
    SELECT
        b.all_n AS baseline_n,
        c.all_n AS current_n,
        b.missing_n AS baseline_missing_n,
        c.missing_n AS current_missing_n,
        b.missing_pct AS baseline_missing_pct,
        c.missing_pct AS current_missing_pct
    FROM rates AS b
    CROSS JOIN rates AS c
    WHERE b.window_name = 'baseline'
      AND c.window_name = 'current'
)
SELECT
    baseline_n, current_n,
    baseline_missing_n, current_missing_n,
    ROUND(baseline_missing_pct::NUMERIC, 2)
        AS baseline_missing_pct,
    ROUND(current_missing_pct::NUMERIC, 2)
        AS current_missing_pct,
    ROUND(
        (current_missing_pct-baseline_missing_pct)::NUMERIC,
        2
    ) AS missing_delta_pp
FROM joined;
~~~

Results:

| baseline_n | current_n | baseline_missing_n | current_missing_n | baseline_missing_pct | current_missing_pct | missing_delta_pp |
|---:|---:|---:|---:|---:|---:|---:|
| 105 | 120 | 5 | 20 | **4.76** | **16.67** | **+11.90** |

The `+11.90` difference is in **percentage points**, not "a 11.90% increase". For relative percentage growth, divide by the old rate and handle cases where the old rate is 0.

### 16.1. Assigning alert statuses without auto-labeling defects

An **illustrative-only** policy:

- Score PSI only when each period has at least **30 eligible rows** and a valid bin set.
- Record **REVIEW_DRIFT** if PSI \(\ge0.2\).
- Record **REVIEW_COMPLETENESS** if missingness rises by at least **5 percentage points**.
- If baseline, snapshot, or sample is missing → **UNKNOWN_INSUFFICIENT_EVIDENCE**.
- Without business evidence → **never assign `ACCURACY_FAIL`**.

With this dataset, **PSI≈0.240795** and **missing_delta≈+11.90pp**, so both generate **findings to investigate** under the illustrative policy. That neither proves higher HIGH values are wrong nor identifies the cause of rising missingness.

**Do not choose thresholds 0.2 / 5pp just because the lesson yielded 0.240795 and 11.90pp.** In production, thresholds must be **selected/validated against history, false-alert budgets, impact, and valid shifts**, then versioned and evaluated on holdout or future windows.

## 17. Java 17: computing distributions, quantiles, and PSI

The Java 17 example below generates the **same 225-row dataset**:

- Baseline: 50 LOW + 30 MID + 20 HIGH + 5 MISSING = 105.
- Current: 30 LOW + 30 MID + 40 HIGH + 20 MISSING = 120.

It computes **missing rate**, linearly interpolated quantiles matching `PERCENTILE_CONT` for the example's small integers, and **natural-log** PSI. If any bin has zero probability, the program refuses to guess and signals the need for smoothing or special handling.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

public final class DriftBaselineComparison {
    record Observation(String windowName, Long amountKvnd) {}

    record Profile(
        int allCount,
        int eligibleCount,
        int missingCount,
        int invalidCount,
        int[] binCounts,
        List<Long> sortedEligible
    ) {}

    static final String[] BINS = {"LOW", "MID", "HIGH"};

    static void add(
            List<Observation> observations,
            String window, Long amount, int times) {
        for (int i = 0; i < times; i++) {
            observations.add(new Observation(window, amount));
        }
    }

    static int binOf(long amountKvnd) {
        if (amountKvnd < 100) return 0;
        if (amountKvnd < 500) return 1;
        return 2;
    }

    static Profile profile(
            List<Observation> observations,
            String window) {
        int all = 0, missing = 0, invalid = 0;
        int[] counts = new int[3];
        List<Long> eligible = new ArrayList<>();

        for (Observation o : observations) {
            if (!window.equals(o.windowName())) {
                continue;
            }
            all++;
            Long amount = o.amountKvnd();
            if (amount == null) {
                missing++;
            } else if (amount <= 0) {
                invalid++;
            } else {
                counts[binOf(amount)]++;
                eligible.add(amount);
            }
        }
        Collections.sort(eligible);
        return new Profile(
            all, eligible.size(), missing, invalid,
            counts, eligible);
    }

    // PERCENTILE_CONT via 0-based linear interpolation
    // index=(n-1)*p. Sample data uses small finite integers.
    static double percentileCont(List<Long> sorted, double p) {
        if (sorted.isEmpty() || p < 0 || p > 1) {
            throw new IllegalArgumentException(
                "Insufficient data or invalid percentile");
        }
        double pos = (sorted.size()-1) * p;
        int lo = (int) Math.floor(pos);
        int hi = (int) Math.ceil(pos);
        double weight = pos - lo;
        return sorted.get(lo)
            + weight * (sorted.get(hi)-sorted.get(lo));
    }

    static void report(String name, Profile p) {
        double missingPct =
            100.0 * p.missingCount() / p.allCount();
        System.out.printf(Locale.ROOT,
            "%s total=%d valid=%d missing=%d "
            + "missing_rate=%.2f%% Q1=%.2f median=%.2f Q3=%.2f%n",
            name, p.allCount(), p.eligibleCount(),
            p.missingCount(), missingPct,
            percentileCont(p.sortedEligible(), 0.25),
            percentileCont(p.sortedEligible(), 0.50),
            percentileCont(p.sortedEligible(), 0.75));
    }

    static double psi(Profile base, Profile current) {
        if (base.eligibleCount() < 30
                || current.eligibleCount() < 30) {
            throw new IllegalStateException(
                "UNKNOWN_INSUFFICIENT_SAMPLE");
        }

        double total = 0.0;
        for (int i = 0; i < BINS.length; i++) {
            double p =
                base.binCounts()[i] / (double) base.eligibleCount();
            double q =
                current.binCounts()[i]
                / (double) current.eligibleCount();

            if (p <= 0 || q <= 0) {
                throw new IllegalStateException(
                    "ZERO_BIN: choose approved smoothing policy");
            }
            double part = (q-p) * Math.log(q/p);
            total += part;
            System.out.printf(Locale.ROOT,
                "%s base=%d/100 p=%.6f current=%d/100 "
                + "q=%.6f psi_part=%.6f%n",
                BINS[i], base.binCounts()[i], p,
                current.binCounts()[i], q, part);
        }
        return total;
    }

    public static void main(String[] args) {
        List<Observation> observations = new ArrayList<>();
        add(observations, "baseline", 75L, 50);
        add(observations, "baseline", 250L, 30);
        add(observations, "baseline", 650L, 20);
        add(observations, "baseline", null, 5);

        add(observations, "current", 75L, 30);
        add(observations, "current", 250L, 30);
        add(observations, "current", 650L, 40);
        add(observations, "current", null, 20);

        Profile baseline = profile(observations, "baseline");
        Profile current = profile(observations, "current");

        report("baseline", baseline);
        report("current", current);
        double score = psi(baseline, current);
        double deltaMissingPp =
            100.0 * current.missingCount() / current.allCount()
            - 100.0 * baseline.missingCount() / baseline.allCount();

        System.out.printf(Locale.ROOT,
            "PSI=%.6f missing_delta=%.2fpp%n",
            score, deltaMissingPp);
    }
}
~~~

Expected output:

~~~text
baseline total=105 valid=100 missing=5 missing_rate=4.76% Q1=75.00 median=162.50 Q3=250.00
current total=120 valid=100 missing=20 missing_rate=16.67% Q1=75.00 median=250.00 Q3=650.00
LOW base=50/100 p=0.500000 current=30/100 q=0.300000 psi_part=0.102165
MID base=30/100 p=0.300000 current=30/100 q=0.300000 psi_part=0.000000
HIGH base=20/100 p=0.200000 current=40/100 q=0.400000 psi_part=0.138629
PSI=0.240795 missing_delta=11.90pp
~~~

### 17.1. Limitations of the sample code

- Java uses `long` for **integer** thousand-VND amounts and `double` for quantiles/PSI; this is not monetary settlement logic. For real high-precision money data, test numeric types and rounding policies carefully.
- The program loads all data into RAM and sorts; production may need **distributed aggregation**, histogram sketches, or materialized baselines.
- `psi()` throws an exception on zero-probability bins; production should emit a **reason/status** and use versioned smoothing instead of crashing a job without output.
- Minimum sample 30, three bins, and other thresholds are an **illustrative contract**, not rules for every source.
- The Java demo runs on static data; production runs need **`event_at`, `ingested_at`, `snapshot/as-of`, `source`, `cohort`, and `baseline_version`** just like SQL.
- Java's `PERCENTILE_CONT` uses interpolation, so **never swap it directly with `PERCENTILE_DISC`** or an approximate sketch without documenting the method.
- When adding groups, create one `Profile` per **(source, cohort, feature, time window)**; never mix differing units or semantics.

## 18. Result classification and data-quality pipeline actions

A useful set of states:

| Status | Condition | Action |
|---|---|---|
| **STABLE** | Metrics within approved monitoring thresholds, sufficient evidence | Continue monitoring; does not guarantee all records are accurate |
| **REVIEW_DRIFT** | PSI/quantile/JS/KS exceeds notable threshold | Open finding by feature/cohort/window |
| **REVIEW_COMPLETENESS** | Missing, invalid, or expected-volume drift | Investigate source and eligibility |
| **NEW_CATEGORY** | New code unseen in baseline/catalog | Verify source contract, mapping, taxonomy |
| **UNKNOWN_INSUFFICIENT_SAMPLE** | Low observations or unfinalized window | Wait for data or use approved fallback baseline |
| **UNKNOWN_NOT_COMPARABLE** | Differing units, schemas, definitions, cohorts, or bin sets | Refuse direct comparison score |
| **PROVISIONAL** | Source/watermark unfinalized; late arrivals possible | Monitor and re-emit once finalized |
| **CONFIRMED_INCIDENT** | Drift proven to stem from source/pipeline error | Correction, backfill, downstream impact review |
| **ACCEPTED_BUSINESS_CHANGE** | Drift verified as valid business change | Record and review a new approved baseline |

**STABLE does not guarantee good accuracy.** A pipeline can store wrong units in both baseline and current; PSI stays near 0 while both periods are wrong. **REVIEW_DRIFT also does not guarantee an error**, since a sales campaign can legitimately alter distributions.

### 18.1. Classifying drift root causes after an alert

Check in order:

1. **Data contract:** did columns, enums, units, or timezones change?
2. **Data volume:** was a partition lost or did a source stop sending?
3. **Completeness/validity:** did NULLs, parse errors, sentinels, duplicates, or orphans change?
4. **Population composition:** did the mix of WEB/STORE, tenants, or categories shift?
5. **Business events:** campaigns, seasonality, pricing policies, store launches?
6. **Temporal issues:** late arrivals, CDC replays, retroactive corrections, mismatched as-of cutoffs?
7. **Reference truth:** reconcile against origin sources/manifests/documents to confirm real bugs.
8. **Downstream impact:** are analytics tables, BI, ML, SLAs, or financial reports affected?

Never jump straight to **capping data** or **changing baselines to silence alerts** without evidence. That hides bugs instead of improving quality.

## 19. Why drift can come from the pipeline rather than user behavior

Several scenarios:

### 19.1. Lost partition or missing source

Suppose a system has two sources WEB and STORE. An ingestion job stops receiving WEB, leaving current with STORE only. The global amount distribution shifts upward even though neither source's behavior changed.

**Check:** expected partitions/manifests, per-source counts, transactions by event time, ingestion lag. Never assume drift equals changed customer spending.

### 19.2. Currency unit change

A source switches from VND to thousand VND while the pipeline still reads the field as VND. Quantiles drop roughly **1,000x**. Using IQR **inside the current batch alone**, most rows stay inside normal fences; against the baseline, the signal is strong.

**Check:** schema versions, column names/definitions, unit contracts, scale ratios, invoice reconciliation. Fix the **unit mapping** with lineage; never blindly multiply current by 1,000 before confirming.

### 19.3. Canonical code changes unmapped

A source adds `RETURNED`; the pipeline maps it into `OTHER`. PSI on `OTHER` spikes, or old code shares shrink. Depending on the business, this may be a **valid new code** or a mapping bug.

**Check:** canonical catalog, source code-set version, unknown/unmapped counts, effective dates, approvals.

### 19.4. Late-arriving data

Current is only 70% loaded, consisting mainly of fast-settling high-value orders. The current histogram skews strongly for now. Once the rest arrive, PSI drops.

**Check:** watermarks/grace periods, manifests, partition completeness, event-vs-ingestion timestamps. Never mark `FINAL` simply because some records arrived.

### 19.5. Retroactive edits

A correction issued after an old period closed alters the baseline distribution. If the baseline is updated in place without snapshots, today's PSI run can no longer reproduce yesterday's PSI.

**Check:** bitemporal metadata, CDC logs, snapshot versions, `evaluated_at`, `valid_from/to`, `published_at`. Preserve both prior and `RESTATED` versions where needed.

## 20. Designing an explainable drift monitoring pipeline

~~~mermaid
flowchart TD
    A["Source snapshots + manifest + data contract"] --> B["Validate schema, grain, unit, time, eligibility"]
    B --> C{"Comparable baseline and current?"}
    C -- "No" --> U["UNKNOWN_NOT_COMPARABLE + owner"]
    C -- "Yes" --> D["Select finalized baseline by source/cohort/season"]
    D --> E["Profile: volume, NULL, invalid, quantiles"]
    E --> F["Shared-bin histogram + counts + PSI/JS/KS"]
    F --> G{"Sufficient sample and completeness?"}
    G -- "No" --> P["PROVISIONAL/UNKNOWN + await manifest"]
    G -- "Yes" --> H["Compare metrics against policy threshold"]
    H -- "OK" --> I["STABLE + keep monitoring"]
    H -- "Breached" --> J["REVIEW_DRIFT / REVIEW_COMPLETENESS"]
    J --> K["Reconcile source, campaigns, cohorts, CDC, lineage"]
    K --> L{"Genuine data defect?"}
    L -- "Yes" --> M["CONFIRMED_INCIDENT + correction/backfill"]
    L -- "No" --> N["ACCEPTED_BUSINESS_CHANGE + baseline review"]
    L -- "Unclear" --> O["PENDING_REVIEW + evidence request"]
    M --> Q["Versioned result, impact, downstream retest"]
    N --> Q
    O --> Q
    I --> Q
    P --> Q
    U --> Q
~~~

### 20.1. What should each evaluation run store?

| Group | Metadata to retain |
|---|---|
| **Identity** | `run_id`, `dataset_id`, `feature_name`, `cohort_key` |
| **Population** | `grain`, `source_system`, `business_key`, `channel`, `unit` |
| **Windows** | `baseline_start/end`, `current_start/end`, `business_timezone` |
| **Snapshots** | `baseline_snapshot_id`, `current_snapshot_id`, `evaluated_at` |
| **Rules** | `rule_version`, `baseline_version`, `bin_version`, `normalization_version` |
| **Method** | `metric_name`, `log_base`, `smoothing_alpha`, `percentile_method`, `min_n` |
| **Measured data** | `baseline_n`, `current_n`, `bin_counts/shares`, `NULL/invalid`, `median/Q3` |
| **Results** | `PSI`, `JSD`, `KS_D`, `missing_delta_pp`, `status`, `reason_code` |
| **Evaluation** | `owner`, `severity`, `review_status`, `evidence_ref`, `resolution_ref` |
| **Lifecycle** | `result_version`, `published_at`, `supersedes_result_id`, `backfill_ref` |

You do not need to log raw personal data just to evaluate distributions: usually **per-bin aggregates and snapshot IDs** suffice. If a very small subgroup risks exposing sensitive data, restrict access and published granularity.

### 20.2. Two-axis alerting

An alert can carry:

- **Statistical divergence:** PSI, quantile delta, cohort drift magnitude.
- **Business risk:** financial exposure, field criticality, downstream consumer count, SLA, recoverability.
- **Evidence quality:** sample count, completeness, whether snapshots are finalized.

A high PSI on a minor field does not necessarily require high severity. Conversely, a small uptick in **orphan payment records missing parent keys** may warrant blocking the pipeline.

## 21. Testing rule quality and measuring false alerts

A drift detector can **false-alarm or miss incidents**. Validate using historical outcomes and investigation labels, not formula unit tests alone.

### 21.1. Required test suite

| Scenario | Expectation |
|---|---|
| Two periods with matching distribution and sufficient samples | PSI near 0, no review needed if other checks pass |
| Sharp increase in HIGH share | PSI and HIGH contribution rise |
| Rising NULLs while valid distribution stays flat | Missing-rate alert; valid-only PSI can stay near 0 |
| Total loss of WEB source | Volume/source-mix finding; never report population unchanged |
| New category appears | NEW_CATEGORY or versioned smoothing; never drop category |
| Baseline has only a few rows | UNKNOWN_INSUFFICIENT_SAMPLE |
| Two periods have different currencies/units | UNKNOWN_NOT_COMPARABLE |
| Canonical code definition changed | Require mapping/contract version before comparing |
| Current day incomplete due to late arrivals | PROVISIONAL |
| Bin width changed between current and baseline | Block direct PSI comparison |
| Baseline replaced after restatement | Publish new result version, preserve old results |
| Channel shares shift while individual channels stay flat | Mix drift; do not infer within-cohort drift |

### 21.2. Precision and recall of drift alerts

A drift detector can have:

- **False alerts:** flags concerning drift, yet review confirms a valid difference or non-actionable fluctuation relative to the goal.
- **Missed incidents:** an upstream bug corrupts data yet the detector misses it (e.g., defects staying within the same bin, or identical errors across baseline and current).
- **Unknown:** insufficient evidence to tell whether drift is actionable.

To measure **incident alert precision/recall**, maintain an **independent labeled set**, sample **non-alerted windows** as well, and record `label_snapshot`. Never treat every window without an incident ticket as a reliable negative.

Threshold tuning must be evaluated on a **holdout window/source** under the same baseline/metric contract, never picking thresholds on test data and reporting test scores as objective validation.

## 22. Practice exercises

An operations team wants to check the `order_amount` distribution over **three fixed bins** across two windows. Units, channel, valid-order definition, and finalization match across both windows.

| Bin | Baseline count | Current count |
|---|---:|---:|
| LOW | **60** | **40** |
| MID | **30** | **40** |
| HIGH | **10** | **20** |
| **Total valid values** | **100** | **100** |

In addition to the valid rows above, baseline has **2 NULL amount rows** and current has **8 NULL amount rows**. No other invalid values exist.

**Tasks**

1. Compute shares \(p_i\) and \(q_i\) for each bin.
2. Compute each bin's **PSI contribution** and total PSI using natural \(\ln\); round to 6 decimal places.
3. State which bin contributes the most to PSI and by how many percentage points HIGH share changed.
4. Compute the missing rate for each period and the delta in **percentage points**.
5. If a rule emits `REVIEW_DRIFT` when PSI \(\ge0.15\), does this dataset trigger a finding? Can you conclude amounts are wrong?
6. If baseline had 0 rows in HIGH while current had 10 rows in HIGH, what problem occurs with the raw PSI formula?
7. Show pseudo-count smoothing with \(\alpha=0.5\) for K=3 bins and 100 eligible rows in both baseline and current.
8. If current comes mainly from STORE while baseline came mainly from WEB, can you claim the distribution inside each channel drifted?
9. If the entire current distribution jumps 1,000x due to a unit change without updating the contract, which check must fire before computing PSI?
10. If current events are still incomplete within the grace period, what status should results carry?
11. Sketch SQL computing the histogram and PSI with `LEFT JOIN` over a bin catalog.
12. List **at least eight metadata fields** required to reproduce results after the baseline is updated.
13. If the histogram stays identical while values **within each bin** shift noticeably, what additional metrics should be checked?
14. If retroactive data is added to the baseline after close, should old PSI scores be overwritten? Explain.

### 22.1. Suggested answers

**Question 1.** Shares:

| Bin | \(p_i\) baseline | \(q_i\) current | Delta |
|---|---:|---:|---:|
| LOW | 0.60 | 0.40 | −0.20 |
| MID | 0.30 | 0.40 | +0.10 |
| HIGH | 0.10 | 0.20 | +0.10 |

**Question 2.** Computed with natural log:

\[
\begin{aligned}
PSI_{LOW}
&=(-0.20)\ln(0.40/0.60)
\approx\boxed{0.081093},\\
PSI_{MID}
&=(0.10)\ln(0.40/0.30)
\approx\boxed{0.028768},\\
PSI_{HIGH}
&=(0.10)\ln(0.20/0.10)
\approx\boxed{0.069315}.
\end{aligned}
\]

Total PSI \(\approx0.081093+0.028768+0.069315=\boxed{0.179176}\).

**Question 3.** Largest contributor is **LOW** (\(\approx0.081093\)). HIGH share rose by **10 percentage points**, from 10% to 20%.

**Question 4.** Baseline has \(100+2=102\) rows, missing rate \(2/102\approx\boxed{1.96\%}\). Current has \(100+8=108\) rows, missing rate \(8/108\approx\boxed{7.41\%}\). Delta \(\approx\boxed{+5.45\text{ pp}}\).

**Question 5.** Yes, because \(\mathrm{PSI}\approx0.179176\ge0.15\). The conclusion is **REVIEW_DRIFT** under the illustrative policy, **not confirmation of a data error**. Investigate upstream sources and business context.

**Question 6.** Since \(p_{HIGH}=0\), \(\ln(q/p)\) has no finite value. A **new-bin/zero-bin** policy is required, such as alerting `NEW_CATEGORY` and/or count smoothing.

**Question 7.** With \(\alpha=0.5\), K=3, and N=100:

\[
\widetilde p_i=\frac{n_{B,i}+0.5}{101.5},
\quad
\widetilde q_i=\frac{n_{C,i}+0.5}{101.5}.
\]

Use the exact same three-bin catalog, \(\alpha\), and version. This is a metric-calculation convention, not a mutation of underlying data.

**Question 8.** No. It may purely be **population mix drift**. Compare **channel shares** and **conditional distributions within each channel**.

**Question 9.** Check the **schema/unit/currency contract** and normalize units with evidence. Two datasets in different units are **NOT_COMPARABLE** and must not have PSI computed as if they shared the same scale.

**Question 10.** **PROVISIONAL**, or UNKNOWN if sample/coverage is insufficient. Mark FINAL only after manifest/watermark and grace criteria pass.

**Question 11.** SQL approach: classify `amount` into the three fixed bins; `GROUP BY window_name, bin` to count; `LEFT JOIN` all bins with both period counts; divide by **valid count** per period; compute \((q-p)\ln(q/p)\) after sample and zero-bin checks; store counts, shares, and versions. Example:

~~~sql
WITH bins(bin_name) AS (
    VALUES ('LOW'::TEXT), ('MID'::TEXT), ('HIGH'::TEXT)
),
counts AS (
    SELECT
        window_name, bin_name,
        COUNT(*)::NUMERIC AS n
    FROM preclassified_valid_amounts
    GROUP BY window_name, bin_name
)
SELECT
    b.bin_name,
    COALESCE(cb.n,0) AS baseline_count,
    COALESCE(cc.n,0) AS current_count
FROM bins AS b
LEFT JOIN counts AS cb
  ON cb.bin_name=b.bin_name AND cb.window_name='baseline'
LEFT JOIN counts AS cc
  ON cc.bin_name=b.bin_name AND cc.window_name='current';
~~~

This **sketch** assumes `preclassified_valid_amounts` exists; full runnable SQL handling shares and PSI is in Section 15.

**Question 12.** Examples: `run_id`, `feature_name`, `source_system`, `cohort_key`, `baseline_window_start/end`, `current_window_start/end`, `baseline_snapshot_id`, `current_snapshot_id`, `evaluated_at`, `bin_version`, `rule_version`, `unit`, `baseline_n`, `current_n`, `missing_count`, `PSI`, `smoothing_alpha`, `result_version`, `evidence_ref`.

**Question 13.** Add **quantiles, mean/median, KS statistic, Wasserstein distance, or finer approved bins**, while also checking sample size and within-cohort drift.

**Question 14.** **Do not overwrite old PSI.** Retain the old baseline snapshot and result version; recompute on the new snapshot, storing `result_version`, `as_of`, correction reference, and `RESTATED` status once approved.

## 23. Implementation checklist

- [ ] Clearly define **data drift** separately from concept/target/schema/quality drift.
- [ ] Lock **grain, source, cohort, unit/currency, business timezone, and windows**.
- [ ] Govern **baseline snapshots and baseline versions**; never pick a baseline after seeing current.
- [ ] Align on **sample sufficiency criteria**, watermarks/manifests, and PROVISIONAL/FINAL states.
- [ ] Separate **input volume, NULL/invalid, and valid distribution** with distinct denominators.
- [ ] Apply **identical bin edges** and canonical code domains across both periods.
- [ ] Handle **zero-bin/new-category** cases via a versioned policy, never arbitrary zeros.
- [ ] Compute **PSI and per-bin contributions** alongside counts/shares and approved thresholds.
- [ ] Monitor **median/Q1/Q3, missing rate, and population-mix drift**.
- [ ] Account for **seasonality, cohort size, sampling uncertainty, and multiple comparisons** where appropriate.
- [ ] Build a review workflow covering **sources, contracts, units, volume, late arrivals, and business changes**.
- [ ] Persist **snapshot/as-of, rule/bin/normalizer versions, evidence, owner, and result version**.
- [ ] Maintain regression tests for **real drift, missing data, schema changes, low samples, identical cohorts, and new groups**.
- [ ] Distinguish **REVIEW_DRIFT** from **CONFIRMED_INCIDENT**; never auto-edit raw values or cap outliers.

## 24. Key Takeaways

- **Data drift** states that \(P_{\mathrm{current}}(X)\) **differs** from \(P_{\mathrm{baseline}}(X)\); it **does not automatically prove** data errors or concept drift.
- Baselines require explicit **population, time window, timezone, unit, snapshot, and version**.
- **PSI** compares shares over a shared bin set: \(\sum_i(q_i-p_i)\ln(q_i/p_i)\). It is a **unitless index**, not a percentage of defective records.
- Our worked example has **100 valid rows per period**, `LOW/MID/HIGH = 50/30/20 → 30/30/40`, yielding **PSI ≈ 0.240795**.
- **Missing rate** also shifted from **4.76% to 16.67%**; report it separately because valid-only PSI misses completeness issues.
- **Binning, new categories, zero bins, cohort mix, sample size, seasonality, and late arrivals** all affect measurements.
- Combine **PSI with quantiles, KS/JSD or suitable metrics, volume, and quality metrics** to explain changes rather than relying on a fixed cutoff.
- **Drift detection starts an investigation.** Confirming a defect requires authoritative sources, evidence, an owner, and impact assessment.
- SQL, Java, and dashboards must persist **identical bins, snapshots/as-of, and rule versions** so data remains controlled, comparable, and reproducible.

In **DATA_QUALITY**, detecting data drift against a baseline alerts operators to **distributional shifts** before they propagate into reports, alerts, models, or business decisions. By measuring the right populations, timestamps, and units, publishing counts and coverage, separating valid shifts from source defects, and preserving versioned evidence, monitoring protects **completeness, validity, accuracy, consistency, uniqueness, and timeliness** in an auditable manner.
