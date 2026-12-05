# Bootstrapping the Entire Application for Every Scenario

A development team has three modules: `orders`, `payments`, and `inventory`. To test a small branch—“an unpaid order must not be confirmed”—a developer writes `@SpringBootTest`, starts the entire application, configures a database, Kafka, and a slew of mocks for unrelated integrations. In the end, the test merely asserts an `IllegalStateException`. Whenever the broker or a bean in `inventory` breaks, the `orders` test also turns red even though the scenario's logic has not changed.

The mistake of **“Bootstrapping the entire application for every scenario”** does not mean `@SpringBootTest` is wrong: a full application integration test is the right tool **when the question requires the whole application**. The mistake lies in **not choosing the bootstrap scope according to what needs to be proven**, making cost, failure causes, and feedback speed disproportionate. Spring Modulith provides `@ApplicationModuleTest` with multiple bootstrap modes to test beans within **a module scope**, instead of always pulling everything into the Spring context.

This lesson belongs to the **Common Mistakes** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module trains architectural boundary verification with `ApplicationModules` and dependency rules, `@ApplicationModuleTest` practice, event/database/integration testing, combined with CI quality gates to prevent invalid dependencies and regressions. This lesson focuses on **choosing the right context for each scenario**, presenting error → fix → proof test examples without repeating introductory concepts.

## 1. Recognizing Overused “Full Bootstrap”

A test class annotated with `@SpringBootTest` uses Spring Boot's mechanism to build an application context according to test configuration; typically, it can bring many beans from the entire application into test scope. It **does not start a real Kafka/PostgreSQL by default**: infrastructure connections or bootstrapping depend on auto-configuration, profiles, Testcontainers, beans, and test setup.

Signs of **using an overly broad scope**:

| Symptom | Question to ask |
| --- | --- |
| An `orders` test fails because an `inventory` bean fails to initialize | Does the scenario actually use `inventory`? |
| Testing an `if` branch requires configuring a broker and credentials | Can this be tested with a constructor + simple mocks? |
| Dozens of `@MockitoBean`/`@MockBean` declarations just to get the context to start | Should only the module be bootstrapped, with fakes at the boundary? |
| Test pulls many modules transitively despite testing a single module | Is the bootstrap mode broader than needed? |
| Changing profile/env turns the test red due to external infrastructure | Is the scenario testing logic or full runtime configuration? |
| Test class startup is very slow with many cache misses | Are too many distinct context configurations being created? |
| The entire suite uses `@DirtiesContext` to eliminate shared-state errors | Can fixtures be reset instead of rebuilding the context? |

### Do Not Guess Cost from Annotation Names

Spring Test **caches application contexts** across tests with compatible configurations. Therefore, it is inaccurate to claim “every `@SpringBootTest` method always boots the whole app from scratch.” Actual cost depends on **the number of distinct contexts**, `@DirtiesContext` usage, profiles, imports, bean overrides, and auto-configuration.

Nevertheless, even with good cache reuse, **full scope still brings unrelated elements into the initialization path and failure surface of the test**. A bean missing a property in another module can prevent the entire context from starting, keeping a simple business assertion from ever running.

## 2. Choose Tests by Scenario, Not by Habit

Before writing a test, state **one verification question**, then pick the smallest context sufficient to answer it:

| Concrete scenario | Preferred test | Spring context needed? | What can be concluded |
| --- | --- | --- | --- |
| If payment is not settled, `confirm` must reject | JUnit + Mockito | No | Branch business logic is correct |
| Does Spring wire the service, fake boundaries, and publish an application event? | `@ApplicationModuleTest` `STANDALONE` | Yes, module-scoped | Module internals and Spring event infrastructure |
| Does `orders` actually call the `payments` API bootstrapped in the same context? | `@ApplicationModuleTest` `DIRECT_DEPENDENCIES` | Yes, expanded to direct dependencies | Collaboration across related modules with real beans |
| A use case traverses a transitive module dependency chain | `@ApplicationModuleTest` `ALL_DEPENDENCIES`, when justified | Yes, including transitive dependencies | A slice of the dependency graph, not necessarily the entire app |
| Is order state committed/rolled back by the JDBC/JPA adapter? | Module/integration test with a real DB | Yes | Transaction consistency verified |
| Does the producer send a real external event to Kafka with the right payload? | Broker integration test | Yes, appropriate adapter/broker | Routing/serialization/delivery observed |
| Can the whole application start up and coordinate multiple modules? | Appropriate `@SpringBootTest` | Yes, broad | Full-context startup/integration per setup |
| Are there dependency cycles or imports violating module APIs? | `ApplicationModules.verify()` | No full Spring context needed | Static architectural boundaries under supported rules |

**More real beans is not automatically better in every test.** A full-context test can be strong at checking integration yet weak in **diagnostic precision** for a small business branch; a unit test is very fast yet does not catch Spring wiring. Use both when each has a distinct responsibility.

```mermaid
flowchart TD
    Q{"What must the scenario prove?"}
    Q -->|"Logic in 1 class"| U["JUnit + Mockito<br/>no Spring bootstrap"]
    Q -->|"Beans and events in orders"| S["Module test<br/>STANDALONE"]
    Q -->|"orders + real payments API"| D["Module test<br/>DIRECT_DEPENDENCIES"]
    Q -->|"real dependency chain"| A["Module test<br/>ALL_DEPENDENCIES"]
    Q -->|"DB/broker/whole-app"| I["Integration test<br/>infrastructure-scoped"]
    Q -->|"dependency rules"| V["ApplicationModules.verify()"]
```

## 3. Running Example: Confirming an Order via the Payments API

Suppose the `orders` module only needs to know whether an order has been paid via the public API of `payments`. It must not access `payments.internal.PaymentLedger` just to make writing tests easier.

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java
│   └── internal
│       ├── OrderConfirmationService.java
│       └── OrderStore.java
└── payments
    ├── PaymentApi.java
    └── internal
        └── PaymentApplicationService.java
```

Contract between the two modules:

```java
// payments/PaymentApi.java
package com.example.shop.payments;

import java.util.UUID;

public interface PaymentApi {
    boolean isSettled(UUID orderId);
}
```

Event belonging to the `orders` API:

```java
// orders/OrderConfirmed.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(UUID orderId, Instant occurredAt) {}
```

Internal port of `orders`:

```java
// orders/internal/OrderStore.java
package com.example.shop.orders.internal;

import java.util.UUID;

interface OrderStore {
    /** True only when DRAFT -> CONFIRMED succeeds. */
    boolean confirmIfDraft(UUID orderId);
}
```

Business service:

```java
// orders/internal/OrderConfirmationService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import com.example.shop.payments.PaymentApi;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class OrderConfirmationService {

    private final OrderStore orders;
    private final PaymentApi payments;
    private final Clock clock;
    private final ApplicationEventPublisher events;

    OrderConfirmationService(
            OrderStore orders,
            PaymentApi payments,
            Clock clock,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.payments = payments;
        this.clock = clock;
        this.events = events;
    }

    void confirm(UUID orderId) {
        if (!payments.isSettled(orderId)) {
            throw new IllegalStateException("Payment not settled");
        }
        if (!orders.confirmIfDraft(orderId)) {
            throw new IllegalStateException(
                    "Order is not confirmable");
        }
        events.publishEvent(
                new OrderConfirmed(orderId, clock.instant()));
    }
}
```

**Intentional design:**

- `orders` imports only `payments.PaymentApi`, never touching the `payments` module's implementation.
- The service depends on simple ports, allowing unit tests without a Spring context.
- `OrderConfirmed` is a **Spring application event**, not automatically an integration event sent to a broker.
- The example does not yet add a transaction manager; database/commit verification is covered in Section 7. Do not use a fake `OrderStore` to claim production data was committed.

A real `PaymentApi` implementation must exist in the `payments` module when running the application. In a `STANDALONE` module test, an implementation outside `orders` is not required because the test can supply a **stub at the module boundary**.

## 4. Anti-Pattern: Using `@SpringBootTest` for a Pure Logic Branch

Anti-pattern:

```java
// ANTI-PATTERN: too broad for the goal "payment is not settled".
@SpringBootTest
class OrderConfirmationTooBroadTests {

    @Autowired OrderConfirmationService service;

    // In a real project you might have to override Kafka,
    // datasource, inventory adapters, scheduler, ...
    // Only to end up checking a single exception.

    @Test
    void unpaidOrderIsRejected() {
        assertThrows(
                IllegalStateException.class,
                () -> service.confirm(UUID.randomUUID()));
    }
}
```

The test above also lacks a **fixture controlling payment state**. If the production `PaymentApi` returns an indeterminate value in the test, the assertion could pass due to another error occurring before checking payment, or fail due to unrelated infrastructure. Bootstrapping the entire application does not fix **assertion precision**.

### Smallest Fix: Unit Test Without Spring

```java
// orders/internal/OrderConfirmationUnitTests.java
package com.example.shop.orders.internal;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

import com.example.shop.payments.PaymentApi;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;

class OrderConfirmationUnitTests {

    @Test
    void unpaidOrderIsRejectedBeforeTouchingStore() {
        UUID orderId = UUID.randomUUID();
        OrderStore store = mock(OrderStore.class);
        PaymentApi payments = mock(PaymentApi.class);
        ApplicationEventPublisher events =
                mock(ApplicationEventPublisher.class);
        when(payments.isSettled(orderId)).thenReturn(false);

        var service = new OrderConfirmationService(
                store,
                payments,
                Clock.fixed(
                        Instant.parse("2026-11-26T02:00:00Z"),
                        ZoneOffset.UTC),
                events);

        assertThrows(IllegalStateException.class,
                () -> service.confirm(orderId));

        verify(payments).isSettled(orderId);
        verifyNoInteractions(store, events);
    }
}
```

This test **does not bootstrap Spring**, needs no DB/Kafka, and pins down the exact branch: because payment is not settled, **the store is untouched and no event is published**.

**Scope of conclusion:** the business logic in this class is correct for the tested branch. It does not check Spring component scanning, module collaboration, transactions, or brokers. Add those tests at the right layers instead of turning unit tests into full integration tests.

## 5. Fix for a Module Scenario: `STANDALONE` with Fakes at the Right Boundary

If the goal is “the `orders` module bootstraps, the service is injected by Spring, and once paid it publishes an application event,” `@ApplicationModuleTest` with `STANDALONE` scope is the intentional choice.

JUnit example using the **real `OrderConfirmationService` bean**, a fake `OrderStore`, and a stub `PaymentApi` at the external boundary:

```java
// orders/internal/OrderConfirmationModuleTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.orders.OrderConfirmed;
import com.example.shop.payments.PaymentApi;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderConfirmationModuleTests.Fixture.class)
class OrderConfirmationModuleTests {

    @Autowired OrderConfirmationService service;
    @Autowired FakeOrders orders;
    @Autowired StubPayments payments;

    @Test
    void paidOrderPublishesOneSpringEvent(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        orders.addDraft(orderId);
        payments.markSettled(orderId);

        service.confirm(orderId);

        assertThat(
                events.ofType(OrderConfirmed.class)
                        .matching(e -> e.orderId().equals(orderId))
        ).hasSize(1);
    }

    @Test
    void unpaidOrderDoesNotPublish(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        orders.addDraft(orderId);

        assertThatThrownBy(() -> service.confirm(orderId))
                .isInstanceOf(IllegalStateException.class);

        assertThat(
                events.ofType(OrderConfirmed.class)
                        .matching(e -> e.orderId().equals(orderId))
        ).isEmpty();
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Fixture {
        @Bean FakeOrders fakeOrders() {
            return new FakeOrders();
        }

        @Bean StubPayments stubPayments() {
            return new StubPayments();
        }

        @Bean Clock clock() {
            return Clock.fixed(
                    Instant.parse("2026-11-26T02:00:00Z"),
                    ZoneOffset.UTC);
        }
    }

    static final class FakeOrders implements OrderStore {
        private final Set<UUID> draftIds =
                ConcurrentHashMap.newKeySet();

        void addDraft(UUID id) {
            draftIds.add(id);
        }

        @Override
        public boolean confirmIfDraft(UUID id) {
            return draftIds.remove(id);
        }
    }

    static final class StubPayments implements PaymentApi {
        private final Set<UUID> paidIds =
                ConcurrentHashMap.newKeySet();

        void markSettled(UUID id) {
            paidIds.add(id);
        }

        @Override
        public boolean isSettled(UUID id) {
            return paidIds.contains(id);
        }
    }
}
```

**What this test actually verifies:**

1. `@ApplicationModuleTest` bootstraps the Spring context of the `orders` module under the default `STANDALONE` scope in supported versions.
2. Spring creates/injects the real `OrderConfirmationService` and the real `ApplicationEventPublisher`.
3. Two intentional test doubles stand in for `OrderStore` infrastructure and the cross-module `PaymentApi`.
4. `PublishedEvents` confirms the **Spring application event inside the JVM**, without proving broker delivery.

**Practical execution conditions:** requires the `ShopApplication` root, Spring Modulith Test, JUnit Jupiter, AssertJ, and Spring Boot Test dependencies. If the project has another `OrderStore` implementation/bean configuration that causes the context to attempt initializing a datasource, add an appropriately scoped profile/test configuration or switch to a DB integration test; a fake `@Bean` does not automatically prevent other production beans from being created.

Because `FakeOrders` and `StubPayments` are mutable beans in a **cached test context**, the example uses a **fresh UUID per test**, avoiding interference during sequential runs. When tests run in parallel, add per-test-ID isolation/reset or configure tests to avoid sharing mutable fixtures across concurrent runs. Do not sprinkle `@DirtiesContext` everywhere merely to avoid managing fake state.

### When Is This Not Yet a Strong Enough Module Test?

If the goal is checking interaction between `OrderPolicy` and `OrderStoreJDBC`, a fake store is no longer suitable. You must use the real adapter/persistence in an appropriate scope and a test database. **Do not equate “has a Spring context” with “used production collaborators.”**

## 6. Controlled Expansion: `DIRECT_DEPENDENCIES` and `ALL_DEPENDENCIES`

When the scenario changes from “what does `orders` do if `PaymentApi` returns true?” to “how do `orders` and the real implementation in `payments` coordinate?”, you have a valid reason to **expand to the exact dependency needed**, rather than reflexively using a full application context.

Spring Modulith provides bootstrap modes on `@ApplicationModuleTest`:

| Mode | Intended scope | Appropriate question |
| --- | --- | --- |
| `STANDALONE` | The module under test; other application modules are not automatically added simply because they are dependencies | Do internal beans + fake/mock boundaries work? |
| `DIRECT_DEPENDENCIES` | The module under test and the application modules it **directly depends on** | Does the `orders → payments` API connect to the real implementation? |
| `ALL_DEPENDENCIES` | The module under test and **its transitive dependencies** in the module graph | Does a use case spanning a module chain work in a suitably scoped context? |

**`ALL_DEPENDENCIES` does not mean every module in the entire application by default.** Independent modules or modules outside the tested module's dependency graph may still remain outside the context. Conversely, auto-configuration beans and `@Import` can influence context scope; inspect bootstrap logs when verifying.

### Example: Expanding by Exactly One Step

If the `payments` module has a `PaymentApplicationService implements PaymentApi` bean and its infrastructure is prepared for tests:

```java
// orders/internal/OrdersWithPaymentDependencyTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.payments.PaymentApi;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersWithPaymentDependencyTests {

    @Autowired OrderConfirmationService orders;
    @Autowired PaymentApi payments;

    @Test
    void bootsOrdersWithRealDirectDependency() {
        assertThat(orders).isNotNull();
        assertThat(payments).isNotNull();
    }
}
```

**This snippet is a test-structure example**, not self-contained to run: it requires a real `PaymentApi` implementation in `payments`, an `OrderStore` adapter or test bean, and `Clock`; if the payment implementation hits a DB, it requires a test datasource/schema or an intentional replacement port. Notably, `isNotNull()` only proves bean wiring, **not that a business path ran**. To test real collaboration, seed a payment test fixture in the settled state, call `orders.confirm(orderId)`, and assert the resulting state/event.

**Do not reuse `StubPayments` from Section 5 in a test claiming to check a “real direct dependency”**: doing so still tests only a stub, even though the mode changed to `DIRECT_DEPENDENCIES`. Inspect the actual bean list and bean origin to verify the test invokes the intended implementation.

### When to Use `ALL_DEPENDENCIES`?

For example `orders → payments → ledger`, where the test question also requires how `payments` uses `ledger` to verify payment status. In that case `ALL_DEPENDENCIES` can be a reasonable choice if every dependency is recognized and test infrastructure is ready:

```java
@ApplicationModuleTest(
        mode = BootstrapMode.ALL_DEPENDENCIES
)
class OrdersWithTransitiveDependenciesTests {
    // A real test must set up fixtures for orders,
    // payments, and the participating transitive modules.
}
```

**Do not widen the mode merely to resolve `NoSuchBeanDefinitionException` without understanding the cause.** If you need isolated testing, replace external module APIs with stubs; if you need to test real coordination, open the right dependency and provide matching fixtures. Widening scope without defining the verification question only trades a clear wiring error for a slower, harder-to-debug test.

### Modes Do Not Legitimize Architectural Violations

If `orders` imports `payments.internal.PaymentLedger`, replacing `STANDALONE` with `ALL_DEPENDENCIES` does not turn that import into a valid API. Check **dependency cycles, API exposure, and `allowedDependencies`** with `ApplicationModules.verify()`; module tests only verify bootstrap/collaboration behavior within the chosen scope.

## 7. Scenarios That Truly Need a Database, Broker, or Full Context

Narrowing bootstrap scope does not mean **never using integration tests**. There are questions that tests with fakes **cannot answer**:

| Scenario | Why is a fake-based module test insufficient? | Additional evidence required |
| --- | --- | --- |
| JDBC repository updates state properly and commits | `FakeOrders` only mutates an in-memory `Set` | DB integration with real SQL/schema/transactions |
| Transaction rolls back after an error in the second step | Mocks do not reproduce DB commit/rollback | Inspect DB state from a new transaction/connection |
| `@TransactionalEventListener(AFTER_COMMIT)` runs at the right moment | `PublishedEvents` can observe events before commit | Commit/rollback integration test |
| Spring Modulith externalizes `OrderConfirmed` to Kafka | In-JVM event does not equal a broker record | Kafka adapter + broker test |
| An API Gateway routes across multiple modules and security config | `STANDALONE` lacks the full runtime route | `@SpringBootTest` or appropriately wide integration scope |
| Application startup smoke test for the whole bean topology | Module-scoped tests do not start all app beans | Full-context smoke test |

### A Transaction Detail That Easily Creates False Greens

When the production service `OrderConfirmationService.confirm(...)` has `@Transactional` with a real persistence adapter, a test annotated with `@Transactional` at the test-class level **usually rolls back by default**. `service.confirm(...)` returning **does not necessarily mean the database committed**, because it may be participating in the transaction opened by Spring Test.

```java
// Integration test body template, not a standalone class.
// Assumes a real DB, schema, transaction manager,
// testOrders helper, and @Transactional service.
UUID id = testOrders.insertDraftWithSettledPayment();
service.confirm(id);

// Only end when a test-managed transaction exists:
TestTransaction.flagForCommit();
TestTransaction.end();

// Now read state via a new transaction/connection:
assertThat(testOrders.findStatus(id)).isEqualTo("CONFIRMED");
```

The test must import `org.springframework.test.context.transaction.TestTransaction` and live inside a test with a Spring Test-managed `@Transactional`. `testOrders` is an **illustrative helper**, not a Spring Modulith API. The rollback branch must run separately with `TestTransaction.flagForRollback()` and `end()`, then assert no changes committed.

**For Kafka/external event tests**, check the transaction-aware externalization adapter and an actual broker. `PublishedEvents.ofType(OrderConfirmed.class)` proves the event was published into the Spring context; **it does not prove** Kafka delivered it, the destination is right, or the consumer processed it. That extra layer is precisely why integration tests exist—not a reason for every unit scenario to bootstrap the full app.

### Do Not Use One Full Integration Test to Replace All Unit/Module Tests

An end-to-end test can take a long time and fail at many points. When it goes red, you do not immediately know whether the bug is in branch logic, Spring wiring, transactions, or the broker. Keep unit tests and small scoped module tests as **fault locators**; add focused integration tests for critical infrastructure boundaries.

## 8. Context Caching, `@DirtiesContext`, and State Leakage

One reason teams believe “every scenario must bootstrap the whole app” is seeing full-context tests run fairly fast thanks to caching. That can hold for **tests sharing the same Spring Test configuration**, yet it does not automatically give each test the right scope.

### Understanding Actual Cost

Spring TestContext **caches compatible application contexts**. Factors that alter the cache key or trigger rebuilds:

- Different combinations of `@SpringBootTest`, `@ApplicationModuleTest`, and context configurations.
- Different `@ActiveProfiles` and properties.
- Different `@Import`/`@TestConfiguration` and bean override/mock definitions.
- Certain customizers and test infrastructure configurations.
- `@DirtiesContext` marking a context dirty, causing it to close and rebuild.

**You cannot claim “100 `@SpringBootTest` methods = 100 context startups”** if contexts are cached; nor can you claim “`@ApplicationModuleTest` is always 10x faster” without profiling your project. The goal is **reducing unnecessary contexts and keeping failure scopes narrow**, not chasing fabricated timing numbers.

### Why Can Simulated State Leak Between Tests?

In the Section 5 test, `FakeOrders` and `StubPayments` are beans inside a cached context, holding `Set` state from previous tests. Using a fresh UUID per test limits collisions, but tests mutating global data, sequences, or global flags can become flaky.

Good strategies:

1. **Use immutable test data and a fixed clock** when appropriate.
2. **Reset fakes/repositories before each test** via `@BeforeEach` or controlled transaction rollback/cleanup.
3. **Use per-test unique IDs** to avoid collisions; never depend on execution order.
4. When parallel tests share a cached context, choose proper state isolation or restrict parallelism for suites with shared mutable fixtures.
5. Use `@DirtiesContext` only when the context's configuration/global state is genuinely altered and cannot be safely reset.

Putting `@DirtiesContext` on every test destroys cache benefits and increases total suite duration substantially; **yet isolation must never be sacrificed just to keep caching**. Prioritize deterministic tests and proactively check for state leakage.

### Tests “Unstable” Because of Profiles, Not Because Full Bootstrap Is Missing

If a module test fails because `DataSource` is missing in `STANDALONE`, that signals a **mismatch between scope and wiring**, not an automatic reason to launch the full app. Ask:

- Does the scenario need to test persistence?
- Can a fake be injected at `OrderStore` to test events/wiring?
- If persistence is needed, have the right test datasource/migrations been provided?
- Is an auto-configuration initializing an out-of-scope adapter?

**Fix wiring/fixtures according to the test's purpose**, rather than piling on mocks or widening scope until the context turns green without knowing what was verified.

## 9. Verifying Scope: Positive/Negative Probes and Quality Gates

When replacing `@SpringBootTest` with module tests, you need evidence that the suite **still catches the defects it is designed to catch**.

### Positive Probes — Testing Exactly What Belongs to the Scope

| Simulated change on a test branch | Test expected to fail |
| --- | --- |
| Remove `@Service` from `OrderConfirmationService` | Module test must report missing bean (unless test imports a replacement itself) |
| Change `payments.isSettled` check to always true | Unpaid-order unit test must fail |
| Omit publishing `OrderConfirmed` on successful confirmation | Module `PublishedEvents` assertion must fail |
| Change `orderId` in the emitted event | Module test filtering by `orderId` must fail |
| Prevent the JDBC adapter from committing | DB integration test must fail |
| Misconfigure the broker topic/route | Broker integration test must fail |

**Do not test directly on production branches.** Create a branch/simulated change, run the matching suite, observe the failure, then revert. A green test does not prove every bug is caught, but a well-designed negative probe verifies whether the test actually observes the behavior it guards.

### Negative Probes — Should Errors in Other Modules Affect This Test?

If you break a bean belonging solely to `inventory`, an `orders` `STANDALONE` test should not fail **solely because the inventory bean failed to initialize**, unless an unintended auto-configuration or import exists. This is a check of **scope isolation**, not a claim that a module test catches every application-wide error.

Conversely, a full-context smoke test **should fail** when an `inventory` bean fails to start; that is its job. Both opposite results are valid because the test questions differ.

### Architecture Verification Must Still Run Separately

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` detects supported module-graph/API violations, such as dependency cycles, illegal references into another module's internals, and `allowedDependencies` when declared. **A scoped module test can PASS even when code imports outside an API**; therefore, do not use runtime bootstrap tests in place of verification.

### CI: Let Each Test Layer Protect Its Own Responsibility

```text
Pull request
  |
  v
JUnit + Mockito: business branches
  |
  v
ApplicationModules.verify(): dependency rules
  |
  v
@ApplicationModuleTest STANDALONE: wiring/events within a module
  |
  v
DIRECT/ALL tests: when real collaboration is needed
  |
  v
DB/Broker integration: commit/rollback/wire contract
  |
  v
@SpringBootTest: smoke/full context for justified flows
  |
  v
Required quality gates PASS -> merge
```

With Maven, Surefire JUnit tests can run via `./mvnw -B -ntp test`; `*IT` integration tests typically require configuring/running Failsafe in the `verify` phase. With Gradle, check `test` and actual integration test suites/tasks. **Do not infer from a green build that every suite was discovered**: inspect test reports, executed counts, and required CI jobs.

If a heavy full-context test only needs to run before release, have an explicit strategy: **do not silently drop all end-to-end validation**, yet do not force every unit scenario to pay the startup cost of the whole application either.

## 10. Context Selection Checklist and Self-Check Exercises

### Checklist Before Choosing an Annotation

| Review question | Decision/verification |
| --- | --- |
| Does the scenario only test one class's logic? | Start with JUnit/Mockito, no Spring bootstrap |
| Are Spring injection/AOP/event infrastructure needed? | Consider `@ApplicationModuleTest` |
| Is the test placed in the right application module package? | Cross-check module discovery and bootstrap logs |
| Is `STANDALONE` sufficient for in-module collaboration? | Fake/mock out-of-boundary dependencies; do not mock all internals |
| Is a real API from a direct dependency module needed? | Use `DIRECT_DEPENDENCIES` with real fixtures |
| Are real transitive dependencies needed? | `ALL_DEPENDENCIES`, not equated with the full app |
| Does the test require DB commit/rollback? | Real DB/transaction manager and post-commit checks |
| Does the test require Kafka/externalization? | Broker/adapter integration test |
| Why is `@SpringBootTest` used? | Document the smoke/full-context scenario in the name/test doc |
| Is there context state leakage between tests? | Reset fixtures, unique IDs, check caching/parallelism |
| Is `@DirtiesContext` truly necessary? | Check cleanup options, avoid pointless rebuilds |
| Are module boundaries valid? | Run `ApplicationModules.verify()` separately |
| Does CI run the right suites? | Required checks and test reports show execution |
| Does each test state accurate conclusions? | Do not use `PublishedEvents` as proof of broker ACK |

### Exercise 1 — Testing Only a Rejection Condition

`OrderConfirmationService.confirm(id)` must throw if payment is not settled. A developer uses `@SpringBootTest` and spins up all of Kafka/DB.

**Question:** What is the smallest fix?

**Answer:** Use **JUnit + Mockito** for `PaymentApi`, `OrderStore`, publisher, and a fixed clock. Assert the exception and verify store/publisher are not invoked. No Spring context is needed.

### Exercise 2 — Need to Verify `PublishedEvents`

A unit test mocking `ApplicationEventPublisher` already PASSes, but the team wants to know if the event actually passes through Spring's application event infrastructure inside the `orders` module.

**Question:** What should be used?

**Answer:** `@ApplicationModuleTest` `STANDALONE` with the real service bean and `PublishedEvents`; fake boundaries as needed. There is no need to start the full app just to test Spring events.

### Exercise 3 — Payment Module Needs a Real Bean

The scenario needs to verify that `orders` invokes the real `PaymentApi` implementation of the `payments` module. `STANDALONE` currently uses `StubPayments`.

**Question:** How should it be changed?

**Answer:** Switch to `DIRECT_DEPENDENCIES`, **remove the `PaymentApi` stub**, use the real `payments` bean, and provide the necessary test fixtures/infrastructure. Changing only the mode while keeping the stub does not test real integration.

### Exercise 4 — Is `ALL_DEPENDENCIES` a Full Context?

`orders` has a transitive dependency on `ledger`, while the `recommendations` module is independent.

**Question:** Does `ALL_DEPENDENCIES` bootstrap `recommendations` by default?

**Answer:** **No.** It follows the dependency graph of the module under test. Do not assume every independent module is in scope.

### Exercise 5 — Cached Contexts

A team has 20 `@SpringBootTest` classes sharing the same configuration. A developer claims there will be at least 20 context startups.

**Question:** Is this claim necessarily true?

**Answer:** **No.** The Spring TestContext cache can reuse compatible contexts. Measure via test reports/bootstrap logs and check `@DirtiesContext`, profiles/bean overrides; even with good caching, still check whether the scope matches the goal.

### Exercise 6 — Fake Persistence + Transactions

`@ApplicationModuleTest` with `FakeOrders` sees the event and updates the `Set` successfully. The team asserts PostgreSQL commit and after-commit events work.

**Question:** What evidence is missing?

**Answer:** The test uses a fake and therefore has not verified **real DB transactions** or `AFTER_COMMIT`. A persistence integration test, real commit/rollback, and broker integration (if externalized) are required.

### Exercise 7 — Unit/Module Tests PASS, Yet `verify()` FAILs

A developer imports `payments.internal.PaymentLedger` into `orders`. Unit and module tests remain green.

**Question:** Should we replace all module tests with `@SpringBootTest` to catch this?

**Answer:** **No.** Run **`ApplicationModules.verify()`** and fix the module API/dependency. A full runtime context does not replace static architecture verification tools.

### Exercise 8 — When Is a `@SpringBootTest` Test Still Necessary?

The team just upgraded an important dependency and wants to verify the system-wide application context can bootstrap together with security, persistence, and message adapters under release configuration.

**Question:** Is using a full bootstrap wrong here?

**Answer:** **No.** This is a **legitimate full-context smoke/integration scenario**. It is only wrong when the same choice is applied to **every** small logic branch and used in place of narrowly scoped tests.

### Summary

Fixing **“Bootstrapping the entire application for every scenario”** does not mean banning `@SpringBootTest`, but **choosing the bootstrap level based on the verification question**: constructor/JUnit for logic, `@ApplicationModuleTest` `STANDALONE` for module-local wiring/events, `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` when real collaboration is required, and integration/full-context tests when a database, broker, or full app is needed.

In `SPRING_MODULITH_VERIFICATION_TESTING`, keep `ApplicationModules.verify()` as the **architecture** quality gate, `@ApplicationModuleTest` as the **module runtime** quality gate, and DB/broker tests guarding **transactions/externalization**. Check scope, test doubles, context caching, and CI test discovery before trusting a green badge. **A properly scoped test with precise assertions is usually far more valuable than a full-context test whose actual proof is unclear.**

## References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Fundamentals of Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [JUnit — User Guide](https://docs.junit.org/current/user-guide/)
