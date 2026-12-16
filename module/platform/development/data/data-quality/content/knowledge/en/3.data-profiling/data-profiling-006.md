# Profiling Minimum, Maximum, and Percentiles

When profiling data (*data profiling*) in **DATA_QUALITY**, the first three questions for a quantitative column are usually: **what is the minimum value, what is the maximum value, and where does most of the data lie?** Statistics such as **MIN**, **MAX**, and **percentiles/quantiles** describe distribution shape, highlight suspicious values, and provide a basis for quality control rules.

However, **an unusual value is not automatically an invalid value**. A request taking 1,000 ms among many requests taking 100–200 ms may be a real slow event worth investigating; a value of −10 ms directly violates a business rule that processing duration must be non-negative. This lesson in the **Data Profiling** chapter teaches how to separate descriptive statistics from quality verdicts while practicing SQL and Java to produce explainable, monitorable data profiles.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **MIN**, **MAX**, the median, and percentiles P25, P50, P75, P90, P95, and P99.
2. Compute percentiles using **continuous linear interpolation** and understand the difference between continuous, discrete, and approximate percentiles.
3. Profile a column containing **NULLs**, invalid values, and extreme values without distorting the denominator.
4. Write **PostgreSQL** queries and **Java 17** code to compute these metrics over the same dataset.
5. Detect outlier candidates using interquartile ranges (IQR), select appropriate windows and comparison cohorts, and translate profiling results into verifiable rules.

## 2. What Do MIN and MAX Tell Us?

Given a scoped set of quantitative values:

\[
X = \{x_1,x_2,\dots,x_n\}
\]

- **MIN** is the smallest observed value: \(\min(X)\).
- **MAX** is the largest observed value: \(\max(X)\).
- **Range** = MAX − MIN, when all values share the same unit and subtraction is meaningful.

For example, if API latencies in milliseconds (*ms*) are **100, 120, 150, 170, 1,000**, then MIN = 100 ms, MAX = 1,000 ms, and Range = 900 ms. MIN and MAX reveal the observed bounds, **but do not show how many requests cluster near either bound**.

| Strengths | Limitations to remember |
|---|---|
| Easy to understand, cheap to compute, useful for finding out-of-domain values | Strongly skewed by a single extreme value |
| Supports checking bounds on age, quantity, price, processing time | Reveals only two endpoints, not distribution shape |
| Convenient for tracking bound shifts across periods | Misleading when data is sparse, missing, or has mixed units |

MIN = −10 ms may point to input corruption or clock skew; MAX = 1,000 ms may be a genuinely slow request. **Business rules** determine which values are invalid, while statistics help prioritize inspection.

**Do not apply MIN/MAX mechanically to every data type:** for string customer IDs, MIN/MAX gives lexicographical collation order rather than the "smallest/largest" customer. For event timestamps, MIN/MAX indicates the earliest/latest event, provided time zones and evaluation windows are properly scoped.

## 3. Percentiles: Describing Distribution Beyond the Endpoints

The **\(p\)-th percentile** (with \(0 \le p \le 1\)) marks a position in the sorted distribution. Common notation: **P25**, **P50**, **P75**, **P95** correspond to 25%, 50%, 75%, and 95%.

| Percentile | Interpretation | Reference application |
|---|---|---|
| **P25 (Q1)** | 25% mark | Identifies the lower quartile of the distribution |
| **P50 (median)** | Middle mark of sorted data | Measures typical level; far less sensitive to extremes than the mean |
| **P75 (Q3)** | 75% mark | Assesses the upper bound of the central bulk |
| **P90 / P95 / P99** | Upper-tail marks | Monitors high-tail latency, large transactions, completion times |

Saying "95% of requests have processing time **at or below P95**" is often a useful interpretation. For finite samples, however, **how the percentile is computed** (interpolation vs. selecting an observed value) affects how many records actually fall below that mark. Do not treat P95 as a single universal number regardless of algorithm.

### 3.1. Two Common Calculation Methods

Assume values are sorted ascending: \(x_{(1)} \le \ldots \le x_{(n)}\).

**Continuous percentile – linear interpolation (*percentile_cont*):**

This is what PostgreSQL implements in \`percentile_cont\`. Let

\[
h = 1 + (n-1)p
\]

If \(h\) is an integer, take the value at 1-based position \(h\). If \(h\) is fractional, **linearly interpolate** between the two adjacent values. The result may be a number **not present** in the original data.

**Discrete percentile – observed value (*percentile_disc*):**

Under the **nearest rank** method commonly used for \`percentile_disc\`, take the value at position

\[
k = \max(1,\lceil np\rceil)
\]

in the ascending sequence. When \(p=0\), select the first position. The result is always an **observed value from the dataset**.

Both methods can return different values and both are useful. Always document the method, especially for small samples or tail quantiles P95/P99. Other libraries implement additional valid quantile definitions; do not assume the label "P95" always yields identical numbers across tools.

## 4. Hand-Calculated Example from a Dataset Containing Errors

Suppose a system measures request latency in **milliseconds (ms)**. An evaluation window contains **15** records:

| Category | Values (ms) | Record count | Preliminary rule |
|---|---|---:|---|
| Present, domain-valid data | 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200, 1,000 | 12 | Measured duration is non-negative |
| Present, domain-invalid data | −10 | 1 | Violates non-negativity rule |
| Missing data | NULL, NULL | 2 | Lacks value for quantile calculation |

Here **1,000 ms still passes the "non-negative" rule**. We have no evidence to declare it an error; it may simply be a slow request.

Before computing quantiles, define the **analysis set as the 12 present, domain-valid records**, sorted ascending:

\[
100,\ 110,\ 120,\ 130,\ 140,\ 150,\ 160,\ 170,\ 180,\ 190,\ 200,\ 1000
\]

Results:

| Metric | Formula / interpretation | Result |
|---|---|---:|
| Total records | Includes missing and invalid | **15** |
| Missing records | NULL | **2** |
| Domain-violating records | −10 ms | **1** |
| Values used for percentiles | Present and non-negative | **12** |
| MIN / MAX | Endpoints of analysis set | **100 / 1,000 ms** |
| P25 (continuous) | \(h=1+11\times0.25=3.75\) | **127.5 ms** |
| P50 (continuous) | Interpolated between 150 and 160 | **155 ms** |
| P75 (continuous) | \(h=9.25\); between 180 and 190 | **182.5 ms** |
| P90 (continuous) | \(h=10.9\); between 190 and 200 | **199 ms** |
| P95 (continuous) | \(h=11.45\); between 200 and 1,000 | **560 ms** |
| P99 (continuous) | \(h=11.89\); between 200 and 1,000 | **912 ms** |
| P95 (discrete) | Position \(\lceil12\times0.95\rceil=12\) | **1,000 ms** |

Notable observations:

- **MAX = 1,000 ms** widens the range dramatically, while **P50 = 155 ms** shows the center of the distribution sits near 150 ms.
- **Continuous P95 = 560 ms** is not any actual request's duration; it is **interpolated**.
- Only 12 eligible values exist; **P95/P99 are highly sensitive** to a single tail point. Do not turn this small dataset into an operational SLA commitment.
- **Do not delete** −10 or NULL from raw records. Track exclusion counts and reasons to report completeness and validity separately.

Presence rate here is **13/15 ≈ 86.67%**. Domain-validity rate among present values is **12/13 ≈ 92.31%**. Those rates answer different questions from percentiles; never use 12 as the denominator for every metric.

## 5. PostgreSQL Practice: Computing MIN, MAX, and Percentiles

The following query creates the 15 sample rows, separates **MISSING**, **INVALID**, and **VALID**, and computes distribution statistics strictly over **VALID** values. PostgreSQL supports the ordered-set aggregates \`percentile_cont\` and \`percentile_disc\` with \`WITHIN GROUP (ORDER BY ...)\`.

~~~sql
WITH sample(duration_ms) AS (
    VALUES
        (100::numeric), (110), (120), (130),
        (140), (150), (160), (170),
        (180), (190), (200), (1000),
        (-10), (NULL::numeric), (NULL::numeric)
),
classified AS (
    SELECT
        duration_ms,
        CASE
            WHEN duration_ms IS NULL THEN 'MISSING'
            WHEN duration_ms < 0 THEN 'INVALID'
            ELSE 'VALID'
        END AS quality_state
    FROM sample
),
coverage AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE quality_state = 'MISSING'
        ) AS missing_rows,
        COUNT(*) FILTER (
            WHERE quality_state = 'INVALID'
        ) AS invalid_rows,
        COUNT(*) FILTER (
            WHERE quality_state = 'VALID'
        ) AS valid_rows
    FROM classified
),
distribution AS (
    SELECT
        MIN(duration_ms) AS min_ms,
        MAX(duration_ms) AS max_ms,
        percentile_cont(0.25) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p25_ms,
        percentile_cont(0.50) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p50_ms,
        percentile_cont(0.75) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p75_ms,
        percentile_cont(0.90) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p90_ms,
        percentile_cont(0.95) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p95_ms,
        percentile_cont(0.99) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p99_ms,
        percentile_disc(0.95) WITHIN GROUP (
            ORDER BY duration_ms
        ) AS p95_discrete_ms
    FROM classified
    WHERE quality_state = 'VALID'
)
SELECT
    c.total_rows,
    c.missing_rows,
    c.invalid_rows,
    c.valid_rows,
    d.min_ms,
    d.max_ms,
    ROUND(d.p25_ms::numeric, 2) AS p25_ms,
    ROUND(d.p50_ms::numeric, 2) AS p50_ms,
    ROUND(d.p75_ms::numeric, 2) AS p75_ms,
    ROUND(d.p90_ms::numeric, 2) AS p90_ms,
    ROUND(d.p95_ms::numeric, 2) AS p95_ms,
    ROUND(d.p99_ms::numeric, 2) AS p99_ms,
    d.p95_discrete_ms
FROM coverage AS c
CROSS JOIN distribution AS d;
~~~

Expected output:

| total_rows | missing_rows | invalid_rows | valid_rows | min_ms | max_ms | p25_ms | p50_ms | p75_ms | p90_ms | p95_ms | p99_ms | p95_discrete_ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 15 | 2 | 1 | 12 | 100 | 1000 | 127.50 | 155.00 | 182.50 | 199.00 | 560.00 | 912.00 | 1000 |

**Query design rationale:**

1. \`quality_state\` explicitly preserves why certain rows cannot participate in the calculation.
2. \`COUNT(*)\` counts all records; \`COUNT(duration_ms)\` skips NULLs. The two are not equivalent when assessing completeness.
3. \`percentile_cont\` in PostgreSQL accepts **double precision** or **interval** sort expressions, so this example casts \`duration_ms::double precision\` to make the computation type explicit.
4. \`percentile_disc\` returns an element of the sorted type, here \`numeric\`.
5. If there are zero valid records, MIN, MAX, and percentiles return **NULL** and should be reported as **N/A (insufficient data)** rather than filling in 0.

For financial data requiring exact decimal precision, evaluate the impact of converting to **double precision** before selecting a quantile function/path. Never use floating-point interpolated numbers as verified settlement amounts.

## 6. Java 17 Practice: Computing Continuous and Discrete Percentiles

To compute exact percentiles on a small set in Java, filter according to rules, sort ascending, and interpolate. The snippet below uses the same 15 values as the SQL query.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class DistributionProfile {

    // Input array is sorted ascending and contains at least 1 element.
    static double percentileCont(double[] sorted, double p) {
        if (sorted.length == 0 || p < 0 || p > 1 ||
                Double.isNaN(p)) {
            throw new IllegalArgumentException(
                "Need nonempty sorted data and 0 <= p <= 1");
        }

        // Matches linear interpolation rule:
        // h = 1 + (n - 1) * p; here array indices start at 0.
        double index = (sorted.length - 1) * p;
        int lo = (int) Math.floor(index);
        int hi = (int) Math.ceil(index);
        double fraction = index - lo;

        return sorted[lo] +
            (sorted[hi] - sorted[lo]) * fraction;
    }

    static double percentileDisc(double[] sorted, double p) {
        if (sorted.length == 0 || p < 0 || p > 1 ||
                Double.isNaN(p)) {
            throw new IllegalArgumentException(
                "Need nonempty sorted data and 0 <= p <= 1");
        }
        int pos = Math.max(0, (int) Math.ceil(sorted.length * p) - 1);
        return sorted[pos];
    }

    public static void main(String[] args) {
        List<Long> input = Arrays.asList(
            100L, 110L, 120L, 130L, 140L, 150L,
            160L, 170L, 180L, 190L, 200L, 1000L,
            -10L, null, null
        );

        long missing = input.stream()
            .filter(Objects::isNull)
            .count();
        long invalid = input.stream()
            .filter(v -> v != null && v < 0)
            .count();

        double[] sortedValid = input.stream()
            .filter(Objects::nonNull)
            .filter(v -> v >= 0)
            .mapToDouble(Long::doubleValue)
            .sorted()
            .toArray();

        System.out.printf(Locale.ROOT,
            "total=%d missing=%d invalid=%d valid=%d%n",
            input.size(), missing, invalid, sortedValid.length
        );

        if (sortedValid.length == 0) {
            System.out.println("No valid values; percentiles = N/A");
            return;
        }

        System.out.printf(Locale.ROOT,
            "min=%.0f max=%.0f P25=%.2f P50=%.2f " +
            "P75=%.2f P90=%.2f P95=%.2f P99=%.2f " +
            "P95_disc=%.0f%n",
            sortedValid[0],
            sortedValid[sortedValid.length - 1],
            percentileCont(sortedValid, 0.25),
            percentileCont(sortedValid, 0.50),
            percentileCont(sortedValid, 0.75),
            percentileCont(sortedValid, 0.90),
            percentileCont(sortedValid, 0.95),
            percentileCont(sortedValid, 0.99),
            percentileDisc(sortedValid, 0.95)
        );
    }
}
~~~

Expected output:

~~~text
total=15 missing=2 invalid=1 valid=12
min=100 max=1000 P25=127.50 P50=155.00 P75=182.50 P90=199.00 P95=560.00 P99=912.00 P95_disc=1000
~~~

Sorting all \(n\) values takes roughly **O(n log n)** time and stores the entire value set in memory. For large datasets or streaming pipelines, do not collect millions of records into a Java list in a single process just to compute P99.

**Note:** both examples assume non-negative values in uniform ms units. When processing external \`double\` inputs, explicitly exclude NaN, infinities, and unparseable values before computing. If integer milliseconds exceed exact \`double\` representation range, do not silently cast without evaluating precision loss.

## 7. Outlier Profiling with Percentiles and IQR

The **interquartile range (IQR)** is:

\[
IQR = Q3 - Q1 = P75 - P25
\]

A common rule for flagging **outlier candidates** is:

\[
\text{lower fence} = Q1 - 1.5 \times IQR,\quad
\text{upper fence} = Q3 + 1.5 \times IQR
\]

In our example:

- Q1 = **127.5 ms**; Q3 = **182.5 ms**.
- IQR = **55 ms**.
- Lower fence = **45 ms**.
- Upper fence = **265 ms**.
- Value **1,000 ms** sits above the upper fence, making it an **investigation candidate**.

If the system requirement is \`duration_ms >= 0\`, then **1,000 ms passes validity**; it is merely anomalous relative to this distribution. By contrast, **−10 ms** violates the validity rule even without applying IQR.

IQR is helpful in initial exploration because it is more resistant to extremes than min/max. However, for heavily skewed data, heterogeneous groups, or multimodal distributions, IQR fences can flag many legitimate observations as outliers. The **1.5 × IQR** rule is an exploratory heuristic, not a default business rule.

### 7.1. Distinguishing Anomalous, Invalid, and Inaccurate

| Observation | Can we conclude immediately? | Required next step |
|---|---|---|
| −10 ms in a non-negative latency column | **Invalid** under the stated rule | Check data producer, clocks, timestamp subtraction |
| 1,000 ms when most requests are 100–200 ms | **Statistical anomaly**, not necessarily wrong | Inspect traces, routes, payloads, system load |
| 150 ms in logs while authoritative trace shows 120 ms | Possibly **inaccurate** if same event and trusted reference | Reconcile timestamps, measurement method, and request ID |
| NULL in a required latency field | **Incomplete** | Check instrumentation and ingestion pipeline |
| Multiple rows share the same request_id | Possibly **non-unique** | Check business keys, retries, and deduplication policy |

Data profiling **surfaces signals and generates hypotheses**. Only with proper rules, scope, and evidence should a signal become a quality conclusion.

## 8. Choosing Scope, Denominator, and Comparison Cohorts

MIN, MAX, and percentiles are meaningful only for the **selected population**. For DATA_QUALITY, before publishing metrics, clarify:

1. **Which data?** \`duration_ms\` for successful requests, failed requests, or both? Are retries included?
2. **Which time range?** Event time or ingestion time? What are the [start, end) boundaries and time zone?
3. **As of when?** Are there late arrivals or backfills after \`evaluated_at\`?
4. **Which unit?** ms, seconds, VND, USD, bytes, days... Are all values in the same unit?
5. **Which segments?** By API route, service, region, customer tier, app version?
6. **Which values qualify?** How are NULLs, parse errors, negatives, or duplicates handled?
7. **What sample size?** Does each segment have enough observations for stable P95/P99?

**Mixing groups can mask defects.** Suppose service A typically takes 50 ms and service B typically takes 2,000 ms. A single system-wide P95 can shift purely because the traffic mix between A and B changed, even when neither service's quality changed. Report both overall metrics **and** meaningful segment metrics.

The denominator for percentiles is the **count of values actually included in the distribution**. In our example, that is **12**, not 15 total rows. Reports should show \`total_rows\`, \`missing_rows\`, \`invalid_rows\`, and \`valid_rows\` together. If a segment has 0 valid values, report **N/A** instead of inferring 0.

## 9. Example: Daily and Per-Service Profiling in a Pipeline

Given an illustrative business table \`api_request_events\` with \`event_at\`, \`ingested_at\`, \`service_name\`, and \`duration_ms\`, the query below computes P50/P95 and bounds for requests occurring on a local day. Example policy: **Vietnam date 2026-12-09**, data observed **through 2026-12-10 01:30 +07**.

~~~sql
SELECT
    service_name,
    COUNT(*) AS valid_samples,
    MIN(duration_ms) AS min_ms,
    MAX(duration_ms) AS max_ms,
    percentile_cont(0.50) WITHIN GROUP (
        ORDER BY duration_ms::double precision
    ) AS p50_ms,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY duration_ms::double precision
    ) AS p95_ms
FROM api_request_events
WHERE event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND event_at < TIMESTAMPTZ '2026-12-10 00:00:00+07'
  AND ingested_at <= TIMESTAMPTZ '2026-12-10 01:30:00+07'
  AND duration_ms IS NOT NULL
  AND duration_ms >= 0
GROUP BY service_name
ORDER BY service_name;
~~~

This query **describes only the distribution of observed valid values**. To monitor completeness and validity, first aggregate **all rows in scope**, including NULLs and negatives, before applying the final filter. Never write \`WHERE duration_ms >= 0\` and claim "0% invalid values" because the bad rows were filtered out.

In production, structure the profiling step as follows:

~~~mermaid
flowchart LR
    A["Windowed data source"] --> B["Check schema, units, NULL, and domain"]
    B --> C["Record missing / invalid row counts"]
    B --> D["Eligible value set"]
    D --> E["MIN, MAX, P25, P50, P75, P95, P99"]
    E --> F["Compare by service / period"]
    F --> G["Flag outlier candidates"]
    G --> H["Reconcile logs, traces, or business"]
    H --> I["Verified rules / alerts"]
~~~

**For closed windows:** persist \`window_start\`, \`window_end\`, \`evaluated_at\`, data version, and percentile method so reruns remain comparable. If a backfill alters the record set, distinguish republished results from historical runs.

## 10. Computing Percentiles on Large Data and Real-Time Streams

Exact percentiles typically require selection or sorting across many values. On very large datasets, collecting every value can incur heavy CPU, memory, or network costs.

| Approach | Strengths | What must be documented |
|---|---|---|
| **Exact percentile** | Reconciles exactly against the dataset and defined rule | Sort/compute cost; continuous vs. discrete method |
| **Approximate percentile** (e.g., t-digest, KLL, histogram) | Resource-efficient for large streams/aggregations | Algorithm, error bound, configuration, mergeability, reproducibility |
| **Sampling** | Reduces data volume analyzed | Sampling bias; rare extremes/tails may be missed |
| **Hybrid** | Approximate to detect trends, exact for targeted investigation | Agreement on when and why to switch methods |

An approximate P95 does not necessarily equal the exact P95; many sketches guarantee or trade off **rank error** rather than absolute ms error. On long-tailed distributions, a small rank error can cause a large value difference.

**Never sum or average per-batch P95s to obtain an overall P95.** Percentiles are not linearly associative like COUNT or SUM. To aggregate across batches, use the raw values or a properly mergeable summary sketch (accepting approximate error bounds).

When reporting values, include at least: \`method=exact_cont/exact_disc/approx\`, algorithm parameters (if any), sample size, time range, and unit.

## 11. From Profiling to Quality Control Rules

An operational cycle might look like:

1. **Initial profiling:** measure MIN, MAX, P25, P50, P75, P95, P99, NULL counts, and domain violations by group.
2. **Confirm semantics:** ask data owners what ranges are plausible and whether data was unit-converted, rounded, or overwritten.
3. **Establish validity rules:** e.g., \`duration_ms >= 0\`; upper bounds become hard rules only when confirmed by the business.
4. **Set monitoring thresholds:** e.g., P95 exceeding an approved SLA over windows of sufficient sample size—distinct from single-value errors.
5. **Handle outliers:** route extreme requests to an investigation table with \`run_id\`, \`record_id\`, \`rule_id\`, \`observed_value\`, \`window\`, and reason.
6. **Track over time:** compare windows using identical methods and units; account for peak hours, seasonality, and service traffic mix.

When percentiles shift sharply, ask: **did the true distribution change, is there a data error, or did the evaluation context change?** For instance, P95 rising from 200 to 450 ms under heavy load is likely a genuine performance issue rather than inaccurate data. P95 jumping because one source switched from milliseconds to seconds without normalization is a data quality defect.

## 12. Common Mistakes to Avoid

| Mistake | Why is it wrong? | How to fix it |
|---|---|---|
| Looking only at MIN/MAX to describe distribution | Hides where the bulk of data lies | Add percentiles and observation counts |
| Calling everything above P95 bad data | P95 is a statistical mark, not a validity rule | Verify via business rules or reference sources |
| Including NULLs in the percentile denominator | NULL has no numeric order | Report NULLs separately; compute percentiles over eligible values |
| Filtering out invalid rows and forgetting them | Inflates metrics and hides completeness/validity issues | Record full row counts by state before filtering |
| Comparing P95s with different units or methods | False conclusions about shifts | Persist unit, method, window, and version |
| Averaging P95s across groups | Percentiles do not combine linearly | Use raw data or mergeable sketches |
| Reporting P99 on very small groups | A single extreme point dominates | Report sample size; enforce minimum N or flag as unstable |
| Pooling vastly different services together | Traffic-mix shifts create noise | Segment meaningfully, then explain the overall metric |

## 13. Practice Exercise

A \`payment_latency_ms\` column in an evaluation batch contains:

\[
20,\ 30,\ 40,\ 50,\ 60,\ 70,\ 80,\ 90,\ 100,\ 500,\ -5,\ NULL
\]

Business rule: \`payment_latency_ms >= 0\`; every transaction must have a latency value.

1. How many total rows, missing rows, and invalid rows are there? How many values enter the percentile calculation?
2. Compute **continuous** MIN, MAX, and P50 over valid values.
3. Compute **continuous** P75 using the lesson's interpolation formula.
4. Is 500 definitely a data error? What should be checked?
5. Why can you not average the P95 of two services and call it the overall P95 of all requests?
6. If Java returns a different P95 from SQL on the same input, list at least three possible causes.

### Suggested Answers

1. **12 rows**; **1 NULL**, **1 invalid value −5**, **10 valid values**.
2. Sorted valid set: 20, 30, 40, 50, 60, 70, 80, 90, 100, 500. **MIN = 20**, **MAX = 500**, **P50 = (60 + 70)/2 = 65**.
3. \(h=1+9\times0.75=7.75\), interpolating between position 7 (80) and position 8 (90): **P75 = 87.5 ms**.
4. **No**. It may be a genuinely slow transaction; check traces, logs, load, endpoint, time unit, and business policy before concluding.
5. Because P95 depends on the combined rank order, group sizes, and tail shapes; averaging group P95s does not recover the pooled quantile.
6. Possible causes include **different filtering** (NULL/negative), **different algorithm** (continuous/discrete), **different rounding/numeric types**, **different snapshot timestamps**, or **different units**.

## 14. Key Takeaways

- **MIN/MAX** reflect the two observed boundary values.
- **Percentiles** describe positions in a distribution; P50 resists extremes, while P95/P99 highlight the upper tail.
- **Continuous, discrete, and approximate percentiles** can produce different results; always state the method.
- **NULL, invalid values, and anomalous values** are three distinct concepts; track each separately so data quality is never obscured.
- **Quality conclusions** must rest on business context, evaluation window, sample size, rules, and evidence. Profiling is the exploratory step that builds explainable, monitorable, and improvable quality controls in SQL and Java.
