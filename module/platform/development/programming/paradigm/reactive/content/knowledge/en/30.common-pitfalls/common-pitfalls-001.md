# Forgetting to Subscribe or Discarding the New Chain Returned by an Operator

A common mistake when writing Project Reactor code is calling an operator and ignoring the publisher it returns, or creating a publisher without any subscription consuming it. On the surface, the code still contains `map`, `filter`, `doOnNext`, or `flatMap`, yet the expected behavior never occurs. The root cause lies in two core rules: publishers are built immutably, and most work only begins when there is a subscription.

Every operator such as `map`, `filter`, `doOnNext`, `onErrorResume`, or `publishOn` creates a new publisher describing the additional processing step. The operator does not mutate the source publisher in place. If you do not retain or compose that new publisher into the subscribed chain, the processing step is skipped. Similarly, calling a service that returns a `Mono`/`Flux` without returning that publisher to the caller, composing it into the pipeline, or subscribing at a clear ownership boundary means the work may never run.

## 1. A Publisher Is a Processing Pipeline Description, Not an Immediate Execution Command

When you write:

```java
Flux<String> names = Flux.just("an", "binh", "chi");
```

you create a publisher describing a data source. For typical cold sources, creating a publisher neither emits data nor invokes downstream callbacks. Only a subscription triggers the signal emission process:

```java
names.subscribe(System.out::println);
```

Operators also create publishers describing additional processing steps. For example:

```java
Flux<String> upperNames = names.map(String::toUpperCase);
```

`upperNames` describes a pipeline with an uppercase transformation step. The original `names` publisher retains its behavior of emitting lowercase strings. Reactor does not mutate the source object to attach an operator to it.

You can think of the processing chain as being assembled first, and then executed when subscribed:

```mermaid
flowchart LR
    A[Assembly: source] --> B[map] --> C[filter] --> D[subscribe]
    D --> E[Signals flow through operators]
```

Distinguishing between assembly and execution helps recognize why a line of code calls an operator yet its callback never runs.

## 2. Ignoring the New Publisher Makes the Operator Have No Effect

Here is a classic example:

```java
Flux<String> names = Flux.just("an", "binh", "chi");

names.map(String::toUpperCase); // The new publisher is discarded.

names.subscribe(System.out::println);
```

The output is still `an`, `binh`, `chi`. `map` returned a new `Flux<String>`, but the code did not store that result. The final subscription is created from `names`, so it has no knowledge that `map` was ever called.

Keep the returned publisher and subscribe to that publisher:

```java
Flux<String> upperNames = names.map(String::toUpperCase);

upperNames.subscribe(System.out::println);
```

Or compose directly into a single chain:

```java
names
    .map(String::toUpperCase)
    .filter(name -> name.startsWith("A"))
    .subscribe(System.out::println);
```

This rule applies to every operator that returns a new publisher, not just `map`:

```java
Flux<Integer> values = Flux.just(1, 2, 3, 4);

values.filter(value -> value % 2 == 0); // Discarded.
values.take(2);                         // Discarded.
values.onErrorResume(error -> Flux.empty()); // Discarded.

values.subscribe(System.out::println); // Still emits 1, 2, 3, 4.
```

If you want to filter, limit the number of elements, or recover from errors, use the publisher returned by that operator in the final chain.

## 3. Discarding doOnNext Also Loses the Callback

`doOnNext` is often used for logging or recording metrics. Even though the callback has side effects, the operator still returns a decorated publisher; the callback only runs when that publisher is subscribed to and emits `onNext`:

```java
AtomicInteger observed = new AtomicInteger();
Flux<Integer> source = Flux.just(10, 20, 30);

source.doOnNext(value -> observed.incrementAndGet()); // Discarded.

StepVerifier.create(source)
    .expectNext(10, 20, 30)
    .verifyComplete();

assertEquals(0, observed.get());
```

The publisher under test is `source`, not the publisher returned by `doOnNext`. Therefore, the callback is not registered in the subscription, and the counter remains 0.

The right way:

```java
Flux<Integer> observedSource = source
    .doOnNext(value -> observed.incrementAndGet());

StepVerifier.create(observedSource)
    .expectNext(10, 20, 30)
    .verifyComplete();

assertEquals(3, observed.get());
```

Or attach the operator directly where the publisher is passed:

```java
StepVerifier.create(
        source.doOnNext(value -> observed.incrementAndGet())
    )
    .expectNext(10, 20, 30)
    .verifyComplete();
```

`doOnNext` does not run if the publisher completes empty because there is no `onNext`. If you need to observe complete/error/cancel as well, consider `doFinally` or a hook suited to the signal you want to monitor.

## 4. Operators Return New Publishers Because Pipelines Are Composed Immutably

Operators form a chain of linked publishers. The fluent style looks like:

```java
Mono<OrderView> view = orderRepository.findById(orderId)
    .filter(Order::isVisible)
    .map(orderMapper::toView)
    .doOnNext(metrics::recordView);
```

Each operator takes the previous publisher and returns the next publisher. The `view` variable references the complete chain. When a caller subscribes to `view`, signals flow through the steps in the assembled order.

If you split steps into variables, always reassign the result:

```java
Mono<Order> pipeline = orderRepository.findById(orderId);
pipeline = pipeline.filter(Order::isVisible);
pipeline = pipeline.doOnNext(metrics::recordRead);
```

The snippet above is valid because each assignment replaces the variable reference with the new publisher. However, do not confuse this with the operator mutating the original publisher. A reference variable can be reassigned; the previous publisher object remains unchanged.

## 5. Calling a Service Without Connecting the Returned Publisher to the Chain

A similar mistake occurs when calling a service method that returns `Mono` or `Flux` and ignoring the result:

```java
Mono<Order> create(CreateOrder command) {
    orderRepository.save(Order.from(command)); // Not subscribed.
    return Mono.just(Order.from(command));
}
```

`save` returns a publisher representing the write operation. Without composing or subscribing to that publisher, the save operation usually does not run. Instead, the method returns another publisher that only emits an in-memory object, misleading the caller into thinking the order was saved.

Return the save publisher directly:

```java
Mono<Order> create(CreateOrder command) {
    return orderRepository.save(Order.from(command));
}
```

If you need to transform the save result, use `map`; if you need to call another publisher based on the result, use `flatMap`:

```java
Mono<OrderView> create(CreateOrder command) {
    return orderRepository.save(Order.from(command))
        .flatMap(saved -> auditRepository.save(AuditEntry.created(saved))
            .thenReturn(saved))
        .map(OrderView::from);
}
```

Here, the audit operation is part of the same subscription chain. Audit errors propagate to the caller; the caller can also cancel the chain according to the request lifecycle.

## 6. Choosing map, flatMap, or then Based on Return Type

One reason developers end up ignoring a publisher is choosing the wrong operator when a function returns another publisher:

```java
Mono<Mono<Receipt>> nested = orderRepository.save(order)
    .map(saved -> receiptService.create(saved));
```

`map` preserves the value returned by the mapper. Because the mapper returns `Mono<Receipt>`, the result becomes `Mono<Mono<Receipt>>`. The inner publisher has not been composed into the outer chain's work.

Use `flatMap` to flatten the inner publisher:

```java
Mono<Receipt> receipt = orderRepository.save(order)
    .flatMap(receiptService::create);
```

If the next step only needs to run after the previous publisher completes and does not need its payload, use `then`:

```java
Mono<Void> workflow = auditRepository.save(entry)
    .then(notificationService.send(notification));
```

If you need to emit a value after the operation completes, use `thenReturn`:

```java
Mono<Order> savedOrder = orderRepository.save(order)
    .flatMap(saved -> auditRepository.save(AuditEntry.created(saved))
        .thenReturn(saved));
```

| Need | Operator | Result |
| --- | --- | --- |
| Synchronously transform a payload | `map` | `Mono<R>` or `Flux<R>` |
| Produce the next publisher from a payload | `flatMap` | Flattened publisher |
| Wait for the previous publisher to complete, then run another | `then` | Type of the subsequent publisher |
| Wait for completion, then emit a fixed value | `thenReturn` | `Mono<R>` |
| Wait for completion, then run a multi-element stream | `thenMany` | `Flux<R>` |

You do not need to call `subscribe()` to flatten nested publishers. Choose the appropriate composition operator so the outer subscription owns the entire chain.

## 7. subscribe() Is an Execution Boundary, Not a Transformation Operator

Calling `subscribe()` creates a subscription and activates the publisher. It is a terminal action at an execution boundary, not an operator that returns a transformed publisher for further composition. Its overloads can return a `Disposable` so the caller can cancel the subscription:

```java
Disposable disposable = orderService.streamUpdates()
    .subscribe(
        update -> log.info("Update {}", update.id()),
        error -> log.error("Update stream failed", error)
    );
```

This snippet creates an independent subscription. It is appropriate inside a component that explicitly owns a background task—for example, a listener started when the application runs and disposed when the application stops. It is not appropriate to call in the middle of a request service or controller.

Do not write:

```java
Mono<Order> create(CreateOrder command) {
    Mono<Order> saved = orderRepository.save(Order.from(command));
    saved.subscribe(); // First subscription runs independently.
    return saved;      // Framework/caller may subscribe a second time.
}
```

With cold sources, each subscription typically triggers a new execution. The example above could save the order twice: once from `saved.subscribe()`, and a second time when the caller subscribes to the returned publisher. It also prevents errors from the first subscription from flowing through the returned publisher and prevents the caller from managing its cancellation.

The right approach is to simply return the publisher:

```java
Mono<Order> create(CreateOrder command) {
    return orderRepository.save(Order.from(command));
}
```

In WebFlux, return `Mono`/`Flux` from the controller so the framework owns the subscription. In services, compose publishers and let the calling layer decide when to execute.

## 8. Why Nested subscribe() Loses Errors and Cancellation

When you call `subscribe()` inside `map`, `doOnNext`, or `flatMap`, you create a subscription detached from the main chain:

```java
// Avoid this.
Mono<Order> result = orderRepository.save(order)
    .doOnSuccess(saved -> notificationService.send(saved).subscribe());
```

The `result` publisher can complete immediately after `save` finishes while the notification is still running independently. If the notification fails, that error does not become an error of `result`. If the caller cancels `result`, the notification subscription is not automatically cancelled either. Tests also struggle to wait for the notification to finish because it is no longer part of the publisher under test.

Compose the notification publisher into the chain:

```java
Mono<Order> result = orderRepository.save(order)
    .flatMap(saved -> notificationService.send(saved)
        .thenReturn(saved));
```

Now the resulting publisher only emits `saved` after the notification completes. If the notification fails, `result` emits an error; if downstream cancels, cancellation propagates to the inner publisher as supported by the source.

If the notification is not required for returning the response and needs background processing, hand it off to a component that owns background tasks or a queue/outbox with its own lifecycle and retry policy. Do not hide an independent subscription inside a request callback.

## 9. When Is Direct subscribe() Appropriate?

Applications still have places where a subscription must be started manually, but there must be a clear owner. For example, a background worker can hold a `Disposable`:

```java
final class EventWorker implements Disposable {
    private final Disposable subscription;

    EventWorker(EventService eventService) {
        this.subscription = eventService.events()
            .subscribe(
                this::handle,
                error -> log.error("Worker stopped", error)
            );
    }

    private void handle(Event event) {
        // Process event within worker scope.
    }

    @Override
    public void dispose() {
        subscription.dispose();
    }

    @Override
    public boolean isDisposed() {
        return subscription.isDisposed();
    }
}
```

This illustrates ownership: the component creates the subscription, defines error handling, and provides a disposal path. In a Spring application, starting/stopping the worker should be tied to bean lifecycle hooks such as `@PostConstruct`/`@PreDestroy` or an appropriate lifecycle mechanism. Do not spawn a new worker per request without managing count and cleanup.

If you only need to execute a publisher at the top level, you can use `subscribe` with an error handler and retain the `Disposable` if cancellation is needed. However, inside a controller, service, or pipeline that already returns a publisher, compose rather than subscribing yourself.

## 10. Cold Publishers Can Re-Run When Subscribed Multiple Times

A cold publisher typically creates a new execution for each subscriber. This is useful when each caller needs its own query execution, but it can cause repeated side effects if the same publisher is subscribed to multiple times:

```java
Mono<Order> save = orderRepository.save(order);

save.subscribe();
save.subscribe();
```

Two subscriptions can execute two saves. Do not treat a `Mono` variable as an already-running future or a cached result. It is a description of work; each subscription can trigger new work depending on the source type.

If you genuinely need to share an execution or cache a result, use an appropriate sharing mechanism such as `cache()` or `share()` after thoroughly understanding their semantics regarding lifecycle, errors, cancellation, and subscription timing. Do not use them merely to mask duplicate subscription bugs; first identify who owns the subscription and whether side effects are designed to be idempotent.

With hot publishers, a late subscriber may miss events already emitted before it subscribed. That is an issue of subscription timing and hot-source semantics, different from discarding a publisher returned by an operator. When diagnosing, determine whether the source is cold or hot before concluding that data was lost.

## 11. Using StepVerifier to Detect Discarded Operators

A small test can demonstrate that the source publisher and the post-operator publisher behave differently:

```java
@Test
void ignoredMapDoesNotChangeOriginalPublisher() {
    Flux<String> source = Flux.just("a", "b");

    source.map(String::toUpperCase); // Result is discarded.

    StepVerifier.create(source)
        .expectNext("a", "b")
        .verifyComplete();
}

@Test
void retainedMapPublisherAppliesTransformation() {
    Flux<String> source = Flux.just("a", "b");
    Flux<String> transformed = source.map(String::toUpperCase);

    StepVerifier.create(transformed)
        .expectNext("A", "B")
        .verifyComplete();
}
```

Tests should also verify that callbacks only run when the publisher has a subscription:

```java
AtomicInteger calls = new AtomicInteger();

Mono<String> pipeline = Mono.just("value")
    .doOnNext(value -> calls.incrementAndGet());

assertEquals(0, calls.get());

StepVerifier.create(pipeline)
    .expectNext("value")
    .verifyComplete();

assertEquals(1, calls.get());
```

Before `StepVerifier` subscribes, the callback has not run. After verification, the callback has been invoked exactly once. If a test calls `subscribe()` beforehand and then passes the same publisher to `StepVerifier`, a cold source may run twice; avoid creating redundant subscriptions in tests.

## 12. Diagnosing a Step That Appears to Have No Effect

When an operator or service call appears not to run, check the following in order:

1. **Is the return value retained?** Look for standalone calls to `map`, `filter`, `doOnNext`, `onErrorResume`, or `publishOn` without an assignment or without being returned/composed.
2. **Does the final publisher include that step?** Check whether the returned variable or the publisher passed to `StepVerifier`/the framework is the transformed chain.
3. **Is there a subscription?** Place `doOnSubscribe` at the point you want to observe and verify that the caller/framework owns the publisher.
4. **Are there demand and data?** Use `doOnRequest` and `doOnNext`; check whether a filter drops all elements or the source is waiting on I/O.
5. **Is there an unintended independent subscription?** Look for `subscribe()` or `block()` inside services/operators that could cause work to run twice or detach errors from the caller.
6. **Is the source cold or hot?** A late subscriber on a hot source may miss events emitted earlier.

You can add temporary hooks:

```java
Mono<Order> traced = orderRepository.findById(orderId)
    .doOnSubscribe(s -> log.debug("subscribed to order lookup"))
    .doOnRequest(n -> log.debug("requested {}", n))
    .doOnNext(order -> log.debug("received order {}", order.id()))
    .doFinally(signal -> log.debug("order lookup ended: {}", signal));
```

Place hooks on both sides of the suspected operator to determine whether subscriptions and signals flow through that step. Do not log sensitive data, and remove unnecessary diagnostic hooks after investigating.

## 13. Code Patterns to Spot During Review

| Code Pattern | Problem | Fix |
| --- | --- | --- |
| `source.map(this::convert); return source;` | Publisher after `map` is discarded | `return source.map(this::convert);` |
| `service.save(value); return Mono.just(value);` | Save publisher is not composed | `return service.save(value);` |
| `mono.doOnNext(this::audit);` | Audit callback is not on the subscribed publisher | Return/compose the publisher after `doOnNext` |
| `mono.map(x -> service.call(x));` | Creates a nested publisher | Use `flatMap` |
| `mono.doOnSuccess(x -> service.call(x).subscribe());` | Detached subscription, loses errors/cancellation | Use `flatMap` or `then` |
| `saved.subscribe(); return saved;` | May execute cold source twice | Return only the publisher |
| `source.block();` in WebFlux | Blocks thread and forces synchronous execution | Compose the publisher and return it to the framework |

During review, do not just check whether the code calls an operator. Trace the returned publisher value all the way to the final subscription point. Every operator must sit on the exact chain that the caller actually consumes.

## 14. Applying This in Services and WebFlux

In a service, return a publisher representing the entire business operation:

```java
Mono<OrderView> create(CreateOrder command) {
    return orderRepository.save(Order.from(command))
        .flatMap(saved -> auditRepository.save(AuditEntry.created(saved))
            .thenReturn(saved))
        .map(OrderView::from);
}
```

In a controller, return the publisher so WebFlux manages the subscription:

```java
@PostMapping("/orders")
Mono<ResponseEntity<OrderView>> create(@RequestBody Mono<CreateOrder> body) {
    return body
        .flatMap(orderService::create)
        .map(view -> ResponseEntity.status(HttpStatus.CREATED).body(view));
}
```

The framework subscribes when handling the request and propagates cancellation when the client disconnects, depending on server/transport capabilities. If the controller subscribes itself, the framework may send the response before the work completes and can no longer manage errors or cancellation for that subscription.

## 15. Principle for Keeping the Processing Chain Unbroken

Treat the result of every Reactor operator as a new publisher that must be retained. Connect synchronous steps with `map`/`filter`, connect reactive work with `flatMap` or `then`, and return the complete publisher to the layer that owns the subscription. Use `subscribe()` only at an independent execution boundary with a clear lifecycle, error handler, and disposal capability.

When a step "does not run," check whether the final publisher contains that operator before investigating schedulers or threads. When an operation runs twice, look for extra subscriptions and remember that cold publishers typically execute once per subscriber. When errors or cancellations fail to reach the caller, look for nested subscriptions. Keeping the publisher chain continuous allows Project Reactor to propagate data, errors, demand, and cancellation across an observable and testable lifecycle.
