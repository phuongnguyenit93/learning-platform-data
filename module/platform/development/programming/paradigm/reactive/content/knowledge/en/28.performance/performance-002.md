# Limiting Inner Streams Instead of Launching Unbounded Work

A reactive pipeline often turns each input element into another asynchronous operation. For example, a stream of orders might call a customer API to enrich data, write results to a database, or send requests to a pricing service. Launching every operation at once can exhaust connection pools, fill queues, increase memory usage, and overload dependent services.

Reactor lets you bound the number of active inner publishers using concurrency-parameterized overloads of `flatMap` and `flatMapSequential`. This controls the amount of in-flight work directly within the pipeline. Distinguish this limit from thread count, prefetch, requests-per-second rate, and external system resource limits.

This lesson belongs to the **Performance** chapter of the `REACTIVE_PROGRAMMING` module, where learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure while using `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem.

## 1. The problem with launching all tasks at once

Suppose a source emits 50,000 orders. For each order, the application calls the customer service and waits for the result. If each element spawns an independent task via `subscribe()` inside a callback, the child tasks detach from the main pipeline:

```java
// Avoid: inner subscriptions are detached from the pipeline's lifecycle.
Flux<Order> orders = orderRepository.findPending();

orders.doOnNext(order ->
    customerClient.findById(order.customerId())
        .subscribe(customer -> saveEnrichedOrder(order, customer))
).subscribe();
```

The outer pipeline does not wait for the inner publishers to finish. It cannot control how many requests are running, does not aggregate inner task errors, and cancelling the outer pipeline does not necessarily cancel independently created subscriptions. If the source emits quickly, task counts can grow until connections, threads, or memory are exhausted.

The right approach is to return the inner publisher to a combining operator:

```java
Flux<EnrichedOrder> enriched = orders.flatMap(order ->
    customerClient.findById(order.customerId())
        .map(customer -> new EnrichedOrder(order, customer))
);
```

`flatMap` keeps inner publishers inside the same processing chain. It coordinates subscriptions, error signals, and cancellation between the outer stream and the inner streams. However, when you need to guarantee a specific bound, choose an overload with an explicit concurrency parameter.

## 2. `flatMap` bounds active inner publishers

Reactor's key overload has the signature:

```java
flatMap(mapper, concurrency, prefetch)
```

- `mapper` transforms each source element into an inner `Publisher`.
- `concurrency` is the maximum number of inner publishers subscribed to and processed concurrently.
- `prefetch` controls how many elements are requested in advance from each inner publisher.

Example limiting active API calls to 12:

```java
Flux<EnrichedOrder> enrichedOrders = orderRepository.findPending()
    .flatMap(
        order -> customerClient.findById(order.customerId())
            .map(customer -> new EnrichedOrder(order, customer)),
        12,
        1
    );
```

At any given time, `flatMap` allows at most 12 active inner publishers. When one inner publisher completes, the operator can subscribe to the next one. Because each call in this example returns a `Mono` emitting at most one value, `prefetch = 1` is straightforward; for inner publishers emitting multiple elements, choose an appropriate prefetch.

Illustrative diagram:

```text
Flux<Order>
     |
     v
  flatMap(concurrency = 3)
     |
     +---- inner A: running -----+
     +---- inner B: running -----+----> results emitted when ready
     +---- inner C: running -----+
     |
     | Wait for one inner to complete
     v
  Subscribe inner D
```

While three inner publishers A, B, and C are active, the next element is not yet opened as a fourth inner publisher. Once one of the three finishes, a slot is freed to process the next element.

### Concurrency is not thread count

This is an essential point: `concurrency = 12` limits how many inner publishers are currently subscribed, not that Reactor creates exactly 12 threads.

An inner publisher can be a non-blocking HTTP call. Many calls can await responses without holding a dedicated thread per call. Conversely, if each inner publisher spawns its own thread or calls `subscribe()` separately, `flatMap`'s limit cannot control work that has detached outside.

Therefore, keep all work belonging to an element inside the publisher returned to `flatMap`. Do not launch fire-and-forget tasks inside the mapper.

## 3. Choosing `concurrency` based on real capacity

No single concurrency number fits every application. The limit should reflect the smallest resource in the processing path and the capacity reserved for other flows.

For example, a pipeline calling a database may be limited by:

- Available connections in the pool.
- How many queries the database can handle concurrently.
- Average and p95 query duration.
- Memory required per active query.
- Other requests sharing the same pool.

If a pool has 40 connections, you should not allocate all 40 connections to one pipeline by default. Other requests, transactions, health checks, and background tasks also need connections. You might allocate at most 24 slots to this pipeline and tune based on observed metrics.

An initial way to estimate is using Little’s Law:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of work items in the system.
- `λ` is the target throughput, in work items per second.
- `W` is the average processing time, in seconds.

If you want to process 120 requests/second and average response time is 150 ms, the average number of in-flight requests needed is roughly:

\[
L = 120 \times 0.15 = 18
\]

This is a starting estimate for measurement, not an optimal configuration. Latency changes under load, p95/p99 can exceed the average, and dependencies may have their own limits. Run load tests, observe queues, and set limits with headroom.

### Capacity model by dependency

| Dependency | What to limit | Metric source |
|---|---|---|
| Database | Running queries and borrowed connections. | Connection pool, query latency, database capacity. |
| HTTP service | In-flight requests and open connections. | Connection pool, quota, latency, 429/503. |
| Message broker | In-flight unacknowledged records. | Prefetch, consumer lag, partition assignment. |
| CPU transform | Concurrent computation tasks. | Core count, CPU utilization, processing time. |
| Blocking file or API | Blocking workers in use. | `boundedElastic` active threads, queue, and wait time. |

If a pipeline calls multiple dependencies in sequence, evaluate limits at each boundary. Concurrency suitable for an HTTP service may overwhelm a smaller database connection pool at the next step.

## 4. `prefetch` differs from `concurrency`

These two parameters are frequently confused:

- `concurrency` limits the number of active inner publishers.
- `prefetch` controls how many elements are requested upfront from each inner publisher.

When the inner publisher is a `Mono`, each publisher emits at most one value, so prefetch usually has little effect. When the inner publisher is a `Flux`, prefetch affects how many elements the operator may request ahead and hold in queues.

For example, each order returns a stream of multiple line items:

```java
Flux<OrderLine> allLines = orders.flatMap(
    order -> orderService.streamLines(order.id()),
    8,   // at most 8 active order streams
    16   // prefetch at most 16 elements from each inner stream
);
```

Here, at most eight inner publishers are active, and each publisher may have 16 elements prefetched according to the prefetch policy. This is not a guarantee that exactly 128 objects always reside in memory; queues, fusion, and how the source executes can affect the actual count. Still, concurrency and prefetch together determine how much data can enter the pipeline before downstream finishes consuming it.

If downstream processes slowly, lowering prefetch can reduce buffered data. If prefetch is too low, the pipeline may incur extra request round trips between the operator and inner publishers. Measure throughput and memory instead of blindly picking the smallest value.

## 5. Choosing operators by ordering requirements

`flatMap` allows inner publishers to run concurrently and emit results as soon as they are ready. Thus, output order may differ from source element order.

```java
Flux<String> result = Flux.just("A", "B", "C")
    .flatMap(value -> remoteLookup(value), 3);
```

If the call for B completes before A, B's result may be emitted before A's. This behavior is appropriate when elements are independent and throughput matters more than ordering.

Three common choices:

| Operator | Active inner publishers | Output order | When appropriate |
|---|---:|---|---|
| `concatMap(mapper)` | 1 | Preserves source order. | Order-dependent operations or sequential processing required. |
| `flatMap(mapper, concurrency, prefetch)` | Up to `concurrency`. | May interleave by completion time. | Independent operations needing bounded concurrency. |
| `flatMapSequential(mapper, concurrency, prefetch)` | Up to `concurrency`. | Preserves source order on emission. | Concurrent execution wanted, but results must match input order. |

### `concatMap`: simple and sequential

```java
Flux<Receipt> receipts = orders.concatMap(order ->
    paymentService.charge(order)
        .map(payment -> new Receipt(order.id(), payment.id()))
);
```

Only one inner publisher is processed at a time. This preserves order and avoids concurrent writes. In return, a slow operation makes subsequent elements wait.

### `flatMapSequential`: concurrent execution with ordered emission

```java
Flux<EnrichedOrder> ordered = orders.flatMapSequential(
    order -> customerClient.findById(order.customerId())
        .map(customer -> new EnrichedOrder(order, customer)),
    8,
    1
);
```

Up to eight inner publishers can run simultaneously. If the second inner publisher finishes before the first, the second result may have to wait in a buffer until the first result is ready. This preserves output order, but can increase memory and latency if an earlier inner publisher is slow.

Do not use `flatMapSequential` if order has no business meaning. `flatMap` generally utilizes early results sooner and avoids buffering results solely to wait for ordering.

## 6. Bounding blocking work with `boundedElastic`

When integrating a synchronous library, wrap the call in `Mono.fromCallable` or `Flux.defer` and use `boundedElastic`. At the same time, bound the number of inner publishers so too many blocking tasks are not submitted to the scheduler.

```java
int maxBlockingCalls = 12;

Flux<LegacyResult> results = requests.flatMap(
    request -> Mono.fromCallable(() -> legacyClient.execute(request))
        .subscribeOn(Schedulers.boundedElastic()),
    maxBlockingCalls,
    1
);
```

`boundedElastic` is intended for bounded blocking tasks; `flatMap` ensures this pipeline has at most 12 active inner publishers. If each blocking task occupies a worker for its wait duration, finite concurrency helps control how many workers this pipeline can consume.

Do not move blocking calls onto `Schedulers.parallel()`. That scheduler is meant for non-blocking CPU-bound work. Also avoid calling `block()` inside a mapper to wait for a result. Return the inner publisher so `flatMap` coordinates lifecycle and cancellation.

If a blocking library does not support interruption or cancellation, cancelling the subscription may not stop an in-progress call immediately. Configure timeouts at the client/driver level and monitor worker completion times.

## 7. Concurrency limits are not rate limits

Concurrency limits how many operations are active at the same time. Rate limits restrict how many operations start within a unit of time. These two limits solve different problems.

For example, if each request finishes in 5 ms and `flatMap` concurrency is 10, the system can start many requests per second because slots are freed quickly. That can still exceed an external service's quota of 100 requests/second.

| Mechanism | Limit | Example goal |
|---|---|---|
| `flatMap(..., 10)` | At most 10 active inner publishers. | No more than 10 concurrent requests. |
| Rate limiter/token bucket | At most a number of requests per time window. | No more than 100 requests/second. |
| `limitRate(32)` | Throttles upstream request batches by demand. | Do not request too large a batch upstream at once. |
| `delayElements(...)` | Delays signals between downstream elements. | Space out timing in a single simple stream. |

`limitRate` is not a per-second rate limiter. It alters how an operator requests data from upstream, without guaranteeing how many requests hit an API per second. `delayElements` is likewise not a general quota solution when there are multiple subscriptions or multiple instances.

If a dependency enforces a quota, use a dedicated rate limiter or shared token bucket matching the quota scope. Combine rate limits with concurrency limits to protect both request rate and in-flight request count.

## 8. Placing limits at the right dependency boundaries

A pipeline may call HTTP, a database, and a compute service. Avoid using one large concurrency value for the entire chain if each dependency has a different capacity.

```java
Flux<EnrichedOrder> enriched = orders
    .flatMap(order ->
        customerClient.findById(order.customerId())
            .flatMap(customer ->
                inventoryRepository.findBySku(order.sku())
                    .map(inventory -> new EnrichedOrder(
                        order, customer, inventory
                    ))
                    .flatMap(result -> pricingClient.quote(result)
                        .map(result::withQuote)
                    )
            ),
        16,
        1
    );
```

The example above limits orders moving through the processing chain to 16, yet sequential steps inside each order still have distinct capacities. If finer control is needed, split each boundary into an adapter or service with its own limit:

```java
Flux<Customer> customers = orders.flatMap(
    order -> customerClient.findById(order.customerId()),
    20,
    1
);

Flux<Inventory> inventories = skuRequests.flatMap(
    request -> inventoryRepository.findBySku(request.sku()),
    8,
    1
);
```

This illustrates separate limits, not a recommendation to run two independent pipelines if data must be correlated per order. In production code, build service adapters that accept a request and apply a semaphore/rate limiter or concurrency cap where the dependency is owned.

If an inner publisher performs multiple internal requests, a cap on the outer `flatMap` only limits the number of inner publishers, not necessarily internal requests. Ensure adapters do not create uncontrolled fan-out internally.

## 9. Do not create unbounded fan-out inside a mapper

`flatMap`'s limit only works when work is returned inside the inner publisher. The following code violates that principle:

```java
// Avoid: each element independently subscribes to a burst of separate requests.
Flux<Order> unsafe = orders.doOnNext(order -> {
    for (String sku : order.skus()) {
        inventoryClient.findBySku(sku)
            .subscribe(this::recordInventory);
    }
});
```

The outer publisher has no knowledge of the inner publishers created in the loop. Cancelling the outer subscription also fails to properly manage those independent subscriptions. If an order contains thousands of SKUs, request counts can spike abruptly.

Turn the SKU list into an inner stream and limit concurrency there:

```java
Flux<Inventory> loadInventory(Order order) {
    return Flux.fromIterable(order.skus())
        .flatMap(inventoryClient::findBySku, 8, 1);
}

Flux<OrderInventory> enriched = orders.flatMap(order ->
    loadInventory(order)
        .collectList()
        .map(items -> new OrderInventory(order, items)),
    12,
    1
);
```

In this example, each order has at most eight active inventory queries in the inner stream; the outer pipeline has at most 12 orders in progress. Thus, in-flight inventory queries can reach up to around 12 × 8 if all orders use all their slots. Calculate nested limits against the dependency's total capacity rather than looking at a single concurrency number in isolation.

`collectList()` gathers an order's SKU results into memory. If an order can have an unbounded number of SKUs, bound the size or process in streaming fashion instead of collecting everything.

## 10. Retries and errors in inner streams

Retries should be placed inside the inner publisher so a failed operation is retried only for the corresponding element. Placing retry too broadly outside can re-subscribe to the entire source and reprocess earlier elements.

```java
Retry retryPolicy = Retry.backoff(
        2,
        Duration.ofMillis(100)
    )
    .maxBackoff(Duration.ofSeconds(1))
    .jitter(0.5)
    .filter(this::isTransient);

Flux<Result> results = requests.flatMap(request ->
    remoteService.execute(request)
        .retryWhen(retryPolicy)
        .onErrorResume(error -> {
            if (isPermanent(error)) {
                return deadLetterService.record(request, error)
                    .then(Mono.empty());
            }
            return Mono.error(error);
        }),
    10,
    1
);
```

In the example, each request gets at most two retries after the initial attempt. The inner publisher's concurrency slot is held during retry/backoff and released when the inner publisher terminates. This prevents spawning an unbounded wave of requests while waiting.

If `onErrorResume` recovers from an error and returns a fallback publisher, the outer `Flux` can continue processing other elements. If an error escapes the inner publisher, `flatMap` by default propagates the error downstream and cancels remaining inner publishers. Choose a clear policy: whether a single element error halts the batch or is recorded and processing continues.

For write operations, retries require idempotency or an idempotency key. Concurrency limits do not prevent repeated side effects if a call succeeded on the server but the response was lost.

## 11. Cancellation frees slots and stops unneeded work

When downstream cancels a subscription, Reactor propagates cancellation upstream and to active inner publishers. When an inner publisher completes or is cancelled, its concurrency slot is freed according to the operator's lifecycle.

For example, a client only needs the first five results:

```java
Flux<SearchResult> topResults = searchRequests
    .flatMap(searchClient::execute, 6, 1)
    .take(5);
```

After receiving five results, `take(5)` completes downstream and cancels upstream. Remaining active requests are requested to cancel. Immediate termination depends on the client and protocol; a request already sent to the server may still be processed server-side.

Do not ignore cancellation when writing adapters. If an adapter opens a socket, registers a listener, or spawns background work, tie cleanup to dispose/cancel to release resources. For resources requiring asynchronous cleanup, use an appropriate resource management mechanism such as Reactor's `usingWhen`.

## 12. Combining `limitRate` with inner concurrency limits

`limitRate` throttles the demand a downstream operator sends to an upstream publisher. It is useful when splitting requests into smaller batches, but it does not replace bounding inner publishers.

```java
Flux<Result> results = source
    .limitRate(128)
    .flatMap(this::callDependency, 12, 1);
```

In the example:

- `limitRate(128)` shapes how `flatMap` requests elements from `source`.
- `flatMap(..., 12, 1)` bounds active inner publishers to at most 12.
- `prefetch = 1` controls advance requests from each inner publisher.

If the source is an adapter with an internal buffer or a broker that already prefetches batches, `limitRate` cannot recall data already pulled into memory. Configure adapter and broker prefetch/fetch settings accordingly.

Avoid adding a large-capacity `onBackpressureBuffer()` to hide a slow downstream. A buffer only holds waiting data; if the long-term input rate exceeds processing speed, the queue will fill or memory will grow to the limit. Lower input concurrency, throttle the source, bound the buffer, or scale real capacity under control.

## 13. Handling CPU-bound vs. blocking work differently

Bounding inner publishers and selecting a scheduler are two separate decisions.

### CPU-bound work

For compute-heavy transformations, concurrent work count should match core count and resource contention. You can use `parallel()` with `runOn()` for independent transformations:

```java
int cpuParallelism = Runtime.getRuntime().availableProcessors();

Flux<Score> scores = inputs
    .parallel(cpuParallelism)
    .runOn(Schedulers.parallel())
    .map(this::calculateScore)
    .sequential();
```

`parallel(cpuParallelism)` splits the stream into rails; `runOn` sets the scheduler executing each rail; `sequential()` merges results back into a `Flux`. This suits independent, non-blocking CPU calculations. It is not a direct replacement for `flatMap` when each element produces an asynchronous publisher.

### Blocking work

For blocking APIs, use `boundedElastic` and limit inner publisher count:

```java
Flux<LegacyResult> results = inputs.flatMap(
    input -> Mono.fromCallable(() -> blockingClient.call(input))
        .subscribeOn(Schedulers.boundedElastic()),
    8,
    1
);
```

Concurrency 8 limits active blocking tasks from this pipeline. `boundedElastic` has finite capacity; if multiple other pipelines share the same scheduler, monitor total load and consider a dedicated scheduler configured for the workload.

Do not use `parallel()` for JDBC or synchronous network calls. Do not use `boundedElastic` for long-running CPU-heavy loops if they can run on a CPU-bound scheduler.

## 14. Calculating nested limits and resource budgets

A pipeline can have multiple fan-out layers. For example, each order calls up to 4 customer APIs, and each customer calls up to 3 additional profile services. When all branches run simultaneously, operations at the deepest layer can reach 12 per order in flight.

If outer concurrency is 10, the theoretical limit at the deepest layer can be 10 × 4 × 3 = 120 inner publishers, before accounting for per-adapter caps. Therefore, calculate total fan-out when nesting `flatMap`.

An example budget table:

| Layer | Concurrency per parent | Concurrent parents | Theoretical limit at layer |
|---|---:|---:|---:|
| Orders | — | 10 | 10 |
| Customer API | 4 | 10 | 40 |
| Sub-profile API | 3 | 40 | 120 |

If the sub-profile API only permits 50 concurrent requests, a limit of 120 is too high. Reduce concurrency at the inner layer, use a shared rate limiter, or offload processing to a controlled queue.

With multiple service instances, single-process concurrency is not a system-wide limit. If each instance allows 20 concurrent requests and there are 10 instances, a dependency can receive up to 200 concurrent requests. Coordinate per-instance limits with cluster-wide quotas or dependency capacity.

## 15. Testing bounded concurrency

You can use `AtomicInteger` to measure peak active inner publishers in a test. Use `Mono.delay` and virtual time schedulers to simulate asynchronous tasks without `Thread.sleep`.

```java
AtomicInteger active = new AtomicInteger();
AtomicInteger maximum = new AtomicInteger();

StepVerifier.withVirtualTime(() -> Flux.range(1, 20)
    .flatMap(value -> Mono.defer(() -> {
            int now = active.incrementAndGet();
            maximum.accumulateAndGet(now, Math::max);

            return Mono.delay(Duration.ofSeconds(1))
                .map(ignored -> value)
                .doFinally(signal -> active.decrementAndGet());
        }),
        4,
        1
    ))
    .thenAwait(Duration.ofSeconds(10))
    .expectNextCount(20)
    .verifyComplete();

assertTrue(maximum.get() <= 4);
assertEquals(0, active.get());
```

The test verifies that active inner publishers never exceed four and that all publishers finish when the pipeline completes. `Mono.defer` increments the counter at the moment the inner publisher is subscribed; `doFinally` decrements it on completion, error, or cancellation.

In tests using virtual time, time-based publishers must be created inside `withVirtualTime`'s supplier so the virtual scheduler is installed before the pipeline initializes. If a source uses a custom scheduler that is not replaced, `thenAwait` cannot control that source's clock.

### Testing ordering of `flatMapSequential`

Create inner publishers with different completion times and verify results still follow input order. With `flatMap`, do not assert order unless business requirements mandate it; verify the result set or use `expectNextMatches` as appropriate.

### Testing errors and cancellation

Beyond maximum concurrency, verify:

- Whether a failing inner publisher stops the entire outer stream per policy.
- Whether `onErrorResume` inside the inner publisher lets other elements proceed.
- Whether cancelling downstream cancels active inner publishers.
- Whether concurrency slots are released on inner completion, error, or cancellation.
- Whether retries inside an inner publisher preserve the total active inner publisher limit.
- Whether the upstream source is not over-requested when downstream is slow.

## 16. Observing load and tuning limits in production

Concurrency must be validated with metrics. A value that works locally can be too high when multiple instances run concurrently or dependencies have background load.

Monitor:

- Active inner publishers and utilized concurrency slots.
- Waiting items and queue wait time.
- Input/output throughput per second.
- Mean, p95, and p99 latency for each dependency.
- Timeout, error, retry, and rate-limit rates.
- Active/idle/pending connections and connection acquisition wait time.
- Scheduler active threads, queues, and task wait times.
- Heap memory, garbage collection, and buffer sizes.
- Consumer lag when the source is a message broker.

### Signs concurrency is too high

- Dependency latency rises as concurrency increases without corresponding throughput gains.
- Connection pools show many requests waiting for a connection.
- Timeout, 429, or 503 rates increase.
- Queues and heap grow with load.
- Rising retry counts further overload the dependency.

### Signs concurrency is too low

- Dependencies still have spare capacity, yet application throughput is low.
- Connection pools are frequently idle.
- Upstream queues grow even though downstream can handle more work.
- Individual operation latency is low, yet total batch completion time is high due to unnecessary serialization.

Tune step by step, changing one limit at a time and comparing throughput, latency, and resource metrics. Do not raise concurrency just because CPU is low; the workload may be constrained by database, network, or quota.

## 17. Real-world scenario: enriching order data under API limits

A batch processes 20,000 orders. Each order needs to call a customer API and a pricing API. The customer service allows up to 30 concurrent requests; the pricing service allows only 12. The database connection pool has 40 connections, though some must be reserved for online requests.

You can set limits at each boundary:

```java
Flux<EnrichedOrder> enrich(Flux<Order> orders) {
    return orders.flatMap(order ->
        customerClient.findById(order.customerId())
            .flatMap(customer -> pricingClient.quote(order, customer)
                .map(quote -> new EnrichedOrder(order, customer, quote))
            ),
        12,
        1
    );
}
```

Outer concurrency of 12 caps the number of orders flowing through the chain. Because each order calls customer and then pricing sequentially, active pricing requests will not exceed 12 in this example either. That cap stays within the pricing service's capacity of 12. If the customer step could run in parallel independently of pricing or involved separate fan-out, set limits at the respective adapters and recalculate total requests.

When saving results:

```java
Mono<Void> processBatch(Flux<Order> orders) {
    return enrich(orders)
        .flatMap(
            enrichedOrder -> orderRepository.save(enrichedOrder),
            8,
            1
        )
        .then();
}
```

This example illustrates a save step with concurrency 8. In a production pipeline, steps can be chained directly to keep bounds and errors in the same sequence while ensuring proper transactions and idempotency. Avoid subscribing separately for each step or collecting all 20,000 results into a list unless required.

If the pricing service has a quota of 100 requests/second, concurrency 12 alone does not guarantee that quota. Add a rate limiter scoped to the quota. If the batch runs across multiple instances, the limiter must coordinate across instances or the quota must be partitioned explicitly per instance.

## 18. Checklist for safely bounding inner streams

- Use `flatMap(mapper, concurrency, prefetch)` instead of spawning fire-and-forget inner subscriptions.
- Choose concurrency based on dependency capacity, connection pools, memory, and total load across instances.
- Remember concurrency bounds active inner publishers, not thread count.
- Choose prefetch separately based on inner publisher cardinality and consumption speed.
- Use `concatMap` when sequential execution is needed; use `flatMapSequential` when concurrent execution with ordered emission is needed.
- Account for nested fan-out and total requests reaching dependencies.
- Place limits at the right boundaries for HTTP, database, broker, and blocking tasks.
- Use a dedicated rate limiter when dependencies limit requests/second; do not confuse it with `limitRate`.
- Never call `subscribe()` inside a mapper or callback to launch work outside the pipeline.
- Place retries inside the appropriate inner publisher scope, cap retry attempts, and protect side effects with idempotency.
- Ensure cancellation propagates to inner publishers and resource cleanup runs.
- Test max concurrency, ordering, errors, and cancellation with `StepVerifier`.
- Track active work, queues, latency, throughput, retries, pool, and scheduler metrics.
- Tune based on real load; avoid raising concurrency when dependencies are already saturated.

Bounding inner publishers helps a reactive pipeline keep active work within what dependencies and the application can serve. `flatMap` provides explicit concurrency; `concatMap` and `flatMapSequential` address different ordering needs. Combining those bounds with prefetch, rate limiters, schedulers, cancellation, and metrics lets an application increase throughput without creating fan-out beyond system capacity.
