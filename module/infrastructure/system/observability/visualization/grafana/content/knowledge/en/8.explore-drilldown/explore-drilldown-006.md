# Promoting Exploratory Queries into Long-Term Monitoring Panels

## Learning objectives

After this lesson, learners will be able to:

- Distinguish **exploratory queries in Grafana Explore** from **maintained queries in dashboard panels**.
- Select queries with long-term monitoring value and standardize their data source, scope, time window, labels, variables, and units before promoting them to a dashboard.
- Follow a workflow to move a query from Explore into a new or existing panel, verifying that results preserve their exact meaning afterward.
- Design handoff paths from metrics to logs and traces rather than forcing all investigative data into a single chart.
- Verify performance, permissions, consistency, alerting considerations, and the lifecycle of panels used in daily operations.

## 1. Explore and dashboards serve two different purposes

Grafana visualizes observability data from Prometheus, Loki, Tempo, or compatible sources. Within it, **Explore** is suited for forming hypotheses and testing multiple queries when the root cause of an incident is not yet known. **Dashboard panels** are suited for repeatedly tracking a well-defined operational question.

| Aspect | Query in Explore | Query in a dashboard panel |
|---|---|---|
| **Goal** | Explore data, validate hypotheses | Repeatedly monitor critical signals |
| **Lifecycle** | May change continuously within one investigation session | Needs stability, ownership, and maintenance |
| **Filters** | Often very specific: one instance, request ID, or incident window | Uses variables and stable labels for reuse |
| **Time range** | Selects an absolute window around the incident | Usually uses the dashboard's relative range, with explicit overrides if needed |
| **Display** | Prioritizes inspecting detailed data and editing queries fast | Has consistent title, unit, legend, thresholds, and layout |
| **Permissions & sharing** | Investigator needs query access on the data source | Dashboard viewers need matching permissions for panels and links |
| **Performance** | A one-off experimental query can be costlier within controlled limits | Runs repeatedly as many users open or auto-refresh the dashboard |

For example: during a checkout incident, an on-call engineer tests a log query for `timeout` filtered to one pod. That query is very valuable during the investigation, yet a panel hardcoding a soon-to-be-replaced pod or the incident's date will quickly lose value. What should be maintained might be **checkout HTTP 5xx rate by endpoint**, paired with a link to Explore to pull specific logs and traces whenever anomalies return.

**Principle:** Promoting a query into a panel means **standardizing a question proven to be useful**, not merely copying a query string.

## 2. Deciding whether a query deserves to become a panel

Before saving, answer six questions:

1. **What is the operational question?** For example: “Which checkout endpoint is producing HTTP 5xx responses, and since when?”
2. **Do users need to check it regularly?** For example: on-call responders check it every shift; an individual trace ID rarely needs a permanent panel.
3. **Does the signal have a stable definition?** Are metric names, labels, and units consistent across application versions?
4. **Is there enough context to interpret it?** Could the query easily blur `No data` and 0, or percentage and absolute error count?
5. **Is the query cost reasonable under repeated execution?** A query scanning months of logs should not default to refreshing every few seconds.
6. **Can viewers drill down further?** Can users open Explore, logs, or related traces under the same time range and environment?

Classifying several queries:

| Exploratory query | Should it go on a dashboard? | Recommended handling |
|---|---|---|
| HTTP 5xx requests/s by route | **Usually yes** | Standardize time window, labels, legend, and variables |
| Checkout p95 latency | **Usually yes** | Use proper histogram metric, state percentile and unit |
| Logs containing timeout for a specific request ID | **Usually no** | Keep as an Explore investigation path or panel link |
| List of 100,000 log lines for a single day | **Should not be a default panel** | Narrow data; link to Explore on demand |
| Trace ID of one failed transaction | **Should not be pinned** | Open in Tempo and share an appropriate investigation link |
| Count of timeout lines by service per 5 minutes | **Maybe** | Understand this measures log lines, not necessarily failed requests |
| A hard-to-reproduce query tied to a terminated pod | **Not yet** | Replace with stable service/namespace labels if possible |

There is no rule that “every query must be saved as a panel.” Good dashboards hold a small set of high-signal questions with clear paths to detail.

## 3. From anomalous signal to evidence-backed exploratory query

Suppose at **14:10**, production checkout emits elevated HTTP 5xx responses. Operations has:

- Prometheus scraping application metrics.
- Loki storing logs.
- Tempo storing traces.
- Grafana configured with data sources `metrics-prod`, `logs-prod`, and `traces-prod`.

The UIDs and metric names in this lesson are **illustrative examples**. In a real system, verify actual metric names, labels, resource attributes, and data sources. Never assume every instrumentation emits these exact names.

### 3.1. Start with a Prometheus query in Explore

In Explore, select the right Prometheus data source and a time range bracketing 14:10:

~~~promql
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

This computes **HTTP 5xx requests/second by route** using a 5-minute window. It is not an error percentage; do not title a panel “Error rate (%)” for this result.

Check these items before deciding to save:

1. Does `http_requests_total` exist and is it a counter?
2. Is `route` normalized into patterns like `/orders/{id}`, or does it embed per-request IDs?
3. Does `status` actually hold HTTP codes like `500`, `502`..., or is it named `status_code`?
4. Is the series count manageable for comparing routes?
5. Does the 5-minute window capture enough samples and reflect what needs observation?
6. Did results show up at the confirmed incident timestamp?

If you only want to inspect one route for verification, add a temporary filter. However, **overly specific incident filters usually need to be removed or turned into variables before promoting to a dashboard**.

### 3.2. Validate metric meaning using logs/traces

Over the same window, select Loki in Explore:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

A log message containing “timeout” only proves matching log lines exist; it does not prove all HTTP 5xx errors came from timeouts. LogQL depends on actual stream labels and logged messages. Use request IDs or trace IDs (if present) to inspect context.

If you have a trace ID, open the trace in Tempo to inspect spans. Example service search:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Trace search queries are useful during investigation, but do not automatically become time series for SLOs or alerting. To chart time-series traffic, errors, or latency from traces, confirm the infrastructure generates well-defined metrics—such as span metrics via a metrics-generator or equivalent pipeline—and query them from the configured metrics backend; never assume Tempo provides all those series by default.

After cross-checking, if HTTP 5xx/s by route likely signals recurring issues, it is a candidate for a long-term panel. Logs and traces can serve as **drilldown targets** from that panel rather than permanent front-screen clutter.

## 4. Standardizing the query before saving

Turning an ad-hoc query into a long-term query requires reviewing at least **source identification**, **filters**, **timing**, **units**, and **output labels**.

### 4.1. Select the data source by UID for the right environment

Before saving, verify:

| Property | Example to confirm |
|---|---|
| Data source type | `prometheus` |
| Data source UID | `metrics-prod` |
| Target data | Production Prometheus backend, not staging |
| Metric scope | Checkout service and defined labels |
| Access role | Dashboard viewers have read rights for relevant results |

A panel pointing to the wrong UID can execute cleanly while plotting another environment's data. **A panel titled “Production” does not guarantee its UID and endpoint actually point to production.**

### 4.2. Replace hardcoded values with controlled variables

If a dashboard serves multiple services, create variables such as `environment`, `cluster`, `service`, and `route`. Example for single-value service and environment selections:

~~~promql
sum by (route) (
  rate(
    http_requests_total{
      service="$service",
      environment="$environment",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Here, `$service` and `$environment` are Grafana dashboard variables configured with valid options; `$__rate_interval` is Grafana's macro for Prometheus, derived from the configured interval and scrape interval. This is not raw PromQL that runs directly in Prometheus without Grafana interpolation.

When allowing **multi-value** or **All**, exact matching `=` may no longer work. Use regex matchers and Grafana's regex formatter:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

The example above relies on Grafana interpolation before hitting Prometheus. Test actual variable values, escaping, and data access permissions; an overly broad **All** option can return huge series counts and slow down the panel. Never use UI variables as an authorization control in place of backend policies.

### 4.3. Determine the calculation window and resolution

In Explore, an investigator might test `rate(...[1m])` to spot rapid shifts. On a 24-hour dashboard, a 1-minute window can be noisy or miss samples if Prometheus scrapes infrequently. With Prometheus, `$__rate_interval` is often preferred for `rate`/`increase` in dashboards to avoid windows that are too short; note that this window **adapts with display resolution**.

Distinguish clearly:

| Component | Question | Example |
|---|---|---|
| **Time range** | How long a span is the dashboard viewing? | Last 1 hour |
| **Query step** | How far apart are evaluation points? | 30 seconds |
| **Rate window** | How much history does each point evaluate? | 5 minutes or `$__rate_interval` macro |
| **Refresh** | How often does the dashboard re-run queries? | 30 seconds |
| **Scrape interval** | How often does Prometheus collect raw samples? | 15 seconds |

Shrinking the query step does not make Prometheus scrape more often. When comparing an Explore graph with a newly created panel, inspect both **step** and **rate window**, because differing values can make visually distinct graphs from seemingly identical queries.

For alert rules, explicitly define fixed evaluation windows and frequencies rather than relying on dynamic panel-width scaling.

### 4.4. Preserve enough labels to distinguish series

In `sum by (route)`, the output yields one series per route, dropping service, environment, and instance labels. That makes sense if the dashboard views only one service in one environment. If users can select multiple services, consider `sum by (service, route)` so lines do not merge accidentally.

Panel legends can use:

~~~text
{{service}} · {{route}} · 5xx/s
~~~

Only reference `{{service}}` if that label **survives aggregation**. A query grouping solely by route should use a legend like `{{route}} · 5xx/s`, while service/environment belong in the panel title or visible filters.

Avoid putting request IDs or user IDs into metric labels just to separate individual requests; that explodes cardinality. Per-request details belong in logs/traces.

### 4.5. Avoid misleading aggregations

Suppose you want to convert the query into **error percentage (%) by route**:

~~~promql
100 *
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

This illustrative expression makes sense only when metrics and labels cover totals and errors over the exact same scope. With zero traffic, a zero denominator leaves the ratio undefined. If HTTP 5xx lacks a series, the output can be empty rather than 0. Before deploying a percentage panel, define **your policy for No data and division by zero**; do not blindly coerce missing data to 0% healthy.

If business error definitions differ from HTTP 5xx, write the query to match the real SLI/SLO definition. Long-term panels require definitions agreed upon by operations.

## 5. Moving from Explore to a panel in Grafana

UI controls and placements vary across Grafana versions, plugins, and user permissions. Some versions offer an action like **Add to dashboard** directly from Explore; in other versions/sources, users create a panel manually and copy the query.

### Method A — Using a direct promote action when available

1. In Explore, choose the right data source and run the verified query.
2. Review the final query: ensure no ad-hoc request IDs, ephemeral pods, or unnecessary hardcoded timestamps remain.
3. Click **Add to dashboard** (or equivalent action if offered); select the target dashboard or create a new one according to your permissions.
4. Open the panel editor and verify **data source, query, Ref ID, visualization, time range, and query options** after transfer.
5. Set title, unit, legend, description, and investigation links.
6. Apply and **Save dashboard** via your version's workflow. Moving a query into the panel editor does not automatically persist dashboard changes.
7. Open the saved dashboard in normal view mode and validate results against real variables and time ranges.

### Method B — Creating a panel manually when no shortcut exists

1. Open the target dashboard and add a visualization/panel using the provided UI.
2. Select the exact same data source UID used in Explore.
3. Paste the standardized query expression and configure query options.
4. Choose **Time series** for temporal trends; choose **Stat**, **Table**, **Logs**, or another type if better suited to the question and data shape.
5. Inspect output labels and values, and configure unit and legend.
6. Save the panel/dashboard, then compare outputs against Explore using identical scope and calculation definitions.

Never see an “added panel” toast and consider the job finished. **What must be verified is the live query inside the saved dashboard**, not just inside an unsaved editor session.

### 5.1. Choosing a panel type by output

| Explore result | Suggested panel | Must specify clearly |
|---|---|---|
| Requests/s, errors/s, p95 over time | Time series | Unit, rate window, labels, time range |
| Current value / 5-minute summary | Stat | Reduce function, time window, No data handling |
| Top routes by total count or error ratio | Bar chart/Table | Ranking criterion, denominator, and top N |
| Log lines needing quick reading | Logs panel if supported | Filters, privacy, line limit, and time range |
| Trace ID of one request | Explore/Tempo trace view | Link to trace, scope, and permissions |
| Multi-query joined table | Table + transformations | Join keys, columns/units, and transforms |

If on-call engineers routinely need logs for a specific request, add a **data link** or contextual Explore shortcut. Do not dump thousands of log lines onto an overview page simply because the query existed in Explore.

## 6. Complete example: from exploratory PromQL to reusable panel

### 6.1. Panel specification

| Property | Illustrative design |
|---|---|
| **Panel title** | Checkout – HTTP 5xx requests/s by route |
| **Question** | Which routes generate the most HTTP 5xx per second, and when did they rise? |
| **Data source** | Prometheus production, UID `metrics-prod` |
| **Visualization** | Time series |
| **Variables** | `service`, `environment`; optionally `cluster` if instrumented |
| **Unit** | requests/second |
| **Legend** | `{{service}} · {{route}} · 5xx/s` |
| **Time range** | Inherits dashboard; choose a range suited for on-call |
| **Refresh** | Aligned with scrape interval and query cost |
| **Drilldown** | Explore Loki/Tempo preserving service, environment, and time range |

### 6.2. Query to deploy

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service="$service",
      environment="$environment",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

This illustrative query expects **single-value** variables. If variables allow multiple selections or All, update matchers accordingly and check post-interpolation series counts.

In this example, `route` is not filtered because the panel's purpose is **comparing routes**. When needing to isolate one route, viewers can open Explore from the panel, pick that series, and filter further.

### 6.3. Reference JSON excerpt

~~~json
{
  "title": "Checkout - HTTP 5xx requests/s by route",
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum by (service, route) (rate(http_requests_total{service=\"$service\",environment=\"$environment\",status=~\"5..\"}[$__rate_interval]))",
      "legendFormat": "{{service}} · {{route}} · 5xx/s"
    }
  ]
}
~~~

This is an **excerpt illustrating key fields**, not a complete importable dashboard JSON. `refId: A` identifies the query within the panel; `datasource.uid` identifies the backend connection. They are not interchangeable. When using dashboard-as-code, export the actual structure from your running Grafana version and verify the UID exists in the target environment.

### 6.4. Post-promotion checks

- Do only expected routes appear, or are thousands of series generated from ID-containing URLs?
- The title says “5xx requests/s”—do the legend and unit reflect the exact same measurement?
- How does the rate window behave over 15 minutes versus 24 hours?
- If `$service` switches from checkout to inventory, does the chart still make sense?
- When the time range has zero requests, are No data/0 shown clearly and accurately by definition?
- Do on-call users have permission to open the dashboard, data source, and Explore links?

## 7. Promoting LogQL queries to panels: clarifying the question

In Explore, an investigator might run:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

This returns **matching log lines**. To monitor long-term trends, a better question might be: *How many timeout log lines occur per 5 minutes?* That uses a LogQL metric query:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="production"} |= "timeout" [5m]
  )
)
~~~

Suggested panel: **Checkout – timeout log line count per 5m**, using Time series to track trends. This is **log lines per 5-minute window**, not HTTP timeout rate, and not failed request count if a request emits multiple lines or logging is incomplete.

If you want **log lines/second**, use an appropriate LogQL function like `rate` with an explicit unit; never label a 5-minute count as lines/s.

When promoting to a panel, check:

- Are Loki labels stable across deployments and environments?
- Does the query scan too wide a log volume, slowing every dashboard refresh?
- Are default time range, window length, and series count appropriate?
- Can a link open the underlying log lines that drove a count spike?
- Is there any risk of exposing sensitive data on a broadly shared dashboard?

In many setups, placing only the **log count metric** on the dashboard and keeping raw logs in Explore for deep filtering is best.

## 8. Traces: from single-request evidence to recurring monitoring

A Trace ID identifies one specific request/trace. It is invaluable for explaining why a request was slow, yet usually **unsuitable as a fixed filter in a long-term monitoring panel**.

In Tempo, Explore can search with:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Depending on plugin/Tempo capabilities, results list matching traces and span details. To build time-series indicators for traffic, errors, or latency from traces, verify your infrastructure generates well-defined metrics—for instance span metrics via a metrics generator or similar pipeline—and query them from the configured metrics backend. Never paste a TraceQL search into a time-series panel expecting an SLI series automatically.

A practical long-term design:

1. Prometheus panels for error rate and p95 latency.
2. An Explore Loki shortcut carrying service, environment, and time range.
3. From logs carrying a trace ID, jump to the trace in Tempo via configured derived fields or data links.
4. Where metrics emit exemplars/trace correlations, link from metric points to sample traces; never assume every metric point carries an exemplar.

Links must be verified for target source UID, permissions, time range, tenant, and correlation ID. A link that only lands on the Tempo home page without selecting the trace **fails the drilldown goal**.

## 9. Layout, thresholds, and transformations after promotion

### 9.1. Placing panels to support decisions

If a dashboard already shows requests/s, p95, error rate, and resource usage, place the new panel where on-call engineers can compare it easily. For instance, put **5xx/s by route** beneath the RED (rate, errors, duration) overview, not next to an unrelated panel just because space is open.

Every panel should have:

- A specific title naming the target and unit.
- A legend distinguishing series after `sum by` or similar aggregations.
- Accurate unit scaling—never multiply by 100 twice.
- Well-understood No data/Null handling; empty data does not default to 0.
- Deployment annotations/markers if helpful for correlation.
- Links to Explore or a detail dashboard when further investigation is needed.

### 9.2. Transformations must preserve data semantics

When moving multiple Explore queries into a Table panel, you may use Join, Organize fields, or other supported transformations. For instance, joining **requests/s** and **HTTP 5xx/s** by route to compute percentage. If the two queries return different label sets or time granularities, joins can yield inaccurate numbers.

Before saving:

1. Verify actual join keys, such as service + route + time if required.
2. Check the denominator when computing ratios.
3. Rename transformed columns clearly: Requests/s, HTTP 5xx/s, Error rate (%).
4. Test edge cases where data exists in only one query or no error series exist.
5. Check whether transformations add browser overhead as data or series counts grow.

**Nicer field names cannot fix broken math.**

### 9.3. Panel thresholds vs. alert rules

Panels can use thresholds to visually highlight anomalies, yet **color thresholds do not become proactive alerts on their own**. If a metric requires alerting, design a dedicated alert rule through Grafana's alerting mechanism, specifying:

- Stable data source/UID and query expression.
- Explicit evaluation interval and lookback window.
- Threshold conditions tied to SLI/SLO or user impact.
- Handling for No data and query execution errors.
- Notification routing, ownership, and testing per operational policy.

Alert rules do not necessarily reuse panel queries containing display-width macros; alerting expressions need explicit time definitions matching the alert evaluation engine.

## 10. Validating panels for long-term operations

A query that passes a one-minute check in Explore is not automatically safe for dozens of users loading and refreshing it over weeks. After saving, verify across these areas:

| Area | Verification question | Passing sign |
|---|---|---|
| **Source** | Does the data source UID match the target environment? | Panel uses right UID/backend and permissions |
| **Semantics** | Does the query match the SLI/metric definition? | Title, unit, labels, and math align |
| **Scope** | Do variables and filters work with multi-select? | No accidental mixing of services, clusters, or tenants |
| **Timing** | Do 15m, 1h, and 24h views stay sensible? | Time range/step/rate window behave predictably |
| **No data** | Can missing telemetry be told apart from true 0? | Missing data is never painted green as healthy |
| **Performance** | Does the query return excessive series or scan wide logs? | Latency and backend load remain acceptable |
| **Drilldown** | Can users pivot from the panel to the right logs/traces? | Preserves service, environment, time range, and IDs if present |
| **Permissions** | Can on-call users open the panel and link targets? | Normal operations do not require admin accounts |
| **Maintenance** | Who owns it and how are changes managed? | Documented owner, description, and update workflow |

### 10.1. Verifying with Query inspector

When panel results differ from Explore, open the panel's **Query inspector** (UI location varies by version) to inspect requests, responses, or stats exposed by the plugin. Cross-check:

- The query after Grafana interpolates variables and macros.
- The active data source and UID.
- From/to, step, interval, and calculation window.
- Series count, labels, and returned payload size.
- Backend errors, timeouts, or result caps.

Only compare two charts when **definition, data source, filters, and time range match**. A wide panel and a narrow Explore view may compute different steps or `$__rate_interval`; such differences are not necessarily Grafana bugs.

### 10.2. Stress-testing filter durability

A panel that works for `service=checkout` might break when:

- Users pick multiple services and the legend drops the service label.
- Selecting `All` expands into tens of thousands of series.
- A new release renames label `route` to `http_route`.
- An endpoint emits raw IDs inside URLs, spiking cardinality.
- `environment="production"` is hardcoded in a dashboard shared with staging.
- Metrics or requests are completely absent during the window.

Proactively test another selection, another time window, and an empty-data window. Long-term monitoring panels must behave intelligibly under both normal and failure conditions.

## 11. Storing, sharing, and maintaining dashboards

After creating a panel:

**Set owner and description.** Document metric/definition, unit, source, key filter dimensions, window, and purpose. Descriptions should let a new responder understand the panel without asking the original author.

**Configure permissions properly.** Dashboard viewers need corresponding Grafana and backend permissions. Never assume dashboard view rights imply query rights on every data source. A log panel can surface sensitive fields, so weigh folder/dashboard permissions alongside backend data controls.

**Manage changes.** If dashboards are provisioned from files or automation, update the source config via approved workflows; UI edits may be overwritten by configuration management. For unmanaged dashboards, use version history or your team's review conventions.

**Keep UIDs stable.** Dashboard JSON typically references data source UIDs. When promoting across environments, ensure target UIDs map to semantically equivalent backends; matching display names is not enough.

**Review periodically.** When instrumentation, label naming, backends, or SLOs change, re-validate panels and links. A panel losing data after a deploy should be treated as an observability incident, not silently left blank.

## 12. Practice scenario: promoting a query to a dashboard

**Context:** Lab has a checkout dashboard, Prometheus provides HTTP request counters, Loki holds logs, and Tempo holds traces. Goal: build a panel letting on-call spot HTTP 5xx spikes by route and pivot to details during incidents.

### Part A — Explore

1. Open Explore and select the environment's metrics data source.
2. Test an HTTP 5xx/s by route query with a 5-minute window and a time range containing real requests.
3. Inspect labels and series count; refine filters if there are too many routes or mismatched label names.
4. Open Loki over the same time range to find a related log line; if a trace ID exists, open it in Tempo.
5. Write down the exact question the panel must answer and why it needs recurring tracking.

### Part B — Standardize and build the panel

6. Create `service` and `environment` variables if the dashboard allows scoping. Decide intentionally between single-value and multi-value.
7. Promote the query from Explore into a panel using your version's workflow, or build it manually.
8. Use Time series; configure title, unit, legend, and calculation window description.
9. Compare the panel's interpolated query with Explore using the same data source and time range.
10. Add a link to Explore Loki/Tempo if link configuration and permissions allow, preserving full context.
11. Save the dashboard; reopen it in normal view mode to verify persistence.

### Part C — Verify like an operator

12. Switch between Last 15 minutes and Last 24 hours and explain resolution differences.
13. Test a second service or `All` (if enabled) and confirm legends remain clear.
14. Test an empty window and verify it is not misinterpreted as “zero errors.”
15. Verify with an on-call account/role, including opening links.
16. Record owner, source UID, query, unit, performance check, and any unverified items.

### Evaluation rubric

| Criterion | Self-assessment check |
|---|---|
| **Accurate meaning** | Panel clearly states HTTP 5xx/s; not mislabeled as error percentage |
| **Accurate data** | UID, metric, labels, scope, and timing verified |
| **Reusable** | No hardcoded pod ID, trace ID, or one-off incident timestamp |
| **Readable** | Consistent title, legend, unit, and No data handling |
| **Investigative path** | Opens related logs/traces when data and permissions support it |
| **Maintainable** | Dashboard saved, query cost reasonable, owner and description clear |

If live backends are unavailable, you can still design sample queries and panels, provided you distinguish **design** from **verified execution**. Never claim data, permission, or drilldown verification passed without observed evidence.

## 13. Common mistakes when promoting Explore to panels

| Mistake | Symptom | How to fix |
|---|---|---|
| Copying raw query with pod ID, trace ID, or fixed timestamp | Panel only applies to one old incident | Use stable labels, variables, and dashboard time range |
| Ignoring data source UID | Panel reads staging instead of production | Verify UID and backend before saving |
| Promoting a test metric without normalizing math | Panel title states wrong unit or window | Specify requests/s, %, p95, window, and grouping labels |
| `sum by (route)` while legend uses `{{service}}` | Missing or duplicate series names | Keep service label when needed or adjust legend |
| Treating `No data` as 0 errors | Can hide telemetry failures or missing series | Check denominator, samples, query, and display policy |
| Promoting wide log-scan queries with fast auto-refresh | Slow dashboard, overloaded backend | Keep log-count metrics narrow, limit scope, leave raw logs in Explore |
| Hardcoding a trace ID in a panel | Useless once requests change | Use links and Tempo Explore for individual traces |
| Adding color thresholds and assuming alerts exist | No proactive notifications on failure | Build a standalone alert rule with proper conditions |
| Failing to test multi-value variables | Series collapse or invalid query syntax | Use proper matchers, preserve labels, and test selections |
| Clicking Apply without saving dashboard | Changes disappear on reload | Save dashboard and confirm state after reloading |
| Editing provisioned dashboards directly in UI | Edits get overwritten | Update config source through managed workflow |
| Log/trace links lose time range or environment | Related data not found | Preserve time range, service, tenant, and IDs on transition |

## 14. Key takeaways

**Explore is for testing hypotheses; a dashboard panel is a standardized question checked repeatedly.** Promote a query when the monitoring goal is clear, data and units are trustworthy, filters are reusable, cost is reasonable, and drilldown paths to logs/traces exist.

Remember the lifecycle: **explore → verify → standardize query → pick visualization → add to dashboard → save → re-verify → maintain**. Not every Explore query deserves a permanent panel. LogQL and TraceQL investigations can live as drilldown paths; long-term dashboards should stay focused on signals that help on-call engineers detect issues early and act accurately when incidents return.
