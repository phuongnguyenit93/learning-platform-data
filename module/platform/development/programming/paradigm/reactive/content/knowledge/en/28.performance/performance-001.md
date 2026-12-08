# Load Modeling Based on Arrival Rate and Processing Capacity

In the **Performance** chapter, this lesson explains how to describe the load of a reactive system using two fundamental quantities: the incoming rate of requests or events and the system's capacity to process them. When the arrival rate exceeds the service capacity for a sufficiently long period, the work backlog grows, queues lengthen, latency increases, and eventually the system can exhaust its resources.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guides learners to: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Therefore, a load model must connect the arrival rate to demand, concurrency, the capacity of databases and dependent services, as well as how a pipeline reacts when consumers are slow.

## 1. Two foundational quantities: arrival rate and service rate

Let:

- `λ` (*lambda*) be the average arrival rate: the number of requests or events entering the system per unit of time.
- `μ` (*mu*) be the service rate: the number of requests or events a component can process per unit of time when busy.
- `L` be the average number of work items in the system, including both items being processed and items waiting.
- `W` be the average time a work item spends in the system, including wait time and service time.

Units must be consistent. If the rate is measured in requests/second, service time should be converted to seconds/request. Do not compare requests/second with milliseconds without converting units first.

In a stable system, if the arrival rate is greater than processing capacity for an extended period (`λ > μ`), the backlog tends to grow. If `λ < μ`, the system has headroom to handle incoming load and drain queues after traffic spikes. The case where `λ` approaches `μ` also requires caution: even a small fluctuation in service time or arrival rate can cause queueing latency to rise sharply.

```mermaid
flowchart LR
    A["Arrival rate λ"] --> B["Queue / waiting work"]
    B --> C["Service capacity μ"]
    C --> D["Completed results"]
    B -. "Sustained λ > μ" .-> E["Growing backlog"]
    E --> F["Increasing latency and memory pressure"]
```

This is a general model. A real application typically has multiple sequential stages such as an HTTP server, service, connection pool, database, and external services. End-to-end capacity is limited by the tightest bottleneck stage, not solely by the application's thread count.

## 2. Estimating capacity from service time and concurrency

For a sequential worker, if the average service time is `S` seconds/request, the theoretical capacity is approximately:

$$
μ ≈ 1 / S
$$

If there are `C` independent tasks that can be processed concurrently and are not limited by shared resources, a simple estimate is:

$$
μ_max ≈ C / S
$$

For example, a service can hold at most 20 in-flight requests, and the average service time per request is 200 ms (0.2 seconds). A rough estimate is:

$$
μ ≈ 20 / 0.2 = 100 requests/second
$$

This is only a theoretical level assuming requests can run independently. If all 20 requests must use a database pool with only 5 connections, actual capacity may be limited by the pool. If each request calls an external API with a low quota, the external service can become the bottleneck.

Therefore, calculate capacity for each critical resource:

| Resource | Quantities to measure | Question |
|---|---|---|
| CPU | CPU time per request, CPU utilization | Are there enough CPU cycles to handle the load? |
| Scheduler | Worker count, queues, running tasks | Are too many tasks being created or waiting on the scheduler? |
| Connection pool | Connection count, connection hold time | How many requests can access the database concurrently? |
| Database | Query throughput, lock wait, query time | Can the database keep up with the query rate? |
| HTTP dependency | Quota, latency, concurrent requests | What limits does the external service have? |
| Memory | Heap, buffers, backlogged elements | Does the backlog cause memory usage to grow? |

Do not sum the capacities of sequential stages to deduce whole-system capacity. For a request that must pass through stages in sequence, end-to-end throughput is usually limited by the stage with the lowest capacity or the most heavily contended shared resource.

## 3. Using Little’s Law to relate load, time, and backlog

Little’s Law describes the relationship between the average number of work items in the system, the completion rate, and the average time in the system:

$$
L = λ × W
$$

Under steady-state conditions and measured over the same boundary, `L` is the average number of requests currently processing or waiting; `λ` is the average completion throughput; and `W` is the average time from entry to exit.

For example, an API completes an average of 80 requests/second and each request spends an average of 0.5 seconds in the system:

$$
L = 80 × 0.5 = 40 requests
$$

This means an average of about 40 requests are in the system at any time. They may be at the server, waiting for a connection, executing a query, or waiting on an external service.

If throughput remains 80 requests/second but the average time increases to 2 seconds:

$$
L = 80 × 2 = 160 requests
$$

The number of concurrently existing requests increases fourfold. For a system with many per-request buffers and objects, this can increase heap usage, connection usage, and garbage collection pressure.

Little’s Law does not directly predict p95 or p99 latency. It uses average values in a steady-state system; to evaluate the tail of the distribution, measure percentiles and analyze slow service cases.

## 4. Resource utilization and the near-saturation region

For a simple single-queue model, utilization can be defined as:

$$
ρ = λ / μ
$$

When `ρ < 1`, the service rate exceeds the arrival rate according to the model. As `ρ` approaches 1, spare capacity shrinks. The queue becomes sensitive to variance: a few slow requests can cause subsequent requests to wait much longer.

Consider an illustrative example for a pool with 8 connections. If each connection holds one request for 100 ms on average, the rough service capacity is about 80 requests/second. If incoming load is 40 requests/second, theoretical utilization is 50%. If load increases to 72 requests/second, utilization reaches 90%. At that point, little headroom remains to absorb slow queries, locks, or bursts.

Do not target operating near 100% of theoretical capacity. A system needs headroom for service time variance, background tasks, retries, and requests with varying costs. Appropriate headroom must be determined through realistic load testing and SLOs; there is no single fixed ratio suitable for every system.

## 5. Distinguishing arrival rate, throughput, and completion rate

Three quantities are often confused:

- **Offered load:** the volume of requests a client or load generator attempts to send into the system.
- **Throughput:** the volume of requests the system actually accepts or processes per unit of time; the measurement point must be clearly specified.
- **Completion rate:** the volume of requests that complete successfully per unit of time.

When the system saturates, offered load may continue rising while completion rate plateaus or drops. The difference between arrivals and completions causes queues or waiting requests to grow. If the system rejects requests early, accepted volume may be lower than offered load, but resources are better protected.

A dashboard showing only throughput can hide problems if you do not also monitor:

- Incoming request count and rejected request count.
- In-flight and waiting request counts.
- Successful and failed completion rates.
- Queue wait time and service time.
- p50, p95, and p99 latency.
- Retry rate, timeout rate, and cancellation rate.

When reading metrics, clearly identify the measurement point. Throughput at ingress does not necessarily equal database throughput or the number of successful responses returned to clients.

## 6. Load shapes over time: steady, ramp, burst, and soak

Real traffic is not always a constant rate. A test scenario should describe load shapes over time:

| Load type | Description | Purpose |
|---|---|---|
| Steady load | Constant arrival rate over a period | Measure capacity and latency under even load |
| Ramp-up | Gradually increasing arrival rate | Find the point where saturation begins |
| Burst | Sudden short-duration spike | Test peak absorption capability |
| Soak | Sustained load over a long period | Detect leaks, buffer buildup, and degradation over time |
| Spike-and-recovery | Sharp load increase followed by decrease | Check recovery time and queue draining capability |

For example, a ramp-up scenario might increase from 20 to 200 requests/second in steps, holding each step long enough to measure steady state. When p95 latency rises sharply, error rate climbs, or queues start growing continuously, it signals that a resource is approaching its limit.

Burst tests help verify buffers and backpressure. If a system accepts a burst larger than its service capacity without bounding queues, backlogged data can consume heap or off-heap memory. Soak tests help catch cases where each request retains only a small amount of resources, yet after many hours the total accumulation becomes significant.

## 7. Choosing open vs. closed workload models

Load testing tools typically support two ways of modeling clients:

- **Open workload model:** clients emit requests at a configured arrival rate, relatively independent of previous response times. This fits simulating external incoming traffic.
- **Closed workload model:** a fixed number of virtual users send a request, wait for the response, and then send the next request after a think time. When the server slows down, the request emission rate drops automatically.

The closed model is useful for simulating interactive user groups, but it can mask saturation: a slow server causes clients to send fewer requests, so offered load drops right when the system is struggling. The open model maintains the target arrival rate and reveals how the system behaves when it cannot keep up.

When using the open model, avoid building an underpowered generator and mistaking a lower actual emission rate for a server limit. Measure scheduled requests, actually sent requests, and requests arriving at the server. Also avoid *coordinated omission*: if a tool only measures latency when a request is sent after the previous one finishes, intervals where the server stalled may not be fully reflected.

No model replaces production traffic. Use anonymized data or request distribution statistics to construct workloads close to actual endpoint ratios, payloads, think times, and costs.

## 8. Arrival rate in reactive pipelines and backpressure

Reactive Streams provides a demand mechanism: a subscriber requests the number of elements it can accept using `request(n)`. A spec-compliant publisher does not emit more elements than the requested demand. This coordinates pace between producer and consumer within a backpressure-aware pipeline.

For example, a consumer processing events one by one:

```java
Flux<Event> processed =
    eventSource
        .limitRate(64)
        .concatMap(this::processEvent);
```

`concatMap` processes inner publishers sequentially. `limitRate(64)` adjusts how downstream requests data in demand batches, helping restrict how much demand is forwarded upstream at one time. It is not a limit of 64 events per second, nor is it a time-based rate limiter.

To allow a number of inner tasks to run concurrently, configure concurrency:

```java
Flux<Result> processed =
    eventSource.flatMap(
        this::processEvent,
        16,
        32
    );
```

In this example, at most 16 inner publishers are subscribed to concurrently; `prefetch` controls how many elements are requested in advance from each inner publisher according to the operator's semantics. Increasing concurrency can raise throughput when tasks are independent and resources have headroom, but it also increases concurrent requests to databases or external services.

Backpressure only protects pipeline segments that honor the protocol. An external source such as a broker, callback API, or push system may be unable to slow down according to subscriber demand. When integrating such sources, the adapter may have to buffer, drop, or reject data. Check the connector's actual policy and bound buffers at this boundary.

## 9. Bounded queues, buffers, and overload policies

When the arrival rate exceeds processing speed briefly, a queue can absorb the difference. However, a queue only delays when the load must be processed; it does not create additional service capacity.

If the average arrival rate is `λ`, the service rate is `μ`, and `λ > μ` over duration `t`, the backlog grows by approximately:

$$
ΔQ ≈ (λ − μ) × t
$$

For example, a source pushes 150 events/second and the consumer processes 100 events/second for 60 seconds. Without drops or other limits, the backlog grows by approximately:

$$
(150 − 100) × 60 = 3,000 events
$$

Once `λ` drops below `μ`, the consumer can drain the queue. If arrival rate stays above service rate, the queue grows until hitting a limit or exhausting resources.

With Reactor, avoid unbounded buffers on uncontrolled streams:

```java
Flux<Event> buffered =
    eventSource.onBackpressureBuffer(
        1_000,
        dropped -> log.warn("Buffer full, dropping event {}", dropped.id()),
        BufferOverflowStrategy.DROP_OLDEST
    );
```

This example sets a limit of 1,000 elements and chooses a policy to drop the oldest element when the buffer is full. Only use a drop policy if business semantics permit data loss and appropriate observability or recovery exists. For financial events or data requiring completeness, a durable queue, producer throttling, or request rejection may be necessary instead of dropping.

Overload policies should be chosen based on data semantics:

- **Buffer:** hold work within bounds; when full, have deterministic behavior.
- **Drop:** discard elements according to a documented rule; suited for loss-tolerant data such as some latest-state updates.
- **Reject:** refuse new work early, such as returning HTTP 429 or 503.
- **Throttle/rate limit:** restrict acceptance rate by quota or time window.
- **Durable queue:** persist work for later processing if the system needs durability across restarts.

Do not choose drop or reject solely to make latency charts look cleaner; the policy must match the contract with producers and consumers.

## 10. Modeling a request across multiple stages

A request can consume resources across multiple distinct stages. For example, an API receives an order, reads from the database, calls a pricing service, and writes the result. Each stage has its own capacity:

```text
HTTP ingress -> service -> DB pool -> pricing API -> response
```

Suppose:

- HTTP ingress can receive 500 requests/second.
- The DB pool has a capacity of 120 queries/second under the current workload.
- The pricing API has a quota of 80 requests/second.
- The service can orchestrate many requests, but cannot increase a dependency's quota.

Maximum end-to-end capacity cannot exceed the pricing API limit in this model; the 80 requests/second stage is the clearest limit. If the service sends requests to the pricing API at 120/second, queues or quota errors will appear at that stage even though the HTTP server still has capacity to accept more.

Pressure can be reduced by limiting concurrency to the pricing API, caching cacheable data, batching requests if the API supports batching, or rejecting/throttling traffic beyond budget. Measure each stage to locate the bottleneck rather than just increasing thread counts at ingress.

## 11. Turning a load model into a test plan

A load test plan should state assumptions and success criteria clearly before running:

| Model component | Example to record |
|---|---|
| Arrival rate | 50, 100, 150 requests/second |
| Endpoint distribution | 60% reads, 30% writes, 10% aggregate queries |
| Payload | Small, medium, and large sizes |
| Service time | Expected latency distribution of DB and dependencies |
| Concurrency | Active request count and each pool's limit |
| Duration | Warm-up, steady-state measurement, and soak durations |
| Burst | Peak level and sustained duration |
| SLO | p95/p99 latency, error rate, and minimum throughput |
| Resource budget | CPU, heap, connections, queues, and threads |
| Recovery | Time to drain queues after load drops |

A practical test sequence might include:

1. Run low load to verify functionality and measure baseline.
2. Increase arrival rate step by step to find where latency/errors start climbing.
3. Hold load at target level to check stability.
4. Inject a short burst to test queues and backpressure.
5. Run a soak test to observe heap, connections, and queues over time.
6. Reduce load and measure recovery time.
7. Repeat when changing concurrency, pool size, or buffers to isolate impact.

Keep the same workload when comparing two versions. If you change both code and endpoint ratios or payloads simultaneously, it becomes hard to pinpoint what caused improvements or regressions.

## 12. Example calculation for a load target

An API is expected to receive 90 requests/second. A database stage has 12 connections; each query holds a connection for 100 ms on average. Estimated theoretical pool capacity:

$$
μ_pool ≈ 12 / 0.1 = 120 queries/second
$$

If each request makes exactly one query and no other queries share the pool, the target load corresponds to an approximate utilization of:

$$
ρ ≈ 90 / 120 = 0.75
$$

This is an initial estimate, not a guarantee that the database will achieve 120 queries/second. Complex queries, locks, long transactions, query count per request, and load from other services all alter actual capacity.

If each request executes two queries on average, the required query rate is about 180 queries/second. In that case, the pool under initial assumptions cannot meet the target. Options may include optimizing query count, shortening connection hold time, batching, adjusting pool size after checking the database, or reducing accepted arrival rate.

Verify with load tests and database metrics. Do not increase pool size mechanically: too many concurrent connections can cause CPU, memory, lock, and scheduler contention in the database, lowering overall capacity.

## 13. Common mistakes in load modeling

- **Measuring only requests/second.** You also need service time, latency, concurrency, and waiting work count.
- **Equating arrival rate with throughput.** Under saturation, arrivals can exceed completions.
- **Assuming higher concurrency scales capacity linearly.** Databases, CPU, quotas, and locks can become limits.
- **Using averages in place of percentiles.** Mean latency fails to reflect tail latency.
- **Assuming queues solve overload.** Queues only absorb temporary differences; unbounded queues can exhaust memory.
- **Confusing `limitRate` with a rate limiter.** `limitRate` shapes demand, not a per-second quota.
- **Increasing `flatMap` concurrency without checking dependencies.** Doing so can overload pools or external services.
- **Assuming backpressure applies to every source.** Some push sources must buffer, drop, or reject when downstream is slow.
- **Using only a closed workload model.** When the server slows, clients can throttle themselves and mask the saturation point.
- **Failing to check recovery time.** Queues can remain backlogged long after a burst ends.
- **Ignoring retry amplification.** Retries increase actual request rates to dependencies and can create overload loops.

## 14. Practice exercise

An order-event processing API targets 120 requests/second. Each request requires one database query and one call to a pricing service. The database pool has 10 connections with an average hold time of 80 ms; the pricing service is limited to 100 requests/second with an average response time of 150 ms.

Model the system and answer:

1. Estimate the theoretical capacity of the database pool assuming each request uses one connection for 80 ms.
2. Identify which stage has lower capacity between the database and the pricing service.
3. Calculate the approximate utilization of each stage at an arrival rate of 120 requests/second.
4. Predict what happens to latency and queues if the API continues receiving 120 requests/second over a long period.
5. Choose an appropriate concurrency limit for the pricing call and explain its impact on throughput.
6. If the event source pushes faster than the consumer, choose between bounded buffer, drop, reject, or durable queue based on data requirements.
7. Design ramp-up, burst, steady, and soak tests; list the metrics to observe.
8. Explain why increasing threads or `flatMap` concurrency alone does not solve the pricing service's 100 requests/second quota.

Use Little’s Law to estimate the average number of requests in the system when throughput is 80 requests/second and average time in the system is 0.6 seconds. Then compare the result when time increases to 1.5 seconds while throughput stays unchanged.

A useful load model must clearly specify where requests come from, which resources they traverse, how much each stage can serve, where waiting work is held, and what the system does when load exceeds capacity.
