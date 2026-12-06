# Observing Send Errors, Connection Errors, and Receiver-Side Processing Errors

Fire-and-forget (FNF) fits cases where a client needs to send a message without receiving an immediate business result in the same interaction. For example, an application sends telemetry, records a user event, or emits an update signal that does not require a synchronous response. This model reduces the cost of waiting for responses, but it also makes error detection different from request-response: the sender has no response payload to confirm that the server processed the message successfully.

When operating FNF, you must distinguish at least three error groups: errors occurring on the client while preparing or sending a message; transport/connection errors that interrupt message delivery; and errors occurring after the server received the message when business processing fails. These three groups occur at different times and have different visibility. If you only log "send completed," the system may assume data was saved when the server never processed it.

This lesson covers the FNF lifecycle, how to classify and observe errors on client and server, Java Spring Boot examples, retry and idempotency strategies, and testing practices so that successful sending is never conflated with successful processing.

## 1. What Does FNF Confirm?

In RSocket, a client opens a fire-and-forget interaction with a `REQUEST_FNF` frame. The frame carries a payload and requests no business response payload. The server receives the message and dispatches it to the matching handler. Unlike request-response, there is no regular response stream for the server to return a processing result to the client.

```mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    C->>S: REQUEST_FNF (streamId, event payload)
    Note right of S: Dispatch to handler
    Note right of C: Do not wait for response payload
    S->>S: Process business logic
```

The key is to distinguish the following milestones:

1. The application constructs the payload and invokes the send API.
2. The client serializes the payload and accepts the send operation.
3. The frame is written over the transport or handed over by the runtime to the sending layer.
4. The server receives the frame and dispatches it to the route/handler.
5. The handler completes business processing, such as saving to a database or publishing to a broker.

A completion signal on the client normally only confirms that the client-side send operation finished according to the library's contract. It is not an acknowledgment that the server-side database committed or the business work succeeded. FNF provides no durable delivery guarantee, exactly-once guarantee, or end-to-end processing confirmation.

Therefore, FNF fits data that can tolerate loss, can be recovered from another source, or is protected by a separate confirmation/reconciliation mechanism. If every message must produce a known outcome, choose request-response or a messaging system with appropriate acknowledgments and durable storage.

## 2. Send Lifecycle and Failure Points

To observe errors, trace the path of a message from the client to its final processing destination:

```mermaid
flowchart TD
    A[Application creates event] --> B[Validate and serialize]
    B -->|Local error| L1[Client records send failure]
    B --> C[Check session and send REQUEST_FNF]
    C -->|No connection or transport error| L2[Client records connection/send error]
    C --> D[Server receives frame]
    D -->|Cannot decode/no route/unauthorized| L3[Server records dispatch error]
    D --> E[Handler processes business logic]
    E -->|Business error| L4[Server logs, metrics, internal retry, or dead-letter]
    E --> F[Complete defined processing step]
    F --> G[No business response in FNF]
```

Common failure points:

| Stage | Example error | Where it can be observed |
|---|---|---|
| Payload creation | Missing fields, invalid values | Client before calling RSocket |
| Serialization | Codec does not support data type, encoding error | Client/runtime |
| Opening interaction | Setup incomplete, session closed, or unable to create request | Client/RSocket runtime |
| Transport send | Socket closed, reset, timeout, or send-layer backpressure | Client transport/runtime |
| Receive and dispatch | Invalid metadata, non-existent route, payload decode error | Server/RSocket runtime |
| Authentication/authorization | Expired token, client lacks permission for route | Server security/handler |
| Business processing | Database error, broker rejection, business validation failure | Server handler/service |
| Persistence/forwarding | Commit failure, outbox or dead-letter write failure | Server persistence/messaging |

Not all errors appear on the same side. Serialization errors can occur before the frame leaves the client; connection errors typically appear at the client transport; processing errors after the server receives the payload must be captured on the server. With FNF, you cannot rely on a response to aggregate all outcomes into a single signal.

## 3. Client-Side Send Errors

Send errors occur when the client fails to complete handing the message off to the sending layer under the API contract. Common causes include:

- Invalid or unserializable input data.
- Client has not finished setting up the RSocket session, or the session is already closed.
- Transport cannot write the frame because the connection was closed or reset.
- Client emits messages faster than the sending layer can accept them and bounded buffers/queues fill up.
- Metadata fails to serialize/encode, preventing the client from forming a valid payload. A non-existent route is usually only detected on the server during dispatch.

With Spring `RSocketRequester`, `send()` returns `Mono<Void>` for an FNF operation. You can attach logs/metrics to the publisher's completion or error signals:

```java
Mono<Void> sendTelemetry(TelemetryEvent event) {
    return requester
        .route("telemetry.ingest")
        .data(event)
        .send()
        .doOnSuccess(ignored ->
            log.debug("FNF send completed, eventId={}", event.eventId())
        )
        .doOnError(error ->
            log.warn("FNF send failed locally, eventId={}",
                event.eventId(), error)
        );
}
```

`doOnSuccess` here only marks that the send publisher completed according to client API semantics. It does not prove the server handler ran or data was committed. Metric and log names should reflect this exact milestone, such as `fnf_send_completed`, instead of `event_processed_successfully`.

### 3.1. Must Subscribe to or Compose the Publisher

Reactor publishers are lazy: without a subscriber or composition into a subscribed pipeline, the send operation may never run. In a WebFlux controller, return `Mono<Void>` to the framework or compose it into the current pipeline:

```java
@Service
class TelemetryPublisher {

    private final RSocketRequester requester;

    TelemetryPublisher(RSocketRequester requester) {
        this.requester = requester;
    }

    Mono<Void> publish(TelemetryEvent event) {
        return requester
            .route("telemetry.ingest")
            .data(event)
            .send();
    }
}
```

Do not call `.subscribe()` arbitrarily inside a request handler just to "run in the background." Doing so detaches errors from the request lifecycle and complicates cancellation, backpressure, and shutdown management. If background processing is required, place the work into a queue/background component with a well-defined lifecycle and observability.

### 3.2. Handling Send Errors

You can classify errors to record metrics, perform bounded retries, or place events into a local queue:

```java
Mono<Void> publish(TelemetryEvent event) {
    return requester
        .route("telemetry.ingest")
        .data(event)
        .send()
        .onErrorResume(error -> {
            log.error("Unable to send eventId={}", event.eventId(), error);
            return retryQueue.enqueue(event);
        });
}
```

This example assumes `retryQueue.enqueue` persists durably or follows a well-defined policy. An in-memory-only queue can lose data when the process stops. If enqueueing also fails, that error must be recorded and acted on appropriately, such as returning an error to the caller, raising an alert, or rejecting additional input.

Do not retry indefinitely directly on the event loop. Use bounded retries, exponential backoff, jitter, and a cap on pending events. When the connection recovers, the queue can replay events in order or by partition key if the business requires it.

## 4. Connection Errors and the Uncertainty Boundary

Connection errors can happen before, during, or right after the client sends a frame. For example, a socket resets just as the client writes `REQUEST_FNF`. In that situation, the client may know the send operation failed, yet cannot always know whether the server received the frame before the link broke.

This is the most important uncertainty boundary in FNF:

- If an error occurs before the frame is handed to the transport, the message was not sent.
- If the transport reports an error during writing, delivery status may be indeterminate.
- If the client completes sending locally and the connection drops right afterward, the server may have received it, be processing it, or have missed it.

Because there is no business acknowledgment, the client cannot deduce the final state solely from connection closure. Automatically resending every event after reconnect can duplicate an already-processed event. Not resending can lose an event that never reached the server.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Network
    participant S as Server
    C->>N: REQUEST_FNF (eventId=evt-42)
    alt Frame did not reach server
        N--xS: Connection dropped
        Note over C: Client sees transport error; server did not receive event
    else Server received frame
        N->>S: REQUEST_FNF (eventId=evt-42)
        S->>S: Process event
        N--xC: Connection dropped before client knows state
        Note over C,S: Client has no business acknowledgment to confirm outcome
    end
```

### 4.1. Distinguishing Connection Errors from Request Errors

One connection can carry many streams. When the transport closes, many running interactions are affected simultaneously. With FNF, operations already sent have no response payload to confirm them; other request-response or stream calls may surface clearer errors via their publishers.

Track separately:

- Connections established and closed.
- Reconnect attempts, reconnect duration, and close reasons.
- FNF send publishers reporting errors.
- Events placed into the retry queue and events replayed.
- Events actually received and successfully/unsuccessfully processed by the server.

Never use a `connection_success` metric as a proxy for `event_delivery_success`. The two metrics measure different events.

### 4.2. Reconnect Does Not Automatically Replay Sent FNF Requests

Reconnecting creates a new connection/session or resumes a session depending on the implementation's resume capability. It does not automatically replay prior FNF messages whose arrival at the server is uncertain to the client. If replay is needed, the application must store events and decide whether to resend according to its own policy.

For events that can be lost, you may accept dropping them after logging the error. For critical events, persist the event before sending, retain unconfirmed events in an outbox/retry store, and use an application-layer confirmation mechanism. Mark an event complete only after receiving the corresponding business acknowledgment.

## 5. Receiver-Side Processing Errors

Receiver-side processing errors occur after the server has received the frame and begun dispatching or running the handler. Examples:

- Route does not exist or metadata is invalid.
- Payload cannot be deserialized into the expected type.
- Client is not authorized to send events to the route.
- Business validation fails.
- Database timeout, transaction rollback, or broker unavailable.
- Handler fails due to a bug or server resource exhaustion.

FNF has no business response payload to return success/failure status to the client. Consequently, the server must observe errors itself using logs, metrics, tracing, and appropriate error storage. A handler error does not become a business acknowledgment that the client can rely on unless the application designs a separate confirmation channel.

### 5.1. Spring Boot Handler

An FNF handler typically receives a payload and returns `Mono<Void>`:

```java
@Controller
class TelemetryController {

    private final TelemetryService telemetryService;

    TelemetryController(TelemetryService telemetryService) {
        this.telemetryService = telemetryService;
    }

    @MessageMapping("telemetry.ingest")
    Mono<Void> ingest(TelemetryEvent event) {
        return telemetryService.persist(event)
            .doOnSuccess(ignored ->
                log.debug("Telemetry processed, eventId={}", event.eventId())
            )
            .doOnError(error ->
                log.error("Telemetry processing failed, eventId={}",
                    event.eventId(), error)
            );
    }
}
```

The handler logs success after `persist` completes, rather than logging immediately upon frame receipt. If `persist` is a reactive operation that only completes after commit, that log reflects the processing milestone much better. If the service only enqueues to a broker, the log should explicitly say `queued` or `published_to_broker` instead of calling it `processed`.

### 5.2. Routing Errors to a Dead-Letter or Error Store

If you want the server to keep running and save failed events for investigation/replay, you can handle errors in the handler:

```java
@MessageMapping("telemetry.ingest")
Mono<Void> ingest(TelemetryEvent event) {
    return telemetryService.persist(event)
        .onErrorResume(error -> {
            log.error("Persist failed, eventId={}", event.eventId(), error);
            return deadLetterStore.save(event, error).then();
        });
}
```

If writing to the dead-letter store succeeds, the handler completes, but that only indicates the event was recorded in the error store; the primary business processing has not occurred. Metrics must separate `processed`, `dead_lettered`, and `dead_letter_write_failed`.

If writing to the dead-letter store also fails, do not swallow the error silently. Let the error propagate to the server's centralized error-handling mechanism, raise an alert, and ensure enough context is captured for investigation. Even then, the FNF client still has no standard business response to know whether the server wrote to the dead-letter store.

### 5.3. Errors Occurring Before Entering the Handler

Not every receive error passes through `@MessageMapping`. Deserialization failures, metadata decoding errors, routing failures, or authentication errors can occur before the handler method is invoked. Placing `doOnError` only inside the handler is therefore insufficient.

Combine:

- The RSocket server/transport error handler according to the implementation.
- Spring Messaging exception handlers for errors mappable at the messaging layer.
- Codec/decoder and security filter logs.
- Metrics for route-not-found, decode failures, authentication failures, and connection errors.
- A correlation ID or event ID in metadata/payload to link client logs with server logs.

Do not assume every server-side error can be returned to the FNF client. If the caller needs to know whether an event was accepted or processed, a separate acknowledgment must be designed.

## 6. Error Classification and Response Table

| Error category | Example | Primary handling location | Common response |
|---|---|---|---|
| Client-side validation | Event missing ID or invalid data | Client before sending | Reject early, record validation failure metric |
| Serialization | Codec does not support payload type | Client | Fix schema/codec; do not retry the same malformed payload |
| No session yet | Client sends before setup completes | Client | Wait for connection readiness or place into a bounded queue |
| Transport/send | Socket reset, timeout, write failure | Client | Bounded retry; mark delivery status as uncertain |
| Decode/route | Malformed payload, non-existent route | Server runtime | Logs, metrics, alerts; check version/schema/route |
| Authentication/authorization | Invalid token or missing permission | Server security | Reject, log audit; do not retry blindly |
| Business processing | Downstream database or service failure | Server handler | Bounded internal retry, transaction, DLQ/error store |
| Duplicate event | Client replays after connection loss | Server business logic | Idempotency key, deduplication, and storing outcome |
| Overload | Full queue/buffer, server overloaded | Both sides | Rate limiting, backpressure at the right layer, load shedding |

Classification helps pinpoint where to fix issues. For example, a serializer error cannot be fixed by reconnecting; a receiver-side database error cannot be verified by a successful `send()` on the client; an authorization error should never be retried indefinitely.

## 7. Designing Confirmations When FNF Is Not Enough

If the system only needs to emit telemetry that can tolerate loss, FNF can be a suitable choice. For important messages, define the exact level of confirmation desired:

| Confirmation level | Meaning | Implementation |
|---|---|---|
| Local send completion | Client completed the send operation per local API | Observe the `send()` publisher |
| Server received | Server received and accepted the event | Send a separate business acknowledgment or use request-response |
| Persisted | Event was durably stored | Emit acknowledgment only after commit or broker durable publish confirmation |
| Processed | Business logic completed | Return processing status via request-response, event callback, or status query |

### 7.1. Switch to Request-Response When Immediate Confirmation Is Needed

If the client needs to know whether the server received/saved the event, using request-response is clearer:

```java
Mono<IngestReceipt> sendImportantEvent(ImportantEvent event) {
    return requester
        .route("events.ingest")
        .data(event)
        .retrieveMono(IngestReceipt.class);
}
```

The server returns `IngestReceipt` only after reaching the agreed confirmation milestone, such as database commit or broker durable acknowledgment. The receipt name should clarify whether it confirms `accepted`, `persisted`, or `processed`; do not collapse distinct states into a single `success`.

### 7.2. Keep FNF and Confirm via a Separate Channel

In some systems, the client still wants non-blocking sending on the primary path while learning the outcome later. It can send FNF with an `eventId`, and the server emits an acknowledgment event over a subscribed stream or lets the client query status by `eventId`.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_FNF (eventId=evt-42)
    Note over C,S: No response in the FNF interaction
    S->>S: Validate and persist event
    S-->>C: EventAck via separate stream/route
    C->>C: Mark eventId as confirmed
```

The acknowledgment channel needs a correlation ID, explicit states, timeouts, and recovery when the client goes offline. If acknowledgments can also be lost, the client must be able to re-query status by event ID. This mechanism is more complex than request-response, though it can fit when decoupling the sending path from the status-receiving path.

### 7.3. Outbox and Durable Broker

For critical events, the sending client or service can write the event to an outbox in the same transaction as the business data change. A background publisher reads the outbox and sends events to a broker or server. After receiving durable confirmation from the broker/target, the publisher marks the record as sent. The consumer processes idempotently and has a DLQ for unprocessable events.

An outbox avoids situations where the database commits without emitting the event, or the event is emitted even though the business transaction rolled back. However, an outbox does not create end-to-end exactly-once by itself; the consumer still needs deduplication/idempotency because the publisher can replay after losing an acknowledgment.

## 8. Retries, Backoff, and Idempotency

Retrying FNF must address the uncertainty problem: when an error occurs, the client may not know whether the server received the message. Resending can recover from a lost event, yet it can also create a duplicate.

### 8.1. Attach a Stable Event ID

Every important event should carry a unique ID generated before the first send attempt. Keep that exact ID on retries. The server stores processed IDs or uses a unique constraint to detect duplicates.

```java
public record TelemetryEvent(
    String eventId,
    String deviceId,
    Instant occurredAt,
    BigDecimal value
) {}
```

Never generate a new event ID for each retry; doing so prevents the server from recognizing the attempts as the same event.

### 8.2. Bounded Retries

Example client-side retry policy:

```java
Mono<Void> publishWithRetry(TelemetryEvent event) {
    return requester
        .route("telemetry.ingest")
        .data(event)
        .send()
        .retryWhen(Retry.backoff(3, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(3))
            .jitter(0.5)
            .filter(this::isTransientSendFailure));
}
```

This example illustrates retrying client-observed send errors. Because there is no business acknowledgment, a retry can still resend an event that the server already received before the connection dropped. Therefore, use this only for events with idempotency/deduplication or events that tolerate duplicates. `isTransientSendFailure` must exclude payload, schema, route, and authorization errors that waiting cannot fix.

Do not retry permanent errors such as invalid data or missing permissions. When queues fill up or the server is overloaded, cap retry counts and event retention time to avoid generating a larger load spike once the system recovers.

### 8.3. Receiver-Side Deduplication

A straightforward approach is storing `eventId` with a unique constraint:

```java
Mono<Void> persistOnce(TelemetryEvent event) {
    return repository.insertIfAbsent(
        event.eventId(), event.deviceId(), event.occurredAt(), event.value()
    ).then();
}
```

`insertIfAbsent` represents an atomic operation provided by the repository/database. Do not implement deduplication by reading whether an ID exists and then inserting if two requests can run concurrently; a race condition could allow both to insert.

## 9. Observability via Logs, Metrics, and Tracing

FNF requires observability at both ends. Client logs show how the application created/sent events; server logs show whether events arrived, were dispatched, and how far they were processed. Both sides should share `eventId` or `correlationId` to link traces.

### 9.1. Structured Logging

Fields to include:

- `eventId`: stable identifier of the event.
- `route`: RSocket route receiving the event.
- `deviceId` or `tenantId`: necessary business scope, avoiding sensitive information.
- `phase`: `created`, `send_started`, `send_completed`, `send_failed`, `received`, `processed`, `dead_lettered`.
- `errorType` and `errorCode`: classified error category.
- `connectionId` or log-safe session information: helps correlate connection events.
- `attempt`: delivery attempt number, if retried.
- `durationMs`: elapsed time at each stage.

Do not log the entire payload if it contains sensitive data. Event ID, route, and filtered metadata are usually sufficient to correlate logs. Do not use event ID as a metric label if cardinality is too high; event ID belongs in logs and traces.

### 9.2. Separate Metrics by Milestone

| Suggested metric | Meaning |
|---|---|
| `fnf_send_attempt_total` | Number of times the client initiated an FNF send. |
| `fnf_send_completed_total` | Number of send publishers completed on the client. |
| `fnf_send_failed_total` | Number of send errors observed by the client. |
| `fnf_server_received_total` | Number of events received/dispatched by the server. |
| `fnf_handler_success_total` | Number of events completing the defined business processing step. |
| `fnf_handler_failed_total` | Number of events where handler processing failed. |
| `fnf_dead_letter_total` | Number of events routed to an error store/DLQ. |
| `fnf_retry_queue_depth` | Number of events awaiting replay. |
| `rsocket_connection_close_total` | Number of connection closures, broken down by normalized reason. |

If `fnf_send_completed_total` rises while `fnf_server_received_total` does not rise correspondingly, investigate transport, dispatch, or metric discrepancies. If server received increases while handler success drops and handler failed rises, the issue lies after the receive step. These metrics do not by themselves prove which individual event was lost; use logs/traces by event ID to investigate a specific case.

### 9.3. Tracing Across Client and Server

Propagate trace context or correlation ID in metadata using a consistent convention. The client creates a span for the send operation; the server creates a span for receiving and processing the event. Because FNF has no response, the sender-side span may finish before the server processing span completes or even before the server receives the event. Use context propagation to link the spans if libraries and instrumentation support it.

Never assume a completed client-side trace span means all server work is finished. To measure end-to-end processing latency, you need receiver-side spans and metrics recorded at the corresponding processing milestone.

## 10. Testing FNF Failure Modes

Testing FNF must verify the send path, the receive path, and uncertainty cases:

1. **Invalid payload:** verify client validation/serialization fails before sending.
2. **No connection yet:** invoke send before the session is ready; verify the error is recorded or the event is queued according to policy.
3. **Connection closes during send:** simulate socket reset; verify the client observes a send failure and does not mark the event as processed.
4. **Server receives but handler fails:** make the database/service throw an error; verify the server logs/records metrics or routes to DLQ.
5. **Route/codec error:** send a mismatched route or schema; verify dispatch failure is observed even when the handler does not run.
6. **Connection loss after server receives:** drop the connection after receive but before processing finishes; verify the client does not infer status and retries do not cause duplicates.
7. **Queue full:** simulate an overloaded server; verify buffer limits, alerts, and rejection/load-shedding behavior.
8. **Dead-letter store fails:** verify error-persistence failures are not swallowed silently.
9. **Duplicate event:** send the same event ID twice; verify deduplication allows only one business application.
10. **Shutdown:** stop client/server while events remain in the queue; verify draining or state persistence according to policy.

### 10.1. Testing Handlers with Reactor Test

```java
@Test
void persistsTelemetryEvent() {
    TelemetryEvent event = new TelemetryEvent(
        "evt-100", "device-42", Instant.parse("2026-01-01T00:00:00Z"),
        new BigDecimal("21.5")
    );

    StepVerifier.create(controller.ingest(event))
        .verifyComplete();

    verify(telemetryService).persist(event);
}
```

This test verifies that the handler invokes the service and completes the publisher. It does not prove that an RSocket frame traversed the transport or that the client can observe server results. Integration tests with a real RSocket client/server are needed to check routing, codecs, connections, and transport failures.

### 10.2. Testing Processing Errors and DLQ

```java
@Test
void sendsFailedEventToDeadLetterStore() {
    TelemetryEvent event = sampleEvent("evt-101");
    when(telemetryService.persist(event))
        .thenReturn(Mono.error(new DataAccessException("database unavailable") {}));
    when(deadLetterStore.save(eq(event), any()))
        .thenReturn(Mono.empty());

    StepVerifier.create(controller.ingest(event))
        .verifyComplete();

    verify(deadLetterStore).save(eq(event), any());
}
```

This test verifies the example's policy of routing errors to the DLQ. In production, add tests for when the DLQ also fails and verify that the `dead_letter_write_failed` metric increments.

## 11. Operational Checklist

Before deploying FNF, determine:

- Can the event be lost? If not, where is it durably stored before sending?
- Does the client need to know local send completion, server received, persisted, or processed?
- Where is `send()` composed/subscribed and how are publisher errors handled?
- Does a connection closing mid-send create an indeterminate delivery state?
- Are retries bounded with backoff, jitter, and a transient-error filter?
- Does the event carry a stable ID and does the server implement deduplication/idempotency?
- At which layer are decode, route, authorization, and handler errors observed?
- Is there a DLQ/error store and a replay/investigation procedure?
- Do metrics separate send attempt, send completion, server receive, and handler outcome?
- Does shutdown drain queues or persist unsent events?

## 12. Conclusion

Fire-and-forget lets you send messages without waiting for a business response. In return, the sender has no end-to-end confirmation that the server received, persisted, or processed the event. Local/serialization errors and send errors are observable on the client; transport failures create an uncertain delivery state; dispatch and business processing errors must be observed on the server.

Name logs and metrics accurately by milestone: `send_completed` is not `processed`. For events that tolerate loss, FNF is simple and effective. For critical events, you need stable event IDs, bounded retries, idempotency, outbox/DLQ, or acknowledgments via request-response or a dedicated channel. Designing the right confirmation boundaries helps realtime systems detect errors accurately without producing duplicates or silently losing data.
