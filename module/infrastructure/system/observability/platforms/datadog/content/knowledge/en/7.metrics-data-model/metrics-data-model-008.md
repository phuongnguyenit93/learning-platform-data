# Distinguishing missing data, zero values, and late-arriving data

A graph of request count dropping to 0 may indicate no traffic. It could also be the result of how the query fills gaps. A gauge line staying flat could be an unchanged new value or old data being held for display. Without distinguishing these cases, dashboards and alerts can give a false sense of system health during telemetry loss.

In the metrics model, you must read three states separately: **data present with value 0**, **no data samples in the inspected scope**, and **samples generated yet appearing late**. Aggregation and visualization in Datadog can make them look alike.

This lesson focuses on data and query semantics. Time tables and values are examples, not default latencies or intervals of Datadog.

## 1. Learning objectives

After this lesson, you can:

- Distinguish source-level zero from query-generated zero.
- Identify a gap in one series versus having no matching series.
- Explain the effects of interpolation, fill, and aggregation methods.
- Read late-arriving data by timestamp rather than just dashboard open time.
- Handle ratios properly when the denominator is 0 or missing.
- Design freshness and no-data signals based on expected data cadence.
- Check for changes in the source set when totals or averages suddenly drop.

You should already know that gauge, count, rate, and tags have distinct meanings. This lesson does not require altering a production monitor.

## 2. Three non-interchangeable states

| State | Actual data | What can be inferred? |
| --- | --- | --- |
| Zero | Valid sample with value 0 or well-defined aggregation equal to 0 | Measured quantity is 0 per scope and measurement method |
| Missing data | No matching samples in the inspected scope | Value of the quantity is unknown from that gap alone |
| Late data | Sample appears late relative to expectations or observation time | Inspect event time, processing path, and query |

Queue item count example:

```text
queue_depth = 0
→ Observed a value indicating the queue is empty per the measurement.

queue_depth has no samples
→ Unknown whether the queue is empty, the source failed, or collection was interrupted.
```

A value of 0 is also only meaningful if the measurement and pipeline are trustworthy. If a source returns a default value on error without recording status, that zero may be a data design flaw.

### Two origins of zero on screen

- **Zero from data:** the source or aggregation determined a value equal to 0.
- **Zero from presentation:** the query or UI used 0 to handle an unsampled interval.

Both can plot the exact same point, yet the level of evidence about the system differs. During investigation, you must know where the zero came from.

## 3. Missing data has multiple scopes

### A series has a gap

You saw metrics for `host:a`, yet in one window there are no new samples for that host. Check the source and expected cadence.

### A group no longer appears

A dashboard groups by pod. A pod terminates during a rollout and that group no longer has new data. This may be expected lifecycle behavior, not collection loss.

### No series matches the query

You filter `env:production`, yet the new source sends `env:prod`, or you are viewing the wrong organization. Data may exist in a different scope.

### Entire window has no data

The metric may never have been emitted, the source stopped longer than the window, or data lies outside the corresponding retention scope. A gap-handling function will not necessarily synthesize a series that does not exist in the query set.

Separate these scopes before saying "data loss". They require different checks.

## 4. Data expectations depend on source type

| Source | During inactivity | Expectation to confirm |
| --- | --- | --- |
| Periodic gauge | May still send values, including 0 | Sample emission cadence and collection conditions |
| Event-driven counter | May not send new increments | How the pipeline represents intervals with no events |
| Scheduled job | May stay silent outside run hours | Schedule and execution outcomes |
| Metrics from filtered data | Some events may fall outside the observed set | Sampling, filtering, and generated metric semantics |
| Snapshot-reading source | Multiple reads may fetch the same content | Actual update timestamp of the underlying source |

Not receiving a new increment does not by itself prove the counter or service is still healthy. To use "no events" as a conclusion, you need evidence of collection pipeline coverage.

Similarly, an error metric not emitting samples when there are no errors can be a valid design. Interpreting that as zero relies on the assumption that instrumentation and the pipeline are still operating.

## 5. Time-based data example

Suppose a queue gauge has the following scenarios:

| Sample timestamp | Value | Time user can find it |
| --- | --- | --- |
| 10:00 UTC | 5 | 10:00:10 UTC |
| 10:01 UTC | 0 | 10:01:10 UTC |
| 10:02 UTC | 7 | 10:04:10 UTC |
| 10:03 UTC | Sample unconfirmed | No evidence yet |

If opening the dashboard at 10:03:30:

- The 0 at 10:01 is an observed value.
- The 10:02 slot may appear empty, yet is later known to be late-arriving data.
- The 10:03 slot lacks evidence to tell whether it has not occurred, is delayed, or failed.

You cannot conclude two empty slots share the same cause just because they look alike.

### Late data can alter how the past looks

When the 10:02 point appears at 10:04:10, re-querying the past range can produce a different result. Acceptance and display of late data also depend on the API, timestamp limits, and product.

Do not assume all late data is accepted or that a previously evaluated monitor will automatically replay every historical decision. Understand the behavior of the pipeline and monitor type in use.

## 6. Source timestamp, read time, and appearance time

Three milestones often need separating:

```text
Time the value is meaningful at the source.
Time the collector reads or builds the submission sample.
Time the sample can be found in a Datadog view.
```

Not every pipeline exposes all three. State clearly which milestones you actually know before calculating latency.

### A new sample does not ensure new content

An integration can re-read an old snapshot and submit it with a new collection timestamp. The graph has a new point, yet the underlying source content has not updated.

If business data freshness matters, observe the source's update timestamp or snapshot age, not just when the Agent sends samples.

### Clocks can distort interpretation

Wrong timezones, skewed source clocks, or incorrect timestamp parsing can make data look old, late, or in the future. Check these factors before concluding the backend is processing slowly.

When sharing evidence, use timestamps with explicit timezones and absolute ranges so others can reproduce it.

## 7. Interpolation and fill change graph shape

Interpolation creates display values between samples using a method. Fill can apply a rule to handle gaps within supported scopes.

Examples of representation modes:

| Handling | Visible shape | What must not be inferred |
| --- | --- | --- |
| Interpolate between points | Continuous connected line | Every position on the line is a real source sample |
| Hold previous value | Flat horizontal line | Source just reconfirmed the same value |
| Fill with zero | Line drops to 0 | Quantity is actually 0 |
| Keep gaps | Broken line | Root cause is definitely a failed source |

These representations serve different purposes. What matters is not letting the drawing replace data state.

### Viewing gauges with interpolation disabled during investigation

A Datadog gauge query example:

```text
avg:lab.queue_depth{env:lab}.fill(null)
```

The intent is to inspect the series without fill-style interpolation for the gauge within the corresponding scope. The query remains subject to time aggregation, source aggregation, and data resolution; it does not convert every displayed point back into raw original events.

Replace the example metric name with a suitable lab metric. Check syntax and capabilities of the query surface before applying.

## 8. Use default_zero with explicit assumptions

You may encounter the function:

```text
default_zero(avg:lab.queue_depth{env:lab})
```

This function relates to handling intervals with no data within the series set and supported scope. Behavior also depends on metric type, interpolation, and aggregation steps.

Do not treat it as a command to "create source data equal to 0 in all cases". In particular, when no series exists or the entire window has no data, do not assume the result will match a source steadily sending zeros.

### When can zero-filling make sense?

For example, a sparse event metric where the convention states that having no events in a fully covered window equals a count of 0. You need to know the collection path is still running and the aggregation matches the data contract.

### When can it mask an incident?

If a queue gauge stops sending because read permissions were lost, filling zero can make the queue look empty. If an error metric loses its own pipeline while requests still report data, filling zero on errors can make the error rate look better than reality.

Zero can also satisfy an alert condition or a normal condition depending on the expression. Do not assume using `default_zero` always resolves no-data in the intended direction.

Test on lab data with a known sample gap before putting this handling into critical monitors.

## 9. Count and rate follow different rules from gauges

Modifiers like `.as_count()` or `.as_rate()` have aggregation and alignment behavior matching their metric types. Do not copy gauge interpolation reading directly onto every count or rate query.

Example query shape:

```text
sum:lab.requests{env:lab}.as_count()
```

The result must be read according to source type, rollup, window, and actually available data. Do not use query syntax as proof that the pipeline received every request.

### Two questions to separate

```text
Within this data and aggregation scope, what is the count?

Does the collection path fully cover system activity?
```

A query returning 0 may answer the first question per data rules without answering the second. Heartbeat signals, collector status, or independent checks may be required to assess coverage.

Do not fix missing data by turning every metric into a gauge or forcing every interval to zero. Preserve the semantics of each source.

## 10. Error ratios with zero or missing denominator

Consider three cases:

| Total requests | Failed requests | Interpretation |
| --- | --- | --- |
| 100 | 0 | Request error rate is 0% if both numbers share scope and coverage |
| 0 | 0 | No requests in confirmed scope; 0/0 is not a defined error rate |
| Missing | 0 or missing | Insufficient data to determine ratio |

Assigning 0% to every case can make a service receiving no traffic look identical to a service handling 100 requests cleanly.

### Choose behavior by operational question

For a service that only receives load at specific hours, zero requests may be normal. For a service expected to have continuous traffic, that may be a signal to investigate.

Track traffic, coverage, and error rate as related questions. Do not use a single ratio to interpret every state.

When computing ratios, keep numerator and denominator aligned in service, environment, window, and aggregation. Do not divide errors from one group by requests from another, or mix windows with differing data delays without evaluating them.

## 11. Missing one source can make totals or averages drop

Suppose three gauge sources have fresh values:

```text
A = 10
B = 20
C = 30
```

The sum of samples is 60 and the average is 20. If C no longer has new samples in the aggregation scope and the query only uses A and B:

```text
Observed sum = 30
Observed average = 15
```

A dropping graph does not necessarily mean total system load decreased. The set of participating sources changed.

With interpolation or holding old values, the shape can look different again. Therefore, when investigating a suspicious drop, check:

- Which hosts, pods, or instances have fresh data?
- Did the expected source set change due to scaling or rollouts?
- Did a tag change move a source into a different group?
- How does the query handle absent sources?

Do not alert on a pod terminated as planned just because its series stopped. Tie expectations to workload inventory and lifecycle.

## 12. Evaluating late-arriving data stage by stage

A practical verification sequence:

1. Confirm the sample or event was generated at the source.
2. Confirm the collector read or received the data.
3. Check submission errors, buffering, or backlog along the pipeline.
4. Confirm site, organization, and query scope.
5. Compare sample timestamp against appearance time.

If you only see an empty window, the appropriate conclusion is "data not yet observed", not yet "data is delayed".

Stronger evidence is the exact same sample with a clear timestamp or context existing at the source and appearing later. With aggregated metrics, cross-checking may require a small test and understanding window boundaries.

### Buffers have limits

A network fault can introduce delay and later recover. If data exceeds buffer limits or is dropped, part of it will never arrive. Do not assume every gap will fill if you wait longer.

Sampling, filtering, or exceeding retention also differs from data in transit. Check policies instead of repeatedly refreshing.

## 13. Designing freshness and coverage signals

You can add signals with clear meanings:

| Signal | Purpose | Limitation |
| --- | --- | --- |
| Periodic heartbeat | Know a component still emits signals on schedule | Must understand which stages it traverses |
| Last successful collection | Assess whether the collector can read the source | Does not prove all data reached query storage |
| Source data age | Know how stale a snapshot or business dataset is | Requires a reliable time source |
| Independent check | Know the service still responds from another vantage point | Does not cover all user scenarios |

For example, a data-age metric can represent seconds since the last source update, with a numeric value. Do not put every timestamp into a new tag.

If the collector itself stops running, the data-age metric may also lose samples. Therefore, handle no-data on the freshness signal itself, not just value thresholds.

A heartbeat traveling the data path helps detect silence on that path, yet an Agent heartbeat does not prove every application's instrumentation is working. Choose signals for the layer you want to verify.

## 14. Configuring no-data and evaluation delay by need

Before choosing no-data behavior, document:

```text
Which sources are expected to emit steadily?
What are the actual cadence and typical latency?
What duration without data requires action?
Are there expected quiet periods?
Who handles the source and who handles the pipeline?
```

Depending on monitor type, options may exist for window, data requirements, evaluation delay, or no-data notifications. Check the capabilities and semantics of the specific monitor type.

### Evaluation delay has a trade-off

Leaving room for late-arriving data can reduce evaluating an incomplete window. At the same time, it slows reaction to genuine impact.

Choose based on data behavior and service objectives. Do not use a large delay to hide a persistently broken pipeline.

### Test three distinct scenarios

- The source genuinely sends a zero value.
- The source stops sending samples within the inspection scope.
- The source sends data or causes it to appear late.

The same configuration can react differently across the three scenarios. Looking only at normal-traffic states is not enough to validate a reliable monitor.

## 15. Procedure for investigating a graph dropping to zero

1. Confirm correct organization, metric, tags, time range, and unit.
2. Read the query to see if fill, interpolation, modifiers, or division are present.
3. Look for evidence of whether zero came from the source or presentation.
4. Check source cadence and type: periodic, event-driven, or scheduled.
5. Compare current source set against expected set.
6. Check collector status and pipeline errors in the relevant window.
7. Compare timestamps for signs of late data or stale snapshots.
8. If needed, run a small lab test with explicit timing and source.
9. Document conclusions, evidence gaps, and next steps.

Do not generate heavy load just to make a graph show data. Do not edit monitors or force zero before knowing which quantity needs to be represented.

## 16. Short report template

```text
Metric / source type / unit:
Organization / site:
Tags and source set:
Time range, timezone:

Cadence and inactivity behavior:
Query, rollup, fill, or modifiers:
Is zero from source or presentation:
Collector and pipeline evidence:
Source timestamp and observation time:

Current classification:
- Confirmed zero
- Missing with unknown cause
- Evidenced late data
- Outside query scope or policy

Remaining unknowns:
Next verification step:
```

Do not put secrets, tokens, or sensitive payloads in reports. Use reference names and non-secret fields sufficient to reproduce the view.

## 17. Thought-practice exercise

A dashboard uses `default_zero` for a queue-depth gauge. After read permissions on the source were changed, the graph dropped to 0. An error-rate monitor also displays 0%, while the total-request metric has no new samples. The on-call engineer concludes the system has lower load and is healthier.

Answer the following:

1. Which zeros could have been created by presentation?
2. What evidence is required to assert the queue is empty?
3. Why does a missing denominator not equal a 0% error rate?
4. How would you inspect the query and recent data?
5. What freshness or coverage signals are needed to avoid confusion?
6. If old data appears late after fixing permissions or connectivity, what should be recorded?
7. How can you test no-data behavior in a lab without affecting production?

An answer is satisfactory when it separates measured values from fill, does not treat 0/0 as 0%, and checks the source set and timestamps before concluding recovery.

## 18. Self-check

1. How do source zero and query-generated zero differ in evidence?
2. How does a missing group differ from having no series matching a query?
3. How can interpolation or holding values hide missing data?
4. Why can a sample with a fresh timestamp still contain stale source content?
5. When can late-arriving data cause past queries to change?
6. What conditions must hold when computing a ratio from two metrics?
7. Why can losing one source cause a sum or average to drop?
8. What does an Agent heartbeat prove and what does it not prove?
9. What trade-off does delayed evaluation have with detection time?

Answer in terms of source value, coverage, timestamp, and query operation. When these layers are clear, you can distinguish a quiet system, a true zero state, and a loss of observability.