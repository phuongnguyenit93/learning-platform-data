# Grouping and Calculating Totals, Averages, or Counts

## Learning Objectives

After this lesson, learners will be able to:

- Explain **Group by** and aggregation functions **Total/Sum**, **Mean/Average**, and **Count** in Grafana's data transformation flow.
- Choose appropriate **grouping keys** by service, route, environment, cluster, instance, time, or authorized log attributes.
- Distinguish **event totals**, **event rates**, **averages**, **data row counts**, **series counts**, and **distinct entity counts**; never treat them as interchangeable quantities.
- Calculate totals, averages, and counts on a sample table; verify results by hand before trusting a panel.
- Know when to aggregate directly in **PromQL/LogQL**, and when to use Grafana's **Group by**, **Reduce**, or **Add field from calculation** transformations.
- Avoid pitfalls such as **averaging averages**, unweighted averaging of error ratios, double-counting after Joins, summing rate points as total requests, and equating null with 0.
- Design Tables, Bar charts, Stats, and Time series with accurate labels, units, and query scopes; link aggregated results to Explore Prometheus, Loki, and Tempo for investigation.
- Verify cost, permissions, variable values, missing data, and transformation order before saving or provisioning a dashboard.

## 1. What Operational Questions Does Grouping Answer?

In Grafana, data can contain hundreds of metric series or thousands of log lines. On-call responders rarely want to read every raw observation; instead they ask:

1. What is the **total** HTTP 5xx count per service over 30 minutes?
2. What is the **average** response duration of requests per route?
3. How many **instances** are observed, or how many ERROR log lines exist per service?
4. Can those results be compared fairly between production and staging?

Grouping turns granular data into structured results suited for decision-making. Yet three seemingly simple aggregations carry **very different semantics**:

| Calculation | Question | Semantically Valid Example |
| --- | --- | --- |
| **Total / Sum** | Add values of an additive quantity | Total HTTP 5xx by service within the same window |
| **Mean / Average** | Average of valid observed values | Mean request latency, when total latency and sample count are known |
| **Count** | Count items/rows/samples matching a rule | Number of log lines matching a filter or currently observed target series |

**A Count alone does not tell you what is being counted.** Counting 4 instance-aggregated rows gives 4 rows, not 4 requests. Likewise, taking the Mean of four per-instance error ratios does not automatically give the error ratio of the whole service.

> Principle: **Name the grouped entity, the computed quantity, and the time interval accurately.** “Total errors” is vague; “Total HTTP 5xx for checkout over 30 minutes” is far clearer.

## 2. Visualizing Group By: Grouping Keys and Computed Fields

A **grouping key** is one or more fields used to determine which observations belong to the same group. For instance:

- `service`: sum across all routes/instances of a service.
- `service + route`: preserve each route within each service.
- `environment + cluster + service`: avoid mixing identically named services across environments or clusters.
- `service_name + level`: count log lines by service and log level, if those fields actually exist.

When performing Group by on a table:

~~~text
Input rows
   │
   ├── Group key: environment, service
   ├── Aggregate numeric field A: Total
   ├── Aggregate numeric field B: Mean
   └── Aggregate field C: Count
   │
   ▼
Output: one row or result group per distinct key
~~~

Output row counts usually shrink when many rows share a key. However, if the key includes a per-request `request_id`, nearly every row remains its own group: aggregation will not compact the data.

### 2.1. Flow Diagram in Grafana

~~~mermaid
flowchart TD
    A["Prometheus / Loki / compatible source"] --> B["Query A, B, C..."]
    B --> C["Data frames: fields, labels, values, time"]
    C --> D["Normalize fields / Join only when truly needed"]
    D --> E["Group by selected key"]
    E --> F["Total, Mean, Count..."]
    F --> G["Add field from calculation if ratio needed"]
    G --> H["Organize fields / field overrides"]
    H --> I["Table, Bar chart, Stat, Time series"]
    I --> J["Explore metrics → logs → traces"]
~~~

This is a conceptual diagram. In practice, many aggregations should be pushed down to the backend to avoid shipping huge volumes of series or rows into Grafana. Supported transformations and data types depend on version and data source plugins.

### 2.2. Picking the Group Is Not Enough—You Must Pick the Calculation

If you pick `service` as the key, Grafana does not automatically know whether `latency_seconds` needs Sum, Mean, or Max. The designer must decide based on semantics:

| Field | Should It Be Summed? | Should It Be Averaged? | When to Count? |
| --- | --- | --- | --- |
| `http_5xx_count` in same window, non-overlapping | Yes | Rarely useful | Row count **differs from** event count |
| `requests_per_second` at same timestamp across non-duplicate instances | Yes, for total requests/s | Yes, if average rate per instance is needed | Count gives number of observed series |
| `latency_seconds` of individual requests | Yes, to compute total latency | Yes, to compute mean latency | Count gives requests with latency samples |
| `p95_latency_seconds` per instance | Never sum percentiles | Never use mean of p95s to infer overall p95 | Count gives only number of p95 series |
| Prometheus `up` | Sum 1/0 to count successfully scraped targets in present set | Mean can give fraction of targets scraped successfully in present set | Counts both 0 and 1 series if field is counted |
| `trace_id` | No | No | Counting ID occurrences vs. distinct IDs are two different questions |

## 3. Sample Dataset: Checkout and Payment

To verify calculations by hand, suppose the system exports a table already aggregated by **service, route, and pod** for the **same 30-minute window**. Each row contains four measurements:

- `requests`: estimated requests in the window.
- `http_5xx`: requests returning HTTP 5xx in the same window.
- `latency_sum_seconds`: total processing duration of latency-observed requests, in seconds.
- `latency_count`: number of latency observations matching that duration sum.

| service | route | pod | requests | http_5xx | latency_sum_seconds | latency_count |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| checkout | /cart | a | 1,200 | 12 | 240 | 1,200 |
| checkout | /cart | b | 800 | 8 | 200 | 800 |
| checkout | /pay | a | 500 | 25 | 250 | 500 |
| checkout | /pay | b | 100 | 10 | 70 | 100 |
| payment | /charge | a | 400 | 20 | 360 | 400 |
| payment | /charge | b | 100 | 10 | 140 | 100 |

**All figures are hypothetical for learning the math, not real telemetry.** The data is constructed with non-overlapping partitions. In production, verify each request is not double-counted across multiple replicas, exporters, services, or spans/logs.

### 3.1. Grouping by Service and Computing Total

Grouping by `service`, sum the four numeric columns:

| service | Total requests | Total HTTP 5xx | Total latency (s) | Total latency samples |
| --- | ---: | ---: | ---: | ---: |
| checkout | 2,600 | 55 | 760 | 2,600 |
| payment | 500 | 30 | 500 | 500 |

Verification:

~~~text
checkout requests = 1200 + 800 + 500 + 100 = 2600
checkout HTTP 5xx =   12 +   8 +  25 +  10 =   55
checkout latency  =  240 + 200 + 250 +  70 =  760 seconds

payment requests  = 400 + 100 = 500
payment HTTP 5xx  =  20 +  10 =  30
payment latency   = 360 + 140 = 500 seconds
~~~

By keeping the `service` key, the result still distinguishes the two services; **omitting the key** yields a grand total of 3,100 requests and 85 HTTP 5xx, losing attribution by service.

### 3.2. Grouping by Service + Route

To isolate failing checkout routes:

| service | route | Total requests | Total HTTP 5xx |
| --- | --- | ---: | ---: |
| checkout | /cart | 2,000 | 20 |
| checkout | /pay | 600 | 35 |
| payment | /charge | 500 | 30 |

In this example, `/pay` has **fewer requests than /cart** yet **more HTTP 5xx errors**. During investigation, compute error ratios as well rather than looking solely at absolute counts.

### 3.3. Do Not Merge Routes Sharing Names Across Services

If both checkout and payment expose `/health`, grouping solely by `route` merges both services into one row. To compare routes inside each service, use the composite key `service + route`.

Similarly, `namespace=default` can exist in multiple clusters. If the question requires per-cluster visibility, keep `cluster` in the group or constrain the query scope. Choosing a grouping key is a **business decision**, not merely clicking a column.

## 4. Total / Sum: Only Add Additive Quantities

**Total** sums values within each group. In Grafana, the calculation name may appear as **Total**, **Sum**, or an equivalent depending on mode/version; verify the exact transformation behavior.

Suppose two checkout instances measure:

~~~text
api-1: 50 requests/s
api-2: 70 requests/s
----------------------
Total: 120 requests/s
~~~

Summing makes sense if they represent **non-overlapping** traffic partitions at the same timestamp/window and in the same unit.

### 4.1. Summing Across Entities Differs from Summing Over Time

Suppose a time series has three points:

~~~text
14:00 → 50 requests/s
14:01 → 70 requests/s
14:02 → 60 requests/s
~~~

Adding the three numbers gives **180 (sum of rate samples)**, which cannot simply be called **180 requests**. To count requests over a time range, use counter semantics/time integration.

With Prometheus counter `http_requests_total`:

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      service=~"checkout|payment"
    }[30m]
  )
)
~~~

`increase` estimates the counter increase over the window, handling resets and boundary extrapolation; results can be fractional. `sum by (service)` sums series differing in remaining labels per service.

For dashboards with variable time ranges, use Grafana macros when appropriate:

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__range]
  )
)
~~~

The `$__range` macro must be interpolated by Grafana; to get a single value for the entire frame, consider an **Instant query** and inspect the actual output shape. A Range query evaluates the increase window repeatedly at every timestamp rather than producing a single summary table.

### 4.2. Summing Along Which Dimension?

| Intent | Example | Result Unit |
| --- | --- | --- |
| Sum request rate across pods at the same timestamp | `sum by (service)(rate(...))` | requests/s |
| Sum requests over 30 minutes across pods | `sum by (service)(increase(...[30m]))` | estimated requests |
| Sum bytes sent across non-overlapping interfaces | `sum by (host)(...)` on valid data | bytes or bytes/s |
| Sum durations of nested spans | Usually **wrong** for inferring end-to-end latency | Can double-count overlapping time |
| Sum p95 latencies of two pods | **Meaningless** as service p95 | Percentiles are not additive |

### 4.3. Avoiding Double-Counting When the Backend Has Replicas

A system may scrape the same metric from replicas or ingest logs/traces with duplication. If one request is counted twice across two series, Total doubles as well. Before Summing, verify:

1. Whether the metric is truly a counter or gauge and where it is instrumented.
2. Whether labels distinguish **independent sources** or two copies of the same source.
3. Whether HA/deduplication or remote-write layers need consideration.
4. Whether the query selects the right tenant, environment, cluster, and service.
5. Whether the sum mixes overlapping success/error subsets.

**An arithmetically correct sum can still yield wrong business numbers if inputs are duplicated.**

## 5. Mean / Average: Average of What?

**Mean** is typically the sum of included values divided by the count of values. However, “average per service” must specify the **observation unit**:

- Average latency of **requests**?
- Average latency of **pods**?
- Average of **timestamps** on a chart?
- Average error ratio of **routes**?

These choices can yield vastly different numbers.

### 5.1. Simple Mean Across Equally Weighted Observations

If four actual requests have latencies:

~~~text
0.10 s, 0.20 s, 0.30 s, 0.40 s
Mean = (0.10 + 0.20 + 0.30 + 0.40) / 4 = 0.25 s
~~~

This average is valid because the four numbers represent four distinct requests of equal weight. If the data contains only **per-pod averages**—one pod handling 10 requests and the other handling 10,000 requests—averaging the two pod means does not automatically give service-wide mean latency.

### 5.2. Sample-Weighted Average

Using Section 3's table:

\[
\text{Mean latency} =
\frac{\sum \text{latency\_sum\_seconds}}{\sum \text{latency\_count}}
\]

Checkout:

~~~text
760 seconds / 2600 samples = 0.292307... seconds
                           ≈ 292.3 milliseconds
~~~

Payment:

~~~text
500 seconds / 500 samples = 1.0 seconds
~~~

This is the proper way to compute **overall mean latency** when `sum` and `count` cover the same observed requests without duplication. When observation count differs from total HTTP requests, use **latency_count** as the denominator rather than substituting request count.

### 5.3. The Average of Averages Can Be Wrong

Suppose two pods have:

| Pod | Latency Samples | Mean Latency |
| --- | ---: | ---: |
| a | 100 | 100 ms |
| b | 900 | 300 ms |

Simple mean of the two pod means:

~~~text
(100 + 300) / 2 = 200 ms
~~~

Yet the mean across **1,000 requests**:

~~~text
(100 × 100 + 900 × 300) / (100 + 900)
= 280 ms
~~~

If the goal is mean latency across all requests, **280 ms** fits this example. The unweighted mean of two pods (200 ms) answers a different question: “Mean of the two pod means.”

### 5.4. Never Average Percentiles

One pod has p95 = 200 ms, another has p95 = 600 ms. `(200 + 600)/2 = 400 ms` **is not the overall p95 of the service**. Percentiles are neither additive nor simply averageable.

With Prometheus classic histograms, overall p95 requires **properly aggregated distributions/buckets**:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
~~~

This example applies to a **classic histogram bucket metric** with the `le` label. Native histograms or other sources use different query syntax; never assume every system uses these exact metric names. Verify seconds units and service grouping.

## 6. Why Averaging Error Ratios Can Also Be Wrong

Using Section 3's checkout data:

| Pod/route | Requests | HTTP 5xx | Individual Error Ratio |
| --- | ---: | ---: | ---: |
| /cart – a | 1,200 | 12 | 1% |
| /cart – b | 800 | 8 | 1% |
| /pay – a | 500 | 25 | 5% |
| /pay – b | 100 | 10 | 10% |

If Group by `service` takes the **Mean** of the four percentages:

~~~text
(1% + 1% + 5% + 10%) / 4 = 4.25%
~~~

Yet the error ratio across **all checkout requests** is:

~~~text
Total errors / Total requests × 100
= 55 / 2600 × 100
≈ 2.115%
~~~

The two numbers differ because the four pod/routes carry **different traffic weights**. Mean of rates answers “unweighted average error rate across four groups,” not “service request error ratio.”

### 6.1. Correct Way to Compute Ratio Across All Requests

In Grafana:

1. Group by `service`.
2. Compute **Total** of `http_5xx`.
3. Compute **Total** of `requests`.
4. Add a new field: `100 × Total 5xx / Total requests`.
5. Check denominator, nulls, and 0–100 percent unit.

With a PromQL counter:

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{environment="production"}[$__rate_interval]
  )
)
~~~

Both sides must share the **same time window, scope, and grouping labels**. For 5xx, series not emitted when zero errors occur can cause missing results; never treat missing series as 0% without verifying instrumentation and semantics.

### 6.2. When Is Mean of Percentages What Was Asked?

If the real question is **“What is the error rate of an average pod, treating every pod equally?”**, per-pod Mean can make sense. However, title it explicitly and recognize that a low-traffic pod carries equal weight with a high-traffic pod in that calculation.

Never title an unweighted mean of pod percentages as “Service-wide error rate (%).”

## 7. Count: Counting Rows, Samples, or Events?

**Count** is particularly easy to confuse across data layers:

1. **Count rows/values** of a field in a Table after transformations.
2. **Count series** in a Prometheus instant vector.
3. **Count samples** present inside a range vector.
4. **Count log lines** matching LogQL in a window.
5. **Count distinct entities** such as user IDs or trace IDs, requiring explicit deduplication logic.
6. **Count requests** from a monotonically increasing counter—**not the same** as the counts above.

### 7.1. Count Example in a Pod-Aggregated Table

Section 3's table has:

~~~text
checkout: 4 pod/route rows
payment:  2 pod/route rows
~~~

Grouping by `service` and Counting valid values in the `pod` column per this structure gives:

| service | Count of rows with pod | Total requests |
| --- | ---: | ---: |
| checkout | 4 | 2,600 |
| payment | 2 | 500 |

**4 is not four distinct pods:** `pod="a"` and `pod="b"` appear across two routes. If the goal is **distinct pods** per service, use a distinct-key definition and tool supporting distinct counts, or a separate query listing unique pods.

Field Counts can vary in **null/non-null and reducer** behavior across versions. Always test on a table containing nulls to confirm which values get counted.

### 7.2. Post-Join Row Count Can Multiply

Suppose Query A has 3 service keys, and Query B has two rows for the same service due to a `route` label. Joining solely on `service` can create multiple rows per service. Post-Join Count counts **joined rows**, no longer simply original entities.

To count distinct entities, define the key and deduplicate/group at the right level. Never title a Count as “Number of services” if it actually counts `service × route × status` rows.

### 7.3. Count in Prometheus

~~~promql
count by (job) (
  up{environment="production"}
)
~~~

This is the **number of present `up` series** per job in the query result, including series with `up=0` if present. It **is not request count**, and does not detect an expected target that vanished from service discovery.

To count series currently having `up=1`:

~~~promql
count by (job) (
  up{environment="production"} == 1
)
~~~

Comparisons without `bool` keep only matching samples; when none match, output may contain **no series**, rather than returning a row with 0.

To count **samples** for a target over 5 minutes:

~~~promql
count_over_time(
  up{job="checkout",instance="api-1:9090"}[5m]
)
~~~

This function counts present samples, including `up=0` samples. It does not indicate successful scrapes unless filtered with the right semantics.

### 7.4. Count Is Not Distinct Count by Default

A `trace_id` field contains:

~~~text
trace-a
trace-a
trace-b
trace-c
trace-c
~~~

Row count is **5**, whereas distinct ID count is **3**. Even 3 trace IDs do not necessarily represent three independent requests if a trace spans multiple requests or instrumentation/sampling creates a different relationship.

When needing “unique requests,” you need a **stable, scoped request ID definition and deduplication mechanism** in the data, not just switching calculation from Total to Count.

## 8. Configuring the Group By Transformation in Grafana

Grafana provides a **Group by** transformation suited for tabular outputs containing one or more group-identifying fields and fields to aggregate. Menu names and available calculations depend on Grafana version and data frame.

Conceptual workflow:

1. Open the panel editor and verify the query returns a properly structured Table/data frame.
2. Go to **Transformations** and add **Group by**.
3. For fields to keep such as `environment`, `service`, or `route`, select **Group by** mode.
4. For numeric field `requests`, select **Total/Sum** per available options.
5. For `http_5xx`, select **Total/Sum**.
6. For fields checking observation counts, select **Count** and document which field is counted.
7. To compute an average, select **Mean/Average** where semantically valid, or prefer weighted sum/count.
8. Inspect the **post-Group by** output, verifying row counts, keys, field names, and values by hand.
9. If a ratio is needed, add **Add field from calculation** in the next step.
10. Use **Organize fields** or overrides to rename/format units after calculations are verified.
11. Save the dashboard after testing single/multi/All selections, nulls, and key time ranges.

### 8.1. Example: From Raw Table to Summary Table

~~~text
Input:
  service | route | pod | requests | http_5xx | latency_sum_seconds | latency_count

Group by:
  service               → Group by
  requests              → Total
  http_5xx              → Total
  latency_sum_seconds   → Total
  latency_count         → Total
  pod                   → Count (if row count with pod is desired)

Then calculate:
  error_rate_percent    = 100 × Total(http_5xx) / Total(requests)
  mean_latency_seconds  = Total(latency_sum_seconds) / Total(latency_count)

Finally:
  Organize fields / Unit / Display name
~~~

Expected result in the example:

| Service | Requests | 5xx | Error rate (%) | Mean latency (ms) |
| --- | ---: | ---: | ---: | ---: |
| checkout | 2,600 | 55 | ≈2.115 | ≈292.3 |
| payment | 500 | 30 | 6.0 | 1,000 |

Values are rounded **for display**; internally keep full precision during calculations. Never compute mean latency by averaging pod means when sample weights differ.

### 8.2. Group By Is Not Join

**Group by** collapses rows sharing the same key inside one result set and applies aggregations. **Join by field** combines separate data frames/tables by key.

If Query A returns requests and Query B returns errors:

~~~text
Query A (service, requests) ---\
                               Join on service --> (service, requests, errors)
Query B (service, errors) -----/                         |
                                                    Group/Calculate
~~~

Alternatively, **aggregate inside each backend query first**, then Join two tables that already have one row per service. Which workflow is better depends on data shape and avoiding many-to-many duplication.

### 8.3. Group By Transformation May Be Unnecessary

If PromQL already returns:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

then grouping by service has already been performed by Prometheus. Adding Group by on the same result can be redundant or wrong if it collapses timestamps into an unintended number.

**Only add a transformation when the output genuinely requires further reshaping for the panel.**

## 9. When Is Backend Group By Better Than Grafana Group By?

A key architectural choice is **pushing grouping down to where the data lives** versus waiting for Grafana to pull detailed data and group locally.

| Criterion | Backend Aggregation (PromQL/LogQL) | Grafana Group by Transformation |
| --- | --- | --- |
| Data transferred | Often reduced prior to sending | May have to transfer many series/rows first |
| Expressiveness | Uses source language, rich time semantics | Easy manipulation on received data frames |
| Combining multiple data sources | Usually requires separate backend queries | Can transform/join frames within one panel |
| Cost | Backend computes using native indexes/mechanisms | Grafana/browser handles post-processing per version |
| Inspection | Explore and query inspector | Debug transformations, inspect input/output |
| Risk | Wrong grouping labels; heavy queries | Wrong join/filter/range reduction; high cardinality |

### 9.1. Prefer Backend When Aggregating Large Metric Volumes

If Prometheus holds 200,000 raw series while the dashboard only needs requests/s for 10 services, `sum by (service)(rate(...))` is usually far better than pulling hundreds of thousands of series into Grafana and using Group by.

That does not mean every calculation must live in the backend: when building a Table from a few queries or enriching small tables, transformations can be clean and maintainable.

### 9.2. Be Cautious with Group By on Log Data

If you query Loki for thousands of log lines and count by service in Grafana, results can hit **log line limits**, pagination, retention, or search bounds. Panel Count **does not necessarily reflect total log lines** across the whole interval.

When needing a metric of **log lines over time** where supported by the backend, consider a LogQL metric query with `count_over_time` followed by `sum by (...)`. Even then, it remains a count of matching log lines, not request counts.

### 9.3. Never Use Group By as a Substitute for Permissions

Transforming or hiding data after the backend returns it is not a security measure. If a query returns sensitive logs or trace IDs, that data may still exist in the response or inspector. Enforce **authorization and tenant isolation** in Grafana, the data source, and the backend.

## 10. Group By vs. Reduce: Two Different Questions

Two commonly confused transformations:

- **Group by:** splits results into groups by one or more keys, then computes aggregations inside each group.
- **Reduce:** collapses one or more multi-value series/fields into summary values via a calculation.

Time series example:

~~~text
checkout requests/s:
14:00 = 100
14:01 = 150
14:02 = 120
~~~

Reducing by **Mean** yields about `123.33 requests/s` across **three evaluation points**, not total requests over three minutes.

If an earlier query returned **two series** (checkout/payment) and you apply Group by on the `service` label after reshaping into a suitable table, the result can be **one group per service**. However, failing to preserve the Time field properly **completely erases the timeline**.

### 10.1. Grouping by Time and Service

When needing multiple time series from a long-format table:

| Time | service | requests_per_second |
| --- | --- | ---: |
| 14:00 | checkout | 100 |
| 14:00 | payment | 40 |
| 14:01 | checkout | 150 |
| 14:01 | payment | 65 |

Grouping **solely by service** and taking Mean produces:

~~~text
checkout → 125 requests/s average over two points
payment  → 52.5 requests/s average over two points
~~~

If the goal is a Time series, you must **preserve the Time dimension** or use a backend query returning properly shaped time series rather than collapsing all timestamps into one point. Including Time in grouping usually requires timestamp alignment and visualization-compatible output.

### 10.2. Mean Over Time Differs from Mean Over Requests

The Mean of evenly spaced requests/s points can estimate an average rate over evaluation points, yet with uneven intervals or missing samples, it is not a true time-weighted average.

If the goal is **total requests over the entire range**, use a counter with `increase` or a well-defined integral; never sum rate samples and label the unit “requests.”

## 11. PromQL Practice: Totals, Averages, and Counts

PromQL provides aggregation operators `sum`, `avg`, `count`, `min`, `max` with `by` or `without` where syntax permits. Distinguish aggregating **across series at an evaluation timestamp** from computing **across samples inside a range window**.

### 11.1. Total Requests/s by Service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

When the dashboard selects checkout + payment, the output can contain two series if metrics exist. Dropping `by (service)` collapses everything into one combined sum for the selection—**different from “per service.”**

### 11.2. Error Requests Over the Whole Range

~~~promql
sum by (service) (
  increase(
    http_requests_total{
      environment="production",
      service=~"${service:regex}",
      status=~"5.."
    }[$__range]
  )
)
~~~

For a summary panel showing one value per service, try an **Instant query** and inspect the result at the evaluation timestamp. `$__range` is dynamic; switching the dashboard from 15 minutes to 24 hours changes the estimated request count to match the range length.

### 11.3. Averaging a Gauge by Service: Understand Weights

If a `worker_queue_depth` gauge is exported per instance, the query:

~~~promql
avg by (service) (
  worker_queue_depth{
    environment="production"
  }
)
~~~

computes the **average gauge value across present instance series** at the evaluation timestamp, weighting each series equally per `avg` semantics. It does not inherently give a time average or user-experienced latency.

If the goal is **total queue depth** across workers with independent queues, you usually need `sum by (service)` instead of `avg`. Verify whether the instrumented metric is additive.

### 11.4. Averaging a Gauge Over Time

~~~promql
avg_over_time(
  worker_queue_depth{
    environment="production",
    service="checkout"
  }[30m]
)
~~~

This computes the **average of samples within the 30-minute window for each series**, without automatically combining instances. You can follow with `avg by (service)` or `sum by (service)` if truly desired, provided you understand sample weighting and two-stage aggregation semantics.

### 11.5. Counting Series by Service

~~~promql
count by (service) (
  worker_queue_depth{
    environment="production"
  }
)
~~~

This counts present `worker_queue_depth` series per service in the result, not processed tasks. To count completed tasks, use an **event counter** with `increase` or an appropriately defined expression.

## 12. LogQL Practice: Group By and Counting Logs

Loki stores log streams identified by labels. If your environment tags `service_name` and `environment`, a LogQL metric query can count matching log lines:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "ERROR" [5m]
  )
)
~~~

The unit is **log lines containing “ERROR” in a 5-minute window**, by `service_name`. `count_over_time` counts log entries inside the window per stream; `sum by (service_name)` merges streams belonging to that service.

### 12.1. Counting Logs Does Not Equal Counting Failed Requests

A single request might log:

~~~text
ERROR retry 1
ERROR retry 2
ERROR retry exhausted
~~~

One failing request emitted 3 ERROR log lines. Counting logs produces **3 lines**, not 3 failed requests. A quieter service can look “less broken” despite having a higher 5xx rate.

To verify request impact, cross-check HTTP request/error rate metrics from Prometheus or a request-event source with reliable identifiers. Never change a LogQL count's Display name to “HTTP 5xx requests” if the measurements differ semantically.

### 12.2. Counting Across Multiple Groups

~~~logql
sum by (service_name, namespace) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "timeout" [5m]
  )
)
~~~

If all streams consistently carry `namespace` labels, the query preserves both service and namespace. If `namespace` is absent or unattached on streams, grouping cannot invent missing metadata.

### 12.3. Group By After Log Parsing

A logs query can parse fields such as:

~~~text
timestamp | service_name | level | message | trace_id
~~~

Once in a Table, Grafana Group by `service_name, level` with row Count builds a summary table **for the log rows the panel actually received**. However, if the logs query is capped at 500 lines, that table does not reflect all logs over 24 hours.

For large-scale log statistics, prefer aggregating in Loki with an appropriate query; check time range, search limits, ingestion, and permissions. Use transformation Group by only when inputs are small and complete as required.

## 13. Tempo: Number of Found Traces Is Not Full Traffic

Example TraceQL:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Tempo returns trace/span search results depending on query, plugin, and version. If a trace search table has 100 rows, Grafana Count only counts the **100 rows returned by the query**; that number is subject to:

- Trace sampling, span ingestion, and instrumentation.
- Search limits, pagination, or result caps.
- Time range, retention, and tenant.
- Query permissions, backend, and TraceQL filters.
- Counting trace IDs, spans, or rows whose relationship is not necessarily 1–1.

Never use trace search Count as **total checkout requests** or an SLO denominator without confirmed completeness and reliability definitions.

### 13.1. When Metrics from Traces Are Needed

A system may configure **span metrics or a metrics-generator** to derive metrics from spans and ship them to a compatible metrics backend. Grouping by service, operation, or status can then run on defined metrics.

Verify actual metric names, labels, sampling, and ingest pipelines; **Tempo does not automatically convert arbitrary trace searches into Prometheus series suitable for computing requests/s**.

### 13.2. Use Aggregated Results to Investigate, Not Infer Root Cause

A Bar chart shows checkout has the highest HTTP 5xx count. Reasonable workflow:

1. Open Time series to see when errors spiked.
2. Narrow down service, route, or instance via appropriate grouping.
3. Open Explore Loki with the same timeframe and real labels.
4. If logs contain a trace ID, open Tempo to inspect related spans.
5. Record evidence-backed findings; a group having a large Total does not by itself prove root cause.

## 14. Joining Multiple Queries Before Group By

Sometimes Queries A and B are already aggregated in the backend, yet need to appear in the same Table.

Example:

~~~text
A (requests/s):
service   requests_per_second
checkout  120
payment    40
inventory  60

B (HTTP 5xx/s):
service   http_5xx_per_second
checkout    6
payment     1
~~~

### 14.1. Join by Field on Service Key

When joining by `service` using an **inner join**, you may get:

| service | requests_per_second | http_5xx_per_second |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| payment | 40 | 1 |

Inventory disappears from the table because B has no matching key. **Do not infer inventory has 0 requests**: Query A still shows 60 requests/s.

With a join mode that keeps A-only keys (when supported by version/transform), inventory can remain with `http_5xx_per_second = null`. A null value **does not equal 0 HTTP 5xx/s**.

### 14.2. Group By Before or After Join?

If A has one row per service/pod and B has one row per service/route, joining solely on service can produce a **Cartesian product of rows**. For example, if checkout has 3 pods in A and 4 routes in B, Join can generate multiple cross-paired rows depending on mode, multiplying requests/errors if summed afterward.

A safer design when the goal is a per-service table:

~~~text
Query A: Aggregate requests/s by service  → one row per service
Query B: Aggregate HTTP 5xx/s by service  → one row per service
                                              │
                                              ▼
                                  Join by service with unique keys
                                              │
                                              ▼
                              Calculate error rate, Organize fields
~~~

Depending on source and question, you can Group by each frame **before Joining** or let the backend pre-aggregate. The core requirement is that **join keys have valid cardinality**, not whichever sequence looks shorter.

### 14.3. Do Not Ignore Time When Joining Time Series

One query has samples at 14:00, 14:01; another has samples at 14:00:30, 14:01:30. Joining by Time can miss timestamps.

Before joining, check:

- Query step and time range.
- Time fields share matching type and timestamp conventions.
- Is valid alignment/resampling required?
- Do values share the same `rate` window?
- Is guessing values between timestamps permitted?

A fill/interpolation transformation can alter the meaning of missing-data states; never fill nulls simply to keep table columns populated.

## 15. Transformation Order: Group, Calculate, Filter, and Organize

Transformations form a pipeline; **order affects results**.

### 15.1. Right Target: Sum First, Then Compute Ratios

~~~text
Raw per-pod counts
   ↓
Group by service: Total(http_5xx), Total(requests)
   ↓
Add field from calculation: 100 × Total(5xx) / Total(requests)
   ↓
Filter if groups above a threshold are needed
   ↓
Organize fields, Unit/Display name
~~~

Computing per-pod ratios first and taking the **Mean** of ratios can deviate from the service-wide error rate, as proved in Section 6.

### 15.2. Filter Before or After Group?

Suppose you want **services with Total HTTP 5xx > 10**.

**Answers the right question:**

~~~text
Group by service → Total(5xx) → Filter Total(5xx) > 10
~~~

**Answers a different question:**

~~~text
Filter rows where 5xx > 10 → Group by service → Total(5xx)
~~~

In Section 3's table, `/pay–b` has 10 errors and gets dropped by `> 10` before Grouping, even though it contributes to checkout's total of 55. The two pipelines are not equivalent.

### 15.3. Organize/Filter Fields Before Calculate

If you drop or hide `requests` before Add field from calculation, the error-rate calculation loses its denominator. If you Rename `http_5xx` too early, downstream transformations or overrides referencing the old name can break.

Keep **fields needed for calculations until calculations finish**, then organize columns for viewers.

### 15.4. Group by Environment Before Dropping Environment Field

If data contains both staging and production:

- Filter the exact environment inside the query, **or**
- Keep `environment` in Group by when comparing environments.

Never drop `environment` early, Sum by service, and title it “Production – requests.” Changing the title does not un-mix already combined scopes.

## 16. Nulls, Missing Data, and Zero in Aggregations

A Group by may produce:

- A group with **Total = 0** because inputs contain valid zeros.
- A group with **null** in some column due to a Join or missing source field.
- **No row for a group** because the query returned no data for that group.
- **A query error** leaving no result to aggregate.

These cases **are not equivalent**.

### 16.1. Count and Mean with Nulls

Suppose:

~~~text
service=checkout, latency_ms = 120
service=checkout, latency_ms = null
service=checkout, latency_ms = 180
~~~

Depending on calculation and version, field Count may count **valid non-null values** rather than all rows; Mean also has specific null/NaN handling rules. Never assume the denominator is 3 without verifying the actual reducer's output.

If the goal is **requests with latency**, use a reliable sample counter (such as histogram `_count`) instead of Counting a column that might miss samples.

### 16.2. Mean When No Samples Exist

With zero valid values, Mean has no meaningful average. Never force Mean = 0 and color it green unless that is a defined, verifiable, business-approved data policy.

### 16.3. Nulls After Outer Join

If a service has requests/s but lacks an HTTP 5xx/s series, `errors / requests` cannot be computed cleanly. Never auto-replace null with 0% unless you prove zero errors is the sole reason the series is absent.

Specifically, event-based counters may not be emitted for labels that have never seen an error; decide separately how to emit zero-series semantically and how to detect lost telemetry.

### 16.4. NaN, Inf, and Division by Zero

If the denominator is 0, ratio expressions can yield non-finite values or no result. On the dashboard:

1. Inspect raw operands and sources.
2. Confirm whether requests existed in the interval.
3. Decide a **No traffic/Unknown** policy rather than forcing 0% healthy.
4. Distinguish a query error from an NaN computed from a successful query.

## 17. Labels, Units, and Visualizing Aggregations

Even a valid aggregation can be misread by on-call responders if titles, units, or legends fail to reflect the inputs.

| Visualization | Dataset Shape | Critical Settings |
| --- | --- | --- |
| **Table** | One row per service, multiple numeric columns | Names, per-field units, sorting, nulls |
| **Bar chart** | Service/route categories and one or more values | Sensible axis baseline, Top N, shared unit |
| **Stat** | One or a few aggregated numbers | Right calculation, label scope, No data |
| **Time series** | Values over Time and series labels | Preserve time dimension, step, rate window |
| **Bar gauge** | One summary number per series | Unit, min/max, never mix count and percent |

### 17.1. Table: Multiple Quantities with Different Units

A Table showing `requests`, `5xx`, `error_percent`, and `mean_latency_seconds` needs **field overrides** or matching standard options:

- Requests: event count, not requests/s.
- HTTP 5xx: event count, same interval.
- Error rate: percent 0–100.
- Mean latency: seconds or milliseconds with proper conversion.

Never apply a single percent unit across all four columns. Never attach arbitrary thresholds that trick readers into thinking a row Count of 4 means 4 errors.

### 17.2. Bar Chart: Comparing Groups Under the Same Definition

For example, “Total HTTP 5xx by route – 30m” fits a Bar chart:

~~~text
/pay      35
/charge   30
/cart     20
~~~

However, `/charge` belongs to payment in the sample dataset; when comparing across multiple services, label bars `service / route` so `/charge` is not mistaken for a checkout route.

### 17.3. Stat: Totals and Rates Are Not Interchangeable

A Stat “HTTP 5xx requests” over a range showing 55 differs from a Stat “HTTP 5xx/s” at the latest point showing 2.4. Responders need to know whether the measurement is a **windowed count** or an **instantaneous rate**.

### 17.4. Distinguish Reduce Modes When Rendering

A Time series can contain 100 points; a Stat using Reduce **Last**, **Mean**, **Max**, or **Total** conveys completely different meanings. If you want “Max HTTP 5xx/s over 1h,” title it precisely rather than just writing “HTTP 5xx.”

## 18. Step-by-Step Result Verification

When Group by or calculations yield surprising numbers:

1. **State the business question:** total requests, request-weighted mean latency, or series count?
2. **Freeze time range and variables:** avoid comparing shifting data while debugging.
3. **Check data source UID/tenant:** is the backend querying the right environment?
4. **Inspect input frames:** field list, types, labels, and row/series counts.
5. **Check Group by keys:** did you retain required service, route, cluster, and environment?
6. **Check aggregation functions:** are Total, Mean, Count placed on the right fields and counting the right things?
7. **Check order:** Group before Calculate for weighted ratios; Filter after aggregation when filtering by totals.
8. **Temporarily disable suspect transformations** in a test panel if supported; compare input/output and re-enable.
9. **Calculate one sample group by hand:** e.g., checkout 55/2,600 ≈ 2.115%.
10. **Cross-check in Explore:** run an equivalent backend query for verification.
11. **Check field options:** do units, overrides, and thresholds interpret values accurately?
12. **Check No data:** are 0, null, absent series, and query error separated?
13. **Save/read back:** in an editable dashboard or provisioning source.

### 18.1. Query Inspector Cannot Replace Calculation Verification

Query inspector shows interpolated requests, responses, errors, timings, and data frames per plugin support. However, when Group by runs **after the backend returns data**, query inspector will not catch downstream calculation mistakes. You need both **transformation input/output inspection** and an independent calculation check.

### 18.2. Always Restore Temporarily Disabled Transformations

Disabling Group by temporarily brings back every pod/route row, and downstream Calculate steps will no longer find the Total column. That is a schema dependency effect, **not the backend losing metrics**.

Disable a step, record observations, then re-enable or intentionally revise the logic. Never save a production dashboard with a step accidentally left disabled.

### 18.3. When Multiple Users View the Same Dashboard

A provisioned or shared dashboard must stay consistent. Use a lab/sandbox copy for schema-breaking tests, and conduct reviews before altering grouping logic that affects linked panels or data links.

## 19. Performance Optimization and Data Granularity

Group by in Grafana does not reduce the number of series/rows **the backend had to scan and return**. For large datasets, evaluate aggregating at the source or creating recording rules/metrics per team workflow.

### 19.1. Three Factors That Make Grouping Expensive

- **Group cardinality:** 20 services × 100 routes × 500 instances creates massive group counts.
- **Time range/resolution:** 7 days at a fine query step produces far more points than 15 minutes.
- **Query/panel count:** dashboards with repeated rows or `All` selections multiply query executions.

### 19.2. Choose Just Enough Grouping Key Granularity

If the goal is throughput **by service**, do not retain `pod` or `request_id`. To track down a faulty instance, drill down into a detail dashboard or Explore after spotting the anomalous service.

Never use dynamic per-request, per-user, or trace-ID labels for Group by on an overview dashboard: cardinality explodes and introduces privacy risks.

### 19.3. Separate Overview from Investigation

~~~mermaid
flowchart LR
    A["Overview: sum/rate by service"] --> B["Top anomalous services"]
    B --> C["Details: route + instance"]
    C --> D["Explore Prometheus: raw query"]
    D --> E["Loki logs by scope/time range"]
    E --> F["Tempo trace when trace ID exists"]
~~~

Overview dashboards should keep group counts moderate with clear legends/units; detail views can scope to one service and more labels. Never cram every series across an entire organization into one giant Table.

### 19.4. What to Measure

| Sign | Check |
| --- | --- |
| Panel loads slowly when All is selected | Series count and query duration in Query inspector |
| Group by consumes excessive resources | Row/frame counts before and after transformation |
| Data loses resolution | Time range, query step, Min interval, Max data points |
| Timeouts in Loki | Stream selector, time window, log volume |
| Join bloats row counts | Check uniqueness/cardinality of keys on each side |
| Stat lacks value | No data, null, reducer, query errors |

## 20. Permissions, Provisioning, and Maintainability

### 20.1. Right Numbers with Wrong Permissions Are Still Unacceptable

A Table grouped by service can still expose unauthorized data if the backend returns it. **Transformations do not replace access control.**

Verify:

- Dashboard/folder RBAC.
- Data source query permissions.
- Tenant or policy enforcement in Prometheus/Loki/Tempo/compatible backends.
- Never place tokens, credentials, or sensitive info inside fields, links, or dashboard titles.

### 20.2. Provisioning and Dashboard-as-Code

When dashboards are managed via JSON/provisioning:

- Make query/group-key/transformation edits in the **team-managed configuration source**.
- Review changes converting `sum by (service, route)` to `sum by (service)` because they may strip an investigative dimension.
- Check field names after Group by: Data links and overrides may still reference old names.
- Test under Viewer permissions and target environment data source UIDs.
- Never assume UI edits survive provisioning syncs.

### 20.3. Conceptual Configuration Snippet

Dashboards can store transformations inside panel JSON. Exact config depends on version/plugin; **never copy a simplified snippet straight into production**:

~~~json
{
  "transformations": [
    {
      "id": "groupBy",
      "options": {
        "fields": {
          "service": { "operation": "groupby" },
          "requests": {
            "operation": "aggregate",
            "aggregations": ["sum"]
          }
        }
      }
    }
  ]
}
~~~

This snippet merely illustrates grouping on a field and choosing an aggregate; calculation IDs, `options` structure, or ordering can differ. Build a panel in your target Grafana version, **export the actual JSON**, and review it.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Count pod-aggregated rows and call it request count | Completely wrong unit | Use counter/`increase` to count requests |
| Average per-pod error ratios as service error ratio | Small pods weigh as much as large pods | Sum errors, sum requests, then divide |
| Average per-instance p95s | No valid overall percentile | Aggregate histograms/distributions properly |
| Sum rate points over time as request count | Wrong unit | Use `increase` or proper integration |
| Group solely by route across multiple services | Merges same-named routes | Keep `service + route` or scope query |
| Group by service while forgetting environment | Mixes production and staging | Keep `environment` or filter at source |
| Many-to-many join followed by Sum | Multiplies values and double-counts | Aggregate to proper keys before Join |
| Count log lines and call them failed requests | One request emits multiple logs | Name accurately; cross-check HTTP metrics |
| Count trace rows and call it total traffic | Sampling/search limits | Use semantically clear metrics |
| Filter 5xx before Group when filtering total 5xx | Drops small groups contributing to total | Group/Total first, Filter after |
| Organize hides denominator field before Calculate | Ratio breaks or turns null | Keep calculation fields until the end |
| View only final output without inspecting inputs | Cannot pinpoint faulty step | Debug each transformation |
| Group time series by service and drop Time | Loses timeline | Keep Time dimension or aggregate at backend |
| Change unit instead of fixing formula | Underlying data remains wrong | Check operands and value scale |
| Treat post-Join null as 0 | Masks missing data | Verify missing series and policy |
| Assume All picks only services in current environment | Query may match outside scope | Check parent filters and interpolation |
| Assume Grafana Group by reduces backend load | Backend still returns bulk data | Aggregate/filter in query when appropriate |
| Mistake threshold color for alerting | No proactive notifications | Design independent alert rules |
| Use UI hide to block sensitive data | Not secure | Enforce backend/tenant permissions |
| Forget to restore disabled transformation after testing | Saves broken dashboard | Inspect full chain and Save/reload |

## 22. Investigation Scenario: Payment Has Fewer Errors Yet a Higher Ratio

**Hypothetical scenario:** Over the same 30-minute window, checkout has 2,600 requests and 55 HTTP 5xx; payment has 500 requests and 30 HTTP 5xx.

### Step 1 — Totals Grouped by Service

| Service | Requests | HTTP 5xx |
| --- | ---: | ---: |
| checkout | 2,600 | 55 |
| payment | 500 | 30 |

**Absolute error count:** checkout exceeds payment (55 vs. 30). This helps gauge total failed requests in the interval.

### Step 2 — Compute Weighted Ratio

~~~text
checkout: 55 / 2600 × 100 ≈ 2.115%
payment:  30 / 500  × 100 = 6.0%
~~~

**Error ratio:** payment exceeds checkout. A dashboard showing only Total can overlook a severely degraded small group; one showing only ratios can overlook a high-volume group.

### Step 3 — Check Count

Row count in raw data is checkout 4, payment 2. This figure **does not mean payment received only two requests**; it means the input table recorded two route/pod combinations for payment.

### Step 4 — Narrow Down by Route

Grouping by `service + route` reveals:

~~~text
checkout /cart    20 HTTP 5xx on 2000 requests → 1.0%
checkout /pay     35 HTTP 5xx on  600 requests → ≈5.83%
payment  /charge  30 HTTP 5xx on  500 requests → 6.0%
~~~

Investigating checkout, `/pay` shows a higher error ratio than `/cart` despite lower traffic. That guides responders toward checking the payment dependency, though it is not yet enough evidence to declare root cause.

### Step 5 — Correlate Timeline and Logs/Traces

Open Prometheus Time series by service/route to see when errors started climbing. Use Explore Loki to search checkout/payment logs over the same time range; if logs contain trace IDs, open Tempo. Never treat log count or trace search count as failed request count without a proven measurement relationship.

### Step 6 — Record Conclusions and Boundaries

Document:

- The 30-minute window and absolute time range for reproducibility.
- Environment, data source UID, and selected variables.
- Definitions of `http_5xx` and denominator requests.
- Grouping key `service, route`.
- Any deduplication, missing series, sampling, or log/trace data limits.

Appropriate conclusion: **“Checkout has more absolute HTTP 5xx errors, while payment has a higher HTTP 5xx ratio within the observed telemetry set; compare timelines and dependencies to determine impact and cause.”**

## 23. Hands-On Lab

**Prerequisites:** Lab Grafana instance, edit access to a test dashboard, Prometheus metrics backend or compatible source. Loki and Tempo are used if configured, populated, and authorized. Never mark PASS for steps that could not be executed.

### Part A — Hand Calculation from Sample Table

1. Use the six rows from Section 3 as input.
2. Compute Total requests and Total HTTP 5xx by service.
3. Compute Totals by `service + route`.
4. Count rows belonging to each service; distinguish row count from distinct pod count and request count.
5. Compute mean latency by dividing total latency by total latency samples.
6. Compute error rate via Total 5xx / Total requests, and compare with the Mean of per-pod ratios.
7. Explain why two p95 values cannot be averaged to yield an overall p95.

### Part B — Group By in Grafana

8. Use an appropriate lab data source to produce a table shaped `service, route, pod, requests, http_5xx`.
9. Open the panel editor and check input fields via Table view/Inspect.
10. Add the **Group by** transformation and choose `service` as the key.
11. Pick Total for requests and http_5xx, and add Count on an appropriate field to count observed rows.
12. Verify output against hand calculations before building visualizations.
13. Change the key to `service + route` and note how row counts and values change.
14. Add Add field from calculation for `100 × 5xx/requests`, testing null and zero-denominator cases.
15. Use Organize fields and field overrides to set proper names and units.
16. Try Filtering after Group to retain only services exceeding an illustrative error-rate threshold; make sure the title states it is a subset.

### Part C — Backend Cross-Check

17. In Prometheus Explore, run `sum by (service)(rate(http_requests_total{...}[5m]))` with real labels.
18. Run an `increase` query over the selected window and compare **count** against **rate**.
19. Run `avg by (service)` on a meaningful gauge; explain why it is a series mean rather than a request mean.
20. Run `count by (service)` on a suitable series set; explain what series it counts.
21. If using a multi-value query variable, check `${service:regex}` and the interpolated query after choosing two services and All.

### Part D — Logs and Traces

22. In Loki, use `count_over_time` to count ERROR log lines by service over a short window; note units and any sampling/ingestion constraints.
23. If a log Table has multiple rows sharing a trace ID, test row Count vs. distinct IDs with supported tools and compare.
24. If Tempo is available, look up a real trace and inspect span details; never use search result Count as production request count.
25. Test drilling down from a service/route group to Explore preserving the same time range and environment.

### Part E — Debugging and Acceptance

26. Temporarily disable Group by in the test panel and verify detailed rows reappear.
27. Re-enable Group by; swap Filter order to observe how output changes.
28. Test a service lacking a 5xx series and a null field.
29. Inspect Query inspector: Ref ID, UID, time range, step, labels, and errors.
30. Save the dashboard and reopen under Viewer permissions; confirm table, names, units, and links remain intact.

### Lab Evaluation Table

| Criterion | Required Evidence | Record |
| --- | --- | --- |
| Group keys | Distinguishes `service` and `service + route` | PASS / FAIL / NOT TESTED |
| Total | Request/5xx totals match hand calculations | PASS / FAIL / NOT TESTED |
| Mean | Properly weights by latency samples | PASS / FAIL / NOT TESTED |
| Count | Clarifies whether counting rows, samples, or series | PASS / FAIL / NOT TESTED |
| Error rate | Ratio computed from summed numerator/denominator | PASS / FAIL / NOT TESTED |
| Join | Does not drop or multiply rows unintentionally | PASS / FAIL / NOT TESTED |
| Null/No data | Never coerced to 0 without basis | PASS / FAIL / NOT TESTED |
| Prometheus | Distinguishes `rate` and `increase` | PASS / FAIL / NOT TESTED |
| Loki/Tempo | Counts not mistaken for request counts | PASS / FAIL / NOT TESTED |
| Performance | Checked row/series counts and query duration | PASS / FAIL / NOT TESTED |
| Save/reload | Final configuration holds after reopening | PASS / FAIL / NOT TESTED |

## 24. Self-Assessment Questions

### Question 1

A service has 4 pod/route rows and 2,600 requests. If Group by service and Count on the `pod` column outputs 4, what does 4 represent?

**Hint:** Count of pod rows/values entering the calculation, not total requests and not necessarily distinct pods.

### Question 2

Two instances have 100 and 900 latency samples, with means of 100 ms and 300 ms respectively. What is the mean latency across all samples?

**Hint:** `(100×100 + 900×300) / 1000 = 280 ms`; not 200 ms.

### Question 3

Checkout has 55 HTTP 5xx out of 2,600 requests. Why is the Mean of the four pod ratios 4.25% while the true per-request error rate is about 2.115%?

**Hint:** Each pod/route carries different traffic volume. Overall ratio must divide total errors by total requests.

### Question 4

A Bar chart runs `sum by (service)(rate(...))` yet has title “Total requests in 1 hour.” Are the unit and title accurate?

**Hint:** No. `rate` is requests/s; counting requests over a window requires `increase` or an appropriately defined counter calculation.

### Question 5

Inner join drops inventory from the table because Query B lacks rows for it. Can you conclude inventory has zero requests?

**Hint:** No. Inspect Query A and join keys, then decide on outer join/nulls or adjust the Table's purpose.

### Question 6

A LogQL Count returns 1,500 ERROR lines. Can the dashboard state “1,500 failed HTTP requests”?

**Hint:** No, unless proven each line maps uniquely 1:1 to one failed request and data is complete. By default, those are log lines.

### Question 7

A Tempo query finds 40 traces while a large share of requests are unsampled. Can 40 be used as checkout traffic?

**Hint:** No. Use properly defined request metrics/metrics pipelines and verify sampling.

### Question 8

When do you pick Group by + Total first and then Add field from calculation? When is a simple mean valid?

**Hint:** Ratios from numerator/denominator totals require summing first and dividing second; simple Mean applies when every observation carries equal weight for the question asked.

## 25. Pre-Save Checklist

- [ ] Clearly defined whether the question asks for a total, average, or count, along with observation units.
- [ ] Grouping key keeps required service, route, environment, cluster, or Time dimensions.
- [ ] High-cardinality dynamic labels are not used for Group by on overview dashboards.
- [ ] Total only adds additive quantities without double-counting.
- [ ] Never summed requests/s points over time and labeled them total requests.
- [ ] Mean never averages averages or percentiles without valid mathematical basis.
- [ ] Overall error ratio is computed from **total errors / total requests** in the same scope.
- [ ] Count is accurately labeled as rows, series, samples, logs, or distinct entities.
- [ ] Join keys and modes are verified before aggregating post-Join.
- [ ] Group/Calculate/Filter/Organize are ordered accurately for the goal.
- [ ] Null, zero, absent series, NaN, and query errors are distinguished.
- [ ] Units, display names, thresholds, and legends reflect actual calculations.
- [ ] Query step and time range are verified when a time dimension is present.
- [ ] Transformation inputs/outputs and Explore have been cross-checked as needed.
- [ ] Incomplete logs/traces are not aggregated into misleading request KPIs.
- [ ] Series/row counts and query durations remain acceptable under Multi-value or All selections.
- [ ] Backend/tenant permissions, data source UIDs, and environments are verified.
- [ ] Provisioned dashboards are edited at their managed source.
- [ ] Saved/reloaded and recorded PASS/FAIL/NOT TESTED for unchecked cases.

## 26. Key Takeaways

**Grouping turns granular observations into answers by service, route, cluster, or other meaningful dimensions.** Yet **Total**, **Mean**, and **Count** are accurate only when you know **which quantity is summed, which entities are averaged, and what elements are counted**. A row Count is not request count; a Mean of percentages is not overall traffic ratio; a Total of requests/s samples is not request volume.

In Grafana, place aggregations in the Prometheus/Loki backend when accurate and efficient; use the Group by transformation, Join, and Add field from calculation when normalizing small tables or combining existing datasets. Always choose grouping keys and transformation order deliberately, verify numbers by hand, distinguish null from 0, and keep time ranges and units crystal clear. Aggregated results are the **starting point for investigation**, not root cause: when anomalies appear, open Explore to compare metrics, logs, and traces for the same service, environment, and timestamp.
