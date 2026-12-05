# The Role of Spring Modulith in Spring Boot Application Architecture

Spring Boot makes it convenient for developers to build and operate Spring-based Java applications: auto-configuring components, managing beans through `ApplicationContext`, and providing a foundation for web, data, security, and integration. Yet as an application grows, **Spring Boot does not automatically enforce boundaries between business domains**. Packages that appear separate can still cross-call, access one another's repositories, or form dependency cycles while the system continues compiling and running.

**Spring Modulith** adds a perspective and toolkit built for the **modular monolith**: still deploying one Spring Boot application, while organizing source code into **application modules** whose boundaries, APIs, and dependency rules can be expressed and verified. Alongside architectural verification, Spring Modulith supports module-scoped testing, event communication, event observation, and structural documentation so teams can preserve design integrity as the application evolves.

This lesson belongs to the **Introduction** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The learning scope emphasizes boundary verification via `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event, database, and integration testing, and establishing a **CI quality gate** to catch invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the architectural problem Spring Modulith solves in a long-lived Spring Boot application.
2. Distinguish **Spring Boot**, **Spring Modulith**, **application modules**, **Spring beans**, and **Spring `ApplicationContext`**.
3. Describe how to organize an application by business capability and identify a module's public API and internal packages.
4. Use `@ApplicationModule`, `allowedDependencies`, and `@NamedInterface` to express architectural contracts when needed.
5. Recognize the roles of `ApplicationModules.verify()`, `@ApplicationModuleTest`, `PublishedEvents`, and integration tests.
6. Explain why events reduce direct coupling between producers and consumers yet still demand explicit contracts, transactions, and error handling.
7. Select appropriate checks for CI while recognizing Spring Modulith's limitations.

## 2. The Challenge of Scaling a Spring Boot Application

An early application with a few controllers, services, and repositories is usually easy to understand. Over several years, business domains and team size grow. When code is organized solely by technical layer, the structure might look like:

```text
com.example.shop
├── controller
│   ├── OrderController.java
│   ├── InventoryController.java
│   └── PaymentController.java
├── service
│   ├── OrderService.java
│   ├── InventoryService.java
│   └── PaymentService.java
├── repository
│   ├── OrderRepository.java
│   ├── StockRepository.java
│   └── PaymentRepository.java
└── model
    ├── Order.java
    ├── Stock.java
    └── Payment.java
```

This is **packaging by technical layer**. It is not always wrong: for small, straightforward applications, this layout can suffice. Problems arise when business logic expands without clear boundaries between domains. A change in order handling can directly call `StockRepository` and write a `Payment` because every type is readily accessible.

Common warning signs include:

- **Spreading dependencies:** the order module knows far too much about inventory entities, repositories, and tables.
- **Long change ripples:** changing one payment rule forces updates across unrelated areas.
- **Cyclic dependencies:** orders call inventory, and inventory calls back into orders for order status.
- **Hard-to-isolate tests:** testing one use case requires booting nearly the entire application.
- **Conventions living only in people's heads:** the team says "don't call internal packages," yet CI never checks it.
- **Silent architectural regressions:** unit tests stay green because they only verify function outputs in written scenarios.

Spring Modulith focuses on making **business boundaries verifiable structures inside a Spring Boot application**. It does not force an application to split into multiple microservices to achieve modularity.

## 3. Where Does Spring Modulith Sit in the Spring Ecosystem?

| Component | Primary role | Does not guarantee on its own |
|---|---|---|
| **Spring Framework** | IoC container, dependency injection, transactions, events, and core mechanisms | A single domain-boundary model for every application |
| **Spring Boot** | Configures and runs Spring apps; integrates web, data, and infrastructure | Which module may depend on which |
| **Spring Modulith** | Application module model, dependency verification, test support, events, and module docs | That all business rules, transactions, and operations are right |
| **JUnit, Spring Test, Testcontainers, and test tools** | Execute checks with assertions and appropriate environments | Inferring contracts the team has not specified |

A practical mental model is: **Spring Boot runs the application; Spring Modulith helps keep that application modular over time**.

Spring Modulith does not by default:

- create a separate process or separate Spring `ApplicationContext` per application module;
- turn modules into independently deployable services;
- create a separate database or schema per module;
- prevent every instance of modules touching each other's data via SQL;
- replace designing domain models, APIs, transactions, or error-handling policies;
- guarantee exactly-once event processing just by adding an annotation.

In a typical modular monolith, application modules **run together inside one Spring Boot application sharing a JVM and context**. Modular structure clarifies ownership and can ease future extraction if needed; migrating to microservices should not be treated as a mandatory goal.

## 4. Organizing Applications by Business Module

Instead of grouping files globally by controller/service/repository, organize them by **business capability**:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── OrderController.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   ├── InventoryAvailability.java
│   └── internal
│       ├── StockRepository.java
│       └── OnOrderSubmitted.java
└── payments
    ├── PaymentApi.java
    └── internal
        └── PaymentRepository.java
```

Inside each module, controllers, services, repositories, and other classes can still exist. What changes is **ownership placement**: `inventory`'s repository sits inside the inventory domain's implementation rather than acting as a shared resource for every service.

With Spring Modulith's **default** detection, direct subpackages beneath the application's root package are typically detected as application modules. In this example, those are `orders`, `inventory`, and `payments`. Spring Modulith also supports custom module detection when project structure differs.

### 4.1. What Comprises a Module Boundary?

Each module needs clear answers to these questions:

- Which business rules and data belong to this module's responsibility?
- Which public APIs may other modules use?
- Which implementation details must stay internal?
- Which other modules or interfaces is this module allowed to depend on?
- When communicating via events, what do producer and consumer commit to?

In the default model, types in a module's root package can belong to the **module's public API**. Types inside subpackages like `inventory.internal.StockRepository` are treated as **internal** unless intentionally exposed.

This differs from Java visibility. A type that is `public` in Java yet located inside an internal package can still be deemed **disallowed for external modules** by Spring Modulith.

### 4.2. Module Model and Spring ApplicationContext

`ApplicationModules` models package structure, APIs, and dependencies. Spring's `ApplicationContext` manages beans, configuration, wiring, and runtime lifecycle.

```mermaid
flowchart TB
    App["One Spring Boot application"]
    App --> Graph["ApplicationModules model<br/>orders, inventory, payments"]
    App --> Context["One Spring ApplicationContext<br/>OrderService, listener, repository beans"]
    Graph --> Rules["Boundaries and dependency rules"]
    Context --> Runtime["Bean wiring and runtime behavior"]
```

Both models complement each other:

- Module dependencies can be **architecturally invalid** even when Spring injects beans cleanly.
- Dependencies can be **architecturally valid** while the Spring context still fails due to a missing bean or config.
- Both can pass while business behavior is still wrong, e.g., an event carrying an inaccurate quantity.

Therefore you must verify **structure, bootability, and behavior** according to their respective goals.

## 5. How Does Spring Modulith Express Dependency Contracts?

### 5.1. Expose Narrow APIs, Keep Implementations Internal

An example public contract for `inventory`:

```java
package com.example.shop.inventory;

import java.util.UUID;

public interface InventoryAvailability {
    boolean hasEnough(UUID productId, int quantity);
}
```

Inside `inventory.internal`, the module can implement that interface using whatever repository or storage mechanism it chooses. Other modules should depend only on `InventoryAvailability` when calling inventory's API is architecturally permitted.

Accessing `inventory.internal.StockRepository` directly may compile if the type is `public`, yet creates coupling to **implementation details**. Changing inventory persistence would then force code changes in other domains.

### 5.2. Restrict Allowed Module Dependencies

Spring Modulith provides `@ApplicationModule` with `allowedDependencies` to clarify dependency direction. For example, if `inventory` may only use `orders`'s event contract, `inventory/package-info.java` can declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

The notation `orders::events` states that `inventory` may use the **named interface** `events` exposed by `orders`. To expose it, annotate `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

As a result, inventory can reference event contracts in `orders.events`, yet cannot access `orders.internal.OrderRepository`.

Distinguish two conditions:

1. **API scope:** whether the type is exposed as part of a valid interface on the target module.
2. **Dependency permission:** whether the source module is allowed to use the target module or named interface.

A public API is not necessarily usable by a given module if `allowedDependencies` restricts its allowed set. Conversely, listing a target module in `allowedDependencies` does not expose all internal implementations of that target module.

### 5.3. Cyclic Dependencies Break Boundaries

Suppose `orders` queries `inventory` stock synchronously via a public API, creating `orders -> inventory`. Meanwhile `inventory` references `OrderSubmitted` owned by `orders`, creating `inventory -> orders`. Both sides may use public types yet together form a **module dependency cycle**.

```mermaid
flowchart LR
    Orders["orders"] -->|"Calls inventory API"| Inventory["inventory"]
    Inventory -->|"Uses event type"| Orders
```

Resolution options include redesigning orchestration responsibilities, changing communication flows, or extracting an appropriate shared contract. Do not simply shuffle classes across packages just to turn verification green. Choose synchronous relations or events based on **consistency needs, user experience, and business ownership**.

## 6. ApplicationModules.verify(): Turning Design Principles into Tests

One of Spring Modulith's clearest roles is turning structural rules into **automated checks**, rather than leaving them in documentation or relying purely on code reviews.

A typical JUnit test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the application model from package structure/metadata; `verify()` checks supported rules, such as:

| Rule | Example violation | Harm |
|---|---|---|
| No cyclic dependencies between modules | `orders -> inventory -> orders` | Reduces ability to evolve independently |
| No use of internal types of other modules | `orders` references `inventory.internal.StockRepository` | Coupling to implementation details |
| Respect `allowedDependencies` | `inventory` is only allowed `orders::events` but calls `payments` API | Actual architecture diverges from contract |

The architecture test runs in JUnit and **does not need to invoke business flows or boot a full Spring Boot `ApplicationContext`** to inspect dependencies. However, it cannot replace all testing:

- It does not prove totals are calculated accurately.
- It does not prove listeners processed events successfully.
- It does not verify databases commit/roll back as intended.
- It does not confirm dynamic wiring via reflection, string configs, or SQL is valid.
- Results depend on how application modules are detected and actual declared rules.

A plain JUnit test can also verify calculations; the difference is **what assertions inspect**. `ApplicationModules.verify()` is an architectural check, whereas unit tests for `OrderService` typically check business outputs.

## 7. The Role of Events in Inter-Module Communication

Spring Modulith encourages treating **domain events** as a communication option between modules when consistency and ordering allow. This lets producers avoid directly calling consumer implementations.

For example, a user submits an order request:

```mermaid
flowchart LR
    Client["HTTP client"] --> Orders["orders: accepts request"]
    Orders --> Event["OrderSubmitted event"]
    Event --> Inventory["inventory: records stock hold"]
    Event --> Payments["payments: processes per contract"]
```

The diagram shows **runtime information flow**. At the type-dependency level, `inventory`'s listener references `OrderSubmitted` from `orders::events`; thus source-code dependency points from `inventory` to `orders`'s contract. The producer does not need to know consumer class names.

### 7.1. Defining Meaningful Event Contracts

File `orders/events/OrderSubmitted.java`:

```java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

The name `OrderSubmitted` communicates that an order request was accepted under the example's semantics. It **does not yet confirm that the order was persisted and committed to a database**. If business rules require the event to signify a durably placed order, design matching persistence and transaction boundaries, and pick an event name reflecting the true state.

For shared events, agree explicitly on:

- **Semantics:** what domain occurrence the event announces.
- **Payload:** IDs, quantities, units, and fields consumers may rely on.
- **Timing:** published pre- or post-commit, and whether handling is asynchronous.
- **On failure:** how consumers retry or compensate.
- **On redelivery:** which idempotency key prevents duplicate side effects.
- **Schema changes:** how consumers are impacted when types or field semantics evolve.

Events do not eliminate coupling. They shift part of the coupling from direct method calls to **data and semantic contracts** that must remain stable.

### 7.2. A Simple Producer in Spring Boot

File `orders/OrderService.java`:

```java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderSubmitted;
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

This snippet intentionally omits a repository; its purpose is illustrating how Spring's `ApplicationEventPublisher` announces a business contract. It is not yet a complete production ordering use case. In a real system, if consumers rely on committed order data, the producer must apply appropriate transactions and publication timing.

### 7.3. Consumer in Another Module

File `inventory/internal/OnOrderSubmitted.java`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    private final ReservationService reservations;

    OnOrderSubmitted(ReservationService reservations) {
        this.reservations = reservations;
    }

    @EventListener
    void on(OrderSubmitted event) {
        reservations.recordRequest(
            event.orderId(), event.productId(), event.quantity()
        );
    }
}
```

`ReservationService` above is an **assumed internal collaborator**; running the example requires implementing an appropriate service and storage. With default `@EventListener`, dispatch is typically synchronous within the publish call unless the event multicaster or listener configuration is changed.

Spring Modulith also provides `@ApplicationModuleListener` for listeners following transactional and async/post-commit semantics. When using it, ensure an active producer transaction, defined commit boundaries, failure/retry handling, and matching result observation timing. Never simply swap the annotation and expect identical behavior.

### 7.4. Managing Incomplete Event Processing

When the producer commits while a consumer fails to complete, the application needs a reliable policy. Spring Modulith includes **event publication** management mechanisms to track publications and support reprocessing according to your version and configuration. Even with a registry:

- Consumers still need an idempotency policy.
- Retries cannot substitute for transaction and data integrity rules.
- Ordering, timeouts, external dependency failures, and compensation still require design.
- Tests must match the configured publication store, transactions, and listeners.

Using events does not turn in-process Spring Events into a distributed message broker or provide an automatic "exactly once" guarantee for every business side effect.

## 8. Module-Scoped Testing with @ApplicationModuleTest

A standard Spring Boot application can use `@SpringBootTest` to boot a broad context. Yet if you only want to test one business capability, loading the entire application can tie tests to unrelated modules and infrastructure.

`@ApplicationModuleTest` builds a Spring TestContext scoped to **an application module**. This test style lets you verify beans and use cases in the selected module while pulling in dependent modules when required.

| Bootstrap mode | Primary scope | When to use |
|---|---|---|
| `STANDALONE` (default) | Module under test | Business behavior and producer events inside the module |
| `DIRECT_DEPENDENCIES` | Module under test plus direct dependencies | Testing immediate collaboration with allowed dependency modules |
| `ALL_DEPENDENCIES` | Module under test plus transitive dependencies | Flows needing deeper related dependency layers |

Understand that the mode selects **application module scope in the test context**. It does not automatically provision a database or external service. If code requires a `DataSource`, broker, or transaction manager, tests must still supply matching configuration and infrastructure.

### 8.1. Testing Published Events

For `OrderService` in Section 7, place the test in package `com.example.shop.orders`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired OrderService orders;

    @Test
    void emitsOrderSubmittedWithExpectedData(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = orders.submit(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
    }

    @Test
    void rejectsInvalidQuantity(PublishedEvents events) {
        assertThatThrownBy(
            () -> orders.submit(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

`PublishedEvents` verifies events **published during the test**. This is evidence for the producer contract. It does not prove `inventory` handled the event, as the consumer may be outside the `STANDALONE` context or run asynchronously.

### 8.2. Testing Consumers and Asynchronous Events

For consumers, verify business outcomes: which reservation was persisted, how stock changed, and final state on duplicates or failures.

If listeners run asynchronously, Spring Modulith Test offers `Scenario` to express a stimulus and wait for an observable event or state instead of guessing delays with `Thread.sleep(...)`. Verification must assert **consumer outcomes**, not merely event dispatch.

For example, an inventory-managing consumer needs reaction tests when:

- stock is sufficient;
- stock is insufficient;
- the same event is processed again;
- a transaction fails mid-way;
- the consumer is retried after failure.

Requirements involving commits or durable data require database integration tests.

## 9. Testing Data and Integration: Module Boundaries Are Not Transaction Boundaries

Spring Modulith does **not by default** provide a separate database per module. In a modular monolith, modules often share a `DataSource`/transaction manager and even a schema.

That does not diminish the value of modularization, yet requires verifying **data ownership and transaction behavior**.

| Risk | Example | Appropriate check |
|---|---|---|
| Code boundary violation | `orders` imports `inventory.internal.StockRepository` | `ApplicationModules.verify()` |
| Module logic bug | `orders` accepts quantity 0 | Unit or `@ApplicationModuleTest` |
| Wrong event | `OrderSubmitted` has wrong quantity | `PublishedEvents` and payload assertions |
| Consumer bug | Same event creates two reservations | Consumer/integration test |
| Transaction bug | Producer commits while consumer leaves partial writes | Transaction tests with realistic config |
| Concurrency bug | Two orders contend for the last unit | Database integration test verifying locking/isolation |
| HTTP/API bug | Order request fails to trigger expected flow | `@SpringBootTest`/MockMvc or real HTTP test |

For critical data, Testcontainers can provide PostgreSQL/MySQL or matching infrastructure to verify migrations, constraints, transactions, and concurrency far closer to production than mocked repositories.

A test checking only that `repository.save(...)` was called on Mockito **does not prove** a real database committed properly or prevented duplicates. Conversely, a green database test does not prove the module graph is valid.

When testing transactions, separate test transactions from business transactions. `@Transactional` on a test method can roll back the test transaction afterward; post-commit or separate-transaction listeners may observe data at different times. Design setup and assertions around the exact commit boundaries you intend to verify.

## 10. Architectural Documentation and Application Understandability

Spring Modulith is useful beyond test execution. Because it models application modules, it also supports **documenting module structure** and inter-module interfaces using tools provided by the library.

A module diagram or published API documentation helps new team members answer:

- Which modules exist in the application?
- Which module owns ordering, inventory, or billing?
- Which module may depend on which?
- Which types are public APIs and which are internal?
- Which module produces or consumes which events?

Deriving documentation **from the code model** reduces drift compared to hand-drawn diagrams, though it does not mean every architectural decision is inferred automatically. Rationales like "why synchronous calls were chosen over events," "who owns which tables," or "what consistency level is required" still belong in domain docs and ADRs.

Module model outputs can feed code reviews, architecture discussions, or onboarding guides. The key message is that **documentation, code structure, and verification must speak the same language**.

## 11. How Does Spring Modulith Differ from Microservices?

| Aspect | Spring Modulith in a modular monolith | Microservices |
|---|---|---|
| Deployment | Typically one Spring Boot application | Multiple independently deployed services |
| Inter-domain communication | In-JVM APIs and events, by design | Network APIs, brokers, and distributed protocols |
| Transactions | Can share a transaction manager/database | Typically require explicit cross-service transaction handling |
| Communication latency | Internal calls have low overhead | Network latency, timeouts, and network failures apply |
| Code boundaries | Module rules verified within one codebase | Separate repositories and deployable packages possible |
| Operational overhead | Usually fewer deployable components | Requires managing many services, observability, and integration infra |

This comparison describes common traits rather than absolute rules. A microservices architecture can still structure code inside each service with Spring Modulith; a modular monolith can still integrate with external systems over HTTP or brokers.

Spring Modulith fits best when:

- The current application is a growing Spring Boot monolith that does not yet need independent service deployments.
- The team wants clear domain boundaries and automated dependency rules.
- Multiple business capabilities collaborate within one app at moderate operational cost.
- Faster module-level testing and lower architectural regression risk are desired.

Choosing monolith vs. microservices also depends on organization size, availability goals, per-component scaling needs, deployment independence, data characteristics, and operational budgets. **Spring Modulith is a tool for modular architecture, not a mandatory stepping-stone to turn every system into microservices.**

## 12. Integrating Architectural Verification and Testing into CI

If module rules are checked only occasionally, a new import into an internal package can easily land on the main branch. Spring Modulith helps turn architectural commitments into **automated checks running in CI**.

```mermaid
flowchart TD
    PR["Pull request / code change"]
    PR --> ARCH["Architecture test<br/>ApplicationModules.verify()"]
    PR --> MOD["Module tests<br/>@ApplicationModuleTest"]
    MOD --> DATA["Event, DB, and integration tests"]
    ARCH --> GATE{"All mandatory checks pass?"}
    DATA --> GATE
    GATE -->|Yes| REVIEW["Eligible for review / merge"]
    GATE -->|No| FIX["Block merge and fix root cause"]
```

A sensible sequence includes:

1. **Compile/unit tests:** verify compilation, validation, and simple logic.
2. **Architecture verification:** run `ApplicationModules.verify()` on current module structure.
3. **Module tests:** verify use cases, module-scoped Spring beans, and event producers/consumers.
4. **Database/event integration tests:** verify transactions, idempotency, migrations, constraints, and infra-dependent listeners.
5. **System/API tests:** verify critical cross-module flows from application entry points.
6. **Quality gate:** ensure mandatory tests actually ran on the evaluated revision and fail on violations.

When the project uses wrappers:

```bash
# Maven Wrapper
./mvnw test

# Gradle Wrapper
./gradlew test
```

Both commands run tests configured in the `test` task/phase. If integration tests sit in a separate phase/task, CI must execute those too. Also provision Docker for Testcontainers or matching test infrastructure if used.

**Note on evidence:** a `BUILD SUCCESS` line alone does not prove `ApplicationModules.verify()` ran. Inspect test reports, skipped counts, commit SHA, and actual CI jobs. For a quality gate, "check defined" and "check mandatorily executed" are two different things.

## 13. Common Pitfalls When Adopting Spring Modulith

### 13.1. Splitting into Module Packages Without Defining Ownership

If `orders`, `inventory`, and `payments` are merely folder names while every repository is shared everywhere, boundaries bring little value. Start from **business responsibilities** and declare permitted APIs.

### 13.2. Moving Every Class to the Root Package to Make Architecture Tests Pass

An internal-package violation may tempt developers to move types into public packages. Doing so can turn internal implementations into contracts the module must support long-term. Ask **which use case consumers truly need**, then design an appropriately narrow API.

### 13.3. Using Events for Every Interaction

Events excel at decoupling producers and consumers, yet not every flow can accept asynchronous results or eventual consistency. When a business decision needs an immediate answer, a synchronous API may fit better. What matters is **choosing contracts per requirements**, checking cycles, and respecting overall module rules.

### 13.4. Confusing Published Events with Processed Events

`PublishedEvents` shows an event was published during the test. Consumers may reside outside a `STANDALONE` context or execute asynchronously. Write consumer tests and assert post-processing state rather than inferring from producer tests.

### 13.5. Relying Only on Full-Context Tests

`@SpringBootTest` has real value for integration testing, yet does not enforce architectural boundaries. A context can construct beans even while code depends on another module's internal types. `ApplicationModules.verify()` answers a different question.

### 13.6. Assuming Modules Have Fully Isolated Data

Package and module boundaries do not automatically split databases. If table ownership, transaction, or schema rules exist, reinforce them with matching data design and tests.

## 14. Step-by-Step Roadmap for Adopting Spring Modulith in an Existing App

A team with an existing Spring Boot application can adopt it incrementally:

**Step 1 — Map business responsibilities.** Identify domains such as `orders`, `inventory`, and `payments`. Document data owners, use cases, and essential interactions.

**Step 2 — Organize packages.** Place related components inside each module package. Keep repositories and implementations inside `internal`. Avoid relocating excessive classes purely for an idealized diagram.

**Step 3 — Define public contracts.** Identify APIs or events other modules genuinely need to consume. Use named interfaces to intentionally expose a subpackage.

**Step 4 — Express dependency directions.** Where helpful, declare `allowedDependencies`. Detect and break dependency cycles rather than exposing all implementations.

**Step 5 — Add architectural verification.** Create a JUnit test calling `ApplicationModules.of(ShopApplication.class).verify()`, check detected modules, and resolve identified violations.

**Step 6 — Write module tests.** Place tests inside module packages, apply `@ApplicationModuleTest`, and pick suitable bootstrap modes. Verify valid/invalid inputs, events, and critical states.

**Step 7 — Protect data and integration.** Add database integration tests, idempotency handling, transactions, and consumer checks where business rules require them. Use Testcontainers when real database engine semantics matter.

**Step 8 — Enable the CI quality gate.** Ensure mandatory architecture, module, and integration tests execute on every code change, preserving reports traceable to each revision.

These steps form a practical roadmap rather than requiring a single big-bang refactor. Prioritize modules with high cross-dependency risk or frequent changes.

## 15. Hands-on Exercise: From Spring Boot to Modular Monolith

**Context:** build a small Spring Boot app with `orders` and `inventory`. The goal is demonstrating how Spring Modulith expresses and preserves architectural boundaries while testing communication between the two modules.

### Part A — Build the Structure

1. Create `ShopApplication` in `com.example.shop` and two module packages `orders` and `inventory`.
2. Define `OrderSubmitted` in `orders.events` and expose `@NamedInterface("events")`.
3. In `inventory/package-info.java`, set `allowedDependencies = "orders::events"`.
4. Keep each module's repositories inside `internal`. Document which module owns which data.

### Part B — Verify Boundaries

1. Write `ModuleArchitectureTests` with `ApplicationModules.of(ShopApplication.class).verify()`.
2. Intentionally add an **actual type reference** from `inventory` to `orders.internal`, not just an unused import. Ensure code compiles in Java before running `verify()`.
3. Read the violation report and fix it by keeping dependencies strictly on valid public APIs or named interfaces.
4. If adding `orders -> inventory`, check for dependency-cycle risk and explain how to resolve it.

### Part C — Test Behavior

1. Implement `OrderService` publishing `OrderSubmitted` for valid inputs.
2. Use `@ApplicationModuleTest` and `PublishedEvents` to verify type, payload, emission count, and rejected inputs.
3. Implement a consumer in `inventory` and verify it produces the right state on event receipt.
4. Test duplicate event delivery and design an idempotency key per business rules.
5. If using a database and transactions, add integration tests against an appropriate schema/engine; document conclusions unproven by in-memory tests.

### Part D — Integrate with CI

1. Put architecture tests and required module/integration tests into a mandatory CI job.
2. Introduce an intentional dependency violation on a test branch, confirm the job turns red, and summarize the error output.
3. Restore the valid dependency and confirm the job passes.
4. Record test names, executed count, skipped count, and tested revision.

**Completion criteria:** you have a clear module model, explicit dependency boundaries, `verify()` catching at least one intentional violation, module tests verifying producer/consumer behavior, and CI executing mandatory checks.

## 16. Review Questions

**1. Spring Boot already manages beans—what does Spring Modulith add?**

Spring Modulith helps model and verify **application module boundaries**, enforce API-level dependency rules and architecture policies, and support module testing and documentation. Spring DI alone does not express those boundaries.

**2. Does an application with three application modules need three `ApplicationContext` instances?**

No. A typical modular monolith runs modules inside a single application and context; `@ApplicationModuleTest` scopes modules specifically during testing.

**3. Why might a `public` class in `inventory.internal` still be disallowed for other modules?**

Because Java visibility differs from application module API visibility. Spring Modulith enforces internal/public rules based on the module model.

**4. Does `ApplicationModules.verify()` prove order-placement business logic is correct?**

No. It verifies structural architectural rules supported by the library. You still need unit/module/integration tests for logic, events, data, and transactions.

**5. Does using events completely remove dependencies between modules?**

Not entirely. Consumers still depend on the event's type contract and semantics. Events remove the producer's need to call consumers directly in appropriate scenarios.

**6. When is `@ApplicationModuleTest` more helpful than always running full-app `@SpringBootTest`?**

When testing beans and use cases within a single module or defined dependency slice, isolating failures faster and reducing unrelated loaded components.

**7. A producer test confirmed `OrderSubmitted` was emitted—does that mean the consumer definitely processed it?**

No. You need consumer or integration tests observing processing results, especially with asynchronous listeners, separate transactions, and retries.

**8. Why is a CI quality gate needed?**

Because any code change can introduce invalid dependencies or regressions. CI turns architectural rules and behavioral contracts into automated checks before code integration.

## Conclusion

The central role of **Spring Modulith in Spring Boot applications** is enabling a single-deployment application to maintain a **clear, verifiable modular business structure**. Spring Boot supplies runtime, dependency injection, and application infrastructure; Spring Modulith models application module boundaries and dependencies, supporting event-driven collaboration, module-scoped testing, and architectural documentation.

Within **SPRING_MODULITH_VERIFICATION_TESTING**, that role becomes a concrete engineering workflow: use `ApplicationModules.verify()` to block invalid dependencies, `@ApplicationModuleTest` to test module behavior, event/database/integration tests to verify runtime outcomes, and put all essential checks into a **CI quality gate**. That way, modular monolith architecture stays protected across every change rather than existing only on an initial diagram.
