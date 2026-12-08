# Structured Logging for Requests and Actions

In an MVC application, logs help the development team understand which components a request passed through, which business operations occurred, and where errors appeared. When only free-form sentences such as “Request failed” or “Something went wrong” are recorded, finding the root cause in production is very difficult: it is unclear which request caused the error, what action the caller was performing, which resources were involved, and whether the log lines belong to the same execution flow.

Structured logging records each event as fields with clear names and types. Instead of storing only a text string, the system records event name, timestamp, severity, request ID, trace ID, route, status, processing duration, and necessary business attributes. Logs can be output as JSON so a centralized system can easily filter, search, aggregate, and alert on them.

This lesson explains how to design a log schema for an MVC application, place logs at request and use-case boundaries, link events via request/trace IDs, handle context in asynchronous flows, protect sensitive data, and test log quality.

## 1. Objectives

After this lesson, you will be able to:

- Explain structured logging and its benefits compared to free-form sentence logs.
- Design an event schema with stable field names.
- Distinguish between request ID, correlation ID, trace ID, and span ID.
- Place logs at the HTTP boundary, application service, and integration points.
- Choose appropriate log levels and avoid logging the same exception multiple times.
- Write JSON logs in a Java/Spring MVC application.
- Propagate MDC context across executors and handle asynchronous flows.
- Reduce the risk of exposing PII, tokens, secrets, and log injection.
- Design log retention, access control, and testing.

## 2. What Is Structured Logging?

Traditional logging typically writes a single string:

~~~text
2026-11-19 10:21:03 ERROR OrderController - Failed to cancel order
~~~

This line indicates an error occurred, but lacks a lot of information. Operators have to search for additional related lines, guess the request ID, or read messages that do not follow a consistent format.

Structured logging records an event as separate fields:

~~~json
{
  "@timestamp": "2026-11-19T10:21:03.412Z",
  "level": "ERROR",
  "service.name": "shop-web",
  "event.name": "order.cancel.failed",
  "message": "Order cancellation failed",
  "request.id": "req-8f1c",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "http.request.method": "POST",
  "http.route": "/orders/{orderId}/cancel",
  "http.response.status_code": 409,
  "order.id": "order-1042",
  "error.type": "OrderStateException"
}
~~~

Fields with stable names allow the logging system to query by `event.name`, `trace.id`, `http.route`, or `error.type` without re-parsing the message sentence.

Structured logging does not mean stuffing every piece of data into JSON. Each event should contain only the attributes needed to answer operational questions or investigate incidents. Do not log the entire request body, entity, or object graph just because the logger can serialize them.

### 2.1. Comparing Free-Form Logs and Structured Logging

| Criterion | Free-Form Logs | Structured Logging |
|---|---|---|
| Content | Arbitrary sentence text | Named and typed fields |
| Search | Usually string-based | Field-based filtering |
| Consistency | Easily differs across layers | Has schema and event name |
| Analysis | Requires message parsing | Can be aggregated directly |
| Correlation | Hard to link lines together | Uses request ID/trace ID |
| Alerting | Easily depends on keywords | Based on event, level, and attributes |

The message is still useful for human reading, but the message should not be the only place containing important information.

## 3. Schema of a Log Event

An event should have a foundational field group and a business-specific field group.

| Field Group | Example | Purpose |
|---|---|---|
| Time | @timestamp | Identify when the event occurred |
| Severity | level | Filter by severity |
| Service | service.name, environment | Identify the log source |
| Event | event.name, message | Describe the action |
| Correlation | request.id, trace.id, span.id | Link events together |
| HTTP | http.request.method, http.route, status_code | Track requests |
| Duration | duration_ms | Analyze latency |
| Actor/scope | actor.id, tenant.id | Identify permitted recording context |
| Business | order.id, payment.id | Find related events |
| Error | error.type, error.code | Classify errors |

Field names should be consistent across the entire system. If one service uses `requestId`, another uses `req_id`, and a third uses `correlation`, querying across the system becomes harder.

You can use an internal convention or a standard schema such as Elastic Common Schema (ECS) or OpenTelemetry semantic conventions. It is not necessary to implement the entire standard schema from the start; what matters is choosing one convention and keeping it stable.

### 3.1. Choosing Meaningful Event Names

An event name describes what happened, usually in the form of noun/subject + action + outcome:

- http.request.completed
- order.created
- order.cancel.rejected
- payment.capture.failed
- report.export.started
- report.export.completed

Avoid overly generic names such as `event`, `action`, `process`, or `error`. Stable event names prevent dashboards and alerts from breaking when the message text changes.

### 3.2. Do Not Put Variable Data in Event Names

You should not create event names like `order-1042-cancelled` or `user-42-login`. IDs must be separate fields. If IDs are inside event names, the number of distinct event types grows continuously and becomes difficult to aggregate.

## 4. Distinguishing Request ID, Correlation ID, and Trace ID

These identifiers are related but have different scopes.

- **Request ID:** identifies a specific HTTP request. Each new request typically gets a new ID.
- **Correlation ID:** identifies a business flow or interaction chain that may span multiple requests and services.
- **Trace ID:** identifies a distributed trace; multiple spans across services can belong to the same trace.
- **Span ID:** identifies a specific operation within a trace.

For example, a user sends a request to create an order. The request passes through the gateway, MVC service, payment service, and message consumer. Each HTTP request or message handling step can have its own span while still belonging to the same trace or having trace links depending on how context is propagated.

~~~mermaid
flowchart LR
    Browser["Browser Request<br/>request.id = R1"]
    Gateway["API Gateway<br/>span = S1"]
    MVC["MVC Service<br/>span = S2"]
    Payment["Payment Service<br/>span = S3"]
    Consumer["Message Consumer<br/>span = S4"]

    Browser --> Gateway --> MVC --> Payment
    MVC -. "Message / trace context" .-> Consumer
~~~

Do not generate a random trace ID yourself as a replacement for distributed tracing if the application already uses OpenTelemetry or Micrometer Tracing. Trace context should be created and propagated according to standards, typically W3C Trace Context (`traceparent`).

Request IDs remain useful when a request has no trace or when you want a short identifier to include in a response header and assist users in reporting errors. A correlation ID can outlive a single request, for example spanning the order creation workflow and post-processing.

Do not blindly trust IDs sent by the client. If accepting `X-Request-ID` from a gateway, accept it only when the gateway is within the trust boundary and the value is validated for length/characters. Otherwise, the server should generate a new ID itself. Do not let clients inject arbitrary strings into logs or response headers.

## 5. Where to Place Logs in MVC Architecture?

Each layer should log the events it clearly understands, avoiding repeating the same information everywhere.

~~~mermaid
flowchart TD
    Client["HTTP Client"]
    Filter["Security / Request Filter"]
    Controller["Controller"]
    App["Application Use Case"]
    Domain["Domain Model"]
    Adapter["Repository / External Adapter"]

    Client --> Filter --> Controller --> App
    App --> Domain
    App --> Adapter

    Filter -. "request started/completed context" .-> Log["Structured Log"]
    Controller -. "HTTP mapping outcome" .-> Log
    App -. "business action outcome" .-> Log
    Adapter -. "dependency failure / timing" .-> Log
~~~

### 5.1. HTTP Boundary

At the boundary, log information related to the request:

- Method and route template.
- Status code.
- Duration.
- Request ID and trace context.
- High-level authentication outcome if needed.
- Request/response size if operationally valuable.

Do not log the full URL with query string if the query might contain tokens, emails, or personal data. Prefer a route template like `/orders/{orderId}` instead of the actual path containing an ID, especially when cardinality needs to be reduced.

A completed request typically needs only one `http.request.completed` event. Request start should only be logged at `DEBUG` or when there is a specific investigative reason; logging both start and complete at `INFO` for every request can significantly increase log volume.

### 5.2. Controller

The Controller understands the protocol and how a request maps to a response. You can log when:

- A request is rejected by boundary conditions.
- An input error needs to be classified.
- A response exhibits special behavior that needs monitoring.

Do not log the same order created event in the Controller, service, repository, and domain. The Controller is not the best place to determine whether a business action has committed successfully.

### 5.3. Application Service / Use Case

The application layer understands the business goal. This is usually the right place to record events such as:

- order.created
- order.cancelled
- payment.refund.requested
- report.export.started

Only record a success event after the operation reaches a successful state according to its contract. If you log “created” before the transaction commits and the transaction then rolls back, the log will misrepresent reality.

If durable audit events need to be recorded alongside a transaction, use an appropriate audit store or transactional outbox; do not treat an `INFO` log line as proof that a transaction committed.

### 5.4. Repository and Adapter

Adapters can log connection errors, timeouts, or abnormal queries. You should not log every SQL statement and every record at `INFO`. Detailed SQL logging can be enabled temporarily in development or during investigation, with policies for masking sensitive data.

A normal query does not necessarily need its own log event if tracing, metrics, or request logs already provide sufficient information. Avoid repeating the same error in the adapter, service, and Controller with three identical stack traces.

## 6. Choosing the Right Log Level

Log levels classify the degree of attention required.

| Level | When to Use | Example |
|---|---|---|
| TRACE | Very fine-grained details, usually enabled only temporarily | Internal steps of an algorithm |
| DEBUG | Information supporting development/investigation | Execution branch or sanitized parameters |
| INFO | Normal events with operational significance | Request completed, order created |
| WARN | Unusual situation that the system can still handle | Retry succeeded, input data rejected |
| ERROR | Failed operation requiring investigation or intervention | Unable to save order due to database error |

Do not use `ERROR` for every `4xx` response. A user sending invalid data or lacking permission can be an expected scenario; it is usually appropriate for `INFO` or `WARN` depending on severity and security policy.

A `5xx` error does not need to be logged at every layer. Choose one place with sufficient context to record the stack trace once, and other layers can add events with error codes or outcomes without repeating the stack trace.

### 6.1. Do Not Use Level as a Substitute for Event Type

`WARN` states severity; `order.cancel.rejected` states what happened. Both are necessary. A request rejected because the user lacks permission might be `INFO` or `WARN` according to operational policy, while the event name still accurately describes the outcome.

## 7. Writing Structured Logs in Java

With SLF4J 2.x, the fluent API allows attaching key-value pairs to a log event:

~~~java
log.atInfo()
    .addKeyValue("event.name", "order.cancelled")
    .addKeyValue("order.id", order.id().value())
    .addKeyValue("actor.id", actor.id())
    .addKeyValue("tenant.id", actor.tenantId())
    .log("Order cancelled");
~~~

Fields are stored separately rather than concatenated into the message string. Choose fields with simple types and clear meaning. Do not pass the entire `actor`, `order`, or entity to the logger because the serializer might record excessive data or invoke getters with side effects.

If the project uses an older SLF4J version, you can use structured arguments supported by the encoder or an internal facade. Avoid manually concatenating JSON strings, as it is error-prone for escaping and data types.

### 7.1. Logging Exceptions

When an operation fails:

~~~java
try {
    paymentGateway.capture(command.paymentId());
} catch (PaymentGatewayException exception) {
    log.atError()
        .addKeyValue("event.name", "payment.capture.failed")
        .addKeyValue("payment.id", command.paymentId())
        .addKeyValue("error.type", exception.getClass().getSimpleName())
        .log("Payment capture failed", exception);

    throw new PaymentCaptureFailedException(exception);
}
~~~

Only log the exception here if the adapter is the best owner of the error and has sufficient context. If the exception will be logged in a higher-level exception handler, the adapter can simply translate or enrich the information without logging the stack trace again.

Do not log `exception.getMessage()` into public fields by default. The message may contain SQL, internal URLs, request data, or credentials. Stack traces must be protected as sensitive operational data.

## 8. Attaching Request ID to MDC

SLF4J's MDC (Mapped Diagnostic Context) allows attaching fields to the current thread's context. Logback or an encoder can include these fields in each log event without passing the request ID through every logger call.

A filter can generate a request ID and put it into MDC:

~~~java
@Component
public class RequestIdFilter extends OncePerRequestFilter {
    private static final String REQUEST_ID = "request_id";
    private static final String REQUEST_ID_ATTRIBUTE =
        RequestIdFilter.class.getName() + ".requestId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String requestId = (String) request.getAttribute(REQUEST_ID_ATTRIBUTE);
        if (requestId == null) {
            requestId = UUID.randomUUID().toString();
            request.setAttribute(REQUEST_ID_ATTRIBUTE, requestId);
        }
        String previous = MDC.get(REQUEST_ID);

        response.setHeader("X-Request-ID", requestId);
        MDC.put(REQUEST_ID, requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            if (previous == null) {
                MDC.remove(REQUEST_ID);
            } else {
                MDC.put(REQUEST_ID, previous);
            }
        }
    }

    @Override
    protected boolean shouldNotFilterAsyncDispatch() {
        return false;
    }
}
~~~

This example always generates a new ID on the server. If the system needs to accept an ID from a trusted gateway, validate its format and length before using it; do not accept arbitrary headers from the Internet. Register the filter at the proper position in the filter chain and verify its ordering with Spring Security.

`OncePerRequestFilter` has default behavior for async dispatch; the example overrides it so the filter runs again on asynchronous dispatch and attaches MDC to the thread handling that dispatch. However, it does not automatically propagate MDC into a worker thread executing an async task before the dispatch completes.

The request ID is stored in a request attribute so that async dispatch reuses the same ID instead of creating a new ID for the same HTTP request. Each independent HTTP request still receives its own ID.

MDC relies on `ThreadLocal`. Always remove or restore values in `finally`, because servlet threads are reused across requests. If the context is not cleaned up, logs from a subsequent request may carry the wrong request ID.

## 9. Logging with Async Tasks and Background Jobs

When work runs on another thread, MDC does not follow automatically. If using an executor, you can capture the context at submission time and restore it in the worker.

~~~java
public class MdcTaskDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> submittedContext = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previousContext = MDC.getCopyOfContextMap();

            try {
                if (submittedContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(submittedContext);
                }

                task.run();
            } finally {
                if (previousContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previousContext);
                }
            }
        };
    }
}
~~~

Register the decorator with the executor:

~~~java
@Bean
ThreadPoolTaskExecutor applicationExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(24);
    executor.setQueueCapacity(200);
    executor.setTaskDecorator(new MdcTaskDecorator());
    executor.setThreadNamePrefix("application-");
    return executor;
}
~~~

The pool values are just examples. With `CompletableFuture`, pass the configured executor instead of using the default common pool if you want to control context and resources.

For jobs that outlive the initial request, do not rely solely on the request ID. Store `job.id`, `correlation.id`, and appropriate trace context in metadata/messages. When a worker starts, reconstruct the context from the validated message and clear it after processing. Do not keep the entire request MDC map in a long-running job if those fields have become stale or unnecessary.

If using Reactor/WebFlux, execution can switch threads continuously; `ThreadLocal`-based MDC does not work automatically as in the thread-per-request model. Use Reactor Context and the corresponding tracing/logging integration instead of assuming MDC is always present.

## 10. Combining Logs with Distributed Tracing

Logs answer “what happened?”; traces answer “which components did a request pass through and where was time spent?”; metrics answer “how often did it happen and what is the trend?”.

| Signal | Used to Answer |
|---|---|
| Logs | Specific events, errors, context, and outcomes |
| Metrics | Rates, counts, latency percentiles, utilization |
| Traces | Path and duration of each span across multiple services |
| Audit records | Who performed a critical action, on which target, and with what outcome |

In Spring Boot, Micrometer Observation/Tracing or OpenTelemetry can create and propagate trace context. When configured, `traceId` and `spanId` can appear in MDC or the log exporter. Do not generate these fields independently of the tracing SDK, as they will not match the trace backend.

For example, a log may contain:

~~~json
{
  "event.name": "inventory.reserve.completed",
  "request.id": "req-2d4a",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span.id": "00f067aa0ba902b7",
  "inventory.item_id": "sku-100",
  "duration_ms": 18,
  "outcome": "success"
}
~~~

Do not log arbitrary trace baggage or metadata without evaluating sensitive data and cardinality. Trace sampling also means not every request has a full trace; request IDs and log events remain useful when a trace is not sampled.

## 11. Configuring JSON Logging

Logback can use a JSON encoder to output each event as a JSON line. A minimal configuration with `logstash-logback-encoder` looks like:

~~~xml
<configuration>
    <appender name="JSON_CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder class="net.logstash.logback.encoder.LogstashEncoder"/>
    </appender>

    <root level="INFO">
        <appender-ref ref="JSON_CONSOLE"/>
    </root>
</configuration>
~~~

The project needs to declare the corresponding encoder dependency and configure `logback-spring.xml` appropriately. The encoder can include timestamp, level, logger, thread, MDC, and structured arguments in JSON.

There is no need to serialize log events manually in every class. Let the logging backend format output consistently across the entire application.

### 11.1. Output Example

An event logged using the SLF4J fluent API may be output as:

~~~json
{
  "@timestamp": "2026-11-19T10:21:03.412Z",
  "level": "INFO",
  "logger_name": "com.example.order.CancelOrderService",
  "thread_name": "http-nio-8080-exec-4",
  "request_id": "7e2c0c52-8c2a-4d5e-8f1c-1b0f0a2d7c11",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "event.name": "order.cancelled",
  "order.id": "order-1042",
  "actor.id": "user-42",
  "tenant.id": "tenant-7",
  "message": "Order cancelled"
}
~~~

Exact fields depend on the encoder and configuration. Verify the actual output in the development environment to ensure MDC and key-value pairs are emitted as separate fields rather than merged into a single message string.

## 12. Logging Completed Requests Without Exposing Data

HTTP access logs should prefer route template, method, status, and duration. Do not log the full request target or body by default.

A `HandlerInterceptor` can record duration and route after the handler completes:

~~~java
@Component
public class RequestLoggingInterceptor implements HandlerInterceptor {
    private static final String START =
        RequestLoggingInterceptor.class.getName() + ".start";

    private static final Logger log =
        LoggerFactory.getLogger(RequestLoggingInterceptor.class);

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        if (request.getAttribute(START) == null) {
            request.setAttribute(START, System.nanoTime());
        }
        return true;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {

        Object started = request.getAttribute(START);
        long durationMs = started instanceof Long value
            ? TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - value
            )
            : -1L;

        Object pattern = request.getAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE
        );

        String route = pattern == null ? "unmatched" : pattern.toString();

        log.atInfo()
            .addKeyValue("event.name", "http.request.completed")
            .addKeyValue("http.request.method", request.getMethod())
            .addKeyValue("http.route", route)
            .addKeyValue("http.response.status_code", response.getStatus())
            .addKeyValue("duration_ms", durationMs)
            .log("HTTP request completed");
    }
}
~~~

The interceptor must be registered via `WebMvcConfigurer`. For async MVC, Spring invokes the appropriate callbacks for the asynchronous dispatch lifecycle; test to ensure only a single completion event is logged after the request truly finishes. Do not log completion on the initial dispatch if the request is still being processed asynchronously.

`http.route` should be a pattern like `/orders/{orderId}`. Do not use a raw path containing IDs or query strings as a metric label or a field with uncontrolled cardinality. If the request does not match a handler, use a safe route marker like `unmatched`.

Do not log the body, cookies, authorization header, or session ID. If payload diagnostics are needed, log only sanitized allowlisted fields and enable them only within a controlled scope and duration.

## 13. Protecting Sensitive Data and Preventing Log Injection

Logs can contain sensitive data and are often replicated across multiple systems. Treat logs as a data store that needs protection.

Do not log:

- Passwords, access tokens, refresh tokens, API keys, or cookies.
- Authorization headers or session identifiers.
- Payment card numbers, CVVs, or authentication credentials.
- Full request/response bodies by default.
- Unnecessary personal data such as full addresses, phone numbers, or emails.
- SQL containing sensitive literals or connection information.

If a user needs to be identified, prefer internal IDs or values pseudonymized according to policy. Do not use email or phone number as a default identifier field.

### 13.1. Redaction and Allowlisting

Prefer an allowlist of fields permitted for logging rather than trying to mask every sensitive field after serializing a large object. For example:

~~~java
log.atInfo()
    .addKeyValue("event.name", "profile.updated")
    .addKeyValue("actor.id", actor.id())
    .addKeyValue("profile.id", profile.id())
    .addKeyValue("changed_fields", List.of("displayName", "timezone"))
    .log("Profile updated");
~~~

Only log the names of changed fields, not the old/new values unless there is a clear requirement. If partial data must be logged, have a tested masking policy in place.

### 13.2. Log Injection

If user-controlled data is inserted directly into a log message, newline or control characters can forge multiple log lines or break parser structure.

Use structured fields with a compliant JSON encoder, limit lengths, and sanitize input strings. Do not concatenate raw user input into messages. The JSON encoder handles character escaping, but data and size controls are still necessary.

### 13.3. Do Not Log Secrets in Exceptions

An exception from an HTTP client can contain URLs, query parameters, or headers. Exception messages from a database can contain SQL statements and values. Choose safe exception types and metadata to log; full stack traces should only be accessible to personnel with appropriate operational permissions.

## 14. Operational Logs, Audit Logs, and Metrics

Do not use one log type for every purpose.

- **Operational logs:** support operations and debugging; may have sampling, shorter retention, and detail levels that vary by environment.
- **Audit logs:** record critical actions requiring traceability, such as permission changes, transaction approvals, or sensitive data access. Require integrity, access control, and retention per policy requirements.
- **Metrics:** aggregated figures such as request count, error rate, latency histogram, and queue size. Do not use metric labels containing user IDs or order IDs because cardinality will grow unboundedly.

An `order.cancelled` event in an operational log helps troubleshoot errors. If the system needs evidence of who cancelled an order, an audit record should be stored in a durable mechanism with separate controls. Application logs can be rotated, sampled, or lost when the system fails, so they do not replace an audit store.

## 15. Retention, Access Control, and Cost

Structured logs make searching easier but can also generate large volumes of data. You need to define:

- Which logs are kept and for how long.
- Which environments are allowed to log `DEBUG`/`TRACE`.
- Who is allowed to read logs containing sensitive data.
- How logs are encrypted in transit and at rest.
- How data is deleted or anonymized according to policy.
- Limits on event size and ingestion rate.
- How to sample or reduce repeated logs during a major incident.

Do not enable `DEBUG` system-wide in production indefinitely. An error repeating thousands of times can create a log storm, increasing costs and drowning out critical events. Use rate limiting, deliberate sampling, or periodic logging when appropriate; do not drop mandatory audit events.

## 16. Testing Structured Logging

Logs are part of operability, so they should be tested at an appropriate level.

### 16.1. Verifying Events and Fields

You can use a test appender or Logback's `ListAppender` to capture log events, then verify:

- The event name is correct.
- Required fields are present.
- Request ID/trace ID are attached properly.
- No tokens or prohibited data are present.
- Exceptions are logged at the right place.
- Log levels are appropriate.

Do not assert on the entire message sentence if it might change for wording reasons. Prioritize the event name and stable fields.

### 16.2. Verifying MDC Cleanup

Send two consecutive requests through the same executor/thread pool and verify that the first request's request ID does not appear in the second request's logs. This is an important test because threads are reused.

### 16.3. Verifying Async Propagation

Submit a task via an executor with a `TaskDecorator` and verify that the request/correlation ID is preserved in the worker. After the task completes, verify that the worker's MDC is restored or cleared so context does not leak to the next task.

### 16.4. Verifying Sensitive Data Protection

Use fixtures with fake tokens, emails, and secret data; verify they do not appear in serialized logs. This test helps detect when a new DTO is accidentally logged in full.

### 16.5. Verifying JSON Format

In an integration test or logging configuration check, parse an output line and verify it is valid JSON, timestamp and level are correct, and key-value pairs appear as separate fields. Do not rely solely on visual inspection of logs.

## 17. Common Design Mistakes

### Logging Only Free-Form Messages

Messages without stable fields make searching and aggregation dependent on wording. Define event names and separate attributes.

### Logging at Every Layer

An exception logged in the adapter, service, Controller, and global handler produces multiple identical stack traces. Choose one owner to record the full error.

### Using Request ID Instead of Trace ID

A request ID only identifies a single request; it does not automatically describe spans across multiple services. Use standard tracing context when distributed tracing is needed.

### Letting MDC Leak Between Requests

Failing to clear `ThreadLocal` in `finally` causes reused threads to carry old context. Always restore or remove it.

### Assuming MDC Propagates Automatically Across Async

An executor or reactive pipeline can switch threads. You need a `TaskDecorator`, context propagation, or a mechanism appropriate for the runtime.

### Logging Full Request Bodies and Entities

This can expose PII, tokens, and secrets and produce huge logs. Choose an allowlist of fields.

### Putting IDs into Metric Labels

Unique IDs create high cardinality and consume heavy metric system resources. Use IDs in logs/traces; metrics should use labels with bounded value sets.

### Using Operational Logs as an Audit Trail

Logs can be rotated, sampled, or modified by users with system access. Actions requiring evidence must have a dedicated audit store and integrity policy.

### Not Verifying Actual JSON Output

A logger configuration might print key-value pairs into the message instead of separate fields. Parse the actual output in an integration environment.

## 18. Process for Designing Structured Logging

When adding logging for an MVC feature, follow this sequence:

1. **Identify the operational questions.** Need to know which request, which action, what outcome, or which dependency failed?
2. **Define the event name.** Use a stable name describing the event that occurred.
3. **Select fields.** Timestamp, level, service, request/trace ID, route, actor/resource ID, and duration as needed.
4. **Choose the boundary that owns the event.** HTTP boundary logs request outcomes; application logs business actions; adapter logs integration-specific errors.
5. **Choose the level.** Do not use `ERROR` for every expected case.
6. **Propagate context.** Use tracing context and request/correlation ID; propagate across executors or messages.
7. **Limit data.** Allowlist, redaction, length limits, and no secrets.
8. **Output consistent JSON.** Use a stable encoder and schema.
9. **Set retention and read permissions.** Protect logs as operational data.
10. **Test.** Verify fields, JSON, MDC cleanup, async propagation, and no sensitive data leakage.

Before finishing, ask yourself:

- Can logs be filtered by event name, request ID, and trace ID?
- Do route names use templates instead of URLs with variable data?
- Is a business action logged repeatedly across multiple layers?
- Is an exception's stack trace logged exactly once?
- Is MDC cleaned up after requests and tasks?
- Is context propagated across executors or messages?
- Are there any tokens, PII, or sensitive bodies in the logs?
- Are audit events stored with an appropriate durable mechanism?
- Can the JSON output be parsed and queried by separate fields?

## 19. Conclusion

Structured logging turns logs from hard-to-search prose into events with a clear schema. In an MVC application, the HTTP boundary records request information; the application service records business action outcomes; adapters record dependency errors or status. Request IDs, correlation IDs, and trace context help link events across multiple threads and services.

A useful logging system needs a stable schema, sensible levels, JSON output, context propagation, and data protection policies. Always clean up MDC, avoid logging secrets, avoid duplicate exception logging, and do not use operational logs instead of an audit store. Combining logs with metrics and traces helps operations teams find incident root causes faster while keeping costs and data risks under control.
