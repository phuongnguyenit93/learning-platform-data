# Completion, Errors, and Cancellation During an Active Transaction

A reactive transaction has a lifecycle bound to its publisher's subscription. When the pipeline completes normally, the transaction manager can commit; when the pipeline emits an error, the transaction manager rolls back; when downstream cancels the subscription, the transaction manager must handle the cancellation branch and release the transaction. These three cases can lead to different data outcomes, even though a consumer might sometimes only observe a single response or a stopped stream.

In Reactor combined with Spring Reactive Transactions, transactions are managed via `ReactiveTransactionManager` and typically applied using `TransactionalOperator` or `@Transactional` on methods returning `Mono`/`Flux`. Transaction context is attached to the Reactor Context so database operations within the same subscription join the right transaction, even when the pipeline switches schedulers. Therefore, it is essential to understand accurately how terminal signals and cancellation cross the transaction boundary.

## 1. Transaction Lifecycle in a Reactive Pipeline

A transaction typically passes through these steps:

1. The publisher is subscribed to and the transaction manager starts or joins a transaction.
2. Database operations in the pipeline use resources bound to the transaction.
3. The pipeline emits a terminal signal.
4. The transaction manager commits, rolls back, or handles cancellation.
5. Resources such as connections are released.

| Pipeline Termination | Signal/Action | Typical Transaction Handling Needed |
| --- | --- | --- |
| Normal completion | `onComplete` | Commit |
| Error emitted | `onError(error)` | Rollback |
| Canceled | `cancel()` from downstream | Rollback and cleanup per reactive transaction manager semantics |

Cancellation is neither `onComplete` nor `onError`. The subscriber invokes `cancel()` to stop receiving signals. With Spring reactive transactions, `TransactionalOperator` handles cancellation as a rollback branch. This is especially important with `Flux`: downstream may have received several elements and then canceled the remainder, yet the transaction still needs to roll back if the overall transactional publisher did not complete normally.

Conceptual diagram:

~~~mermaid
flowchart TD
    A[Subscribe to transactional publisher] --> B[Begin or join transaction]
    B --> C[Execute database operations]
    C --> D{Subscription termination}
    D -->|onComplete| E[Commit]
    D -->|onError| F[Rollback]
    D -->|cancel| G[Rollback and cleanup]
    E --> H[Release resources]
    F --> H
    G --> H
~~~

This is the general model. Details regarding propagation, savepoints, commit/rollback failures, and query cancellation capability depend on the transaction manager, driver, and database in use.

## 2. Setting Boundaries with TransactionalOperator

`TransactionalOperator` lets you wrap a publisher inside a transaction. With `Mono`, the transaction ends when the Mono completes or errors; with `Flux`, the transaction spans the entire subscription and only ends when the stream completes, errors, or is canceled.

Example saving an order and an outbox record in the same transaction:

~~~java
Mono<Order> createOrder(Order order, OutboxEvent event) {
    return orderRepository.save(order)
        .then(outboxRepository.save(event))
        .thenReturn(order)
        .as(transactionalOperator::transactional);
}
~~~

If both database operations succeed and the publisher completes, the transaction is committed. If saving the order or outbox emits an error, the transaction is rolled back. `then` proceeds to the next step only after the preceding publisher completes; therefore, the outbox record is saved only after the order save succeeds.

`as(transactionalOperator::transactional)` makes the transaction boundary explicit right in the pipeline. The publisher is assembled beforehand, but the transaction only starts upon subscription. Each subscription has its own transaction lifecycle per the transaction manager's policy.

### Using execute When Access to TransactionStatus Is Needed

If you need to mark rollback-only or control certain transaction details, `execute` supplies a callback receiving `TransactionStatus`:

~~~java
Mono<Order> createOrder(Order order) {
    return transactionalOperator.execute(status ->
        orderRepository.save(order)
            .onErrorResume(error -> {
                status.setRollbackOnly();
                return Mono.error(error);
            })
    ).single();
}
~~~

This example illustrates marking rollback-only and then letting the error propagate outward. `execute` returns a `Flux` of results from the callback; for a callback emitting only one result, you can use `single()` if the contract guarantees exactly one element. Do not use `single()` if the callback might complete empty or emit multiple elements.

In most cases, letting the error pass across the `TransactionalOperator` boundary is sufficient for rollback. Only use `setRollbackOnly()` when business logic needs to continue processing inside the transaction yet still requires a rollback at the end.

## 3. Normal Completion Leads to Commit

A transaction is committed when the transactional publisher completes normally and has not been marked rollback-only.

~~~java
Mono<Receipt> receipt = inventoryRepository.reserve(itemId, quantity)
    .then(orderRepository.insert(order))
    .then(receiptRepository.create(order.id()))
    .as(transactionalOperator::transactional);
~~~

If all three operations complete successfully, the transaction manager commits. If a publisher completes empty without emitting an error, `then` can still proceed to the next step; hence, ensure every repository method has semantics matching the business logic. For instance, if `reserve` finds no stock and returns `Mono.empty()`, the pipeline still executes `insert` on the order unless an explicit check is present.

If business logic requires confirming an update occurred, convert the empty state into an error or rejection result before committing:

~~~java
Mono<Reservation> reservation = inventoryRepository.reserve(itemId, quantity)
    .switchIfEmpty(Mono.error(new OutOfStockException(itemId)));
~~~

A publisher completing empty is still a normal completion in Reactive Streams terms. The transaction manager cannot automatically infer that empty means business failure.

## 4. Errors Inside a Transaction Lead to Rollback

When a database operation or processing step emits `onError`, the error propagates to the transaction boundary and the transaction manager rolls back.

~~~java
Mono<Order> createOrder(Order order) {
    return orderRepository.save(order)
        .then(paymentRecordRepository.insert(order.id()))
        .then(Mono.error(new IllegalStateException("Post-write validation error")))
        .as(transactionalOperator::transactional);
}
~~~

This example intentionally emits an error after writing to illustrate rollback: the order and payment records belong to the same transaction, so neither should be committed if rollback succeeds. In real applications, business errors should be represented by appropriate domain exceptions rather than generic IllegalStateException.

`doOnError` only observes errors; it does not recover the publisher:

~~~java
Mono<Order> tx = orderRepository.save(order)
    .doOnError(error -> log.warn("Failed to save order", error))
    .as(transactionalOperator::transactional);
~~~

The error still passes through the transaction boundary, so rollback still occurs. If `onErrorResume`, `onErrorReturn`, or `onErrorComplete` is used, the publisher can convert the error into a normal completion. The placement of error-recovery operators determines whether the transaction manager sees the error.

## 5. Placement of onErrorResume Determines Commit or Rollback

This is one of the easiest mistakes to make when combining transactions and error recovery.

**Recovering from errors inside the transaction:**

~~~java
Mono<Order> result = orderRepository.save(order)
    .onErrorResume(error -> {
        log.warn("Could not save order, using fallback result", error);
        return Mono.just(fallbackOrder);
    })
    .as(transactionalOperator::transactional);
~~~

Here, `onErrorResume` sits before `transactional`. It turns the error into a normal value. TransactionalOperator only sees the publisher complete successfully, so it may commit earlier changes unless the transaction was already marked rollback-only. This is only valid if business logic truly intends to commit the remaining valid work after recovery.

**Recovering from errors outside the transaction:**

~~~java
Mono<Order> result = orderRepository.save(order)
    .as(transactionalOperator::transactional)
    .onErrorResume(error -> {
        log.warn("Transaction failed, returning fallback result", error);
        return Mono.just(fallbackOrder);
    });
~~~

Here, the error crosses `TransactionalOperator` first. The transaction manager gets the chance to roll back; afterward, downstream `onErrorResume` produces the fallback result. The consumer still receives a value, but the original transaction failed.

Selection rules:

- Place recovery inside the transaction if the error is a recoverable business branch and you still want to commit valid changes.
- Place recovery outside the transaction if the error must roll back the transaction while the API still returns a fallback.
- If the pipeline must continue yet definitely roll back, mark rollback-only or use an explicit transaction boundary; do not rely on logging the error and returning `Mono.empty()`.

`onErrorComplete` and `onErrorReturn` can also hide errors before the transaction boundary. Inspect the full operator ordering rather than looking at a single error callback in isolation.

## 6. Cancellation in a Transaction Can Roll Back Even After Downstream Received Elements

With `Flux`, downstream can receive one element and then cancel the subscription. For example, `take(1)` emits completion to the consumer while canceling the upstream transactional publisher:

~~~java
Flux<OrderEvent> firstEvent = orderEventService.eventsInTransaction()
    .take(1);
~~~

If `eventsInTransaction()` wraps a transaction with `TransactionalOperator`, `take(1)` canceling upstream can trigger the cancellation branch and roll back the transaction. The final consumer sees `onComplete` because `take(1)` received its one element, yet the upstream transactional publisher did not complete normally.

This matters when a transaction wraps a multi-element stream. Never assume that because downstream received part of the data, the transaction has committed. A transaction is only committed when the publisher inside the transaction boundary completes normally.

### Avoid Prolonged Transactions Around Unbounded Streams

Do not keep a database transaction open while streaming an unbounded `Flux` or a stream paced by client speed:

~~~java
// Inappropriate if eventStream is a long-lived stream.
Flux<Event> events = eventStream
    .as(transactionalOperator::transactional);
~~~

The transaction can hold connections, locks, or database snapshots for extended periods. Slow clients or late disconnects can keep resources pinned longer than expected. Instead, use short transactions for each read/write operation needing consistency, and emit data after the transaction ends.

Example processing each event in its own transaction:

~~~java
Flux<ProcessedEvent> processed = eventStream.concatMap(event ->
    processOne(event)
        .as(transactionalOperator::transactional)
);
~~~

`concatMap` serializes processing per event in the example. If business logic permits concurrent processing, you can bound concurrency with an appropriate operator, provided you verify the transaction and connection pool can sustain that concurrency level.

## 7. Transaction Context Is Not Bound to a Single Thread

Spring reactive transactions use Reactor Context to associate transactional resources, such as an R2DBC Connection, with the subscription. Thus, reactive repositories in the same pipeline can join the transaction even if the pipeline switches schedulers:

~~~java
Mono<Order> result = orderRepository.save(order)
    .publishOn(Schedulers.parallel())
    .then(outboxRepository.save(event))
    .as(transactionalOperator::transactional);
~~~

Reactor Context follows the subscription, not ThreadLocal. However, this does not mean every imperative API automatically joins reactive transactions. JDBC or a blocking library with its own ThreadLocal transaction does not automatically share an R2DBC transaction.

Do not call `subscribe()` inside a business method running inside a transaction:

~~~java
// Do not do this inside a transactional service.
Mono<Void> createOrder(Order order) {
    orderRepository.save(order).subscribe();
    return Mono.empty();
}
~~~

`subscribe()` creates an independent subscription detached from the transaction context and lifecycle managed by the caller. The method may return before the database operation finishes; errors and cancellation are also disconnected from the caller. Compose the publisher and return it:

~~~java
Mono<Void> createOrder(Order order) {
    return orderRepository.save(order).then();
}
~~~

If independent background work is required, create a separate processing and transaction boundary with a clear owner rather than detaching subscriptions implicitly.

## 8. Using @Transactional for Reactive Methods

Spring supports declarative transactions via `@Transactional` on methods returning reactive types such as `Mono` or `Flux`, when the application configures a matching `ReactiveTransactionManager`:

~~~java
@Transactional
public Mono<Order> createOrder(Order order) {
    return orderRepository.save(order)
        .flatMap(saved -> outboxRepository.save(toEvent(saved))
            .thenReturn(saved));
}
~~~

Spring uses reactive transaction infrastructure to manage transactions per subscription. Ensure the bean uses the right reactive transaction manager (e.g., R2DBC) and the method actually returns a publisher. An imperative transaction manager for JDBC cannot substitute for a reactive transaction manager just because the annotation is present.

`@Transactional` relies on proxies in standard Spring configurations. Calling another transactional method via `this` inside the same object can bypass the proxy, so the transaction annotation may not be applied as expected. When explicit transaction boundaries are needed inside the same class, extract a separate service or use `TransactionalOperator`.

Do not call `block()` inside a reactive transactional method. Blocking negates non-blocking benefits and can cause deadlocks or starve event-loop threads. Return `Mono`/`Flux` throughout the call chain.

## 9. Retries Should Create a Fresh Transaction per Attempt

Retry can re-subscribe to a publisher. When retries involve database operations, decide whether each attempt uses a new transaction.

An easily controlled pattern places the transaction inside a publisher created per attempt, with retry outside:

~~~java
Mono<Order> createWithRetry(Order order) {
    return Mono.defer(() ->
            orderRepository.save(order)
                .then(outboxRepository.save(toEvent(order)))
                .thenReturn(order)
                .as(transactionalOperator::transactional)
        )
        .retryWhen(Retry.max(2));
}
~~~

On each re-subscription into `Mono.defer`, a transactional pipeline is created and executed for that attempt. If the previous attempt failed, its transaction rolls back before retry proceeds according to operator semantics. This avoids trying to reuse a transaction already in an error state.

Do not blindly retry every exception. Validation errors, permanent constraint errors, or business errors typically cannot be resolved by retrying. Retry only suits transient errors and operations safe to repeat. For writes with side effects, use idempotency keys or business keys to avoid creating duplicate data when commit outcomes are uncertain.

## 10. Transactions Do Not Cover External Services

An R2DBC transaction only manages resources belonging to the transaction manager and enlisted in that transaction. Making an HTTP call to a payment service, sending an email, or publishing a message to a broker does not automatically become part of the database transaction.

Example:

~~~java
Mono<Order> unsafeFlow = orderRepository.save(order)
    .then(paymentClient.charge(order.payment()))
    .thenReturn(order)
    .as(transactionalOperator::transactional);
~~~

If the payment service already charged the customer and a later database operation errors, database rollback does not automatically refund the payment. Conversely, the database may commit while the message/email fails to send. A local transaction cannot guarantee atomicity across independent systems.

For event integration, use a transactional outbox: write business data and an outbox record in the same database transaction, then have a separate publisher read the outbox and send messages. For multi-service workflows, consider sagas and compensating actions.

~~~java
Mono<Order> createOrder(Order order) {
    return orderRepository.save(order)
        .flatMap(saved ->
            outboxRepository.save(OrderCreatedEvent.from(saved))
                .thenReturn(saved)
        )
        .as(transactionalOperator::transactional);
}
~~~

The transaction guarantees the order and outbox record commit or roll back together. Turning the outbox record into a sent message is a separate step requiring retries and consumer idempotency.

## 11. Errors During Commit or Rollback

Commit and rollback are also I/O operations that can fail. For example, a connection drop right while sending commit leaves the application uncertain whether the database committed or not. This is an indeterminate outcome, not one that can always be assumed to be a rollback.

When commit/rollback fails:

- Preserve the original exception and cleanup error details if provided by the transaction manager.
- Log correlation IDs, transaction/operation IDs, and operation types.
- Do not automatically retry write commands if you do not know whether the previous attempt committed.
- Use idempotency keys or query state by business key to reconcile.
- Monitor the connection pool and resource states to detect unreturned connections.

If rollback fails after a business error, the cleanup error may be attached or affect the final exception depending on the transaction manager. Inspect logs and the full exception chain rather than looking only at the outermost message.

## 12. Testing Completion, Errors, and Cancellation

`StepVerifier` verifies pipeline signals, but verifying actual commit/rollback requires checking the database after the subscription ends. Use integration tests with a database/driver matching the application environment; simple repository mocks do not prove the transaction manager committed or rolled back.

### Verifying Commit on Completion

~~~java
Mono<Order> transaction = orderRepository.save(order)
    .as(transactionalOperator::transactional);

StepVerifier.create(transaction)
    .expectNextMatches(saved -> saved.id() != null)
    .verifyComplete();

StepVerifier.create(orderRepository.findById(order.id()))
    .expectNextCount(1)
    .verifyComplete();
~~~

The test verifies the pipeline completes and the data exists after the transaction. In real tests, use the database-generated ID or the ID from the saved value to query the right record.

### Verifying Rollback on Error

~~~java
Mono<Order> transaction = orderRepository.save(order)
    .then(Mono.error(new IllegalStateException("forced failure")))
    .as(transactionalOperator::transactional);

StepVerifier.create(transaction)
    .expectError(IllegalStateException.class)
    .verify();

StepVerifier.create(orderRepository.findById(order.id()))
    .verifyComplete();
~~~

The test must ensure the error happens after the insert has executed and that the verification query runs outside the failed transaction. If the test framework wraps tests in a transaction automatically, avoid letting the test transaction mask the commit/rollback behavior under verification.

### Verifying Rollback on Downstream Cancellation

~~~java
Flux<Integer> transaction = orderRepository.save(order)
    .thenMany(Flux.concat(
        Flux.just(1),
        Flux.<Integer>never()
    ))
    .as(transactionalOperator::transactional);

StepVerifier.create(transaction)
    .expectNext(1)
    .thenCancel()
    .verify();

StepVerifier.create(orderRepository.findById(order.id()))
    .verifyComplete();
~~~

The publisher emits one element after the insert and then never completes. Downstream cancels after that element; the transaction manager must roll back according to cancellation semantics. Integration tests must verify the record does not exist after cleanup. Do not check only `doOnCancel`, as that hook does not prove the database rolled back.

### Verifying Recovery Operator Placement

Write two separate tests for:

1. `onErrorResume` placed before `transactional`: verify the transaction can commit if the error becomes a completion and is not marked rollback-only.
2. `onErrorResume` placed after `transactional`: verify the transaction rolls back before the fallback emits a result.

These tests are valuable because operator order changes data outcomes even when consumers see the same fallback.

## 13. Common Mistakes

- **Assuming only onError triggers rollback:** cancellation must also be handled as a transaction termination branch.
- **Confusing downstream completion with upstream transactional completion:** `take(1)` can complete for the consumer while canceling the transactional publisher.
- **Recovering errors before the transaction while expecting rollback:** the transaction manager only sees completion if the error was turned into a value/empty.
- **Using doOnError as a recovery mechanism:** the hook only observes errors without altering the terminal signal.
- **Using onErrorComplete to mask write errors:** the transaction can commit if the error is swallowed before the boundary.
- **Retrying inside an already failed transaction:** may continue on an invalid transaction; consider creating a new transaction per attempt.
- **Keeping a transaction around an unbounded Flux:** connections, locks, and snapshots can be held indefinitely.
- **Calling subscribe() or block() inside a transactional service:** creates an independent lifecycle or breaks the non-blocking model.
- **Treating JDBC and R2DBC as one transaction:** the two transaction managers do not automatically share transaction context.
- **Assuming HTTP/email/broker calls belong to the database transaction:** external side effects require outbox, sagas, or compensation.
- **Retrying when commit outcome is unknown:** can execute side effects twice; requires idempotency and reconciliation.
- **Testing only signals without checking persisted data:** verifyComplete() does not prove the database committed properly.

## 14. Reactive Transaction Design Checklist

Before finalizing a pipeline, determine:

1. Which Publishers sit inside the transaction boundary?
2. How are complete, error, and cancel handled by the transaction manager?
3. Which side of the boundary do onErrorResume, onErrorComplete, or retryWhen sit on?
4. Can cancellation happen after downstream has received partial data?
5. Is the stream finite and the transaction short-lived?
6. Do database operations share the same reactive transaction manager and Context?
7. Are there any blocking calls, subscribe(), or block() calls detached from the subscription?
8. Do retries create fresh transactions and are they safe/idempotent?
9. Are there external side effects requiring an outbox or compensation?
10. Have integration tests verified commit, rollback on error, and rollback on cancel?
11. Can commit/rollback errors be reconciled via an operation ID?

Reactive transactions are tied to subscription lifecycles. Normal completion typically leads to commit; errors lead to rollback; cancellation also triggers the reactive transaction manager's rollback and cleanup branch. The placement of onErrorResume, retryWhen, and early-terminating operators can alter transaction outcomes even if consumers observe the same value or completion. Keep transactions short, let transaction context flow with the publisher, avoid detaching subscriptions, isolate external side effects with outbox/saga, and directly test committed or rolled-back data. This ensures pipelines maintain consistency upon completion, error, or mid-stream cancellation.
