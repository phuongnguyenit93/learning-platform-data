# Emission and Processing Rate Mismatch Leading to Overload

In **REACTIVE_PROGRAMMING**, we process data emitted over time through asynchronous streams, the `Publisher–Subscriber` contract, and types such as `Mono` and `Flux`. A critical problem in streaming systems is that the data source emission rate can exceed the consumer's processing rate. Without throttling, unprocessed elements accumulate in queues, increasing latency and consuming memory until the system becomes overloaded.

Reactive Streams introduces the **backpressure** mechanism so that a Subscriber can signal its demand for receiving data, helping components coordinate according to processing capacity. However, to choose the right strategy, we must first understand how rate mismatches arise, when queues grow, and why merely adding a buffer cannot solve a sustained overload.

## 1. Producers and consumers with different rates

In a pipeline, the producer generates or reads data and emits it downstream. The consumer receives the data and performs work such as validation, transformation, writing to a database, or calling another service.

The two rates are typically measured in elements per unit of time:

- **Emission rate (arrival rate, λ):** the number of elements arriving at the pipeline per second.
- **Processing rate (service rate, μ):** the number of elements the consumer completes per second.

For example, a service receives 50,000 events per second but can only write 5,000 events per second. In that case, if both rates remain constant and there is no load-shedding mechanism, the backlog of unprocessed events grows by about 45,000 elements per second.

```text
Producer: 50,000 events/second
             |
             v
       +-------------+
       |    Queue    |  <--- backlog grows by 45,000 events/second
       +-------------+
             |
             v
Consumer: 5,000 events/second
```

A queue helps absorb a mismatch for a period of time. It does not make the consumer process faster. If the emission rate continues to exceed the processing rate, the queue will keep growing until it reaches a limit or exhausts available resources.

## 2. When does a queue grow and when is a system stable?

You can use the difference between the arrival rate and the service rate to estimate the backlog trend:

\[
\text{Backlog growth rate} \approx \lambda - \mu
\]

This is a simplified model when the producer and consumer maintain relatively steady rates, without accounting for retries, batching, drops, or multiple queue layers.

| Rate relationship | Queue behavior | Meaning |
|---|---|---|
| \(\lambda < \mu\) | Likely to drain when a backlog exists | The consumer has greater capacity than the average incoming load |
| \(\lambda = \mu\) | No headroom to drain backlog | The system is very sensitive to bursts and fluctuations |
| \(\lambda > \mu\) sustained | Backlog grows continuously | The system risks overload without throttling or dropping data |

For example, with \(\lambda = 50{,}000\) and \(\mu = 5{,}000\) elements/second:

\[
50{,}000 - 5{,}000 = 45{,}000\text{ elements/second}
\]

After 10 seconds, the backlog grows by approximately:

\[
45{,}000 \times 10 = 450{,}000\text{ elements}
\]

If each element occupies an average of 2 KB in memory (counting only the estimated payload, excluding object and queue overhead), this backlog alone requires about 900 MB. Actual size may be higher due to object headers, references, queue structures, and auxiliary data.

In practice, arrival rates fluctuate over time. A short spike can be absorbed if the consumer later has spare capacity to drain the backlog. However, if the average load over a long period exceeds processing capacity, the queue cannot stabilize on its own.

## 3. Overload is not just running out of memory

A growing backlog creates multiple interconnected effects:

1. **Increased memory usage:** waiting elements are held in queues, buffers, or live objects, increasing heap usage and garbage collection pressure.
2. **Increased latency:** an event waits longer before being processed. Even if the consumer is still working, the result may arrive after the point where it is still useful to the business.
3. **Cascading timeouts and retries:** downstream calls waiting too long may time out; retries generate additional work, pushing the load even higher.
4. **Exhaustion of auxiliary resources:** database connections, threads, sockets, or request quotas to external services can be tied up by pending work.
5. **System-wide degradation:** a slow consumer can slow down other pipelines sharing the same pools, queues, or dependencies.

For example, if each event requires a database connection and the application creates too many concurrent tasks, the system may exhaust the connection pool before the heap hits its limit. Therefore, monitoring CPU alone is not enough to conclude that a pipeline is safe.

## 4. Buffers absorb bursts but do not fix sustained capacity deficits

A buffer is a temporary storage area for data between a producer and a consumer. It is useful when the emission rate fluctuates or the consumer is temporarily busy. If there is a lull in load after a burst, the consumer can catch up on the backlog.

However, a buffer has finite capacity. If the arrival rate always exceeds the processing rate, the buffer capacity only determines when the system hits its threshold.

Suppose a buffer holds at most 100,000 elements and the backlog grows by 45,000 elements/second. Ignoring any initial backlog, the approximate time to fill is:

\[
\frac{100{,}000}{45{,}000} \approx 2.22\text{ seconds}
\]

When the buffer is full, the system needs an explicit policy: slow down the source, reject data, drop elements, retain only the latest element, persist data elsewhere, or emit an error. Without a policy, an application might continue growing memory by using an unbounded queue.

Unbounded buffers often cause failures to surface later and less predictably. They allow the backlog to grow with load instead of establishing a clear control boundary. For systems with finite resources, consider bounded capacity and how to handle full conditions.

## 5. Backpressure throttles via demand

Reactive Streams defines a contract for a Subscriber to signal how many elements it is ready to receive via `Subscription.request(n)`. The Publisher must honor the requested demand and must not emit `onNext` beyond the remaining demand.

```text
Subscriber                         Publisher
    |                                  |
    |------ subscribe(subscriber) ---->|
    |<--------- onSubscribe -----------|
    |                                  |
    |---------- request(20) ---------->|
    |<----------- onNext(1) -----------|
    |<----------- onNext(2) -----------|
    |                ...               |
    |<---------- onNext(20) -----------|
    |                                  |
    |--- done processing, request(20)->|
    |<---------- next batch -----------|
```

A Subscriber can request data in batches or one element at a time. When there is no new demand, the Publisher must not send more elements for that subscription. As a result, downstream demand can propagate backward through operators to upstream, creating a rate-coordination mechanism among components that support Reactive Streams.

Backpressure is a protocol for regulating the number of elements emitted, not a time-based rate limiter. `request(100)` permits up to 100 elements based on current demand; it does not mean only 100 elements may be emitted per second. To limit the rate over time, the application needs an additional rate-limiting or pacing policy.

Backpressure also does not guarantee that every external source can slow down. A callback from a device, socket, or API that does not support demand may continue producing data. In that case, the adapter must decide whether to buffer, drop, keep the latest, reject, or route the data to another storage system.

## 6. Distinguishing backpressure from overload-handling strategies

No single policy fits every kind of data. You must determine whether all data must be processed completely, whether ordering matters, whether data can be replayed from the source, and what maximum latency is acceptable.

| Strategy | How it works | Suitable when | Risks or trade-offs |
|---|---|---|---|
| Backpressure | Requests upstream to emit only according to demand | The source can honor demand | Cannot be applied directly to non-throttlable sources |
| Bounded buffer | Holds data within a predefined limit | Need to absorb short bursts | Requires an overflow policy when full |
| Drop | Discards elements when downstream cannot keep up | Secondary metrics or telemetry where sample loss is acceptable | Loses dropped events |
| Latest | Keeps only the newest element while downstream is slow | Current state matters more than intermediate history | Unsuitable if every event must be processed |
| Reject or fail | Rejects or signals an error when a threshold is exceeded | Need to protect resources and signal overload back | Producer must handle retries or rejections |
| Persist and process later | Writes data to a durable log/queue for the consumer to read gradually | Need to retain data and latency is acceptable | Requires managing storage capacity, retention, and replayability |
| Scale consumers | Increases parallel processing capacity | Work is partitionable and dependencies have spare capacity | May overload the database or downstream services |

Strategies can be combined. For example, a system can limit demand, use a bounded buffer to absorb minor fluctuations, and write data to a durable broker when all events must be retained.

## 7. Examples of backpressure and processing limits in Reactor

In Reactor, `Flux` and `Mono` implement the Reactive Streams contract. When operators are in a pipeline that supports backpressure, demand from the Subscriber propagates backward through the operator chain as managed by the implementation.

### Limiting upstream demand with `limitRate`

`limitRate` adjusts how Reactor splits downstream demand into smaller requests sent upstream:

```java
Flux<Integer> values = Flux.range(1, 1_000_000)
    .limitRate(100);

values.subscribe(this::process);
```

This operator is useful for controlling the batch size of demand requested from upstream. It is not a per-second rate limiter, nor does it guarantee that the processing time of `process` will decrease. If the consumer processes slowly, the pipeline still needs appropriate policies for time, concurrency, and resources.

### Limiting concurrent asynchronous tasks

When each element is mapped to an asynchronous task, the concurrency parameter of `flatMap` limits the number of inner Publishers subscribed to concurrently:

```java
Flux<Result> results = Flux.fromIterable(requests)
    .flatMap(this::callRemoteService, 8);
```

This example sets a limit of eight concurrent tasks. This is the concurrency limit of the `flatMap` stage, not a requests-per-second rate limit. If the external service has a time-based quota, a rate limiter is needed. Also note that each inner Publisher may have its own prefetch, so concurrency is not an exact measure of total bytes held in memory.

### Choosing a policy when the source cannot be throttled

For a hot source that cannot wait for demand, you can choose the behavior when downstream cannot keep up. For instance, if the data is purely observational and samples can be dropped:

```java
Flux<Metric> metrics = hotMetricSource()
    .onBackpressureDrop(metric ->
        log.warn("Drop metric because downstream is busy: {}", metric.name())
    );
```

If only the latest state is needed, consider:

```java
Flux<State> latestState = hotStateSource()
    .onBackpressureLatest();
```

These operators act as policies at the boundary between the source and downstream. They can help protect the consumer, at the cost of some elements not being processed. Do not use drop or latest for transactions, orders, or audit events if business rules require preserving every element.

When data must be retained, a bounded buffer can be used with an explicit behavior when full:

```java
Flux<Event> buffered = hotEventSource()
    .onBackpressureBuffer(1_000);
```

With this bounded configuration, when buffer capacity is exceeded, the pipeline can terminate with an overflow error according to the operator's policy. The application must handle the error and decide whether data can be replayed from the source or moved to durable storage. A bounded buffer protects memory better than an unbounded buffer, but it does not eliminate a processing capacity mismatch.

## 8. Capacity planning and setting thresholds

Before choosing a buffer size or concurrency level, measure real data. Some useful estimations include:

- **Backlog growth:** subtract the processing rate from the arrival rate in the same time unit.
- **Time to threshold:** divide available queue capacity by the expected backlog growth rate.
- **Backlog memory:** multiply the number of queued elements by the actual average size per element, then add data structure and object overhead.
- **Consumer capacity:** measure throughput when running against real dependencies or a production-like environment, not just the speed of an in-memory transformation function.

Little's Law describes the relationship between the average number of elements in a system \(L\), the average arrival rate \(\lambda\), and the average residence time \(W\):

\[
L = \lambda W
\]

Under steady-state conditions with quantities measured over the same scope, if the arrival rate is 2,000 elements/second and the average residence time is 0.5 seconds, the average number of elements in the system is approximately 1,000. As latency increases, the number of elements in the system also increases if throughput remains constant.

This is an observational and estimation relationship, not the sole method for calculating safe buffer capacity. You must also measure high-percentile latency, bursts, element sizes, retries, and dependency limits to set realistic thresholds.

## 9. Monitoring signs of overload

A pipeline may still be emitting data while already in a latent state of overload. Monitor at least the following:

- Element arrival rate and processing completion rate.
- Queue depth or number of pending elements at each buffered boundary.
- Age of the oldest queued element and end-to-end latency.
- Counts of drops, overflows, rejections, timeouts, and retries.
- Heap usage, garbage collection, active thread count, and concurrent task count.
- Connection pool health, quotas, and latency of downstream services.

A metric showing only total elements received does not indicate whether the pipeline is keeping up. Compare the arrival rate against the completion rate and track backlog over time. If a queue grows continuously, adding more buffer only delays hitting the limit.

## 10. Choosing a solution based on business requirements

Before modifying a pipeline, answer the following questions:

1. Does data arrive in short bursts, or is the average rate higher than consumer capacity over a long period?
2. Does the source support backpressure and can it slow down reading?
3. Must every element be processed in exact order?
4. Can samples be dropped or only the latest state kept?
5. How much memory is the buffer allowed to occupy at most, and what should happen when it is full?
6. Can the consumer be scaled without overloading downstream dependencies?
7. On rejection or error, can data be retried or replayed from the source?

For business events that must be preserved, prioritize demand throttling or durable storage followed by gradual processing; ensure retries, idempotency, and backlog monitoring are in place. For telemetry where sample loss is acceptable, drop or latest may be appropriate. For short traffic spikes, a bounded buffer can absorb bursts if the system has sufficient capacity to drain the backlog afterward.

Overload occurs when work arrives faster than it can be completed for a sustained duration. Reactive Streams provides the backpressure protocol for consumers to regulate demand; Reactor adds operators to limit demand, control concurrency, and choose boundary behavior at the source. Combining these mechanisms with bounded buffers, throughput measurement, and appropriate data policies enables a pipeline to stay within resource limits and respond predictably when load exceeds capacity.
