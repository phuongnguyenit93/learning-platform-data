# Distinguishing Analysis Charts from Monitor Evaluation Conditions

You see a spike crossing the threshold line on a dashboard, yet the monitor remains in the OK state. In another scenario, the chart has already dropped, while the monitor is still in ALERT. Both can be correct behavior if the evaluation condition differs from how you are reading the chart.

Charts help explore data: trends, spikes, differing groups, and when changes occurred. A monitor turns an operational question into a rule evaluated repeatedly, then manages state and notifications. To explain why a monitor alerts or does not alert, you need to read the entire rule instead of only looking at the shape of the plotted line.

This lesson focuses on metric threshold monitors in Datadog. The examples use hypothetical metrics to clarify the calculations; replace them with real data and check the metric type, tags, and units before use. Logs, APM, RUM, service check, or Synthetic monitors have their own evaluation rules, so do not mechanically apply every formula in this lesson to every monitor type.

After this lesson, you will be able to:

- Distinguish source data, evaluated value, state, and notification.
- Read the two aggregation layers in a metric monitor query.
- Explain the effects of evaluation window, frequency, and delay.
- Recognize the difference between the ratio of sums and the sum or average of ratios.
- Reconcile a dashboard with a monitor using the exact same group and time range.
- Turn an observation on a chart into a verifiable condition.

## 1. Two Tools Answering Different Questions

A chart can answer "How does CPU change throughout the day?", "Which region is slower?", or "Did the error spike appear near a deployment?". Users can zoom, reselect variables, change grouping, and test multiple hypotheses.

A monitor needs a question specific enough for the system to evaluate without waiting for a human reader: "Does the average busy value per worker over the last five minutes exceed 80%?".

| Aspect | Analysis chart | Monitor condition |
| --- | --- | --- |
| Immediate purpose | Observe and explore | Decide whether a condition is met |
| Scope | Can be changed during investigation | Defined in the query configuration |
| Time | Display range chosen by the viewer | Evaluation window at each evaluation run |
| Primary output | One or more series, tables, or numbers | Evaluated value per group and state |
| Threshold | May only be a reference marker | Part of the comparison rule |
| Missing data | May show gaps or fill behavior | Must have appropriate evaluation and state behavior |
| Next action | Reader chooses investigation direction | Update state, apply notification rules |

A horizontal red line on a dashboard does not automatically create a monitor. Likewise, a dashboard named "Production" does not make a monitor automatically inherit that dashboard's prod filter.

When starting from a chart, treat it as a hypothesis about the condition to monitor. You still need to specify the exact target, time, calculation, and reaction when data is missing.

## 2. Four Layers to Separate Clearly When Reading a Monitor

### 2.1. Source data

This is the data queried after applying the metric, tags, grouping, and related functions. It may already have been rolled up or aggregated; you should not assume every point on the screen is each raw sample sent by the application.

For example, a worker series has points over five minutes:

```text
30, 30, 30, 30, 95
```

These points show a spike. They do not yet tell you whether the monitor will compare 95, the average 43, or another value against the threshold.

### 2.2. Evaluated value

The monitor applies an evaluation rule to produce the value used for comparison. With the example above:

```text
average = (30 + 30 + 30 + 30 + 95) / 5 = 43
maximum = 95
minimum = 30
```

With the same data, the condition `average > 80` is not met, whereas `maximum > 80` is met. The difference lies in the configured question.

### 2.3. Monitor or group state

State indicates whether the monitor is in OK, WARN, ALERT, or a data state appropriate to its type and configuration. It can be affected by recovery thresholds, skipped evaluations, or other options.

Datadog tracks state per group; the result of a single evaluation and the retained state do not always match. A skipped evaluation may preserve the previous state. [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

### 2.4. Notification

Notification is the layer that sends content to configured people or integrations. Meeting a condition does not mean every data point or every evaluation sends a new message. Delivery also involves state transitions, recipients, routing, renotify, and notification configurations.

Datadog provides notification content with variables and destinations through integrations. When checking alerting, you need to check both the condition and the delivery configuration. [Monitor Notifications](https://docs.datadoghq.com/monitors/notify/)

```mermaid
flowchart LR
    A["Collected data"] --> B["Query and grouping"]
    B --> C["Window and aggregation"]
    C --> D["Evaluated value"]
    D --> E["Thresholds and state rules"]
    E --> F["Per-group state"]
    F --> G["Notification rules"]
```

If the on-call engineer does not receive a message, you need to identify which layer has the issue. Changing the threshold right away can mask a routing error or a skipped evaluation.

## 3. Reading a Metric Monitor Query Part by Part

Suppose the system has a GAUGE metric named `lab.worker.busy_pct`, in percentage units from 0 to 100. Each worker reports its own busy level; the data has tags `env`, `service`, and `worker`.

Illustrative query:

```text
avg(last_5m):avg:lab.worker.busy_pct{env:prod,service:report-worker} by {worker} > 80
```

Read from data scope to condition:

| Component | Meaning in the example |
| --- | --- |
| lab.worker.busy_pct | Worker busy level metric |
| env:prod, service:report-worker | Select only data within this scope |
| by {worker} | Create a separate series for each worker value |
| avg: in the metric query part | Aggregate matching source series within each group |
| avg(last_5m) | Take the average over the five-minute window for each group |
| > 80 | Threshold-exceeding condition |

Metric monitor configuration separates metric aggregation, group by, and monitor query aggregation. These choices must be read separately. [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/)

In this example, if each worker has only one source series at a given timestamp, the query's `avg` layer does not change that value. If a group contains multiple series, this aggregation layer becomes very important.

Do not read the query as "the worker exceeds 80% for five continuous minutes." It is asking whether the average value in the window exceeds 80. Spikes and dips inside the window can still exist.

### 3.1. Space aggregation

Space aggregation combines series at the same timestamp according to the selected scope and grouping.

Suppose two workers have steady busy levels:

| Worker | Busy level |
| --- | --- |
| worker-a | 90% |
| worker-b | 10% |

If you remove `group by` and average both, the value is 50%. The group-wide average condition `> 80` is not met. If evaluated separately per worker, `worker-a` can meet the condition `> 80`.

No single outcome is automatically right for every purpose. Monitoring the average capacity of the entire worker fleet and detecting a stuck worker are two different requirements.

### 3.2. Time aggregation

After obtaining a series for each group, the monitor needs an aggregation across the time window. In the query above, `avg(last_5m)` is this part.

The two `avg` keywords in the query may look similar, but they answer two different questions:

- Which series at the same timestamp should be combined?
- Which time points within the window should be combined?

A common mistake is seeing a dashboard use `avg` and assuming the monitor uses the same calculation. You must check which layer `avg` sits in.

## 4. Average, Max, Min, and Sum Create Different Conditions

For a typical threshold monitor, data within the window is reduced to a value for comparison. The meaning of `max` and `min` also depends on the comparison direction: alerting when high and alerting when low are read differently. [Monitor Aggregators](https://docs.datadoghq.com/monitors/guide/monitor_aggregators/)

Use an illustrative dataset of five time-aligned points:

```text
30, 30, 30, 30, 95
```

| Condition | Computed value | Is the condition met? |
| --- | --- | --- |
| avg > 80 | 43 | No |
| max > 80 | 95 | Yes |
| min > 80 | 30 | No |
| min < 40 | 30 | Yes |
| max < 40 | 95 | No |

This table describes the comparison on a hypothetical complete dataset. In a real system, you must also account for missing data, interpolation, rollup, and whether the window can be evaluated.

### 4.1. Average: operationally meaningful average level

Average is useful if you care about high utilization sustained long enough to raise the average. However, average can hide short spikes.

For example, a queue normally has 5 jobs, spikes to 100 for one minute, and then drains completely. The average over a long window may stay below the threshold, while one group of customers still waits a long time. If the user impact is wait time, you may need a metric that reflects wait time instead of just switching `average` to `max`.

Choosing an aggregator must be tied to the consequence you need to detect.

### 4.2. Max: caring whether a spike exceeds the threshold in the window

With an "above" condition, `max` is sensitive to a single high point. As long as the spike remains in the window, the `max` value stays high even if the latest point has returned to normal.

This is why a chart at the current minute has already dropped while a monitor using `max` can still be in ALERT. The reader is looking at the latest point, whereas the monitor is looking at the entire window.

A `max` over rolled-up data is still a `max` over the post-query series. If a short spike was averaged out in an earlier bucket, using `max` at the monitor layer cannot recover the original sample lost during aggregation.

### 4.3. Min: caring that all observed points are high

With an "above" condition, `min > threshold` requires even the lowest point in the window to remain above the threshold. This is closer to requiring a sustained high level, but only across the points queried and evaluated.

You should not call it absolute proof that the quantity is continuously high at every instant. For instance, if the system has only one high sample and then loses data, missing-data handling determines whether the monitor is evaluated and what state it takes.

With a "below" requirement, the roles reverse: `min` detects a single low point, while `max < threshold` requires all observed points to be low.

### 4.4. Sum: does the sum fit the data type?

If a count metric represents the number of errors in intervals, summing the appropriate intervals can answer "How many errors occurred in the window?".

If a gauge represents the number of queued jobs, summing snapshots of 10, 10, 10 does not mean there were 30 distinct jobs. It may still be the same 10 jobs across three measurements.

Units help reveal semantic errors:

- Errors in the window: a total count of events.
- Requests per second: a rate.
- Queued jobs: a level existing at the time of measurement.
- Response time: a quantity measured per request or set of requests.

Do not choose `sum` simply because you want a more sensitive monitor. First, you need to know what quantity that sum represents.

## 5. Display Range, Evaluation Window, and Evaluation Frequency

These three concepts are often lumped together as "time".

| Concept | Question | Example |
| --- | --- | --- |
| Display range | How long a range is the reader viewing? | Dashboard displays 24 hours |
| Evaluation window | Over what interval does one monitor run fetch data? | last_5m |
| Evaluation frequency | How often does the system perform an evaluation? | Once per minute under typical configuration |
| Evaluation delay | How far back in the past does the window end? | evaluation delay of 120 seconds |

Datadog typically evaluates every minute for windows under 24 hours; larger windows or custom schedules may have different frequencies. Source Data and Evaluated Data in the configuration screen help inspect raw query data and evaluation behavior separately. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/)

### 5.1. A rolling window does not wait for each five-minute block to finish

With a five-minute window, consecutive evaluations have overlapping data:

```text
Run at 12:00 → five-minute interval before 12:00
Run at 12:01 → five-minute interval before 12:01
Run at 12:02 → five-minute interval before 12:02
```

This example assumes a per-minute schedule and no evaluation delay. Exact boundary timestamps also relate to data buckets; the diagram's purpose is to illustrate a sliding window.

Do not interpret `last_5m` as "only check at 12:00, 12:05, 12:10." Also do not treat a single high point appearing in two overlapping evaluations as two independent incidents.

### 5.2. A longer window changes detection characteristics

A longer `average` window typically makes short fluctuations affect the average less. In return, a sudden incident may take longer for the value to cross the threshold, and recovery time also changes.

Suppose before the incident a worker is steady at 20%, then rises to 100%. With uniform samples and a five-minute window:

| Composition in the window | Illustrative average |
| --- | --- |
| Four old minutes at 20%, one new minute at 100% | 36% |
| Three old minutes at 20%, two new minutes at 100% | 52% |
| One old minute at 20%, four new minutes at 100% | 84% |

An `average > 80` monitor does not detect the first high sample immediately in this example. That is a consequence of the rule, not evidence that the monitor is slow due to a technical bug.

If operational requirements demand faster detection, revisit the metric, window, and aggregator. Do not automatically lower the threshold without checking the impact on normal periods.

### 5.3. Evaluation delay shifts the window

According to the Datadog API, `evaluation_delay` is the number of seconds to shift the data evaluation time backward, useful for backfilled metrics. [Monitor API — evaluation_delay](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

Suppose:

```text
Evaluation time: 12:00
Window: 5 minutes
Evaluation delay: 2 minutes

Data range to inspect: approximately 11:53 to 11:58
```

Comparing the monitor against a dashboard point at 12:00 will be misaligned in context. Look at the range the monitor actually evaluates.

Delay does not mean waiting two minutes and rechecking the same condition based on the previous state. It changes the data range queried on each evaluation. Choose delay based on observed data latency and response needs, rather than applying one generic number to every source.

### 5.4. Distinguishing the types of waiting

| Configuration or phenomenon | Primary effect |
| --- | --- |
| Evaluation window | Amount of history used for each calculation |
| Evaluation delay | Shifts the window into the past |
| New group delay | Postpones starting evaluation for a new group |
| Require full window | Data condition required for an evaluation to run |
| Renotify | Sends reminders as configured after a matching state exists |

New group delay serves new groups, such as a worker starting up. It does not replace evaluation delay for a late-arriving data source. Nor do these mechanisms mean "the quantity must be continuously bad for exactly N minutes."

## 6. Charts Change When Zooming: What Does That Tell You About the Monitor?

### 6.1. Displayed points may already be rolled up

Datadog automatically aggregates points so a chart fits its display range. The rollup interval depends on the query and display; custom rollup controls aggregation within buckets. [Rollup Documentation](https://docs.datadoghq.com/dashboards/functions/rollup/)

A 30-second spike may look very clear on a 15-minute view, but less clear on a full-week view. You cannot conclude the monitor should have a different state just because changing zoom alters the plotted curve.

To investigate, pin a short time range around the evaluation and use the monitor's exact query. If it still differs, continue checking time aggregation and functions.

### 6.2. Rollup is not the evaluation window

Example:

```text
.rollup(avg,60) → aggregate samples into 60-second buckets as specified.
avg(last_5m)    → evaluation over a five-minute window.
```

Both steps can appear together, but they do not replace each other. In a simple pipeline, the monitor can receive a series of buckets and then compute the average over the window.

Bucket alignment also matters. Datadog documentation notes that rollups in monitors can misalign with the evaluation window, creating incomplete buckets; it is usually best to avoid adding rollup without a clear reason. [Rollups in Monitors](https://docs.datadoghq.com/dashboards/functions/rollup/#rollups-in-monitors)

Do not add moving averages or custom rollups just to make a graph "look like" the desired condition. Every added function must be justified by signal meaning and its effect on detection latency.

### 6.3. A Query Value is not necessarily the monitor value either

A single-number widget seems close to a monitor because it reduces data to one number. However, that number might use `last`, `avg`, `max`, or `sum` over a different range, or even a different scope due to template variables.

To use it to reconcile an evaluation, you must match:

- The same metric and query functions.
- The same scope and group.
- The same data range, including evaluation delay.
- The same calculation and order of operations.
- The same unit.

Especially for formulas with `as_count()`, do not recreate them with a division on a dashboard and assume all aggregation layers are equivalent.

## 7. Error Rate: The Same `a/b` Formula Can Still Mean Different Things

### 7.1. Two different questions

Suppose an API has two minutes of aligned data:

| Minute | Failed requests | Total requests | Per-minute rate |
| --- | --- | --- | --- |
| 1 | 10 | 100 | 10% |
| 2 | 1 | 1,000 | 0.1% |

There are at least two calculations:

```text
Average of the two rates:
(10% + 0.1%) / 2 = 5.05%

Rate of total requests:
(10 + 1) / (100 + 1,000) * 100 = 1%
```

One gives each minute equal weight. The other gives each request equal weight. Both can have analytical value, but you cannot call them the same condition.

If the requirement is "the rate of failed requests in the window," the ratio of sums usually reflects the request set in the window more directly. The denominator must cover the same set as the numerator, and failed requests must be an appropriate subset of total requests.

### 7.2. `as_count()` has its own evaluation path

In Datadog monitors, a formula with `as_count()` uses an evaluation path that performs time aggregation before arithmetic; the standard path applies the formula first and then aggregates over time. Documentation recommends `sum` combined with `as_count()` for error rates using this aggregation approach. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

With an illustrative COUNT metric:

```text
sum(last_5m):
sum:lab.api.failed_requests{env:prod,service:billing-api}.as_count()
/
sum:lab.api.requests{env:prod,service:billing-api}.as_count()
> 0.02
```

The query is wrapped onto multiple lines for readability; when entering it, use query syntax accepted by the editor. Here, the threshold `0.02` corresponds to a 2% rate because the formula is not multiplied by 100.

This condition has the intended meaning that total failed requests divided by total requests in the window exceeds 2%. It is only appropriate if the metrics have the assumed consistent counting model, scope, and tags.

If the formula displays multiplied by 100, the threshold must be on the same percentage scale. Conversely, keeping the ratio from 0 to 1 means you must not enter a threshold of `2` to represent 2%.

### 7.3. Example of differing from a chart

Suppose a dashboard plots the rate per bucket, and one bucket has 10% errors. A five-minute total-rate monitor can still stay below 2% if most requests in the other buckets succeeded.

Concluding "the rate line crossed 2%, so the monitor missed it" is only valid when that line represents the exact quantity the monitor evaluates. You must first recompute the sums of the numerator and denominator within the window.

Similarly, taking the `sum` of per-bucket rates does not produce the request rate of the window. A number that grows when extending the display range may just be the sum of many rates, not worse service quality.

### 7.4. No requests is not a 0 error rate by default

If the denominator is 0, division has no normal ratio value. If there are very few requests, a single error also creates a large ratio.

Therefore, distinguish between:

- Having enough traffic for a meaningful rate evaluation.
- Having no traffic when that is normal behavior.
- Having no data because the collection path has an issue.
- The numerator and denominator sources not arriving at the same time.

The formulas above do not automatically solve all of these cases. You may need a traffic condition, an additional monitor, or an appropriate collection model. The choice depends on the operational question and monitor type; do not fill every gap with zero just to make states look stable.

## 8. Group By Affects Both the Condition and Alert Scope

### 8.1. Combined evaluation vs. separate evaluation

A dashboard may plot one line per region to aid comparison. A monitor can evaluate one service-wide value, or a value per region, depending on the query.

Suppose the worker data is:

| Region | Worker | Busy |
| --- | --- | --- |
| region-a | worker-a | 95% |
| region-a | worker-b | 95% |
| region-b | worker-c | 10% |
| region-b | worker-d | 10% |

The overall average is 52.5%. The `region-a` average is 95%. If the requirement is to detect a saturated region, an overall average can mask the problem.

Write down the accountable unit explicitly: one worker, one queue, one region, one service, or the entire system.

### 8.2. Evaluation groups and notification groups

Notification granularity can be configured separately within the bounds of the query's groups. The `notify_by` API option lets you select a subset of the group-by tags; `["*"]` uses simple alert notification behavior. [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

Therefore, receiving one notification does not by itself mean the query has only one group. Conversely, multiple bad groups do not necessarily mean each group always sends an independent message under every configuration.

When investigating, select the right group on the monitor status page. Do not compare group `worker-a` against a widget aggregating all workers.

### 8.3. Monitor metadata does not replace data filters

Attaching management tags like `team` or `env` to the monitor object helps with organization and routing. To select prod data, the data query still needs an appropriate scope.

A monitor name containing "prod" or a management tag `env:prod` is not enough to prove the query excludes staging. You must read the `from`/filter clause in the query, just like checking conditions in a data query.

In addition, check whether the `group by` tag is present on the metric. An `N/A` group may appear on a dashboard yet not be evaluated like a regular metric monitor group. [Troubleshooting No Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

## 9. Missing Data and Insufficient Windows

### 9.1. Three states to distinguish

| State | Example | Operational meaning |
| --- | --- | --- |
| Value 0 sent | Worker reports queue depth = 0 | Observation exists and its value is 0 |
| No matching events | No error logs in the interval | Depends on query type, counting method, and collection path |
| No metric points | Agent or application stopped sending | Current value of the quantity is unknown |

You should not infer "no errors seen" as "healthy service" if the data pipeline also stopped working. For a regularly reporting metric, signal loss and low value are two distinct conditions.

### 9.2. Require full window is a data condition

Metric monitors have an option to require or not require a full window. Datadog uses buckets and specific criteria to determine whether a window is full; if not met, the evaluation may be skipped and the state preserved. It is not a requirement that every continuous instant has a sample. [Metric Monitor — Data Window](https://docs.datadoghq.com/monitors/types/metric/#data-window)

For example, a metric only emits a few points spaced far apart. A dashboard spanning one hour can still draw a line, whereas a short-window monitor has little data to evaluate. Enabling full window can cause some evaluations to be skipped.

The solution must start from the source characteristics: emission frequency, latency, metric type, and what having no samples means. Do not enable full window with a vague goal "to be more accurate" and then overlook that the monitor no longer evaluates as expected.

### 9.3. Fill and interpolation can change the question

A continuous plotted line may contain interpolated or filled values. That does not guarantee the source emitted continuously.

For division, missing or bucket-misaligned numerators and denominators can make results invalid or lead to skipped evaluations. Datadog recommends considering fill behavior by metric type and avoiding arbitrary interpolation of counts/rates. [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/)

Before adding a fill, describe what the added value means. If "keep last value" means a worker that stopped reporting is still treated as 90% busy, that is changing the state assumption, not just making the chart look nicer.

### 9.4. Choose missing-data behavior by meaning

Different monitors and query types have different missing-data handling options. When configuring, check the exact available options and resulting states; do not assume every monitor handles them the same way.

Design principles example:

- Regularly reporting heartbeat metric: signal loss is a condition that must be detected.
- Event-driven error count: no events occurring may be normal, but you need to know the collection path is still working.
- Failed request rate: a missing denominator must be handled differently from a denominator with requests and a numerator of 0.
- Terminated resources: distinguish normal lifecycle from abnormal signal loss.

This policy belongs to the monitor definition. A dashboard still displaying old data does not prove the monitor is currently evaluating new data.

## 10. Recovery Threshold Explains Some States That Seem Slow

Suppose a monitor alerts when the evaluated value `> 80`, and the recovery threshold is `70`.

| New evaluated value | If previously in ALERT |
| --- | --- |
| 90 | Still exceeds threshold |
| 75 | Has not reached recovery threshold |
| 65 | Passed recovery threshold downward |

The recovery threshold creates separation between the alert entry condition and recovery condition, helping reduce rapid state flapping around a single boundary. The specific comparison direction and sign depend on the alert condition. [Recovery Thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/)

Therefore, if a dashboard has a reference line at 80 and the current value is 75, the ALERT state is not necessarily wrong. Check both the recovery threshold and the window aggregation.

Combined with `max(last_5m)`, you have two distinct reasons why the state has not recovered:

1. The old spike is still inside the window, so the evaluated value remains high.
2. The evaluated value is below the alert threshold, but has not reached the recovery threshold.

These two causes must be checked separately. Do not use "the monitor has latency" as a catch-all explanation without specifying whether you mean the window, evaluation delay, or recovery rule.

## 11. Reading the Charts on the Monitor Page Correctly

### 11.1. History and Evaluation

The History Graph shows the query's data; the Evaluation Graph shows the value after applying the window evaluation rule. The two graphs can differ in values and time alignment, especially when formulas or evaluation delay are involved. [Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/)

In the worker example:

```text
History in the window: 30, 30, 30, 30, 95
Evaluation of avg:     43
```

Comparing threshold 80 against 95 only explains one History point. To explain the `average` monitor, compare 80 against 43 at that evaluation.

On the configuration screen, Source Data and Evaluated Data provide the two corresponding views. Preview helps check expected behavior with the current configuration, but does not replace understanding the data and operational conditions.

### 11.2. Current preview and historical state

When you edit the window or threshold and view the historical preview, you are asking how the current configuration would evaluate that data. You should not assume it is exact proof of every configuration that was in effect at past times.

When investigating a real alert, record the configuration active at the time of the alert, the group, and the relevant timestamp. Only then compare against the new candidate configuration being tested.

### 11.3. Reproducing a single evaluation

A reconciliation workflow:

1. Pick a specific group and timestamp on the Evaluation Graph.
2. Record the evaluated value.
3. Determine the data window, including evaluation delay.
4. Inspect the source points within that exact window.
5. Verify space aggregation, time aggregation, and formula.
6. Compare the result against threshold, recovery, and data status.
7. Only after explaining the state, check the notification layer.

You can use a Notebook or Query Value to help compute a value over a fixed range, but you must reproduce the exact calculation. With `as_count()`, inspect the sums and division separately rather than just looking at a rate curve.

## 12. Three Common Scenarios

### 12.1. Line crosses threshold, yet monitor does not ALERT

Worker data over five minutes is 30, 30, 30, 30, 95. The dashboard plots the line and a marker at 80. The monitor uses `avg(last_5m) > 80`.

The evaluated value is 43, so the condition is not met. The spike of 95 is a signal worth analyzing, but it does not satisfy the chosen average rule.

Directions to consider:

- If a short spike causes consequences requiring action, evaluate `max` or an appropriate impact metric.
- If the goal is sustained high busyness, `average` may be appropriate.
- If busyness does not reflect user wait time, add a wait or latency metric.

Do not switch to `max` just because you want the chart and state to share the same color. The decision must be based on what needs to wake the on-call engineer.

### 12.2. Latest line is normal, yet monitor is still ALERT

The monitor uses `max(last_5m) > 80`. A point of 95 just occurred, followed by new points all at 30.

While the 95 point remains in the window, `max` is still 95. Only after it leaves the window can the evaluated value drop. If there is an evaluation delay or recovery threshold, account for those two settings as well.

An explanation for the on-call engineer should be specific: "The monitor evaluates max over five minutes; the 95 spike is still inside this evaluation's window." That statement is more useful than "Datadog updates slowly."

### 12.3. Dashboard has data, yet monitor does not evaluate as expected

The dashboard displays all environments over 24 hours; the monitor only selects prod, groups by `worker`, and uses `last_5m`.

After narrowing the dashboard down to prod, some series disappear due to missing the `worker` tag. The remaining ones have sparse data and arrive late.

Here there are multiple independent discrepancies:

- Different environment scope.
- Missing `group by` tag.
- Window shorter than the display range.
- Data arrival timing affecting evaluability.

Each difference must be fixed or confirmed. Lowering the threshold does not give the monitor more valid data.

## 13. Turning an Observation into an Operational Condition

### Step 1: Write the impact and target

Initial example: "The worker looks very busy."

Rewrite as a requirement: "Detect each worker of `report-worker` in prod having high average busyness, because it can increase job wait time."

This sentence still needs validation of the relationship with wait time, but it specifies the scope and evaluation unit clearly.

### Step 2: Confirm the metric measures what you need to know

What percentage is busy: CPU, active threads, processing slots, or a custom definition? How often is it emitted? Does one worker have multiple series per queue?

If the metric lacks a clear definition, pause threshold selection to clarify the data. A syntactically valid query cannot fix a semantically wrong measurement.

### Step 3: Choose the aggregator according to the question

| Operational question | Calculation direction to consider |
| --- | --- |
| Does a single spike matter? | Max over an appropriate window |
| Does a high average level cause impact? | Average |
| Are all observed points high? | Min with an above-threshold condition |
| How many errors occurred in the window? | Sum over an appropriate count model |
| What fraction of requests failed? | Ratio of total errors to total requests |
| Is one group masked by an overall average? | Group by the exact affected unit |

This table is a design guide, not a one-size-fits-all formula for every source. You must check trade-offs among fast detection, noise, and impact severity.

### Step 4: Choose timing and data policy

Specify explicitly:

- Evaluation window.
- Expected frequency by configuration type.
- Data latency and evaluation delay if needed.
- New group handling.
- Require full window.
- Behavior when no data points exist.

Do not use a single "duration" field to cover all these decisions in a specification.

### Step 5: Choose threshold and recovery with evidence

Use data from normal periods and impact periods to see whether the condition distinguishes the two cases. Document the threshold unit and operational rationale.

The threshold 80 in this lesson only illustrates the calculation. It is not a general recommendation that every worker, CPU, or pool should alert at 80%.

### Step 6: Prepare the investigation path

The notification should guide the recipient to the data for the exact group and time range. For the worker example, the path could be:

```text
Worker busy monitor
→ queue wait and oldest job age
→ logs/traces of slow jobs
→ resources and dependencies
→ team-agreed remediation runbook
```

A monitor's value comes from supporting decisions. If the condition triggers yet there is no follow-up action or evidence, reconsider the priority level and workflow design.

## 14. Reconciliation Checklist When Dashboard and Monitor Differ

| Check | What to record | Signs of mismatch |
| --- | --- | --- |
| Metric | Name, type, definition | Similar names but different sources |
| Unit | Seconds, ms, bytes, ratio, percent | Display converts units while threshold keeps another scale |
| Scope | env, service, region, other tags | Dashboard uses variables, monitor uses different fixed filters |
| Group | Group-by tags and viewed group | Comparing one group against the overall average |
| Space aggregation | avg, sum, min, max across series | Bad worker averaged with healthy workers |
| Time aggregation | avg, min, max, sum over window | Comparing a spike against average |
| Formula | Numerator, denominator, calculation order | Ratio of sums differs from average of ratios |
| Rollup and functions | Bucket, moving rollup, fill | Displayed points were smoothed |
| Window | Source range of the evaluation run | 24-hour dashboard vs. five-minute monitor |
| Delay | Lookback offset and new group | Comparing wrong timestamps |
| Missing data | Samples, tags, timestamps, evaluability | Stale state mistaken for a fresh result |
| Recovery | Recovery condition | Below alert threshold yet not recovered |
| Notification | State, recipients, routing | Condition met yet no message at expected destination |

This order moves from data to calculation to operations. It helps avoid fixing one layer while the root cause lies in another.

## 15. Practice Exercises with Small Calculations

### Part A: Comparing aggregators

Suppose a gauge has aligned points in the window:

```text
20, 20, 90, 90, 90
```

Compute:

1. Average.
2. Max.
3. Min.
4. Which condition is met if the threshold is `> 80`?
5. Is the latest value enough to deduce the average result?

Reference result: average is 62, max is 90, min is 20. Only `max > 80` is met on this dataset. The final value 90 does not tell you the window-wide average.

### Part B: Overall scope vs. grouped scope

Two regions have window averages:

```text
region-a = 92
region-b = 12
```

Assume each region has one series with equal weight in the example.

1. Compute the overall average.
2. Compare against `> 80`.
3. Compare against a monitor evaluating each region separately.
4. Write the two different operational questions the two configurations answer.

Reference result: overall average is 52. An overall average monitor does not meet the condition; group `region-a` meets it if evaluated separately with the same threshold and sufficient data.

### Part C: Ratio of sums and average of ratios

Use the data:

| Interval | Errors | Requests |
| --- | --- | --- |
| A | 4 | 20 |
| B | 6 | 980 |

1. Compute each interval's rate.
2. Compute the average of the two rates.
3. Compute the ratio of sums.
4. If the threshold is 5%, how do the outcomes differ?

Each interval's rate is 20% and approximately 0.6122%. The average of the two rates is approximately 10.3061%, while the ratio of sums is 1%. The two weighting methods yield different decisions.

### Part D: Matching evaluation time

Suppose a monitor is evaluated at 16:10, with a ten-minute window and a three-minute delay.

1. Determine the approximate data range to reconcile.
2. Explain why a source point at 16:10 is not part of the corresponding data.
3. Record both absolute timestamps and timezone in the investigation notes.

Approximate reconciliation range is 15:57 to 16:07. Timestamp 16:10 is when the evaluation ran, whereas the source window was shifted backward.

### Part E: Checking in Datadog

In a learning environment, pick a metric with data and a small scope:

1. Plot the source query.
2. Open a matching metric threshold monitor configuration.
3. Compare Source Data and Evaluated Data.
4. Switch `average` to `max` in preview and note the difference.
5. Inspect a missing-data case or a scope with no data.
6. Record the full configuration so someone else can reproduce the reconciliation.

Only send test notifications to destinations permitted in the learning environment. Clicking test notification checks the delivery path; it does not by itself prove the data condition will trigger properly in production.

## 16. Self-Check Questions

1. Why is a spike on a dashboard not enough to prove an `average` monitor must ALERT?
2. How do the two `avg` layers in a metric monitor query differ?
3. Why can `max(last_5m)` remain high when the latest point has already dropped?
4. Does `min > threshold` prove the quantity was continuously high during every second?
5. Why is the `sum` of a `queue depth` gauge not the total number of jobs created?
6. How does evaluation delay differ from new group delay and renotify?
7. Why does the overall request error rate differ from the average of per-minute rates?
8. When a monitor uses `as_count()`, what order of operations must you pay attention to?
9. What does a skipped evaluation mean for the currently displayed state?
10. Why should you check the query scope instead of inferring it from the monitor name or management tags?
11. Does previewing with a new configuration prove that historical configurations behaved the same way?
12. What should you check before changing the threshold because no notification was received?

You have mastered this lesson when you can pick a group and an evaluation timestamp, identify the exact source data, and calculate for yourself why the condition is or is not met. At that point, charts serve as verification and investigation tools; monitors are clearly specified rules backed by appropriate data and concrete response paths.
