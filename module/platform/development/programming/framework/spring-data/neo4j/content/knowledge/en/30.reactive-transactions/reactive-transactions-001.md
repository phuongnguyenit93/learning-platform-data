# ReactiveNeo4jTransactionManager and Reactor Context Scope

In a reactive Spring Data Neo4j application, a business operation can consist of multiple read and write operations composed into a `Mono` or `Flux`. When these operations must all succeed or all roll back together, they need to be placed in a reactive transaction. `ReactiveNeo4jTransactionManager` connects Spring's transaction infrastructure with the Neo4j Driver; Spring stores the transaction state in the Reactor `Context` so that database operations within the same reactive pipeline can participate in the same transaction.

Unlike imperative transactions bound to a thread, reactive transactions are bound to a subscription and the Reactor Context. Therefore, how publishers are composed determines the transaction scope. Calling `subscribe` manually, blocking, or creating an independent reactive stream can cause an operation to leave the context carrying the transaction.

## 1. How do reactive transactions differ from imperative transactions?

In the imperative model, `PlatformTransactionManager` typically binds resources and transaction state to a thread via `ThreadLocal`. Repository calls running on the same thread can participate in the active transaction.

In the reactive model, a pipeline can resume across different threads due to Reactor's schedulers and execution model. Relying on `ThreadLocal` would not guarantee that operations continue to see the same transaction. Spring uses the Reactor `Context` to bind transaction state and resources to the subscription.

| Characteristic | Imperative | Reactive |
|---|---|---|
| Transaction manager | `PlatformTransactionManager` | `ReactiveTransactionManager` |
| Transaction context | Typically bound to a thread | Bound to the subscription's Reactor Context |
| Return types suited for `@Transactional` | Regular values, `void` | `Mono`, `Flux`, or `Publisher` |
| Data access | Imperative repositories/clients | Reactive repositories, `ReactiveNeo4jClient` |
| Execution | Usually occurs immediately on invocation | Lazy, typically starts on subscribe |

`ReactiveNeo4jTransactionManager` implements `ReactiveTransactionManager` for Neo4j. It manages starting, committing, rolling back, and releasing reactive transactions using the Neo4j Driver.

## 2. Reactor Context holds the transaction state

A reactive transaction is attached to the subscription's Reactor Context. Participating publishers must be composed within the same pipeline to continue seeing that context.

```mermaid
flowchart TD
    A[HTTP request] --> B[Subscribe reactive pipeline]
    B --> C[ReactiveNeo4jTransactionManager starts transaction]
    C --> D[Reactor Context carries transaction]
    D --> E[Reactive repository: save order]
    E --> F[Reactive client: update inventory]
    F --> G{Pipeline ends?}
    G -->|Complete| H[Commit]
    G -->|Error or cancel| I[Rollback]
```

Reactor Context is data attached to a subscription, not a global variable and not `ThreadLocal`. When a pipeline switches schedulers via `publishOn` or `subscribeOn`, Reactor preserves the context through its own propagation mechanism. Problems arise when code creates a new subscription, exits the pipeline, or calls an imperative API that does not participate in the Reactor Context.

For example, `flatMap`, `then`, `zip`, and standard Reactor operators compose publishers into the same pipeline. A call to `subscribe()` inside a callback creates a separate subscription, which does not automatically inherit the managed transaction in the way the application expects.

Context is scoped per subscriber. If the same publisher is subscribed to twice, each subscription can create a separate transaction. Context also does not automatically turn into `ThreadLocal` for MDC or logging libraries; if you need to propagate context data to logging, use an appropriate context-propagation integration. Do not manually write or modify internal keys that Spring uses to store transactions.

## 3. Configuring ReactiveNeo4jTransactionManager

`ReactiveNeo4jTransactionManager` accepts a Neo4j `Driver`. You can use the constructor that takes only the Driver for the default database, or the constructor that also takes a `ReactiveDatabaseSelectionProvider` to select the database according to your application's configuration.

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement
public class ReactiveNeo4jTransactionConfiguration {

    @Bean
    ReactiveNeo4jTransactionManager reactiveTransactionManager(
            Driver driver,
            ReactiveDatabaseSelectionProvider databaseSelectionProvider) {
        return new ReactiveNeo4jTransactionManager(
                driver,
                databaseSelectionProvider);
    }
}
```

The `Driver` and `ReactiveDatabaseSelectionProvider` beans are injected from the application's Neo4j configuration. If you only use the default database, you can use the constructor `new ReactiveNeo4jTransactionManager(driver)`.

The transaction manager, `ReactiveNeo4jClient`, and reactive templates/repositories must use the same `Driver` instance and matching database selection. If you manually create a separate Driver for the client or transaction manager, Spring may not recognize them as the same transactional resource for operations to participate together.

Example of a reactive repository with an inventory reservation method that returns the updated node or `Mono.empty()` if stock is insufficient:

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;
import reactor.core.publisher.Mono;

public interface ReactiveInventoryRepository
        extends ReactiveNeo4jRepository<InventoryItem, String> {

    @Query("""
        MATCH (i:InventoryItem {sku: $sku})
        WHERE i.available >= $quantity
        SET i.available = i.available - $quantity
        RETURN i
        """)
    Mono<InventoryItem> reserve(
            @Param("sku") String sku,
            @Param("quantity") long quantity);
}
```

Because `reserve` returns an entity when the update succeeds and returns no record when stock is insufficient, `switchIfEmpty` in the service can emit an error to roll back the previously saved order.

### Notes when using Spring Boot

When Project Reactor is on the classpath, Spring Boot can auto-configure reactive repositories and `ReactiveNeo4jTemplate`. However, according to current Spring Boot guidance, a reactive `ReactiveTransactionManager` is not auto-configured; the application needs to declare a `ReactiveNeo4jTransactionManager` bean as shown above to enable reactive transactions.

If you are not using Spring Boot, SDN provides `AbstractReactiveNeo4jConfig` along with `@EnableReactiveNeo4jRepositories` to configure the reactive infrastructure. In plain Spring configuration, enable transaction annotations with `@EnableTransactionManagement`.

If the application has both an imperative `Neo4jTransactionManager` and a `ReactiveNeo4jTransactionManager`, give the beans explicit names and specify the manager in `@Transactional` to avoid choosing the wrong one. Reactive and imperative transaction managers serve two different execution models.

## 4. Using @Transactional on a reactive service

Place the transaction boundary at the service layer so that repository operations belong to the same use case. A method annotated with `@Transactional` needs to return a reactive type such as `Mono` or `Flux` so that Spring uses reactive transaction management.

Example of a use case that creates an order, reserves inventory, and saves a business event:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class ReactiveOrderService {

    private final ReactiveOrderRepository orders;
    private final ReactiveInventoryRepository inventory;
    private final ReactiveOutboxRepository outbox;

    public ReactiveOrderService(
            ReactiveOrderRepository orders,
            ReactiveInventoryRepository inventory,
            ReactiveOutboxRepository outbox) {
        this.orders = orders;
        this.inventory = inventory;
        this.outbox = outbox;
    }

    @Transactional(transactionManager = "reactiveTransactionManager")
    public Mono<PurchaseOrder> createOrder(
            PurchaseOrder order,
            String sku,
            long quantity) {

        return orders.save(order)
                .flatMap(saved -> inventory.reserve(sku, quantity)
                        .switchIfEmpty(Mono.error(
                                new IllegalStateException("Insufficient stock")))
                        .thenReturn(saved))
                .flatMap(saved -> outbox.save(OrderCreated.from(saved))
                        .thenReturn(saved));
    }
}
```

The repositories in the example are reactive repositories, and the `save`/`reserve` methods return `Mono`. If stock is insufficient, the pipeline emits an error. The transaction manager receives the error signal and rolls back the order creation along with any other Neo4j changes in the transaction.

`ReactiveOutboxRepository` in the example saves the outbox event to the same Neo4j database. If you need to send messages to an external broker, write the outbox record inside the transaction and let a separate publisher send it after commit; a Neo4j transaction does not automatically span an external broker.

`@Transactional` does not cause operations to run immediately when the method is called. Spring wraps the publisher; the transaction starts when the publisher is subscribed to and commits when the pipeline completes successfully. If the pipeline terminates with an error, the transaction is rolled back according to the rollback rules.

### Avoiding self-invocation

Transaction annotations work through Spring proxies. If one method in the same class directly calls another method annotated with `@Transactional`, that internal call bypasses the proxy and therefore does not create a new transaction boundary as expected. Place transaction boundaries on public methods invoked from another bean, or use `TransactionalOperator` when explicit control inside a pipeline is needed.

## 5. Transaction scope stays within the same reactive pipeline

The following operations can participate in the same transaction when composed in the publisher returned by the transactional method:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Void> updateGraph(String customerId, String status) {
    return customers.updateStatus(customerId, status)
            .then(orders.updateCustomerOrders(customerId, status))
            .then(auditEvents.recordStatusChange(customerId, status));
}
```

The operations are chained with `then`, so the next step only runs after the previous step completes. They still reside within the pipeline managed by Spring's transaction interceptor.

Reactive transactions do not depend on all operations running on the same thread. Switching schedulers does not by itself lose the Reactor Context:

```java
import reactor.core.scheduler.Schedulers;

@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Void> updateGraph(String customerId, String status) {
    return customers.updateStatus(customerId, status)
            .publishOn(Schedulers.parallel())
            .then(orders.updateCustomerOrders(customerId, status));
}
```

The example above is still a single Reactor pipeline. Even so, you should not offload blocking work to a scheduler just to force it into a reactive transaction; blocking data access remains blocking and will not automatically participate in a reactive transaction.

## 6. Creating transactions with TransactionalOperator

When you need to define a transaction scope directly inside a method without using annotations, create a `TransactionalOperator` from the reactive transaction manager:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

@Service
public class ReactiveGraphWriter {

    private final ReactiveCustomerRepository customers;
    private final ReactiveOrderRepository orders;
    private final TransactionalOperator transactionalOperator;

    public ReactiveGraphWriter(
            ReactiveCustomerRepository customers,
            ReactiveOrderRepository orders,
            ReactiveTransactionManager transactionManager) {
        this.customers = customers;
        this.orders = orders;
        this.transactionalOperator = TransactionalOperator.create(transactionManager);
    }

    public Mono<Void> createCustomerAndOrder(Customer customer, PurchaseOrder order) {
        Mono<Void> writes = customers.save(customer)
                .then(orders.save(order))
                .then();

        return writes.as(transactionalOperator::transactional);
    }

    public Mono<Void> saveThenFail(Customer customer) {
        return transactionalOperator.execute(status ->
                customers.save(customer)
                        .then(Mono.error(new IllegalStateException("Force rollback")))
        ).then();
    }
}
```

`TransactionalOperator` has two usage styles:

- **Operator style:** wrap a `Mono` or `Flux` with `.as(transactionalOperator::transactional)`.
- **Callback style:** use `transactionalOperator.execute(...)` to receive a `ReactiveTransaction` and control the transaction state when needed.

Operator style is convenient when the entire pipeline has already been constructed. The transaction only wraps the wrapped publisher and the upstream publishers belonging to that pipeline.

### Callback style and rollback-only

If business logic catches an error and turns it into a normal result, the transaction may not see an error signal to roll back automatically. When you need to swallow an error while still rolling back, mark the transaction as rollback-only:

```java
public Mono<Void> createWithRollbackOnBusinessError(Customer customer) {
    return transactionalOperator.execute(status ->
            customers.save(customer)
                    .then(validateBusinessRule(customer))
                    .onErrorResume(BusinessRuleException.class, error -> {
                        status.setRollbackOnly();
                        return Mono.empty();
                    })
    ).then();
}
```

If you do not need to convert the error into a normal result, the simpler approach is to let the error propagate through the pipeline. The transaction manager will receive the error signal and roll back according to the configured rules.

## 7. Commit, rollback, and termination signals

A reactive transaction's lifecycle is tied to the publisher's signals:

| Pipeline outcome | Transaction behavior |
|---|---|
| Completes successfully (`onComplete`) | Commit |
| Emits an error (`onError`) | Rollback according to rollback rules |
| Subscription cancelled (`cancel`) | Rollback |
| Marked rollback-only | Rollback even if the callback completes normally |

A `Mono.empty()` is a normal completion; by itself it does not mean rollback. A `Mono.error(...)` reaching the transaction boundary is an error signal. If code uses `onErrorResume` to replace an error with another value, you must explicitly decide whether to proceed with commit or call `setRollbackOnly()`.

### Cancellation can cause rollback

In Reactive Streams, downstream can cancel a subscription. Operators such as `next()`, `take(1)`, or `timeout(...)` can trigger cancellation. Spring treats cancellation of a transactional publisher as a rollback signal because the transaction cannot tell whether the subscriber cancelled due to an error or because it no longer needs the results.

In particular, if a `Flux` performing writes is wrapped in a transaction and downstream only consumes part of it with `take(...)`, the transaction may be cancelled and rolled back. For write use cases, it is usually better to produce an explicit completion publisher like `Mono<Void>` or consume all results before ending the transaction.

## 8. Reactor Context and anti-patterns

### Do not call subscribe() manually inside a service

Wrong:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Void> createOrder(PurchaseOrder order) {
    orders.save(order).subscribe();
    return Mono.empty();
}
```

`subscribe()` creates an independent subscription. Spring may see the returned publisher complete and commit the transaction, while the `save` call runs on a separate subscription outside the original transaction context.

Right:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Void> createOrder(PurchaseOrder order) {
    return orders.save(order).then();
}
```

Return the publisher to the caller. The web framework, message listener, or outer orchestration layer will subscribe at the appropriate point.

### Do not use block() inside a reactive transaction

Wrong:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Void> updateCustomer(Customer customer) {
    Customer saved = customers.save(customer).block();
    return orders.updateCustomerName(saved.id(), saved.name()).then();
}
```

`block()` breaks the non-blocking flow and can create an execution path that is no longer inside the reactive transaction context as intended. Chain publishers using `flatMap`, `map`, or `then`.

Right:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Void> updateCustomer(Customer customer) {
    return customers.save(customer)
            .flatMap(saved -> orders.updateCustomerName(saved.id(), saved.name()))
            .then();
}
```

### Do not mix imperative repositories into a reactive transaction

Imperative repositories use `PlatformTransactionManager` and thread-bound transactions. Reactive transactions use Reactor Context. Calling an imperative repository inside a reactive pipeline does not make that operation automatically participate in the reactive Neo4j transaction. Use reactive repositories or `ReactiveNeo4jClient` consistently throughout the use case.

If the application must access a blocking system, design a separate boundary and consider an outbox, saga, or an appropriate coordination mechanism. A reactive Neo4j transaction does not automatically create a distributed transaction across HTTP services, JDBC, or message brokers.

## 9. Choosing the right transaction manager when both models coexist

An application may contain both:

- `Neo4jTransactionManager` for imperative repositories/clients.
- `ReactiveNeo4jTransactionManager` for reactive repositories/clients.

When multiple managers are present, specify the manager name explicitly:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Void> reactiveUseCase() {
    // Reactive repository operations
    return Mono.empty();
}
```

Imperative methods use the corresponding imperative manager and return synchronous types. Do not use reactive `@Transactional` on methods returning `void` or regular objects; Spring determines the transaction model based on the return type and the transaction manager.

If a reactive method needs specific propagation or timeout settings, you can configure `@Transactional` attributes such as `propagation`, `timeout`, or `readOnly`. Settings must align with the transaction manager and Neo4j capabilities; `readOnly = true` is not a guarantee that the database will automatically optimize every query.

## 10. Testing reactive transactions

Tests need to verify both scenarios: when the pipeline completes, data is committed; when the pipeline fails, changes within the transaction are rolled back. Use `StepVerifier` to subscribe and verify reactive signals.

The `ReactiveGraphWriter` service in section 6 already has the `saveThenFail()` method to save an entity and then raise an error inside the same `TransactionalOperator`. The test below calls that exact method and verifies that the data does not exist after rollback.

Testing rollback:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveTransactionIntegrationTest {

    @Autowired
    ReactiveCustomerRepository customers;

    @Autowired
    ReactiveGraphWriter writer;

    @Test
    void rollsBackWhenPipelineFails() {
        Customer customer = new Customer("C-901", "Lan");

        StepVerifier.create(writer.saveThenFail(customer))
                .expectError(IllegalStateException.class)
                .verify();

        StepVerifier.create(customers.existsById("C-901"))
                .expectNext(false)
                .verifyComplete();
    }
}
```

The example illustrates the test structure; adjust constructors, repositories, and service methods to your actual domain. Integration tests must run against a real Neo4j instance or Testcontainers configured compatibly with SDN.

When testing transactions, avoid calling subscribe manually inside the code under test. `StepVerifier.verify()` is the subscription point for the test and observes the exact publisher wrapped by the transaction manager.

For the commit branch, invoke a use case that completes normally and verify that the data exists:

```java
@Test
void commitsWhenPipelineCompletes() {
    Customer customer = new Customer("C-902", "Minh");
    PurchaseOrder order = new PurchaseOrder("O-902", customer.id());

    StepVerifier.create(writer.createCustomerAndOrder(customer, order))
            .verifyComplete();

    StepVerifier.create(customers.existsById("C-902"))
            .expectNext(true)
            .verifyComplete();
}
```

## 11. Common pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Missing `ReactiveNeo4jTransactionManager` bean | Reactive `@Transactional` has no suitable manager | Declare the bean from Driver and database selection provider |
| Using imperative transaction manager for reactive method | Transaction is not bound to Reactor Context | Specify `ReactiveNeo4jTransactionManager` |
| Transactional method returns regular type or `void` | Spring does not recognize it as a reactive transaction | Return `Mono`, `Flux`, or `Publisher` |
| Calling `.subscribe()` inside a service | Creates a separate subscription that may run outside the transaction | Return the publisher and compose with `flatMap`/`then` |
| Calling `.block()` mid-pipeline | Blocks threads and breaks the reactive model | Use Reactor operators |
| Catching errors and using `onErrorResume` to return success | Transaction may commit because no error signal remains | Let the error propagate or call `setRollbackOnly()` |
| Using `take(1)` on a transactional Flux | Cancellation can cause transaction rollback | Consume the full result or design a completing `Mono` |
| Mixing reactive and imperative repositories | Operations do not share the same transaction context | Use a consistent data access model within the use case |
| Assuming `publishOn` loses transaction context | Misunderstanding the role of Reactor Context | Use Reactor operators within the same pipeline; avoid new subscriptions |
| Calling a transactional method via self-invocation | Spring proxy does not apply transaction advice | Invoke through the bean proxy or use `TransactionalOperator` |

## 12. Process for designing a reactive transaction

When implementing a use case with multiple Neo4j operations, follow this sequence:

1. Identify the operations that must commit or roll back together.
2. Use reactive repositories or `ReactiveNeo4jClient` for all operations within that scope.
3. Declare `ReactiveNeo4jTransactionManager` and appropriate database selection.
4. Place the boundary at the service layer using `@Transactional` or `TransactionalOperator`.
5. Compose all operations using Reactor operators and return the publisher.
6. Explicitly decide which errors must roll back; do not unintentionally swallow error signals.
7. Check cancellation, timeouts, and operators that may stop consuming the publisher early.
8. Write integration tests for commit, rollback, and mid-step failure cases.

## 13. Hands-on exercise

Build a use case that creates an order and deducts inventory using reactive repositories:

1. Declare a `ReactiveNeo4jTransactionManager` bean from `Driver` and `ReactiveDatabaseSelectionProvider`.
2. Create `ReactiveOrderRepository` and `ReactiveInventoryRepository`.
3. Write a `createOrder()` service method returning `Mono<PurchaseOrder>` and annotate it with `@Transactional` targeting the reactive transaction manager.
4. Compose saving the order and deducting inventory using `flatMap`/`then`.
5. When inventory is insufficient, emit `Mono.error(...)` and verify that the order is rolled back.
6. Write an equivalent version using `TransactionalOperator`.
7. Try adding `onErrorResume` to turn the error into a result; observe the commit, and then add `setRollbackOnly()` to verify rollback.
8. Try placing `.subscribe()` inside the service in a test environment to see why the operation detaches from the transaction pipeline.
9. Write tests with `StepVerifier` for commit, rollback, and cancellation.

After the exercise, make sure you can explain why transaction state lives in the Reactor Context, how `ReactiveNeo4jTransactionManager` manages transactions, and why all operations must participate in a single reactive pipeline.

## Conclusion

`ReactiveNeo4jTransactionManager` provides reactive transaction management for Spring Data Neo4j. Spring attaches transaction state to the subscription's Reactor Context, allowing reactive operations in the same pipeline to share a transaction even as the pipeline switches threads. Use `@Transactional` on methods returning `Mono`/`Flux` or use `TransactionalOperator` to define the scope. Return publishers rather than subscribing manually or blocking, handle errors and cancellation explicitly, and use reactive repositories/clients consistently to ensure operations truly participate in the same transaction.

## References

- [Spring Data Neo4j – ReactiveNeo4jTransactionManager API](https://docs.spring.io/spring-data/data-neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)
- [Spring Boot – Working with Neo4j](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.neo4j)
- [Spring Framework – Understanding reactive transaction implementation](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-decl-explained.html)
- [Spring Framework – Programmatic transaction management and TransactionalOperator](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Spring Data Neo4j – FAQ and reactive configuration](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
