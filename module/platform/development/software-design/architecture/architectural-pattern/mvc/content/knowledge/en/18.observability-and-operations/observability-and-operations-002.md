# Correlation Identifiers from the UI to Downstream Services

When a user clicks the save button on the UI, a request may travel through the browser, reverse proxy, MVC application, application service, database, and one or more external services. If the operation fails or is slow, the operations team needs to trace that exact request across all those components. Looking at a single log line such as “Failed to save order” is usually not enough to know how far the request got, how long each step took, and which component introduced the error.

**Correlation identifiers** help link logs, spans, and events belonging to the same execution flow. In distributed systems, trace context enables standard context propagation across services. For a **Model–View–Controller (MVC)** application, this needs to start from the UI interaction, pass through the Controller and application layers, and continue to downstream services or asynchronous tasks.

This lesson distinguishes correlation ID, trace ID, and span ID; describes how to propagate context over HTTP, CORS, and message brokers; guides integration with OpenTelemetry and logging; and highlights risks when correlation identifiers are misused. The goal is for a user action to be investigated end-to-end without turning technical IDs into authentication credentials or sensitive data.

## 1. Why Do We Need Correlation Identifiers?

Suppose a user creates an order. The UI sends a request to the MVC application. The Controller calls the order service, which reads from the repository, calls the shipping fee calculation service, and sends a payment request. If the payment times out, the support team needs to answer:

- Which user request encountered the error?
- Did the application receive the request, and which Controller handled it?
- Which service was called before the timeout?
- Was the request to the downstream service actually sent?
- Was the total time spent in the application, the network, or the external service?
- Did any retries occur?

If each component logs using a different ID format or logs no ID at all, investigation must rely on timestamps, URLs, and guesswork. Many users may hit the same endpoint within the same second, so a timestamp alone is not enough to link events.

A consistently propagated correlation identifier helps:

- Find all logs related to a request or journey.
- Stitch spans from multiple services into a single distributed trace.
- Match the error shown to the user with internal logs.
- Measure the duration of each segment and identify where latency originates.
- Track retries, messages, and related background jobs.

## 2. Distinguishing Correlation ID, Trace ID, and Span ID

These three concepts are related but not synonymous.

| Identifier | Scope | Purpose | Example |
|---|---|---|---|
| Correlation ID | A request, a business session, or a journey per system convention | Find related logs and events | req-7f3a... |
| Trace ID | The entire distributed trace | Link spans across multiple components | 32-character hex string |
| Span ID | A specific operation within a trace | Identify a processing segment and parent/child relationship | 16-character hex string |

**Correlation ID** is typically an application convention. A request may receive its own ID, or multiple requests in the same business process may share a business correlation ID. Because its scope depends on the system, its meaning should be clearly documented.

**Trace ID** belongs to the distributed tracing model. All spans within the same trace share a trace ID. A trace may contain multiple spans across the gateway, MVC server, payment service, and shipping service.

**Span ID** identifies a specific operation, such as handling an HTTP request in the MVC application or calling a payment API. Child spans have a parent span ID to represent call relationships.

A trace can be visualized as follows:

~~~mermaid
flowchart TD
    T[Trace ID: T1]
    T --> A[Span S1: Browser request]
    A --> B[Span S2: MVC server]
    B --> C[Span S3: Order service]
    C --> D[Span S4: Database query]
    C --> E[Span S5: Shipping API]
    C --> F[Span S6: Payment API]
~~~

In practice, browser spans may be recorded in a Real User Monitoring (RUM) system, while server spans are recorded on the backend. Not every system creates browser spans; what matters is that context is propagated properly and tools can link data when sufficient telemetry is available.

## 3. One Operation Can Have Multiple Types of IDs

Do not force a single ID to do every job. A system may use:

- **Request ID:** identifies a single HTTP request at a specific boundary.
- **Trace ID:** links spans of a distributed execution.
- **Correlation ID:** links events belonging to a longer user journey or business process.
- **Business ID:** identifies an entity such as an order ID, payment ID, or job ID.

For example, a user clicks “Create Order” once, but the browser retries due to flaky networking. Each HTTP request can have its own request ID and trace ID, while referencing the same idempotency key or business operation ID to recognize that they belong to the same business intent.

An order might be processed over several minutes or hours through messages and background jobs. In that case, a business ID or business correlation ID helps link separate traces over time. Do not keep a single trace open across a process spanning multiple days; create a new trace for each processing step and link them using a business correlation ID or appropriate span links.

## 4. W3C Trace Context and the traceparent Header

To propagate tracing context over HTTP, the W3C Trace Context standard defines the main headers:

- **traceparent:** carries the trace ID, parent span ID, and trace flags.
- **tracestate:** carries vendor-specific information so tracing systems can coordinate.

An illustrative `traceparent` header:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Its structure is:

~~~text
version-trace-id-parent-id-trace-flags
~~~

In the example:

- `00` is the version.
- `4bf92f3577b34da6a3ce929d0e0e4736` is the trace ID.
- `00f067aa0ba902b7` is the parent span ID.
- `01` is the trace flags; the sampled bit is enabled in this example.

When service A calls service B, instrumentation creates a client span for that call and propagates the trace context. Service B receives the context, creates a child server span, and continues propagating context if it calls other services.

Do not manually concatenate `traceparent` strings or generate non-standard IDs yourself. Use an OpenTelemetry SDK/agent or a standard-compliant tracing library to create, extract, and inject context.

## 5. Correlation Flow from Browser to Downstream Services

A typical web flow:

~~~mermaid
sequenceDiagram
    actor User as User
    participant UI as Browser / UI
    participant G as Gateway
    participant MVC as MVC Application
    participant S as Order Service
    participant P as Payment Service
    participant O as Observability Backend

    User->>UI: Click Create Order
    UI->>G: HTTP request + trace context
    G->>MVC: Forward request + trace context
    MVC->>S: Call use case + trace context
    S->>P: Call payment + trace context
    P-->>S: Result / error
    S-->>MVC: Use case result
    MVC-->>UI: HTTP response + request reference
    UI-->>User: Display result
    MVC->>O: Export spans and logs
    S->>O: Export spans and logs
    P->>O: Export spans and logs
~~~

The gateway can start a new trace if the request lacks valid context, or continue context from upstream according to system policy. The MVC application creates a server span, and services create spans for internal operations and outbound calls. All telemetry data is sent to the observability collection backend.

The UI does not necessarily need to know all span details. It only needs to propagate context via appropriate instrumentation tools and can display a safe support reference code when an operation fails.

## 6. Creating or Accepting Identifiers at the HTTP Boundary

When a request enters the system, decide which component creates or accepts identifiers:

- The API gateway can create the initial request ID and trace context.
- The MVC application can generate an internal request ID if the gateway does not provide one.
- OpenTelemetry instrumentation manages trace context according to the standard.
- A business correlation ID can be created when a use case or business workflow begins.

Do not unconditionally trust every identifier header sent by the client. A client could send a very long string, control characters, or an ID colliding with another request to pollute logs. If accepting `X-Correlation-ID` from upstream, trust only identified sources, enforce length and character set limits, and have a fallback policy to replace invalid values.

Trace context is not a credential. A sender can supply a trace ID or parent context; the system must still authenticate and authorize independently. Do not use a trace ID to grant access to logs, data, or administrative actions.

## 7. Generating a Request ID and Putting It in Logs in Spring MVC

For an application's own correlation ID, you can generate an ID in a Servlet filter and put it into the logging context. The following example always creates a new internal ID for each request, returns it in a response header, and sets it in MDC:

~~~java
@Component
public class RequestCorrelationFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain
    ) throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        response.setHeader("X-Request-ID", requestId);

        try (MDC.MDCCloseable ignored =
                     MDC.putCloseable("requestId", requestId)) {
            filterChain.doFilter(request, response);
        }
    }
}
~~~

This is a request ID to assist with log lookup, not a distributed trace ID. In a Spring Boot application using Micrometer Tracing or OpenTelemetry, `traceId` and `spanId` should be integrated into the logging context by the corresponding instrumentation. Do not generate your own trace ID with a UUID and assume it will connect with traces in downstream services.

If you want to preserve a correlation ID from the gateway, establish the gateway as a trusted source and validate the header before using it. You can store both the upstream request ID and internal request ID in logs if you need to distinguish the source.

### 7.1. Cleaning Up Logging Context on Time

MDC typically binds data to the current thread. The filter must clear context after the request finishes so reused threads do not carry the previous request's ID. The `MDC.putCloseable` example above automatically closes within the `try` block.

With async Servlet requests, executors, or reactive pipelines, threads can change. MDC does not automatically guarantee context propagates across all threads. Use context propagation mechanisms from the framework or tracing library; do not rely on plain `ThreadLocal` for asynchronous processing.

## 8. Reading Trace ID and Span ID in Code

When using the OpenTelemetry API, you can read the current span context to add information to support messages or logs:

~~~java
SpanContext context = Span.current().getSpanContext();

if (context.isValid()) {
    String traceId = context.getTraceId();
    String spanId = context.getSpanId();
    log.info("Processing order traceId={} spanId={}", traceId, spanId);
}
~~~

This snippet only reads the current span. It does not create a new span and does not replace instrumentation. If there is no valid span, the application should not assume a trace ID is always present; it can log a separate request ID or leave it empty per the log schema.

Do not include the span ID in every user-facing message. The trace ID can be useful as a support code, though you should consider whether the system allows users to look things up by that ID or should display a separate request reference instead.

## 9. Propagating Context from Browser to Backend

For UIs using JavaScript to call APIs, you can use OpenTelemetry JavaScript or a RUM SDK that supports distributed tracing. Instrumentation will create or continue trace context, then inject headers when sending requests to the backend within configured scopes.

A request may look like:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Do not write custom JavaScript that generates a random trace ID and call it distributed tracing. Trace context requires parent/child span relationships and must be managed by an SDK so the backend and downstream services continue the trace accurately.

### 9.1. Inject Context Only to Allowed Origins

Browser instrumentation should configure a list of origins or URLs permitted to receive trace headers. Do not send trace context to every external domain by default. Tracing headers can reveal linkages between requests and system metadata.

For same-origin requests, the browser can usually send headers without a separate CORS preflight. For cross-origin requests, headers such as `traceparent`, `tracestate`, or `baggage` can cause the browser to send an `OPTIONS` preflight. The server must allow the required headers in its CORS policy.

An example CORS configuration to consider:

~~~http
Access-Control-Allow-Headers: Content-Type, Authorization, traceparent, tracestate
Access-Control-Expose-Headers: X-Request-ID
~~~

Allow only the necessary origins and headers. If the application uses `baggage`, add that header only when there is a specific requirement and a clear data policy. Do not open up CORS broadly just to make instrumentation work.

### 9.2. Response Header for Support Codes

The backend can return a request reference:

~~~http
X-Request-ID: 8a6d0b3e-4b5a-4e77-9d41-5a71a8c1c123
~~~

Same-origin JavaScript can read response headers. For cross-origin requests, the server must declare `X-Request-ID` in `Access-Control-Expose-Headers`; otherwise, the browser will not allow JavaScript to read the header even though it is present in the response.

The UI can display this code when an error occurs:

~~~text
Unable to complete the request.
Support code: 8a6d0b3e-4b5a-4e77-9d41-5a71a8c1c123
~~~

The support code only helps staff find logs. It should not contain emails, user IDs, tokens, or business data.

## 10. Propagating Trace Context Between HTTP Services

When the MVC application calls a downstream service, instrumentation must create a client span and inject trace context into the outbound request. The receiving service extracts the context and creates a child server span.

With Spring, the OpenTelemetry Java agent or built-in HTTP client instrumentation can automate most of this. Configuration depends on the client type—such as `RestClient`, `RestTemplate`, `WebClient`, or Java `HttpClient`—and the library version.

Principles:

- Use the same W3C Trace Context standard across services whenever possible.
- Do not overwrite the current trace context with a new trace on each internal call.
- Create a new span for each meaningful operation rather than reusing a span ID.
- Attach diagnostically valuable attributes such as use case name, dependency type, and outcome.
- Do not put secrets or personal data into span attributes.
- Verify that instrumentation actually covers the HTTP client being used.

If an external service does not support tracing, the application can still record an outbound span on the client side. The trace will show where the call started and ended, even without a server span from the external system.

## 11. Correlation IDs in Messages and Asynchronous Tasks

Not all work completes within the same HTTP request. For example, a Controller publishes an invoice-generation message and returns `202 Accepted`. A worker processes the message later. Without propagating context, worker logs will be hard to link to the initiating action.

When publishing a message, you can pass:

- W3C trace context so the consumer continues the distributed trace.
- Business correlation ID to link longer business workflows.
- A dedicated message ID to identify an individual message.
- Causation ID if you need to know which message/event produced the current message.

~~~mermaid
sequenceDiagram
    participant UI as Browser
    participant MVC as MVC Application
    participant Q as Message Broker
    participant W as Background Worker
    participant D as Database

    UI->>MVC: POST /reports
    MVC->>Q: Publish ReportRequested + trace context
    MVC-->>UI: 202 Accepted + request ID
    Q->>W: Deliver message + context
    W->>D: Generate and save report
    D-->>W: Saved
    W->>Q: Publish ReportReady
~~~

The consumer should create a message-processing span and link it to the propagated context. If a message is retried, each attempt can have its own span while retaining its relationship to the original message and workflow.

For batch consumers processing multiple messages at once, do not merge all contexts into a single parent if the causal relationship is inaccurate. Span links can be used to associate multiple source trace contexts.

## 12. Tracking Retries and Timeouts

Retries can produce multiple calls to the same service. If each call is not clearly recorded, operations will struggle to distinguish a single slow operation from multiple attempts.

You should represent:

- One span for the overall business operation.
- One client span per dependency call or per retry attempt depending on instrumentation.
- A retry attempt attribute or outcome status if appropriate.
- Classified timeouts and exceptions.
- An idempotency key or business operation ID in controlled logs if reconciliation is needed.

Do not put secret idempotency keys or tokens into spans. When a timeout occurs, do not assume the operation on the external service did not execute. For payments or resource creation, check status via business ID and design dedicated idempotency.

## 13. Linking Logs with Traces

Logs describe events; traces describe the path and timing of operations. Combining both telemetry types makes investigation more effective.

A structured log may include:

~~~json
{
  "timestamp": "2026-11-19T10:15:30.123Z",
  "level": "ERROR",
  "service.name": "mvc-order-app",
  "event": "payment.request.failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "8a6d0b3e-4b5a-4e77-9d41-5a71a8c1c123",
  "order_id": "ORD-2048",
  "error.type": "PaymentTimeout"
}
~~~

This is an illustrative schema example. `order_id` should only be logged if permitted by data policy and the ID does not reveal sensitive information. Do not log request bodies, card details, tokens, or session IDs solely to increase searchability.

In environments with OpenTelemetry, log instrumentation or logging integration can automatically attach `trace_id` and `span_id` to logs. If putting IDs into MDC manually, verify context propagation for threads and asynchronous tasks.

## 14. Using Metrics Alongside Traces and Logs

Metrics help detect trends at system scale; traces and logs help investigate individual occurrences.

Examples of useful metrics:

- Request count by route template, method, and status class.
- Error rate by dependency.
- p50, p95, p99 latency of use cases.
- Timeout and retry counts.
- Queue depth and message wait time.
- Number of in-flight requests.

Do not use trace ID, request ID, user ID, or order ID as metric labels. These values have very high cardinality, which can drive up memory usage and metrics storage costs. Use labels with bounded value sets such as route template, service name, operation, and status class.

Traces can help investigate an anomaly spotted via a metric. Some systems support exemplars to link metric data points to sample traces.

## 15. Sampling and Trace Lookup Availability

High-traffic systems usually do not store every trace at the same level of detail. Sampling decides which traces are collected or retained.

Common approaches:

- **Head sampling:** decides early when the trace begins, based on probability or initial attributes.
- **Tail sampling:** decides after observing more data, allowing error or slow traces to be prioritized.
- **Parent-based sampling:** continues the sampling decision from the parent trace context according to policy.

Sampling helps control costs, but it means a request might not have a full trace stored. Therefore:

- Logs should still contain an appropriate request ID or business correlation ID.
- Sampling configuration should prioritize or increase retention probability for error traces if the platform supports it.
- Do not assume every trace ID can be looked up as a full trace.
- Monitor dropped spans rate and export errors.
- Choose retention according to operational requirements and data policies.

Tail sampling requires a collector or backend capable of buffering related spans long enough to make a decision; you cannot simply toggle a flag in the application and assume every error trace will be retained.

## 16. Security and Privacy of Correlation Identifiers

Correlation identifiers support observability, not authentication. Although a trace ID usually does not contain personal information directly, it can still link multiple events and reveal system communication structure.

Principles to apply:

- Do not use request ID, trace ID, or span ID as a login token.
- Do not grant access to logs based solely on a trace ID.
- Restrict origins allowed to receive trace headers from the browser.
- Validate correlation IDs sent by clients or upstreams.
- Do not put PII, tokens, passwords, or request contents into baggage.
- Restrict telemetry access permissions and retention duration.
- A request reference may be displayed to users, but do not expose stack traces or internal topology.
- Sanitize headers before logging to prevent log injection.

### 16.1. Being Careful with Baggage

W3C Baggage allows propagating key/value pairs across multiple services. This is a useful way to pass certain necessary metadata, but each value can travel across many boundaries and appear in telemetry.

Only include low-sensitivity, small, genuinely necessary metadata. Do not pass emails, phone numbers, access tokens, session IDs, or payment details in baggage. If user references are needed, prefer a pseudonymized code per policy and avoid attaching it to every span unnecessarily.

## 17. Handling Invalid Correlation IDs

If the application accepts `X-Correlation-ID` from a request, clear rules are needed:

1. Identify which sources are trusted, such as an authenticated internal gateway.
2. Enforce length and character set limits.
3. Reject or generate a new ID when the value is malformed.
4. Do not use the value as a file path, logger name, or query.
5. Prevent newline or control characters from entering logs.
6. Record the upstream ID and internal ID separately if reconciliation is needed.

Simple validator example for a request reference:

~~~java
private static final Pattern SAFE_REQUEST_ID =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");

private String safeRequestId(String candidate) {
    if (candidate != null
            && SAFE_REQUEST_ID.matcher(candidate).matches()) {
        return candidate;
    }
    return UUID.randomUUID().toString();
}
~~~

This is only a syntax check. It does not verify the sender or global uniqueness. If the ID comes from a public client, consider always generating a new internal ID and storing the client-supplied value in a separate validated field.

## 18. Correlation Identifiers Do Not Replace Error Handling

When a request fails, the public response should contain an error code and a safe message. The request ID can be returned as a support code for the user to provide when contacting support. The trace ID can be recorded in logs and telemetry for investigation.

Response example:

~~~json
{
  "code": "PAYMENT_TEMPORARILY_UNAVAILABLE",
  "message": "Unable to confirm payment yet. Please check your order status.",
  "requestId": "8a6d0b3e-4b5a-4e77-9d41-5a71a8c1c123"
}
~~~

Do not return stack traces, internal hostnames, or exception messages. If the user needs assistance, the request ID allows staff to look up logs in an authorized system.

## 19. Testing Correlation Flows

Do not test only that a single request has an ID header. Verify that IDs or trace context cross the necessary boundaries.

### 19.1. Testing Request ID at the MVC Boundary

- A request without an ID receives a valid internal ID.
- The response has the corresponding request ID header.
- Request logs contain the same request ID.
- Malformed headers are not logged verbatim.
- Subsequent requests on the same thread do not inherit the old ID.

### 19.2. Testing Distributed Traces

- Inbound requests create a server span.
- Outbound HTTP calls create a client span.
- Downstream services receive trace context and create linked spans.
- Trace ID remains consistent across services in the same trace.
- Span ID changes per operation.
- Parent/child relationships or span links match execution relationships.

### 19.3. Testing Asynchronous Flows

- Messages carry the required trace context and business correlation ID.
- Consumers create spans for message processing.
- Retries can be distinguished in telemetry.
- Multiple messages in a batch are not assigned incorrect parent/child relationships.

### 19.4. Security Testing

- No tokens or PII in baggage.
- Trace headers do not grant access permissions.
- Invalid correlation IDs cannot cause log injection.
- The browser sends trace context only to allowed origins.
- Responses do not leak stack traces or internal metadata.

## 20. Implementation Process from UI to Downstream Services

You can implement this step by step:

1. **Choose ID conventions:** distinguish request ID, trace ID, span ID, and business correlation ID.
2. **Define trust boundaries:** gateway, browser, MVC application, and internal services.
3. **Enable tracing instrumentation:** select an OpenTelemetry SDK/agent or tracing integration matching your stack.
4. **Integrate browser/RUM:** inject trace context only to allowed origins.
5. **Configure CORS:** allow required trace headers and expose the request reference if JavaScript needs to read it.
6. **Integrate logging:** attach request ID, trace ID, and span ID to structured logs.
7. **Propagate outbound context:** verify HTTP clients and message producers/consumers are instrumented.
8. **Add business correlation:** link business steps spanning longer than one HTTP request.
9. **Configure sampling and retention:** balance investigability with cost and privacy.
10. **Test across boundaries:** verify context, logs, responses, and behavior on errors or retries.

You do not need to enable browser tracing right from the start. You can begin with the gateway and MVC server, verify outbound propagation, and then add RUM when browser-side experience measurement is needed.

## 21. Common Design Mistakes

### Using One Correlation ID for Every User or Every Request

If IDs are not scoped clearly, logs from multiple operations can mix together. Define whether an ID represents a request, a trace, or a business workflow.

### Generating a Trace ID Without Creating Span Context

A UUID in a log does not automatically become a distributed trace. Use instrumentation to manage trace/span and propagate W3C context.

### Starting a New Trace at Every Layer

If each service starts an independent trace instead of continuing context, the distributed trace breaks apart. Only start a new trace at an intentional independent boundary; link via business correlation or span links when needed.

### Trusting Client-Sent Headers

Headers can contain malicious characters or forged IDs. Validate and distinguish trusted sources from public data.

### Putting Trace ID into Metric Labels

High cardinality overloads the metrics backend. Use trace IDs in logs/traces; use bounded label sets for metrics.

### Using Baggage to Pass All Request Data

Baggage can travel across multiple services and telemetry backends. Only pass minimal, non-sensitive metadata.

### Forgetting Context in Async Tasks

New threads or message consumers can lose trace context if not propagated through executors or message headers. Use proper context propagation.

### Assuming Every Trace Is Stored

Sampling, export errors, and retention can prevent full traces from existing. Keep request IDs in logs and monitor the telemetry pipeline.

## 22. Correlation Identifier Review Checklist

- [ ] Clearly distinguish request ID, correlation ID, trace ID, span ID, and business ID.
- [ ] Have conventions for where identifiers are created and accepted.
- [ ] Use W3C Trace Context or a unified tracing standard across services.
- [ ] Browser injects trace headers only to allowed origins.
- [ ] CORS allows the right request headers and exposes the necessary response headers.
- [ ] MVC server, HTTP clients, and message consumers are instrumented.
- [ ] Structured logs include required IDs without recording sensitive data.
- [ ] MDC or context is cleaned up and propagated properly across async boundaries.
- [ ] Business correlation IDs link processes spanning longer than one request.
- [ ] Retries and timeouts are distinguishable in telemetry.
- [ ] Trace IDs are not used as credentials or metric labels.
- [ ] Baggage does not contain PII, tokens, or secrets.
- [ ] Sampling, dropped spans, and retention are monitored.
- [ ] Tests verify correlation from UI to dependencies and across background tasks.

## Conclusion

Correlation identifiers help connect events of an operation from the UI through the MVC application to downstream services. Request IDs help find logs at a single boundary; correlation IDs link a workflow according to business conventions; trace IDs and span IDs represent the distributed path per W3C Trace Context. Use instrumentation to propagate context, integrate IDs into logs, configure CORS for the browser, maintain context across HTTP and messages, and control sampling and sensitive data. When IDs have clear meanings and scopes, operations teams can trace requests and pinpoint where errors or latency originate without treating observability identifiers as a security mechanism.
