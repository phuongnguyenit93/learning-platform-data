# Persisting Publications

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable Spring Modulith modules to communicate through business events, reducing direct coupling and protecting business boundaries. When a publisher emits an event inside a transaction, the system needs to record which listeners must handle the event and whether each listener has finished. **Persisting Publications** is a hands-on exercise that builds a modular monolith with an Event Publication Registry persisted durably in a database, allowing the application to detect incomplete publications and continue processing after failures or restarts.

The outcome of the project is a verifiable order-placement flow: the Order module saves an order and publishes `OrderPlaced` in the same transaction; the Inventory module receives the event after commit; the publication is persisted in the registry; and when a listener fails, the publication stays incomplete for recovery. This exercise uses JPA as an illustrative persistence provider. Artifacts, schemas, and APIs must align with your application's Spring Boot and Spring Modulith versions.

## 1. Project Objectives

After completing this project, you will be able to:

- Distinguish between an event being published and a publication being completed by a listener.
- Configure the Event Publication Registry with durable persistence.
- Publish events inside a business transaction.
- Handle events after commit using listeners in receiving modules.
- Observe incomplete and completed publications.
- Reproduce listener failures, restart the application, and resubmit publications.
- Ensure handlers are idempotent to tolerate redelivery.
- Test commit, rollback, persistence, and recovery against a real database.

The scope focuses on publications to transactional listeners in Spring Modulith. The registry does not replace Kafka offsets, broker retry topics, outboxes, inboxes, or event stores. If the application sends events to external systems, design the corresponding delivery mechanisms as well.

## 2. Real-World Problem

A customer places an order. The Order module saves the order in the `PLACED` state and publishes `OrderPlaced`. The Inventory module receives the event to reserve stock. If the Inventory database experiences a temporary outage, the listener fails after the order-placement transaction has already committed.

If only an in-memory event listener is used, stopping the process can lose the chance to process it further. With a durable Event Publication Registry, the application stores a publication for the Inventory listener. When the listener succeeds, the registry marks the publication completed. If the listener fails, the publication remains incomplete and can be resubmitted under a recovery policy.

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant O as Order module
    participant DB as Application database
    participant R as Event Publication Registry
    participant I as Inventory listener
    API->>O: placeOrder()
    O->>DB: Save Order
    O->>R: Register publication
    O->>DB: Commit transaction
    DB-->>I: Deliver OrderPlaced after commit
    I->>DB: Reserve inventory in listener transaction
    I->>R: Mark publication completed
~~~

The publication is registered in the same transaction as the event emission and business data. If the order transaction rolls back, the order data and publication record belonging to that transaction also roll back. After commit, the listener runs independently; a failure in the listener does not roll back the already-committed order transaction.

## 3. Module and Data Design

Organize the example into two modules:

| Module | Responsibility | Owned Data |
| --- | --- | --- |
| Order | Accept order requests, persist orders, and publish `OrderPlaced`. | Order and OrderLine. |
| Inventory | Receive `OrderPlaced`, check and reserve stock. | InventoryItem and Reservation. |

Order does not call `InventoryService` directly. Order only exposes the event contract. Inventory registers a listener for that event and manages its own data.

~~~text
com.example.shop
  order
    Order.java
    OrderRepository.java
    OrderService.java
    OrderPlaced.java
  inventory
    InventoryItem.java
    InventoryRepository.java
    Reservation.java
    ReservationRepository.java
    InventoryEventListener.java
    InventoryReservationService.java
  ShopApplication.java
~~~

Internal persistence classes should not be accessed directly by other modules. The event contract should carry identifiers and data needed by the receiving module to process it, without carrying JPA entities or the publisher's persistence context.

## 4. Preparing Dependencies

Use compatible Spring Boot and Spring Modulith versions. Manage Spring Modulith versions with the BOM so all modules share the same version:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>SPRING_MODULITH_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Core dependencies in the Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Exact starter artifacts and versions must match the project's Spring Boot release line. If your project uses another persistence provider, select the corresponding integration supported by Spring Modulith. Do not add the JPA starter if the application does not use JPA.

## 5. Configuring the Database

In local development, PostgreSQL can be configured as follows:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shop
    username: shop_app
    password: SHOP_DB_PASSWORD_VALUE
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
  modulith:
    events:
      republish-outstanding-events-on-restart: true
~~~

The republish-outstanding-events property enables Spring Modulith's mechanism to inspect and republish incomplete publications on application startup, according to the capabilities and configuration of the version in use. Check the property reference for your exact version before deploying to production. Do not rely on restarts as your sole retry mechanism; you still need observability, controlled recovery, and poison-event handling.

In production, manage schemas with Flyway or Liquibase. Do not use Hibernate create/update to silently mutate registry schemas in production. The persistence provider requires tables and indexes for publications; use the migration/schema scripts supplied for your exact Spring Modulith version. Do not guess table structures or modify internal tables directly.

## 6. Creating the Event Contract

The event contains only the data Inventory needs to process it. Use an immutable record:

~~~java
public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

`eventId` identifies a single event emission and remains unchanged across retries/resubmissions. `orderId` lets Inventory load any required data via a public contract or Inventory's own repository. `occurredAt` records when the business fact occurred.

Do not pass the `Order` JPA entity inside the event. Entities may hold lazy associations, proxies, sensitive data, or structures coupled to the persistence model. Event contracts must remain stable and serializable/deserializable over time.

## 7. Creating the Order Entity and Repository

~~~java
@Entity
@Table(name = "orders")
class Order {

    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    protected Order() {}

    Order(UUID id) {
        this.id = id;
        this.status = OrderStatus.DRAFT;
    }

    void place() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is not draft");
        }
        status = OrderStatus.PLACED;
    }

    UUID getId() {
        return id;
    }
}
~~~

~~~java
interface OrderRepository extends JpaRepository<Order, UUID> {}
~~~

In a real project, the entity needs value fields, invariant checks, and appropriate mappings. This exercise keeps the domain concise to focus on publications.

## 8. Publishing the Event Inside the Business Transaction

`OrderService` persists the order and publishes the event within the same transaction:

~~~java
@Service
@RequiredArgsConstructor
class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    @Transactional
    public UUID placeOrder(UUID orderId) {
        Order order = new Order(orderId);
        order.place();
        orders.save(order);

        events.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.getId(),
            clock.instant()
        ));

        return order.getId();
    }
}
~~~

The event is published inside an active transaction. Spring Modulith registers a publication for matching transactional listeners. When the transaction commits, listeners are triggered according to the configured phase. If the transaction rolls back, publication records registered in that transaction do not exist as committed publications.

Do not publish events after the transaction has ended if you want the registry to associate publications with the business transaction. Likewise, do not manually create a parallel registry record alongside the framework mechanism.

## 9. Creating Inventory Data

The Inventory module manages stock and reservations:

~~~java
@Entity
@Table(
    name = "inventory_item",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_inventory_sku",
        columnNames = "sku"
    )
)
class InventoryItem {

    @Id
    private String sku;

    private int available;

    protected InventoryItem() {}

    int available() {
        return available;
    }

    void reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            throw new IllegalStateException("Insufficient inventory");
        }
        available -= quantity;
    }
}
~~~

~~~java
@Entity
@Table(
    name = "inventory_reservation",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_reservation_order",
        columnNames = "order_id"
    )
)
class Reservation {

    @Id
    private UUID id;

    @Column(name = "order_id", nullable = false)
    private UUID orderId;

    protected Reservation() {}

    Reservation(UUID id, UUID orderId) {
        this.id = id;
        this.orderId = orderId;
    }
}
~~~

The unique constraint on `order_id` provides an idempotency safeguard for this one-reservation-per-order example. For multi-SKU orders, the idempotency key must include `orderId` and the line item, or a stable reservation key.

## 10. Creating an Idempotent Handler

Listeners may be redelivered after errors or restarts. Therefore, processing must remain safe when the same event arrives multiple times. An Inventory service performs the reservation inside a transaction:

~~~java
@Service
@RequiredArgsConstructor
class InventoryReservationService {

    private final InventoryRepository inventory;
    private final ReservationRepository reservations;

    @Transactional
    public void reserveFor(UUID orderId) {
        if (reservations.existsByOrderId(orderId)) {
            return;
        }

        InventoryItem item = inventory.findById("SKU-BOOK")
            .orElseThrow();

        item.reserve(1);
        reservations.save(new Reservation(
            UUID.randomUUID(),
            orderId
        ));
    }
}
~~~

Checking `existsByOrderId` handles routine redeliveries. In environments where two concurrent deliveries can happen, the unique constraint remains the final line of defense; code must handle duplicate key errors safely and test transaction rollback. An inbox strategy keyed by `eventId` is also suitable when multiple distinct events affect the same aggregate.

## 11. Registering the Transactional Listener

Use `@ApplicationModuleListener` to execute after commit on an asynchronous thread and in a separate transaction per Spring Modulith semantics:

~~~java
@Component
@RequiredArgsConstructor
class InventoryEventListener {

    private final InventoryReservationService reservations;

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveFor(event.orderId());
    }
}
~~~

`@ApplicationModuleListener` is a shortcut for application module event listeners; it combines asynchronous processing and a post-commit transactional listener according to framework configuration. If using `@TransactionalEventListener` directly, choose the appropriate phase and design your own executor/transaction boundaries for your application's needs.

Do not share the publisher's transaction or `EntityManager` with the listener. The listener executes independently and must commit or roll back the receiving module's side effects within its own transaction boundary.

## 12. What Does the Registry Store?

For transactional listeners, the registry tracks publications per target listener. An event with multiple transactional listeners can produce multiple publication records. Each record captures the event, target listener, publication timestamp, and completion status.

| Status | Meaning |
| --- | --- |
| Incomplete | The publication has been registered, but the listener has not yet been marked complete. |
| Completed | The listener processed successfully and the registry recorded completion. |
| Resubmitted | An incomplete publication is re-emitted so the listener runs again; afterward it may become completed or stay incomplete. |

The registry stores delivery state for transactional listeners. It is not an event store for unbounded business history queries, nor is it a Kafka consumer offset. Retention of completed publications must be configured based on operational requirements and the library version's APIs.

## 13. Verifying Persistence Through the Database

After calling `placeOrder` and committing the transaction, inspect the database to confirm a publication record exists for the Inventory listener. Once the listener succeeds, that record must be marked completed.

In a learning environment, you can inspect the registry schema created by the persistence provider to understand what data is stored. Table names, columns, and serialization formats depend on the provider and version. Use the tables for observation or investigation; do not write business logic coupled to internal table names.

To prove durability:

1. Start the application with a persistent database.
2. Call `placeOrder` and confirm the transaction commits.
3. Temporarily make the listener fail so the publication stays incomplete.
4. Stop the application process or simulate a restart.
5. Restart against the same database.
6. Verify the incomplete publication still exists and recovery triggers per configuration.
7. Verify the listener completes and the publication is marked completed.

Restarting the process while preserving the database is the true durability test. If you use an in-memory database, restarting the database alongside the application wipes state and does not prove persistence.

## 14. Observing Publications via API

`EventPublicationRegistry` provides APIs to query incomplete publications and resubmit them conditionally. Illustrative example:

~~~java
@Service
@RequiredArgsConstructor
class PublicationOperations {

    private final EventPublicationRegistry registry;

    public Collection<EventPublication> findIncomplete() {
        return registry.findIncompletePublications();
    }

    public void resubmitOrderPlaced() {
        registry.resubmitIncompletePublications(publication ->
            publication.getEvent() instanceof OrderPlaced
        );
    }
}
~~~

Return types and methods may vary by Spring Modulith version. Consult the Javadoc of the dependency version you use before implementing operational adapters. Do not expose a public resubmit endpoint to end users; recovery operations require authorization, auditing, scope limits, and idempotency verification.

In production, it is usually best to provide a read-only operational screen or command to inspect incomplete counts, oldest publication age, and target listeners. Resubmission actions should require separate permissions and record the operator.

## 15. Simulating Listener Failure

Create a controllable failure dependency in the test profile or local environment:

~~~java
@Component
class InventoryFailureSwitch {

    private final AtomicBoolean enabled = new AtomicBoolean(false);

    void enable() {
        enabled.set(true);
    }

    void disable() {
        enabled.set(false);
    }

    void failIfEnabled() {
        if (enabled.get()) {
            throw new IllegalStateException(
                "Simulated inventory outage"
            );
        }
    }
}
~~~

Invoke `failIfEnabled` inside `InventoryReservationService` before writing side effects. When enabled, the listener throws an exception and the listener transaction rolls back. The publication is not marked completed.

Use the failure switch only in tests or protected local profiles. Never ship an endpoint that toggles failures into production. When running tests in parallel, isolate switch state per test context so it does not affect other listeners.

## 16. Testing the Success Path

Integration tests should use a real database or a database container compatible with the runtime environment:

~~~java
@SpringBootTest
class PublicationPersistenceIntegrationTest {

    @Autowired
    OrderService orders;

    @Autowired
    EventPublicationRegistry registry;

    @Test
    void completesPublicationAfterListenerSucceeds() {
        UUID orderId = UUID.randomUUID();

        orders.placeOrder(orderId);

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
            assertThat(registry.findIncompletePublications())
                .noneMatch(publication ->
                    publication.getEvent() instanceof OrderPlaced event
                        && event.orderId().equals(orderId)
                )
        );
    }
}
~~~

This snippet illustrates post-processing verification. In a real project, also assert that the reservation exists and inventory decreased by one unit. Seeing an empty incomplete list alone is insufficient if the listener was never registered or the event never created a publication; assert the business outcome to prove the flow actually ran.

## 17. Testing Publisher Rollback

If the business transaction rolls back, no event publication may exist as a committed publication:

~~~java
@Test
void doesNotPersistPublicationWhenOrderTransactionRollsBack() {
    UUID orderId = UUID.randomUUID();

    transactionTemplate.executeWithoutResult(status -> {
        orders.placeOrder(orderId);
        status.setRollbackOnly();
    });

    assertThat(orderRepository.findById(orderId)).isEmpty();
    assertThat(registry.findIncompletePublications())
        .noneMatch(publication ->
            publication.getEvent() instanceof OrderPlaced event
                && event.orderId().equals(orderId)
        );
}
~~~

This skeleton illustrates the transaction boundary; the wiring of `TransactionTemplate` and the service must ensure `placeOrder` joins the outer transaction. If the service opens a separate transaction with `REQUIRES_NEW` propagation, an outer rollback will not cancel it. With default `REQUIRED` propagation, the service joins the transaction created by `TransactionTemplate`.

Do not use `flush` as a substitute for `commit`. Flushing only synchronizes SQL within the current transaction; `AFTER_COMMIT` transactional listeners fire only when the transaction actually commits.

## 18. Testing Listener Failure and Incomplete Publications

Scenario:

1. Enable the failure switch.
2. Call `placeOrder` and let the publisher transaction commit.
3. Wait for the listener to be invoked and fail.
4. Verify the `Order` still exists in the `PLACED` state.
5. Verify Inventory was not decremented and no `Reservation` was created.
6. Verify the publication for Inventory remains incomplete.

The publisher transaction already committed before the listener ran. Therefore, a listener failure must not lose the order or roll back Order data. The incomplete publication signals that recovery is required.

If a listener catches the exception and returns normally, the registry may mark the publication completed. This test also helps detect handlers that swallow errors and erase failure signals.

## 19. Testing Recovery After Dependency Restoration

After disabling the failure switch, resubmit the incomplete publication using the supported API:

~~~java
failureSwitch.disable();

registry.resubmitIncompletePublications(publication ->
    publication.getEvent() instanceof OrderPlaced event
        && event.orderId().equals(orderId)
);
~~~

The test waits for the `Reservation` to appear, Inventory to decrease by one unit, and the publication to leave the incomplete list. If the listener already committed its side effect before the process crashed and before the registry recorded completion, resubmission may deliver the event again; idempotency must prevent creating a second reservation.

Do not resubmit all incomplete publications without classifying events and listeners first. A publication may fail due to an invalid payload or a deterministic code bug; blind replaying creates an endless failure loop.

## 20. Testing Restart Against the Same Database

This test proves the goal of persisting publications:

| Phase | Action | Expected Result |
| --- | --- | --- |
| Before restart | Publisher commits, listener fails. | Incomplete publication is stored in the database. |
| Stop process | Stop the application while preserving the database volume. | Publication record remains intact. |
| Restart | Start with the same datasource and schema. | Registry loads the incomplete publication. |
| Recovery | Republish mechanism or resubmit operation triggers. | Listener is invoked again. |
| Completion | Dependency is healthy and handler succeeds. | Side effect commits and publication completes. |

Automated integration tests can launch two sequential `ApplicationContext` instances against the same database container, or use a test harness managing separate processes. Do not reuse a live cached context to simulate a full restart; that context may retain old listeners, executors, or connection pools.

## 21. Handling Multiple Listeners

An event can be received by multiple transactional listeners:

~~~java
@ApplicationModuleListener
void updateInventory(OrderPlaced event) { ... }

@ApplicationModuleListener
void updateSalesProjection(OrderPlaced event) { ... }
~~~

The registry tracks publications per target listener. If Inventory succeeds while Sales Projection fails, Inventory's publication may be completed while Sales's publication remains incomplete. Do not conclude an event finished system-wide based on a single listener.

Each listener needs its own idempotency and observability. If business ordering dependencies exist between steps, model them with outcome events or a process manager; do not rely on the execution order of asynchronous listeners.

## 22. Notes on Serialization and Changing Event Classes

A durable registry must persist events well enough to replay them after a process restart. The serializer must be able to serialize the payload at publish time and deserialize it during recovery.

Principles:

- Event payloads should be immutable DTOs with stable data types.
- Avoid JPA entities, lazy proxies, streams, file handles, or request-scoped objects.
- Preserve schema compatibility while incomplete publications exist for an event.
- When changing package/class or field names, evaluate deserialization compatibility for older records.
- Use versioning or adapters/upcasters when multiple payload versions must be supported.
- Test recovery against events persisted by previous code versions.

Do not delete old publications just because an event class was renamed. If old events can no longer deserialize, implement a migration bridge or a controlled legacy-record handling process.

## 23. Listener Identifiers and Code Refactoring

Publication records must identify the target listener for resubmission. Listener identifiers are typically derived from the method/target registered by the framework. Refactoring packages, classes, or methods can affect how the library version identifies listeners.

Before renaming a listener while incomplete publications still exist:

1. Check existing publications and stored listener identifiers.
2. Verify the new version can still recognize the old target or plan a transition.
3. Drain old publications before contracting the listener if safe to do so.
4. Deploy a bridge listener during the transition window if needed.
5. Test resubmitting records created by the previous version.

Do not treat listener identifiers as public business APIs, yet manage them as operational data that can survive across deployments.

## 24. Retention and Purging Completed Publications

Completed publications are useful for investigations, though they do not need to be retained indefinitely. Determine retention based on:

- Time needed to investigate incidents.
- Audit and compliance requirements.
- Event volume and database storage capacity.
- Recovery and reconciliation needs.
- Retention windows of external brokers/outboxes/event stores.

Purge only completed publications using the APIs supported by your Spring Modulith version. Do not delete incomplete publications as routine housekeeping. If audit data must be retained longer than the registry window, export required fields to a dedicated audit store under security and retention policies.

## 25. Publication Observability

A minimal dashboard should track:

| Metric | Operational Meaning |
| --- | --- |
| Incomplete publication count | Number of listener publications not yet completed. |
| Oldest incomplete age | Age of the oldest outstanding publication. |
| Completion rate | Rate of publication completions over time. |
| Listener failure rate | Failure rate per listener/event type. |
| Resubmission count | Number of recovery/resubmit operations. |
| Listener duration | Processing latency at p50/p95/p99. |
| Database health | Connections, transaction latency, locks, and disk usage. |

Do not use `eventId`, `orderId`, or `customerId` as metric tags because of high cardinality. Include those IDs in controlled structured logs or traces instead. Alerts should be based on publication age and SLAs rather than raw counts alone; a few newly created incomplete publications can be normal.

## 26. Security and Operations

The publication store may contain event payloads or data sufficient to reconstruct business actions. Protect the database under the same standards as application data:

- Restrict read access on the publication store to required operational accounts.
- Encrypt database connections and data at rest per policy.
- Do not expose public endpoints listing publication payloads to end users.
- Require authorization, auditing, and event/listener scoping for resubmission.
- Do not log full payloads or sensitive details.
- Maintain backups and test restores.
- Investigate incomplete publications rather than deleting them to clean up dashboards.

When the publication store database is unavailable, the application may be unable to record publications as expected. Know the behavior of your version and persistence provider, monitor database health, and avoid deploying schema changes while the store is unstable.

## 27. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No publication record exists | Event published outside a transaction or no matching transactional listener | Check transaction boundaries and listener registration |
| Publication stays incomplete | Listener fails, swallows/throws exceptions improperly, or listener transaction rolls back | Inspect logs, handler code, and transactions |
| Publication disappears after restart | Using an in-memory store or non-persistent database | Configure a persistent provider and durable database |
| Resubmission does not invoke listener | Incompatible listener identifier or event deserialization | Check version, listener target, and serializer |
| Side effects duplicated | Handler is not idempotent under redelivery | Add inbox/unique constraint and test duplicates |
| Registry storage grows unbounded | Completed publication retention is unmanaged | Purge completed records via supported APIs and policy |
| Rollback publisher still has publish log | Log written before transaction rollback | Distinguish publish invocation from commit outcome |

## 28. Project Completion Checklist

- Spring Modulith JPA dependency matches the Spring Boot version.
- Publication registry database schema is provisioned via proper migrations.
- Publisher persists data and emits the event within the same transaction.
- Event contract is an immutable DTO without JPA entities.
- Transactional listener receives the event after commit.
- Registry tracks publications per listener.
- Listener failure leaves the publication in the incomplete state.
- Listener success marks the publication completed.
- Publications survive restarts when using the same persistent database.
- Recovery/resubmission is scoped conditionally and audited.
- Handlers are idempotent to tolerate redelivery.
- Tests cover commit, rollback, failure, restart, and recovery.
- Dashboards track incomplete count, age, completions, and listener failures.
- Retention purges only completed publications via supported APIs.
- Registry is not confused with broker offsets, outbox, inbox, or an event store.

## 29. Extension Exercises

After completing the core flow, try:

1. Add a second listener and prove independent publication completion.
2. Replace the JPA provider with JDBC if appropriate, then compare schema and operations.
3. Evolve an event payload while incomplete publications exist and test compatibility.
4. Inject a failure after the side effect commits but before completion is recorded; prove idempotency.
5. Write a read-only operational command to filter incomplete publications by listener.
6. Add a publication age metric and alert when exceeding SLA.
7. Build a retention job for completed publications according to policy.
8. Create an integration test that restarts `ApplicationContext` against the same database container.

By completing this hands-on exercise, you have an application event flow whose publication state is durably persisted, observable, and recoverable after failures. The core mechanism is that the publisher transaction records the publication alongside business data, listeners execute in separate transactions after commit, and the registry retains incomplete state until listeners succeed. Redelivery can still occur, making idempotency and restart testing mandatory parts of the design.
