# Suitable Use Cases: Telemetry Signals and Notifications Without a Response

In the `INTEGRATION_REALTIME_RSOCKET` module, RSocket provides asynchronous, bidirectional, and reactive communication over TCP or WebSocket. Alongside interactions that need a returned result, there are cases where an application only needs to send an event and continue its work. For example, a device sends periodic temperature readings or a service emits a notification that a user has started typing.

**Fire-and-Forget** fits such scenarios: the requester sends a payload and does not wait for an application response from the responder. This model reduces unnecessary message exchange, while placing clear requirements on acceptable data loss, error observability, and send-rate regulation.

## 1. How Does Fire-and-Forget Work?

Fire-and-Forget is one of RSocket's four interaction models. The requester sends a payload using a `REQUEST_FNF` frame (Frame Type `0x05`). The responder receives the payload and processes it; the interaction creates no response payload to send back to the requester.

```text
Requester                                  Responder
    |                                          |
    |-------- REQUEST_FNF(payload) ----------->|
    |                                          | process event
    |                                          |
    |          no response payload             |
    |                                          |
```

In Spring Boot, the client typically invokes `RSocketRequester` with `send()`:

```java
Mono<Void> sent = requester
    .route("telemetry.sample")
    .data(sample)
    .send();
```

`Mono<Void>` represents the client-side send completing according to the API. It is not a business confirmation that the server received, successfully processed, or durably stored the data. Fire-and-Forget has no response payload to report processing outcomes from the server back to the requester.

Because there is no business reply, this model fits when the sender does not need an immediate result and can tolerate losing some events in failure scenarios. If the sender needs to know whether the server accepted a command, wrote data, or finished a task, choose Request-Response or design a separate confirmation mechanism.

## 2. Sending Measurement Signals and Telemetry

Telemetry is data describing the state or activity of a system: sensor temperature, battery level, motor speed, request counts, processing duration, error counts, or observable events. Such data is often sent periodically or generated at high frequency.

Fire-and-Forget is well suited when telemetry is used to observe trends and a few missing samples do not corrupt critical decisions. Examples:

- IoT devices periodically sending temperature, humidity, or battery level.
- Applications sending performance metrics such as latency, throughput, and error counts.
- Services emitting diagnostic events for aggregation by a monitoring system.
- Clients sending the latest location or state in a realtime application, if the business allows dropping occasional updates.

### 2.1. Example of Sending a Measurement Sample with Spring Boot

Suppose a device sends temperature samples to a monitoring service. The client only needs to emit the sample and does not need the server to return a computed value:

```java
public record TelemetrySample(
    String deviceId,
    Instant capturedAt,
    double temperatureC
) {}

Mono<Void> publishSample(TelemetrySample sample) {
    return requester
        .route("telemetry.sample")
        .data(sample)
        .send();
}
```

On the server side, map the route and record the data:

```java
@MessageMapping("telemetry.sample")
public Mono<Void> receiveSample(TelemetrySample sample) {
    return telemetryService.record(sample)
        .doOnError(error -> log.error(
            "Cannot record telemetry for device {}",
            sample.deviceId(),
            error
        ));
}
```

The server method returns `Mono<Void>` because no business result is sent back to the client. Write failures must be observed and handled on the server side. `doOnError` in the example above logs the error; in a production application, you can add bounded retries, save failures to a separate store, or route unprocessable events to a dead-letter queue depending on requirements.

The route `telemetry.sample` is routing metadata. The payload contains the measurement data. If the application has multiple telemetry types, you can use separate routes or an event schema with `type` and `schemaVersion` fields; both sides must agree on the data contract.

### 2.2. Sending in Batches to Reduce Overhead

For devices emitting data continuously, sending each sample individually can generate many small frames and interactions. If the business allows batch processing, the client can collect a number of samples or buffer over a time window and send a single payload:

```java
public record TelemetryBatch(List<TelemetrySample> samples) {}

Flux<TelemetrySample> samples = telemetrySource.samples();

Mono<Void> publishBatches = samples
    .bufferTimeout(100, Duration.ofMillis(500))
    .filter(batch -> !batch.isEmpty())
    .flatMap(batch -> requester
        .route("telemetry.batch")
        .data(new TelemetryBatch(batch))
        .send(), 4)
    .then();
```

In this example, each batch holds up to 100 samples or is emitted after 500 ms. `flatMap(..., 4)` limits concurrent sends to 4. If batch ordering must be preserved, use `concatMap` to send sequentially. Batch size and concurrency should be chosen based on payload limits, bandwidth, and server processing capacity.

Batching reduces overhead but increases latency for the first sample in a batch. For alerts that must be delivered immediately, do not wait for a batch to fill; use a dedicated alert route or send immediately upon occurrence.

## 3. Emitting Notifications Without a Response

A service can emit a notification when an event occurs without needing the requester to receive an immediate processing result. Examples:

- Emitting a typing indicator event in a chat room.
- Notifying that a device just came online or went offline so other components update ephemeral state.
- Emitting a signal to refresh data or update a dashboard.
- Sending an event into a notification pipeline when the sender does not need to know the delivery status to the end recipient.

Events like typing or presence are typically valid for a short period. If a signal is lost, the next signal or a state expiration mechanism can correct the UI. Fire-and-Forget fits because the requester does not need to wait for the server to return a result for every signal.

Example of a client emitting a notification event:

```java
public record NotificationEvent(
    String eventId,
    String recipientId,
    String template,
    Instant occurredAt
) {}

Mono<Void> publishNotification(NotificationEvent event) {
    return requester
        .route("notifications.publish")
        .data(event)
        .send();
}
```

The server receives the event and passes it to the notification service:

```java
@MessageMapping("notifications.publish")
public Mono<Void> publish(NotificationEvent event) {
    return notificationService.accept(event);
}
```

The name `accept` in the example only reflects the server taking internal processing responsibility under the application's contract. Fire-and-Forget does not guarantee that `notificationService` persisted the event or that the notification was delivered to the recipient's device.

### 3.1. Distinguishing Event Emission from Notification Delivery Confirmation

A notification system has multiple stages: receiving the request, constructing the notification, enqueueing it, sending it to a push provider, delivering it to the device, and the user seeing it. Fire-and-Forget only signifies that the requester sent a payload without requesting a response in that RSocket interaction.

If the business only needs to emit a signal for another component to process independently, Fire-and-Forget may suffice. If you need to know whether the notification was saved, accepted by the provider, or reached the device, you need a queryable state, Request-Response, or a receipt sent over a separate interaction. Never interpret `send()` completion as confirmation that the recipient viewed the notification.

## 4. When to Use Fire-and-Forget vs. Another Model?

Fire-and-Forget should be chosen based on response requirements and data reliability needs:

| Need | Is Fire-and-Forget suitable? | Reason |
|---|---|---|
| Sending periodic metrics or telemetry samples where losing a few is acceptable | Yes | The sender does not need a processing result per sample. |
| Emitting typing indicators or ephemeral state | Yes | Events are short-lived and can be refreshed. |
| Sending dashboard refresh signals | Yes | The client only needs to emit a signal; updated state can be loaded via another stream. |
| Creating a payment transaction and needing the result | No | Requires a business response and explicit error handling. |
| Sending critical device control commands requiring execution confirmation | No | Requires confirmation from the device or state querying. |
| Sending notifications requiring proof of durable storage | Should not use FNF alone | Requires durable storage/queue and a query or receipt mechanism. |

If a single result is needed, use Request-Response. If multiple updates are needed after a subscription request, use Request-Stream. If both sides send data continuously, use Request-Channel. Fire-and-Forget is for a one-way payload where the requester needs no response payload.

## 5. Reliability: Data Loss, Retries, and Deduplication

Fire-and-Forget does not provide business confirmation. When the connection drops right around send time, the client may not know whether the server received the payload. There are two possibilities: the payload never reached the server, or the server received and processed it while the client has no way to confirm that.

Therefore, do not automatically retry state-changing events indefinitely. Retrying can cause an event to be processed multiple times. When retries are necessary, design:

- **Event ID:** each event carries a unique identifier so the server recognizes duplicate sends.
- **Idempotent handler:** processing the same event ID multiple times produces a business outcome equivalent to processing it once.
- **Bounded retries:** include backoff, a retry limit, and a drop or error-routing policy.
- **Durable outbox or message broker:** persist the event before sending if data loss on client or network failure is unacceptable.
- **Queryable status:** if the sender needs to know the final outcome, store status by event ID and expose a separate API or stream.

For telemetry, you can tolerate sample loss, use sampling, send batches, or maintain a short-term buffer. For critical commands and mandatory notifications, an explicit persistence and confirmation mechanism is required. No retry option turns Fire-and-Forget into an exactly-once guarantee on its own.

## 6. Load Regulation and Error Handling

Fire-and-Forget has no response stream and no response-count demand for the producer to use as a throttling signal. The transport still has its own buffers and flow control, but they do not replace application-layer rate limits and queue policies. Therefore, the producer must control the rate of event generation and sending. If a device emits faster than the receiver's ingestion capacity, the application can accumulate payloads in memory, increasing latency or exhausting resources.

Common measures include:

- Batching by count or time window when data permits.
- Limiting concurrent sends; never call `subscribe()` uncontrollably for every event.
- Using a bounded queue with a clear full-queue policy: drop oldest, drop newest, reduce frequency, or write to a durable buffer.
- Applying rate limiting, sampling, or aggregation for high-frequency telemetry.
- Monitoring generated events, client send completions, server-processed events, errors, and queue depth.

`Mono<Void>` from `send()` is still a reactive publisher on the client side. Compose it into the reactive chain to manage lifecycle and send errors; avoid calling `.subscribe()` manually deep inside a service, as it detaches work from the caller's control flow. Even so, publisher completion still does not confirm that the server processed the payload.

Server-side errors also require a dedicated observability path because the requester does not receive a business error response from Fire-and-Forget. The server should log with a correlation/event ID, count errors, apply bounded retries where appropriate, or route failed events to a dead-letter queue. Never swallow exceptions silently.

## 7. Routing, Metadata, and Security

In Spring RSocket, `.route("telemetry.sample")` or `.route("notifications.publish")` creates routing metadata for the server to select the corresponding handler. Metadata can also carry fields defined by the application contract, though secrets or tokens should not be placed in metadata without proper protection.

A Fire-and-Forget endpoint still requires access control:

- Authenticate the peer via connection security mechanisms or protected metadata.
- Authorize by route and event type; a client permitted to send telemetry should not necessarily be allowed to emit all notification types.
- Validate schema, payload size, timestamp, and device identifier before recording.
- Rate-limit per client/device to prevent a single producer from monopolizing resources.
- Do not trust `deviceId`, `recipientId`, or tenant ID simply because they appear in the payload; verify them against the authenticated identity.

For notifications, verify permission to publish to the recipient. For telemetry, verify that the device belongs to a tenant or group allowed to send data.

## 8. Testing Real-World Scenarios

Tests should cover both normal sending paths and scenarios where the requester cannot observe processing results:

1. Client sends a `TelemetrySample`; the server matches the route, decodes the payload, and invokes the persistence service.
2. Client sends a `NotificationEvent`; the handler forwards the event to the notification service without producing a response payload.
3. Server encounters an error during processing; verify logs/metrics or dead-lettering capture the error even though the client receives no business response.
4. Disconnect before and during sending; verify the application does not assume `send()` completion means data was saved.
5. Retry with the same event ID; verify the idempotent handler does not produce duplicate side effects.
6. Continuous high-rate sending; verify batch size, concurrency, rate limits, and queues are all bounded.
7. Send a payload with an invalid schema, invalid route, or excessive size; verify the server rejects and records it appropriately.
8. Client lacks permission to publish to the route; verify authentication/authorization prevents the event from reaching business processing.

Test over both TCP and WebSocket if the product supports both transports, as connection failures and intermediary network characteristics can differ. Integration tests should confirm the server processed the event by inspecting the data store or server-side metrics, not by relying solely on the client's `Mono<Void>` status.

## 9. Conclusion

Fire-and-Forget is suitable for sending best-effort telemetry, metrics, and notifications when the requester does not need a business reply. Use `REQUEST_FNF` to emit a single payload, route via metadata, and handle it on the server with the corresponding handler. Because there is no response payload, the application must design its own error observability, load limits, deduplication, and durable storage when business requirements demand them. When result confirmation or delivery guarantees are required, choose an interaction model and confirmation mechanism aligned with the criticality of the data.
