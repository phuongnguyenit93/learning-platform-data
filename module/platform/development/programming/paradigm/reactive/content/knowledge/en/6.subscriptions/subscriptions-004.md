# Returning Processing Chains vs. Self-Subscribing in the Business Layer

In a reactive Java application, a service typically builds a processing chain using `Mono<T>` or `Flux<T>`. The service can return that publisher to the caller so the caller can compose additional processing steps and decide when to subscribe. This keeps all work within a single subscription lifecycle. If the service calls `subscribe()` itself and returns `void` or an unrelated value, it launches a processing flow detached from the caller.

This distinction directly affects error propagation, task cancellation, backpressure, transactions, testing, and resource management. In Reactive Programming, subscription is the moment a pipeline begins processing and also the boundary for regulating data demand. Therefore, it is necessary to clearly determine which component owns the subscription before writing a service, controller, or background worker.

## 1. Distinguishing Pipeline Assembly from Subscription Registration

When calling operators such as `map`, `flatMap`, `filter`, or `onErrorResume`, the program is typically describing a new pipeline. With common cold sources in Reactor, the source work executes only when a subscriber subscribes. Assembly and execution are therefore two distinct moments in time.

```java
Mono<User> user = userRepository.findById(userId)
    .map(userMapper::toView)
    .doOnNext(view -> log.debug("Created view for {}", view.id()));
```

The snippet above creates the `user` variable holding a publisher. Without a subscription, the operators in the pipeline have not yet received signals to process. Once a subscriber subscribes, data flows through the operator chain and the subscriber receives the result or error.

```mermaid
sequenceDiagram
    participant C as Caller
    participant S as Service
    participant P as Publisher
    C->>S: findUser(id)
    S-->>C: Mono<User>
    Note over C,P: Pipeline is assembled
    C->>P: subscribe
    P-->>C: onSubscribe(subscription)
    P-->>C: onNext(user)
    P-->>C: onComplete
```

A publisher is not always cold. Some hot sources, already-running sources, or operations executed immediately upon object creation can run before subscription. However, for standard reactive sources such as repositories returning `Mono`/`Flux`, services should be designed to return the pipeline and let the application boundary manage the subscription.

## 2. Service Returns a Processing Chain

A service can chain dependent operations and return the final result:

```java
public Mono<Order> createOrder(CreateOrder command) {
    return orderRepository.save(Order.from(command))
        .flatMap(order -> paymentClient.authorize(order.getId())
            .thenReturn(order))
        .flatMap(order -> auditRepository.save(AuditEntry.created(order))
            .thenReturn(order));
}
```

The service returns `Mono<Order>` to the caller. Each subsequent step runs only after the preceding step completes successfully. If saving the order, authorizing payment, or writing the audit entry fails, the error propagates along the chain. If the subscriber cancels the subscription, the cancellation signal can propagate back through the operators to the source, depending on each component's cancellation support.

If the business logic only needs to report that an operation has completed, the service can return `Mono<Void>`:

```java
public Mono<Void> archiveOrder(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order -> orderRepository.save(order.archive()))
        .then();
}
```

`then()` waits for the preceding publisher to complete and returns a `Mono<Void>` representing only completion. If an existing object needs to be returned after a side operation, use `thenReturn(value)`; if another reactive operation needs to be chained, use `then(otherPublisher)` or `flatMap` depending on the data dependency. Returning `Mono<Void>` still informs the caller whether the operation succeeded or failed, even without an `onNext` payload.

A service returning `Flux<Event>` also preserves a multi-element stream contract:

```java
public Flux<Event> eventsForAccount(String accountId) {
    return eventRepository.findByAccountId(accountId)
        .filter(Event::isVisible)
        .map(eventMapper::toView);
}
```

The caller can further filter, limit element counts, combine with other sources, or apply error policies before subscribing. The subscriber at the final boundary controls demand through the subscription; reactive operators coordinate that demand with upstream.

## 3. Caller Owns the Subscription at the Application Boundary

In a WebFlux application, a controller typically returns `Mono` or `Flux` to the framework. The framework registers the subscription while handling the request and manages the HTTP response lifecycle:

```java
@PostMapping("/orders")
public Mono<ResponseEntity<OrderView>> create(
        @RequestBody CreateOrder command) {
    return orderService.createOrder(command)
        .map(order -> ResponseEntity.accepted()
            .body(OrderView.from(order)));
}
```

The controller does not need to call `subscribe()` itself. When the client disconnects or the request is aborted, the framework can cancel the corresponding subscription and the cancellation signal propagates backward into the pipeline. The framework can also translate errors into configured HTTP error handling.

Other callers can also compose pipelines before returning:

```java
public Mono<OrderView> createAndEnrich(CreateOrder command) {
    return orderService.createOrder(command)
        .flatMap(order -> inventoryService.loadSummary(order)
            .map(summary -> OrderView.from(order, summary)));
}
```

The entire chain has a single subscription at the final boundary. As a result, the caller can decide timeouts, retries, error handling, transactions, and cancellation for the whole process under a unified policy.

This does not mean applications may only subscribe in controllers. A message listener, command-line runner, scheduler, or integration component can be a valid application boundary. The design rule is that subscriptions are owned where the work lifecycle is truly orchestrated, rather than created implicitly inside a shared service.

## 4. Self-Subscribing in a Service Creates a Detached Branch

Example of a service subscribing itself and not returning the publisher:

```java
public void createOrder(CreateOrder command) {
    orderRepository.save(Order.from(command))
        .flatMap(paymentClient::authorize)
        .subscribe();
}
```

When the method returns, the internal subscription may still be running. The caller has no `Mono` to await, chain a next step onto, or check the final outcome. If the caller invokes another operation right after `createOrder`, ordering between the two tasks is no longer expressed by a reactive chain.

Even if the service passes an error callback to `subscribe`, the subscription remains detached:

```java
public void sendReceipt(Receipt receipt) {
    mailClient.send(receipt)
        .subscribe(
            ignored -> {},
            error -> log.error("Failed to send receipt", error),
            () -> log.info("Receipt sent")
        );
}
```

The error callback allows observing errors on the internal subscription, yet the caller still cannot receive that error via the method contract, enlist it in a transaction, or request cancellation tied to the request lifecycle. Logging errors also does not turn the work into a workflow with retries, persistence, or delivery guarantees.

## 5. Consequences of Detaching the Subscription from the Caller

| Aspect | Service returns `Mono`/`Flux` | Service calls `subscribe()` itself |
| --- | --- | --- |
| Result | Caller receives publisher to continue processing | Caller usually does not receive the outcome of the work |
| Errors | Propagate along the chain to the final subscriber | Must be handled in the internal subscription; do not propagate naturally to caller |
| Cancellation | Can propagate from the outer boundary to upstream | Caller has no handle to cancel the internal subscription |
| Backpressure | Subscriber demand can propagate through the pipeline | Common `subscribe` overloads request unbounded elements (`Long.MAX_VALUE`) |
| Ordering | Expressible with `flatMap`, `then`, `concatMap`, etc. | Caller cannot guarantee ordering with detached work |
| Testing | Can verify the publisher using `StepVerifier` | Must wait or synchronize background work separately, prone to flaky tests |
| Transaction/context | Can remain within the same subscription and Reactor Context | New subscription may fall outside the caller's transaction or context |

Notably, the parameterless `subscribe()` and common callback-based overloads in Reactor request unbounded demand. When a service self-subscribes to a large or unbounded `Flux`, it can consume data faster than intended if there is no separate throttling mechanism. The caller has lost control over demand at that boundary.

Cancellation also does not guarantee that every I/O operation stops immediately. However, when returning a publisher, the cancellation signal can at least propagate along the chain and sources supporting cancellation get an opportunity to release resources. When self-subscribing and discarding the `Disposable`, the service provides no way for a managing component to control that lifecycle.

## 6. Transactions and Reactor Context Require the Same Subscription

Reactive mechanisms such as transaction managers, security contexts, or tracing contexts are typically bound to the subscription and Reactor Context. When a caller wraps a pipeline with a transaction boundary, steps within the same pipeline can share the transaction context:

```java
public Mono<Order> createInTransaction(CreateOrder command) {
    Mono<Order> workflow = orderRepository.save(Order.from(command))
        .flatMap(order -> paymentRepository.recordAuthorization(order)
            .thenReturn(order));

    return transactionalOperator.transactional(workflow);
}
```

The caller subscribes to the publisher wrapped by `transactionalOperator`; the transaction is tied to the reactive execution of that chain. If the service calls `subscribe()` inside `workflow`, it creates a different subscription. The inner subscription does not automatically become part of the outer subscription's transaction or context. This can cause data writes to run outside the intended transaction boundary.

The same principle applies to authentication information, correlation IDs, and tracing. Returning the publisher allows operators within the same pipeline to continue using the context established at the subscription boundary. A manually created subscription must be explicitly supplied with its own context and configuration to achieve equivalent behavior.

## 7. Use doOn... to Observe, Operators to Compose Tasks

A common reason services self-subscribe is wanting to log, update a counter, or trigger a side action after obtaining a result. For observation tasks, hooks such as `doOnNext`, `doOnSuccess`, `doOnError`, `doOnCancel`, or `doFinally` can be used while still returning the publisher:

```java
public Mono<User> loadUser(String userId) {
    return userRepository.findById(userId)
        .doOnNext(user -> log.debug("Loaded user {}", user.getId()))
        .doOnError(error -> log.warn("Error loading user {}", userId, error))
        .doFinally(signal -> log.debug("Pipeline finished: {}", signal));
}
```

`doOn...` hooks are for observing or performing small side effects attached to signals. They do not replace asynchronous business processing. If you need to call another service and wait for it to finish, use a composition operator:

```java
public Mono<Order> createAndNotify(CreateOrder command) {
    return orderRepository.save(Order.from(command))
        .flatMap(order -> notificationClient.sendCreated(order)
            .thenReturn(order));
}
```

If you want to record an error and let it keep propagating, use `doOnError`. If you want to turn an error into another result or publisher, use `onErrorReturn`, `onErrorResume`, or an operator fitting the business contract. You do not need to subscribe just to "trigger" a hook; hooks run when the final subscriber subscribes to the publisher.

## 8. When Is a Component Allowed to Self-Subscribe?

There are cases where an application intentionally launches background work outside the current request lifecycle. For example, a worker listening to an event source throughout the application's lifetime. At this boundary, an orchestrating component may subscribe itself, provided it clearly owns the subscription and its lifecycle.

```java
public final class EventWorker {
    private final Disposable subscription;

    public EventWorker(Flux<Event> source, EventHandler handler) {
        this.subscription = source
            .concatMap(handler::handle)
            .subscribe(
                ignored -> {},
                error -> log.error("Event worker terminated due to error", error)
            );
    }

    public void stop() {
        subscription.dispose();
    }
}
```

The example illustrates a worker managing its own `Disposable`: the component creating the subscription keeps the handle and calls `dispose()` on shutdown. In real applications, start/stop must integrate with the container lifecycle, define a policy when the stream errors, bound concurrency, monitor status, and ensure resources are released. If the worker must survive process restarts or must not lose events, use an appropriate broker, durable queue, or outbox; an in-memory subscription provides no persistence guarantees.

Do not turn every service into a background worker. Place self-subscription in a dedicated orchestrating component that can answer who starts it, who stops it, how errors are handled, and whether the work requires durable delivery.

## 9. Testing When Services Return Publishers

A service returning `Mono`/`Flux` can be tested directly without spawning threads to wait on an internal subscription:

```java
StepVerifier.create(orderService.createOrder(command))
    .assertNext(order -> assertEquals("order-42", order.getId()))
    .verifyComplete();
```

Error paths can be verified:

```java
StepVerifier.create(orderService.createOrder(command))
    .expectError(PaymentRejectedException.class)
    .verify();
```

With `Flux`, `StepVerifier` can verify element order, element count, and terminal signals. When demand or cancellation needs testing, requests can be controlled step by step to verify pipeline behavior. Testing by publisher also makes it easy to mock repositories/clients with `Mono.just`, `Mono.empty`, or `Mono.error` to cover edge cases.

Conversely, if a service self-subscribes and returns `void`, the test no longer has a publisher to verify. The test must await callbacks, latches, or another synchronization signal. If wait times are not carefully designed, tests may finish before the background work or depend on thread scheduling, causing flaky failures.

## 10. How to Decide at Service Boundaries

Before calling `subscribe()`, identify which component owns the work. If the caller needs the result, needs to know about errors, needs request-scoped cancellation, or wants to compose further steps, the service should return `Mono` or `Flux`. If the operation has no payload, return `Mono<Void>` so the caller can still track completion and errors. If the work is an independent background subscription, place it in a worker or adapter with an explicit lifecycle, keep the `Disposable`, handle errors, and define a stop policy.

For reactive APIs in Java applications, returning publishers keeps processing inside a composable chain. The subscription-owning layer can manage demand, timeouts, cancellation, transactions, and error handling at one consistent boundary. Self-subscribing in the business layer detaches work from that boundary and should appear only when an orchestrating component is genuinely responsible for its independent lifecycle.
