# Resolution, data retention, and time-based rollup

A CPU spike can be clearly visible when viewing 15 minutes yet nearly disappear when viewing one week. That is not enough to conclude data was deleted. The graph may be grouping many points into a large bucket and taking the average.

Conversely, narrowing a graph down to one second will not create one-second measurements if the source only records state less frequently. To read history accurately, separate source resolution, submission interval, how long data remains retained, and how the query aggregates over time.

## 1. Distinct time concepts

| Concept | Question |
|---|---|
| Source measurement cycle | How often does the source actually observe or emit samples? |
| Aggregation or submission interval | On what interval are samples batched and exported? |
| Available data resolution | Down to what granularity can that data type be queried? |
| Rollup interval | How long of a bucket does each displayed point represent? |
| Retention | How long is data kept and queryable? |
| Refresh frequency | How often does the UI update results? |

These intervals can differ. A page refreshing frequently does not prove the source measures just as frequently.

Datadog publishes information on collection intervals and minimum resolution by source. Do not apply a single value across Agent metrics, trace metrics, and all other data types. [Datadog Data Collection and Resolution](https://docs.datadoghq.com/extend/guide/data-collection-resolution/)

## 2. Resolution starts with the measurement contract

### 2.1. Gauges can miss fluctuations between samples

Suppose a CPU gauge is captured at:

```text
09:00:00 -> 10%
09:00:15 -> 10%
```

In the time between the two samples, there may have been a brief surge that the measurement did not capture.

A query taking the max of those two points can still only return the max of the recorded data. It does not fully know every value that existed between the two timestamps.

This is a measurement limitation, distinct from a graph intentionally smoothing available data.

### 2.2. Interval counts have different limits

If an application counts every event and sends an interval total, a short burst can still be reflected in the total. However, you do not necessarily know the exact timestamp of each individual event within that interval.

Thus, a "long submission interval" does not have the same consequence for every type:

| Measurement method | Information potentially kept | Information potentially missing |
|---|---|---|
| State-capturing gauge | State at measurement times | Fluctuations between measurements |
| In-interval event count | Total events of the interval | Timestamp of individual events |
| Interval-representing rate | Intensity per interval and source contract | Variation details inside the interval |
| Properly recorded distribution | Distribution characteristics of received samples | Unrecorded or unsent source samples |

You cannot use a rollup formula to recover information the source never provided.

## 3. Rollup is aggregation over time

Rollup groups points into buckets and applies an aggregation such as `avg`, `min`, `max`, or `sum` per the appropriate type.

For example, within one minute there are six evenly spaced gauge samples:

| Sample position | CPU |
|---|---:|
| 1 | 10% |
| 2 | 10% |
| 3 | 90% |
| 4 | 10% |
| 5 | 10% |
| 6 | 10% |

A one-minute bucket can produce:

```text
avg = (10 + 10 + 90 + 10 + 10 + 10) / 6 ≈ 23.33%
max = 90%
min = 10%
```

All three results are valid for the given samples, yet answer different questions.

- `avg` indicates the average level of samples in the bucket.
- `max` preserves the highest observed value.
- `min` preserves the lowest observed value.

`max` does not tell how long CPU stayed at 90%. `avg` also does not prove there was never a 90% spike.

## 4. Automatic rollup and custom rollup in Datadog

Datadog aggregates data to limit the number of points to render. The default interval depends on the viewing range and visualization. You can use `rollup` to choose the aggregation method and interval, though custom intervals must obey query limits. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

For a verified host:

```text
avg:system.cpu.user{host:learning-lab-01}.rollup(avg,60)
```

requests the average over 60-second buckets.

To see the maximum value over time within the bucket:

```text
avg:system.cpu.user{host:learning-lab-01}.rollup(max,60)
```

Here, pinning a single host focuses on differences over time. In a multi-host query, cross-source aggregation also affects the result.

### 4.1. Two places where aggregation occurs

```text
avg:<metric>{scope}.rollup(max,60)
```

does not mean there is only one single `max` operation.

Read separately:

- Scope and aggregation across source series.
- Aggregation of points over time.
- Grouping dimensions if present.

If you are asking "which host had the highest peak?", averaging multiple hosts before inspecting the graph can hide the anomalous host.

### 4.2. Smaller intervals do not create extra samples

Setting a 1-second rollup does not turn a sparse source into complete per-second data. Queries remain subject to platform limits and source data.

If a graph has more points than expected from your sample count, check whether interpolation or presentation behavior is involved.

## 5. Retention differs from display resolution

Retention answers how long data remains available. Rollup answers how the query groups data.

According to Datadog's default table at the time of writing, Metrics retain tags and values for 15 months. Other data types such as logs and spans have their own policies. In real designs, verify the data types and applicable terms for your organization against current documentation. [Data Retention Periods](https://docs.datadoghq.com/data_security/data_retention_periods/)

Do not draw the following conclusions solely from a graph's shape:

- A smoother one-week line means all granular points were deleted.
- Retained metrics mean raw logs or individual traces are also still retained.
- A saved dashboard means its underlying data is kept forever.
- A historical query returning no results means retention has definitely expired.

### 5.1. Source data and derived data can have different lifecycles

A metric generated from logs or traces may still be queryable when individual source events are no longer within their corresponding retention scope.

Metrics show trends or aggregates, yet cannot reconstruct full lost event payloads, requests, or error messages.

If there is a need to investigate a specific event long afterward, design suitable data types and retention mechanisms up front.

### 5.2. Saving a dashboard does not save a copy of every point

A dashboard mainly saves view configuration and queries. When reopened, data depends on what remains available for that time and scope.

Screenshots can preserve visual evidence at viewing time, yet do not replace a complete dataset if you need to re-analyze with a different calculation.

## 6. Historical resolution and nested queries

Do not apply a simplistic rule that "old data only exists at a single fixed resolution".

Datadog provides nested queries to apply multiple aggregation layers and support higher-resolution historical views per supported capabilities. [Nested Queries](https://docs.datadoghq.com/metrics/nested_queries/)

When inspecting an older anomaly:

1. Identify the metric and absolute range.
2. Narrow down around the timestamp to investigate.
3. Check the current rollup and type.
4. Check supported query capabilities.
5. Cross-check against other still-available data.
6. Note limits on what can be concluded.

Nested queries do not generate source samples that were never emitted. They change how available data is worked with, without bypassing the limits of the original measurement.

## 7. Count and rate when changing buckets

Suppose a source has a steady rate of 2 requests/second and data is complete per contract:

```text
10 seconds -> 20 requests
60 seconds -> 120 requests
```

The per-bucket count form will have larger values when buckets are longer, even though the rate is unchanged.

Example viewing per-bucket volume for a properly submitted metric:

```text
sum:learning.requests.completed{env:staging}.as_count().rollup(sum,60)
```

Before using it, verify type and submission path. `as_count` and `as_rate` behave depending on type and metadata; they are not a way to fix every metric into the right meaning. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

### 7.1. A burst can be smoothed out in a rate

Suppose counts across six 10-second intervals are:

```text
2, 2, 20, 2, 2, 2
```

The one-minute total is 30 events, corresponding to an overall rate of 0.5/second. Yet the interval with 20 events had a rate of 2/second.

A one-minute query works well for overall traffic, yet does not fully describe the intensity of the 10-second burst.

Choose resolution based on the question rather than keeping one graph for every need.

### 7.2. Event total and point count are two different quantities

If each point holds the count for an interval, summing the counts differs from counting the number of points.

Having six points does not mean there were only six requests. Conversely, summing gauge snapshots does not turn into an event count.

## 8. Fixed buckets and sliding windows

### 8.1. Fixed buckets

Data is divided into bounded intervals. An event near a boundary can fall into a different bucket than an event right before it.

### 8.2. Sliding windows

A calculation may use data within the most recent interval relative to each timestamp. This helps view near-real-time behavior, yet causes consecutive windows to overlap.

Therefore, do not arbitrarily sum the results of multiple sliding windows to compute a long-term total: the same data can be reused.

### 8.3. Timestamps must be explicit

When sharing results, record:

- Start and end times.
- Timezone.
- Bucket length.
- Aggregation method.
- Which intervals are incomplete.
- Whether the query uses a sliding window.

A label like "today" also requires specifying which timezone defines the day.

## 9. Incomplete final bucket

When viewing up to the present moment, the latest bucket may not have complete data yet.

For example, a one-minute bucket is only 10 seconds in. Having fewer events than the previous bucket is not yet proof that traffic dropped.

Check:

- Has the bucket completed?
- Is data arriving late?
- Does the query present count or rate?
- Is there an adjustment for incomplete intervals?

Do not extrapolate missing data into a forecast without stating assumptions. The first part of a minute is not guaranteed to represent the rest.

## 10. Interpolation and gaps

Interpolation can generate query-time values between samples per the applied mechanism and options. It helps when working with unaligned series, yet is not a new measurement from the source. [Interpolation and the Fill Modifier](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/)

Three situations to distinguish:

| Situation | Meaning |
|---|---|
| A measured point equal to 0 | Source reported value 0 per contract |
| No point | No new evidence yet in that scope |
| Interpolated or filled value | Query generated a representation per configuration |

A continuous line does not prove the source emits continuously. When verifying freshness or investigating telemetry loss, inspect timestamps and fill behavior.

Conversely, a gap does not prove the infrastructure source went down; the collection or processing path may have hit an issue.

## 11. Rollup in monitors must be reviewed separately

An observation chart and a monitor with an evaluation schedule are not the same mechanism.

A fixed rollup may not align with monitor window boundaries. When evaluating over an incomplete bucket, results can lack data or differ from expectations. Datadog documentation recommends avoiding unnecessary rollups in monitors and checking evaluation delay when using them. [Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

### Example

A monitor evaluates a short window yet the query uses a long bucket. There may not yet be enough complete buckets to satisfy the chosen evaluation mode.

Do not fix this by arbitrarily lowering thresholds. Cross-check:

- Source collection interval.
- Data latency.
- Rollup.
- Evaluation window.
- Data sufficiency options.
- Missing-data policy.

A dashboard showing numbers does not prove a monitor uses the exact same aggregation.

## 12. Procedure for investigating a "disappeared" spike

Suppose a CPU spike appears in an on-call shift screenshot yet is unclear on a one-week chart.

### Step 1: Fix the same scope and range

Select the exact same host, metric, timezone, and timestamp. Do not compare two screenshots with different filters.

### Step 2: Narrow the time window

Open a short range surrounding the anomaly. Check point counts and timestamps.

### Step 3: Compare avg vs max over time

If `max` retains the spike while `avg` is low, the aggregation effect is explained. You still need to know whether the spike appeared in a single sample or lasted longer.

### Step 4: Inspect cross-source aggregation

If multiple hosts are combined, split by host or suitable dimension to see if an anomalous source was masked by averaging.

### Step 5: Cross-check data types

If you need to explain a specific request, look for logs or traces within the still-available scope. Resource metrics do not reconstruct request contents on their own.

### Step 6: Identify limits

Document what was observed, what was aggregated at query time, and what was absent from source data. Do not blame every limit on retention.

## 13. Choosing resolution by goal

| Goal | What to prioritize |
|---|---|
| Verify a newly emitting source | Fresh points, short range, and right context |
| Investigate a short burst | Range near timestamp, detail level, and matching aggregation |
| Compare deployments | Both sides of the change mark and same scope |
| View long-term trends | Stable aggregation, units, and seasonality |
| Report total events | Right type, clear window, non-duplicate volume |
| Set monitor thresholds | Evaluation window matching source rate and latency |
| Historical investigation | Retained data types and corresponding query capabilities |

Increasing collection frequency can consume more resources and data, yet does not automatically answer every question better. Choose signals and granularity according to the phenomenon you need to observe.

Also keep submission interval metadata accurate to the source, rather than changing it just to make a graph show more points.

## 14. Hands-on exercise

### Requirement 1: Build a time map

Pick an assigned metric and record its source cycle, submission interval if known, applicable retention scope, viewing range, and active rollup.

If an item is unknown, record it as unconfirmed rather than guessing from the chart line.

### Requirement 2: Compare three aggregations

With a suitable gauge, fix the source and time range. Compare `avg`, `max`, and `min` over a chosen bucket. Explain each result.

### Requirement 3: Change the viewing range

View the same metric over a shorter and a longer range. Record how rollup or granularity changes and how that affects conclusions.

### Requirement 4: Inspect count/rate

With a metric having a clear contract, view both per-bucket volume and per-second form. Do not mistake taller count bars for higher traffic when buckets are longer.

### Requirement 5: Identify limits

Identify a question that cannot be answered from the current metric, such as the exact timestamp of each individual request. State what other data type is needed.

### Requirement 6: Record evidence

Report:

```text
Metric, type, and source:
Time range and timezone:
Confirmed source cycle or submission interval:
Query and filters:
Rollup and aggregations:
Gap-handling behavior:
Applicable retention:
Observed results:
Conclusion limits:
```

## 15. Knowledge self-check

1. How do measurement cycle, submission interval, rollup, and refresh differ?
2. Why does a one-second rollup not create one-second source data?
3. What different information do a bucket's `avg` and `max` retain?
4. Is a smooth historical line enough proof that granular points were deleted?
5. Does metric retention guarantee raw logs and traces are still available?
6. Why does a per-bucket count increase when the bucket is longer even if the rate stays constant?
7. Can overlapping sliding windows be summed to compute a total?
8. Why can the final bucket be lower than completed buckets?
9. How does an interpolated value differ from a newly measured point?
10. In what ways can rollup cause a monitor to differ from a dashboard?

Resolution and retention are only meaningful when placed alongside the source contract and query behavior. Keeping the time layers clear helps you distinguish a real fluctuation, an aggregation effect, and a data limit when observing Datadog.