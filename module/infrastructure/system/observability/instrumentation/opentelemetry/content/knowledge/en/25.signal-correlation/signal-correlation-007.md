# Avoid Putting Request IDs or User IDs into Metric Labels

In a Java/Spring Boot system instrumented with OpenTelemetry, traces, metrics, and logs complement one another. Metrics reveal aggregate trends such as request rate, error rate, and processing duration; traces describe the path of an individual request across multiple services; logs capture detailed events during execution. To correlate the three signals, use a shared Resource identity and trace context, while choosing the right place for unique identifiers such as request ID, trace ID, and user ID.

Never put request IDs or user IDs into metric attributes (commonly called labels or dimensions in backends). Each unique value can create a new time series, increasing cardinality, memory usage, ingestion cost, and query difficulty. Keep metric dimensions to a bounded set of values; place lookup identifiers in structured logs or controlled span attributes, then use trace ID, span ID, and exemplars to navigate from aggregated metrics to specific traces.

## 1. Three Signals Answer Three Different Questions

An observability system typically needs to answer:

- **Metrics:** Is the service slow or failing broadly?
- **Traces:** Which services did a specific request pass through, and which span was slow?
- **Logs:** While that request was running, what events or errors did the application record?

For example, a dashboard shows p95 latency rising for `GET /orders/{orderId}`. Metrics show whether the issue affects many requests. A trace exemplar can lead to a representative trace with a slow database span. Logs stamped with `trace_id` and `span_id` reveal the corresponding error message.

```mermaid
flowchart TD
    A[Spring Boot request] --> B[Metrics: aggregate counts and latency]
    A --> C[Trace: per-request spans]
    A --> D[Logs: contextual events]
    B -->|Exemplar / trace ID| C
    C -->|trace_id and span_id| D
    D -->|request.id when lookup is needed| C
```

Each signal retains a different level of detail. Metrics aggregate over a set of requests; traces and logs retain per-request detail subject to sampling and retention policies. Putting unique IDs into metric dimensions defeats metric aggregation and turns the metric store into a per-request event log.

## 2. How Do Metric Attributes Create Time Series?

In OpenTelemetry, a metric data point has a metric name, Resource, attributes, timestamp, value, and associated aggregation metadata. Backends typically identify a time series by the metric name combined with the set of dimensions/labels and any Resource attributes included in series identity.

For example, a custom request counter may have these dimensions:

```text
app.http.server.request.count{
  service.name="order-service",
  http.request.method="GET",
  http.route="/orders/{orderId}",
  http.response.status_code="200",
  deployment.environment.name="production"
}
```

All GET requests to `/orders/{orderId}` returning status 200 in the same service/environment can be accumulated into a single time series, rather than creating a separate series for each order or each user.

If `request.id` is added to attributes, each request typically has a distinct value:

```text
app.http.server.request.count{request.id="req-a1"}
app.http.server.request.count{request.id="req-b2"}
app.http.server.request.count{request.id="req-c3"}
```

The metric no longer aggregates effectively. Over millions of requests, the system can create millions of short-lived series for a single metric.

## 3. What Is Cardinality?

Cardinality is the number of distinct combinations of dimension values that produce separate series. A metric has low cardinality when its attributes take only a finite, controlled set of values. Cardinality is high when one or more attributes can take a very large number of distinct values, especially unique IDs.

Suppose a request metric has:

- 5 HTTP methods.
- 80 route templates.
- 6 common status codes.
- 3 deployment regions.

The maximum number of combinations across these dimensions is:

\[
5 \times 80 \times 6 \times 3 = 7,200
\]

This is a theoretical upper bound; the actual number of combinations may be lower because not all combinations occur. If `request.id` with 100,000 distinct values is added over the same period, the upper bound jumps to 720 million combinations. Adding `user.id` with hundreds of thousands or millions of values increases series counts even further.

High cardinality causes:

- Increased number of series to store and index.
- Increased RAM and CPU usage in the Collector, backend, and query engine.
- Higher ingestion, storage, and query costs.
- High series churn as every request creates a new series that soon stops receiving updates.
- Dashboards and alerts become hard to aggregate because each series has only a few data points.
- Cardinality limits in the SDK, Collector, or backend may be hit, dropping metric data.

Metrics are designed to aggregate along operationally meaningful dimensions, not to store a dedicated record per request.

## 4. Why Is Request ID Unsuitable as a Metric Dimension?

A request ID is usually generated anew for each request or retry. Its value is nearly unique per event, so every request can create a new series if the ID is used as a metric attribute.

Avoid creating metrics like this:

```text
app.http.server.request.count{
  service.name="order-service",
  request.id="01J..."
}
```

Use dimensions with bounded value sets such as method, route template, status code, and environment:

```text
app.http.server.request.count{
  service.name="order-service",
  http.request.method="GET",
  http.route="/orders/{orderId}",
  http.response.status_code="500"
}
```

When you need to look up a specific request, record `request.id` in structured logs or span attributes. When logs/spans carry trace context, you can search by request ID and then open the related trace. Metrics retain their ability to aggregate by route and outcome.

## 5. Why Is User ID Unsuitable as a Metric Dimension?

User IDs typically have a large value set that grows over time. A system can have hundreds of thousands or millions of users; keying metrics by user ID creates enormous series counts even if each user sends only a few requests.

Avoid using:

```text
checkout.failure.count{user.id="user-928374"}
```

Instead, use bounded business groupings:

```text
checkout.failure.count{
  customer.tier="premium",
  payment.method="card",
  error.type="payment_declined"
}
```

When investigating a specific user is required, record an identifier permitted by data policy in logs or traces with appropriate access controls and retention. Hashing the user ID does not automatically solve the problem: the hashed value still has nearly the same cardinality as the original user ID and can be correlated for re-identification if the input domain is predictable.

## 6. Distinguishing Low-Cardinality and High-Cardinality Attributes

A practical rule is to include in metrics only attributes with bounded, normalized value sets that aid aggregate analysis.

| Attribute | Usually suitable for metrics? | Reason |
|---|---|---|
| `http.request.method` | Yes | Bounded set of methods |
| `http.route` | Yes, if using route template | Route set is controlled by the application |
| `http.response.status_code` | Yes | Finite domain of status codes |
| `deployment.environment.name` | Yes | Small set of environments |
| `cloud.region` | Yes | Bounded set of deployment regions |
| `service.name` | Yes | Managed service identifier |
| `error.type` | Conditionally | Should be normalized into a bounded set of error categories |
| `request.id` | No | Nearly unique per request |
| `trace_id` | No | Every trace has its own identifier |
| `span_id` | No | Every span has its own identifier |
| `user.id` | No | Large value set, potentially sensitive |
| `session.id` | No | Many values, constantly changing |
| `order.id` | No | Unique business identifier per order |
| Raw URL path/query string | Usually no | May contain IDs, tokens, or arbitrary values |
| Exception message | No | Free-form text, may contain sensitive data |

Low-cardinality does not just mean "currently few values." Consider whether values can grow with users, requests, orders, sessions, or client-controlled input. An attribute with 20 values today that is unbounded by design can still become high-cardinality in the future.

## 7. Using Route Templates Instead of Raw URLs

HTTP instrumentation must distinguish between a route template and the actual path. A route template describes endpoint structure; a raw path can contain order IDs, user IDs, or tokens.

Examples:

| Actual request | Route template to use for metrics |
|---|---|
| `/orders/10021` | `/orders/{orderId}` |
| `/orders/10022` | `/orders/{orderId}` |
| `/users/abc-123/profile` | `/users/{userId}/profile` |
| `/users/xyz-987/profile` | `/users/{userId}/profile` |
| `/search?q=alice@example.com` | `/search` |

Requests for two different orders still belong to the same route template. When the framework provides the route template, use that value instead of `request.getRequestURI()` or the full URL. Never put query strings into metric attributes, as they can contain search terms, emails, or user data.

If a route template is not supplied by the framework or instrumentation, map requests to a registered set of routes. Do not fall back to the raw path for metrics.

## 8. Correlating Metrics with Traces Using Exemplars

Exemplars allow a metric data point to retain a reference to a trace sample without turning trace ID into a time series dimension. Metrics backends can display exemplars on charts; operators select an exemplar to open the corresponding trace.

```mermaid
flowchart LR
    A[Request processed] --> B[Histogram records duration]
    A --> C[Active span has trace context]
    B --> D[Metric aggregation]
    C --> E[Exemplar holds trace/span context]
    D --> F[Metrics backend]
    E --> F
    F -->|Select exemplar| G[Trace backend]
```

An exemplar is a sampled reference attached to a measurement; it does not create a metric series per trace. This keeps metrics aggregated while still allowing navigation from a data point to a representative trace.

To use exemplars, verify:

- The SDK/metric reader is configured with an appropriate exemplar reservoir/filter.
- Measurements are recorded inside a context with an active span when exemplars should carry trace context.
- The OTLP exporter and Collector preserve exemplars when forwarding metrics.
- The metrics backend and UI support storing/displaying exemplars.
- The trace backend still retains the referenced trace per its retention policy.

Not every measurement gets an exemplar, and not every exemplar points to a still-existing trace. Trace sampling and retention may leave some links unresolvable.

## 9. Keeping Request IDs in Logs and Trace Context

Request ID is useful when investigating a specific request. It can be recorded in structured logs alongside `trace_id`, `span_id`, service identity, and route template.

Example structured log:

```json
{
  "timestamp": "2026-12-05T09:30:00Z",
  "severity": "ERROR",
  "message": "Payment authorization failed",
  "service.name": "order-service",
  "request.id": "req-7f2a91",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "http.route": "/orders/{orderId}",
  "error.type": "payment_declined"
}
```

In the OTel Logs data model, trace ID and span ID are dedicated trace context fields of the log record; the JSON above illustrates a normalized log representation for clarity. With Logback/Log4j, a logging bridge or the Java Agent can populate trace context into MDC so formatters write it to logs. MDC key names and output format depend on the integration/version.

`request.id` can be logged as a searchable log attribute. If received from a client, bound its length, validate allowed characters, and do not trust it as a security identifier. Avoid logging tokens, session secrets, or sensitive data.

## 10. Using Span Attributes for Per-Request Information

A span describes a specific operation, so it can hold selected per-request attributes for investigation within data-policy and telemetry-size limits.

Example:

```java
Span span = tracer.spanBuilder("order.authorize")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("http.route", "/orders/{orderId}");
    span.setAttribute("request.id", requestId);
    span.setAttribute("customer.tier", customerTier);
    authorizeOrder(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

This example illustrates where to place attributes; ensure `tracer`, `requestId`, `customerTier`, and `order` are properly supplied. Do not record raw user IDs or personal data without clear purpose, lawful basis, and proper access controls. When only customer tier is needed, `customer.tier` is usually far more useful than a unique ID.

Span attributes also carry costs: they increase telemetry volume, indexing, and data-exposure risk. High-cardinality attributes can be suitable for trace search in some systems, yet they must be bounded, redacted, and governed by separate retention; never copy all span attributes into metric dimensions.

## 11. Micrometer Observation: Low- and High-Cardinality Key-Values

Spring Boot often integrates Micrometer Observation to create observations for HTTP, database, and application operations. Observation distinguishes two groups of key-values:

- `lowCardinalityKeyValue`: for attributes with a bounded value set that can be exported to both metrics and traces depending on handlers.
- `highCardinalityKeyValue`: for more detailed information, typically exported only to traces and not to metrics.

Example:

```java
Observation observation = Observation.createNotStarted(
        "order.authorize", observationRegistry)
    .lowCardinalityKeyValue("http.request.method", "POST")
    .lowCardinalityKeyValue("http.route", "/orders/{orderId}")
    .lowCardinalityKeyValue("outcome", "SUCCESS")
    .highCardinalityKeyValue("request.id", requestId)
    .start();

try (Observation.Scope scope = observation.openScope()) {
    authorizeOrder(order);
} catch (RuntimeException exception) {
    observation.error(exception);
    throw exception;
} finally {
    observation.stop();
}
```

The example shows request ID placed in the high-cardinality group, while method, route, and outcome are placed in the low-cardinality group. Exactly where high-cardinality key-values are emitted depends on the configured `ObservationHandler` and tracing bridge; verify your actual handlers. Do not treat high-cardinality key-values as a substitute for sensitive-data protection policies.

When using Micrometer metrics directly, never attach request ID to `Counter`, `Timer`, or `DistributionSummary` tags. Calling `tag()` does not control cardinality automatically; choosing safe tags remains the instrumentation author's responsibility.

## 12. OpenTelemetry Metrics API Example with Bounded Dimensions

A custom request Counter can use method, route template, and status code as attributes. The name `app.http.server.request.count` in this example is application-defined; if using HTTP metrics per semantic conventions, use the standard metric for your conventions version, such as `http.server.request.duration` for request processing duration.

```java
AttributeKey<String> methodKey =
    AttributeKey.stringKey("http.request.method");
AttributeKey<String> routeKey =
    AttributeKey.stringKey("http.route");
AttributeKey<Long> statusKey =
    AttributeKey.longKey("http.response.status_code");

LongCounter requestCounter = meter.counterBuilder(
        "app.http.server.request.count")
    .setUnit("{request}")
    .build();

Attributes dimensions = Attributes.of(
    methodKey, "POST",
    routeKey, "/orders/{orderId}",
    statusKey, 200L);

requestCounter.add(1, dimensions);
```

Do not add keys like `request.id`, `user.id`, `order.id`, `trace_id`, or `session.id` to `dimensions`. When those IDs are needed, record them in spans/logs according to policy.

When writing metric instrumentation, define the attribute schema before rollout. Use the same key names, data types, and value sets across services so dashboards can aggregate cleanly. Avoid creating many near-identical metrics just to encode IDs or request data into the metric name.

## 13. Resource Attributes Must Also Be Governed

Resource describes the telemetry emitter such as service, process, host, container, and deployment. Common attributes include:

- `service.name`
- `service.version`
- `service.namespace`
- `service.instance.id`
- `deployment.environment.name`
- `cloud.region`
- `k8s.namespace.name`
- `k8s.pod.name`

Resource attributes can be attached to metric series in the backend. Therefore, never place `request.id`, `user.id`, `session.id`, or `order.id` in the Resource. Resource is created at the service/process level, not as a container for per-request context.

`service.instance.id` and `k8s.pod.name` can increase series counts proportionally to instance/pod count. That is a meaningful operational dimension and is typically bounded by replica count, yet cardinality should still be accounted for at large scale or when pods churn frequently. Never turn every request into a new Resource instance.

## 14. Standardizing Error Types Instead of Using Exception Messages

`error.type` can be helpful in metrics if mapped to a bounded set of error categories. Exception messages often contain free-form data such as order IDs, URLs, SQL, emails, or user inputs, so they should never be used as metric attributes.

Example mapping:

| Exception/input | Standardized metric dimension |
|---|---|
| `PaymentDeclinedException` | `payment_declined` |
| `InventoryUnavailableException` | `inventory_unavailable` |
| `DatabaseTimeoutException` | `database_timeout` |
| `IllegalArgumentException` from invalid request | `invalid_request` |

Avoid putting `exception.message` into metrics or generating dimensions from error text. If messages are needed for investigation, record them in logs/exception events with proper access controls and without secrets.

## 15. Cardinality Limits as an Additional Guardrail

Designing bounded dimensions is the primary defense. Limits can be added in the SDK, Micrometer registry, Collector, or backend to prevent instrumentation bugs from causing runaway cardinality.

Guardrail layers can include:

- Micrometer `MeterFilter` limiting tag values for a meter or denying meters above a threshold.
- OpenTelemetry SDK metric cardinality limits capping the number of attribute combinations retained per instrument via SDK configuration.
- Collector attributes/filter/transform processors dropping or normalizing metric attributes before export.
- Backend cardinality limits or quotas preventing a single tenant from affecting the entire system.

Conceptual example with Micrometer:

```java
registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "http.server.requests",
        "uri",
        100,
        MeterFilter.deny()));
```

Meter and tag names depend on your Spring Boot/Micrometer version and instrumentation. This filter acts as a safety guardrail against unexpected tags; it does not replace using route templates. If every request produces a distinct URI, the system will still hit the limit repeatedly and lose useful metrics.

The Collector can strip an attribute before it reaches the backend, but by then high-cardinality data has already crossed the network and been processed upstream. Therefore, do not rely on the Collector as the sole barrier preventing request IDs or user IDs from entering metric attributes.

## 16. Fields That Should Not Be Used as Metric Dimensions

Avoid the following unless intentionally normalized into a bounded set:

- Request ID, correlation ID, or trace ID.
- Span ID.
- User ID, email, username, or customer ID.
- Session ID, token, API key, or authentication subject.
- Order ID, payment ID, transaction ID, or message ID.
- Raw URL path, query string, or route parameter values.
- SQL queries containing literal values or database parameters.
- Exception messages, stack traces, or payload contents.
- Full IP addresses or full user-agents if they can grow into a large value set.

Values such as IP, user-agent, or tenant ID may be needed for security investigations. Store them in logs/traces or an appropriate event system with separate access controls and retention. For metrics, map them to meaningful categories such as `client.type`, `region`, `tenant.tier`, or `error.category` with controlled value sets.

## 17. Correlating Logs, Traces, and Metrics in an Investigation Workflow

A typical investigation workflow:

1. A dashboard shows `http.server.request.duration` p95 rising on route `/orders/{orderId}`.
2. Select an exemplar on the histogram to open a trace with the corresponding trace ID.
3. In the trace, identify the slow downstream span or span with `ERROR` status.
4. Use `trace_id` and `span_id` to look up the related logs.
5. If investigating a specific customer-reported request, search for `request.id` in logs subject to access permissions.
6. From the log, open the related trace and compare it against other traces for the same route/status.

Metrics do not need request IDs to pinpoint which route is having trouble. Exemplars and trace context provide the path from aggregated numbers to a sample request; logs supply per-request details.

If a trace was dropped by head sampling or tail sampling, the exemplar may no longer have a trace to open. Adjust sampling and retention for investigative needs; never try to solve this by adding trace ID to metric labels.

## 18. Data Protection and Privacy

High cardinality often coincides with identifying data, yet cardinality and privacy are distinct risks. A value can be low-cardinality while still being sensitive; a hashed ID can still identify a user or be correlated across multiple systems.

Before recording request/user IDs in logs or spans:

- Define a specific investigative purpose.
- Record only necessary fields; prefer internal or pseudonymous identifiers where appropriate.
- Never record passwords, access tokens, cookies, API keys, or payment payloads.
- Enforce access controls on trace/log backends.
- Set retention based on operational need and data policy.
- Redact or drop sensitive attributes before export when required.
- Never treat client-supplied IDs as proof of identity.

Do not place personal data into metric labels under the assumption that "metrics are just numbers." Attributes are still stored, indexed, and queried as telemetry data.

## 19. Testing Cardinality in the Application

Unit tests for instrumentation should verify metric attribute schemas, not merely that a Counter value increments.

A test scenario:

1. Generate multiple requests with distinct `request.id` values.
2. Generate multiple requests with distinct `user.id` values.
3. Keep method, route template, status, and environment fixed.
4. Collect metrics using an in-memory reader or appropriate test registry.
5. Verify metric points only contain allowlisted dimensions.
6. Verify series count does not grow with request/user IDs.
7. Verify request ID appears in logs/spans according to policy.
8. Confirm `trace_id`/`span_id` do not appear in metric attributes.
9. Run tests with raw URL paths containing order IDs to ensure route templates are used.

In integration tests, you can send tens of thousands of requests with distinct IDs and monitor active series counts in a test backend. The goal is for series counts to scale only with controlled route/status/service dimensions, not linearly with requests or users.

## 20. Monitoring Cardinality in Production

Monitor these indicators:

- Active series and newly created series over time.
- Series churn or the number of series that stop updating.
- Metric points dropped due to cardinality limits.
- Cardinality by metric name, Resource, and individual attribute keys.
- Ingest volume, index size, query latency, and storage cost.
- Distinct value counts of `http.route`, `user.id`, `request.id`, or unexpected keys if the backend supports cardinality analysis.

Internal metric names and cardinality explorer features depend on the backend. Use your platform's tools to identify which metrics generate the most series. When cardinality spikes, look for newly added attributes in instrumentation, unnormalized routes, or client-controlled values.

Alerts should detect abnormal series growth and dropped metric points. Avoid relying solely on a global threshold; identify the exact service/metric/attribute causing growth to fix it at the source.

## 21. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Active series grow with request rate | `request.id` or trace ID added to metric attributes | Remove IDs from metrics; keep them in logs/traces |
| Cardinality grows with user count | `user.id`, email, or customer ID used as a tag | Use `customer.tier` or bounded business groups |
| HTTP metrics have thousands of URIs | Raw path used instead of route template | Normalize to `http.route` |
| Metric points dropped | SDK/backend cardinality limit reached | Identify the offending attribute and fix instrumentation |
| Dashboard cannot aggregate by route | Inconsistent route/tag values | Use route templates and shared semantic conventions |
| Cannot open a trace from metrics | Exemplars missing or unsupported by backend | Check exemplar pipeline and trace retention |
| Logs do not link to traces | Logging bridge not populating trace context into log records/MDC | Check Java agent, bridge, and formatter |
| User ID exposed in metric backend | Attribute exported before redaction | Remove at instrumentation; add filter as defense-in-depth |
| Cardinality stays high despite Collector filter | SDK and Collector still ingest high-cardinality data before filtering | Fix metric attribute creation at the application source |
| Hashed IDs still create many series | Hashing does not reduce the number of distinct values | Never use hashed IDs as metric dimensions |

## 22. Metric Attribute Design Checklist

- [ ] Every metric has a clear aggregation goal.
- [ ] Attributes are declared according to an allowlist and semantic conventions.
- [ ] HTTP metrics use normalized method, route template, and status code.
- [ ] No request ID, trace ID, span ID, or correlation ID appears in metric attributes.
- [ ] No user ID, session ID, email, order ID, or transaction ID appears in metric attributes.
- [ ] Raw URL path, query string, exception message, or payload are not used as dimensions.
- [ ] Resource describes only service/process/deployment, without request context.
- [ ] Request/user identifiers needed for investigation are stored in logs/traces per data policy.
- [ ] Trace context is populated into logs for correlation.
- [ ] Exemplars are configured when metric-to-trace navigation is needed.
- [ ] Cardinality limits exist as an additional guardrail.
- [ ] Unit/integration tests confirm series count does not grow with unique IDs.
- [ ] Dashboards/alerts monitor active series, churn, and dropped metric points.

## 23. Design Principle

Metrics require dimensions with bounded value sets to aggregate effectively. Request ID, trace ID, span ID, and user ID are unique or high-cardinality and must not be used as metric attributes. Use method, route template, status code, service, environment, and standardized business groupings as metric dimensions.

When investigating a specific request or user is necessary, place the required identifiers in structured logs or span attributes governed by access control, retention, and redaction. Use trace context to link logs to spans and exemplars to navigate from aggregated metrics to sample traces. With OpenTelemetry in Java/Spring Boot, separate low-cardinality and high-cardinality key-values, test series counts across many distinct IDs, and monitor cardinality in production. This separation of roles keeps metrics compact, traces/logs richly contextualized, and cross-signal investigation paths clear.