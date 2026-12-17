# Displaying an Error Summary Table While Keeping a Path to the Raw Logs

An operational dashboard displays thousands of error lines from Loki. On-call engineers need fast answers: **which service has the most errors, which error type is rising, and when did the errors start?** A summary table grouped by service and error code helps compare error volumes, yet once thousands of log lines are collapsed into a few rows, viewers can lose the **trail back to the original logs**. If the table only displays `error_code` and `count` with no link or drill-down, responders must manually open Explore and re-enter labels and the time range.

This lesson shows how to design an **error summary table with an investigation path**: from summary row → detailed log dashboard/query → raw log line → related trace or runbook when data is available. The goal is to guide an on-call responder from “which error is spiking?” to “which exact log line recorded this error?” while preserving service, environment, time range, and access permissions.

This lesson belongs to the **Logs Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents.

> **Principle:** A summary table is a **grouping of log lines**. One summary row represents multiple records, not a single log line. A link from a summary row should open the **raw log query within the same scope**; only link to a single specific log when an exact identifier/timestamp exists.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **raw log lines**, **parsed fields**, **Loki labels**, **error groups**, and **summary rows**.
2. Write LogQL filtering errors by service/environment and counting log lines by group using `count_over_time()` and `sum by (...)`.
3. Choose low-cardinality group-by dimensions, avoiding arbitrary grouping by `trace_id`, `request_id`, user ID, or message.
4. Build a **Table panel** from LogQL metric query results and format counts and column names cleanly.
5. Use transformations carefully to turn labels into columns, sort, and filter data.
6. Distinguish **error log line count** from **failed HTTP request count**, since one request may produce multiple log lines or none.
7. Preserve `service`, `environment`, `error_code`, time range, and necessary filters during drill-down.
8. Configure **Data links** from summary rows to a detail dashboard containing a Logs panel.
9. Link from a **raw log line** to context/Explore/traces when fields and permissions allow.
10. Understand why a summary row cannot point to one unique log unless an identifying key exists.
11. Verify URLs, variable interpolation, post-interpolation queries, and data via **Explore, Query inspector, Inspect → Data**.
12. Maintain security, retention, tenant scope, and traceability when sharing dashboards or provisioning.

## 2. Architecture: Summary → Raw Logs → Trace

An operable design has three layers:

```mermaid
flowchart TD
    A["Loki: raw log streams"] --> B["LogQL: parse + filter errors"]
    B --> C["count_over_time + sum by service/error_code"]
    C --> D["Grafana Table: error summary"]
    D -->|"Click service/error group"| E["Dashboard B: filtered Logs panel"]
    E -->|"Open in Explore / show context"| F["Raw log lines + surrounding context"]
    F -->|"trace_id exists and access allowed"| G["Tempo trace"]
    D --> H["Keep time range, environment, cluster"]
    H --> E
```

| Layer | Display | Question Answered |
|---|---|---|
| **A — Summary** | Service, error code, log count, last-seen if supported | Which errors occur most frequently? |
| **B — Detail** | Log lines filtered by group and time range | Which logs produced that number? |
| **C — Context** | Surrounding logs, request/trace ID, Tempo, runbook | Which request does this record belong to, and what was the context? |

Table A helps **prioritize investigation**. Dashboard B helps **reproduce the raw log set**. Explore/log context lets you read **actual content**. Tempo is an optional correlation branch depending on data, not a prerequisite for log lines to be valuable.

### 2.1. Why Not Use Only a Logs Panel for Everything?

A Logs panel excels at reading individual log lines, yet with thousands of lines it is hard to compare error groups and spot trends. A Table summary helps:

- Group by service/error code.
- Compare error line counts within a window.
- Surface top groups to prioritize.
- Attach row-specific links.
- Keep a compact table on overview dashboards.

However, a **Logs panel must still exist on the detail page** to view original logs; a Table summary never replaces raw log content.

### 2.2. Why Not Group by Message or ID?

Messages can embed paths, user IDs, request IDs, timestamps, or dynamic values. Grouping by full message usually creates very high cardinality, turning nearly every line into its own group. Use standardized fields such as:

- `service_name`
- `environment`
- `error_code`
- `error_type`
- `component`
- `http_status`

Choose only fields actually present in your log schema and needed for operations.

## 3. Understand the Log Structure Before Writing LogQL

An illustrative JSON log line:

```json
{
  "timestamp": "2026-12-08T10:12:34.120Z",
  "level": "ERROR",
  "service": "checkout",
  "environment": "production",
  "error_code": "PAYMENT_TIMEOUT",
  "message": "upstream payment request timed out",
  "request_id": "req-7f31",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Loki stores **log streams** by labels and log entries with timestamps/lines. Stream labels might be `service_name`, `environment`, `cluster`; JSON fields such as `error_code`, `request_id`, and `trace_id` may reside only inside the **log content** until the `json` parser extracts them.

### 3.1. Loki Labels Differ from JSON Fields

| Attribute | Example | Role |
|---|---|---|
| Stream label | `service_name="checkout"` | Selects streams in selector `{...}` |
| Stream label | `environment="production"` | Partitions data |
| Parsed JSON field | `error_code="PAYMENT_TIMEOUT"` | Filter/group after parser |
| Parsed JSON field | `trace_id="4bf..."` | Trace linking |
| Parsed JSON field | `request_id="req-7f31"` | Request identifier |
| Log line | Full JSON/text | Raw content needing inspection |

Never make `trace_id` or `request_id` an **indexed label** arbitrarily in Loki: high cardinality raises costs and degrades performance. Use structured metadata or fields in the log body per your ingestion architecture.

### 3.2. Consistent Field Naming

Applications may use `service`, `service_name`, `app`; `level`, `severity`, `log_level`; `error_code`, `code`, or `exception_type`. Before building dashboards, standardize the schema or add a normalization step. Do not assume `level="ERROR"` matches `level="error"` without checking actual data and parser behavior.

### 3.3. Raw Log Lines Must Retain Enough Context

A good summary does not need to display every field. Yet during drill-down, you still need:

- Timestamp.
- Stream labels (service, environment, cluster, namespace).
- Original log content or redacted version.
- Error code/type.
- Request ID/trace ID if present and authorized.
- Source/pod/container when useful.

If the pipeline stripped raw fields/lines, Grafana cannot reconstruct content no longer stored in Loki.

## 4. LogQL: Filtering Error Logs Before Aggregating

Example selector:

```logql
{environment="production", service_name=~"checkout|payment"}
```

The selector only matches stream labels. Then you can filter content and parse JSON:

```logql
{environment="production", service_name=~"checkout|payment"}
| json
| level="ERROR"
| __error__=""
```

Meaning:

1. Select production streams for checkout/payment services.
2. `| json` parses fields from the JSON log line.
3. `| level="ERROR"` keeps only logs with matching level.
4. `| __error__=""` keeps lines that had no parser error at that stage.

If the system logs `severity="error"` instead of `level="ERROR"`, adjust the query to match the real schema. Do not blindly reuse one sample parser/filter across all applications.

### 4.1. Filtering Error Code After Parsing

```logql
{environment="production", service_name="checkout"}
| json
| level="ERROR"
| error_code="PAYMENT_TIMEOUT"
| __error__=""
```

Here `error_code` is a **field extracted by the parser**. If it does not exist, the query may return nothing. Open raw logs in Explore to confirm the parser creates the field with the expected name and type.

### 4.2. LogQL Pipeline Filters Are Not Selector Labels

- `{service_name="checkout"}`: filters **stream labels**.
- `| json`: parses log content.
- `| level="ERROR"`: filters **parsed labels/fields** after the parser.
- `|= "timeout"`: searches for a string in the log line.
- `|~ "timeout|deadline"`: filters line content by regex.

Putting selective label selectors before pipeline stages bounds the data scanned. Avoid starting with overly broad selectors like `{}` in production.

### 4.3. Parser Errors Must Be Observed

If many lines are non-JSON or have inconsistent schemas, `| json` can attach `__error__`. Filtering `| __error__=""` excludes failed parses from JSON-based aggregations, yet it can also **mask a log-quality issue** unless a separate panel tracks parser failures.

Create a dedicated panel to watch parse errors as supported by your LogQL/version, and keep a raw Logs panel to inspect original lines. Never drop all parser errors and conclude the application has no errors.

## 5. Building an Error Summary Table with `count_over_time`

Suppose you want to count ERROR logs by service and error code across the **entire selected time range**.

```logql
sum by (service_name, error_code) (
  count_over_time(
    {environment="production", service_name=~"checkout|payment"}
    | json
    | level="ERROR"
    | __error__=""
    [$__range]
  )
)
```

**Critical configuration:** use query type **Metric** and **Instant** mode to return a single aggregated result for the current time range. Using Range mode with `[$__range]` evaluates a sliding window of length equal to the entire range at every step; the Table would no longer be a clean single total for the interval.

### 5.1. Parts of the Query

| Component | Meaning |
|---|---|
| Selector `{environment=..., service_name=...}` | Selects log streams |
| `| json` | Parses fields from the log line |
| `| level="ERROR"` | Keeps only ERROR lines |
| `| __error__=""` | Excludes parse-failed logs in this query |
| `count_over_time(...[$__range])` | Counts log entries across the dashboard window |
| `sum by (service_name, error_code)` | Sums groups by service and error code |

The result is **log lines** matching the filters—not automatically requests, users, or incidents.

### 5.2. Expected Output Example

| service_name | error_code | Value (log lines) |
|---|---|---:|
| checkout | PAYMENT_TIMEOUT | 184 |
| checkout | DB_POOL_EXHAUSTED | 36 |
| payment | GATEWAY_502 | 92 |
| payment | TOKEN_EXPIRED | 17 |

These numbers are synthetic. One request can emit multiple `PAYMENT_TIMEOUT` lines, or a request may log only once at the gateway. Do not rename the column to “Failed Requests” without a verified one-log-per-request contract.

### 5.3. Choosing the Aggregation Window

- `[$__range]`: total matching log lines across the dashboard time range; fits range summary tables.
- `[5m]`: counts in the trailing 5 minutes at each evaluation.
- `[1h]`: counts in a trailing 1 hour at each evaluation.

For a **trend** over time, use a Range query with a short window and appropriate step. For a **single total over the whole dashboard range**, use an Instant query with `[$__range]`.

### 5.4. Top Errors Table

You can sort by Value descending in the Grafana Table, or cap top groups using appropriate features/expressions. If using `topk`, verify whether it finds top groups **across all services combined** or per service. Example:

```logql
topk(
  10,
  sum by (service_name, error_code) (
    count_over_time(
      {environment="production"}
      | json
      | level="ERROR"
      | __error__=""
      [$__range]
    )
  )
)
```

This query illustrates the top 10 `(service_name, error_code)` groups across the selection; it does not guarantee top 10 per service. To get top 10 per service, a different grouping/query design is required, verified against your LogQL version.
### 5.5. Do Not Group by Message or ID

Do not group by full `message`, `trace_id`, or `request_id`. Messages/trace/request IDs typically have high cardinality, leaving only a few entries per group. Results waste resources and fail to form a useful summary table. Keep IDs in **raw log details** for drill-down rather than summary dimensions unless a very specific use case demands it.

## 6. Creating a Table Panel from a LogQL Metric Query

Once the query returns series carrying `service_name` and `error_code` labels plus count values, build a **Table visualization** displaying one row per group.

UI steps may vary by Grafana/Loki version:

1. Add a new panel and choose the Loki data source.
2. Select query type **Metric**.
3. Paste the LogQL aggregation from Section 5.
4. Choose **Instant** if the goal is one total across the dashboard time range.
5. Switch Visualization to **Table**.
6. Open **Inspect → Data** to inspect actual fields and labels.
7. If labels remain inside metadata/frames, apply the **Labels to fields** transformation as needed.
8. Use **Organize fields by name** to reorder/rename columns and hide unneeded ones.
9. Sort Value descending; only apply Limit/top-k when responders understand which set is being ranked.
10. Save and test changing service/time range.

### 6.1. Recommended Table Structure

| Column | Source | Display | Should You Group By It? |
|---|---|---|---|
| Service | Stream label | checkout | Yes |
| Environment | Stream label | production | Yes if multi-environment table |
| Error code | Parsed JSON field | PAYMENT_TIMEOUT | Yes |
| Log lines | `count_over_time` | 184 | Aggregated value |
| Last seen | Separate query/field if available | Timestamp | Not necessarily |
| Drill down | Data link | View raw logs | Not metric data |

Do not fabricate `Last seen` by attaching an arbitrary timestamp. When this column is needed, use a dedicated query/field returning the **actual last observed timestamp** and verify time semantics.

### 6.2. Labels to Fields

When a Loki metric query returns series labels, the **Labels to fields** transformation can convert labels into Table columns. Check:

- Which labels were converted into fields?
- Was the Value field renamed or duplicated?
- Are there duplicate field names across multiple queries?
- Do service/environment survive a Join?
- Was `error_code` parsed from log content or was it a stream label?

Skip extra transformations if the datasource already returns a data frame with clean columns. Every unnecessary step can reshape the frame that data links reference.

### 6.3. Organize Fields by Name

Use **Organize fields** to:

- Rename `Value` to `Log lines`.
- Move `service_name`, `environment`, and `error_code` to the front.
- Hide internal labels unnecessary for viewers.
- Keep fields required by data links.

Hiding a column in Table **does not always remove the field from the data frame**, whereas Filter/Organize transformations can drop fields downstream. After making changes, test links; never assume `__data.fields["service_name"]` still exists if a field was stripped.

### 6.4. When Is the Group By Transformation Needed?

If a query returns **raw rows** instead of a LogQL metric aggregation, the **Group by** transformation can group rows by service/error code and compute Count/other aggregations on suitable fields.

With Loki, however, prefer **aggregating in LogQL** whenever possible:
- Reduces log lines transferred and rendered.
- Leverages Loki's query/aggregation engine.
- Keeps the summary metric definition in one place.
- Avoids shipping thousands of raw lines to Grafana only to Group by in the browser.

If using Group by in Grafana, verify whether Count counts **rows**, **non-null values**, or a specific field per transformation semantics; never call it requests when the input is log lines.

### 6.5. Keep the Table Actionable for Investigation

Do not display bare counts alone. Responders need to know which scope the group belongs to and what the link will filter. Minimum columns should include:

- Service.
- Error code/type.
- Log line count.
- Environment or cluster if the dashboard covers multiple scopes.
- Link/drill-down.
- The active dashboard time range.

A table showing 184 errors without service/time/context may look tidy yet fails to aid investigation.

## 7. Two Types of “Path to the Raw Logs”

Define what the link must accomplish:

**Type A — Link from a summary row to the raw log group:** clicking `checkout / PAYMENT_TIMEOUT / 184` opens the detail dashboard with its Logs panel filtered to `checkout` + `PAYMENT_TIMEOUT` + the same time range. Viewers see the raw log lines in that group.

**Type B — Link from a specific log line to that exact record/context:** clicking a raw row carrying timestamp and request/trace ID opens context/Explore/trace for that identifier. Only this link targets **a single specific event** when the key is sufficiently unique.

```text
Summary row:
  checkout | PAYMENT_TIMEOUT | 184
      |
      v
Detail query:
  all checkout/PAYMENT_TIMEOUT log lines in the time range
      |
      v
Raw log line:
  10:12:34.120Z | request_id=req-7f31 | trace_id=4bf...
      |
      v
Trace context:
  trace 4bf... (if present, within retention, and authorized)
```

### 7.1. A Summary Group Cannot Point to a Single Unique Log

When there are 184 `PAYMENT_TIMEOUT` lines, no single “unique representative” log line exists unless you further specify:
- The first line in the range.
- The newest line.
- The highest-severity line.
- A deterministically sampled line.
- A specific request/trace ID.

Never attach an arbitrary `trace_id` from one row after a Join as the trace ID for the entire group. Group links should open the **filtered log set**, letting the user pick a specific raw line afterward.

### 7.2. Preserve Raw Log Lines in the Detail Layer

Dashboard B should include:
1. A Logs panel querying the original lines.
2. Newest-first or oldest-first order matching the investigation direction.
3. Context view to inspect surrounding lines when supported by plugin/version.
4. Parsed fields (`level`, `error_code`, `request_id`, `trace_id`).
5. Data links to traces/runbooks if available.
6. Not just an aggregated Table transformation that strips away log messages.

If only aggregated data frames remain, you cannot reconstruct individual `message`, timestamp, and raw labels.
## 8. Data Link from a Summary Row to the Log Detail Dashboard

Suppose Dashboard A has Table fields `service_name`, `environment`, and `error_code`. Dashboard B has illustrative UID `log-error-detail`, variables `service`, `environment`, `error_code`, and a Logs panel querying raw lines.

Sample URL for a **Table row data link**:

```text
/d/log-error-detail/error-detail?var-service=${__data.fields["service_name"]:percentencode}&var-environment=${__data.fields["environment"]:percentencode}&var-error_code=${__data.fields["error_code"]:percentencode}&from=${__from}&to=${__to}
```

UID, slug, and variable names must match the real dashboard. Use Grafana's URL editor suggestions to pick supported variables, then verify the actual URL after interpolation.

### 8.1. Common Link Variables

| Expression | Value |
|---|---|
| `${__data.fields["service_name"]}` | Service value on the clicked row, if the field remains in the data frame |
| `${__data.fields["environment"]}` | Environment of the row |
| `${__data.fields["error_code"]}` | Error code of the row |
| `${__from}` | Start of current time range, epoch milliseconds |
| `${__to}` | End of current time range, epoch milliseconds |
| `:percentencode` | URL-encodes the value for a query parameter |

### 8.2. Row Fields Differ from the Clicked Value

`__value.raw` is usually the raw value of the clicked cell. If clicking the `Log lines` column, this value may be `184`; it is neither service nor error code. For Table row links, reference other fields in the same row using `__data.fields["field_name"]` when supported by the visualization.

Verify after **all transformations**. If `Organize fields`/Filter fields removed `service_name`, the expression may resolve to empty or fail as intended. Test clicking two different rows and confirm the URL carries each row's service/error code.

### 8.3. Preserve the Summary Time Range

`from=${__from}&to=${__to}` passes Dashboard A's interval to B in epoch milliseconds. That ensures the detail query searches the exact window summarized. If also using **Include current time range**, avoid duplicate conflicting parameters and inspect the final URL.

Never replace an old incident time range with `now-1h`: that is a sliding window and opens a different interval every time. When inspecting around one log line, use a tight window anchored to the real timestamp or row-level data link.

### 8.4. Percent Encoding and Target Variable Names

`service_name` is a **field** in the Table, whereas `service` is a **variable** in Dashboard B. Their names do not have to match, yet the link must map them explicitly:

```text
field service_name -> query parameter var-service
field error_code   -> query parameter var-error_code
```

Use `:percentencode` on each single value so characters like spaces, `&`, or `#` do not break URL structure. URL encoding does not replace regex escaping when B interpolates values into LogQL.

Summary rows usually have one service and one error code, making single-value mapping appropriate. If multi-value is needed, use repeated query parameters/formatters compatible with the target variable; never join values with commas assuming Grafana splits them automatically.

## 9. Dashboard B: Querying Raw Logs by Summary Row

In Dashboard B, define variables:
- `service` — selects the service.
- `environment` — selects the environment.
- `error_code` — selects the error code, if permitted by the dashboard.

The raw Logs panel can use:

```logql
{environment="$environment", service_name=~"${service:regex}"}
| json
| level="ERROR"
| error_code=~"${error_code:regex}"
| __error__=""
```

Check:
1. Do the variables have the exact names and option values?
2. Are `service_name`/`environment` actual Loki stream labels?
3. Is `error_code` parsed from JSON?
4. Does multi-value use `=~` and an appropriate regex formatter?
5. Is a separate panel needed for log parse errors?
6. Should `cluster`, `namespace`, or `container` filters be added to avoid mixing scopes?

If service/error codes contain special characters, inspect query interpolation and regex escaping. URL encoding in the link only delivers the value to B; LogQL's parser/regex is a **separate escaping layer**.

### 9.1. The Raw Logs Panel Should Not Aggregate Further

In Dashboard B, the query must return **log stream entries** so the Logs visualization renders individual lines. Do not use `count_over_time()` on a panel meant to display `message` content. Use two separate queries/panels if both counts and raw logs are needed.

### 9.2. Ordering and Limits

- Pick newest/oldest order per investigation direction.
- Narrow the time range further when needed.
- Filter service/error_code first.
- Keep important labels visible.
- Avoid loading hundreds of thousands of lines at once.
- Use context around the selected line when needed and supported by the datasource.

Display limits keep the UI responsive, yet **truncated logs do not cease to exist**. State clearly when a panel displays a limited subset.
## 10. Keeping a Path to the Exact Log Line, Not Just the Group

Once inside the raw Logs panel, each row should provide timestamp, message, labels, and parsed fields. If `request_id`/`trace_id` is present, a data link can open a request detail page or Tempo.

### 10.1. Linking by Request ID

Suppose a raw log row has `request_id` and the target dashboard has variable `request_id`:

```text
/d/log-line-detail/request?var-service=${__data.fields["service_name"]:percentencode}&var-request_id=${__data.fields["request_id"]:percentencode}&from=${__from}&to=${__to}
```

The link targets a single request only if:
- `request_id` actually exists in the raw row.
- `request_id` is sufficiently unique within the tenant/time scope.
- The detail query uses matching labels/service/environment.
- The ID is preserved intact without truncation or type coercion.
- The clicking user has permission to view those logs.

If `request_id` does not exist or was stripped from the data frame, the link cannot deduce it from a summary count.

### 10.2. Linking by Timestamp and Error Code Does Not Guarantee One Log

A URL passing only service + error code + from/to opens **multiple log lines** in that group. To filter more narrowly, you need:
- A unique ID (`request_id`/`event_id`) if permitted.
- Or an exact timestamp + tight window + fingerprint/message criteria.
- Or clicking the specific raw log row directly in the Logs panel.

Timestamps can collide across multiple events; never treat a timestamp as a unique identifier.

### 10.3. Preserving `trace_id` to Pivot into Tempo

If the log line contains `trace_id`, keep it as a **string** and link to the trace view as supported by your Tempo/Grafana version. Do not put `trace_id` in the summary's group-by, as that creates one row per trace and defeats summarization.

Options:
- Use Data links from the raw log field.
- Use derived fields/correlations if supported by the datasource.
- Configure trace-to-logs/log-to-traces appropriately.
- Use Explore or a Tempo datasource query to open the specific trace.

Do not hand-craft long JSON Explore URLs unless you have verified URL structure/UID/version; prefer Grafana-generated URLs or the built-in data link editor.

### 10.4. Linking to Explore and Context

Logs visualization/Explore provides actions to open a log in **Explore** or inspect **context** around a selected line, depending on version and datasource. Context helps read preceding/following lines in the same stream.

- Use built-in actions when available to preserve query/time/labels accurately.
- Do not confuse context around one line with a full distributed request trace.
- Check that context stays within the same tenant and stream labels.
- If queries are line-limited, context cannot recover logs past retention.

## 11. Preserving Timestamps and Time Ranges During Drill-Down

The summary table counts logs over the dashboard time range. If the link fails to pass that range, users see mismatched counts and think the summary is wrong.

### 11.1. Dashboard Time vs. Log Line Timestamp

| Value | Meaning |
|---|---|
| Dashboard `from/to` | Interval used to build the summary |
| Log timestamp | Event timestamp reported by the source |
| Ingestion time | Time the log was ingested, potentially delayed |
| Browser local time | UI rendering of timestamp per timezone |
| Trace start | Start time of span/trace per telemetry |

Do not mix event time and ingest time. A log occurring at 10:12 UTC but arriving in Loki at 10:14 can appear late; querying by event time relies on the timestamp the pipeline actually indexes.

### 11.2. Absolute Ranges for Investigations and Postmortems

```text
from=1796700000000
to=1796701800000
```

These numbers illustrate epoch milliseconds. When building links, prefer built-in `__from`/`__to` from Dashboard A to preserve the exact range. For durable postmortems, absolute time ranges are far more reliable than `now-1h`.

### 11.3. Expanding the Window for Context

A 30-minute error summary can link to B with that exact 30-minute window. If the on-call engineer wants logs around one specific line, they can narrow the time picker or use built-in context.

Do not attempt arithmetic on timestamps inside data-link expressions if Grafana does not support those expressions. Use the time picker or supported URL/time variables.

### 11.4. Timezones

Epoch milliseconds represent an absolute instant. Timezones only control display formatting. If Dashboard A is in UTC and B is in local time, wall-clock displays differ while the underlying epoch matches. Document UTC/offsets in runbooks and incident reports to prevent confusion.

## 12. Correlation: Raw Logs to Metrics and Traces

A failure often leaves footprints across signals:
- Prometheus reveals error rate and traffic.
- Loki provides log line content.
- Tempo provides related traces/spans if collected.

The summary table does not need every signal embedded; it needs to preserve **keys sufficient to open the right context**.

### 12.1. Preserving Common Labels

| Concept | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | `service` or `service_name` | `service_name` | `resource.service.name` |
| Environment | `environment` | `environment` | matching resource attribute |
| Cluster | `cluster` | `cluster` | matching resource attribute |
| Trace | Optional exemplar/trace ID per instrumentation | `trace_id` in log field | trace ID |
| Request | Depends on metric labels; avoid high cardinality | `request_id` in log field | span attributes if present |

These names are examples. A contract mapping is required so service/env/cluster truly share semantics; renaming a field does not make mismatched values equivalent.

### 12.2. From Log Line to Tempo

When a log line has a trace ID:
1. Verify the ID is a valid string in the expected trace format.
2. Use the data link/derived field per Grafana's Tempo configuration.
3. Open the trace with the right Tempo datasource/tenant.
4. Check time range/retention and permissions.
5. If the trace is gone, retain the raw log line as evidence.

Do not place trace IDs in URLs if policy treats them as sensitive or user-identifiable.
### 12.3. From Summary to Metric Context

You can build Dashboard B with Prometheus panels matching the same service/error/time range to inspect:
- Request rate.
- Error rate/ratio with a valid denominator.
- Properly computed latency histograms/quantiles.
- Pod/instance health.

Metric panels provide **correlating evidence**, without proving a one-to-one match between every log line and every request or trace.
## 13. Transformations: Keeping Fields Needed by Links

Data links only work if the post-transformation data frame still contains every field referenced by the link.

A typical pipeline:

```text
Loki Metric query
  → Labels to fields
  → Organize fields
  → Sort by Log lines DESC
  → Table + row data link
```

### 13.1. Ordering and Consequences

| Transformation | Purpose | Risk to Drill-Down |
|---|---|---|
| Labels to fields | Converts labels to columns | Fields may change names/types |
| Organize fields | Reorders/renames/hides | Links reference old names |
| Filter fields by name | Keeps only chosen columns | Drops `service`/`error_code` |
| Join by field | Merges query frames | Multiplies rows or produces nulls |
| Group by | Aggregates raw rows | Loses log message/`request_id` |
| Reduce | Reduces series | Individual events disappear |
| Sort by | Sorts rows | Does not alter values, only row order |

### 13.2. Never Arbitrarily Join Summary with a Raw Log Row

An error group has 184 log lines; joining summary against a raw query returning many rows can duplicate summary rows or mismatch `error_code`/`trace_id`. If a `last_seen` field is needed, write an independent summary query sharing the exact `(service_name, error_code)` key and verify Join cardinality.

Never attach an arbitrary row's trace ID as the trace ID of the whole group.

### 13.3. Preserving Keys Across Transformations

Before configuring links, open **Inspect → Data** and record final field names. After any transformation change:
- Verify each field exists.
- Verify values sit on the right rows.
- Verify string/numeric types.
- Test links on at least two rows.
- Confirm hidden fields remain accessible in the visualization's data-link context; if not, retain them in the data frame and hide them via a verified safe method.

## 14. Security and Sensitive Data

Logs often contain free-form text and can carry secrets/PII. An error summary dashboard may be safer than raw logs, yet drill-down links still lead to sensitive records.

### 14.1. Keep Sensitive Content Out of Summaries

Avoid grouping or displaying by:
- Email, phone number, username.
- Authorization headers, cookies, tokens.
- Request/response bodies containing customer data.
- SQL containing sensitive literals.
- URL query strings containing credentials.
- Unnecessary session IDs or personal identifiers.

Show only standardized error codes/types and counts. Apply pipeline redaction at the source when needed; hiding fields in Grafana never replaces backend data protection.

### 14.2. Data Links Do Not Grant Permissions

A link to Dashboard B/Explore never bypasses Loki tenant authorization. Recipients still need read permissions on the data source, organization/tenant, and dashboard. If a link opens to No data/403, inspect permissions; never embed tokens in URLs “to make the link work”.

### 14.3. Avoid High-Cardinality Variables

Do not create dropdown variables holding millions of request IDs. To inspect a specific request, use a data link/context from a raw row and a time-bounded query. Consider privacy and audit trails before putting IDs into browser URLs/history.

### 14.4. Keep Internal Links Within Authorized Scope

Dashboard links/runbooks can expose internal hostnames or project names. Use relative URLs or approved destinations; never let untrusted log fields determine external hosts. Review permissions before sharing dashboards.

## 15. Performance: Aggregate First, Raw Logs Second

- Use selective stream selectors: service/environment/cluster.
- Position parsers and line filters sensibly.
- Query only the necessary time range rather than full retention unnecessarily.
- Group by low-cardinality labels/fields.
- Use `count_over_time` metric queries for summaries instead of shipping all log lines to Grafana.
- Load raw Logs panels only upon drill-down.
- Avoid excessive regexes and full JSON parsing when a single field suffices.
- Monitor query duration/bytes/series in Query inspector or Loki metrics per permissions.
- Use recording rules or suitable aggregation systems if summary dashboards are heavily used and costly, while documenting retention/freshness.

### 15.1. Limits Are Not Proof That Data Does Not Exist

If a Logs panel caps at 1,000 lines, it displays only a subset. Never conclude “there were exactly 1,000 errors” from a truncated raw panel. A `count_over_time` summary can report a higher number because it aggregates on the backend.

### 15.2. Choosing Windows and Steps

Whole-dashboard summaries should use Instant with `[$__range]`. Five-minute error trends should use Range with `[5m]` and a suitable step. Two panels can show different numbers because **one counts the entire range**, while the other reflects **sliding windows at each evaluation**.
## 16. Troubleshooting: Table Has Numbers, Yet Links Open Wrong Logs

| Symptom | Cause to Check | Remediation |
|---|---|---|
| Table lacks `service`/`error_code` columns | Labels not converted to fields or parser failed to extract | Inspect Data, fix parser/Labels to fields |
| Count is 0 despite raw errors | Wrong level/code filter or renamed parser field | Open Explore, inspect log schema |
| Summary table has huge row count | Grouped by message/request ID/trace ID | Pick low-cardinality dimensions |
| Link opens B with empty variables | Mismatched field name or target variable | Check final data frame and `var-*` mapping |
| All rows open the same service | Data link uses dashboard template variable instead of row field | Use `__data.fields[...]` in row context |
| Link passes only number 184 | Used `__value.raw` on the count column | Reference row `service`/`error_code` fields |
| Link opens wrong time range | Missing from/to or using relative range | Pass current absolute time range |
| B shows no raw logs | Detail LogQL uses wrong labels/parser | Run query standalone in Explore |
| Link returns many log lines | Summary row is a group, not one event | Keep group link; select specific raw row |
| Cannot open a single request | Missing `request_id` or non-unique ID | Add key/tighten time range |
| Trace link fails to open | Missing `trace_id`, wrong datasource/tenant, retention | Check log field and Tempo |
| Link empty after Organize fields | Transformation dropped field | Keep field and check Inspect Data |
| Link breaks on special characters | URL value unencoded | Use appropriate formatter, test ampersands/slashes |
| Summary count differs from raw log panel | Different time range, limit, filters, or query mode | Compare identical range, filters, count semantics |
| Top 10 table omits a service | Global top-k, not top 10 per service | Clarify scope or redesign |
| Dashboard is slow | Overbroad query, heavy parsers, high cardinality | Increase selectivity, shorten time range, aggregate |
| Viewer sees no logs | RBAC/tenant/data source permissions | Verify real permissions |
| Link leaks sensitive data | ID/message in URL or table | Redact, drop field, review sharing |

### 16.1. Link Debugging Sequence

1. Click a row and copy/inspect the actual URL.
2. Confirm the target UID/dashboard.
3. Confirm `var-service`, `var-environment`, and `var-error_code` carry values from the right row.
4. Confirm `from`/`to` are accurate.
5. Open B and inspect dropdown variables.
6. Run raw LogQL in Explore with identical variables.
7. Inspect returned log lines and labels.
8. If still empty, check tenant, retention, permissions, and ingestion delay.

### 16.2. Count Debugging Sequence

1. Run the stream label selector with no pipeline.
2. Add the `json` parser and inspect parsed fields.
3. Add the `level` filter.
4. Add the `error_code` filter.
5. Add `count_over_time`.
6. Add `sum by`.
7. Compare Instant/Range mode and time range.
8. Compare against the raw Logs panel with identical filters; remember the raw panel may be line-limited.

Do not rewrite the entire query at once, or you will not know which stage dropped data.

## 17. Acceptance Procedure: Proving the Path from Summary to Raw Log

A summary table is complete only when on-call engineers can **reproduce the counted log group** and open original records within their permissions.

### Step 1 — Verify the Summary Query

- Select explicit service/environment.
- Run Metric/Instant query with `[$__range]`.
- Verify counts by `service_name` and `error_code`.
- Check parser errors and cardinality.
- Record the time range.

### Step 2 — Inspect the Table Data Frame

Open Inspect → Data:
- Are `service`/`environment`/`error_code` present?
- Is Value a log line count or another metric?
- Are field names stable?
- Are there duplicate rows?
- Did transformations drop keys?

### Step 3 — Verify the Data Link

- Does the interpolated URL have the right UID?
- Do checkout row values differ from payment?
- Are special characters encoded?
- Are `from`/`to` preserved?
- Are tokens/PII absent from the URL?

### Step 4 — Verify the Detail Dashboard

- Are variables in B populated correctly?
- Does the raw Logs panel apply matching filters?
- Does the query return log lines rather than metric aggregations?
- May total log lines exceed display limits? Document clearly.
- Click a raw row to open context/Explore if supported.

### Step 5 — Verify Traces/Runbooks

- Is Trace ID real in the row and within retention?
- Are Tempo datasource/tenant right?
- Does Viewer have permissions?
- Does the runbook link match the environment?
- Do not treat a missing trace as a missing request.

### Step 6 — Save, Reload, and Provisioning

1. Save Dashboards A and B.
2. Reload A and click the link.
3. Test at least two error groups.
4. Test changing time range/service.
5. If dashboards are provisioned, update the source of truth and read back after deploy.
6. Test with a Viewer account, not just Editor/Admin.
7. Document limitations/NOT TESTED items.
## 18. Investigation Scenario: Sudden Spike in Payment Timeouts

### 18.1. Hypothetical Context

Dashboard A over the last 30 minutes shows:

| service_name | error_code | Log lines |
|---|---|---:|
| checkout | PAYMENT_TIMEOUT | 184 |
| checkout | DB_POOL_EXHAUSTED | 36 |
| payment | GATEWAY_502 | 92 |

The on-call engineer clicks `checkout / PAYMENT_TIMEOUT / 184`. Dashboard B opens, yet the Logs panel returns **zero lines**. This does not prove the summary is wrong; the link might have failed to pass variables, used a different time range, misconfigured the query parser, or logs may have expired retention.

### 18.2. How to Investigate

1. Copy the URL after clicking; check `var-service=checkout`, `var-error_code=PAYMENT_TIMEOUT`, environment, and from/to.
2. Compare B's time range against A; verify absolute epoch ms.
3. Open Explore Loki and run `{service_name="checkout", environment="production"}` over the same range.
4. Add `| json` and inspect actual parsed fields.
5. Check whether `level` is actually `ERROR` and `error_code` matches exact spelling/case.
6. Add filters one by one; identify which stage empties the result.
7. Check whether the summary uses `[$__range]` and the Logs panel shares identical filter semantics.
8. Inspect tenant, retention, ingestion delay, and permissions.
9. If raw logs return results while Dashboard B is empty, inspect variables, query mode, and dashboard datasource.
10. If raw logs are genuinely gone, document the retention limit; never fabricate log lines from a count.

### 18.3. Evidence-Based Conclusions

- If the summary query returns 184 while the detail query returns nothing, locate **the difference between the two queries**, time ranges, data sources, or retention.
- If both summary and raw logs return data, drill-down linking works.
- If raw logs expired retention, the summary may no longer be fully reproducible; review retention/policies or retain suitable event references.
- Never synthesize fake logs just to make a link “show results”.
## 19. Hands-On Lab: Building an Error Summary Table with a Path Back to Raw Logs

### Lab Prerequisites

You need Grafana, a Loki data source, and edit permissions for **two test dashboards**. Have test JSON logs with `service_name`, `environment` labels and `level`, `error_code`, `message` fields. You may use Loki test data or a compatible lab source.

Do not ship sensitive logs into the lab. If Loki or permissions are unavailable, mark the corresponding parts **NOT TESTED**.

### Part A — Verify the Raw Log Schema

1. Open Explore and select the Loki datasource.
2. Run a selector by `service_name` and `environment`.
3. Open a JSON log line.
4. Parse `json`; confirm `level`, `error_code`, `request_id`, and `trace_id` fields.
5. Note which fields are stream labels and which reside only in log content.
6. Check for any parse-error lines.
7. Determine which fields are permitted to display on dashboards.

### Part B — Create the Summary Query

1. Create Dashboard A and a Table panel.
2. Select Loki, query type **Metric**.
3. Use the pattern:
   ```logql
   sum by (service_name, error_code) (
     count_over_time(
       {environment="production", service_name=~"checkout|payment"}
       | json
       | level="ERROR"
       | __error__=""
       [$__range]
     )
   )
   ```
4. Select **Instant**.
5. Switch to Table.
6. Apply Labels to fields if needed; Inspect Data to verify labels/columns.
7. Rename Value to `Log lines`; sort descending.
8. Do not group by `request_id`/`trace_id`/`message`.
9. Record the time range and actual query.

### Part C — Create Dashboard B with a Raw Logs Panel

1. Create Dashboard B with a clear lab UID/slug.
2. Define variables `service`, `environment`, `error_code`.
3. Add a Logs panel query:
   ```logql
   {environment="$environment", service_name=~"${service:regex}"}
   | json
   | level="ERROR"
   | error_code=~"${error_code:regex}"
   | __error__=""
   ```
4. Verify the panel returns **log lines**, not metric aggregations.
5. Pick newest/oldest order as appropriate.
6. Cap time range and line count when needed.
7. Verify message, timestamp, and labels remain intact.

### Part D — Data Link from Summary Row

1. On Table A, create a **Data link**.
2. Point the URL to Dashboard B:
   ```text
   /d/log-error-detail/error-detail?var-service=${__data.fields["service_name"]:percentencode}&var-environment=${__data.fields["environment"]:percentencode}&var-error_code=${__data.fields["error_code"]:percentencode}&from=${__from}&to=${__to}
   ```
3. Substitute your lab dashboard UID/slug.
4. Use URL editor suggestions if built-in variable names differ in your version.
5. Click the `checkout/PAYMENT_TIMEOUT` row.
6. Verify B picks the right service, environment, error code, and time range.
7. Test the `payment/GATEWAY_502` row; URL and results must change per row.
8. If the URL is empty, check field names after transformations.

### Part E — Drill-Down to Raw Log and Trace

1. In B, pick a specific raw log line.
2. Confirm timestamp and original content.
3. If `request_id` exists, create a data link to a detail page filtering `request_id`.
4. If `trace_id` and Tempo permissions exist, create a link/derived field to the trace.
5. Verify the trace matches the right tenant and remains within retention.
6. Do not group `trace_id` in the summary.
7. Note clearly when a link opens a group of logs rather than a single log line.

### Part F — Edge Cases and Errors

1. Service name containing hyphens or special characters.
2. Error code absent from log schema.
3. JSON parse error log.
4. Zero log lines in the time range.
5. Summary count differs from raw panel line count due to limits.
6. A and B using different timezones.
7. Changing `service`/`environment` variables.
8. Viewer account lacking Loki permissions.
9. Missing `trace_id`/trace past retention.
10. Save/reload and verify URL links.

### Part G — Acceptance

1. Compare summary count with independent LogQL in Explore.
2. Compare detail query with identical service/error/time range.
3. Inspect the interpolated URL.
4. Verify two rows open two distinct groups.
5. Confirm raw log lines can be read.
6. Check security of fields/tags/URLs.
7. If provisioning is used, read back config after deploy.
8. Mark NOT TESTED steps.

### Acceptance Sheet

| Code | Pass Criterion |
|---|---|
| **AC-01** | Distinguishes raw log, parsed field, stream label, and summary row |
| **AC-02** | LogQL accurately filters service/environment/error level |
| **AC-03** | Counts log lines via `count_over_time` over the proper time range |
| **AC-04** | Summary query uses Instant when a single total over dashboard range is needed |
| **AC-05** | Never calls log line counts HTTP requests without a contract |
| **AC-06** | Picks low-cardinality group-by, keeping request/trace IDs in detail |
| **AC-07** | Table displays service, environment, `error_code`, and count |
| **AC-08** | Data link pulls exact values from the clicked row |
| **AC-09** | Link preserves `from`/`to` and opens Dashboard B properly |
| **AC-10** | Raw Logs panel queries log entries, not aggregations |
| **AC-11** | Distinguishes group drill-down from single-log drill-down |
| **AC-12** | Post-transformation field names satisfy data links |
| **AC-13** | Trace link matches trace ID/tenant when available |
| **AC-14** | Sensitive log fields do not leak in Table/URL |
| **AC-15** | Query inspector/Explore/Inspect Data verified |
| **AC-16** | Save/reload/provisioning and Viewer permissions tested |
## 20. Pre-Release Checklist

- [ ] Clearly defined which log group a summary row represents.
- [ ] Selector has appropriate service/environment/cluster/tenant.
- [ ] JSON/logfmt parser matches the real schema.
- [ ] Parser errors are not silently dropped without monitoring.
- [ ] Metric query counts log lines, not arbitrarily labeled as requests.
- [ ] `[$__range]` and Instant/Range mode are chosen accurately.
- [ ] Group-by uses low-cardinality labels/fields.
- [ ] No arbitrary group-by on message, `request_id`, or `trace_id`.
- [ ] Table shows service, error code, count, and needed context.
- [ ] Summary data link opens the **raw log group** with matching filters/time range.
- [ ] Only raw-row data links use unique IDs to target a specific log/request.
- [ ] URL variables map fields cleanly to target `var-*`.
- [ ] Values with special characters are URL-encoded.
- [ ] `from`/`to` preserve Dashboard A's exact interval.
- [ ] Dashboard B has compatible variables and Logs panel.
- [ ] Raw Logs panel preserves timestamp, message, and labels.
- [ ] Transformations do not strip fields needed by data links.
- [ ] Log line/`trace_id` stays string, not converted to numeric.
- [ ] Tempo links verified for permissions, tenant, and retention.
- [ ] Log counts are not treated as request counts without a contract.
- [ ] Raw panel limit is not mistaken for total records.
- [ ] No PII/secrets exposed in Table, URL, tags, or links.
- [ ] RBAC/Loki tenant authorization tested with a Viewer account.
- [ ] Query performance and time range are reasonable.
- [ ] Dashboard Save/reload and provisioning readback pass.

## 21. Self-Check Questions

1. Does a summary row showing 184 errors represent one log line or 184 log lines?
2. Why might `service_name` be a Loki label while `error_code` is a JSON field?
3. What role does the `json` parser play in LogQL?
4. Does `count_over_time` count log lines or HTTP requests?
5. Why should a summary query use Instant when totaling `[$__range]`?
6. How does a Range query with `[$__range]` differ from an Instant query?
7. Why should you not group by the full message?
8. Why should `trace_id`/`request_id` not be turned into indexed labels arbitrarily?
9. How does `Labels to fields` help a Table?
10. How can `Organize fields` affect data links?
11. Why should a summary row open a set of logs rather than one arbitrary raw log?
12. When can you link to a single unique log/request?
13. How does `__value.raw` differ from `__data.fields["service_name"]`?
14. Why must `from`/`to` be preserved?
15. How do URL encoding and regex escaping differ?
16. What causes a summary table count to differ from a raw panel line count?
17. Why do log lines not automatically equal request counts?
18. Why does failing to find a trace in Tempo not prove no request happened?
19. When should `trace_id` be used to open Tempo?
20. If a link opens the wrong service, which fields/variables should be checked?
21. If a link opens the right dashboard yet shows no logs, in what order should you debug?
22. Why can a summary count not reconstruct raw messages once original logs expire retention?
23. What issue can dropping parse errors hide?
24. Why keep PII/request bodies out of summary tables?
25. Do data links bypass Loki tenant authorization?
26. Does a query limit in a Logs panel mean further logs do not exist?
27. Why aggregate at Loki instead of sending all raw lines to Grafana?
28. How can a post-Join data frame produce duplicate counts?
29. What must be verified after Save/reload/provisioning?
30. What evidence proves the summary → detail → raw log path works properly?

## Takeaways

**An error summary table helps identify groups worth investigating; Logs panels and Explore preserve the trail to each raw log line.** LogQL `count_over_time` counts **log entries** in a window, without automatically counting requests or incidents. Choose low-cardinality group-by dimensions like service and error code; keep request IDs and trace IDs in raw details instead of making them summary dimensions.

A link from a summary row should pass the exact **service, environment, error code, and time range** to the detail dashboard. It normally opens **the matching group of log lines**, not a single log. Reaching a specific record requires a raw row with its timestamp and suitable key. After transformations, verify field names and row values; after interpolation, inspect the actual URL.

A reliable workflow is **parse/filter → aggregate in Loki → Table → row data link → raw Logs panel → Explore/context → trace when available**. Maintain access controls, retention, redaction, and tenant scope throughout. On-call responders must always see **which number was aggregated, from which logs, over which interval, and reopen the raw evidence**.

## References

- [Grafana Docs — Logs visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/logs/): Logs panel, displaying log lines, and investigation actions.
- [Grafana Docs — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): data link variables, field/row values, and URLs.
- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Labels to fields, Organize fields, Group by, Reduce, and transformation ordering.
- [Grafana Loki Docs — LogQL](https://grafana.com/docs/loki/latest/query/): stream selectors, parsers, line filters, and pipeline stages.
- [Grafana Loki Docs — Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/): `count_over_time`, `rate`, and range aggregations.
- [Grafana Loki Docs — Labels and cardinality](https://grafana.com/docs/loki/latest/get-started/labels/cardinality/): cardinality, label selection, and performance.
- [Grafana Docs — Explore logs](https://grafana.com/docs/grafana/latest/explore/logs-integration/): investigating logs in Explore and integrations.
- [Grafana Docs — Loki derived fields](https://grafana.com/docs/grafana/latest/datasources/loki/configure/): derived fields and linking traces from log fields.
