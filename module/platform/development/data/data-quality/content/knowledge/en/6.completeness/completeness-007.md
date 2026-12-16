# Identifying Systematic Missing Data Through Group-Level Analysis

An orders table has a `customer_id` missing rate of only **1.58%**. The aggregate number may look acceptable, yet if a partner source is missing **14%** and one region within that source is missing **60%**, the issue is no longer random empty values. There may be a mapping bug, inconsistent collection forms, or a pipeline branch dropping data.

This lesson belongs to the **Completeness** chapter of **DATA_QUALITY**. The module evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; learners apply data profiling, SQL/Java, thresholded rules, anomaly detection, failed-record handling, and pipeline monitoring. Here, the focus is an essential skill: **detecting missing data concentrated in specific segments and explaining root causes with evidence**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **missing values inside a record**, **completely missing records**, and **business-contextual missingness**.
2. Choose appropriate analytical groupings: source, channel, region, customer type, time, app version, or pipeline stage.
3. Write SQL computing **numerator, denominator, and missing rate per group**, including groups whose classification attribute itself is missing.
4. Detect error concentration and group-mix shifts that make overall metrics misleading.
5. Compare against baselines, business thresholds, and sample sizes before firing alerts.
6. Use Java 17+ to aggregate per-group metrics and design quarantine, tracing, remediation, and monitoring workflows.

## 2. What Is Systematic Missing Data?

**Missing data** is the absence of required information within an agreed scope. It takes several forms:

| Manifestation | Example | How to Detect |
|---|---|---|
| True `NULL` | `customer_id` column is `NULL` | `IS NULL` |
| Empty/whitespace string | `customer_id = ''` or `'   '` | `NULLIF(BTRIM(customer_id), '') IS NULL` |
| Placeholder values | `'N/A'`, `'UNKNOWN'`, `'-'` | Normalize against an approved placeholder dictionary |
| Conditional missingness | Registered customer order lacks ID; guest order may omit it | Business `required_when` rule |
| Missing records | Source reports 20,500 events, system received only 20,000 | Reconcile manifest, watermark, key/boundary events |
| Missing dataset slice | No data received from one region or app version | Compare counts per group against expected source catalog |

**Systematic missingness** here means *a missingness pattern strongly associated with a source, group, or circumstance*, such as concentrating in one API, region, mobile version, or hour window. Group analysis points to where to investigate; **it does not by itself prove causation** between the group and the defect.

### 2.1. Three Missingness Mechanisms in Statistical Analysis

In statistics, three terms are commonly used to reason about missingness mechanisms:

- **MCAR – Missing Completely At Random:** probability of missingness depends on neither observed values nor unobserved values under the assumed model.
- **MAR – Missing At Random:** conditioned on observed variables, probability of missingness no longer depends on the missing values themselves.
- **MNAR – Missing Not At Random:** even after accounting for observed variables, missingness still depends on the unobserved value or an unexplained mechanism.

For example, `income` missing mainly on one buggy form version points to a **collection mechanism**, analyzable via `form_version`. High-income respondents intentionally skipping the income field creates another mechanism. **You cannot confirm MCAR/MAR/MNAR solely from a table of group percentages**; you need collection-process details, independent data, and statistical assumptions. In practical Data Quality work, the primary objective is first to **detect, isolate, and remediate**.

### 2.2. Missing in Presence vs. Missing in Usage

Suppose `customer_id` may be blank for guest orders (`GUEST`), yet is required for registered orders (`REGISTERED`). Computing missingness across **all orders** causes the metric to jump whenever guest traffic rises, even if collection quality has not worsened.

The proper rule is:

> Among orders with `customer_type = 'REGISTERED'`, `customer_id` must be non-`NULL` and non-blank after normalization. `GUEST` orders sit outside this rule's denominator.

Missing or out-of-domain `customer_type` must be measured by a **separate rule**. Never infer that an unknown customer type is `GUEST` just to remove it from the denominator.

## 3. Design the Metric Before Grouping

Each metric requires a clear measurement contract:

| Attribute | Example |
|---|---|
| `rule_id` | `REGISTERED_CUSTOMER_ID_REQUIRED` |
| Dataset | `raw_orders`, closed batch |
| Grain | One order event row per `(batch_id, ingest_row_id)` |
| Eligible set | `customer_type = 'REGISTERED'` |
| Missing condition | `customer_id IS NULL OR BTRIM(customer_id) = ''` |
| Numerator | `REGISTERED` rows missing customer ID |
| Denominator | Total inspected `REGISTERED` rows |
| Rate | `missing_pct = missing_rows / eligible_rows × 100` |
| Analysis groups | `source_system`, `region`, `app_version`, date/hour |
| Threshold | Based on intended use and risk, versioned |
| Evidence fields | `batch_id`, `run_id`, `rule_version`, `source_row_id` |

If `eligible_rows = 0`, the rate is **undetermined** (`NULL`/`NOT_MEASURED`), never default to **0% missing**. If records can be multiplied by JOINs, pick the right grain or deduplicate on the agreed key *before* computing denominators; JOIN fan-out inflates both rates and counts.

To catch **completely missing records**, you need an independent denominator such as event counts in a source manifest, an expected partition catalog, or key sets from an authoritative source. Profiling arrived rows cannot see rows never received.

## 4. Running Scenario: Orders From Two Systems

Assume dataset:

```text
raw_orders(
    batch_id TEXT,
    ingest_row_id TEXT,
    source_system TEXT,
    region TEXT,
    app_version TEXT,
    customer_type TEXT,
    customer_id TEXT,
    order_id TEXT,
    amount_vnd NUMERIC(18,2),
    order_ts TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)
```

**Example contract:**

- Each row is one newly received order. `(batch_id, ingest_row_id)` uniquely identifies one source row; `batch_id` denotes a closed processing cycle.
- `source_system` is `WEB` or `PARTNER`. `region` describes the sales region; if missing, it must form **its own error group**, not be dropped from the report.
- `customer_type` is `REGISTERED` or `GUEST`; only `REGISTERED` requires `customer_id`.
- `order_ts` is order creation time; `ingested_at` is ingestion time. Latency is measured on new orders. For historical order snapshots, redefine time anchors.
- Sample numbers below assume **20,000 received `REGISTERED` orders**; all groups share the same evaluation eligibility.

| Source / Group | Eligible Rows | Rows Missing `customer_id` | Missing Rate |
|---|---:|---:|---:|
| WEB | 18,000 | 36 | 0.20% |
| PARTNER – North | 1,600 | 40 | 2.50% |
| PARTNER – South | 400 | 240 | 60.00% |
| **PARTNER total** | **2,000** | **280** | **14.00%** |
| **Overall** | **20,000** | **316** | **1.58%** |

Looking only at **1.58%** misses the severe failure in PARTNER – South. Looking only at 60% could misrepresent the whole system. Report **numerator, denominator, rate, and scope** together, then assess downstream consumer impact.

## 5. Group-Level Analysis in PostgreSQL

The following queries use **PostgreSQL 15+** syntax; `$1` is the application-supplied `batch_id` parameter. They assume `raw_orders` holds one row per source key without JOIN duplication.

### 5.1. Profiling by Source System

```sql
WITH scoped AS (
    SELECT
        source_system,
        customer_type,
        NULLIF(BTRIM(customer_id), '') AS customer_key
    FROM raw_orders
    WHERE batch_id = $1
),
profile AS (
    SELECT
        source_system,
        COUNT(*) AS all_rows,
        COUNT(*) FILTER (
            WHERE customer_type = 'REGISTERED'
        ) AS eligible_rows,
        COUNT(*) FILTER (
            WHERE customer_type = 'REGISTERED'
              AND customer_key IS NULL
        ) AS missing_rows,
        COUNT(*) FILTER (
            WHERE customer_type IS NULL
               OR customer_type NOT IN ('REGISTERED', 'GUEST')
        ) AS invalid_customer_type_rows
    FROM scoped
    GROUP BY source_system
)
SELECT
    source_system,
    all_rows,
    eligible_rows,
    missing_rows,
    invalid_customer_type_rows,
    ROUND(
        100.0 * missing_rows / NULLIF(eligible_rows, 0), 4
    ) AS missing_pct
FROM profile
ORDER BY source_system NULLS FIRST;
```

Explanation: `invalid_customer_type_rows` measures **validity** of the classifier field so missing `customer_type` rows do not silently bypass completeness rules. `source_system = NULL` still forms its own group needing inspection. `all_rows` and `eligible_rows` differ because `GUEST` orders sit outside the customer ID check.

In the example, the two sources miss at **0.20%** and **14.00%**. PARTNER's rate is **70×** WEB's on current data, yet that is only an observed disparity—it does not prove "PARTNER caused the bug" until region, app version, or customer mix factors are controlled.

### 5.2. Drill-Down From Source to Region

```sql
WITH selected AS (
    SELECT
        source_system,
        region,
        NULLIF(BTRIM(customer_id), '') AS customer_key
    FROM raw_orders
    WHERE batch_id = $1
      AND customer_type = 'REGISTERED'
)
SELECT
    source_system,
    region,
    COUNT(*) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE customer_key IS NULL
    ) AS missing_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE customer_key IS NULL)
        / NULLIF(COUNT(*), 0), 2
    ) AS missing_pct
FROM selected
GROUP BY source_system, region
ORDER BY missing_pct DESC NULLS LAST, eligible_rows DESC;
```

`GROUP BY region` creates a dedicated group for `NULL` values. Never apply `WHERE region IS NOT NULL` during missingness investigation: that hides rows simultaneously missing both region and customer ID.

An effective investigation pattern is **overall metric → by source → by region → by app version or ingestion hour**, then checking which segment generates the highest absolute error count. Here, South accounts for 240/316 missing rows—around **75.95% of all missing rows**—despite representing only 400/20,000 = **2%** of eligible orders.

### 5.3. Detecting Multiple Simultaneously Missing Fields

Fields can go missing **on the same row**. This helps pinpoint payload bugs or mapping branches dropping multiple attributes:

```sql
WITH flags AS (
    SELECT
        source_system,
        (NULLIF(BTRIM(customer_id), '') IS NULL)
            AS missing_customer,
        (region IS NULL OR BTRIM(region) = '')
            AS missing_region,
        (order_ts IS NULL)
            AS missing_order_time
    FROM raw_orders
    WHERE batch_id = $1
      AND customer_type = 'REGISTERED'
)
SELECT
    source_system,
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE missing_customer) AS customer_missing,
    COUNT(*) FILTER (WHERE missing_region) AS region_missing,
    COUNT(*) FILTER (
        WHERE missing_customer AND missing_region
    ) AS both_customer_and_region_missing,
    COUNT(*) FILTER (
        WHERE missing_customer OR missing_region
           OR missing_order_time
    ) AS distinct_rows_with_any_missing_field
FROM flags
GROUP BY source_system
ORDER BY source_system NULLS FIRST;
```

Do not sum missing counts across three fields and call it the count of **distinct failing records**: a row missing all three is still **one** row to classify/quarantine. `distinct_rows_with_any_missing_field` uses row-level `OR`.

### 5.4. Analysis by Date and App Version

A bug appearing right after an app release often warrants checking by `app_version` and time. Example grouping by **ingestion date in Vietnam time**:

```sql
SELECT
    (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS ingest_day_vn,
    source_system,
    app_version,
    COUNT(*) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_id), '') IS NULL
    ) AS missing_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(customer_id), '') IS NULL
        ) / NULLIF(COUNT(*), 0), 3
    ) AS missing_pct
FROM raw_orders
WHERE customer_type = 'REGISTERED'
  AND ingested_at IS NOT NULL
  AND batch_id = $1
GROUP BY
    (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
    source_system,
    app_version
ORDER BY ingest_day_vn, source_system, app_version;
```

This query **excludes rows missing `ingested_at`**; measure those separately, otherwise timestamp bugs can make daily breakdowns look artificially clean. If one batch covers only one day, compare across days by replacing the `batch_id` filter with the contracted time window while ensuring reloaded batches do not double-count events.

Signals worth investigating: missing rate spiking right when a new `app_version` deploys; appearing only during peak hours; concentrating in one partner; or missing customer IDs co-occurring with missing regions.

## 6. Guarding Against False Conclusions in Group Analysis

### 6.1. Do Not Average Group Percentages

The combined rate across **non-overlapping groups sharing the same metric definition** is:

```text
missing_pct_total
    = 100 × SUM(missing_rows) / SUM(eligible_rows)
```

In our example:

```text
WEB:     36 / 18,000  = 0.20%
PARTNER: 280 / 2,000  = 14.00%
Total:   (36 + 280) / (18,000 + 2,000) = 1.58%
```

A simple average `(0.20% + 14.00%) / 2 = 7.10%` is **wrong** for the missing rate across all 20,000 rows because the groups differ in size. Retain raw counts rather than storing only rounded percentages.

### 6.2. Mix Shifts Can Reverse Conclusions

Consider two weeks, each with 10,000 eligible orders:

| Source | Week 1 | Week 2 |
|---|---|---|
| WEB | 10/1,000 = **1%** missing | 180/9,000 = **2%** missing |
| PARTNER | 900/9,000 = **10%** missing | 110/1,000 = **11%** missing |
| **Total** | **910/10,000 = 9.1%** | **290/10,000 = 2.9%** |

**Both WEB and PARTNER worsened**, yet the overall rate improved because Week 2 had far more WEB orders. This illustrates **Simpson's paradox**. To evaluate whether collection quality improved, inspect **per-group rates** and, where appropriate, **standardize against fixed group weights**. The aggregate rate still reflects total impact, yet cannot prove the collection process improved.

### 6.3. Sample Size, Multiple Groups, and Stability

- **1 error / 5 rows = 20%** looks high yet has too few observations to conclude an unstable missingness mechanism.
- **240 errors / 400 rows = 60%** is a far stronger signal requiring action even if the group is a small share of volume.
- Splitting into hundreds of tiny multi-dimensional cells causes some cells to look high purely by chance. Restrict to business-meaningful groups, enforce minimum row counts, and verify across periods; if making statistical claims, account for confidence intervals and multiple testing.
- `NULL` or `UNKNOWN` groups on the grouping variable may themselves be the source of defects; expose their counts and classification rules clearly.

**An anomaly alert is not a root-cause proof.** A disparity can stem from segmentation, workflow shifts, historical reloads, or faulty exclusion conditions.

## 7. Comparing Against Baselines and Setting Thresholds

A baseline is a reference level verified across **comparable** historical periods: identical eligible set, rule version, source, region, cadence, and complete batch status. Never learn baselines automatically from uninvestigated incident periods.

Suppose table `dq_customer_missing_daily` stores persisted profiles:

```text
dq_customer_missing_daily(
    run_date DATE,
    source_system TEXT,
    region TEXT,
    eligible_rows BIGINT,
    missing_rows BIGINT,
    run_mode TEXT,
    is_complete BOOLEAN,
    approved_for_baseline BOOLEAN,
    rule_version TEXT
)
```

A cohort baseline can sum error counts and row counts across **8 or more comparable days**. Example query by source/region over a specified window:

```sql
SELECT
    source_system,
    region,
    COUNT(*) AS observed_days,
    SUM(missing_rows) AS baseline_missing_rows,
    SUM(eligible_rows) AS baseline_eligible_rows,
    ROUND(
        100.0 * SUM(missing_rows)
        / NULLIF(SUM(eligible_rows), 0), 4
    ) AS baseline_missing_pct
FROM dq_customer_missing_daily
WHERE run_date >= $1::date
  AND run_date < $2::date
  AND run_mode = 'NORMAL'
  AND is_complete IS TRUE
  AND approved_for_baseline IS TRUE
  AND rule_version = 'registered-customer-v1'
GROUP BY source_system, region
HAVING COUNT(*) >= 8
   AND SUM(eligible_rows) > 0
ORDER BY source_system, region;
```

Here `baseline_missing_pct` is the pooled historical row-weighted rate, **not the median of daily rates**. They are two different statistics. Each day should contribute at most one finalized profile per group; if reloads create extra profiles, never count both original and reloaded runs as two independent days.

**Illustrative alerting thresholds**, adjusted for risk and approved by the data owner:

- For groups with at least 100 eligible rows and sufficient history, alert if current missing rate is **> 3× baseline and > 2%**.
- For low-volume groups or groups without a baseline, mark **`INSUFFICIENT_BASELINE`** and track absolute error counts rather than assuming pass.
- For mandatory payment-reconciliation rules, missing keys may require **0 rows**; that **hard rule** operates independently of statistical baselines. Never let a statistical threshold excuse a critical business error.

"> 3× and > 2%" is purely illustrative. When baselines sit near 0%, rate multipliers easily fire false positives; combine rules on absolute error count, sample size, and business verification.

### 7.1. Detecting Losses Introduced During Transformation

If `raw_orders` is complete yet `fact_orders` lacks fields after a JOIN/mapping step, measure **at the same source key across layers**. Example using `ingest_row_id` unique per batch:

```sql
SELECT
    r.source_system,
    COUNT(*) AS matched_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(r.customer_id), '') IS NOT NULL
          AND NULLIF(BTRIM(f.customer_id), '') IS NULL
    ) AS became_missing_after_transform
FROM raw_orders AS r
JOIN fact_orders AS f
  ON f.batch_id = r.batch_id
 AND f.ingest_row_id = r.ingest_row_id
WHERE r.batch_id = $1
  AND r.customer_type = 'REGISTERED'
GROUP BY r.source_system;
```

This assumes the target table carries `customer_id` and `ingest_row_id`, one row per key. Verify **key preservation, missing/extra row counts, and uniqueness** beforehand; an `INNER JOIN` alone misses completely dropped records. When missingness appears only post-transform, inspect JOINs, field mappings, normalizations, and `NULL`-handling logic first.

## 8. Missing Records: Do Not Confuse with Missing Fields

Suppose the source manifest states there must be **20,500 `REGISTERED` orders** in a closed batch, yet `raw_orders` received only **20,000 `REGISTERED` orders**. When the manifest's scope, grain, and selection criteria **exactly match the received set**, reconciliation yields:

```text
received_coverage = 20,000 / 20,500 × 100 ≈ 97.56%
missing_events = 20,500 - 20,000 = 500
```

Those **500 unarrived rows** never appear in the 316 observed rows missing `customer_id`; they are **two distinct types of missingness**. If the manifest counts `GUEST` orders while raw filters to `REGISTERED`, comparing them is invalid due to scope mismatch and cannot prove 500 lost records.

To locate **which group lost records**, you need per-source/region manifests or an authoritative list of emitted event IDs. Illustrative count reconciliation SQL:

```sql
-- source_manifest(batch_id, source_system, customer_type,
--                 expected_rows, is_closed)
WITH received AS (
    SELECT
        source_system,
        COUNT(*) AS received_rows
    FROM raw_orders
    WHERE batch_id = $1
      AND customer_type = 'REGISTERED'
    GROUP BY source_system
)
SELECT
    m.source_system,
    m.expected_rows,
    COALESCE(r.received_rows, 0) AS received_rows,
    m.expected_rows - COALESCE(r.received_rows, 0)
        AS row_count_difference,
    m.is_closed
FROM source_manifest AS m
LEFT JOIN received AS r
  ON r.source_system = m.source_system
WHERE m.batch_id = $1
  AND m.customer_type = 'REGISTERED';
```

Results are reliable only when the manifest is **closed, non-duplicate per source, and covers the full expected source catalog**. Also check for **sources present in raw yet missing from the manifest** via reverse reconciliation, and reconcile keys/events wherever possible. Equal totals can still hide **one lost record and one duplicated record**. A negative `row_count_difference` indicates excess rows relative to comparison scope, not automatically "more than complete".

## 9. Java 17+ Example: Aggregating Group Metrics

SQL excels at batch profiling. Java can evaluate input rules as events arrive and produce group counters for monitoring. This example measures `customer_id` only on `REGISTERED`; out-of-domain customer types require separate rules:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class GroupMissingness {
    public record Order(
        String sourceSystem,
        String region,
        String customerType,
        String customerId
    ) {}

    public record GroupKey(String sourceSystem, String region) {}

    public record Counts(long eligible, long missing) {
        Counts plus(Counts other) {
            return new Counts(
                eligible + other.eligible,
                missing + other.missing
            );
        }

        BigDecimal missingPct() {
            if (eligible == 0) return null; // NOT_MEASURED
            return BigDecimal.valueOf(missing)
                .multiply(BigDecimal.valueOf(100))
                .divide(BigDecimal.valueOf(eligible), 4,
                        RoundingMode.HALF_UP);
        }
    }

    public static Map<GroupKey, Counts> profile(List<Order> orders) {
        Map<GroupKey, Counts> counts = new LinkedHashMap<>();

        for (Order row : orders) {
            if (row == null)
                throw new IllegalArgumentException("Null input row");

            if (!"REGISTERED".equals(row.customerType())) {
                // GUEST and unknown types must be distinguished
                // by independent validity checks.
                continue;
            }

            GroupKey key = new GroupKey(
                row.sourceSystem(), row.region()
            ); // null fields retained as an explicit group

            boolean missing = row.customerId() == null
                || row.customerId().isBlank();

            counts.merge(
                key,
                new Counts(1, missing ? 1 : 0),
                Counts::plus
            );
        }

        return Map.copyOf(counts);
    }
}
```

`GroupKey` is a non-`NULL` record even when its inner fields are `NULL`, preserving groups with missing source/region in the `Map`. `missingPct()` is meaningful only when the denominator is positive. Production code should add batch keys, rule versions, unique `ingest_row_id` checks, out-of-domain classification counts, timing metrics, error/quarantine persistence, and emission to a metric store.

If a source has only **5 orders** and misses 1, the method returns **20%**, yet alerting must weigh volume, baseline, and risk. Never apply identical percentage thresholds across all scales.

## 10. From Group Signals to Root-Cause Investigation

An ordered investigation workflow:

1. **Confirm the signal:** verify identical `batch_id`, rule version, eligible set, and adequate volume; verify rates were not inflated by JOINs or unclosed batches.
2. **Isolate affected groups:** slice by source, then region, app version, time, and transaction type. Keep `NULL`/`UNKNOWN` groups visible.
3. **Locate where missingness first appears:** already missing in raw or introduced after normalization/JOIN? Trace event IDs across source payload, raw, staging, and fact layers.
4. **Correlate with change events:** API deploys, form updates, migrations, newly added sources, schema/contract changes, retries, or new customer-tier policies.
5. **Verify with source owners:** gather logs, manifests, redacted sample records, and business definitions to avoid inferring causation from correlation alone.
6. **Decide based on risk:** block release, quarantine, release with warning, or request source fix per consumer policy.
7. **Fix and re-measure:** restore mapping/contract, backfill idempotently, and re-verify row counts, key sets, required fields, and per-group rates.
8. **Prevent recurrence:** add automated source/version checks, assign owners, and maintain dashboards and threshold alerts.

**Never fill fake customer IDs** just to push missingness to 0%: that degrades accuracy and uniqueness and can link records to the wrong person. For analytical workflows permitting imputed values, store an `imputed` flag, imputation method, permitted scope, and uncertainty; never alter source data silently.

### 10.1. Sample Monitoring Tracking Table

| Field | Why Persist It |
|---|---|
| `dataset`, `batch_id`, `run_id` | Identify the exact period and check execution |
| `rule_id`, `rule_version` | Avoid confusing rule logic changes with data degradation |
| `source_system`, `region`, `app_version` | Pinpoint the affected segment |
| `eligible_rows`, `missing_rows`, `missing_pct` | Preserve numerator/denominator, prevent rounding/aggregation errors |
| `baseline_version`, threshold, severity | Explain why an alert or `BLOCK` fired |
| `investigation_status`, `owner`, `evidence_link` | Track remediation and supporting evidence |
| `decision`, `resolved_at` | Support auditing and post-fix verification |

Avoid placing `customer_id` or `order_id` directly into dashboard metric labels; cardinality explodes and sensitive data may leak. Store row-level keys in an access-controlled audit store and expose only grouped metrics on dashboards.

## 11. Worked Practice Exercise

A closed batch contains **20,000 `REGISTERED` orders**, split as:

| Group | Eligible Rows | Missing Customer ID |
|---|---:|---:|
| WEB | 18,000 | 36 |
| PARTNER / North | 1,600 | 40 |
| PARTNER / South | 400 | 240 |

An independent source confirms the manifest for **the same `REGISTERED` order set** has **20,500 rows**. PARTNER / South's baseline across comparable days is **2% missing ID**, computed from verified batches. Analysts set an illustrative alert threshold: *at least 100 current rows and missing rate > 3× baseline, and > 2%*. Payment reporting contracts require `customer_id` strictly.

Answer the following:

1. Compute missing rates for WEB, PARTNER total, North, South, and the full batch.
2. What percentage of **all observed missing-ID records** come from PARTNER / South? Why is looking only at the overall rate dangerous?
3. Does PARTNER / South breach the illustrative alert threshold? Is that enough to conclude the South region itself caused the bug?
4. Assuming the manifest and raw share the same grain and definition, how many **records failed to arrive**? What must you inspect to determine which group lost them?
5. Can the dataset be released for payment reporting simply because the overall missing rate is 1.58%?
6. If next week most orders shift from PARTNER to WEB and the system-wide missing rate drops, can you conclude every source improved?

### Reference Answers

1. WEB: `36/18,000 × 100 = 0.20%`. PARTNER: `280/2,000 × 100 = 14%`. North: `40/1,600 × 100 = 2.50%`. South: `240/400 × 100 = 60%`. Total: `316/20,000 × 100 = 1.58%`.
2. Share of errors from PARTNER / South: `240/316 × 100 ≈ 75.95%`. This group holds only 400 orders (2% of eligible rows) yet generates the vast majority of failures.
3. **Yes:** 400 ≥ 100; 60% > 3 × 2% = 6% and 60% > 2%. Immediate investigation is warranted, though region alone is not proven causal; it could be an integration version, specific partner, or customer-segment distribution.
4. `20,500 - 20,000 = 500` unarrived records by count difference. You need per-source/region manifests or an expected event key list with verified uniqueness and batch-closed status; aggregate count differences alone do not prove which exact IDs were lost.
5. **No.** Payment reporting hard rules must be enforced: inspect critical rows, quarantine/fix, and re-reconcile. Baselines trigger investigation, never excuse financial compliance risks.
6. **No.** Source-mix shifts can lower the overall rate even when every individual source worsens. Compare per-group rates, row counts, and mix across comparable periods.

## 12. Takeaways

To detect systematic missing data, **define precisely when a field is required → preserve numerators/denominators → slice by source, region, time, version, and `NULL` groups → compare against comparable-scope baselines → trace the stage introducing the gap → remediate by risk and monitor post-fix**. Overall missing rates fail to represent every segment; a small group can drive most failures. Meanwhile, **missing values in arrived rows** and **missing unarrived records** are two different questions requiring separate evidence and measurements.
