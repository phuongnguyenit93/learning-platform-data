# Investigating Discrepancies Between Dashboards and Monitors

A dashboard showing low numbers while a monitor keeps alerting can be completely valid behavior. Two places may use the same metric name yet differ in source groups, time windows, aggregations, or data availability timing. To conclude a monitor is wrong, you must reproduce its exact evaluation.

This lesson walks through investigating discrepancies across three layers: selected data, computed values, and alert state. The goal is to find a verifiable difference and fix the relevant configuration while preserving monitoring intent.

## 1. Identify What Is Being Compared

| Value being viewed | What does it represent? | What does it not prove on its own? |
|---|---|---|
| A point on a dashboard timeseries | Query result in one bucket | Evaluation value of the whole monitor window |
| A number on a Query Value | Widget's data reduction | That it is always the latest value |
| Monitor Source Data | Data from the monitor's underlying query | That all alert logic has been applied |
| Monitor Evaluated Data | Result of each window evaluation | Same meaning as every dashboard point |
| ALERT/OK/NO DATA state | Monitor state per configuration | That it depends only on the latest metric point |
| A received notification | Result of state and notification mechanics | That current state still matches sending time |

On monitor pages supporting the corresponding modes, Source Data shows the underlying query, while Evaluated Data shows the value at each evaluation. For example, with a 5-minute average, each evaluated point is the average of the corresponding 5-minute window. [Monitor Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/).

Proper investigation starts with a concrete question: "At which evaluation time, which group had what value and why?". Saying "dashboard is green while monitor is red" does not contain enough information to compare.

## 2. Pin Down Time and Group Before Editing Configuration

Pick a specific state transition or a specific evaluation. Record an absolute timestamp with timezone, instead of just "5 minutes ago".

Example:

```text
Evaluation time: 2026-11-29 10:10:00 +07:00
Group: env:prod, service:checkout-api, region:us-east-1
Monitor: metric threshold
Window: 5 minutes
Evaluation delay: 120 seconds
```

With window length W and evaluation delay D, the basic timing description is:

```text
window_end   = evaluation_time - D
window_start = window_end - W
```

In the example:

```text
Evaluation at 10:10
2-minute delay
Window to cross-check: 10:03 → 10:08
```

A dashboard viewing "last 5 minutes" at 10:10 usually covers 10:05 → 10:10. Those two intervals do not coincide.

After pinning time, filter to the exact group under investigation. In a multi-alert monitor, one region can alert while the service-wide sum or average stays low. The state of one group should not be compared against a graph aggregating all groups.

## 3. Place Both Configurations Side by Side

Copy the effective expressions and related options into an investigation table. This is a read-and-compare step; no monitor edits are needed yet.

| Component | Dashboard or widget | Monitor |
|---|---|---|
| Data source | Metric, logs, spans, or other source | Metric monitor or other type |
| Metric name | Full name, not just alias | Full name in query |
| Scope | Filter after template variable substitution | Monitor's explicit filter |
| Grouping | Keys after `by` and viewed group | Group keys and alert grouping |
| Source aggregation | avg, sum, min, max, or suitable op | Corresponding op in query |
| Time range | Global time or widget-specific time | Evaluation window and delay |
| Time aggregation | Rollup and widget reduction | Evaluation function like avg or max |
| Modifiers and functions | as_count, as_rate, fill, formula... | All modifiers and formulas |
| Unit | Raw unit, unit scaling, percent factor | Actual unit of threshold |
| Missing data | Default functions, interpolation, plot style | Missing data, full window |
| State | Color by widget conditional rules if any | Threshold, recovery, group delay |

An alias like "Checkout CPU" does not prove both places use the same metric or scope. Read the expression and configuration underneath the label.

Do not compare an auto-generated APM metric with a custom metric sharing a description and assume they have the same sampling, data type, or measurement boundaries. First confirm both sources actually measure the same quantity.

## 4. Check Tags and Dashboard Variables

Dashboards often use variables such as `$env`, `$service`, or `$region`. Monitors may use a fixed scope. Default values or a viewer's dashboard selections can alter scope.

Dashboard example:

```text
avg:learning.checkout.queue.depth{$env,$service} by {region}
```

Monitor:

```text
avg(last_5m):avg:learning.checkout.queue.depth{env:prod,service:checkout-api} by {region} > 25
```

To cross-check, substitute variables with the exact active selected values. Check whether the widget has those variables applied, rather than looking only at selectors at the top of the page. Template variables can apply to selected widgets. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Common tag mismatches:

- Dashboard selects all environments, monitor only production.
- Dashboard selects only the new version, monitor includes the old version too.
- Dashboard merges regions, monitor alerts per region.
- A grouping key is missing on some metrics, creating an N/A value on the dashboard.
- A tag was sent into the system yet is no longer queryable due to metric management config.

If a metric lacks a key the monitor needs to group by, groups appearing on the dashboard are not necessarily evaluated the same way by the monitor. Check the source's actual tags rather than adding wildcards to silence issues. [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/).

## 5. Distinguish Three Aggregations

A query can contain multiple aggregation layers:

```text
avg(last_5m):max:learning.checkout.queue.depth{env:prod,service:checkout-api} by {region} > 25
```

| Part | Question |
|---|---|
| `max:` | Within each region group, how are sources combined by maximum? |
| Data rollup | Within each bucket, how are time samples aggregated? |
| `avg(last_5m)` | After obtaining the resulting series, how is the window evaluation value taken? |

Do not read `avg(last_5m):max:` as "5-minute maximum". It preserves the intent of combining sources by max and evaluating the series over the window by avg.

Given an aligned value set with no gaps entering the same window:

```text
10, 10, 110, 10, 10
```

Reduction operations yield:

| Reduction | Value |
|---|---:|
| last | 10 |
| avg | 30 |
| max | 110 |
| min | 10 |
| sum | 150 |

A greater-than-25 threshold yields different outcomes depending on whether last, avg, or min is evaluated. Simply renaming a widget to say "5m" does not make its reduction match the monitor.

Datadog describes monitor aggregators like average, maximum, minimum, and sum with distinct meanings. Pick the operation matching the alert question before comparing numbers. [Monitor aggregators](https://docs.datadoghq.com/monitors/guide/monitor_aggregators/).

## 6. Example: Dashboard Shows 10, Monitor Shows 30

Suppose a gauge metric for the same group has five full one-minute buckets:

| Bucket in window 10:03 → 10:08 | Value |
|---|---:|
| 10:03 → 10:04 | 10 |
| 10:04 → 10:05 | 10 |
| 10:05 → 10:06 | 110 |
| 10:06 → 10:07 | 10 |
| 10:07 → 10:08 | 10 |

The monitor evaluates the average:

```text
(10 + 10 + 110 + 10 + 10) / 5 = 30
```

With condition `> 25`, this evaluation crosses the threshold.

A Query Value using `last` over the same range displays 10. This widget answers "what is the last point?", whereas the monitor answers "did the window average exceed 25?".

Query Value can use last or a reduction like avg, min, max, sum over the selected range; its number is not by default instantaneous. The widget can also use its own time range instead of global time. [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

Conclusive evidence in this scenario is:

```text
Source data: matches
Scope and grouping: matches
Window: aligned
Reduction: widget last differs from monitor avg
Conclusion: the two numbers differ correctly per configuration
```

If the dashboard should reflect what the monitor evaluates, update the widget to show the corresponding reduction and window, and explicitly note the delay. There is no need to loosen the monitor threshold just so it turns the same color as the widget.

## 7. Rollup and Resolution Can Mask a Spike

A dashboard stretched from 15 minutes to 24 hours can merge points into coarser buckets. A short spike averaged out on a long graph does not prove a short-window monitor never saw that spike.

For example, a long bucket contains many low samples and one high sample. `.rollup(avg,...)` and `.rollup(max,...)` answer two different questions. When investigating, keep time range and rollup steady to isolate where the difference comes from.

Every metric query has time aggregation. Custom rollups are also bounded by query and visualization limits, so requesting a small interval does not always preserve that resolution. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

In monitors, manual rollups can create incomplete buckets or misalign with the evaluation window. Do not copy a long rollup from a dashboard into a monitor without checking window and delay. If there are too few matching buckets or a full-window requirement applies, evaluation may lack data.

A helpful check is comparing monitor Source Data against a test dashboard over the same small period. If underlying data already differs, resolve the query part before debating alert state.

## 8. Modifiers and Formula Order Can Yield Different Results

Read all suffixes completely, such as `.as_count()`, `.as_rate()`, `.fill(...)`, `default_zero(...)`, and formulas. Matching metric names and tags are not enough.

For COUNT/RATE, per-bucket count and per-second rate have different units. A widget showing 120 events per minute should not be compared directly against a threshold of 120 events/s.

In particular, monitors with `as_count()` have a separate evaluation path for aggregation and arithmetic order. Total errors divided by total requests does not equal the average of per-bucket ratios. [as_count in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Hypothetical example of two buckets with the same scope:

| Bucket | Errors | Requests | Ratio |
|---|---:|---:|---:|
| A | 2 | 20 | 10% |
| B | 2 | 2,000 | 0.1% |

Total errors over total requests:

```text
4 / 2,020 ≈ 0.198%
```

Average of the two ratios:

```text
(10% + 0.1%) / 2 = 5.05%
```

If the dashboard picks the second formula and the monitor picks the first, the discrepancy comes from asking different statistical questions. To compare, record aggregation across sources, across buckets, and across the whole window.

Do not just drop `as_count()` or add `default_zero()` to push two numbers closer together. First determine whether you want the whole-window error rate or the unweighted average of ratios.

## 9. Units and Display Formatting

A widget can automatically convert 0.25 seconds into 250 ms. A monitor must still use the threshold in the actual unit the query produces.

Example:

```text
Raw value: 0.25 seconds
Widget displays: 250 ms
Desired threshold: 300 ms
Numeric threshold in seconds: 0.3
```

Pairs to check:

| Case | Common discrepancy |
|---|---|
| Seconds and milliseconds | Factor of 1,000 |
| Ratio 0–1 and percent 0–100 | Factor of 100 |
| Bytes and MiB | Unit conversion or custom unit mismatch |
| Events/bucket and events/s | Depends on bucket length and modifier |
| Raw value and rounded value | Displayed point equals threshold while raw number exceeded it |

The background color of a Query Value is governed by the widget's conditional formatting. It does not automatically sync with monitor state simply by using the same red and green colors.

If a monitor uses `> 25`, a point equal to exactly 25 does not satisfy that condition. A widget rounding 25.04 to 25 can make viewers think the monitor alerted erroneously. When investigating, check sufficient decimal precision and the exact comparison operator.

## 10. Late-Arriving Data and Retroactive History

An evaluation uses data available when it runs. Minutes later, a dashboard may have received backfilled data carrying timestamps belonging to that same past window.

Therefore, "the dashboard currently has data at 10:05" does not prove that data was available to the monitor at 10:06. Check the source's latency characteristics, collection logs, and evaluation history if available.

Evaluation delay waits for data to arrive by shifting the window backward in time. It differs from lengthening the window and differs from new group delay, which delays evaluation for newly appearing groups. [Adjusting No Data alerts](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

When measuring latency, do not pick a single value for all sources merely because they all use Datadog. Application metrics sent via Agent and metrics from a cloud crawler can have vastly different arrival times.

In reports, distinguish "recalculated from currently available data" from "evaluation value at the time the event occurred". Both pieces of evidence are useful, yet they are not identical.

## 11. Sparse Data and Skipped Evaluations

A dashboard may draw connecting lines across a gap with no samples. A monitor must evaluate actual buckets along with its missing-data rules.

Points to cross-check:

- Does the source emit steadily per contract or only on events?
- Is there `fill(last)`, linear interpolation, or zero?
- Is `default_zero()` turning gaps into a 0 result?
- Does a formula have a missing side or division by 0?
- Does the monitor require a full window while data is sparse?
- Is the window long enough relative to emission period?

If an evaluation is skipped, the monitor may keep its previous state. A retained ALERT state does not necessarily mean the latest value still exceeds the threshold. Read evaluation history and Missing data settings. [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/).

Do not fill 0 just to turn a monitor green. For heartbeats, gaps are critical information; for a sparse event metric with a clear contract, zero may be appropriate. Tracking telemetry health is a separate question from business values.

## 12. Value Dropped Below Threshold, Yet Monitor Has Not Recovered

A monitor can configure a separate recovery threshold to reduce flapping.

Example:

```text
Alert when:            value > 100
Recover when:          value <= 80
New evaluated value:   90
```

If the monitor is already alerting, a value of 90 is below the alert threshold yet has not crossed the recovery condition. A widget turning green below 100 may simply use different color rules.

Recovery thresholds add a condition for transitioning from alerting back to recovered. Read alert thresholds, warning thresholds, and corresponding recovery thresholds together. [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/).

Also distinguish current from past. The current status dot next to a group name does not substitute for the state at the past timestamp you are investigating.

Options like auto-resolve or behavior when data stops arriving can affect state. They must be included in the explanation when relevant, rather than concluding from a single metric point.

## 13. Value, State, and Notification Are Three Steps

If you proved evaluation is right yet users still receive unexpected notifications, shift investigation to the state and notification layers.

| Observation | Layer to check |
|---|---|
| Evaluated Data exceeds threshold yet no ALERT state | Condition, grouping, delay, monitor config |
| ALERT state yet no notification | Downtime, mute, routing, message conditionals, and notification config |
| Old notification arrived yet dashboard is currently low | Send time, window at evaluation time, and recovery progress |
| Multiple notifications for the same incident | Notification grouping, renotify, and related monitors |

Do not use the absence of an email to conclude a metric did not cross the threshold. Also do not use a previously received email to conclude the current state is still ALERT.

Within the scope of this lesson, numerical comparison ends once the evaluated value is reproduced. If the fault lies in routing or notifications, state that conclusion clearly and hand off to the corresponding configuration.

## 14. A Repeatable Investigation Workflow

### Step 1: Pick the Root Event

Pick the exact monitor, group, and evaluation. Record absolute timestamp, current query, and effective config at the time under investigation if known.

### Step 2: Inspect the Monitor's Underlying Data

Open Source Data and filter to the target group. Read that data before jumping to an overview dashboard with many variables.

### Step 3: Build a Temporary Comparison

In a Notebook or lab widget, use the exact same metric, scope, grouping, and modifiers. Set an absolute time range matching the window after accounting for delay. Do not edit production assets during reproduction just to test hypotheses.

### Step 4: Reproduce the Reduction

Use the window's actual buckets to verify avg, max, min, sum, or the relevant formula. If `as_count()` is present, follow its corresponding evaluation path rather than ordinary arithmetic order.

### Step 5: Cross-Check State

Check comparison operator, threshold, recovery threshold, missing data, and state transition history.

### Step 6: Check Notifications If Needed

Only once data and state are clear, check mute, downtime, message, or routing when the issue genuinely lies in that layer.

### Step 7: Fix One Proven Cause

You may need to update the widget to reflect the same meaning, fix missing tags, choose the right aggregator, or tune delay based on measured latency. Keep a single, clearly scoped change so its effect can be evaluated.

Do not start by loosening thresholds or deleting a function before knowing what role it plays. The goal is keeping alerts aligned with the desired operational question.

## 15. Practice Exercise with Lab Data

Use a lab gauge that can produce a low baseline, a spike, and a return to low. Keep units and tags stable.

1. Create a timeseries viewing one group's data.
2. Create a Query Value taking last and a Query Value taking avg over the same window.
3. Use the five-bucket sequence 10, 10, 110, 10, 10 to explain the results 10 and 30.
4. In a lab monitor or preview, choose avg over the matching window and a threshold of 25.
5. Add an intentional evaluation delay and recalculate the exact absolute interval to cross-check.
6. Pick a different group to see the effect of scope.
7. Create a short gap in the lab source and observe underlying data, evaluated value, and state.
8. If using recovery thresholds, test a value sitting between the alert and recovery thresholds.

Do not configure production notifications just to test math. Preview or a lab monitor with controlled notification scope is sufficient to understand behavior.

A short reconciliation report can use this template:

```text
Timestamp and timezone:
Group:
Metric name and unit:
Dashboard query after variable substitution:
Widget reduction:
Monitor query:
Evaluation window:
Evaluation delay:
Absolute range compared:
Modifiers and rollup:
Recalculated value:
Evaluated Data value:
Threshold and recovery:
Proven difference:
Change to make:
```

Fill in concrete evidence instead of concluding "probably due to rollup". If unproven, state open hypotheses and the next test clearly.

## 16. Self-Check Questions

- Why can a Query Value of 10 and a monitor of 30 both be right?
- How does Source Data differ from Evaluated Data?
- If a monitor evaluates at 10:10 with a 5-minute window and 2-minute delay, which period must be cross-checked?
- What two distinct aggregation layers exist in `avg(last_5m):max:...`?
- Why does a spike disappearing when zoomed out not prove a monitor alerted falsely?
- Why does backfilled data visible now not prove it was present when the monitor evaluated?
- When a group lacks a required tag, how can dashboard and monitor differ?
- Why does total errors / total requests differ from the average of per-bucket ratios?
- Why can a monitor remain unrecovered even after dropping below the alert threshold?
- When both value and state are right yet notifications are wrong, where should investigation move?

A discrepancy is solved when you show which data was selected, which calculation produced each number, and which rule led to the state. Once those three layers are clear, configuration changes are purposeful and verifiable.