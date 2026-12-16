# Numeric Distribution, Categorical Distribution, and Distribution Drift Analysis

## 1. Two snapshots with the same record count can be very different

A pipeline in the **DATA_QUALITY** module records daily sales. Yesterday there were 12 transactions, and today there are also 12 transactions. A `COUNT(*)` check shows the count is **unchanged**; the `amount` and `channel` columns are non-null, properly typed, and pass all format rules. Is data quality guaranteed to be unchanged?

No. The following can happen simultaneously:

- Yesterday, **6/12** transactions were under 100 currency units; today only **2/12** are.
- Yesterday, **2/12** transactions were 200 or higher; today that increases to **6/12**.
- The share of the `WEB` source drops from **50%** to **25%**.
- A new channel `PARTNER` appears with **2/12** transactions, while the reference snapshot did not have that channel.

These changes are collectively called **distribution drift** when the distribution observed in the period under inspection differs from the reference distribution according to a chosen measure. Drift can be a **valid business change**, a **seasonality/campaign effect**, or a **sign of a pipeline bug**, such as under-filtering WEB orders, duplicating PARTNER transactions, changing currency units, or mis-mapping channels.

**Drift is a signal to investigate, not automatically an invalid record.** A batch may have no missing records while values had their units changed; conversely, a distribution can legitimately change when the customer mix actually shifts. To conclude, one must check grain, completeness, validity, uniqueness, consistency, accuracy, and timeliness alongside source evidence.

In the **Distribution and Drift** chapter, this lesson guides analyzing two different data types:

1. **Numerical variables:** amount, duration, quantity, rating score, response time.
2. **Categorical variables:** source, channel, status code, product group, payment method.

We then compare two distributions using count tables, shares, quantiles, **Total Variation Distance (TVD)**, and **Population Stability Index (PSI)**, while recognizing the limitations of the comparison.

### Learning Objectives

After this lesson, learners will be able to:

1. Lock down **population, grain, segment, snapshot/cutoff, and baseline version** before comparing distributions.
2. Analyze numerical distributions using histograms, min/max, mean/median, quantiles, and missingness levels.
3. Analyze categorical distributions using frequencies, shares, new/retired categories, missingness, and cardinality.
4. Compute TVD and PSI; handle zero-probability bins/categories without hiding data.
5. Distinguish **group composition shifts** from **within-group shifts**, true drift from data defects, and differences due to small-sample randomness.
6. Implement the analysis in **PostgreSQL** and **Java 17**, then build auditable metrics, alerts, quality gates, and review/replay workflows.

## 2. Preflight: ensure the two datasets are truly compatible

Before measuring drift, determine the **unit of observation**. A receipt entering a message broker is not necessarily equal to a logical transaction; a transaction updated three times may produce three raw events. If the baseline is deduplicated while current is not, the current histogram is distorted by retries rather than business activity.

Illustrative contract:

| Factor | Baseline | Current | Comparison condition |
|---|---|---|---|
| Grain | One logical `SALE` transaction. | One logical `SALE` transaction. | Same ID semantics, retries and revisions resolved. |
| Source | Finalized POS feed. | Same finalized POS feed type. | Do not mix feeds with different contracts. |
| Currency | `VND`, unified illustrative unit. | `VND`, same unit. | Do not directly compare different currencies/units. |
| Numeric field | `amount` parsed as numeric. | Same definition of `amount`. | Do not switch gross to net or VND to thousand VND. |
| Categorical field | `channel` under taxonomy v1. | Taxonomy v1 or approved v2 mapping. | Do not compare raw labels with different definitions. |
| Time | Closed reference period. | Closed observation period. | Has `as_of`, business calendar, watermark, and cutoff. |
| Policy | Fixed `distribution_rule_version`. | Same evaluation policy. | Binning, missing handling, and category mapping share the same version. |

### 2.1. Three sets that must be kept distinct

- **Expected population:** all transactions/partitions expected according to the manifest, schedule, and source contract.
- **Observed population:** rows/events received and successfully parsed.
- **Eligible population:** events that passed preflight and are **eligible** for the specific measurement.

For example, if a batch expects 1,000 transactions but only receives 800, of which 50 have null amount, the amount histogram has at most **750 valid values**; reporting drift from 750 points without **presence 800/1000** and **amount coverage 750/1000** may miss a systemic data-missingness defect.

Related rules:

| Rule | Check performed | Why it must run before drift |
|---|---|---|
| `DQ-KEY` | `event_id`, `source`, and grain are complete/unique. | Prevents retries from inflating part of the distribution. |
| `DQ-VALUE` | `amount` has valid type, unit, and business domain. | Prevents parse errors or sentinel numbers from skewing the histogram. |
| `DQ-CATEGORY` | `channel` follows taxonomy, with mapping/version. | Prevents a rename from turning into a false "new channel". |
| `DQ-PRESENCE` | Manifest/partition/expected event count. | Detects completely absent data slices. |
| `DQ-TIMELINESS` | Source snapshot is complete and past cutoff. | Avoids comparing a half-day current load against a full-day baseline. |
| `DQ-DRIFT` | Compute only when the two sets have a valid comparison basis. | Distinguishes `PASS/FLAGGED` from `NOT_EVALUATED`. |

**Do not unilaterally exclude extreme values from current to make drift look smaller.** Contract-violating records must be stored in an **input FAIL** group with separate lineage; high but valid records must still be reflected in the distribution and can be investigated under an independent outlier rule.

### 2.2. Choosing a versioned baseline

A baseline can be:

- An approved day/week on the same business calendar.
- An average distribution across equivalent days (e.g., same day of week), with source controls.
- A reference distribution version locked by the data owner before running current.
- A sequence of rolling windows with an update rule slow enough and never using data under investigation to "fix" thresholds.

Do not use the entire current dataset itself to rebuild the baseline and then declare no drift (**data leakage/baseline contamination**). To reproduce an evaluation run, store `baseline_version`, `training_start/end`, `training_cutoff`, `segment_key`, `bin_spec_version`, and `evaluated_at`.

## 3. Training dataset: 12 reference transactions and 12 current transactions

Both periods belong to the same tenant, POS source, event type `SALE`, currency VND, and finalized snapshots. The IDs are unique **logical transaction IDs** in each period, not 24 retry receipts.

| Baseline ID | amount | channel | Current ID | amount | channel |
|---|---:|---|---|---:|---|
| `B01` | 50 | WEB | `C01` | 50 | WEB |
| `B02` | 60 | WEB | `C02` | 60 | WEB |
| `B03` | 70 | WEB | `C03` | 100 | WEB |
| `B04` | 80 | WEB | `C04` | 105 | APP |
| `B05` | 90 | WEB | `C05` | 110 | APP |
| `B06` | 95 | WEB | `C06` | 130 | APP |
| `B07` | 100 | APP | `C07` | 205 | STORE |
| `B08` | 110 | APP | `C08` | 220 | STORE |
| `B09` | 120 | APP | `C09` | 240 | STORE |
| `B10` | 130 | APP | `C10` | 260 | STORE |
| `B11` | 210 | STORE | `C11` | 300 | PARTNER |
| `B12` | 220 | STORE | `C12` | 350 | PARTNER |

**Initial observation:** transaction count in both periods is 12; `amount` and `channel` are present and non-negative, and channel codes are valid labels in the synthetic dataset. Even so, the value structure has changed. The presence of `PARTNER` in current is only considered a **new category relative to the reference**, not sufficient evidence of an invalid taxonomy.

### 3.1. Do not turn a 24-row dataset into a statistical law

Each period has only 12 transactions. This count is enough to **learn the calculations**, but too small to conclude operationally significant differences in a real system. Adding or removing a few rows can swing shares dramatically. In production, you need minimum sample thresholds, sensitivity analysis, and at least one way to compare uncertainty across equivalent periods.

## 4. Numerical distribution analysis: shape matters more than the average

### 4.1. Descriptive statistics

Once values are parsed to the proper type and share the same unit:

| Statistic | Baseline | Current | Interpretation |
|---|---:|---:|---|
| Valid value count | 12 | 12 | Both complete in the example. |
| Min | 50 | 50 | Lower bound unchanged. |
| Max | 220 | 350 | Upper bound increased. |
| Mean | **111.25** | **177.50** | Average increased by **66.25**. |
| Median (P50) | **97.50** | **167.50** | Median increased by **70**. |
| P90 (continuous interpolation) | **202** | **296** | Upper tail increased substantially. |

Mean is the sum of values divided by the count of valid values. Median splits the sorted sequence into two halves; for 12 numbers, it is the average of positions 6 and 7. P90 in the example uses **`percentile_cont(0.9)`** with 0-based position interpolation `(n−1)×0.9 = 9.9`:

- Baseline: between the 10th (`130`) and 11th (`210`) values: `202`.
- Current: between the 10th (`260`) and 11th (`300`) values: `296`.

**Do not look only at the mean.** The mean can rise because of a few very large transactions; the median, quantiles, histogram, standard deviation, and extreme value count help identify whether the whole distribution shifted or only the tail changed.

### 4.2. Histogram with fixed bins

Choose three intervals **fixed by the analysis contract**, used identically for both periods:

- `LOW`: `[0,100)`, including 0 up to less than 100.
- `MID`: `[100,200)`, including 100 up to less than 200.
- `HIGH`: `[200,+∞)`, from 200 upward.

Because this is `SALE` data that passed the non-negative rule, negative numbers belong to **input FAIL** and must not be mistakenly placed into LOW.

| Amount bin | Baseline count | Baseline share | Current count | Current share |
|---|---:|---:|---:|---:|
| `LOW [0,100)` | 6 | 50.00% | 2 | 16.67% |
| `MID [100,200)` | 4 | 33.33% | 4 | 33.33% |
| `HIGH >=200` | 2 | 16.67% | 6 | 50.00% |
| **Total** | **12** | **100%** | **12** | **100%** |

```mermaid
flowchart LR
    A["Baseline: 6 LOW / 4 MID / 2 HIGH"] --> B["Same 3 fixed intervals"]
    C["Current: 2 LOW / 4 MID / 6 HIGH"] --> B
    B --> D["Compare bin shares, not just counts"]
    D --> E["TVD, PSI, alerting, and investigation"]
```

**Why fix the bins?** If each period computes its own three intervals using quantiles **from that period alone**, each histogram could always hold about 1/3 of transactions in each group, thereby hiding actual value shifts. Bins must be defined upfront or from the **baseline version**, then reused for current.

**Two easy-to-miss boundaries:** amount `100` belongs to MID, not LOW; amount `200` belongs to HIGH, not MID. Use half-open intervals such as `[100,200)` and test exact boundary values. Explicitly document open-ended bins, out-of-domain values, and rows missing `amount`.

### 4.3. How should bins be chosen?

| Strategy | Strengths | Risks |
|---|---|---|
| Fixed business thresholds, e.g., 100/200. | Easy to explain, simple to reproduce. | May be too coarse, missing smaller shifts inside a bin. |
| Equal-width over a fixed domain. | Uniform comparison across the number line. | Heavily skewed distributions create many empty bins. |
| Quantile bins **computed once on the baseline**. | Balances baseline sample counts when data is sufficient. | Many tied values can create duplicate edges; must be handled. |
| Log-scale bins for positive values. | Useful for long-tailed distributions. | Does not apply directly to 0/negative values; requires special policy. |
| Many bins with a min-sample policy. | Finer-grained visibility. | PSI becomes sensitive to small samples and zero probabilities. |

For a model preserving monetary decimals, do not replace actual `amount` values with bin midpoints when publishing. A histogram is a **derived summary**, not a mutation of source values.

## 5. Categorical distribution: a new label is also a signal

For `channel`, what matters is not the mean, but **frequency, share, valid value set, new labels, disappeared labels, and missing rate**.

| Channel | Baseline count | Baseline share | Current count | Current share | Share change |
|---|---:|---:|---:|---:|---:|
| WEB | 6 | 50.00% | 3 | 25.00% | −25.00 pp |
| APP | 4 | 33.33% | 3 | 25.00% | −8.33 pp |
| STORE | 2 | 16.67% | 4 | 33.33% | +16.67 pp |
| PARTNER | 0 | 0.00% | 2 | 16.67% | +16.67 pp |
| **Total** | **12** | **100%** | **12** | **100%** | **0** |

Items to investigate:

- **New PARTNER:** is this a new channel launched by the business, or did a producer start sending an invalid code?
- **WEB drop:** did demand shift to APP/STORE, or did the WEB pipeline lose data?
- **STORE rise:** a real business trend, or duplicates/retries occurring only on STORE?
- **APP nearly flat in count:** its share dropped because the overall mix shifted; look at both counts and shares.

### 5.1. Categorical domain and unseen values

Distinguish:

1. **Known category**: present in the valid catalog, even if the previous baseline had no observations for it.
2. **Newly observed category**: newly appearing in current compared to baseline.
3. **Unknown/invalid category**: not part of the active version's taxonomy contract.
4. **Missing category**: `NULL` or empty value, depending on policy.
5. **Retired category**: present in baseline but absent in current; could be due to renaming/migration or absent data.

A new `PARTNER` is **unseen-in-reference**, but **not automatically invalid**. If taxonomy v2 adds PARTNER, inspect the v1→v2 mapping and compare on a **common taxonomy** or split periods before and after the version change.

### 5.2. Missing is an analysis group, not an identifier key

For profiling, you can count a **`MISSING_CHANNEL`** bucket for rows lacking a channel; however, you must never treat two records missing channel as the same entity or the same business key.

In SQL, `GROUP BY channel` groups `NULL`s into one statistical group; when joining count tables, use `IS NOT DISTINCT FROM` for the **statistical bucket set**. Do not use `COALESCE(channel,'UNKNOWN')` as a key when `UNKNOWN` can be a real label; create a separate typed bucket/missing flag if collision is possible.

### 5.3. Cardinality and rare groups

A `product_id` column with millions of distinct categorical values is unsuitable for turning each ID into a simple PSI bucket. You can use:

- Taxonomy-approved category sets.
- `TOP-K` based on a **fixed baseline** plus an `OTHER` bucket for the rest.
- Business-meaningful hierarchical groupings, such as product line or region.
- **Unseen category** rate, cardinality, and entropy as supplementary KPIs.

If TOP-K is recomputed separately per period, bucket names change and comparisons become invalid. `OTHER` also needs a fixed definition so it does not mask a major new category.

## 6. Measuring distribution divergence: TVD, PSI, and their limits

Let `p_i` denote the **baseline** share and `q_i` denote the **current** share over the **same bucket set**; each set of shares sums to 1. Missing/invalid handling and sufficient observed population must be aligned.

### 6.1. Total Variation Distance — TVD

\[
\mathrm{TVD}(P,Q)
=\frac{1}{2}\sum_{i=1}^{K}|p_i-q_i|
\]

TVD lies in `[0,1]`; it equals 0 when bucket shares are identical. It is non-negative, symmetric, and **does not suffer from log(0) errors**, making it suitable when categorical distributions have new categories. TVD measures difference across the **selected buckets** and does not tell you the cause.

From the amount histogram:

\[
\mathrm{TVD}_{\mathrm{amount}}
=\tfrac12\left(
|\tfrac12-\tfrac16|+
|\tfrac13-\tfrac13|+
|\tfrac16-\tfrac12|
\right)=\tfrac13\approx0.3333
\]

From the channel distribution:

\[
\mathrm{TVD}_{\mathrm{channel}}
=\tfrac12\left(
|\tfrac12-\tfrac14|+
|\tfrac13-\tfrac14|+
|\tfrac16-\tfrac13|+
|0-\tfrac16|
\right)=\tfrac13\approx0.3333
\]

The two TVDs happen to be equal in this example, but that **does not mean the two shifts have the same form**: one variable is amount discretized into three intervals, and the other is a four-label channel.

### 6.2. Population Stability Index — PSI

A common definition:

\[
\mathrm{PSI}(P,Q)
=\sum_{i=1}^{K}(q_i-p_i)
\ln\left(\frac{q_i}{p_i}\right)
\]

When `p_i>0` and `q_i>0` for every bucket, every term is non-negative and PSI is 0 when both bucket distributions are equal. Use the **natural logarithm** and a consistent `q_i-p_i` / `q_i/p_i` convention.

For the three-bin histogram:

\[
\mathrm{PSI}_{\mathrm{amount}}
=\tfrac13\ln(3)+\tfrac13\ln(3)
=\tfrac23\ln(3)\approx0.7324
\]

This is a **descriptive result on 12+12 rows**; it does not prove a data quality defect or high statistical confidence. Rules of thumb such as "PSI over 0.1 needs review, over 0.25 is severe" are **industry/application heuristics**, not universal thresholds. Thresholds must be calibrated against history, sample volume, and consumer risk.

**The zero-probability problem:** the PARTNER channel has `p=0`, `q=1/6`. Then `ln(q/p)` has no finite value; **raw PSI has no finite value**. You must not skip the PARTNER bucket and treat the remainder as the complete PSI.

Justifiable options:

1. Use **TVD** for categoricals and report `NEW_CATEGORY_RATE = 2/12` independently; set `PSI_RAW = N/A_ZERO_REFERENCE_SHARE`.
2. If the contract requires finite PSI, use **versioned smoothing** over the **union of buckets**: `p_i'=(n_{B,i}+\alpha)/(N_B+\alpha K)`, `q_i'=(n_{C,i}+\alpha)/(N_C+\alpha K)`, with fixed `α>0` and `K`. You must store `α`, taxonomy, and bin spec; smoothing **changes the metric**, rather than being a harmless "divide-by-zero fix".
3. Use a metric that stays finite in the presence of zeros, such as **Jensen–Shannon divergence**, when properly explained and implemented.

Do **not** add epsilon to each share without renormalizing the sum to 1 and then compare runs with different bucket counts; that makes PSI hard to interpret.

### 6.3. Jensen–Shannon divergence, KS, and Wasserstein

For discrete probability groups, Jensen–Shannon divergence is:

\[
\mathrm{JSD}(P,Q)=\tfrac12D_{\mathrm{KL}}(P\|M)
+\tfrac12D_{\mathrm{KL}}(Q\|M),
\quad M=\tfrac12(P+Q)
\]

By convention, `0\ln(0/m)=0`. With natural log, JSD lies in `[0,\ln2]`; it handles newly appearing buckets without yielding an infinite raw PSI. JSD does not prove a data defect; it is simply a way to compare shares.

For **ordered numeric variables**, you can additionally examine:

- **KS statistic:** maximum distance between two empirical CDFs; sensitive to any difference along the number line. If using p-values, account for assumptions, ties, sample size, and multiple testing.
- **Wasserstein distance (earth mover):** reflects the distance probability mass moves along the **number line and unit of measurement**. Histogram TVD does not distinguish two amounts within the same bin, whereas Wasserstein can reflect shift magnitude.
- **Quantile shift:** compare P50/P90/P99 using the same interpolation definition; easy to explain for SLAs, latency, and money.

Do not apply KS to an unordered categorical code like `WEB/APP/STORE` by assigning arbitrary numbers 1/2/3. Do not compare Wasserstein distances across different currencies/units without controlled conversion.

### 6.4. How to interpret drift

A correct formula does not eliminate three sources of uncertainty:

- **Sampling variability:** 12 transactions per period can yield large share differences purely due to small sample size.
- **Population shift:** source mix, customers, day of week, or campaigns actually differ.
- **Data defect:** missing partitions, wrong currency parsing, duplicates, taxonomy change, or late-arriving data.

A **quality gate** should jointly evaluate `sample_count`, `coverage`, `effect_size`, `baseline_version`, `data_contract_outcome`, and `business_evidence`. Never let a single PSI/TVD number alone decide to "fix the data".

## 7. PostgreSQL: computing TVD for both amount and channel in one query

The following query embeds all **24 synthetic rows**; it requires no pre-existing tables, uses `VALUES`, and applies the same three amount bins to both periods. The result contains seven buckets: three amount buckets and four channels (including PARTNER, which appears only in current).

**Premises:** both periods are finalized, each `(period,event_id)` is unique, `amount` is non-null/non-negative, and `channel` is present with valid values. Section 8 covers checking these premises on real data. The illustrative query does not prove those premises simply because the sample executes successfully.

### 7.1. Self-contained query

```sql
WITH
sample(period, event_id, amount, channel) AS (
    VALUES
        ('BASE','B01', 50::numeric,'WEB'::text),
        ('BASE','B02', 60::numeric,'WEB'),
        ('BASE','B03', 70::numeric,'WEB'),
        ('BASE','B04', 80::numeric,'WEB'),
        ('BASE','B05', 90::numeric,'WEB'),
        ('BASE','B06', 95::numeric,'WEB'),
        ('BASE','B07',100::numeric,'APP'),
        ('BASE','B08',110::numeric,'APP'),
        ('BASE','B09',120::numeric,'APP'),
        ('BASE','B10',130::numeric,'APP'),
        ('BASE','B11',210::numeric,'STORE'),
        ('BASE','B12',220::numeric,'STORE'),
        ('CURRENT','C01', 50::numeric,'WEB'),
        ('CURRENT','C02', 60::numeric,'WEB'),
        ('CURRENT','C03',100::numeric,'WEB'),
        ('CURRENT','C04',105::numeric,'APP'),
        ('CURRENT','C05',110::numeric,'APP'),
        ('CURRENT','C06',130::numeric,'APP'),
        ('CURRENT','C07',205::numeric,'STORE'),
        ('CURRENT','C08',220::numeric,'STORE'),
        ('CURRENT','C09',240::numeric,'STORE'),
        ('CURRENT','C10',260::numeric,'STORE'),
        ('CURRENT','C11',300::numeric,'PARTNER'),
        ('CURRENT','C12',350::numeric,'PARTNER')
),
numeric_bins(bucket, position) AS (
    VALUES
        ('LOW_0_100', 1),
        ('MID_100_200', 2),
        ('HIGH_200_PLUS', 3)
),
keys AS (
    -- Three bins declared fixed, even when empty.
    SELECT 'AMOUNT_BIN'::text AS dimension, bucket
    FROM numeric_bins

    UNION ALL

    -- Union of categorical labels observed across both periods.
    SELECT DISTINCT 'CHANNEL'::text, channel
    FROM sample
),
observations AS (
    SELECT
        'AMOUNT_BIN'::text AS dimension,
        period,
        CASE
            WHEN amount < 100 THEN 'LOW_0_100'
            WHEN amount < 200 THEN 'MID_100_200'
            ELSE 'HIGH_200_PLUS'
        END AS bucket,
        COUNT(*)::bigint AS n
    FROM sample
    GROUP BY period,
        CASE
            WHEN amount < 100 THEN 'LOW_0_100'
            WHEN amount < 200 THEN 'MID_100_200'
            ELSE 'HIGH_200_PLUS'
        END

    UNION ALL

    SELECT 'CHANNEL'::text, period,
           channel AS bucket, COUNT(*)::bigint AS n
    FROM sample
    GROUP BY period, channel
),
totals AS (
    SELECT period, COUNT(*)::bigint AS n
    FROM sample
    GROUP BY period
),
paired AS (
    SELECT
        k.dimension, k.bucket,
        COALESCE(b.n, 0) AS base_count,
        COALESCE(c.n, 0) AS current_count,
        bt.n AS base_total,
        ct.n AS current_total
    FROM keys AS k
    LEFT JOIN observations AS b
      ON b.dimension = k.dimension
     AND b.bucket IS NOT DISTINCT FROM k.bucket
     AND b.period = 'BASE'
    LEFT JOIN observations AS c
      ON c.dimension = k.dimension
     AND c.bucket IS NOT DISTINCT FROM k.bucket
     AND c.period = 'CURRENT'
    JOIN totals AS bt ON bt.period = 'BASE'
    JOIN totals AS ct ON ct.period = 'CURRENT'
),
probabilities AS (
    SELECT
        dimension, bucket, base_count, current_count,
        base_count::numeric / NULLIF(base_total, 0) AS p,
        current_count::numeric / NULLIF(current_total, 0) AS q
    FROM paired
),
metrics AS (
    SELECT dimension,
        SUM(ABS(q - p)) / 2 AS tvd,
        CASE
            WHEN BOOL_OR(
                (p = 0 AND q > 0) OR (q = 0 AND p > 0)
            ) THEN NULL::numeric
            ELSE SUM(
                (q - p) * LN(NULLIF(q, 0) / NULLIF(p, 0))
            )
        END AS raw_psi
    FROM probabilities
    GROUP BY dimension
)
SELECT
    p.dimension,
    p.bucket,
    p.base_count,
    p.current_count,
    ROUND(p.p, 4) AS base_share,
    ROUND(p.q, 4) AS current_share,
    ROUND(m.tvd, 4) AS tvd_total,
    ROUND(m.raw_psi, 4) AS psi_raw_total,
    CASE
        WHEN m.raw_psi IS NULL
            THEN 'PSI_UNDEFINED_ZERO_SHARE'
        ELSE 'OK'
    END AS psi_status,
    (p.base_count = 0 AND p.current_count > 0)
        AS newly_observed_bucket
FROM probabilities AS p
JOIN metrics AS m USING (dimension)
ORDER BY
    p.dimension, p.bucket;
```

### 7.2. Expected results to verify

| Dimension | Bucket | Baseline | Current | Drift summary |
|---|---|---:|---:|---|
| AMOUNT_BIN | HIGH_200_PLUS | 2 | 6 | `TVD=0.3333`; `PSI≈0.7324`. |
| AMOUNT_BIN | LOW_0_100 | 6 | 2 | Same TVD/PSI for the amount variable. |
| AMOUNT_BIN | MID_100_200 | 4 | 4 | Share unchanged. |
| CHANNEL | APP | 4 | 3 | `TVD=0.3333`; raw PSI not finite. |
| CHANNEL | PARTNER | 0 | 2 | `newly_observed_bucket=true`. |
| CHANNEL | STORE | 2 | 4 | Share increased. |
| CHANNEL | WEB | 6 | 3 | Share decreased. |

**Query explanation:**

1. `keys` holds the **union of categories**, not only labels present in baseline. Using an `INNER JOIN` between the two period count tables by category would drop `PARTNER` and under-calculate TVD.
2. `LEFT JOIN` + `COALESCE(count,0)` turns **absent bucket counts** into 0; do not use `COALESCE` to turn a transaction missing `channel` into a valid identity.
3. `NULLIF(p,0)` guards the logarithm expression. When a zero share exists, `raw_psi` for the **entire variable** returns `NULL`, rather than taking a partial sum as full PSI.
4. TVD is computed on **exact shares before ROUND**; do not compute it from rounded percentages on a dashboard because they may not sum to 100%.
5. `sample` has no `amount < 0`, null, or invalid input. On real data, you must preprocess and monitor **excluded_count**, rather than silently dumping invalid rows into the LOW bin.
6. `base_total`/`current_total` are row counts in the **finalized population**, not expected counts from a manifest; coverage evaluation requires a separate query.

### 7.3. SQL for numeric mean, median, and quantiles

Once the sample is loaded into `dq_validated_sales_events` with `period_label`, `amount`, `channel`, and one logical event per row, use:

```sql
SELECT
    period_label,
    COUNT(*) AS logical_events,
    COUNT(*) FILTER (
        WHERE amount IS NULL
    ) AS missing_amount,
    COUNT(amount) AS numeric_evaluated,
    MIN(amount) AS min_amount,
    MAX(amount) AS max_amount,
    ROUND(AVG(amount), 2) AS mean_amount,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY amount::double precision
    ) AS median_amount,
    PERCENTILE_CONT(0.9) WITHIN GROUP (
        ORDER BY amount::double precision
    ) AS p90_amount
FROM dq_validated_sales_events
WHERE comparison_run_id = :run_id
  AND period_label IN ('BASE', 'CURRENT')
GROUP BY period_label
ORDER BY period_label;
```

**Limitations:** `percentile_cont` interpolates over `double precision` values; the result is a statistical summary, not ledger monetary rounding. If `amount` is null, `COUNT(amount)` and aggregate functions ignore nulls; therefore you must retain both `missing_amount` and `expected_population`. If the baseline lacks sufficient volume, do not mark drift as **PASS** just because a median/PSI can be computed from a few rows.

## 8. PostgreSQL: preparing real data and checking populations

Suppose the pipeline has:

```text
dq_expected_sales_events(
  comparison_run_id, period_label, source_system,
  tenant_id, expected_event_id, expected_batch_id
)

dq_validated_sales_events(
  comparison_run_id, period_label, source_system,
  tenant_id, event_id, event_type, channel,
  amount, currency, event_at, source_version
)

dq_drift_baselines(
  baseline_version, source_system, tenant_id, event_type,
  currency, measure_name, taxonomy_version,
  bin_spec_version, training_cutoff, approved_state
)
```

### 8.1. Keys and completeness before distributions

Both expected and actual tables must be scoped to the exact `comparison_run_id` and `period_label`; `event_id` in actual is the **logical event ID after retry resolution**. Check uniqueness:

```sql
SELECT
    period_label, source_system, tenant_id, event_id,
    COUNT(*) AS logical_rows
FROM dq_validated_sales_events
WHERE comparison_run_id = :run_id
GROUP BY period_label, source_system, tenant_id, event_id
HAVING COUNT(*) > 1
    OR event_id IS NULL;
```

In production, **separate the row-level null event ID check** from `GROUP BY` to isolate the exact missing receipts:

```sql
SELECT *
FROM dq_validated_sales_events
WHERE comparison_run_id = :run_id
  AND (
      event_id IS NULL
      OR BTRIM(event_id) = ''
  );
```

Do not blindly delete duplicates with `DISTINCT` without knowing whether two rows with the same ID are retries, revisions, or conflicting payloads. If raw rows share an ID but differ in payload, tag `CONFLICTING_EVENT_PAYLOAD` and keep downstream distributions `NOT_EVALUATED` for the affected slice until resolved.

### 8.2. Expected rows vs. evaluated rows

```sql
WITH expected AS (
    SELECT
        period_label, source_system, tenant_id,
        expected_event_id
    FROM dq_expected_sales_events
    WHERE comparison_run_id = :run_id
),
actual AS (
    SELECT
        period_label, source_system, tenant_id,
        event_id, amount, channel, currency, event_type
    FROM dq_validated_sales_events
    WHERE comparison_run_id = :run_id
),
joined AS (
    SELECT
        e.period_label, e.source_system, e.tenant_id,
        a.event_id,
        a.amount, a.channel, a.currency, a.event_type
    FROM expected AS e
    LEFT JOIN actual AS a
      ON a.period_label = e.period_label
     AND a.source_system = e.source_system
     AND a.tenant_id = e.tenant_id
     AND a.event_id = e.expected_event_id
)
SELECT
    period_label, source_system, tenant_id,
    COUNT(*) AS expected_events,
    COUNT(event_id) AS observed_events,
    COUNT(*) FILTER (
        WHERE event_id IS NOT NULL
          AND currency = 'VND'
          AND event_type = 'SALE'
          AND amount IS NOT NULL
          AND amount >= 0
    ) AS eligible_amount_events,
    COUNT(*) FILTER (
        WHERE event_id IS NOT NULL
          AND channel IS NOT NULL
          AND BTRIM(channel) <> ''
    ) AS eligible_channel_events,
    ROUND(
        100.0 * COUNT(event_id) /
        NULLIF(COUNT(*), 0), 2
    ) AS presence_coverage_pct
FROM joined
GROUP BY period_label, source_system, tenant_id
ORDER BY period_label, source_system, tenant_id;
```

**Prerequisite:** `expected` and `actual` must be unique on the specified join key, otherwise `LEFT JOIN` multiplies the denominator. For out-of-manifest records, run an anti-join `actual LEFT JOIN expected WHERE expected_event_id IS NULL` rather than silently dropping them from source statistics. If expected-event IDs are not available beforehand, reconcile against **expected batches/partitions** and disclose coverage limits; never fabricate IDs to manufacture a denominator.

**Do not treat `observed_events = expected_events` as sufficient proof of completeness** if the event IDs differ. Two missing events and two out-of-manifest events can keep total counts equal. You must reconcile by ID/partition/sequence and snapshot state.

### 8.3. Checking missing and invalid category shares

```sql
SELECT
    period_label,
    COUNT(*) AS logical_events,
    COUNT(*) FILTER (
        WHERE channel IS NULL OR BTRIM(channel) = ''
    ) AS missing_channel,
    COUNT(*) FILTER (
        WHERE channel IS NOT NULL
          AND BTRIM(channel) <> ''
          AND channel NOT IN ('WEB','APP','STORE','PARTNER')
    ) AS unknown_channel,
    COUNT(*) FILTER (
        WHERE amount IS NULL
    ) AS missing_amount,
    COUNT(*) FILTER (
        WHERE amount < 0
    ) AS negative_amount
FROM dq_validated_sales_events
WHERE comparison_run_id = :run_id
  AND event_type = 'SALE'
GROUP BY period_label
ORDER BY period_label;
```

The allowlist in `NOT IN (...)` is **illustrative**. In production, join against a taxonomy table with `taxonomy_version` and effective dates; a new business-approved channel should not be marked invalid due to stale hardcoded values.

**Handling missing values:** to compute channel distribution shares over the entire received population, you can keep `NULL` as a separate statistical bucket. For the `amount` distribution, missing values have no position on the number line, so you must report the **missing rate** alongside the eligible histogram to avoid silent dropping.

### 8.4. Storing bins, taxonomy, and baseline alongside the run

An auditable result layout:

```text
dq_distribution_comparisons(
  run_id, segment_id, measure_name,
  reference_snapshot_id, current_snapshot_id,
  baseline_version, bin_spec_version, taxonomy_version,
  metric_version, evaluated_at, knowledge_cutoff,
  reference_expected_n, reference_evaluated_n,
  current_expected_n, current_evaluated_n,
  tvd_value, psi_value, psi_status,
  drift_outcome, reason_code, owner
)

dq_distribution_buckets(
  run_id, segment_id, measure_name, bucket_id,
  reference_count, current_count,
  reference_share, current_share
)
```

**Uniqueness:** each `(run_id,segment_id,measure_name)` has one final result; each bucket has one row for the exact version. Prevent duplicate `bucket_id` or final records caused by retries. Store execution attempts in a separate table.

PSI over zero-share data must record `psi_status=UNDEFINED_ZERO_SHARE` or `smoothing_version` if calculated with smoothing; do not let a `NULL` metric be automatically rendered as **0** by a dashboard.

## 9. Deep dive: composition shifts vs. within-group shifts

In our example, PARTNER appears with amounts 300 and 350, while STORE increases from 2 to 4 transactions. Therefore, the rise in mean amount can be influenced by **channel mix shift**. However, the data also reveals **within-channel changes**:

| Channel | Baseline amount | Current amount | What can be observed |
|---|---|---|---|
| WEB | 50, 60, 70, 80, 90, 95 | 50, 60, 100 | The WEB set changed and has fewer samples. |
| APP | 100, 110, 120, 130 | 105, 110, 130 | APP values shifted slightly; sample count is small. |
| STORE | 210, 220 | 205, 220, 240, 260 | STORE increased in both share and value range. |
| PARTNER | None | 300, 350 | No in-channel baseline for within-group comparison. |

Do not conclude that **all** amount drift is caused by PARTNER. Overall metrics can change due to:

1. **Composition shift:** shares across channels/products/regions change.
2. **Within-segment drift:** the amount distribution inside WEB/APP/STORE genuinely changed.
3. **Interaction:** both change simultaneously.
4. **Data defect:** WEB source lost data, STORE duplicated rows, PARTNER mapped incorrectly, or amount unit is wrong.

Segmentation helps locate causes but does not prove them on its own. For the new `PARTNER` channel, instead of forcing a STORE baseline onto it and declaring PASS, report **NEW_SEGMENT_NO_BASELINE** and require a baseline policy or comparison against an approved parent group.

### 9.1. Watch out for Simpson’s paradox

A global average KPI can rise even when the average within every channel does not rise, simply because share shifts toward a higher-value channel. The reverse can also occur. Therefore reports should present both **overall metrics** and **segmented metrics** with observation counts/coverage, not just a single global PSI number.

### 9.2. Covariate drift, label drift, and concept drift

Common terms in machine learning:

- **Covariate/data drift:** input distribution `P(X)` changes, e.g., channel shares or amount intervals.
- **Label/prior shift:** target label rate `P(Y)` changes (under problem-specific assumptions).
- **Concept drift:** the relationship `P(Y|X)` changes, e.g., the same order signals yield different fraud/failure probabilities over time.

Looking only at the distribution of `amount` or `channel` **does not prove concept drift**, because that requires labels/outcomes and conditional relationships. In DATA_QUALITY, this lesson mainly measures **distribution/data drift** on tables/sources; do not infer model performance degradation or fairness bias without appropriate data and evaluation.

### 9.3. Identify root causes before replacing the baseline

| Observation | Plausible explanation | Evidence needed |
|---|---|---|
| Multiple channels shift at once. | Business change or taxonomy change. | Changelog, taxonomy mapping, source release. |
| WEB drops sharply with degraded freshness. | Possible partial ingestion loss. | Manifest, queue lag, expected IDs, watermark. |
| All amounts increase by exactly 1,000x. | Possible currency unit/mapping change. | Source contract, schema, invoice reconciliation. |
| PARTNER is new but approved in registry. | Valid new channel. | Effective-from date and taxonomy approval. |
| P90 rises after launching a premium product. | Genuine business distribution shift. | Product mix, orders, revenue, launch evidence. |
| Current has many retries with the same amount. | Histogram skewed by duplicates. | Distinct event IDs, event versions, receipt count. |
| Low sample count, high TVD. | Small-sample randomness or incomplete arrivals. | Count, confidence/sampling diagnostics, completeness. |

**Never retrain a baseline solely to silence an alert.** Once data is proven to have changed legitimately, create a new baseline version, record approval timestamp, compare shadow-runs, apply from an effective period, and preserve old drift results for audit.

## 10. Java 17: computing histograms, category shares, TVD, and PSI

In a Java application, you can store versioned baselines in a results table or read two verified snapshots. The example below processes only **preflight-verified data**: one logical event per `(period,eventId)`, non-null non-negative `amount`, present `channel`, and matching currency, segment, and taxonomy. On missing data or duplicate IDs, the function refuses to score drift; **orchestration must record a separate `NOT_EVALUATED`/input rule reason**, rather than treating a Java exception as a PASS result.

### 10.1. Reproducible analyzer from input

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class DistributionDriftAnalyzer {
    private static final MathContext MC = MathContext.DECIMAL128;
    private static final BigDecimal HALF = new BigDecimal("0.5");

    public record Observation(
        String period, String eventId,
        BigDecimal amount, String channel
    ) {}

    private record ObservationKey(String period, String eventId) {}

    public record BucketResult(
        String bucket, long referenceCount, long currentCount,
        BigDecimal referenceShare, BigDecimal currentShare,
        boolean newlyObserved
    ) {}

    public record DimensionResult(
        String dimension, List<BucketResult> buckets,
        BigDecimal tvd, Double rawPsi, String psiStatus
    ) {}

    public record Report(
        int referenceCount, int currentCount,
        BigDecimal referenceMean, BigDecimal currentMean,
        BigDecimal referenceMedian, BigDecimal currentMedian,
        BigDecimal referenceP90, BigDecimal currentP90,
        DimensionResult amount, DimensionResult channel
    ) {}

    private static final List<String> AMOUNT_BINS = List.of(
        "LOW_0_100", "MID_100_200", "HIGH_200_PLUS");

    private static String amountBin(BigDecimal value) {
        if (value.compareTo(new BigDecimal("100")) < 0)
            return "LOW_0_100";
        if (value.compareTo(new BigDecimal("200")) < 0)
            return "MID_100_200";
        return "HIGH_200_PLUS";
    }

    private static Map<String, Long> amountCounts(
        List<Observation> events
    ) {
        Map<String, Long> result = new HashMap<>();
        for (Observation event : events) {
            result.merge(amountBin(event.amount()), 1L, Long::sum);
        }
        return result;
    }

    private static Map<String, Long> channelCounts(
        List<Observation> events
    ) {
        Map<String, Long> result = new HashMap<>();
        for (Observation event : events) {
            result.merge(event.channel(), 1L, Long::sum);
        }
        return result;
    }

    private static BigDecimal share(long n, long total) {
        return BigDecimal.valueOf(n)
            .divide(BigDecimal.valueOf(total), MC);
    }

    private static DimensionResult compareCounts(
        String dimension, List<String> buckets,
        Map<String, Long> ref, Map<String, Long> cur,
        long refTotal, long curTotal
    ) {
        List<BucketResult> rows = new ArrayList<>();
        BigDecimal sumAbsoluteDifference = BigDecimal.ZERO;
        double psi = 0.0;
        boolean oneSidedZero = false;

        for (String bucket : buckets) {
            long rn = ref.getOrDefault(bucket, 0L);
            long cn = cur.getOrDefault(bucket, 0L);
            BigDecimal p = share(rn, refTotal);
            BigDecimal q = share(cn, curTotal);

            sumAbsoluteDifference = sumAbsoluteDifference
                .add(q.subtract(p).abs());
            if (rn == 0 && cn == 0) {
                // Bucket absent in both periods: PSI contribution = 0.
            } else if (rn == 0 || cn == 0) {
                oneSidedZero = true;
            } else {
                double pd = p.doubleValue();
                double qd = q.doubleValue();
                psi += (qd - pd) * Math.log(qd / pd);
            }
            rows.add(new BucketResult(
                bucket, rn, cn, p, q, rn == 0 && cn > 0));
        }
        return new DimensionResult(
            dimension, List.copyOf(rows),
            sumAbsoluteDifference.multiply(HALF),
            oneSidedZero ? null : psi,
            oneSidedZero ? "PSI_UNDEFINED_ZERO_SHARE" : "OK");
    }

    private static BigDecimal mean(List<Observation> events) {
        BigDecimal sum = BigDecimal.ZERO;
        for (Observation e : events) sum = sum.add(e.amount());
        return sum.divide(BigDecimal.valueOf(events.size()), MC);
    }

    // Same interpolation method as percentile_cont:
    // zero-based position = p * (n - 1).
    private static BigDecimal percentile(
        List<Observation> events, BigDecimal p
    ) {
        List<BigDecimal> values = events.stream()
            .map(Observation::amount)
            .sorted()
            .toList();
        BigDecimal position = BigDecimal
            .valueOf(values.size() - 1).multiply(p);
        int low = position.setScale(
            0, RoundingMode.FLOOR).intValueExact();
        int high = position.setScale(
            0, RoundingMode.CEILING).intValueExact();
        BigDecimal fraction = position.subtract(
            BigDecimal.valueOf(low));
        return values.get(low).add(
            values.get(high).subtract(values.get(low))
                .multiply(fraction));
    }

    public static Report analyze(
        List<Observation> observations, int minRowsPerPeriod
    ) {
        Objects.requireNonNull(observations);
        if (minRowsPerPeriod < 1) {
            throw new IllegalArgumentException(
                "Minimum sample count must be positive");
        }

        Set<ObservationKey> seen = new HashSet<>();
        List<Observation> reference = new ArrayList<>();
        List<Observation> current = new ArrayList<>();

        for (Observation e : observations) {
            Objects.requireNonNull(e);
            if (e.eventId() == null || e.eventId().isBlank()
                    || e.amount() == null
                    || e.amount().signum() < 0
                    || e.channel() == null || e.channel().isBlank()) {
                throw new IllegalArgumentException(
                    "Input validity/coverage not confirmed");
            }
            if (!seen.add(new ObservationKey(
                    e.period(), e.eventId()))) {
                throw new IllegalArgumentException(
                    "Duplicate logical event key");
            }
            if ("BASE".equals(e.period())) {
                reference.add(e);
            } else if ("CURRENT".equals(e.period())) {
                current.add(e);
            } else {
                throw new IllegalArgumentException(
                    "Unknown comparison period: " + e.period());
            }
        }

        if (reference.size() < minRowsPerPeriod
                || current.size() < minRowsPerPeriod) {
            throw new IllegalStateException(
                "NOT_EVALUATED_INSUFFICIENT_SAMPLE");
        }

        Map<String, Long> baseAmount = amountCounts(reference);
        Map<String, Long> currAmount = amountCounts(current);
        Map<String, Long> baseChannels = channelCounts(reference);
        Map<String, Long> currChannels = channelCounts(current);

        Set<String> unionChannels = new TreeSet<>();
        unionChannels.addAll(baseChannels.keySet());
        unionChannels.addAll(currChannels.keySet());

        DimensionResult amountResult = compareCounts(
            "AMOUNT_BIN", AMOUNT_BINS, baseAmount, currAmount,
            reference.size(), current.size());
        DimensionResult channelResult = compareCounts(
            "CHANNEL", new ArrayList<>(unionChannels),
            baseChannels, currChannels,
            reference.size(), current.size());

        return new Report(
            reference.size(), current.size(),
            mean(reference), mean(current),
            percentile(reference, HALF),
            percentile(current, HALF),
            percentile(reference, new BigDecimal("0.9")),
            percentile(current, new BigDecimal("0.9")),
            amountResult, channelResult);
    }
}
```

### 10.2. Running the golden dataset in Java

```java
import java.math.BigDecimal;
import java.util.List;

class DistributionDriftDemo {
    static DistributionDriftAnalyzer.Observation row(
        String period, String eventId,
        String amount, String channel
    ) {
        return new DistributionDriftAnalyzer.Observation(
            period, eventId, new BigDecimal(amount), channel);
    }

    public static void main(String[] args) {
        var data = List.of(
            row("BASE","B01","50","WEB"),
            row("BASE","B02","60","WEB"),
            row("BASE","B03","70","WEB"),
            row("BASE","B04","80","WEB"),
            row("BASE","B05","90","WEB"),
            row("BASE","B06","95","WEB"),
            row("BASE","B07","100","APP"),
            row("BASE","B08","110","APP"),
            row("BASE","B09","120","APP"),
            row("BASE","B10","130","APP"),
            row("BASE","B11","210","STORE"),
            row("BASE","B12","220","STORE"),
            row("CURRENT","C01","50","WEB"),
            row("CURRENT","C02","60","WEB"),
            row("CURRENT","C03","100","WEB"),
            row("CURRENT","C04","105","APP"),
            row("CURRENT","C05","110","APP"),
            row("CURRENT","C06","130","APP"),
            row("CURRENT","C07","205","STORE"),
            row("CURRENT","C08","220","STORE"),
            row("CURRENT","C09","240","STORE"),
            row("CURRENT","C10","260","STORE"),
            row("CURRENT","C11","300","PARTNER"),
            row("CURRENT","C12","350","PARTNER")
        );
        var report = DistributionDriftAnalyzer.analyze(data, 12);

        System.out.println(report.referenceMean());
        // 111.25
        System.out.println(report.currentMean());
        // 177.5
        System.out.println(report.referenceMedian());
        // 97.5
        System.out.println(report.currentMedian());
        // 167.5
        System.out.println(report.referenceP90());
        // 202
        System.out.println(report.currentP90());
        // 296

        System.out.println(report.amount().tvd());
        // approx 0.333333...
        System.out.println(report.amount().rawPsi());
        // approx 0.732408...
        System.out.println(report.channel().tvd());
        // approx 0.333333...
        System.out.println(report.channel().psiStatus());
        // PSI_UNDEFINED_ZERO_SHARE
        report.channel().buckets().forEach(System.out::println);
        // PARTNER: referenceCount=0, currentCount=2,
        // newlyObserved=true.
    }
}
```

### 10.3. Scope and limitations of the Java example

1. **Period-scoped keys:** `ObservationKey(period,eventId)` avoids treating `B01` from the prior period as the same receipt as `C01` in the next period. In a real system, include `source`, `tenant`, and `eventType` when IDs are only unique within those scopes.
2. **BigDecimal for monetary values:** `amount` is kept exact in decimal; do not cast all monetary amounts to `double` when binning or computing mean/percentiles. PSI uses `Math.log` and `double` for the **statistical index**, not to modify amounts.
3. **Same bins across both periods:** `AMOUNT_BINS` is fixed in the example code. Production should load from `bin_spec_version` instead of hardcoding in multiple places.
4. **New categories:** `TreeSet` takes the union of labels across both periods; `PARTNER` has 0 count in baseline, is still included in TVD, and is marked newly observed.
5. **Zero/low sample counts:** the code refuses to score. Production should record `NOT_EVALUATED / INSUFFICIENT_SAMPLE` and coverage, rather than letting a job exception turn into "no drift".
6. **PSI results:** if a bucket appears on only one side, set `rawPsi=null` and `psiStatus=PSI_UNDEFINED_ZERO_SHARE`. If both sides are zero, that term is treated as 0; it does not produce an infinite PSI.
7. **SQL/Java parity:** golden tests must compare bin boundaries 100/200, shares, TVD, and PSI with appropriate tolerance due to representation differences between SQL `numeric` and Java `BigDecimal`/`double`. Do not compare formatted number strings and call it a mathematical test.
8. **No missing values in demo:** the function rejects nulls; production must measure missing/invalid rates concurrently over the expected population before running the eligible analyzer.
9. **Do not infer correctness automatically:** `tvd=0.3333` or `psi≈0.7324` is only a quantitative result; source/manifest/business evidence is required to decide between a bug and a baseline update.

### 10.4. Mandatory tests to avoid false drift

| Test | Expectation |
|---|---|
| Shuffle the order of the 24 rows. | Mean, bins, TVD, and PSI remain unchanged. |
| Change `C03` amount from 100 to 99. | C03 moves from MID to LOW; boundary behavior verified. |
| Change `C07` amount from 205 to 200. | Remains in HIGH because lower bound is inclusive. |
| Add a retry receipt for C11 with the same event ID. | Fails preflight as duplicate; does not inflate PARTNER share before dedupe. |
| Current is missing amount on C11. | Input/coverage FAIL or NOT_EVALUATED per contract; never silently counted into bucket 0. |
| Current introduces category `NEW_PARTNER`. | New bucket added to union, raw PSI is not finite, category is not dropped. |
| Baseline or current has zero events. | `NOT_EVALUATED_INSUFFICIENT_SAMPLE`, never returns TVD=0. |
| Change taxonomy without mapping version. | Do not certify drift; require locking taxonomy version. |
| Two periods have identical bucket shares but amounts inside bins shift substantially. | Histogram TVD can be 0; also compare median/quantiles/KS/Wasserstein to detect it. |

## 11. KPIs and drift evaluation require the right denominators

A good distribution dashboard separates **input quality**, **coverage**, **statistical shift**, and **business investigation outcomes**.

| KPI | Numerator or formula | Denominator / scope | Question answered |
|---|---|---|---|
| **Event presence** | Expected events with a logical record | Expected event IDs from manifest | Did we receive all data? |
| **Numeric evaluation coverage** | Expected events with valid amount included in histogram | Expected events subject to the rule | Can the amount dimension be evaluated? |
| **Categorical evaluation coverage** | Expected events with valid category or policy missing bucket | Expected events subject to the rule | Are channels sufficiently measured? |
| **Mean/median/P90 shift** | Current mean, median, P90 minus reference | Eligible events per period | How much did numeric values shift? |
| **Numeric TVD** | `½ Σ ABS(p_i − q_i)` over numeric bins | Same bins, finalized shares | How much did the histogram shift? |
| **Categorical TVD** | `½ Σ ABS(p_i − q_i)` over category union | Same taxonomy, finalized shares | How did the label mix change? |
| **Raw/smoothed PSI** | PSI formula and zero/smoothing policy | Same bins/category policy and version | Is drift measurable via PSI? |
| **New-category share** | Current events in categories absent from baseline | Current categorical eligible events | How significant are newly seen labels? |
| **Unknown-category rate** | Categories violating active taxonomy | Rows subject to channel check | Are there invalid categorical values? |
| **Drift review backlog** | Flagged comparisons without owner disposition | Flagged comparisons requiring review | What is investigation throughput and SLA? |
| **Baseline readiness** | Segments with approved baseline and sufficient data | Expected segments to monitor | On how many segments can the detector run? |

### 11.1. Three denominators that do not replace one another

Suppose in one day:

```text
Expected by manifest:       1,000 logical events
Received:                     900 logical events
Valid amount input:           850 logical events
Valid channel input:          880 logical events
```

Then:

- Event presence `= 900/1000 = 90%`.
- Numeric eligibility within observed `= 850/900 ≈ 94.44%`.
- Numeric evaluation coverage on expected `= 850/1000 = 85%`, **if** all 850 were actually evaluated.
- Categorical evaluation coverage on expected `= 880/1000 = 88%`, **if** all 880 were actually evaluated.

The two TVD numbers on the 850/880 eligible sets **do not tell you how the missing 100/1,000 events are distributed**. If missing data is concentrated in one channel, observed drift may be **selection bias**. Therefore, place coverage metrics right next to drift metrics.

### 11.2. Descriptive indicators differ from quality rule PASS/FAIL

| Component | Suggested state | Meaning |
|---|---|---|
| Input quality | `PASS / FAIL / NOT_EVALUATED` | Violates numeric, currency, taxonomy, or key contracts. |
| Comparison eligibility | `ELIGIBLE / NOT_EVALUATED` | Are both snapshots/baselines eligible for comparison? |
| Drift signal | `NOT_FLAGGED / DRIFT_FLAGGED / NOT_EVALUATED` | Did the metric exceed a policy threshold? |
| Business disposition | `VERIFIED_SHIFT / PIPELINE_DEFECT / REVIEW_PENDING / INCONCLUSIVE` | Investigation conclusion on root cause. |
| Publish gate | `ALLOW / PROVISIONAL / HOLD / BLOCK` | Decision on whether results can be published. |

**Do not automatically turn `DRIFT_FLAGGED` into "data error"** when evidence is lacking. Conversely, `DRIFT_NOT_FLAGGED` does not guarantee accuracy: if every value is mis-mapped yet stays in the same bins, the histogram can remain unchanged.

### 11.3. Calibration: choosing thresholds after understanding noise

No single set of PSI/TVD thresholds fits every system. A sales pipeline with 12 transactions differs from a payment system with millions of transactions per day. You should:

1. Backtest across **multiple equivalent historical period pairs** with known causes of change.
2. Measure the distribution of TVD/PSI when data is judged stable; inspect the false alert rate.
3. Set `min_sample_count` and `min_reference_count` per segment and impact tier.
4. Compare only within the same seasonality/calendar, source type, and taxonomy/binning version.
5. Distinguish **drift effect size** from **statistical significance**. Large sample sizes make tiny differences statistically significant but operationally trivial; small sample sizes yield large differences with weak conclusions.
6. When continuously monitoring hundreds of segments, account for **multiple testing** and alert throttling/aggregation policies.
7. Record `metric_version`, `threshold_version`, and effective period; never change thresholds mid-batch and compare results inconsistently.

In the 12+12 example, `TVD=0.3333` and `PSI≈0.7324` are enough to **see the shift in the count table**; they are not enough to conclude a data error, a permanent change, or causality.

## 12. Quality gate, root-cause investigation, and operations

```mermaid
flowchart TD
    A["Two snapshots + manifest + baseline registry"] --> B["Preflight: keys, version, schema, coverage"]
    B --> C{"Snapshots valid and complete?"}
    C -->|No| D["NOT_EVALUATED + inspect source/watermark"]
    C -->|Yes| E["Freeze bins, taxonomy, and baseline version"]
    E --> F["Numeric/categorical profiles + TVD/PSI"]
    F --> G{"Drift flagged?"}
    G -->|No| H["Record metrics + continue other DQ rules"]
    G -->|Yes| I["Review segment/mix/schema/campaign"]
    I --> J{"Evidence of root cause?"}
    J -->|Source/pipeline bug| K["BLOCK/QUARANTINE + fix + replay"]
    J -->|Valid shift| L["VERIFIED_SHIFT + preserve history"]
    J -->|Unclear| M["REVIEW_PENDING or PROVISIONAL"]
    D --> N["Metrics + alerts + owner"]
    H --> N
    K --> N
    L --> N
    M --> N
```

### 12.1. Specific scenarios

| Signal | What NOT to do | Correct evidence/action |
|---|---|---|
| Event count did not drop, but WEB share fell. | Conclude no data loss because total is unchanged. | Compare expected IDs/partitions by channel; inspect queue lag, schema, and duplicates. |
| PARTNER appears as new. | Automatically tag INVALID_CHANNEL or grant unconditional PASS. | Check taxonomy effective date, new source, and production authorization. |
| Amount histogram shifts upward sharply. | Cap all high amounts to 200 to match baseline. | Check currency/unit, campaigns, product mix, invoices, and source release. |
| Raw PSI cannot be computed because p=0. | Force PSI=0 or drop the new category. | Report `PSI_UNDEFINED_ZERO_SHARE`; use TVD or versioned smoothing. |
| PSI rises, but current has only 10 rows. | Block all rows for exceeding a hard threshold. | Mark `NOT_EVALUATED_INSUFFICIENT_SAMPLE` or review with low confidence. |
| TVD drops after enabling a data filter. | Claim the pipeline fixed data quality. | Check whether the filter dropped valid events or reduced coverage. |
| Histograms match, but means differ. | Report no change because TVD=0. | Compare quantiles/mean, finer bins, or Wasserstein distance. |
| Drift flags spike after channel codes change. | Retrain the baseline immediately. | Check old/new taxonomy mapping, normalizer version, and source schema. |

### 12.2. When should publishing be blocked?

This depends on **data criticality and business rules**:

- **BLOCK** when schema is skewed, currency units are wrong, keys are duplicated unresolved, snapshots have severe gaps, or there is clear input contract FAIL impacting financial data.
- **HOLD/QUARANTINE** partitions/segments with confirmed errors, preserving raw data, lineage, and downstream impact.
- **PROVISIONAL** for drift comparisons with strong signals under investigation, if consumers accept preliminary data and understand the confidence label.
- **ALLOW + WATCH** when there is evidence of a valid business shift and mandatory quality dimensions still pass.

Do not let a PSI threshold replace all other checks. A current dataset with **insufficient coverage** should be marked `NOT_EVALUATED` for drift, and the source-presence rule can `FAIL` after the arrival deadline. A verified valid shift should still keep its flag so users understand why KPIs changed.

### 12.3. Triage guided by three questions

**Question 1 — Is the input complete and valid?**

Check manifests, event IDs, batch counts, freshness/watermarks, timestamps, duplicates, unit mappings, and taxonomy. If data is incomplete, do not analyze drift as if both sets were complete.

**Question 2 — Where does the drift appear?**

Compare amount histograms, category shares, mean/median/P90, channel-specific metrics, new groups, and missing rates. Separate mix shifts from within-segment changes.

**Question 3 — What does the drift mean for consumers?**

Cross-check new products, campaigns, pricing policies, source changes, or accounting records. If defective, identify where to fix; if a valid shift, approve a new baseline version when appropriate. Document scope and publish decisions.

## 13. Audit, replay, and trend tracking

### 13.1. Minimum metadata for a comparison

```text
run_id / comparison_id / source_system / tenant_id
reference_snapshot_id / current_snapshot_id
reference_start_at / reference_end_at / current_start_at / current_end_at
as_of / knowledge_cutoff / evaluated_at
event_type / currency / amount_unit / channel_taxonomy_version
baseline_version / bin_spec_version / metric_version / rule_version
expected_reference_n / observed_reference_n / eligible_reference_n
expected_current_n / observed_current_n / eligible_current_n
numeric_bin_edges / category_mapping_version
reference_buckets / current_buckets / missing_bucket_policy
mean / median / quantiles / tvd / psi / psi_status
min_sample_count / threshold_version / drift_flag / reason_code
business_disposition / evidence_reference / reviewer / reviewed_at
data_lineage_reference / raw_snapshot_reference / replay_parent_run
```

For sensitive data, store **safe aggregates** and permissioned references; never expose customer lists, phone numbers, or raw documents on public dashboards. Govern access and retention according to data policy.

### 13.2. Two types of reruns

- **Reproduce:** use the exact same raw snapshot, expected manifest, `knowledge_cutoff`, baseline/version, bin edges, taxonomy, sample eligibility, and threshold policy to regenerate published numbers.
- **Re-evaluate:** when late data arrives, schemas are fixed, taxonomy or baseline is re-approved, or valid corrections appear, create a **new comparison run/version**, storing result diffs and consumer impact.

For example, if CURRENT is missing a WEB partition at 10:00 but receives it by 11:00, the 10:00 drift result is a **snapshot of an incomplete source**. After data arrives, you can re-evaluate with a new cutoff; never silently overwrite old audit records and claim the initial alert "never existed".

### 13.3. Recommended dashboard charts

| Chart | Axis / dimension | Mandatory accompanying metadata |
|---|---|---|
| Numeric distribution over time | Share histogram over fixed bins. | Bin spec/version, eligible count, missing rate. |
| Mean/median/P90 trends | Periods on the same business calendar. | Sample size, currency, cutoff, and segment. |
| Channel share evolution | WEB/APP/STORE/PARTNER by snapshot. | Taxonomy version, unknown/missing share. |
| Numeric & categorical TVD | Two separate time series. | Reference version, minimum sample, status. |
| PSI and PSI status | Finite value or explicit `N/A`. | Zero/smoothing convention, bin count, versioned threshold. |
| Coverage & freshness | Expected/observed/eligible by source. | Manifest, watermark, batch age, SLA. |
| Review backlog and outcomes | Flag counts, verified valid shifts, pipeline defects. | Owner, impact, approval, SLA, and incident age. |

Numeric TVD over a three-bin histogram and categorical TVD over channel should not be merged into an arbitrary weighted "health" score without stakeholder approval; both share the same name but measure different objects.

## 14. Practice exercises

All exercises use the two 12-transaction periods from Section 3, uniform currency units, and three fixed bins: `[0,100)`, `[100,200)`, `[200,+∞)`. There are no nulls, duplicates, or data errors in the training dataset unless an exercise **explicitly specifies a change**.

### Exercise 1 — Describing and comparing numeric distributions

1. Compute `COUNT`, `MIN`, `MAX`, `AVG`, `MEDIAN`, and `P90` for each period. For P90, use linear interpolation matching PostgreSQL `percentile_cont`.
2. Assign each amount to the three bins and compute counts/shares for both periods.
3. Compute `TVD(amount)`. What range does it lie in, and does it prove data is faulty by itself?
4. Compute `PSI(amount)` using natural log. Does any bucket have zero probability in this dataset?
5. If an amount is **100**, does it belong to LOW or MID? Does **200** belong to MID or HIGH?
6. If you only check the mean without checking the histogram and median, what kinds of shifts can you miss?
7. Change `C03` from 100 to 99. How do the LOW/MID bins change, and which metrics must be recomputed?

### Exercise 2 — Categorical distribution and new categories

1. Count WEB/APP/STORE/PARTNER in both periods and compute shares.
2. Compute `TVD(channel)` over the **union of all labels**. If you only `INNER JOIN` labels present in both periods, where does the result go wrong?
3. Why does `PSI_RAW(channel)` have no finite value under the log formula?
4. Compute the **newly observed category share** of PARTNER in current.
5. With smoothing `α=0.5` and `K=4` labels, write the formula and the smoothed probabilities of PARTNER in baseline and current. Can you still call that "raw PSI"?
6. If `WEB2` appears in current, yet the new taxonomy version declares `WEB2` is a rename of `WEB`, what must be done before treating it as drift?
7. If three new `channel IS NULL` rows appear in current, which bucket should they enter, and which completeness metric must accompany them?

### Exercise 3 — SQL and Java 17

1. Run the `WITH sample(period, event_id, amount, channel) AS (...)` query in Section 7 and verify **seven bucket rows**.
2. Compare `tvd_total` between `AMOUNT_BIN` and `CHANNEL`; they are equal in this example, so can we infer both variables shifted for the same reason?
3. Run `DistributionDriftAnalyzer.analyze(data,12)` and reconcile mean, median, P90, TVD, and PSI against PostgreSQL.
4. Shuffle the order of `List<Observation>` and rerun. Do the histogram and metrics change?
5. Add a row with the same `(period,eventId)` as C11 but amount 900. Should the system automatically apply `DISTINCT` before computing?
6. Supply a `NULL` amount in one current row; how does the Java code react, and what DQ outcomes must a production pipeline record?
7. Suppose current has only 8 logical events and `minRowsPerPeriod=12`; why must it not return `TVD=0`?

### Exercise 4 — Denominators and evaluation conditions

Another stream has:

```text
Expected current logical events: 20
Observed logical events:         16
Eligible amount events:          14
Eligible channel events:         15
```

1. Compute event presence, numeric eligibility on observed, numeric evaluation coverage on expected, and categorical evaluation coverage on expected.
2. Can you use the histogram of the 14 amounts alone to conclude that **all 20 expected events have no drift**?
3. If observed count grows from 16 to 20 due to late-arriving data, why must you freeze `knowledge_cutoff` and store a new comparison run?
4. If the 16 observed rows contain two unresolved duplicate event IDs, are there truly 16 logical events?
5. State the impact of losing an entire WEB partition in current; is a total `COUNT(*)` of 12 enough to rule out data loss?

### Exercise 5 — Investigating distribution shifts

The business team launched the PARTNER channel while the ingestion team detected some failed WEB message retries. The amount chart shows the mean rising from 111.25 to 177.50 and P90 rising from 202 to 296.

1. State **two valid business hypotheses** and **two data-defect hypotheses** that could explain the numbers.
2. What evidence should be checked before deciding to change the baseline?
3. Why should amount be examined per channel rather than only globally?
4. If PARTNER is a valid new source with only two rows, should you immediately create a separate baseline and treat `TVD(PARTNER)=0` as certification of stability?
5. If amounts jump **uniformly by 1,000x** in a period, why must you check currency units before retraining the baseline?
6. Distinguish input distribution shift `P(X)` from concept drift `P(Y|X)`. What additional evidence is needed to conclude concept drift?

### Exercise 6 — KPIs, quality gates, and auditing

Design a rule catalog with:

- `rule_id` and `rule_version` per dimension;
- `baseline_version`, `bin_spec_version`, `taxonomy_version`;
- `min_reference_count`, `min_current_count`;
- `metric_name`, `threshold_version`, `warning_threshold`;
- `missing_policy`, `zero_share_psi_policy`, `owner`;
- `snapshot_cutoff`, `knowledge_cutoff`, `review_status`.

Answer:

1. When do you return `NOT_EVALUATED` instead of `DRIFT_NOT_FLAGGED`?
2. Should publishing be blocked solely because PSI exceeds a rule-of-thumb threshold like 0.25?
3. When a new channel is approved, how do you still preserve drift evidence and the rationale for not classifying it as a data defect?
4. When retries or taxonomy mappings are fixed, how do you rerun without losing comparison history?
5. Propose three dashboard alerts separating **coverage**, **drift signal**, and **review backlog**.

## 15. Answers and solutions

### 15.1. Exercise 1 — Amount

| Statistic | Baseline | Current |
|---|---:|---:|
| Count | 12 | 12 |
| Min/Max | 50 / 220 | 50 / 350 |
| Mean | 111.25 | 177.50 |
| Median | 97.50 | 167.50 |
| P90 | 202 | 296 |

Histogram:

| Interval | Baseline count/share | Current count/share |
|---|---|---|
| `[0,100)` | `6/12 = 50%` | `2/12 ≈ 16.67%` |
| `[100,200)` | `4/12 ≈ 33.33%` | `4/12 ≈ 33.33%` |
| `[200,+∞)` | `2/12 ≈ 16.67%` | `6/12 = 50%` |

\[
\mathrm{TVD}=0.5
\left(\tfrac13+0+\tfrac13\right)
=\tfrac13\approx0.3333
\]

\[
\mathrm{PSI}
=\left(-\tfrac13\right)\ln(\tfrac13)
+\left(\tfrac13\right)\ln(3)
=\tfrac23\ln3\approx0.7324
\]

All three bins have positive shares in both periods, so raw PSI is finite. `100` goes into MID and `200` goes into HIGH. If C03 changes from 100 to 99, current becomes LOW 3, MID 3, HIGH 6; all metrics depending on current values/bins must be recomputed (mean, median/quantiles if affected, TVD, PSI, etc.). The result does not prove a data defect on its own.

### 15.2. Exercise 2 — Channel and zero share

| Channel | Reference share | Current share |
|---|---:|---:|
| WEB | 6/12 = 50% | 3/12 = 25% |
| APP | 4/12 ≈ 33.33% | 3/12 = 25% |
| STORE | 2/12 ≈ 16.67% | 4/12 ≈ 33.33% |
| PARTNER | 0 | 2/12 ≈ 16.67% |

\[
\mathrm{TVD}
=\tfrac12\left(\tfrac14+\tfrac1{12}
+\tfrac16+\tfrac16\right)
=\tfrac13\approx0.3333
\]

If you only `INNER JOIN` categories present in both periods, **PARTNER is dropped from the bucket set** and one side's shares no longer represent the full population; TVD/PSI results become wrong or incomplete. With `p_{\text{PARTNER}}=0` and `q_{\text{PARTNER}}>0`, `\ln(q/p)` is not finite. Report `PSI_RAW=N/A` instead of dropping the bucket.

The newly observed share of PARTNER in current is **`2/12 ≈ 16.67%`**. With `α=0.5` and `K=4`:

\[
p'_{\mathrm{PARTNER}}
=\frac{0+0.5}{12+0.5(4)}
=\frac{0.5}{14}\approx0.03571
\]

\[
q'_{\mathrm{PARTNER}}
=\frac{2+0.5}{12+0.5(4)}
=\frac{2.5}{14}\approx0.17857
\]

These are **smoothed shares**, so the PSI result must be labeled `PSI_SMOOTHED` with `α, K, taxonomy` and version, not raw data PSI. If `WEB2` is a new name with an approved mapping to WEB, compare on the common taxonomy before flagging a new label. Three null rows belong to a **statistical missing bucket** if policy permits; simultaneously, the completeness rate must report the missing count. Do not assign those rows to a real `UNKNOWN` channel.

### 15.3. Exercise 3 — SQL and Java reconciliation

SQL returns **7 buckets**: 3 amount, 4 channel. Both dimensions have TVD ≈0.3333 **because the shares happen to yield the same sum of differences**, which does not prove a shared root cause. Mean/median/P90 from SQL and Java match within approved precision; `PSI(amount) ≈0.7324`, while `PSI(channel)` is not finite without smoothing.

Shuffling the input does not change results because counts aggregate by period and bucket keys. Adding a row with C11's event ID and amount 900 creates a **duplicate logical key**: you must not run `DISTINCT` and proceed; verify whether it is a retry, revision, or conflict, and if conflicting, mark the affected slice `NOT_EVALUATED` and quarantine. Null `amount` requires completeness rules and numeric eligibility/coverage; the Java example throws a preflight exception, while orchestration records the DQ outcome. When current has only 8 events against `min=12`, there is no basis to report `TVD=0`; record `NOT_EVALUATED_INSUFFICIENT_SAMPLE`.

### 15.4. Exercise 4 — Denominators and time

With expected 20, observed 16, numeric eligible 14, categorical eligible 15:

| KPI | Calculation | Result |
|---|---|---:|
| Event presence | `16/20` | **80%** |
| Numeric eligibility on observed | `14/16` | **87.50%** |
| Numeric coverage on expected | `14/20` | **70%** |
| Categorical coverage on expected | `15/20` | **75%** |

A histogram of 14 points only describes the eligible subset; **it cannot certify that all 20 expected events have no drift**. When late data arrives, lock the `knowledge_cutoff` of the first run and create a new run; do not overwrite the old result. If the 16 observed rows contain two unresolved duplicate event IDs, verify how many valid logical events actually exist instead of assuming 16. Equal total counts do not rule out defects when missing events in one group offset extra events in another.

### 15.5. Exercise 5 — Finding root causes

Two valid business hypotheses: **launching the PARTNER channel** and **a product-mix or campaign shift causing larger transactions**. Two defect hypotheses: **partial loss of WEB orders** or **duplication/mis-slicing of STORE/PARTNER data** (also check currency unit errors). Evidence includes manifests, expected IDs, queue lag, source releases, taxonomy effective dates, campaigns, orders/ledgers, and per-channel distributions.

Because PARTNER has only two rows and no in-channel baseline, the appropriate conclusion is `NEW_SEGMENT_NO_BASELINE`/review rather than setting TVD to 0 or certifying stability. All amounts jumping 1,000x uniformly points to a scale/unit bug; check schema and reconciliation **before** changing the baseline. A change in `P(X)` does not automatically mean the predictive relationship `P(Y|X)` changed; concluding concept drift requires labels/outcomes and controlled relationship analysis.

### 15.6. Exercise 6 — Quality gates and run versions

Return `NOT_EVALUATED` when snapshots are unfinalized, manifests are missing, baselines are unapproved, sample size is low, bins/taxonomy are incompatible, input duplicates are unresolved, or units are suspect. Do **not** automatically block publishing just because PSI exceeds a heuristic threshold; calibrate and assess impact. When a new category is valid, preserve `DRIFT_FLAGGED` and `VERIFIED_BUSINESS_SHIFT` as **two orthogonal facts**: a shift occurred, and no confirmed data defect was found.

Rerunning with a new snapshot/cutoff or fixed taxonomy must record `comparison_run_id`, `baseline_version`, `metric_version`, `taxonomy_version`, `reason_code`, and link to the prior run. Three typical alerts: (1) **presence/eligibility coverage** drop; (2) numeric/categorical **TVD or PSI** spike by segment with sufficient samples; (3) **REVIEW_PENDING** breaching SLA or growing backlog.

## 16. Distribution and drift analysis checklist in DATA_QUALITY

1. **Select the right populations:** define expected, observed, and eligible separately via manifests and snapshots.
2. **Lock the grain:** one logical event per key within the run, resolving retries/CDC without duplicating records.
3. **Fix the scope:** source, tenant, business calendar, event type, currency, amount unit, segment, and knowledge cutoff.
4. **Preflight the data:** check completeness, validity, uniqueness, required accuracy/consistency, and timeliness before scoring drift.
5. **Authoritative baseline:** approved, sufficient samples, closed time window, and free of data errors/leakage.
6. **Multi-angle numeric distribution:** min/max, mean, median, quantiles, histogram, missingness, and out-of-domain values.
7. **Fixed bins:** reuse versioned boundaries across reference and current with explicit half-open intervals.
8. **Complete categorical distribution:** frequency, share, new/retired categories, missing, unknown, and taxonomy version.
9. **Compute TVD accurately:** use the bucket union and unrounded shares; never drop single-sided categories.
10. **PSI with a zero policy:** raw PSI is N/A if a bucket exists on only one side; use versioned smoothing with `α/K/version` if approved.
11. **Do not idolize thresholds:** alerts depend on sample size, seasonality, effect size, uncertainty, and business impact.
12. **Decompose sources of change:** mix shift, within-segment shift, new source, mapping error, or late-arriving data.
13. **Do not infer data defects from drift alone:** require invoices/ledgers, taxonomy registry, source reconciliation, and owner review.
14. **Measure coverage and KPIs with right denominators:** expected denominator for input quality; eligible population for drift metrics.
15. **Context-aware quality gate:** BLOCK severe input errors, review unexplained drift, and allow verified shifts per policy.
16. **Audit and replay:** store raw references, bins, baseline, metric/rule versions, cutoffs, evidence, and before/after results.

**Key takeaway:** **Numeric distributions** reveal value shapes and magnitudes; **categorical distributions** reveal label composition; **distribution drift** quantifies how much the current period differs from the reference period. A large TVD or PSI is a **signal to investigate**, not automatic proof of bad data. Only by checking the full expected population, using fixed bins/taxonomy/baseline, distinguishing business changes from pipeline bugs, and versioning results can a **DATA_QUALITY** system reliably and explainably monitor drift in SQL and Java.
