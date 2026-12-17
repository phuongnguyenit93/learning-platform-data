# Extracting Fields from Structured Content When Appropriate

## 1. Objective: Turning a Content-Carrying Field into Analyzable Columns

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources, using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. Within the **Data Transformations** chapter, this lesson focuses on **Extract fields**: pulling structured attributes out of a text field to turn them into separate columns or fields.

For example, a data source returns a `payload` column containing a JSON string:

```json
{
  "service": "checkout",
  "route": "/payment",
  "status_code": 503,
  "duration_ms": 840,
  "region": "ap-southeast-1"
}
```

Humans can read that as an HTTP error response, yet a Table panel with only `time` and `payload` cannot easily sort by `status_code`, color-code by `duration_ms`, or construct a data link from `route`. When extracted properly, the table gains meaningful columns **without needing to change the logging system**.

This lesson helps you:

1. Determine **when to use Extract fields in Grafana** vs. parsing/aggregating in the data source or ingest pipeline.
2. Select the **Source field** and extraction method suited to **JSON**, **key–value**, **RegExp**, or **Auto** where supported by your version.
3. Read **data frames, field types, timestamps, field names, and nulls** accurately after transformation, without mistakenly thinking extraction computed an SLI.
4. Order transformations logically: **Extract fields → Convert field type → filter/group/format**, depending on your goal and actual output.
5. Distinguish extracting attributes from **Loki log lines**, JSON columns in **SQL**, built-in **Prometheus** labels, and attributes in **Tempo**.
6. Handle malformed payload schemas, nested data, special characters, missing fields, performance issues, and exposure of sensitive data.
7. Practice building **Tables and Time series** from extracted fields, then verify via Explore and Inspect.

> **UI Note:** Option names in transformations can vary across Grafana versions and plugins. In versions providing **Extract fields**, common formats include **JSON**, **Key+value pairs**, **RegExp**, and sometimes **Auto**. Options such as **Replace all fields** or **Keep Time** are not guaranteed across every data shape or version. Rely on actual results in the panel editor rather than treating UI examples as a fixed contract.

## 2. Distinguishing Field Extraction from Modifying Source Data

In Grafana, a **field** is a unit with a name, type, value array, and metadata inside a **data frame**. A `payload` field may contain a JSON string; extraction generates new fields from that string's contents. However, **extraction does not create new operational data**: the number `503` after extraction is still the HTTP code already present in the original payload.

```mermaid
flowchart LR
    A["Datasource: log/SQL/raw payload"] --> B["Query returns time + payload"]
    B --> C["Grafana data frame"]
    C --> D["Extract fields: parse structure inside payload"]
    D --> E["status_code, route, duration_ms..."]
    E --> F["Convert field type if needed"]
    F --> G["Filter / Group by / Reduce / Organize"]
    G --> H["Table, Time series, Stat, Data links"]
    C -.-> I["Explore / Query Inspector: view raw data"]
    H -.-> J["Panel Inspect: view processed data"]
```

Three processing layers must be distinguished:

| Layer | What Does It Do? | Pros | Limitations |
|---|---|---|---|
| **Application/collector/ingest** | Emits data with proper schema, labels, or attributes upfront | Serves multiple consumers, reusable, governable | Requires updating instrumentation/pipelines and change control |
| **Datasource query** | Parses, filters, groups, computes rates/stats in SQL/LogQL/PromQL | Reduces returned data and leverages backend engines | Syntax and capabilities depend on the data source |
| **Grafana transformation** | Reshapes already-returned frames, e.g., Extract fields, Convert type, Group by | Fast for building panels without necessarily touching source | Does not replace security, retention, or backend aggregation; must manage cost and step order |

**Principle:** if you simply need to display a few columns from a small queried payload string, **Extract fields** can work well. If you need to search millions of log events by `status_code`, compute SLOs/alerts, enforce access policies, or reuse data across systems, prefer **proper source/query schemas and processing** rather than relying solely on one panel's transformation.

## 3. When Should and Shouldn't You Use Extract Fields?

| Requirement | Use Extract Fields? | Reason |
|---|---|---|
| Table has a small JSON `payload` column; want to display `service`, `route`, `status_code` | **Possibly** | Input field holds clear structure; goal is presentation |
| String `"status=503 duration_ms=840"` needs two attributes split out for coloring | **Possibly**, with Key+value/RegExp | String pattern is stable and testable |
| Need total HTTP 5xx per service over 30 days on huge volume | **Prefer backend query** | Avoid pulling all raw logs into the panel just to parse and count |
| Need to filter millions of log lines with `status_code=503` in Loki | **Prefer LogQL** | Backend filters before transferring data |
| Prometheus already provides `status_class`, `service` labels and numeric values | **Usually unnecessary** | Labels/fields are already structured; no text parsing needed |
| Tempo already shows trace/span attributes in Trace view | **Usually unnecessary** | Trace view/TraceQL suits span investigation better |
| Payload contains tokens, emails, or customer data viewers must not read | **Do not use as hiding mechanism** | Transformations do not stop sensitive data from reaching the client |
| JSON schema changes constantly with nested arrays/objects and needs stable metrics | **Handle at source** | Prone to missing/colliding fields and unsafe aggregations |

The critical prerequisite is a **predictable, verifiable format**. A regex matching a few sample rows does not mean it handles every production log line.

## 4. Sample Dataset: From a Payload Column to Fields

Suppose an SQL or log export source returns a table with `time` and `payload`. The rows below are **hypothetical data** for checkout; timestamps are UTC, durations in milliseconds:

| time (UTC) | payload (JSON string) |
|---|---|
| 14:00:01 | `{"service":"checkout","route":"/payment","status_code":200,"duration_ms":120,"region":"ap"}` |
| 14:00:05 | `{"service":"checkout","route":"/payment","status_code":503,"duration_ms":840,"region":"ap"}` |
| 14:00:07 | `{"service":"checkout","route":"/cart","status_code":200,"duration_ms":95,"region":"eu"}` |
| 14:00:11 | `{"service":"checkout","route":"/payment","status_code":502,"duration_ms":910,"region":"ap"}` |
| 14:00:16 | `{"service":"checkout","route":"/cart","status_code":200,"duration_ms":110,"region":"eu"}` |

After **Extract fields → JSON**, the desired result looks like:

| time | service | route | status_code | duration_ms | region |
|---|---|---|---:|---:|---|
| 14:00:01 | checkout | /payment | 200 | 120 | ap |
| 14:00:05 | checkout | /payment | 503 | 840 | ap |
| 14:00:07 | checkout | /cart | 200 | 95 | eu |
| 14:00:11 | checkout | /payment | 502 | 910 | ap |
| 14:00:16 | checkout | /cart | 200 | 110 | eu |

You can now **filter rows `status_code >= 500`**, sort by duration, or highlight slow cells in the Table. Keep in mind:

- `status_code` is an **HTTP status code**, not a summed error count.
- `duration_ms` is a **single response's duration**, not p95 latency.
- `route`/`region` are per-row attributes; a per-region summary table still requires **Group by or query aggregation**.
- `time` comes from the data source; dropping the time field removes the X-axis for Time series.
- The example has only **5 responses**, far too small for a production-representative SLI.

### 4.1. Post-Extraction Arithmetic Example

Out of five rows, there are **2 HTTP 5xx responses** (`503` and `502`). Total responses = **5**, so the 5xx share **within this 5-row set** is:

```text
5xx count = 2
all responses count = 5
5xx share in these five rows = 100 × 2 / 5 = 40%
```

That **40% is not checkout's system-wide error rate** if the data source returned sampled data, hit a line limit, pre-filtered logs, or lost data. Extract fields **does not guarantee coverage, uniqueness, or a valid denominator**.

## 5. Data Frames and Source Field: Picking the Right Input

A query can return **multiple frames** or multiple fields:

```text
Frame A:
  Time        time
  Line        string
  labels      metadata

Frame B:
  time        time
  payload     string
  source      string
```

In the **Extract fields** editor, you usually select a **Source field**. That must be **the field actually holding the string to parse**, such as `Line`, `message`, or `payload`—not `Time`, numeric `Value`, or a pre-extracted label.

Before adding the transformation:

1. Open **Panel Inspect → Data** if supported by your version; confirm field names, data types, frame counts, and sample raw values.
2. In **Explore**, run an equivalent query to inspect the raw log line or SQL row.
3. Identify a field carrying **structured text**; if the query plugin already unpacked a JSON object into separate fields, you do not necessarily need Extract fields.
4. If multiple frames have different field names, check which frames the transform targets; you may need **Filter data by query**, merge, or separate panels depending on your Grafana version.
5. Verify `time` remains present and properly typed if plotting a Time series.

**Pitfall example:** Loki returns a JSON log line, yet an earlier transformation renamed `Line` to `message`. If Extract fields still targets `Line`, it finds nothing. Read the transformation chain **top-to-bottom** and pick fields from the **current output**, not from memory of earlier names.

## 6. General Workflow in the Panel Editor

Follow these steps on a **lab dashboard or an authorized editable copy**:

1. Create or open a panel, select the data source, and run the query over an appropriate time range.
2. Switch to **Table** visualization first to inspect rows and fields easily; for dedicated log panels, keep Logs view if suited to the goal.
3. Open **Transformations → Add transformation** and select **Extract fields**.
4. Pick the **Source field** containing JSON, key–value pairs, or patterned text.
5. Pick the matching **Format**, if shown in the UI: **JSON**, **Key+value pairs**, **RegExp**, or **Auto**.
6. If choosing **RegExp**, enter a pattern with capture groups in the supported syntax; use clear field names.
7. Check options governing keeping or replacing original fields, such as **Replace all fields** and **Keep Time** where present.
8. Inspect **preview** data after each change; check field names/types and rows that failed to parse.
9. Where needed, append **Convert field type**, **Filter**, **Group by**, or **Organize fields** in subsequent steps.
10. **Apply/Save** per permissions, reload, and compare against Explore/Inspect.

**Crucial point:** a transformation can change **what the panel renders**, not the underlying data stored in Prometheus, Loki, or Tempo. Verify with a reproducible before-and-after comparison.

## 7. Extracting JSON: Best Suited to Payloads with Stable Schemas

With `payload` as the JSON string from Section 4:

```json
{"service":"checkout","route":"/payment","status_code":503,"duration_ms":840,"region":"ap"}
```

In **Extract fields**:
- **Source field:** `payload`.
- **Format:** `JSON`.
- **Expected output:** fields `service`, `route`, `status_code`, `duration_ms`, and `region` if supported by your parser/version.

### 7.1. Edge Cases to Test Specifically

| Case | Illustrative Payload | Risk |
|---|---|---|
| Missing property | `{"status_code":503}` | Other fields may become `null` or fail to materialize as expected |
| String-encoded number | `{"duration_ms":"840"}` | May need Convert field type before thresholds or math |
| Malformed JSON | `{"status_code":503` | Fails to parse; retain raw field for diagnosis |
| Nested object | `{"http":{"status_code":503}}` | May need flattening or path access; do not assume `status_code` appears top-level |
| Array | `{"errors":[500,503]}` | Arrays do not automatically expand into two event rows; handle explicitly |
| Mixed types for same key | `{"duration_ms":840}` and `{"duration_ms":"n/a"}` | Heterogeneous types can break aggregations |
| Key collides with original field | `{"time":"yesterday"}` in a frame already containing Time | Name collision, overwrite, or confusing display name |
| Sensitive string values | `{"token":"redacted-example"}` | Extract fields must never be used as a security layer |

Before trusting the JSON parser, inspect **several representative rows**: successes, failures, missing keys, nulls, long payloads, and nested objects. Never validate on just one "clean" row.

### 7.2. Selecting Fields After Extraction

If JSON has 30 properties while the dashboard only needs `route`, `status_code`, and `duration_ms`, consider **Organize fields** or **Filter fields by name** after Extract fields to keep the table readable. However, if the payload carries data viewers are not authorized to access, drop/block it **at the source or authorized query**; hiding a column via transformation does not secure source data.

## 8. Extracting Key–Value Pairs: Enough Structure, Requires Stable Delimiters

A log message might look like:

```text
service=checkout route=/payment status_code=503 duration_ms=840 region=ap
```

If **Key+value pairs** is available in the editor, it can split this into corresponding columns. This works well when every line follows a consistent `key=value` pattern.

**Pitfalls with spaces and special characters:**

```text
service=checkout route=/payment error="upstream connection timed out" status_code=503
```

If a naive parser splits on spaces, the `error` value gets chopped up. Key–value parsing details depend on the parser/version; **never assume** quotes, embedded `=` signs, escapes, or Unicode are handled identically everywhere.

Test at least:

- A value containing **spaces**, such as an error message.
- A value containing **`=`** or URL query strings.
- A key **absent** from some lines.
- A key **repeated** in the same message.
- Numeric fields with mixed formats, e.g., `duration_ms=840` and `duration_ms=840.5`.
- Renamed keys, e.g., `status` instead of `status_code`.

When logs contain irregular characters or complex quoting, **structured JSON logging** from the application is far more reliable than piling up brittle string-splitting rules.

## 9. Extracting with RegExp: Pulling Fields from Predictably Patterned Text

When messages are neither JSON nor clean key–value pairs, **RegExp** works if the text follows a consistent pattern. Example:

```text
HTTP status=503 duration_ms=840 route=/payment
```

Use a RegExp with **named capture groups**:

```regex
status=(?<status_code>\d{3})\s+duration_ms=(?<duration_ms>\d+(?:\.\d+)?)\s+route=(?<route>\S+)
```

In Grafana versions supporting named groups in **Extract fields → RegExp**, named groups produce fields `status_code`, `duration_ms`, and `route`.

### 9.1. Reading Each Part of the Expression

| Component | Meaning | Example Match |
|---|---|---|
| `status=` | Literal prefix | `status=` |
| `(?<status_code>\d{3})` | Three digits captured into `status_code` | `503` |
| `\s+` | One or more whitespace characters | Space between fields |
| `(?<duration_ms>\d+(?:\.\d+)?)` | Integer or decimal-dot number | `840` or `840.5` |
| `(?<route>\S+)` | Non-whitespace sequence | `/payment` |

If the message changes to:

```text
route=/payment duration_ms=840 status=503
```

The regex above **fails to match** because token order changed. That is inherent to positional regex, not a Grafana bug. An overly long, untested regex can silently leave many rows missing fields; fixing the log schema, building a backend parser, or extracting fixed-format subsets is better.

### 9.2. Do Not Abuse Regex on Valid JSON

JSON supports escaped quotes, nested objects, and arrays. For instance, `"error":"expected token \"status\""` easily tricks naive regexes. For valid JSON, **parse JSON** instead of trying to scrape values between quotes with regex.

### 9.3. Check Types After Regex

Capture groups extract **text substrings**. `"840"` is not guaranteed to become a numeric field, depending on Grafana's type inference. To evaluate `duration_ms > 500`, **verify the field type** and convert to Number when needed. Never apply Unit milliseconds to a string assuming it became numeric.

## 10. Auto Format: Handy for Exploration, Not a Schema Contract

If your **Extract fields** version offers **Auto**, it attempts to infer structure and extract fields without manually picking JSON, regex, or key–value. Auto helps during quick exploration, yet **should not replace explicit schema definitions** on important dashboards.

Use cautiously:

1. Use Auto to see what patterns it detects in sample rows.
2. Compare output against explicit **JSON/Key+value/RegExp** settings.
3. Test across varied message formats; never validate on a single row.
4. For production stability, prefer **explicitly configured formats/rules** where supported.
5. Document which fields are mandatory and how missing fields are handled.

Not all plugins or versions expose the exact same Auto mode; if absent, **do not build fragile workarounds** just to mimic it.

## 11. Keeping Time and Original Fields: Replace All Fields Can Drop Context

An initial query frame might contain:

```text
Time          payload                  source
14:00:05      {"status_code":503,...}  checkout-logs
```

After Extract fields, you may want to retain `Time`, `source`, and `payload` alongside new fields, or keep only extracted fields for a narrower Table. Some versions provide options like **Replace all fields** and **Keep Time**.

**Distinctions to keep in mind:**

- **Keeping original payload** helps diagnose parse failures, though it can widen the Table.
- **Replace all fields** may drop unextracted fields—including source, labels, or time—unless a corresponding keep option is enabled.
- **Keep Time**, when available, retains the timestamp while replacing other fields; verify in preview.
- **Time series requires a time field** alongside plottable numeric values; dropping Time leaves an attribute table with no time series.
- **Never discard source fields before verifying the parser**, especially when payload schemas evolve.

In lab exercises, test both options and inspect **step-by-step output**. On production dashboards, enable Replace all fields only once you have confirmed its impact on data links, tooltips, downstream transformations, and panel purpose.

## 12. Converting Types After Extraction: Number, Time, and Boolean

Extract fields pulls attributes out, yet **does not guarantee** every field gets the type needed by visualizations or math. Depending on data source and parser, `status_code` may arrive as numeric or string; `duration_ms` as string; `event_time` as ISO 8601 text.

| Field | Raw Value | Desired Type | Why |
|---|---|---|---|
| `status_code` | `"503"` | Number/integer | Range filter 500–599, status class counts |
| `duration_ms` | `"840.5"` | Number | Thresholds, Time series, latency analysis |
| `event_time` | `"2026-12-08T07:00:05Z"` | Time | X-axis, chronological sorting |
| `success` | `"false"` | Boolean if supported by source/transform | Distinguish boolean from text `"false"` |
| `route` | `"/payment"` | String | Grouping/filtering by route |
| `trace_id` | Identifier string | String | Data link to trace; **never** sum or average |

When **Convert field type** is needed, place it **after Extract fields** and pick the right target field and type. When converting timestamp strings, check format and timezone—do not turn `07:00 UTC` into `07:00 Asia/Ho_Chi_Minh` when those instants are 7 hours apart.

### 12.1. Parsed Value with Wrong Unit

Suppose a payload contains `duration_seconds=0.84`. Changing **Display name** to "Latency (ms)" without converting the value leaves it as **0.84 seconds**, not **0.84 ms**.

Two valid options:
- Keep the unit **seconds** when presenting it.
- Or explicitly compute `duration_ms = 1000 * duration_seconds` in a verified query/calculation transformation.

**Extract fields is not unit conversion.** Similarly, `error_ratio=0.05` equals **5%** only when numerator/denominator are properly defined; assigning Unit Percent (0–100) cannot substitute for multiplying by 100 or picking the 0–1 ratio formatter.

### 12.2. Failed Type Conversions

If a row has `duration_ms="timeout"` or `duration_ms="N/A"`, numeric conversion may produce null or an error depending on version. Do not unconditionally fill 0; "unmeasured duration" differs from "0 ms duration." Preserve a `PARSE_FAILED` indicator or explicit way to identify invalid rows.

## 13. Transformation Order Determines Output Semantics

A suggested pipeline for an HTTP-events analysis Table:

```mermaid
flowchart LR
    A["Query raw rows"] --> B["Extract fields from payload"]
    B --> C["Convert field type"]
    C --> D["Filter rows: status_code 5xx"]
    D --> E["Group by route / Reduce"]
    E --> F["Organize fields / Unit / Thresholds"]
    F --> G["Table and data links"]
```

This is **one goal-specific choice**, not a mandatory order for every panel. To calculate **5xx error rate**, you cannot filter down to 5xx rows first and then use those filtered rows as both numerator and denominator: the resulting percentage would be wrong. Keep **total responses before filtering** or compute **numerator and denominator in parallel** in the backend.

### 13.1. A Misplaced Operation Makes a Table Look Right While Being Numerically Wrong

Suppose 100 responses include 5 HTTP 5xx errors. If you:
1. Extract `status_code`.
2. Filter to keep only 5xx → 5 rows remain.
3. Group by `service` and count rows → yields 5.

That number is **error count**, not total requests. Calling it `requests` and computing `errors/requests` gives **100%** instead of **5%**.

Right approaches:
- Query in SQL or LogQL/PromQL to compute **all requests** and **5xx requests** over the same scope and window; or
- Use a clearly designed two-branch pipeline or pre-aggregated dataset in Grafana where supported, reconciling numerator/denominator against raw rows.

Especially with **Group by** or **Reduce**, know whether a field represents a **single-event value**, a **window count**, or a **per-second rate**; never leave generic `Value` names and guess.

### 13.2. Merge, Join, and Duplicate Field Names

If Query A returns `time, service, payload` and Query B returns `time, service, severity`, merging/joining on timestamp can create unexpected rows if keys are insufficiently unique. A single response needs an appropriate unique key; **never join solely on `service` when multiple events share a service**.

When extracting a `service` field from JSON while the frame already has `service` from the data source, you can end up with two columns sharing the name or overwritten names depending on the pipeline. Decide which source is authoritative, alias clearly, or keep one field after verification rather than letting regex/filters grab the wrong one.

## 14. Loki: Parse Logs in the Query or in Grafana?

Loki frequently stores JSON log lines. Suppose a raw log looks like:

```json
{"service_name":"checkout","route":"/payment","status_code":503,"duration_ms":840}
```

Two strategies exist:

**Strategy A — Extract in LogQL**, suited when you need **early filtering or aggregation**:

```logql
{service_name="checkout"} | json | status_code=~"5.."
```

Here `| json` instructs Loki to parse log contents into temporary labels/fields for the query pipeline, and `status_code=~"5.."` selects matching logs. This is a **log entry query**, not yet a request error rate. Even though the JSON source has a number, values evaluated in pipeline conditions may behave as label text; verify against the exact syntax of your running Loki version.

**Strategy B — Extract in the Grafana panel**, suited when the query already returns **a small log set or `Line`/`message` column** and you only need Table layout:

1. Query Loki log entries with appropriate time range and stream labels.
2. Select `Line` or the string field holding JSON.
3. **Extract fields → JSON**.
4. Inspect `status_code`, `duration_ms`, and timestamp.
5. Format the table or add correlation data links.

### 14.1. Why Is A Usually Better for Large Volumes?

With one million log records when you only want `status_code=503`, filtering in **LogQL** lets the backend trim the dataset before sending it to the panel. Pulling huge volumes into Grafana to Extract + Filter consumes extra bandwidth, memory, and render time, and risks hitting line limits that skew counts.

An illustrative **LogQL metric query** counting 5xx log lines per route in a 5-minute window:

```logql
sum by (route) (
  count_over_time(
    {service_name="checkout"}
    | json
    | __error__=""
    | status_code=~"5.."
    [5m]
  )
)
```

The result is **matching log lines over 5 minutes**, not automatically **failed HTTP requests**: one request can emit multiple log lines or none. Filtering `__error__=""` excludes lines flagged with parser errors, though it can also silently hide malformed/missing JSON—monitor log quality separately.

### 14.2. When Should You Avoid Re-Parsing?

If the Loki data source or an earlier transformation already exposed `route`, `status_code`, or parsed labels, adding Extract fields again can create duplicate fields or bad values. Use **Inspect → Data** to see the current structure before deciding.

## 15. SQL: Parse JSON in the Backend to Control Types and Volume

Suppose PostgreSQL has a hypothetical table `checkout_events(event_time timestamptz, environment text, payload jsonb)`, where every row is one fully recorded event. To inspect raw payloads in Grafana:

```sql
SELECT
  event_time AS "time",
  payload::text AS payload
FROM checkout_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
ORDER BY event_time ASC;
```

You can then apply **Extract fields → JSON** on `payload`, as in Section 7.

However, to filter by status and calculate duration in the backend, SQL can extract and type-cast directly in the query:

```sql
SELECT
  event_time AS "time",
  payload ->> 'service' AS service,
  payload ->> 'route' AS route,
  CASE
    WHEN (payload ->> 'status_code') ~ '^[0-9]{3}$'
      THEN (payload ->> 'status_code')::integer
    ELSE NULL
  END AS status_code,
  CASE
    WHEN (payload ->> 'duration_ms') ~ '^[0-9]+(\.[0-9]+)?$'
      THEN (payload ->> 'duration_ms')::numeric
    ELSE NULL
  END AS duration_ms
FROM checkout_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
ORDER BY event_time ASC;
```

**Explanation:**

- `payload ->> 'field'` retrieves a JSONB property as text. This is PostgreSQL syntax in this example, **not universal SQL across every data source**.
- `CASE ... ~ 'pattern'` validates values before casting, preventing cast failures on malformed inputs.
- `duration_ms` becomes numeric, ready for filtering and statistics.
- Queries must still handle nested JSON or schema drift per your real model.
- For production error ratios, confirm **each row represents a single response**, not arbitrary log lines.

When sources hold sensitive attributes, **SELECTing only authorized attributes** in the backend reduces exposure better than pulling full `payload` and hiding fields in Grafana. Still, access permissions and security policies must be enforced at the data source.

## 16. Prometheus and Tempo: When Structure Already Exists, Do Not Parse Text for No Reason

### 16.1. Prometheus: Labels Differ from JSON Payloads

Prometheus metric:

```promql
http_requests_total{service="checkout",route="/payment",status_class="5xx"}
```

already carries structured **labels** (`service`, `route`, `status_class`) and numeric values. For HTTP 5xx ratio, compute via PromQL over counters:

```promql
100 *
sum by (service) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

This applies only when **counters and labels actually exist** and the denominator is positive. If the 5xx series is absent when zero errors occur, division may omit the result rather than returning 0; establish consistent instrumentation/no-data conventions. **Extract fields on a JSON string cannot solve Prometheus numerator/denominator alignment.**

To turn labels into Table columns, use label/field transformations or suitable query formats—**never serialize metrics to text and parse them with regex** just to create columns.

### 16.2. Tempo: Trace/Span Attributes Are Already Structured

Tempo stores trace/span attributes such as `service.name`, `http.route`, and `http.response.status_code` depending on OpenTelemetry instrumentation. In **Trace view** and **TraceQL**, these attributes are directly viewable and filterable.

Illustrative TraceQL when instrumentation emits the attribute:

```traceql
{ resource.service.name = "checkout" }
```

If you happen to have a **JSON export of a trace** inside an SQL text column, Extract fields can expose some top-level attributes. Yet **do not** assume an object with nested spans expands into a "one row per span" table via Extract fields alone. For latency debugging, use Trace view/Tempo first; for service-level latency SLIs, use proper distribution/metric pipelines while accounting for sampling and query scope.

## 17. Limitations That Make Results Look Clean Yet Wrong

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Table has `status_code` column but many rows are null | Malformed JSON, missing keys, or renamed keys | Inspect raw payload; count failed parses |
| `duration_ms` looks numeric yet sorts alphabetically | Field type is String | Inspect type; apply Convert field type and verify |
| Regex matches a few lines yet skips most logs | Changing field order or delimiters | Test diverse messages; improve schema or regex |
| Time column vanished | Replace all fields dropped the time field | Check Keep Time option and upstream/downstream chain |
| `status=503` parsed as `status_code="503 duration"` | Overly greedy regex capture | Test regex on inputs with spaces/quotes |
| Extracting existing `service` creates duplicate columns | Both payload and query emit `service` | Alias, select authoritative field, check joins |
| Top N unchanged after adding Extract | Transform only sees rows remaining after backend LIMIT | Check query limit and transformation order |
| Log-derived error rate is lower than Prometheus | Sampling, line limits, ingest lag, or different units | Reconcile sources and numerator/denominator definitions |
| Time series shows no line despite Table showing status/duration | Missing time field, duration still string, or wrong reduce | Inspect time/numeric fields and transformations |
| HTTP code 0, null, or 999 colored "healthy" | Value mapping/threshold ignores invalid states | Check valid domains, missing vs. zero |
| Extraction is slow over wide time ranges | Fetching/parsing too many raw rows in panel | Push filtering/aggregation to data source |
| Dashboard hides `token` yet raw payload retains it | Sensitive data already returned by query | Strip at source, enforce permissions, check network/data access |
| Loki shows no logs while 5xx metric spikes | Wrong label/time scope, log sampling, or pipeline lag | Check Explore and ingestion rather than assuming 0 errors |
| Tempo lacks matching trace | Sampling, retention, query filter, or tenant mismatch | Verify trace ID and scope; never conclude request did not occur |

### 17.1. Null, No Data, and Parse Errors Differ

- **`null` in a field**: the row exists, yet the attribute is missing or failed to parse.
- **`No data`**: the query/panel has no matching rows or series to render.
- **Query error**: data source/backend/plugin failed to execute the query.
- **`0`**: numeric zero, when genuinely measured.
- **`NaN` or `Inf`**: non-finite result, usually pointing to arithmetic or numerator/denominator issues.

Do not apply `Fill missing values → 0` blindly to all columns just to fill blank cells. An unmeasured duration must stay **undefined**, never **0 ms**.

## 18. Security: Extraction Does Not Replace Access Control

Structured payloads frequently contain attributes beyond what the panel displays—such as emails, IPs, authorization headers, tokens, session IDs, and user identifiers. That is why you must separate **hiding on a panel** from **not sending to the client**.

Key principles:

1. **Minimize collection:** instrumentation and logging should never write secrets into payloads.
2. **Filter at source/query:** return only fields viewers are permitted to read where supported by the data source.
3. **Enforce real authorization:** dashboard RBAC, data source permissions, tenant isolation, and backend access controls must be configured independently of transformations.
4. **Never rely on Organize fields/Hide field for security:** raw payloads may already reach the browser, Inspect view, or other paths depending on system setup.
5. **Watch data links:** never interpolate raw payloads, user IDs, or tokens into URLs opening dashboards or traces.
6. **Test as Viewer:** high-privilege author accounts see more than on-call viewers.
7. **Follow retention and sharing policies:** JSON logs can contain personal data even when the dashboard shows only status codes.

For logs containing PII or secrets, **never pull full logs and run Extract fields** just to display one metric; build properly filtered queries and enforce access boundaries.

## 19. Case Study: An "All 5xx" Table Silently Misses a New Schema

An on-call team has a Table panel showing checkout errors. The original pipeline parsed log lines using RegExp:

```regex
status=(?<status_code>\d{3})\s+duration_ms=(?<duration_ms>\d+)\s+route=(?<route>\S+)
```

After an app release changed log formatting, some messages switched to JSON:

```json
{"route":"/payment","status_code":503,"duration_ms":840}
```

The panel still showed older-format rows, yet **many new rows failed to parse**; a downstream transformation filtered `status_code >= 500`, causing rows with missing `status_code` to vanish. On-call engineers saw the Table and thought errors had dropped.

Diagnostic workflow:

1. **Cross-check sources:** Prometheus showed 5xx rate climbing while the log-extracted Table dropped. Never assume one source is infallible; inspect queries and sample counts.
2. **Open Explore Loki:** inspect raw log lines over the same time range. Spot the two formats: key–value and JSON.
3. **Inspect data before/after Extract fields:** count rows having a payload yet null/missing `status_code`.
4. **Do not fill 0 or silently drop:** tag `PARSE_FAILED`/`SCHEMA_MISMATCH` so incomplete coverage is visible.
5. **Standardize log emission:** adopt a consistent JSON schema per app version, or update parsers in the query/pipeline accordingly.
6. **Re-verify:** compare parsed log count against total logs, check timestamps, labels, line limits, and Prometheus. Do not label log line counts "5xx requests" if one request emits multiple logs.

**Conclusion:** Extract fields speeds up working with structured text, yet **schema drift** can make a valid-looking table **unrepresentative**. Parser coverage must be treated as a data quality signal.

## 20. Hands-On in Grafana: Three Extraction Modes

Practice on a dashboard where you have edit access or a learning copy. If no JSON examples exist in your data source, use permitted demo SQL/log data; never write test logs to production.

### Step 1 — Start with a Small, Verifiable Input

Build a Table returning `time` and `payload` with a few JSON strings like Section 4. Record the **input row count** (e.g., 5 rows) as a baseline. Use a tight time range to avoid pulling excessive data.

### Step 2 — Test JSON

- Open Panel editor → **Transformations → Extract fields**.
- Set `Source field = payload`.
- Set `Format = JSON` if available.
- Confirm `service`, `route`, `status_code`, and `duration_ms` appear.
- Confirm `time` stays in the frame; if `Replace all fields` exists, test its effect on your lab copy and restore the right setting.
- In Inspect, compare **5 input rows** against **output row count**, rather than glancing only at the first few cells.

### Step 3 — Test Key+Value

Use a message like:

```text
service=checkout route=/payment status_code=503 duration_ms=840
```

Pick **Key+value pairs** if available. Add a message whose value contains spaces or `=`, and record **every case the parser mishandles**. If your version lacks this mode, use JSON or analyze theoretically; do not install unapproved third-party plugins.

### Step 4 — Test RegExp

Use the message:

```text
HTTP status=503 duration_ms=840 route=/payment
```

Test named-capture regex:

```regex
status=(?<status_code>\d{3})\s+duration_ms=(?<duration_ms>\d+)\s+route=(?<route>\S+)
```

Inspect generated fields, add a line with reordered attributes, and record how the parser reacts. Never assume regex handles every format; explicitly identify unmatched rows.

### Step 5 — Convert Types and Format

For `duration_ms`, confirm it is **Number**. If String, add **Convert field type** if supported by your version and select Number. Apply **Unit milliseconds** in field options/overrides; confirm `840` renders as **840 ms**, not **0.84 ms** or **840 seconds**.

For `status_code`, ensure numeric before numeric thresholds/filters; keep `route` as String. Keep `time` as Time with the right timezone.

### Step 6 — Build a Meaningful Investigation Table

Display `time, route, status_code, duration_ms, region` and note which columns are missing on parse-failure rows. Color-highlight durations `>500 ms` as a practice threshold. Keep the status code and timestamp readable rather than replacing 503 with a color block that hides the number.

### Step 7 — Plot a Time Series When Appropriate

If raw rows have per-event timestamps and durations, test plotting duration over time; **each point represents one event**, not p95 latency. For per-minute p95 or error rates, aggregate properly over full-coverage data in the data source or appropriate transformations. When multiple events share a timestamp, verify how Time series renders them before interpreting.

### Step 8 — Drilldown and Cross-Check

If instrumented Loki logs/Tempo traces exist, open a correlated log/trace for the same time and service via real data links. **Do not** invent fake trace IDs or put sensitive data in URLs. Compare extracted `status_code`, duration, and route against the original source.

### Step 9 — Save and Readback

Save the dashboard if permitted, reload, and re-verify **source field**, format, regex, type conversion, Time field, and value mappings. For dashboards managed via provisioning/Git, update the source configuration per workflow or work in a lab copy.

## 21. Acceptance Criteria and Self-Check Questions

| Item | What Must Be Proven |
|---|---|
| **Source field** | Targets the field holding structured text, not Time or Value by mistake |
| **JSON extraction** | `status_code`, `route`, and `duration_ms` match the sample payload |
| **Key+value / RegExp** | At least one matching case and one non-matching case documented clearly |
| **Field types** | Numbers filter/sort numerically; Time preserves timestamps; Strings are not used in math |
| **No loss of context** | Time/source retained when needed; Replace all fields justified |
| **Transformation order** | Denominator is not calculated after filtering down to 5xx rows only |
| **Data quality** | Nulls, parse failures, schema drift, and query/line limits recognized |
| **Units** | `duration_ms=840` displays 840 ms; seconds not relabeled ms via Display name alone |
| **Security** | Column hiding not relied upon to block sensitive data |
| **Saved config** | Fields and transformation order remain intact after Save/reload |

**Question 1:** A Table has a `payload` field containing JSON. When should you use panel Extract fields JSON vs. SQL `->>` or Loki `| json` in the backend? State one advantage and one limitation of each choice.

**Question 2:** A regex matches only when messages follow `status → duration → route`, yet after a deploy the format flips to `route → status → duration`. Why might the Table look like errors dropped? What must you check before concluding?

**Question 3:** Raw `duration_ms` is the string `"840"`. Why is setting Unit milliseconds insufficient for a `>500` threshold? State the proper transformation order.

**Question 4:** After Extract fields, you enabled Replace all fields and the Time series panel lost its lines. What will you inspect with Inspect, and why does the Time field matter?

**Question 5:** You filtered rows `status_code >= 500` before computing error rate. If you use only the remaining rows as the denominator, is the result wrong? Explain with an example of 100 responses having 5 errors.

**Question 6:** Loki shows 500 log lines with `status_code=503`, while Prometheus measures 80 HTTP 5xx requests. Why can you not conclude one side is definitely wrong from those two numbers alone? List at least three factors to check.

**Key takeaway:** **Extract fields brings existing structure out of strings into presentable fields**, without replacing denominator definitions, backend filtering, type verification, completeness checks, or data security. Choose JSON, key–value, or regex based on real schemas, inspect outputs after every transformation, and always cross-check against source data before trusting a table or chart.
