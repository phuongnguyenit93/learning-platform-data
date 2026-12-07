# Designing Dashboards Around Operational Questions and Target Audiences

A useful dashboard helps viewers make decisions. It shows what is wrong in the system, where the impact reaches, and which evidence to open next. The number of charts or how crowded the screen looks does not create that value on its own.

In Datadog, dashboards can combine metrics, logs, traces, monitor states, SLOs, and other appropriate sources. Design must start from the user and the operational question, and only then choose the data, aggregations, and widgets.

This lesson uses the Checkout service of a demo store. Metric names, regions, data, thresholds, and layouts are learning examples; cross-check them against your system's telemetry contract when applying them in practice.

## 1. Write the Decision the Dashboard Must Support

Before adding a widget, complete this sentence:

```text
The viewer __________ needs to know __________
in order to decide __________ within the timeframe __________.
```

Example:

```text
The Checkout on-call engineer needs to know whether requests are failing or slow,
which region is affected, and what recently changed,
in order to choose an investigation direction during the first few minutes of an incident.
```

This statement is more specific than "a dashboard for Checkout." It helps prioritize content and eliminate charts that do not serve the job.

A widget should answer at least one question that can be stated in plain words:

- Are users encountering errors?
- Since when did latency increase?
- Is only one region or the entire service affected?
- Was there a deployment or configuration change around that time?
- Which dependency is contributing the most time?
- Is there enough capacity to serve the current load?
- After an intervention, have the symptoms recovered?

If you cannot explain which question a widget helps answer or which action it leads to, reconsider placing it on the main screen.

## 2. Choose the Primary Audience

A system has multiple viewers, and they do not all need the same level of detail.

| User | Decisions to support | Typical timeframe viewed | Appropriate level of detail |
| --- | --- | --- | --- |
| Service on-call engineer | Is there an incident, what is the scope, where to investigate? | Current and before/after incident | Symptoms, region, dependencies, trace/log links |
| Service owner | Did a change make the service better or worse? | Hours, days, deployments | Latency distribution, errors, versions, load |
| Platform team | Is there a capacity shortage or shared infrastructure failure? | Minutes to weeks | Cluster, nodes, resources, queues |
| Reliability manager | How are service targets and risk changing? | Weeks, months | SLOs, error budgets, trends, and impact |
| Cost manager | Which workloads are driving costs? | Days, usage periods | Usage, units of work, attribution by owner |

This table suggests typical needs; it does not dictate that a job title may only view one kind of data.

### 2.1. Split Screens When Questions and Cadences Differ

An on-call engineer needs to inspect a spike over 15 minutes. A trend reviewer needs to compare multiple weeks. Putting everything on the same default page can make both hard to use.

You can organize dashboards as follows:

```text
Checkout Operations
  -> current status and investigation path

Checkout Release Review
  -> before/after deployment comparison

Checkout Reliability
  -> SLOs, error budgets, and longer-term trends

Platform Capacity
  -> resources and capacity limits
```

Dashboards can link to each other and share the same metric definitions where appropriate. There is no need to duplicate every widget on every page.

If using tabs within a dashboard, name them by task or question. Tabs only help organize layout; they do not fix an unclear metric definition.

### 2.2. Identify What the Viewer Already Knows

A database specialist understands lock waits; a platform-wide on-call engineer may need a brief description and a runbook link. An internal error code familiar to the author may mean nothing to another team.

Use clear names, explicit units, and short notes on what to do when values are abnormal. Do not turn a dashboard into a long document, but keep enough context so someone who did not build it can still use it.

## 3. Create a Specification Before Choosing Widgets

A short design spec for the sample scenario:

```yaml
title: Checkout Operations
primary_audience: Checkout on-call engineer
purpose: Detect impact and narrow the investigation direction
owner: team-commerce
default_scope:
  env: prod
  service: checkout
  region: all
default_timeframe: Last 30 minutes
primary_questions:
  - Are requests failing or slow?
  - Which region or endpoint is affected?
  - When did the symptoms start?
  - Are there related changes or dependencies?
next_actions:
  - Open traces with the same scope and timeframe
  - Open related error logs
  - Open the team's runbook
```

This is a design document, not a schema to import directly via the Datadog API.

Add the data conditions:

| Component | Decision to record |
| --- | --- |
| Request | Counting HTTP requests, transactions, or users? |
| Failure | Which statuses or business outcomes count as errors? |
| Latency | Measured at the client, gateway, service, or full journey? |
| Scope | Which environment, service, region, or endpoint? |
| Time | Default window, timezone, data latency |
| Source | Which metrics, APM stats, or indexed spans/logs? |
| Missing data | Show unknown/no data, or are there valid zero cases? |
| Next investigation | Where do links go and which filters must be preserved? |

If you do not yet know what "failure" means, adding a `status:error` query does not solve the design gap.

## 4. Arrange from Impact to Evidence

A structure for the on-call engineer:

```text
1. Current scope and data status
2. Are users/requests affected?
3. Where is the impact concentrated?
4. How do symptoms change over time?
5. Are there related changes or dependencies?
6. Which resources could explain the symptoms?
7. Where to open evidence and runbooks?
```

There is no need to start with CPU just because it is an available metric. High CPU can accompany valid load; business errors can occur while CPU is normal.

Datadog's dashboard guidelines also emphasize a prioritized overview, grouping related widgets, and readable titles/legends. This is a basis for laying out information, not a requirement that every dashboard look like one template. [Datadog dashboard design guidelines](https://datadoghq.dev/integrations-core/guidelines/dashboards/).

### Learning Layout

```text
┌────────────────────────────────────────────────────────────┐
│ Checkout Operations | env=prod | service=checkout | 30m     │
│ Owner, scope, short failure definition, runbook             │
├──────────────────┬──────────────────┬──────────────────────┤
│ Request volume   │ Failure rate     │ Latency p95          │
│ + short trend    │ + errors/total   │ + unit               │
├────────────────────────────────────────────────────────────┤
│ Requests / failures / latency over the same timeframe       │
├─────────────────────────────┬──────────────────────────────┤
│ Region/endpoint table       │ Deployments and changes      │
│ volume, errors, rate, lat.  │ within relevant scope        │
├─────────────────────────────┴──────────────────────────────┤
│ Dependency latency/errors   │ Capacity and saturation      │
├────────────────────────────────────────────────────────────┤
│ Links: traces | logs | service detail | runbook | notebook  │
└────────────────────────────────────────────────────────────┘
```

This is a wireframe for discussion. Not every system needs the exact same number of boxes or sizes. If a dashboard must be viewed from a distance on a TV, it needs less text and fewer series than an investigation screen on a laptop.

## 5. Turn Questions into Widget Contracts

Each widget should be understood as a measurement with context.

| Question | Suggested widget | Data that must be accurate | Next action |
| --- | --- | --- | --- |
| Is there actual load? | Query Value and timeseries | Request count/rate of the right service | Check traffic drop or data source |
| Are there errors? | Failure rate alongside error count | Numerator/denominator with same scope | Break down by region/endpoint |
| Is it slow? | Latency distribution timeseries | Latency scope and percentile | Open slow traces/dependencies |
| Where is impact concentrated? | Table by region/endpoint | Same group key, volume for context | Select group to investigate |
| What recently changed? | Event overlay or event list | Matching service/env/time | Compare deployments/configs |
| Is there a capacity shortage? | Resource/queue widgets | Resources actually serving the workload | Inspect saturation, scaling, dependencies |
| Is the data fresh? | Freshness/coverage when available | Reliable ingestion signal | Investigate telemetry before concluding |

Datadog provides many widgets and data sources; choose the visualization form based on the question. You can start from a preset and adapt it to the purpose, rather than treating every pre-built widget as mandatory to keep. [Dashboard widgets](https://docs.datadoghq.com/dashboards/widgets/).

### 5.1. Contract for a Specific Widget

```text
Name: Checkout failure rate — selected window
Question: How many requests in scope are considered failed?
Numerator: Number of requests ending in failure per the application contract
Denominator: Total valid requests in the same window
Group: by region when breakdown is needed
Unit: %
Time: window indicated on the widget/dashboard
Missing denominator: insufficient data; do not assume 100% success
Investigation: open the failed request group for the same region/time
```

An internal metric name alone is not enough as a title. Viewers need to know what the number represents.

## 6. Choose Charts Based on Reading Action

### 6.1. Query Value for a Single Aggregated Number

Query Value can display the last value or an aggregated value over the window, such as avg, sum, max, or last depending on configuration. It does not always mean "right now" by default. [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

For example, the same latency series can produce:

```text
Last: value at the latest timestamp with data
Avg: average of points per configuration
Max: peak within the window
Percentile: percentile per supported source/mode
```

Write titles that reflect the reading method:

- "Checkout requests — total in 30m".
- "Checkout latency p95 — selected window".
- "Queue depth — last value".
- "Queue depth — peak in 1h".

Do not use the same title "Queue" for both last and max and expect viewers to tell them apart.

### 6.2. Timeseries for Trends Over Time

Timeseries helps reveal start times, trends, short spikes, and recovery. Datadog performs time rollups; the final point without complete data may be displayed as partial data. [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

When expanding from 15 minutes to 7 days, granularity can change. A short spike may be smoothed out by aggregation. Do not interpret "no spike visible on the weekly chart" as "there was never a spike."

Keep the time axes of charts being compared aligned. If one widget uses a different timeframe, note it explicitly to avoid mistaking correlations.

### 6.3. Table to Compare Multiple Groups

Table fits well when you need to place volume, errors, rate, and latency side by side by region, endpoint, or version.

In Datadog, columns can be queried independently and then joined by group; differing result limits can produce N/A. Check group keys, limits, and the sorting column. [Table Widget](https://docs.datadoghq.com/dashboards/widgets/table/).

An N/A cell does not automatically mean zero. That group may lack data in one query or fall outside the returned result set.

### 6.4. Top List and Heatmap Have Distinct Purposes

Top List helps find the top groups by a selected measure. It does not prove that groups outside the top list are healthy.

Heatmap is useful when you want to see distributions and latency clusters. A single p95 number can hide that a distribution split into two very different clusters.

Do not put many series on one chart just because a query can return them. If viewers have to trace dozens of colors, you may need a table, top N, or separate dashboards.

## 7. Define Metrics Before Writing Queries

Suppose the demo application emits three custom metrics:

```text
shop.checkout.requests    COUNT         completed requests
shop.checkout.failures    COUNT         requests in the failure group
shop.checkout.duration   DISTRIBUTION  duration in seconds
```

These are custom example metric names. They are not built-in Datadog metrics.

Designed tags:

```text
env
service
region
endpoint
version
```

`endpoint` uses a normalized route, such as `/checkout/:id`, rather than paths containing individual order IDs. Per-request identifiers belong in traces or logs as appropriate.

### 7.1. COUNT and RATE Must Be Read Correctly

Example query for throughput:

```text
sum:shop.checkout.requests{$env,$service}.as_rate()
```

Example query for count over the aggregation interval:

```text
sum:shop.checkout.requests{$env,$service}.as_count()
```

The `as_count()` and `as_rate()` modifiers relate to how count/rate are represented over time; use them according to the metric type and how data is actually submitted. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

In a Query Value displaying total requests for the entire window, you must also choose the right time aggregation. A single bucket's count is not automatically the 30-minute total.

### 7.2. Error Rate Needs the Same Request Population

Desired definition:

```text
Failure rate in window
    = 100 × total failure requests in window
            / total requests in the same window
```

The numerator and denominator need the same environment, service, region, timeframe, and exclusion rules. If the numerator is prod-only while the denominator includes staging, the rate will be artificially deflated.

You also need to agree on whether legitimately rejected requests, auth errors, timeouts, or canceled requests belong to the "failure" being protected. Do not let definitions drift silently between dashboards and SLOs.

### 7.3. Do Not Take a Simple Average of Rates

Example in the same window:

| Region | Total requests | Failures | Failure rate |
| --- | --- | --- | --- |
| region-a | 10,000 | 50 | 0.5% |
| region-b | 100 | 20 | 20% |

System-wide rate:

```text
100 × (50 + 20) / (10,000 + 100)
    ≈ 0.693%
```

The simple average of `0.5%` and `20%` is `10.25%`, not the system-wide rate.

At the same time, the system-wide figure of roughly `0.693%` can hide that region-b is failing at 20%. That is why both overview and breakdown are needed.

Tables should include volume and error counts alongside the rate. A group with 1/1 error and a group with 2,000/10,000 errors require different scrutiny depending on impact, and should not be prioritized by percentage alone.

### 7.4. Percentiles Need an Appropriate Data Source

Do not average the p95 across Pods and call it the service-wide p95. To compute a population-wide percentile, you need collection and aggregation that preserve the underlying distribution.

Datadog distribution metrics support percentile calculation over distributed data when the corresponding query configuration is enabled. [Distributions](https://docs.datadoghq.com/metrics/distributions/).

With the example duration metric, an illustrative query:

```text
p95:shop.checkout.duration{$env,$service}
```

Ensure the metric is genuinely a distribution and supports the needed percentile. Do not turn an average gauge into a p95 simply by changing the text in the title.

## 8. Keep Time Semantics Consistent

A dashboard has at least four time layers to understand:

| Layer | Question |
| --- | --- |
| Viewing range | Looking at 30 minutes, 24 hours, or a fixed range? |
| Bucket/rollup | How long an interval does each point represent? |
| Widget aggregation | Is the big number last, sum, avg, max, or percentile? |
| Data freshness | Up to what time does the latest data actually exist? |

UI refresh speed alone does not prove the underlying data updates at the same cadence. Datadog varies refresh rates by timeframe and sharing mode. [Dashboard refresh rate](https://docs.datadoghq.com/dashboards/#refresh-rate).

### 8.1. Global Time vs. Widget-Specific Time

For example, an operations dashboard uses the last 30 minutes while an SLO widget is fixed to 30 days. This can be helpful if stated clearly:

```text
SLO availability — 30 days
Request failure rate — dashboard window
```

Do not make two widgets look like they share the same timeframe and compare them directly.

When investigating an incident, select a fixed range covering before, during, and after the incident. If you leave it on "last 30 minutes" while writing a report, the chart contents will keep sliding over time.

### 8.2. Timezones and Change Timestamps

State the timezone explicitly when coordinating across teams or saving evidence:

```text
09:20 UTC+7: errors started rising
09:16 UTC+7: candidate deployment
09:28 UTC+7: intervention
```

These timestamps are hypothetical data. A deployment occurring before errors creates a hypothesis to investigate; it does not prove causality on its own.

If comparing against the same hour yesterday or last week, consider similarity in traffic, workdays, and timeframes. A holiday may not be an appropriate baseline.

### 8.3. Current State Differs from Window History

A `last` Query Value may already be normal after recovery while the 30-minute total failure rate remains high. The two numbers do not contradict each other if names and timeframes are clear.

Conversely, a good 24-hour average can mask an ongoing incident in the last few minutes. Choose the default timeframe according to the user's decision.

## 9. Template Variables Must Apply to the Right Widgets and Sources

Datadog template variables allow dynamic widget filtering or grouping, setting default values, and saving views. When adding a variable, select the widgets it applies to. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Minimal variable set for the sample lesson:

```text
env      -> default prod
service  -> default checkout
region   -> default all regions to observe
```

Do not put every tag into the header. Each variable should serve a frequent action or narrow an important scope.

### 9.1. Changing a Filter May Not Change Every Widget

A dashboard may contain:

- Metrics using the `service` tag.
- Logs using the same service name.
- Events with incomplete tags.
- Cluster metrics without a service tag.
- Widgets with a fixed timeframe or query.

When changing `service`, know which widgets update and which keep a shared context. If cluster resources are shared across multiple services, you can keep that widget while explicitly noting its scope.

Do not force a filter that does not exist in a source and leave the widget blank without explanation. Nor should a widget keep viewing all of production while its title leads viewers to believe it only shows Checkout.

### 9.2. Variable vs. Variable Value

In metric queries, a variable like `$env` can apply the selected tag. When you need only the value portion for another field, use the appropriate syntax such as `$env.value` depending on the source and feature.

Across multiple sources, test using preview and a known dataset. Do not assume the same variable name automatically translates across every product schema and tag.

### 9.3. Wildcards Are Real Scope

The `*` value usually expands the viewing scope. If an on-call engineer forgets they are looking at all services or all environments, they may read an aggregate number unrelated to the incident.

The header description of the dashboard should reflect the selected scope. Saved views help quickly open a common perspective, but still verify filters when switching to another investigation.

Template variables are a querying tool, not a security boundary. Do not treat a dropdown with only a few values as proof that viewers cannot access other data.

## 10. Combine Metrics, Logs, Traces, and Changes

### 10.1. Each Source Provides a Different Type of Evidence

| Source | Primary value for an operations dashboard |
| --- | --- |
| Metrics | Trends and aggregations per designed definitions |
| APM | Requests, dependencies, and execution structure |
| Logs | Event details, errors, and context |
| RUM | Real user experience within collection scope |
| Synthetic | Test journeys from defined locations and configurations |
| SLO | Service targets with error budgets per definition |
| Events | Deployments, configs, infrastructure changes, or operational milestones |

Do not require every source to return the same count. If logs are filtered or indexed traces only retain a subset of requests, visible record counts can differ from full-population request metrics.

Before combining a ratio from two sources, check whether they share the same units, scope, sampling, retention, and definitions. You can place two sources side by side for investigation, but division requires a valid data relationship.

### 10.2. Overlays Help Form Hypotheses

Timeseries can use event overlays to place change timestamps alongside operational signals. [Timeseries event overlay](https://docs.datadoghq.com/dashboards/widgets/timeseries/#event-overlay).

Example of errors rising after deployment v42:

```text
Observation:
  failure rate increased after the deployment marker.

Hypothesis:
  v42 or an accompanying change may be involved.

Still needed:
  breakdown by version, region, endpoint;
  error traces/logs;
  dependency changes;
  behavior after intervention.
```

Do not rename the chart title to "Deployment caused errors" solely from the proximity of two markers.

### 10.3. Keep Logs on Dashboards Sufficiently Focused

An error log stream can assist with a quick glance at symptoms. However, a large unfiltered or ungrouped log pane can wash away important details and dominate the screen.

Use the dashboard to spot error patterns or a few essential fields, then open Log Explorer for deeper analysis. You do not need to duplicate every investigation detail onto the overview screen.

## 11. Design Paths from Widgets to Action

An operations dashboard should have an investigation path:

```mermaid
flowchart TD
    O["Checkout Overview"]
    G["Affected region/endpoint"]
    T["Related traces and dependencies"]
    L["Error logs in the same scope"]
    I["Infrastructure serving the workload"]
    R["Runbook and owner"]
    N["Notebook capturing investigation"]

    O --> G
    G --> T
    G --> L
    T --> I
    O --> R
    T --> N
    L --> N
```

Datadog context links connect widgets to related pages and can carry filters, selected groups, and timeframes depending on the widget type. [Context Links](https://docs.datadoghq.com/dashboards/guide/context-links/).

When testing links, verify:

- Correct environment and service.
- Correct selected region/endpoint.
- Correct timeframe to investigate.
- No critical filter is dropped.
- Intended users actually have permission to open the target.
- Data exists at the target, or retention/sampling limits are known.

For timeseries, linking from a single point may focus only on that time bucket. If you need before/after context, widen the window intentionally.

Do not use a generic homepage URL for every link. On-call engineers should not have to re-type the entire scope after every screen switch.

### Short Action Notes

A note next to the region table might say:

```text
Prioritize groups with significant failure counts or major impact.
Select the region/endpoint, then open traces and logs for the same timeframe.
If there is no recent data, check telemetry before concluding recovery.
```

Notes guide reading and next steps; they do not replace a full runbook.

## 12. Distinguish Dashboards, Monitors, and Notebooks

### 12.1. Dashboards Are for Visibility and Investigation

Dashboards help explore data, change scopes, and observe relationships. A widget turning red via conditional formatting does not automatically create an on-call operational alert.

### 12.2. Monitors Evaluate and Notify by Rules

Monitors have their own evaluation windows, grouping, No Data conditions, evaluation schedules, and notification policies. Do not assume a chart line crossing a color threshold is equivalent to a monitor being in Alert.

If a dashboard and a monitor share a concept, keep definitions consistent and note differences in timeframe or aggregation. When the two show different results, inspect queries and scopes before assuming one side is wrong.

### 12.3. Notebooks Capture Reasoning and Evidence

Datadog Notebooks combine narrative text with graphs, making them suitable for investigations, runbooks, and postmortems. Graphs can use global time or local time. [Notebooks](https://docs.datadoghq.com/notebooks/).

Example during an incident:

```text
Dashboard:
  detected errors in region-b.

Notebook:
  records incident timeline, scope, hypotheses,
  graphs with fixed timeframes,
  trace/log links, and intervention results.
```

A live dashboard that shifts over time does not preserve the full investigation story on its own. When evidence is needed for a postmortem, keep timestamps, queries, filters, and verifiable conclusions.

Nor does a Notebook guarantee graph contents remain immutable forever. Retention and source data still affect reopening; prepare evidence according to your team's process.

## 13. Design Colors, Axes, and Titles to Prevent Misreading

### 13.1. Colors Must Have Consistent Meaning

If red indicates a state requiring attention, do not randomly use red for a normal service in another chart without a legend.

Do not rely solely on color. Display names, values, units, and states or thresholds where needed. Viewers may use different screens, light/dark modes, or have color vision deficiencies.

A multi-service chart may use consistent colors by group. Conditional formatting uses color by status. Keep these two purposes distinct.

### 13.2. Thresholds Must Match the Displayed Quantity

A failure rate threshold is not automatically a failure count threshold. A threshold on raw values can also differ from autoformatted numbers.

For example, a latency metric stored in seconds:

```text
Raw value: 0.5 seconds
Displayed: 500 ms
```

Conditional formatting rules must follow the unit required by the feature; Datadog Query Value uses the raw value for these rules. [Query Value visual formatting rules](https://docs.datadoghq.com/dashboards/widgets/query_value/#visual-formatting-rules).

Entering `500` when the raw unit is seconds can cause severely wrong coloring.

### 13.3. Axes Must Not Create False Correlations

Placing CPU percentage and latency in milliseconds on the same axis can be confusing. Use separate panels or clearly labeled axes/units.

Autoscaling can also make a small change look huge when the Y-axis is tightly cropped. When comparing multiple panels, check whether they use the same scale.

You do not need to force every axis to start at zero in all situations. What matters is that readers understand the scale and do not use visual differences as false quantitative proof.

### 13.4. Titles Should Include the Reading Method

Examples better than raw metric names:

```text
Checkout requests — req/s
Checkout failures — count in window
Checkout failure rate — % of requests
Checkout latency p95 — ms
Payment dependency latency — p95
Queue depth — last value
```

If a widget is fixed to 30 days or watches only one region, put that into the title or description. Do not force viewers to open the editor just to know what a number says.

## 14. Read Zero, No Data, and Stale Data Differently

| State | Possible meaning | Should not automatically conclude |
| --- | --- | --- |
| Measured zero | Source reported a value of zero | System is healthy in every dimension |
| No Data | No data in scope/query | There are zero failed requests |
| N/A in table | Query/column lacks the matching group | The group's value is zero |
| Stale last point | Source stopped sending or data is delayed | Current state matches the stale point |
| Partial bucket | Aggregation interval is incomplete | Traffic dropped exactly as shown |

For example, request volume disappears and failure rate has no new points. Do not label it "0% failure — healthy." The application may receive no traffic, telemetry may be dropped, or the scope may be wrong.

A failure count source that emits only when errors occur behaves differently from one that emits zeros steadily when there are no errors. Understand the emission contract before filling gaps with zeros.

If applying interpolation or default zero, document the reason and verify the consequences. Turning every gap into zero may make a dashboard look nicer while hiding collection interruptions.

You can add freshness/coverage info if the system has a suitable source. Do not put a static "data fresh" label that is not backed by measurement.

## 15. Validate the Design with Operational Scenarios

Test the dashboard against the tasks viewers must perform, not just whether widgets render.

### Scenario A: Errors in Only One Region

Sample data has region-b failure rate at 20%, other regions lower.

Verify the on-call engineer can:

1. Spot signs of impact from the top page.
2. Locate region-b.
3. See request counts/error counts next to the rate.
4. Open traces/logs for the exact region and time.
5. Not have the small scope masked by a system-wide average.

### Scenario B: Just Recovered from an Incident

The last value is normal, but the 30-minute window still contains errors.

Verify viewers distinguish current vs. historical, can open the trend chart, and do not view the two numbers as contradictory.

### Scenario C: No More Data

Select a scope without data or use a learning environment that stopped emitting metrics.

Verify the dashboard visibly indicates missing data rather than turning every tile green.

### Scenario D: A Widget Missed a Filter

Switch from prod to staging.

Check each widget group, especially events, logs, and shared resource metrics. If a panel stays cluster-wide, it must state its scope accurately.

### Scenario E: Someone Else Uses the Dashboard

Ask someone who did not build the dashboard to complete a task:

```text
Identify the region with issues during 09:15–09:30,
cite evidence, and open a related failed request.
```

Observe where they have to ask questions, misread units, or lose filters. That is data for improving the design.

Do not set an arbitrary time-to-complete threshold and treat it as a universal standard. The goal is to reduce friction and increase accurate decision-making in your team's context.

## 16. Manage Permissions and Dashboard Lifecycle

### 16.1. Owner and Definition Source

Record the owner, purpose, scope, and where to report definition bugs. When services are renamed, tag schemas change, or metrics are replaced, the dashboard needs updating.

Maintain a single source of definitions for key concepts like failure rate. If every dashboard computes it differently without reason, users lose trust.

### 16.2. Edit Permissions Differ from View Permissions

Datadog provides permission settings on dashboards; restricting edit rights does not automatically mean viewers are blocked from seeing content. Verify dashboard view permissions, data permissions, and target link access in your organization's environment. [Dashboard permissions](https://docs.datadoghq.com/dashboards/configure/#permissions).

Template variables do not replace access control. A dashboard showing only one team's service via a default filter is not proof that other teams' data is protected.

### 16.3. External Sharing Is a Separate Decision

Datadog supports ways to share dashboards/graphs externally. When needed, choose a sharing method matching the data and granted permissions. [Dashboard sharing](https://docs.datadoghq.com/dashboards/sharing/).

For this lesson, the task is designing a dashboard; there is no requirement to create public links, send reports, or publish dashboards.

When applying in practice, avoid putting raw logs, customer names, request IDs, or sensitive internal data on screens meant for audiences that do not need them. You can create a suitable summary view instead of sharing the entire investigation page.

### 16.4. Keep Dashboards Usable

A review schedule based on team needs should check:

- Queries and metrics still exist.
- Default scope is still appropriate.
- Owner/runbook are still accurate.
- Links open and preserve context.
- Numbers match current definitions.
- Which question each widget still serves.
- Whether cloned copies have drifted in definition.
- Whether a dashboard change affects other users.

Datadog provides version history in dashboard settings; use change management practices suited to how your organization operates. [Dashboard configuration](https://docs.datadoghq.com/dashboards/configure/).

Do not keep a broken widget forever simply because a template created it. Note that data is unavailable or remove it when it no longer serves the goal.

## 17. Complete Checkout Operations Design Template

| Position | Content | Question answered | Limitations to note |
| --- | --- | --- | --- |
| Header | Owner, env/service/region, timeframe, runbook | What am I viewing and who is responsible? | Current scope |
| Overview 1 | Request volume/rate | Is there load and how is it changing? | Request does not equal user |
| Overview 2 | Failure count/rate | Are requests failing? | Failure definition and denominator |
| Overview 3 | Latency p95 | Is request experience slow? | Measurement point and distribution source |
| Trend | Timeseries with shared timeframe | When did it start, peak, and recover? | Rollup/partial data |
| Breakdown | Table by region/endpoint | Which group is affected? | Volume and top/query limits |
| Changes | Events/deployments | What recently changed? | Correlation is not causality |
| Dependencies | Latency/errors of payment/inventory | Is a dependency involved? | Call scope and sampling |
| Capacity | Queue, CPU/memory, or related signals | Are there signs of saturation? | Shared vs. dedicated resources |
| Investigation | Traces/logs/notebook/runbook links | What to do next? | Permissions and retention |

If a box has no data, do not invent a substitute metric just to fill the layout. Record the telemetry gap and decide whether to add it based on operational value.

The widgets above can start with fewer panels and expand after users validate them. A small dashboard that clearly answers a few questions can be used more often than a large, hard-to-read page.

## 18. Hands-On Exercise: From Questions to Design Spec

### Step 1: Choose the Primary User

Choose an on-call engineer, service owner, or trend viewer. Write down the decision and timeframe to support.

Expected deliverable: a purpose statement specific enough to eliminate unrelated widgets.

### Step 2: Write Questions in Order

For on-call engineers, start with impact, scope, timing, and investigation direction. For trend viewers, start with service targets and changes over time.

Expected deliverable: a prioritized list, not a list of available metrics.

### Step 3: Build Widget Contracts

For each question, record source, query scope, unit, aggregation, timeframe, how to read missing data, and next action.

Choose at least one rate and verify numerator/denominator manually using sample data.

### Step 4: Choose Layout and Filters

Draw a wireframe; set default scope/time. Specify which widgets use their own timeframe or scope.

Expected deliverable: a design spec that others can understand without opening the Datadog editor.

### Step 5: Apply in Datadog in a Learning Environment

Create a dashboard or clone a suitable preset, selecting sources and widgets per the design. Cross-check metric metadata and queries in the editor.

Dashboard creation starts from naming and choosing a layout in Datadog. [Dashboards: get started](https://docs.datadoghq.com/dashboards/#get-started).

Do not treat a successful clone as a finished design. Adjust it to answer the user's exact questions.

### Step 6: Test Three Data States

Use normal data, abnormal data, and no data. Change template variables and timeframes to spot widgets with wrong scopes or aggregations.

Verify that a drilldown actually preserves the right context.

### Step 7: Test with a Dashboard User

Assign a specific scenario. Note where they spend extra time or draw wrong conclusions. Revise titles, structure, and links based on observations.

### Self-Check Questions

- Which decision must a dashboard support before choosing widgets?
- Why might on-call engineers and trend viewers need different dashboards?
- Is Query Value showing last or a window-wide aggregation?
- Why can averaging error rates across regions be wrong?
- Why shouldn't you average Pod p95 values to get service p95?
- Which widgets keep their own scope when changing service or env?
- Should a metric with no data be turned into zero in this case?
- How can a good overall number hide errors in a small group?
- What does a deployment event near a spike tell you, and what does it not tell you?
- Do links from the dashboard preserve the right time/filters when opening traces and logs?
- When should an investigation move to a Notebook?
- Does red color on a dashboard automatically create an operational on-call alert?
- Are template filters an access-control mechanism?
- Who is responsible when a dashboard's metrics or definitions change?

An operations dashboard is valuable when viewers understand the exact scope, recognize impact, and can proceed to evidence. Designing around questions and target audiences turns metrics, logs, traces, and system changes into a verifiable decision-making flow.
