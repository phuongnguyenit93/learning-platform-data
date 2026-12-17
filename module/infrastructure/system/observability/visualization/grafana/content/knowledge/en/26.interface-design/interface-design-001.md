# Naming Dashboards and Panel Titles as Clear Questions

## 1. The Goal of a Name on a Grafana Dashboard

During an incident, on-call engineers do not have much time to guess what charts mean. A dashboard named `Production` with panels called `CPU`, `Error`, and `Latency` may contain accurate data and still be hard to use: **CPU of which component? Is Error an error log or HTTP 5xx? Is Latency calculated as mean or p95?** Viewers have to open each query just to find the answer.

In contrast, a dashboard titled **“Checkout – Transaction Health – Production”** with panels such as **“What percentage of checkout requests return HTTP 5xx?”**, **“Is p95 checkout processing time increasing or decreasing?”**, and **“Which downstream dependency takes the most time in slow traces?”** helps users know what they are looking at before analyzing the numbers.

Names and titles are not merely decorative. They are an **interpretation contract between the dashboard designer and the user**: clearly stating scope, question, data type, and expected investigation action.

This lesson belongs to the **Interface Design** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Distinguish the roles of **dashboard title**, **row title**, **panel title**, **legend**, **field name**, and **panel description**.
2. Name dashboards to convey **target subject, purpose, and usage scope** without being wordy.
3. Write panel titles as a **clear question that can be answered from the query and visualization**.
4. Identify elements that must be stated explicitly when needed: subject, signal type, calculation, unit, time range, threshold, and scope.
5. Avoid misleading titles such as “Error rate” for a log line count, “Latency” for CPU time, or “Current” for a historical aggregated value.
6. Use Grafana variables in titles and queries appropriately with Multi-value, All, repeated panels, and version-specific interpolation behavior.
7. Coordinate title, legend, panel description, data links, dashboard tags, and folders to support metrics–logs–traces investigation.
8. Verify No data cases, time range, query transformations, permissions, and dashboard provisioning before publishing.

> **Core Rule:** The dashboard answers **“What are we monitoring/investigating?”**; each panel answers **“Which specific question within that goal?”**. If a title cannot be verified against the query and data, fix either the title or the query.

## 2. Distinguishing Naming Layers in Grafana

| Component | Answers | Should Contain | Should Not Be Used To |
|---|---|---|---|
| **Dashboard title** | What goal and which system does this dashboard serve? | Domain/service, use case, environment if fixed | Explain every panel in detail |
| **Row title** | Which investigation phase does this group of questions belong to? | Service health, traffic, dependencies, logs, traces | Replace specific panel titles |
| **Panel title** | What exact question does this panel answer? | Metric/log/trace concept, scope, calculation, or key condition | Contain every technical condition and the entire PromQL expression |
| **Legend / series name** | Which object does each line/bar represent? | Service, route, instance, status, or short series name | Repeat the entire question |
| **Field display name** | What does this metric field/value mean? | Short label, with unit if needed | Change the meaning of the source value |
| **Panel description** | What does the query measure, what are its caveats, and how should it be acted upon? | Definition, source, formula, sampling, thresholds, links | Hide essential definitions that the title misleads about |
| **Folder / tags** | How is the dashboard found, authorized, and categorized? | Operations group, application, team, topic | Act as a security boundary if permissions are unconfigured |

### 2.1. Dashboard Title Defines the Overall Context

A dashboard name should help an on-call engineer pick the **right dashboard in search results** without having to open each page one by one.

- Good: **Checkout – Transaction Reliability – Production**.
- Good: **Kubernetes Platform – Cluster Resources – Production**.
- Good: **API Gateway – HTTP 5xx Investigation**.
- Unclear: **Main**, **Overview**, **Metrics**, **Dashboard New**, **Prod**.

It is not mandatory for every dashboard title to include service, team, environment, and version. Only include information that **distinguishes the dashboard from other dashboards**. For dashboards with an environment variable selector, the title may omit a fixed “Production” suffix; make it clear that the scope is dynamically selected.

### 2.2. Panel Titles Should Answer a Question, Not Just State a Metric Name

| Vague Title | Clearer Question | Why It Is Better |
|---|---|---|
| `Requests` | **How is request rate per second changing?** | Specifies rate, avoiding confusion with total count |
| `Errors` | **What % of requests return HTTP 5xx?** | Specifies ratio, denominator, and condition |
| `Latency` | **Is p95 response time exceeding 500 ms?** | Specifies percentile, unit, and threshold |
| `CPU` | **How many CPU cores is each pod using?** | Specifies target subject and unit |
| `Logs` | **Which timeout logs appeared in the last 15 minutes?** | Specifies search target and time window |
| `Traces` | **In which span are slow checkout requests spending time?** | Specifies the drilldown goal |
| `Memory` | **Is pod working set memory increasing?** | Specifies the exact memory type |

Not every panel requires a question mark if a team has a different convention. What is mandatory is that **the title contains an answerable question**, without needing to be an overly long sentence.

### 2.3. Row Titles Organize the Reading Journey

Rows can use short names: **SLI Overview**, **Traffic and Errors**, **Latency and Dependencies**, **Logs**, **Traces**, **Resources and Capacity**. A row groups a set of questions; panels underneath still need clear titles on their own, especially when shared by link or reused as library panels.

## 3. A Formula for Designing Panel Questions

A panel title can be constructed following this pattern:

**[Which subject] + [which quantity/event] + [which calculation or interpretation] + [necessary scope/condition] + [time window if important]?**

Example:

> **What is the HTTP 5xx ratio of checkout over a 5-minute window?**

In this question:

- Subject: checkout service;
- Quantity: HTTP 5xx;
- Calculation: **ratio** over total requests;
- Scope: environment as selected on the dashboard or explicitly stated;
- Window: 5 minutes;
- Unit: **%**.

It is not necessary to put every detail into the title. When multiple panels share the same scope, service/environment can be stated in the dashboard title and variables, putting only **quantity, calculation, and question** in the panel title. Information not required for immediate decision-making goes into the description.

### 3.1. Six Check Questions Before Writing a Title

1. **Who needs to read it?** On-call SRE, application engineer, platform team, or product manager?
2. **What decision are they reading it to make?** Detect errors, localize root cause, compare variants, or confirm recovery?
3. **What is the subject?** Cluster, namespace, service, route, instance, pod, user journey?
4. **What is the data actually?** Metrics, log line count, found traces, exemplars, or profile samples?
5. **What is the calculation?** Sum, rate, average, p95, ratio, latest value, or event list?
6. **What context cannot be omitted?** 5-minute rolling window, dashboard time range, unit, SLO threshold, production/staging?

### 3.2. The Question Must Match One Result Type

| Question Type | Typically Suitable Panel | Example |
|---|---|---|
| “How much is it right now?” | Stat, Gauge (when thresholds are meaningful) | How many pods are currently Ready? |
| “How is it changing over time?” | Time series | How is request/s rate fluctuating? |
| “Which group has the most?” | Bar chart, Table | Which route generates the most HTTP 5xx? |
| “Which events occurred?” | Logs, Table | What are the recent timeout log lines? |
| “Where is this request slow?” | Trace waterfall / Explore link | Which span takes the longest in the trace? |
| “Which components are related?” | Node Graph / Service Graph when data exists | Which services does checkout depend on? |
| “Is it exceeding the target?” | Stat, Time series with threshold | Is p95 exceeding 500 ms? |

**If the question cannot be answered from that data shape, the panel is serving the wrong purpose.** For example, a single Stat displaying the “latest” p95 does not prove p95 is *continuously increasing*. To answer a trend question, use a Time series or change the question.

## 4. From Dashboard Name to Question Map

A dashboard can be built from questions following the sequence **detect → localize → explain → act**.

```mermaid
flowchart TD
    A[Dashboard: Checkout - Transaction Reliability]
    B[Detect<br/>Are errors and latency abnormal?]
    C[Localize<br/>Which service/route/pod is affected?]
    D[Explain<br/>What do logs and traces show?]
    E[Act<br/>Has it recovered after the change?]
    A --> B --> C --> D --> E
```

For example, a dashboard titled **“Checkout – Error and Latency Investigation”** may contain:

| Stage | Question-Based Panel Title | Data Source |
|---|---|---|
| Detect | What % of checkout requests return 5xx? | Prometheus |
| Detect | Is checkout p95 exceeding 500 ms? | Prometheus |
| Localize | Which route has the highest error ratio? | Prometheus |
| Localize | Which pod consumes the most CPU? | Prometheus |
| Explain | Which checkout error logs newly appeared? | Loki |
| Explain | Which dependency do error traces concentrate on? | Tempo / Service Graph if supported |
| Verify | Has the 5xx ratio returned to baseline after deployment? | Prometheus + annotation |

Each question should lead to **a cognitive action**: check health, compare, open Explore, open a trace, or evaluate recovery. Do not create multiple panels asking the same question simply because different chart types are available.

## 5. Naming Dashboards: Easy to Find Without Misleading

### 5.1. Recommended Naming Patterns

Choose one consistent pattern suited to the organization:

- **[System/service] – [observability goal] – [fixed environment]**.
- **[System/service] – [investigation scenario]**.
- **[Domain] – [operations team] – [perspective]**.

Examples:

| Scenario | Suitable Name |
|---|---|
| Dashboard for production on-call of checkout | **Checkout – Transaction Health – Production** |
| Dashboard serving multiple environments via variable | **Checkout – Transaction Health** |
| Dashboard opened when HTTP 5xx spikes | **API Gateway – HTTP Error Investigation** |
| Kubernetes operations dashboard | **Kubernetes – Cluster Resources and Availability** |
| Dashboard for deployment review | **Checkout – Pre- vs Post-Deployment Comparison** |

### 5.2. Distinguishing Title from Folder, Tags, and UID

In Grafana:

- **Dashboard title** is the display name shown to users;
- **Folder** groups dashboards and may relate to permissions;
- **Tags** assist searching/categorization (e.g., `observability`, `checkout`, `sre`);
- **Dashboard UID** is a durable identifier used in URLs/provisioning/APIs;
- **Slug in URL** usually reflects a readable form of the title and should not be used as an identity key.

Changing the title may require readers to relearn the name, but do not change the UID arbitrarily: links/bookmarks, APIs, provisioning, and cross-dashboard links may rely on the UID. Do not solve a naming issue by creating a brand-new dashboard with a different UID when only the title needs editing.

### 5.3. Duplicate Names and Internal Jargon

Avoid having two dashboards in the same scope with the same name such as `Service Overview`. When splitting by audience or environment, put the distinction in the title, folder, or tags consistently. Avoid using internal project codenames that new on-call engineers do not recognize; if a codename exists, include the recognized system name.

### 5.4. Do Not Stuff Metadata into the Title

A name like **“Prod – ap-southeast-1 – cluster-a – team-payments – checkout – v2.8 – requests – errors – latency – CPU – dashboard”** is too long. Put environment/cluster/version into variables, tags, or description when users can switch them; only include a field in the title when it distinguishes the dashboard or indicates a fixed scope.

## 6. Titling Metrics Panels: Right Calculation, Unit, and Time

### 6.1. Counter, Rate, and Increase

A counter metric increments on events, such as `http_requests_total`. Three different questions:

| Data from Query | Accurate Title | Unsuitable Title |
|---|---|---|
| Raw counter | What is the total HTTP requests counter at the measurement time? | Requests/s |
| `rate(counter[5m])` | What is the average request rate per second over a 5-minute window? | Total requests in 5 minutes |
| `increase(counter[5m])` | Approximately how many requests occurred in 5 minutes? | Requests/s |

`rate` is speed per unit of time; `increase` estimates the increase over an interval. If the title says “total requests” while the query uses `rate`, fix either the title or the query. When a Prometheus counter resets, `rate`/`increase` handle counter semantics properly; do not arbitrarily replace them by subtracting two raw snapshots.

### 6.2. Error Ratio Requires a Denominator

“How many errors?” could mean:

- **Number of HTTP 5xx errors in 5 minutes**;
- **Rate of 5xx requests per second**;
- **Percentage (%) of 5xx requests / total requests**;
- **Number of log lines with level error**.

These are four distinct quantities. A panel titled **“What is the 5xx error ratio (%)?”** must have a query computing **numerator / denominator** over the same population, not merely counting HTTP 500s or counting log lines containing the string error.

When the denominator is 0 due to no traffic, display **No data / no traffic** according to proper semantics, rather than blindly turning it into a “healthy” 0%.

### 6.3. Response Time: Mean, p95, or p99?

A `Latency` panel might query average, p95, p99, or max. They differ significantly:

- **Mean:** average value across the population;
- **p95:** threshold that roughly 95% of observations do not exceed, depending on the histogram method/source;
- **p99:** deeper tail latency;
- **Max:** maximum value in the measurement set/window;
- **Span duration:** duration of a single operation, not the service-wide latency SLI.

For example, the question **“Is checkout p95 response time exceeding 500 ms?”** is much more accurate than `Latency`, provided the query returns p95 and the panel uses a 500 ms threshold or equivalent in the source unit.

### 6.4. Units Must Align Between Title and Panel

| Quantity | Recommended Phrasing | Note |
|---|---|---|
| Error ratio | % 5xx requests | Distinguish 0–1 source values from 0–100 |
| Request rate | requests/second | Do not write “requests” if it is a rate |
| Latency | ms or s | Histogram queries often calculate in seconds |
| CPU | cores or % quota/limit | Clarify denominator if using CPU % |
| Memory | MiB/GiB or bytes | Distinguish working set, RSS, heap in-use |
| Log volume | log lines/s or log lines in window | Do not treat as request count |
| Trace duration | ms or s for span/trace | Do not treat automatically as request p95 |

If the panel already has clear axis/field units, the title does not strictly have to repeat the unit. However, when screenshots are shared and axes might be cropped, a title containing “ms”, “%”, or “req/s” remains helpful.

### 6.5. Dashboard Time Range and Rolling Window Are Different

Selecting “Last 24 hours” on the dashboard does not mean `rate(metric[5m])` is a 24-hour average rate: the query returns points calculated over a **5-minute sliding window** across the 24-hour range.

| Case | Title/Description Needs to Clarify |
|---|---|
| Time series with `rate(...[5m])` | Request/s rate progression; each point uses a 5-minute window |
| Stat Reduce Last from Time series | Window value at the latest data point, not an absolute instantaneous value |
| Stat Total from 24-hour range | Aggregation across the whole range; summing rate samples can produce wrong units |
| Instant query | Value at query evaluation time, possibly aggregated/rolling per expression |
| Range query | Progression over the selected range |

If a title only states “Current”, ask whether the query is instant, Reduce Last, or latest complete sample, and whether scrape/ingest delay applies.

## 7. Three Prometheus Examples: What You Ask Must Match What the Query Measures

The following metrics/labels are **hypothetical**; when applying them, verify actual instrumentation, metric names, histogram types, labels, and units. The examples use `service` and `environment` labels, without assuming every system has them.

### 7.1. Checkout Request Rate

**Dashboard title:** Checkout – Transaction Health.

**Panel title:** “How is checkout requests/second changing?”

```promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

- Result: requests/second as a time series;
- Unit: requests/sec (if supported in the unit list) or appropriate rate unit;
- Note: `$__rate_interval` is chosen by Grafana based on query resolution/scrape interval. The title should not assert a fixed “5 minutes” if the actual window is chosen automatically by the variable;
- Description should explain that `rate` is computed from a counter and how the rate interval is selected;
- When multiple services are selected, `sum` aggregates all of them — a title saying “checkout” is only accurate when the variable restricts to checkout. With multi-service selection, change the title to “Requests/second of selected services”.

### 7.2. HTTP 5xx Ratio

**Panel title:** “What % of requests to the selected service return HTTP 5xx?”

```promql
100 *
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

**Meaning:** the numerator is the HTTP 5xx rate, and the denominator is the rate of all HTTP requests for the same service/environment and window. Because the result is multiplied by 100, the field unit should use **Percent (0–100)**, not the type expecting raw 0–1.

**Checks:** if the metric has label `code` instead of `status_code`, update the query. If the denominator has no data or equals 0, the result should be interpreted as no traffic / undefined rather than defaulting to 0%. If multiple services are selected, the expression gives a volume-weighted aggregate ratio, not the unweighted average of each service's percentage.

### 7.3. p95 Latency from Classic Histogram

**Panel title:** “Is p95 response time of the selected service exceeding 500 ms?”

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval])
  )
)
```

The metric is assumed to be a **classic histogram** with `le` bucket boundaries. The output from `_seconds_bucket` is in **seconds**; select the seconds field unit or multiply by 1000 to convert to milliseconds and set the corresponding unit. Setting a threshold of 500 on a panel whose raw values are in seconds makes the alert threshold wrong by a factor of 1000. This query computes an aggregated p95 across all series after `sum by (le)`, not broken down by route; the title must remain consistent with that scope.

If the organization uses **native histograms** or different metric names, use the corresponding expression and check the Prometheus version. Do not copy classic histogram formulas onto data without `le` buckets.

### 7.4. Proving Query–Title–Unit Alignment

| Panel Question | Query Semantics | Visualization | Unit / Threshold |
|---|---|---|---|
| How is requests/second changing? | Counter `rate` | Time series | req/s |
| What is the 5xx ratio? | `100 * rate(5xx)/rate(all)` | Stat + Time series | % (0–100) |
| Is p95 exceeding 500 ms? | `histogram_quantile` in seconds | Time series + threshold | seconds / 500 ms equivalent |

If any one of the four columns mismatches, the panel **does not yet have a proper title** even if the chart still renders.

## 8. Titling Logs in Loki: Log Lines Differ from Requests

### 8.1. Log Lines Are Events, Not Transactions by Default

In Loki, LogQL filters stream labels, raw lines, and parsed fields. The panel title must indicate **whether it displays a list of log lines or a count of log lines**.

- **Logs panel:** “Which checkout logs contain a timeout message?”
- **Metric from logs:** “How many checkout log lines contain timeout per 5 minutes?”
- **Metric rate from logs:** “How is the timeout log line rate/second fluctuating?”

Avoid “How many timeout requests occurred?” when only counting log lines, because a single request can emit multiple lines or zero lines.

### 8.2. Finding Timeout Logs

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  |= "timeout"
```

**Panel title:** “What are the timeout log lines for the selected service?”

**Must state in description:** the literal `timeout` is case-sensitive in default configurations; this searches raw lines and does not automatically filter by a `level` field. Regex/parsers may be needed depending on format and goal.

### 8.3. Counting Log Lines with Level Error Field

```logql
sum(
  count_over_time(
    {service_name=~"${service:regex}", environment=~"${environment:regex}"}
      | json
      | level="error" [5m]
  )
)
```

**Panel title:** “How many log lines have level=error in a 5-minute window?”

**Do not title:** “How many HTTP requests failed?” because this metric counts log entries after the JSON parser, not requests. If the log producer emits multiple lines per request or logs are sampled/dropped, the population changes.

### 8.4. Log Lines and Error Ratios Are Not Interchangeable

HTTP 5xx ratio requires a **request numerator and denominator** from instrumentation. Do not create a **“Checkout error ratio”** panel whose query is just `count_over_time` on error logs and set the field unit to Percent. Choose the right query or change the question to “Error log line count”.

## 9. Titling Traces in Tempo: Single Trace or Trace Set?

### 9.1. Tracing Answers the Execution Path of a Single Run

In Tempo/TraceQL, traces can be searched by service/span attributes and duration. A trace is an execution journey; a span is an operation. Therefore, titles should match:

- **“Which span slowed down this checkout request?”** suits a Trace waterfall for one specific trace ID;
- **“Which checkout traces contain an HTTP 5xx span?”** suits a search results page/set;
- **“Which services are dependencies of checkout?”** suits a Service Graph if service graph data is generated;
- **“What is checkout p95 right now?”** usually suits a histogram metric, not a single trace.

### 9.2. Illustrative TraceQL Query

```traceql
{ resource.service.name = "checkout" }
```

The query returns traces matching the search condition and does not guarantee any trace is slow. To describe slow traces, add appropriate duration/status filters **according to the actual TraceQL version and semantics**, then inspect the results.

**Panel/search title:** “Which traces have spans belonging to checkout?”.

### 9.3. Trace Waterfall and Service Graph

| Visualization | Question-Based Title | Condition for the Question to Be Valid |
|---|---|---|
| Trace view | Which span takes time in this request? | Queries a single trace with parent–child/duration data |
| Search results | Which checkout traces need investigation? | Query returns a set of traces filtered by service/time |
| Service Graph | Which services does checkout call? | Graph processor/metrics-generator and data source provide edges |
| Node Graph | What are the node/edge relationships of the system? | Query returns proper node/edge data frames |

Node Graph does not automatically infer dependencies from an arbitrary spans table. If Service Graph is not configured, the title should not promise “Live dependency map” just because the chosen visualization is Node Graph.

### 9.4. Link to Explore Instead of Stuffing Every Question into a Panel

If a dashboard does not yet support a suitable Trace visualization, create a metrics/logs panel with a **Data link** leading to Explore/Tempo Trace view so on-call engineers can inspect a specific trace. The title still states the exact question the panel answers; the link serves the **next step** without changing the meaning of the source query.

## 10. Variables in Dashboard Titles and Panel Titles

### 10.1. When Should Variables Be Displayed?

A dashboard that dynamically selects service/environment can keep a general name like **“Service – Request Health”**, while using on a panel:

**“What is the HTTP 5xx ratio of `$service` in `$environment`?”**

Grafana supports template variable interpolation in **panel titles** in versions with that feature; **dashboard titles should remain static**, without relying on the assumption that dashboard titles always interpolate variables. In panel configuration, title text can use `$service` or `${service}`; check the preview after changing selections to ensure the name displays properly.

Use variable names **explicitly declared in the dashboard**; do not assume `env` and `environment` are the same variable.

### 10.2. Avoid Hardcoding a Value That Contradicts the Variable

If a dashboard has an `environment` variable set to `staging` while a panel title still reads **“Checkout Production – 5xx Errors”**, the title is misleading. Two approaches:

1. If the panel must be fixed to production, hardcode production in the query and state it clearly in the title/description;
2. If the panel follows the variable, the title/description should say “selected environment” or interpolate the variable.

### 10.3. Multi-value and All

If the `service` variable allows selecting multiple services or All, a title saying “checkout” can become wrong. Avoid writing:

**“What is checkout p95?”** when the query aggregates checkout, payment, and catalog together.

Prefer:

- **“What is the p95 of the selected services?”** if the query aggregates them together;
- **“What is the p95 per selected service?”** if the query uses `by(service)`;
- Or set dedicated titles for **repeated panels** per service.

Regex interpolation in queries like `${service:regex}` handles multiple values; that is **query syntax**, not a reason to display the raw regex string to readers in the title. Check the All value to avoid displaying `.*` as a service name.

### 10.4. Repeated Panels

With a panel repeated by `service`, the query usually applies to one repeated variable value; the panel title can include the service value if Grafana interpolates it properly. Verify:

- Which actual service each instance displays;
- Whether the legend confuses other labels;
- Whether all instances share the same metric definition and unit;
- Whether the panel description remains accurate as the service changes.

### 10.5. Titles Must Be Verified After Interpolation

Quick workflow:

1. Select one service;
2. Select multiple services;
3. Select All;
4. Switch environment;
5. Change time range;
6. Open panel Inspect/Query inspector;
7. Compare title, legend, and actual query.

Variables are only a UI filtering mechanism, **not an authorization boundary**. Viewers may modify URLs/queries if permissions allow; the backend must enforce tenant/datasource permissions.

## 11. Legend, Display Name, and Title Should Not Do the Same Job

### 11.1. Title Asks the Question; Legend Identifies Each Series

Suppose a Time series contains 5 request rate lines by route.

- **Panel title:** “Which route has the highest requests/second rate?”
- **Legend:** `GET /checkout`, `POST /checkout`, `GET /cart`, …
- **Description:** Rate calculated from HTTP request counter, window set by `$__rate_interval`.

If the title is `GET /checkout - POST /checkout - GET /cart - …`, it becomes too long and obscures the question. If the legend is `Value`, readers cannot tell which line represents which route.

### 11.2. Legend Must Match Labels Remaining After the Query

PromQL example:

```promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
```

If the metric has a `route` label, the legend can use `{{route}}` (Prometheus legend formatting) to distinguish series. If the query already ran `sum` dropping `route`, route cannot be displayed accurately via legend configuration alone: the label was stripped by aggregation.

### 11.3. Field Overrides Do Not Change Query Meaning

Grafana `Display name`, `Unit`, `Decimals`, and `Value mappings` can make data easier to read, but they do not alter the actual underlying values.

For example, a query returns 0.0436 (0–1 ratio); to display 4.36%, select the percent unit for the 0–1 domain or deliberately multiply by 100 and select the percent unit for the 0–100 domain. Never both multiply by 100 and select a unit that multiplies by 100 again. A title stating “4.36% errors” is only trustworthy when source, expression, and display options are consistent.

### 11.4. Choose Minimal Yet Distinguishable Legends

| Query Grouping | Suitable Legend | Unsuitable |
|---|---|---|
| `by(service)` | Service name | Hardcoded legend “checkout” |
| `by(route)` | HTTP route | Legend “Request” for every series |
| `by(pod)` | Identifiable shortened pod name | Just “CPU” |
| `by(status_code)` | 200, 404, 503 | Legend “Status” without value |
| No grouping | Can hide legend or show quantity name | Legend longer than the title |

## 12. Panel Description: Where to Explain Definitions and Caveats

A short title cannot hold every detail. **Panel description** is where essential metadata belongs:

- Prometheus/Loki/Tempo data source, metric names, or LogQL query concept;
- Calculation formula, numerator/denominator, aggregation rules;
- Rolling window and timezone if needed;
- Raw unit and display unit;
- Caveats: sampling, scrape interval, log loss, histogram resolution;
- Meaning of thresholds and links to SLOs/runbooks;
- Recommended action when the panel is abnormal.

Example:

**Panel title:** “Is the HTTP 5xx request ratio exceeding 1%?”

**Panel description:** “SLI 5xx (%) = 100 × rate(requests with status 5xx) / rate(all HTTP requests), same service and environment. Rolling window set by `$__rate_interval`. The 1% threshold is an operational convention, not a universal target. When there is no traffic, do not interpret No data as 0%.”

### 12.1. Do Not Hide the Core Fact

If the title says **“CPU %”** while the description reveals the query returns **CPU cores**, the description does not fix a wrong title. Change the title to “How many CPU cores is it using?” or update the query to actually compute a percentage with a clear denominator.

### 12.2. Long Descriptions Do Not Compensate for Cryptic Names

A title like `Panel A3` forces readers to open the description every single time. Prioritize titles that let readers understand the question at a glance; reserve the description for deep verification.

## 13. Interface Layout Helps Questions Get Answered Quickly

### 13.1. Panel Order Reflects Decision Order

Place **key symptom** panels at the top of the dashboard, followed by breakdowns by service/route/pod, logs/traces, and action information. Readers typically scan top to bottom; a randomly arranged dashboard fragments questions and answers.

### 13.2. One Panel – One Primary Question

A single panel containing CPU usage, 5xx rate, p95 latency, and log errors with four different units is very hard to title clearly. If you have to explain it with a long name like **“How are CPU, errors, latency, and timeout logs changing?”**, consider splitting it into multiple panels.

### 13.3. Place Side by Side to Compare, Without Mixing Concepts

You can pair panels together:

- HTTP request rate / HTTP 5xx ratio;
- p95 latency / traffic;
- CPU cores / CPU quota ratio;
- Timeout logs / trace waterfall link.

Related panels help test hypotheses, yet still need **separate titles** because metrics and units differ.

### 13.4. Title Length and Screen Readability

Overly long titles can get truncated on small panels or mobile interfaces. There is no universal optimal character count. Use short questions, put quantity and subject first, test across panel sizes, and move detailed explanations into the description.

Shortening example:

- Long: **“For all requests to the checkout endpoint from selected production clusters, is the 5-minute p95 processing time currently higher than the 500-millisecond target value?”**
- Short: **“Is checkout p95 exceeding 500 ms?”** (when service, environment, and window are already clear from dashboard/description).

### 13.5. Do Not Rely Solely on Color

If a title only states “Status” while green/red tiles have no labels, users struggle to distinguish No data, normal, and error. Clear titles, text-based value mappings, explained thresholds, and legends improve accessibility. Avoid using color alone to convey information.

## 14. Language Quality and Terminology

### 14.1. One Term per Quantity

Within a dashboard, standardize terminology consistently:

| Concept | Recommended Term | Avoid Inconsistent Phrasing |
|---|---|---|
| Request rate | Requests/second rate | Total requests (when it is a rate) |
| HTTP error ratio | HTTP 5xx request ratio | Error count, error logs (when it is %) |
| Latency p95 | p95 response time | Latency (without percentile) |
| CPU cores | CPU cores used | CPU % |
| Memory working set | Working set memory usage | Heap memory (if not heap) |
| Log entries | Log lines | Requests, transactions |
| Trace | Trace / traced execution | Log line, necessarily a single request |
| Span | Span / operation within trace | All traces |
| CPU profile | CPU profile / CPU call stack | Span duration |

If readers are accustomed to English technical terms, keep standard terms such as request, p95, span, trace, and panel, and stay consistent across panels. Avoid translating or naming each panel differently, which makes comparison harder.

### 14.2. Write Verifiable Questions

Good:

- “How many pods are not Ready in the selected namespace?”
- “Is the HTTP 5xx ratio exceeding 1%?”
- “Which route has the highest p95?”
- “Which timeout logs occurred right before the alert?”

Weak:

- “Is the system okay?” (when the panel only shows CPU usage);
- “Why is the service failing?” (when the panel only counts 5xx);
- “What is wrong?” (problem undefined);
- “Which component is broken?” (when only seeing one long span).

Distinguish **symptoms** from **causes**. A panel can confirm “error ratio increased”, but usually cannot answer “why” by itself.

### 14.3. Questions Claiming Conclusions Unsupported by Data

Do not title an error chart “Did the new deploy cause the errors?” if there are no deployment annotations or before–after data. Instead, use “How did the 5xx ratio change before and after deployment?” when deployment markers exist, or add data to clarify the hypothesis.

## 15. Naming With No Data, Loading, and Freshness in Mind

### 15.1. No Data Does Not Mean Zero

A Stat titled **“Current error ratio”** showing `No data` could mean:

- No traffic;
- Datasource unreachable;
- Query filter too restrictive;
- Metrics not yet scraped or logs not yet ingested;
- Viewer lacks permissions;
- Time range outside retention.

Do not automatically turn No data into 0 if 0 makes the on-call engineer think “no errors”. Title, description, and panel state should help distinguish “no errors” from “no data”.

### 15.2. Do Not Call Stale Data “Current”

Scrape interval, query resolution, cache, ingest delay, or remote-write backlog can make the latest point already old. If a panel is used to decide “is it healthy right now?”, monitor **freshness**/last sample or bound data age. Consider adding a panel “How old is the latest observation?” if freshness is a major risk.

### 15.3. Put Time in the Right Place

| Title | Context to Verify |
|---|---|
| “How many error log lines in the last 5 minutes?” | Query actually counts over a 5m window |
| “Is today's p95 exceeding the target?” | “Today” aligns with defined timezone, time range, and calculation |
| “Has it recovered after deploy?” | Has deploy marker, before/after, and recovery metric |
| “How is requests/second changing?” | Query is a time series with rolling rate |

When a dashboard allows an arbitrary time picker, do not hardcode “today” or “24 hours” in the title unless the panel locks a corresponding override.

## 16. Dashboard and Panel Names in JSON/Provisioning

Dashboards are stored in JSON model/API format. Fields like `title`, `description`, `tags`, `uid`, and `panels[].title` serve different roles.

### 16.1. Minimal Illustrative JSON Example

The snippet below illustrates **only the fields related to naming**, not a complete dashboard JSON for direct import:

```json
{
  "uid": "checkout-sli-prod",
  "title": "Checkout – Transaction Health – Production",
  "tags": ["checkout", "sre", "observability"],
  "description": "Monitor traffic, 5xx ratio, latency, and links to logs/traces for production checkout.",
  "panels": [
    {
      "id": 1,
      "title": "What % of checkout requests return HTTP 5xx?",
      "description": "Ratio for same service/environment; numerator HTTP 5xx, denominator all HTTP requests."
    },
    {
      "id": 2,
      "title": "Is checkout p95 exceeding 500 ms?",
      "description": "Classic histogram latency. Query raw seconds; threshold equivalent to 0.5 s."
    }
  ]
}
```

Fields required for Grafana to render/import panels (`gridPos`, `type`, `datasource`, `targets`, `fieldConfig`, etc.) are **deliberately omitted**. When provisioning, export a template from your target Grafana version, preserve the UID, and supply configuration according to the actual schema.

### 16.2. Changing the Title Does Not Mean Changing the Identity

When improving a name from `Checkout Dashboard` to `Checkout – Transaction Health`:

1. Confirm the existing dashboard and owner;
2. Update dashboard title/description/tags according to convention;
3. Preserve `uid` if it is still the same dashboard;
4. Check links from other places, alert dashboards, and bookmarks;
5. Run provisioning/tests per workflow;
6. Notify stakeholders if on-call teams rely on the old name.

### 16.3. Library Panels and Copied Dashboards

Panels can be placed into a library or copied across multiple dashboards. Titles should not depend on a parent row such as `Usage` if standing alone makes it unclear “usage of which resource”. For library panels, titles must self-describe the quantity and query conditions even more strictly; avoid hardcoding environment when the query accepts a variable.

### 16.4. Authorization Does Not Live in the Title

Having “Production” in the name does not ensure viewers only see production. Permissions are enforced by Grafana roles/folders/data sources and backend tenant authorization. Do not use titles/tags as a data protection mechanism; likewise, do not put secrets, customer IDs, tokens, or PII into titles, descriptions, tags, or share URLs.

## 17. Common Naming Mistakes and How to Fix Them

| Mistake | Poor Title | Why It Is Wrong | Rewritten Title |
|---|---|---|---|
| Too generic | `CPU` | Unclear pod or node, cores or % | “Which pod is using the most CPU cores?” |
| Confusing rate with count | `Request count` | Query uses `rate` | “How is request rate per second fluctuating?” |
| Confusing logs with requests | `Failed requests` | Query is `count_over_time` of log lines | “How many error log lines occurred in 5 minutes?” |
| Omitting percentile | `Latency` | Query actually returns p95 | “Is checkout p95 response exceeding 500 ms?” |
| Calling core count % | `CPU 85%` | Query returns 0.85 CPU cores | “How many CPU cores is each pod using?” |
| Hardcoded time | `Today's errors` | Time picker may be Last 7d | “How are 5xx errors fluctuating in the selected range?” |
| Hardcoded environment | `Production Errors` | Variable might select staging | “What are the HTTP 5xx errors in the selected environment?” |
| Promising root cause | `Why is checkout broken?` | Panel only has error ratio | “How high has the checkout error ratio risen?” |
| Wrong result shape | `Which route is slowest?` | Query aggregates all routes together | Keep route in aggregation, then compare p95 by route |
| Indistinguishable legend | `Value` for 10 services | Unknown which line belongs to which service | Legend by `service` |
| Duplicate title | `Overview` | Hard to find in Search | Add service name and purpose |
| Overly long title | `Prod cluster-a checkout POST ...` | Truncated on small panels | Keep core question, move conditions to description |
| Saying “current” for stale data | `Current status` | Latest point is 20 minutes old | “What is the latest observed value?” and check freshness |
| Confusing one trace with p95 | `p95 from this trace` | Only a single request | “Which span is longest in this trace?” |
| Relying on color | `Status`, red/green tile | Unclear conditions | “How many pods are not Ready?” + value mappings |
| Wrong threshold unit | `p95 > 500 ms?` | Raw query is seconds, threshold set to 500 | Change threshold to 0.5 s or convert query to ms |

If a title is vague, **read the actual query first**. Fixing a name only helps readers when it accurately describes the data; never rename a title to mask a broken query.

## 18. Case Study: Refactoring an On-Call Checkout Dashboard

An old dashboard named `Prod` has panels `Traffic`, `Errors`, `Latency`, `CPU`, `Logs`, and `Traces`. The panels have different queries but no descriptions. An on-call engineer opens the dashboard when p95 spikes after a deploy and does not know which panel to inspect first.

Proposal: rename the dashboard title to **“Checkout – Reliability and Latency Investigation”**. If the dashboard always locks production in queries, add “– Production”; if environment can be switched via variable, keep the name neutral.

| Order | Question-Based Panel Title | Required Data | Action |
|---|---|---|---|
| 1 | “How is checkout requests/second changing?” | Prometheus request counter rate | Cross-check traffic |
| 2 | “What % of checkout requests return HTTP 5xx?” | 5xx rate divided by total request rate | Compare against alert/SLI |
| 3 | “Is checkout p95 response exceeding 500 ms?” | Histogram quantile, proper unit | Inspect timestamp and route |
| 4 | “Which route has the highest p95?” | Quantile by route | Localize endpoint |
| 5 | “Which checkout pod uses the most CPU?” | CPU cores per pod | Check throttling/quota |
| 6 | “Which timeout log lines exist?” | Loki raw/parsed log query | Retrieve trace ID |
| 7 | “Which span takes time in the investigated request?” | Tempo trace waterfall | Open span details |
| 8 | “Have 5xx errors dropped after deployment?” | Time series + deploy annotation | Verify recovery |

Not every panel belongs on the same row. Rows can be named **“Traffic and Error Overview”**, **“Latency and Resources”**, **“Logs and Traces Evidence”**, and **“Changes and Recovery”**. Row names guide users along the detect → localize → investigate → verify workflow.

### 18.1. Matching Query to Title

If the `Errors` panel currently uses only `sum(rate(http_requests_total{status_code=~"5.."}[5m]))`, it returns **5xx errors/second**, not a percentage. Two valid options:

1. Keep the query and change the title to “How is the HTTP 5xx requests/second rate changing?”;
2. Add the total HTTP requests denominator, compute the ratio over the same population, and change the title to “What % of requests return 5xx?”.

If the `CPU` panel uses `rate(container_cpu_usage_seconds_total[5m])` by pod, it measures **cores used**. Do not title it “CPU % quota” unless you intentionally calculated the ratio against CPU quota/limit and handled cases with no quota.

If the `Logs` panel uses `|= "timeout"`, it is a **list of raw log lines containing a literal string**; it does not prove a timeout occurred in an HTTP request or that there is a 1:1 log per request.

### 18.2. Action-Oriented Link Names

From the 5xx ratio panel, use a link named **“Open related 5xx logs in Explore”**; from a log line with a trace ID, use **“Open trace for this request”**; from a trace with span profiling integration, use **“View CPU profile for span”** if configured. Do not name a link “View definite root cause” when the source only provides additional evidence.

```mermaid
flowchart LR
    A[Prometheus<br/>When did 5xx ratio / p95 increase?]
    B[Loki<br/>Which error logs are related?]
    C[Tempo<br/>Which span is slow or failing?]
    D[Pyroscope if available<br/>Which call path uses CPU?]
    E[Runbook<br/>Which hypothesis needs verification?]
    A --> B --> C
    C --> D
    C --> E
    D --> E
```

## 19. Acceptance Checklist for Dashboard and Panel Names

| Check | Passes When |
|---|---|
| Dashboard title | Includes service/domain and purpose, easy to search |
| Panel title | Each panel answers one clear question |
| Query semantics | Name matches counter/rate/ratio/p95/count/trace |
| Units | Raw query and Unit/threshold do not mismatch domains |
| Time | Rolling window vs dashboard range is explained |
| Grouping | Query retains labels needed for comparison |
| Legend | Distinguishes service/route/pod/status per series |
| Variables | Title stays accurate across Single, Multi-value, All, and repeated panels |
| No data | Not disguised as “0 errors” or “healthy” |
| Freshness | Stale data is not labeled “current” |
| Description | Includes source, formula, caveats, and reading instructions |
| Navigation | Data links state the exact next step |
| Responsive | Core information is not truncated |
| Permissions | No PII/secrets exposed; links respect datasource permissions |
| Provisioning | UID preserved when only changing title; JSON diff reviewed |

Test with at least one person who did not build the dashboard. Ask them: “What does this panel measure?”, “What unit is the number 2.5?”, “When abnormal, where do you click next?”. If they cannot answer without opening the query, improve the title/legend/description.

## 20. Hands-On Exercise: Rewriting Old Dashboard Names

**Hypothetical input:** Dashboard `Prod` has variables `service`, `environment` and panels:

```text
Traffic -> sum(rate(http_requests_total[5m]))
Errors  -> sum(rate(http_requests_total{status_code=~"5.."}[5m]))
Latency -> histogram_quantile(0.95, ...)
CPU     -> sum by(pod)(rate(container_cpu_usage_seconds_total[5m]))
Logs    -> Loki log lines containing "timeout"
Traces  -> Tempo Trace view for one trace ID
Status  -> Stat from pod readiness
```

**Tasks:**

1. Choose the primary audience and usage goal, and rename the dashboard title.
2. Write a dashboard description listing the questions answered.
3. Organize panels into 3–4 rows following the investigation journey.
4. Rewrite all seven panel titles into verifiable questions.
5. Explain why `Errors` is currently **5xx requests/s**, not a percentage.
6. Identify the correct units for `CPU` and `Latency`, and check a 500 ms threshold.
7. Write one panel description for 5xx and one for p95, stating formula/source.
8. Configure legend naming for the CPU panel by pod.
9. Choose one data link from metrics → Loki and one link Loki → Tempo.
10. Run checks with `service=checkout`, `service=payment`, and Multi-value/All.
11. Switch dashboard range from Last 15m to Last 7d; check which titles must be updated.
12. Check No data, viewer permissions, titles on small panels, and UID during provisioning.

### 20.1. Evaluation Rubric

| Criterion | Points |
|---|---:|
| Dashboard title matches purpose, easy to find | 15 |
| All seven panel titles ask clear questions | 25 |
| Accurate rate, ratio, quantile, cores, log/trace | 25 |
| Accurate variables, time range, and legends | 15 |
| Description, links, investigation flow | 10 |
| No data, permissions, provisioning, and consistency | 10 |
| **Total** | **100** |

Recommended passing score: **80/100** with zero critical errors that mislead viewers about units, signal types, or denominators. A visually appealing dashboard that labels log line counts as request errors fails this requirement.

## 21. Self-Check Questions

1. How does a dashboard title differ from a panel title in question scope?
2. Why is “CPU” not specific enough in an infrastructure dashboard?
3. Should `rate(http_requests_total[5m])` be called “5-minute request count”?
4. To label a panel “% HTTP 5xx”, what else does the query need besides failed request count?
5. How does p95 differ from mean when writing a title?
6. Why can a threshold of 500 be wrong if raw latency is in seconds?
7. Does `count_over_time` on Loki log entries automatically equal HTTP request count?
8. Can a single trace ID represent service-wide p95?
9. When Multi-value/All is selected, how can a title containing “checkout” become wrong?
10. Is legend `Value` appropriate when a chart has 10 routes?
11. If a query already ran `sum` dropping the `route` label, can editing the legend restore routes?
12. Does setting the time picker to Last 24h turn `rate(...[5m])` into a 24-hour average?
13. Why should No data not be treated as 0 errors?
14. How does a Dashboard UID differ from title and tags?
15. Why must title, unit, and description be rechecked whenever a query changes?
16. Why should a panel showing only error ratio not be titled “Root cause of errors”?
17. Is a status panel turned red sufficient to explain an incident?
18. When a title is too long, what should stay and what should move to the description?
19. When is a link titled “Open related logs” more accurate than “View definite cause”?
20. Why is the word “Production” in a title not an access control mechanism?

**Hints:** (1) dashboard states overall purpose, panel states one question; (2) missing target subject/unit; (3) no, rate is per second; (4) total requests denominator; (5) percentile differs from average; (6) needs 0.5 s or converting query to ms; (7) no; (8) no; (9) multiple services are being queried; (10) no; (11) no; (12) no; (13) could be lost telemetry/no traffic; (14) UID is a durable identifier; (15) semantics may change; (16) no causal evidence yet; (17) no; (18) keep question and quantity, move technical details; (19) when logs alone are inconclusive; (20) permissions are enforced by Grafana/backend.

## 22. Key Takeaways

**Naming dashboards and panel titles as clear questions** is an observability design step, not merely an aesthetic convention. The dashboard name states **subject, purpose, and scope**; each panel title promises a **question answerable from the actual query and visualization**. Before naming, identify who reads it, what decision they must make, the signal type, calculation, unit, scope, and time window.

With Prometheus, distinguish counter/rate/increase, ratios with denominators, p95 vs mean, and CPU cores vs %. With Loki, distinguish **log lines** from **requests**; with Tempo, distinguish **a single trace/span** from request-wide statistics. Use variables, legends, and descriptions to supply context without cramming every detail into the title. Finally, verify No data, freshness, transformations, permissions, data links, and provisioning. A well-named dashboard helps on-call engineers immediately understand **what is being asked, what the numbers prove, and where to look next to investigate**.
