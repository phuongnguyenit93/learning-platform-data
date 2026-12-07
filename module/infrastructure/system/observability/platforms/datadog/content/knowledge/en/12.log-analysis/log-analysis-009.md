# Creating Log-Based Metrics, Dashboards, and Monitors from Queries

A Log Explorer query often starts as an ad-hoc question: "What errors is the service generating?" Once a query has a stable meaning, you can reuse it to track trends and alert on issues.

In Datadog, three outputs serve distinct purposes:

- **Log-based metric** turns matching logs at ingest into numeric time series.
- **Dashboard widget** presents a view for humans to monitor and investigate.
- **Monitor** evaluates a condition to detect situations requiring action.

This lesson walks through turning a well-understood query into those three components. The practice scenario tracks a service's HTTP request completion events, counts 5xx responses, and observes latency. All configurations, thresholds, and metric names below are examples for a lab environment.

## 1. Choose the output to create before clicking Export

A query does not decide for itself whether it should become a metric, widget, or monitor.

| Need | Suitable output | Question to answer |
|---|---|---|
| Reopen investigation context | Saved View | What to filter, and which time range? |
| Monitor a view from queryable logs | Logs-backed widget | Which logs generate the chart? |
| Continuous numeric series from incoming logs | Log-based metric | What to count or measure, and which tags to keep? |
| Alert based on indexed logs | Log monitor | How many logs or what aggregated value crosses threshold? |
| Alert based on generated metric series | Metric monitor | What is the calculation over the evaluation window? |

Log Explorer can export or save a view as a Saved View, dashboard widget, monitor, or metric depending on the active aggregation type. These options are distinct destinations, not interchangeable labels. [Export Logs documentation](https://docs.datadoghq.com/logs/explorer/export/)

For example, exporting a log timeseries to a dashboard saves that view. It does not prove a log-based metric is running on the ingest stream. When you need a metric, verify the metric configuration and its own datapoints.

## 2. Understand both data paths before reconciling results

Log-based metrics are computed on the log stream at ingest, which can include logs not retained in an index. Meanwhile, log monitors evaluate indexed logs and currently support Standard Tier only, not Flex Tier. [Generate Metrics from Logs documentation](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/), [Log Monitor documentation](https://docs.datadoghq.com/monitors/types/log/)

The diagram below depicts analytical relationships only, not every step of Datadog's architecture:

```mermaid
flowchart TD
    A["Log arrives at Datadog"] --> B["Log stream with needed fields"]
    B --> C["Metric generation filter at ingest"]
    C --> D["Log-based metric"]
    D --> E["Metrics-backed widget"]
    D --> F["Metric monitor"]
    B --> G["Index and retention policies"]
    G --> H["Queryable logs"]
    H --> I["Logs-backed widget"]
    H --> J["Log monitor on supported data"]
```

A log dropped by an exclusion filter can still contribute to a log-based metric. Therefore, metric counts and index counts do not necessarily match. [Indexes documentation](https://docs.datadoghq.com/logs/log_configuration/indexes/)

Also understand the boundary of this benefit: a log-based metric cannot recover events that never reached the appropriate ingest stream, such as logs dropped by the application or earlier in the collection path.

## 3. Build an event contract for the example

The sample service is `shop-api`, environment `lab`. The application emits one completion event per HTTP request:

```json
{
  "service": "shop-api",
  "env": "lab",
  "event": {
    "name": "http_request_completed"
  },
  "http": {
    "route": "/checkout",
    "status_code": 500
  },
  "duration_ms": 840,
  "request_id": "lab-r17",
  "message": "HTTP request completed"
}
```

In this example, `env` is already attached as a tag searchable via `env:lab`; `service` is the service attribute. Remaining fields keep the structure above.

Contract agreements:

1. One request emits strictly one `http_request_completed` event.
2. HTTP status is recorded as a number.
3. `duration_ms` is numeric and all sources use milliseconds.
4. `http.route` is a stable route template, such as `/orders/{order_id}`.
5. `request_id` is for investigation, not for metric dimensions.
6. Retry handling is explicit: here, each HTTP request execution is one count.

If a request emits multiple debug logs and one completion log, Count of all logs is not request count. Filtering on `event.name` keeps the counting unit meaningful.

### Base query

```text
env:lab service:shop-api @event.name:http_request_completed
```

### 5xx response query

```text
env:lab service:shop-api @event.name:http_request_completed
@http.status_code:[500 TO 599]
```

This lesson uses "5xx" as the server-side error criterion. Another system may need to track business or dependency errors too; in that case, design corresponding fields and conditions rather than just renaming a chart.

## 4. Verify the query works at ingest

Before creating a metric, inspect a few matching logs and check each field. A query showing results in Log Explorer does not guarantee a metric filter will match the incoming event stream properly.

Full-text search with `*:` syntax cannot be used in log-based metric filters. Filtering on specific fields expresses conditions more clearly. [Log Search Syntax documentation](https://docs.datadoghq.com/logs/explorer/search_syntax/#full-text-search)

Examples moving from exploratory search to durable conditions:

| Exploratory query | Design to consider for metrics |
|---|---|
| `*:checkout_failed` | A normalized event field, e.g., `@event.name:checkout_failed` |
| Searching a specific `request_id` | Filter general event type; keep ID for log investigation |
| Selecting a specific index | Filter by log stream attributes or tags |
| Searching all messages containing "error" | Pick an explicit error definition, like HTTP 5xx |

These formulations do not produce equivalent result sets automatically. Before switching, confirm the new field actually exists and describes the event you want to measure.

According to current documentation, metric creation only evaluates ingested logs with timestamps within the last 20 minutes; filters should not reference indexes. Test with new logs carrying current timestamps, then verify datapoints in Metrics Explorer. [Generate Metrics from Logs documentation](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/#add-a-new-log-based-metric)

Because metrics are generated at ingest, do not treat creating one as a backfill over all historical logs currently visible. When reviewing charts before and after creation time, mark clearly when metric observation began.

## 5. Design a minimal metric set

The practice metric set includes:

| Sample metric | Filter | Data type | Purpose |
|---|---|---|---|
| `lab.shop.http.completed` | Base query | Count | Count completion events |
| `lab.shop.http.server_error` | 5xx query | Count | Count 5xx completion events |
| `lab.shop.http.duration_ms` | Base query | Distribution on `duration_ms` | Latency analysis |

The log-based metric creation API distinguishes two types: `count` and `distribution`; distribution specifies the path to the numeric value to measure. [Create a log-based metric API documentation](https://docs.datadoghq.com/api/latest/logs-metrics/create-a-log-based-metric/)

Names here are chosen by the learner for lab use, not default built-in Datadog metrics. In real deployments, follow organizational naming conventions and document unit, event type, and scope.

### Choose tags based on operational questions

Start with three dimensions:

```text
env
service
http.route
```

Questions this answers:

- Which environment has an issue?
- Which service is affected?
- Which route changed most noticeably?

Do not add `request_id`, `session_id`, per-event timestamps, or ID-bearing URLs just because they exist in the log.

Metrics generated from logs do not automatically inherit all log tags; dimensions to retain must be added in the `group by` configuration. By default, metric tag names come from the original field or tag name, stripping the `@` attribute prefix. [Generate Metrics from Logs documentation](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/#add-a-new-log-based-metric)

Example:

| Dimension selected from log | Expected metric tag |
|---|---|
| `env` | `env` |
| `service` | `service` |
| `@http.route` | `http.route` |

Once data arrives, verify actual tags in Metrics Explorer. Do not filter a metric by a tag that was never generated and conclude the metric is broken.

## 6. Create the first Count metric

You can start from the Generate Metrics page or from the metric export option in Log Explorer. [Generate Metrics from Logs documentation](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/#generate-a-log-based-metric)

Practice workflow:

1. Open the base query and inspect a few records.
2. Choose to create a new metric.
3. Set the filter to the base query, without carrying over any index condition.
4. Select counting all matching logs rather than measuring an attribute.
5. Name it `lab.shop.http.completed`.
6. Select dimensions `env`, `service`, `@http.route`.
7. Double-check lab scope and save the configuration.
8. Have the test application generate several new events.
9. Open Metrics Explorer and search for the new metric.

If the tool or account blocks saving, check the required permission. The metric creation API requires `logs_generate_metrics`; do not work around missing permissions by moving configs to another account without clear governance. [Create a log-based metric API documentation](https://docs.datadoghq.com/api/latest/logs-metrics/create-a-log-based-metric/)

Once datapoints appear, verify step by step:

- Does the metric have the expected data type?
- Are `env:lab` and `service:shop-api` tags present?
- Does `http.route` keep a stable format?
- Do timestamps match when tests ran?
- Is the display showing counts or rates?

Illustrative metric query:

```text
sum:lab.shop.http.completed{env:lab,service:shop-api}.as_count()
```

To break down by route:

```text
sum:lab.shop.http.completed{env:lab,service:shop-api} by {http.route}.as_count()
```

This is Metrics query syntax, distinct from Log Explorer queries. Do not put `@http.status_code:[500 TO 599]` into a metric's tag filter expecting it to re-query logs.

## 7. Create the 5xx metric and latency metric

### Count of 5xx responses

Create `lab.shop.http.server_error` like the first Count metric, adding the HTTP 5xx condition to the filter.

Keep the same tag set for easy alignment:

```text
env, service, http.route
```

Numerator and denominator of a future rate must share event definition, grouping, and scope. Do not use a metric counting all requests across multiple services as the denominator for an error metric covering only one route, unless that is literally the question you want to measure.

### Distribution of duration

For `lab.shop.http.duration_ms`:

```text
Filter: base query
Value: @duration_ms
Type: Distribution
Group by: env, service, @http.route
Actual value unit: millisecond
```

Distributions support distributional statistics and percentiles when enabled, exposing latency tails instead of averages alone. [Distributions documentation](https://docs.datadoghq.com/metrics/distributions/)

Example p95 query once percentile computation is enabled:

```text
p95:lab.shop.http.duration_ms{env:lab,service:shop-api} by {http.route}
```

Verify units before setting thresholds. If incoming values are 840 ms yet a chart or monitor interprets them as 840 seconds, display and alerting will be wrong even though raw values did not change.

You do not need to enable every percentile at creation. Start from the question to answer—for instance, whether p95 catches a latency tail hidden by the average.

## 8. Build a dashboard using both data sources

### Direct logs-backed widget

From a verified Log Explorer view, use Export to add a widget to an appropriate dashboard. Reopen the widget after saving to confirm its data source remains Logs and conditions were preserved. [Export Logs documentation](https://docs.datadoghq.com/logs/explorer/export/)

This widget helps inspect log groups during investigation. It remains subject to queryable log scope, retention, and data selection.

Name clearly:

> "shop-api 5xx — indexed completion logs, by route".

### Log-based metric widget

In the dashboard, create a Metrics-backed widget and select the generated metric. The editor lets you pick metric, filter, aggregation, and visualization type. [Dashboard Querying documentation](https://docs.datadoghq.com/dashboards/querying/)

A small lab dashboard could include:

| Widget | Source | Content |
|---|---|---|
| Completions by route | Metrics | `lab.shop.http.completed` |
| 5xx by route | Metrics | `lab.shop.http.server_error` |
| 5xx rate | Metrics | Formula from the two scoped Counts |
| p95 duration | Metrics | `lab.shop.http.duration_ms` |
| 5xx logs for detail reading | Logs | 5xx query |

This layout links trends to evidence: metrics pinpoint anomalous times and groups, while the log list shows concrete causes within retained data.

### Designing the 5xx rate

In the widget editor:

```text
a = Count of lab.shop.http.server_error
b = Count of lab.shop.http.completed

Formula = 100 * a / b
```

Both queries must share the same filter and grouping. If viewing by route, both sides must keep the corresponding `http.route` dimension.

Read time semantics clearly. A rate line across per-bucket intervals differs from a single window-wide rate figure. To compute window-wide rate by event count:

```text
100 × total 5xx in window
    / total completions in window
```

Do not take a simple average of per-bucket rates when request counts differ across buckets.

Example:

```text
Minute A: 1 error / 2 requests = 50%
Minute B: 9 errors / 98 requests ≈ 9.18%

Average of two rates ≈ 29.59%
Rate across full two minutes = 10 / 100 = 10%
```

A proper dashboard helps viewers tell these two calculations apart via labels and configuration, not just color.

## 9. Create a log monitor directly from a query

A log monitor fits when alert conditions rely on indexed logs supported by monitors.

Example:

> Alert when there are more than 20 `shop-api` HTTP 5xx completion events in 5 minutes.

Initial design:

```text
Monitor type: Logs
Query: lab 5xx query
Compute: Count
Evaluation window: 5 minutes
Critical: above 20
Grouping: ungrouped
```

You can start from Log Explorer Export or the Logs monitor creation flow. Once in the monitor editor, double-check query, compute, and data source instead of trusting the preview thumbnail alone.

Example five minutes with error counts:

```text
2, 3, 2, 4, 14
```

The sum is 25. The condition "above 20 in 5 minutes" evaluates total matching events in that window, not whether any single minute exceeded 20.

Threshold `20` is for the exercise only. In production, weigh impact, traffic, on-call capacity, and normal variance.

### Simple alert vs. multi alert?

- Simple alert suits needing one status for the entire scope.
- Multi alert suits needing separate status per group, such as each route.

The finer the alert grouping, the more carefully you must manage group count and recipients. Never group by `request_id` to receive an alert per event.

Log monitors cap how many groups are evaluated; top values are selected per the group-by dimension. Therefore, do not treat a multi-dimensional monitor as an unbounded check over every possible combination. [Log Monitor documentation](https://docs.datadoghq.com/monitors/types/log/)

### Missing logs must be configured explicitly

With Count, missing data may evaluate as 0 under default log monitor behavior. An option exists to switch to `NO DATA` display and alerting. [Log Monitor documentation](https://docs.datadoghq.com/monitors/types/log/#no-data-and-below-alerts)

"Zero error logs seen" could mean the application is healthy, or that the log source stopped sending. A plain error-counting monitor cannot tell those two apart by itself.

If you need to monitor collection activity, design a dedicated signal for data presence or service health. For low-traffic systems, define clearly when zero requests is normal before using a "below 1" condition.

## 10. Create a metric monitor on the generated metric

A metric monitor uses metric series as input. Example 5xx count:

```text
sum(last_5m):sum:lab.shop.http.server_error{env:lab,service:shop-api}.as_count() > 20
```

Intended meaning:

- Take the 5xx metric for `lab` and `shop-api`.
- Sum across matching series.
- Interpret as counts.
- Sum over a 5-minute window.
- Compare against 20.

In the Metric monitor creation UI, choose the corresponding calculation and condition, then verify the generated query. Metric monitors evaluate thresholds over a window using the selected aggregation. [Metric Monitor documentation](https://docs.datadoghq.com/monitors/types/metric/)

### Window-wide ratio

To detect a 5xx rate above 5%, build a formula from two Counts. Illustrative form:

```text
sum(last_5m):
  sum:lab.shop.http.server_error{env:lab,service:shop-api}.as_count()
  /
  sum:lab.shop.http.completed{env:lab,service:shop-api}.as_count()
> 0.05
```

Line breaks are for readability. When entering it, use the format supported by the editor.

In monitors with division and `.as_count()`, evaluation order can aggregate over time before performing division. This is important when targeting the ratio of total errors to total requests in the window. [as_count in monitor evaluations guide](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Threshold `0.05` represents a 5% ratio. If you multiply the formula by 100, the corresponding threshold is `5`. Do not pair a percentage-returning formula with a decimal-ratio threshold.

A numerator of 0, a numerator with no datapoints, and a denominator of 0 are different cases. Verify actual sparse-data behavior; do not assume a Count metric automatically generates a `0` datapoint for every group.

### Avoid ratio alerts from tiny samples

One error out of one request is 100%, yet the response needed differs from 1000 errors out of 1000 requests.

Design a minimum-traffic condition or complementary monitor when appropriate. State the policy clearly, for example:

```text
5xx rate exceeds 5%
and sufficient requests exist in the window for evaluation
```

This is a design requirement, not a claim that every monitor editor adds it automatically. Choose an implementation supported by your account's monitors and verify evaluation results before operating.

## 11. Verify from test events to monitor state

Use a small, countable test batch. Suppose after the metric becomes active, the lab app generates over five minutes:

| Minute | Completions | 5xx |
|---|---:|---:|
| 1 | 100 | 2 |
| 2 | 100 | 3 |
| 3 | 100 | 2 |
| 4 | 100 | 4 |
| 5 | 100 | 14 |
| Total | 500 | 25 |

Assume all measured events reach Datadog and match filters.

Expected results per exercise logic:

```text
Total completions: 500
Total 5xx: 25
Window-wide rate: 25 / 500 = 5%

Count monitor: >20 → threshold breached
Ratio monitor: >5% → at threshold, not breached
Ratio monitor: >=5% → condition met
```

The difference between `>` and `>=` can flip alert state even when the math is identical.

Verification steps:

1. Check emission and ingestion times of test logs.
2. Inspect metric datapoints after saving the configuration.
3. Use matching scope and window to reconcile counts.
4. Inspect tags of each group.
5. Inspect both source data and Evaluated Data in the monitor.
6. Confirm states on breach, recovery, and missing data.
7. Test notifications to a safe test destination per organizational workflow.

Monitor preview can show both raw source data and evaluated data per configuration. Use it to catch bad conditions before saving or changing operations. [Configure Monitors documentation](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

Do not treat an upward-sloping line on a chart as sufficient. Check the exact value the monitor compares against the threshold and when it evaluates.

### Why can log count be smaller than metric count?

Suppose the index keeps all 25 errors but retains only 95 of 475 success events:

```text
Indexed logs: 25 + 95 = 120
Log-based completed metric: 500 events
Log-based error metric: 25 events
```

Rate in the indexed log set:

```text
25 / 120 ≈ 20.83%
```

Rate from the two ingest-stream metrics:

```text
25 / 500 = 5%
```

The two results differ because of input sets. A dashboard placing them side by side must document their meanings. Generating log-based metrics at ingest avoids index-exclusion bias, yet you still must verify completeness of that ingest stream itself.

## 12. Write notifications so on-call responders can act

A monitor with the right threshold but missing context still slows response.

Lab notification template:

```text
Title:
Shop API experiencing elevated HTTP 5xx responses

Scope:
Lab environment, shop-api service

Condition:
More than 20 http_request_completed events with HTTP 5xx in 5 minutes

Checks to perform:
1. Open the service dashboard and identify the spiking route.
2. Open the 5xx query in the same time window.
3. Read prominent error groups and check traces if available.
4. Check related deployment or configuration change events.

Limitations:
This monitor measures event count per the documented definition;
it does not confirm root cause or completeness of all requests.
```

In real deployments, replace lab scope, add dashboard links, investigation queries, runbook, and owner. Specify what on-call responders must verify before taking remediation actions.

Template variables, conditional blocks by state, and notification routes must be verified inside the monitor UI. Do not copy a template referencing nonexistent group names or variables and assume alerts will carry full context.

If setting re-notifications, align cadence with operational needs. A monitor lacking an owner or concrete response steps is usually not ready to page on-call.

## 13. Control tags and cost before scaling

Log-based metrics count as custom metrics. Exact billing depends on your organization's contract and pricing model; invoices cannot be inferred purely from metric name count. [Generate Metrics from Logs documentation](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/), [Custom Metrics Billing documentation](https://docs.datadoghq.com/account_management/billing/custom_metrics/)

A combination estimate to weigh design:

```text
2 environments × 4 services × 30 routes = 240 potential combinations
```

Not every combination occurs, and this number is not a billing forecast. It helps spot the impact of adding a new dimension.

If you add `request_id` with a distinct value on nearly every event, combinations scale with request volume rather than service topology. That adds little value to the overview questions asked.

Design review example:

| Dimension | Operational question | Sample decision |
|---|---|---|
| `env` | Separate lab from production | Keep |
| `service` | Select affected service | Keep |
| Normalized route | Find problematic endpoint | Keep |
| `version` | Compare version changes | Add only when needed and governed |
| `request_id` | Inspect a specific request | Keep in logs; exclude from this metric |
| Per-event timestamp | Does not provide stable grouping | Do not use as tag |
| URL containing ID | Too granular for current questions | Normalize to route |

For distributions, evaluate percentile requirements as well. Review actual usage after running for a period rather than judging solely by newly created config counts.

Also avoid creating duplicate metrics answering the same question. Two teams can share one well-governed metric definition while using dashboards and monitors for their respective scopes.

## 14. Troubleshooting common issues

| Symptom | Possibilities to check | How to verify |
|---|---|---|
| Explorer has logs but metric is empty | Viewing old logs, filter invalid at ingest, timestamp out of window | Generate new event with current time and check each condition |
| Metric has data but filtering by `service` is empty | `service` not retained as tag | Inspect actual metric tags |
| Metric total exceeds log total | Exclusions, index scope, or different reconciliation time | Compare datasets before editing math |
| Metric counts more than requests | Multiple matching logs per request, retries, or duplicates | Check event contract and sample `request_id` |
| Duration is 1000x too high | Wrong unit or sources using mixed units | Compare raw log numeric value vs. expected unit |
| Dashboard appears above threshold yet monitor stays green | Different window, aggregation, delay, or threshold condition | Check Evaluated Data and monitor query |
| Monitor stays silent when logs stop | Missing-data policy misconfigured | Check config and collection health signal |
| Route missing from grouped results | Group limit, missing tag, or wrong filter | Filter route directly and inspect field/tag |
| Rate too high despite few errors | Missing denominator data, wrong scope, or tiny traffic | Check numerator, denominator, and sample counts |
| Trend jumps after filter edit | Metric definition changed | Align with config change timestamp |

Do not change filters, tags, units, and thresholds simultaneously when root cause is unclear. Change one observable hypothesis at a time to see what produces the new outcome.

## 15. Change management and practice exercise

A metric with a fixed name should keep a stable meaning. If you change error definition from HTTP 5xx to all `status:error`, series before and after the change no longer describe the same event set.

When modifying, record:

```text
Metric or monitor name
Owner
Event definition and unit
Filter
Retained tags
Start or change timestamp
Monitor threshold and window
Related dashboards and runbooks
Data completeness assumptions
```

If you need to change metric type or name, create a new configuration rather than assuming an in-place edit. Check references in dashboards and monitors before retiring the old definition. [Generate Metrics from Logs documentation](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/#update-a-log-based-metric)

### Hands-on exercise

Design a monitoring suite for `shop-api` in `lab` comprising:

1. Count of completion events.
2. Count of 5xx responses.
3. Distribution of duration in milliseconds.
4. Dashboard with completions, errors, rate, and p95.
5. A log monitor counting 5xx.
6. A metric monitor counting 5xx from the generated metric.
7. Description of how to validate both monitors when the index drops a subset of success logs.

Deliverables must include queries, tag sets, each widget's data source, evaluation conditions, and expected results on a test batch—not dashboard screenshots alone.

### Self-check questions

1. Does exporting a widget from Log Explorer automatically create a log-based metric?
2. Why should you not carry index conditions into a metric filter at ingest?
3. What happens if you test a new metric only against historical logs?
4. Why might a tag present on a log be missing from the metric?
5. Why is `request_id` suitable for investigation but unsuitable for the metric tag set in the example?
6. When should you choose a log monitor vs. a metric monitor?
7. How does computing a window-wide rate differ from averaging per-minute rates?
8. How can `0` vs. no datapoints lead to different alerting decisions?
9. How do you verify a monitor evaluates the exact same question as a dashboard?
10. When metric and log counts diverge, how do you inspect datasets and timing first?

You have mastered this workflow when you can start from a well-defined event, build the corresponding views and alerts, and explain the data source, units, tags, and evaluation conditions behind every result.