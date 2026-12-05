# Key API Classes and Annotations You Will Encounter in Modules

Spring Modulith does not require writing an entirely new style of Spring Boot. An application still uses `@SpringBootApplication`, `@Service`, `@Component`, `ApplicationContext`, and familiar Spring mechanisms. Spring Modulith adds **module-level APIs and annotations** to answer the questions: *which modules exist, what is the public interface, which dependencies are allowed, and how do we verify them?*

When writing tests, you will encounter names such as `ApplicationModules`, `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`. When designing event communication, you will see `@ApplicationModuleListener` alongside `@EventListener` or `@TransactionalEventListener`. These names are easily confused because some belong to the **architectural model**, some to **Spring TestContext**, and some to **runtime event handling**.

This lesson belongs to the **Introduction** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Its goal is to provide a self-contained API/annotation map so you can verify architectural boundaries with `ApplicationModules` and dependency rules, write `@ApplicationModuleTest`, test events, databases, and integrations, and combine checks into a **CI quality gate** to prevent invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify an API or annotation as a tool for **module modeling**, **structural verification**, **behavioral testing**, **event communication**, or **Spring infrastructure**.
2. Recall the purpose and package location of `ApplicationModules`, `@ApplicationModule`, and `@NamedInterface`.
3. Use `ApplicationModules.of(...).verify()` to check dependency relationships across application modules.
4. Choose the right bootstrap mode for `@ApplicationModuleTest` and use `PublishedEvents` to verify emitted events.
5. Explain the differences between `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
6. Know when to add `Scenario`, database/transaction tests, and integration tests rather than checking only published events.
7. Read a code snippet using these annotations and identify **which contracts are verified and which still lack evidence**.

## 2. Quick Reference Map of Key Names

| Name | Common package | Primary role | Where used? |
|---|---|---|---|
| `ApplicationModules` | `org.springframework.modulith.core` | Builds application module model and verifies architectural rules | JUnit architecture test or analysis tool |
| `@ApplicationModule` | `org.springframework.modulith` | Declares metadata for an application module, such as `allowedDependencies` | Typically in the module's `package-info.java` |
| `@NamedInterface` | `org.springframework.modulith` | Intentionally exposes an interface from a module subpackage | `package-info.java` in the subpackage to expose |
| `@ApplicationModuleTest` | `org.springframework.modulith.test` | Boots a module-scoped Spring TestContext | Test class inside the module's package |
| `ApplicationModuleTest.BootstrapMode` | `org.springframework.modulith.test` (nested type) | Selects how module scope expands during testing | `mode` attribute of `@ApplicationModuleTest` |
| `PublishedEvents` | `org.springframework.modulith.test` | Observes and filters events published during a test | Test method parameter or test-support-injected object |
| `Scenario` | `org.springframework.modulith.test` | Expresses stimulus and waiting for outcomes in event/async tests | Tests needing synchronization on events or state |
| `@ApplicationModuleListener` | `org.springframework.modulith.events` | Module-style listener with transactional and asynchronous semantics | Event consumer method |
| `@EventListener` | `org.springframework.context.event` | Listens to Spring application events | Listener method inside a Spring bean |
| `@TransactionalEventListener` | `org.springframework.transaction.event` | Listens bound to a transaction phase | Listeners requiring explicit transaction boundaries |
| `ApplicationEventPublisher` | `org.springframework.context` | Publishes Spring application events | Producer inside a service |
| `@SpringBootTest` | `org.springframework.boot.test.context` | Creates a Spring Boot application test context | Integration or system testing |

**How to read this table:** names beginning with `org.springframework.modulith` belong to Spring Modulith; `@EventListener`, `@TransactionalEventListener`, and `ApplicationEventPublisher` are **Spring Framework APIs**, while `@SpringBootTest` is a **Spring Boot Test** API. They work together yet serve distinct functions.

This table uses common Spring Modulith packages; Spring Boot/Modulith versions may adjust APIs or configuration details. In real projects, let your dependency management define compatible versions and verify imports against that version.

## 3. Grasp the Model Before Reading Annotations

Suppose we have a retail application:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   ├── ReservationStatus.java
│   └── internal
│       └── ReservationRecorder.java
└── payments
    ├── PaymentApi.java
    └── internal
        └── PaymentRepository.java
```

With **default** detection, packages `orders`, `inventory`, and `payments` directly beneath the application's root package are three application modules. Types in each module's root package belong to its conventional public interface; subpackages such as `orders.internal` remain internal unless intentionally exposed.

Here is the crucial insight: **an application module is not a Spring bean**. Modules are boundaries for code organization and dependencies; Spring's `ApplicationContext` is the container managing runtime beans. In a modular monolith, multiple modules typically share one JVM and one `ApplicationContext`.

Two graphs to distinguish:

```mermaid
flowchart LR
    subgraph Architecture["Inter-module dependency"]
        Inventory["inventory"] -->|"OrderSubmitted type"| Contract["orders::events"]
    end
```

```mermaid
flowchart LR
    subgraph Runtime["Runtime event flow"]
        Producer["orders producer"] --> EventBus["Spring event publisher"]
        EventBus --> Consumer["inventory listener"]
    end
```

In the **source-code dependency** graph, `inventory` references the event type exposed by `orders`. In the **runtime** graph, data flows from producer `orders` to consumer `inventory`. Never infer one direction from the other.

## 4. ApplicationModules: The Structural Verification API

### 4.1. What Is It Used For?

`ApplicationModules` is an API in Spring Modulith's **core** package. It builds a model of detected application modules in the application. Calling `verify()` checks supported architectural rules, typically including:

- No **cyclic dependencies** between application modules.
- Modules do not reference types in **internal parts** of other modules.
- Dependency relationships conform to `allowedDependencies` or corresponding declared rules.

Example architecture test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void modulesFollowArchitecturalRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the Spring Boot application class placed in `com.acme.shop`.

### 4.2. What Does It Verify, and What Does It Not Verify?

| Verifiable against module model | Not proven automatically |
|---|---|
| Dependency relationships across detected types/code | Prices, quantities, or business states are calculated accurately |
| Access to public API vs. internal packages | A Spring bean will be created in every runtime profile |
| Whether one module may depend on another | Consumers processed the event successfully |
| Cyclic dependencies under supported rules | SQL transaction commits, locking, or retries behave properly |

This test runs via JUnit yet **does not need to boot the full Spring Boot `ApplicationContext`** to invoke use cases. It analyzes the architectural model; it does not replace behavioral testing.

If `verify()` passes while a module still calls the wrong use case logic, there is no contradiction: the two tests ask different questions. Conversely, a passing `@SpringBootTest` does not prove there are no improper references into `internal`.

### 4.3. Pay Attention to Module Detection Scope

When a project customizes module detection, verification is meaningful only if **intended modules are actually included in the model**. Never look at a PASS line and assume every expected package was checked.

When suspecting a rule is being bypassed, introduce a **temporary** violation on a test branch—for instance, giving `inventory` a field of type `orders.internal.OrderRepository` (ensuring the type compiles in Java). If the test stays green, inspect the module detector, configuration, and whether the test actually executed in the pipeline.

Never leave intentional violations on the main branch.

## 5. @ApplicationModule: Declaring Dependency Contracts

### 5.1. Location and Meaning

`@ApplicationModule` is normally placed in `package-info.java` at the root package of an application module. An important attribute for boundary verification is `allowedDependencies`.

Example file `com/acme/shop/inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

Meaning:

- `inventory` is designed to reference the `events` interface exposed by `orders`.
- `inventory` may not arbitrarily depend on APIs outside the allowed list, such as `payments`, when this rule is enforced.
- Allowing `orders::events` **does not grant access** to `orders.internal.OrderRepository`.

This is an **application-module-level rule**, not a new visibility rule in the Java compiler. A rule-breaking reference may still compile in Java while being flagged by architecture tests.

### 5.2. Do Not Confuse a Public Type with a Valid Dependency

Suppose `payments.PaymentApi` is public and `inventory` can import it in Java. If `inventory`'s `allowedDependencies` permits only `orders::events`, that import is still a dependency outside the allowed list.

Conversely, allowing `inventory` to depend on `orders::events` does not mean it can access arbitrary `public` types inside `orders`'s internal subpackages.

Therefore evaluate **two separate conditions**:

1. Does the target type belong to an exposed API or named interface?
2. Is the source module allowed to depend on the target module or named interface?

### 5.3. Do Not Use Configuration to Mask Design Issues

If architecture tests report an `orders -> inventory -> orders` cycle, adding both module names to `allowedDependencies` does not fix the cycle. Teams must revisit business responsibilities, orchestration flows, and communication patterns.

Similarly, pushing all repositories into the root package so they become public API removes an architectural safeguard. Identify the **narrow use case or contract** consumers genuinely need instead of exposing storage details.

## 6. @NamedInterface: Intentionally Exposing a Subpackage

### 6.1. When Is a Named Interface Needed?

In the standard model, a subpackage like `orders.events` is treated as internal unless exposed. Yet other modules need the **event contract** without seeing all of `orders`'s implementation.

You can expose just that subpackage using `@NamedInterface`.

Create `com/acme/shop/orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Then define the event:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

Now `orders::events` is a **named interface** usable by other modules if dependency policies permit.

### 6.2. Benefits and Limitations

The benefit is keeping event contracts in a dedicated subpackage while continuing to hide `orders.internal`. The public surface clearly signals what the module commits to consumers.

Yet a named interface only **expresses API boundaries**. It does not automatically ensure:

- That the event carries sufficient data and valid business meaning.
- That the event is published at the right point in a transaction.
- That listeners handle duplicates safely.
- That schemas stay compatible with existing consumers.

Those belong to **behavioral and integration contracts**, which must be tested explicitly.

### 6.3. Naming Conventions

The name `events` in the example is a team-defined label, not a mandatory keyword. Reference syntax follows:

```text
<module-name>::<named-interface-name>

orders::events
```

Name interfaces after the contracts actually provided, such as `api` or `events`, and avoid creating excessive interfaces merely to bypass dependency errors without design justification.

## 7. @ApplicationModuleTest: Creating a Module-Scoped Spring Context

### 7.1. How Does It Differ from a JUnit Unit Test?

Standard unit tests can call `new OrderService(fakePublisher)` without creating a Spring context. `@ApplicationModuleTest` uses **Spring TestContext** to test beans and behaviors within the scope of **a single application module** or a chosen dependency slice.

Minimal example:

```java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTests {

    @Test
    void moduleContextStarts() {
        // Module context is bootstrapped.
        // Add business assertions in other test methods.
    }
}
```

A test that only boots the context provides **wiring evidence within the chosen scope**, not proof that business use cases work correctly. Tests become meaningful when they invoke behavior and assert outcomes.

### 7.2. BootstrapMode: Deciding Which Modules Enter the Test Context

| Mode | Practical meaning | When to use |
|---|---|---|
| `STANDALONE` | Focuses on the module under test | Testing internal beans/use cases, substituting external collaborators with test doubles |
| `DIRECT_DEPENDENCIES` | Includes the module under test plus its direct dependencies | Wanting real beans from immediate dependency modules |
| `ALL_DEPENDENCIES` | Includes the transitive chain of depended modules | Tests requiring multiple valid dependency layers |

Example:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersWithDependenciesTests {
    // Tests needing real beans from directly depended modules.
}
```

Do not default to `ALL_DEPENDENCIES` out of habit just because `STANDALONE` lacks a bean. First verify whether the dependency is permitted; then pick a test double or expand scope based on the **test goal**.

### 7.3. A Booting Context Does Not Mean Valid Architecture

An `OrderService` bean can inject an internal repository from another module and still run when the full context loads. Yet architectural verification will flag that dependency as invalid.

Conversely, a dependency through a public API can be completely valid while a `STANDALONE` context lacks the implementing bean because the owning module is outside test scope. That is a **test bootstrap/wiring issue**, not grounds to declare the architecture broken.

## 8. PublishedEvents: Observing Events Emitted in Tests

### 8.1. Illustrative Producer

`ApplicationEventPublisher` is a Spring Framework API. A service can use it to publish a business event.

File `com/acme/shop/orders/OrderService.java`:

```java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID submit(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(
            new OrderSubmitted(orderId, productId, quantity)
        );
        return orderId;
    }
}
```

This example **only accepts a request and emits an event**, without saving the order; hence `OrderSubmitted` is used rather than a name implying a committed order. In real applications, event semantics, publish timing, and transactions must align with business rules.

### 8.2. Testing the Producer Contract

File `com/acme/shop/orders/OrderEventTests.java`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventTests {

    @Autowired OrderService orders;

    @Test
    void publishesEventWithExpectedPayload(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = orders.submit(productId, 3);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(3);
            });
    }

    @Test
    void doesNotPublishForInvalidQuantity(PublishedEvents events) {
        assertThatThrownBy(
            () -> orders.submit(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

These assertions show that the producer:

- published the right `OrderSubmitted` type;
- carried the right ID, product, and quantity;
- emitted no event for an invalid quantity.

**They do not prove consumers received or processed the event.** In a `STANDALONE` context, consumers in other modules may not even be loaded. Add consumer tests whenever the contract requires downstream handling.

### 8.3. Reading PublishedEvents Results Correctly

A test asserting only that `events.ofType(OrderSubmitted.class)` is non-empty can miss duplicate publications, wrong payloads, or emissions on invalid inputs. Assert the exact properties you want to protect: emission count, matching IDs, payload fields, and negative cases.

If the business uses a database, an event published inside the JVM **does not by itself prove data committed**. That is an important boundary of producer-test evidence.

## 9. EventListener, TransactionalEventListener, and ApplicationModuleListener

All three annotations can appear on event-handling methods, yet they differ in **timing and transaction semantics**.

| Annotation | Library | Primary meaning | What else to verify |
|---|---|---|---|
| `@EventListener` | Spring Framework | Registers a method to receive application events | Sync vs. async depends on config; does listener failure affect producer? |
| `@TransactionalEventListener` | Spring Framework | Binds event reaction to a transaction phase, typically `AFTER_COMMIT` | Does producer have a real transaction? Fallback behavior? Which transaction does listener use? |
| `@ApplicationModuleListener` | Spring Modulith | Convenience listener for transactional and async inter-module events | Producer transaction, post-commit execution, retries, idempotency, final state |

### 9.1. @EventListener: Synchronous Consumer Example

File `inventory/internal/ReservationRecorder.java`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class ReservationRecorder {

    private final ConcurrentHashMap<UUID, Integer> recorded =
        new ConcurrentHashMap<>();

    @EventListener
    void on(OrderSubmitted event) {
        recorded.putIfAbsent(event.orderId(), event.quantity());
    }

    int quantityFor(UUID orderId) {
        return recorded.getOrDefault(orderId, 0);
    }
}
```

The `inventory` module can declare `allowedDependencies = "orders::events"` as in Section 5. The consumer references only `orders`'s event contract without knowing the producer's implementation.

With Spring's default event multicaster, `@EventListener` in this example typically runs **synchronously**. Yet if an async multicaster or other async mechanism is configured, design tests to match actual dispatch behavior.

`ConcurrentHashMap` here is purely illustrative memory storage. `putIfAbsent` avoids overwriting the same `orderId` within a single JVM run; it is **not evidence** of durability, real stock counts, or idempotency across restarts.

### 9.2. @TransactionalEventListener: Binding to a Transaction Phase

Spring Framework's `@TransactionalEventListener` ties event handling to a transaction, defaulting to `AFTER_COMMIT`. Example fragment illustrating a listener meaningful only when a matching producer transaction exists:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void afterOrderCommit(OrderSubmitted event) {
    // Run work after the enclosing transaction has committed.
}
```

This is an **illustrative fragment**, not a standalone method outside a Spring bean. More importantly, `OrderService.submit(...)` in Section 8 **does not open a transaction**. Simply switching `@EventListener` to `@TransactionalEventListener` without supplying a transaction must not be assumed to execute identically.

When choosing a transaction-bound listener, determine:

- which transaction the producer publishes in;
- which commit/rollback phase triggers the consumer;
- which committed data the consumer reads afterward;
- if the consumer writes data, whether it runs in its own configured transaction.

### 9.3. @ApplicationModuleListener: Spring Modulith's Listener Convenience

`@ApplicationModuleListener` declares a listener following Spring Modulith's transactional, asynchronous module event model. Syntax pattern:

```java
import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.modulith.events.ApplicationModuleListener;

@ApplicationModuleListener
void onOrderSubmitted(OrderSubmitted event) {
    // Invoke an internal use case of the consumer.
    // Production code must configure proper transactions and error handling.
}
```

This is also an **illustrative fragment**: place it inside a Spring bean, supply required collaborators, and ensure a producer transaction matching after-commit semantics.

Do not treat `@ApplicationModuleListener` as a renamed `@EventListener`. It can change execution timing, transaction boundaries, and consumer asynchrony. Existing tests asserting immediately after `publishEvent(...)` may no longer apply.

### 9.4. Event Publication Registry Does Not Replace Consumer Tests

Spring Modulith provides mechanisms to track event publications and support reprocessing per configuration. Even so:

- a published event does not mean it was processed;
- a processed event does not prove transactions committed properly;
- events can be redelivered, so consumers need idempotency;
- retries do not solve ordering, consistency, or compensation logic on their own.

If the producer commits while the consumer fails, test recovery behavior under your actual configuration. Never promise "exactly once" semantics for all business effects based solely on a single annotation.

## 10. Scenario: Testing Observable Asynchronous Outcomes

`Scenario` belongs to Spring Modulith Test and helps express a **stimulus action** followed by **waiting for an event or state**. It is especially useful when consumers execute asynchronously or post-commit, where immediate assertions would inspect state too early.

A typical test structure:

1. Prepare required data and beans.
2. Trigger an action, such as publishing an event or calling a use case.
3. Wait for a specific condition, such as a `StockReserved` event with the expected `orderId`.
4. Verify payload or final state.
5. Fail if no outcome arrives within the configured timeout.

**Illustrative pattern example** (assuming the application already defines `OrderAccepted`, `StockReserved`, and associated listeners):

```java
@Autowired Scenario scenario;
@Autowired ApplicationEventPublisher events;

@Test
void waitsForInventoryResult() {
    UUID orderId = UUID.randomUUID();

    scenario
        .stimulate(() -> events.publishEvent(
            new OrderAccepted(orderId)
        ))
        .andWaitForEventOfType(StockReserved.class)
        .matching(StockReserved::orderId, orderId)
        .toArriveAndVerify(result ->
            assertThat(result.orderId()).isEqualTo(orderId));
}
```

This is **not a copy-paste standalone test**: domain types, consumers, and Spring test context must be set up first, and APIs checked against your Spring Modulith version.

**Never replace Scenario with arbitrary `Thread.sleep(...)` calls.** A fixed sleep wastes time on fast machines, proves too short on busy CI runners, and creates flaky tests. Checking observable state or events with sensible timeouts is far stronger.

Once `Scenario` observes the outcome event, if the contract also requires **committed** database state, inspect that state within an appropriate transaction or database integration test.

## 11. Common Spring Boot and Spring Test Annotations Used Alongside Modulith

Spring Modulith does not replace existing Spring annotations. You will frequently combine it with the following:

| Annotation / API | Role | Key point in module verification |
|---|---|---|
| `@SpringBootApplication` | Configures the Spring Boot application entry point | Root package usually anchors app/module structure |
| `@Service`, `@Component` | Registers beans when component scanning applies | A bean can run even if type dependencies cross boundaries; verify architecture |
| `@Configuration`, `@Bean` | Registers beans via configuration | Module tests may miss config or pull unexpected beans |
| `@Autowired` | Injects beans from Spring context in tests or app code | A missing bean in a test does not automatically prove an invalid architectural dependency |
| `@SpringBootTest` | Initializes a Spring Boot test context, typically broad scope | Useful for integration; does not replace `ApplicationModules.verify()` |
| `@Transactional` | Manages transactions via Spring | Test transactions may auto-roll back and do not prove after-commit listeners |
| `@EventListener` | Listens to Spring events | Distinguish published, processed, and committed |
| `@TransactionalEventListener` | Handles events by transaction phase | Needs matching producer transaction |
| `@ApplicationModuleTest` | Spring Modulith module-scoped test | Pick bootstrap mode based on test purpose |

Do not treat the mere presence of `@SpringBootTest` or `@ApplicationModuleTest` as sufficient evidence. Tests must contain **contract-specific assertions** and run in a realistic environment.

## 12. Classifying Errors by API Layer for Accurate Diagnosis

Reading stack traces or CI failures becomes faster when you know which layer raised the issue.

| Symptom | API / contract group to inspect | Resolution path |
|---|---|---|
| `verify()` reports module referencing `internal` | `ApplicationModules`, `@NamedInterface` | Replace dependency with proper public API; avoid exposing repositories casually |
| `verify()` reports dependency outside allowed set | `@ApplicationModule(allowedDependencies = ...)` | Review dependency contracts and module responsibilities |
| `verify()` reports a dependency cycle | Module model and dependency direction | Redesign orchestration/communication rather than merely widening `allowedDependencies` |
| `@ApplicationModuleTest` lacks a bean | Bootstrap mode, Spring DI, and test config | Identify owning module; choose mock or matching bootstrap mode |
| `PublishedEvents` sees no event | Producer, Spring event publisher, emission conditions | Check validation, publish branches, and test scope |
| Producer test passes yet consumer does not react | `@EventListener`/`@ApplicationModuleListener`, test context | Add consumer test and verify listener is loaded in context |
| Flaky test with async listener | `Scenario` and wait conditions | Wait for observable outcomes instead of fixed sleeps |
| Database state wrong after event | Transactions, repositories, constraints, idempotency | Add integration tests on an appropriate database |
| Full app context boots despite broken module rules | Spring Boot wiring differs from architecture checks | Keep `ApplicationModules.verify()` independent of `@SpringBootTest` |

**Guiding rule:** never solve an architectural failure merely by changing bootstrap mode, and never solve a transaction bug merely by adding a module annotation.

## 13. APIs Not to Over-Interpret Beyond Their Scope

### 13.1. verify() Does Not Replace Business Testing

`ApplicationModules.verify()` checks structural rules supported by Spring Modulith's model. It knows nothing about business rules like "quantity must be positive," "charge payment only once," or "roll back when stock is insufficient."

### 13.2. PublishedEvents Does Not Mean Consumer Success

`PublishedEvents` observes **emitted** events. A consumer may:

- be excluded from a `STANDALONE` context;
- execute post-commit or asynchronously;
- fail and get retried;
- receive the right event yet persist wrong database state.

Concluding that processing succeeded requires checking **consumer outcomes**.

### 13.3. A Booting TestContext Does Not Mean Valid Module Dependencies

Spring can inject a `public` type sitting in another module's internal package. If architecture tests do not run, boundary violations can slip right past Spring Boot tests.

### 13.4. Having a Database Test Does Not Automatically Prove Consistency

Mock repositories, H2, or PostgreSQL Testcontainers only add value when tests include proper schemas, fixtures, transactions, and assertions. When locking and isolation matter, test on the real engine under concurrency rather than just confirming `save(...)` was called.

### 13.5. Annotations Do Not Replace Architectural Decisions

`@NamedInterface`, `allowedDependencies`, and `@ApplicationModuleListener` express design choices, yet cannot choose bounded contexts, consistency guarantees, or product error policies on their own. Those decisions require domain understanding, documentation, and targeted tests.

## 14. A Decision Diagram for Choosing Tools by Question

```mermaid
flowchart TD
    Q["What do you need to prove?"] --> A{"Type/dependency boundaries?"}
    A -->|Yes| ARCH["ApplicationModules.verify()<br/>@ApplicationModule, @NamedInterface"]
    A -->|No| B{"Behavior inside one module?"}
    B -->|Yes| MOD["@ApplicationModuleTest<br/>PublishedEvents if producer"]
    B -->|No| C{"Asynchronous consumer?"}
    C -->|Yes| SCEN["Scenario + consumer test<br/>verify final outcome"]
    C -->|No| D{"Database, transaction, or HTTP flow?"}
    D -->|Yes| INTEG["SpringBootTest / database integration<br/>Testcontainers when needed"]
    D -->|No| UNIT["JUnit unit test with focused assertions"]
```

This diagram only helps **pick a starting point**; it does not imply each requirement needs only one test kind. An ordering flow often needs architectural verification, module tests, database integration tests, and selected system tests.

## 15. Bringing All Checks into the CI Quality Gate

These APIs deliver lasting value when placed into repeatable automated verification.

```mermaid
flowchart TD
    PR["Code change / Pull request"] --> ARCH["Architecture test<br/>ApplicationModules.verify()"]
    PR --> MOD["Module test<br/>@ApplicationModuleTest + PublishedEvents"]
    MOD --> EVENT["Event/DB integration tests<br/>Scenario when needed"]
    ARCH --> GATE{"Mandatory jobs pass?"}
    EVENT --> GATE
    GATE -->|Yes| OK["Eligible for merge review"]
    GATE -->|No| FIX["Block merge, fix root cause"]
```

When projects have build wrappers:

```bash
# Run tests configured in Maven
./mvnw test

# Or Gradle
./gradlew test
```

These commands do not guarantee every integration test runs: projects may place them in another phase/task. Configure CI to execute all mandatory test suites, provision Docker/Testcontainers or required infrastructure, and report counts of executed, failed, and skipped tests.

A useful quality gate requires at minimum:

1. **Architecture tests always run** to detect invalid module relationships.
2. **Module tests always run** for key use cases and event contracts.
3. **Integration tests run with proper infrastructure** whenever databases, transactions, or async consumers need proof.
4. **Reports tied to commits** so reviewers know exactly which code was verified.
5. **Merge blocking on mandatory failures**; never let tests be skipped silently while reporting overall success.

## 16. Hands-on Exercise: Putting Every API in Its Right Place

**Context:** create a minimal Spring Boot application with `orders`, `inventory`, and root package `com.acme.shop`. You need to prove dependencies are valid and events work properly.

### Part A — Model Boundaries

1. Create `ShopApplication` in `com.acme.shop`.
2. Create `orders.events.OrderSubmitted` and `orders/events/package-info.java` with `@NamedInterface("events")`.
3. Create `inventory/package-info.java` with `@ApplicationModule(allowedDependencies = "orders::events")`.
4. Place each module's repositories or internal classes inside `internal`. Distinguish Java `public` from an application module's public API.

### Part B — Verify Architecture

1. Create `ArchitectureVerificationTests` calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Intentionally add a **compiled type reference** from `inventory` to `orders.internal`, not just an unused import.
3. Run the architecture test to inspect the violation, then remove the dependency.
4. Add a dependency outside `allowedDependencies` (if a third module exists) and observe the difference between an "internal access" violation and a "disallowed module dependency" violation.

### Part C — Test the Producer

1. Implement `OrderService.submit(...)` publishing `OrderSubmitted` as in Section 8.
2. Write `@ApplicationModuleTest` in package `orders`.
3. Use `PublishedEvents` to assert event type, `orderId`, `productId`, `quantity`, and emission count.
4. Add an invalid-input case confirming the service rejects it and publishes no event.

### Part D — Test the Consumer and Integration

1. Create an `@EventListener` in `inventory` and a small state/query API for tests to observe results.
2. Write a consumer module test publishing an `OrderSubmitted` directly and asserting post-processing state.
3. If switching to `@ApplicationModuleListener`, establish a producer transaction and use `Scenario` or condition-based waiting.
4. When persisting to a database, add transaction, idempotency, and retry tests on suitable infrastructure.
5. Put mandatory architecture/module/integration tests into CI; introduce an intentional fault to confirm the gate turns red.

**Completion criteria:** you can point to each annotation/API, state which layer it operates in, read its error messages, and prove through tests that both **architectural boundaries** and **behavioral contracts** are protected.

## 17. Quick Interview and Review Questions

**1. What is the difference between `ApplicationModules` and `@ApplicationModule`?**

`ApplicationModules` is the API that builds and verifies the module model; `@ApplicationModule` is the annotation declaring metadata for a specific module, including `allowedDependencies`.

**2. Why is `@NamedInterface` needed when `public` already exists?**

Because `public` governs Java access; a named interface intentionally exposes an API from an application module's subpackage without exposing other internal parts.

**3. When should you pick `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)`?**

When a test wants to bring directly depended application modules into the Spring context rather than mocking all collaborators or booting the whole application.

**4. Does `PublishedEvents` guarantee consumers finished processing?**

No. It observes published events; consumers need separate module/integration tests, especially with asynchronous or post-commit processing.

**5. Are `@EventListener` and `@ApplicationModuleListener` identical?**

No. `@EventListener` is Spring's general event-listening API; `@ApplicationModuleListener` supports Spring Modulith's transactional and asynchronous listener model. Execution timing, transactions, and tests must be adapted accordingly.

**6. What problem does `Scenario` solve?**

It lets tests express a stimulus and wait for an observable event or state instead of using fixed sleep durations in asynchronous flows.

**7. Why can an architecture test pass while a database test still fails?**

Because valid module boundaries do not guarantee SQL, constraints, transactions, locking, or business data are right. Multiple layers of evidence are needed.

**8. Looking at `@SpringBootTest`, can you conclude an entire module is verified?**

No. A Spring context can boot even when code uses internal types of other modules. Tests also need explicit behavioral assertions, and boundary verification requires `ApplicationModules.verify()`.

**9. Does a green CI build guarantee Spring Modulith checks ran?**

Not automatically. Confirm that architecture/module/integration tests live in the CI task/phase actually run, inspect skipped-test reports, and verify results match the right commit.

## Conclusion

In Spring Modulith, the **architectural modeling APIs** include `ApplicationModules`, `@ApplicationModule`, and `@NamedInterface`; the **module testing APIs** include `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`; and the **event APIs** combine Spring Modulith and Spring Framework via `@ApplicationModuleListener`, `@EventListener`, `@TransactionalEventListener`, and `ApplicationEventPublisher`.

Knowing the role, package, and **limits** of each name lets you apply the right tool to the right question: `ApplicationModules.verify()` protects dependencies; `@ApplicationModuleTest` verifies module behavior; `PublishedEvents` proves event emission; consumer/transaction/database tests prove processing outcomes; and a **CI quality gate** ensures essential checks run repeatedly whenever the Spring Boot application changes.
