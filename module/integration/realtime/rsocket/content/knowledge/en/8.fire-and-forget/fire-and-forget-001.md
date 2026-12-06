# Fire-and-Forget Model and REQUEST_FNF Sequence

RSocket supports `fire-and-forget` for cases where a peer sends an application message to the other peer and does not need to receive a response payload. The request is opened with a `REQUEST_FNF` frame. The sender transmits one payload, the responder receives the payload and ends the interaction; the protocol does not create a response stream to return a business result.

This model is suitable for events that are not critical enough to require synchronous confirmation, such as secondary telemetry, event logs, or notifications that can be processed asynchronously. Because there is no response, the sender cannot be sure that the receiving side has saved or successfully processed the business logic. You must understand that limitation clearly before using fire-and-forget for critical commands or data.

## Learning Objectives

After this lesson, learners can:

- Explain the purpose and lifecycle of the `fire-and-forget` interaction model.
- Identify the `REQUEST_FNF` frame, its stream ID, and its payload.
- Describe the one-way sending sequence and the reason there is no response payload.
- Distinguish between completing a send operation and the receiving side successfully processing the business logic.
- Choose suitable use cases, manage sending load, and design idempotency when retries are needed.
- Implement fire-and-forget using RSocket Java and Spring Boot.
- Test, monitor, and diagnose one-way interactions.

## 1. What Problem Does Fire-and-Forget Solve?

In a realtime system, not every message needs a return result. For example, a sensor service emits a `temperature_sampled` event whenever there is a new reading. An analytics service can receive the event to update statistics; the sender does not need to wait for a response for every sample.

If request-response were used, the server would have to create a response, and the client would have to hold waiting state, correlate the response with the request, and process the result. With fire-and-forget, both sides skip this response part. That reduces network traffic and processing overhead on both sides when the business logic does not require a reply.

A fire-and-forget interaction has the following characteristics:

- One peer initiates the request with a single payload.
- The peer receiving the request processes the payload according to application logic.
- The sender does not request a response payload.
- The interaction ends after the request is sent on the requester side and received on the responder side according to the protocol lifecycle.
- There is no `REQUEST_N` to grant response demand because the responder does not emit a sequence of payloads on this stream.

Fire-and-forget does not mean data is processed immediately or guaranteed to be stored durably. It describes the interaction shape at the protocol layer: one-way sending without waiting for a response.

## 2. The REQUEST_FNF Frame

`REQUEST_FNF` is the opening frame for a fire-and-forget interaction. In the RSocket protocol, its frame type is `0x05`.

| Field | Meaning |
|---|---|
| Stream ID | Positive number identifying the interaction; stream ID 0 is reserved for connection-level frames |
| Frame Type | `REQUEST_FNF` (`0x05`) |
| `M` (Metadata) | Indicates whether the request contains metadata |
| `F` (Follows) | Indicates whether the request has subsequent fragments |
| Metadata and Request Data | Contents of the initial payload, consisting of optional metadata and application data |

Simplified layout:

```text
+--------------------------------------------------+
| Stream ID > 0                                     |
+--------------------------------------------------+
| Frame Type = REQUEST_FNF | M | F | Flags          |
+--------------------------------------------------+
| Metadata Length (if M = 1)                       |
+--------------------------------------------------+
| Metadata bytes (if present)                      |
+--------------------------------------------------+
| Request Data                                     |
+--------------------------------------------------+
```

The Stream ID is allocated by the requester when opening the interaction. On a connection, the client typically initiates streams with odd IDs and the server initiates streams with even IDs; ID 0 is not used for request streams. Therefore, `REQUEST_FNF` is a stream-level request even though there is no response stream.

One logical request carries only one payload. If a large payload must be fragmented, the first frame is still `REQUEST_FNF` with the `F` flag; subsequent fragments are sent using `PAYLOAD` frames up to the final fragment. Fragmentation does not turn fire-and-forget into a sequence of independent application messages.

## 3. The REQUEST_FNF Sequence

Once the transport and RSocket session are ready, the requester sends `REQUEST_FNF` with a positive stream ID and a payload. The responder receives the request, passes the payload to the application handler, and terminates the stream on its side. The requester also terminates the stream on the sending side after the request is sent.

```mermaid
sequenceDiagram
    participant C as Client / Requester
    participant S as Server / Responder
    C->>S: REQUEST_FNF (stream ID 1, payload)
    Note over C: Stream terminates at requester after sending
    Note over S: Receives payload and terminates stream at responder
    Note over C,S: No response payload or separate COMPLETE frame
```

From the protocol perspective, the interaction sequence consists of only a single `REQUEST_FNF` request frame. When the responder receives the frame, the stream ends at the responder; when the requester sends the frame, the stream ends at the requester. There is no response `PAYLOAD`, separate `COMPLETE`, or `REQUEST_N` for this interaction.

If you need the server to confirm that an event was saved, use request-response or a separate confirmation channel. Never infer an ACK simply because the connection remains open.

## 4. No Response Means No Business Confirmation

This is the most important point to remember when designing fire-and-forget. The sending API may report that the send operation completed locally, but it does not prove that the server-side handler completed the business logic.

Distinguish three states:

| State | Can it be concluded from fire-and-forget? |
|---|---|
| Local application called the API and the runtime completed the send operation | Yes, according to the semantics of the API/implementation |
| Peer received and dispatched the request | The sender has no business response to confirm |
| Server committed data or completed the side effect | Cannot be confirmed through the FNF interaction itself |

The RSocket specification describes fire-and-forget as best effort. A request might not be processed, for instance if `SETUP` is rejected, the request is malformed, or the connection encounters an error. Because there is no response, the sender also cannot be certain how far the request was processed if the connection drops around the time of sending.

Do not promise exactly-once or at-least-once solely because you use RSocket. If the application retries when it does not observe the desired state, a situation may occur where the server already processed the first attempt, the client does not know, and it sends it again. For operations that may be retried, attach a unique event ID and design an idempotent consumer or deduplicate on the receiving side.

## 5. When to Use and When Not to Use?

| Scenario | Suitability | Reason |
|---|---|---|
| Sending secondary telemetry or observability metrics that can tolerate loss | Suitable | No response needed for each sample |
| Sending non-critical event logs | Suitable | Best effort is acceptable |
| UI notifications that do not require processing confirmation | May be suitable | The sender does not need a business result |
| Payment commands, money transfers, or critical state changes | Not suitable on its own | Requires explicit result confirmation and error handling |
| Order creation that needs to know the server received it | Not suitable on its own | Should use request-response or a workflow with durable ACK |
| Continuous streaming of multiple items in one interaction | Not suitable | Consider request-stream or request-channel depending on data direction |

A quick rule of thumb:

- Need a single result from the server: `request-response`.
- Need to send one message and accept no confirmation: `fire-and-forget`.
- Need to send one request and receive multiple results: `request-stream`.
- Need both sides to exchange sequences of payloads: `request-channel`.

## 6. How Does Fire-and-Forget Differ from METADATA_PUSH?

Both `REQUEST_FNF` and `METADATA_PUSH` have no response payload, but their scope and contents differ:

| Criterion | `REQUEST_FNF` | `METADATA_PUSH` |
|---|---|---|
| Stream ID | Positive number | Equal to 0 |
| Frame type | `0x05` | `0x0C` |
| Contents | A request payload, which may include data and metadata | Metadata only, no data payload |
| Scope | A single application interaction | Connection-level |
| Purpose | Sending a one-way event/command | Announcing shared metadata for the connection |

For example, `REQUEST_FNF` can send a `device.overheated` event with data containing the device ID and temperature. `METADATA_PUSH` can update connection metadata context such as the default locale. Do not use metadata push to replace a business event that carries data.

## 7. Backpressure, Send Load, and LEASE

RSocket uses `REQUEST_N` to regulate the number of payloads a responder is allowed to emit on streams that carry response data, such as request-stream and request-channel. Fire-and-forget has no response payload, so there is no request-N mechanism on this stream.

That means a sender can generate many FNF requests in rapid succession. If the producer emits faster than the server's processing capacity, queues or resources on the receiving side can grow. TCP flow control regulates bytes on the transport, but it is not a business-level limit on the number of pending events.

Some ways to control load:

- Use a bounded queue and define a policy when the queue is full: reject, drop samples, write locally, or switch to batching.
- Limit concurrency when emitting multiple requests from a `Flux`.
- Group aggregatable events into batches to reduce the number of requests.
- Limit payload size and sending frequency.
- Monitor queue depth, processing time, error rate, and dropped event count on the server side.

If the connection uses LEASE, the number of FNF requests also counts toward the number of requests the requester is permitted to send during the LEASE period. LEASE limits the number of requests, not the number of response payloads. When the quota is exhausted, the requester must wait for a new LEASE before sending the next request.

## 8. Implementation with RSocket Java

In the core RSocket Java API, `RSocket.fireAndForget(Payload)` returns `Mono<Void>`. This Mono represents the request-sending process on the requester side; it does not carry the responder's business processing result.

```java
import io.rsocket.RSocket;
import io.rsocket.Payload;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Mono;

public Mono<Void> publishDeviceEvent(RSocket requester, DeviceEvent event) {
    // This example sends data without metadata.
    Payload payload = DefaultPayload.create(event.toJson());

    return requester.fireAndForget(payload);
}
```

The example above sends data without metadata. If the application needs a route or custom metadata in the low-level RSocket API, encode them according to the declared metadata MIME type (usually composite metadata when a route is needed); the string `application/json` is a MIME type, not metadata content. You can use a codec or `Payload` builder appropriate for the library version in use.

## 9. Implementation with Spring Boot

On the client side, `RSocketRequester` provides `send()` to perform fire-and-forget:

```java
public Mono<Void> publish(DeviceEvent event) {
    return requester
            .route("devices.events")
            .data(event)
            .send();
}
```

The route is used by the server to select the handler; `.data(event)` provides the request payload data. `send()` returns `Mono<Void>` because the client does not receive a response payload.

On the server side, the handler can process the event and return `Mono<Void>`:

```java
@Controller
public class DeviceEventController {

    private final DeviceEventService eventService;

    public DeviceEventController(DeviceEventService eventService) {
        this.eventService = eventService;
    }

    @MessageMapping("devices.events")
    public Mono<Void> receive(@Payload DeviceEvent event) {
        return eventService.accept(event);
    }
}
```

`eventService.accept(...)` can enqueue or store the event according to the application's policy. Completion of the server-side `Mono<Void>` is an internal signal to the runtime/handler; it does not become a business response for the FNF client.

### Limiting Concurrency When Sending an Event Stream

If the producer generates many events, you can use `flatMap` with a concurrency limit so as not to initiate too many send operations at once:

```java
public Mono<Void> publishAll(Flux<DeviceEvent> events) {
    return events
            .flatMap(this::publish, 32)
            .then();
}
```

The number `32` is only an example. The actual value must be based on server capacity, payload size, queue limits, and load measurements. If event ordering must be preserved, use `concatMap` or a per-device/key partitioning strategy instead of concurrent `flatMap`.

## 10. Error Handling and Reliability

Because there is no response payload, the sender has no channel to receive business confirmation or processing results for each request. The design should divide responsibilities clearly:

- **Sender side**: detect errors when creating or sending the request, apply appropriate timeouts/retries, and log the event ID to support reconciliation.
- **Responder side**: validate the payload, handle business errors, record logs/metrics, and route failed events to a dead-letter queue if needed.
- **Business layer**: define which events are allowed to be lost and which events must have an ACK or durable storage.

If an event is important, use request-response to receive an explicit result, or build a workflow with event IDs, a durable queue, and application-layer acknowledgements. If you still send FNF and retry on doubt, the consumer must be idempotent to minimize duplicate side effects.

Do not automatically retry every error. For example, serialization errors or invalid payloads will not disappear when resending the same content. Transient transport errors may allow retries, but because there is no ACK, you must accept the possibility that the event was already processed before the connection dropped.

## 11. Security and Observability

Fire-and-forget is still an application request and must comply with the system's authentication, authorization, TLS, and resource limit policies.

- Authenticate the requester before allowing it to send events.
- Check permissions on the route and event data; do not trust a tenant ID just because the client sent it in the payload.
- Limit payload size and rate to prevent event floods.
- Do not write tokens or sensitive data to logs in plaintext.
- Attach event ID, source, timestamp, and schema version to support tracing and deduplication.
- Measure received requests, successfully processed events, rejected events, processing time, and queue depth on the responder side.

Because the client receives no business response, the count of completed `Mono<Void>` instances on the client does not replace successful processing metrics on the server. To know whether events were processed, observe or confirm on the receiving side.

## 12. Testing Fire-and-Forget

An integration test should verify both protocol semantics and business behavior:

1. **Frame verification**: the request opens with `REQUEST_FNF` (`0x05`) and a positive stream ID.
2. **Payload verification**: data and metadata are serialized according to the agreed MIME types.
3. **One-way verification**: the responder receives exactly one event and emits no response payload.
4. **Stream termination verification**: the requester terminates after sending, and the responder terminates upon receiving the request.
5. **Load verification**: emit a burst of events and verify that queue/concurrency limits work.
6. **LEASE verification**: if LEASE is enabled, the requester does not exceed the granted request count.
7. **Error verification**: malformed payload, invalid route, handler failure, and closed connection.
8. **Retry verification**: simulate connection loss around send time and verify deduplication/idempotency.

| Symptom | Where to check |
|---|---|
| Client Mono completes but event is not seen in DB | Server handler, queue, transaction, and processing metrics; client completion is not a business ACK |
| Event appears twice | Retries, duplicate emission by producer, or missing deduplication |
| Server overloaded during bursts | Queue depth, concurrency, rate limit, and batching |
| Route does not reach handler | Routing metadata and `@MessageMapping` |
| Request rejected when LEASE is enabled | Quota and TTL in the LEASE frame |
| Event lost when connection closes | Best-effort semantics, send timing, and persistence/retry policy |

## Conclusion

Fire-and-forget uses `REQUEST_FNF` (`0x05`) to send a single application payload on a stream with a positive ID without waiting for a response payload. It is a lightweight model for events that do not require confirmation, but it carries best-effort semantics: the sender cannot conclude that the receiving side's business logic completed merely because the send operation finished. Choose FNF for data that can tolerate loss, control the sending rate, observe on the responder side, and use request-response or durable acknowledgements for critical operations.

## References

- [RSocket Protocol – REQUEST_FNF and Stream Lifetimes](https://rsocket.io/about/protocol/)
- [RSocket Motivations – Fire-and-forget](https://rsocket.io/about/motivations/)
