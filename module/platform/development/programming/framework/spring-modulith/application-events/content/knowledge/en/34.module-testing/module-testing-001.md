# ApplicationModuleTest

`@ApplicationModuleTest` is Spring Modulith's testing annotation used to bootstrap a Spring application context scoped to a single application module. Instead of always starting the entire application like a typical integration test, the test can focus on the module under test and include only the required dependent modules in the context.

For applications using application events, this testing approach helps verify that a module publishes the right events when business logic runs, that listeners within the module react properly, and that dependencies between modules are clearly declared. Spring Modulith also provides `Scenario` for testing event flows, including waiting for events to be published and verifying the outcomes of asynchronous listeners.

## 1. Why test by module?

A Spring Modulith application typically has multiple business modules. Each module owns part of the model and behavior, while still communicating with other modules through application events. If every test boots the full application context, the test suite can start slowly, depend on extensive configuration, and make it hard to pinpoint which module caused a failure.

Module-level testing helps:

- Boot the exact scope of components belonging to the module under test.
- Detect unexpected module dependencies when the context fails to start in isolation.
- Test module use cases and listeners in a realistic Spring environment.
- Keep tests focused on inter-module contracts rather than internal implementation details of other modules.
- Reduce startup overhead compared to always loading the entire application, depending on configuration and dependency count.

For example, the `orders` module publishes `OrderPlaced`. The `inventory` module receives the event to reserve stock, while the `notifications` module sends a confirmation. Tests for the `orders` module should verify that the order-placement use case publishes the expected event. Tests for the `inventory` module should verify that its listener handles `OrderPlaced` properly. Each module tests the responsibility it owns.

## 2. How does `@ApplicationModuleTest` work?

`@ApplicationModuleTest` is Spring Modulith's integration testing annotation. It identifies the module containing the test class and bootstraps a context scoped to that module. The test class is usually placed in the package of the module to be tested so that Spring Modulith can resolve the target module.

Example package structure:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── Order.java
│   └── OrderModuleIntegrationTests.java
├── inventory
│   ├── InventoryManagement.java
│   └── InventoryModuleIntegrationTests.java
└── notifications
    └── NotificationModuleIntegrationTests.java
```

A test for the `orders` module can be declared as:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

@ApplicationModuleTest
class OrderModuleIntegrationTests {

    @Autowired
    OrderManagement orders;

    @Test
    void createsAnOrder() {
        // Execute the use case through the module's public API.
    }
}
```

The test runs with a Spring context restricted to the `orders` module and the selected bootstrap mode. `OrderManagement` represents the module's application API; tests should interact through this API rather than instantiating internal classes directly when the goal is module integration testing.

To use the annotation, the project needs the corresponding Spring Modulith test support, typically the `spring-modulith-starter-test` dependency matching the Spring Boot/Spring Modulith version line in use. Do not mix Spring Modulith artifacts of different versions in the same test runtime.

## 3. Bootstrap modes

`@ApplicationModuleTest` supports bootstrap modes to adjust the scope of modules included in the application context. The three commonly used modes are:

| Mode | Scope | When to use |
| --- | --- | --- |
| `STANDALONE` | Only the module under test. | To verify the module can work with dependencies replaced or configured in the test. |
| `DIRECT_DEPENDENCIES` | The module under test and the modules it directly depends on. | To test the module along with the direct collaborator modules required for a use case. |
| `ALL_DEPENDENCIES` | The module under test and all transitive dependencies. | To test a flow that requires multiple actual dependent modules. |

The default mode is `STANDALONE`. You can explicitly specify a mode:

```java
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrderModuleIntegrationTests {
}
```

Choose the smallest scope that still verifies the required behavior. If a test only needs to verify logic within the `orders` module, `STANDALONE` helps surface external module dependencies. If a use case requires other modules to actually participate, `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` may be more appropriate.

Avoid switching all tests to `ALL_DEPENDENCIES` just to make the context start successfully. Doing so can hide overly broad module dependencies. When a test only passes in a broader mode, treat that as a signal to re-examine module boundaries or add appropriate test doubles.

## 4. Testing the module's public API

A module should expose a clear enough application API for callers and tests to interact with. Module tests should invoke this API to verify behavior rather than accessing internal repositories or services directly.

Example order-placement use case:

```java
import java.util.UUID;

public interface OrderManagement {
    UUID placeOrder(PlaceOrder command);
}
```

A test can call the API and verify the business result:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleIntegrationTests {

    @Autowired
    OrderManagement orders;

    @Test
    void placesAnOrder() {
        UUID orderId = orders.placeOrder(new PlaceOrder(/* test data */));

        assertThat(orderId).isNotNull();
    }
}
```

`PlaceOrder` should be constructed with valid data according to the application's model. The test focuses on observable outcomes through the module API so that internal implementations can evolve without rewriting tests for individual internal classes.

If persistence needs to be checked, a repository or query API can be injected in the test when necessary to verify the outcome. However, module behavior tests should prioritize the business API and leave storage-detail checks to dedicated persistence tests.

## 5. Testing application events with `Scenario`

Spring Modulith provides `Scenario` in its test support for testing event-driven interactions. This API helps trigger an action or publish an event, wait for expected events, and verify the observed events.

Example where the `orders` module publishes `OrderPlaced` upon creating an order:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderEventTests {

    @Autowired
    OrderManagement orders;

    @Autowired
    Scenario scenario;

    @Test
    void publishesOrderPlacedAfterCreatingAnOrder() {
        scenario.stimulate(() -> orders.placeOrder(new PlaceOrder(/* test data */)))
                .andWaitForEventOfType(OrderPlaced.class)
                .toArriveAndVerify(event ->
                        assertThat(event.orderId()).isNotNull());
    }
}
```

`stimulate(...)` executes the action that triggers the business flow. `andWaitForEventOfType(...)` waits for an event of the expected type to be published; `toArriveAndVerify(...)` runs assertions on the received event. This approach works well with asynchronous listeners because the test waits on the event rather than guessing completion timing with a fixed `sleep`.

If you only want to test how a listener reacts to an input event, you can publish the event directly in the scenario:

```java
@Test
void reactsToOrderPlaced() {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPlaced(/* eventId, orderId, occurredAt */))
            .andWaitForEventOfType(InventoryReserved.class)
            .toArriveAndVerify(event ->
                    assertThat(event.orderId()).isEqualTo(orderId));
}
```

This is an illustrative example; the event constructor or factory must match the actual event DTO. Tests should verify behavior via resulting events or publicly observable state, without relying on unguaranteed internal execution order.

## 6. Testing receiving module listeners

A receiving module should have dedicated tests verifying that its listener translates incoming events into the right business action. For example, the `inventory` module receives `OrderPlaced` and publishes `InventoryReserved` after reserving stock successfully.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class InventoryEventTests {

    @Autowired
    Scenario scenario;

    @Test
    void reservesInventoryWhenOrderIsPlaced() {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPlaced(/* eventId, orderId, occurredAt */))
                .andWaitForEventOfType(InventoryReserved.class)
                .toArriveAndVerify(event ->
                        assertThat(event.orderId()).isEqualTo(orderId));
    }
}
```

This test focuses on the `inventory` module. If `OrderPlaced` is the contract event that the inventory module consumes, the test can use an event fixture to trigger the listener. There is no need to boot the entire `orders` module just to verify inventory's reaction to a well-defined payload.

If the listener does not emit a resulting event, state can be verified via the module's query API or repository within test scope. When checking persisted state, ensure the test waits for the listener to finish before reading the data.

## 7. Testing asynchronous and after-commit listeners

`@ApplicationModuleListener` is commonly used when a listener needs to run after the source transaction commits and within its own transaction. This means tests must create a transaction that actually commits for the listener to be triggered.

A common mistake is putting `@Transactional` on the test and letting the test framework roll back the transaction at the end of the method. Because the source transaction never commits, after-commit listeners may not run. In that case, the test can time out even though the listener is implemented correctly.

Guidelines for testing:

- Do not wrap an after-commit test in a transaction that always rolls back if the goal is to verify the listener runs after commit.
- Establish clear transaction boundaries and let the business transaction commit before waiting for the event.
- Use `Scenario` to wait for expected events or state with a finite timeout.
- Do not use fixed `Thread.sleep` calls, as processing time depends on environment and load.
- Ensure the test does not read projections or listener-written data before the listener finishes.

Example using `TransactionTemplate` to create an explicitly committed transaction when manual control is needed:

```java
import org.springframework.transaction.support.TransactionTemplate;

class OrderEventTests {

    private final TransactionTemplate transactions;
    private final OrderManagement orders;

    OrderEventTests(
            TransactionTemplate transactions,
            OrderManagement orders) {
        this.transactions = transactions;
        this.orders = orders;
    }

    void createOrderInCommittedTransaction() {
        transactions.executeWithoutResult(status ->
                orders.placeOrder(new PlaceOrder(/* test data */)));
    }
}
```

This illustrates transaction boundaries; in an actual test, combine it with `Scenario` or a listener-waiting mechanism to verify outcomes after commit. Do not call `commit()` manually on a framework-managed test transaction.

## 8. Choosing the right bootstrap mode for event tests

When testing events, the context scope determines which listeners are registered and which modules can participate in the processing flow.

- Use `STANDALONE` when testing the event-publishing module or the receiving module independently of other modules.
- Use `DIRECT_DEPENDENCIES` when the flow requires modules that the module under test directly depends on.
- Use `ALL_DEPENDENCIES` when an integration flow spans multiple transitively dependent modules.

If a listener from another module does not appear in a `STANDALONE` context, that is expected behavior of the bootstrap scope. Do not conclude an event was not published simply because an external module's listener was not instantiated. Test the publisher in the source module and the listener in the receiving module in separate tests, then add a few broader integration tests to verify critical cross-module flows.

Broader test modes can verify integration wiring, but they do not replace isolated tests for each module. If every test uses `ALL_DEPENDENCIES`, boundary violations and coupling become harder to spot.

## 9. Using test doubles for out-of-module dependencies

In `STANDALONE` mode, a dependency outside the module may not be loaded into the context. If the test goal is to verify the current module's behavior, that dependency can be replaced with a test double or mock at the appropriate boundary.

For example, the `orders` module calls a payment gateway declared as a dependency:

```java
public interface PaymentGateway {
    PaymentResult authorize(PaymentRequest request);
}
```

The test can replace the real implementation with a mock bean according to the Spring version in use. In Spring Framework versions supporting `@MockitoBean`, you can use:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrderPaymentTests {

    @MockitoBean
    PaymentGateway paymentGateway;

    @Autowired
    OrderManagement orders;

    @Test
    void createsOrderWhenPaymentIsAuthorized() {
        // Configure the mock and invoke the module API.
    }
}
```

In older Spring Boot versions, the project may use `@MockBean`. Choose the annotation based on the project's dependency versions; do not combine multiple mock bean mechanisms for the same collaborator.

Mocks should sit at the boundary of external dependencies or systems outside the module under test. Avoid mocking the class under test itself or too many internal collaborators, as the test then verifies mock invocations rather than module behavior.

## 10. Testing persistence and external dependencies

`@ApplicationModuleTest` boots a Spring context scoped to a module, but it does not automatically replace your testing strategy for databases or external systems.

For persistence:

- Use a database matching the application when verifying real queries, constraints, transactions, and mappings.
- Testcontainers can be used to run the same database engine as the deployment environment.
- Do not rely solely on an in-memory database if SQL semantics or locking behavior differ from production.
- Verify listener transactions and source transactions according to their intended boundaries.

For HTTP, message brokers, or external systems:

- Use mock servers or test containers when verifying actual protocol behavior.
- Test timeouts, connection failures, and retries in dedicated tests.
- Keep unit tests fast with fakes/mocks, and use a small set of integration tests to verify adapters.
- Never call production services or use real credentials in tests.

Module tests should focus on the module that owns the behavior. Adapter and infrastructure tests can live in separate test classes so not every module test depends on a broker or external service.

## 11. Testing the Event Publication Registry

The Event Publication Registry tracks publications to transactional listeners. With a persistent adapter, it helps identify which listeners have completed and which publications remain incomplete for recovery.

Key behaviors to verify with appropriate integration tests:

- A publication is registered within the source transaction and does not persist if the source transaction rolls back.
- A successful listener results in the publication being marked as completed.
- A failing listener is not erroneously marked as completed.
- One failing listener does not corrupt the independent completion state of another listener.
- Incomplete publications can be queried or resubmitted via the API of your Spring Modulith version.
- The serializer can read stored event payloads if the application needs to reprocess them after a deployment.

Avoid coupling regular module tests to internal registry table or column names. When verifying a persistence adapter, write dedicated integration tests for the adapter and framework-managed schema. Prefer public APIs when inspecting publication status.

## 12. Distinguishing ApplicationModuleTest and architecture verification

`@ApplicationModuleTest` tests module behavior inside a Spring application context. It does not automatically replace full-module architecture verification.

Spring Modulith provides `ApplicationModules` to check module structure and dependency rules. An architecture test can be written as follows:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test verifies the architectural rules recognized by Spring Modulith, such as inter-module dependencies and structural violations. It does not run the order-placement use case or check how listeners process events.

The two kinds of tests complement each other:

| Test type | Purpose |
| --- | --- |
| Unit test | Verify logic of an individual class or function. |
| `@ApplicationModuleTest` | Verify module behavior in a module-scoped Spring context. |
| Event `Scenario` test | Verify event triggering and listener reactions, including async handling. |
| Architecture verification | Verify module structure and dependency rules. |
| Full application integration test | Verify a few flows spanning multiple modules and integrated infrastructure. |

Do not use a single full-application test in place of module tests and architecture tests. Each test layer provides a distinct level of assurance.

## 13. Organizing the test suite by module responsibility

A maintainable organization places tests close to the module they verify and groups them by purpose:

```text
orders/
├── OrderManagement.java
├── OrderPlaced.java
└── tests/
    ├── OrderModuleIntegrationTests.java
    ├── OrderEventPublicationTests.java
    └── OrderPersistenceTests.java

inventory/
├── InventoryManagement.java
├── InventoryOnOrderPlaced.java
└── tests/
    ├── InventoryModuleIntegrationTests.java
    └── InventoryEventTests.java
```

Actual package names and directory locations may vary, but test classes should reside in a package from which Spring Modulith can unambiguously resolve the target module. Avoid placing all tests in the root package if doing so leaves the inferred module ambiguous.

Keep event fixtures and test data readable. If multiple tests share fixtures, create builders or factories in the test source set. Do not place test data inside production modules solely for test-setup convenience.

## 14. Common pitfalls with `@ApplicationModuleTest`

- **Test cannot locate the module:** the test class is outside the module package or the package structure does not match the application layout.
- **Missing dependency bean:** `STANDALONE` mode does not load another module that the test directly needs. Pick the appropriate mode or replace the dependency with a test double.
- **Overly broad context:** using `ALL_DEPENDENCIES` for all tests increases startup time and hides coupling.
- **After-commit listener does not run:** the test transaction rolls back instead of committing.
- **Flaky async tests:** using `Thread.sleep` instead of waiting for events or conditions with a timeout.
- **Over-mocking:** mocking all collaborators leaves the test unable to verify real module behavior.
- **Confusing with architecture tests:** assuming a booting context means all module dependency rules are valid.
- **Depending on internal registry schema:** tests query framework tables directly instead of using public APIs.
- **Not testing listener failures:** only testing the happy path and ignoring incomplete publications and retries.

When a test context fails to start, read the cause of the missing bean and which module owns it. Do not immediately widen the bootstrap mode; first determine whether the dependency belongs to the module's contract or is just a test fixture to replace.

## 15. Checklist for ApplicationModuleTest

- [ ] Test class resides in the package of the module under test.
- [ ] Spring Modulith test support dependency matches the application version.
- [ ] Bootstrap mode is chosen based on the scope of behavior being verified.
- [ ] Tests interact through the module's public API whenever possible.
- [ ] Out-of-module dependencies are intentionally replaced when using `STANDALONE`.
- [ ] Event flows are tested with `Scenario` when waiting for async events/listeners.
- [ ] After-commit tests create genuinely committed transactions.
- [ ] Listener success, failure, and retry have appropriate tests.
- [ ] Persistence adapters are tested against an appropriate database when needed.
- [ ] The Event Publication Registry is tested via public APIs and dedicated integration tests.
- [ ] Architecture verification runs separately via `ApplicationModules.verify()`.
- [ ] Tests do not rely on `Thread.sleep` or unguaranteed async ordering.

`@ApplicationModuleTest` enables testing applications along the exact module boundaries Spring Modulith promotes. When combined with the right bootstrap mode, `Scenario` for event flows, clear transaction boundaries, and separate architecture verification, the test suite confirms each module's behavior while still catching integration issues between them.
