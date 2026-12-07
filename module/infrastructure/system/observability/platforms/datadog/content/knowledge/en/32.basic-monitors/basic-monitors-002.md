# Choosing Metric, Service Check, Logs, or APM Monitors

A useful alert starts from an operational question: what needs to be detected, what data reflects it, and what will the recipient do when the alert appears? If you pick a monitor type simply because a particular screen happens to be open, you can end up creating an alert that is syntactically valid yet measures the wrong problem.

For example, the number of error-level log lines does not automatically equal the number of failed requests. A check reporting a successful connection does not guarantee the entire payment flow works either. This lesson helps you choose among four common options in Datadog—metric, service check, logs, and APM—while recognizing when a data source is not yet sufficient for a reliable alert.

The service names, metric names, check names, and numeric thresholds in the examples are all hypothetical for learning purposes. They are not default configurations or recommended thresholds for every system.

## 1. Distinguish the Measured Subject Before Choosing a Monitor

A monitor pulls data within the selected scope, evaluates a condition, and generates an alert state as configured. The monitor type determines which source you query and how you interpret the result. Within the scope of this lesson:

| Monitor type | Primary evaluated subject | Appropriate question |
|---|---|---|
| Metric | Time series of numeric values | How long is the queue getting? |
| Service check | Status reported by a check | Are connection checks failing consecutively? |
| Logs | Logs matching the query within the monitor-supported dataset | How many times has a failed business event occurred? |
| APM Metrics | Request, error, and latency metrics from APM | Does the service have a high error rate or latency? |
| APM Trace Analytics | Set of spans matching conditions and eligible for evaluation | Are spans with specific attributes appearing abnormally? |

The last two rows are two approaches within APM monitors, not interchangeable names for the same dataset. Datadog's monitor list also includes other types; the four groups here do not cover every observability need. [Datadog Monitor Types](https://docs.datadoghq.com/monitors/types/)

You can write an alert requirement using a structured sentence:

```text
When [quantity or status] of [subject] within [scope]
violates [condition] over [window or check count],
[owner person or team] needs to [initial action].
```

Example:

```text
When the production payment queue depth averages over 500 tasks
over 5 minutes, the payment processing team checks consumer rate,
processing latency, and dependency errors.
```

This sentence suggests a metric monitor because the subject to evaluate is a continuous quantity. If the requirement changes to "three consecutive checks fail to connect," a more appropriate source is the status of an existing service check. If the requirement is "a `capture_failed` event occurs," you must first find a source that records that event clearly.

## 2. A Workflow for Choosing a Monitor Type

Use the workflow below as a reasoning guide, not as a mandatory priority order. A single system may use multiple monitors for different questions.

```mermaid
flowchart TD
    A[Write what needs to be detected] --> B{What is the direct data?}
    B -->|Numeric values over time| C[Metric monitor]
    B -->|Status from a check| D[Service check monitor]
    B -->|Events in logs| E[Logs monitor]
    B -->|Request behavior in APM| F{What needs to be measured?}
    F -->|Traffic, errors, latency| G[APM Metrics]
    F -->|Spans with specific attributes| H[Trace Analytics]
    C --> I[Check scope and coverage]
    D --> I
    E --> I
    G --> I
    H --> I
    I --> J{Is the source reliable enough?}
    J -->|Yes| K[Choose grouping, window, and condition]
    J -->|Not yet| L[Fix or add data collection]
```

Before configuring, establish four points:

1. **Unit of observation:** a queue value, a check run, a log, a request, or a span?
2. **Scope:** which environment, service, queue, host, region, or resource?
3. **Coverage:** does the source see every target that needs protection, or only a subset?
4. **Action:** what decision does this alert help the on-call engineer make?

Without knowing the unit of observation, it is very easy to set the wrong threshold. "More than 20 errors" could mean 20 stack-trace lines from a single request, 20 failed requests, or 20 failed connections. Those three cases may require three different measurements and three different actions.

## 3. Choose a Metric Monitor When Evaluating a Numeric Quantity

Metric monitors fit numeric series such as pending work volume, resource utilization, processed counts, rates, or calculations over metrics. For threshold alerts, the query is aggregated over the evaluation window and compared against the configured threshold. [Metric monitor](https://docs.datadoghq.com/monitors/types/metric/)

Questions that commonly lead to this choice:

- Is a queue accumulating work faster than it can be processed?
- Does a storage volume have utilization high enough to require intervention?
- Has the count of successfully processed tasks dropped below the required level?
- Has a measured value of a dependency exceeded an operational limit?

### 3.1. Queue depth example

Suppose the application emits a gauge `learning.checkout.queue_depth` whose unit is task count, with tags `env` and `queue`. Each queue has one authoritative measurement source; this metric name is invented for the example and will not automatically appear in an account.

Illustrative query:

```text
avg(last_5m):max:learning.checkout.queue_depth{env:prod} by {queue} > 500
```

How to read it:

- Take only series with `env:prod`.
- Keep results separate by the `queue` tag value.
- `max:` combines series for the same queue at each timestamp.
- `avg(last_5m)` is the time aggregation over 5 minutes.
- Compare the result against 500 tasks.

If only one accurate measurement source emits data per queue, `max` aggregation avoids summing duplicate copies of the same measurement. However, it does not automatically fix bad data. If two collectors report two different values because they read two different sets of work, you must determine whether they are measuring the same queue or two separate partitions before choosing an aggregator.

Simplified example with five evenly spaced values:

```text
200, 300, 900, 300, 300
Average = 400
Maximum = 900
```

With a threshold of 500, the average condition and maximum condition produce different outcomes. This is an illustrative calculation; the actual number of points depends on emission frequency, rollup, and query configuration. Do not describe `avg(last_5m)` as "every point exceeded the threshold for 5 minutes."

### 3.2. Verify meaning before choosing a threshold

Whether a depth of 500 is severe depends on consumer throughput and processing deadlines. For a system handling thousands of tasks per second, 500 may be normal. For tasks that wait several minutes, a smaller number can still cause impact.

Therefore, record why the metric was chosen:

```text
Goal: detect a backlog likely to prolong order completion time.
Metric: queue depth gauge, unit tasks.
Scope: production, per queue with stable names.
Why not log count: one task can produce many logs; logs are not
an authoritative source for how many tasks sit in the queue.
Additional investigation signals: oldest task age, consumer rate, processing errors.
```

Metric monitors can evaluate metrics from infrastructure, integrations, applications, or sources converted into metrics. Do not categorize solely by names like "CPU" or "application"; what decides is whether the data you are querying is a metric and whether the calculation fits the goal.

## 4. Choose a Service Check Monitor When Evaluating Check Status

A service check represents the outcome of a test or probe. Checks can be provided by an integration or submitted custom; a check must already be reporting data before a monitor can track it. [Service checks](https://docs.datadoghq.com/extend/service_checks/)

Distinguish three things:

- **Check execution:** a component attempts a connection or tests a condition and submits the result.
- **Service check data:** the status along with tags and related metadata sent to Datadog.
- **Monitor:** evaluates the sequence of statuses or failure ratio across check groups as configured.

Creating a monitor does not automatically install a business-logic probe into your application. If no check data exists yet, you must design and deploy the appropriate collection first.

### 4.1. Dependency check example

Suppose the lab environment has a custom check `learning.checkout.dependency` verifying that the application can connect to a dependency. The check sends statuses such as `OK`, `WARN`, `CRITICAL`, or `UNKNOWN`, along with tags identifying the source and target being checked.

An illustrative requirement:

```text
Scope: env=prod, service=checkout-api.
Check subject: clearly distinguish check source and dependency.
Alert: after 3 consecutive CRITICAL statuses for the same check group.
Recovery: after 2 consecutive OK statuses for the same check group.
UNKNOWN: decide notification handling separately; do not interpret as OK.
```

Datadog Check Alert can use consecutive `CRITICAL` counts and consecutive `OK` counts; Cluster Alert evaluates the percentage of checks in a given status across a group. Which approach you pick depends on whether you need to react per individual target or to degradation across the entire set of checks. [Service Check Monitor](https://docs.datadoghq.com/monitors/types/service_check/)

### 4.2. Check count is not a metric window length

If a check runs regularly every 30 seconds, three consecutive failures relate to that check cadence; you should not call this configuration "continuous failure for three minutes." Detection timing also depends on the first run after the error starts, check completion time, data submission, and monitor evaluation.

You must also keep check groups separated properly. If you mix results from multiple hosts, host A's `OK` status may not answer whether host B has recovered. In the dependency example, distinguish the observation source and the checked target—such as `host` together with a `dependency` tag—if the actual data carries those tags.

A failing connection check tells you the probe failed from the configured vantage point. The cause could be the dependency, network, DNS, credentials, or the check runner itself. The alert does not automatically pinpoint the failing component.

An `OK` check likewise confirms only the condition that the check tested. If the probe merely opens a TCP connection, it has not verified data writes, login flows, or checkout. To test flows from the outside, you may need an appropriate active testing type instead of stretching the meaning of a simple service check.

Finally, sending no further statuses and sending `UNKNOWN` are two different situations. Missing-data handling design must account for the possibility that the check runner stopped working. Not receiving `CRITICAL` is not enough to conclude the target is healthy.

## 5. Choose a Logs Monitor When the Target Event Is Explicitly Logged

Logs monitors fit when the application or system already logs events with fields clear enough to search and count: a failed transaction type, a specific error code, or the count of distinct objects appearing in logs. Beyond counting logs, Datadog also supports evaluating distinct attribute values or aggregations over numeric fields. [Log Monitor](https://docs.datadoghq.com/monitors/types/log/)

### 5.1. Business failure event example

Suppose a structured event looks like this:

```json
{
  "service": "checkout-api",
  "env": "prod",
  "status": "error",
  "event": {
    "name": "payment_capture_failed"
  },
  "payment": {
    "provider": "provider-a"
  },
  "message": "Capture attempt failed"
}
```

This is an illustrative schema. Verify that your actual parser and pipeline preserve these fields with the right names and types. A JSON string sitting inside `message` may not automatically become queryable attributes as expected.

Illustrative search query, assuming tags and attributes are parsed properly:

```text
env:prod service:checkout-api @event.name:payment_capture_failed
```

A requirement might be:

```text
Count logs matching the query over 5 minutes.
Group by payment.provider if that field exists and has a bounded cardinality.
Alert when log count exceeds 10 in a group.
Recipients inspect provider errors, affected requests, and retry behavior.
```

This condition measures **event log count**, not necessarily the count of final failed transactions. If a transaction retries three times and logs on each attempt, the same transaction can contribute three log records. If you need distinct transactions, you need a suitable ID and corresponding count method; if you need final outcomes, use an event representing the final outcome rather than per-attempt events.

Do not use `status:error` alone to infer business meaning. Some errors are handled and retried successfully; some business failures may be logged at another level. Choosing an event field or outcome code agreed upon with the application makes the requirement clearer.

### 5.2. Verify the data actually evaluated by the monitor

According to current documentation, logs monitors only evaluate indexed logs in the Standard Tier; Flex Tier is not supported. Thus, seeing a log in one search mode is not enough to confirm the monitor can use the same dataset. [Log Monitor Data Source](https://docs.datadoghq.com/monitors/types/log/#define-the-search-query)

For logs critical to alerting, you need to know:

- Are logs dropped at the application, Agent, pipeline, or pre-ingest filters?
- Do logs land in an index and tier supported by monitors?
- Do exclusion filters or sampling alter the retained count?
- Could indexing quotas stop further ingestion during an incident?
- Do filtering and grouping fields exist consistently?

Exclusion filters and index quotas can prevent logs from being indexed even while they appear on other processing paths. Therefore, indexed log count thresholds must be evaluated alongside retention policies. [Indexes and exclusion filters](https://docs.datadoghq.com/logs/log_configuration/indexes/)

For example, when changing policy from retaining all event logs to retaining only a fraction, the same count threshold no longer carries the same meaning. Do not automatically multiply observed log counts by the inverse of the sampling rate to treat it as the true count without proving the sampling mechanism, stability, and scope of the estimate.

### 5.3. When to turn a log signal into a metric

If the requirement is to track a long-term aggregated indicator without needing to query record contents at evaluation time, consider generating a metric from logs and using a metric monitor. Datadog can generate log-based metrics from the ingest stream; these metrics are billed as custom metrics. [Generate metrics from ingested logs](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/)

For instance, create a metric counting `payment_capture_failed` events with bounded dimensions such as `env` and `payment.provider`. Then keep an appropriate log subset for detailed investigation when the metric alerts.

This is a data design change, not just renaming a monitor. Verify that the new metric has real data points, carries the needed tags, and does not double count. Never use request ID, session ID, or unbounded continuous values as metric dimensions just for notifications; the number of tag combinations can explode.

A metric generated from logs cannot recover events that were never sent to the metric-generation point. If the application failed to log the event or an upstream collector dropped it, switching monitor types will not fix that gap.

## 6. Choose an APM Monitor When the Question Ties to Request or Span Behavior

APM monitors have two approaches to distinguish: APM Metrics for traffic, errors, and latency; Trace Analytics for querying indexed spans eligible for evaluation. [APM Monitor](https://docs.datadoghq.com/monitors/types/apm/)

### 6.1. APM Metrics for service or resource health

A typical requirement:

```text
Service: checkout-api
Environment: prod
Resource: checkout operation with a stable name in APM
Quantity: Error rate
Illustrative condition: greater than 5% over a 5-minute window
Purpose: detect degraded request success within that scope
```

Another requirement might evaluate p99 latency. Choose the percentile based on what you need to protect and verify the displayed unit, rather than using average latency to draw conclusions about the slowest requests. All numbers here are examples; real thresholds must match workload characteristics and operational goals.

Before using APM Metrics, verify:

1. Correct environment, service, operation, and resource to monitor.
2. Whether instrumentation covers the request group needing protection.
3. Whether APM error status has the same meaning as the errors to detect.
4. Whether traffic is high enough for the quantity or ratio to be meaningfully interpreted.
5. Whether the system has critical uninstrumented endpoints or flows.

For example, the application returns a successful HTTP status, yet the payload contains a business rejection code. Depending on instrumentation and error-tagging conventions, that event may not become an APM error. In that case, an APM error-rate monitor will not measure "payment rejected" accurately. Pick a suitable business signal or standardize error recording first.

At low traffic, one error out of two requests equals 50%; one error out of two thousand requests is 0.05%. Both have a single error, yet their impact and rate confidence differ. Examine both request volume and rate, then set policy based on flow criticality; do not mechanically apply a single percentage threshold.

### 6.2. Do not equate trace metrics with viewable traces

Datadog documentation distinguishes trace metrics from traces retained for search. Under standard Datadog mechanisms, ingestion sampling does not cause trace metrics to reflect only retained traces. However, sampling prior to the metrics calculation point—such as in an OpenTelemetry SDK—can base metrics on already-sampled data. [Trace Metrics and sampling](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

Therefore, do not count traces visible in Explorer and assume that is the exact same set as request metrics. Nor should you claim every APM monitor always covers every request across the entire system simply because docs state trace metrics can be computed before ingestion sampling. Instrumentation scope and data paths still must be verified.

Arbitrary tags on spans also do not automatically exist on trace metrics. If you need to filter by a custom attribute like `payment.provider`, verify whether it is available in the metrics source or only on spans before choosing a monitor approach. [Trace metrics tags](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

### 6.3. Trace Analytics for conditions on specific spans

Suppose you need to detect provider-call spans carrying `payment.provider=provider-a` and a specific error code. That data can fit Trace Analytics if properly instrumented, tagged, and retained under the required policy.

An illustrative design:

```text
Goal: detect an increase in provider-call spans resulting in timeout.
Scope: env=prod, service=checkout-api, and the exact provider-call operation.
Filter condition: provider and result code per actual span schema.
Count unit: matching spans, not automatically distinct checkout requests.
Required data: spans meeting the condition are retained by an eligible mechanism.
```

According to current documentation, Trace Analytics monitors evaluate spans retained by custom retention filters, not intelligent retention filters. Spans indexed only indirectly because they belong to the same trace as a matching span in a trace-level retention filter are also not evaluated. [Trace Analytics monitor retention conditions](https://docs.datadoghq.com/monitors/types/apm/#define-the-search-query)

This is why you should not copy a query that returns results in Explorer and assume the monitor sees all those results. Directly check the monitor's eligible dataset and the associated retention policies.

A single request can generate multiple dependency-call spans due to retries or parallel calls. If your goal is the failed checkout request rate, substituting the count of dependency spans can distort both numerator and denominator. When the goal is overall service health, prioritize checking whether APM Metrics answers the question directly; when specific span conditions are needed, design Trace Analytics with explicitly documented meaning and coverage.

## 7. Selection Table by Scenario

No single monitor type is best for all signals. The table below presents decisions under specific conditions; if actual data differs, the choice may change as well.

| Need | Initial choice | What must be verified |
|---|---|---|
| Queue depth increasing | Metric monitor | Metric genuinely measures pending work; unit and emitter are accurate |
| Custom connection check failing consecutively | Service check monitor | Check exists, groups target properly, cadence and statuses are clear |
| A business error code appears in logs | Logs monitor | Stable schema, data indexed in supported tier, retry behavior understood |
| Service request error rate rising | APM Metrics | Right service/resource, errors tagged accurately, sufficient instrumentation coverage |
| Request latency rising | APM Metrics or appropriate latency metric | Right source, percentile, unit, and window selected |
| Dependency-call spans with custom attribute failing | Trace Analytics | Attribute present, eligible retention exists, aware it counts spans |
| Need aggregated metric from logs without depending on indexed log count | Log-based metric then metric monitor | Metric-creation point sees events, bounded tags, data and cost verified |
| No logs or traces seen for a period | Not enough info to choose | Distinguish zero traffic, lost telemetry, wrong query, sampling, and storage policy |

Two choices can answer two different layers of questions. For instance, APM Metrics shows users are hitting more failed requests; a service check shows a connection test is failing; logs supply error codes for investigation. They complement one another when each has a distinct purpose.

You do not need to create three alerts that all page urgently just because all three sources exist. If they all reflect the same incident and do not drive different actions, the on-call engineer will receive multiple pages for the same issue. Deciding which signal wakes someone up and which supports investigation should be based on impact and actionability.

## 8. Choosing the Right Type Still Requires the Right Scope and Grouping

After picking a monitor type, scope configuration can alter the meaning of the entire alert.

### 8.1. Data scope and alert grouping are two separate decisions

`env:prod` is a data selection filter. `group by queue` is how results are split for evaluation. Monitor tags used to organize and search monitors do not automatically add filter conditions to the data query.

For example, a monitor tagged with management tag `env:prod` whose query does not filter production can still evaluate staging data if the queried source contains it. Always read the query itself or the monitor's scope fields.

For checkout, you might want one service-wide result or one result per region. Two different questions:

```text
Service-wide: does checkout-api/prod error rate exceed the threshold?
Per region: which region of checkout-api/prod exceeds the threshold?
```

Aggregating service-wide can let a small-traffic region failing badly be masked by a large healthy region. Splitting too finely can create many low-volume groups that are hard to act on. Pick a grouping that recipients can identify and intervene on, such as `queue`, `region`, or a stable `resource`.

### 8.2. Do not use fast-changing IDs as default alert groups

Request IDs, trace IDs, or session IDs are useful when investigating a single record. They are usually poor alert groups for ongoing operations because each value may be short-lived and generate massive group cardinality.

For log- or span-based sources, also check the monitor type's group limits. A result table showing only top groups does not prove every possible group was tracked. If you need to protect a specific set of targets, use stable tags, explicit scopes, and check low-volume targets.

Do not interpret the label "simple alert" as a guarantee that all data has been summed into a single quantity as desired. Read the grouping strategy description in the UI of the monitor type you are configuring and check preview results. Query grouping choices and notification grouping choices must match the goal.

## 9. Windows, Missing Data, and Collection Latency

A monitor must explicitly state both the detection condition and the condition for trusting the evaluated data.

| Factor | Question to answer |
|---|---|
| Evaluation window | Over what interval is observation enough to detect a meaningful incident? |
| Aggregation | Do you care about average level, a spike, total count, or ratio? |
| Emission cadence and latency | How fast and regularly does data reach Datadog? |
| Missing data | Is having no points normal, unknown, or a separate incident? |
| Recovery | What condition proves the symptom subsided or the check recovered? |
| New groups | Does a newly appeared target have enough data to be evaluated yet? |

### 9.1. No data does not mean no errors

If a service check stops reporting, the monitor has no new evidence that the target is healthy. If there are no error logs, the application might have zero errors, or the pipeline might not be shipping logs. If there are no matching spans, there might be no requests, a wrong filter, or data not retained under the required policy.

Different monitor types and aggregators can handle missing data differently. Read the missing-data option in the actual configuration, then test the case where the source stops sending. Do not apply an "empty always equals 0" rule across metrics, checks, logs, and APM alike. [Configure Monitors and Advanced Conditions](https://docs.datadoghq.com/monitors/configuration/)

If the goal is detecting lost telemetry, specify separately which source is expected to report on what schedule. An application with no requests at midnight does not mean the collection pipeline is broken. Conversely, a scheduled heartbeat can help distinguish an active source from a silent source, if designed and monitored properly.

### 9.2. Long and short windows have trade-offs

Short windows react earlier to changes, yet can be sensitive to jitter or low-volume groups. Long windows smooth results in some cases, while delaying detection and recovery.

Do not lengthen the window just to silence alerts if the real phenomenon is impacting users. First review the error definition, duplicate data, scope, aggregator, and incident severity. A wrong threshold or wrong measurement source is not fixed simply by waiting longer.

For late-arriving data, check whether the evaluation window already has enough data. Evaluation delay, when supported by the monitor type, is a configuration tool; it does not make permanently lost records reappear. Check the collection pipeline before using delay to mask a data gap.

## 10. End-to-End Example: Protecting the Checkout Service

Suppose checkout has an API, a payment processing queue, and a data dependency. The team is considering these four monitors:

| Question | Selected source | Role |
|---|---|---|
| Are checkout requests failing above acceptable levels? | APM Metrics | Detect degradation across instrumented requests |
| Is payment work piling up? | Queue depth metric and related data | Detect backlog |
| Are `capture_failed` events occurring with actionable codes? | Logs monitor on structured event logs | Detect specific business failure condition |
| Are connection checks from app to dependency failing consecutively? | Service check | Verify connectivity condition from the vantage point |

In a hypothetical incident, all four signals might change together. That alone does not prove the dependency is the root cause. Network failures, expired credentials, application configuration, or provider errors causing heavy retries could be responsible.

A response workflow might be:

1. Confirm environment, service, and alert time.
2. Check request impact alongside traffic to understand scale.
3. Open queue metrics to assess pending backlog.
4. Check status checks from each vantage point.
5. Read representative logs or traces to find a mechanism matching the signals.
6. Record evidence-based conclusions and execute the operational runbook action.

Each monitor should have a description clear enough to make the next step obvious. Example:

```text
Name: [prod] Checkout payment queue backlog

What is measured: queue depth per queue, unit tasks.
Goal: detect pending work likely to prolong processing time.
When alerted:
- Confirm the violating queue and window.
- Compare enqueue rate, processing rate, and oldest task age.
- Check consumer and dependency errors over the same period.
Limitation: this metric does not directly measure API request error rate.
Links: team's real dashboard and runbook, once available.
```

This is a description content template, not an API payload. Add real recipients or channels only once alert routing is agreed upon; a learning document does not need addresses or sensitive details.

## 11. Practice Choosing a Monitor Type Before Enabling Notifications

This lab uses existing data in a learning environment or a simulated dataset. You do not need to break a service or alter production to demonstrate understanding of monitor selection.

### Step 1: Write four requirements

Pick a service and write one requirement for each source type:

```text
Metric: what quantity is rising above or falling below an attention level?
Service check: what status must occur consecutively to trigger action?
Logs: what event is logged clearly and needs to be counted or aggregated?
APM: do you need to track request health or a set of spans with specific attributes?
```

If the system lacks one source type, note `no data yet` along with what needs to be added. Do not invent a metric or check name and treat the source as existing.

### Step 2: Open the source and prove its meaning

For each requirement, find a window with data and record:

- Source name, unit of observation, and value unit.
- Filters, grouping, and time range.
- An observed example matching the question.
- A limitation that could keep the conclusion from holding system-wide.

For example, with logs, show whether a single request generates multiple log lines or confirm the application emits only one final event per transaction. With APM, specify whether you are using request metrics or retained spans, rather than just writing "APM data."

### Step 3: Build a configuration to preview

In Datadog's monitor creation area, pick the matching type and enter the scope, calculation, window, and illustrative threshold. Use preview if supported to inspect source data and the state the current configuration would produce. Evaluated Data Preview supports types like Metric, Logs, and APM; do not assume every check type has the same preview screen. [Preview When Configuring Monitors](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

For service checks, inspect available status data and groups, then check failure/recovery counting. If you want to actually save and test notifications, use a test monitor with channels approved for the learning environment.

### Step 4: Check three scenarios

| Scenario | What to check |
|---|---|
| Normal data | Result does not report unintended violations |
| Data showing the target symptom | Exact target and group are detected |
| Source stops reporting or no matching records | Missing-data behavior is understood and matches the goal |

You can use existing history or simulated data to reason through the scenarios. Do not treat a successful test notification delivery as proof that the query measures the right incident.

### Step 5: Document the selection decision

```text
Alert requirement:
Chosen monitor type:
Data actually evaluated:
Why this type answers the question:
An alternative option and why not used:
Scope and grouping:
Units, aggregation, window, and threshold:
Missing-data behavior:
Sampling/indexing/instrumentation limits:
Recipients and first action, if agreed:
Verification result:
```

You have met the lesson objective when you can explain why each monitor measures what needs to be detected, what it might miss, and what the recipient will do next. Metrics fit numeric quantities; service checks fit probe statuses; logs fit structured logged events; APM fits request or span behavior according to the selected source. The value of the choice lies in the clear link among question, data, and action.
