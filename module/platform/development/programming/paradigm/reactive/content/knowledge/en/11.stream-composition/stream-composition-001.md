# Flattening Nested Streams and the Meaning of Asynchronous Mapping

In a reactive pipeline, a processing step often needs to call another operation that also returns a publisher. For example, given an order, you need to load delivery information; for each user, you need to load a list of orders; or from an event, you need to call an external service to obtain a result. When a mapper returns a `Mono` or `Flux`, regular mapping can produce a nested publisher. To wire the result of the inner operation into the outer stream, that structure must be flattened.

Reactor provides `flatMap`, `concatMap`, and `flatMapSequential` for different composition strategies. All of them take an input element, create an inner publisher, and emit elements from that publisher into the result stream. The differences lie in how the inner publishers are subscribed to, the level of concurrency, the emission order of results, and the amount of data that needs to be buffered. Understanding these differences helps design reactive Java pipelines that match the data contract and business requirements.

## 1. map transforms a value; flatMap wires a publisher

`map` takes a value and returns a new value. If the mapper function returns a publisher, that publisher becomes the payload of the outer stream itself:

```java
Mono<Order> order = orderRepository.findById(orderId);

Mono<Mono<Delivery>> nested = order.map(
    value -> deliveryClient.findForOrder(value.getId())
);
```

The type of `nested` is `Mono<Mono<Delivery>>`: the outer publisher emits an inner publisher object. The subscriber of the outer publisher only receives the `Mono<Delivery>` object; the delivery lookup operation has not yet been automatically wired into the outer signal chain.

If you use `flatMap`, the mapper still returns a publisher, but Reactor subscribes to the inner publisher and forwards its signals into the flattened result:

```java
Mono<Delivery> delivery = order.flatMap(
    value -> deliveryClient.findForOrder(value.getId())
);
```

The result type is `Mono<Delivery>`. The inner publisher can emit a delivery, complete empty, or emit an error; those signals are forwarded into the result publisher.

| Operator | Mapper function type | Typical result type | Meaning |
| --- | --- | --- | --- |
| `map` | `T -> R` | `Mono<R>` or `Flux<R>` | Synchronously transforms a value |
| `flatMap` | `T -> Publisher<R>` | `Mono<R>` or `Flux<R>` | Subscribes to the inner publisher and flattens signals |
| `concatMap` | `T -> Publisher<R>` | `Flux<R>` | Sequentially flattens in the order of the outer source |
| `flatMapSequential` | `T -> Publisher<R>` | `Flux<R>` | Runs inner publishers concurrently but emits results in the order of the outer source |

A useful rule of thumb is: `map` transforms the payload; `flatMap` transforms the payload into another reactive task and then wires the result of that task into the stream.

## 2. Why don't nested publishers run automatically?

Common cold publishers in Reactor describe work that will be executed when a subscription occurs. When the mapper of `map` creates a `Mono<Delivery>`, the outer pipeline only emits that `Mono` object as a value. It does not automatically subscribe to the returned publisher:

```mermaid
flowchart TD
    A[Mono<Order>] -->|map| B[Mono<Mono<Delivery>>]
    B --> C[Emits a Mono object]
    C --> D[Subscriber receives Mono<Delivery>]
    D -.-> E[Inner publisher is not yet subscribed]
```

With `flatMap`, Reactor subscribes to the inner publisher after receiving the outer element:

```mermaid
flowchart TD
    A[Mono<Order>] -->|flatMap| B[Mapper creates Mono<Delivery>]
    B --> C[Subscribe to inner publisher]
    C --> D[Forward onNext/onComplete/onError to result]
    D --> E[Flattened Mono<Delivery>]
```

This is especially important when working with APIs that return `Mono` or `Flux`. If you write `map` instead of `flatMap`, the application may accidentally return `Mono<Mono<T>>`, forcing the caller layer to subscribe again or causing the inner work to never execute. Avoid calling `subscribe()` inside a mapper to handle nesting; choose the appropriate flattening operator instead.

## 3. Flattening a single source with flatMap

`Mono.flatMap` is suitable when a single result determines the next publisher. For example, loading an order and then loading the delivery address:

```java
Mono<DeliveryAddress> address = orderRepository.findById(orderId)
    .flatMap(order -> addressRepository.findById(order.getAddressId()));
```

If the first `findById` completes empty, the mapper is not invoked and the result publisher also completes empty. If the order exists but the address does not, the inner publisher is empty so the final result is also empty. If either step emits an error, the error is forwarded downstream to the subscriber.

`flatMap` also allows combining multiple dependent operations:

```java
Mono<OrderView> view = orderRepository.findById(orderId)
    .flatMap(order -> customerRepository.findById(order.getCustomerId())
        .map(customer -> OrderView.from(order, customer)));
```

Here, the order is needed first to know the customer ID. Once the customer is available, `map` creates the view synchronously. Because the inner mapper returns `Mono<OrderView>`, the outer `flatMap` wires that publisher into the result. If the inner step only transforms a value synchronously, an inner `map` is the right choice.

If the inner operation only needs to complete and then return an already available value, you can use `thenReturn`:

```java
Mono<Order> authorizedOrder = orderRepository.findById(orderId)
    .flatMap(order -> paymentClient.authorize(order)
        .thenReturn(order));
```

`thenReturn(order)` ignores the payload of the payment publisher, waits for that publisher to complete, and then emits `order`. If payment fails, the error still propagates downstream; if payment completes empty normally, `thenReturn` still emits the order after completion.

## 4. Flattening multiple elements with flatMap

With `Flux<T>`, the mapper can create a publisher for each source element. `flatMap` subscribes to the inner publishers and merges their signals into a single `Flux`:

```java
Flux<Order> orders = orderRepository.findRecentOrders();

Flux<LineItem> items = orders.flatMap(
    order -> lineItemRepository.findByOrderId(order.getId())
);
```

Each order opens a `Flux<LineItem>`. The result is a single `Flux<LineItem>` containing items from the inner publishers. If an order has no items, its inner publisher completes empty and contributes no elements to the result.

Diagram illustrating interleaved emissions from inner publishers:

```text
Source orders:      ----●O1------●O2------●O3----|
Inner of O1:           --●a1----●a2--|
Inner of O2:                     -●b1----|
Inner of O3:                               --●c1--|
flatMap:            ------●a1-●b1-●a2----●c1----|
```

This is an illustrative emission timeline. With `flatMap`, inner publishers can be subscribed concurrently and elements can interleave according to when they become ready. The emission order of the result stream does not necessarily preserve the order of the outer source elements. If the mapper returns `Mono<R>`, each inner emits at most one element; the completion order of the inners can still differ from the input order.

## 5. flatMap does not automatically create new threads

The name `flatMap` often leads learners to think that each inner publisher always runs on a separate thread. That is not true. `flatMap` coordinates subscriptions and merges signals; which thread executes the work depends on the source, schedulers, and scheduler-switching operators in the pipeline.

For example, `Mono.just(value)` emits synchronously right on the subscribing thread. `Mono.fromCallable(...)` also executes on the subscribing thread if there is no thread-switching scheduler. To isolate a blocking call, an appropriate scheduler must be placed:

```java
Flux<UserView> views = userIds.flatMap(userId ->
    Mono.fromCallable(() -> legacyUserClient.findBlocking(userId))
        .subscribeOn(Schedulers.boundedElastic())
        .map(userMapper::toView)
);
```

`subscribeOn` places the execution of the callable source onto `boundedElastic`. `flatMap` allows multiple inner publishers to make progress concurrently, but concurrency should be bounded according to service capacity and thread pools. If the API client is already reactive and non-blocking, there is no need to wrap it in `fromCallable` or mechanically switch to `boundedElastic`.

A mapper returning `Mono` does not automatically mean an asynchronous operation in the sense of running on a different thread. A publisher may complete immediately, emit synchronously, or wait for I/O. Identify the actual characteristics of the source rather than relying on the operator name.

## 6. Limiting concurrency and prefetch

`flatMap` has overloads that accept `concurrency` and `prefetch`:

```java
Flux<Result> results = requests.flatMap(
    request -> remoteService.execute(request),
    8,   // maximum concurrency for active inners
    16   // prefetch for each multi-element inner publisher
);
```

`concurrency` limits the number of inner publishers subscribed concurrently. When an inner completes, the operator can subscribe to the next inner. This limit helps avoid sending too many requests to an external service or spawning too many tasks at the same time.

`prefetch` controls the number of elements requested in advance from each inner publisher in operators that support prefetch. It affects how much data can sit in queues and the latency between producer and consumer. `prefetch` is neither a thread count nor a limit on the total number of elements for the entire pipeline.

When choosing concurrency, consider HTTP connection limits, database query limits, external service quotas, and downstream processing capacity. Too high a value can cause overload or increase queued data in memory. Too low a value can reduce throughput when inners frequently wait on I/O.

## 7. Comparing flatMap, concatMap, and flatMapSequential

All three operators flatten nested publishers, yet provide different guarantees:

| Operator | How inners are subscribed | Result order | Characteristics |
| --- | --- | --- | --- |
| `flatMap` | Can subscribe to multiple inners concurrently | May interleave and differ from source order | Optimizes flexibility/concurrency when order does not need to be preserved |
| `concatMap` | Processes inners sequentially; next inner is wired after the previous completes | Preserves source order | Predictable, suitable when order matters or only one inner should run at a time |
| `flatMapSequential` | Can subscribe to multiple inners concurrently | Emits results in source order | Increases concurrency but may need to buffer results of inners that complete early |

Example of three ways to process the same source:

```java
Flux<String> unordered = userIds.flatMap(userService::loadName);

Flux<String> orderedOneAtATime = userIds.concatMap(userService::loadName);

Flux<String> orderedConcurrent = userIds.flatMapSequential(
    userService::loadName,
    8
);
```

Suppose the first user takes a long time, while the second user completes quickly:

```text
Source:                  ----●U1----●U2----|
Inner U1:                   ----------------●A|
Inner U2:                            --●B|

flatMap:                 ----------------●B--●A|
concatMap:               ----------------●A--●B|
flatMapSequential:       ----------------●A--●B|
```

`flatMap` can emit `B` before `A`. `concatMap` does not start processing U2 until inner U1 completes. `flatMapSequential` can start both inners, but holds `B` in a buffer until the result of U1 has been emitted, and only then emits `B`.

Preserving order can increase memory usage and latency. If the first inner is slow, subsequent inners—even if already completed—must wait in `flatMapSequential`. `concatMap` avoids multiple simultaneously active inners, but throughput may be lower when tasks are primarily I/O-bound. Choose based on ordering and load requirements, not just the operator name.

## 8. How are errors from inner publishers propagated?

By default, if an inner publisher emits `onError`, the flattening pipeline terminates with an error and active inners may be cancelled. Elements already emitted before the error have already reached downstream; the error does not retract them.

```java
Flux<UserView> views = userIds.flatMap(userId ->
    userService.load(userId)
        .map(userMapper::toView)
);
```

If loading one user fails, `views` terminates with an error by default. When the business logic allows skipping a failed user and continuing with the rest, place error handling inside the mapper so each inner recovers independently:

```java
Flux<UserView> views = userIds.flatMap(userId ->
    userService.load(userId)
        .map(userMapper::toView)
        .onErrorResume(error -> {
            log.warn("Skipping user {} due to data loading error", userId, error);
            return Mono.empty();
        })
);
```

Here, an error in one inner is turned into an empty completion for that inner; other inners can still proceed. If `onErrorResume` is placed after `flatMap`, it handles errors of the entire merged stream and can replace the whole pipeline with a fallback publisher. These two positions have different scopes of impact.

Some operators have delay-error variants, allowing errors to be collected and delaying terminal error emission until the other inners finish. Only use them when the business contract requires it; delay-error does not mean errors disappear, and it may hold resources longer while waiting for other inners.

## 9. Cancellation propagates to active inners

When downstream cancels the subscription of a flattening pipeline, Reactor propagates cancellation to the inner publishers being managed. Sources that support cancellation can stop emitting and release resources. With blocking operations or libraries that do not support cancellation, the underlying work may still continue even though the subscriber no longer receives results.

A concurrency limit bounds the number of active inners at one time, but does not replace per-call timeouts. If an inner never completes, it can hold a concurrency slot and slow down processing of subsequent elements. Place timeouts at the right operation boundaries and decide whether a timeout should fail the whole pipeline or be recovered individually for that inner.

## 10. Combining single-element and multi-element publishers

The mapper of `Flux.flatMap` can return either `Mono<R>` or `Flux<R>`. With `Mono<R>`, each outer element produces at most one result; with `Flux<R>`, each outer element can produce multiple results:

```java
// Each user ID produces at most one profile.
Flux<User> users = userIds.flatMap(userRepository::findById);

// Each account ID can produce multiple transactions.
Flux<Transaction> transactions = accountIds.flatMap(
    transactionRepository::findByAccountId
);
```

If you need to turn a `Mono<T>` into a `Flux<R>` after an asynchronous operation completes, you can use `flatMapMany`:

```java
Flux<LineItem> items = orderRepository.findById(orderId)
    .flatMapMany(order -> lineItemRepository.findByOrderId(order.getId()));
```

`flatMapMany` makes it explicit that the outer source has at most one order, while the resulting publisher can emit multiple items. If the order does not exist, the mapper does not run and the result is an empty `Flux`.

## 11. Testing order and concurrency with StepVerifier

`StepVerifier` helps verify the elements actually observed downstream. With synchronous sources, you can directly assert the flattened result:

```java
StepVerifier.create(
        Flux.just(1, 2, 3)
            .flatMap(value -> Flux.just(value, value * 10))
    )
    .expectNextCount(6)
    .verifyComplete();
```

When testing ordering, use publishers with controlled completion times to avoid relying on random scheduling. For example, `concatMap` must preserve source order even if a later inner completes faster; `flatMapSequential` also preserves output order while allowing inners to run concurrently. With `flatMap`, only assert order if the source and inners actually guarantee that order.

You can use `StepVerifier.withVirtualTime` for virtual-time scheduler-based publishers, or create test publishers with `Sinks.One`/`TestPublisher` to actively complete inners in a desired order. When testing concurrency, measure the peak number of concurrent inners and verify it does not exceed the configured limit. Do not use arbitrary `Thread.sleep` to force ordering, as tests will become flaky.

## 12. Choosing an operator according to the business contract

Use `map` when an element is transformed into a new value directly inside the mapper function. Use `flatMap` when an element opens another publisher and the result of that publisher needs to be wired into the stream. If source order must be preserved and only one inner should be processed at a time, choose `concatMap`. If you want to process multiple inners concurrently while still emitting in source order, choose `flatMapSequential` and accept the potential buffering cost.

Do not treat `flatMap` as a way to automatically spawn threads. Configure schedulers at the source or operation that requires thread switching; set concurrency limits according to service capacity; define error policies for each inner; and verify cancellation and timeouts. Once you understand data type structures and the lifecycle of inner publishers, flattening nested streams becomes a clear, controllable way to compose in reactive Java applications.
