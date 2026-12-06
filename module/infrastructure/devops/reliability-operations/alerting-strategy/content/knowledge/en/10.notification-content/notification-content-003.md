# Providing Current Value, Condition, and Evaluation Window

An alert notification needs to help recipients quickly answer three questions: **which value is abnormal**, **what condition triggered the alert**, and **over what time range that value was calculated**. If it only says “High CPU” or “error rate above threshold”, the on-call engineer still has to open dashboards, locate the right query, and infer on their own whether the alert deserves immediate handling.

In `DEVOPS_ALERTING_STRATEGY`, notification content must turn service health signals, SLOs, and user impact levels into actionable information. This lesson explains how to present observed values, units, thresholds, comparison operators, query windows, confirmation durations, data freshness, and context when multiple alerts are grouped. The goal is for the on-call engineer to understand the alert without having to guess how the rule works.

## Learning Outcomes

After this lesson, you can:

- Design a notification that clearly displays the current value, threshold, operator, and measurement unit.
- Distinguish the data window inside an expression from the `for` duration used to confirm the condition.
- Properly present SLI/SLO windows, burn rates, and error budget consumption.
- Write concise summaries and descriptions with service context, impact scope, and next actions.
- Display timestamps and data freshness so recipients recognize stale measurements or missing data.
- Design suitable content for an individual alert and for a notification containing multiple grouped alerts.
- Test templates to avoid notifications with missing values, wrong units, or misleading evaluation timing.

## 1. Three Core Questions of a Notification

### What Is the Current Value?

The current value is the result that the alerting expression observes at evaluation time. Depending on the rule type, the value can be:

- Current error ratio, for example `0.083` corresponding to 8.3% if the expression returns a decimal ratio.
- Latency, for example `1.24` seconds.
- Count, for example 420 pending messages.
- Age of the oldest job, for example 780 seconds.
- Burn rate, for example `14.4x` relative to the allowed error budget consumption rate.
- Percentage of error budget consumed, for example 32% in the current SLO window.

The notification must state the unit and representation. A bare `0.08` could be an 8% ratio, 0.08 seconds, or another normalized value. If the expression returns a ratio from 0 to 1, explicitly note that it is a ratio and explain, e.g. `0.08 = 8%`; if the template already converts it to a percentage, do not multiply or format it a second time.

### What Condition Triggered the Alert?

Recipients need to know what condition the value is being compared against. A complete condition includes:

- The measured metric or SLI.
- The operator: greater than (`>`), greater than or equal (`>=`), less than (`<`), or another logical condition.
- The threshold and unit.
- Applied filters or scope, such as service, region, operation, and environment.
- Combined conditions if the rule uses multiple expressions.

Example: “The 5xx request ratio for `checkout` is 8.3%, exceeding the 5% threshold”. This sentence provides the metric, value, threshold, and comparison direction. “Checkout errors high” does not tell how severe the breach is.

### How Long Is the Evaluation Window?

Many metrics are aggregations over a span of data. An error ratio might be computed over the last 5 minutes; p95 latency might be computed over 10 minutes; a burn rate might compare one-hour and five-minute windows. State the window that the displayed value represents.

Do not confuse the **query window** with the **confirmation duration**:

- A query window, such as `[5m]`, determines the data used to compute the metric or SLI.
- `for: 3m` requires the condition to remain true long enough before the alert transitions to firing.
- `keep_firing_for: 5m` can keep the firing state after the expression stops evaluating true, depending on the tool and version.
- Evaluation interval determines how often the rule is evaluated.
- `group_wait`, `group_interval`, and `repeat_interval` control when Alertmanager sends or repeats notifications.

Good notifications state these durations separately when meaningful. For example: “Error ratio 8.3% over the last 5 minutes; condition above 5% has persisted for 3 minutes”. The recipient understands both the input data and why the alert is firing.

## 2. Recommended Content Structure

A page notification should prioritize information that helps determine impact level and action. You can use the following structure:

| Component | Content | Example |
|---|---|---|
| Status and name | Whether the alert is firing or resolved, readable name | `[FIRING] CheckoutHighErrorRatio` |
| Service and environment | Service, environment, region, or operation | `checkout / production / ap-southeast-1` |
| Observed value | Current measurement, unit, and formatting | `8.3%` |
| Condition | Operator, threshold, and unit | `> 5%` |
| Data window | Range used to calculate the value | `last 5 minutes` |
| Confirmation duration | How long the condition has been continuously true | `for 3 minutes` |
| Impact | Affected users or journey | `Checkout has elevated 5xx requests` |
| Action | First thing to do | `Check checkout dashboard and runbook` |
| Links | Dashboard, runbook, query, or incident | Links to diagnostic sources |

Not every alert needs every field. A low-priority internal alert may only need metric, threshold, window, and owner. A user-impacting page needs impact scope, action, and support links. Place the most important information at the top so the recipient does not have to read through long text to learn why they were paged.

### Summary and Description

- **Summary:** one short sentence describing the symptom, service, and breach level.
- **Description:** explains the value, condition, window, scope, and next action.
- **Labels:** stable data for routing, grouping, filtering, and alert identification.
- **Annotations:** descriptive content or dynamic values displayed to the recipient.

Example:

```text
Summary:
Checkout error ratio is 8.3%, above the 5% threshold.

Description:
The 5xx ratio for checkout production is 0.083 over the last 5 minutes
(8.3%; threshold > 5%). The condition has remained true for 3 minutes.
Check the checkout SLI dashboard, inspect payment dependency errors,
and follow the checkout runbook.
```

Summary should not contain multiple metrics or a long investigation paragraph. Description can include details, but still needs to be short and direct.

## 3. Presenting Values, Thresholds, and Units Accurately

### Units Must Accompany Numbers

Common unit groups:

| Signal type | Unit to display | Example |
|---|---|---|
| Ratio | `%` or `ratio` with clear explanation | `8.3%` |
| Latency | `ms` or `s` | `1,240 ms` |
| Capacity | `MiB`, `GiB`, `bytes`, or agreed unit | `7.2 GiB` |
| Rate | requests/s, events/s, bytes/s | `1,250 requests/s` |
| Count | requests, connections, jobs, messages | `420 messages` |
| Duration | seconds, minutes, hours | `13 minutes` |
| Burn rate | multiplier (`x`) relative to budget rate | `14.4x` |
| Error budget | `%` of budget or allowed bad events | `32% budget consumed` |

Pay attention to the difference between MB and MiB, GB and GiB, milliseconds and seconds. If a dashboard uses different units from the notification, state it explicitly or standardize the conversion. Do not over-round to the point where recipients cannot tell how far the threshold was exceeded.

### Display Value and Threshold in the Same Format

If the current value is shown as `8.3%`, the threshold should also be `5%`, rather than `0.05` without explanation. For latency, showing `1.24 s` and `800 ms` can make comparison harder; normalize to the same unit within the same notification.

Clearly state the comparison direction:

- `8.3% > 5%`: error ratio is higher than threshold.
- `p95 = 1.24 s > 800 ms`: latency exceeds threshold.
- `queue age = 13 minutes > 10 minutes`: oldest job waited too long.
- `free disk = 8% < 10%`: free capacity is below threshold.

For combined conditions, explain all components if they help the recipient understand why the alert is firing. For example: “Burn rate across both the 1-hour and 5-minute windows exceeds 14.4x”. Do not list only one value if the alert actually relies on multiple windows.

### Precision and Rounding

Choose the number of decimal places according to the meaningful precision of the metric. Ratios may need one or two decimal places; latency typically uses whole ms or seconds to two decimal places; counts usually need no decimals. Avoid showing 12 digits if the data is only reliable to one decimal place.

Keep raw values accessible in a dashboard or query linked from the notification. When rounding, ensure the displayed number does not hide whether the value sits just above or below the threshold. You can also show the margin over the threshold, e.g., `8.3% (3.3 percentage points above threshold)`.

## 4. Query Window, SLO Window, and `for` Duration

### Three Commonly Confused Time Ranges

| Time range | Role | Example |
|---|---|---|
| Range/query window | Data used to compute the current value | `rate(...[5m])` uses the last 5 minutes |
| SLO window | Cumulative period for calculating SLI and error budget | 30-day rolling window |
| Pending duration (`for`) | How long the condition must hold before firing | `for: 3m` |

A burn rate alert may use multiple range windows and compare them against a longer SLO window. For instance, a 14.4x burn rate must hold true across both one hour and five minutes. The notification needs to state both windows so the recipient understands the combined condition.

### Example Multi-Window Notification

```text
SLO: checkout availability, target 99.9%, rolling window 30 days
Observed burn rate: 14.4x
Long window: 1 hour, bad-event ratio 1.44%
Short window: 5 minutes, bad-event ratio 2.10%
Rule confirmation: both windows above 14.4x for 2 minutes
Impact: checkout failures are affecting production transactions
Action: page Commerce On-call; inspect checkout SLI dashboard and runbook
```

In this example, the 30-day window is the SLO period; one hour and five minutes are the two windows calculating burn rate; two minutes is the rule confirmation duration. Do not lump all four intervals together generically as “alert time”.

### Specify Timestamps and Timezones Clearly

Notifications can be forwarded, reread, or saved into an incident timeline. Use timestamps with an explicit timezone or UTC. If displaying “5 minutes ago”, include the underlying timestamp so readers in other timezones can still determine the exact time.

For aggregated data, distinguish:

- Time the notification was sent.
- Time the metric was most recently observed.
- Data interval used to compute the value.
- Time the alert began firing.
- Time the data was ingested into the monitoring system.

These timestamps can differ due to scrape intervals, evaluation intervals, ingest delay, group wait, and notification receiver retries.

## 5. Displaying Values in Prometheus Alert Rules

Prometheus supports templates in alert rule annotations. Common variables include `$labels` for the alert instance's labels and `$value` for the expression's value at evaluation time.

For example, an expression returning an error ratio from 0 to 1:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        labels:
          severity: page
          service: checkout
          team: commerce
        annotations:
          summary: "Checkout error ratio is above 5%"
          description: >-
            Current error ratio is {{ printf "%.4f" $value }} (ratio, 0.05 = 5%),
            above 0.05 over the last 5 minutes. The condition has remained
            active for at least 3 minutes. Check the checkout SLI dashboard
            and follow the checkout runbook.
```

In this example, `$value` is the result of the expression satisfying the condition. Because the expression returns a ratio, the annotation explicitly notes `0.05 = 5%` to avoid confusion with a percentage multiplied by 100. If you want to display a percentage, create an expression or recording rule that returns a percentage and format it consistently; never double-multiply the value.

### Threshold Values in Annotations

Thresholds are often written statically in annotations for recipients to compare. If a rule has different thresholds by environment or label, ensure the displayed text matches the actual condition. Never write a hardcoded number in the description and then change the threshold in `expr` while forgetting to update the annotation.

One way to reduce drift is to manage thresholds and text together in a rule generation system, or use recording rules and tested conventions. Prometheus alert templates do not automatically extract arbitrary constants back out of expressions into annotations.

### Stating Combined Conditions

If an expression has multiple conditions, the description should summarize the `AND` or `OR` logic. For example:

```text
The alert fires when both conditions are true:
- 5-minute error ratio > 5%
- request rate > 20 requests/second
The condition must remain true for 3 minutes.
```

If the rule uses `OR`, do not describe it as if both conditions must be true. For complex conditions, create separate annotations or use alert names/labels that clearly indicate which branch triggered.

## 6. Content for Grouped Notifications

### A Single Notification Can Contain Multiple Alert Instances

Alertmanager can group multiple alerts into one notification. When that happens, `.CommonLabels` and `.CommonAnnotations` only contain values shared across the entire group. If a group contains multiple regions or operations, do not take one shared value and present it as if it applies to all of them.

For example, a notification might contain three alert instances:

| Service | Region | Current value | Threshold | Status |
|---|---|---:|---:|---|
| checkout | ap-southeast-1 | 8.3% | 5% | firing |
| checkout | ap-northeast-1 | 6.1% | 5% | firing |
| checkout | eu-west-1 | 2.0% | 5% | resolved |

Displaying only “checkout error ratio = 8.3%” may mislead recipients into thinking every region has the same value. For multi-instance groups, list each alert or show an aggregated value calculated via a valid formula and explain how it was aggregated.

### Example Alertmanager Template

An Alertmanager notification template receives group data, including `.Status`, `.GroupLabels`, `.CommonLabels`, `.CommonAnnotations`, and `.Alerts`. You can iterate over each alert to preserve per-instance context:

```gotemplate
{{ define "notification.title" }}
[{{ .Status }}] {{ .CommonLabels.alertname }} / {{ .CommonLabels.service }}
{{ end }}

{{ define "notification.body" }}
Group:
{{ range $name, $value := .GroupLabels }}
- {{ $name }}: {{ $value }}
{{ end }}

Alerts:
{{ range .Alerts }}
- Status: {{ .Status }}
  Service: {{ .Labels.service }}
  Region: {{ .Labels.region }}
  Summary: {{ .Annotations.summary }}
  Details: {{ .Annotations.description }}
  Started: {{ .StartsAt }}
  Ends: {{ .EndsAt }}
  Source: {{ .GeneratorURL }}
{{ end }}
{{ end }}
```

Actual templates must be placed in template and receiver configurations matching your Alertmanager version. Test the data structure when a group has both firing and resolved alerts at the same time. If a label or annotation field does not exist, the output can be blank; templates should have fallbacks or required conventions to prevent confusing notifications.

### When Should You Aggregate?

Aggregate values only when the calculation makes sense. For instance, the overall error ratio must be calculated as total failed requests divided by total requests, not a simple average of regional ratios when traffic differs across regions. If no valid aggregation exists, list values per instance and provide a dashboard for detailed inspection.

## 7. Providing Fresh Data and Handling No-Data

### Current Values Might Already Be Stale

A notification with a measurement but no timestamp or freshness can mislead. For example, a notification is sent at 10:05, but the last collected metric value was from 09:52. The on-call engineer may assume the condition is still active even though the data is stale.

Provide:

- Timestamp of the latest sample or event.
- Data latency if the pipeline can compute it.
- Status of the scrape/collector or probe.
- Data window used to calculate the value.
- Guidance when data is insufficient to draw a conclusion.

Do not pass off the notification time as the measurement time. If exact sample timestamps are unavailable in the rule template, link to a dashboard or query showing sample timestamps and explicitly state that the time in the notification is evaluation/delivery time.

### No-Data Is Not Zero

The following states must be distinguished:

| Data state | Meaning | How to present |
|---|---|---|
| Value equals 0 | Data exists and measurement yields 0 | Display `0` with unit |
| No valid requests | Request denominator is 0 | Display `no samples` or `insufficient traffic` |
| No series | Metric is not emitted or was dropped | Display `no data`, accompanied by a telemetry alert if needed |
| Scrape failed | Collector could not gather the metric | State collection error; do not conclude the service is definitely broken |
| Stale data | Last value is too old | Display timestamp and freshness warning |
| Query error | Expression failed to evaluate | Clearly state evaluation error or link to rule status |

Do not use `0` as a fallback for no-data unless that is valid in the business domain and explicitly defined. For example, having no requests does not mean the error rate is 0%; a ratio with a zero denominator is undefined.

## 8. Notifications by Alert Type

### Error Rate

```text
[FIRING] CheckoutHighErrorRatio
Current: 8.3% (last 5 minutes)
Condition: error ratio > 5%
Persistence: true for 3 minutes
Scope: production / ap-southeast-1 / place-order
Impact: valid checkout requests are failing
Action: inspect checkout SLI dashboard and payment dependency errors
Runbook: checkout error-rate response
```

### Latency

```text
[FIRING] CatalogLatencyHigh
Current: p95 = 1.24 s
Condition: p95 > 800 ms
Window: last 10 minutes
Persistence: true for 5 minutes
Scope: catalog API / production
Action: inspect trace spans and dependency latency
```

### SLO Burn Rate

```text
[FIRING] CheckoutSLOBudgetFastBurn
SLO: 99.9% successful valid checkout events / rolling 30 days
Current burn rate: 14.4x
Condition: burn rate > 14.4x in both 1-hour and 5-minute windows
Budget impact: approximately 2% of the 30-day error budget per hour
Persistence: both conditions true for 2 minutes
Action: page Commerce On-call and follow the checkout SLO runbook
```

### Queue Age

```text
[FIRING] OrderQueueTooOld
Current oldest message age: 13 minutes
Condition: oldest message age > 10 minutes
Window: current gauge; alert condition sustained for 3 minutes
Scope: orders queue / production
Impact: order processing may miss its completion target
Action: inspect consumer health, backlog growth and dead-letter queue
```

These examples use hypothetical numbers. When implementing, replace service, owner, threshold, SLO, dashboard, and runbook with verified values.

## 9. Avoiding Misleading Content

Common mistakes include:

- **Missing units:** displaying `1.2` without specifying seconds, percent, or multiplier.
- **Missing threshold:** recipients know the value but not why it breached.
- **Wrong comparison direction:** describing `free disk > 10%` when the rule actually fires when free disk is less than 10%.
- **Confusing range window with `for`:** writing “failing for 5 minutes” when `[5m]` is only the ratio calculation window and `for` has not confirmed five full minutes.
- **Confusing SLO window with burn window:** notification says 14.4x burn rate over 30 days even though the rule actually evaluates over 1 hour and 5 minutes.
- **Not stating ratio vs. percentage:** `0.08` could be misread as 0.08% instead of 8%.
- **Over-rounding:** displayed value appears equal to the threshold even though the actual value exceeded it significantly.
- **Collapsing instances with different values:** showing one shared value that does not represent every region.
- **Presenting stale values as current:** missing timestamps or freshness indicators.
- **Treating no-data as zero:** masking telemetry failures or zero denominators.
- **Using dynamic annotations as labels:** changes the fingerprint and inflates alert instance counts.
- **Missing action:** notification describes a metric without pointing to a dashboard, runbook, or owning team.

## 10. Testing Notification Content

Templates must be tested with real data or representative fixtures before deployment. Test at least these cases:

1. Normal values and borderline threshold breaches.
2. Very large, very small, negative (if the metric allows), and zero values.
3. Ratio like `0.08` and percentage like `8%` to confirm no formatting mistake.
4. Alerts with multiple labels, missing optional labels, and empty annotations.
5. Notifications containing one alert, multiple alerts, and both firing and resolved alerts.
6. Multiple regions with different values; verify the template does not assign a false shared value.
7. No-data, stale samples, scrape failures, and query evaluation errors.
8. UTC timestamps, local timezones, and late-arriving data.
9. Notifications truncated by email, chat, or pager; confirm summary and action appear first.
10. Dashboard/runbook links having appropriate access permissions for the receiving team.

Verify how content renders in the actual target channel. A template that reads cleanly in the console may wrap poorly, get escaped, or truncate when delivered via chat, email, or SMS. If a channel has character limits, put the alert name, value, condition, service, and action first.

## 11. Process for Designing a Notification

1. Identify the recipients and the decision they need to make after reading the notification.
2. Select the metric or SLI, unit, and label scope to display.
3. Rewrite the trigger condition in plain language: operator, threshold, and filters.
4. Record the query window, SLO window, and `for` duration as separate fields.
5. Determine whether the current value can be computed directly from `$value` or requires a dashboard link for details.
6. Add timestamp/freshness and no-data interpretation.
7. Write a short summary and a description containing action, dashboard, and runbook.
8. Test grouping cases to ensure distinct values are not merged incorrectly.
9. Run template tests with good, bad, missing, and multi-instance alert data.
10. Collect feedback from the on-call team and refine content based on the time they need to understand and start handling.

## 12. Practice Exercise

Pick an alert in your system, such as API error rate, p95 latency, queue age, or SLO burn rate. Rewrite the notification using this structure:

1. Alert name and service/environment.
2. Current value and unit.
3. Exact condition with operator and threshold.
4. Data window used to calculate the value.
5. `for` duration or confirmation condition, if any.
6. Impact scope and owning team.
7. First action, dashboard, and runbook.
8. Timestamp/freshness or no-data state.

Next, create a simulated notification containing three alert instances across three regions with different values. Verify whether the recipient can distinguish each region. Finally, simulate a zero denominator and a stale metric; ensure the notification does not display them as `0` or as a reliable current result.

## Annotation and Notification Example

The Prometheus example below uses a ratio-based error rate metric and clearly displays the value, condition, query window, and confirmation duration:

```yaml
groups:
  - name: checkout-notifications
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        labels:
          severity: page
          service: checkout
          team: commerce
        annotations:
          summary: "Checkout error ratio exceeds 5%"
          description: >-
            Current value: {{ printf "%.4f" $value }} ratio (0.05 = 5%).
            Condition: error ratio > 0.05 over the last 5 minutes.
            Persistence: condition true for at least 3 minutes.
            Scope: {{ $labels.service }} / {{ $labels.environment }}.
            Action: inspect the checkout SLI dashboard and follow the runbook.
          dashboard: "checkout-sli-dashboard"
          runbook: "checkout-error-rate-runbook"
```

In this example, if `environment` is not returned by the expression, the template may render an empty value; ensure the label exists or omit that field from the annotation. `$value` is a ratio and does not automatically mean a percentage.

Review the final content template with this question: can an on-call engineer read it once and know the current measurement, the breached condition, the measurement window, the impact level, and the next action? If the answer is yes, the notification provides enough context to begin handling without having to guess the rule's meaning.
