# Distinguishing Aggregation Across Series, Over Time, and Combining Both

On a Prometheus/Grafana dashboard, you want to answer three seemingly similar questions: **"How many tasks are currently running across pods?"**, **"Over the last 15 minutes, how many tasks did each pod average?"**, and **"Over the last 15 minutes, what was the peak total running tasks across the whole service?"**. Using the same <code>sum</code> function for all three can produce wrong results even if PromQL reports no errors.

PromQL has **two independent aggregation axes**:

- **Across series (across labels)**: *aggregation operators* such as <code>sum by (...)</code>, <code>avg by (...)</code>, and <code>max without (...)</code> combine **multiple elements of an instant vector at the same evaluation timestamp**.
- **Over time (within each series)**: functions such as <code>avg_over_time(metric[15m])</code>, <code>max_over_time(...)</code>, and <code>sum_over_time(...)</code> combine **multiple historical samples inside a range vector for each individual series**.
- **Combining both**: nest the two operations in the order dictated by the question. For Counters, typically use **<code>rate(counter[5m])</code> first, then <code>sum by (...)</code>**. For Gauges, **aggregating across space first and then over time** can require a **subquery**.

In the **Aggregations** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson connects PromQL data types, scraping, labels, TSDB, histograms, recording/alerting rules, and Grafana. The goal is designing **statistically sound** calculations, not merely producing attractive charts.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Tell whether an expression aggregates **across series** or **over time**, based on the operator type and input type.
2. Hand-calculate <code>sum by(service)</code>, <code>avg_over_time(metric[3m])</code>, and combined expressions from a sample data table.
3. Distinguish **each instance's average**, **the time average of instance sums**, and **total observed requests in a window**.
4. Choose the right ordering with <code>rate</code>, <code>increase</code>, <code>sum</code>, <code>avg</code>, <code>max</code>, and histogram functions.
5. Understand why <code>sum_over_time(counter[1h])</code> is not "events in one hour", and <code>sum_over_time(gauge[1h])</code> is not an exact integral.
6. Write subqueries to compute the peak/mean of a **service total evaluated across multiple timestamps**.
7. Assess the impact of missing scrapes, staleness, collapsed labels, and performance at high series counts.
8. Apply these patterns in Grafana dashboards, recording rules, alerting rules, and self-verified PromQL labs.

## 2. Visualizing Both Axes on the Same Sample Table

Suppose we have a Gauge metric <code>checkout_fulfillment_active</code>—active fulfillment tasks—and two pods of a service. The three columns are sample timestamps, and the rows are series distinguished by the <code>instance</code> label.

| Series | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| <code>{service="checkout",instance="pod-a"}</code> | 2 | 4 | 6 |
| <code>{service="checkout",instance="pod-b"}</code> | 8 | 6 | 4 |
| **Sum across pods at each timestamp** | **10** | **10** | **10** |

Two calculation directions:

~~~mermaid
flowchart TB
    D["Sample table: multiple pods × multiple timestamps"] --> X["ACROSS SERIES at t<br/>sum by(service)(gauge)<br/>combines pod-a + pod-b"]
    D --> Y["OVER TIME at t<br/>avg_over_time(gauge[3m])<br/>combines each pod's samples"]
    X --> XR["Example: service total is 10 at 12:02"]
    Y --> YR["Example: pod-a mean is 4,<br/>pod-b mean is 6"]
    X --> Z["Subquery: build history of<br/>service total every 1m"]
    Z --> ZR["avg_over_time / max_over_time<br/>on service total history"]
    Y --> S["sum by(service)<br/>sum per-pod averages"]
~~~

**Aggregation across series** moves down *columns*: at 12:02 it computes <code>6 + 4 = 10</code>. **Aggregation over time** moves across *rows*: pod-a averages <code>(2 + 4 + 6)/3 = 4</code>, and pod-b averages <code>(8 + 6 + 4)/3 = 6</code>.

Because all samples in this example are complete, evenly spaced, and both pods exist at every timestamp, summing the two per-pod means yields <code>4 + 6 = 10</code>, matching the mean of the per-timestamp sums <code>(10 + 10 + 10)/3 = 10</code>. **This equality is conditional**, not a PromQL guarantee for arbitrary series.

## 3. Data Types Explain Why Syntax Differs

PromQL has **instant vectors**, **range vectors**, scalars, and strings. The first two are central here.

| Expression | Primary input | Result type at one evaluation timestamp | Aggregates along which axis? |
|---|---|---|---|
| <code>checkout_fulfillment_active</code> | Instant selector | Instant vector | Unaggregated |
| <code>sum by(service)(checkout_fulfillment_active)</code> | Instant vector | Instant vector | Multiple series at **the same t** |
| <code>checkout_fulfillment_active[3m]</code> | Range selector | Range vector | Unaggregated; selects raw samples in window |
| <code>avg_over_time(checkout_fulfillment_active[3m])</code> | Range vector | Instant vector | Multiple samples over time, **per series** |
| <code>sum by(service)(avg_over_time(checkout_fulfillment_active[3m]))</code> | <code>avg_over_time</code> output is an instant vector | Instant vector | Time first, series second |
| <code>avg_over_time((sum by(service)(checkout_fulfillment_active))[3m:1m])</code> | Subquery builds a range vector of sums | Instant vector | Series first, time second |

Common mistake:

~~~promql
# INVALID: sum() aggregation operator does not accept a range vector.
sum(checkout_fulfillment_active[3m])

# VALID: sum_over_time() accepts a range vector and processes per series.
sum_over_time(checkout_fulfillment_active[3m])

# VALID: sum() accepts an instant vector and processes across series.
sum by (service) (checkout_fulfillment_active)
~~~

**Two functions both containing "sum" take different input types and operate on different axes.** You cannot swap <code>sum</code> for <code>sum_over_time</code> while keeping the same question.

## 4. Aggregation Across Series: <code>sum</code>, <code>avg</code>, <code>count</code>, and Labels

At timestamp <code>t</code>, the selector:

~~~promql
checkout_fulfillment_active{service="checkout"}
~~~

yields an instant vector of pods with valid current data at <code>t</code>. You can aggregate:

~~~promql
# Total in-flight tasks across the whole service at t.
sum by (service, environment) (
  checkout_fulfillment_active{service="checkout"}
)

# Mean value per observed pod at t.
avg by (service, environment) (
  checkout_fulfillment_active{service="checkout"}
)

# Number of series/pods present in the selection at t.
count by (service, environment) (
  checkout_fulfillment_active{service="checkout"}
)

# Highest in-flight pod count in the service at t, dropping instance label.
max by (service, environment) (
  checkout_fulfillment_active{service="checkout"}
)
~~~

On the sample data at 12:02, for one service and environment:

| Aggregation | Formula | Value |
|---|---|---:|
| <code>sum</code> | 6 + 4 | 10 |
| <code>avg</code> | (6 + 4) / 2 | 5 |
| <code>count</code> | Two instant vector elements | 2 |
| <code>min</code> | min(6, 4) | 4 |
| <code>max</code> | max(6, 4) | 6 |

<code>by (service, environment)</code> sets **the retained labels and grouping key**. Writing only <code>by(service)</code> can merge <code>prod</code> and <code>staging</code> if selectors are not filtered carefully. Writing <code>without(instance)</code> leaves any other labels such as <code>pod</code>, <code>region</code>, or <code>method</code> to keep splitting groups.

### Output Label Sets Matter as Much as Values

~~~promql
sum by (service) (
  checkout_fulfillment_active{environment="prod"}
)
~~~

This selector filtered to production, yet **the <code>environment</code> label disappears from the output** because <code>by</code> lists only <code>service</code>. For alerting rules routed by environment or owner team, keep those labels deliberately.

**Distinguish <code>count</code> from <code>sum</code>:** on <code>up</code>, <code>count by(job)(up)</code> counts present <code>up</code> series (including value 0), whereas <code>sum by(job)(up)</code> adds successful scrapes at **evaluation time**. Neither knows the **expected** replica count if a target disappears from discovery.

## 5. Aggregation Over Time: <code>_over_time</code> Operates per Series

Common functions:

| Function | Meaning over window | Result |
|---|---|---|
| <code>avg_over_time(v[15m])</code> | Mean of **samples** in 15m | One value per series with data |
| <code>sum_over_time(v[15m])</code> | Sum of **sample values** in 15m | One value per series |
| <code>min_over_time(v[15m])</code> | Minimum value in window | One value per series |
| <code>max_over_time(v[15m])</code> | Maximum value in window | One value per series |
| <code>count_over_time(v[15m])</code> | Count of **samples in window**, not events | One value per series |
| <code>last_over_time(v[15m])</code> | Latest sample in window | One value per series |
| <code>present_over_time(v[15m])</code> | 1 if at least one sample exists | One value per series with data |
| <code>quantile_over_time(0.95, v[15m])</code> | 95th percentile **among samples of the same series** | One value per series (float samples) |

With the Section 2 table, if the window at 12:02 captures all three samples:

~~~promql
avg_over_time(checkout_fulfillment_active{service="checkout"}[3m])
~~~

produces the illustrative output:

~~~text
{service="checkout",instance="pod-a"} 4
{service="checkout",instance="pod-b"} 6
~~~

**The function has not added the two pods together.** It reads each series's own samples and returns an instant vector preserving the labels that distinguish each series (including <code>instance</code>).

Other examples:

~~~promql
# Peak in-flight tasks for EACH pod over 15 minutes.
max_over_time(checkout_fulfillment_active{service="checkout"}[15m])

# Mean RSS for EACH process across samples in 15 minutes.
avg_over_time(process_resident_memory_bytes{job="api"}[15m])

# Count of Gauge samples observed from EACH process in 15 minutes.
count_over_time(process_resident_memory_bytes{job="api"}[15m])
~~~

<code>max_over_time</code> in the first expression does **not** tell you when **total service workload** peaked. It tells you only **each pod's individual peak**.

## 6. The Time Axis Is Formed by a Range Vector Selector

At evaluation timestamp <code>t</code>, the syntax:

~~~promql
checkout_fulfillment_active{service="checkout"}[15m]
~~~

selects raw samples of each series over the 15-minute window ending at <code>t</code>. In modern Prometheus 3.x, the left boundary of a range selector is **open** and the right boundary is **closed**, i.e., <code>(t-15m, t]</code>.

Three "clocks" to keep separate:

| Clock | Setting | Meaning |
|---|---|---|
| Collection | <code>scrape_interval: 15s</code> | Target intended to be scraped every 15 seconds |
| Inner window | <code>[15m]</code> in PromQL | Each evaluation reads the last 15 minutes of samples |
| Graphing | API <code>query_range</code> with <code>step=1m</code> | Evaluates the **entire expression** every minute across the dashboard range |

A 24-hour range query of <code>avg_over_time(metric[15m])</code> draws a **15-minute rolling average over 24 hours**. It is **not** a single average across all 24 hours, and <code>step=1m</code> does not resize <code>[15m]</code>.

Choosing a window too short relative to scrape interval/missing samples creates gaps or noisy swings; choosing one too long hides spikes. Pick it based on SLOs, reaction speed, and TSDB cost—not just to "fill the screen".

## 7. <code>sum_over_time</code> Is Neither Counter Increase Nor an Integral

This is the single biggest mistake when learning time-based aggregation.

### 7.1. On a Counter

Suppose a cumulative Counter is scraped three times:

~~~text
12:00  http_requests_total = 100
12:01  http_requests_total = 120
12:02  http_requests_total = 140
~~~

If all three samples fall inside the window:

~~~promql
sum_over_time(http_requests_total[3m])
~~~

returns the sum of **Counter snapshots**: <code>100 + 120 + 140 = 360</code> (for exactly those three samples). **360 is not the number of new requests served in three minutes.**

To get Counter growth over a window:

~~~promql
# Estimated increase, handling resets and extrapolation.
increase(http_requests_total[3m])

# Average growth rate per second.
rate(http_requests_total[3m])
~~~

<code>increase()</code> calculates Counter growth with reset compensation and boundary extrapolation; it **does not necessarily equal <code>140-100</code>** on live scrape data. <code>rate()</code> gives per-second rate; <code>increase()</code> is semantically equivalent to <code>rate()</code> multiplied by window seconds. In recording rules, prefer storing per-second <code>rate</code>.

### 7.2. On a Gauge

For a Gauge <code>queue_depth</code> with samples <code>2, 4, 6</code>:

~~~promql
sum_over_time(queue_depth[3m])
~~~

returns <code>12</code> (for those three samples). That is the **sum of three queue-length observations**, not "12 jobs passed through the queue" and not an integral in <code>job·seconds</code>.

Scraping every 15s instead of every 60s inflates <code>sum_over_time</code> on the exact same steady Gauge solely because **more samples exist**. If the question is "average queue depth in the window", use:

~~~promql
avg_over_time(queue_depth[3m])
~~~

If the question is "jobs processed", use a jobs-processed Counter (and <code>increase</code>), **not** <code>sum_over_time</code> on queue depth.

### 7.3. Weighted by Sample Count, Not by Time Between Samples

Traditional <code>_over_time</code> functions give **every sample equal weight**, even if sample spacing is uneven. For example, at 12:00, 12:01, and 12:09 a Gauge reads 2, 4, and 100:

~~~text
avg_over_time across 3 samples = (2 + 4 + 100) / 3 ≈ 35.33
~~~

This is a **sample mean**, not necessarily a duration-weighted mean if 100 occurred only near the end of the window. Missed scrapes or jitter can skew interpretation. If you need a true integral or time-weighted average, select appropriate methods and statistical assumptions; **never** treat <code>sum_over_time</code> as an integral.

## 8. Combination Pattern A: Aggregate **Over Time First**, Then Across Series

Question: **"Over the last 15 minutes, what was each pod's average running tasks, and what is the sum of those averages by service?"**

~~~promql
sum by (service, environment) (
  avg_over_time(checkout_fulfillment_active{
    environment="prod"
  }[15m])
)
~~~

Sequence:

1. Range selector fetches samples of **each pod** over 15 minutes.
2. <code>avg_over_time</code> computes **one average per pod**.
3. <code>sum by(service,environment)</code> sums the pod averages in each group.
4. Output is **an instant vector** by service and environment at evaluation time.

On our complete three-timestamp table:

~~~text
Pod-a: avg(2, 4, 6) = 4
Pod-b: avg(8, 6, 4) = 6
sum by(service)     = 10
~~~

This is a valid query when you truly want the **sum of per-pod averages**. However, if pods enter/leave the service asynchronously, have unequal sample counts, or go stale, summing per-pod averages need not equal **the time average of the service total**.

### An Example with Additive Units and Data

~~~promql
# Sum of 15-minute average RSS (bytes) across processes per service.
sum by (service) (
  avg_over_time(process_resident_memory_bytes{
    environment="prod"
  }[15m])
)
~~~

This is the **sum of per-process RSS averages**, not a live RSS snapshot, and does not necessarily equal unique physical RAM if processes share memory pages or replicas churn.

Never mechanically apply the same formula to **ratios** (such as error ratio or CPU utilization %); summing per-pod ratio averages does not yield the service-wide ratio.

## 9. Combination Pattern B: Aggregate **Across Series First**, Then Over Time

A different question: **"Over the last 15 minutes, what was the average of the service-wide total tasks evaluated every minute?"**

At one evaluation timestamp, the expression:

~~~promql
sum by (service, environment) (
  checkout_fulfillment_active{environment="prod"}
)
~~~

returns an instant vector: each element is the **service total at that exact instant**. Since <code>avg_over_time</code> expects a **range vector**, you cannot write:

~~~promql
# INVALID: [15m] range selector cannot attach directly to sum(...).
avg_over_time(
  sum by (service) (checkout_fulfillment_active)[15m]
)
~~~

Use a **subquery**:

~~~promql
avg_over_time(
  (
    sum by (service, environment) (
      checkout_fulfillment_active{environment="prod"}
    )
  )[15m:1m]
)
~~~

Meaning:

1. Inside, at sub-timestamps spaced **1 minute** apart, sum the service's series.
2. Subquery <code>[15m:1m]</code> collects those **service total** results into a range vector.
3. <code>avg_over_time</code> averages those totals over 15 minutes.
4. Output is an instant vector with one value per <code>{service,environment}</code> (when data exists).

On the complete sample table, each minute's total is 10, 10, 10, so the average is 10. Still, Pattern B computes the **average of service totals across subquery steps**, not "sum of individual pod averages".

### Computing the Peak of the Whole Service Total

~~~promql
max_over_time(
  (
    sum by (service, environment) (
      checkout_fulfillment_active{environment="prod"}
    )
  )[30m:1m]
)
~~~

This is the proper form when you want the **peak of total service in-flight tasks** across observed timestamps over half an hour. It is the peak across the **subquery's evaluation timestamps**, not guaranteed to catch micro-spikes lasting just a couple seconds between scrapes.

## 10. Same Metric, Yet **Operation Order Is Not Always Commutative**

Compare these two expressions:

~~~promql
# A. Find EACH pod's peak over 30m, then sum those peaks.
sum by (service) (
  max_over_time(checkout_fulfillment_active[30m])
)
~~~

~~~promql
# B. At each minute sum the pods, then find the peak of the sum over time.
max_over_time(
  (
    sum by (service) (checkout_fulfillment_active)
  )[30m:1m]
)
~~~

On the initial 3-step table:

| Component | Values | Result |
|---|---|---:|
| Pod-a | 2, 4, 6 | max = 6 |
| Pod-b | 8, 6, 4 | max = 8 |
| **A: sum of pod peaks** | 6 + 8 | **14** |
| Service total at each step | 10, 10, 10 | max = 10 |
| **B: peak of service total** | max(10, 10, 10) | **10** |

**Both 14 and 10 are arithmetically valid**, yet they answer completely different questions:

- **A = 14:** sum of each pod's individual peak, even though those peaks happened at **two different times**.
- **B = 10:** peak of **concurrently executing total workload** at the sampled timestamps.

If the goal is sizing **simultaneous** capacity, Pattern B matches the goal. Pattern A is a **conservative upper bound** on non-negative datasets with identical timestamps and groups, not the service's actual concurrent peak.

### What About <code>avg</code>?

Summing and sample-averaging commute only when data is **complete, synchronized, evenly weighted, and equal in sample count**. When pods appear/disappear, labels change, scrapes drop, or inner/outer resolutions differ, the two expressions diverge. State the question clearly first rather than relying on algebraic shortcuts that ignore series presence.

## 11. Missing Samples and Staleness Make Combining Axes Trickier

Suppose across three timestamps we have:

| Timestamp | Pod-a | Pod-b | Sum of present pods |
|---|---:|---:|---:|
| 12:00 | 2 | 8 | 10 |
| 12:01 | 4 | *(absent)* | 4 |
| 12:02 | 6 | 4 | 10 |

This is a **conceptual table of elements present at each evaluation timestamp**, assuming Pod-b was marked stale/absent at 12:01—**not just a single missed HTTP scrape**. If only one scrape was missed, an instant selector may still read the previous sample via lookback and produce a different result.

Following the table directly:

~~~text
Service total at each step: 10, 4, 10
Average of totals: (10 + 4 + 10) / 3 = 8

Pod-a average across 3 samples: (2+4+6)/3 = 4
Pod-b average across 2 samples: (8+4)/2 = 6
Sum of separate averages: 4 + 6 = 10
~~~

Takeaway: **the gap between 8 and 10 comes from the observation set**, not a Prometheus bug. `_over_time` functions average over each series's surviving samples; subqueries evaluate over the **series present at each step**.

In real deployments, check:

- Was Pod B **dropped from discovery**, or is the target still tracked with <code>up=0</code>?
- Does the instant selector pull an older sample via lookback?
- Does a pod restart keep the same <code>instance</code> label or spawn a new series?
- Does the subquery's 1-minute resolution align with scrape sample timestamps?
- Do all pods carry consistent <code>service</code>, <code>environment</code>, and <code>region</code> labels?

Never blindly fill absent series with **0**: genuine zero workload and missing data are two distinct states. When no series exist, aggregations return an **empty vector**, not a zero-valued sample.

## 12. Counter Questions: A Case That Requires Time Processing **First**

Suppose pods expose a Counter:

~~~text
http_requests_total{service="checkout",instance="pod-a"}
http_requests_total{service="checkout",instance="pod-b"}
~~~

Question: "Roughly how many requests/second is the entire service handling, averaged over a 5-minute window?"

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    service="checkout",environment="prod"
  }[5m])
)
~~~

**Correct sequence:**

1. <code>[5m]</code> reads raw samples **per individual Counter series**.
2. <code>rate(...)</code> computes increments/sec and detects Counter resets **per instance**.
3. <code>sum by</code> sums the rates of instances sharing service/environment.

Forms to avoid:

~~~promql
# SYNTAX ERROR on range selector:
rate(sum by(service) (http_requests_total)[5m])

# Subquery syntax expresses "rate of summed Counter",
# yet is SEMANTICALLY WRONG when one pod's reset is masked by another:
rate(
  (sum by (service) (http_requests_total))[5m:1m]
)
~~~

Pod-a's Counter may climb while Pod-b restarts and resets to 0; summing Counters first destroys **per-pod** reset information. Prometheus cannot reconstruct per-series resets from an already-summed series. **For Counters, <code>rate/increase</code> must always precede cross-series aggregation.**

### Request Growth in a Window Instead of Rate

~~~promql
# Estimated increase over 5 minutes, service-wide.
sum by (service, environment) (
  increase(http_requests_total{environment="prod"}[5m])
)
~~~

<code>increase(v[5m])</code> is semantically equivalent to <code>rate(v[5m]) × 300</code> for the same series and window, including edge extrapolation and reset compensation. Units are **requests per 5 minutes**, not requests/second. For financial/transaction reconciliation requiring exact counts, scraped metrics remain estimates; use a ledger or event store with exact semantics.

## 13. **Time First**, **Series Second**, Then **Time Again**

Combine three layers when asking: "What was the peak 5-minute-averaged service throughput over the past hour?"

~~~promql
max_over_time(
  (
    sum by (service, environment) (
      rate(http_requests_total{
        service="checkout",
        environment="prod"
      }[5m])
    )
  )[1h:1m]
)
~~~

Three clear layers:

1. **Time / Counter:** <code>rate(counter[5m])</code> computes per-series rates with reset handling.
2. **Across series:** <code>sum by(service,environment)</code> sums rates into service throughput **at each subquery evaluation timestamp**.
3. **Over time:** subquery <code>[1h:1m]</code> samples service throughput every minute; <code>max_over_time</code> finds the highest value.

The result is in **requests/second**, representing the peak of the **5-minute smoothed rate curve** observed over one hour—not the highest raw single-minute or single-second burst.

### Do Not Misuse <code>sum_over_time</code> on Rates to Compute Total Requests

~~~promql
# Syntactically valid, yet sums SAMPLED rates at subquery timestamps
# rather than directly giving total requests:
sum_over_time(
  (sum by (service) (rate(http_requests_total[5m])))[1h:1m]
)
~~~

Rates have units of requests/second; summing them without multiplying by step durations **does not** yield requests. Missing samples and overlapping sliding windows distort it further. To estimate total Counter growth over one hour, use:

~~~promql
sum by (service) (
  increase(http_requests_total[1h])
)
~~~

This reads each series's raw Counter across the one-hour window and resolves resets before summing. When Counters are missing for long stretches or series churn heavily, still bear time-series extrapolation limits in mind.

## 14. Do Not Average Averages When Observation Counts Differ

Suppose two pods serve requests:

| Pod | Requests in window | Total duration | Mean duration |
|---|---:|---:|---:|
| pod-a | 100 | 10s | 0.10s |
| pod-b | 10 | 5s | 0.50s |

Computing:

~~~text
(0.10 + 0.50) / 2 = 0.30 seconds
~~~

weights both pods equally. Yet "mean latency across **all requests**" requires weighting by **request count**:

~~~text
(10 + 5) / (100 + 10) = 15 / 110 ≈ 0.13636 seconds
~~~

Correct PromQL for classic histograms/summaries with cumulative <code>_sum</code> and <code>_count</code> and non-negative durations:

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_sum{
    environment="prod"
  }[5m])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)
~~~

Do not use:

~~~promql
# Avoid: mean of pod means (equal weight per pod).
avg by (service) (
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
~~~

Both match only when every pod handles identical observation counts (or coincidental cases). The same holds for error ratios: **aggregate numerator and denominator to the same label set before dividing**, never taking <code>avg</code> of per-pod ratios as the service's traffic error ratio.

## 15. Histograms: Aggregating **Observation Time** and **Multiple Instances** Together

A classic HTTP duration histogram emits cumulative series:

~~~text
http_request_duration_seconds_bucket{le="0.1",instance="pod-a",...}
http_request_duration_seconds_bucket{le="0.5",instance="pod-a",...}
http_request_duration_seconds_bucket{le="+Inf",instance="pod-a",...}
http_request_duration_seconds_count{instance="pod-a",...}
http_request_duration_seconds_sum{instance="pod-a",...}
~~~

To compute **service-wide p95 across requests observed in a 5-minute window**:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Breakdown:

- <code>rate(bucket[5m])</code>: converts Counter buckets into observations/sec per bucket and per instance, handling resets.
- <code>sum by(service,environment,le)</code>: sums bucket rates sharing the **same <code>le</code> boundary**, dropping <code>instance</code> to pool the service.
- <code>histogram_quantile(0.95,...)</code>: estimates p95 from the service's pooled bucket distribution.

**Keep <code>le</code> for classic histograms.** Writing <code>sum by(service)</code> on <code>_bucket</code> destroys bucket boundaries, leaving no data to compute quantiles properly.

### One-Hour p95 Differs from "Average of Five-Minute p95s"

When you need p95 across **all requests in 1 hour**, use a one-hour histogram Counter window (subject to requirements and retention):

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    increase(http_request_duration_seconds_bucket{
      environment="prod"
    }[1h])
  )
)
~~~

Unlike:

~~~promql
# Time average of 5-minute p95 points,
# NOT the p95 of all requests in 1 hour:
avg_over_time(
  (
    histogram_quantile(
      0.95,
      sum by (service, environment, le) (
        rate(http_request_duration_seconds_bucket{
          environment="prod"
        }[5m])
      )
    )
  )[1h:1m]
)
~~~

Quantiles **do not aggregate** by averaging p95 values, even when all pods belong to the same service. Bucket/count/sum components are additive prior to quantile calculation; once p95 is computed, the underlying distribution cannot be recovered.

### Native Histograms

If the exporter emits native histogram Counter <code>http_request_duration_seconds</code>:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Native histograms store buckets inside the sample itself, **requiring no <code>le</code> label**. Never run native queries on a metric that emits only classic histogram samples. Mixing float and histogram samples or encountering incompatible bucket schemas can drop elements with warnings/annotations; verify live results and versions.

## 16. Cross-Series <code>quantile</code> vs. <code>quantile_over_time</code>

Two similarly named features inspect completely different distributions:

~~~promql
# 95th percentile ACROSS PODS observed at timestamp t.
quantile by (service) (
  0.95,
  checkout_fulfillment_active{environment="prod"}
)

# 95th percentile ACROSS TIME SAMPLES of EACH POD.
quantile_over_time(
  0.95,
  checkout_fulfillment_active{environment="prod"}[1h]
)
~~~

The first returns a quantile across **simultaneous pod values** in a service; the second returns a quantile across **one pod's samples over an hour**. To get a quantile of the **service total over an hour**, use a subquery:

~~~promql
quantile_over_time(
  0.95,
  (sum by (service) (checkout_fulfillment_active))[1h:1m]
)
~~~

All three compute quantiles **of Gauge samples/aggregates**, **not** HTTP request latency p95. Request latency p95 requires histograms or true latency distributions; never run <code>quantile_over_time</code> on an "average duration" Gauge and label it request p95.

## 17. <code>count_over_time</code> Counts Samples, Not Targets or Events

Suppose a self-scrape target logs <code>up</code> every 15 seconds:

~~~promql
# Observed up samples in 10 minutes for EACH target.
count_over_time(up{job="prometheus"}[10m])

# Targets with an up series right now, by job.
count by (job) (up)

# Targets with up=1 right now, by job.
sum by (job) (up)
~~~

Three operations, three questions:

| Operation | Axis | Meaning |
|---|---|---|
| <code>count_over_time(up[10m])</code> | Time | How many **samples** each target recorded in the window |
| <code>count by(job)(up)</code> | Across series | How many **target series are present** at t |
| <code>sum by(job)(up)</code> | Across series | Sum of <code>up</code> values at t, normally successful scrape targets |

To estimate the fraction of **successful scrapes among observed samples** per target:

~~~promql
avg_over_time(up{job="prometheus"}[10m])
~~~

This is the ratio across **observed `up` samples**, not user-facing uptime, and does not detect targets **removed from discovery**. Once a target leaves discovery, <code>up</code> loses its series; those gaps do not turn into 0 automatically.

Never treat <code>sum_over_time(up[10m])</code> as total **scheduled** scrapes: it sums only <code>up</code> values that **actually produced samples** in the window. Unscraped slots without series never enter the denominator.

## 18. Grafana: Same Dashboard Range, Very Different Aggregations

Consider a Grafana "Last 24 hours" dashboard for service <code>checkout</code>.

### Panel A — Active Tasks at Each Timestamp

~~~promql
sum by (service, environment) (
  checkout_fulfillment_active{
    service="checkout",
    environment="prod"
  }
)
~~~

Grafana uses a range query to **evaluate this expression repeatedly** over 24 hours. Each point is the **sum of pods at that timestamp**; no <code>_over_time</code> function appears in the expression.

### Panel B — 15-Minute Rolling Mean per Pod, Then Summed

~~~promql
sum by (service, environment) (
  avg_over_time(checkout_fulfillment_active{
    service="checkout",
    environment="prod"
  }[15m])
)
~~~

Each point on Panel B is the sum of **per-pod 15-minute averages** preceding that timestamp. If pods start or stop mid-window, this may differ from the true mean of the service total.

### Panel C — Peak Service Total Over the Past Hour

~~~promql
max_over_time(
  (
    sum by (service, environment) (
      checkout_fulfillment_active{
        service="checkout",
        environment="prod"
      }
    )
  )[1h:1m]
)
~~~

Each point is the peak service total **over the 1 hour preceding that timestamp**. The <code>[1h:1m]</code> window slides forward as `query_range` advances steps.

**Never equate** the "Last 24 hours" time picker with <code>[24h]</code> inside an expression. The dashboard range controls *how far back to plot*, whereas range selectors and subqueries control *how far back each point looks*.

### Grafana Variables

~~~promql
sum by (service, environment) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
~~~

<code>$__rate_interval</code> is a **Grafana Prometheus datasource variable**, replaced by a real duration inside Grafana rather than valid standalone PromQL in the expression browser. Similarly, <code>$__range</code> represents the time picker span and belongs only in queries intended to summarize the full range at a single step (such as Stat/instant panels).

## 19. Recording Rules and Calculation Order

Prometheus evaluates recording rules on `evaluation_interval` or `groups[].interval` at **discrete timestamps**. You can precompute a time → series pipeline:

~~~yaml
groups:
  - name: service-throughput
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{
              environment="prod"
            }[5m])
          )
~~~

The rule produces a **rate series already summed by service/environment/region**. Afterward you can query the peak of the recorded series over one hour using:

~~~promql
max_over_time(
  service:http_requests:rate5m{environment="prod"}[1h]
)
~~~

This performs time aggregation on **rate values recorded every 30 seconds**. Never call <code>rate(service:http_requests:rate5m[1h])</code>, because this recorded series behaves like a Gauge rate, **not a cumulative Counter**.

Benefits:

- Dashboards and alerts sharing costly `rate+sum` logic can read the precomputed series.
- Label sets are standardized and evaluation cost shifts onto the rule schedule.

Limitations:

- Rules evaluate **every 30 seconds**, losing visibility into sub-30s fluctuations.
- Labels dropped by <code>sum by</code> (e.g., <code>instance</code>) **cannot be recovered** from the recorded series.
- Rules create **additional series in TSDB**, without removing raw metrics; ingest and storage rise.
- If alerts route by <code>owner_team</code>, retain that label in the rule or use verified metadata enrichment.

## 20. Alerting Rules: Detecting a "Peak" vs. a "Sustained Average"

### Alerting on Concurrent Active Tasks Right Now

~~~yaml
groups:
  - name: checkout-workload
    rules:
      - alert: CheckoutInFlightHighNow
        expr: |
          sum by (service, environment) (
            checkout_fulfillment_active{environment="prod"}
          ) > 100
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High in-flight tasks in {{ $labels.service }}"
~~~

Here:

- <code>sum by</code>: sums Gauge across pods **at each rule evaluation**.
- <code>> 100</code>: **concurrent task** threshold (illustrative, not universal).
- <code>for: 10m</code>: condition must stay true continuously across evaluations; **not** a 10-minute rolling average.

### Alerting on High Average Service In-Flight Tasks Over 15 Minutes

~~~yaml
groups:
  - name: checkout-workload
    rules:
      - alert: CheckoutInFlightAverageHigh
        expr: |
          avg_over_time(
            (
              sum by (service, environment) (
                checkout_fulfillment_active{environment="prod"}
              )
            )[15m:1m]
          ) > 80
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High average in-flight tasks in {{ $labels.service }}"
~~~

The second rule **differs** from the first: it checks the **average of 1-minute subquery service totals** over the last 15 minutes, then waits for <code>for</code>. If a label/service vanishes completely, the expression returns empty rather than 0; monitor missing series and scrape health separately.

### Avoid Semantically Misleading Alerts

Using:

~~~promql
sum by (service) (
  max_over_time(checkout_fulfillment_active[15m])
) > 100
~~~

means **the sum of each pod's separate peak** exceeded 100—**not** that the service total **ever hit 100 concurrently**. It can fire even if 100 tasks never ran at the same time. Use it only when that upper bound is genuinely what you intend to monitor.

## 21. Common Mistakes When Switching Axes

| Symptom or expression | Issue | Fix matching the question |
|---|---|---|
| <code>sum(metric[5m])</code> | Aggregation operator expects instant vector, not range vector | <code>sum(metric)</code> across series, or <code>sum_over_time(metric[5m])</code> over time |
| <code>avg_over_time(sum by(service)(metric)[5m])</code> | Range selector cannot attach directly to aggregation output | Use subquery <code>avg_over_time((sum by(service)(metric))[5m:1m])</code> |
| <code>sum_over_time(requests_total[5m])</code> to count requests | Sums cumulative Counter snapshots | Use <code>increase(requests_total[5m])</code> and `sum by` service |
| <code>sum_over_time(queue_depth[5m])</code> for average backlog | Sums Gauge samples instead of averaging | Use <code>avg_over_time(queue_depth[5m])</code> |
| <code>sum by(service)(max_over_time(queue[30m]))</code> for service peak | Sums individual pod peaks from different times | Use <code>max_over_time((sum by(service)(queue))[30m:1m])</code> |
| <code>avg by(service)(pod_latency_mean)</code> | Equal weight per pod regardless of request volume | Divide total duration rate by request count rate |
| <code>avg_over_time(p95_per_5m[1h])</code> for 1-hour p95 | Mean of quantiles loses true distribution | Aggregate full-hour buckets/counts, then <code>histogram_quantile</code> |
| <code>quantile by(service)</code> instead of request p95 | Quantile **across pods** of a Gauge | Use latency histograms for request distributions |
| <code>count_over_time(up[15m])</code> to count targets | Counts **samples** per target | Use <code>count by(job)(up)</code> at timestamp t |
| <code>rate(sum(Counter)[5m])</code> | Invalid syntax / broken reset semantics | <code>sum(rate(Counter[5m]))</code> |
| Missing <code>owner_team</code> label in alert | <code>by</code> omitted the label | Retain `owner_team` or enrich with verified metadata |
| Adding <code>pod</code> inflates <code>without(instance)</code> output | <code>without</code> keeps unlisted new labels | Use <code>by(service,environment)</code> or update denylist |
| Range query and subquery panel is slow | Too many series × windows × evaluations | Narrow labels, raise step reasonably, consider recording rules |
| <code>avg_over_time</code> skewed by missed scrapes | Equal weight per sample, not time-weighted | Inspect raw samples/staleness; switch method if time-weighting required |

## 22. Four-Layer Diagnostic Runbook

When an aggregation returns unexpected output, walk through in order:

1. **Verify metric source and type:** Gauge, Counter, classic histogram, or native histogram? A syntactically valid query can still violate metric semantics.
2. **Verify raw series:** metric name, <code>service/environment/instance</code> labels, sample values, and scrape health? Inspect <code>up</code> and Targets.
3. **Verify the aggregation axis:** aggregation operator (series at `t`), <code>_over_time</code> (samples within a series), or both?
4. **Verify label set:** which keys does <code>by</code> keep, and which does <code>without</code> drop? Did instrumentation/relabeling introduce new labels?
5. **Verify windows and timestamps:** <code>scrape_interval</code>, range selector <code>[15m]</code>, subquery resolution <code>:1m</code>, and API <code>query_range step</code> are four separate parameters.
6. **Verify missing/staleness:** vanished targets, <code>up=0</code>, empty windows, or lookback behavior changing totals/averages?
7. **Verify weighting:** averaging pods, averaging samples, or averaging across all requests? Should numerator and denominator be aggregated first?
8. **Verify peak resolution:** multi-second spikes can fall between scrapes/subquery steps. Never treat an observed maximum as a lossless absolute peak.
9. **Verify cost:** input series count, window width, evaluation count, cardinality, sample limits, and query timeouts.
10. **Verify consumers:** do Grafana legends, recording rules, alert labels, Alertmanager routing, and SLO dashboards match the surviving output labels?

## 23. Lab A — Self-Test All Three Aggregation Styles with <code>up</code>

This lab needs only a running Prometheus scraping at least one job. If Prometheus is not on <code>localhost:9090</code>, adjust host/port.

### Step 1: Inspect Raw Series

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

Examine <code>data.result[].metric</code> (labels) and <code>data.result[].value</code>. Multiple jobs/instances make differences clearer; with a single target you can still verify syntax and output types.

### Step 2: Aggregate Across Series

~~~promql
# Targets present per job:
count by (job) (up)

# Targets currently at up=1 per job:
sum by (job) (up)
~~~

Compare the two when a target has <code>up=0</code>. Remember a job with zero <code>up</code> series **is absent** from the output rather than returning 0.

### Step 3: Aggregate Over Time for Each Target

~~~promql
# Samples recorded for each up series over 10 minutes.
count_over_time(up[10m])

# Mean of up across samples over 10 minutes (0..1).
avg_over_time(up[10m])
~~~

Results stay **per target**. With steady 15s scrapes, you see roughly 40 samples in 10 minutes, depending on boundary alignment, failed scrapes, and target lifecycles.

### Step 4: Combine Time → Series

~~~promql
# 10-minute average up per target, then summed by job.
sum by (job) (
  avg_over_time(up[10m])
)
~~~

Meaning: sum of **per-target sample scrape success ratios** over 10 minutes. Never interpret it as "average healthy targets over true wall time" when target lifetimes and coverage vary.

### Step 5: Combine Series → Time

~~~promql
# Every 1m, sum up=1 targets in each job;
# then average those results over 10m.
avg_over_time(
  (sum by (job) (up))[10m:1m]
)
~~~

Compare with Step 4. When all targets stay alive, scrape steadily, and have uniform coverage, both match closely. When targets vanish or staleness varies, they **can diverge**.

## 24. Lab B — Practice Subqueries and Peak Comparison

Assume you have Gauge <code>checkout_fulfillment_active</code> or a real substitute Gauge.

~~~promql
# 1. Current total per service.
sum by (service) (
  checkout_fulfillment_active
)

# 2. Sum of individual pod peaks over 30 minutes.
sum by (service) (
  max_over_time(checkout_fulfillment_active[30m])
)

# 3. Peak of service total sampled every minute over 30 minutes.
max_over_time(
  (sum by (service) (checkout_fulfillment_active))[30m:1m]
)

# 4. Sum of individual pod averages over 30 minutes.
sum by (service) (
  avg_over_time(checkout_fulfillment_active[30m])
)

# 5. Average of service total sampled every minute over 30 minutes.
avg_over_time(
  (sum by (service) (checkout_fulfillment_active))[30m:1m]
)
~~~

**Procedure:** run each in order in the Prometheus expression browser at **the same evaluation timestamp**. Record output labels and values. Use the two-pod table (2/4/6 and 8/6/4) to explain 14 vs. 10. Try changing <code>30m:1m</code> to <code>30m:5m</code> to see subquery steps shift; **never** claim one is "more right" merely because it is bigger or smaller.

If the sample metric does not exist locally, swap in an additive multi-instance Gauge such as <code>process_resident_memory_bytes</code>, confirming whether summing processes matches your question. Never substitute a raw Counter with <code>max_over_time</code> to measure traffic; convert Counters with `rate`/`increase` first.

## 25. Lab C — Compare the Same Expression Under Instant Query vs. Range Query

Two API endpoints serve different roles:

~~~bash
# Instant query: a single snapshot of the aggregation.
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)'

# Range query: multiple snapshots over start/end/step.
# Pick timestamps where your TSDB actually holds data.
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s'
~~~

Across a 30-minute span with a 1-minute step, the range query returns **31 evaluation timestamps** on an aligned grid, even though the expression has **no** <code>[30m]</code> and no <code>_over_time</code> function. That proves **an HTTP range query is not time-based aggregation**; it simply **re-runs the expression across many timestamps**.

To genuinely average over time at each timestamp:

~~~promql
avg_over_time(up[10m])
~~~

To average the **sum of `up` per job** over each 10-minute window:

~~~promql
avg_over_time((sum by (job) (up))[10m:1m])
~~~

The last query performs both cross-series and over-time aggregation, even when evaluated **just once** in an instant query.

## 26. Performance, Cardinality, and Recording Strategy

Cost grows along four dimensions:

| Dimension | Example | Impact |
|---|---|---|
| **Input series count** | 50,000 pod/endpoint/labelsets | Aggregation must scan many series even when returning few services |
| **Window length** | <code>[1h]</code> instead of <code>[5m]</code> | More raw samples read |
| **Range query step count** | 30 days at <code>step=15s</code> | Repeats full evaluation thousands of times |
| **Subquery resolution** | <code>[1h:10s]</code> vs. <code>[1h:1m]</code> | More nested aggregation evaluations |

Example:

~~~promql
max_over_time(
  (
    sum by (service) (
      rate(http_requests_total[5m])
    )
  )[7d:15s]
)
~~~

This finds the peak throughput rate computed every 15 seconds across **7 days**; with many input series, it scans massive sample volumes even though output is one series per service. Do not keep bumping timeouts indefinitely for unscoped queries. Instead:

1. Scope selectors by <code>job</code>, <code>service</code>, <code>environment</code>, and target regions.
2. Pick subquery resolution matching scrape interval, data age, and needed precision.
3. Add recording rules for frequently queried <code>sum by(service)(rate(counter[5m]))</code> expressions.
4. Query <code>max_over_time(recording_series[1h])</code> instead of recomputing raw `rate+sum` across hundreds of steps when rule resolution suffices.
5. Control cardinality in instrumentation and relabeling; **query aggregation never deletes raw series from TSDB**.
6. Measure sample consumption and query latency in real environments; overlapping-window optimizations do not make queries free.

**Recording rules do not replace granular data.** Once you record a service-level rate, dropped per-instance rates cannot be reconstructed from it. Keep raw metrics for a sensible retention period and design label/rule contracts deliberately.

## 27. Self-Assessment Questions and Answers

**1. Which axis does <code>sum by(service)(queue_depth)</code> aggregate along?** Across series: combines Gauge series sharing `service` at evaluation time.

**2. Does <code>avg_over_time(queue_depth[10m])</code> return a service-wide or per-pod average?** Per series/pod, because it processes each series's historical samples without merging pods.

**3. Does <code>sum_over_time(http_requests_total[5m])</code> return new requests in 5 minutes?** No; it adds Counter snapshots. Use <code>increase</code> on Counters and <code>sum by</code> service if needed.

**4. Is <code>sum_over_time(queue_depth[5m])</code> the time integral of backlog?** No; it sums Gauge samples and depends on scrape count. Never multiply by duration to fake units without a valid integration method.

**5. Given pod-a 2,4,6 and pod-b 8,6,4, what is the sum of individual pod peaks?** <code>max(a)=6</code>, <code>max(b)=8</code>, sum of peaks = **14**.

**6. With the same data, what is the concurrent peak total?** The total at every timestamp is 10, so observed peak total = **10**.

**7. Can you write <code>avg_over_time(sum by(service)(m)[15m])</code>?** No. Use a subquery: <code>avg_over_time((sum by(service)(m))[15m:1m])</code>.

**8. For multi-pod Counters, should `rate` or `sum` run first?** Run <code>rate(counter[5m])</code> per series **first**, and <code>sum by(service)</code> **second**, so per-instance resets are detected.

**9. If two pods have mean latencies 100 ms and 500 ms across 100 and 10 requests, is service mean 300 ms?** No. Divide total durations by total counts: <code>(10s+5s)/(100+10)≈136 ms</code>.

**10. Is <code>avg_over_time(up[1h])</code> user-perceived uptime?** No; it is the mean of observed scrape-success samples per target in the window.

**11. Does <code>sum by(job)(up)</code> inside an HTTP range query turn into <code>sum_over_time</code>?** No. The engine evaluates the cross-series aggregation repeatedly; no historical values are summed unless the expression contains an over-time function.

**12. Is <code>sum by(service)(rate(bucket[5m]))</code> enough for classic histogram p95?** No; keep <code>le</code> and apply <code>histogram_quantile</code>.

**13. Is <code>avg_over_time(p95_5m[1h])</code> the p95 across all requests in one hour?** No; it averages precomputed p95 points without reconstructing the request distribution.

**14. Why do Patterns A and B diverge if a pod briefly disappears?** Each pod's sample window differs from the subset of pods present at each timestamp; subqueries also have their own resolution/lookback.

**15. What does <code>max_over_time(service:http_requests:rate5m[1h])</code> mean?** Peak recorded service request rate/sec (from a 5m rate window) across recording-rule samples over 1 hour; not total requests.

**16. Does <code>sum by(service)(v)</code> make TSDB store fewer raw series?** No. It shrinks only query-time output; reducing raw storage requires fixing instrumentation, cardinality, and retention.

## 28. Acceptance Checklist and Official References

| Check | Question to answer before publishing dashboard/alert |
|---|---|
| Operational question | Do we need **current** total, **per-pod** average, or **time average of service total**? |
| Aggregation axis | Across series, over time, or multi-layer nested? |
| Metric type | Gauge, Counter, classic/native histogram? |
| Order | Do Counters run <code>rate/increase</code> before <code>sum</code>? |
| PromQL types | <code>sum</code> takes instant vector, <code>_over_time</code> takes range vector, subquery placed properly? |
| Labels | Are <code>service/environment/region/owner_team/le</code> preserved when needed? |
| Samples | Window has enough raw samples, missing samples and staleness accounted for? |
| Weighting | Pod average, sample average, and request average clearly distinguished? |
| Quantiles | Built from real distribution histograms rather than averaging p95s? |
| Timing | Scrape interval, range selector, subquery resolution, query-range step, and alert `for` kept distinct? |
| Missing data | Empty vector, 0, and dropped targets properly distinguished? |
| Performance | Query cost, series count, subquery resolution, and recording rules sized appropriately? |
| Consumers | Grafana legends, alert routing, and recording rule labels verified? |

Official documentation:

- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): <code>sum</code>, <code>avg</code>, <code>count</code>, <code>quantile</code>, grouping via <code>by</code>/<code>without</code>.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>avg_over_time</code>, <code>sum_over_time</code>, <code>max_over_time</code>, <code>rate</code>, <code>increase</code>, <code>histogram_quantile</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector types, subqueries, timestamps, staleness, and lookback.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): subquery and post-<code>rate</code> aggregation examples.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/query</code>, <code>/api/v1/query_range</code>, and vector/matrix result formats.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): properly weighted total duration/count and observation quantiles.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing queries and trade-offs when labels are dropped.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): evaluation timestamps, <code>for</code>, labels, and annotations.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query type, dashboard time range, step, and <code>$__rate_interval</code>.

**Conclusion:** Identify the **data axis** before picking a function. <code>sum by(...)(instant_vector)</code> combines series **at a single timestamp**. <code>avg_over_time(metric[15m])</code> combines samples **within each series's window**. When you need the "average of totals" or "peak of totals" over time, use a subquery with cross-series aggregation inside and the over-time function outside; its result can differ from "sum of per-pod averages/peaks". For Counters, always run <code>rate/increase</code> per series **before aggregating**, and for latency, aggregate distribution components or duration sums and counts with proper weights before computing mean/p95. Reading PromQL this way ensures dashboards, TSDB rules, and alerts reflect **real operational events and states**, not merely plausible-looking graphs.
