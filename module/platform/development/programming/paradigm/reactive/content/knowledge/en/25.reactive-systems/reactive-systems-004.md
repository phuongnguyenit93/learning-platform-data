# Limiting Ingress Load and Protecting Finite Resources

## Why Does a Reactive System Still Need Load Limiting?

A reactive system can handle many waiting I/O operations without holding a thread for each operation. That helps use resources efficiently, but it does not make resources infinite. CPU, heap, connection pools, the number of requests to dependent services, message queues, file descriptors, and bandwidth all have limits.

When the ingress rate exceeds processing capacity for a sufficiently long period, waiting work accumulates. Growing queues increase memory usage; prolonged wait times make requests prone to timing out; retries generate additional load; the slower a dependent service becomes, the more active work the system holds. Without protection mechanisms, a brief load spike can turn into prolonged overload.

In `REACTIVE_PROGRAMMING`, Reactive Streams and Reactor provide demand, `Mono`, `Flux`, throttling operators, and cancellation to coordinate pace between publisher and subscriber. These mechanisms are part of the solution, but a real-world system also needs ingress limits, concurrency, buffers, timeouts, and work-rejection policies. The goal is to keep the system within a region where it can serve stably, while responding clearly when demand exceeds capacity.

## Identifying Resources and Bottlenecks

Before choosing limits, identify which resources can be exhausted and where they are being held. An HTTP request can pass through multiple layers:

```mermaid
flowchart LR
    A["HTTP ingress"] --> B["Web handler"]
    B --> C["Reactive pipeline"]
    C --> D["HTTP / DB client pool"]
    D --> E["Dependent service or database"]
    C --> F["CPU scheduler"]
    C --> G["Buffer / queue"]
```

Each layer has its own limits. For example, WebFlux can accept thousands of connections waiting on I/O, but the database allows only a much smaller number of concurrent connections. If every request opens a query at the same time, the connection pool or the database will become a bottleneck. If all work is offloaded to `boundedElastic` without limiting the number of tasks, the scheduler's queue can also grow.

| Resource | Overload signs | Common protection mechanisms |
|---|---|---|
| CPU | CPU near saturation, run queue growing, p95/p99 increasing | Limit CPU concurrency, load distribution, early rejection |
| Heap | Frequent GC, increasing allocation, OOM risk | Bounded buffers, payload limits, batch processing |
| Database connection | Waiting to acquire connections, pool exhaustion, increasing query latency | Limit concurrent queries, timeouts, bulkhead |
| HTTP client connection | Pending acquires increasing, requests waiting long | In-flight limits, connection pool, and timeouts |
| Scheduler worker | Workers busy for long periods, task queue growing | Separate CPU/blocking work, limit tasks and queues |
| Message queue | Consumer lag increasing, prolonged backlog | Adjust prefetch, pause/resume, quotas, and load shedding |
| File descriptor/socket | Connection open errors, handle count increasing | Connection limits, timeouts, and cleanup |

Do not start by increasing thread pool or queue size. First, determine which resource is saturating, how long a request holds that resource, and which layer can reject or defer work.

## Ingress Rate, Processing Time, and Pending Work

A useful model for thinking about load is Little's Law:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of work items in the system, including both work being processed and work waiting.
- `λ` is the rate at which work enters the system, typically measured in requests per second.
- `W` is the average time a work item spends in the system.

For example, if the system receives an average of 100 requests/second and each request stays in the system for 0.2 seconds, the average number of active requests is approximately 20. If a slow dependency increases the time to 2 seconds while the ingress rate remains 100 requests/second, the average number of active requests can rise to around 200. The number of requests increases not necessarily because there are more users; longer wait times alone cause more resources to be held at the same time.

Little's Law describes steady state and does not replace benchmarking or capacity planning. However, it helps reveal that when latency increases, the number of in-flight work items and required memory also increase if the ingress rate stays constant. Therefore, concurrency and queue limits are necessary even when the application uses non-blocking I/O.

## Three Protection Layers That Must Work Together

A system that handles load well typically combines three layers:

1. **Admission control:** decides whether to accept new work or reject it right at the entry point. The goal is to prevent the number of accepted requests from exceeding the system's budget.
2. **Flow control and backpressure:** throttles the amount of data transmitted between publishers and subscribers inside the pipeline. The goal is to prevent the consumer from being forced to receive more elements than demanded.
3. **Load shedding and recovery:** when load exceeds limits or a dependency degrades, proactively drops, defers, rejects, or redirects part of the work; combines timeouts, cancellation, and circuit breakers to prevent cascading failures.

No layer completely replaces another. Backpressure within a `Flux` does not automatically limit the number of new HTTP requests accepted by the server. Admission control does not replace demand between operators. A rate limit does not guarantee that a running request will not hold a connection indefinitely. Limits must be placed at the right resource boundaries.

## Admission Control at the Entry Point

Admission control limits the number of requests or work items allowed to enter expensive processing paths. If serving capacity has reached the threshold, the application can return `503 Service Unavailable` or `429 Too Many Requests` instead of accepting more and letting all of them wait in memory.

A simple WebFlux filter example that limits the number of HTTP requests being processed in a single instance:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

@Component
final class IngressConcurrencyFilter implements WebFilter {
    private static final int MAX_ACTIVE_REQUESTS = 200;
    private final AtomicInteger activeRequests = new AtomicInteger();

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        if (activeRequests.incrementAndGet() > MAX_ACTIVE_REQUESTS) {
            activeRequests.decrementAndGet();
            exchange.getResponse().setStatusCode(HttpStatus.SERVICE_UNAVAILABLE);
            return exchange.getResponse().setComplete();
        }

        return Mono.defer(() -> chain.filter(exchange))
            .doFinally(signal -> activeRequests.decrementAndGet());
    }
}
```

The counter is incremented before passing the request into the chain. If the threshold is exceeded, the filter decrements the counter back and returns a rejection response. For an accepted request, `doFinally` decrements the counter when the request completes, errors, or is cancelled. `AtomicInteger` is used because multiple requests can pass through the filter concurrently.

This is an example of single-instance admission control, not a distributed rate limiter. When running multiple replicas, each replica has its own limit, and the total number of accepted requests can equal the limit multiplied by the number of replicas. For system-wide quotas, per-tenant quotas, or per-user limits, a gateway or coordinator with shared state is needed. In production, limits should also be separated by route or resource group so that lightweight endpoints are not blocked by very expensive endpoints.

Concurrency-based admission control differs from rate limiting. A concurrency limit restricts the number of requests active at the same time; a rate limit restricts the number of requests allowed to start within a time window. An API may need both: for example, at most 100 in-flight requests and at most 500 requests per second per tenant. When rejecting, return status codes and retry information that match the API contract; do not let clients retry immediately in a tight loop.

Rate limiters commonly use a fixed window, sliding window, or token bucket. A token bucket allows a certain amount of burst within the bucket capacity, after which the token replenishment rate determines the long-term average rate. This is useful when an API accepts short bursts while still needing to cap the average rate. For per-user or per-tenant quotas, the quota key must be tied to an authenticated identity; do not trust a client-supplied header if it has not been verified by the gateway.

## Limiting Concurrency of Sub-calls

In Reactor, `flatMap` has overloads that accept `concurrency` and `prefetch`. `concurrency` limits the number of inner publishers subscribed to concurrently within a single subscription; this is an important tool when each source element triggers an HTTP or database call.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<EnrichedOrder> enrich(Flux<Order> orders) {
    return orders.flatMap(
        order -> inventoryClient.findBySku(order.sku())
            .timeout(Duration.ofSeconds(2))
            .map(stock -> new EnrichedOrder(order, stock)),
        16,  // At most 16 active inner publishers in this subscription.
        1    // Small prefetch for each inner publisher.
    );
}
```

In the example, each order triggers an inventory call; `flatMap` limits the number of active branches to 16. `prefetch` adjusts the number of elements requested upfront from each inner publisher. The timeout helps free the branch if the dependent service does not respond within the allowed time.

This limit is scoped per subscription. If 50 HTTP requests run the pipeline above concurrently and each request can open 16 branches, the total number of inventory calls can exceed 16. To enforce an instance-wide or system-wide limit, you need to add a bulkhead, limit the HTTP client connection pool, use a rate limiter, or use a shared quota mechanism. Do not confuse `flatMap(..., 16)` with a global limit across all requests.

If output order must match input order, `flatMapSequential` with bounded concurrency can be considered. If only one sub-call should be active at a time, `concatMap` is a clearer choice, though it reduces throughput. Choose the operator based on ordering requirements and the target service's capacity.

## Backpressure Throttles Data Inside the Pipeline

Reactive Streams allows a subscriber to call `request(n)` to express the number of elements it is ready to receive. Demand flows backward from downstream to upstream; data flows from upstream to downstream. Reactor operators coordinate demand according to their own semantics.

`limitRate(highTide)` adjusts how upstream requests are made into smaller batches. It is useful when you want to avoid turning one large demand into a single huge request:

```java
Flux<Record> records = recordRepository.streamAll()
    .limitRate(64)
    .map(this::toRecordView);
```

`limitRate(64)` throttles the batches of upstream requests; it does not limit the total number of emitted records to 64, does not limit the number of HTTP requests, and is not a per-second rate limit. If downstream continues requesting, the entire finite source can still be read. To limit the total number of elements, use `take(n)`; to limit the number of active sub-tasks, use concurrency; to limit the request start rate, use a rate limiter.

Backpressure is only effective if the source can honor demand. A `Flux.range` or reactive driver can throttle emission according to requests. A callback API, device, or push-based event bus may continue emitting regardless of how much the subscriber is requesting. In that case, the adapter must use pause/resume, acknowledgement, or an overflow policy.

## Buffers Must Be Bounded and Have an Overflow Policy

Buffers absorb short-term speed mismatches. If a producer emits faster than a consumer processes, but the mismatch is only temporary, a bounded queue can keep the pipeline moving. If the ingress rate is consistently higher than the processing rate, any buffer will eventually fill up; increasing the buffer size only delays overload and increases latency/memory usage.

With push sources, you can choose a backpressure strategy based on the semantics of the data:

```java
import reactor.core.publisher.Flux;

Flux<StatusSnapshot> snapshots = hotStatusSource
    .onBackpressureLatest();

Flux<AuditEvent> auditEvents = hotAuditSource
    .onBackpressureBuffer(256);
```

`onBackpressureLatest()` retains the latest value when downstream cannot receive yet, fitting status snapshots where old values can be superseded. `onBackpressureBuffer(256)` buffers at most 256 elements; if the buffer becomes full, the pipeline emits an overflow error. For audit events or transactions that must not be lost, overflow errors need to be observed and handled at the business layer, such as stopping message consumption, retrying with control, or persisting to a durable queue.

The `onBackpressure...` operators typically request the maximum from upstream according to each operator's mechanism and then manage elements on the buffer/drop/latest side. Therefore, `onBackpressureBuffer` does not slow the producer down; it creates a queue to absorb mismatches within the configured bound. If the source supports pause/resume or acknowledgement, throttling directly at the source usually avoids building up extra backlog in application memory.

If business requirements allow dropping new events when downstream cannot keep up, `onBackpressureDrop(...)` can record the dropped elements. Do not use `DROP` or `LATEST` for data that must be processed completely. Conversely, do not use an unbounded buffer for long-lived sources because the heap can grow until the process fails.

| Policy | Behavior | Suitable data |
|---|---|---|
| Bounded buffer, overflow as error | Holds data within limits; signals error when full | Events that must be preserved and have a clear overload-handling path |
| Drop new elements | Discards events that cannot be received | Telemetry or updates that can be skipped |
| Latest | Retains only the most recent state | Progress, current sensor readings, snapshots |
| Pause/resume or acknowledgement | Throttles the producer at the source | Brokers or APIs that support flow control |
| Write to durable queue | Moves backlog to storage/broker | Work that must be processed later but cannot all be held in heap |

Buffers must be evaluated end-to-end across the entire path. A 256-element buffer per subscription can become tens of thousands of elements when there are many subscribers. You need to calculate the number of concurrent queues, average payload size, and number of buffered stages, rather than looking only at the limit of a single operator.

## Rate Limit, Concurrency Limit, and Bulkhead

These three mechanisms often appear together but control different quantities:

| Mechanism | What does it limit? | Example |
|---|---|---|
| Rate limit | Number of operations started within a time interval | At most 100 requests/second per API key |
| Concurrency limit | Number of operations active at the same time | At most 20 running queries to the inventory service |
| Bulkhead | Portion of resources dedicated to a group of work | Separate pools or semaphores for payments and reporting |

A rate limit protects a service from an excessively high request rate, but it does not prevent a slow request from holding resources for a long time. A concurrency limit keeps the number of in-flight operations within bounds, but if each operation is very short, the overall rate can still be high. A bulkhead isolates resource groups so that one dependency or request type cannot consume all capacity from the rest.

In a reactive application, a bulkhead should be applied at dependency-call boundaries or resource pools. You can use a resilience library with reactive publisher support, a semaphore bulkhead, or connection pool limits. Check whether the adapter actually returns an error when failing to acquire a slot or queues unboundedly instead; a bulkhead with a large queue can still hold too many waiting requests.

For different dependencies, set separate budgets. For example, profile lookups might be allowed 40 concurrent requests, while the payment service allows only 8. Do not use a single large shared concurrency limit for the entire system if dependencies have different capacities and criticality levels.

## Timeouts, Cancellation, and Circuit Breakers

Load limits need to be combined with timeouts. A request can occupy a concurrency slot for too long if a dependency hangs. Set timeouts according to each dependency's contract to terminate work that is no longer useful:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<PaymentStatus> status = paymentClient.lookup(paymentId)
    .timeout(Duration.ofSeconds(2));
```

When a timeout occurs, Reactor cancels the upstream subscription and emits a timeout error. The adapter/client needs to propagate cancellation to the actual I/O request to release the connection or resource as early as possible. If a blocking library does not support cancellation, a timeout in the pipeline may only stop waiting for the result; the physical operation continues running on a worker until the API finishes on its own.

Retries must have bounds and backoff. Retrying immediately when a dependency is overloaded can multiply request volume and worsen the incident. Only retry transient errors, set an overall deadline, add jitter, and ensure operations with side effects are idempotent. Do not retry cancellations triggered by the caller.

A circuit breaker adds another layer of protection: when the error rate or slow-call duration exceeds a threshold, the breaker temporarily stops calling the dependency and returns an error/fallback immediately during the open period. After a wait duration, the breaker allows a few probe requests in half-open state to evaluate whether the dependency has recovered. A circuit breaker does not replace timeouts or concurrency limits; it reduces continuing to send requests to a degraded dependency.

When falling back, choose data that is acceptable in terms of freshness and correctness. Stale cached data may be suitable for a catalog, but not for a payment balance. If there is no safe fallback, returning a clear error is usually better than returning a fake result that could cause business errors.

## Load Shedding and Work Prioritization

When the system has reached its threshold, trying to process every request usually degrades quality for all users. Load shedding proactively discards part of the work to protect the rest. Common options:

- Reject new requests right at ingress with `429` or `503`.
- Drop telemetry or intermediate state updates when newer data has already superseded older data.
- Limit or pause message-reading consumers when downstream cannot keep up.
- Prioritize critical transactions and shed reporting, analytics, or background tasks.
- Return a business-approved fallback instead of continuing to call an overloaded dependency.

The shedding policy must be based on data criticality. Do not drop transactions, audits, or mandatory business commands just to maintain throughput. For work that must be processed completely but cannot be processed immediately, move it to a bounded broker or durable storage with a backpressure mechanism at the producer.

In multi-tenant systems, a global limit can let one high-load tenant consume all capacity. Consider per-tenant, per-user, or per-API-key quotas, while reserving a portion of capacity for system work and priority requests. Fairness should be tested under burst conditions, not only under average load.

## Do Not Move Blocking Work to the Event Loop to Handle Overload

A common mistake is using WebFlux while calling JDBC/JPA or a blocking SDK directly inside a controller or `map`. When the event loop is blocked, many connections depending on that event loop can be delayed. Increasing the number of concurrent requests at this point only makes the queue larger.

If a blocking library cannot be replaced yet, defer and isolate the operation using `fromCallable` together with `subscribeOn(Schedulers.boundedElastic())`:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<LegacyRecord> loadLegacyRecord(String id) {
    return Mono.fromCallable(() -> legacyRepository.load(id))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(3));
}
```

`boundedElastic` has worker and queue limits, yet each blocking call still holds one worker while waiting. Therefore, you need to limit concurrency before submitting many tasks to the pool and monitor queues/rejections. Do not use `Schedulers.parallel()` for blocking I/O; this pool is intended for short CPU-bound work.

## Observing Load and Setting Thresholds with Metrics

A system can only protect itself properly if it knows which limit it is approaching. Track metrics at ingress, in the pipeline, and at dependencies:

| Metric | Question to answer |
|---|---|
| In-flight requests | How many requests are active per route/tenant? |
| Admission rejected | How many requests are rejected and for what reason? |
| Queue depth and queue wait | Is the queue growing continuously; how long is the wait time? |
| `flatMap`/bulkhead active | How many sub-calls are active compared to the limit? |
| Buffer overflow/drop | Are events being dropped or are buffers filling up? |
| Connection pool pending/active | Are dependencies waiting to acquire connections? |
| Timeouts and retries | How many requests are timing out; are retries increasing load? |
| CPU, heap, and GC | Is the bottleneck CPU, memory, or wait time? |
| p50/p95/p99 latency | Are users being affected before throughput drops? |

Set alerts based on trends and operational thresholds, not just CPU. For example, rising connection pool pending counts alongside p99 latency can signal database saturation even while application CPU remains low. Continuously growing queue depth is a sign that the ingress rate is exceeding the processing rate; increasing the queue only prolongs the time before the system fails.

When setting limits, start from the measured capacity of dependencies and the latency budget. Run step-load, burst, and sustained-load tests; observe when latency spikes, queues start accumulating, and errors appear. Set admission/concurrency limits below the saturation region to keep headroom for fluctuations and internal tasks.

## Testing Demand and Overload Behavior

Reactor Test allows verifying that a publisher emits only according to the requested demand. For example:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> source = Flux.range(1, 5);

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(3)
    .expectNext(3, 4, 5)
    .verifyComplete();
```

The verifier starts with zero demand, requests two elements, and then requests the remaining three elements. The test verifies that the source honors demand at this boundary. For real pipelines, you can place `doOnRequest` to observe demand across each operator and verify that prefetch/concurrency does not exceed the expected budget.

In addition to unit tests, load tests and overload tests are needed:

1. Step up the ingress rate incrementally to identify stable throughput and the saturation point.
2. Generate short bursts to verify whether buffers can absorb them without exceeding memory limits.
3. Slow down or disconnect a dependency to verify timeouts, circuit breakers, bulkheads, and fallbacks.
4. Sustain high load long enough to verify that queues do not grow unboundedly and the system recovers after load subsides.
5. Cancel requests mid-pipeline to verify that cancellation releases connections, listeners, and concurrency slots.
6. Run multiple tenants concurrently to verify quotas and fairness.

A test that only verifies a `Flux` emits the right values does not prove the system handles load well. You also need to verify request limits, queue capacities, rejection behavior, error rates, and recovery capability.

## Common Misconceptions

- **Reactive means unlimited resources:** non-blocking uses threads more efficiently, but CPU, connections, heap, and bandwidth remain finite.
- **Backpressure automatically limits the number of HTTP requests:** demand throttles elements within a subscription; admission control is what decides whether to accept new requests.
- **`limitRate(64)` limits to 64 elements per second:** it splits demand into batches, not a rate limiter.
- **`flatMap(..., 16)` limits the entire application to 16 requests:** this limit belongs to a single subscription; multiple external requests can multiply the number of active branches.
- **Larger buffers are safer:** large buffers only delay overflow, increasing memory footprint and latency.
- **`onBackpressureBuffer` always preserves data safely:** a bounded buffer can still overflow; an unbounded buffer can cause OOM.
- **Timeouts always stop external I/O:** it only stops physically if the adapter/client supports cancellation; blocking calls can continue running.
- **Retries help recovery without adding load:** mistimed retries can amplify an incident and create duplicate side effects.
- **Circuit breakers replace all other limits:** a breaker reduces calls to a failing dependency, but does not replace admission control, timeouts, bulkheads, or queue bounds.
- **Low CPU means the system is not overloaded:** database pools, queues, schedulers, or dependent services may already have saturated before CPU.

## Load-Limiting Design Workflow

When building a reactive service, list all finite resources and define limits at each boundary: accepted requests, active sub-calls, connections, buffer sizes, and timeouts. Use admission control to reject early when capacity is exhausted; use demand and `limitRate` to throttle data inside the pipeline; use `flatMap` concurrency, bulkheads, and pool limits to control in-flight work.

Next, choose an overflow policy according to the data type: hold in a bounded buffer, drop, latest, pause/resume, or persist durably. Set timeouts and cancellation to release resources when work is no longer useful; add bounded retries and circuit breakers to avoid amplifying errors. For multi-tenant systems, allocate quotas and reserve capacity for critical requests.

Finally, monitor queues, in-flight work, pool waits, overflows, timeouts, retries, latency, and rejections; test under steady load, bursts, and slow dependencies. A resilient reactive system does not try to accept all work at any cost. It controls the amount of active work, rejects intentionally when capacity is exceeded, and recovers when resources return to normal.
