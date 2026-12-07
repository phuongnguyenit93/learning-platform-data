# Semantic Conventions for Common Operations

## Learning Objectives

After this lesson, you will be able to:

- Explain how semantic conventions help applications and libraries name telemetry consistently.
- Distinguish resource attributes, instrumentation scope, and attributes attached to spans, metrics, or log records.
- Choose appropriate span names, attributes, and metrics for HTTP, RPC, databases, messaging, and error handling.
- Apply conventions in Java/Spring Boot applications while controlling cardinality and sensitive data.
- Evaluate semantic convention version changes and test data before promoting to production.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. Semantic conventions form the foundation enabling signals to describe the same operation using mutually understood names and meanings, supporting diagnostics for a request traversing multiple services.

Imagine two services calling an API. The first service records the span attribute `http.status`, the second records `status_code`, and a third records `response`. Even though all three fields may hold an HTTP code, shared dashboards and queries must handle multiple naming schemes. Semantic conventions solve this problem by defining attribute names, data types, and meanings for common operations.

## 1. What Are Semantic Conventions?

Semantic conventions are standardized rules defining how telemetry is described. Conventions can specify:

- Span names and span kinds for an operation.
- Attribute names, data types, and meanings.
- Metric names, units, instrument types, and recommended dimensions.
- Log record fields and how logs correlate with traces.
- Resource attributes describing the service, environment, runtime, or platform.

Semantic conventions are neither a transport protocol nor a storage backend. They describe the meaning of data. OTLP transports telemetry; SDKs and instrumentations produce data following conventions; the Collector can process and route data; and backends store data and provide querying.

When multiple services follow the same conventions, operators can reuse shared queries, dashboards, and alerts. For instance, if all HTTP server spans use `http.request.method`, `http.route`, and `http.response.status_code`, a single query can analyze HTTP errors across many services regardless of how each team might otherwise have named fields.

### 1.1. Scoped and Versioned Conventions

OpenTelemetry maintains semantic conventions across many domains such as HTTP, RPC, database, messaging, exceptions, processes, runtimes, and cloud. Different convention groups can have different stability levels. Attribute or metric names can also be updated as conventions evolve.

Therefore, when implementing, document clearly:

1. The convention group being applied, such as HTTP or database.
2. The version of the instrumentation library/agent producing data.
3. The actual attribute or metric names being emitted.
4. Stability status and migration notes for the corresponding conventions.

Some older conventions are replaced or renamed over time. For example, older database attributes such as `db.system` may appear in telemetry from earlier instrumentations, while newer conventions use more specific fields such as `db.system.name`. Do not rename fields en masse by guessing; check documentation for your exact instrumentation version and inspect actual emitted data.

## 2. Distinguishing Resource, Instrumentation Scope, and Signal Attributes

These three layers of information are often confused, yet they have different lifecycles and scopes.

### 2.1. Resource Attributes: Who Is Emitting Telemetry?

A Resource describes the entity emitting telemetry, typically a service instance or process. The Resource is shared across spans, metrics, and log records emitted by that resource.

| Attribute | Example | Meaning |
|---|---|---|
| `service.name` | `orders-api` | Stable service name. |
| `service.namespace` | `commerce` | Group or domain containing the service. |
| `service.version` | `2.4.1` | Application version. |
| `service.instance.id` | `orders-api-pod-7f9c` | Instance identifier when running instances need distinction. |
| `deployment.environment.name` | `production` | Deployment environment. |
| `telemetry.sdk.name` | `opentelemetry` | SDK generating telemetry. |
| `telemetry.sdk.language` | `java` | Language of the SDK. |
| `telemetry.sdk.version` | SDK version | Version of the SDK in use. |

A Resource should hold information that is relatively stable over the instance lifecycle. Do not put `request.id`, `user.id`, specific URLs, or order IDs into the resource because these values change per request and increase cardinality.

### 2.2. Instrumentation Scope: Which Component Created Telemetry?

Instrumentation scope describes the instrumentation library or component that produced telemetry. It usually has its own name and version. For example, Spring Web instrumentation may create spans under that instrumentation library's scope, while a separate business library has its own scope.

Scope helps distinguish data created by the Java agent, instrumentation libraries, or application code. Scope does not replace `service.name`: resource answers "which service emitted the data?", whereas scope answers "which library instrumented the operation?".

### 2.3. Signal Attributes: What Operation Is Occurring?

Attributes describe a specific span, measurement, or log record. Examples:

| Scope | Example | Meaning |
|---|---|---|
| Span | `http.request.method=GET` | HTTP request method. |
| Span | `http.response.status_code=503` | HTTP response status code. |
| Metric | `http.request.method=GET` | Dimension to group request measurements. |
| Log record | `event.name=order.payment.failed` | Type of logged event. |
| Log record | `error.type=TimeoutException` | Type of error related to the log. |

An attribute may appear on multiple signals if conventions permit and the meaning is identical. However, not every attribute should be copied to every signal. Metrics require dimensions with bounded value sets; spans and logs can carry richer detail while still controlling cost and sensitive data.

## 3. Conventions for HTTP

HTTP is a common boundary in Spring Boot applications. Instrumentation can create server spans when receiving requests and client spans when calling other services.

### 3.1. HTTP Server Span

An HTTP server span represents a service handling an incoming request. The span typically has kind `SERVER`. The span name should reflect the method and route template when the route is known, such as `GET /orders/{orderId}`. When no route template is available, the name may rely solely on the method.

Commonly encountered attributes:

| Attribute | Example | Notes |
|---|---|---|
| `http.request.method` | `GET`, `POST` | HTTP method. |
| `http.route` | `/orders/{orderId}` | Route template provided by the framework/router. |
| `http.response.status_code` | `200`, `404`, `503` | Response code if available. |
| `url.scheme` | `https` | URL scheme. |
| `server.address` | `orders.internal` | Server address per convention context. |
| `server.port` | `8443` | Server port if available. |
| `network.protocol.version` | `1.1`, `2` | Network protocol version. |

`http.route` should be a route template, not a URL with actual IDs. For instance, `/orders/{orderId}` is suitable for grouping metrics; `/orders/928173` can generate a new value per request. If the framework does not supply a route template, do not put raw paths into `http.route`.

### 3.2. HTTP Client Span

An HTTP client span represents an outbound call from the application to another service or endpoint. The span typically has kind `CLIENT`. Useful attributes include method, applicable URL or scheme, server address, port, response status code, and network details per the active convention version.

Do not record query strings or full URLs if they might contain tokens, emails, personal data, or sensitive business data. `url.full` can be helpful when sanitized and controlled, but should not be collected blindly.

### 3.3. HTTP Metrics

HTTP semantic conventions define metrics such as `http.server.request.duration` and `http.client.request.duration`; duration measurements typically use seconds. Instrumentation can record histograms to capture latency distributions.

Dimensions should include fields with reasonable value sets such as method, route template, status code, or specified network attributes. Do not use request ID, raw URL, or query strings as metric dimensions.

### 3.4. Cross-Service Request Example

Suppose `web-api` receives `POST /orders`, then calls `inventory-api` to check stock. The trace might look like:

```text
web-api
  SERVER POST /orders
    INTERNAL order.reserve
      CLIENT GET inventory-api/items/{sku}
```

Spans must share the same trace context across HTTP boundaries. The server span on `web-api` describes the incoming request; the internal span describes business logic; the client span describes the outbound call. Automatic HTTP instrumentation usually already creates server/client spans. Business code should add internal spans only when business semantics are needed beyond what technical instrumentation provides.

## 4. Conventions for RPC

RPC conventions describe remote procedure calls, commonly seen in gRPC or other RPC frameworks. Client/server spans reflect calling a method on a service.

Commonly used attributes in RPC conventions include:

| Attribute | Example | Meaning |
|---|---|---|
| `rpc.system` | `grpc` | RPC system. |
| `rpc.service` | `inventory.v1.InventoryService` | Name of the called service. |
| `rpc.method` | `GetItem` | Method name. |
| `rpc.response.status_code` | RPC status code | Result per the RPC system. |

Names and stability status of some RPC attributes may vary across convention versions. Check the schema of your instrumentation before writing queries that depend on field names.

Do not confuse RPC status codes with HTTP status codes. A gateway may return HTTP 200 while a downstream RPC fails; inspect the span at the right boundary to determine which operation failed. With gRPC, the RPC status code often provides more specific error semantics than HTTP status alone.

## 5. Conventions for Databases

Database instrumentation is usually provided by the Java agent or JDBC/driver instrumentation. Spans describe client operations accessing a database.

### 5.1. Common Attributes

| Attribute | Example | Meaning |
|---|---|---|
| `db.system.name` | `postgresql` | Database management system. |
| `db.namespace` | `orders` | Database or namespace per convention context. |
| `db.operation.name` | `SELECT` | Database operation. |
| `server.address` | `db.internal` | Database server address if available. |
| `server.port` | `5432` | Server port. |
| `db.query.text` | sanitized query statement | Query text if permitted and enabled. |

Database attribute names have evolved across semantic convention generations. Older systems may emit `db.system`, `db.name`, or `db.statement`; newer conventions use more specific names. When upgrading instrumentation, check mappings and migration notes before changing queries or dashboards.

### 5.2. Protecting Query Text

SQL can contain literals, emails, tokens, or customer data. Do not enable full query collection without reviewing security policies. Prefer operation and database system details; if query text is needed, use sanitization or appropriate opt-in settings to strip sensitive literals.

Span names should reflect stable operations rather than full SQL statements or bind parameter values. Database metrics should focus on duration, errors, and operation counts with bounded dimensions.

### 5.3. Database Metrics

Database client conventions include metrics such as `db.client.operation.duration`, typically measuring operation duration in seconds. Use histograms to analyze latency distributions. Group by database system, operation, or appropriate server fields; avoid using query text, dynamic table names, or connection IDs as dimensions if they create high cardinality.

## 6. Conventions for Messaging

Messaging covers sending, receiving, and processing messages via brokers or queuing platforms. Common systems include Kafka, RabbitMQ, JMS, and cloud messaging services.

### 6.1. Attributes and Operations

Common attributes:

| Attribute | Example | Meaning |
|---|---|---|
| `messaging.system` | `kafka` | Messaging system. |
| `messaging.destination.name` | `orders.created` | Topic, queue, or destination. |
| `messaging.operation.type` | `publish`, `process` | Messaging operation type. |
| `messaging.message.id` | broker-assigned ID | Message identifier when appropriate. |
| `messaging.consumer.group.name` | `billing-workers` | Consumer group if applicable. |

Specific attributes depend on the broker type and convention version. Do not put message bodies or secrets into span attributes. Message IDs can have high cardinality; collect them only when useful for diagnostics and never use them as metric dimensions.

### 6.2. Producer, Consumer, and Batching

A producer span describes publishing a message; a consumer span describes receiving or processing a message. Depending on the broker model, there may be separate spans for receive and process. Context is typically injected into message headers so the consumer can extract it and continue the trace.

When a consumer processes a single message, parent-child can represent the direct relationship. When a batch contains messages from many traces, a single span cannot have multiple parents; span links can represent those source relationships. Rely on the broker's instrumentation and operation semantics to pick the right model.

### 6.3. Messaging Metrics

Messaging metrics can measure publish/process duration, message counts, batch size, or backlog depending on the system. Use destination, operation, and consumer group when value sets are bounded. Never use message ID or payload as dimensions.

## 7. Conventions for Exceptions and Errors

When an operation encounters an error, telemetry should capture both the operation type and the error outcome. For traces, exceptions are usually recorded as events on a span with attributes such as:

| Attribute | Example | Meaning |
|---|---|---|
| `exception.type` | `java.net.SocketTimeoutException` | Exception type. |
| `exception.message` | `Read timed out` | Error message if permitted. |
| `exception.stacktrace` | processed stack trace | Stack trace if configured and permitted. |
| `error.type` | error type per operation convention | Error category for analysis. |

In the OpenTelemetry Java API, `span.recordException(error)` records an exception event. If the operation fails, the span status can be set to `ERROR` per the operation's semantics. Do not mark every caught-and-handled exception as an error for the entire request if the application recovered successfully.

Stack traces and exception messages can contain SQL, internal file paths, request payloads, or secrets. Sanitize data and enforce access controls. Never put exception messages into metric labels because they have high cardinality and risk leaking sensitive information.

## 8. Conventions for Java Process and Runtime

Resource attributes help distinguish telemetry by runtime and environment. For Java applications, process/runtime attributes can describe the runtime name and version, process ID, or OS details depending on conventions and instrumentation support.

Examples:

| Attribute | Example | Meaning |
|---|---|---|
| `process.runtime.name` | `OpenJDK Runtime Environment` | Java runtime name. |
| `process.runtime.version` | runtime version | Java runtime version. |
| `process.pid` | process PID | Process identifier on the host. |
| `os.type` | `linux` | Operating system type. |
| `host.name` | host name | Machine or node where the process runs. |

Not every resource detector collects the exact same attribute set. In containers or Kubernetes, host, container, and pod information can vary depending on permissions and detectors. Enable only needed detectors and verify that data does not expose internal topology beyond permitted boundaries.

## 9. Applying Conventions in Java/Spring Boot

### 9.1. Prefer Existing Instrumentation for Technical Operations

The OpenTelemetry Java agent and instrumentation libraries usually already generate spans for HTTP, JDBC, messaging, and popular frameworks. These instrumentations apply semantic conventions for each operation type.

Before writing a custom span for an HTTP or JDBC call, verify whether the agent already creates one. Manually creating an extra span for the same operation produces duplicate spans in the trace and causes confusion. Reserve custom spans for business boundaries that technical instrumentation cannot infer.

### 9.2. Custom Spans for Business Operations

Example of an internal span for inventory reservation:

```java
Span span = tracer.spanBuilder("order.reserve")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.order.channel", channel);
    span.setAttribute("app.inventory.policy", policyName);
    inventoryService.reserve(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

This example assumes `tracer` is injected from the OpenTelemetry API. `app.order.channel` and `app.inventory.policy` are application-specific attributes, not general semantic convention attributes. Teams should use a dedicated namespace, document meanings clearly, and keep value sets bounded. Do not put order IDs into span names or metric dimensions.

### 9.3. Custom Metrics

If no standard metric convention exists for a business measurement, create a custom metric with a clear name and unit:

```java
DoubleHistogram processingDuration = meter.histogramBuilder(
        "app.order.processing.duration")
    .setDescription("Time spent processing an order")
    .setUnit("s")
    .build();

processingDuration.record(durationSeconds, Attributes.of(
    AttributeKey.stringKey("app.order.channel"), channel));
```

This is a custom metric example. If OpenTelemetry already has a semantic convention for a technical operation, use that convention instead of inventing a new metric name. Custom metrics must have consistent units, descriptions, instrument types, and dimensions.

### 9.4. Spring Observation and Micrometer

Spring Observation can produce both metrics and tracing through handlers. When using the Micrometer Tracing bridge with OpenTelemetry, spans created by Observation are forwarded to the OpenTelemetry tracing implementation. Spring/Micrometer conventions may map to a distinct set of attribute or metric names; do not assume all names automatically match OpenTelemetry semantic conventions.

If OTel-compliant data is required, verify the mapping produced by your bridge/instrumentation version. For business operations, `ObservationConvention` or the OTel API can standardize names and attributes. Avoid letting Spring Observation, the Java agent, and custom instrumentation simultaneously create spans for the same boundary unintentionally.

## 10. Cardinality, Privacy, and Data Quality

Semantic conventions standardize names and meanings; they do not automatically guarantee safe or low-cost data. Each signal needs its own rules.

### 10.1. Cardinality

Cardinality is the number of distinct values of a dimension or combination of dimensions. High-cardinality metrics increase time series counts, memory usage, and query cost.

| Value | Use for Metrics? | Use for Traces/Logs? |
|---|---|---|
| HTTP method | Usually suitable | Suitable |
| Route template | Usually suitable if normalized | Suitable |
| HTTP status code | Usually suitable | Suitable |
| Bounded order channel | Potentially suitable | Suitable |
| Request ID | No | Only when needed and controlled |
| User ID/email | No | Avoid or use only under strict data policies |
| Raw URL/query string | Usually no | Only when sanitized and justified |
| Exception message | No | Must be sanitized before recording |

### 10.2. Sensitive Data

Do not collect tokens, passwords, cookies, authorization headers, payment payloads, or personal data simply because instrumentation can read them. Define which fields are allowed, filter at the application or Collector, and restrict backend access.

Collector processors can filter or strip attributes, yet sensitive data that already left the application may still traverse the network or appear in intermediate logs. Source-level control is always essential.

### 10.3. Cross-Signal Consistency

Resource identity should stay consistent across traces, metrics, and logs. If traces use `service.name=orders-api` while metrics use another name, operators struggle to correlate signals. Similarly, route or operation names should share the same meaning across spans and metrics when describing the same operation.

Do not force every attribute onto every signal. Choose by purpose: resources identify the service; span attributes describe the operation; metric attributes form query dimensions; log attributes describe the specific event.

## 11. Migrating and Testing Semantic Conventions

### 11.1. Pre-Upgrade Inventory

When upgrading the Java agent, instrumentation libraries, or Spring Boot, check for semantic convention changes. A new release may rename attributes, change span names, add fields, or change stability status.

A migration process should include:

1. Record current versions of the agent, SDK, instrumentation libraries, and Spring Boot.
2. Sample telemetry before upgrading: span names, attributes, metric names, units, and resources.
3. Read the migration notes for the exact version, especially transitioned or opt-in conventions.
4. Run tests with the new version and compare actual output data.
5. Update dashboards, alerts, queries, and filtering policies if schemas change.
6. Roll out per environment and monitor for missing or duplicated data after upgrading.

Some instrumentations provide opt-in flags to transition from old conventions to new ones. Variable names and supported values depend on component and version; consult the component's migration guide rather than copying configuration from another version.

### 11.2. Testing Span Contents

For manual instrumentation, use an in-memory exporter or test SDK to verify:

- Span name and span kind match the operation.
- Attributes use expected names, data types, and meanings.
- Resource and instrumentation scope are properly attached.
- Parent/child or span links reflect actual relationships.
- Status and exception events are recorded accurately.
- No sensitive data or unexpected cardinality is present.

For the Java agent, run integration tests in a JVM with the agent attached and verify spans from HTTP, JDBC, and messaging. Do not check span counts alone; verify schemas and relationships between spans.

### 11.3. Testing Metrics and Logs

For metrics, verify name, unit, instrument type, attributes, and time series counts. For logs, verify timestamp, severity, body, resource, instrumentation scope, and trace context when an active span exists. Confirm the same operation does not emit duplicate metrics or log records across multiple instrumentation paths.

## 12. Common Design Mistakes

- **Putting everything into the resource.** Resource describes the service instance; request ID and user ID belong to operation scope.
- **Using raw URLs as routes.** Route templates enable grouping; dynamic URLs raise cardinality and leak data.
- **Using query text as span names.** Span names must be stable; query text can contain sensitive literals.
- **Using exception messages as metric labels.** This creates high cardinality and risks exposing secrets.
- **Inventing custom names for attributes covered by semantic conventions.** This reduces dashboard and query reusability.
- **Assuming old attribute names stay valid after upgrades.** Always review migration notes and inspect actual telemetry.
- **Creating custom spans for operations already instrumented by the agent.** This can create duplicate spans or distort trace structure.
- **Assuming the Collector will fix all inconsistent schemas.** The Collector can transform data, but proper conventions should start at the source.

## 13. Self-Assessment Checklist

- [ ] I can distinguish semantic conventions from OTLP, the SDK, the Collector, and the backend.
- [ ] I can distinguish resource, instrumentation scope, and per-signal attributes.
- [ ] I know basic HTTP attributes and use route templates instead of raw paths.
- [ ] I can identify RPC, database, and messaging attributes appropriate for each operation.
- [ ] I know how to record exception events and status without exposing sensitive information.
- [ ] I configure resource attributes consistently across traces, metrics, and logs.
- [ ] I choose dimensions with bounded cardinality for metrics.
- [ ] I check existing instrumentation before writing custom spans.
- [ ] I test span names, kinds, attributes, resources, scopes, and span relationships.
- [ ] I have a migration verification workflow when upgrading the agent, SDK, or framework.

## Conclusion

Semantic conventions give Java/Spring Boot telemetry consistent names and meanings across HTTP, RPC, databases, messaging, exceptions, and runtimes. To use them well, separate resource attributes, instrumentation scope, and per-signal attributes; choose stable routes, operations, and dimensions; control cardinality and sensitive data; and track convention changes across version upgrades. Automatic instrumentation should cover supported technical operations, while custom spans and metrics add valuable business semantics. When schemas are tested and governed, traces, metrics, and logs can be correlated and queried effectively through the Collector and backend.
