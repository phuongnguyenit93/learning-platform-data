# Composing Multiple Repository/Client Operations in a Single Chain

In a reactive Spring Data Neo4j (SDN) application, a use case often requires multiple graph operations: reading a related node, saving an entity, creating a relationship, or writing an audit record with Cypher. These operations need to be composed into a single Reactor chain so they participate together in one reactive transaction.

Reactive transactions are managed via the Reactor Context rather than relying on `ThreadLocal` like imperative transactions. Therefore, how you compose publishers directly affects atomicity: operations must be returned and chained within the same pipeline; calling subscribe or blocking manually can detach an operation from the managed transaction.

This lesson uses an order creation example: reading a Customer with a repository, saving an Order with a repository, recording an OrderEvent with ReactiveNeo4jClient, and returning the result only when all work is complete.

## 1. Components of a reactive transaction

In the reactive stack, SDN uses `ReactiveNeo4jTransactionManager` to coordinate transactions with the reactive Neo4j Driver. Reactive repositories and `ReactiveNeo4jClient` must use the same Driver and database configuration to participate in the same transaction.

| Component | Role |
| --- | --- |
| ReactiveNeo4jRepository | Executes CRUD and derived queries as Mono/Flux |
| ReactiveNeo4jClient | Executes custom Cypher as Mono/Flux |
| ReactiveNeo4jTransactionManager | Manages Neo4j reactive transactions |
| Reactor Context | Carries the transaction resource across the subscription |
| Mono<T> | Publisher of zero or one result |
| Flux<T> | Publisher of zero or more results |

When using Spring Boot with reactive SDN configuration, the transaction manager can be auto-configured. If configuring manually, you must ensure repositories and clients share the same reactive Driver as `ReactiveNeo4jTransactionManager`.

Do not use the imperative `Neo4jClient` inside a reactive transaction. The imperative client does not participate in the reactive transaction context. Use `ReactiveNeo4jClient` within reactive pipelines.

## 2. Modeling the use case

Suppose the system has `Customer`, `Order`, and `OrderEvent`. When creating an order, the application needs to:

1. Verify that the `Customer` exists.
2. Create and save an `Order` referencing the `Customer`.
3. Create an `OrderEvent` using custom Cypher.
4. Return `OrderResult` after both write operations complete.

`Order` can represent its relationship with `Customer` via a `@Relationship` property or through the application's appropriate domain model. The examples focus on coordinating repository/client operations; domain constructors and factory methods are abbreviated for readability.

Reactive repositories:

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface CustomerRepository
        extends ReactiveNeo4jRepository<Customer, String> {
}

public interface OrderRepository
        extends ReactiveNeo4jRepository<Order, String> {
}
~~~

Input and result data types:

~~~java
public record CreateOrderCommand(
    String orderId,
    String customerId,
    String eventId,
    long totalCents
) {}

public record OrderResult(
    String orderId,
    String eventId
) {}
~~~

The example assumes `Order.create(command, customer)` creates a new entity with an application-assigned ID and links the `Customer` according to the declared relationship model.

## 3. Composing a repository and ReactiveNeo4jClient with flatMap

Here is a service using `@Transactional`:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import reactor.core.publisher.Mono;

@Service
public class OrderService {

    private final CustomerRepository customerRepository;
    private final OrderRepository orderRepository;
    private final ReactiveNeo4jClient neo4jClient;

    public OrderService(
            CustomerRepository customerRepository,
            OrderRepository orderRepository,
            ReactiveNeo4jClient neo4jClient) {
        this.customerRepository = customerRepository;
        this.orderRepository = orderRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public Mono<OrderResult> createOrder(CreateOrderCommand command) {
        return customerRepository.findById(command.customerId())
            .switchIfEmpty(Mono.error(
                new CustomerNotFoundException(command.customerId())
            ))
            .flatMap(customer -> {
                Order order = Order.create(command, customer);

                return orderRepository.save(order)
                    .flatMap(savedOrder ->
                        neo4jClient.query("""
                                MATCH (order:Order {id: $orderId})
                                CREATE (event:OrderEvent {
                                    id: $eventId,
                                    type: "CREATED",
                                    createdAt: datetime()
                                })
                                CREATE (order)-[:HAS_EVENT]->(event)
                                RETURN event.id AS eventId
                                """)
                            .bind(savedOrder.getId()).to("orderId")
                            .bind(command.eventId()).to("eventId")
                            .fetchAs(String.class)
                            .mappedBy((typeSystem, record) ->
                                record.get("eventId").asString()
                            )
                            .one()
                            .switchIfEmpty(Mono.error(
                                new IllegalStateException("Failed to create OrderEvent")
                            ))
                            .map(eventId -> new OrderResult(
                                savedOrder.getId(),
                                eventId
                            ))
                    );
            });
    }
}
~~~

The pipeline executes in sequence:

- `findById` emits the `Customer` or a `CustomerNotFoundException` error.
- `flatMap` receives the `Customer` and creates the `Order`.
- `save` emits the saved `Order`.
- The next `flatMap` runs Cypher to create the event.
- `one()` emits the event ID, and `map` constructs the `OrderResult`.

Because all publishers are returned from the same transactional method, Spring can attach both repository and client operations to the same reactive transaction. If creating the event emits an error, the error propagates back through the pipeline and the transaction can roll back saving the `Order` as well.

An important condition is that `CustomerRepository`, `OrderRepository`, and `ReactiveNeo4jClient` must use the same reactive transaction infrastructure. If one component uses a different Driver or the imperative client, it cannot be assumed to participate in this transaction.

## 4. Choosing operators based on dependencies between operations

Reactor provides multiple operators to compose publishers. Choose based on data dependencies and business ordering.

| Operator | Usage | Example in a data flow |
| --- | --- | --- |
| flatMap | Run the next publisher based on the emitted value | Find Customer, then save Order |
| then | Wait for the previous publisher to complete, discard its result, and run the next publisher | Save Order, then write audit |
| thenReturn | Wait for the publisher to complete and emit an existing value | Run write Cypher, then return Order |
| concatMap | Process each Flux item sequentially in order | Process a list of write commands one by one |
| map | Synchronously transform an emitted value | Transform event ID into OrderResult |
| onErrorResume | Convert an error into another publisher | Convert a technical error into a fallback result when appropriate |

Example using `thenReturn` when a client query only needs to write:

~~~java
return orderRepository.save(order)
    .flatMap(saved ->
        neo4jClient.query("""
                MATCH (order:Order {id: $orderId})
                SET order.status = "CONFIRMED"
                """)
            .bind(saved.getId()).to("orderId")
            .run()
            .thenReturn(saved)
    );
~~~

`run()` returns a publisher that completes when the write query finishes. `thenReturn(saved)` discards the `ResultSummary` and emits the saved entity.

When a subsequent operation needs data from the previous operation, use `flatMap`. When you only need to wait for the previous operation to finish before moving to another publisher, use `then` or `thenReturn`. `map` is strictly for synchronous transformations; do not use `map` to return a nested publisher.

## 5. Composing independent and sequential operations

Not all operations can run concurrently. If operation B needs an ID or result from operation A, you must use `flatMap` or `then` to guarantee ordering.

~~~java
return customerRepository.findById(customerId)
    .switchIfEmpty(Mono.error(new CustomerNotFoundException(customerId)))
    .flatMap(customer ->
        orderRepository.save(Order.create(command, customer))
    )
    .flatMap(savedOrder ->
        writeAudit(savedOrder).thenReturn(savedOrder)
    );
~~~

For a `Flux` containing multiple items that must be written in order, `concatMap` is usually easier to control:

~~~java
import reactor.core.publisher.Flux;

return Flux.fromIterable(commands)
    .concatMap(command ->
        orderRepository.save(Order.from(command))
    )
    .collectList();
~~~

`flatMap` can allow multiple inner publishers to execute concurrently. Do not use it merely to speed up write commands that depend on each other or operate on the same graph state. Parallelizing them can alter ordering, increase lock contention, or make failures harder to predict.

You should also avoid using `Mono.when` or `Mono.zip` to run queries concurrently inside the same reactive transaction simply because the publishers have no direct data dependency. Check the capabilities of the driver and active transaction/session; within a graph transaction, sequential composition is typically clearer and easier to reason about.

## 6. Using TransactionalOperator instead of annotations

In addition to `@Transactional`, you can use `TransactionalOperator` to wrap a specific publisher. This is useful when the transaction boundary needs to be visible directly in the pipeline or when you cannot rely on annotation proxies.

Create an operator from the reactive transaction manager:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;

@Configuration
public class ReactiveTransactionConfiguration {

    @Bean
    TransactionalOperator transactionalOperator(
            ReactiveNeo4jTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
~~~

Use the operator in a service. Inject `TransactionalOperator` into the service via its constructor as a dependency; the example method below focuses on how to wrap the publisher:

~~~java
public Mono<OrderResult> createOrder(CreateOrderCommand command) {
    Mono<OrderResult> work = customerRepository.findById(command.customerId())
        .switchIfEmpty(Mono.error(
            new CustomerNotFoundException(command.customerId())
        ))
        .flatMap(customer ->
            orderRepository.save(Order.create(command, customer))
        )
        .flatMap(saved ->
            writeAudit(saved, command)
                .thenReturn(new OrderResult(saved.getId(), command.eventId()))
        );

    return work.as(transactionalOperator::transactional);
}
~~~

`TransactionalOperator` creates a transaction boundary around the entire `work` publisher. Choose either `@Transactional` or `TransactionalOperator` for a given boundary; avoid wrapping twice with both unless you intentionally need specific propagation behavior.

With `@Transactional`, the method must return a reactive type such as `Mono` or `Flux` for Spring to select reactive transaction management. If the method returns `void` or a synchronous type, the annotation may use an imperative transaction manager instead of the reactive manager.

## 7. A transaction opens when the publisher is subscribed to

Reactive publishers are lazy. When a service method is called, most of the pipeline is only being described; the query work executes when the publisher is subscribed to.

With `@Transactional` on a method returning `Mono` or `Flux`, the reactive transaction begins when the subscription passes through the interceptor. The transaction resource is stored in the Reactor Context and propagated along the subscription by standard Reactor operators.

The call must pass through the Spring proxy for the interceptor to apply the transaction. If a method in the same class calls another `@Transactional` method via `this`, the internal call bypasses the proxy under default proxy mode. Place the transaction boundary on a method invoked from another bean, or use `TransactionalOperator` directly.

If the application has both an imperative and a reactive transaction manager, verify that Spring selects `ReactiveNeo4jTransactionManager` for reactive methods. You can explicitly specify the transaction manager bean using the `transactionManager` attribute of `@Transactional` when the application configures multiple managers.

This leads to several consequences:

- Return the publisher to WebFlux or the calling layer so that layer subscribes.
- Do not call `subscribe()` inside the service to manually trigger queries.
- Do not call `block()` to wait for a result in a reactive flow.
- Do not create an independent subscription for an operation that needs to participate in the current transaction.
- If the same cold publisher is subscribed to twice, the business logic may run twice; keep idempotency in mind.

Wrong example:

~~~java
@Transactional
public Mono<Order> create(Order order) {
    orderRepository.save(order).subscribe();
    return Mono.just(order);
}
~~~

`subscribe()` creates an independent execution flow. The transactional method may complete before the `save` operation finishes; the `save` operation is no longer guaranteed to participate in the intended transaction.

Right approach:

~~~java
@Transactional
public Mono<Order> create(Order order) {
    return orderRepository.save(order);
}
~~~

The publisher is returned, so Spring can manage the transaction lifecycle according to subscribe, complete, or error signals.

## 8. Reactor Context and transaction boundaries

Imperative transactions are usually bound to the current thread. Reactive transactions are bound to the subscription's Reactor Context. Consequently, switching threads with `publishOn` or `subscribeOn` does not by itself lose the transaction context when using standard Reactor operators.

However, creating a new subscription with `subscribe()`, calling an imperative API, or running work in an execution mechanism that does not carry the Reactor Context can detach the operation from the current transaction.

For example, if a helper subscribes on its own:

~~~java
public void writeAuditInBackground(String orderId) {
    reactiveNeo4jClient.query("""
            MATCH (order:Order {id: $id})
            CREATE (order)-[:HAS_EVENT]->(:OrderEvent {type: "CREATED"})
            """)
        .bind(orderId).to("id")
        .run()
        .subscribe();
}
~~~

This helper does not return a publisher to the caller. The caller cannot compose the audit work into the pipeline and transaction boundary. Change the signature to:

~~~java
import org.neo4j.driver.summary.ResultSummary;
import reactor.core.publisher.Mono;

public Mono<ResultSummary> writeAudit(String orderId) {
    return reactiveNeo4jClient.query("""
            MATCH (order:Order {id: $id})
            CREATE (order)-[:HAS_EVENT]->(:OrderEvent {type: "CREATED"})
            """)
        .bind(orderId).to("id")
        .run();
}
~~~

Then the caller can chain the publisher with `flatMap`, `then`, or `thenReturn` and keep the work inside the same transaction.

## 9. Errors and rollback in a reactive pipeline

In a reactive transaction, a terminal error exiting the transactional publisher causes Spring to roll back the transaction according to rollback rules. If the pipeline completes normally, the transaction can commit.

Where you handle errors is crucial. If `onErrorResume` converts an error into a normal result inside the transaction-wrapped publisher, the transaction may commit. If you want rollback to occur first and then convert the error into a response, place the fallback handling outside the transaction boundary.

Example with `TransactionalOperator`:

~~~java
Mono<OrderResult> transactionalWork = createOrderWork(command)
    .as(transactionalOperator::transactional);

return transactionalWork
    .onErrorResume(InsufficientStockException.class, error ->
        Mono.just(OrderResult.rejected(error.getMessage()))
    );
~~~

Here `transactionalWork` sees the error and finishes the transaction according to rollback rules. Afterward, the outer `onErrorResume` transforms the error into a response.

If you place `onErrorResume` before `as(transactionalOperator::transactional)`, the operator may only see a normally completing publisher and commit changes made before the error. Only do this if the business logic truly wants to keep those changes.

For checked exceptions wrapped as error signals, check the actual exception type and rollback rules. Reactive transactions still follow Spring's rollback policy; do not assume every error signal shares the same policy if `noRollbackFor` is configured.

## 10. Limits of a reactive transaction

A reactive transaction only covers database operations participating in the same transaction manager and reactive resource. It does not automatically cover:

- Sending emails or calling external HTTP services.
- Writing files or updating systems that do not participate in the transaction.
- Queries executed via an independent Driver/client that does not share the transaction context.
- Work launched by a detached subscription.
- A publisher that was constructed but never chained into the final publisher.

If the business flow needs to publish notifications after the transaction commits, you can write an outbox node within the same transaction and process notifications with a separate worker. This avoids sending messages when the transaction ultimately rolls back.

Do not use a reactive transaction to hold a transaction open while waiting on a slow HTTP service unnecessarily. Keeping transactions short reduces lock hold times and graph contention.

## 11. Testing a multi-operation chain

Tests should verify both the business result and the graph state after commit/rollback. With Reactor, `StepVerifier` helps subscribe to the publisher and inspect signals.

~~~java
StepVerifier.create(orderService.createOrder(command))
    .assertNext(result -> {
        assertThat(result.orderId()).isEqualTo(command.orderId());
        assertThat(result.eventId()).isEqualTo(command.eventId());
    })
    .verifyComplete();
~~~

Several scenarios worth testing:

1. Customer exists: both `Order` and `OrderEvent` are persisted.
2. Customer does not exist: publisher emits an error and no `Order` is created.
3. Saving `Order` succeeds but writing the event fails: both changes roll back if in the same transaction.
4. Error is converted to a fallback outside the transaction: the database has rolled back before the fallback response is emitted.
5. Same command is subscribed to multiple times: verify idempotency to avoid creating duplicate Orders or events.
6. Repository and `ReactiveNeo4jClient` share the same reactive transaction manager and Driver.
7. Publisher is not manually subscribed to inside the service.

Unit tests with mocks are useful for checking operator ordering, while integration tests with Neo4j are necessary to verify that the transaction actually rolls back graph data. When testing transactions, invoke the service bean from the Spring context so annotations or `TransactionalOperator` take effect.

## 12. Common pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Repository write succeeds but client query does not roll back together | Client uses a different Driver or transaction infrastructure | Use `ReactiveNeo4jClient` with the same reactive Driver and transaction manager |
| Service returns before the write query completes | Publisher was ignored or not chained | Return the publisher from `flatMap`/`then` |
| Transaction does not cover the save operation | Manual `subscribe()` call or imperative API call | Keep all operations in the same reactive pipeline |
| `@Transactional` method does not open a reactive transaction | Method returns a synchronous type or picks the wrong transaction manager | Return `Mono`/`Flux` and configure `ReactiveNeo4jTransactionManager` |
| Data still commits after an error | `onErrorResume` turned error into complete before the transaction boundary | Place fallback outside the transactional publisher if rollback is required |
| Write operations run out of order | Using `flatMap` for dependent or concurrent operations | Use `flatMap` by dependency, `then`, or `concatMap` |
| A business operation runs multiple times | Publisher is subscribed to multiple times | Design for idempotency and control subscriptions |

## 13. Process for designing a reactive transaction

1. Identify all graph operations that must be atomic.
2. Choose reactive repositories for CRUD and `ReactiveNeo4jClient` for custom Cypher.
3. Confirm components share the same reactive Driver and transaction manager.
4. Use `flatMap` when the next operation depends on the previous result.
5. Use `then`/`thenReturn` when you only need to wait for completion.
6. Use `concatMap` for sequential processing over a `Flux`.
7. Choose `@Transactional` or `TransactionalOperator` for the transaction boundary.
8. Return the final publisher; do not subscribe or block inside the service.
9. Place fallback handling in a position consistent with the rollback policy.
10. Test commit, rollback, and multiple-subscription cases.

## 14. Self-check exercises

1. Why do reactive transactions use Reactor Context instead of ThreadLocal?
2. What is required for a reactive repository and `ReactiveNeo4jClient` to participate in the same transaction?
3. When should you use `flatMap`, `then`, and `thenReturn`?
4. Why can calling `subscribe()` inside a service cause an operation to escape the transaction?
5. What return types does reactive `@Transactional` require for Spring to use the reactive transaction manager?
6. What difference can placing `onErrorResume` before versus after the transaction boundary make?
7. When processing multiple items that must be written sequentially, why is `concatMap` often easier to control than `flatMap`?
8. Why can subscribing to a `Mono` or `Flux` twice execute the business logic twice?
9. Which side effects are not rolled back with a Neo4j transaction?

Upon completing this lesson, you should be able to compose multiple repository and client operations in a single Reactor chain, select the right operators for the business order, and ensure all operations requiring atomicity participate in the same reactive transaction. This forms the foundation for building reactive Spring Data Neo4j services with consistent rollback behavior and no unintended subscriptions.

## References

- [Spring Data Neo4j – Transactions](https://docs.spring.io/spring-data/neo4j/reference/transactions.html)
- [Spring Framework – Reactive Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Project Reactor – Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)
- [Spring Data Neo4j – Reactive Repositories](https://docs.spring.io/spring-data/neo4j/reference/repositories/core-concepts.html)
