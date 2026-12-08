# TransactionalOperator and Reactive Transactions in Spring

In the `REACTIVE_PROGRAMMING` module, we build asynchronous flows following the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When a business operation needs to write multiple records or update multiple tables, we often must guarantee that all operations succeed together or are undone together. For applications using reactive data APIs like R2DBC, Spring provides `TransactionalOperator` to place transaction boundaries directly around a Publisher.

`TransactionalOperator` is the programmatic transaction abstraction in reactive style. It works with a `ReactiveTransactionManager`, opens a transaction upon subscription, propagates the transaction context through the pipeline, and commits or rolls back according to the Publisher's termination result. This enables composing multiple repository operations into a single business unit without blocking threads to wait for each command.

## 1. Where Do Reactive Transactions Differ from Imperative Transactions?

In imperative code, a transaction is typically opened, database commands execute sequentially on the current thread, and then it commits or rolls back before the method returns. In a reactive pipeline, a method typically returns a `Mono` or `Flux`; work only starts when the Publisher is subscribed to and can continue across multiple threads or schedulers.

Consequently, reactive transactions must bind to the **subscription context** rather than relying on a fixed thread's `ThreadLocal`. Spring manages transaction resources and associates them with the Reactor Context so data operations within the same pipeline can participate in the same transaction.

| Aspect | Imperative Transaction | Reactive Transaction |
|---|---|---|
| Management API | `PlatformTransactionManager`, `@Transactional` on imperative flows | `ReactiveTransactionManager`, `TransactionalOperator`, or `@Transactional` on reactive return types |
| Lifecycle | Tied to synchronous method invocation | Tied to subscription and Publisher termination signals |
| Context | Typically thread-bound | Bound to subscription's Reactor Context |
| Return type | Value or exception | `Mono`, `Flux`, and `onComplete`/`onError` signals |
| Resources | Connection held for the scope of the transaction call | Reactive connection associated with reactive transaction context |
| Primary risks | Holding transactions too long or forgetting rollback | Detaching subscriptions, blocking, losing context outside the pipeline, or holding connections too long |

Reactive transactions do not make a database non-blocking if the underlying driver is synchronous JDBC. With R2DBC, database operations use non-blocking APIs and fit reactive pipelines better. Always use the matching transaction manager for the resource type; you cannot use `R2dbcTransactionManager` to manage a standard JDBC `DataSource`.

## 2. Components of Reactive Transactions in Spring

The core abstractions include:

- `ReactiveTransactionManager`: transaction management contract for reactive resources.
- `R2dbcTransactionManager`: implementation managing transactions for an R2DBC `ConnectionFactory`.
- `TransactionalOperator`: class coordinating transaction boundaries around a Publisher.
- `TransactionDefinition`: describes transaction attributes such as propagation, isolation, timeout, and read-only.
- `TransactionStatus`: allows controlling transaction state, such as marking rollback-only inside a callback.

For a Spring application using R2DBC, configuration typically looks like:

```java
@Configuration
class TransactionConfiguration {

    @Bean
    ReactiveTransactionManager transactionManager(ConnectionFactory connectionFactory) {
        return new R2dbcTransactionManager(connectionFactory);
    }

    @Bean
    TransactionalOperator transactionalOperator(
            ReactiveTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
```

The `ConnectionFactory` here must be the same factory used by the repositories participating in the transaction. If repositories use different connection factories or transaction managers, a single `TransactionalOperator` does not automatically create a distributed transaction spanning all those resources.

In Spring Boot, many configurations can be auto-configured based on existing dependencies and beans. Verify the actual transaction manager injected, avoiding duplicate declarations or accidentally picking the wrong manager when an application includes both JDBC and R2DBC.

## 3. Wrapping a Publisher with `transactional`

The simplest approach is building a chain of reactive operations and wrapping it with `TransactionalOperator.transactional`:

```java
Mono<Order> createOrder(CreateOrder command) {
    Mono<Order> work = orderRepository.save(Order.from(command))
        .flatMap(saved -> inventoryRepository.reserve(
            saved.sku(), saved.quantity()
        ).thenReturn(saved))
        .flatMap(saved -> auditRepository.recordCreated(saved.id())
            .thenReturn(saved));

    return transactionalOperator.transactional(work);
}
```

Upon subscription, Spring begins the transaction before running `work`. The `orderRepository`, `inventoryRepository`, and `auditRepository` operations can join the same transaction if they use the same reactive transaction manager and managed resources. If the entire Publisher completes successfully, the transaction commits. If an operation emits `onError`, the transaction rolls back according to the manager's default policy.

You can also use the `as` operator to clearly mark the boundary at the end of the chain:

```java
Mono<Order> createOrder(CreateOrder command) {
    return orderRepository.save(Order.from(command))
        .flatMap(saved -> inventoryRepository.reserve(
            saved.sku(), saved.quantity()
        ).thenReturn(saved))
        .as(transactionalOperator::transactional);
}
```

`as(transactionalOperator::transactional)` is simply an alternate way to apply the operator to the current Publisher. The transaction boundary covers the Publisher preceding it in the chain.

## 4. Transactions with `Flux` and Multiple Records

`TransactionalOperator` can also wrap a `Flux`. The transaction stays open while the wrapped Publisher is being consumed and ends upon the Publisher's terminal signal.

```java
Flux<SavedOrder> saveOrders(Flux<CreateOrder> commands) {
    return commands
        .concatMap(command -> orderRepository.save(Order.from(command)))
        .as(transactionalOperator::transactional);
}
```

In the example, all save commands belong to one transaction. If the tenth element errors after the first nine have been written, the transaction can roll back the earlier changes within the same transaction. This fits when the entire batch is an atomic unit.

However, a transaction spanning a long or unbounded `Flux` can hold connections and locks too long. With a non-completing source, the transaction may never commit. With large batches, holding the connection can exhaust the pool or increase lock contention.

If batches need independent commit units, place the transaction inside each batch:

```java
Flux<List<SavedOrder>> saveInBatches(Flux<CreateOrder> commands) {
    return commands
        .buffer(100)
        .concatMap(batch -> Flux.fromIterable(batch)
            .concatMap(command -> orderRepository.save(Order.from(command)))
            .collectList()
            .as(transactionalOperator::transactional));
}
```

Each batch of up to 100 records executes in its own transaction. If one batch fails, that batch rolls back; previously committed batches retain their results. This has different semantics from a single transaction covering the entire stream. Choose between them based on business atomicity requirements.

## 5. Using `execute` to Access `TransactionStatus`

When you need to explicitly mark rollback-only or control transaction behavior based on business outcomes, use `execute`:

```java
Mono<Order> createIfAllowed(CreateOrder command) {
    return transactionalOperator.execute(status ->
        orderRepository.save(Order.from(command))
            .flatMap(saved -> {
                if (saved.total().signum() <= 0) {
                    status.setRollbackOnly();
                }
                return Mono.just(saved);
            })
    ).single();
}
```

`execute` accepts a callback with `TransactionStatus` and returns a `Flux` of values emitted by the callback. In the example, `.single()` converts the result to `Mono<Order>` because the callback is expected to emit exactly one Order. If status is marked rollback-only, the transaction does not commit even if the callback completes normally. Depending on configuration and transaction manager, callers may receive the callback's emitted value while database changes still roll back; design business result types to express this clearly.

Avoid marking rollback-only arbitrarily after already emitting data successfully to the client. With a multi-element `Flux`, downstream may have observed several values before the transaction finally rolls back. If you must guarantee clients only receive data after commit, consider collecting a finite result or designing an explicit confirmation protocol.

## 6. Commit, Rollback, and Reactive Signals

The reactive transaction lifecycle is bound to the Publisher's outcome:

| Signal/Outcome | Typical Transaction Behavior |
|---|---|
| Publisher completes normally | Commit if transaction has not been marked rollback-only |
| Publisher emits `onError` | Rollback per transaction manager rollback rules |
| Transaction marked rollback-only | Rollback even if Publisher completes normally |
| Subscription canceled | Spring reactive transactions handle cancellation per rollback policy; test with your Publisher type and framework version |

With `Mono`, there is usually at most one element before completion. With `Flux`, multiple elements can be emitted before the transaction ends. Therefore, receiving an element from a Flux should not be taken as proof that the transaction has committed.

Cancellation is a special case. When a subscriber cancels, reactive transactions must release resources, and Spring can roll back instead of committing. This matters for HTTP streaming or clients disconnecting mid-stream. Never rely on a client having received a partial response to conclude the entire transaction succeeded.

## 7. Error Handling Placement Determines Commit or Rollback

An error can only trigger rollback if it is observed at the transaction boundary or the transaction has already been marked rollback-only. Where `onErrorResume` is placed is critical.

**Recovering after the transaction boundary:**

```java
Mono<Order> result = transactionalOperator
    .transactional(saveOrderAndReserveInventory(command))
    .onErrorResume(error -> fallbackOrderResult(error));
```

In this case, the error passes through `TransactionalOperator` first. The transaction gets the chance to roll back; then downstream `onErrorResume` produces a substitute result for the caller.

**Recovering inside the transaction boundary:**

```java
Mono<Order> result = transactionalOperator.transactional(
    saveOrderAndReserveInventory(command)
        .onErrorResume(error -> Mono.just(Order.pendingReview(command)))
);
```

In the second example, the error is converted into a value before reaching `TransactionalOperator`. The operator may see the Publisher complete normally and commit earlier changes. This can be valid if business logic genuinely wants to keep the changes made so far, or it can leave partial data if the intent was full rollback.

If you need to record an error yet still roll back, let the error propagate out of the transaction boundary or mark `rollbackOnly` inside an `execute` callback before converting the error into a result. Distinguish recoverable business errors from operational errors requiring rollback.

## 8. Transaction Context and Thread Boundaries

Spring reactive transactions use Reactor Context to bind resources to a subscription. Repository operations within the same pipeline can participate in the transaction even when schedulers switch callbacks to different threads, provided they stay in the same reactive subscription/context and use the right transaction manager.

```java
Mono<Order> result = orderRepository.save(order)
    .publishOn(Schedulers.parallel())
    .flatMap(saved -> orderLineRepository.saveAll(linesFor(saved)))
    .as(transactionalOperator::transactional);
```

`publishOn` shifts downstream signals to a `parallel` worker, yet Reactor's Context travels with the subscription. This lets the reactive transaction context remain visible across scheduler boundaries.

However, do not call `.block()`, manually call `.subscribe()` inside a transaction, or offload work to an independent thread/Executor expecting it to automatically join the transaction. Those actions can create separate subscriptions that no longer share the Context and transaction. If work needs to run concurrently, compose Publishers with `flatMap`, `concatMap`, `zip`, or suitable operators in the same pipeline.

Reactive transactions also do not make a blocking JDBC call automatically join an R2DBC transaction. If a service calls both R2DBC and JDBC, the two resources have separate transaction managers and do not automatically form one atomic transaction.

## 9. Configuring Propagation, Isolation, Timeout, and Read-Only

`TransactionalOperator.create(manager)` uses Spring's default transaction definition. When custom attributes are needed, create a `DefaultTransactionDefinition`:

```java
DefaultTransactionDefinition definition = new DefaultTransactionDefinition();
definition.setName("create-order");
definition.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRED);
definition.setIsolationLevel(TransactionDefinition.ISOLATION_READ_COMMITTED);
definition.setTimeout(10);

TransactionalOperator orderTransaction =
    TransactionalOperator.create(transactionManager, definition);
```

Attributes to understand accurately:

- **Propagation** determines how a new transaction joins or interacts with an existing transaction. `PROPAGATION_REQUIRED` typically joins a current transaction if one exists, otherwise creates a new one.
- **Isolation** specifies the isolation level requested by the transaction. Exact enforcement and semantics depend on the database.
- **Timeout** sets a transaction duration limit as supported by the transaction manager and driver. It does not replace timeouts for individual HTTP requests or service calls.
- **Read-only** is a transaction hint/attribute that databases or drivers may support to varying degrees; do not treat it as a security mechanism blocking all write statements.

Example read transaction:

```java
DefaultTransactionDefinition readDefinition = new DefaultTransactionDefinition();
readDefinition.setReadOnly(true);
readDefinition.setTimeout(5);

TransactionalOperator readOnlyOperator =
    TransactionalOperator.create(transactionManager, readDefinition);

Mono<Order> order = orderRepository.findById(orderId)
    .as(readOnlyOperator::transactional);
```

Set transaction attributes based on business requirements and database capabilities. Higher isolation can increase locking or reduce concurrency; overly short timeouts can cause rollbacks under normal load; read-only does not replace database permissions.

## 10. Interacting with `@Transactional` in Spring

Spring supports `@Transactional` on methods returning reactive types when an appropriate `ReactiveTransactionManager` is configured. For reactive methods, the transaction is managed along the subscription of the returned Publisher, not simply when the Java method returns.

```java
@Service
class OrderService {

    @Transactional
    public Mono<Order> create(CreateOrder command) {
        return orderRepository.save(Order.from(command))
            .flatMap(saved -> inventoryRepository.reserve(
                saved.sku(), saved.quantity()
            ).thenReturn(saved));
    }
}
```

When Spring invokes the method through a proxy and a reactive transaction manager is configured, the reactive transaction wraps the returned Publisher. Remember normal proxy rules still apply: self-invocation bypasses the proxy and can prevent the annotation from taking effect as expected. Also make sure the method actually returns a reactive type; a `void` or synchronous return method does not become a reactive transaction just because the annotation is present.

`TransactionalOperator` is useful when you want explicit boundaries inside a pipeline, want to pick a transaction definition locally, or need access to `TransactionStatus`. `@Transactional` is useful when the transaction is a stable property of a service method. Avoid nesting both mechanisms arbitrarily; clearly identify the propagation and manager in use.

## 11. Transaction Limits: External Side Effects Are Not Covered

A database transaction only manages resources controlled by that transaction manager. If a pipeline updates the database and then makes an HTTP call to send an email or charge another service, rolling back the database cannot undo side effects that already occurred in external systems.

```java
Mono<Order> unsafeFlow = transactionalOperator.transactional(
    orderRepository.save(order)
        .flatMap(saved -> emailClient.sendConfirmation(saved)
            .thenReturn(saved))
);
```

If the email was already sent and a subsequent step errors, the database can roll back while the email still exists. Keeping a slow HTTP call inside a transaction also pins database connections and locks for the duration of the network wait.

For distributed side effects, consider the Transactional Outbox:

1. In the same database transaction, save business changes and an outbox event.
2. A separate publisher reads the outbox and sends the event to the external system.
3. If sending fails or no acknowledgment is received, the publisher can resend.
4. Consumers use an event ID or idempotency key to handle duplicates safely.

Outbox typically provides at-least-once delivery; consumers still need idempotency. `TransactionalOperator` guarantees atomicity for operations belonging to the current transaction manager; it does not automatically create distributed transactions.

## 12. Testing Commit and Rollback

Testing operators with mocks can verify that a pipeline emits the expected signals, but proving actual rollback requires integration tests with a real reactive database and driver. A typical scenario writes a record, intentionally triggers an error in the next operation, and re-queries to verify the first record is gone.

Example test structure with a reactive repository:

```java
@Test
void rollsBackWhenSecondWriteFails() {
    Mono<Void> work = orderRepository.save(order)
        .then(Mono.error(new IllegalStateException("force rollback")));

    StepVerifier.create(transactionalOperator.transactional(work))
        .expectError(IllegalStateException.class)
        .verify();

    StepVerifier.create(orderRepository.findById(order.id()))
        .verifyComplete();
}
```

This illustrative example must run in an integration test with a real R2DBC database or Testcontainers, and the test framework must not wrap the entire test in an outer transaction that distorts observations. Depending on the database, ensure the query Publisher finishes before evaluating state.

Testing a successful commit:

```java
StepVerifier.create(
        transactionalOperator.transactional(orderRepository.save(order))
    )
    .expectNextMatches(saved -> saved.id().equals(order.id()))
    .verifyComplete();

StepVerifier.create(orderRepository.findById(order.id()))
    .expectNextCount(1)
    .verifyComplete();
```

In addition to commit/rollback, test:

- Errors emitted at each step inside the transaction.
- Publishers completing empty and their corresponding business rules.
- `onErrorResume` placed inside and outside the transaction boundary.
- Cancellation when a subscriber stops consuming a `Flux`.
- Timeout, isolation, and propagation for the database in use.
- Whether multiple repository operations actually participate in the same transaction manager.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `R2dbcTransactionManager` for JDBC repositories | JDBC does not join R2DBC transactions | Use the transaction manager matching the resource type |
| Calling `.block()` inside a reactive transaction | Blocks threads and can detach from reactive context | Compose Publishers using operators |
| Calling `.subscribe()` inside a transaction callback | Creates an independent subscription that may run outside the transaction | Return the Publisher to the current pipeline |
| Placing `onErrorResume` inside a transaction and forgetting rollback | Error turns into completion and transaction may commit | Place recovery after the operator or mark rollback-only |
| Wrapping an unbounded `Flux` in a transaction | Transaction never finishes, holding connections too long | Split into batches or short transactions |
| Assuming receiving `onNext` means committed | Transactions only end when the Publisher terminates | Confirm commit via completion or business outcomes |
| Assuming database rollback undoes HTTP/emails | External side effects persist | Use outbox, idempotency, or sagas |
| Using multiple transaction managers expecting one shared transaction | Resources may commit/roll back independently | Design explicit distributed coordination |

## 14. Reactive Transaction Design Workflow

When placing a transaction around a pipeline, determine:

1. **Which resources must be atomic?** List the database and repositories that must commit or roll back together.
2. **Which transaction manager owns the resources?** Use the matching `ReactiveTransactionManager`, such as `R2dbcTransactionManager` for R2DBC.
3. **Where is the Publisher boundary?** Wrap the exact chain of operations with `transactional` or place `@Transactional` on the reactive service method.
4. **Is the source finite?** Avoid holding transactions around long or unbounded `Flux`es; consider small batches.
5. **Where are errors recovered?** Ensure errors requiring rollback cross the transaction boundary or mark rollback-only.
6. **Are there non-database side effects?** Separate via outbox/saga and enforce consumer idempotency.
7. **Is the same subscription/context preserved?** Never block, self-subscribe, or detach work from the pipeline.
8. **Has it been tested with a real database?** Verify commit, rollback, cancellation, and transaction properties via integration tests.

`TransactionalOperator` brings transactions into the Publisher–Subscriber model: transactions start when subscriptions run, data operations share the reactive transaction context, and they commit or roll back based on termination signals and transaction status. By choosing the right transaction manager, keeping boundaries short, placing error handling properly, and testing against real drivers/databases, you can coordinate multiple reactive data operations into a consistent business unit without blocking threads.
