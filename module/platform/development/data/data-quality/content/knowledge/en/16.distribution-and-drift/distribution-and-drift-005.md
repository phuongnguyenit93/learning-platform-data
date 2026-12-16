# Comparing Distributions Across Sources, Time Periods, and Business Segments

**Chapter:** Distribution and Drift  
**Module:** `DATA_QUALITY`

A system reports that the share of `PAID` orders dropped from **60%** to **50%** after a pipeline upgrade. Is that a data error? Not necessarily. The share of `PENDING` orders may have risen due to a payment policy change; a new source system may have longer settlement latency; or part of the new period's orders may **not have synced yet**. Looking only at the aggregate ratio can also hide a defect isolated to a small, high-risk store segment.

Similarly, two sources have the same average order amount of **500,000 VND** yet completely different distributions:

~~~text
Source A: 100k, 100k, 100k, 700k, 1,500k
Source B: 500k, 500k, 500k, 500k, 500k
Both have mean = 500k.
~~~

Equal means **do not prove** two datasets share the same distribution. When analyzing data quality, you must also inspect **value-bucket shares, quantiles, tails, missing values, invalid states, and differences in population composition**.

**Distribution comparison** contrasts the shape and shares of data across **Source A vs. Source B**, **reference period vs. current period**, or **business segments** under a unified measurement definition. **Distribution drift** is a notable shift in distribution over time or context. Drift can signal schema, mapping, missingness, duplication, or clock/timezone bugs, real business events, or changing user demographics; **drift does not automatically mean data is wrong**.

This lesson belongs to `DATA_QUALITY`: beyond format checks, evaluate **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, practicing profiling, defining metrics and thresholds, investigating anomalies, managing invalid records, and monitoring pipelines with **PostgreSQL/Java**.

## Learning Objectives

After this lesson, learners will be able to:

1. Lock down **unit of observation, comparison set, source, period, business segment, snapshot, and as-of** before computing drift.
2. Distinguish **true distribution shifts**, **group composition changes**, **sampling variability**, **missing data**, **late ingestion**, and **schema/mapping changes**.
3. Compare **categorical** distributions using share tables, percentage-point deltas, **total variation (TV)**, **PSI**, and **Jensen–Shannon divergence (JS)**.
4. Compare **numeric** variables using quantiles, intervals, and fixed bins, and detect tail shifts.
5. Avoid mistaking **small-denominator ratios**, NULL columns, inactive groups, or an unfinalized source for drift conclusions.
6. Detect **Simpson’s paradox**: every subgroup improves while the aggregate rate worsens because group mix shifted.
7. Write PostgreSQL queries to build expected grids, aligned-category distributions, quantiles, PSI, new-category checks, and group-mix standardization.
8. Write Java 17+ code to compare distributions over unified buckets, handle zero buckets, and return auditable statuses.
9. Design thresholds, backtests, root-cause investigations, alerts, and idempotent reprocessing based on evidence rather than altering data by score.

## 1. Before measuring distributions: what are we comparing?

### 1.1. Three comparison axes and distinct questions

| Axis | Example | Question | Risk of misinterpretation |
| --- | --- | --- | --- |
| **Across sources** | CRM and APP both emit orders. | Do both sources observe the same population with the same fields and semantics? | Shares differ because source scopes differ, not because data is corrupt. |
| **Across periods** | Nov 01–14 vs. Nov 15–28. | Did the distribution shift over time? | Current period is incomplete, has holidays/promos, or changed business timezone. |
| **Across business segments** | Retail vs. wholesale; North vs. South. | Is the difference a valid segment trait or an anomaly? | Comparing groups of different scale/policy as if they must match. |

All three axes can be combined: compare **APP before/after deploy**, stratify by **region**, and cross-check against **POS as a control source**. That prevents a clean-looking or bad-looking aggregate from masking the true cause.

### 1.2. Data grain defines denominator meaning

| Unit | Example | Denominator for distribution |
| --- | --- | --- |
| **Physical receipt** | A message received multiple times on retry. | Delivery count; useful for ingestion errors, **not** order counts. |
| **Logical order** | One order deduplicated by business key. | Logical orders in the defined cohort. |
| **Order-state event** | A status transition event. | Status events; one order can have many. |
| **Customer** | One person per identity contract. | Confirmed logical customers; avoid false merges/splits. |
| **Inspected record** | A record actually checked by a rule. | Eligible inspected records; used for invalid rates. |
| **Active source-day** | A source expected to operate on a day. | Eligible source-days; used for pipeline reliability. |

Do not compare `order_status` by APP **physical records** against CRM **logical orders**. Specify that each order's status is taken at the **same as-of timestamp**, or explicitly switch the target to comparing **event** distributions if that is the desired grain.

### 1.3. Comparison contract

Minimum configuration:

~~~text
comparison_id        = ORDER_STATUS-APP-v1
entity_type          = ORDER
metric_field         = order_status_canonical
metric_semantics     = status of logical order as known at snapshot
tenant_id            = A
source_system        = APP
business_group       = RETAIL
reference_window     = [2026-11-01, 2026-11-15)
current_window       = [2026-11-15, 2026-11-29)
business_timezone    = Asia/Ho_Chi_Minh
source_snapshot_id   = DQ-SNAP-20261201
mapping_version      = STATUS-MAP-v2
allowed_categories   = PAID | PENDING | CANCELLED | OTHER_VALID
missing_bucket       = __MISSING__
invalid_bucket       = __INVALID__
rule_version         = DIST-COMPARE-v1
baseline_version     = BASE-202611-v1
as_of                = 2026-12-01T00:00:00+07:00
~~~

Values are **illustrative**, not default production policies. Store half-open window bounds **[start, end)** so no record is double-counted across periods. If late data arrives after `as_of`, publish a **new snapshot and evaluation result**, never silently changing the old report's denominator.

### 1.4. Six conditions for a valid comparison

1. **Same definition:** `PAID` from two sources may be semantically equivalent or differ if one records on capture and the other on settlement. Requires an approved mapping.
2. **Same entity type/grain:** logical orders to logical orders; do not mix people, transactions, and delivery attempts.
3. **Comparable cohorts:** same tenant, region, currency, product, active state, access permissions, and cohort selection rules.
4. **Same time bounds:** confirmed event/business dates and cutoffs, with late-arrival handling.
5. **Sufficient data:** reference/current periods are COMPLETE per manifest or carry distinct observation statuses; **NULL differs from 0**.
6. **Same representation:** versioned canonical categories, units, bins, missing-value logic, and precision policies.

If any critical condition fails, status should be `NOT_COMPARABLE`, `PENDING`, or `CHECK_ERROR`; **never use a drift score of 0 to represent "incomparable"**.

## 2. What is a distribution and how is it measured?

### 2.1. For categorical variables

Given group \(g\), period \(t\), and bucket \(b\), let \(n_{g,t,b}\) be the record count in bucket \(b\), and:

\[
N_{g,t}=\sum_{b\in B}n_{g,t,b}.
\]

Share:

\[
p_{g,t,b}=\frac{n_{g,t,b}}{N_{g,t}},
\qquad N_{g,t}>0.
\]

**The bucket set \(B\) must be identical** across both periods. If current introduces `REFUNDED` absent from baseline, retain the new bucket with a **confirmed 0** reference count rather than deleting it.

For data quality, make **`__MISSING__` and `__INVALID__` transparent buckets** when analyzing all records. Simultaneously, you can compute the distribution **over VALID only** to separate two questions:

- How did the **entire input distribution** change, including rising missing/invalid rows?
- How did the **distribution of valid values** change once unusable records are excluded?

Both metrics have **different denominators**; report both when risk exists. Comparing VALID alone while ignoring a new 30% INVALID spike can make charts look flat even as data quality collapses.

### 2.2. For numeric variables

Instead of only checking the mean, inspect at least:

| Metric | Reflects | Caveat |
| --- | --- | --- |
| `count_valid, missing, invalid` | Coverage and data usability. | A shrinking VALID set can make quantiles look falsely healthy. |
| Mean | Average level. | Sensitive to outliers and group-share changes. |
| Median/p50 | Central value of distribution. | Can stay unchanged while the tail shifts strongly. |
| p90/p95/p99 | Tail region, large values. | Small groups yield unstable quantiles. |
| Min/max | Observed range. | A single outlier can shift it dramatically. |
| IQR = p75 − p25 | Middle spread. | Does not capture extremes. |
| Fixed-bin histogram | Shares across predefined intervals. | Bin edges must remain identical across sources/periods. |
| Unit/precision | VND, USD, seconds/milliseconds, decimal scale. | Unit mismatch creates massive fake "drift". |

Never compare `amount_vnd` and `amount_usd` numerically as-is. Currency normalization requires an **approved unit, exchange rate/effective timestamp, precision, and rate source**. Comparing response time in seconds against milliseconds also creates thousand-fold fake shifts without normalization.

### 2.3. For rate-based metrics

Defect rate of group \(g\):

\[
r_g=\frac{\text{invalid records}_g}{\text{inspected eligible records}_g}
\quad \text{when inspected}_g>0.
\]

Comparing **group defect-rate distributions** requires preserving **numerator, denominator, sample size, rule definition, and scope**. 1 invalid out of 2 records is 50% yet does not carry the same confidence as 500 invalid out of 1,000 records.

When `inspected=0`, there is no observed rate; **never** `COALESCE(0/0,0)` to place it in "0% defects".

## 3. Concrete case: how did the order-status distribution change?

Suppose both periods are COMPLETE with 1,000 **logical orders** each for the same tenant, source, and eligible cohort.

| Status after canonical mapping | Reference count | Reference share | Current count | Current share | Delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| `PAID` | 600 | 60% | 500 | 50% | **−10 pp** |
| `PENDING` | 300 | 30% | 360 | 36% | **+6 pp** |
| `CANCELLED` | 50 | 5% | 80 | 8% | **+3 pp** |
| `__MISSING__` | 30 | 3% | 40 | 4% | **+1 pp** |
| `__INVALID__` | 20 | 2% | 20 | 2% | 0 pp |
| **Total** | **1,000** | **100%** | **1,000** | **100%** | — |

**Step 1 — check denominators:** both are 1,000 logical orders, not orders vs. retry events. Both finalized under matching `as_of` rules and comparable lag.

**Step 2 — inspect buckets:** `PAID` dropped 10 pp, `PENDING` rose 6 pp, `CANCELLED` rose 3 pp, `__MISSING__` rose 1 pp.

**Step 3 — hypothesize:** did checkout flow change, did a new source settle slower, did a schema omit status, or did customer behavior shift? Numbers alone cannot confirm the cause.

**Step 4 — break down subgroups:** split by `business_segment` and `source_system`; one new group might explain the overall shift.

**Step 5 — gather DQ evidence:** verify status reconciliation, source-to-target mappings, webhook/manifest counts, source state at the same `as_of`, and invalid records.

### 3.1. Total variation (TV): measuring share shifts

For two distributions \(p_b\) and \(q_b\) over the same buckets:

\[
\operatorname{TV}(p,q)
=\frac{1}{2}\sum_{b\in B}|p_b-q_b|,
\qquad 0\leq\operatorname{TV}\leq1.
\]

In the table above:

\[
\operatorname{TV}
=\frac{|0.60-0.50|
       +|0.30-0.36|
       +|0.05-0.08|
       +|0.03-0.04|
       +|0.02-0.02|}{2}
=0.10.
\]

TV = **0.10** is the magnitude of distributional difference (10% of probability mass shifted mathematically), **not** "10% of records are definitely defective". With 10,000 records instead of 1,000, the same TV can occur with very different statistical certainty.

### 3.2. Share changes can be business-driven rather than DQ defects

If a promotion lets customers choose "cash on delivery", a rise in `PENDING` can be legitimate. If a new API changes `PAID` to `DONE` without updating the mapping, `__INVALID__` rises—a valid defect signal. If the current day is unfinalized, many orders remain `PENDING` due to late settlement; comparing against a finalized reference is **unfair**.

**Proper conclusion:** TV and share tables **locate shifts**, while root cause and `CONFIRMED_DQ_INCIDENT` status require independent evidence.

## 4. Metrics for categorical drift

### 4.1. Percentage-point differences and ratios

For bucket \(b\):

\[
\Delta_b=q_b-p_b,\qquad
\text{percentage-point change}=100\Delta_b.
\]

A bucket rising from 2% to 4% has:

- **+2 percentage points**.
- **+100% relative change** (doubled).

Do not say "increased by 100 percentage points". Relative ratios blow up when baseline is near 0; report **raw counts, denominators, and percentage points** before interpreting.

### 4.2. Population Stability Index (PSI)

For shares \(p_b\) (reference) and \(q_b\) (current):

\[
\operatorname{PSI}(p,q)
=\sum_{b\in B}(p_b-q_b)\ln\!\left(\frac{p_b}{q_b}\right).
\]

PSI is always non-negative when all probabilities are **positive**, zero when distributions match, and rises as they diverge. Mathematically, for positive buckets, it equals the **sum of bidirectional KL divergences**. Never treat PSI as an error probability or directly as a p-value.

**Zero-bucket note:** if reference has 0 and current is positive, the logarithm divides by zero. Declare a **smoothing** policy (e.g., adding \(\alpha=0.5\) to each predefined bucket's count):

\[
\tilde p_b=\frac{n_{p,b}+\alpha}{N_p+\alpha K},
\qquad
\tilde q_b=\frac{n_{q,b}+\alpha}{N_q+\alpha K}.
\]

Here \(K\) is the fixed bucket count, including missing/invalid if defined that way. **Smoothing changes PSI values**; in small groups the effect can be huge. If \(N_p=0\) or \(N_q=0\), never output a "comparison" PSI from pseudo-counts alone: status must be `NO_OBSERVATIONS`.

Rules of thumb like PSI 0.1 or 0.25 are **not universal standards**. Thresholds and alert levels must be **calibrated per field, sample size, bin count, smoothing policy, and false-alert budget**.

### 4.3. Jensen–Shannon divergence (JS)

Let \(m_b=(p_b+q_b)/2\). Using natural log:

\[
\operatorname{JS}(p,q)
=\frac12\sum_{b\in B}p_b\ln\frac{p_b}{m_b}
 +\frac12\sum_{b\in B}q_b\ln\frac{q_b}{m_b},
\]

with convention \(0\ln(0/m)=0\). **JS is bounded above by \(\ln 2\approx0.6931\) nats**; using base-2 log, the upper bound is **1 bit**. Never compare JS values across different log bases without converting.

Unlike PSI, JS stays **finite** when one side has a zero-probability bucket. Even so, do not ignore sample size: a bucket occurring once in 3 records can still yield a large random shift.

### 4.4. Comparing the metrics

| Metric | Advantages | Limitations / caveats |
| --- | --- | --- |
| **Per-bucket delta** | Easy for business teams to interpret. | Many buckets; does not summarize the whole distribution. |
| **TV** | Simple, symmetric, in [0,1], handles zero buckets. | Ignores numeric distance between numeric bins. |
| **PSI** | Convenient for tracking fixed-bin distributions. | Sensitive to zeros/smoothing and bin counts; not an error probability. |
| **JS** | Symmetric, finite with zeros, clear upper bound. | Requires documenting log base and calibrating thresholds. |
| **Chi-square/G-test** | Statistical hypothesis test for frequency tables when conditions hold. | Large samples make tiny differences significant; low expected counts violate assumptions. |
| **Cramér’s V / effect size** | Measures association strength in contingency tables. | Depends on table dimensions and does not explain shift direction. |

**A drift score is not an error probability.** Separate **effect size**, **sampling uncertainty**, and **business severity**.

## 5. Comparing numeric distributions: quantiles and fixed bins

### 5.1. Why comparing means alone fails

Two sources both have a mean of 500,000 VND:

~~~text
A = [100000, 100000, 100000, 700000, 1500000]
B = [500000, 500000, 500000, 500000, 500000]
~~~

For A: median = **100,000**, max = **1,500,000**. For B: median = **500,000**, max = **500,000**. Comparing only the mean misses shifts in both typical values and tails.

In DQ, a shift in p99 can expose:

- Cent ↔ dong conversion bugs.
- 1,000x value scaling due to unit mismatches.
- **Join fan-out** bugs inflating totals.
- Wholesale customers entering current.
- Genuine product or pricing shifts.

Each possibility requires **reconciling sources, keys, and rules**, never altering an amount just because it is an outlier.

### 5.2. Fixing bin edges by contract

Assume `amount_vnd` has normalized currency and precision. Use fixed bins:

| Bucket | Condition |
| --- | --- |
| `B1_0_100K` | \(0\le x<100,000\) VND |
| `B2_100K_500K` | \(100,000\le x<500,000\) VND |
| `B3_500K_2M` | \(500,000\le x<2,000,000\) VND |
| `B4_2M_PLUS` | \(x\ge2,000,000\) VND |
| `__MISSING__` | Missing value per contract. |
| `__INVALID__` | Bad format, wrong unit, negative outside policy, or classified parse error. |

Adjacent intervals use **[start,end)** with no overlap. An observation of 100,000 goes into **B2**, not both B1 and B2. Never recompute bins from **each period's own quantiles** and compare bin 1 against bin 1: boundaries move and comparisons lose meaning.

### 5.3. Other numeric metrics

- **KS statistic** measures the maximum gap between two cumulative distribution functions (CDFs); useful for large numeric samples, though p-values are sensitive to sample size, ties, and assumptions. Never use KS as proof one source is wrong.
- **Wasserstein-1 / earth mover’s distance** measures divergence accounting for **value distance**, carries the metric's units, and is scale-sensitive; compare only after unit normalization.
- **Quantile shifts** (p50/p90/p99) are intuitive, though matching quantiles do not guarantee identical distributions.
- **Exposure/scale standardization** is needed before comparing counts across large and small groups. A store with 100 tx/day and a warehouse with 100,000 tx/day need not have equal counts.

**Never winsorize/clip tails silently** before checking: an extreme tail may be the defect evidence itself. If reporting both raw and capped distributions to inspect shape, state the clipped share and rule version explicitly.

## 6. Avoiding "apples-to-oranges" comparisons across sources

### 6.1. Same column name can have different meanings

| Field | Source A | Source B | Directly comparable? |
| --- | --- | --- | --- |
| `order_status` | `PAID` upon payment capture. | `SUCCESS` upon settlement. | **No**, unless event definitions and mappings align. |
| `amount` | VND in single-dong precision. | **Cents** or foreign currency. | No, not prior to unit/currency normalization. |
| `event_date` | UTC date. | `Asia/Ho_Chi_Minh` date. | No, unless business date is aligned. |
| `customer_type` | Retail/Wholesale per sales contract. | VIP/Normal per loyalty points. | No direct mapping exists. |
| `email` | Only customers with email. | All customers. | Comparing over email-only causes selection bias. |
| `country` | Residence country. | Login session IP country. | Semantically non-equivalent. |

One source having a higher `PENDING` share may simply ingest **new intraday orders**, while another exports only **settled orders**. That is a **cohort** difference rather than a status bug.

### 6.2. Cross-source comparison vs. record-level reconciliation

Separate two measurements:

1. **Distribution-level:** compare `PAID/PENDING` shares across each source's population. A broad signal able to catch mapping bugs.
2. **Record-level reconciliation:** join **corresponding order IDs** across both systems at the same `as_of`, verifying individual statuses, missing/extra records, lag, and versions.

Two sources with **identical aggregate distributions** can still be wrong on individual records: if Source A mislabels 100 `PAID` orders as `PENDING` and Source B makes the exact opposite mistake on 100 other orders, aggregate shares remain unchanged. Thus **distribution equality does not prove record-level consistency or accuracy**.

Conversely, different distributions can both be right if populations differ. When a join key exists, split into:

- **Matched cohort**: orders present in both sources, compared by status at the same as-of.
- **A-only/B-only cohorts**: completeness/coverage differences, not status drift.
- **Within matched cohort**: compare distributions and pairs to uncover mapping or lag issues.

### 6.3. Time comparisons require equivalent calendars

If reference covers 14 ordinary days while current covers 14 days of a major sale or Tet holiday, changes can reflect **seasonality/real business cycles**. Therefore:

- Compare matching days of week and closing cycles, factoring in holidays and promos.
- Lock **COMPLETE** period criteria and watermark/lag SLAs.
- Use an expected calendar to spot **sources sending zero rows**, instead of grouping only over present rows.
- Inspect traffic/product/region composition before blaming data quality for drift.
- Never "seasonally adjust" by stripping unexplained anomalies; that can hide real defects.

## 7. Simpson's paradox: aggregate worsens even as every group improves

### 7.1. Invalid-rate example across two segments

Suppose both periods have 1,000 eligible inspected records, yet the **A/B segment mix flips**.

| Period | Segment | Invalid | Inspected | Invalid rate |
| --- | --- | ---: | ---: | ---: |
| Reference | A — low defect | 81 | 900 | **9%** |
| Reference | B — high defect | 40 | 100 | **40%** |
| Current | A — low defect | 8 | 100 | **8%** |
| Current | B — high defect | 342 | 900 | **38%** |

Within each group: A improved **9% → 8%**; B improved **40% → 38%**.

Yet the overall rate:

\[
r_\text{ref}=\frac{81+40}{900+100}
=\frac{121}{1000}=12.1\%,
\]

\[
r_\text{current}=\frac{8+342}{100+900}
=\frac{350}{1000}=35.0\%.
\]

**The aggregate rate worsened** from 12.1% to 35% even though both segments improved. Why: current has **90% of records from high-defect segment B**, whereas reference had only 10% from B.

### 7.2. Standardizing to a fixed group mix

Fix weights from the **reference set**:

\[
w_A^\text{ref}=0.9,\qquad w_B^\text{ref}=0.1.
\]

Current rate **assuming the reference segment mix stayed constant**:

\[
r_\text{current, standardized}
=0.9\times0.08+0.1\times0.38
=0.11=11\%.
\]

Under a fixed mix, the rate improved from **12.1% to 11%**. Meanwhile, current's actual **35%** remains the true rate experienced in current—it simply measures something else.

**Do not pick one number and discard the rest.** Dashboards should report:

1. **Raw aggregate rate**: reflects actual defect volume/experience in current.
2. **Within-group rates**: reflects quality shifts inside each segment.
3. **Standardized rate**: isolates changes driven **within-group**, holding reference mix fixed.
4. **Group mix distribution**: reveals volume shifting from A to B.

### 7.3. Caveats when standardizing group mix

- Both periods must share **identical segment definitions**. If B changed definition, standardized rates can mislead.
- If a segment has positive reference weight yet **zero records** in current, do not assume a 0 rate; return `LOW_SUPPORT/NOT_COMPARABLE` or use a conditional model.
- Fixed weights need versioning and an approved source; never swap them silently week to week.
- Mix shifts can be real changes that still create operational impact even when within-group quality improves.
- With hundreds of segments, maintain stable hierarchies to avoid selection bias and sparse strata.

## 8. Sample size, uncertainty, and multiple groups

### 8.1. A large rate gap may simply be a small sample

| Group | Reference | Current | Observation |
| --- | --- | --- | --- |
| X — tiny | 1/2 invalid = 50% | 0/2 = 0% | 50 pp swing on just 2 records per period. |
| Y — large | 500/10,000 = 5% | 700/10,000 = 7% | 2 pp shift backed by far stronger evidence. |

Never treat both deltas as equally reliable. Use suitable confidence intervals for rates (e.g., Wilson interval), binomial/beta-binomial models, or appropriate resampling alongside **minimum support thresholds**.

In small groups, **do not smooth to hide raw numbers**: display counts, raw rates, support, pooled estimates, and uncertainty side by side; emit `LOW_SUPPORT` instead of forcing PASS/FAIL.

### 8.2. Two kinds of "insufficient data"

| Status | Meaning | Action |
| --- | --- | --- |
| `NO_OBSERVATIONS` | One or both periods genuinely have 0 records. | Cannot compute comparable PSI/TV; check operating schedule. |
| `MISSING_PERIOD` | Missing manifest / period not ingested yet. | Do not treat as 0 records; handle completeness/timeliness. |
| `PENDING` | Before deadline / period still finalizing. | Wait for SLA readiness; issue no final verdict. |
| `LOW_SUPPORT` | Data present, but sample too small per policy. | Report effect size and uncertainty; no auto-action. |
| `CHECK_ERROR` | Snapshot, query, or registry failure. | Isolate decision and investigate measurement system. |
| `NOT_COMPARABLE` | Differing semantics, currency, mapping version, or scope. | Re-normalize/redefine; emit no drift score. |
| `DRIFT_CANDIDATE` | Sufficient data; effect size exceeds calibrated threshold. | Investigate root cause and impact. |
| `IN_RANGE` | Below defined thresholds. | Continue monitoring; does not prove data is error-free. |

**An empty data space is not an all-zero distribution**; every probability distribution must sum to 1.

### 8.3. Thousands of tests produce false alarms

Comparing `100 sources × 30 days × 20 business groups × 50 fields` generates huge test counts. Tiny shifts become statistically significant in huge groups, while small groups show huge swings by chance.

Strategy:

- Enforce **minimum support** and tier severity by impact.
- Pair **effect sizes** (TV/JS/PSI, bucket deltas) with intervals/tests rather than raw p-values alone.
- Calibrate a false-alert budget and control **multiple testing** (e.g., FDR) where appropriate.
- Stratify by source, field, and operating calendar; at thousands of rows/day, a 0.1 pp shift can be statistically significant yet operationally harmless.
- Never manufacture "100% PASS" by excluding low-volume groups from the denominator; report **coverage and LOW_SUPPORT** separately.

## 9. Data model used in PostgreSQL examples

The lesson examples use a snapshot of **logical orders**, deduplicated for retries and version-resolved per as-of rules. SQL snippets are **illustrative**, not meant to run directly in production.

~~~sql
CREATE TABLE dq_order_observations (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_order_id TEXT NOT NULL,
    cohort_day DATE NOT NULL,
    business_segment TEXT NOT NULL,
    status_code TEXT,
    status_value_state TEXT NOT NULL CHECK (
        status_value_state IN ('VALID', 'MISSING', 'INVALID')
    ),
    amount_vnd NUMERIC(18, 2),
    amount_value_state TEXT NOT NULL CHECK (
        amount_value_state IN ('VALID', 'MISSING', 'INVALID')
    ),
    source_recorded_at TIMESTAMPTZ,
    PRIMARY KEY (
        snapshot_id, tenant_id, source_system, source_order_id
    )
);

CREATE TABLE dq_comparison_manifest (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_segment TEXT NOT NULL,
    window_code TEXT NOT NULL CHECK (
        window_code IN ('BASE', 'CURRENT')
    ),
    from_day DATE NOT NULL,
    to_day DATE NOT NULL,
    period_state TEXT NOT NULL CHECK (
        period_state IN (
            'COMPLETE', 'PENDING',
            'CHECK_ERROR', 'NOT_EXPECTED'
        )
    ),
    expected_active BOOLEAN NOT NULL,
    expected_orders BIGINT,
    PRIMARY KEY (
        snapshot_id, tenant_id, source_system,
        business_segment, window_code
    ),
    CONSTRAINT chk_window_bounds CHECK (from_day < to_day)
);
~~~

**Limiting schema assumptions:**

1. `source_order_id` is the **logical order ID within a source/tenant namespace**, not a physical retry. Each order appears **once per snapshot**, reflecting its state at the finalized as-of timestamp. Cross-source record matching requires reliable **canonical order mapping**; never assume IDs match across sources.
2. `cohort_day` is the business date of the **cohort-entry event** (e.g., order creation date), not automatically the `PAID` transition date. Keep definitions consistent when comparing.
3. `status_code` is normalized to the **canonical taxonomy** under the job's `mapping_version`; `VALID` applies only when present in the approved set.
4. `amount_vnd` has normalized **unit, currency, and precision**; `amount_value_state` separates missing, invalid, and verified accuracy where needed.
5. `snapshot_id` is immutable and carries `as_of` evidence. Late updates produce a new snapshot/version rather than untracked overwrites.
6. `dq_comparison_manifest` comes from the **expected source/group registry** with SLA completion states; never generate the registry from observed rows.
7. Each `business_segment` here is **mutually exclusive** under a versioned taxonomy. Multi-label segments require different weighting or comparison rules.
8. Production needs `metric_version`, `mapping_version`, `calendar_version`, `rule_version`, `source_watermark`, `ingest_manifest`, and access controls, kept compact in training DDL.

**Example windows:**

~~~text
BASE     = [2026-11-01, 2026-11-15)
CURRENT  = [2026-11-15, 2026-11-29)
snapshot = DQ-SNAP-20261201
~~~

Equal-length intervals do not automatically share seasonality. For weekly data, verify **equal numbers of Mondays/Sundays, holidays, and business events** before comparing.

## 10. SQL: checking expected windows and observed record counts

### 10.1. A registry catches completely missing sources

Suppose the registry confirms two groups expected in both periods. `LEFT JOIN` from the expected period grid, **not** from `dq_order_observations`:

~~~sql
WITH expected AS (
    SELECT *
    FROM (VALUES
        ('A', 'APP', 'RETAIL', 'BASE'),
        ('A', 'APP', 'RETAIL', 'CURRENT'),
        ('A', 'POS', 'WHOLESALE', 'BASE'),
        ('A', 'POS', 'WHOLESALE', 'CURRENT')
    ) AS e(
        tenant_id, source_system,
        business_segment, window_code
    )
)
SELECT
    e.tenant_id,
    e.source_system,
    e.business_segment,
    e.window_code,
    m.from_day,
    m.to_day,
    m.period_state,
    CASE
        WHEN m.window_code IS NULL THEN 'MISSING_MANIFEST'
        WHEN m.period_state = 'CHECK_ERROR' THEN 'CHECK_ERROR'
        WHEN m.period_state = 'PENDING' THEN 'PENDING'
        WHEN m.period_state = 'NOT_EXPECTED'
          OR m.expected_active = FALSE THEN 'NOT_EXPECTED'
        WHEN m.period_state = 'COMPLETE' THEN 'COMPLETE'
        ELSE 'CHECK_ERROR'
    END AS observation_state,
    CASE
        WHEN m.window_code IS NOT NULL
        THEN COUNT(o.source_order_id)
        ELSE NULL
    END AS observed_order_count,
    MAX(m.expected_orders) AS expected_orders
FROM expected AS e
LEFT JOIN dq_comparison_manifest AS m
  ON m.snapshot_id = 'DQ-SNAP-20261201'
 AND m.tenant_id = e.tenant_id
 AND m.source_system = e.source_system
 AND m.business_segment = e.business_segment
 AND m.window_code = e.window_code
LEFT JOIN dq_order_observations AS o
  ON o.snapshot_id = m.snapshot_id
 AND o.tenant_id = m.tenant_id
 AND o.source_system = m.source_system
 AND o.business_segment = m.business_segment
 AND o.cohort_day >= m.from_day
 AND o.cohort_day < m.to_day
GROUP BY
    e.tenant_id, e.source_system,
    e.business_segment, e.window_code,
    m.window_code, m.from_day, m.to_day,
    m.period_state, m.expected_active
ORDER BY e.source_system, e.business_segment, e.window_code;
~~~

**Meaning of 0 and NULL:**

- `MISSING_MANIFEST` ⇒ `observed_order_count=NULL`; never interpret as 0 real orders.
- `PENDING` may hold provisional counts, yet **must not be treated as a final distribution**.
- `NOT_EXPECTED` is not a missing-data error; exclude from comparison if the business calendar permits.
- `COMPLETE` with `observed_order_count=0` is a **manifest-confirmed zero**, yet still cannot form a **share distribution** because the denominator is 0.
- If a `COMPLETE` period's `expected_orders` differs from observed beyond contract limits, handle the **completeness incident** before comparing distributions.

In production, you may need to check **source manifest count, ingestion count, and distinct order IDs** separately; a single count column does not prove duplicates were removed properly.

### 10.2. Checking window overlaps and gaps

~~~sql
SELECT
    tenant_id, source_system, business_segment,
    MAX(from_day) FILTER (WHERE window_code = 'BASE')
        AS base_start,
    MAX(to_day) FILTER (WHERE window_code = 'BASE')
        AS base_end,
    MAX(from_day) FILTER (WHERE window_code = 'CURRENT')
        AS current_start,
    MAX(to_day) FILTER (WHERE window_code = 'CURRENT')
        AS current_end
FROM dq_comparison_manifest
WHERE snapshot_id = 'DQ-SNAP-20261201'
GROUP BY tenant_id, source_system, business_segment
HAVING COUNT(*) FILTER (
    WHERE window_code IN ('BASE', 'CURRENT')
) <> 2
   OR MAX(to_day) FILTER (WHERE window_code = 'BASE')
      IS DISTINCT FROM
      MAX(from_day) FILTER (WHERE window_code = 'CURRENT');
~~~

This query flags pairs that lack both periods or are non-contiguous **under this example's contiguous-window policy**. Systems using **non-contiguous historical baselines** (e.g., same week last year) require a dedicated rule rather than treating an intentional gap as an error.

## 11. SQL: categorical distribution and total variation

We compare `status_code` across both periods within `tenant × source × segment`, preserving **`__MISSING__` and `__INVALID__`**. The query does not map out-of-taxonomy statuses into `OTHER_VALID` unless already validly mapped to `OTHER_VALID`.

### 11.1. Bucket distribution query

~~~sql
WITH bucket_catalog(bucket_name) AS (
    VALUES
        ('PAID'),
        ('PENDING'),
        ('CANCELLED'),
        ('OTHER_VALID'),
        ('__MISSING__'),
        ('__INVALID__')
),
ready_scopes AS (
    SELECT
        tenant_id, source_system, business_segment
    FROM dq_comparison_manifest
    WHERE snapshot_id = 'DQ-SNAP-20261201'
      AND window_code IN ('BASE', 'CURRENT')
      AND period_state = 'COMPLETE'
      AND expected_active = TRUE
    GROUP BY tenant_id, source_system, business_segment
    HAVING COUNT(DISTINCT window_code) = 2
),
observed AS (
    SELECT
        m.tenant_id, m.source_system,
        m.business_segment, m.window_code,
        CASE
            WHEN o.status_value_state = 'MISSING'
                THEN '__MISSING__'
            WHEN o.status_value_state = 'VALID'
             AND o.status_code IN (
                 'PAID', 'PENDING', 'CANCELLED', 'OTHER_VALID'
             )
                THEN o.status_code
            ELSE '__INVALID__'
        END AS bucket_name
    FROM dq_comparison_manifest AS m
    JOIN ready_scopes AS r
      ON r.tenant_id = m.tenant_id
     AND r.source_system = m.source_system
     AND r.business_segment = m.business_segment
    JOIN dq_order_observations AS o
      ON o.snapshot_id = m.snapshot_id
     AND o.tenant_id = m.tenant_id
     AND o.source_system = m.source_system
     AND o.business_segment = m.business_segment
     AND o.cohort_day >= m.from_day
     AND o.cohort_day < m.to_day
    WHERE m.snapshot_id = 'DQ-SNAP-20261201'
      AND m.window_code IN ('BASE', 'CURRENT')
),
bucket_counts AS (
    SELECT
        tenant_id, source_system, business_segment,
        window_code, bucket_name,
        COUNT(*) AS bucket_n
    FROM observed
    GROUP BY
        tenant_id, source_system, business_segment,
        window_code, bucket_name
),
totals AS (
    SELECT
        tenant_id, source_system, business_segment,
        window_code, SUM(bucket_n) AS total_n
    FROM bucket_counts
    GROUP BY tenant_id, source_system,
             business_segment, window_code
),
aligned AS (
    SELECT
        r.tenant_id, r.source_system, r.business_segment,
        b.bucket_name,
        COALESCE(cb.bucket_n, 0) AS base_n,
        COALESCE(cc.bucket_n, 0) AS current_n,
        COALESCE(tb.total_n, 0) AS base_total,
        COALESCE(tc.total_n, 0) AS current_total
    FROM ready_scopes AS r
    CROSS JOIN bucket_catalog AS b
    LEFT JOIN bucket_counts AS cb
      ON cb.tenant_id = r.tenant_id
     AND cb.source_system = r.source_system
     AND cb.business_segment = r.business_segment
     AND cb.window_code = 'BASE'
     AND cb.bucket_name = b.bucket_name
    LEFT JOIN bucket_counts AS cc
      ON cc.tenant_id = r.tenant_id
     AND cc.source_system = r.source_system
     AND cc.business_segment = r.business_segment
     AND cc.window_code = 'CURRENT'
     AND cc.bucket_name = b.bucket_name
    LEFT JOIN totals AS tb
      ON tb.tenant_id = r.tenant_id
     AND tb.source_system = r.source_system
     AND tb.business_segment = r.business_segment
     AND tb.window_code = 'BASE'
    LEFT JOIN totals AS tc
      ON tc.tenant_id = r.tenant_id
     AND tc.source_system = r.source_system
     AND tc.business_segment = r.business_segment
     AND tc.window_code = 'CURRENT'
),
proportions AS (
    SELECT *,
        base_n::numeric / NULLIF(base_total, 0) AS p,
        current_n::numeric / NULLIF(current_total, 0) AS q
    FROM aligned
)
SELECT
    tenant_id, source_system, business_segment,
    bucket_name, base_n, base_total,
    current_n, current_total,
    ROUND(100 * p, 2) AS base_pct,
    ROUND(100 * q, 2) AS current_pct,
    ROUND(100 * (q - p), 2) AS change_pp,
    CASE
        WHEN base_total = 0 OR current_total = 0
            THEN 'NO_OBSERVATIONS'
        WHEN LEAST(base_total, current_total) < 100
            THEN 'LOW_SUPPORT'
        ELSE 'COMPARABLE'
    END AS comparison_state,
    CASE
        WHEN base_total >= 100 AND current_total >= 100
        THEN ROUND((
            SUM(ABS(p - q)) OVER (
                PARTITION BY
                    tenant_id, source_system, business_segment
            ) / 2
        )::numeric, 4)
        ELSE NULL
    END AS total_variation
FROM proportions
ORDER BY tenant_id, source_system,
         business_segment, bucket_name;
~~~

**Why does this query not create fake distributions?**

1. `ready_scopes` includes only groups where **both BASE and CURRENT are COMPLETE** in the manifest. Incomplete groups are surfaced by the **Section 10** query instead of receiving a silent 0 score.
2. `bucket_catalog` fixes the category universe. For a COMPLETE period with positive observations, an absent bucket has a **valid 0 count**.
3. If an entire period has zero records, `base_total` or `current_total` is 0; shares and TV return **NULL** with `NO_OBSERVATIONS`.
4. `100 records/period` is an **illustrative threshold** for `LOW_SUPPORT`, not a universal statistical standard. Counts/shares still display for investigation, while TV is withheld from auto-action here.
5. `SUM(ABS(p-q))/2` measures TV over the **same bucket_catalog**. Never compare a current catalog with 4 categories against a reference with 6 while silently dropping the 2 vanished ones.
6. `INVALID` can capture unmapped status codes, invalid `status_value_state`, or out-of-taxonomy values. This is a **validity/mapping drift** signal that must be reported separately.

**Limitation:** the query assumes the registry already verified scope, taxonomy version, and comparability. To emit `NOT_COMPARABLE` for groups with mismatched mapping versions, add a contract-check table before `ready_scopes` instead of applying this query to them.

### 11.2. Conditional distribution over VALID

`observed` already computes `bucket_name`. If the question is **"among valid statuses, how did the PAID share change?"**, the denominator must exclude `__MISSING__`/`__INVALID__` in a separate aggregation branch:

~~~sql
-- Illustrates the idea; run after defining the observed CTE from 11.1
SELECT
    tenant_id, source_system, business_segment,
    window_code, bucket_name,
    COUNT(*) AS valid_bucket_n,
    ROUND(
        100.0 * COUNT(*) / NULLIF(
            SUM(COUNT(*)) OVER (
                PARTITION BY tenant_id, source_system,
                             business_segment, window_code
            ), 0
        ), 2
    ) AS pct_among_valid
FROM observed
WHERE bucket_name NOT IN ('__MISSING__', '__INVALID__')
GROUP BY
    tenant_id, source_system, business_segment,
    window_code, bucket_name;
~~~

This SQL **depends on CTE `observed` from 11.1** and does not run standalone without it. Place it beside **missing_rate/invalid_rate of all records** on dashboards. If a period drops to 10% VALID records, the distribution over VALID can shift due to selection bias.

## 12. SQL: numeric quantiles and missingness rate

This query compares `amount_vnd` by group and period. Invalid or missing amounts are excluded from quantiles, yet counted in totals to expose coverage discrepancies.

~~~sql
WITH eligible_windows AS (
    SELECT
        snapshot_id, tenant_id, source_system,
        business_segment, window_code, from_day, to_day
    FROM dq_comparison_manifest
    WHERE snapshot_id = 'DQ-SNAP-20261201'
      AND period_state = 'COMPLETE'
      AND expected_active = TRUE
      AND window_code IN ('BASE', 'CURRENT')
),
observed AS (
    SELECT
        m.tenant_id, m.source_system, m.business_segment,
        m.window_code,
        CASE
            WHEN o.amount_value_state = 'VALID'
             AND o.amount_vnd IS NOT NULL
             AND o.amount_vnd >= 0
                THEN o.amount_vnd::double precision
            ELSE NULL
        END AS valid_amount,
        o.amount_value_state,
        o.amount_vnd
    FROM eligible_windows AS m
    JOIN dq_order_observations AS o
      ON o.snapshot_id = m.snapshot_id
     AND o.tenant_id = m.tenant_id
     AND o.source_system = m.source_system
     AND o.business_segment = m.business_segment
     AND o.cohort_day >= m.from_day
     AND o.cohort_day < m.to_day
)
SELECT
    tenant_id, source_system, business_segment,
    window_code,
    COUNT(*) AS all_orders,
    COUNT(valid_amount) AS valid_amount_orders,
    COUNT(*) FILTER (
        WHERE amount_value_state = 'MISSING'
    ) AS amount_missing,
    COUNT(*) FILTER (
        WHERE amount_value_state = 'INVALID'
           OR (amount_value_state = 'VALID'
               AND (amount_vnd IS NULL OR amount_vnd < 0))
    ) AS amount_invalid,
    ROUND(AVG(valid_amount)::numeric, 2) AS mean_vnd,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY valid_amount
    ) AS p50_vnd,
    PERCENTILE_CONT(0.9) WITHIN GROUP (
        ORDER BY valid_amount
    ) AS p90_vnd,
    PERCENTILE_CONT(0.99) WITHIN GROUP (
        ORDER BY valid_amount
    ) AS p99_vnd,
    MAX(valid_amount) AS max_vnd
FROM observed
GROUP BY
    tenant_id, source_system, business_segment, window_code
ORDER BY source_system, business_segment, window_code;
~~~

**Never infer "no result row = 0 VND".** If a period has zero records, the group disappears from this output; join with the **Section 10 manifest** in automated checks. At small sample sizes, p99 approaches max and is unstable; report support and apply appropriate intervals or bootstrapping.

PostgreSQL `PERCENTILE_CONT` over `double precision` is used here for analytical profiling. For financial reporting requiring exact accounting arithmetic, store/reconcile with `NUMERIC` and verify rounding rules; **quantiles do not replace source amount reconciliation**.

## 13. SQL: fixed-bin PSI with zero/support safeguards

The query below buckets `amount_vnd` into **4 fixed intervals + MISSING + INVALID**, adding pseudo-count \(\alpha=0.5\) to **every** bucket in **both periods** before computing PSI. Scores are emitted only when both periods are `COMPLETE` with at least **100 records/period** per the illustrative policy.

~~~sql
WITH bucket_catalog(bucket_name) AS (
    VALUES
        ('B1_0_100K'),
        ('B2_100K_500K'),
        ('B3_500K_2M'),
        ('B4_2M_PLUS'),
        ('__MISSING__'),
        ('__INVALID__')
),
paired_groups AS (
    SELECT tenant_id, source_system, business_segment
    FROM dq_comparison_manifest
    WHERE snapshot_id = 'DQ-SNAP-20261201'
      AND window_code IN ('BASE', 'CURRENT')
      AND period_state = 'COMPLETE'
      AND expected_active = TRUE
    GROUP BY tenant_id, source_system, business_segment
    HAVING COUNT(DISTINCT window_code) = 2
),
observed AS (
    SELECT
        m.tenant_id, m.source_system,
        m.business_segment, m.window_code,
        CASE
            WHEN o.amount_value_state = 'MISSING'
                THEN '__MISSING__'
            WHEN o.amount_value_state <> 'VALID'
              OR o.amount_vnd IS NULL
              OR o.amount_vnd < 0
                THEN '__INVALID__'
            WHEN o.amount_vnd < 100000
                THEN 'B1_0_100K'
            WHEN o.amount_vnd < 500000
                THEN 'B2_100K_500K'
            WHEN o.amount_vnd < 2000000
                THEN 'B3_500K_2M'
            ELSE 'B4_2M_PLUS'
        END AS bucket_name
    FROM dq_comparison_manifest AS m
    JOIN paired_groups AS g
      ON g.tenant_id = m.tenant_id
     AND g.source_system = m.source_system
     AND g.business_segment = m.business_segment
    JOIN dq_order_observations AS o
      ON o.snapshot_id = m.snapshot_id
     AND o.tenant_id = m.tenant_id
     AND o.source_system = m.source_system
     AND o.business_segment = m.business_segment
     AND o.cohort_day >= m.from_day
     AND o.cohort_day < m.to_day
    WHERE m.snapshot_id = 'DQ-SNAP-20261201'
      AND m.window_code IN ('BASE', 'CURRENT')
),
counts AS (
    SELECT
        tenant_id, source_system, business_segment,
        window_code, bucket_name, COUNT(*) AS bucket_n
    FROM observed
    GROUP BY
        tenant_id, source_system, business_segment,
        window_code, bucket_name
),
totals AS (
    SELECT
        tenant_id, source_system, business_segment,
        window_code, SUM(bucket_n) AS total_n
    FROM counts
    GROUP BY tenant_id, source_system,
             business_segment, window_code
),
aligned AS (
    SELECT
        g.tenant_id, g.source_system, g.business_segment,
        b.bucket_name,
        COALESCE(cb.bucket_n, 0)::numeric AS nb,
        COALESCE(cc.bucket_n, 0)::numeric AS nc,
        COALESCE(tb.total_n, 0)::numeric AS base_total,
        COALESCE(tc.total_n, 0)::numeric AS current_total
    FROM paired_groups AS g
    CROSS JOIN bucket_catalog AS b
    LEFT JOIN counts AS cb
      ON cb.tenant_id = g.tenant_id
     AND cb.source_system = g.source_system
     AND cb.business_segment = g.business_segment
     AND cb.window_code = 'BASE'
     AND cb.bucket_name = b.bucket_name
    LEFT JOIN counts AS cc
      ON cc.tenant_id = g.tenant_id
     AND cc.source_system = g.source_system
     AND cc.business_segment = g.business_segment
     AND cc.window_code = 'CURRENT'
     AND cc.bucket_name = b.bucket_name
    LEFT JOIN totals AS tb
      ON tb.tenant_id = g.tenant_id
     AND tb.source_system = g.source_system
     AND tb.business_segment = g.business_segment
     AND tb.window_code = 'BASE'
    LEFT JOIN totals AS tc
      ON tc.tenant_id = g.tenant_id
     AND tc.source_system = g.source_system
     AND tc.business_segment = g.business_segment
     AND tc.window_code = 'CURRENT'
),
smooth AS (
    SELECT
        *,
        (nb + 0.5) / (base_total + 0.5 * 6) AS p,
        (nc + 0.5) / (current_total + 0.5 * 6) AS q
    FROM aligned
)
SELECT
    tenant_id, source_system, business_segment,
    MAX(base_total) AS reference_n,
    MAX(current_total) AS current_n,
    CASE
        WHEN MAX(base_total) = 0 OR MAX(current_total) = 0
            THEN 'NO_OBSERVATIONS'
        WHEN LEAST(MAX(base_total), MAX(current_total)) < 100
            THEN 'LOW_SUPPORT'
        ELSE 'COMPARABLE'
    END AS comparison_state,
    CASE
        WHEN LEAST(MAX(base_total), MAX(current_total)) >= 100
        THEN ROUND(
            SUM((p - q) * LN(p / q)),
            5
        )
        ELSE NULL
    END AS psi_smoothed
FROM smooth
GROUP BY tenant_id, source_system, business_segment
ORDER BY tenant_id, source_system, business_segment;
~~~

**Key points to understand:**

1. `0.5 × 6` is the total pseudo-count for **6 fixed buckets**. When adding or removing valid buckets, update both the catalog and the smoothing policy/version; production can compute \(K\) dynamically from the catalog instead of hardcoding.
2. Pseudo-counts ensure \(p_b,q_b>0\) so `LN(p/q)` is defined, **but do not fabricate real evidence**. A group with zero records remains `NO_OBSERVATIONS`.
3. `LOW_SUPPORT` does not settle drift automatically. If a tiny source is a sensitive identity system, **absolute rules** can still fail on a single record; never use LOW_SUPPORT to hide severe violations.
4. `psi_smoothed` is computed on the **distribution including missing/invalid**. To inspect **valid-only drift**, create a separate version with its own denominator and report missing-rate alongside it.
5. A sharp rise in one bucket does not prove a defect. Verify **currency conversion, cohort, unit, and business date**, and reconcile against the source where possible.
6. Do not compare PSI across deployments that altered **bin edges**, `alpha`, or source mappings without noting the version; scores may not be comparable.

## 14. SQL: separating within-group shifts from group-mix shifts

### 14.1. Hand calculation and SQL for Simpson's paradox

Using the Section 7 table, PostgreSQL can report **raw rates, weights, and standardized current rate** in a small, self-contained dataset:

~~~sql
WITH counts(period_name, segment, invalid_n, inspected_n) AS (
    VALUES
        ('BASE',    'A',  81::numeric, 900::numeric),
        ('BASE',    'B',  40::numeric, 100::numeric),
        ('CURRENT', 'A',   8::numeric, 100::numeric),
        ('CURRENT', 'B', 342::numeric, 900::numeric)
),
rates AS (
    SELECT
        period_name, segment,
        invalid_n, inspected_n,
        invalid_n / NULLIF(inspected_n, 0) AS invalid_rate
    FROM counts
),
reference_weights AS (
    SELECT
        segment,
        inspected_n / NULLIF(
            SUM(inspected_n) OVER (), 0
        ) AS reference_weight
    FROM rates
    WHERE period_name = 'BASE'
),
standardized AS (
    SELECT
        SUM(w.reference_weight * c.invalid_rate)
            AS current_rate_at_reference_mix
    FROM reference_weights AS w
    JOIN rates AS c
      ON c.segment = w.segment
     AND c.period_name = 'CURRENT'
),
overall AS (
    SELECT
        period_name,
        SUM(invalid_n) / NULLIF(SUM(inspected_n), 0)
            AS observed_invalid_rate
    FROM counts
    GROUP BY period_name
)
SELECT
    o.period_name,
    ROUND(100 * o.observed_invalid_rate, 2)
        AS observed_invalid_rate_pct,
    CASE
        WHEN o.period_name = 'CURRENT'
        THEN ROUND(
            100 * s.current_rate_at_reference_mix, 2
        )
        ELSE NULL
    END AS standardized_current_pct
FROM overall AS o
CROSS JOIN standardized AS s
ORDER BY o.period_name;
~~~

BASE: **12.10%**. CURRENT: **35.00%** actual, yet **11.00%** at reference mix. The reversal signals a **mix shift** worth inspecting.

**Production limitation:** segments must be verified **present with sufficient exposure in both periods**. The `JOIN` in CTE `standardized` can silently drop a segment absent from current, making weights sum to less than 1; production systems must report **NOT_COMPARABLE** or apply an approved estimation method, rather than using the result when a group vanishes.

### 14.2. Group composition must be reported alongside

From Section 7 data:

| Segment | Reference share | Current share | Delta |
| --- | ---: | ---: | ---: |
| A | 90% | 10% | −80 pp |
| B | 10% | 90% | +80 pp |

TV of the **segment** distribution = 0.8—a massive composition shift. A new source may have added wholesale orders, or segment mapping changed. If `business_segment` derivation changed, this may be **schema/mapping drift** rather than a real mix shift.

**Stratification is only valid when group definitions are stable.** If A/B were redefined between periods, remap per contract before claiming "within-group quality improved".

## 15. Java 17+: computing TV and JS with controlled statuses

The snippet below takes two `category → count` maps **over the same business universe**, already normalized upstream. The code:

- Takes the **union of categories** across both sides so new categories are retained.
- Separates **NO_OBSERVATIONS** and **LOW_SUPPORT** from a well-supported comparison.
- Computes **TV** and **JS in natural log (nats)** without `log(0)` errors.
- Does not treat effect size as an error probability; `DRIFT_CANDIDATE` requires subsequent rules and source inspection.

~~~java
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

enum DistributionState {
    NO_OBSERVATIONS,
    LOW_SUPPORT,
    DRIFT_CANDIDATE,
    IN_RANGE
}

record DistributionComparison(
        DistributionState state,
        long baseCount,
        long currentCount,
        int categories,
        Double totalVariation,
        Double jsDivergenceNats,
        String reasonCode) {}

final class CategoricalDrift {
    // Demo policy, not a universal DATA_QUALITY threshold.
    private static final long MIN_N = 100;
    private static final double TV_ALERT = 0.15;

    static DistributionComparison compare(
            Map<String, Long> base,
            Map<String, Long> current) {
        if (base == null || current == null) {
            throw new IllegalArgumentException(
                    "Both distributions must be provided");
        }

        Set<String> categories = new HashSet<>();
        categories.addAll(base.keySet());
        categories.addAll(current.keySet());
        // Upstream must include __MISSING__ and __INVALID__ with
        // actual counts under the versioned taxonomy.
        if (categories.isEmpty()) {
            return new DistributionComparison(
                    DistributionState.NO_OBSERVATIONS,
                    0, 0, 0, null, null, "EMPTY_CATEGORY_UNIVERSE");
        }
        for (String category : categories) {
            if (category == null || category.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing category label");
            }
        }

        long nb = total(base);
        long nc = total(current);
        if (nb == 0 || nc == 0) {
            return new DistributionComparison(
                    DistributionState.NO_OBSERVATIONS,
                    nb, nc, categories.size(),
                    null, null, "ZERO_TOTAL");
        }

        double absoluteDifferences = 0.0;
        double js = 0.0;
        for (String bucket : categories) {
            double p = base.getOrDefault(bucket, 0L)
                    / (double) nb;
            double q = current.getOrDefault(bucket, 0L)
                    / (double) nc;
            double midpoint = (p + q) / 2.0;

            absoluteDifferences += Math.abs(p - q);
            // Convention: 0 * log(0 / m) = 0.
            if (p > 0.0) {
                js += 0.5 * p * Math.log(p / midpoint);
            }
            if (q > 0.0) {
                js += 0.5 * q * Math.log(q / midpoint);
            }
        }
        double tv = absoluteDifferences / 2.0;
        // Tiny floating-point errors can yield negative JS ~ -1e-17.
        js = Math.max(0.0, js);

        if (Math.min(nb, nc) < MIN_N) {
            return new DistributionComparison(
                    DistributionState.LOW_SUPPORT,
                    nb, nc, categories.size(),
                    tv, js, "UNDER_MIN_N_FOR_AUTO_ALERT");
        }
        boolean flag = tv >= TV_ALERT;
        return new DistributionComparison(
                flag
                    ? DistributionState.DRIFT_CANDIDATE
                    : DistributionState.IN_RANGE,
                nb, nc, categories.size(),
                tv, js,
                flag
                    ? "TV_EXCEEDS_CALIBRATED_EXAMPLE_THRESHOLD"
                    : "TV_WITHIN_EXAMPLE_THRESHOLD");
    }

    private static long total(Map<String, Long> counts) {
        long n = 0L;
        for (Map.Entry<String, Long> entry : counts.entrySet()) {
            Long c = entry.getValue();
            if (entry.getKey() == null
                    || entry.getKey().isBlank()
                    || c == null || c < 0) {
                throw new IllegalArgumentException(
                        "Invalid category or negative/missing count");
            }
            n = Math.addExact(n, c);
        }
        return n;
    }
}
~~~

### 15.1. Calling with the Section 3 status table

~~~java
import java.util.Map;

Map<String, Long> reference = Map.of(
        "PAID", 600L,
        "PENDING", 300L,
        "CANCELLED", 50L,
        "__MISSING__", 30L,
        "__INVALID__", 20L);

Map<String, Long> current = Map.of(
        "PAID", 500L,
        "PENDING", 360L,
        "CANCELLED", 80L,
        "__MISSING__", 40L,
        "__INVALID__", 20L);

DistributionComparison r =
        CategoricalDrift.compare(reference, current);

// r.baseCount() = 1000
// r.currentCount() = 1000
// r.totalVariation() ~ 0.10
// r.jsDivergenceNats() finite, >= 0
// r.state() = IN_RANGE because example TV_ALERT is 0.15
~~~

**Note:** `IN_RANGE` here means only "TV did not exceed the **0.15 threshold chosen in this example**". Rising missing values or a violated hard DQ constraint can still trigger **separate incidents**, even when overall TV stays below threshold.

### 15.2. What Java must not infer on its own

1. The function knows nothing about **manifest COMPLETE**, snapshots, business timezones, source mappings, or identity grain. The integration layer must **block** comparisons when those preconditions fail.
2. It allows a category with count 0 on one side, but if an entire source is **missing** and the pipeline passes `Map.of()` as if it were COMPLETE, `NO_OBSERVATIONS` **does not substitute for `MISSING_MANIFEST`/`CHECK_ERROR`**.
3. `TV_ALERT=0.15` and `MIN_N=100` are illustrative; production requires versioned policies and backtest results.
4. TV and JS operate on the **passed category set**. If upstream drops `__INVALID__` or switches `PAID` to `SUCCESS` unmapped, both measurements become semantically wrong.
5. With huge category cardinality, memory and compute grow with distinct count; consider an approved taxonomy/`OTHER_VALID` and report new-category counts rather than silently cramming everything into OTHER.
6. Never interpret "JS = 0.02" as "2% defective transactions"; JS measures distributional divergence.
7. If **PSI** is needed, apply an explicit smoothing policy and positive-support check as in Section 13; never call `Math.log(p/q)` blindly when a side has zero.

## 16. New categories, high cardinality, and schema drift

### 16.1. New values can be valid changes or mapping bugs

Suppose a source begins sending `REFUNDED`:

- If the new contract approves `REFUNDED`, add the category to the taxonomy/canonical mapping, **re-compare against reference over the same universe**, and version it.
- If the source silently changes `CANCELLED` to `REFUND` without updating the contract, classify it as `UNKNOWN_CODE/INVALID`; never force it into `OTHER_VALID` to lower error counts.
- If APP and POS both contain `OTHER_VALID` holding different codes, "matching" distributions may reflect **over-aggregation**. Monitor **raw code** distributions in an authorized store.

### 16.2. Checking unexpected codes with SQL

~~~sql
SELECT
    tenant_id, source_system, business_segment,
    status_code,
    COUNT(*) AS unexpected_count
FROM dq_order_observations
WHERE snapshot_id = 'DQ-SNAP-20261201'
  AND cohort_day >= DATE '2026-11-15'
  AND cohort_day < DATE '2026-11-29'
  AND status_value_state = 'VALID'
  AND (
      status_code IS NULL
      OR status_code NOT IN (
          'PAID', 'PENDING', 'CANCELLED', 'OTHER_VALID'
      )
  )
GROUP BY tenant_id, source_system,
         business_segment, status_code
ORDER BY unexpected_count DESC;
~~~

This query checks **inconsistency between the `VALID` flag and the approved taxonomy**, without automatically assuming a new raw code is wrong. Unmapped codes should move to `INVALID/UNKNOWN_CODE` with evidence, updating the data contract if legitimate.

### 16.3. Very high-cardinality fields

User IDs, product SKUs, addresses, URLs, and session IDs can have millions of values:

- Per-ID PSI is rarely **meaningful or stable**: many sparse buckets and natural new values.
- Separate **new/unseen value rates, uniqueness, churn, and entropy/cardinality** from business-meaningful feature distributions.
- For products, compare over a versioned **category hierarchy**, then drill down into fluctuating SKUs.
- Never display PII text on drift dashboards; use approved buckets/aggregates and small-cell suppression where needed.
- If using embeddings or hashing to monitor distributions, ensure authorization and understand information loss / re-identification risks.

## 17. Drift detection and investigation workflow

### 17.1. End-to-end flow

~~~mermaid
flowchart TD
    A[Lock field, grain, group, window, and snapshot/as-of] --> B[Source registry, business calendar, mapping contract]
    B --> C{Both periods COMPLETE and same semantics?}
    C -->|No| D[MISSING/PENDING/NOT_COMPARABLE/CHECK_ERROR]
    C -->|Yes| E[Profile NULL, INVALID, duplicate, numerator/denominator]
    E --> F[Normalize units, taxonomy, time, and fixed bins]
    F --> G{Sufficient observations and policy support?}
    G -->|No| H[LOW_SUPPORT / NO_OBSERVATIONS]
    G -->|Yes| I[Compare bucket shares, quantiles, TV/JS/PSI]
    I --> J[Analyze by source, period, business segment]
    J --> K[Check mix shift, Simpson, calendar, late data]
    K --> L{Exceeds threshold and carries risk?}
    L -->|No| M[IN_RANGE + monitor slow drift]
    L -->|Yes| N[DRIFT_CANDIDATE + per-bucket evidence]
    N --> O[Record-level reconciliation, source, deploy, manifest]
    O --> P{DATA_QUALITY defect confirmed?}
    P -->|No or unclear| Q[Business change / HUMAN_REVIEW]
    P -->|Yes| R[CONFIRMED_DQ_INCIDENT]
    R --> S[Quarantine per policy, fix source, idempotent backfill]
    S --> T[Reconcile before/after, store version and audit]
    Q --> T
    D --> T
    H --> T
~~~

### 17.2. Decision states

| `comparison_state` | Meaning | Action |
| --- | --- | --- |
| `MISSING_MANIFEST` | Expected source/group/period lacks a status record. | Check registry/heartbeat; never assign 0. |
| `PENDING` | Period has not reached deadline or is awaiting watermark. | Do not compare against finalized baseline. |
| `NOT_EXPECTED` | Source is not scheduled to emit per approved calendar. | Exclude from period completeness alerts. |
| `NOT_COMPARABLE` | Differing field semantics, unit, mapping/scope. | Fix contract or pick valid cohort. |
| `NO_OBSERVATIONS` | Period is COMPLETE with genuinely 0 observations. | Check operations; no probability distribution exists. |
| `LOW_SUPPORT` | Data exists, but sample is too small for auto-judgment. | Report sample size and uncertainty; roll up to parent if appropriate. |
| `DRIFT_CANDIDATE` | Effect size exceeds calibrated threshold. | Investigate source, calendar, mix shift, and record reconciliation. |
| `IN_RANGE` | Below threshold in current scope. | Keep monitoring; does not prove data is error-free. |
| `CONFIRMED_DQ_INCIDENT` | System/reconciliation evidence confirms a defect. | Fix source, quarantine/backfill per workflow. |
| `CHECK_ERROR` | Error reading snapshot, registry, query, or model. | Controlled retry; keep status unverified. |

### 17.3. Practical investigation order

1. **Verify comparability:** same metric definition, source/schema version, timezone, mapping, currency, grain, special days.
2. **Check completeness and timeliness:** manifest complete? current period finalized? late events or replica lag?
3. **Inspect which buckets shifted:** percentage-point deltas, raw counts, missing/invalid/new categories.
4. **Separate subgroups and mix shifts:** did the shift happen inside segments or only from changing segment weights?
5. **Reconcile source and records:** mapping status, join fan-outs, raw duplicates, source-to-target mismatches, authoritative external totals.
6. **Check business changes:** promos, checkout flow changes, new stores/sources, segmentation policy changes.
7. **Assess impact:** KPIs, financial reports, customer-facing errors, downstream models, SLAs, data access.
8. **Classify outcome:** valid change, insufficient evidence, confirmed DQ defect, or measurement failure `CHECK_ERROR`.
9. **Fix and verify:** update contract/ETL, replay idempotently, and compare **the same snapshot/rules** before and after where possible.
10. **Capture lessons learned:** add regression cases, per-source thresholds, and earlier detection.

## 18. Monitoring and safe deployment

### 18.1. Which metrics belong on dashboards?

| Metric | Definition/denominator | Purpose |
| --- | --- | --- |
| `expected_comparison_count` | Expected source × field × group × period pairs per registry. | Ensures absent groups do not vanish. |
| `comparable_pct` | Valid pairs / expected pairs. | Reveals actual detector coverage. |
| `missing_manifest_count` | Expected source periods lacking a manifest. | Alerts on completely missing sources. |
| `low_support_pct` | Low-support comparisons / comparisons with data. | Explains absent drift scores due to small volume. |
| `valid_coverage_pct` | Records with valid field / in-scope records. | Surfaces missing/invalid rows before analysis. |
| `new_category_count` | New canonical buckets/codes per taxonomy version. | Schema drift or genuine new group. |
| `tv / js / psi` | Effect size by field/source/segment and rule version. | Tracks shift magnitude. |
| `max_bucket_change_pp` | Largest pp delta in the same bin universe. | Explains driver by category. |
| `p50/p90/p99_shift` | Quantile delta under matching unit/precision. | Detects range/tail shifts. |
| `group_mix_tv` | TV on `business_segment` distribution. | Separates mix shift from within-group drift. |
| `standardized_rate_delta` | Rate delta holding group weights fixed. | Identifies Simpson's paradox. |
| `confirmed_incident_rate` | Confirmed incidents / labeled investigated alerts. | Evaluates alert quality. |
| `unreviewed_alert_age` | Age of unhandled alerts. | Controls backlog. |
| `recompute_lag_p95` | p95 time from correction to updated metric. | Measures control timeliness. |

**Zero denominator returns NULL/NOT_APPLICABLE**, never an unfounded 0% or 100%. Show **raw counts** alongside ratios, especially for low-volume groups and critical alerts.

### 18.2. Drift can touch all six quality dimensions

| Dimension | Evidence from distribution comparison | Limitation to remember |
| --- | --- | --- |
| **Completeness** | Missing whole source-day, rising missing rate, abnormal cohort drop. | Received data alone misses records that never arrived; requires expected registry. |
| **Validity** | Rising `__INVALID__`, new enums/codes, out-of-domain values. | Confirm whether new domain/contract was approved. |
| **Accuracy** | Numeric scale jumps ×100, amount distribution diverges from source. | Drift score does not prove which values are wrong; reconcile against authoritative source. |
| **Consistency** | Two systems on same cohort have different status distributions. | Could still be scope/lag differences; requires record-level reconciliation. |
| **Uniqueness** | Counts/shares swell from retries/replay, ID/duplicate distribution shifts. | Requires business keys and grain, not histograms alone. |
| **Timeliness** | Current incomplete due to unclosed batch, lag distribution shifts. | Never evaluate unarrived data as 0 values. |

### 18.3. Baselines and versioning

Store for every run result:

~~~text
comparison_run_id
comparison_id / tenant / source / business_group
reference_window / current_window
business_timezone / calendar_version
snapshot_id / as_of / source_watermark
entity_grain / mapping_version / metric_version
fixed_bin_schema_version / smoothing_alpha
rule_version / threshold_version / minimum_support
reference_n / current_n / missing_n / invalid_n
bucket_counts / quantiles / effect_sizes
comparison_state / reason_codes / evidence_refs
reviewer / adjudicated_at / remediation_status
~~~

**Never compare PSI scores across two runs if bin schemas/smoothing changed without translation.** Never train a baseline from a current period suspected of defects and then use it to declare current normal.

### 18.4. Choosing thresholds by backtesting rather than guessing

On a historical dataset with business labels:

- Lock **proper as-of periods**, never using future backfills as baselines.
- Sample **periods the detector did not flag as well**, to measure false negatives.
- Split chronologically and by source/group, preventing future leakage.
- Calibrate thresholds by **field, sample size, category count, risk tier**, and false-alert budget.
- Report **incident-level precision/recall** and detection time, distinct from TV/JS/PSI descriptive scores.
- Re-evaluate after source schema updates, taxonomy changes, currency conversions, or calendar changes.
- For small-sample groups, consider parent-level pooling or `LOW_SUPPORT` instead of forcing one universal threshold.

## 19. Common mistakes

| Mistake | Why it is wrong | How to avoid |
| --- | --- | --- |
| Comparing order totals of retry-heavy source vs. deduped source. | Mismatched grain, inflated order counts. | Lock logical event key and count raw receipts separately. |
| Comparing statuses with identical names but different semantics. | `PAID` at capture differs from `SETTLED`. | Semantic mapping contract and as-of alignment. |
| Comparing distributions on VALID records only. | Misses drift driven by rising NULL/INVALID. | Report all-record and conditional-valid separately. |
| Using `COALESCE(missing, 0)` for a missing-data day. | Creates false distributions and wrong alerts. | Expected registry/manifest and `MISSING_PERIOD`. |
| Comparing unfinalized current against COMPLETE prior period. | Late arrivals create fake `PENDING`. | Enforce watermarks/SLAs before comparing. |
| Using per-period quantile bins. | Edges move; buckets no longer correspond. | Versioned fixed bins. |
| Dropping single-sided buckets. | Hides new or disappeared categories. | Union category universe; count confirmed zeros. |
| Computing PSI with zero buckets unhandled. | Log 0 yields infinity/NaN. | Versioned smoothing plus new-bucket detection. |
| Generating PSI from pseudo-counts when a period has zero rows. | Builds a distribution purely from priors. | Return `NO_OBSERVATIONS` before computing. |
| Calling PSI/JS an "error probability". | They measure distribution divergence. | Separate effect size, uncertainty, and incident evidence. |
| Applying a 0.1 PSI threshold to every field. | Sensitive to support, bins, and field semantics. | Calibrate thresholds per context. |
| Comparing means while ignoring quantiles. | Identical means can differ in median and tails. | Profile p50/p90/p99, bins, and raw validity. |
| Switching USD↔VND or cent↔dong without recording units. | Creates massive fake numeric drift. | Canonical units/currency and rule versions. |
| Treating matching source histograms as record-level consistency. | Many records can be wrong while totals match. | Key-based reconciliation over the same cohort. |
| Ignoring changing group weights. | Simpson's paradox: aggregate worsens as groups improve. | Compare within-group, mix, and standardized rates. |
| Standardizing mix when current completely lacks a segment. | Weights no longer sum to 1; biased estimates. | `NOT_COMPARABLE` or an approved method. |
| Forgetting holidays/Tet and weekdays. | False seasonal drift. | Versioned business calendars. |
| Relying on p-values alone when `n` is huge. | Harmless shifts appear statistically significant. | Effect size + business severity + uncertainty. |
| Treating 1/2 as a certain 50%. | Small-sample groups are highly uncertain. | LOW_SUPPORT, intervals, appropriate parent pooling. |
| Letting dashboards show PASS when queries fail. | Hides monitoring blind spots. | Dedicated `CHECK_ERROR` status. |
| Deleting or editing outliers based on TV. | Shifts may be business-valid. | Investigate and confirm before remediation. |
| Omitting baseline, snapshot, and mapping versions. | Alerts cannot be reproduced. | Save comparison contract and evidence. |
| Logging raw PII in distribution logs. | Data exposure risk. | Safe aggregates, access control, retention. |

## 20. Boundary test cases

| Case | Data / situation | Expected result |
| --- | --- | --- |
| T01 | Two categorical distributions with identical counts/shares | TV = 0, JS = 0; do not automatically infer accuracy. |
| T02 | A new category with positive current count, reference = 0 | Retain new bucket; TV/JS finite; PSI needs smoothing. |
| T03 | One period COMPLETE with 0 orders, other has 100 | `NO_OBSERVATIONS`, shares/PSI undefined. |
| T04 | One period missing manifest | `MISSING_MANIFEST`; never set observed count = real 0. |
| T05 | Current PENDING, BASE COMPLETE | Do not conclude distribution drift. |
| T06 | Physical receipts double due to broker retries | Do not count as logical order growth; investigate uniqueness. |
| T07 | `PAID=60%→50%`, remaining buckets per Section 3 | TV = **0.10**, PAID delta = −10 pp. |
| T08 | Current missing 30% status, valid-only distribution flat | Must still report missing rate; never claim DQ stable. |
| T09 | One-sided new bucket with zero ratio | Raw PSI not finite; smoothed PSI computable if both have data. |
| T10 | Same category count while total denominator changes | Share can change; must display count and denominator. |
| T11 | Mean of A and B both 500k, median A 100k and B 500k | Numeric distributions differ despite identical means. |
| T12 | Amount 100,000 VND | Enters B2 `[100K,500K)`, not B1. |
| T13 | Source sends amount in cents while contract specifies VND | `NOT_COMPARABLE/INVALID_UNIT` until normalized with evidence. |
| T14 | Bins defined by per-period quantiles | Must replace with **fixed-bin schema** before comparing. |
| T15 | Monday vs. retail Sunday | Re-compare with matching weekday/seasonality; do not immediately alert error. |
| T16 | Current promo day vs. ordinary reference day | `SPECIAL_CONTEXT_REVIEW` or matching baseline. |
| T17 | Segment A 9%→8%, B 40%→38%, mix flips | Aggregate 12.1%→35%; standardized current 11%. |
| T18 | Segment B has reference weight >0, zero current records | Never divide into rate=0; insufficient for standardization. |
| T19 | 1/2 invalid vs. 500/10,000 invalid | Different support/uncertainty; never compare via point estimates alone. |
| T20 | 5,000 comparisons, overly tight thresholds | Many false alerts; calibrate FDR/false-alert budget where appropriate. |
| T21 | Late data arrives one month later | Restate snapshot; never silently rewrite old as-of results. |
| T22 | Counting only groups with existing observations | Misses completely vanished groups; requires expected grid. |
| T23 | In Java, reference has 0 in one bucket, current positive | JS uses 0 log 0 convention and stays finite. |
| T24 | In Java, sample counts on both sides are 2 and 3 | `LOW_SUPPORT`; can report descriptive TV/JS without auto-alerting. |
| T25 | In Java, map contains negative or NULL count | Reject input; generate no score. |
| T26 | New canonical code not yet in registry | `UNKNOWN_CODE/INVALID`, never silently valid OTHER. |
| T27 | Sources A/B have matching histograms yet per-order mismatches | Requires record reconciliation; distributions do not prove record consistency. |
| T28 | Within-group rates improve while aggregate worsens due to mix | Report raw, within-group, and standardized metrics together. |
| T29 | Mapping version changed yet comparing old and new scores | `NOT_COMPARABLE` until normalized to the same taxonomy. |
| T30 | Query or manifest registry fails | `CHECK_ERROR`; never treat excluded pairs as PASS. |

## 21. Practice exercises

### Scenario A: comparing status distributions

Two periods `BASE` and `CURRENT`, 1,000 logical orders each:

| Bucket | BASE | CURRENT |
| --- | ---: | ---: |
| `PAID` | 600 | 500 |
| `PENDING` | 300 | 360 |
| `CANCELLED` | 50 | 80 |
| `__MISSING__` | 30 | 40 |
| `__INVALID__` | 20 | 20 |

**Questions:**

1. Compute the share and percentage-point change for each bucket.
2. Compute TV. Does that TV mean "10% of orders are invalid"?
3. If the 30 orders missing status in BASE were replaced with count 0 and excluded from the total, what goes wrong?
4. If CURRENT adds `REFUNDED` with 10 orders and current total rises to 1,010, how must the bucket universe be constructed?
5. For PSI, what happens when reference `REFUNDED` is 0? Describe smoothing and required statuses.
6. Propose three independent pieces of evidence to verify the shift is a pipeline defect rather than valid payment behavior.

### Scenario B: Simpson's paradox

| Period | Segment | Invalid | Inspected |
| --- | --- | ---: | ---: |
| BASE | A | 81 | 900 |
| BASE | B | 40 | 100 |
| CURRENT | A | 8 | 100 |
| CURRENT | B | 342 | 900 |

**Questions:**

1. Compute the invalid rate of A and B in each period.
2. Compute the overall invalid rate of each period.
3. Compute the A/B shares in both periods and the TV of the segment distribution.
4. Standardize current to BASE weights 90%/10%—what rate do you get?
5. Did DQ inside each segment improve or degrade? Why did the aggregate rate still rise?
6. If CURRENT had no segment B, could you set B's rate to 0 and multiply by the 10% weight?
7. Why must group taxonomy version be verified before relying on the conclusion above?

### Scenario C: manifests, NULLs, and quantiles

A source must send one snapshot per window. Statuses:

| Source/segment | BASE | CURRENT |
| --- | --- | --- |
| APP/RETAIL | COMPLETE, 1,000 orders | COMPLETE, 1,100 orders |
| APP/WHOLESALE | COMPLETE, 100 orders | PENDING, 80 provisional orders |
| POS/RETAIL | COMPLETE, 300 orders | **No manifest** |
| POS/WHOLESALE | COMPLETE, **0 real orders** | COMPLETE, 50 orders |

**Questions:**

1. Which group is ready for immediate distribution comparison? Which groups need PENDING/MISSING_MANIFEST/NO_OBSERVATIONS?
2. Can POS/RETAIL's missing current manifest be `COALESCE`d to 0?
3. If APP/RETAIL has equal p50 across periods yet p99 differs 10x, can we conclude equal distributions?
4. If CURRENT amounts were accidentally converted from dong to thousand dong, which DQ controls should catch it?
5. What metadata must be saved to recompute after current APP/WHOLESALE becomes COMPLETE?

### Scenario D: designing production monitoring

A platform has 100 connectors, 20 regions, 30 business segments, and 15 fields. Drift detection runs daily; some segments have only 1–3 records, and sources often arrive late on holidays.

**Questions:**

1. Name at least eight fields of a comparison contract.
2. Propose how to prevent **unfinalized days** and **groups lacking manifests** from making dashboards look artificially clean.
3. Pick three metrics describing categorical distributions and three for numeric distributions.
4. Explain when to use TV, PSI, JS, quantiles, and record-level reconciliation.
5. Propose threshold handling for **low-sample groups**, multiple testing, and severe errors occurring even on a single record.
6. If a spike in `__INVALID__` is found post-deploy, outline the flow from candidate alert to confirmed incident and backfill.
7. If the business recently opened many new stores, why separate mix shifts, growth trends, and schema drift?

### Suggested answers

**Scenario A**

1. BASE → CURRENT: `PAID` 60%→50% (**−10 pp**), `PENDING` 30%→36% (**+6**), `CANCELLED` 5%→8% (**+3**), `MISSING` 3%→4% (**+1**), `INVALID` 2%→2% (**0**).
2. \(\operatorname{TV}=(0.10+0.06+0.03+0.01+0)/2=\mathbf{0.10}\). **No**; TV measures distribution shift, not individual invalid records.
3. BASE denominator shrinks from 1,000 to 970 while current may stay 1,000; conditional distribution over VALID gets misused as the full distribution. NULL is not a "nonexistent" bucket.
4. Add `REFUNDED` to the **same bucket catalog for both periods**, BASE count = 0 (since BASE is COMPLETE) and CURRENT = 10; CURRENT total becomes 1,010 under the new assumption. Verify contract/mapping version for the new bucket.
5. Log of a ratio with zero is undefined; apply versioned smoothing \((n+\alpha)/(N+\alpha K)\) if support is sufficient, while reporting `new category` and skipping PSI if either period has zero records.
6. Examples: manifest/record reconciliation, before/after deploy schema mapping diffs, authoritative order/payment events at the exact as-of, late-settlement lag, and promo calendar checks.

**Scenario B**

1. A: 9%→8%, B: 40%→38% — **both decreased**.
2. BASE \((81+40)/(900+100)=\mathbf{12.1\%}\). CURRENT \((8+342)/(100+900)=\mathbf{35\%}\).
3. BASE A/B = 90%/10%; CURRENT = 10%/90%; \(\operatorname{TV}=(|0.9-0.1|+|0.1-0.9|)/2=\mathbf{0.8}\).
4. \(0.9\times8\%+0.1\times38\%=\mathbf{11\%}\).
5. **Within each group, quality improved**; volume shifted strongly toward high-defect B, worsening the aggregate. Report raw rate, within-group rates, mix, and standardized rate together.
6. **No**; lack of exposure is not 0% invalid. Use `NOT_COMPARABLE` or an approved estimation method.
7. If A/B definitions changed, "within-group improvement" compares inconsistent labels; align taxonomy/versions first.

**Scenario C**

1. APP/RETAIL has sufficient data to compare if contract, support, and calendar align. APP/WHOLESALE is `PENDING`; POS/RETAIL is `MISSING_MANIFEST`; POS/WHOLESALE is `NO_OBSERVATIONS` because BASE has genuine 0, leaving no reference share distribution.
2. **No**. A missing manifest means loss of source verification, not 0 confirmed orders.
3. **No**. p99 can reveal a numeric tail shift or scale bug even when median stays flat.
4. Check currency/unit/precision contracts, out-of-domain value rates, fixed-bin shifts, p50/p99, sample order reconciliation against the authoritative source, and deploy diffs.
5. Preserve `snapshot_id/as_of`, both window bounds, `period_state`, watermarks, mapping/metric/bin versions, expected counts, and source evidence. Once complete, publish a **new snapshot/decision** instead of silently editing old conclusions.

**Scenario D**

1. Examples: `tenant/source/segment/field/grain`, `baseline/current windows`, `business timezone`, `snapshot/as_of`, `mapping_version`, `bin_version`, `threshold_version`, `source watermark`, `minimum support`, `calendar version`.
2. Build an expected grid from the registry; LEFT JOIN manifests/observations, distinguish `MISSING_MANIFEST`, `PENDING`, `COMPLETE_ZERO`, `CHECK_ERROR`, and report comparable coverage.
3. Categorical: per-bucket shares, TV, and JS/PSI; numeric: p50, p90/p99, and fixed-bin/scale shifts, alongside missing/invalid rates.
4. **TV** explains share shifts clearly, **PSI** fits fixed bins yet requires smoothing for zeros, **JS** is finite and symmetric; **quantiles** describe numeric tails; **record-level reconciliation** verifies matching records across two sources.
5. Use `LOW_SUPPORT` with numerator/denominator and uncertainty; backtested thresholds and false-alert budget/FDR where suitable; hard DQ rules still trigger on severe defects even on a single record.
6. Check scope/manifest → `DRIFT_CANDIDATE` → verify raw/mapping/schema version/source → `CONFIRMED_DQ_INCIDENT` → fix source/transform, quarantine per policy, backfill idempotently, and reconcile by snapshot/version.
7. New stores/groups shift population weights; organic growth raises counts legitimately; schema drift breaks mappings. Collapsing all three into one score leads to fixing the wrong thing or missing real incidents.

## Key Takeaways

- **Different distributions do not automatically mean bad data; identical distributions do not prove data is right.** Both aggregate analysis and key-based record reconciliation are needed.
- Valid comparison starts with **grain, semantic contract, source/tenant, cohort, business time, snapshot/as-of, and COMPLETE status**; missing sources differ from confirmed zero counts.
- Categorical drift needs **a shared bucket universe**, explicit **`__MISSING__`/`__INVALID__`**, raw counts, denominators, and percentage-point deltas. TV is easy to explain; PSI needs a zero/smoothing policy; JS stays finite on zero buckets.
- Numeric drift needs **stable units/precision, fixed bins, medians, and tail quantiles**; identical means do not prove identical distributions.
- **Mix shifts can reverse aggregate conclusions**: in our example, both A and B improved while aggregate invalid rate jumped 12.1%→35%. Report **within-group, composition, and standardized rates** together.
- Sample size, multiple testing, holidays/seasonality, new groups, and late arrivals all alter alert interpretation. Never silently turn `LOW_SUPPORT`/`NOT_COMPARABLE`/`CHECK_ERROR` into PASS.
- SQL/Java handle profiling, scoring, and flagging **`DRIFT_CANDIDATE`**; confirming incidents requires **source evidence, reconciliation, changelogs, and business impact**.
- In `DATA_QUALITY`, distribution/drift governance must accompany **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, with provenance, versioning, explainable alerts, and idempotent replays.
