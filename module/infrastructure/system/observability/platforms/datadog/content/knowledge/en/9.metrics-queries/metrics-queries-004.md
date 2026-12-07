# Distinguishing as_count, as_rate, rate, and derivative

A request line with a value of 2 can mean 2 requests in a collection interval, 2 requests per second, or an increase in request rate. Choosing the wrong conversion can produce a valid graph with the wrong unit and wrong operational conclusions.

This lesson distinguishes displaying COUNT/RATE from computing the rate of change of a series. You will learn how to inspect the data source, choose `as_count()`, `as_rate()`, or `derivative()`, handle the meanings of the word "rate", and verify the impact on monitors.

## 1. Reading the Word Rate in Context

| Name or usage | What is it? | Question to answer |
|---|---|---|
| `RATE` in metric type | Data representing change normalized per second | Are the values already in per-second units? |
| `.as_rate()` in a query | Modifier to display COUNT/RATE metrics as a rate | Do you want to see how many events per second? |
| `.as_count()` in a query | Modifier to display counts per time bucket | Do you want to see how many events in each bucket? |
| Rate functions group | Functions analyzing change like `per_second()`, `diff()`, `derivative()` | By which mathematical operation is the series being transformed? |
| `self.rate(...)` in an Agent check | Function processing sample values on the collection side | Is the input a cumulative number or an already-computed rate? |
| Rate as a business term | Speed or ratio, depending on quantity | Is the unit requests/s or error percentage? |

Do not infer a universal `rate()` query function merely from the lesson title or from an example in another SDK. In this lesson's Datadog syntax, use the exact modifiers or function names supported by the editor. Datadog's Rate function group has clearly named functions such as `per_second()` and `derivative()`. [Rate functions](https://docs.datadoghq.com/dashboards/functions/rate/).

An "error rate" of 2% is a ratio of errors over total requests, not the same quantity as a throughput of 2 requests/s. A name containing the word rate is not enough to pick the operation.

## 2. Distinguishing Three Input Data Forms

Before adding a function, determine what each submitted value means.

| Source value form | Example | Meaning |
|---|---|---|
| Events in interval | 20 requests in the last 10 seconds | A delta over an interval |
| Normalized rate | 2 requests/s for the past interval | Events already divided by time |
| Cumulative counter | 1,000 then 1,020 requests since process start | Must take difference to know newly occurred events |
| State gauge | Queue has 7 then 12 items | Current level can rise or fall naturally |

Datadog COUNT represents the number of events in an interval, while RATE represents the number of events per second. The submitted type and the in-app type can differ; you must inspect both the source documentation and the metric's metadata. [Metrics Types](https://docs.datadoghq.com/metrics/types/).

A metric named `requests_total` might be turned into a delta by an integration before reaching Datadog. A metric named `requests_per_second` might be stored as GAUGE. Read the name to get a clue, then verify the type and submission method; do not treat a suffix as a mathematical contract.

Minimum verification steps:

1. Find where the metric is created or the integration documentation.
2. Check the in-app type in Metrics Catalog.
3. Check the unit and associated interval.
4. Inspect a sample series from a single source.
5. Determine whether you want a count, a rate, or the change of that rate itself.

## 3. as_count(): Counts per Time Bucket

Example of a metric properly collected as COUNT or RATE to represent newly occurred requests:

```text
sum:learning.requests.completed{env:lab,service:checkout-api}.as_count()
```

The intent is to aggregate sources in scope and view request counts per query bucket. The leading `sum:` aggregates across sources; `as_count()` relates to representation over time.

If you want to test 60-second buckets:

```text
sum:learning.requests.completed{env:lab,service:checkout-api}.rollup(sum,60).as_count()
```

Datadog still applies query rollup limits. Choose a suitable time range so the test bucket is not replaced by a larger forced rollup.

For COUNT, the modifier sets time aggregation to SUM and disables interpolation. For RATE, it also converts from the normalized representation using the associated interval. The number at a point on the graph depends on the bucket; do not treat it as a cumulative total since service startup. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

A window total requires an additional decision on aggregating buckets within that window. For example, 120 requests per minute does not mean a Query Value taking a 15-minute average will automatically show a total of 1,800. You must check the time reduction operation the widget or monitor uses.

## 4. as_rate(): Viewing Events per Second

Same data source, switched to rate form:

```text
sum:learning.requests.completed{env:lab,service:checkout-api}.as_rate()
```

Or testing 60-second buckets:

```text
sum:learning.requests.completed{env:lab,service:checkout-api}.rollup(sum,60).as_rate()
```

`as_rate()` does not mean "take the derivative of any series". It uses the metric type and interval to represent the appropriate rate. In particular, a RATE already carrying units of requests/s does not need a difference taken between two points just to keep representing requests/s.

For RATE, normalization behavior also depends on interval metadata. Current documentation describes bounding rollup granularity by interval, adjusting buckets, and handling the incomplete final bucket; when interval metadata is missing, the calculation path may use AVG. Therefore, do not reduce every case to "sum the points and divide again by seconds" while ignoring how the data was already normalized.

If a graph is off by a factor near 10, 60, or a collection period, check the interval and data type before adding manual multiplications or divisions. A formula that happens to look right on a one-hour view can break when switched to one day.

## 5. Numerical Example: 120 Requests in One Minute

Suppose one source steadily processes 20 requests in each 10-second interval. There are six complete intervals, no missing samples, no sampling, and the interval metadata is accurately 10 seconds.

| Interval | Request delta | Equivalent rate |
|---|---:|---:|
| 0–10 seconds | 20 | 2 requests/s |
| 10–20 seconds | 20 | 2 requests/s |
| 20–30 seconds | 20 | 2 requests/s |
| 30–40 seconds | 20 | 2 requests/s |
| 40–50 seconds | 20 | 2 requests/s |
| 50–60 seconds | 20 | 2 requests/s |

In a full one-minute bucket:

- Request count is `20 × 6 = 120`.
- Average rate is `120 / 60 = 2 requests/s`.

The two representations answer two different questions about the same work.

If you switch to five-minute buckets while keeping the rate steady, the count per bucket will be larger: `2 × 300 = 600`. The rate stays near 2 requests/s. This is why the shape and height of a count graph can change when changing rollup.

Adding `2 + 2 + 2 + 2 + 2 + 2 = 12` is not the total requests in one minute. The numbers 2 have units of requests/s and represent time intervals; the corresponding duration must be accounted for. Multiplying `2 × 10 × 6 = 120` is only valid under the example's assumption of complete and uniform intervals.

When working with real data, avoid using an incomplete first or last bucket to verify a scaling factor. Pick full interior buckets and check whether data arrives late.

## 6. DogStatsD Count Can Be Stored as RATE

In DogStatsD, an application can increment a count after each operation or emit the delta of events that occurred. The Agent aggregates within the flush interval and stores the time-normalized value as RATE. Therefore, seeing decimals or an in-app type of RATE after calling count does not automatically prove collection is broken. [Submitting metrics with DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/).

Suppose the Agent receives 20 events in 10 seconds. The corresponding rate is 2 events/s. You may want:

```text
sum:learning.requests.completed{env:lab}.as_rate()
```

to view throughput, or:

```text
sum:learning.requests.completed{env:lab}.as_count()
```

to view counts per bucket.

The critical condition is that the application sent proper deltas. If the application repeatedly sends cumulative totals 1,000, 1,020, 1,060 using a function that treats inputs as newly occurred events, the Agent will sum those values as deltas. Adding a modifier at query time cannot restore semantics that were wrong at the source.

Do not change the in-app type in the Catalog just to make a graph line look nicer. Changing the type can affect dashboards, monitors, and interpretation of historical data. When fixing a metric contract, consider a new name and a clear transition period.

## 7. derivative(): Change Divided by Time

Given two consecutive points of a series, the basic model is:

```text
derivative = (new_value - old_value) / (new_time - old_time)
```

If the source is a cumulative counter not yet converted into deltas, derivative can describe the growth rate of the counter during periods when it increases steadily.

Example of a GAUGE source storing a cumulative total value for one instance:

| Timestamp | Cumulative value |
|---|---:|
| 00:00:00 | 1,000 |
| 00:00:10 | 1,020 |
| 00:00:20 | 1,060 |
| 00:00:30 | 20 |
| 00:00:40 | 50 |

Assuming each point enters the calculation at those exact timestamps:

| Segment | Difference | Derivative |
|---|---:|---:|
| 00:00:00 → 00:00:10 | 20 | 2 requests/s |
| 00:00:10 → 00:00:20 | 40 | 4 requests/s |
| 00:00:20 → 00:00:30 | -1,040 | -104 requests/s |
| 00:00:30 → 00:00:40 | 30 | 3 requests/s |

The large negative point can be caused by a process restart resetting the counter. It does not mean the application processed minus 1,040 requests.

Illustrative query for one instance:

```text
derivative(max:learning.worker.completed_total{env:lab,instance:worker-a})
```

The function computes `diff/dt` of the series. Actual points are also subject to rollup and query processing steps; the table above is an idealized calculation on the specified samples, not a guarantee that any zoomed-out graph preserves them unchanged.

If the source is a queue gauge, derivative can have a different meaning: how many items per second the queue is growing or shrinking. Negative values when the queue drains are meaningful information, not an error to strip out.

## 8. Why Does derivative of RATE Answer a Different Question?

Suppose the service's throughput is already:

| Timestamp | Throughput |
|---|---:|
| 00:00:00 | 2 requests/s |
| 00:00:10 | 4 requests/s |
| 00:00:20 | 4 requests/s |

The derivative between the first two points is:

```text
(4 - 2) / 10 = 0.2 requests/s²
```

Between the next two points, the result is 0. The service is still handling 4 requests/s, but the rate is no longer increasing.

Thus, a derivative line equal to 0 does not mean there are no requests. It may simply mean the input quantity is steady.

Rule of thumb for checking by units:

| Input | After derivative |
|---|---|
| Cumulative total bytes | Bytes/s |
| Queue length, unit items | Items/s |
| Requests/s | Requests/s² |
| Memory in use, unit bytes | Bytes/s of usage change |

When the goal is the throughput of a RATE, start with the right rate representation. Only compute a derivative if the question is truly how fast throughput is rising or falling.

## 9. per_second, diff, monotonic_diff, and throughput

The Rate group has several different operations; read the names and inputs instead of substituting them interchangeably.

| Function | Described operation | What to watch out for |
|---|---|---|
| `diff()` | Value difference between intervals | Not divided by seconds |
| `derivative()` | Difference divided by time | Can be negative; unit is divided by seconds once more |
| `per_second()` | Rate of change per second | Choose based on source semantics and check resets |
| `monotonic_diff()` | Positive-direction difference | Does not automatically recover all events when samples are lost or reset |
| `throughput()` | Bucket value divided by seconds in bucket | Fits per-bucket counts, not a reason to divide RATE again |

For example, 20 events in a 10-second bucket have a throughput of 2 events/s. Yet a RATE already equal to 2 events/s divided again by 10 will produce 0.2 with a wrong interpretation.

A delta of 40 between two samples 10 seconds apart and a delta of 40 between two samples 20 seconds apart have the same `diff` yet different speeds: 4 and 2 units/s respectively. Do not take differences and divide by a constant if actual timestamps are irregular.

Do not assume `per_second()` is an alias for `as_rate()`. COUNT/RATE modifiers use type and interval information; rate functions analyze changes or buckets of a series according to the selected operation.

Also do not assume an operation that drops negative differences completely solves resets. If a counter resets to 0 between two samples, you cannot know exactly how many events occurred before and after the reset from those two values alone.

## 10. rate in an Agent Check Is a Collection Step

In a custom Agent check, submission methods have different contracts. `self.rate(name, value, ...)` samples the source value and computes the difference over time; the result is stored as a GAUGE already carrying a rate. `self.monotonic_count(...)` is used for increasing counters and submits deltas as COUNT. [Custom Agent Check submission](https://docs.datadoghq.com/metrics/custom_metrics/agent_metrics_submission/).

Illustrative example of intent, not a complete check:

```python
# raw_completed_total is a cumulative counter value read from the application.
self.monotonic_count(
    "learning.worker.completed",
    raw_completed_total,
    tags=["env:lab", "service:checkout-worker"],
)
```

If you already have a rate computed by the source, such as 2 requests/s, do not pass it into a function that continues taking differences across samples expecting to preserve throughput. Pick the submission method matching the pre-computed data.

Similarly, do not apply an extra derivative just because a metric created by a `rate` function has type GAUGE. That gauge may already contain units of requests/s; taking another derivative will analyze the change of the rate.

This shows three layers that must connect: source value → Agent processing → query processing. Matching names across layers do not guarantee the same operation.

## 11. A Gauge Cannot Be Fixed into a Count by a Suffix

A queue gauge of 7, 12, 3 describes state. Adding `.as_count()` does not turn it into completed tasks; adding `.as_rate()` does not fabricate processing traffic.

In Metrics Explorer, COUNT/RATE modifiers do not convert gauges into count/rate representations the way they do for the corresponding types. However, in monitors there are cases where `as_count()` affects the evaluation path and aggregation order, such as with `pct_change()`. Therefore, do not generalize that "adding it to a gauge is always completely without effect in every context".

The fix depends on the question:

- Want completed task count: emit an event metric or proper delta from the application.
- Want how fast the queue is growing: view the change of the gauge, in items/s.
- Want processing speed: use a properly collected counter or an existing throughput metric.
- Want error rate: use errors and total requests with matching scope, then choose the right division and aggregation.

A graph line that "looks plausible" is not enough to prove the quantity changed to the right meaning.

## 12. as_count in Monitors Also Changes Operation Order

A monitor with division and `as_count()` can take a separate evaluation path: aggregating over the window first and then performing the arithmetic operation. This is a critical distinction when computing error rates. [as_count in monitor evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Suppose there are two complete, aligned buckets with the same scope:

| Bucket | Errors | Total requests | Bucket ratio |
|---|---:|---:|---:|
| A | 1 | 10 | 10% |
| B | 1 | 1,000 | 0.1% |

Ratio of the entire window:

```text
(1 + 1) / (10 + 1,000) = 2 / 1,010 ≈ 0.198%
```

Unweighted average of the two ratios:

```text
(10% + 0.1%) / 2 = 5.05%
```

Both calculations are mathematically possible, but they answer two different questions. If you need failed requests over total requests for the whole window, use total errors divided by total requests.

A metric monitor expression illustrating that intent:

```text
sum(last_5m):sum:learning.requests.errors{env:lab,service:checkout-api}.as_count() / sum:learning.requests.total{env:lab,service:checkout-api}.as_count() > 0.02
```

This is a unit-fraction ratio, so the threshold 0.02 corresponds to 2%. If the formula is multiplied by 100, the threshold must use the corresponding percentage units. Do not mix a threshold of 2 with an unscaled ratio.

The example assumes properly counting metrics, compatible tags and buckets, and non-zero total requests. A real monitor must also handle missing data, low traffic, group scope, and data ingestion delay.

When comparing with a monitor using `as_rate()`, read the outer window aggregation as well, such as `sum(last_5m)` or `avg(last_5m)`. Changing the suffix while leaving everything else intact does not guarantee the same meaning remains.

## 13. Resets, Sample Loss, and Merging Multiple Instances

A cumulative counter usually belongs to a single process or instance. Keep the ability to distinguish sources when verifying resets; do not merge sources with different lifecycles and interpret them as a single counter.

Example scenario:

- Instance A has a counter currently at 1,000.
- Instance B has a counter currently at 20.
- A stops or restarts between samples.

An aggregated series lacking source breakdown can drop sharply merely because the composition of the source set changed. Analyzing each instance separately helps distinguish resets, sample loss, and traffic changes.

Rollup also affects results. If a bucket averages multiple values of a cumulative counter, the points entering the derivative already differ from the original samples. Keep the time range and resolution small enough when investigating a restart, then look at long trends afterward.

Interpolation is not an actual measured event. Count/rate modifiers can disable interpolation depending on metric type, while gauges behave differently. Do not add fabricated data to erase gaps and then use it as proof that the system processed steadily. [Interpolation and Fill](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/).

If the goal is reliable event counting across restarts, prioritize designing instrumentation and collectors that understand counters properly from the start. Dashboard functions cannot reconstruct information the system never collected.

## 14. Procedure for Choosing the Operation

| Question | Available source | Approach |
|---|---|---|
| How many requests per bucket? | Semantically valid COUNT/RATE | `as_count()`, check rollup |
| How many requests per second? | Semantically valid COUNT/RATE | `as_rate()`, check interval |
| How fast is a cumulative counter growing? | Unconverted cumulative | Check collection method; derivative only when resets and rollup are understood |
| How fast is a queue growing? | State gauge | Change over time, preserve meaning of negative signs |
| How fast is throughput rising? | Series already in requests/s | Derivative if requests/s² units are truly needed |
| Error rate for the whole window? | Two counting metrics with same scope | Total errors / total requests, check monitor evaluation path |
| How many requests from a mis-emitted gauge? | State lacking sufficient event info | Fix measurement source; suffixes do not recover history |

In every case, start with a verifiable source, an absolute time range, and an independently known event volume. Only after verification should you expand scope by service or region.

## 15. Practice Exercises

Prepare a lab metric with a clear contract. Do not change production types or monitors just to practice.

1. Emit steady load corresponding to 20 events every 10 seconds for several minutes.
2. Record metric type, submission method, and interval metadata.
3. Compare `as_count()` with `as_rate()` using full one-minute buckets.
4. Switch to longer buckets; explain what must change and what should stay steady.
5. Observe a cumulative counter for a single instance; trigger a restart in the lab and locate the reset point.
6. Compare the cumulative series, difference, and derivative; check the units of each line.
7. Use the two-bucket table in the monitor section to manually compute the whole-window ratio and the average of ratios.
8. Note how missing data, incomplete buckets, or tag changes have an impact.

The test report should include: metric name, in-app type, emitting source, interval, scope, time range, rollup, applied functions, input unit, and output unit. If the result is only right after an unexplained constant factor, keep looking for the cause rather than considering it done.

## 16. Self-Check Questions

- Why is `as_rate()` not equivalent to taking the derivative of a RATE?
- What is the difference between 120 requests per one-minute bucket and 2 requests/s?
- Why can a metric submitted via DogStatsD count have type RATE?
- Should a raw counter value of 1,000 be submitted as 1,000 new events on every sample?
- When derivative shows a large negative spike at restart time, what should be investigated?
- How can a negative queue derivative and a negative cumulative counter derivative carry different meanings?
- Why should you not divide RATE by interval one more time out of habit?
- Why does total errors divided by total requests differ from the average of error rates?
- What metadata should be inspected when a graph is off by a factor near the collection period?
- Why does adding `as_count()` to a gauge not create an event counter?

The right choice begins with the semantics of source values and units. Only then do you choose modifiers, time calculations, and window evaluation matching the operational question.