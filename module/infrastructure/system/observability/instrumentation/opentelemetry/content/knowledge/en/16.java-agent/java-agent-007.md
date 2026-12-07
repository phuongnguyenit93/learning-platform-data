# HTTP, JDBC, Messaging, and Automatically Instrumented Points

OpenTelemetry Java agent can automatically create spans for many popular libraries and frameworks without modifying individual calls in source code. For Java/Spring Boot applications, commonly instrumented points include HTTP server, HTTP client, JDBC, and messaging. As a result, a request can be traced from when it enters the application, through service calls and database queries, to when messages are sent or received.

The Java agent performs instrumentation at JVM startup by transforming the bytecode of supported libraries. The agent creates and configures the OpenTelemetry SDK, manages context propagation, collects attributes following Semantic Conventions, and exports telemetry through an exporter. This gives technical traces quickly, though automatic coverage depends on the agent version, libraries, frameworks, and how the application invokes APIs. Custom business steps may still need manual spans.

## 1. How Does the Java Agent Work?

The Java agent is loaded into the JVM using the `-javaagent` option. The agent installs instrumentation modules to intercept call points of supported libraries, such as servlet requests, HTTP client executions, JDBC statements, or message producers/consumers.

```mermaid
flowchart TD
    A[JVM starts] --> B[Load opentelemetry-javaagent.jar]
    B --> C[Agent configures SDK and instrumentation]
    C --> D[Spring Boot application runs]
    D --> E[HTTP server/client]
    D --> F[JDBC]
    D --> G[Messaging client]
    E --> H[Spans and context propagation]
    F --> H
    G --> H
    H --> I[OTLP exporter]
    I --> J[OpenTelemetry Collector]
```

The agent can create spans without requiring the application to call `tracer.spanBuilder(...)` for every HTTP request or SQL statement. However, the agent only observes libraries and execution paths that have compatible instrumentation. A custom-written library, internal protocol, or unsupported API may not produce spans automatically.

The Java agent is not a Collector. The agent runs inside the application process, creating and exporting telemetry. The Collector is a separate service that receives telemetry from multiple applications, processes it, and routes it to backends.

## 2. Setting Up the Java Agent for Spring Boot

Download the `opentelemetry-javaagent.jar` artifact from a suitable release, then attach the agent to the JVM launch command. For example:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar checkout-service.jar
```

You can configure via environment variables instead of system properties:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

In container deployments, ensure the agent file exists in the image and the `-javaagent` path matches the actual location. The agent must be loaded when the JVM starts; adding configuration after the application is already running does not attach the agent to the existing process.

Deployment notes:

- Choose a Java agent version compatible with the Java, Spring Boot, and library versions in the application.
- Use the same agent version across instances in the same deployment if you want consistent instrumentation behavior.
- Set a stable `service.name` to distinguish services; use `service.version` and `deployment.environment.name` as Resource attributes when needed.
- Configure endpoint, protocol, TLS, and authentication per environment.
- Inspect startup logs to confirm the agent was loaded and the exporter configuration is valid.

## 3. HTTP Server: Measuring Incoming Application Requests

With Spring MVC or Spring WebFlux and supported server frameworks, the Java agent can create a server span when an HTTP request enters the application. This span typically encompasses the server-side request processing duration.

A server span may record:

- HTTP method such as `GET`, `POST`, or `DELETE`.
- Route template, e.g., `/orders/{orderId}`.
- HTTP response status code.
- Server or scheme information according to Semantic Conventions.
- Trace context extracted from inbound headers if headers are valid and the propagator is enabled.

Current HTTP attributes typically use names like `http.request.method`, `http.response.status_code`, `http.route`, `server.address`, and `url.scheme`. Exact names and attribute sets may depend on the semantic conventions version and instrumentation module.

### Route Template vs. Actual URL

Prefer route templates like `/orders/{orderId}` over paths containing real IDs like `/orders/8f91...`. Route templates help group traces by endpoint and avoid unnecessary cardinality. Full URLs or query strings may contain tokens, emails, transaction IDs, or user data; do not enable broad capture without a filtering policy.

The agent cannot automatically understand all business rules inside a controller. If you need to record order type, processing stage, or business decision outcomes, add business spans at the appropriate layer rather than expecting HTTP instrumentation to infer them.

## 4. HTTP Client: Measuring Outbound Service Calls

When the application calls another service using a supported HTTP client, the agent can create a client span around the outbound call. Common libraries in the Java ecosystem include JDK HTTP client implementations, Apache HttpClient, OkHttp, or Spring integrations supported by that agent version.

Client spans help separate internal application processing time from waiting time on downstream services. For example, a `POST /orders` server span may contain a `POST` client span to `payment-api`. If the client span accounts for nearly the entire server span duration, investigate the payment dependency or network path.

When context propagation works:

1. The current request's server span is placed in the Context.
2. HTTP client instrumentation creates a client span as a child span.
3. The propagator injects `traceparent` and configured headers into the outbound request.
4. The receiving service extracts the context and creates a server span continuing the same trace.

```mermaid
sequenceDiagram
    participant U as Caller
    participant A as checkout-api
    participant B as payment-api
    U->>A: POST /orders
    Note over A: Server span A1
    A->>B: POST /payments + traceparent(parent=A2)
    Note over A: Client span A2
    Note over B: Extract A2, create server span B1
    B-->>A: Payment response
    A-->>U: Order response
```

If an HTTP client or internal wrapper is unsupported by the agent, the call may fail to create a client span or fail to auto-inject context. In that case, inspect the actual library and consider manual instrumentation in the outbound adapter.

## 5. JDBC: Measuring Database Operations

The Java agent can instrument JDBC to create client spans around supported database operations. Spans typically reflect statement or operation execution time on the client side, helping detect slow queries and identify which service calls the database.

Information that may appear depending on instrumentation version and semantic conventions includes:

- Database system, such as PostgreSQL or MySQL.
- Namespace/database accessed.
- Operation name such as `SELECT`, `INSERT`, `UPDATE`.
- Server address or port if determinable.
- Query text when instrumentation is configured to collect it and data policy permits.

Current standard attributes may include `db.system.name`, `db.namespace`, `db.operation.name`, `server.address`, and `server.port`. Exact names vary across semantic conventions versions; do not assume every agent version emits the same set of fields.

### SQL Text and Sensitive Data

SQL text can help identify slow queries, but queries or bind parameters may contain emails, account numbers, personal data, or business information. Do not enable broad query text capture in production without clearly defining which fields are allowed and how sanitization works.

Prefer recording operation, database system, and necessary database identifiers. If SQL text is needed, check your version's instrumentation settings, use statement sanitization when supported, and verify bind values are not recorded. Never log connection strings or credentials.

A JDBC span does not represent the full business transaction duration. A transaction may comprise multiple statements, connection pool wait time, application processing, and commit/rollback. If you need to measure the full transaction, add a business span or a span for the appropriate transaction boundary.

## 6. Messaging: Producer and Consumer Spans

In asynchronous architectures, a service may send messages to Kafka, JMS, or another broker; a worker receives and processes the message later. The Java agent can instrument certain client libraries to create spans for publish/send and receive/process operations. Support scope depends on the library, version, and agent instrumentation module.

Common concepts:

- **Producer span**: describes the operation of sending a message to a destination.
- **Consumer span**: describes the operation of receiving or processing a message.
- **Messaging context propagation**: trace context is injected into message headers/properties and extracted at the consumer.
- **Batch processing**: a single processing batch may receive multiple messages belonging to different traces; relationships may require span links rather than a single parent.

Messaging Semantic Conventions can describe the system, destination, operation, and message metadata, such as `messaging.system`, `messaging.destination.name`, and `messaging.operation.type`. Exact attribute sets depend on the conventions version and broker type.

```mermaid
sequenceDiagram
    participant A as order-api
    participant K as Kafka
    participant W as fulfillment-worker
    A->>K: Publish OrderCreated + trace context
    Note over A: Producer span
    K->>W: Deliver message
    Note over W: Extract context, create consumer/process span
    W->>W: Reserve inventory
```

Not every broker or connector propagates context the same way. Inspect actual message headers and producer/consumer instrumentation. If the consumer processes in batches, determine the appropriate trace relationship for each message and how instrumentation represents links or parent contexts.

## 7. A Trace Spanning HTTP, JDBC, and Messaging

An order placement flow can be represented as linked technical spans:

| Span | Operation Type | Instrumentation Point |
|---|---|---|
| `POST /orders` | HTTP server | Request entering checkout API |
| `SELECT` or database operation | JDBC client | Reading order or inventory data |
| `POST` to payment API | HTTP client | Calling payment service |
| `INSERT` or database operation | JDBC client | Persisting processing result |
| Publish message | Messaging producer | Emitting `OrderCreated` |
| Process message | Messaging consumer | Worker receiving and processing event |

```mermaid
flowchart TD
    A[HTTP server span: POST /orders] --> B[JDBC client span]
    A --> C[HTTP client span: payment-api]
    A --> D[JDBC client span: persist order]
    A --> E[Messaging producer span]
    E -. trace context .-> F[Messaging consumer span]
    F --> G[JDBC client span: reserve inventory]
```

The actual graph depends on how messages are sent and semantic conventions. Consumer tasks running after the initial request completes may be better modeled as a trace linked via span links or async messaging context rather than keeping the request span open until the worker finishes.

## 8. Enabling/Disabling Instrumentation Configuration

The Java agent provides configuration properties to enable or disable individual instrumentation modules. This is useful when a library is incompatible, spans are duplicated, or data needs to be limited.

Example disabling JDBC instrumentation:

```bash
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
```

Or using a system property:

```bash
-Dotel.instrumentation.jdbc.enabled=false
```

Module configuration names depend on the instrumentation in use; consult the configuration list for the exact Java agent version. You can disable all instrumentation by default and selectively enable individual modules, though this requires careful management to avoid missing a needed instrumentation point.

Do not disable instrumentation merely because many spans appear. First inspect which spans are duplicates, whether they cover the same operation boundary, whether they are valid client/server spans, and whether the trace accurately captures the intended behavior.

## 9. Coordinating the Java Agent with Manual Spans

Auto instrumentation excels at technical boundaries: HTTP, JDBC, messaging. It does not automatically know business semantics such as "check credit limit", "apply coupon", or "select warehouse". You can add manual spans for business steps whose duration or outcome needs investigation.

Example:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Span span = tracer.spanBuilder("orders.validate_credit_limit")
        .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateCreditLimit(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

When the manual span is current, HTTP/JDBC spans created inside by the agent become child spans. This coordination produces traces offering both business and technical views.

Avoid creating manual spans wrapping the exact same HTTP or JDBC operation already instrumented by the agent if the new span adds no semantics. Doing so creates redundant layers in the trace and makes it harder to tell the true duration of the operation. If adding business context, place spans at clear business boundaries.

## 10. Attributes, Cardinality, and Sensitive Data

Auto instrumentation may collect URLs, routes, database metadata, destinations, or partial statements depending on configuration. Before deploying the agent to production, inspect the actual emitted data.

- Prefer route templates instead of raw paths containing dynamic IDs.
- Do not capture query strings or HTTP headers indiscriminately; they may contain tokens and personal information.
- Do not record SQL bind parameters, passwords, or connection strings.
- Use attributes with bounded value sets for metrics; avoid transaction IDs and message IDs as metric dimensions.
- Control message destination and operation names to avoid unexpected dynamic values.
- Use stable Resource attributes like `service.name` and `service.version` to identify the source.

The Collector can filter or transform telemetry, but sensitive data has already left the application before reaching the Collector. Configure minimal capture right at the agent and verify output in a test environment before broad deployment.

## 11. What Auto Instrumentation Does Not Guarantee

The Java agent cannot automatically measure everything in an application. Common limitations:

- Supports only a specific set of libraries/frameworks and versions.
- Custom wrappers, proxies, or clients may obscure the call point expected by instrumentation.
- Custom-built async tasks may not propagate Context without a compatible integration.
- Business logic is not inferred from method names or request payloads.
- Some attributes may be omitted to reduce overhead or because data is unavailable at the instrumentation point.
- Sampling may exclude spans from exported data; missing spans in the backend do not necessarily mean the agent failed to instrument.
- Exporter/Collector failures can happen even when spans were created in the application.

Therefore, distinguish three steps: instrumentation creating spans, the sampler deciding to record, and the exporter shipping data out. Step-by-step diagnosis is faster than looking solely at the backend and concluding the agent does not work.

## 12. Verification After Enabling the Agent

A practical verification process:

1. Confirm the JVM starts with the exact `-javaagent` and has no agent loading errors.
2. Confirm the Resource has the right `service.name` for the service.
3. Send an HTTP request into Spring Boot and check the server span.
4. Make an outbound HTTP call and check the client span and trace context.
5. Run a JDBC query and verify the database span, attributes, and query text comply with policy.
6. Publish and consume a message via a supported broker; check producer/consumer spans and header propagation.
7. Verify span name, kind, parent, attributes, status, and timestamps.
8. Verify the exporter sends OTLP to the Collector; inspect Collector logs/metrics if data does not reach the backend.
9. Repeat when lowering the sampling rate to confirm how missing traces should be interpreted.

Do not test only a successful trace. Also test error requests, timeouts, retries, delayed consumer processing, and message batches if those are important scenarios for the service.

## 13. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No spans at all | Agent not loaded, SDK/exporter unconfigured, or sampler drops data | Check JVM args, agent startup logs, sampler, and exporter |
| HTTP server span exists but client span missing | HTTP client unsupported or call goes through custom wrapper | Identify client implementation and instrumentation version |
| Trace breaks at HTTP downstream | Header not injected/extracted or proxy strips `traceparent` | Check headers at each hop and propagator |
| JDBC span exists but database name missing | Driver or metadata does not supply info, or conventions version differs | Check driver, agent version, and actual attributes |
| SQL text contains sensitive data | Query capture enabled or insufficient sanitization | Disable/limit capture, sanitize at source, and inspect output |
| No messaging spans | Broker client or version unsupported | Check instrumentation list, producer/consumer libraries, and enablement config |
| Messaging trace fails to connect | Message headers do not carry context or consumer fails to extract | Check `traceparent` in message properties/headers |
| Duplicate spans | Agent and manual instrumentation measure the same boundary | Identify ownership of each span and remove overlap |
| Agent generates too much data | Unnecessary instrumentation enabled, high-cardinality attributes, or overly broad sampling | Review modules, capture settings, and sampler |
| Agent works but backend has no data | Exporter, endpoint, TLS, Collector, or backend error | Check pipeline in order: SDK → exporter → Collector → backend |

## Deployment Checklist

- [ ] Java agent is loaded via `-javaagent` before Spring Boot starts.
- [ ] Agent version is compatible with Java, Spring Boot, and used libraries.
- [ ] `service.name`, OTLP endpoint, protocol, and Resource attributes are explicitly configured.
- [ ] HTTP server/client spans and context propagation work properly.
- [ ] JDBC spans record database operations correctly and do not leak query parameters.
- [ ] Messaging producer/consumer spans link context across message headers.
- [ ] Instrumentation modules are intentionally enabled/disabled per agent version.
- [ ] Manual spans add business semantics and do not duplicate automatic spans.
- [ ] URLs, headers, SQL, and message metadata are audited for sensitive data/cardinality.
- [ ] Success, error, timeout, retry, and asynchronous processing paths have been tested.
- [ ] Instrumentation, sampling, and export failures are distinguished during troubleshooting.

The Java agent immediately gives Spring Boot applications technical spans at common boundaries: HTTP server/client, JDBC, and messaging. These spans provide visibility into requests, dependencies, and message flows; context propagation links them into cross-service traces. Combining auto instrumentation with selective business spans, safe capture settings, and verification against the exact agent version produces telemetry detailed enough for diagnosis while keeping costs and emitted data under control.
