# Evaluation Window, Aggregation, and Evaluation Frequency

A monitor with the right threshold can still react unexpectedly if the wrong time range or aggregator is chosen. For the same metric, "a single high spike," "a high ten-minute average," and "total events since the start of the day" are three different conditions.

In Datadog, three components must be designed together:

- **Evaluation window**: the data interval used for each evaluation.
- **Aggregation**: how data within that scope is turned into a value for comparison.
- **Evaluation frequency**: the schedule or frequency at which the system runs evaluations.

This lesson explains how these three components work together, how they affect detection and recovery times, and how to verify a configuration using small datasets. The focus is on metric threshold monitors; examples use hypothetical metric names and figures. Do not apply these calculations verbatim to service checks, anomaly monitors, or Synthetic monitors because those types follow their own rules.

## 1. Describing a Single Evaluation Before Choosing Configuration

Suppose you need to track the age of the oldest job in a queue. The illustrative GAUGE metric `lab.queue.oldest_age` has units of seconds. One collector is responsible for sending a representative value for each queue, along with tags `env`, `service`, and `queue`.

The initial question "Is the queue getting slow?" needs to be made concrete:

> For each queue of the reporting service in prod, does the average oldest job age over the last ten minutes exceed 300 seconds?

From this sentence we can specify:

| Decision | Illustrative choice |
| --- | --- |
| Target | Each queue |
| Data | Oldest job age, in seconds |
| Scope | `env:prod`, `service:reporting` |
| Time aggregation | Average |
| Window | Rolling ten minutes |
| Condition | Greater than 300 seconds |
| Evaluation schedule | Default schedule matching the window type |
| Missing data | Specified separately per collection contract |

The numbers are purely illustrative. A job age of 300 seconds may be normal for a background task and unacceptable for another task. Thresholds must be grounded in processing requirements and real impact.

A conceptual model for a simple gauge:

```text
Source data for group g
→ select the evaluation run's data range
→ aggregate as defined
→ obtain value E_g
→ compare against threshold
→ apply state rules
```

Formulas with counts or ratios can use a different order of operations. Thus, the model above helps frame questions, but does not replace reading the exact query and evaluation path.

## 2. Distinguishing Time Points

### 2.1. Data timestamp, arrival time, and evaluation time

There are at least three distinct points in time:

| Time point | Meaning | Example |
| --- | --- | --- |
| Data timestamp | The time the measurement represents | Queue measured at 10:00 |
| Data arrival time | When the platform received that point | Point arrives at 10:02 |
| Evaluation time | When the monitor runs the query | Monitor evaluates at 10:03 |

If data arrives late, an evaluation at 10:01 may not see the point with timestamp 10:00. Looking back at history later, you may see the backfilled point. That does not prove the point was available at all earlier evaluations.

When investigating an alert, ask when data was available rather than looking only at the current state of historical data.

### 2.2. Window is not frequency

"Last 10 minutes" means each run takes a ten-minute interval. It does not mean the monitor only runs every ten minutes.

A configuration can evaluate every minute and look back ten minutes each time. The windows will overlap. This is the intended behavior of a rolling window, allowing a condition to be detected between ten-minute marks.

### 2.3. Window is not display range

A dashboard displaying seven days does not make the monitor evaluate seven days. Conversely, a `last_10m` monitor can be viewed on a one-day history chart to inspect multiple evaluation runs.

When reproducing an evaluation, determine that exact run's source range. The full screen range is only the presentation span.

## 3. Rolling Window: Fixed Length Sliding Over Time

Datadog supports rolling windows and cumulative windows. With a rolling window, the length stays fixed while the start point shifts with the evaluation time. [Configure Monitors — Evaluation Window](https://docs.datadoghq.com/monitors/configuration/#evaluation-window)

Suppose a ten-minute window, no evaluation delay, illustrative per-minute schedule:

| Evaluation run | Approximate data range |
| --- | --- |
| 10:20 | 10:10–10:20 |
| 10:21 | 10:11–10:21 |
| 10:22 | 10:12–10:22 |

The word "approximate" here avoids equating the diagram with boundary inclusion rules or bucket alignment. When checking for real, use the exact timestamps and data in the evaluation screen.

```text
Time:      10:10  10:11  10:12              10:20  10:21  10:22

Run 10:20: [-------------------------------]
Run 10:21:        [-------------------------------]
Run 10:22:               [-------------------------------]
```

### 3.1. One point participates in multiple evaluations

A spike at 10:18 can sit inside multiple consecutive windows. Therefore:

- Evaluations are not independent incident samples.
- `Max` can remain high after the latest point has dropped.
- `Average` changes gradually as old points leave the window and new points enter.
- The number of times a monitor evaluates the condition as true does not equal the number of distinct incidents.

Do not use the count of windows exceeding a threshold as an event count without defining how incidents are grouped.

### 3.2. Rolling windows fit near-present questions

Examples:

- Average utilization over the last ten minutes.
- Error count over the last five minutes.
- Latency or job age over a recent interval.
- Failed request rate over an operational window.

A rolling window does not naturally express "since the start of the shift," "today," or "current month." A 24-hour window can always span parts of two calendar days.

## 4. Cumulative Window: Starting at an Anchor and Expanding Within a Cycle

A cumulative window answers a question from a cycle start anchor up to the time under evaluation. It is useful when you care about an accumulated total, such as tasks completed since the start of the day.

The forms Datadog describes include Current hour, Current day, and Current month; Current month is for metric monitors. Start anchors can be configured per window type. [Configure Monitors — Cumulative Windows](https://docs.datadoghq.com/monitors/configuration/#cumulative-time-windows)

### 4.1. Comparing against a rolling window

Suppose the business day starts at 06:00 and the current time is 14:00:

| Window | Expected data range |
| --- | --- |
| Last 8 hours | Eight hours prior to 14:00 |
| Current day starting 06:00 | From 06:00 of the current cycle to 14:00 |

At exactly 14:00, the two ranges can match. By 16:00:

| Window | Expected data range |
| --- | --- |
| Last 8 hours | 08:00–16:00 |
| Current day starting 06:00 | 06:00–16:00 |

Cumulative retains the start of the cycle, whereas rolling keeps dropping older data as time moves forward.

### 4.2. The window expands and then starts a new cycle

A cumulative sum can grow throughout the cycle, then reset when transitioning to the next cycle. Thus, a sharp drop at the start of a cycle is not necessarily data loss.

For example, total reports exported today:

```text
08:00 → 2,000
12:00 → 7,000
17:00 → 12,000
Start of next cycle → accumulation restarts
```

If a monitor alerts on "total below 10,000" right from the start of the day, it will stay in a bad condition for hours even when progress is completely normal. A cumulative window alone is not enough to express a completion deadline; you need an appropriate check time or progress condition.

### 4.3. Timezones and business days

A business day needs a named anchor and an explicit timezone. For example, "06:00 Asia/Ho_Chi_Minh" is easier to verify than "start of day" when operators span multiple regions.

The Datadog API provides cumulative window anchor settings such as `hour_starts`, `day_starts`, `month_starts`, and `timezone`, with field combination constraints per schema. [Monitor API — scheduling_options](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

Do not copy a standalone JSON snippet into a real environment without checking the schema and UI options. Evaluation schedule timezones and window anchors must be confirmed separately; do not infer them from the local timezone displayed on a viewer's machine.

If an organization has regions using daylight saving time, check behavior on clock-change days. A "local calendar day" and "the last 24 hours" are not the same concept.

### 4.4. Do not use `cumsum()` to replace a cumulative window definition

A chart can apply a cumulative sum function over the viewed range. The displayed result changes as the viewed range changes.

Datadog documentation recommends avoiding `cumsum()` in monitors and using Cumulative Time Windows to define the evaluation period. [Arithmetic — Cumulative Sum in Monitors](https://docs.datadoghq.com/dashboards/functions/arithmetic/#cumulative-sum-in-monitors)

For a requirement like "how many records have been processed since the start of the day," define the start of the day and metric type first. Do not simply copy a cumulative sum function from a dashboard into a monitor.

## 5. Aggregation Has Multiple Layers

The word aggregation appears in several places, yet the layers do not share the same job.

| Layer | What does it combine? | Example |
| --- | --- | --- |
| Series aggregation | Co-temporal sources within scope or group | Sum depth across non-overlapping partitions |
| Bucket rollup | Points within each small interval | Average samples within a one-minute bucket |
| Monitor window aggregation | Values across the evaluation window | Max over ten minutes |
| Formula | Queries or quantities | Errors divided by total requests |

For each layer, state explicitly "aggregated over what" instead of just saying "use average."

### 5.1. Query reading example

Suppose each queue has one representative measurement source as described:

```text
avg(last_10m):max:lab.queue.oldest_age{env:prod,service:reporting} by {queue} > 300
```

In this example:

- Scope selects the exact environment and service.
- `by {queue}` creates one group per queue.
- `max` in the metric query takes the highest value among matching series within the same group, if multiple series exist.
- `avg(last_10m)` takes the time average over the window.
- The threshold is 300 seconds.

Metric monitors separate metric aggregation, group by, and monitor query aggregation into distinct configuration choices. [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/)

If a queue has multiple partitions and the goal is the oldest job age across the entire queue, `max` across partitions can fit that definition. If the goal is total backlog, you need a different metric and aggregator. Do not reuse the same calculation merely because both relate to queues.

### 5.2. Summing must avoid duplicate data

Suppose three workers all report the same depth of a shared queue as 100. Summing by worker yields 300, yet the queue still has only 100 jobs.

Conversely, three separate partitions with depths 100, 200, and 300 can be summed to a total backlog of 600 if the job sets do not overlap and the metric carries the same meaning.

Choosing series aggregation depends on data structure, not solely on widget type or monitor type.

## 6. Average, Max, Min, and Sum in the Evaluation Window

With a complete series aligned to even buckets, look at five values:

```text
40, 50, 60, 70, 300
```

| Aggregator | Result |
| --- | --- |
| Average | 104 |
| Maximum | 300 |
| Minimum | 40 |
| Sum | 520 |

Different calculations create different questions. Comparison direction ("above" or "below") also changes how `min` and `max` are interpreted. [Monitor Aggregators](https://docs.datadoghq.com/monitors/guide/monitor_aggregators/)

### 6.1. Average: typical level across evaluated points

With threshold `> 200`, the average of the dataset above does not meet it. One high point of 300 is not enough to push the average above 200.

Average generally dampens the effect of short fluctuations, though smoothing depends on window and data. In this lesson, numerical examples assume even, complete, equally weighted buckets; do not use an arbitrary five-raw-sample average to substitute for a full query with rollup, fill, or formulas.

### 6.2. Max: retaining spikes in the window

For an above-threshold condition, `max` fits when a single observed spike in the window is already significant. On the flip side, a noisy point can also exert strong influence.

While the 300 spike remains in the ten-minute window, the `max` value can still be 300 even if the latest point is only 40. When investigating state, check the spike's position in the window.

`Max` cannot fix an earlier rollup layer that already erased a spike. It only selects the peak from the data actually returned by the query.

### 6.3. Min: checking the lowest level across observed points

For an above-threshold condition, `min > 200` means even the lowest value in the window stays above 200. On complete data, this filters out cases with just a brief spike.

However, `min` does not by itself prove the quantity was high during every actual second if the source is sparse or drops samples. Data policies and window evaluability still must be considered.

For a below-threshold condition, `min` detects a single low point, while `max < threshold` requires even the highest points to remain low. Always read both the aggregator and the comparison direction.

### 6.4. Sum: confirm units after adding

Summing counts over appropriate intervals can yield total events in the window. Summing a job-age gauge is neither the total age of jobs nor the average wait time of work.

In the dataset above, 520 is merely the sum of the selected values. If they are five snapshots of the oldest job age, that number has no clear operational meaning for setting a threshold.

A helpful rule: after choosing `sum`, name the resulting quantity in a full sentence. If you cannot state "520 of what?", revisit the calculation.

## 7. Window and Aggregator Together Determine Detection Time

### 7.1. A step change

Suppose a gauge is steady at 10, then jumps to 90 and stays there. Data arrives on time, buckets are even, nothing is missing. The monitor uses `average` and alerts `> 70`.

With a ten-minute window, when only part of the window contains the new data, the average still mixes the old level 10 and new level 90.

| Minutes at level 90 in a ten-minute window | Illustrative average |
| --- | --- |
| 1 | 18 |
| 3 | 34 |
| 5 | 50 |
| 7 | 66 |
| 8 | 74 |
| 10 | 90 |

In this simple discrete model, it takes up to the row with eight high minutes for the average to exceed 70. A ten-minute window neither means always waiting a full ten minutes nor detecting on the very next evaluation.

### 7.2. Estimating by proportion of new data

If the old level is `L`, the new level is `H`, and the window has length `W`, under ideal conditions:

```text
Average ≈ L + (H - L) × τ / W
```

Where `τ` is the duration the new data has occupied the window, from 0 to `W`.

With `L = 10`, `H = 90`, and `threshold = 70`:

```text
10 + 80 × τ / W > 70
τ / W > 0.75
```

That means more than roughly 75% of the window must hold the new level in this model. A five-minute window and a ten-minute window will have different time sensitivities even with the same threshold.

This is an estimate for understanding design. Collection latency, rollup, incident timing relative to schedule, and missing data make actual times differ.

### 7.3. Changing the aggregator changes the requirement

On the same step change:

| Evaluation method, above-threshold condition | Intuitive behavior on ideal data |
| --- | --- |
| Max | Can trigger as soon as one high point enters evaluation |
| Average | Triggers once the new level occupies enough of the window |
| Min | Triggers once old low points no longer pull `min` below threshold |
| Sum count | Depends on events accumulated within the window |

Do not pick `max` just to react faster if a brief spike requires no action. A good monitor must satisfy both impact and noise requirements simultaneously.

### 7.4. Recovery is also affected by the window

When the quantity drops from 90 back to 10:

- `Max` can retain the old spike until the spike exits the window.
- `Average` falls gradually as new low data replaces old high data.
- `Min` can drop as soon as the first low point enters evaluation.
- A recovery threshold, if present, adds another state condition.

A short window is not always better than a long window. The team must evaluate detection time, recovery time, and susceptibility to noise together.

## 8. Evaluation Frequency: How Often Does One Run Occur?

Per Datadog's published default schedule:

| Evaluation window | Evaluation frequency |
| --- | --- |
| Less than 24 hours | One minute |
| 24 hours to less than 48 hours | Ten minutes |
| 48 hours and above | Thirty minutes |

Custom schedules can control frequency differently. [Configure Monitors — Evaluation Frequency](https://docs.datadoghq.com/monitors/configuration/#evaluation-frequency)

This table shows default evaluation frequency by window configuration, not metric emission intervals or dashboard refresh rates.

### 8.1. When a condition becomes true vs. when it is checked

Suppose an evaluated value starts exceeding the threshold right after a check. It will only be noticed on the next evaluation if the condition still holds and data is ready.

With evaluations spaced by `Δ`, schedule-induced waiting can range from near 0 to near `Δ` in an ideal model. Do not treat this observation as a notification delivery time guarantee, as other collection and processing stages exist.

### 8.2. High frequency does not substitute for a short window

A monitor running every minute that takes a one-hour average still evaluates a one-hour average. Running more frequently does not turn an average into a one-minute value.

Conversely, a query looking back ten minutes that runs only on a sparse schedule can miss meaningful moments between checks. Determine whether the monitor serves continuous tracking or deadline checking.

### 8.3. Estimating detection latency by component

You can break it down as:

```text
Observed response time
= impact of late-arriving data
+ impact of window and calculation
+ impact of evaluation schedule
+ impact of delay settings
+ processing and notification delivery time
```

Parts can overlap, so this is not a mechanical additive formula for computing SLAs. It is a way to avoid blaming a single cause for every delay.

If an `average` monitor needs most of its window filled with bad data, increasing evaluation frequency may not meaningfully cut latency. If data arrives five minutes late, a one-minute window will not make the signal appear any sooner.

## 9. Evaluation Delay: Selecting Mature Data

Evaluation delay shifts the source range backward into the past. It fits when data is sent late or backfilled, at the cost of evaluating new incidents later.

The Datadog API specifies delay in seconds. For example, a delay and `last_5m` define a five-minute window ending before the current time by the delay amount. [Monitor API — evaluation_delay](https://docs.datadoghq.com/api/latest/monitors/edit-a-monitor/)

### 9.1. Time formula for a rolling window

Let:

- `t`: evaluation execution time.
- `D`: evaluation delay.
- `W`: rolling window length.

Conceptual data range:

```text
End point   = t - D
Start point = t - D - W
```

Example:

```text
t = 15:40
D = 4 minutes
W = 12 minutes

End point   = 15:36
Start point = 15:24
```

When opening a dashboard to reconcile, use approximately 15:24–15:36, then verify the query's specific buckets and boundaries. Looking at data at 15:40 will be misaligned with this evaluation run.

### 9.2. Measure latency before choosing a delay

One way to gather evidence:

1. Identify what timestamp the metric represents.
2. Observe when the point becomes queryable.
3. Inspect multiple normal times and peak-load times.
4. Check whether the source backfills or updates points.
5. Choose a wait consistent with stability and response needs.

Do not pick a large delay just to eliminate No Data. If the cause is a wrong scope or a metric that stopped reporting, delay cannot fix the collection pipeline.

### 9.3. Window and delay solve different problems

Increasing the window brings more history into the calculation. Increasing delay moves the end boundary back into the past to wait for data readiness.

For example, with a ratio whose numerator and denominator arrive out of sync:

- A larger window can lessen the impact of the final bucket.
- A delay can avoid evaluating the incomplete trailing data.
- Both must be tested against ratio meaning and detection time.

Do not treat these as completely equivalent approaches.

## 10. Rollup, Full Window, and Sparse Data

### 10.1. Rollup has its own bucket boundaries

Rollup aggregates samples into interval points. Bucket boundaries do not necessarily align with the start and end points of the evaluation window.

Datadog notes that custom rollups in monitors can create boundary misalignment or incomplete buckets; if you must use one, consider adding delay matched to the rollup and check results. [Rollups in Monitors](https://docs.datadoghq.com/dashboards/functions/rollup/#rollups-in-monitors)

For example, a window much shorter than the rollup can have very few points or partial buckets. Changing the threshold does not fix missing time resolution.

Before adding a rollup, state why: do you need event totals per interval, a specific resolution, or just a smoother chart? The last reason is not enough to add a function to an operational condition.

### 10.2. Require full window is a condition to evaluate

Metric monitors allow requiring or not requiring a full window. Datadog determines fullness using buckets: the earliest bucket must have data and only a limited number of empty buckets are permitted per documented rules. If not met, the evaluation is canceled and state stays unchanged. [Metric Monitor — Data Window](https://docs.datadoghq.com/monitors/types/metric/#data-window)

Thus, full window neither means every second has data nor acts as a command to "wait a full W minutes after the bad condition starts."

For sparse metrics, weigh this option carefully. A window that looks populated at the end yet lacks the first bucket may fail the system's rule.

### 10.3. The window must match the data emission cadence

Suppose a source updates only once every ten minutes. A monitor using a two-minute window may miss new points on many runs, depending on the query and fill.

Options to evaluate:

| Option | Effect to understand |
| --- | --- |
| Increase window | Captures more points, but changes the calculation and latency |
| Add delay | Waits for data arrival; does not make the source emit more often |
| Change full-window policy | Changes the eligibility condition to evaluate |
| Fix collection path | Can improve actual cadence or latency |
| Intentional fill | Adds assumptions about values between samples |

No single option fits every source. For a heartbeat indicator, missing samples may itself be the incident to detect. For a periodic updater, a different definition may be needed.

### 10.4. Missing data is not a value of 0

A calculation with no points and a calculation receiving 0 must be handled separately. Specifically:

- Job age equal to 0 can mean an empty queue if the source follows that reporting contract.
- Missing job age can mean the queue does not exist or the measurement source stopped running.
- Missing requests leaves error rate without a normal denominator.
- A count with zero events and a broken collection pipeline can look identical without auxiliary signals.

Design the collection contract and missing-data policy alongside the monitor condition.

## 11. Aggregation in Formulas: Check Order of Operations

### 11.1. Average of ratios vs. ratio of sums

Suppose three buckets have data:

| Bucket | Errors | Requests | Rate |
| --- | --- | --- | --- |
| A | 0 | 100 | 0% |
| B | 3 | 10 | 30% |
| C | 0 | 890 | 0% |

The average of the rates is 10%. The ratio of sums is:

```text
(0 + 3 + 0) / (100 + 10 + 890) × 100 = 0.3%
```

The two results differ because the weights differ. Changing the window can pull in buckets with different request counts, widening or narrowing the discrepancy.

### 11.2. `as_count()` changes the evaluation path

In Datadog, queries with `as_count()` use an evaluation path that performs time aggregation before arithmetic. Documentation recommends `sum` with `as_count()` for error rates following total errors over total requests. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Illustrative query example, line-wrapped for readability:

```text
sum(last_10m):
sum:lab.ingest.failed{env:prod,service:import-api}.as_count()
/
sum:lab.ingest.requests{env:prod,service:import-api}.as_count()
> 0.01
```

The threshold here is a 1% ratio on a 0–1 scale. Both metrics must share the same request model, scope, and consistent counting method.

The window's `sum` should not be naively interpreted as "summing the rate curve visible on the dashboard." Check the evaluation path and compute components individually when reconciling.

### 11.3. Skewed data makes formulas hard to evaluate

If numerator and denominator lack simultaneous data, the result can be invalid or the evaluation skipped. Count/rate metrics should not be arbitrarily interpolated just so every bucket has a number. [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/)

For a formula monitor, choosing a window includes asking "do both sources have synchronized data within that span?". A very short window can be more sensitive to arrival-time skew than a longer window.

## 12. Custom Schedules for Deadline-Based Checks

Some systems do not need continuous condition checks. For example, a report-export job must produce a successful outcome before 08:30 on business days.

Datadog supports Custom Schedules for metric, logs, and events monitors daily, weekly, or monthly; custom frequencies must be one day or longer. RRULE can be used for advanced schedules. Documentation notes that custom schedule selection must be decided when creating the monitor; once enabled, it cannot be turned off on that same monitor via a standard toggle back. [Customize Monitor Evaluation Frequencies](https://docs.datadoghq.com/monitors/guide/custom_schedules/)

### 12.1. The schedule answers "when to check"

Illustrative design:

```text
Job: daily revenue report export
Deadline: 08:00 in business timezone
Check time: 08:30
Days: defined business days
Condition: successful result exists for the exact cycle being checked
```

A 08:30 schedule is not enough. The query still needs to select the right cycle and right outcome. If the window is too long, yesterday's success can mask today's failure. If the window is too short, a success at 07:45 might fall outside.

Verify schedule, window, job identity, and business cycle together.

### 12.2. A schedule is not a job runner

A scheduled monitor does not start the job, guarantee execution, or fix a failed run. It inspects observed data at the selected check time.

To know whether a job hangs midway, you may need a separate continuously running operational monitor. Checking completion by deadline and detecting a stalled job early are two different needs.

### 12.3. Scheduled notifications have distinct behavior

Datadog documentation describes custom schedules as sending notifications for each non-OK evaluation result, differing from the state-transition-based behavior of default schedules. [Custom Schedules — Alerting Behavior](https://docs.datadoghq.com/monitors/guide/custom_schedules/#alerting-behavior-of-monitors-with-custom-schedules)

Account for this in operational design: a job failing across two consecutive check cycles can notify in both cycles under that schedule behavior. Do not extrapolate delivery rules from continuous monitors to custom-schedule monitors.

### 12.4. Business days need a complete definition

A schedule selecting Monday through Friday does not automatically include holidays, special non-working days, or shifted workdays. If the system only emits results on business-scheduled days, the monitor must use a corresponding expected source or rule.

Do not set a monitor expecting a success event on days the system is legitimately idle and then handle it by manually ignoring all those alerts.

## 13. Three Sample Configurations for Different Questions

### 13.1. Near-present queue tracking

Goal: detect job age rising long enough to require investigation.

| Component | Illustrative design choice |
| --- | --- |
| Source | Oldest job age gauge, emitted regularly |
| Scope | Prod, reporting service |
| Group | Each queue |
| Window | Rolling ten minutes |
| Aggregator | Average |
| Delay | Chosen per observed latency |
| Missing data | Distinguish empty queue vs. stopped emitter |
| Follow-up reading | Processing rate, backlog, slow job logs |

If the requirement is that no single job ever exceeds the limit even briefly, re-evaluate `average` and consider another signal or aggregator. Do not keep this template just because it was used on another queue.

### 13.2. Checking cumulative usage during a business day

Goal: know whether total tasks consumed since cycle start exceed an internal operational limit.

| Component | Illustrative design choice |
| --- | --- |
| Source | Well-defined consumption event count |
| Window | Cumulative current day |
| Start anchor | Agreed business anchor |
| Aggregator | `Sum` matching the count model |
| Group | Unit accountable for usage |
| Note | Cycle reset and backfilled data |
| Follow-up reading | Task type, origin source, load shifts |

This configuration measures accumulated data, not a guaranteed forecast of end-of-day total. If you need to know whether the limit is likely to be exceeded by day's end, an additional question and method are required.

### 13.3. Checking on-time job completion

Goal: confirm a specific cycle's job succeeded by the check time.

| Component | Illustrative design choice |
| --- | --- |
| Source | Appropriate result event, log, or metric |
| Schedule | At check deadline in business timezone |
| Window | Covers the run span and data arrival time |
| Aggregator | Matches query type and success definition |
| Group | Resource or job expected to complete |
| Missing data | Must detect the no-result case |
| Follow-up reading | Run ID, execution logs, scheduler status |

For resources that have never reported data, verify the monitor's ability to detect an absent group. Do not rely solely on groups with prior history to guarantee every expected job is checked.

## 14. Verifying Configuration Along a Timeline

### 14.1. Illustrative data

Suppose a gauge has one representative point per minute, evenly aligned:

```text
Before minute 0: value 20
Minutes 0–2:     value 100
From minute 3:   value 20
```

Set condition `> 70` and inspect in turn:

- Max over five minutes.
- Average over five minutes.
- Min over five minutes.
- Average over fifteen minutes.

Before opening preview, predict whether this brief jump is enough to meet the condition. Predicting first helps catch query misunderstandings.

### 14.2. Keep one evaluation as an anchor point

Record:

```text
Group: report export queue
Evaluation time: record absolute timestamp
Window: record length
Delay: record seconds
Source range: record start and end points
Query config: record in full
Expected value: computed from source range data
Observed result: from Evaluation Graph
```

An anchored verification record is far easier to reconcile than a remark like "the monitor seems delayed by a few minutes."

### 14.3. Use History and Evaluation in their proper roles

The History Graph displays query data, while the Evaluation Graph reflects values after applying evaluation settings. Delay and formulas can make the two differ in time or value. [Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/)

When a value does not match:

1. Check the exact same group.
2. Recompute the source range.
3. Isolate component queries.
4. Inspect aggregators at both series and window layers.
5. Inspect rollup, fill, and missing data.
6. For ratios, verify aggregation and division order.

Do not change multiple settings at once while searching for the root cause. Changing window, aggregator, and delay together makes it hard to tell which change produced the new outcome.

### 14.4. Test both normal periods and incident periods

A configuration tuned only on an incident segment easily becomes oversensitive during normal times. Conversely, looking only at normal times may leave you unaware of how slowly it detects real impact.

Pick segments covering:

- Normal low load.
- Normal high load.
- Tolerated brief fluctuations.
- Incidents requiring action.
- Late-arriving data.
- Dropped samples or new groups.

For custom schedules, also test one successful cycle, one failed cycle, and one cycle not expected to run.

## 15. Common Pitfalls

| Confusion | Consequence | Mental correction |
| --- | --- | --- |
| `Last 10m` means runs every 10 minutes | Mispredicts detection timing | Separate window from frequency |
| Long window means waiting for N bad minutes | Misinterprets average, max, or min | Compute value across real points |
| Increasing frequency fixes all latency | Ignores late data and smoothing | Break down each time component |
| Current day equals `last_24h` | Miscomputes across day boundary | Record cycle anchor and timezone |
| Schedule already picks the right data cycle | Old success masks new failure | Check query and cycle identifier |
| Summing a gauge creates event count | Threshold loses valid unit | Confirm metric model |
| Full window means every second has data | Over-trusts data completeness | Read bucket rules and emission cadence |
| Delay fixes a non-reporting source | Monitor still lacks signal | Check collection pipeline and scope |
| Rollup and window are the same | Too few points or boundary skew | Separate buckets from evaluation span |
| Average of ratios equals ratio of sums | Misalerts on request impact | Choose weighting and evaluation path |
| Max recovers immediately when latest point drops | Misreads retained spike state | Check if spike remains in window |
| Custom schedule matches default notification behavior | Mispredicts send count | Check behavior of chosen schedule |

## 16. Practice Exercises

### Part A: Compute the source range

A rolling monitor has:

```text
Evaluation time: 11:25
Window: 15 minutes
Delay: 5 minutes
```

1. Compute the end point.
2. Compute the start point.
3. Explain why a point at 11:25 is not part of the latest data the monitor inspects.

The conceptual source range is 11:05–11:20. When operating for real, verify exact boundaries and buckets in the UI.

### Part B: Predict window effect

A gauge transitions from 10 to 90 and holds steady. Condition is `average > 70`.

1. Use the ideal formula to compute the fraction of the window that must contain the new level.
2. Compare a four-minute window and a twelve-minute window.
3. List factors that cause actual results to diverge from the model.

More than 75% of the window must contain the new level: more than roughly three minutes and nine minutes respectively in the ideal continuous model. Buckets and evaluation schedule quantize observed timing.

### Part C: Choose aggregation

With points:

```text
15, 15, 15, 15, 75
```

Compute average, min, and max. Set `threshold > 50` and describe each condition's question.

Result: average 27, min 15, max 75. Only `max` meets the condition on this dataset. If a single 75 point is tolerable noise, `max` may not fit the response goal.

### Part D: Rolling or cumulative?

Choose the window for each requirement:

1. Total errors in the last five minutes.
2. Total exported records since 06:00 business day start.
3. Oldest job age near the present.
4. Total tasks since the start of the business month.

Requirements 1 and 3 point to rolling; 2 and 4 point to cumulative with appropriate anchors. Afterward, still select metric, aggregation, group, and data policy.

### Part E: Job check schedule

A job runs starting at 01:00 and must finish before 03:00. Outcome data can arrive late up to an observed bound.

Write a design covering:

- Timezone and days the job is expected to run.
- Monitor check time.
- Data interval to cover.
- How to distinguish today's cycle outcome from yesterday's.
- Behavior if no result exists.
- Investigation path by run ID.

You do not need to create a real monitor right away to finish the exercise. Clarify the entire check contract first.

### Part F: Try in a learning environment

Pick a metric with data in a sandbox:

1. Record the source query and unit definition.
2. Build a threshold monitor in preview.
3. Keep the query fixed, change the window, and note the difference.
4. Keep the window fixed, change the aggregation, and note the difference.
5. Test a justified delay and inspect the source range.
6. Record one evaluation you can explain mathematically.

If testing notifications, use destinations permitted in the learning environment. Testing delivery paths and testing data logic are two parts to verify separately.

## 17. Self-Check Questions

1. Does a ten-minute window tell you how often the monitor runs?
2. Why can a single point participate in multiple evaluations?
3. When does a cumulative current day differ from rolling 24 hours?
4. Why should you specify a timezone for business days and check schedules?
5. How do the two aggregation layers—series and time—differ?
6. Under an above-threshold condition, how do `max`, `average`, and `min` react differently?
7. Why should you avoid summing gauge snapshots and calling the result an event count?
8. How does evaluation delay change the start and end points of a window?
9. Why does full window not mean continuous data at every second?
10. How does `as_count()` affect calculation order in a formula?
11. What extra information does a daily schedule need to check the right job cycle?
12. Which timestamps would you record so someone else can reproduce an evaluation?

An explainable configuration must answer completely: which data is selected, how it is combined, what range is viewed, and when it is checked. Once these decisions are written clearly, picking thresholds, checking noise, and investigating monitor states rest on explicit math and operational requirements.
