# Buffer Limits and Overflow Policies When Capacity Is Exceeded

In realtime systems, data generation speed sometimes exceeds processing or consumption speed. If the producer keeps emitting data while the consumer slows down, items accumulate in queues, increasing latency and memory usage. When queues are unbounded, even a brief traffic spike can cause heap usage to grow continuously and destabilize the entire service.

RSocket supports stream throttling via Reactive Streams demand. However, protocol-layer demand does not automatically bound every queue in an application. Developers still must choose buffer capacities, cap concurrent tasks, and decide what happens when the system cannot accept any more data.

## 1. Why Bound Buffers?

Suppose a service receives 5,000 events per second but can process only 2,000 events per second. The difference of 3,000 events per second accumulates into a backlog without a mechanism to slow down, reject, or discard data.

```mermaid
flowchart LR
    P[Fast producer] --> Q[Queue / buffer]
    Q --> C[Slow consumer]
    Q -->|full| O{Overflow policy}
    O -->|backpressure| P
    O -->|drop / latest| D[Discard data per policy]
    O -->|error / reject| E[Reject or terminate stream]
    O -->|persist| S[Durable queue]
```

Buffers help absorb short-term load fluctuations. They do not increase long-term processing capacity. If the input rate consistently exceeds the output rate, every finite buffer eventually fills up. You must therefore decide in advance what happens at that point.

Bounding buffers helps:

- Keep memory usage within a predictable budget.
- Prevent one slow stream from exhausting resources for the entire connection or process.
- Control latency and backlog size.
- Establish clear triggers for dropping, erroring, rejecting, or offloading data to durable storage.

## 2. RSocket Demand and Buffer Limits Are Distinct Mechanisms

In RSocket, the requester of `REQUEST_STREAM` or `REQUEST_CHANNEL` sends the number of items it is ready to receive. Demand information is carried via the request-N value in the opening frame and subsequent `REQUEST_N` frames. The responder should emit only the payloads permitted under remaining demand.

With Spring RSocket, demand flows map onto Reactor's Reactive Streams. When a subscriber requests more items, demand can propagate backward through the pipeline to the publisher. If the publisher supports backpressure, it can reduce its emission rate to match consumption speed.

| Mechanism | What does it control? | Limitation of the mechanism |
|---|---|---|
| RSocket request-N | Number of payloads requester is ready to receive on a stream | Does not set capacities for all internal application queues |
| Reactive Streams demand | Number of items subscriber requests from publisher | Only throttles publishers and operators that honor demand |
| Finite buffer | Number of items temporarily held in a queue | Still needs an overflow policy when full |
| Concurrency limit | Number of tasks or requests processed concurrently | Does not by itself limit data waiting in other queues |
| Admission control / lease | Ability to accept new requests over a time window | Does not replace flow control of active streams |

`REQUEST_STREAM` has one primary data direction from responder to requester. With `REQUEST_CHANNEL`, both sides can send payloads; demand for incoming data in each direction is managed independently. A requester consuming responses slowly does not mean the server is allowed to accept unbounded inbound channel data.

`REQUEST_RESPONSE` returns at most one response payload, so there is no multi-item stream to regulate like a stream. `FIRE_AND_FORGET` has no response stream for the requester to control via demand; an application sending fire-and-forget must self-limit its sending rate, pending task count, or use application-layer acknowledgments when delivery guarantees are needed.

A useful rule of thumb: **demand controls emission rate by need; buffers absorb the remaining gap; overflow policies decide behavior when the gap exceeds capacity**.

## 3. Choosing Buffer Capacity by Load and Memory

Buffer capacity should be calculated from how many items may wait and the actual size of each item, rather than picking an arbitrary number.

A simple estimate:

\[
M_{queue} \approx N_{queue} \times C_{queue} \times S_{item}
\]

Where:

- \(N_{queue}\) is the number of queues that can exist concurrently, such as streams or subscribers.
- \(C_{queue}\) is the maximum capacity of each queue in item count.
- \(S_{item}\) is the average heap size of an item, including the object and referenced data.

For example, with 80 active streams, each holding up to 256 items, and an average item heap size of 2 KB:

\[
80 \times 256 \times 2\ KB = 40\ MB
\]

This is only the estimated memory for the queued items themselves. It excludes queue overhead, object headers, encoding buffers, operator prefetches, in-flight data, other queues, and runtime memory. When designing, reserve safety headroom for these components.

Factors to consider:

1. **Input and output rates:** the larger the gap, the faster the queue fills.
2. **Maximum wait time:** large queues can hold data longer and make responses stale.
3. **Item size:** a small JSON item and a payload containing an image or large object have vastly different memory costs.
4. **Concurrent stream count:** a 256-item limit on a single stream can still consume tens or hundreds of MB when many streams run together.
5. **Data criticality:** latest-state measurements may skip older values; transactions or business commands generally require durable storage or explicit rejection.

Buffers should be bounded by both item count and byte size if payload sizes vary widely. A queue capped at 500 items can still consume excessive memory if each item is very large.

## 4. Policies When a Buffer Is Full

No single overflow policy fits every data type. Choose based on data-loss tolerance, ordering requirements, and freshness needs.

| Policy | Behavior when unable to accept more | Suitable for | Trade-off |
|---|---|---|---|
| Backpressure | Reduce demand or ask producer to slow down | Publishers supporting demand and controllable sources | Ineffective if source is a hot producer that cannot stop |
| Finite buffer + error | Terminate stream with error when queue is full | Data requiring clear overload detection | Consumer must handle errors and decide recovery |
| Drop latest | Discard newly arriving item when buffer is full | Keeping already-queued items, prioritizing older data | Latest information may be lost |
| Drop oldest | Discard oldest item to accept new item | Telemetry or state needing fresh data | Older unprocessed events may be skipped |
| Latest only | Keep only most recent value while downstream is slow | Snapshots, temperature, position, or current state | Unsuitable for events requiring complete processing |
| Reject / shed load | Reject new requests, tasks, or streams | Systems needing to protect resources and fail fast under overload | Callers must handle rejections and retry with control |
| Persist | Write data to a durable queue or log | Transactions, commands, and events that must not be lost | Increases latency and requires storage capacity management |

### Choosing a Policy by Data Type

- **Continuous telemetry:** can use drop-oldest or latest-only if the goal is observing near-current state.
- **Audit or transaction events:** should not drop silently. Use backpressure if supported by the source, or write to a durable queue and acknowledge after persistence.
- **Control commands:** should reject explicitly under overload with error codes and retry/idempotency policies.
- **UI notifications:** can coalesce multiple updates into the latest snapshot if users do not need every intermediate change.

If dropping is used, measure dropped item counts and document this behavior in the API contract. Silent dropping can make a system appear healthy while real data is being lost.

## 5. Configuring Finite Buffers with Reactor

Reactor provides backpressure operators to handle situations where downstream consumes slower than upstream. For example, with a hot telemetry source that cannot slow emission, cap the buffer at 256 items and drop the oldest item when full:

```java
import reactor.core.publisher.BufferOverflowStrategy;
import reactor.core.publisher.Flux;

Flux<Metric> safeMetrics = hotMetrics
    .onBackpressureBuffer(
        256,
        dropped -> metrics.counter("rsocket.metrics.dropped").increment(),
        BufferOverflowStrategy.DROP_OLDEST
    );
```

`onBackpressureBuffer` requests unbounded demand from upstream and holds items in a queue while downstream lacks demand. Thus, this operator is a pressure-absorbing boundary: it protects downstream with a bounded buffer, but does not pass backpressure intact to the source. When the queue fills, `DROP_OLDEST` evicts old items to make room for new ones. Use this only when discarding old data is acceptable.

If you want to terminate the stream on limit exceedance so the application handles overload explicitly:

```java
Flux<Metric> failWhenFull = hotMetrics
    .onBackpressureBuffer(
        256,
        BufferOverflowStrategy.ERROR
    );
```

When the buffer fills, the stream emits an overflow error. The caller can log the error, close the stream, or reinitialize per policy. Avoid blind infinite retries because the source remains overloaded and new connections may fail identically.

Other options:

```java
// Drop newly arriving items while downstream is not ready.
Flux<Metric> dropIncoming = hotMetrics.onBackpressureDrop();

// Retain the latest value while downstream is slow.
Flux<Metric> latestOnly = hotMetrics.onBackpressureLatest();
```

`onBackpressureDrop()` and `onBackpressureLatest()` also alter how pressure is handled between upstream and downstream. Choose them when data semantics allow dropping items; do not use them as a blanket fix for every stream.

## 6. Throttling the Source and Limiting Concurrent Tasks

If the publisher supports Reactive Streams demand, let demand propagate back to the source instead of immediately dumping everything into a buffer. `limitRate` can split upstream requests into smaller batches:

```java
Flux<Metric> controlled = databaseMetricPublisher()
    .limitRate(64);
```

`limitRate(64)` shapes how Reactor requests items from upstream in batches; it does not cap total items held across all pipeline queues. The source must support demand for throttling to affect actual emission speed.

For asynchronous processing, bound concurrent running tasks and prefetched items:

```java
Flux<Receipt> receipts = incomingEvents
    .flatMap(
        event -> eventService.process(event),
        8,  // at most 8 concurrent inner tasks
        1   // prefetch 1 item per inner task
    );
```

If order must be preserved and processing must be sequential, use `concatMap`:

```java
Flux<Receipt> ordered = incomingEvents
    .concatMap(event -> eventService.process(event), 16);
```

Concurrency and prefetch also consume resources. Choose concurrency based on database, thread pool, and dependent service capacity. Raising concurrency too high can shift the bottleneck from RSocket to the database or downstream service.

`publishOn(scheduler, prefetch)` also maintains a queue to hand off work to another scheduler. Therefore, when reviewing memory, count operator prefetches and active subscriptions, not just queues declared with `onBackpressureBuffer`.

## 7. Applying to Request-Stream and Request-Channel

With `request-stream`, the requester may consume slower than the responder generates data. If the responder's source respects demand, RSocket and Reactor can propagate request signals in batches. If the source is a hot publisher, specify an explicit buffer or drop policy.

Example handler emitting telemetry with a bounded buffer:

```java
@Controller
class TelemetryController {

    @MessageMapping("telemetry.live")
    Flux<Metric> liveMetrics() {
        return telemetryService.hotMetrics()
            .onBackpressureBuffer(
                256,
                dropped -> metrics.counter("telemetry.dropped").increment(),
                BufferOverflowStrategy.DROP_OLDEST
            );
    }
}
```

In this example, the server retains up to 256 pending items per pipeline subscription. When the subscriber consumes slowly and the queue fills, the oldest item is dropped. If the data represents commands or transactions, replace this with true backpressure or durable storage; do not apply drop-oldest mechanically.

With `request-channel`, both directions have separate demand. Example of a server receiving events from a client and processing up to eight concurrently:

```java
@Controller
class EventChannelController {

    @MessageMapping("events.ingest")
    Flux<Receipt> ingest(Flux<Event> incoming) {
        return incoming
            .limitRate(32)
            .flatMap(eventService::process, 8, 1);
    }
}
```

Here:

- `incoming` is the payload stream sent by the client to the server. The pipeline limits data fetching and concurrent processing tasks.
- `flatMap(..., 8, 1)` allows up to eight concurrent processing tasks, with a small prefetch per inner task.
- `Flux<Receipt>` is the response stream sent by the server back to the client. Response consumption speed is throttled by demand in the channel's server-to-client direction.

If the client fails to consume `Receipt` items, demand in the response direction drops. The response pipeline must keep its state and queues bounded; this is independent of the server's ability to receive `Event` items in the opposite direction.

## 8. Handling Fire-and-Forget and Request-Response Under Overload

`FIRE_AND_FORGET` has no response payload to inform the requester that the server processed it successfully. Therefore, do not treat sending a frame as business proof of completion. If sending from a fast producer, bound sending rate and pending tasks on the sender or receiver side.

When receipt acknowledgment is needed, use `REQUEST_RESPONSE` returning a receipt, or send in batches and acknowledge after durable persistence. For retryable commands, include an idempotency key to prevent duplicate processing.

`REQUEST_RESPONSE` has at most one response per request, yet many concurrent requests can still overload the server. Cap in-flight requests, configure timeouts, and return recognizable overload errors rather than letting queues wait indefinitely.

## 9. Rejecting New Load and Admission Control

Flow control protects an active stream by throttling payloads. When the server can no longer accept new streams or requests, admission control is needed at the application or connection level.

Common options:

- Limit connections, streams, or in-flight requests per peer.
- Rate-limit by user, tenant, route, or client.
- Fail fast with an overload error or status so clients can back off.
- Use RSocket leases when the responder wants to grant allowed request counts over a time window. Leases control initiating new requests; they do not replace demand and buffers for running streams.
- Use durable queues for work to be processed later, while bounding storage capacity and full-storage policies.

When rejecting due to overload, provide enough information for the client to distinguish transient overload errors from business errors. Retries should use backoff with jitter, cap attempt counts, and apply automatically only to idempotent operations.

## 10. Observing Buffers and Detecting Overload

To choose proper limits, observe the system under realistic load. Useful metrics:

| Metric | What to observe |
|---|---|
| Queue depth / buffer occupancy | Pending item count and duration at high levels |
| Overflow count | How often buffers fill or emit overflow errors |
| Dropped item count | Discarded items, broken down by route and reason |
| In-flight requests | Concurrently executing requests or tasks |
| Processing latency | Time from receipt to processing completion |
| Rejected requests | Requests/streams rejected by admission control |
| Heap, GC, and CPU | Impact of queues and overload handling on the process |

Do not look solely at item counts. A queue may stay below its count threshold yet hold stale items. Tracking item age or end-to-end latency helps detect backlogs degrading the value of realtime data.

In load tests, simulate slow consumers, short bursts, sustained over-capacity load, multiple concurrent streams, and unresponsive downstreams. Verify queues do not grow unboundedly, overflow policies work as expected, errors are observable, and resources recover once load subsides.

## 11. Policy Selection Workflow

1. Determine whether data loss is acceptable and whether strict ordering is required.
2. Measure input rate, processing rate, item size, and concurrent stream count.
3. Prefer propagating demand back to publishers that can throttle.
4. If the source cannot slow down, choose a finite buffer and explicitly specify drop, error, or persist when full.
5. Limit concurrency, prefetch, and in-flight requests across processing layers.
6. Configure timeouts, admission control, and backoff retry policies.
7. Measure queue depth, overflow, dropped events, latency, and heap, and test above capacity.

There is no universal optimal buffer size for every service. Set limits according to memory budgets, allowable latency, and data semantics. A stable RSocket system coordinates protocol demand, finite application queues, concurrency limits, and explicit policies when capacity is exceeded.
