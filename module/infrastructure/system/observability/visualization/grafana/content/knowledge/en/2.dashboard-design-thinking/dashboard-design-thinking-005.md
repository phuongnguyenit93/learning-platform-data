# Translating Operational Questions into Queries and Visualizations

## 1. Dashboards Start with a Decision, Not a Chart

In system operations, a question typically comes before an engineer opens Grafana: **"Are users experiencing an issue?"**, **"Why is checkout slow?"**, **"Which service is affected?"**, or **"Did the new deployment raise the error rate?"**

Starting with "add CPU, RAM, and request count charts" easily turns a dashboard into a collection of pretty visuals that fail to drive action. A more effective approach is identifying **what decision the viewer needs to make**, then sequentially choosing signals, defining measurements, writing queries, and selecting visualizations.

In the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module, we design dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources. Grafana provides panels, Explore, variables, transformations, and cross-signal links so operators can move from an anomaly indicator to detailed evidence. Permissions and provisioning keep those views maintainable in daily operations.

A good dashboard lets viewers answer three things:

1. **What is happening?** Are errors, slowness, overload, or missing data crossing acceptable levels?
2. **Where is the impact, and since when?** Which service, API route, cluster, environment, and time range are involved?
3. **What should happen next?** Monitor, dig deeper in Explore, inspect logs/traces, check recent changes, or escalate to the owning team?

For example, "Is the system okay?" is too broad to translate directly into a query. A sharper version is: **"Over the last 30 minutes, did the production checkout service exceed 1% HTTP 5xx or 800 ms p95 latency while traffic remained normal?"** The second version defines the subject, window, metrics, illustrative thresholds, and an interpretation rule.

> **Core rule:** Every panel must map to an operational question. Viewers should understand what the panel measures, in what unit, over what scope, and what action the result triggers.

## 2. Workflow for Turning a Question into a Useful Panel

Use the following design chain to avoid having many charts without actionable conclusions:

```mermaid
flowchart LR
    Q["Operational question"] --> D["Decision or action to support"]
    D --> S["Signal and measurement definition"]
    S --> G["Scope, time window, grouping labels"]
    G --> R["Data query"]
    R --> V["Panel type, units, thresholds"]
    V --> C["Validation and investigation links"]
    C --> Q
```

| Step | What to define | Example for checkout |
| --- | --- | --- |
| **Question** | What does the on-call engineer need to know? | "Are customers hitting payment errors?" |
| **Decision** | What action can the result trigger? | Investigate immediately when error ratio spikes significantly |
| **Signal** | Are metrics, logs, or traces best suited? | HTTP 5xx / total requests from metrics |
| **Scope** | Which service, environment, route, and time window? | `service=checkout`, `environment=prod`, 30 minutes |
| **Query** | Which calculation does the source provide? | Sum of 5xx rate divided by total request rate |
| **Presentation** | Compare trends or read a current value? | Time series + current-status stat, unit % |
| **Next investigation** | If abnormal, what should open next? | Loki logs, Tempo traces, dependency dashboard |

These steps establish a **semantic contract**: a panel must have a clear measurement definition. If a panel is titled "Error rate" while actually showing *number of log lines containing the word error per minute*, that is a different measurement from *HTTP 5xx ratio over total requests*. Title and calculation must match.

### 2.1. Classifying Questions to Select Signals

| Question category | Example | Starting signal | Priority presentation |
| --- | --- | --- | --- |
| **Detection** | "Are errors spiking abnormally?" | Metrics: request rate, error rate, latency | Time series over the same time window |
| **Impact sizing** | "Which routes are affected?" | Metrics grouped by route, service | Ranked table or grouped time series |
| **Localization** | "Which step is latency concentrated in?" | Traces and dependency metrics | Trace waterfall, grouped charts |
| **Event explanation** | "Are timeouts coinciding with the error spike?" | Logs and trace IDs | Logs in Explore or event table |
| **Change verification** | "Did behavior change after the deploy?" | Before/after metrics, deploy markers, logs | Time series with annotations and matched conditions |
| **Capacity headroom** | "Is the system nearing overload?" | In-flight requests, queue depth, CPU, connection pools | Contextual gauge, time series |

No single signal answers every question definitively. Metrics suit **quantifying trends and scale**; logs show **specific events and messages**; traces show **a request's path and step durations**. Two charts rising together at one timestamp is not yet enough to conclude causation.

### 2.2. Lock Scope Before Writing Queries

A syntactically valid query can miss the mark if scope is missing:

- **Subject:** API, service, business flow, or infrastructure?
- **Environment:** production, staging, or development?
- **Time range:** last 5 minutes for immediate triage or 7 days for trend analysis?
- **Comparison grouping:** whole service aggregate or split by route, instance, cluster?
- **Error semantics:** HTTP 5xx, business failures, or dependency errors? These can be three distinct definitions.
- **Thresholds and action criteria:** what does a 1% error rate mean at current traffic, and has the team agreed on that threshold?

Document these details in the panel title, panel description, or dashboard metadata rather than making viewers guess.

## 3. Sample Data: A Checkout Service with Three Signals

Suppose the storefront system collects the following signals:

| Source | Illustrative data | Key fields/labels |
| --- | --- | --- |
| **Prometheus** | `http_server_requests_total` (counter) | `service`, `environment`, `route`, `status_code` |
| **Prometheus** | `http_server_request_duration_seconds_bucket` (classic histogram) | `service`, `environment`, `route`, `le` |
| **Prometheus** | `http_server_requests_in_flight` (gauge) | `service`, `environment`, `instance` |
| **Loki** | Checkout application logs, including `timeout` errors | Labels `service`, `environment`; content fields such as `trace_id` |
| **Tempo** | Traces of a transaction crossing checkout, payment, database | Span/resource attributes, duration, trace ID |

This is a **hypothetical data model for the lesson**, not a metric set guaranteed to exist in every system. Metric and label names vary by framework, exporter, and instrumentation; verify against actual data using the query editor and Explore before copying queries.

Examples assume:

- Grafana variable `$environment` holds a single value (e.g., `prod`).
- Variable `$service` supports multi-select; PromQL/LogQL expressions use regex matching `service=~"${service:regex}"` to support that selection.
- Grafana macro `$__rate_interval` chooses a `rate()` window suited to Prometheus metric charts given current config and resolution. Changing the dashboard time range can change the rate window.

Metrics and logs labels should be standardized or follow explicit mapping rules. Never assume Loki has a `service` label just because Prometheus does.

## 4. Question → PromQL Query → Presentation Choice

### 4.1. "How Many Requests per Second Is Checkout Receiving?"

`http_server_requests_total` is a **counter**: its value increases monotonically with requests and may reset on process restart. To view throughput (RPS), compute growth rate over time:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

**Recommended panel:** time series, Y-axis labeled **requests/s**. When viewing multiple services, each series represents a `service`. A Stat panel showing the current value can add a quick glance, but should not replace the trend line.

**How to read:** a sudden RPS drop can stem from genuine traffic decline, upstream failure to send requests, or lost instrumentation data. Rising RPS alone does not prove overload; cross-check latency, errors, and resources.

### 4.2. "What Percentage of Requests Return HTTP 5xx?"

An error ratio needs a matching **denominator**. When both numerator and denominator measure request rates over the same scope and window:

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}",
      status_code=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

**Recommended panel:** time series with unit **Percent (0–100)** because the expression already multiplies by 100. You can add a Stat for the current value and an illustrative 1% threshold line, though **real thresholds must come from service SLOs or operational standards**.

**What to verify:** if traffic is zero, the denominator is 0; if no error series exists, the result may be absent rather than showing `0%`. Handle `No data` consistently with how Prometheus emits series; do not force missing data into "0% errors." If the metric counts only a subset of requests or `status_code` is incomplete, the resulting ratio is unreliable.

Filtering HTTP 5xx only is the **example server-error definition**. An organization may include business errors or another set of status codes; definitions should be agreed upon before building dashboards.

### 4.3. "Is Latency of the Slowest Request Cohort Rising?"

Average latency can hide slow user experiences. The **p95** quantile estimates the value below which roughly 95% of observations fall. For a **classic histogram** with `_bucket` metrics:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment="$environment",
        service=~"${service:regex}"
      }[$__rate_interval]
    )
  )
)
```

**Recommended panel:** time series with unit **seconds** when the metric is recorded in seconds, or milliseconds after an explicit unit conversion. If targeting p95 under 800 ms, set the threshold consistently with the query unit: **0.8 seconds**.

Key point: do not take the **average of per-instance p95 values** to infer service-wide p95. In the histogram example, sum bucket rates by `le` first and then compute the quantile with `histogram_quantile()`. If the system uses **native histograms** or another metric type, syntax and aggregation differ.

To see which routes are slow, include the `route` label in grouping:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment="$environment",
        service="checkout"
      }[$__rate_interval]
    )
  )
)
```

**Suitable secondary panel:** a table of routes by p95 latency, or a time series limited to a few key routes. Filter out very low-traffic routes because quantiles on sparse observations fluctuate widely.

### 4.4. "Is the Service Bottlenecked?"

If the application emits a gauge counting active in-flight requests:

```promql
sum by (service) (
  http_server_requests_in_flight{
    environment="$environment",
    service=~"${service:regex}"
  }
)
```

**Recommended panel:** time series or Stat with trend. The unit is **requests** (concurrent requests in flight), not requests/s. Rising values alongside rising p95 can suggest contention, though timeouts, connection pools, or queue depth still need checking.

Summing a gauge across instances is valid when each instance counts only its own requests without overlap. Never assume every gauge can be summed or call every high value "overload."

## 5. Investigation Question → LogQL and TraceQL → Appropriate View

Metrics typically show **scale and timing**, whereas inspecting concrete events may require switching to logs or traces.

### 5.1. "During the Error Spike, Which Timeouts Is Checkout Reporting?"

With Loki, if logs carry appropriate labels, filter lines containing `timeout`:

```logql
{environment="$environment", service=~"${service:regex}"}
  |= "timeout"
```

**Presentation:** open in **Explore** to read individual log lines over time, filter detailed fields, and preserve investigation context. A Logs panel on a dashboard can help on-call status, but should not crowd out overview metrics when viewers only need health vs. degradation status.

To observe **how often timeout messages appear per 5-minute window**:

```logql
sum by (service) (
  count_over_time(
    {environment="$environment", service=~"${service:regex}"}
      |= "timeout" [5m]
  )
)
```

This counts **matching log lines**, not automatically failed requests. One request may emit multiple logs or none; log volume also reflects logging and ingestion policies.

### 5.2. "At Which Step Is a Checkout Request Slow?"

With Tempo and corresponding TraceQL support, find traces with a `checkout` span exceeding 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

**Presentation:** inspect results in Explore, then open the **trace waterfall** to examine span order, durations, parent/child relationships, and involved services. Understand that this query filters spans matching the predicate; it does not compute service-wide p95. Trace analysis depends on instrumentation, sampling, and span completeness.

If logs contain `trace_id` and data links are properly configured, a timeout log line can jump straight to the matching trace. From metrics to logs, links can pass service, environment, and time range. **Links are not guaranteed to work automatically** if labels, trace IDs, or data source configurations are misaligned.

### 5.3. Choosing Panels by Data Shape

| What you want to know | Panel / view type to pick | Why |
| --- | --- | --- |
| Trends of errors, latency, traffic | **Time series** | Reveals onset timing and fluctuations |
| Current value of an SLI | **Stat** | Quick status scan, but needs time context |
| Which route or instance stands out | **Table** | Compare, sort, and link to details |
| Latency distribution and tail when data supports it | **Histogram/heatmap** | Reveals distribution shape rather than just average |
| Specific error events | **Logs/Explore** | Preserves timestamps and event payloads |
| Execution path of one request | **Trace waterfall/Explore** | Analyzes spans and dependencies |

Choosing a chart before understanding the data type leads to semantic errors: e.g., showing a cumulative counter in a Stat titled "current requests" does not express traffic/sec; showing total timeout log count as a percentage without total requests does not express error rate.

## 6. Laying Out a Dashboard Along the Investigation Sequence

Suppose a dashboard is named **Checkout — Operational Overview**. An effective layout for an on-call responder looks like:

```mermaid
flowchart TD
    A["Global filters<br/>Environment · Service · Time range"]
    B["Tier 1: Detection<br/>RPS · Error rate · p95 latency · Saturation"]
    C["Tier 2: Scoping<br/>Top routes · Instance/cluster breakdown"]
    D["Tier 3: Investigation<br/>Timeout logs · Trace links · Dependency dashboards"]
    E["Action<br/>Open Explore · Check deploys · Coordinate response"]
    A --> B --> C --> D --> E
```

### 6.1. Top Tier: Indicators That Surface Problems

Place **request rate, error rate, p95 latency, and saturation** in the most visible area. These panels should:

- Share the **same time range** and environment filter to prevent mismatched comparisons.
- Label units clearly: `requests/s`, `%`, `ms` or `seconds`, `requests in flight`.
- Include scope in titles, e.g., "Checkout p95 latency — production."
- Show trends before and during the suspected incident; a single current number does not reveal when the anomaly began.
- Use agreed-upon thresholds rather than picking red or green simply because values look large or small.

### 6.2. Middle Tier: Breakdown Along a Meaningful Dimension

When overall error rate rises, investigators typically ask "Where did it rise?" Break down by **route**, **cluster**, **instance**, or **service** depending on the question. Prioritize a few meaningful labels per view instead of overlapping too many lines.

For instance, two routes may have similar p95 while one receives 10,000 requests/min and the other receives only a few requests/min. A "Top slow routes" table should pair traffic and sample count, avoiding priority calls based on an uncontextualized quantile.

Avoid dynamic labels like user ID, request ID, or raw URLs containing IDs that spawn a separate metric series per request; high cardinality inflates storage and query load. For APIs, use **normalized routes** like `/orders/{id}` instead of raw paths.

### 6.3. Bottom Tier: Paths from Clues to Evidence

A useful panel needs an **investigation destination**:

- From "Error rate," open Loki Explore with matching service, environment, and time range.
- From a slow-routes table, open a route detail dashboard or per-route latency query.
- From logs containing a trace ID, open the trace in Tempo if data and links are configured.
- From an error spike after a deploy, inspect version-change annotations and compare equivalent time windows.

Data links and dashboard links preserve variables and time ranges across views. Test links on a real case; **a link that opens the right page while dropping service or time context still fails investigation needs**.

## 7. Variables, Transformations, and Comparison Scoping

### 7.1. Variables for Dashboard Reuse

A multi-service dashboard can declare variables such as:

| Variable | Usage pattern | Intended effect |
| --- | --- | --- |
| `$environment` | Single environment select | Never mix production and staging data |
| `$service` | Single or multi-service select | Compare services or focus on checkout |
| `$cluster` | Single cluster select if labeled | Isolate errors by deployment zone |
| `$route` | Select normalized route | Investigate a problematic endpoint |

For multi-select variables, use the appropriate query matcher (such as regex matchers in PromQL/LogQL). With an "All" option, verify the interpolated string and returned series count. Just because a dashboard can display every service does not mean plotting hundreds of lines in one panel is useful.

**Variables are not an access-control mechanism.** Hiding production from a dropdown does not prevent users from querying production data. Permissions must be enforced in Grafana and, where needed, at the data source.

### 7.2. Transformations for Readability

Suppose a table returns cryptic technical columns. Supported transformations can rename fields, filter columns, reorder fields, compute derived fields, or merge results within the capabilities of your Grafana version.

Example: a "Top routes" table returns `route`, `rps`, `error_rate_pct`, and `p95_seconds`. Display labels can be renamed to "API Route", "Requests/s", "Errors (%)", and "p95 (s)", then sorted by investigation criteria.

Transformations are **post-query display processing**; they do not fix data in Prometheus/Loki/Tempo. If "error rate" is misdefined in the query, recoloring or renaming columns will not fix the semantic bug. Significant aggregations should be expressed cleanly in the source query with verified output units.

## 8. Sample Scenario: From "Checkout Is Slow" to an Action Decision

The scenario below is **hypothetical for practice**, not a record of a real incident.

**Context:** At 14:10, support reports many users experiencing slow checkouts. Operations opens the dashboard, selects `environment=prod`, `service=checkout`, and sets time range 13:40–14:15.

| Observation | Data to check | Careful interpretation | Next step |
| --- | --- | --- | --- |
| p95 rose from ~300 ms to 1.2 s | p95 latency panel | Tail latency degraded | Compare against RPS, error rate, and routes |
| RPS roughly steady | requests/s panel | Unlikely explained by sudden traffic spike alone | Inspect dependencies and saturation |
| 5xx rate rose to 2.5% | Error rate panel | Concurrent server errors | Split by route or service |
| `POST /checkout` concentrates errors | Breakdown table | Impact scope narrowed | Open checkout/payment logs |
| Logs show `payment upstream timeout` | Loki in Explore | Related timeout events exist | Follow trace ID to Tempo |
| Several traces show long payment call spans | Tempo trace waterfall | Some requests stall talking to payment | Cross-check payment metrics, logs, and status |

Reasonable conclusion at this stage: **checkout is clearly degraded during the window, and the payment dependency is an evidence-backed investigation direction**. There is not yet enough evidence to declare root cause in database, network, or the new deploy. Verify with payment telemetry, system change timestamps, and multiple representative observations.

To avoid recreating queries every shift, improve the dashboard by adding a route breakdown, a Loki link, and a brief note: "When p95 and error rate rise together, where to check first?" This turns recurring operational questions into reusable UI.

## 9. Common Design Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Panel titled "System Health" plotting only CPU | Low CPU does not guarantee user requests succeed | Prioritize user-facing metrics: traffic, errors, latency |
| Plotting cumulative counter as rate | Time fluctuations are misread | Use `rate()` or an appropriate metric-type calculation |
| "Error rate" is actually count of logs containing `error` | Confuses message count with failed request ratio | Define numerator, denominator, and counting source |
| Directly summing or averaging p95 values | Statistically invalid aggregated quantile | Compute from histograms/observations over target scope |
| Y-axis missing unit or mismatched unit | 0.8 s misread as 0.8 ms | Set explicit units and align conversions |
| Seeing `No data` and interpreting as "0 errors" | Hides dead exporters or data sources | Check source health, traffic, and series existence |
| Crowding all routes/instances onto one dense chart | Hard to spot actionable trends | Pick contextual top-N, split groups, or use tables |
| Comparing panels with mismatched time ranges | Temporal relationships misread | Synchronize filters and time range |
| Explore links drop environment/service | Context lost, longer investigation | Forward or map matching variables and time range |
| Red thresholds picked by intuition | Noisy alerts and eroded trust | Agree on SLIs/SLOs, window length, and evaluation rules |

One extra note: charts using `rate()` need enough samples inside the lookback window. If the window is too short relative to the scrape interval, data turns sparse or noisy; if too long, a brief incident spike gets smoothed out. `$__rate_interval` helps pick an interval suited to the chart, though operators still need to understand desired responsiveness.

## 10. Correctness Check Before Sharing a Dashboard

A dashboard does not need many panels to be complete. An initial dashboard can be self-reviewed with concrete questions:

1. **Purpose:** Can someone who did not build the dashboard read the title and know which decision it supports?
2. **Definition:** For every ratio, are numerator, denominator, unit, and filter scope explicit?
3. **Data sources:** Do the metrics/logs/traces actually exist with those exact names and labels?
4. **Queries:** Do panel values match re-running the query in Explore at the same time and filters?
5. **Edge cases:** When traffic is 0, a service stops emitting data, or only a few requests arrive, could the UI mislead viewers?
6. **Presentation:** Do time series show trends, are tables sorted by the target question, and are colors and units consistent?
7. **Investigation:** From an abnormal panel, can viewers open logs/traces for the exact service and time range?
8. **Sharing and operations:** Do intended viewers have appropriate access; can the dashboard/data sources be managed and reproduced via provisioning?

Never use dashboard edit permissions as a substitute for data-source access controls. When sharing dashboards across teams, check RBAC, data source access, and sensitive info that labels or logs might expose. Putting dashboard definitions under provisioning or version control also prevents divergent metric definitions across environments.

## 11. Thinking Practice: Designing the First Four Panels

Suppose you are tasked with a minimal dashboard for the **checkout API**. The operational requirement is: "Within 5 minutes, on-call needs to know whether checkout is degraded, where the impact is, and which data to open to investigate."

A starting design could be:

| Order | Panel | Specific question | Query / source | Action on anomaly |
| --- | --- | --- | --- | --- |
| 1 | **Checkout requests/s** | "Did traffic change sharply?" | PromQL `rate(requests_total)` | Check traffic shifts, upstreams, exporters |
| 2 | **Checkout HTTP 5xx (%)** | "How many requests fail on the server?" | PromQL 5xx rate / total rate | Open route breakdown, check Loki |
| 3 | **Checkout latency p95** | "Are slow requests getting worse?" | PromQL `histogram_quantile()` | Open slow routes and matching traces |
| 4 | **Checkout requests in flight** | "Are active requests piling up?" | Prometheus gauge | Compare with queues, pools, latency, dependencies |

Once the four panels are in place, add environment and service variables plus links to Explore. When real operations reveal the need to inspect which routes fail or which dependencies lag, add a selective breakdown table. For every addition, answer: **"Where does this panel make on-call decisions faster and more accurate?"**

## 12. Method Recap

Grafana dashboard design thinking is **turning operational questions into measurement definitions, clearly scoped queries, and action-guiding visualizations**. Metrics in Prometheus detect, compare, and quantify; logs in Loki inspect events; traces in Tempo analyze request paths. Grafana ties these views together via panels, Explore, variables, transformations, and data links.

Before adding a panel, ask: **"Looking at this result, will the on-call engineer know what is happening, whether the evidence is trustworthy, and what the next investigative step is?"** If the answer is unclear, refine the question and measurement before adjusting colors or layout.
