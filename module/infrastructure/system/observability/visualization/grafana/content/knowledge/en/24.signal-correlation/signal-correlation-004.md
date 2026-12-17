# Going from a Log with a Trace ID to the Corresponding Trace

## 1. Objective: Turning a Log Line into the Entry Point of a Distributed Investigation

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, signal correlation, access control, and provisioning** to analyze incidents. Within the **Signal Correlation** chapter, this lesson teaches a specific investigation flow: **reading the trace ID from a log entry, validating the ID, and opening the exact corresponding trace in Grafana Tempo**.

For example, the checkout dashboard shows 5xx errors rising at 14:10. The Logs panel has the line:

```json
{
  "service_name": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment provider timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

The Trace ID is the key to finding the entire recorded trace. When opening the trace, the on-call engineer can inspect spans from checkout, payment, database, and other services that propagated the same trace context. From there, a single log message leads to the **waterfall, span attributes, events, status, and related dependency calls**.

This flow only works if the log actually records the right trace ID, context was propagated, the trace was sent and stored in Tempo, and the viewer has access permissions to both datasources. **Having a trace ID in a log does not guarantee the trace exists or was stored.**

After this lesson, you will be able to:
1. Distinguish **trace ID, span ID, request ID, and W3C traceparent**.
2. Identify whether a trace ID resides in a stream label, JSON/logfmt field, structured metadata, or plain text.
3. Search logs using Loki/LogQL by service, environment, time range, and trace ID.
4. Validate ID format/length before opening a trace, avoiding confusion with span IDs or request IDs.
5. Configure **derived fields/data links** so Grafana creates links from log fields to Tempo.
6. Distinguish **direct trace lookup by ID** from **TraceQL search** by attributes.
7. Handle cases where a trace is not found due to sampling, propagation, tenant, retention, ingest lag, or wrong ID.
8. Use logs, metrics, and traces within the same scope to verify incident hypotheses.

> **Example scope:** This lesson uses Grafana Loki, Grafana Tempo, LogQL, and TraceQL. Menu names, derived fields setup, and navigation URLs may vary by Grafana/plugin version. Prefer the **Internal link to Tempo datasource** option when supported by your version; avoid manually assembling unverified frontend URLs.

## 2. How Are Trace ID, Span ID, and Request ID Different?

These three IDs often appear together in logs, but they have different meanings:

| ID | Identifies | Scope | Used For |
| --- | --- | --- | --- |
| **Trace ID** | One distributed trace | Shared across spans in that trace | Looking up the full trace in Tempo |
| **Span ID** | One specific span | One operation within the trace | Identifying a specific span/parent context |
| **Request ID** | One request per app/gateway convention | System-dependent | Looking up logs, support tickets, or request records |
| **Correlation ID** | One workflow/operation per business convention | Depends on generation and propagation | Linking events across multiple systems |
| **W3C traceparent** | Trace context header | Contains trace ID, parent span ID, and flags | Propagating context between services |

**A Trace ID is not a Span ID.** A trace may contain dozens or hundreds of spans sharing a single trace ID. Span ID changes with each operation. If you paste a span ID into the trace ID lookup box, Tempo will usually fail to find the corresponding trace.

**A Request ID is not automatically a trace ID either.** An application may generate its own request ID, a gateway may generate a different ID, and the tracing SDK generates the trace ID. Only use a request ID to open Tempo when the system has an explicit mapping from request ID to trace ID.

## 3. Reading W3C traceparent: Extracting the Right Trace ID Segment

W3C Trace Context defines the common `traceparent` header format:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                │
│  │                                │                └─ trace flags
│  │                                └────────────────── parent span ID
│  └─────────────────────────────────────────────────── trace ID
└────────────────────────────────────────────────────── version
```

In this example:
- Version: `00`.
- Trace ID: `4bf92f3577b34da6a3ce929d0e0e4736` — **32 hex characters** (16 bytes).
- Parent span ID: `00f067aa0ba902b7` — **16 hex characters** (8 bytes).
- Trace flags: `01` — sampled bit is set in this example.

If a log records the full traceparent, you must extract only the **trace ID in the second segment**, not pass the entire header string into the Trace ID field.

### 3.1. Trace Flags Do Not Prove the Trace Exists in Tempo

The sampled flag in traceparent indicates the sampling decision propagated in context at that moment. It does not guarantee:
- The SDK/exporter successfully sent the spans.
- The collector did not drop spans.
- Tempo ingested and retained the trace.
- The trace has not expired past retention.
- The viewer has permission to access the tenant holding the trace.

A valid trace ID can still be missing due to sampling or pipeline errors. Conversely, a system using tail sampling may decide to keep/drop a trace later; do not infer storage outcomes from a single flags byte.

## 4. Identifying Where the Trace ID Lives in the Log

Trace IDs can be logged in several formats.

**JSON field:**

```json
{
  "timestamp": "2026-12-08T07:10:12.421Z",
  "service_name": "checkout",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment provider timeout"
}
```

**Logfmt:**

```text
timestamp=2026-12-08T07:10:12.421Z service_name=checkout environment=prod trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7 level=error msg="payment provider timeout"
```

**Plain text:**

```text
2026-12-08T07:10:12.421Z ERROR checkout payment provider timeout trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7
```

**W3C header logged intact:**

```text
traceparent=00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Before writing a query, inspect an authorized real log line and identify:
- Which field holds the trace ID.
- Whether the field is a span ID or request ID instead.
- Whether the value has quotes, prefixes, delimiters, or a different format.
- Which service, environment, and timestamp emitted the ID.

Do not assume every app names the field `trace_id`; it could be `traceId`, `traceID`, `otelTraceID`, or parsed from `traceparent`.

## 5. Do Not Make Trace ID a Loki Stream Label

Trace ID has nearly distinct values per request. Making every trace ID an **indexed stream label** can cause Loki cardinality to surge, creating huge numbers of streams and raising ingest/query costs.

A better design typically looks like:
- Stable stream labels: `service_name`, `environment`, `region`, `cluster`, `namespace` when helpful.
- Trace ID and span ID: stored inside JSON/logfmt lines or **structured metadata** if supported by the pipeline/backend.
- When querying, use parsers to extract the trace ID or the corresponding metadata mechanism.
- Avoid making request ID, user ID, session ID, raw URLs, or personal data indexed labels.

Example stream labels:

```text
{service_name="checkout", environment="prod", region="ap"}
```

Trace ID inside log entry:

```text
{"trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","message":"payment provider timeout"}
```

This allows selecting service/environment efficiently via selectors, then extracting trace IDs from relevant lines. If the system uses structured metadata, verify query syntax matching your Loki version and ingestion pipeline.

## 6. Select the Right Datasource, Tenant, and Service Before Looking Up IDs

In Grafana, the **Loki datasource** is used to find logs; the **Tempo datasource** is used to open traces. Both datasources may sit in different tenants or environments.

Before investigating, verify:
1. Dashboard/Explore has the right Loki datasource selected.
2. Loki's tenant/workspace contains the target logs.
3. Service/environment labels match actual schema and values.
4. The Tempo datasource points to the corresponding environment.
5. The current account has read permissions for both Loki and Tempo.
6. The time range covers when the log was recorded, accounting for ingest lag.
7. Trace retention has not expired and the Tempo backend is healthy.

Example:
- `Loki-Prod` holds production checkout logs.
- `Tempo-Prod` holds production traces.
- `Loki-NonProd` and `Tempo-NonProd` are staging sources.

Names are illustrative only. Pick datasources based on actual configuration, not by guessing from service or dashboard names. **A valid ID opened in staging Tempo by mistake will not find a production trace.**

## 7. Finding Logs Containing a Trace ID with LogQL

Suppose the Loki stream has labels `service_name` and `environment`, and log lines are JSON. Start with the selector:

```logql
{service_name="checkout", environment="prod"}
```

Add a JSON parser to extract fields:

```logql
{service_name="checkout", environment="prod"}
  | json
```

Filter by trace ID:

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

If you only want error logs:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

Prerequisites:
- `trace_id` is actually extracted by the JSON parser.
- The field name matches the JSON key; casing may differ.
- The trace ID value is copied intact.
- The service/environment selector matches real stream labels.
- The query time range is wide enough to include the log event.

If the JSON parser reports errors, check `__error__` and raw log lines before filtering; do not immediately add `| __error__=""` if your goal is finding why parsing failed.

## 8. Finding Trace IDs in Logfmt or Plain Text

For logfmt:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

For plain text, if the ID is logged as a string:

```logql
{service_name="checkout", environment="prod"}
  |= "4bf92f3577b34da6a3ce929d0e0e4736"
```

Plain-text search only matches substrings; it does not prove the string resides in the trace ID field. The same value might appear in other content, payloads, or an unrelated field. When reliability matters, standardize the log schema and use JSON/logfmt parsers.

If logs record W3C traceparent instead of trace_id, you can search for the trace ID substring in the header to locate the log:

```logql
{service_name="checkout", environment="prod"}
  |= "4bf92f3577b34da6a3ce929d0e0e4736"
```

Then inspect the log line and extract only the trace ID segment. Do not use the whole traceparent as the trace ID.

## 9. Validating Trace IDs Before Opening Tempo

For W3C Trace Context and OpenTelemetry trace IDs:
- Trace IDs typically have **32 hex characters** (16 bytes).
- Span IDs typically have **16 hex characters** (8 bytes).
- Hex may appear lowercase or uppercase; search systems usually normalize it, but keep the original value.
- All-zero IDs are invalid under W3C Trace Context.
- Do not truncate IDs, drop middle characters, or append traceparent flags.
- A hyphenated UUID request ID is not automatically a valid trace ID in this format.

Formally valid example:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
span_id  = 00f067aa0ba902b7
```

Incorrect values to paste into the trace ID box:
- `00-4bf92f...-00f067...-01` — entire traceparent.
- `00f067aa0ba902b7` — span ID, not trace ID.
- `req-8a7...` — internal request ID without a mapping.
- `00000000000000000000000000000000` — invalid all-zero trace ID.

Some legacy systems use other ID formats; in that case follow the instrumentation/backend contract rather than forcing W3C format if the system does not use it. However, with common OpenTelemetry/Tempo setups, checking length and hex characters is a useful verification step.

## 10. Opening a Trace Directly by Trace ID in Tempo

Once you have the trace ID:
1. Open **Explore** or the configured trace view.
2. Select the **Tempo datasource** for the right environment/tenant.
3. Use the **trace lookup/by ID** feature or Trace ID input field provided by your version.
4. Paste the validated trace ID, not a span ID or full traceparent.
5. Open the result and verify the trace ID on the details page matches identically.
6. Confirm service names, timestamps, and spans match the source log.

**Lookup by ID differs from TraceQL search.** Direct lookup requires a specific trace ID; TraceQL searches traces/spans by attributes like service, duration, status, or span name. When you already have an ID from logs, starting with direct lookup is usually clearer.

Some UI versions place lookup inside the datasource query editor or trace view. Button/menu labels vary; use the **Search/Find trace by ID** action provided by the current version.

## 11. TraceQL Searches by Attribute, Not Replacing ID Lookup

If you lack a trace ID, or want to find similar traces, TraceQL can search by resource/span attributes.

Example finding checkout traces with duration over 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Find server spans on the checkout route if instrumentation provides matching attributes:

```traceql
{ resource.service.name = "checkout" && kind = server && span.http.route = "/checkout" }
```

Find spans with error status if the datasource/version supports the corresponding syntax:

```traceql
{ status = error }
```

TraceQL searches over **stored trace contents and available attributes**. It does not automatically turn a request ID into a trace ID, and it does not guarantee returning all traces if time range, retention, sampling, or search limits restrict results.

### 11.1. When to Use Which Approach?

| Scenario | Suitable Approach |
| --- | --- |
| Log already has a valid trace ID | Direct trace lookup by ID |
| Log only has span ID, but trace ID is known from another context | Get trace ID via log/parent context or mapping |
| No ID yet, want to find slow checkout traces | TraceQL by service/duration |
| Want to find error traces in incident window | TraceQL by status/service and time range |
| Want to find all log entries for a trace | LogQL by trace ID |
| Want to view all spans of a trace | Open trace by ID in Tempo |

## 12. Linking from Log Fields to Tempo via Derived Fields

So on-call engineers do not have to copy/paste IDs, the Grafana Loki datasource can support **Derived fields**. A derived field extracts a value from a log line via regex and renders a link to open another source, such as Tempo.

UI labels and locations depend on the Grafana version; typically found under **Loki data source → Derived fields** or an equivalent area.

General workflow:
1. Open the Loki datasource used for logs needing correlation.
2. Locate the **Derived fields** section.
3. Give the field a clear name, e.g., `TraceID`.
4. Configure the matcher/regex to capture the exact trace ID from log lines.
5. Choose **Internal link** if Grafana supports direct linking to another datasource.
6. Select the corresponding Tempo datasource.
7. Check how Grafana passes the extracted value to trace lookup; use the UI-generated link/query.
8. Save the configuration per permissions and test on a log line with a real trace ID.
9. Open Logs panel/Explore, click the field/link, and confirm the right trace opens.

Illustrative regex example for a JSON line:

```regex
"trace_id"[[:space:]]*:[[:space:]]*"([0-9a-fA-F]{32})"
```

This regex uses **capture group 1** to extract 32 hex characters. It only works if the JSON key is actually `trace_id`, the value is a W3C-format ID, and the log line is not escaped/serialized differently. Regexes must be tested on real log lines.

For logfmt:

```regex
trace_id=([0-9a-fA-F]{32})
```

If the field resides in structured metadata or parser output rather than the raw line, derived field setup may differ. Check the mechanism for your Grafana/Loki version.

## 13. Internal Link vs. External Link: Choosing the Right Target

**Internal link** is usually best when the destination is a Tempo datasource configured within the same Grafana instance:
- Grafana knows the target datasource.
- Users stay within the same environment.
- Context can be preserved and Grafana/datasource permissions apply.
- Less need to manage frontend URLs manually.

**External link** can be used when the trace viewer resides in another system, but requires:
- Organization-verified target URL.
- Trace ID properly encoded/placed in the right parameter.
- Proper handling of HTTPS, authentication, and tenant.
- No tokens/secrets embedded in URLs.
- No hard-coded environment-specific internal URLs if dashboards are provisioned across environments.

Do not invent a Tempo URL just because you know the trace ID. Frontend routes and query parameters can change across versions. Prefer selecting the **Tempo datasource/internal link** in the UI and using the Grafana-generated link.

### 13.1. Links Must Pass the Right Value

A valid link must pass the **captured trace ID value**, not:
- The entire JSON log line.
- A Span ID.
- The full traceparent.
- A dashboard variable currently set to `All`.
- The regex pattern string instead of the actual value.

After clicking, check the trace ID on the Tempo page. A link that opens a different trace is still a correlation bug.

## 14. Data Links from Logs Panels and Field Links in Tables

Beyond Loki datasource derived fields, dashboards can use **data links/field links** in visualizations:
- Logs panels can display extracted fields and per-field links if supported by the version.
- Table panels can have a `trace_id` column with a data link attached per cell value.
- A link can preserve `service`, `environment`, `region`, and time range when opening an investigation dashboard.

When creating a link:
1. Select the `trace_id` field, not the entire log message.
2. Use the raw field value, not formatted display text.
3. Choose the Tempo datasource or appropriate trace lookup dashboard.
4. Preserve service/environment variables if used at the destination.
5. Test single-value, multi-value, and null values.
6. Click a log row and confirm the target trace ID.

Panel data links and datasource derived fields can be two separate mechanisms. Do not create both at once if they open two different destinations, leaving users unsure which link is authoritative.

## 15. Preserving Service, Environment, and Time During Correlation

Trace ID is usually enough to locate a trace in the backend, but additional context helps verify the result:
- Service that emitted the log.
- Environment/tenant.
- Region/cluster.
- Log timestamp.
- Trace ID and span ID.
- Level/status/error message.

A dashboard with variables `service`, `environment`, and `region` may use the same logical meaning across Loki and Tempo, yet label names in the two sources may differ. Check mappings; do not assume Prometheus, Loki, and Tempo share the same schema.

The **time picker** matters for LogQL and time-based TraceQL searches. Direct lookup by trace ID generally does not search by time range the same way TraceQL does, but the backend still enforces retention, tenant, and query constraints. When ID lookup returns a result, compare trace timestamps with the log timestamp; consider timezones and ingest lag.

## 16. Why Does a Log Have a Trace ID Yet Tempo Cannot Find the Trace?

A valid ID in a log may fail to yield a trace because of:

| Cause | Symptom | How to Check |
| --- | --- | --- |
| **Wrong ID field** | Mistakenly copied span ID/request ID | Check schema and ID format |
| **Trace context not propagated** | Child service has a new trace or missing spans | Inspect instrumentation/middleware and headers |
| **Sampling** | Trace was not selected for storage | Check sampling policy and SDK/collector |
| **Export failure** | Spans never reached collector/backend | Check exporter/collector errors and queues |
| **Ingestion delay** | Log arrived before trace or vice versa | Check pipeline lag and retry later |
| **Wrong Tempo datasource/tenant** | Trace may live in another environment | Check datasource/tenant mapping |
| **Retention expired** | Trace was deleted per retention | Check retention policy |
| **Malformed ID** | Wrong length/hex or truncated | Inspect raw log field |
| **Clock/time scope** | TraceQL search uses wrong time range | Expand time range; test direct ID lookup separately |
| **Permissions** | User lacks read access to tenant/datasource | Check RBAC and datasource access |
| **Partial export** | Only some spans were sent | Inspect trace structure and collector telemetry |

Do not immediately conclude the log is wrong or Tempo is broken. Separate the steps: **valid ID → right datasource/tenant → trace ingested → within retention → user has permission**.

## 17. Sampling and Trace IDs: Difference Between “Created” and “Stored”

An application may create trace context and write the trace ID into logs as soon as a request begins. Afterward:
- An SDK head sampler may decide not to record/export spans.
- A collector or tail sampler may drop the trace per policy.
- An exporter may fail or a batch may not yet be sent.
- Tempo may ingest slowly or reject data.
- The trace may expire past retention before the on-call engineer opens it.

Therefore, **a trace ID is a correlation identifier, not proof that the trace payload exists**.

If error/slow traces must be retained, the organization can configure an appropriate sampling policy, while weighing cost, privacy, and capacity to retain full traces. Enabling 100% sampling just so links always open is not recommended without evaluating load and data volume.

## 18. Context Propagation: Is the Trace Continuous Across Services?

For the same trace ID to appear across multiple services:
1. Source service creates/receives trace context.
2. Instrumentation injects context into HTTP headers/message metadata.
3. Target service extracts context.
4. A new span is created with the right parent context or link.
5. Logs record the trace ID from the active span context.
6. Export pipeline sends spans to Tempo.

For HTTP, W3C traceparent is typically used. For messaging, context may be injected into message headers/attributes. Proxies/gateways can strip headers or create new contexts; uninstrumented services can break traces.

Check:
- Are headers sent across boundaries?
- Does middleware extract context before creating spans?
- Does custom code log the trace ID from the active context?
- Do async tasks preserve context properly?
- Do retries intentionally create child/linked spans or new traces?
- Is the log emitted **inside the active span context** or after the context has ended?

A trace ID changing between services can indicate broken propagation, though it can also be two independent workflows/traces connected by a span link. Check trace structure and instrumentation before concluding.

## 19. Timestamps, Timezones, and Ingest Lag When Comparing Logs with Traces

Log lines and trace spans may reach their two backends at different speeds:
- Application emits log at event time.
- Collector batches logs and sends them to Loki.
- Traces are batched/exported separately to Tempo.
- Backends ingest and index on separate schedules.
- Grafana displays time in the selected timezone.

When clicking from log to trace:
- Confirm the trace has span timestamps around the log time.
- Check whether service/operation/attributes match.
- If the trace looks earlier/later, check clock skew between hosts.
- Expand search windows when using TraceQL search.
- Do not alter the trace ID to “find the nearest result”; IDs must match identically.

Close timestamps support correlation, but a **matching trace ID** is the direct identifier. Two concurrent events do not by themselves prove they belong to the same request.

## 20. Correlation with Prometheus: From Metric Spike to Log and Trace

An investigation flow may start from:
- Prometheus: 5xx rate rises.
- Grafana Alert list: rule `checkout_5xx_high` is Firing.
- Loki: log `payment provider timeout` contains a trace ID.
- Tempo: corresponding trace has a prolonged payment client span.

PromQL 5xx rate example:

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
```

LogQL finding timeout log entries:

```logql
{service_name="checkout", environment="prod", region="ap"}
  |= "payment provider timeout"
```

After finding a log with a trace ID, open Tempo by ID. Inside the trace:
- Inspect payment client span duration/status.
- View server/dependency spans if present.
- Cross-check timestamps against the metric spike.
- Inspect retries and DB spans.

Metrics show **magnitude/frequency across the observed population**, logs show **recorded events**, and traces show **the path of a sample request**. They do not replace one another.

## 21. Security and Access Control of Correlation Links

Trace IDs are typically not authentication secrets, yet links from logs to traces can expose sensitive operational data:
- Request attributes, routes, tenants, user context.
- SQL/database metadata.
- Error messages and internal service topology.
- Events that may contain payloads or personal information if instrumentation fails to redact.

Practices:
1. Enforce RBAC for Loki and Tempo datasources/tenants.
2. Grant trace detail permissions strictly by role.
3. Redact PII/secrets in logs and span attributes prior to ingest.
4. Do not put access tokens or credentials into data link URLs.
5. Do not use trace IDs as an authorization mechanism.
6. Verify permissions when links open via internal datasources; a working link does not mean a user is allowed to read all traces.
7. Do not send production trace links outside the organization without authorization.
8. With multi-tenancy, ensure logs and traces share a tenant or use controlled mapping.

Dashboard variables and hidden fields **are not security boundaries**. Backend permissions must be enforced independently.

## 22. Case Study: Log Link Opens the Wrong Trace or Fails to Open

Hypothetical incident: production checkout dashboard has an error log:

```json
{
  "service_name": "checkout",
  "environment": "prod",
  "message": "payment provider timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

The on-call engineer clicks the `TraceID` link, but Tempo reports trace not found.

### 22.1. Possibilities

1. Derived field regex mistakenly captured `span_id` instead of `trace_id`.
2. The link sent the entire `traceparent` or a truncated value.
3. The link used staging Tempo while the log belonged to production.
4. The trace was not sampled/recorded/exported, or the collector dropped it.
5. The trace expired past retention.
6. The user has Loki read permission but lacks Tempo tenant read permission.
7. The link uses the wrong parameter/URL for the Grafana version.

### 22.2. Remediation Workflow

1. Open the raw log and copy the `trace_id` value.
2. Verify the ID has 32 hex characters, not a 16-character span ID.
3. Run a LogQL selector for checkout/prod, parse JSON, and confirm the field.
4. Use direct trace lookup in the right production Tempo datasource.
5. If not found, check tenant, retention, sampling, and exporter/collector health.
6. If direct lookup succeeds while the link fails, fix the derived field/data link to point to the right datasource and capture group.
7. Click the link again on another log entry with a real trace ID.
8. Verify the trace ID on the target page matches the source ID.
9. Document the limitation: traces may not be stored even when IDs are generated/logged.

**Lesson:** separate **ID extraction** errors, **link routing** errors, and **trace availability** issues. These three categories have distinct checks.

## 23. Lab: Creating a Link from Logs to Tempo

Perform this in a Grafana sandbox or a cloned dashboard with edit permissions. Use sample logs/traces containing no sensitive data.

### Step 1 — Select Datasources

Select a Loki datasource and a Tempo datasource from the same test environment. Record datasource names/UIDs, tenants, and read permissions.

### Step 2 — Explore Log Schema

In Loki Explore, run a service/environment selector. Open a log line and identify:
- Trace ID field.
- Span ID field.
- Request ID if present.
- Timestamp, service, environment.
- Log format: JSON, logfmt, or plain text.

### Step 3 — Extract Trace ID

For JSON, run:

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id != ""
```

If parser syntax/field filters differ by version, use the query editor to verify. Copy a real ID and validate its format.

### Step 4 — Open Direct Trace Lookup

Open Tempo Explore and enter the trace ID. Confirm the trace exists and has relevant service spans. Record the root span, trace timestamps, and one key child span.

### Step 5 — Configure Derived Field

In Loki datasource settings, add a `TraceID` derived field. Use a regex matching the log format to capture the exact trace ID. Choose internal link to the Tempo datasource if supported by the UI. Save per granted permissions.

### Step 6 — Test the Link

Re-open the Logs panel, find the sample log line, and click the field link. Compare the trace ID on the Tempo page with the raw log. Test another trace and a log without an ID to confirm the link does not generate a wrong destination.

### Step 7 — Check Span ID

If the log has `span_id`, do not assign it to the trace lookup link. Keep the field separate for span-specific investigation when supported by the trace viewer. Explain why span ID cannot replace trace ID.

### Step 8 — Controlled Error Testing

In the lab environment, test:
- A 16-character hex ID.
- A malformed ID.
- A valid ID with no stored trace.
- A link pointing to a different-tenant datasource.

Observe the different errors and document causes; never create fake traces in production.

### Step 9 — Correlate with Metrics

Open the 5xx/RPS panel with the same time range, service, and region. Compare log and trace timestamps; check whether the metric spike aligns with the incident window. Do not treat a single trace as statistics for all traffic.

### Step 10 — Save and Readback

Save the dashboard/datasource config per permissions. If provisioning/Git manages datasources or dashboards, update the source via proper workflow. Reload and re-test the link using an authorized Viewer account.

## 24. Quick Diagnostic Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Log has `trace_id` yet Tempo finds nothing | Sampling, export failure, tenant, or retention | Direct lookup in right datasource; check pipeline |
| Link opens wrong trace | Regex captures wrong group or passes span ID | Compare captured value with raw log |
| Link sends entire `traceparent` | Regex matches full header | Capture only the second 32-hex segment |
| Trace ID has 16 characters | That may be a span ID | Check field name and W3C format |
| LogQL cannot filter trace ID | Field unparsed or different schema | Run raw selector, `| json`/`| logfmt` |
| Trace ID query too slow | Service/time selector too broad, parsing many streams | Filter service/environment first, narrow time range |
| Link missing on Logs panel | Derived field regex fails to match or UI/plugin unsupported | Test regex on raw lines and check datasource settings |
| Link opens wrong environment | Wrong Tempo datasource UID/tenant | Cross-check Loki/Tempo environment mapping |
| Trace has fewer spans than expected | Instrumentation/propagation/sampling/collector | Check context and exporter |
| Only first service has trace ID | Header not propagated across boundaries | Check inject/extract middleware |
| Direct ID lookup works but TraceQL finds nothing | Different search time range/filters/retention | Remove filters, widen time range, use ID lookup |
| TraceQL returns results but ID lookup link fails | Wrong link parameter or capture | Use direct lookup and fix internal link |
| Log and trace timestamps skewed | Timezone, ingest lag, or clock skew | Compare UTC/offsets and host clocks |
| Viewer sees logs but cannot open trace | RBAC/tenant permissions | Check Tempo datasource permissions |
| Same ID appears in multiple log lines | Multiple events/spans in same trace | This can be normal; do not deduplicate away evidence |
| No log lines have trace ID | Logging does not inject context or different field name | Check active span context and log instrumentation |

## 25. Checklist Before Adding Trace Links to a Dashboard

- [ ] I identified which field is **trace ID** and which is **span ID/request ID**.
- [ ] I know W3C traceparent consists of version, trace ID, parent span ID, and flags.
- [ ] I extract only the trace ID, not the entire traceparent.
- [ ] I validate IDs against the instrumentation format in use.
- [ ] Trace ID is not placed into high-cardinality Loki stream labels.
- [ ] I selected the right Loki datasource, Tempo datasource, and tenant.
- [ ] LogQL queries filter service/environment/time before parsing.
- [ ] JSON/logfmt parsers actually extract the exact field.
- [ ] Derived field regex captures the right ID group on real log lines.
- [ ] Links use **Internal link/Tempo datasource** when supported rather than manually assembling unverified URLs.
- [ ] Direct trace lookup opens the right ID and service spans.
- [ ] I distinguish direct ID lookup from TraceQL attribute search.
- [ ] I understand the sampled flag does not guarantee the trace was stored.
- [ ] I check propagation, exporters, collectors, retention, and ingest lag when traces are absent.
- [ ] Links preserve environment/tenant and access permissions.
- [ ] No secrets/PII are placed in URLs, logs, or span attributes.
- [ ] Metrics, logs, and traces are compared within the same service, environment, region, and time window.
- [ ] Dashboard/datasource provisioning is saved and verified via readback after changes.

## 26. Self-Assessment Questions and Guided Answers

**Question 1 — Identifiers:** How do Trace ID and Span ID differ? How many Span IDs can a trace have?

**Question 2 — traceparent:** In `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01`, which segment is the trace ID and which is the span ID? Should the whole string be sent to Tempo Trace ID lookup?

**Question 3 — Loki schema:** Why might `{trace_id="..."}` fail to find logs if the trace ID resides in the JSON body rather than stream labels?

**Question 4 — Cardinality:** Why shouldn't trace ID be made an indexed stream label in Loki? What storage approach is better?

**Question 5 — Links:** What value must a derived field capture to open Tempo? Why are internal links to datasources usually easier to govern than hard-coded frontend URLs?

**Question 6 — Lookup vs. search:** When you already have a trace ID, do you use direct lookup or TraceQL? What questions is TraceQL suited for?

**Question 7 — Trace not found:** A log has a valid ID and sampled trace flags, yet Tempo returns no trace. Name at least four distinct causes.

**Question 8 — Correlation:** Two logs share the same timestamp but have different trace IDs. Can they be assumed to belong to the same request? What evidence is needed?

### 26.1. Guided Answers

1. Trace ID identifies the entire trace; span ID identifies a single span. A trace typically has many span IDs sharing one trace ID.
2. Trace ID is `4bf92f3577b34da6a3ce929d0e0e4736`; span ID is `00f067aa0ba902b7`. Do not send the full `traceparent`; send only the trace ID.
3. Stream selectors only match indexed labels. JSON bodies must be parsed (`| json`) or queried via an appropriate structured metadata mechanism before filtering fields.
4. Trace ID is nearly unique per request, driving cardinality/stream count up sharply. Store it in JSON/logfmt lines or structured metadata.
5. Capture only the 32-hex trace ID, not span ID or the full header. Internal links use configured Grafana datasources, avoiding URL hardcoding and preserving navigation/permissions per configuration.
6. Use direct lookup when you already have a specific ID; use TraceQL to search traces/spans by service, duration, status, or attributes.
7. Sampling/drop policy, exporter failure, collector loss, ingest delay, wrong tenant/datasource, retention expiry, permissions, or misextracted ID.
8. No. Close timestamps are only temporal evidence; you need trace ID, request ID mapping, parent/child context, or span links to confirm a relationship.

**Key takeaway:** **trace ID is the correlation key, but it only opens a trace when the ID is extracted accurately, context was propagated, the trace was ingested/stored, and the user has read permissions**. Start from the log schema and Loki selector, validate the ID, use derived fields/internal links to Tempo, then verify the trace ID on the target page. When a trace is not found, isolate ID, link, tenant, sampling, and pipeline issues rather than jumping to conclusions.
