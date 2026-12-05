# How Is Module Architecture Verification Different from Running Behavioral Tests?

A Spring Boot application can **work properly for today's features** while accumulating dependencies that make tomorrow's changes difficult. Conversely, an application that strictly respects module boundaries can still miscalculate totals, drop events, or persist inconsistent data. Therefore, with Spring Modulith, **module architecture verification** and **behavioral testing** answer two different questions and need to be performed together.

This lesson belongs to the **Introduction** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The learning scope covers verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event testing, database testing, and integration testing, and then combining these checks into a CI quality gate to prevent invalid dependencies and regressions.

## 1. Two Questions, Two Kinds of Evidence

Consider an e-commerce system with three modules: `orders`, `inventory`, and `payments`.

- **Architectural verification:** "Is `orders` accessing an internal repository of `inventory`? Are there cyclic dependencies? Do modules adhere to their declared dependency rules?"
- **Behavioral testing:** "Does placing a 120,000 VND order create the right order? Is the order-placed event emitted with the right payload? When stock is insufficient, does the system preserve data integrity and return the expected error?"

| Criterion | Module architecture verification | Behavioral testing |
|---|---|---|
| Subject observed | Module structure, dependency relationships, public/internal APIs | Inputs, outputs, state, events, and runtime side effects |
| Primary question | "Is this dependency allowed?" | "In this scenario, does the program behave correctly?" |
| Example tools | `ApplicationModules.of(...).verify()` | JUnit, AssertJ, `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, DB tests |
| Failure symptoms | A module calls an internal package or introduces a cyclic dependency | Wrong amount calculation, missing events, transactions failing requirements |
| Must execute business flows? | No need to run the ordering flow to check boundaries | Yes, at an appropriate unit, module, or integration level |
| Strengths | Prevents architecture erosion even when current features still work | Detects broken business rules and observable regressions |
| Limitations | Cannot conclude that logic, data, or runtime integration is correct | Cannot prove that dependency structure complies with the design |

**Key takeaway:** some defects let the code **still compile and still return the right result**, yet the architecture is already broken; other defects **violate zero module boundaries**, yet produce wrong business outcomes.

## 2. Why Can Working Features Still Have Broken Architecture?

Suppose the application's design conventions are as follows:

- `orders` owns the order lifecycle.
- `inventory` owns stock data and stock reservation logic.
- `payments` owns payment transactions.
- Other modules may only use **public interfaces** intentionally exposed, or communicate via published event contracts.

The source code may be laid out as follows:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── OrderPlaced.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── InventoryApi.java
│   └── internal
│       └── StockRepository.java
└── payments
    ├── PaymentApi.java
    └── internal
        └── PaymentRepository.java
```

Under Spring Modulith's default module detection, the `orders`, `inventory`, and `payments` packages are application modules; types in each module's root package form the conventional public interface, whereas subpackages like `inventory.internal` represent internal implementation. Actual module detection settings can be customized.

A developer who wants to check stock quickly adds a direct dependency:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.internal.StockRepository;
import org.springframework.stereotype.Service;

@Service
class OrderAvailabilityService {

    private final StockRepository stockRepository;

    OrderAvailabilityService(StockRepository stockRepository) {
        this.stockRepository = stockRepository;
    }

    // Order processing directly uses inventory's repository.
}
```

Suppose `StockRepository` is a `public` type. Java allows the code above to compile; the stock-checking logic may even return the right results in tests. However, `orders` has coupled itself to `inventory`'s persistence details. When the inventory team changes its repository or database design, the orders team may be forced to change as well.

**This is an architectural violation:** a module is using an internal part of another module. Behavioral tests for the stock-check feature will not necessarily catch it.

A cleaner design is to define a narrow contract, such as `InventoryApi` in `inventory`'s root package, and let `orders` call that API if the business flow requires a synchronous answer. If temporally decoupled processing is needed, modules can collaborate through domain events. Choosing synchronous calls or events must be driven by consistency requirements and user experience.

## 3. ApplicationModules.verify(): Enforcing Dependency Rules

Spring Modulith builds a model of the application modules and provides architectural boundary verification. A baseline test can be written as follows:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesMustRespectArchitecturalRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test requires JUnit and the Spring Modulith library providing `ApplicationModules` on the test classpath. `ShopApplication` is the Spring Boot main class in the root package `com.acme.shop`.

`verify()` checks dependency relationships in the module model against the rules supported by Spring Modulith. Common examples include:

1. **Cyclic dependencies:** `orders -> inventory -> orders` makes dependency direction ambiguous.
2. **Internal access:** `orders` directly references `inventory.internal.StockRepository`.
3. **Violating allowed dependencies:** a module uses another module outside the allowed set configured in `@ApplicationModule`.

You can declare the allowed dependency scope in a module's `package-info.java`. For example, the `orders` module is only allowed to depend on `inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

This declaration specifies **which target modules may be depended upon**, but it does not legitimize using internal types of `inventory`. Public contract and allowed-module list are two distinct checks. When you need to expose part of a subpackage, Spring Modulith offers the named interface mechanism to express an intentionally opened interface.

This verification runs as a JVM test analyzing module structure and declarations. It **does not need to invoke the ordering flow, execute payments, or query business data** to draw conclusions about inter-module dependencies.

**Do not expect `verify()` to catch every design flaw.** It does not evaluate algorithm correctness, production data health, security configurations, external connection reliability, or every form of dynamic reflection wiring. Results depend on how the application is modeled into modules and which rules are configured.

## 4. Behavioral Testing: Are Results and Side Effects Correct?

Behavioral testing starts from an **observable contract** rather than from package structure. For placing an order, we can specify:

- Total amount must be greater than 0.
- For valid input, return an order ID.
- Publish one `OrderPlaced` event containing the right order ID and total.
- For invalid input, neither create an order nor publish an event.

Below is a minimal example focused solely on validation and events. It **does not yet include database persistence**, as persistence must be tested separately if required by the application.

**Event contract in the public API of the `orders` module:**

```java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(UUID orderId, BigDecimal total) {}
```

**Order placement use case:**

```java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID place(BigDecimal total) {
        if (total == null || total.signum() <= 0) {
            throw new IllegalArgumentException("Total must be positive");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(orderId, total));
        return orderId;
    }
}
```

A behavioral test can run within module scope using `@ApplicationModuleTest`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired OrderService orders;

    @Test
    void emitsOrderPlacedWithCorrectData(PublishedEvents events) {
        BigDecimal total = new BigDecimal("120000");
        UUID orderId = orders.place(total);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId)
                .matching(OrderPlaced::total, total))
            .hasSize(1);
    }

    @Test
    void rejectsNonPositiveTotal() {
        assertThatThrownBy(() -> orders.place(BigDecimal.ZERO))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

In the example above:

- The first test checks the **result and event contract**: whether invoking the service publishes a matching `OrderPlaced` event.
- The second test checks a **business rule**: a zero total must be rejected.
- Neither test asserts that `orders` only depends on valid APIs of `inventory`. Concluding that requires architectural verification.

`PublishedEvents` helps observe events published during test execution. **A published event does not mean consumers succeeded in processing it**. If a listener is asynchronous or runs in a separate transaction, consumer outcomes must be verified with appropriate tests.

## 5. A System Can Be "Green" in One Layer and "Red" in the Other

Consider two checks:

- `A`: architectural verification via `ApplicationModules.verify()`.
- `B`: behavioral testing, from unit tests to module/integration tests matching the contract.

| Architecture A | Behavior B | Interpretation | Action |
|---|---|---|---|
| Pass | Pass | Verified boundaries are valid and tested behavioral scenarios behave properly | Maintain both test layers as development continues |
| **Fail** | Pass | Features may currently work, but code crosses boundaries or forms cycles | Fix dependencies, preserve the business contract, and re-run both |
| Pass | **Fail** | Module structure is sound, but rules, events, transactions, or data are wrong | Fix logic/integration and add regression test cases |
| **Fail** | **Fail** | Both design and behavior have defects | Triage failures, fix root causes, and re-run the entire gate |

These four states demonstrate that **you cannot infer the result of one test type from the result of the other**.

### Example A: Red Architecture, Green Behavior

`orders` uses `inventory.internal.StockRepository`; stock values are still computed accurately. Module behavior tests may pass because outputs are right, while architecture tests fail due to boundary violations.

### Example B: Green Architecture, Red Behavior

`OrderService.place(...)` does not touch internals of any other module, yet its condition was changed to `total.signum() < 0`. A zero total is now accepted. Architecture remains valid, while `rejectsNonPositiveTotal` fails.

### Example C: Both Layers Green, Integration Still Lacks Evidence

Architecture tests confirm valid boundaries; module tests verify `OrderPlaced` was published. However, `inventory`'s listener might process duplicate events and deduct stock twice, or transaction commits might not behave as intended. You still need **integration tests covering data, transactions, and event handling**. "Green" only means the requirements captured by current tests are passing.

## 6. How Does @ApplicationModuleTest Differ from Unit Tests and @SpringBootTest?

Spring Modulith's `@ApplicationModuleTest` is designed to bootstrap a Spring context focused on a single application module. Its purpose is to test beans, configuration, and collaborative behavior within an intentional scope, reducing reliance on the full application.

| Testing approach | Typical scope | Suitable when |
|---|---|---|
| Plain Java/JUnit unit test | One class or function, faking/mocking collaborators | Calculation or validation logic independent of Spring |
| `@ApplicationModuleTest` | One module and dependencies selected by bootstrap mode | Use cases, beans, events, and contracts within a module |
| `@SpringBootTest` | Full Spring Boot application context per test configuration | Verifying broader coordination across multiple parts, adapters, or integration flows |
| API/E2E test | Goes through HTTP, message broker, database, or external systems per config | Proving behavior from the consumer's viewpoint and critical deployment constraints |

Commonly used bootstrap modes of `@ApplicationModuleTest`:

- `STANDALONE` (default): focuses on the selected module.
- `DIRECT_DEPENDENCIES`: also includes modules that the module under test directly depends on.
- `ALL_DEPENDENCIES`: also includes modules in the transitive dependency chain.

Example declaration when a test genuinely needs direct dependency modules:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithDirectDependenciesTests {
    // Add direct integration tests when there is a contract to verify.
}
```

Do not expand the bootstrap scope by default just to "get all beans loaded." If the module under test fails to start because it depends on an internal implementation of another module, that may be an architectural signal worth investigating.

**Note:** picking the right test scope does not guarantee every infrastructure bean is ready. If the code requires a database, transaction manager, or external system, the test still needs matching configuration and resources. Moreover, the distinction between unit tests and integration tests comes from what components actually execute, not just from the annotation name.

## 7. Event Testing: Separating "Published" from "Processed"

Event-based communication reduces how much modules know about each other's implementation details, yet introduces additional contracts that must be observed.

```mermaid
sequenceDiagram
    participant Client
    participant Orders
    participant Events as Spring Events
    participant Inventory
    participant DB as Inventory Database

    Client->>Orders: place(total)
    Orders->>Events: publish OrderPlaced
    Orders-->>Client: orderId
    Events-->>Inventory: deliver OrderPlaced
    Inventory->>DB: reserve stock
    DB-->>Inventory: result
```

There are at least three distinct test questions:

1. **Publisher:** `orders` emits the right event type and payload when business logic is valid; emits nothing when validation fails.
2. **Consumer:** `inventory` receives the event, applies stock reservation rules accurately, and handles duplicate delivery.
3. **Integration:** when publisher and consumer run together, what happens if the listener fails, the transaction rolls back, or processing is asynchronous?

`PublishedEvents` fits testing events that **have been published**. When waiting for a resulting event or state update from an asynchronous listener, Spring Modulith Test provides `Scenario` to express the stimulus and the condition to wait for. This is clearer and more reliable than calling `Thread.sleep(...)` for an arbitrary duration.

If guaranteed post-commit event handling and retry support are required, consider Spring Modulith's event publication registry and error-handling mechanisms according to your actual version and configuration. Even with publication persistence, tests must verify application requirements, especially consumer **idempotency** to avoid applying side effects twice.

**Point to remember:** architecture tests can confirm that depending on an event contract is valid, but cannot substitute for tests confirming that the event has the right content, is processed at the right time, and produces the right data state.

## 8. Where Do Data and Transaction Tests Fit?

Suppose every order needs to reserve inventory stock. Even when two modules communicate solely via public APIs with zero cyclic dependencies, the following bugs can still exist:

| Scenario | Behavioral risk | Appropriate test |
|---|---|---|
| Two orders contend for the last unit of a product | Overselling stock | Integration test with a real database and locking/isolation strategy |
| Order fails mid-transaction | Partially persisted inconsistent data | Commit/rollback and data-constraint tests |
| Listener receives the same event again | Stock deducted multiple times | Consumer integration test for idempotency |
| Migration alters a unique constraint | Duplicate records accepted or valid writes fail | Database integration test against real schema/migrations |
| Publisher commits while consumer fails | Unprocessed publications remain or updates are lost | Tests for retry, publication persistence, and error recovery per config |

For tests involving SQL, locking, or transactions, **Testcontainers** can run the same database engine as production. This verifies characteristics that mock repositories or in-memory databases may not faithfully reflect.

Also be careful with `@Transactional` on the test method itself. A transaction wrapping the test typically rolls back at the end, while a consumer may run in a separate transaction. To prove real commit/rollback behavior, design setup, triggers, and observation conditions to match the application's transaction boundaries.

`ApplicationModules.verify()` does not inspect or evaluate the business semantics of these transactions. A schema with cross-boundary foreign keys is likewise not automatically flagged solely by module type-dependency checks. If the team enforces data ownership rules, add corresponding checks or architecture reviews.

## 9. Why Both Are Needed: Visualizing a Quality Gate

```mermaid
flowchart TD
    CHANGE["Code change / Pull Request"] --> ARCH["Architecture test<br/>ApplicationModules.verify()"]
    CHANGE --> UNIT["Unit / module behavior tests"]
    UNIT --> INTEG["Event + database + integration tests"]
    ARCH --> GATE{"All required checks pass?"}
    INTEG --> GATE
    GATE -->|Yes| PASS["Allow merge review"]
    GATE -->|No| FAIL["Block merge and fix root cause"]
```

In CI, a single failing JUnit architecture test can fail the test job just like a behavioral test. What matters is that **both are executed and treated as mandatory conditions** when integrating code.

A common workflow:

1. **Build and unit tests:** catch compilation errors, simple logic bugs, and validation mistakes.
2. **Architecture tests:** run `ApplicationModules.verify()` to detect boundary-violating dependencies.
3. **Module tests:** verify use cases and events with `@ApplicationModuleTest`.
4. **Database/event integration tests:** verify transactions, data, idempotency, and listeners in a configured test environment.
5. **Quality gate:** publish test reports and require mandatory jobs to pass before merging.

The following commands illustrate running the test suite when the project provides a wrapper:

```bash
# If using Maven Wrapper
./mvnw test

# If using Gradle Wrapper
./gradlew test
```

Architecture tests are JUnit tests, so they can run during the standard test phase; there is no requirement to build a separate verification system. If the team separates integration tests into another phase, the quality gate must execute that phase too. Do not skip database tests merely because the CI runner lacks Docker/Testcontainers; provision suitable test infrastructure.

**Two failure modes require different fixes:**

- When architecture tests fail, investigate **dependency direction**, API placement, internal packages, and module rules.
- When behavior tests fail, investigate **inputs, business rules, events, database state, and transactions**.

Renaming packages to sneak past architecture tests, or loading the whole application to mask an improper dependency, usually fails to address the root cause.

## 10. Test Design Strategy for a New Module

When building a new module, an effective approach is to start from two contracts:

The **structural contract** answers:

- Which business capability does the module own?
- What is the module's public API? Which types belong in internal packages?
- Which modules is this module allowed to depend on?
- Is a named interface needed to expose just part of a contract?

The **behavioral contract** answers:

- What are the valid and invalid input cases?
- How does the use case return results or modify data?
- Which events must be published, when, and with what fields?
- If processing fails or an event is duplicated, what must the final state be?

Once both contracts are defined, create the corresponding tests before expanding integration flows. Usually a single shared architecture test covers the whole application, while each module owns unit/module tests for its business rules.

Example test suite for `orders`:

| Test | Specific expectation | Category |
|---|---|---|
| `ModuleArchitectureTests` | No references to internal parts of other modules | Architecture |
| `OrdersModuleTests.rejectsNonPositiveTotal` | Zero total throws an exception | Module behavior |
| `OrdersModuleTests.emitsOrderPlacedWithCorrectData` | Event carries the right ID and total | Module/event behavior |
| `OrderPersistenceTests` | Order persists or rolls back as required | Database integration |
| `InventoryConsumptionTests` | Consumer does not reserve stock twice for the same event | Event/database integration |
| `CheckoutFlowTests` | Checkout completes across key modules and adapters | System integration |

If the final system test passes while `ModuleArchitectureTests` fails, the architectural defect must still be fixed. If `ModuleArchitectureTests` passes while `OrderPersistenceTests` fails, the behavioral defect must still be fixed. The independence of these two forms of evidence is what gives the test suite its value.

## 11. Common Misconceptions

**"We already have `@SpringBootTest`, so we don't need architecture verification."** False. Full-context tests can run successfully even with code-level cyclic dependencies or unwanted references to internal packages. They verify explicitly asserted behaviors, not module boundaries.

**"An architecture test is just a unit test."** Not quite. It is typically implemented as a fast JUnit test, yet what it verifies is architectural relationships across packages/modules rather than input–output behavior of a single function.

**"Writing `@ApplicationModuleTest` makes Spring Modulith automatically enforce all dependency rules."** Do not assume that. Keep `ApplicationModules.verify()` explicit, and use module tests for module behavioral contracts.

**"Once an event is published, the listener has definitely processed it."** No. Especially with asynchronous listeners, listeners in separate transactions, or retry mechanisms, successful processing time may differ from publication time.

**"All tests green means both architecture and business logic are 100% bug-free."** No. Tests only prove the properties checked by the tools and assertions written. Edge cases, unmodeled integration failures, operational issues, and dynamic dependencies still need additional review.

**"We have to boot the entire system for every behavior."** No. Unit tests and module tests are well suited for many rules; expand the context only when the contract truly needs other modules, databases, or adapters.

## 12. Guided Hands-on Exercises with Result Comparison

**Context:** Create a minimal Spring Boot application with root package `com.acme.shop` and two modules `orders` and `inventory`. Use Spring Modulith APIs and tests matching your project's compatible version.

**Part A — Intentionally break architecture while keeping behavior correct**

1. Create `inventory.internal.StockRepository` as a `public` type and have `orders` hold a field of or call a method on this type.
2. Write a unit/module test confirming that the stock-checking logic returns the expected result.
3. Write `ModuleArchitectureTests` calling `ApplicationModules.of(ShopApplication.class).verify()`.
4. Run both test types. Explain why behavior can pass while the architecture test reports a violation.
5. Replace the internal dependency with a public `InventoryApi` contract, then re-run both tests.

When creating the intentional violation, there must be an **actual reference in compiled bytecode** (such as a field, constructor parameter, or method call). An unused import may be stripped by the compiler and will not reflect the dependency under test.

**Part B — Keep architecture valid while intentionally breaking behavior**

1. Create `OrderService` and `OrderPlaced` as in Section 4.
2. Write a test confirming `BigDecimal.ZERO` is rejected.
3. Intentionally change the validation condition to accept 0.
4. Run both the architecture test and the behavior test. Predict and explain the outcomes.
5. Fix the validation, verify the event has the right ID and amount, and re-run.

**Part C — Extend into integration testing**

1. Add an order persistence repository or an `inventory` listener.
2. Verify persisted data on success and failure; consider Testcontainers if real database semantics are needed.
3. If the listener is asynchronous, use event/state-based waiting instead of `Thread.sleep(...)`.
4. Place both the architecture test and mandatory behavior/integration tests into CI, introduce an intentional violation to confirm the gate blocks the change.

**Completion criteria:** you can demonstrate via test results one **red architecture – green behavior** case, one **green architecture – red behavior** case, and then fix both so both turn green. Finally, you know which test layer proves data state and event processing.

## 13. Knowledge Self-Check

**Question 1.** A class in `orders` directly calls `inventory.internal.StockRepository`, yet stock calculations remain accurate. Which test type is responsible for flagging this design risk?

> **Answer:** Module architecture verification, such as `ApplicationModules.verify()`; business tests checking only the calculation can still pass.

**Question 2.** `ApplicationModules.verify()` passed. Does that prove payments are persisted successfully when the database commits?

> **Answer:** No. You need behavioral and transaction tests against appropriate data/infrastructure.

**Question 3.** Why is `@ApplicationModuleTest` more useful than always booting the full context for every test?

> **Answer:** It focuses on module scope, enabling module contract verification with a tailored set of beans and typically making failure isolation clearer. When direct dependencies or broader integration are needed, you can choose another bootstrap mode or test type.

**Question 4.** Two modules communicate via events, and the publisher test passes. What else still needs to be verified?

> **Answer:** That consumers receive and process events properly, idempotency, post-processing data state, failure/transaction handling, and any asynchronous scenarios.

**Question 5.** What conditions should a CI quality gate enforce?

> **Answer:** Automatically run architecture tests and mandatory behavioral/integration tests, and fail whenever any critical condition is not met.

## Conclusion

**Module architecture verification** protects *how parts of an application are allowed to connect*; **behavioral testing** protects *what outcomes the application must produce at runtime*. Spring Modulith supports both perspectives through `ApplicationModules.verify()`, `@ApplicationModuleTest`, and event-testing utilities. Combining them with database, transaction, and integration flow tests builds fuller evidence of application correctness. When everything runs as a **CI quality gate**, teams can prevent invalid dependencies and business regressions across every change.
