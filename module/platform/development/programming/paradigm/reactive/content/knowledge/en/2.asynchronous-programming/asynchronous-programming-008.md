# Asynchronous Programming

## Latency, Throughput, and Responsiveness Under Load

In the **REACTIVE_PROGRAMMING** module, we build reactive thinking around asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; we practice with `Mono`, `Flux`, composition operators, schedulers, error handling, and pipeline testing. To design these pipelines for stability, we need to understand how a system behaves as incoming event rates rise. Three key metrics to monitor are **latency**, **throughput**, and **responsiveness**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish latency, throughput, and responsiveness as load changes.
- Read p50, p95, and p99 percentiles and recognize rising tail latency.
- Apply Little's Law to relate in-flight work, throughput, and response time.
- Explain why growing queues slow a system down even when individual processing steps remain unchanged.
- Choose ways to bound concurrency, regulate demand, and handle overload in a Reactor pipeline.
- Design load tests and read sufficient metrics to locate bottlenecks.

## 1. Three Quantities Describing Performance

The three quantities are interrelated yet answer different questions.

| Quantity | Question | Common Measurement |
|---|---|---|
| Latency | How long does one request or event take to produce a result? | milliseconds, seconds; p50, p95, p99 |
| Throughput | How much work does the system complete per unit of time? | requests/sec, events/sec, records/sec |
| Responsiveness | Does the system continue responding within defined time and error bounds as load changes? | Latency SLOs, success rate, timeouts, rejection rate |

### Latency

Latency is the time elapsed from a defined start point until the system produces the corresponding outcome. For an API, we usually measure from when a request arrives at the service boundary until the response finishes sending. For an event pipeline, it may be measured from when an event arrives until its processed result is emitted or durably persisted.

End-to-end latency typically comprises multiple parts:

- Queue wait time before processing begins.
- Application logic execution time.
- Time waiting on I/O, connections, or responses from dependent services.
- Data transfer time and handoffs across schedulers.

Use the same measurement boundary when comparing runs. If one measurement starts at the gateway and another starts inside the service, the numbers cannot be compared directly.

Do not look only at average latency. For example, p95 = 250 ms means 95% of samples have latency at or below 250 ms; the remaining 5% are slower. p99 highlights the slowest group of requests. A system averaging 80 ms while p99 reaches 3 seconds can still deliver a poor experience for a segment of users.

- **p50 (median):** describes the midpoint of the latency distribution.
- **p95:** shows the delay experienced by the slowest ~5% of requests.
- **p99:** sensitive to rare latency spikes, helpful when tracking tail latency.

Percentiles must be computed from histograms or sufficiently large sample sets over an appropriate time window. Never average per-host p95 values to infer a system-wide p95.

### Throughput

Throughput is the number of completed work units per unit of time. For an API, the unit may be successful responses per second; for a consumer, processed and acknowledged events per second.

Distinguish among:

- **Offered load:** rate at which the source submits work.
- **Accepted load:** rate at which the system accepts work.
- **Completed throughput:** rate at which work finishes.
- **Successful throughput:** rate at which work finishes successfully.

While spare capacity remains, completed throughput usually scales with incoming load. Once a resource hits its limit, throughput may plateau even as offered load climbs. The excess typically accumulates in queues, timeouts, or rejection errors.

### Responsiveness

Responsiveness reflects whether a system can accept, process, and respond within committed time limits. It is not merely peak speed. A service can achieve high throughput yet lack responsiveness if many requests wait too long or time out frequently.

An illustrative SLO might state: 99% of read requests complete within 500 ms over a 10-minute window, with error rate below a chosen threshold. Concrete targets must reflect product needs and domain characteristics.

## 2. What Happens When Load Increases?

A request typically traverses several components: ingress receivers, queues, workers, schedulers, connection pools, and downstream dependencies. Each component has finite capacity. Bottlenecks can be CPU, memory, connection counts, external service limits, lock contention, or a scheduler occupied by blocking tasks.

At low load, most requests are processed right away so queues stay short. As arrival rate approaches processing capacity, wait time begins rising rapidly. Once the bottleneck saturates, additional requests usually lengthen queues rather than increasing completed work.

For example, suppose a consumer steadily handles about 200 events per second. If the source sends 150 events/s, the consumer keeps up. If the source rises to 300 events/s while processing capacity remains 200, roughly 100 events/s accumulate or must be rejected. If a queue holds at most 1,000 events, it fills in roughly 10 seconds under this simplified model. The system then needs a clear policy: slow the source, reject early, drop events per business rules, or spill work to durable storage.

Queues do not increase processing capacity. They only absorb temporary mismatches between arrival and processing rates. Unbounded queues can expand the heap, lengthen GC pauses, and push latency high enough that requests expire before being processed.

## 3. Little's Law: Relating In-Flight Load and Latency

In a stable system, Little's Law describes the relationship:

\[
L = \lambda \times W
\]

Where:

- \(L\) is the average number of work items in the system, including both items being processed and items waiting.
- \(\lambda\) is the average throughput, in work items per second.
- \(W\) is the average time a work item spends in the system, in seconds.

For instance, a service completes an average of 200 requests per second and each request takes an average of 0.25 seconds from entry to exit:

\[
L = 200 \times 0.25 = 50
\]

Thus, an average of around 50 requests are inside the system. If throughput stays 200 requests/s while time in the system grows to 2 seconds, average in-flight requests rise to 400.

This explains why rising latency pulls more concurrent requests into the system, consuming extra memory and connections, which further increases latency. This feedback loop can lead to cascading overload.

Little's Law applies to stable systems and all quantities must share the same measurement boundary. When queues are growing steadily because input exceeds capacity, the system is not in steady state; do not apply this formula to claim maximum capacity.

## 4. How Backpressure Helps Reactive Pipelines Cope with Load

In Reactive Streams, the Subscriber expresses demand via `request(n)`. The Publisher emits at most the requested number of elements under the contract. Demand flows opposite to data flow, letting pressure from the consumer propagate back toward the producer.

~~~mermaid
flowchart LR
    P[Publisher] --> O[Pipeline operators]
    O --> S[Subscriber]
    S -. "request(n)" .-> O
    O -. "request(n)" .-> P
~~~

Backpressure helps components coordinate around actual demand, yet it does not create extra CPU, I/O, or connection capacity. Nor can it directly slow down a hot source that cannot pause. For such sources, adapters must choose explicit policies such as bounded buffering, dropping old/new items, keeping only the latest item, or failing on overflow.

Several Reactor operators play distinct roles:

- `limitRate(n)` splits upstream requests into controlled batch sizes. It regulates demand in chunks, not as a requests-per-second rate limiter.
- `flatMap(mapper, concurrency)` caps how many inner Publishers are subscribed to concurrently. This controls concurrent in-flight asynchronous operations.
- `concatMap(mapper)` processes inner Publishers sequentially, preserving order at the cost of lower throughput if each operation waits long on I/O.
- `flatMapSequential(mapper, concurrency)` runs inner Publishers concurrently while emitting results in source order; early completions may wait behind earlier items.
- Buffers must have bounds and overflow policies. Unbounded buffers merely delay when overload surfaces.

### Bounding Concurrency for Asynchronous Calls

Suppose each event must call a remote service where `remoteClient.call(event)` returns `Mono<Result>`. You can limit how many calls remain active simultaneously:

~~~java
Flux<Result> results = incomingEvents
    .flatMap(event ->
        remoteClient.call(event)
            .timeout(Duration.ofSeconds(2)),
        32
    )
    .doOnNext(metrics::recordSuccess)
    .doOnError(metrics::recordFailure);
~~~

In this example, `flatMap` allows at most 32 active inner Publishers concurrently. Timeout bounds wait time for each call. The pipeline is returned so the caller decides how to subscribe or compose it further.

The number 32 is merely illustrative. Setting it too low leaves resources underutilized and reduces throughput. Setting it too high can open too many concurrent connections, pressuring downstream dependencies or swelling in-flight queues. Choose limits based on load tests, connection pool caps, and downstream capacity.

If you need requests-per-second throttling, use a proper rate limiter at the ingress boundary. `limitRate` controls batched demand, while `flatMap` concurrency caps in-flight tasks; the two do not substitute for each other.

### Schedulers and the Impact of Blocking Tasks

A reactive pipeline can still slow down despite asynchronous APIs if a blocking section occupies threads needed by other signals. Blocking tasks should be isolated on a suitable scheduler, typically `Schedulers.boundedElastic()`, alongside resource bounds and I/O timeouts. Avoid shifting every step onto another scheduler out of habit: thread switching has overhead and does not make a slow downstream dependency faster.

## 5. Detecting and Handling Overload

When latency climbs, inspect both queues and resources rather than blindly raising thread counts or concurrency. Useful signals include:

| Category | Metrics to Observe | Signs Requiring Investigation |
|---|---|---|
| Traffic | offered, accepted, and completed requests/s | Input climbs while completions flatten |
| Latency | p50, p95, p99; queue wait time | p95/p99 grows faster than p50 |
| Concurrency | in-flight requests, active inner subscriptions | Active work climbs continuously |
| Queues | queue depth, age of oldest item | Queues grow or items wait past expiration |
| Resources | CPU, heap, GC, threads, connection pools | Any resource approaches saturation |
| Quality | error rate, timeouts, retries, dropped events | Retries or timeouts rise alongside load |

Several mitigations commonly work together:

1. **Bound queued and in-flight work.** Cap concurrency, buffers, and connection pools so the system never admits more work than it can manage.
2. **Enforce time-budget timeouts.** A request should not wait longer than its business deadline. Account for both queue wait time and downstream call time.
3. **Reject or shed load early.** Once thresholds are hit, controlled overload responses are usually better than queuing requests until all of them time out.
4. **Use bulkheads and circuit breakers where appropriate.** Isolate a slow dependency so it cannot exhaust resources for other flows.
5. **Limit retries.** Retries help with transient faults, yet aggressive retrying during overload multiplies traffic and worsens outages. Use backoff, jitter, and retry budgets.
6. **Set policies for unstoppable event sources.** Choose durable persistence, domain-valid dropping, or failing when buffers fill; record counts of dropped or rejected events.

No single concurrency number is optimal across every environment. Appropriate limits depend on I/O duration, payload size, connection counts, downstream capacity, and latency goals.

## 6. Performance Testing Under Load

A useful test must approximate how the system receives and processes work in production. Use realistic data, payload sizes, cache-hit ratios, downstream response latencies, and connection pool configurations matching the target environment.

Common test types:

- **Smoke test:** apply light load to verify the pipeline works and metrics record accurately.
- **Ramp-up test:** gradually raise request rate to observe where latency begins climbing steeply and throughput flattens.
- **Sustained/soak test:** hold steady load over a long period to uncover memory leaks, queue growth, or gradual degradation.
- **Spike test:** introduce sudden bursts to test shock absorption and recovery.
- **Stress test:** keep increasing load until the system misses its SLOs, revealing behavior at limits and overload policies.

Distinguish two load-generation styles:

- **Open-loop:** the load generator sends requests at a scheduled rate largely independent of response time. Suitable for testing whether the system meets a target arrival rate.
- **Closed-loop:** each virtual user waits for a response before sending the next request. When the system slows down, send rate drops automatically; results can hide the true load the system was supposed to sustain.

In each run, record send rate, completion rate, p50/p95/p99, error rate, active request count, queue depth, and resource usage. Test multiple concurrency levels and arrival rates, changing one variable at a time, and compare against SLOs. Do not record only peak throughput: operationally meaningful load is the level where response quality and success rate hold steady over time.

### Reading a Load Test Result

Suppose increasing load from 100 to 200 requests/s raises successful throughput proportionally while p95 stays nearly flat. Raising load further to 300 requests/s barely lifts throughput while p95 jumps from 180 ms to 1.4 s, queue depth climbs continuously, and timeouts appear. This shows the system has approached or exceeded the capacity of a component.

The next step is identifying the saturated component via metrics: is CPU full, is a connection pool exhausted, is a downstream service taking longer to reply, or is a scheduler blocked by blocking calls? Once the bottleneck is found, adjust concurrency bounds, cut unnecessary work, improve the dependency, or update admission policies. Re-run the same scenario to confirm p95/p99, throughput, and error rates improve together.

## 7. Common Misconceptions

- **High throughput means low latency:** false. A system can finish many requests per second while keeping a long queue that forces each request to wait a long time.
- **Raising concurrency always increases throughput:** true only while idle resources remain. Past saturation, higher concurrency increases contention, context switching, and in-flight requests.
- **Large buffers solve overload:** buffers only delay when capacity runs out. If arrival rate persistently exceeds processing rate, every finite buffer eventually fills.
- **Backpressure guarantees every source slows down:** true only when the source supports demand signaling. Hot sources or external systems without Reactive Streams support require dedicated adapter policies.
- **Average latency suffices to evaluate user experience:** averages hide a very slow tail. Track percentiles and the share of requests breaching thresholds.
- **Retries always improve success rate:** unbounded retries inject extra traffic right when the system is weakest.

## 8. Applied Exercise

A pipeline receives order events. Each event calls an inventory-check service and persists the result. During testing, the source emits 250 events/s; the consumer completes 180 events/s; queue depth climbs steadily; p99 rises from 400 ms to 5 seconds.

Answer the following:

1. By how many events per second do offered load and completed throughput differ?
2. Why does increasing buffer size only postpone the problem?
3. Which metrics would you inspect to determine whether the inventory service or the consumer is the bottleneck?
4. If using Reactor, how would you choose a concurrency limit for the inventory call and based on what evidence?
5. When the queue fills, which policies does an order workflow permit: durable storage, rejection, bounded retry, or dropping events? Why?
6. How would you design a ramp-up test to find the load level where p95/p99 still meet SLOs?

**Hint:** the gap between input and completions is 70 events/s. Start by determining the capacity and response time of the inventory-check service, observe queue depth alongside active calls, then test different concurrency bounds. Pick a buffer-full policy matching the business requirement not to lose orders.

## Conclusion

Latency tells how long each unit of work waits, throughput tells how much work the system completes, and responsiveness tells whether response quality holds as load changes. When building reactive pipelines, combine p95/p99 measurement, queue and resource observation, bounded concurrency, backpressure demand propagation where sources support it, and explicit overload policies. Repeated load tests using consistent measurement boundaries help tune `Mono`, `Flux`, schedulers, and concurrency from operational evidence.
