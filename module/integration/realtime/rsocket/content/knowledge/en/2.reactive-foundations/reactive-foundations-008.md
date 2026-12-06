# Relationship Between Demand, Buffers, and Processing Rate

In a realtime data stream, the producer may generate data faster than the consumer can process it. For example, a pricing service emits 1,000 updates per second while a consumer processes only 700 updates per second. If the application keeps accepting and queuing all data, the queue grows steadily, latency increases, and memory can eventually be exhausted.

Reactive Streams solves this imbalance with **demand**: the consumer proactively signals how many elements it is ready to receive. **Backpressure** propagates that demand back toward the source to regulate emission. **Buffers** absorb temporary mismatches between emission rate and processing rate. These three concepts are closely related yet serve distinct roles: demand governs how much data may be forwarded, buffers hold pending data, and processing rate determines whether queues grow or shrink over time.

This lesson places those concepts in the context of Java, Reactor, and RSocket, where a stream can persist throughout an entire communication session.

## 1. What Is Demand?

Demand is the number of elements a consumer asks a publisher to deliver. In Reactive Streams, the subscriber sends requests via **Subscription.request(n)**, where **n** is a positive integer. The publisher must not emit more elements than the total unfulfilled demand.

For example, the consumer requests 5 elements:

~~~java
subscription.request(5);
~~~

The publisher can emit up to 5 elements to satisfy that request. Once the consumer finishes processing and needs more data, it requests again:

~~~java
subscription.request(3);
~~~

Demand is cumulative. If the consumer requested 5 elements, received only 2, and then requests 3 more, the publisher may emit up to 6 remaining elements under total unfulfilled demand. Requesting more does not imply the consumer has finished processing previous items; the application must manage when demand is issued to match actual processing capacity.

### Demand Is an Element Count, Not a Rate Over Time

**request(100)** means requesting at most 100 elements, not 100 elements per second. A consumer can request in batches, one element at a time, or a large amount. Actual throughput also depends on processing time, producer capacity, scheduling, and limits at other layers.

An element can also be very small or very large. Thus, element-count demand alone is not enough to bound memory in bytes. If payload sizes vary widely, the system needs additional payload size limits, memory bounds, or large-payload policies.

### Demand and Backpressure

Backpressure is the mechanism for signaling upstream when downstream needs to throttle data volume. In Reactive Streams, demand is the quantitative signal driving this process.

~~~mermaid
flowchart LR
    P[Producer] -->|Emits up to demand| S[Pipeline / operator]
    S -->|Granted elements| C[Consumer]
    C -.->|request(n): need n more elements| S
    S -.->|Demand propagated upstream| P
~~~

When a consumer processes slowly, it can reduce or pause its requests. A Reactive Streams–compliant publisher will not arbitrarily emit beyond received demand. Consequently, pressure propagates backward through the pipeline instead of continuing to pile items onto the consumer.

Backpressure works fully only when components along the path support and respect the demand protocol. An external source that cannot pause—such as a hardware sensor or callbacks from a non-reactive library—may need a boundary queue, sampling, or a data-dropping policy.

## 2. What Role Does a Buffer Play?

A buffer is a temporary holding area for elements that have been received but not yet processed or forwarded. It helps a pipeline withstand short traffic spikes, rate mismatches caused by scheduling, or I/O wait times.

For example, a consumer normally processes 800 events per second. For a few seconds, the producer spikes to 1,000 events per second. A bounded buffer can hold the excess events while the consumer catches up.

Buffers do not increase a consumer's sustainable processing capacity. If the producer consistently emits faster than the consumer, the queue continues growing until full. A larger buffer only delays the time until saturation and can increase latency.

### Bounded vs. Unbounded Buffers

| Buffer Type | Characteristics | Consequence |
|---|---|---|
| Bounded | Has a maximum capacity | Memory is bounded; requires a policy when full |
| Unbounded | Continues retaining unprocessed elements | Memory can grow uncontrollably if consumer slowness persists |

In production systems, bounded buffers are generally easier to operate because resource limits are explicit. When a buffer is full, the application must pick behavior matching data semantics:

- **Signal an error:** stop the stream or report overload so the system handles the failure explicitly.
- **Drop newest elements:** keep older data and discard data arriving after the queue is full.
- **Drop oldest elements:** discard the longest-waiting data to retain newer data.
- **Keep only the latest element:** fits current-state views where intermediate values have no remaining value.
- **Block or slow down the producer:** feasible only when the producer honors backpressure or has an equivalent control mechanism.

Dropping policies are suitable only when business rules allow it. For accounting events, trade orders, or audit logs, dropping an element can corrupt system state. For a display showing the current price, keeping the latest price can make more sense than showing a backlog of stale prices.

## 3. Relationship Between Emission Rate, Processing Rate, and Buffer Size

Let:

- \(\lambda\): rate at which the producer emits data, in elements/second.
- \(\mu\): rate at which the consumer processes data, in elements/second.
- \(Q(t)\): number of elements waiting in the buffer at time \(t\).
- \(B\): maximum capacity of the buffer, in elements.

Over a short interval \(\Delta t\), if rates are roughly steady and no elements are dropped, the queued count changes approximately by:

\[
Q(t+\Delta t) = \max(0,\ Q(t) + (\lambda-\mu)\Delta t)
\]

From this relationship, three cases arise:

1. **\(\lambda < \mu\):** the consumer processes faster than the producer. The buffer tends to shrink or return to empty.
2. **\(\lambda = \mu\):** both sides balance on average. A buffer is still needed to absorb jitter and short bursts.
3. **\(\lambda > \mu\):** the producer emits faster than the consumer. The buffer grows over time unless effective backpressure, rate limiting, or element dropping is in place.

### Example: Calculating Time Until Buffer Full

Suppose a producer emits 1,000 events/second, a consumer processes 800 events/second, and the buffer capacity is 2,000 events. If the buffer starts empty and both rates stay constant, the backlog grows by:

\[
1000 - 800 = 200 \text{ events/second}
\]

The approximate time until the buffer fills is:

\[
t = \frac{B}{\lambda-\mu}
  = \frac{2000}{200}
  = 10 \text{ seconds}
\]

| Time | Queued Events |
|---:|---:|
| 0 seconds | 0 |
| 2 seconds | 400 |
| 4 seconds | 800 |
| 6 seconds | 1,200 |
| 8 seconds | 1,600 |
| 10 seconds | 2,000 (full) |

This is a simplified estimation model. Real systems experience bursts, network latency, uneven processing times, varying element sizes, and buffers across multiple layers. Therefore, do not rely on a single average calculation as the sole safety limit.

### Buffers Affect Latency

When many elements are waiting, new data may have to wait longer before being processed. Under steady-state conditions, Little's Law is commonly used to relate average items in the system, throughput, and waiting time:

\[
L = \lambda W
\]

Where \(L\) is the average number of elements in the system, \(\lambda\) is average throughput, and \(W\) is the average time an element spends in the system. When throughput stays constant, a larger backlog results in higher average wait time.

Thus, picking a large buffer merely to avoid overflow errors can keep an application running while serving stale data. In realtime systems, latency often matters just as much as throughput.

## 4. How RSocket Uses Demand to Regulate Streams

RSocket defines flow control for streaming interactions. When initiating **REQUEST_STREAM**, the requester sends an initial response count it is ready to receive. When more data is needed, the requester sends a **REQUEST_N** frame with an additional element count.

In **REQUEST_CHANNEL**, both sides can send data streams. Demand for incoming data and outgoing data is managed independently per direction, letting each side throttle how many elements the other sends.

~~~mermaid
sequenceDiagram
    participant C as Requester / Consumer
    participant S as RSocket Responder / Producer
    C->>S: REQUEST_STREAM (initial request N = 3)
    S-->>C: Payload 1
    S-->>C: Payload 2
    S-->>C: Payload 3
    Note over C: Consumer processes data
    C->>S: REQUEST_N (N = 2)
    S-->>C: Payload 4
    S-->>C: Payload 5
    C->>S: CANCEL
~~~

The **REQUEST_N** frame expresses the number of additional payloads permitted on the stream. This is demand at the RSocket protocol level. When an application uses Spring Boot and Reactor, developers typically work with **Flux** and **Mono**; the integration library maps subscriber demand down to the RSocket session's flow-control mechanism.

Distinguish the interaction models:

- **Request-stream:** one initial request and many responses; demand controls how many responses are emitted.
- **Request-channel:** both sides can send payload sequences; each direction must respect the other side's receive demand.
- **Request-response:** only one response, so no stream-style demand sequence is needed.
- **Fire-and-forget:** no response stream for the requester to regulate with **REQUEST_N**; the application must still control send rate and receive capacity appropriately.

RSocket flow control does not automatically enforce memory limits across the entire application. Pipelines can still create queues via schedulers, operators, client SDKs, or business-processing layers. Inspect those buffers too instead of looking only at protocol demand.

## 5. Controlling Demand and Buffers in Reactor

Reactor provides operators to shape requests, switch execution threads, and define behavior when downstream falls behind.

### Limiting Request Batches with limitRate

**limitRate(n)** splits large downstream requests into smaller batches when propagated upstream. For example:

~~~java
Flux<Quote> quotes = quoteService.stream("ACME")
    .limitRate(128);
~~~

This operator helps control the size of demand batches sent upstream. It is **not a per-second rate limiter**. If you need at most 100 events per second, use a time-based throttling mechanism or control it at the source; **limitRate(100)** governs only element counts in demand batches.

### Sequential Processing to Cap In-Flight Work

~~~java
Flux<Receipt> receipts = incomingEvents
    .limitRate(64)
    .concatMap(this::persistAsync, 32);
~~~

**concatMap** subscribes to and waits for each inner task to complete before starting the next one. The prefetch parameter sets how many elements are fetched ahead while waiting to be processed. This fits when order must be preserved and concurrent business operations must be bounded.

If business logic allows parallel processing, use **flatMap** with an appropriate concurrency limit. Account for total concurrent tasks, memory retained per task, and the target system's load capacity.

### Choosing a Policy When the Consumer Falls Behind

When a source cannot pause or the application intentionally absorbs bursts, you can place a backpressure policy at an appropriate boundary.

Bounding the buffer and failing when full:

~~~java
Flux<Quote> bounded = quoteSource
    .onBackpressureBuffer(1_000);
~~~

When the buffer exceeds its limit, the stream emits an overflow error signal. The application must handle the error and decide whether to retry, shed load, route data elsewhere, or end the session.

For state data where only the latest value matters:

~~~java
Flux<Quote> latest = quoteSource
    .onBackpressureLatest();
~~~

This operator retains the latest value while downstream has not requested more; intermediate values may be discarded. This is a deliberate choice for UIs or state snapshots, not for event streams where every element must be processed.

The **onBackpressureBuffer**, **onBackpressureDrop**, and **onBackpressureLatest** operators may request unbounded emission from upstream and handle elements at the operator boundary. Consequently, they shift where pressure is absorbed and can move risk onto buffers or dropping policies. If the source can honor demand, prefer propagating backpressure upstream rather than adding an unbounded queue.

## 6. Hidden Buffers in a Pipeline

Buffers do not appear only when calling **onBackpressureBuffer**. A reactive pipeline can contain multiple queues created by operators and asynchronous boundaries:

- **publishOn** uses a queue to shift processing to another scheduler; its prefetch parameter affects how many elements are pulled ahead.
- **flatMap** can hold multiple inner publishers and pending results; concurrency and prefetch affect total in-flight work.
- **buffer**, **window**, and grouping operators hold elements until reaching a count or time window.
- RSocket clients, transports, sockets, and network layers may maintain their own buffers.
- Executor queues, database clients, or message adapters also hold unfinished work.

For instance, if each request holds an average payload of 32 KB and 1,000 payloads are queued, payload data alone occupies roughly 32 MB—excluding object overhead, references, queue nodes, and copies at other layers. Therefore, combine element-count limits with actual memory measurement.

When designing, trace the data path from source to processor and mark every asynchronous operator and queue. Total pending capacity across the whole pipeline is what matters.

## 7. Choosing Policies by Data Type

| Data Type | Typically Suitable Policy | Reason |
|---|---|---|
| Current price, device status | Latest or sample | New values can supersede old values |
| Audit events, transactions | Backpressure or durable storage; never drop arbitrarily | Every event carries business significance |
| High-frequency telemetry | Batch, window, sample, or controlled drop | Can be aggregated or downsampled |
| Control commands | Rate limiting, acknowledgment, and idempotent processing | Should not silently lose commands or execute duplicates |
| UI updates | Latest, debounce, or sample | UIs usually need only the most recent state |

No single operator fits every data type. Determine upfront whether elements may be dropped, whether order must be preserved, whether duplicate processing is permitted, and the maximum wait time the business tolerates.

## 8. Measuring and Testing

To verify whether demand and buffers are configured appropriately, monitor at least:

- Ingress rate and successful processing rate (elements/second).
- Queued item counts, buffer utilization, and wait durations.
- Buffer overflow counts, dropped element counts, and reasons.
- Concurrent task counts, per-task duration, and error rates.
- End-to-end latency, especially p95/p99.
- Active RSocket stream counts, reconnect counts, and stream cancellation counts.

A demand test can verify that a publisher emits no data before the subscriber requests it:

~~~java
StepVerifier.create(quoteService.stream("ACME"), 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(firstQuote, secondQuote)
    .thenRequest(1)
    .expectNext(thirdQuote)
    .thenCancel()
    .verify();
~~~

**StepVerifier** starts with zero demand, then requests 2 elements and requests 1 more element. This test confirms demand-driven behavior and stream cancellation. For real RSocket systems, add integration tests to observe flow control maintained across the transport and under slow consumers.

A useful load test creates a producer running faster than the consumer for a set duration. Observe how queues grow, whether overflow policies trigger, how latency changes, and whether the system recovers once the producer rate drops.

## 9. Process for Selecting Demand and Buffers

When designing a realtime stream, follow this sequence:

1. **Define data semantics:** which elements are mandatory to process, and which can be coalesced or dropped.
2. **Measure consumer capacity:** measure sustained processing rate, p95/p99 processing time, and safe concurrency.
3. **Set demand bounds:** request in batches aligned with consumer processing capacity and memory.
4. **Choose bounded buffers:** use buffers to absorb short bursts, accounting for byte size rather than element count alone.
5. **Define full-buffer behavior:** backpressure, error signaling, drop, latest, or offloading to durable storage based on business needs.
6. **Measure and tune:** monitor queues, latency, throughput, and overflows under realistic load.

A common mistake is enlarging buffers every time an overflow occurs. That may postpone failure while increasing latency and memory footprint. Before raising capacity, check whether processing rate is persistently lower than emission rate, whether the consumer is I/O-bound, and whether demand can be propagated back to the source.

## 10. Conclusion

Demand tells the producer how many elements the consumer is ready to receive; backpressure propagates that signal upstream; buffers hold pending data during temporary mismatches. Producer and consumer rates determine whether a buffer shrinks, stays steady, or grows to its limit.

In Java applications with Reactor and RSocket, coordinate Reactive Streams demand, RSocket flow control, operator prefetch/concurrency, and bounds on all pipeline queues. Choose buffer policies according to data semantics, measure latency alongside throughput, and test slow-consumer scenarios. A stable realtime system controls the amount of pending work, not just the rate at which data is emitted.
