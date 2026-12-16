# Tracking Request IDs Across Services to Investigate Failures

A request traversing multiple components can generate logs and errors at different times. An API gateway receives the request, service A calls service B, B writes to a database and publishes a message, a worker processes that message and calls service C. When the final outcome is wrong, looking at a single service's logs is rarely enough to know where the request originated, which components it passed through, and which step failed.

Request IDs, correlation IDs, and trace context help stitch those events into a traceable execution thread. However, these identifiers serve different purposes. Teams must agree on their meanings, generation, propagation over HTTP and message brokers, inclusion in logs/traces, and protection. The goal is for an investigator to start from a single ID in a defect report and locate all related logs, spans, and messages without confusing independent requests or leaking sensitive data.

## 1. Why are cross-service identifiers needed?

In a monolithic system, a request is typically handled within one process, so chronological logs may be enough to follow it. In a distributed system, many requests run concurrently across multiple instances, threads, and queues. Clocks across machines can drift; logs can be aggregated from many sources and reordered. A failure in a downstream service may stem from the initial request or from a message emitted earlier.

Cross-service identifiers help:

- Stitch logs of the same request across gateways and multiple services.
- Find the originating request that produced a message or background job.
- Distinguish retries from independent requests.
- Link logs to distributed traces and specific spans.
- Investigate timeouts, HTTP errors, message processing failures, or corrupted data.
- Locate all artifacts of a manual or automated test execution.
- Reconcile timing and step ordering in asynchronous flows.

An ID does not explain the root cause on its own. It is a lookup key to find the right evidence. To diagnose defects, services must record IDs consistently and emit logs/traces with sufficient context.

## 2. Distinguish request ID, correlation ID, trace ID, and span ID

These names are often used interchangeably, yet their scopes and purposes differ.

| Identifier | Scope | Purpose | Usage Example |
| --- | --- | --- | --- |
| Request ID | A single request receipt at an HTTP/API boundary | Identifies the request for log lookup and client response | `X-Request-ID` |
| Correlation ID | A business flow or chain of related operations, potentially spanning multiple requests/messages | Links operations belonging to the same business process | An order request and its payment and shipping steps |
| Trace ID | A distributed trace | Connects spans belonging to the same trace execution | Trace across gateway, order service, and payment service |
| Span ID | A single operation within a trace | Identifies a specific step and parent/child relationship | HTTP client call or database operation |
| Message/Event ID | A specific message or event | Identifies a message for deduplication, retry, and audit | `event_id` in a message envelope |
| Idempotency Key | A repeatable operation intent | Prevents side effects from executing multiple times | Key for a payment creation request |

For example, a single user order placement can have one correlation ID for the entire business journey. The order creation request has its own request ID and trace ID. When the Order service emits an event, the message carries an event ID; the worker handling the event creates a new span while keeping the business correlation ID. If the worker calls another API, the new request may get a new request ID while still belonging to the same correlation ID.

**Conventions must be documented explicitly in the system.** If `X-Request-ID` is preserved across multiple services, it is acting as the correlation ID for that request chain. If each service generates a new request ID, a separate field is needed to preserve the correlation ID or trace context linking the spans.

## 3. Which identifier to choose for each purpose?

Avoid creating multiple IDs with overlapping meanings without a convention. A common design:

- Use `trace_id` and `span_id` from distributed tracing to express timing and parent/child relationships between operations.
- Use `request_id` to identify a request at an API boundary, return it in response headers, and write it to logs.
- Use `correlation_id` for a long-running or asynchronous business workflow that spans multiple requests/traces.
- Use `event_id` or `message_id` to identify each individual message.
- Use `idempotency_key` to protect operations with side effects from duplicate submissions.

Do not use request ID as an idempotency key unless the contract explicitly specifies doing so. A client may resend the same operation with a different request ID; conversely, the same request ID does not necessarily mean the same business intent. Also do not use trace ID as a business key or security token.

## 4. Generating and validating request IDs at the ingress boundary

A request ID is usually generated at the API gateway or the first service receiving the request. There are two main approaches:

1. The gateway generates a new ID for every request and forwards that ID downstream.
2. The gateway accepts an ID from a trusted caller after format validation, or generates a new ID if the header is missing/invalid.

If accepting a client-supplied ID, treat the header as untrusted input. A caller could send an overly long string, control characters, newline-injected data, or intentionally reuse IDs to cause confusion in logs. Enforce length and character-set limits, strip invalid values, and never let the ID influence authentication/authorization decisions.

Example internal convention:

```text
Header: X-Request-ID
Allowed length: 1..64 characters
Allowed characters: A-Z a-z 0-9 . _ -
Missing or invalid: generate a new random ID
Response: return the effective request ID in X-Request-ID
```

The format above is an illustrative convention. An organization may choose UUID or another format, as long as it is consistent across gateways, services, clients, and log tooling.

### Do not trust IDs from the internet by default

If the system has a managed gateway, the gateway should usually normalize or generate request IDs before forwarding requests onto the internal network. Downstream services should only accept headers from trusted gateways or validate request origin per the architecture. Do not allow an external caller to spoof the ID of an internal request under investigation.

A request ID is not a secret and does not prove caller identity. Do not use it as an access token, session token, or proof of authorization.

## 5. Propagating request IDs over HTTP

When service A calls service B, the request ID or correlation ID must be passed in headers per the shared contract. Service B records the received ID and includes it in logs for that request execution.

Example:

```http
POST /payments HTTP/1.1
Host: payment-service.internal
Content-Type: application/json
X-Request-ID: req-7f31a2
X-Correlation-ID: order-flow-91d4
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

`X-Request-ID` and `X-Correlation-ID` in the example are system-defined headers. `traceparent` belongs to the W3C Trace Context standard. Do not invent custom `traceparent` formats; use the OpenTelemetry SDK or a compatible library to inject/extract context.

### Rules at the receiving service

Service B should:

1. Read request ID/correlation ID per the contract.
2. Validate format and length if headers may come from untrusted callers.
3. Attach the ID to the request context or logging context.
4. Start a new server span in the current trace from valid trace context.
5. Propagate necessary IDs into outbound HTTP calls and emitted messages.
6. Write the ID into responses/logs for investigators to look up.

If a request ID is missing or invalid, services must apply a consistent policy: generate a new ID or reject the request per contract. Avoid having some services accept arbitrary strings while other services generate new IDs without recording the change.

## 6. Distinguish X-Request-ID from W3C Trace Context

`X-Request-ID` is an application-defined header; there is no single universal rule for its value. W3C Trace Context defines a standard way to pass trace information across compatible systems.

The `traceparent` header has the structure:

```text
version-trace-id-parent-id-trace-flags
```

Example:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

In this example:

- `00` is the version.
- `4bf92f3577b34da6a3ce929d0e0e4736` is the 32-hex-character trace ID.
- `00f067aa0ba902b7` is the 16-hex-character parent/span ID.
- `01` is trace flags, with the sampled bit enabled.

Each service creates its own span within the same trace; the trace ID stays constant while the span ID changes. `tracestate` can carry vendor-specific information per standard. `baggage` can carry additional key/value pairs to propagate, but it must be bounded and must avoid containing secrets or personal data.

Do not fabricate a trace ID by copying `X-Request-ID`. Let the tracing SDK manage trace context, sampling, span IDs, and parent/child relationships. Request ID can be added as a span attribute or log field for cross-referencing.

## 7. Integrating OpenTelemetry with logs and traces

OpenTelemetry provides APIs, SDKs, and instrumentation to generate traces, spans, metrics, and propagate context. For HTTP servers/clients and some message brokers, instrumentation can automatically create spans and inject/extract W3C Trace Context.

A span typically contains:

- Operation name and service name.
- Trace ID and Span ID.
- Parent span or links to other spans.
- Start/end time and duration.
- Attributes such as HTTP method, route, status code, or messaging operation.
- Events and exceptions as configured.
- Span status if the operation failed.

Structured logs should include `trace_id` and `span_id` from the current context, alongside `request_id` or `correlation_id` if present. Many logging integrations automatically attach trace context to log records. If implementing manually, fetch the active context at log emission time; never store IDs in shared static variables.

### Example structured log

```json
{
  "timestamp": "2026-12-11T03:14:22.450Z",
  "level": "ERROR",
  "service": "payment-service",
  "environment": "staging",
  "request_id": "req-7f31a2",
  "correlation_id": "order-flow-91d4",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "operation": "authorize_payment",
  "order_id": "order-test-842",
  "error_code": "PAYMENT_PROVIDER_TIMEOUT",
  "duration_ms": 3000
}
```

This example uses test data. In real logs, record only necessary and permitted business identifiers; never log tokens, passwords, card data, or sensitive payloads.

### Using IDs to find traces

When logs include `trace_id`, an investigator can open the trace in the observability backend to inspect spans by parent/child hierarchy, duration, and errors. If only a request ID is available, search logs by request ID first, then take the trace ID from a log record to open the trace. Therefore, logs and traces need consistent linking keys.

## 8. Propagating context across message brokers and async processing

An HTTP request may finish before a message is processed. If the message lacks the necessary context, workers cannot link their logs back to the operation that emitted the message.

When publishing a message, the producer should:

- Inject trace context into message headers/properties using a compatible propagator.
- Attach a correlation ID if the business workflow needs to be linked over a longer duration.
- Attach a dedicated event/message ID to the message.
- Record destination/topic, partition, or routing key when appropriate.
- Avoid embedding secrets or sensitive data in baggage/headers.

The consumer should:

1. Read message headers and extract trace context.
2. Create a consumer/process span via instrumentation or the SDK.
3. Log event ID, correlation ID, trace ID, and necessary message metadata.
4. Process the message and propagate context to downstream calls or subsequent messages.
5. Record retries, dead-lettering, or ack/nack alongside the message identifier.

Example message envelope:

```json
{
  "event_id": "evt-2081",
  "event_type": "OrderPaid",
  "correlation_id": "order-flow-91d4",
  "occurred_at": "2026-12-11T03:14:20.000Z",
  "data": {
    "order_id": "order-test-842",
    "payment_id": "pay-test-113"
  }
}
```

Trace context should be passed in message headers per standard/SDK rather than placed directly in the business payload. Separating transport metadata from business data keeps event schemas stable and manageable.

### Message fan-out and fan-in

An event may be processed by multiple consumers. Each consumer can create its own span, yet all should stay linked to the original context. When multiple messages are aggregated into a batch, a single span may have multiple parent sources; OpenTelemetry span links are usually better suited than assuming a single parent. Trace design must reflect the actual structure of the work.

## 9. Retry, redelivery, and idempotency

Retries are a common source of confusion during tracing. One logical operation can have multiple technical executions. Each attempt should have its own span to measure duration and outcome; correlation ID or message ID maintains the link across attempts.

Reference conventions:

- Keep `correlation_id` unchanged for the same business workflow.
- Keep `event_id` unchanged when a broker redelivers the same message, if it represents the same event.
- Create a new span for each processing/retry attempt.
- Record `attempt` or retry count in log/trace attributes.
- Use an idempotency key for operations with side effects that require duplicate protection.
- Distinguish client retries, service retries, and broker redeliveries.

Do not reuse the same request ID across all retries if that ID is defined as unique per request receipt. Keep the correlation ID to connect retries while generating a new request ID/span for each attempt per the system contract.

If a worker fails to process a message and routes it to a dead-letter queue, preserve the event ID and correlation ID for traceability. Dead-letter records need the reason, attempt count, and consumer/source queue info per policy.

## 10. Using logging context safely in multi-threaded applications

Many Java applications use MDC (Mapped Diagnostic Context) to automatically include request ID and trace context in logs. Ensure the context is populated before processing and cleared once the request finishes.

Simple Servlet filter example:

```java
public final class RequestIdFilter extends OncePerRequestFilter {
    private static final String HEADER = "X-Request-ID";
    private static final String ATTRIBUTE = "effectiveRequestId";
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String supplied = request.getHeader(HEADER);
        String requestId = supplied != null && SAFE_ID.matcher(supplied).matches()
            ? supplied
            : UUID.randomUUID().toString();

        request.setAttribute(ATTRIBUTE, requestId);
        response.setHeader(HEADER, requestId);
        MDC.put("request_id", requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("request_id");
        }
    }
}
```

This is an illustrative example for request IDs in a Servlet application. Production implementations must add policies for trusted proxies, header forwarding, logging integration, and retrieving IDs in outbound HTTP clients. `MDC` relies on thread context; it does not automatically follow every async executor, callback, or reactive pipeline.

### Prevent context leakage across requests

Thread pools reuse threads. If MDC is not cleared in `finally`, the next request can log with the previous request's ID. When handing work off to an executor, use proper context propagation or pass context explicitly. With reactive frameworks, use the framework's context mechanism and OpenTelemetry instrumentation rather than assuming `ThreadLocal` always holds.

## 11. Propagating IDs through outbound HTTP clients

Services calling downstream must pass trace context via a propagator and request/correlation IDs per internal contract. When using OpenTelemetry auto-instrumentation, HTTP client instrumentation usually handles trace propagation. Do not manually add another `traceparent` when the SDK already injects one, as that can break traces or corrupt parent links.

For application request IDs, an outbound interceptor can read the ID from request context and attach the header. Verify:

- The header is added exactly once.
- The ID is not pulled from another request in the thread pool.
- The header is not overwritten by untrusted values from calling code.
- Downstream services receive and record the same ID per contract.
- Retries follow explicit rules for request ID and correlation ID.
- When no context exists, the service generates an ID or handles it per policy rather than sending an empty string.

Do not blindly forward all inbound headers downstream. Forward only allowlisted headers; authentication headers, cookies, or internal metadata must follow dedicated policies.

## 12. Correlation IDs for long-running workflows

A distributed trace typically describes a single execution with a bounded lifetime. A business workflow can span minutes, hours, or days, crossing many traces and requests. Correlation IDs tie those steps together.

Example order flow:

1. API receives order creation request and generates a correlation ID.
2. Order service creates the order and emits `OrderCreated`.
3. Inventory worker reserves stock.
4. Payment worker processes payment.
5. Shipping service creates shipment.
6. Notification worker sends completion notice.

Each step may have its own trace or new span under async processing, while preserving the business correlation ID. When a customer reports an error with an order ID, the team can look up the correlation ID and inspect all related events and traces.

Correlation ID does not replace order ID. Order ID identifies a business entity; correlation ID identifies a chain of activities or a workflow. Both can be stored when they serve distinct purposes.

## 13. Using IDs in structured logs and search systems

Logs should be written in structured format, such as JSON, so log systems can filter by field instead of searching unstructured text.

Commonly useful fields:

| Field | Purpose |
| --- | --- |
| `timestamp` | Event time, preferably ISO 8601 UTC or with offset |
| `service.name` | Service name |
| `service.version` | Version/build |
| `deployment.environment` | Local, test, staging, or production |
| `request_id` | Request at API boundary |
| `correlation_id` | Related business workflow |
| `trace_id` | Distributed trace link |
| `span_id` | Current operation |
| `event_id`/`message_id` | Specific message/event |
| `operation` | Normalized operation name or route |
| `status`/`error_code` | Outcome or error code |
| `duration_ms` | Processing time |
| `attempt` | Retry/attempt number if applicable |

Avoid using IDs as high-cardinality metric labels. Metric labels should use bounded values such as service, route template, status class, or error category. Request IDs, trace IDs, and order IDs belong in logs/traces or linked exemplars.

## 14. Querying logs to locate a request

When receiving a defect containing a request ID, the search process should start with that ID and expand outward.

Illustrative query example:

```text
request_id = "req-7f31a2"
```

From the initial results, record:

- Trace ID and span ID.
- Related correlation ID or business ID.
- Service and instance that handled it.
- Start/end timestamps.
- Status/error code and exception.
- Downstream request or message ID.

Then search by trace ID in the tracing backend, or by correlation ID in worker and message consumer logs. If a service generates a new request ID, trace the link via trace context, correlation ID, or outbound logs recording both parent and new IDs.

### Do not rely solely on timestamps

Logs from multiple machines can suffer from clock skew and out-of-order ingestion. Timestamps help narrow the window, while IDs and span/parent relationships are generally more reliable for connecting events. In asynchronous workflows, processing time can be far removed from the initial request time; correlation ID or event ID is key.

## 15. Sampling and observability limits

Distributed tracing may use sampling to limit trace storage costs. As a result, not every request will have a full trace in the backend. However, structured logs should still record the trace ID if context exists, even when the trace is not exported due to sampling policy.

When investigating:

- If a trace exists, use the span tree to identify slow or failing services/operations.
- If no trace exists, search logs by request/correlation ID and check the sampling decision.
- For rare or critical errors, consider tail-based sampling or policies increasing retention of error traces if supported by infrastructure.
- Do not raise sampling across the whole system without evaluating cost and collected data volume.
- Note cases where traces are missing due to broken instrumentation or context propagation, distinguishing them from traces dropped by sampling.

Sampling is an observability boundary, not proof that a request never reached a service. Check logs and message metadata when traces are absent.

## 16. Security and privacy of IDs and context

IDs are usually not secrets, yet accompanying metadata can reveal system structure or link user activities. Baggage requires particular caution because it can be transmitted across many services.

Principles:

- Never put passwords, access tokens, cookies, OTPs, or card details into request IDs, correlation IDs, or baggage.
- Do not embed emails, phone numbers, or personal data into IDs unnecessarily.
- Validate length and characters of externally supplied IDs to prevent log injection.
- Do not use IDs as authentication or authorization mechanisms.
- Restrict baggage fields and forwarded headers across trust boundaries.
- Redact sensitive payloads, query parameters, or headers in logs/traces.
- Restrict log and trace access by environment, role, and retention policy.
- Avoid returning stack traces or unnecessary internal metadata to clients.

A request ID may be returned in responses so users can provide it when reporting errors. Ensure that value contains no internal details or unvalidated caller-controlled data.

## 17. Testing context propagation

Context propagation must be tested as part of API and asynchronous workflows. A test verifying only business responses may fail to detect request IDs being dropped between services or threads.

Tests to include:

1. Request without `X-Request-ID`: service generates a valid ID and returns it in the response.
2. Request with a valid ID: ID is recorded in logs/context and forwarded downstream per policy.
3. Malformed or oversized header: rejected or replaced with a new ID per contract.
4. Two concurrent requests: logs of request A do not contain request B's ID.
5. Async executor: context propagates to background tasks and is cleared after completion.
6. HTTP downstream: trace context is injected properly; application request/correlation IDs are forwarded properly.
7. Message producer/consumer: trace context and correlation ID are passed via headers/envelope.
8. Retry/redelivery: new attempts are identified individually while remaining linked to the workflow/message.
9. Exception path: error logs and responses still carry the request ID for lookup.
10. Security: secrets and personal data do not appear in headers/logs/baggage.

### Testing context leakage in thread pools

An essential test sends two concurrent requests with two different IDs, forces them through a shared executor/thread pool, and verifies each log record contains only its corresponding request's ID. Once requests finish, run another task without context to confirm MDC does not retain stale values.

### Testing message propagation

Publish a message within a trace, then have the consumer extract context and create a processing span. Verify the trace ID connects per policy, event ID stays unchanged on redelivery of the same message, and correlation ID is preserved for the workflow. For batch consumers, verify span links when there are multiple source messages.

## 18. Cross-service failure investigation workflow

When receiving a defect with a request ID or correlation ID, follow this sequence:

1. Verify ID and run context: environment, build, timestamp, API/route, and test data.
2. Search logs at the gateway or the first service receiving the request.
3. Extract trace ID, correlation ID, downstream request IDs, and message/event IDs from logs.
4. Open the distributed trace if available; inspect error spans, duration, and service boundaries.
5. Search logs of each service by trace ID or corresponding request/correlation ID.
6. For async flows, inspect producer logs, message headers, consumer logs, attempts, and dead-letter records.
7. Compare status codes, error codes, exceptions, and timezone-aware timestamps.
8. Identify the first service whose outcome diverges from expected behavior; do not assume the final service returning an error is the origin of the root cause.
9. Attach redacted requests/responses, relevant logs, and traces to the defect.
10. Document the IDs and queries used so others can repeat the investigation.

If an ID is missing in a service, check context propagation, instrumentation, sampling, log field mapping, and trust boundaries. Losing an ID between two services can itself be an independent observability defect, even when the business defect remains reproducible.

## 19. End-to-end example: asynchronous payment stuck in pending state

Suppose a user creates an order and pays. Order API receives the request, Payment service calls the provider, the provider sends a callback, and a message is emitted to update order status. The UI still shows `PENDING` despite a successful callback.

Identifiers can be structured as follows:

| Step | Identifiers to Record |
| --- | --- |
| Client calls Order API | Request ID of order creation request, trace ID |
| Order service creates order | Workflow correlation ID, order ID |
| Order service calls Payment | Downstream request ID if any, trace/span context |
| Payment service calls provider | Payment operation ID, trace/span context |
| Provider callback | New callback request ID, payment reference, and stored correlation ID |
| Payment service emits event | Event ID, correlation ID, and trace context in message headers |
| Order worker processes event | Consumer span, event ID, correlation ID, attempt |
| Order service updates status | Order ID, trace/span ID, and transaction outcome |

The investigator starts from the request ID on the defect, locates the correlation ID and order ID, then looks up the callback request, event ID, and consumer logs. If the callback arrived but the worker did not process it, inspect the queue, retries, and dead-letter queue. If the worker succeeded but the database did not update, inspect Order service transactions and logs. If the event lacks trace context, check producer/consumer propagation—while still linking via event ID/correlation ID.

## 20. Common discrepancies

| Discrepancy | Consequence | Prevention |
| --- | --- | --- |
| Treating request ID, trace ID, and correlation ID as one concept | Unclear scope and hard to link long workflows | Define each ID and propagation contract separately |
| Every service generates IDs without keeping parent ID | Broken links across logs | Propagate correlation ID/trace context and log new IDs if generated |
| Using request ID as idempotency key | Retries can create duplicate side effects | Use an idempotency key per business contract |
| Trusting all headers from clients | Log injection or ID spoofing | Validate, bound, and trust only authorized proxies/services |
| Using ThreadLocal without cleanup | Previous request's ID leaks into next request | Clear MDC in `finally` and use context propagation |
| Not propagating context across queues | Workers cannot link back to originating request | Inject/extract trace context and keep correlation/event ID |
| Creating new spans without parent or link | Fragmented traces | Use OpenTelemetry propagators and span links properly |
| Recording IDs as metric labels | High cardinality and high cost | Put IDs in logs/traces; use bounded values for metric labels |
| Recording tokens or PII in baggage/logs | Sensitive information leakage | Propagate minimal metadata and apply redaction |
| Searching only by timestamp | Missing logs due to clock skew or async delays | Prioritize IDs and span relationships, using time as a helper |

## 21. Implementation and operations checklist

Before rolling out propagation to production or CI, confirm:

- [ ] Request ID, correlation ID, trace ID, span ID, and event ID have distinct definitions.
- [ ] Conventions exist to generate, validate, forward, and return request IDs at the API boundary.
- [ ] IDs from untrusted callers are validated for length and characters.
- [ ] HTTP clients/servers use W3C Trace Context/OpenTelemetry properly.
- [ ] Message producers/consumers inject/extract trace context and preserve correlation/event IDs.
- [ ] Retries and redeliveries have clear attempt metadata, idempotency, and ID semantics.
- [ ] Structured logs include appropriate service, environment, and request/correlation/trace IDs.
- [ ] MDC or logging context is cleaned after requests and propagated across async boundaries.
- [ ] Logs/traces can be linked to test runs, builds, and defects.
- [ ] IDs are not used as high-cardinality metric labels.
- [ ] Secrets, tokens, or PII are not written to headers/baggage/logs improperly.
- [ ] Tests exist for missing/invalid headers, downstream propagation, thread leakage, and message propagation.
- [ ] Sampling policy and absent-trace cases are clearly understood.
- [ ] Investigation workflows record IDs, queries, and artifacts so others can reproduce them.

Effective request ID tracking requires a consistent convention from the API boundary to services, message brokers, and workers. Request ID locates a single request receipt, correlation ID connects long-running workflows, and trace ID/span ID describe distributed execution relationships. When IDs are propagated properly, structured logs are linked to traces, async context survives across queues, and sensitive data is controlled, the team can follow a defect across multiple services and pinpoint the exact first step where the outcome diverged.