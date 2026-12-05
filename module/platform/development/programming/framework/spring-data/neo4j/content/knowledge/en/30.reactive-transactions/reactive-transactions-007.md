# Placing Retry at the Right Boundary to Re-run the Full Unit of Work

## Lesson objectives

In a Spring Data Neo4j (SDN) application using reactive repositories or `ReactiveNeo4jTemplate`, a business operation typically consists of multiple graph reads and writes. For instance, placing an order requires reading the customer, checking inventory, reserving the quantity, and creating the order. If a transient error occurs mid-way, the application may need to re-run the operation.

The decisive point is where `retryWhen` is placed relative to the transaction boundary. A proper retry must re-execute the entire unit of work inside a new transaction after the previous transaction has rolled back. Placing retry inside a transaction can cause attempts to share the same transaction context; a transaction that has already encountered an error is not always in a safe state to continue.

This lesson explains how to combine Reactor, `TransactionalOperator`, `@Transactional`, and the reactive transaction manager; classify retryable errors; design backoff, idempotency, and outbox; and test to verify that each attempt has its own transaction boundary.

## 1. Reactive transactions are bound to a subscription

In the reactive stack, an operation returning `Mono<T>` or `Flux<T>` describes a processing chain that will execute upon subscription. Merely creating a publisher does not mean queries have run or a transaction has opened.

SDN provides reactive components such as:

- Reactive repositories, returning `Mono` or `Flux`.
- `ReactiveNeo4jTemplate`, used for reactive mapping and querying.
- `ReactiveNeo4jTransactionManager`, managing Neo4j reactive transactions.
- `TransactionalOperator`, used to wrap a publisher in a transaction.

Reactive transactions are propagated through the Reactor Context instead of relying on thread-locals like traditional imperative transactions. Therefore, operations that must participate in the same transaction must belong to the same reactive chain and subscription.

For example, two repository operations chained with `flatMap` or `then` continue within the current reactive context:

```java
Mono<Order> createOrder(Order order) {
    return orderRepository.save(order)
            .flatMap(saved ->
                    inventoryRepository.reserve(saved.getSku(), saved.getQuantity())
                            .thenReturn(saved));
}
```

When this publisher is placed inside a reactive transaction, the repository operations can participate in the same Neo4j transaction if they use the same reactive transaction manager.

Do not call `subscribe()` inside a service to start an independent branch. Nor should you call `block()` to wait for a result in a reactive flow. Those practices detach work from the caller-managed subscription, making it difficult to coordinate transaction context, errors, and cancellation properly.

## 2. Identifying the unit of work to retry

Retry must cover the complete business unit. Suppose an order placement workflow consists of:

1. Finding the customer and verifying the customer is valid.
2. Reading current inventory.
3. Checking whether the requested quantity is available.
4. Updating inventory.
5. Creating the order.
6. Returning a receipt.

If step 5 encounters a transient error, retrying only the order creation statement may not be enough. Earlier steps may have read stale data, or the transaction may already be marked for rollback. On retry, the application needs to restart from step 1 to read the latest state and re-evaluate business conditions.

A transaction should contain all graph operations that must commit or roll back together. For example:

```java
private Mono<Receipt> persistOnce(PlaceOrderCommand command) {
    return customerRepository.findById(command.customerId())
            .switchIfEmpty(Mono.error(
                    new CustomerNotFoundException(command.customerId())))
            .flatMap(customer ->
                    inventoryRepository.findBySku(command.sku())
                            .switchIfEmpty(Mono.error(
                                    new InventoryNotFoundException(command.sku())))
                            .flatMap(inventory -> {
                                if (inventory.getAvailable() < command.quantity()) {
                                    return Mono.error(
                                            new InsufficientStockException());
                                }

                                inventory.reserve(command.quantity());

                                return inventoryRepository.save(inventory)
                                        .flatMap(savedInventory ->
                                                orderRepository.save(
                                                        Order.from(command, customer, savedInventory)))
                                        .map(Receipt::from);
                            }));
}
```

This represents a single attempt. It does not itself decide retry or open a transaction. Separating this unit of work makes it clear where to place the transaction boundary and retry boundary in the service layer.

Not every error should re-run the entire workflow. Business errors such as insufficient stock or a missing customer should be returned to the caller. Retry is meant only for transient errors where a subsequent attempt has a chance to succeed.

## 3. Placing the transaction inside the retry boundary

With `TransactionalOperator`, operator order matters. The recommended pattern is to wrap the publisher in a transaction first, and then place retry outside the transaction:

```java
@Service
public class CheckoutService {

    private final TransactionalOperator transactionalOperator;
    private final CustomerRepository customerRepository;
    private final InventoryRepository inventoryRepository;
    private final OrderRepository orderRepository;

    public CheckoutService(
            TransactionalOperator transactionalOperator,
            CustomerRepository customerRepository,
            InventoryRepository inventoryRepository,
            OrderRepository orderRepository) {
        this.transactionalOperator = transactionalOperator;
        this.customerRepository = customerRepository;
        this.inventoryRepository = inventoryRepository;
        this.orderRepository = orderRepository;
    }

    public Mono<Receipt> placeOrder(PlaceOrderCommand command) {
        return Mono.defer(() -> persistOnce(command))
                .as(transactionalOperator::transactional)
                .retryWhen(retrySpec());
    }

    private Mono<Receipt> persistOnce(PlaceOrderCommand command) {
        // Read customer, check inventory, save inventory and order.
        // Return Mono<Receipt> for the entire business workflow.
        return buildOrderWorkflow(command);
    }
}
```

In this chain:

- `Mono.defer(...)` creates the work publisher upon subscription and invokes the workflow builder again on each new subscription.
- `transactionalOperator.transactional(...)` opens a transaction for that subscription.
- `retryWhen(...)` sits outside the transactional publisher. When a retryable error occurs, Reactor resubscribes to the transaction-wrapped publisher.
- Each resubscription goes through the transaction operator, the previous transaction has finished with a rollback, and the next attempt receives a fresh transaction.

You can visualize the sequence:

```mermaid
flowchart TD
    A[Caller subscribes] --> B[Retry boundary]
    B --> C[Subscribe to transaction publisher]
    C --> D[Open new Neo4j transaction]
    D --> E[Run full business workflow]
    E --> F{Result}
    F -->|Success| G[Commit transaction]
    F -->|Retryable error| H[Rollback transaction]
    H --> I[Backoff]
    I --> C
    F -->|Non-retryable error| J[Propagate error]
    G --> K[Return result]
```

If the first attempt reads inventory and encounters a deadlock or transient error, that transaction is rolled back. The next attempt re-reads the data in a new transaction, re-evaluates stock, and re-runs the entire operation.

## 4. Placing retry inside the transaction is the wrong boundary

Consider the following chain:

```java
public Mono<Receipt> placeOrder(PlaceOrderCommand command) {
    return Mono.defer(() -> persistOnce(command))
            .retryWhen(retrySpec())
            .as(transactionalOperator::transactional);
}
```

Here, the transaction operator wraps the chain that already includes retry. Errors from `persistOnce` are handled by `retryWhen` before reaching the transaction boundary. The transaction operator may only see the final outcome of the entire retry sequence.

The consequences are:

- Subsequent attempts may run inside the same transaction context as the previous attempt.
- A transaction that has already experienced a database error may no longer be usable for subsequent queries.
- Reads or writes from the previous attempt are not guaranteed to have rolled back before retrying.
- The goal of "one attempt = one independent transaction" is not achieved.

When a Neo4j write fails, the database or driver may already have marked the transaction failed or terminated it. Catching the error internally and continuing to reuse the same transaction is not a valid way to recover that transaction.

Remember the rule: **retry wraps the transactional publisher**. Each attempt must start a transaction, execute the full workflow, and commit or roll back before deciding whether to try again.

## 5. Configuring TransactionalOperator for Neo4j

You can create a `TransactionalOperator` from Neo4j's reactive transaction manager:

```java
@Configuration
public class ReactiveTransactionConfiguration {

    @Bean
    TransactionalOperator neo4jTransactionalOperator(
            ReactiveNeo4jTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
```

If Spring Boot or your SDN configuration already provides a reactive transaction manager, inject that bean. Do not create a second manager pointing to a different driver/database than the one used by your reactive repositories.

If the application has multiple reactive transaction managers, select the right manager when creating the operator. A publisher using reactive Neo4j repositories wrapped by another database's transaction manager will not get a Neo4j transaction as intended.

Use `TransactionalOperator` when you need the transaction boundary to be explicit right inside the reactive chain or when you need different boundary styles. If the use case is straightforward and the transaction boundary matches a public service method, reactive `@Transactional` can also be a good fit.

## 6. Using @Transactional with reactive methods

Spring supports declarative transactions for methods returning reactive types. With SDN, the method needs to run under Neo4j's reactive transaction manager and return a publisher such as `Mono` or `Flux`.

For example, isolate a single attempt into its own bean:

```java
@Service
public class OrderAttemptService {

    @Transactional(transactionManager = "reactiveNeo4jTransactionManager")
    public Mono<Receipt> persistOnce(PlaceOrderCommand command) {
        return Mono.defer(() -> buildOrderWorkflow(command));
    }
}
```

A coordinating service places retry outside the transactional call:

```java
@Service
public class CheckoutFacade {

    private final OrderAttemptService orderAttemptService;

    public CheckoutFacade(OrderAttemptService orderAttemptService) {
        this.orderAttemptService = orderAttemptService;
    }

    public Mono<Receipt> placeOrder(PlaceOrderCommand command) {
        return Mono.defer(() -> orderAttemptService.persistOnce(command))
                .retryWhen(retrySpec());
    }
}
```

Each time retry resubscribes to `Mono.defer`, the call goes through the Spring proxy of `OrderAttemptService`. The transaction interceptor applies a transaction to that attempt's publisher. Separating beans also avoids self-invocation bypassing the proxy.

The transaction manager name in the example is illustrative; use the actual bean name in your application. If there is only one matching reactive transaction manager, specifying the name explicitly may not be needed.

Do not place `retryWhen` inside the `@Transactional` method if the goal is to roll back and open a new transaction for each attempt. If the transactional method contains the retry itself, the interceptor sees a single publisher and the transaction boundary spans the entire retry sequence.

## 7. Retry only transient errors

Do not retry every exception. Many errors will not disappear when re-executed:

| Error category | Should auto-retry? | Reason |
|---|---|---|
| Deadlock or transient transaction failure | Usually yes, with a limit | A new attempt may acquire locks under updated state |
| Temporary connection loss or leader switchover | Possibly, depending on commit state and safe retryability | Infrastructure may recover |
| Uniqueness constraint violation from input data | No | Repeating the same input will keep failing |
| Cypher syntax error or wrong property name | No | The query needs to be fixed |
| Authentication/authorization failure | No | Retrying does not fix access permissions |
| Validation error or insufficient stock | No | These are business outcomes |
| Optimistic locking conflict | Do not retry blindly | Must re-read and recompute against the latest state |
| Timeout | Only with an explicit policy | Commit outcome may be uncertain to the caller |

When using Spring exception translation, you can filter by `TransientDataAccessException` if Neo4j transient errors map into that hierarchy in your application's version. If driver exceptions propagate directly, the predicate must check the error code and retryability per the Neo4j Java Driver. Do not use a broad condition like "retry every `RuntimeException`".

Example with Spring's transient exception:

```java
import org.springframework.dao.TransientDataAccessException;
import reactor.core.Exceptions;

private boolean isRetryable(Throwable error) {
    Throwable cause = Exceptions.unwrap(error);
    return cause instanceof TransientDataAccessException;
}
```

This is an illustrative predicate for an application that has verified its exception translation. If exceptions are wrapped across multiple layers or driver exceptions are not translated into Spring exceptions, add cause traversal logic and match the specific transient error codes. Do not treat every `DataAccessException` as transient.

## 8. Designing backoff, jitter, and attempt limits

If many requests hit a transient error at once, retrying immediately can cause them to contend on the same locks again simultaneously. Exponential backoff increases the wait interval between attempts; jitter adds randomness so requests do not all retry at the exact same moment.

Example:

```java
private Retry retrySpec() {
    return Retry.backoff(3, Duration.ofMillis(100))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(this::isRetryable)
            .onRetryExhaustedThrow(
                    (spec, signal) -> signal.failure());
}
```

Meaning:

- `Retry.backoff(3, ...)` allows up to three retries after the initial execution, for a maximum of four executions.
- The delay starts at 100 ms and grows exponentially.
- `maxBackoff` caps the maximum wait duration.
- `jitter(0.5)` spreads retry timing across requests.
- `filter(...)` allows retries only for errors identified as transient.
- `onRetryExhaustedThrow(...)` preserves the final error as the failure cause when retries are exhausted.

Backoff values and retry counts should align with SLAs, request timeouts, and Neo4j recovery characteristics. Do not set the retry count so high that a single request holds resources for too long. If total backoff duration exceeds the HTTP request timeout, the caller may cancel the subscription before retries finish.

Distinguish total attempts from retry count. With the configuration above, the initial execution is not counted as a retry; three additional retries result in up to four workflow executions.

## 9. Using Mono.defer so each attempt actually rebuilds the work

Reactive publishers are usually lazy and cold, but when a workflow is assembled from calls with assembly-time side effects, wrap it in `Mono.defer` to rebuild the work for each subscription.

Example:

```java
return Mono.defer(() -> {
    logAttempt();
    return persistOnce(command);
})
.as(transactionalOperator::transactional)
.retryWhen(retrySpec());
```

Each subscription to this publisher invokes the `Mono.defer` supplier again. This is the proper place to construct query publishers or read state that needs refreshing for the attempt.

Avoid creating a hot publisher or launching side effects outside the reactive chain and expecting `retryWhen` to re-run that work. Retry only resubscribes to the upstream publisher; it does not redo an imperative operation that ran once at assembly time.

Also avoid generating a new business ID inside `defer` on each attempt if all attempts represent the same request. Generate the command ID/idempotency key once at the start of the request and pass that same value across every retry.

## 10. Idempotency when the commit outcome is uncertain

Situations arise where a transaction commits in Neo4j, but the connection drops before the application receives confirmation. The caller sees only an error and may retry, even though the prior attempt actually succeeded.

If each retry creates a new order with a random ID, the business flow can generate duplicate data. Using a stable idempotency key for the same request helps identify an already-executed operation.

Example constraint:

```cypher
CREATE CONSTRAINT order_operation_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE o.operationId IS UNIQUE;
```

Upsert by idempotency key:

```cypher
MERGE (o:Order {operationId: $operationId})
ON CREATE SET
    o.customerId = $customerId,
    o.sku = $sku,
    o.quantity = $quantity,
    o.createdAt = datetime()
RETURN o
```

The same `operationId` is used for every attempt of the same request. If the previous attempt committed, the next attempt can locate the existing order instead of creating a new node.

In practice, verify that the payload of a request reusing an idempotency key matches the original request. You can store a request hash or immutable fields to reject cases where the same key arrives with different content. An idempotency key should never be reused for two independent business operations.

Idempotency does not replace transactions. It handles the same request being submitted again; transactions ensure that graph changes within a single attempt commit or roll back together.

## 11. Do not blindly retry external side effects inside a transaction

A Neo4j transaction can roll back changes in the graph. It cannot automatically roll back a sent email, an HTTP call made to a payment service, or a message published to an external broker.

Dangerous example:

```java
return orderRepository.save(order)
        .flatMap(saved ->
                paymentClient.charge(saved).thenReturn(saved))
        .as(transactionalOperator::transactional)
        .retryWhen(retrySpec());
```

If payment succeeds but the Neo4j transaction subsequently fails, a retry could charge the customer a second time. Rolling back the graph does not undo the transaction in the payment service.

A common design pattern is the transactional outbox:

1. Inside the Neo4j transaction, save the order and an outbox node/event with a stable ID.
2. Commit both the order and the outbox event together.
3. A separate publisher reads unprocessed events and dispatches them to external systems.
4. Mark the event as sent or persist processing state.
5. External consumers use the event ID as a deduplication key to handle duplicate deliveries.

Create a uniqueness constraint for the event ID so writing the same event twice does not create two outbox nodes:

```cypher
CREATE CONSTRAINT outbox_event_id_unique IF NOT EXISTS
FOR (e:OutboxEvent)
REQUIRE e.eventId IS UNIQUE;
```

Example writing the outbox inside the same transaction:

```cypher
MERGE (o:Order {operationId: $operationId})
ON CREATE SET
    o.status = 'CREATED',
    o.createdAt = datetime()
MERGE (e:OutboxEvent {eventId: $eventId})
ON CREATE SET
    e.type = 'ORDER_CREATED',
    e.orderOperationId = $operationId,
    e.status = 'PENDING',
    e.createdAt = datetime()
RETURN o, e
```

If the transaction rolls back, both `Order` and `OutboxEvent` roll back. If it commits, the publisher can proceed to send the event afterward. The publisher still needs retries and deduplication because a successful send with a lost acknowledgement can also produce duplicate deliveries.

## 12. Retry, timeout, and cancellation

`retryWhen` handles error signals (`onError`). It does not automatically retry when a subscriber actively cancels the subscription (`cancel`).

In a reactive transaction:

- When the publisher completes successfully, the transaction commits.
- When the publisher terminates with an error, the transaction rolls back according to the transaction manager.
- When the subscriber cancels, the transaction manager performs cleanup/rollback per the reactive transaction lifecycle.
- When a timeout emits an error, retry can run if the predicate permits that error.

Timeouts must be handled carefully. If a timeout occurs before the transaction commits, upstream cancellation usually triggers transaction cleanup. However, if the connection drops during commit, the caller may not know whether the commit succeeded. This is another reason to use a stable idempotency key.

Do not retry cancellation as if it were a transient failure. If the user has navigated away or the HTTP client has disconnected, continuing to re-run the entire business flow wastes resources with no caller left to receive the result.

## 13. Combining retry with @Transactional and TransactionalOperator

| Approach | Retry placement | Transaction boundary |
|---|---|---|
| `TransactionalOperator` | After `.as(transactionalOperator::transactional)` | Each retry subscribes to a new transactional publisher |
| `@Transactional` on single-attempt method in separate bean | At the caller outside the proxy invocation | Each invocation/resubscription to the transactional method gets its own transaction |
| Retry inside `@Transactional` method | Inside the method | Retries stay within the method's transaction boundary |
| Retry before transaction operator | Upstream of transaction operator | A single transaction wraps the entire retry sequence |

Choose one transaction management approach for a given boundary to avoid unnecessary nesting of operators and annotations. If nested transactions are needed, understand propagation and actual support in the reactive transaction manager before applying them.

If calling the Neo4j Java Driver directly using managed transaction functions like `executeRead` or `executeWrite`, the driver has its own retry mechanism for retryable transaction function errors. That flow differs from transactions opened explicitly through Spring's `ReactiveNeo4jTransactionManager`. Clarify which layer is responsible for retries to avoid accidentally multiplying attempts by nesting driver retries and Reactor retries.

With `@Transactional`, avoid self-invocation. If a retrying method calls another transactional method in the same class via `this.method()`, that call bypasses the proxy in proxy mode. Moving the single-attempt method into another bean so the caller retries outside the proxy is an easy-to-control approach.

## 14. Testing retries and transaction boundaries

A test that only checks the final success result is not enough. You should verify the attempt count, transaction count, rollback state, and that graph operations re-run from the beginning.

Scenarios worth testing:

1. First attempt throws a transient exception; next attempt succeeds.
2. Each attempt opens a new transaction.
3. Changes from the failed attempt are absent from the graph after rollback.
4. The next attempt re-reads the latest data.
5. Validation errors or constraint violations are not retried.
6. When retries are exhausted, the final error is propagated to the caller.
7. The idempotency key remains unchanged across attempts.
8. Cancellation does not trigger retry.
9. External non-graph side effects are not repeated during transaction retries.
10. Outbox events are saved in the same transaction as the order.

Example testing retry behavior with Reactor Test:

```java
@Test
void shouldRetryWholeWorkflowAfterTransientFailure() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> workflow = Mono.defer(() -> {
        int attempt = attempts.incrementAndGet();

        if (attempt == 1) {
            return Mono.error(new TransientDataAccessResourceException(
                    "Temporary database failure"));
        }

        return Mono.just("created");
    });

    StepVerifier.create(
                    workflow.retryWhen(Retry.max(1)))
            .expectNext("created")
            .verifyComplete();

    assertEquals(2, attempts.get());
}
```

This test only proves that Reactor resubscribes to the workflow. To verify transaction boundaries, write an integration test with the reactive Neo4j transaction manager and real Neo4j / Testcontainers:

- Wrap the workflow with `TransactionalOperator`.
- Perform a graph mutation and intentionally emit a transient error before the first attempt finishes.
- Let the next attempt succeed.
- Verify that the first transaction rolled back and the second transaction committed.
- Observe the transaction lifecycle using test instrumentation or transaction synchronization appropriate for your Spring version.
- Re-read the graph after the entire publisher finishes.

Do not wrap the whole test in a single test transaction if the goal is to verify multiple independent transactions. Each attempt must be observed as a separate transactional subscription.

## 15. Common pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Placing `retryWhen` before the transaction operator | Retries may run inside the same transaction boundary | Place retry after the transactional publisher |
| Retrying only the final query of a workflow | Reuses decisions based on data read before the error | Retry the entire business unit |
| Retrying every `RuntimeException` | Repeats validation, syntax, or constraint errors | Filter strictly for transient failures |
| No limit on retry attempts | Requests drag on and hold resources | Set max attempts and timeouts |
| Retrying immediately | Requests keep contending at the same time | Use exponential backoff and jitter |
| Generating a new ID on each attempt | One request can create multiple business nodes | Keep a stable idempotency key |
| Sending email or charging payment inside a retrying transaction | External side effects may repeat | Use an outbox and idempotent consumers |
| Calling `subscribe()` inside a service | Detaches the branch from the caller's transaction context | Return the publisher for the caller to control |
| Using `block()` in a reactive chain | Blocks threads and breaks the reactive model | Chain publishers using Reactor operators |
| Using an imperative transaction manager for reactive repositories | Transaction context is not propagated properly | Use `ReactiveNeo4jTransactionManager` |
| Placing retry inside a `@Transactional` method | Attempts stay within the same transaction boundary | Retry outside the transactional proxy |
| Assuming cancellation is retried too | `retryWhen` does not handle cancel signals | Design cleanup and cancellation separately |
| Failing to handle uncertain commit outcomes | Retries can create duplicate side effects | Use an idempotency key and re-read results |

## 16. Self-check

1. Why are reactive transactions bound to a subscription and the Reactor Context?
2. Which unit of work should be re-executed when a step mid-workflow encounters a transient failure?
3. Why must retry wrap the transactional publisher?
4. What can happen when `retryWhen` is placed before `TransactionalOperator`?
5. How does `Mono.defer` help when Reactor resubscribes?
6. When should you use `TransactionalOperator` and when can you use `@Transactional`?
7. Why does reactive `@Transactional` require methods to return `Mono` or `Flux`?
8. Which errors should not be retried automatically?
9. What issue do exponential backoff and jitter reduce when multiple requests retry at the same time?
10. Why must the idempotency key stay the same across attempts?
11. Can a Neo4j transaction roll back emails or payments that have already been sent?
12. How does a transactional outbox help coordinate graph writes and event publishing?
13. Why is cancellation different from an error in Reactor?
14. What should you verify to prove that each retry gets a new transaction?

Build an order placement workflow consisting of reading the customer, checking inventory, updating inventory, and creating the order. Wrap the workflow with `TransactionalOperator`, place `retryWhen` outside, and simulate a transient error on the first attempt. Verify that the first attempt's changes roll back, and the second attempt re-runs from the beginning and commits. Then reverse the operator order to observe the difference in transaction boundaries. Finally, add an idempotency key and an outbox event to test the case where commit occurred but the acknowledgement was lost.

## References

- [Spring Framework — Reactive Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Data Neo4j — Reactive repositories and transactions](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — ReactiveNeo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)
- [Reactor Core — Handling Errors and Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
- [Reactor Core — Retry API](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html)
- [Neo4j Java Driver — Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
