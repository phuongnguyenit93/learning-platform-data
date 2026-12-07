# Gauge, count, and rate in measurement data

A metric with a value of 120 does not yet tell you what it describes. It could be 120 open connections, 120 requests in an interval, or 120 requests per second. If you pick the wrong data type or aggregation, the graph may still render, yet operational conclusions will be wrong.

This lesson distinguishes gauge, count, and rate by measurement meaning, and then explains how Datadog processes them by submission path and query method. The key point to keep clear is that **submission type**, **stored or displayed type**, and **query calculation** do not always share the same name.

## 1. Three questions that determine measurement type

| Type | Question | Examples |
|---|---|---|
| Gauge | What is the current state or quantity? | Number of open connections, RAM in use |
| Count | How many events occurred in an interval? | Number of requests completed in 10 seconds |
| Rate | How many events or change per second? | Requests per second, bytes per second |

Datadog distinguishes COUNT as the quantity in an interval, RATE as the quantity normalized per second, and GAUGE as a state snapshot value. The metric type affects how it is queried and displayed. [Metrics Types](https://docs.datadoghq.com/metrics/types/)

### Same word "number of" but different types

- "Number of waiting jobs" is usually a gauge: how many jobs are currently in the queue.
- "Number of jobs completed in the interval" is a count.
- "Number of jobs completed per second" is a rate.

Do not choose count solely because the value is an integer. Choose based on the question and how the source emits the value.

## 2. Gauge: a state at the time of measurement

Gauge fits quantities that can go up or down with state:

- RAM in use.
- Open connections.
- Queue length.
- Temperature.
- Free space.

If a queue has measurements:

```text
09:00:00 -> 32 jobs
09:00:10 -> 28 jobs
09:00:20 -> 25 jobs
```

The value 25 describes the state at the last measurement. You cannot add 32 + 28 + 25 and conclude 85 jobs passed through the queue. One job may appear across multiple measurements.

### 2.1. Values within a submission interval

With Agent-based submission described in the documentation, a gauge keeps the last sample within the corresponding collection interval or check run. If multiple values are sent in the same interval, do not assume all of them become separate points. [Metrics Types](https://docs.datadoghq.com/metrics/types/)

That differs from a dashboard averaging multiple gauge points over time to plot a long range.

### 2.2. Can gauges be summed across sources?

Yes, if source semantics permit.

For example, each worker owns its own queue and jobs do not overlap. The sum of three queue lengths can represent total backlog.

But if three Agents all read the same shared queue, summing three gauges counts the same state multiple times. The right operation depends on the source model, not just the GAUGE type.

## 3. Count: event volume in an interval

Suppose two consecutive intervals have:

| Interval | Duration | Completed requests |
|---|---:|---:|
| A | 10 seconds | 120 |
| B | 10 seconds | 90 |

The counts are 120 and 90. A lower value between two intervals does not mean a counter reset; each point describes the event volume of its own interval.

The total across two non-overlapping intervals is:

```text
120 + 90 = 210 requests
```

For addition to be meaningful, you must know which intervals are covered, whether data is missing, and whether sources double-count.

### 3.1. Count differs from a cumulative counter

A source may return:

```text
Total since startup:
1000 -> 1120 -> 1210
```

This is a cumulative counter. The corresponding increments are:

```text
1120 - 1000 = 120
1210 - 1120 = 90
```

Do not send the raw 1000, 1120, and 1210 as if each number were the new volume generated in each interval.

### 3.2. First measurement and resets

For cumulative counters, a mechanism is needed to establish a baseline and handle resets. If the source restarts and returns a smaller value, a negative difference should not be treated as a negative number of events.

Each collector has its own mechanism for this situation. Use the capability suited for cumulative counters and verify behavior when the source restarts, instead of naively subtracting every sample yourself.

## 4. Rate: normalized by time

If there are N events in an interval of length Δt seconds:

```text
rate = N / Δt
```

For example:

```text
120 requests in 10 seconds -> 12 requests/second
90 requests in 10 seconds  -> 9 requests/second
```

Rate helps compare when interval durations differ.

| Interval | Duration | Count | Rate |
|---|---:|---:|---:|
| A | 10 seconds | 120 | 12/second |
| B | 30 seconds | 90 | 3/second |

The two counts only state event volume. Rate shows the intensity in interval A is higher.

### 4.1. Averaging rates must consider duration

For the table above:

```text
Total = 120 + 90 = 210 requests
Total time = 10 + 30 = 40 seconds
Overall rate = 210 / 40 = 5.25 requests/second
```

A simple average:

```text
(12 + 3) / 2 = 7.5 requests/second
```

is incorrect for the full 40 seconds because the two intervals have different lengths.

This is a conceptual calculation example, not a complete simulation of every Datadog rollup mechanism.

### 4.2. From rate back to volume

If a rate fully represents the corresponding interval:

```text
interval count = rate × interval duration
```

Across multiple intervals, sum the volumes after multiplying by their respective durations.

Do not directly add per-second values and call the result total events without accounting for the sampling interval.

## 5. Submission type and type in Datadog

Datadog supports multiple submission paths such as Agent checks, DogStatsD, or APIs. The same measurement intent can pass through different processing operations.

Track three layers:

```text
What is the source emitting?
  -> how does the submission function or protocol process it?
  -> what type and meaning does the data have when entering Datadog?
```

### 5.1. Example with Agent checks

Several functions have different meanings:

| AgentCheck method | Input value | General outcome |
|---|---|---|
| gauge() | Current state | Gauge |
| count() | Volume in the check interval | Count |
| monotonic_count() | Cumulative counter | Delta as Count |
| rate() | Source counter sample | Delta divided by time, stored as Gauge |

In particular, an Agent check's `rate()` does not mean you always pass an already-divided rate. The documentation describes the Agent computing the delta and normalizing by time. [Metric Submission: Custom Agent Check](https://docs.datadoghq.com/metrics/custom_metrics/agent_metrics_submission/)

Illustrative reading example in the context of a custom check:

```python
self.gauge("learning.queue.depth", current_queue_depth, tags=tags)

self.count("learning.jobs.completed", completed_since_last_interval, tags=tags)

self.monotonic_count(
    "learning.jobs.completed_delta",
    cumulative_completed,
    tags=tags,
)
```

These are options for different measurement contracts, not a requirement to send all three for the same data.

### 5.2. DogStatsD Count can appear as Rate

With DogStatsD, COUNT is aggregated over the flush interval and normalized by time; the corresponding metric is stored as RATE in Datadog. Therefore, a decimal number on a graph does not automatically prove the application counted "a fraction of a request". [Metric Submission: DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/)

For example, if an interval's volume is 5 and the interval is 10 seconds long, the normalized form is 0.5/second.

The right action is to verify the submission path and query method, not switch the metric to a gauge just to remove decimals from the graph.

### 5.3. Name suffixes do not determine type

A metric named `requests.count` is not automatically a COUNT. A metric named `requests.rate` may also be stored under a different type depending on how it is submitted.

Inspect the type along with source documentation and emission code. Do not guess solely from the name.

## 6. Two different aggregations

### 6.1. Aggregation across sources

For example, three workers have completed job counts in the same interval:

```text
worker A: 10
worker B: 20
worker C: 30
```

If events do not overlap, the group total is 60.

If you take the average, the result 20 describes the average per worker, not the group total.

### 6.2. Aggregation over time

For example, one worker has counts 10, 20, 30 across three non-overlapping intervals. The sum over time is 60.

For a backlog gauge of 10, 20, 30, a sum of 60 does not carry the same meaning. You may need the average, maximum, or last value depending on the question.

### 6.3. Read queries intentionally

A query can simultaneously aggregate across multiple sources and multiple intervals. You need to know:

- Which sources are filtered.
- Which dimensions are grouped.
- Aggregation across sources.
- Aggregation over time.
- Metric type and modifiers.

Do not just spot `sum` or `avg` in one place and infer the entire calculation.

## 7. as_count() and as_rate()

Datadog provides modifiers to view COUNT and RATE as in-interval volume or per-second normalized values. `as_count()` depends on the rollup interval; `as_rate()` shows the per-second form according to type behavior and metadata. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

For a test metric properly submitted as count/rate:

```text
sum:learning.requests.completed{env:staging}.as_count()
```

and:

```text
sum:learning.requests.completed{env:staging}.as_rate()
```

answer two different questions.

### 7.1. Count form is not automatically the total of the whole page

A point in `as_count` form can represent the volume within one display bucket. To get the total of the entire window, select an aggregation suited for the entire window.

If you look at one bar and assume it is the 24-hour total just because the page is viewing 24 hours, you may be confusing a bucket with the entire range.

### 7.2. Rate form requires specifying units

A threshold of "greater than 100" is not clear enough. Write 100 requests/second or 100 requests in the selected window.

The two thresholds can differ drastically in alerting behavior.

### 7.3. Modifiers cannot fix an improperly measured source

If an application sends a gauge using a cumulative counter, adding `as_count` does not automatically deduce the full accurate source delta.

Fix the measurement contract at the emitter or appropriate collector. Do not use a modifier to mask not knowing whether the input number is a snapshot, delta, or cumulative.

## 8. Rollup changes the view

When viewing a long range, a graph needs to group points into buckets. Rollup determines the interval and time aggregation method. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

For example, a steady rate of 2 requests/second can correspond to:

```text
10-second bucket -> 20 requests
60-second bucket -> 120 requests
```

The count form changes with bucket length, while per-second intensity remains unchanged.

Therefore, when zooming out and seeing higher count bars, you cannot conclude traffic increased. Check the bucket, modifiers, and units.

### Do not confuse point count with event volume

If each point holds the event count of an interval, counting how many points exist is a different measurement from summing the event volumes in those points.

Similarly, having 10 gauge samples does not mean there are 10 business jobs.

## 9. Error ratios require matching scope and interpretation

Suppose two intervals have:

| Interval | Errors | Total requests |
|---|---:|---:|
| A | 1 | 2 |
| B | 0 | 998 |

The ratio across all 1000 requests:

```text
(1 + 0) / (2 + 998) = 0.1%
```

A simple average of the per-interval ratios:

```text
(50% + 0%) / 2 = 25%
```

The two calculations answer different questions. If the goal is the error rate across total request volume, you must sum the error counts and total requests before dividing.

In Datadog monitors, `as_count` can alter the order of aggregation and arithmetic compared to other evaluation paths. Read the preview and pick the calculation that matches your goal. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Beyond type, the numerator and denominator must match in service, environment, time, and source scope. A missing tag filter can make a ratio wrong even when the arithmetic is right.

## 10. Missing data does not equal a value of zero

### For gauge

Having no new samples does not prove the backlog is 0 or CPU is idle.

### For count

Receiving no events could mean none occurred, or the submission pipeline was interrupted. You must know whether the source contract sends 0 regularly or emits only when events occur.

### For rate

Having no new rate points does not mean traffic is 0. Filling or holding values on a graph may be display behavior, not a new measurement.

When designing monitors, explicitly define missing-data behavior separately. Do not use arithmetic operations as a substitute for checking telemetry pipeline health.

## 11. Common mistakes

| Mistake | Why it is wrong | How to fix the model |
|---|---|---|
| Using count for open connections | State is interpreted as new events | Use gauge matching the question |
| Sending cumulative totals as per-interval deltas | Double-counts already-counted volume | Use an appropriate cumulative mechanism |
| Dividing an already-normalized rate again | Corrupts units and values | Verify the submission path before transforming |
| Summing gauges over time to count jobs | One item may be observed multiple times | Emit separate event counts |
| Averaging rates of unequal intervals | Ignores duration weighting | Use total volume over total time |
| Guessing type from metric name | Name does not determine storage type | Inspect metadata and source |
| Changing type just to make a graph look nicer | Can break history and monitors | Fix contract, evaluate migration |
| Changing zoom and comparing counts without checking buckets | Aggregation interval changed | Compare using the same time meaning |
| Using 0 for all collection errors | Hides source incidents | Distinguish missing data from 0 measurements |

Changing the type of an existing metric can affect charts and monitors already in use. Do not perform it as a purely local presentation tweak.

## 12. What should a metric contract document?

A proposed template:

```text
Name:
Operational question:
Quantity and unit:
Emission source:
Snapshot / delta / cumulative:
Submission method or protocol:
Submission interval:
Type in Datadog:
Tag scope:
Reset handling:
Behavior during inactivity:
Behavior when source is lost:
How to query volume and rate:
```

Example for completed jobs:

```text
Quantity: number of completed jobs.
Source: worker after confirming completion.
Submitted value: newly occurred count, not total since startup.
Scope: stable env and service.
Rate viewing unit: jobs/second.
Volume viewing unit: jobs in window.
```

This information prevents dashboard authors from having to guess meaning from the name.

## 13. Calculation and type-selection exercises

### Exercise 1: classification

Choose gauge, count, rate, or cumulative counter for:

1. Number of users with active sessions.
2. Number of emails sent in an interval.
3. Total emails sent since process startup.
4. Bytes per second across a link.
5. Number of jobs remaining in a queue.

Explain based on the quantity, not on whether the number is an integer.

### Exercise 2: normalization

A 20-second interval has 80 requests. The next 40-second interval has 120 requests.

Calculate the overall count, each interval's rate, and the overall rate. Show why a simple average of the two rates can differ from the desired result.

### Exercise 3: counter reset

A source returns values 500, 560, and then 15 after a restart.

Describe why a negative difference must not be used as event volume and what needs to be verified in the collector.

### Exercise 4: Datadog verification

In an assigned lab environment:

1. Pick a gauge with a clear meaning.
2. Pick a metric counting events over a known submission path.
3. Record its actual type in Datadog.
4. View it in count and rate forms when appropriate.
5. Change the viewing range and record how buckets affect the result.
6. Cross-check against a known test event volume.

Do not change the type of production metrics to complete the exercise.

## 14. Knowledge self-check

1. What three questions do gauge, count, and rate answer?
2. Why is current connection count usually a gauge?
3. Does a count decreasing between two intervals necessarily indicate a reset?
4. How does an interval count differ from a cumulative counter?
5. Why must duration be considered when combining multiple rates?
6. How can the submission type via DogStatsD differ from the type appearing in Datadog?
7. How should an Agent check's `rate()` be understood differently from passing a per-second number?
8. Does `as_count` automatically turn a cumulative gauge into a valid count?
9. Why does a per-bucket count change when zooming?
10. When does "no events" differ from "no data"?

Reading metrics accurately starts with the physical meaning of the number: state, volume in an interval, or volume per second. When that meaning is preserved across the submission path, type, and query, dashboards and monitors can answer operational questions accurately.