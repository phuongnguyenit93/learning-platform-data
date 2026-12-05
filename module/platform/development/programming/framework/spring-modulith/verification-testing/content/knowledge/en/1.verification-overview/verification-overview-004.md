# Why Are Unit Tests Not Enough to Catch Module Violations?

A **unit test** can run green, return the right result, and cover all branches of a method, while the application's architecture has already been breached: the orders module calls an internal repository of the inventory module directly; the payments module depends back on the orders module; or a module starts using an API outside its allowed dependency list. These defects rarely change a method's return value at the time the test is written, so unit tests have no reason to turn red.

With **SPRING_MODULITH_VERIFICATION_TESTING**, the goal does not stop at making a single function execute properly. We also need to verify **architectural boundaries** using `ApplicationModules` and dependency rules, test module behavior with `@ApplicationModuleTest`, test events, data, and integration flows, and integrate all necessary checks into a **CI quality gate** to prevent invalid dependencies and regressions.

This lesson belongs to the **Introduction** chapter and answers one central question: **why must a good unit test suite still be supplemented with Spring Modulith architectural verification?**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **what unit tests observe** and why a behavioral test can miss cross-module boundary violations.
2. Construct a scenario where a Mockito-based unit test runs green while production code dependencies point to an **internal package** of another module.
3. Identify two additional violation groups that unit tests typically do not guard against: **cyclic dependencies** and **dependencies outside the allowed list**.
4. Write structural verification using `ApplicationModules.of(...).verify()` and understand what that verification cannot assert.
5. Distinguish the roles of unit tests, `@ApplicationModuleTest`, event testing, database testing, and cross-module integration tests.
6. Design a CI quality gate that runs **both architectural verification and behavioral testing**.

## 2. Unit Tests Typically Verify the Behavior of a Unit of Code

In JUnit, a unit test typically invokes a class or method with controlled inputs and checks outputs, exceptions, or interactions with collaborators.

For example, the `orders` module has a service answering "is there enough stock to accept the order?". To test quickly, a team may mock the stock query and focus on checking the `quantity <= 0` rule or quantity comparison logic.

Such a unit test has real value: it runs fast, pinpoints logic bugs clearly, and has minimal infrastructure dependencies. Yet its assertions usually look like:

- With 7 items in stock and a demand of 2, the result must be `true`.
- With 1 item in stock and a demand of 2, the result must be `false`.
- A requested quantity of 0 must be rejected.
- The repository or collaborator is called with the expected arguments.

None of those assertions answers the question: **"Is this class allowed to reference a type belonging to the inventory module?"**. A call that returns the right value is not necessarily an **architecturally valid** call.

One distinction to make: it is entirely *possible* to write a JUnit test that inspects dependencies or packages. Yet when you do so, you are writing an **architecture test**, even though it also runs on JUnit. The limitation lies in **the subject and conditions being verified**, not in the framework name or the `@Test` annotation.

## 3. Example: Green Unit Tests, Broken Spring Modulith Boundaries

### 3.1. Intended Module Structure

Suppose a Spring Boot application has this layout:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── InventoryQueries.java
│   └── internal
│       └── StockRepository.java
└── billing
    ├── BillingFacade.java
    └── internal
        └── InvoiceRepository.java
```

With default module detection, `orders`, `inventory`, and `billing` are application modules directly beneath the root package. Types placed in the root package such as `inventory.InventoryQueries` serve as the conventional external interface. Types inside `inventory.internal` are considered **internal details** unless explicitly exposed via interface configuration.

The design rule is: **`orders` must not depend directly on `inventory`'s internal repository**. The inventory module owns its query logic, persistence, and data design changes.

### 3.2. Production Code with an Invalid Dependency

Suppose the internal repository has this interface:

```java
package com.acme.shop.inventory.internal;

import java.util.UUID;

// public in Java so other packages can compile against it,
// yet still an internal type under application module rules.
public interface StockRepository {
    int availableFor(UUID productId);
}
```

A developer wires it straight into `OrderService`:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.internal.StockRepository;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockRepository stocks;

    public OrderService(StockRepository stocks) {
        this.stocks = stocks;
    }

    public boolean canAccept(UUID productId, int quantity) {
        if (quantity <= 0) {
            return false;
        }

        return stocks.availableFor(productId) >= quantity;
    }
}
```

This compiles because `StockRepository` is `public`. At runtime, a Spring bean implementing the repository can also be injected into the service. However, **importing `inventory.internal.StockRepository` creates a dependency from `orders` to an internal part of `inventory`**.

Consequences may not show up immediately in the UI. Trouble surfaces when the inventory team wants to change the repository, adjust caching, or modify the data model: a detail belonging strictly to `inventory` now has external consumers.

### 3.3. Unit Tests Using Mockito Still Turn Green

A test focused on `OrderService` logic:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import com.acme.shop.inventory.internal.StockRepository;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {

    @Mock StockRepository stocks;

    @Test
    void acceptsOrderWhenStockIsEnough() {
        UUID productId = UUID.randomUUID();
        when(stocks.availableFor(productId)).thenReturn(7);

        OrderService service = new OrderService(stocks);

        assertThat(service.canAccept(productId, 2)).isTrue();
    }

    @Test
    void rejectsOrderWhenStockIsInsufficient() {
        UUID productId = UUID.randomUUID();
        when(stocks.availableFor(productId)).thenReturn(1);

        OrderService service = new OrderService(stocks);

        assertThat(service.canAccept(productId, 2)).isFalse();
    }

    @Test
    void rejectsNonPositiveQuantity() {
        OrderService service = new OrderService(stocks);

        assertThat(service.canAccept(UUID.randomUUID(), 0)).isFalse();
    }
}
```

All three tests pass because:

1. The mock returns the stock quantity configured for each scenario.
2. The comparison logic in `canAccept(...)` produces the expected result.
3. No full Spring application context is booted.
4. **No condition checks application module dependency restrictions**.

Even the test imports `inventory`'s internal type to create a mock. That does not cause the test to flag any violation. It merely demonstrates that the compiler sees the type and Mockito can stub its methods.

**Here is the key counterexample:** "Green unit tests" prove that the **written behavioral assertions** hold against mocked data; they do not prove that "production code respects module boundaries."

## 4. Module Architecture Is a Different Kind of Contract

In a modular monolith, at least two sets of guarantees must be protected:

| Contract group | Typical question | Appropriate test |
|---|---|---|
| **Behavior** | Given this input, does it return the right result, emit the right event, and save the right data? | Unit, module, integration tests |
| **Architecture** | Which module may call which? Are internal types used? Are there cycles? | Architecture verification |

Unit tests can confirm `OrderService.canAccept(...)` works properly across cases. Architecture tests verify whether `OrderService` is **allowed** to use `StockRepository`.

Diagrammatically, unit tests typically isolate a unit using mocks:

```mermaid
flowchart LR
    TEST["JUnit/Mockito test"] --> SERVICE["orders.OrderService"]
    SERVICE --> MOCK["Mock StockRepository"]
    MOCK -. "preconfigured values" .-> SERVICE
```

Meanwhile, the actual dependency graph contains an edge that must be verified:

```mermaid
flowchart LR
    ORDERS["orders"] -->|"import type"| REPO["inventory.internal.StockRepository"]
    REPO -. "internal part of" .-> INVENTORY["inventory"]
```

Mocking reduces runtime dependencies inside the test; it **does not remove the source-code dependency**. The compiler still sees the import and type; architecture verification can analyze that relationship even when behavioral tests never hit a real repository.

## 5. Beyond Internal Access, What Else Do Unit Tests Easily Miss?

### 5.1. Cyclic Dependencies Between Modules

Example:

- `orders` calls `inventory`'s public API to query stock availability.
- `inventory` uses a type from `orders` to read order status.
- Together they form the cycle `orders -> inventory -> orders`.

```mermaid
flowchart LR
    O["orders"] --> I["inventory"]
    I --> O
```

Unit tests for each service can mock the other module, so both suites pass. Yet at the module level, a dependency cycle prevents independent changes and can cause configuration or bean-initialization issues in certain situations.

**Note:** a source-level dependency cycle does not always cause Spring to throw a bean-creation error. Architecture checks catch **undesirable design relationships** even when the application still starts up.

### 5.2. Dependencies Outside the Allowed List

Suppose the team specifies that the `orders` module may only depend on `catalog`:

```java
// com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

If `orders` calls a **public** API of `inventory`, the call may satisfy Java visibility and avoid internal types. Yet it still violates `orders`'s **allowed dependencies list**.

"Another module's API is public" and "the current module is allowed to depend on that API" are **two separate conditions**. Behavioral tests on that public call can still pass because they know nothing about the architecture's dependency list.

The `allowedDependencies = "catalog"` example assumes a matching `catalog` module exists. If not, treat it as an illustrative snippet to adapt to your actual structure before running.

### 5.3. Promoting Implementation Details to Public API Just to Compile

A common "workaround" is moving a repository, entity, or implementation class to the module's root package, or making an entire subpackage public. That may stop the reference from being flagged as internal, yet it risks **breaking the API contract**: consumers become bound to details the module never meant to support long-term.

Therefore, when an architecture test fails, the right question is "Who owns this business responsibility and what narrow API should be exposed?", rather than "Where can I move this class so the test turns green?".

### 5.4. Event-Based Integration Can Have Semantic Bugs

Suppose `orders` emits `OrderPlaced` and `inventory` listens and reserves stock.

A publisher unit test can verify that `ApplicationEventPublisher.publishEvent(...)` is invoked with an `OrderPlaced` object. Even so:

- The event might be emitted **before the order commits**, violating the "order already persisted" contract.
- The consumer might process the same event twice and deduct stock twice.
- An asynchronous listener might fail after the unit test has already finished.
- The payload might omit needed fields or interpret `quantity` differently from the consumer.

These are **behavioral and integration testing gaps**, not necessarily module structure violations. They remind us that adding architecture tests alone does not guarantee runtime correctness.

## 6. What Does ApplicationModules.verify() Verify?

Spring Modulith provides `ApplicationModules` to model an application's modules. An architecture test can be written very concisely:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityVerificationTests {

    @Test
    void verifiesArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test can run as part of the project's JUnit test suite. It builds a module model from the application's root package and checks the architectural rules supported by Spring Modulith. Under default module configuration, typical violations include:

| Violation | Clue in code | Why unit tests easily miss it |
|---|---|---|
| Internal package access | `orders` uses `inventory.internal.StockRepository` | Mocked repository still returns expected values |
| Cyclic dependency | `orders -> inventory -> orders` | Each class is tested separately with mocked collaborators |
| `allowedDependencies` violation | `orders` calls `inventory` API despite allowing only `catalog` | Unit tests do not evaluate module rules |
| Reference beyond exposed interface | Module uses a subpackage outside permitted APIs/named interfaces | Compiler sees a `public` type, while tests inspect only outputs |

In Section 3's example, `verify()` reports a violation because `OrderService` uses `StockRepository` from `inventory`'s internal package. That result is independent of whether the quantity comparison logic is right.

### 6.1. Separating Test Runner Framework from Test Purpose

`ModularityVerificationTests` is also a JUnit class with `@Test`. Yet its content is **cross-module architectural analysis**, not testing an isolated method. Thus, saying "unit tests are not enough" does not mean "JUnit cannot do it"; it means **typical behavioral unit tests lack the architectural assertions required**.

### 6.2. What Does Architectural Verification Not Prove?

`verify()` does not prove on its own that:

- Stock counts, prices, or payment totals are calculated accurately.
- An event was successfully processed by a consumer.
- Database transactions commit or roll back as expected.
- The system avoids race conditions when concurrent requests update the same data.
- Every dynamic dependency via reflection, string-based config, or SQL is detected and evaluated.

The outcome of `verify()` also depends on **how Spring Modulith detects modules**, named interfaces, active rule scope, and actual code dependencies. If application modules are not configured as intended, fix the model and re-verify. Architecture tests are scoped checks, not proof that every design aspect and runtime requirement is correct.

## 7. How to Fix a Violation While Preserving Behavior?

Return to `OrderService` using the internal `StockRepository`.

A clean fix for a synchronous call is for `inventory` to expose a narrow API in its root package:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface StockAvailability {
    boolean hasEnough(UUID productId, int quantity);
}
```

`inventory` implements that API using its internal repository:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class StockAvailabilityService implements StockAvailability {

    private final StockRepository stocks;

    StockAvailabilityService(StockRepository stocks) {
        this.stocks = stocks;
    }

    @Override
    public boolean hasEnough(UUID productId, int quantity) {
        return quantity > 0
            && stocks.availableFor(productId) >= quantity;
    }
}
```

`orders` depends on the **public contract**:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockAvailability availability;

    public OrderService(StockAvailability availability) {
        this.availability = availability;
    }

    public boolean canAccept(UUID productId, int quantity) {
        return quantity > 0
            && availability.hasEnough(productId, quantity);
    }
}
```

Now unit tests can be updated to mock `StockAvailability` instead of the internal repository. Expected behavior is preserved while `inventory`'s storage details are no longer directly referenced by `orders`.

**One extra check is needed:** if the architectural contract **forbids** `orders -> inventory`, calling the public `StockAvailability` still violates the dependency list or creates a cycle. In that case, re-evaluate the business flow—such as placing orchestration in an appropriate module or using events if asynchronous processing is acceptable. Not every dependency cycle can be solved simply by renaming an interface.

Furthermore, `hasEnough(...)` is a point-in-time inventory read; it **does not guarantee** stock remains available when the order completes. If the business requires reserving stock, define a reservation use case with clear transaction rules and test consistency separately.

## 8. What Does @ApplicationModuleTest Add Beyond Unit Tests?

`@ApplicationModuleTest` tests behavior inside **the Spring context of an application module**. Instead of instantiating objects manually and mocking every collaborator, tests run Spring-managed beans within the selected module scope.

Common modes:

| Bootstrap mode | Primary scope | Value |
|---|---|---|
| `STANDALONE` (default) | The module under test | Tests bean collaboration and internal use cases with minimal scope |
| `DIRECT_DEPENDENCIES` | The module under test plus direct dependencies | Tests immediate integration points |
| `ALL_DEPENDENCIES` | The module under test plus transitive dependencies | Tests flows requiring deeper dependency layers |

If `OrderService` depends on an internal bean from another module, `@ApplicationModuleTest` in `STANDALONE` mode **may** fail to build the context when that collaborator is absent. That is a useful diagnostic signal, yet **not a complete replacement** for `ApplicationModules.verify()`: a test could use mocks, change bootstrap mode, or wire extra beans to pass despite broken architectural dependencies.

### 8.1. Example: Testing an Event Contract Within Module Scope

To see what `@ApplicationModuleTest` verifies, consider an example independent of Section 3's repository.

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderSubmitted(UUID orderId) {}
```

```java
package com.acme.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderCreator {

    private final ApplicationEventPublisher events;

    public OrderCreator(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID submit() {
        UUID id = UUID.randomUUID();
        events.publishEvent(new OrderSubmitted(id));
        return id;
    }
}
```

Test:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired OrderCreator creator;

    @Test
    void publishesOrderSubmitted(PublishedEvents events) {
        UUID orderId = creator.submit();

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::orderId, orderId))
            .hasSize(1);
    }
}
```

The test verifies a **behavioral contract**: invoking the use case emits one `OrderSubmitted` with the matching order ID. This example does not include database persistence; publication proves neither that the order committed nor that listening consumers finished processing.

A production project should also test payload details, ensure no event is emitted on invalid input, and verify persisted data effects if the use case writes to storage.

## 9. What Do Event, Database, and Integration Tests Protect?

When unit tests merely stub repositories or event publishers, they cannot faithfully reflect behaviors tied to Spring context, transactions, databases, and inter-module coordination.

| Practical question | Test to add | Failure example |
|---|---|---|
| Does the producer emit the right event type and payload? | `@ApplicationModuleTest` with `PublishedEvents` | `OrderSubmitted` has wrong ID |
| Does the consumer handle the event properly? | Consumer module or integration test | Received event but failed to update stock |
| Has an asynchronous listener finished? | `Scenario` test awaiting observable event/state | Test reads state too early |
| Do commits and rollbacks behave properly? | Database integration test, optionally with Testcontainers | Mid-transaction failure leaves invalid records |
| Is processing the same event twice safe? | Consumer integration test and data constraints | Stock deducted twice |
| Does the order–inventory–billing flow succeed? | Cross-module/API integration test | Order reports success even when stock reservation failed |

Spring Modulith Test offers `Scenario` to define a stimulus and await an **observable** result when testing event flows, which is much better suited than arbitrary `Thread.sleep(...)` calls in asynchronous scenarios.

For example, a real system with post-commit listeners or separate-transaction consumers must be tested along **actual transaction boundaries**. Do not assume `@Transactional` on the test method proves production commit/rollback paths: the test's transaction may roll back at the end while a consumer executes in its own transaction.

When real SQL semantics, constraints, locking, or isolation matter, run against an appropriate test database; Testcontainers is one option for using the same database engine as production. That validates runtime behavior, distinct from validating dependency edges.

## 10. A Brief Diagram of the Four Protection Layers

```mermaid
flowchart TD
    CHANGE["Source code change"] --> ARCH["Architecture verification<br/>ApplicationModules.verify()"]
    CHANGE --> UNIT["Unit tests<br/>JUnit + Mockito"]
    UNIT --> MODULE["Module tests<br/>@ApplicationModuleTest"]
    MODULE --> INTEG["Event / DB / Integration tests"]
    ARCH --> GATE{"Quality gate passed?"}
    INTEG --> GATE
    GATE -->|Yes| REVIEW["Eligible for merge review"]
    GATE -->|No| FIX["Fix dependency or regression"]
```

Each layer answers its own question:

1. **Architecture test:** are modules wired validly?
2. **Unit test:** does a unit process data per expected rules?
3. **Module test:** do beans and contracts within one module work together properly?
4. **Event/DB/integration test:** what happens with real transactions, listeners, and data?

An application can pass all three behavioral layers being tested while still violating architecture. Conversely, `verify()` can pass while data or calculations are wrong. Therefore **no single layer replaces all the others**.

## 11. Adding Architecture Verification to CI to Prevent Recurring Violations

In team workflows, simply reminding everyone "don't import `internal` packages" is unreliable: new developers do not know every convention; code reviews miss details; refactoring introduces new dependencies without the author noticing.

When `ModularityVerificationTests` is part of the mandatory JUnit suite executed by CI, module rule violations fail the job right alongside behavioral test failures.

Example commands for projects with wrappers:

```bash
# Maven Wrapper
./mvnw test

# Gradle Wrapper
./gradlew test
```

A minimal GitHub Actions workflow for a Maven project might look like:

```yaml
name: Verify Java modules

on:
  push:
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run JUnit tests including architecture verification
        run: ./mvnw -B test
```

This example assumes Maven Wrapper and Java 21; replace them with the Java version and build tool compatible with your codebase. If integration tests are split into another phase/task, the workflow must run **that phase/task as well** and provision databases/Docker as needed. A job running only unit tests while skipping required architecture or integration tests **fails to achieve the quality gate**.

Interpreting CI outcomes:

- **Red architecture test, green behavior test:** inspect referenced internal types, dependency cycles, or `allowedDependencies` before concluding the feature is safe to merge.
- **Green architecture test, red behavior test:** inspect logic, event schemas, persistence, or transactions; do not alter module boundaries arbitrarily.
- **Both red:** investigate and fix each root cause, then re-run the mandatory test suite.

## 12. Workflow for Resolving a Module Violation

Suppose a pull request adds a "check stock before accepting order" feature. Mockito unit tests pass, while `ModularityVerificationTests` fails because `orders` uses `inventory.internal.StockRepository`.

**Step 1 — Read the reported dependency failure.** Identify the source module (`orders`), target module (`inventory`), internal type (`StockRepository`), and business intent of the call.

**Step 2 — Clarify responsibilities.** If inventory owns supply availability rules, `orders` should not know repository structure or stock tables.

**Step 3 — Design a valid contract.** If a synchronous result is required, consider a narrow API such as `StockAvailability`. If the flow allows deferred processing, consider a domain event; this choice affects data consistency and user experience and requires an explicit decision.

**Step 4 — Check overall dependency direction.** Do not introduce an `orders <-> inventory` cycle while fixing it. Use `@ApplicationModule(allowedDependencies = ...)` or named interfaces when they accurately express boundaries and dependency policy.

**Step 5 — Keep behavioral tests.** Unit tests for availability checks should remain, mocking the **public API** instead of the internal repository. Add module/integration tests if the use case relies on data and transactions.

**Step 6 — Re-run all checks.** `verify()` must pass because dependencies are valid, and behavioral tests must pass because business rules were preserved during refactoring.

This approach safeguards both **correct behavior** and **sound design**, avoiding moving classes around or opening `public` modifiers merely to silence errors.

## 13. Hands-on Exercises

**Context:** create a Spring Boot project with root package `com.acme.shop` and two application modules `orders` and `inventory`, using Spring Modulith and test dependencies matching your project version.

### Part A — Observe the Limits of Unit Tests

1. Create `inventory.internal.StockRepository` and `orders.OrderService` as in Section 3. Ensure there is an **actual compiled type reference** via a field or constructor, not just an unused import line.
2. Write Mockito unit tests for sufficient stock, insufficient stock, and invalid quantity.
3. Run the unit tests and explain why these assertions say nothing about internal package access rules.

### Part B — Use Spring Modulith to Catch the Violation

1. Add `ModularityVerificationTests` calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Run verification and read the violation report for `orders -> inventory.internal`.
3. Replace the internal repository with a public API from `inventory` if that synchronous dependency fits the architecture.
4. Re-run both the architecture test and unit tests to verify behavior was not compromised while fixing structure.

### Part C — Create and Explain Two Additional Violations

1. Add a reverse dependency from `inventory` to `orders` to create a cycle; use architectural verification to detect it, then break the cycle.
2. Declare explicit `allowedDependencies` on a module; try calling a disallowed module and observe the output.
3. Explain why merely mocking collaborators produces no warning for either of these violations.

### Part D — Runtime Testing and Quality Gate

1. Add an `@ApplicationModuleTest` checking an `orders` use case and published events via `PublishedEvents` if the use case emits events.
2. Add consumer tests or database integration tests if stock handling runs inside a transaction.
3. Place architecture verification alongside mandatory behavioral tests in CI.
4. Introduce an intentional boundary violation to confirm the gate turns red; fix it and confirm the gate turns green.

**Completion criteria:** you present **evidence of green unit tests with a red `verify()`**, explain accurately why; after fixing the dependency, both architecture and behavior pass; and you can distinguish which aspects must be tested with event/DB/integration tests.

## 14. Mistakes to Avoid

| Statement | Assessment | Explanation |
|---|---|---|
| "100% unit test coverage means module boundaries cannot be violated." | **False** | Coverage measures executed lines, not the validity of the dependency graph. |
| "Adding `public` lets any other module use the type legitimately." | **False** | Java `public` does not equate to an application module's public API. |
| "Mockito removes the dependency between two modules." | **False** | Mockito swaps collaborators at test runtime; type/import dependencies in production code remain. |
| "Unit tests and architecture tests both use JUnit, so they are the same." | **False** | The runner framework does not dictate what properties are verified. |
| "`@ApplicationModuleTest` replaces all `verify()` calls." | **False** | Module tests mainly test module behavior/context; explicit architectural verification is still needed. |
| "Green `verify()` means events and databases work properly." | **False** | Runtime, transaction, idempotency, and integration tests are still required. |
| "Architecture only needs checking at project kickoff." | **False** | Any pull request can introduce new dependencies; running the gate continuously prevents regressions. |

## 15. Review Questions and Suggested Answers

**1. An `OrderService` directly calls `inventory.internal.StockRepository`, yet all unit tests pass. Where is the problem?**

In the **architectural contract between modules**. Unit tests only validate the written input–output cases, while `orders`'s dependency points to an internal type of `inventory`.

**2. Why can we not rely solely on the compiler to detect this issue?**

The Java compiler checks language visibility and type validity. It does not natively enforce Spring Modulith application module boundaries. A `public` type in an internal package can still be referenced in Java.

**3. Can an architecture test be written using JUnit?**

Yes. `ApplicationModules.of(ShopApplication.class).verify()` is typically invoked inside a JUnit test method. It is an architecture test because it verifies module relationships, even though it uses the same JUnit runner as unit tests.

**4. Is a dependency between two modules via a public API always valid?**

No. You must also check dependency policies like `allowedDependencies` and cycle risks. A public API solves only part of the contract.

**5. When is `@ApplicationModuleTest` needed instead of only unit tests?**

When you need to test how beans and use cases inside a module collaborate through a Spring context, emit events, or rely on Spring features mocked out in plain Java tests. Choose an appropriate bootstrap scope and required test infrastructure.

**6. Does a published event guarantee that consumers finished their work?**

No. Publisher tests must be complemented with consumer tests, asynchronous/transaction listener tests, and data state checks per requirements.

**7. What minimum evidence should a quality gate retain?**

An architectural verification check actually executed in CI alongside mandatory behavioral tests; when events, databases, or critical integrations exist, those tests must also run under appropriate CI configuration.

## Conclusion

**Unit tests are essential for verifying the correctness of an individual unit of logic, yet they normally do not verify architectural boundaries between application modules.** Mocks can help `OrderService` pass tests even while depending on `inventory.internal.StockRepository`; isolated tests can also overlook cyclic dependencies or `allowedDependencies` violations.

With Spring Modulith, complement them with **`ApplicationModules.verify()`** to catch module violations detectable from source code and architectural declarations. Continue with **`@ApplicationModuleTest`**, event tests, database tests, and integration tests to prove runtime behavior. Put both test groups into your **CI quality gate** to protect both design boundaries and business outcomes across every change.
