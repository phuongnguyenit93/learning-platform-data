# Controlling Diagnostic Overhead and Protecting Data in Logs

Diagnostics help engineering teams understand how reactive pipelines behave, yet every log write, stack trace capture, payload serialization, or metric update consumes resources. A `Flux` can emit thousands of elements per second; logging every element can alter the very behavior you are trying to observe. Logs can also contain tokens, personal data, payment details, or business content that must never reach centralized log storage.

In Java applications using Reactor, diagnostics must serve two goals at once: gather enough signals to find root causes while keeping overhead predictable, and record necessary context while allowing only approved data into logs. Options such as `log()`, `doOnEach`, `checkpoint`, Micrometer Observation, sampling, and structured logging should be placed deliberately in the pipeline.

## 1. Where Does Diagnostic Overhead Come From?

Diagnostics cost more than just the logger call itself. A single log event may allocate objects, read Context, format strings, serialize payloads, enqueue entries, transmit over the network, and persist to storage. Stack traces also walk the call stack and retain extra references in memory.

Common cost drivers:

| Component | Potential overhead | When it matters most |
|---|---|---|
| Per-signal logging | CPU, allocations, I/O, queue contention | High-throughput `Flux` or continuous streams |
| Payload serialization | CPU, memory allocation, copying data | Large payloads, nested objects, or JSON logs |
| Stack traces | Walking call stacks, retaining objects and long strings | Global operator debug enabled or frequent exception creation |
| Metrics | CPU, meter updates, time-series growth | High-cardinality tags |
| Tracing | Creating spans, propagating context, exporting telemetry | Many tiny spans or overly high sampling rates |
| Async logging | Queues, buffers, worker threads, and network | Log producers outpace appenders or collectors |
| Duplicate error logs | Storage consumption and search noise | The same error logged across multiple layers |

Overhead depends on throughput, data size, logger configuration, exporters, and system load. Never assume a `debug` call is free just because that log level is disabled: expressions passed as arguments are still evaluated before the logger receives the call.

## 2. log() Helps During Development, Yet Can Be Too Noisy in Production

Reactor provides the `log()` operator to observe signals such as subscription, request, `onNext`, `onError`, `onComplete`, and cancellation:

~~~java
Flux<Order> orders = orderRepository.findAll()
    .log("orders-pipeline");
~~~

This operator is very helpful while learning or inspecting a small pipeline. It shows how many elements the subscriber requests, what the source emits, and which terminal signal ends the stream.

In production, `log()` can emit excessive lines, especially on long-lived `Flux` streams or high-throughput flows. It can also print element and exception representations that violate data-protection policies. Restrict `log()` to tests, development environments, or low-volume pipeline segments during short-lived investigations.

If you only need specific milestones, use targeted hooks:

~~~java
Flux<Order> orders = orderRepository.findAll()
    .doOnSubscribe(subscription -> log.debug("Started reading orders"))
    .doOnComplete(() -> log.debug("Finished reading orders"))
    .doOnCancel(() -> log.debug("Consumer cancelled reading orders"))
    .doOnError(error -> log.warn("Failed reading orders: {}", safeErrorCode(error)));
~~~

These hooks do not transform errors into different outcomes; they only observe the lifecycle. Even so, each hook has a cost. Keep only events that answer a specific operational question.

## 3. Avoid Logging Full Payloads

A common mistake is passing whole objects to the logger:

~~~java
// Avoid: toString() may include many unnecessary fields.
log.debug("Received request: {}", request);
~~~

`toString()` may print emails, phone numbers, addresses, tokens, cookies, form contents, or payment details. As objects evolve over time, adding a new field can inadvertently expose extra data in logs.

Instead, select fields via an allowlist and build a small log event:

~~~java
log.debug(
    "Order accepted: orderId={}, itemCount={}, channel={}",
    safeOrderId(order.id()),
    order.items().size(),
    safeChannel(order.channel())
);
~~~

Log only fields needed for diagnostics. For example, `orderId` can be replaced with an approved internal reference; customer names, shipping addresses, or payment details are unnecessary if they do not help resolve incidents.

### Allowlists Are Safer Than Blacklists

Blacklists attempt to strip known sensitive fields. When a DTO gains a new field, that field can slip into logs if the filter is not updated. An allowlist explicitly selects permitted fields, failing safely when schemas change.

A dedicated log DTO keeps data bounded:

~~~java
record OrderLogEvent(
    String orderReference,
    String status,
    int itemCount
) {}

OrderLogEvent toLogEvent(Order order) {
    return new OrderLogEvent(
        safeOrderReference(order.id()),
        safeStatus(order.status()),
        order.items().size()
    );
}
~~~

Do not reuse full business DTOs as log DTOs. Separating the two types lets reviewers see exactly which fields may leave the application process.

## 4. Redaction Must Happen Before Data Is Serialized

Redaction masks or removes sensitive data before writing. Do not log raw payloads hoping a downstream pipeline will scrub them later: logs may already have passed through queues, temporary files, collectors, or backups.

For example, if you must log part of a reference code, use a masking function with a clear contract:

~~~java
String maskReference(String value) {
    if (value == null || value.length() < 4) {
        return "[redacted]";
    }
    return "..." + value.substring(value.length() - 4);
}
~~~

This helper is suited only to reference codes where policy permits exposing the last four characters. Do not apply the same masking rule to every data category. Tokens, passwords, session cookies, and secret keys should be omitted from logs entirely.

Data categories that typically must be excluded or handled specially:

- Passwords, API keys, access tokens, refresh tokens, private keys, and secrets.
- `Authorization` headers, cookies, and session identifiers.
- Card numbers, payment security codes, and account credentials.
- Personally identifiable information, addresses, emails, and phone numbers.
- Request/response bodies that may hold user content.
- Data belonging to a different tenant or customer outside the investigation scope.

Do not place sensitive data into exception messages, trace baggage, or metric tags thinking only logs need protection. Metadata can propagate across many observability systems.

## 5. Do Not Rely on Plain Hashes to Hide All Identifiers

Hashing does not automatically anonymize data. Emails, phone numbers, or identifiers with small value spaces can be guessed by hashing lists of common inputs and comparing digests. If you must correlate the same identifier across logs without storing raw values, use tokenization or HMAC with a securely managed secret key, per organizational policy.

Do not invent custom encryption or HMAC algorithms inside loggers. Use an approved data-protection service or utility that emits references irreversible by ordinary log readers. Remember that pseudonymized IDs can still qualify as personal data if they can be linked back to an individual.

## 6. Log Errors Selectively and Avoid Duplicate Logging

An error can travel through a repository, service, controller, and global error handler. If every layer logs a stack trace, one failure produces multiple identical logs. That inflates overhead and obscures useful entries.

A practical guideline:

- Lower layers add context to exceptions or map them to domain errors, without necessarily logging stack traces.
- The error-handling layer owning the request or operation writes one complete log at an appropriate level.
- The response-rendering layer does not re-log the same error if it was already logged at the error boundary.
- Expected business errors can be logged at `info` or `warn` with an error code; unexpected errors warrant a stack trace in one controlled place.

Example of mapping errors and logging at the boundary:

~~~java
Mono<Order> loadOrder(String id) {
    return orderRepository.findById(id)
        .switchIfEmpty(Mono.error(new OrderNotFoundException(id)))
        .onErrorMap(DatabaseException.class,
            error -> new OrderLookupException("ORDER_LOOKUP_FAILED", error));
}

Mono<ServerResponse> handleError(Throwable error) {
    log.error(
        "Request failed: code={}, cause={}",
        safeErrorCode(error),
        safeCauseSummary(error)
    );
    return ServerResponse.status(statusFor(error)).build();
}
~~~

This is an outline; how causes and stack traces are extracted depends on the application's logger configuration. Never put raw SQL, bind parameters, or full response bodies in exception messages. A database error can contain query text, schema names, or input data.

`doOnError` only observes errors; it does not recover them. Let errors continue to the proper error handler and avoid both logging a stack trace and swallowing the error into `Mono.empty()`, which misleads operations into thinking the request succeeded.

## 7. Check Log Level Before Constructing Expensive Data

Parameterized logger APIs typically skip string formatting when a level is disabled:

~~~java
log.debug("Order {} changed to {}", orderId, status);
~~~

However, argument expressions are still evaluated before invoking the logger. If `expensiveSnapshot(order)` serializes a large object, that work runs even when DEBUG is off.

~~~java
if (log.isDebugEnabled()) {
    log.debug("Order snapshot: {}", safeSnapshot(order));
}
~~~

This guard avoids building snapshots when DEBUG is disabled. Even then, `safeSnapshot` must still enforce allowlisting and redaction; enabling DEBUG in production is no excuse to dump raw payloads.

Do not compute hashes, serialize JSON, or construct stack traces solely to pass into a log statement that may be disabled. Measure the cost of logging helpers when they inspect large objects or run frequently.

## 8. Avoid Blocking Work in Diagnostic Callbacks

Callbacks like `doOnNext`, `doOnEach`, and `doOnError` typically run on the signal-emitting thread. In WebFlux, that thread may be an event loop. If a callback performs heavy serialization, synchronous remote log calls, blocking file writes, or long lock waits, it can stall many other requests.

~~~java
Flux<Event> events = eventSource.events()
    .doOnNext(event -> {
        // Extract only a few small, approved fields.
        log.debug("Event received: type={}", safeEventType(event));
    });
~~~

Do not perform the following directly inside event-loop callbacks:

- Synchronous HTTP calls to a log collector.
- Blocking file API writes.
- Serializing entire object graphs.
- Waiting on `Future.get()` or calling `block()`.
- Acquiring locks that may be held for long durations.

Use a logging framework with properly configured asynchronous appenders or ship small events to a separate observability pipeline. Asynchronous logging still involves queue and thread costs; if producers outpace consumers, queues must be bounded with a defined overflow policy. Never let unbounded queues turn logging into a memory growth source.

## 9. Log Sampling for High-Throughput Streams

For a `Flux` emitting many similar events, logging every element rarely provides proportional diagnostic value. Sampling lowers log volume by recording only a subset of events, such as one out of every N elements or a small fraction of requests.

Example logging one out of every 1,000 elements per subscription:

~~~java
Flux<Event> sampledLogs = Flux.defer(() -> {
    AtomicLong count = new AtomicLong();

    return eventSource.events()
        .doOnNext(event -> {
            long current = count.incrementAndGet();
            if (current % 1_000 == 0) {
                log.debug(
                    "Processed event sample: count={}, type={}",
                    current,
                    safeEventType(event)
                );
            }
        });
});
~~~

`defer` creates a dedicated counter per subscription. This example still checks a counter on each element, yet avoids serializing and logging for the vast majority of events. In systems with many subscriptions, consider aggregating counts via metrics rather than emitting periodic logs from every stream.

Sampling is inappropriate for audit logs, mandatory security events, or transactions requiring complete evidence. Nor should critical errors be sampled arbitrarily. A sound policy usually:

- Retains all critical errors and mandatory security events.
- Samples high-frequency success events.
- Records total, error, and sampled counts as metrics so true scale remains visible.
- Attaches the sampling rate to log metadata so analysts know the data is partial.

When sampling by rate, make a consistent decision per request/trace when logs for the same request must stay together. Avoid independent random sampling per log line if doing so breaks continuity across steps.

## 10. Use Targeted Checkpoints Instead of Global Debug Mode

When a pipeline emits an error, a standard stack trace may point to where the exception was created without clearly showing where the pipeline was assembled. Reactor provides `checkpoint` to add diagnostic markers:

~~~java
Mono<Order> order = orderRepository.findById(orderId)
    .checkpoint("order-service.find-order");
~~~

`checkpoint(String)` attaches a description to help identify the site in assembly tracebacks without proactively capturing a full stack trace as force-stack-trace mode does. When a stack trace at the checkpoint is needed, the `checkpoint(description, true)` overload is available, though costlier.

`Hooks.onOperatorDebug()` enables broader assembly stack trace recording for operators assembled after the hook is enabled. This can be invaluable when chasing hard-to-reproduce bugs in development, yet overhead can be substantial since stack traces are collected at many sites.

Recommendations:

- Use `checkpoint("stable description")` at service boundaries or tricky pipeline segments.
- Reserve force-stack-trace checkpoints for areas where they are genuinely needed.
- Enable `Hooks.onOperatorDebug()` sparingly in development or controlled investigation sessions.
- If enabling the global hook, ensure it is applied before the pipelines under diagnosis are assembled.
- Never turn on global operator debug by default on high-throughput production workloads without measuring overhead.

Do not add checkpoints to every operator out of habit. A handful of clearly named markers is far more useful than a sprawling, hard-to-read stack trace.

## 11. Metrics and Tracing Replace Per-Element Logs

Logs answer "what happened in this request?". Metrics answer "how is the system performing over time?". Tracing answers "which components did a request traverse and how long did each step take?".

For reactive pipelines, use:

- **Metrics** for throughput, error rates, latency, subscription counts, cancellations, and queue sizes.
- **Tracing/Observation** for journeys across HTTP clients, services, databases, and message brokers.
- **Logs** for significant events, errors requiring investigation, and approved contextual details.

You do not need to log every `onNext` to measure throughput. A counter or timer delivers aggregated statistics at a fraction of the cost of thousands of log lines.

### Avoid High Cardinality in Metric Tags

Do not use per-request values as metric tags:

- Request ID, trace ID, or span ID.
- User ID, email, or arbitrary tenant ID.
- Full URLs containing path variables or query strings.
- Exception messages or SQL text.

Every tag combination can create a distinct time series, increasing memory and metrics-backend cost. Use bounded label sets such as `operation`, `outcome`, `client`, normalized `error_code`, or `status_class`.

Trace IDs and request IDs are valuable in access-controlled logs, but should stay out of metric labels. Never place secrets or personal data in trace baggage just for easier searching.

## 12. Consistent Log Naming and Structure

Structured logging enables field-based queries without parsing message text. A log event should have meaningful fields and stable data types:

~~~java
log.atInfo()
    .addKeyValue("event", "order.created")
    .addKeyValue("orderRef", safeOrderReference(order.id()))
    .addKeyValue("itemCount", order.items().size())
    .addKeyValue("outcome", "success")
    .log("Order created");
~~~

Fluent APIs like the above depend on your logging backend and SLF4J version. If your application lacks key-value logging support, use safe log DTOs or uniformly structured messages.

A useful log schema typically includes:

- Timestamp, level, service, and environment.
- Stable `event` or `operation` name.
- Normalized `outcome` or `error_code`.
- `trace_id`/`request_id` if permitted by policy.
- Masked or pseudonymized business reference codes.

Do not automatically dump entire HTTP headers, query parameters, or exception objects into structured fields. Structured logging does not sanitize data; it merely makes data easier to query.

## 13. Protecting Logs Across Their Entire Lifecycle

Data-protection policies do not stop at the logger. Logs can reside in containers, files, queues, collectors, search indexes, backups, and alerting tools.

Determine:

1. **Collection:** which fields may be logged and who owns redaction?
2. **Transit:** are logs encrypted in transit to collectors?
3. **Storage:** what retention matches operational purpose and organizational requirements?
4. **Access:** who is allowed to search, download, or share logs?
5. **Export:** can dashboards, tickets, or log screenshots expose data?
6. **Deletion:** how are expired logs and backups purged under policy?

Never log secrets while relying solely on short retention. If a secret ever appears in logs, assess exposure scope and whether credentials must be rotated. Never paste real production logs containing live data into public issues or documentation examples.

## 14. Testing Redaction and Log Data Boundaries

Safe log event construction should be an independently testable component. For example:

~~~java
record SafePaymentLog(String paymentRef, String outcome) {}

SafePaymentLog toSafeLog(Payment payment) {
    return new SafePaymentLog(
        maskReference(payment.reference()),
        safeOutcome(payment.status())
    );
}
~~~

A test verifies sensitive fields never appear:

~~~java
@Test
void safeLogDoesNotContainPaymentSecret() {
    Payment payment = new Payment(
        "PAY-12345678",
        "4111111111111111",
        "secret-token",
        "APPROVED"
    );

    SafePaymentLog safe = toSafeLog(payment);
    String serialized = serializeForTest(safe);

    assertFalse(serialized.contains("4111111111111111"));
    assertFalse(serialized.contains("secret-token"));
    assertTrue(serialized.contains("APPROVED"));
}
~~~

`serializeForTest` represents the serializer used by the application. Tests should use dummy data, never production secrets. If policy mandates removing a field completely, verify the field is absent from output rather than checking only that it was masked.

Alongside unit tests for redactors, add integration tests for appenders or log encoders to verify sensitive data is not re-injected during serialization. Check exception messages, MDC, and structured fields, since sensitive data can leak through multiple paths.

## 15. Common Mistakes

- **Logging whole objects with `toString()`:** schema changes can expose new fields; use allowlists and dedicated log DTOs.
- **Serializing before checking log level:** wastes CPU and memory even when logs are suppressed.
- **Logging every signal with `log()`:** generates huge log volume, raises I/O, and risks leaking payloads.
- **Relying solely on blacklists:** new fields can slip through; prefer allowlists.
- **Masking data after logging:** raw payloads may already have reached queues, files, or collectors.
- **Using plain hashes for emails or phone numbers:** small input domains can be brute-forced; use approved tokenization/HMAC when pseudonymous correlation is needed.
- **Logging stack traces at every layer:** duplicates the same error and inflates storage costs.
- **Calling synchronous log services inside `doOnNext`:** can block the event loop and degrade throughput.
- **Using unbounded log queues:** fast log producers can exhaust heap when outpacing consumers.
- **Sampling audit/security events:** loses mandatory evidence; sample only data eligible for sampling.
- **Enabling global `Hooks.onOperatorDebug()` unmeasured:** assembly stack traces can create heavy overhead.
- **Putting request IDs or user IDs in metric tags:** cardinality explodes and overloads metrics backends.
- **Putting secrets in trace baggage or exception messages:** data spreads across multiple observability systems.
- **Testing only the redactor without testing the encoder:** serializers or MDC can still inject sensitive fields into final log output.

## 16. Workflow for Selecting Diagnostic Signals

Before adding a log, metric, or checkpoint, answer:

1. Which operational question should this signal answer?
2. Can metrics or traces replace per-element logging?
3. Does the log record payloads or only necessary reference IDs and statuses?
4. Which fields are allowlisted, and which must be excluded or masked?
5. Do argument evaluation, serialization, or stack trace capture incur noticeable overhead?
6. Does the callback run on an event-loop or critical signal-processing thread?
7. Can high-frequency success events be sampled while retaining errors and audit events?
8. Are metric tags low-cardinality and stable?
9. Are errors being logged redundantly across layers?
10. Under what policy are logs protected, retained, and access-controlled?
11. Do tests verify redaction on both DTOs and final serializer output?

Good diagnostics provide enough visibility without making pipelines slow, noisy, or leaky. Use `log()` for scoped investigation; use targeted hooks for lifecycles; use `checkpoint` at key boundaries instead of global stack traces; and use metrics and tracing to track trends rather than logging every element. For log contents, favor allowlists, dedicated DTOs, pre-serialization redaction, and single clear error-logging ownership. Combining proper sampling, low-cardinality metric tags, bounded queues, and encoder tests keeps reactive pipelines observable while controlling cost and protecting data.
