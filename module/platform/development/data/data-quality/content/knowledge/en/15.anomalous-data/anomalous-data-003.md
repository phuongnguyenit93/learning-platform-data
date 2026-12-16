# Detecting Anomalies Using Quantiles and Interquartile Range

In one day, most website orders fall around **90–170 thousand VND**, yet a **550 thousand VND** order appears. In the physical store channel, most orders are **950–1,200 thousand VND**, yet a **1,900 thousand VND** order appears. Are these two large transactions worth investigating? If you pool all channels and apply a single global threshold, the answer can differ completely from comparing each transaction against its peer group.

**Quantiles** and the **interquartile range (IQR)** are useful data profiling tools for **detecting unusual values** without directly relying on the mean and standard deviation. This method is easy to explain, straightforward to implement in SQL/Java, and suitable for building data quality rules. However, **a value exceeding an IQR fence is not automatically defective data**: it could be a legitimate VIP transaction, a promotional campaign, a unit-entry mistake, duplicated revenue, or a genuine shift in the distribution.

This lesson belongs to the **Anomalous Data** chapter in the **DATA_QUALITY** module. Learners practice everything from selecting the observation set, computing Q1–Q2–Q3, constructing Tukey fences, detecting out-of-range values, segmenting appropriately, and handling invalid data to measuring coverage and designing investigation workflows using **PostgreSQL and Java 17**. The goal of the entire module is assessing **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than merely catching a large number or bad format.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the **25th percentile, 50th percentile (median), and 75th percentile**, and how quantiles depend on interpolation methods and datasets.
2. Compute \(\mathrm{IQR}=Q_3-Q_1\), **lower/upper fences** using multiplier \(k\), and distinguish outliers from invalid values.
3. Use PostgreSQL's **`PERCENTILE_CONT`** and **`PERCENTILE_DISC`**, understanding why the two functions can return different results.
4. Compute thresholds and score anomalies by **business group, day/time window, cohort, and data version**, avoiding mixing incompatible distributions.
5. Classify `IN_RANGE`, `IQR_OUTLIER`, `MISSING_VALUE`, `INVALID_VALUE`, `UNKNOWN_INSUFFICIENT_BASELINE`, and `REVIEW_ZERO_IQR`.
6. Practice on an example with **24 input rows, 22 eligible rows, and 2 outliers**, verifying with PostgreSQL and Java 17.
7. Measure **anomaly rate, evaluation coverage, alert precision**, and the consequences of missed errors, without confusing the flagged rate with the actual defective-data rate.
8. Design a pipeline of detect → preserve evidence → verify → fix/backfill → versioned re-evaluation, avoiding auto-deleting or overwriting unusual values.

## 2. Statistical Anomalies Differ From Data Quality Defects

Suppose the `amount_vnd` field in an order has the value 5,000,000 VND while most orders are around 100,000 VND.

| Question | Check | What Can Be Concluded? |
|---|---|---|
| Is the value numeric? | Schema/type, parse | **Validity** of representation |
| Is the value negative, null, or over a hard limit? | Domain rule, `CHECK` | **Validity** of domain |
| Does the value differ from the usual distribution? | IQR, quantiles, MAD, historical stats | **Anomaly candidate** requiring investigation |
| Does the value match documents/authoritative source? | Invoice, ledger, transaction-source reconciliation | **Accuracy** after verification |
| Was it recorded twice? | Business key, idempotency | **Uniqueness** |
| Did it occur due to late pipeline arrival/retroactive update? | Event time, ingestion time, CDC | **Timeliness/consistency** |

**Do not equate `IQR_OUTLIER` with `INVALID_VALUE` or `ACCURACY_FAIL`.** IQR tells you an observation sits far from the center of the **baseline distribution**, without knowing the business truth of that observation.

For example: an order with `amount_vnd=-25,000` in a sales dataset whose contract requires `amount_vnd>0` is a **domain error** that must be handled before computing quantiles. Conversely, `amount_vnd=1,900,000` may be **valid** despite being rare. Supporting documents and context must be checked before making corrections.

## 3. Quantiles Q1, Median Q2, Q3

For an ascending sorted sequence, the quantile \(Q_p\) marks the split point of the distribution at proportion \(p\).

- **Q1 / P25:** 25th percentile.
- **Q2 / P50 / median:** 50th percentile.
- **Q3 / P75:** 75th percentile.

When a quantile does not land squarely on a single element, the result depends on the **calculation convention**. In this lesson, we use **linear interpolation like PostgreSQL's `PERCENTILE_CONT`**. Given \(n\) valid ascending values \(x_1\le \ldots\le x_n\), define:

\[
h=1+(n-1)p,\qquad i=\lfloor h\rfloor,\qquad \alpha=h-i.
\]

When \(h\) is non-integer:

\[
Q_p = x_i+\alpha(x_{i+1}-x_i).
\]

If \(h\) is an integer, then \(Q_p=x_h\). This formula applies for \(n\ge1\); for \(n=1\), every quantile equals the single value, yet **there is insufficient data to infer a reliable anomaly threshold**.

### 3.1. Interpolation Example

Sequence \([10,20,30,100]\), \(n=4\).

- \(Q_1\): \(h=1+3(0.25)=1.75\), so \(10+0.75(20-10)=17.5\).
- \(Q_2\): \(h=2.5\), so \(20+0.5(30-20)=25\).
- \(Q_3\): \(h=3.25\), so \(30+0.25(100-30)=47.5\).
- \(\mathrm{IQR}=47.5-17.5=30\).

These quantiles **do not have to be observed values**. That is a property of `PERCENTILE_CONT`, not an SQL bug. A four-element sequence illustrates interpolation, **and should not be used to set production thresholds immediately because the sample is too small**.

### 3.2. PERCENTILE_CONT vs. PERCENTILE_DISC

| PostgreSQL Function | How It Is Determined | Consequence |
|---|---|---|
| `PERCENTILE_CONT(p) WITHIN GROUP (ORDER BY x)` | Interpolates between observations when needed | The quantile may **not exist in the data** |
| `PERCENTILE_DISC(p) WITHIN GROUP (ORDER BY x)` | Selects the first observation whose cumulative proportion is at least \(p\) | The result **is an observed value** |
| `APPROX_PERCENTILE` or sketch algorithms (engine-dependent) | Approximates to save resources | Introduces error; method and tolerance must be documented |

For example, on \([10,20,30,100]\) at \(p=0.25\): `PERCENTILE_CONT` yields **17.5**, whereas `PERCENTILE_DISC` yields **10**. The two results can produce different IQR fences on small datasets or datasets with many repeated values. **Pick one method in the contract and version it**, rather than switching across pipelines and comparing KPIs directly.

## 4. Interquartile Range (IQR) and Tukey Fences

Interquartile range:

\[
\boxed{\mathrm{IQR}=Q_3-Q_1}
\]

It measures the spread of the **middle 50% of the data** by quantile definition, making it less sensitive to a few extreme values than **range = max−min**. A common rule, often called **Tukey fences**, is:

\[
L_k=Q_1-k\cdot\mathrm{IQR},\qquad
U_k=Q_3+k\cdot\mathrm{IQR}.
\]

Classifying a valid value \(x\):

\[
\mathrm{IQR\_OUTLIER}(x)
\iff x<L_k\ \lor\ x>U_k.
\]

**Right on the boundary** \(x=L_k\) or \(x=U_k\), the value is treated as **within range** under this strict comparison rule. Specify this explicitly because using `<=` or `>=` changes the flagged count.

| Multiplier \(k\) | Common Usage | Note |
|---|---|---|
| **1.5** | Screening unusual values, generating investigation candidates | Not a default defective-data threshold |
| **3** | Flagging further deviations against the same IQR baseline | Does not guarantee "critical" without business impact |
| **Custom business multiplier** | Tuned by risk, seasonality, product, source | Must be approved and validated via labels/holdout |

Factors 1.5 or 3 are **useful statistical conventions**, not absolute truths. In heavily right-skewed distributions, many high values may be business-valid; with near-constant values, IQR can be 0. You need **properly grouped baselines** and an exception-handling workflow.

### 4.1. In What Respects Is IQR More Robust Than the Mean?

Suppose 12 orders have normal values and one order is huge. That large value pulls the **mean** and **standard deviation** up noticeably; Q1/Q3 quantiles typically shift less when extreme points are few. Yet IQR **is not immune** to:

- Too small a sample size.
- Most records already being erroneous or mixed across wrong units.
- Multi-modal distributions.
- Data with many tied values (\(\mathrm{IQR}=0\)).
- The entire population shifting simultaneously (distribution drift).

Thus, "robust" means **less sensitive under specific conditions**, not always right.

## 5. Evaluation Contract Before Computing IQR

A usable rule in DATA_QUALITY must answer **who is being compared to whom**:

| Component | Illustrative Specification |
|---|---|
| `rule_id/version` | `dq.orders.amount_iqr.v1` |
| **Grain** | One valid order with unique `order_id` per source |
| **Attribute** | `amount_kvnd`: value in **thousands of VND** |
| **Time** | `business_date=2026-12-09`, timezone `Asia/Ho_Chi_Minh` |
| **Snapshot** | Data received before `evaluated_at=2026-12-10T12:00:00+07:00` |
| **Comparison groups** | `channel`: WEB and STORE |
| **Eligibility** | Only amounts **non-NULL and >0**, sharing the same revenue definition |
| **Method** | `PERCENTILE_CONT` 0.25 and 0.75 |
| **Threshold** | \(k=1.5\), comparing `x<L` or `x>U` |
| **Minimum size** | \(n\ge8\) **for this example only** |
| **Zero IQR** | `REVIEW_ZERO_IQR` instead of auto-PASS |
| **Outcomes** | IN_RANGE, IQR_OUTLIER, MISSING_VALUE, INVALID_VALUE, UNKNOWN_INSUFFICIENT_BASELINE, REVIEW_ZERO_IQR |
| **Workflow** | Flag → reconcile documents/source → verify → versioned correction with evidence |
| **Owner** | Team accountable for order data and data quality |

**A minimum sample size of 8 is not a universal statistical standard.** It merely allows this example to run cleanly. In operations, minimum size must be decided based on **quantile stability, false-alarm rate, seasonality, and subgroup scale**, paired with valid fallbacks.

### 5.1. Windows and "As-Of" Matter as Much as Thresholds

A detection at 10:00 today must rely on **data the system was permitted to know at 10:00**, not accidentally pull a correction arriving at 16:00 to retroactively judge the initial result. Therefore, persist:

- `event_at` or `business_date`: business period of the observation.
- `ingested_at`/`loaded_at`: when the observation entered the pipeline.
- `evaluated_at`: when the rule ran.
- `baseline_window_start/end` and `baseline_snapshot_id`.
- `normalization_version`, `rule_version`, `result_version`.

If a period's data is not finalized because late arrivals are still coming, mark results **PROVISIONAL**; once manifest/SLA conditions are met, emit **FINAL**. After a backfill or rule change, **recompute with versioning**.

## 6. Main Example: 24 Rows, Two Sales Channels

All amounts in the example are expressed in **thousands of VND** (`amount_kvnd`). For instance, `550` means **550,000 VND**, not 550 VND. Both channels cover the same order type and business date.

### 6.1. WEB Channel

| ID | amount_kvnd | Notes |
|---|---:|---|
| W01 | 90 | Domain-valid |
| W02 | 100 | Valid |
| W03 | 100 | Valid |
| W04 | 110 | Valid |
| W05 | 120 | Valid |
| W06 | 120 | Valid |
| W07 | 130 | Valid |
| W08 | 140 | Valid |
| W09 | 150 | Valid |
| W10 | 150 | Valid |
| W11 | 160 | Valid |
| W12 | 170 | Valid |
| **W13** | **550** | IQR suspect |
| **W14** | **NULL** | Missing value, excluded from quantiles |

There are **13 eligible values** for WEB quantile calculation. Do not coerce NULL to 0, as that distorts the distribution and masks completeness defects.

### 6.2. STORE Channel

| ID | amount_kvnd | Notes |
|---|---:|---|
| S01 | 950 | Domain-valid |
| S02 | 1000 | Valid |
| S03 | 1020 | Valid |
| S04 | 1050 | Valid |
| S05 | 1100 | Valid |
| S06 | 1120 | Valid |
| S07 | 1150 | Valid |
| S08 | 1200 | Valid |
| **S09** | **1900** | IQR suspect |
| **S10** | **−25** | Violates amount > 0 rule |

There are **9 eligible values** for STORE quantile calculation. Negative value **S10 must be classified as INVALID_VALUE first**, rather than recorded merely as a "low outlier". If the business represents **refunds** negatively, **separate transaction types** and adjust the contract rule; this lesson assumes only sales orders with `amount_kvnd>0`.

Total input is **24 rows** = 14 WEB + 10 STORE. There are **22 eligible rows** = 13 WEB + 9 STORE; **1 missing row** and **1 domain-violating row**.

## 7. Manually Computing Q1, Q2, Q3, and IQR per Channel

### 7.1. WEB With 13 Eligible Values

Ascending sequence:

\[
90,\ 100,\ 100,\ 110,\ 120,\ 120,\ 130,\
140,\ 150,\ 150,\ 160,\ 170,\ 550.
\]

With \(n=13\), per `PERCENTILE_CONT`:

- \(Q_1\): position \(1+(13-1)\times0.25=4\), so **110**.
- \(Q_2\): position \(1+12\times0.5=7\), so **130**.
- \(Q_3\): position \(1+12\times0.75=10\), so **150**.

Hence:

\[
\mathrm{IQR}_{WEB}=150-110=\boxed{40}.
\]

With \(k=1.5\):

\[
L=110-1.5\times40=\boxed{50},\quad
U=150+1.5\times40=\boxed{210}.
\]

**W13 = 550 > 210** → `IQR_OUTLIER`. The remaining twelve WEB values all fall within \([50,210]\). **W14=NULL** is not compared against thresholds due to **missing input data**.

### 7.2. STORE With Nine Eligible Values

Ascending sequence:

\[
950,\ 1000,\ 1020,\ 1050,\ 1100,\
1120,\ 1150,\ 1200,\ 1900.
\]

With \(n=9\):

- \(Q_1\): position \(1+8\times0.25=3\) → **1020**.
- \(Q_2\): position \(5\) → **1100**.
- \(Q_3\): position \(7\) → **1150**.
- \(\mathrm{IQR}_{STORE}=1150-1020=\boxed{130}\).

Thresholds for \(k=1.5\):

\[
L=1020-1.5\times130=\boxed{825},
\quad U=1150+1.5\times130=\boxed{1345}.
\]

**S09 = 1900 > 1345** → `IQR_OUTLIER`; the remaining eight positive STORE values are all in range. **S10 = −25** does not enter the baseline because it was classified `INVALID_VALUE`.

### 7.3. Per-Group Results

| Group | Eligible n | Q1 | Q2 (median) | Q3 | IQR | Lower fence | Upper fence | Outlier |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **WEB** | 13 | 110 | 130 | 150 | 40 | 50 | 210 | W13 = 550 |
| **STORE** | 9 | 1020 | 1100 | 1150 | 130 | 825 | 1345 | S09 = 1900 |

*Units for all numeric values in the table: thousands of VND.*

If **\(k=3\)** is used with the same quantiles:

- WEB: lower **−10**, upper **270**.
- STORE: lower **630**, upper **1540**.

W13 = 550 and S09 = 1900 still exceed the upper fence, though \(k=3\) is generally **less sensitive** than \(k=1.5\). Which multiplier to use depends on goals and investigation costs.

## 8. Major Mistake: Pooling WEB and STORE Distributions

If Q1/Q3 are computed **over all 22 positive values** without separating channels, the sorted sequence is:

\[
90,100,100,110,120,120,130,140,150,150,160,170,550,
950,1000,1020,1050,1100,1120,1150,1200,1900.
\]

Per `PERCENTILE_CONT`, \(n=22\):

- \(Q_1\) at position \(1+21(0.25)=6.25\), between **120** and **130**, giving \(Q_1=\boxed{122.5}\).
- \(Q_2\) at position \(11.5\), between **160** and **170**, giving \(Q_2=\boxed{165}\).
- \(Q_3\) at position \(16.75\), between **1020** and **1050**, giving \(Q_3=\boxed{1042.5}\).

Therefore:

\[
\mathrm{IQR}_{GLOBAL}=1042.5-122.5=\boxed{920}.
\]

Fences at \(1.5\times\mathrm{IQR}\):

\[
L=\boxed{-1257.5},\qquad
U=\boxed{2422.5}.
\]

**No positive value among the 22 eligible rows exceeds this global fence.** Both W13 = 550 and S09 = 1900 are deemed **IN_RANGE**, even though both stand out sharply within **their respective channel distributions**.

| Baseline Calculation | Outliers Flagged | Trade-Off |
|---|---:|---|
| **Pool WEB and STORE** | **0/22** | Misses within-group anomalies because the two channels operate at different scales |
| **Separate WEB and STORE** | **2/22** | Detects W13, S09; must ensure sufficient n and semantically sound groups |

This is a **mixed populations** problem: when data spans multiple subpopulations, dataset-wide IQR represents none of them well. **Do not automatically split into as many tiny groups as possible**: splitting down to SKU/day/store leaves only 1–3 rows, making Q1/Q3 unstable. Balance **cohort homogeneity** against **sample size**.

## 9. Measuring Exact Rates and Coverage on the Sample Dataset

All 24 observations can be classified:

| Outcome | Row Count | IDs |
|---|---:|---|
| **IN_RANGE** | **20** | 12 WEB, 8 STORE |
| **IQR_OUTLIER** | **2** | W13, S09 |
| **MISSING_VALUE** | **1** | W14 |
| **INVALID_VALUE** | **1** | S10 |
| **UNKNOWN_INSUFFICIENT_BASELINE** | **0** | Both groups have sufficient n |
| **REVIEW_ZERO_IQR** | **0** | Both groups have IQR > 0 |
| **Total** | **24** | No rows dropped |

Three **distinct** rates:

\[
\text{Input eligibility coverage}=\frac{22}{24}
=\boxed{91.67\%}
\]

\[
\text{IQR anomaly rate | eligible}=\frac{2}{22}
=\boxed{9.09\%}
\]

\[
\text{In-range rate | eligible}=\frac{20}{22}
=\boxed{90.91\%}
\]

If **evaluation coverage** is defined as eligible rows **with a reliable baseline** over all input rows, in this example it also equals **22/24 = 91.67%**. However, **input availability** and **baseline availability** should be tracked separately in production when some groups are too small or have zero IQR.

**9.09% is the anomaly flag rate, not the verified accuracy error rate.** To know how many outliers are genuinely wrong, reconcile labels/documents and compute **alert precision** over the inspected set.

## 10. PostgreSQL: Creating the Test Dataset

The SQL examples use **PostgreSQL** and a `TEMP TABLE` within one session. Never run test DDL against production tables. The `amount_kvnd` column stores integer **thousands of VND** to make manual math and verification easy to read. For real money, store **explicit standard units**, typically integer VND or `NUMERIC` per currency, avoiding mixing VND with thousands of VND.

~~~sql
CREATE TEMP TABLE dq_demo_order_amounts (
    order_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL CHECK (channel IN ('WEB', 'STORE')),
    amount_kvnd NUMERIC(12,0),
    business_date DATE NOT NULL,
    loaded_at TIMESTAMPTZ NOT NULL
        DEFAULT TIMESTAMPTZ '2026-12-10 08:00+07'
);

INSERT INTO dq_demo_order_amounts
    (order_id, channel, amount_kvnd, business_date)
VALUES
('W01','WEB',90,'2026-12-09'),
('W02','WEB',100,'2026-12-09'),
('W03','WEB',100,'2026-12-09'),
('W04','WEB',110,'2026-12-09'),
('W05','WEB',120,'2026-12-09'),
('W06','WEB',120,'2026-12-09'),
('W07','WEB',130,'2026-12-09'),
('W08','WEB',140,'2026-12-09'),
('W09','WEB',150,'2026-12-09'),
('W10','WEB',150,'2026-12-09'),
('W11','WEB',160,'2026-12-09'),
('W12','WEB',170,'2026-12-09'),
('W13','WEB',550,'2026-12-09'),
('W14','WEB',NULL,'2026-12-09'),

('S01','STORE',950,'2026-12-09'),
('S02','STORE',1000,'2026-12-09'),
('S03','STORE',1020,'2026-12-09'),
('S04','STORE',1050,'2026-12-09'),
('S05','STORE',1100,'2026-12-09'),
('S06','STORE',1120,'2026-12-09'),
('S07','STORE',1150,'2026-12-09'),
('S08','STORE',1200,'2026-12-09'),
('S09','STORE',1900,'2026-12-09'),
('S10','STORE',-25,'2026-12-09');
~~~

The `TEMP TABLE` lives for the current PostgreSQL session. Run subsequent queries **in the same session**. Because `loaded_at` is set to a fixed timestamp, the lesson's results are reproducible regardless of run date.

### 10.1. Data Profiling and Eligibility Gate Before IQR

~~~sql
SELECT
    channel,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd IS NULL
    ) AS missing_amount,
    COUNT(*) FILTER (
        WHERE amount_kvnd <= 0
    ) AS invalid_amount,
    COUNT(*) FILTER (
        WHERE amount_kvnd > 0
    ) AS eligible_amount,
    MIN(amount_kvnd) AS raw_min,
    MAX(amount_kvnd) AS raw_max
FROM dq_demo_order_amounts
WHERE business_date = DATE '2026-12-09'
  AND loaded_at <= TIMESTAMPTZ '2026-12-10 12:00+07'
GROUP BY channel
ORDER BY channel;
~~~

Results:

| channel | total_rows | missing_amount | invalid_amount | eligible_amount | raw_min | raw_max |
|---|---:|---:|---:|---:|---:|---:|
| STORE | 10 | 0 | 1 | 9 | −25 | 1900 |
| WEB | 14 | 1 | 0 | 13 | 90 | 550 |

`raw_min` is the minimum across the entire input, including invalid records; it **differs** from `MIN` within the eligible set used as the baseline. Mixing domain-violating values or unit shifts into the measurement causes IQR fences to stop reflecting the target population.

## 11. PostgreSQL: Computing Quantiles and Thresholds per Group

The query below filters **only contract-valid positive values**, then computes quantiles using `PERCENTILE_CONT`. PostgreSQL supports this ordered-set aggregate via `WITHIN GROUP (ORDER BY ...)`.

~~~sql
WITH eligible AS (
    SELECT channel, amount_kvnd
    FROM dq_demo_order_amounts
    WHERE business_date = DATE '2026-12-09'
      AND loaded_at <= TIMESTAMPTZ '2026-12-10 12:00+07'
      AND amount_kvnd > 0
),
quartiles AS (
    SELECT
        channel,
        COUNT(*) AS sample_n,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS q1,
        PERCENTILE_CONT(0.50) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS median,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS q3
    FROM eligible
    GROUP BY channel
)
SELECT
    channel, sample_n,
    ROUND(q1::NUMERIC, 2) AS q1,
    ROUND(median::NUMERIC, 2) AS median,
    ROUND(q3::NUMERIC, 2) AS q3,
    ROUND((q3-q1)::NUMERIC, 2) AS iqr,
    ROUND((q1-1.5*(q3-q1))::NUMERIC, 2) AS lower_fence,
    ROUND((q3+1.5*(q3-q1))::NUMERIC, 2) AS upper_fence
FROM quartiles
ORDER BY channel;
~~~

Results:

| channel | sample_n | q1 | median | q3 | iqr | lower_fence | upper_fence |
|---|---:|---:|---:|---:|---:|---:|---:|
| STORE | 9 | 1020.00 | 1100.00 | 1150.00 | 130.00 | 825.00 | 1345.00 |
| WEB | 13 | 110.00 | 130.00 | 150.00 | 40.00 | 50.00 | 210.00 |

**`ROUND` in the final SELECT is only for display.** In per-row scoring queries, compare against the **unrounded fences**. Rounding fences before comparison can flip the status of an observation near a boundary.

**Numeric type note:** the example casts to `DOUBLE PRECISION` because PostgreSQL's `PERCENTILE_CONT` accepts that sortable type or intervals. Real monetary data with strict decimal precision and near-boundary thresholds needs a **verified precision/rounding policy**, rather than assuming binary floats represent infinite precision. Approved baseline results can be persisted as `NUMERIC` with consistent precision and rounding rules.

## 12. PostgreSQL: Scoring All 24 Rows Without Dropping NULL/Invalid

To monitor coverage accurately, **do not merely SELECT rows outside the fences**. Persist outcomes for **all input rows**, including those ineligible for IQR calculation.

Example view for one evaluation run:

~~~sql
CREATE TEMP VIEW dq_demo_iqr_scored AS
WITH input AS (
    SELECT
        order_id, channel, amount_kvnd,
        business_date, loaded_at,
        CASE
            WHEN amount_kvnd IS NULL THEN 'MISSING_VALUE'
            WHEN amount_kvnd <= 0 THEN 'INVALID_VALUE'
            ELSE 'ELIGIBLE'
        END AS input_gate
    FROM dq_demo_order_amounts
    WHERE business_date = DATE '2026-12-09'
      AND loaded_at <= TIMESTAMPTZ '2026-12-10 12:00+07'
),
quartiles AS (
    SELECT
        channel,
        COUNT(*) AS sample_n,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS q1,
        PERCENTILE_CONT(0.50) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS median,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS q3
    FROM input
    WHERE input_gate = 'ELIGIBLE'
    GROUP BY channel
),
fences AS (
    SELECT
        channel, sample_n, q1, median, q3,
        (q3-q1) AS iqr,
        (q1-1.5*(q3-q1)) AS lower_fence,
        (q3+1.5*(q3-q1)) AS upper_fence
    FROM quartiles
)
SELECT
    i.order_id, i.channel, i.amount_kvnd,
    i.business_date, i.loaded_at, i.input_gate,
    f.sample_n, f.q1, f.median, f.q3,
    f.iqr, f.lower_fence, f.upper_fence,
    CASE
        WHEN i.input_gate = 'MISSING_VALUE'
            THEN 'MISSING_VALUE'
        WHEN i.input_gate = 'INVALID_VALUE'
            THEN 'INVALID_VALUE'
        WHEN f.sample_n IS NULL OR f.sample_n < 8
            THEN 'UNKNOWN_INSUFFICIENT_BASELINE'
        WHEN f.iqr = 0
            THEN 'REVIEW_ZERO_IQR'
        WHEN i.amount_kvnd < f.lower_fence
          OR i.amount_kvnd > f.upper_fence
            THEN 'IQR_OUTLIER'
        ELSE 'IN_RANGE'
    END AS result_code
FROM input AS i
LEFT JOIN fences AS f USING (channel);
~~~

Because of the `LEFT JOIN` with baselines, rows with raw NULL/invalid values **stay** in the output. If a channel has zero positive values, `sample_n IS NULL`, and any other input-gate-eligible rows (if any) are scored `UNKNOWN_INSUFFICIENT_BASELINE` rather than PASS simply for lacking fences.

To inspect rows requiring attention:

~~~sql
SELECT
    order_id, channel, amount_kvnd,
    ROUND(q1::NUMERIC,2) AS q1,
    ROUND(q3::NUMERIC,2) AS q3,
    ROUND(lower_fence::NUMERIC,2) AS lower_fence,
    ROUND(upper_fence::NUMERIC,2) AS upper_fence,
    result_code
FROM dq_demo_iqr_scored
WHERE result_code <> 'IN_RANGE'
ORDER BY channel, order_id;
~~~

Results:

| order_id | channel | amount_kvnd | q1 | q3 | lower | upper | result_code |
|---|---|---:|---:|---:|---:|---:|---|
| S09 | STORE | 1900 | 1020 | 1150 | 825 | 1345 | IQR_OUTLIER |
| S10 | STORE | −25 | 1020 | 1150 | 825 | 1345 | INVALID_VALUE |
| W13 | WEB | 550 | 110 | 150 | 50 | 210 | IQR_OUTLIER |
| W14 | WEB | NULL | 110 | 150 | 50 | 210 | MISSING_VALUE |

**Always inspect data before auto-remediating:** W13/S09 are **investigation candidates**, S10 violates the positive-amount contract, and W14 is missing data. The four findings belong to different defect/uncertainty categories; do not dump them into a "bad rows" list and delete all of them.

### 12.1. Aggregating KPIs Without Losing Denominators

~~~sql
SELECT
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
        WHERE input_gate = 'ELIGIBLE'
    ) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'IN_RANGE'
    ) AS in_range_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'IQR_OUTLIER'
    ) AS outlier_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'MISSING_VALUE'
    ) AS missing_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'INVALID_VALUE'
    ) AS invalid_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'UNKNOWN_INSUFFICIENT_BASELINE'
           OR result_code = 'REVIEW_ZERO_IQR'
    ) AS baseline_unknown_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE input_gate = 'ELIGIBLE'
        ) / NULLIF(COUNT(*),0), 2
    ) AS eligibility_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result_code = 'IQR_OUTLIER'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE result_code IN ('IN_RANGE','IQR_OUTLIER')
        ),0), 2
    ) AS outlier_rate_among_scored_pct
FROM dq_demo_iqr_scored;
~~~

Results: **input_rows=24**, **eligible_rows=22**, **in_range_rows=20**, **outlier_rows=2**, **missing_rows=1**, **invalid_rows=1**, **baseline_unknown_rows=0**, **eligibility_coverage_pct=91.67**, and **outlier_rate_among_scored_pct=9.09**.

When groups have insufficient baselines or zero IQR, `eligible_rows` can exceed `IN_RANGE+IQR_OUTLIER`. In that case, also report:

\[
\text{Baseline evaluation coverage}
=\frac{\text{IN\_RANGE}+\text{IQR\_OUTLIER}}
{\text{ELIGIBLE}}
\]

If there are zero eligible rows, the denominator is 0; report **N/A/UNKNOWN**, never 100%.

### 12.2. Computing Global Thresholds for Comparison

Use the same eligible set but **omit `GROUP BY channel`**:

~~~sql
WITH eligible AS (
    SELECT amount_kvnd::DOUBLE PRECISION AS amount
    FROM dq_demo_order_amounts
    WHERE business_date = DATE '2026-12-09'
      AND loaded_at <= TIMESTAMPTZ '2026-12-10 12:00+07'
      AND amount_kvnd > 0
),
q AS (
    SELECT
        COUNT(*) AS n,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount
        ) AS q1,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount
        ) AS q3
    FROM eligible
)
SELECT
    n,
    ROUND(q1::NUMERIC,2) AS q1,
    ROUND(q3::NUMERIC,2) AS q3,
    ROUND((q3-q1)::NUMERIC,2) AS iqr,
    ROUND((q1-1.5*(q3-q1))::NUMERIC,2) AS lower_fence,
    ROUND((q3+1.5*(q3-q1))::NUMERIC,2) AS upper_fence
FROM q;
~~~

Results: **n=22, Q1=122.50, Q3=1042.50, IQR=920.00, lower=−1257.50, upper=2422.50**. This validates Section 8: mixing differently scaled channels makes both per-channel anomalies disappear beneath the global fence.

## 13. Java 17: Implementing Proper Interpolation and Grouping

The Java 17 snippet below reproduces the sample dataset. It:

1. Separates **NULL and non-positive amounts** before computing baselines.
2. Groups values by `channel`.
3. Sorts values within each group.
4. Computes quantiles using linear interpolation **matching `PERCENTILE_CONT`** on the lesson's finite number set.
5. Flags outliers only when the baseline has sufficient samples and IQR exceeds 0.
6. Counts both `MISSING_VALUE` and `INVALID_VALUE` rows.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class IqrAnomalyDetection {
    record Order(String id, String channel, Long amountKvnd) {}

    record Bounds(
        int n,
        double q1,
        double median,
        double q3,
        double iqr,
        double lower,
        double upper
    ) {}

    static double percentileCont(List<Long> sorted, double p) {
        if (sorted.isEmpty()) {
            throw new IllegalArgumentException("No observations");
        }
        if (p < 0.0 || p > 1.0) {
            throw new IllegalArgumentException("Invalid percentile");
        }
        double index = (sorted.size() - 1) * p; // 0-based
        int lo = (int) Math.floor(index);
        int hi = (int) Math.ceil(index);
        double alpha = index - lo;
        return sorted.get(lo)
            + alpha * (sorted.get(hi) - sorted.get(lo));
    }

    static Bounds fit(List<Long> eligible) {
        List<Long> values = new ArrayList<>(eligible);
        Collections.sort(values);

        double q1 = percentileCont(values, 0.25);
        double median = percentileCont(values, 0.50);
        double q3 = percentileCont(values, 0.75);
        double iqr = q3 - q1;
        return new Bounds(
            values.size(), q1, median, q3, iqr,
            q1 - 1.5 * iqr, q3 + 1.5 * iqr);
    }

    static String classify(Order o, Bounds b) {
        Long amount = o.amountKvnd();
        if (amount == null) {
            return "MISSING_VALUE";
        }
        if (amount <= 0) {
            return "INVALID_VALUE";
        }
        if (b == null || b.n() < 8) {
            return "UNKNOWN_INSUFFICIENT_BASELINE";
        }
        if (b.iqr() == 0.0) {
            return "REVIEW_ZERO_IQR";
        }
        if (amount < b.lower() || amount > b.upper()) {
            return "IQR_OUTLIER";
        }
        return "IN_RANGE";
    }

    public static void main(String[] args) {
        List<Order> input = List.of(
            new Order("W01","WEB",90L),
            new Order("W02","WEB",100L),
            new Order("W03","WEB",100L),
            new Order("W04","WEB",110L),
            new Order("W05","WEB",120L),
            new Order("W06","WEB",120L),
            new Order("W07","WEB",130L),
            new Order("W08","WEB",140L),
            new Order("W09","WEB",150L),
            new Order("W10","WEB",150L),
            new Order("W11","WEB",160L),
            new Order("W12","WEB",170L),
            new Order("W13","WEB",550L),
            new Order("W14","WEB",null),

            new Order("S01","STORE",950L),
            new Order("S02","STORE",1000L),
            new Order("S03","STORE",1020L),
            new Order("S04","STORE",1050L),
            new Order("S05","STORE",1100L),
            new Order("S06","STORE",1120L),
            new Order("S07","STORE",1150L),
            new Order("S08","STORE",1200L),
            new Order("S09","STORE",1900L),
            new Order("S10","STORE",-25L)
        );

        Map<String, List<Long>> eligibleByChannel =
            new TreeMap<>();
        for (Order o : input) {
            Long amount = o.amountKvnd();
            if (amount != null && amount > 0) {
                eligibleByChannel.computeIfAbsent(
                    o.channel(), ignored -> new ArrayList<>()
                ).add(amount);
            }
        }

        Map<String, Bounds> baselines = new HashMap<>();
        for (var group : eligibleByChannel.entrySet()) {
            Bounds b = fit(group.getValue());
            baselines.put(group.getKey(), b);
            System.out.printf(Locale.ROOT,
                "%s n=%d Q1=%.2f median=%.2f Q3=%.2f "
                + "IQR=%.2f low=%.2f high=%.2f%n",
                group.getKey(), b.n(), b.q1(), b.median(),
                b.q3(), b.iqr(), b.lower(), b.upper());
        }

        Map<String, Integer> outcomes = new TreeMap<>();
        int eligibleCount = 0;
        for (Order o : input) {
            if (o.amountKvnd() != null && o.amountKvnd() > 0) {
                eligibleCount++;
            }
            String outcome = classify(
                o, baselines.get(o.channel()));
            outcomes.merge(outcome, 1, Integer::sum);
            if (!outcome.equals("IN_RANGE")) {
                System.out.printf(Locale.ROOT,
                    "%s channel=%s amount=%s result=%s%n",
                    o.id(), o.channel(),
                    o.amountKvnd(), outcome);
            }
        }

        int outliers = outcomes.getOrDefault("IQR_OUTLIER", 0);
        int inRange = outcomes.getOrDefault("IN_RANGE", 0);
        int missing = outcomes.getOrDefault("MISSING_VALUE", 0);
        int invalid = outcomes.getOrDefault("INVALID_VALUE", 0);

        System.out.printf(Locale.ROOT,
            "input=%d eligible=%d in_range=%d "
            + "outlier=%d missing=%d invalid=%d%n",
            input.size(), eligibleCount, inRange,
            outliers, missing, invalid);
        System.out.printf(Locale.ROOT,
            "eligibility=%.2f%% anomaly_rate=%.2f%%%n",
            100.0 * eligibleCount / input.size(),
            100.0 * outliers / (inRange + outliers));
    }
}
~~~

Key output (Java prints baselines ordered by channel name):

~~~text
STORE n=9 Q1=1020.00 median=1100.00 Q3=1150.00 IQR=130.00 low=825.00 high=1345.00
WEB n=13 Q1=110.00 median=130.00 Q3=150.00 IQR=40.00 low=50.00 high=210.00
W13 channel=WEB amount=550 result=IQR_OUTLIER
W14 channel=WEB amount=null result=MISSING_VALUE
S09 channel=STORE amount=1900 result=IQR_OUTLIER
S10 channel=STORE amount=-25 result=INVALID_VALUE
input=24 eligible=22 in_range=20 outlier=2 missing=1 invalid=1
eligibility=91.67% anomaly_rate=9.09%
~~~

**Limitations of the Java example:** uses `long` for thousands of VND and `double` for interpolation; do not use this code as-is to compute settlement amounts requiring absolute decimal precision. Real applications can use `BigDecimal` to store currency and define fence precision, or use consistently computed/approved `NUMERIC` baseline outputs. Add `channel` validation, threshold versioning, snapshots, and large-data tests.

### 13.1. Two Tests You Should Have

**Strict boundary:** if \(U=210\), an observation of `210` is `IN_RANGE`, whereas `210.01` (if schema allows) is `IQR_OUTLIER`. Avoid accidentally flagging right at the boundary by using `>=`.

**Group reassignment:** if an order moves from WEB to STORE due to an evidenced `channel` correction, the same amount can receive a different outcome. Store **channel/segment at evaluation time** and recompute with versioning rather than silently overwriting old findings.

## 14. Small Samples, Zero IQR, and Edge Cases

### 14.1. Small Sample Sizes

Suppose a group has only 3 transactions \([100,110,900]\). Quantiles Q1 and Q3 can still be computed, yet **one large transaction makes up 1/3 of the set** and heavily skews the thresholds. The system must not assign PASS simply because nothing exceeded fences on a tiny baseline.

Options:

- **`UNKNOWN_INSUFFICIENT_BASELINE`** and wait for more data.
- Roll up to a **parent cohort** proven to have a similar distribution.
- Use a finalized **historical baseline** with sufficient samples.
- Use an approved **domain threshold** during cold start.
- Require **review** if the row carries high financial impact.

Do not "rescue" a small sample by mixing two groups with different units or processes just to reach \(n\).

### 14.2. Zero IQR

Data \([100,100,100,100,100,100,100,100,100]\) has \(Q_1=Q_3=100\), hence **IQR=0**. Applying \(L=U=100\) mechanically flags every value other than 100 as an outlier, which may suit fixed codes but not quantities with valid minor variation.

Handling depends on the contract:

1. Verify whether the field **genuinely must be constant**. If so, use a **fixed-value expectation rule** instead of IQR.
2. If data is heavily discrete/rounded, design a business **absolute difference tolerance**.
3. If the baseline lacks variation, emit `REVIEW_ZERO_IQR`/UNKNOWN rather than auto-passing.
4. Try MAD, other quantiles, or historical baselines **only when justified**; MAD can also equal 0 when many observations tie.

**Never add an arbitrary epsilon to IQR and call it standard statistics.** If choosing a minimum tolerance band, document it as a versioned **business floor**.

### 14.3. NULL, Non-Numeric, Infinite, and Sentinel Values

In CSV sources, strings like `"N/A"`, `"99999999"`, `"-"`, or out-of-range numbers may be sentinels/parse errors. Classify before computing quantiles:

| Source Data | Processing Step |
|---|---|
| `NULL`, empty string | MISSING_VALUE or UNKNOWN per contract |
| Unparseable string | INVALID_FORMAT/INVALID_VALUE |
| Negative value in positive-sales-only business | INVALID_VALUE |
| Permitted negative refunds | Separate transaction cohort, separate rule |
| Extremely large but in-domain value | IQR candidate, do not auto-conclude wrong |
| `NaN`, `Infinity` from float-supporting engines | Quarantine/standardize per policy, exclude from baseline |
| Same monetary value, one source in VND and another in thousands of VND | Standardize **units** first; check mapping and accuracy |

Unit errors can produce 1,000x outliers, yet they can also **shift an entire group** so internal IQR flags zero rows. Thus, enforce unit controls and cross-source reconciliation rather than relying on IQR alone.

### 14.4. Right-Skewed, Multi-Modal, and Seasonal Distributions

Order amounts are typically right-skewed: many small orders, few very large ones. With such distributions, \(Q_3+1.5\,\mathrm{IQR}\) can yield many **false positives** if legitimate VIP orders are a regular part of operations.

You can:

- Segment by meaningful **channel/order type/SKU/customer type**.
- Compare against **historical windows** at the same hour/day of week/campaign.
- Apply \(\log(1+x)\) or an appropriate transform for non-negative data to reduce skew before computing IQR; store the **scale** and back-transform thresholds properly.
- Use one-sided fences when only **unusually high** or **unusually low** values matter.
- Combine other rules like quantity shifts, discount ratios, unit errors, duplicates, and reference checks.

Do not use transforms merely to make results look "normal"; validate against the business question and test false positives/false negatives.

## 15. Same-Day Baselines vs. Historical Baselines

In the example, each observation contributed to the Q1/Q3 of **its own day and group**. That works well for batch data profiling, but carries an operational limitation:

If **the entire WEB channel spikes 10x** due to a unit-conversion bug, that day's Q1 and Q3 jump 10x as well; most rows remain inside the internal fences. The system can **miss a group-wide shift**.

Therefore, distinguish:

| Baseline Type | When Used | Risk |
|---|---|---|
| **Current same-batch** | Exploring outliers *relative within the batch* | May miss distribution shifts affecting the whole batch |
| **Finalized historical baseline** | Monitoring new records against prior expected levels | Seasonality, campaigns, policy changes can trigger many alerts |
| **Cohort rolling baseline** | Normal level evolves gradually | Can learn prolonged incidents as normal |
| **Contract-fixed baseline** | Explicit domain/bounds such as non-negative amounts | Does not capture statistical unusualness fully |

A production design can store an `iqr_baseline` table:

~~~text
baseline_id
metric_id
channel
baseline_window_start
baseline_window_end
business_timezone
sample_n
q1
median
q3
iqr
lower_fence
upper_fence
k
percentile_method
eligibility_rule_version
baseline_snapshot_id
trained_at
valid_from
valid_to
approved_by
~~~

When scoring new data:

1. Select an **approved baseline valid at evaluation time**.
2. Use the baseline matching the exact **channel, order type, unit, and seasonality**.
3. Score values against **unrounded fences for decisions**.
4. Simultaneously monitor **drift in median, Q1, Q3, and flagged rates**, as baselines can go stale.
5. Never inject future labels/adjustments into a baseline used to reproduce past conclusions.

### 15.1. Additional Drift Checks

For example, track:

\[
\Delta\mathrm{median}
=\mathrm{median}_{current}-\mathrm{median}_{baseline}
\]

and the relative ratio when baseline median is non-zero. Raise alerts if:

- Q1/Q3/median of an entire segment shifts strongly.
- Missing or invalid record counts spike.
- Most data breaches **historical baseline** fences even while staying inside **same-day** fences.
- Transaction volumes or group composition change because the source pipeline dropped a partition.

A drift alert is merely an **investigation lead**, not an indicator of which specific transactions are defective.

## 16. Selecting Cohorts and Handling Seasonality

Choosing comparison groups is a **business decision**:

| Sensible Grouping | Example | When Useful |
|---|---|---|
| `channel` | WEB vs. STORE | Order values differ in scale |
| `currency/unit` | VND vs. USD, VND vs. thousands of VND | Never mix quantities with different units |
| `order_type` | PURCHASE vs. REFUND | Different signs and rules |
| `merchant_category` | Supermarket vs. equipment sales | Different order distributions |
| `region` | Regions with differing purchasing power/processes | When supported by data |
| `weekday/hour` | Weekdays vs. weekends | Short-term seasonality |
| `campaign_period` | Inside/outside promotional periods | Spending patterns follow different regimes |
| `source_system` | POS A vs. POS B | Different entry standards or error rates |

**Do not segment merely to obtain fewer flagged rows.** A cohort may show fewer anomalies simply because fences widened or sample size shrank. Lock segment policies before inspecting holdout labels; monitor **n and coverage per group**, avoiding empty or tiny groups.

### 16.1. Plan for Small Groups

A controlled fallback mechanism:

1. If `n >= n_min` and IQR > 0 → use the group's baseline.
2. If sample size is insufficient → try a historical baseline **for the exact same group** with enough samples.
3. If still insufficient → consider a parent cohort approved by a data steward.
4. If the parent cohort's distribution differs too much → UNKNOWN/REVIEW, do not force PASS.
5. Store `baseline_level`, `fallback_reason`, `sample_n`, `rule_version`.

Do not silently drop small groups from dashboards; explicitly report the **not evaluated** share.

## 17. Investigation Workflow From IQR_OUTLIER to Quality Verdict

~~~mermaid
flowchart TD
    A["Record + unit + event time"] --> B["Check NULL, parse, value domain"]
    B -- "Missing / invalid" --> C["MISSING/INVALID; quarantine/owner"]
    B -- "Eligible" --> D["Select cohort + baseline + as-of"]
    D --> E{"Baseline eligible?"}
    E -- "No" --> F["UNKNOWN/REVIEW; controlled baseline expansion"]
    E -- "Yes" --> G["Compute IQR fences and score"]
    G -- "Within bounds" --> H["IN_RANGE; other quality rules still needed"]
    G -- "Outside bounds" --> I["IQR_OUTLIER; open finding"]
    I --> J["Reconcile docs, source, items, unit, duplicates"]
    J --> K{"Evidence of data defect?"}
    K -- "Yes" --> L["Correction with lineage + retest"]
    K -- "No / real business" --> M["ACCEPTED_ANOMALY + reason"]
    K -- "Insufficient" --> N["PENDING_REVIEW / UNKNOWN_ACCURACY"]
    C --> O["Metrics + audit + owner"]
    F --> O
    H --> O
    L --> O
    M --> O
    N --> O
~~~

Example W13 = 550 thousand VND:

1. Check the invoice, item quantities, and currency/unit.
2. Check if orders were **erroneously merged** or double-summed.
3. Check item prices at transaction time and promotional policies.
4. If the **real invoice equals 550 thousand**, record `ACCEPTED_ANOMALY`; do not reduce the real value to 210 thousand.
5. If an ingestion bug turned **55 thousand into 550 thousand** via an accidental 10x multiplier, issue a **correction with source and approver**, then rerun the versioned rule.
6. If evidence is lacking, keep `PENDING_REVIEW`; do not auto-conclude accuracy FAIL or PASS.

**Do not winsorize/cap raw source values at the upper fence to "fix outliers".** That is an analytical transformation usable in separate approved models, **not a replacement for true business values**. If capped data is needed for statistical reporting, store **raw value + transformed value + transformation version** separately.

## 18. Pipeline Monitoring and Alerting

Metrics should be published with **denominator, timestamp, group, and version**:

| KPI | Formula or Unit | What to Understand |
|---|---|---|
| **Input rows** | Rows in applicable period/snapshot | Base denominator |
| **Raw amount availability** | Rows with amount / total input | Completeness |
| **Domain valid rate** | Valid amounts / rows with amount | Validity |
| **Baseline eligibility coverage** | Eligible valid rows / total input | May differ from evaluation coverage |
| **Baseline evaluation coverage** | Rows getting IN_RANGE or IQR_OUTLIER / eligible rows | Measures sample shortage / IQR=0 |
| **IQR anomaly rate** | IQR_OUTLIER / (IN_RANGE + IQR_OUTLIER) | Flagged share among scorable rows |
| **Post-review alert precision** | Flagged verified as errors / reviewed flagged rows | Cannot be inferred statistically |
| **Missed-error estimate** | True unflagged errors in audit sample / verified true errors | Requires inspecting some non-flagged rows too |
| **Median/Q1/Q3 drift** | Quantile delta vs. historical baseline | Group-wide distribution shift |
| **Outlier review latency** | Time from detection → conclusion | Handling timeliness |
| **Group sample n** | Eligible count per cohort | Baseline reliability |
| **No-baseline/zero-IQR rate** | Rows in unscorable groups / eligible rows | Prevents illusory PASS rates |
| **Repeat incident rate** | Recurrences of same root cause in window | Prioritizes prevention |

**Precision and recall for detecting true defects** can only be estimated with **ground truth or an audited sample**. IQR does not inherently know whether a large monetary amount is right, so **a 9.09% anomaly rate is not a 9.09% accuracy error rate**.

### 18.1. Alert Design

Example severity tiers:

- **CRITICAL:** anomalous value reconciled as a wrong monetary amount that already impacted accounting or settlement.
- **HIGH:** outlier count in a source/cohort spikes alongside drift and high-value orders; needs investigation before report close.
- **WARNING:** `IQR_OUTLIER` rate rises slightly during a new campaign, not yet clear whether valid behavior.
- **UNKNOWN:** a cohort lacks samples, has IQR=0, or data is not yet eligible per watermark.

Do not equate `k=1.5` with HIGH severity. **The fence multiplier is a statistical parameter**, whereas severity depends on **business impact and evidence**.

## 19. Retaining Evidence and Finding Versions

A finding record should contain at minimum:

| Group | Metadata |
|---|---|
| **Identity** | `finding_id`, `run_id`, `order_id`, `source_system`, `channel` |
| **Value and unit** | `raw_amount`, `normalized_amount`, `currency`, `unit` |
| **Timestamps** | `event_at`, `business_date`, `loaded_at`, `evaluated_at` |
| **Baseline** | `baseline_id`, `snapshot_id`, `window_start/end`, `sample_n`, `cohort` |
| **Measurements** | `q1`, `median`, `q3`, `iqr`, `k`, `lower_fence`, `upper_fence` |
| **Rules** | `percentile_method`, `eligibility_version`, `rule_version`, `normalization_version` |
| **Outcome** | `outcome`, `reason_code`, `direction` (HIGH/LOW), `distance_from_fence` |
| **Resolution** | `evidence_ref`, `owner`, `review_status`, `reviewed_at`, `resolution_ref`, `result_version` |

You may record `distance_from_fence = x-U` for upper outliers or `L-x` for lower ones, in original units. Yet a large distance **does not automatically equal financial loss**; a large amount may be valid.

Where sensitive customer data exists, store only **IDs/references** with proper access controls; never print raw personal data into alert logs.

### 19.1. Results When Corrections Arrive Late

If an order is confirmed wrong and the source sends a correction after period close:

1. Preserve the **old inspection result** along with the baseline and snapshot used.
2. Record a correction event with lineage, original value, and corrected value.
3. Re-run the check on the **new snapshot**, or historical baseline per approved policy.
4. Store a new **`result_version`**, linking `supersedes_result_id`.
5. If published reports are affected, follow a formal **restatement** process instead of silently altering historical data.

If corrected data is folded into the baseline and new results are compared to old ones, state explicitly that **the baseline also changed**; do not attribute the entire flag difference solely to the record change.

## 20. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Treating IQR_OUTLIER as certain wrong data | Deletes/alters legitimate VIP transactions | Flag + investigate with authoritative source |
| Computing one global IQR across channels | Mixes two scales, misses W13/S09 | Segment according to contract |
| Splitting into too many tiny groups | Unstable quantiles, missing baselines | Minimum n, fallback, and UNKNOWN |
| Coercing NULL to 0 | Distorts distribution and masks completeness | Preserve NULL, classify MISSING_VALUE |
| Feeding negative invalid values into sales quantiles | Corrupted baseline meaning | Domain gate before statistical check |
| Using `PERCENTILE_DISC` in one job, `CONT` in another | Incompatible thresholds and flagged counts | Version the calculation method |
| Rounding fences before classifying | Misclassifies observations near boundaries | Compare against full-precision thresholds |
| Using `>=` instead of `>` undocumented | Increases false flags on boundaries | Lock strict/non-strict convention |
| Not measuring baseline coverage | UNKNOWN groups hidden, artificially rosy rates | Report eligible/evaluated separately |
| Omitting `sample_n` and cohort | Thresholds become unexplainable | Store full metadata |
| Passing all rows when IQR=0 | Misses deviations from a constant value | REVIEW_ZERO_IQR or alternative rule |
| Hard-capping raw values at upper fence | Destroys accuracy and provenance | Preserve raw; transform separately if needed |
| Looking only at global flagged rate | Small-source errors masked by large sources | Break down by source/cohort |
| Computing same-day baseline and ignoring drift | Misses whole-group unit shifts | Historical baseline + drift monitoring |
| Using post-as-of data to reproduce old alerts | Look-ahead bias | Snapshots, commits/versioning |
| Assuming flagged rate = error rate | Lacks ground truth | Review and measure alert precision |

## 21. Practice Exercises

A system checks item quantities per order across two distinct cohorts. Values are cleaned per \(\text{quantity}>0\), same item unit, one row per **order**. Use `PERCENTILE_CONT` and \(k=1.5\).

**Cohort A** consists of 11 sorted values:

\[
10,\ 12,\ 13,\ 14,\ 15,\ 16,\ 17,\ 18,\ 19,\ 20,\ 80.
\]

**Cohort B** consists of 9 values:

\[
80,\ 85,\ 90,\ 95,\ 100,\ 105,\ 110,\ 115,\ 140.
\]

Questions:

1. Compute Q1, median, Q3, and IQR for cohort A.
2. Compute A's lower/upper fences; is 80 flagged as an outlier?
3. Compute Q1, median, Q3, and IQR for cohort B.
4. Compute B's lower/upper fences; is **140 equal to the upper fence** flagged as an outlier?
5. If B's 140 is replaced by **145**, do quantiles/interpolations change? What is the status of the last observation?
6. Why should you not combine \([A\cup B]\) and apply a single fence when the two cohorts differ in business scale?
7. If a 12th record with `quantity=NULL` is added to A, what are the numerator and denominator of **eligibility coverage**?
8. If cohort C has only three values \([100,110,900]\), what should be done under the lesson's `n_{\min}=8`?
9. If cohort D has ten values all equal to 100, what is IQR? Should we auto-conclude there are no anomalies?
10. Name three situations where a value exceeds IQR yet remains **business-valid**.
11. A dashboard publishes 5% outliers, while 30% of records lacked a sufficiently sized baseline. Why is **evaluation coverage** needed alongside it?
12. Sketch a PostgreSQL query scoring IQR by `(channel,business_date)` and list at least eight metadata fields to store for auditing.

### 21.1. Suggested Answers

**Questions 1–2: cohort A.** With \(n=11\), Q1 position is \(1+10(0.25)=3.5\), interpolating between 13 and 14 → **Q1=13.5**. Median at position 6 → **16**. Q3 at position \(8.5\), between 18 and 19 → **18.5**. IQR = **5**. Lower = \(13.5-1.5(5)=\boxed{6}\); upper = \(18.5+7.5=\boxed{26}\). **80 > 26**, so `IQR_OUTLIER`.

**Questions 3–4: cohort B.** \(n=9\): Q1=3rd value = **90**, median=5th value = **100**, Q3=7th value = **110**, IQR=**20**. Lower = **60**, upper = **140**. Under \(x>U\), **140 exactly on the upper fence is not flagged**.

**Question 5.** Replacing 140 with **145** leaves positions 3, 5, and 7 of the 9-element sequence unchanged, so Q1=90, median=100, Q3=110, and upper=140 **stay the same**. Since **145 > 140**, the last observation becomes `IQR_OUTLIER`.

**Question 6.** The two cohorts may have different price/quantity scales; a combined IQR widens the interval and hides anomalies inside each group, just like the WEB/STORE case in the main lesson.

**Question 7.** Cohort A still has **11 valid values** out of **12 input rows**, eligibility coverage = **11/12 ≈ 91.67%**. NULL must not be replaced with 0 to compute quantiles.

**Question 8.** Cohort C has \(n=3<8\), giving `UNKNOWN_INSUFFICIENT_BASELINE` per the example contract; consider a historical baseline for the same cohort, an evidenced parent cohort, or manual review. Do not force PASS.

**Question 9.** Cohort D has Q1=Q3=100, so **IQR=0**. Needs `REVIEW_ZERO_IQR` or an approved fixed-value business rule; do not auto-PASS all rows or add an arbitrary epsilon.

**Question 10.** Examples: a customer legitimately buying in very large quantities; an order containing high-end luxury bundles; a corporate contract order larger than retail orders. Groupings/business context are needed to verify.

**Question 11.** Reporting 5% solely over scorable rows hides the fact that **30% of records were never evaluated**. Report both eligibility and baseline evaluation coverage, reasons for missing samples, and breakdown by source/cohort.

**Question 12.** Sketch:

~~~sql
WITH valid AS (
    SELECT channel, business_date, amount_vnd
    FROM orders
    WHERE amount_vnd IS NOT NULL AND amount_vnd > 0
),
q AS (
    SELECT channel, business_date, COUNT(*) AS n,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount_vnd::DOUBLE PRECISION
        ) AS q1,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount_vnd::DOUBLE PRECISION
        ) AS q3
    FROM valid
    GROUP BY channel, business_date
)
SELECT
    v.channel, v.business_date, v.amount_vnd,
    q.q1, q.q3,
    CASE
        WHEN q.n < 8 THEN 'UNKNOWN_INSUFFICIENT_BASELINE'
        WHEN q.q3 = q.q1 THEN 'REVIEW_ZERO_IQR'
        WHEN v.amount_vnd < q.q1 - 1.5*(q.q3-q.q1)
          OR v.amount_vnd > q.q3 + 1.5*(q.q3-q.q1)
            THEN 'IQR_OUTLIER'
        ELSE 'IN_RANGE'
    END AS result_code
FROM valid AS v
JOIN q USING (channel, business_date);
~~~

This sketch **covers only valid rows**: for production monitoring, **LEFT JOIN back to the full input**, classify NULL/invalid, check time/snapshot bounds, and store complete outcomes as in Section 12 so unscorable rows do not vanish.

Minimum metadata: `run_id`, `order_id`, `source_system`, `channel`, `business_date`, `amount_vnd`, `unit`, `sample_n`, `q1`, `median`, `q3`, `iqr`, `lower_fence`, `upper_fence`, `k`, `percentile_method`, `baseline_snapshot_id`, `rule_version`, `evaluated_at`, `result_code`, `review_status`, `evidence_ref`.

## 22. Implementation Checklist

- [ ] Defined **grain, unit, cohort, business date, and snapshot/as-of** accurately.
- [ ] Filtered/logged **missing, invalid, sentinel, wrong-unit** rows prior to computing quantiles.
- [ ] Locked **`PERCENTILE_CONT` vs. `PERCENTILE_DISC`** and tested interpolation.
- [ ] Published **Q1, median, Q3, IQR, k, lower/upper fences, and boundary comparisons**.
- [ ] Established policies for **minimum n, IQR=0, baseline fallback, and UNKNOWN**.
- [ ] Validated **group-specific thresholds** rather than arbitrarily pooling distributions.
- [ ] Monitored both **anomaly rate and evaluation coverage**.
- [ ] Established historical baselines and **median/quantile drift** monitoring if running online.
- [ ] Persisted **raw data, baseline snapshot, rule version, as-of, finding, and evidence**.
- [ ] Tested **boundary values, NULL, invalid, extreme values, small groups, heavily skewed data**.
- [ ] Established **review, correction, backfill, and versioned result** workflows without auto-deleting/capping raw.
- [ ] Assigned owners, severities, and concrete actions for **suspicious but unverified values**.

## 23. Key Takeaways

- **Q1/P25 and Q3/P75** describe the middle half; **IQR = Q3 − Q1**.
- Standard **Tukey fences** are \([Q_1-1.5\mathrm{IQR},\ Q_3+1.5\mathrm{IQR}]\); only observations **outside** this interval are flagged under this rule.
- Lock the **quantile method**: `PERCENTILE_CONT` interpolates, whereas `PERCENTILE_DISC` selects an observed value.
- **Separate distributions by appropriate cohorts**: pooling WEB and STORE in the example hides both per-channel outliers.
- **NULL/invalid** values are not statistical outliers; enforce an **eligibility gate** and store distinct outcomes.
- **Zero IQR, small samples, skewed/multi-modal data, and drift** require REVIEW/UNKNOWN states or evidenced baselines.
- **An outlier is an investigation candidate, not a defective-data verdict.** Only ground truth or source documents verify accuracy.
- SQL/Java must retain **denominators, baselines, thresholds, timestamps, and versions**, preserving original values when corrections are needed.

In **DATA_QUALITY**, anomaly detection using quantiles and IQR transforms the question "is this value big?" into a verifiable one: **"relative to which group, window, and baseline does it exceed which threshold, and what does the business evidence say?"** When scope, coverage, and finding lifecycles are properly controlled, IQR helps monitor anomalies without sacrificing **completeness, validity, accuracy, consistency, uniqueness, or timeliness**.
