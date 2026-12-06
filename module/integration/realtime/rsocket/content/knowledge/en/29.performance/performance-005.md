# Impact of Prefetch, Buffering, and Concurrency Levels

In an RSocket pipeline powered by Reactor, the rate of data flowing through the system is governed by three configuration groups: **prefetch** determines how many elements an operator proactively requests ahead of time; **buffer** holds data when producer and consumer speeds diverge or when batching is needed; **concurrency** determines how many tasks or inner publishers run simultaneously. These three levers can increase throughput, yet setting them too high increases memory usage, latency, pending tasks, and pressure on databases or dependent services.

RSocket has stream-level flow control, while Reactor has operators that regulate demand and internal queues. Combining them requires understanding that Reactor's prefetch is neither a request quota nor a connection-level stream limit. This lesson examines how these mechanisms interact, how to estimate memory, how to pick settings by workload, and how to test for balance.

## 1. Three Concepts to Distinguish

| Concept | Question answered | Scope |
| --- | --- | --- |
| Prefetch | How many elements will an operator proactively request from upstream? | Subscriptions and operators inside a reactive pipeline. |
| Buffer | How many waiting elements can be held or grouped into a batch? | Operator, stream, connection, or application depending on placement. |
| Concurrency | How many inner publishers/tasks may run at once? | A pipeline, or a limiter per route, connection, tenant, or server. |

For example, a server receiving telemetry over RSocket:

- Prefetch 32 causes the operator to request a batch of items ahead of time to reduce wait time between requests.
- Buffer 256 holds up to 256 events when downstream temporarily processes slowly, depending on operator type and overflow policy.
- Concurrency 8 permits up to eight data-write tasks to execute simultaneously in that pipeline.

These numbers are related yet not interchangeable. Increasing prefetch does not automatically increase concurrent processing tasks; increasing concurrency does not guarantee upstream has sufficient demand; increasing buffers only extends how long the system absorbs speed mismatches before slowing down or dropping data.

## 2. RSocket Demand and Reactor Prefetch

RSocket supports stream-level flow control. With request-stream, the requester sends the initial number of response payloads it is ready to receive in the request frame. Once it has consumed part of its demand, the requester can send **REQUEST_N** frames to request more payloads. Request-channel provides flow control in both directions.

Reactor also follows the Reactive Streams contract: a subscriber calls `request(n)` on its subscription to ask for n elements. Operators can split, delay, or batch those requests. Prefetch is the level of demand an operator proactively requests upstream so data sits ready in its internal queue.

~~~mermaid
sequenceDiagram
    participant D as Downstream subscriber
    participant O as Reactor operator
    participant U as Upstream / RSocket source
    D->>O: request(10)
    O->>U: request(prefetch = 32)
    U-->>O: Emit items up to demand
    O-->>D: Deliver at most 10 items per downstream demand
    Note over O: Hold prefetched items in internal queue
    D->>O: Next request(10)
    O->>U: Replenish demand when queue drops below threshold
~~~

In an RSocket pipeline, Reactor demand ultimately maps to `REQUEST_N` frames on the stream. However, an operator's prefetch is a local policy inside the pipeline; it does not turn the RSocket protocol into a connection-wide quota.

## 3. How Does Prefetch Work?

Prefetch is commonly used by operators that maintain queues or perform asynchronous work, such as:

- **`publishOn(scheduler, prefetch)`:** switches downstream processing to another scheduler and uses a queue to hold items requested from upstream.
- **`flatMap(mapper, concurrency, prefetch)`:** caps active inner publishers and the prefetch per inner publisher.
- **`flatMapSequential(mapper, concurrency, prefetch)`:** runs inner publishers concurrently while emitting results in source order.
- **`concatMap(mapper, prefetch)`:** runs only one inner publisher at a time, yet can still prefetch source elements to reduce gaps between runs.

Large prefetch values can reduce idle time waiting for data between tasks and raise throughput when upstream has latency. In return, operators may retain more items in queues, increasing memory and residence time in the system.

Small prefetch values limit how much data is pulled ahead and can lower per-item latency, though upstream may frequently pause waiting for new requests. For sources with high round-trip or fetch costs, overly small prefetch lowers throughput.

There is no universal optimal value. Measure against payload size, upstream latency, downstream speed, and concurrent stream count.

## 4. Prefetch Is Not Concurrency

In `flatMap`, two parameters often appear together:

~~~java
Flux<StoredEvent> stored = incomingEvents.flatMap(
    event -> eventStore.append(event),
    12,  // concurrency: at most 12 active inner publishers
    8    // prefetch: items requested ahead for each inner publisher
);
~~~

Concurrency limits how many inner publishers are subscribed to simultaneously. Prefetch controls how much demand is requested ahead on inner publishers. If each inner publisher is a `Mono` writing to a database, concurrency approximates the number of concurrent write operations; prefetch remains the operator's data-pull policy.

For multi-element sources, raising concurrency often hides I/O latency because while one operation waits on the database, others progress. Yet if concurrency far exceeds the connection pool, most tasks just wait to acquire a connection. The queue shifts from Reactor into the database pool without improving true throughput.

## 5. Buffers Serve Different Roles

Not all buffers carry the same semantics:

| Buffer type | Purpose | Consequence |
| --- | --- | --- |
| Internal queue of `publishOn`/`flatMap` | Decouples producer and consumer, supports prefetch/concurrency. | Holds items waiting to be processed or emitted downstream. |
| `onBackpressureBuffer` | Buffers when upstream emits faster than downstream within capacity. | Can allow upstream to keep emitting while the queue grows. |
| `buffer(n)` | Groups n items into a batch. | Reduces downstream calls, yet waits for a full batch or flush signal. |
| Transport buffer | Holds bytes/frames waiting to be read or written. | Consumes direct memory and affects write latency. |
| Application buffer | Queues commands or events for deferred processing. | Needs capacity, overflow policy, expiry, and dedicated metrics. |

You must identify which layer owns a buffer and who releases it. An operator queue, a Netty buffer, and an application queue can all hold the same payload simultaneously; total memory can be much larger than any single buffer size suggests.

## 6. Batch Buffering Differs from Backpressure Buffering

The `buffer(n)` operator collects items into lists:

~~~java
import java.util.List;
import reactor.core.publisher.Flux;

Flux<List<T>> batches = events.buffer(100);
~~~

Downstream receives a batch only once 100 items arrive or the source completes. This helps when batch-writing to a database or sending bulk requests. However, under light traffic, batches can wait a long time; with large payloads, batches retain many objects on the heap.

You can combine both count and time bounds:

~~~java
import java.time.Duration;
import java.util.List;
import reactor.core.publisher.Flux;

Flux<List<TelemetryEvent>> batches =
    events.bufferTimeout(100, Duration.ofMillis(200));
~~~

A batch is emitted once 100 items accumulate or 200 ms elapses. Values must balance per-write cost against acceptable latency. Batch buffering changes the data shape from `T` to `List<T>`; it is not equivalent to a queue holding individual items when downstream lacks demand.

## 7. `onBackpressureBuffer` and Overflow Policies

`onBackpressureBuffer` can retain elements when downstream consumes slowly. Using an overload with capacity bounds the queue, and the application must decide how to behave when full:

~~~java
import reactor.core.publisher.BufferOverflowStrategy;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<ProcessedEvent> processed = source
    .onBackpressureBuffer(
        256,
        dropped -> metrics.incrementBufferOverflow(),
        BufferOverflowStrategy.ERROR
    )
    .publishOn(Schedulers.parallel(), 32)
    .map(this::transform);
~~~

In this example, the queue is bounded to 256 elements. When full, the pipeline signals overflow using the `ERROR` strategy; the callback records a metric. Specific behavior must fit the nature of the data:

- **`ERROR`:** overflow strategy on `onBackpressureBuffer`; emits an error when the buffer is full.
- **`DROP_OLDEST`:** drops the oldest element in the queue to accept the newest element.
- **`DROP_LATEST`:** drops the newly arriving element when the queue is full.
- **`onBackpressureDrop()`:** separate operator dropping elements emitted while downstream has no demand.
- **`onBackpressureLatest()`:** separate operator keeping only the latest element while downstream has no demand.

`onBackpressureBuffer` proactively requests unbounded (`Long.MAX_VALUE`) from upstream and buffers locally while downstream lacks demand. Thus it weakens backpressure propagation back to the source while the buffer still accepts items. Never place an unbounded buffer on a realtime stream merely to avoid errors; during sustained consumer slowness, memory will grow until the process suffers severe pressure.

If critical data must not be lost, use a durable source such as a broker or log with replay rather than relying on in-heap queues.

## 8. `limitRate` Throttles Demand in Batches

`limitRate` splits a large downstream request into smaller requests sent upstream:

~~~java
Flux<Event> controlled = source.limitRate(64);
~~~

With the overload accepting high tide and low tide, you can tune the replenishment threshold:

~~~java
Flux<Event> controlled = source.limitRate(64, 48);
~~~

High tide caps the maximum demand sent upstream in one batch. Low tide sets the threshold at which the operator requests more elements to replenish consumed items; if unspecified, Reactor uses a version-dependent default threshold. This mechanism paces requests in batches and reduces small demand-signaling overhead.

`limitRate` is not a time-based rate limiter. It does not mean 64 events per second; it limits the number of elements requested per batch. To limit requests/second or events/second, use a dedicated clock/token-bucket rate limiter.

## 9. Estimating Memory from Prefetch and Buffering

A rough estimate for retained element count can be based on:

\[
N_{queued} \approx N_{streams} \times
(P_{publishOn} + C_{flatMap}\times P_{inner} + B_{explicit})
\]

This is only an approximate model to gauge order of magnitude. Real pipelines can have nested queues, per-subscriber queues, transport buffers, object overhead, and decoded payloads. Not every operator holds a queue whose exact capacity equals its prefetch parameter.

Memory estimate:

\[
M_{queued} \approx N_{queued} \times S_{avg}
\]

Where `S_avg` is the average in-heap size of an element after decoding, including the object graph and reference overhead, not just wire bytes. For payloads with strings, collections, or nested DTOs, heap size can be several times larger than serialized payload size.

Illustrative example: 500 streams, each with roughly 32 items in a `publishOn` queue, 8 inner publishers with prefetch 8, plus an application buffer of 64 items:

\[
N_{queued} \approx 500 \times (32 + 8\times8 + 64)
= 80{,}000
\]

If each item occupies an average of 2 KiB on the heap, queued items alone can approach 156 MiB, before counting queue objects, transport buffers, connection state, and in-flight processing data. This figure is not an exact prediction; use it to recognize how modest per-stream settings multiply into substantial memory across hundreds or thousands of streams.

## 10. Impact on Throughput and Latency

Prefetch and concurrency can boost throughput when sources or dependencies have latency: the system keeps enough ready work so workers do not stall waiting for fresh data. Batch buffers can cut round trips and per-write overhead.

However, as queues grow, end-to-end latency tends to rise because an element waits longer before processing. A pipeline may achieve higher short-term throughput yet return results slower while holding more work in flight.

Little's Law describes the relationship between average items in the system, throughput, and residence time:

\[
L = \lambda W
\]

`L` is the average number of items in the system, `λ` is average throughput, and `W` is the average time an item spends in the system. If throughput stays constant while queue `L` grows, time `W` also increases. Therefore, never evaluate settings solely by messages/second; measure p50/p95/p99 latency and queue depth together.

## 11. Sizing Concurrency to Downstream Capacity

Concurrency should be bounded by the resources actually performing the work:

- Database connection pool and query capacity the database can sustain.
- HTTP connection pool and external service rate limits.
- CPU cores and pure CPU execution time.
- Broker partition/consumer concurrency.
- Memory budget for active requests.

For example, if a service allocates 20 database connections to the telemetry workload, starting with a concurrency around 16 or 20 makes more sense than 200. Then measure throughput, pool wait time, and database latency to adjust.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Flux<WriteResult> persist(Flux<TelemetryEvent> events) {
    return events.flatMap(
        event -> Mono.fromCallable(() -> blockingDao.insert(event))
            .subscribeOn(Schedulers.boundedElastic()),
        16
    );
}
~~~

This example runs at most 16 concurrent operations. Because each inner publisher here is a `Mono` emitting a single result, the prefetch parameter of the three-argument overload brings no significant benefit; that parameter matters more when the inner publisher is a multi-element `Flux`. This concurrency value is only a starting point; align it with the pool and load-test it. `boundedElastic` isolates blocking threads, yet creates no additional database connections.

## 12. Prefetch and Concurrency Across RSocket Interactions

RSocket interactions behave differently:

| Interaction | Role of demand/prefetch | Configuration notes |
| --- | --- | --- |
| Request-response | Single response; prefetch has little meaning for the lone response itself. | Focus on request concurrency and dependency latency. |
| Fire-and-forget | No response payload and no responder flow-control demand for that request. | Client needs send-rate limiting; server needs admission/rate limits and bounded queues. |
| Request-stream | Requester throttles responses via demand; Reactor operators may prefetch into local queues. | Balance prefetch, stream count, and payload size. |
| Request-channel | Two data directions with independent demand. | Monitor queues, prefetch, and concurrency on both send and receive paths. |

Server-side operator prefetch does not mean the client requested unbounded responses. Demand still flows across reactive boundaries, though an operator may pre-request a slice of data to fill its own queue. Measure buffered item counts on both server and client.

## 13. Request-Channel: Two Directions, Two Bottlenecks

Request-channel can receive commands from the requester and emit responses from the responder simultaneously. One side processing commands slowly can grow the inbound queue; the other side consuming responses slowly can grow the outbound queue.

Example:

~~~java
Flux<CommandResult> handle(Flux<DeviceCommand> commands) {
    return commands
        .limitRate(32)
        .flatMap(
            command -> commandService.apply(command),
            8,
            4
        );
}
~~~

Here `limitRate` batches upstream demand; `flatMap` allows up to eight concurrent commands and prefetches four elements per inner publisher. If command ordering is required, swap `flatMap` for `concatMap` or `flatMapSequential` as appropriate. Evaluate buffering separately for the client's command publisher and the subscriber receiving `CommandResult`.

Do not rely on a single prefetch number to declare a channel safe. Payloads vary in size, the two directions run at different speeds, and processing time per command fluctuates.

## 14. Choosing Overflow Policies by Data Semantics

When a buffer fills, deciding whether to keep or drop data must rest on business semantics:

| Data | Potentially suitable policy | Why |
| --- | --- | --- |
| Continuous telemetry needing only latest state | `LATEST` or key-based coalescing | Stale samples can be superseded by newer ones. |
| Audit events or financial transactions | `ERROR`/reject or write to durable broker | Events must never be silently dropped. |
| Dashboard metrics tolerating occasional loss | `DROP` with alert metric | System stability outweighs keeping every sample. |
| Retryable batch imports | Bounded buffer and limited retries | Checkpoints needed to prevent losing or duplicating batches. |
| Device control commands | Reject with feedback or durable queue | Client must know whether the command was accepted. |

`DROP` or `LATEST` should not be used for commands with side effects if the client receives no indication the command was dropped. For critical data, use acknowledgements, event IDs, idempotency, and durable storage.

## 15. Pooled Buffers and Resource Release

RSocket on Reactor Netty may use pooled byte buffers to reduce allocations. If the application transforms or retains references to `DataBuffer`, `ByteBuf`, or manually owned payload types, understand the library's retain/release rules.

When an operator drops or discards items due to overflow, cancellation, or filtering, pooled buffers may need to be released. For data types supporting discard hooks, attach an appropriate `doOnDiscard` to release resources. Never release twice and never retain references after a buffer returns to the pool.

Once payloads are decoded into immutable DTOs, lifecycles are generally easier to manage. However, decoding can increase heap usage and hold large object graphs; balance decode timing against queues and concurrency.

## 16. Tuning by Workload Type

No single parameter set fits every route. Start from these principles:

| Workload | Prefetch | Buffer | Concurrency |
| --- | --- | --- | --- |
| Fast-query request-response | Low or default | Small | Matched to database/HTTP pool and SLA. |
| Continuous telemetry stream | Moderate | Bounded, with overflow policy | Matched to ingest rate and storage capacity. |
| Batch writes | Moderate prefetch | Count/time batching | Matched to database limits. |
| CPU-bound transforms | Enough to keep workers busy | Bounded queue | Near core count or per benchmark. |
| Long-lived request-channel | Conservative, per direction | Small/bounded | Matched to channel count and per-channel resources. |
| Zero-loss events | Match source demand | Durable queue/broker instead of large heap buffer | Matched to consumer and replay capability. |

Change one parameter at a time during benchmarks to isolate its effect. Increasing prefetch, buffer, and concurrency simultaneously makes it hard to tell what raised throughput or degraded memory/latency.

## 17. Testing and Benchmarking

Tests must verify demand, overflow, cancellation, and concurrency limits:

- Use `StepVerifier` with a small initial request to verify publishers do not emit beyond demand.
- Verify `limitRate` splits upstream requests into expected batches.
- Set a small buffer capacity, slow down downstream, and verify the overflow policy.
- Count concurrent inner publishers to verify `flatMap` stays within concurrency bounds.
- Cancel subscribers while items remain queued and verify resources are released.
- Run multiple concurrent RSocket streams to measure actual total memory and queue counts.
- Simulate slow downstream or exhausted database pools to observe queue depth and latency.
- Test request-channel in both directions, not only the response stream.

Example verifying demand:

~~~java
import reactor.test.StepVerifier;

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(event1, event2)
    .thenRequest(1)
    .expectNext(event3)
    .thenCancel()
    .verify();
~~~

This example starts with zero demand, requests two items, then requests one more. You can use a test publisher recording `request(n)` to verify upstream demand batches. Load benchmarks should measure throughput, p50/p95/p99 latency, heap/direct memory, GC, queue depth, overflow count, and downstream pool waits.

## 18. Controlled Tuning Workflow

A practical workflow:

1. Measure baseline with default configuration: throughput, latency, memory, and stream counts.
2. Identify the slowest dependency or resource limit currently being hit.
3. Set concurrency based on dependency capacity, starting safely below pool limits.
4. Adjust prefetch incrementally to reduce worker idle time without ballooning queues.
5. Configure bounded buffers and pick overflow policies based on data semantics.
6. Increase concurrent streams while watching memory and tail latency.
7. Test cancellation, errors, and reconnects because queues can retain data across load shifts.
8. Select settings that meet SLAs under normal load and when a dependency slows down, not just at peak throughput.

If queues keep growing once throughput hits downstream capacity, increasing prefetch or buffers only postpones failure. Reduce input rate, scale downstream capacity, or reject load early.

## 19. Common Mistakes

**Confusing prefetch with concurrent stream count.** Prefetch is operator-level lookahead demand; concurrency is active inner publishers. Tune them separately.

**Increasing buffers without bounds to avoid overflow.** Large queues mask slow consumers and can exhaust heap/direct memory. Use bounded capacities and overflow policies.

**Confusing `limitRate` with per-second rate limiting.** `limitRate` batches demand; time-based rate limits require a rate limiter.

**Setting concurrency above database pool size.** Extra tasks just wait on connections, growing queues and latency without boosting throughput.

**Forgetting to multiply buffers by stream count.** A 256-item queue per stream becomes hundreds of thousands of items across many streams.

**Using batch buffering for data needing instant response.** `buffer(n)` can hold items until a full batch or flush timeout arrives.

**Using `DROP` for zero-loss data.** Commands or audit events need acknowledgements/durable storage, not silent drops.

**Assuming RSocket demand and all Reactor queues are one buffer.** Demand is a throttling signal; each operator/transport may maintain its own queue.

**Failing to test cancellation and discard.** When a stream cancels, buffered items or pooled buffers must be released cleanly.

## 20. Key Takeaways

- Prefetch is how many items an operator requests ahead; buffer is where items wait; concurrency is how many tasks/inner publishers run simultaneously.
- RSocket `REQUEST_N` regulates stream demand; Reactor prefetch is an internal policy that can influence how much demand propagates upstream.
- `publishOn`, `flatMap`, `flatMapSequential`, and `concatMap` carry queues/prefetch with distinct roles.
- `onBackpressureBuffer` requires a capacity and overflow policy; unbounded queues risk memory exhaustion.
- `buffer(n)` forms batches and can raise latency; `bufferTimeout` flushes by count or time.
- `limitRate` chunks demand into batches, not events per second.
- Memory estimates must multiply queues/prefetch by stream count and in-heap object size.
- Size concurrency to database pools, HTTP pools, CPU, and downstream capacity; do not raise it merely to keep workers busy.
- Request-channel has two independent demand and queue directions; monitor both.
- Choose `DROP`/`LATEST`/`ERROR`/durable queues based on business semantics.
- Test demand, overflow, concurrency, cancellation, and tail latency under realistic load.
