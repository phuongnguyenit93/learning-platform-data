# Coordinating Multiple Operations Within a Single Transaction

A business operation often consists of multiple interrelated data operations. When creating an order, an application may need to save the order, save its line items, update inventory counts, and write audit history. If one step fails, prior changes must be undone so data does not end up in a half-completed state. A transaction provides an atomic boundary for that group of operations.

In reactive applications using Spring and R2DBC, transactions are tied to subscriptions and Reactor Context. Therefore, repository operations must be composed within the same pipeline and the same transaction boundary. `TransactionalOperator` lets you wrap a publisher in a transaction; `@Transactional` also supports methods returning reactive types when the application uses a reactive transaction manager. Calling `subscribe()` or `block()` between steps detaches work from this boundary and breaks unified transaction coordination.

## 1. Identify Which Operations Must Succeed Together

Suppose creating an order requires the following steps:

1. Save the order record.
2. Save each line item linked to the newly created order ID.
3. Update the inventory record in the same database.
4. Complete and return the order to the caller.

If steps 1 and 2 succeed but step 3 fails, the system must not leave behind the order and line items without updated inventory. Write operations targeting the same database and transaction manager can be grouped into one transaction to commit or roll back together.

Not everything happening in a request belongs inside a transaction. Calling an external payment service, sending emails, or waiting for user confirmation can prolong a transaction and hold connections/locks too long. A database transaction should wrap the group of data operations needing atomicity; side effects in external systems require a separate coordination strategy.

## 2. Reactive Transactions Are Tied to Subscription

In R2DBC, the reactive transaction manager acquires a connection and binds transactional resources to the subscription's Reactor Context. Repositories joining the same transaction must share the same `ConnectionFactory` and reactive transaction manager configuration. When the publisher is subscribed to, the transaction begins; when the chain completes normally, the transaction commits; when the chain emits an error, the transaction rolls back according to default policy.

```mermaid
sequenceDiagram
    participant C as Caller
    participant T as TransactionalOperator
    participant R as Repositories
    participant DB as Database
    C->>T: subscribe to wrapped publisher
    T->>DB: begin transaction / acquire connection
    T->>R: execute operations in the same Context
    R->>DB: INSERT / UPDATE
    DB-->>R: result of each operation
    alt All complete successfully
        T->>DB: COMMIT
        T-->>C: onComplete / result
    else Error occurs
        T->>DB: ROLLBACK
        T-->>C: onError
    end
```

A transaction is not created just because a service method is called or a publisher is assembled. It starts when a subscription crosses the transaction boundary. This is why reactive methods should return the publisher to the caller and let the framework or orchestration layer manage subscription.

## 3. Sequential Coordination Using flatMap and then

When a later step needs data from an earlier step, use `flatMap`. When it only needs to wait for the previous step to finish before running the next, use `then`:

```java
Mono<Order> createOrder(CreateOrder command) {
    return orderRepository.save(Order.from(command))
        .flatMap(savedOrder ->
            saveLines(savedOrder, command.items())
                .then(inventoryRepository.reserve(
                    savedOrder.id(), command.items()))
                .thenReturn(savedOrder)
        );
}

private Mono<Void> saveLines(Order order, List<CreateOrderItem> items) {
    return Flux.fromIterable(items)
        .concatMap(item -> orderLineRepository.save(
            OrderLine.from(order.id(), item)))
        .then();
}
```

`orderRepository.save` emits the saved order. `flatMap` takes that order ID to create the line items. `concatMap` saves each line item in order, and `then` waits for the entire line-item saving publisher to finish before updating inventory. `thenReturn` re-emits the order once the inventory update completes.

The repository methods in this example must participate in the same reactive transaction manager and transaction context. When wrapped in a transaction at the service or caller layer, all writes sit within a single commit/rollback boundary.

If line items are independent, you might consider `flatMap` to handle multiple operations concurrently. However, do not assume a single R2DBC connection can safely execute multiple concurrent statements. Some drivers serialize statements on a connection or do not support multiple simultaneous statements. For operations sharing a connection in the same transaction, `concatMap` is the more predictable choice; only raise concurrency after verifying driver and repository semantics.

## 4. Wrapping an Operation Chain with TransactionalOperator

`TransactionalOperator` is the explicit way to set a transaction boundary around a publisher:

```java
@Service
class OrderService {
    private final OrderRepository orderRepository;
    private final OrderLineRepository orderLineRepository;
    private final InventoryRepository inventoryRepository;
    private final TransactionalOperator tx;

    OrderService(
            OrderRepository orderRepository,
            OrderLineRepository orderLineRepository,
            InventoryRepository inventoryRepository,
            TransactionalOperator tx) {
        this.orderRepository = orderRepository;
        this.orderLineRepository = orderLineRepository;
        this.inventoryRepository = inventoryRepository;
        this.tx = tx;
    }

    Mono<Order> create(CreateOrder command) {
        Mono<Order> work = orderRepository.save(Order.from(command))
            .flatMap(order -> saveLines(order, command.items())
                .then(inventoryRepository.reserve(
                    order.id(), command.items()))
                .thenReturn(order));

        return tx.transactional(work);
    }
}
```

`tx.transactional(work)` creates a transaction-managed publisher. When the caller subscribes to the returned publisher, the transaction opens before repository work runs. The `Order` result is forwarded downstream only after the transaction completes according to the operator's semantics.

You can also use the compose style:

```java
return work.as(tx::transactional);
```

Both styles express wrapping the publisher. Choose one consistent style in your codebase so readers recognize transaction boundaries easily.

## 5. Using @Transactional on Reactive Methods

Spring supports declarative transactions for methods returning reactive types when a matching reactive transaction manager is configured:

```java
@Service
class OrderService {
    private final OrderRepository orderRepository;
    private final OrderLineRepository orderLineRepository;

    @Transactional
    public Mono<Order> create(CreateOrder command) {
        return orderRepository.save(Order.from(command))
            .flatMap(order -> Flux.fromIterable(command.items())
                .concatMap(item -> orderLineRepository.save(
                    OrderLine.from(order.id(), item)))
                .thenReturn(order));
    }
}
```

With reactive methods, the transaction binds to subscribing to the returned publisher, not to a synchronous block ending when the Java method returns. Ensure calls pass through the Spring proxy; self-invocation within the same bean typically does not trigger the `@Transactional` interceptor. Do not call `subscribe()` inside the method because the transaction interceptor cannot control a detached subscription.

Choose `@Transactional` when the transaction is a stable part of a service's contract. Choose `TransactionalOperator` when you need per-pipeline boundaries, want to compose multiple publishers, or want the transaction scope visibly explicit in code. Avoid wrapping the same chain in multiple unnecessary transaction boundaries because propagation and rollback behavior can become confusing.

## 6. All Operations Must Join the Same Transaction Manager

A local transaction only guarantees atomicity for resources managed by that transaction manager. For multiple repositories to join one R2DBC transaction:

- They must use the same `ConnectionFactory` or resources managed by the transaction manager.
- Operations must run within the same subscription/transaction context.
- Do not create new subscriptions with `subscribe()` per repository call.
- Do not call `.block()` to obtain intermediate results between steps.
- Do not open independent connections outside the transaction manager's control.

If two repositories use two different `ConnectionFactory` instances, wrapping the publisher with one `TransactionalOperator` does not automatically turn them into a distributed transaction. One operation can commit in database A while database B rolls back. Across multiple databases or services, design sagas, outbox/inbox, or an explicitly supported distributed transaction mechanism; never assume a local reactive transaction spans all systems.

## 7. Errors Trigger Rollback; Error Recovery Placement Matters

When a publisher inside a transaction emits `onError`, the transaction operator receives the error and rolls back per its policy. Subsequent steps in the `then` or `flatMap` chain do not continue along the success path.

```java
Mono<Order> work = orderRepository.save(order)
    .flatMap(saved -> inventoryRepository.reserve(saved.id(), items)
        .thenReturn(saved));

return tx.transactional(work);
```

If `reserve` errors, the error escapes `work` and the transaction rolls back the order save as well, provided both participate in the same transaction.

A common mistake is recovering from errors inside the transaction boundary:

```java
// Caution: the error is turned into a success result inside the transaction.
return tx.transactional(work
    .onErrorResume(error -> Mono.just(fallbackOrder)));
```

After `onErrorResume`, the inner publisher can complete normally. The transaction operator sees completion instead of an error and can commit changes made prior to the error. If the goal is to roll back and then translate the error into a business response, place recovery outside the transaction:

```java
Order fallbackOrder = Order.unavailable(orderId);

return tx.transactional(work)
    .onErrorResume(InventoryUnavailableException.class,
        error -> Mono.just(fallbackOrder));
```

In this approach, the return type of the recovered publisher remains `Mono<Order>`, compatible with `work`; the transaction operator observes the error and rolls back before the outer publisher emits the fallback value. In real business logic, only return a fallback value if the contract allows representing an un-updated state that way. If a different rollback policy is needed, use transaction status and mark rollback-only inside `TransactionalOperator.execute`; make commit/rollback decisions explicit instead of swallowing errors accidentally.

## 8. Empty Completion Does Not Automatically Roll Back

`Mono.empty()` is a normal completion, not an error. If a repository operation finds no record and returns empty, the transaction may commit earlier changes if the overall publisher completes normally.

For example, if you must ensure an order exists before updating:

```java
Mono<Void> updateOrder(String id, OrderChange change) {
    Mono<Void> work = orderRepository.findById(id)
        .switchIfEmpty(Mono.error(new OrderNotFoundException(id)))
        .flatMap(order -> orderRepository.save(order.apply(change)))
        .then();

    return tx.transactional(work);
}
```

`switchIfEmpty` converts a missing order into a domain exception. That error escapes the transaction and triggers rollback. If business logic treats not-found as a normal outcome, you can return empty and accept a commit/no-op; the key is making the semantics explicit.

Do not use `switchIfEmpty` after a `Mono<Void>` to detect whether an operation succeeded or failed. A `Mono<Void>` completing successfully emits no `onNext` either, so it is inherently an empty completion from a payload perspective.

## 9. Do Not Arbitrarily Run Independent Work in Parallel Inside a Transaction

`Mono.when` or `flatMap` can subscribe to multiple publishers concurrently. That fits independent calls when resources support concurrency. Inside an R2DBC transaction, however, repositories typically share a connection bound to the transaction context. Not every driver permits concurrent statements on the same connection.

For dependent writes or operations sharing one connection, prefer sequential execution:

```java
Mono<Void> work = repository.save(first)
    .then(repository.save(second))
    .then(repository.save(third))
    .then();
```

If parallel execution is needed, verify driver, connection, and transaction manager semantics; measure actual concurrency and check commit ordering. Creating separate transactions to run in parallel no longer guarantees all operations belong to a single atomic transaction.

## 10. Keep Transactions Short and Avoid Calling External Services

A transaction holds a connection and possibly locks until commit or rollback. If a transaction contains a slow HTTP request, email send, or broker wait, the database connection stays pinned during that wait. This reduces pool capacity and raises timeout/deadlock risks.

Perform validations or non-transactional reads before opening the transaction whenever possible. Inside the transaction, keep only the data operations requiring atomicity and aim to finish quickly. Do not call an external payment API and only decide afterward whether to commit the database unless a clear coordination mechanism exists.

A common pattern is the transactional outbox: inside the same transaction, write business data and an outbox record. After commit, a separate worker reads the outbox and sends events to the broker or external service. If delivery fails, the worker can retry based on outbox state; events are not lost just because the process stops after commit.

```mermaid
flowchart LR
    A[Service] --> B[Reactive DB transaction]
    B --> C[Update business rows]
    B --> D[Insert outbox row]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[External broker/service]
```

An outbox does not create a distributed transaction with the broker; it records the intent to publish an event alongside data in the database. Workers must handle duplicate sends safely, track state, and implement a retry policy.

## 11. Isolation and Data Contention

Transactions ensure operations share a commit/rollback boundary, while isolation between concurrent transactions depends on the database and transaction manager isolation levels. A transaction alone does not prevent every business race condition.

For example, two requests simultaneously read an available stock count of 1 and both create orders. If both decide stock is available before decrementing, data can be oversold if the update statement does not guard against the race condition.

You can use a conditional update:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :productId
  AND available >= :quantity;
```

Then check the updated row count. If zero rows changed, inventory was insufficient or the record did not exist; convert that result into a domain error if the transaction must roll back. Depending on the model, you can use optimistic locking with a version column, pessimistic locking, or a higher isolation level. Weigh deadlocks and transaction retry capability when the database reports conflict errors.

## 12. Cancellation and Rollback

Downstream can cancel a subscription before a transaction finishes, such as when a client disconnects or the caller times out. The transaction manager receives cancellation and performs cleanup/rollback according to reactive transaction manager semantics. Never assume work committed just because one repository step emitted `onNext`; commit occurs at the transaction boundary when the chain completes successfully.

Cancellation can arrive after the database has executed a statement but before the transaction commits. While the transaction is still open, rollback can undo the changes. If commit already finished before cancellation was processed, the data is already persisted. Thus, the caller might not receive a response even though the operation committed; for retryable commands, use idempotency keys or unique business IDs to prevent duplicate records.

Never call `subscribe()` inside a transaction to launch a "background" step. The new subscription might not participate in the transaction and will not be canceled/rolled back with the main chain. Return the publisher so the transaction operator manages the full lifecycle.

## 13. Testing Atomicity with StepVerifier and a Real Database

Unit tests can verify publisher ordering, but atomicity must be verified against the corresponding transaction manager and database. An integration test can:

1. Call the order creation service with valid data and verify the order and line items are saved.
2. Configure a middle step in the chain to emit an error after an earlier step has written.
3. Subscribe and verify the publisher terminates with an error.
4. Re-query the database in an independent transaction/test scope and verify no records written before the error remain.

Example publisher test structure:

```java
StepVerifier.create(orderService.create(commandThatFailsAtInventory))
    .expectError(InventoryUnavailableException.class)
    .verify();

StepVerifier.create(orderRepository.findByBusinessKey(commandThatFailsAtInventory.key()))
    .verifyComplete();
```

The verification query must run after the main operation's transaction has ended and must not accidentally participate in an open test transaction. If using test transactions that auto-rollback after each test, inspect how the test framework manages reactive transactions so assertions observe the true commit/rollback state.

Also test additional cases: repository returning empty; errors at the first, middle, and final steps; errors recovered inside vs. outside the transaction; cancellation; optimistic lock conflicts; and retries after deadlock/serialization errors if supported by the application. Inspect database state directly, not just `onError` signals.

## 14. Choosing Transaction Boundaries by Business Logic

| Scenario | Coordination Approach |
| --- | --- |
| Multiple writes to the same database must succeed together | Wrap one pipeline with `TransactionalOperator` or reactive `@Transactional` |
| Later step needs ID/result from earlier step | Use `flatMap` |
| Later step only waits for earlier step to finish | Use `then`/`thenReturn` |
| Missing data in one step must trigger rollback | Convert empty to error before leaving the transaction |
| Must turn error into a response after rollback | Recover errors outside the transaction-wrapped publisher |
| Write to database then emit external event | Write outbox inside transaction, publish after commit |
| Multiple databases or services must coordinate | Use saga/outbox or an explicitly designed distributed mechanism |

Determine which data changes must be atomic, ensure all repositories share the same transaction manager, and compose them within one subscription. Use `flatMap` for dependencies, `then` for completion order, and restrict transactions to the data operations needing protection. Handle empty and error deliberately, avoid swallowing errors before the commit boundary, and never self-subscribe inside services. When coordinating with external systems, use outbox or sagas instead of stretching database transactions across network calls. That way, a reactive chain preserves data consistency while leveraging Project Reactor's asynchronous execution model.
