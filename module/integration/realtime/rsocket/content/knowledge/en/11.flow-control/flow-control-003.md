# Initial Demand and Replenishing Demand with REQUEST_N

In RSocket, a request-stream or request-channel can produce many payloads over a long period. If the responder keeps sending data as fast as possible, a slow consumer can suffer memory, CPU, or downstream service overload. RSocket solves this with a demand mechanism: the receiving side proactively indicates how many more payloads it is ready to accept.

Initial demand is declared right in the stream-opening frame through the `initial request N` field. When that demand runs low or is exhausted, the consumer sends a `REQUEST_N` frame on the existing stream to grant additional demand. Through this mechanism, the producer knows the upper bound on payloads it is allowed to emit, and the consumer controls the data pace according to its processing capacity.

This is a key part of RSocket when building realtime services with Java and Spring Boot. It helps manage long-lived streams, though its scope must be understood accurately: demand counts payloads, applies per stream, and coordinates with Reactive Streams at the application layer. It is not a TCP byte limit and does not replace bounding buffers or concurrency in the business pipeline.

## 1. What Is Demand?

In the Reactive Streams model, a `Publisher` emits data to a `Subscriber`. After subscribing, the `Subscriber` receives a `Subscription` and calls `request(n)` to request up to `n` additional items. The Publisher may only emit items while demand remains; each emitted item consumes one unit of demand.

Basic roles:

- **Publisher:** data producer, e.g., a telemetry-reading service or a server returning an event stream.
- **Subscriber:** data consumer, e.g., a client rendering a dashboard or a service persisting data to storage.
- **Subscription:** the demand and cancellation control channel between the two sides.
- **Demand:** the number of additional items the subscriber currently permits the publisher to emit.

For example, a consumer can process only three records at a time. The consumer calls `request(3)`. The producer can emit up to three records under the current demand. Once the consumer finishes processing and is ready for more, it calls `request(3)` again.

```mermaid
sequenceDiagram
    participant S as Publisher
    participant C as Subscriber
    C->>S: request(3)
    S-->>C: item 1
    S-->>C: item 2
    S-->>C: item 3
    Note over S: Current demand exhausted
    C->>S: request(3)
    S-->>C: item 4
    S-->>C: item 5
    S-->>C: item 6
```

Demand is an emission allowance, not a guarantee that the publisher must produce all items immediately. If the source only has one item, the publisher can emit one item and continue waiting for data or complete the stream.

## 2. Initial Request N in RSocket

RSocket carries initial demand in the stream-opening frame. The `initial request N` field tells the responder how many initial payloads the requester wants to receive.

The two frames carrying this field are:

- `REQUEST_STREAM`: opens a request-stream and declares the number of response payloads the requester is initially ready to receive.
- `REQUEST_CHANNEL`: opens a bidirectional channel. The initial request N field indicates how many payloads the requester is initially ready to receive from the responder.

The value N must be positive. Without valid demand, the producer must not arbitrarily emit further payloads for the regulated direction. The requester can supplement demand later with `REQUEST_N`.

Example of a requester opening a stream with initial request N equal to 4:

```mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: REQUEST_STREAM (stream 1, initial N=4)
    S-->>C: PAYLOAD 1
    S-->>C: PAYLOAD 2
    S-->>C: PAYLOAD 3
    S-->>C: PAYLOAD 4
    Note over S: Initial demand exhausted
    Note over S: Waiting for next REQUEST_N
```

`REQUEST_STREAM` both creates the stream and grants initial demand. `REQUEST_N` does not create a new stream; it adds demand to an existing stream.

## 3. REQUEST_N — Replenishing Demand on a Stream

`REQUEST_N` is a stream-level control frame. The frame contains a positive stream ID and a field N indicating how many additional payloads the receiver is ready to accept. N must be greater than 0. The frame carries no business data.

When a requester sends `REQUEST_N(N=5)`, the responder is allowed to emit up to five more payloads on that stream. The new demand is added to remaining demand; it does not reset a fixed quota from scratch. If the stream has already completed or been canceled, requesting more cannot revive the stream.

Example of how demand changes over time:

| Time | Event | Remaining demand after event |
|---|---|---:|
| T0 | Open stream with initial N = 3 | 3 |
| T1 | Responder emits payload A | 2 |
| T2 | Responder emits payload B | 1 |
| T3 | Requester sends `REQUEST_N(2)` | 3 |
| T4 | Responder emits payload C | 2 |
| T5 | Responder emits payload D | 1 |
| T6 | Responder emits payload E | 0 |

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Producer
    C->>P: REQUEST_STREAM (initial N=3)
    P-->>C: PAYLOAD A
    P-->>C: PAYLOAD B
    Note over P: Remaining demand = 1
    C->>P: REQUEST_N (N=2)
    Note over P: New demand = 3
    P-->>C: PAYLOAD C
    P-->>C: PAYLOAD D
    P-->>C: PAYLOAD E
    Note over P: Demand = 0, waiting for replenishment
```

In the example, demand after `REQUEST_N` is the previous remaining demand plus the new N. The producer may emit up to the permitted number of payloads. If the data source has no items yet, the demand remains available for when data arrives, provided the stream has not completed or been canceled.

## 4. Comparing Initial N and REQUEST_N

Both mechanisms control demand, but appear at different stages.

| Criterion | Initial request N | `REQUEST_N` |
|---|---|---|
| Timing | In the stream-opening frame | After the stream is already open |
| Purpose | Grant initial demand | Replenish demand |
| Frame | `REQUEST_STREAM` or `REQUEST_CHANNEL` | `REQUEST_N` |
| Stream ID | ID of the new stream | ID of the active stream |
| Value | Initial number of payloads allowed | Additional number of payloads allowed |
| Creates stream? | Yes | No |

If initial N is 10, the requester has pre-authorized up to 10 payloads. When the producer exhausts demand, the requester can send `REQUEST_N(10)` to grant 10 more. If the requester sends `REQUEST_N(4)` while 2 units of demand remain, total remaining demand becomes 6.

N should not be treated as a mandatory batch size. The producer does not need to accumulate N items before sending; it can emit each payload as data becomes ready. N is simply an upper bound on payloads permitted under current demand.

## 5. REQUEST_N in Request-Stream

Request-stream is the simplest case for observing flow control. The client sends one request payload and initial N. The server emits a sequence of response payloads. The client replenishes demand when ready to receive more.

```mermaid
sequenceDiagram
    participant C as Client / Subscriber
    participant S as Server / Publisher
    C->>S: REQUEST_STREAM (initial N=2, query)
    S-->>C: PAYLOAD (reading 1)
    S-->>C: PAYLOAD (reading 2)
    Note over S: No remaining demand
    C->>S: REQUEST_N (N=3)
    S-->>C: PAYLOAD (reading 3)
    S-->>C: PAYLOAD (reading 4)
    S-->>C: PAYLOAD (reading 5)
    S-->>C: COMPLETE
```

Spring Boot responder example returning a `Flux`:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
public class TelemetryController {
    private final TelemetryService telemetryService;

    public TelemetryController(TelemetryService telemetryService) {
        this.telemetryService = telemetryService;
    }

    @MessageMapping("telemetry.stream")
    public Flux<Telemetry> stream(@Payload TelemetryQuery query) {
        return telemetryService.streamFor(query.deviceId());
    }
}
```

Client calling the route using `RSocketRequester`:

```java
Flux<Telemetry> telemetry = requester
    .route("telemetry.stream")
    .data(new TelemetryQuery("device-42"))
    .retrieveFlux(Telemetry.class);
```

Spring and Reactor translate demand from the client's subscription into RSocket-layer flow control. Applications usually do not construct `REQUEST_N` frames manually; they control demand via the Reactive Streams API. Libraries may coalesce or emit requests according to prefetch strategies, so do not assume each `Subscription.request(n)` call always maps to an exact single `REQUEST_N` frame with the same N value.

## 6. REQUEST_N in Request-Channel: Bidirectional Throttling

Request-channel lets the requester send a stream of payloads while simultaneously receiving a stream of payloads from the responder. The two data directions can operate at different speeds, so each side must control the demand it grants to the opposite emitting side.

When the requester opens a channel, the `REQUEST_CHANNEL` frame carries the requester's first payload and an initial request N for the number of payloads the requester wants to receive from the responder. For the direction in which the requester continues sending payloads, the responder grants demand to the requester via `REQUEST_N` frames on that stream. Similarly, the requester sends `REQUEST_N` to grant additional demand for the responder's emission direction.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_CHANNEL (payload 1, initial response N=2)
    S-->>C: PAYLOAD (response 1)
    S-->>C: PAYLOAD (response 2)
    Note over S: Server exhausted demand from client
    C->>S: REQUEST_N (N=3, client wants more)
    S-->>C: PAYLOAD (response 3)
    S-->>C: PAYLOAD (response 4)
    S-->>C: PAYLOAD (response 5)
    S->>C: REQUEST_N (N=2, server wants more from client)
    C->>S: PAYLOAD (client item 2)
    C->>S: PAYLOAD (client item 3)
```

The key point is that `REQUEST_N` is sent by the side wanting to receive more data and governs the side emitting data in that direction. In request-channel, both peers can be both producer and consumer, so demand must be tracked independently per direction. Initial N in `REQUEST_CHANNEL` is the initial demand the requester grants for the response stream from the responder; it is not the number of payloads the requester is allowed to send next.

Spring `RSocketRequester` example for request-channel:

On the server side, the method accepts an inbound `Flux` and returns a response `Flux`:

```java
@MessageMapping("chat.channel")
public Flux<ChatReply> chat(@Payload Flux<ChatMessage> incoming) {
    return incoming.concatMap(chatService::reply);
}
```

`concatMap` preserves processing order according to incoming messages. If `flatMap` is used, you must accept or handle the possibility of replies completing out of order.

```java
Flux<ChatReply> replies = requester
    .route("chat.channel")
    .data(outgoingMessages)
    .retrieveFlux(ChatReply.class);
```

`outgoingMessages` is the Publisher of data sent by the client. `replies` is the Publisher of data received by the client. The subscriber of `replies` controls demand in the receiving direction; the server consumes the incoming stream according to the demand it grants. Both directions need bounded buffers and cancellation handling.

## 7. Mapping Demand to Reactive Streams and Reactor

In a Reactor application, demand is controlled through `Subscription.request(n)`. When using `RSocketRequester.retrieveFlux`, the framework connects subscriber demand to the RSocket protocol. When downstream requests more data, demand can be translated into `REQUEST_N` for the corresponding stream.

You can illustrate how a subscriber requests data in batches using `BaseSubscriber`:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;

AtomicInteger receivedInBatch = new AtomicInteger();

quotes.subscribe(new BaseSubscriber<Quote>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(3); // grant initial demand at the Reactive Streams layer
    }

    @Override
    protected void hookOnNext(Quote quote) {
        display(quote);

        if (receivedInBatch.incrementAndGet() == 3) {
            receivedInBatch.set(0);
            request(3); // request more after processing a full batch
        }
    }
});
```

This snippet illustrates how an application controls consumption pace. In real applications, define termination conditions, handle errors, and cancel the subscription when the screen or session ends. If the Publisher completes, Reactor stops sending further demand for the terminated stream.

Useful operators:

- `limitRate(n)` throttles how Reactor requests items from upstream in batches. It is useful for limiting prefetch pace, though it is not a cap on total items in the stream.
- `take(n)` limits the total items downstream receives and cancels upstream after reaching the limit.
- `buffer(n)` groups items into batches; evaluate memory and waiting time when a batch is incomplete.
- `flatMap(mapper, concurrency)` limits the number of inner Publishers processed concurrently; concurrency is not the same as network stream demand.
- `onBackpressureBuffer`, `onBackpressureDrop`, and `onBackpressureLatest` establish policies when data arrives faster than consumption capacity; choose based on business semantics and set memory bounds.

Do not add `publishOn` or large buffers just to hide a slow consumer. Switching threads does not increase actual processing capacity; unbounded buffers only delay the moment the system runs out of memory.

## 8. Demand Counts Payloads, Not Bytes

RSocket `REQUEST_N` regulates the number of payloads allowed to be emitted on a stream. A payload can be a few bytes or contain large data. Therefore, a demand of 10 does not mean a fixed bandwidth or memory limit of 10 units.

To protect the system, combine multiple layers of limits:

| Layer | Throttling Unit | Control Example |
|---|---|---|
| Reactive Streams / RSocket demand | Items or payloads | `request(n)`, `REQUEST_N`, prefetch |
| Application | Running tasks | `flatMap` concurrency limit |
| Memory | Retained bytes or items | Buffer limits, payload size limits |
| TCP flow control | Bytes on the connection | TCP receive window |
| Business resources | Requests, tenants, or quotas | Rate limits, leases, per-user limits |

For example, a client grants demand for 100 payloads, but each payload contains a 5 MB image. The consumer could have to handle up to 500 MB of data if buffers and the pipeline retain everything. Therefore, limit both payload count and individual payload size, and stream large data cleanly.

TCP flow control can slow down byte transmission when the receiver cannot read fast enough, but it does not replace RSocket-layer demand. Conversely, RSocket demand does not automatically bound total bytes on the socket. The two mechanisms cooperate at different layers.

## 9. Demand-Granting Policies and Choosing N

Initial N and replenishment demand should be chosen based on processing speed, payload size, and data-source latency. Some approaches:

- **Small batches:** reduce the amount of data that can arrive before the consumer finishes processing; suitable for large payloads or resource-constrained clients.
- **Large batches:** reduce demand-granting frequency and can improve throughput for small payloads, but require sufficient memory and processing capacity.
- **Grant by processing capacity:** request more after finishing a batch of work, rather than granting a large amount upfront.
- **Sliding window:** maintain a steady amount of outstanding demand; once several items are processed, grant back the consumed amount.
- **Stop when no longer needed:** cancel the subscription when the user leaves the screen or work finishes.

Example with a device dashboard:

- Each payload contains a small measurement.
- The client processes roughly 20 payloads per second.
- The client can maintain outstanding demand around 10–20 payloads.
- After processing a batch, the client grants corresponding additional demand.

These numbers are only examples to illustrate the thought process. Appropriate values must be measured in real environments, especially with multiple clients, variable network latency, and uneven downstream service load.

If the consumer cannot process data continuously, choose a business policy: pause requesting more, hold a bounded buffer, drop old data, keep only the latest value, or write to a durable queue. No single backpressure policy fits all data types. Telemetry may tolerate dropping some samples; payment or audit data typically must be preserved.

## 10. Stream Termination, Cancellation, and Errors

Demand does not extend a stream's lifetime indefinitely. A stream can end with a payload frame carrying the `COMPLETE` flag, with an `ERROR`, or by requester cancellation via `CANCEL`.

- When a stream completes, the producer sends no further payloads even if demand remains.
- When a stream errors, the consumer receives the error signal and stops granting demand for that stream.
- When the consumer cancels, the producer should halt upstream work and release resources where possible.
- When demand reaches 0, the producer must wait for new demand before emitting the next payload.

Cancellation is not a business rollback. If the producer already performed a side effect before the stream was canceled, the application must handle that outcome separately.

When a source may emit transient errors, do not automatically reopen the stream and replay data without resume or checkpoint rules. If no-loss or no-duplicate guarantees are required, define sequence numbers, offsets, or cursors so the consumer can resume from a deterministic position.

## 11. Testing Flow Control

A good test suite should verify both initial demand and replenishment demand:

1. Open a request-stream with a small initial N and verify the producer does not emit beyond the granted payload count.
2. Send additional `REQUEST_N` and verify the producer is allowed to emit within the new demand range.
3. Grant demand while the producer has no data yet, then emit data and verify demand is consumed properly.
4. Send multiple `REQUEST_N` frames and verify demand accumulates rather than being mistaken for a quota reset.
5. Cancel the stream while demand remains and verify the producer stops and releases resources.
6. Test request-channel with independent demand in both directions.
7. Use payloads of varying sizes to verify the system enforces byte/buffer limits beyond demand.
8. Simulate slow consumers and multiple concurrent streams to measure latency, memory, and fairness.

At the Reactor layer, `StepVerifier` can verify item counts, ordering, completion, errors, and cancellation. For protocol testing, use real requester and responder instances or a test transport to observe demand behavior over RSocket. A unit test verifying only that a `Flux` emits the right items does not prove that flow control works over the network.

In operations, monitor active streams, payloads emitted/received, outstanding demand if exposed by the library, prefetch, buffers, wait times, cancellations, errors, and payload sizes. If throughput is low, determine whether the consumer is genuinely slow or whether initial N is too small, demand batches are too small, network latency is high, or downstream is congested.

## 12. Design Rules

1. Choose a positive initial N suited to initial consumption capacity.
2. Use `REQUEST_N` to replenish demand on an active stream; do not use it to open a new stream.
3. Track outstanding demand; do not treat each new request as a quota reset.
4. In request-channel, control demand independently for both data directions.
5. Coordinate demand with limits on concurrency, buffers, and payload size.
6. Choose batching or sliding windows based on real throughput, latency, and memory.
7. Cancel subscriptions when data is no longer needed; handle business semantics of cancellation separately.
8. Test initial demand, replenishment demand, stream completion, errors, and cancellation over a real transport.
9. Distinguish RSocket demand from TCP flow control and business quotas.

Initial request N determines how much data the consumer is ready to receive when opening a stream; `REQUEST_N` replenishes demand as the consumer processes more. When an application grants demand according to real capacity, bounds buffers and concurrency, and handles cancellation properly, request-stream and request-channel can run stably even when producer and consumer speeds differ.
