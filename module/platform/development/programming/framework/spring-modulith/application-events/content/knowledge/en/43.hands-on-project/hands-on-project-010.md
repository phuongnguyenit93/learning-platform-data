# Writing Module Tests

Module tests in Spring Modulith let you test an application module as a unit with clear boundaries: the module's public API behaves correctly, listeners handle events accurately, and the module does not depend on internal packages of other modules. Instead of running only an integration test that boots the entire application, you can bootstrap just the module under test along with its required dependencies.

This hands-on exercise builds a test suite for a store application with two modules: `orders` and `inventory`. The Orders module confirms an order and publishes `OrderConfirmed`; the Inventory module listens asynchronously to update an inventory projection. We will test module structure, publisher behavior, post-commit listener execution, duplicate handling, and common failure scenarios.

## 1. Objectives and Scope

Upon completion, the test suite should prove:

- Spring Modulith accurately detects the application's modules.
- Modules depend only on exposed APIs and do not access unauthorized internal packages.
- Orders' use case emits the expected event when an order is confirmed.
- Inventory's listener processes the event after the source transaction commits.
- Tests await asynchronous results using bounded-timeout conditions rather than `Thread.sleep`.
- Reprocessed events do not create duplicate business side effects.
- Tests isolate modules, fixtures, and data so they run reliably.

The scope covers module testing and application event flows within the same Spring Modulith application. If events are externalized to Kafka or another broker, add separate integration tests for the adapter and consumer; module tests do not by themselves prove production broker behavior.

## 2. Preparing the Project Structure

Suppose the application has root package `com.acme.shop` with direct modules beneath it:

~~~text
com.acme.shop
  ShopApplication.java
  orders
    OrderManagement.java
    OrderConfirmed.java
    internal
      Order.java
      OrderRepository.java
      OrderManagementImpl.java
  inventory
    InventoryQuery.java
    internal
      InventoryProjection.java
      InventoryProjectionRepository.java
      OrderConfirmedListener.java
~~~

Spring Modulith infers modules from packages directly under the application package. In this example, `orders` and `inventory` are two modules. Implementations inside `internal` are not APIs for other modules to consume.

Place tests in the corresponding module packages so `@ApplicationModuleTest` identifies the right module to bootstrap:

~~~text
src/test/java/com/acme/shop
  ModularityTests.java
  orders
    OrderModuleTests.java
  inventory
    InventoryModuleTests.java
~~~

Tests use Spring Modulith test support, JUnit Jupiter, AssertJ, and Awaitility. Manage the Spring Modulith version through the BOM matching the application so all artifacts share the same version.

Maven dependency example:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

With Gradle, use the corresponding test artifact in `testImplementation`. Do not mix different Spring Modulith versions between runtime and tests.

## 3. Designing the Event Contract Used in Tests

The event must describe a business fact and be independent of JPA entities. Use an immutable record with the identifiers and data consumers need:

~~~java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt,
        BigDecimal totalAmount,
        String currency) {
}
~~~

The payload has `eventId` for idempotency, `orderId` to identify the aggregate, and `aggregateVersion` if consumers need to detect stale or out-of-order events. The `totalAmount` and `currency` snapshot reflects values at confirmation time; if consumers only need current state, a public query API can be used instead of adding extra fields to the event.

The Orders module exposes this event type as part of its contract. The Inventory module depends on the public event contract and does not import Orders' internal entities or repositories.

## 4. Verifying Module Structure First

Before testing runtime behavior, create an architecture test to verify module structure:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` checks structural rules recognized by Spring Modulith, including inter-module dependencies and configured boundary violations. This test does not need to boot a Spring `ApplicationContext`, so it is fast and suitable to run on every build.

If the test fails, read the failure message to identify which module accesses an internal package or introduces a disallowed dependency. Fix the dependency via a public API or adjust module boundaries intentionally; do not suppress errors just to turn the build green.

## 5. Writing a Module Test for Orders

`@ApplicationModuleTest` bootstraps the module containing the test class. Place `OrderModuleTests` in package `com.acme.shop.orders` to test the Orders module.

~~~java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
@Import(OrderModuleTestConfiguration.class)
class OrderModuleTests {

    @Autowired OrderManagement orders;
    @Autowired OrderTestFixture fixture;
    @Autowired Scenario scenario;

    @Test
    void publishesOrderConfirmedWhenOrderIsConfirmed() {
        UUID orderId = fixture.persistDraftOrder();

        scenario.stimulate(() -> orders.confirm(orderId))
                .andWaitForEventOfType(OrderConfirmed.class)
                .toArrive()
                .matching(event -> event.orderId().equals(orderId));
    }
}
~~~

`OrderTestFixture` is a helper in the module's test sources responsible for creating valid order data. It may use factories/domain fixtures or internal repositories inside the Orders module's own tests. Do not put that fixture into the production API.

Register the helper with test configuration so Spring can inject it:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

import com.acme.shop.orders.internal.OrderRepository;

@TestConfiguration
class OrderModuleTestConfiguration {

    @Bean
    OrderTestFixture orderTestFixture(OrderRepository orders) {
        return new OrderTestFixture(orders);
    }
}
~~~

`Scenario` stimulates the action and waits for an event of the expected type to arrive. The `matching` predicate binds the assertion to the current test's `orderId`, avoiding false matches from events emitted by other tests or seed data.

The test above verifies that the publisher emits the event. It does not prove that the Inventory listener completed updating its projection; that part is verified in Inventory's module tests.

## 6. Writing the Listener in the Inventory Module

The Inventory module receives the event and updates its own projection. The listener should be thin, passing event data into the module's service:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final InventoryProjectionService projection;

    OrderConfirmedListener(InventoryProjectionService projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projection.apply(event);
    }
}
~~~

`@ApplicationModuleListener` is used for asynchronous event processing under Spring Modulith's listener mechanism, tied to the event's transaction boundary. Under standard configuration, the listener triggers after the publishing transaction commits, and listener processing runs in its own transaction per annotation semantics. Keep your application's executor and transaction manager configuration aligned during testing.

`InventoryProjectionService` belongs to the Inventory module, where idempotency and projection update logic reside. The Orders module does not need to know this listener exists.

## 7. Module Test for an Asynchronous Listener

Listener tests should live in package `com.acme.shop.inventory`. Use `TransactionTemplate` to publish the event inside a real transaction; the transaction commits when `executeWithoutResult` completes. Then Awaitility waits for the projection to update:

~~~java
package com.acme.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.support.TransactionTemplate;

import com.acme.shop.orders.OrderConfirmed;

@ApplicationModuleTest
class InventoryModuleTests {

    @Autowired ApplicationEventPublisher events;
    @Autowired TransactionTemplate transactions;
    @Autowired InventoryProjectionRepository projections;

    @Test
    void updatesProjectionAfterEventTransactionCommits() {
        UUID orderId = UUID.randomUUID();
        OrderConfirmed event = new OrderConfirmed(
                UUID.randomUUID(),
                orderId,
                3L,
                Instant.now(),
                new BigDecimal("125.00"),
                "USD");

        transactions.executeWithoutResult(status ->
                events.publishEvent(event));

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() -> {
            var projection = projections.findByOrderId(orderId);
            assertThat(projection).isPresent();
            assertThat(projection.orElseThrow().aggregateVersion())
                    .isEqualTo(3L);
            assertThat(projection.orElseThrow().totalAmount())
                    .isEqualByComparingTo("125.00");
        });
    }
}
~~~

`InventoryProjectionRepository` and `findByOrderId` are example APIs for the read model in the Inventory module. Adapt them to your project's actual repositories. The test awaits target state, not merely that the listener method was invoked.

Do not place `@Transactional` on this test class or test method if doing so keeps an outer transaction open until the end of the test. Post-commit listeners will not run while the source transaction remains uncommitted. Use the use case's transaction or `TransactionTemplate` to control commit timing.

## 8. Distinguishing Event Emission from Listener Completion

An asynchronous flow has several distinct milestones:

~~~mermaid
sequenceDiagram
    participant T as Module test
    participant O as Orders
    participant DB as Database
    participant E as Event bus
    participant I as Inventory listener
    T->>O: confirm(orderId)
    O->>DB: Update order
    DB-->>O: Commit
    O->>E: Publish OrderConfirmed
    O-->>T: Return
    E-->>I: Deliver asynchronously
    I->>DB: Update projection
    DB-->>I: Commit
    T->>DB: Await projection condition
~~~

Publisher tests wait for the event to appear. Listener tests wait for the projection to change. When the goal is end-to-end verification, the test must await the final business state tied to the scenario's event/order ID.

Do not treat `Scenario` observing an emitted event as proof that every listener finished. Likewise, do not treat completion of an externalization listener's publication as proof that a broker consumer has processed the message.

## 9. Testing Idempotency Under Duplicate Delivery

Retries or resubmissions can deliver the same event multiple times. The Inventory module must ensure the same `eventId` does not apply business updates twice.

The service can record processed events in the same transaction as the projection:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class InventoryProjectionService {

    private final ProcessedEventRepository processedEvents;
    private final InventoryProjectionRepository projections;

    @Transactional
    public void apply(OrderConfirmed event) {
        if (processedEvents.existsById(event.eventId())) {
            return;
        }

        projections.applySnapshot(
                event.orderId(),
                event.aggregateVersion(),
                event.totalAmount(),
                event.currency());

        processedEvents.save(new ProcessedEvent(event.eventId()));
    }
}
~~~

To test this, publish the same event twice in two committed transactions, wait for the projection update, and assert only one processed marker exists for that event ID. In the database, enforce a unique constraint on `processed_event.event_id`; check-then-insert without an atomic constraint suffers race conditions when two listeners run concurrently.

For remote side effects such as calling a shipping API, a database transaction cannot roll back a request already executed by the target system. Pass a stable idempotency key to the target API or query status before resending.

## 10. Testing Source Transaction Rollback

Post-commit event listeners must not run when the publishing transaction rolls back. You can use `TransactionTemplate` to mark rollback:

~~~java
transactions.executeWithoutResult(status -> {
    events.publishEvent(event);
    status.setRollbackOnly();
});
~~~

In a complete test, use a probe or dedicated projection to verify no processing outcome was recorded after rollback. The negative condition needs a finite observation window sufficient for the test executor; if high determinism is required, inspect both transaction status and publications using appropriate test hooks instead of merely sleeping for an arbitrary duration.

This test catches publishing outside the intended transaction or listeners configured with the wrong phase. It does not replace testing the use case's real business transaction.

## 11. Isolating Modules and Managing Test Dependencies

Module tests are designed to bootstrap only the necessary module. When a test requires a dependent module, choose the appropriate bootstrap mode provided by your Spring Modulith version's API; keep scope minimal so tests reflect module boundaries.

For external dependencies such as HTTP clients, email gateways, or brokers:

- Replace them with deterministic test adapters or fakes.
- Mock only ports actually owned by the module; avoid deeply mocking arbitrary internal implementations.
- Use Testcontainers or dedicated integration environments when testing real databases or brokers.
- Never call production systems or external networks in standard module tests.

If a test fails to start because of a bean from another module, check whether the module has a valid declared dependency. Do not widen the context to the entire application just to mask an undeclared dependency.

## 12. Test Data and Parallel Execution

An event listener may continue running after a test method returns if the test exits early. To prevent cross-test contamination:

- Generate a unique UUID per test.
- Query projections only by the test's `orderId`.
- Wait for listeners to finish before deleting fixtures.
- Use repositories or thread-safe structures to observe results.
- Reset fake dependencies when contexts are shared.
- Avoid shared static fields or singleton counters across parallel tests without isolation.

Fixtures should create minimal valid data and make initial state explicit. Avoid one large shared dataset that makes tests order-dependent.

## 13. Recommended Module Test Matrix

| Test | Module | What It Proves |
| --- | --- | --- |
| `ModularityTests` | Whole application | Module structure and dependency rules are valid |
| `publishesOrderConfirmed...` | Orders | Order confirmation use case emits the expected event |
| `updatesProjection...` | Inventory | Listener processes the event after commit |
| `ignoresDuplicateEvent...` | Inventory | Same event ID creates no duplicate side effects |
| `doesNotHandleRolledBackEvent...` | Inventory | Transaction rollback does not trigger post-commit handling |
| `handlesInvalidEvent...` | Inventory | Data errors are classified and clearly observable |

Do not cram everything into a single test class. Splitting tests by module identifies which module owns each behavior and makes failures easier to pinpoint.

## 14. Common Pitfalls When Writing Module Tests

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Bean from another module not found | Test bootstraps module in isolation or dependency not exposed | Check module APIs and pick the appropriate bootstrap mode |
| Event never reaches listener | Transaction not committed or listener not registered | Check transaction boundaries and package/module scanning |
| Flaky pass/fail tests | Querying projection immediately after publish or fixed sleep | Wait on conditions using Awaitility with a timeout |
| Listener runs but assertions fail | Test matches the wrong event or uses shared data | Filter by unique event ID/order ID |
| `LazyInitializationException` | Event carries entity/proxy and listener accesses lazy association | Switch to immutable event DTOs |
| Duplicated side effects | Listener is not idempotent on retry | Use event IDs, unique constraints, and idempotency keys |
| Heavy test context | Bootstrapping the full application for every test | Use `@ApplicationModuleTest` per module |

## 15. Project Acceptance Criteria

The exercise is complete when:

1. The architecture test verifies the module structure.
2. Tests in the Orders package bootstrap the module and verify emitted events.
3. Tests in the Inventory package bootstrap the module and verify the listener updates projections after commit.
4. Asynchronous tests use Awaitility or `Scenario` with finite timeouts.
5. Duplicate-event tests prove idempotency.
6. Rollback tests verify post-commit listeners do not process events from rolled-back transactions.
7. Tests do not depend on execution order or shared IDs.
8. External dependencies are replaced with fakes/test adapters or controlled integration environments.
9. Test failures identify the failing module, event, and condition.

## 16. Extending Beyond Module Tests

Once module tests are stable, extend as needed:

- Use a production-like persistence adapter to test the Event Publication Registry persisting and recovering incomplete publications.
- Test serializers and contract versions with sample payloads.
- Use a broker container to test externalization, retry topics, and DLTs.
- Verify module documentation and module boundaries with structural checks.
- Measure bootstrap duration and wait times to keep the suite fast.

Broker, persistence recovery, and end-to-end tests can live in a separate integration tier. Do not make module tests depend on heavy infrastructure when the goal is verifying module contracts and behavior.

## Conclusion

Write Spring Modulith module tests by verifying structure first, then bootstrapping individual modules with `@ApplicationModuleTest`. Use `Scenario` to verify that publishers emit events and Awaitility to await asynchronous listener outcomes. Publish events inside committed transactions when testing post-commit listeners; test idempotency, rollbacks, and data isolation so tests reflect how events behave in production. A module-aligned test suite protects architectural boundaries and makes changes in publishers or listeners easy to detect and pinpoint.
