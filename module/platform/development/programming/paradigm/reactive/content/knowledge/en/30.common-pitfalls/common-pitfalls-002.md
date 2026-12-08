# Common Pitfalls

## Calling Nested subscribe() Splits Lifecycle and Error Propagation

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. A common design mistake is calling `subscribe()` inside a service, operator, or callback while an outer Publisher is still being composed. That call creates a new subscription that is independent of the main pipeline's subscription.

As a result, two streams of work end up with separate lifecycles. The outer pipeline may complete before the inner work finishes; errors from the inner work do not automatically enter the outer pipeline's `onError`; and cancellation and demand from the final Subscriber do not automatically control the nested subscription. Context tied to the subscription—such as a reactive transaction or Reactor Context—can also become detached from the original execution path.

The fix is usually to return the Publisher from the method and compose it with the appropriate operator: `flatMap` when the next step returns a Publisher and needs its result, `then` when you only need to wait for an operation to complete, or `zip` / `Mono.when` when coordinating independent sources. `subscribe()` is still necessary at a consumption boundary, but that boundary must explicitly own the work's lifecycle.

### Learning Objectives

After this lesson, you will be able to:

- Explain why `subscribe()` creates an independent subscription.
- Identify nested subscriptions in `doOnNext`, services, and callbacks.
- Analyze how splitting subscriptions affects completion, errors, cancellation, and demand.
- Explain why reactive transactions and Reactor Context do not automatically propagate to a new subscription.
- Replace nested `subscribe()` with `flatMap`, `then`, `zip`, or `Mono.when`.
- Distinguish request-scoped tasks from background work that needs to continue independently.
- Choose the right boundary to subscribe and manage `Disposable`.
- Test error propagation and cancellation using `StepVerifier`.

## 1. What Does subscribe() Actually Do?

A Publisher describes a data source or a processing workflow. When a Subscriber registers, the Publisher establishes a subscription and begins exchanging signals according to the Reactive Streams contract:

- `onSubscribe`: The Publisher provides a Subscription to the Subscriber.
- `request(n)`: The Subscriber requests the number of elements it can receive.
- `onNext(value)`: The Publisher emits an element according to demand.
- `onError(error)`: The Publisher terminates due to an error.
- `onComplete()`: The Publisher terminates normally.
- `cancel()`: The Subscriber requests to stop the subscription.

In Reactor, calling `subscribe()` is a way to create a Subscriber and begin consuming a Publisher. Several overloads return a `Disposable` so the caller can cancel that subscription.

~~~java
Mono<Order> publisher = orderRepository.findById(orderId);

// Not subscribed yet: a cold source typically has not executed the query.
Disposable subscription = publisher.subscribe(
    order -> log.info("Loaded order {}", order.id()),
    error -> log.error("Could not load order", error),
    () -> log.info("Lookup completed")
);
~~~

The code above creates a separate subscription. If the same Publisher is subscribed to again, a cold source may execute again from the start:

~~~java
Mono<Order> publisher = orderRepository.findById(orderId);

publisher.subscribe(this::updateScreen);
publisher.subscribe(this::writeAudit);
~~~

Two subscriptions do not automatically combine into a single workflow. They may execute two queries, finish at different times, and receive errors independently. With a hot Publisher, the second subscriber may also only see signals emitted after the moment it registers, depending on the source's semantics.

A **nested subscription** occurs when a subscription is created while handling signals of another subscription—for example, calling `subscribe()` inside `doOnNext` or inside a service method that returns a Publisher.

## 2. Wrong Example: subscribe() Inside doOnNext

Suppose that when reading an order, the system needs to record an audit entry:

~~~java
// Avoid: audit has its own subscription.
Mono<Order> findOrder(String orderId) {
    return orderRepository.findById(orderId)
        .doOnNext(order ->
            auditRepository.recordViewed(order).subscribe()
        );
}
~~~

The outer pipeline returns `Mono<Order>`. When the repository emits an Order, the callback calls `subscribe()` to start the audit operation. However, `doOnNext` is only a signal-observation callback; it does not compose the audit Publisher into the outer pipeline.

This leads to several consequences:

1. The order-lookup pipeline can emit the Order and complete immediately while the audit is still running.
2. The caller cannot wait for the audit to finish before returning the result.
3. `onErrorResume` on the caller side does not receive errors from the audit.
4. Cancelling the order-lookup subscription does not automatically cancel the audit subscription.
5. Demand from the final Subscriber does not regulate the audit's demand.
6. The outer pipeline's reactive transaction does not automatically wrap the audit operation.
7. Tests can only verify the order-lookup result unless the test separately tracks the audit subscription.

If auditing is part of the business operation of reading an order, these behaviors make the API contract unclear. The caller assumes the operation is complete upon receiving the result, while part of the work is still running elsewhere.

## 3. Composing the Inner Publisher with flatMap

If the audit operation must complete before emitting the order, use `flatMap` to compose the inner Publisher:

~~~java
Mono<Order> findOrder(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order ->
            auditRepository.recordViewed(order)
                .thenReturn(order)
        );
}
~~~

`auditRepository.recordViewed(order)` returns `Mono<Void>`. `thenReturn(order)` waits for the audit to complete and then re-emits the original Order. Because the inner Publisher sits inside the `flatMap` chain, the outer pipeline only completes after the audit completes.

The signal path is now seamless:

~~~mermaid
flowchart TD
    A[Caller subscribes] --> B[orderRepository.findById]
    B --> C{Order present?}
    C -->|Yes| D[flatMap]
    D --> E[auditRepository.recordViewed]
    E --> F[thenReturn Order]
    F --> G[Caller receives Order]
    E -->|Error| H[Pipeline onError]
    H --> I[Caller handles error]
    G --> J[Complete]
~~~

If the audit fails, the error propagates through `flatMap` to the final Subscriber. The caller can decide whether to return an error, fall back, or record a business outcome according to the contract.

### How Do map and flatMap Differ?

Use `map` when the transformation function takes a value and returns a synchronous value:

~~~java
Mono<OrderView> view =
    orderRepository.findById(orderId)
        .map(this::toView);
~~~

Use `flatMap` when the transformation function returns another Publisher:

~~~java
Mono<OrderView> view =
    orderRepository.findById(orderId)
        .flatMap(order ->
            customerRepository.findById(order.customerId())
                .map(customer -> toView(order, customer))
        );
~~~

If you use `map` with a function that returns a Publisher, the resulting type becomes nested, such as `Mono<Mono<Customer>>`. `flatMap` flattens the inner Publisher into the same chain so the final Subscriber receives `Customer`.

## 4. Use then When You Do Not Need the Previous Step's Value

Many asynchronous operations only need to complete or report an error without returning data. `then` expresses that sequential relationship:

~~~java
Mono<Void> processOrder(Order order) {
    return orderRepository.save(order)
        .then(auditRepository.recordOrderCreated(order))
        .then(notificationService.sendOrderCreated(order.id()));
}
~~~

The steps run one after another. If saving the order fails, audit and notification do not run. If audit fails, notification does not run. The entire workflow is represented by a single `Mono<Void>`.

If you need to return a final result, use `thenReturn`:

~~~java
Mono<OrderReceipt> processOrder(Order order) {
    return orderRepository.save(order)
        .flatMap(saved ->
            auditRepository.recordOrderCreated(saved)
                .then(notificationService.sendOrderCreated(saved.id()))
                .thenReturn(OrderReceipt.from(saved))
        );
}
~~~

`then` does not emit the previous Publisher's value. It waits for that Publisher to complete and only then subscribes to the next Publisher. If you need the previous step's value, keep it in scope inside `flatMap` or use `thenReturn`.

## 5. Coordinating Independent Work

If multiple Publishers are independent and all must complete, you can use `Mono.when`:

~~~java
Mono<Void> updateRelatedSystems(Order order) {
    return Mono.when(
        auditRepository.recordOrderCreated(order),
        notificationService.sendOrderCreated(order.id()),
        searchIndex.updateOrder(order)
    );
}
~~~

The sources are coordinated within a single Publisher. The final Subscriber has one point for observing completion, errors, and cancellation for the group of tasks. `Mono.when` completes when all sources complete; if one source errors, the result errors and remaining sources managed by the operator may be cancelled.

If you need results from multiple sources, use `Mono.zip`:

~~~java
Mono<OrderSummary> summary(String orderId) {
    return Mono.zip(
        orderRepository.findById(orderId),
        paymentRepository.findLatest(orderId),
        inventoryRepository.findReservation(orderId)
    )
    .map(tuple ->
        new OrderSummary(
            tuple.getT1(),
            tuple.getT2(),
            tuple.getT3()
        )
    );
}
~~~

There is no need to create separate subscriptions for each source. `zip` coordinates them in the same chain and emits a result only when each source provides a value. If a source completes empty, `zip` can complete empty; represent optional values with `defaultIfEmpty` if the business logic requires it.

### Choosing an Operator Based on Step Relationships

| Need | Common Operator | Result |
|---|---|---|
| Synchronously transform a single value | `map` | A new value |
| Next step returns a Publisher and depends on the previous value | `flatMap` | Composes the inner Publisher |
| Wait for the previous step, then run the next step | `then` | Publisher of the next step |
| Wait for the previous step, then emit a fixed value | `thenReturn` | Retained value |
| Wait for multiple independent tasks to complete | `Mono.when` | `Mono<Void>` |
| Combine results from multiple sources | `Mono.zip` | A tuple or mapped result |
| Process multiple elements in source order | `concatMap` | Inner Publishers processed sequentially |
| Process multiple elements with concurrency | `flatMap` | Inner Publishers may run concurrently |

Choose operators based on data dependencies and business ordering, not on wanting something to "run immediately" or "run in the background."

## 6. Where Do Errors from Nested Subscriptions Go?

Consider this example:

~~~java
Mono<Order> result =
    orderRepository.findById(orderId)
        .doOnNext(order ->
            auditRepository.recordViewed(order).subscribe()
        );
~~~

If the audit fails, the error belongs to the audit subscription. It does not become an error of `result`. Consequently, the following handler cannot catch the audit error:

~~~java
result.onErrorResume(error -> fallbackOrder());
~~~

`onErrorResume` only handles errors propagating through the Publisher it is attached to. It cannot observe an independent subscription created inside a callback.

If you use `subscribe()` without an error consumer, Reactor must forward the unhandled error to the subscription's unconsumed-error mechanism, which may result in logging or triggering the dropped-error hook depending on configuration. If you supply an error consumer, the error is handled in a separate callback, yet still does not return to the outer pipeline:

~~~java
.doOnNext(order ->
    auditRepository.recordViewed(order)
        .subscribe(
            ignored -> {},
            error -> log.error("Audit failed", error)
        )
)
~~~

This snippet may make the audit failure less silent, but it does not solve the composition problem. The outer pipeline still does not wait for the audit, and the caller still does not receive that error. If auditing is part of the contract, compose the Publisher with `flatMap` or `then`.

### Placing Recovery at the Right Boundary

Once properly composed, you can handle errors right on the inner step if business rules allow it:

~~~java
Mono<Order> findOrder(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order ->
            auditRepository.recordViewed(order)
                .onErrorResume(AuditUnavailableException.class, error -> {
                    log.warn("Audit is temporarily unavailable", error);
                    return Mono.empty();
                })
                .thenReturn(order)
        );
}
~~~

This example allows reading the order to continue when the audit encounters a specific acceptable error type. Other errors still propagate outward. If the audit must succeed, do not use an empty fallback; let the error propagate to the caller.

## 7. Cancellation Does Not Automatically Propagate to Independent Subscriptions

A key benefit of composition is that cancellation propagates through the composed chain of Publishers. When the final Subscriber cancels, Reactor requests active operators and inner Publishers to stop according to their contracts.

With a nested subscription:

~~~java
Mono<Order> result =
    orderRepository.findById(orderId)
        .doOnNext(order ->
            auditRepository.recordViewed(order).subscribe()
        );
~~~

The caller cancels `result`, but the audit subscription was created separately and is not managed by the outer pipeline. The audit may continue running after the HTTP request has ended.

With `flatMap`:

~~~java
Mono<Order> result =
    orderRepository.findById(orderId)
        .flatMap(order ->
            auditRepository.recordViewed(order)
                .thenReturn(order)
        );
~~~

Cancellation from the caller is propagated to the active audit Publisher. The database or HTTP adapter can cancel the underlying work if supported. If the operation has already committed on a remote system, cancellation does not automatically roll back that side effect.

### Testing Cancellation Propagation

~~~java
AtomicBoolean innerSubscribed = new AtomicBoolean();
AtomicBoolean innerCancelled = new AtomicBoolean();

Mono<Void> inner = Mono.<Void>never()
    .doOnSubscribe(subscription -> innerSubscribed.set(true))
    .doOnCancel(() -> innerCancelled.set(true));

Mono<Void> workflow =
    Mono.just("order-1")
        .flatMap(orderId -> inner);

StepVerifier.create(workflow)
    .expectSubscription()
    .then(() -> assertThat(innerSubscribed).isTrue())
    .thenCancel()
    .verify();

assertThat(innerCancelled).isTrue();
~~~

The inner Publisher never completes. When the verifier cancels the workflow, `flatMap` forwards the cancellation to the inner Publisher; the callback confirms it was cancelled. If the inner Publisher had been started via a nested `subscribe()`, cancelling the outer workflow would not guarantee cancelling that inner Publisher.

## 8. Demand and Backpressure Are Also Split

Each subscription has its own demand. When the final Subscriber requests one element from the outer pipeline, that demand flows through the outer pipeline's operators. A subscription created with nested `subscribe()` has its own Subscriber and may request data in a completely different way.

For example:

~~~java
Flux<Order> orders = orderRepository.findRecent()
    .doOnNext(order ->
        auditStream.eventsFor(order.id()).subscribe()
    );
~~~

The final Subscriber regulates demand for `orders`, but it does not regulate demand for the separately subscribed `auditStream` instances. If each order spawns an audit subscription and each subscription requests unbounded demand, the system can generate substantial concurrent work beyond the caller's control.

Composing the inner Publisher with `flatMap` lets you bound concurrency:

~~~java
Flux<Order> orders =
    orderRepository.findRecent()
        .flatMap(
            order -> auditStream.eventsFor(order.id())
                .thenReturn(order),
            8
        );
~~~

This example limits active inner Publishers to at most eight concurrently. If each order must be processed sequentially, use `concatMap`. Keep in mind that concurrency and prefetch can still allocate internal buffers; choose limits based on the capacity of your database, connection pool, and downstream services.

Do not use nested `subscribe()` to bypass backpressure or create bulk "fire-and-forget" tasks. If work needs to run independently, place it into a bounded, durable job/message mechanism.

## 9. Reactor Context and Transactions Are Detached from the Caller

Reactor Context is tied to a subscription, not a global variable. It typically carries a correlation ID, security context, or data supporting reactive transactions.

Example of a chain carrying a correlation ID:

~~~java
Mono<OrderView> view =
    orderRepository.findById(orderId)
        .flatMap(order -> auditRepository.recordViewed(order)
            .thenReturn(toView(order)))
        .contextWrite(context ->
            context.put("correlationId", correlationId)
        );
~~~

The composed steps sit on the same subscription and can read the corresponding context via `deferContextual`.

If a callback calls `subscribe()` to create a new subscription, that subscription does not automatically inherit the caller's Reactor Context. Context must be propagated explicitly if truly needed, though for request-scoped workflows the right solution is usually keeping all Publishers in the same chain.

Reactive transactions are also tied to the subscription's context. For example:

~~~java
Mono<Void> createOrder(Order order) {
    return transactionalOperator.transactional(
        orderRepository.save(order)
            .flatMap(saved ->
                auditRepository.recordCreated(saved.id())
            )
    );
}
~~~

Operations participate in the transaction if they share the same transaction manager and transactional resource. If `auditRepository.recordCreated` is called via a nested `subscribe()`, it may run outside the caller's transaction and commit independently. This breaks all-or-nothing rollback expectations.

An independent subscription cannot be treated as part of a reactive transaction merely because it was created inside a callback of a transactional pipeline.

## 10. Distinguishing Request-Scoped Tasks from Background Work

Not every task needs to live within the HTTP request lifecycle. You need to define the business contract clearly:

- If the task is part of the request's result, compose it into the response Publisher.
- If the task can be aborted when the client leaves, let cancellation propagate to the source and clean up resources.
- If the task must continue after the client leaves, persist it as a durable job or message and let a dedicated worker own it.
- If the task is only lightweight metrics or logging, use an appropriate observation hook; avoid spawning a nested subscription for substantial asynchronous work.

### Request-Scoped Tasks

~~~java
Mono<OrderReceipt> placeOrder(OrderCommand command) {
    return customerRepository.findById(command.customerId())
        .switchIfEmpty(Mono.error(
            new CustomerNotFoundException(command.customerId())
        ))
        .flatMap(customer ->
            orderRepository.save(Order.from(command, customer))
        )
        .flatMap(saved ->
            inventoryService.reserve(saved)
                .thenReturn(OrderReceipt.from(saved))
        );
}
~~~

The caller or the WebFlux framework owns the subscription. If a step fails, the error propagates to the caller. If the request is cancelled before completion, cancellation can propagate to the currently active step. Side effects that have already committed still require idempotency/reconciliation policies.

### Tasks That Must Continue Independently

If a report export request must continue even if the client disconnects, persist the job and outbox entry before returning confirmation:

~~~java
Mono<JobAccepted> submitExport(ExportCommand command) {
    return transactionalOperator.transactional(
        exportJobRepository.create(command)
            .flatMap(job ->
                outboxRepository.append(ExportRequested.from(job))
                    .thenReturn(new JobAccepted(job.id(), "ACCEPTED"))
            )
    );
}
~~~

After the transaction commits, an outbox worker or message consumer processes the job. The worker has its own lifecycle, bounded retries, persistent state, and reconciliation mechanism. The HTTP request only receives a job ID; there is no need to keep a nested subscription alive after the response.

## 11. Subscribing at an Owned Consumption Boundary

An application needs places where it subscribes. What matters is that the subscription belongs to a component capable of managing its lifecycle and outcome.

Common boundaries include:

- Spring WebFlux consuming the Publisher returned by a controller.
- A reactive message listener framework receiving a Publisher and managing acknowledgement.
- An imperative worker integrating with a callback-only API that subscribes intentionally.
- The entry point of a batch or command-line application.
- A scheduler component triggering periodic tasks.

Example of an imperative worker owning a subscription:

~~~java
Disposable startReport(String reportId) {
    return reportService.generate(reportId)
        .doOnError(error ->
            log.error("Report {} failed", reportId, error)
        )
        .subscribe(
            report -> log.info("Report {} completed", report.id()),
            error -> log.error("Could not generate report {}", reportId, error)
        );
}
~~~

The worker must retain and manage the `Disposable` if cancellation is needed during shutdown. It must also decide retries, job status, metrics, and recovery. For critical work, an in-memory subscription is no substitute for a durable queue or job store.

Avoid subscribing inside controllers, business services, or repositories just to "make it run." Let those layers return Publishers up to the caller.

## 12. Commonly Overlooked Variants of Nested Subscriptions

Nested subscriptions do not only appear as an obvious `subscribe()` call. Watch out for the following patterns:

### Subscribing Inside doOnSuccess or doOnNext

~~~java
Mono<Order> order =
    orderRepository.findById(orderId)
        .doOnSuccess(value -> cacheClient.refresh(orderId).subscribe());
~~~

Observation hooks do not compose the cache Publisher. If the refresh belongs to the workflow, use `flatMap` or `then`.

### Subscribing Inside a Loop

~~~java
// Avoid: each element creates a separate subscription.
orders.doOnNext(order ->
    notificationClient.send(order).subscribe()
);
~~~

Use `flatMap` with appropriate concurrency:

~~~java
orders.flatMap(
    order -> notificationClient.send(order),
    16
);
~~~

### Subscribing Inside a Utility Method

~~~java
void recordMetricAsync(Order order) {
    metricsClient.publish(order).subscribe();
}
~~~

Calling it a utility method does not change ownership. If the Publisher must be awaited, return it to the caller. If it is droppable telemetry, use a suitable metric client or a bounded queue with an explicit drop policy.

### Subscribing Inside onErrorResume

~~~java
.onErrorResume(error -> {
    fallbackService.notifyFailure(error).subscribe();
    return Mono.empty();
})
~~~

The failure notification is detached from the pipeline. If you need to wait for the notification before completing recovery, compose it:

~~~java
.onErrorResume(error ->
    fallbackService.notifyFailure(error)
        .then(Mono.empty())
)
~~~

If you need to return a fallback value:

~~~java
.onErrorResume(error ->
    fallbackService.notifyFailure(error)
        .thenReturn(cachedResult)
)
~~~

## 13. Common Misconceptions

- **Inner `subscribe()` is just a shorthand:** It creates an independent subscription with its own lifecycle.
- **The outer pipeline waits for an internally subscribed Publisher:** Callbacks do not compose or await inner Publishers; use `flatMap` or `then`.
- **Outer `onErrorResume` catches errors from a separately subscribed inner Publisher:** Errors from an independent subscription do not pass through the outer Publisher.
- **Adding an error consumer fixes it properly:** An error consumer only handles errors in the separate subscription; the caller still does not wait for or control that work.
- **Cancelling the outer pipeline cancels all started work:** Nested subscriptions do not automatically receive cancellation from the parent subscription.
- **The final Subscriber's demand applies to every subscription:** Each subscription has its own demand; nested subscriptions can consume independently.
- **`doOnNext` is suitable for calling reactive services:** This hook is for observation; use composition operators to chain Publishers.
- **`map` can replace `flatMap`:** Mapping to an inner Publisher yields nested types such as `Mono<Mono<T>>`; `flatMap` is what composes it.
- **A new `subscribe()` shares the reactive transaction:** Transaction context is bound to the subscription; nested subscriptions can run outside the transaction.
- **Reactor Context is like a global `ThreadLocal`:** Context belongs to the subscription path and does not automatically propagate to a new subscription.
- **`subscribe()` without an error consumer still forwards errors to the caller:** Unhandled errors belong to the new subscription and go to Reactor's unconsumed-error handler.
- **Work that must outlive an HTTP request should use nested `subscribe()`:** Persist a job/outbox and delegate to a worker with an independent lifecycle.
- **`share()` automatically fixes ownership:** `share` can share an upstream among active Subscribers, but it does not create transactions, guarantee durable replay, or replace composition.

## 14. Practice Exercise

A service reads an order and then needs to write an audit log, update a cache, and send a notification. The audit and cache update must finish before the service returns a result; the notification must be persisted durably for a worker to send later, even if the client disconnects.

Redesign the API:

1. Should the service method return `Mono<OrderReceipt>` or `void`? Explain.
2. Which operator should compose the audit write and cache update if both must complete?
3. If the cache update depends on data returned by the audit, should you use `flatMap` or `zip`?
4. If the audit fails, how can the caller handle the error when the Publishers are properly composed?
5. Why does calling `subscribe()` inside `doOnNext` fail to satisfy the "must complete before returning the result" contract?
6. Where should the notification be stored so it continues after client disconnection?
7. If the caller cancels the request while the audit is running, how does cancellation propagate through the chain?
8. Write a `StepVerifier` test verifying that the audit error reaches the caller, and a test verifying that cancellation reaches the inner Publisher.
9. Identify the single boundary where the background worker consumes outbox events and manages delivery failures.

**Hint:** Return `Mono<OrderReceipt>`; compose audit and cache using `flatMap`/`then` or `Mono.when` depending on dependencies. Write the notification outbox inside the appropriate transaction, then let the worker process it after commit. Use `StepVerifier` to verify terminal errors and cancellation; do not create nested subscriptions for any step belonging to the response workflow.

## Conclusion

Calling nested `subscribe()` creates an independent subscription, causing the outer pipeline to lose control over the inner work's completion, errors, cancellation, demand, and context. If the inner Publisher belongs to the same business operation, compose it with `flatMap`, `then`, `Mono.when`, or `Mono.zip` so the caller has a unified signal path. If work must continue after the request ends, persist a durable job or outbox entry and let a separate worker own the subscription. Subscribe only at a consumption boundary responsible for managing lifecycle, errors, and resources; organizing code this way makes reactive APIs composable, testable, and operable.
