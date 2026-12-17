# Link Patterns Based on Trace ID, Attributes, and Time Range

In the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson covers designing links from traces and spans to logs, metrics, deployments, runbooks, or business systems. A trace shows how distributed operations executed; well-designed links help operators pivot from symptoms in a trace to evidence in other systems without manual searching. Three pieces of data commonly used to construct links are the Trace ID, span/resource attributes, and the execution time range.

Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes them in the Collector pipeline, stores them, and serves query capabilities. Generating deep links in the Jaeger UI, plugins, or observability portals can depend on version and configuration. Therefore, distinguish correlation data instrumented in telemetry from the link-building features of each UI. The patterns in this lesson are applicable integration conventions; placeholder syntax and configuration locations must be verified against the actual extension or interface in use.

## 1. Three Data Sources for Building Links

A useful link typically combines one or more groups of data:

| Source | Example | Used to Open |
|---|---|---|
| Trace ID | trace_id | An exact trace in Jaeger or a trace-correlation tool |
| Span attributes/resource attributes | service.name, http.route, k8s.namespace.name, db.system | Logs, service dashboards, database monitoring, Kubernetes, or runbooks |
| Time range | Span start/end, trace start/end | Logs and metrics within the same incident window |

Each source solves a different problem:

- Trace ID identifies a single distributed execution.
- Span ID identifies a specific operation within the trace.
- Attributes identify the service, operation, environment, dependency, or error type.
- Time range bounds the search space and avoids unrelated results.

Avoid creating only one generic URL for every span. An HTTP server span, a database client span, and a consumer span carry different context. Good links use meaningful attributes for the right span type and provide fallbacks when attributes are missing.

## 2. Direct Linking via Trace ID

The Trace ID is the best correlation key for reopening an entire trace. When a log, event, or alert includes a Trace ID, operators can jump straight to the trace instead of searching by service and time.

A common Query API path for fetching a trace by ID looks like:

~~~text
GET /api/traces/{traceID}
~~~

This is a read API route; the Jaeger UI URL for opening a trace page can vary by version, base path, or reverse proxy. Do not assume UI paths are always identical. Obtain the actual URL from a browser or documentation for your exact Jaeger deployment.

Example of a structured log record:

~~~json
{
  "timestamp": "2026-12-08T10:15:30.120Z",
  "severity": "ERROR",
  "service.name": "checkout-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment provider timeout"
}
~~~

When an on-call engineer receives an alert or inspects this log, linking by Trace ID reveals the span tree, parent-child relationships, timings, and related dependencies. Span ID adds the ability to focus on the exact failing operation if the target UI or tool supports deep linking to a specific span.

Validate the Trace ID format before building a URL. W3C Trace Context uses a 16-byte Trace ID, typically represented as 32 hexadecimal characters; a Span ID is 8 bytes, typically represented as 16 hexadecimal characters. Do not concatenate unvalidated strings into URLs or SQL queries.

## 3. Using Span Attributes to Open the Right Target System

The Trace ID only identifies the trace. To link to the right dashboard or runbook, you need attributes describing the service and operation.

Commonly useful attributes:

| Attribute | Meaning | Example Target Link |
|---|---|---|
| service.name | Service name | Service dashboard |
| deployment.environment.name | Deployment environment | Production/staging dashboard |
| service.namespace | Service group or domain | System catalog page |
| k8s.namespace.name | Kubernetes namespace | Cluster/namespace dashboard |
| k8s.cluster.name | Cluster name if instrumented | Cluster operations page |
| http.route | Normalized HTTP route | Endpoint dashboard |
| rpc.service, rpc.method | RPC service and method | RPC service dashboard |
| db.system, db.namespace | Database type and namespace | Database monitoring |
| messaging.destination.name | Topic or queue | Kafka/queue dashboard |
| error.type | Error category | Error remediation runbook |

Attribute names must follow OpenTelemetry semantic conventions and your instrumentation version. Some attribute names or stability statuses change across versions; inspect actual span data before writing templates.

Prefer stable attributes with bounded value sets and operational meaning. For instance, `http.route` is usually better than a full URL with dynamic query strings. Do not use user IDs, emails, tokens, session IDs, or request payloads as URL components.

## 4. Link Pattern from Trace ID to Logs

Log correlation is often the highest-value link during incident investigation. To find logs belonging to the same operation, record Trace ID and Span ID into logs as structured fields.

Conceptual query pattern:

~~~text
trace_id = "<TRACE_ID>"
AND service.name = "<SERVICE_NAME>"
AND time >= <FROM>
AND time <= <TO>
~~~

Actual field names depend on the logging backend. Some systems normalize to `trace_id` and `span_id`; the OpenTelemetry Logs Data Model defines `TraceId`, `SpanId`, and `TraceFlags`. Configure collectors/agents or log pipelines to preserve and map these fields consistently.

Sample URL for a log explorer:

~~~text
https://logs.example/search?query=trace_id%3D%22{trace_id}%22&from={from}&to={to}
~~~

This is an illustrative URL, not a default URL for Jaeger or any specific log backend. The placeholders `{trace_id}`, `{from}`, and `{to}` simply represent data to substitute; actual template syntax must follow the link feature of the UI/plugin in use.

If the log backend does not support searching by Trace ID, you can combine service, environment, and time range to narrow results. However, this is less precise and may return logs from multiple concurrent requests.

Do not turn Trace ID into a high-cardinality label in every metrics/log indexing system if the backend bills or builds indexes per unique value. Keep Trace ID in a structured field or metadata appropriate to the backend's query capabilities.

## 5. Link Pattern from Attributes to Service Dashboards

When a span includes `service.name` and environment, you can open a service dashboard with filters pre-selected.

Logic pattern:

~~~text
dashboard = base_url
  + "?var-service=" + encode(service.name)
  + "&var-environment=" + encode(deployment.environment.name)
~~~

A good dashboard link should:

- Select the right service and environment.
- Open the standardized dashboard or folder.
- Avoid creating a new dashboard per operation.
- Use filter variables with stable names.
- Provide default values if an attribute is missing.
- Exclude sensitive information from the URL.

If the dashboard supports an operation variable, you can add `http.route` or `rpc.method`. Prefer normalized routes/methods over raw URLs to avoid placing personal data in query strings or exploding variable values uncontrollably.

For example, a span with `service.name=checkout-api`, `deployment.environment.name=production`, and `http.route=/orders/{orderId}` can open the production checkout dashboard filtered to the orders endpoint. The `{orderId}` in the route is a normalized route placeholder, not a real order ID.

## 6. Linking by Span or Trace Time Range

Logs and metrics are typically queried by time range. A trace provides a start timestamp and duration, from which a search window around the operation can be computed.

Simple formula:

\[
t_{\text{from}} = t_{\text{start}} - \Delta_{\text{before}}
\]

\[
t_{\text{to}} = t_{\text{end}} + \Delta_{\text{after}}
\]

For example, a span starts at 10:15:30.120 UTC and lasts 800 ms. Adding 2 minutes before and 3 minutes after yields a logs/metrics window of roughly 10:13:30.120 to 10:18:31.920 UTC.

Leading padding reveals causes preceding the request, such as queue buildup or dependency errors starting before the span. Trailing padding captures retries, cleanup, events, or consequences after the request completes.

Do not use the same fixed window for every investigation type. For a short database span, a few minutes may suffice; for an asynchronous workflow, extend the window until the consumer finishes processing the message. If a trace spans services across timezones or hosts, use standard UTC timestamps and verify clock synchronization.

Some systems accept Unix milliseconds, while others take Unix seconds or ISO 8601. Verify units and formats; confusing seconds with milliseconds can shift queries by decades.

## 7. Linking from Traces to Metrics and Exemplars

A trace shows a single execution; metrics show trends across many executions. A link from a span to a metrics dashboard should pass service, operation, and time range to view that request within overall load context.

Useful filter dimensions:

- Service and environment.
- Normalized operation or route.
- Dependency or database system.
- Time range around the trace.
- Error type or status class if metrics include those dimensions.

Some metrics systems support exemplars: a histogram or counter data point can hold a Trace ID reference. When the UI supports exemplars, operators can jump from an anomalous latency point to a sample trace. Conversely, links from traces to metrics typically use service/operation/time range.

Do not add Trace ID as a standard label across all time series. Doing so creates massive cardinality. Exemplars or dedicated trace correlation mechanisms are more appropriate when supported by the backend.

## 8. Linking by Dependency and Span Kind

The attributes to use depend on span kind and operation type:

| Span Kind | Potentially Useful Attributes | Target Link |
|---|---|---|
| HTTP SERVER | http.route, http.request.method, service.name | Endpoint dashboard, service logs |
| HTTP CLIENT | server.address, server.port, http.route if present | Dependency or upstream dashboard |
| RPC | rpc.service, rpc.method, peer attributes | RPC service dashboard |
| Database CLIENT | db.system, db.namespace, server address | Database dashboard and runbook |
| Messaging PRODUCER/CONSUMER | messaging.system, messaging.destination.name, operation type | Topic/queue dashboard |
| Kubernetes workload | k8s.cluster.name, k8s.namespace.name, k8s.deployment.name | Workload dashboard or deployment history |

Not every span carries all of these attributes. Instrumentation may record only a subset; semantic conventions evolve across versions; processors may strip certain attributes due to data policies. Templates must handle missing values gracefully instead of producing broken URLs.

For databases, avoid creating links containing raw SQL or query parameters with sensitive data. Use database system, namespace, operation name, or a normalized fingerprint if supported. For messaging, linking to the topic/queue dashboard is generally more useful than linking solely by operation name.

## 9. Linking to Deployments and Configuration Changes

A slow trace may coincide with a release, rollout, configuration change, or pod restart. If spans/resources carry environment and workload details, you can link to deployment history.

Usable attributes depend on instrumentation:

- service.name
- deployment.environment.name
- service.version
- k8s.cluster.name
- k8s.namespace.name
- k8s.deployment.name
- k8s.pod.name

A deployment link should open rollout history for the right cluster, namespace, and workload over the time window around the trace. If the CI/CD system records a release identifier or commit SHA as a resource attribute, it can be used to open the exact release.

Avoid using pod names as long-term keys if pods churn continuously or names carry unstable deployment metadata. Use deployment/workload and version to compare across pods. For release links, verify whether version values are emitted consistently across all services and environments.

## 10. Designing Safe and Resilient Templates

Links generated from telemetry may incorporate data influenced by applications or users. Therefore, do not concatenate attribute values directly into URLs.

Principles:

1. **Encode each value:** URL-encode query parameters; do not encode the entire URL in a way that breaks structure.
2. **Allowlist hosts:** Only generate links to approved domains.
3. **Validate ID formats:** Check Trace ID/Span ID against valid lengths and characters.
4. **Normalize time:** Use UTC and match the format/unit expected by the target system.
5. **Keep secrets out of URLs:** Tokens, passwords, cookies, and API keys do not belong in query strings.
6. **Minimize sensitive data:** Do not place emails, user IDs, raw URLs, SQL, or payloads into links without explicit policy approval.
7. **Handle missing attributes:** Hide links or use safe fallbacks rather than generating URLs containing `undefined`.
8. **Verify permissions:** A dashboard link does not bypass target system authorization.

If the template engine supports escaping/encoding, use its built-in functions. If generating links inside an application, use a URL builder library instead of manual string concatenation. Never allow span attributes to determine the hostname or scheme; doing so can introduce open redirects or links to unintended domains.

## 11. Where Links Are Configured in Jaeger and Version Limits

Custom link rendering depends on the Jaeger UI, extensions, distribution, or integrated portal. Do not assume every Jaeger v2 build shares identical template configuration for span tags, Trace IDs, or service attributes.

Before configuring:

- Determine whether the Jaeger UI in use is the bundled Jaeger v2 UI or a custom portal.
- Check exact version documentation for custom links, span links, plugins, or UI extensions.
- Verify placeholder syntax, field names, and encoding behavior supported by the UI.
- Check whether links apply at the trace, span, or service level.
- Determine whether links appear when attributes are missing or invalid.
- Check reverse proxy/base paths to avoid pointing URLs at the wrong host or path.
- Check user permissions for target systems.

If the UI does not support the desired template, links can be built inside an internal portal or integration tool that calls the Query API for trace metadata and constructs URLs to logs/metrics. When doing so, preserve authorization, tenant context, and input validation in the portal.

Do not confuse OpenTelemetry span links with custom hyperlinks. A span link is a telemetry relationship between spans/contexts; a custom hyperlink is a URL allowing operators to open another system. The two features have different purposes and semantics.

## 12. Example Combining Trace ID, Attributes, and Time Range

Suppose a trace has the following details:

~~~yaml
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
span_id: 00f067aa0ba902b7
service.name: checkout-api
deployment.environment.name: production
http.route: /orders/{orderId}
k8s.namespace.name: commerce
start_time: 2026-12-08T10:15:30.120Z
duration: 800ms
~~~

Three independent links can be constructed:

| Link | Data Used | Goal |
|---|---|---|
| Open trace | Trace ID | Inspect span tree and dependencies in Jaeger |
| Open logs | Trace ID + service + time range | Find logs associated with the exact request |
| Open dashboard | Service + environment + operation + time range | Compare latency/errors against concurrent traffic |

Logs query pattern:

~~~text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
AND service.name = "checkout-api"
time range = [10:13:30.120Z, 10:18:31.920Z]
~~~

Dashboard pattern:

~~~text
service = checkout-api
environment = production
operation = /orders/{orderId}
from = 2026-12-08T10:13:30.120Z
to   = 2026-12-08T10:18:31.920Z
~~~

Specific URLs must be constructed according to the query syntax and routes of your actual logs/metrics systems. The examples above only illustrate the data to pass. Avoid passing raw `orderId` values to dashboards when the normalized route suffices for analysis.

## 13. Testing Links Before Broad Rollout

Test links with sanitized real data and edge cases with missing attributes:

1. Trace with complete Trace ID, Span ID, and resource attributes.
2. Trace missing `deployment.environment.name`.
3. Span without `http.route` or `rpc.method`.
4. Trace containing database and messaging spans.
5. Traces with very short and very long durations.
6. Trace with a malformed ID in test data.
7. Attributes containing spaces, Unicode, `&`, `?`, or characters requiring URL encoding.
8. Attributes containing sensitive values that must be stripped.
9. Users lacking access to the target dashboard.
10. Jaeger UI running behind a reverse proxy with a URL prefix.

Verify each link:

- Are the host and scheme on the allowlist?
- Are query parameters properly encoded?
- Is the time range in the right unit and timezone?
- Are service/environment selected properly?
- Does the link open the right tenant and cluster?
- Does the target system return matching results?
- When attributes are missing, is the link hidden or fallen back safely?

Include tests for templates at the application/portal level if links are generated programmatically. If the UI/plugin renders links itself, test directly against the deployed version rather than checking configuration strings alone.

## 14. Trace-Based Link Pattern Checklist

- [ ] Trace ID is used to open the right trace; Span ID is used when the system supports span-level links.
- [ ] Query API routes and UI deep links are distinguished.
- [ ] Logs contain Trace ID/Span ID as structured fields.
- [ ] Dashboard links use normalized service, environment, and operation.
- [ ] Time ranges are derived from span/trace with appropriate padding.
- [ ] Timestamps use UTC and the target system's expected units.
- [ ] Attributes are selected by span kind and semantic conventions.
- [ ] Raw URLs, SQL, user IDs, or sensitive data are never used as query parameters.
- [ ] Values are URL-encoded and hostnames are allowlisted.
- [ ] Missing fields have safe fallbacks or hide links.
- [ ] Metrics links use exemplars when supported, avoiding Trace ID as a high-cardinality label.
- [ ] Deployment links identify the exact cluster, namespace, workload, and version.
- [ ] Custom link syntax is verified against the actual Jaeger UI/plugin/version.
- [ ] OpenTelemetry span links are not confused with custom hyperlinks.
- [ ] Permissions, reverse proxies, tenants, and boundary input cases have been tested.

Links built on Trace ID open the exact execution; attributes select the right service, dependency, and environment; time ranges place the trace in the context of logs, metrics, and deployment changes. Combining these three sources with URL encoding, allowlists, normalized data, and version-verified UI/plugin syntax makes Jaeger v2 a practical navigation hub across observability tools while preserving correlation accuracy and security.
