# Can a Module Test Access Another Module?

In a modular monolith Spring Boot application, the question "can this module access another module?" has **two distinct meanings that must be separated**:

1. **Architectural rule:** Is code belonging to module A allowed to reference APIs, types, or packages of module B?
2. **Test scope:** When using `@ApplicationModuleTest` for A, does Spring load beans from B into the test context, and how can the test verify the A–B collaboration?

The answer is not simply "yes" or "no." Spring Modulith **allows application modules to collaborate intentionally**, but requires them to respect **published interfaces, dependency direction, and dependency policies**. Another module can be included in the test context for integration testing; doing so does not make forbidden dependencies valid.

This lesson belongs to the **Module boundaries** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The focus is on verifying architectural boundaries with `ApplicationModules.verify()`, practicing `@ApplicationModuleTest`, observing events and scoped integration tests, and then placing those verifications into a **CI quality gate** to block invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you can:

1. Explain when module A may use a **public API** or **named interface** of module B.
2. Distinguish Java `public` from the **public API of an application module**.
3. Read and write `@ApplicationModule(allowedDependencies = ...)` to constrain dependencies between modules.
4. Detect references to internal packages, dependencies outside the allowlist, and **dependency cycles** using `ApplicationModules.of(...).verify()`.
5. Distinguish **dependency permissions in production code** from the **Spring TestContext scope** of `@ApplicationModuleTest`.
6. Choose `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES` based on the test goal; never use a bootstrap mode to mask architectural violations.
7. Test producer–consumer contracts through events without assuming that successful publishing means successful handling and commit.
8. Design a CI regression exercise proving that an invalid dependency turns the gate red.

## 2. Short Answer: Yes, If It Follows the Contract

In Spring Modulith, **module A can depend on module B** if:

- B exposes the type or interface that A genuinely needs, such as a type in B's API package or a published `@NamedInterface`.
- The dependency direction A → B does not violate policies such as `allowedDependencies` declared by A.
- The new relationship does not form a module cycle prohibited by the verification rules.
- The collaboration aligns with business responsibilities and data consistency requirements.

Conversely, A **should not** reference repositories, implementations, or types inside B's internal part just because the Java compiler allows it.

| Action from module A | Valid in principle? | Condition |
|---|---|---|
| Calling B's public API | **Possible** | API is published, dependency direction is allowed, no cycle created |
| Using named interface `B::events` | **Possible** | B exposes `events` and A is allowed to depend on that interface |
| Importing `B.internal.SomeRepository` | **No** under default boundaries | Internal types are not public API, even if Java `public` |
| Calling B's public API while A's `allowedDependencies` excludes B | **No** | Java visibility cannot override the dependency policy |
| Creating an A → B → A cycle using public APIs | **No** if module rules forbid cycles | Must redesign the collaboration direction |
| Testing A with B's real beans via `DIRECT_DEPENDENCIES` | **Possible** | B is a valid dependency of A and has configuration/beans for the test |
| Testing A via `STANDALONE` while expecting B to be present automatically | **Not by default** | Requires a test double or an appropriate bootstrap mode |

**Remember:** the two questions "is A allowed to depend on B?" and "are B's beans present in the test context?" are independent. A `yes` at runtime does not prove a `yes` at the architectural level.

## 3. Running Example: catalog, orders, and shipping

Suppose a retail application has three application modules:

- `catalog` owns product data and lookup capability.
- `orders` accepts order placement requests, checks product information through the `catalog` API, and publishes an event.
- `shipping` observes events from `orders` to record shipment preparation requests.

Expected package structure:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java
│   └── internal
│       └── DemoProductLookup.java
├── orders
│   ├── package-info.java
│   ├── PlaceOrder.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── OrderRepository.java
└── shipping
    ├── package-info.java
    ├── ShippingStatus.java
    └── internal
        ├── ShipmentProjection.java
        └── OnOrderSubmitted.java
```

With default module detection and `ShopApplication` at `com.acme.shop`, the three direct subpackages `catalog`, `orders`, and `shipping` are typically detected as application modules.

### 3.1. Valid Dependency Graph

```mermaid
flowchart LR
    Shipping["shipping"] -->|"references event type"| OrdersEvent["orders::events"]
    Orders["orders"] -->|"calls ProductLookup"| Catalog["catalog"]
```

Read the arrows by **the direction in which source code uses types**:

- `orders` depends on `catalog` because it uses `catalog.ProductLookup`.
- `shipping` depends on `orders::events` because the listener receives `OrderSubmitted`.
- `orders` does **not** need to import any type from `shipping` to publish the event.

These relationships form an acyclic chain: `shipping → orders → catalog`.

### 3.2. Runtime Event Flow Differs from the Type Graph

```mermaid
sequenceDiagram
    participant Client
    participant Orders as orders.PlaceOrder
    participant Catalog as catalog.ProductLookup
    participant Events as ApplicationEventPublisher
    participant Shipping as shipping listener

    Client->>Orders: place(productId, quantity)
    Orders->>Catalog: exists(productId)
    Catalog-->>Orders: true
    Orders->>Events: publish OrderSubmitted
    Events-->>Shipping: dispatch OrderSubmitted
    Orders-->>Client: orderId
```

Runtime information flows from producer `orders` to consumer `shipping`, whereas the **Java event type** dependency goes from `shipping` to `orders::events`. Confusing these two directions often leads to wrong dependency diagrams.

The code example that follows uses only in-memory demo data: it **does not persist orders** and **does not reserve real products**. Therefore `OrderSubmitted` must be understood as "the request was accepted in the example," not as proof that an order or shipment was committed to a database.

## 4. Three Boundary Layers to Check

When deciding whether a module may use a type from another module, check all three layers.

### 4.1. Layer One — Java Access Control

Java checks whether a class, method, or field is `public`, package-private, `protected`, or `private`. If a type is `public` and available on the classpath/module path, the Java compiler allows other code to import it.

For example, `com.acme.shop.catalog.internal.LegacyStockRepository` may be a `public` interface. That **does not mean** `orders` business code is architecturally allowed to use that interface.

### 4.2. Layer Two — Application Module Public API

In the default Spring Modulith model:

- Types in the module's root package, such as `catalog.ProductLookup`, belong to the base public interface.
- Subpackages such as `catalog.internal` are internal unless explicitly exposed.
- `@NamedInterface` can expose part of a subpackage under an explicit name.

This is a **module-level** convention, not new Java syntax. A `public class` in `catalog.internal` can still be flagged by `ApplicationModules.verify()` as an improperly accessed internal API.

### 4.3. Layer Three — Source Module Dependency Policy

Even when `catalog.ProductLookup` is public API, `orders` must still obey its `allowedDependencies` list if declared.

If `orders` is only allowed to depend on `catalog`, a call to `shipping`'s public API may compile yet still violate the policy.

| Check Layer | Question | Invalid Example |
|---|---|---|
| Java | Is the type accessible by Java language rules? | Importing a package-private class from another package |
| Public module API | Is the type part of the published API surface? | Importing `catalog.internal.StockRepository` even though it is `public` |
| Dependency policy/graph | Is the source module allowed to depend on the target module in that direction? | `orders` depending on `shipping` when only `catalog` is allowed, or forming a cycle |

**Conclusion:** The Java compiler does not enforce Spring Modulith's two module boundary layers on its own; architecture verification is required.

## 5. Declaring Public Contracts and Dependency Direction

### 5.1. Catalog Provides a Narrow API

File `catalog/ProductLookup.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

File `catalog/internal/DemoProductLookup.java`:

```java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.ProductLookup;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class DemoProductLookup implements ProductLookup {

    @Override
    public boolean exists(UUID productId) {
        // Stub only to demonstrate module tests,
        // not a real catalog query.
        return productId != null;
    }
}
```

The implementation class stays in `catalog.internal`. `orders` depends only on `ProductLookup`; it does not know whether catalog fetches data from JDBC, JPA, cache, or HTTP.

### 5.2. Orders Allows Dependency on catalog

File `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

Meaning: among application modules, `orders` is allowed to depend on `catalog` according to its contract. This policy does **not** grant `orders` access to internal types in `catalog.internal`.

### 5.3. Orders Publishes an Event Contract via Named Interface

File `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
        UUID orderId,
        UUID productId,
        int quantity) {}
```

`@NamedInterface("events")` marks `orders.events` as a named part of `orders`'s public interface. This lets consumers rely on the event contract without exposing `orders.internal`.

### 5.4. Shipping Uses Only orders's events

File `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

This constraint has two effects:

1. `shipping` can use the published event contract `orders::events`.
2. `shipping` cannot rely on other parts of `orders` or on another module outside the policy.

The `orders::events` syntax consists of the **module name** and the **named interface name**. It is a verified design rule, not an instruction for Spring to auto-create event listeners or auto-load `orders` beans into a test context.

## 6. Producer Example: Accessing Another Module via Valid API

File `orders/PlaceOrder.java`:

```java
package com.acme.shop.orders;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class PlaceOrder {

    private final ProductLookup products;
    private final ApplicationEventPublisher events;

    public PlaceOrder(
            ProductLookup products,
            ApplicationEventPublisher events) {
        this.products = products;
        this.events = events;
    }

    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }
        if (!products.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(
            new OrderSubmitted(orderId, productId, quantity)
        );
        return orderId;
    }
}
```

There are two kinds of dependencies here:

- `orders` uses `catalog.ProductLookup`: a **synchronous cross-module dependency via public API**, permitted by `allowedDependencies = "catalog"`.
- `orders` uses Spring Framework's `ApplicationEventPublisher` to publish `OrderSubmitted` belonging to `orders` itself: **creates no dependency on `shipping`**.

This example illustrates communication and boundaries, not a production ordering flow. `exists` does not reserve inventory, prevent race conditions, or persist orders. Tests must not infer that data has been committed simply because an event was published.

## 7. Consumer Example: Referencing Only the Named Interface

Read API of `shipping`, file `shipping/ShippingStatus.java`:

```java
package com.acme.shop.shipping;

import java.util.UUID;

public interface ShippingStatus {
    boolean received(UUID orderId);
}
```

In-memory implementation, file `shipping/internal/ShipmentProjection.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.shipping.ShippingStatus;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ShipmentProjection implements ShippingStatus {

    private final Set<UUID> orders =
        ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        orders.add(orderId);
    }

    @Override
    public boolean received(UUID orderId) {
        return orders.contains(orderId);
    }
}
```

Listener, file `shipping/internal/OnOrderSubmitted.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    private final ShipmentProjection projection;

    OnOrderSubmitted(ShipmentProjection projection) {
        this.projection = projection;
    }

    @EventListener
    void on(OrderSubmitted event) {
        projection.record(event.orderId());
    }
}
```

`shipping` imports only `orders.events.OrderSubmitted`, not `orders.PlaceOrder` or `orders.internal.OrderRepository`. The producer does not need to know whether a specific listener exists. `@EventListener` in the example uses default synchronous dispatch, though an application can change the Spring event multicaster configuration; with async or after-commit listeners, the testing approach must change.

`ConcurrentHashMap.newKeySet()` here only records order IDs in **the current JVM's memory**; it does not prove real shipment creation, durable storage, or reprocessing after restart.

## 8. Invalid Access Cases: Green Compiler, Red Architecture

### 8.1. Reaching into Another Module's Internal Package

Suppose module `orders` directly uses a `public` interface:

```java
// Assume the following interface is public in Java.
package com.acme.shop.catalog.internal;

public interface LegacyStockRepository {
    boolean existsInStorage(java.util.UUID productId);
}
```

Then production code in `orders` declares:

```java
package com.acme.shop.orders;

import com.acme.shop.catalog.internal.LegacyStockRepository;

// Fragment illustrating an invalid dependency: do not add to the valid code above.
class BadOrderLookup {

    private final LegacyStockRepository repository;

    BadOrderLookup(LegacyStockRepository repository) {
        this.repository = repository;
    }
}
```

The code can **compile** because `LegacyStockRepository` is `public`. However, a type in `catalog.internal` is not part of `catalog`'s default public API; this is an unwanted dependency.

A unit test for `BadOrderLookup` can mock the repository and still pass. Architecture verification is what answers the question "is that dependency allowed to exist?".

### 8.2. Using Public API While Violating allowedDependencies

Suppose `shipping` adds:

```java
// Fragment causing a shipping policy violation.
import com.acme.shop.catalog.ProductLookup;
```

If `shipping` code actually uses `ProductLookup` in a field, constructor, or method, this creates a `shipping → catalog` dependency. `ProductLookup` is a public API, yet `shipping` only allows `orders::events`, so that dependency still violates policy.

**Note:** an unused `import` line may be stripped by the compiler from the bytecode relationships analyzed. When testing a failure case, create an **actual compiled type reference**, not just an unused import line.

### 8.3. Cyclic Dependency Even When Both Sides Use Public API

If `orders` calls `shipping.ShippingStatus`, while `shipping` already depends on `orders::events`, we get:

```mermaid
flowchart LR
    Orders["orders"] --> Shipping["shipping"]
    Shipping -->|"orders::events"| Orders
```

No internal type import is needed for this cycle to appear. Structural verification must inspect the **entire module graph**.

Remediation options should be driven by business design: placing orchestration in the right owner, inverting responsibility direction, designing a dedicated contract, or communicating via events when asynchronous processing is acceptable. Simply adding an interface does not automatically break a cycle.

## 9. Verifying Access Rules with ApplicationModules.verify()

Spring Modulith provides `ApplicationModules` in `org.springframework.modulith.core`. A minimal architecture test placed in the root package:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void enforcesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` analyzes the application structure and builds the application module model; `verify()` applies the supported architectural rules, which typically include:

- No **module dependency cycles**.
- No references to types belonging to another module's **internal API**.
- No dependencies exceeding the declared **`allowedDependencies`**.

In the valid example, the edges `orders → catalog` and `shipping → orders::events` pass verification. If any of the invalid dependencies from Section 8 are introduced, the test fails.

### 9.1. Runs in JUnit, Not a Business Unit Test

An architecture test also uses JUnit `@Test`, yet it verifies the **structural model** rather than executing `PlaceOrder.place(...)` to assert output. It does not need to call `SpringApplication.run(...)` or boot the full Spring Boot `ApplicationContext` just to find invalid dependencies.

A behavioral test using Mockito can remain green because mocks return valid values. Conversely, `verify()` can pass while an event payload is wrong. The two kinds of evidence **do not replace each other**.

### 9.2. Reading Errors Properly and Fixing Root Causes

| Violation Type | Symptom to Look For | Preferred Fix |
|---|---|---|
| Internal access | Target type is in `B.internal` or an unexposed subpackage | Use an actually valid API/named interface; keep repositories internal |
| Outside allowlist | Dependency A → B violates `allowedDependencies` | Review use-case ownership and dependency direction |
| Module cycle | Path A → B → … → A exists | Redesign responsibilities and communication; do not just change `public` modifiers |
| Module not detected properly | Expected package does not appear in the model | Check root package location and module detection configuration |

**Do not fix violations by** turning every internal type into public API or opening `allowedDependencies` to every module. That may turn the test green while destroying architectural protection.

### 9.3. Limits of Structural Verification

`verify()` does not prove on its own that:

- Business data is computed or stored correctly.
- An implementation bean exists in the context under the active profile.
- Events were handled and committed by consumers.
- Every dependency via reflection, SQL, string configuration, or external HTTP is detected.
- Test code outside the modeled scope necessarily follows the same rules.

Therefore runtime tests are also needed, and when dynamic links or database ownership are involved, additional rules beyond type-dependency verification may be required.

## 10. What Does "Accessing Another Module" Mean in a Module Test?

An `@ApplicationModuleTest` **does not decide architectural permissions by itself**. It uses the module model to determine the **Spring TestContext scope to bootstrap**. The question here is: "Which modules' beans are instantiated so the test can run?".

Three common modes:

| Bootstrap Mode | Application Module Scope | Suitable Use |
|---|---|---|
| `STANDALONE` (default) | Module under test | Testing internal logic/beans; replace external dependencies with test doubles when needed |
| `DIRECT_DEPENDENCIES` | Module under test and its direct dependency modules | Running use cases together with real beans from valid dependency modules |
| `ALL_DEPENDENCIES` | Module under test and transitive dependencies | Verifying module flows requiring multiple dependency layers |

This is the **bean scope of the test**, not a directive that removes dependencies in source code or changes `allowedDependencies` rules.

### 10.1. STANDALONE Does Not Automatically Load Business Beans from Other Modules

`orders`'s `PlaceOrder` has a `catalog.ProductLookup` constructor parameter. When testing `orders` in `STANDALONE` mode, the `catalog` module is normally outside the business bootstrap scope.

If the Spring context cannot find a `ProductLookup` bean, the test may fail with a missing dependency. There are two options depending on your goal:

- **Isolated `orders` test:** provide a test double/mock for `ProductLookup` using a Spring Test mechanism compatible with your version.
- **Collaboration test between `orders` and `catalog`:** use `DIRECT_DEPENDENCIES` and real `catalog` beans.

A missing bean in `STANDALONE` mode **does not mean** the `orders → catalog` direction violates architecture. It may simply be the result of the selected test scope.

### 10.2. DIRECT_DEPENDENCIES Verifies Collaboration

Using module `orders` and its direct dependency `catalog`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithCatalogTests {

    @Autowired PlaceOrder orders;

    @Test
    void usesCatalogAndPublishesOrder(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = orders.place(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
    }
}
```

This test assumes the project has compatible Spring Modulith test dependencies, `ShopApplication` in the root package, and `catalog.internal.DemoProductLookup` registered as a Spring bean. Because the demo returns `true` for non-null IDs, the test can verify the use case and event without a database.

What this test can prove:

- Spring successfully created the required beans within the bootstrap scope.
- `PlaceOrder` can invoke `catalog`'s public collaborator `ProductLookup`.
- `OrderSubmitted` was published with the asserted payload.

What it **does not prove**:

- `shipping` handled the event.
- The order was actually persisted and committed.
- Any other dependencies in the codebase are valid — that requires a separate `verify()` check.

### 10.3. ALL_DEPENDENCIES Is Not the Default Fix for Every Error

`ALL_DEPENDENCIES` can be useful when the module under test needs transitive dependency modules. However, it also widens the test scope and tends to pull in more configuration and infrastructure.

Do not widen from `STANDALONE` to `ALL_DEPENDENCIES` merely to silence a missing-bean error without identifying which dependencies are truly needed. Test scope should describe the **contract you want to verify**, not serve to legitimize a flawed design.

## 11. Should Test Code Import Classes from Other Modules?

Three situations in tests need to be distinguished:

1. **A test calls another module's public API as a valid collaborator:** acceptable when aligned with the integration goal and production dependency policy.
2. **A test directly uses another module's internal types to assert state:** couples tests to implementation details and makes them brittle; prefer observing via valid APIs/queries or intentional data state.
3. **A test imports a type outside production dependency scope just to build sample data:** this import **does not prove** that the production module is allowed to depend on that type.

`ApplicationModules.verify()` focuses on the modules and types in the application model it analyzes. Do not assume that **every import in `src/test`** is automatically governed by the same rules as production code. If a team wants strict dependency control on test sources, it must check the enforcement scope and add appropriate architectural rules/tests.

Still, that does not mean you should "bypass" boundaries through tests: if a module can only be tested by opening another module's internal repository, that is a signal to revisit **state-observation APIs, fixtures, and contract design**.

## 12. Consumer Modules Can Be Tested Without Running the Producer

`shipping` receives `OrderSubmitted` from the `orders` module. Yet when testing consumer logic, we do not necessarily need to execute the `PlaceOrder` use case.

In `shipping`'s module test, the test can **directly publish an event contract** and observe shipping state:

```java
package com.acme.shop.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class ShippingModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired ShippingStatus shipping;

    @Test
    void receivesOrderSubmitted() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(new OrderSubmitted(
            orderId, UUID.randomUUID(), 2
        ));

        assertThat(shipping.received(orderId)).isTrue();
    }
}
```

In this synchronous `@EventListener` and in-memory state example, assertions can read the result immediately after publishing.

This proves that **`shipping`'s listener handles the incoming event within the selected context**. It does not prove the producer always emits the event properly; that is tested separately in `OrdersWithCatalogTests`.

### 12.1. Published Does Not Mean Handled

Keep these stages distinct:

```mermaid
flowchart LR
    A["orders publishes event"] --> B["shipping receives & handles"]
    B --> C["state is committed"]
```

- `PublishedEvents` in the producer test verifies that **the event was published**.
- Consumer tests verify **event reception and handling logic**.
- Database/transaction integration tests verify **durable state after commit**.

If a listener runs asynchronously or after commit, you cannot assume the consumer has finished when `publishEvent(...)` returns.

### 12.2. After-Commit Listeners Require Different Tests

With `@ApplicationModuleListener`, Spring Modulith supports transactional event listener patterns that typically run after commit and asynchronously depending on configuration. The producer needs an active transaction; the test should wait on an **observable condition** rather than calling `Thread.sleep(...)`.

Spring Modulith Test's `Scenario` can help describe the stimulus step and wait for resulting events or state. Even so, a listener running or a publication being recorded **does not automatically guarantee** "exactly once" business side effects; retries and idempotency must be tested separately when required.

## 13. When Multi-Module Integration Is Needed, Test Outcomes at the Right Boundary

Suppose the real application saves orders to PostgreSQL, records event publications after commit, and creates shipment requests in the database.

Type/module access verification still requires `verify()`, while proving the runtime flow also requires:

| Contract / Risk | Appropriate Verification | What Is Observed |
|---|---|---|
| `orders` only uses `catalog` API | `ApplicationModules.verify()` | Valid dependency graph |
| `PlaceOrder` validates products properly | Unit or `@ApplicationModuleTest` | Valid/invalid inputs, collaborators, and return values |
| `OrderSubmitted` has the right payload | `PublishedEvents` | Event with expected ID, product, quantity, and count |
| `shipping` handles the event | Consumer module test | Corresponding shipment status |
| Consumer may receive duplicates | Consumer/DB integration test | Single durable side effect per idempotency key |
| Producer commits then listener processes | Transaction/event integration test | Post-commit observable result, error/retry handling |
| Endpoint returns expected result | `@SpringBootTest` + HTTP/MockMvc test | Response and cross-module state |

If you need to verify database constraints, isolation, or locking, Testcontainers is an option using the matching database engine. Mock repositories or in-memory collections do not fully reflect transactions, deadlocks, and concurrency.

**Spring Test note:** `@Transactional` on a test method can cause the test transaction to roll back at the end, whereas after-commit or separate-transaction listeners observe different boundaries. Therefore, design realistic transaction tests before claiming that events and data were committed.

## 14. Placing Boundary Verification in the CI Quality Gate

An `allowedDependencies` rule is only trustworthy if every change capable of introducing a new dependency is checked.

```mermaid
flowchart TD
    PR["Pull request / commit"] --> ARCH["Architecture test<br/>ApplicationModules.verify()"]
    PR --> UNIT["Unit & module tests"]
    UNIT --> EVENT["Event, DB & integration tests"]
    ARCH --> GATE{"Required checks pass?"}
    EVENT --> GATE
    GATE -->|Yes| MERGE["Eligible for merge review"]
    GATE -->|No| FIX["Block merge and fix root cause"]
```

A pipeline needs at least:

1. **Module model and dependency verification** via `ApplicationModules.verify()`.
2. **Module behavioral tests** with `@ApplicationModuleTest`, covering invalid inputs and event payloads.
3. **Consumer and infrastructure tests** if the application relies on critical events, transactions, or databases.
4. **Test reports tied to the commit**, showing executed, failed, and skipped counts.
5. **Required checks** before merge so a red pipeline truly prevents invalid dependencies from entering the main branch.

Example commands using the project's build wrapper:

```bash
# Maven: tests configured in the test phase
./mvnw test

# Gradle: configured test task
./gradlew test
```

If integration tests run in a separate phase or task, CI must invoke that step as well. Do not treat a green pipeline as full evidence when `ModuleBoundaryTests` or key tests were skipped.

### 14.1. Verifying the Gate with an Intentional Failing Change

On a test branch:

1. Add a reference from `shipping` to `orders.internal.OrderRepository` (ensure the type exists, is Java-accessible, and is referenced in compiled code).
2. Run `ModuleBoundaryTests` and verify it reports a violation.
3. Remove the invalid reference, replacing it with a valid contract if genuinely needed.
4. Re-run the architecture test and related module/integration tests.
5. Confirm required CI checks pass on the latest revision.

This proves the gate **detects the targeted class of errors**, rather than merely containing a JUnit class named "ArchitectureTests."

## 15. Decision Workflow When a Module Wants to Call Another Module

Suppose a developer wants `AService` in module A to call `BRepository` in module B. You can follow this workflow:

**Step 1 — Identify the business goal.** Does A need to query information, trigger a use case, or simply notify B that something happened?

**Step 2 — Identify the owner.** If the data belongs to B, A should not dictate query/write rules against B's internal repository.

**Step 3 — Choose the contract.** For synchronous queries, use a narrow API on B when business requirements fit. For business notifications where asynchronous processing is acceptable, consider events.

**Step 4 — Check the module graph.** Is direction A → B already allowed? Does B depend on A? Would this create a cycle or violate `allowedDependencies`?

**Step 5 — Expose the right scope.** If an API from a subpackage is needed, consider an intentional `@NamedInterface`. Do not expose entire repositories, entities, or implementations just to satisfy one import.

**Step 6 — Add evidence.** Run `verify()` for architecture; write module tests for the new contract; add integration tests for transactions/events if needed.

**Step 7 — Prevent regressions.** Ensure tests run in CI and fail if dependencies are changed against the rules.

```mermaid
flowchart TD
    NEED["Module A wants to use B's functionality"] --> OWNER{"Who owns the business logic/data?"}
    OWNER -->|"B"| API{"Suitable public contract exists?"}
    OWNER -->|"A or elsewhere"| REDESIGN["Revisit responsibilities"]
    API -->|"Yes"| CHECK["Check allowedDependencies & cycles"]
    API -->|"Not yet"| DESIGN["Design API/named interface or event"]
    DESIGN --> CHECK
    CHECK -->|"Valid"| VERIFY["verify() + module/integration tests"]
    CHECK -->|"Invalid"| REDESIGN
    VERIFY --> CI["CI quality gate"]
```

## 16. Pitfalls to Avoid

**"Other modules can never be called."** False. Spring Modulith supports cross-module dependencies when going through valid APIs and following policy.

**"The type is `public`, so any module can use it."** False. Java `public` differs from public API in the Spring Modulith model; `allowedDependencies` can also restrict the source module.

**"Declaring `allowedDependencies = "catalog"` allows using every class in catalog."** False. Dependency direction policy and API exposure are two separate layers of rules.

**"Having `@NamedInterface("events")` means consumers automatically receive events."** False. A named interface publishes a type contract; it does not register listeners or guarantee dispatch.

**"`@ApplicationModuleTest(mode = ALL_DEPENDENCIES)` means all dependencies are allowed."** False. Bootstrap mode only controls test context scope; it does not relax architectural rules.

**"A missing bean in `STANDALONE` proves the module code has an invalid access."** Not necessarily. A collaborator may simply be missing because the test intentionally excluded valid dependency modules.

**"A module test can import another class, so production code can too."** Invalid inference. Test code has a different purpose and analysis scope; production dependencies must be verified independently.

**"Green `PublishedEvents` means shipping saved successfully."** False. It proves the event was published in the test; consumer handling and database persistence require separate tests.

**"If the Spring context starts cleanly, `verify()` is guaranteed to pass."** False. Spring DI does not enforce all Spring Modulith boundaries by default when wiring beans.

## 17. Hands-On Exercise

**Context:** build a Spring Boot application with `catalog`, `orders`, and `shipping` as in Section 3. Choose compatible Spring Modulith core/test, Spring Boot, and JUnit dependencies for your project; the Java snippets in this lesson illustrate source structure and do not persist durable data.

### Part A — Build a Valid Module Graph

1. Create `ProductLookup` in `catalog`'s root API and a `@Component` implementation in `catalog.internal`.
2. Create `orders.PlaceOrder` using `ProductLookup` and publishing `OrderSubmitted` via `orders::events`.
3. Declare that `orders` depends only on `catalog`; `shipping` depends only on `orders::events`.
4. Draw the dependency graph in the direction **module holding the type reference → module owning the type**.
5. Explain why `orders` publishing an event does not mean `orders` depends on `shipping`.

### Part B — Demonstrate Rejected Cases

1. Add a `public` interface in `catalog.internal`; create a field or constructor parameter using that type in `orders`.
2. Run `ApplicationModules.of(ShopApplication.class).verify()` and record the violation type.
3. Remove the internal dependency; try having `shipping` reference the public API `catalog.ProductLookup`, violating its `allowedDependencies`.
4. Fix the error by adjusting responsibilities/contracts rather than just adding the module to the allowlist.
5. Explain what module cycle risk arises if `orders` starts calling `shipping.ShippingStatus`.

### Part C — Try the Three @ApplicationModuleTest Modes

1. Write an `orders` test in `STANDALONE`, observing the need for a mock/test double for `ProductLookup` if the context lacks the bean.
2. Write an `orders` test in `DIRECT_DEPENDENCIES` to use `catalog`'s real bean; assert the `OrderSubmitted` payload with `PublishedEvents`.
3. Identify why a test might need `ALL_DEPENDENCIES` and which transitive dependency modules would load; do not use it just to avoid designing fixtures.
4. Compare the evidence provided by each mode against `verify()` results.

### Part D — Consumer Testing and CI

1. Write a `shipping` test in `STANDALONE`, publishing `OrderSubmitted` directly via `ApplicationEventPublisher`.
2. Assert `ShippingStatus.received(orderId)` after processing in the synchronous `@EventListener` example.
3. If switching to an asynchronous/after-commit listener, describe the required changes to transactions and waiting conditions.
4. If persisting shipments to a database, add an integration test with real constraints and idempotency.
5. Make architecture tests and module/integration tests required in CI; introduce an invalid dependency to verify the gate fails, then revert.

**Completion criteria:** you can distinguish **architectural dependency permissions** from **test context scope**, have a valid graph, prove `verify()` catches at least one violation, and have producer–consumer tests matching the chosen scope.

## 18. Self-Check Questions

**1. Can module A access module B?**

Possibly, if A uses an interface exposed by B, the dependency direction is permitted by policy, and it does not violate architectural rules such as dependency cycles.

**2. Why does Java allow importing `catalog.internal.LegacyStockRepository` while Spring Modulith may still report an error?**

Because `public` is a Java rule, whereas `internal` is an unexposed part of an application module under the Spring Modulith model.

**3. How do `@NamedInterface` and `allowedDependencies` differ?**

`@NamedInterface` exposes part of the target module's API; `allowedDependencies` controls the source module's dependency direction. The two mechanisms complement rather than replace each other.

**4. Does `ApplicationModules.verify()` require booting a Spring Boot context?**

No, it does not need to start the full application context to check module structure; it analyzes the model and code/type relationships.

**5. Why does `@ApplicationModuleTest` `STANDALONE` not automatically include beans from catalog?**

Because the default mode focuses on the module under test; external dependencies may require test doubles or a mode that includes dependency modules.

**6. When should you choose `DIRECT_DEPENDENCIES`?**

When you want to test a module's use cases alongside real beans from its direct dependency modules, such as `orders` and `catalog` in the example.

**7. Does using `ALL_DEPENDENCIES` make a dependency that violates `allowedDependencies` valid?**

No. It only selects which modules are bootstrapped into the test context; architectural permission is still governed by the model and dependency rules.

**8. Why doesn't the shipping module test need to call `PlaceOrder`?**

Because it can publish the `OrderSubmitted` event contract directly and observe listener behavior. The producer contract is tested independently in the orders module test.

**9. Why is `PublishedEvents` not enough to prove the consumer has finished?**

Because it observes published events; it does not confirm that listeners executed, transactions committed, or the database saved properly.

**10. A PR adds a type reference into another module's internal package while unit tests pass; what should the gate do?**

`ApplicationModules.verify()` must run on that revision; upon detecting the violation, it must fail and block the merge until the dependency is fixed or the design goes through proper review.

## Conclusion

**Can a module test access another module?** — **Yes, it can**, provided it uses the right **public API or named interface**, obeys **`allowedDependencies`**, and preserves module graph boundaries. Spring Modulith enables collaboration between modules rather than turning them into isolated islands.

To verify this, use **`ApplicationModules.of(...).verify()`** for type/module relationships; use **`@ApplicationModuleTest`** with an appropriate bootstrap mode to verify beans and behavior in the desired scope; add producer/consumer, database, and transaction integration tests when conclusions depend on runtime outcomes. When these checks are required in the **CI quality gate**, invalid dependencies and regressions are caught even when isolated unit tests stay green.
