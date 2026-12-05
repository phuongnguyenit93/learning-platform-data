# Managing Transactions with `TransactionalOperator`

In a reactive business flow, multiple Neo4j operations may need to succeed or fail together. For example, when placing an order, the application creates the order and then deducts inventory. If the order is saved but the inventory deduction fails, the graph ends up in an inconsistent state. Spring's `TransactionalOperator` lets you wrap a `Mono` or `Flux` chain in a single transaction without manually opening a session, committing, or rolling back.

With Spring Data Neo4j (SDN), the corresponding transaction manager is `ReactiveNeo4jTransactionManager`. This manager handles reactive Neo4j transactions and places the transaction context into the Reactor Context. `TransactionalOperator` uses the manager to start the transaction when the publisher is subscribed to, maintain the transaction throughout the chain, and then commit on completion or roll back on error or cancellation.

## 1. Why use `TransactionalOperator`?

Reactive repositories and `ReactiveNeo4jClient` return publisher types such as `Mono<T>` and `Flux<T>`. These publishers describe the work to be performed; they typically do not execute immediately when created.

Suppose an order placement flow consists of:

1. Saving the `Order` node.
2. Finding the corresponding `Product`.
3. Checking and decrementing the available stock.
4. Returning the created order.

If each operation ran in its own transaction, step 1 could commit before step 3 fails. `TransactionalOperator` wraps the entire publisher as a single unit:

```mermaid
flowchart TD
    A[Subscribe publisher] --> B[Start Neo4j transaction]
    B --> C[Save Order]
    C --> D[Decrement inventory]
    D --> E{Chain completes?}
    E -->|Yes| F[Commit]
    E -->|Error or Cancel| G[Rollback]
    F --> H[Emit result]
    G --> I[Emit error or cancel signal]
```

The goal is to ensure that operations participating in the same Neo4j transaction are committed or rolled back as a unit. `TransactionalOperator` does not automatically make external services such as HTTP, email, or message brokers part of the Neo4j transaction.

## 2. Participating components

| Component | Role |
| --- | --- |
| `Driver` | Connects to Neo4j and provides resources for transactions |
| `ReactiveNeo4jTransactionManager` | `ReactiveTransactionManager` implementation for Neo4j |
| `TransactionalOperator` | Wraps a publisher or runs a callback inside a transaction |
| `ReactiveNeo4jRepository` | Executes entity operations reactively |
| `ReactiveNeo4jClient` | Executes custom Cypher reactively |
| Reactor Context | Carries the transaction context across the reactive pipeline |

`ReactiveNeo4jTransactionManager` has been provided by SDN since version 6.0. The manager and SDN components must share the same `Driver` bean so that repositories and clients can participate in the Spring-managed transaction.

## 3. Configuring `ReactiveNeo4jTransactionManager`

Spring Boot can auto-configure reactive repositories when Project Reactor is on the classpath. However, for reactive Neo4j, you must declare a `ReactiveTransactionManager` bean to enable transaction management.

Example configuration using the Spring-provided `Driver` and `ReactiveDatabaseSelectionProvider`:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;

@Configuration(proxyBeanMethods = false)
public class ReactiveNeo4jConfiguration {

    @Bean
    ReactiveNeo4jTransactionManager reactiveTransactionManager(
        Driver driver,
        ReactiveDatabaseSelectionProvider databaseSelectionProvider
    ) {
        return new ReactiveNeo4jTransactionManager(
            driver,
            databaseSelectionProvider
        );
    }
}
```

This constructor uses the database determined by `ReactiveDatabaseSelectionProvider`. If the application always uses the default database, you can use the constructor taking only `Driver`:

```java
new ReactiveNeo4jTransactionManager(driver)
```

Do not create a separate `Driver` solely for the transaction manager if repositories or `ReactiveNeo4jClient` use a different Driver. The transaction manager must manage the same resource used by the data operations.

## 4. Creating a `TransactionalOperator`

`TransactionalOperator.create(...)` creates an operator from a `ReactiveTransactionManager`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;

@Configuration(proxyBeanMethods = false)
public class TransactionOperatorConfiguration {

    @Bean
    TransactionalOperator transactionalOperator(
        ReactiveTransactionManager transactionManager
    ) {
        return TransactionalOperator.create(transactionManager);
    }
}
```

If the application has multiple transaction managers, use `@Qualifier` to inject the specific `ReactiveNeo4jTransactionManager`. A single operator can be shared across multiple service methods because it holds transaction configuration rather than the state of a specific execution.

You can inject the operator directly into a service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;

@Service
public class OperatorHolder {

    private final TransactionalOperator transactionalOperator;

    public OperatorHolder(TransactionalOperator transactionalOperator) {
        this.transactionalOperator = transactionalOperator;
    }
}
```

## 5. Operator-style usage: `transactional(publisher)`

This is the most direct approach. Build a `Mono` or `Flux` chain, then wrap the entire chain with `transactional(...)`:

```java
Mono<Order> work = orderRepository.save(order)
    .flatMap(savedOrder -> inventoryService.reserve(
        savedOrder.getProductId(),
        savedOrder.getQuantity()
    ).thenReturn(savedOrder));

return work.as(transactionalOperator::transactional);
```

`as(transactionalOperator::transactional)` is equivalent to:

```java
return transactionalOperator.transactional(work);
```

The entire `work` publisher runs inside the same transaction. If `reserve(...)` emits an error, `save(order)` is also rolled back provided both operations participated in that Neo4j transaction.

### Complete service example

Suppose a service saves an order and then updates inventory via `ReactiveNeo4jClient`:

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final ReactiveNeo4jClient neo4jClient;
    private final TransactionalOperator transactionalOperator;

    public OrderService(
        OrderRepository orderRepository,
        ReactiveNeo4jClient neo4jClient,
        TransactionalOperator transactionalOperator
    ) {
        this.orderRepository = orderRepository;
        this.neo4jClient = neo4jClient;
        this.transactionalOperator = transactionalOperator;
    }

    public Mono<Order> placeOrder(Order order) {
        Mono<Order> work = orderRepository.save(order)
            .flatMap(saved -> reserveInventory(
                saved.getProductId(),
                saved.getQuantity()
            ).thenReturn(saved));

        return work.as(transactionalOperator::transactional);
    }

    private Mono<Void> reserveInventory(String productId, int quantity) {
        return neo4jClient.query("""
                MATCH (p:Product {productId: $productId})
                WHERE p.available >= $quantity
                SET p.available = p.available - $quantity
                RETURN p.productId AS productId
                """)
            .bind(productId).to("productId")
            .bind(quantity).to("quantity")
            .fetch()
            .one()
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Product not found or insufficient stock")
            ))
            .then();
    }
}
```

The reactive repository is declared with `ReactiveNeo4jRepository`:

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface OrderRepository extends ReactiveNeo4jRepository<Order, String> {
}
```

If the product does not exist or stock is insufficient, the query returns no record. `switchIfEmpty(...)` turns that case into an error signal; the error propagates back through the transaction operator and causes the transaction to roll back. Without this check, `reserveInventory` could complete empty without an error, causing the order to commit even though no stock was reserved.

Remember: repository and client operations must participate in the same transaction context. If the service manually opens an independent session or transaction using the raw Driver, that operation will not automatically join the operator-managed transaction.

## 6. Callback-style usage: `execute(...)`

When you need access to the transaction status, use `execute(...)`. The callback receives a `ReactiveTransaction` so it can mark the transaction rollback-only:

```java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<Void> updateProfile(Profile profile) {
    return transactionalOperator.execute(status ->
        profileRepository.save(profile)
            .then(preferenceRepository.save(profile.getPreference()))
    ).then();
}
```

`execute(...)` returns a `Flux<T>` because the callback may return a multi-element publisher. When the callback returns only a `Mono`, you can use `.singleOrEmpty()` or `.then()` depending on the desired result type. `.then()` fits when you only care about completion or failure.

### Marking rollback-only

If the callback catches an error and converts it into a normal result, the transaction operator may see the publisher complete successfully. When business logic still requires a rollback, call `status.setRollbackOnly()` before recovering to a result:

```java
public Mono<Void> updateWithBusinessRule(Profile profile) {
    return transactionalOperator.execute(status ->
        profileRepository.save(profile)
            .then(validateProfile(profile))
            .onErrorResume(BusinessRuleException.class, error -> {
                status.setRollbackOnly();
                return Mono.empty();
            })
    ).then();
}
```

In the example, the business error is turned into an empty completion, yet the transaction is still marked rollback-only. Without calling `setRollbackOnly()`, swallowing the error with `onErrorResume` can cause the transaction to commit.

If the error does not need to be recovered into a normal result, let the error signal propagate outward. `TransactionalOperator` will roll back and forward the error to the subscriber.

## 7. Error signals and `onErrorResume` placement

Where you place the error-recovery operator directly affects the transaction outcome.

**Error recovery inside the transaction:**

```java
Mono<Void> work = updateOne()
    .then(updateTwo())
    .onErrorResume(error -> Mono.empty());

return transactionalOperator.transactional(work);
```

The transaction operator only sees a normally completing publisher. Unless marked rollback-only, the transaction may commit even though one operation failed.

**Error recovery outside the transaction:**

```java
return transactionalOperator.transactional(
        updateOne().then(updateTwo())
    )
    .onErrorResume(error -> fallbackResult());
```

Here, the error passes through the transaction operator first. The operator rolls back the transaction, and then the outer `onErrorResume` produces the fallback result for the caller.

Practical rule: if you want an error to trigger a rollback, do not swallow it before it crosses the `TransactionalOperator` boundary, unless you have called `setRollbackOnly()`.

## 8. A transaction only starts when the publisher is subscribed to

Reactor publishers are typically lazy. Calling a repository or constructing a `Mono` does not mean the query has executed:

```java
Mono<Order> result = transactionalOperator.transactional(
    orderRepository.save(order)
);
```

At the time `result` is assigned, the transaction is not open yet. The transaction begins when a subscriber subscribes to the publisher. When the chain finishes, the operator commits or rolls back and emits the outcome signal.

```mermaid
sequenceDiagram
    participant App as Application
    participant P as Publisher
    participant O as TransactionalOperator
    participant DB as Neo4j
    App->>P: Create Mono/Flux
    Note over App,P: No query executed, no transaction opened
    App->>O: Subscribe
    O->>DB: Start transaction
    O->>P: Subscribe publisher in transaction context
    P->>DB: Execute queries
    DB-->>P: Results
    P-->>O: Complete or Error
    O->>DB: Commit or rollback
    O-->>App: Emit final signal
```

Without a subscriber, no database operation is executed and no transaction is opened. If the same publisher is subscribed to twice, the chain can run twice and each subscription creates a separate transaction execution. Avoid manually subscribing multiple times to the same publisher unless intentional.

## 9. Reactor Context instead of ThreadLocal

Imperative transactions are typically bound to the current thread. Reactive transactions do not rely on thread-locals; Spring stores the transaction context in the Reactor Context so it travels along the reactive pipeline.

This means:

- Repository/client operations in the same pipeline can participate in the transaction even when a scheduler moves execution to another thread.
- There is no need to stay on a single physical thread from start to finish.
- Do not call `subscribe()` inside a service to launch a detached branch; the new subscription does not automatically inherit the outer pipeline's transaction context.
- Do not call `block()` to obtain a result and continue in a new pipeline; blocking can detach execution and lose reactive benefits.

What not to do:

```java
public Mono<Void> createOrder(Order order) {
    orderRepository.save(order).subscribe(); // Detached subscription
    return Mono.empty();
}
```

`subscribe()` here launches an independent execution flow. The method immediately returns a separate `Mono.empty()`, so the transaction operator wrapping the returned publisher does not cover saving the order.

Compose publishers using `flatMap`, `then`, `zip`, or appropriate operators and return the full chain to the caller:

```java
public Mono<Order> createOrder(Order order) {
    return orderRepository.save(order)
        .flatMap(saved -> createAudit(saved).thenReturn(saved))
        .as(transactionalOperator::transactional);
}
```

## 10. Cancel signals can also trigger rollback

In Reactive Streams, a subscriber can cancel its subscription. Operators such as `next()`, `take(n)`, or `timeout(...)` can emit a cancel signal upstream. Spring Framework specifies that a cancel signal on a publisher inside `TransactionalOperator` leads to a rollback.

Example:

```java
return transactionalOperator.transactional(
        eventRepository.saveAll(events)
    )
    .take(1);
```

`take(1)` sits downstream of the transactional publisher. After receiving one item, it cancels the upstream subscription. The transaction may be rolled back instead of committing the entire batch.

For a multi-element `Flux`, allow the subscriber to consume the full output if the transaction is meant to commit normally. If only one result is needed, design the query and return type as a `Mono` from the start rather than truncating a transactional `Flux`.

`timeout(...)` also requires careful attention. When a timeout cancels a publisher inside a transaction, the transaction rolls back; if you have a fallback, place it outside the transaction boundary when you want the transaction to roll back first before returning an alternative result.

## 11. Configuring propagation and timeout

`TransactionalOperator.create(transactionManager)` uses Spring's default transaction definition. When you need different propagation or timeout settings, create the operator with a `TransactionDefinition`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.DefaultTransactionDefinition;
import org.springframework.transaction.reactive.TransactionalOperator;

@Configuration(proxyBeanMethods = false)
public class TransactionSettingsConfiguration {

    @Bean
    TransactionalOperator transactionalOperator(
        ReactiveTransactionManager transactionManager
    ) {
        DefaultTransactionDefinition definition = new DefaultTransactionDefinition();
        definition.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRED);
        definition.setTimeout(20);

        return TransactionalOperator.create(transactionManager, definition);
    }
}
```

In the example, `PROPAGATION_REQUIRED` joins an existing transaction if one is active, or creates a new one if none exists. The timeout is specified in seconds. Other settings such as isolation and read-only must be checked against the capabilities of the transaction manager and database; not every resource supports every configuration level identically.

Common propagation behaviors:

| Propagation | Meaning |
| --- | --- |
| `REQUIRED` | Joins the current transaction or creates a new one if none exists; default |
| `REQUIRES_NEW` | Suspends the current transaction and opens a new transaction |
| `MANDATORY` | Requires an existing transaction to be active |
| `SUPPORTS` | Joins a transaction if one exists; otherwise runs without a new transaction |
| `NOT_SUPPORTED` | Suspends the current transaction and runs outside a transaction |

Choose propagation according to business boundaries. Do not use `REQUIRES_NEW` merely to avoid errors; the new transaction can commit independently of the outer transaction.

## 12. Using `TransactionalOperator` with reactive repositories and clients

SDN reactive repositories and `ReactiveNeo4jClient` are designed to participate in transactions managed by `ReactiveNeo4jTransactionManager`, as long as they share the same Driver and transaction context.

Example combining two repositories:

```java
public Mono<PurchaseResult> purchase(PurchaseCommand command) {
    Mono<PurchaseResult> work = orderRepository.save(command.toOrder())
        .flatMap(order -> paymentRecordRepository.save(
            PaymentRecord.forOrder(order, command.paymentReference())
        ).thenReturn(new PurchaseResult(order.getOrderNumber())));

    return work.as(transactionalOperator::transactional);
}
```

Both `save` calls are composed in the same publisher and same transaction. If saving the payment record emits an error, saving the order is rolled back.

For custom Cypher, use the Spring-injected `ReactiveNeo4jClient`:

```java
Mono<Void> markProcessed(String eventId) {
    return reactiveNeo4jClient.query("""
            MATCH (e:Event {eventId: $eventId})
            SET e.processed = true
            RETURN e.eventId AS eventId
            """)
        .bind(eventId).to("eventId")
        .fetch()
        .one()
        .switchIfEmpty(Mono.error(
            new IllegalArgumentException("Event not found")
        ))
        .then();
}
```

If this method is invoked inside a publisher already wrapped by `TransactionalOperator`, the query can join the active transaction. If you manually create a Driver/session or use a client not configured with the same transaction manager, the operation may run outside that transaction.

## 13. Distinguishing `TransactionalOperator` and `@Transactional`

Spring also supports `@Transactional` with `ReactiveTransactionManager`. Both approaches use Reactor Context and require methods to return reactive types.

| Criterion | `TransactionalOperator` | Reactive `@Transactional` |
| --- | --- | --- |
| Declaration style | Wraps a publisher directly or uses a callback | Annotates a method/service |
| Boundary | Visible directly at pipeline composition point | Applied by Spring proxy/interceptor |
| Status access | Callback receives `ReactiveTransaction` | Uses transaction status mechanism or lets errors propagate |
| Best suited for | A specific pipeline segment, programmatic handling | Stable business boundaries on service methods |
| Composition control | Explicit placement of which publisher is in the transaction | Relies on proxy invocation and returned publisher |

Declarative example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class ReactiveDocumentService {

    private final ReactiveDocumentRepository documentRepository;

    public ReactiveDocumentService(ReactiveDocumentRepository documentRepository) {
        this.documentRepository = documentRepository;
    }

    @Transactional
    public Mono<Document> rename(String id, String title) {
        return documentRepository.findById(id)
            .switchIfEmpty(Mono.error(new IllegalArgumentException("Not found")))
            .flatMap(document -> {
                document.setTitle(title);
                return documentRepository.save(document);
            });
    }
}
```

`ReactiveDocumentRepository` extends `ReactiveNeo4jRepository<Document, String>`. If the application has multiple transaction managers, specify the reactive bean via the `transactionManager` attribute of `@Transactional`.

When using a reactive transaction manager, the method must return `Mono`, `Flux`, or a suitable reactive publisher. A `void` method or one returning a synchronous object cannot use a reactive transaction manager this way; it requires an imperative transaction manager.

Choose `TransactionalOperator` when you need to clearly see which publisher segment belongs to a transaction, especially when composing multiple operations. Choose `@Transactional` when the transaction boundary matches a service method and you want declarative transaction management.

## 14. What not to do inside a transaction

A transaction should wrap operations that require atomicity in Neo4j. Avoid prolonging a transaction with non-database work:

- Do not call slow HTTP services while the transaction is holding Neo4j resources.
- Do not send emails or messages that cannot roll back with Neo4j before commit.
- Do not use nested `block()` or `subscribe()` calls to orchestrate pipelines.
- Do not hold a `Flux` transaction open while waiting for user interaction.
- Do not create nested transactions without understanding propagation.
- Do not perform non-idempotent side effects inside a publisher that might be retried or subscribed to multiple times.

If you need to emit events after data is committed, consider the outbox pattern or an appropriate synchronization mechanism. A Neo4j transaction only guarantees atomicity for Neo4j resources; it does not automatically roll back an HTTP request or a sent email.

## 15. Testing rollback with Reactor Test

When testing transactions, subscribe to the publisher and assert the data after the chain completes. Example using `StepVerifier`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void rollsBackWhenSecondOperationFails() {
    Mono<Void> work = orderRepository.save(order)
        .then(Mono.error(new IllegalStateException("Simulated failure")))
        .as(transactionalOperator::transactional)
        .then();

    StepVerifier.create(work)
        .expectErrorMessage("Simulated failure")
        .verify();

    StepVerifier.create(orderRepository.existsById(order.getOrderNumber()))
        .assertNext(exists -> assertThat(exists).isFalse())
        .verifyComplete();
}
```

This test needs to run against a real Neo4j test instance or compatible Testcontainers setup, because a mock repository cannot prove that the database rolled back. Test data should be isolated so it does not affect other tests.

## 16. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Transaction does not appear to start | Publisher has not been subscribed to | Return the publisher into the WebFlux pipeline or subscribe at the application boundary |
| One operation does not roll back with another | Manually created Driver/session or independent transaction | Use the same Driver and SDN reactive client/repository |
| `onErrorResume` used but data still commits | Error was swallowed before crossing the transaction operator | Place recovery outside or call `setRollbackOnly()` |
| Transaction rolls back when taking part of a Flux | Operators like `take(1)` send cancel upstream | Consume the full Flux or redesign the query as a Mono |
| Query executes twice | Publisher is subscribed to multiple times | Compose a single pipeline and manage subscription at the proper boundary |
| `@Transactional` has no effect | Method does not return a reactive type or call bypasses the proxy | Return `Mono`/`Flux` and invoke through the Spring bean proxy |
| Transaction is not configured | Missing `ReactiveNeo4jTransactionManager` | Declare the reactive manager bean |
| Transaction context is lost | Manually subscribing a new pipeline or blocking into an independent execution flow | Compose with Reactor operators within the same pipeline |
| Timeout loses updates | Cancel signal causes transaction rollback | Design timeouts around business needs and handle retry/fallback outside the transaction |

## 17. Checklist for using `TransactionalOperator`

1. Have a `ReactiveNeo4jTransactionManager` sharing the same Driver as SDN reactive clients/repositories.
2. Create `TransactionalOperator` from the right `ReactiveTransactionManager`.
3. Compose all operations requiring atomicity into a single `Mono` or `Flux`.
4. Wrap the entire chain with `transactional(...)` or `execute(...)`.
5. Do not call `subscribe()` or `block()` inside a service to run an independent branch.
6. Do not swallow errors inside a transaction if rollback is still wanted; use `setRollbackOnly()` when you must recover to a normal result.
7. Account for cancel signals from `take`, `next`, and `timeout`; consume the full Flux when committing is required.
8. Choose propagation and timeout based on the use case.
9. Move HTTP calls, emails, and external side effects after commit or use an outbox.
10. Integration test success, mid-step failure, and cancellation cases.

## Conclusion

`TransactionalOperator` provides programmatic transaction management suited for reactive pipelines. `transactional(Mono/Flux)` wraps a publisher chain; `execute(...)` provides a callback and `ReactiveTransaction` for rollback-only control. With SDN, the operator must use `ReactiveNeo4jTransactionManager`, and repository/client operations must share the same Reactor Context. A transaction only begins when the publisher is subscribed to, commits when the chain completes normally, and rolls back on error or cancellation. Compose all operations within a single pipeline, avoid manual subscribing or blocking, pay attention to `onErrorResume` and cancellation, and your transactions will accurately reflect business boundaries.

## References

- [Spring Framework 6.2 — Programmatic Transaction Management: `TransactionalOperator`](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/programmatic.html)
- [Spring Framework 6.2 — Declarative Transaction Management and Reactor Context](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/annotations.html)
- [Spring Data Neo4j 8.1.2 — `ReactiveNeo4jTransactionManager` API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)
- [Spring Data Neo4j 8.1 — `Neo4jClient` and transaction integration](https://docs.spring.io/spring-data/neo4j/reference/8.1/appendix/neo4j-client.html)
- [Spring Boot — Working with Neo4j and reactive transaction configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html)
