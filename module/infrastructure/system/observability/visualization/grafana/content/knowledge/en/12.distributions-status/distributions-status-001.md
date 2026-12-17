# Distinguishing Value Distributions from Time Trends

Two services have the same average latency of **300 ms**, yet one service answers every request around 300 ms, while the other usually responds in 100 ms and occasionally takes more than 1 second. If you only look at the **time-series average line**, an on-call engineer might conclude the two services behave identically. If you look at the **latency distribution**, the difference in experience for the slow group of requests becomes clear.

This lesson belongs to the **Distributions and Status** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible data sources; and how to use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. The direct topic of this lesson is distinguishing **“when does a value change?”** from **“where do values concentrate and how are they spread?”**.

> **Core principle:** **Time series** charts prioritize the **time** axis and how a metric evolves; **Histogram** prioritizes the **frequency/distribution of values** across a set of observations; **Heatmap** can show **how a distribution changes over time**. You cannot reconstruct a full distribution from an aggregated average or p95 line alone.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish **time series**, **value distribution**, **frequency**, **bucket/bin**, **percentile**, and **state groups**.
2. Choose accurately among **Time series**, **Histogram**, **Heatmap**, **Stat**, **Bar chart**, and **State timeline/Status history** for a specific operational question.
3. Explain why two systems with the same mean or a similar p95 line can still have different distributions.
4. Understand the input requirements for building a histogram from **individual observed values** or **pre-aggregated bucket counts**, avoiding confusion with a set of time series points.
5. Correctly read a **Prometheus classic histogram** composed of cumulative buckets, and use **rate/increase** and **histogram_quantile**.
6. Know how to use data from Loki or SQL for distribution analysis and recognize the limitations of Tempo trace data when sampling is enabled.
7. Inspect data in **Explore**, **Inspect → Data/Query inspector**, and verify time range, labels, units, bucket width, sample count, and the impact of changing the time range.
8. Build one panel describing a **trend** and one panel describing a **distribution**, then state conclusions with supporting evidence and limitations.

## 2. Which Questions Need Time, and Which Need Distribution?

### 2.1. Trends Over Time

A **trend** question focuses on **timing**:

- When did the request rate start increasing?
- Did p95 latency increase after deployment or before deployment?
- Has the error ratio returned to baseline?
- How do CPU, queue depth, or error request counts fluctuate minute by minute?

The chart typically has **timestamps on the X-axis** and metric values on the Y-axis, such as requests/s, %, milliseconds, or seconds.

### 2.2. Value Distribution

A **distribution** question focuses on **how often different values occur**:

- How many milliseconds do most requests take?
- How many requests exceed 500 ms or 1 second?
- Is response size concentrated around 1 KB, or does it have a large tail?
- Are there two clusters of fast and slow requests?
- Are there many outliers or a wide spread?

A typical Histogram chart has **value ranges on the X-axis**, such as 0–200 ms, 200–500 ms, 500–1,000 ms; the Y-axis shows **observation count** or **proportion/frequency**, depending on configuration and data.

**Note:** A standard Histogram does not show **exactly when slow requests occurred**, because time position is not the primary axis.

### 2.3. Distributions Changing Over Time

If you want to ask: “**When did slow requests start appearing more frequently?**”, you may need a **distribution-over-time Heatmap**:

- **X:** time intervals.
- **Y:** latency or value buckets.
- **Color:** count or intensity in that bucket during that time interval.

A Heatmap combines two dimensions, but to read it correctly you must know whether the input data represents **count per bucket**, **rate per bucket**, or another form.

### 2.4. Quick Selection by Goal

| Question | Suitable initial visualization | Why |
|---|---|---|
| When did p95 latency increase? | **Time series** | Preserves the time axis |
| Which range does request latency usually fall into? | **Histogram** | Counts/aggregates by value interval |
| When did the high-latency group appear more after deploy? | **Heatmap** | Represents buckets over time |
| What is the current p95 value? | **Stat** | Highlights a single selected value |
| How many requests belong to each HTTP status code? | **Bar chart / Table** | Discrete categorical groups |
| Which instance transitioned Healthy → Degraded → Down and when? | **State timeline / Status history** | Discrete states over time |
| Which spans did a slow request pass through? | **Tempo trace view** | Parent–child structure and span duration |

**State timeline** is not a histogram: it represents **states along the time axis** and does not directly answer questions about continuous measurement distributions. This distinction is important in the **Distributions and Status** chapter where visualization names may sound similar.

## 3. Example: Two Groups with the Same Mean but Different Experiences

Consider 10 requests in the same measurement window, with all latencies in **ms**.

**Group A — steady latency:**

~~~text
300, 300, 300, 300, 300, 300, 300, 300, 300, 300
~~~

**Group B — mostly fast with a slow tail:**

~~~text
100, 100, 100, 100, 100, 100, 100, 100, 1100, 1100
~~~

Both have **mean = 300 ms**:

~~~text
Mean A = (10 × 300) / 10 = 300 ms
Mean B = (8 × 100 + 2 × 1100) / 10 = 300 ms
~~~

However:

- **A:** every request takes 300 ms.
- **B:** 80% of requests take 100 ms, while 20% have to wait 1,100 ms.
- **Median (p50) of B** by common convention = 100 ms, whereas A = 300 ms.
- **p90 of B** using the nearest-rank rule for 10 points is 1,100 ms; **p90 of A** is 300 ms.

There are multiple percentile interpolation methods; for small sample sizes, p90 results may vary by tool. The main point **does not depend** on the method: group B has a **pronounced slow tail** even though its mean matches A.

### 3.1. If Only a Single Average Is Displayed

| Group | Requests | Mean latency | Requests over 500 ms |
|---|---:|---:|---:|
| A | 10 | 300 ms | 0 |
| B | 10 | 300 ms | 2 |

A **Stat** panel displaying the mean will show **300 ms** for both groups. A **Time series of per-minute mean** can also look identical if every minute contains the same distribution pattern.

**Valid conclusion:** The averages are the same. **Invalid conclusion:** All requests or tail latency experiences are the same.

### 3.2. If Viewing a Histogram

Choose three illustrative value ranges:

| Latency bucket | Group A | Group B |
|---|---:|---:|
| [0, 200) ms | 0 | 8 |
| [200, 500) ms | 10 | 0 |
| [500, 1200) ms | 0 | 2 |
| **Total** | **10** | **10** |

The histogram for A is concentrated in 200–500 ms. The histogram for B has one very fast cluster and one very slow cluster. The two distributions are completely different despite having the same mean.

**How to read:** The X-axis shows **latency intervals**, not 10:00, 10:01…; the Y-axis shows **request frequency** in each interval. Bucket width is chosen by the designer and must be explicitly stated.

### 3.3. Mental Model Diagram

~~~mermaid
flowchart TD
    R["10 requests per group<br/>observed latency"] --> M["Compute mean"]
    R --> H["Classify into latency bins"]
    M --> S["A = 300 ms<br/>B = 300 ms"]
    H --> HA["Histogram A<br/>10 requests in 200–500 ms"]
    H --> HB["Histogram B<br/>8 requests under 200 ms<br/>2 requests over 500 ms"]
    S --> T["A single summary number does not show<br/>slow tail and spread"]
    HA --> C["Compare distribution shape"]
    HB --> C
~~~

## 4. Conversely: Two Sets with the Same Histogram but Different Trends

Suppose both have **5 fast requests (100 ms)** and **5 slow requests (1,000 ms)**. Consider two scenarios:

- **Scenario X:** The five slow requests occur consecutively **after** a deployment.
- **Scenario Y:** Fast and slow requests alternate throughout the entire period.

The histogram over the entire time range can be **identical**: 5 requests in the fast bucket and 5 requests in the slow bucket. Yet the operational progression differs:

| Timestamp | Scenario X | Scenario Y |
|---|---:|---:|
| 10:00 | 100 ms | 100 ms |
| 10:01 | 100 ms | 1,000 ms |
| 10:02 | 100 ms | 100 ms |
| 10:03 | 100 ms | 1,000 ms |
| 10:04 | 100 ms | 100 ms |
| 10:05 | 1,000 ms | 1,000 ms |
| 10:06 | 1,000 ms | 100 ms |
| 10:07 | 1,000 ms | 1,000 ms |
| 10:08 | 1,000 ms | 100 ms |
| 10:09 | 1,000 ms | 1,000 ms |

**Scenario X** suggests a change aligned with a point in time. **Scenario Y** suggests an alternating behavior present throughout. A single Histogram aggregating the entire period cannot distinguish the two scenarios; **Time series or Heatmap** helps answer “**when?**”.

> **Two complementary questions:** “How many slow requests are there?” is about distribution; “When did slow requests start appearing?” is about time.

## 5. Differences Between an Observation, a Time Series Point, and a Bucket

In an observability system, data reaches Grafana at many aggregation levels. Understanding the **unit being counted** is a prerequisite.

| Data | What one element represents | Can it be used to infer request latency distribution? |
|---|---|---|
| A log record containing duration of **one request** | One logged request | Possibly, if data is complete and coverage is understood |
| A Tempo span containing duration | One span/operation, possibly inside a sampled request | Only represents spans/traces present in the stored set |
| A **request rate** sample | Estimated rate at one timestamp | **Not** a single request latency |
| A **p95 latency** point | A percentile computed for an interval/group | **Cannot** reconstruct the original full distribution |
| A **mean latency** point | Average of multiple requests | **Does not** reveal tail or variance |
| A Prometheus **histogram bucket** | Counter of observations below a threshold (classic histogram) | Can estimate distribution if there are enough buckets/counts and semantics are right |
| A SQL row with **GROUP BY** | Aggregated result of multiple events | Depends on whether it stores count per bucket or just one summary value |

In particular: if a Histogram panel receives **60 p95 values**, one per minute, it may produce a **“distribution of 60 per-minute p95 values”**. This is **not** the latency distribution of all requests during that hour. The two statistical objects can be completely different.

## 6. How to Build a Histogram from Observed Values

### 6.1. What Are Bins/Buckets?

A histogram divides the value axis into intervals called **bins** or **buckets**, then counts the number of observations in each interval.

Example latency measured in ms:

~~~text
0–200 ms        : 8 requests
200–500 ms      : 0 requests
500–1200 ms     : 2 requests
~~~

Total is **10 requests** if the intervals do not overlap and cover the entire set of observations.

Boundary conventions must be defined, for example:

~~~text
[0, 200)      includes 0 but not 200
[200, 500)    includes 200 but not 500
[500, 1200)   includes 500 but not 1200
~~~

Do not choose a bucket sequence that accidentally omits outlier observations, such as requests over 1200 ms, while still labeling the chart “distribution of all requests”.

### 6.2. Bucket Width Changes Chart Shape

With the same data, divisions such as **every 50 ms**, **every 200 ms**, or buckets designed around SLO thresholds can produce very different chart shapes.

| Bin choice | Benefit | Risk |
|---|---|---|
| Very narrow | Reveals small clusters and detailed outliers | Many bins with low counts, noisy when data is sparse |
| Wide | Easy overview, fewer bars | Hides bimodal fast/slow clusters and hides tail |
| Aligned to engineering thresholds | Easy to see requests exceeding SLO | Hard to judge shape within each interval |
| Unequal widths | Fits long-tailed latency | Comparing raw count heights between wide and narrow bins can mislead |

If **bins have different widths**, raw **count** heights must not be interpreted as equal probability density along the X-axis. When density comparison is needed, normalize by bin width and explain clearly.

### 6.3. Count, Proportion, and Density

A histogram can represent:

- **Count:** how many observations fall into each bucket.
- **Relative frequency:** count / total observations; proportions across valid buckets sum to 1 (or 100%).
- **Density:** accounts for bucket width; suitable when comparing intervals of different sizes.

For example, two groups have very different request volumes: A has **100 requests**, B has **1,000,000 requests**. Comparing **count** bars will make B almost always look taller. To compare **distribution shape**, you can normalize to **proportion**, while still checking **sample size**; 30% of 10 observations is not as reliable as 30% of millions of observations in every situation.

### 6.4. A Percentile Is Not a Bucket

- **p50 (median):** the value threshold at which roughly half of observations are no larger than it, per the percentile convention.
- **p95:** the value threshold at which roughly 95% of observations are no larger than it.
- **Bucket [200, 500) ms:** a value interval used for counting, not a percentile.

**p95 = 800 ms** does not mean **95% of requests took exactly 800 ms**. It describes the position of a quantile in the distribution; it does not directly reveal multimodality, sample count, or the upper tail beyond it.

## 7. Histogram, Time Series, and Heatmap: How to Read the Axes

| Property | Time series | Histogram | Distribution-over-time Heatmap |
|---|---|---|---|
| **X-axis** | Time | Value range (latency, bytes...) | Time |
| **Y-axis** | Metric value | Count, proportion, or density | Value buckets |
| **Color** | Distinguishes series/thresholds | Groups or frequency representation | Count/intensity in time × bucket cell |
| **Common input** | Numeric series with timestamps | Observed values or suitable bucket-count tables | Time-bucketed distribution data |
| **Answers** | When did it change? | What does the value spread look like? | When did the distribution change? |
| **Preserves time order** | Yes | Usually no | Yes, across time bins |
| **Pitfall** | Mean hides tail; resolution smooths spikes | Aggregating full range hides incident start time | Color affected by bucket width/normalization |

### 7.1. A Time Series Can Contain Percentiles Without Becoming a Distribution

A p95 query evaluated every minute produces **a sequence of p95 values over time**. It is very useful to see when tail latency started rising. However, **each p95 point summarizes many requests** in that window; the panel cannot deduce how long each individual request took from this p95 sequence alone.

### 7.2. A Histogram Can Take a Time Series as Input and Still Discard Time Order

In some data flows, a Histogram visualization can be built from **numeric values of one or more existing series**. It groups input points by **value**, not by timestamp. If each input point is **one minute's p95**, the histogram's unit of observation is **one p95-per-minute**, not **one HTTP request**.

You must state clearly whether it is a “Histogram of **per-request latency**” or a “Histogram of **per-minute p95 values**”. Without distinguishing them, the panel title easily misleads viewers.

### 7.3. What More Does a Heatmap Show?

Suppose after a deploy at 14:05, the proportion of requests in the bucket **over 1 second** jumps suddenly. A heatmap of **time × latency bucket** can show strong color intensity appearing in high buckets after 14:05.

By contrast, a histogram covering 13:00–15:00 only shows there is a group of slow requests, **without indicating when that group formed**.

**Note:** A Heatmap can accept backend-bucketed data or compute bins itself depending on the visualization/version. Before interpreting color, you need to know whether it represents **count per interval**, **rate**, or a normalized level. Do not directly compare color darkness between two heatmaps with different time bins, bucket widths, or color scales.

## 8. Prometheus: What Data Does a Classic Histogram Contain?

An application instrumenting HTTP duration with a **Prometheus classic histogram** may expose time series such as:

~~~text
http_request_duration_seconds_bucket{service="checkout",le="0.1"}  80
http_request_duration_seconds_bucket{service="checkout",le="0.3"}  210
http_request_duration_seconds_bucket{service="checkout",le="1"}    290
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 300
http_request_duration_seconds_count{service="checkout"}           300
http_request_duration_seconds_sum{service="checkout"}             72.5
~~~

These numbers are **illustrative only** at one point in time. Actual metric/label names may differ. In a classic histogram:

- **_bucket{le="x"}** is a **cumulative counter**: the number of observations with value **less than or equal to x** since the counter started (and it can reset when the process restarts).
- **_bucket{le="+Inf"}** includes all observations, normally equal to **_count** for the same series scope and timestamp.
- **_count** is the total number of recorded observations.
- **_sum** is the sum of observed values, in **seconds** in this example if measuring duration in seconds.
- Buckets with larger `le` must have cumulative values **no smaller than** preceding buckets for the same labels and timestamp.

**Do not plot cumulative counters directly as per-bucket frequencies!** Bucket `le="1"` **already includes** requests under 0.1 s and 0.3 s. The buckets overlap cumulatively.

### 8.1. Converting Cumulative Buckets to Interval Counts

From the example above:

| Latency interval | Calculation | Illustrative count |
|---|---|---:|
| At most 0.1 s | le=0.1 | 80 |
| (0.1, 0.3] s | le=0.3 − le=0.1 | 210 − 80 = 130 |
| (0.3, 1] s | le=1 − le=0.3 | 290 − 210 = 80 |
| Over 1 s | le=+Inf − le=1 | 300 − 290 = 10 |
| **Total** | le=+Inf | **300** |

This table describes **all cumulative observations since the counter began** at that illustrative timestamp. When you want the distribution for the **last 5 minutes**, use **increase** or **rate** on bucket counters to get the increment within the window, rather than reading raw cumulative counters and calling that 5 minutes.

### 8.2. Querying Distribution in a 5-Minute Window

A suitable PromQL expression for the **cumulative rate by `le` threshold** of checkout:

~~~promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

Each returned series corresponds to one **`le`** and has units of approximately **observations/second**. These are still **cumulative buckets by `le`**, not non-overlapping intervals. A Heatmap visualization supporting histogram bucket data can use the appropriate structure; depending on plugin/version, data may need to be transformed into true bins.

To get the estimated increase of bucket counters over 5 minutes, use:

~~~promql
sum by (le) (
  increase(
    http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

This is an **estimated count of observations not exceeding `le` in 5 minutes**, not an exact integer count from a raw event table; **increase** can return non-integer values due to extrapolation and counter reset handling. To represent frequency per interval, take the **difference between two consecutive thresholds** while preserving the same time and grouping.

### 8.3. Plotting p95 Over Time from a Classic Histogram

To answer “when did checkout p95 latency increase?”, use:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        env="prod",
        service="checkout"
      }[5m]
    )
  )
)
~~~

This expression returns **a series of estimated p95 values over time**, suitable for **Time series** or **Stat**. It is not a histogram visualization containing all bins. The value is **estimated from bucket boundaries**, so accuracy depends on bucket design, observation count, and histogram type.

To view corresponding request volume:

~~~promql
sum(
  rate(
    http_request_duration_seconds_count{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

Placing p95 next to traffic helps avoid overreacting to a wildly fluctuating p95 when there are very few requests.

### 8.4. Classic Histogram and Native Histogram

Prometheus also has **native histograms**, which store buckets differently from classic histograms. Some PromQL functions support native histograms and syntax can differ from using classic **_bucket{le=...}**. This lesson uses **classic histogram for illustration**; do not assume every similarly named metric exposes **_bucket**, **_sum**, and **_count**, or that every plugin/Grafana version converts native histograms the same way.

Before writing queries, inspect the actual **metric type**, labels, backend capabilities, and result format in Explore. A **Summary** containing quantiles may **not be aggregatable into a service-wide distribution** the way histogram buckets are; do not average per-instance p95 values and treat that as the service-wide p95.

## 9. Preserve Grouping Dimensions When Comparing Distributions

If checkout has multiple **regions** or **routes**, a globally aggregated distribution can hide a slow subset. For example:

- APAC region: 99% of requests are fast.
- EU region: a large fraction of requests are slow.
- System-wide total: most traffic comes from APAC, so the overall histogram still looks healthy.

To see the difference, preserve a grouping label in PromQL:

~~~promql
sum by (region, le) (
  rate(
    http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

If you want p95 by region:

~~~promql
histogram_quantile(
  0.95,
  sum by (region, le) (
    rate(
      http_request_duration_seconds_bucket{
        env="prod",
        service="checkout"
      }[5m]
    )
  )
)
~~~

**The two queries still serve two different questions:** the first keeps information by **bucket**; the second returns **p95 per region over time**.

**Limit cardinality:** Do not group by per-request ID, raw URLs containing IDs, trace IDs, or variables with too many distinct values. To investigate a specific request, use logs/traces with appropriate links instead of adding high-cardinality metric labels.

## 10. From Loki: Distribution of Values in Logs

If the application logs each request in JSON format, for example:

~~~json
{
  "service": "checkout",
  "duration_ms": 840,
  "status": 200,
  "trace_id": "example-trace-id"
}
~~~

then each log record can contain a **latency observation**. However, whether logs cover every request or only a subset depends on application design, sampling, and the pipeline.

### 10.1. LogQL Over Time

If Loki has stream label **service="checkout"** and the JSON parser extracts numeric field **duration_ms**, you can use an illustrative LogQL **unwrapped metric query**:

~~~logql
quantile_over_time(
  0.95,
  {service="checkout"}
    | json
    | unwrap duration_ms
    | __error__="" [5m]
)
~~~

This queries the **p95 of `duration_ms` values extracted from logs in a 5-minute window**, typically returning a time series per stream with data. Adjust log format/labels and verify syntax on your actual Grafana/Loki version; if there are multiple streams, define how to aggregate/group and compute quantiles properly rather than averaging individual p95 series.

If log duration is a string like **"840ms"**, unwrapping may require an appropriate **duration converter/parser** instead of treating it as a number in ms. When visualizing, verify the **unit** before setting thresholds or comparing against Prometheus metrics measured in seconds.

### 10.2. Why a Log Metric p95 Is Still Not a Full Histogram

The query above returns **a percentile at each timestamp**. It does not return a list of individual bucketed log durations to build a full histogram.

If you want to build a **distribution from log events**, choose an extraction mechanism that retrieves **per-event duration values** or computes **counts per bucket** in a layer capable of processing them. Do not feed a sequence of p95 log metrics into a Histogram and label it “distribution of all requests”.

**Important limitations:**

- Logs may be filtered by level; if only ERRORs are logged, the distribution represents errors, not all requests.
- There may be sampling, dropped logs, or ingest lag.
- Log queries often have line limits, retention limits, and access permissions.
- Log timestamps can differ from metric timestamps if the pipeline introduces delay.
- One request can emit multiple log lines, so identify the observation unit before counting.

## 11. SQL: Raw Durations vs. Aggregating by Bucket

If your environment uses a SQL data source storing **one row per request**, there are two approaches with different meanings.

### 11.1. Returning Raw Durations for a Histogram

Illustrative PostgreSQL example, with hypothetical table **http_requests(ts, service, env, duration_ms)**:

~~~sql
SELECT
  ts AS time,
  duration_ms
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = 'prod'
  AND service = 'checkout'
  AND duration_ms IS NOT NULL
ORDER BY ts;
~~~

If the Grafana Histogram visualization/adapter supports this input type, it can group **`duration_ms` values** into bins at the panel level. Learners must verify that the **`duration_ms`** column is numeric, the unit is ms, and the panel actually receives **enough observations**.

**Do not treat LIMIT as random statistical sampling.** For example, **ORDER BY ts LIMIT 1000** favors requests at the start of the time range and can skew the distribution if latency changes over time. For large datasets, design backend aggregation or documented sampling.

### 11.2. Aggregating Frequencies in PostgreSQL

PostgreSQL has the **`width_bucket`** function to bin numeric values. For example, suppose you want to divide 0 to under 2000 ms into 10 equal bins:

~~~sql
SELECT
  width_bucket(duration_ms, 0, 2000, 10) AS bucket_index,
  COUNT(*) AS request_count
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = 'prod'
  AND service = 'checkout'
  AND duration_ms IS NOT NULL
GROUP BY 1
ORDER BY 1;
~~~

With the illustrative PostgreSQL syntax above:

- Values **0 ≤ duration_ms < 2000** fall into bins **1–10**.
- Values below 0 go into group **0**; values 2000 or greater go into group **11**.
- **`bucket_index`** is a bin ID, **not a timestamp**.
- **`COUNT(*)`** is the number of requests in each bin, provided each original row truly represents one request.

This result is an **aggregated bucket-counts table**. You can use a **Bar chart** or appropriate visualization/transformations; do not feed already-aggregated counts into a Histogram and let the Histogram count those count values themselves, as that creates a “**distribution of counts**” rather than a duration distribution.

### 11.3. SQL Over Time Is a Different Query

To view mean latency per minute:

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  AVG(duration_ms) AS mean_duration_ms
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = 'prod'
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1;
~~~

The result contains **time and mean**, suitable for Time series. Even though the query comes from the same table, it discards the per-request distribution within each minute.

Similarly, if SQL groups by **latency bucket and time bin**, it can supply data for a Heatmap, provided the time frame, units, and statistical counts are interpreted properly.

## 12. From Tempo: Trace Duration and Sampling

Tempo serves **traces** and **spans**. A trace can contain durations of multiple spans, parent–child relationships, and attributes; do not confuse:

- **Duration of the entire request/trace**.
- **Duration of a single span** such as a database call.
- **HTTP duration observed by metrics** at the gateway or application.

They do not necessarily share the same start/end boundaries or the same statistical population.

### 12.1. Why Trace Distributions Can Be Skewed

If the system only retains **10% of traces via sampling**, the trace duration distribution is the distribution of **retained traces**, not automatically the distribution of all requests. If sampling prioritizes keeping slow or errored requests, the sample is even less representative of total traffic in the same proportions.

**Do not assume by default:** “Tempo has 100 traces, 20 traces over 1 second ⇒ 20% of all system requests are slower than 1 second.” To infer traffic-wide ratios, you must understand sampling, what is measured, and how statistics are computed.

### 12.2. Proper Role of the Trace View

- From the p95 Time series, identify the window when latency started rising.
- Open Explore or a data link to Tempo to inspect a relevant concrete trace.
- Check which span took the time and which dependency was slow.
- If the environment has **trace-derived metrics or TraceQL metrics**, verify capabilities and semantics before building charts.

Use traces to **explain the mechanism of a specific request or sample group**, not to claim the distribution of all requests from a few traces opened ad hoc.

## 13. Choosing Time Series, Histogram, or Heatmap in Grafana

### 13.1. If the Goal Is Detecting Anomaly Timing

1. Choose **Time series**.
2. Query p95, p99, mean, error ratio, and throughput over meaningful windows.
3. Annotate **window**, **unit**, and **service/environment**.
4. Add annotations for deployments or change events.
5. When a spike appears, narrow the time range and open logs/traces to investigate.

**Limitation:** p95 or mean is an aggregated statistic; to know whether a cluster of slow requests is large, add a histogram/heatmap or bucket counts.

### 13.2. If the Goal Is Distribution Shape Over One Period

1. Choose **Histogram** if numeric data representing **observations to be counted** is available and supported by the visualization.
2. Select the right **time range**. A histogram of 5 minutes before deploy and 5 minutes after deploy can differ.
3. Choose a **bucket width** meaningful for latency or request size.
4. Display **sample count**, value range, and unit.
5. When comparing two groups with very different traffic volumes, consider **proportions** instead of comparing raw counts alone.
6. Cross-check with Time series if you want to know **when** the distribution changed.

### 13.3. If the Goal Is Distribution Changing Across Multiple Periods

1. Choose **Heatmap**, when data can be represented as **time bin × value bin × count/intensity**.
2. Choose a wide enough time range and a resolution that does not hide short spikes.
3. Verify whether the data source provides raw observations or histogram buckets, and that the panel interprets the schema accurately.
4. Check **bucket boundaries** and color scales.
5. Do not compare heatmaps with different **time bins** or color normalization without converting.

### 13.4. Other Options Under “Status”

**State timeline** fits when data consists of states such as **Healthy, Degraded, Down** over time. For example, to see checkout transition from Healthy to Down at 14:05, a state timeline can be clearer than a Histogram.

However, if you want to know **how many minutes the service spent in the Down state** across the entire day, that is a **duration aggregation by state**; it requires an appropriate query/aggregation, which can then be shown in a Bar chart or Table. Changing the visualization without changing the query does not compute state durations automatically.

## 14. Hands-On Steps in the Grafana UI

Button names and locations can vary by Grafana version and plugin, but you can follow the cycle **Explore → Time series panel → Histogram/Heatmap → Inspect → compare**.

### 14.1. Environment Preparation

You need:

- Grafana connected to a data source with data, preferably **Prometheus** with latency histograms or an **SQL data source** with a numeric column representing requests.
- Permissions to create/edit dashboards in a practice folder.
- A time range containing data, e.g., **Last 1 hour** or an absolute range around an incident.
- Knowledge of **units**: whether the backend uses seconds or milliseconds.
- A concrete question: checkout latency distribution, or checkout p95 trend?

If no latency histogram exists, learners can still use the 10-request table in section 3 for a paper analysis exercise. **Do not generate fake metrics in production** just to match examples.

### 14.2. Lab A — Prometheus p95 Time Series

1. Open **Explore** and select the **Prometheus** data source.
2. Check whether the bucket metric exists. If the environment has **`http_request_duration_seconds_bucket`**, verify its labels.
3. Run the **`histogram_quantile`** expression from section 8.3, adapting metric/labels to the real data source.
4. Observe p95 over **Last 1 hour**.
5. Pick a fluctuating interval (if any) and note timestamps of increases/decreases.
6. Create a **Time series** panel, title it e.g. **Checkout p95 latency (5m)**, unit **seconds**.
7. Open **Query inspector** and **Inspect → Data** to verify the result consists of timestamps and p95 values.

**Question:** Can this panel tell you exactly how many requests fell into 800–1000 ms during the past hour? — **No**, because p95 summarizes the distribution.

### 14.3. Lab B — Viewing Bucket Counts

1. In Explore, run the query **`sum by (le) (increase(...[5m]))`** from section 8.2.
2. View the series labeled **`le`**.
3. Record several `le` thresholds and their values at a suitable evaluation timestamp.
4. Determine whether they are **cumulative counts** or non-overlapping interval counts.
5. With thresholds sorted ascending, take the **difference between two consecutive buckets** if you want the count in each interval.
6. Check for **`+Inf`**, window duration, request volume, and valid bucket count.

**Question:** If `le=1` increased by 120 and `le=0.3` increased by 90 in the same window, how many observations fell into (0.3, 1]? — **30** (based on estimated increase). Do not add 120+90 because the two thresholds overlap.

### 14.4. Lab C — Histogram from Observation Data

If an SQL data source and event duration table are available:

1. Open a new panel and select the corresponding SQL data source.
2. Query `duration_ms` values per section 11.1, scoped to the appropriate environment and time range.
3. Check in **Inspect → Data** that the **`duration_ms`** field is numeric and rows represent the right event type.
4. Select the **Histogram** visualization if supported by your version/data frame.
5. Adjust **bucket size**, **display name**, and **unit**.
6. Test narrow and wide buckets; note how the shape changes.
7. Test a **pre-deploy** time range and a **post-deploy** time range, keeping bucket definitions constant when comparing.
8. If queries are too heavy or data is already bucket-aggregated, stop loading raw records and switch to backend bucket-count processing.

**Key takeaway to prove:** You cannot treat counts from an aggregated histogram as raw duration values and let Histogram “count them a second time”.

### 14.5. Lab D — Heatmap If Supported by Source/Version

1. Create a **Heatmap** panel with a data source returning suitable time and bucket values.
2. If using classic histogram metrics, check how Grafana/the plugin handles cumulative bucket data; convert properly to non-overlapping bucket structures when needed.
3. Set the time range around a period showing slowdown.
4. Inspect the **Time axis**, **Y buckets**, and **color meaning** in the tooltip/legend.
5. Zoom into a timestamp with color intensity in high-latency buckets, then cross-check the **p95 Time series**.
6. From that timestamp, open **Loki/Tempo** if signals are linked.

If suitable data is unavailable, do not force a **per-minute p95** series into a heatmap of all request latencies.

## 15. Comparing Two Time Ranges Fairly

A common mistake is placing a “**before deployment: 5 minutes**” histogram next to an “**after deployment: 1 hour**” histogram and concluding post-deploy has more slow requests because counts are higher. Two histograms differing in **duration and traffic volume** are hard to compare by raw count alone.

### 15.1. Conditions to Control

| Factor | Verification question |
|---|---|
| **Time range** | Are the two periods the same length? |
| **Traffic** | How many observations are in each period? |
| **Sampling** | Is data sampled or filtered differently? |
| **Service/route/region** | Are we comparing the same request cohort? |
| **Unit** | Are seconds and milliseconds unified? |
| **Bucket boundaries** | Do both histograms use the same intervals? |
| **Normalization** | Comparing counts, percentages, or density? |
| **Retained data** | Did either period lose scrapes/logs/traces? |
| **Outlier handling** | Was the axis clipped or were requests > max bucket dropped? |

### 15.2. Two Interpretation Examples

**Example 1:** Before deploy there were 100 requests with 5 over 1 s; after deploy there were 1000 requests with 30 over 1 s.

- Count over 1 s increased **5 → 30**.
- Proportion over 1 s decreased **5% → 3%**.

Looking only at count, learners might say “slower”, whereas in **proportion** tail latency decreased. This alone does not prove the service improved if traffic volume, route mix, or sampling differed.

**Example 2:** Two hours have the same mean, yet one hour has many very fast and very slow requests. You need **histogram/percentiles**, not just a mean Time series.

## 16. A Distribution Alone Does Not Prove Root Cause

A bimodal histogram can suggest:

- Two route groups or request types with different processing times.
- Cache hits versus cache misses.
- Intra-region versus cross-region requests.
- A slow dependency or retries.
- Mixed data from multiple application versions.

However, a bimodal shape **does not prove** any specific cause. Investigation workflow:

~~~mermaid
flowchart TD
    A["Histogram shows 2 latency clusters"] --> B["Split by route / region / version<br/>keep buckets/units consistent"]
    B --> C["Time series p95 / heatmap<br/>see when the slow cluster appeared"]
    C --> D["Explore Loki<br/>filter exact service and time range"]
    D --> E["From trace_id/exemplar<br/>open Tempo trace view"]
    E --> F["Cross-check spans, dependencies,<br/>deployments, and retry behavior"]
    F --> G["Verify hypothesis<br/>with data and controlled changes"]
~~~

Use standardized **variables** like env, service, region, and route to select cohorts; use **data links** or **correlations** to pivot to logs/traces when context is sufficient. A **Mixed data source** can place numeric series from multiple backends in one panel, but it **does not automatically join request distributions** between Prometheus and Loki.

## 17. Common Pitfalls

| Symptom | Confusion / possible cause | How to resolve |
|---|---|---|
| Mean latency looks normal yet users report slowness | High distribution tail diluted in mean | Inspect p95/p99, histogram, slow request count |
| Histogram shows very few bins | Bucket width too large or sparse data | Try suitable bins, note sample count |
| Histogram has too many fragmented bars | Bucket width too small, few observations per bin | Increase width or group buckets intentionally |
| 24-hour Histogram does not show when failure began | Time order was discarded | Use Time series or Heatmap |
| Histogram of p95 labeled “all requests distribution” | Each sample is per-minute p95, not a request | Return to raw observations/histogram buckets |
| Classic histogram `le=1` treated as 1 standalone bucket | `le` buckets are **cumulative** counters | Take difference of consecutive buckets for interval counts |
| Summing all classic buckets for total requests | Double-counting due to cumulative buckets | Use **`+Inf`** bucket or **`_count`** for the right scope |
| Heatmap looks darker over longer time ranges | Time bin width/normalization changed | Check counts/rates, color scale, and resolution |
| SQL bucket count fed into Histogram produces wrong output | Histogram counts the count values again | Use Bar chart or appropriate histogram bin structure |
| Slow request proportion jumps unexpectedly | Mixing two periods/routes with different sample sizes | Filter same cohort, check observation count and time |
| p95 query loses data | Missing histogram buckets, short window, wrong metric | Check raw buckets, traffic, scrapes, Query inspector |
| Prometheus p95 differs from log-derived p95 | Different samples, sampling, window, unit, or instrumentation | Check request cohort, event completeness, and labels |
| Cannot find slow traces | Trace sampling or retention, not necessarily zero errors | Check sampling and other signals |
| Status history mistaken for histogram | One shows state over time, the other values/counts | Choose visualization based on the question |
| Comparing two histograms with same count but different traffic | Not normalized by sample size | View counts and percentages side by side |
| Histogram hides extreme values | Clipped axis, missing overflow bucket, or filtered query | Inspect full range and outliers |
| Using histogram from ERROR-only logs | Dataset only contains errors, not general requests | Document cohort, log filtering, and sampling |
| Changing time range changes the histogram | Observation set and traffic changed | Compare equal windows; verify query filters |

## 18. Operational Scenario: Checkout p95 Increases After Deploy

Suppose the ops team observes p95 increasing from 300 ms to 900 ms around **14:05**, right after a deployment. We need to clarify: “are all requests slower, or only a small very slow group?”.

### 18.1. Step 1 — Time Series to Pinpoint Timing

Use a Time series panel with:

- **Request rate** to check whether traffic changed.
- **p50/p95/p99 latency** when the backend has suitable metrics.
- **HTTP 5xx requests/s** or error ratio.
- Deployment annotation to mark 14:05.

This step answers **when** summary metrics changed; do not conclude distribution shape yet.

### 18.2. Step 2 — Histogram to Compare Before/After

Select two periods of **equal duration**, e.g., **13:55–14:05** and **14:05–14:15**, keeping the same service, region, and bucket definitions.

Ask:

- Did the bucket over 1 s increase in both count and proportion?
- Did a new slow-latency cluster appear?
- Is observation count large enough and free of skewed sampling?
- Do mean, median, and p95 move together or diverge?

### 18.3. Step 3 — Heatmap to Track Distribution Movement

If histogram buckets over time are available, use a Heatmap to determine:

- Did intensity in high buckets start near 14:05 or exist earlier?
- Is the slow group continuous or a brief burst?
- After rollback or dependency fix, when did intensity return to lower buckets?

### 18.4. Step 4 — Evidence-Based Root Cause Investigation

Split by route/region/version (avoiding excessive cardinality), inspect Loki logs in the relevant time range, and open Tempo traces via trace ID/exemplar. Compare slow spans with normal ones, checking database calls, retries, and cache misses.

**Qualified conclusion:** “From 14:05, the proportion of requests over 1 s increased on route checkout/create-order.” This is an observation from the distribution over time. “The deployment slowed down the database” should only be stated once supported by trace, log, configuration, or testing evidence.

## 19. Consolidation Exercises

### Exercise A — Same Mean, Different Distribution

Given request groups A and B from section 3:

1. Compute the mean of both groups.
2. Count requests greater than 500 ms in each group.
3. Choose bins [0, 200), [200, 500), [500, 1200) and build a count table.
4. State why a Stat panel showing only mean is insufficient to judge user experience.
5. Propose one additional suitable panel for the on-call engineer.

**Expected result:** Both means are **300 ms**; A has **0** and B has **2** requests over 500 ms; Histogram highlights B's fast group and slow tail.

### Exercise B — Same Histogram, Different Timeline

Given scenarios X and Y from section 4:

1. Why are the full 10-minute histograms identical?
2. How does each scenario appear on a Time series?
3. To track how many requests exceeded 500 ms each minute, what **time window** grouping must be added?
4. Why is Heatmap suitable when there are many time bins and latency bins?

**Hint:** Histogram drops the time axis; to see changes, keep time bins and corresponding counts.

### Exercise C — Cumulative Classic Histogram

In a 5-minute window, suppose **`increase(_bucket[5m])`** results by threshold are:

| le | Cumulative in window (estimated) |
|---|---:|
| 0.1 | 50 |
| 0.3 | 140 |
| 1 | 180 |
| +Inf | 200 |

Calculate:

1. Observations in (0.1, 0.3].
2. Observations in (0.3, 1].
3. Observations over 1 s.
4. Proportion over 1 s.
5. Why is **50 + 140 + 180 + 200** not the total request count?

**Answers:** (1) **90**; (2) **40**; (3) **20**; (4) **20/200 = 10%**; (5) cumulative buckets are double-counted. Integer numbers are illustrative; in practice `increase` can return non-integers.

### Exercise D — Visualization Decisions

Select the best-fitting visualization:

1. Distribution of request payload sizes over one hour.
2. When p95 started increasing after a deploy.
3. How latency distribution from 0–2 s changed every 5 minutes.
4. Which instance transitioned **Healthy → Down → Healthy** over time.
5. Display only checkout's current p95.

**Suggested answers:** (1) Histogram; (2) Time series; (3) Heatmap; (4) State timeline/Status history; (5) Stat. Selection also depends on the environment's actual data schema.

## 20. Self-Check Questions

**Question 1.** Time series of mean latency for two services are both 300 ms. Can we conclude both services deliver equivalent user experience?

**Question 2.** Why can't a full-hour aggregated Histogram prove that the slow request group started after the 14:05 deploy?

**Question 3.** In a classic Prometheus histogram, does bucket **`le="1"`** include observations that fall in **`le="0.3"`**?

**Question 4.** A Histogram panel receives 120 p95 points (one per minute). Does it describe the latency distribution of all requests over 2 hours?

**Question 5.** When comparing two Histograms, why check **sample count, bucket width, time range, and normalization**?

**Question 6.** To see in which time interval requests over 1 s increased, should you choose Histogram, Time series, or Heatmap?

**Question 7.** A slow trace is found in Tempo. Can we state what percentage of all service requests are equally slow?

**Question 8.** Why is a **Down** state in State timeline not equivalent to a high-latency bin in a Histogram?

### Suggested Answers

1. **No.** Mean does not fully describe spread, clusters, or slow tails.
2. Because a histogram aggregates the entire period and discards event ordering; time bins must be preserved.
3. **Yes.** Classic histogram buckets accumulate up to threshold **`le`**.
4. **No.** That is the distribution of **120 p95 values**, not individual requests.
5. Because those factors govern observation count, scale, and comparability of bin heights.
6. **Heatmap** if time-bucketed data is available; a Time series of slow request rate/proportion is also useful. A standalone Histogram does not preserve the time axis.
7. **No.** Traces may be sampled; one individual trace does not represent all traffic.
8. State timeline displays **discrete states over time**; histogram displays **frequency of numeric value intervals**.

## 21. Pre-Handoff Panel Checklist

- [ ] I identified whether the primary question is **“when?”** or **“what is the distribution?”**.
- [ ] I distinguished **raw observed values** from **mean/p95 over time**.
- [ ] I used Time series for trends, Histogram for distributions, and Heatmap for distributions over time when supported by the data.
- [ ] I labeled **X/Y axes**, **units**, and the **unit of observation**.
- [ ] I understand **bins** and bucket boundaries, especially when bins have unequal widths.
- [ ] I did not sum cumulative **`le`** buckets as independent counts.
- [ ] I used proper **`rate/increase`** queries on counters and verified the histogram type.
- [ ] I did not treat a **`p95`** sequence as a raw latency distribution.
- [ ] I checked **time range, query step, sample count, traffic, and sampling**.
- [ ] I preserved appropriate **env, service, region/route** labels when grouping.
- [ ] I did not compare counts across two different time ranges/traffic levels without normalizing and explaining.
- [ ] I checked **Inspect Data / Query inspector** to verify visualization inputs.
- [ ] I distinguished Logs/Tempo samples from the full request population.
- [ ] I linked to Explore, logs/traces to investigate incident mechanisms rather than inferring causality from chart shape alone.
- [ ] I did not confuse **State timeline** with Histogram when visualizing status.
- [ ] I clicked **Apply**, **Save dashboard**, and reopened it to verify panel titles, units, and queries.

## 22. Key Takeaways

**Time series** shows **how an aggregated or measured value fluctuates over time**. **Histogram** shows **which intervals values fall into, and with what frequency**. **Distribution-over-time Heatmap** shows **how value groups appear and shift across periods**. None of the three completely replaces the other two.

When designing Grafana panels, what matters most is not the visualization name but the **input data type**: individual request latencies, bucket counts, or pre-aggregated means/p95s. Choose the right question, the right observation unit, and the right calculations across Prometheus/Loki/SQL; use Tempo to inspect specific traces with awareness of sampling. That way the dashboard both detects **when anomalies happen** and faithfully represents **distribution shape and impact**, instead of hiding tail latency beneath a single average.
