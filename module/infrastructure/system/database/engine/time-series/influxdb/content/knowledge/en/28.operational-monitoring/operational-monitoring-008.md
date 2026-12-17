# Collecting Structured Logs and Correlating Them with Application Requests

> **Chapter:** Operational Monitoring. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides you through designing queryable JSON logs, collecting logs from files with Telegraf, mapping records to line protocol, and correlating logs with application requests/traces. The focus is on preserving consistent timestamps and context, choosing tags/fields by workload, controlling cardinality, and understanding InfluxDB's limitations when used as a log store.

## 1. Objectives and Scope

Application logs are truly useful only when each record has a stable structure. A log entry should answer: when the event happened, which service emitted it, which request was being processed, what the severity was, and which trace can be followed to find the root cause.

After this lesson, you will be able to:

1. Design JSON logs using common OpenTelemetry attributes.
2. Distinguish event timestamps from collector observation timestamps.
3. Correlate logs with requests, spans, and distributed traces using `trace_id`, `span_id`, and `request_id`.
4. Decide which attributes should become tags, fields, or columns in InfluxDB.
5. Use Telegraf `inputs.tail` and the `xpath_json` parser to read JSON Lines.
6. Configure Telegraf to write logs into InfluxDB 1.x, 2.x, or 3.x.
7. Query logs by service, severity, time range, and trace context.
8. Control log volume, cardinality, timestamp collisions, retention, and sensitive data.
9. Troubleshoot parse errors, file rotation, write backlogs, and time skew.

**Version scope:** Telegraf examples use the current 1.x branch; `inputs.tail` has existed since Telegraf 1.1.2, `xpath_json` is the parser recommended by current docs for nested JSON and arrays, and the native `influxdb_v3` output plugin requires Telegraf 1.38+. InfluxDB 1.x uses databases/retention policies and InfluxQL; InfluxDB 2.x uses organizations/buckets and is commonly queried with Flux; InfluxDB 3.x uses databases/tables and supports SQL/InfluxQL.

## 2. What Is a Structured Log?

A structured log is a record composed of named fields with explicit data types, rather than a free-form text string that must be parsed later.

Unstructured log:

~~~text
2026-12-07 09:12:33 ERROR checkout request failed for order 91; gateway timeout; trace=4bf92f...
~~~

Structured JSON log:

~~~json
{
  "timestamp": "2026-12-07T09:12:33.123456789Z",
  "observed_timestamp": "2026-12-07T09:12:33.125000000Z",
  "severity_text": "ERROR",
  "severity_number": 17,
  "service_name": "checkout",
  "environment": "prod",
  "host_name": "checkout-02",
  "route_template": "/orders/{orderId}",
  "status_class": "5xx",
  "event_name": "payment.gateway.timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-01JEV8F6N2",
  "http_status_code": 502,
  "duration_ms": 124.7,
  "body": "Payment gateway timeout"
}
~~~

Each line in JSON Lines must contain exactly one complete record. Do not pretty-print objects across multiple lines in files read by Telegraf `tail` unless a multiline parser is configured for that format. In JSON Lines, stack traces should live inside a single string field with internal newlines escaped per JSON rules.

### 2.1. Recommended Fields

The OpenTelemetry Logs Data Model defines common fields such as `Timestamp`, `ObservedTimestamp`, `TraceId`, `SpanId`, `TraceFlags`, `SeverityText`, `SeverityNumber`, `Body`, `Resource`, and `Attributes`. Applications do not have to emit every field, but names and semantics should be standardized across services.

| Log Attribute | Meaning | Example |
| --- | --- | --- |
| timestamp | Time when the event occurred at the source | 2026-12-07T09:12:33.123456789Z |
| observed_timestamp | Time when the collector received/observed the log | 2026-12-07T09:12:33.125000000Z |
| severity_text | Original log level | INFO, WARN, ERROR |
| severity_number | Standardized numeric severity | 17 for ERROR |
| service_name | Name of service emitting the log | checkout |
| environment | Deployment environment | prod, staging |
| host_name | Instance or host emitting the log | checkout-02 |
| event_name | Stable event category | payment.gateway.timeout |
| body | Event description text | Payment gateway timeout |
| trace_id | Distributed trace ID | 32 lowercase hex characters |
| span_id | ID of the span emitting the log | 16 lowercase hex characters |
| trace_flags | Trace flags per W3C Trace Context | 01 |
| request_id | Request ID at application/API gateway layer | req-01JEV8F6N2 |
| http_status_code | HTTP status code | 502 |
| duration_ms | Processing time of the request or operation | 124.7 |

OpenTelemetry recommends lowercase hex for `trace_id` and `span_id` in non-OTLP log formats. When `span_id` is present, the record should also include `trace_id`. `request_id` is a business or application identifier; it does not replace trace IDs and may not propagate across every downstream service.

### 2.2. Event Time vs. Observed Time

These two timestamps answer different questions:

- **Event timestamp:** when the application recorded the event happening.
- **Observed timestamp:** when Telegraf/the collector saw the record.

An InfluxDB time-series point has one primary timestamp. When storing logs, typically use the event timestamp as the point timestamp so queries align with business occurrence time; store observed timestamp as a field if you need to measure ingest delay or investigate late logs.

If the source cannot supply a reliable event timestamp, use the observed timestamp as the point timestamp and document that convention. Never mix timezone-less local timestamps with UTC. Synchronize application and collector clocks via NTP.

## 3. Correlating Logs with Requests and Distributed Traces

### 3.1. Distinguishing request_id, trace_id, and span_id

| ID | Scope | Answers |
| --- | --- | --- |
| request_id | One request per application or gateway convention | Which request in my system is this? |
| trace_id | Entire distributed trace spanning multiple services | Which operations belong to the same execution journey? |
| span_id | One operation/span within a trace | Which specific service or operation emitted the log? |

A single request can spawn multiple spans: API gateway, checkout service, payment service, database call. Logs emitted inside each span should carry the same `trace_id` and their corresponding `span_id`. `request_id` may be passed along to tie back to legacy business systems.

### 3.2. Propagating Trace Context

W3C Trace Context defines the `traceparent` header to propagate trace context across process/service boundaries. Applications use OpenTelemetry SDKs and propagators to extract context from incoming requests, create child spans, and inject the active context into logs.

Typical flow:

~~~mermaid
flowchart LR
    A[Client request] -->|traceparent| B[API gateway]
    B -->|same trace_id, child span| C[Checkout service]
    C -->|same trace_id, child span| D[Payment service]
    C --> E[Structured JSON log]
    D --> F[Structured JSON log]
    E --> G[Telegraf tail]
    F --> G
    G --> H[(InfluxDB)]
    H --> I[Query by trace_id]
    I --> J[Trace backend / trace viewer]
~~~

Never generate a random trace ID per log line. Read the trace context from the active span so all logs for the same request share the same trace ID. If a request arrives without a trace, instrumentation can start a new trace per the system's sampling policy.

### 3.3. Connecting Logs with Metrics and Trace Backends

To pivot from dashboards to logs:

- Share common `service`, `environment`, `host`, and `route_template` labels across logs and metrics.
- Use timestamps to query the same investigation window—for example, 5 minutes before and after a latency spike.
- Use `trace_id` to open the corresponding trace in the trace backend.
- Use `span_id` to locate the exact operation inside the trace.
- Use `request_id` when looking up details in API gateways or business systems.

InfluxDB stores only the log fields written by the pipeline; writing `trace_id` does not create trace spans automatically. Store traces in an OpenTelemetry-compatible trace backend and use the trace ID as the link. Do not expect InfluxDB to replace a trace viewer or full-text log search engine.

## 4. When Is InfluxDB a Good Choice for Logs?

InfluxDB fits structured event logs with controlled volume, clear timestamps, and queries driven primarily by time, service, environment, host, severity, or selected business dimensions.

Good fits:

- Request error logs containing service, route, severity, trace_id, and duration_ms.
- Device or sensor events with state and timestamps.
- Audit events with fixed schemas and clear retention.
- Operational logs analyzed alongside metrics over a time window.

InfluxDB is not always ideal for all raw logs:

- Full-text search across billions of arbitrary messages.
- Logs carrying huge nested JSON payloads or constantly mutating schemas.
- Regex/full-text scans across all messages over long retention windows.
- Storing every high-throughput request log where lookups by arbitrary IDs dominate.

In those scenarios, consider a log backend built with inverted indexes and full-text search. You can send critical logs, normalized events, or aggregates into InfluxDB while keeping raw logs in a dedicated log store.

## 5. Designing Log Schemas in InfluxDB

### 5.1. Measurement/Table and Attributes

In InfluxDB 1.x/2.x, use a stable measurement such as `app_log`. In InfluxDB 3, a measurement maps to a table. Do not create a new measurement per service, request, or event ID; use tags and fields to describe source and content.

| Group | Attribute | Recommended Default for InfluxDB 1.x/2.x | Reason |
| --- | --- | --- | --- |
| Source | service | Tag | Small value set, frequently filtered |
| Source | environment | Tag | Bounded domain |
| Source | host | Tag | Used to group and isolate instances |
| Level | severity | Tag | DEBUG through FATAL, small domain |
| HTTP | route | Tag | Use route templates, not raw URLs |
| HTTP | status_class | Tag | 2xx, 4xx, 5xx |
| HTTP | http_status_code | Integer field | Analytical/counting value |
| Request | request_id | String field | Typically unique per request |
| Trace | trace_id | String field | Very high cardinality in TSM 1.x/2.x |
| Trace | span_id | String field | Very high cardinality |
| Content | message | String field | Log text, does not need indexing |
| Event | event_name | String field, or tag if small and stable | Choose based on query patterns |
| Performance | duration_ms | Float field | Numeric value for calculations |

Tag values are indexed in InfluxDB 1.x/2.x; field values are not indexed. Therefore, reserve tags for dimensions frequently used in filters or `GROUP BY` with bounded value sets. `trace_id`, `span_id`, `request_id`, email addresses, session IDs, raw URLs, and free-form messages generally should not be tags in TSM 1.x/2.x because they cause series cardinality explosions.

### 5.2. InfluxDB 3 Behaves Differently

Do not apply TSM 1.x/2.x cardinality rules blindly to InfluxDB 3:

- InfluxDB 3 Core supports very high tag values and series cardinality; documentation notes tag cardinality does not degrade performance the way earlier generations did.
- In InfluxDB 3, a row's primary key is the timestamp combined with the tag set.
- Overly complex tag sets still complicate primary keys and sorting. Wide, multi-column, or sparse schemas can still reduce performance.
- Physical column order is set on the first write; frequently queried tags should appear earlier in initial line protocol ordering.

Thus, in InfluxDB 3, `trace_id` may be considered as a tag if filtering directly by trace ID is a major workload. However, benchmark with realistic tag counts, column counts, and queries. Do not turn every log attribute into a tag solely because the engine supports high cardinality.

### 5.3. Avoiding Unstable Schemas

Avoid:

- Generating dynamic field keys from exception names or usernames.
- Putting full URLs with query strings and path IDs into tags.
- Putting messages or stack traces into tags.
- Using the same name for both a tag and a field in one measurement/table.
- Writing strings at times and integers at other times for the same field.
- Creating separate measurements/tables per request or trace.

Normalize routes into route templates like `/orders/{orderId}`; keep concrete URLs, when needed for debugging, in a field or dedicated log backend. Keep schemas consistent across services so queries and dashboards remain reusable.

### 5.4. Protecting Sensitive Data

Before writing logs, strip or mask:

- Authorization headers, cookies, access tokens, API keys, passwords.
- Payment card numbers, unnecessary PII, or health data.
- Request/response bodies containing secrets or user payloads.
- Query strings carrying tokens or sensitive parameters.

Structured logs make field-level filtering and masking easier, but do not make data safe automatically. Redact at the application or collector before sending to the database.

## 6. JSON Lines Format for Applications

### 6.1. Sample Record

Each line in `app.jsonl` contains one JSON object:

~~~json
{"timestamp":"2026-12-07T09:12:33.123456789Z","observed_timestamp":"2026-12-07T09:12:33.125000000Z","severity_text":"ERROR","severity_number":17,"service_name":"checkout","environment":"prod","host_name":"checkout-02","route_template":"/orders/{orderId}","status_class":"5xx","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","span_id":"00f067aa0ba902b7","request_id":"req-01JEV8F6N2","http_status_code":502,"duration_ms":124.7,"event_name":"payment.gateway.timeout","body":"Payment gateway timeout"}
~~~

Principles:

1. `timestamp` uses UTC and the highest precision genuinely provided by the source.
2. `observed_timestamp` captures when the collector received the log, useful for measuring ingest delay.
3. `severity_text` uses a standardized vocabulary, not free-form phrases.
4. `route_template` is normalized without concrete IDs.
5. `trace_id` and `span_id` come from OpenTelemetry context.
6. `body` is concise; stack traces or exception details are logged only when needed and must be redacted.

### 6.2. Timestamps and Precision

InfluxDB line protocol supports Unix timestamps and APIs accept explicit precision. InfluxDB 1.x/2.x assume nanoseconds by default if precision is omitted. InfluxDB 3 native APIs can auto-detect precision when configured; specifying explicit precision matching the actual timestamps is still best practice.

Do not fabricate nanosecond precision if the application records only milliseconds. Clock skew across hosts breaks log-to-trace alignment. Sync NTP and enforce UTC throughout the pipeline.

### 6.3. Timestamp Collisions

An InfluxDB point is identified by measurement/table, tag set, and timestamp. Fields are not part of point identity. Thus, if two log records share the same measurement, tag set, and timestamp, they may merge into one point, overwriting duplicate field keys.

This frequently happens when:

- The application logs timestamps at millisecond resolution only.
- Multiple requests with identical service/host/route/severity occur within the same millisecond.
- `trace_id` and `request_id` are stored as fields and therefore do not distinguish point identity.

Solutions:

- Use higher-resolution event timestamps if supported by the source.
- If limited to milliseconds, estimate collision rate against throughput and tag set.
- Add a controlled disambiguating tag only if cardinality cost is acceptable (especially in InfluxDB 1.x/2.x).
- If every distinct log event with an arbitrary ID must be preserved and unique timestamps/series keys cannot be guaranteed, use a log store designed for raw events.

Never assume moving `request_id` from a tag to a field makes points unique; fields do not participate in point identity.

## 7. Collecting Log Files with Telegraf `inputs.tail`

### 7.1. Why Use `tail`?

`inputs.tail` is a Telegraf service input plugin that continuously reads lines appended to files much like `tail -f`. It watches file patterns, parses lines with the configured `data_format`, and supports tracking metrics to confirm handoff to outputs.

Key options:

| Option | Meaning |
| --- | --- |
| files | File or glob patterns to watch |
| initial_read_offset | Starting position: `beginning`, `end`, `saved-or-beginning`, `saved-or-end` |
| watch_method | `inotify` or `poll`; Windows requires `poll` |
| path_tag | Tag recording the file path; set to empty string to omit this tag |
| max_undelivered_lines | Limit of lines awaiting output confirmation |
| data_format | Line parser, e.g., `xpath_json` |

`inputs.tail` is a service input, so standard `interval` does not drive polling cadence like periodic inputs. Plugin docs also note `--test`, `--test-wait`, and `--once` may not produce output for service inputs; verify by running Telegraf and appending test records to the file.

### 7.2. Choosing `initial_read_offset`

- `saved-or-end`: resume saved offset; if none exists, start at end of file—suitable when collecting only new logs.
- `saved-or-beginning`: resume saved offset; if none exists, read from start—suitable for initial backfill.
- `beginning`: always read from start, ignoring saved offsets.
- `end`: always ignore existing content and read only subsequent appends.

Choose based on deployment goals. Never accidentally switch from `saved-or-end` to `beginning` on large log files, or Telegraf may re-ingest the entire history.

### 7.3. Configuring Telegraf with `xpath_json`

Current Telegraf docs recommend `xpath_json` for new JSON configs, especially with nested objects and arrays. The example below assumes each line is a JSON object per Section 6:

~~~toml
[[inputs.tail]]
  files = ["/var/log/myapp/*.jsonl"]
  initial_read_offset = "saved-or-end"
  watch_method = "inotify"
  path_tag = ""
  max_undelivered_lines = 1000
  data_format = "xpath_json"

  [[inputs.tail.xpath]]
    metric_name = "string('app_log')"
    timestamp = "/timestamp"
    timestamp_format = "2006-01-02T15:04:05.999999999Z07:00"
    timezone = "UTC"

    [inputs.tail.xpath.tags]
      service = "/service_name"
      environment = "/environment"
      host = "/host_name"
      severity = "/severity_text"
      route = "/route_template"
      status_class = "/status_class"

    [inputs.tail.xpath.fields]
      message = "string(/body)"
      event_name = "string(/event_name)"
      trace_id = "string(/trace_id)"
      span_id = "string(/span_id)"
      request_id = "string(/request_id)"
      observed_timestamp = "string(/observed_timestamp)"
      duration_ms = "number(/duration_ms)"

    [inputs.tail.xpath.fields_int]
      severity_number = "/severity_number"
      http_status_code = "/http_status_code"
~~~

On Windows, set `watch_method = "poll"` instead of `inotify`. If log payloads have a different layout, adjust XPaths to match actual JSON. Avoid `field_selection = *` across arbitrary keys when payloads hold extraneous fields; listing fields explicitly stabilizes schemas and reduces accidental ingestion of sensitive data.

If maintaining legacy configs using `json_v2`, Telegraf still supports that parser. However, current documentation recommends `xpath_json` for new configs. `json_v2` uses GJSON paths with `timestamp_path`, `timestamp_format`, and `tag`/`field`/`object` tables; do not confuse GJSON syntax with XPath.

### 7.4. Multiline Logs

With JSON Lines, each record should occupy one line. Stack traces can be serialized into a single JSON string with escaped newlines. If a source writes plain-text multiline logs, Telegraf `tail` offers a multiline parser to group lines belonging to one event; configure the start-of-event pattern and timeout carefully. Avoid overly broad regexes that merge independent events.

## 8. Writing Logs Across InfluxDB Generations

Telegraf converts parsed logs into metrics, and the output plugin writes line protocol. Select the output matching your server:

### 8.1. InfluxDB 1.x

InfluxDB 1.x uses databases and retention policies. Create the database/RP beforehand, then configure the writer:

~~~toml
[[outputs.influxdb]]
  urls = ["http://influxdb:8086"]
  database = "observability"
  retention_policy = "logs_14d"
  skip_database_creation = true
  username = "telegraf_writer"
  password = "${INFLUX_PASSWORD}"
~~~

`skip_database_creation = true` fits setups where administrators pre-create databases/RPs and Telegraf holds write-only access. Use a least-privilege account; when authentication is enabled, never run collectors with admin credentials.

### 8.2. InfluxDB 2.x

InfluxDB 2.x uses organizations and buckets. Telegraf uses `outputs.influxdb_v2`:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "platform"
  bucket = "application-logs"
~~~

The token needs write access only to the target bucket. Separating log buckets from metric buckets allows independent retention, quotas, and access control.

### 8.3. InfluxDB 3.x

For InfluxDB 3 Core, Telegraf 1.38+ includes the native `outputs.influxdb_v3` plugin:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "${INFLUX_TOKEN}"
  database = "observability"
~~~

The native plugin uses the `/api/v3/write_lp` HTTP API. If using Telegraf older than 1.38 or maintaining older configs, `outputs.influxdb_v2` works via the v2 compatibility API; when writing to InfluxDB 3 Core, set `organization = ""` and set `bucket` to the database name. The v1 compatibility output can also be used where appropriate.

### 8.4. Do Not Enable Multiple Outputs Without Purpose

The snippets above are alternatives depending on target server. Configure multiple outputs only when dual-writing is intentionally designed. Dual-writing increases network usage, storage footprint, and failure points when one backend goes down.

## 9. Resulting Line Protocol After Parsing

For the sample log in Section 6, Telegraf can emit an equivalent point:

~~~text
app_log,service=checkout,environment=prod,host=checkout-02,severity=ERROR,route=/orders/{orderId},status_class=5xx severity_number=17i,http_status_code=502i,duration_ms=124.7,event_name="payment.gateway.timeout",message="Payment gateway timeout",trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7",request_id="req-01JEV8F6N2",observed_timestamp="2026-12-07T09:12:33.125000000Z" 1796634753123456789
~~~

This point contains:

- Measurement/table: `app_log`.
- Tags: `service`, `environment`, `host`, `severity`, `route`, `status_class`.
- Fields: `severity_number`, `http_status_code`, `duration_ms`, `event_name`, `message`, `trace_id`, `span_id`, `request_id`, `observed_timestamp`.
- Timestamp: event time at the end of the line protocol.

Line protocol requires at least one field; string fields must be quoted and properly escaped. Never include raw newlines inside tag/field values. Consistently sorting tag keys before writing keeps line protocol deterministic and benefits write/compression performance in TSM generations.

## 10. Querying Logs in InfluxDB 1.x with InfluxQL

Example retrieving ERROR logs from the `checkout` service over the last 15 minutes:

~~~sql
SELECT
  "message",
  "event_name",
  "trace_id",
  "span_id",
  "request_id",
  "http_status_code",
  "duration_ms"
FROM "observability"."logs_14d"."app_log"
WHERE time >= now() - 15m
  AND "service" = 'checkout'
  AND "environment" = 'prod'
  AND "severity" = 'ERROR'
ORDER BY time DESC
LIMIT 500;
~~~

To find logs for a specific trace:

~~~sql
SELECT
  "message",
  "event_name",
  "trace_id",
  "span_id",
  "request_id",
  "http_status_code",
  "duration_ms"
FROM "observability"."logs_14d"."app_log"
WHERE time >= now() - 30m
  AND "service" = 'checkout'
  AND "trace_id" = '4bf92f3577b34da6a3ce929d0e0e4736'
ORDER BY time ASC;
~~~

In InfluxQL, `trace_id` in this example is a string field. Field values are not indexed like tags; querying fields requires scanning points within the selected time range. Therefore, always narrow the time range and include tag filters such as `service`, `environment`, `host`, or `severity` before filtering on trace ID.

InfluxQL supports string field comparisons in `WHERE`; string literals use single quotes. Regex matching also works on string fields but costs more resources than exact matches. Do not use regexes over `message` as a substitute for full-text search.

## 11. Querying Logs in InfluxDB 2.x with Flux

Flux returns data with one field per row using `_field` and `_value` columns. To reconstruct a log record as a single row, apply `pivot()` after narrowing the time range, measurement, tags, and needed fields.

~~~flux
from(bucket: "application-logs")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "app_log" and
        r.service == "checkout" and
        r.environment == "prod" and
        r.severity == "ERROR"
    )
    |> filter(fn: (r) =>
        r._field == "trace_id" or
        r._field == "span_id" or
        r._field == "request_id" or
        r._field == "message" or
        r._field == "event_name" or
        r._field == "http_status_code" or
        r._field == "duration_ms"
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> filter(fn: (r) =>
        r.trace_id == "4bf92f3577b34da6a3ce929d0e0e4736"
    )
    |> sort(columns: ["_time"], desc: false)
~~~

Tags belong to the Flux table's group key and remain preserved after pivoting. Limiting `_field` prior to pivoting reduces the number of columns constructed. Pivoting across overly wide time ranges or all fields consumes significant RAM and CPU; for investigative queries, narrow time and dimensions first.

If you only need error counts by service and severity, pivoting log records is unnecessary. Filter an appropriate field and aggregate over time windows; `pivot` is for cases needing multiple fields of the same log point combined.

## 12. Querying Logs in InfluxDB 3 with SQL

InfluxDB 3 uses databases/tables and SQL. Example:

~~~sql
SELECT
  time,
  service,
  environment,
  host,
  severity,
  route,
  event_name,
  trace_id,
  span_id,
  request_id,
  http_status_code,
  duration_ms,
  message
FROM app_log
WHERE time >= now() - INTERVAL '15 minutes'
  AND service = 'checkout'
  AND environment = 'prod'
  AND severity = 'ERROR'
  AND trace_id = '4bf92f3577b34da6a3ce929d0e0e4736'
ORDER BY time ASC
LIMIT 500;
~~~

In InfluxDB 3, SQL `WHERE` clauses filter both tags and fields. If `trace_id` is a field, queries still read data according to time/table partitions; if workloads frequently filter by trace ID, consider making it a tag per v3 schema characteristics and benchmark first. Tag sets form part of the primary key, so excessive tags still complicate keys.

## 13. Trace ID Correlation Strategy by Version

| Version | Recommended Default Storage | Query Approach | Trade-Off |
| --- | --- | --- | --- |
| InfluxDB 1.x | `trace_id`, `span_id`, `request_id` as fields | InfluxQL filtering time + tags first, then ID fields | Avoids raising series cardinality, though field filters are unindexed |
| InfluxDB 2.x | Same as 1.x with TSM buckets | Flux filter time/tags, pivot, then filter ID fields | Pivoting can be resource-heavy over wide time ranges |
| InfluxDB 3.x | Field or tag depending on workload | SQL filter by time, service, and trace ID | Tag cardinality lacks TSM's index penalty, yet tag set/column layout still matters |

If opening traces from logs is a common workflow, store `trace_id` and `span_id` in a log backend/trace backend supporting direct ID lookups. In InfluxDB 1.x/2.x, do not trade away RAM/indexes by making every trace ID a tag across all log volume solely to speed up rare lookups.

## 14. Linking Logs with Metrics and Events

Typical investigation workflow:

1. Dashboards show checkout service p95 latency climbing between 09:10 and 09:15.
2. Use the same `service=checkout`, `environment=prod`, `host`, and `route_template` to filter logs over the same window.
3. Filter severity ERROR or WARN and spot events like `payment.gateway.timeout`.
4. Copy `trace_id` from the log and open the matching trace in the trace backend.
5. Use `span_id` to isolate the slow operation, dependency, or database call causing the failure.
6. Use `request_id` for additional lookup in the API gateway or business systems.

Dimensions to align:

| Dimension | Metrics | Logs | Traces |
| --- | --- | --- | --- |
| service | Tag/label | Tag/resource attribute | Resource attribute |
| environment | Tag/label | Tag/resource attribute | Resource attribute |
| host/instance | Tag/label | Tag/resource attribute | Resource attribute |
| route template | Tag/label if stable cardinality | Tag | Span attribute |
| trace_id | Usually omitted from metrics due to cardinality | Field in TSM 1.x/2.x; schema-dependent in v3 | Native trace ID |
| timestamp | Sample time | Event time | Span start/end time |

There is no need to attach individual request IDs to metric time series for correlation. Metrics should aggregate along bounded dimensions; logs and traces hold per-request detail.

## 15. Managing Log Volume, Retention, and Cost

### 15.1. Separating Log Data from Metrics

Place logs in a separate database/bucket to:

- Apply shorter retention to verbose logs.
- Enforce separate read permissions since logs may hold more sensitive information.
- Tune write buffers, batching, and query budgets independently.
- Prevent log spikes from degrading critical metric workloads.

### 15.2. Choosing Retention by Purpose

Illustrative policy examples (not InfluxDB defaults):

| Data Class | Reference Retention | Purpose |
| --- | --- | --- |
| DEBUG/TRACE | Disabled in production or 1–3 days | Short-term debugging |
| INFO | 3–7 days | Routine operations |
| WARN/ERROR | 14–30 days | Incident analysis |
| Mandatory audit logs | Per compliance policy | Controlled retention and restricted access |

Do not retain raw logs indefinitely inside metric buckets just because disk space currently looks plentiful. For long-term retention, consider archives/low-cost object storage or a log backend engineered for long-term log storage.

### 15.3. Reducing Log Volume at the Source

- Disable DEBUG in production unless temporarily toggled for a specific service/trace.
- Use consistent event names and clear severities.
- Avoid logging the same exception repeatedly at every layer when one boundary record suffices.
- Filter noisy health checks and access logs if they serve no use case.
- Align logging with trace sampling policies; if traces are sampled out, logs should not assume a trace viewer entry always exists.

### 15.4. Batching and Timestamp Precision

Telegraf batches metrics before writing. InfluxDB v1 commonly recommends batches around 5,000–10,000 points for many workloads; InfluxDB 3 Core recommends batches of 10,000 line protocol lines or 10 MB, whichever comes first. Treat these as benchmarking starting points rather than optimal numbers for all log sizes.

Use the coarsest timestamp precision genuinely provided by the source that still distinguishes events. When logs emit multiple events within a millisecond, never downgrade precision solely to shrink payloads if doing so causes point collisions.

## 16. Pipeline Reliability and File Rotation

### 16.1. Offsets and Restarts

Telegraf `tail` persists offsets to resume reading files after restarts. Choose `saved-or-end` or `saved-or-beginning` according to ingest policy. For an initial backfill, start from the beginning; for collecting only new logs, start from the end when no offset exists.

Do not assume file tail pipelines are exactly-once. Restarts, file rotations, output retries, or offset resets can produce duplicates or gaps. Best practices:

- Keep log files and Telegraf state/offset files on durable storage.
- Verify application rename/reopen behavior during log rotation.
- Ensure the Telegraf service user has read access to files and directories.
- Use stable source timestamps so replaying the same event does not create points at new timestamps.
- Monitor parser errors, output errors, and unacknowledged line counts.

### 16.2. File Rotation

When `logrotate` renames old files and creates new ones, verify Telegraf `tail` tracks the glob pattern and picks up new files. Do not delete rotated files before the collector finishes reading them unless another replay path exists. On Linux, `inotify` is suitable; on Windows, Telegraf `tail` requires `poll`.

### 16.3. Buffers and Outages

`metric_buffer_limit` in Telegraf absorbs brief output interruptions, but it is an in-memory buffer. During prolonged InfluxDB outages, the buffer fills and new/old metrics can be dropped per plugin/agent policy. Where zero log loss is required, use queues or disk-backed buffering agents, keep source files long enough for replay, and monitor backlogs.

Tracking metrics in `tail` let the plugin know when metrics have been handed to outputs; this aids acknowledgment/offset handling without turning the entire pipeline into an exactly-once transaction. Test idempotency and replay behavior in a lab.

## 17. Security and Access Control

- Run Telegraf as a user with read-only access restricted to required logs.
- Do not grant Telegraf access to all of `/var/log` if only specific files are needed.
- Enforce TLS when writing across untrusted networks.
- Store tokens/passwords in environment variables or a secret store.
- Issue tokens/users scoped to write only to the target database/bucket.
- Apply role-based read access to logs, which often contain more sensitive data than metrics.
- Redact secrets prior to parsing or writing; do not rely on dashboards to mask stored data later.
- Restrict edit permissions on Telegraf configs, as parser/tag edits can reshape schemas across the board.

## 18. Troubleshooting

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| No new logs | Wrong file glob, Telegraf lacks read permission, service input not running | Check files, permissions, and Telegraf debug logs |
| Telegraf produces no metrics | XPath/GJSON paths do not match actual JSON | Test a sample line, paths, type conversions, and parser errors |
| Timestamps shifted by hours | Missing timezone or wrong parser timezone | Standardize on UTC, set timezone, verify Go time layout |
| Logs appear delayed | File buffers, output retries, collector lag, or clock skew | Compare event timestamp against observed timestamp |
| Logs lost after restart | Ephemeral offset/state or files rotated/deleted | Check saved offsets, state directory, and file lifecycle |
| Duplicate logs | File re-read, retries/replays, or re-ingested from beginning | Check offsets, source timestamps, and idempotency policy |
| Multiple logs merged/overwritten | Identical measurement, tag set, and timestamp | Check timestamp precision and point identity |
| Rapid cardinality growth in v1/v2 | `trace_id`, `request_id`, raw URLs, or messages used as tags | Audit tag schema; move free-form IDs to fields |
| Slow trace ID queries in v1/v2 | Trace ID stored as field with wide time range | Narrow time/service/severity filters or use trace/log backend |
| Heavy Flux queries | Pivoting too many fields or too wide a time range | Filter tags/time/fields before pivoting; select only needed columns |
| InfluxDB rejects writes | Field type conflict, invalid line protocol, or auth failure | Check Telegraf output errors and field types |
| Rapid log disk growth | Long retention, high INFO/DEBUG volume, large messages/stack traces | Reduce ingest, tighten retention, and archive |
| Log paths appearing as tags | Default `path_tag` retained | Set `path_tag = ""` or normalize to low-cardinality path tags |

## 19. Lab: Collecting JSON Logs and Opening Traces from Logs

### Step 1. Generate JSON Lines

Create `/var/log/myapp/app.jsonl`, with one JSON object per line matching Section 6. Use valid `trace_id` and `span_id` values, fixed route templates, and no tokens or passwords.

### Step 2. Configure Telegraf `tail`

Add `inputs.tail` and the `xpath_json` parser per Section 7.3. Use `saved-or-beginning` for initial sample file backfill; switch to `saved-or-end` if the lab should ingest only new logs.

### Step 3. Configure Output

Choose one output matching your target InfluxDB:

- InfluxDB 1.x: `outputs.influxdb`, database, and retention policy.
- InfluxDB 2.x: `outputs.influxdb_v2`, organization, and bucket.
- InfluxDB 3.x: Telegraf 1.38+ with `outputs.influxdb_v3` and database.

### Step 4. Run Telegraf and Append Logs

Start Telegraf with the lab config and debug logging. Append a new JSON line to the file; verify the parser reports no errors and the output receives metrics. Because `inputs.tail` is a service input, do not rely solely on `--test` to validate the plugin.

### Step 5. Verify Schema

Verify the `app_log` measurement/table contains:

- Tags: `service`, `environment`, `host`, `severity`, `route`, `status_class`.
- Fields: `message`, `event_name`, `trace_id`, `span_id`, `request_id`, `duration_ms`, `http_status_code`, and observed timestamp.
- Timestamp: UTC event time.

### Step 6. Query Logs

Run the query for your InfluxDB version from Sections 10, 11, or 12. Filter by service, severity, and time range first; then filter by trace ID.

### Step 7. Pivot to Trace

Copy `trace_id` from the log result and look it up in the trace viewer. Locate the matching span via `span_id`, then compare span duration against the log's `duration_ms`.

### Step 8. Test Restarts and Replays

Restart Telegraf, append another log line, and verify offsets resume cleanly. Trigger a file rotation in the lab; observe duplicates, missing lines, and output retries. Never delete source files before confirming the collector finished reading them.

### Completion Criteria

- JSON logs parsed into records with a stable schema.
- Event timestamps and observed timestamps distinguished.
- Telegraf `tail` reads newly appended logs and resumes across restarts.
- Logs include `service`/`environment`/`host`/`severity` and trace context.
- Queries filter logs by service and trace ID within a time range.
- Learner can explain point collisions and cardinality trade-offs.
- Output uses a least-privilege token/user and separate retention for logs.

## 20. Pre-Production Checklist

- [ ] Every log event is a single complete JSON Lines record.
- [ ] Source timestamps use UTC with appropriate precision.
- [ ] Observed timestamp included to measure ingest delay when needed.
- [ ] Severity, service, environment, host, and route template use standardized values.
- [ ] `trace_id` and `span_id` come from OpenTelemetry context; `request_id` serves its own purpose.
- [ ] No tokens, passwords, cookies, or unnecessary PII written into logs.
- [ ] Tag/field schema tailored to InfluxDB version.
- [ ] InfluxDB 1.x/2.x avoids random IDs as tags across full log volumes.
- [ ] InfluxDB 3 schema designed around primary key/tag set, column order, and table width.
- [ ] Timestamp collisions evaluated where multiple logs share timestamp and tag set.
- [ ] Telegraf `tail` properly tracks file globs, offsets, and rotation.
- [ ] Parser paths and field types tested against sample logs.
- [ ] `path_tag` disabled or normalized to avoid filename-driven tag cardinality growth.
- [ ] Output plugin matches InfluxDB and Telegraf versions.
- [ ] Token/user granted write permission only to the target database/bucket.
- [ ] Separate log retention, volume, and query budgets monitored.
- [ ] Alerts configured for parser errors, output errors, backlogs, and disk usage.
- [ ] Replay procedure documented for collector or InfluxDB outages.
- [ ] Metrics and log dashboards share `service`/`environment`/`host`/`route` dimensions.
- [ ] Trace IDs resolve to corresponding traces in the trace backend.

## 21. Self-Check Questions

1. **How do structured logs differ from free-form logs?** They have named fields with explicit data types and stable semantics.
2. **How do `timestamp` and `observed_timestamp` differ?** One marks when the event occurred; the other marks when the collector observed the log.
3. **Does `request_id` replace `trace_id`?** No; request ID follows application conventions, whereas trace ID links a distributed trace.
4. **What is `span_id` used for?** Identifying a specific operation/span within a trace.
5. **Why should routes use route templates?** To prevent every path ID from creating a distinct tag value.
6. **Why shouldn't `trace_id` be a default tag in InfluxDB 1.x/2.x?** Each new trace ID creates a new series/index entry and drives up cardinality rapidly.
7. **Does InfluxDB 3 have the same cardinality penalty as TSM?** No; v3 handles massive cardinality, though complex tag sets and wide schemas still carry costs.
8. **What does Telegraf `tail` do?** Reads newly appended lines from files and parses them into Telegraf metrics.
9. **Why do Telegraf docs recommend `xpath_json` for new JSON configs?** It handles nested documents and arrays more flexibly.
10. **Where does InfluxDB 2.x store logs?** In a bucket via `outputs.influxdb_v2`.
11. **Which version is required for Telegraf's native InfluxDB 3 output?** Telegraf 1.38+ with `outputs.influxdb_v3`.
12. **Why can points get merged?** Identical measurement/table, tag set, and timestamp share the same point identity.
13. **Is a `trace_id` field indexed in InfluxDB 1.x?** No; field filters must scan points within the time range.
14. **Why separate log retention?** Logs typically have much higher volume and different retention requirements than metrics.
15. **Does Telegraf's in-memory buffer guarantee zero log loss during long outages?** No; source replay or disk-backed queues are needed for high durability.

## 22. Official References

- [Telegraf — Tail Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/tail/): file globs, offsets, watch methods, multiline, and tracking metrics.
- [Telegraf — Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/): choosing JSON parsers and mapping inputs to metrics.
- [Telegraf — XPath JSON input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/xpath_json/): recommended JSON parser for nested documents/arrays, timestamps, tags, and fields.
- [Telegraf — JSON v2 input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/): GJSON paths and existing compatible configuration.
- [Telegraf — InfluxDB v1 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb/): database, retention policy, and authentication.
- [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/): token, organization, and bucket.
- [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): native `outputs.influxdb_v3` from Telegraf 1.38 and compatibility outputs.
- [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): measurement, tags, fields, timestamps, and precision.
- [InfluxDB 1.x — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/): tags/fields, indexing, and series cardinality.
- [InfluxDB 1.x — InfluxQL data exploration](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): `WHERE` on fields/tags and timestamps.
- [InfluxDB 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): line protocol, WAL, cache, and TSM.
- [InfluxDB 2.x — Flux filter fields](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/): filtering by measurement, field, and tag.
- [InfluxDB 2.x — Flux pivot](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/pivot/): pivoting vertical fields into columns.
- [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): tables, tags/fields, primary keys, cardinality, and column ordering.
- [InfluxDB 3 Core — SQL basic queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): querying by time, tags, and fields.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): timestamps, observed timestamps, severity, body, resource, and trace context.
- [OpenTelemetry — Trace context in non-OTLP log formats](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/): `trace_id`, `span_id`, and `trace_flags` field names in JSON/plain text.

**Key takeaway:** Structured logs enable querying and correlating incidents by service, severity, timestamp, and trace context. Telegraf `tail` collects JSON Lines, parsers convert records into measurements/tables with clear tags and fields, and outputs write to the matching InfluxDB generation. Keep schemas stable, manage cardinality per version, ensure timestamps distinguish events, and use trace IDs to open corresponding traces in your trace backend.
