# Time Aggregation and Rollup Selection

A graph viewed over 15 minutes may show a sharp spike, yet when expanded to one day the line becomes flatter. This does not necessarily mean the data changed. Source points may have been aggregated into larger time intervals so the graph can display the entire long window.

**Rollup** involves grouping data over time and applying an appropriate aggregation. Choosing the interval together with the aggregation determines whether you are looking at an average level, a peak, a total count, or another statistic.

This lesson explains time aggregation in Datadog, distinguishes it from cross-source aggregation, and shows how to preserve correct semantics when data is gauge, count, rate, or distribution. Numerical sets in the lesson are for illustrative calculation, not descriptions of defaults for all queries.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish time aggregation from space aggregation.
- Explain how rollup width affects point count and graph shape.
- Choose avg, max, min, or sum based on the quantity being measured.
- Identify semantically incorrect summing of gauges or rates.
- Distinguish fixed buckets from sliding windows.
- Explain the effects of incomplete buckets, late data, and missing points.
- Verify rollups in dashboards and monitors against the operational question.

You should understand metric types, tags, and units. You do not need to modify production queries to do the exercises.

## 2. Two Aggregation Axes to Separate

### Cross-Source Aggregation: Space Aggregation

Multiple hosts or instances can emit the same metric name with different tags. Space aggregation combines series according to the selected groups.

Example:

```text
avg:lab.queue_depth{env:lab}
```

The `avg:` part specifies how sources matching the query are combined, according to the relevant semantics and groups.

If you add grouping:

```text
avg:lab.queue_depth{env:lab} by {service}
```

You view each service group instead of one combined aggregate set.

### Aggregation Over Time: Time Aggregation

One series has multiple samples within an interval. Time aggregation groups samples into time buckets to return fewer points or a quantity suitable for that interval.

Gauge example:

```text
avg:lab.queue_depth{env:lab}.rollup(avg,60)
```

The `.rollup(avg,60)` part requests time aggregation by avg with a 60-second interval within supported bounds. The leading `avg:` and the `avg` inside rollup play different roles.

Do not read one word `avg` and ignore the other axis. You must know which sources are being combined and over which interval they are being aggregated.

## 3. What Does Rollup Do to Samples?

Suppose a gauge has six samples in one minute, with scope and conditions already defined:

```text
10, 10, 10, 100, 10, 10
```

The aggregations yield:

| Operation | Result | Conceptual question |
| --- | --- | --- |
| Avg | 25 | What is the average level of the samples under consideration? |
| Max | 100 | What is the largest value observed? |
| Min | 10 | What is the smallest value observed? |
| Sum | 150 | What is the arithmetic sum of the sample values? |

If the gauge is queue depth, 150 does not mean 150 jobs entered the queue. You summed multiple snapshots of a state.

If you only look at avg 25, you might miss the peak of 100. If you only look at max 100, you do not yet know how long the peak lasted or what level it stayed at most of the time.

Choose the aggregation based on the question, not on which plotted line looks clearest.

## 4. Choosing Aggregation by Quantity

| Quantity | Potentially suitable operation | What to avoid |
| --- | --- | --- |
| Queue depth, CPU, memory | Avg to see baseline; max to see peaks; other choices as needed | Calling the sum of snapshots the amount of work or resource consumed |
| Count in non-overlapping intervals | Sum to see total count by scope | Summing overlapping windows |
| Rate per second | Aggregation or conversion to count suited to time | Summing rate values while ignoring interval length |
| Latency distribution | Supported distribution aggregation | Averaging local P95s and calling it the whole-window P95 |
| Latest value | Representation matching a latest-state goal | Using it as a certain representative of the entire interval |

A metric may require multiple views. A dashboard with avg and max side by side can help separate baseline from peaks, provided scope and units are clearly stated.

### Sample Avg Is Not Always Time-Weighted Average

If samples are emitted unevenly, a period of dense emission can contribute more samples. Do not assume the arithmetic average of samples equals the time-weighted average of a continuous state.

Sampling behavior, interpolation, and rollup affect the calculation. If the question requires area over time or consumption volume, use a method suited to the unit and source data.

## 5. Gauge Query Examples with Explicit Rollup

View per-minute average level:

```text
avg:lab.queue_depth{env:lab,service:checkout-worker}.rollup(avg,60)
```

View per-minute observed peak across the matching source set:

```text
max:lab.queue_depth{env:lab,service:checkout-worker}.rollup(max,60)
```

These queries differ in both source combination and time aggregation. When you want to change only one factor to compare, keep the rest constant and read the resulting semantics carefully.

The metric name is illustrative. Verify it is actually a gauge, has the expected tags, and is not duplicated across collectors before using sum.

### Units After Rollup Still Need Explanation

Avg or max of queue depth still represents item count in the corresponding way. The sum of snapshots has units like "sum of item-count samples", not automatically unique jobs.

A per-minute max CPU line reflects the observed and aggregated peak, and does not guarantee capturing every fluctuation occurring between source measurements.

## 6. Count and Rate Need Proper Aggregation

Suppose data represents a steady 12 requests/second over one minute, complete by example assumption:

```text
Average rate: 12 requests/second.
Total in the minute: 12 × 60 = 720 requests.
```

If there are six rate values each equal to 12, summing the six numbers to 72 and calling that total requests would be wrong. Each value represents a time interval, not an independent count.

In Datadog, count/rate modifiers like `.as_count()` or `.as_rate()` have aggregation behavior tied to the corresponding metric type. Use the right type and check the rollup, rather than manually converting units with a fixed multiplier across every graph.

Example count query shape:

```text
sum:lab.requests{env:lab,service:checkout-api}.as_count()
```

When adding a rollup interval, check the configuration and syntax supported where you query and keep the aggregation consistent with quantity semantics. Do not apply a gauge avg rollup to a count without reading the data contract.

### Cumulative Counter Sources Need Prior Conversion

If a source reports a total since process start, time aggregation cannot fix submitting the wrong type. The collector needs to handle deltas and resets through an appropriate mechanism.

Do not sum cumulative snapshots and treat that as requests in the hour. Check the source type and pipeline before adjusting rollups.

## 7. Why Does a Long Viewing Window Change Resolution?

One series over 24 hours with a point every second has very many values. The platform and UI have limits or policies on point count, resolution, and historical data storage.

Datadog can perform automatic rollups depending on window, query type, and data capabilities. When expanding the viewing range, buckets can become larger and the plotted line changes.

Do not assume every metric type or every query mode shares the same automatic rules. Count/rate modifiers and distributions also have their own semantics.

### Smaller Requests Do Not Recreate Detailed Data

If available data or query mechanics only support coarser resolution, requesting a very short rollup does not restore samples that are no longer kept or not returned.

When investigating a spike, narrow the time range and check the actual resolution. Also know whether the source could measure that spike. Data not observed at the source cannot be created by zooming in.

### Do Not Conclude an Incident Disappeared Because the Line Is Flatter

A short surge can be smoothed out by avg over large buckets. Conversely, a max rollup can preserve a peak while making it hard for viewers to tell how long it lasted.

Record the rollup interval explicitly when sharing screenshots or comparing dashboards so readers do not equate two different resolutions.

## 8. Point Count Is a Query Estimate, Not a Metrics Bill

A simple estimate for one series:

```text
Approximate displayed points ≈ viewing window length / rollup interval.
```

For example, one day has 86,400 seconds:

| Rollup | Approximate points per series | With 120 displayed series |
| --- | --- | --- |
| 60 seconds | 1,440 | 172,800 |
| 300 seconds | 288 | 34,560 |

The numbers only illustrate scale. Reality also involves bucket boundaries, result limits, and how data is returned.

A larger rollup can reduce the points viewed or processed in a query, but it does not automatically remove tag combinations that were already collected. Do not use the point count on a graph as a formula for custom metrics billing.

If the goal is to reduce cardinality or ingestion volume, change the source or use an appropriate data management mechanism. Removing group-by or increasing rollup only changes how you view and does not necessarily solve upstream usage.

## 9. Fixed Buckets Differ from Sliding Windows

### Fixed Buckets

You can picture data divided into non-overlapping intervals along an aligned boundary:

```text
[10:00, 10:01)
[10:01, 10:02)
[10:02, 10:03)
```

This illustrates boundaries. When running real queries, check alignment, timezone, or calendar options if available; do not guess from axis label placement.

### Sliding Windows

Each point can aggregate data from the most recent interval, such as the 60 seconds before that point. Consecutive windows usually overlap.

```text
At 10:01:00: look at the last 60 seconds.
At 10:01:10: again look at the last 60 seconds.
```

The two results share a lot of data. Summing counts across all sliding windows can count the same event multiple times.

### Smoothing and Trade-offs

Sliding windows or smoothing functions help reveal trends, but can cause a sudden change to appear gradually or affect subsequent points.

Distinguish smoothing operations from changing source collection cadence. They do not create extra samples and do not fix a lossy pipeline.

## 10. Open Buckets and Late-Arriving Data

The last bucket of a graph may not have collected the full interval yet. The total in that bucket may be lower than completed buckets simply because time has not finished elapsing.

Suppose you view a one-minute bucket when only 10 seconds have passed. Accumulated requests from 10 seconds should not be compared directly against a full-minute total to conclude traffic dropped sharply.

Rate, avg, or other statistics have their own semantics, but you still need to check data volume and coverage.

### Data Can Arrive After Evaluation Time

When a sample has a timestamp belonging to an earlier bucket but arrives late, re-querying can change historical results depending on pipeline ingestion capabilities.

Distinguish:

- Time when the value was meaningful at the source.
- Time when the collector read it.
- Time when the data became available for querying.

Do not assume all late data is kept or that every earlier monitor decision is automatically re-evaluated. Check the behavior of the data type and monitor in use.

### When Comparing Before and After

Use intervals with comparable coverage, record absolute timestamps, and use the same resolution when possible. Avoid comparing a newly opened bucket with a complete bucket without noting it clearly.

## 11. Missing, Zero, and Interpolation Can Change Results

A bucket with no samples does not mean the quantity's value is 0. It could be no events, lost collection, delayed data, or a wrong tag filter.

For gauges, interpolation or holding values can make a plotted line look continuous. Values generated for display are not new measurements from the source.

When investigating gauge gaps, you can look at disabling fill accordingly, for example:

```text
avg:lab.queue_depth{env:lab}.fill(null)
```

The query is still subject to rollup and other aggregations. It does not guarantee returning every original raw sample.

### A Disappearing Source Changes the Aggregated Set

If averaging across hosts and a high-load host stops having data, the value can drop because the remaining source set changed. If stale samples are carried forward, the shape can look different again.

Check both the count of active reporting sources and workload lifecycle. A planned pod termination should not be interpreted the same way as unexpected telemetry loss.

## 12. Ratios: Aggregate Numerator and Denominator Before or After Division?

Two formulas can answer two different questions:

```text
Average of the ratios of each bucket.

Total errors across buckets / total requests across buckets.
```

Example:

| Bucket | Requests | Errors | Error rate |
| --- | --- | --- | --- |
| A | 1,000 | 10 | 1% |
| B | 10 | 5 | 50% |

The average of the two rates is 25.5%. The error rate across all requests is:

```text
(10 + 5) / (1,000 + 10) ≈ 1.49%.
```

If the question is the failed request rate over the entire window, the second formula fits the given data. You must keep the same source scope, window, and coverage for both numerator and denominator.

In Datadog, metric type, modifiers, and how a formula or monitor evaluates can affect aggregation order. Verify the final expression using a small set of numbers rather than just looking at a ratio line that seems plausible.

Zero or missing denominators also need explicit handling; do not force every case to a 0% ratio.

## 13. Percentiles Are Not a Gauge to Average Arbitrarily

If a metric is a P95 already computed locally per interval, an avg rollup of those P95 values is only the average of those P95s. It is not automatically the P95 of all requests over the larger interval.

A max rollup indicates the largest local P95 value observed within the scope, which is yet another question.

When you need a percentile of the combined set of requests, use distribution data and supported aggregations. Distributions have their own aggregation mechanics; do not mechanically apply every gauge aggregator parameter to this type.

Check the percentile source, tag set, observation count, and enabled configuration. If individual observations were lost due to prior aggregation, changing the query cannot recover the full dataset.

## 14. Rollup and Monitor Window Are Two Layers

Rollup determines how data is grouped over time in a query. The monitor window determines the data interval evaluated by the alert condition according to the monitor type's mechanics.

A monitor looking at the last few minutes can contain multiple rollup buckets. Choices of avg, sum, or max at each layer must align with the goal.

Before using an explicit rollup in a monitor, check:

- Do buckets align properly with the evaluation window?
- Are there open buckets or data that regularly arrives late?
- How does the monitor type require or handle windows with insufficient data?
- Is the no-data behavior as expected?
- Is the threshold referring to an average, peak, or count?

An evaluation delay option, if supported, can help wait for more complete data while slowing reaction time. Do not use it to mask a frequently failing pipeline.

Do not treat a nice-looking query on a dashboard as proof that a monitor will react properly. You need to verify the monitor's data- and time-related states.

## 15. Procedure for Choosing a Rollup

1. Write down the question clearly: baseline, peak, total count, or percentile.
2. Check metric type, unit, and transformations from the source.
3. Determine the source set and groups to inspect.
4. Check collection cadence, available resolution, and typical latency.
5. Pick a rollup interval detailed enough for the question yet readable.
6. Choose the semantically correct aggregation.
7. Test on a short segment with known data, then expand the viewing window.
8. Cross-check the last bucket, missing points, interpolation, and late data.
9. If alerting, also verify the monitor window and evaluation rules.

There is no single rollup interval best for every service. A monthly trend view has a different goal from a few-minute incident investigation screen.

## 16. Query Documentation Template

```text
Operational question:
Metric / type / unit:
Selected sources and tags:
Result grouping:

Time range and timezone:
Source data cadence:
Cross-source aggregation:
Time rollup:
Fill / interpolation / modifier:

Is the last bucket complete?
Is there late data or missing sources?
One-sentence interpretation of the result:
Dependent monitors and windows if any:
```

The template helps others understand what a graph means and reproduce the view. Do not just send a screenshot without time range or resolution.

## 17. Thought Practice Exercises

A gauge has six samples in one minute:

```text
5, 5, 5, 80, 5, 5
```

Answer:

1. What are the avg, max, and sum of the sample set?
2. If this is queue depth, what does each result say and what does it not say?
3. Why can avg hide an interesting peak?
4. If a very short spike occurs between two source measurements, can changing the rollup recreate it?

Next, a per-minute count graph has an open last bucket only 10 seconds in:

5. Why should you not compare the current sum with a full minute without noting context?
6. If samples arrive late, how might re-querying the old range change?
7. If you want to use it as a monitor, what time layers must you verify?

Your work is complete when you separate the source quantity, aggregation, coverage, and alerting goal.

## 18. Self-Check

1. How do the `avg:` at the start of a query and the `avg` inside `.rollup(avg,60)` differ in role?
2. Why is the sum of gauge snapshots not automatically total work?
3. When rate is a steady 12 requests/second for one minute, what is the total requests under complete-data assumptions?
4. Why can a long viewing window make peaks look lower?
5. Does a larger rollup automatically reduce collected cardinality?
6. How do fixed buckets differ from sliding windows?
7. Why can summing overlapping count windows double-count?
8. When does the average of ratios differ from the ratio of sums?
9. Why is an avg rollup of P95s not automatically the P95 of the larger window?

Answer using concrete data types, source sets, and time intervals. Rollup is useful when it preserves the question to be answered and makes clear what information has been aggregated away.