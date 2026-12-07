# Warning, Alert, and Recovery Thresholds

A Datadog monitor needs to state when operators should pay attention, when they must take action, and when the signal has improved enough to leave the alert state. If you set only one entry threshold and immediately use that same point for recovery, data fluctuating near the boundary can cause the state to flip repeatedly.

This lesson belongs to the **Basic Monitors** chapter and focuses on warning, alert, and recovery in metric threshold monitors. All metrics, thresholds, and numeric sequences are constructed for the lab and are not production recommendations. This article does not create monitors, emit telemetry, modify alerting policies, or send real notifications.

## 1. Set Thresholds on a Clearly Calculated Value

Thresholds are compared against the query result at evaluation time, not necessarily against a single latest raw sample. You must define the source, filters, grouping, aggregator, and window before choosing numbers.

The lab example uses `lab.worker.cpu_pct`, a GAUGE defined with values 0–100 and tags `env`, `service`, and `host`. Reference query:

```text
avg(last_5m):avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host} > 85
```

Read the query's intent: inspect CPU per host in checkout lab, take the average over a 5-minute window, and compare against alert threshold 85. Specific aggregations also depend on matching data; verify the actual grouping and metric contract where it is used.

Datadog describes metric aggregation, evaluation window, and comparisons at [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/). Another CPU metric might use a 0–1 fraction or per-core units; do not apply the number 85 before checking units and meaning.

In the following tables, **x** always denotes the value **after query/aggregation** at a valid evaluation run. It does not by default mean a single CPU measurement that just arrived at that instant.

## 2. Warning and Alert Must Tie to Actions

In threshold configuration, alert is the primary threshold, warning is an optional additional threshold if needed, and recovery can add conditions for recovering. See [Configure Monitors — Thresholds](https://docs.datadoghq.com/monitors/configuration/#thresholds).

A lab design where higher values require attention:

| Level | Intended meaning for the lab team | Expected action |
|---|---|---|
| Warning | Operational headroom running low or early check needed | Inspect trend, load, and impact scope |
| Alert | Condition reached level requiring procedural handling | Investigate and execute assigned action |
| Recovery | Condition to leave prior state is satisfied | Verify impact, document, and continue monitoring |

A warning without an explicit action or owner can just create extra states that are hard to interpret. An alert-only monitor can still be suitable if the team has no need for an early tier yet.

Condition warning/alert levels also differ from incident severity labels, recipient lists, or escalation workflows. Thresholds determine what is happening with the query; operational processes determine who does what when state changes.

For a metric where going low is bad, the level semantics are similar while the numerical order reverses. For example, 20 GiB free space might be the attention zone and 10 GiB the more severe zone in a specific lab system. Do not mechanically apply "alert must be the larger number" to every metric.

## 3. Recovery Thresholds Create a Recovery Zone Separate from the Trigger Zone

A recovery threshold is an optional mark that adds a condition for the monitor to recover from alert or warning. If unset, the monitor recovers when the trigger condition is no longer satisfied under the evaluation mechanism. See [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/).

For a high-value alert:

```text
Trigger alert: x > 85
Additional recovery condition: x <= 75
```

The range between 75 and 85 allows the same value to yield different outcomes depending on the previous state. If not yet alerting, `x = 80` has not crossed 85; if already alerting, `x = 80` has not reached the recovery mark 75. This stateful design is commonly called hysteresis.

That zone prevents state flipping just because `x` crosses back and forth near 85. It also keeps the monitor in alert longer after the signal drops below the trigger mark but not yet down to the recovery mark. This is an intentional trade-off that must be accepted, not a free noise-reduction button.

Diagram illustrating a lab **alert-only** monitor, omitting missing data and other mechanisms to focus on the two thresholds:

```mermaid
stateDiagram-v2
    [*] --> OK
    OK --> ALERT: x > 85
    ALERT --> ALERT: x > 75
    ALERT --> OK: x <= 75
    OK --> OK: x <= 85
```

This diagram is not a complete state machine for every monitor type. When adding warning, grouping, or missing-data rules, check the corresponding states and conditions.

## 4. The Entry Operator Also Determines the Recovery Boundary

Do not conflate `>` with `>=`, or `<` with `<=`. Recovery documentation describes the following pairs:

| Trigger condition | Recovery condition for threshold R |
|---|---|
| x > A | x <= R |
| x >= A | x < R |
| x < A | x >= R |
| x <= A | x > R |

Source: [Recovery thresholds — Behavior](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/).

Constructed examples:

| Trigger and recovery threshold | x exactly equal to recovery threshold | Is recovery condition met? |
|---|---:|---|
| x > 85, R = 75 | 75 | Yes |
| x >= 85, R = 75 | 75 | Not yet |
| x < 10, R = 12 | 12 | Yes |
| x <= 10, R = 12 | 12 | Not yet |

When using decimals, inspect detailed values. A number rounded to 75.0 on a graph might actually be 75.04 or 74.96. Color or state looking different from a rounded number is not enough to conclude the comparison is wrong.

Build fixtures below, equal to, and above each threshold. When changing an operator, points exactly equal to the threshold are critical test cases to review.

## 5. Rising Sequence: Read State from Both `x` and Prior State

The example below has only alert `x > 85` and recovery `x <= 75`. Assume each row is an evaluation with valid data and no intervening warning or config changes.

| Evaluation | Computed x | Prior state | Result per lab design | Reason |
|---|---:|---|---|---|
| 1 | 70 | OK | OK | Has not exceeded 85 |
| 2 | 86 | OK | ALERT | Exceeded 85 |
| 3 | 84 | ALERT | ALERT | Has not reached recovery 75 |
| 4 | 76 | ALERT | ALERT | Still above 75 |
| 5 | 75 | ALERT | OK | Met `x <= 75` |
| 6 | 80 | OK | OK | Did not cross entry mark 85 |
| 7 | 86 | OK | ALERT | Crossed entry mark again |

Looking only at row 3 and row 6, both are below 85 yet have different states. This is the intended outcome of the chosen hysteresis zone.

Compared to a design without a separate recovery threshold, a sequence oscillating between 84 and 86 would repeatedly leave and re-enter the alert condition. Choosing `R = 75` in the lab keeps the alert across the 84 points, recovering only once `x` drops low enough.

If the recovery mark is set too low relative to the real baseline, the monitor may remain alerting long after the primary impact has subsided. Measure meaningful recovery times for the system and team workflow rather than picking threshold gaps out of habit.

## 6. Falling Sequence: Reversing the Recovery Zone

Suppose `lab.worker.disk.available_gib` is a constructed GAUGE whose values are defined in GiB. This example also has only one alert tier to clarify the mechanism:

```text
Trigger alert: x < 10 GiB
Recovery: x >= 12 GiB
```

| Evaluation | Computed x (GiB) | Prior state | Result per lab design |
|---|---:|---|---|
| 1 | 15 | OK | OK |
| 2 | 9 | OK | ALERT |
| 3 | 10 | ALERT | ALERT |
| 4 | 11.9 | ALERT | ALERT |
| 5 | 12 | ALERT | OK |
| 6 | 11 | OK | OK |
| 7 | 9 | OK | ALERT |

At run 6, 11 GiB is not below 10 so it does not re-trigger. At run 3, 10 GiB has not reached recovery 12 so the prior state is retained in the example.

With a two-tier design for free disk space, warning can be placed at a higher remaining space than alert. Each tier's recovery mark is placed toward the improving direction—meaning higher free space than the corresponding entry threshold.

These numbers are not capacity requirements for a real system. A small disk, a large disk, and a write-heavy workload have different needs; thresholds must be interpreted alongside consumption rate and executable actions.

## 7. When Adding Warning, Consider Recovery for Each Tier

Two-tier CPU lab design:

| Parameter | Lab value | Intent |
|---|---:|---|
| Warning | 70 | Pay attention when `x` exceeds 70 |
| Alert/Critical | 85 | Act when `x` exceeds 85 |
| Warning recovery | 60 | Require `x` to drop to warning recovery mark |
| Alert/Critical recovery | 75 | Require `x` to drop to alert recovery mark |

With trigger direction `>`, the warning mark is lower than the alert mark to give an early attention zone. Each tier's recovery mark sits on the improving side of its respective entry mark. This is the example's hysteresis design, not a claim of a single mandatory set of inequalities for every monitor type.

Read individual scenarios:

- From OK, `x = 72` has crossed warning but not alert.
- From WARNING, `x = 68` has not reached warning recovery 60, even though it is below the warning entry mark 70.
- When `x` rises to 90, the severe alert condition is satisfied.
- While ALERT and `x` drops to 80, alert recovery 75 is not yet met.
- Once the condition to leave ALERT is met, WARNING must still be evaluated; "leaving ALERT" does not default to OK.

Datadog has an `ALERT → WARNING` transition and dedicated notification variables for it, in addition to transitions recovering to OK. See [Notification Variables](https://docs.datadoghq.com/monitors/notify/variables/).

Do not turn the threshold table into a pure classification solely by `x`. With hysteresis, values in the zones between thresholds must be read alongside the prior state. When verifying a two-tier monitor, step through the rising branch, falling branch, direct jump into alert, and direct drop to the low zone; record the actual state of each group.

The alert recovery mark 75 in the example is still higher than the warning mark 70. Therefore, meeting the condition to leave alert is not enough to declare the signal is below all warning conditions. Notification content and operational workflows must keep this distinction clear.

## 8. The Evaluation Window Affects Both Triggering and Recovery

With an `avg(last_5m)` query, one new low CPU sample will not necessarily bring the 5-minute average down to recovery. With `max(last_5m)`, a single high value remaining in the window can continue keeping `max` high.

Hand-calculated example assuming five equally weighted values:

```text
100, 100, 100, 100, 20 → average = 84
100, 100, 100, 20, 20  → average = 68
```

In the alert-only example from Section 5, average 84 has not reached recovery 75; average 68 has. This is an arithmetic illustration, not a description of all Datadog bucketing and arrival-timing details.

Aggregators serve different questions:

| Window aggregator | What to understand when setting thresholds |
|---|---|
| Average | Average magnitude; can make short spikes less prominent |
| Max | Highest value in the evaluated series; a spike still in the window can influence it |
| Min | Lowest value in the evaluated series; must be interpreted according to alert direction |
| Sum | Cumulative total of matching values; must match metric semantics |

Cross-reference [Metric Monitor — Define the metric](https://docs.datadoghq.com/monitors/types/metric/#define-the-metric). Do not copy an `average` threshold over to `max` while assuming sensitivity and recovery time stay unchanged.

A metric aggregated across all hosts can also mask a failing host. If the goal is per-host tracking, grouping is a design decision prior to thresholds. Recovery of one group does not prove all hosts have recovered.

## 9. Recovery Threshold Differs from Waiting Time and Other Evaluation Options

Distinguish the mechanisms:

| Mechanism | Quantity being controlled |
|---|---|
| Recovery threshold | Numeric mark required to leave the corresponding state |
| Evaluation window | Data interval used to compute the query |
| Evaluation delay | Shifts data evaluation backward to fit late-arriving sources where supported |
| Require full window | Data sufficiency condition for the evaluation to run |
| Renotify | Repeats notification as configured while the condition remains unresolved |

API options are described in [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/). Picking a recovery threshold does not automatically configure a consecutive stability duration.

For instance, `critical_recovery: 75` in the CPU lab means a CPU mark in the query's units, not 75 seconds. Do not invent an arbitrary field named "recovery duration" in a metric monitor and expect it to take effect.

Documentation for `threshold_windows.recovery_window` belongs to anomaly monitors, not as a default mechanism to add a separate recovery window to every metric threshold monitor. When a specific stability duration is required, you must pick a configuration or monitor type that truly supports it and verify its meaning.

Require full window can prevent some evaluations from running when data does not satisfy the condition. Thus, a theoretical `x` table alone cannot predict real state without accounting for data status. Document these options alongside thresholds so others can explain why a monitor has not changed state.

## 10. Mapping UI and JSON Names in Metric Monitors

In metric monitors, alert/critical names often appear in two contexts: the UI shows Alert, whereas `options.thresholds` uses the key `critical`. Warning and the two recovery thresholds have corresponding keys; see [Monitor API Options — Metric alert options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#metric-alert-options).

| Meaning | Key in `options.thresholds` |
|---|---|
| Alert threshold | `critical` |
| Warning threshold | `warning` |
| Alert recovery threshold | `critical_recovery` |
| Warning recovery threshold | `warning_recovery` |

Reference JSON for the CPU lab design:

```json
{
  "name": "Lab checkout — CPU per host",
  "type": "metric alert",
  "query": "avg(last_5m):avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host} > 85",
  "message": "Lab example: check status, host scope, and assigned runbook.",
  "tags": [
    "env:lab",
    "service:checkout"
  ],
  "options": {
    "thresholds": {
      "critical": 85,
      "warning": 70,
      "critical_recovery": 75,
      "warning_recovery": 60
    }
  }
}
```

This snippet has not been sent to the API or validated/created in an organization. It illustrates the `query` and `thresholds` parts; implementers still need to decide missing data, evaluation, permissions, notifications, and other suitable options.

Keep the critical threshold in the query consistent with `options`. Warning is declared through threshold options in documented metric monitor configurations, rather than appending an arbitrary second warning operator at the end of the query.

Tags on the monitor object help organize resources; the metric's scope resides in the query. Adding `env:lab` as a tag on the monitor object does not replace filtering `env:lab` in the query if that is the intent.

When using the UI, set the thresholds in Set alert conditions and Advanced Options respectively. Read back the saved configuration to verify the actual numbers, operators, and groups match the design. This lesson does not interact with the real UI or API.

## 11. Units and Baselines Determine the Threshold Numbers

For the 0–100 CPU lab, threshold 85 means 85 percent per the assumed contract. If another metric reports a fraction, the equivalent amount would be 0.85. Using the same number 85 for both formats creates two different conditions.

Similarly, a duration of 500 ms equals 0.5 s or 500000000 ns. Choose thresholds according to the numeric value and unit actually used by the query/editor/API; check metadata and payloads rather than guessing from a formatted label on a dashboard.

For ratios, verify both numerator and denominator. The window-wide error rate is total errors divided by total requests in the same set; averaging per-interval rates can give a different result if request volume varies across intervals. A numerically accurate threshold can still evaluate the wrong intent if the formula is not right.

Base warning/alert selection on explainable factors:

- User impact or operational limit to detect.
- Baseline level, variance, and load cycles within the query scope.
- Time the team needs to investigate/intervene.
- Actions still possible when warning vs. alert triggers.
- Actual collected data and its coverage.

A warning placed too close to alert may not buy much reaction time; placed too far from actionable levels, it can train the team to ignore it. A recovery mark placed far from normal ranges can keep alerts lingering. These trade-offs must be measured with appropriate history and test cases, not solely by reduced notification counts.

## 12. Missing Data, Downtime, and Auto-Resolve Do Not Prove Signal Recovery

Having no new points does not default to `x = 0` or mean the system is healthy. Missing-data behavior depends on monitor type, query, and configuration. See [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/) before interpreting state when data stops.

| Symptom | What must be determined |
|---|---|
| CPU stops reporting while alerting | Is the Agent/host still running and how does the monitor handle missing data? |
| A group disappears | Is the group still tracked or did its lifecycle change? |
| No notification received | Did state change or was only the notification path affected? |
| Monitor auto-resolves | Did it reach recovery via data or via another mechanism? |

Auto-resolve is a different option from recovery thresholds. Configuration docs describe it in the context of a monitor no longer receiving data; do not use the auto-resolve timestamp as proof that the metric dropped below the recovery mark.

Downtime mutes alerts/notifications within its configured scope, yet does not stop the monitor from transitioning state. See [Downtimes](https://docs.datadoghq.com/monitors/downtimes/). Therefore, seeing no notifications during maintenance is not enough to conclude the monitor is OK.

If the goal is to demonstrate hysteresis, use a continuous synthetic data series and control non-threshold mechanisms in the lab. Record missing-point or skipped cases separately instead of putting them into the table as an evaluated numeric value.

## 13. Notification Content Must Accurately Reflect State Transitions

A group may need different actions when entering warning, escalating to alert, stepping down to warning, and returning to OK. Do not reuse a generic "fully recovered" message for every transition out of ALERT.

Datadog provides notification conditional blocks such as `is_warning`, `is_alert`, `is_alert_to_warning`, `is_warning_recovery`, and `is_alert_recovery`. The last two recovery blocks correspond to `WARNING → OK` and `ALERT → OK`; see [Notification Variables](https://docs.datadoghq.com/monitors/notify/variables/).

Lab content example, without recipient addresses or send commands:

```text
{{#is_warning}}
Lab warning: check CPU trend for the relevant group and operational headroom.
{{/is_warning}}

{{#is_alert}}
Lab alert: investigate CPU within query scope, cross-check checkout impact.
{{/is_alert}}

{{#is_alert_to_warning}}
Stepped down from ALERT to WARNING; continue monitoring, do not treat as OK yet.
{{/is_alert_to_warning}}

{{#is_warning_recovery}}
Warning returned to OK per monitor condition; verify impact before closing handling.
{{/is_warning_recovery}}

{{#is_alert_recovery}}
Alert returned to OK per monitor condition; document outcome and related signals.
{{/is_alert_recovery}}
```

In a real configuration, verify which branch renders for each transition and who actually receives it. Conditions can interact depending on context; do not assume merely writing a template guarantees all content and routing are right.

Keep notifications focused on necessary context: group, query/window, units, and approved investigation/runbook links. Avoid putting raw logs or private data in notifications when only an aggregated indicator is needed.

Renotify is a configured reminder, not a new trigger caused by crossing the threshold again. Notification count over a period therefore does not automatically equal the number of `OK → ALERT` transitions.

## 14. Verify Per Group and Per State-Transition Path

If a query groups by `host`, each host can have a different history. You must track per-group state to explain results, instead of looking only at an overall summary state at the top of the page.

Example synthetic computed `x` points for two hosts:

| Lab timestamp | Host A | Host B | Question to verify |
|---|---:|---:|---|
| T1 | 65 | 65 | What state do both start in? |
| T2 | 90 | 72 | Does A enter alert while B is in the warning zone per design? |
| T3 | 80 | 68 | Which recovery marks are still holding the two groups? |
| T4 | 74 | 59 | May A still remain in warning; has B met warning recovery? |
| T5 | 59 | No points | Distinguish recovery via `x` from missing-data handling |

This table is an observation plan for the two-tier configuration in Section 7, not output from running Datadog. The questions help learners record actual transitions and explain them under the active configuration, especially in the overlap zone between tiers.

Prepare at least these paths:

- From OK rising gradually through warning to alert.
- From OK jumping directly to alert.
- From alert dropping into the zone short of recovery.
- From alert dropping into the zone that may still stay warning.
- From warning dropping below entry mark yet not reaching warning recovery.
- From warning or alert dropping deep into the recovery zone.
- Values exactly equal to thresholds and on both sides close to boundaries.
- Missing data while in OK, WARNING, and ALERT within lab scope.

Do not assume a new group shares the same history as an old group just because their names are similar. Record the actual tags and group identifiers being evaluated, along with relevant delays or lifecycle choices.

## 15. When a Monitor Has Not Recovered, Check Evidence in Order

The claim "the graph is already low yet the monitor is still red" must be broken down across several checks:

1. **Same query and scope:** does the viewed graph use the same metric, service, host, and formula?
2. **Same numeric quantity:** does the graph read percent, fraction, milliseconds, or something else?
3. **Same timing:** is a single low latest point being compared against an `average`/`max` of the entire window?
4. **Chosen recovery:** does the monitor require `x` to move past the entry mark to recover?
5. **Prior state and group:** is it ALERT or WARNING, and which group still holds that state?
6. **Did the evaluation run:** was there enough data and was there any delay/skip?
7. **Other mechanisms:** do missing data, downtime, or notification paths alter how it looks?

Do not lower the recovery threshold just because one graph screenshot looks fine. If the lab mark 75 is no longer suitable, adjust with documented justification and re-test transition paths rather than simply clearing red from a dashboard.

For instance, with `max(last_5m)`, a spike still inside the window can keep `x` above recovery. With `average`, older points still contribute to the average. A low latest raw sample has not yet replaced the `x` that the monitor actually compares.

If notifications do not appear despite a state change, inspect notification settings and muting mechanisms. If state stays alert while responders have finished an action, verify the action's effect using real signals instead of assuming the monitor must flip immediately.

## 16. Lab Practice on a Lab Metric

The practice below uses assigned resources, synthetic data, and lab identities. You do not need to generate real load or send notifications to others to learn these inequalities.

**Step 1 — Write the contract.** Choose a gauge with clear units. Record scope, grouping, evaluation window, and aggregator. Distinguish raw values from post-evaluation `x`.

**Step 2 — Define actions per tier.** Write who needs to know warning, what alert requires, and what recovery proves. If a warning has no clear purpose yet, record that as an open design gap instead of adding a mark just to fill four numbers.

**Step 3 — Compute a single-tier table.** Use `alert > 85 / recovery <= 75` or `alert < 10 / recovery >= 12`. Fill in states from both `x` and prior state. Change the operator to the inclusive variant and recompute boundary points.

**Step 4 — Prepare a two-tier config.** Use the marks from Section 7 as an example or your own justified set. Record warning/critical along with both recovery marks and corresponding units. Keep `critical` consistent between query and `options`.

**Step 5 — Verify if deployment scope is granted.** If tasked with creating a lab monitor, use the appropriate validation/preview tools and identity. If tasked only with design, keep deliverables at configuration and expected tables; do not call real APIs or create operational monitors.

**Step 6 — Observe transitions.** Record timestamp, group, `x`, prior/post state, and non-threshold mechanisms. With test data, sustain points long enough to affect the evaluation window rather than expecting a single sample to drive the entire result.

**Step 7 — Check notifications within allowed scope.** Inspect message preview or approved test channels for each branch. If sending is not permitted, explicitly note routing/delivery as untested; do not click send test to real people or channels.

**Step 8 — Record results and limitations.** Separate hand-calculated tables, prepared configuration, saved monitor, and observed transitions. Successful validation or saving does not by itself prove thresholds are operationally meaningful.

A lab record can look like:

```text
Metric and unit:
Query/window/group:
Operator and four thresholds:
Initial state:

Evaluation run:
Group:
Considered data range:
Post-aggregation x:
Prior state:
Expected outcome:
Observed state if tested:
Relevant missing data/delay/downtime:
Previewed or verified notification:
Remaining limitations:
```

This lesson text itself has not executed these steps on a Datadog account. The practice cases are intended for learners within their own lab scope.

## 17. Threshold Changes Must Retain Rationale and Rollback Plan

A threshold change can turn a currently healthy monitor into alerting, or allow an alerting state to become eligible to leave at the appropriate evaluation. Therefore, inspect current state and purpose before editing.

Constructed change log example:

```text
Problem:
  x fluctuates near the entry threshold causing frequent state flips in the lab.

Previous design:
  Alert > 85, no separate recovery threshold.

Proposed change:
  Add critical_recovery = 75 for the same query/window.

Intended effect:
  Hold alert when x only drops to 84; recover only once x <= 75 is met.

What to monitor:
  Alert hold duration, cases failing to recover to baseline,
  per-group transitions, and notification content.

Rollback:
  Save previous configuration and rationale for re-selecting thresholds if outcomes are unsuitable.
```

Reducing notification count is not enough to conclude a monitor is better. If a threshold change misses real impact or holds alerts too long, re-evaluate against operational goals.

Read back the query and thresholds after saving to avoid accidentally changing units or editing only one field. If managing monitors via code/API, reconcile the source of truth with the running resource; do not let a subsequent apply silently revert to old thresholds.

Mechanisms can differ across monitor types. For instance, new Event monitors have specific limitations around recovery thresholds per [Migrating to the New Events Features](https://docs.datadoghq.com/events/guides/migrating_to_new_events_features/). Do not copy the metric alert JSON in this lesson verbatim to another monitor type simply because the UI also displays the words Warning/Alert.

## 18. Pitfalls to Avoid When Reading Results

| Misconception | More accurate check |
|---|---|
| `x` is below alert so it must be OK | Check recovery threshold, active warning, and prior state |
| Recovery threshold is seconds to wait | Check numeric quantity unit and separate evaluation options |
| `>` and `>=` are just stylistic variants | Test exact boundary values at entry/recovery marks |
| One new low sample proves the monitor recovered | Read `x` of the actual evaluated query/window |
| Whole monitor OK means every group has healthy data | Check scope, group states, and missing-data handling |
| No notification means no alert | Reconcile state against downtime/routing/delivery |
| `ALERT → WARNING` is full recovery | Keep warning-level content and follow-up actions |
| Threshold 85 works for every CPU metric | Check fraction, percentage, or other quantity types |
| Widening hysteresis always makes a monitor better | Check risk of holding alerts too long and hiding changes |
| Changing dashboard colors fixed monitor thresholds | Inspect monitor configuration independently |

These prompts support learning how to read and design monitors. They do not replace verifying a real system or recording that formal Content QA has been executed.

## 19. Threshold Set Handover Template

```text
Detection purpose / impact to know:
Owner and actions per tier:

Monitor type:
Metric/data source and contract:
Filter / group keys:
Query, formula, and actual x compared:
Unit of x:
Evaluation window / aggregation:
Delay, full-window, and missing-data behavior:

Operator:
Warning:
Alert/Critical:
Warning recovery:
Alert/Critical recovery:
Condition at exact threshold boundary:
Rationale for hysteresis gap:

Transitions to verify:
Messages for warning/alert/alert-to-warning/recovery:
Whether routing and delivery are verified:
Relevant downtime/auto-resolve:

Fixture table and expected results:
Actual observed results:
Unverified limitations:
Previous config / rollback / review date:
```

Warning and alert indicate attention levels from the query result; recovery defines when the signal has improved enough to leave the corresponding state. Keep units, operators, windows, and state history explicit, then verify both rising and falling directions. Explainable thresholds help operations teams respond more consistently to data and the notifications they receive.
