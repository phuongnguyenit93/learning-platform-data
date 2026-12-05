# How Does the Module Model Relate to ApplicationContext?

A Spring Boot application can have three application modules—`orders`, `catalog`, and `payments`—yet still start **a single Spring `ApplicationContext`** in production. Conversely, during testing with `@ApplicationModuleTest`, Spring Modulith can bootstrap a context containing only the module under test and selected dependencies. These two views are closely related yet not identical.

**The module model** answers: *Which business parts is the application divided into, what are the public APIs, and which module is allowed to depend on which?* **`ApplicationContext`** answers: *In this run, which beans did Spring register, how are they created, and which beans are wired together?*

This lesson belongs to the **Introduction** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Within this topic, we use `ApplicationModules` to verify boundaries and dependency rules, `@ApplicationModuleTest` to test parts through a Spring context, event, database, and integration tests to verify runtime behavior, and then combine these checks into a **CI quality gate** to catch invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **application module** in Spring Modulith from a **Spring bean** and a **Spring `ApplicationContext`**.
2. Explain why an application with multiple modules typically shares one context when running in production.
3. Use `ApplicationModules.of(ShopApplication.class).verify()` to verify the module model without running a business flow.
4. Understand how `@ApplicationModuleTest` selects bean scope during bootstrap, including `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES`.
5. Analyze scenarios where **architecture is valid yet the context fails to start**, or **the context starts successfully yet architecture is broken**.
6. Choose testing strategies for module contracts, events, databases, and CI.

## 2. Two Models Viewing the Same Application from Two Sides

Imagine a retail system with three business domains:

- `orders` accepts and manages orders;
- `catalog` provides product information;
- `payments` manages payments.

Viewed architecturally, the modules and dependency relationships might look like:

```mermaid
flowchart LR
    Orders["orders"] -->|"Product API"| Catalog["catalog"]
    Payments["payments"] -. "event contract" .-> Orders
```

Arrows in the diagram indicate that **the source module uses types or contracts from the target module**. They do not mean each module runs in a separate Spring context.

Viewed through dependency injection, the same application looks like:

```mermaid
flowchart TB
    Context["Spring ApplicationContext"]
    Context --> OrderBean["OrderService bean"]
    Context --> CatalogBean["ProductCatalog implementation bean"]
    Context --> PaymentBean["PaymentService bean"]
    Context --> EventBus["ApplicationEventPublisher / event infrastructure"]
    OrderBean -->|"constructor injection: ProductCatalog"| CatalogBean
    OrderBean -->|"publish event"| EventBus
```

Here, **`ApplicationContext` is where Spring registers and manages beans**. Beans from different business packages can coexist inside this context. Spring Modulith does not by default turn each module into a separate process, classloader, dependency injection container, or database.

| Aspect | `ApplicationModules` model | Spring `ApplicationContext` |
|---|---|---|
| Primary subject | Application modules, packages, types, interfaces, dependencies | Bean definitions, bean instances, wiring, lifecycle, configuration |
| Question | "Are parts organized and depending on each other per design?" | "Can beans be created and wired with required collaborators?" |
| Information source | Source/bytecode and module metadata as analyzed by Spring Modulith | Configuration, component scanning, auto-configuration, `@Bean`, and runtime conditions |
| Typical check | `ApplicationModules.of(...).verify()` | Starting Spring context, `@ApplicationModuleTest`, `@SpringBootTest` |
| Typical failure | Referencing internal types, cyclic dependencies, `allowedDependencies` violations | Missing bean, ambiguous bean resolution, datasource or config errors |
| Limitations | Does not prove business logic, beans, or infrastructure work properly | A starting context does not mean inter-module dependencies are valid |

**Key point:** a type can belong to a module without being a Spring bean, and a Spring bean can reference a type from another module. Do not equate "number of modules" with "number of contexts," or "beans wired cleanly" with "valid architectural boundaries."

## 3. How Does Spring Modulith Discover Application Modules?

### 3.1. From the Application's Root Package

With default detection, direct subpackages beneath the Spring Boot application's root package are typically application modules. For example:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   ├── OrderService.java
│   ├── OrderPlaced.java
│   └── internal
│       └── OrderRules.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       └── InMemoryProductCatalog.java
└── payments
    ├── PaymentService.java
    └── internal
        └── PaymentRepository.java
```

The application class resides in `com.acme.shop`:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

In this example, `orders`, `catalog`, and `payments` are three candidate modules. Under default module conventions, types in a module's root package form its baseline public interface; subpackages such as `catalog.internal` belong to internal implementation unless intentionally exposed via named interfaces or corresponding configuration.

This differs from Java visibility: a `public` class inside `catalog.internal` can still be **internal to the application module**. The Java compiler may allow the import; Spring Modulith verification detects that the import breaches the boundary.

Spring Modulith also supports customizing module detection and configuration. When using custom conventions, rely on the project's actual module model rather than assuming every subpackage is an independent module.

### 3.2. Analyzing the Model Does Not Require Booting a Full ApplicationContext

An architectural verification JUnit test can be written as:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifyAllModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Here, `ApplicationModules.of(ShopApplication.class)` builds the module model by analyzing the application structure. `verify()` applies supported architectural rules, such as:

- No **cyclic dependencies** between application modules.
- Modules do not use types from **internal parts** of other modules.
- Dependencies respect `allowedDependencies`, when declared.

**This does not start a Spring Boot application context.** The architecture test does not need to call `SpringApplication.run(...)`, open an HTTP server, execute an order task, or connect to a database to inspect type/module relationships.

However, the analysis has a defined scope: do not assume `verify()` understands every dynamic dependency via reflection, string configurations, or SQL. Runtime requirements and data ownership still require additional testing or checks.

## 4. How Does ApplicationContext Create Beans from Modules?

### 4.1. Modules Group Responsibilities; the Context Manages Beans

At startup, Spring Boot builds a Spring context using `@SpringBootApplication`, component scanning, auto-configuration, bean factory methods, and configuration conditions.

A `@Service` bean in `orders` can declare a constructor parameter of type `ProductCatalog` from `catalog`. If Spring finds a matching `ProductCatalog` implementation bean, dependency injection wires the two beans together.

Two relationships must be kept distinct:

1. **Type/module relationship:** `orders.OrderService` references `catalog.ProductCatalog`; architecturally, `orders` depends on `catalog`.
2. **Runtime bean relationship:** an `OrderService` instance is supplied by Spring with a concrete `ProductCatalog` implementation bean in the running context.

One relationship can be valid while the other fails. For example, a type dependency may be allowed, yet with no implementation bean available the context fails to start. Or the context supplies all beans, yet the type dependency reaches into an internal package and violates architecture.

### 4.2. Not Every Type in a Module Is a Bean

These elements play different roles:

| Element | Belongs to an application module? | Default Spring bean? |
|---|---|---|
| `OrderService` annotated with `@Service` and scanned | Yes | Typically yes |
| `OrderPlaced` as a Java `record` | Yes | No, just a plain event payload |
| `OrderRules` as a plain Java class | Yes | No, unless explicitly registered |
| `ProductCatalog` as an interface | Yes | No direct instance; needs an implementing bean |
| Bean created via `@Bean` method | Can belong to module config/dependencies | Yes, if configuration loads and conditions match |
| `PaymentRepository` created by Spring Data | Belongs to respective code/module scope | Depends on repository config and auto-configuration |

There is no rule that "one module must contain one bean" or "every class in a module is instantiated by Spring." The module model and the IoC container solve different problems.

## 5. Complete Example: The orders Module Uses catalog's API

### 5.1. Exposing a Valid Business API

In `com/acme/shop/catalog/ProductCatalog.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductCatalog {
    boolean exists(UUID productId);
}
```

The example implementation resides inside the `catalog` module:

```java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.ProductCatalog;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class InMemoryProductCatalog implements ProductCatalog {

    @Override
    public boolean exists(UUID productId) {
        // Illustrative dataset: any non-null ID counts as an existing product.
        // A real application must query a valid data source.
        return productId != null;
    }
}
```

Callers outside the module only need to know the `ProductCatalog` interface. The implementation class name, database schema, or caching strategy are details `catalog` is free to change.

### 5.2. orders Declares Allowed Dependencies

To express that `orders` is allowed to depend on `catalog`, create `com/acme/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

`allowedDependencies` specifies **modules allowed to be referenced**; it does not grant permission to use internal types. `orders` may use `catalog.ProductCatalog`, yet may not import `catalog.internal.InMemoryProductCatalog`.

Example event in `orders`:

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, UUID productId) {}
```

Use case consuming `catalog`'s public API and publishing an event:

```java
package com.acme.shop.orders;

import com.acme.shop.catalog.ProductCatalog;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ProductCatalog products;
    private final ApplicationEventPublisher events;

    public OrderService(
            ProductCatalog products,
            ApplicationEventPublisher events) {
        this.products = products;
        this.events = events;
    }

    public UUID place(UUID productId) {
        if (!products.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(orderId, productId));
        return orderId;
    }
}
```

This snippet illustrates **bean dependencies and an event contract**; it does not persist the order to a database or guarantee the order committed. In a real application, clarify the semantics of `OrderPlaced`, publication timing, transactions, and error handling.

### 5.3. One Codebase, Two Graphs

**Module graph** inferred from types:

```mermaid
flowchart LR
    OrdersModule["orders module"] -->|"ProductCatalog type"| CatalogModule["catalog module"]
    OrdersModule -->|"Spring event API"| SpringAPI["Spring Framework API"]
```

**Bean graph** inside a suitable `ApplicationContext`:

```mermaid
flowchart LR
    OrderBean["OrderService bean"] -->|"injected via ProductCatalog"| CatalogBean["InMemoryProductCatalog bean"]
    OrderBean --> Publisher["ApplicationEventPublisher"]
```

Architectural verification examines whether the `orders -> catalog` edge is permitted and avoids internal parts. Context startup checks whether a bean implementing `ProductCatalog` exists to inject into `OrderService`.

## 6. Four Cases Showing the Two Models Reach Independent Conclusions

| Module architecture | ApplicationContext | Meaning | Action |
|---|---|---|---|
| Valid | Starts cleanly | Verified structural dependencies are valid; required beans wire under this config | Continue testing behavior and data |
| **Violated** | Starts cleanly | Beans still wire even though a module accesses internal types or forbidden relations | Fix dependency design and run `verify()` |
| Valid | **Fails to start** | API usage is allowed, yet a bean is missing or misconfigured | Fix bean/config, bootstrap mode, or infrastructure |
| **Violated** | **Fails to start** | Both boundary issues and wiring/infrastructure issues exist | Triage causes, fix both, and re-test |

### 6.1. Green Context, Red Architecture

Suppose `OrderService` injects `catalog.internal.InMemoryProductCatalog` directly. If the class is Java-accessible and Spring registers the bean, the application runs normally. Yet `orders` is now coupled to an internal implementation of `catalog`.

Spring does not reject bean injection merely because a type sits in an `internal` package under Modulith conventions. Thus, **a cleanly starting `ApplicationContext` is not proof that module boundaries are valid**.

### 6.2. Green Architecture, Red Context

`OrderService` depends on the public API `catalog.ProductCatalog`; `allowedDependencies = "catalog"` permits that dependency direction. However, if no `ProductCatalog` bean is present in the test context or a configuration condition is missing, Spring throws `UnsatisfiedDependencyException`.

This is a **wiring or bootstrap scope** error, not necessarily an architectural violation. Inspect the bean-creation logs and active test scope before deciding what to fix.

### 6.3. Both Green Still Does Not Prove Business Correctness

Even when dependencies are valid and the context boots cleanly, `OrderService` could still emit `OrderPlaced` with wrong payload data or fail to persist inside the right transaction. Architecture verification and context checks only establish evidence of **structure and bootability**; they do not replace behavioral tests.

## 7. @ApplicationModuleTest Connects the Module Model to Spring TestContext

Spring Modulith's `@ApplicationModuleTest` creates a Spring Boot test context **focused on a single application module**. It acts as a practical bridge between:

- application module boundaries derived from packages and dependencies;
- how Spring bootstraps the beans and auto-configuration needed for the test;
- behavioral assertions for the module.

Typically, tests are placed under the target module's package, such as `com.acme.shop.orders`. Spring Modulith uses test location and module configuration to pick the focal module.

### 7.1. Three Bootstrap Modes

| Bootstrap mode | Application modules included in test scope | When to use |
|---|---|---|
| `STANDALONE` (default) | The module under test | Internal logic and beans can run without other domain modules; mock external contracts if appropriate |
| `DIRECT_DEPENDENCIES` | The module under test plus modules it directly depends on | Testing collaboration with immediate related modules |
| `ALL_DEPENDENCIES` | The module under test plus transitively depended modules | Testing flows requiring multiple dependency layers |

These modes control **application module scope within the test context**, not process separation or per-module database isolation. Spring Boot configuration, infrastructure, and non-module dependencies may still need to be provided for the test.

### 7.2. Choosing DIRECT_DEPENDENCIES for the orders–catalog Example

In Section 5's example, `OrderService` requires a `ProductCatalog` bean from the `catalog` module. If the test wants to run with `catalog`'s real implementation, choose:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderModuleTests {

    @Autowired OrderService orders;

    @Test
    void publishesOrderPlacedForKnownProduct(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = orders.place(productId);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId)
                .matching(OrderPlaced::productId, productId))
            .hasSize(1);
    }
}
```

To run this example, the project needs Spring Boot, Spring Modulith, JUnit, and compatible test dependencies; `ShopApplication` must reside in the root package as shown. `InMemoryProductCatalog` returns `true` for any non-null ID, so the test needs no database. In a real system, replace this stub with real data sources and proper fixture design.

In this test:

1. The module model determines that `orders` depends directly on `catalog`.
2. `DIRECT_DEPENDENCIES` brings the `catalog` module into the test context alongside `orders`.
3. Spring instantiates `InMemoryProductCatalog` and injects it through the `ProductCatalog` interface.
4. The test invokes `OrderService` and uses `PublishedEvents` to assert the event was emitted.

Keep in mind: `PublishedEvents` verifies **events emitted** during the test; it does not prove an asynchronous consumer in another module processed the event successfully.

### 7.3. What Happens with STANDALONE?

Still with `OrderService` needing `ProductCatalog`, `STANDALONE` mode does not automatically include `catalog` in the test's module scope. Without a bean or test double supplied for that dependency, Spring cannot construct the context.

There are two valid options depending on your goal:

- **To test real collaboration with catalog:** use `DIRECT_DEPENDENCIES` and provide fixtures/infrastructure for `catalog`.
- **To isolate orders logic:** supply a test double for `ProductCatalog` using the mocking mechanism compatible with your Spring Boot/Spring Test version, then verify `orders` behavior.

Do not blindly switch every test to `ALL_DEPENDENCIES` just to get the context to start. Overly broad scopes can hide design problems and tie tests to beans outside the business requirement under test.

**Important:** a module test missing a bean from a valid module does not mean a dependency rule was violated. Conversely, a module test configured with mocks to boot cleanly does not prove all code dependencies are valid.

## 8. How Does @ApplicationModuleTest Differ from @SpringBootTest?

`@SpringBootTest` uses Spring Boot configuration to construct a broad application context depending on test classes and profiles. It is useful for testing multi-part integration, yet when targeting only an `orders` use case, booting the full context can pull unrelated beans, databases, brokers, or configuration into the test.

`@ApplicationModuleTest` explicitly states which module is under test and which dependency modules participate. As a result:

- Missing dependencies for a module are typically easier to pinpoint.
- Module behavior can be tested at an intentional level of integration.
- Tests are less likely to be disturbed by unrelated modules.
- Teams reinforce the idea of "modules testable as business units" inside a modular monolith.

However, do not confuse a module test with a **plain Java unit test**. It still uses Spring TestContext and instantiates selected beans. A unit test might call `new OrderService(fakeCatalog, fakePublisher)`; a module test lets Spring construct, inject beans, and manage related test infrastructure.

| Test type | Boots a Spring context? | What it verifies |
|---|---|---|
| Plain JUnit/Mockito unit test | Usually no | Logic of a class/function |
| `ApplicationModules.verify()` in JUnit | No Spring Boot application context needed | Module structure and dependency rules |
| `@ApplicationModuleTest` | Yes, scoped to selected modules | Beans and behavior in a module-focused context |
| `@SpringBootTest` | Yes, typically broader scope | Application integration per Spring Boot config |
| API/E2E test | Depends on test design | External runtime flow across HTTP, messaging, and infrastructure |

## 9. When Context Initialization Fails: Read Errors at the Right Layer

Suppose an `@ApplicationModuleTest` fails. Do not immediately assume module architecture is broken; classify the symptom:

| Symptom | Likely cause | What to check |
|---|---|---|
| `NoSuchBeanDefinitionException` or `UnsatisfiedDependencyException` | Missing bean in bootstrap scope | Owning module, bootstrap mode, mocks/test config, component scanning conditions |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type cannot be disambiguated | `@Qualifier`, `@Primary`, and bean registration config |
| Database/schema connection failure | Test infrastructure not ready or misconfigured | DataSource, migrations, Testcontainers, profiles, and fixtures |
| `ApplicationModules.verify()` reports violation | Invalid type/module relationship | Internal references, module cycles, `allowedDependencies` |
| Event test observes no result | Listener did not run, wrong transaction, or async timing | Publish timing, listener config, wait conditions, and data state |
| Full context passes while module test fails | Dependency outside module test scope or differing test setup | Is the dependency valid; should it be mocked or added as direct dependency? |

An effective diagnostic workflow:

1. Run the architecture test alone to verify module boundary health.
2. Read the **root cause in the stack trace** of the context failure to pinpoint the missing bean or configuration.
3. Identify which module owns the bean and which type contract is used.
4. Choose a bootstrap mode or test double matching the test's goal once the dependency is confirmed valid.
5. Re-run behavioral tests; if databases or listeners are involved, also inspect transactions and final state.

Keep two questions separate: **"is the module allowed to depend on it?"** and **"did the test context supply the bean?"**. The very same `OrderService` class can yield different answers to these two questions.

## 10. Events and ApplicationContext: Same Event Bus, Different Module Scopes

Inside a Spring Boot application context, beans can communicate via `ApplicationEventPublisher` and listeners. If `orders` publishes `OrderPlaced`, listeners in `payments` or `inventory` can receive the event when those listeners exist in the context and event mechanisms align.

```mermaid
sequenceDiagram
    participant Client
    participant OrderService as orders.OrderService
    participant Publisher as Spring ApplicationEventPublisher
    participant Listener as inventory listener
    participant DB as Database

    Client->>OrderService: place(productId)
    OrderService->>Publisher: publish OrderPlaced
    OrderService-->>Client: orderId
    Publisher-->>Listener: dispatch event
    Listener->>DB: update reservation
```

The diagram shows the typical flow without specifying whether dispatch is synchronous, asynchronous, before commit, or after commit. Those properties depend on listener type and transaction configuration.

### 10.1. Runtime Dispatch Does Not Equal Module Dependency Direction

If `inventory`'s listener declares a method accepting `OrderPlaced` from `orders`'s public API, the type dependency goes in the direction **`inventory -> orders`**. Yet at runtime, the event flows from producer `orders` to consumer `inventory`.

`orders` does not need to know which modules hold specific listeners. That is one reason events reduce direct coupling between modules. Even so, consumers still depend on the event's **schema and semantics**.

### 10.2. Small Test Contexts May Omit Consumers

If you run `@ApplicationModuleTest` on `orders` in `STANDALONE`, the context may contain only the producer and beans within the selected scope. Listeners in `inventory` might not be loaded. A `PublishedEvents` test checking event publication can still pass even with zero consumers running.

This **aligns with a publisher test's purpose**, though it is not evidence of a complete order–inventory flow. To test the consumer, run a consumer module test or an integration test containing producer, listener, and required infrastructure.

### 10.3. Transactions and Asynchronous Processing

With `@ApplicationModuleListener`, the application can process events post-commit in a separate transaction and asynchronously via Spring Modulith mechanisms. Testing that behavior requires:

- The producer actually runs inside a meaningful transaction.
- The consumer is included in test scope with required infrastructure.
- The test waits for an observable outcome; Spring Modulith Test's `Scenario` is designed for this purpose.
- Database state is inspected after processing if the business rule persists data.
- Failure, retry, and duplicate-event cases are verified per application policy.

A module test does not automatically guarantee "the consumer finished processing the event" or "exactly-once execution." Even with the framework's event publication registry, idempotency and error-handling policies remain contracts you must design and test.

## 11. Databases and ApplicationContext Do Not Split Automatically per Module

Spring Modulith is commonly applied to a **modular monolith**: multiple modules inside a single deployable application. Separating packages/modules **does not mean each module gets its own schema or database**.

One `ApplicationContext` can hold a single `DataSource` and transaction manager shared by multiple modules. Even when a test context bootstraps just one module, the connected database may still hold all tables or migrations of the application.

This creates three verification groups:

| Question | Appropriate check |
|---|---|
| Does `orders` import `catalog.internal.*`? | Architecture test via `ApplicationModules.verify()` |
| Does `OrderService` receive a `ProductCatalog` bean when booting the test? | `@ApplicationModuleTest` and wiring checks |
| When saving orders and emitting events, do transactions, constraints, locking, and rollbacks behave properly? | Database/event integration tests on suitable infrastructure |

With JPA and SQL, Testcontainers can provide a test database matching the production engine. Do not rely solely on mocked repositories to conclude transaction safety: mocks do not reflect real isolation, deadlocks, constraints, or commit ordering.

Also exercise caution when placing `@Transactional` on the test method itself: the test's transaction usually rolls back at the end, whereas a listener running in another transaction can observe a different outcome. Make transaction boundaries explicit when interpreting test results.

## 12. Quality Gate in CI: Checking Both Architecture and Runtime

Two verification types reinforce each other:

```mermaid
flowchart TD
    PR["Code change / Pull request"] --> ARCH["Architecture test<br/>ApplicationModules.verify()"]
    PR --> MODULE["Module test<br/>@ApplicationModuleTest"]
    MODULE --> EVENTS["Event + DB integration tests"]
    ARCH --> GATE{"All mandatory checks pass?"}
    EVENTS --> GATE
    GATE -->|"Yes"| PASS["Eligible for merge review"]
    GATE -->|"No"| FAIL["Fix violation or regression"]
```

To prevent invalid dependencies and regressions, maintain at least:

1. **Architecture tests** confirming the module graph and dependency policy.
2. **Unit/module tests** verifying use cases, bean wiring, and published events.
3. **Integration tests** for transactions, databases, consumers, and key cross-module flows.
4. **CI quality gate** running mandatory checks before merge and reporting failure causes.

If the project provides Maven or Gradle wrappers, you can run:

```bash
# With Maven Wrapper
./mvnw test

# With Gradle Wrapper
./gradlew test
```

These commands execute only tests configured in the corresponding task/phase. If the team separates integration tests into another phase, CI must execute that phase as well. Tests needing databases must be provisioned with database services or Testcontainers, migrations, and accurate configuration.

**One scenario to block:** changing `OrderService` to inject `catalog.internal.InMemoryProductCatalog`. The full `ApplicationContext` can construct the bean and behavioral tests remain green, yet the architecture test must fail due to the internal type reference. If CI checks only context startup and current behavior, the design violation can slip into the main branch.

## 13. Common Misconceptions

**"Three application modules mean three ApplicationContexts."** No. Most Spring Modulith applications run all modules inside one Spring Boot context. Module tests select a scoped subset of beans solely for testing.

**"Spring can construct the bean, so the module dependency is valid."** No. Java and Spring DI may allow an internal type to be injected from another module. `ApplicationModules.verify()` enforces architectural rules separately.

**"`ApplicationModules.of(...)` initializes every bean in the application."** Not true. It builds the module model from code structure/metadata rather than running a production application context.

**"`@ApplicationModuleTest` must always run as STANDALONE."** No. Use `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` when the test goal genuinely requires dependent modules, or supply test doubles for isolation.

**"If STANDALONE fails to load a bean, the architecture must be broken."** No. A module may validly depend on another module's API while the test scope excludes that module. Check dependency policies and bootstrap mode.

**"A producer test using `PublishedEvents` already tests the consumer."** No. When consumers are absent from the context, they do not run; even when present, semantics, transactions, and final outcomes must be verified.

**"We only need `@SpringBootTest`, not boundary tests."** No. Full-context tests catch many wiring and integration issues, yet do not replace architecture verification.

## 14. Hands-on Exercises

**Context:** build a Spring Boot application with `orders`, `catalog`, and `payments` as in Section 3. Apply Spring Modulith matching your project's compatible version. The exercises below test three separate questions: whether the module model is valid, whether the context has required beans, and whether behavior is correct.

### Part A — Explore Both Models

1. Create the packages and classes `ShopApplication`, `ProductCatalog`, `InMemoryProductCatalog`, `OrderService`, and `OrderPlaced` from the example.
2. Write `ModuleArchitectureTests` calling `ApplicationModules.of(ShopApplication.class).verify()`.
3. Start the application or write `@SpringBootTest` to observe `ApplicationContext` instantiating `OrderService` and the `ProductCatalog` implementation bean.
4. Draw **two separate diagrams**: the module dependency graph `orders -> catalog` and the injection graph `OrderService -> ProductCatalog bean`.

### Part B — Create an Architecture-Only Failure

1. Give `InMemoryProductCatalog` package-external visibility in Java; modify `OrderService` to reference the type in `catalog.internal` directly.
2. Ensure the context can still wire that bean under suitable configuration.
3. Run `ApplicationModules.verify()` and explain why the internal-package violation is still flagged.
4. Revert to injecting public `ProductCatalog` and confirm the architecture test passes.

### Part C — Create a Context-Only Failure

1. Keep `OrderService` depending on the public `ProductCatalog` interface.
2. Try running `@ApplicationModuleTest` in `STANDALONE` without supplying a `ProductCatalog` bean or test double.
3. Observe the missing-bean failure, then switch to `DIRECT_DEPENDENCIES` so `catalog` enters the context. If custom configuration is used, verify bean registration conditions.
4. Explain why this context failure does not by itself prove an invalid module dependency.

### Part D — Verify Behavioral Contracts and CI

1. Write an `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` checking `OrderPlaced` via `PublishedEvents`.
2. Add a consumer in another module and a dedicated test verifying post-event state; if asynchronous, use `Scenario` or appropriate condition waiting.
3. If a database is present, verify persistence and commit/rollback under realistic setup.
4. Put mandatory architecture tests, module tests, and integration tests into CI. Introduce an intentional internal-package violation to confirm the gate turns red.

**Completion criteria:** you can explain why application modules do not map 1-to-1 to separate contexts, distinguish module-graph failures from wiring errors, pick the right bootstrap mode for a test goal, and show evidence that CI catches both boundary violations and behavioral regressions.

## 15. Review Questions and Answers

**1. Does Spring Modulith create one `ApplicationContext` per application module in production?**

No. In a typical modular monolith, modules run together inside one Spring Boot application sharing a context. Bootstrapping contexts per module is primarily for scoped testing.

**2. Does `ApplicationModules.of(ShopApplication.class).verify()` need to run the `OrderService` bean?**

No. Structural verification operates on the application module model; it does not need to invoke use cases or run a production context to detect invalid dependencies.

**3. Why is a green `@SpringBootTest` insufficient to prove valid module architecture?**

Because Spring DI can wire beans even when a class uses internal types of another module or breaks design rules. Explicit architectural verification is needed.

**4. When should you pick `DIRECT_DEPENDENCIES` over `STANDALONE`?**

When the test intends to bring into context the application modules that the module under test directly depends on, such as `orders` needing `catalog`'s `ProductCatalog` implementation bean.

**5. Can a unit test mocking `ProductCatalog` replace a module test?**

Not completely. Unit tests verify class logic with mocked collaborators; module tests also verify bean wiring, Spring configuration, and behavior within the selected context.

**6. Does a passing `PublishedEvents` test prove `inventory` updated stock successfully?**

No. Publisher tests only confirm the event was emitted in the observed scope. Consumers, transactions, and data state must be verified separately.

**7. If `ApplicationModules.verify()` passes while the test context lacks a bean, should you change dependency rules?**

Not without cause. First check which bean is missing, which module owns it, the bootstrap mode, and Spring configuration. Change dependency policies only when module design genuinely requires adjustment.

## Conclusion

**Spring Modulith's module model and `ApplicationContext` are two complementary representations of the same application.** `ApplicationModules` describes structure, APIs, and inter-module dependencies; `ApplicationContext` creates and wires beans in a specific runtime instance. `@ApplicationModuleTest` connects both worlds by using module boundaries to scope the test's Spring context, yet a cleanly starting context never replaces architectural verification.

Use `ApplicationModules.verify()` to protect the module graph, `@ApplicationModuleTest` to verify behavior and wiring within the right scope, and event, database, and integration tests to prove runtime outcomes. Placing all checks in your **CI quality gate** helps catch invalid dependencies, bean wiring errors, and business regressions early.
