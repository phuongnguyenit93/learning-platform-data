# Distinguishing Statistical Outliers, Business Exceptions, and Data Defects

## 1. An Unusual Value Is Not Necessarily Wrong Data

A payment pipeline records most transactions in a retail channel in the range of 90–130 currency units. Suddenly, a transaction of **1,000** appears. There are at least three explanations:

1. **Statistical outlier:** the 1,000 transaction differs clearly from the reference distribution. This is a **signal** that requires review, without yet determining whether it is right or wrong.
2. **Legitimate business exception:** the customer genuinely bought in bulk, with a campaign code or verified supporting documentation. The transaction is still statistically distinct, but it is **not a data defect**.
3. **Data defect:** the source recorded 1,000 instead of 100 due to a unit error, an extra digit, duplicate records, wrong mapping, or contract violation. This case requires **evidence** from the contract, business logic, or an authoritative source.

A transaction of **160** may be an outlier without verified supporting documents yet: the right conclusion is **needs investigation**, not automatically marking `FAIL` and not rounding it to the mean value. A `NULL` transaction or a negative amount of type `SALE` may **violate an explicit data rule**, even though it cannot be included in standard percentile calculations.

Therefore, in the **DATA_QUALITY** module, we must separate **signal detection** (*detection*) from **root-cause verification** (*investigation*) and **handling decision** (*disposition*). These steps interact with completeness, validity, accuracy, consistency, uniqueness, and timeliness, rather than replacing those quality dimensions.

**One sentence to remember:** *an outlier is not synonymous with an error; a verified exception does not mean skipping all checks; wrong data can look completely normal statistically.*

### Learning Objectives

After this lesson, learners can:

1. Distinguish **statistical rarity**, **rare but valid business events**, **data contract violations**, and **cases with insufficient evidence**.
2. Choose the right population, grain, segmentation, reference period, detection method, and thresholds, avoiding a single threshold for mixed data.
3. Compute IQR and explain the limitations of IQR, z-score, robust z-score, quantiles, and time-based rules.
4. Check completeness, validity, uniqueness, and data relationships **before** anomaly scoring; do not let a defective record skew the baseline.
5. Classify traceably using PostgreSQL and Java 17; separate **statistical flags**, **DQ outcomes**, and **business dispositions**.
6. Compute metrics with the right denominators, manage review backlogs, quality gates, quarantine, drift monitoring, and versioned replay.

## 2. Four States That Should Not Be Collapsed Into One "Anomalous" Label

| Concept | Confirmation Condition | Example | Can It Be Called Wrong Data Immediately? |
|---|---|---|---|
| **Statistical outlier** | Value exceeds the chosen model/baseline threshold. | Order of 160 when the IQR upper fence is around 133. | **No**; it is only a signal. |
| **Legitimate business exception** | A rare/special event **with appropriate evidence and policy**. | Bulk order of 1,000 with documentation and a valid campaign code. | **No**, provided mandatory constraints are still met. |
| **Confirmed data defect** | Violates contract, cross-checks, or the source confirmed incorrect information. | `amount IS NULL` when required; negative `SALE` when prohibited by contract. | **Yes** for the rule proving the violation. |
| **Inconclusive suspect** | Unusual value, but insufficient evidence of right/wrong. | Transaction of 160 without verification documents yet. | **Not yet**; `REVIEW/NOT_EVALUATED` for the accuracy conclusion. |

Crucially, these categories are **not mutually exclusive on the same axis**. A transaction of 1,000 can simultaneously be:

- `statistical_flag = OUTLIER_HIGH`;
- `contract_validity = PASS`;
- `business_disposition = VERIFIED_EXCEPTION`;
- `accuracy_outcome = PASS` **if** there is sufficiently reliable document reconciliation.

A transaction of 10,000 can simultaneously exceed the IQR and violate the 5,000 contract ceiling, but the pipeline should **prioritize recording `OUT_OF_CONTRACT_RANGE` as an input error**, rather than using the IQR exceedance as the sole evidence. A transaction of 110 can lie within the normal range yet still have the wrong receiving account or a duplicate event ID; correctness/uniqueness rules must catch that error.

### 2.1. Two Different Meanings of "Exception" in Operations

**Business exception** is a genuinely rare/special business event; it may be **fully permitted** by the contract, such as a promotional campaign.

**Rule exception/waiver** is a **decision allowing a rule to be bypassed** through a formal process: approver, source/customer scope, reason, effective period, evidence, and expiration time. Not every business exception needs a waiver, and a waiver **does not turn wrong data into right data**.

For example: the system allows a bulk order of 1,000 under a 5,000 ceiling, though this amount is rare — a **verified business exception**, with no validity rule breached. Conversely, a 6,000 order when the mandatory ceiling is 5,000 **violates the rule**; if a special exception approval policy applies, it must record **violation + approved waiver** per contract, without silently erasing the original `FAIL` trace.

### 2.2. Do Not Use "Outlier" as a Legal or Business Verdict

Anomaly detection can support data profiling, detect broken pipelines, or trigger alerts requiring investigation. It does not by itself prove fraud, individual misconduct, illegal transactions, or business wrongdoing. Those determinations require independent data, an approval process, and the right to explanation.

## 3. Define Grain, Population, and Baseline Before Computing Thresholds

Suppose a dataset consists of **sales events** with the following fields:

```text
raw_sales(
    run_id, ingest_row_id, source_event_id, order_id,
    event_type, channel, currency, event_at, ingested_at,
    amount, exception_code, evidence_status,
    source_system, source_version
)
```

Example conventions:

- Raw grain: **one message receipt** `ingest_row_id`.
- Amount quality grain: **one logical event** `(source_system, source_event_id)` after proven retry deduplication.
- `event_type = SALE`; the contract specifies `amount IS NOT NULL` and `0 <= amount <= 5,000`. The value `0` is allowed, so **do not treat 0 as missing**.
- Only compare events with `channel = RETAIL`, `currency = VND`, the same event type, and compatible data cutoffs.
- A `BULK_ORDER` or `CAMPAIGN` may be a proven business exception, yet must still lie within the valid domain and have verified evidence.
- The training IQR baseline consists of **eight verified ordinary transactions**, not all new receipts from today.

### 3.1. Why Must We Segment?

| Data Group | Characteristics | What If Compared Against One Shared Baseline? |
|---|---|---|
| Individual retail orders | Small values, high frequency. | Reasonable for detecting unusual spikes within this group. |
| Bulk orders | Larger values and different distribution. | Legitimate bulk orders could be flagged en masse. |
| Refunds | May be negative or use separate signs/markers. | Applying `SALE >= 0` to refunds will generate false errors. |
| Foreign currency transactions | Different currency units and exchange rates. | A value of 100 USD cannot be directly compared to 100 VND. |
| Seasonal/promotional goods | Mean and variance change across periods. | An old baseline may generate many false alerts. |

Before selecting a model, lock down **business calendar, timezone, currency, channel, event_type, measurement unit, customer/product segmentation, window, and freshness**. A value is only "unusually high" relative to **a specific reference population**.

### 3.2. Baselines Must Not Be Trained on Unresolved Defective Data

If a mis-mapped value of `10,000` and three retries of the same event are included in the reference set, quantiles and observation counts can be skewed. You should use:

1. Data with sufficient coverage and quality conclusions at the required level.
2. Values at the right grain after retry deduplication / version reconciliation.
3. Segments that are stable in structure and units.
4. A versioned reference time range; exclude future data for historical runs.
5. A mechanism to exclude/mark valid business exception events if the baseline's purpose is **ordinary activity**, rather than silently dropping all large values.

**Data leakage:** if the threshold for the day under check is calculated using that same day's events, a batch-wide defect wave can pull the threshold along with the error and mask anomalies. Separate the **approved baseline** from the **scoring set**, or explicitly specify a controlled rolling window method.

## 4. Statistical Outlier Detection Methods

### 4.1. IQR (Interquartile Range) and Tukey Fences

For a numeric set with an appropriate distribution, compute:

\[
\mathrm{IQR} = Q_3-Q_1
\]

\[
\mathrm{LowerFence} = Q_1-k\,\mathrm{IQR}
\qquad
\mathrm{UpperFence} = Q_3+k\,\mathrm{IQR}
\]

Typically `k = 1.5` is chosen as a **reference heuristic**, not a statutory standard or proof of error. Rows below the lower fence or above the upper fence receive a **statistical flag**.

Baseline of eight training amounts (sorted):

```text
90, 95, 100, 100, 105, 110, 120, 130
```

In PostgreSQL, `percentile_cont` uses continuous interpolation. With `n = 8`, the 1-based position is `1 + (n-1)*p`:

- `Q1 = 98.75`: interpolated between position 2 (`95`) and 3 (`100`).
- `Q3 = 112.50`: interpolated between position 6 (`110`) and 7 (`120`).
- `IQR = 13.75`.
- `Lower = 98.75 - 1.5 × 13.75 = 78.125`.
- `Upper = 112.50 + 1.5 × 13.75 = 133.125`.

Therefore:

- `105`, `98`, and `130` **do not exceed the fences**.
- `160`, `400`, and `1,000` **exceed the upper fence**.
- `10,000` also exceeds the upper fence if looking only at the number, but it already **FAILs contract range** and must be handled as an input error before entering the valid statistical set.
- `NULL` has no numeric value for z-score/IQR calculation; it requires a separate **completeness** rule.

**Warning:** only eight baseline points is far too few to treat the `133.125` threshold as production-grade. It only illustrates the calculation and the distinction between a **statistical signal** and a **data violation**. In a real system, there must be `min_baseline_count`, evaluation of distribution stability, and threshold sensitivity by segment; if samples are insufficient, return `NOT_EVALUATED_BASELINE_INSUFFICIENT` instead of treating all valid transactions as non-anomalous.

### 4.2. Classical Z-Score

\[
z=\frac{x-\mu}{\sigma}
\]

Where `μ` is the mean and `σ` is the standard deviation of the baseline. A rule such as `|z| > 3` is only a **design threshold**, appropriate when the model/distribution allows.

**Drawback:** mean and standard deviation are sensitive to extreme values. If data errors or several 10,000 values are mixed into the baseline, both `μ` and `σ` shift; that can degrade error detection capability.

### 4.3. Median and MAD (Robust Z-Score)

`MAD = median(|x_i - median(x)|)` is less affected by extreme values than standard deviation. A commonly used formula is:

\[
z_{\mathrm{robust}}
=\frac{0.6745\,(x-\mathrm{median})}{\mathrm{MAD}}
\]

Use only when `MAD > 0`, the definition/threshold is settled, and the distribution is explainable. If most values are identical so `MAD = 0`, **never divide by 0 or flag all other values as errors**; use an alternative method or return `NOT_EVALUATED`.

### 4.4. Quantiles, Time-Based Rules, and Business Rules

| Technique | Useful When | Cautions |
|---|---|---|
| IQR | Two-sided detection in distributions without strict normality assumptions. | Strongly skewed distributions, small n, and multi-modal groups. |
| Z-score | Sufficiently stable baseline where standard deviation is meaningful. | Sensitive to outliers; not automatically suited for skewed data. |
| Median/MAD | Wanting robustness against a few extreme points. | MAD equals 0, many discrete values/ties. |
| P95/P99 quantiles | Monitoring the upper tail by volume. | Do not treat every value above P99 as an error; thresholds shift with training sets. |
| Rolling trend/change point | Observing changes by day/hour/shift. | Seasonality, holidays, source/segment changes, late-arriving data. |
| Business rules | Clear valid domain or validation relationships exist. | Must version the contract; do not use statistics to invent rules automatically. |
| Independent reconciliation | Invoices, inventory, ledger, or authoritative APIs exist. | Reference data can be stale or have different effective times. |

A statistical threshold is a **detection tool**. The rule `SALE amount <= 5,000` in this lesson is an **illustrative contract**; if a row exceeds the ceiling, it is a **validity FAIL per contract**, without waiting for IQR.

## 5. The 17-Receipt Dataset: Four Different Outcomes

All rows belong to source `POS`, `channel=RETAIL`, `currency=VND`, `event_type=SALE`, in the same evaluation snapshot. Each `source_event_id` corresponds to one `order_id`, **except r13 which is a proven duplicate receipt of r05**. The first eight rows are approved as the ordinary baseline. These illustrative figures do not represent transaction levels in any real industry.

| Receipt | Event ID | Order | Amount | Exception / Evidence | Preliminary Classification |
|---|---|---|---:|---|---|
| `r01` | `e01` | O001 | 90 | Ordinary, approved baseline. | Valid, non-outlier. |
| `r02` | `e02` | O002 | 95 | Ordinary, approved baseline. | Valid, non-outlier. |
| `r03` | `e03` | O003 | 100 | Ordinary, approved baseline. | Valid, non-outlier. |
| `r04` | `e04` | O004 | 100 | Ordinary, approved baseline. | Valid, non-outlier. |
| `r05` | `e05` | O005 | 105 | Ordinary, approved baseline. | Valid, non-outlier. |
| `r06` | `e06` | O006 | 110 | Ordinary, approved baseline. | Valid, non-outlier. |
| `r07` | `e07` | O007 | 120 | Ordinary, approved baseline. | Valid, non-outlier. |
| `r08` | `e08` | O008 | 130 | Ordinary, approved baseline. | Valid, non-outlier. |
| `r09` | `e09` | O009 | 1,000 | `BULK_ORDER`, evidence VERIFIED. | **Statistical outlier + verified business exception**. |
| `r10` | `e10` | O010 | 10,000 | No permitted exception. | **FAIL** 5,000 contract ceiling; root cause pending verification. |
| `r11` | `e11` | O011 | −20 | Negative `SALE`; if a refund, must have a different type. | **FAIL** non-negative SALE rule. |
| `r12` | `e12` | O012 | `NULL` | Missing amount. | **FAIL** completeness, excluded from IQR. |
| `r13` | `e05` | O005 | 105 | Same event ID and logical payload as `r05`. | **Physical retry**, not a new order. |
| `r14` | `e14` | O014 | 105 | Ordinary, not in baseline. | Valid, non-outlier. |
| `r15` | `e15` | O015 | 400 | `CAMPAIGN`, evidence VERIFIED. | **Statistical outlier + verified business exception**. |
| `r16` | `e16` | O016 | 98 | Ordinary, not in baseline. | Valid, non-outlier. |
| `r17` | `e17` | O017 | 160 | No exception evidence yet. | **Statistical outlier + REVIEW**, error not yet concluded. |

**All of `r01–r08` are confirmed ordinary training data; `r09–r17` are the current candidate events to score.** Placing the eight baseline rows in the same example table only makes the hands-on query self-contained; in production, baseline and candidate sets must be fixed across separate times/runs to avoid leakage.

### 5.1. Classification After Preflight and IQR

| Final Group at **Logical Event** Level | Event IDs | Count |
|---|---|---:|
| Valid, not statistically flagged | `e01–e08, e14, e16` | **10** |
| Valid, verified business exception, still an outlier | `e09, e15` | **2** |
| Domain-valid, outlier needing investigation | `e17` | **1** |
| Confirmed input/contract error | `e10, e11, e12` | **3** |
| **Total logical events** | | **16** |

Plus **one surplus retry receipt** `r13` ⇒ **17 physical receipts** total. One of the 16 logical events, `e05`, has two receipts; only one is used for the amount check, yet `retry_count` must still be measured.

### 5.2. Computing Metrics Correctly

Out of **16 logical events**:

- **3 events FAIL the input contract:** `3/16 = 18.75%`.
- **13 events have valid amounts** for statistical scoring.
- **3 statistical outliers** (`e09, e15, e17`) out of 13 valid events: `3/13 ≈ 23.08%`.
- Among the three outliers, **2 verified business exceptions**, **1 pending review**. Do not call `2/3` the "detector accuracy rate" because `e17` has no right/wrong label yet and there is no full ground truth.
- **10 ordinary/within-fence events**, **2 verified outliers**, **1 review**, **3 input FAIL** ⇒ **16 logical events** total.
- **1 retry receipt** out of **17 physical receipts**, roughly **5.88%** surplus receipts due to retries in the example.

**Do not add 18.75% and 23.08% into "41.83% errors"**: the two rates use **different denominators** and the outlier group is not synonymous with errors. To present a single logical-event-level breakdown with mutually exclusive classes, use the 10/2/1/3 groups in the table, which sum to 16.

## 6. Processing Workflow: Rules First, Statistics Second, Evidence Last

```mermaid
flowchart TD
    A["Raw receipts + expected manifest"] --> B["Lock grain, source snapshot, cutoff"]
    B --> C["Check IDs, dedupe retries with evidence"]
    C --> D{"Input complete, valid type/domain?"}
    D -->|No| E["INPUT_FAIL + reason + quarantine"]
    D -->|Yes| F["Select matching / versioned baseline"]
    F --> G{"Baseline sufficiently reliable?"}
    G -->|No| H["STAT_NOT_EVALUATED / review policy"]
    G -->|Yes| I["Compute IQR or model score"]
    I --> J{"Exceeds statistical threshold?"}
    J -->|No| K["NOT_FLAGGED (does not mean accurate)"]
    J -->|Yes| L{"Valid business exception evidence?"}
    L -->|Yes| M["VERIFIED_EXCEPTION + keep outlier flag"]
    L -->|Not yet| N["REVIEW_PENDING + preserve raw"]
    L -->|Violated| O["CONFIRMED_DATA_ERROR + evidence"]
    E --> P["DQ metrics + provenance + quality gate"]
    H --> P
    K --> P
    M --> P
    N --> P
    O --> P
```

### 6.1. Distinguishing Three Data Axes in the Result Table

| Axis | Example Values | Role |
|---|---|---|
| **Data contract outcome** | `PASS`, `FAIL`, `NOT_EVALUATED` | Conclusion on completeness/validity/uniqueness per defined rules. |
| **Statistical flag** | `NOT_FLAGGED`, `OUTLIER_LOW`, `OUTLIER_HIGH`, `NOT_EVALUATED` | Degree of deviation from the reference distribution. |
| **Business disposition** | `ORDINARY`, `VERIFIED_EXCEPTION`, `REVIEW_PENDING`, `CONFIRMED_ERROR` | Decision based on evidence and owner, updatable over time. |

A group with `contract = FAIL` may lack a `statistical flag` due to missing values or ineligibility. A group with `contract = PASS` and `statistical flag = NOT_FLAGGED` **does not guarantee accuracy**; some mapping errors can keep values inside the "normal" range.

**Do not use a validity rule `PASS` as automatic proof that a business exception is valid**, and do not use `VERIFIED_EXCEPTION` as a reason to delete all monitoring flags in subsequent periods.

### 6.2. What Evidence Should a Business Exception Have?

For `BULK_ORDER` or `CAMPAIGN`:

1. `exception_code` belongs to the permitted catalog and matches the transaction type.
2. An `evidence_reference` or related transaction/contract/invoice exists.
3. The evidence has been verified, with an `approval_state` and an authorized person/process.
4. The evidence **applies to the exact event ID, tenant, channel, and effective time**.
5. It does not conflict with hard constraints such as data type, currency, prohibited negatives, or defined ceilings.
6. The decision has a version, timestamp, and revocability/re-review capability.

Merely having the string `exception_code = 'VIP'` in the source record is **not** enough to certify a valid outlier; if the source self-assigns "VIP" to every large value, the detector will be neutralized. In the example, `evidence_status = VERIFIED` is the **result of external reconciliation**, not an unverified self-declared flag.

### 6.3. Suspect Signals Need Triage Tiers Instead of a Single Threshold

- **Magnitude:** how far beyond the fence, variation relative to median or prior period.
- **Spread:** a single event, an entire source, or multiple partitions shifting together?
- **Source reliability:** are event ID/mapping and evidence complete?
- **Impact:** low-materiality statistical reporting, actual settlement, entitlement provisioning, or financial accounting?
- **Explainability:** campaigns, seasonality, new pricing, source policy changes?
- **SLA:** should it be held for verification or published provisionally with warnings?

Quarantine/publish decisions must be based on **impact level and contract**, not solely on distance from the upper fence.

## 7. PostgreSQL: Classifying 17 Receipts Across Three Axes

The standalone SQL snippet below runs on PostgreSQL, including `VALUES` data, deduplicating receipt `r13`, computing IQR thresholds from **eight approved baseline events**, checking the `SALE` contract, and classifying each **logical event**.

**Simplifying assumptions:** all events come from one `POS` source, same channel/unit/tenant/snapshot; `source_event_id` is non-null; `ingest_row_id` is unique; no event ID has conflicting payloads; `evidence_status = VERIFIED` has been **externally verified**. In production, preflight checks on `source_event_id` and metadata must run first; if the same event ID contains two different payloads, **do not arbitrarily use MIN(row_id) to pick one**.

### 7.1. A Single SQL Query Reproducing the Example

```sql
WITH
raw(
    ingest_row_id, source_event_id, order_id, amount,
    exception_code, evidence_status, approved_baseline
) AS (
    VALUES
        ('r01','e01','O001',  90::numeric,NULL::text,'NONE',    TRUE),
        ('r02','e02','O002',  95::numeric,NULL::text,'NONE',    TRUE),
        ('r03','e03','O003', 100::numeric,NULL::text,'NONE',    TRUE),
        ('r04','e04','O004', 100::numeric,NULL::text,'NONE',    TRUE),
        ('r05','e05','O005', 105::numeric,NULL::text,'NONE',    TRUE),
        ('r06','e06','O006', 110::numeric,NULL::text,'NONE',    TRUE),
        ('r07','e07','O007', 120::numeric,NULL::text,'NONE',    TRUE),
        ('r08','e08','O008', 130::numeric,NULL::text,'NONE',    TRUE),
        ('r09','e09','O009',1000::numeric,'BULK_ORDER','VERIFIED',FALSE),
        ('r10','e10','O010',10000::numeric,NULL::text,'NONE',   FALSE),
        ('r11','e11','O011', -20::numeric,NULL::text,'NONE',    FALSE),
        ('r12','e12','O012',NULL::numeric,NULL::text,'NONE',   FALSE),
        ('r13','e05','O005', 105::numeric,NULL::text,'NONE',    TRUE),
        ('r14','e14','O014', 105::numeric,NULL::text,'NONE',    FALSE),
        ('r15','e15','O015', 400::numeric,'CAMPAIGN','VERIFIED', FALSE),
        ('r16','e16','O016',  98::numeric,NULL::text,'NONE',    FALSE),
        ('r17','e17','O017', 160::numeric,NULL::text,'NONE',    FALSE)
),
event_profile AS (
    SELECT
        source_event_id,
        COUNT(*) AS raw_receipts,
        COUNT(DISTINCT (
            order_id, amount, exception_code,
            evidence_status, approved_baseline
        )) AS logical_payload_variants,
        MIN(ingest_row_id) AS representative_row_id
    FROM raw
    GROUP BY source_event_id
),
logical_events AS (
    -- Pick one receipt ONLY when verified that the same event ID has one payload.
    SELECT
        r.ingest_row_id, r.source_event_id, r.order_id,
        r.amount, r.exception_code, r.evidence_status,
        r.approved_baseline, p.raw_receipts
    FROM raw AS r
    JOIN event_profile AS p
      ON p.source_event_id = r.source_event_id
     AND p.representative_row_id = r.ingest_row_id
    WHERE p.logical_payload_variants = 1
),
baseline AS (
    SELECT amount
    FROM logical_events
    WHERE approved_baseline
      AND amount IS NOT NULL
      AND amount BETWEEN 0 AND 5000
      AND exception_code IS NULL
),
quartiles AS (
    SELECT
        COUNT(*) AS baseline_count,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount::double precision
        ) AS q1,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount::double precision
        ) AS q3
    FROM baseline
),
thresholds AS (
    SELECT
        baseline_count, q1, q3,
        (q1 - 1.5 * (q3 - q1)) AS lower_fence,
        (q3 + 1.5 * (q3 - q1)) AS upper_fence
    FROM quartiles
),
contract_checked AS (
    SELECT e.*, t.baseline_count, t.q1, t.q3,
        t.lower_fence, t.upper_fence,
        CASE
            WHEN e.amount IS NULL THEN 'MISSING_AMOUNT'
            WHEN e.amount < 0 THEN 'NEGATIVE_SALE_AMOUNT'
            WHEN e.amount > 5000 THEN 'AMOUNT_ABOVE_CONTRACT_LIMIT'
            ELSE 'OK'
        END AS input_reason
    FROM logical_events AS e
    CROSS JOIN thresholds AS t
),
scored AS (
    SELECT c.*,
        CASE
            WHEN input_reason <> 'OK'
                THEN 'NOT_EVALUATED_INPUT'
            WHEN baseline_count < 8
                OR q1 IS NULL OR q3 IS NULL
                THEN 'NOT_EVALUATED_BASELINE'
            WHEN amount::double precision < lower_fence
                THEN 'OUTLIER_LOW'
            WHEN amount::double precision > upper_fence
                THEN 'OUTLIER_HIGH'
            ELSE 'NOT_FLAGGED'
        END AS statistical_flag
    FROM contract_checked AS c
)
SELECT
    source_event_id, ingest_row_id AS representative_row_id,
    raw_receipts, amount, input_reason, statistical_flag,
    CASE
        WHEN input_reason <> 'OK' THEN 'INPUT_DATA_ERROR'
        WHEN statistical_flag LIKE 'NOT_EVALUATED%'
            THEN 'NOT_EVALUATED'
        WHEN statistical_flag IN ('OUTLIER_LOW','OUTLIER_HIGH')
         AND exception_code IN ('BULK_ORDER','CAMPAIGN')
         AND evidence_status = 'VERIFIED'
            THEN 'VERIFIED_BUSINESS_EXCEPTION'
        WHEN statistical_flag IN ('OUTLIER_LOW','OUTLIER_HIGH')
            THEN 'REVIEW_PENDING'
        ELSE 'ORDINARY_NOT_FLAGGED'
    END AS disposition,
    ROUND(q1::numeric, 3) AS baseline_q1,
    ROUND(q3::numeric, 3) AS baseline_q3,
    ROUND(lower_fence::numeric, 3) AS lower_fence,
    ROUND(upper_fence::numeric, 3) AS upper_fence
FROM scored
ORDER BY source_event_id;
```

### 7.2. Reading Results Without Confusing Signals and Errors

| Event | Input reason | Statistical flag | Business disposition |
|---|---|---|---|
| `e01–e08, e14, e16` | `OK` | `NOT_FLAGGED` | `ORDINARY_NOT_FLAGGED` |
| `e09` (1,000) | `OK` | `OUTLIER_HIGH` | `VERIFIED_BUSINESS_EXCEPTION` |
| `e10` (10,000) | `AMOUNT_ABOVE_CONTRACT_LIMIT` | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e11` (−20) | `NEGATIVE_SALE_AMOUNT` | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e12` (null) | `MISSING_AMOUNT` | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e15` (400) | `OK` | `OUTLIER_HIGH` | `VERIFIED_BUSINESS_EXCEPTION` |
| `e17` (160) | `OK` | `OUTLIER_HIGH` | `REVIEW_PENDING` |

The columns `baseline_q1 = 98.750`, `baseline_q3 = 112.500`, `lower_fence = 78.125`, and `upper_fence = 133.125` are constant across the example run. `r13` does not generate a 17th event; it sets `raw_receipts = 2` for `e05`.

**Three implementation notes:**

1. `PERCENTILE_CONT` uses `double precision`, which suffices for illustration; if exact currency boundary thresholds or statutory rounding rules are required, establish a clear numeric/rounding policy. Do not rely on tiny floating-point differences to automatically block financial transactions.
2. `baseline_count >= 8` is a minimum condition **for the training example**, not a production recommendation. Production needs a sample size justified by testing, segmentation, and confidence levels; if insufficient, return `NOT_EVALUATED_BASELINE`.
3. `evidence_status = VERIFIED` must come from an **authoritative reconciliation result** tied to the exact event/time. If it is merely a self-declared label in raw data, do not conclude `VERIFIED_BUSINESS_EXCEPTION`.

### 7.3. The Problem of One Event ID Having Different Payloads

If `r13` is changed to amount 106 while keeping `source_event_id = e05`, `COUNT(DISTINCT (...))` for `e05` becomes 2. The sample query excludes that event from `logical_events`, meaning it is ineligible for scoring. **In a real pipeline, you must explicitly record `CONFLICTING_EVENT_PAYLOAD` and `NOT_EVALUATED`**, rather than simply letting the event disappear from results.

Before running the analytical query, run a preflight check:

```sql
-- Preflight 1: missing event ID; keep the receipt list for quarantine.
SELECT ingest_row_id, source_system, order_id
FROM raw_sales
WHERE run_id = :run_id
  AND (
      source_event_id IS NULL
      OR BTRIM(source_event_id) = ''
  );

-- Preflight 2: same event ID but different logical payloads.
-- Partition by source/tenant per the source contract.
SELECT
    source_system, source_event_id,
    COUNT(*) AS receipt_count,
    COUNT(DISTINCT (
        order_id, event_type, channel, currency,
        amount, exception_code, source_version
    )) AS payload_variants
FROM raw_sales
WHERE run_id = :run_id
  AND source_event_id IS NOT NULL
  AND BTRIM(source_event_id) <> ''
GROUP BY source_system, source_event_id
HAVING COUNT(DISTINCT (
    order_id, event_type, channel, currency,
    amount, exception_code, source_version
)) > 1;
```

These two queries intentionally separate **missing event ID at the receipt level** from **multiple payloads for the same ID at the logical event level**. Do not collapse all `source_event_id IS NULL` rows into one synthetic event, and do not arbitrarily pick one payload when an event ID conflicts. If event IDs are only unique within a tenant or batch, add those exact scope fields to `GROUP BY` and the matching key per the source contract.

This sample preflight query also **does not yet verify** `exception_code` or `evidence_status` against a registry; that is a separate step with an owner. When an event ID conflicts, **keep all raw rows**, and do not pick `MAX(amount)` or `MAX(ingested_at)` to hide the contradiction.

## 8. Production PostgreSQL: Versioned Baselines and Segmented Thresholds

In a multi-source pipeline, do not compute a single global `q1, q3` and apply it to all data. A governance model is needed:

```text
dq_anomaly_baseline(
    baseline_version, metric_name, event_type,
    source_system, channel, currency,
    valid_from, valid_to,
    population_count, q1, q3,
    lower_fence, upper_fence,
    training_cutoff, approval_state
)

dq_anomaly_results(
    run_id, source_event_id, rule_id, rule_version,
    baseline_version, input_outcome, statistical_flag,
    business_disposition, reason_code, evidence_reference,
    checked_at, owner
)
```

### 8.1. Ensuring Baseline Compatibility With the Scoring Set

Assume `validated_sales_events` is already type-standardized, retry-resolved, and has one logical event per key. Join on `metric_name`, `event_type`, `source_system`, `channel`, and `currency`; use only active **APPROVED** baselines:

```sql
SELECT
    e.run_id, e.source_event_id,
    e.event_type, e.channel, e.currency,
    e.amount,
    b.baseline_version,
    b.population_count,
    CASE
        WHEN e.amount IS NULL THEN 'INPUT_MISSING'
        WHEN e.event_type = 'SALE'
         AND (e.amount < 0 OR e.amount > 5000)
            THEN 'INPUT_CONTRACT_FAIL'
        WHEN b.baseline_version IS NULL
            THEN 'NOT_EVALUATED_NO_BASELINE'
        WHEN b.population_count < :min_baseline_count
            THEN 'NOT_EVALUATED_SMALL_BASELINE'
        WHEN e.amount < b.lower_fence THEN 'OUTLIER_LOW'
        WHEN e.amount > b.upper_fence THEN 'OUTLIER_HIGH'
        ELSE 'NOT_FLAGGED'
    END AS anomaly_flag
FROM validated_sales_events AS e
LEFT JOIN dq_anomaly_baseline AS b
  ON b.metric_name = 'SALE_AMOUNT'
 AND b.event_type = e.event_type
 AND b.source_system = e.source_system
 AND b.channel = e.channel
 AND b.currency = e.currency
 AND b.approval_state = 'APPROVED'
 AND b.valid_from <= e.event_at
 AND (b.valid_to IS NULL OR e.event_at < b.valid_to)
 AND b.training_cutoff <= :knowledge_cutoff
WHERE e.run_id = :run_id;
```

**Condition for a valid JOIN:** for each combination of metric/source/channel/currency and `event_at`, there must be **at most one active baseline version selected by the run**. If two versions overlap, `LEFT JOIN` multiplies events; you must check for overlapping effective ranges and block the run or select the exact version via an authoritative policy, **without using `DISTINCT` to mask configuration errors**.

The `SALE <= 5000` contract remains a training example; in production, use a rule table keyed by event type/source/effective period and rule version. Data of type `REFUND` also needs separate controls; do not apply SALE value domains to refunds.

### 8.2. Checking Two Defects Outside Statistical Scope

**Event duplication defects** require a dedicated uniqueness rule:

```sql
SELECT source_system, source_event_id, COUNT(*) AS raw_receipts
FROM raw_sales
WHERE run_id = :run_id
  AND source_event_id IS NOT NULL
GROUP BY source_system, source_event_id
HAVING COUNT(*) > 1;
```

This query only detects **multiple receipts**, not proven erroneous duplicates; payloads/revisions must be compared to separate valid retries from conflicts. A source resending an identical event may be a transport retry requiring idempotent deduplication rather than creating double revenue.

**Entire-batch missing data defects** cannot be seen merely by `WHERE amount IS NULL` on the received table. Reconcile against the expected manifest:

```sql
SELECT
    expected.source_system,
    expected.batch_id
FROM dq_expected_batches AS expected
LEFT JOIN dq_received_batches AS actual
  ON actual.source_system = expected.source_system
 AND actual.batch_id = expected.batch_id
 AND actual.run_id = :run_id
WHERE expected.run_id = :run_id
  AND actual.batch_id IS NULL;
```

An empty or missing batch must not be reported as "0 outliers, 100% quality". Population completeness and timeliness must be checked before interpreting anomaly rates.

## 9. Statistical Checks Under Shifting Distributions

### 9.1. When Old Thresholds Are No Longer Representative

Suppose a retail channel shifts to selling luxury products. Starting next month, values of 200–400 are normal. If the 90–130 baseline is still used, valid transactions will be flagged en masse.

This may be **concept/data drift** of the distribution or a product-mix shift, not an error by default. You need to:

- Compare observation counts, medians, IQRs, quantiles, and anomaly rates by **source, tenant, channel, day/week, pipeline version**.
- Check campaigns, holidays, pricing changes, units, or new schemas.
- Compare groups **with matching characteristics**, without mixing a new product line into an incompatible old baseline.
- Approve a new baseline version after analyzing **verified** data, rather than auto-updating to silence alerts.
- Preserve old results and record baseline transition / policy change milestones for before–after reconciliation.

If a source switches from VND to thousands of VND, many values may jump 1,000x simultaneously. Statistically there will be a massive shift, but the cause is a **unit/mapping defect**, not a genuine campaign. Check contracts and reconciliation before calling it valid business drift.

### 9.2. Useful Checks Beyond IQR

- **Row-level validity:** `amount IS NULL`, negative in SALE, contract ceiling exceeded, wrong currency.
- **Cross-field consistency:** `quantity × unit_price` must equal `amount` within an approved tolerance.
- **Time-series anomaly:** hourly transaction totals drop suddenly during peak hours; check batch presence and late-arriving events.
- **Cross-source reconciliation:** POS sales match ledger/delivery orders after adjusting for refunds/taxes/timing.
- **Duplicate spike:** receipt count increases without a corresponding rise in distinct event IDs, possibly indicating queue retries.
- **Composition shift:** one channel's share of total volume grows, changing the dataset-wide distribution.

An event that does not exceed IQR thresholds can still be wrong if `quantity × price` does not equal amount. An event with a high amount can be completely right if supported by documentation. Therefore, a pipeline never relies on just one detector.

## 10. Java 17: A Classifier Separating Rules, Scores, and Dispositions

A Java service can run before publishing or inside data quality orchestration. The example below receives **receipts** that are already properly typed and scoped to **one source, channel, currency, event type, tenant, and snapshot**. It:

1. Checks that `receiptId`, `eventId`, and `orderId` metadata are present.
2. Compares logical payloads of receipts sharing an `eventId`, **deduplicating only when identical**.
3. Verifies that events marked `approvedBaseline = true` satisfy the amount contract.
4. Computes `Q1`, `Q3` quantiles and Tukey fences using `BigDecimal`, avoiding floating-point errors from `double` on monetary values.
5. Evaluates `inputOutcome` first, `statisticalFlag` second.
6. Keeps `VERIFIED_BUSINESS_EXCEPTION` separate from `REVIEW_PENDING` and `INPUT_DATA_ERROR`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class SalesAnomalyClassifier {
    public enum InputOutcome { PASS, FAIL }
    public enum StatFlag {
        NOT_FLAGGED, OUTLIER_LOW, OUTLIER_HIGH,
        NOT_EVALUATED_INPUT, NOT_EVALUATED_BASELINE
    }
    public enum Disposition {
        ORDINARY_NOT_FLAGGED,
        VERIFIED_BUSINESS_EXCEPTION,
        REVIEW_PENDING,
        INPUT_DATA_ERROR,
        NOT_EVALUATED
    }

    public record Event(
        String receiptId,
        String eventId,
        String orderId,
        BigDecimal amount,
        String exceptionCode,
        boolean evidenceVerified,
        boolean approvedBaseline
    ) {}

    private record LogicalEvent(
        Event event, String representativeReceiptId, int receiptCount
    ) {}

    public record Result(
        String eventId,
        String representativeReceiptId,
        int receiptCount,
        BigDecimal amount,
        InputOutcome inputOutcome,
        String inputReason,
        StatFlag statisticalFlag,
        Disposition disposition,
        BigDecimal lowerFence,
        BigDecimal upperFence
    ) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    // Numeric equality: 100.0 and 100.00 represent the same amount
    // per the example contract; scale/format is checked by another rule.
    private static boolean sameAmount(
        BigDecimal left, BigDecimal right
    ) {
        if (left == null || right == null) return left == right;
        return left.compareTo(right) == 0;
    }

    private static boolean sameLogicalPayload(Event left, Event right) {
        return Objects.equals(left.orderId(), right.orderId())
            && sameAmount(left.amount(), right.amount())
            && Objects.equals(
                left.exceptionCode(), right.exceptionCode())
            && left.evidenceVerified() == right.evidenceVerified()
            && left.approvedBaseline() == right.approvedBaseline();
    }

    private static String inputReason(BigDecimal amount) {
        if (amount == null) return "MISSING_AMOUNT";
        if (amount.signum() < 0) return "NEGATIVE_SALE_AMOUNT";
        if (amount.compareTo(new BigDecimal("5000")) > 0)
            return "AMOUNT_ABOVE_CONTRACT_LIMIT";
        return "OK";
    }

    // Matches percentile_cont: linear interpolation over sorted order.
    // p in [0, 1], sorted is non-empty.
    private static BigDecimal percentileCont(
        List<BigDecimal> sorted, BigDecimal p
    ) {
        BigDecimal index = BigDecimal
            .valueOf(sorted.size() - 1).multiply(p);
        int low = index.setScale(
            0, RoundingMode.FLOOR).intValueExact();
        int high = index.setScale(
            0, RoundingMode.CEILING).intValueExact();
        BigDecimal frac = index.subtract(
            BigDecimal.valueOf(low));
        return sorted.get(low).add(
            sorted.get(high).subtract(sorted.get(low))
                .multiply(frac));
    }

    public static List<Result> classify(
        List<Event> rawReceipts, int minBaselineCount
    ) {
        Objects.requireNonNull(rawReceipts);
        if (minBaselineCount < 1)
            throw new IllegalArgumentException("Invalid baseline minimum");

        Map<String, List<Event>> receiptsByEventId = new HashMap<>();
        Map<String, Boolean> seenReceipt = new HashMap<>();

        for (Event event : rawReceipts) {
            Objects.requireNonNull(event);
            if (!present(event.receiptId())
                    || !present(event.eventId())
                    || !present(event.orderId())) {
                throw new IllegalArgumentException(
                    "Missing stable receipt/event/order ID");
            }
            if (seenReceipt.putIfAbsent(
                    event.receiptId(), Boolean.TRUE) != null) {
                throw new IllegalArgumentException(
                    "Duplicate technical receipt ID: " + event.receiptId());
            }
            receiptsByEventId
                .computeIfAbsent(
                    event.eventId(), id -> new ArrayList<>())
                .add(event);
        }

        List<LogicalEvent> logicalEvents = new ArrayList<>();
        for (var entry : receiptsByEventId.entrySet()) {
            List<Event> sameId = entry.getValue();
            Event first = sameId.get(0);
            for (Event receipt : sameId) {
                if (!sameLogicalPayload(first, receipt)) {
                    throw new IllegalArgumentException(
                        "CONFLICTING_EVENT_PAYLOAD: " + entry.getKey());
                }
            }
            Event representative = sameId.stream()
                .min(Comparator.comparing(Event::receiptId))
                .orElseThrow();
            logicalEvents.add(new LogicalEvent(
                representative, representative.receiptId(),
                sameId.size()));
        }

        List<BigDecimal> baseline = new ArrayList<>();
        for (LogicalEvent logical : logicalEvents) {
            Event e = logical.event();
            if (e.approvedBaseline()) {
                if (!"OK".equals(inputReason(e.amount()))
                        || e.exceptionCode() != null) {
                    throw new IllegalArgumentException(
                        "Invalid approved baseline event: " + e.eventId());
                }
                baseline.add(e.amount());
            }
        }
        baseline.sort(Comparator.naturalOrder());

        BigDecimal lowerFence = null;
        BigDecimal upperFence = null;
        if (baseline.size() >= minBaselineCount) {
            BigDecimal q1 = percentileCont(
                baseline, new BigDecimal("0.25"));
            BigDecimal q3 = percentileCont(
                baseline, new BigDecimal("0.75"));
            BigDecimal iqr = q3.subtract(q1);
            BigDecimal multiplier = new BigDecimal("1.5");
            lowerFence = q1.subtract(iqr.multiply(multiplier));
            upperFence = q3.add(iqr.multiply(multiplier));
        }

        List<Result> results = new ArrayList<>();
        for (LogicalEvent logical : logicalEvents) {
            Event e = logical.event();
            String reason = inputReason(e.amount());
            InputOutcome inputStatus = "OK".equals(reason)
                ? InputOutcome.PASS : InputOutcome.FAIL;

            StatFlag flag;
            if (inputStatus == InputOutcome.FAIL) {
                flag = StatFlag.NOT_EVALUATED_INPUT;
            } else if (lowerFence == null || upperFence == null) {
                flag = StatFlag.NOT_EVALUATED_BASELINE;
            } else if (e.amount().compareTo(lowerFence) < 0) {
                flag = StatFlag.OUTLIER_LOW;
            } else if (e.amount().compareTo(upperFence) > 0) {
                flag = StatFlag.OUTLIER_HIGH;
            } else {
                flag = StatFlag.NOT_FLAGGED;
            }

            Disposition disposition;
            if (inputStatus == InputOutcome.FAIL) {
                disposition = Disposition.INPUT_DATA_ERROR;
            } else if (flag == StatFlag.NOT_EVALUATED_BASELINE) {
                disposition = Disposition.NOT_EVALUATED;
            } else if (flag == StatFlag.OUTLIER_HIGH
                    || flag == StatFlag.OUTLIER_LOW) {
                boolean approvedException =
                    ("BULK_ORDER".equals(e.exceptionCode())
                     || "CAMPAIGN".equals(e.exceptionCode()))
                    && e.evidenceVerified();
                disposition = approvedException
                    ? Disposition.VERIFIED_BUSINESS_EXCEPTION
                    : Disposition.REVIEW_PENDING;
            } else {
                disposition = Disposition.ORDINARY_NOT_FLAGGED;
            }

            results.add(new Result(
                e.eventId(), logical.representativeReceiptId(),
                logical.receiptCount(), e.amount(),
                inputStatus, reason, flag, disposition,
                lowerFence, upperFence));
        }
        results.sort(Comparator.comparing(Result::eventId));
        return List.copyOf(results);
    }
}
```

### 10.1. Re-running the 17-Receipt Dataset

The example constructs the same data as the SQL query. Do not use `double` for monetary values; `String` representations are parsed via `BigDecimal`.

```java
import java.math.BigDecimal;
import java.util.List;

class SalesAnomalyDemo {
    static SalesAnomalyClassifier.Event receipt(
        String row, String event, String order, String amount,
        String exceptionCode, boolean verified, boolean baseline
    ) {
        return new SalesAnomalyClassifier.Event(
            row, event, order,
            amount == null ? null : new BigDecimal(amount),
            exceptionCode, verified, baseline);
    }

    public static void main(String[] args) {
        var inputs = List.of(
            receipt("r01","e01","O001","90", null,false,true),
            receipt("r02","e02","O002","95", null,false,true),
            receipt("r03","e03","O003","100",null,false,true),
            receipt("r04","e04","O004","100",null,false,true),
            receipt("r05","e05","O005","105",null,false,true),
            receipt("r06","e06","O006","110",null,false,true),
            receipt("r07","e07","O007","120",null,false,true),
            receipt("r08","e08","O008","130",null,false,true),
            receipt("r09","e09","O009","1000",
                "BULK_ORDER",true,false),
            receipt("r10","e10","O010","10000",null,false,false),
            receipt("r11","e11","O011","-20",null,false,false),
            receipt("r12","e12","O012",null,null,false,false),
            receipt("r13","e05","O005","105",null,false,true),
            receipt("r14","e14","O014","105",null,false,false),
            receipt("r15","e15","O015","400",
                "CAMPAIGN",true,false),
            receipt("r16","e16","O016","98",null,false,false),
            receipt("r17","e17","O017","160",null,false,false)
        );
        var results = SalesAnomalyClassifier.classify(inputs, 8);
        results.forEach(System.out::println);
        // 16 logical events, not 17.
        // e05: receiptCount = 2.
        // lower = 78.125, upper = 133.125.
        // e09/e15: VERIFIED_BUSINESS_EXCEPTION.
        // e17: REVIEW_PENDING.
        // e10/e11/e12: INPUT_DATA_ERROR.
    }
}
```

### 10.2. Java Implementation Notes

1. `HashMap` does not guarantee iteration order, so results are sorted by `eventId`; identical logical inputs and policy must yield the same output when the input list is shuffled.
2. `sameLogicalPayload` compares amounts using `BigDecimal.compareTo`; `100.0` and `100.00` are equal numeric values per this contract. If decimal scale is information that must be checked, create a separate format/scale rule.
3. Events sharing an event ID with differing payloads cause the code to **throw a preflight error**. Production should record `NOT_EVALUATED/CONFLICTING_EVENT_PAYLOAD` per event and withhold batch certification, rather than merely crashing the job without an audit trail.
4. `approvedBaseline` in the example only represents a **training set from verified sources**. In practice, baselines are usually stored in a separate table and must never be auto-flagged for future events or events under review.
5. `evidenceVerified` is strictly an output already reconciled against the approval system; do not accept an upstream self-declared boolean as default proof.
6. If the baseline has fewer than `minBaselineCount` items, all valid events return `NOT_EVALUATED_BASELINE`; **do not treat this as `NOT_FLAGGED` or `PASS accuracy`**.
7. Scanning `SALE` events across multiple channels/currencies in a single list will cause errors; before calling the classifier, partition by policy key and lock cutoff/snapshot. `Event` can be extended with `sourceSystem`, `channel`, `currency`, and baseline version mapping.
8. `BigDecimal` and percentile interpolation in Java may yield slightly different boundary results than PostgreSQL `double precision`. Production requires golden tests and consistent rounding/fence-comparison rules; do not treat tiny differences as a sole source of truth.

### 10.3. Important Golden Tests

| Test | Expectation |
|---|---|
| Shuffle receipt order. | Same 16 logical outcomes; same representative IDs. |
| Add `r13` with `e05`, identical payload to r05. | Still one logical event e05, receipt count increments. |
| Change r13 amount to 106. | Preflight conflict, does not pick e05 arbitrarily. |
| Change e09 amount from 1,000 to 10,000 despite bulk evidence. | Input `FAIL`; business exception must not override the ceiling. |
| Remove evidence verification on e15. | Still `OUTLIER_HIGH` but `REVIEW_PENDING`. |
| Add event with amount 110 but wrong order ID mapping. | May not be flagged by IQR; separate consistency/accuracy rules must detect it. |
| Reduce baseline to seven events with min count 8. | `NOT_EVALUATED_BASELINE` for valid inputs. |
| Add null amount. | Completeness `FAIL`; do not invoke percentile on null. |
| Rerun with the same approved baseline version. | Deterministic, reproducible results. |

## 11. Metrics: Measuring "Anomalies" vs. Measuring "Defective Data"

Metrics require **units of analysis, expected populations, and unevaluated states**. Do not name all errors `anomaly_rate`, and do not compute rates over raw receipts when the target is logical events.

| Metric | Numerator | Denominator | Meaning |
|---|---|---|---|
| **Raw receipt count** | Number of receipts in batch | Absolute count | Reflects ingestion load, not logical events. |
| **Verified retry receipt rate** | Surplus receipts with same event ID and identical payload | Total identity-checked raw receipts | Measures retries; separate event ID conflicts. |
| **Input contract failure rate** | Events with completeness/validity rule `FAIL` | Logical events with `PASS/FAIL` input conclusion | How much input data violates the contract? |
| **Statistical flag rate** | Valid events with `OUTLIER_LOW/HIGH` | Input-valid events successfully scored statistically | Signal of difference, **not error rate**. |
| **Verified business exception rate** | Verified events with business exception disposition | Valid events in same population/policy | Rate of recorded legitimate special events. |
| **Review pending rate** | Valid events still in `REVIEW_PENDING` | Valid events in same population/policy | Unresolved backlog; track alongside review age. |
| **Statistical evaluation coverage** | Valid events with flag/`NOT_FLAGGED` | Valid events **requiring scoring** per policy | Baseline readiness and eligibility to evaluate. |
| **Input evaluation coverage** | Expected events with input `PASS/FAIL` | Expected logical events in manifest | Prevents false 0% errors on missing data. |
| **Baseline readiness** | Segments with APPROVED, sufficiently sized, right-version baseline | Segments required to have a baseline | Detector readiness. |
| **Alert confirmed-error precision** | Alerts verified as actual data defects | Alerts with verified ground-truth labels | Only used when the goal is **detecting data defects**. |

### 11.1. Denominators of the 17-Receipt Dataset

```text
17 raw receipts
 └─ 1 surplus retry receipt (r13)
16 logical events
 ├─ 3 input contract FAIL (e10, e11, e12)
 └─ 13 input PASS, eligible for IQR scoring
     ├─ 10 NOT_FLAGGED
     └─ 3 OUTLIER_HIGH
         ├─ 2 VERIFIED_BUSINESS_EXCEPTION
         └─ 1 REVIEW_PENDING
```

Key rates:

\[
\mathrm{InputFailureRate}=\frac{3}{16}=18.75\%
\]

\[
\mathrm{StatisticalFlagRate}
=\frac{3}{13}\approx23.08\%
\]

\[
\mathrm{ReviewPendingRate}
=\frac{1}{13}\approx7.69\%
\]

\[
\mathrm{VerifiedBusinessExceptionRate}
=\frac{2}{13}\approx15.38\%
\]

In the example, all 13 input-PASS events were IQR-scored, so **statistical evaluation coverage over 13 valid events** equals `13/13 = 100%`. Yet this does not imply **complete source data**: if the manifest expected 20 logical events, 16 observed events is **16/20 = 80% event presence**; evaluated input outcomes would also reach at most **16/20 = 80%** in that snapshot.

**Remember the denominators:** 17 is receipts, 16 is events, 13 is valid events. Do not take `3/17` and call it the "input error rate" at logical-event level; likewise, do not take `3/16` and call it the "outlier rate among eligible events".

### 11.2. Reporting SQL From Manifest and Result Tables

Assume:

- `dq_expected_sales_events(run_id, source_system, source_event_id)` has **one row per expected logical event**, excluding duplicate receipt IDs.
- `dq_anomaly_event_results(run_id, source_system, source_event_id, rule_version, input_outcome, statistical_flag, business_disposition)` has **one final result** per event/rule version.
- Input outcomes include `PASS`, `FAIL`, `NOT_EVALUATED`; statistical flags include `OUTLIER_LOW`, `OUTLIER_HIGH`, `NOT_FLAGGED`, and `NOT_EVALUATED_*` reasons.

```sql
WITH expected AS (
    SELECT source_system, source_event_id
    FROM dq_expected_sales_events
    WHERE run_id = :run_id
),
actual AS (
    SELECT
        source_system, source_event_id,
        input_outcome, statistical_flag,
        business_disposition
    FROM dq_anomaly_event_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.source_system, e.source_event_id,
        a.input_outcome, a.statistical_flag,
        a.business_disposition
    FROM expected AS e
    LEFT JOIN actual AS a
      ON a.source_system = e.source_system
     AND a.source_event_id = e.source_event_id
)
SELECT
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE input_outcome = 'PASS'
    ) AS contract_pass_events,
    COUNT(*) FILTER (
        WHERE input_outcome = 'FAIL'
    ) AS contract_fail_events,
    COUNT(*) FILTER (
        WHERE input_outcome IS NULL
           OR input_outcome = 'NOT_EVALUATED'
    ) AS contract_missing_or_not_evaluated,
    COUNT(*) FILTER (
        WHERE input_outcome = 'PASS'
          AND statistical_flag IN (
              'OUTLIER_LOW', 'OUTLIER_HIGH'
          )
    ) AS statistical_outliers,
    COUNT(*) FILTER (
        WHERE input_outcome = 'PASS'
          AND statistical_flag IN (
              'OUTLIER_LOW', 'OUTLIER_HIGH', 'NOT_FLAGGED'
          )
    ) AS statistically_evaluated,
    COUNT(*) FILTER (
        WHERE business_disposition =
              'VERIFIED_BUSINESS_EXCEPTION'
    ) AS verified_business_exceptions,
    COUNT(*) FILTER (
        WHERE business_disposition = 'REVIEW_PENDING'
    ) AS pending_reviews,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE input_outcome = 'FAIL'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE input_outcome IN ('PASS','FAIL')
            ), 0
        ), 2
    ) AS input_failure_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE input_outcome = 'PASS'
              AND statistical_flag IN (
                  'OUTLIER_LOW','OUTLIER_HIGH'
              )
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE input_outcome = 'PASS'
                  AND statistical_flag IN (
                      'OUTLIER_LOW','OUTLIER_HIGH','NOT_FLAGGED'
                  )
            ), 0
        ), 2
    ) AS statistical_flag_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE input_outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS input_evaluation_coverage_pct
FROM joined;
```

**Mandatory constraint:** `expected` must be unique on `(run_id,source_system,source_event_id)` and `actual` must be unique on `(run_id,source_system,source_event_id,rule_version)`. If multiple attempts are written into the same result table, the JOIN will multiply denominators; store attempt history separately from final results. Add an **anti-join** from actual to expected to detect out-of-manifest results.

When `expected_events = 0`, do not automatically conclude "0 errors / 100% pass"; division returns `NULL` via `NULLIF`, requiring verification of batch presence and timeliness. If no event-level manifest exists, rates may be reported **over the observed population**, provided the limitation is labeled and batch/partition presence is measured independently.

### 11.3. Do Not Claim Detector Precision Without Ground Truth

Suppose the target KPI is **detecting data defects**, and you want to measure:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

There must be a reliably labeled dataset:

- `TP` is an alert correctly identifying a data defect by definition.
- `FP` is an alert where the data is not defective.
- `FN` is defective data missed by the detector.

In the example set, `e09` and `e15` are **valid outliers**; flagging them is completely accurate for the goal of **finding rare events**, but counts as an unconfirmed-error alert if the goal is **finding data defects**. One cannot take `2/3` or `1/3` and declare precision/recall for a detector lacking a full labeled set, especially while `e17` is under review and `e10/e11/e12` were caught by independent contract rules.

## 12. Investigation Workflow and Evidence Quality

A sound workflow for handling `REVIEW_PENDING`:

1. **Lock evidence:** event ID, raw payload, source release, timestamps, baseline/version, and threshold at flagging time.
2. **Verify input data:** type, unit, currency, event status, mapping, and zeros/decimals.
3. **Reconcile independent systems:** invoices, ledger, inventory, payments, campaign contracts, or exception registry.
4. **Check duplicates and timing:** multiple receipts for the same event ID, CDC revisions, corrections/tombstones, late arrivals.
5. **Check context:** source/channel, seasonality, promotions, price changes, or business processes.
6. **Classify with reason:** `VERIFIED_BUSINESS_EXCEPTION`, `CONFIRMED_DATA_ERROR`, `NEEDS_MORE_EVIDENCE`, or `NOT_APPLICABLE` if the rule did not actually apply.
7. **Record owner/decision/evidence:** approved conclusion, effective period, and processing timestamp.
8. **Controlled fix and replay:** update upstream/canonical record or policy, produce new versioned results, preserve prior decision history.

### 12.1. Distinguishing "Fixed" From "Valid"

When `e10 = 10,000` exceeds the ceiling, do not automatically replace it with 1,000 or 100 simply because those values are closer to the threshold. You need to know:

- Do `quantity`, `unit_price`, `tax`, and `currency` indicate the right calculation?
- Is there an independent source document confirming the amount?
- Does the source system have an approved correction version?
- Is the change a **raw mapping fix**, a correction event, or a business waiver?
- Have downstream pipelines already consumed the wrong number and need backfill/reconciliation?

If the root cause is unclear, the row remains `FAIL/OUT_OF_CONTRACT_RANGE`; **do not "fix" financial data via winsorization or clipping `min(amount,5000)`**. Clipping may be valid in a labeled, approved **derived statistical analysis**, but never as a modification to source transaction amounts.

### 12.2. Statistically Normal Data Defects

Suppose `e06` has amount 110 and sits inside the IQR, yet `quantity=2`, `unit_price=100`, where the contract amount should be 200 (before discounts/taxes). A clear data defect can exist even when the statistical flag remains `NOT_FLAGGED`.

Do not dig only into extreme values. Combine checks for:

- Cross-field arithmetic against approved tax/discount policies.
- Referential integrity against orders/customers/products in the right snapshot.
- Uniqueness of source event IDs and transaction keys.
- Comparison against independent accounting or fulfillment systems.
- Completeness rules for rows excluded from statistical scoring.

### 12.3. Alerting and Impact Handling

| Label | Publishable? | Recommended Control Level |
|---|---|---|
| `ORDINARY_NOT_FLAGGED` | Yes if other mandatory rules pass. | Do not treat unflagged as an accuracy guarantee. |
| `VERIFIED_BUSINESS_EXCEPTION` | Yes per policy, keep label. | Store evidence, scope, and validity; track outliers separately. |
| `REVIEW_PENDING` | Depends on impact/consumer. | Hold/quarantine for finance; observational dashboards may use provisional with warning. |
| `INPUT_DATA_ERROR` | Usually block affected records. | Quarantine, fix at source, replay; never auto-clamp numbers. |
| `NOT_EVALUATED_BASELINE` | Not statistically certified. | Investigate baseline/segment; decide publishing via other rules and explicit policy. |
| `SNAPSHOT_INCOMPLETE` | Full-population coverage not certified. | Check manifest, watermark, SLA, late-arriving sources. |

**There is no single publish policy for every dataset.** Tables driving financial decisions or access entitlements need strict gates; low-materiality data may use provisional releases. In every case, however, an inconclusive state **must never be presented as `PASS`**.

## 13. Auditing, Rule Versioning, and Monitoring Over Time

### 13.1. Minimum Evidence to Retain Per Event

```text
run_id / snapshot_id / source_system / tenant_id
source_event_id / representative_ingest_row_id / receipt_count
event_type / channel / currency / source_version
event_at / ingested_at / knowledge_cutoff / evaluated_at
raw_payload_reference / input_value / parsed_value / unit
input_rule_id / input_rule_version / input_outcome / input_reason
anomaly_rule_id / anomaly_rule_version / baseline_version
baseline_population / q1 / q3 / fence_low / fence_high
statistical_flag / observed_score / applicable_segment
exception_code / approval_id / evidence_reference / expiry
business_disposition / reviewer / reviewed_at / owner
publish_status / quarantine_reference / replay_parent_run
```

Do not send raw payloads containing personal information or sensitive financial data to unrestricted alert channels. Use controlled IDs and references; retain contents strictly per retention policy.

### 13.2. Alerts Worth Monitoring

| Signal | Possible Interpretation | Action |
|---|---|---|
| Outlier rate jumps right after parser change. | Unit/decimal or schema parsing error. | Check source and contract before assuming genuine sales growth. |
| Outlier rate rises alongside a known campaign. | New business behavior. | Reconcile documents, segment/baseline, and campaign evidence. |
| Contract FAIL rises while outlier rate drops. | More events are excluded from statistical scoring at input. | Inspect input failure and evaluation coverage. |
| Retries spike while distinct events stay flat. | Producer/consumer retry or ACK issue. | Check idempotency, queue lag, and uniqueness. |
| Review backlog grows, review age exceeds SLA. | Missing owner/evidence, overly sensitive detector. | Prioritize by impact, perform controlled detector calibration. |
| Baseline readiness drops by segment. | New source, new segment, sparse training data. | Do not emit false `NOT_FLAGGED`; build an approved baseline. |
| A source suddenly has 0 events. | Missing batch/partition or broken pipeline. | Check manifest/freshness before announcing 0 outliers. |
| Highest values are auto-marked verified. | Evidence validation/approval bypassed. | Audit approvals and block automatic self-approval. |

### 13.3. Reproduce vs. Re-Evaluate

**Reproduce:** use the exact raw set, event ID dedupe policy, source snapshot, input contract, baseline set, rule/version, cutoff, and evidence state **known at run time**. Results must be reproducible within published arithmetic bounds.

**Re-evaluate:** when new documents verify `e17`, a source correction arrives for `e10`, or a new baseline version is approved, create a **new run/version** to record:

- Prior and updated dispositions;
- Evidence/owner and approval date;
- Downstream reports needing backfill;
- Count of events changing state.

Do not silently overwrite old decisions so that history looks as if no alerts or defective data ever existed. An event that was once **REVIEW_PENDING** can become **VERIFIED_BUSINESS_EXCEPTION** while keeping `statistical_flag = OUTLIER_HIGH` when the baseline is unchanged.

## 14. Practice Exercises: Finding Signals, Verifying Causes, Avoiding Hasty Conclusions

Use the **17 receipts / 16 logical events** dataset and the eight verified ordinary baseline transactions from Section 5. All monetary values, event codes, and rules are synthetic training data and must not be applied directly to production data.

### Exercise 1 — Distinguishing Three Concepts

1. Explain the difference between a **statistical outlier**, a **legitimate business exception**, and a **data defect**. Give one example of each.
2. For `e09` with amount 1,000 and `BULK_ORDER` evidence, what are its input validity, statistical flag, and business disposition statuses?
3. For `e10` with amount 10,000 exceeding the 5,000 ceiling, can `amount` be changed to 5,000 so the record passes the quality gate? Why or why not?
4. For `e17` with amount 160, exceeding the upper fence without documentation, can we immediately conclude `CONFIRMED_DATA_ERROR`?
5. Suppose a record with amount 110 has the wrong `customer_id` and records the wrong buyer. Will it be caught by IQR on amount? What other rules are needed?
6. Why is `r13` not counted as a new logical SALE despite having its own raw row?

### Exercise 2 — Computing IQR and Classifying Amounts

The baseline has eight numbers:

```text
90, 95, 100, 100, 105, 110, 120, 130
```

1. Compute `Q1` and `Q3` using the **interpolated `percentile_cont`** rule.
2. Compute IQR, lower fence, and upper fence with `k=1.5`.
3. Classify `75`, `98`, `133.125`, `160`, `400`, and `1000` when considering statistics alone on valid values.
4. If a `SALE` with amount `0` (contract-valid) is added, can it be a statistical outlier? Does that prove an error?
5. For `amount=NULL` or `amount=10,000`, why must the contract be checked before IQR scoring?
6. If there are only seven baseline samples while `minBaselineCount=8`, what is the right statistical flag?

### Exercise 3 — Reconciling SQL and Java

1. Run the SQL `WITH raw(...)` in Section 7 and Java `SalesAnomalyClassifier` in Section 10. How many **logical events** must both produce? What is the receipt count for `e05`?
2. Verify which events are `OUTLIER_HIGH`, which are `INPUT_DATA_ERROR`, and which are `REVIEW_PENDING`.
3. Change `r13`'s amount from `105` to `106` while keeping event ID `e05`. How must SQL preflight and Java react?
4. Shuffle the Java input list order. Do results change if the logical inputs remain identical?
5. Test `e15` with amount 400 but set `evidenceVerified` to false; does the statistical flag change? How does business disposition change?
6. Test `e09` with amount 6,000 while evidence remains verified. Can `BULK_ORDER` make the contract PASS?
7. Compare thresholds computed via `percentile_cont(... double precision)` and `BigDecimal`; what policy is needed for values exactly on the boundary?

### Exercise 4 — Reading KPIs With the Right Denominators

1. State the raw receipt count, distinct logical events, and raw retry surplus.
2. Compute the input contract failure rate **over logical events**.
3. Compute the statistical flag rate **over input-valid logical events**.
4. Compute the verified business exception rate and pending-review rate **over input-valid logical events**.
5. If the manifest specifies **20 expected logical events** while only 16 events were received/checked as in the example, compute input evaluation coverage over the expected population.
6. Explain why you must not add 18.75% input failures and 23.08% outliers and call it the "total error rate".
7. Can precision/recall of a detector finding **data defects** be computed from these rates? What data is missing?

### Exercise 5 — Business Context, Drift, and Quality Gates

A partner switches currency units from VND to thousands of VND without updating the pipeline mapping. Most amounts jump 1,000x. At the same time, a legitimate promotional campaign runs, causing some orders to increase from 100 to 400.

1. Both events can spike the outlier rate. What evidence is needed to separate a **data unit defect** from a **legitimate business shift**?
2. If the baseline is automatically retrained on the entire unit-corrupted batch, what could happen?
3. Propose a detector-independent rule suite: schema/unit validity, quantity × price, ledger reconciliation, source version, duplicate check, and batch presence.
4. In a financial data flow, how does handling `REVIEW_PENDING` differ from `INPUT_DATA_ERROR`?
5. If a reviewer approves an exception strictly for a December 10 campaign, should that decision auto-apply to all transactions next month? What metadata is required?
6. After the source fixes the unit error, why must a new run/version be created rather than deleting old alert results?

### Exercise 6 — Designing the Result Table

Design `dq_anomaly_event_results` with a unique final key on `(run_id, source_system, source_event_id, rule_version)`; keep a separate `dq_anomaly_attempts` table. Include fields:

- `input_outcome`, `input_reason`, `statistical_flag`, and `business_disposition`;
- `baseline_version`, `q1`, `q3`, `lower_fence`, `upper_fence`, `baseline_count`;
- `evidence_reference`, `reviewer`, `reviewed_at`, `approval_expiry`;
- `representative_ingest_row_id`, `raw_receipt_count`, and `raw_payload_reference`;
- `as_of`, `knowledge_cutoff`, `checked_at`, and `source_release`.

From that design, specify at least three **database constraints/quality gates** to prevent writing two final results for the same event, prevent auto-publishing unfinished reviews, and prevent using unapproved baselines.

## 15. Answers and Solutions

### 15.1. Exercise 1 — Do Not Merge Statistical Flags With Error Conclusions

| Event | Contract Outcome | Statistical Flag | Disposition |
|---|---|---|---|
| `e09` amount 1,000 | `PASS` | `OUTLIER_HIGH` | `VERIFIED_BUSINESS_EXCEPTION` |
| `e10` amount 10,000 | `FAIL` 5,000 ceiling | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e11` amount −20 | `FAIL` negative SALE | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e12` amount null | `FAIL` completeness | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e15` amount 400 | `PASS` | `OUTLIER_HIGH` | `VERIFIED_BUSINESS_EXCEPTION` |
| `e17` amount 160 | `PASS` | `OUTLIER_HIGH` | `REVIEW_PENDING` |

`e10` **must not be clipped to 5,000**. There is no source verifying the true amount, and clipping destroys defect evidence. `e17` only has a flag requiring investigation; there are insufficient grounds for `CONFIRMED_DATA_ERROR`. An amount of 110 can still have a wrong customer ID or duplicate event, so separate referential integrity, consistency, accuracy, and uniqueness rules are required. `r13` is a proven retry receipt of `e05`, not a new order.

### 15.2. Exercise 2 — Interpolated IQR

\[
Q_1=98.75,\quad
Q_3=112.50,\quad
\mathrm{IQR}=13.75
\]

\[
\mathrm{LowerFence}=78.125,
\qquad
\mathrm{UpperFence}=133.125
\]

| Amount | Statistical Flag if Valid Input | Explanation |
|---:|---|---|
| 75 | `OUTLIER_LOW` | Below 78.125. |
| 98 | `NOT_FLAGGED` | Inside interval. |
| 133.125 | `NOT_FLAGGED` | Equal to fence; rule uses strict `<` / `>`. |
| 160 | `OUTLIER_HIGH` | Exceeds 133.125. |
| 400 | `OUTLIER_HIGH` | Exceeds 133.125; may be valid with campaign. |
| 1,000 | `OUTLIER_HIGH` | Exceeds 133.125; may be valid with bulk order. |

`SALE amount=0` is valid per the `0..5,000` contract yet below the lower fence, so it is **`OUTLIER_LOW`**, not proven wrong. `NULL` has no value to compute IQR; `10,000` is excluded earlier for violating the ceiling. If the baseline only has seven points when the minimum count is 8, `statistical_flag = NOT_EVALUATED_BASELINE` for PASS inputs, rather than defaulting to `NOT_FLAGGED`.

### 15.3. Exercise 3 — SQL and Java Results

- There are **16** logical event results from **17** receipts; `e05` has `raw_receipts/receiptCount = 2` and technical representative `r05`.
- `OUTLIER_HIGH` includes `e09`, `e15`, `e17`.
- `INPUT_DATA_ERROR` includes `e10`, `e11`, `e12`.
- `REVIEW_PENDING` includes `e17`.
- If `r13` amount is 106, event `e05` has **same ID with conflicting payload**. Java throws preflight error `CONFLICTING_EVENT_PAYLOAD`; SQL preflight detects `payload_variants > 1`. Production pipelines record `NOT_EVALUATED` and quarantine evidence, rather than silently dropping the group from coverage denominators.
- Shuffling input order does not alter outcomes by event ID. If `e15`'s evidence is removed, the statistical flag stays `OUTLIER_HIGH` while disposition changes to `REVIEW_PENDING`.
- `BULK_ORDER` has no authority to bypass the 5,000 ceiling in the lesson's contract; amount 6,000 remains input `FAIL`.
- When comparing SQL and Java, use the same cutoff, baseline, interpolation rule, rounding level, and `<`/`>` boundary operators. If `double precision` arithmetic causes microscopic differences, decision rules should be standardized and tested against golden values.

### 15.4. Exercise 4 — Right Populations

| KPI | Calculation | Result |
|---|---|---:|
| Physical receipt count | `17` | **17** |
| Logical event count | `17 - 1 retry` | **16** |
| Verified retry surplus | `1/17` | **≈ 5.88% of receipts** |
| Input failure rate | `3/16` | **18.75%** |
| Statistical flag rate | `3/13` | **≈ 23.08%** |
| Verified business exception rate | `2/13` | **≈ 15.38%** |
| Pending review rate | `1/13` | **≈ 7.69%** |
| Input evaluation coverage if expected=20 | `16/20` | **80%** |

These rates cannot be summed directly because their denominators differ. All 13 input-PASS events were fully IQR-scored, so **statistical coverage over received valid events = 100%**; however, when manifest expected=20, **event presence** is only 80%. Precision/recall require ground truth: knowing which alerts were genuinely defective data and which defects the detector missed. `VERIFIED_BUSINESS_EXCEPTION` is not an accuracy `FAIL`.

### 15.5. Exercise 5 — Root-Cause Investigation and Version Management

Changing currency units without updating the mapping causes a **contract/schema or unit conversion error**, not a legitimate sales shift. Reconcile source data, `quantity × price`, unit, currency, ledger, source release, and historical records over time. A legitimate campaign requires approval/evidence matching the exact event ID, timeframe, product/customer, and value, even though it still triggers an anomaly flag.

If a baseline is retrained on the corrupted batch, IQR/mean can shift with the error, reducing sensitivity to future defects (**baseline contamination**). For financial streams, input `FAIL` usually must be quarantined/blocked from publishing and fixed upstream; `REVIEW_PENDING` needs a hold process or provisional publish **only when business policy permits**. A December 10 campaign approval does not automatically apply to the next month; store effective dates, owner, scope, `approval_id`, and policy version.

After fixing the error, create a **re-evaluate run** to record new results, retain old runs for audit, and plan backfill/reconciliation with consumers that saw bad values.

### 15.6. Exercise 6 — Data Constraints and Gates

Feasible rules:

1. `UNIQUE(run_id, source_system, source_event_id, rule_version)` on the final result table so attempts cannot multiply denominators.
2. `CHECK` or enums for `input_outcome`, `statistical_flag`, and `business_disposition`; validate legal state combinations, e.g., `INPUT_DATA_ERROR` must have input `FAIL` and an explicit reason.
3. Before publishing `VERIFIED_BUSINESS_EXCEPTION`, verify `evidence_reference`, `approval_state`, scope, effective window, and reviewer authority from the registry.
4. For `REVIEW_PENDING` or `NOT_EVALUATED_BASELINE`, never auto-record a final `PASS accuracy`; track publish/quarantine decisions separately.
5. `baseline_version` must be an **APPROVED version matching source/segment/time**; overlapping effective periods or missing baselines prevent run certification.
6. Use `run_id`, `source_release`, `knowledge_cutoff`, and `rule_version` as reproducibility evidence; block silent overwrites of historical results.

## 16. Checklist for Implementing Anomaly Detection in DATA_QUALITY

1. **Lock definitions:** statistical outlier, business exception, input data defect, and inconclusive review are distinct concepts.
2. **Right grain:** measure logical events, do not count retry receipts as new transactions.
3. **Right population:** source, tenant, channel, event type, currency, unit, time, and consumer purpose.
4. **Check inputs before statistics:** keys, completeness, validity, uniqueness, referential integrity, and unit consistency.
5. **Maintain approved baselines:** version, segment, cutoff, sample size, period selection, and scope.
6. **Keep defective data out of detector training:** prevent contamination, circular evaluation, and future leakage.
7. **Publish methodology:** IQR/z-score/MAD/quantiles, interpolation, `k` or threshold, unit, and statistical meaning.
8. **Handle insufficient baselines:** `NOT_EVALUATED` and lower coverage, never "default normal".
9. **Label outliers as signals:** do not auto-infer fraud, data defects, or contract violations from statistical flags.
10. **Verify business exceptions:** reason, evidence, owner, scope, and effective window; never let upstream labels bypass rules automatically.
11. **Do not "fix" by clipping numbers:** preserve raw, investigate mapping/units, and create corrections with provenance.
12. **Keep multi-axis outcomes:** contract outcome, statistical flag, and business disposition must remain independent.
13. **Measure exact denominators:** raw receipts, logical events, contract-valid events, expected population, and unevaluated counts.
14. **Monitor drift:** new sources, pricing policies, campaigns, unit changes, holidays, batch or schema errors.
15. **Post-verify with independent evidence:** amounts, taxes, quantities, ledgers, customer/product references, and historical data.
16. **Operationalize:** quality gates, review SLAs, quarantine, lineage, audits, alerts, owners, and versioned replay.

**Key takeaway:** A **statistical outlier** only indicates that a value **differs from a baseline**; a **business exception** is a rare event with **valid context and evidence**; a **data defect** must be concluded from **contracts, cross-checks, or verified sources**. The three concepts do not substitute for one another. By separating preflight checks, anomaly scoring, and review dispositions—and measuring exact denominators in SQL/Java—a **DATA_QUALITY** system detects vital signals without accidentally deleting valid data or legitimizing defective data.
