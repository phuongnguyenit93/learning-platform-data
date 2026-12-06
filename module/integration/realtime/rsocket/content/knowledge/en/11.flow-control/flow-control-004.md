# Tracking Permitted Item Counts and Handling Large Demand

In RSocket, a consumer does not merely receive data passively. It grants the sender an amount of **credit** representing how many payloads the sender is allowed to transmit on a stream. This mechanism builds on Reactive Streams demand and tells the producer when to wait for replenishment instead of continuously pushing data to an unready consumer.

To throttle accurately, you must track granted credit, emitted payloads, and remaining demand. You must also understand the large-demand edge case: Reactive Streams allows representing unbounded demand with Long.MAX_VALUE, whereas RSocket's Initial Request N and REQUEST_N fields are only 31 bits wide. The two layers share related semantics but do not represent large numbers the same way.

## 1. Demand Is the Number of Items Permitted for Emission

Demand is the number of items a subscriber is ready to receive from a publisher. In Reactive Streams, the subscriber calls Subscription.request(n) to grant additional demand. The value n is the number of additional items, not a cumulative count from stream start and not a rate per second.

Example:

~~~java
subscription.request(3);
subscription.request(2);
~~~

These two calls accumulate to 5 permitted items. If the publisher has emitted 2 items, it has 3 unused credits remaining. When the subscriber calls request(4), remaining credit increases by 4, to 7.

With RSocket request-stream, the requester grants initial request N in the REQUEST_STREAM frame. Afterward, the requester sends REQUEST_N frames to grant additional credit. The responder may only emit payloads within the received credit.

### Demand Is Not a Rate

request(100) allows the publisher to emit up to 100 additional items. It does not mean emitting 100 items per second. The producer can exhaust all 100 credits rapidly if the data source is ready, or emit more slowly depending on processing speed, scheduling, and data availability.

If time-based rate limiting is needed—such as 100 events/second—you must use a rate limiter or time-based sampling/throttling mechanism. Demand controls how many items may be forwarded, not directly the emission cadence.

## 2. Tracking Remaining Credit

You can model demand in one stream direction using three values:

- **Granted:** total credit granted.
- **Emitted:** payloads emitted, consuming credit.
- **Outstanding:** payloads still permitted to be emitted but not yet used.

For finite demand:

\[
Outstanding = Granted - Emitted
\]

For example, a requester grants initial request N = 4. The responder emits 3 payloads, leaving 1 credit. The requester sends REQUEST_N = 2, bringing total granted credit to 6; with 3 payloads already emitted, 3 credits remain.

| Event | Additional credit granted | Payloads emitted | Remaining credit |
|---|---:|---:|---:|
| REQUEST_STREAM initial N = 4 | 4 | 0 | 4 |
| Responder sends PAYLOAD | 0 | 1 | 3 |
| Responder sends PAYLOAD | 0 | 1 | 2 |
| Responder sends PAYLOAD | 0 | 1 | 1 |
| REQUEST_N N = 2 | 2 | 0 | 3 |
| Responder sends PAYLOAD | 0 | 1 | 2 |

Credit is cumulative and cannot be revoked once granted. If a requester grants 100 more credits and then discovers the consumer is slow, it cannot send a command to claw back those 100 granted credits. Therefore, choose reasonable batch sizes and only grant more when the consumer has processing headroom.

### Credit Lifecycle Diagram

~~~mermaid
flowchart TD
    A[Requester grants initial N] --> B[Responder receives credit]
    B --> C{Any credit left?}
    C -->|Yes| D[Emit one PAYLOAD]
    D --> E[Deduct one credit]
    E --> C
    C -->|No| F[Wait for next REQUEST_N]
    F --> G[Requester grants more N]
    G --> B
~~~

Each emitted payload consumes one credit in the corresponding stream direction. When no credit remains, the responder must wait for the next REQUEST_N before emitting another payload. Control frames such as ERROR are not regular data payloads and should not be counted as an onNext item.

## 3. Rules for request(n) in Reactive Streams

Reactive Streams specifies:

- n must be greater than 0.
- Demand from multiple requests accumulates.
- A Publisher must not emit more onNext signals than total requested demand.
- A Subscriber may call request again while the stream is active.
- When demand is exhausted, the Publisher must wait for new demand before emitting the next onNext.

Calling request(0) or a negative request violates the contract. A Reactive Streams-compliant Publisher must signal an error to the subscription per the specification, typically IllegalArgumentException.

### Accumulating Without Overflow

If demand is summed using a bounded integer type without checking for overflow, addition can wrap around to a negative number. The publisher could then miscalculate credit and emit more than allowed.

Reactive Streams uses Long.MAX_VALUE as a special sentinel representing unbounded demand. When finite demand additions exceed the long limit, accumulation must saturate at Long.MAX_VALUE rather than wrapping around.

Example illustrating an application-layer demand counter:

~~~java
final class DemandCounter {
    private long outstanding;

    synchronized void request(long n) {
        if (n <= 0) {
            throw new IllegalArgumentException("n must be positive");
        }

        if (outstanding == Long.MAX_VALUE) {
            return;
        }

        if (n >= Long.MAX_VALUE - outstanding) {
            outstanding = Long.MAX_VALUE;
        } else {
            outstanding += n;
        }
    }

    synchronized boolean tryConsume() {
        if (outstanding == Long.MAX_VALUE) {
            return true;
        }

        if (outstanding == 0) {
            return false;
        }

        outstanding--;
        return true;
    }
}
~~~

This is an illustrative model of overflow-checked accumulation and credit consumption. A real Publisher must also guarantee signal serialization, handle concurrency, and comply with the full Reactive Streams Specification; do not replace a library's Subscription with a hand-rolled counter.

## 4. Unbounded Demand and Long.MAX_VALUE

In Reactive Streams, a subscriber can call:

~~~java
subscription.request(Long.MAX_VALUE);
~~~

Long.MAX_VALUE is a special value meaning **unbounded demand**: the publisher no longer needs to track a finite cap on emitted items. This is not a command to emit a massive number of items at once; the publisher still emits according to its source capability and execution schedule.

Some convenience APIs request unbounded demand on subscribe, such as simple subscribe overloads without manual demand control. This is convenient for small streams or always-ready consumers, but weakens throttling if the producer can emit rapidly.

Distinguish clearly:

- **Unbounded demand:** the subscriber places no item-count cap at the Reactive Streams layer.
- **Immediate unbounded emission by producer:** does not follow from unbounded demand; speed still depends on the publisher and source.
- **Unbounded buffer:** a separate storage policy, not automatically implied by unbounded demand.
- **Unbounded resources:** completely unguaranteed. Large payloads, high concurrency, and internal queues can still exhaust memory.

Unbounded demand is convenient but should be used deliberately. For long-lived streams or high-rate producers, batched requests generally control backlog better.

## 5. Demand Representation Limits in the RSocket Protocol

An important detail when bridging Reactive Streams to RSocket is how credit counts are encoded.

In the RSocket Protocol:

- Initial Request N in the REQUEST_STREAM frame is a 31-bit unsigned integer.
- Request N in the REQUEST_N frame is also a 31-bit unsigned integer.
- Both fields must have values greater than 0.
- The maximum value of each field is \(2^{31}-1\), or 2,147,483,647.

Reactive Streams can represent demand up to \(2^{63}-1\) and uses Long.MAX_VALUE as an unbounded-demand sentinel. RSocket uses a 4-byte field for Request N, so there is no room to encode that 64-bit sentinel. Do not assume that issuing Long.MAX_VALUE at the application layer will be transmitted verbatim as a single REQUEST_N.

If an application or adapter needs to represent large demand, the implementation must convert it into valid increments matching the protocol field and manage credit accordingly. Exact mapping behavior depends on the RSocket driver and library version; check your implementation's behavior rather than assuming every driver handles unbounded demand identically.

### A Large REQUEST_N Is Not an Immediate Emission Command

Suppose a requester sends REQUEST_N with a value of 10,000. That grants permission to emit up to 10,000 more payloads on the stream. It does not require the responder to immediately generate 10,000 payloads, nor does it guarantee the consumer will finish processing them immediately.

However, the responder may consume all granted credit without waiting for more requests. If a requester grants too large an amount, the slack between emission speed and processing speed can grow. Because granted credit cannot be revoked, over-granting reduces throttling ability during that window.

## 6. Why Avoid Granting Overly Large Demand?

Granting large batches reduces the frequency of REQUEST_N frames and lowers latency from waiting for new credit. However, it also allows the producer to emit many more items before the consumer can adjust.

| Small credit grants | Very large credit grants |
|---|---|
| Better backlog control | Producer can emit large bursts |
| Consumer can adjust frequently | Fewer REQUEST_N frames needed |
| May increase control frame exchanges | Lower credit-granting overhead |
| May cause producer to wait often | Can increase queues and memory if consumer is slow |

Batch size should be based on:

- Steady-state consumer processing rate.
- Number of items the consumer can hold concurrently.
- Average and maximum payload size.
- Network latency and cost of sending control frames.
- Number of streams sharing the same connection.
- Importance of individual items and reprocessing capability.

A batch of 1,000 items may be small for payloads of a few bytes, yet huge if each payload carries several megabytes. Demand counts items, not bytes. Therefore, bound payload size separately from item count.

## 7. Choosing Batch Sizes with Reactor

In Reactor, the limitRate operator splits downstream demand into smaller batches when propagating upstream.

~~~java
Flux<Quote> quotes = requester
    .route("quotes.stream")
    .data("ACME")
    .retrieveFlux(Quote.class)
    .limitRate(64);
~~~

This example limits upstream request batches to a size matching the operator configuration. It prevents downstream from turning a very large request into a single massive demand grant.

It can be combined with sequential processing or bounded concurrency:

~~~java
Flux<Receipt> receipts = requester
    .route("events.stream")
    .retrieveFlux(Event.class)
    .limitRate(64)
    .concatMap(event -> receiptService.persist(event), 16);
~~~

concatMap preserves processing order by waiting for the current inner task to finish before moving to the next. Prefetch controls how many items are pre-requested to wait. If business logic permits parallel processing, flatMap with bounded concurrency and prefetch can be used.

limitRate is not a time-based rate limiter and does not directly set buffer sizes across all layers. Inspect queues introduced by schedulers, flatMap, database clients, and the transport as well.

## 8. Tracking Demand in Request-Channel

Request-channel has data flowing in both directions. Each side can both emit payloads and receive payloads from the peer. Therefore, demand must be tracked independently per direction:

- The requester sends REQUEST_CHANNEL with initial request N to specify how many initial response payloads it is ready to receive.
- The responder must grant REQUEST_N to the requester to permit the requester to send subsequent payloads.
- Both requester and responder can send additional REQUEST_N frames when the consumer in the respective direction needs more data.
- COMPLETE on one side closes that side's sending direction; the other direction can still continue.

Do not share a single demand counter across both directions. Each direction has its own consumer, producer, and credit. When debugging, log the Stream ID, the peer sending REQUEST_N, the credit granted, and the payloads emitted in that direction.

## 9. Distinguishing request-n from LEASE

RSocket also has a LEASE mechanism, though its purpose differs from REQUEST_N:

| Mechanism | What does it control? | Scope |
|---|---|---|
| REQUEST_N | Number of payloads a peer is permitted to emit | One direction of a single stream |
| LEASE | Number of new requests a requester is permitted to initiate within a time window | Requests on the connection under the granted lease |

REQUEST_N regulates items within an active interaction. LEASE regulates starting new requests by count and time limit. A stream with many payloads does not consume a separate lease per payload; it consumes credit via request-n.

The two mechanisms can complement each other: LEASE controls the number of new interactions, while request-n controls item counts within a stream.

## 10. Measuring and Testing Large Demand

To determine whether demand sizes are appropriate, monitor:

- Initial Request N and sent REQUEST_N values.
- Total granted credit and emitted payloads.
- Remaining credit or how often the producer waits for new demand, if exposed by the implementation.
- Producer/consumer throughput and processing latency.
- Queue depth, buffer overflow, and payload size.
- Concurrent stream count and memory usage.
- Stream cancellations and protocol-violation errors.

Not every RSocket driver exposes outstanding credit counters to applications. Without direct metrics, you can instrument at the publisher layer or capture frame traces in a test environment.

### Testing Demand in Batches

StepVerifier allows testing a publisher starting with zero initial demand:

~~~java
StepVerifier.create(Flux.range(1, 5), 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
~~~

This test verifies the publisher does not emit before being requested, emits two items after request(2), and emits one more item after request(1). This is a Reactive Streams test at the publisher layer; integration tests are also needed to verify REQUEST_N encoding and handling over the RSocket transport.

### Edge Cases to Test

1. request(1) and multiple small requests accumulate accurately.
2. request(0) and negative requests are rejected per the Reactive Streams contract.
3. Demand growing near Long.MAX_VALUE does not overflow the counter.
4. Unbounded demand at the Reactive Streams layer is not assumed to be a sentinel encodable directly into REQUEST_N.
5. Initial Request N and REQUEST_N do not exceed the protocol's 31-bit unsigned field limit.
6. The producer stops emitting when out of credit and resumes upon receiving a new REQUEST_N.
7. The consumer cancels the stream while unused credit remains.
8. Large payloads do not cause unbounded memory growth even when credit remains high.

## 11. Workflow for Choosing and Granting Demand

You can apply the following workflow when designing request-streams:

1. **Measure the consumer:** determine steady-state processing throughput and how many items can be held concurrently.
2. **Set initial batch size:** choose an initial request N large enough for the producer to begin work.
3. **Replenish by progress:** send REQUEST_N as the consumer nears exhausting current credit.
4. **Bound resources:** combine limits on payload bytes, buffers, concurrency, and stream count.
5. **Handle large demand:** avoid unbounded demand unless needed; verify how the driver maps large demand to 31-bit fields.
6. **Measure and tune:** observe throughput, queues, latency, and producer wait time for credit.

If the consumer is fast and payloads are small, batch sizes can be increased to reduce overhead. If payloads are large or the consumer is slow, reduce batch sizes and replenish incrementally. Because credit cannot be revoked, demand-granting decisions must be grounded in actual consumption capacity.

## 12. Conclusion

Demand expresses the number of payloads a consumer permits a producer to emit. Credit accumulates and each emitted payload consumes one credit. When credit is exhausted, the producer must wait for the next REQUEST_N. This mechanism controls data flow per stream and avoids sending beyond advertised reception capacity.

When handling large demand, distinguish Reactive Streams from RSocket's wire representation. Reactive Streams uses Long.MAX_VALUE as an unbounded-demand sentinel; RSocket uses 31-bit unsigned fields for Initial Request N and REQUEST_N, so that sentinel cannot be encoded verbatim. Choose moderate demand batches, track credit and backlogs, and bound bytes, buffers, and concurrency so realtime streams sustain throughput without overwhelming consumers.

References: [RSocket Protocol – Flow Control](https://rsocket.io/about/protocol/) and [RSocket FAQ – Request-N Flow Control](https://rsocket.io/about/faq/).
