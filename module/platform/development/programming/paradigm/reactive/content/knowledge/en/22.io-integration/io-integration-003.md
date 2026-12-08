# Calling Multiple Independent Services with Bounded Inner Streams

A business request often needs to aggregate data from multiple services: customer profile, credit limit, shipping status, or payment information. These calls may be independent of one another, yet calling them sequentially adds up response times. Conversely, launching all calls for every item simultaneously without bounds can exhaust connection pools, exceed external service quotas, or accumulate too many pending tasks in memory.

In Reactor, you can combine `Mono.zip` to run independent calls within the same group and use `Flux.flatMap` with a concurrency limit to process multiple item groups. Each group is represented by an *inner publisher*. Limiting the number of active inner publishers keeps concurrent work under control while still taking advantage of asynchronous I/O.

## 1. Identifying truly independent calls

Suppose an order details screen needs customer information and payment status. Both services only need `orderId` and do not depend on each other's result:

```java
Mono<Customer> customer = customerClient.findForOrder(orderId);
Mono<PaymentStatus> payment = paymentClient.statusForOrder(orderId);
```

Both publishers can be subscribed to at the same time. If called sequentially with `flatMap`, the payment call only starts after the customer call completes:

```java
Mono<OrderDetails> sequential = customerClient.findForOrder(orderId)
    .flatMap(customer -> paymentClient.statusForOrder(orderId)
        .map(payment -> new OrderDetails(customer, payment)));
```

If the two services are independent, `Mono.zip` expresses the true data relationship: wait for both results and combine them into one object:

```java
Mono<OrderDetails> details = Mono.zip(
        customerClient.findForOrder(orderId),
        paymentClient.statusForOrder(orderId)
    )
    .map(tuple -> new OrderDetails(tuple.getT1(), tuple.getT2()));
```

When `details` is subscribed to, `Mono.zip` subscribes to both sources. Each call progresses according to its own publisher, and the result is emitted once both sources provide an element. If one call depends on the output of another, use sequential `flatMap` rather than forcing them into `zip`.

## 2. Grouping multiple calls into one inner publisher

When processing a `Flux` of order IDs, each ID can fan out into a group of independent service calls. `Mono.zip` can be used inside `flatMap`:

```java
record OrderSummary(
    String orderId,
    Customer customer,
    PaymentStatus payment
) {}

Flux<OrderSummary> summaries = orderIds.flatMap(orderId ->
    Mono.zip(
        customerClient.findForOrder(orderId),
        paymentClient.statusForOrder(orderId)
    ).map(tuple -> new OrderSummary(
        orderId,
        tuple.getT1(),
        tuple.getT2()
    )),
    8
);
```

The `flatMap` mapper creates a `Mono<OrderSummary>` for each `orderId`. That inner publisher consists of two independent calls coordinated with `Mono.zip`. `flatMap` subscribes to the inner publishers and merges the results into a single `Flux<OrderSummary>`.

The result is a flat stream, not `Flux<Mono<OrderSummary>>`. The caller only needs to subscribe once to `summaries`; Reactor manages the inner subscriptions along the lifecycle of the outer subscription.

## 3. Limiting the number of active inner publishers

The concurrency parameter of `flatMap` sets a limit on how many inner publishers are subscribed to concurrently:

```java
Flux<Result> results = requests.flatMap(
    request -> remoteClient.execute(request),
    8
);
```

With a concurrency of 8, `flatMap` maintains at most eight active inner publishers according to the operator's scheduling mechanics. When an inner publisher completes, Reactor can request the next source item and subscribe to the next inner publisher. This caps the number of work groups being processed at the same time.

If each inner publisher contains two independent calls subscribed to simultaneously by `Mono.zip`, a concurrency of 8 can produce up to roughly 16 active service calls when all groups have started and none have finished yet. Therefore, `flatMap` concurrency limits the number of input groups, not necessarily the actual number of HTTP/database requests. Account for the number of calls inside each group when choosing the value.

| Configuration | Meaning |
| --- | --- |
| `flatMap(mapper, 1)` | Only one inner active at a time; close to sequential processing |
| `flatMap(mapper, 4)` | At most four inner groups subscribed concurrently |
| `flatMap(mapper, 16)` | At most sixteen inner groups subscribed concurrently |

Higher concurrency does not automatically mean a faster system. If an external service only allows a certain number of concurrent connections or requests, setting concurrency too high merely shifts queuing to the HTTP client, connection pool, or target service. Appropriate values must be grounded in actual dependency capacity.

## 4. Choosing concurrency based on each service's limits

A single group may call multiple services with different limits. For example, the customer service might handle 40 concurrent requests, while the payment service only permits 10. If every group always calls both services and `flatMap` has a concurrency of 20, the payment service could receive up to roughly 20 concurrent requests, exceeding the desired level.

Choose overall concurrency according to the tightest dependency limit, or apply dedicated limits per call type. A simple approach is to bound the number of groups so that the maximum requests hitting the most sensitive dependency stay within its capacity. For more complex flows, use a bulkhead/semaphore or rate limiter at the corresponding client to protect individual dependencies.

For instance, if each group makes one request to customer and one to payment, and payment should receive at most 8 concurrent requests, capping group concurrency at 8 or lower is a safe starting point. If a group makes three requests to the same payment service, scale the limit down by a factor of three or use a separate bulkhead.

Concurrency bounds the number of in-flight inner publishers; it is not a per-second rate limit. If an API has a quota of 100 requests/minute, you need a rate limiter or time-based throttling in addition to a concurrency limit.

## 5. Combining per-service timeouts

Each service may have its own latency profile and SLA. Place timeouts on each dependency's publisher so a slow call does not hold the work group indefinitely:

```java
Mono<OrderSummary> loadSummary(String orderId) {
    Mono<Customer> customer = customerClient.findForOrder(orderId)
        .timeout(Duration.ofSeconds(2));

    Mono<PaymentStatus> payment = paymentClient.statusForOrder(orderId)
        .timeout(Duration.ofSeconds(1));

    return Mono.zip(customer, payment)
        .map(tuple -> new OrderSummary(
            orderId,
            tuple.getT1(),
            tuple.getT2()
        ));
}
```

In the example, payment has a shorter deadline than customer. If one publisher times out, the `zip` group terminates with an error under default semantics; the subscription to the remaining source is canceled by `zip`. Whether the underlying network request actually stops depends on the HTTP client and transport cancellation support.

You can also place an overall timeout on the group if business logic imposes an end-to-end deadline:

```java
return Mono.zip(customer, payment)
    .map(tuple -> toSummary(orderId, tuple))
    .timeout(Duration.ofSeconds(3));
```

Per-service timeouts protect individual dependencies; an overall timeout limits how long the caller waits for the entire group. Do not pick timeout values arbitrarily without accounting for the total time budget and retry headroom.

## 6. Retries must sit at the right boundary

If one dependency experiences transient errors, retry only that dependency's publisher:

```java
Mono<PaymentStatus> payment = paymentClient.statusForOrder(orderId)
    .timeout(Duration.ofSeconds(1))
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
        .filter(this::isTransientFailure));
```

An inner retry re-invokes only the failing dependency. If retry is placed after `Mono.zip`, the whole group may be resubscribed and services that already succeeded will be called again. That increases load and may repeat side effects.

Only retry operations that are safe to re-execute or carry an idempotency key. Read queries are usually easier to retry than writes or payments. For write operations, clearly establish how the server handles idempotency and how ambiguous results after a timeout are reconciled.

Cap retry attempts, use backoff, and filter for recoverable error types. Retries do not replace concurrency limits; when a dependency is overloaded, widespread retries can amplify the outage.

## 7. Handling errors per service or for the whole group

By default, if one source in `Mono.zip` emits an error, the group result errors and the remaining sources can be canceled. This is appropriate when all data items are mandatory to build the result:

```java
Mono<OrderDetails> requiredDetails = Mono.zip(
    customerClient.findForOrder(orderId),
    paymentClient.statusForOrder(orderId)
).map(tuple -> new OrderDetails(tuple.getT1(), tuple.getT2()));
```

If one dependency can be missing while still allowing a partial result to be displayed, recover from errors directly on that publisher using a well-typed fallback:

```java
Mono<PaymentStatus> payment = paymentClient.statusForOrder(orderId)
    .onErrorResume(RecoverablePaymentException.class, error ->
        Mono.just(PaymentStatus.unavailable())
    );

Mono<OrderDetails> details = Mono.zip(
    customerClient.findForOrder(orderId),
    payment
).map(tuple -> new OrderDetails(tuple.getT1(), tuple.getT2()));
```

In this example, recoverable failures are converted into a domain status `unavailable`; unrecoverable failures still propagate downstream. This lets callers clearly distinguish unavailable data from a valid payment value.

Avoid using `onErrorResume(error -> Mono.empty())` generically for every dependency. When a zip source completes empty, `Mono.zip` can complete empty without emitting a result; the caller will not know which field was missing. If absence is valid, use `defaultIfEmpty` with a domain value or represent the result using `Optional`/an explicit status type.

## 8. Preserving output order when required

`flatMap` prioritizes letting inner publishers progress concurrently. Results are emitted as each inner completes, so output order can differ from input order:

```text
Input:             --A------B------C--|
Inner A:              -----------●a|
Inner B:                 --●b|
Inner C:                        ----●c|
flatMap:                --●b------●c----●a|
```

If results must preserve input order, there are two options:

- `concatMap`: subscribes to the next inner publisher only after the previous one completes. Order is preserved, but calls do not run concurrently.
- `flatMapSequential`: subscribes to multiple inner publishers concurrently yet emits results in source order. Results from inner publishers that finish early may have to sit in a buffer waiting for earlier ones.

```java
Flux<OrderSummary> ordered = orderIds.flatMapSequential(
    this::loadSummary,
    8
);
```

Choose `flatMapSequential` when you need concurrency but output order matters. Keep in mind that a slow first call can hold subsequent results in the buffer, increasing latency and memory usage.

## 9. Running completion-only tasks with Mono.when

Not all independent calls need to return a payload. For example, writing two audits or updating two independent metrics:

```java
Mono<Void> sideEffects = Mono.when(
    auditClient.recordOrderViewed(orderId),
    metricsClient.incrementOrderView(orderId)
);
```

`Mono.when` subscribes to the publishers and completes when they all complete. It fits when you need to wait on completion-only tasks. If you need to combine data from multiple `Mono<T>`, use `Mono.zip`. Do not use `zip` with `Mono<Void>` expecting a tuple, because `Mono<Void>` does not emit `onNext` items.

If one task in `when` errors, `Mono.when` defaults to terminating with an error and canceling the remaining sources according to their capabilities. If business logic requires delaying errors until all tasks finish, look into `whenDelayError` and verify how errors should be aggregated.

## 10. Backpressure and queues do not replace concurrency limits

Reactive Streams lets downstream control how many items it wants via `request(n)`. Operators like `flatMap` coordinate demand with the source publisher and inner publishers. However, concurrency limits and backpressure address two different aspects:

- Backpressure regulates the number of items requested across a subscription.
- Concurrency limits the number of inner publishers active simultaneously.
- Connection pools limit the number of physical connections that can be used.
- Rate limiters limit the number of calls over a time window.

A pipeline with backpressure but excessive concurrency can still generate many in-flight calls. Conversely, low concurrency does not guarantee a per-minute quota if each call finishes very quickly. Design complementary limits at each layer.

For `Flux` inner publishers emitting multiple items, the `flatMap(mapper, concurrency, prefetch)` overload also takes a `prefetch` parameter controlling how many items are pre-requested from each inner. `prefetch` affects buffered data volume, not thread count, and does not replace concurrency. In examples where each inner is a `Mono.zip`, concurrency is usually the most important parameter.

## 11. Do not use schedulers to simulate asynchronicity

If the HTTP client or database driver is already reactive and non-blocking, its publisher manages I/O on its own without needing to shift every call to `boundedElastic`. Adding `subscribeOn` to every reactive client complicates the pipeline without increasing concurrency.

Only isolate a call when the dependency is genuinely blocking:

```java
Mono<LegacyProfile> profile = Mono.fromCallable(
        () -> legacyProfileDao.find(profileId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

Place `subscribeOn` close to the blocking source and cap `flatMap` concurrency to avoid flooding the scheduler. `boundedElastic` has thread and queue limits; if the queue fills up or the scheduler is disposed, tasks may be rejected and the publisher will emit an error. Do not retry infinitely when the scheduler is overloaded.

## 12. Testing concurrency limits

You can use counters inside a mock publisher to verify that active inner publishers never exceed the configured concurrency:

```java
AtomicInteger active = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Flux<Integer> work = Flux.range(1, 20)
    .flatMap(id -> Mono.defer(() -> {
        int current = active.incrementAndGet();
        peak.accumulateAndGet(current, Math::max);

        return Mono.delay(Duration.ofMillis(20))
            .map(ignored -> id)
            .doFinally(signal -> active.decrementAndGet());
    }), 4);

StepVerifier.create(work)
    .expectNextCount(20)
    .verifyComplete();

assertTrue(peak.get() <= 4);
assertEquals(0, active.get());
```

`Mono.defer` increments the counter when the inner publisher is subscribed to. `doFinally` decrements it on complete, error, or cancel. With concurrency set to four, concurrent inner count must not exceed four. In real tests, you can use `Sinks.One`, `TestPublisher`, or latches to control completion timing and prove that the fifth inner is only subscribed to after one of the first four finishes.

Beyond concurrency, test these scenarios: one service timing out, one service returning empty, one service erroring, retries applying only to the targeted dependency, cancellation when the caller disconnects, and output ordering if using `flatMapSequential`. Use `StepVerifier.withVirtualTime` for timeouts/backoffs based on time schedulers; avoid long `Thread.sleep` calls that make tests machine-speed dependent.

## 13. Choosing a structure based on call relationships

| Need | Suitable structure |
| --- | --- |
| One request needing results from multiple independent services | `Mono.zip(serviceA(), serviceB())` |
| Each source item opening a group of independent calls | `Flux.flatMap(item -> Mono.zip(...), concurrency)` |
| Calls returning no payload, only needing completion | `Mono.when(...)` |
| Limiting to one active group at a time while keeping order | `concatMap` |
| Running concurrently while emitting results in source order | `flatMapSequential` |
| One dependency allowed to fail while permitting partial results | Typed fallback directly on that dependency's publisher |

Before choosing operators, sketch the dependency graph among calls. Independent branches can run concurrently; branches needing data from an earlier branch must be chained with `flatMap` or `then`. Next, calculate the actual request fan-out per inner, cap concurrency according to the most sensitive dependency, place timeouts and retries at the proper boundaries, and decide whether order must be preserved or interleaved results are acceptable.

When designed this way, each inner publisher represents a unit of work with a clear lifecycle. `flatMap` coordinates the number of active groups, `Mono.zip` combines independent calls within a group, and backpressure, timeouts, bulkheads, and rate limiters protect each resource layer. This allows the application to leverage asynchronous I/O while keeping load controlled when integrating multiple services in Project Reactor.
