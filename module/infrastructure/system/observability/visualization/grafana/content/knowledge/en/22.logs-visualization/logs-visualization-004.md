# Reading Structured Logs and Opening Individual Record Details

## 1. Lesson Objectives

In the **Logs Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana helps operators read logs from Loki or compatible data sources and correlate them with metrics from Prometheus and traces from Tempo. When a panel holds thousands of log lines, an on-call engineer needs quick answers: **which record reflects the failure, which service/environment does it belong to, what do its fields say, and can we follow it further to a related trace?**

Free-form text logs can be read by eye but are hard to filter accurately. Structured logs store events as named fields with clear data types, typically JSON or logfmt. The Grafana Logs visualization can display log lines, timestamps, severity levels, labels, and detected fields; viewers open **Log details** to inspect an individual record, filter by field, inspect field statistics, and continue the investigation.

After this lesson, learners will be able to:

1. Distinguish **log line**, **indexed labels**, **parsed fields**, and **structured metadata** in Loki.
2. Design JSON/logfmt logs containing timestamp, severity, service, event, message, duration, and trace context.
3. Choose low-cardinality labels; avoid turning trace IDs, request IDs, or user IDs into indexed labels.
4. Use LogQL stream selectors, JSON/logfmt parsers, field filters, and formatters to locate the right record.
5. Configure the Logs visualization: timestamps, log levels, wrap lines, prettify JSON, displayed fields, highlighting, and log details.
6. Open a log record, read its raw line, labels, parsed fields, structured metadata, copy values, and apply positive/negative filters.
7. Use field statistics, Log Context, and data links to expand from one log line to related log groups or traces.
8. Diagnose missing fields, parser errors, wrong timestamps, No data, wrong environment, and overly broad queries.

> **Scope:** label names, JSON fields, and queries below are examples. They only work if the application emits logs following the matching schema and Loki/Grafana are configured accordingly. Button names and Log Details layouts may vary by Grafana version and data source.

## 2. What Does a Structured Log Record Contain?

A log record describes **a single event** occurring in the system. For an HTTP application, a record may include:

- **Timestamp:** when the event occurred, with timezone or normalized to UTC.
- **Severity / level:** levels such as debug, info, warn, error, fatal.
- **Service identity:** service, environment, namespace, version, or instance.
- **Event name:** a stable event identifier for grouping and searching.
- **Message:** a short, readable description.
- **Attributes:** status code, route template, duration, retry count, dependency.
- **Trace context:** trace ID and span ID if the event belongs to a distributed trace.
- **Error details:** error type and stack trace when needed, under an appropriate data policy.

### 2.1. Example JSON Log Record

~~~json
{
  "timestamp": "2026-12-08T03:15:22.481Z",
  "level": "error",
  "service": "checkout",
  "environment": "prod",
  "event": "payment_authorization_failed",
  "message": "Payment provider did not respond before deadline",
  "http": {
    "method": "POST",
    "route": "/checkout",
    "status_code": 503
  },
  "duration_ms": 840,
  "retry_count": 1,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "error": {
    "type": "UpstreamTimeout",
    "message": "authorization deadline exceeded"
  }
}
~~~

This is **illustrative data**. Nesting separates HTTP fields, duration, and error details. The timestamp has a `Z` suffix indicating UTC; duration includes its unit in the field name to avoid confusing milliseconds with seconds.

When Grafana/Loki parses JSON, nested fields may be flattened into names like `http_status_code`. Actual displayed field names depend on the parser and JSON structure; inspect **Log details** instead of guessing.

### 2.2. One Event per Line

For JSON logs sent through standard pipelines, keep **each event on a single line** (newline-delimited JSON). Example:

~~~text
{"timestamp":"2026-12-08T03:15:22.481Z","level":"error","service":"checkout","event":"payment_authorization_failed","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","message":"provider timeout"}
{"timestamp":"2026-12-08T03:15:23.014Z","level":"info","service":"checkout","event":"retry_scheduled","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","message":"retry scheduled"}
~~~

Multi-line JSON or multi-line stack traces can be split into separate log entries if the collector does not perform multiline merging properly. Configure the pipeline so one event is stored as one consistent record, and verify timestamps and content after ingest.

## 3. Distinguishing Labels, Parsed Fields, and Structured Metadata

This is the most important distinction when using Loki. A log line can have **three layers of information** stored and queried differently.

| Component | Where Does It Come From? | Indexed as Stream Labels? | Example |
|---|---|---|---|
| **Indexed labels** | Attached to the log stream by collector/agent at ingest | Yes; used to identify streams and narrow data | `service_name`, `environment`, `cluster` |
| **Parsed fields** | Parsed by Loki from log content at query time, e.g., JSON pipeline | No; extracted at query time | `status_code`, `duration_ms`, `trace_id` |
| **Structured metadata** | Attached separately to the log record by collector/OTel pipeline | Not indexed as stream labels; filterable in pipeline | `pod`, `process_id`, `trace_id` |

The **Raw log line** remains the original record content. Parsing or formatting in a query can change display/returned output, but does not rewrite the log stored in Loki.

### 3.1. Indexed Labels: Few, Stable, and Low-Cardinality

Labels are typically used to select streams up front:

~~~text
{service_name="checkout", environment="prod", cluster="cluster-a"}
~~~

Loki indexes labels to locate log streams quickly. Choose labels with finite, stable value sets:

- service or app.
- environment.
- cluster, region, namespace when scope is controlled.
- job or component.
- certain log levels if the collector attaches the label and value count is low.

Do not turn every field into an indexed label. Values that change almost every request—such as trace ID, request ID, session ID, user ID, or URLs with dynamic IDs—create high cardinality, bloating the index and making queries expensive.

### 3.2. Parsed Fields: Extracting Attributes from Log Content

For example, a JSON line has `status_code` and `duration_ms`. When running:

~~~logql
{service_name="checkout", environment="prod"}
| json
| status_code >= 500
| duration_ms > 500
~~~

Loki first selects streams using indexed labels, then the JSON parser extracts fields at query time and filters matching records. Field parsing does not turn `status_code` into a long-lived indexed label.

This is a useful option when rich attributes need filtering without increasing index cardinality. However, parsers have a cost; narrow the stream selector before parsing.

### 3.3. Structured Metadata: Separate Metadata Outside the Log Line

Structured metadata lets you attach attributes to a record without placing them into indexed labels or the log line body. This fits metadata that has high cardinality yet frequently needs querying, such as pod name, process ID, or trace ID.

Important conditions in current Loki:

- Structured metadata requires **chunk format V4**, corresponding to **schema version 13 or higher**.
- Requires the **TSDB index type**; not supported on the deprecated `boltdb-shipper` storage/index.
- Loki configuration must enable `allow_structured_metadata`; for OTLP ingestion, structured metadata is a required component.

Do not enable this feature on a live cluster without checking schema, index, version, and migration plan. If Loki does not support it yet, use compatible ingestion/parsers or upgrade via change management.

Once structured metadata is ingested, it can be filtered in the pipeline:

~~~logql
{service_name="checkout"}
| trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Here `trace_id` is structured metadata per the example's assumption, not an indexed stream label. If trace ID sits in the JSON body instead of structured metadata, parse JSON first and then filter the corresponding field.

### 3.4. Choosing Where to Store Information

| Attribute | Usually Suitable Location | Reason |
|---|---|---|
| service, environment | Indexed labels | Values change infrequently, filtered often |
| namespace, cluster | Indexed label or structured metadata depending on architecture | Depends on count and operational model |
| pod, container ID | Structured metadata when high cardinality and queryable | Avoids creating too many streams |
| trace_id, span_id | Structured metadata or parsed field | Nearly unique per trace/span |
| status_code, duration_ms | Parsed fields or structured metadata | Per-event attributes |
| message, error stack | Log line body | Detailed content, not used as labels |
| user/session identifiers | Avoid indexing; store only with clear justification and policy | Cardinality and privacy |

No single rule fits every system; the choice depends on volume, cardinality, query patterns, Loki schema, and ingest pipeline. The key is **never equate structured metadata with indexed labels**.

## 4. Designing JSON and logfmt for Readability

### 4.1. JSON: Suited for Nested Fields

JSON works well when an application needs a clear schema, parseable data types, and rich attributes. Guidelines:

1. Use stable field names; avoid changing them per release unnecessarily.
2. Use standardized timestamps with an offset or UTC; avoid ambiguous local times.
3. Keep `level`, `service`, `event`, and `message` consistent.
4. Use numbers for duration/status/count whenever possible; do not stringify arbitrarily.
5. Use route templates instead of URLs with dynamic IDs.
6. Record trace ID/span ID according to an organization-wide convention.
7. Do not log passwords, access tokens, secrets, session cookies, or unnecessary personal data.
8. Avoid huge stack traces in metadata; use bounded error fields/events per policy.

### 4.2. Logfmt: Readable Key=Value Format

A logfmt record:

~~~text
timestamp="2026-12-08T03:15:22.481Z" level=error service=checkout environment=prod event=payment_authorization_failed status_code=503 duration_ms=840 trace_id=4bf92f3577b34da6a3ce929d0e0e4736 message="provider timeout"
~~~

Logfmt can be easy to read by eye and convenient for the `logfmt` parser. JSON is usually better when nested objects are needed; logfmt is simpler when fields are flat. Pick one consistent format per pipeline, avoiding arbitrary mixing of key naming and timestamp formats.

### 4.3. Structured Logs Do Not Mean Every Value Becomes a Label

A JSON log might contain 30 fields, yet you should not create 30 indexed labels. Structured logging makes **content machine-parseable**; Loki's label strategy governs **how streams are indexed**. The two concepts complement each other—they are not the same.

### 4.4. Severity Needs Clear Conventions

Standardize values such as `debug`, `info`, `warn`, `error`, `fatal` and avoid hard-to-classify variants like `ERR`, `Error`, or `critical-error` without mapping. Grafana can detect log levels from fields/labels or content, but detection is not always accurate if applications log arbitrary severity strings.

Include an explicit `level` field and check Log Details to confirm Grafana/Loki detects it accurately. Unrecognized values may display as unknown; never infer a record is info merely because it lacks red coloring.

## 5. Ingesting Logs into Loki: Normalize Before Display

A common pipeline:

~~~mermaid
flowchart LR
    A[Application<br/>JSON / logfmt] --> B[Grafana Alloy / OTel Collector / Agent]
    B --> C[Parse timestamp and severity]
    C --> D[Select low-cardinality indexed labels]
    D --> E[Structured metadata if Loki supports]
    E --> F[Loki]
    F --> G[Grafana Explore / Logs panel]
    G --> H[Log Details / filter / trace links]
~~~

Before querying, verify:

- The collector reads the right file/stdout/socket and does not drop lines.
- Timestamps are parsed accurately; avoid silently using ingest time instead of event time.
- Multiline stack traces are merged into single records if needed.
- Labels are stable and contain no dynamic IDs.
- Structured metadata is emitted in line with Loki configuration.
- Retention, tenant, and query permissions are appropriate.

**Grafana cannot fix ingest errors.** If a timestamp was parsed wrong at the collector, switching timezone in the Logs panel only alters presentation and cannot repair the stored data. Fix the pipeline and verify with a raw record.

## 6. LogQL: Select Streams Then Parse and Filter Fields

A LogQL log query has two parts:

~~~text
{stream selector} | log pipeline
~~~

The **stream selector** is mandatory and uses indexed labels to scope log streams. The **pipeline** is optional and can parse, filter, format, or keep/drop fields.

### 6.1. Selecting Streams Using Indexed Labels

~~~logql
{service_name="checkout", environment="prod"}
~~~

This selector works when Loki has exact labels `service_name` and `environment`. If the pipeline uses different names like `app` or `deployment_environment`, substitute the actual names.

Regex matchers can be used:

~~~logql
{service_name=~"checkout|payments", environment="prod"}
~~~

Do not start with an overly broad selector like `{}` without suitable time/volume bounds; the query can scan huge log volumes.

### 6.2. Parsing JSON

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
| status_code >= 500
~~~

The parameterless `json` parser attempts to extract all valid JSON properties. Nested properties may be flattened with underscores, e.g., `http.status_code` becomes `http_status_code`. Arrays may be skipped depending on parser behavior.

To name extracted fields explicitly:

~~~logql
{service_name="checkout"}
| json status="level", code="http.status_code", trace_id="trace_id"
| code >= 500
~~~

Verify data types and extracted field names against real results. If the parser fails to extract a field, subsequent filters may return No data or produce parser errors.

### 6.3. Parsing logfmt

~~~logql
{service_name="checkout"}
| logfmt
| level="error"
| status_code >= 500
~~~

Use the `logfmt` parser when content is a key=value string. Do not apply the JSON parser to logfmt or vice versa; if a pipeline has mixed formats, standardize at the collector or separate queries explicitly.

### 6.4. Filter Text First or Parse First?

With a scoped stream:

~~~logql
{service_name="checkout", environment="prod"}
|= "timeout"
| json
| status_code >= 500
~~~

The `|=` operator filters substrings inside the log line before parsing. This can reduce the number of records parsed when the search string is selective. However, the keyword `timeout` can appear in normal messages; combine it with field filters to pinpoint the exact event.

### 6.5. Parser Errors and Field Filters

When a parser cannot process a line, Loki can attach a parser error label `__error__`. You can exclude failed parses when the goal is cleanly parsed data:

~~~logql
{service_name="checkout"}
| json
| __error__=""
| status_code >= 500
~~~

Do not unconditionally filter out parser errors if the goal is to **investigate malformed log lines**. In that case, write a separate query to inspect unparseable records and fix the producer/collector.

### 6.6. Reformatting Log Lines for Quick Reading

~~~logql
{service_name="checkout"}
| json
| line_format "{{.level}} {{.event}} status={{.http_status_code}} duration={{.duration_ms}}ms: {{.message}}"
~~~

`line_format` alters the **returned line content**, not the raw log stored in Loki. Keep investigation fields accessible in Log Details or a separate query; if the formatter strips important context, viewers can lose the trail.

## 7. Opening Logs Visualization in Grafana

Two places are commonly used to read logs:

- **Explore:** ad-hoc queries, testing LogQL, changing time ranges, inspecting results, and investigating incidents.
- **Logs panel in a dashboard:** displays logs for a designed scope, usually alongside metrics and variables for monitoring a service.

### 7.1. Creating a Logs Panel

1. Open your lab dashboard and select **Add visualization** or add a panel per your UI version.
2. Select the Loki data source.
3. Write a LogQL stream selector scoping `service_name`, `environment`, and time range.
4. Choose the **Logs** visualization.
5. Inspect log order, timestamps, severity, and line count.
6. Save the panel with a title stating the service, environment, and log type.

Example query:

~~~logql
{service_name="checkout", environment="prod"}
| json
| level=~"warn|error"
~~~

This query only works if the JSON field `level` exists and parses properly. If `level` is already an indexed label, filter it in the selector; do not duplicate a field filter with a different meaning.

### 7.2. Configuring Timestamp Display

Logs visualization has a **Show timestamps** option. In some interfaces, the time column defaults to off to save space. For incident investigation, usually enable timestamps and pick the right precision:

- **Milliseconds** for most web applications.
- **Nanoseconds** if the source actually provides that precision and closely spaced events must be distinguished.

Do not display nanoseconds if the producer only logs to milliseconds; extra digits do not create real precision.

### 7.3. Wrap Lines and Prettify JSON

- **Wrap lines:** enable so long lines wrap instead of clipping horizontally; useful when reading messages/errors.
- **Prettify JSON:** reformats JSON for readability; applies only to JSON logs.
- **Font size:** choose Default/Small based on density and screen dimensions.
- **Logs highlighting:** syntax-colors key components for quick scanning; can be disabled if noisy.

Prettify JSON only changes presentation; it does not modify ingested content or turn plain text logs into valid JSON.

### 7.4. Displayed Fields and Columns

When JSON logs have many fields, do not force viewers to read everything on a single line. Select useful **displayed fields** and enable columns if supported by the data source/visualization, for example:

- `service_name`
- `level`
- `event`
- `status_code`
- `duration_ms`
- `trace_id`

Columns speed up comparing multiple records. Keep raw messages and Log Details accessible for deep inspection; avoid displaying so many columns that the panel becomes unreadable on a laptop.

## 8. Opening Details of a Single Log Record

This is the core action of this lesson. In Logs visualization or Explore, viewers select **a specific log line** to inspect all information attached to that record.

### 8.1. Steps to Open Log Details

1. Run a query narrow enough to find the relevant group of logs.
2. Confirm the timestamp, service/environment, and message of the target line.
3. **Click the log line** or open the line's menu and select **Show log details** (exact label may vary by version).
4. Observe the expanded **Log Details** area, shown inline below the line or in a sidebar.
5. Read the raw log line, labels, parsed fields, and structured metadata if returned by the source.
6. Use the field/value search box inside Log Details to locate key attributes.
7. Close/collapse details to return to the log list.

### 8.2. Common Contents of Log Details

| Section | Meaning | Question Answered |
|---|---|---|
| **Log line** | Raw or formatted record content | What does the original message say? |
| **Indexed labels** | Stream-identifying labels | Which service/environment/cluster does this record belong to? |
| **Parsed fields** | Fields extracted from JSON/logfmt/pattern at query time | What are the status, duration, route, and error type? |
| **Structured metadata** | Metadata attached separately at ingest | Which pod, process, trace ID, or context belongs to the record? |
| **Links** | Configured links for the record/field | Can we open a trace, dashboard, or external system? |

With Loki, the UI may group items under **Indexed Labels**, **Parsed fields**, and **Structured Metadata**. Other data sources may return a single combined list of labels/fields. Not every record has all three groups.

### 8.3. Sidebar and Inline Mode

In some versions, Log Details can display as:

- **Inline:** details appear below the log line in the list.
- **Sidebar:** details appear beside the list, keeping the log list visible while reading many fields.

You can switch modes via a control in the details header, such as **Anchor to the right** or **Display inline**. Exact labels/icons depend on version. Choose sidebar when comparing multiple records; choose inline when reading records sequentially on a narrow screen.

### 8.4. Searching Fields and Viewing Statistics

Log Details may offer:

- **Search field names and values:** narrows the displayed field list.
- **Eye/show fields:** picks a subset of fields to display in the log list.
- **Filter controls:** adds include/exclude conditions by field if supported by the data source.
- **Stats icon:** views statistics for that field across the currently displayed logs.

Field statistics reflect the **current result set** or UI-queried scope, not automatically the entire system's log history. When reading numbers, always check the active time range and query.

## 9. Filtering by a Field from Log Details

Upon finding an error record, operators often want to see other logs sharing the same attribute.

### 9.1. Positive Filter — Keep Only the Selected Value

Suppose a record has:

~~~text
service_name = checkout
environment = prod
status_code = 503
error_type = UpstreamTimeout
~~~

Select the `error_type` field and use **Include/Add to filter** (or equivalent) to view only records with the same error type, if supported by the data source. The equivalent query in meaning could be:

~~~logql
{service_name="checkout", environment="prod"}
| json
| error_type="UpstreamTimeout"
~~~

If `error_type` is structured metadata, the filter can use a pipeline label filter stage without a JSON parser. Identify which category the field belongs to before writing queries.

### 9.2. Negative Filter — Exclude a Value

For example, excluding health check logs from results:

~~~logql
{service_name="checkout", environment="prod"}
| json
| event!="health_check"
~~~

Negative filters are useful when a noisy value dominates logs. Be careful: excluding a field can unintentionally drop target records if the schema is inconsistent or fields are missing.

### 9.3. Filters Modify the Query When Supported by the Data Source

With Loki/Elasticsearch and supported data sources, Log Details can show fields added to the query, indicating active filters. Users can toggle them or flip positive to negative. Some data sources only filter client-side or do not behave identically; check the query/Explore after clicking.

**Do not confuse a field filter with an indexed label filter.** When a field is parsed, the query may need a parser stage before the filter. When a field is structured metadata, it can be filtered directly in the pipeline. When a field is an indexed label, it can go into the stream selector.

## 10. Field Statistics and Displayed Fields

### 10.1. Using Statistics to Spot Patterns

Suppose checkout logs have a `status_code` field. Stats can reveal prominent counts/values in the result set. From there, an on-call engineer may spot:

- 503 appears heavily during the outage window.
- A specific `error_type` occurs only on one route.
- One pod has an unusual volume of errors.
- `duration_ms` shows abnormally high values.

This is an **exploratory aid**, not a substitute for controlled aggregation. When exact ratios or full-volume statistics are needed, build a proper counting query or use LogQL metric queries/a metrics backend.

### 10.2. Choosing Displayed Fields in the Log List

A compact list might show:

| Time | Level | Service | Event | Status | Duration |
|---|---|---|---|---:|---:|
| 03:15:22.481 | error | checkout | payment_authorization_failed | 503 | 840 ms |
| 03:15:23.014 | info | checkout | retry_scheduled | — | — |

This table only illustrates readability. Grafana's Logs panel may support **Enable columns for displayed fields**; pick fields and confirm they are returned by the parser/data source. If a field is absent in some records, empty cells may appear.

### 10.3. Unique Labels and Common Labels

When many log lines share labels, the **Unique labels** column helps show only labels that differ across records instead of repeating every value. Common/unique labels can be toggled per need and UI capability. This helps when comparing multiple pods/services in one log set, though avoid mistaking hidden labels for nonexistent ones.

## 11. Log Context: Reading Lines Surrounding a Record

A single error line rarely tells the full story. **Log Context** lets you inspect lines immediately before and after a matching record, similar to a context-window search.

### 11.1. When Is Log Context Needed?

Example log line:

~~~text
2026-12-08T03:15:22.481Z ERROR payment authorization timeout trace_id=...
~~~

Lines immediately before/after can show the request arriving and starting execution, a dependency being called and retried, the timeout occurring, a circuit breaker opening or fallback activating, and the error response returning.

Log Context helps read sequence, yet it **does not prove every surrounding line belongs to the same request**. Verify trace IDs, request IDs, or context fields when available.

### 11.2. Opening and Adjusting Context

In supported Explore/logs experiences:

1. Open the log line's menu or choose **Show context**/Log Context.
2. Inspect lines around the selected record.
3. With Loki, open the **Log context query editor** if available to adjust the context query; you can remove certain label filters to pull nearby lines.
4. Adjust the **Context time window** if a wider search around the timestamp is needed.
5. If the original query used a parser, apply extracted field filters where appropriate.
6. Compare timestamps and trace/request context to determine which lines belong to the same execution flow.

Expanding context can return more logs and raise query cost. Keep time windows reasonable and never remove labels that isolate tenants/environments when broadening the query.

## 12. Deduplication, Order, Scroll, and Download

The Logs visualization offers several options for reading large log sets:

| Option | Effect | Note |
|---|---|---|
| **Order** | Newest first or Oldest first | Choose per investigation direction; verify time direction |
| **Deduplication: None** | Shows all returned lines | Use when checking record counts and repetition |
| **Exact** | Groups exact duplicate lines per UI rules | May ignore ISO timestamp differences |
| **Numbers** | Treats lines differing only in numbers as alike | May hide meaningful latency/IP differences |
| **Signature** | Groups consecutive lines sharing punctuation/whitespace structure | Useful for noisy repeats, not for counting events |
| **Infinite scrolling** | Scrolls down to request more results | Can trigger additional queries |
| **Show controls** | Shows top/bottom jump and level filter controls | Useful for operational panels |
| **Download logs** | Downloads logs as text/JSON/CSV depending on version | Follow permissions and data policies |

**Deduplication only changes list display**, never deleting records from Loki. When counting occurrences, use an appropriate counting query rather than counting lines after dedup.

## 13. Connecting a Log Record to Traces and Other Dashboards

A log containing `trace_id` is a key bridge between logs and traces. Once the record is open, users can follow the trace to locate slow spans or downstream failures.

### 13.1. Trace Context in JSON

~~~json
{
  "timestamp": "2026-12-08T03:15:22.481Z",
  "level": "error",
  "service": "checkout",
  "event": "payment_authorization_failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "provider timeout"
}
~~~

`trace_id`/`span_id` field names must be consistent across the application, collector, and Grafana. Some OpenTelemetry pipelines use different naming or mappings; verify actual fields after ingest.

### 13.2. Data Links and Derived Fields

Depending on data source and Grafana setup, links can be created from the trace ID field:

- **Derived field** in Loki data source settings can extract the trace ID from a log line and link to Tempo.
- **Data link** can open another dashboard/Explore with the field value passed in.
- **Correlations** can link datasets when mappings and data sources are properly configured.

Verification workflow:

1. Open a record with a real trace ID.
2. Confirm the field appears in Log Details or is matched by the derived-field extractor.
3. Click the link and check the target Tempo data source UID/tenant.
4. Confirm the trace opens with the right ID and time range.
5. If no trace exists, check sampling, retention, ingest, and whether the app propagates context.

**No link does not mean no error.** The field might not be parsed, derived fields may be unconfigured, the trace may have expired retention, or sampling may have dropped the trace. Never construct URLs from unencoded/unvalidated trace IDs, and never put credentials in links.

### 13.3. Log Record → Context → Trace

~~~mermaid
flowchart TD
    A[Logs panel / Explore] --> B[Select a log line]
    B --> C[Log Details:<br/>labels, fields, metadata]
    C --> D[Filter by error_type / status]
    C --> E[Log Context:<br/>lines before and after]
    C --> F{Has trace_id?}
    F -->|Yes| G[Data link / Derived field → Tempo]
    F -->|No| H[Search traces by service/time<br/>if supported]
    G --> I[Inspect spans and dependencies]
    H --> I
~~~

## 14. Lab: Reading JSON Logs and Opening Single Record Details

### 14.1. Lab Prerequisites

You need:

- Grafana with a Loki data source or compatible logs data source.
- Ingested logs; ideally single-line JSON with timestamp, level, service, environment, event, message.
- Explore/query logs and details viewing permissions.
- To test trace drilldown, Tempo must have traces and logs must carry valid trace IDs.

If checkout logs are unavailable, use an actual service/lab dataset in your environment. Do not assume sample queries will automatically have data.

### 14.2. Step 1 — Find Streams by Labels

In **Explore → Loki**, choose an appropriately short time range and run:

~~~logql
{service_name="checkout", environment="prod"}
~~~

Check whether results appear, timestamps look reasonable, lines are valid JSON/logfmt, and service/environment match the intended scope. If empty, verify real labels in Loki before adding parsers or expanding the time range.

### 14.3. Step 2 — Parse JSON and Filter Errors

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
| status_code >= 500
~~~

If nested fields are flattened into `http_status_code`, adjust the filter:

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
| http_status_code >= 500
~~~

Observe the query editor, results, and parser errors. If a field does not appear, open a raw record to inspect the actual JSON schema; do not keep guessing names.

### 14.4. Step 3 — Create a Logs Panel

1. Create a lab dashboard and add a panel using the verified Loki query.
2. Select the **Logs visualization**.
3. Enable **Show timestamps** and pick millisecond precision if the data has that accuracy.
4. Enable **Wrap lines** and **Prettify JSON** when logs are JSON.
5. Enable **Enable log details**; choose inline or sidebar as needed.
6. Select displayed fields such as level, event, status code, duration, and trace ID if returned.
7. Set a title such as **Checkout — error logs · prod**.

### 14.5. Step 4 — Open a Record and Read Details

1. Click the `payment_authorization_failed` log line (or the corresponding error event in the lab).
2. Open **Log Details**.
3. Confirm the raw line, timestamp, labels, and parsed fields.
4. Locate `status_code` and `duration_ms`.
5. Use the Include filter on `error.type` or `event` if supported by the data source.
6. Inspect field statistics to spot recurring error types in the result set.
7. Enable Log Context to read surrounding lines.
8. If a trace ID exists, open the Tempo link or search the trace by ID in Explore.

**Expected outcome:** the learner pinpoints **a specific record**, explains its key fields, label scope, why the filters matched it, and the next verification step.

### 14.6. Step 5 — Compare Display Options and Verify Source Data

Toggle Prettify JSON, Wrap lines, switch Log Details inline ↔ sidebar, pick different displayed fields, flip order Newest first ↔ Oldest first, and enable Deduplication vs. None.

Record which options only alter **presentation** and which alter the **query/filter**. Confirm Dedup does not delete source data and Prettify does not rewrite ingested JSON.

## 15. Troubleshooting When Reading Structured Logs

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| Log line appears without parsed fields | No parser run, or log is not valid JSON/logfmt | Inspect raw line; test matching `json` or `logfmt` |
| Nested field lacks expected name | Parser flattened keys or mapped differently | Open Log Details to see actual field name |
| `status_code >= 500` returns No data | Field is a string, wrong name, or parser error | Inspect extracted field, data type, and `__error__` |
| Many records have level unknown | Missing `level` field/non-standard values | Standardize severity at producer/collector |
| Timestamp offset by timezone | Timestamp lacks offset or collector parsed wrong | Check raw timestamp and ingest pipeline |
| One event split into multiple lines | Multiline stack trace not merged | Configure multiline at collector, verify ingested record |
| Query slows down when adding `json` | Broad selector or parser processing too many lines | Narrow indexed labels/time range before parser |
| Loki has too many streams | `trace_id`/`request_id`/raw URL used as indexed labels | Reduce label cardinality; use parsed fields/structured metadata |
| Cannot filter `trace_id` directly | Trace ID is an unparsed JSON field or metadata not ingested | Parse JSON or check structured metadata |
| Structured metadata missing | Loki schema/index/config unsupported or collector not sending | Verify schema v13+, TSDB, chunk V4, and `allow_structured_metadata` |
| Log Details missing fields | Data source does not return fields or parser not run | Inspect query response and parsed fields |
| Include filter does not change query | Data source/field type unsupported for that filter | Check query editor/Explore and field type |
| Context shows no nearby lines | Context window too narrow, retention, or strict labels | Widen window carefully, check context query |
| No link to Tempo | Derived field/data link unconfigured or no trace | Verify trace ID, extractor, Tempo UID, and retention |
| Dedup hides needed lines | Using Exact/Numbers/Signature | Temporarily set None and inspect raw result |
| Downloaded logs missing expected fields | Display mode/format differs from export | Compare export file with query/Log Details; check download format |

### 15.1. Sequence for Investigating an Unusual Record

~~~mermaid
flowchart TD
    A[Do not understand a log record] --> B[Check timestamp and raw line]
    B --> C[Check indexed labels]
    C --> D[Parse JSON/logfmt]
    D --> E[Read parsed fields and structured metadata]
    E --> F[Positive/negative filters + field stats]
    F --> G[Log Context and trace links]
    G --> H[Correlate with metrics/Explore/Tempo]
~~~

Do not start by piling regexes into the query. Identify the raw record and structure first, then parse and filter.

## 16. Self-Check Exercises

### Exercise A — Label or Parsed Field?

A JSON log contains `service`, `environment`, `trace_id`, `duration_ms`. Propose which fields should typically be indexed labels and which should be parsed fields/structured metadata.

**Suggested answer:** `service` and `environment` are usually indexed labels because values are finite; `duration_ms` is a parsed field or structured metadata; `trace_id` is typically structured metadata or a parsed field, and should not be an indexed label due to very high cardinality.

### Exercise B — Write LogQL

Find 5xx error logs for production checkout, where JSON has `status_code` and `level` fields.

**Answer:**

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
| status_code >= 500
~~~

If the parser flattens nested fields, substitute the field name verified in Log Details.

### Exercise C — Structured Metadata

Logs include `trace_id` sent as structured metadata. Can it be queried as an indexed stream selector inside the selector braces?

**Answer:** Not under this model. Structured metadata is not an indexed stream label; after the selector, filter using a pipeline label filter, for example:

~~~logql
{service_name="checkout"} | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Requires Loki schema/index support.

### Exercise D — Why Not Parse Before Limiting Streams?

A query with an overly broad selector that parses JSON and filters `status_code >= 500` runs slowly. Propose how to improve it.

**Suggested answer:** add a stream selector using low-cardinality indexed labels like service/environment/cluster and a narrow time range before the parser; parse and filter fields only afterward.

### Exercise E — One Record, Multiple Context Lines

Log Context displays 5 lines before and after a timeout line. Can you claim all 11 lines belong to the same request?

**Answer:** No. Context only shows lines adjacent in time/query scope; verify trace IDs, request IDs, or span context to establish the relationship.

### Exercise F — Prettify JSON and Raw Record

After enabling Prettify JSON, logs display nicely across multiple lines. Is the stored content in Loki modified?

**Answer:** No. That is a display formatting option in Logs visualization; the raw log source is not rewritten.

### Exercise G — Deduplication and Error Counts

A panel enables Deduplication: Numbers and shows only 3 lines, while the query returned 200 records. Can you report “only 3 errors”?

**Answer:** No. Dedup alters the displayed list to reveal patterns; actual record counts must be measured with a proper query/metric and dedup disabled when verifying.

### Exercise H — Trace Link Fails to Open

Log Details displays `trace_id`, yet clicking the link opens no trace. Name at least four things to verify.

**Suggested answer:** trace ID parsed/derived accurately; Tempo ingested the trace; right data source UID/tenant; valid time range/URL encoding; retention/sampling; viewer has access permissions.

### Completion Checklist

- [ ] Distinguish indexed labels, parsed fields, structured metadata, and raw log line.
- [ ] Read a JSON/logfmt record and identify timestamp, level, event, message, trace context.
- [ ] Use a narrow stream selector before parsing.
- [ ] Write LogQL `json`/`logfmt` and field filters.
- [ ] Understand Loki prerequisites for structured metadata.
- [ ] Configure timestamp, wrap, prettify, displayed fields, and log details.
- [ ] Open a record and explain each section in Log Details.
- [ ] Use positive/negative filters and field statistics judiciously.
- [ ] Open Log Context and understand limitations of surrounding lines.
- [ ] Know how to verify trace links, data sources, and permissions.
- [ ] Do not use Dedup to count events or treat No data as zero errors.

## 17. Official References

- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/logs/).
- [Grafana — View logs and Log Details](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/view-logs/).
- [Grafana — Logs in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/logs-integration/).
- [Grafana — Labels and fields](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/labels-and-fields/).
- [Grafana — Get started with Logs Drilldown](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/get-started/).
- [Grafana Loki — Log queries and LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/).
- [Grafana Loki — Labels](https://grafana.com/docs/loki/latest/get-started/labels/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).

**Takeaway:** structured logs help operators read **an event and its attributes**; Log Details expands a line into raw line, labels, parsed fields, and structured metadata for verification. In Loki, keep indexed labels **few and low-cardinality**, parse JSON/logfmt when needed, and use structured metadata for high-cardinality attributes when supported by the schema. Once a key record is found, use filters, field statistics, Log Context, and trace links to expand the investigation—always checking timestamp, environment, service, data source, and permissions before drawing conclusions.
