# Selecting the Log Source and Querying by Service, Environment, and Time

## 1. Objective: Find the Right Logs for the Right Service in the Right Time Range

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents. Within the **Logs Visualization** chapter, this lesson focuses on the first three decisions during an investigation: **selecting the right log source, filtering for the right service/environment, and scoping the time range to inspect**.

Suppose a user reports that production checkout is returning payment errors at 14:10. A log query that only filters for the keyword `error` can return thousands of lines from staging, catalog, workers, gateways, and unrelated services. A query that only filters `service_name="checkout"` without scoping the time range can pull multiple days of data. A query that selects the wrong Loki datasource or tenant can return empty results even when the actual logs exist in another source.

After this lesson, you will be able to:

1. Select the right **Grafana data source** and distinguish the log storage backend from the service/labels inside the logs.
2. Identify the **label schema, structured metadata, and parsed fields** of a log source.
3. Write filters by **service, environment, and region/cluster** using LogQL or the query language of the corresponding datasource.
4. Use the **dashboard time picker**, timezone, query range, and time window to scope the investigation window accurately.
5. Create **dashboard variables** for service/environment and understand how single-select, multi-select, and All are interpolated.
6. Use Explore, Logs visualization, Table, and Query Inspector to verify queries and results.
7. Optimize selectors, line filters, parsers, and limits, and avoid labels with excessively high cardinality.
8. Correlate logs with Prometheus metrics and Tempo traces while preserving the proper scope and access permissions.

> **Example Scope:** The LogQL queries use **Grafana Loki** with assumed labels `service_name`, `environment`, `region`, and `cluster`. Real systems may use `app`, `service`, `namespace`, or other names. For Elasticsearch/OpenSearch, CloudWatch, or other datasources, the query syntax and variables may differ; keep the same mindset of selecting source, scope, and time, while using that plugin's query language.

## 2. Distinguishing Data Source, Service, and Log Stream

Three concepts are frequently mixed up:

| Component | Example | Role |
| --- | --- | --- |
| **Data source** in Grafana | `Loki-Production` | Selects the backend/plugin to which Grafana sends the query |
| **Tenant/workspace** of the backend | Production tenant or logs workspace | Defines the data scope the datasource is permitted to read |
| **Service label** in the log stream | `service_name="checkout"` | Selects logs belonging to the service |
| **Environment label** | `environment="prod"` | Distinguishes production, staging, dev |
| **Time range** | 14:00–14:30 | Selects events within the investigation window |
| **Line content/parsed fields** | `level="error"`, `status_code=503` | Filters content or attributes of individual log entries |

Selecting a datasource **does not automatically filter by service**. Selecting `service_name="checkout"` **does not automatically select production** if the same label exists across multiple environments. The time picker also does not automatically guarantee the datasource is querying the right tenant.

A good dashboard makes all three explicit:
- **Source:** Loki production or the datasource for the right tenant.
- **Target:** specific service/environment/region.
- **Time:** a window suited to the incident or operational question.

## 3. Identifying the Log Source Before Writing a Query

In Grafana, a data source is the connection configuration to a backend. For Loki, the datasource typically contains the endpoint URL, authentication, TLS, and tenant/header configuration depending on the architecture.

Before querying, verify:

1. **Datasource name** used by the dashboard or Explore.
2. **Plugin type**: Loki, Elasticsearch/OpenSearch, CloudWatch, or a compatible datasource.
3. **Environment/tenant**: do production and staging share a backend or use separate datasources?
4. **Access permissions**: which tenant, namespace, or index is the current account permitted to read?
5. **Connectivity and health**: is the datasource working, or are there timeouts or authentication errors?
6. **Data source ingestion and retention**: are logs being shipped to this backend or another system?
7. **Actual label/field names**: is the service named `service_name`, `app`, or `service`?

For example, an organization might have:
- `Loki-Prod`: production logs.
- `Loki-NonProd`: staging/dev logs.
- `CloudWatch-Edge`: gateway access logs.
- `Tempo-Prod`: traces, not a log datasource.

These names are examples only. Do not infer that a datasource exists from a dashboard name. Open **Connections/Data sources** or the datasource selector in Explore according to granted permissions, and inspect the plugin and run a test query before building a panel.

### 3.1. Do Not Misuse a Metrics Datasource to Search for Log Lines

Prometheus stores **time series metrics**; Loki stores **log entries/streams**. PromQL can tell you that the 5xx rate increased, but it does not return raw log messages. LogQL can find timeout lines, but counting log lines does not automatically equal the number of failed requests. Tempo stores traces/spans; a trace query is not raw logs either.

Choosing the right source from the start avoids querying LogQL syntax in Prometheus or looking for a trace ID in a panel without the corresponding datasource.

## 4. Exploring the Log Schema: Labels, Structured Metadata, and Line Content

A log entry typically has at least:
- **Timestamp** used by the backend for indexing/display.
- **Stream labels** describing the log source/group.
- **Log line** containing the message, which may be plain text or JSON/logfmt.
- **Structured metadata** if supported by the backend and pipeline, for structured attributes that do not need to be indexed as labels.
- **Parsed fields** extracted at query time for filtering or display.

Example of a Loki log stream:

```text
{service_name="checkout", environment="prod", region="ap", cluster="payments-a"}
```

A JSON log line inside the stream:

```json
{
  "timestamp": "2026-12-08T07:10:12.421Z",
  "level": "error",
  "message": "upstream payment timeout",
  "route": "/payment",
  "status_code": 504,
  "trace_id": "0123456789abcdef0123456789abcdef"
}
```

**Distinctions:**
- `service_name`, `environment`, `region`, and `cluster` in the example are **stream labels**.
- `level`, `message`, `route`, `status_code`, and `trace_id` reside inside the **JSON line** until a parser extracts them.
- `trace_id` can be suitable for correlation, but generally should not become an indexed stream label due to very high cardinality.
- The timestamp inside JSON does not automatically replace the log entry timestamp stored by Loki. To use that timestamp as the primary time, an appropriately configured ingest pipeline is required.

Do not assume a field visible in the Logs panel is already an indexed label. Queries must use the right syntax and target the right data layer.

## 5. Selecting the Right Service and Environment with a LogQL Stream Selector

With Loki, a LogQL log query typically begins with a **stream selector** to pick a group of logs. Assuming the actual labels are `service_name` and `environment`:

```logql
{service_name="checkout", environment="prod"}
```

The query above selects log streams for the checkout service in production within the **time range sent by Grafana along with the query**.

If you want to narrow further by region and cluster:

```logql
{service_name="checkout", environment="prod", region="ap", cluster="payments-a"}
```

**Conditions that must hold:**
- The label exists in the stream.
- The value matches exact spelling/case and conventions.
- `prod` is actually the source's environment name.
- The labels are present on the target streams; if a label is missing, an equality selector will not match.
- The datasource/tenant contains that data.

### 5.1. When the Schema Uses Different Label Names

The source may use:

```logql
{app="checkout", env="production", namespace="payments"}
```

This is a different schema; do not copy a `service_name/environment` selector without checking. Open the **Label browser/Explore** or run an exploratory query supported by the datasource to see actual labels and values.

### 5.2. Selecting Multiple Services or Environments with Regex

If the dashboard supports multi-select, you can use a regex matcher:

```logql
{service_name=~"checkout|catalog", environment="prod"}
```

When using a Grafana variable, a common syntax is:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
```

`${service:regex}` interpolates one or more values in Grafana's regex format. How the All value and formatter behave depends on the variable configuration. For the All option, an appropriate custom All value such as `.*` is often needed; verify the query preview so you do not accidentally create a selector that matches incorrectly.

**Do not use overly broad unconditional regexes** on large backends. Start with selective labels and a narrow time range.

## 6. Three Mandatory Filters: Service, Environment, and Time Range

When opening a dashboard for investigation, confirm three values:

| Filter | Example | Why It Is Needed |
| --- | --- | --- |
| **Service** | `checkout` | Avoid mixing logs from catalog, worker, gateway |
| **Environment** | `prod` | Avoid confusing staging errors with production |
| **Time range** | 14:00–14:30 on incident day | Avoid reading stale logs or excessive data |

A basic query for an incident:

```logql
{service_name="checkout", environment="prod"}
```

A query filtering further for errors:

```logql
{service_name="checkout", environment="prod"} |= "error"
```

A query searching for timeouts:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

Filter by service/environment in the **selector** first, and then filter line content. If you only use `|= "error"` with an overly broad selector, the backend must process many unrelated streams and the results are hard to read.

**Note:** the log level `error` may appear in different casing, or only inside a JSON `level` field; searching for the string `error` does not guarantee capturing all errors.

## 7. Dashboard Time Picker: How Is the Time Range Passed?

Grafana dashboards have a global time picker, for example:
- `Last 5 minutes`
- `Last 30 minutes`
- `Last 6 hours`
- An absolute range from 14:00 to 14:30 on the day of the incident.

For a **range** log query, Grafana sends the selected time range to the datasource. Normally, you do not need to write start/end timestamps directly into the LogQL selector to bound logs in a panel.

A proper workflow:
1. Select service/environment first or verify variables.
2. Set the time picker to the incident window.
3. Run the range query in Explore.
4. Check the first/last log timestamps and display order.
5. Expand the time range when before/after context is needed.

### 7.1. Dashboard Time Range Differs from the Range Selector in a LogQL Metric Query

A **log query** such as:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

is bounded by Grafana's from/to.

By contrast, a **metric query** such as:

```logql
count_over_time(
  {service_name="checkout", environment="prod"} |= "timeout" [5m]
)
```

has a range selector `[5m]` to compute **the number of log lines in a 5-minute window at each evaluation point**. The dashboard time picker determines the time axis of the result; `[5m]` determines the aggregation window per point. These two concepts do not replace each other.

### 7.2. Relative and Absolute Time

- **Relative** (`Last 30m`) slides with the current time; suitable for on-call shifts.
- **Absolute** (`14:00–14:30 on 2026-12-08`) locks the exact event window; suitable for postmortems and incident sharing.
- **Timezone** affects how viewers read hours on the axis; backends usually store timestamps in epoch/UTC. Always verify the offset when cross-referencing CI/CD, application logs, and Grafana.
- **Ingestion lag** causes logs to appear later than the event time; do not confuse ingest time with event time.

When investigating historical events, use absolute time or share the dashboard with explicit from/to. A `Last 30m` URL opened the next day will display a different interval.

## 8. Choosing the Right Query Type and Log Visualization Mode

With Loki in Grafana, learners commonly encounter two contexts:

| Context | Purpose | Result |
| --- | --- | --- |
| **Range log query** | View log entries in a time range | Chronological list of log lines |
| **Instant/metric query** | Retrieve statistical results at an evaluation time or a series over time depending on mode | Counts/rates/aggregations from logs |

Option names in the editor may vary by version. For **reading log lines**, use an appropriate Logs/Range query; for a panel charting **error lines per minute**, use a LogQL metric expression such as `count_over_time` or `rate` with an appropriate range query configuration.

Visualization:
- **Logs**: read lines, timestamps, labels, context, and search.
- **Table**: view parsed/aggregated fields in columns.
- **Time series**: plot log counts/rates over time.
- **Stat**: display a single aggregated value such as error count in a window; the window and reducer must be clearly stated.

Do not use a Stat count as proof that you have read all log entries; it is an aggregation.

## 9. Creating Dashboard Variables for Service and Environment

A dashboard shared across multiple services can define variables so viewers do not have to edit queries manually.

### 9.1. Service Variable

In **Dashboard settings → Variables** (menu names vary by version):
1. Create a variable named `service`.
2. Choose type **Query** and the appropriate Loki datasource if the plugin supports query variables.
3. Fetch the list of values from the actual label, e.g. `service_name`.
4. Enable multi-value if viewers need to compare multiple services.
5. Enable Include All option if needed; set a meaningful All value, usually `.*` when using a regex matcher.
6. Check preview values; do not let the variable return staging services when the dashboard is meant to be prod-only.

Some versions/plugins may use query variable syntax like `label_values(...)`; syntax and options depend on the datasource plugin. Use the available variable query editor to create the right type, without assuming one syntax applies to every backend.

### 9.2. Environment Variable

Create an `environment` variable based on the actual label, for example:
- `prod`
- `staging`
- `dev`

If a dashboard is dedicated to production, you can set the default to `prod` and hide/lock the choice as intended, but **RBAC and tenant permissions must still be enforced at the datasource**. Variables are only a UI filter, not a security boundary.

### 9.3. Variable Interpolation in LogQL

An example query:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
```

If only a single exact service is selectable, you can use an equality matcher with the appropriate formatter. For multi-value, use the regex formatter and `=~`. Inspect **Query preview** to see what regex/escaping Grafana generated; never assume All or values containing dots or hyphens are handled properly without testing.

### 9.4. Variable Ordering and Dependencies

If `service` values depend on `environment`, the `environment` variable must be defined first and the service variable query must reference the environment properly. When switching environments, check whether `service` refreshes its values or retains a service that does not exist in the new environment.

Do not create circular variable dependencies, and do not let a default `All` accidentally make queries overly broad.

## 10. Filtering Log Content: Line Filters First, Parsers After

After the stream selector, LogQL supports common **line filters**:

| Operator | Meaning | Example |
| --- | --- | --- |
| `|= "timeout"` | Line contains string | Find timeouts |
| `!= "healthcheck"` | Line does not contain string | Exclude healthcheck logs |
| Regex line filter | Regex matches | Search multiple patterns |
| `!~ "debug"` | Regex does not match | Exclude debug lines |

Example:

```logql
{service_name="checkout", environment="prod"}
  |= "timeout"
  != "healthcheck"
```

Line filters operate on **log line content**. If `level` is a JSON field, `|= "error"` is a raw string search, not a typed field filter. Parsers and field filters are more appropriate when structured filtering is needed.

**Performance:** simple substring matching is usually easier to optimize than broad regexes. Use the selector first, distinctive strings next; avoid `.*` regexes or complex expressions across huge stream counts when a specific label can be selected.

## 11. Parsing JSON or logfmt to Filter by Field

If the log line contains JSON:

```logql
{service_name="checkout", environment="prod"}
  | json
  | __error__=""
  | level="error"
```

Query:
1. Select streams by service/environment.
2. Parse JSON fields.
3. Keep lines where the parser did not report an error via `__error__=""`.
4. Filter the `level` field equal to `error`.

Finding HTTP status codes from JSON:

```logql
{service_name="checkout", environment="prod"}
  | json
  | __error__=""
  | status_code >= 500
```

Numeric conditions depend on the parser extracting the field and its data type; verify in Explore if the field does not parse as numeric as expected.

For logfmt:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | __error__=""
  | level="error"
```

**Do not parse everything upfront** if a line filter is enough to narrow the dataset. Pipeline parsers have a cost; choose the right selector and filters first, and parse the fields you need.

### 11.1. Parser Errors Should Not Be Hidden

`__error__=""` excludes log entries that have parser errors from the results. This is useful when you want to view **validly parsed JSON lines**, but if the goal is to investigate why a log schema changed, filtering out parser errors can hide an important clue.

During debugging:
- Run the query with only the selector.
- Add `| json` and observe `__error__`.
- Inspect lines that failed to parse.
- Only add `__error__=""` when the true goal is the set of valid parsed entries.

## 12. A Complete Sample Query by Service, Environment, and Time

Suppose the dashboard variables are `service`, `environment`, and the time picker has the incident window selected. Query for JSON error logs:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  |= "payment"
  | json
  | __error__=""
  | level="error"
```

If you want to add a region variable:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}", region=~"${region:regex}"}
  |= "payment"
  | json
  | __error__=""
  | level="error"
```

**Conditions:** the `region` label must exist on the streams, the `region` variable must be configured, and the formatter must fit multi-select. If region only lives inside the JSON line, the selector `{region=...}` will not match; parse first and then filter the field:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  | json
  | __error__=""
  | region=~"${region:regex}"
  | level="error"
```

Do not mechanically use both approaches simultaneously. Choose the filtering layer based on the actual schema.

## 13. Structured Metadata and High-Cardinality Fields

Attributes such as `trace_id`, `request_id`, `user_id`, URLs with query parameters, or session IDs can have **very many distinct values**. Turning each value into a stream label can cause the number of streams/index cardinality to grow rapidly.

Common design rules:
- Use stable labels with bounded value sets for **service, environment, region, cluster, namespace, and level** if appropriate for the architecture.
- Use **structured metadata** or parse from the log line for high-cardinality values like trace/request IDs, when supported by the Loki version/pipeline.
- Do not put emails, tokens, raw URL queries, or personal data into indexed labels.
- Do not turn every `route` containing dynamic IDs into a label; normalize route templates when grouping is needed.
- Check the ingestion pipeline, schema, and how structured metadata is queried for your version.

Example stream labels:

```text
{service_name="checkout", environment="prod", region="ap"}
```

JSON fields or structured metadata:

```text
trace_id="012345..."
request_id="req-..."
route="/orders/{order_id}"
user_id="..."
```

When you need to look up a trace ID, query via the appropriate parsing/metadata mechanism; do not create a new indexed label for every trace ID just to make the selector look convenient.

## 14. Querying by Time and Event: Which Timestamp Is Being Displayed?

Multiple timestamps can exist in a log investigation:

1. **Event timestamp**: when the application recorded the event.
2. **Ingestion timestamp**: when the collector/backend received the log.
3. **Grafana display time**: the timestamp displayed according to the dashboard/browser timezone.
4. **Timestamp in a JSON field**: a text/field value that may differ from the log entry timestamp.

If the ingest pipeline does not parse the timestamp inside the log body, Loki may still sort by the timestamp assigned at ingest/collector time. A JSON `timestamp` field displayed in the line does not automatically alter the order/time index.

### 14.1. Example of Time Skew

The application logs an event at `14:10:00 +07:00`, but the collector sends it to Loki at `14:10:45 +07:00`. If the dashboard is set to 14:09–14:11, the log may appear near 14:10:45 depending on the ingest timestamp. When correlating alerts/metrics, pipeline lag must be understood.

### 14.2. Timezone Does Not Alter Source Data

Grafana can display local time or UTC; switching timezone changes how time is read, not when the event occurred. When reporting an incident:
- State the timezone explicitly or use ISO 8601 with an offset.
- Cross-check with CI/CD and Alerting timestamps.
- Do not compare `14:10` without an offset against `14:10Z` as the same instant.
- If clock skew is suspected, check NTP/clock sync and the collector pipeline.

## 15. Query Range, Limit, Direction, and Number of Displayed Lines

The Logs panel/Explore typically has a **limit** on returned log entries and may have a direction such as newest-first/oldest-first. Exact names and placement depend on the version.

| Option | Effect | What Not to Infer |
| --- | --- | --- |
| **Limit** | Caps the number of log entries returned/rendered | Not the total number of events in the interval |
| **Direction** | Newest-first or oldest-first line order | Does not change the time range |
| **Query range** | Time interval the backend searches | Not the duration of each metric window |
| **Line wrapping** | How long lines are displayed | Does not alter log content |
| **Deduplication** if available | Merges identical lines according to mode | Does not prove the backend recorded only one event |
| **Refresh** | When the panel/Explore re-runs the query | Does not make event ingestion faster |

If the limit is 1,000 and the panel returns all 1,000 lines, there may be more within the range. Do not use the number of visible rows to report total errors; use a metric query such as `count_over_time` with an explicit scope/window, or an appropriate backend aggregation.

For finding recent events, newest-first can be convenient. For reconstructing an incident, oldest-first within an absolute time range helps read in chronological order. Verify the actual timezone and sort order after changing direction.

## 16. Query Optimization: Reduce Data Before Parsing

A maintainable query chain typically follows this order:

1. **Select the right datasource/tenant.**
2. **Scope the dashboard time range** appropriately.
3. **Stream selector** by service/environment/region.
4. **Line filter** with distinctive strings if applicable.
5. **Parser** JSON/logfmt when fields are needed.
6. **Field filters** by level/status/route.
7. **Format/transform** for presentation or aggregation.

Example:

```logql
{service_name="checkout", environment="prod", region="ap"}
  |= "timeout"
  | json
  | __error__=""
  | status_code >= 500
```

Avoid starting with an overly broad query:

```logql
{environment=~".+"}
  |~ "(?i).*(error|exception|timeout).*"
  | json
```

Broad queries like the one above can read huge numbers of streams and parse many unrelated lines. When system-wide search is needed, use a short time range, selective selectors, and controlled expansion.

### 16.1. Line Filter Before Parser

If the string `timeout` appears in the log line, applying `|= "timeout"` before `| json` generally reduces the number of lines to parse. However, do not filter by keyword if the schema does not guarantee the message contains that word; for example, `level="error"` can exist without the word error in the message body.

Optimization must preserve **correct semantics**: a fast query that drops the exact log type under investigation is not a good query.

### 16.2. Avoid Overly Broad Regexes

Regex is useful when there are multiple spellings or patterns. However, prefer:
- Exact label matchers for service/environment.
- Exact line filters when keywords are clear.
- Bounded, specific regexes.
- Parsers only when needed.

If using `|~ "(?i)timeout|deadline exceeded"`, verify the regex syntax and results on a small time range before placing it in a shared dashboard.

## 17. LogQL Metric Queries: Counting Log Lines Does Not Equal Counting Requests

When plotting error log line counts over time, use a metric query. For example, counting timeout logs in each 5-minute window:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

This is **the number of matching log lines in each 5-minute window**, not automatically the number of failed HTTP requests:
- One request can emit multiple log lines.
- A failed request might produce no log.
- Retries can generate multiple events.
- The logging pipeline can drop or sample logs.

If you want log lines per second, `rate` can be suitable with a log range selector:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Clearly label the unit as **log lines/second**. Do not title a panel `HTTP error rate` for a query that counts timeout lines.

### 17.1. When Counting by Level

If JSON logs have a `level` field:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="prod"}
      | json
      | __error__=""
      | level="error"
    [5m]
  )
)
```

The query returns the number of successfully parsed log lines with level error in the window. If a field is missing or fails to parse, that line is excluded from the result; when investigating schema changes, a separate query is needed to detect parse errors.

## 18. Explore: Testing Queries Before Putting Them on a Dashboard

**Explore** is suited for learning the schema and validating queries without cluttering the main dashboard.

Workflow:
1. Open **Explore**.
2. Select the right **Loki datasource/tenant**.
3. Open the label browser or datasource query builder if available.
4. Verify the `service_name` label and values.
5. Select service `checkout`.
6. Verify the `environment` label and select `prod`.
7. Set the absolute incident time range.
8. Run the basic selector first.
9. Add line filters, parsers, and field filters step by step.
10. Inspect first/last logs, labels, parsed fields, and query errors.
11. Use Query Inspector/Query details when needed to inspect the executed query, request, response, or statistics provided by the version.
12. Only after the results are accurate, move the query to a dashboard panel.

### 18.1. Query Builder and Code Mode

Some versions of the Loki editor provide **Builder** to select labels/filters, and **Code** to write LogQL. Builder is useful for discovering labels; Code mode is useful when queries involve complex pipelines, parsers, aggregations, or regexes.

When switching between the two modes, re-read the generated query. Do not assume the UI builder preserves the entire pipeline if subsequent actions alter the structure.

## 19. Logs Visualization, Table, and Time Series: Choosing the Right View

| Panel | Use When | Example |
| --- | --- | --- |
| **Logs** | Reading entries, timestamps, labels, and messages | Checkout timeouts over 15 minutes |
| **Table** | Comparing structured fields | `service`, `route`, `status_code`, `duration_ms` |
| **Time series** | Viewing log counts/rates over time | Timeout log lines/5m |
| **Stat** | A single aggregated count or rate | Error log lines in the selected window |
| **Explore** | Testing queries and drilling down | Finding a trace ID from a log |

The Logs panel can display labels/fields and allow opening context or filtering by value depending on the version. A Table panel may require JSON parsing/transformations first so fields appear as columns.

**Do not confuse display transformations with source data:** renaming a field, hiding a column, or formatting a timestamp does not modify the stored log line.

## 20. Combining Dashboard Variables and Data Links

A service-level dashboard may have:
- `environment`
- `service`
- `region`
- `cluster`

Using variables in LogQL:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}", region=~"${region:regex}"}
```

Prometheus metric panels and Loki log panels should use **the same variable semantics**. However, you must verify different label names that may need mapping:
- Prometheus: `service`
- Loki: `service_name`
- Prometheus: `env`
- Loki: `environment`

Do not assume two datasources share the same label schema.

A data link from a metric to logs can preserve `from/to` and service/region variables if the target dashboard/datasource supports them. When clicking from a series with specific labels, prefer passing **clicked series labels**; if the link only preserves a dashboard variable `service=All`, it may open an overly broad scope.

Do not pass raw log messages, tokens, or personal information in URLs. A Trace ID can be used to open Tempo when a real ID and corresponding permissions exist.

## 21. Linking Logs with Prometheus Metrics

An incident investigation often starts with a metric:
- 5xx rate spikes.
- p95 latency increases.
- Request rate is steady or climbs.
- Pending DB connections rise.

Then open Loki logs to see **the specific errors recorded**.

Example metric query (assumed names):

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
```

LogQL searching for timeouts in the same service/environment/region:

```logql
{service_name="checkout", environment="prod", region="ap"}
  |= "timeout"
```

**Correlation conditions:**
- Same actual service and environment.
- Same region/cluster if the metric is partitioned that way.
- Consistent time window, accounting for ingest lag.
- The metric measures HTTP responses; the log query measures **log lines**. Do not divide the two quantities without a defined relationship.
- Labels `service` and `service_name` are mapped correctly.

A panel showing high 5xx rate alongside timeout logs is **evidence supporting a hypothesis**, not automatic proof that timeout is the sole root cause. Check upstream/dependencies and traces as well if available.

## 22. Linking Logs with Tempo Traces

Logs may contain `trace_id` or `span_id`. When the log line is parsed or structured metadata is available, Grafana can support **derived fields/trace correlation** depending on configuration and version.

Example JSON log:

```json
{
  "service_name": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "upstream timeout",
  "trace_id": "0123456789abcdef0123456789abcdef"
}
```

An illustrative query:

```logql
{service_name="checkout", environment="prod"}
  | json
  | __error__=""
  | level="error"
```

If `trace_id` is extracted and the datasource mapping is configured, users can open the corresponding trace. **Do not assume** every Logs panel automatically has a Tempo link; datasource, derived field, trace ID format, tenant, and permissions must be configured.

Illustrative TraceQL finding checkout traces with duration greater than 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

One trace does not represent all requests: sampling, retention, and ingest coverage can cause missing data. Use traces to analyze a specific request/span, not as a count of HTTP failures.

## 23. Security: Log Data and Datasource Permissions

Logs often contain more sensitive information than metrics:
- Authorization headers, session tokens, cookies.
- Emails, phone numbers, user IDs, IP addresses.
- Query strings, request/response bodies.
- SQL parameters or business data.
- Trace IDs linked to request details.

**Safe practices:**
1. Redact secrets/PII **before ingest** whenever possible; do not rely on hiding fields on a dashboard.
2. Grant datasource/tenant read permissions by role and service/team.
3. Do not embed credentials in LogQL, dashboard URLs, or annotations.
4. Avoid labels containing personal identifiers/high cardinality.
5. Audit who can view Explore, export/download, or open log context.
6. Set retention and auditing according to data policy.
7. When sharing screenshots/queries, verify line content does not leak secrets.
8. With multi-tenant Loki, ensure datasource/tenant headers are properly governed; dashboard variables are not a tenant isolation mechanism.

**Dashboard view permission does not automatically grant read permission on every datasource**; verify both permission layers.

## 24. Case Study: Query Returns Empty Even Though Checkout Is Failing

A hypothetical incident occurs in production checkout at 14:10. The Prometheus panel shows 5xx rising, but the Logs panel has no lines.

### 24.1. Initial Hypotheses

| Hypothesis | Possible Symptom | How to Check |
| --- | --- | --- |
| Wrong datasource selected | Explore datasource is Loki staging | Check datasource/tenant |
| Wrong label name | Query uses `service` while stream uses `service_name` | Open label browser and inspect streams |
| Environment mismatch | Metric filters prod, log query filters production or staging | Check actual values |
| Wrong time range | Dashboard is on Last 5m after the incident passed | Set absolute incident window |
| Overly strict selector | Region/cluster label does not exist on the stream | Remove matchers one by one to isolate |
| Slow log pipeline | Ingestion lag, collector queue | Compare event time/ingest time and pipeline health |
| Log schema changed | JSON parser error, `level` field renamed | Run raw selector, check parser errors |
| Error not logged | Metric shows 5xx but app/gateway does not log the response | Check access logs or instrumentation |

### 24.2. Troubleshooting Procedure

1. **Check the Prometheus panel**: confirm service/environment/time range and failed request count.
2. **Open Explore Loki**: select the right production datasource and tenant.
3. **Run a controlled broad selector**:

```logql
{service_name="checkout", environment="prod"}
```

4. If empty, check label names/values; try a selector with the actual discovered labels.
5. If logs appear, add `|= "timeout"`; if results remain, parse JSON and filter `level/status_code`.
6. Compare absolute time range with timezone; check timestamps and ingest lag.
7. Check Query Inspector to distinguish a query error, timeout, and a valid query returning empty.
8. If there are no logs, check the log pipeline/access gateway and source coverage; do not assume the metric is wrong.
9. When a log containing `trace_id` is found, open Tempo and inspect the actual spans; compare dependencies, retries, and timing.
10. Record the datasource, labels, time range, and final query so others can reproduce it.

**Lesson:** an empty query is a result to investigate. It can reflect **no events**, **wrong scope**, **missing telemetry**, or a **query error**. Do not change selectors wholesale until you know the cause.

## 25. Hands-On Lab: Building a Log Panel by Service/Environment/Time

Perform this on a test dashboard or a copy where you have edit permissions. Use an authorized datasource; do not put sensitive production data into the exercise.

### Step 1 — Identify Source and Schema

Select the Loki datasource for the practice environment. Record:
- Datasource name and tenant/workspace.
- Actual service/environment/region labels.
- Log format: plain text, JSON, logfmt.
- Timezone and retention.
- A few sample log lines you are permitted to view.

### Step 2 — Create Dashboard Variables

Create variables:
- `environment`: values from the actual label, default `prod` if appropriate.
- `service`: query values filtered by environment or from the `service_name` label.
- `region`: optional if the datasource has the label.

Test single-value, multi-value, and All; inspect query preview. If All uses `.*`, verify the matcher is `=~`.

### Step 3 — Create a Basic Logs Panel

Use a variable-driven selector:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
```

Choose a 15-minute dashboard time range or an absolute incident window. Verify the logs match the right service/environment.

### Step 4 — Add a Line Filter

Add a distinctive string such as `timeout` or `payment`, then compare:
- Line count before the filter.
- Line count after the filter.
- Does it exclude uppercase/lowercase messages or synonyms?

Try regex when needed, but prefer exact substring if sufficient.

### Step 5 — Parse JSON

If the log line is JSON, add `| json` and observe the `level`, `status_code`, `route`, and `trace_id` fields. Check parser errors before adding `| __error__=""`.

### Step 6 — Create a Count Query

Use `count_over_time` to plot the number of timeout log lines in each 5-minute window. Title it `Timeout log lines / 5m`, not `Failed HTTP requests` unless a one-to-one mapping is established.

### Step 7 — Compare Environments and Time

Select prod then staging, checkout then catalog, Last 15m then an absolute range. Verify the query updates properly, timezone is consistent, and scopes do not mix.

### Step 8 — Combine with Metrics

Place a Prometheus 5xx/RPS panel next to the Logs panel. Verify the same service/environment/region and time range. Note clearly that the metric counts HTTP responses while the log panel counts lines.

### Step 9 — Test Trace Correlation

If logs contain a trace ID, check the derived field/trace link per Grafana configuration. Open a real trace in Tempo; verify ID, service, tenant, and timestamps. If not configured, note the missing feature instead of forging a fake URL.

### Step 10 — Check Performance and Permissions

Try a longer time range and observe query time/returned entries/limit. Use a Viewer account to verify datasource and dashboard read permissions. Do not raise limits indefinitely just to see more logs.

### Step 11 — Save and Readback

Save the dashboard according to permissions; if managed by provisioning/Git, update the source properly or use a copy. Reload and verify variables, query, title, units, sort/direction, and data links.

## 26. Quick Troubleshooting Table

| Symptom | Common Cause | Check Action |
| --- | --- | --- |
| Logs panel completely empty | Wrong datasource/tenant/time range/labels | Check each layer, run basic selector |
| Checkout prod has error metrics but no logs | Log pipeline dropped/lagged or query mismatch | Compare scrape/ingest health, labels, gateway logs |
| Only staging logs show on prod dashboard | Wrong environment variable/filter | Check matcher and default variable |
| Query `service_name="checkout"` returns empty | Source uses `app`/`service` label | Discover actual schema |
| Query finds `error` but misses `ERROR` | Case difference or field inside JSON | Controlled regex or parse `level` |
| JSON parser returns many errors | Non-uniform JSON lines/schema changed | Remove parser, inspect raw lines and `__error__` |
| Logs are very slow | Broad selector, huge time range, heavy regex/parser | Filter labels/time first, line filter before parser |
| Panel stops at exactly 1,000 lines | Result limit | Do not treat as total; use metric aggregation |
| Log line count higher than HTTP errors | One request generates multiple log entries | Distinguish event grain and request IDs |
| Older logs missing | Retention or archived to another datasource | Verify storage retention policy |
| Log times offset from metrics | Timezone, clock skew, ingest lag | Compare original timestamp, UTC offset, and event/ingest time |
| Variable All produces overly broad query | Incorrect custom All value/regex formatter | Check query preview, set intentional All value |
| Region filter does not work | Region is a JSON field, not a stream label | Parse JSON then filter field |
| Trace link fails to open | Missing trace ID/derived field/datasource permission | Check parsed field and Tempo config |
| Viewer cannot view logs | Datasource/tenant permission | Verify RBAC on datasource |
| Query lost after saving | Overwritten by provisioning/Git or not saved | Check dashboard management source |

## 27. Checklist and Self-Assessment Questions

### 27.1. Checklist Before Sharing a Logs Panel

- [ ] I selected the right **data source/plugin and tenant/workspace**.
- [ ] I verified the **service and environment label names** from real data.
- [ ] The query filters **service and environment** matching the dashboard scope.
- [ ] The time picker uses the right **relative/absolute range**, timezone, and incident window.
- [ ] I distinguish **dashboard time range** from a **LogQL range selector** like `[5m]`.
- [ ] I know which labels are stream labels, which fields are parsed from JSON/logfmt, and which are structured metadata.
- [ ] Service/environment variables have verified defaults, multi-value, and All values.
- [ ] Multi-select uses an appropriate matcher/formatter; query preview is verified.
- [ ] The selector is selective before line filters/parsers.
- [ ] Parser errors are checked; important data is not unintentionally filtered out.
- [ ] `limit` is not mistaken for the total number of log events.
- [ ] The panel title explicitly states log lines, count/rate, and aggregation window.
- [ ] Log counts are not called HTTP request/error counts without proving the relationship.
- [ ] Timezone, event time, ingest time, and pipeline lag are properly understood.
- [ ] Labels avoid high cardinality/PII/secrets; structured metadata is used where appropriate.
- [ ] Data links to Tempo use real trace IDs and authorized datasources/tenants.
- [ ] Prometheus metrics and Loki logs use the same scope while keeping units/semantics distinct.
- [ ] Queries are tested in Explore/Query Inspector before adding to a dashboard.
- [ ] Viewer permissions, datasource permissions, and provisioning are verified.
- [ ] The dashboard was saved/reloaded and queries still work.

### 27.2. Questions

**Question 1 — Scope:** Why is the query `{service_name="checkout"}` insufficient to confirm you are viewing production checkout? What condition must be added and where should you check?

**Question 2 — Data source:** A dashboard has Prometheus and Loki. Why does PromQL `rate(http_requests_total[5m])` not return raw log messages? Which datasource do you pick to find timeout lines?

**Question 3 — Time:** Distinguish dashboard time range `Last 30m` from LogQL `count_over_time(...[5m])`. What does each setting control?

**Question 4 — Variables:** When a service variable allows multi-select and All, why is regex matcher `=~` with `${service:regex}` commonly used? What must be checked for the custom All value?

**Question 5 — Schema:** `trace_id` is inside the JSON line but is not a stream label. Why might `{trace_id="..."}` fail to match? How should parsing/metadata or correlation be handled?

**Question 6 — Performance:** State a sensible order among stream selector, line filter, JSON parser, and field filter. Why not parse all streams before filtering?

**Question 7 — Limits:** A Logs panel returns exactly 1,000 entries. Can you report the total error count as 1,000? Which query counts log lines per window?

**Question 8 — Correlation:** Prometheus shows 100 HTTP 5xx, while Loki returns 150 error log lines. Do the two numbers contradict each other? What grain and instrumentation should be checked?

### 27.3. Suggested Answers

1. You need an actual environment filter, e.g., `environment="prod"`, and to verify labels/datasource/tenant. A service can exist across multiple environments.
2. Prometheus stores time series metrics; Loki stores log entries. Select the Loki datasource to query timeout lines with LogQL.
3. Dashboard time range bounds the period Grafana queries/plots; `[5m]` is the window used to compute log line counts/rates at each evaluation point.
4. Regex matchers support multiple values; `${service:regex}` handles list formatting/escaping. Check the All value, query preview, and actual label values.
5. A JSON field is not a stream label, so a label matcher selector will not find it. Use `| json` or structured metadata/derived fields according to the schema and plugin.
6. Stream selector → line filter → parser → field filter. This reduces the streams/lines to process; however, do not add a line filter if the schema does not guarantee the string is present.
7. No. Limit only caps returned entries; use `count_over_time({...}[5m])` or an appropriate aggregation to count per window.
8. Not necessarily. One request can generate multiple log lines; logs can be duplicated or dropped, while the 5xx count measures response events. Compare request IDs, event types, scope, time windows, and coverage.

**Takeaway:** **a reliable log query starts with the right datasource, the right service, the right environment, and the right time range**. Only then should you filter content, parse fields, and aggregate. Verify the schema in Explore, read the executed query, keep log lines distinct from requests, and correlate metrics/traces using the same scope and permissions. An empty panel or a hit limit is a signal to investigate, not proof that no errors occurred.
