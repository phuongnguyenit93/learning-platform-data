# Building the Listener

## Exercise Goal

In this exercise, you will create a listener belonging to the Fulfillment module to receive the `OrderConfirmed` event published by the Orders module. When an order is confirmed and the Orders transaction commits, the listener creates a corresponding fulfillment request.

Complete flow:

1. Orders updates the order status inside a transaction.
2. Orders publishes `OrderConfirmed` via `ApplicationEventPublisher`.
3. The transaction commits successfully.
4. Spring Modulith dispatches the event to Fulfillment's listener.
5. The listener runs in its own transaction and creates a fulfillment request.
6. An integration test waits for the side effect to commit and verifies the outcome.

This hands-on exercise helps you understand how publishers and listeners communicate through application events, preserve module boundaries, process after commit, and design listeners that remain safe when events are redelivered.

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant O as Orders module
    participant DB as Orders database
    participant E as Spring event infrastructure
    participant F as Fulfillment listener
    participant FDB as Fulfillment database

    API->>O: confirm(orderId)
    O->>DB: Update order status
    O->>E: publish OrderConfirmed
    O->>DB: Commit transaction
    DB-->>E: Commit completed
    E->>F: Dispatch after commit
    F->>FDB: Create fulfillment request
    FDB-->>F: Commit listener transaction
~~~

Module, package, and table names in this exercise are examples for a Spring Modulith application. Map them to your project's structure while keeping the core principles: events are exposed contracts, listeners belong to the consuming module, and each module owns its own data.

## Preparing the Module Structure

Suppose the application has two modules:

- Orders owns orders and decides when an order is confirmed.
- Fulfillment receives confirmed order notifications and creates delivery-processing requests.

An illustrative package structure:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── OrderConfirmationService.java
│   ├── OrderRepository.java
│   └── OrderConfirmed.java
└── fulfillment
    ├── FulfillmentRequest.java
    ├── FulfillmentRequestRepository.java
    ├── FulfillmentService.java
    └── OrderConfirmedListener.java
~~~

In Spring Modulith, top-level packages typically represent modules. Subpackages belong to their respective module unless the application architecture declares a different structure.

Orders exposes the event type that other modules are permitted to use. Fulfillment depends on that published contract; it does not access Orders' internal repositories or entities.

Before writing the listener, clarify:

- Which event represents the completed business change?
- Which module owns the event contract?
- Which module receives the event?
- Which module's data does the listener's side effect belong to?
- Does the listener need to run after commit or can it run synchronously?

## Step 1: Create the Event Contract in Orders

Create an immutable event describing that an order has been confirmed:

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

The fields have the following meanings:

| Field | Meaning |
|---|---|
| eventId | Unique identifier of the event emission, kept stable across retries and redelivery |
| orderId | Identifier of the confirmed order |
| occurredAt | Business timestamp when the order confirmation occurred |

The event carries only the data consumers need to understand the fact and perform their responsibility. Do not pass JPA entities or full object graphs across module boundaries.

If Fulfillment needs additional information to create the request, decide explicitly which snapshot data belongs in the event and which data is fetched via a public API. Do not let the listener access Orders' internal repository directly.

The event class must be exposed in a package/API that consuming modules are allowed to depend on. Do not place shared contracts in internal or unexposed implementation packages.

## Step 2: Publish the Event from the Order Confirmation Use Case

The publisher emits the event after updating business state within the same transaction:

~~~java
package com.example.shop.orders;

import java.time.Clock;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderConfirmationService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        var order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm(clock.instant());

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            orderId,
            clock.instant()
        ));
    }
}
~~~

This example assumes `Order` has a `confirm` method and the repository provides `findById`. In real code, capture a single timestamp from `Clock` and use it consistently for both the aggregate state change and the event:

~~~java
Instant now = clock.instant();
order.confirm(now);

events.publishEvent(new OrderConfirmed(
    UUID.randomUUID(),
    orderId,
    now
));
~~~

The key point is that the publisher emits the event inside the use case's transaction. Spring Modulith can record the publication for managed listeners and trigger transaction-bound listeners only after the publishing transaction commits successfully.

If the transaction rolls back, after-commit listeners must not process an uncommitted change. Do not publish an event from a non-transactional flow and expect after-commit listeners to behave as if the publisher committed.

## Step 3: Create Data Owned by Fulfillment

The listener needs an observable side effect. In this exercise, Fulfillment creates a fulfillment request by `orderId` and records `eventId` to support idempotency.

Example PostgreSQL table:

~~~sql
CREATE TABLE fulfillment_request (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_fulfillment_request_order
    ON fulfillment_request(order_id);
~~~

`event_id` is the primary key so the same event does not create two requests. If the business rule stipulates one fulfillment request per order, you can add a unique constraint on `order_id`. Choose uniqueness keys based on real business invariants.

Create a writer using insert-if-absent:

~~~java
package com.example.shop.fulfillment;

import java.sql.Timestamp;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class FulfillmentRequestWriter {

    private final JdbcTemplate jdbc;

    FulfillmentRequestWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    boolean insertIfAbsent(OrderConfirmed event) {
        int inserted = jdbc.update("""
            INSERT INTO fulfillment_request (
                event_id, order_id, requested_at
            )
            VALUES (?, ?, ?)
            ON CONFLICT (event_id) DO NOTHING
            """,
            event.eventId(),
            event.orderId(),
            Timestamp.from(event.occurredAt())
        );

        return inserted == 1;
    }
}
~~~

The SQL snippet uses PostgreSQL's `ON CONFLICT` syntax. If your project uses another database, replace it with the corresponding insert-if-absent or upsert mechanism. What must be preserved is that uniqueness is enforced by the database; checking existence before inserting separately is insufficient against race conditions when two deliveries run concurrently.

## Step 4: Write the Event-Handling Service

The Fulfillment service is responsible for creating the request within the module's transaction:

~~~java
package com.example.shop.fulfillment;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class FulfillmentService {

    private final FulfillmentRequestWriter requests;

    FulfillmentService(FulfillmentRequestWriter requests) {
        this.requests = requests;
    }

    @Transactional
    public void handle(OrderConfirmed event) {
        boolean created = requests.insertIfAbsent(event);

        if (!created) {
            // Event was already processed; do not create the side effect again.
            return;
        }

        // Perform database changes owned by Fulfillment
        // within this same transaction.
    }
}
~~~

Do not put lengthy business logic inside the listener method. The listener should be a thin adapter that receives the event and delegates to an application service in the module that owns the side effect.

If you create additional records or publish follow-up events, do so inside the appropriate transaction. If you need to send HTTP requests or call external systems, do not hold a database transaction open while waiting on the network; consider an outbox or stateful workflow.

## Step 5: Create the Listener Using @ApplicationModuleListener

Create the listener in the Fulfillment package:

~~~java
package com.example.shop.fulfillment;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final FulfillmentService fulfillment;

    OrderConfirmedListener(FulfillmentService fulfillment) {
        this.fulfillment = fulfillment;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        fulfillment.handle(event);
    }
}
~~~

`@ApplicationModuleListener` is Spring Modulith's annotation for module listeners executed after commit and asynchronously according to the framework's semantics. It combines transaction-bound event listening, asynchronous execution, and a dedicated transaction for listener processing.

This establishes clear boundaries:

- Orders commits the order change.
- The listener runs only after commit.
- Fulfillment executes within its own transaction.
- A listener failure cannot roll back the already-committed Orders transaction.
- Publications are tracked per listener when the Event Publication Registry is configured.

If the application has not enabled async processing per Spring configuration, verify `@EnableAsync` and the executor configuration matching your Spring/Spring Modulith version. Use an executor with bounded threads and queue capacity for production loads; do not spawn unbounded threads when listeners slow down.

If a synchronous after-commit listener is needed, you can use `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)`. Choose the mechanism according to latency, isolation, and recovery requirements; do not assume every listener must be asynchronous.

## Step 6: Verify Module Dependencies

Fulfillment needs to depend on the `OrderConfirmed` contract exposed by Orders. It must not depend on `OrderRepository`, internal entities, or Orders' service implementations.

Check these principles:

- The event class resides in an exposed API package.
- Fulfillment imports only the required contract types.
- Orders does not need to know `OrderConfirmedListener` exists.
- Fulfillment owns `FulfillmentRequest` and its repository.
- There are no dependency cycles between Orders and Fulfillment.

Spring Modulith can verify module structure via `ApplicationModules`:

~~~java
class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This is an architectural check; it complements listener tests and does not replace testing actual runtime behavior.

## Step 7: Write a Unit Test for the Listener

The unit test verifies that the listener forwards the event to the service:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderConfirmedListenerTests {

    @Mock
    FulfillmentService fulfillment;

    @InjectMocks
    OrderConfirmedListener listener;

    @Test
    void delegatesEventToFulfillmentService() {
        var event = new OrderConfirmed(
            UUID.randomUUID(),
            UUID.randomUUID(),
            Instant.parse("2026-11-25T10:00:00Z")
        );

        listener.on(event);

        verify(fulfillment).handle(event);
    }
}
~~~

The unit test does not need an `ApplicationContext` or broker. It verifies the listener adapter's responsibility. Whether Spring registers the listener properly and the transaction phase works requires a separate integration test.

## Step 8: Write an Integration Test for Publisher and Listener

Use a real `ApplicationContext` to verify Orders emits the event and Fulfillment creates the request. Example:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrderConfirmationListenerIntegrationTests {

    @Autowired
    OrderConfirmationService confirmation;

    @Autowired
    FulfillmentRequestRepository requests;

    @Test
    void createsFulfillmentRequestAfterOrderCommit() {
        UUID orderId = createPendingOrder();

        confirmation.confirm(orderId);

        await()
            .atMost(Duration.ofSeconds(10))
            .untilAsserted(() ->
                assertThat(requests.findByOrderId(orderId))
                    .isPresent()
            );
    }
}
~~~

This example uses Awaitility to wait for the asynchronous listener to finish. `createPendingOrder` and the repository query are project fixtures/APIs that must be implemented according to your actual data model.

Do not annotate the test method with `@Transactional` in this example if that leaves an outer test transaction uncommitted. The confirmation service's transaction must complete and commit before the after-commit listener fires.

The test must verify that the side effect committed, not just that `publishEvent` was invoked or that the listener method began running.

## Step 9: Test Rollback and Duplicate Delivery

Two scenarios must be verified before taking the listener to production.

### Publisher Rollback

When the Orders transaction rolls back:

- The order status is not committed.
- The after-commit listener does not create a fulfillment request.
- No downstream side effect exists for an unconfirmed order.

Use a real transactional integration test to verify rollback. Do not merely mock a repository to throw an exception, as that does not prove the transaction-bound event listener triggers in the right phase.

### Duplicate Delivery

When the same `OrderConfirmed` is redelivered:

- `eventId` remains unchanged.
- Fulfillment does not create an extra request for the same event.
- Side effects are protected by a unique constraint or idempotency key.
- Duplicate handling is recorded at an appropriate observability level.

Do not assume a listener runs only once. The process may crash after committing to the database but before the publication is marked complete. The registry or broker may redeliver the event to guarantee recovery.

## Step 10: Understanding Listener Failures and the Event Publication Registry

The Event Publication Registry tracks application event publications to managed listeners. For a listener that completes successfully, the corresponding publication is marked complete per the implementation. If a listener fails, the publication may remain incomplete for recovery.

In operations, observe:

- Which listeners currently have pending publications.
- The age of the oldest pending publication.
- Failure or resubmission counts.
- Database or downstream dependency errors in Fulfillment.
- Number of deduplicated events.
- Elapsed time from Orders commit to Fulfillment completion.

The registry is not a general-purpose event store and does not replace idempotency. Resubmission capabilities and retention depend on the persistence implementation and Spring Modulith version. Use the official APIs provided; do not modify internal registry tables arbitrarily.

If a listener calls an external API and fails before the publication completes, a resubmission may invoke that API again. Use an idempotency key on the target system or persist an outbox/workflow record to manage that side effect.

## Step 11: Configuring and Controlling Async Execution

Asynchronous listeners require a managed executor. In production, consider:

- Bounded thread pool.
- Bounded queue with an explicit task rejection policy.
- Thread naming to identify listeners.
- Metrics for active threads, queue depth, and task rejections.
- Graceful shutdown to finish in-flight tasks.
- Transaction timeouts suitable for database operations.
- Concurrency limits aligned with connection pool size and database capacity.

If listeners run slowly, do not expand the thread pool without bound. A steadily growing queue signals that event arrival rate exceeds processing capacity; apply backpressure or scale capacity in a controlled way.

Do not use async listeners to hide unbounded heavy work. Extract heavy processing into a dedicated workflow or external messaging when real scalability and isolation are needed.

## Step 12: Observing the Listener in Production

Attach `eventId` and `orderId` to structured logs to correlate publisher and listener. Do not turn these IDs into high-cardinality metric labels.

Useful metrics:

| Metric | Purpose |
|---|---|
| fulfillment_listener_duration | Listener processing duration |
| fulfillment_listener_success_total | Successful processing count |
| fulfillment_listener_failure_total | Failed processing count |
| fulfillment_event_duplicate_total | Events skipped because already processed |
| event_publication_pending | Count of incomplete publications |
| event_publication_oldest_age | Age of the oldest pending publication |
| async_executor_queue_size | Number of tasks waiting in the executor |

Traces should connect the order confirmation command, transaction commit, and listener execution. If events cross process boundaries, propagate trace context via message headers following your system's observability standards.

Do not log the entire payload if the event contains sensitive data. Log only fields needed for investigation and comply with data-protection policies.

## Common Pitfalls When Creating Listeners

| Pitfall | Consequence | Fix |
|---|---|---|
| Listener in wrong package or not scanned | Events have no consumer | Check module packages and bean registration |
| Event class not exposed | Other modules cannot properly depend on the contract | Place the event in an exposed API package |
| Publishing outside a transaction | After-commit listeners do not trigger as expected | Publish events inside the business transaction |
| Using a plain listener expecting after-commit | Listener may run before commit | Use a transaction-bound listener |
| Wrapping test in a transaction that rolls back | After-commit listener never runs | Let the publisher transaction actually commit |
| Non-idempotent listener side effects | Duplicate delivery creates duplicate records | Unique constraints, inbox, or idempotency keys |
| Listener making HTTP calls inside DB transaction | Long transactions holding DB connections | Use outbox/workflows for external side effects |
| Not monitoring pending publications | Listener failures linger undetected | Metrics, alerts, and recovery runbooks |

## Expected Deliverables

After completing this exercise, you should have:

- An immutable `OrderConfirmed` event exposed by Orders.
- A publisher emitting the event inside the order confirmation transaction.
- An `OrderConfirmedListener` belonging to the Fulfillment module.
- Post-commit listener processing per Spring Modulith configuration.
- `FulfillmentService` creating requests in its own transaction.
- Database-enforced idempotency for redelivered events.
- A unit test verifying listener delegation.
- An integration test verifying post-commit side effects.
- Rollback and duplicate-delivery tests.
- Observability for listener failures and pending publications.

## Extension Exercises

1. Add a second listener in the Notification module to create an internal notification request.
2. Write a test proving both listeners receive the same event with independent side effects.
3. Make the Fulfillment listener fail temporarily, then resubmit the publication using the Spring Modulith API for your project version.
4. Add metrics for processing duration and pending publication age.
5. Send the same event twice and verify only one fulfillment request is created.
6. Externalize `OrderConfirmed` to a broker in a separate exercise; keep the event contract intact and add broker integration tests.

## References

- Spring Modulith Reference — Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Spring Modulith Reference — Testing Application Modules: https://docs.spring.io/spring-modulith/reference/testing.html
- Spring Framework Reference — Application Events: https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html
- Spring Framework Reference — Transaction-bound Events: https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html
- Spring Framework Reference — Task Execution and Scheduling: https://docs.spring.io/spring-framework/reference/integration/scheduling.html
- Spring JDBC Reference: https://docs.spring.io/spring-framework/reference/data-access/jdbc.html
