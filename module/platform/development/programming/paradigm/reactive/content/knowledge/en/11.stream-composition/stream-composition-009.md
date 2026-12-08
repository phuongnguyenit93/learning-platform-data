# Coordinating Completion Signals Without Retaining Values

In many workflows, what matters is knowing that all tasks have finished, rather than collecting each task's result. For instance, after saving an order, a system may concurrently write an audit log, update a search index, and emit an internal event. If these operations only return a completion signal, combining them into a data tuple is unnecessary. Reactor provides `Mono.when` and related operators to coordinate the lifecycle of multiple Publishers without retaining `onNext` values as an aggregated result.

This lesson belongs to the **Stream Composition** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is coordinating completion signals, distinguishing concurrent execution from sequential execution, and selecting a policy when one branch fails.

After this lesson, you will be able to:

- Explain why `Mono<Void>` represents completion without a value.
- Use `Mono.when` to wait for multiple Publishers to finish without combining output data.
- Choose `whenDelayError` when waiting for all branches to finish before reporting errors.
- Use `then`, `thenEmpty`, `thenMany`, and `thenReturn` to chain steps after a completion signal.
- Distinguish `when` from `zip` and choose operators according to business goals.
- Test completion, error, cancellation, and execution order using `StepVerifier`.

## 1. When you only need to know that work is done

Consider an order-processing workflow. After receiving a command, the service needs to save the order, write an audit record, and refresh the search index. Each operation can return `Mono<Void>` because the caller only needs to know whether the operation succeeded or failed.

```java
Mono<Void> saveOrder(Order order) {
    return orderRepository.save(order).then();
}

Mono<Void> writeAudit(Order order) {
    return auditRepository.append(order).then();
}

Mono<Void> refreshIndex(Order order) {
    return searchIndex.refresh(order.id());
}
```

`Mono<Void>` is a Publisher that completes without emitting an `onNext` value. It can still terminate normally with `onComplete` or terminate with `onError`. `Void` here indicates there is no payload to consume; it does not mean the Publisher lacks an outcome in terms of state.

If the three operations need to start without depending on each other's results, we can coordinate them using `Mono.when`:

```java
Mono<Void> finalizeOrder(Order order) {
    return Mono.when(
        saveOrder(order),
        writeAudit(order),
        refreshIndex(order)
    );
}
```

When subscribing to `finalizeOrder`, Reactor subscribes to the sources passed into `when`. The resulting Mono completes only when all sources complete successfully. Values emitted from the sources are ignored; the aggregated result is solely a completion or error signal.

`when` does not automatically spawn threads or force sources to run in parallel on separate schedulers. It coordinates subscriptions. If each source performs asynchronous work or has its own scheduler, the tasks can make progress concurrently. If a source performs blocking work right on the subscribing thread, the subscribe operation can be blocked. Choose appropriate schedulers for blocking work and preserve the semantics of each source.

## 2. `Mono.when`: waiting for all sources to complete

`Mono.when(Publisher<?>...)` accepts multiple Publishers, subscribes to them, and creates a `Mono<Void>` representing that all sources have completed. `onNext` data from the sources is ignored; `when` does not create a tuple holding those values.

```java
Mono<Void> completed = Mono.when(
    sendMetrics(),
    writeAuditLog(),
    updateCache()
);
```

Several important characteristics:

- Each Publisher is subscribed when `completed` is subscribed.
- If all sources complete normally, `completed` emits `onComplete`.
- An empty source is treated as having completed successfully; it does not prevent `when` from completing.
- If one source reports an error, `when` terminates with an error and cancels the remaining sources under fail-fast policy.
- If downstream cancels the subscription, source subscriptions are cancelled via Reactor's cancellation mechanism.

Example with sources that emit values when you only need to wait for them to finish:

```java
Mono<Void> refreshAll = Mono.when(
    loadCustomers().doOnNext(this::warmCustomerCache),
    loadProducts().doOnNext(this::warmProductCache),
    loadPrices().doOnNext(this::warmPriceCache)
);
```

Elements are still processed inside `doOnNext`, yet `refreshAll` emits no customer, product, or price lists. It solely represents the completion status of the three branches.

### No need to retain values to zip tuples

`Mono.zip` is appropriate when values from each source are needed to build a new result:

```java
Mono<Dashboard> dashboard = Mono.zip(
    loadRevenue(),
    loadActiveUsers(),
    Dashboard::new
);
```

Conversely, if you only need to wait for all three operations to complete:

```java
Mono<Void> refreshDashboard = Mono.when(
    recalculateRevenue(),
    refreshActiveUsers(),
    clearDashboardCache()
);
```

Do not use `zip` merely to wait for `Mono<Void>`s. `Mono<Void>` emits no `onNext` value, so `zip` has no values from each branch to construct a tuple; the combination can complete empty. `when` is designed for coordinating completion without needing payloads.

| Need | Suitable operator | Result |
|---|---|---|
| Need one value from each source | `Mono.zip` / `Flux.zip` | Tuple or combined value. |
| Only need all sources to complete | `Mono.when` | `Mono<Void>`. |
| Need to chain step B after A completes | `then` / `thenEmpty` | Publisher of the next step. |
| Need to run a multi-element stream after A | `thenMany` | `Flux` of the next step. |

## 3. Error handling: fail-fast or wait for all branches to end

When coordinating multiple operations, the error policy must be chosen explicitly. By default, `Mono.when` uses fail-fast behavior: when one source reports an error, the resulting Mono reports an error and the remaining sources are cancelled. This fits when remaining tasks do not need to continue once the workflow has failed.

```java
Mono<Void> updateCustomerViews(Customer customer) {
    return Mono.when(
        updateSearchDocument(customer),
        invalidateCustomerCache(customer.id()),
        publishCustomerChanged(customer)
    );
}
```

If one branch fails, other branches may receive cancellation. This does not guarantee that an external operation already started will be rolled back. For HTTP requests, sent messages, or writes already accepted by a database, reactive cancellation does not undo effects that have already happened. If atomicity is needed, use transactions or a compensating workflow appropriate to the system.

### `Mono.whenDelayError`: waiting for every branch to end before reporting errors

There are situations where you want to give all branches a chance to complete, even if one or more branches fail. `Mono.whenDelayError` delays emitting the aggregated error until the sources have finished.

```java
Mono<Void> runAllMaintenanceTasks() {
    return Mono.whenDelayError(
        compactDatabase(),
        rebuildSearchIndex(),
        rotateAuditFiles()
    );
}
```

If every source succeeds, the result completes normally. If one or more sources error, Reactor waits for the remaining sources to finish before emitting the error. When multiple errors occur, they can be aggregated into a composite exception; callers should inspect the cause and component errors according to Reactor's exception API.

The differences:

| Situation | `Mono.when` | `Mono.whenDelayError` |
|---|---|---|
| All sources complete successfully | Completes | Completes |
| One source errors | Reports error early and cancels remaining sources | Records error, continues waiting for remaining sources to finish |
| Multiple sources error | Usually the first error triggers fail-fast termination | Can aggregate multiple errors after all sources finish |
| Downstream cancels | Cancels sources | Cancels sources |

Only use `whenDelayError` when the remaining branches truly should continue after one branch fails. If one branch depends on the result or state of another branch, letting them continue may be unsafe.

### Recovering from errors before coordinating

If a branch's error can be turned into a successful state under business policy, handle it on that branch before passing it into `when`:

```java
Mono<Void> refreshViews(Customer customer) {
    Mono<Void> optionalCache = invalidateCache(customer.id())
        .onErrorResume(CacheUnavailableException.class, error -> {
            log.warn("Cache is unavailable", error);
            return Mono.empty();
        });

    return Mono.when(
        updateSearchDocument(customer),
        optionalCache,
        publishCustomerChanged(customer)
    );
}
```

In the example, a cache error is logged and converted into an empty completion; the remaining two branches are still coordinated. Only recover from an error when the business logic accepts that outcome. Avoid using `onErrorResume(error -> Mono.empty())` broadly, as it can mask serious failures.

## 4. Chaining sequential steps with `then`

`then` ignores values from the preceding Publisher and subscribes to the next Publisher only after the previous source completes normally. It helps express a sequence of operations where intermediate data results are not needed.

```java
Mono<Void> processOrder(Order order) {
    return validateOrder(order)
        .then(saveOrder(order))
        .then(writeAudit(order))
        .then(refreshIndex(order));
}
```

The order is validate, save, audit, refresh. Each step begins only after the previous step completes. If `validateOrder` or a subsequent step reports an error, subsequent steps are not subscribed.

### `thenReturn`: complete and emit a fixed value

If the prior step only returns a completion signal but the caller needs a confirmation value, use `thenReturn`:

```java
Mono<String> createOrder(Order order) {
    return saveOrder(order)
        .thenReturn(order.id());
}
```

The value `order.id()` is emitted after `saveOrder` completes normally. If saving errors, the value is not emitted and the error continues propagating downstream.

### `thenEmpty`: chaining with a valueless Publisher

`thenEmpty` makes it explicit that the next step also only needs to complete:

```java
Mono<Void> completeShipment(Shipment shipment) {
    return reserveCarrier(shipment)
        .thenEmpty(sendDispatchCommand(shipment));
}
```

`sendDispatchCommand` is subscribed only after `reserveCarrier` completes. If the first step is empty yet completes normally, the next step still runs; empty is a successful completion, not an error.

### `thenMany`: chaining with a multi-element stream

When the subsequent step emits multiple elements, use `thenMany`:

```java
Flux<InvoiceLine> invoiceLines(String invoiceId) {
    return authorizeInvoice(invoiceId)
        .thenMany(loadInvoiceLines(invoiceId));
}
```

`loadInvoiceLines` is subscribed only after `authorizeInvoice` completes. Values from the preceding Publisher are ignored; elements from `loadInvoiceLines` become the output of the pipeline.

`then`, `thenEmpty`, and `thenMany` do not run in parallel on their own. They express sequential dependency: the later step awaits completion of the earlier step.

## 5. Combining parallel and sequential steps in the same workflow

A real-world workflow often involves both kinds of relationships. For example, after saving an order, cache and search index can be updated concurrently; only after both finish is a notification sent.

```java
Mono<Void> completeOrder(Order order) {
    Mono<Void> save = saveOrder(order);

    Mono<Void> updateProjections = Mono.when(
        invalidateOrderCache(order.id()),
        refreshOrderIndex(order.id())
    );

    return save
        .then(updateProjections)
        .then(sendOrderConfirmation(order));
}
```

This pipeline has three stages:

1. `saveOrder` completes first.
2. Cache and search index are subscribed within the same stage coordinated by `when`; the pipeline waits for both to complete.
3. Only after that is `sendOrderConfirmation` subscribed.

If one projection update branch fails, `when` defaults to fail-fast; the confirmation notification is not sent. If the business requirement is to always attempt both projection updates before reporting an error, `when` can be replaced with `whenDelayError`.

Flow diagram:

```text
          saveOrder
              |
          onComplete
              |
        +-----+-----+
        |           |
 invalidateCache  refreshIndex
        |           |
        +-----+-----+
              |
        both complete
              |
      sendConfirmation
              |
          onComplete
```

Coordinating completion does not mean independent operations are guaranteed to run on two separate threads. If true concurrency is needed for blocking tasks, offload each branch onto an appropriate scheduler. With non-blocking reactive I/O, branches can progress together without needing a dedicated thread per branch.

## 6. Empty, error, and non-terminating sources in `when`

Sources participating in `when` retain their own Reactive Streams semantics:

- **Empty:** treated as successful completion. `Mono.when(Mono.empty(), task())` still waits for `task()`.
- **Error:** with `when`, an error fails the result early and remaining branches are cancelled; with `whenDelayError`, the error is delayed until branches finish.
- **Never:** emits no signals and does not complete, so `when` will wait on that branch forever without an external timeout or cancellation.

Example of bounding time for an entire group of operations:

```java
Mono<Void> boundedRefresh = Mono.when(
    refreshCatalog(),
    refreshPricing(),
    refreshRecommendations()
).timeout(Duration.ofSeconds(10));
```

If the whole group does not complete within the deadline, `timeout` emits a timeout error and cancels the upstream subscription. This is a time limit for the entire group, not an independent timeout for each branch. If each branch needs its own deadline, place timeout on each Publisher before passing it to `when`.

```java
Mono<Void> boundedEach = Mono.when(
    refreshCatalog().timeout(Duration.ofSeconds(4)),
    refreshPricing().timeout(Duration.ofSeconds(6)),
    refreshRecommendations().timeout(Duration.ofSeconds(8))
);
```

When a branch times out inside `when`, default behavior is fail-fast and remaining branches may be cancelled. If using `whenDelayError`, one branch's timeout is recorded as an error and remaining branches are awaited to finish.

## 7. Testing completion coordination with StepVerifier

`StepVerifier` allows verifying terminal signals without needing to receive payloads.

### Waiting for multiple sources to complete

```java
StepVerifier.create(Mono.when(
        Mono.delay(Duration.ofMillis(20)).then(),
        Mono.delay(Duration.ofMillis(40)).then()
    ))
    .verifyComplete();
```

The result completes only after the slower branch. No values are emitted from `Mono.when`.

### Fail-fast error

```java
StepVerifier.create(Mono.when(
        Mono.delay(Duration.ofMillis(20)).then(),
        Mono.delay(Duration.ofMillis(10))
            .then(Mono.error(new IllegalStateException("failed")))
    ))
    .expectErrorMessage("failed")
    .verify();
```

The test verifies that the error propagates to the subscriber. You can add `doOnCancel` to the remaining branch to verify cancellation if testing the cancellation policy.

### Sequential chaining with `then`

```java
AtomicInteger order = new AtomicInteger();

Mono<Void> first = Mono.fromRunnable(() -> order.compareAndSet(0, 1));
Mono<Void> second = Mono.fromRunnable(() -> order.compareAndSet(1, 2));

StepVerifier.create(first.then(second))
    .verifyComplete();

assertThat(order.get()).isEqualTo(2);
```

The example uses simple state to illustrate that the second step runs only after the first step finishes. In real tests, mocks or `PublisherProbe` can be used to verify the next Publisher is subscribed at the right moment.

### Testing `whenDelayError`

```java
StepVerifier.create(Mono.whenDelayError(
        Mono.delay(Duration.ofMillis(10))
            .then(Mono.error(new IllegalStateException("first"))),
        Mono.delay(Duration.ofMillis(30)).then()
    ))
    .expectError()
    .verify();
```

The second branch still gets time to complete before the aggregated error is emitted. If you need to verify component errors, inspect the exception type and cause list according to the Reactor version in use.

### Testing timeout for a group

```java
StepVerifier.withVirtualTime(() ->
        Mono.when(Mono.never())
            .timeout(Duration.ofSeconds(5))
    )
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify();
```

Virtual time helps verify deadlines without waiting in real time. Create the pipeline inside the supplier passed to `withVirtualTime` so the virtual scheduler is applied in time.

## 8. Common mistakes

| Wrong approach | Consequence | Fix |
|---|---|---|
| Using `zip` for multiple `Mono<Void>`s | Sources emit no values to build a tuple; the combination can be empty. | Use `Mono.when` to coordinate completion. |
| Thinking `when` returns source values | `onNext` values are ignored; the result is `Mono<Void>`. | Use `zip` if data results are needed. |
| Thinking `when` spawns a thread per branch | Blocking sources can block the subscribing thread. | Offload blocking work onto an appropriate scheduler. |
| Using `when` while expecting all branches to continue after an error | Fail-fast can cancel remaining branches. | Use `whenDelayError` when waiting for all branches to finish is needed. |
| Using `whenDelayError` for branches that should not continue after an error | Dependent tasks may still run while state has already failed. | Identify dependencies and choose fail-fast or per-branch error handling. |
| Using `then` when upstream values need to be kept | `then` ignores the previous source's values. | Use `flatMap` or `zip` if the next step needs that data. |
| Thinking empty is an error so `then` will not run | Empty is normal completion, so the next step is still subscribed. | Use `switchIfEmpty` if a separate branch for empty is needed. |
| Omitting timeout for a branch that may be never | `when` or a `then` chain may wait forever. | Place timeouts according to group or per-branch deadlines. |

## 9. Operator selection checklist

Before composing Publishers, determine:

- Are values needed from each source, or do you only need to know they completed?
- Can independent operations be subscribed within the same stage?
- Does the next step depend on completion of the previous step?
- When one branch fails, should other branches be cancelled or continue until finished?
- Can any branch be empty or never?
- Is a shared deadline needed for the group or individual deadlines for each branch?
- Can cancellation stop external work, or are compensation/transaction mechanisms needed?
- Have tests verified completion, error, cancellation, and subscription order?

When completion signals are coordinated properly, a reactive pipeline can drive independent operations and dependent steps cleanly without constructing tuples or retaining unneeded payloads. `when` suits waiting on multiple sources, `whenDelayError` suits collecting error outcomes after all branches finish, and `then` along with its variants chains steps in completion order.
