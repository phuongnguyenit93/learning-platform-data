# Bounded Queues, Traffic Throttling, and Load Shedding

A reactive system can ingest events faster than downstream services can process them. If every element is kept in an unbounded queue, the system may appear to run for a while, yet memory grows steadily, latency stretches, and resources eventually run out. When that happens, a brief load spike can escalate into a prolonged outage.

Reactive system design must explicitly define how much work is allowed to wait, the rate at which work enters, and how to behave once processing capacity is reached. Bounded queues, backpressure, concurrency limits, and load shedding are complementary tools. They help the system maintain resource bounds and provide predictable responses under overload.

This lesson belongs to the **Reactive Systems** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. This content focuses on organizing queues, throttling traffic, and shedding work when system capacity is insufficient.

## Why Must Queues Be Bounded?

Queues absorb temporary mismatches between arrival rate and processing rate. If the arrival rate stays below the processing rate for long enough, a queue can drain back to empty. If the arrival rate continuously exceeds the processing rate, waiting items accumulate until a resource limit is hit.

Suppose a service processes an average of 400 requests per second, but during a traffic burst it receives 500 requests per second. Every second, roughly 100 additional requests wait. A queue holding 2,000 requests fills up in about 20 seconds if the rate gap persists. A queue only delays the onset of overload; it does not increase the service's processing capacity.

An unbounded queue can cause:

- **Memory growth:** each queued item retains its payload, metadata, and references to related objects.
- **Latency growth:** requests sit in the queue for a long time before being processed.
- **Downstream resource exhaustion:** workers, connections, buffers, or transactions remain held longer.
- **Cascading effects:** one slow service inflates queues in callers, slowing down other services as well.
- **Processing stale work:** requests may expire before their turn arrives.

Queue bounds are part of the operational contract. When a queue is full, the system needs an explicit policy: slow down the source, reject new requests, drop droppable data, coalesce events, offload work to durable storage, or return a retryable error.

## Estimating Queue Size

Do not pick a queue size simply by trying a large number and watching whether the system runs out of memory. Start from latency budgets and processing capacity.

Little's Law describes the relationship among the average number of items in a system, completion rate, and residence time:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of work items in the system, including both in-processing and waiting items if measuring the whole system.
- \(\lambda\) is the average completion rate, measured in items per second in steady state.
- \(W\) is the average time a work item spends in the system.

When considering only the queue, use `Lq = λWq`: `Lq` is the average number of waiting items and `Wq` is the average wait time before processing begins. Do not plug queue wait time into the whole-system item calculation, because `L` and `W` in the formula above include active processing time as well.

If a service completes 400 requests per second and the target average queue wait time is around 2 seconds, the corresponding average queued count is roughly 800 under `Lq = λWq` in steady state. This is an initial estimate, not a hard maximum latency guarantee or mandatory buffer size. Bursty arrivals, processing-time distributions, payload sizes, and concurrent worker counts all affect actual behavior.

When choosing limits, evaluate together:

1. Normal arrival rate and burst arrival rate.
2. Sustained processing throughput of each tier.
3. Maximum queuing delay acceptable to the business.
4. Average memory footprint and large-payload cases.
5. Number of items processed concurrently outside the queue.
6. Request expiration time and the value of work once stale.

If item sizes vary widely, capping item count alone is insufficient to protect memory. You may also need byte limits, payload size caps, or rejection of oversized messages. Account for in-flight items, prefetch, and queues inside other operators; a 1,000-item queue does not mean the entire pipeline holds at most 1,000 items.

## Backpressure Regulates Demand, While Queues Hold Waiting Items

Reactive Streams defines a demand protocol: a Subscriber calls `request(n)` to ask the Publisher to emit at most the requested number of elements. A compliant Publisher will not emit `onNext` beyond remaining demand. Backpressure lets downstream throttle upstream emission rate when both ends support the protocol.

Queues solve a different problem: holding accepted items that cannot be processed immediately. Queues are useful for absorbing bursts or decoupling producers from consumers. If a queue is unbounded, it can mask an imbalance between upstream and downstream.

The two mechanisms typically work together:

- Backpressure reduces or delays upstream emission according to demand.
- A bounded queue absorbs a short-term burst of accepted work.
- When the queue reaches its limit, an overflow policy dictates the next step.

Not every source can be backpressured. For instance, device callbacks, push-configured message brokers, UI events, or UDP packets may keep arriving regardless of whether downstream is ready. At that boundary, the adapter must choose how to buffer, drop, coalesce, or signal an error. You cannot simply insert a `Flux` and assume an external producer will slow down automatically.

## Policies When a Queue Is Full

A bounded queue requires an overflow policy matched to data semantics:

| Policy | Behavior | Suitable Data |
|---|---|---|
| Backpressure / wait | Ask producer to slow down if the protocol supports it | Streams that can be throttled and must not lose items |
| Reject / error | Reject new items or terminate the stream with an error | Commands needing explicit confirmation when the system cannot accept more |
| Drop newest | Discard newly arriving items when the queue is full | Auxiliary events that can be dropped, where older queued items matter more |
| Drop oldest | Evict the oldest item to accept new data | Recent state updates where latest state matters more than queued history |
| Keep latest | Retain only the latest value | Sensor readings or current positions where old values go stale rapidly |
| Coalesce / aggregate | Merge multiple events into a single update | Counters, aggregated metrics, or mergeable state changes |
| Durable queue | Write work to a broker or durable store | Work that must run later even across process restarts |

No single policy fits all data types. Dropping an old location update may be acceptable; dropping a money transfer or order creation command is not. For critical commands, rejection must return an explicit response so the caller can retry with an idempotency key or route into another processing flow.

## Using Reactor Operators to Express Overflow Policies

Reactor provides backpressure operators for `Flux`. They are particularly useful at boundaries where a source can emit faster than downstream consumes:

~~~java
Flux<Reading> latestReadings = sensorEvents
    .onBackpressureLatest()
    .publishOn(processingScheduler);
~~~

`onBackpressureLatest()` retains the most recent value when downstream has no demand. This policy fits current sensor state when older samples lose value once a newer sample arrives. It is unsuitable for event streams where every item must be recorded.

If new items can be dropped when downstream is not ready:

~~~java
Flux<AuditHint> hints = incomingHints
    .onBackpressureDrop(dropped ->
        metrics.recordDroppedHint(dropped.type()));
~~~

The callback helps observe the count and type of dropped data. Do not drop data silently if item loss affects business correctness or diagnosability.

For data that must be retained within a finite buffer, a bounded buffer can be used:

~~~java
Flux<Command> commands = incomingCommands
    .onBackpressureBuffer(500);
~~~

When the buffer fills, the bounded overload emits an overflow error. The application must handle that error at the appropriate boundary and return a rejection response or trigger an overload policy. Do not switch to an unbounded buffer merely to avoid seeing errors.

If the data allows evicting the oldest item, Reactor supports an explicit overflow strategy:

~~~java
Flux<DashboardUpdate> dashboardUpdates = incomingUpdates
    .onBackpressureBuffer(
        100,
        dropped -> metrics.recordEvictedUpdate(),
        BufferOverflowStrategy.DROP_OLDEST
    );
~~~

`DROP_OLDEST` is appropriate only when newer updates supersede older ones. For commands or audit records that must be preserved, choose rejection or durable storage. These operators govern behavior at a boundary inside the Reactor pipeline; they do not automatically configure queue limits in a message broker, web server, driver, or source library. `onBackpressureBuffer`, `onBackpressureDrop`, and `onBackpressureLatest` may request unboundedly from upstream and then buffer or drop items themselves when downstream lacks demand. Thus, they act as boundary handling policies, not proof that an external producer has been slowed down. If the source supports demand and the goal is to throttle upstream, prefer letting demand propagate back or using appropriate request mechanisms.

## Throttling Concurrency of Asynchronous Work

Even when the input queue is bounded, a pipeline can still spawn too many concurrent downstream operations. `flatMap` lets you cap the number of active inner Publishers:

~~~java
Flux<ProcessedOrder> processedOrders = orderIds
    .flatMap(
        orderId -> orderService.process(orderId),
        32,
        1
    );
~~~

In this example:

- `32` caps the number of concurrently active inner Publishers.
- `1` is the prefetch per inner Publisher.
- Results are emitted as each inner Publisher completes; ordering across orders is not preserved.

Limiting concurrency protects downstream resources such as connection pools or HTTP services. Prefetch controls how many elements are pre-requested from each inner Publisher; it is not a cap on total pipeline memory. Other operators may still maintain their own queues and buffers.

If sequential processing preserving input order is required, use `concatMap`:

~~~java
Flux<ProcessedOrder> processedOrders = orderIds
    .concatMap(orderId -> orderService.process(orderId));
~~~

`concatMap` subscribes to the next inner Publisher only after the current one completes. This reduces concurrent work but can reduce throughput if each operation takes significant time.

Do not use high concurrency to mask a slow downstream service. Measure processing times and set limits based on the downstream service's actual capacity.

## limitRate and Rate Limiting Are Two Different Concepts

`limitRate(n)` splits downstream demand into smaller requests when requesting from upstream. It regulates pre-requested item batches and can dampen bursts at a boundary:

~~~java
Flux<Event> controlled = source
    .limitRate(64)
    .publishOn(workerScheduler);
~~~

`limitRate` is not a per-second rate limiter. It does not mean the system processes at most 64 items per second. It adjusts how requests are batched, while actual speed depends on the source, processing time, and downstream demand.

If a time-based cap is needed—for example, at most 100 requests per second to an external service—you need a time-window rate limiter or token bucket. You can use a rate-limiting library, gateway, or dedicated coordinator component. `delayElements` can slow emission in a simple pipeline, but it does not replace a full rate limiter when per-key quotas, burst allowances, multi-instance limit sharing, or retry coordination are required.

## Admission Control and Load Shedding

Admission control decides whether to accept incoming work before placing it in a queue or allocating resources. Load shedding discards work the system cannot process within defined bounds. Together, they enable failing fast instead of accepting every request and letting them wait until expiration.

A request may be rejected when:

- Active tasks have reached the limit.
- The queue is full.
- Remaining deadline is shorter than expected processing time.
- A dependency is overloaded or its circuit breaker is open.
- The request is low priority while the system needs to protect critical operations.

At the HTTP layer, for instance, the system can return `429 Too Many Requests` when a client exceeds quota or `503 Service Unavailable` when the service temporarily cannot accept more work. Responses should include appropriate retry guidance if the system can estimate when to try again. Do not instruct clients to retry immediately in a tight loop, as that can amplify overload.

For an event stream, stale updates can be discarded before entering resource-intensive work:

~~~java
Flux<Position> positions = incomingPositions
    .sample(Duration.ofMillis(100))
    .flatMap(position -> routeService.recalculate(position), 8);
~~~

`sample` retains periodic samples and drops intermediate elements. This can fit a location-tracking UI that only needs the latest update every 100 ms. It is unsuitable for a positioning log that must store every point or compute exact distance from every sample.

Load shedding must be grounded in business semantics. Auxiliary telemetry can be dropped or dashboard updates coalesced; critical writes, payments, or audit commands must not be arbitrarily discarded.

## In-Memory Queues vs. Durable Queues

In-memory queues suit absorbing short bursts and coordinating work within a process lifecycle. If the process stops or restarts, unprocessed items may be lost. Durable queues such as message brokers fit work that must survive deployments, restarts, or machine failures.

| Criterion | In-Memory Queue | Durable Queue |
|---|---|---|
| Latency | Typically low | Adds read/write and network overhead |
| Restart survival | Unprocessed items are lost without recovery mechanisms | Can retain messages across restarts |
| Resource bounds | Requires bounding process memory | Requires quotas, retention, and broker limits |
| Consumer coordination | Typically inside the application | Broker supports consumer groups or equivalent |
| Reprocessing | Must be designed by the application | Usually provides redelivery, offsets, or acknowledgements |

Offloading work to a broker does not make overload disappear. Brokers also need capacity limits, retention policies, consumer throughput, and backlog-growth policies. Track the age of the oldest message, backlog growth rate, and consumer processing speed.

## Measuring Overload Conditions

Measuring CPU and memory alone is insufficient to detect when queues are becoming a bottleneck. Track:

- **Queue depth:** number of waiting items.
- **Queue age:** age of the oldest item or wait time before processing.
- **Enqueue/dequeue rate:** rate at which work arrives and is consumed.
- **Active work:** number of concurrently executing operations.
- **Rejected/dropped count:** number of rejected requests or dropped items.
- **Processing latency:** processing duration at each tier.
- **Timeout and cancellation rate:** number of expired or canceled operations.
- **Resource saturation:** pending connection pool acquires, worker utilization, buffers, and memory.

Low queue depth does not always mean the system is healthy. A small queue holding items that have waited too long may already be violating deadlines. Conversely, a deep queue that drains rapidly within latency budgets may not yet be an incident. Combining depth with item age and backlog growth rate yields more accurate decisions.

For alerting, tie thresholds to capacity and SLAs. For example, alert when queue age exceeds the internal deadline or when enqueue rate persistently exceeds dequeue rate. Avoid alerting solely on a static queue depth without accounting for payload size and throughput.

## Testing Behavior Under Overload

Tests must verify overflow policies, not only happy-path behavior under low load. For non-demand-compliant sources or fast producers, test:

1. Buffer has space: items are retained and processed when downstream has demand.
2. Buffer is full: new items are rejected, dropped, or replaced according to the chosen policy.
3. Slow consumer: queue age grows yet stays within acceptable bounds.
4. Subscription canceled: unnecessary work is stopped or resources released as supported by the source.
5. Burst ends: dequeue rate exceeds enqueue rate and backlog drains back to normal.

Example verifying bounded-buffer overflow using `StepVerifier`:

~~~java
Flux<Integer> bounded = Flux.range(1, 10)
    .onBackpressureBuffer(2);

StepVerifier.create(bounded, 0)
    .expectErrorMatches(Exceptions::isOverflow)
    .verify();
~~~

`StepVerifier` starts with zero demand. The bounded buffer retains only a limited number of items; when the synchronous source emits beyond capacity, the pipeline terminates with an overflow error. Real-world tests should use the actual source type integrated into the system, because a demand-compliant source may wait instead of filling the buffer.

For drop or latest policies, explicitly verify which items are retained and record dropped counts. For admission control at HTTP or broker layers, integration tests are needed to verify rejection responses, quotas, `Retry-After` headers, and behavior under concurrent requests.

## Common Pitfalls

| Practice | Problem | Mitigation |
|---|---|---|
| Using unbounded buffers | Backlog can exhaust all memory | Enforce bounds and overflow policies |
| Increasing queue size to fix low throughput | Only delays filling up and increases latency | Increase processing capacity or reduce input load |
| Dropping all items under overload | Can lose commands or audit data | Choose policies based on data semantics |
| Assuming `limitRate(64)` means 64 items/sec | `limitRate` batches demand, not time quotas | Use a time-based rate limiter |
| Bounding queues without bounding concurrency | Too many active operations can still exhaust resources | Combine queue capacity and concurrency caps |
| Using `onBackpressureLatest` for business commands | Older commands may be replaced and never executed | Use rejection or a durable queue |
| Monitoring only queue depth | Misses items waiting too long | Track both queue age and throughput |
| Retrying immediately upon rejection | Adds load while the system is overloaded | Use backoff, jitter, and retry quotas |

## Design Principles

When designing queues and traffic-throttling policies, determine:

1. Does the source support backpressure or emit independently of demand?
2. May each item type be dropped, coalesced, or replaced?
3. Which latency, throughput, and memory budgets determine queue size?
4. What is the maximum concurrency at each tier?
5. When full, does the system wait, reject, drop, coalesce, or persist durably?
6. Does work remain valid after waiting long, or should it be discarded past its deadline?
7. How are queue depth, queue age, throughput, rejections, and resource saturation observed?
8. Do tests simulate bursts, slow consumers, overflow, and cancellation?

Bounded queues protect memory and latency; backpressure throttles demand; concurrency caps protect processing resources; admission control and load shedding reject work when the system can no longer accept more. By choosing policies aligned with data semantics and measuring both queue depth and queue age, a reactive system can maintain more predictable behavior during sudden load spikes.
