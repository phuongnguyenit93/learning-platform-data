# OK, WARN, ALERT, and NO DATA States

A monitor state reports the outcome of an observation rule within a specific scope. It is not an absolute health label for the entire system. An OK monitor might only be tracking CPU while users face errors in another dependency. A NO DATA monitor might reflect an interrupted collection pipeline even while the application still serves requests.

In Datadog, understanding states accurately helps the on-call engineer decide whether to address load, investigate errors, or restore observability signals. This lesson focuses on OK, WARN, ALERT, and NO DATA along with common transitions in threshold monitors. Some monitor types have additional states or evaluation outcomes; these four names do not represent the complete model of every Datadog product.

After this lesson, you will be able to:

- Explain the four states by query, group, and data policy.
- Distinguish alert thresholds from recovery thresholds.
- Tell apart NO DATA, a value of 0, and a skipped evaluation.
- Read per-group states instead of looking only at an overall summary badge.
- Separate state, notification delivery, muting, and manual Resolve actions.
- Build an appropriate response when data stops arriving or resumes.

All metrics, thresholds, and figures in the examples are hypothetical for learning how to read states; replace them with real data and requirements before applying.

## 1. States Must Be Read Together with Scope and Timestamp

A statement like "Datadog is green" leaves out crucial information. You must clarify:

| Information | Example to clarify |
| --- | --- |
| Which monitor? | Oldest job age in queue |
| Tracking which source? | Gauge sent by the queue collector |
| Which scope? | Prod, export service, `reports` queue |
| Evaluating what? | Average over five minutes |
| Which group's state? | `reports` queue, not all queues |
| Which time? | Current state or event at 09:10 |
| Is data fresh? | Did the latest evaluation have valid data? |

Leaving out these details makes it easy for responders to treat OK as proof everything is healthy, or NO DATA as proof the application crashed.

A brief yet clear note:

```text
Job-age monitor for export-service:
queue reports in prod is WARN.
Evaluated value 140 seconds in the latest window.
Source data continues arriving steadily.
```

This statement lets someone else continue investigating immediately. It also separates business condition from observability pipeline reliability.

## 2. Meaning of the Four States

| State | Practical interpretation | What should not be inferred automatically |
| --- | --- | --- |
| OK | Under the active rules and state, the group is not at the alert tiers | Entire service has zero errors |
| WARN | Configured early-warning or warning-tier condition was reached | Definitely about to turn ALERT |
| ALERT | Alert/critical condition triggered or remains held per state rules | Root cause has been identified |
| NO DATA | Monitor represents a missing-data condition per its policy | Quantity is 0 or application is definitely dead |

States carry meaning within a specific monitor type. In threshold monitors, warning and alert tie to defined thresholds. In other detection methods, conditions may be based on change, baselines, or check outcomes.

Do not design workflows solely around colors. Read the state name, group, query, and evaluated value, because UI views or notification channels may render colors differently.

### 2.1. OK: condition is treated as normal within monitor scope

OK is informative when paired with a valid recent observation. However, state can also be influenced by missing-data policies, skipped evaluations, or manual actions.

For instance, a monitor checking only HTTP error rate does not prove background jobs finish on time. A monitor checking only prod in region A does not represent region B.

When using OK as an incident recovery signal, verify the metric returned to an acceptable level, data is arriving, and user impact has been checked.

### 2.2. WARN: tier requiring clear action

A warning threshold is not mandatory in every monitor. If present, the team must define its corresponding action:

- Watch trends and inspect processing capacity.
- Create remediation work during business hours.
- Investigate before crossing critical limits.
- Notify owners via an appropriate channel.

WARN should not just be a number filled in because the UI has an input box. If every WARN gets ignored, review its meaning and routing.

A condition can jump straight from OK to ALERT when values shift sharply. It does not have to spend time in WARN first.

### 2.3. ALERT: condition requiring response per defined procedure

The alert threshold represents the more severe condition in monitor design. In the API and some configs, this threshold is named `critical`.

ALERT is the starting point for checking impact and causes. It does not by itself confirm whether CPU, database, network, or a deployment is the root cause, even when the notification includes a related chart.

For example, rising job age can stem from too few workers, slow jobs, a slow dependency, or a spike in enqueued work. The same state requires more evidence to pick the right remediation.

### 2.4. NO DATA: lost or insufficient basis to evaluate per policy

NO DATA reflects an issue with observable data or queryability within the monitor's scope. It can happen because:

- A component stopped emitting.
- Data arrived late.
- Metric name or tags changed.
- Query selects the wrong scope.
- Data source had no results in the window.
- A formula failed to produce a valid value.

This list is an investigation guide. Not every cause above always triggers NO DATA for every query type, since empty-result and missing-data handling vary by configuration.

## 3. From Evaluated Value to State

### 3.1. Use the evaluated value, not just the latest raw point

Suppose gauge `lab.export.oldest_job_age` has units of seconds. Illustrative query:

```text
avg(last_5m):max:lab.export.oldest_job_age{env:prod,service:export-service} by {queue} > 180
```

The application or collector must emit the metric under an agreed definition; `max` at the query layer must match how the source represents queues or partitions.

This monitor compares the window average against the 180-second alert threshold. A latest raw source point of 200 seconds is not enough to infer the window average also exceeds 180.

In the state-transition examples below, the numbers listed are **window-evaluated values**, not a single raw sample that just arrived.

### 3.2. Two simple thresholds before hysteresis

Assume the same "greater than" direction:

```text
Warning threshold: 120 seconds
Alert threshold:   180 seconds
```

With valid data, no separate recovery threshold, and no special state settings, the basic reading is:

| Evaluated value | Illustrative classification |
| --- | --- |
| 60 seconds | OK |
| 140 seconds | WARN |
| 210 seconds | ALERT |

Datadog allows configuring alert, warning, and additional recovery thresholds. [Configure Monitors — Thresholds](https://docs.datadoghq.com/monitors/configuration/#thresholds)

Conditions can use `>`, `>=`, `<`, or `<=` depending on monitor type. Do not treat values exactly equal to a threshold as identical across all configs. When checking, record both the operator and the number.

### 3.3. WARN and ALERT must share the same scale

If the metric is in seconds, warning 120 and alert 180 must be read on the matching scale. If a widget auto-formats to 2 minutes or 180,000 ms, that does not change the monitor's threshold to the number shown on that widget.

Similarly, a ratio of 0.02 and 2% are the same level in different representations. Entering threshold `2` for a formula not multiplied by 100 creates a very different condition from `0.02`.

## 4. Recovery Thresholds and Stateful Behavior

### 4.1. Why can a monitor stay ALERT below the alert threshold?

If a value oscillates around a threshold, state can flip continuously. A recovery threshold sets a separate mark to recover, avoiding overly sensitive flapping.

Datadog applies the recovery condition according to comparison direction. For example, if alert uses `>`, recovery uses `<= recovery threshold`; if `>=`, recovery uses `<`. [Recovery Thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/)

Illustrative choice:

```text
Warning:          > 120
Alert:            > 180
Warning recovery:    90
Alert recovery:     150

Unit: seconds
```

These illustrative numbers create two recovery zones. They are not recommendations for every queue.

### 4.2. A state-transition sequence

Assume starting at OK, steady valid data, and no missing-data policy intervening:

| Run | Evaluated value | Prior state | Post state | Explanation |
| --- | --- | --- | --- | --- |
| 1 | 60 | OK | OK | Below warning |
| 2 | 140 | OK | WARN | Exceeded 120 |
| 3 | 210 | WARN | ALERT | Exceeded 180 |
| 4 | 160 | ALERT | ALERT | Has not reached alert recovery 150 |
| 5 | 140 | ALERT | WARN | Passed alert recovery yet still above warning |
| 6 | 100 | WARN | WARN | Has not reached warning recovery 90 |
| 7 | 80 | WARN | OK | Passed warning recovery |

The value 140 can enter WARN from OK or step down to WARN from ALERT. A value of 160 after ALERT should not be read as "no longer > 180 so it is OK," because the recovery threshold applies.

### 4.3. Alert recovery does not always mean returning to OK

`ALERT → WARN` shows severity eased while the warning condition remains active. Notification wording must express this accurately.

A message reading "Incident completely resolved" for `ALERT → WARN` is misleading. Write clearly "Exited alert tier, still in warning" and keep appropriate follow-up investigation.

If the value drops straight below both recovery thresholds, state can return to OK without spending time in a separate WARN interval.

### 4.4. Exact equality matters too

When testing thresholds, include values near and exactly on the boundaries. For example, `alert > 180` differs from `alert >= 180`.

Recovery rules also have their own comparison operators. Read the actual config and use preview to confirm, especially for integer metrics or ratios with few discrete values.

## 5. NO DATA Differs from a Value of 0

### 5.1. Three similar-looking situations

| Situation | Observed evidence | Required interpretation |
| --- | --- | --- |
| Queue reports job age = 0 | New data point exists with value 0 | Queue may be empty, if that is the measurement contract |
| No error logs | Count query finds zero matching error events | Either no errors occurred or the log pipeline has an issue |
| No queue metric | No matching points received | Unknown whether queue is empty or observation source failed |

A system needs a clear contract for whether idle queues send 0, emit nothing, or emit another status signal. Without that contract, the same gap can be interpreted differently by developers and operators.

### 5.2. Missing-data handling is part of configuration

Depending on monitor type and query, the UI offers choices such as evaluate as zero, keep last known status, show NO DATA, show NO DATA and notify, or resolve as OK. Inspect the exact options available on your monitor. [Configure Monitors — No Data](https://docs.datadoghq.com/monitors/configuration/#no-data)

| Selected behavior | What to understand |
| --- | --- |
| Evaluate as zero | Zero is compared against thresholds; zero can still trigger below-threshold conditions |
| Show last known status | Keeping prior state does not mean a fresh measurement confirmed it |
| Show NO DATA | Surfaces missing-data status |
| Show NO DATA and notify | Requires both the state and corresponding notification path |
| Show OK | OK can come from an empty-data policy |

Do not pick `Show OK` just to reduce bad colors in the monitor list. If responders assume OK means fresh healthy data, that policy must be explained clearly.

### 5.3. Counts with zero events need separate reading

For instance, a log monitor counting errors may evaluate empty results as 0 depending on query type and configuration. With "errors > 10," zero does not trigger it. With "success events < 1," zero can be an actionable signal.

Therefore, "no data means the monitor goes NO DATA" is false for some queries. Check query results, count type, and missing-data policy.

An error-log count monitor also cannot by itself prove the log pipeline is healthy when zero errors appear. If a pipeline outage drops all logs, the error query cannot tell that apart from an error-free period.

### 5.4. NO DATA can be operationally severe

Losing data for a critical signal degrades incident detection. It may require early attention even without proof the system is down.

For example, a backup completion metric stopping before its check deadline needs investigation per job schedule and expectation. A CPU metric from a planned-terminated host may not need to wake on-call.

The priority of NO DATA depends on the signal's role and resource lifecycle. Never rank it mechanically below ALERT solely because the state name differs.

## 6. NO DATA, Skipped Evaluations, and Non-Reporting Groups

### 6.1. A skipped evaluation is not a fifth equivalent state

Sparse data, invalid formulas, or unmet data conditions can cause an evaluation to be skipped. When that happens, the prior state can remain: OK stays OK, ALERT stays ALERT. [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

Thus:

```text
Currently showing OK
≠ always had a recent successful evaluation with healthy values
```

To be sure, check whether the most recent evaluation ran and whether the group's data is fresh.

### 6.2. New groups never seen yet

A multi alert monitor needs data groups to evaluate. "No groups found" can appear when no group has ever emitted, or when old groups stopped reporting and were evicted from state after retention expired. That situation differs from query NO DATA under missing-data policy. [Troubleshooting No Data — No Groups Found](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#understanding-no-groups-found-vs-no-data)

For example, you create a monitor for `service:export-service` while the app actually emits `service:exporter`. Waiting for NO DATA is not a good way to verify the monitor sees the service.

Right after creating or changing scope, verify the monitor sees the expected groups.

### 6.3. Non-reporting on status transition graphs

A group that stopped reporting or was not evaluated can be shown as a non-reporting segment. Datadog documentation distinguishes non-reporting from NO DATA. [Status Graphs — Non-reporting](https://docs.datadoghq.com/monitors/status/graphs/#non-reporting)

Do not assume a dashed segment definitely means NO DATA state. Read the legend, group, time range, and group-retention policy.

### 6.4. Causes to check when data is missing

| Cause category | Verification question |
| --- | --- |
| Collection | Are the Agent, collector, or app emitting? |
| Scope | Do tags, metric name, and filters still match? |
| Timing | Is data arriving late or with skewed timestamps? |
| Window | Are there enough points in the evaluated span? |
| Formula | Are numerator and denominator valid at the same time? |
| Lifecycle | Was the resource legitimately terminated or vanished abnormally? |
| Permissions and source | Are you viewing the right site, source, and query scope? |

Do not fix every case by extending wait times. Determine whether you are waiting for late data or data will never arrive because the query is wrong.

## 7. Data Policies Must Tie to Signal Type

### 7.1. Regularly emitted signals

Heartbeats, runtime metrics, or periodic measurements usually carry cadence expectations. When they stop arriving, check:

- Does the component still exist and is it expected to run?
- Is the emitter starting up or in maintenance?
- Did network paths or emission configs change?
- Did other signals from the same source disappear together?

If multiple sources drop simultaneously, check shared collection or integration layers first. If only one metric vanishes after a deployment, inspect metric name, tags, and instrumentation code.

### 7.2. Event-only signals

An error count might emit only when errors happen. Having no new points can be normal under that implementation.

The design must clarify how the system distinguishes:

```text
No errors occurred
vs.
Error signals stopped arriving because the emitter is lost
```

You may need a total traffic metric, heartbeat, or separate pipeline health signal. Do not ask a single error-count query to answer every question.

### 7.3. Late-arriving data sources

Backfilled metrics can show up in history after an evaluation already lacked data. Evaluation delay shifts the window back to wait for data; full window must also suit sparse or backfilled sources. [Adjusting No Data Alerts for Metric Monitors](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/)

Measure actual latency and re-verify behavior. Do not blindly set large delays on every metric, as that slows reaction to new incidents too.

### 7.4. Ephemeral resources

Short-lived pods or workers disappearing can be normal lifecycle behavior. Monitoring per ephemeral identifier easily accumulates non-reporting groups.

Pick tracking units aligned with operational needs: a deployment, queue, service, or a specific worker when genuinely needed. Group lifecycle and retention must be designed alongside NO DATA policy.

## 8. State Is Tracked Per Group

### 8.1. One monitor can hold multiple states simultaneously

Suppose a monitor groups by `queue`:

| Queue | Evaluated value | Data status | Group state |
| --- | --- | --- | --- |
| reports | 210 seconds | Fresh data | ALERT |
| invoices | 140 seconds | Fresh data | WARN |
| exports | 60 seconds | Fresh data | OK |
| archive | No value | Met chosen missing-data condition | NO DATA |

One summary badge cannot replace reading these four groups. When handling `reports`, stay scoped to `reports`; when handling `archive`, investigate lost signal instead of assuming it also has high job age.

State and evaluation results are tracked by Datadog per group. [Troubleshooting Monitor Alerts — Status by Group](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/#how-status-is-tracked)

### 8.2. Distinguish current state from historical events

You may be looking at a 09:00 alert while the group is now OK. On the status UI, colored dots or badges next to a group can indicate current state while the selected point or event belongs to the past.

When handing off, specify:

```text
Event at 09:00: queue reports transitioned WARN → ALERT.
Now at 09:20: queue reports is OK.
```

A screenshot without timestamps easily leads two engineers to debate two different states.

### 8.3. Group by changes the unit of evaluation

A monitor by `region` can catch a bad region masked by a service-wide value. A monitor by `host` can alert per host. Still, more dimensions are not always better.

Pick `group by` based on ownable, actionable units. Adding an unstable tag or one absent from data can make evaluation scope differ from expectations.

One worth checking is dashboards displaying tagless series as `N/A`, whereas metric monitors do not evaluate them like normal valid groups. [Troubleshooting No Data — Tags](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#tags-contain-n-a-values)

### 8.4. Notification groups can differ from query granularity

Do not infer group count solely from message count. A monitor can query many groups while configuring notifications at an aggregated level.

When receiving a consolidated notification, the on-call engineer must open the status page to see which specific groups are WARN, ALERT, or NO DATA. Avoid touching all resources when only one group is affected.

## 9. State, Notification, Mute, and Resolve

### 9.1. A bad state does not guarantee you received a message

An ALERT monitor with no message in the expected channel must be checked along two paths:

1. Are the state and event as expected?
2. Are routing, recipients, message conditionals, and integrations able to deliver?

If the state is right, lowering thresholds will not fix delivery failures. If the state never triggered, checking integrations first will not explain condition logic either.

A test message mainly checks the delivery path and message content. It does not prove the query will produce the right state transitions when real data changes.

### 9.2. Muting does not return the metric to normal

Downtime in Datadog silences alerts/notifications without stopping the monitor from transitioning state. [Downtimes](https://docs.datadoghq.com/monitors/downtimes/)

Hence, a group can still be ALERT during a muted maintenance window. After maintenance, check actual state and data instead of assuming mute ending means errors ended.

Handover notes should separate:

| Item | Example |
| --- | --- |
| Data state | Queue `reports` is ALERT |
| Notification state | Muted during maintenance window |
| Remediation status | Operations team inspecting workers |
| Outcome to confirm | Jobs draining, job age dropping, data arriving steadily |

### 9.3. Manual Resolve is a temporary override

Datadog lets you Resolve to temporarily set state to OK until the next evaluation. If data still satisfies ALERT, the monitor can return to ALERT. Resolving from an event affects the related group; resolving from the header applies across all groups of the monitor. [Status Events — Resolve](https://docs.datadoghq.com/monitors/status/events/#resolve)

Resolve is neither an "acknowledge" button nor a command telling the monitor to ignore the condition. Nor does it fix the application or collection pipeline.

If you Resolve and immediately see ALERT return, first check whether the condition still holds. Do not repeatedly click Resolve just to make the list look clean.

### 9.4. Auto-resolve does not prove data recovery

Some configurations can auto-resolve after data stops arriving for a period. That is an operational decision for suitable signals or lifecycles, not proof of a new measurement below threshold.

When an event closes via auto-resolve, records should state the closure reason. If the team needs proof the service recovered, verify impact signals and fresh data separately.

### 9.5. Reminders are not new incidents

Renotify reminds responders about an ongoing unresolved condition as configured. An ALERT reminder is not itself a recurrence after recovery.

When counting incidents or handing off, distinguish new state transitions, reminder messages, and multiple groups meeting the condition simultaneously.

## 10. Writing Notifications Accurate to State

### 10.1. What should the content communicate?

A useful notification typically states:

- Affected group and scope.
- Current state or state transition.
- Relevant quantity, value, and condition.
- Whether data is fresh or missing.
- The first check the recipient should perform.
- Links to the right-scoped monitor, dashboard, and runbook.

NO DATA should guide toward checking the observability path. ALERT from high job age should guide toward checking processing and impact. The two messages should not be identical save for color.

### 10.2. Use conditional variables per state

Datadog supports blocks like `is_alert`, `is_warning`, `is_no_data`, `is_recovery`, and `is_alert_to_warning`. State blocks should be separated with matching closing tags. [Notification Variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

Example content to adapt in a learning environment:

```text
{{#is_alert}}
ALERT: Job age for queue {{queue.name}} is at an actionable level.
Check backlog, workers, and dependencies within the same timeframe.
{{/is_alert}}

{{#is_warning}}
WARN: Job age for queue {{queue.name}} is rising.
Check processing progress and trend before crossing the alert mark.
{{/is_warning}}

{{#is_no_data}}
NO DATA: No matching data for queue {{queue.name}} per monitor policy.
Check emitter, tags, timestamps, and queue lifecycle.
Cannot yet conclude the queue is empty or operating normally.
{{/is_no_data}}

{{#is_alert_to_warning}}
Exited ALERT tier, yet queue {{queue.name}} remains in WARN.
Continue monitoring and check the warning recovery condition.
{{/is_alert_to_warning}}

{{#is_recovery}}
Monitor recorded a recovery state transition.
Reconcile group state, fresh data, and actual impact.
{{/is_recovery}}
```

This example assumes the query groups by `queue`, so the corresponding group variable can be used. Preview with the exact monitor type and data before applying. Add organization-approved recipients or routing; the snippet above does not configure a specific destination.

### 10.3. Recovering from NO DATA is recovering observability

A signal returning after NO DATA does not always mean the quantity is healthy. Fresh data may already exceed the threshold.

Therefore, data-recovery wording should avoid "Service is back to normal" before checking. You can write "Data resumed; check current group state and value."

Dedicated recovery variables help distinguish transition types. When using conditional content, test every branch so NO DATA or `ALERT → WARN` messages are not dropped.

### 10.4. Putting everything inside ALERT leaves other branches blank

If all message text and recipients sit inside `is_alert`, a WARN or NO DATA event may lack the intended message or destination.

When designing notifications, make a checklist table of branches:

| Transition or event | Expected content | Accountable owner |
| --- | --- | --- |
| OK → WARN | Early warning, check steps | Service owning team |
| WARN or OK → ALERT | Impact and priority response | Appropriate on-call |
| ALERT → WARN | Severity eased, still needs watch | Active responder team |
| WARN or ALERT → OK | Verify recovery | Incident watcher |
| Data → NO DATA | Investigate lost signal | Source and collection owner |
| Data resumes | Confirm visibility and new state | Active responder |

This table is a workflow design. Actual delivery behavior must be tested for the configured monitor type, schedule, and routing.

## 11. Reading the Status Page in Datadog

The monitor status page is the starting point for viewing graphs, events, and alert context. You can filter by group to narrow the investigation. [Monitor Status Page](https://docs.datadoghq.com/monitors/status/)

### 11.1. Start from the group and timestamp

When receiving a message:

1. Open the monitor from the notification.
2. Confirm monitor type and query.
3. Select the triggering group.
4. Pick a window around the event timestamp.
5. Record current state and state at event time.

Do not let another group currently in ALERT mislead you into thinking the notified group has not recovered.

### 11.2. Inspect three data views

| View | Purpose |
| --- | --- |
| Source Data | Inspect data returned by the query |
| Evaluated Data | See values after applying evaluation configuration |
| Transitions | View state changes over time and by group |

For instance, Source may show a spike while Evaluated average stays below alert threshold. In another case, latest Source dropped while Evaluated max still holds the old peak.

UI labels and tab names can differ between current and legacy experiences; look for the corresponding role rather than memorizing button locations.

### 11.3. Review state-transition events

Read related events:

- When did it move from OK to WARN?
- When did it escalate to ALERT?
- Did the query or threshold change nearby?
- Was there a downtime or manual Resolve?
- Did NO DATA begin before or after the impact?
- Which groups changed together?

Deployment markers or config edits are clues to check. Proximity in time alone does not prove causality.

### 11.4. State conclusions at the level evidence allows

Conclusions carry different confidence levels:

```text
Observed:
Queue reports transitioned to ALERT at 09:10.
Evaluated value exceeded 180 seconds.
Workers still emit heartbeats.

Hypothesis:
Processing throughput dropped due to a dependency.

Unverified:
Which dependency and why it slowed down.
```

A monitor state does not replace these final verification steps.

## 12. End-to-End Scenario: Report Queue Both Slows Down and Loses Signal

### 12.1. Hypothetical configuration

The operations team has:

- A job-age monitor per queue.
- Warning `> 120` seconds.
- Alert `> 180` seconds.
- Alert recovery `150` seconds.
- Warning recovery `90` seconds.
- A missing-data policy selected and tested to display and notify NO DATA.
- A separate heartbeat signal from the queue collector.

The numbers below are evaluated values during valid-data runs. Do not infer them directly from a single raw gauge point.

### 12.2. Rising job age phase

| Illustrative time | Observation | State |
| --- | --- | --- |
| 09:00 | Job age 60 seconds | OK |
| 09:05 | Job age 140 seconds | WARN |
| 09:10 | Job age 210 seconds | ALERT |
| 09:15 | Job age 160 seconds | ALERT |

At 09:15, the on-call engineer sees the value below 180 yet still ALERT. This matches alert recovery 150.

The right action is to check processing trend and recovery condition, not Resolve just because it dropped under the alert threshold.

### 12.3. Signal loss phase

After 09:15, both the job-age metric and collector heartbeat stop arriving. Once the config's missing-data conditions are met, the monitor shows NO DATA.

The exact wait duration cannot be inferred from this table; it depends on monitor type, window, delay, and chosen data policy.

The `ALERT → NO DATA` transition is not proof the queue stopped being slow. Two facts are known:

1. Before losing signal, the queue was in an actionable state.
2. Currently there is insufficient data to keep observing under the rules.

The on-call engineer must retain both prior incident context and the collection-pipeline investigation branch.

### 12.4. Prioritizing investigation

Checking an independent source shows the application still receives report export requests. Missing queue data cannot be treated as an empty queue.

The team inspects the collector and finds its connection config changed. That explains lost visibility; it has not fixed why the queue slowed down earlier.

An incident can have two parts:

- Slow report processing.
- Interrupted queue observability path.

Closing the second part does not automatically close the first.

### 12.5. Data returns

The collector resumes sending, and the relevant evaluated value shows job age at 220 seconds. The monitor must be read under current data and state rules; do not conclude OK just because signal came back.

After restoring processing capacity:

```text
Evaluated value drops past the recovery zone.
Data continues arriving steadily.
Job age and backlog fall.
Report export outcomes are confirmed.
```

Only then is there stronger evidence to confirm the service recovered. Data-recovery notifications and impact-recovery notifications must be phrased differently.

## 13. Response Workflows by State

### 13.1. When OK

- If investigating an incident, verify the group has fresh data and conditions truly improved.
- If state changed via Resolve or auto-resolve, note that explicitly.
- Cross-check user-impact signals if confirming recovery.
- Verify scope to ensure you are looking at the right component.

OK is a data point in evaluation, not a reason to ignore failure evidence from another source.

### 13.2. When WARN

- Check trend and impact scope.
- Identify any agreed early action.
- Check whether the alert is isolated to one group or widespread.
- Note if the warning brings no value so owners can refine it later.

Do not treat every WARN with ALERT-level urgency. Nor ignore all WARNs if they were designed to prevent larger impact.

### 13.3. When ALERT

- Confirm group, timestamp, and evaluated value.
- Assess impact and response priority.
- Open related evidence in the exact scope.
- Check changes and dependencies per hypothesis.
- Track both alert and recovery conditions while remediating.

Avoid tweaking thresholds just to clear the state before understanding the condition. If a monitor is misconfigured, document evidence and an explicit change decision.

### 13.4. When NO DATA

- Determine whether the source was expected to emit at that time.
- Check independent sources: heartbeats, requests, logs, or resource inventory.
- Compare current scope and tags against monitor configuration.
- Check emission time, arrival time, and evaluation window.
- Check whether the group was never seen, evicted, or just stopped reporting.
- Restore visibility and then re-assess service health.

Do not insert `default_zero` or switch to `Show OK` just to clear NO DATA without a clear data rationale.

## 14. Common Interpretation Mistakes

| Misinterpretation | Why it is prone to error | How to check |
| --- | --- | --- |
| OK means every function is healthy | A monitor has only one scope and condition | Read query, group, and impact signals |
| WARN must always precede ALERT | Values can jump straight across thresholds | Check evaluated value and timeline |
| Below alert threshold means OK | Recovery threshold and warning may remain | Read all thresholds |
| ALERT points to root cause | It only shows a condition was met | Check traces, logs, and dependencies |
| NO DATA equals 0 | Having no observation differs from measuring 0 | Confirm source contract |
| Zero error logs proves pipeline is healthy | Same query sees nothing when pipeline drops | Use auxiliary observability signals |
| Current OK proves all runs evaluated fine | State can be preserved when skipped | Inspect evaluation runs and fresh data |
| No groups found is normal NO DATA | Monitor may have never seen expected groups | Check onboarding, tags, and group lifecycle |
| One group OK means monitor has no issues | Other groups may stay WARN, ALERT, or NO DATA | Check the group list |
| Mute makes monitor OK | Mute affects notifications | Check data state separately |
| Resolve means recovery is verified | May only reset state until next evaluation | Check if condition still holds |
| NO DATA ending means incident ended | Returning data may be unhealthy | Read new value and state |
| Reminder message is a new incident | May be renotify of the same state | Inspect state transitions and events |

## 15. Practice Exercises

### Part A: Reading a sequence with recovery thresholds

Configuration:

```text
Warning > 100
Alert > 160
Warning recovery = 80
Alert recovery = 130
```

Starting at OK with steady valid data and no other special policy. Determine the state after each value:

```text
50 → 120 → 180 → 145 → 120 → 90 → 70
```

Reference result:

```text
OK → WARN → ALERT → ALERT → WARN → WARN → OK
```

Explain why 145 stays ALERT and 90 stays WARN. Give one value that can transition ALERT straight to OK in this configuration.

### Part B: Missing data in three different ways

A queue currently has 20 jobs. Write how to distinguish:

1. Source sends `queue_depth = 0` after finishing processing.
2. Source stops sending points.
3. Query stops matching because the `queue` tag changed.

For each case, state what evidence to inspect and which states can appear depending on policy. Do not assign one fixed state without knowing query type and missing-data config.

### Part C: Multiple groups

A monitor has:

```text
queue-a: OK, fresh data
queue-b: ALERT, fresh data
queue-c: NO DATA per policy
```

Write three handover sentences, each stating clearly the status and next action for one queue. Avoid "monitor is broken" or "all queues are failing" when data does not support those claims.

### Part D: Checking branch-specific notifications

In a learning environment, prepare message content for:

- OK → WARN.
- WARN → ALERT.
- ALERT → WARN.
- WARN → OK.
- NO DATA.
- Data resuming after NO DATA.

Check opening/closing pairs of conditional variables and recipients for each branch. Do not use one generic recovery sentence claiming the service is healthy across every transition.

### Part E: Testing a controlled data lifecycle

With a test metric in a sandbox:

1. Send normal values and confirm the query sees the group.
2. Create a warning condition within safe bounds.
3. Create an alert condition.
4. Bring values into the zone short of recovery and observe.
5. Bring values below recovery.
6. Stop the test signal as planned and observe missing-data policy.
7. Restore the signal and check new values and state.

Only use notification destinations permitted in the learning environment. Do not disrupt production sources to test NO DATA.

The deliverable is a table containing timestamp, evaluated value, data present/absent, prior state, post state, and observed notification.

## 16. Self-Check Questions

1. What does a monitor's OK prove within its scope?
2. When can a group transition directly from OK to ALERT?
3. Why can a value below the alert threshold still keep ALERT?
4. How does `ALERT → WARN` differ operationally from `ALERT → OK`?
5. How does a value of 0 differ from having no data?
6. Why must an error-count monitor be read differently from a heartbeat metric?
7. How does a skipped evaluation affect prior state?
8. How does `No groups found` differ from `NO DATA`?
9. Why must you check per-group state and specific timestamps?
10. Which parts do Mute and Resolve affect?
11. When data returns after NO DATA, what must be verified before saying the service recovered?
12. What content should a NO DATA notification include to assist the on-call engineer?

You understand the four states properly when you can explain them via scope, evaluated values, transition history, and data status. Reading them this way focuses your response on the real issue: degraded operational conditions, lost visibility, or state policies needing adjustment.
