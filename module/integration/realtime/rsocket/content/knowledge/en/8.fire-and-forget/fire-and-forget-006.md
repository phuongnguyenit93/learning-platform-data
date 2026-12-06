# Controlling Send Rate When the Model Has No Response Stream

Fire-and-forget (FNF) is RSocket's one-way interaction model: the requester sends a request and does not wait for a business response payload. This model suits events or notifications where the sender does not need an immediate processing outcome, such as telemetry, state signals, or a command needing no direct reply. However, because there is no response stream for the receiver to throttle the sender, the application must proactively control emission rates and ingestion capacity.

In the `INTEGRATION_REALTIME_RSOCKET` module, Java clients and servers typically use Spring Boot, Reactor, and RSocket over TCP or WebSocket. This lesson focuses on how to control FNF message counts and send rates, how to bound queues and concurrency, how the server protects resources under overload, and how to handle reliability when the sender receives no business confirmation.

## 1. How Does Fire-and-Forget Work?

RSocket defines the `REQUEST_FNF` frame to initiate a fire-and-forget interaction. The requester sends a payload containing data and optional metadata; the responder receives the request and processes it via its handler. Under this model, the responder does not send a business response payload like request-response or request-stream.

```mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_FNF (data + metadata)
    Note over S: Ingest and process task
    Note over C,S: No business response payload
```

In Spring, `RSocketRequester` provides `.send()` to perform an FNF interaction:

```java
Mono<Void> sent = requester
    .route("telemetry.ingest")
    .data(new TelemetryEvent("sensor-17", 27.5))
    .send();
```

`Mono<Void>` represents client-side send completion according to the API. When the publisher completes, the client knows the local send operation finished; it does not prove the server handler finished processing, data was durably stored, or business logic committed.

This is the crucial distinction among three concepts:

- **Client-side send succeeded:** the client library finished the send operation per the API contract.
- **Received by peer:** the frame arrived and was processed at the receiving protocol layer.
- **Business logic completed:** the server validated, processed, and stored the outcome per business requirements.

FNF provides no response payload to confirm final status. Therefore, never use `Mono<Void>` completion as proof that server-side business logic succeeded.

## 2. Why Does FNF Need Proactive Rate Control?

With request-response, the requester receives one result per request. With request-stream, the requester receives a data stream and can regulate element demand. With FNF, there is no response stream for the receiver to signal per-payload demand back to the requester.

If a client emits 5,000 events per second while the server can only process 1,000 events per second, the excess can build up in socket buffers, processing queues, or application memory. Over time, the system may suffer rising latency, growing memory usage, connection rejections, or data loss depending on queue policy.

Factors that should be measured include:

- Messages per second.
- Bytes per second, plus average and maximum payload sizes.
- Pending send operations awaiting completion on the client.
- Queue depth and age of the oldest message.
- Ingestion, processing, and durable persistence rates on the server.
- Counts of dropped, coalesced, rejected, or expired events.

Tracking only requests per second may be insufficient. A message of a few hundred bytes and a message of several megabytes have vastly different costs. Systems with heterogeneous payloads should consider bounding both message count and total byte throughput.

## 3. Distinguishing Backpressure from Rate Limiting

Backpressure and rate limiting are related but not identical.

| Mechanism | Goal | How it works |
| --- | --- | --- |
| Backpressure | Coordinate emission and consumption rates within a reactive pipeline. | The subscriber requests element counts via `request(n)`; the publisher emits according to demand. |
| Rate limiting | Cap throughput within a time interval. | Permits at most N operations per second or within a time window. |
| Concurrency limiting | Cap the number of simultaneously active operations. | Allows at most K concurrent send or processing operations. |
| Queue bound | Cap the number of pending items. | Rejects, drops, coalesces, or slows down the source when the queue is full. |

In a Reactor pipeline, `request(n)` and operators such as `limitRate` regulate demand between publishers and subscribers. They do not themselves enforce a time-based limit like 100 messages per second. `flatMap` with a concurrency cap limits active inner publishers, yet likewise does not guarantee a messages-per-second quota.

With FNF, backpressure in the sending pipeline can control how fast elements are pulled from the source. However, that is throttling between components inside the client. It is not a feedback signal from the server indicating whether the server still has capacity to ingest.

## 4. Throttling Rate on the Sending Side

The client should control rate before creating and sending too many FNF interactions. Common strategies include:

### Time-Interval Pacing

If the system needs to send at most roughly 20 events per second, you can space out event emissions by roughly 50 ms. Combining `delayElements` with `concatMap` sends sequentially and maintains spacing between emissions:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<Void> sendEvents(Flux<TelemetryEvent> events) {
    return events
        .delayElements(Duration.ofMillis(50))
        .concatMap(event -> requester
            .route("telemetry.ingest")
            .data(event)
            .send(), 1)
        .then();
}
```

This example spaces events on the client side and subscribes to only one send operation in the pipeline at a time. Actual throughput can be lower than 20 events per second if send operations take time. The 50 ms interval is a target pacing delay, not an exact guarantee on network timing or server processing speed.

### Limiting Concurrent Send Operations

If you want parallel sending while still capping active sends, use `flatMap` with an explicit concurrency limit:

```java
Mono<Void> sendEvents(Flux<TelemetryEvent> events) {
    return events
        .flatMap(this::sendOne, 8)
        .then();
}

Mono<Void> sendOne(TelemetryEvent event) {
    return requester
        .route("telemetry.ingest")
        .data(event)
        .send();
}
```

The number `8` limits how many send publishers are concurrently subscribed in this pipeline. It is not a limit of eight concurrent business executions on the server. Because `send()` does not wait for business confirmation, the publisher can complete as soon as the local send finishes; thus, this concurrency only bounds the send stage represented by the API.

### Quota-Based Rate Limiters

When stricter quota enforcement is needed, use token bucket or sliding window algorithms inside a rate limiter component.

- **Token bucket:** tokens replenish at a configured rate. Each send consumes one token; bucket capacity permits short bursts.
- **Leaky bucket:** messages enter a queue and drain at a steady cadence, smoothing bursts.
- **Sliding window:** caps messages within a rolling time window, such as at most 600 events per 60 seconds.

Rate limiters should apply at the scope being protected, such as per device, per tenant, or per connection. If multiple client instances send to one server, local limits per client do not ensure total system load stays under quota. When a global quota is required, coordinate at the server or via a shared rate-limiting service.

## 5. Bounding Queues and Choosing a Full-Queue Policy

If an event source emits faster than the send rate, the client may buffer events in a queue. Queues must have explicit bounds; unbounded queues merely postpone out-of-memory failures.

When a queue fills, the application must choose a policy aligned with data semantics:

| Policy | Behavior | Suitable when |
| --- | --- | --- |
| Reject | Refuse new events and signal an error to the data producer. | Events are important and upstream can handle errors. |
| Drop newest | Discard newly arriving events when the queue is full. | Older pending data is more valuable than newer data. |
| Drop oldest | Discard the oldest event to retain the most recent data. | Dashboards only need the latest state. |
| Latest/coalesce | Merge multiple updates into the latest value per key. | Consecutive events supersede earlier state. |
| Persist | Write to durable storage for later sending. | Events must not be lost and latency is acceptable. |

For instance, a sensor's current temperature can be coalesced by `deviceId`: if the queue already holds an unsent update for that device, the newer update replaces the older value. Conversely, payment events or control commands should not be dropped or coalesced if every event carries independent meaning.

If using Reactor's `onBackpressureBuffer(maxSize)`, pick a finite size and explicitly decide overflow behavior. Failing by default on overflow is often safer than silently dropping data; if choosing drop or latest, record metrics and verify business rules allow it.

## 6. Protecting the Receiving Side with Admission Control

Client pacing helps reduce load, yet cannot serve as the sole defense. The server must protect its own resources because clients can be misconfigured, send bursts, or ignore quotas.

Receiver-side measures include:

- Bounding active connections and active streams.
- Limiting accepted FNF requests per second per principal, tenant, or route.
- Limiting data and metadata sizes per payload.
- Using bounded queues for asynchronous processing work.
- Capping concurrency of CPU, I/O, and database operations.
- Applying timeouts, circuit breakers, and bulkheads for downstream dependencies.
- Recording metrics for received, processed, failed, dropped, or expired events.

Because FNF has no business response payload, the server cannot use a normal per-event response to tell the client to slow down or report that an event was dropped. If the application needs acceptance status feedback, use request-response, request-stream, or a separate acknowledgment channel.

A Spring handler can return `Mono<Void>` to represent asynchronous work without producing response data:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
class TelemetryController {
    private final TelemetryService telemetryService;

    TelemetryController(TelemetryService telemetryService) {
        this.telemetryService = telemetryService;
    }

    @MessageMapping("telemetry.ingest")
    Mono<Void> ingest(TelemetryEvent event) {
        return telemetryService.accept(event);
    }
}
```

The server-side service still needs admission control and work bounds. Never dump all payloads into an unbounded queue and return immediately, as that only moves overload into server memory.

## 7. Choosing FNF vs. a Confirmed Model?

FNF fits when the sender does not need to know the processing outcome of individual messages. If the business needs to know whether the server received or committed an event, choose an explicit confirmation mechanism.

| Need | Model to consider | Reason |
| --- | --- | --- |
| Sending state signals where individual samples are non-critical | Fire-and-forget | No response needed per event; samples can be coalesced or dropped per policy. |
| Sending a command and needing acceptance status | Request-response | Server returns acceptance or rejection outcome. |
| Sending multiple items and needing streaming feedback | Request-channel | Both sides exchange data bidirectionally and can send application-layer acknowledgments. |
| Emitting continuous server events to a client | Request-stream | Client receives a data stream and regulates response demand. |
| Events requiring durable delivery | Durable broker/outbox or protocol with acknowledgments | Provides storage, retries, and confirmation under explicit policies. |

Do not use FNF for a business operation where the sender must know the final outcome—such as debiting funds, placing orders, or changing critical configuration—unless a well-designed independent confirmation mechanism exists.

## 8. Reliability, Retries, and Duplicate Handling

TCP preserves byte order within an active connection, yet provides no durable persistence guarantee for an FNF message. If the connection drops right while sending, the client may not know whether the server received it. If the client resends, the server may process twice; if the client does not resend, the event may be lost.

Consequently, FNF retries can introduce uncertainty. Applications should classify data:

- Loss-tolerant data: can be skipped on error or retried only within a short window.
- Coalescable data: keep the latest state per key and resend when the connection recovers.
- Loss-intolerant data: write to an outbox or durable queue before sending; mark complete only after receiving business acknowledgment from the receiver or broker.

If duplicates can occur, the server should process idempotently. An event can carry a unique `eventId` and an `aggregateId` defining business scope:

```java
public record TelemetryEvent(
    String eventId,
    String deviceId,
    long sequence,
    double temperature
) {}
```

The server can record processed `eventId` values or check per-device sequence numbers to detect duplicates and late arrivals. Deduplication must execute inside the same transaction or durable storage operation; checking only in memory on a single instance is insufficient across multiple servers.

FNF does not provide exactly-once processing. Achieving near-exactly-once behavior at the business layer still requires event identifiers, durable storage, acknowledgments, idempotency, and retry rules.

## 9. Example of a Paced Telemetry Sending Pipeline

Suppose a device generates telemetry continuously. The client wants to emit at most roughly 10 events per second and preserve send order. You can set 100 ms pacing between events and serialize send operations:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<Void> publishTelemetry(Flux<TelemetryEvent> source) {
    return source
        .onBackpressureBuffer(200)
        .delayElements(Duration.ofMillis(100))
        .concatMap(event -> requester
            .route("telemetry.ingest")
            .data(event)
            .send(), 1)
        .then();
}
```

In this example, the buffer has a 200-element limit. When the buffer overflows under this overload's default policy, the pipeline signals an error instead of growing memory indefinitely. `delayElements` spaces out emissions and `concatMap` preserves send subscription order. Handle buffer-overflow errors in the calling layer to record metrics, pause the source, or spill data to durable storage.

This is a simple pacing example for a single source and single client. Systems with complex quotas should use rate limiters per tenant/route, factor in payload bytes, and coordinate with server-side admission control. Client pacing does not replace receiver-side resource limits.

## 10. Observing and Operating an FNF Stream

Because there is no per-request business response, the system needs appropriate metrics and logs so operators know how the stream is behaving.

Metrics to track:

- `fnf.sent`: events sent by the client per route or tenant.
- `fnf.send.error`: client-side send errors or observed protocol errors.
- `fnf.received`: FNF requests accepted by the server.
- `fnf.processed`: events successfully processed by server business logic.
- `fnf.rejected`: events rejected by admission control or refused queueing.
- `fnf.dropped`: events dropped or coalesced per policy.
- `fnf.queue.depth` and `fnf.queue.age`: queue depth and age of queued items.
- `fnf.processing.duration`: server-side processing duration.

Use an event ID or correlation ID to correlate logs across services. Do not log tokens, sensitive payloads, or unnecessary personal data. When retrying, distinguish delivery attempts from the event ID to recognize an event sent multiple times.

A good operational dashboard should expose gaps between sent, received, processed, rejected, and dropped events. If received volume rises while processed volume falls behind, queue depth and queue age warn that the server is overloading before memory or latency crosses dangerous thresholds.

## 11. Testing Send Rates and Overload

FNF testing must cover normal rates, bursts, and slow-server scenarios. Tests should verify:

- Client-side pacing keeps the send rate within the target limit under steady conditions.
- Concurrency bounds active send publishers as configured.
- Buffers do not exceed maximum capacity; overflow behavior matches policy.
- Server enforces quotas per route, tenant, or principal.
- Server does not build unbounded queues when downstream slows down.
- Dropped or coalesced events are counted and traceable.
- When connections drop, the client handles indeterminate events per the chosen retry policy.
- Event IDs enable the server to prevent duplicate processing on resends.
- If the business requires confirmation, the system uses an acknowledgment mechanism rather than relying on client-side `Mono<Void>` completion.

Do not measure only `.send()` call counts. Measure send timestamps, byte counts, server receive timestamps, and business completion timestamps. Two-sided measurements distinguish network congestion, server queueing, and slow business processing.

## 12. Common Pitfalls

**Assuming FNF completion means the server finished processing.** Client-side `Mono<Void>` is not a business acknowledgment. If confirmation is needed, use request-response or a dedicated acknowledgment channel.

**Sending at raw source speed without limits.** Realtime sources can outpace the server. Configure pacing, rate limits, concurrency limits, and queue bounds.

**Using `limitRate` as a messages-per-second cap.** `limitRate` regulates upstream demand in batches; it is not a time-based limiter. Use pacing or a rate limiter for time-based quotas.

**Treating concurrency as a rate limit.** Limiting to eight active operations does not mean sending only eight events per second. Operation completion duration can vary.

**Using unbounded queues.** Unbounded buffers only delay out-of-memory failures. Always configure capacity and a full-queue policy.

**Blindly retrying after connection loss.** The client may not know whether the server received the event. Retrying can create duplicate records or actions; use event IDs and idempotency.

**Using FNF for transactions requiring confirmation.** Critical actions require a response or durable acknowledgment so the sender knows the processing state.

## 13. Key Takeaways

- Fire-and-forget sends a request via `REQUEST_FNF` with no business response payload.
- `Mono<Void>` from `.send()` represents client-API send completion, not proof that the server committed business logic.
- There is no response stream for the server to regulate per-event demand; the client must proactively pace and rate-limit.
- In-pipeline backpressure, rate limiting, concurrency limiting, and queue bounds solve different problems.
- Queues must have bounds and explicit policies: reject, drop, coalesce, or persist.
- The server still needs admission control, quotas, concurrency limits, and overload observability.
- Retrying FNF can lose or duplicate events; use event IDs, idempotency, and a durable outbox for critical data.
- When receipt or business completion confirmation is needed, use request-response, request-channel, or a separate acknowledgment mechanism.
