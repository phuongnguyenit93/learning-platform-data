# Investigating No Data Caused by Time Range, Filters, or Empty Variables

## 1. Lesson Objectives

In the **Diagnostics and Testing** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners use Grafana to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. A panel displaying **No data** does not necessarily mean the system generated zero activity. The root cause may lie in the selected time range, timezone, retention, selector, label, dashboard variable, data source UID, access permissions, or the telemetry data itself.

Accurate diagnosis requires answering three questions:

1. **Does the source contain data during that period?**
2. **Does the query select the right data and scope?**
3. **Is Grafana displaying the result properly?**

If you confuse No data with zero, an on-call responder might report zero errors while Prometheus has stopped scraping. If you mistake an empty variable for a broken backend, the team may troubleshoot in the wrong place. If you widen a time range while dropping the environment selector, viewers may accidentally mix production and staging data.

After this lesson, learners can:

1. Distinguish **No data**, zero values, query errors, partial data, and stale data.
2. Inspect dashboard time range, panel relative time/time shift, timezone, and refresh settings.
3. Distinguish dashboard range, query window, scrape interval, query step, and retention.
4. Diagnose Prometheus selectors, labels, instant/range queries, and rate windows.
5. Diagnose Loki stream selectors, label names, time ranges, and LogQL filters.
6. Diagnose Tempo TraceQL, trace IDs, sampling, and retention.
7. Inspect dashboard variables, default/current values, All selections, multi-value selections, and chained variables.
8. Understand how Grafana interpolates variables and why `=` and `=~` can produce different results.
9. Use Explore, Query Inspector, and the panel editor to separate query errors from display issues.
10. Build a structured investigation workflow without arbitrarily broadening data scope or permissions.
11. Practice across all three data sources and a lab with reference answers.
12. Record, classify, and prevent recurring No data issues.

> **Scope:** metric names, labels, services, timestamps, and results in examples are simulated. Menus, query editors, and macros may vary by Grafana and data source plugin version. Always verify your environment's actual schema; never infer production backends solely from display names.

## 2. Understanding States Properly: No data, Zero, Error, and Stale

Before changing the time range or editing the query, identify which exact state Grafana is reporting.

| State | Meaning | Example | Permissible Conclusion |
|---|---|---|---|
| **No data / empty result** | Query is valid, but no matching series/rows exist | Selector matches no labels | Insufficient data to draw conclusions |
| **Zero** | Query returns numeric value 0 | Counter rate equals 0 within a telemetry-bearing scope | Measured quantity is 0 per the query |
| **Query error** | Datasource/plugin failed to execute the query | HTTP 401/403/timeout/parse error | Query was not evaluated successfully |
| **Partial data** | Some targets/series return data while others are missing/failing | One cluster is not scraped | Result does not represent the full scope |
| **Stale data** | Values/series are not updating as expected | Scraping stopped, yet dashboard still renders last sample in a panel/cache | Must verify timestamp/freshness |
| **Null/NaN/Inf** | Result is not a usable finite number | Zero denominator, undefined division | Not equivalent to zero |

### 2.1. Example: 0 Errors Differs from No Data

Consider an HTTP 5xx rate panel:

- Query returns `0` while request rate is above 0: you can conclude no 5xx responses were observed in that population/window.
- Query returns **No data** because the selector matches no series: you do not yet know whether errors occurred.
- Query returns a permission error: you have no evidence regarding service health.
- Query returns an old value: you must verify scrape timestamps and freshness.

Never use value mappings to turn all of the above states into **Healthy**. Never replace No data with zero just to make a panel turn green.

### 2.2. First Questions Before Editing

1. Does the panel report a specific query error?
2. Does the query also return empty in Explore?
3. Is any other data present in the same data source and time range?
4. Is a variable empty or holding a non-existent value?
5. Is a panel transformation or reducer dropping the results?

### 2.3. General Diagnostic Flowchart

~~~mermaid
flowchart TD
    A[Panel shows No data] --> B{Query error present?}
    B -->|Yes| C[Check connectivity, permissions, syntax, timeout]
    B -->|No| D[Run query in Explore]
    D --> E{Does Explore return data?}
    E -->|No| F[Check time range, labels, variables, retention]
    E -->|Yes| G[Check panel transformations, filters, reducer]
    F --> H{Does minimal query return data?}
    H -->|No| I[Check telemetry source and scope]
    H -->|Yes| J[Restore filters/variables one by one]
    G --> K[Compare query result vs visualization]
    I --> L[Classify root cause and record evidence]
    J --> L
    K --> L
    C --> L
~~~

## 3. Ordered Isolation Workflow

When troubleshooting No data, change one factor at a time. If you simultaneously adjust the time range, drop labels, switch datasources, and disable transformations, you will not identify the true root cause.

### 3.1. Seven Diagnostic Steps

1. **Record state:** dashboard UID, panel ID, datasource UID/type, time, variables, and error messages.
2. **Check time range:** select a window with a known event; verify timezone, panel relative time, and refresh.
3. **Check source:** verify datasource connectivity and that the backend holds telemetry in that window.
4. **Minimize query:** run the minimal query, then re-add selectors/filters one by one.
5. **Check variables:** inspect current/default/options and the interpolated query.
6. **Check panel:** compare Explore against panel transformations, expressions, field filters, and reducers.
7. **Verify:** restore proper configuration, retest, and record root cause and evidence.

### 3.2. Record Evidence Before Editing

Recording template:

~~~text
Dashboard UID:
Panel ID / title:
Grafana version:
Datasource type / UID:
Environment / tenant:
Dashboard time range / timezone:
Panel relative time / time shift:
Variable current values:
Query expression (sanitized):
Query error or empty result:
Known event / expected sample:
Explore result:
Panel Inspector result:
Step-by-step changes:
Confirmed root cause:
~~~

Do not put tokens, raw PII, sensitive log lines, or trace baggage into ordinary tickets.

### 3.3. Do Not Start by Removing All Filters

If dropping all selectors produces data in the panel, that only proves **one or more selectors are filtering out all series**. It does not prove which selector is wrong. Restore each condition one at a time to pinpoint the empty-causing filter, while ensuring you never mix tenants or environments unlawfully.

## 4. Inspecting Dashboard Time Range and Timezone

The dashboard time picker controls the range Grafana sends for most range queries. Even a valid query returns No data if the range contains no data or exceeds retention.

### 4.1. Relative and Absolute Time Ranges

Examples:

- `Last 15 minutes`: window shifting continuously with the current time.
- `Last 6 hours`: useful for recent trends, but may miss yesterday's incident.
- Absolute range: from `2026-12-08 09:20` to `2026-12-08 09:35` in a defined timezone.

When reproducing a historical incident, an **absolute range** ensures repeated test runs evaluate the exact same event. For live data, relative ranges are convenient for monitoring but unsuitable for comparing two test runs spaced apart in time.

### 4.2. Timezone and UTC

Grafana can display times using the browser timezone, dashboard timezone, or UTC depending on selection. Backends typically store timestamps in Unix time/UTC. An event at 09:30 Asia/Ho_Chi_Minh corresponds to 02:30 UTC in a UTC+7 offset example.

When a log line shows timestamp `02:30Z` while the dashboard renders local time `09:30`, they may be the exact same event. Do not widen the time range simply due to misreading timezones.

### 4.3. Panel-Level Time Range

A panel can configure its own **Relative time** or **Time shift**, making its query range differ from the dashboard time picker. When a panel shows No data:

1. Open Edit panel.
2. Check Query options.
3. Inspect Relative time and Time shift.
4. Temporarily clear overrides in a test copy if comparing.
5. Restore original values after identifying the cause.

A panel comparing "last week" will show No data if retention is shorter than the comparison offset.

### 4.4. Refresh and Ingest Latency

Auto-refresh does not generate new data; it only re-executes queries. If the ingest pipeline lags, `Last 5 minutes` may not yet hold newly emitted events. Check:

- Scrape interval and ingestion delay.
- Log shipping/batching delay.
- Trace exporter/collector queues.
- Dashboard refresh interval.
- Whether the query range ends too close to the current wall-clock time.

Do not shorten refresh intervals aggressively when the backend is already slow. That increases load without making data arrive any sooner.

### 4.5. Distinct Time Macros

In the Prometheus datasource, `$__rate_interval` and `$__interval` are interpolated by Grafana from panel resolution, scrape interval, and query settings. They are not the same concept as the dashboard time range:

| Component | Meaning |
|---|---|
| Dashboard range | Overall selected window |
| Query step / interval | Spacing between evaluation points in a range query |
| Rate window | Lookback window used to calculate counter rates |
| Scrape interval | Cadence at which Prometheus collects samples |
| Refresh interval | Cadence at which Grafana re-runs queries |

### 4.6. Test a Range with Known Data

If you do not know which window holds data:

1. Locate a confirmed incident, deploy, or test event.
2. Record absolute start/end and timezone.
3. Use the exact service/tenant.
4. Run a minimal query in Explore.
5. If no data remains, verify retention before editing the dashboard.

Never assume `Last 24 hours` always holds data; a data source might only retain a few hours or experience ingestion lag.

## 5. Checking Prometheus: Time Range, Selectors, and Series

Prometheus range queries require matching series and samples within the evaluation window. Selectors with wrong labels or outdated metric names return an empty vector even while the data source is healthy.

### 5.1. Start with `up`

In Explore, select the right Prometheus datasource and run:

~~~promql
up
~~~

If data appears, examine `job`, `instance` labels, and sample timestamps. This shows which targets were scraped within the returned scope. It does not guarantee a specific application metric exists.

If `up` also returns No data, check:

- Datasource UID/URL/tenant.
- Query permissions and authentication.
- Time range/retention.
- Prometheus API reachability.
- Whether the backend actually had data at that time.

### 5.2. Verify the Metric Name

Test a known metric, for example:

~~~promql
http_requests_total
~~~

If `up` has data yet this metric does not:

- Does the application expose that metric?
- Is the scrape job targeting the right endpoints?
- Was the metric renamed after an instrumentation/exporter update?
- Is the metric a recording rule not yet created in the target backend?
- Is the metric emitted only after a request or event occurs?

Never substitute a "similar-looking" metric without verifying its semantics.

### 5.3. Add Selectors Incrementally

Start with:

~~~promql
http_requests_total
~~~

Then:

~~~promql
http_requests_total{service="checkout"}
~~~

Next:

~~~promql
http_requests_total{service="checkout", environment="lab"}
~~~

Finally:

~~~promql
http_requests_total{
  service="checkout",
  environment="lab",
  status=~"5.."
}
~~~

If results vanish at a step, check label names, label values, data types, and scope. Prometheus treats a missing label differently from a label with another value; an exact selector can filter out every series.

### 5.4. Inspect Label Names and Values

Query:

~~~promql
count by (job, service, environment) (
  http_requests_total
)
~~~

In PromQL, a missing label behaves like an empty value during matching; a non-empty matcher such as `{environment="lab"}` will not match series lacking that label. Inspect labels on the target metric itself rather than inferring from another metric. Labels can differ across exporters or instrumentation versions.

### 5.5. Instant Queries vs. Range Queries

- **Instant query:** evaluates an expression at a single timestamp.
- **Range query:** evaluates an expression across multiple steps over a time range.

An instant query at "now" may return no data if a series lacks a recent sample; a historical range query may still succeed. Conversely, an overly wide range query can hit backend limits or return excessive data.

When comparing Explore and a panel, verify both use the same query type/mode and evaluation timestamps.

### 5.6. Counter Rates and Overly Short Windows

~~~promql
sum by (service) (
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

If the window is shorter than the scrape interval or contains too few samples, `rate()` may produce no useful output. Use `$__rate_interval` where appropriate with the Grafana Prometheus datasource; check scrape interval, Min step, and actual range.

Do not fix No data by arbitrarily lengthening the range if doing so alters the operational question. Clearly document the calculation window and population.

### 5.7. Check Metrics Emitted Only on Activity

Some series are not created until the application handles a request or event. Not seeing `status="500"` can simply mean no 500 series has ever been emitted, not that the selector is broken. Check total metrics, recording rules, telemetry health, and how the query represents missing series.

## 6. Checking Loki: Stream Selectors and LogQL Filters

Loki only returns log streams matching the **stream selector** and subsequent filters. A wrong label, wrong tenant, expired retention window, or uningested pipeline can all produce No data.

### 6.1. Start with a Broad Selector Within Authorized Scope

In Explore, select the right Loki datasource/tenant. If the lab schema uses `service_name`:

~~~logql
{service_name="checkout"}
~~~

Then add environment:

~~~logql
{service_name="checkout", environment="lab"}
~~~

Then add a content filter:

~~~logql
{service_name="checkout", environment="lab"} |= "timeout"
~~~

If the first query yields logs while the second does not, inspect the `environment` label and its values. If the second yields logs while the third does not, the filter string may not exist in those log lines.

Do not strip tenant authorization or broaden queries across all streams just to "find something"; stay within authorized boundaries and use a permitted sample.

### 6.2. Distinguish Stream Labels from Parsed Fields

- **Stream labels** sit inside the `{...}` selector and identify the log stream.
- **Parsed fields** are extracted by parsers such as `| json`, `| logfmt`, or another parser.
- **Line filters** such as `|=`, `!=`, `|~` filter raw log line content.
- **Label filters** after parsers filter extracted fields/labels.

Example:

~~~logql
{service_name="checkout", environment="lab"}
| json
| level="error"
|= "payment"
~~~

If field `level` does not exist or the parser fails to recognize JSON, `level="error"` can drop all results. Test each stage individually:

~~~logql
{service_name="checkout", environment="lab"}
| json
~~~

Then inspect detected fields/labels in Explore before adding further filters.

### 6.3. Verify Exact Label Names

Different pipelines may name labels `app`, `service`, `service_name`, `namespace`, `k8s_namespace_name`, or custom names. Never assume Prometheus metric labels match Loki stream labels.

If `{service="checkout"}` returns empty, use the Explore label browser/stream selector builder to inspect available labels in that tenant and time range. Cross-check against the approved ingestion/label mapping configuration.

### 6.4. Regex Filters and Special Characters

Example:

~~~logql
{service_name=~"checkout|payment", environment="lab"}
~~~

Regex matchers behave differently from exact matchers; regex characters in variables must be properly escaped/interpolated. If single-value works while multi-value fails, inspect the interpolated query and how Grafana formats regexes. Do not switch to an unrestricted selector if doing so widens tenant/scope boundaries.

### 6.5. Check Ingestion Pipeline and Retention

If even the basic selector returns empty:

- Is the agent/collector shipping logs?
- Does the label pipeline rename or drop labels?
- Is the Loki tenant/header accurate?
- Does the log timestamp fall inside the time range?
- Has retention expired historical data?
- Is ingestion lag or out-of-order rejection occurring?
- Have data source URL/permissions changed?

A stream may exist yet contain no log lines within the selected window. Do not conclude Loki is down from a single empty selector.

### 6.6. Log Count Differs from Request Count

Metric query:

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
~~~

This counts matching log entries over a 5-minute window; it does not automatically equal HTTP timeout requests. If a dashboard uses log counts as a proxy for request counts, check logging logic that might emit multiple lines per request or omit events.

## 7. Checking Tempo: Trace Search, TraceQL, and Sampling

Tempo can return No data even when the application handles requests if traces are not generated, fail to export, are dropped by sampling, exceed retention, or are queried with wrong resource/span attributes.

### 7.1. Verify Data Source and a Known Trace ID

If you have a lab trace ID still within retention:

1. Select the exact Tempo datasource.
2. Look up the trace ID directly via Explore/trace search.
3. Verify the tenant and time range.
4. Confirm the trace contains expected spans and service names.

If a direct trace ID lookup fails, do not jump to editing TraceQL; first verify whether the ID is valid, the backend stores the trace, and your identity has permission.

### 7.2. Minimal TraceQL

~~~traceql
{ resource.service.name = "checkout" }
~~~

Then add environment if instrumentation emits the corresponding resource attribute:

~~~traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment = "lab"
}
~~~

Then add span conditions:

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
  && span:status = error
}
~~~

If the query becomes empty after adding conditions, verify that the attribute actually exists and matches the type/value. `service.name` is standard under OpenTelemetry semantic conventions, but `environment` may be instrumented under a different attribute or omitted.

### 7.3. Sampling and Retention

- **Head/tail sampling:** may discard traces before storage.
- **Ingestion/export failure:** traces never reach Tempo.
- **Retention:** older traces have already been deleted.
- **Search window/limits:** broad searches may miss results or hit limits.
- **Tenant:** trace ID searched inside the wrong tenant.

An absent trace does not prove a request never occurred. If a dashboard links from an exemplar, that trace may no longer exist when opened due to retention or sampling/storage paths.

### 7.4. Inspect Span and Trace Structure

A trace can contain multiple spans; an erroring span does not necessarily mark the entire trace with an error status in the exact way a query filters. Check:

- Actual resource attributes and span attributes.
- Span kind and status.
- Parent-child relationships.
- Start/end timestamps.
- Service graph/correlation fields.

If a panel queries `span:status = error` while instrumentation only records an exception event without setting span status, the query returns empty. That is an instrumentation/schema issue, not merely a time range issue.

### 7.5. Metrics → Logs → Traces Correlation

When navigating from a Prometheus exemplar or Loki derived field to Tempo:

- Is the full Trace ID passed?
- Does the link target the right Tempo datasource UID/tenant?
- Are service/environment labels mapped cleanly to trace resource attributes?
- Is the time range wide enough?
- Does the Viewer have permission to read traces?

A broken link can create the impression of "no trace" even when the trace exists in the right tenant/backend.

## 8. Checking Dashboard Variables: Current, Default, and Options

Dashboard variables directly affect queries, panel titles, links, and data sources. If a variable is empty or holds a stale value, queries can turn into non-matching selectors.

### 8.1. Distinguish the Three Values

| Value | Meaning |
|---|---|
| **Default value** | Value configured initially or upon reset |
| **Current value** | Active selection in the current dashboard/session |
| **Options** | Values returned by the variable query and available for selection |

A variable defaulting to `checkout` whose current options no longer contain `checkout` can enter a stale/empty state depending on configuration and version. Check current and options, not just the dashboard title.

### 8.2. Inspect Variable Configuration

In the dashboard, open **Dashboard settings → Variables** (menu names vary by version). For each variable:

1. Check Name, Type, and Label.
2. Check datasource/query or custom options.
3. Check Current/Default selections.
4. Check Multi-value and Include All settings.
5. Check Refresh policy and dependencies.
6. Check Sort, Regex, Hide, and other options.
7. Test Preview of values if supported by your version.

### 8.3. Prometheus-Backed Query Variables

Example `service` variable pulling values from a label:

~~~text
label_values(http_requests_total{environment="$environment"}, service)
~~~

This is Grafana's Prometheus datasource variable query syntax, not a standard PromQL panel query. If the metric or label does not exist, variable options stay empty.

Test the underlying query:

~~~promql
count by (service) (
  http_requests_total{environment="lab"}
)
~~~

If the underlying query returns no data, editing the variable UI is insufficient; verify the metric, label, tenant, and time range.

### 8.4. Custom Variables

Custom variables define options manually, for example:

~~~text
checkout,payment,frontend
~~~

After a deploy, a service might be renamed to `checkout-api`; the old custom list remains selectable while queries match nothing. Audit custom options whenever application/service names change.

### 8.5. Data Source Variables

A **Data source** variable lets users choose a datasource matching a plugin type, but:

- Options depend on existing datasources and permissions.
- Datasource UIDs differ across environments.
- Panels must actually reference that datasource variable.
- Some targets, annotations, or links may still hardcode an old UID.

If the datasource variable appears empty, check plugin type and permitted datasources; do not switch to a default datasource without verifying the backend.

### 8.6. Chained Variables

Example:

~~~text
environment -> cluster -> namespace -> service -> instance
~~~

When changing a parent variable, Grafana refreshes child variable options based on dependencies. If `environment=lab` has no `cluster=prod-a`, the cluster variable may keep an invalid stale selection and leave downstream variables empty.

Test top-down:

1. Select a valid environment.
2. Wait for cluster options to refresh.
3. Select a cluster from the updated list.
4. Verify namespace options.
5. Select service/instance.
6. Confirm panel queries update.

Do not just repeatedly click dashboard refresh; find the first variable failing to return valid options.

## 9. Multi-Value, Include All, and Variable Interpolation

A query may work with one selected value yet return No data when All is chosen. The usual causes are incompatible **matchers, formatting, or All values**.

### 9.1. Exact Matcher vs. Regex Matcher

For a single value, a query might use:

~~~promql
http_requests_total{service="$service"}
~~~

With Multi-value/Include All enabled, Grafana typically interpolates multiple values as a regex alternation. The appropriate matcher is usually:

~~~promql
http_requests_total{service=~"$service"}
~~~

Do not apply changes blindly. Inspect the interpolated query in Query Inspector, as variable formatters, datasources, and escaping rules alter the final string.

### 9.2. Query Example with Regex Formatter

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[$__rate_interval])
)
~~~

The `:regex` formatter lets Grafana escape and format multiple values into a valid regex expression. Inspect the actual interpolated output, especially when values contain dots, hyphens, or special characters.

### 9.3. Include All and Custom All Value

If Custom all value is configured, the string used may be a regex such as `.*`, though behavior depends on datasource and query. If left blank by default, Grafana typically builds an expression from all current options.

Check:

- Does All include every option or only a subset?
- Are production and staging options mixed?
- Does `.*` widen scope excessively?
- Does the query use a regex matcher?
- Can the backend handle the cardinality/query cost of All?

**All is a filtering convenience, not a security boundary.**

### 9.4. Empty Variables and Empty Strings

If a variable currently has no options:

- Does the query interpolate to `service=""`?
- Does the regex formatter turn into a non-matching expression?
- Does the query drop the selector or generate invalid syntax?
- Is an empty parent variable preventing child queries from running?
- Does the user lack permissions to view options?

Never replace empty variables with a wildcard automatically; that can broaden queries beyond intended scope.

### 9.5. URL Parameters and Current Selection

Dashboard URLs can pass variable values via `var-<name>` parameters. A link might specify a retired service or a datasource UID missing from the target instance.

Test opening:

- The dashboard with no variable URL parameters.
- The dashboard with one valid value.
- The dashboard with an old/non-existent value.
- The dashboard with multi-value selections.

Inspect how Grafana handles the current value and whether viewers clearly see when a variable is empty or invalid.

## 10. Query Inspector and Explore: Finding What Actually Ran

The query written in the editor can differ from the query sent to the backend due to interpolation, macros, time range, datasource UID, or panel settings.

### 10.1. Using Query Inspector

Open the panel menu and select **Inspect** (or Panel Inspector depending on version). Check:

- **Query:** dispatched request, datasource, expression, and query options.
- **Data:** returned response frames/fields/series.
- **Stats:** execution duration, row/series counts, or available performance stats.
- **Error/Notice:** parse errors, timeouts, authorization errors, datasource errors.
- **JSON:** panel configuration useful for baseline comparison.

Never copy tokens or raw sensitive data from Inspector into tickets. Save only sanitized expressions and errors.

### 10.2. Cross-Checking in Explore

1. Open the panel query in Explore where supported.
2. Confirm the exact datasource UID.
3. Keep identical time range, timezone, and query mode.
4. Inspect the query after variable interpolation.
5. Temporarily run a minimal query in Explore.
6. Re-add selectors/filters step by step.

If Explore also returns empty, the root cause lies in the query, source, or time range. If Explore has data while the panel does not, inspect transformations, panel filters, reducers, and field config.

### 10.3. Query Response Differs from Panel Display

For example, Explore shows 100 rows while a Table panel displays zero rows:

- A Filter transformation may drop all rows.
- Join by field keys may fail to match.
- Organize fields may hide columns.
- Reduce may collapse series into a single value.
- Panel value filters or field overrides may affect visibility.

Inspect responses before and after each transformation. Never alter a datasource query if the backend is already returning accurate data.

### 10.4. Inspecting Macros and Interpolation

In Prometheus, `$__rate_interval`, `$__interval`, `$__range`, and variables are substituted with concrete values before dispatch. If a macro is used in an unsupported datasource or invalid position, the query can error or behave unexpectedly.

Query Inspector reveals the interpolated request. Compare it against a manual query using the same time window and selector.

## 11. Checking Transformations, Expressions, and Reducers

When Explore returns data yet the panel shows No data, inspect the steps Grafana runs **after receiving the query response**. A transformation or filter may be dropping all rows or series.

### 11.1. Pinpointing Where Data Is Lost

~~~mermaid
flowchart LR
    A[Datasource query] --> B[Response frames]
    B --> C[Transform A]
    C --> D[Transform B]
    D --> E[Expression / Reduce]
    E --> F[Panel visualization]
    B -. Inspect .-> G[Check raw data]
    C -. Inspect .-> H[Check after Transform A]
    D -. Inspect .-> I[Check after Transform B]
~~~

Open the panel editor and disable transformations one by one **in a test panel or copy**—do not modify production dashboards just to test. Identify the first step that empties the response.

### 11.2. Join by Field

A Table panel may join Query A and Query B on timestamp, service, or instance fields. If a field is renamed after an instrumentation or plugin update, the join fails to match and can return empty.

Check:

- Do Query A and Query B return rows individually?
- Do join keys share the same name, type, and values?
- Do timestamps share resolution and timezone?
- Does the join mode retain the right rows?
- Does one side have duplicate keys multiplying rows?

### 11.3. Filter by Value and Organize Fields

**Filter by value** can drop every row if its condition references a missing field or altered data type. **Organize fields** can hide or reorder fields; hiding does not necessarily remove data from raw responses or exports.

Verify schemas and field names early in the pipeline before editing panel titles.

### 11.4. Reduce and Stat

Stat panels typically need a reducer such as Last, Last non-null, Min, Max, or Mean. If a query returns a series whose samples are all null or fall outside the range, the reducer may yield no displayable value.

Try:

1. Inspect raw series in Inspector.
2. Check the last timestamp and null samples.
3. Check the selected reducer.
4. Check whether the panel has its own time shift or relative time.
5. Check whether field config or value mappings turn null into a misleading status.

### 11.5. Expressions and Division

~~~text
A = error requests/s
B = total requests/s
C = 100 * A / B
Stat = Last non-null of C
~~~

If B is 0 or A/B fail to align on timestamps/labels, C may become NaN/Inf or empty. Do not treat that as zero. Inspect A and B independently before debugging the expression.

### 11.6. Checking Multiple Query Targets

A panel can run targets A/B/C from different sources. If A has data while B does not:

- A transformation may require all targets.
- A join may fail to match.
- Target B may be denied by permissions or timing out.
- One datasource UID may have changed.

Record the status of each target; never declare the whole panel's "backend broken" if only one target has an issue.

## 12. Checking Data Source, UID, Permissions, and Telemetry Health

If even the minimal query returns empty, verify that **Grafana is querying the right backend** and that the backend holds data.

### 12.1. Checking Type, Name, and UID

| Property | Question |
|---|---|
| Data source type | Is it using the right Prometheus, Loki, or Tempo plugin? |
| Name | Could the display name confuse lab, staging, and prod? |
| UID | Do panels and variables reference the exact UID in this instance? |
| URL/endpoint | Is Grafana reaching the right backend/proxy? |
| Tenant/auth | Are headers, credentials, and roles scoped accurately? |
| Default | Only panels using default follow it; panels with hardcoded UIDs may not update |

Identical display names do not guarantee identical UIDs or backends. Check every panel and variable, especially on dashboards imported or provisioned from other environments.

### 12.2. Save & test Does Not Confirm Metric Existence

A passing data source test typically shows Grafana can reach and validate part of the configuration. It **does not guarantee** the required metric, log stream, or trace exists in the time range. After Save & test, run an appropriate minimal query:

~~~promql
up
~~~

~~~logql
{service_name="checkout"}
~~~

~~~traceql
{ resource.service.name = "checkout" }
~~~

Each query is meaningful only when labels/attributes match your actual schema.

### 12.3. Permissions and Tenants

A Viewer may be able to open a dashboard while queries are denied by data source or backend permissions. Conversely, a data source may hold overly broad permissions while a dashboard variable only filters superficially.

Check:

- Does the Viewer have permission to query the data source?
- Is the backend tenant header accurate?
- Does the data source proxy/auth use proper credentials?
- Does Explore allow direct querying?
- Are 401/403 query errors rendered as No data/empty state in the panel?

Do not resolve this by granting Admin or removing tenant filters. Grant minimum required permissions and retest with the real role.

### 12.4. Telemetry Pipeline and Freshness

When backend queries return no data, trace the pipeline:

~~~text
Application / exporter
    -> Agent / collector
    -> Scrape / log shipping / trace export
    -> Ingestion / distributor
    -> Storage / retention
    -> Query frontend / API
    -> Grafana data source
    -> Dashboard panel
~~~

Locate the first layer lacking data. For example:

- Prometheus target down: check scrape targets and exporters.
- Loki stream absent: check log agent, labels, and ingestion limits.
- Tempo missing traces: check OTLP exporter, collector queue, sampling, and tenant.
- Backend has data, yet Grafana cannot query: check URL, auth, datasource plugin, and permissions.

### 12.5. Partial Data

If a dashboard aggregates multiple clusters/regions, one source missing data can be masked by the remaining sources. Check coverage across labels/targets and clearly state when a panel shows partial results. Never conclude "the entire system is healthy" solely from the remaining series.

## 13. Cause Matrix and Quick Checks

| Cause Group | First Check | If PASS, Check Next |
|---|---|---|
| Time range | Select absolute range with a known event | Panel relative time, timezone, retention |
| Timezone | Switch browser/dashboard to UTC to compare | Timestamps in logs/traces |
| Refresh/ingestion | Check newest sample/log/trace timestamp | Scrape/collector lag, queues |
| Metric name | Run metric without selectors | Exporter/instrumentation/recording rule |
| Label selector | Add matchers one by one | Label names/values, casing, regex |
| Prometheus rate | Test a range window with enough samples | Scrape interval, step, min interval |
| Loki stream | Run minimal selector | Label mapping, tenant, retention |
| Loki parser/filter | Remove pipeline stages one by one | Field names, JSON/logfmt parsing |
| Tempo trace ID | Open a known-good trace ID | Tenant, retention, sampling |
| TraceQL | Filter only by service | Resource/span attributes, span status |
| Variable options | Preview/run variable query | Datasource UID, refresh policy, permissions |
| Multi-value/All | Select a single value first | Regex formatter, custom All value |
| Chained variables | Select parent variable first | Child variable refresh/dependencies |
| Datasource mapping | Run minimal query directly | UID, endpoint, tenant, auth |
| Transformation | Disable steps one by one in a test copy | Join keys, filter fields, reduce |
| Panel rendering | Explore has data, panel does not | Field config, unit, null mapping |
| Permission | Test Viewer and query errors | Folder, datasource, backend roles |

## 14. Lab A: Diagnosing No data Caused by Time Range

### 14.1. Objective and Lab Data

The lab dashboard includes a request rate panel for service `checkout`. A simulated event was recorded from **09:20 to 09:35 on 2026-12-08, timezone Asia/Ho_Chi_Minh**. The data is solely for practice; create or select a time range covering a corresponding event in your lab environment.

### 14.2. Scenario

A learner opens the dashboard in the afternoon and sees No data under `Last 15 minutes`. The learner knows an event happened in the morning and needs to reproduce it.

### 14.3. Steps

1. Record dashboard UID, panel ID, datasource UID, and initial time range.
2. Open the time picker and select absolute range 09:20–09:35 in Asia/Ho_Chi_Minh.
3. Check dashboard timezone and browser timezone.
4. Open panel Query options and check Relative time / Time shift.
5. Open Explore with the same datasource, query, and range.
6. Confirm a minimal query returns data before adding filters.
7. Restore the expected dashboard configuration and retest.

### 14.4. Reference Answer

- `Last 15 minutes` is a relative range anchored to now, excluding the morning event.
- An absolute range covering the known event reliably reproduces the data.
- If Explore has data in the absolute range while the panel stays empty, check panel relative time/time shift, transformations, and panel query options.
- If Explore is also empty, check timezone, retention, and datasource first.

**Pass:** the learner explains why changing the time range resolves the issue without confusing it with fixing a metric or widening selectors.

## 15. Lab B: Diagnosing No data Caused by Selector/Label

### 15.1. Objective

Identify the first matcher causing a Prometheus query to return empty and fix the selector against the verified lab schema.

### 15.2. Simulated Dataset

Metric labels:

~~~text
http_requests_total{
  service="checkout",
  environment="lab",
  status="200"
}
~~~

Initial broken query:

~~~promql
http_requests_total{
  service="checkout",
  env="lab"
}
~~~

### 15.3. Steps

1. Run `up` in Explore to verify the datasource has series.
2. Run `http_requests_total` with no selectors.
3. Add `service="checkout"`.
4. Add matcher `env="lab"` and record the result.
5. Inspect actual labels; observe the metric uses `environment`, not `env`.
6. Fix the selector in a test copy.
7. Add the status matcher after confirming matching series exist.

### 15.4. Answer

No data is caused by an incorrect label name. The datasource can remain healthy and the time range valid. Fixing the label name alone resolves it; there is no need to drop all filters or swap datasources.

**Pass:** the learner identifies the exact condition causing emptiness and proves it via minimal query + incremental selectors.

## 16. Lab C: Diagnosing Empty Variables, All, and Chained Variables

### 16.1. Objective

Distinguish empty variable options from empty panel queries, then verify multi-value/All interpolation and chained variable refresh order.

### 16.2. Scenario

The dashboard defines variables:

~~~text
environment -> cluster -> service
~~~

The default environment is `lab`, but the dashboard URL passes `var-environment=production`. The user lacks permissions or the production datasource does not exist in the lab; cluster/service variables turn empty.

### 16.3. Steps

1. Open Dashboard settings → Variables.
2. Record Current/Default/options for `environment`.
3. Check whether the URL contains `var-environment`.
4. Select a valid lab environment.
5. Wait for cluster options to refresh; pick an available cluster.
6. Select a valid service and inspect the panel query.
7. Test multi-value/All and inspect the interpolated query in Query Inspector.
8. Verify datasource UID and query permissions did not change unintentionally.

### 16.4. Reference Answer

- URL parameters can override current selections; default is not always current.
- Chained variables depend on parent variables; stale parent selections can leave child options empty.
- If a variable query uses a datasource UID absent from the lab or inaccessible to Viewer, options fail to populate as expected.
- For Prometheus multi-value selections, appropriate regex matchers/formatters may be needed; inspect the interpolated query instead of guessing.
- All is not a way to bypass security boundaries.

**Pass:** the learner locates the first empty variable, fixes its dependency/scope, and proves the panel query runs under single-value and All as required.

## 17. Lab D: Diagnosing Logs and Traces in the Same Time Window

### 17.1. Objective

Diagnose No data in Loki/Tempo while the overview dashboard has metrics, and determine whether the issue lies in selectors, time range, tenant, sampling, or correlation links.

### 17.2. Simulated Dataset

A lab checkout event:

- Prometheus has request counters during 09:20–09:35.
- Loki has log message `payment_upstream_timeout` at 09:24.
- Tempo has a reference trace within retention with resource service `checkout`.

This is illustrative data; if your lab lacks all three sources, mark untested parts as BLOCKED/NOT AVAILABLE.

### 17.3. Diagnostic Steps

1. Select an aligned absolute time range and timezone.
2. In Loki, run a minimal service selector, then add environment and line filters.
3. If Loki returns empty, check stream labels, tenant, ingestion, and retention.
4. In Tempo, look up the reference trace ID first.
5. Run TraceQL filtering only by service, then add environment/span status.
6. From the metrics panel, click the data link/exemplar and verify Tempo UID, tenant, and time range.
7. Test permissions and results as a Viewer.

### 17.4. Reference Answer

- Existing metrics do not prove logs or traces were ingested.
- Loki may use `service_name` while Prometheus uses `service`; never copy selectors blindly between sources.
- Tempo may miss traces due to sampling/retention or non-existent attributes.
- If direct queries succeed while dashboard links fail, inspect link parameters, datasource UID, and time range.

**Pass:** the learner separates source data gaps from correlation/drilldown issues and does not infer root cause from a single log or trace.

## 18. Troubleshooting: Symptoms and Remediation

| Symptom | Common Causes | How to Check |
|---|---|---|
| All panels show No data | Time range, datasource UID, tenant, or backend | Run minimal query in Explore; inspect source and range |
| Only one panel shows No data | Selector, panel relative time, transformation | Inspect query; drop filters one by one in a test copy |
| Last 15 minutes empty, historical has data | No recent traffic, ingest lag, or stopped scrape | Check latest sample and telemetry health |
| Absolute range has data, panel still empty | Panel-level relative time/time shift, panel filter | Check Query options and transformations |
| Changing browser timezone reveals data | Misread timestamp/timezone | Verify UTC/local offset and absolute range |
| `up` present, app metric missing | Exporter/instrumentation/recording rule or metric name | Inspect scrape target and metric family |
| Query has data after dropping a label | Wrong label name or value | Re-add matchers incrementally |
| Regex selector empty | Wrong matcher, interpolation, or escaping | Inspect interpolated query |
| Prometheus rate empty | Rate window lacks samples, scrape interval | Inspect `$__rate_interval`, Min step, and samples |
| Loki selector has data, filter empty | Different log text, wrong parser/filter field | Remove pipeline stages one by one |
| Loki has no streams | Tenant, labels, ingestion, or retention | Check agent, stream labels, and backend |
| Tempo has no traces | Sampling, retention, tenant, or wrong trace ID | Open known-good trace ID and inspect TraceQL |
| Variable options empty | Variable query, datasource UID, or permissions | Preview variable query and datasource |
| Selecting All returns No data | Exact matcher instead of regex/multi interpolation | Query Inspector; test single/multi/All |
| Chained variable empty | Parent changed while child kept stale value | Refresh top-down from parent |
| Explore has data, panel does not | Transformations, reducer, field config | Inspect response and disable steps in a copy |
| One target has data, another errors | Mixed datasource, permissions, or timeout | Inspect each target independently |
| Stat holds stale number | Last non-null or stale sample | Check timestamp, nulls, and scrape health |
| Query returns 401/403 | Authentication or permissions | Check Viewer, datasource, and backend policy |
| Query times out | Wide range, high cardinality, broad regex | Narrow scope properly; optimize query and backend |
| Imported dashboard empty | Different datasource UIDs, labels, or variables | Check mappings, queries, and label schemas |

### 18.1. Separating Query Errors from Render Errors

~~~mermaid
flowchart TD
    A[No data in panel] --> B[Inspect query]
    B --> C{Did backend return a response?}
    C -->|No| D[Time / selector / variable / source / permission]
    C -->|Yes| E{Does response contain rows/series?}
    E -->|No| F[Empty result: filter or telemetry]
    E -->|Yes| G[Transformation / reducer / field config / renderer]
    D --> H[Run minimal query in Explore]
    F --> H
    G --> I[Inspect panel step by step]
    H --> J[Restore conditions and verify]
    I --> J
~~~

### 18.2. When to Stop Investigating and Escalate to Owner

Escalate to the backend/data source owner when:

- Datasource fails to connect or rejects authentication.
- Prometheus targets/scrapes disappear across multiple dashboards.
- Loki ingestion/tenant or retention has issues.
- Tempo stops ingesting traces or tenant search fails.
- Queries risk crossing tenant boundaries or exposing sensitive data.
- High query load threatens backend stability.

Dashboard authors should never alter backend credentials, tenant headers, or retention policies solely to make a panel show numbers.

## 19. Case Study: No data After Changing the Service Variable

### 19.1. Context

An SRE team receives a report that the Checkout health dashboard suddenly lost request rate and p95 panels. Prometheus data source Save & test passes, and other dashboards still show data.

The dashboard uses variables:

~~~text
environment -> cluster -> service -> route
~~~

Following a deployment, the team renamed the telemetry pipeline label from `app` to `service_name`. The existing dashboard still referenced `app` in its variable queries and panel selectors.

### 19.2. Initial Observations

| Component | Status |
|---|---|
| Prometheus datasource | Save & test succeeded |
| `up` query | Returns series |
| Request metric without selector | Returns series |
| `environment` variable | Has options |
| `cluster` variable | Has options |
| `service` variable | Empty |
| Request rate panel | No data |
| p95 panel | No data |

### 19.3. Investigation

1. Record current/default values and the absolute time range.
2. Open the `service` variable and observe its query references label `app`.
3. Run a query checking the new labels on the metric:

~~~promql
count by (service_name, environment) (
  http_requests_total
)
~~~

4. Results show `service_name="checkout"` and no `app` label.
5. Update the variable query in a test dashboard to query `service_name`.
6. Check panel queries still filtering on `app`; update each selector to `service_name` matching the actual schema.
7. Check the chained `route` variable and data links.
8. Select `checkout` and verify request rate/p95 show data and links open properly.

### 19.4. Root Cause

Neither the datasource nor the time range was broken. The telemetry schema changed a label name, but **dashboard variables and panel selectors were not updated in sync**. An empty `service` variable caused dependent queries to become non-matching selectors.

### 19.5. Preventive Measures

- Manage metric/label schema changes as API contracts.
- Validate variable queries and panel selectors in CI/staging.
- When renaming labels, update panels, chained variables, annotations, and links together.
- Use canary dashboards and known-good datasets.
- Add telemetry health alerts to distinguish zero-traffic services from lost scrapes/ingestion.

**Lesson:** A passing Save & test does not prove variables or queries can locate series; validating underlying queries and label schemas is a separate step.

## 20. Documentation, Remediation, and Recurrence Prevention

### 20.1. Issue Template

~~~text
Issue ID:
Dashboard UID / panel ID:
Datasource type / UID:
Grafana version:
Environment / tenant:
Absolute time range / timezone:
Variable current/default/options:
Original query:
Interpolated query:
Expected result / known event:
Actual: No data / zero / error / partial / stale
Explore result:
Inspector result:
First condition causing empty result:
Root cause:
Fix:
Regression tests:
Owner / reviewer:
~~~

### 20.2. Root Cause Classification

| Category | Examples | Typical Owner |
|---|---|---|
| Dashboard/time | Relative range, timezone, panel time shift | Dashboard owner |
| Query/schema | Metric/label/LogQL/TraceQL changed | Observability/instrumentation owner |
| Variables | Options, All, chained dependencies | Dashboard owner |
| Datasource/permissions | UID, auth, tenant, backend access | Grafana/platform owner |
| Telemetry pipeline | Scrape, log shipping, trace export, retention | SRE/telemetry pipeline owner |
| Panel rendering | Transformation, reducer, plugin | Dashboard/plugin owner |

An issue can span multiple owners; assign one coordinator responsible for tracking through verification.

### 20.3. Post-Fix Verification

1. Reproduce with the same absolute time range and scope.
2. Run the minimal query to verify the backend.
3. Re-add filters/variables incrementally.
4. Test single, multi-value, and All selections.
5. Inspect Explore and panel Inspector.
6. Test Viewer access, links, and correlated sources.
7. Re-run regression cases and record evidence.

Never close an issue merely because a panel shows a number. Confirm **the right metric, right tenant, right time range, and right interpretation**.

### 20.4. Prevention

- Build dashboard variables from standardized labels.
- Review metric/log/trace schemas and label changes during code review.
- Use known-event absolute ranges for regression tests.
- Add telemetry health panels and distinguish No data from zero.
- Audit variable defaults after deployments and datasource mappings across environments.
- Monitor retention, ingestion lag, scrape health, and sampling.
- Use Query Inspector whenever panels and Explore disagree.
- Never replace empty variables automatically with wildcards or zeros.

## 21. Self-Check Exercises and Checklist

### Exercise A — No data or Zero?

**Scenario:** A 5xx ratio panel returns No data, and request rate also returns No data. Can you report 0% errors?

**Answer:** No. The query lacks data to evaluate. Check time range, source, scrape/ingestion, and selectors first.

### Exercise B — `up` Present, App Metric Missing

**Scenario:** `up` returns series, while `http_requests_total` is empty.

**Answer:** Prometheus has target health data, but the application metric may be uninstrumented/unscraped, renamed, or not yet emitted. Check the exporter and metric schema.

### Exercise C — Wrong Label

**Scenario:** The metric has label `environment`, while the query uses `env="lab"`.

**Answer:** The selector does not match the schema. Check actual labels and fix the exact name without dropping all filters.

### Exercise D — Empty Last 15 minutes

**Scenario:** The incident occurred in the morning, and the learner opens the dashboard in the afternoon.

**Answer:** The relative range excludes the incident. Use a verified absolute range and proper timezone.

### Exercise E — Loki Parser

**Scenario:** Stream selector returns logs, yet adding `| json | level="error"` returns empty.

**Answer:** The `level` field may not exist, the parser may fail to parse JSON, or the value differs. Test each stage and inspect sample logs.

### Exercise F — Tempo Trace

**Scenario:** TraceQL returns no traces while request metrics have data.

**Answer:** Sampling, retention, trace export, tenant, or resource attributes may differ. Open a known-good trace ID and run a minimal service query.

### Exercise G — All

**Scenario:** Selecting a single service shows data, while selecting All returns No data.

**Answer:** Check multi-value interpolation, exact/regex matchers, and custom All value; inspect the actual query in Inspector.

### Exercise H — Chained Variable

**Scenario:** Switching `environment` from `lab` to `staging` leaves `cluster` holding an invalid previous value.

**Answer:** Refresh and reselect variables top-down from parent to child; identify the first empty variable.

### Exercise I — Explore Has Data, Panel Empty

**Scenario:** Explore returns 100 rows, while the Table panel displays nothing.

**Answer:** Inspect transformations, join keys, filters, Organize fields, and panel-specific query options.

### Exercise J — Save & test

**Scenario:** Datasource Save & test passes, yet the panel shows no metrics.

**Answer:** Datasource connectivity does not prove metrics, labels, or time ranges exist. Run a minimal query and verify the backend.

### Exercise K — No data from Retention

**Scenario:** Last week's trace ID cannot be found, while today's traces open fine.

**Answer:** Check retention and sampling. Older traces may have expired; do not conclude the plugin is broken from that single ID.

### Exercise L — Partial Data

**Scenario:** A dashboard aggregates three clusters; two have data while one lost scrapes.

**Answer:** The result is partial and does not represent the entire system. Inspect coverage/target health and clearly indicate the missing portion.

### No data Investigation Checklist

**Time and Source**

- [ ] Record dashboard UID, panel ID, and datasource UID/type.
- [ ] Check absolute/relative range, timezone, and panel relative time/time shift.
- [ ] Check retention, scrape/ingestion lag, and latest sample.
- [ ] Verify datasource URL, tenant, auth, and permissions.

**Query and Variables**

- [ ] Run a minimal query in Explore.
- [ ] Add selectors/filters incrementally.
- [ ] Verify metric names, labels, and values.
- [ ] Check variable current/default/options and the interpolated query.
- [ ] Test single, multi-value, All, and chained variables.
- [ ] Distinguish Prometheus rate window/step from dashboard time range.
- [ ] For Loki, inspect stream selector and each parser/filter stage.
- [ ] For Tempo, inspect trace ID, TraceQL attributes, sampling, and retention.

**Panel and Conclusion**

- [ ] Check Query Inspector / Panel Inspector.
- [ ] Check transformations, expressions, joins, and reducers.
- [ ] Distinguish No data, zero, error, partial, and stale.
- [ ] Never change No data to zero/Healthy without evidence.
- [ ] Verify again with a known event and the proper role.
- [ ] Record root cause, fix, owner, and regression tests.

## 22. References

### Grafana

- [Grafana — Dashboard time range controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/use-dashboards/): time picker, timezone, and dashboard interactions.
- [Grafana — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): dashboard variables, options, dependencies, and interpolation.
- [Grafana — Add template variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Query, Custom, Data source, Multi-value, and Include All.
- [Grafana — Query Inspector / Panel Inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): query, data, stats, and errors.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): transformations and how responses are reshaped.
- [Grafana — Configure query options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): relative time, time shift, and query options.

### Prometheus, Loki, and Tempo

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, labels, instant and range queries.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, and histogram quantiles.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): stream selectors, line filters, parsers, and metric queries.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): resource/span attributes and trace queries.
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/): telemetry attribute names and conventions.

**Key takeaway:** **No data does not mean zero, and a query returning data does not mean the panel is accurate.** Check in order: time range/timezone/retention → datasource/tenant → minimal query → selectors/labels → variables and interpolation → transformations/reducer → links and permissions. Use Explore and Query Inspector to pinpoint exactly where data disappears; check Prometheus, Loki, and Tempo independently because each source has its own schema, retention, and query semantics. Change one factor at a time, maintain proper scope, and verify with a known event before drawing conclusions or editing dashboards.
