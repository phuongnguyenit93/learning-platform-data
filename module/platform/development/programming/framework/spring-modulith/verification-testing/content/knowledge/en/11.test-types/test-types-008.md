# Event-Driven Tests for Asynchronous Communication

> **Chapter:** Test types  
> **Training Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Testing producers, consumers, transaction boundaries, and eventual outcomes of asynchronous communication between Spring Modulith application modules.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **event published**, **listener received event**, and **side effect committed**, and choose the right check for each stage.
2. Write `@ApplicationModuleTest` with `PublishedEvents` to verify event type, payload, and emission conditions of a producer module.
3. Test `@ApplicationModuleListener` executing after commit using an integration test with a database and a bounded wait condition.
4. Explain why `@Transactional` on a test, rollbacks, `@Async`, and commit timing can cause false positives or false negatives.
5. Analyze duplicate events, redelivery, transient failures, ordering, and idempotency, and design tests matching the configured delivery mechanism.
6. Preserve module boundaries via public event APIs and verify dependencies with `ApplicationModules.verify()`.
7. Combine unit tests, module tests, integration tests, and event durability checks into a CI quality gate.

An application module can publish an event so another module reacts on its own without directly calling that module's implementation. This reduces coupling in Spring Modulith, while introducing a testing challenge: **when the producer method returns, the consumer may not have finished its work yet**. Your test suite must know precisely which moment and behavior it is verifying.

## 2. Event Communication Model in Spring Modulith

For example, the `orders` module receives an order placement request and the `shipping` module creates a shipping task upon receiving an `OrderPlaced` event.

~~~mermaid
sequenceDiagram
    participant Client as Test/client
    participant Orders as orders service
    participant DB as Database
    participant Publisher as Event publisher
    participant Listener as shipping listener

    Client->>Orders: place(customerId)
    Orders->>DB: INSERT order inside transaction
    Orders->>Publisher: publish OrderPlaced(orderId)
    Note over Orders,DB: Commit orders transaction
    Orders-->>Client: orderId
    Publisher-->>Listener: process after commit
    Listener->>DB: INSERT shipping task in separate transaction
    Note over Client,Listener: Listener may still be running after producer returns
~~~

Spring Modulith's `@ApplicationModuleListener` pattern supports a transactional listener, typically running **asynchronously and after the event-publishing transaction commits**, with its own processing transaction depending on library version/configuration. Therefore, distinguish these milestones:

| Milestone | What can be observed | What cannot yet be concluded |
| --- | --- | --- |
| Producer calls `publishEvent` | An event of the right type/payload is published | That the transaction committed |
| Producer transaction commits | Producer data is persisted successfully | That the listener has finished running |
| Listener is triggered | Consumer begins processing the event | That the side effect has committed |
| Consumer transaction commits | Side effect is readable in the database | That retry/replay/restart is always reliable |
| Event publication record completes | Registry records progress per active adapter | That external systems always receive exactly once |

**Do not confuse in-process events with external brokers.** The main examples in this lesson use Spring Application Events between modules inside the same JVM. If an application forwards events to Kafka/RabbitMQ, you must also test serialization, routing, broker acknowledgements, consumer groups, and redelivery per that protocol's contract.

### Dependency Direction Between Modules

~~~mermaid
flowchart LR
    O["orders<br/>publish OrderPlaced"] --> E["Event infrastructure"]
    E --> S["shipping<br/>@ApplicationModuleListener"]
    S --> D[("shipping tasks")]
    S -. "references OrderPlaced type<br/>in orders module API" .-> O
~~~

Runtime flow starts from `orders`, yet the **static dependency in Java code** is typically `shipping → orders`, because the listener imports `orders.OrderPlaced`. The `orders` module never has to import `shipping.internal.ShippingListener`. A consumer referencing a public event type is valid as long as it obeys configured dependency constraints.

## 3. Testing Matrix for Event-Driven Systems

Before writing a test, identify the exact question and kind of evidence required.

| Question | Appropriate test | Typical assertion |
| --- | --- | --- |
| Does it publish `OrderPlaced` with the right payload? | `@ApplicationModuleTest` + `PublishedEvents` | Event contains the matching `orderId` |
| Is invalid input rejected before publishing? | Unit/module test | Exception thrown and no corresponding event |
| Does the consumer create a shipping task after commit? | Integration test containing both modules | Eventually `shipping.hasTask(id) == true` |
| Does the consumer receive an event when producer rolls back? | Dedicated transaction/after-commit test | No side effect; verify transaction and delivery mechanism |
| Does event redelivery create duplicate tasks? | Consumer integration/idempotency test | Only one task per `orderId`, no unhandled error |
| Can consumer failures be retried/replayed? | Integration test with durable publication registry | Publication stays pending, then completes once error is resolved |
| Does changing an event schema break consumers? | Contract/serialization test | Payload remains compatible with consumers |
| Does a module illegally reference an `internal` package? | `ApplicationModules.verify()` | Architectural test reports violation |

**Principle:** A test proves only what it observes. `PublishedEvents` shows that an event was published; it does not replace assertions on listener side effects or durable publication persistence.

## 4. Sample Application: orders Publishes Events, shipping Handles Them

The self-contained example below uses Java 17+, Spring Boot 3.x, Spring Data JPA, JUnit 5, and a compatible Spring Modulith version. Illustrative rule: when placing a valid order, `orders` saves the order and publishes `OrderPlaced`; after the order commits, `shipping` creates a shipping task.

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderCommands.java                     # module API
│   ├── OrderPlaced.java                       # public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── shipping/
    ├── ShippingQueries.java                   # module API
    └── internal/
        ├── ShippingEventListener.java
        ├── ShippingQueryService.java
        └── persistence/
            ├── ShippingTask.java
            └── ShippingTaskRepository.java
~~~

### 4.1. Spring Boot Application

**`src/main/java/com/example/shop/ShopApplication.java`**

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

`@EnableAsync` enables asynchronous execution per application configuration. Properties such as executors, concurrency, and exception handling must be governed in real environments. Never infer reliable event delivery merely from enabling async.

### 4.2. API and Event Owned by orders

**`src/main/java/com/example/shop/orders/OrderCommands.java`**

~~~java
package com.example.shop.orders;

public interface OrderCommands {
    long place(String customerId);
}
~~~

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

public record OrderPlaced(long orderId) {}
~~~

Events are immutable data with minimal payloads. A public event should describe **a business event that happened**, without carrying JPA entities, repositories, or lazy-loading objects from the producer module. When adding more fields, assess the impact on consumers and serialization if the event traverses external protocols.

### 4.3. Persistence Owned by orders

**`src/main/java/com/example/shop/orders/internal/persistence/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "sales_orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customerId;

    protected OrderEntity() {}

    public OrderEntity(String customerId) {
        this.customerId = customerId;
    }

    public Long getId() {
        return id;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/persistence/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<OrderEntity, Long> {}
~~~

Even though the entity/repository are declared Java `public` for convenience within the module and framework, they live in an `internal` package and are not public APIs that other modules are permitted to import.

### 4.4. Service Publishing Inside a Transaction

**`src/main/java/com/example/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.example.shop.orders.internal;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.internal.persistence.OrderEntity;
import com.example.shop.orders.internal.persistence.OrderRepository;

@Service
class OrderApplicationService implements OrderCommands {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;

    OrderApplicationService(
            OrderRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Override
    @Transactional
    public long place(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "customerId must not be blank");
        }

        var entity = repository.save(
                new OrderEntity(customerId));

        long id = entity.getId();
        publisher.publishEvent(new OrderPlaced(id));
        return id;
    }
}
~~~

Spring invokes `place(...)` through a transaction proxy, so when the method completes successfully, the transaction is committed according to the transaction manager configuration. The `id` field uses `GenerationType.IDENTITY`; JPA typically executes the insert to obtain the ID, though that **does not replace committing**.

In this example, publishing occurs **inside the order-creation transaction**. After-commit listeners should not process an order whose producer transaction ultimately rolled back. This property must be verified whenever asynchronous communication carries side effects.

### 4.5. Read API of shipping

**`src/main/java/com/example/shop/shipping/ShippingQueries.java`**

~~~java
package com.example.shop.shipping;

public interface ShippingQueries {
    boolean hasTask(long orderId);
}
~~~

E2E/integration tests use this API to observe the end-of-flow outcome rather than needing to know `shipping`'s internal repository.

### 4.6. Entity and Repository Owned by shipping

**`src/main/java/com/example/shop/shipping/internal/persistence/ShippingTask.java`**

~~~java
package com.example.shop.shipping.internal.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "shipping_tasks")
public class ShippingTask {

    @Id
    private Long orderId;

    protected ShippingTask() {}

    public ShippingTask(long orderId) {
        this.orderId = orderId;
    }

    public Long getOrderId() {
        return orderId;
    }
}
~~~

**`src/main/java/com/example/shop/shipping/internal/persistence/ShippingTaskRepository.java`**

~~~java
package com.example.shop.shipping.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ShippingTaskRepository
        extends JpaRepository<ShippingTask, Long> {
}
~~~

Using `orderId` as the primary key expresses the invariant "one task per order" in this example. This prevents the database from storing two rows for the same order, yet **does not by itself make the listener safe against duplicates** when two deliveries happen concurrently. The idempotency testing section analyzes that risk.

### 4.7. Shipping Listener and Query Service

**`src/main/java/com/example/shop/shipping/internal/ShippingEventListener.java`**

~~~java
package com.example.shop.shipping.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.shipping.internal.persistence.ShippingTask;
import com.example.shop.shipping.internal.persistence.ShippingTaskRepository;

@Component
class ShippingEventListener {

    private final ShippingTaskRepository repository;

    ShippingEventListener(ShippingTaskRepository repository) {
        this.repository = repository;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        if (!repository.existsById(event.orderId())) {
            repository.save(new ShippingTask(event.orderId()));
        }
    }
}
~~~

**`src/main/java/com/example/shop/shipping/internal/ShippingQueryService.java`**

~~~java
package com.example.shop.shipping.internal;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.shipping.ShippingQueries;
import com.example.shop.shipping.internal.persistence.ShippingTaskRepository;

@Service
class ShippingQueryService implements ShippingQueries {

    private final ShippingTaskRepository repository;

    ShippingQueryService(ShippingTaskRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional(readOnly = true)
    public boolean hasTask(long orderId) {
        return repository.existsById(orderId);
    }
}
~~~

**Idempotency warning:** `existsById(...)` followed by `save(...)` suffices only to demonstrate a simple flow. If two listeners handle the same event concurrently, both can read "does not exist" before either commits, causing one insert to violate the primary key constraint. Production requires database-level duplicate handling (upsert, unique-violation recovery), proper event replay, and transaction handling. Testing only "task exists" does not prove the listener is safe against duplicate delivery.

## 5. Writing Producer Tests with @ApplicationModuleTest and PublishedEvents

First verify the *producer contract*: calling `OrderCommands.place(...)` must publish an event whose `orderId` matches the created record. Place this test in the `orders` package using the module's real beans.

**`src/test/java/com/example/shop/orders/OrderEventsContractTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-event-test;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderEventsContractTest {

    @Autowired
    OrderCommands orders;

    @Test
    void publishes_order_placed_for_created_order(
            PublishedEvents events) {

        long id = orders.place("CUS-101");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }

    @Test
    void does_not_publish_when_input_is_rejected(
            PublishedEvents events) {

        assertThatThrownBy(() -> orders.place(" "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
~~~

### What Did the Test Prove?

- `@ApplicationModuleTest` initializes a Spring context scoped to the module containing the test; in default mode it focuses on that module.
- `orders` is injected via its public interface; the producer service is not mocked.
- `PublishedEvents` is Spring Modulith's test utility for observing events published during the test.
- Assertions verify the right event type and `orderId` payload produced by a real invocation.
- Invalid input is rejected **before publishing**, so the observed event set is empty in the second test.

**Important limitation:** The first test confirms the event was published; it does not prove `shipping`'s listener exists, was invoked, or committed its consumer transaction. The second test checks only validation occurring before writing, not a rollback occurring after publishing.

If the contract requires **exactly one event** per command, assert the event count using the `PublishedEvents` API in your version. Never infer "exactly one" solely from `anySatisfy(...)`, because that assertion still passes if two events are published and one matches.

### Why Not Use @SpringBootTest for Every Test?

To test purely a producer's event type and payload, a module test has a narrower scope, making it faster and easier to diagnose. Widen the context only when the question concerns **how consumers process events** or when you need databases/brokers/transactions beyond module scope.

## 6. Integration Testing an Asynchronous After-Commit Consumer

To confirm `shipping` receives the event, we need **both modules in the Spring context**, a database, and real service transactions. The test below sits in the root application package, uses `@SpringBootTest`, and observes via `ShippingQueries`.

**`src/test/java/com/example/shop/OrderShippingIntegrationTest.java`**

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;

import com.example.shop.orders.OrderCommands;
import com.example.shop.shipping.ShippingQueries;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:shipping-event-test;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderShippingIntegrationTest {

    @Autowired
    OrderCommands orders;

    @Autowired
    ShippingQueries shipping;

    @Test
    void creates_shipping_task_after_order_commit() {
        long orderId = orders.place("CUS-202");

        await()
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(shipping.hasTask(orderId)).isTrue());
    }
}
~~~

### Why Use Awaitility?

`@ApplicationModuleListener` may process the event on another thread after the producer transaction commits. Calling `shipping.hasTask(orderId)` **immediately after** `orders.place(...)` can return `false` while the consumer has not yet finished writing. Immediate assertions therefore become sensitive to CPU speed, transactions, schedulers, and database timing.

`await().untilAsserted(...)` retries an assertion until it passes or times out. If the side effect does not appear within 10 seconds, the test fails. The 10-second value is an example; CI should pick timeouts based on real runtimes rather than increasing them endlessly to hide bugs.

**Do not use `Thread.sleep(1000)` in place of an observable condition.** A fixed pause can be unnecessarily long on fast machines and too short under CI load.

### Why Not Annotate the Test with @Transactional?

`OrderShippingIntegrationTest` has no `@Transactional`. `orders.place(...)` opens a transaction via proxy, and the service returns after the transaction manager commits. That lets `AFTER_COMMIT` listeners run.

If a test invokes a service directly while opening an outer transaction via `@Transactional`, the service may join the test's transaction, which Spring Test typically rolls back when the test finishes. In that case, after-commit listeners **may not run**, placing the test in the wrong transactional context.

For tests sending HTTP requests to a real server, the client test's transaction and the server's request transaction are completely separate transactions. Never expect `@Transactional` on an HTTP client test to roll back server-side data.

### Scope of This Test

The test verifies the flow producer → event infrastructure → listener → consumer database → query API. It does **not** prove an external broker, email provider, or durable event publication registry works properly; verifying those components requires including them in tests.

## 7. Testing Transaction Rollbacks and AFTER_COMMIT

A common rule is: **do not process order-created events when the order-creation transaction rolls back**. To prove this, you must trigger a real transaction that attempts to write or publish an event and then rolls back.

A controlled way to test this is wrapping the service call in `TransactionTemplate`. When `place(...)` uses default `REQUIRED` propagation, it joins the existing transaction; rolling back the outer transaction prevents the order record from committing.

The following snippet is meant to be **placed inside an integration test** that already injects `OrderCommands`, adding `TransactionTemplate`. It demonstrates rolling back data without claiming to completely prove the absence of an asynchronous side effect on its own.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.support.TransactionTemplate;

// Place inside an integration test with Orders beans and a test database.
@Autowired
TransactionTemplate transactions;

@Test
void outer_transaction_can_rollback_order_creation() {
    long id = transactions.execute(status -> {
        long createdId = orders.place("CUS-ROLLBACK");
        status.setRollbackOnly();
        return createdId;
    });

    assertThat(id).isPositive();

    // Confirming the orders row rolled back requires a query API
    // or a dedicated test repository fixture. Do not infer from the ID.
}
~~~

**What to avoid:** After a transaction rolls back, immediately calling `shipping.hasTask(id)` and asserting `false` is weak evidence that the listener will *never* run. If asynchronous dispatch is delayed, the test could pass before the listener performs an erroneous side effect.

A test of rollback and event delivery should combine:

1. Verifying the producer transaction rolled back via observable persistence state.
2. Confirming the listener is registered for after-commit execution (not falling back to execution outside transactions unless required by contract).
3. Using appropriate event/transaction testing mechanisms to observe the presence or absence of commit-phase invocations/side effects, rather than a single instant negative assertion.
4. If the system uses a registry, checking publication state according to the active adapter's semantics.

For events that **must never occur on rollback**, another design is testing the publisher component with `PublishedEvents` and checking service rules, then writing a dedicated integration test confirming side effects appear only on real commits. Remember that `PublishedEvents` can observe events **published before a rollback**; that does not mean consumers processed them.

## 8. Testing Duplicate Delivery and Idempotency

Event-driven systems must account for an event being processed multiple times due to retries, redelivery, or concurrency. **Exactly-once side effects** are a property that must be designed and verified at the consumer/data layer—never inferred from the `publishEvent` API.

In our example:

~~~text
Event OrderPlaced(42) attempt 1 → shipping_tasks(order_id=42)
Event OrderPlaced(42) attempt 2 → ?
~~~

Desired contract: after one or more deliveries of the same event, only **one** shipping task exists for order 42.

### Recommended Test Cases

| Scenario | Expected result |
| --- | --- |
| Processing a new event | Exactly one task created |
| Redelivering an event after prior success | No second task added; handled per retry policy |
| Two listeners handling the same event nearly concurrently | No two rows created; duplicate exception handled gracefully |
| Consumer fails mid-way and receives redelivery | Side effects are not duplicated |
| Events with same `orderId` but differing data | Clear conflict/version handling rule applies |

For **sequential** processing, you can feed an `OrderPlaced` event to the consumer after the task already exists to confirm state remains unchanged. For `@ApplicationModuleListener` listeners, manual publishing from a test must occur **inside a committed transaction** (e.g., via `TransactionTemplate`); publishing outside a transaction may not trigger transactional listeners by default.

**Race condition scenario:**

~~~text
Listener A: existsById(42) -> false
Listener B: existsById(42) -> false
Listener A: INSERT(42) -> commit
Listener B: INSERT(42) -> unique constraint violation
~~~

A primary key constraint protects the database from two duplicate rows, yet one invocation can still fail and trigger unnecessary retries. In production, implement idempotent insert/upsert or handle duplicate exceptions at the right transaction level, paired with a way to recognize already-processed state. Tests must verify **recovery behavior**, not just database row counts.

### Do Not Call Listener Methods Directly to Simulate All Async Properties

You can unit test event-handling logic by instantiating the Java handler directly. However, calling `listener.on(event)` directly bypasses Spring's event infrastructure, skips annotation proxy/transaction semantics, and does not test asynchronous dispatch. Keep **consumer logic unit tests** clearly separate from **event delivery integration tests**.

## 9. Testing Failures, Retries, and the Event Publication Registry

When a consumer fails transiently, the system must decide whether to retry, when to retry, how many attempts to make, and how to avoid duplicate side effects. Spring Modulith provides an **Event Publication Registry** and adapters to record pending/completed publications; actual persistence, resubmission, or retry capabilities depend on the chosen registry module/adapter and version configuration.

### Illustrative Failure Scenario

~~~mermaid
flowchart TD
    A["orders publishes OrderPlaced"] --> C["orders transaction commits"]
    C --> D["shipping listener"]
    D --> E{"Consumer succeeds?"}
    E -- "Yes" --> F["Write task and complete publication"]
    E -- "No" --> G["Record failure / incomplete publication"]
    G --> H["Retry or resubmit<br/>per system config"]
    H --> D
~~~

This diagram shows the **goal of a system with configured registry/retry**, not a claim that Spring automatically retries indefinitely in every application. Without a durable registry or resubmission mechanism, a consumer failure may require manual intervention or result in lost events.

### Valuable Reliability Tests

1. Configure the **same type of publication registry adapter** used in production when proving durability.
2. Inject a controlled failure in a consumer dependency, such as a fake outbound port that fails once.
3. Publish the event from the producer transaction and let the transaction actually commit.
4. Observe publication state when the listener fails, using the API/schema and semantics of the chosen adapter.
5. Clear the failure or trigger resubmission via the supported mechanism.
6. Confirm the consumer performs the side effect exactly once and the publication is marked completed per contract.
7. If restart survival is required, test restarting against **the same durable storage** rather than keeping events only in one JVM's memory.

At the lesson level, do not hardcode registry table names or control APIs across all versions. In implementation, verify the exact module dependencies and configuration of the Spring Modulith version your project uses.

### Distinguishing Concepts

| Concept | Test question |
| --- | --- |
| At-most-once | Does it avoid duplicate processing when retries are skipped? What happens if an event is lost? |
| At-least-once | On failure, can events be redelivered and does the consumer tolerate duplicates? |
| Exactly-once side effect | Does business data see only one effect even when an event is reprocessed? |
| Durable publication | Do publications survive restarts or connection drops? |
| Event ordering | Is required ordering preserved per aggregate/key? |
| Replay/backfill | When replaying historical events, how does the consumer handle/version them? |

In practice, **at-least-once + idempotent consumer** is usually a far more achievable goal than assuming every step in a distributed system provides exactly-once delivery.

## 10. Testing Event Ordering and Payload Compatibility

When multiple events relate to the same aggregate, processing order can matter. For example:

~~~text
OrderPlaced(42)
OrderCancelled(42)
~~~

If a consumer processes `OrderCancelled` before `OrderPlaced` due to parallelism or broker partitioning, side effects can break when code assumes events always arrive in order.

### Contract Decisions to Clarify

- Must the consumer tolerate out-of-order events, or does infrastructure guarantee ordering by `orderId`?
- Is there a sequence number or aggregate version to detect stale events?
- When encountering stale/duplicate events, does the consumer ignore, defer, or compensate?
- How will changing fields on an event record impact Java callers and serializers?

A versioned event can be modeled as:

~~~java
package com.example.shop.orders;

public record OrderStatusChanged(
        long orderId,
        long aggregateVersion,
        String status
) {}
~~~

This is an **extended contract example**, not a replacement for `OrderPlaced` in earlier code. Tests must verify the chosen application policy—for instance, a version lower than the already-applied version must not overwrite newer state, and incompatible event schemas must have an explicit translation or rejection mechanism.

When events stay inside the same JVM as Java objects, test compilation and Java contracts guard against many type changes. When serialized to JSON/Avro/Protobuf or an external broker, add schema compatibility tests and consumer contract tests; a module test using `PublishedEvents` does not check wire formats.

## 11. Organizing Tests with Real Databases and Testcontainers

Earlier tests used H2 to minimize setup. However, when events interact with transactions, unique constraints, locking, isolation levels, or native SQL, H2 can differ from production PostgreSQL/MySQL/Oracle.

You can add an integration test using PostgreSQL Testcontainers (with Spring Boot `@ServiceConnection` support):

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrderShippingPostgresTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> database =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void processes_event_with_postgres_transactions() {
        // Inject OrderCommands and ShippingQueries,
        // call orders.place(...), then await shipping.hasTask(id).
    }
}
~~~

Using this skeleton requires `spring-boot-testcontainers`, Testcontainers Jupiter/PostgreSQL, a JDBC driver, and a container runtime. It illustrates only **container configuration**; actual end-to-end event assertions should follow Section 6.

### Schema and Migration Notes

- If production uses Flyway/Liquibase, critical integration tests should run matching migrations.
- Do not leave a hardcoded H2 URL in a Testcontainers test; otherwise the datasource may connect to the wrong target.
- Each test must create its own data and use IDs generated during the test; never assume "the first record has ID 1."
- With async processing, tests must avoid global mutable data or order dependencies.
- Running multiple tests concurrently against a shared database requires isolation strategies to prevent interference and unwanted locks.

**Test fidelity** improves when the database matches production, yet a single-JVM test still does not cover restarts, networking, external brokers, or third-party email/payment providers unless those components are present in the test environment.

## 12. Preserving Architectural Boundaries in Event-Driven Modules

Choosing event-driven communication does not exempt modules from Spring Modulith's dependency rules. Listener `shipping.internal.ShippingEventListener` is permitted to import `orders.OrderPlaced` from the public API, but must not import `orders.internal.persistence.OrderEntity`.

Invalid example:

~~~java
// Inside module shipping: importing orders's internal implementation.
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

Even if `OrderEntity` has the Java `public` modifier, the class lies outside the `orders` module's default API. Architecture verification catches this violation.

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void module_dependencies_respect_boundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` verifies the module model along with rules such as dependency cycles, module API access, and declared dependency whitelists. It does **not** prove events are delivered or listeners finish running. Hence you always need both architectural tests and behavioral event tests.

### Thinking About allowedDependencies

If `shipping` may use only `orders`'s API, you can enforce that policy with `@ApplicationModule(allowedDependencies = "orders")` in `shipping/package-info.java`:

~~~java
@ApplicationModule(allowedDependencies = "orders")
package com.example.shop.shipping;

import org.springframework.modulith.ApplicationModule;
~~~

Declare this whitelist only when it matches the real architecture. It does not create listeners, improve event reliability, or replace after-commit testing.

## 13. Bugs and Anti-Patterns When Testing Async Communication

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Producer test passes yet shipping has no task | `PublishedEvents` observes publishing only; consumer may not be bootstrapped | Run an integration test including the consumer and observe side effects |
| Flaky failures on immediate assertion | Async listener hasn't finished yet | Use Awaitility or a bounded wait condition |
| No listener invocation in rollback test | `@Transactional` test rolls back while listener waits for AFTER_COMMIT | Ensure tests needing commits actually commit |
| `@TransactionalEventListener` doesn't fire outside transactions | By default there is no transaction commit to trigger it | Publish inside a transaction or intentionally configure another phase |
| Tests using long `Thread.sleep` remain flaky | Time-guessed synchronization | Wait on an observable condition with a bounded timeout |
| Duplicate tasks written on replay | Consumer is not idempotent | Unique key, upsert/duplicate handling, and replay tests |
| No duplicate tasks yet listener errors repeatedly | Concurrent duplicate insert hits constraint unhandled | Handle unique violations properly and test concurrency |
| No retries occur even though event published | No suitable registry/resubmission configured | Verify real adapter and retry policy |
| Broker delivery fails while module test passes | Test used only in-process events | Add broker contract/integration tests |
| Module events work yet `verify()` fails | Consumer depends on internal implementation | Fix imports to use public APIs and dependency rules |

Do not apply the same fix to every failure. On timeouts, check publisher logs, transaction commits, listener exceptions, database state, and the event publication registry (if configured). A timeout assertion is only an **end-of-flow symptom**, not the exact root cause.

## 14. Integrating Event-Driven Tests into a CI Quality Gate

A Spring Modulith application needs layered tests to catch logic bugs, integration failures, and broken architectural boundaries:

~~~mermaid
flowchart LR
    PR["Pull request"] --> U["Unit & slice tests"]
    U --> A["ApplicationModules.verify()"]
    A --> P["Publisher module tests"]
    P --> C["Consumer integration tests"]
    C --> R["Retry/idempotency tests"]
    R --> G{"Mandatory gates pass?"}
    G -- "Yes" --> Merge["Merge"]
    G -- "No" --> Fix["Fix errors"]
~~~

| Test group | Scope | When to run |
| --- | --- | --- |
| Unit tests for event/consumer logic | Pure Java, fake dependencies | Every PR |
| Producer module tests with `PublishedEvents` | Producer module, payload, and validation | Every PR |
| Architecture verification | Dependencies and package boundaries | Every PR, mandatory |
| Consumer integration tests | Producer + consumer + transactions/DB | Every PR for critical flows |
| Schema/contract tests | Public payloads and wire format if applicable | On event contract changes, ideally every PR |
| Duplicate/rollback/retry tests | Event reliability and registry/broker adapters | Container/infra CI; pre-merge or risk-based |
| E2E through HTTP entry points | Request → event → observable outcome | Critical business flows |

### Test Configuration and Dependencies

With Gradle Kotlin DSL in a project managing compatible versions:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.springframework.modulith:spring-modulith-starter-core")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
    testRuntimeOnly("com.h2database:h2")

    // If your project's starter-test version does not bring Awaitility:
    // testImplementation("org.awaitility:awaitility")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is a minimal dependency example with H2; it does **not** automatically enable a durable publication registry. If your project needs registry-backed retry/resubmission, add the registry adapter and corresponding schema/configuration. For Testcontainers, add dependencies per Section 11.

When CI splits unit/module/integration tests into separate suites, configure discovery and execution carefully so event or architecture tests are never skipped. Keep enough logs to trace `orderId` and consumer threads/transactions on failures, and isolate test data per test so results remain reproducible.

## 15. Hands-On Exercises

### Exercise A — Verifying the Publisher Contract

Complete `OrderEventsContractTest`:

1. Create a valid order and verify an `OrderPlaced` with the matching `orderId`.
2. Create an order with a blank `customerId` and verify an exception with no event emitted.
3. Enforce a policy of **exactly one event** per order; write an event-count assertion fitting your version's API.
4. Temporarily remove `publisher.publishEvent(...)` and confirm the test fails.

**Pass criteria:** The test fails when the producer forgets to publish or emits the wrong ID payload.

### Exercise B — Testing the Asynchronous Consumer

Use `OrderShippingIntegrationTest` with H2 or PostgreSQL Testcontainers. Create an order, then await `shipping.hasTask(orderId)`. Temporarily remove `@ApplicationModuleListener` to observe the test time out, then restore the annotation. Explain why an immediate assertion right after `place(...)` is unreliable.

### Exercise C — Rollback Before Commit

Create an outer transaction via `TransactionTemplate`, invoke the order-creation command, and roll back. Verify the producer record is not committed, then design a strategy to test that the after-commit listener creates no erroneous side effects. Explain why `PublishedEvents` can record an event before rollback and why an immediate `hasTask(id) == false` is insufficient proof.

### Exercise D — Idempotency and Replay

Use the same `orderId` to trigger the consumer twice across committed transactions. Verify only one shipping task remains and no unhandled error occurs. Add a concurrent two-invocation scenario; update the code to handle unique constraints/idempotent upserts reliably.

### Exercise E — Retries and the Registry

Simulate a consumer dependency failing on its first attempt. If the application configures a durable event publication registry, inspect the pending publication status, then clear the failure and use your version's resubmission mechanism. Verify the final side effect happens once. If no registry is configured, explain which guarantees remain untested.

### Exercise F — Architectural Boundaries

Run `ApplicationModules.of(ShopApplication.class).verify()`. Try adding an import from `shipping` to `orders.internal.persistence.OrderEntity` on a practice branch and confirm the architecture test fails; fix it using the public `OrderPlaced` event.

### Self-Assessment Questions

1. What is the difference between **publish succeeded**, **consumer invoked**, and **side effect committed**?
2. Why can a `@Transactional` test rollback prevent an after-commit listener from running?
3. Does `PublishedEvents` prove the consumer finished processing?
4. Why is a primary key on `orderId` not enough to prove a handler is safe under concurrent duplicate delivery?
5. Does `@ApplicationModuleListener` automatically guarantee durable event replay across restarts under every configuration?
6. When should you use H2 versus a production-like database/broker?
7. Why do passing event integration tests still require `ApplicationModules.verify()`?

## 16. Key Takeaways

**Event-driven tests for asynchronous communication** must verify each meaningful stage: the producer emits the right event, the transaction commits, the consumer receives and processes it, and the final side effect is observable. In Spring Modulith, `@ApplicationModuleTest` with `PublishedEvents` fits the **producer contract**; integration tests including both modules, a database, and a bounded wait condition fit **after-commit consumers**.

When high reliability is required, add tests for rollbacks, duplicate deliveries, idempotency, retries, and a durable publication registry with realistic infrastructure. Keep events in the module's public API and run `ApplicationModules.verify()` to protect dependency boundaries. Combine these test layers in a **CI quality gate** to block invalid dependencies, catch regressions, and mitigate asynchronous processing risks.
