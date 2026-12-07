# Monitor-Based SLOs and Satisfactory Monitor Time

A monitor may be back in the OK state after the team resolves an incident. Even so, the 30-day SLO may still miss its target because the earlier ALERT period remains inside the evaluation window. Conversely, a monitor may have just transitioned to ALERT while the long-term SLO is still meeting its target.

A monitor-based SLO in Datadog helps answer: **within the chosen window, how much time was evaluated as good according to the monitor?** To understand this number, you need to know what condition the monitor evaluates, for which subjects, and how missing-data intervals are handled.

This lesson belongs to the SLO and error budget curriculum, focusing on choosing source monitors, reading status durations, and interpreting operational results. Metrics, logs, and APM traces remain necessary to pinpoint root causes when the monitor reflects quality degradation.

After this lesson, you can:

- Explain the time-based measurement of a monitor-based SLO.
- Distinguish a monitor threshold from an SLO target.
- Calculate uptime from a simple timeline table.
- Understand the effect of WARN, NO DATA, multiple monitors, and multiple groups.
- Distinguish notification muting from adjusting calculations via SLO corrections.
- Create a specification and verification workflow before using an SLO for decisions.

All service names, monitor IDs, metrics, and figures in examples are constructed by the lesson for practice.

## 1. The SLO Measures the State of an Evaluation

### 1.1. Basic Definition

A monitor-based SLO uses the time a monitor exhibits good behavior as its SLI. Datadog supports monitors from Metric Monitor Types, Synthetic, and Service Checks. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

It can be expressed as:

```text
Time-based SLI
  = time counted as good
    / total counted time in the window
```

If there are no excluded periods or special rules and time is completely classified:

```text
Uptime %
  = 100 × (Total time - Bad time)
          / Total time
```

Keep the phrase "counted" in the definition. With missing data, paused Synthetics, or SLO corrections, you cannot assume the denominator always equals the entire calendar interval you are viewing.

### 1.2. From Data to SLO Result Involves Multiple Layers

```mermaid
flowchart LR
    A[Metric or check result] --> B[Monitor query and scope]
    B --> C[Threshold, window, and evaluation rules]
    C --> D[Monitor state history]
    D --> E[Time classification for SLO]
    E --> F[Comparison against SLO window target]
```

A change in the first layer can propagate to the final result. A configuration change in the middle layers can also alter the measurement's meaning even when the actual system did not change.

Example:

```text
Source data:
  Checkout latency by region.

Monitor:
  evaluates latency using the selected window and threshold.

SLO:
  calculates the fraction of time the monitor met the requirement over 30 days.
```

This SLO figure describes the outcome of the entire evaluation chain; it does not directly count individual fast or slow requests.

### 1.3. Monitor Uptime Needs an Accurate Name

Suppose a monitor checks for high CPU. An SLO built on that monitor reflects the time the CPU condition was not in ALERT per configuration. It does not by itself prove the entire checkout flow worked well.

For a monitor checking the checkout flow via Synthetic, the number is closer to journey experience, yet still constrained by test data, run locations, and the test's alert conditions.

Clear enough names could be:

```text
Checkout gateway latency — monitor uptime
Checkout synthetic journey — monitor uptime
Checkout worker capacity — internal operational objective
```

Do not use an overly broad name like "Entire application availability" if the source monitor only evaluates one narrow condition.

## 2. Distinguishing Three Commonly Confused Thresholds

### 2.1. The Monitor Threshold Determines Status

Suppose an illustrative monitor has the query:

```text
avg(last_5m):avg:lab.checkout.latency_ms{env:prod,service:checkout-api} by {region} > 800
```

The metric `lab.checkout.latency_ms` is a custom metric created for the example, measured in milliseconds.

This query illustrates comparing the evaluated average against `800 ms`. It does not claim every request in five minutes exceeded 800 ms.

Monitor configuration includes query, threshold, window, and evaluation options. Source Data displays raw input data; Evaluated Data shows results under the evaluation configuration. [Datadog Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

### 2.2. The SLO Target Determines Required Good Time

An illustrative target:

```text
At least 99.9% of counted time in the past 30 days
must meet requirements according to the source monitor.
```

Here:

| Component | Meaning |
| --- | --- |
| 800 ms | Threshold in the example monitor to determine state |
| Five minutes | Monitor data window at each evaluation |
| 99.9% | Good-time level to achieve for the SLO |
| 30 days | Status aggregation window of the SLO |

Changing the SLO target from 99.9% to 99% does not change the monitor's threshold. Changing the monitor threshold from 800 ms to 1,200 ms alters the condition producing the states that the SLO depends on.

### 2.3. Monitor Warning and SLO Warning Belong to Two Layers

Monitor WARN reflects a warning level before ALERT. In a monitor-based SLO, WARN is counted as OK. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

An SLO warning level, if configured, relates to the cumulative quality ratio against the objective. These two levels should not be used interchangeably by name.

Example:

```text
Monitor is WARN:
  may be a sign requiring attention,
  but that time is still counted as good under this SLO rule.

SLO is warning:
  the time ratio in the window has approached or reached
  the quality level the team wants to watch.
```

If WARN already represents an experience users find unacceptable, revisit the monitor design and SLI model. Do not assume every yellow state counts as bad time.

## 3. Calculating Satisfactory Time from a Monitor

### 3.1. Using a Timeline Table with Explicit Assumptions

Consider a full 1,440-minute day with no missing data or corrections. Suppose the monitor has this history:

| Interval | Duration | Status | Classification in Example |
| --- | --- | --- | --- |
| 00:00–09:00 | 540 minutes | OK | Good |
| 09:00–09:20 | 20 minutes | WARN | Good |
| 09:20–09:35 | 15 minutes | ALERT | Bad |
| 09:35–24:00 | 865 minutes | OK | Good |
| Total | 1,440 minutes |  |  |

From the table:

```text
Good time = 540 + 20 + 865 = 1,425 minutes
Bad time = 15 minutes

SLI = 1,425 / 1,440 × 100
    ≈ 98.9583%
```

A 20-minute WARN interval does not lower the SLI in this model. Only the 15-minute ALERT interval is the bad portion in the example.

The one-day period here is only for manual math. It does not imply configuring a one-day SLO target if that target type is not offered in the tool.

### 3.2. Count Duration, Not Notification Count

Suppose a monitor stays in ALERT once for 15 minutes and sends multiple renotifications. The notification count does not determine the number of bad minutes.

Similarly, three brief ALERTs can have a smaller total duration than one long ALERT. To understand an SLO, examine state transition times and the length of each interval.

Example:

```text
Scenario A:
  one ALERT lasting 20 minutes.

Scenario B:
  four ALERTs, each 2 minutes long.
  total 8 minutes.

If other calculation conditions are identical:
  A has more bad time than B.
```

Incident counts, page counts, and state durations are related quantities, not identical ones.

### 3.3. Maintain Time Boundary Conventions

When building a reconciliation table, use half-open intervals starting at effective time and ending before the next boundary:

```text
[09:20, 09:35): ALERT
[09:35, ...):  OK
```

This convention avoids double-counting the exact 09:35 boundary. When comparing with Datadog, inspect the same timezone and the same data range to avoid boundary drift.

Do not take a single OK status snapshot at 09:40 and assume the entire preceding hour was good.

### 3.4. Precision Limits Must Fit the Objective

Datadog limits monitor-based target precision: 7- and 30-day windows allow two decimal places; 90-day windows allow three decimal places. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#setting-slo-targets).

A target very close to 100% leaves a tiny allowed bad-time margin. Compare that margin against actual monitor granularity and evaluation mechanics.

For instance, if the tolerance is only a few seconds while the monitor cannot reliably distinguish fluctuations of that length, extra decimal places do not produce a meaningful measurement.

## 4. Source Monitor Configuration Is Part of the SLI Definition

### 4.1. Evaluation Windows Can Make Status Differ from Raw Data

Suppose there is a brief latency spike. A monitor using a five-minute average can behave differently from a monitor using maximum on the same data.

That leads to two distinct questions:

```text
Data:
  were there slow requests or datapoints?

Status:
  did the monitor's aggregation and threshold produce an ALERT?
```

The SLO depends on the second question. Therefore, do not use a monitor-based SLO to claim a specific request ratio without a corresponding event measurement.

### 4.2. Recovery Time Also Depends on Configuration

Recovery thresholds or aggregation methods can keep a monitor in ALERT even after some datapoints return to normal. Evaluation delay also causes the monitor to evaluate a past data segment rather than the one that just ended. [Datadog Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

Self-constructed example:

```text
10:00:
  the application begins responding normally again.

10:00–10:05:
  the window used by the monitor may still contain earlier error data.

After subsequent evaluations:
  the monitor returns to OK once the recovery condition is met.
```

Do not treat these example timestamps as fixed delays for every monitor. When investigating, read the actual query and evaluation options.

### 4.3. Changing a Monitor Changes More Than "Noise"

Before modifying a threshold or window to reduce alerts, document:

- Is the monitor serving as a source for any SLO?
- Does the change alter the good-time condition?
- Do consumers of the SLO report need to know the new definition?
- Should representative error intervals be reviewed under both configurations?

For example, raising a latency threshold can cut ALERT duration without making the service faster. Improved SLO results after a change must be interpreted alongside configuration history.

### 4.4. Manual Resolve Does Not Fix the Data

Clicking Resolve on a monitor status page temporarily sets status to OK; the next evaluation still follows incoming data and may return the monitor to a failing state. [Datadog Monitor Status Page](https://docs.datadoghq.com/monitors/status/).

In operational workflows, note whether a status represents recovery from data or a manual action. Do not treat the resolve button as proof that quality stabilized or as a way to fix an SLO.

## 5. NO DATA Must Be Read According to Configuration

### 5.1. Identical Labels Can Have Different Calculations

Datadog maps On Missing Data to SLOs based on monitor options. `Show NO DATA` counts as uptime, whereas `Show NO DATA and notify` counts as downtime. [Migrating to On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

Primary cases:

| Monitor Option | Impact in SLO |
| --- | --- |
| Evaluate as zero | Compares zero with threshold; outcome determines good/bad |
| Show last known status | Retains previously known status |
| Show NO DATA | Uptime |
| Show NO DATA and notify | Downtime |
| Show OK | Uptime |

Do not oversimplify the rule to "all NO DATA is bad" or "every state other than ALERT is good" while ignoring the missing-data setting.

### 5.2. Evaluate as Zero Must Be Read with Comparison Direction

Self-constructed example:

```text
Monitor A:
  alerts when error count > 10.
  Empty result is evaluated as 0:
  0 does not exceed 10, so it does not meet that ALERT condition.

Monitor B:
  alerts when heartbeat count < 1.
  Empty result is evaluated as 0:
  0 is less than 1, so it meets the ALERT condition.
```

Same zero substitution, yet opposite meanings. Missing error counts and missing heartbeats are two distinct operational situations.

### 5.3. Keeping Last Known Status Can Extend Good or Bad Portions

Suppose data stops at 12:00:

```text
If previous status was OK:
  keeping last known status can continue showing good.

If previous status was ALERT:
  that option can continue showing bad.
```

When seeing a long flat stretch of status, check the timestamp of the last datapoint. That stretch may reflect status retention rather than continuous observation of the service.

### 5.4. Legacy and Current Configurations Must Be Read Correctly

Monitors managed via API may still use legacy No Data fields; they are not automatically upgraded to `on_missing_data`. [Migrating to On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

In practice exercises, simply record the existing configuration accurately. Do not bulk-change configuration fields before determining their impact on monitors and associated SLOs.

Example configuration snippet to recognize:

```json
{
  "on_missing_data": "show_and_notify_no_data"
}
```

This is an illustrative option, not a default to apply to every metric.

### 5.5. A High SLO Still Requires Complete Data Evidence

If a telemetry source stops sending while the monitor's option counts that interval as uptime, the SLO can remain high. The team needs additional checks on the observability of the data source itself.

In documentation, note:

```text
Is continuous data expected?
Which source confirms the service is still running?
How are intervals without data counted?
Who investigates when telemetry is interrupted?
```

These questions separate service quality from measurement completeness.

## 6. Multiple Monitors and Multiple Groups Change Overall Reading

### 6.1. Overall Requires Every Subject in Scope to Pass Together

For a monitor-based SLO with groups, overall uptime requires the groups in scope to all be up. It is not the average of individual percentages. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Consider two groups A and B across 10 equal intervals with no missing data or corrections:

| Interval | A | B | Overall Good? |
| --- | --- | --- | --- |
| 1 | OK | OK | Yes |
| 2 | OK | OK | Yes |
| 3 | ALERT | OK | No |
| 4 | ALERT | ALERT | No |
| 5 | OK | ALERT | No |
| 6 | OK | OK | Yes |
| 7 | OK | OK | Yes |
| 8 | OK | OK | Yes |
| 9 | OK | OK | Yes |
| 10 | OK | OK | Yes |

Results:

```text
A good 8/10 intervals = 80%.
B good 8/10 intervals = 80%.

Overall good at 1, 2, 6, 7, 8, 9, 10:
  7/10 intervals = 70%.
```

Do not sum bad time to four intervals because interval 4 overlaps between both groups. Nor should you average 80% and 80% to conclude overall is 80%.

### 6.2. Thinking in Terms of the Union of Bad Intervals

For simple, fully classified examples:

```text
Overall bad intervals
  = union of bad intervals of counted subjects.

Overall good intervals
  = intervals where all counted subjects are good.
```

This model helps when reconciling multiple monitors. It does not replace special rules for Synthetics or missing data.

If you add a monitor that does not serve the same quality objective, you can make the SLO reflect an extra condition readers are unaware of. Explain why each monitor must participate.

### 6.3. One Multi-Alert Monitor vs. Multiple Monitors Are Different Configurations

When the source is a single multi-alert monitor, Datadog provides an option to calculate over selected groups. When the source consists of multiple monitors, that group selection is not supported. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Example:

```text
Option A:
  one latency monitor, grouped by region.
  Can specify region groups in the SLO scope.

Option B:
  latency monitor + connection error monitor.
  SLO reflects the combination of selected monitors.
```

The two options have different meanings. If the objective applies only to specific production regions, confirm that the source selection expresses the intended scope before creating it.

### 6.4. SLO Tags Do Not Filter Monitor Data

Suppose an SLO is tagged `env:prod`, but the source monitor tracks both production and staging. Tags on the SLO object organize resources; they do not rewrite the monitor's query or group set.

Documentation should have three distinct lines:

```text
SLO metadata:
  name, team, service, environment used for management.

Source monitor:
  actual ID and query evaluating data.

Counted groups:
  all or an explicit selection list.
```

When a production SLO is dragged down by staging, inspect the source and groups instead of only editing display labels.

### 6.5. Changing Groups Must Be Tracked

A monitor grouped by host or container can have a highly dynamic set of subjects. A monitor grouped by region or service may be steadier, yet still needs review when architecture changes.

Before picking "all groups", ask:

- Are there experimental or out-of-scope groups?
- Should a newly appearing group affect overall?
- How is a group that stops reporting handled?
- Does a manual list of selected groups miss new subjects?

The answers depend on the quality objective, not merely how many groups the UI can display.

## 7. Synthetics and Service Checks Have Their Own Semantics

### 7.1. Test Pass Rate Is Not Identical to Monitor Good Time

Synthetic monitors evaluate results across time, retries, and location conditions. A monitor may not ALERT even when one run fails, or may recover while some locations still fail if alert criteria are no longer met. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Self-constructed example:

```text
Test runs from three locations.

One run at location A fails,
but the alert condition requires a longer sustained failure
or a different location scope.

Per-run results:
  contains failure.

Monitor status:
  not necessarily ALERT.
```

Because the SLO reads monitor status, it cannot be recalculated simply as "passes / total runs" while ignoring alert settings.

### 7.2. Synthetic Overall Can Have Exceptions Compared to Regular Groups

A grouped Synthetic with waiting conditions, required failing group counts, or custom retries can yield overall uptime different from standard group-status aggregation. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Therefore, when using Synthetics as a source, record:

```text
Run frequency.
Selected locations.
Fast retries.
Duration failure must persist.
Number of locations or location condition to ALERT.
```

Open a period with real failures and trace it from run to monitor status to SLO. If you cannot connect those three layers, do not label it "global uptime" with a broader meaning than the test condition actually protects.

### 7.3. Pause and Mute Have Different Consequences

Muting a Synthetic monitor still lets tests run; pausing stops execution. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/). When a Synthetic is paused, a monitor-based SLO excludes that missing-data interval from calculation. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

This is one reason to record pause intervals in operational logs. Afterward, the SLO may no longer calculate over the entire calendar period the reader assumes.

Do not use pause to make metrics look better. Decisions to stop tests must rest on execution purpose and visibility impact.

### 7.4. Service Checks Also Require Checking Missing-Data Options

For a service check monitor, ignoring missing data counts as uptime; configuring an alert on missing data counts as downtime. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

For instance, a database check that last reported OK and then stopped sending must be interpreted per the monitor's option. Do not infer the database is still running solely from SLO history if the check emitter itself stopped.

## 8. Muting, Downtimes, and SLO Corrections Are Different Decisions

### 8.1. Silencing Notifications Does Not Exclude ALERT Time

Muting a monitor does not change monitor-based SLO calculations. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Sample scenario:

```text
22:00:
  team starts maintenance and mutes notifications.

22:05–22:15:
  monitor still reflects ALERT.

22:15:
  monitor recovers.

22:30:
  maintenance window ends.
```

Without a calculation adjustment or another exclusion rule, the bad time in this scenario still counts. The team knowing about the impact ahead of time does not turn impact into good time.

### 8.2. Corrections Change the Counted Time Set

SLO status corrections allow adjusting windows by policy. For monitor-based SLOs, the corrected interval is excluded from calculation. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections).

Simple example with no other exceptions:

```text
Observation interval: 1,440 minutes.
There are 15 minutes of ALERT.
Of which 10 minutes fall within an applied correction.

Remaining counted total time:
  1,440 - 10 = 1,430 minutes.

Remaining counted bad time:
  15 - 10 = 5 minutes.

Good time:
  1,425 minutes.

SLI after correction:
  1,425 / 1,430 × 100
  ≈ 99.6503%.
```

Do not calculate by converting those ten minutes into uptime inside the 1,440 denominator. Excluding from the denominator means something different from treating the interval as good time.

### 8.3. Preserve Both the Measurement and the Adjustment Reason

A clear record might note:

```text
Actual impact:
  15 minutes of ALERT occurred.

SLO adjustment:
  excluded 10 minutes per agreed maintenance scope.

Evidence sources:
  monitor history, maintenance timestamps, and correction record.

Owner:
  team responsible for approving SLO interpretation.
```

A correction does not alter metrics, logs, or traces showing the incident. It alters how the indicator is calculated over the applied scope.

When comparing two reports, check whether they use the same corrections. If not, different percentages may stem from calculation changes rather than differing service quality.

## 9. Creating a Monitor-Based SLO from a Specification

### 9.1. Pick a Monitor Meaningful to the Service

Suppose the team wants to track Checkout latency in production. Before creating the SLO, document:

```text
SLO name:
  Checkout gateway latency — monitor uptime.

Purpose:
  track time when the latency condition is evaluated as satisfactory by the monitor.

Source monitor:
  specific ID of the production monitor.

Scope:
  verify query and counted regions.

Target:
  99.9% over the past 30 days, as an example only.

Missing data:
  record actual option and meaning in the SLO.

Limitations:
  does not directly measure the ratio of fast requests;
  does not cover client-side errors before the gateway.

Owner:
  Checkout team.
```

If you need to know how many requests succeeded or were fast, consider a metric-based SLO. If you only want a metric condition per time slice without maintaining an underlying monitor, consider a Time Slice SLO. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

### 9.2. UI Workflow

Practical steps:

1. Open Service Level Objectives and select Create New.
2. Select **By Monitor Uptime**.
3. Find the source monitor by name and verify its ID.
4. If using a multi-alert monitor, decide whether to count all or specific groups.
5. Select the target and window.
6. Write the name, description, owner, and management tags.
7. Review source and scope before saving.
8. Once created in an authorized environment, open the details and reconcile history.

Watch out for identical monitor names in other environments. Picking the right name string with the wrong ID can make the SLO reflect another service.

You do not need to select multiple monitors just to make the SLO look thorough. Every added source must have a reason tied to the objective.

### 9.3. API Payload Clarifies Reference Relationships

Illustrative example with a hypothetical ID:

```json
{
  "name": "Checkout gateway latency - monitor uptime",
  "type": "monitor",
  "description": "Track time Checkout latency monitor meets requirement. Check source monitor query, groups, and missing data.",
  "monitor_ids": [
    123456789
  ],
  "thresholds": [
    {
      "timeframe": "30d",
      "target": 99.9
    }
  ],
  "tags": [
    "service:checkout-api",
    "env:prod",
    "team:checkout"
  ]
}
```

With `type: monitor`, `monitor_ids` identifies the source; `thresholds` holds the window and target. The API includes `groups` to narrow a single-monitor SLO. [Create an SLO object](https://docs.datadoghq.com/api/latest/service-level-objectives/create-an-slo-object.md).

The sample payload omits `groups`. Before applying, understand the monitor's group scope rather than assuming `env:prod` on the SLO already filters the data.

If `groups` must be specified, pull actual group values from the monitor or exported configuration. Do not guess group identifier strings.

This lesson provides the payload to read the structure, not to submit resource creation requests.

### 9.4. Keep IDs and Source Descriptions for Future Audits

A governance record should contain:

```text
SLO ID.
Monitor ID or Monitor IDs.
Counted groups.
Target and window.
Definition effective date.
Owner and runbook path.
Known limitations.
```

The API provides operations to read SLO details and SLO history to aid lookups. [Datadog Service Level Objectives API](https://docs.datadoghq.com/api/latest/service-level-objectives/).

## 10. Reading Error Budget in Time Units

### 10.1. Example over a Full 30 Days

Suppose a full 30-day window with no excluded intervals:

```text
Total time:
  30 × 24 × 60 = 43,200 minutes.

Target:
  99.9%.

Allowed bad portion:
  100% - 99.9% = 0.1%.

Error budget:
  43,200 × 0.001 = 43.2 minutes.
```

If there are 20 bad minutes in the window:

```text
SLI:
  (43,200 - 20) / 43,200 × 100
  ≈ 99.9537%.

Budget used:
  20 / 43.2 × 100
  ≈ 46.30%.

Budget remaining:
  ≈ 53.70%.
```

"53.70% budget remaining" does not mean over half the time can fail. It is the remaining share of the 43.2-minute tolerance in the example.

### 10.2. Rolling Windows Keep Changing Results

Old incidents leave the window while new time enters. An SLO recovering via window roll does not necessarily mean the team just fixed another bug.

When recording a result, retain:

```text
Observation timestamp.
Timezone.
Window used.
Total counted time.
Relevant missing-data or correction intervals.
Monitors/groups causing bad time.
```

If there are corrections or excluded periods, do not assume the absolute budget still equals 43.2 minutes merely because the window label says 30 days. Check the calculation's actual denominator.

### 10.3. SLO Creation Support vs. SLO Alert Support Differ

Error budget alerts support monitor-based SLOs only when all sources belong to Metric Monitor Types; SLOs sourced from Synthetics or Service Checks are not covered by that support. For monitor-based SLOs with groups, error budget alerts rely on overall. [Datadog Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/).

Therefore, before designing notification flows, verify the source type rather than assuming every SLO has identical alerting capabilities.

In this lesson, the primary task is understanding the measurement and scope. Configuring budget-burn alerts requires dedicated recipients, thresholds, and response workflows.

## 11. Reconciling Results with Investigation Data

### 11.1. Start from the Interval Counted as Bad

The Monitor Status Page displays Source Data, Evaluated Data, and Transitions to reconcile data with status. [Datadog Monitor Status Page](https://docs.datadoghq.com/monitors/status/).

Example investigation workflow:

1. Select the interval where the SLO dropped.
2. Identify the relevant monitor or group.
3. Inspect ALERT transition and recovery timestamps.
4. Read source data alongside evaluation settings.
5. Open logs or traces for the exact service and time range.
6. Document the evidenced cause or what remains unclear.

Keep the same time range and tags when switching across products. If you inspect traces from another region, you may find normal data that fails to explain the SLO's bad interval.

### 11.2. Logs and Traces Explain the Impact

Example:

```text
SLO:
  12 bad minutes associated with region ap-southeast-1.

Monitor:
  latency exceeded condition, ALERT in the corresponding interval.

Logs:
  numerous database timeouts during that interval.

Traces:
  database access spans dominated total duration.

Change:
  a connection pool configuration was just deployed.
```

This chain is an investigative hypothesis supported by correlated data. To conclude the change was the root cause, gather further corroborating evidence, such as verifying the config and post-remediation behavior.

SLOs point to the time interval requiring attention; they do not by themselves identify the root cause.

### 11.3. Do Not Compare Status History with a Differently Aggregated Graph

A dashboard might use an average over a wider window, omit groups, or display a different percentile. A normal-looking graph is insufficient to refute an observed ALERT state.

Check:

```text
Same metric or source?
Same filters?
Same groups?
Same units?
Same window and aggregation?
Any evaluation delay?
Any configuration changes at that time?
```

Once every condition aligns, you have a basis to explain discrepancies between the data you are viewing and the SLO calculation.

## 12. Practice Exercise with a Sample Status History

This exercise can be done using timeline tables without inducing faults on a real system.

### 12.1. Part A: One Monitor with WARN and ALERT

Suppose there are 60 full minutes:

```text
00–20: OK
20–30: WARN
30–35: ALERT
35–60: OK
```

Calculate:

```text
Good = 20 + 10 + 25 = 55 minutes.
Bad = 5 minutes.
SLI = 55 / 60 × 100 ≈ 91.67%.
```

Explain why 45/60 is not used: the ten minutes of WARN still count as good in this model.

### 12.2. Part B: Adding Another Group

Suppose A has the history in Part A; group B only ALERTs from minute 33 to 40, and is OK otherwise.

```text
A bad: [30,35)
B bad: [33,40)

Union of bad time:
  [30,40) = 10 minutes.

Overall good:
  50 / 60 × 100 ≈ 83.33%.
```

Do not add 5 + 7 = 12 minutes because two minutes overlap. Do not average A's and B's SLIs instead of combining states.

### 12.3. Part C: Adding a Missing-Data Interval

Suppose data is lost from minute 45 to 50. Write two outcomes:

```text
Configuration 1:
  Show NO DATA.

Configuration 2:
  Show NO DATA and notify.
```

Explain how those five minutes are counted per the On Missing Data table. Then note the limitation: even though Configuration 1 counts them as good, you lack evidence that the telemetry source fully observed the service during those five minutes.

### 12.4. Part D: Observing the Effect of a Correction

Apply a correction from minute 30 to 33 in the single-monitor example of Part A:

```text
Remaining counted total:
  60 - 3 = 57 minutes.

Remaining counted bad:
  5 - 3 = 2 minutes.

Good time:
  55 minutes.

SLI:
  55 / 57 × 100 ≈ 96.49%.
```

Explain why the denominator is 57, not 60. Note clearly that this is a monitor-based example; do not carry over correction calculations from another SLO type.

### 12.5. Evidence of Completing the Exercise

A sufficiently clear exercise result includes:

- The monitor or status table used.
- Window and time unit.
- Applied WARN and NO DATA rules.
- Set of counted groups.
- Combined bad intervals with overlap handled.
- SLI calculation and correction impact if any.
- One limitation of the measurement compared to user experience.

## 13. Common Design and Interpretation Pitfalls

| Symptom | What to Review |
| --- | --- |
| SLO is high yet users still complain | Does the source monitor protect the right journey and scope? |
| SLO does not drop when data disappears | On Missing Data option and telemetry source health |
| Overall is lower than each individual group | All-groups-good rule and non-overlapping error intervals |
| SLO shifts after reducing monitor noise | Threshold, window, or recovery rule changed measurement meaning |
| Muted yet SLO still drops | Muting affects notifications, not quality calculations |
| Correction behaves differently than expected | Did the excluded interval change the denominator? |
| Synthetic pass ratio differs from SLO | Retries, location conditions, and state duration |
| Production SLO dragged down by staging | Monitor query and groups, not just SLO tags |
| Monitor is OK yet SLO remains low | Past bad time still lies within the window |
| Cannot create the desired SLO alert type | Check source monitor type and support matrix |

Before using a monitor-based SLO for reporting, its owner should be able to trace one good interval, one ALERT interval, and one missing-data interval from source to result. Once that link is clear, the SLO becomes verifiable evidence of how long the service met the agreed condition.
