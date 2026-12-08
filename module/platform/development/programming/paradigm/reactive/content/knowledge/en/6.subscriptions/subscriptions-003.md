# Subscriptions

## Subscribing Inside Operators and Why It Creates Detached Streams

In the **REACTIVE_PROGRAMMING** module, we build applications around asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. With Java Reactor, `Mono` and `Flux` allow describing processing steps using operators, controlling schedulers, handling errors, and testing pipelines. An important rule for keeping pipelines predictable is: **do not arbitrarily call `subscribe()` inside an operator when that work belongs to the same business workflow**.

A `subscribe()` call starts an independent processing session. Placing it inside `map`, `doOnNext`, or another operator's callback typically creates a child stream detached from the outer stream. The outer stream may complete while the child stream is still running; errors and cancellation of the child stream also do not automatically propagate back to the outer stream. Understanding this mechanism helps avoid lost information, duplicate side effects, overload, and hard-to-test code.

### Learning Objectives

After this lesson, you will be able to:

- Explain why calling `subscribe()` inside an operator creates an independent subscription.
- Distinguish observation callbacks from asynchronous tasks that must be composed into the pipeline.
- Choose `flatMap`, `concatMap`, `flatMapSequential`, `then`, or `when` to compose child Publishers.
- Identify error, backpressure, ordering, cancellation, and lifecycle issues caused by nested subscriptions.
- Determine the appropriate place to subscribe at application boundaries.
- Know how to manage a detached background task when the business logic genuinely requires one.

## 1. Subscription Is the Starting Point of Execution

A Publisher describes a source of signals and how data is emitted. When a Subscriber subscribes, the Publisher establishes a Subscription; the Subscriber can then request data via `request(n)` or cancel via `cancel()`.

In Reactor, operators such as `map`, `filter`, and `flatMap` create new Publishers. They usually only describe how signals will be transformed or combined. Execution begins when a Subscriber subscribes to the chain.

~~~java
Mono<Order> order = orderRepository.findById(orderId)
    .filter(Order::isValid)
    .map(this::enrich);
~~~

The code above assembles a pipeline. No Subscriber is created by that code alone. When the caller subscribes or a reactive framework subscribes on the caller's behalf, the steps in the chain execute according to demand.

`subscribe()` is a terminal operation in typical usage APIs: it registers a Subscriber and starts consuming the Publisher. Example:

~~~java
orderRepository.findById(orderId)
    .subscribe(order -> log.info("Order: {}", order.id()));
~~~

This call creates a subscription. In Reactor, convenience overloads of `subscribe` typically request unbounded data (`Long.MAX_VALUE`) and return a `Disposable` so the subscription can be cancelled. Without retaining the `Disposable`, the calling code usually has no direct handle left to control that session's lifecycle.

Therefore, where `subscribe()` is called carries architectural significance. A subscription at the application boundary can be a sensible starting point. A subscription created repeatedly inside a per-element callback is usually a sign that part of a workflow is being detached from the main pipeline.

## 2. Nested Subscriptions Create Detached Streams

Consider an order processing pipeline. For each order, the application needs to call an inventory service to reserve stock:

~~~java
Flux<Order> orders = orderRepository.findPending();

orders.doOnNext(order ->
    inventory.reserve(order).subscribe()
);
~~~

Suppose `inventory.reserve(order)` returns `Mono<Void>`. When `doOnNext` receives an order, the callback calls `subscribe()` on the child Publisher. This call creates another subscription and starts the reservation task. The `orders` pipeline does not receive the child Publisher as part of its outcome.

~~~mermaid
flowchart TD
    A[orders Publisher] --> B[doOnNext callback]
    B --> C[subscribe to inventory.reserve]
    C --> D[Independent child subscription]
    D --> E[Reserve inventory]
    A --> F[Outer pipeline continues]
    F --> G[orders stream completes]
~~~

The two branches in the diagram have separate lifecycles. The outer pipeline only knows that the callback called `subscribe()`; it does not know when the child Publisher finishes, whether it errors, or how it gets cancelled.

This leads to several consequences:

- **Not waiting for child work:** `doOnNext` returns immediately after calling `subscribe()`. The outer stream can emit the next order or complete before the inventory operation finishes.
- **Errors detached from the outer stream:** an error from `inventory.reserve` is emitted in the child subscription. It does not automatically become an `onError` on `orders`, because the child Publisher is not composed into the outer chain.
- **Cancellation does not propagate downward:** when the outer subscription is cancelled, the child subscription is not automatically cancelled along with it. The child task may keep running.
- **Uncoordinated backpressure:** the outer Subscriber's demand does not bound how many child subscriptions are created in the intended way. Each convenience `subscribe()` can request unbounded data from its child Publisher.
- **Hard to guarantee ordering:** child operations may finish in a different order than the incoming order sequence.
- **Hard to test and observe:** tests on the outer Publisher may complete before child tasks finish, so test results no longer fully represent the workflow.

A nested subscription is not always syntactically wrong. It can intentionally create a detached task. The issue is using it unintentionally for work that still needs to belong to the same business process.

## 3. Why `doOnNext` Is Not the Place to Compose Child Publishers

`doOn...` operators are designed to observe signals or perform small synchronous actions such as logging, incrementing a metric, or updating a counter. The callback of `doOnNext` takes an element and returns `void`; it does not use any Publisher value the callback might create.

~~~java
orders
    .doOnNext(order -> {
        metrics.incrementOrders();
        inventory.reserve(order); // Only creates a Publisher; not yet subscribed.
    });
~~~

If `reserve` returns `Mono<Void>`, the method call may merely create a Publisher describing the operation. Because that Publisher is neither subscribed to nor composed, the work may never run. If the callback writes `inventory.reserve(order).subscribe()`, the work starts but is detached from the outer pipeline.

Neither approach expresses the asynchronous relationship the workflow needs. Distinguish among these:

| Requirement | Appropriate operator or approach |
|---|---|
| Log or increment synchronous metrics upon receiving an element | `doOnNext` |
| Transform an element synchronously | `map` |
| For each element, invoke a child Publisher and await the result | `flatMap` |
| Run child Publishers sequentially in source order | `concatMap` |
| Run child Publishers concurrently while preserving emission order | `flatMapSequential` |
| Wait for one Publisher to complete, then run the next Publisher | `then` |
| Wait for multiple independent Publishers to all complete | `Mono.when` |

For example, `map` is appropriate when the function returns a regular value:

~~~java
Mono<OrderView> view =
    orderRepository.findById(orderId)
        .map(orderMapper::toView);
~~~

If the function returns a Publisher, `map` produces a nested type:

~~~java
Mono<Mono<Reservation>> nested =
    orderRepository.findById(orderId)
        .map(inventory::reserve);
~~~

The result is `Mono<Mono<Reservation>>`. The outer pipeline emits a child Publisher as a value; it does not automatically subscribe to that child Publisher. To merge the streams, use `flatMap`:

~~~java
Mono<Reservation> reservation =
    orderRepository.findById(orderId)
        .flatMap(inventory::reserve);
~~~

`flatMap` receives the Publisher returned by the mapping function, subscribes to the child Publisher, and forwards its signals into the resulting stream. This is the standard way to compose asynchronous operations in Reactor.

## 4. Using flatMap to Compose Asynchronous Tasks

For the order example, you can write:

~~~java
Flux<Order> reservedOrders =
    orderRepository.findPending()
        .flatMap(order ->
            inventory.reserve(order)
                .thenReturn(order),
            16
        );
~~~

In this example:

- `flatMap` receives each `Order` and calls `inventory.reserve(order)`.
- `thenReturn(order)` waits for the reservation `Mono<Void>` to complete and then re-emits the order.
- The argument `16` limits the number of child Publishers subscribed to concurrently.
- An error from a child Publisher enters the error channel of `reservedOrders`, unless handled at an appropriate point.
- Cancellation of the resulting subscription propagates through the operator to cancel the child subscriptions it manages.

~~~mermaid
flowchart TD
    A[orders Publisher] --> B[flatMap]
    B --> C1[reserve order 1]
    B --> C2[reserve order 2]
    B --> C3[reserve order 3]
    C1 --> D[Merge signals]
    C2 --> D
    C3 --> D
    D --> E[reservedOrders]
~~~

The concurrency limit should be based on the inventory service's capacity, connection pools, and latency targets. The number 16 is only an example. Omitting the limit in a pipeline with many elements can open too many concurrent I/O operations and put pressure on dependent services.

If each operation must preserve order and must not run in parallel, use `concatMap`:

~~~java
Flux<Order> reservedInOrder =
    orderRepository.findPending()
        .concatMap(order ->
            inventory.reserve(order)
                .thenReturn(order)
        );
~~~

`concatMap` processes the next child Publisher only after the current child Publisher finishes. This preserves order and bounds the number of active child tasks, though throughput may be lower when each operation waits a long time on I/O.

If you want concurrent processing while emitting results in source order, you can use `flatMapSequential`:

~~~java
Flux<Order> reservedInSourceOrder =
    orderRepository.findPending()
        .flatMapSequential(order ->
            inventory.reserve(order)
                .thenReturn(order),
            16
        );
~~~

Operations can still finish out of order, but results are reordered according to source element order. This may require additional buffering if an early element is slow while later elements have already completed.

## 5. Composing Multiple Steps Within the Same Workflow

A business task often involves multiple Publishers. For example, after fetching an order, the application reserves inventory before requesting payment:

~~~java
Mono<OrderReceipt> processOrder(String orderId) {
    return orderRepository.findById(orderId)
        .switchIfEmpty(Mono.error(new OrderNotFoundException(orderId)))
        .flatMap(order ->
            inventory.reserve(order)
                .then(payment.authorize(order))
                .map(receipt ->
                    new OrderReceipt(order.id(), receipt)
                )
        );
}
~~~

This chain expresses the dependency order:

1. Fetch the order.
2. If the order does not exist, emit a business error.
3. Reserve inventory.
4. Wait for reservation to complete before calling payment.
5. Transform the result into a receipt.

No child subscription is orphaned. Each child Publisher is composed via operators, so the result completes only when the corresponding steps complete.

If two operations are independent and can run in parallel, `Mono.when` can be used:

~~~java
Mono<Order> prepare(Order order) {
    return Mono.when(
            auditRepository.recordAccepted(order),
            notificationService.publishAccepted(order)
        )
        .thenReturn(order);
}
~~~

`Mono.when` completes when all input Publishers complete. If one Publisher emits an error, the resulting stream signals an error and the remaining Publishers managed by the operator may be cancelled. If business rules require collecting errors from all tasks, consider the corresponding delay-error operator and clearly define how errors are aggregated.

Use `then` when the previous step's value does not need to be kept and you only need to wait for it to finish before the next step:

~~~java
Mono<Void> workflow =
    inventory.reserve(order)
        .then(auditRepository.recordReserved(order))
        .then();
~~~

These operators clarify dependencies and lifecycles among tasks. That is precisely the information lost when calling `subscribe()` independently inside a callback.

## 6. Handling Errors in the Right Stream

With nested subscriptions, errors from a child Publisher do not automatically propagate to subscribers of the outer Publisher. Example:

~~~java
orders.doOnNext(order ->
    inventory.reserve(order).subscribe()
);
~~~

If `reserve` fails, the error callback of the child subscription or Reactor's default error handler receives that error. `onErrorResume` operators placed on `orders` do not see this error because the outer subscription receives no error signal from the child Publisher.

When composed with `flatMap`, errors enter the resulting chain:

~~~java
Flux<Order> result =
    orders.flatMap(order ->
        inventory.reserve(order)
            .thenReturn(order)
    )
    .onErrorResume(error -> {
        log.error("Order processing failed", error);
        return Flux.empty();
    });
~~~

Here, `onErrorResume` can replace the failed stream with another Publisher. However, placing error handling after `flatMap` usually means a single element's error can terminate the entire combined stream. If you want to handle errors per order and continue with the rest, place recovery inside the mapping function:

~~~java
Flux<OrderResult> results =
    orders.flatMap(order ->
        inventory.reserve(order)
            .thenReturn(OrderResult.success(order))
            .onErrorResume(error ->
                Mono.just(OrderResult.failure(order, error))
            ),
        16
    );
~~~

Then an error on one order is turned into a corresponding failure result; other orders can still proceed. Choose the recovery placement based on business rules: which errors abort the whole workflow, and which affect only a single element.

## 7. Backpressure and Cancellation When Composing Publishers

Backpressure is only effective when the relationship between steps is preserved within the same signal chain. If an outer callback calls `subscribe()` itself for each element, the outer subscription and child subscriptions have separate demands. The outer Subscriber no longer directly controls how many child tasks are active.

~~~java
orders.doOnNext(order ->
    inventory.reserve(order).subscribe()
);
~~~

With a `Flux` that can emit many orders, each element can create a new subscription. Child calls can pile up, consuming connections, threads, or memory. The outer subscription receiving demand does not automatically bound the number of running child calls.

When using `flatMap` with bounded concurrency, the operator regulates how many child Publishers are subscribed concurrently and coordinates with upstream demand. This is a common way to control the volume of concurrent asynchronous I/O:

~~~java
orders.flatMap(
    order -> inventory.reserve(order),
    16
);
~~~

If the final Subscriber cancels the resulting subscription, cancellation propagates through the operator chain so child Publishers managed by `flatMap` receive cancellation requests. An operation already sent to a remote service may still finish on the service side; cancellation is not rollback. Therefore, write operations still need idempotency, timeouts, and rules for handling unknown outcome states.

## 8. Placing subscribe at the Appropriate Boundary

In reactive applications, one layer typically builds and returns a Publisher so the calling layer decides how to compose it. The subscribe point sits where the application actually begins consuming the stream, such as an independently running actor or the runtime/framework responsible for orchestration.

A service should return a Publisher:

~~~java
@Service
class OrderService {
    Mono<OrderReceipt> process(String orderId) {
        return orderRepository.findById(orderId)
            .flatMap(order ->
                inventory.reserve(order)
                    .then(payment.authorize(order))
                    .map(receipt ->
                        new OrderReceipt(order.id(), receipt)
                    )
            );
    }
}
~~~

In a Spring WebFlux application, a controller can return the Publisher to the framework:

~~~java
@RestController
class OrderController {
    private final OrderService orderService;

    @PostMapping("/orders/{id}/process")
    Mono<OrderReceipt> process(@PathVariable String id) {
        return orderService.process(id);
    }
}
~~~

The framework subscribes and manages the HTTP response lifecycle. The service does not need to subscribe itself and return an empty value or an unrelated handle.

For a background process started from an entry point, `subscribe` may appear at that boundary:

~~~java
Disposable job = orderService.processPendingOrders()
    .subscribe(
        result -> log.info("Processed: {}", result.id()),
        error -> log.error("Batch failed", error)
    );
~~~

Here the subscription is an intentionally independent task. Process management code should hold the handle if cancellation is needed, monitor errors, and tie the job lifecycle to the application lifecycle. Do not copy this pattern into per-element pipeline callbacks just to trigger child Publishers.

## 9. When Is a Detached Task Intentional?

Some business cases genuinely require launching background work without waiting for its result in the current response. For example, after recording a user action, the system might enqueue an email request to a separate worker.

Even in that case, calling `subscribe()` directly inside `doOnNext` is usually insufficient to build a reliable background mechanism. Questions to answer include:

- Who owns the task's lifecycle after the initial request ends?
- Is there a limit on queued and running tasks?
- If the application stops, how are running or pending tasks handled?
- Where are errors recorded, retried, and alerted?
- Can the task run repeatedly, and what idempotency mechanism protects it?
- Who has authority to cancel the task, and what does cancellation mean for remote systems?

For critical work, it is usually better to send a command/event to a durable queue and let a worker manage consumption, retries, and acknowledgments. If a detached task is purely lightweight internal work whose lifecycle is managed within the same process, at minimum keep the `Disposable`, pass an explicit error callback, bound concurrency, and define a shutdown policy.

Example illustrating management of an independent subscription in an orchestration layer:

~~~java
Disposable backgroundTask = notificationService.sendDigest(userId)
    .subscribe(
        ignored -> log.info("Digest sent for {}", userId),
        error -> log.error("Digest failed for {}", userId)
    );

// When the component lifecycle ends, the owning layer decides to dispose.
backgroundTask.dispose();
~~~

This example only illustrates storing a handle and cancelling a subscription. It does not replace durable queues, retries, or delivery guarantees. If a task must be guaranteed to be processed after a process restart, use appropriate persistence and worker mechanisms.

## 10. Testing to Detect Detached Streams

A good test should prove that the resulting Publisher completes only after child Publishers complete. You can use `StepVerifier` and a child Publisher with simulated delay:

~~~java
AtomicBoolean completed = new AtomicBoolean();

Mono<String> inner =
    Mono.delay(Duration.ofMillis(50))
        .doOnNext(ignored -> completed.set(true))
        .thenReturn("reserved");

Mono<String> composed =
    inner.map(value -> "order-" + value);

StepVerifier.create(composed)
    .expectNext("order-reserved")
    .verifyComplete();

assertThat(completed).isTrue();
~~~

With a nested subscription, a test on the outer Publisher can finish even when the child Publisher is not done yet:

~~~java
AtomicBoolean innerCompleted = new AtomicBoolean();

Mono<Void> inner =
    Mono.delay(Duration.ofMillis(50))
        .doOnNext(ignored -> innerCompleted.set(true))
        .then();

Mono<Void> outer =
    Mono.just("start")
        .doOnNext(ignored -> inner.subscribe());

StepVerifier.create(outer)
    .verifyComplete();

// Cannot assume innerCompleted is true here.
~~~

The second test demonstrates the detachment: `outer` does not wait for the child subscription. Do not write assertions assuming the child task has completed after outer completes, unless the test explicitly synchronizes or awaits the child task separately.

Aspects that should be tested for real workflows:

- The resulting stream completes only after mandatory child Publisher tasks finish.
- Child Publisher errors propagate to the expected error handler.
- Per-element recovery does not stop other independent elements.
- Concurrency does not exceed the designed limit.
- Cancellation from the final subscriber propagates to child Publishers.
- Multiple subscriptions do not accidentally produce duplicate side effects.
- A detached background task has an error callback and a clear lifecycle policy.

## 11. Common Misconceptions

- **Calling `subscribe()` in `doOnNext` is a way to compose two Publishers:** this call creates an independent subscription; use `flatMap` or an appropriate composition operator.
- **`doOnNext` waits for a Publisher returned from its callback:** the callback only receives the element and performs an observation action; a child Publisher is ignored if not composed.
- **A child Publisher's error goes to an outer `onErrorResume`:** errors only propagate across composed Publisher relationships; a detached subscription has its own error channel.
- **Cancelling the outer stream stops all launched work:** cancellation does not automatically propagate to independently created child subscriptions.
- **`map` automatically flattens a Publisher:** `map` creates nested Publishers; `flatMap` composes child Publishers.
- **Creating many child subscriptions has no load impact:** each subscription can create separate I/O, resources, and concurrent work.
- **Errors in background tasks can be ignored:** unhandled errors may become undelivered errors or only appear in logs; background tasks need explicit observability.
- **Subscribing in the service layer makes the workflow run more reliably:** services should return Publishers so callers or frameworks manage subscriptions at the proper boundary.

## 12. Practice Exercise

A service processes refund requests:

~~~java
Flux<RefundRequest> requests = refundRepository.findPending();

Flux<RefundRequest> result =
    requests.doOnNext(request ->
        paymentGateway.refund(request).subscribe()
    );
~~~

Analyze and redesign it:

1. How many subscriptions does each refund request create? Does the outer Publisher wait for the refund result?
2. If the payment gateway returns an error, which layer receives that error? Can an `onErrorResume` placed after `doOnNext` handle it?
3. If the caller cancels `result`, are already-launched refund operations cancelled as well?
4. Rewrite it using `flatMap` with bounded concurrency to limit concurrent refund requests.
5. If sequential processing is needed to preserve business order, which operator should be chosen?
6. If one refund request fails while other requests still need processing, where should recovery be placed?
7. If refunding is a background task that must be guaranteed across application restarts, what mechanism should be used to store and manage the work?

**Hint:** replace `doOnNext` with `flatMap(request -> paymentGateway.refund(request).thenReturn(request), concurrency)`. Use `concatMap` if sequential one-by-one processing is required. Place `onErrorResume` inside the mapping function if you only want to turn each request's error into an individual outcome. For work that must survive restarts, consider a durable queue and a worker with retry/idempotency mechanisms.

## Conclusion

Every call to `subscribe()` creates a Publisher consumption session. Calling it inside an operator can inadvertently create a child stream that is no longer part of the outer pipeline's lifecycle, error channel, demand, or cancellation. Use `doOn...` for synchronous observation side effects, `map` for synchronous transformations, and `flatMap` or other composition operators for asynchronous tasks. Place subscriptions at the boundary that owns stream consumption; if detached background work is needed, explicitly manage its handle, errors, concurrency, and lifecycle. Organizing code this way keeps `Mono`/`Flux` pipelines consistent, testable, and easier to operate.
