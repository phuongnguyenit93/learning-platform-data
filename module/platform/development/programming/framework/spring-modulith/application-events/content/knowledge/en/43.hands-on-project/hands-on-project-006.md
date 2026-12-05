# Adding Transaction Boundaries

An application event is often published while a module is modifying business data. Without clear transaction boundaries, a listener can react to uncommitted data, or an external side effect can still happen even if the source transaction rolls back. In this hands-on project, we add a transaction boundary around order creation and publish the event in the same transaction; the listener starts only after commit and executes in its own transaction.

The scope belongs to the `SPRING_MODULITH_APPLICATION_EVENTS` module: organizing communication between Spring Modulith modules using application events to reduce coupling and protect business boundaries. The exercise combines producer, listener, post-commit processing, the Event Publication Registry, and commit/rollback testing. The goal is a flow with consistent boundaries: the business change and publication recording belong to the source transaction, while the listener's side effect runs in a separate transaction after the source data has committed.

## Expected Outcomes

After completing this exercise, you will have:

- An application service that opens a transaction for a business operation.
- An immutable application event published within that transaction.
- A listener using `@ApplicationModuleListener` to execute after commit.
- A separate transaction for the listener's data writes.
- Tests proving that commit triggers the listener and rollback does not.
- A way to observe incomplete publications and recover listeners when errors occur.

## 1. The Problem Before Adding Transaction Boundaries

Suppose the `orders` module creates an order and publishes `OrderPlaced`. The `inventory` module listens to the event to reserve stock. The business flow must guarantee that inventory only processes an order that was successfully persisted.

An implementation lacking a transaction boundary might look like this:

```java
public OrderId placeOrder(CreateOrderCommand command) {
    Order order = orders.save(Order.create(command));
    events.publishEvent(new OrderPlaced(order.id(), order.sku(), order.quantity()));
    return order.id();
}
```

If `orders.save(...)` opens its own transaction and commits when the repository method returns, the event may be published after a separate order-saving transaction. If a subsequent business step fails, order data and the event may no longer be in the same atomic unit. A synchronous listener could also run while the producer has not finished all necessary changes.

A more severe bug happens when a producer calls an external system directly before transaction commit: the external system reserves stock or sends a notification, yet the order-creation transaction rolls back. The source database has no order while the external side effect remains.

We will place the transaction boundary on the application service so saving the order and publishing the event share the same transaction. The listener will execute after commit so it only reacts to confirmed data.

## 2. Defining the Transaction Boundary

The transaction boundary should wrap a complete business operation owned by the module. In this example, `OrderApplicationService.placeOrder` is responsible for:

1. Validating the order placement command.
2. Creating and saving the `Order` aggregate.
3. Publishing the `OrderPlaced` event describing the business fact.
4. Committing the transaction when the method returns normally.

If any step throws a runtime exception before commit, the transaction rolls back and the event publication tied to that transaction is not handled as a committed event.

```mermaid
flowchart TD
    A[Controller calls OrderApplicationService] --> B[Begin transaction]
    B --> C[Validate and save Order]
    C --> D[Publish OrderPlaced]
    D --> E{Method succeeded?}
    E -->|No| F[Roll back transaction]
    E -->|Yes| G[Commit transaction]
    G --> H[AFTER_COMMIT listener triggered]
    H --> I[Listener runs in separate transaction]
```

Spring's `@Transactional` works via proxies. Calls must pass through a Spring-managed bean; calling a transactional method from another method on the same instance (self-invocation) usually bypasses the proxy and may not start a transaction as expected. Place the annotation on public application-service methods invoked from another bean or controller.

## 3. Creating an Immutable Event

The event should describe a fact that happened and carry identifiers sufficient for listeners to do their work. Do not pass JPA entities or managed aggregates in events; listeners receive an immutable snapshot containing the needed values.

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    String sku,
    int quantity,
    BigDecimal total
) {}
```

`eventId` supports tracing and deduplication during retries or redeliveries. `orderId` links the event to the aggregate. `sku`, `quantity`, and `total` are illustrative fields; include only fields listeners actually need in the contract. If the event is externalized, treat it as an integration contract and manage schema versions, data-exposure permissions, and compatibility separately.

## 4. Adding a Transaction Boundary to the Application Service

Place `@Transactional` on the business method that saves the aggregate and publishes the event. The repository and `ApplicationEventPublisher` are injected via constructor.

```java
package com.example.shop.orders;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(CreateOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);

        events.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.id(),
            order.sku(),
            order.quantity(),
            order.total()
        ));

        return order.id();
    }
}
```

In this example, `OrderRepository`, `Order`, and `CreateOrderCommand` are application types. The key point is that `orders.save(...)` and `events.publishEvent(...)` are called within the same transactional method. When the method returns normally, Spring commits the transaction; when an error matching the rollback policy occurs, Spring rolls back.

By default, Spring rolls back transactions on `RuntimeException` or `Error`. If the method throws a checked exception and business logic requires rollback, declare `rollbackFor` explicitly, e.g. `@Transactional(rollbackFor = BusinessCheckedException.class)`. Do not assume every exception automatically triggers rollback.

Do not publish an event before required business conditions are validated. The event must reflect the final state of the source transaction. If the event needs values generated by the database (such as IDs or updated fields), construct the event after obtaining those values, yet still before commit.

## 5. Configuring the Listener to Run After Commit

`@ApplicationModuleListener` combines `@Async`, so the application must enable async processing with `@EnableAsync` if not already enabled by current configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
class AsyncConfiguration {}
```

You can place `@EnableAsync` on an existing application configuration class instead of creating a separate class. The receiving module uses `@ApplicationModuleListener`:

```java
package com.example.shop.inventory;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedListener {

    private final InventoryReservationService reservations;

    public OrderPlacedListener(InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        reservations.reserve(
            event.eventId(),
            event.orderId(),
            event.sku(),
            event.quantity()
        );
    }
}
```

Spring Modulith's `@ApplicationModuleListener` combines asynchronous execution with a transaction-bound event listener in the `AFTER_COMMIT` phase and a new transaction for the listener (`REQUIRES_NEW`). As a result:

- The listener is triggered only after the publishing transaction commits successfully.
- The listener executes on an async thread, without blocking the producer's request thread while waiting for completion.
- The listener's data writes have their own transaction; a listener failure cannot roll back the committed order-creation transaction.

This annotation already provides the transaction boundary for the listener. There is no need to add `@Transactional` solely to repeat the same propagation unless you have a specific requirement. If using `@TransactionalEventListener` instead, remember its default phase is `AFTER_COMMIT`, but it does not automatically add async execution and a new transaction like `@ApplicationModuleListener`; when the listener writes to the database, explicitly consider a new transaction.

If an event is published when no transaction is active, a default transaction-bound listener may not be invoked. Do not enable `fallbackExecution` just to make a test pass if business rules require the event to be bound to a commit. Ensure the producer actually runs inside a transaction.

## 6. Why Not Call the Listener Directly?

The producer should not call `InventoryReservationService` directly. Doing so couples the orders module to the inventory module and forces it to know how inventory performs reservations. Application events let the producer announce the `OrderPlaced` fact; the inventory module decides its own reaction.

Transaction boundaries also separate two units of work:

| Stage | Transaction | Responsibility |
|---|---|---|
| Producer | Source transaction | Save the order and publish the event |
| Listener | New post-commit transaction | Reserve inventory and save the result |
| Recovery | Retry execution transaction | Retry incomplete publications |

There is no single database transaction spanning both the producer and an async listener. If the producer commits successfully and the listener fails, the order still exists; the system needs retry/recovery or a compensating process. This is semantics to design and test, not a flaw in transaction boundaries.

## 7. Observing the Event Publication Registry

Spring Modulith's Event Publication Registry tracks publications to listeners. When registry persistence is configured, publication records can be written in the same source transaction and marked complete when the listener finishes successfully. If the source transaction rolls back, publication records participating in that transaction roll back as well per the persistence mechanism.

When a listener fails after commit, the listener transaction rolls back and the publication may remain in an incomplete state for recovery. `IncompleteEventPublications` provides APIs to locate and resubmit incomplete publications according to application policy.

Distinguish three states:

- Producer transaction committed: the source order was persisted.
- Publication completed: the corresponding listener finished according to registry semantics.
- End-to-end business process completed: all necessary steps across other modules/systems reached the desired outcome.

These three states are not synonymous. The registry by itself does not prove the entire workflow completed. If there are multiple listeners, each publication can have its own status. If externalizing via a broker, broker acknowledgment does not prove an external consumer has applied the business logic.

## 8. Making the Listener Idempotent

A listener may be invoked again when a publication is resubmitted or when infrastructure delivers messages with at-least-once semantics. Therefore, the reservation operation should accept `eventId` or a business idempotency key and ensure one event does not create multiple reservations.

One implementation stores processed event IDs in the same transaction as the side effect:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryReservationService {

    private final ProcessedEventRepository processedEvents;
    private final InventoryRepository inventory;

    public InventoryReservationService(
            ProcessedEventRepository processedEvents,
            InventoryRepository inventory) {
        this.processedEvents = processedEvents;
        this.inventory = inventory;
    }

    @Transactional
    public void reserve(
            UUID eventId,
            UUID orderId,
            String sku,
            int quantity) {
        if (processedEvents.existsById(eventId)) {
            return;
        }

        inventory.reserve(orderId, sku, quantity);
        processedEvents.save(new ProcessedEvent(eventId));
    }
}
```

This illustrative code must be reinforced with a unique constraint on `processed_event.event_id` to protect against two concurrent executions. Checking `existsById` alone is insufficient against a race between two workers. Recording deduplication and updating stock must occur in the same transaction; if the transaction rolls back, both changes roll back together.

If the side effect calls an external API, a database transaction cannot roll back an action that already happened in another system. Use an idempotency key supported by the external system, an outbox/command record, or an appropriate compensation process. Do not hold a database transaction open for long periods waiting on the network.

## 9. Hands-On: Testing the Commit Path

Prepare inventory data for `SKU-42`, then call `OrderApplicationService.placeOrder`. When the producer transaction commits, the listener triggers and the reservation appears.

Illustrative test:

```java
package com.example.shop.inventory;

import java.time.Duration;

import com.example.shop.orders.CreateOrderCommand;
import com.example.shop.orders.OrderApplicationService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@ApplicationModuleTest
class OrderTransactionBoundaryTests {

    @Autowired
    OrderApplicationService orders;

    @Autowired
    InventoryReservationRepository reservations;

    @Test
    void reservesInventoryAfterOrderTransactionCommits() {
        var orderId = orders.placeOrder(
            new CreateOrderCommand("SKU-42", 2)
        );

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
            assertThat(reservations.findByOrderId(orderId)).isPresent()
        );
    }
}
```

The test uses Awaitility to wait for the asynchronous listener. Do not use `Thread.sleep(1000)` because processing time varies by machine and load. The assertion checks the listener's side effect, not merely that the producer returned an order ID.

The test is placed in the `inventory` module's package, which owns the listener. Because `inventory` depends on `orders`' event contract, `DIRECT_DEPENDENCIES` bootstrap mode can include the producer module in the context. Placing the test in the producer module `orders` might not bootstrap `inventory` because dependencies typically point from consumer to producer, not the reverse.

## 10. Hands-On: Testing the Rollback Path

Now test the scenario where the source transaction rolls back after the event has been published. You can use `TransactionTemplate` to control the transaction in the test:

```java
package com.example.shop.inventory;

import java.util.UUID;

import com.example.shop.orders.Order;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderRollbackPublicationTests {

    @Autowired TransactionTemplate transactions;
    @Autowired OrderRepository orders;
    @Autowired ApplicationEventPublisher events;
    @Autowired InventoryReservationRepository reservations;

    @Test
    void doesNotReserveInventoryWhenProducerTransactionRollsBack() {
        UUID orderId = UUID.randomUUID();

        transactions.executeWithoutResult(status -> {
            Order order = Order.createForTest(orderId, "SKU-42", 2);
            orders.save(order);

            events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, "SKU-42", 2, order.total()
            ));

            status.setRollbackOnly();
        });

        assertThat(orders.findById(orderId)).isEmpty();
        assertThat(reservations.findByOrderId(orderId)).isEmpty();
    }
}
```

Fixture methods and repositories are illustrative for the application. The test must run with the module's real transaction manager and must not be wrapped in an outer test transaction that blurs commit/rollback timing. When the transaction template rolls back, `AFTER_COMMIT` listeners are not invoked for that event.

When testing asynchronous listeners, you can add a spy/counter in test configuration to verify the listener was never called. Do not rely solely on checking a repository immediately after rollback if test setup has another publish path outside the rolled-back transaction.

## 11. Listener Failures Do Not Roll Back the Producer

Suppose the order-creation transaction committed, but `InventoryReservationService.reserve` throws an exception because the inventory database is temporarily unavailable. The expected behavior is:

- The order still exists because the source transaction committed.
- The listener transaction rolls back, leaving no partial reservation.
- The publication to the listener is not marked complete if the exception propagates per registry semantics.
- Recovery can resubmit the publication once the dependency recovers.

Do not catch and ignore the exception if the registry needs to know the listener failed:

```java
@ApplicationModuleListener
public void on(OrderPlaced event) {
    reservations.reserve(
        event.eventId(),
        event.orderId(),
        event.sku(),
        event.quantity()
    );
}
```

If a listener catches an exception and returns normally, the framework may consider the listener complete. Only catch exceptions when routing the error to an explicit terminal handling mechanism, such as recording a rejected/quarantined state and alerting. If the publication should be retried, let the exception propagate according to your configured retry/recovery policy.

## 12. Recovering Incomplete Publications

When using a persistent Event Publication Registry, the application can locate incomplete publications via `IncompleteEventPublications` and resubmit them following an operational procedure. Exact APIs may vary across Spring Modulith versions; use the methods provided by your project's version and scope resubmission by event type, listener, publication age, or incident.

Before resubmitting:

1. Identify why the listener failed.
2. Confirm the dependency has recovered or the data error has been fixed.
3. Verify the listener is idempotent with appropriate unique constraints.
4. Determine the publication count and resubmission rate to avoid bursts.
5. Record the migration/incident reference and handling outcome.

Do not resubmit all incomplete publications repeatedly on an overly tight schedule. A retry storm can overload the database or dependent services. Use retry budgets, backoff, concurrency limits, and alerts for aging publications.

## 13. Verifying Transaction Boundaries in the Application

After implementation, verify the following:

- `OrderApplicationService.placeOrder` is invoked through a Spring proxy.
- The repository and event publisher participate in the right transaction manager.
- Events are published only after necessary data has been created.
- `@ApplicationModuleListener` receives events after commit.
- The listener writes data in its own transaction.
- Producer rollback creates no listener side effects.
- Listener failure does not lose committed orders and can be observed/recovered.
- The listener is idempotent to handle resubmissions or duplicate deliveries.

If the application uses multiple datasources or transaction managers, specify the transaction manager explicitly for the producer, repository, and listener. A single transaction guarantees atomicity only across resources coordinated by that transaction manager; do not assume two datasources or a broker automatically participate in the same local transaction.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Relying only on repository transactions | Saving entity and publishing event may run in separate transactions | Place `@Transactional` on the application service |
| Publishing and calling an external API before commit | Side effects persist even if the transaction rolls back | Process after commit via a listener or outbox |
| Using `@EventListener` for post-commit side effects | Listener may run before the source transaction commits | Use `@ApplicationModuleListener` or `@TransactionalEventListener` with the right phase |
| Calling a transactional method via self-invocation | Proxy does not apply transaction as expected | Invoke through a Spring bean/proxy |
| Assuming listener errors roll back the producer | Order is committed while listener can fail independently | Design retries, recovery, and compensation |
| Non-idempotent listener | Resubmission creates duplicate side effects | Durable deduplication and unique constraints |
| Catching and ignoring exceptions | Registry may mark the publication complete | Propagate errors or intentionally persist terminal state |
| Test method starts a transaction and rolls back at end | `AFTER_COMMIT` does not run when expected during tests | Control commit/rollback explicitly |
| Holding a transaction open during network calls | Locks and connections held too long | Separate external I/O from database transactions |

## 15. Project Completion Criteria

| Item | Completion Evidence |
|---|---|
| Producer transaction | Saves `Order` and publishes event inside a `@Transactional` method |
| Event contract | Immutable event with event ID and aggregate ID |
| Listener boundary | Listener uses `@ApplicationModuleListener` and runs after commit |
| Commit path | When order commits, reservation is created asynchronously |
| Rollback path | When producer rolls back, no reservation exists |
| Listener failure | Listener transaction rolls back independently; producer remains committed |
| Recovery | Incomplete publications can be investigated and resubmitted per policy |
| Idempotency | Resubmitting the same event does not create duplicate reservations |
| Observability | Logs/metrics exist for publications, listener duration, failures, and backlog |

## 16. Final Flow Diagram

```mermaid
sequenceDiagram
    participant API
    participant Orders as OrderApplicationService
    participant DB as Order Database
    participant Registry as Event Publication Registry
    participant Inventory as Inventory Listener
    participant StockDB as Inventory Database

    API->>Orders: placeOrder(command)
    Orders->>DB: save Order
    Orders->>Registry: publish OrderPlaced
    Orders->>DB: commit transaction
    DB-->>Orders: committed
    Registry-->>Inventory: dispatch after commit
    Inventory->>StockDB: begin new transaction
    Inventory->>StockDB: reserve stock + record eventId
    StockDB->>StockDB: commit
    Inventory-->>Registry: publication completed
```

`Event Publication Registry` in the diagram represents the publication tracking mechanism; exact dispatch details depend on listener configuration and the Spring Modulith version. If an in-memory registry is used instead of persistent storage, recovery across process restarts behaves differently. For production requiring durable recovery, configure an appropriate persistent implementation and verify the corresponding transaction manager and database.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Module Listener](https://docs.spring.io/spring-modulith/reference/events.html#_application_module_listener)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
