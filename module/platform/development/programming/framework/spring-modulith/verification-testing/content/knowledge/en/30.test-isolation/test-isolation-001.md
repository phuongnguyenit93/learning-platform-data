# Isolating `ApplicationContext` Between Module Tests in Spring Modulith

## 1. Problem to Solve

In a Spring Boot application using Spring Modulith, modules such as `orders`, `inventory`, and `payments` run in the same process but have **separate business boundaries and dependencies**. When testing the `orders` module, the goal is usually to initialize only the beans needed to verify order business logic, without accidentally pulling in every listener, scheduled job, or external adapter across the entire system.

For example: an `orders` test publishes `PaymentCaptured` and waits for the order to become `PAID`. In an overly broad application context, another listener outside the test scope might receive the event, send HTTP requests, update inventory data, or write to an outbox. Such side effects make tests slow, hard to diagnose, and may even cause them to **pass because of the wrong bean**. Conversely, an overly narrow context may lack required dependency beans, causing the test to fail to initialize.

**Isolating `ApplicationContext` between module tests** is a deliberate choice about **which beans and configurations are bootstrapped**, while also managing **the lifecycle and reusability of Spring TestContext** so that tests do not interfere with each other through mutable singletons, listeners, executors, or test configurations.

This lesson belongs to the *Test isolation* chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The purpose of this module is to verify application boundaries with `ApplicationModules`, practice `@ApplicationModuleTest`, events, databases, and integration testing, and use CI quality gates to catch invalid dependencies and regressions.

After this lesson, you can:

1. Distinguish between **bootstrapped module boundaries** and **data isolation** across two scenarios.
2. Use the bootstrap modes of `@ApplicationModuleTest` appropriate to what you want to verify.
3. Explain the Spring TestContext cache and when `@DirtiesContext` is needed.
4. Design test configurations, mocks, fakes, and test fixtures without leaking cross-module dependencies.
5. Avoid state pollution caused by mutable singletons, async listeners, transactions, and shared databases.
6. Choose the scope of module tests, integration tests, and `ApplicationModules.verify()` verification in CI.

## 2. Three Distinct Layers of Isolation

The term "test isolation" is easily misunderstood as "every test runs in a brand-new JVM." In practice, three layers must be separated:

| Layer | Question to Answer | Spring/Modulith Support |
| --- | --- | --- |
| **Bean graph isolation** | Which modules and dependencies does the test start? | `@ApplicationModuleTest` with bootstrap mode, Spring Boot configuration. |
| **Context lifecycle isolation** | Do tests reuse an already created `ApplicationContext` or force re-initialization? | Spring TestContext cache, `@DirtiesContext`, test configuration/profile. |
| **Data and side-effect isolation** | Are DB records, messages, caches, jobs, and singleton state shared? | Fixtures, transactions/cleanup, distinct IDs, Testcontainers, resetting fakes/stubs. |

**Do not conflate these three layers.** Two tests with different contexts can still read **the same database**. Two tests sharing the same context can still be independent if shared beans are safe and each test creates its own data. `@DirtiesContext` evicts the context from the cache; it **does not automatically wipe an external database**.

```mermaid
flowchart TD
    A["An @ApplicationModuleTest"] --> B["Module scope: which beans are loaded?"]
    A --> C["Context lifecycle: reuse or refresh?"]
    A --> D["State isolation: which data/side effects are shared?"]
    B --> E["Fast tests with accurate boundaries"]
    C --> F["No leaked mutable bean state"]
    D --> G["No test order dependency"]
    E --> H["Reproducible test"]
    F --> H
    G --> H
```

## 3. `ApplicationContext` and Application Module Are Not the Same Concept

**Spring `ApplicationContext`** is the runtime container for beans and configuration. It manages dependency injection, bean lifecycles, the event multicaster, transaction infrastructure, schedulers, cache managers, and other Spring components.

**A Spring Modulith application module** is an architectural unit identified from package structure and module rules. For example, direct sub-packages under the root application package are analyzed as separate modules under the default convention. A module has a public API, internal packages, and allowed dependencies.

An application context can contain **one**, **several**, or **many** application modules. Having `@Service` on a class does not automatically allow another module to depend on it directly: **a bean existing in the context** and **an architecturally valid dependency** are two different things.

Suppose the example application has this structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── OrderQueries.java
│   ├── package-info.java
│   └── internal
│       ├── OrderRepository.java
│       └── PaymentCapturedListener.java
├── payments
│   ├── events
│   │   ├── package-info.java
│   │   └── PaymentCaptured.java
│   └── internal
│       └── PaymentCaptureService.java
└── inventory
    ├── InventoryQueries.java
    └── internal
        ├── InventoryRepository.java
        └── StockReservationListener.java
```

This is an **illustrative** layout, not a requirement that every project must have these exact packages. If an `orders` test only needs to receive a public event from `payments.events` and update the order status, there is no default reason to start beans from `inventory.internal`.

## 4. Bootstrap Modes of `@ApplicationModuleTest`

Spring Modulith provides `@ApplicationModuleTest` to bootstrap an application module with Spring Boot Test integration. A test placed in the package of the module under test is associated with that module by Spring Modulith's discovery mechanism.

You can select the scope via `BootstrapMode`:

| Mode | Intended Scope | When to Use |
| --- | --- | --- |
| `STANDALONE` | Only the module under test and required Spring infrastructure. | Testing module-internal logic and event listeners, isolating external dependencies. |
| `DIRECT_DEPENDENCIES` | The current module and its direct dependency modules. | Wanting to run a real direct dependency declared in the architecture. |
| `ALL_DEPENDENCIES` | The current module along with direct and transitive dependency modules. | Deeper integration testing along the dependency graph. |

`STANDALONE` is the default mode in Spring Modulith's common module testing model. Exact mode selection and bootstrapping details should be cross-checked against your project's library version.

Example of a test located in the `com.example.shop.orders` package:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class OrdersStandaloneTests {

    @Test
    void loadsOrdersModule() {
        // Required beans of orders are started.
        // Actual test assertions are added later.
    }
}
```

When direct dependency modules need to be included:

```java
@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithDirectDependenciesTests {
    // Use only when behavior requires real dependencies.
}
```

When all transitive dependencies are needed:

```java
@ApplicationModuleTest(
        mode = BootstrapMode.ALL_DEPENDENCIES)
class OrdersWithAllDependenciesTests {
    // Broader scope; trades off speed and isolation.
}
```

The code snippets assume appropriate imports are present; separate classes must be placed in separate Java files in a real project.

### 4.1. Dependency Modes Do Not Mean Loading Every Module

A common misconception is that `ALL_DEPENDENCIES` means starting the entire application. In reality, this scope follows **the dependency graph of the current module**, not all unrelated modules. To test the entire producer → consumer path, you may need `@SpringBootTest` or an appropriate integration setup if those modules are not part of the bootstrapped dependency set.

**Dependency direction matters.** The `orders` module may depend on the `payments::events` contract to listen to `PaymentCaptured`. That does not automatically turn *the entire payments module* into a runtime dependency of `orders`; the level of module inclusion also depends on how dependencies are modeled and the bootstrap mode.

### 4.2. Choosing a Mode Based on the Test's Responsibility

Ask these questions before increasing the bootstrap mode:

1. Which module owns the outcome being protected?
2. Is a **real bean** from an external module needed, or is a port/fake sufficient to drive the scenario?
3. Has the dependency already been exposed and allowed by the architecture rules?
4. When the test fails, do you want to diagnose the failure in an **individual module** or across the whole flow?
5. Do you need to verify a real external adapter, database, or broker?

If `STANDALONE` fails due to a missing bean and you switch straight to `ALL_DEPENDENCIES`, the test might pass, but you may have **hidden an under-designed dependency**. Check whether you should declare a port, add a test double, or create an integration test at the appropriate level.

## 5. How Does the Spring TestContext Cache Work?

The Spring TestContext Framework typically **caches `ApplicationContext` instances** across tests that share the same merged context configuration. Reuse reduces startup time for Spring Boot, Hibernate, DataSource, or heavy adapters.

A simple view:

```text
Test class A ─┐
              ├── equivalent context config ────> context can be reused
Test class B ─┘

Test class C ─── different context config ───────> different context
```

The cache key depends on the configuration that TestContext uses to identify the context, such as configuration classes, context initializers, active profiles, property sources, and relevant context customizers. Therefore, **two different test classes do not automatically use different contexts**, and **two tests with similar-looking annotations are not guaranteed to share the same context**.

In particular, when `@ApplicationModuleTest` selects different modules or bootstrapping options, the context configuration usually differs, but you should not infer that "every test method always gets a fresh context." Inspect the actual scope and check for mutable state.

### 5.1. What Lives Together with a Reused Context?

If two tests reuse the same context, they can also share:

- Singleton beans with mutable fields (counters, maps, in-memory queues).
- Listener beans registered in the event multicaster.
- Cache managers / caches hosted in the context.
- Executors, schedulers, and pending tasks.
- Test doubles wired into the bean graph, subject to the framework's reset behavior.
- Integration beans pointing to a DataSource, broker, or HTTP client.

Data in a separate database **is not stored in the Spring context cache**; a DataSource may even be recreated yet still connect to a database that has not been cleaned.

### 5.2. Do Not Write Tests Assuming the Context Is Always Fresh

Anti-pattern example:

```java
@Component
class LastPaymentHolder {

    private String lastReference;

    void remember(String reference) {
        this.lastReference = reference;
    }

    String current() {
        return lastReference;
    }
}
```

If one test modifies `lastReference`, the next test may read that value when the singleton bean is reused. That is not a bug in the cache: this bean holds mutable state and the tests failed to reset or isolate it.

For business data, keep state inside transactions/databases with proper ownership, use unique IDs, and read through APIs. For a test-only fake, you can provide a `reset()` method and invoke it between scenarios after ensuring no async tasks are still using it.

## 6. Difference Between Fixed and Dynamic Test Configurations

Suppose the `orders` module needs a deterministic `Clock` to test payment deadlines. You can create a test configuration:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
class FixedClockTestConfig {

    @Bean
    Clock testClock() {
        return Clock.fixed(
                Instant.parse("2026-01-15T10:00:00Z"),
                ZoneOffset.UTC);
    }
}
```

Then import the configuration into the test:

```java
import org.springframework.context.annotation.Import;

@ApplicationModuleTest
@Import(FixedClockTestConfig.class)
class OrdersWithFixedTimeTests {
    // ApplicationContext uses the test's immutable clock.
}
```

If multiple tests use the same **immutable** clock configuration, context reuse is generally safe. If tests use a `MutableClock` bean and mutate time inside test methods, they must reset its state or use a dedicated context/configuration to avoid cross-contamination.

### 6.1. Active Profiles and Test Properties

When the test environment needs to differ from production, you can declare:

```java
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@ActiveProfiles("module-test")
@TestPropertySource(properties = {
        "feature.order-notifications=false"
})
class OrdersWithoutExternalNotificationsTests {
    // Test runs with an explicitly named configuration.
}
```

This is an illustrative configuration; property names must be properties meaningful to your application. Different profiles/properties can result in a **different context cache key**, because they change the configuration components. However, mutating a property inside a mutable singleton **after the context has been created** does not automatically create a new context.

For `@DynamicPropertySource` and Testcontainers, check container lifetime against the cache: a reused context where the container or endpoint value has changed can lead to invalid connections. Do not change dynamic endpoints per test method while assuming the cache automatically distinguishes every runtime value.

## 7. When to Use `@DirtiesContext`?

`@DirtiesContext` is a Spring TestContext tool to mark a context as **no longer safe to reuse**. Spring removes that context from the cache and recreates it when needed. It is useful when a test genuinely alters bean state or runtime configuration to a degree where manual cleanup is unreliable.

Example of a class that intentionally dirties a singleton in-memory test configuration:

```java
import org.springframework.test.annotation.DirtiesContext;

@ApplicationModuleTest
@DirtiesContext(
        classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class MutableIntegrationInfrastructureTests {

    // Tests inside intentionally modify state of test infrastructure beans.
    // After the class finishes, the context is marked dirty.
}
```

When a refresh is needed after a specific **method**:

```java
@Test
@DirtiesContext(
        methodMode = DirtiesContext.MethodMode.AFTER_METHOD)
void changesGlobalTestInfrastructure() {
    // This behavior makes the bean graph unsafe to reuse.
}
```

These examples use the corresponding annotation modes. Only apply the annotation when there is a clear reason.

### 7.1. Prefer Controlled Reset When Safe Enough

Creating a new context is usually expensive: bean scanning, DataSource setup, JPA metadata, HTTP clients, migrations as configured by the project, and test support initialization. A suite using `@DirtiesContext` indiscriminately easily slows down CI while still **failing** to solve state leaked to a database or message broker.

A sensible priority order is usually:

1. Eliminate unnecessary mutable singletons; use immutable configuration.
2. Use fresh IDs, fixtures, and transactions/cleanup to isolate **business data**.
3. Reset managed test doubles/caches with a clear synchronization point.
4. Group profiles/test configurations into sensible context groups.
5. Use `@DirtiesContext` only if the context is genuinely mutated in a way that cannot be safely reset.

**`@DirtiesContext` does not delete committed DB rows, does not guarantee empty queues, and does not automatically undo side effects sent to external services.**

## 8. When a Module Context Misses a Dependency: Distinguishing Setup Errors from Architecture Errors

An `orders` test in `STANDALONE` mode may throw `NoSuchBeanDefinitionException` because a service inside `orders` injects a component from outside the module. This is not always a Spring bug; it shows that **the test context does not yet satisfy a dependency required by the current logic**.

There are three strategies depending on responsibility:

| Strategy | Approach | Trade-off |
| --- | --- | --- |
| **Module-owned port + test double** | The module owns the interface definition and uses a fake/mock in tests. | Good test isolation, does not verify the real adapter. |
| **Expand bootstrap mode** | Choose `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES`. | Tests real dependencies, but the bean graph is larger. |
| **Dedicated integration test** | `@SpringBootTest` or a setup covering the required collaboration path. | Closer to production, slower and harder to localize failures. |

Do not add an import to `inventory.internal.InventoryRepository` just to make the `orders` test run. If the `orders` module needs to query inventory, design a public API/port following allowed dependency directions and verify it with `ApplicationModules.verify()`.

### 8.1. Test Doubles in the Context

For projects using a Spring Framework version that supports `@MockitoBean`, an example can replace a dependency with a mock:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrdersWithPaymentGatewayStubTests {

    @MockitoBean
    PaymentGateway paymentGateway;

    // PaymentGateway is an application-defined interface.
    // Configure specific mock behavior in each test.
}
```

`@MockitoBean` belongs to newer Spring Framework versions with Bean Override support; older projects may use mocking mechanisms compatible with their running Spring Boot/Test version. Do not mix annotations across versions without checking dependencies. Replacing a bean with a mock is a **test configuration change**, which can affect the cache key and context reuse.

Avoid using a mock whose stubbing or interaction state persists from another test. Check your test framework's reset mechanism and declare per-scenario stubbing independently. When you must verify the real external adapter, use an integration test instead of a mock.

## 9. Example: Module Test Verifying Only the `orders` Listener

Suppose the `payments` module publishes the `PaymentCaptured` event (public contract), and the `orders` module has a listener that handles it and updates the state. In a consumer test, you do not need to start internal business services of `payments` just to publish the event: you only need the **event contract type** and the listener belonging to `orders`.

Illustrative domain types:

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.util.UUID;

public record PaymentCaptured(UUID orderId, String transactionId) {}
```

```java
// File: com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderStatus> statusOf(UUID orderId);
}
```

Inside the `orders` package, a listener test with a narrow context:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class OrdersPaymentListenerTests {

    @Autowired OrderQueries queries;
    @Autowired OrderFixture fixture;

    @Test
    void eventChangesOrderStateWithoutBootingAllModules(
            Scenario scenario) {

        UUID orderId = fixture.awaitingPaymentAndCommit();

        assertThat(queries.statusOf(orderId))
                .contains(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(orderId, "TX-901"))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> queries.statusOf(orderId),
                        status -> status.filter(
                                s -> s == OrderStatus.PAID).isPresent())
                .andVerify(status ->
                        assertThat(status).contains(OrderStatus.PAID));
    }
}
```

`OrderFixture` is a **project-built** test helper that must be properly registered in the test context and actually commit the initial data. `PaymentCaptured`, `OrderStatus`, and `OrderQueries` are application-defined types. The test succeeds only if the listener, repository, query adapter, and transaction infrastructure of `orders` are bootstrapped.

What is verified:

1. The context contains the required components of the module under test.
2. The event enters the listener inside `orders`.
3. The listener processes it and commits the appropriate state.
4. The public query API of `orders` observes `PAID` for the matching `orderId`.
5. Independent modules do not need to be started just to verify the consumer's reaction.

**Do not infer:** this test does not prove that the production service of `payments` actually publishes the event properly; that requires a separate producer event contract test. Likewise, an event reaching a listener does not by itself prove the business outcome: the state predicate in the scenario is what verifies it.

### 9.1. Asynchronous Listeners and `AFTER_COMMIT`

When a listener runs with `@Async` or `@TransactionalEventListener(phase = AFTER_COMMIT)`, clarify the event-publishing transaction and the state-writing transaction. An after-commit listener does not run by default when there is no suitable transaction, unless `fallbackExecution` is configured. Async threads do not automatically inherit the publisher's transaction.

Illustrative listener pattern:

```java
@Async
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(PaymentCaptured event) {
    orderPaymentService.markPaid(event.orderId(), event.transactionId());
}
```

The snippet above must reside in a Spring bean with appropriate imports/configuration, and the application service `markPaid(...)` needs a write transaction. The test must allow the stimulus/transaction to reach the commit phase; do not wrap the entire test in a long-lived rolled-back transaction if that prevents the after-commit listener from firing.

Also, do not use `Thread.sleep(...)` to wait for a listener: waiting via scenario predicates with a finite timeout is a better choice.

## 10. Not All Bean State Lives in the Database

Some side effects happen directly **inside the context**, especially when the context is cached.

### 10.1. Mutable Singletons and Event Subscribers

Example of a fake test listener storing a list of events:

```java
final class RecordingPaymentListener {

    private final List<PaymentCaptured> captured = new ArrayList<>();

    void on(PaymentCaptured event) {
        captured.add(event);
    }

    List<PaymentCaptured> seen() {
        return List.copyOf(captured);
    }

    void clear() {
        captured.clear();
    }
}
```

This is an illustrative class; you need `List`/`ArrayList` imports and bean/listener registration if used for real. If `RecordingPaymentListener` is a singleton shared across the context, the `captured` list may contain events from a previous test.

With multi-threaded listeners, `ArrayList` is also not thread-safe. Tests must use an appropriate synchronized structure, wait for event processing to finish before resetting, or use isolated instances/scopes. **Using `@DirtiesContext` does not replace proper synchronization while background tasks are still running.**

### 10.2. Executors, Schedulers, Registries, and Caches

A context can hold:

- An executor processing `@Async` tasks.
- Scheduled tasks running concurrently with tests.
- Cache keys retaining data from a previous scenario.
- An Event Publication Registry with incomplete publications.
- An in-memory queue/outbox or mock server bean.
- Fake test beans holding global state.

If a test deletes data before an async task finishes, the listener may observe non-existent data, causing errors in the next test. Do not just "clean the context": know the **work completion point** and have a cleanup strategy for resources outside the context.

When testing the registry/retries, distinguish the state of the registry bean in the context from **persistent registry data in the database**. Reinitializing the context does not necessarily erase persisted publications.

## 11. Context Isolation Does Not Replace DB Isolation

Suppose `OrdersPaymentListenerTests` and `InventoryReservationTests` bootstrap two different contexts that share `jdbc:postgresql://localhost:5432/testdb`. If both use a static `orderId` or the same inventory SKU, they still interfere with each other in the database even without sharing a single Spring bean.

To avoid this:

1. Generate distinct business IDs/correlation IDs for each scenario.
2. Commit fixtures before listeners in another transaction need to read them.
3. Verify the baseline state before the stimulus, not just the final state.
4. Re-read committed state via an appropriate query API, avoiding stale JPA entities.
5. Clean up data after all related asynchronous work has finished.
6. When resources cannot be partitioned by ID, use isolated schemas/containers/databases per test group as appropriate.

```text
Context A: orders module test ──┐
                               ├──> SAME PostgreSQL testdb
Context B: inventory module ───┘
                               |
                               +--> Data is still shared if not separated
```

### 11.1. Rollback Test Methods Have Limitations

In Spring Test, `@Transactional` on a test can roll back the test transaction when the method ends. This is useful for synchronous CRUD tests, but **does not automatically roll back transactions committed independently by async listeners**.

If a publisher emits an event inside an open test transaction, an `AFTER_COMMIT` listener might not be invoked before the test finishes. In that case, switching from `STANDALONE` to `ALL_DEPENDENCIES` **does not solve** the transaction issue. Choose fixtures with clear commit boundaries, use tests that do not hold long transactions, or control transactions using appropriate Spring Test mechanisms.

### 11.2. Testcontainers and the Context Cache

Testcontainers can provide near-production databases/brokers for transaction and integration testing. However, **a container reused across multiple tests does not automatically reset rows**. If a container is created/closed per class while a context containing a DataSource is still cached and reused in another class, invalid endpoints/connections may occur.

Therefore, coordinate the container lifecycle with the context lifecycle: do not let the context cache hold configuration pointing to a stopped container; or use an appropriately scoped container, `@DirtiesContext` when needed, and consistent dynamic property configuration.

## 12. Distinguishing Context Scope from Architecture Verification

A test passing with `@SpringBootTest` does not mean module dependencies are valid. When all beans are loaded, a service in `orders` might accidentally inject `inventory.internal.InventoryRepository` directly and still run, even though it breaks Modulith boundaries.

A complementary verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleArchitectureTests {

    @Test
    void dependenciesStayWithinDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative Spring Boot application class.

To restrict dependencies, you can declare a public API/named interface:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

With this configuration, `orders` is only allowed to depend on APIs properly declared under the allowed dependencies rules. The name `payments::events` must match the actual module name and named interface. A narrow-context test can help detect missing dependencies early, but **does not replace** structural analysis by `ApplicationModules.verify()`.

## 13. Layering Tests to Avoid Overusing Broad Contexts

| Test Type | Needs Spring Context? | What to Prove | Data to Isolate |
| --- | --- | --- | --- |
| Aggregate unit test | Usually no. | Domain invariants and transitions. | Objects created fresh per test. |
| `@ApplicationModuleTest(STANDALONE)` | Yes, module scope. | Module beans/behavior, event handlers, internal persistence. | Fixtures, transactions, async tasks within the module. |
| `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` | Yes, adds direct dependencies. | Integration between module and required dependencies. | Data across both modules and side effects. |
| `@ApplicationModuleTest(ALL_DEPENDENCIES)` | Yes, adds transitive dependencies. | Workflows across the module's dependency graph. | State across all involved dependencies. |
| Full-application `@SpringBootTest` | Yes, usually broader. | End-to-end paths, full application wiring. | DB, broker, external stubs, schedulers, caches. |
| `ApplicationModules.verify()` | Can run as a structural test without booting the full app. | Cross-module dependency/API violations. | Does not primarily concern DB state. |

A balanced suite uses mostly small tests, a number of module tests, and an appropriate number of business-meaningful integration tests. Do not sacrifice overall modularity just to reduce setup friction for a single test.

## 14. Signs of a Polluted Context and Investigation Workflow

| Symptom | Hypothesis | How to Verify |
| --- | --- | --- |
| Test PASSES in isolation, FAILS in full suite. | Mutable singleton/cache or shared DB. | Compare initial state, test profile, IDs, fakes/resets, and pending work. |
| Module test triggers unexpected listeners. | Broad context or test unintentionally imports extra beans. | Check bootstrap mode, module graph, and test configuration. |
| `InventoryService` bean missing from context. | Mode is too narrow for real dependencies. | Review port design, allowed dependencies, and required mode. |
| `NoSuchBeanDefinitionException` appears after changing profiles. | Conditional beans changed with profile/properties. | Inspect `@Conditional...` and current context config. |
| `@DirtiesContext` added, yet DB still has old data. | Data lives outside the context cache. | Check cleanup for DB, queues, registries, and containers. |
| Subsequent test fails because old events still run. | Executor/registry/queue still has unfinished tasks. | Track correlation IDs, listener completion, and cleanup timing. |
| Context starts very slowly on CI. | Re-initialized too frequently; using broad modes. | Inspect context cache hits/misses and module test scope. |
| Test fails only when parallel execution is enabled. | Shared DB keys, fake state, ports, or resources. | Partition data namespaces or serialize shared resources. |
| Queries keep seeing stale state. | JPA persistence context/snapshot/cache or wrong reader. | Read through public APIs with a new transaction when needed. |

### 14.1. Diagnostic Questions in Order

1. **Which module** does this test belong to, and what bootstrap mode is `@ApplicationModuleTest` using?
2. Which key beans/listeners are in the context? Are any beans imported unintentionally?
3. Do two tests reuse the same cached context, and is any mutable singleton being modified?
4. Do `@ActiveProfiles`, `@TestPropertySource`, mocks, or test configurations differ?
5. How are DB data, queues, registries, caches, and external resources separated?
6. Is the fixture committed before the event is processed in another transaction?
7. Have async/after-commit listeners finished before cleanup?
8. Does the module test need a mock/port, or is a broader integration test needed?
9. Is the module graph verified separately with `ApplicationModules.verify()`?
10. After changing the context scope, does the test still verify the right business contract and right IDs?

Do not try to "fix" a test merely with `@DirtiesContext` or by raising the bootstrap mode before knowing which layer the pollution comes from.

## 15. CI Quality Gate: Right Module, Right Context, Right Data

In CI, combine complementary checks:

1. **Structure:** `ApplicationModules.of(...).verify()` to prevent boundary-crossing dependencies.
2. **Module tests:** `@ApplicationModuleTest` at the smallest mode sufficient to verify the contract.
3. **Data isolation:** each test uses its own fixtures/IDs, proper transaction commits, and async-aware cleanup.
4. **Context lifecycle:** `@DirtiesContext` used only when beans/configs are genuinely dirtied; not as a default.
5. **Integration:** run tests with real databases, brokers, and module dependencies at the appropriate scope.
6. **Determinism:** clocks, random seeds, and fakes/stubs are controlled; no test order dependencies.
7. **Failure reporting:** log test name, module scope, event/correlation ID, final observed state, and timeouts.

Illustrative Gradle command, assuming JUnit tests are configured in the `test` task:

```bash
./gradlew test
```

If integration tests live in a separate task, the pipeline must run that task as well. Do not treat `test` as the entire quality gate when the repository has multiple test suites. Timed-out tests or dependency violations must fail the pipeline; do not abuse retries to mask flaky tests.

### 15.1. Checklist Before Changing Context Scope

- [ ] I know the current module and which public API needs to be verified.
- [ ] I chose the smallest mode that still loads the required listeners/services/adapters.
- [ ] Increasing the mode does not legitimize invalid `internal` dependencies.
- [ ] All fakes/mocks and test properties are declared stably and have a reset mechanism when needed.
- [ ] DB data and messages are isolated independently of the context cache.
- [ ] Listeners/background tasks have a synchronization point before cleanup.
- [ ] Tests produce the same result when run individually and in the full suite.
- [ ] Tests can run in parallel or lock shared resources according to policy.
- [ ] I only use `@DirtiesContext` when genuinely necessary.
- [ ] CI includes both module structural tests and behavioral tests.

## 16. Hands-on Exercises

**Exercise A — Choosing bootstrap modes:** Place a test under the `orders` package and run it with `STANDALONE`. List the required services of the module and identify which listeners belong to this module; do not rely on beans from other modules. Try `DIRECT_DEPENDENCIES`, compare startup behavior, and explain why it should only be used when needed.

**Exercise B — Cache and mutable singletons:** Create a test bean `RecordingPaymentListener` that stores events in a collection. Write two tests sharing the same context to observe how state can leak across test boundaries. Try a controlled reset, then compare it with using `@DirtiesContext(AFTER_CLASS)`. Evaluate the cost and reliability.

**Exercise C — DB is not clean just because the context is new:** Use two different test contexts pointing to the same database. Have both query the same record with a fixed ID and observe the conflict. Switch fixtures to unique IDs, check the baseline before the event, and clean up at the right time.

**Exercise D — After-commit/async:** Use a listener that handles events after commit, prepare fixtures inside an uncommitted transaction, and observe the effect. Reorganize the fixture transaction and test so the listener can see the data. Do not use fixed sleeps.

**Exercise E — Test configuration:** Create `FixedClockTestConfig` and import it into a module test. Compare it with a test configuration that has a mutable clock or a different active profile, and analyze the impact on caching and test independence.

**Exercise F — Mock vs. real dependency:** Given a port owned by `orders` that needs an external adapter, write a `STANDALONE` module test using a valid test double, and an integration version using `DIRECT_DEPENDENCIES` or `@SpringBootTest` with the real adapter. Point out which bugs each version catches.

**Exercise G — Dirtying the context:** Write a test that intentionally modifies mutable bean configuration in the context. Demonstrate why a reset or `@DirtiesContext` is needed; verify that using that annotation does not delete committed DB records.

**Exercise H — Architecture gate:** Intentionally introduce a dependency from `orders` to `inventory.internal` on a learning branch, run the `ApplicationModules.verify()` test, and observe the failure. Revert the dependency; keep the context mode small instead of booting the whole application to mask the error.

**Completion criteria:** Learners distinguish the three isolation layers, choose appropriate modes, understand caching and `@DirtiesContext`, reproduce clean data/side effects across scenarios, and have a quality gate that detects both module boundary violations and state regressions.

## 17. Conclusion and References

**Isolating `ApplicationContext` does not mean "one Spring Boot app per test," nor does it mean "the database is always clean."** Spring Modulith lets you bootstrap the module under test at a chosen scope; Spring TestContext can cache and reuse contexts for speed; and business data, events, background tasks, and caches require their own isolation strategies.

A reliable module test should **start the right beans**, **avoid invalid dependencies**, **reproduce clean state per scenario**, and **observe committed outcomes through public APIs**. Combining `ApplicationModules.verify()` with `@ApplicationModuleTest` and necessary integration tests provides a verification suite that both protects architecture and prevents regressions in CI.

References:

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, and `Scenario`.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module model, public API, and dependencies.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and dependency rules.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): cache keys, cache reuse, and context lifecycle.
- [Spring Framework — DirtiesContext](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html): when contexts are evicted and reinitialized.
- [Spring Framework — Transaction Management in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): `@Transactional`, commit, and rollback in tests.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener`, `AFTER_COMMIT`, and fallback configuration.
- [Testcontainers for Java](https://java.testcontainers.org/): real databases/brokers for integration testing.
