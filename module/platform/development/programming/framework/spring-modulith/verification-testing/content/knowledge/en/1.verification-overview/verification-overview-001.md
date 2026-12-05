# What Problem Does Spring Modulith Verification Testing Solve?

In a long-lived Spring Boot application, the codebase often starts with a few clear packages, but cross-business calls gradually appear. A small change in order processing can break inventory, billing, or reporting. **Spring Modulith Verification Testing** provides a way to verify module structure and test the behavior of each module so that unintended dependencies are detected early, before code is integrated.

This lesson belongs to the **Introduction** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** topic. The goal of the entire topic is to build skills in verifying architectural boundaries with `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event testing, database testing, and integration testing; and then integrating key checks into the CI quality gate to prevent invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why a **package-structured monolith** can still become a tightly coupled system.
- Distinguish between **architectural verification** (which modules are allowed to depend on which) and **behavioral testing** (whether a module handles requests correctly).
- Use `ApplicationModules.of(...).verify()` to detect common boundary violations.
- Recognize the roles of `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario` when testing business logic and events.
- Identify what must be additionally verified with database integration tests, and how to run all checks in CI.

## 2. The Problem: Separate Packages, but Dependencies Are No Longer Separate

Suppose a retail application has three business areas: `order`, `inventory`, and `billing`. Initially, each team works only inside its own package. After several development cycles, a developer adds a call from `order` to `inventory.internal.StockRepository` to quickly check stock levels. Another developer lets `inventory` call back into a service in `order` to fetch order status.

Problems begin to emerge:

1. **Breached boundaries:** code in one business area directly uses implementation details of another; changing a database table or repository can force changes in many places.
2. **Cyclic dependencies:** `order` calls `inventory`, and `inventory` calls `order`; separating, testing, or bootstrapping individual parts becomes increasingly difficult.
3. **Hard-to-isolate tests:** an order test has to spin up numerous inventory and billing beans even when it only wants to test a single order rule.
4. **Silent regressions:** the code still compiles, unit tests for individual classes still pass, yet the module design is no longer what the team intended.

Organizing code into packages alone does not prevent these four problems. Java allows one package to reference a `public` type in another package, even if that type is considered "internal" by the development team.

Spring Modulith helps model a Spring Boot application as a set of **application modules** and provides tools to verify the links between them. This is especially valuable for a **modular monolith**: the application is deployed as a single unit while business domains retain verifiable boundaries.

## 3. How Does Spring Modulith View an Application as Modules?

With the default structure, direct subpackages under the package containing the Spring Boot application class can be identified as application modules. For example:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderService.java
│   ├── OrderPlaced.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── InventoryEventListener.java
│   └── internal
│       └── StockRepository.java
└── billing
    ├── BillingService.java
    └── internal
        └── InvoiceRepository.java
```

By default convention, types in a module's root package, such as `com.acme.shop.order.OrderPlaced`, form the externally accessible interface. Types in subpackages such as `com.acme.shop.inventory.internal.StockRepository` are considered **internal** to the module. A `public` type in Java is therefore **not automatically** a valid API for other modules.

The intended interaction diagram might look like this:

```mermaid
flowchart LR
    UI["API / Use case"] --> ORDER["order"]
    ORDER --> EVT["OrderPlaced<br/>(public event of order)"]
    INVENTORY["inventory"] -. "subscribes to event" .-> EVT
    INVENTORY --> DB[("Inventory data")]
    BILLING["billing"] -. "subscribes to event" .-> EVT
```

The event belongs to `order`'s public API. `inventory` and `billing` depend on that event contract to handle their own business logic; `order` does not need to call the repositories of the other two modules directly.

**Note on scope:** Spring Modulith does not automatically create security authorization boundaries, separate processes, or separate databases per module. Package/module boundaries are architectural boundaries in source code; security, data consistency, and operational requirements still need appropriate mechanisms.

## 4. What Can ApplicationModules.verify() Check?

An architectural verification test can be very concise:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model from the application. Calling `verify()` checks the architectural rules supported by Spring Modulith. Depending on module configuration and active rules, typical violations include:

| Violation | Example | Why it must be blocked |
|---|---|---|
| Cyclic module dependency | `order -> inventory -> order` | Two business areas are no longer independent in dependency direction |
| Reference to an internal type | `order` uses `inventory.internal.StockRepository` | External callers are coupled to implementation details |
| Dependency outside the allowed list | A module is only allowed to depend on `order` but calls `billing` | Actual architecture diverges from the declared contract |

The following example shows a boundary violation:

```java
package com.acme.shop.order;

// DO NOT DO THIS: order directly depends on an internal part of inventory.
import com.acme.shop.inventory.internal.StockRepository;
```

If `StockRepository` is declared `public` so Java allows the import, the application can compile; however, module verification can still fail because it resides in an internal package of `inventory`.

When a module should genuinely only use specific other modules, dependency rules can be declared via `@ApplicationModule` in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order"
)
package com.acme.shop.inventory;
```

In this example, `inventory` is allowed to depend on `order`; using the API of any other module not in the allowed list will be checked. When you need to expose a small part of a subpackage as an inter-module contract, Spring Modulith also supports **named interfaces**; you should not "fix" a violation by turning every internal class into public API.

**Key takeaway:** `verify()` checks architectural relationships that the tool can detect from source code and module declarations. It **does not prove** that billing calculates correctly, stock is reserved properly, the database committed, or events were processed successfully. That is the responsibility of behavioral and integration tests.

## 5. Why Do We Still Need @ApplicationModuleTest?

An application with a valid architecture can still behave incorrectly. For example, `order` might publish only a public event within its boundary, yet publish it twice; or `inventory` might receive the right event type but fail to persist the stock reservation.

`@ApplicationModuleTest` serves the next layer of verification: bootstrapping a Spring Boot context scoped to the selected module to test how the beans inside that module collaborate. Place the test in the module's package, such as `com.acme.shop.order`.

The bootstrap modes to distinguish:

| Mode | Primary scope | When to use |
|---|---|---|
| `STANDALONE` (default) | The module under test | Testing internal business logic of a single module and the events it publishes |
| `DIRECT_DEPENDENCIES` | The module under test plus modules it directly depends on | Testing the immediate integration point where the module needs direct collaborators |
| `ALL_DEPENDENCIES` | The module under test plus transitively depended modules | Testing business flows that require additional related dependency layers |

Loading more modules is not a measure of quality: **choose the smallest scope that accurately tests the desired behavior**. A smaller context usually makes failures easier to diagnose, though tests needing a database or external service still require those dependencies to be configured.

Minimal example: the `order` module publishes an event when receiving an order.

```java
package com.acme.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

```java
package com.acme.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void placeOrder(UUID orderId) {
        // Example focused on events. A real application needs to validate
        // input, persist the order, and define transaction boundaries.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

With Spring Modulith Test on the classpath, we can verify the event that was **published**:

```java
package com.acme.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderModuleTests {

    @Autowired OrderService orderService;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        orderService.placeOrder(orderId);

        assertThat(events.ofType(OrderPlaced.class)).hasSize(1);
    }
}
```

This test verifies the contract "placing an order publishes one `OrderPlaced` event." In a real application, also assert the `orderId` value in the payload and invalid input cases so tests do not merely count events while ignoring their content.

Make a clear distinction between:

- **Publisher test:** the `OrderPlaced` event was published the expected number of times with the right data.
- **Consumer test:** `inventory` receives the event and performs the right behavior (for example: reserving stock, updating status, publishing a follow-up event).
- **End-to-end integration test:** the order–inventory–billing flow works when the required components and infrastructure are wired together.

A passing publisher test does not guarantee that listeners have finished running, especially when listeners execute asynchronously.

## 6. Testing Asynchronous Events: Observe Outcomes, Don't Wait Arbitrarily

When connecting modules via events, the challenge often lies in **timing**: the publisher finishes while the listener is still processing. `@ApplicationModuleListener` is commonly used for listeners that run asynchronously in their own transaction. Therefore, writing "call publisher, then immediately read consumer data" can fail intermittently.

Spring Modulith Test provides `Scenario` to describe a stimulus, wait for an observable condition/event, and verify the outcome. The testing idea is:

```java
// Illustrates using Scenario in a module integration test.
// Assumes the inventory consumer publishes StockReserved after processing OrderPlaced.

@Autowired Scenario scenario;
@Autowired ApplicationEventPublisher publisher;

@Test
void inventoryReactsToOrderPlaced() {
    UUID orderId = UUID.randomUUID();

    scenario.stimulate(() -> publisher.publishEvent(new OrderPlaced(orderId)))
        .andWaitForEventOfType(StockReserved.class)
        .matching(StockReserved::orderId, orderId)
        .toArriveAndVerify(event ->
            assertThat(event.orderId()).isEqualTo(orderId));
}
```

This snippet assumes the application already has `StockReserved`, the corresponding listener, valid inventory data, and required imports. It illustrates the testing pattern rather than a standalone runnable test. In real scenarios, you should verify **both the post-processing data state** if the business requirement involves persistence.

Note that `Scenario` only solves how to synchronize outcome observation in tests; it does not create a reliable delivery mechanism for production. If the business requires guaranteed event publication and processing after a transaction, consider Spring Modulith's **event publication registry**, retry policies, and consumer idempotency. Each mechanism must be tested under the application's actual configuration.

## 7. Testing Databases and Transactions at Module Boundaries

Module boundaries do not mean data is always completely isolated. Many modular monoliths share a single database; if two modules mutate each other's tables, data coupling still exists even with few cross-package imports.

For a real-world ordering workflow, the test suite needs to answer at least the following questions:

| Scenario | What must be asserted |
|---|---|
| Valid order creation | The order is persisted with the right ID, status, and amount per business rules |
| Failure inside transaction | No partial data remains that violates consistency rules |
| Consumer receives duplicate event | Stock is not deducted twice if the business requires idempotency |
| Listener fails after publisher commits | The system records the failure / ensures retries per the chosen mechanism |
| Two transactions contend for the same stock | Stock is not oversold under the designed isolation level and locking strategy |

`@ApplicationModuleTest` can run against a real test `DataSource` or **Testcontainers** to use the same database engine as production. This is where JPA mappings, unique constraints, locking, transactions, and SQL statements are verified — things package dependency checks cannot observe.

A typical integration testing workflow:

1. Initialize the test database with the application's schema/migrations.
2. Seed minimal fixtures for the module under test.
3. Invoke the module's public use case.
4. Query the persisted results and related events; also test failure cases.
5. Clean up data or isolate each test so results do not depend on execution order.

In particular, do not assume `@Transactional` on a test method proves production commit/rollback paths. A transaction wrapping the test may roll back when the test finishes, whereas a listener running in a separate transaction can behave differently. Choose your setup and assertions to match the application's actual transaction boundaries.

## 8. Four Complementary Layers of Verification

```mermaid
flowchart TD
    CHANGE["Source code change"] --> ARCH["1. Architecture test<br/>ApplicationModules.verify()"]
    ARCH --> MOD["2. Module test<br/>@ApplicationModuleTest"]
    MOD --> EVT["3. Event / DB integration test<br/>PublishedEvents, Scenario, Testcontainers"]
    EVT --> E2E["4. Critical integration flows<br/>Spring Boot / API test"]
    E2E --> CI["CI quality gate: checks pass before integration"]
```

| Verification layer | What defects does it catch best? | What it cannot replace |
|---|---|---|
| Architecture | Cyclic dependencies, internal access, dependency rule violations | Computation logic, data, and runtime behavior |
| Module | Bean collaboration, use cases, and module contracts | Full cross-module side effects |
| Events and data | Event payload, processing timing, persistence/transactions | Package design rules if architecture tests are not run |
| Flow integration | Behavior spanning multiple modules and adapters/infrastructure | Fast diagnosis of individual boundary violations if relying only on full-system tests |

These test layers do not have to run in separate jobs. Their value lies in **matching each question with the right verification**, catching failures quickly with actionable diagnostics.

## 9. Quality Gates in CI: Turning Conventions into Verified Commitments

If architectural checks only run when someone remembers to invoke them, invalid dependencies can still slip into the main branch. Add `ModularityTests` to the automated test suite and require CI to pass before merging.

Example test commands depending on the project's build tool:

```bash
# Maven project with Maven Wrapper:
./mvnw test

# Or Gradle project with Gradle Wrapper:
./gradlew test
```

In CI, a sensible verification pipeline is:

1. **Compile and unit tests:** code is valid and local logic has no regressions.
2. **Architecture tests:** run `ApplicationModules.verify()`; boundary violations fail the job.
3. **Module/integration tests:** verify use cases, events, and database behavior; provision required test infrastructure.
4. **Report and block merge:** surface failing tests and causes so they are fixed immediately on the pull request.

Points to keep in mind when designing the gate:

- The architecture test must be part of the test suite actually executed by CI, not written and skipped.
- If tests depend on a database, the runner needs the appropriate infrastructure (such as Docker for Testcontainers), migrations, and stable configuration.
- Do not work around architectural failures by exposing every package as public API or disabling tests; first examine whether the dependency fits the module's responsibility.
- Use compatible versions of Spring Boot, Spring Modulith, and test dependencies via the project's BOM or dependency management configuration. API names in this lesson illustrate common mechanisms; check against your actual version before copying verbatim into a codebase.

## 10. A Typical Violation-Resolution Workflow

**Situation:** `OrderService` just added an import from `inventory.internal.StockRepository` to check sellability.

**Step 1 — Run `ApplicationModules.verify()`.** The check detects that an internal type of `inventory` is being used by the `order` module. The failure highlights a design decision to review, not just an import line to relocate.

**Step 2 — Clarify business ownership.** Who owns inventory rules? If `inventory` owns them, `order` should not directly access the repository and decide stock updates.

**Step 3 — Choose the right contract.** If a synchronous result is required, consider a narrow public API on the inventory module. If the workflow allows processing after order creation, consider a domain event. Choosing between a synchronous call and an event depends on consistency requirements and user experience, not merely technology preference.

**Step 4 — Add tests for the new contract.** Verify that `order` issues the request/event properly, `inventory` applies stock rules correctly, and data persistence and error handling meet requirements.

**Step 5 — Re-run the gate.** The architecture test must pass because dependencies are valid; module/integration tests must pass because business behavior remains correct. Both conditions are necessary.

## 11. Hands-on Exercises

**Context:** Use a Spring Boot application with `order` and `inventory` structured as in Section 3. You do not need to build a full e-commerce system; create just enough use cases and data to test a clear contract.

1. Write `ModularityTests` using `ApplicationModules.of(ShopApplication.class).verify()`. Run it in your project and record the list of detected modules.
2. Intentionally create a reference from `order` to a `public` type inside `inventory.internal`. Predict the outcome, run the architecture test, and read the violation report. Then remove the invalid reference.
3. Create `OrderPlaced` and `OrderService` following the example. Write an `@ApplicationModuleTest` verifying the event is published exactly once with the right order ID.
4. Add an `inventory` listener and a test verifying the outcome of consuming the event. If the listener runs asynchronously, use condition-based waiting or `Scenario` instead of `Thread.sleep(...)`.
5. If you have a database, add one successful persistence case and one failure/rollback case. Explain the expected results based on actual transactions.
6. Add these tests to your CI test command. Introduce an intentional boundary violation and confirm the gate turns red; fix it and confirm the gate turns green.

**Self-assessment criteria:**

- I can distinguish the public API from the internals of each module.
- I can explain an architectural violation even when the code compiles cleanly.
- I do not confuse a **published** event with an event that has been **successfully processed**.
- I know which tests verify module behavior, which verify transactions/databases, and which verify integration flows.
- I have evidence that checks run automatically on source code changes.

## 12. Review Questions and Takeaways

**1. Why can unit tests for `OrderService` pass while the application still has architectural violations?** Because unit tests typically verify a single behavior or class; they do not necessarily verify which module is allowed to depend on which.

**2. Does `ApplicationModules.verify()` replace `@ApplicationModuleTest`?** No. One verifies architectural boundaries; the other tests bean and use-case behavior within module scope.

**3. Once events are used, are modules completely decoupled?** Not completely. Consumers still depend on the event contract; the system also has requirements around transactions, delivery, idempotency, and error handling.

**4. When should you test with a real database or Testcontainers?** When the behavior to verify depends on SQL, migrations, constraints, locking, isolation, or commit/rollback semantics that fake/in-memory implementations cannot adequately reflect.

**5. Why should module verification be present in CI?** Because it turns design principles into repeatable checks on every change; a boundary-violating import is caught before integration.

### Conclusion

Spring Modulith Verification Testing solves a core challenge of modular monoliths: **preventing the initial module structure from eroding during development while proving that modules still behave properly when collaborating through APIs, events, and data**. Start with `ApplicationModules.verify()` for architectural boundaries; continue with `@ApplicationModuleTest`, event testing, and database testing for behavior; and finally use CI to uphold those commitments across every code change.
