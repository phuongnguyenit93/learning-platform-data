# Diagnosing Errors by Tracing a User Action

When a user reports that an action failed, knowing only the URL and approximate time is usually not enough to find the root cause. An action in an MVC application can pass through the Controller, application service, business Model, repository, database, and one or more external services. Errors can occur at any stage; fragmented logs or missing context make it difficult to piece events together into a coherent story.

Trace-based diagnosis is the practice of following an action from the moment a request is received until the application returns a result, by correlating logs, spans, and operational data sharing the same context. Trace IDs find the entire distributed trace; span IDs identify individual steps; request IDs or correlation IDs cross-reference logs and support systems. When designed properly, operators can determine which components a request passed through, where time was spent, which stage initiated the failure, and whether the error affected data or other users.

In MVC, the Controller is the HTTP boundary, the application service orchestrates the use case, the Model protects business rules, the repository/persistence layer accesses data, and the View renders responses. Observability must connect these boundaries without turning logs into storage for sensitive data or generating excessive noise.

## 1. From a User Action to a Trace

Suppose a user selects “Cancel Order” on a detail page. The browser sends `POST /orders/ORD-1001/cancel`. The request goes through these steps:

1. The web server receives the request and creates or accepts the trace context.
2. A filter/interceptor records the request ID, route, method, and start time.
3. `OrderController` validates input and calls `CancelOrderService`.
4. The application service checks permissions and order state.
5. The business Model decides whether the order can be cancelled.
6. The repository updates the order and releases reserved inventory within a transaction.
7. After commit, the application publishes events or creates notifications using the appropriate mechanism.
8. The Controller or exception handler produces a redirect, error View, or HTTP response.

If the database times out at step 6, a good trace shows the request passed through the Controller and service, persistence failed, the transaction rolled back, and the final response was an error. If there is only a single line saying `Request failed`, operators cannot tell where the error started.

```mermaid
flowchart TD
    U[User: Cancel Order] --> H[HTTP request]
    H --> F[Filter / Trace context]
    F --> C[OrderController]
    C --> S[CancelOrderService]
    S --> M[Order Model / Policy]
    S --> R[OrderRepository]
    R --> DB[(Database transaction)]
    S --> E[Event / External service]
    C --> V[View or HTTP response]
    F -. request ID / trace ID .-> C
    C -. trace context .-> S
    S -. trace context .-> R
    R -. span .-> DB
    S -. propagate context .-> E
```

The diagram illustrates the conceptual flow. A real trace may have many child spans, parallel branches, or asynchronous work happening after the HTTP response completes.

## 2. Distinguishing Request ID, Correlation ID, Trace ID, and Span ID

These identifiers are related but not synonymous. Using the right type enables accurate searching and correlation.

| Identifier | Scope | Purpose |
|---|---|---|
| Request ID | One HTTP request or one message delivery | Look up logs for a specific execution |
| Correlation ID | An action or business workflow that may span multiple requests | Link steps sharing the same intent, even across redirects, retries, or async messages |
| Trace ID | A distributed trace containing multiple related spans | Find the entire path across instrumented services and dependencies |
| Span ID | One step inside a trace | Identify a specific Controller, service call, query, or HTTP call |
| Business/operation ID | A business entity or intent, e.g., order ID or payment attempt ID | Reconcile with business data and audits under proper access permissions |

For example, a payment action may create one trace for the initial request, then publish a message for a worker to process. A correlation ID or payment operation ID can connect the request, message, and subsequent retries; each processing step can have its own trace or linked spans per the tracing model. Do not assume an HTTP trace stays open throughout a multi-hour business lifecycle.

### 2.1. Trace ID and Span ID

Trace ID identifies the whole trace. Span ID identifies a unit of work within the trace. A span typically has:

- Operation name, such as `HTTP POST /orders/{id}/cancel` or `db.query`.
- Start time and duration.
- Parent span or link relationship.
- Attributes such as service, route, status, and dependency type.
- Events or exceptions occurring during that interval.

Parent spans represent overall work; child spans represent inner steps. This lets operators see that a request took 900 ms, of which 700 ms was spent in the database and 150 ms in an external service call.

### 2.2. W3C Trace Context

Services can propagate trace context using the standard W3C Trace Context headers. The `traceparent` header has the general form:

```text
traceparent: 00-<trace-id-32-hex>-<parent-span-id-16-hex>-<trace-flags>
```

`tracestate` can carry tracing-system-specific information. Instrumentation libraries typically inject and extract these headers automatically when making HTTP client calls or receiving requests. If implementing manually, follow the standard, validate syntax, and do not generate trace IDs in ways that break parent/child relationships.

Do not put personal data, tokens, emails, or sensitive data into `tracestate` or baggage. Baggage can propagate across many services and expand data leakage exposure.

### 2.3. Correlation ID Does Not Replace Distributed Tracing

Correlation IDs are useful for linking business events or related requests. However, a single ID string in logs does not show step durations, parent-child relationships, or parallel branches. Traces provide that structure.

Conversely, a trace may end when asynchronous work is enqueued. A business correlation ID can still connect the request-creation event with the eventual processing outcome. Many systems use both for their respective purposes.

## 3. Three Signal Sources: Logs, Metrics, and Traces

Observability typically combines three signal types. Each answers a different question.

| Signal | Answers the Question | Example |
|---|---|---|
| Logs | What happened? | Order `ORD-1001` was rejected because current state does not allow cancellation |
| Metrics | How is the system behaving overall? | Order cancellation error rate rose from 0.2% to 8% |
| Traces | Where did a specific request go and which step was slow/failed? | Span `inventory.release` failed after 620 ms |

Do not use logs as a replacement for metrics. Counting log lines by scanning systems is both expensive and hard to define precisely. Nor should you use metrics to store per-user or per-order IDs; metrics require low-cardinality labels. Traces do not replace audit logs because traces may be sampled and are generally not designed as legal records of every business change.

## 4. Placing Observation Points at MVC Boundaries

Observation points should be placed where there is operational and business meaning, avoiding repeating identical information at every layer.

| Component | What to Observe | Example Attributes / Events |
|---|---|---|
| HTTP filter/interceptor | Request start/end, route, method, status, duration | `http.route`, `http.request.method`, `http.response.status_code`, `request_id` |
| Controller | Routing outcome and response kind when web context is needed | `view.name`, `response.kind`, `error.code` |
| Application service | Use-case start/end, key business decisions | `operation=order.cancel`, `outcome=rejected`, `reason=already_shipped` |
| Domain Model | Meaningful state transitions or invariant violations | `order.status.from`, `order.status.to`, `rule.code` |
| Repository/persistence | Query duration, database errors, transaction outcome | `db.operation`, `db.system`, `transaction.outcome` |
| HTTP/message client | Dependency, duration, retries, and outcome | `server.address`, `messaging.destination`, `retry.count` |
| Error handler | Mapping errors to HTTP status and public error codes | `exception.type`, `error.code`, `http.response.status_code` |

There is no need to write a log on every line of code. One request log at the HTTP boundary, a few key business events, and automatic spans for dependencies are usually enough to start. Add detailed logs only when there is a specific operational question to answer.

### 4.1. Request Boundary

A filter or interceptor is the right place to record general request metadata: request ID, trace ID, route template, method, status, and duration. Use route templates like `/orders/{orderId}` instead of full URLs with arbitrary IDs or query strings; this reduces cardinality and avoids logging sensitive data in URLs.

Recording one request-completion log after the response status is determined yields a clean summary record. There is no need to log stack traces in the filter for every exception if the error handler or service layer already logs the same exception; otherwise, one error generates multiple duplicate records.

### 4.2. Controller Boundary

The Controller should log events useful for understanding orchestration outcomes, such as requests rejected by boundary conditions or chosen response types. Do not log full request bodies by default. Bodies may contain passwords, tokens, personal data, or files.

If the request is valid and the use case is invoked, the HTTP span together with the application service span already captures the relationship. Add extra logs only when business-meaningful or needed to diagnose an otherwise opaque branch.

### 4.3. Application Service and Model

The application service knows the operation's meaning, so it can emit events such as `order.cancelled`, `order.cancel.rejected`, or `payment.authorized`. Events should contain approved business codes, outcomes, and stable reason codes.

The business Model should not depend directly on loggers, HTTP requests, or tracing SDKs. Let the application service or adapters record outcomes after invoking the Model. This keeps the domain independent and prevents unit tests from depending on logging infrastructure.

### 4.4. Repository and Database

ORM, JDBC, or database client instrumentation can create spans for queries and record durations. Be careful with SQL statements, bind parameters, and returned data: do not turn on full parameter logging in production if they may contain personal information or secrets.

When a transaction fails, traces should help distinguish query errors, lock timeouts, deadlocks, constraint violations, and connection errors. It is not necessary to write full SQL text into application logs; operation name, database type, and exception type are usually safer.

## 5. Structured Logs to Locate an Action

Structured logs store separate fields instead of merging everything into a prose sentence. Logging systems can filter by `trace_id`, `request_id`, service, route, error code, or operation.

Example JSON log:

```json
{
  "timestamp": "2026-11-19T10:15:30.412Z",
  "level": "ERROR",
  "service.name": "order-service",
  "event.name": "order.cancel.failed",
  "request_id": "req-7f3a",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "http.request.method": "POST",
  "http.route": "/orders/{orderId}/cancel",
  "http.response.status_code": 500,
  "error.code": "ORDER_PERSISTENCE_FAILURE",
  "exception.type": "DataAccessResourceFailureException",
  "duration_ms": 842
}
```

This is a schema example, not data from a specific system. Some fields can follow OpenTelemetry semantic conventions so different tools interpret them uniformly.

### 5.1. Fields to Include

A request log or operational event typically needs:

- `timestamp`: event time, with consistent timezone and precision.
- `level`: severity level.
- `service.name` and deployment environment.
- `event.name`: stable event name.
- `trace_id`, `span_id` if trace context exists.
- `request_id` or `correlation_id` if present.
- `http.route`, method, and status for HTTP events.
- `duration_ms` or duration in a consistent unit.
- `error.code` and `exception.type` on error.
- `operation` or permitted business code.

Not every event needs every field. Maintain a shared metadata schema and add fields by context.

### 5.2. Log Levels and Where to Log Exceptions

A simple convention:

| Level | Situation | Example |
|---|---|---|
| DEBUG | Diagnostic details enabled only when needed | Mapper branches or cache decisions in test environments |
| INFO | Normal events with operational/business meaning | Use case completed, request finished successfully |
| WARN | Unusual condition that was handled | Retry succeeded, request rejected by rule |
| ERROR | Failed operation requiring investigation | Unable to commit transaction or dependency unavailable |

Do not log every user validation error as `ERROR`; they can be normal interaction outcomes. Do not log the same stack trace in Controller, service, and global exception handler. Pick one owner to log the full exception; other layers can add structured context without repeating the stack trace.

### 5.3. SLF4J Key-Value Example

With SLF4J 2.x, you can log key-value fields:

```java
logger.atInfo()
    .addKeyValue("event.name", "order.cancelled")
    .addKeyValue("order.id", orderId.value())
    .addKeyValue("outcome", "success")
    .log("Order cancellation completed");
```

On error:

```java
logger.atError()
    .addKeyValue("event.name", "order.cancel.failed")
    .addKeyValue("error.code", "ORDER_PERSISTENCE_FAILURE")
    .addKeyValue("order.id", orderId.value())
    .setCause(exception)
    .log("Order cancellation failed");
```

The example assumes `orderId` is an internal identifier permitted for logging under data policy. If an ID could be used to access sensitive data or should not appear in logs, use an approved reference code or omit the field. The logger must be configured with a JSON encoder for key-value pairs to become structured fields in a centralized system.

## 6. Request ID and MDC in Spring MVC Applications

SLF4J/Logback MDC (Mapped Diagnostic Context) attaches metadata to logs emitted on the current thread. A filter can generate a request ID, place it in MDC, and return the ID in a response header so users can share it with support.

Simple example for synchronous requests:

```java
@Component
public class RequestIdFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        response.setHeader("X-Request-ID", requestId);
        MDC.put("request_id", requestId);

        try {
            filterChain.doFilter(request, response);
        } finally {
            MDC.remove("request_id");
        }
    }
}
```

This example illustrates synchronous requests and server-generated IDs. If accepting IDs from a reverse proxy or API gateway, trust headers only from configured trusted proxies, validate length/characters, and prevent clients from spoofing IDs used to query others' logs. You can store the external ID in a separate field while still generating an internal request ID.

### 6.1. Cleaning MDC on Every Exit Path

MDC is typically bound to a thread. Thread pools reuse threads across requests; failing to remove values in `finally` can cause subsequent requests to inherit the previous request's ID or user context. Always clean up fields set by the request, even when the filter chain throws an exception.

Do not call `MDC.clear()` indiscriminately if the framework or other libraries manage other MDC keys. Remove only the keys owned by the filter, or save and restore context before and after the request.

### 6.2. Asynchronous Work and Thread Pools

MDC does not automatically follow into new threads. When a Controller returns `Callable`, uses `DeferredResult`, `@Async`, executors, or message listeners, work may run on a different thread. Relying purely on `ThreadLocal` can cause logs on that thread to lack request ID or trace context.

Use context propagation mechanisms supported by Micrometer Context Propagation, Micrometer Tracing, OpenTelemetry, or an appropriate `TaskDecorator` for executors. Context must be captured on submission and restored/cleared when the task finishes. Do not pass the entire `HttpServletRequest` or session into background tasks just to preserve correlation.

With Reactor or reactive systems, context is usually managed via Reactor Context; do not assume thread-local MDC remains valid across thread hops.

### 6.3. Request ID Is Not Trace ID

The filter in the example above generates `request_id`, while trace instrumentation manages `trace_id` and `span_id`. A request typically has both. To correlate logs with traces, loggers/appenders can read the active trace context and include trace ID/span ID in logs. Do not assign the same UUID to all ID types since they have different lifecycles.

## 7. Instrumentation and Trace Context Propagation

For traces to connect multiple components, entry and exit points must create or continue spans under the same context.

```mermaid
sequenceDiagram
    participant Browser as Browser / Gateway
    participant Web as MVC Service
    participant DB as Database
    participant Pay as Payment Service
    participant Queue as Message Broker
    participant Worker as Background Worker
    Browser->>Web: HTTP + traceparent
    Note over Web: Server span
    Web->>DB: Query / transaction
    Note over DB: DB client span
    Web->>Pay: HTTP + propagated trace context
    Note over Pay: Remote server span
    Web->>Queue: Publish message + context
    Queue->>Worker: Consume message + extracted context
    Note over Worker: Consumer span or linked trace
```

### 7.1. Instrumenting Inbound HTTP

Web instrumentation creates a server span for the request and records route template, method, status, and duration. With Spring Boot, Micrometer Observation/Tracing or the OpenTelemetry Java agent can automatically instrument many web and client components. Choose one unified instrumentation strategy to avoid duplicate spans for the same operation.

### 7.2. Instrumenting Services and Business Operations

Custom spans are useful when distinguishing meaningful steps such as `order.validate`, `inventory.reserve`, or `payment.authorize`. Do not create spans for every small method; too many spans bloat traces, add cost, and hurt readability.

Span names should be stable and low-cardinality. Put record IDs in attributes when permitted by policy, not in span names. Avoid recording sensitive data in attributes since traces are typically sent to centralized systems with broad read access.

### 7.3. Propagating Context Over HTTP Clients

Instrumented HTTP clients can inject `traceparent` and required context headers when calling other services. The receiving service extracts context to create a child or linked span. Adding headers manually is prone to broken traces or wrong parents; prefer standard library instrumentation.

### 7.4. Propagating Context Over Message Brokers

When publishing a message, the producer can inject trace context into message metadata/headers. The consumer extracts context and creates a consumer span. If a message is processed much later or by multiple consumers, span links can be used instead of forcing everything into one long-lived parent-child tree.

Business correlation IDs should be propagated separately when needed to connect workflows. Do not use trace context as an idempotency key or business key.

## 8. Metrics to Detect Issues Before Reports Arrive

Metrics aggregate system health over time. Useful metrics for MVC include:

- Request counts by route template, method, and status class.
- 4xx/5xx error rates.
- Response time histograms, especially p50, p95, and p99.
- Active request counts and queue depths.
- Database query durations and active connection counts.
- Error rates and latencies of external dependencies.
- Counts of retries, timeouts, transaction rollbacks, or optimistic lock conflicts.

For example, a dashboard for order cancellation can show request rate, p95 latency, business 409 rate, 5xx rate, and database duration. If 409s increase while 5xx stays flat, it may indicate business state shifts or repeated user clicks; if 5xx and database latency rise together, investigate persistence.

### 8.1. Metric Cardinality

Do not use `user_id`, `order_id`, `request_id`, `trace_id`, email, or full URLs as metric labels. Every new value can create a new time series, increasing memory usage and monitoring costs.

Prefer labels with bounded value sets such as:

- `http.route=/orders/{orderId}/cancel`
- `http.method=POST`
- `status_class=2xx|4xx|5xx`
- `operation=order.cancel`
- `outcome=success|rejected|error`
- `dependency=database|payment-service`

Use traces and logs to inspect individual requests; use metrics for trends and overall alerting.

### 8.2. Histograms and Percentiles

Averages can hide a group of very slow requests. Monitor p95/p99 or histograms to understand tail latency. Choose buckets and retention aligned with SLAs/SLOs. With bucketed histogram metrics, systems can approximate percentiles over request sets; exact computation depends on the metrics backend.

## 9. Sampling and Observability Cost

Storing every trace is not always practical. Under high load, full tracing can consume significant CPU, memory, bandwidth, and storage. Sampling selects a subset of traces to transmit.

- Head-based sampling decides at the start of a trace; simple and reduces cost early, but may miss error traces if failures appear later.
- Tail-based sampling decides after observing the trace; can prioritize keeping error or slow traces, but requires stateful collectors and more resources.
- Sampling by route or environment helps focus on critical flows.

Do not rely on sampling for mandatory audit logging. If every business change must be recorded, use an audit log or event store with its own durability policy. Traces are diagnostic data and may have different sampling and retention.

When using sampling, metrics must still record complete aggregates. Error logs can follow a separate retention policy, while controlling volume and sensitive data.

## 10. Reading a Trace to Diagnose an Error

When receiving a report like “I couldn't cancel my order,” follow this workflow:

1. Obtain the approximate timestamp, route, and request ID or support code shown to the user if available.
2. Search logs by `request_id` or `trace_id`; confirm service, environment, and timestamp.
3. Open the trace and inspect the overall server span.
4. Identify spans with errors or abnormal durations; inspect parent-child relationships and dependencies.
5. Cross-reference logs with the same `trace_id`/`span_id` to read error codes and permitted context.
6. Check metrics in the same time window to tell if the failure was isolated or widespread.
7. Determine whether the transaction committed, rolled back, or had an uncertain outcome; verify business data using properly authorized tools.
8. Record root cause, impact scope, and follow-up actions in the incident/ticket.

### 10.1. Example of Reading a Trace

Suppose a trace contains the following spans:

| Span | Duration | Result |
|---|---:|---|
| `HTTP POST /orders/{id}/cancel` | 910 ms | 500 |
| `OrderController.cancel` | 904 ms | Exception propagated |
| `CancelOrderService.execute` | 890 ms | Failed |
| `OrderRepository.update` | 720 ms | Database timeout |
| `InventoryRepository.release` | Did not run | Skipped after failure |

The trace shows time was spent primarily updating the order. Logs on the same span show `exception.type=QueryTimeoutException` and `error.code=ORDER_PERSISTENCE_FAILURE`. If a transaction boundary wraps both the order update and inventory release, verify rollback occurred before concluding data is unchanged. Traces show execution flow; they do not automatically prove commit/rollback state unless instrumentation records transaction outcomes.

### 10.2. Distinguishing User Errors from System Errors

A request may fail due to business rules, such as an order already shipped and therefore un-cancellable. This may be an expected 409 result, not a system incident. Conversely, a database timeout or payment service connection failure is an operational issue.

Metrics should separate business outcomes from technical errors. Logs should use stable error codes. Dashboards should not treat every 4xx response as an incident; alerts must reflect SLOs and real user impact.

## 11. Alerting and SLOs Based on User Behavior

Observability is only valuable when it helps detect and resolve issues. Alerts should align with user experience or service objectives rather than paging on every exception.

Example SLIs/SLOs:

| SLI | How Measured | Illustrative Target |
|---|---|---|
| Order view availability | Proportion of valid requests completing without system errors | 99.9% over a 30-day window |
| Order cancellation latency | Proportion of requests completing below chosen threshold | 95% under 1 second |
| Technical error rate | 5xx and dependency errors over eligible requests | Below SLO threshold |
| Queue processing delay | Time from publish to consumer processing | Within workflow bounds |

Numbers are illustrative only; real targets must reflect product expectations, load, and operational capacity. Do not include validation errors or expected business conflicts in the availability denominator if they do not reflect service failures.

Alerts should include:

- Meaningful conditions and thresholds.
- Priority level and impact scope.
- Linked dashboard or trace query.
- Initial diagnostic guidance/runbook.
- Responsible owner or team.

Avoid alerting on individual exceptions if they are handled and do not impact users. Alerting on error rates, latency, or error budgets helps distinguish real incidents from noise.

## 12. Security and Privacy of Observability Data

Logs, traces, and metrics can contain sensitive data or user identifiers. Apply policies right from instrumentation:

- Do not log passwords, access tokens, cookies, session IDs, or authentication credentials.
- Do not log full request/response bodies by default.
- Restrict emails, phone numbers, addresses, payment details, and personal data.
- Use route templates instead of URLs with query strings or arbitrary IDs.
- Include business IDs in logs/traces only when policy permits and purpose is clear.
- Restrict log/trace read access by role and environment.
- Establish retention, masking, and deletion workflows per data policy.
- Prevent log injection using structured logging and input character/value validation.

Trace baggage and span attributes can spread across many services; do not use them as a store for user data. If lookups by customer are needed, prefer approved reference codes, controlled access, and dedicated business lookup tools.

## 13. Testing Observability

Unit tests do not need to assert on exact log wording or timestamps. Test valuable observability contracts instead:

| Scope | What to Verify |
|---|---|
| Request ID filter | Response has request ID; MDC is cleaned up after request |
| Trace propagation | Context propagates through HTTP client or message instrumentation |
| Error logging | Exceptions are logged once at the proper boundary with error code and trace context |
| Metrics | Requests and errors update metrics with low-cardinality labels |
| Async work | Necessary context propagates to executors/consumers and is cleaned up after task |
| Data protection | Logs/traces contain no tokens, passwords, or sensitive request bodies |
| Error response | Response includes a safe reference code without leaking stack traces |

### 13.1. Testing Request ID and MDC Cleanup

Use `MockMvc` to send two consecutive requests and verify each response has a valid request ID not reused outside policy. To verify MDC cleanup, inspect log events via a test appender or send a subsequent request on the same controlled executor/thread and assert no stale values remain.

Do not assume MDC was cleaned up simply because the response header has an ID. These two behaviors should be tested separately if both are operational requirements.

### 13.2. Testing Traces with a Test Exporter

When using the OpenTelemetry SDK, tests can configure an in-memory exporter to collect spans and verify:

- A server span exists for the request.
- Service spans are children of or properly related to the request span.
- Exceptions are recorded on the appropriate span.
- Context propagates across instrumented dependencies.
- Spans contain no sensitive attributes.

Avoid asserting on fixed trace IDs or exact durations because they change on every run. Assert on relationships, span names, and required contract attributes.

## 14. Common Mistakes

**Logging only a context-free error sentence.** Operators cannot tell which request, service, or step failed. Include trace/request ID, route, error code, and event name.

**Using request ID instead of trace ID.** A single request ID does not automatically link spans across services. Use distributed tracing and propagate standard trace context.

**Using trace ID as a business ID.** Traces can be sampled and have a technical lifecycle. Use correlation IDs or operation IDs for long-running business processes.

**Logging at every layer and repeating stack traces.** Logs become noisy and root causes harder to spot. Decide who owns events and where full exceptions are logged.

**Using user ID or order ID as metric labels.** Cardinality grows unboundedly and overloads metrics systems. Use small label value sets; inspect individual operations via logs/traces.

**Leaving MDC uncleaned.** Thread pools can cause later requests to inherit stale context. Always restore/clear in `finally` and configure context propagation for async.

**Assuming context propagates automatically across all executors.** Thread-locals do not automatically cross new threads or Reactor schedulers. Use supported propagation mechanisms.

**Logging full request bodies and SQL parameters.** Logs may capture tokens, passwords, and personal data. Log only required metadata and mask data per policy.

**Treating traces as audit logs.** Sampling and retention mean traces do not guarantee recording every change. Use a dedicated audit log for mandatory business traceability.

**Alerting on every exception.** Validation errors or business conflicts may be expected outcomes. Alert on SLOs, technical error rates, and user impact.

## 15. Checklist for Diagnosing a User Action

When investigating an MVC error, check:

1. Do you have the timestamp, route, method, and request ID or user-provided support code?
2. Is there a trace ID to open the full distributed trace?
3. Does the trace contain the server span and necessary service, database, and HTTP client spans?
4. Does a correlation ID/operation ID connect asynchronous work or retry attempts?
5. Do logs contain clear event names, error codes, exception types, and outcomes?
6. Is it known whether the transaction committed, rolled back, or had an uncertain outcome?
7. Do metrics around the same time show an isolated error or a widespread incident?
8. Were any dependencies slow, timing out, or retrying abnormally?
9. Was context propagated across executors, message brokers, and HTTP clients?
10. Do logs/traces avoid tokens, sensitive bodies, and personal data?
11. Do sampling and retention keep enough data for investigation per policy?
12. Were investigation findings documented with root cause, impact scope, and next actions?

## Conclusion

Diagnosing errors by tracing a user action requires connecting HTTP requests to stages across the Controller, application service, Model, repository, and external dependencies. Request IDs help find logs for a single request; correlation IDs connect business workflows; trace IDs and span IDs describe paths and durations of each stage. Structured logs explain what happened, metrics show trends and impact, and traces pinpoint where errors or slowdowns began. When context propagates properly over HTTP and messages, MDC is cleaned safely, sensitive data is excluded, and alerts align with SLOs, operations teams can investigate faster while keeping the MVC architecture modular and testable.
