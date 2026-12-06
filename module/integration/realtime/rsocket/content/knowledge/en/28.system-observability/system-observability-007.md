# Logging Stream Lifecycles and Limiting Logged Payload Data

RSocket produces asynchronous and potentially long-lived interactions: request-response, fire-and-forget, request-stream, and request-channel. To operate the system, logs must show when an interaction started, how it ended, whether it errored or was cancelled by the client, how long it took, and how many items were processed. At the same time, logging must restrict the payload data recorded to avoid exposing sensitive information, inflating storage costs, or slowing down realtime streams.

A useful principle is **record lifecycle events and payload characteristics, not payload contents by default**. Route, interaction type, correlation ID, duration, item count, data/metadata sizes, and terminal outcome are usually sufficient for diagnosis. When business needs genuinely require logging partial contents, log only allowlisted fields, redact sensitive values, and enforce strict size limits.

This lesson covers logging at the Spring RSocket and Reactor layers, propagating correlation context through pipelines, distinguishing complete/error/cancel, bounding logged content, handling MDC in reactive environments, avoiding excessive item logging, and testing to ensure tokens or private payloads never leak into logs.

## Learning Objectives

After this lesson, you will be able to:

- Identify lifecycle events to log across all four RSocket interaction models.
- Use Reactor operators to record subscribe, next, error, complete, and cancel.
- Attach correlation IDs and routes to structured logs.
- Distinguish application logs, metrics, and distributed tracing.
- Record payload sizes without reading or mutating buffers.
- Design allowlists, redaction, and log field size caps.
- Avoid logging bearer tokens, credentials, personal data, or raw binary payloads.
- Avoid excessive logging in request-stream and request-channel.
- Understand MDC limitations when Reactor switches threads.
- Test lifecycle logs and verify sensitive data does not appear.

## 1. Why Log Interaction Lifecycles?

A request-response usually ends quickly, whereas a request-stream or request-channel may run for minutes or hours. Logging only when the handler is invoked will not reveal whether a stream completed normally, failed with an error, or was cancelled by the client. Conversely, logging every payload can generate millions of lines and expose data.

A lifecycle log record should answer:

- Which interaction is running? What are the route and interaction type?
- Which client or connection sent the request?
- When did the interaction start and end?
- Did it terminate via complete, error, or cancel?
- What were the duration and processed item count?
- Were data and metadata sizes abnormal?
- If it failed, what error type occurred and which correlation ID traces it?

~~~mermaid
sequenceDiagram
    participant C as RSocket client
    participant H as Spring handler
    participant P as Reactor publisher
    participant L as Structured logger
    C->>H: Request + route + metadata
    H->>P: Create publisher
    P->>L: interaction.started
    P-->>L: item count / payload size (sampled)
    alt Complete
        P->>L: interaction.terminated, complete
    else Error
        P->>L: interaction.error
        P->>L: interaction.terminated, error
    else Client cancel
        P->>L: interaction.terminated, cancel
    end
~~~

Lifecycle logs do not replace protocol metrics or tracing. They add context so operators can understand how a specific interaction moved through the system.

## 2. What to Observe Across the Four Interaction Models

Each interaction has a different lifecycle and item count:

| Interaction | Events to Log | Key Considerations |
|---|---|---|
| Request-response | start, complete/error/cancel, duration | Usually at most one response payload |
| Fire-and-forget | start, handler completion/error | No response payload sent back to requester |
| Request-stream | start, count/sample, complete/error/cancel, duration | Can run long and emit many items |
| Request-channel | start, inbound count, outbound count, complete/error/cancel | Both sides can send data concurrently |

Do not assume a request-stream succeeded simply because the handler was called. A stream finishes only when the publisher completes; the client can cancel before then. Similarly, a request-channel may receive several items and then be cancelled mid-stream.

### 2.1. Distinguishing Complete, Error, and Cancel

Reactor provides terminal signals:

| SignalType | Meaning | Log Example |
|---|---|---|
| ON_COMPLETE | Publisher completed normally | termination=complete |
| ON_ERROR | Publisher terminated with an error | termination=error |
| CANCEL | Subscriber cancelled the subscription | termination=cancel |

Cancellation is not necessarily an error. A client may navigate away, switch routes, stop needing updates, or close a stream intentionally. Log cancel as a separate terminal state so dashboards do not misclassify all cancellations as server errors.

A single RSocket connection can multiplex many interactions. Cancelling one stream does not mean the whole connection closed. Log by interaction ID/route to avoid conflating events from multiple streams into one lifecycle.

## 3. Structured Logging for RSocket

Structured logging stores fields under stable keys rather than concatenating everything into plain text. Example record:

~~~json
{
  "timestamp": "2026-11-22T12:30:00.125Z",
  "level": "INFO",
  "event": "rsocket.interaction.terminated",
  "interactionType": "request-stream",
  "route": "telemetry.stream",
  "correlationId": "corr-8f31",
  "connectionId": "conn-42",
  "termination": "cancel",
  "durationMs": 18420,
  "itemsOut": 127,
  "dataBytesIn": 48,
  "metadataBytesIn": 24
}
~~~

Field names should be consistent across services. Baseline field set:

| Field | Meaning |
|---|---|
| timestamp | UTC timestamp |
| event | Lifecycle event name |
| service | Emitting service name |
| interactionType | request-response, fire-and-forget, request-stream, or request-channel |
| route | Normalized RSocket route |
| correlationId | ID linking the request with related logs |
| connectionId | Internal connection identifier if applicable |
| termination | complete, error, or cancel |
| durationMs | Interaction duration |
| itemsIn / itemsOut | Inbound and outbound item counts |
| dataBytesIn / metadataBytesIn | Data and metadata sizes |
| errorType | Exception class name, not the full payload |

Not every log needs every field. Choose fields appropriate for the event and avoid bloated log schemas that are hard to query.

### 3.1. Using SLF4J Parameterized Logging

With a standard logger:

~~~java
log.info(
        "rsocket.interaction.started route={} type={} correlationId={}",
        route,
        interactionType,
        correlationId);
~~~

Never concatenate payloads into log strings. Parameterized logging avoids building unnecessary strings when a log level is disabled, though it does not automatically redact sensitive data.

If your stack uses the SLF4J 2 fluent API or a Logback JSON encoder, attach structured key-value pairs:

~~~java
log.atInfo()
        .addKeyValue("event", "rsocket.interaction.started")
        .addKeyValue("route", route)
        .addKeyValue("interactionType", interactionType)
        .addKeyValue("correlationId", correlationId)
        .log("RSocket interaction started");
~~~

Pick one consistent representation. Never use correlation ID, user ID, or device ID as high-cardinality metric labels; they belong in controlled logs or trace attributes.

## 4. Logging Lifecycles with Reactor

Core operators:

- doOnSubscribe: records when subscription starts.
- doOnNext: counts items or emits sampled logs.
- doOnError: logs error type and stack trace per policy.
- doFinally: logs termination for complete, error, or cancel.
- doOnCancel: runs specifically when the subscriber cancels.

For request-stream:

~~~java
public Flux<TelemetryEvent> watch(
        DeviceQuery query,
        String correlationId) {

    return Flux.defer(() -> {
        long startedAt = System.nanoTime();
        LongAdder itemsOut = new LongAdder();

        log.info(
                "event=rsocket.interaction.started type=request-stream route=telemetry.stream correlationId={}",
                correlationId);

        return Flux.defer(() ->
                        telemetryService.watch(query.deviceId()))
                .doOnNext(item -> itemsOut.increment())
                .doOnError(error ->
                        log.warn(
                                "event=rsocket.interaction.error type=request-stream route=telemetry.stream correlationId={} errorType={}",
                                correlationId,
                                error.getClass().getSimpleName(),
                                error))
                .doFinally(signal -> {
                    long durationMs = TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - startedAt);

                    log.info(
                            "event=rsocket.interaction.terminated type=request-stream route=telemetry.stream correlationId={} termination={} durationMs={} itemsOut={}",
                            correlationId,
                            signal,
                            durationMs,
                            itemsOut.sum());
                });
    });
}
~~~

Flux.defer creates a fresh counter and start timestamp for each subscription. The inner defer also converts synchronous errors during source creation into onError signals so terminal logging still runs. doFinally runs for all three cases: complete, error, and cancel. doOnError logs the exception for diagnostics; the terminated record keeps the overall termination state.

In real services, consider log levels carefully: start/terminated may be DEBUG under very high traffic, while errors may be WARN or ERROR depending on recoverability. Avoid logging the same exception repeatedly at every layer once a single layer owns stack-trace logging.

### 4.1. Request-Response

~~~java
public Mono<DeviceStatus> status(
        DeviceQuery query,
        String correlationId) {

    return Mono.defer(() -> {
        long startedAt = System.nanoTime();

        log.debug(
                "event=rsocket.interaction.started type=request-response route=devices.status correlationId={}",
                correlationId);

        return Mono.defer(() ->
                        deviceService.status(query.deviceId()))
                .doOnError(error ->
                        log.warn(
                                "event=rsocket.interaction.error type=request-response route=devices.status correlationId={} errorType={}",
                                correlationId,
                                error.getClass().getSimpleName(),
                                error))
                .doFinally(signal -> log.debug(
                        "event=rsocket.interaction.terminated type=request-response route=devices.status correlationId={} termination={} durationMs={}",
                        correlationId,
                        signal,
                        TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - startedAt)));
    });
}
~~~

### 4.2. Fire-and-Forget

Fire-and-forget returns no response payload. The handler can still log when processing begins and when the Mono completes:

~~~java
public Mono<Void> recordEvent(
        ClientEvent event,
        String correlationId) {

    return Mono.defer(() -> {
        long startedAt = System.nanoTime();

        log.debug(
                "event=rsocket.interaction.started type=fire-and-forget route=events.record correlationId={}",
                correlationId);

        return Mono.defer(() -> eventService.record(event))
                .doOnError(error ->
                        log.warn(
                                "event=rsocket.interaction.error type=fire-and-forget route=events.record correlationId={} errorType={}",
                                correlationId,
                                error.getClass().getSimpleName(),
                                error))
                .doFinally(signal -> log.debug(
                        "event=rsocket.interaction.terminated type=fire-and-forget route=events.record correlationId={} termination={} durationMs={}",
                        correlationId,
                        signal,
                        TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - startedAt)));
    });
}
~~~

Handler completion does not mean the requester receives a business receipt. FNF is only suitable when the caller accepts no-response semantics.

### 4.3. Request-Channel

Channels must track inbound and outbound item counts separately:

~~~java
public Flux<CommandResult> process(
        Flux<ClientCommand> commands,
        String correlationId) {

    return Flux.defer(() -> {
        long startedAt = System.nanoTime();
        LongAdder itemsIn = new LongAdder();
        LongAdder itemsOut = new LongAdder();

        log.debug(
                "event=rsocket.interaction.started type=request-channel route=commands.process correlationId={}",
                correlationId);

        return commands
                .doOnNext(command -> itemsIn.increment())
                .concatMap(command ->
                        commandService.process(command))
                .doOnNext(result -> itemsOut.increment())
                .doOnError(error ->
                        log.warn(
                                "event=rsocket.interaction.error type=request-channel route=commands.process correlationId={} errorType={}",
                                correlationId,
                                error.getClass().getSimpleName(),
                                error))
                .doFinally(signal -> log.info(
                        "event=rsocket.interaction.terminated type=request-channel route=commands.process correlationId={} termination={} durationMs={} itemsIn={} itemsOut={}",
                        correlationId,
                        signal,
                        TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - startedAt),
                        itemsIn.sum(),
                        itemsOut.sum()));
    });
}
~~~

concatMap preserves command processing order. Using flatMap can increase concurrency, though completion order will not necessarily match input order. Logging separate counts for both directions helps detect cases where many commands arrive but few results are emitted.

## 5. Correlation IDs and Reactor Context

Correlation IDs link an interaction's logs across components. Obtain the ID from a controlled source:

- Metadata sent by a gateway or client, after validating format and length.
- An ID generated by the server if the client did not send one.
- Trace ID from distributed tracing if trace context is already present.

Never trust arbitrary correlation IDs without bounding length and allowed characters. Logged values must be sanitized to prevent log injection via newline or delimiter characters.

### 5.1. Propagating Correlation ID via Reactor Context

Reactor Context attaches data to a subscription, making it safer than relying on ThreadLocal in pipelines that can switch threads:

~~~java
private static final String CORRELATION_ID = "correlationId";

public Mono<Receipt> handle(
        Command command,
        String correlationId) {

    return Mono.deferContextual(context -> {
        String id = context.getOrDefault(
                CORRELATION_ID, "unknown");

        return Mono.defer(() -> commandService.execute(command))
                .doFinally(signal ->
                        log.info(
                                "event=command.terminated correlationId={} termination={}",
                                id,
                                signal));
    }).contextWrite(context ->
            context.put(CORRELATION_ID, correlationId));
}
~~~

contextWrite makes the value available to upstream operators in the subscription. deferContextual reads the value at subscription time, so concurrent subscriptions with different correlation IDs never overwrite each other.

### 5.2. MDC Is ThreadLocal

SLF4J's MDC is typically thread-bound. Reactor can switch execution across threads; therefore, do not set MDC at request start and expect it to appear automatically in every callback.

Options:

1. Use Reactor Context as the primary correlation source.
2. Use Micrometer Context Propagation when the application integrates context propagation with appropriate configuration.
3. If MDC must be set manually, populate and clear it within a synchronous callback scope using try/finally or MDCCloseable.

Example setting MDC inside a callback:

~~~java
.doOnEach(signal -> {
    if (!signal.isOnNext()) {
        return;
    }

    String id = signal.getContextView()
            .getOrDefault(CORRELATION_ID, "unknown");

    try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("correlationId", id)) {
        log.debug("event=command.item.processed");
    }
})
~~~

Never leave MDC populated after a callback returns, because the thread may be reused for another request. If your system uses Micrometer Tracing or Observation, prefer the ecosystem's standard context propagation instead of building a custom ThreadLocal mechanism.

## 6. Logging Payload Sizes Without Logging Content

Logs typically need to know how large a payload is, not every byte inside it. For a raw RSocket Payload, measure readable bytes:

~~~java
int dataBytes = payload.data().readableBytes();
int metadataBytes = payload.metadata().readableBytes();

log.debug(
        "event=rsocket.payload.received dataBytes={} metadataBytes={}",
        dataBytes,
        metadataBytes);
~~~

Reading readableBytes requires no String conversion and does not expose payload content. Do not call readBytes or advance readerIndex merely to log. Payloads may be backed by reference-counted ByteBufs; observation code must not arbitrarily retain/release or alter buffer ownership.

At the Spring Messaging layer, handlers normally receive decoded DTOs rather than raw Payloads. In that case, log sizes from transport instrumentation or a controlled serializer; do not re-serialize DTOs just to compute size if doing so costs CPU or triggers side effects.

### 6.1. Data and Metadata Have Different Sensitivities

Metadata can contain routes, correlation IDs, MIME types, tenant context, or bearer authentication. Never assume metadata is safe simply because it is not the data section.

Fields to avoid logging:

- Authorization or bearer tokens.
- Cookies, session IDs, API keys, and secrets.
- Passwords, one-time verification codes, and private keys.
- Message contents containing PII, payment details, or health data.
- Binary payloads or unclassified user content.

Metadata size can also help detect abnormal payloads, without logging the raw metadata buffer.

## 7. Limiting Logged Payload Data

The safe default is not logging raw payloads. If a business requirement calls for logging partial content, apply layered controls:

1. **Allowlist**: select only explicitly approved fields.
2. **Redaction**: mask tokens, emails, phone numbers, or sensitive identifiers per policy.
3. **Truncation**: cap character or byte count after redaction.
4. **Sanitization**: strip or escape CR, LF, and control characters to prevent log injection.
5. **Access control**: restrict who can read logs containing business data.
6. **Retention**: set retention periods aligned with operational purpose.

Example converting a DTO into a log summary:

~~~java
public record CommandLogSummary(
        String commandType,
        String deviceId,
        int payloadBytes,
        String correlationId) {
}

CommandLogSummary summarize(
        DeviceCommand command,
        int payloadBytes,
        String correlationId) {

    return new CommandLogSummary(
            command.type(),
            safeIdentifier(command.deviceId()),
            payloadBytes,
            safeCorrelationId(correlationId));
}
~~~

The summary contains only selected fields. If deviceId or correlationId is considered sensitive in your system, hash it via HMAC with a secret key or replace it with an internal ID; unkeyed plain hashes of low-entropy values can be reversed.

### 7.1. Truncation Does Not Replace Redaction

Never truncate a payload first and assume the remainder is safe. A token or sensitive identifier may sit right at the start of the string. The correct order is field selection, redaction, sanitization, and then truncation.

When truncating Unicode strings, enforce code-point or byte limits using clear rules; never slice arbitrarily inside a UTF-8 character. For binary payloads, log only size and content type unless a specialized parser and explicit policy apply.

### 7.2. Limiting Sampled Logs

If there is a valid reason to sample approved content:

- Keep limits very small, e.g., at most 256 characters after redaction.
- Never sample authentication metadata.
- Never sample payloads belonging to prohibited data categories.
- Apply a sampling rate so not all requests are logged.
- Add a field such as payloadTruncated=true whenever content was trimmed.

Do not treat the 256-character example as a mandatory limit for every system. Actual limits should reflect data policy, payload types, and storage costs.

## 8. Avoiding Excessive Item Logging in Streams

A request-stream can emit thousands or millions of items. Writing an INFO log per item increases I/O, ingestion costs, and pressure on the logging pipeline. It can also slow down the stream being observed.

Instead of logging every item:

- Log one start event and one terminal event.
- Count inbound/outbound items.
- Sample by rate or every N items at DEBUG.
- Log WARN when payloads exceed thresholds or streams misbehave.
- Use metric histograms/counters for volumes and durations.

Example sampling every 100 items:

~~~java
AtomicLong count = new AtomicLong();

return source.doOnNext(item -> {
    long current = count.incrementAndGet();
    if (current % 100 == 0) {
        log.debug(
                "event=rsocket.stream.progress route={} itemsOut={}",
                route,
                current);
    }
});
~~~

With multiple subscribers, create the counter inside defer so each subscription has independent state. If the source is shared, decide explicitly whether to count upstream items once or items delivered to each client.

## 9. Logging Large Payloads and Size Warnings

Limits on logged payload data differ from limits on payloads accepted over the transport:

| Limit | Purpose |
|---|---|
| Maximum inbound payload size | Protects memory, decoders, and servers from oversized messages |
| Maximum logged field size | Caps log volume and stored data |
| Maximum metadata size | Reduces risk of abnormal or bloated metadata |
| Maximum stream item count/rate | Caps work or logs generated over time |

A payload can be valid for the transport yet still prohibited from being logged in full. Conversely, logging size alone does not replace enforcing payload limits at the protocol, server, or application layer.

Example warning when payloads exceed a threshold:

~~~java
private static final int WARN_PAYLOAD_BYTES = 64 * 1024;

void logPayloadSize(
        String route,
        int dataBytes,
        int metadataBytes) {

    if (dataBytes > WARN_PAYLOAD_BYTES) {
        log.warn(
                "event=rsocket.payload.large route={} dataBytes={} metadataBytes={}",
                route,
                dataBytes,
                metadataBytes);
        return;
    }

    log.debug(
            "event=rsocket.payload.received route={} dataBytes={} metadataBytes={}",
            route,
            dataBytes,
            metadataBytes);
}
~~~

The threshold in the example is illustrative. Base thresholds on payload contracts, transport frame limits, memory budgets, and actual message sizes.

## 10. Where to Log in Spring RSocket

Three common observation layers exist:

| Layer | Appropriate Information |
|---|---|
| RSocket transport/protocol instrumentation | Connections, frame/interaction types, setup, cancel, and transport errors |
| Spring Messaging handler | Route, business context, correlation ID, and processing outcome |
| Reactor publisher | Subscription, item count, error, completion, cancellation, and duration |

Do not rely solely on controller-entry logs if you need to see cancellations or errors occurring after the handler returns a publisher. Operators placed in the pipeline observe the entire subscription lifecycle.

At the raw RSocket API, interceptors or wrappers around RSocket can observe protocol-level interactions. When doing so, interceptors must preserve publisher semantics, demand, cancellation, and Payload ownership. Never consume buffers, add extra subscriptions, or alter subscriptions just to log.

With Spring Messaging, placing logging operators around the publisher returned by the handler is usually the simplest approach. This ties logs directly to routes and business logic while the framework continues managing subscriptions.

## 11. Distinguishing Logs, Metrics, and Tracing

The three telemetry types complement each other:

| Type | Answers | Examples |
|---|---|---|
| Log | What happened to a specific interaction? | route, correlation ID, exception, termination |
| Metric | Is the system healthy overall? | request rate, error count, duration histogram, active streams |
| Trace | Which services/spans did a request traverse? | RSocket ingress → broker publish → downstream service |

Do not use logs as a replacement for metrics. To obtain p95 latency or active stream counts, use histograms/gauges. To connect a request across services, use distributed tracing with properly propagated trace context.

Avoid placing user ID, connection ID, correlation ID, or device ID into high-cardinality metric labels. Those values fit logs/traces when governed by data protection policies.

## 12. Async Logging and Realtime Impact

Logging introduces I/O and serialization overhead. If an appender writes synchronously to disk or network, processing callbacks can stall. For high-rate streams, consider an async appender with explicit configuration:

- Bounded queue to prevent unbounded heap growth.
- Full-queue policy: block, drop, or discard by level.
- Monitor dropped log counts and queue utilization.
- Do not route mandatory audit logs to an appender that can silently drop them.
- Never create a new thread or executor per interaction.

Async logging offloads log writing from processing threads, though event creation, formatting, and serialization are still not free. Sampling and field reduction remain necessary.

Do not dedicate a separate reactive scheduler per log event. Let the logging framework manage appenders and queues.

## 13. Common Mistakes

### Logging Entire Payloads at INFO

This risks leaking data, inflating storage costs, and slowing streams. Log only allowlisted fields and sizes.

### Logging Only at Handler Start

You miss whether the stream completed, errored, or was cancelled. Attach doFinally to record terminal state.

### Treating Cancel as a Server Error

Clients can cancel legitimately. Log termination=cancel separately from errors.

### Logging Every Item of a Request-Stream

Log volume can exceed business traffic. Count, sample, or log periodically.

### Reading Raw Buffers Just to Log

This can advance reader indices, copy bytes, or cause ownership bugs. Read only readableBytes when measuring size.

### Logging Metadata Assuming It Is Non-Sensitive

Metadata may hold bearer tokens or credentials. Never log the raw metadata section.

### Treating MDC as Automatic Context in Reactor

MDC is ThreadLocal; thread switches can lose or leak values. Use Reactor Context and proper context propagation.

### Swallowing Errors After Logging

Logging is not error handling. Do not convert errors into completions just to hide stack traces when callers or frameworks need to know a request failed.

### Putting Unique IDs in Metric Labels

Cardinality explodes and exhausts metrics memory. Keep detailed IDs in logs or traces.

## 14. Testing Lifecycle Logs and Payload Limits

Tests must verify both expected events and permitted data:

1. Request-response emits start and terminal complete logs.
2. Client-cancelled request-stream records terminal cancel.
3. Failing publisher records an error log and terminal error.
4. Request-channel counts inbound and outbound separately.
5. Correlation IDs stay accurate per subscription and never bleed between two requests.
6. Payload summaries include only allowlisted fields.
7. Bearer tokens and credentials never appear in logs.
8. Oversized payloads produce only size/warning logs without raw content.
9. Large streams do not produce one INFO log per item.
10. MDC is cleared after callbacks and does not leak to the next request.
11. Log appender queues are bounded and full-queue behavior is verified.

### 14.1. Testing Complete and Cancel

~~~java
@Test
void logsCancellationAsItsOwnTermination() {
    List<SignalType> terminations = new CopyOnWriteArrayList<>();

    Flux<Long> stream = Flux.interval(Duration.ofMillis(20))
            .doFinally(terminations::add);

    StepVerifier.create(stream)
            .expectNext(0L)
            .thenCancel()
            .verify();

    assertThat(terminations).containsExactly(SignalType.CANCEL);
}
~~~

This test verifies Reactor emits CANCEL in the terminal hook. With a real logger, use a test appender to verify event names and termination fields.

### 14.2. Testing That Secrets Are Not Logged

~~~java
@Test
void payloadSummaryDoesNotExposeBearerToken() {
    String token = "test-secret-token";
    CommandLogSummary summary =
            logSummaryFactory.create(
                    new DeviceCommand("restart", "device-17"),
                    128,
                    "corr-17");

    String serialized = objectMapper.writeValueAsString(summary);

    assertThat(serialized).doesNotContain(token);
    assertThat(serialized).contains("device-17");
}
~~~

This test verifies the summary allowlist. Add test-appender tests across the full lifecycle logger to ensure exception messages, metadata, and debug logs never leak tokens accidentally.

## 15. Implementation Checklist

Before enabling RSocket logging in production, confirm:

1. Every interaction logs appropriate start and terminal states.
2. Complete, error, and cancel are distinguished.
3. Request-channel counts inbound and outbound separately.
4. Logs use controlled routes, interaction types, and correlation IDs.
5. Reactor Context is the primary context source; MDC is not retained across thread reuse.
6. Raw payload content is not logged by default.
7. Only allowlisted fields are logged; sensitive data is redacted.
8. Sampled payloads are bounded and sanitized for CR/LF.
9. Data bytes and metadata bytes are measured without changing buffer ownership.
10. Stream item logs are sampled or aggregated.
11. Log levels and sampling match traffic volume.
12. Async appenders use bounded queues and explicit overflow policies.
13. Metrics and tracing are used for latency, rates, and distributed flows.
14. Detailed correlation IDs are not used as metric labels.
15. Tests verify tokens/secrets never appear in logs.
16. Log retention and access permissions match the sensitivity of logged data.

## 16. Summary

Effective RSocket logging describes interaction lifecycles rather than dumping payload contents indiscriminately. Use Reactor operators to observe start, error, and terminal signals; distinguish complete, error, and cancel; record duration, item counts, routes, correlation IDs, and data/metadata sizes. For large streams, sample or aggregate instead of logging each item.

Payloads should not be logged verbatim by default. Apply allowlists, redaction, sanitization, and bounded truncation; never log bearer tokens or unclassified metadata. In reactive pipelines, propagate correlation via Reactor Context and scope MDC strictly to callbacks with cleanup. Combine logs with metrics and tracing to diagnose systems without turning logging into a data leak or realtime bottleneck.

## References

- [Spring Framework Reference — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Project Reactor Reference — Reactor Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)
- [Project Reactor API — Flux doFinally and lifecycle operators](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [SLF4J Manual — MDC](https://www.slf4j.org/manual.html#mdc)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
