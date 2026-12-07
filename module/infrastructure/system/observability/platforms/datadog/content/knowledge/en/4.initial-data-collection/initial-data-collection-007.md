# Creating a Test Dashboard and Monitor for the Data Flow

A telemetry pipeline is only truly useful when operators can see the signals and know when attention is needed. Dashboards support observation and investigation; monitors evaluate conditions over time to produce alert states. These two components complement each other but have separate configurations and verification criteria.

This lesson uses a working JSON log pipeline to create a small dashboard and a test log monitor. The goal is to prove data travels from the application to visual observation and alert states, using a clearly scoped synthetic event.

## 1. Objectives and Input Prerequisites

After this lesson, you need evidence that:

1. The dashboard displays the test data accurately.
2. You can open an event to inspect its content and attributes.
3. The monitor uses the right query, count calculation, and evaluation window.
4. The test event causes the alert condition to transition as expected.
5. When the condition no longer holds, the monitor recovers as configured.
6. The notification path is verified separately if within exercise scope.

Preparation:

- A practice organization and permissions to create the corresponding resources.
- An application or test source emitting JSON logs.
- Logs carrying service, environment, and an attribute marking the test run.
- Data suitable for sources a log monitor can evaluate.
- A person or team responsible for the test dashboard and monitor.

Log monitors evaluate indexed logs within supported scopes; not every log storage location viewable in Explorer can be used for monitors. [Log Monitor](https://docs.datadoghq.com/monitors/types/log/)

## 2. Designing a Reproducible Test

Choose a unique test run identifier, for example:

```text
flowtest-20261129-a
```

In this lesson, this value is stored in the lab_run attribute. Choose a new code for each test run and substitute it consistently across the emitter, dashboard, and monitor.

Illustrative scope:

| Attribute | Value |
|---|---|
| service | learning-api |
| env | staging |
| lab_run | flowtest-20261129-a |
| event_type | observability_probe |
| synthetic | true |

Query for the entire test run:

```text
service:learning-api env:staging @lab_run:flowtest-20261129-a
```

Query for error events:

```text
service:learning-api env:staging @lab_run:flowtest-20261129-a status:error
```

Use the @lab_run attribute to isolate synthetic data. Service and status are reserved attributes, while custom attributes use the @ prefix. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/)

Do not use a query containing only status:error across the entire organization to test a small pipeline. When scope is too broad, another real error can make the test produce misleading results.

## 3. Dashboards and Monitors Answer Two Different Questions

| Component | Question | Output |
|---|---|---|
| Dashboard | How is data behaving within the viewed scope? | Charts, numbers, event lists |
| Monitor | Does the configured condition currently hold within the evaluation window? | States and state transition events |
| Notification | Did the assigned person or system receive the information? | Send and delivery evidence along the configured route |

A good-looking dashboard does not prove a monitor exists. A monitor transitioning to ALERT does not automatically prove the on-call responder received a notification.

Similarly, a notification test feature can verify formatting and the delivery route, but does not automatically prove real log flow triggered the monitor condition.

## 4. Creating a Small Dashboard

From the dashboards list, create a new dashboard, name it, and pick a suitable layout. Datadog supports dashboards containing multiple widget types to analyze data. [Dashboards](https://docs.datadoghq.com/dashboards/)

Illustrative name:

```text
LAB - Learning API - Log Flow Verification
```

Add a description:

```text
Purpose: verify JSON log flow of learning-api in staging.
Data: synthetic, filtered by test run lab_run.
Owner: assigned practice group.
Cleanup: delete or hand over resources after the exercise.
```

The name and description should help others recognize this is a test resource. Do not give it a name resembling a production dashboard without context.

### 4.1. Log Count Over Time Widget

Add a Timeseries widget:

1. Select Log Events or the corresponding logs source.
2. Use the query for the entire test run.
3. Choose log count.
4. Display as bars or lines as appropriate.
5. Name it "Test logs over time".
6. Use the dashboard-level timeframe if appropriate.

Timeseries can display metrics, log events, or indexed spans over time. [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/)

The goal is seeing when events occurred, not creating a flat line by filling in data the source never emitted.

### 4.2. Log List Widget

Add a List widget and select the Logs source:

- Use the same lab_run query.
- Choose useful columns such as time, service, status, and message when available.
- Sort to easily spot new events.
- Name it "Test run events".

The List widget supports the Logs source and lets you restrict the list via query; source choices depend on organization products. [List Widget](https://docs.datadoghq.com/dashboards/widgets/list/)

The list helps verify content instead of looking only at a total count. Open an event to confirm the run code, event type, and status.

### 4.3. Infrastructure Context Widget If Metrics Already Exist

If host system metrics are already verified, you can add a CPU chart filtered to the exact host:

```text
avg:system.cpu.user{host:learning-lab-01}
```

Replace the hostname with the real value. This widget provides context; a test log event does not have to cause a noticeable CPU spike.

Do not use CPU changes as a criterion to prove a log monitor works.

### 4.4. Saving and Reviewing

Open the dashboard in view mode and verify:

- Queries have not lost the environment condition.
- Widgets use the exact lab_run.
- Timeframe encompasses the test run.
- No widget has an unintended separate timeframe.
- Users with appropriate permissions can reopen the resource.

Dashboard filters aid analysis; they are not themselves a data access-control isolation mechanism.

## 5. Designing the Test Monitor Before Creating It

This lesson uses a simple rule:

> Alert if there is at least one error log from the exact test run in the last 5 minutes.

Mathematical model:

```text
C(t) = number of matching logs in the 5-minute window up to evaluation time t

ALERT when C(t) > 0
OK when C(t) = 0, according to the chosen missing-data policy
```

This is a threshold for verifying the pipeline. It is not a recommended production threshold for all application errors.

Design blueprint:

| Option | Practice Value |
|---|---|
| Monitor type | Logs |
| Query | Error logs for the selected service, staging, and lab_run |
| Measure | Count of log events |
| Window | Last 5 minutes |
| Condition | Above 0 |
| Alert grouping | Single overall scope for the test run, not grouped by request |
| Missing data | Evaluate consistently with counting and test goals |
| Name | LAB prefix and source description |
| Owner | Assigned group |
| Notification | Only authorized test route if verification is needed |

Do not select an attribute like request_id in the measure field if the goal is counting events. Selecting an attribute can switch the calculation to counting unique values or another aggregation form.

## 6. Creating the Log Monitor

Open the new monitor flow and choose Logs. Use the prepared error query, choose count, window, and threshold accordingly.

With a count query, the default log monitor configuration evaluates non-matching data as 0; you can select a NO DATA display policy if your goal differs. Confirm the option in use rather than inferring from status colors. [Log Monitor](https://docs.datadoghq.com/monitors/types/log/)

### 6.1. Reading the Preview Before Saving

Preview helps check source data and how the condition is evaluated. Source Data and Evaluated Data views serve to distinguish data from evaluation state. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/)

Before saving, answer:

1. Does the query match the exact service, environment, and lab_run?
2. Is the calculation the count of logs, not the average of a field?
3. Is the window exactly 5 minutes?
4. Is the condition greater than 0?
5. Is the missing-data policy appropriate?
6. Is there any unintended grouping or evaluation delay?
7. Do notification rules add any automatic recipients?

If events for the new test code have not been emitted yet, seeing no matching logs in preview is expected. That differs from a syntactically invalid query.

### 6.2. Actionable Naming and Description

Illustrative name:

```text
LAB - learning-api staging - Test logs above 0
```

Description:

```text
Purpose: verify synthetic log flow for run flowtest-20261129-a.

On alert:
1. Open the corresponding LAB dashboard.
2. Check logs with the same lab_run and synthetic=true.
3. Cross-check emission time and evaluation time.
4. Record test results; do not treat as a real business incident.

Owner: assigned practice group.
```

A monitor message should have a clear title and enough content for recipients to know what to check. Delivery to users or integrations is configured via corresponding notification mechanisms. [Notifications](https://docs.datadoghq.com/monitors/notify/)

Do not copy a production handle into a test monitor. If the exercise only verifies state transitions, note clearly that notifications are not yet part of completion criteria.

## 7. Emitting the Test Event After the Monitor Is Ready

Ensure the file source is already collected by the Agent with service and environment tags as designed. Then emit a new event.

Example on Linux, run under an account with write permission to the prepared file:

```bash
printf '%s\n' '{"status":"error","message":"Verifying monitor with simulated error","event_type":"observability_probe","lab_run":"flowtest-20261129-a","synthetic":true}' >> /var/log/learning-platform/application.json.log
```

Substitute the run code and path for your environment. The JSON line has no separate timestamp in this example; know the time-processing pipeline your organization uses.

The command appends an event to the file; it does not cause a real application outage. The error level serves the test rule described.

After emitting, record the timestamp and verify the new line exists at the source. If the application has not written to the file yet, there is no evidence to evaluate downstream stages of the pipeline.

## 8. Verifying Dashboard and Monitor Step by Step

### 8.1. Dashboard

Select a timeframe surrounding when the event was emitted:

1. The count widget has data in the expected interval.
2. The List widget shows the exact event.
3. Open the event to verify lab_run, status, and message.
4. Record the number emitted and the number found.

If the dashboard shows no results, open the same query in Logs Explorer to distinguish widget configuration from the collection pipeline.

### 8.2. Monitor

Open monitor details and check evaluation history:

- Is there matching data in the source the monitor evaluates?
- Did the count value exceed the threshold?
- Did the state transition according to the condition?
- Are there any delay options or evaluation schedules to account for?

Do not expect the monitor to react the instant you press Enter. Data needs to be ingested and the monitor evaluates on its own cadence.

Also do not use the number of times you refresh the dashboard as a measure of how many times the monitor has evaluated.

### 8.3. Notifications If Within Scope

Check both recipient configuration and evidence at the assigned destination.

If the monitor entered ALERT but no expected notification arrived, inspect notification routing, routing policies, mute or downtime state, and related configurations.

This is a failure on a different criterion than the monitor evaluating data. Record accurately what succeeded and what did not.

## 9. Verifying Recovery

After the test event, stop emitting error logs with the same lab_run. Once those events age out of the evaluation window, the count can return to 0 and the monitor returns to OK as configured.

Confirm:

1. No other source continues emitting the same code.
2. The evaluation window has moved past the test data.
3. The missing-data policy behaves as intended.
4. No delay or evaluation option shifts the expected mark.
5. History shows the corresponding recovery state.
6. Recovery notifications are received if configured and part of the test.

Do not force the state back to OK via manual resolution and then report that the condition recovered naturally. This step's criterion is that the monitor re-evaluates data as designed.

### 9.1. Why Does the Dashboard Still Show Errors While the Monitor Is OK?

The dashboard might be viewing one hour of history while the monitor counts only the last five minutes. Old events remain on the dashboard but have aged out of the evaluation window.

There is no contradiction when the two timeframes differ.

### 9.2. Why Is the Dashboard Low While the Monitor Is Still ALERT?

A widget may display smaller intervals while the monitor sums events across the entire window. The two may also differ in filters, storage sources, or evaluation options.

Compare queries and scopes before changing thresholds.

## 10. Test Result Matrix

| Step | Passing Evidence |
|---|---|
| Emitter | New event exists with exact lab_run |
| Collection | Agent recognizes source with no blocking errors |
| Search | Explorer locates exact event |
| Dashboard | Count and List both reflect the test run |
| Monitor | Query and count evaluated properly |
| Trigger | ALERT state caused by test event |
| Recovery | OK state after condition no longer holds |
| Notification | Send and delivery evidence if within scope |
| Cleanup | Resources cleaned up or clearly handed over |

Do not collapse rows into a vague comment like "alerts worked". The matrix shows which part of the flow has actually been proven.

## 11. Diagnosing Common Discrepancies

| Symptom | What to Check |
|---|---|
| Explorer has logs, dashboard does not | Widget query, timeframe, storage source, and permissions |
| Dashboard has logs, monitor does not count | Data scope supported by monitor, index, query, and window |
| Count is 1 but no ALERT | Operator, threshold, options, and evaluation schedule |
| ALERT appeared before the test | lab_run already had old data or query is too broad |
| One log triggers multiple alerts | Grouping, multiple monitors, or duplicate collection sources |
| Monitor ALERTs with no notification | Routing, recipients, mute, downtime, and integrations |
| Does not recover as expected | Matching logs still arriving, different window, or missing-data policy |
| Someone else opens dashboard and sees something different | Permissions, organization, timeframe, or template variables |
| Still causes noise after test | Resource not closed out or source still emitting |

When investigating, preserve the configuration and timestamps before making edits. Changing both the query and threshold at the same time makes identifying the cause harder.

## 12. Limitations of a Test Monitor

The monitor in this lesson only proves that a synthetic set of logs can cause a condition to transition.

It does not prove:

- All real service errors are logged.
- The log source cannot be interrupted.
- The threshold is appropriate for production.
- The on-call team has sufficient runbooks to handle real incidents.
- Error levels across all applications are standardized.
- The rule can detect a complete loss of telemetry.

In particular, an error count of 0 could mean there are no errors, or that the source is no longer sending logs. If you need to detect signal loss, design a mechanism suited for a continuous source or heartbeat instead of inferring it from this error monitor.

## 13. Managing Resources After the Test

Record a clear decision:

- Keep the dashboard as a practice asset with an owner.
- Convert the monitor into an ongoing resource with reviewed scope.
- Or delete the test resources according to the assigned procedure.

If keeping them, update the name, description, lab_run, and notification path so others are not misled. If you only mute a monitor while keeping it, record clearly that this is a temporary state and not the end of its lifecycle.

Do not turn a test monitor into production merely by removing the LAB prefix. Review the objective, data coverage, threshold, window, missing data, recipients, and operational actions.

Creating dashboards and monitors does not install Agents or add data sources on its own. Their quality still depends on a verified collection pipeline.

## 14. Complete Exercise

1. Choose a new lab_run and record the scope.
2. Verify test logs come from a source suitable for the monitor.
3. Create a dashboard with a Timeseries count and a List of logs.
4. Create a log monitor counting errors of the exact test run.
5. Check preview and notification configuration.
6. Emit a new synthetic event.
7. Verify data on the dashboard and the ALERT state.
8. Stop emitting and verify recovery according to the window.
9. Verify notifications if assigned.
10. Clean up or hand over resources.

The report should record the query, lab_run, emission time, observation time, state transitions, resource links, and limitations. Do not include credentials.

## 15. Knowledge Self-Check

1. What three distinct success criteria do dashboards, monitors, and notifications have?
2. Why is a unique test run identifier needed?
3. How does counting logs differ from counting unique values of an attribute?
4. What phenomenon can differing dashboard and monitor windows create?
5. Why is a log visible in Explorer not guaranteed to be in the source evaluated by a monitor?
6. Does a test-notification button prove the monitor condition was triggered by real data?
7. Why does forcing an OK state not replace recovery verification?
8. Is an error count of 0 sufficient to confirm the log source is healthy?
9. Which items need review before promoting a test monitor to production?
10. After the test, why is a decision about resource lifecycle needed?

A complete test connects the emitter, displayed data, evaluation condition, and notification action. When you have separate evidence for each part, dashboards and monitors become verifiable operational tools rather than merely saved configurations.
