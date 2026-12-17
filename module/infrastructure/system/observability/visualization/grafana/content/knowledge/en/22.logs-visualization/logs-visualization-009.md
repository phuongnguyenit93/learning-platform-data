# Linking Trace IDs or Request IDs in Logs

A user reports that checkout returned an error on request `req-8f31`. In Loki, an on-call engineer finds the log:

```json
{
  "timestamp": "2026-12-08T06:25:31.482Z",
  "level": "ERROR",
  "service_name": "checkout",
  "environment": "prod",
  "message": "inventory lookup timed out",
  "request_id": "req-8f31",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

The three identifiers near the end do not share the same meaning:

- `request_id` is a request code issued by the application or gateway to look up one request under the system's contract.
- `trace_id` identifies the **entire distributed trace** of an operation spanning multiple services.
- `span_id` identifies **one specific span** inside the trace, such as the inventory call from checkout.

If Grafana constructs a link from `trace_id` to Tempo, the responder can open the trace and see which services the request traversed, which span was slow, and where the failure occurred. If only `request_id` is present, they can still find related logs with LogQL or open the corresponding request lookup system. **Never substitute a request ID for a trace ID merely because both are identifier strings.**

This lesson belongs to the **Logs Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. This lesson focuses on **standardizing, extracting, and linking trace IDs or request IDs in logs**, enabling cross-signal investigation while preserving accurate identifier semantics.

After this lesson, you will be able to:

- Distinguish `trace_id`, `span_id`, `request_id`, `correlation_id`, and business IDs.
- Understand how W3C Trace Context and OpenTelemetry propagate trace context across services, and why logs must record the matching IDs.
- Distinguish Loki **stream labels**, **structured metadata**, and **parsed fields**; avoid promoting high-cardinality trace/request IDs into indexed labels.
- Use LogQL `json`, `logfmt`, `pattern`, or `regexp` to locate IDs inside log lines.
- Configure **Loki derived fields** to extract `trace_id` and create internal links to Tempo or external links to request lookup systems.
- Configure **Tempo trace-to-logs** to open corresponding logs from a span, understanding tag mapping, time shifts, and custom LogQL queries.
- Diagnose missing links, bad regex captures, traces opening to empty results, wrong tenant/UID, or sampled/expired data.
- Design a lab with control data to verify bidirectional linking between Loki and Tempo.

## 1. Identifiers in Logs: All Are IDs, Yet None Mean the Same Thing

### 1.1. Trace ID

**Trace ID** identifies one distributed trace—the set of spans belonging to the same logical operation. A trace can traverse an API gateway, checkout, inventory, payment, and database clients. Spans in the trace share the same Trace ID.

Example:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
```

Trace ID is useful when needing to:

- Open the entire trace in Tempo.
- Find logs belonging to the same trace across services.
- Group spans and logs for a cross-service request.
- Investigate a failed/slow request captured by tracing.

### 1.2. Span ID

**Span ID** identifies a single operation/span within a trace. For instance, a checkout trace contains:

| Service | Span | Trace ID | Span ID |
| --- | --- | --- | --- |
| gateway | HTTP server request | T1 | S1 |
| checkout | HTTP server request | T1 | S2 |
| inventory | HTTP client call | T1 | S3 |
| inventory | Database query | T1 | S4 |

All share Trace ID `T1`, while each span has its own Span ID. If a log records only Span ID without Trace ID, opening the **entire trace** becomes difficult or lacks full identification; under the OpenTelemetry model, whenever Span ID is present, Trace ID should also be present.

One trace can have multiple spans, and one span can emit multiple log lines. Thus, linking by Trace ID usually takes users to the **entire trace**, while filtering by Span ID narrows down to a single span if logs actually record Span ID.

### 1.3. Request ID

**Request ID** is an identifier assigned by the application, gateway, load balancer, or middleware to identify a request within a system-defined scope.

Example:

```text
request_id = req-8f31
```

A Request ID may:

- Exist only inside a single service.
- Be generated at the gateway and forwarded across downstream services.
- Be regenerated when a proxy retries.
- Be unique only within one day, tenant, or subsystem.
- Represent an HTTP attempt, a business operation, or a transaction—depending on the application contract.

Therefore, **Request ID is not automatically equivalent to Trace ID**. One Request ID may map to one trace, multiple traces due to retries, or zero traces if instrumentation/sampling did not capture one.

### 1.4. Correlation ID and Business Identifiers

`correlation_id`, `transaction_id`, `order_id`, `payment_id`, and `customer_id` usually group logs or business transactions. They are not automatically trace IDs:

| Identifier | Common Scope | Used For |
| --- | --- | --- |
| `trace_id` | One distributed trace | Opening Tempo, linking spans/logs |
| `span_id` | One span inside a trace | Narrowing to one operation |
| `request_id` | One request/attempt per app | Searching logs and request outcomes |
| `correlation_id` | A chain of related activities | Grouping multiple requests/events |
| `transaction_id` | One business transaction | Locating transaction steps |
| `order_id` | One order | Investigating order lifecycle |
| `user_id` | One user | Investigating by user per authorized permissions |

One order can spawn multiple requests and multiple traces. Putting `order_id` into a field named `trace_id` can cause Grafana to generate broken Tempo links or open the wrong object. **Field names and ID contracts must reflect their true meaning.**

### 1.5. Decision Table: Which ID to Use?

| Goal | Preferred Identifier | Suitable Target |
| --- | --- | --- |
| Open full distributed request | Trace ID | Tempo |
| Inspect a single span | Trace ID + Span ID | Tempo span detail/filter |
| Find all logs of one HTTP request | Request ID if propagated end-to-end | Loki / log system |
| Trace steps of a business workflow | Correlation/transaction ID | Loki or business system |
| Open an order/payment record | Order/payment ID | Access-controlled business page |

## 2. How Is Trace Context Propagated Across Services?

### 2.1. W3C Trace Context and `traceparent`

A standard format for propagating context over HTTP is **W3C Trace Context**. Header `traceparent` version `00` has this structure:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                │
│  │                                │                └─ trace-flags
│  │                                └────────────────── parent-id
│  └─────────────────────────────────────────────────── trace-id
└────────────────────────────────────────────────────── version
```

In version `00`:

- `trace-id`: 32 lowercase hex characters (16 bytes), must not be all zeros.
- `parent-id`: 16 lowercase hex characters (8 bytes), must not be all zeros.
- `trace-flags`: 2 hex characters; the sampled bit is carried in these flags.
- The header also begins with the version.

`parent-id` corresponds to the caller span's identifier in the propagated context. It is not a business request ID.

### 2.2. Flow Across Gateway and Downstreams

```mermaid
flowchart LR
    U["Client"] --> G["API Gateway"]
    G --> C["checkout"]
    C --> I["inventory"]
    C --> P["payment"]
    G -. "traceparent" .-> C
    C -. "traceparent" .-> I
    C -. "traceparent" .-> P
    G --> LG["Loki logs"]
    C --> LC["Loki logs"]
    I --> LI["Loki logs"]
    P --> LP["Loki logs"]
    G --> T["Tempo trace"]
    C --> T
    I --> T
    P --> T
```

When instrumentation propagates context properly:

1. Gateway receives the request and creates or accepts trace context.
2. Gateway creates a server span and forwards context to checkout.
3. Checkout creates child or linked spans as appropriate, then propagates context to inventory/payment.
4. Each service writes logs containing `trace_id` and `span_id` from the active context.
5. The tracing pipeline ships spans to Tempo; the log pipeline ships logs to Loki.
6. Grafana uses the shared ID to navigate between log lines and traces.

If a service drops context propagation, traces split into disconnected traces; downstream logs will not share the upstream Trace ID. **Broken propagation cannot be repaired with a regex in Grafana**—fix the instrumentation/middleware or propagator config.

### 2.3. Sampling and Trace Not Found

An application may log `trace_id` while the corresponding trace does not exist in Tempo because:

- Head/tail sampling decided not to keep the trace.
- The Exporter or Collector failed to deliver the trace.
- Tempo retention already expired the trace.
- The trace was sent to a different tenant/data source.
- The ID in logs was truncated, wrong-cased, or captured incorrectly by regex.
- A downstream service started a fresh trace due to broken propagation.

A derived field **only constructs a link to the extracted value**; it does not create a trace in Tempo. A link appearing while the destination finds no trace can legitimately occur.

## 3. Standardizing Logs So IDs Can Be Found and Linked

Grafana cannot guess which string is a Trace ID, request ID, or order ID unless the log source provides clear structure. Before configuring links, align on **field names, data types, formats, storage locations, and propagation rules**.

### 3.1. Recommended JSON Log Format

```json
{
  "timestamp": "2026-12-08T06:25:31.482Z",
  "severity": "ERROR",
  "service_name": "checkout",
  "environment": "prod",
  "message": "inventory lookup timed out",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-8f31",
  "correlation_id": "order-flow-73c2",
  "http_method": "GET",
  "http_route": "/api/orders/{id}",
  "http_status_code": 504
}
```

Principles:

- Use consistent names like `trace_id` and `span_id`; do not alternate `traceID`, `TraceId`, `tid` without a compatibility reason.
- Emit trace/span IDs as **hex strings** matching your tracing system; never truncate them just to shorten logs.
- Log request IDs according to their exact scope and origin; if retries exist, clarify request vs. attempt semantics.
- Record `service_name`, `environment`, `namespace`, or `cluster` to scope log sources.
- Keep event timestamps and explicit timezone formatting, ideally UTC.
- Never log access tokens, session cookies, passwords, or sensitive payloads solely for correlation convenience.

### 3.2. Logfmt Can Also Carry IDs

Example:

```text
ts=2026-12-08T06:25:31.482Z level=error service_name=checkout
environment=prod message="inventory lookup timed out"
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7 request_id=req-8f31
```

With logfmt, parsers extract key/value pairs into parsed fields at query time. Preserve proper escaping for messages containing spaces or special characters.

### 3.3. Text Logs Can Be Extracted with Regex

Example:

```text
2026-12-08T06:25:31.482Z ERROR checkout
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
request_id=req-8f31 inventory lookup timed out
```

Free-form text formats are fragile when field order shifts or message bodies contain key-like text. When you control instrumentation, prefer **structured logs** with a stable schema. Regex is a compatibility bridge when formats cannot be changed immediately.

### 3.4. OpenTelemetry Log Fields

In OpenTelemetry's log model, `TraceId` and `SpanId` are dedicated context fields on the log record; records also carry timestamp, observed timestamp, severity, body, resource, and attributes. When serialized to non-OTLP formats, hex-encoded `trace_id`, `span_id`, and `trace_flags` are recommended.

A log record can carry:

| Field | Meaning |
| --- | --- |
| `Timestamp` | Time the event occurred at source |
| `ObservedTimestamp` | Time the collection system observed the event |
| `TraceId` | Related trace |
| `SpanId` | Related span |
| `TraceFlags` | Trace context flags |
| `Body` | Log content |
| `Resource` | Service/host/container producing the log |
| `Attributes` | Additional attributes such as request ID or route |

`request_id` is typically an application-set attribute; it is not automatically inferred from `TraceId`. When using Collector or Alloy to forward OTLP logs to Loki, verify exact field names and locations after pipeline processing.

## 4. Loki: Labels, Structured Metadata, and Parsed Fields

One of the most critical design decisions when storing IDs is **do not turn high-cardinality values into Loki stream labels**.

### 4.1. Stream Labels

Loki organizes logs into streams keyed by label key/value pairs. Labels with finite, stable value sets frequently used for filtering are good choices:

```text
{service_name="checkout", environment="prod", cluster="ap-southeast-1", namespace="orders"}
```

These values describe the log's origin/context and have relatively low cardinality compared to individual requests.

### 4.2. Why Not Make Trace ID or Request ID Indexed Labels?

If every request has its own Trace ID and it becomes a label, every ID can spawn a distinct stream. Consequences:

- Stream count skyrockets.
- Index and ingestion consume excessive resources.
- Queries slow down, bloat memory, or hit limits.
- Per-event changing labels defeat Loki's long-lived stream design.

**Do not use these fields as stream labels by default:**

- `trace_id`, `span_id`.
- `request_id`, `correlation_id`.
- `order_id`, `customer_id`, `session_id`.
- Timestamps, IPs, or values nearly unique per event.

If a specialized use case calls for a label, evaluate cardinality and Loki limits against real numbers; never treat it as a safe default.

### 4.3. Structured Metadata

**Structured metadata** lets you attach key/value pairs to a log entry without creating a new stream and without embedding the value in the text line. This fits high-cardinality metadata that still requires frequent filtering/searching, such as `trace_id`, `span_id`, `pod`, `process_id`, or `request_id`.

Example log stream labels:

```text
{service_name="checkout", environment="prod"}
```

and structured metadata:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
span_id  = 00f067aa0ba902b7
request_id = req-8f31
pod = checkout-7d9f8
```

In LogQL, structured metadata can be filtered in the pipeline after the stream selector:

```logql
{service_name="checkout", environment="prod"}
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Important compatibility requirement: structured metadata depends on Loki config/schema. Loki docs specify support with chunk format V4, schema version 13+, and TSDB index; legacy BoltDB Shipper backends do not support it. **Verify your cluster's version/schema and `allow_structured_metadata` before designing pipelines around it.**

### 4.4. Parsed Fields

**Parsed fields** are extracted at query time from log content using parsers such as `json`, `logfmt`, `pattern`, or `regexp`. They require no extra indexed labels and suit ad-hoc filtering or data not yet promoted to structured metadata.

JSON example:

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Logfmt example:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | request_id="req-8f31"
```

Text example with regex parser:

```logql
{service_name="checkout", environment="prod"}
  | regexp "trace_id=(?P<trace_id>[0-9a-fA-F]{32})"
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Prefer `json` or `logfmt` parsers for their respective formats; `pattern` is often easier to write and faster than regex for structured text. Complex regexes across huge log volumes can hurt performance.

### 4.5. Comparing Three Storage Locations for IDs

| Storage Location | Creates Stream Label? | Use When | Limitations |
| --- | --- | --- | --- |
| Indexed label | Yes | Slow-changing, low-cardinality values like service/environment | Unsuitable for unique Trace ID/Request ID |
| Structured metadata | Does not create new streams | High-cardinality IDs/metadata filtered frequently | Depends on Loki schema/config and ingest pipeline |
| Parsed field | No; extracted at query time | Ad-hoc queries, existing JSON/logfmt/text logs | Parser costs CPU/query time; field must exist in log line |

A field can appear in multiple forms depending on the pipeline. **Never assume `trace_id` is an indexed label simply because it shows up as a field in Log details**; determine whether it is a label, structured metadata, or parsed field.

## 5. Finding Trace IDs and Request IDs with LogQL

### 5.1. Searching by Trace ID in JSON Logs

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

### 5.2. Searching by Request ID in JSON Logs

```logql
{service_name="checkout", environment="prod"}
  | json
  | request_id="req-8f31"
```

### 5.3. Searching by Trace ID in Logfmt

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

### 5.4. Searching by Request ID in Text Logs

```logql
{service_name="checkout", environment="prod"}
  |= "req-8f31"
```

This searches for a substring anywhere in the log line; it could match message prose outside the `request_id` field. When formatting is stable, parsing and filtering the specific field is more accurate.

### 5.5. Bounding Results by Time

Always set a tight investigation time range to avoid unnecessary scanning. A request logged at 06:25:31 UTC might use:

```text
From: 2026-12-08T06:20:00Z
To:   2026-12-08T06:30:00Z
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
Request ID: req-8f31
```

This is an example interval. If logs arrive late, compare event timestamp against observed/ingest timestamp and widen the range deliberately. Do not jump to multi-day time ranges before trying service/environment selectors and ID filters.

## 6. Grafana Loki Derived Fields: Linking from Logs to Tempo

**Derived fields** in the Loki data source extract a value from a log line or match a label key, then create a link from that value to another data source. The most common case is **extracting a Trace ID and opening the corresponding trace in Tempo**.

### 6.1. Configuring a Derived Field for Trace ID

On a Grafana instance where you have data source edit permissions:

1. Open **Connections → Data sources** and pick the Loki data source for the target environment.
2. Expand **Additional settings → Derived fields**.
3. Click **Add** to add a derived field.
4. Set **Name** to `TraceID` or a consistent name per team convention.
5. Select **Type = Regex in log line** if Trace ID sits inside log content.
6. Enter a regex with **one capture group** capturing only the Trace ID.
7. Enable **Internal link**.
8. Pick the target Tempo data source.
9. In **Query**, enter `${__value.raw}` verbatim to pass the extracted value to the target datasource.
10. Save and use **Show example log message** to test the regex against a sanitized real log line.
11. Click **Save & test** if available in the UI; then open Explore Loki and verify the link in log details.

Configuration template:

```text
Name: TraceID
Type: Regex in log line
Regex: trace_id=([0-9a-fA-F]{32})
Internal link: On
Data source: Tempo - production
Query: ${__value.raw}
```

`${__value.raw}` must be entered as the **actual configuration value**, not merely as a documentation placeholder. It forwards the derived field's value into the target data source's trace query. The trace must be ingested in Tempo and the ID must be valid; derived fields do not synthesize new traces.

### 6.2. Regex Must Have an Exact Capture Group

Grafana uses the **first capture group** as the derived field value when Type is Regex in log line. These patterns illustrate different formats:

| Log Format | Illustrative Regex |
| --- | --- |
| `trace_id=4bf92f...` | `trace_id=([0-9a-fA-F]{32})` |
| `traceID=4bf92f...` | `traceID=([0-9a-fA-F]{32})` |
| JSON `"trace_id":"4bf92f..."` | `"trace_id":"([0-9a-fA-F]{32})"` |
| JSON `"traceId":"4bf92f..."` | `"traceId":"([0-9a-fA-F]{32})"` |
| `request_id=req-8f31` | `request_id=([A-Za-z0-9._-]+)` |

Regexes in the table assume **exact log formatting**. If JSON contains whitespace between key, colon, and value, adjust the regex to match actual formatting or use JSON parsing/structured metadata. Never write a loose regex like `(\w+)` hoping it always grabs the ID; it could match `ERROR`, service names, or message words.

Example log:

```text
level=error trace_id=4bf92f3577b34da6a3ce929d0e0e4736
request_id=req-8f31 message="inventory lookup timed out"
```

Regex `trace_id=([0-9a-fA-F]{32})` captures **32 hex characters** after `trace_id=`. If your system uses another trace ID format, adjust the pattern and verify against the tracing backend.

### 6.3. Each Format May Need Its Own Derived Field

If some services log `trace_id`, others log `traceID`, and legacy services log `traceId`, a single regex may not safely cover every format. Grafana docs recommend adding **a separate derived field entry per field name/format** when applications use mixed naming.

Example:

| Derived Field Name | Regex |
| --- | --- |
| `TraceID_snake` | `trace_id=([0-9a-fA-F]{32})` |
| `TraceID_camel` | `traceId=([0-9a-fA-F]{32})` |
| `TraceID_caps` | `traceID=([0-9a-fA-F]{32})` |

Better yet, standardize instrumentation so all logs share one schema instead of maintaining multiple regexes long-term. Do not create duplicate derived fields with identical names casually if users cannot distinguish their source.

### 6.4. Using Type = Label When the ID Lives in Labels/Metadata

If Trace ID is already a label key, structured metadata, or parsed field returned in log details, you can select **Type = Label**. In this mode, the **Label** field is a regex matching the **label key name**, not the trace ID value.

Example:

```text
Name: TraceID
Type: Label
Label: trace[_]?id
Internal link: On
Data source: Tempo
Query: ${__value.raw}
```

Pattern `trace[_]?id` matches keys `trace_id` or `traceid` per regex rules. Verify the exact field/label name in Log details. Derived field Type = Label matches indexed, parsed, or structured metadata labels returned in results; it does not turn a high-cardinality value into a stream label.

**Do not confuse:**

- Type = Regex in log line: regex runs against **log line content** and uses the capture group.
- Type = Label: regex matches **key names** among available labels/fields.

### 6.5. A Derived Field Produces One Value per Log Line

One derived field extracts **one value per log line**. Do not try to combine multiple capture groups or multiple labels inside a single derived field into one composite ID. If both `trace_id` and `span_id` are needed, define separate fields or an appropriate query/data link structure.

Example log:

```text
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
```

Create a `TraceID` derived field for trace ID and, if needed, a separate `SpanID` field. **Internal links to Tempo** normally use Trace ID to open the trace; a standalone Span ID is insufficient to identify the full trace.

### 6.6. Debugging Regex with Example Logs

Inside Derived fields, use **Show example log message** (if supported by your UI/version):

1. Paste a sample log line stripped of secrets and personal data.
2. Inspect which field value is extracted.
3. Confirm the value has all 32 hex chars (for W3C trace ID version 00).
4. Test a log line without a Trace ID; no link should be created from arbitrary words.
5. Test a log line with a request ID but no trace ID; the TraceID field must stay empty.
6. Save the config and verify the link from a log line with a real trace in Tempo.

Complex regexes over large log volumes can hurt performance when Grafana renders results. Prefer short, specific patterns; use parsers/structured metadata whenever possible.

## 7. Request ID: Where to Link Without a Trace ID?

A request ID can be very helpful even without tracing. However, **the link destination must understand request IDs**.

### 7.1. Searching Request ID in Loki

If request ID resides in JSON logs:

```logql
{service_name="checkout", environment="prod"}
  | json
  | request_id="req-8f31"
```

If it resides in structured metadata:

```logql
{service_name="checkout", environment="prod"}
  | request_id="req-8f31"
```

If it resides in logfmt:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | request_id="req-8f31"
```

### 7.2. Creating an External Link for Request ID

If your request-management system has a lookup UI, a derived field can build an **external link** to that URL when users open log details. Illustrative URL:

```text
https://request-console.example.test/requests/${__value.raw}
```

This is a **placeholder address**, not a real endpoint. Use only when the team owning the request console confirms the URL, permissions, and ID encoding rules. Do not wire `request_id` into an internal Tempo link if Tempo only looks up by Trace ID.

### 7.3. A Request ID May Map to Multiple Traces

In a retrying system:

```text
request_id = req-8f31
  ├─ attempt 1 → trace_id = T1 (timeout)
  ├─ attempt 2 → trace_id = T2 (retry)
  └─ attempt 3 → trace_id = T3 (success)
```

If one request ID spans multiple attempts, linking one request ID to **a single Trace ID** can hide retry history. In that case:

- Search all logs by request ID in Loki.
- Inspect all Trace IDs appearing across those log lines.
- Open each trace or an authorized request/attempt summary page.
- Document clearly whether request ID is operation-level or attempt-level.

If your backend has a correlation service mapping request IDs to traces, link to that service rather than assuming Tempo supports direct lookup by request ID.

### 7.4. Keep Sensitive IDs Out of URLs

Request ID/trace ID are usually not credentials, yet they can relate to customer activity. URLs can appear in browser history, reverse-proxy logs, screenshots, or tickets. If an ID could disclose information:

- Share links only within authorized scopes.
- Never place access tokens, session IDs, or customer secrets in URLs.
- Keep sensitive IDs/metadata out of dashboard descriptions and annotations.
- Enforce authentication/authorization at the target system; a link is not access control.
- Prefer internal links or lookup portals equipped with access enforcement.

## 8. Tempo Trace-to-Logs: Opening Related Logs from a Span

Derived fields on Loki handle the **log → trace** direction. To open corresponding logs from a Tempo span, configure **Trace to logs** on the Tempo data source. These are the two halves of bidirectional linking.

### 8.1. Two Datasources Serve Opposite Directions

| Configuration Location | Role |
|---|---|
| **Tempo data source → Trace to logs** | Specifies which Loki datasource is queried when a user selects a span, plus time shifts, tag mapping, Trace ID/Span ID filtering, or custom queries |
| **Loki data source → Derived fields** | Extracts Trace ID from log lines/fields and builds a link to Tempo |

Configuring only Tempo without Loki derived fields leaves the **log → trace** link missing. Configuring only Loki without Tempo trace-to-logs prevents **span → logs** from working as expected. For bidirectional correlation, **configure both sides pointing to the exact matching datasources**.

### 8.2. Configuring Trace to Logs on the Tempo Data Source

With datasource edit permissions in Grafana:

1. Open **Connections → Data sources** and select the Tempo datasource.
2. Locate **Trace to logs**.
3. Pick the target Loki datasource.
4. Set **Span start time shift** and **Span end time shift** to pad the log query window around the span.
5. Add **Tags** mapping span attributes to exact Loki label names.
6. Enable **Filter by trace ID** to fetch logs for the entire trace.
7. Enable **Filter by span ID** only if logs record Span ID and span-level filtering is wanted.
8. If needed, enable **Use custom query** and write LogQL matching your real schema.
9. Click **Save & test** if shown in your version, then open a trace with known logs to verify.

### 8.3. Time Shifts: Logs May Fall Slightly Outside Span Bounds

Span timestamps have millisecond precision, yet applications may emit logs slightly before or after span start/end boundaries. With both start/end shifts at 0, log queries can miss boundary lines.

A common starting point in Grafana documentation:

```text
Span start time shift: -2s
Span end time shift:    2s
```

For batch/slow operations, test a wider pad such as 5s depending on semantics and log volume. Do not set overly wide shifts without considering performance and unrelated noise. **Time shifts only widen the time range**; they do not replace filtering by service, environment, and trace ID.

### 8.4. Tags Must Map to Exact Loki Label Names

Suppose a span has attributes:

```text
service.name = checkout
deployment.environment.name = prod
k8s.namespace.name = orders
```

And Loki streams have labels:

```text
service_name="checkout"
environment="prod"
namespace="orders"
```

Mapping could be:

| Span Attribute | Loki Label Name |
| --- | --- |
| `service.name` | `service_name` |
| `deployment.environment.name` | `environment` |
| `k8s.namespace.name` | `namespace` |

**Loki label names must match exactly** what exists in Loki. If the span attribute exists yet the mapped key has a typo, the “Logs for this span” link may vanish or return empty with no obvious error.

Use **low-cardinality** tags such as service name, namespace, and cluster to select streams. Never map Trace ID as a stream label merely to filter by trace; Trace ID belongs in pipeline filters/structured metadata per Loki configuration.

### 8.5. Filter by Trace ID vs. Filter by Span ID

| Option | Meaning | Prerequisite |
| --- | --- | --- |
| **Filter by trace ID** | Fetches logs sharing the Trace ID, typically covering the whole trace | App logs Trace ID in body/metadata and Loki query filters that field |
| **Filter by span ID** | Narrows logs to a single specific span | Log records include Span ID and query filters the right field |

Important detail: clicking **Logs for this span** with Filter by trace ID enabled generally returns **all logs across the whole trace**, not just the clicked span. This is intentional to show full request context. To isolate a single span's logs, enable Filter by span ID when supported by schema or write a custom query filtering `span_id`.

If the application does not inject Trace ID into logs, correlation may fall back to **time-range filtering** alone. Results can then include logs from unrelated concurrent requests on the same service; never assume those belong to the exact trace merely due to timestamp proximity.

### 8.6. Custom Query with Loki

When auto-generated queries do not fit your schema, enable **Use custom query**. A sample LogQL template using generated tag filters and trace ID:

```logql
{${__tags}} | logfmt | trace_id="${__trace.traceId}"
```

Here:

- `${__tags}` inserts tag filters mapped from the span.
- `${__trace.traceId}` supplies the Trace ID of the trace being viewed.
- `logfmt` parses key/value log lines.
- `trace_id` is filtered after the pipeline parser, without becoming a stream label.

If Trace ID resides in JSON, use the JSON parser:

```logql
{${__tags}} | json | trace_id="${__trace.traceId}"
```

If `trace_id` is structured metadata, filter directly after the selector:

```logql
{${__tags}} | trace_id="${__trace.traceId}"
```

These variables belong to the **Trace to logs custom query context**, not generic syntax to paste directly into arbitrary Explore queries. Check supported variables in your version's editor. Enabling Use custom query may disable the Filter by trace ID/Span ID toggles since the custom query takes over filtering.

### 8.7. Choosing Trace vs. Span Filtering

**Use Filter by trace ID** when:

- You want logs across gateway, checkout, inventory, and payment for the same request.
- Log lines carry `trace_id` end-to-end.
- Responders need broad context across the entire request.

**Use Filter by span ID / custom query** when:

- You need to isolate logs of a single operation.
- Instrumentation injects accurate `span_id` context.
- A single trace produces huge log volume and responders need to narrow down.

If many logs lack Trace ID or Span ID, widening time ranges only returns more candidates; it cannot fabricate accurate correlation. Improve instrumentation when precision is required.

## 9. Reading and Using Links in Grafana Explore

### 9.1. Inspecting Log Details

After running LogQL in Explore:

1. Select the right Loki datasource and time range.
2. Run a selector by service/environment to narrow scope.
3. Open a log line containing a real Trace ID.
4. Inspect **log details** and the field groups returned by the datasource: indexed labels, structured metadata, parsed fields.
5. Confirm `trace_id` or derived field `TraceID` holds the exact expected value.
6. Click the internal link to Tempo if it appears.
7. Verify trace details display the matching Trace ID, tenant, and timestamp.

Derived field links typically appear **inside log details**. Do not assume every visualization or log row layout shows them in the identical spot. Depending on UI/version, an inline trace preview may appear when a log line has a trace link.

### 9.2. Opening the Right Target Datasource

A link can open Tempo yet still show no trace because:

- The target datasource UID points to lab Tempo while logs are from production.
- The trace lives in another tenant.
- The trace expired retention or was never ingested.
- Regex captured a request ID or span ID instead of Trace ID.
- Trace ID was truncated, prefixed/suffixed, or reformatted.

Verify the Tempo datasource UID, tenant/auth, and extracted Trace ID. **Datasource names can look identical across environments; the UID is the stable reference links rely on.**

### 9.3. Internal Links vs. External Links

| Link Type | Target | Usage |
| --- | --- | --- |
| **Internal link** | Another datasource inside Grafana, e.g., Tempo | Pick target datasource and pass value via `${__value.raw}` |
| **External link** | Request console, ticket, or business portal | URL verified by owning team, safely inserting encoded ID |

Internal links avoid manually assembling Tempo URLs when the datasource supports query links. External links require proper URL schema, encoding, and authorization. Never build uncontrolled external URLs passing log values to arbitrary hostnames.

### 9.4. Trace IDs in Metric Exemplars

Some systems also attach Trace IDs to **Prometheus exemplars**. With exemplar support and datasource linking configured, users can jump from a metric data point straight to a trace. This is a distinct correlation path from Loki derived fields:

- Logs → traces: Loki derived fields.
- Traces → logs: Tempo Trace to logs.
- Metrics → traces: exemplars/correlations on metrics datasources.

Do not add Trace ID as a Prometheus label on every sample; that creates extreme cardinality. Use exemplars/correlations instead of turning unique IDs into metric labels.

## 10. Ensuring Correlation Does Not Leak Data or Bypass Permissions

### 10.1. Trace IDs Are Not Credentials, Yet Logs Can Still Be Sensitive

Standard Trace IDs are random identifiers, not auth tokens. Still, a link can lead viewers to logs containing customer info, internal URLs, app errors, or sensitive payloads.

- Loki and Tempo read access must be enforced at the datasource/backend.
- Links never grant permissions; users must still authenticate and be authorized at the destination.
- Never log access tokens, session cookies, API keys, or passwords merely for easier searching.
- Do not put personal data or customer IDs into URLs if policy prohibits it.
- Do not share trace links outside authorized teams simply because the URL loads in your browser.

### 10.2. Tenant and Environment Must Match

In multi-tenant Loki/Tempo, preserve the corresponding tenant context. A trace ID might not be globally unique across an entire organization or might not exist in the current tenant. Never strip tenant filters “to peek elsewhere” without authorization.

Document clearly:

```text
Loki source: loki-prod / tenant=orders-prod
Tempo target: tempo-prod / tenant=orders-prod
service_name: checkout
environment: prod
trace_id: [ID extracted from log]
```

This is a documentation note, not an auth config. Never embed tenant secrets or auth headers in derived field URLs.

### 10.3. Request IDs Can Be Sensitive Data

Request IDs are normally non-secret, yet poor application design sometimes embeds order codes, account identifiers, or unsafe tokens inside them. Keep IDs opaque, unpredictable, and free of PII. If a request ID reveals user/transaction identity, external links require strict access controls and auditing.

### 10.4. Regexes and URLs Must Not Become Injection Vectors

Log content is untrusted input that may contain client-controlled characters. Never use derived fields to:

- Construct arbitrary hostnames or paths directly from log lines.
- Inject raw log content into query URLs without encoding/validation.
- Splice untrusted fields into SQL/LogQL/API bodies as query fragments.
- Bypass tenant/environment restrictions simply because a field value looks syntactically valid.

Extract only **schema-constrained identifiers**, validate format, and target pre-configured datasources/hostnames.

### 10.5. Provisioned Datasources and Stable UIDs

If Loki/Tempo datasources are managed via provisioning, the UI may lock Derived fields or Trace to logs settings. In that case, update the **provisioning source of truth** per team workflow rather than trying to override via UI.

Assign **explicit, stable UIDs** to Loki and Tempo datasources. If a datasource omits an explicit UID, Grafana may derive one from its name; renaming the datasource can change the UID and break derived fields/correlations pointing to the old UID.

After provisioning:

1. Verify Loki derived fields still point to the right Tempo UID.
2. Verify Tempo Trace to logs still points to the right Loki UID.
3. Reload dashboards and test a log line with a real trace.
4. Test a trace span with real logs.
5. Verify permissions and tenants on both sides.

## 11. Troubleshooting Trace ID / Request ID Linking

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| TraceID field missing in log details | Regex mismatch, wrong field name, or ID absent from log line | Use Show example log message and inspect actual fields |
| Derived field shows no link | Empty capture group, wrong Type, or Internal link off | Check Type, regex, target datasource, and Query |
| Regex captures `ERROR` instead of ID | Overly broad pattern, wrong capture group | Constrain pattern to 32 hex chars for W3C Trace ID |
| Only some services show links | Services use differing field names/formats | Standardize schema or add separate derived fields |
| Link opens Tempo with no trace | Trace not ingested/sampled/past retention, wrong tenant, or wrong ID | Search ID directly in Tempo and verify datasource UID |
| Link opens wrong trace | Regex captured request ID or another hex string | Compare extracted value against Trace ID in log and trace |
| Link from request ID finds no trace | Request ID is not a Trace ID | Search request ID in Loki/request console; find matching Trace ID |
| Link opens trace without selecting span | Passed only Trace ID without span ID context | Use trace detail or span-aware link/correlation |
| Tempo lacks `Logs for this span` | Unconfigured Loki, wrong tag mapping, or span missing tags | Check Tempo Trace to logs and span attributes |
| `Logs for this span` returns too many lines | Filter by trace ID pulls entire trace | Enable span ID filter if logs carry span ID or use custom query |
| `Logs for this span` filters only by time | Logs lack trace ID or filter disabled | Verify instrumentation and trace ID field |
| Link misses logs near span edges | Start/end time shifts = 0 or too tight | Try shifts like -2s/+2s and inspect time range |
| Tag mapping has no error yet query is empty | Loki label key differs from mapped span name | Compare exact stream selector labels |
| Custom query errors | Wrong context variable, wrong parser format, or invalid LogQL | Inspect query preview/editor and test equivalent LogQL in Explore |
| Using structured metadata yet selector misses | Metadata is not an indexed stream label | Place filter after `|` in pipeline, not inside `{}` |
| Queries slow after adding Trace ID labels | Cardinality exploded from unique IDs as stream labels | Review label design; move IDs to structured metadata/parsed fields |
| Derived field cannot be edited | Loki datasource is provisioned | Edit provisioning file/config as source of truth |
| Link breaks after renaming datasource | Target UID changed or config still points to old UID | Check actual UIDs in URL/settings/provisioning |
| Trace ID matches yet logs belong to another service | Wrong tag mapping/service scope or broken propagation | Check resource attributes, labels, and trace spans |
| Request ID returns multiple traces | Retries/multi-attempt or broad ID scope | Inspect attempt IDs, mappings, and application contract |
| Link fails on sampled-out logs | Trace not stored or log/trace sampling differs | Verify sampling policy and export pipeline |

### 11.1. Short Debugging Sequence

1. **Log source:** does the log line actually have `trace_id`/`request_id`?
2. **Field location:** indexed label, structured metadata, or parsed field?
3. **Extraction:** what exact ID does the regex/parser extract?
4. **Link config:** internal/external, target UID, and query macro accurate?
5. **Trace existence:** does Tempo contain the trace ID in that tenant and retention?
6. **Reverse link:** does Tempo Trace to logs have the right Loki datasource, tags, and time shifts?
7. **Scope:** do service, namespace, environment, and cluster match?
8. **Authorization:** does the user have read access to both datasources?
9. **Propagation:** do downstream spans share the trace context or spawn a new trace?
10. **Performance:** are query time range, label cardinality, and regex complexity reasonable?

Change **one variable at a time** and keep a sanitized sample log line to reproduce the issue.

## 12. Investigation Scenario: From Request ID to a Failing Trace

**Hypothetical scenario:** a customer reports request `req-8f31` timed out. Metric dashboards show checkout p95 latency spiking, yet the on-call engineer does not yet know which dependency is slow.

### 12.1. Starting from Request ID

The responder opens Explore Loki and searches:

```logql
{service_name="checkout", environment="prod"}
  | json
  | request_id="req-8f31"
```

Hypothetical output shows three log lines:

| Time UTC | Service | Request ID | Trace ID | Message |
| --- | --- | --- | --- | --- |
| 06:25:31.400 | gateway | req-8f31 | T1 | request accepted |
| 06:25:31.482 | checkout | req-8f31 | T1 | inventory lookup timed out |
| 06:25:31.490 | checkout | req-8f31 | T1 | response 504 |

Here all three log lines share Trace ID T1. If the system retried and produced T2/T3, keep all attempt mappings; never pick a single ID without understanding the request contract.

### 12.2. Opening Tempo via Derived Field

The responder opens log details for the checkout line, confirms derived field `TraceID` extracted T1 accurately, and clicks the internal link to Tempo. Inside the trace:

- Verify checkout service/resource and timestamp.
- Inspect the `inventory` client call span showing error status and abnormal duration.
- Inspect the checkout server span and parent/child relationships.
- Cross-check Span ID in logs if narrowing further.

If the link opens Tempo without finding trace T1, check tenant, sampling, and ingestion before blaming the regex.

### 12.3. Returning from Span to Logs

In Tempo, the responder clicks the `inventory` span and selects **Logs for this span**. Trace to logs has mapped:

```text
service.name → service_name
deployment.environment.name → environment
k8s.namespace.name → namespace
```

with start shift -2s, end shift +2s. The Loki query searches logs matching tag filters and Trace ID T1. When Filter by trace ID is enabled, results may include logs from gateway, checkout, and inventory; that is expected behavior.

### 12.4. Reconciling Request ID and Trace ID

In this example:

- Request ID `req-8f31` locates log lines for the application request.
- Trace ID T1 opens the full distributed trace.
- Inventory's Span ID pinpoints the slow operation.

If Request ID represents a logical operation across multiple attempts, inspect all matching Trace IDs to see which retry failed or succeeded. Never assume one request ID always maps to one trace.

### 12.5. Evidence-Based Conclusion

Valid statement: “Logs for request `req-8f31` carry Trace ID T1. Tempo trace T1 shows the inventory client call span errored/timed out during the matching window. Check inventory logs/metrics next to determine the downstream cause.”

Unproven claim: “Inventory definitely has a system-wide outage because one trace had a timeout span.” One trace is evidence for one request; metrics and broader independent evidence are required to assess blast radius.

## 13. Hands-On Lab: Configuring Bidirectional Linking Between Loki and Tempo

### Lab Goal and Prerequisites

In an authorized Grafana lab, build the flow:

**Log line with Trace ID → Loki derived field → Tempo trace**, and the reverse **Tempo span → Trace to logs → Loki logs**.

Also create a separate link for `request_id` to a request lookup portal if a mock console exists. If no mock console exists, verify searching request ID in Loki only; never call external unapproved APIs.

Prerequisites:

- Working lab Loki and Tempo datasources with edit permissions.
- A lab trace already ingested into Tempo.
- Logs carrying the same Trace ID ingested into Loki.
- Both sources share a consistent tenant/environment.
- If only sample data exists without actual ingestion, mark as **SIMULATED/NOT_VERIFIED**; never claim links work against a live backend.

### Sample Dataset

Sample Trace ID per W3C Trace Context version 00:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
span_id  = 00f067aa0ba902b7
request_id = req-8f31
```

A JSON log line:

```json
{
  "timestamp": "2026-12-08T06:25:31.482Z",
  "level": "ERROR",
  "service_name": "checkout",
  "environment": "lab",
  "message": "inventory lookup timed out",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-8f31"
}
```

This is **synthetic test data**, not production logs. The sample Trace ID only resolves if a trace with that exact ID is actually ingested into lab Tempo.

### Part A — Verify Instrumentation and Log Schema

1. Record Grafana version, Loki datasource UID, Tempo datasource UID, and lab tenant.
2. Confirm Loki and Tempo both connect cleanly; record Save & test results.
3. Confirm the lab trace exists in Tempo using the chosen Trace ID.
4. Open the trace and record Trace ID, one Span ID, service name, and start/end times.
5. Confirm the log line carries the exact same Trace ID and Span ID—not merely a request ID.
6. Confirm the request ID contract: request-level, attempt-level, or operation-level.
7. Check whether log fields are JSON, logfmt, or text; record exact field names and casing.
8. Confirm Loki stream labels use only low-cardinality dimensions such as service, environment, namespace, and cluster.
9. Confirm Trace ID/Span ID/Request ID live in the log body, parsed fields, or structured metadata rather than per-request stream labels.
10. If using structured metadata, confirm Loki schema/version/config support and verify metadata appears in query results.

### Part B — Create Link from Loki to Tempo

11. Open Loki datasource → Additional settings → Derived fields.
12. Add field `TraceID` with Type **Regex in log line** if the ID resides in log text.
13. Use regex `trace_id=([0-9a-fA-F]{32})` for matching logfmt/text formats.
14. If logs are single-line JSON, test an appropriate regex like `"trace_id":"([0-9a-fA-F]{32})"` or use Type Label if extracted/stored in metadata.
15. Enable **Internal link**, select the lab Tempo datasource, and enter `${__value.raw}` in Query.
16. Use **Show example log message** to test one log with a Trace ID and one without.
17. Confirm the capture group grabs exactly 32 hex chars, not `request_id`, `span_id`, or message prose.
18. Save the datasource; open Explore Loki in the matching time range.
19. Open log details and confirm the derived field/trace link appears.
20. Click the link and verify Tempo opens the right Trace ID in the right tenant.
21. If multiple services use different names like `trace_id`, `traceID`, `traceId`, add separate derived fields or standardize the schema; document the approach.

### Part C — Search Request ID Independently

22. Run a LogQL JSON query filtering by `request_id` and service/environment.
23. Verify logs sharing a request ID can map to one or multiple traces when retries occur.
24. If a mock request console exists, configure an external link using request ID per the confirmed URL contract.
25. Verify the URL carries no secrets/PII and users require authorization at the destination.
26. If no request console exists, mark the external link **NOT_VERIFIED** while still completing Loki query checks.

### Part D — Return from Tempo Span to Loki

27. Open Tempo datasource → Trace to logs and select the lab Loki datasource.
28. Set Span start time shift = `-2s`, Span end time shift = `2s` as initial test values.
29. Map span attribute `service.name` to Loki label `service_name`.
30. If applicable, map environment/namespace/cluster to exact actual labels; check spelling and case.
31. Enable **Filter by trace ID** and verify **Logs for this span** returns logs belonging to the trace.
32. Compare results with expectations: filter by trace ID may return logs across multiple spans/services in the same trace.
33. Test **Filter by span ID** only if real logs carry a `span_id` field.
34. If trace ID is structured metadata, test a custom query filter after the selector instead of putting the ID in the stream selector.
35. If enabling custom query, verify syntax and context variables in the editor; note that custom query may override automatic filter toggles.

### Part E — Test Failures and Verify Limits

36. Test a log containing request ID without a Trace ID; no Tempo link may be generated from the request ID.
37. Test a log containing a Trace ID absent from Tempo; the link may open Tempo yet return no trace.
38. Test a wrong field name/capture group; confirm the derived field disappears or extracts empty.
39. Test a trace in another tenant using authorized lab data; verify links cannot cross tenant boundaries.
40. If datasources are provisioned, inspect config/UID and confirm UI may be read-only; never edit outside the source of truth.
41. Confirm Loki/Tempo UIDs remain stable across provisioning; do not rely solely on datasource names.
42. Record query duration, log line count, and time shift impact; avoid opening unnecessarily wide ranges.
43. Verify log/trace sampling and retention; distinguish absent traces from misconfigured links.
44. Complete the results sheet below with PASS, FAIL, or NOT_VERIFIED.

### Results Sheet

| Item | Record |
| --- | --- |
| Grafana version | … |
| Loki datasource UID / tenant | … |
| Tempo datasource UID / tenant | … |
| Sample Trace ID and Span ID | … |
| Request ID and scope semantics | … |
| Log format and field names | … |
| ID stored in body/parsed field/structured metadata? | … |
| Indexed labels low-cardinality? | PASS / FAIL |
| Loki derived field regex/type | … |
| Capture group value accurate? | PASS / FAIL |
| Internal link target and Query | … |
| Log → Tempo opens right trace? | PASS / FAIL / NOT_VERIFIED |
| Tempo tags mapping → Loki labels | … |
| Start/end time shifts | … |
| Filter by trace ID / span ID | … |
| Span → logs opens right scope? | PASS / FAIL / NOT_VERIFIED |
| Request ID query / external link | … |
| Tenant/auth/permissions | PASS / FAIL |
| Sampling/retention/data freshness | … |
| Post-provisioning/UID check | PASS / FAIL / NOT_VERIFIED |
| Final result | PASS / FAIL / NOT_VERIFIED |

**Pass criteria:** learners accurately distinguish request ID, trace ID, and span ID; prove a log line carrying a valid Trace ID opens the corresponding trace; prove a span opens logs for the right service/time window; avoid turning high-cardinality IDs into Loki stream labels; and explicitly attribute missing traces caused by sampling/retention instead of blaming regexes.

## 14. Self-Check Questions

**1. How do Trace ID and Span ID differ?**  
Trace ID identifies the full distributed trace; Span ID identifies one span inside the trace. One trace contains multiple spans.

**2. Is Request ID always equal to Trace ID?**  
No. Request ID follows the application's contract; one request ID may correspond to one trace, multiple traces via retries, or zero traces.

**3. In W3C Trace Context version 00, how many hex characters does Trace ID have?**  
32 lowercase hex characters (16 bytes), and it cannot be all zeros.

**4. Is `traceparent` a request ID?**  
No. It is the trace context propagation header carrying version, trace-id, parent-id, and trace-flags.

**5. Why should Trace ID not be used as a Loki stream label?**  
Trace ID has extremely high cardinality; each value can create a separate stream, inflating index/stream counts and hurting performance.

**6. To filter Trace ID frequently in Loki, where should it be stored?**  
Structured metadata or inside the log line for query-time parsing, depending on schema/config and workload; not as indexed labels by default.

**7. Which value does Derived field Type = Regex in log line capture?**  
Grafana uses the **first capture group** in the regex as the derived field value.

**8. What does Derived field Type = Label match?**  
The regex matches label key/field key names, not the trace ID value.

**9. Which Query value does a Loki derived field internal link typically pass to Tempo?**  
`${__value.raw}` to forward the extracted value.

**10. If a request ID is not a Trace ID, should it be used as an internal Tempo query?**  
No, unless the tracing backend explicitly contracts to support that request ID. By default, search request IDs in Loki or open the request lookup portal.

**11. Why must both Loki derived fields and Tempo Trace to logs be configured?**  
Loki derived fields provide log → trace; Tempo Trace to logs provides span → logs. Bidirectional correlation requires configuring both sides.

**12. Does Filter by trace ID in Tempo Trace to logs return logs for only the selected span or the entire trace?**  
Typically **all logs across the entire trace** sharing that Trace ID. Narrowing to a single span requires a Span ID field and appropriate filter/custom query.

**13. Why might Trace to logs fail to display a link even when a span has a service name?**  
At least one configured tag must exist on the span and map to a valid Loki label key; otherwise, the link may not appear.

**14. Why are start time shift -2s and end time shift +2s needed?**  
Log timestamps can skew slightly relative to span boundaries; padding the window helps catch boundary logs. Tune to workload and volume.

**15. Does a link opening Tempo without finding a trace prove the regex is wrong?**  
No. The trace may not be ingested yet, may be sampled out, past retention, in another tenant/datasource UID, or the extracted ID may be wrong.

**16. Can one trace ID appear across logs of multiple services?**  
Yes. Trace ID is shared across spans of a distributed trace; services emit logs carrying the same Trace ID when context propagates cleanly.

**17. Can one request ID have multiple trace IDs?**  
Yes, for example when each retry starts a separate trace while the request ID spans the larger operation.

**18. If logs have a Trace ID yet downstream spans carry a different Trace ID, which regex should be fixed?**  
Check context propagation/instrumentation first. Regex only extracts what already exists in logs; it cannot stitch split traces together.

**19. Why keep datasource UIDs stable during provisioning?**  
Derived fields and correlations reference target datasources by UID; renaming a datasource can alter an auto-generated UID and break links.

**20. Can a log without a Trace ID be dismissed as unrelated to the request?**  
No. Instrumentation may not inject context, the log may come from a background job, or a pipeline/parser may have dropped the field. Inspect the source.

## 15. References and Version Limitations

Official references to verify configurations on your actual Grafana instance:

1. [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): bidirectional setup, time shifts, tag mapping, Filter by trace ID/Span ID, custom queries, and Loki derived fields.
2. [Grafana — Configure the Loki data source: Derived fields](https://grafana.com/docs/grafana/latest/datasources/loki/configure/): Regex/Label types, capture groups, internal/external links, `${__value.raw}`, and one-value-per-log-line limits.
3. [Grafana — Troubleshoot Tempo data source issues](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/): troubleshooting derived fields, trace links, tag mapping, and post-rename UIDs.
4. [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/): storing high-cardinality metadata and schema/index prerequisites.
5. [Grafana Loki — Cardinality](https://grafana.com/docs/loki/latest/get-started/labels/cardinality/): why Trace ID and Request ID are unsuitable as indexed labels.
6. [OpenTelemetry — Trace Context in non-OTLP Log Formats](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/): conventions for `trace_id`, `span_id`, `trace_flags`.
7. [W3C — Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, Trace ID, and parent ID formats.
8. [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): Timestamp, ObservedTimestamp, TraceId, SpanId, Body, Resource, and Attributes.

`/latest/` URLs may change as new Grafana versions ship. UI, APIs, datasource provisioning, and supported link types can vary across versions/plugins. Before deploying, verify **Grafana version, Loki schema/config, Tempo UID, tenant, and permissions** in your target environment.

## Takeaways

**Trace ID opens the full distributed trace; Span ID identifies one operation; Request ID follows the application's contract.** Record these identifiers in logs using a stable schema, propagate trace context across services, and store high-cardinality IDs in structured metadata or parsed fields instead of turning them into Loki stream labels. Use **Loki derived fields** to extract Trace IDs and open Tempo; configure **Tempo Trace to logs** to query Loki from spans using service labels, time shifts, and Trace/Span IDs. Request IDs should link only to systems that natively understand them. When links return empty results, inspect extraction, datasource UID, tenant, propagation, sampling, and retention before jumping to conclusions. **A link is only valuable when the ID is extracted accurately, the target backend holds the object, and the user has permission to view it.**
