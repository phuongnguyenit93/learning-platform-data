# Value Domain, Frequency, and Common Value Analysis

## Learning Objectives

After this lesson, learners will be able to:

1. Define a **value domain** by data type, business semantics, record segment, and effective time; distinguish missing, invalid, and rare values.
2. Build **frequency distributions** and compute proportions, distinct value count (*cardinality*), most frequent value (*mode*), Top-K groups, and the distribution tail.
3. Analyze differences between **raw** and **normalized** values to detect typos, invalid codes, unusual defaults, distribution skew, and domain shifts.
4. Use **SQL/PostgreSQL** to profile categorical, numeric, and temporal data, and use **Java** to count frequencies under reusable rules.
5. Interpret profiling results by their impact on the six data quality dimensions, avoiding false conclusions from small samples, incomplete time windows, or untrusted reference sources.

**Position in the DATA_QUALITY module:** This is a **data profiling** technique in the **Data Profiling** chapter. The DATA_QUALITY module does not stop at format checks; learners must evaluate **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, design rules and metrics, detect anomalies, handle bad records, and monitor pipelines with SQL/Java. Value domain and frequency analysis identifies where investigation is needed so appropriate controls can be established.

## 1. What Is a Value Domain?

A **value domain** is the set or range of values an attribute can take **within a defined context**. Distinguish two perspectives:

- **Observed domain:** the values that actually appear in the profiled dataset. For example, column `order_status` currently contains `PAID`, `FAILED`, `PENDING`, ` paid `, and `FINSHED`.
- **Allowed/expected domain:** the values or conditions specified by business rules, data contracts, standards, or an authoritative reference table. For example, only `PAID`, `FAILED`, `PENDING` are accepted.

An observed domain differing from the allowed domain **is not sufficient proof that a record is wrong**: rules may have recently changed, service versions may differ, or the reference source may not yet be updated. Conversely, a value within the allowed domain can still be **inaccurate** if the real-world event differs from the stored status.

| Attribute type | How observed and expected domains are typically expressed | Examples of signals to check |
|---|---|---|
| **Finite categorical** | List of status codes, payment methods, sales channels | Unregistered codes, typos, rising default `UNKNOWN` |
| **Identifier** | Strings with structural rules and referential relationships; typically high cardinality | Blank `order_id`, duplicate keys in a table requiring one row/order |
| **Numeric measure** | Bounds, units, precision, business conditions | Disallowed negatives, spike in zeros, distribution peak at 999999 |
| **Date/time** | Effective time range, time zone, event timestamp ordering | Implausible future events, default `1970-01-01`, increasing latency |
| **Free-form text** | Length, character, language, completeness rules; rarely a closed list | Empty strings, whitespace-only, `N/A` placeholders, truncation at identical length |

For `amount_vnd`, `NUMERIC(18,2)` is a data-type constraint, **not** a business domain. A refund may allow negative values, whereas order receivables may accept only non-negative values. Rules must be defined by `transaction_type` or status rather than applying a single unconditional bound.

### Three Questions Before Profiling

1. **What does one row represent (*grain*)?** An order, line item, status change, or payment event? Without grain, occurrence counts lack business meaning.
2. **What is the observation scope?** Which source system, customer segment, schema version, channel, region, and time window? Overall distributions can hide errors concentrated in one subgroup.
3. **Which source defines the expected domain?** API contract, approved rules, active code catalog, or reconciliation source? Know the version and effective time of the authoritative source.

## 2. Frequencies, Common Values, and Core Metrics

The **absolute frequency** of value `v` is the number of records holding that value in the evaluated set. The **relative frequency** is the share of those records over the appropriate total:

\[
f(v) = \frac{n(v)}{N}\times 100\%
\]

Here `n(v)` is the count of rows with value `v`, and `N` is the **explicitly stated denominator**: total input rows, total non-missing rows, or total distinct entities depending on the question. State the denominator in every report; two percentages cannot be compared directly if one excludes `NULL` and the other keeps `NULL`.

| Metric | Meaning | Notes |
|---|---|---|
| `row_count` | Number of rows profiled | Distinguish physical rows from unique entities |
| `missing_count`, `missing_rate` | Count and share of values treated as missing | Specify whether `NULL`, empty strings, whitespace-only, and placeholders count as missing |
| `distinct_count` | Number of distinct values | `COUNT(DISTINCT col)` in SQL ignores `NULL`; distinct count changes after normalization |
| `frequency_count`, `frequency_pct` | Count and share of each value | Keep rare values too, not only Top-K |
| **Mode** | Most frequent value(s) | Multiple modes can tie; a common mode does not imply a correct value |
| `top_k_coverage` | Percentage of rows in the K most frequent values | Useful for categorical data; easily hides an anomalous tail |
| `invalid_domain_rate` | Rate outside the allowed domain | Meaningful only when the expected domain fits the context and is up to date |
| `rare_value_count` | Number of values with low frequency by a predefined criterion | Rare is not automatically wrong, especially for order IDs or rare events |

For identifier columns where most values appear only once, a Top-10 table is less useful than checking **key duplicate rates** and coverage. For a status column with only a few values, a drop from 95% `PAID` to 70% is a signal worth investigating. For text fields containing personal data, do not expose popular values in dashboards or logs without clear authorization and business justification.

## 3. Example: Same Column, Two Distribution Pictures

Suppose the profiled set has **1,000 order rows** with the following raw values of `order_status`:

| Raw value | Row count | Share of 1,000 rows |
| --- | ---: | ---: |
| `PAID` | 940 | 94.0% |
| `FAILED` | 40 | 4.0% |
| `PENDING` | 10 | 1.0% |
| ` paid ` (spaces and lowercase) | 6 | 0.6% |
| `NULL` | 3 | 0.3% |
| `FINSHED` (invalid code vs. catalog) | 1 | 0.1% |
| **Total** | **1,000** | **100%** |

If the data contract allows `TRIM` and uppercase normalization, the **post-normalization** distribution is:

| Normalized value | Row count | Interpretation |
| --- | ---: | --- |
| `PAID` | 946 | Includes 940 canonical values and 6 format variants |
| `FAILED` | 40 | Within allowed domain |
| `PENDING` | 10 | Within allowed domain |
| `NULL` | 3 | Missing status |
| `FINSHED` | 1 | Outside allowed domain |

Thus, **6 rows** have formatting/canonicalization issues, **3 rows** are missing values, and **1 row** has an out-of-domain code. If the contract requires storing **exact** uppercase without whitespace, all 6 variant rows still violate the contract even though they map to `PAID`. If the contract permits variants on input, they can be accepted after normalization while tracking the originating source.

In this example:

- Distinct values **excluding `NULL`** are **5** before normalization (`PAID`, `FAILED`, `PENDING`, ` paid `, `FINSHED`) and **4** afterward.
- The mode before and after normalization is `PAID`; mode share increases from **94.0%** to **94.6%**.
- Missing status rate = `3/1000 = 0.3%`; post-normalization out-of-domain rate = `1/1000 = 0.1%`.

Do not lump these three issue types into a single "error" rate without defining the measurement purpose. More importantly, **an order in status `PAID` has not necessarily been paid in reality**; verifying accuracy requires reconciling with an authoritative payment event, not inferring it from frequency.

## 4. Repeatable Profiling Workflow

```mermaid
flowchart TD
    A["Choose grain, scope, and time window"] --> B["Preserve raw values and profile NULL / blank"]
    B --> C["Count distincts, frequencies, and Top-K"]
    C --> D["Normalize per approved contract"]
    D --> E["Compare against active reference domain"]
    E --> F["Compare across sources, groups, and time"]
    F --> G["Classify anomalies, verify with business"]
    G --> H["Establish pipeline rules, metrics, and alerts"]
```

A profiling result should record at minimum: table/source name, field, *grain*, observed row count, sampling method, time window, run timestamp, normalization rule version, reference domain version, denominator, and counts/percentages per group. That metadata explains why two runs of the same SQL query can produce different results.

Run **two passes of statistics**: first on raw data to expose encoding/entry errors; second on data normalized per approved rules. Profiling only normalized values erases raw variants and removes the ability to investigate the upstream error source.

### Choosing the Dataset to Measure

- **Full dataset:** suitable when scale allows and exactness is needed, especially for detecting very rare values.
- **By batch or time window:** suitable for operational monitoring; must use consistent batch definitions and compare only completed windows.
- **Sampling:** useful for rapid exploration of large sets, though small samples easily miss rare values; sample appropriately by source/channel and record count, method, seed, or snapshot ID for reproducibility.

For example, an error occurring at **0.1%** has a high chance of not being selected in a small random sample. Hence **finding no errors in a sample does not prove the full dataset is error-free**. Critical controls such as invalid payment codes or duplicate records causing double payouts must run on the full relevant scope rather than exploratory samples alone.

## 5. SQL Practice: Profiling the Raw Value Domain

The examples below use **PostgreSQL** and assume a table `staging_orders` with one physical row per ingested record:

```text
staging_orders(
    order_id TEXT,
    order_status TEXT,
    sales_channel TEXT,
    amount_vnd NUMERIC(18, 2),
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)
```

These queries profile the batch ingested from **2026-12-01 00:00** to before **2026-12-08 00:00**, Vietnam time. This is an illustrative window; in production, select windows based on source ingestion schedules and SLAs. Note that `ingested_at` selects **data that has arrived in the system**; unreceived events are excluded from this set.

### 5.1. Count Raw Values, Including `NULL`

```sql
SELECT
    order_status AS raw_status,
    COUNT(*) AS frequency_count,
    ROUND(
        100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2
    ) AS frequency_pct
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
GROUP BY order_status
ORDER BY frequency_count DESC, raw_status NULLS LAST;
```

`GROUP BY order_status` creates **one group for `NULL` values**. `COUNT(*)` counts those rows; by contrast `COUNT(order_status)` skips them. `SUM(COUNT(*)) OVER ()` computes total rows across all groups as the percentage denominator; `NULLIF(..., 0)` prevents division by zero. If the batch has no rows, the query returns no groups: monitoring must record an **empty batch** separately.

Before normalizing, inspect `NULL`, `''`, `' '`, and `'PAID '` **separately**. Calling `TRIM` immediately before counting hides evidence of non-conforming raw values. Also distinguish casing/whitespace normalization from semantic changes: two similar codes are not necessarily equivalent.

### 5.2. Cardinality, Missing Data, and Missing Rate

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(order_status) AS non_null_count,
    COUNT(*) FILTER (
        WHERE order_status IS NULL OR BTRIM(order_status) = ''
    ) AS missing_count,
    COUNT(DISTINCT order_status) AS raw_distinct_count,
    COUNT(DISTINCT NULLIF(UPPER(BTRIM(order_status)), ''))
        AS normalized_distinct_count,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE order_status IS NULL OR BTRIM(order_status) = ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS missing_pct
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07';
```

`COUNT(DISTINCT ...)` excludes `NULL` under SQL semantics. Therefore `normalized_distinct_count` **excludes the missing group**, and one must not report "only four statuses exist" while forgetting missing values. `BTRIM` removes common leading/trailing whitespace, but does not by default handle all Unicode whitespace characters or encoding variants. Normalization rules must match the contract, character set, and actual source data.

### 5.3. Compare Against Allowed Domain Without Losing Error Records

Assume the approved status set in the batch is `PAID`, `FAILED`, `PENDING`, and the contract requires uppercase codes without leading/trailing whitespace. The query uses `VALUES` for illustration; production systems should read a reference table with an owner, version, and effective dates:

```sql
WITH allowed(status_code) AS (
    VALUES ('PAID'), ('FAILED'), ('PENDING')
),
normalized AS (
    SELECT
        order_id,
        order_status AS raw_status,
        NULLIF(UPPER(BTRIM(order_status)), '') AS canonical_status
    FROM staging_orders
    WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
),
classified AS (
    SELECT
        n.*,
        CASE
            WHEN n.canonical_status IS NULL THEN 'MISSING'
            WHEN a.status_code IS NULL THEN 'OUT_OF_DOMAIN'
            WHEN n.raw_status IS DISTINCT FROM n.canonical_status
                THEN 'FORMAT_VARIANT'
            ELSE 'VALID'
        END AS quality_flag
    FROM normalized AS n
    LEFT JOIN allowed AS a
      ON a.status_code = n.canonical_status
)
SELECT
    quality_flag,
    COUNT(*) AS row_count,
    ROUND(
        100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2
    ) AS pct_of_batch
FROM classified
GROUP BY quality_flag
ORDER BY row_count DESC, quality_flag;
```

The order of branches in `CASE` matters: check **missing** first, then **out of domain**, then **format variant**. That way `FINSHED` lands in `OUT_OF_DOMAIN`, while ` paid ` lands in `FORMAT_VARIANT` since it normalizes to `PAID`. If a record has multiple simultaneous defects, a single mutually exclusive label is only for **summarization**; store independent error flags as well so information is not lost.

**Do not treat `FORMAT_VARIANT` as proof that the record represents a completed payment.** That requires reconciling against payment events, whereas this rule evaluates only domain and normalization. If the allowed code set varies by time or source, joining `allowed` must also account for `event_at`, `source_system`, and the corresponding reference version.

## 6. Top-K, Mode, and Distribution Tail

The following query finds the **highest frequency ranks** post-normalization, including ties. `DENSE_RANK` avoids arbitrarily cutting off groups that share the same count:

```sql
WITH frequency AS (
    SELECT
        NULLIF(UPPER(BTRIM(order_status)), '') AS canonical_status,
        COUNT(*) AS frequency_count
    FROM staging_orders
    WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
    GROUP BY NULLIF(UPPER(BTRIM(order_status)), '')
),
ranked AS (
    SELECT
        canonical_status,
        frequency_count,
        DENSE_RANK() OVER (ORDER BY frequency_count DESC) AS frequency_rank,
        ROUND(
            100.0 * frequency_count
            / NULLIF(SUM(frequency_count) OVER (), 0), 2
        ) AS frequency_pct
    FROM frequency
)
SELECT canonical_status, frequency_count, frequency_pct,
       frequency_rank
FROM ranked
WHERE frequency_rank <= 3
ORDER BY frequency_rank, canonical_status NULLS LAST;
```

**How to interpret:**

- `frequency_rank = 1` identifies the mode; if multiple values tie for highest count, all of them are modes.
- `DENSE_RANK <= 3` returns the **top three frequency levels**, which may return **more than three values** on ties. If a consumer requires **strictly three rows**, use `ROW_NUMBER` with an explicit tie-breaker and accept that tied values may be truncated.
- `NULL` remains visible as a missing group. If computing Top-K strictly over valid values, filter missing/out-of-domain explicitly **and publish the new denominator**.
- Top-K hides the **long tail**: an invalid code appearing once will miss the Top-3 yet could still cause a critical transaction to fail. Retain tail statistics as well as an `OTHER` bucket when charting.

For high-cardinality columns (e.g., addresses, identifiers, reference codes), look at the **most repeated values** to detect anomalous defaults or duplicate assignments, while restricting personal data in outputs. For low-cardinality columns like `is_active`, a high Top-1 share is not automatically anomalous; it may reflect normal workflow.

### Ways to Inspect the Distribution Tail

| Observation | Practical question |
|---|---|
| How many values appear only once? | Are there free-form codes, typos, near-unique keys, or noisy categorical data? |
| How many records fall outside Top-5? | Is there new dispersion compared to the prior period? |
| Which sources or channels hold rare codes? | Are errors concentrated in a specific app version or new integration? |
| How much does Top-1 fluctuate by day? | Did behavior shift or is the pipeline dropping a status group? |
| When do `UNKNOWN`, `N/A`, `0`, `1970-01-01` appear? | Is a stream substituting defaults to mask truly missing data? |

A rare value may be valid yet still worth watching, such as a high-value refund. Conversely, a very frequent value like `UNKNOWN` can be a severe problem if the field is required and drives downstream analysis.

## 7. Distribution by Group and Time: Finding Masked Errors

An overall dataset distribution can look stable while one source spikes in errors. For instance, 99% of Web channel data may have clean statuses while 1% from a new integration has 30% out-of-domain codes. Overall error rate is only ~0.3%, easily missed without grouping.

To view out-of-domain and missing rates by channel:

```sql
WITH batch AS (
    SELECT
        sales_channel,
        NULLIF(UPPER(BTRIM(order_status)), '') AS canonical_status
    FROM staging_orders
    WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
)
SELECT
    sales_channel,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE canonical_status IS NULL
    ) AS missing_rows,
    COUNT(*) FILTER (
        WHERE canonical_status IS NOT NULL
          AND canonical_status NOT IN ('PAID', 'FAILED', 'PENDING')
    ) AS out_of_domain_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE canonical_status IS NOT NULL
              AND canonical_status NOT IN ('PAID', 'FAILED', 'PENDING')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS out_of_domain_pct
FROM batch
GROUP BY sales_channel
ORDER BY out_of_domain_pct DESC NULLS LAST, total_rows DESC;
```

Here `NOT IN` applies only after `canonical_status IS NOT NULL`, separating missing from out-of-domain. If the real status catalog lives in a reference table, prefer `LEFT JOIN`/`NOT EXISTS` with the right version and effective time. If a channel has few rows, 50% over 2 rows is very different from 50% over 20,000 rows: always show **counts alongside percentages**.

Useful grouping dimensions include: `source_system`, `sales_channel`, region, schema version, event day/hour, ingest day, product segment, and transaction type. Choose dimensions aligned with investigative hypotheses; avoid over-segmenting into tiny, noisy groups.

### Comparing Equivalent Time Windows

Compute status frequencies by **ingestion date** to see what the pipeline received each day:

```sql
WITH daily AS (
    SELECT
        (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS ingestion_day_vn,
        NULLIF(UPPER(BTRIM(order_status)), '') AS canonical_status
    FROM staging_orders
    WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
)
SELECT
    ingestion_day_vn,
    canonical_status,
    COUNT(*) AS frequency_count,
    ROUND(
        100.0 * COUNT(*)
        / NULLIF(SUM(COUNT(*)) OVER (PARTITION BY ingestion_day_vn), 0),
        2
    ) AS pct_of_day
FROM daily
GROUP BY ingestion_day_vn, canonical_status
ORDER BY ingestion_day_vn, frequency_count DESC, canonical_status;
```

When analyzing **when business events occurred**, use `event_at` instead of `ingested_at` and account for late-arriving records. Do not compare a partial current day against a closed day, nor confuse weekend or holiday dips with system outages. If a day has zero rows, the query above **does not generate a zero-row entry**; detecting missing days requires joining against an expected calendar or generating a complete date series.

## 8. Numeric Domains: Histograms, Percentiles, and Unusual Clusters

For continuous numeric data, listing every distinct value adds little insight. Typically combine **min/max, mean, median, percentiles, zero/negative/NULL rates, and histograms**. These metrics are exploratory; statistical extremity alone does not mean a value violates business rules.

### 8.1. Order Amount Statistics

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(amount_vnd) AS non_null_amount_count,
    COUNT(*) FILTER (WHERE amount_vnd IS NULL) AS missing_amount_count,
    COUNT(*) FILTER (WHERE amount_vnd = 0) AS zero_amount_count,
    COUNT(*) FILTER (WHERE amount_vnd < 0) AS negative_amount_count,
    MIN(amount_vnd) AS min_amount_vnd,
    MAX(amount_vnd) AS max_amount_vnd,
    ROUND(AVG(amount_vnd), 2) AS mean_amount_vnd,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY amount_vnd::double precision
    ) AS median_amount_vnd,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY amount_vnd::double precision
    ) AS p95_amount_vnd
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07';
```

`PERCENTILE_CONT` interpolates quantiles, and casting to `double precision` suits **exploration**, though it can lose precision for very large amounts; official financial calculations and reconciliations must use `NUMERIC` and explicit monetary rules. The mean can jump because of a few huge orders while the median barely moves; inspect both and segment by order type.

### 8.2. Histogram Buckets with Out-of-Range Bins

```sql
SELECT
    WIDTH_BUCKET(
        amount_vnd, 0::numeric, 1000000::numeric, 10
    ) AS bucket_no,
    COUNT(*) AS frequency_count
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07'
  AND amount_vnd IS NOT NULL
GROUP BY bucket_no
ORDER BY bucket_no;
```

In this example, buckets `1..10` represent **100,000 VND** intervals from `0` to **less than** `1,000,000 VND`. Bucket `0` holds values `< 0`; bucket `11` holds values `>= 1,000,000`. **`NULL` does not appear in the histogram** because it was filtered out; track missingness separately. For long-tailed data, use log scales or quantiles for finer resolution, clearly document binning, and never delete out-of-range values.

### 8.3. Numeric Patterns Worth Investigating

- An amount column with **unusually many zeros** may reflect uncomputed amounts or 100% discounts; check transaction type before flagging as errors.
- A sharp spike at `999999`, `-1`, or `9999-12-31` may be a **sentinel/default value** or valid per contract; verify with the producer.
- A bimodal distribution with two distant clusters may reflect two product/channel tiers, or mixed **VND and thousands-of-VND units**.
- Extreme skew may stem from misplaced decimal points, `JOIN` fan-out, unit conversion errors, or customer-mix shifts.
- A sudden drop in amount cardinality may stem from precision-losing rounding, parse failures, or default value substitution.

Across currencies, do not compare raw amounts directly across different units: convert using **approved exchange rates and effective timestamps** if the business permits. Histograms and percentiles do not verify individual transaction accuracy; transaction-level reconciliation requires an independent source.

## 9. Temporal Domains: Common Dates, Anomalous Instants, and Latency

Temporal fields can be profiled by hour/day-of-week, year, min/max, blank rate, default timestamps, and gaps between events. Separate **event time (`event_at`)** from **ingestion time (`ingested_at`)**; they answer different questions.

Assume the business expects records within **15 minutes** of event occurrence and tolerates **5 minutes** of source clock skew. These are illustrative thresholds to be used only when matching the SLA and source characteristics:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at IS NULL
    ) AS missing_timestamp_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
          AND ingested_at < event_at - INTERVAL '5 minutes'
    ) AS suspicious_future_event_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
          AND ingested_at - event_at > INTERVAL '15 minutes'
    ) AS late_ingestion_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
    ) AS p95_event_to_ingestion_minutes
FROM staging_orders
WHERE ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND ingested_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07';
```

`p95_event_to_ingestion_minutes` is computed over rows with both timestamps; it may contain negative latencies when source clocks are ahead. Inspect the negative tail, positive tail, and **valid denominator** before publishing. To measure time until dashboard availability, you also need the timestamp when data is **committed/ready for consumption** in the target system: `ingested_at` reflects ingestion only.

Hourly order distributions shift with time zones and business hours; always state the display time zone before concluding "suddenly zero transactions at midnight." For daily batch jobs, multi-hour gaps are normal. A historical table from last year is not untimely merely because `event_at` is old; timeliness depends on **deadlines and intended use**.

## 10. Detecting Distribution Shifts and New Values

Point-in-time profiling shows current state; **monitoring distribution drift** detects changes over time. Not every change is an error: product launches, status updates, seasonality, or promotions can legitimately shift distributions.

### 10.1. Comparing Frequency Tables Across Two Periods

Suppose a source has three valid codes `PAID`, `FAILED`, `PENDING`:

| Status | Baseline period | Current period | Percentage-point change |
| --- | ---: | ---: | ---: |
| `PAID` | 90% | 80% | -10 |
| `FAILED` | 8% | 18% | +10 |
| `PENDING` | 2% | 2% | 0 |

A 10-percentage-point shift from `PAID` to `FAILED` may reflect genuine payment failures, a shift in new-customer mix, or a status mapping issue in an integrated source. Reconcile order counts, segment by channel, and verify against the payment source before concluding.

A simple quantitative metric comparing two distributions over the **same label set** is *total variation distance*:

\[
D_{TV}(P,Q)=\frac{1}{2}\sum_{c\in C}|P(c)-Q(c)|
\]

With proportions in `[0,1]`, the metric ranges from `0` (identical distributions) to `1` (disjoint probability mass). For the table above: `(|0.90-0.80| + |0.08-0.18| + |0.02-0.02|)/2 = 0.10`. This measures **magnitude of change**, not error probability or proof of root cause.

For a meaningful comparison, you must:

1. Fix the same **group definitions**, units, statuses, and grain; include `NULL`/`OTHER`/new values if present.
2. Select comparable windows by day-of-week, cutoff time, and source; do not mix incomplete batches with full batches.
3. View **absolute counts**, proportions, and sample size side by side. The same 10-percentage-point shift has very different confidence at N=10 versus N=100,000.
4. Check for valid changes caused by releases, business workflow changes, campaigns, or reference catalog updates.
5. When alerts recur, calibrate **thresholds by business impact**, backtest on historical data, and reduce false positives rather than setting one arbitrary threshold for all columns.

### 10.2. Three Alert Types to Separate

| Alert type | Example | Verification method |
|---|---|---|
| **New value appeared** | `order_status='COMPLETE'` seen for first time | Check contract version and catalog changelog; inspect source records |
| **Valid value shifted unusually in frequency** | `FAILED` rose from 8% to 18% | Compare groups, time windows, payment errors, and product changes |
| **Domain disappeared / missing data** | `PENDING` status suddenly drops to 0, total orders plunge | Check source counts, ingestion timing, filters, schema, and state transition logic |

**Not seeing a value in a small batch does not mean it was removed from the system.** When tracking catalog evolution, record `first_seen_at`, `last_seen_at`, counts, source, approval status, and contract version to explain changes.

## 11. Java Practice: Counting Frequencies and Classifying Domains

Java can validate records at an API, consumer, or profiling job. The following Java 17+ example counts frequencies in a status list, separating the **missing group** with a dedicated key type to avoid colliding with literal sentinel strings like `"<NULL>"` that might appear in real data:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class StatusProfiler {
    record Category(String value, boolean missing) {}

    record Profile(long total, long missing, long outOfDomain,
                   Map<Category, Long> frequencies) {}

    private static final Set<String> ALLOWED =
        Set.of("PAID", "FAILED", "PENDING");

    static Category categorize(String raw) {
        if (raw == null || raw.strip().isEmpty()) {
            return new Category(null, true);
        }
        return new Category(raw.strip().toUpperCase(Locale.ROOT), false);
    }

    static Profile profile(List<String> rawStatuses) {
        Map<Category, Long> counts = rawStatuses.stream()
            .map(StatusProfiler::categorize)
            .collect(Collectors.groupingBy(
                category -> category, Collectors.counting()
            ));

        long missing = counts.getOrDefault(new Category(null, true), 0L);
        long invalid = counts.entrySet().stream()
            .filter(entry -> !entry.getKey().missing()
                && !ALLOWED.contains(entry.getKey().value()))
            .mapToLong(Map.Entry::getValue)
            .sum();

        return new Profile(rawStatuses.size(), missing, invalid,
                           Map.copyOf(counts));
    }

    public static void main(String[] args) {
        List<String> sample = Arrays.asList(
            "PAID", " paid ", "FAILED", null, "FINSHED"
        );
        Profile result = profile(sample);
        System.out.println("Total: " + result.total());
        System.out.println("Missing: " + result.missing());
        System.out.println("Out of domain: " + result.outOfDomain());
        System.out.println("Frequencies: " + result.frequencies());
    }
}
```

**Expected output:** `total = 5`, `missing = 1`, `outOfDomain = 1`; the normalized `PAID` group has frequency `2`. `Map` iteration order is unspecified, so Top-K reporting should explicitly sort by frequency and a tie-breaker.

`String.strip()` and `Locale.ROOT` fit this ASCII `PAID/FAILED/PENDING` example, yet do not guarantee identical normalization for all Unicode variants or special whitespace; production systems must align Java, SQL, and the data contract. Normalization erases raw code traces, so **preserve both raw and canonical values** when logging errors to investigate variant origins.

**Operational limit:** Counting with a `Map` holds one entry per distinct value, using memory proportional to distinct count `U`, which is unsuitable for loading unbounded identifiers into RAM. For very large data, aggregate in the database, partition, or use an appropriate streaming/state store; consider approximate algorithms such as HyperLogLog for **cardinality estimation** when exact counts are not required. Financial processing and forbidden-code detection must use exact checks wherever needed.

## 12. Turning Profiling Findings into Pipeline Rules and Monitoring

Domain analysis is **exploratory**, whereas quality rules drive repeatable action. Do not turn every rare value or minor fluctuation into an incident. An order pipeline might illustrate monitoring targets as follows:

| Signal | Measurement definition | Proposed action |
|---|---|---|
| Missing status | Rows with `NULL` or blank after normalization rule / total batch rows | Quarantine if status is required; investigate source and track by channel |
| Outside allowed domain | Rows whose normalized code is not in active code set / rows with a code | Retain raw value, error code, and catalog version; verify contract changes |
| Format variant | Rows valid after normalization but raw != canonical / total rows | Block or auto-normalize per contract; monitor variant-producing sources |
| Top-1 concentration | Mode frequency / total rows at the same grain | Alert on major shifts vs. comparable baseline; check counts and mix |
| New category count | Normalized values appearing for the first time in the period | Cross-check code registry and release schedule |
| Rare invalid values | Out-of-domain codes appearing rarely yet having high impact | Do not ignore just because outside Top-K; prioritize by risk |
| Numeric sentinel ratio | Rows with defaults classified as invalid / applicable rows | Detect mapping bugs or missing-data masking via defaults |
| Profile freshness | Time from window close to profiling report completion | Track SLA, retries, backfills, and result versions |

Thresholds must reflect business goals, scale, and actual baselines. For instance, missing-address rates cannot be compared between in-store pickup and delivery orders; similarly, `PENDING` may be common at ingestion yet rare in settled order tables. Always compute over the **population actually required to satisfy the condition**.

### Storing Auditable Results

An illustrative output structure:

```json
{
  "dataset": "staging_orders",
  "column": "order_status",
  "grain": "one physical row per ingested order record",
  "window_start": "2026-11-30T17:00:00Z",
  "window_end_exclusive": "2026-12-07T17:00:00Z",
  "normalization_rule": "trim_upper_v1",
  "allowed_domain_version": "approved_statuses_v3",
  "row_count": 1000,
  "missing_count": 3,
  "outside_domain_count": 1,
  "format_variant_count": 6,
  "top_value": "PAID",
  "top_value_frequency": 946
}
```

This is **illustrative data matching the 1,000-row example**, not actual query output. The two UTC timestamps correspond exactly to 2026-12-01 00:00 through before 2026-12-08 00:00 in `+07`. Production records also need batch/snapshot IDs, evaluation timestamps, rule owners, query versions, lineage, and error-record storage pointers. Avoid exposing personal or sensitive data in public profiling reports; for such fields, store aggregated statistics or controlled identifiers.

## 13. Performance, Reliability, and Common Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Checking only schema and regex | Shape-valid but business-invalid codes slip through | Validate against approved domains and authoritative values |
| Dropping `NULL` before computing frequencies | Rates look clean while hiding missingness | Report missing separately and declare the denominator |
| Checking only Top-10 | Rare invalid codes or small anomalies go undetected | Monitor tail, new values, and out-of-domain separately |
| Normalizing before saving raw | Loses evidence of source casing/whitespace/encoding bugs | Store both raw and canonical with rule version |
| Aggregate distribution masks source errors | Small high-error segment is drowned out | Slice by channel, source, version, and time with counts |
| Comparing incomplete windows | False alerts from late arrivals or load schedules | Compare closed batches under matching SLAs and time zones |
| Applying current domain to historical data | Falsely flags previously valid codes or misses deprecated ones | Use effective-dated and versioned reference domains |
| Treating common values as correct | High-volume repeated errors appear normal | Verify with independent evidence when assessing accuracy |
| Counting rows while ignoring grain/duplicates | Frequencies inflated by retries or many-to-many `JOIN`s | Define business keys, check duplicates, and establish grain first |
| Running `COUNT(DISTINCT)` on huge data every minute | High CPU/memory load, pipeline slowdowns | Sample for exploration, use summary tables, partitioning, or error-bounded estimates |
| Treating every rare value as an error | Blocks valid edge cases, causes alert fatigue | Check domain and impact before setting thresholds |

A well-run system can maintain daily per-source profile tables storing normalized group frequencies in an analytical warehouse and compute deltas against baselines. Frequent computations should account for high-cardinality `GROUP BY` costs, full table scans, partitioning on `ingested_at`, incremental updates, and backfill adjustments. For metrics used as transaction gates, ensure accuracy and freshness meet the needs of that gate.

## 14. Comprehensive Practice Exercise

An order ingestion system reports after releasing a new app version:

- `FAILED` rate rose from 4% to 12% in the Mobile channel, while Web remained unchanged.
- Raw codes ` failed ` and `PENDNG` appeared.
- Total Mobile records grew rapidly; some records had repeated `order_id`s.
- The dashboard displays only the top 5 statuses and groups rarer ones into `OTHER`.

**Investigation tasks:**

1. Determine table grain, dataset selection, and denominators for pre/post-release comparison. Check whether retries or duplicate writes are distorting the rates.
2. Run **raw** and **normalized** domain statistics. Distinguish ` failed ` from `PENDNG` under the approved contract.
3. Build frequency tables by `sales_channel` and day; inspect Top-K **alongside the tail** to catch rare codes.
4. Reconcile against Mobile payment events or error logs to verify whether the `FAILED` spike reflects real transactions or a new status mapping bug.
5. Propose rules to detect out-of-domain codes, alerts for distribution shifts, and storage/quarantine procedures for error records. Explain how to handle valid updates to the status catalog.

**Assessment hints:** ` failed ` is a **format variant** if rules allow normalization to `FAILED` (and potentially a storage violation if the contract requires canonical storage). `PENDNG` is **out of domain**, and must not be auto-mapped to `PENDING` based on string distance alone. The `FAILED` spike may be a real change or an integration bug; check payment evidence and traffic mix. Duplicate `order_id`s require clarifying grain and retry handling before choosing row vs. order counts. A Top-5-only dashboard is insufficient to surface all invalid codes.

## Operational Checklist

- [ ] Lock down grain, business objective, source, time window, and sampling method.
- [ ] Preserve raw counts including `NULL`, empty strings, placeholders, and anomalous values.
- [ ] Define contract-aligned normalization; analyze raw and canonical in parallel.
- [ ] Compute `COUNT(*)`, missing, distinct, frequency, mode, Top-K, and tail; publish denominators.
- [ ] Distinguish observed domains from versioned, effective-dated allowed domains.
- [ ] Slice by source/channel/version and equivalent time windows; include sample sizes.
- [ ] For numeric and temporal fields, inspect min/max, percentiles, buckets, defaults, and lag.
- [ ] Verify rare values or significant shifts with evidence and business owners.
- [ ] Define error codes, record handling, alert thresholds, and safe backfill/replay procedures.
- [ ] Persist profile version, rules, execution timestamp, and filters to reproduce results.

## Key Takeaways

Value domain analysis shows **which values exist in the data**; frequency distributions show **how often each value occurs and where mass concentrates**; Top-K plus tail analysis catches both **unusually common defaults and rare invalid codes**. This provides strong exploratory evidence for designing DATA_QUALITY controls, though **it does not by itself prove accuracy**. Reliable conclusions require the right grain, denominators, source/time context, authoritative reference domains, and root-cause verification before fixing data or blocking pipelines.
