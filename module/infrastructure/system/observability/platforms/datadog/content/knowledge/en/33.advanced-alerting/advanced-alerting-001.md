# Change Alerts and Comparing Changes Over Time

A value may not have crossed an absolute threshold yet, but may have already changed sharply compared to before. Traffic dropping from 800 requests/sec to 300 requests/sec may require investigation, even though 300 is still above the configured "too few requests" threshold. Conversely, a value increasing on a normal operational schedule is not necessarily an incident.

Change alerts in Datadog help detect how much a metric has changed compared to the same time series shifted back in time. To configure them correctly, you need to know which data is being compared, whether it is in units or percentages, over what window, and with what shift offset. This lesson uses hypothetical numbers; all metric names, service names, and thresholds are for illustration.

## 1. Choose a Change Alert When the Question Is About the Amount of Change

Three closely related questions are not identical:

| Question | Suitable detection approach to consider |
|---|---|
| Does the current value exceed a known level? | Threshold alert |
| How much has the value increased or decreased compared to a prior interval? | Change alert |
| Does the value deviate from expected behavior based on history and seasonality? | Anomaly alert |

Thresholds are useful when there is a clear operational boundary—for example, queue depth should not exceed a defined level. Change alerts are useful when you need to detect a change relative to a prior point in time. Anomaly monitors use history and can account for trends, time of day, or day of week; they are not merely a subtraction against one exact past offset. [Anomaly Monitor](https://docs.datadoghq.com/monitors/types/anomaly/)

A clear Change alert requirement might be:

```text
Detect a sharp drop in checkout traffic compared to 30 minutes ago,
evaluating the change over the most recent 5 minutes, per region.
Recipients should check routing, service errors, and actual demand.
```

The statement above still needs definitions for the metric, aggregation, and threshold. However, it already captures the right goal: detecting a change relative to the past, rather than just checking a fixed traffic level.

Do not use a Change alert to infer root cause. A traffic drop could be caused by broken routing, a service stopping accepting requests, a scheduled batch ending, or reduced user demand. The alert provides a signal that needs investigation.

## 2. Change Is a Signed Difference; % Change Is a Relative Change

Let `a` be the current value and `b` be the past value paired for comparison:

```text
Change   = a - b
% Change = ((a - b) / b) × 100
```

Both can be positive or negative. The name "absolute change" in the documentation means change in the original metric units, not taking the absolute value `abs(a - b)`. [Change and % Change](https://docs.datadoghq.com/monitors/types/metric/?tab=change)

| Prior value b | Current value a | Change | % Change |
|---:|---:|---:|---:|
| 100 | 150 | +50 | +50% |
| 100 | 60 | −40 | −40% |
| 20 | 40 | +20 | +100% |
| 1,000 | 1,020 | +20 | +2% |
| 40 | 20 | −20 | −50% |

Two rows have a Change of +20, yet their relative impacts differ. Choose the change type based on the operational question, not just whichever produces an easier-to-read chart.

### 2.1. Choose the Right Sign and Operator

If you want to detect a drop of more than 40% compared to before, the percentage result needs to be less than −40. The condition greater than −40 would instead include many cases of small decreases, no change, or increases.

```text
Increase more than 50%:   % Change > 50
Decrease more than 40%:   % Change < -40
Increase more than 200:   Change > 200, in the metric's units
Decrease more than 200:   Change < -200, in the metric's units
```

Distinguish `>` from `>=`, and `<` from `<=`, if an exact boundary value matters in the design. A vague description such as "40% change" does not state which direction needs to be detected.

If both increases and decreases are needed, specify both directions and how to respond. Do not assume `Change > 40` will also detect a value of −50 just because the magnitude of change is 50.

### 2.2. Keep Track of Units for Change and % Change

If the metric is requests/sec, Change has units of requests/sec. If the metric is queued tasks, Change has units of tasks. % Change is a percentage relative to the baseline value and no longer carries the original unit.

For metrics that already represent a ratio or percentage, distinguish percentage points from relative percentage change. For example, an error rate rising from 2% to 3%:

```text
Difference: +1 percentage point.
Relative change: (3 - 2) / 2 × 100 = +50%.
```

If the source stores the rate as 0.02 and 0.03, Change is +0.01; if stored as 2 and 3, Change is +1. Do not set thresholds based on display labels without checking the metric's actual numerical scale.

## 3. Evaluation Window and Comparison Timeshift Are Two Separate Parameters

Let:

```text
T = end timestamp of the current window used for evaluation
W = length of the evaluation window
S = timeshift into the past for comparison
```

The two time ranges considered are:

```text
Current window:  T - W       to T
Past window:     T - S - W   to T - S
```

This is a sliding-window model for understanding timestamp ranges. When an evaluation delay or custom schedule is present, re-determine `T` according to the actual configuration.

### 3.1. Example: W = 5 minutes, S = 30 minutes

Suppose the end timestamp is 14:30 UTC+07:00:

| Range | Start | End |
|---|---|---|
| Current | 14:25 | 14:30 |
| Past | 13:55 | 14:00 |

```text
13:55 ├── past window ─────┤ 14:00
14:25 ├── current window ──┤ 14:30
       two windows both 5 minutes long, shifted by 30 minutes
```

"Compared to 30 minutes ago" does not mean averaging the entire preceding 30 minutes and comparing that to a single current point. The shift offset and the length of evaluated data must be read separately.

### 3.2. Windows Can Overlap

If W is longer than S, the two time windows can overlap. For example, if W is 1 hour and S is 5 minutes, most of the two windows cover nearby timestamps.

This does not automatically make the configuration wrong, but the question being answered differs from comparing two separate one-hour blocks. You need to explain why a short shift is appropriate for the phenomenon you are looking for. Do not call every W = 1 hour configuration "comparing this hour to the previous hour."

### 3.3. Choose a Shift Offset with Comparable Context

A service with steadily rising morning traffic can increase sharply compared to 30 minutes ago while still being completely normal. Comparing to the same time slot the previous day may be closer to business meaning, though the previous day could also have been a holiday, had a campaign, or experienced an incident.

Therefore, choosing the comparison reference must be based on the operational schedule, not just the presets available in the UI. When behavior across multiple historical cycles is needed rather than one fixed shift, consider whether an Anomaly alert is more appropriate.

## 4. Order of Calculation Affects the Result

Datadog's Change Alert guide describes taking the current series, taking the timeshifted past series, creating the difference series, and then aggregating the resulting series to compare against the threshold. [Change Alert Mechanism](https://docs.datadoghq.com/monitors/types/change-alert/)

Therefore, for percentage calculations, do not assume every configuration is equivalent to "compute two averages and then divide." Consider two aligned pairs of points in a hand-calculated example:

| Point pair | Past b | Current a | Pair % Change |
|---|---:|---:|---:|
| 1 | 10 | 20 | 100% |
| 2 | 100 | 100 | 0% |

The following two calculations yield different results:

```text
Average of per-pair % Change:
(100% + 0%) / 2 = 50%.

% Change between the two averages:
avg(a) = 60; avg(b) = 55.
(60 - 55) / 55 × 100 ≈ 9.09%.
```

This is a mathematical example to distinguish calculation order, not a real evaluation capture. When reproducing a monitor, follow the exact metric type, modifiers, rollup, arithmetic, and evaluation path of the query.

Datadog has a dedicated evaluation path with `as_count()` that changes the order of arithmetic and aggregation; the documentation also describes the effect on gauges combined with `pct_change()`. Do not add a modifier just to make numbers look "nicer"; verify the unit meaning and valid aggregations for that evaluation path. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

### 4.1. Average, Maximum, and Minimum Answer Different Questions

Suppose the computed change series is:

```text
-2%, -30%, -5%
```

The average is around −12.33%; the minimum is −30%; the maximum is −2%. If the condition is less than −20%, the different aggregations produce different outcomes.

If the intent is to detect a single sharp drop, the chosen aggregation must preserve that drop. If the intent is to detect a sustained drop, clearly describe how the window and aggregation represent that requirement; do not infer from the name "5 minutes" that every point exceeded the threshold continuously.

Similarly, the `sum` of percentage values is not automatically the overall percentage change between the two windows. It depends on the number of points and how the resulting series is formed. Before choosing one, hand-calculate a small set of points using the same order of operations.
## 5. Illustrative Configuration: Checkout Traffic Drop by Region

Suppose the application sends a gauge `learning.checkout.request_rate` in requests/sec. Each instance reports its own non-overlapping portion of traffic, tagged with `env`, `service`, and `region`; summing sources in the same region meaningfully yields regional traffic.

This metric name is invented for the lesson. Typing the name into the editor does not make the metric appear; a collection source must actually emit data.

### 5.1. Write the Requirement Before Opening the UI

```text
Goal: detect a sharp drop in checkout traffic by region.
Source: learning.checkout.request_rate, unit requests/sec.
Scope: env=prod, service=checkout-api.
Series aggregation: sum by region, because sources report non-overlapping traffic shares.
Change type: % Change.
Evaluation window: 5 minutes.
Comparison timeshift: 30 minutes ago.
Change result aggregation: average.
Illustrative condition: less than -40%.
First action: verify impact, routing, errors, and actual demand.
```

The configuration above is a learning design. Before applying it, verify how request rate is calculated, source completeness, and whether a 40% drop truly requires intervention.

### 5.2. Create the Configuration in Datadog

From the monitor creation area, select `Change` or the Change detection method in the metric editor provided by the UI. Select the metric, scope, and parameters according to the written requirement. [Create a Change Alert](https://docs.datadoghq.com/monitors/types/change-alert/#monitor-creation)

Illustrative underlying metric query:

```text
sum:learning.checkout.request_rate{env:prod,service:checkout-api} by {region}
```

This is the underlying data query, not the full Change monitor expression. Use the editor to select the window, timeshift, change type, aggregation, and threshold, then review the saved expression. If using the API, cross-check the supported syntax in the current documentation rather than copying a dashboard formula verbatim into a monitor payload. [Metric and Change Query Syntax in the Monitors API](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/)

Keep grouping by region if you need to detect and handle localized impact. If you only take the service-wide total, an increase in one region can offset a drop in another. Choose a notification level suited to the responding unit, but do not drop query grouping solely to reduce message volume without reviewing what the calculation means.

### 5.3. Read Results by Scale and Scope

The table below uses steady values within each window to simplify the math:

| Hypothetical region | Prior traffic | Current traffic | % Change | Initial observation |
|---|---:|---:|---:|---|
| ap-southeast-1 | 800 | 300 | −62.5% | Large drop, needs investigation |
| eu-west-1 | 400 | 420 | +5% | Does not meet the drop below −40% condition |
| test-small | 20 | 5 | −75% | Large drop percentage, but scale and role must be checked |

The prior/current values in the table are in requests/sec and assumed constant so the two interpretations do not conflate calculation order. With real fluctuating data, reproduce the exact evaluation instead of estimating quickly from two summary numbers.

The `test-small` region in the example does not necessarily require the same policy as customer-facing regions. Do not exclude it solely because traffic is low; determine the criticality and actual scope that needs protection. A low-traffic target can still handle critical work.

## 6. Choose the Past Reference and Check Baseline Quality

Baseline in this lesson refers to the past data selected for comparison. An exact calculation against an unsuitable baseline can still produce alerts that are hard to act on.

### 6.1. Low Baselines Make Percentages Very Sensitive

Going from 1 to 3 is a 200% increase, yet adds only 2 units. Going from 10,000 to 11,000 is a 10% increase, yet adds 1,000 units.

Therefore, when choosing % Change, check the original scale as well. If the goal is to detect an impact large enough to intervene, you may need a design that also considers a suitable minimum value or traffic floor. Do not assume a percentage threshold already includes a scale condition.

You can write down two separate questions:

```text
Is the relative change unusual?
Is the value level or number of affected entities enough to act on?
```

Combining them into a monitor or operational policy must be designed and tested separately, not by adding an imaginary condition onto an existing Change alert.

### 6.2. Zero, Negative, or Missing Baselines

With the formula `(a - b) / b`, `b = 0` does not yield a conventional finite rate of change. Do not call a new value rising from 0 to positive a "100% increase." In many situations, Change in original units or an appropriate presence alert is clearer.

If the baseline is negative, percentages can invert the intuitive sense of increase/decrease. For example, going from −10 to −5 is a Change of +5, yet % Change is −50%. Choose a measurement that makes sense for the data domain rather than relying solely on the sign of a percentage.

"No baseline point" is another distinct case. It can happen because of a new metric, a new group, wrong tags, unretained past history, or an inactive source. Do not replace it with 0 just to make the formula produce a number.

| Baseline | Consideration |
|---|---|
| Positive and sufficiently large | % Change is usually easier to interpret; still check stability |
| Positive but very small | Check scale too; avoid reacting only to large percentages |
| Equal to 0 | Consider unit Change or an "appearance" objective |
| Negative | Check ratio meaning; unit Change may be clearer |
| Missing data | Investigate coverage and missing-data behavior |

### 6.3. Baselines During an Incident or Campaign

If traffic spiked 30 minutes ago due to a campaign, current traffic returning to normal can look like a severe drop. Conversely, if the system was already failing with low traffic 30 minutes ago, staying low now can produce a Change near 0.

When evaluating configuration quality, inspect multiple windows: normal operation, campaigns, deploys, incident start, prolonged incidents, and post-recovery. One successful detection example does not prove the baseline works for every operational schedule.

### 6.4. Periodicity, Time Zones, and Calendar-Based Comparisons

Comparing to "a number of seconds ago" and comparing to a calendar-equivalent interval are two concepts that must be distinguished. Datadog provides `timeshift()` for shifting by seconds and `calendar_shift()` for calendar references in the same time zone on supported graphs. This helps analyze periodicity, but it does not mean every dashboard calendar option is identically supported by Change monitors. [Timeshift and Calendar shift](https://docs.datadoghq.com/dashboards/functions/timeshift/)

If a system serves multiple time zones, the same UTC timestamp may fall into different user business hours. For regions with seasonal daylight saving changes, "24 hours ago" must also be interpreted carefully when the goal is the same local time.

Record the specific time zone and timestamps during checks. Do not use a label like "compared to yesterday" in place of the technical description of the actual query.

## 7. A Change Alert Can Stop Violating While Values Remain Bad

Consider a service with steady traffic at 900 requests/sec that drops to 300 and stays there. While the current window is at 300 and the timeshifted past window is still at 900, the change is around −66.67%.

Once enough time passes, both windows can fall inside the 300 period. Change then becomes near 0 even though traffic has not returned to 900.

```text
Before incident:            current 900, baseline 900 → near 0%.
After drop:                 current 300, baseline 900 → around -66.67%.
Incident lasts long enough: current 300, baseline 300 → near 0%.
```

This is a consequence of the past reference shifting over time, not proof that the service has recovered. Monitor recovery status may also depend on configured recovery conditions, but Change no longer violating only describes the rate of change currently being evaluated.

If you also need to protect the sustained level, design an additional meaningful signal such as a threshold on service level, success metrics, or service objectives. Clearly document each alert's role to avoid duplicate notifications that do not help drive different actions.

Recovery messages should state the exact scope:

```text
The change relative to the past reference no longer violates the monitor condition.
Check current traffic levels and service impact before concluding the
incident is fully resolved.
```

Do not write "traffic has returned to normal" if the monitor only verified that relative change decreased.

## 8. Delayed Data, Missing Points, and Group Set Changes

A Change alert requires data for both the current and past parts. Having sufficient data on one side does not guarantee a valid comparison.

Questions to verify:

- Do the same metric and aggregation still hold across both intervals?
- Do the group-identifying tags exist in both intervals?
- Is data in the current window fully available yet?
- Do rollups, interpolation, or modifiers change how points align?
- Did the metric change units or reporting behavior between the two windows?

For example, grouping by `version` can leave a newly deployed version with no baseline from 30 minutes ago. If the goal is to observe the whole service across deploys, grouping by a more stable tag may fit better. If the goal is comparing versions, design the baseline and target set appropriately for that requirement; do not force missing data to 0.

For a cumulative counter that resets on process restart, direct subtraction can reflect a reset rather than a drop in activity. Choose a count/rate metric or transformation that matches the source and business meaning. Do not add `as_count()` to every gauge as a generic trick, because the modifier can change the entire evaluation path.

If data arrives late, an evaluation delay can push the window further back from now so points have time to appear. If a metric is sparse, `require full window` should also be checked. These options do not fabricate a baseline that was never sent or fix incorrect tags. [Adjusting Evaluation for Sparse or Delayed Metrics](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/)
## 9. Reproducing an Evaluation Using a Notebook

When a monitor produces unexpected results, pick a specific evaluation and rebuild its components. Do not merely eyeball two prominent points on a chart and calculate a percentage from them.

### Step 1: Record Configuration and Evaluation Timestamp

```text
Monitor and group under review:
Evaluation timestamp and time zone:
Metric, unit, and data type:
Filters and series aggregation:
Window W:
Shift offset S:
Change or % Change:
Result aggregation:
Modifiers, rollup, and evaluation delay:
Threshold and operator:
```

If checking historical results, distinguish the configuration active at that time from the current configuration. A filter or grouping change can prevent today's chart from reproducing the monitor as it ran during the incident.

### Step 2: Build the Underlying Series with the Same Scope

In a Notebook or supporting graph, create the underlying query and assign an alias, such as `a`:

```text
sum:learning.checkout.request_rate{env:prod,service:checkout-api} by {region}
```

Select the exact region under investigation. Keep modifiers and aggregations identical to the monitor. Do not add a rollup solely to smooth the graph while trying to compare exact results.

### Step 3: Build the Past Series Using Timeshift

For S = 30 minutes = 1,800 seconds, use the corresponding timeshift component. Datadog documentation instructs using a negative duration to reconstruct the past portion of a Change alert. [Reconstructing the Change Alert Query in a Notebook](https://docs.datadoghq.com/monitors/types/change-alert/#reconstructing-the-query)

Illustrative formula notation with aliases:

```text
b = timeshift(a, -1800)
change = a - b
pct = ((a - b) / b) * 100
```

Lines with `=` express component names during graphing, not a monitor payload or runnable script. In the actual editor, create queries/formulas using the supported alias mechanism.

You can use the percentage formula directly expressed from a single query `a`:

```text
((a - timeshift(a, -1800)) / timeshift(a, -1800)) * 100
```

Before inspecting the percentage, display both original series. If the past series has no points or has a different scope, an empty or unusual percentage line is not enough to conclude traffic dropped.

### Step 4: Lock the Exact Window and Apply the Same Aggregation Order

With the example ending at 14:30, W = 5 minutes, and no evaluation delay, inspect the current window 14:25–14:30. The timeshift series brings the corresponding past portion onto the same axis for comparison.

After constructing the Change or % Change series, apply the exact aggregation the monitor uses and cross-check the corresponding evaluation path. If the query uses `as_count()` or a complex formula, re-read its specific rules; do not grab an arbitrary average on a dashboard and treat it as the same calculation.

A comparison record might look like:

```text
Group: region ap-southeast-1.
Current and past datasets: verified same unit and filters.
Window: 14:25–14:30 UTC+07:00; shift 30 minutes.
Calculation order: recorded the exact evaluation path of the saved query.
Reconstructed result:
Evaluated Data result:
Discrepancy and explanatory hypothesis, if any:
```

### Step 5: Compare with Evaluated Data and State Transitions

The monitor status page separates source data from results aggregated according to the evaluation configuration. Use the views and group filters to match the exact entity and time. [Monitor Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/)

A numeric result crossing a threshold and a notification reaching recipients are two separate steps. If the evaluated value is right but no message was sent, check state transitions, downtimes/mutes, recipients, and renotify policies. Do not flip the sign of % Change to fix a delivery-path error.

If the reconstruction does not match, narrow down each component: remove the formula to view `a`, inspect the past data separately, check for missing points, then re-apply transformations in order. Keep a log of configuration settings rather than changing multiple parameters at once.

## 10. Choose Window and Threshold So Alerts Are Actionable

A short window usually reacts faster to changes but is more sensitive to fluctuations. A longer window can stabilize results in some situations, while extending observation time and smoothing out brief swings.

A short shift can closely track recent trends, but the baseline can also enter the same failing period sooner. A longer shift can avoid some of those effects, while increasing the chance of differing operational context.

Do not optimize solely for the fewest alerts. Check four questions:

1. Are known meaningful incidents detected?
2. Do normal scheduled changes generate non-actionable alerts?
3. Does detection time match the severity of impact?
4. Once Change stops violating, does the actual level still require action?

Alert messages should state the question being measured:

```text
Checkout traffic for this region group is dropping sharply compared to data
shifted 30 minutes back, evaluated over 5 minutes.

Check:
- Current traffic and affected scale.
- Routing, request errors, and recent changes.
- Metric source health and baseline in the comparison window.
- Whether actual demand or operational schedule explains the drop.
```

Add the real region, dashboard, runbook, and recipients once agreed upon in the operational environment. Do not put a root cause in the title if the Change alert only indicates that a change occurred.

## 11. Lab Exercise: From Requirement to Explainable Result

Use an existing metric in a learning environment or a simulated data table. You do not need to cause a production incident or send alerts to live channels to complete the exercise.

### 11.1. Write One Increase Requirement and One Decrease Requirement

For example:

```text
Requirement A: backlog increases in task units compared to 30 minutes ago.
Requirement B: traffic decreases in percentage compared to 30 minutes ago.
```

For each requirement, record the metric, unit, value domain, grouping, owner, and first action. If you do not know whether data is sent when the value is 0, note this as information to verify.

### 11.2. Hand-Calculate to Verify Sign and Units

Use the following steady value pairs as a math exercise:

| Case | b | a | What to explain |
|---|---:|---:|---|
| Increase | 100 | 170 | How do Change and % Change differ in units? |
| Decrease | 100 | 45 | Which operator and sign detect the decrease? |
| Small baseline | 2 | 6 | Why is the percentage large while the scale is small? |
| Zero baseline | 0 | 5 | Why should this not be called a 100% increase? |
| Unchanged bad level | 30 | 30 | Why does Change near 0 not prove health? |
| Rate from 1% to 2% | 1 | 2 | How do percentage points differ from relative percentage? |

Then use at least two fluctuating pairs within the same window to demonstrate that "average of pair percentages" and "percentage between two averages" can differ.

### 11.3. Mark Both Windows on a Timeline

Choose a specific T, W, and S. Write both current and past times with an explicit time zone.

Try changing W while keeping S fixed, then changing S while keeping W fixed. Explain the difference using the fetched timestamp ranges, not just UI button names.

If adding an evaluation delay, re-determine the window end timestamp used for evaluation. Do not change delay, window, and threshold at the same time during a diagnostic test.

### 11.4. Build and Preview the Configuration

Create the configuration in a test area or describe the configuration if using simulated data only. Verify that the underlying metric, grouping, change type, aggregation, both time parameters, and threshold match the requirement.

Use preview and historical data to inspect both a normal period and a meaningful change. Preview under the current configuration helps verify query meaning, though with backfilled data remember that visible history may contain points that arrived after the original evaluation. [Preview When Configuring Monitors](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

If actually testing notifications, use a learning monitor and an agreed-upon channel. A successful test message does not prove the time comparison is accurate.

### 11.5. Test at Least Five Scenarios

| Scenario | Result to verify |
|---|---|
| Normal steady data | Change is near expected level, no unintended violation |
| Sharp drop in one region | Correct group and decrease direction are detected |
| Sustained drop until baseline is also low | Understand why Change can return near 0 |
| Missing or zero baseline | Not misinterpreted as a valid increase/decrease |
| New group or tag change after deploy | Comparison scope and coverage are explicitly noted |

Add a normal periodicity check if the service has hourly or daily traffic patterns. If representative data is unavailable yet, document the limitation rather than claiming the configuration is verified for all scenarios.

### 11.6. Record Decisions Concisely

```text
Operational question:
Metric and unit:
Scope and grouping:
Change or % Change, with rationale:
Window W:
Timeshift S:
Aggregation and evaluation path:
Threshold, operator, and change direction:
Why the baseline is suitable:
Handling low, zero, or missing baselines:
How sustained levels are checked:
Reconstruction and test results:
Unverified limitations:
```

The goal is that someone else can read the configuration, identify both windows, and explain why the monitor fires or does not fire in a specific case.

## 12. Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| Absolute change is always positive | Change is `a - b`, signed for increase or decrease |
| "Drop of 40%" uses greater than −40 | Dropping more than 40% usually requires results less than −40 |
| Going from 0 to positive is a 100% increase | Percentage formula has denominator 0, giving no standard finite ratio |
| 5-minute window, compare 30 minutes means vs. 30-minute average | Two 5-minute intervals shifted by 30 minutes in this model |
| Average of percentages always equals percentage between averages | Operation order can produce different results |
| Change no longer violating means values are back to normal | Baseline may have entered the same bad-level period |
| A new version group without a baseline should use 0 | Missing data must be checked and handled by design |
| Large % Change always means large impact | Check baseline scale and affected entities |
| Adding modifiers or rollups does not change meaning | It can alter units, data points, and evaluation path |
| Change alerts automatically know normal cycles | They use the configured comparison; periodic behavior requires separate consideration |

A useful Change alert has an appropriate comparison reference, clear units, and a reproducible calculation. Separating rate of change from sustained levels lets you use this alert to catch shifts early while still assessing actual system impact accurately.
