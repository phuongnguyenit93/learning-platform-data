# Linking from Spans to Logs, Dashboards, and Internal Tools

A trace shows which services a request traversed and how long each step took. Logs provide event details at the moment of processing. Dashboards show trends and impact across many requests. Internal tools such as a service catalog, deployment pages, runbooks, or incident systems add operational context. When these systems share consistent service identifiers and trace context, an on-call engineer can move from a slow span to its corresponding logs, the service dashboard, and related deployment info without searching manually across multiple interfaces.

Jaeger v2 ingests traces via OpenTelemetry/OTLP and displays traces, spans, attributes, and inter-span relationships. Linking to logs, dashboards, or internal tools requires a consistent data contract: trace ID, span ID, service name, environment, deployment version, and attributes useful for investigation. Jaeger is the trace observation point; the ability to construct deep links to other systems also depends on the Jaeger UI, log backend, dashboards, and internal portal in use. Therefore, design links around stable identifiers and verify the actual URLs of each tool.

## 1. Objectives and Linking Model

Suppose a payment request passes through `checkout-api`, `payment-api`, and a third-party service. Jaeger reveals that the span calling `payment-api` takes a long time. The on-call engineer needs to:

- Open logs emitted during that exact trace or span.
- Open the `payment-api` dashboard for the time window when the request occurred.
- Open the service catalog page to see the owner, repository, and dependencies.
- Open deployment history to see which version was recently rolled out.
- Open the runbook or incident tool to continue handling the issue per procedure.

Links can be organized according to this diagram:

```mermaid
flowchart LR
    J[Jaeger trace / span]
    J -->|trace_id, span_id| L[Log search]
    J -->|service, environment, time range| D[Service dashboard]
    J -->|service.name| C[Service catalog]
    J -->|service + version + time| R[Release / deployment history]
    J -->|service + operation| B[Runbook / incident tool]
    L -->|trace context| J
```

Bidirectional linking is often helpful: opening logs from a span, and jumping back to a trace from a log. Opening a dashboard or service catalog from a span is a one-way contextual link. Not every system supports direct dynamic linking; this can be implemented via dashboard data links, URL templates, UI plugins, or an internal portal acting as a navigation layer.

## 2. Standardizing Identifiers Between Traces and Logs

### 2.1. Trace ID and Span ID as Correlation Keys

Each trace has a Trace ID and each span has a Span ID. The Trace ID ties together spans belonging to the same execution journey; the Span ID pinpoints a single operation. When an application logs while a span is active, the log should carry both values:

| Field | Meaning | Common Format |
| --- | --- | --- |
| `trace_id` | Trace containing the log event | 32 hex characters, representing 16 bytes |
| `span_id` | Active span when the log was written | 16 hex characters, representing 8 bytes |
| `trace_flags` | Trace context flags, including sampled state | 2 hex characters when serialized per W3C |
| `service.name` | Service emitting logs and spans | Stable name such as `payment-api` |
| `deployment.environment.name` | Runtime environment | `production`, `staging`, or standardized environment name |

The OpenTelemetry SDK maintains trace context in the execution context. Log instrumentation or a log appender can read the Trace ID and Span ID from the active span and inject them into structured logs. JSON field names may differ by logging framework or exporter; standardize them in the application or log pipeline to a uniform schema such as `trace_id`, `span_id`, `trace_flags`, `service.name`, and `deployment.environment.name`.

Do not generate a new Trace ID for each log line. Log lines within the same operation must capture the current context. If there is no active span, trace ID/span ID may be absent; do not assign a synthetic ID, as that creates broken links.

### 2.2. Structured Log Example

A JSON log might look like this:

```json
{
  "timestamp": "2026-12-08T15:04:05.123Z",
  "severity": "ERROR",
  "body": "Payment provider request timed out",
  "service.name": "payment-api",
  "deployment.environment.name": "production",
  "service.version": "4.8.2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01",
  "http.request.method": "POST",
  "http.route": "/payments/{paymentId}",
  "error.type": "TimeoutError"
}
```

This is an example of a normalized log schema. Keep data types, attribute names, and ID representations consistent across applications, log pipelines, and search interfaces. Some log systems name fields `trace.id`, `span.id` or `traceId`, `spanId`; map them to a single canonical name at the ingestion or query layer.

### 2.3. Extracting Context from the Active Span

With the OpenTelemetry API in Python, you can read the context from the current span before writing a log:

```python
from opentelemetry import trace

def current_trace_fields():
    span_context = trace.get_current_span().get_span_context()
    if not span_context.is_valid:
        return {}

    return {
        "trace_id": format(span_context.trace_id, "032x"),
        "span_id": format(span_context.span_id, "016x"),
        "trace_flags": format(int(span_context.trace_flags), "02x"),
    }
```

The function above only builds the correlation fields; the application must integrate the result into its structured logger and ensure logs are emitted within an execution context that has an active span. For frameworks supporting OpenTelemetry log correlation or logging instrumentation, prefer standard framework mechanisms over manually propagating context across threads, async tasks, or callbacks.

For background jobs, message queues, or workers, context must be propagated via message metadata. If the consumer fails to extract context, worker logs may lack a trace ID or belong to a different trace. Verify both producer and consumer when building links across asynchronous boundaries.

## 3. Creating Links from Spans to Logs

### 3.1. Log Backend Prerequisites

To search logs by span, the log backend must store correlation fields in a filterable or searchable form. Putting the Trace ID only inside plain-text messages may still be searchable in some systems, but queries will be slower and harder to control compared to structured/indexed fields.

Verify that:

- `trace_id` and `span_id` are parsed into fields rather than buried inside a message string.
- Data types and upper/lowercase casing of hex IDs are normalized.
- `service.name` and environment follow the same conventions as the span Resource.
- Log timestamps include an explicit timezone and are stored at the required precision.
- The log pipeline does not strip correlation fields during parsing, redaction, or enrichment.
- Log access permissions are controlled consistently with trace access permissions.

### 3.2. Building Log Search URLs

Each log backend constructs search URLs differently. A link typically needs these parameters:

| Parameter | Purpose |
| --- | --- |
| Trace ID | Filter all logs within the same trace |
| Span ID | Narrow down to logs of a single span |
| Service | Restrict logs to the service being viewed |
| Environment | Avoid mixing production with staging |
| Time range | Bound the search window around the span's timestamp |

Conceptual URL template example:

```text
https://logs.example.internal/search
  ?trace_id={trace_id}
  &span_id={span_id}
  &service={service.name}
  &from={start_time}
  &to={end_time}
```

This is not a universal endpoint for every log backend. Replace it with the URL/query syntax supported by your organization's log system. URL-encode each query parameter value; do not concatenate raw input strings into URLs. If the backend supports filtering by Trace ID but not Span ID, omit the span parameter or let users open trace results and filter further.

### 3.3. Opening Logs from the Jaeger UI

There are several ways to create links from a span:

1. Use the UI's link or custom link feature if the running Jaeger release supports it and configuration allows it.
2. Use an internal portal that accepts Trace ID, Span ID, service, and time, then redirects to the log backend.
3. Build links inside an external observability platform where Jaeger traces are displayed alongside log data sources.

Do not assume Jaeger UI automatically generates links to arbitrary log backends. Check the capabilities of the deployed UI version, plugins, or portal. If the UI does not support URL templates over span attributes, links can be provided from a dashboard or internal investigation page with access to both Jaeger and the log backend.

## 4. Creating Links from Logs Back to Jaeger Traces

Logs are often where operators start investigating: an `ERROR` line, a request ID, or an alert. When a log contains a Trace ID, you can add a data link to open the corresponding trace.

A Jaeger UI URL typically uses a trace-by-ID path, though base paths and routes may vary behind an ingress, reverse proxy, or across versions. Open a trace in the UI of your running release, copy the actual URL, and use it as a template. Illustrative example:

```text
https://jaeger.example.internal/trace/{trace_id}
```

Do not hard-code an illustrative URL before verifying your deployment's routes. If Jaeger is mounted under a path prefix, links must preserve that prefix. If the system spans multiple clusters or tenants, include environment/cluster in the link to avoid opening a trace with the same ID in the wrong place.

Example data link configuration in a log viewer supporting URL templates:

```text
Label: Open trace in Jaeger
URL:   https://jaeger.example.internal/trace/${__value.raw}
Field: trace_id
```

The variable name `${__value.raw}` is only illustrative syntax used by some dashboards/log viewers; replace it with your tool's actual data link syntax. When generating links, validate the trace ID and escape values. If a log lacks a Trace ID, hide the link or route to a search page with different filters.

## 5. Linking from Spans to Dashboards

Dashboards answer whether a slow span is an isolated request or reflects a broader issue. When opening a dashboard from a span, carry enough context so the dashboard filters to the right service and time window.

### 5.1. Useful Attributes

Attributes commonly useful for dashboard links:

| Attribute | Source | Usage |
| --- | --- | --- |
| `service.name` | Resource | Select dashboard or service variable |
| `deployment.environment.name` | Resource | Select environment |
| `service.version` | Resource | Filter application version |
| `k8s.namespace.name` | Resource | Identify namespace |
| `k8s.deployment.name` | Resource | Select workload |
| `http.route` | Span | Filter route template |
| `http.request.method` | Span | Filter HTTP method |
| `span.start_time` | Span timestamp | Determine time window |
| `span.duration` | Span | Compare latency and percentiles |

Resource attributes describe the service or environment emitting telemetry; span attributes describe the specific operation. Place shared attributes on the Resource when they apply to all spans from that resource. Avoid repeating resource values on every span unnecessarily.

### 5.2. Choosing an Appropriate Time Range

A span has a start time and a duration. The dashboard should open a window surrounding the span, such as a few minutes before and after it. For a long request, the window should cover the entire span plus surrounding context to reveal before/after changes.

Conceptual URL template:

```text
https://metrics.example.internal/d/checkout/overview
  ?var-service={service.name}
  &var-environment={deployment.environment.name}
  &from={start_time_minus_5m}
  &to={end_time_plus_5m}
```

Names like `var-service`, `from`, and `to` must match the specific dashboard. Verify timezone, timestamp units, and how the dashboard interprets relative times. Do not pass microsecond timestamps into a parameter expecting milliseconds.

### 5.3. Required Panels on the Dashboard

A service dashboard opened from a span should include:

- Request rate and error rate by service/route.
- P50, P95, and P99 latency and duration distributions.
- Saturation of CPU, memory, thread/worker pools, and connection pools.
- Retry counts, timeouts, and downstream errors.
- Dependency metrics such as database latency or queue backlog.
- Deployment markers or application versions over time.

If a dashboard does not support filtering by `http.route`, link to the overall service dashboard rather than generating a URL with variables the dashboard does not understand. Ensure metric variable and label names adhere to the same semantic conventions.

## 6. Linking to Internal Tools

Beyond logs and dashboards, spans often carry enough context to open internal tools. For instance, a `payment-api` span can lead to the service catalog, deployment history, source repository, runbooks, or incident records.

| Tool | Data Needed to Build Link | Purpose |
| --- | --- | --- |
| Service catalog | `service.name`, owner/team | View owners, dependencies, repository, and support channels |
| Deployment history | `service.name`, `service.version`, cluster, environment, time | Identify which release was running when the request occurred |
| Runbook portal | Service, operation, or error type | Open relevant remediation guides |
| Incident management | Service, environment, Trace ID, time | Create or open an incident with trace evidence |
| Source browser | Repository, commit SHA, service version | Open source code at the exact version |
| Kubernetes console | Cluster, namespace, workload, Pod | Inspect workload and rollout status |

Prefer building URLs from stable identifiers. For example, `service.name` should point to a unique service catalog entry. If service names are unique only within an environment, include environment or cluster in the lookup key.

Internal URL template examples:

```text
https://catalog.example.internal/services/{service.name}
https://deployments.example.internal/history/{service.name}?env={deployment.environment.name}
https://runbooks.example.internal/search?service={service.name}&operation={span.name}
https://k8s.example.internal/clusters/{k8s.cluster.name}/namespaces/{k8s.namespace.name}/workloads/{k8s.deployment.name}
```

These are illustrative addresses, not URLs of a specific system. Use base URLs, routes, and query parameters provided by internal tool owners. A portal page can accept an authenticated context JSON payload and construct target links itself; this centralizes URL rules and access checks in one place.

## 7. Designing an Attribute Contract for Linking

Durable links depend on a standardized set of named attributes. A minimal contract can be built as follows:

| Group | Recommended Fields | Placement | Requirements |
| --- | --- | --- | --- |
| Trace context | `trace_id`, `span_id`, `trace_flags` | Log record; Trace/Span context | Keep standard ID formats and never invent values |
| Service | `service.name`, `service.version` | Resource | Stable, free of request IDs |
| Environment | `deployment.environment.name` | Resource | Use a standardized set of values |
| Runtime | `k8s.cluster.name`, `k8s.namespace.name`, `k8s.deployment.name` | Resource | Record only when corresponding Kubernetes context exists |
| Operation | `http.route`, `http.request.method`, `span.name` | Span | Prefer route templates; avoid URLs with dynamic IDs |
| Error | `error.type`, status and event | Span/event/log | Do not place sensitive content in attributes |
| Business correlation | Approved non-sensitive IDs | Span/log | Use only under an explicit data policy |

Do not use Trace ID, Span ID, user ID, or order ID as high-cardinality metric labels. They belong in log search and trace correlation; metrics should use bounded dimensions such as service, route template, method, status class, and environment.

### 7.1. Avoiding Sensitive Data in URLs

URLs are routinely recorded in browser history, proxy access logs, audit logs, and analytics systems. Do not place tokens, session IDs, emails, card numbers, credentials, or request payloads in query parameters. Pass only approved observability IDs such as Trace ID and Span ID. If an internal tool requires sensitive data, use server-side authentication and data transfer instead of putting it in the URL.

### 7.2. Normalization and Value Validation

Before creating a link:

- Verify Trace ID/Span ID have the correct length and contain only valid hex characters.
- URL-encode each path segment or query parameter.
- Enforce an allowlist for target hosts; never take hostnames from arbitrary span attributes to prevent open redirects or SSRF.
- Omit links if the service or environment lacks a mapping.
- Do not generate links if the user lacks permission to view the target tool.
- Version URL templates so routes can change without modifying instrumentation.

## 8. Creating a Shared Navigation Layer

When there are many target systems, linking rules should live in a navigation layer rather than hard-coding multiple URLs in applications. This layer can be an internal portal or a deep-link generation service.

Conceptual flow:

```mermaid
sequenceDiagram
    participant U as On-call Engineer
    participant J as Jaeger UI
    participant P as Observability portal
    participant L as Log backend
    participant D as Dashboard
    participant C as Service catalog
    U->>J: Open trace and select span
    J->>P: Open link with trace/span/service context
    P->>P: Validate IDs, environment, and access permissions
    P-->>U: Display related destinations
    U->>L: Open logs filtered by trace/span
    U->>D: Open dashboard by service/time range
    U->>C: Open service owner and runbook
```

The portal can accept a minimal payload:

```json
{
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "service_name": "payment-api",
  "environment": "production",
  "start_time": "2026-12-08T15:04:05.123Z",
  "duration_ms": 850,
  "operation": "POST /payments/{paymentId}"
}
```

The payload carries only approved observability context. The portal must authenticate the user, verify service/environment mappings, build safe URLs, and enforce per-tool permissions. Do not trust client-supplied payloads; re-validate fields and never allow callers to specify an arbitrary host.

## 9. Implementing Links in Dashboards and Log Viewers

### 9.1. Data Links by Trace ID

In Grafana or dashboards supporting data links, you can create a link from the `trace_id` field to Jaeger. Exact configuration depends on the Grafana version and data source. The concept is:

1. A panel displays logs containing a `trace_id` field.
2. A data link reads the field value from the selected log line.
3. A URL template builds the path to the Jaeger UI for the corresponding environment.
4. The user opens the trace and inspects related spans.

Test links with real Trace IDs, verifying URL encoding, base path, and access permissions. If a dashboard spans multiple Jaeger environments, add an environment or datasource variable to pick the right endpoint.

### 9.2. Links from Spans to Dashboards

If the trace UI or plugin supports custom links, configure URL templates using `service.name`, `deployment.environment.name`, and span timing. Otherwise, use a portal or a dashboard page with search controls for service and time range. Avoid linking to a generic dashboard without passing context if the on-call engineer would have to re-select multiple filters manually.

### 9.3. Links to Runbooks and Deployments

A service catalog is usually the right place to manage service → owner/repository/runbook mappings. Instrumentation only needs to emit `service.name` and `service.version`; the portal can look up mappings from the catalog. This avoids embedding every internal tool's URL in every application and allows updating routes when tools are replaced.

## 10. End-to-End Link Testing

Run a test with a request in a staging environment:

1. Generate a request with a server span and at least one downstream span.
2. Write a structured log inside the active span containing `trace_id` and `span_id`.
3. Send the trace via OTLP to Jaeger v2 and send logs to the log backend.
4. Open the trace in Jaeger and record the Trace ID, Span ID, service, environment, and timestamp.
5. From the log viewer, open the data link to Jaeger and confirm the right trace opens.
6. From the trace/span, open log search and confirm results include the right log record.
7. Open the dashboard with the span's service and time range; verify panels show matching data.
8. Open the service catalog, deployment history, and runbook; confirm service/version/environment resolve to the right entries.
9. Test a staging trace and a production trace to ensure links do not cross environments.
10. Test missing fields, invalid IDs, and unauthorized users; links must hide or return controlled errors.

### Test Matrix

| Test Case | Expected Result | Evidence |
| --- | --- | --- |
| Log with valid Trace ID and Span ID | Opens matching trace and related span | Target URL and ID in Jaeger UI |
| Log with Trace ID only | Opens trace without forcing a specific span | Matching Trace ID |
| No active span | Log contains no synthetic ID; trace link hidden | Structured log and UI |
| Wrong service/environment | Does not open dashboard/catalog of another environment | Mapping output and URL |
| Trace past retention | Shows clear not-found or expired state | Query response |
| User lacks log permission | Target denies access per RBAC | Audit/access log |
| URL with special characters | Parameters are properly encoded | Opened URL |
| Jaeger UI route changes | Link template is updated centrally | Regression test |

## 11. Troubleshooting Broken Links

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Log lacks `trace_id` | Log emitted outside span context or logger not integrated | Check active span and log instrumentation |
| Trace ID exists but trace not found | Sampling, retention, export failure, or wrong environment | Search by Trace ID in the exact Jaeger endpoint and time range |
| Trace opens but no logs appear | Log pipeline not parsing fields, wrong mapping, or log lag | Search directly by Trace ID in the log backend |
| Link opens wrong span | Trace ID used instead of Span ID or context misrecorded | Compare span context and parent-child relationships |
| Dashboard shows no data | Wrong time range, timezone, service label, or dashboard variable | Open dashboard manually and compare each parameter |
| Catalog cannot find service | `service.name` violates naming convention or missing mapping | Compare Resource against catalog key |
| Link returns 404 after rollout | UI base path or route changed | Copy trace URL from current release UI |
| Link leads to wrong environment | Host mapping ignores environment/cluster | Check allowlist and routing keys |
| URL breaks on special characters | Query/path parameters not encoded | Check URL encoding |
| Users see unauthorized data | Portal or deep link bypasses target system RBAC | Check SSO, authorization, and audit logs |

When a link breaks, split the problem into three parts: whether correlation data was generated properly, whether the URL template produces the right address, and whether the user has access to the target. Do not modify instrumentation if the fault lies only in the Jaeger UI base path or dashboard mapping.

## 12. Security and Access Control

Traces, logs, and dashboards may contain sensitive information. A convenient link must never expand access beyond the target system's policies.

- Do not place access tokens, cookies, passwords, session secrets, or personal data into span attributes, log fields, or URLs.
- Keep Jaeger, log backend, dashboard, and portal permissions aligned under the organization's SSO/RBAC model.
- Use host and route allowlists for deep links; never let span attributes dictate the target hostname.
- Encode and validate Trace ID, Span ID, service name, environment, and all query parameters.
- Do not embed credentials in URLs; rely on the target tool's session/SSO.
- Emit audit events when the portal generates or opens links to sensitive data if required by policy.
- Apply consistent retention and understand that traces may expire before logs or vice versa.

A Trace ID is not a credential and does not grant permission to view traces by itself. However, IDs can help locate internal data, so avoid publishing them casually in public logs or URLs that may be shared outside the organization.

## 13. Implementation Checklist

- [ ] Applications create spans with OpenTelemetry and propagate context across HTTP/message boundaries.
- [ ] Structured logs read `trace_id`, `span_id`, and `trace_flags` from the active span context.
- [ ] `service.name`, environment, and version are standardized across traces, logs, and dashboards.
- [ ] Log backend indexes trace/span ID and timestamp fields.
- [ ] Jaeger UI deep links are verified against actual URLs of the current release and base path.
- [ ] Log viewer has data links back to Jaeger by Trace ID.
- [ ] Span-to-log links are supported by the UI/plugin or integrated portal and have been tested.
- [ ] Dashboards receive the right service, environment, and time range.
- [ ] Service catalog, deployment history, and runbooks use stable service mappings.
- [ ] URL parameters are encoded, target hosts are allowlisted, and no secrets are included.
- [ ] Access controls of each target system remain enforced.
- [ ] Missing fields, expired traces, wrong environments, and unauthorized users have been tested.

Well-designed links between spans, logs, dashboards, and internal tools turn traces into the starting point of a unified investigation workflow. When identifiers are standardized, URLs are centrally managed, and permissions remain enforced at target systems, operators can pivot from an anomalous span to log evidence, metric trends, and deployment context quickly and accurately.
