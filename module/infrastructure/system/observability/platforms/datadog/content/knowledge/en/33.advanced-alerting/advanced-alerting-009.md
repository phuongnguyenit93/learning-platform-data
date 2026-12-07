# Reducing Flapping with Recovery Thresholds and Evaluation Windows

A monitor repeatedly flipping `OK → Alert → OK → Alert` around a boundary makes it hard for on-call responders to tell when action is required. This phenomenon is commonly called flapping. It can come from small data fluctuations, overly sensitive windows, an aggregation misaligned with the goal, or a system that is genuinely unstable.

Two key tools are **recovery thresholds** and **evaluation windows**. A recovery threshold makes the alert-exit condition different from the alert-entry condition. The window and aggregation govern how data gets compressed into the value compared against thresholds. Used properly, they cut unhelpful state transitions while keeping sensitivity to real impact.

This lesson focuses on metric threshold monitors in Datadog. Numbers, metrics, and scenarios are hypothetical for learning, not universal threshold recommendations, and perform no monitor edits or real notifications.

## 1. Diagnose the Exact Type of Noise

High notification volume is not always flapping:

| Symptom | What to inspect |
|---|---|
| One group repeatedly swaps OK and Alert | Entry/exit thresholds, boundary data, window, and aggregation |
| Group stays Alert while sending periodic messages | Renotify and reminder policies |
| Many hosts Alert at once | Grouping, notification aggregation, and shared incident |
| Alert alternates with No Data | Collection, delay, coverage, and missing-data handling |
| Multiple monitors report the same impact | Scope, purpose, and signal coordination |

Before raising thresholds, open the status history of that exact group and inspect evaluated data. If the system genuinely crosses a safe boundary repeatedly, lowering monitor sensitivity only hides the signal; investigate the operational cause.

Datadog lists several approaches to reduce flapping, including reviewing thresholds, aggregations, and signal types. Pick remedies by cause rather than applying one trick to every monitor. [Reduce alert flapping](https://docs.datadoghq.com/monitors/guide/reduce-alert-flapping/)

## 2. Distinguish Raw Data Points from the Evaluated Value

Let `y` be the value the monitor evaluates in one cycle after applying filters, grouping, window, aggregation, and formulas. Alert and recovery thresholds compare against **y**, not necessarily the newest raw point.

Example:

```text
Source: gauge of worker busy level, unit 0 to 100.
Window: 5 minutes.
Time aggregation: average.
y: window average result for the specific host under review.
```

If the latest point is 60 yet the window still holds several 95 values, `y` can stay high. When a monitor has not recovered, inspect `y` before concluding the recovery threshold failed.

Also distinguish two kinds of aggregation: combining source series (e.g., by host/region) and aggregating over time. Changing either can change what `y` means. Keep scope and units consistent when comparing pre- and post-change configurations.

## 3. Recovery Thresholds Create Separation Between Entering and Exiting Alerts

A recovery threshold is an extra condition required to leave Alert or Warn status. When omitted, a monitor can recover as soon as the alert condition stops holding. [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/)

Consider a simple monitor with only OK/Alert, no warning, always-valid data, and no other state-transition mechanisms:

```text
Enter Alert: y > 80.
Recover:     y <= 70.
```

Dropping from 80 to 79 is not enough to conclude recovery under this design. The monitor waits until `y` reaches 70 or lower.

Separating these two boundaries is commonly called hysteresis. Inside the zone `70 < y <= 80`, the resulting status depends on which direction it entered from:

- If currently OK, `y` has not exceeded 80, so it stays OK.
- If already Alert, `y` has not dropped to 70, so it does not recover yet.

State diagram for the two-state example:

```mermaid
stateDiagram-v2
    [*] --> OK
    OK --> Alert: y greater than 80
    Alert --> OK: y less than or equal to 70
    OK --> OK: y below alert threshold
    Alert --> Alert: y has not reached recovery threshold
```

This model applies when evaluations are valid. No Data, warning, auto-resolve, or skipped evaluations require separate handling.

### 3.1. Compare Across the Same Sequence of Evaluated Results

Suppose the following `y` values were computed for the same group. They are post-aggregation results, not eight raw samples sharing one window:

| Evaluation | `y` | No separate recovery threshold, Alert if `> 80` | Separate recovery at `<= 70` |
|---|---:|---|---|
| T1 | 79 | OK | OK |
| T2 | 81 | Alert | Alert |
| T3 | 79 | OK | Alert |
| T4 | 82 | Alert | Alert |
| T5 | 78 | OK | Alert |
| T6 | 69 | OK | OK |
| T7 | 71 | OK | OK |
| T8 | 81 | Alert | Alert |

The last column avoids recover-then-re-alert pairs when `y` oscillates right around 80. It still captures the fresh spike after dropping into the recovery zone.

The trade-off is that the monitor holds Alert longer across the 71–80 stretch following a breach. That hold band needs operational meaning, not just fewer rows in a notification log.

### 3.2. Recovery Does Not Guarantee Root Cause Is Fixed

In the example above, recovery means `y` met the monitor's recovery condition. It does not verify every host, request, or overload root cause.

Notifications should state accurately: "evaluated busy level has returned to the recovery zone," rather than "the entire system is fixed." If the metric is only a resource signal, cross-check service impact before closing investigation.

## 4. Pick Recovery Thresholds with the Right Direction and Operator

When alerting on values too high, the recovery threshold is typically lower than the entry threshold. When alerting on values too low, the recovery threshold is typically higher. Equality right at the boundary depends on the operator.

Datadog's rule table:

| Alert entry condition | Recovery condition |
|---|---|
| `y > H` | `y <= R` |
| `y >= H` | `y < R` |
| `y < H` | `y >= R` |
| `y <= H` | `y > R` |

Where `H` is the alert threshold and `R` is the configured recovery threshold. [Recovery Threshold Boundary Behavior](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/#behavior)

### 4.1. Value Too High

```text
Alert:    y > 80.
Recovery: y <= 70.
```

`y` equal to 80 does not move an OK group into Alert. A group already in Alert at `y = 80` has not reached recovery 70. `y` equal to 70 satisfies recovery in this configuration.

### 4.2. Value Too Low

Suppose `y` is processing throughput in a suitable measurement:

```text
Alert:    y < 100.
Recovery: y >= 150.
```

Once Alert, climbing to 110 has not entered recovery. Reaching `y = 150` meets the example's recovery condition.

Values 100/150 are illustrative only. For services with scheduled low-load periods, determine whether a traffic drop is truly an incident in that slot before setting hysteresis margins.

### 4.3. Do Not Pick an Unreachable Recovery Zone

If a metric normally hovers at 75 yet recovery is set down at 10, the monitor can remain Alert long after impact subsided. Fewer state changes in that case do not prove a good configuration.

Conversely, if `R` sits closer to `H` than normal `y` noise, the monitor can still recover and immediately re-alert. Base separation on post-recovery safe levels and observed oscillation amplitude of the **evaluated value**.

For metrics with different bounds or units, check scales. `0.05` on an `E/N` ratio and `5` on a `100×E/N` percentage cannot be mixed. A scale-mismatched recovery threshold causes unpredictable states.

## 5. Window and Aggregation Govern Time Sensitivity

Window answers "which time span of data is pulled?" Aggregation answers "how is that dataset turned into one value `y`?" Reading `5 minutes` alone tells nothing about whether the monitor reacts to a brief spike or sustained high levels.

For standard evaluations, Datadog provides `average`, `maximum`, `minimum`, and `sum`. For high-value alerts, `max` preserves a single peak in the window, whereas `min` exceeds threshold only if all evaluated points exceed threshold. [Monitor aggregators](https://docs.datadoghq.com/monitors/guide/monitor_aggregators/)

### 5.1. Same Data, Different Outcomes

Suppose five valid, evenly spaced points in a hand-worked example:

```text
30, 30, 100, 30, 30
```

With `H = 80`, `R = 70`:

| Aggregation | `y` | Meets Alert `y > 80`? | Meets recovery `y <= 70`, if previously Alert? |
|---|---:|---|---|
| Average | 44 | No | Yes |
| Maximum | 100 | Yes | No |
| Minimum | 30 | No | Yes |

The table separates the two questions by prior state; it does not mean a healthy OK group emits a recovery notice. Numbers illustrate arithmetic, not a promise that Datadog always holds exactly five points.

Choosing `average` dampens a brief spike. Yet if that exact spike caused errors or request timeouts, hiding it from alerts is not an improvement. Know the kind of impact you must catch.

### 5.2. Maximum Makes Alerts Spike-Sensitive and Slows Recovery

With `max(window) > H`, a single high value can violate the monitor. With recovery `max(window) <= R`, evaluated values in the window must all sit no higher than `R`.

Thus, the latest point may be low while an older peak still sits inside the window, keeping the monitor from recovering. That is expected `max` behavior, not necessarily a recovery bug.

A long `max` window can suit keeping an incident active until spikes clear across the whole watch span. It can also keep Alert status active longer than current impact, so messages must clearly describe what is measured.

### 5.3. Minimum Suppresses Single Spikes Yet Does Not Guarantee Sustained Recovery

With `min(window) > H`, every valid evaluated point must exceed `H`. That prevents a single isolated spike from triggering Alert.

However, recovery `min(window) <= R` can be satisfied by just one point at or below `R`. Therefore, using `min` to demand sustained high values before alerting does not automatically make recovery demand sustained low values.

This is a critical mathematical consequence in design. Do not pick `min` as a "two-way noise dampener" while overlooking how easily it lets `y` drop.

### 5.4. For Low-Value Alerts, Reasoning Reverses

If Alert is `y < H` and recovery is `y >= R`, with `R` higher than `H`:

- `min(window)` catches a single low dip, yet for `min` to reach `R`, all evaluated points must reach `R`.
- `max(window)` sits below `H` only if evaluated points stay below `H`, yet one high point can push `max` to `R` for recovery.

Reason from the formula for `y` and then apply thresholds rather than memorizing "min is always less sensitive than max." Alert direction changes the behavior.

Statements about "all points" here refer strictly to valid data actually included in the calculation. Missing, filtered, or uncollected data is not verified by `min`/`max`.

## 6. Longer Windows Have Trade-Offs

A longer `average` window dampens brief fluctuations. At the same time, it can delay detection when new impact starts and delay recovery while old bad values remain in the window.

With `max`, lengthening the window keeps old peaks around longer. With `min`, lengthening the window can let an old normal point block Alert entry while fresh points sit high. Hence, changing from 1 minute to 10 minutes acts differently depending on the aggregator.

Do not interpret:

```text
avg(last_5m) > 80
```

as "every timestamp stayed above 80 continuously for 5 minutes." It expresses the mean of data inside the evaluated window.

Nor does a recovery threshold create a timer saying "wait below 70 continuously for 10 minutes." It compares `y` against `R`. If you need a separate stability duration on recovery, use a feature or monitor design that explicitly supports it and test it.

### 6.1. Sliding Windows Have Overlapping Data

Consecutive evaluations share most of the same data, differing only at the leading and trailing edges. A high point entering or exiting the window can push `y` over the line, especially with `max`/`min` or few points.

Do not treat each evaluation as an independent sample when assessing alert quality. Inspect point entry/exit times, rollups, and actual point counts. An average hovering near a boundary may still need hysteresis even after picking a sound window.

### 6.2. Do Not Swap Aggregations in Ways That Break the Quantity

For error-count metrics, `sum` over the window may be the exact error count needed. Switching to `average` just to get fewer alerts turns the question into average count per point rather than total errors.

For error rates using `as_count()`, summing errors and requests before dividing follows its own evaluation order. Do not swap to an arbitrary average to fight flapping and still call it the window-wide error rate. [Aggregation Order with as_count()](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Pick smoothing only when it still answers the right operational question. If the quantity is right yet traffic is tiny, address traffic gates or impact policy instead of silently redefining the rate.

## 7. Example Configuration of Entry and Exit Thresholds

Suppose a learning environment has gauge `learning.worker.busy_pct`, scale 0–100, one authoritative source per host. Base monitor query:

```text
avg(last_5m):avg:learning.worker.busy_pct{env:lab} by {host} > 80
```

This metric name is invented for the lesson; it does not appear automatically in accounts. The query takes a 5-minute average per host, not a request error rate or standard CPU metric assumed to share identical units.

In the UI, set recovery thresholds under advanced alert conditions if supported by the monitor type. Via API, relevant fields live in `options.thresholds`, including `critical_recovery` and `warning_recovery`. [Metric Monitor Threshold Fields](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#metric-alert-options)

The JSON snippet below illustrates a partial config, not a full monitor creation payload:

```json
{
  "query": "avg(last_5m):avg:learning.worker.busy_pct{env:lab} by {host} > 80",
  "options": {
    "thresholds": {
      "critical": 80,
      "critical_recovery": 70
    }
  }
}
```

`critical` in `options` must match the query condition. Re-read the saved configuration and preview results rather than relying on a label like "CPU > 80" in the monitor title.

### 7.1. Warnings Must Be Designed Alongside Recovery

A monitor with warnings has more than two states. Exiting Alert does not necessarily mean returning to OK; it can transition to Warn. Datadog provides separate notification variables for `Alert → Warning`, distinct from full recovery cases. [Conditional Variables for State Transitions](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

Example design to examine:

```text
Critical: > 90, critical recovery at 85.
Warning:  > 80, warning recovery at 75.
```

A value dropping to 84 still exceeds warning 80. Therefore, do not write "completely normal" just because it left critical. Test transitions across Alert, Warn, and OK under the real saved conditions.

With multi-level setups, check valid threshold orderings enforced by the editor/API. Do not assume the two-state table in Section 3 covers every transition.

### 7.2. Make One Evaluable Change at a Time

If the main problem is oscillating right around the threshold, first hold the window steady and add a reasoned recovery threshold. If the main problem is brief spikes unrelated to impact, first test window/aggregator changes in a trial.

Only combine them after understanding each effect individually. Changing alert threshold, recovery, window, grouping, and messages simultaneously hides where noise reduction came from and which incidents lost detection coverage.

## 8. Do Not Confuse Other Options with Hysteresis

| Option or action | Effect to understand |
|---|---|
| Recovery threshold | Changes the alert-exit condition |
| Evaluation window and aggregator | Changes the data and formula producing `y` |
| Evaluation delay | Shifts the window backward to handle late-arriving data |
| New group delay | Waits before evaluating/alerting new groups per monitor support |
| Require full window | Coverage condition required for an evaluation to execute |
| Renotify | Re-sends reminders for an unresolved state |
| Downtime/mute | Pauses notifications within a chosen scope |

Delay helps when late arrivals or startup spikes emit distinct signals, yet creates no entry/exit threshold gap. Renotify and mute do not fix metric state oscillations. [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

An Alert monitor can send many messages via renotify without flapping. Conversely, a monitor can flap silently if muted. Quality assessment must inspect both state transitions and notification effects.

If data is insufficient and an evaluation is skipped, prior status may be held. That does not prove recovery was reached or the source is healthy. [Sparse Metrics and Retained State](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

Do not fill every gap with 0 just to force recovery. For error or resource-utilization metrics, a flat 0 may merely reflect a silent source; for low-value alerts, filling 0 can trigger extra Alerts. Missing-data policies must align with the source contract.
## 9. Tuning Workflow on Contextual Data

The goal is fewer non-actionable state flips while still catching actionable incidents. Do not use fewer notifications as the sole criterion.

### Step 1: Isolate the Exact Flapping Group

For multi-alert monitors, stick to the exact host, queue, region, or tag tuple. Overall monitor status color can shift due to different groups rather than one entity bouncing back and forth.

Record at least one historical stretch containing multiple transitions:

```text
Group:
Timestamps and time zone:
Query config active during that period:
Entry threshold, warning if any:
Recovery threshold:
Window, aggregator, and delay:
Transitions OK/Alert/Warn/No Data:
Actual observed impact:
```

If a group rotates identifiers during autoscaling, separate old groups from new ones. Adding `new group delay` will not explain flapping on a long-running group.

### Step 2: Inspect `y` and Source Data Separately

Datadog separates views for source data and evaluated data. Source shows which points arrived; evaluated shows the values compared against thresholds per window. [Preview Source Data and Evaluated Data](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

If the latest raw point is below recovery while `y` has not dropped below, check what points sit inside the window. For `max`, look for an older peak; for `average`, check how heavily high points still weigh in the window; for formulas, inspect each component.

If history received late backfill, today's chart can differ from data available when the monitor originally ran. Check ingestion paths and delays when numbers seem mismatched.

### Step 3: Know the Initial State Before Reconstructing

Hysteresis makes state stateful. With `y = 75`, `H = 80`, and `R = 70`, an OK group and an Alert group yield different outcomes for the same `y`.

Start comparisons from a point with a known state. Viewing a short snippet sitting inside 70–80 without knowing the preceding state is insufficient to claim the monitor misfired.

When configurations changed mid-history, mark the change point. Do not apply a new recovery threshold to definitively explain states created under older settings.

### Step 4: Classify the Cause

| Observation | Approach to consider |
|---|---|
| `y` hovers around a reasonable threshold | Add an appropriate recovery margin |
| Brief raw spikes with no actionable impact | Review window/aggregator, verify detection coverage |
| Oscillations match real errors or queue growth | Investigate root cause; do not just smooth alerts |
| Transitions align with data gaps | Fix collection, scope, or missing-data handling |
| Alerts fire from new groups during startup | Check group identification and `new group delay` |
| One sustained Alert produces many messages | Check renotify and routing |
| After adding recovery, monitor almost never goes OK | Is recovery reachable given normal levels and window? |

Monitor Quality helps surface noisy monitors or ones stuck in Alert, yet that list does not determine the right operational boundaries for your application. [Monitor Quality](https://docs.datadoghq.com/monitors/quality/)

### Step 5: Pick a Change and Write the Hypothesis

Example:

```text
Observation: y fluctuates 78–83 in normal operation; service impact
shows no clear change on brief crossings above 80.

Hypothesis: sharing one boundary for recovery makes Alert/OK flip too fast.
Trial change: keep Alert > 80 and current window; set recovery <= 70.
What to verify: can y return to 70 after a real recovery;
does the monitor hold Alert too long if normal levels sit around 75?
```

This example intentionally questions the recovery level rather than asserting 70 is right. If post-recovery normal levels hover at 75, reconsider `R` or even the alert threshold `H`.

## 10. Measure Before and After Under Equal Conditions

A worthwhile change must be checked across representative periods:

- Normal operations with boundary fluctuations.
- Brief non-actionable spikes, if the system genuinely exhibits them.
- Gradual climbs or sustained breaches.
- Partial recovery followed by relapse.
- Full recovery per service criteria.
- Missing data or new group appearances.

Do not compare one peak-load hour before the change with a zero-traffic hour after and claim the new window cured flapping. Hold context constant or compare over the same historical data slice.

Metrics worth logging:

| Measure | Meaning |
|---|---|
| State transitions for the same group | Did short Alert/OK loops drop? |
| Time from impact to detection | Was response delayed excessively? |
| Time from real recovery to monitor recovery | Is the Alert hold time reasonable? |
| Critical incidents caught or missed | How did protection coverage change? |
| Time spent in Alert during normal operation | Is recovery too hard to reach? |
| Notifications and triggered actions | Did responders shed unnecessary toil? |

Transition counts and notification counts differ because renotify, warnings, downtimes, and routing policies intervene. Track both if the change targets responder workload.

Reduced flapping also does not prove a healthier system. If identical source data keeps a monitor in one state longer due to hysteresis, that is alert-behavior change—distinguish it from fixing the underlying oscillation.

## 11. Notifications Should State Exact Status and Scope

A useful Alert message names target, evaluated quantity, unit, window, and next check. A recovery message states which condition was met without overclaiming.

Using the busy-level metric example:

```text
Alert:
The 5-minute average busy level for this host exceeds 80 in this monitor.
Check actual load, worker count, queues, and request impact.
This monitor recovers per configuration only at 70 or lower.

Recovery:
The evaluated value for this host has reached the monitor's recovery zone.
Cross-check service impact and remaining backlog before closing investigation.
```

This is a content template, not notification syntax. In live monitors, use supported group variables and source links, and test messages across Alert, Warn, recovery, and No Data.

If routing differs by severity, verify delivery for both `Alert → Warning` and `Warning → OK`. Do not let a message leaving critical be misread as all alerts clearing while the group remains in Warn.

Messages should also reflect that conditions evaluate aggregated results. Avoid writing "latest point is still above 80" when `y` is actually a window `max` or `average` and the newest point already dropped.

## 12. Lab Exercise: Adding Hysteresis and Testing Windows

Use a learning environment, readable historical data, or simulation tables. You do not need to edit production-guarding monitors or page live channels.

### 12.1. Prepare the Metric Contract

Record real metric name if available, unit, value domain, cadence, and grouping. Choose an explainable goal, such as catching sustained high worker busyness.

If using `learning.worker.busy_pct` as an example, a practice source must emit it; typing the name does not create data. If simulating, mark all numbers hypothetical.

### 12.2. Test Boundaries Before Adding Complex Windows

Under an OK/Alert-only model, `H = 80`, `R = 70`, valid data, and no other transition rules, complete the table:

| Prior status | `y` | Expected outcome |
|---|---:|---|
| OK | 80 | OK, does not satisfy `y > 80` |
| OK | 81 | Alert |
| Alert | 80 | Has not reached recovery 70 |
| Alert | 71 | Has not reached recovery 70 |
| Alert | 70 | OK per recovery condition `<= 70` |
| OK | 70 | OK |

Next, switch the Alert operator to `>= 80` and verify the matching recovery condition per Datadog's table. This exercise forces precision with equality rather than vague "drops lower" intuition.

### 12.3. Compare Three Ways to Compute `y`

Use the same raw set `30, 30, 100, 30, 30` or an available learning dataset. Compute `average`, `max`, and `min`; write entry/exit conditions with `H`/`R` as above.

Answer:

1. Which catches a single isolated spike?
2. Which requires all evaluated points to sit high before entering Alert?
3. Which can recover after a single low point?
4. Which must wait for the old peak to leave the window before `y` enters the low zone?
5. Which question matches the impact you want to guard against?

Do not crown an aggregator "better" just because it stayed silent on the sample set. Know whether the 100 spike is harmless noise or an actionable outage.

### 12.4. Change Recovery Alone, Then Window Alone

Create learning configs or two comparison specs:

```text
Config A: initial threshold and window, no separate recovery.
Config B: same query/window, add reasoned recovery.
Config C: keep B's thresholds, adjust window or aggregator with rationale.
```

Compare against the exact same data and known initial states. Record Alert/OK cycles, detected incidents, detection latency, and recovery. If lacking tools or data to verify a case, mark it an unconfirmed prediction.

If the editor provides previews, inspect both source data and evaluated data under current settings. Confirm saved recovery values and units; do not rely solely on monitor titles.

### 12.5. Inspect a Non-Threshold-Flapping Scenario

Pick at least one case:

- Sustained Alert with renotify causing message floods.
- Missing data causing skipped evaluations.
- Many groups Alerting together from one shared dependency.
- New groups during startup.

Explain why tuning recovery thresholds alone does not solve that issue. This prevents treating hysteresis as a cure-all for every kind of noise.

### 12.6. Record Final Decisions

```text
Protection goal:
Grouping and scope:
Observed flapping symptoms:
How evaluated value y is computed:
Entry threshold, operator, and unit:
Recovery threshold with rationale:
Window/aggregator with rationale:
Warning and No Data behavior:
Boundary test results:
Detection/recovery results across scenarios:
Limitations and unverified items:
```

## 13. Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| Raw point below recovery means monitor turns OK at once | Recovery checks aggregated `y` and depends on prior state and settings |
| Recovery at the Alert boundary always stops flapping | Fluctuating across one boundary keeps cycling OK/Alert |
| Farther recovery from Alert is always better | Unreachable zones trap monitors in Alert unreasonably |
| 5-minute window means continuous 5-minute breach | Inspect aggregator and data actually evaluated |
| `min` dampens spikes so recovery is always slow too | On high-value alerts, one low point can trigger `min` recovery |
| Slow `max` recovery means monitor is broken | An old peak may still sit inside the window |
| Leaving Alert means completely OK | May still be Warn or impacted outside metric scope |
| Muting or lowering renotify fixes flapping | Those change notifications, not underlying state transitions |
| Fewer messages means improved quality | Must verify detections, recoveries, and missed incidents |

A solid anti-flapping setup ties alert boundaries to action, picks reachable recovery zones, and matches windows to impact shape. When data genuinely fluctuates, investigate the system; when monitors overreact to unhelpful noise, tune one factor at a time and prove results on identical context.
