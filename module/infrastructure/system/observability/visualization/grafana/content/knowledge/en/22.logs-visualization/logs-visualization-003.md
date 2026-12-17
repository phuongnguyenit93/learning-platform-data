# Displaying Order, Severity, and Fields in the Logs Panel

## 1. Scenario: Logs Exist, Yet On-Call Investigation Is Still Difficult

A `checkout` service starts returning HTTP 504 after a new release. An on-call engineer opens the Grafana Logs panel backed by Loki and sees thousands of lines. However, the newest lines sit at the bottom; many `level="error"` lines appear in Unknown color; long JSON payloads span the full width; and fields like `service`, `route`, `status`, and `trace_id` are buried inside the details pane.

The data may be accurate, yet the panel remains hard to use if **order, severity, and fields** are poorly organized. Readers need to know which lines are newest, which are severe, which fields identify the subject, and when to open details.

This lesson belongs to the **Logs Visualization** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; learners use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents.

### Learning Objectives

After this lesson, learners will be able to:

1. Choose **Newest first** or **Oldest first** order based on on-call vs. historical investigation goals.
2. Understand timestamps, millisecond/nanosecond precision, and limits when inferring causal relationships.
3. Explain how Grafana detects log levels from labels/fields and log content.
4. Standardize severity, troubleshoot Unknown levels, and understand that color is not proof of impact.
5. Configure timestamps, JSON prettify, line wrapping, highlighting, columns, and log details.
6. Distinguish **indexed labels**, **structured metadata**, and **parsed fields** in Loki.
7. Use LogQL parsers to filter/extract fields without confusing parser output with stream labels.
8. Understand unique labels, deduplication, controls, query limits, and infinite scrolling.
9. Configure derived fields to open Tempo traces from `trace_id`.
10. Verify access permissions, sensitive information, and panel durability after provisioning.

> **Principle:** The Logs panel displays **the records returned by the query**. Order and color help orient the reader; conclusions must rest on timestamps, original content, fields, and the data source. Hiding duplicates or changing sort order does not modify ingested data.

## 2. What Components Does the Logs Panel Display?

The Grafana Logs visualization presents log records from log-capable data sources such as Loki, Elastic, or InfluxDB. Each line typically includes:

- **Timestamp:** the time of the log entry provided by the data source.
- **Log level/status:** the severity detected by Grafana and represented by color.
- **Log line/body:** the main message content.
- **Log details:** an expandable section showing labels, detected fields, and links.

The Logs panel is often placed alongside Time series panels to correlate logs with metrics over the same time range.

### 2.1. Preferred Log Format

Grafana prefers structured log data:

| Field | Type/Meaning |
| --- | --- |
| `timestamp` | Time-typed field positioning the log entry |
| `body` | String content of the log line |
| `severity` | Severity level if provided by the source |
| `id` | Record identifier if available |
| `labels` | Context attached to the record |

For legacy log-shaped data frames, Grafana may use the **first time field** as the timestamp/sort key; the second field as the record title; and subsequent fields collapsed into the log record. If a message contains a matching `level` or `lvl`, the visualization can use that value for color coding.

Do not assume every data source returns the same column order. When a panel displays incorrectly, inspect Table view/Panel inspect and the actual schema.

### 2.2. A Timestamp Inside the Message Is Not Necessarily the Sorting Timestamp

A log line may contain:

```text
2026-12-08T06:12:30Z level=error message="upstream timeout"
```

However, the timestamp used for sorting may be a separate timestamp field sent by the agent/collector. The Logs panel usually relies on the **log record timestamp**, rather than automatically replacing it with a date-time string inside the body.

If the ordering looks wrong, inspect the collection pipeline, timezone, and source timestamp before flipping Order.

## 3. Choosing Order: Newest First or Oldest First?

The Logs visualization provides an **Order** option:

- **Newest first:** latest logs at the top; suited for on-call dashboards and checking current status.
- **Oldest first:** earliest logs at the top; suited for reconstructing an incident timeline within a chosen time range.

### 3.1. Newest First for On-Call

Operators usually need to see the most recent error, newly completed deploy, latest retry, or current state. Newest first brings fresh events to the top to reduce scrolling.

### 3.2. Oldest First for Incident Review

During historical investigation, readers typically start at the beginning: request received, service calling a dependency, timeout occurring, retry attempted, and request returning 504. Oldest first lets you read in ascending chronological order.

### 3.3. Infinite Scrolling and Load Direction

When **Enable infinite scrolling** is enabled, the Logs panel can request more results as you scroll to the end of the list:

- Newest first: scroll down to fetch **older** logs.
- Oldest first: scroll down to fetch **newer** logs.

Infinite scrolling still depends on the query limit, data source, and time range; it does not guarantee loading every stored log indefinitely.

### 3.4. Order Does Not Prove Causality

Two services can log at the same timestamp due to clock resolution; multiple hosts can have clock skew. Event A appearing before service B in service A's logs does not prove A caused B.

When reconstructing a request, compare timestamps/timezones, `trace_id`/`span_id`, request/correlation IDs, service/instance/route, and traces in Tempo.

## 4. Displaying Timestamps and Time Precision

Under Logs options:

- **Show timestamps** toggles the time column; current Grafana docs note it defaults to off.
- **Timestamp resolution** selects Milliseconds or Nanoseconds.

Milliseconds are usually sufficient for application logs. Nanoseconds help if the source truly provides high-resolution timestamps and events happen very close together. Switching display to nanoseconds **does not create extra precision** if the collector only records timestamps to milliseconds.

Grafana dashboards have timezone preferences. The same timestamp can display differently across timezones. Incident reports should state UTC or include an offset. Do not compare local UI strings against UTC inside a log body without converting to a common frame of reference.

## 5. Detecting Log Levels

Log levels describe the severity/category of a message emitted by an application. Common levels:

| Level | Common Meaning |
| --- | --- |
| `trace` | Deep detail for debugging |
| `debug` | Diagnostic information |
| `info` | Normal operational event |
| `warn` / `warning` | Unusual condition needing attention |
| `error` | An operation/execution path failed |
| `critical` / `fatal` | Severe failure per application convention |

Names and mappings may vary by logging framework, Grafana version, and application normalization. Do not treat red coloring as an SLO rule or proof of a confirmed incident.

### 5.1. Where Does Grafana Look for Level?

According to current Logs visualization documentation, Grafana checks the first matching label name among:

- `level`
- `detected_level`
- `lvl`
- `loglevel`

If no matching label exists, Grafana attempts to detect severity from the **log line content** using supported expressions. If still undetected, the line displays **Unknown log level**.

Consequently, a JSON field like `severity_text` or `severity` may need to be normalized/mapped into a Grafana-recognized field in the pipeline/data source. Do not assume every field named “severity” is handled identically across all versions.

### 5.2. Display Log Level

**Display log level** toggles showing the detected severity indicator. This option changes the UI and does not delete the severity field from Loki.

If many lines show Unknown:

1. Open log details and inspect labels/detected fields.
2. Check `level`/`detected_level`/`lvl`/`loglevel`.
3. Verify actual values such as `ERROR`, `err`, `warning`, or custom names.
4. Normalize levels in the logger/collector/query pipeline.
5. Test a known line and confirm its color.

### 5.3. Standardizing Severity at the Source

Example JSON log:

```json
{
  "timestamp": "2026-12-08T06:12:30.123Z",
  "severity_text": "ERROR",
  "message": "payment upstream timeout"
}
```

If the parser does not map severity into a field Grafana recognizes, the color may show as Unknown. A stable convention such as `level="error"` keeps services more consistent.

Do not convert every message containing the word “failed” into error, as that word can appear in ordinary prose. Severity should reflect **the level determined by the logger/application**.

### 5.4. Color Is Not Proof of Impact

An error may be an expected rejected request; a warning can be significant if it occurs in bursts; info can record a critical deploy. Unknown does not mean a log is unimportant. Use level to prioritize reading, then cross-check metrics, frequency, traces, and user impact.

## 6. Log Line Content: Wrap Lines and Prettify JSON

**Wrap lines** allows long lines to wrap onto new lines. Enable it when messages are long, JSON/stack traces are hard to scroll horizontally, or dashboards are viewed on narrow screens. Disable it when comparing many short lines where long lines would consume too much vertical space. Wrap lines does not merge multiple log records into one; if a stack trace was sent by the collector as separate entries, multiline handling must happen in the ingest pipeline.

**Prettify JSON** reformats JSON log lines; this option does not prettify logfmt, plaintext, or non-JSON stack traces.

Raw JSON:

```json
{"level":"error","service":"checkout","status":504,"message":"upstream timeout","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736"}
```

Prettify makes fields easier to read, though long records can take up significant space. When comparing many lines, consider disabling prettify or using columns for a few key fields.

**Enable logs highlighting** uses built-in syntax highlighting grammars to emphasize relevant parts of a log line. This is a reading aid, not a parser or validator. Highlighted colors in the message do not prove a field was properly extracted.

## 7. Log Details: Viewing Labels and Detected Fields

**Enable log details** enables the expandable area to inspect details of each log line; current docs describe it as enabled by default. **Log Details panel mode** has two options:

- **Inline:** details appear directly below the log line.
- **Sidebar:** details appear in an adjacent side panel.

Inline is convenient when stepping through records sequentially, though opening many details lengthens the list. Sidebar is convenient for keeping the log list and details visible together, though it can narrow the list on small screens. Choose based on dashboard size and on-call workflow.

### 7.1. Working with Fields

Inside log details, users can inspect labels and detected fields. Depending on the data source/UI, each field may support:

- **Filter for value:** add a filter condition matching the value.
- **Filter out value:** exclude the value from results.
- **Show/hide field:** display the field in the log list instead of the full message or hide it.
- **Ad-hoc statistics:** view value statistics across currently displayed logs.
- **Copy:** copy the value.

After filtering, inspect the query to see whether the condition was added to the stream selector or the pipeline.

### 7.2. Enable Columns for Displayed Fields

**Enable columns for displayed fields** turns selected fields into columns. This helps compare `service`, `status`, `route`, or `duration_ms` across rows without expanding each detail pane.

Not every field should become a column. Pick a few high-value fields for investigation; keep the message as the main reading body and details for less frequently used metadata. Option availability and field selection depend on Grafana version/data format.

## 8. Three Types of Metadata/Fields in Loki

Loki distinguishes **stream labels**, **structured metadata**, and **parsed fields**:

| Type | Origin | Role | Example |
| --- | --- | --- | --- |
| **Indexed labels** | Attached to the log stream at ingest | Identify stream, filter efficiently | `service_name`, `environment`, `cluster` |
| **Structured metadata** | Attached to each entry without creating a new stream index label | High-cardinality attributes that remain queryable | `trace_id`, `span_id` |
| **Parsed fields** | Extracted at query time | Read/filter fields inside the log body | `level`, `status`, `duration_ms` |

### 8.1. Indexed Labels: Keep Cardinality Low

Loki indexes labels to locate streams. Suitable labels usually have small, stable value sets such as service, environment, namespace, and cluster.

Do not arbitrarily turn `trace_id`, `request_id`, or user IDs with millions of values into stream labels. High cardinality creates too many streams and raises ingest/query costs.

### 8.2. Structured Metadata: Keeping High-Cardinality Context

`trace_id` and `span_id` are generally better suited to structured metadata than stream labels. They attach to each entry and can be queried without creating a separate stream per value.

Structured metadata is not a free index; follow Loki limits/configuration and consider identifier security.

### 8.3. Parsed Fields: Created at Query Time

`| json` or `| logfmt` extracts fields for filtering/display. These fields do not automatically become indexed stream labels created at ingest.

Therefore, a field appearing in Log Details does not necessarily appear under stream labels.

## 9. Parsing Fields with LogQL

Loki LogQL supports these parsers:

- `json` — JSON logs.
- `logfmt` — logfmt key=value.
- `pattern` — structured text patterns.
- `regexp` — regular expressions.
- `unpack` — unpacks data in the corresponding packed format.

Prefer specialized parsers when the log format allows; avoid complex regexes to parse standard JSON.

### 9.1. JSON Parser

Log line:

```json
{"level":"error","service":"checkout","status":504,"duration_ms":742,"message":"payment upstream timeout"}
```

Query:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
  | status=504
```

The parser extracts JSON properties for use in the pipeline. For nested JSON, the parser flattens keys and normalizes names; dotted keys may become underscore-separated names.

### 9.2. Logfmt Parser

Line:

```text
level=warn service=checkout route=/payment duration_ms=742 status=504
```

Query:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | level="warn"
  | status=504
```

### 9.3. Pattern Parser

When text logs follow a stable structure, `pattern` is often easier to write and more efficient than complex regexes:

```logql
{service_name="checkout"}
  | pattern "<_> <level> <_> duration_ms=<duration_ms> <_>"
  | level="error"
```

The pattern is illustrative; placeholders must match the actual log structure.

### 9.4. Regexp Parser and Parser Errors

Use regex when the format does not fit a specialized parser:

```logql
{service_name="checkout"}
  | regexp "level=(?P<level>\w+) status=(?P<status>\d+)"
  | level="error"
```

Regexes should use specific capture groups and avoid accidentally matching inside messages. When parsing fails, Loki can attach an `__error__` label instead of dropping the log line from results. Finding lines with parse errors:

```logql
{service_name="checkout"}
  | json
  | __error__!=""
```

To view successfully parsed lines, you can filter `__error__=""` where appropriate. Do not filter out parser errors in a debugging dashboard if the goal is to find schema-breaking logs.

### 9.5. Parser Key Collision

If an extracted field collides with an existing stream label name, Loki may append an `_extracted` suffix to distinguish it. If a key appears multiple times in parsed data, parser rules may keep only the first value. Inspect output fields instead of assuming a parser always overwrites the old label.

## 10. Displaying Fields as Columns: Choose by Question

A Logs panel should not turn every field into a column. Choose fields that help **compare multiple log records**.

| Field | Suggestion | Reason |
| --- | --- | --- |
| Timestamp | Usually yes | Establishes order and timing |
| Level | Yes if severity is used | Prioritizes reading |
| Service/environment | Yes if multi-service panel | Distinguishes scope |
| Status/route | Yes for HTTP logs | Compares errors/endpoints |
| Duration | Yes if numeric/units consistent | Spots latency |
| Trace ID | Depends on panel | Opens traces, though values are long |
| Full stack trace | No | Long and hard to scan |
| Request body/PII | Not by default | Sensitive data exposure risk |

Example operational table:

| Timestamp | Level | Service | Route | Status | Duration |
| --- | --- | --- | --- | ---: | ---: |
| 06:12:30.123 | error | checkout | /payment | 504 | 742 ms |
| 06:12:30.140 | warn | checkout | /cart | 429 | 18 ms |
| 06:12:31.005 | info | checkout | /health | 200 | 4 ms |

If trace IDs are long, keep them in Log Details/derived field links instead of consuming horizontal list width.

If building a separate Table panel, transformations can organize fields, rename, filter, or sort. However, preserve the right grain: **each row must be one log event** if you want to count events and drill down by trace ID. Do not Reduce/Group multiple logs into one row and attach a trace ID link as if it were the unique ID of the entire group.

## 11. Unique Labels: Showing Only Non-Common Labels

The **Unique labels** option toggles a labels column showing only labels that are **not shared in common** across the displayed log records.

For example, if all logs share `service_name=checkout`, `environment=prod`, and `cluster=cluster-a`, while each line has a different `pod`, Unique labels highlights the differing dimension such as pod instead of repeating service/environment on every row.

Unique labels does not replace Log Details. When all labels/fields are needed, open details. A differing label may only be pod ID, while `trace_id` sits in structured metadata or parsed fields.

## 12. Deduplication: Reducing Repeated Lines When Reading, Not Altering Source Data

Logs options include **Deduplication**:

| Mode | Rule per Grafana Docs | Risk |
| --- | --- | --- |
| **None** | Do not deduplicate | May display many identical lines |
| **Exact** | Matches full line, ignoring ISO datetimes | Occurrences at different times may be merged in display |
| **Numbers** | Ignores numeric differences such as IPs/latencies | May merge requests with different statuses/latencies |
| **Signature** | Strongest; groups consecutive lines with identical punctuation and whitespace | May mask content differences |

### 12.1. Exact

Use when many lines differ only by ISO timestamp and are otherwise identical. However, an error repeating 100 times can be a **significant frequency**; when deduplicated, readers may miss the full occurrence count.

### 12.2. Numbers

Example:

```text
upstream timeout after 120 ms
upstream timeout after 940 ms
upstream timeout after 1200 ms
```

Numbers dedup can treat lines differing only by numbers as similar. In latency investigations, those exact numbers are the evidence, so avoid it when numeric values are the focus.

### 12.3. Signature

Signature aggressively groups consecutive lines by punctuation/whitespace structure. It is helpful for scanning spammy patterns, but can erase necessary distinctions.

### 12.4. Deduplication Is Not Ingest Deduplication

Deduplication in Logs visualization only changes how **results are displayed**. It does not delete log records in Loki, fix the ingest pipeline, or ensure metrics/alerting queries also deduplicate.

When counting occurrences, use raw data/non-deduplicated queries or metrics calculated with clear semantics. Do not report the visible row count with dedup enabled as total errors.

## 13. Controls, Filter Level, and Download

**Show controls** displays controls to jump to the first/last log line and filter by level. **Display download control** shows the download logs control when Show controls is enabled.

### 13.1. Filter Level Differs from LogQL Filter

The panel's level filter filters the currently displayed results. It does not replace stream selectors/pipeline filters running in Loki.

For example, a query only asks Loki to return error logs after parsing:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
```

If the panel control also selects Error, inspect the query and UI control separately; do not assume the filter control rewrote the LogQL query.

### 13.2. Download Logs

Downloading logs is useful for analysis outside Grafana, yet exported files can contain PII, tokens, or customer data even if some columns are hidden. Before enabling download on shared dashboards, review source permissions and raw log content.

## 14. Line Limits: Max Data Points and Data Source Limits

The Logs panel does not necessarily render every record in a long time range. Grafana provides **Max data points** in Query options to cap rendered lines; if unset, the data source typically applies its own default limit. The Loki data source also has a configurable **Max lines**.

If a panel renders at most 1,000 lines, you cannot infer “there were exactly 1,000 errors in the interval” from the visible count. The query limit may have truncated the rest.

Infinite scrolling requests additional results while scrolling; backend/query range/limits can still stop the list even when the time range remains wide.

### 14.1. Narrow the Query Before Raising Limits

1. Select indexed labels for the right service/environment.
2. Narrow the time range.
3. Use line filters to reduce content inspected.
4. Parse fields when exact filtering is required.
5. Increase Max lines carefully only when truly necessary.

Do not set limits to hundreds of thousands of lines on auto-refreshing dashboards; browsers and Loki can experience heavy resource load.

## 15. LogQL Queries: Sensible Filtering Order

A LogQL log query typically consists of a stream selector, line filters, parsers, label filters, and other pipeline stages.

### 15.1. Stream Selector

```logql
{service_name="checkout", environment="prod"}
```

Use labels present in the Loki index. Avoid overly broad selectors like `{}` over large time ranges unless necessary.

### 15.2. Filter Content Before Parsing When Possible

```logql
{service_name="checkout", environment="prod"}
  |= "timeout"
  | json
  | level="error"
```

Line filter `|= "timeout"` eliminates lines lacking the keyword before JSON parsing, provided the question truly concerns timeouts. Common operators:

- `|=`: contains string.
- `!=`: does not contain string.
- `|~`: matches regex.
- `!~`: does not match regex.

Do not use a keyword filter if the error can be phrased in multiple ways and the filter would drop evidence.

### 15.3. Parse and Filter Fields

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
  | status >= 500
```

Use only when JSON has the corresponding fields/types. If a key has dots or the parser sanitizes keys, verify the actual field name in Log Details.

## 16. Unified Log Structure Across Services

If every service uses different field names, the Logs panel struggles to color-code and compare entries. An illustrative JSON schema:

```json
{
  "timestamp": "2026-12-08T06:12:30.123Z",
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "route": "/payment",
  "status": 504,
  "duration_ms": 742,
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

This schema keeps timestamp, level, service/environment, status/duration, message, and trace ID consistent. This is a **design pattern**, not a mandatory Grafana/Loki schema.

If `duration_ms` is milliseconds, do not compare directly against `duration_seconds`. If status is ingested as a string, numeric filters may not behave as expected. Normalize in the logger/collector and verify field types.

Do not arbitrarily turn high-cardinality `trace_id`, `request_id`, or `user_id` into indexed labels; prefer structured metadata/parsed fields per Loki architecture.

## 17. Linking from Log Fields to Tempo Traces

A log line with a trace ID can open the corresponding trace in Tempo. The primary mechanism is **Loki data source Derived fields**; the reverse direction from a Tempo span to Loki logs is configured via **Trace to logs** in the Tempo data source.

### 17.1. Derived Field in Loki

In Connections → Data sources → Loki → Additional settings → Derived fields, add:

- **Name:** `TraceID`.
- **Type:** Regex in log line or Label.
- **Regex:** a capture group containing the trace ID if Regex in log line is selected.
- **Internal link:** enabled and pointing to the Tempo data source.
- **Query:** `${__value.raw}` to pass the raw trace ID value.
- **Open in new tab:** depending on workflow.

### 17.2. Regex Must Match Actual Format

Example text log `trace_id=4bf92f...`:

```regex
trace_id=([0-9a-fA-F]{32})
```

This pattern matches a 32-hex-character W3C trace ID. If your system uses another format, adjust the regex. Use **Show example log message** to test the capture group.

If Type = Label is chosen, the regex matches the **label key name**, not the label value; for example `trace[_]?id` can match keys `trace_id` and `traceid`.

### 17.3. Configuring Bidirectional Correlation

To open Loki logs from a Tempo span, configure Trace to logs on the Tempo data source: target log datasource, time shifts, tags/custom query, and filter by trace ID/span ID as appropriate.

To open a Tempo trace from a log, configure Derived fields on the Loki data source. **Both sides must be configured** if bidirectional correlation is desired.

Derived fields only construct a link from the extracted value. The trace must already be ingested and still within Tempo retention. If the ID is invalid, the regex captures the wrong string, or the trace does not exist, the link can still open Tempo yet find no trace.

## 18. Organizing Panels by Log-Reading Goal

A dashboard should not cram every service and every level into one giant Logs panel.

| Panel | Purpose | Suggested Configuration |
| --- | --- | --- |
| Error logs | Inspect latest errors | Newest first, level visible, timestamps on |
| Warning logs | Spot warnings | Newest first, explicit service filter |
| Deployment events | Track changes | Dedicated events query |
| Request detail | Investigate a request | Columns service/status/duration, details open |
| Trace correlation | Open Tempo | Derived field on trace ID |

**On-call:** Newest first, timestamps enabled, controls for level filtering/top-bottom jumps, columns for key fields, and narrow query scope.

**Incident review:** confirmed absolute time range, Oldest first, dedup None if all occurrences matter, clear timestamps/trace IDs, and links to Tempo/incident records.

**Narrow screens:** use Small font size if helpful; enable wrap for long messages; pick only a few fields as columns; choose Inline/Sidebar based on width. Do not force every metadata field into horizontal columns.

## 19. Data Safety When Displaying and Downloading Logs

Logs can contain emails, access tokens, cookies, request bodies, user IDs, or customer data. Hiding fields from a panel does not guarantee the content is absent from query results or downloaded files.

- Redact secrets/PII at ingest or in the pipeline before reaching Loki.
- Do not arbitrarily use `trace_id`/`request_id` as indexed labels.
- Grant data source permissions by organization/tenant.
- Audit dashboard sharing and Logs/Explore permissions.
- Enable downloads only for appropriate user groups.
- Do not expose entire raw request bodies in columns.
- Review logs/screenshots/exports before sharing.

Field filtering does not replace authorization. If sensitive fields remain in raw results, they can surface in details, inspector, or exports depending on the data path. Handle this at the source and via access controls.

## 20. Lab Exercise A — Sorting Logs and Verifying Timestamps

**Goal:** use Order and timestamps to read logs in both directions.

1. Use a lab Loki instance with checkout logs, e.g. `{service_name="checkout", environment="staging"}`.
2. Create a Logs panel, enable Show timestamps, and choose Milliseconds if the source provides that precision.
3. Set Order = Newest first and record the first/last lines.
4. Switch to Oldest first and verify the same event IDs flip positions.
5. Enable infinite scrolling, scroll to the end, and observe which direction additional data loads.
6. Compare the panel timestamps with the original timestamps and timezone of the log producer.

**Pass criteria:** explain Newest/Oldest, infinite scrolling, and limitations when inferring causal order.

## 21. Lab Exercise B — Standardizing Log Levels and Colors

**Goal:** make log levels consistently recognized.

Test dataset:

```json
{"level":"error","message":"payment timeout"}
{"detected_level":"warn","message":"retry threshold near"}
{"lvl":"info","message":"checkout completed"}
{"severity_text":"ERROR","message":"upstream failed"}
{"message":"unknown custom event"}
```

1. Create a Logs panel, enable Display log level and Enable log details.
2. Record the detected level/color for each line.
3. Check why `severity_text` or custom values may appear as Unknown.
4. Standardize the logger/collector onto a `level` field with consistent values.
5. Re-test and verify the colors and raw fields.

**Pass criteria:** distinguish label recognition from content fallback, and do not infer severity solely from color.

## 22. Lab Exercise C — Displaying Fields as Columns

**Goal:** build a log list scannable by service/status/duration.

Query:

```logql
{service_name="checkout", environment="prod"}
  | json
  | status >= 400
```

1. Open log details and inspect indexed labels, parsed fields, and structured metadata if present.
2. Select fields such as service/status/route/duration to display.
3. Enable Enable columns for displayed fields if supported by your version.
4. Test wide and narrow panel widths; remove long/sensitive fields.
5. Run `| json | __error__!=""` to check for parse errors.

**Pass criteria:** explain which fields come from labels, metadata, or parsers, and why every field should not become a column.

## 23. Lab Exercise D — Deduplication and Occurrence Counts

**Goal:** observe how dedup changes the displayed list.

Dataset:

```text
2026-12-08T06:12:00Z timeout after 120 ms
2026-12-08T06:12:01Z timeout after 120 ms
2026-12-08T06:12:02Z timeout after 940 ms
2026-12-08T06:12:03Z connection refused
```

1. Test None, Exact, Numbers, and Signature.
2. Record line counts and remaining content.
3. Disable dedup and compare with the raw query.
4. When latency numbers matter, avoid Numbers; when counting occurrences, use a raw query or a dedicated metric.

**Pass criteria:** explain that dedup is a display option, not data deletion in Loki.

## 24. Lab Exercise E — Trace ID from Loki to Tempo

**Goal:** open the right trace from a log record.

Example log:

```text
level=error service_name=checkout trace_id=4bf92f3577b34da6a3ce929d0e0e4736 message="payment timeout"
```

1. In Loki datasource → Additional settings → Derived fields, add Name `TraceID`.
2. Type Regex in log line; regex `trace_id=([0-9a-fA-F]{32})` for a 32-hex sample.
3. Enable Internal link, pick the Tempo datasource; Query `${__value.raw}`.
4. Use Show example log message to test the capture group.
5. Configure Tempo Trace to logs for the reverse direction.
6. Click the log line, compare the raw ID, and verify the trace exists.

**Pass criteria:** understand that derived fields only create links rather than traces, and both datasources need configuration for bidirectional correlation.

## 25. Lab Exercise F — On-Call vs. Incident Review

**Goal:** choose two display configurations for two tasks.

| Criterion | On-Call | Incident Review |
| --- | --- | --- |
| Sort | Newest first | Oldest first |
| Goal | Latest events | Historical sequence |
| Dedup | None if frequency matters | None to verify occurrences |
| Timestamp | Shown | Shown, explicit timezone |
| Details | Open as needed | Used frequently |
| Links | Explore/Tempo | Incident/Tempo/runbook |

Create two lab configurations, pick appropriate time ranges, practice reading latest errors and reconstructing timelines, then document queries/filters so others can reproduce them.

## 26. Lab Exercise G — Limits, Infinite Scroll, and Performance

**Goal:** understand why not all logs in a time range are visible.

1. Use a short time range and record line count and load time.
2. Widen the time range while keeping the query.
3. Check Max data points in Query options.
4. Check Loki data source Max lines.
5. Enable infinite scrolling and observe subsequent requests.
6. Add stream selectors/line filters to narrow scope.
7. Compare query latency and browser readability.

Do not raise limits indefinitely. Document the maximum rows the panel renders and whether infinite scrolling is enabled.

## 27. Troubleshooting: Order, Colors, Fields, and Display

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Newest logs sit at the bottom | Order is Oldest first | Switch to Newest first if serving on-call |
| Message timestamp differs from panel order | Source timestamp field differs from body | Check entry/collector timestamp |
| Two logs share timestamp but order differs | Low resolution or multiple streams | Use trace/span/request ID |
| All logs show Unknown | Missing level label or unrecognized content | Check `level`/`detected_level`/`lvl`/`loglevel` |
| Error colored as Info | Incorrect field mapping/normalization | Check raw level and logger schema |
| Long JSON hard to read | Prettify off or wrapping | Enable Prettify JSON/Wrap lines |
| Plaintext formatted strangely | Prettify JSON is for JSON only | Disable for non-JSON |
| Fields do not appear as columns | Displayed fields not chosen or unsupported version | Open details, check Enable columns |
| Common labels missing | Unique labels shows only differing labels | Open log details |
| Trace ID has no link | Derived field regex mismatch/internal link off | Use Show example log message |
| Tempo opens with no trace | Trace not ingested/past retention/wrong ID | Compare raw ID and datasource |
| Trace to logs missing | One side unconfigured/tag mismatch | Check Tempo and Loki settings |
| Dedup Exact still shows many lines | Messages differ beyond ISO datetime | Check Exact semantics |
| Dedup Numbers merges latencies | Mode ignores numeric differences | Disable dedup when numbers are evidence |
| Signature erases distinctions | Signature is very aggressive | Use None or Exact |
| Low error count after dedup | Counting deduplicated rows | Use raw query/metric count |
| Scrolling loads no more lines | Infinite scrolling off or backend limit reached | Check query/data source limits |
| Logs panel is slow | Wide time range, broad selector, many lines/fields | Narrow labels/time/filters |
| Level filter does not alter query | Control filters displayed results | Inspect LogQL separately |
| JSON parser errors | Invalid lines/schema changed | Filter `__error__` and inspect raw logs |
| Field renamed after parse | Sanitization/collision | Inspect output, check `_extracted` |
| Download missing | Show controls off | Enable Show controls if policy permits |
| Download exposes sensitive data | Raw fields still exist | Redact at ingest, review permissions |
| Options lost after provisioning | JSON/source overwrites UI | Update configuration source and test reload |

## 28. Pre-Release Checklist for a Logs Panel

1. Does the query scope have the right service/environment?
2. Are time range and timezone clear?
3. Does Order match the intended task?
4. Are timestamps enabled when needed?
5. Does precision match the source?
6. Are levels detected accurately?
7. Have Unknown entries been checked against raw fields?
8. Is color not treated as a substitute for impact assessment?
9. Does Wrap lines suit the messages?
10. Is Prettify JSON used only for JSON?
11. Is highlighting not mistaken for a parser?
12. Do columns include only essential fields?
13. Does Inline/Sidebar fit the panel dimensions?
14. Is Unique labels properly understood?
15. Does dedup hide needed occurrences or numeric differences?
16. Does infinite scroll load in the expected direction?
17. Have Max data points and Max lines been checked?
18. Are LogQL selector/filter/parser in the right order?
19. Can parser errors still be surfaced?
20. Do labels avoid arbitrary high-cardinality `trace_id`/`request_id`?
21. Is structured metadata used appropriately?
22. Does the derived field regex have the right capture group?
23. Are Tempo and Loki configured bidirectionally if needed?
24. Do logs/exports avoid leaking secrets/PII?
25. Are RBAC/data source permissions correct?
26. Are query range/line limits appropriate for performance?
27. Does provisioning preserve options and datasource settings?
28. Have multiple levels/services, parse failures, and missing trace IDs been tested?

## 29. Self-Check Questions

**Question 1.** To place the newest logs at the top, what should you select?

*Answer:* **Order = Newest first**.

**Question 2.** Does Timestamp resolution Nanoseconds create new accuracy?

*Answer:* No; it only changes how the precision provided by the source is displayed.

**Question 3.** Which label names does Grafana prioritize when detecting log levels?

*Answer:* `level`, `detected_level`, `lvl`, `loglevel` in first-match order; if absent, it attempts content detection.

**Question 4.** Does Prettify JSON apply to plaintext stack traces?

*Answer:* No; it is meant for JSON logs.

**Question 5.** Are indexed labels and parsed fields the same?

*Answer:* No; indexed labels identify Loki streams, while parsed fields are extracted at query time.

**Question 6.** Why should `trace_id` not be used as an indexed stream label?

*Answer:* Very high cardinality can create too many streams; structured metadata/parsed fields are usually more suitable.

**Question 7.** What risk does Dedup Numbers pose during a latency investigation?

*Answer:* It ignores numeric differences and can merge lines with different latencies.

**Question 8.** Does infinite scrolling guarantee loading all logs?

*Answer:* No; it depends on query range, data source limits, and remaining queryable data.

**Question 9.** Why might a log have a trace ID yet fail to open a Tempo trace?

*Answer:* Derived field unconfigured/wrong regex, or the trace was not ingested, expired retention, or lacks permissions.

**Question 10.** Where must bidirectional Tempo ↔ Loki correlation be configured?

*Answer:* Tempo data source configures Trace to logs; Loki data source configures Derived fields so logs open traces.

**Question 11.** Does Unique labels display all labels?

*Answer:* No; it only shows labels not shared in common. Open log details to view everything.

**Question 12.** Why should you not use the visible row count after Dedup as the total error count?

*Answer:* Dedup only changes presentation; multiple records may be grouped in the list.

## 30. Official Documentation and Version Verification

Logs panel UI and options vary across Grafana releases. Cross-check against the version you operate:

- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/logs/): log format, level detection, timestamps, wrapping, JSON, columns, details, unique labels, deduplication, order, infinite scrolling.
- [Grafana — View logs](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/view-logs/): working with fields, log details, filters, and trace links.
- [Grafana — Configure Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/configure/): Max lines, Derived fields, regex/label match, internal links, and `${__value.raw}`.
- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): bidirectional configuration between Tempo and Loki.
- [Grafana Loki — Log queries](https://grafana.com/docs/loki/latest/query/log_queries/): stream selector, pipeline, JSON/logfmt/pattern/regexp/unpack parsers, and parser errors.
- [Grafana — Logs in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/logs-integration/): controls, sort direction, dedup, and level filtering.

Menu/option names may be unavailable in older versions or other visualizations/plugins. Schemas, services, and trace IDs in this lesson are training examples only.

## 31. Summary

To **display order, severity, and fields in the Logs panel**, three layers must be clear:

- **Order:** Newest first suits on-call triage; Oldest first helps reconstruct history. Timestamps, timezones, and clock skew still govern sequence meaning.
- **Severity:** Grafana detects from `level`, `detected_level`, `lvl`, `loglevel` before trying content detection. Unknown must be checked at the source; color does not prove impact severity.
- **Fields:** Labels, structured metadata, and parsed fields serve distinct roles. Promote key fields to columns, open log details for the rest, and use derived fields to open traces when IDs are valid.

Options such as **Wrap lines, Prettify JSON, Enable columns, Unique labels, Deduplication, Show controls, Infinite scrolling, and Max data points** change how results are read and browsed; they do not modify ingested content or replace queries. During investigations, verify raw logs, queries, time ranges, and source limits. When sharing dashboards, protect logs/exports against exposing sensitive information.

A good Logs panel lets an on-call engineer spot **fresh lines, severity, messages, and identifying fields right away**, then pivot from Loki to Tempo or cross-reference Prometheus without misreading timestamps, losing occurrences, or over-inferring from color.
