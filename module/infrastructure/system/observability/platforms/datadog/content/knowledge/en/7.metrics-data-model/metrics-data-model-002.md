# Distinguishing submission types from metric types in the UI

You send a counter via DogStatsD, yet the Datadog UI displays the type `RATE`. You send a histogram, yet find multiple metrics with different suffixes. A graph with the word "count" in its name is displaying events per second. These cases are not necessarily errors.

You need to separate **source data semantics**, **submission type**, **pipeline transformations**, **metric type stored and recognized in Datadog**, and **how the query displays the value**. They are related, but they are not the same concept.

This lesson focuses on reading those layers accurately to build meaningful dashboards and alerts. DogStatsD examples are used for illustration; metrics APIs and Agent checks have their own submission mechanisms, so you must verify the exact flow in use.

## 1. Learning objectives

After this lesson, you can:

- Distinguish submission types from metric types in the UI.
- Explain how a DogStatsD counter can be normalized into a rate.
- Read the relationship between a histogram and its generated metrics.
- Distinguish rate, count, gauge, and distribution based on observed data.
- Explain the purpose and limits of count or rate representations in queries.
- Identify misconfigured types, wrong units, or confused cumulative counters.
- Trace a metric from emission source to graph instead of relying on its name.

You should already know that a metric has a name, value, timestamp, and tags. The time windows in the examples are chosen for calculation, not as defaults for every Agent.

## 2. Five layers to read together

```mermaid
flowchart LR
    A[Source semantics] --> B[Client / check / API submission type]
    B --> C[Aggregation or conversion during collection]
    C --> D[Metric type in Datadog]
    D --> E[Query and presentation]
```

| Layer | Question | Example |
| --- | --- | --- |
| Source semantics | What does the number represent? | New events, current item count, total since process start |
| Submission type | How is the client sending it? | DogStatsD `c`, `g`, `h`, `d` or API type |
| Pipeline | How is the data transformed? | Summed over a window, last value kept, time-normalized |
| Type in Datadog | How does the platform recognize the data? | Gauge, rate, count, or distribution depending on the pipeline |
| Query | What value does the graph return? | Events/second, total in window, average, or percentile |

A metric name is not enough to replace these questions. A name containing `total` does not automatically make the data a semantically valid count. A unit labeled "request" does not turn a rate into the total requests across the entire viewed range.

## 3. Submission types are defined by the collection mechanism

DogStatsD represents the type in the payload. For example:

```text
lab.requests:1|c|#env:lab,service:type-demo
lab.queue_depth:12|g|#env:lab,service:type-demo
lab.duration_ms:250|h|#env:lab,service:type-demo
```

In the lines above:

- `c` is a counter sending an increment of event counts.
- `g` is a gauge sending a measured value.
- `h` is a histogram sending an observation to be aggregated via the histogram mechanism.

This is the syntax of the DogStatsD pipeline, not the schema of every Datadog metrics API.

Agent checks have their own collection methods. APIs may allow submitting count, rate, or other types according to the endpoint and corresponding schema. An option with the same name may not undergo the same normalization process across every source.

### Do not apply one channel's rules to every channel

If a metric comes from an integration, first determine how the integration emits data. If sent directly by an application, inspect the client and actual payload.

Seeing `RATE` in the UI can be right for a DogStatsD counter. That does not mean every API submitting counts requires the user to manually convert them to rates.

## 4. DogStatsD counters and rates in the UI

A DogStatsD counter records incremental event counts. The Agent aggregates over a window and normalizes by time in the corresponding pipeline, so the metric can be represented in Datadog as a per-second rate.

Suppose a 10-second collection window receives:

```text
lab.requests:2|c
lab.requests:3|c
lab.requests:5|c
```

The total events in the window is:

```text
2 + 3 + 5 = 10 events
```

The corresponding rate in the simple model:

```text
10 events / 10 seconds = 1 event/second
```

If the graph shows 1 in per-second units, do not conclude there was only one event. Read the unit and aggregation interval accurately.

### Why is time normalization useful?

Rate helps compare activity levels between intervals of different lengths using a common time unit. However, when you need the total count in an interval, you must use a query method appropriate for the data type and aggregation level.

Do not arbitrarily sum rate values and call the result an event count without accounting for the time each value represents.

## 5. Gauge: a measured value, not incremental event counts

A gauge typically describes a value at the time of measurement, such as queue depth, memory in use, or current connections.

Example within the same DogStatsD window:

```text
lab.queue_depth:2|g
lab.queue_depth:3|g
lab.queue_depth:5|g
```

In a typical DogStatsD gauge pipeline, the last value for the context within the window is used according to the collection mechanism. Do not interpret the three values above as 10 newly created items.

### Submitting a gauge as a counter changes its meaning

If a queue has depth 12 across three reads, sending each read as an increment of 12 can produce a count of 36. That number does not prove 36 jobs arrived or completed.

Conversely, if you only send the latest event count via a gauge, the data may not preserve the total events in the window. Choose the type based on source semantics before naming or designing graphs.

### A gauge of the last duration is not a distribution

A gauge recording the most recent request duration is not enough to calculate the P95 of all requests. Earlier observations may not have been retained in the submitted gauge data.

To analyze latency distributions, you need a collection mechanism suitable for the observations and the required aggregations.

## 6. One histogram can generate multiple metrics

A DogStatsD histogram receives observations and aggregates at the collector by context and processing window.

For example:

```text
lab.duration_ms:2|h
lab.duration_ms:3|h
lab.duration_ms:5|h
```

These are three latency observations, not 10 requests. The number 2 is a latency value, not an increment of two events in the counter sense.

A histogram can generate aggregated metrics with suffixes such as `.avg`, `.count`, `.max`, or percentiles depending on supported configuration. The specific list depends on configuration and implementation.

| Illustrative aggregated output | Meaning | Key reminder |
| --- | --- | --- |
| `.avg` | Average of observations in the aggregation context | An aggregated value; does not keep every raw observation |
| `.max` | Maximum value in the aggregation context | Not the duration of every request |
| `.count` | Number of observations per the histogram mechanism, which may be normalized into a rate | The word `count` in the name does not guarantee the graph shows the raw total |
| Configured percentile | Percentile of the observation set at the aggregation point | Do not arbitrarily sum or average across sources |

Outputs like average or maximum are typically represented as gauges, while the count portion has different semantics. Thus, the same histogram submission type can yield multiple metrics with different types and readable units.

### Local percentiles do not automatically become service-wide percentiles

If two Agents each compute a separate P95, the average of the two P95s is not the P95 of all requests. You need a collection and aggregation approach that supports the global question.

Do not relabel a percentile metric as a distribution and expect to recover lost observations. The collection type determines what information can remain.

## 7. Distribution has a dedicated aggregation path

Distributions are designed to process distribution observations according to Datadog's capabilities, supporting aggregated queries across multiple sources aligned with that mechanism.

Example DogStatsD submission type:

```text
lab.request_duration_ms:250|d|#env:lab,service:type-demo
```

The number 250 is a latency observation. It does not mean 250 events and is not just the last value of the window like a duration gauge.

When service-wide percentiles are needed, verify distribution along with supported percentile options, tags, and aggregation scope. Do not infer that every gauge metric or every histogram already has that aggregation capability.

Distributions also have their own usage and billing mechanisms. They do not eliminate cardinality issues if you continue attaching `request_id` to every observation.

## 8. A mapping table for orientation, not a substitute for checking the source

| DogStatsD submission type | Typical outcome to inspect in Datadog |
| --- | --- |
| Gauge `g` | Gauge value per the collection window mechanism |
| Counter `c` | Time-normalized rate in the corresponding pipeline |
| Histogram `h` or timer per supported mechanism | Multiple aggregated outputs, possibly including gauges and a rate-form count portion |
| Set `s` | Number of distinct values within the collection context and window, typically represented as a gauge |
| Distribution `d` | Distribution data and supported aggregations |

For sets, the local distinct count in a window does not automatically equal unique users system-wide or over an entire day. You need to understand the aggregation scope and avoid sending unnecessary sensitive identifiers.

The table focuses on DogStatsD. For Agent checks or APIs, inspect that source's mechanism and submission type. Do not use the table to guess an integration metric's type solely from its name suffix.

## 9. Count and rate in queries do not change source data

Datadog provides query capabilities to represent count or rate data according to metric type. You may encounter modifiers such as:

```text
.as_count()
.as_rate()
```

They affect how data is aggregated and displayed according to the appropriate type semantics. They do not recreate original events or turn an arbitrary gauge into an exact business counter.

### Example: same data, two questions

Suppose you have complete data with a steady rate of 12 requests/second over 60 seconds:

```text
Question about intensity:
The service handles about 12 requests/second.

Question about volume:
In those 60 seconds there were about 720 requests,
under the example's completeness assumption and aggregation method.
```

When using real queries, pay attention to rollup, resolution, time range, missing data, and aggregations. Do not take every point on a graph and multiply by the same number of seconds if the points do not share the same meaning.

### as_rate does not automatically solve a cumulative gauge

A total value since process start needs to be interpreted by deltas and time, while handling resets. Simply adding `.as_rate()` to a gauge does not automatically ensure all those steps are correct.

You need to use a collection or conversion mechanism suited for cumulative sources. Distinguish count/rate modifiers from a derivative calculation or source counter processing.

## 10. Cumulative counters differ from in-window increments

A source endpoint may return the total number of requests since the process started:

| Timestamp | Source value |
| --- | --- |
| 10:00:00 | 1,000 |
| 10:00:15 | 1,050 |
| 10:00:30 | 1,100 |

In the 30 seconds between the first and last mark, the increase is 100. In the example, the average rate is about 3.33 requests/second.

If you send 1,000, 1,050, and 1,100 as three DogStatsD increments, you are claiming there were corresponding new event volumes. That is different semantics from a cumulative counter snapshot.

The integration or collector needs to know how to handle monotonic sources, including value drops caused by restarts or resets. How it is sent and what metric type is produced must be verified for the specific integration.

Do not use the `_total` suffix as sole proof that the pipeline performed this conversion.

## 11. Metric type differs from unit and visualization style

A gauge can represent bytes, percentages, thread counts, or milliseconds. The gauge type does not indicate the unit.

A rate can represent requests/second or bytes/second. The metric name and unit metadata must match the value actually emitted.

### Changing the label does not change the number

If the source value is 2 seconds, but you name the metric with an `_ms` suffix and read it as 2 ms, the conclusion will be wrong. You need to convert the value to 2,000 ms or use the unit matching the semantics.

Similarly, putting the word `count` in the name does not turn a per-second value into the total for the entire interval.

### Visualization style is also not a data type

Line, bar, or single-value charts are just presentation formats. The same metric can be plotted in many ways.

Aggregations over time and across sources also determine the question being answered. Summing depths of different queues can be useful, whereas summing values that describe the same resource collected twice can be misleading.

## 12. Process for checking a metric from source to UI

### Step 1: write down the source semantics

For example: "each time a checkout completes, increment the event count by one", or "read the number of waiting items at the current moment".

### Step 2: identify where and how it is submitted

Check the client, check, or API. For DogStatsD, read the type indicator; for integrations, cross-check the collection method and configuration.

### Step 3: identify transformations

Is it summed in a window, taking the last value, normalized per second, taking a delta, or generating multiple metrics? Do resets, sampling, or filters affect it?

### Step 4: inspect metadata and actual data

Check the metric type, unit, tags, and timestamps in Datadog. If the name and type differ from expectations, revisit the pipeline mechanism instead of immediately editing labels.

### Step 5: read the query

Check filters, grouping, rollup, aggregations, and modifiers. Write it out as a sentence: "what is this graph displaying, over which source set, in which interval?".

### Step 6: verify with a small test

Generate lab data with known counts and timestamps, using a separate metric name and a stable tag set. Wait through the appropriate window and inspect the result.

Do not experiment with changing the type of a production metric used by multiple dashboards or monitors just to see how the graph changes.

## 13. Test with the same input numbers, different meanings

Suppose within a 10-second window, the same tag context receives three numbers: 2, 3, and 5.

| Submission method | Interpretation | Conceptual outcome |
| --- | --- | --- |
| Counter | Three incremental event counts | Total 10, rate 1 event/second in the example |
| Gauge | Three measurements of a state value | Last value 5 per the gauge mechanism under consideration |
| Histogram | Three observations of a quantity | 3 observations, average ~3.33, and other configured outputs |
| Distribution | Three observations of a distribution | Data supporting distribution aggregations per supported mechanism |

The table shows that looking at three numbers alone is not enough to know whether to sum them, take the last value, or treat them as a distribution.

For a histogram, `.count` relates to 3 observations, not the sum of values 10. This is an important distinction when separating request counts from total duration.

In an actual test, flush boundaries can cause data to land across multiple windows. Record timestamps and cross-check ranges rather than assuming all packets always fall into a single chosen window.

## 14. Common interpretation mistakes

| Statement | Problem | How to fix the reasoning |
| --- | --- | --- |
| Sent a counter so UI must say COUNT | Ignores channel normalization | Inspect the mapping of the exact pipeline |
| Metric has `.count` so value is raw total | Name does not determine query unit | Read type and modifiers |
| Latency gauge can compute P95 of all requests | Data may only retain the last value | Collect an appropriate distribution |
| Summing `_total` snapshots gives total events | Confuses cumulative with increments | Handle deltas, time, and resets properly |
| Changing metadata fixes a bad source | Does not fix semantics or lost data | Fix pipeline and verify new data |
| Not grouping by ID means no high cardinality | Tag may still be collected | Check the dimension set at the source |
| as_count recovers every original request | Only collected and aggregated data exists | Identify limits and missing data |

A metric with the same name emitted by multiple sources with different types or semantics will be very hard to interpret. Naming conventions and data contracts need to be managed alongside instrumentation.

## 15. Controlling type changes and cost

Before changing how a metric is submitted, inventory dependent dashboards, monitors, and queries. Switching from a gauge to a distribution mechanism or changing histograms can introduce a different set of metrics and aggregations.

Historical data does not retroactively regain observations that were not stored. Do not compare a metric before and after a change as if they shared the same data contract if the semantics changed.

Evaluate usage based on data type, number of tag combinations, generated metrics, and product configuration. One histogram sent under one initial name can produce multiple outputs; a distribution has a different mechanism. Do not merely count metric names in source code to infer cost.

When testing, use a small scope, do not attach user IDs or request IDs to every metric, and record transition timestamps clearly.

## 16. Thought-practice exercise

You receive three graphs:

1. Metric `checkout.requests` is sent via a DogStatsD counter; the UI says RATE and the value is around 20.
2. Metric `checkout.duration_ms.count` contains the word count, yet the graph uses per-second units.
3. Metric `queue_depth` is sent by the application as a counter after each read of the current item count.

Answer the following:

- For each case, what further questions should you ask about submission type, window, and query?
- When does the value 20 mean around 20 requests/second instead of 20 requests for the whole interval?
- Why is a histogram's `.count` not the sum of latency values?
- Which semantics does the third metric violate, and how should it be redesigned?
- What small test would you create to confirm without altering production metrics?

An answer is satisfactory when it separates name, source type, transformation, and presentation; and does not use UI label edits as the sole fix.

## 17. Self-check

1. What are the five layers to read to understand a metric?
2. Why can a DogStatsD counter submission type become RATE in Datadog?
3. How do gauge, counter, and histogram interpret the three numbers 2, 3, and 5 differently?
4. Why can a single histogram produce multiple metrics with different semantics?
5. How does a local percentile differ from a percentile of the entire request set?
6. What limits does a count/rate modifier have when the source data is a cumulative gauge?
7. How do metric type, unit, and chart style differ?
8. Why should you check window boundaries when cross-checking lab numbers?
9. How can changing the submission method affect history, monitors, and usage?

Write your answers in the form: "what the source means, how it is sent, what transformation occurs, and what the query returns". When those four parts are clear, you can read metrics in Datadog without letting names or display labels lead to wrong conclusions.