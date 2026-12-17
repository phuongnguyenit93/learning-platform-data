# Displaying Links, Statuses, and Long Data in Table Cells

## 1. Why Does an Observability Table Need More Than Plain Numbers?

A Grafana **Table panel** is often where on-call engineers look for concrete answers: which service is failing, which request timed out, which record stands out, and whether they can open related logs or traces directly from a row.

A table showing only raw text strings forces readers to do too much manual work: remembering that `500` means a server error, manually copying a `trace_id` into Tempo, or scrolling horizontally repeatedly to read a long record. Grafana lets you **configure per-field presentation**, including status mappings, colors, data links, and cell types tailored for long text.

Good display configuration must preserve semantics: **red coloring does not fix bad data**, links do not automatically establish relationships across data sources, and truncating text on screen does not mean the underlying content was stored completely or safely.

This lesson belongs to the **Tables and Lists** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module covers designing dashboards that query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources, combining **Explore**, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

By the end of this lesson, learners can:

1. Design tables containing **entity, status, measurement, link, and long-message** columns.
2. Choose cell display modes (*cell type*) such as text, colored text/background, data links, or JSON view when supported by the visualization.
3. Configure **Value mappings**, **Thresholds**, and **Field overrides** so statuses carry clear meaning.
4. Create data links from a row/field to a detail dashboard or Explore, preserving **service, environment, trace ID, and time range**.
5. Display long log messages, JSON, or stack traces without sacrificing table readability.
6. Troubleshoot common issues: links pointing to the wrong entity, missing fields, No data, sensitive data exposure, row limits, and unsaved configurations.

> **Design rule:** Every cell should tell the user **what the data is**, **what it means**, and **what to do next**; formatting must never blur the boundary between observed data and operational hypotheses.

## 2. Data Model for a Checkout Investigation Table

Suppose the operations team has the following event results:

| time | service | route | status_code | duration_ms | trace_id | message |
| --- | --- | --- | ---: | ---: | --- | --- |
| 14:05:42 | checkout | POST /checkout | 504 | 1520 | 4bf92f…4736 | payment upstream timeout after retries |
| 14:05:50 | checkout | GET /cart | 200 | 80 | 90f12c…ab10 | request completed |
| 14:06:12 | payment | POST /authorize | 503 | 1030 | 4bf92f…4736 | payment provider unavailable |

This is **illustrative data**, not real query results in Grafana. `time` must be a timestamp, `status_code` and `duration_ms` are numbers, and `service`, `route`, `trace_id`, and `message` are strings. In real telemetry, `trace_id` may be absent or constrained by logging/tracing policies.

### 2.1. Assign One Responsibility to Each Column

| Column | Purpose | Display considerations |
| --- | --- | --- |
| **time** | Place the record in the incident timeline | Format time with explicit timezone; allow sorting |
| **service** | Identify the involved service | Text, data link to service dashboard |
| **route** | Narrow down the failing API | Normalized text; filterable or drilldown-enabled |
| **status_code** | Distinguish success vs. error responses | Color/label by HTTP class without losing raw value |
| **duration_ms** | Show duration of a request | Unit milliseconds; thresholds when valid targets exist |
| **trace_id** | Correlate log with a specific trace | Data link to Tempo; avoid exposing unnecessary IDs |
| **message** | Preserve textual cause/evidence | Sensible wrap/truncate, open full content when needed |

Avoid turning every column into a link or coloring every cell. Viewers need to spot **time, entity, status, and next action** without decoding a screen crowded with colors.

### 2.2. Different Data Sources Produce Different Tables

- **Prometheus** typically returns numeric metrics over time with labels. When bringing them to Table, learners may need **Instant queries** or transformations to convert labels into columns.
- **Loki** returns log streams containing timestamps, message bodies, and labels. Parsers/transformations can extract JSON fields into columns depending on query type and plugin version.
- **Tempo** stores traces/spans; a trace search results table and a **trace waterfall** do not necessarily share the structure of a log table. Linking from `trace_id` to Tempo requires appropriate correlation setup.
- **Compatible SQL/JSON sources** can return record-shaped data with native columns; you must still verify data types and permissions.

The lab uses an illustrative table first, then shows how to apply these patterns when real data comes from Prometheus, Loki, or Tempo.

## 3. From Data Frame to Cell Display

Grafana receives query results as **data frames**. A frame contains **fields** with names, data types, and value arrays. Table renders selected fields as columns; **transformations** can filter, rename, reorder, convert labels to fields, or combine multiple frames before rendering.

```mermaid
flowchart LR
  S["Data source<br/>Prometheus / Loki / Tempo"] --> Q["Query<br/>Source + time range + filter"]
  Q --> F["Data frame<br/>Time · Service · Status · Message · Trace ID"]
  F --> T["Transformations<br/>Organize / Labels to fields / Join"]
  T --> O["Field overrides<br/>Cell type · Unit · Mapping · Link"]
  O --> P["Table panel<br/>Read, filter, sort, drilldown"]
```

**Field configuration** controls how cells render; it **cannot add a field that the query did not return**. If data lacks `trace_id`, adding a data link with a trace ID placeholder will not generate a valid trace ID. If a Prometheus query used `sum` and dropped `instance`, transformations cannot recover the original instance value.

### 3.1. Common Cell Types You May Encounter

Exact names and available **Cell types** vary by Grafana version and visualization plugin. Common options include:

| Cell type / presentation | Purpose | Columns to use with |
| --- | --- | --- |
| **Auto / default** | Render by field type using general formatting | time, service, route |
| **Colored text** | Color cell text via value mapping/threshold | status_code, status |
| **Colored background** | Color cell background to highlight values | severity, error_ratio |
| **Data links** | Render one or more configured links | trace_id, service |
| **JSON view** (when available) | View structured JSON instead of a flat string | attributes, payload |
| **Markdown + HTML** (when available) | Render supported formatted content | source-controlled messages |
| **Pill** (when available) | Render status labels as compact chips | status, severity |
| **Gauge / Sparkline** (when available) | Show compact quantitative cues inside a cell | latency, error trend |

Some cell types only work when the field has the right data type—for example, Gauge needs numeric measures; JSON view needs parseable JSON content. Do not enable Markdown/HTML just to "beautify" untrusted logs; understand content sanitization and security policies of your running Grafana/data source setup.

### 3.2. A Table Panel Differs from a Static HTML Table

A Grafana Table is also governed by the **time picker, variables, query permissions, pre-filtered data, and field configurations**. Highlighting statuses or adding links lives purely in the presentation layer. Exporting data or re-running the query in Explore may look different in **formatting**, even when the underlying data matches.

## 4. Build a Readable Table Foundation Before Adding Links

A triage table should be organized so readers scan left to right in the order **“when → which entity → what status → what evidence → where to go next”**.

### 4.1. Pick the Right Fields and Order

In the Table editor, use **Organize fields**, **Filter fields by name**, or column options supported by the visualization:

1. Keep `time`, `service`, `route`, `status_code`, `duration_ms`, `trace_id`, and `message`.
2. Put `time` and `service` on the left so context is not lost during horizontal scrolling.
3. Set clear display names such as **Time**, **Service**, **HTTP**, **Latency (ms)**, **Trace**, **Message**.
4. Hide technical fields that do not help on-call decisions; **do not delete fields still referenced by data links or transformations**.
5. Re-test with records that have missing values, long service names, and multi-line messages.

If multiple query results exist, select the right frame or combine them via transformations before renaming columns. Some transformations only work on appropriately shaped datasets; do not assume they automatically merge arbitrary queries into one table.

### 4.2. Width, Height, and Information Density

Depending on version, Table provides settings such as **Column width / Min width**, alignment, **Cell height**, displayed row limits, pagination, or wrap text. Start with:

- **time, status_code, duration_ms:** narrow columns since values are structured and predictable in width.
- **service, route:** medium columns, wide enough to distinguish entities.
- **trace_id:** medium or narrow column with a link; viewers rarely need every hex character visible in the main table.
- **message:** wider column with a way to view full text when needed.
- **Row count:** display only enough for the task; avoid dumping tens of thousands of log records into an unfiltered table panel.

**Table pagination or UI Limit** may affect only rendered rows, whereas a **query LIMIT** or source filter changes the dataset actually loaded. Do not confuse the two mechanisms.

### 4.3. Sorting and Filtering: Source or UI?

Clicking headers to sort or using interactive filters helps analyze the table, but only operates on **the dataset already received by the panel**. If a source query returns only the latest 200 records, sorting ascending in the panel **cannot find older unqueried records**.

With heavy logs, narrow down first via **Loki selectors, time range, and content filters**, then sort in the table. With metrics, decide upfront whether to group by service, route, or instance.

## 5. Displaying Statuses: Data, Mappings, and Colors

Statuses commonly appear as numeric codes (`0`, `1`, `200`, `503`), strings (`healthy`, `degraded`, `down`), or quantitative values compared against thresholds. Each requires a different display approach.

### 5.1. Use Value Mappings for Discrete Codes or Strings

Suppose the source has a string field `status`:

| Source value | Desired display label | Illustrative color |
| --- | --- | --- |
| `healthy` | Healthy | Green |
| `degraded` | Degraded | Yellow/orange |
| `down` | Outage | Red |
| `unknown` or missing | Unknown | Neutral |

In the Table editor, select the field, configure **Value mappings** for each value (or Range/Regex/Special mappings where supported by your version), and pick **Colored text**, **Colored background**, or equivalent.

**Value mappings change only presentation; they never alter source values.** Mapping `down` to "Outage" does not turn a log line into a health measurement. Display labels must match the field's definition and be documented in the panel.

### 5.2. HTTP Status Codes Are Not Service "Health"

A request returning **200** means that single request got an HTTP success response; it does not mean the entire service is healthy. A request returning **504** may signal an upstream timeout without proving all requests to the service are failing.

Consider this presentation approach:

| HTTP code | Suggested group | Interpretation warning |
| --- | --- | --- |
| 2xx | HTTP success | Does not prove every user journey step succeeded |
| 3xx | Redirect | May be normal business flow |
| 4xx | Client / request error | Some 4xx responses are expected, not automatically server incidents |
| 5xx | Server / proxy error | Investigate scope of impact, volume, and cause |
| null / missing | Unknown | Never map to "OK" |

To apply distinct colors per **code group** on a numeric field, use **Range mappings** where supported or create a controlled classification field in the query/transformation. Avoid setting a single numeric threshold `>=400` that treats all 4xx and 5xx identically.

### 5.3. Thresholds for Continuous Measurements

For `duration_ms`, a 1,520 ms row can be highlighted when crossing agreed thresholds. For example:

- **Below 500 ms:** normal per lab criteria.
- **500 ms to under 1,000 ms:** requires attention.
- **From 1,000 ms:** potentially severely slow for the corresponding API.

These breakpoints are **examples only**, not default targets for every service. Use **Thresholds** in absolute mode on the same scale as the field, and pick **Colored text/background** for quick scanning. If the query returns `duration_seconds` instead of milliseconds, equivalent thresholds must be `0.5` and `1.0`, not 500 and 1,000.

**Difference:** Value mappings target **discrete values or categorical ranges**; Thresholds are typically suited to coloring **severity levels of a continuous measurement**. Both can coexist, though you should test actual rendering when rules might conflict.

### 5.4. Prometheus `up` Is Not Application Status

PromQL example:

```promql
up{job="checkout"}
```

Normally `up=1` means **Prometheus scraped the target successfully**, while `up=0` means the scrape failed at the evaluation timestamp. Mapping to "Scrape OK" / "Scrape failed" is far more accurate than "App Healthy" / "App Down". An application can return 500s while Prometheus scrapes cleanly; conversely, scraping can fail due to network/permission issues while the app still serves traffic normally.

When displaying target status in a Table, keep `instance` or `job` labels and give the field a clear name. Never jump from a single metric directly to root cause.

## 6. Data Links: Turning Cells into Drilldown Entry Points

**Data links** let users click from a field/value to another dashboard, URL, or Explore screen depending on Grafana and plugin support. This turns a table from merely "reporting a problem" into guiding responders straight to detailed evidence.

```mermaid
flowchart LR
    A["Checkout table<br/>Service / Status / Trace ID"] -->|"Click service"| B["Service dashboard<br/>Metrics by service"]
    A -->|"Click event"| C["Loki Explore<br/>Logs at exact time"]
    C -->|"trace_id"| D["Tempo Explore<br/>Trace waterfall"]
    A -->|"Click trace_id"| D
```

### 6.1. Types of Links to Include

| Source field | Target | Context to carry |
| --- | --- | --- |
| `service` | Service detail dashboard | Service, environment, time range |
| `route` | API dashboard/Explore | Service + normalized route + time |
| `time` or log row | Loki Explore | Data source, selector, time around the event |
| `trace_id` | Tempo trace | Exact Trace ID, target data source |
| `duration_ms` | Latency dashboard | Service, route, corresponding time range |

A useful link must ensure **the target context matches the selected row**. Clicking `checkout` on a `prod` row and landing on a `staging` dashboard produces a valid URL that investigates the wrong environment.

### 6.2. Referencing Fields Using Grafana Variables

In Data links configuration, Grafana supports contextual field/value variables. Common syntax includes:

- `${__value.raw}`: raw value of the clicked cell/field.
- `${__value.text}`: formatted display string, which may differ from the raw value.
- `${__field.name}`: field name.
- `${__data.fields["service"]}`: reads the `service` field in the same dataset/row when structure and version support it.
- `${__from}` and `${__to}`: current dashboard time bounds, usually in epoch milliseconds.
- `${__url_time_range}`: time range query parameter snippet, when available.

Example **illustrative** URL to a dashboard with UID `checkout-detail`:

```text
https://grafana.example/d/checkout-detail?var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
```

**This URL will not work as-is in every system.** Replace domain, UID, variable names, and link syntax with your actual configuration. In the UI, prefer **internal dashboard links** or built-in target pickers over manually assembling URLs, especially when service names contain spaces, special characters, or multiple values.

### 6.3. Cell Value vs. Same-Row Field Value

When a user clicks the `trace_id` cell:

- `${__value.raw}` normally represents **the trace ID of the clicked cell**.
- `${__data.fields["service"]}` targets **the service value on that same row** when Grafana has row context and that field exists.

This lets links combine multiple columns without cramming service/environment into the trace ID string. However, reference expressions **may fail to resolve** if data spans multiple frames, fields were renamed, or transformations dropped a field. Always test the **actual generated URL** across at least two different rows.

### 6.4. Display Labels Should Not Alter Link Data

Suppose `status_code` maps `503` to "Service Unavailable". If a link needs the real HTTP code, using **raw value** is safer than using the display string. Conversely, link display text can simply read "Open details".

In some versions, the **Data links** cell type renders one or more links directly inside the cell; in others, links appear in a click menu. Choose an option suited to your version, and do not assume users will notice clickable cells without a clear visual cue.

## 7. Linking to Tempo by Trace ID

`trace_id` is a valuable correlation key when applications propagate trace context across services. A checkout timeout log might look like:

```json
{
  "timestamp": "2026-12-08T07:05:42.100Z",
  "service": "checkout",
  "environment": "prod",
  "level": "error",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "payment upstream timeout"
}
```

This is an **illustrative log**, not proof an actual system failed.

### 7.1. Requirements for the Link to Work

1. The application or log pipeline actually records a properly formatted `trace_id`.
2. In data sent to Table, `trace_id` remains an accessible field for the link—not a pre-truncated string like `4bf92f…4736` that lost part of the ID.
3. Grafana has a Tempo data source and a trace-opening mechanism (data link, correlation/derived field, or built-in version feature).
4. Viewers have permissions to query Tempo; the trace has not exceeded retention and was not dropped by tracing pipelines.
5. Upon opening, **the target trace ID matches the raw ID exactly**, and trace/log timestamps align sensibly.

**Good design pattern:** display compact text like "View trace" or a shortened ID preview while **keeping the full trace ID from source data inside the link**. Display shortening must never destroy the identifier needed for investigation.

### 7.2. When a Trace Is Not Found

If clicking the link returns "trace not found", check:

- Wrong Tempo data source or tenant.
- Wrong, truncated, or improperly URL-encoded ID.
- Trace was never emitted or was dropped by sampling.
- Trace expired past retention.
- Viewer lacks permissions or there is a network issue reaching the backend.

You cannot conclude "that request never happened" solely from a trace-not-found message. Log lines may remain in Loki longer than traces stay in Tempo.

## 8. Preserving Time When Drilling from Table to Explore

Links from an **event row** should care about **that event's timestamp**, not just the dashboard time picker.

For instance, the dashboard is set to `Last 6h`, yet your chosen log row occurred at 14:05. Opening Loki with `Last 6h` still finds the log, but the window is overly broad. Opening a tight range **around 14:05** (e.g., 5 minutes before and after) is often better when your link setup or workflow supports it, especially when examining past incidents.

### 8.1. Three Time Ranges to Distinguish

| Time scope | Example | Purpose |
| --- | --- | --- |
| **Dashboard time range** | 08:00–14:00 | Overall dashboard context |
| **Effective panel time range** | A panel with Time shift to last week | Actual bounds queried by the source panel |
| **Event timestamp** | 14:05:42.100 from log | Pinpoints a specific event, ideal for surrounding traces/logs |

If a panel uses **Relative time** or **Time shift**, `${__from}`/`${__to}` may carry the dashboard range rather than the shifted frame. Verify **the bounds on the destination page**. For event-timestamp links, compute valid From/To in the format expected by the target rather than doing ad-hoc math on unparsed time strings.

### 8.2. Verify Links Across Two Rows

Pick two records with different services or timestamps:

- Row 1: `checkout`, 14:05, trace A.
- Row 2: `payment`, 14:06, trace B.

Click the link from each row and verify the target updates **service, time range, or trace ID accordingly**. If both links open the exact same trace or service, you likely hardcoded a value or referenced the wrong field.

## 9. Displaying Long Content: Messages, JSON, and Stack Traces

Long cell messages are normal in observability: exceptions, permitted HTTP headers/bodies, upstream errors, or span attributes. The table must support **scanning the gist quickly** while still allowing **full content inspection** when needed.

### 9.1. Wrap, Truncate, and Full Inspection

Options depend on Grafana version:

| Presentation | When useful | Trade-offs |
| --- | --- | --- |
| **Truncate text in cell** | Keep rows compact for rapid scanning | May hide crucial text at the end of a string |
| **Wrap text** | Moderate messages needing multi-line reading | Tall rows, fewer records fit on screen |
| **Adjust column width / cell height** | Prioritize key text fields | May require horizontal or vertical scrolling |
| **Inspect / view full value** (if available) | Very long text needing exact copy | Requires an extra click/action |
| **JSON view** (if available) | Structured object/array payloads | Useful only when content is valid JSON |
| **Link to Explore / raw log** | Verify message alongside timestamps/labels | Must preserve context and permissions |

**Never use a truncated string to look up a trace ID, request ID, or checksum.** Truncation is purely visual; links and matching must use raw values.

### 9.2. Example Long Multi-Line Message

```text
payment upstream timeout after 3 retries
endpoint: POST /authorize
provider: gateway-x
timeout_ms: 1500
retry_budget_exhausted: true
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
```

If rendered in a single-line-height cell, trailing fields like `retry_budget_exhausted` or `trace_id` may be clipped. Options:

1. Keep **Message** as a short summary and extract `trace_id` into its own column.
2. Enable **Wrap text** if screen/version supports it and line counts are modest.
3. Provide **full-content inspection** via inspector or opening the source log in Explore.
4. For JSON logs, consider JSON view or parsing key fields into columns.
5. If records are routinely huge, use **Logs visualization** rather than forcing Table to render every byte.

### 9.3. JSON View and Data Types

Example payload:

```json
{
  "error": "PAYMENT_TIMEOUT",
  "attempt": 3,
  "duration_ms": 1520,
  "provider": {
    "name": "gateway-x",
    "region": "ap-southeast-1"
  }
}
```

A JSON view lets readers expand `provider` and read `duration_ms` structurally. However:

- A field holding **invalid JSON text** will not render as a structured object just by selecting JSON view.
- If a parser extracts `duration_ms` as string `"1520"`, verify its type before attaching numeric thresholds.
- JSON can hold sensitive data. Collect and display only fields that are truly necessary.
- When querying JSON in Loki, LogQL field parsing does not automatically turn every extracted field into an indexed Loki label.

### 9.4. Markdown/HTML and Untrusted Content

Some Table versions allow rendering **Markdown + HTML** inside cells. Treat log messages, exception texts, and payloads as **untrusted input**: they may contain markup injected by applications or users.

Do not arbitrarily enable HTML, disable sanitization just to style tables, or embed scripts or state-changing links. For raw logs, **plain text or JSON view is safer and clearer**. When links are needed, use configured data links with controlled targets.

## 10. Pulling Table Data from Prometheus

Prometheus exposes labeled metrics rather than SQL-style event tables. Illustrative query:

```promql
sum by (service, route) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

The result is requests/s per `service` and `route` pair. To render as a table list:

1. Select **Format = Table** or **Instant query** if supported by the plugin/editor to take a snapshot at the evaluation timestamp.
2. Inspect the actual data frame: which field holds Value, and which carry labels?
3. Use **Labels to fields**, **Organize fields**, or appropriate transformations to expose `service` and `route` as columns.
4. Name columns `Service`, `Route`, `Requests/s`.
5. Set the numeric field unit to requests/s; to link to a service dashboard, use the `service` field present on the row.
6. If routes contain dynamic values, normalize route templates and reduce cardinality at the source/query before building an oversized table.

**This is a metrics summary table**, not a per-request list. You cannot infer a single request's `trace_id` from an aggregated requests/s series. Obtaining trace IDs requires logs, trace searches, or real correlation instrumentation.

### 10.1. Scrape Status Table

Another query:

```promql
up{job="checkout"}
```

Use an Instant query for a per-target snapshot, keeping `instance` and `up` values. Map `1 → Scrape OK`, `0 → Scrape failed`; when data is missing, display **Unknown** rather than "Scrape OK". Clearly state the table reflects **metrics collection status**, not a guarantee of full service health.

## 11. Pulling Table Data from Loki and Linking to Tempo

During an error investigation, query Loki filtered by service and time:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

If logs are JSON, parse and filter by fields:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

After inspecting output data types:

1. Keep timestamp and message fields.
2. If `trace_id`, `status_code`, and `duration_ms` are parsed fields, expose them as useful columns when supported by the source/plugin.
3. Set unit to milliseconds for `duration_ms` when it genuinely represents ms.
4. Apply Value mappings or thresholds on `status_code` after checking numeric/string types.
5. Link `trace_id` to Tempo using your environment's linking mechanism.
6. Preserve time range and labels on the target; trace/log queries do not automatically share all data just because fields share a name.

**Note on trace sampling:** having logs without a matching trace happens in practice. A trace link returning no result does not prove the log is wrong or no request happened; check trace retention/sampling and source configuration.

### 11.1. Why Avoid Making `trace_id` an Index Label

In Loki, values like `service` and `environment` fit well as stream labels; `trace_id` changes on every request, creating extreme cardinality if indexed as a label. Typically, store trace IDs as **fields inside the log body** to extract during investigation, then link to Tempo.

In Prometheus as well, `trace_id` is unsuitable as a normal metric label because it explodes series counts. **Correlating by trace ID** does not mean creating a dedicated time series per request.

## 12. Transformations: Joining, Reducing, and Preserving Context

Before combining metrics and logs tables, evaluate whether the datasets actually share a **common key and equivalent granularity**.

| Transformation | Used for | What to verify |
| --- | --- | --- |
| **Organize fields** | Rename, reorder, hide fields | Do not drop fields required by links |
| **Filter fields by name** | Keep meaningful columns | Regex matches right columns even if queries change |
| **Labels to fields** | Turn metric labels into columns | Labels still exist in query results |
| **Convert field type** | Convert numeric strings to numbers when appropriate | How malformed values or nulls behave |
| **Join by field** | Combine two frames on a key | Key uniquely identifies each entity |
| **Merge** | Combine compatible frames | Does not multiply rows or mismatch timestamps |
| **Reduce** | Pick representative value from series | Last/Mean/Max carry different meanings |

### 12.1. Example of Key-Safe Joining

Metrics table A has `service` and `requests_per_second`; metadata table B has `service` and `owner_team`. If service name is a stable key, joining adds owner info cleanly.

However, if A has **service=checkout, environment=prod** and **service=checkout, environment=staging**, while B has different owners per environment, joining **only on service** can assign the wrong owner. Use a complete composite key or proper source normalization.

**Never join aggregated per-service RPS metrics with individual per-service timeout log rows and treat each log as having its own RPS.** Those results sit at different granularities, and joining can duplicate rows or skew interpretation.

### 12.2. Sort on Mapped Status or Raw Value?

When `status_code` maps `503` to "Service Unavailable", sorting/filtering behavior depends on field type and how your Grafana version handles mapped fields. To group errors reliably, create a **numeric severity or ordered status-group field** at the source/transformation rather than relying on alphabetical order of display labels.

Never treat cell colors as computable data. To calculate error rates, query actual numeric counts.

## 13. Permissions, Sensitive Data, and Link Reliability

A Table panel turns data into clickable links to external views, introducing security and operational requirements:

- **Authorization:** dashboard viewers do not automatically have permissions to query every data source, log stream, or trace. Verify Grafana/tenant/source permissions appropriately.
- **No secrets in links:** never put tokens, passwords, or credentials into URLs or data links.
- **Do not substitute variables for authorization:** `$environment` is a UI filter, not an access boundary.
- **Personal data:** logs and payloads may contain emails, IDs, addresses, or sensitive info; minimize or mask them at the source per policy.
- **External targets:** if links open ticketing tools or external URLs, verify target domains, encoding, permissions, and trustworthiness.
- **State-changing actions:** if your Table version offers **Actions** cells or request triggers, enforce authorization, confirmation, and safety checks; **this lesson designs read-only investigation links only**, not state-mutating buttons.

Specifically, **hiding a column** in Table does not prevent that data from being sent to the browser. If a field contains secrets or restricted data, block it at the **data source query/permissions layer**, rather than hiding it with Organize fields.

### 13.1. Long Data Is Not Infinite Data

Even with wrap or inspect enabled, queries and backends impose row limits, response size limits, timeouts, and retention windows. A message truncated at ingestion or query time cannot be restored by Wrap text. When a full stack trace is needed, open the raw log and check whether the storage pipeline preserves complete messages.

## 14. Hands-On Lab: Building an Incident Table with Status, Trace Link, and Long Messages

**Goal:** build a Table panel that spotlights error records, opens the matching trace, and exposes full messages while keeping the table readable.

**Input data:** ideally Loki with JSON logs containing `timestamp`, `service`, `environment`, `status_code`, `duration_ms`, `trace_id`, and `message`. If the lab lacks some fields or Tempo is not integrated, use available real data and mark missing parts **N/A**; never claim to have opened a trace without doing so. The table in Section 2 is illustrative design reference, not preloaded dataset.

### Step 1 — Inspect Data in Explore

1. Select Loki for the right environment and a time range containing logs.
2. Run an appropriate selector, e.g., `{service="checkout", environment="prod"}`.
3. For JSON logs, test `| json` and inspect which fields are actually extracted.
4. Record **field types**, especially whether `status_code` and `duration_ms` are numbers or strings.
5. Note the real timestamp and labels of one error log; avoid hypothetical timestamps in reports.

### Step 2 — Create the Table Panel

Create a panel from the Loki query or a compatible source supported in your lab. Select **Table**, inspect data frames in Table view/Inspect. If results lack separate columns, use plugin-supported parsing/transformations to expose fields.

Order columns: **Time → Service → Route → HTTP → Latency → Trace → Message**. Hide only unnecessary fields; preserve fields referenced by data links.

### Step 3 — Configure HTTP Status

Select `status_code`:

1. Verify numeric type and example raw values.
2. Set display name **HTTP**.
3. Configure mappings for code groups or an equivalent classification field where supported.
4. Pick Colored text/background cell type appropriately.
5. Test with `200`, `503`, `504`, and a missing value to verify missing data is never mapped to success.

**Criterion:** the HTTP cell is fast to scan while preserving or providing access to the raw code.

### Step 4 — Configure Latency

Select `duration_ms`, set unit to milliseconds and an illustrative threshold, e.g., ≥ 1,000 ms for attention. Test values below and above threshold. Check string-typed fields, nulls, and verify the source truly measures milliseconds.

### Step 5 — Build the Trace Link

Select `trace_id`, configure a data link to the right Tempo source or available linking mechanism. Pass the **full ID** to the target even if the cell displays a shortened ID or "View trace". Click at least two rows with different IDs to verify the link does not point to a hardcoded trace.

If Tempo is unavailable or traces expired past retention, mark **N/A** or note the integration gap. Never fake success by linking to an unrelated URL.

### Step 6 — Handle Long Messages

Find a row with a long message **from real lab data** or an existing verbose log:

1. Check rendering at default Cell height.
2. If supported, enable **Wrap text** and set an appropriate width.
3. Test JSON view on a valid JSON field when available.
4. Test opening full content via inspect/click/Explore; compare the tail of the message against source data.
5. If cells get too tall or multi-line heavy, switch to a summary view in Table paired with a link to Logs view.

### Step 7 — Test Cross-Dashboard Links and Permissions

If a detail service dashboard exists, add a data link on `service`. Click two different rows and verify target `service` variable, time range, and environment.

Test with a viewer-level account per lab policy to confirm access; never embed tokens in URLs. If viewers lack Tempo access, record the permission gap honestly rather than bypassing it with embedded secrets.

### Step 8 — Save and Read Back Configuration

Save the dashboard, reload, and verify:

- Are field order and widths still intact?
- Do Value mappings/thresholds and units remain accurate?
- Do links still open the right entities?
- Can long messages still be inspected in full?
- If the dashboard is managed via **provisioning**, was the managed source updated so UI edits are not overwritten on sync?

### Step 9 — Report Results

| Item | Evidence | Result |
| --- | --- | --- |
| Valid source and query | Source, time range, labels | PASS / FAIL |
| Valid Table fields | Column list and data types | PASS / FAIL |
| HTTP status | Mapping/threshold and raw values | PASS / FAIL |
| Latency | Unit ms, sensible threshold | PASS / FAIL / N/A |
| Service link | Two rows open right service/time | PASS / FAIL / N/A |
| Trace link | Two different trace IDs open right target | PASS / FAIL / N/A |
| Long messages | Message tail readable, raw content preserved | PASS / FAIL |
| Security | No secrets or unauthorized data exposed | PASS / FAIL |
| Save/reload | Configuration persists or managed cleanly via provisioning | PASS / FAIL |

**Passing criterion:** the table locates the right records, statuses do not mask source meaning, links are verified per row, long text has a path for full reading, and no step requires bypassing permissions or assuming unconfigured integrations exist.

## 15. Common Troubleshooting Scenarios

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Trace link opens wrong ID | Hardcoded ID or wrong field reference | Inspect `__value.raw`, same-row field, and two sample rows |
| Link opens right dashboard, wrong service | Variable not passed or target variable name differs | Check interpolated URL, variable name, and row data |
| Clicking last week's table jumps to current logs | Link passes dashboard time range rather than event time | Check target From/To and row timestamp |
| Status cell turns green when source has no data | Value mapping for null/No data is misconfigured | Keep Unknown state and inspect source |
| HTTP 503 fails to change color | Field is a string; mapping/threshold type mismatch | Inspect type, fix mapping or convert properly |
| In-cell Gauge shows wrong % | 0–1 vs. 0–100 unit confusion | Compare raw number with unit scale |
| Long message loses its tail | UI truncation or ingestion/query cut it off | Compare source against Inspect; open Logs view |
| JSON view fails to expand structure | Field is not valid JSON or was transformed to text | Check raw payload and parser |
| `trace_id` shows only `4bf92f…` and link breaks | Data itself was truncated instead of display-only shortening | Keep raw ID in the field used by the link |
| Outbound link gives others 403 | Account/tenant permission differences | Check Grafana and backend permissions |
| Table has too many rows, loads slowly | Overly broad query, high cardinality, or massive log volume | Narrow time range/labels and limit at source |
| Clicking sort misses older records | Only sorting data already returned | Adjust source query/time range/limit |
| Joining service metadata duplicates rows | Join missing environment or non-unique key | Check key cardinality and join output |
| Settings vanish after redeploy | Provisioning overwrote UI or forgot Save | Edit managed source file and verify reload |
| Cell shows only a link without context | Service/time fields hidden or generic link text | Keep identity columns, use specific link labels |

## 16. Pre-Production Checklist for Operational Tables

1. **Source:** is the table showing logs, aggregated metrics, or traces? Will viewers recognize the difference?
2. **Fields:** are time/number/string types accurate per column? Were any link-required fields hidden/dropped?
3. **Status:** do labels/mappings match source semantics? Is `up=1` wrongly labeled as healthy app?
4. **Thresholds:** do thresholds match the field's unit; is range percentage confused with percentage values?
5. **Color:** does meaning remain readable for color-vision differences or across themes?
6. **Links:** do links use raw values and right same-row fields; tested across at least two distinct entities?
7. **Time:** does the target get the right time range and event timestamp, especially when panel time overrides exist?
8. **Long logs:** is there a way to read full messages/JSON without breaking layout?
9. **Limits:** is data capped at the source or only in the UI? Do viewers know?
10. **Security:** no secrets in links, and no unauthorized sensitive data sent to viewers?
11. **Persistence:** dashboard saved/reloaded or updated properly via provisioning?
12. **Reproducibility:** can you verify a specific row in Explore using the same source, time range, and filters?

## 17. Self-Check

**Question 1.** A Table has an HTTP status column with 200, 404, 503, and null. Should all codes from 400 upward be mapped to "Service Down"?

*Answer:* No. 4xx and 5xx carry different meanings; a single error response does not prove a service is down. Null must remain "Unknown" or a missing-data state.

**Question 2.** Why can a `trace_id` column display only the first 8 characters while the link must still pass the full value?

*Answer:* A truncated ID cannot uniquely identify a trace. Shortening should apply only in display formatting, never altering the raw value used by data links.

**Question 3.** Clicking a link from a log table row from last week opens Loki Explore defaulted to current "Last 15m". What should the user do?

*Answer:* Check the target time range; fix the link or set From/To around the source log timestamp. Do not conclude last week's logs are missing based on a query against the current 15 minutes.

**Question 4.** Why can't enabling Wrap text restore a stack trace truncated at ingestion?

*Answer:* Wrapping only alters how text lines render. Bytes never stored or returned cannot reappear via display settings.

**Question 5.** Query `up{job="checkout"}` returns 1. Should it display "App Healthy" or "Scrape OK"?

*Answer:* "Scrape OK" is more accurate because this metric reports metrics collection success, not overall business behavior or HTTP error rates.

## 18. Summary

A Grafana **Table panel** needs to do three things consistently: **interpret status accurately**, **enable deep investigation via links**, and **preserve long data without losing context**. Cell types, value mappings, thresholds, and field overrides enable rapid scanning; data links pivot from service/status/trace ID to dashboards, Loki Explore, or Tempo; wrap, inspect, and JSON view support reading long messages.

All of these operate at the **query and presentation layer**. They do not turn aggregated metrics into log events, invent trace IDs, fix missing source data, or replace access controls. A reliable operational table lets users **see status clearly, open the right evidence, and reproduce conclusions**, even when tables hold many rows or very long messages.
