# Valid Dependencies and Forbidden Dependencies

In a Spring Modulith application, **modules are allowed to collaborate**, yet not every dependency is valid. A call from `orders` to `catalog` can be completely valid if it uses a published product-lookup API. That same call breaks boundaries if `orders` directly accesses `catalog.internal.ProductRepository`, even though the repository class is `public` in Java and the Spring Boot application still starts.

The topic **"Valid dependencies and forbidden dependencies"** belongs to the **Module boundaries** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will build a decision standard, analyze typical invalid cases, and write verification using `ApplicationModules.of(...).verify()`. Afterward, we add `@ApplicationModuleTest`, event testing, data checks, and a CI quality gate to protect the architecture against future changes.

> **Foundational principle:** A valid dependency must go through a **published interface**, obey the **source module's dependency policy**, avoid creating a **module cycle**, and match business responsibilities. Neither the Java compiler nor Spring dependency injection guarantees these conditions on its own.

## 1. Learning Objectives

After this lesson, you can:

1. Identify code references that create a **dependency between application modules**, rather than relying on visual inspection of imports alone.
2. Distinguish three permission layers: **Java visibility**, **application module public API**, and **module dependency policy**.
3. Classify valid dependencies via public API or `@NamedInterface` versus forbidden dependencies into internal packages, outside `allowedDependencies`, or forming cycles.
4. Author `@ApplicationModule(allowedDependencies = ...)` and `@NamedInterface` aligned with module responsibilities.
5. Build the architecture test `ApplicationModules.of(ShopApplication.class).verify()` and understand the violations it can detect.
6. Distinguish **production code dependencies** from **bean scope during testing** with `@ApplicationModuleTest`.
7. Verify producer–consumer contracts and state the limits of event, database, and transaction assertions.
8. Place dependency rules into a **CI quality gate** so invalid dependencies become automatically detectable regressions.

## 2. What Is a Dependency in the Spring Modulith Model?

An architectural dependency arises when **code belonging to module A uses a type or component from module B**. The arrow is read as:

```text
A ---> B

A is the consuming module.
B is the module providing the type or contract being used.
```

For example, `orders.OrderService` having a constructor parameter of type `catalog.ProductLookup` means `orders → catalog`. It does **not** mean catalog depends back on orders.

### 2.1. Reference Forms to Watch

| Usage Form | Example | Architectural Impact |
|---|---|---|
| Constructor parameter type | `OrderService(ProductLookup products)` | Module containing `OrderService` uses a type owned by `ProductLookup`'s module |
| Field and return type | `private final StockRepository stock;` | A type dependency relationship |
| Method or constructor call | `catalog.find(productId)` | Depends on target API and related types |
| Inheritance or implementation | `class X implements OtherModulePort` | Type-level dependency relationship |
| Types in annotations or generics | `List<OtherModuleDto>` | Can create type relationships detected by the analyzer |
| Event received by consumer | `on(OrderSubmitted event)` | Consumer depends on the event type published by the producer |
| Class name strings, reflection, SQL, or URLs | `Class.forName("...")`, querying another module's table | Creates real coupling yet **should not be assumed** to be fully detected by `verify()` |

An unused `import` line may not create a bytecode dependency: the compiler may omit the reference. When checking architecture, focus on **actual analyzed code relationships**, not raw import counts.

### 2.2. Different Graphs Are Not Identical

In the same application, several graphs coexist:

- **Type/module dependency graph:** which module uses types from which module.
- **Spring bean injection graph:** which bean is injected into which bean in `ApplicationContext`.
- **Event flow graph:** who publishes and who receives events at runtime.
- **Data access graph:** which module actually reads/writes which tables or data resources.

`ApplicationModules.verify()` primarily protects **module structure and dependency rules analyzed by Spring Modulith**. Never infer that a single call verifies all four graphs completely.

## 3. Running Example: catalog, orders, and shipping

Suppose a retail Spring Boot application has three capabilities:

- `catalog`: owns the product catalog and exposes product verification APIs.
- `orders`: accepts order requests and publishes `OrderSubmitted`.
- `shipping`: receives events to record shipment preparation needs.

Illustrative package layout:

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
        ├── ShippingProjection.java
        └── OnOrderSubmitted.java
```

Under default detection, direct subpackages under `com.acme.shop` typically become three application modules. `ShopApplication` resides in the root package:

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

The examples below focus on **boundaries and test flows**, using in-memory data for observability. They do **not** automatically persist orders, create durable shipments, or guarantee production inventory accuracy.

### 3.1. Desired Dependency Graph

```mermaid
flowchart LR
    Shipping["shipping"] -->|"uses OrderSubmitted type"| Events["orders::events"]
    Orders["orders"] -->|"uses ProductLookup"| Catalog["catalog"]
```

Expected valid dependency directions:

- `orders → catalog`: orders uses public API `ProductLookup`.
- `shipping → orders::events`: shipping uses the published event contract.
- **No** `orders → shipping`: the producer does not know the consumer's implementation.

From here, we can test what happens if a developer adds a direct reference to an internal repository or introduces a back-edge causing a cycle.

## 4. Three Rule Layers Determining Valid Dependencies

### 4.1. Layer One: Is the Type Accessible in Java?

The Java compiler enforces `public`, `protected`, package-private, and `private`. If a `public` type is on the classpath without further Java module system restrictions, other source code can import and use it.

For example:

```java
package com.acme.shop.catalog.internal;

// public at the Java level, yet still inside catalog's internal package.
public interface LegacyProductRepository {
    boolean existsInStorage(java.util.UUID productId);
}
```

Being `public` only satisfies **Java language rules**. It does not indicate whether `orders` business code is permitted to call this repository.

### 4.2. Layer Two: Does the Type Belong to the Application Module's API?

By Spring Modulith's default conventions:

- Types placed in the **module's root package**, such as `catalog.ProductLookup`, generally belong to the module's public API.
- Types in a subpackage like `catalog.internal` are generally **internal**.
- A subpackage can be intentionally exposed using `@NamedInterface`.

Thus `catalog.internal.LegacyProductRepository` above is accepted by the Java compiler, yet treated by Spring Modulith as an internal type **that other modules must not reference**.

### 4.3. Layer Three: Does the Source Module's Policy Allow the Dependency Direction?

Even a type in `catalog`'s public API is not automatically a valid dependency for **every module**.

If `shipping` declares that it may depend only on `orders::events`, using `catalog.ProductLookup` from `shipping` still violates policy. The issue is not that `ProductLookup` is hidden, but that **shipping is not permitted to create a shipping → catalog edge** under the defined architectural contract.

### 4.4. Additional Layer: No Module Dependency Cycles

Suppose both `orders` and `shipping` expose valid APIs, yet:

- `shipping` uses `orders::events`;
- `orders` calls `shipping.ShippingStatus`.

This creates an `orders → shipping → orders` cycle. A cyclic module graph reduces independent evolvability and is a category of violation Spring Modulith can verify.

**Decision formula:**

```text
Dependency A -> B is valid when:
  (1) Target type is accessible at the Java level,
  (2) Target type belongs to a published module API or named interface,
  (3) Source module policy permits that dependency,
  (4) Relationship creates no forbidden dependency cycle,
  (5) It fits real business responsibilities.
```

The fifth condition is **the team's design judgment**, not a business inference that `verify()` can perform automatically.

## 5. Classification Matrix of Valid and Forbidden Dependencies

| Relationship in Example | Verdict | Reason |
|---|---|---|
| `orders → catalog.ProductLookup` | **Valid** | Public API; orders is allowed to depend on catalog |
| `catalog.internal.DemoProductLookup → catalog.ProductLookup` | **Valid** | Both types reside in the same application module |
| `shipping → orders.events.OrderSubmitted` | **Valid** | `orders::events` is published and permitted |
| `orders → catalog.internal.LegacyProductRepository` | **Forbidden** | Reaches into catalog's internal part |
| `shipping → catalog.ProductLookup` | **Forbidden by example policy** | Public API, yet shipping is not allowed to depend on catalog |
| `orders → shipping.ShippingStatus` | **Forbidden in current design** | Exceeds orders's `allowedDependencies`; also risks a cycle |
| `shipping → orders.internal.OrderRepository` | **Forbidden** | Internal type; violates `orders::events` scope |
| `orders → org.springframework.context.ApplicationEventPublisher` | **Not an edge between application modules** | Spring Framework API outside the application's module set |
| `shipping` receives `OrderSubmitted` with `@EventListener` | **Potentially valid** | Consumer code depends on a type in a published named interface |
| `orders` executes SQL directly against shipping's private table | **Design risk; requires extra checks** | Never claim `verify()` always catches dynamic SQL/data coupling |

**Important:** "valid" status in the table follows **the example design**, not a fixed rule for every system. In another application, `shipping` might legitimately need catalog; in that case, review responsibilities and publish proper contracts rather than blindly copying the example's `allowedDependencies`.

## 6. Exposing a Valid API from catalog

A module should expose **business capabilities** needed by other modules instead of exposing repositories, entities, and persistence mechanics.

File `com/acme/shop/catalog/ProductLookup.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

File `com/acme/shop/catalog/internal/DemoProductLookup.java`:

```java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.ProductLookup;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class DemoProductLookup implements ProductLookup {

    @Override
    public boolean exists(UUID productId) {
        // Illustrative stub; not a production catalog lookup.
        return productId != null;
    }
}
```

Key observations:

- Interface `ProductLookup` is in catalog's root package, forming part of the **public module API**.
- The implementation bean stays in `catalog.internal`, so other modules need not know its name.
- `orders` constructor-injecting `ProductLookup` creates an `orders → catalog` dependency.
- Spring can supply the `DemoProductLookup` bean at runtime, yet that **does not determine architectural permission**.

`DemoProductLookup` can be swapped for JPA, JDBC, or caching without requiring `orders` to import `catalog.internal`. That is the practical benefit of a valid dependency over a narrow contract.

## 7. Declaring allowedDependencies: Who Can the Source Module Depend On?

In `com/acme/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

`orders` is permitted by policy to depend on the `catalog` module. The `allowedDependencies` syntax is architectural metadata for verification, **not** an instruction to open Java access or load catalog beans.

### 7.1. What Is Permitted and What Is Not?

If `orders` uses `catalog.ProductLookup`, we get a valid edge. If other code in `orders` references `shipping.ShippingStatus`, it creates an edge to `shipping` outside the example allowlist.

At the same time, `allowedDependencies = "catalog"` **does not allow** `orders` to import `catalog.internal.LegacyProductRepository`. Source-module allowlists and target-module API boundaries are two independent conditions.

### 7.2. What Does Omitting the Policy Mean?

Do not interpret **omitting `allowedDependencies`** as a guarantee of "no dependencies" or "every dependency is good business design." When dependencies are not constrained via this annotation, other architectural rules (such as forbidding internal usage and cycles) still apply. However, an expected narrow dependency set is **not yet expressed as an allowlist**.

When you want to stop `orders` from depending on an unrelated module, consider declaring an explicit policy and protecting it with an architecture test.

### 7.3. When Should the Policy Change?

A new requirement may legitimately call for `orders` to invoke another module. Before adding that module to `allowedDependencies`, ask:

1. Which business requirement demands the new edge?
2. Does the target module have a public API matching the need?
3. Does the new edge create a cycle?
4. Can communication use events if an immediate synchronous result is unnecessary?
5. Which module tests and integration tests must change?

Widening the allowlist just to make tests pass without reviewing the graph can legitimize an unmaintainable design.

## 8. Named Interface: Exposing Part of a Subpackage

Sometimes a public contract belongs in a dedicated subpackage, such as `orders.events`. Under default module conventions, subpackages are not automatically treated as public API. Spring Modulith provides `@NamedInterface` to expose this explicitly.

File `com/acme/shop/orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `com/acme/shop/orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

`OrderSubmitted` holds minimal data for the example. In a real system, clearly define the event's meaning, emission conditions, transaction timing, and duplicate-handling policy. The name "Submitted" indicates **the request has been accepted**, not that the order has committed.

In `com/acme/shop/shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

Meaning of `orders::events`:

- `orders` is the target application module name.
- `events` is the interface name exposed by `@NamedInterface("events")`.
- `shipping` may depend on **contracts in this interface**, not on arbitrary types in `orders`.

`@NamedInterface` does not create listeners, publish events, or grant database access. It only expresses an **API surface** that other modules can use if their own policy permits it.

## 9. Building a Valid Producer in orders

File `com/acme/shop/orders/PlaceOrder.java`:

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

Relationship breakdown:

- `PlaceOrder → ProductLookup`: **valid cross-module dependency** from orders to catalog's public API.
- `PlaceOrder → OrderSubmitted`: **internal dependency within the orders module**, even though the event lives in a subpackage.
- `PlaceOrder → ApplicationEventPublisher`: uses a Spring Framework API, not a dependency on the shipping module.
- **No** reference from orders to `shipping`, since the producer does not need to know the list of consumers.

The event in the snippet above can be received by listeners in the same Spring `ApplicationContext`. However, never infer that "published successfully" means a durable order record exists; the example does not yet implement a repository or transaction.

## 10. Building a Valid Consumer in shipping

Status-observation API of shipping, file `com/acme/shop/shipping/ShippingStatus.java`:

```java
package com.acme.shop.shipping;

import java.util.UUID;

public interface ShippingStatus {
    boolean received(UUID orderId);
}
```

In-memory implementation, file `shipping/internal/ShippingProjection.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.shipping.ShippingStatus;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ShippingProjection implements ShippingStatus {

    private final Set<UUID> receivedOrderIds =
        ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        receivedOrderIds.add(orderId);
    }

    @Override
    public boolean received(UUID orderId) {
        return receivedOrderIds.contains(orderId);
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

    private final ShippingProjection projection;

    OnOrderSubmitted(ShippingProjection projection) {
        this.projection = projection;
    }

    @EventListener
    void on(OrderSubmitted event) {
        projection.record(event.orderId());
    }
}
```

Consumer code uses only `orders.events.OrderSubmitted` from the named interface. It **does not** call `orders.PlaceOrder` and does not depend on orders's repository.

Under the default synchronous event multicaster configuration, `@EventListener` executes on the corresponding dispatch thread. If later switched to `@ApplicationModuleListener` or an asynchronous event multicaster, test waiting conditions and transaction boundaries must also change.

The in-memory `Set<UUID>` does not persist across restarts and does not manage real shipments. When you need to prove idempotency or durable persistence, use a database and test the corresponding constraints and transactions.

## 11. Forbidden Dependencies: Analyzing Root Causes and Fixes

### 11.1. Invalid Due to Accessing an Internal Package

Suppose catalog has:

```java
package com.acme.shop.catalog.internal;

import java.util.UUID;

// Illustrates a type importable in Java yet outside the public module API.
public interface LegacyProductRepository {
    boolean existsInStorage(UUID productId);
}
```

Then a class in orders declares:

```java
package com.acme.shop.orders;

import com.acme.shop.catalog.internal.LegacyProductRepository;

// INTENTIONALLY INVALID code, do not include in valid production examples.
class BadOrderLookup {

    private final LegacyProductRepository repository;

    BadOrderLookup(LegacyProductRepository repository) {
        this.repository = repository;
    }
}
```

Even though `LegacyProductRepository` is Java `public` and the code compiles, this dependency violates module boundaries: orders depends on catalog's internal details.

**Fix:** use or design a public API `catalog.ProductLookup` with the exact behavior needed. Do not simply move the repository to the root package and assume the boundary is safe.

### 11.2. Invalid Due to Dependency Outside allowedDependencies

Suppose shipping needs to check `ProductLookup`:

```java
package com.acme.shop.shipping;

import com.acme.shop.catalog.ProductLookup;

// INTENTIONALLY INVALID code under the example policy.
class DirectCatalogAccess {

    private final ProductLookup products;

    DirectCatalogAccess(ProductLookup products) {
        this.products = products;
    }
}
```

`ProductLookup` is catalog's public API, yet `shipping` is only allowed to depend on `orders::events`. The problem is **dependency direction policy**, not type visibility.

**Fix:** clarify why shipping needs product information; consider adding needed fields to the event contract, designing a responsibility-appropriate query API, or adjusting the policy **after** architectural review. Do not automatically add `catalog` to the allowlist just to make verification pass.

### 11.3. Invalid Due to Creating a Dependency Cycle

Shipping already depends on `orders::events`. If orders begins injecting `shipping.ShippingStatus`, the graph forms a cycle:

```mermaid
flowchart LR
    O["orders"] -->|"ShippingStatus"| S["shipping"]
    S -->|"OrderSubmitted"| O
```

Even when both sides use public types, a dependency cycle remains an architectural error.

**Fix:** clarify who owns the use case, use events for notification instead of reverse calls if the contract allows, or place orchestration in an appropriate module. There is no single solution for every domain; what must be avoided is making two modules compile-time prerequisites for each other.

### 11.4. Invalid Due to Turning "shared" into a Dumping Ground

A `shared` package holding entities, repositories, and services from many domains can cause every module to depend back on uncontrolled details. If `shared` is an actual application module, dependencies to it must be scrutinized like any other edge.

Place only **truly shared, stable concepts** in a shared kernel. Do not use "shared" to avoid deciding which module owns the data.

### 11.5. Invalid Due to Hidden Type Dependencies in Signatures

A developer may avoid importing a repository inside a method body, yet leak an internal type through a public API:

```java
// Fragment illustrating a design to avoid:
public com.acme.shop.catalog.internal.ProductEntity load(
        java.util.UUID id) {
    // ...
}
```

Method signatures also create coupling to internal types. When designing cross-module APIs, avoid exposing JPA entities or internal DTOs in return types, parameters, generics, or exceptions that other modules are forced to use.

## 12. Bad Coupling Can Still Exist Without Explicit Type Dependencies

A system can violate the idea of **ownership** without creating an obvious Java edge:

- Orders runs native SQL reading tables owned by shipping.
- A module uses reflection to load implementations by string class names.
- Two modules share and mutate the same table without an explicit contract.
- Module A calls B's internal HTTP endpoint via hardcoded URL strings with no versioning contract.
- A consumer module relies on an external event schema without compatibility tests.

Such links should not be assumed to be comprehensively caught by `ApplicationModules.verify()`. You must add **complementary checks**: data ownership rules, architecture reviews, integration tests, contract tests, and database access controls where appropriate.

### 12.1. A Rule About Data

**An application module does not imply a separate database.** In a modular monolith, modules may share a `DataSource` or schema. Policy over who may mutate which tables is a **design contract**, not automatically enforced merely by separating packages.

| Coupling Kind | Valuable Verification |
|---|---|
| Internal Java type reference | `ApplicationModules.verify()` |
| Outside `allowedDependencies` | `ApplicationModules.verify()` |
| SQL targeting unowned tables | Review, data access rules, integration tests, and appropriate DB controls |
| Incompatible event payloads | Producer/consumer contract tests |
| Wrong transactions, partial writes | Database/transaction integration tests |
| Wrong cross-API behavior | System/API tests |

Good modular architecture requires both **type boundaries** and **data boundaries** designed intentionally.

## 13. Writing an Architecture Test to Catch Forbidden Dependencies

A JUnit test in the application's root package:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryVerificationTests {

    @Test
    void moduleDependenciesRespectTheArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model; `verify()` checks the architectural rules supported by Spring Modulith, in particular:

- dependency cycles between application modules;
- dependencies on types outside the target module's public API;
- relationships violating declared `allowedDependencies`.

This test does not need to invoke `PlaceOrder.place(...)` or boot the full Spring Boot application context to check code dependencies. Consequently, it can catch violations that calculation-focused unit tests completely miss.

### 13.1. Confirming the Detector Sees the Expected Modules

If the architecture test passes, make sure the expected modules are actually present in the model. For example, in the root package:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void discoversExpectedModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("shipping")).isPresent();
    }
}
```

If the project uses custom module names, assertions must reflect the actual configuration. A green `verify()` on a misdetected model is insufficient to conclude the intended areas were verified.

### 13.2. Testing an Intentional Violation

To confirm the gate works, on a **test branch**:

1. Create a `public` type in `catalog.internal` (if none exists yet).
2. Add a field or constructor parameter in orders referencing that type.
3. Run `ModuleBoundaryVerificationTests`; expect a violation to be reported.
4. Remove the invalid reference, use public `ProductLookup`, and re-run.
5. Confirm the test passes again.

Do not merely add an unused `import`; the goal is to create an **actual dependency in analyzed code**. Never push intentionally violating code to the main branch.

## 14. Choosing How to Fix a Forbidden Dependency

When encountering a violation, do not merely ask "which annotation makes the test pass?"—ask "why does this module need that module's functionality?".

| Situation | Preferred Change | Mistake to Avoid |
|---|---|---|
| A uses B's internal repository to read data | B exposes a narrow query/use-case API | Making the entire repository public |
| A uses B's JPA entity in an API | Publish a suitable DTO/value contract | Sharing entities with internal lifecycles |
| A needs to know B finished processing | Result event, query API, or intentional coordination | Assuming publishing means processing finished |
| A needs to call B but would form a cycle | Revisit orchestration/ownership or communication direction | Opening allowlists on both sides and keeping the cycle |
| A legitimately depends on B yet allowlist lacks it | Update policy with justification and tests | Blindly adding every module to the list |
| A uses an unexposed type in B's subpackage | Design a real named interface if truly a contract | Exposing every subpackage to dodge errors |

**Good architecture does not come from green rules alone.** Rules should protect clear domain decisions; if the initial decision was flawed, fix the design rather than altering configuration to silence warnings.

## 15. Distinguishing Architecture Verification from @ApplicationModuleTest

`ApplicationModules.verify()` asks: *Are type/module relationships valid?*

`@ApplicationModuleTest` asks: *Within the chosen Spring TestContext scope, do these beans and use cases work correctly?*

| Test Kind | Boots a Spring Context? | Primary Evidence |
|---|---|---|
| Architecture test with `verify()` | No full app context needed | Permitted dependency structure |
| JUnit/Mockito unit test | Usually no | Single-class logic with mocked collaborators |
| `@ApplicationModuleTest` | Yes, scoped to module | Bean wiring and module behavior |
| `@SpringBootTest` | Yes, usually broader | Spring Boot integration flow per test config |
| Database/event integration test | Depends on test setup | Transactions, persistence, consumers, and runtime outcomes |

**Note:** A bean in `ApplicationContext` can still be injected cleanly even if a class references another module's internal type. Therefore "Spring context boots" **does not** replace `verify()`.

### 15.1. BootstrapMode Does Not Change Dependency Permissions

`@ApplicationModuleTest` supports these modes:

| Mode | Bootstrapped Application Module Scope | When to Choose |
|---|---|---|
| `STANDALONE` (default) | Module under test | Internal checks, replacing external collaborators with test doubles if needed |
| `DIRECT_DEPENDENCIES` | Module under test and its direct dependency modules | Testing collaboration with valid dependency modules |
| `ALL_DEPENDENCIES` | Module under test and transitive dependencies | Testing flows spanning multiple dependency layers |

Using `ALL_DEPENDENCIES` does not make an edge violating `allowedDependencies` valid. Likewise, `STANDALONE` excluding other module beans can cause missing-bean failures **even when production dependencies are completely valid**.

### 15.2. Testing orders and catalog Across a Valid Dependency

Example:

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
class PlaceOrderModuleTests {

    @Autowired PlaceOrder orders;

    @Test
    void publishesOrderSubmitted(PublishedEvents events) {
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

`DIRECT_DEPENDENCIES` brings the catalog module into orders's test scope. `DemoProductLookup` provides a bean via `ProductLookup` and returns `true` for non-null IDs, sufficient to test the illustrative use case.

This test supplies two separate pieces of evidence:

- **Wiring/collaboration:** the `PlaceOrder` bean uses the `ProductLookup` bean in the context.
- **Producer behavior:** the published event has the expected payload.

It does not prove shipping handled the event or data committed; furthermore, **dependency rules must still be checked independently with `verify()`**.

## 16. Events Do Not Eliminate Dependencies Entirely

In the example, orders publishes `OrderSubmitted` without referencing shipping. Yet shipping still depends on the **Java schema and semantics** of `orders::events`.

```mermaid
flowchart LR
    subgraph CompileTime["Type/module dependency"]
        S["shipping"] --> OE["orders::events"]
    end
    subgraph Runtime["Event dispatch"]
        O["orders producer"] --> P["Spring event publisher"]
        P --> C["shipping consumer"]
    end
```

The two different directions do not conflict:

- **Compile time:** shipping imports `OrderSubmitted`.
- **Runtime:** orders emits data, shipping receives it when a matching listener is present.

### 16.1. Independent Consumer Module Test

Test file under `com.acme.shop.shipping`:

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
    @Autowired ShippingStatus status;

    @Test
    void recordsIncomingOrderEvent() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(
            new OrderSubmitted(orderId, UUID.randomUUID(), 2)
        );

        assertThat(status.received(orderId)).isTrue();
    }
}
```

With the default synchronous `@EventListener` and in-memory `ShippingProjection`, the assertion can run immediately after publishing. The test does not need to invoke the orders producer; it verifies the **consumer-side contract**.

### 16.2. Published Differs from Handled, Handled Differs from Committed

Separate three pieces of evidence:

1. **Published:** producer emits an event with the right type/payload (`PublishedEvents` can be used).
2. **Handled:** consumer executes logic against the incoming event.
3. **Committed:** necessary data state is durably saved after the transaction.

`PublishedEvents` does not guarantee stages 2 or 3. When a listener uses `@ApplicationModuleListener`, after-commit and asynchronous processing can invalidate assertions run immediately after publishing. Spring Modulith Test's `Scenario` can help tests wait for events or observable state conditionally.

If the consumer uses a database, tests must account for transactions, unique constraints, retries, and idempotency. Using an annotation or an event publication registry mechanism does not automatically make every business side effect "exactly once."

## 17. Database Ownership and Cross-Module Integration

Forbidden dependencies do not come solely from type imports. In systems with critical data, add **ownership contracts**: which module may create, modify, or read which state, and through which path.

| Risk | Verification Layer | Required Evidence |
|---|---|---|
| Orders uses `catalog.internal.ProductRepository` | Structural | `verify()` reports violation |
| Shipping calls catalog API outside allowlist | Structural | `verify()` reports out-of-policy dependency |
| Shipping reads orders tables directly via SQL | Data design/integration | Ownership rules and access paths checked separately |
| Consumer receives the same event twice | Behavior and database | Does not create duplicate unwanted business effects |
| Producer commits but consumer fails | Event/transaction integration | Error/retry/recovery behavior per designed policy |
| Two orders race for inventory quantity | Database concurrency test | No overselling under chosen isolation/locking |

**Testcontainers** is a helpful option for running a production-like database for integration tests. Yet merely starting a PostgreSQL container is not enough: tests must include **schema, transactions, data, and assertions** reflecting the risk to be proven.

When using `@Transactional` in Spring tests, note that the outer test transaction may roll back at the end of the test. Listeners running after commit or in separate transactions may observe different data. Check post-commit state according to your application's actual architecture.

## 18. Designing a CI Quality Gate to Block Invalid Dependencies

An architecture is only protected long-term if verification runs whenever code changes.

```mermaid
flowchart TD
    PR["Pull request / commit"] --> ARCH["ApplicationModules.verify()"]
    PR --> MOD["@ApplicationModuleTest"]
    MOD --> INT["Event/DB integration tests"]
    ARCH --> GATE{"Required checks pass?"}
    INT --> GATE
    GATE -->|Yes| REVIEW["Eligible for merge review"]
    GATE -->|No| FIX["Block merge and fix root cause"]
```

CI needs at least:

1. Architecture test running on the current revision, detecting modules accurately and checking `allowedDependencies`/internal APIs/cycles.
2. Module tests with behavioral assertions, not merely checking that the context boots.
3. Event/DB integration tests running against suitable infrastructure when modules handle critical transactions and data.
4. Clear reporting of executed, failed, skipped tests, and environment details.
5. Required checks that genuinely block merging when failing.

Example using project wrappers:

```bash
# Maven Wrapper
./mvnw test

# Gradle Wrapper
./gradlew test
```

These commands only run tests in configured phases/tasks. If integration tests use a separate phase or task, the pipeline must invoke them as well. Do not consider a green build protective of dependencies if the architecture test was excluded or skipped.

### 18.1. Intentional Regression Check

To prove the gate works:

1. Temporarily introduce a type reference from orders to `catalog.internal.LegacyProductRepository`.
2. Run the architecture test; require it to turn red.
3. Remove the invalid dependency and use `ProductLookup`.
4. Confirm the architecture test turns green again.
5. Introduce a change breaking event quantity to confirm the producer module test fails.
6. Restore the code and verify required CI checks pass.

If tests do not fail when an error is introduced, check whether the test ran, whether the model detected modules properly, or whether the assertions actually measure the right property.

## 19. Workflow for Diagnosing a Suspect Dependency

When code review finds module A using a type from module B:

**Step 1 — Identify the owner.** Which module contains that type? Is it part of the modules under review or just a Spring/Java library outside the module system?

**Step 2 — Read the package path.** Is the type in the module root package, a published named interface, or an internal package?

**Step 3 — Read the source module's dependency policy.** Does `allowedDependencies` constrain A to use B or `B::interface`?

**Step 4 — Inspect the whole module graph.** Does adding edge A → B create a cycle with an existing edge B → A?

**Step 5 — Question business responsibility.** Does A truly need to call B, or is it reading/writing data it does not own?

**Step 6 — Run the architecture test.** Run `ApplicationModules.verify()` on the right module model and inspect the report.

**Step 7 — Test runtime contracts.** If the dependency is valid, write or update module tests, producer/consumer tests, and integration tests matching the new behavior.

**Step 8 — Enforce in CI.** Ensure future changes cannot silently drift boundaries away from the design.

```mermaid
flowchart TD
    NEED["A references a type from B"] --> API{"Type belongs to published API?"}
    API -->|No| PUBLIC["Design suitable API/named interface"]
    API -->|Yes| POLICY{"allowedDependencies permits?"}
    PUBLIC --> POLICY
    POLICY -->|No| DESIGN["Revisit responsibility or justified policy"]
    POLICY -->|Yes| CYCLE{"Creates module cycle?"}
    DESIGN --> CYCLE
    CYCLE -->|Yes| REFACTOR["Redesign orchestration/dependency direction"]
    CYCLE -->|No| VERIFY["ApplicationModules.verify()"]
    REFACTOR --> VERIFY
    VERIFY --> TEST["Module/event/DB tests"]
    TEST --> CI["CI quality gate"]
```

The diagram is a **thinking workflow**, not a claim that every violation can be solved with a single annotation. When a cycle exists, fix the graph before treating the dependency as valid.

## 20. Hands-On Exercise: Classifying Dependencies

**Context:** build the three modules `catalog`, `orders`, and `shipping` from earlier sections. The goal is to classify and verify both valid and forbidden cases with tests.

### Part A — Define the Module Graph

1. Create `ShopApplication` and the package structure matching the example model.
2. Create `catalog.ProductLookup` and `catalog.internal.DemoProductLookup`.
3. Create `orders.PlaceOrder` using `ProductLookup`.
4. Expose `orders::events` with `@NamedInterface("events")`; create `OrderSubmitted`.
5. Declare `allowedDependencies = "catalog"` for orders and `allowedDependencies = "orders::events"` for shipping.
6. Draw the dependency graph and explain the direction of each edge.

### Part B — Intentionally Create Three Kinds of Violations

1. **Internal:** make orders use `catalog.internal.LegacyProductRepository` in a field or constructor.
2. **Allowlist:** make shipping use `catalog.ProductLookup` while shipping's policy permits only `orders::events`.
3. **Cycle:** try making orders use shipping's API while shipping already depends on `orders::events`.
4. Run `ApplicationModules.of(ShopApplication.class).verify()`, reading the message for each case.
5. Fix the root causes rather than just widening policy to silence warnings. Confirm the graph becomes valid again.

### Part C — Verify Module Behavior

1. Write `PlaceOrderModuleTests` with `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)`.
2. Assert one `OrderSubmitted` with matching `orderId`, `productId`, and `quantity`.
3. Add a test where `quantity <= 0` must be rejected and publish no event.
4. Write `ShippingModuleTests` in `STANDALONE`, publish the event directly, and assert `ShippingStatus.received(orderId)`.
5. Explain why producer tests and consumer tests are **two distinct pieces of evidence**.

### Part D — Data and CI

1. If using real persistence, add transaction, unique constraint, or idempotency tests using a compatible database.
2. If the listener runs asynchronously, wait for an observable condition instead of sleeping a fixed duration.
3. Configure CI to run the architecture test and required module/integration tests.
4. Introduce an invalid dependency on a test branch to watch the gate turn red, then revert.
5. Record the commit, test names, executed and skipped counts, and any remaining untested risks.

**Completion criteria:** you can explain *why* each dependency is allowed or forbidden rather than just relying on error messages; the architecture test catches targeted violations; module behavior is tested independently; and CI protects rules per revision.

## 21. Review Questions

**1. Are all dependencies between two application modules forbidden?**

No. Valid dependencies through public APIs or named interfaces, following policy and avoiding cycles, are how modules intentionally collaborate.

**2. Why can a `public` type in `catalog.internal` still be rejected?**

Because Java visibility differs from an application module's public API. An internal package does not automatically become a published contract.

**3. What two problems do `@NamedInterface` and `allowedDependencies` solve?**

`@NamedInterface` specifies which API part a target module exposes; `allowedDependencies` restricts which target modules/interfaces a source module may reference.

**4. If shipping uses `catalog.ProductLookup`, which is public API, why can it still be wrong?**

Because in the example shipping only permits `orders::events`. B's public API cannot be used by A by default if A's allowlist forbids that edge.

**5. Can a dependency cycle be fixed by declaring both directions in allowedDependencies?**

No. Cycles are a graph structure problem. You must revisit responsibilities and coordination patterns, not just modify annotations.

**6. Does `ApplicationModules.verify()` automatically check SQL targeting another module's tables?**

Do not assume so. Verification focuses on the module model and analyzed dependencies; data ownership and dynamic SQL require extra checks.

**7. If `@ApplicationModuleTest` in STANDALONE lacks a catalog bean, is that a forbidden dependency error?**

Not necessarily. The test context may simply exclude valid dependency modules. Choose test doubles or `DIRECT_DEPENDENCIES` depending on your test goal.

**8. Does a green `PublishedEvents` check prove shipping successfully saved the shipment?**

No. It observes that the event was published. Consumers and data state require separate tests.

**9. Why must module discovery be verified before fully trusting a green verify result?**

If an expected module is missing from the detected model, verification may not be protecting the intended part of the application.

**10. When hitting an internal access violation, should you move the repository to the root package to make the error disappear?**

Not as a default fix. You should expose an appropriately narrow API/use case and keep the implementation hidden.

**11. Why does putting the architecture test into CI help prevent regressions?**

Because a new type reference can introduce a forbidden edge while behavioral tests still pass. Running `verify()` in CI on every revision catches this before merge.

## Conclusion

**Valid dependencies** in Spring Modulith are relationships between application modules through **published APIs**, obeying **`allowedDependencies`**, creating no **dependency cycles**, and serving clear business responsibilities. **Forbidden dependencies** typically arise when a module uses another module's internal types, introduces an out-of-policy edge, or makes the module graph cyclic. Coupling via SQL, reflection, or external systems may require additional rules because it is not always fully analyzed from Java types.

Turn those principles into evidence: `ApplicationModules.of(...).verify()` guards the dependency graph; `@ApplicationModuleTest` checks beans and module behavior; `PublishedEvents` and consumer tests verify both sides of the event contract; database/transaction integration tests verify runtime outcomes. When enforced as required checks in a **CI quality gate**, boundary rules cease to be mere design conventions and become a mechanism preventing invalid dependencies and regressions long-term.
