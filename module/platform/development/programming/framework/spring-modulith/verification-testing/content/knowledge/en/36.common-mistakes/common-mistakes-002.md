# Treating Module Tests as Unit Tests with Spring

A developer puts `@ApplicationModuleTest` on `OrderServiceTests`, mocks the repository and event publisher, and declares: “This is still a unit test, just adding Spring for convenient bean injection.” Then the developer uses the green test result to conclude that **the `orders` module bootstraps independently, dependency boundaries are valid, transactions work, and events are externalized**. Those conclusions are not proven by a few mock-invocation assertions.

The mistake of **“Treating module tests as unit tests with Spring”** stems from confusing **the unit under verification**, **the context initialization boundary**, and **the realism of collaborators**. In Spring Modulith, `@ApplicationModuleTest` tests an **application module within a Spring application context scoped to that module**; it does not magically become a pure unit test, nor does it automatically verify the broker, database, or system-wide architecture.

This lesson belongs to the **Common Mistakes** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module: practicing architectural boundary verification with `ApplicationModules`/dependency rules, applying `@ApplicationModuleTest`, testing events, databases, integrations, and CI quality gates to block invalid dependencies or regressions. The focus of this lesson is **choosing the right test level, configuring module bootstrap, writing meaningful assertions, and interpreting test results within their true limits**. The examples use a small order-approval flow; introductory Spring Modulith concepts are not repeated beyond what is needed to identify this mistake.

## 1. Three Testing Levels Frequently Equated

Suppose the `orders` module owns the “approve order” use case and publishes `OrderApproved`:

| Criterion | **Pure unit test** | **`@ApplicationModuleTest`** | **Full application integration test** |
| --- | --- | --- | --- |
| Direct subject | A single class/function and its input–output contract | Beans and collaboration **inside an application module** | Multiple integrated modules/infrastructure in the application |
| Spring context | **Not needed** | **Yes**, bootstrapped with module-scoped boundaries | Usually **has** an application-wide context |
| Typical test annotation | JUnit `@Test`, Mockito | Spring Modulith `@ApplicationModuleTest` | `@SpringBootTest` + integration configuration |
| Dependency collaborators | Mocks, stubs, fakes, or manually constructed value objects | Real beans inside the module and test doubles at chosen boundaries | Many real beans/infrastructure, possibly Testcontainers |
| Can verify | Branch logic, validation, interactions, mappers | Wiring, Spring configuration, module-local collaboration, Spring events, actually enabled infrastructure | DB transactions, brokers, multiple modules, end-to-end flows matching setup |
| Does not prove on its own | Spring wiring / transactions | Broker delivery, real DB commit, all modules working together | Valid module boundaries unless architecture verification is also run |
| Cost | Usually low, fast execution | Spring bootstrap cost; may load auto-configuration | Usually heavier and more complex |

**An annotation name does not determine the verification coverage of every side effect.** A module test using a fake repository is still valuable for checking Spring wiring, but it does not prove JDBC transactions; a module test using a real database can serve as a module-scoped integration test. You must inspect **the actual execution path**, not just the file name.

```mermaid
flowchart TD
    U["Unit test<br/>ApproveOrder + mocked port"] --> M["Module test<br/>orders Spring context"]
    M --> I["DB/broker integration test<br/>real adapters and transactions"]
    V["ApplicationModules.verify()<br/>static architecture"] -.-> M
    V -.-> I
```

This diagram is not a “bigger is better” hierarchy. Every test needs a **specific question to prove**. Verifying architecture via `ApplicationModules.verify()` sits on a different axis from testing runtime behavior and requires its own quality gate.

## 2. Illustrative Use Case with a Clear Module Boundary

Structure:

```text
com.example.shop
├── ShopApplication.java           # @SpringBootApplication, app root
├── orders
│   ├── OrderApproved.java          # event API of orders
│   └── internal
│       ├── ApproveOrder.java       # business service
│       └── OrderStore.java         # internal port
└── payments
    ├── PaymentApi.java             # another module's API (if needed)
    └── internal
        └── PaymentLedger.java      # must not be imported directly by orders
```

Event belonging to the `orders` module API:

```java
// orders/OrderApproved.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderApproved(
        UUID orderId,
        Instant occurredAt
) {}
```

Storage port and service:

```java
// orders/internal/OrderStore.java
package com.example.shop.orders.internal;

import java.util.UUID;

interface OrderStore {
    /** True only if the order transitions successfully from DRAFT to APPROVED. */
    boolean approveIfDraft(UUID orderId);
}
```

```java
// orders/internal/ApproveOrder.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderApproved;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class ApproveOrder {

    private final OrderStore orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    ApproveOrder(
            OrderStore orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    void approve(UUID orderId) {
        if (!orders.approveIfDraft(orderId)) {
            throw new IllegalStateException(
                    "Order cannot be approved");
        }

        events.publishEvent(
                new OrderApproved(orderId, clock.instant()));
    }
}
```

**Intentional scope of the example:** `ApproveOrder` is not annotated with `@Transactional` so that unit tests and module tests can be clearly illustrated using a fake store without a database. In a production application, saving an order and publishing an event typically require a **transaction boundary**; adding `@Transactional` must be paired with database/commit/rollback testing as covered in Section 7. Do not treat the snippet above as a complete production durability workflow.

`ApplicationEventPublisher` here is an in-JVM **Spring application event** publisher. It is not by itself a Kafka producer and does not prove externalization. `OrderStore` has no production implementation in this snippet because the lesson focuses on **how to test the module**, not building a persistence adapter.

## 3. A Real Unit Test: Constructor + Mockito, No Spring Context

If the question is “does an order that is no longer `DRAFT` publish an event?” or “does the event carry the expected timestamp?”, JUnit 5 and Mockito are all you need:

```java
// orders/internal/ApproveOrderUnitTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.*;

import com.example.shop.orders.OrderApproved;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;
import org.mockito.ArgumentCaptor;

class ApproveOrderUnitTests {

    private static final Instant NOW =
            Instant.parse("2026-11-26T02:00:00Z");

    private final OrderStore store = mock(OrderStore.class);
    private final ApplicationEventPublisher events =
            mock(ApplicationEventPublisher.class);

    private final ApproveOrder service = new ApproveOrder(
            store,
            events,
            Clock.fixed(NOW, ZoneOffset.UTC));

    @Test
    void approvedOrderPublishesCorrectEvent() {
        UUID id = UUID.randomUUID();
        when(store.approveIfDraft(id)).thenReturn(true);

        service.approve(id);

        ArgumentCaptor<OrderApproved> captured =
                ArgumentCaptor.forClass(OrderApproved.class);
        verify(events).publishEvent(captured.capture());

        assertThat(captured.getValue().orderId()).isEqualTo(id);
        assertThat(captured.getValue().occurredAt()).isEqualTo(NOW);
        verify(store).approveIfDraft(id);
    }

    @Test
    void rejectedOrderDoesNotPublish() {
        UUID id = UUID.randomUUID();
        when(store.approveIfDraft(id)).thenReturn(false);

        assertThatThrownBy(() -> service.approve(id))
                .isInstanceOf(IllegalStateException.class);

        verifyNoInteractions(events);
    }
}
```

This is a **pure unit test** even though the service has `@Service`. The `@Service` annotation does not force the constructor to be invoked through Spring. The test instantiates `ApproveOrder` directly, mocks collaborators, and uses `Clock.fixed`, making the outcome deterministic without starting the Spring container.

**Valid conclusion:** the order-approval condition logic and event-publishing call in this class behave properly across the two tested scenarios.

**Must not be concluded:** that the `ApproveOrder` bean is component-scanned, that `Clock` has a bean in Spring, that transactions work, that `OrderStore` is wired properly in production, that Spring event listeners receive the event, or that module boundaries are protected.

### Why Avoid Using `@SpringBootTest` to Run These Two Assertions?

It can pull up the datasource, security, scheduling, or integration adapters just to check an `if` branch. When the test fails because a broker is not running, the developer may waste time investigating a dependency **unrelated to the unit test's goal**. Separating unit tests keeps feedback fast and failure pinpointing accurate.

## 4. A Proper Module Test: Has a Spring Context and Verifies In-Module Collaboration

If the question is “is `ApproveOrder` bootstrapped by Spring within the `orders` scope and does the event appear in the Spring event infrastructure?”, use `@ApplicationModuleTest`:

```java
// orders/internal/ApproveOrderModuleTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.orders.OrderApproved;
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
import org.springframework.context.annotation.Primary;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(ApproveOrderModuleTests.Fixture.class)
class ApproveOrderModuleTests {

    @Autowired ApproveOrder service;
    @Autowired FakeStore store;

    @Test
    void modulePublishesSpringEvent(PublishedEvents published) {
        UUID id = UUID.randomUUID();
        store.addDraft(id);

        service.approve(id);

        assertThat(
                published.ofType(OrderApproved.class)
                        .matching(e -> e.orderId().equals(id))
        ).hasSize(1);
    }

    @Test
    void invalidTransitionDoesNotEmitSpringEvent(
            PublishedEvents published) {
        UUID absentId = UUID.randomUUID();

        assertThatThrownBy(() -> service.approve(absentId))
                .isInstanceOf(IllegalStateException.class);

        assertThat(
                published.ofType(OrderApproved.class)
                        .matching(e -> e.orderId().equals(absentId))
        ).isEmpty();
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Fixture {
        @Bean
        @Primary
        FakeStore orderStore() {
            return new FakeStore();
        }

        @Bean
        Clock clock() {
            return Clock.fixed(
                    Instant.parse("2026-11-26T02:00:00Z"),
                    ZoneOffset.UTC);
        }
    }

    static final class FakeStore implements OrderStore {
        private final Set<UUID> draftIds =
                ConcurrentHashMap.newKeySet();

        void addDraft(UUID id) {
            draftIds.add(id);
        }

        @Override
        public boolean approveIfDraft(UUID id) {
            return draftIds.remove(id);
        }
    }
}
```

Conditions for this example to work in a project:

- `ShopApplication` is at the root of the Spring Boot/Modulith application, and the `orders` module is discovered from the test's package.
- Compatible versions of Spring Modulith Test, Spring Boot Test, JUnit Jupiter, and AssertJ dependencies are present.
- No auto-configuration outside the scope of the example forces a datasource/broker to start without providing the necessary test configuration.
- `FakeStore` is a `@Primary` bean used **in the test context**, not an implementation shipped to production.

**New evidence compared to a unit test:** Spring creates `ApproveOrder` via dependency injection, the real `ApplicationEventPublisher` in the context receives the event, and `PublishedEvents` observes the event published within the module test scope.

**Evidence still missing:** there is no production database, no real transaction commit, and no broker. The fake store only proves collaboration across the **port**; it does not prove JDBC/JPA mappings, locking, or rollback. Hence `ModuleTests` is a more accurate name than `UnitTests`.

### Place Fakes Intentionally at Boundaries

The fake `OrderStore` here only stands in for **an infrastructure layer unrelated to the goal of testing Spring wiring/events**. You should not replace **every service inside the `orders` module itself** with mocks and then conclude that module integration works, because key beans will never actually run.

If the module already has a component-scanned `@Repository`/JPA production adapter, even with a `@Primary` fake, the production infrastructure bean **may still be instantiated** and demand a datasource. In that case, you need a test profile/slice/configuration excluding unrelated adapters, or move to a module test with a real database — do not assume `@Primary` will suppress all other auto-configurations.

## 5. Bootstrap Mode: The Core Concept Missed by “Unit Tests with Spring”

`@ApplicationModuleTest` determines the application module from the test's package location and bootstraps **a module-scoped context**, rather than launching all other modules by default like a full application test.

Modes supported by Spring Modulith in appropriate versions:

| Mode | Intended scope | When to use |
| --- | --- | --- |
| `STANDALONE` | The module under test, without pulling business dependency modules into the context | Testing internal collaboration; replacing external boundaries with needed fakes/mocks |
| `DIRECT_DEPENDENCIES` | The module under test **and its direct dependency application modules** | Testing an adjacent module-to-module contract with real beans |
| `ALL_DEPENDENCIES` | The module under test and its transitive dependency modules | Testing a flow across a real dependency chain when clearly justified |

The default is typically `STANDALONE`. Example switching to testing direct dependencies:

```java
// In Spring Modulith versions providing the corresponding BootstrapMode:
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersWithDirectDependenciesTests {
    // Inject real beans belonging to orders and its direct dependencies.
}
```

**Do not assume `ALL_DEPENDENCIES` = application-wide `@SpringBootTest`**. It expands the scope along **the dependency graph of the module under test**, not necessarily bootstrapping every unrelated module; framework version, discovery, and test auto-configuration also affect the context.

### Two Opposite Mistakes

**Mistake A: always using `STANDALONE` while ignoring missing beans.** A developer mocks `PaymentApi` and `InventoryApi`, the `orders` test PASSes, and they declare that integration with `payments`/`inventory` has been verified with real beans. In reality, the test only checked `orders` working against **test doubles**.

**Mistake B: switching every module test to `ALL_DEPENDENCIES` “to avoid mocking.”** This can open a huge context, slow down tests, and turn infrastructure failures from other modules into hard-to-diagnose failures. Broad modes should only be used when the test question genuinely requires that collaboration.

### Do Not Use Bootstrap Mode to “Fix” Invalid Dependencies

`DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` does not legitimize a module cycle or an illegal non-API import. That is the job of **`ApplicationModules.verify()`** against published module boundaries. If a bean is missing because `orders` imports `payments.internal`, fix the dependency design rather than blindly widening test scope.

### How to Prove Module Scope in Practice

When debugging, inspect the Spring Modulith Test bootstrap logs and the list of discovered modules, comparing them against `@ApplicationModuleTest(mode=...)` and the test's package location. If an out-of-scope bean appears via auto-configuration or an arbitrary `@Import`, account for its origin; **do not treat every bean in the context as proof of a valid module graph**.

## 6. Over-Mocking Turns a Module Test into an “Expensive Unit Test”

Consider an `orders` module with a bean chain:

```text
OrderApprovalFacade
  -> OrderPolicy
  -> OrderStore
  -> ApplicationEventPublisher
```

If the test replaces `OrderPolicy`, `OrderStore`, and the event publisher with mocks, then calls `OrderApprovalFacade`, nearly all meaningful collaboration has been stripped out. The test may still bootstrap Spring, yet the assertion is merely “facade called mock X once.” That is a **unit-interaction test wrapped in a Spring context**, not stronger evidence of module wiring or overall behavior.

### Choosing Test Doubles by Responsibility

| Component | Module test goal | Appropriate choice |
| --- | --- | --- |
| `OrderPolicy` inside `orders` module | Verify policy and real wiring | Prefer **real bean** |
| `OrderStore` accessing DB | Test only events/wiring, not persistence | In-memory fake with documented limitations |
| `OrderStore` accessing DB | Test transactions/repository queries | **Real adapter + database** |
| `PaymentApi` from another module | Test `orders` independently | Mock/fake at the **module boundary** |
| `PaymentApi` from a direct dependency module | Verify real contract and wiring between two modules | `DIRECT_DEPENDENCIES` + real bean |
| `ApplicationEventPublisher` | Verify Spring event publication | **Keep real bean**, use `PublishedEvents` |
| Kafka producer/AMQP adapter | Verify wire payload and broker ACK | Broker integration test, not just mocks |

Pragmatic rule: **keep real collaborators inside the scope under verification, and substitute boundaries outside the test's goal**. A test using mocks/fakes is not wrong; what is wrong is **claiming guarantees beyond what actually ran**.

### `@MockitoBean`/`@MockBean` Is Not a “Make Module Test Pass Button”

In supported Spring Framework/Spring Boot versions, tests can use `@MockitoBean` to replace beans in the context; older Spring Boot versions use `@MockBean`. Choose the annotation matching **your running version**, rather than copying blindly and leaning on it to mask every dependency. Spring Boot has shifted toward Spring Framework's Mockito bean support in newer releases.

Example of valid intent:

```java
// Illustrates intent; a real test must have the PaymentApi interface
// and use the mock annotation appropriate for your version.
@ApplicationModuleTest
class OrdersWithPaymentBoundaryTests {
    // A mock PaymentApi belonging to a module outside orders
    // allows testing internal orders logic independently.
}
```

However, if `OrderPolicy` — the very class under test — is also replaced with a mock, the test result no longer proves the real policy works. During PR reviews, require a small table: **which beans are real, which are fake/mocked, and why**.

### Why Can a Module Test Fail Even When Unit Tests PASS?

Unit tests instantiate objects directly via `new` and do not need Spring beans. A module test can reveal:

- `@Service` missing component scan or placed in the wrong package.
- A constructor dependency lacking a bean in the bootstrap scope.
- Two beans of the same type missing a qualifier or explicit selection.
- Module `@Configuration` missing properties or failing bean creation.
- Transaction/AOP proxies and configuration differing from assumptions made in direct constructor calls.

These failures can be **precisely the added value of a module test**. Still, if a test fails because a bean from another module is missing, analyze the **module boundary** and test objective instead of reflexively switching to a full `@SpringBootTest`.

## 7. Transactions: A Spring Context Does Not Automatically Guarantee Commit/Rollback Is Tested

A common misconception: “We have `@ApplicationModuleTest` and `@Transactional`, so transactions are definitely right.” Not true — you need to know which transaction is open, whether it committed, and which phase event listeners run in.

### Distinguishing Three Conditions

| Condition | Evidence | Appropriate test |
| --- | --- | --- |
| Spring event published in JVM | `PublishedEvents` sees the event | Module test |
| Database updated and **committed successfully** | Read state from a new transaction/connection | DB integration test |
| `@TransactionalEventListener(AFTER_COMMIT)` or externalization runs after commit | Observe listener/target **after a real commit** | Transaction boundary + integration test |

For example, suppose the production service replaces the fake `OrderStore` with a JDBC/JPA adapter and puts `@Transactional` on the application service. **A module test where `PublishedEvents` sees `OrderApproved` does not prove a JDBC commit** — a Spring event can be published mid-transaction and the transaction can still roll back.

### The Test-Managed Transaction Trap

```java
// Anti-pattern: easy to misinterpret if expecting after-commit to run
// before the test ends.
@ApplicationModuleTest
@Transactional
class MisleadingTransactionTests {
    @Test
    void eventObservedButNoCommitYet(PublishedEvents events) {
        // service.approve(...) runs inside the transaction opened by the test.
        // PublishedEvents can see the application event.
        // The transaction is still open; Spring Test normally rolls back
        // at the end of the test, so AFTER_COMMIT is not proven yet.
    }
}
```

Here `@Transactional` refers to `org.springframework.transaction.annotation.Transactional`. This snippet **only illustrates the scenario**, not a runnable test class: service, store, database beans, and assertions are omitted.

With a real database/transaction manager in an integration test, you can explicitly end the test transaction using Spring's `TestTransaction`:

```java
// Sample @Test body inside a class with @Transactional
// and a real transaction manager + database:
UUID orderId = testOrders.insertDraft();

service.approve(orderId);
TestTransaction.flagForCommit();
TestTransaction.end(); // test-managed transaction genuinely COMMITS

// Use a new connection/transaction to read the committed state.
assertThat(testOrders.findState(orderId)).isEqualTo("APPROVED");
// If there is an AFTER_COMMIT listener, verify its behavior separately here.
```

`testOrders` is a **custom test fixture/repository helper**. This snippet does not use `FakeStore` from Section 4 and does not test Kafka on its own; it demonstrates how to establish a **real commit boundary**. To test rollback, write a separate case using `TestTransaction.flagForRollback()` and `end()`, then read state from another transaction.

**Note:** if the test itself has an outer `@Transactional`, a service with default propagation may join the test's transaction. The service method returning normally **does not mean the outer transaction committed**. If a listener is marked `AFTER_COMMIT`, the test must actually commit to expect it to run.

### Do Not Mix Fakes and Real Persistence into a Single Conclusion

The module test in Section 4 with `FakeStore` only proves that the fake mutates an in-memory ID set. Even with a Spring container and `PublishedEvents`, it **does not prove consistency between the database and the event**. Add tests using the real persistence adapter and transaction manager whenever business requirements demand atomicity.

## 8. `PublishedEvents` Is Not Proof That the Broker Received a Message

Spring Modulith provides `PublishedEvents` to assert application events published within the JVM:

```java
assertThat(
        published.ofType(OrderApproved.class)
                .matching(e -> e.orderId().equals(orderId))
).hasSize(1);
```

Valid assertion: `OrderApproved` was published by the **Spring application event publisher** and observed by the test infrastructure.

Invalid assertion: “Kafka persisted the event, and the consumer received and processed it.” Proving those claims requires their respective test layers:

```mermaid
flowchart TD
    A["@ApplicationModuleTest<br/>PublishedEvents"] -->|"published in JVM"| B["Spring application event"]
    B --> X["Spring Modulith externalization adapter"]
    X --> K["Broker: Kafka/AMQP"]
    K --> C["Consumer"]
    A -.->|"does NOT prove on its own"| K
    A -.->|"does NOT prove on its own"| C
```

If an event is selected for externalization via `@Externalized` or another selection configuration, a passing `PublishedEvents` test still does not prove:

- The externalization adapter is installed and enabled in the context.
- The selector routed the event to the right destination.
- The serializer produces the expected wire format/headers/key contract.
- The business transaction commits and the publication is durably recorded.
- The broker acknowledges successfully, or publications recover after failure.
- The consumer handles the side effect.

That is not a “weakness” of `@ApplicationModuleTest`; it is simply a **different test objective**. A broker integration test with the real adapter verifies event delivery and payload, while a consumer integration test verifies receiving-side behavior.

### Do Not Use Full Integration to Test Everything at Once

Conversely, you do not need to spin up Kafka Testcontainers just to prove `ApproveOrder` throws an exception when `approveIfDraft` returns false. When a massive test fails, it is hard to tell whether logic, Spring wiring, transactions, or the broker caused it. A good test suite **targets specific observable boundaries** and separates tests with minimal overlap.

## 9. Triage Module Test Failures Instead of “Adding Mocks Until Green”

When `@ApplicationModuleTest` fails to start its context, do not assume a unit test failed. This is usually a signal that test scope or wiring has an issue.

| Symptom | Question to check | Appropriate action |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for `PaymentApi` | Is this a bean in another module or missing configuration? | Test boundary with a mock or switch to `DIRECT_DEPENDENCIES` with justification |
| `NoUniqueBeanDefinitionException` | Are there multiple implementation beans in the module? | Use a qualifier/select the bean per design |
| Datasource cannot connect | Is the test pulling in DB auto-configuration when the goal is only events? | Fake the right port or provide a real test database |
| Context pulls in too many modules | Did the mode or `@Import` widen the scope? | Keep `STANDALONE` if cross-module integration is unnecessary |
| `PublishedEvents` sees no event | Did the service actually publish? Did the test hit the right branch? | Inspect the flow and event type/fixture; don't blame Kafka immediately |
| Event seen in test, but after-commit listener did not run | Has the test-managed transaction committed/rolled back yet? | Check listener phase and transaction boundary |
| Unit PASSes, module test fails on `@Configuration` | Is there a context/wiring issue rather than a business branch bug? | Investigate bean scanning/conditions/properties |
| Module test PASSes, architecture test FAILs | Is there a boundary-violating dependency runtime tests missed? | Fix module graph/API guided by `verify()` |

### Meaningful Negative Probes

A test is only trustworthy when it fails under the defects it claims to guard against:

1. On a **test branch**, remove `@Service` from `ApproveOrder` and run the module test. If injection loses its bean, the test should fail on context/wiring (unless the test explicitly imports/creates the bean another way).
2. Change `approveIfDraft` in the fake to always return false in a test expecting a success event. The `PublishedEvents` assertion must fail.
3. Introduce an architecturally invalid `orders → payments.internal` import into the code (which still compiles) and run `ApplicationModules.verify()`. The architecture test must fail, even though an isolated module test might not catch it.
4. In a dedicated DB integration test, force a rollback after publishing the Spring event and verify **no externalized event succeeds** for an uncommitted business fact.

Perform intentional probes and revert them before merging. This verifies **the test is sensitive to the class of failure it claims to guard**, rather than blindly trusting a green badge.

### Do Not Substitute `@ApplicationModuleTest` for `ApplicationModules.verify()`

Add a standalone JUnit architecture test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {
    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks applicable architectural/module-graph rules, such as cycles, internal API access, and `allowedDependencies` when declared; it **does not require starting a full business Spring context**. `@ApplicationModuleTest` tests runtime context/module collaboration; **the two complement rather than replace each other**.

## 10. CI Quality Gate: Invoke the Right Test Names and Expect the Right Evidence

A CI pipeline for this module should keep the layers distinct:

```text
Pull request
    |
    v
Pure unit tests (JUnit + Mockito, no Spring)
    |-- ApproveOrderUnitTests
    |
    v
Architecture verification
    |-- ModularityTests -> ApplicationModules.verify()
    |
    v
Spring Modulith module tests
    |-- ApproveOrderModuleTests -> @ApplicationModuleTest
    |-- context wiring, PublishedEvents, module collaboration
    |
    v
Database transaction tests (when scope requires)
    |-- commit/rollback + real persistence adapter
    |
    v
Broker integration tests (when externalization requires)
    |-- route/payload/headers/ack with a real broker
    |
    v
Required CI checks PASS -> allow merge
```

With Maven, the test phase command may be:

```bash
./mvnw -B -ntp test
```

With Gradle:

```bash
./gradlew test --no-daemon
```

**These commands are usage examples, not commands executed while authoring this lesson.** For tests named `*IT`, Maven Failsafe or a dedicated Gradle `integrationTest` suite may require different configuration and task/lifecycle invocations. CI must **verify test reports for each test layer** rather than assuming from `BUILD SUCCESS` that every test type ran.

### Review Checklist Before Calling a Class a “Module Test”

| Question | Expected evidence |
| --- | --- |
| Does the test actually open a Spring context? | `@ApplicationModuleTest` and bootstrap logs confirmed |
| Is the test package inside the module under test? | Located in `orders`, not mistakenly at the wrong root |
| Is the bootstrap mode justified? | `STANDALONE`/direct/all matching the target scope |
| Are key internal beans kept real? | Policy/services under test are not all mocked out |
| Which boundaries use test doubles? | Clear breakdown of real vs. fake/mock beans |
| Does `PublishedEvents` assert both type and payload? | Not merely counting total events |
| Are conclusions bounded by evidence? | No claiming broker/DB commit from fake-based tests |
| Do transaction-sensitive behaviors actually commit? | Real DB + transaction boundary tests |
| Are architecture rules checked separately? | `ModularityTests` runs in CI |
| Do integration tests actually execute? | Test reports/required jobs verified |
| Do failing tests block merges? | CI required checks, no swallowed exceptions/skips |

A helpful naming convention: **`ApproveOrderUnitTests`**, **`ApproveOrderModuleTests`**, **`OrderPersistenceIT`**, and **`OrderExternalizationKafkaIT`**. Names do not add guarantees by themselves, but they help reviewers set accurate expectations and verify test discovery in build tools.

## 11. Applied Exercises and Answers

### Exercise 1 — Has a Spring Annotation, So It's a Module Test?

`ApproveOrder` has `@Service`. The test calls `new ApproveOrder(mockStore, mockPublisher, fixedClock)` without opening a context.

**Question:** Is this an `@ApplicationModuleTest`?

**Answer:** **No.** This is a **pure unit test**. A Spring annotation on a production class does not turn a direct constructor call into a module test.

### Exercise 2 — Mocking the Event Publisher and Claiming Broker Delivery

A developer runs `verify(mockPublisher).publishEvent(any())` and declares externalization works.

**Question:** What evidence is missing?

**Answer:** Neither real Spring event infrastructure, externalization adapter, transactions, routing, serializer, nor the broker was tested. The unit test only proves interaction with a mock.

### Exercise 3 — Module Test Using `FakeStore`

`@ApplicationModuleTest` injects `ApproveOrder`, uses `FakeStore` and `PublishedEvents`; all assertions PASS.

**Question:** Has it proven JDBC transactions work properly?

**Answer:** **No.** The test verifies Spring wiring and in-JVM events, but has no real database/transaction manager. A dedicated persistence/transaction integration test is needed.

### Exercise 4 — Missing Bean from Another Module

`@ApplicationModuleTest` in `STANDALONE` mode fails because there is no bean for `payments.PaymentApi`.

**Question:** Is `@SpringBootTest` the only solution?

**Answer:** **No.** If you want to test `orders` independently, provide a mock/fake at the `PaymentApi` boundary. If you want to test real collaboration, consider `DIRECT_DEPENDENCIES` with proper configuration. Do not open the full context reflexively.

### Exercise 5 — Enabling `ALL_DEPENDENCIES` and Assuming Full App

A developer switches mode to `ALL_DEPENDENCIES` and claims every module and infrastructure piece has been verified.

**Question:** Why is this conclusion wrong?

**Answer:** That mode expands scope along the **transitive dependencies of the module under test**, which is not by default equivalent to every independent module plus broker/DB integrations. Inspect bootstrap logs and check the actual infrastructure.

### Exercise 6 — Auto-Rolling-Back Test Transaction

A test has `@Transactional`; `PublishedEvents` sees `OrderApproved`, but the `@TransactionalEventListener(AFTER_COMMIT)` has not run.

**Question:** Can we conclude the after-commit listener is broken?

**Answer:** **Not yet.** The test-managed transaction may still be open and roll back by default. Explicitly commit using `TestTransaction` in an integration test with a real transaction manager and observe the listener.

### Exercise 7 — Unit Test PASSes, Module Verify FAILs

A developer imports `payments.internal.PaymentLedger` into `orders`. Unit tests and module tests still PASS, but `ApplicationModules.verify()` FAILs.

**Question:** Should we fix the test or fix the code?

**Answer:** Inspect the invalid dependency and **fix the module API/direction**, rather than disabling architecture rules. Runtime tests do not replace module-graph analysis.

### Exercise 8 — CI Runs Only Unit Tests

The pipeline runs only `ApproveOrderUnitTests`, skipping `ApproveOrderModuleTests` and `ModularityTests`.

**Question:** Can we claim Spring Modulith boundaries have been verified?

**Answer:** **No.** CI lacks both Spring module context tests and architecture verification. Require running the appropriate tasks/test suites and inspect reports confirming they executed.

### Practical Summary

**`@ApplicationModuleTest` is not “a unit test with Spring added.”** It initializes a **module-scoped Spring context** to test bean wiring and collaboration within the chosen scope. Pure unit tests remain best for isolated logic; module tests shine for internal Spring/module integration; databases, brokers, and transactional delivery require corresponding infrastructure tests.

To avoid confusion, specify **scope, bootstrap mode, real/mock/fake beans, and what needs to be proven before writing assertions**. Use `PublishedEvents` to verify Spring events, `ApplicationModules.verify()` to guard dependency rules, integration tests to check commits and brokers, and require **the necessary layers to actually run in CI**. That is how the `SPRING_MODULITH_VERIFICATION_TESTING` module turns test names into trustworthy evidence instead of misleading labels.

## References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Spring Framework — Transaction Management for Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework — MockitoBean and MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [JUnit 5 — User Guide](https://docs.junit.org/current/user-guide/)
- [Mockito — Documentation](https://site.mockito.org/)
