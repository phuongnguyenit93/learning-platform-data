# Backpressure and Intake Capacity Limits

A stream can emit data faster than a consumer can process it. If the producer keeps sending while downstream cannot keep up, data accumulates in queues, buffers, or the memory of intermediate operators. The system can suffer rising latency, memory exhaustion, disk spilling, connection rejections, or cascading failure.

**Backpressure** is a way to propagate intake capacity signals from downstream back to upstream to throttle the amount of data emitted or requested. The goal is to keep processing within resource limits and maintain predictable behavior under increasing load.

Backpressure is especially important in stream-processing systems where producers and consumers run independently, at different speeds, and with rates that vary over time. A sound design must answer: how many elements can the consumer receive, what is the maximum queue size, whether data is retained, dropped, slowed, or rejected under overload, and how resources are released when a subscription is cancelled.

## 1. The Problem: Producer Faster Than Consumer

Suppose a service receives payment events:

- The producer emits 8,000 events per second.
- The consumer can process only 5,000 events per second.
- The difference is 3,000 events per second.

If the producer keeps sending, the queue grows by about 3,000 events every second. After 60 seconds, the queue can accumulate roughly 180,000 additional events, not counting bursts, retries, or other consumers.

~~~text
Producer: 8,000 event/s
        |
        v
   [ Queue grows ]
        |
        v
Consumer: 5,000 event/s

Difference: +3,000 event/s
~~~

If each event takes an average of 2 KB in memory, 180,000 events correspond to roughly 360 MB of raw payload. Object overhead, references, queue nodes, and metadata can make actual heap usage much larger.

Increasing the buffer only delays when it fills up. If the average arrival rate remains higher than the processing rate, any finite buffer eventually fills.

## 2. What Is Backpressure?

Backpressure is a signal or control mechanism indicating how much additional data downstream can accept. Upstream uses that signal to reduce emission rate, emit only on demand, or apply a defined overload policy.

In Reactive Streams, a subscriber sends a demand request using `request(n)` via its subscription. The publisher may emit at most the requested number of elements under the protocol. This is demand-based backpressure.

In other systems, backpressure can take the form of:

- Pausing reads from a socket or message broker.
- Reducing the number of in-flight requests.
- Slowing down the producer.
- Polling more data only when downstream has capacity.
- Rejecting new requests or returning a retry signal.
- Reducing parallelism or batch size.

Not every system uses the same protocol. What they share is that downstream intake capacity governs how much work upstream is permitted to push onward.

## 3. Distinguishing Backpressure, Buffering, and Load Shedding

Three mechanisms are frequently confused:

| Mechanism | Role | When useful |
|---|---|---|
| Backpressure | Throttles upstream according to downstream demand/capacity | When upstream can slow down or wait |
| Buffering | Temporarily holds data to absorb bursts or short-term mismatches | When load spikes briefly and queues are bounded |
| Load shedding | Proactively drops or rejects part of the load when unable to process everything | When protecting the system matters more than processing every request |

Buffering alone does not create backpressure. An unbounded queue merely masks the fact that the producer is outpacing the consumer. Load shedding is not backpressure either: it discards work instead of asking upstream to slow down.

A system can combine all three: use backpressure for normal regulation, small buffers to absorb bursts, and load shedding when queues reach their limit.

## 4. Producer, Operator, and Consumer Model

A stream pipeline typically has multiple stages:

~~~text
Source
  |
  v
Decode
  |
  v
Filter
  |
  v
Enrich
  |
  v
Aggregate
  |
  v
Sink
~~~

Each operator can change the rate or count of elements:

- `Filter` can drop many elements.
- `FlatMap` can turn one element into many.
- `Buffer` groups elements before forwarding.
- Async boundaries can introduce their own queues.
- `Join`/`window` can hold state and wait for data from multiple sources.
- `Sink` can be slow due to databases, networks, or downstream services.

Backpressure must propagate through the entire pipeline. If an async boundary has an unbounded queue, the throttling signal can break there and data continues accumulating.

## 5. Push and Pull

Two fundamental data transfer models:

**Push:** the producer proactively invokes the consumer to send elements whenever data is available.

~~~java
for (Event event : events) {
    subscriber.onNext(event);
}
~~~

If the consumer is slow, the producer can still keep calling `onNext` unless an additional throttling mechanism exists. Pure push easily causes overload.

**Pull:** the consumer proactively fetches the next element:

~~~java
while (hasNext()) {
    Event event = iterator.next();
    process(event);
}
~~~

The consumer decides when to pull elements. This naturally regulates pace, though not every source can wait for a consumer pull—such as device events or brokers continuously receiving data.

Reactive Streams combines both ideas: data is pushed via callbacks, while the subscriber controls how many elements the publisher may emit via demand. This can be seen as push with flow control.

## 6. Reactive Streams Protocol

Reactive Streams defines four core interfaces:

- `Publisher<T>`: emits elements.
- `Subscriber<T>`: receives elements and completion/error signals.
- `Subscription`: links publisher and subscriber, allowing request and cancel.
- `Processor<T, R>`: both a subscriber to upstream and a publisher to downstream.

Basic signal flow:

~~~text
Subscriber                 Publisher
    |                          |
    |<------ onSubscribe ------|
    |                          |
    |------ request(10) ------>|
    |                          |
    |<-------- onNext ---------|
    |<-------- onNext ---------|
    |<-------- ... ------------|
    |                          |
    |------ request(5) ------->|
    |                          |
    |<-------- onNext ---------|
    |                          |
    |<------ onComplete -------|
~~~

Key rules:

- `onSubscribe` is delivered before any other signals.
- The subscriber calls `request(n)` with positive `n` to grant additional demand.
- The publisher must not emit more `onNext` signals than the granted demand.
- The publisher sends at most one terminal signal: `onComplete` or `onError`.
- After a terminal signal, no further `onNext` signals may be emitted.
- The subscriber can call `cancel()` to cancel the subscription.
- Callbacks on a subscription are serialized per the protocol; they must not be invoked concurrently on the same subscriber.

Only `onNext` consumes demand; terminal signals do not require a separate request. Many implementations accumulate demand and saturate at `Long.MAX_VALUE` to prevent overflow when summing multiple requests.

This is a high-level overview of the Reactive Streams protocol. When implementing libraries or bridging APIs, follow the full specification regarding signals, demand, and concurrency.

## 7. Demand and `request(n)`

Demand is the number of additional elements a subscriber is ready to receive. When a subscriber calls:

~~~java
subscription.request(10);
~~~

it permits the publisher to emit up to 10 additional elements for that subscription. After receiving those elements, the subscriber can request more.

Demand accumulates. If a subscriber requests 10 and then requests 5 more before receiving all of them, total demand increases by 15 elements, minus any elements already emitted in the interim.

`request(Long.MAX_VALUE)` is commonly used to represent effectively unbounded demand. This eliminates count-based throttling on that subscription; the publisher may emit continuously at its own pace. Avoid using it by default when the consumer has clear limits.

Invalid request values (`n <= 0`) violate the protocol and must be handled per the Reactive Streams implementation's rules, typically resulting in an error signal.

## 8. A Subscriber Requesting Data One Element at a Time

Java example using `java.util.concurrent.Flow`, available since Java 9:

~~~java
final class OneByOneSubscriber<T> implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        try {
            process(item);
            subscription.request(1);
        } catch (RuntimeException error) {
            subscription.cancel();
            report(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        finish();
    }
}
~~~

The subscriber requests one element upon subscribing. Only after finishing processing that element does it request one more. Thus, the volume of data permitted in transit to the subscriber remains small.

This example requests the next element only after `process` succeeds. If `process` fails, the subscriber cancels the subscription and delegates error handling. Real applications must decide whether such a failure is local to the consumer or terminates the entire pipeline, while ensuring `report` does not throw back into the callback.

When processing asynchronously, do not request a new element right when starting the current element's work. Request when the work finishes or when capacity is available; otherwise, the subscriber can accumulate many in-flight tasks.

## 9. Java Flow API and Reactive Streams

Java 9 introduced `java.util.concurrent.Flow` with the `Publisher`, `Subscriber`, `Subscription`, and `Processor` interfaces. These interfaces correspond to Reactive Streams to support flow control in the Java standard library.

Libraries such as Project Reactor and RxJava have their own APIs and can provide adapters between their interfaces and Reactive Streams or `Flow`. However, do not assume every stream API in Java supports backpressure.

Examples:

- `java.util.stream.Stream` is a synchronous dataset-processing abstraction; it lacks Reactive Streams' `request(n)` protocol.
- `Flow.Publisher` has a demand protocol.
- Reactor `Flux` supports Reactive Streams backpressure.
- An Observable-style API may use demand-free push semantics; behavior depends on the library and stream type.

When integrating two models, verify how the adapter buffers, drops, blocks, or translates demand.

### SubmissionPublisher

Java provides `SubmissionPublisher<T>` as an asynchronous publisher implementing `Flow.Publisher<T>`. It maintains a dedicated buffer per subscriber and allows setting a maximum capacity:

~~~java
SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(executor, 256);

publisher.subscribe(subscriber);
publisher.submit(event);
~~~

`submit` can block when a subscriber is slow and its corresponding buffer is full. Overloads of `offer` allow attempting to publish without blocking indefinitely and provide a handler to decide how to treat lagging subscribers, such as dropping or retrying. Choose the publishing API matching latency and durability requirements; do not treat `SubmissionPublisher` as a durable broker.

Because `submit` can block, do not call it on an event-loop thread or a thread serving critical callbacks if waiting could stall consumer progress. If non-blocking ingress is required, consider `offer` and explicitly define behavior when a subscriber drops items.

When finished emitting data, close the publisher so subscribers receive a completion signal:

~~~java
publisher.close();
~~~

In real applications, manage the executor and publisher lifecycle, and monitor subscriber lag and overflows according to the API/version in use.

## 10. Backpressure in Reactor

Project Reactor provides `Flux` and `Mono` with demand propagation. Example:

~~~java
Flux<Event> pipeline =
    eventSource()
        .filter(Event::isValid)
        .map(this::enrich)
        .publishOn(Schedulers.boundedElastic())
        .flatMap(this::persistAsync, 8);
~~~

In this example:

- `filter` and `map` transform elements.
- `publishOn` creates a scheduler boundary and may introduce prefetch/buffering.
- `flatMap(..., 8)` limits concurrency of inner publishers per the configured parameter.
- Demand propagates across operators, though each operator may have its own prefetch and queue strategy.

End-to-end backpressure does not mean every operator holds only a single element. An operator can prefetch a batch to improve throughput, as long as it respects downstream protocol and configured bounds.

When tuning pipelines, consult operator documentation for your exact Reactor version, because prefetch, queue, and overload semantics can vary by operator.

Several common operators:

~~~java
source.onBackpressureBuffer(10_000);
source.onBackpressureDrop(dropped -> droppedCounter.increment());
source.onBackpressureLatest();
source.limitRate(256);
~~~

- `onBackpressureBuffer(10_000)` buffers elements when downstream has no demand and caps buffer size; exceeding capacity raises an overflow error unless another overflow/strategy is configured.
- `onBackpressureDrop(...)` drops elements that cannot be forwarded due to lack of demand and can invoke a callback to observe dropped items.
- `onBackpressureLatest()` retains only the most recent value while downstream cannot receive more.
- `limitRate(256)` splits upstream requests into smaller batches instead of passing one large request straight to the source; this is demand shaping, not a drop policy.

`onBackpressureBuffer`, `onBackpressureDrop`, and `onBackpressureLatest` typically request unbounded demand from upstream and apply buffer/drop/latest locally at the operator when downstream lacks demand. Thus they handle sources that cannot or are not throttled by demand using a local policy; they do not make the source itself slow down. `limitRate` serves a different role: it splits demand propagated upstream. For example, `onBackpressureBuffer` can absorb mismatches in a buffer; if the buffer fills, an overflow policy is still required. Do not set an unbounded buffer just to avoid errors, as backlog can still grow until memory runs out.

## 11. Prefetch and Queues Between Operators

Prefetch is the number of elements an operator requests ahead of time from upstream so data is ready when downstream needs it. Prefetch reduces wait latency and improves throughput, at the cost of memory.

Example:

~~~text
Source
  |
  v
publishOn(queue capacity / prefetch)
  |
  v
Slow consumer
~~~

If prefetch is too small, consumers may frequently stall waiting for data. If too large, many elements sit in queues, increasing memory footprint and latency.

Total pipeline memory depends on:

- Number of async boundaries.
- Number of subscribers.
- Prefetch of each operator.
- Average size per element.
- Number of elements processed concurrently.
- Internal queues of clients, drivers, and brokers.

Inspecting a single operator's queue is insufficient to know total backlog.

## 12. Policies When Downstream Cannot Keep Up

When backpressure cannot propagate to the source, or queues hit their limits, the system must choose a policy:

| Policy | Behavior | Suitable when |
|---|---|---|
| Buffer | Holds data waiting for consumer | Short bursts, bounded memory |
| Drop latest | Discards newly arriving elements when full | Newer data is less important than already queued data |
| Drop oldest | Discards older elements to retain new data | Preferring near-current state |
| Latest | Retains only the single newest value | Telemetry or UI needing only latest state |
| Error | Signals error when capacity is exceeded | Silent data loss is unacceptable |
| Block | Blocks producer until space frees up | Producer can wait and blocking is safe |
| Reject/load shed | Rejects new work | Protecting system from overload |

No single policy suits all data types. Payment events cannot be arbitrarily dropped; temperature telemetry might need only the latest value; debug logs might tolerate dropping under overload with alerts.

The policy must be documented in the stream contract, including maximum sizes, wait times, overflow signals, and how dropped items are observed.

## 13. Bounded Queues vs. Unbounded Queues

An unbounded queue can accept data until the system exhausts resources. It converts overload into memory growth.

A bounded queue has a defined capacity:

~~~java
BlockingQueue<Event> queue = new ArrayBlockingQueue<>(10_000);
~~~

When the queue is full, `offer` can return `false`; `put` blocks until space is available; `add` can throw an exception. Which method is called defines the overload semantics.

Example non-blocking producer:

~~~java
if (!queue.offer(event)) {
    rejectedCounter.increment();
    reject(event);
}
~~~

Example blocking producer:

~~~java
queue.put(event);
~~~

`put` creates local backpressure by blocking the producer thread. However, if that thread holds a lock, an event loop, or a resource needed for the consumer to make progress, the system can deadlock or suffer severe throughput degradation.

Bounded queues protect memory, forcing the application to decide explicitly what happens when full: block, reject, drop, persist, or retry.

## 14. Estimating Queue Capacity

Capacity should not be picked arbitrarily. You can estimate it from arrival rate, burst duration, and element size.

If a producer adds backlog at net rate `r` (elements/second) over burst duration `t`:

\[
Backlog \approx r \times t
\]

For example, the producer spikes to 12,000 events/s for 10 seconds while the consumer still processes 8,000 events/s:

\[
(12,000 - 8,000) \times 10 = 40,000
\]

The queue needs room for about 40,000 extra events to absorb this burst, assuming steady rates over 10 seconds and an uninterrupted consumer.

If an average event is 1.5 KB, raw payload is roughly 60 MB. Real memory must also include object overhead, references, queue structures, metadata, and copies.

Larger capacity absorbs longer bursts but increases memory usage and queueing latency. Smaller capacity lowers memory usage but may reject earlier. Choose based on SLOs, burst profiles, and resource budgets.

## 15. Queueing Theory and Little's Law

Little's Law relates average items in a system, arrival rate, and residence time:

\[
L = \lambda W
\]

Where:

- `L`: average number of items in the system or queue, depending on measurement boundaries.
- `λ`: average throughput/arrival rate (items per second).
- `W`: average time an item spends in the system (seconds).

For example, a system processes 2,000 events/s and each event remains in the pipeline for an average of 0.25 seconds:

\[
L = 2,000 \times 0.25 = 500
\]

On average, roughly 500 events are inside the measured system boundary.

Little's Law applies to stable systems with consistent measurement boundaries. It does not by itself tell you safe capacity or tail latency. When arrival rate exceeds service rate over a sustained period, the system is no longer stable and backlog grows continuously.

## 16. Arrival Rate, Service Rate, and Utilization

Let:

- `λ` be arrival rate: rate of incoming items.
- `μ` be service rate: rate at which the consumer processes items.
- `ρ` be utilization: load ratio relative to service capacity, in the simple model `λ/μ`.

~~~text
If λ < μ: backlog can drain after a burst.
If λ = μ: no spare capacity remains to clear backlog.
If λ > μ: backlog grows unless throttled or load is shed.
~~~

Example:

| Arrival `λ` | Service `μ` | Observation |
|---:|---:|---|
| 600/s | 1,000/s | Spare capacity available |
| 900/s | 1,000/s | Near limit, sensitive to bursts |
| 1,000/s | 1,000/s | No stable headroom to drain backlog |
| 1,200/s | 1,000/s | Backlog grows by 200/s on average |

In multi-worker systems, `μ` depends on parallelism, work distribution, locks, I/O, and skew. Adding workers does not guarantee linear throughput scaling.

## 17. Backpressure and Rate Limiting

Rate limiting caps the number of requests or events allowed through per time interval, such as 500 requests/second. Backpressure reflects current intake capacity and can change dynamically with backlog or demand.

| Backpressure | Rate limiting |
|---|---|
| Responds to downstream demand/capacity | Enforces a quota or maximum rate |
| Can vary with consumer health | Typically based on policies, tokens, or time windows |
| Can propagate backward through a pipeline | Typically placed at ingress or API boundaries |
| Goal is preventing downstream overload | Goal is rate control or fair usage |

The two mechanisms complement each other. A rate limiter can cap peak ingress traffic; backpressure continues regulating according to the actual capacity of each stage.

## 18. Batching and Backpressure

Batching groups multiple elements into a single unit of work:

~~~text
Events: e1 e2 e3 e4 e5 e6 ...
          |
          v
       Batch(100)
          |
          v
       Database
~~~

Batching can boost throughput by reducing per-request or per-transaction overhead. However, larger batches:

- Increase memory for the accumulating batch.
- Increase wait time to fill a batch.
- Increase retry size if a batch fails.
- Increase latency for the first element in the batch.

Bound both element count and wait time:

- Flush when the batch reaches `N` elements.
- Or flush when the timer hits `T`.
- Keep at most `K` batches in-flight.
- When downstream slows down, reduce in-flight batches or stop pulling new batches.

Batching does not replace backpressure. A system with large batches and an unbounded number of in-flight batches can still exhaust memory.

## 19. Fan-Out: One Producer, Many Subscribers

When a stream emits to multiple subscribers, each subscriber may run at a different speed:

~~~text
                 +--> Fast consumer
Producer --> Fan-out
                 +--> Slow consumer
                 +--> Analytics sink
~~~

A slow subscriber can affect other subscribers if they share a queue or if the publisher emits only at the minimum demand. Some systems maintain separate buffers per subscriber; this isolates speeds but increases total memory.

Options:

- Whole fan-out backpressure: producer is limited by the slowest consumer.
- Separate buffers: each consumer has its own queue and overflow policy.
- Drop for non-critical subscribers: keep producer running for other subscribers.
- Split topics/consumer groups or use independent pipelines.
- Persist to a broker so consumers read at their own offsets.

Policy must align with data semantics. If one consumer is an audit ledger, silent drops are unacceptable. If another consumer only updates a dashboard, latest-value or sampling may suffice.

## 20. Cancellation and Resource Cleanup

A subscriber can call `cancel()` when it no longer cares about the stream. Cancellation should propagate upstream so it stops emitting or halts cancellable work.

A pipeline must define:

- Upon cancellation, are queued items processed or discarded?
- Can running async tasks be cancelled?
- When are connections, cursors, and file handles closed?
- Are pending retries stopped?
- Do other subscribers continue receiving data?
- Is the cancel signal idempotent?

Not every running operation can stop immediately. A database query or remote call may require dedicated timeout/cancel APIs. Cancellation should release resources within a bounded time and prevent orphaned tasks from continuing to generate load.

## 21. Timeouts, Deadlines, and Retries

Backpressure can keep an item waiting in a queue for a long time. Without time bounds, stale data might be processed after it is no longer valuable.

Distinguish:

- **Timeout:** a time limit for an operation or stage.
- **Deadline:** an absolute point in time by which work must complete.
- **Queue wait limit:** maximum time an item may wait before processing.
- **Retry policy:** how failures are retried.

Retries can worsen overload if failures happen because downstream is busy. Use exponential backoff, jitter, retry budgets, and attempt limits. Avoid immediate infinite retries because each retry adds extra load.

When a message exceeds its deadline, the system can drop, dead-letter, persist for later processing, or return an error depending on business requirements. For payments and transactions, ensure idempotency and avoid losing processing state.

## 22. Backpressure in Message Brokers

With brokers like Kafka or similar queue systems, consumers usually control read volume via polling, fetch sizes, in-flight record counts, and offset commits.

A slow consumer can:

- Reduce poll frequency or pause partitions.
- Limit the number of in-flight records.
- Commit offsets only after processing finishes per desired semantics.
- Scale out the consumer group if partitions and workload allow.
- Let backlog reside on the broker rather than pulling everything into consumer heap.

Brokers are more durable buffers than in-memory queues, yet still have limits on retention, disk, throughput, and partitions. Consumer backpressure does not eliminate broker capacity limits.

Committing offsets before processing completes risks losing message replay on failure. Committing after processing requires handling duplicates on retry. Backpressure and delivery semantics (at-most-once, at-least-once, exactly-once within supported scope) are related yet distinct concerns.

## 23. Backpressure in Networking and TCP

TCP provides flow control at the transport layer. The receiver advertises a receive window so the sender does not exceed what the receiver's TCP buffer can accept. Congestion control adjusts sending rate based on network conditions.

These mechanisms share ideas with backpressure, yet do not replace application-layer flow control:

- TCP protects buffers and byte streams between two endpoints.
- An application can read sockets quickly and push decoded messages into an unbounded internal queue.
- Business consumers can be slow even while the TCP receiver accepts bytes normally.
- A large message can be decoded and consume significant memory after passing TCP flow control.

Therefore, bound application-layer queues, in-flight requests, and async tasks, even when TCP already provides flow control.

## 24. Observing Backpressure in Production

Backpressure needs metrics to distinguish normal high load from overload:

| Metric | Meaning |
|---|---|
| Arrival rate | Incoming elements per second |
| Processing rate | Completed elements per second |
| Queue depth | Number of waiting elements |
| Queue capacity usage | Percentage of capacity used |
| Queue wait time | Time elements wait before processing |
| In-flight count | Number of tasks currently executing |
| Demand/request count | Remaining subscription demand if exposed by runtime |
| Dropped/rejected count | Number of dropped or rejected elements |
| Overflow/error count | Number of queue-full or stream error events |
| Cancellation count | Number of cancelled subscriptions/tasks |
| Retry count | Number of retry attempts |

Alert on both queue depth and queue wait time. A queue may not be full yet while wait time already violates SLOs. Conversely, a queue spiking during a brief burst may not be an incident if it drains afterward.

Tag metrics with stage, tenant, or consumer group appropriately. Avoid high-cardinality labels like per-event or arbitrary IDs.

## 25. Example Bounded Pipeline Design

Suppose a service ingests telemetry and writes to a database:

~~~text
HTTP ingest
   |
   v
Rate limiter: max 5,000/s
   |
   v
Bounded queue: 20,000 events
   |
   v
Batcher: max 500 events or 100 ms
   |
   v
DB workers: concurrency 8
   |
   v
Database
~~~

Pipeline contract:

- Rate limiter protects ingress.
- Queue absorbs short bursts with fixed capacity.
- When the queue is full, requests are rejected or retried per the defined HTTP protocol.
- Batcher caps batch size and wait duration.
- DB workers have fixed concurrency to avoid opening too many transactions.
- Timeouts and retries have budgets.
- Queue depth, wait time, rejected events, and processing rate are monitored.

This configuration is illustrative, not recommended numbers for every system. Capacities must be calculated from traffic profiles, event sizes, SLOs, and database capacity.

## 26. Common Anti-Patterns

| Anti-pattern | Consequence | How to improve |
|---|---|---|
| Unbounded queues | Heap grows until resources are exhausted | Use bounded queues and overflow policies |
| `request(Long.MAX_VALUE)` on every subscriber | Loses demand throttling | Request by capacity or batch |
| Adding huge buffers to hide overload | Increases latency and memory | Throttle upstream, load shed, or scale |
| Unbounded async boundaries | Hidden backlog between operators | Set prefetch/queue bounds |
| Blocking event-loop threads | Other requests stall | Use non-blocking flow control or proper schedulers |
| Immediate retries | Amplifies overload | Backoff, jitter, and retry budgets |
| Unbounded in-flight work | Too many concurrent tasks | Semaphores/concurrency caps |
| Dropping data without metrics | Silent data loss hard to detect | Define semantics and observe drop counts |
| Shared fan-out queue without policy | Slow consumer stalls everyone | Isolate buffers or pipelines |
| Cancelling without cleanup | Orphaned tasks, connection leaks | Propagate cancellation and close resources |

## 27. Backpressure Design Process

1. **Measure arrival and processing rates:** identify arrival rate, service rate, and bursts.
2. **Define SLOs:** latency, throughput, durability, and acceptable data loss.
3. **Locate queue boundaries:** find all queues in operators, clients, brokers, and worker pools.
4. **Bound capacity:** choose queue sizes, prefetch, batch sizes, and concurrency.
5. **Select overflow policy:** block, reject, drop, latest, error, or persist.
6. **Propagate demand:** use request/poll/pause or suitable flow control mechanisms.
7. **Handle cancellation:** clean up queues, tasks, cursors, and connections.
8. **Set time bounds:** timeouts, deadlines, and retry budgets.
9. **Observe:** arrival/processing rates, queue depth, wait time, drops, and rejections.
10. **Test overload:** inject bursts, slow consumers, disconnected downstreams, and subscribers with mismatched speeds.
11. **Measure recovery:** verify queues drain after bursts and no hidden backlog remains.
12. **Review data semantics:** clarify which events may be dropped, persisted, retried, or must be processed once within system support boundaries.

## Key Takeaways

Backpressure throttles upstream emission based on downstream demand or capacity. Reactive Streams represents demand via `request(n)`; Java `Flow` provides corresponding interfaces since Java 9; Reactor propagates demand across operators while still having internal prefetch and queues. Buffers only absorb finite bursts, whereas unbounded queues convert overload into memory growth. When full, systems must enforce explicit policies such as block, reject, drop, latest, error, or persist. Combine finite capacities, concurrency limits, batching, timeouts, cancellation, and metrics. Use Little's Law together with arrival/service rates to understand backlog and latency, then test with bursts and slow consumers. A stable pipeline controls waiting data, in-flight data, and new work allowed to enter.
