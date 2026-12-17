# Selecting a Tracing Source and Looking Up by Trace ID

## 1. Scenario: Finding the Exact Trace of a Failed Request

The `checkout` service receives a payment request. The request passes through the following components:

1. The API gateway receives the HTTP request.
2. The checkout service validates the shopping cart.
3. Checkout calls the payment service.
4. The payment service queries the database and calls an external provider.
5. The result returns to checkout and is then sent as a response to the client.

Prometheus metrics show p95 latency increasing and HTTP 5xx responses appearing. Loki logs contain the line `upstream timeout` along with a `trace_id` value. The on-call engineer needs to open the corresponding trace to see which service is slow, which span failed, and where time was spent.

An investigation is only effective when three questions can be answered:

- **Which backend stores the trace?** Tempo, Jaeger, Zipkin, or a compatible tracing backend?
- **Is Grafana connected to the right backend and environment?** A trace ID may exist in staging while the user is querying production, or vice versa.
- **Is the value at hand actually a trace ID?** It could be a span ID, request ID, correlation ID, or a string truncated in the logs.

This lesson belongs to the **Trace Visualization** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; learners use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents.

### Learning Objectives

After this lesson, learners can:

1. Distinguish between trace, span, trace ID, span ID, and request/correlation ID.
2. Select the right Grafana data source for the tracing backend storing the data.
3. Distinguish the **OTLP ingestion endpoint** from the **query URL** Grafana uses to read traces.
4. Verify connectivity, authentication, tenant, TLS, and access scope of a data source.
5. Look up a trace by ID in Grafana Explore.
6. Find traces using the Search builder or TraceQL when the ID is unknown.
7. Read a trace waterfall, root span, child spans, duration, attributes, and status.
8. Recognize how time range, retention, sampling, and trace context propagation affect results.
9. Link Loki logs, Prometheus exemplars/metrics, and Tempo traces.
10. Troubleshoot Trace not found, No data, invalid ID, timeouts, and differences across backends.

> **Principle:** The Trace ID is the key to retrieving a trace in the right backend/tenant. Grafana does not generate traces from an ID, and a valid trace ID does not guarantee the trace is still stored, fully ingested, or readable by the user.

## 2. Trace and Span: Understanding the Object Before Looking It Up

A **trace** represents the journey of a request or unit of work across one or more components. A **span** represents an operation within that journey, such as receiving an HTTP request, calling a database, or calling another service.

A trace typically contains:

- **Root span:** the root operation representing the request at the entry service.
- **Child spans:** child operations that have a parent/child relationship with another span.
- **Span attributes:** information such as service, operation, HTTP method/status, database system, or deployment version.
- **Events:** events occurring within a span, if recorded by instrumentation.
- **Links:** links to other span contexts when the relationship cannot be modeled simply as parent/child.

### 2.1. Trace ID and Span ID Are Different

| Identifier | Scope | What Is It Used For? |
| --- | --- | --- |
| **Trace ID** | Entire trace | Find all spans belonging to the same trace |
| **Span ID** | One specific span | Identify one operation within a trace |
| **Parent Span ID** | Parent relationship of a span | Reconstruct the call hierarchy |
| **Request ID** | By application/gateway convention | Identify a request in a system |
| **Correlation ID** | By integration convention | Correlate events across systems |

A trace can consist of dozens or hundreds of spans, yet it has only **one shared trace ID**. Each span has its **own span ID**. Entering a span ID into the Trace ID field will typically not return the desired trace.

A request ID or correlation ID is also not automatically a trace ID. Only use them to look up traces when the system has a clearly defined mapping.

### 2.2. Visualizing a Trace

```mermaid
flowchart TD
    A["Trace ID: T1<br/>Root span: checkout"] --> B["Span: validate cart"]
    A --> C["Span: call payment"]
    C --> D["Span: payment database"]
    C --> E["Span: external provider"]
    A --> F["Span: build response"]
```

In this example, all spans belonging to the same trace carry Trace ID T1. Each span has its own Span ID; parent/child relationships indicate which operation called which.

### 2.3. A Trace ID Is Not a Log Record

A Trace ID is an identifier—it does not contain log messages, stack traces, or full latency data. When opening a trace, the backend returns the relevant stored spans. If a service does not propagate context or does not record spans, the trace may be missing a segment even though the Trace ID remains the same across the remaining spans.

## 3. Trace ID Format and W3C Trace Context

In OpenTelemetry, a Trace ID is represented as a **32-character** hex string corresponding to 16 bytes; a Span ID has **16 hex characters** corresponding to 8 bytes. W3C Trace Context propagates context via the `traceparent` header.

Example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Common version `00` structure:

| Component | Example Value | Meaning |
| --- | --- | --- |
| Version | `00` | Trace Context version |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | 32 hex characters |
| Parent ID | `00f067aa0ba902b7` | Caller's Span ID |
| Trace flags | `01` | Sampled flag in the example |

**Do not paste the entire `traceparent` header into the Trace ID field.** Extract only the trace ID portion between the version and the parent ID.

### 3.1. Validating an ID Before Querying

For OpenTelemetry/W3C trace IDs, you can check the format:

- Length of 32 characters.
- Contains only hex characters `0–9` and `a–f` (uppercase values may be normalized depending on the source).
- Not all 32 characters as `0`.
- No spaces, `0x` prefix, or delimiters.

Format check regex:

```regex
^[0-9a-fA-F]{32}$
```

The regex only validates string structure; it does not confirm the trace exists in the backend.
According to OpenTelemetry, an all-zero Trace ID is invalid; therefore, check the ID content as well, not just length and hex characters.

### 3.2. Some Backends Accept Other Formats

The Grafana Zipkin query editor currently supports trace IDs of **16 or 32 hex characters**. Legacy backends and formats may have different conventions. Therefore:

- Do not force every ID to 32 characters if the backend documents 16 characters.
- Do not manually prepend zeros to "fix" an ID.
- Do not truncate a long ID down to 16 characters.
- Identify which backend/SDK generated the ID before normalizing.

### 3.3. Sampling Flags Do Not Prove the Trace Was Stored

In the `traceparent` header, trace flags can indicate the sampled bit. However, having the sampled flag set does not guarantee the backend received, stored, retained it long enough, or that the user has permission to query it. Collectors, exporters, gateways, and storage can still drop data.

## 4. Choosing the Tracing Backend and Grafana Data Source

A Grafana data source configures the **read path** from the tracing backend. Choose the data source matching the system storing the traces; do not choose based on an ID format or service name.

### 4.1. Comparison of Common Sources

| Backend | Grafana Data Source | Lookup by ID | When to Choose |
| --- | --- | --- | --- |
| **Grafana Tempo** | Tempo | TraceQL editor with direct Trace ID input; Search builder to filter by attributes | System stores traces in Tempo and needs TraceQL and Grafana integration |
| **Jaeger** | Jaeger | TraceID query type; Search by service, operation, tags, duration | System has a Jaeger query endpoint and wants to keep the Jaeger backend |
| **Zipkin** | Zipkin | TraceID query type; Service → Span → Trace selector | System stores traces in Zipkin |
| **Other compatible backend** | Corresponding data source/plugin | Per the plugin's query editor/API | Choose only when the plugin supports the required trace view and lookup |

Tempo, Jaeger, and Zipkin may appear as built-in Grafana data sources or plugins depending on the version. Plugin installation/update status varies by Grafana release; check Connections/Data sources on the actual instance.

### 4.2. Selection Matrix by Need

| Need | Priority Criterion |
| --- | --- |
| New tracing pipeline using OpenTelemetry | Choose a backend that accepts OTLP with a Grafana-supported query path; Tempo is the native integration choice in Grafana |
| Stable existing Jaeger deployment | Use the Jaeger data source pointing to the right query endpoint |
| Existing Zipkin deployment | Use the Zipkin data source; verify Trace ID length and query API |
| Need TraceQL | Use the Tempo data source |
| Need Service Graph | Verify data source/backend support and configured metrics/service graph |
| Need trace-to-logs | Choose a source with correlation to Loki/log source and configure both sides |
| Multiple environments/tenants | Create separate data sources or a clearly governed routing mechanism |

### 4.3. Do Not Use a Data Source for the Wrong Backend

The Tempo data source is not a generic adapter to query any Jaeger/Zipkin endpoint. If the backend is Jaeger, use the Jaeger data source or a documented compatible gateway; do not simply replace a Tempo URL with Jaeger and expect TraceQL to work.

Similarly, a data source named `Tempo-prod` does not prove it points to production. Verify the URL, tenant/header, auth, and data source UID.

## 5. Distinguishing Ingestion Endpoints from Query Endpoints

This is the most common configuration mistake when connecting tracing.

A typical pipeline:

```mermaid
flowchart LR
    A["Application<br/>OpenTelemetry SDK"] -->|"OTLP gRPC/HTTP"| B["OpenTelemetry Collector"]
    B -->|"OTLP export"| C["Tempo distributor / receiver"]
    C --> D["Tempo storage / querier"]
    E["Grafana"] -->|"HTTP query API"| D
```

- **OTLP ingestion endpoint:** where the SDK or Collector sends spans into the backend. For OTLP, common ports are 4317 (gRPC) and 4318 (HTTP), depending on deployment/configuration.
- **Tempo query endpoint:** where Grafana sends queries to read traces. For self-managed Tempo, the HTTP query URL typically takes the form `http://<TEMPO_HOST>:3200` under common defaults.
- **Jaeger query endpoint:** e.g., `http://<JAEGER_HOST>:16686` in default deployments.
- **Zipkin query endpoint:** e.g., `http://<ZIPKIN_HOST>:9411` in default deployments.

Ports are common default values, not mandatory. Ingress, reverse proxies, service meshes, or container configurations can change URLs/ports.

### 5.1. Why Should Grafana Not Point to the OTLP Receiver?

An OTLP receiver accepts **incoming trace data**, not the query API for Grafana to search and read traces. Setting the Tempo data source URL to `http://collector:4318` is usually the wrong role if that endpoint only receives OTLP.

Clarify:

- Where do applications/Collectors send traces?
- Where does the backend store traces?
- Which URL/API does Grafana use to query the backend?

### 5.2. Cloud and Self-Managed

Grafana Cloud may provide Grafana Cloud Traces, a preconfigured tracing data source backed by Tempo. With self-managed Tempo, you need to add the Tempo data source manually and configure the URL, authentication, and TLS/network for your environment.

If Grafana and Tempo run in Docker/Kubernetes, the URL must use a hostname/service DNS reachable **from the Grafana server**, not a hostname that only exists in the user's browser.

## 6. Configuring the Tempo Data Source in Grafana

UI steps may vary by release, but the basic workflow is:

1. Sign in with an account that has data source administration permissions.
2. Open **Connections → Data sources**.
3. Select **Add new data source** and search for **Tempo**.
4. Give it a clear Name, e.g., `Tempo-staging`.
5. Enter Tempo's query URL, e.g., `http://tempo:3200` if that service DNS/port is correct on the internal network.
6. Configure authentication, TLS, custom headers, or tenant headers according to your deployment.
7. Enable integration features such as Trace to logs and Trace to metrics if needed and target backends exist.
8. Click **Save & test**.
9. Open Explore and test a Search/TraceQL query.

### 6.1. Authentication and Multi-Tenancy

A Tempo cluster may use a tenant header, such as `X-Scope-OrgID` in a multi-tenant environment compatible with the deployment architecture. Do not add this header unless the backend has multi-tenancy enabled or requires a specific name.

Check:

- Do the credentials have permission to read traces?
- Does the Tenant ID match where traces are ingested?
- Does the reverse proxy forward the required headers?
- Is the TLS certificate/CA trusted by the Grafana server?
- Are tokens exposed in dashboard JSON or shared links?

### 6.2. Multiple Data Sources

If you have staging and production, use clear naming and manage permissions:

| Name | Backend | Environment | Purpose |
| --- | --- | --- | --- |
| `Tempo-staging` | Staging Tempo cluster | staging | Testing |
| `Tempo-prod` | Production Tempo cluster | prod | Production investigation |
| `Jaeger-legacy` | Jaeger query endpoint | legacy | Querying legacy traces |

Avoid ambiguous names like `Tempo 1` or `Tempo 2` where on-call engineers can easily pick the wrong one.

### 6.3. Save & Test Only Verifies Part of the Setup

Save & test typically verifies basic connectivity/configuration, but it does not prove:

- Traces are actively being ingested.
- A specific Trace ID exists.
- The current user has permission to read all tenants.
- Trace view contains complete spans.
- TraceQL/Search/streaming all work through proxies.

After Save & test, you must still look up a known trace ID in an authorized environment.

## 7. Choosing Jaeger or Zipkin Data Sources for Matching Backends

### 7.1. Jaeger

If your organization uses Jaeger:

1. Connections → Add new connection → Jaeger.
2. Enter Jaeger's query URL, e.g., `http://localhost:16686` in a matching local environment.
3. Configure auth and relevant options.
4. Save & test.
5. Open Explore and choose Query type **TraceID** or **Search**.

Jaeger Search can filter by:

- Service Name.
- Operation Name.
- Tags.
- Minimum duration.
- Maximum duration.
- Limit on returned traces.

The TraceID query retrieves a specific trace when the ID is known.

### 7.2. Zipkin

If your organization uses Zipkin:

1. Connections → Add new connection → Zipkin.
2. Enter Zipkin's query URL, e.g., `http://localhost:9411` in a matching local environment.
3. Save & test.
4. Open Explore and select Query type **TraceID**.
5. Enter the ID in a format supported by the backend and run the query.

Zipkin also provides a cascading selector by **Service → Span → Trace**. When you don't have an ID yet, you can pick a service, an operation/span, and then choose a trace from the list within the time range.

### 7.3. Feature Parity Is Not Identical

Tempo, Jaeger, and Zipkin have different query editors, search options, service graphs, and correlation features. Do not assume a TraceQL configuration can be copied to Jaeger/Zipkin. Document the data source type, plugin version, and supported features in dashboards/runbooks.

## 8. Looking Up an Exact Trace ID in Grafana Explore with Tempo

This is the primary workflow when the investigator already has a Trace ID from logs, metric exemplars, or an incident record.

### Step 1 — Select the Right Data Source

1. Open **Explore** from the Grafana menu.
2. Select the Tempo data source for the right environment/tenant.
3. Verify the data source name; do not rely on the default if the instance has multiple backends.

### Step 2 — Select the TraceQL Editor

In the query type/editor, select the **TraceQL** tab.

### Step 3 — Enter the Trace ID

Enter only the Trace ID, for example:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

Do not enter:

- The entire `traceparent` header.
- A Span ID instead of a Trace ID.
- A Request ID without a mapping.
- The Tempo URL.
- Brackets or a `0x` prefix not required by the backend.

### Step 4 — Run Query

Click **Run query** or use the shortcut supported by the editor (current Grafana documentation describes Shift+Enter for the TraceQL editor).

If the trace exists and the user has permission, Grafana opens the trace view containing the spans returned by the backend.

### Step 5 — Read the Results

Inspect:

- Root span/service.
- Span count and parent/child structure.
- Spans with long duration.
- Status/error attributes.
- Operation name and service name.
- Relevant events/links/attributes.
- Start/end times compared to metrics/logs.

### 8.1. Does a Trace ID Query Need a Time Range?

An ID lookup differs from an attribute Search query. In Tempo, the **TraceID query** configuration in Additional settings has an option to use the time range to add time bounds to the query; per current documentation, it is disabled by default.

It can be enabled when trace-by-ID lookups experience performance/timeout issues and an appropriate time window is known. However, if the selected time range is too narrow, the trace may not be found even with the right ID. When needed, widen the time range or disable the bound according to policy.

### 8.2. A Trace View Is Not Guaranteed to Be Complete

A trace may be missing spans due to:

- An uninstrumented service.
- Broken context propagation.
- Sampling or tail-sampling policies.
- Collector/exporter errors.
- Partial backend ingestion.
- Retention or query limits.
- A service residing in a different tenant/backend.

Do not conclude a service was never called just because its span is absent from the trace view.

## 9. Looking Up a Trace ID in Jaeger and Zipkin

Not every backend uses the same TraceQL interface.

### 9.1. Jaeger TraceID Query

1. Open Explore.
2. Select the Jaeger data source.
3. Select Query type **TraceID**.
4. Paste the trace ID into the Trace ID field.
5. Run the query (Shift+Enter per the documented query editor).

If you do not know the ID yet, choose Query type **Search** and use Service Name, Operation Name, Tags, Min/Max Duration, and Limit.

### 9.2. Zipkin TraceID Query

1. Open Explore.
2. Select the Zipkin data source.
3. Select Query type **TraceID**.
4. Enter the ID into the Trace ID field.
5. Run the query (Shift+Enter per the editor).

The Zipkin query editor supports 16- or 32-character hex trace IDs per current documentation. If you don't have an ID, use the Service → Span → Trace selector to pick a trace within the time range.

### 9.3. Action Comparison Table

| Step | Tempo | Jaeger | Zipkin |
| --- | --- | --- | --- |
| Data source | Tempo | Jaeger | Zipkin |
| Query by ID | TraceQL editor, enter ID | Query type TraceID | Query type TraceID |
| Search without ID | Search builder/TraceQL | Search form | Service/Span/Trace selector |
| Query language | TraceQL | Search form/API per plugin | Search/TraceID per plugin |
| ID format | Per backend/OTel trace ID | Per backend | 16 or 32 hex per docs |
| Service graph | Available when configured | Depends on plugin/feature | Node graph/feature depends on version |

## 10. Search Builder and TraceQL When the Trace ID Is Unknown

If the user only knows the service, operation, duration, or attributes, use Search instead of trying to guess an ID.

### 10.1. Tempo Search Query Builder

In Explore:

1. Select the Tempo data source.
2. Select Query type **Search**.
3. Choose one or more filters.
4. You can filter by Resource service name, Span name, Duration, and tags.
5. Choose an appropriate time range.
6. Run query.
7. Open the trace to investigate from the results.

The Search builder is well suited for exploring data and learning how queries are constructed. It generates TraceQL under the hood; you can view/copy the query into the TraceQL editor to refine it.

### 10.2. TraceQL Editor

TraceQL is Tempo's query language for spans/traces. Example filtering checkout spans with HTTP status 500 or higher (attribute names must match actual instrumentation):

```traceql
{ resource.service.name = "checkout" && span.http.status_code >= 500 }
```

Syntax and attributes depend on the TraceQL/backend version and ingested data. If the Search builder returns different attribute names, use autocomplete or inspect span attributes to pick the right key.

### 10.3. Finding the Most Recent Trace and Search Non-Determinism

Tempo Search can return the **first N matching results within the time range** in parallel execution order; identical searches may return different results due to system load and network latency.

When deterministic most-recent results are needed, TraceQL can add:

```traceql
{ status = error } with (most_recent=true)
```

This is an illustrative example for a search query, not a replacement for Trace ID lookup. Use exact syntax supported by your Tempo/Grafana version.

### 10.4. Default Time Range in Search

Tempo's Search builder typically defaults to **last hour** if the user does not pick another range. An older trace may not appear even though the backend still stores it. Set the time range according to the log/incident timestamp before concluding no trace exists.

## 11. Trace ID from Loki Logs to Tempo

In practice, the trace ID is often found in a log line. The Loki data source needs to be configured to extract the ID and create a link to Tempo.

Example JSON log:

```json
{
  "timestamp": "2026-12-08T06:12:30.123Z",
  "service_name": "checkout",
  "level": "error",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

### 11.1. Derived Fields in Loki

In Connections → Data sources → Loki → Additional settings → Derived fields:

- Name: `TraceID`.
- Type: Regex in log line if the trace ID is in the body; or Label if the ID is stored as a suitable label/field.
- Regex: a capture group extracting the exact trace ID.
- Internal link: enable and select the Tempo data source.
- Query: `${__value.raw}` to pass the raw value.
- Optionally open the link in a new tab per workflow.

Sample regex for a JSON field:

```regex
"trace_id"\s*:\s*"([0-9a-fA-F]{32})"
```

Use **Show example log message** to verify the capture group extracts the exact ID without grabbing quotes or another field.

### 11.2. If the Trace ID Is in Structured Metadata/Labels

Choose the extraction type matching where the ID is stored. When selecting Type = Label, the regex matches the **key/label name**, not the ID value. Do not turn trace IDs into high-cardinality indexed stream labels just to create links; structured metadata or derived fields are better suited to Loki's architecture.

### 11.3. Both Sides Must Be Configured for Bidirectional Correlation

- **Loki data source:** Derived fields to open traces from logs.
- **Tempo data source:** Trace to logs to open matching logs from spans, specifying the logs data source, time shifts, tags, and filter by trace ID/span ID if applicable.

Configuring only Tempo while omitting Loki Derived fields is a common mistake: trace view can open logs, but log lines have no link back to the trace. Conversely, a log-to-trace link does not automatically create a span-to-logs link.

## 12. Trace ID from Prometheus Metrics Exemplars

Prometheus metrics can provide **exemplars**: reference points to a specific observation, typically carrying a trace ID. This creates a path from a metric spike to a sample trace.

For example, an exemplar may carry:

```text
trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

### 12.1. What Is Needed for Exemplar Links to Work?

- Instrumentation/SDK must emit exemplars under supported configuration.
- Prometheus must store/read exemplars according to version/configuration.
- The Grafana Prometheus data source must configure the exemplar trace ID label.
- The target data source must be the corresponding tracing backend (Tempo/Jaeger/Zipkin) with proper link/query mapping.

### 12.2. Exemplars Do Not Cover Every Request

Exemplars are reference samples, not an exhaustive list of all requests in a metric. A p95 spike does not guarantee an exemplar exists for the slowest request. If no exemplar is available, use Loki logs or the Search builder by service/time/attributes.

### 12.3. Do Not Confuse Metric Labels with Exemplars

Trace ID should generally not be a regular Prometheus metric label because of extreme cardinality. Exemplars provide a mechanism to reference traces without turning every trace into a separate time series.

## 13. Reading a Trace After a Successful Lookup

A trace view can provide a waterfall/timeline of spans. Read it in order:

1. **Root span:** identify the initiating request and service.
2. **Service/operation:** understand what work each span represents.
3. **Start time and duration:** spot abnormally long intervals.
4. **Parent-child:** see which operation called which.
5. **Status/error:** find spans reporting errors.
6. **Attributes:** inspect route, HTTP status, database system, peer service, version.
7. **Events/links:** find additional milestones and relationships.
8. **Correlations:** open linked logs/metrics when mapped.

### 13.1. Total Duration Differs from Sum of Child Span Durations

The root span typically represents overall request time. Child spans can run in parallel, be nested, or cover only part of the time. Do not sum all span durations to infer total request time because you may **double-count parallel/nested intervals**.

### 13.2. Finding the Critical Path

A long child span on the request execution path can affect total latency. However, if spans run in parallel, the span with the longest duration is not necessarily the only part determining root duration. Inspect the timeline and parent/child relationships.

### 13.3. An Error Span Does Not Always Mean the Whole Request Failed

A retried span that failed once and succeeded on the next attempt may still show an error attribute; the root span can still return success. Check status on each span, the root response, and corresponding logs.

### 13.4. Traces Missing Spans

A trace may have gaps due to uninstrumented services, exporter errors, sampling, or broken propagation. Do not infer a service was not called merely because its span does not appear.

## 14. Trace ID and Context Propagation Across Services

For services to record spans into the same trace, context must be propagated throughout the request. Over HTTP, W3C Trace Context typically uses the `traceparent` header and optionally `tracestate`.

### 14.1. Context Propagation Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Checkout
    participant B as Payment
    participant T as Trace Backend
    C->>G: Request
    G->>A: traceparent + request
    A->>B: propagate trace context
    A->>T: Export spans
    B->>T: Export spans
    T-->>G: Stored trace with shared Trace ID
```

This diagram illustrates the principle; actual export usually goes through a Collector and may be asynchronous.

### 14.2. Broken Context Propagation

If a service fails to extract or forward context:

- It may start a new trace instead of a child span.
- One request may appear as multiple separate traces.
- Log lines may have a different trace ID than the gateway's trace.
- Tempo trace view lacks the full service chain.

Check SDK instrumentation, propagators, middleware, message headers, and Collector/exporter configuration.

### 14.3. Async Jobs and Messaging

For queues/message brokers, trace context must be injected into message headers/metadata and extracted by the consumer. Do not assume traces propagate automatically over Kafka/RabbitMQ/queues just because HTTP services use W3C propagation.

### 14.4. Do Not Create a New Trace ID at Each Hop When an End-to-End Trace Is Desired

A service may create a new root trace if it receives no context from upstream. When that happens, the ID changes; this is a signal to check propagation, not a Grafana lookup bug.

## 15. Sampling, Retention, and Trace Completeness

### 15.1. Head Sampling

Head sampling decides whether to record a trace right at the start. If a request is not sampled, the trace may be absent from the backend even though metrics/logs still exist.

### 15.2. Tail Sampling

Tail sampling can retain traces based on attributes/outcomes after observing spans, such as prioritizing errors or high latency. This requires proper Collector/backend configuration and ensuring all spans of a trace are processed under the same policy.

### 15.3. Retention

The backend can delete traces after a retention period. A Trace ID from an old incident may be valid, yet the data has expired past retention. Do not expect Grafana's time range to bypass storage retention.

### 15.4. Ingest Delay

Traces may reach the backend more slowly than logs or metrics. If you just saw a log ID, the trace may not appear immediately; wait according to operational pipeline expectations and retry rather than assuming instrumentation dropped data.

## 16. TraceID Lookup, Search, and Time Range: Choosing the Right Tool

| Situation | Approach |
| --- | --- |
| Exact Trace ID available | TraceID lookup in Tempo/Jaeger/Zipkin |
| Only service + time known | Search builder or query selector |
| Span name/operation known | Search by operation/span name |
| HTTP status/error known | Search/TraceQL by attributes |
| Log event available | Loki Derived field opening trace |
| Exemplar visible on metric | Click exemplar if trace data source mapping is configured |
| Want to find multiple error traces | Search builder/TraceQL with a narrow time range |
| Want to inspect service relationships | Service Graph/Node Graph if supported by backend |

Do not run Search builder with an overly broad selector over a long time range if you already have the exact Trace ID. Conversely, do not guess IDs when you only know the service and error; use Search to find matching traces.

## 17. TraceQL Examples for Investigation

TraceQL finds traces based on span attributes and span relationships. Attribute names depend on instrumentation and conventions.

### 17.1. Finding Checkout HTTP 5xx Spans

```traceql
{ resource.service.name = "checkout" && span.http.status_code >= 500 }
```

If the data uses an older or different namespace attribute, adjust the query to match the actual name. Use autocomplete and open a sample trace to inspect resource/span attributes.

### 17.2. Finding Long-Running Spans

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Duration units and operators must match the TraceQL version. Do not confuse span duration with total trace duration.

### 17.3. Finding Traces with Errors

```traceql
{ status = error }
```

Results depend on the status recorded by instrumentation/exporters. A log message containing the word `error` does not automatically set span status to Error.

### 17.4. Search Builder or TraceQL Editor?

- Search builder fits common lookups via forms and dropdowns.
- TraceQL editor fits complex queries, parent/child structures, aggregations, or features not yet supported by Search builder.
- Trace ID lookup is the direct path to a known trace; there is no need to write a broad filter to find that ID again.

## 18. Configuring Time Range for TraceID Lookup

Some data sources/backends can use time parameters for trace-by-ID queries; Tempo Additional settings provides the **Use time range in query** option. This option can narrow the lookup scope when the backend is slow or timing out.

### 18.1. When to Enable

- The trace backend holds a very large volume of data.
- The Trace ID has an approximate timestamp from logs/incidents.
- Query-by-ID has performance issues and the backend supports time-range bounding.
- Operational policy requires bounding queries to an incident window.

### 18.2. When to Be Careful

- The investigator only has the log timestamp, which may differ from span start/end.
- A trace spans many minutes or hours.
- Clock skew or ingest delay exists.
- The Trace ID is valid, but the chosen time window is too narrow.

Widen the time range, try a broader window, or turn off the time filter per policy if the lookup does not find the trace. Do not immediately conclude the ID is wrong when the time range mismatches.

## 19. Security and Access Control When Querying Traces

Trace attributes can contain sensitive information: URLs/query parameters, user IDs, emails, database statements, tenant identifiers, or payloads recorded by instrumentation.

- Grant data source read permissions per tenant/environment.
- Do not embed credentials/tokens in dashboard variables or link URLs.
- Do not share Trace IDs along with trace details without reviewing data classification.
- Protect Tempo/Jaeger/Zipkin query endpoints with auth/network policies.
- If multi-tenant, verify tenant headers and dashboard variable mappings against server policy.
- Do not treat a Trace ID as a secret in place of authentication.
- Set appropriate time range/query limits to avoid overly broad query scans.
- Configure logs/traces correlation so it does not leak another tenant's log data.
- Dashboard viewers are not implicitly authorized to read every trace just by knowing an ID.

**A Trace ID is usually a shareable identifier within the system**, not an access token. If the backend does not enforce authorization, anyone with an ID could read the trace; therefore, authorization must reside at the backend/data source.

## 20. Provisioning and Managing Multiple Tracing Data Sources

Grafana allows data sources to be configured via UI or provisioning files. With multiple environments, manage data source names/UIDs/URLs clearly.

Illustrative provisioning example:

```yaml
apiVersion: 1
datasources:
  - name: Tempo-staging
    uid: tempo-staging
    type: tempo
    access: proxy
    url: http://tempo-staging:3200
    isDefault: false
  - name: Tempo-prod
    uid: tempo-prod
    type: tempo
    access: proxy
    url: http://tempo-prod:3200
    isDefault: false
```

This is a minimal example configuration; add auth/TLS/headers/secret references according to your environment. Never commit real credentials into example files or Git.

### 20.1. UID and Name

Dashboard queries should reference the exact data source UID when pinning a source. A data source name can change, but UIDs must be managed consistently across environments if dashboard JSON depends on them.

### 20.2. Provisioned Data Sources May Be Read-Only in the UI

If a data source is provisioned, some fields may be locked in the UI. Update the provisioning source per workflow and wait for the corresponding reload/restart; do not try to edit in the UI and assume changes are persisted durably.

### 20.3. Post-Deploy Verification

- Verify the query endpoint URL from the Grafana server's network.
- Run Save & test or check health per your deployment mechanism.
- Pick a known trace ID in each environment.
- Verify tenant/headers.
- Test Explore and dashboard links.
- Test trace-to-logs/metrics links.
- Verify staging does not accidentally point to production.

## 21. Troubleshooting: Trace Not Found or Incomplete Trace

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Trace not found` | Wrong ID, trace not yet ingested, or past retention | Verify raw ID, pipeline, and retention |
| ID reported empty/invalid | Pasted span ID/request ID or prefixed string | Identify the right Trace ID and format |
| Tempo Save & test fails | Wrong URL/auth/TLS/network | Check query endpoint from Grafana server |
| Grafana pointing to OTLP port | Confused ingest with query endpoint | Use the Tempo HTTP query URL |
| Wrong data source chosen in Explore | Multiple environments/backends | Pick data source with right name/UID |
| Search returns no results | Time range too narrow or filters too restrictive | Widen time range, remove excess filters |
| Search returns different results | Tempo Search is distributed, returns first N | Use more specific conditions or `most_recent` when supported |
| TraceID query times out | Slow backend scan/query | Consider time range parameters and check storage |
| Trace has root but missing children | Context propagation, sampling, or ingest error | Check spans/services and Collector |
| Trace split into multiple IDs | Context not propagated | Check `traceparent`/message headers |
| Logs have ID but Tempo lacks trace | Sampling, exporter error, retention, or different tenant | Check SDK/Collector/export/tenant |
| Tempo trace-to-logs missing | Missing Loki Derived fields or Tempo config | Check both data sources |
| Log link opens wrong trace | Bad regex capture or wrong field | Use sample log and inspect raw ID |
| Exemplar has no link | Exemplar label/data source mapping not configured | Check Prometheus exemplar settings |
| Trace view duration differs from metric | Different window, sampling, or scope | Compare same service/time/route |
| Streaming not working | Tempo/proxy lacks HTTP/2/gRPC support or stream config off | Check backend/proxy/version |
| 401 Unauthorized | Missing or invalid credential/token | Check auth config and read permissions |
| 403 Forbidden | User/tenant not permitted | Respect policy, request proper access |
| Results from another tenant | Wrong header/tenant mapping | Check data source headers and backend |
| Old trace not found | Retention deleted data | Verify retention, don't just widen time range |
| Some services lack spans | Uninstrumented or exporter unconfigured | Check SDK/collector/service |
| Trace ID truncated in logs | Field format/line truncation | Fix logging pipeline, read ID from raw source |
| TraceQL attribute mismatch | Different semantic convention | Inspect attributes and use actual key |
| Jaeger/Zipkin query errors with TraceQL | Wrong query editor/backend | Select TraceID/Search per data source |
| Old provisioning URL | Dashboard/data source config not updated | Update provisioning source and redeploy |

## 22. Lab Exercise A — Selecting and Verifying a Tracing Data Source

**Objective:** distinguish backend, query endpoint, and ingest endpoint.

### Step 1 — Map the Pipeline

Document:

- Application SDK/instrumentation.
- Collector/exporter (if any).
- Backend storing traces.
- Backend query endpoint.
- Grafana data source name/UID.
- Tenant/environment.

Do not guess URLs from container names; verify in authorized deployment configurations.

### Step 2 — Choose the Matching Data Source

If the backend is Tempo, choose Tempo. If the backend is Jaeger/Zipkin, choose the matching data source. Note which Search/TraceID/TraceQL features are supported.

### Step 3 — Configure and Save & Test

Enter the required query URL and auth/TLS/tenant. Save & test.

### Step 4 — Verify with a Known Trace

Use the provided lab trace ID. If Save & test passes but the ID is not found, record connectivity status and data status separately.

**Pass criterion:** explain why the OTLP receiver URL differs from Grafana's query URL.

## 23. Lab Exercise B — Looking Up a Trace ID Directly in Tempo

**Objective:** open the exact trace from a known ID.

1. Open Explore.
2. Select the Tempo data source for the right environment.
3. Select the TraceQL tab.
4. Paste the 32-character hex lab trace ID.
5. Run query.
6. Read the root span, child spans, service, operation, duration, and error status.
7. Try entering a Span ID into the Trace ID field in a test check and observe the difference; do not alter data.

**Pass criterion:** locate the known trace and explain that Trace ID covers the whole trace whereas Span ID identifies a single span.

## 24. Lab Exercise C — ID Lookup with Jaeger and Zipkin

**Objective:** understand how query editors differ by backend.

### Jaeger

1. Select the Jaeger data source.
2. Query type TraceID, enter the provided ID.
3. Run query.
4. Try Search by service, operation, tag, and duration.

### Zipkin

1. Select the Zipkin data source.
2. Query type TraceID.
3. Enter the ID in a backend-supported format (16 or 32 hex).
4. Try the Service → Span → Trace selector.

**Pass criterion:** do not use Tempo TraceQL syntax for Jaeger/Zipkin and do not assume ID formats are identical across all backends.

## 25. Lab Exercise D — Finding Traces Without an ID

**Objective:** use Tempo Search builder/TraceQL.

1. Select the Tempo data source and Explore.
2. Query type Search.
3. Filter Resource service name `checkout`.
4. Add duration or HTTP status filters if the data has those attributes.
5. Pick a time range that contains data.
6. Run query, open a resulting trace.
7. Select Copy query to TraceQL editor (if supported by the UI) and read the generated query.

Example query to adjust according to actual attributes:

```traceql
{ resource.service.name = "checkout" && span.http.status_code >= 500 }
```

**Pass criterion:** distinguish condition-based Search from exact single-ID lookup.

## 26. Lab Exercise E — Opening a Tempo Trace from Loki Logs

**Objective:** configure Derived fields for trace IDs.

1. Use a lab log containing a `trace_id` field.
2. In the Loki data source, add a TraceID Derived field.
3. Use Regex in log line with a capture group matching the format.
4. Enable Internal link and select the Tempo data source.
5. Use `${__value.raw}` as the query value.
6. Use Show example log message to test.
7. Open a log line, click the link, and verify the trace ID is passed intact.

**Pass criterion:** the link opens the right trace; understand that links do not create traces and retention/permissions must be checked.

## 27. Lab Exercise F — Cross-Checking from a Tempo Span Back to Loki Logs

**Objective:** configure the reverse direction to investigate the same request.

1. Open Tempo data source settings.
2. Select the target Loki data source under Trace to logs.
3. Map tags like `service.name` to the corresponding Loki label if the actual schema allows.
4. Set appropriate span start/end time shifts, e.g., widening by a few seconds on both sides.
5. Enable Filter by trace ID if logs contain the trace ID.
6. Open a trace and select span → Logs for this span.
7. Verify the Loki query returns logs matching service/time/trace ID.

**Pass criterion:** understand why both the Tempo side and Loki Derived fields side must be configured for bidirectional correlation.

## 28. Lab Exercise G — Handling No Data and Trace Not Found

**Objective:** distinguish ID, time range, retention, ingest, and permission errors.

With a known lab trace ID, check in order:

1. Check ID length/characters and confirm it is a Trace ID.
2. Check data source/UID and environment.
3. Check authentication/tenant.
4. Widen the time range for Search if using the Search builder.
5. For Tempo TraceID queries, check the Use time range in query setting.
6. Verify the Collector/exporter is sending spans.
7. Check retention and when the trace was created.
8. Check whether the trace is sampled/partial.
9. Inspect the raw trace at the backend if authorized.
10. Document the specific error rather than merely writing "Grafana could not find it."

**Pass criterion:** formulate a testable hypothesis instead of immediately concluding the ID is wrong.

## 29. Lab Exercise H — Drilling Down from Metrics Exemplars and Finalizing the Dashboard

**Objective:** connect observability signals.

1. Pick a Prometheus Time series with configured exemplars.
2. Verify the exemplar contains a trace ID and the target trace data source is right.
3. Click the exemplar to open the trace.
4. From the trace, open logs via Tempo Trace to logs.
5. From logs, open the trace via Loki Derived fields.
6. Compare time range/service/environment across all three sources.
7. Document where correlation fails and why.

If the lab environment has no exemplars, mark N/A and use a trace ID from logs. Do not simulate exemplars by adding trace ID as a Prometheus metric label.

**Pass criterion:** have an investigation path Prometheus → Tempo → Loki and back to the trace, with verified IDs and access permissions.

## 30. Checklist Before Publishing a Trace Lookup Dashboard

1. **Backend:** are traces actually stored in Tempo/Jaeger/Zipkin or another source?
2. **Data source:** is the right plugin/data source type selected?
3. **Query URL:** does it point to the query API rather than the OTLP receiver?
4. **Ingestion:** are SDKs/Collectors sending spans to the backend?
5. **Network:** can the Grafana server reach the backend?
6. **Auth:** do credentials have read permissions?
7. **Tenant:** are headers/tenants correct?
8. **TLS:** are certificates and CAs valid?
9. **Environment:** are staging and prod clearly separated without mix-up?
10. **ID:** is it a valid trace ID, not a span ID/request ID?
11. **Format:** does the ID match backend conventions (OTel 32 hex; Zipkin docs note 16/32)?
12. **Explore:** are the right data source and query type selected?
13. **Time range:** does the Search time range cover the trace?
14. **TraceID params:** is time range filtering restricting the lookup?
15. **Retention:** does the trace still exist?
16. **Sampling:** is it possible the trace was not sampled?
17. **Propagation:** are `traceparent`/context propagated across services?
18. **Completeness:** is the trace missing spans?
19. **TraceQL:** do attributes match the schema?
20. **Search:** are result limits and non-determinism understood?
21. **Loki:** are Derived fields regex/capture groups right?
22. **Tempo:** does Trace to logs map tags/time shifts properly?
23. **Prometheus:** is exemplar mapping right if used?
24. **Privacy:** do trace attributes avoid exposing PII/secrets?
25. **RBAC:** can viewers only read authorized tenants/data sources?
26. **Provisioning:** are data source UID/URL/auth managed properly?
27. **Regression:** have valid ID, invalid ID, expired retention, No data, and 403 been tested?
28. **Runbook:** is there guidance distinguishing ID, ingest, time range, and permission errors?

## 31. Self-Check Questions

**Question 1.** How do Trace ID and Span ID differ?

*Answer:* Trace ID identifies the entire trace; Span ID identifies one specific operation/span.

**Question 2.** In OpenTelemetry/W3C, how many hex characters are Trace ID and Span ID usually?

*Answer:* Trace ID is 32 characters; Span ID is 16 characters.

**Question 3.** Can you paste the entire `traceparent` header into the Trace ID field?

*Answer:* No. Extract only the Trace ID portion from the header.

**Question 4.** Should the Grafana Tempo data source point to OTLP receiver 4318 or the Tempo query endpoint?

*Answer:* The Tempo query endpoint; the OTLP receiver is used to ingest spans from SDKs/Collectors.

**Question 5.** In Tempo Explore, where do you look up a specific trace ID?

*Answer:* Select the Tempo data source, open the TraceQL tab, enter the Trace ID, and click Run query.

**Question 6.** When the ID is unknown but you know the service and HTTP status, what should you use?

*Answer:* Search builder or TraceQL with resource/span attributes and a time range.

**Question 7.** Why might Zipkin accept 16- or 32-character hex IDs?

*Answer:* Those are the trace ID formats documented for the Zipkin query editor; do not apply one format universally across all backends.

**Question 8.** Does Trace not found always mean the ID is wrong?

*Answer:* No. It could be not yet ingested, past retention, wrong tenant, sampling, or time range/filter issues.

**Question 9.** Why might a trace be missing spans?

*Answer:* Broken instrumentation/context propagation, sampling, exporter/ingest failures, or incomplete data.

**Question 10.** What needs to be configured to open a Tempo trace from a Loki log?

*Answer:* Loki Derived fields extracting the trace ID, enabling Internal link, and selecting the Tempo data source.

**Question 11.** What needs to be configured to open Loki logs from a Tempo span?

*Answer:* Tempo Trace to logs, selecting the Loki data source, mapping tags/time shifts, and filtering by trace ID where appropriate.

**Question 12.** Do exemplars represent every request?

*Answer:* No. Exemplars are sample reference points, not an exhaustive list of all requests.

## 32. Official References and Version Notes

Menus/query editors and data source capabilities vary by Grafana/plugin/backend version. Cross-check against your running version:

- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/): supported capabilities, Explore, TraceQL, Search, and integrations.
- [Grafana — Configure the Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/): URL, authentication, streaming, trace correlations, and provisioning.
- [Grafana — Query tracing data](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/): Search builder, TraceQL editor, and trace queries.
- [Grafana — Write TraceQL queries with the editor](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/): querying by Trace ID and editor usage.
- [Grafana — Search traces using the query builder](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-search/): filters, service/span/duration/tags, and time range.
- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): bidirectional Tempo ↔ Loki, Derived fields, and variables.
- [Grafana — Jaeger data source](https://grafana.com/docs/grafana/latest/datasources/jaeger/): query/editor and Jaeger support.
- [Grafana — Jaeger query editor](https://grafana.com/docs/grafana/latest/datasources/jaeger/query-editor/): Search and TraceID queries.
- [Grafana — Zipkin data source](https://grafana.com/docs/grafana/latest/datasources/zipkin/): connecting and supporting Zipkin.
- [Grafana — Zipkin query editor](https://grafana.com/docs/grafana/latest/datasources/zipkin/query-editor/): TraceID queries, 16/32 hex, and cascading selector.
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): TraceId/SpanId representations.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`/`tracestate` structure and context propagation.

Endpoint/ID/attribute examples in this lesson are illustrative data. Replace them with your deployed backend, tenant, schema, and version; do not use example URLs to access production systems.

## 33. Summary

To **select a tracing source and look up by trace ID**, first identify the backend storing traces and use the matching Grafana data source: Tempo for Tempo, Jaeger for Jaeger, Zipkin for Zipkin, or the corresponding plugin for another backend. Distinguish the **OTLP ingestion endpoint** from Grafana's **query endpoint**; verify auth, network, tenant, environment, and retention.

A Trace ID identifies the entire trace; a Span ID identifies a single span. In OpenTelemetry/W3C, a Trace ID is typically 32 hex characters and a Span ID is 16 hex characters. In Grafana Explore, Tempo allows entering the trace ID in the TraceQL editor; Jaeger and Zipkin have dedicated TraceID query types. When the ID is unknown, use Search builder/TraceQL or selectors by service, operation, duration, and attributes.

After opening a trace, inspect the root span, child spans, duration, status, attributes, and call relationships. Combine **Loki Derived fields**, **Tempo Trace to logs**, and **Prometheus exemplars** to pivot between logs, traces, and metrics. If a trace is not found, check the ID, data source, time range, ingest, propagation, sampling, retention, and access permissions before drawing conclusions.

A useful tracing dashboard must guide the investigator to the **right backend, right trace, right environment, and right context**; trace view is evidence for further inspection, not an automatic explanation of an incident's root cause.
