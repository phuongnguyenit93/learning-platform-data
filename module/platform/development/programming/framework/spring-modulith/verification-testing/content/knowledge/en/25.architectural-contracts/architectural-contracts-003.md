# Allowed Dependency Contracts

## 1. Why "Being Able to See an API" Does Not Mean "Being Allowed to Depend on It"

In a Spring Modulith application, application modules can expose APIs for other modules to call. However, if **any module is free to call every public API**, a monolith quickly turns into an entangled dependency web. A small change in `billing` can ripple through `orders`, `reporting`, and `notifications` even when those modules have no business knowing about one another.

An **allowed dependency contract** answers concretely:

> Which other modules may the current module create direct code dependencies on, and **which part of the API** of each of those modules?

Spring Modulith lets you express this commitment via `@ApplicationModule(allowedDependencies = ...)`, combined with the public/internal package model and `@NamedInterface`. Then `ApplicationModules.verify()` turns that commitment from a design document into an **automated check** in CI.

This lesson belongs to the **Architectural contracts** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. Following the module's learning objectives, we do not stop at the dependency graph: we must also understand what `@ApplicationModuleTest` means when external module beans are absent, test events and data, and combine an architecture gate, module behavior tests, and integration tests to prevent bad dependencies and regressions.

### After This Lesson, You Should Be Able To

1. Distinguish **allowed dependencies**, **exposed APIs**, **bootstrapped modules**, and **runtime bean presence**.
2. Properly declare `allowedDependencies` in `package-info.java`, including scoping down to a **named interface**.
3. Know why `allowedDependencies = {"catalog"}` does not grant permission to import `catalog.internal.*`.
4. Use `ApplicationModules.verify()` to detect out-of-list dependencies, internal access, and other boundary violations modeled by Spring Modulith.
5. Build `@ApplicationModuleTest` suites with mocks/fakes at boundaries without weakening architecture checks.
6. Design supporting tests for events, JPA, integration adapters, and the CI quality gate.

**Core thesis:** `allowedDependencies` is a **source-code architectural contract**, not a list of beans Spring must automatically instantiate in the `ApplicationContext`.

## 2. Four Rule Layers to Distinguish

| Control Layer | Question | Mechanism |
| --- | --- | --- |
| **Java visibility** | Does the compiler allow importing and calling this type? | `public`, package-private, Java modules if used |
| **Spring Modulith API exposure** | Does this type belong to a public API or an internal package of the application module? | Base package, subpackage, `@NamedInterface` |
| **Allowed dependencies** | May the source module depend on the target module or target named interface? | `@ApplicationModule(allowedDependencies = ...)` |
| **Runtime composition** | Is the implementation bean in the context and instantiable? | `@ApplicationModuleTest`, `BootstrapMode`, component scan, mocks, configuration |

Suppose `orders` calls `billing.api.PaymentAuthorizer`. That type can be a `public interface`, package `billing.api` can be exposed as a named interface, and `orders` can be permitted to depend on `billing::authorization`. **None of those three facts guarantees** that an `@ApplicationModuleTest` of `orders` in `STANDALONE` mode will have a `PaymentAuthorizer` implementation.

Conversely, a Spring context might instantiate an internal `PaymentGatewayAdapter` because a test intentionally `@Import`-ed it, yet **that does not make a code dependency on `billing.internal` architecturally valid**.

Treat architectural contracts and runtime contracts as two checks that must run **in parallel**.

## 3. Running Example: A Shop with Four Application Modules

The `com.example.shop` application has four business modules:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── package-info.java                // allowedDependencies
│   ├── OrderService.java                // @Service
│   ├── OrderPlaced.java                 // public event
│   └── internal/
│       └── OrderPolicy.java             // orders-specific rules
├── catalog/
│   ├── CatalogLookup.java               // public API
│   └── internal/
│       ├── JdbcCatalogLookup.java       // private implementation
│       └── CatalogJpaRepository.java
├── billing/
│   ├── api/
│   │   ├── package-info.java            // @NamedInterface("authorization")
│   │   └── PaymentAuthorizer.java       // exposed API
│   └── internal/
│       └── RemotePaymentAuthorizer.java
└── notifications/
    └── internal/
        └── OrderPlacedListener.java
```

Under the common default structure, `orders`, `catalog`, `billing`, and `notifications` are application modules because they are direct subpackages of the root application package. If a project customizes module detection or renames modules, the actual module list must come from the Spring Modulith model rather than guessing visually from the directory tree.

### 3.1. Desired Architectural Contract

- `orders` may depend on the default API of `catalog` to verify valid SKUs.
- `orders` may depend on the `authorization` **named interface** of `billing` to request payment authorization.
- `orders` must **not** import `catalog.internal` or `billing.internal`.
- `orders` must **not** call `notifications` directly; instead it publishes `OrderPlaced`.
- `notifications` may depend on `orders`'s public event type to process notifications.
- Other modules must not arbitrarily pull internal repositories/entities from `catalog` or `billing`.

```mermaid
flowchart LR
    O["orders"] -->|"catalog public API"| C["catalog"]
    O -->|"billing::authorization"| B["billing API"]
    N["notifications"] -->|"OrderPlaced type"| O
    O -. "not allowed" .-> CI["catalog.internal"]
    O -. "not allowed" .-> BI["billing.internal"]
    O -. "not allowed" .-> N
```

The `notifications → orders` arrow is a **code dependency** because the listener needs the `OrderPlaced` type. It does not mean `orders` bootstraps `notifications` in a `STANDALONE` test, nor does it mean the listener executed.

## 4. Step 1 — Define the Target Module's API Surface

### 4.1. Default API in the Base Package

`catalog` exposes an API:

```java
// src/main/java/com/example/shop/catalog/CatalogLookup.java
package com.example.shop.catalog;

public interface CatalogLookup {

    boolean exists(String sku);
}
```

The implementation lives in an internal subpackage:

```java
// src/main/java/com/example/shop/catalog/internal/JdbcCatalogLookup.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogLookup;
import org.springframework.stereotype.Service;

@Service
public class JdbcCatalogLookup implements CatalogLookup {

    @Override
    public boolean exists(String sku) {
        // Placeholder example: real applications must query
        // a repository/JDBC and handle connections and errors.
        return "SKU-1".equals(sku);
    }
}
```

In the default module model, `CatalogLookup` is the API; `JdbcCatalogLookup` is internal to `catalog`. Even though the implementation is declared `public` in Java, another module still **must not treat it as an exposed API** simply because the Java compiler permits importing it.

This rule preserves the ability to switch JDBC → JPA → HTTP, or refactor repositories, without modifying `orders`.

### 4.2. Named Interface for One Part of `billing`'s API

Suppose `billing` has multiple responsibility areas; we only want to expose the authorization group.

Create `package-info.java`:

```java
// src/main/java/com/example/shop/billing/api/package-info.java
@org.springframework.modulith.NamedInterface("authorization")
package com.example.shop.billing.api;
```

Then declare the contract:

```java
// src/main/java/com/example/shop/billing/api/PaymentAuthorizer.java
package com.example.shop.billing.api;

public interface PaymentAuthorizer {

    boolean authorize(String orderId, long amountCents);
}
```

The named interface name is **`authorization`**, as specified by the annotation. Hence the contract is identified as `billing::authorization` in `allowedDependencies`.

**Do not infer the named interface name purely from the folder name `api`.** In this example the package `billing.api` is exposed under the name `authorization` because that is the exact name inside `@NamedInterface(...)`.

The implementation sits in another subpackage:

```java
// src/main/java/com/example/shop/billing/internal/RemotePaymentAuthorizer.java
package com.example.shop.billing.internal;

import com.example.shop.billing.api.PaymentAuthorizer;
import org.springframework.stereotype.Service;

@Service
public class RemotePaymentAuthorizer implements PaymentAuthorizer {

    @Override
    public boolean authorize(
            String orderId, long amountCents) {
        // In production this would call a real gateway.
        // This is only an illustrative value, not a payment integration test.
        return amountCents > 0;
    }
}
```

An external module must reference `PaymentAuthorizer`, **not** `RemotePaymentAuthorizer`.

## 5. Step 2 — Declare Allowed Dependencies on the Source Module

Spring Modulith provides the `org.springframework.modulith.ApplicationModule` annotation. Place the metadata in `package-info.java` of the `orders` base package:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog",
        "billing::authorization"
    }
)
package com.example.shop.orders;
```

This contract states:

- The `orders` module may directly depend on the API of the `catalog` module.
- The `orders` module may directly depend on the `authorization` named interface of the `billing` module.
- Direct dependencies on other modules outside the allowed set must be checked/detected.
- The contract does not grant `orders` permission to import internal implementations of `catalog` or `billing`.
- Classes **internal to `orders` itself** remain usable inside `orders`; the list does not require a module to include its own name.

### 5.1. Exact Syntax Breakdown

| Value in `allowedDependencies` | Design Meaning | Example |
| --- | --- | --- |
| `"catalog"` | Allows dependencies on the default API of the application module identified as `catalog` | `com.example.shop.catalog.CatalogLookup` |
| `"billing::authorization"` | Allows dependencies on a specific named interface of `billing` | `com.example.shop.billing.api.PaymentAuthorizer` |
| `"notifications"` (absent from example) | If added, would allow depending on `notifications`'s API; requires architectural justification | Do not add just to call email |
| `"billing"` (different from chosen example) | Targets the default API of `billing`, **does not substitute for granting exact access to a named interface** | Do not use when scoping down to `authorization` |

`::` is the syntax separating the **module name** and **named interface name** in allowed-dependency declarations. It is not Java's `package.Class` notation and creates no Spring runtime dependency.

An important note: the example above uses module names from the default model. If the model is configured to name modules differently, update the strings precisely; a wrong name will not cause Spring to infer intent from packages.

### 5.2. Do Not Use the Dependency List to "Register Beans"

`allowedDependencies` is **not** equivalent to:

- `@Import(CatalogConfiguration.class)`;
- `@ComponentScan(basePackages = "...catalog...")`;
- `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)`;
- `@MockitoBean CatalogLookup`.

Those are four mechanisms affecting the **runtime context** in different ways. `allowedDependencies` affects **module relationship verification**. Ignoring this distinction makes it very easy to widen dependencies unnecessarily to "cure" a `NoSuchBeanDefinitionException`.

## 6. Dependency Contracts Have Two Gates: Target Module and Accessed Surface

When `orders` imports a Java type from another module, it must pass both questions:

1. **Is the target permitted?** Does `orders`'s `allowedDependencies` contain the corresponding module or named interface?
2. **Is the used type exposed?** Does it sit in the public base package/API or an exposed named interface, rather than an internal subpackage?

```mermaid
flowchart TD
    A["orders has a dependency on a type"] --> B{"Type belongs to another module?"}
    B -->|No| C["Internal dependency within same module"]
    B -->|Yes| D{"Is type an exposed API?"}
    D -->|No| E["Violates internal boundary"]
    D -->|Yes| F{"Is module / named interface allowed?"}
    F -->|No| G["Violates allowedDependencies"]
    F -->|Yes| H["Valid in modeled module relationships"]
    H --> I["Still needs behavior/runtime tests"]
```

**Two different violation types must be fixed differently.**

If `orders` accesses `catalog.internal.JdbcCatalogLookup`, change the code to `catalog.CatalogLookup`. Do not add or loosen `allowedDependencies`, since the `catalog` module is already in the allowed set.

If `orders` accesses a public API of `notifications` while the list only permits `catalog` and `billing::authorization`, revisit **responsibility direction**. Do not blindly add `notifications` just because the compiler allows it.

### 6.1. Valid Example: Dependency on Catalog's API

```java
package com.example.shop.orders.internal;

import com.example.shop.catalog.CatalogLookup;

class ProductPrecheck {

    private final CatalogLookup catalog;

    ProductPrecheck(CatalogLookup catalog) {
        this.catalog = catalog;
    }

    boolean accepts(String sku) {
        return catalog.exists(sku);
    }
}
```

This is an illustrative Java class internal to `orders` itself. Its code dependency targets `catalog`'s public API, matching `allowedDependencies = {"catalog", ...}`.

### 6.2. Invalid Example: Dependency on an Internal Implementation

```java
// ANTI-PATTERN: do not add this snippet to production code.
package com.example.shop.orders.internal;

import com.example.shop.catalog.internal.JdbcCatalogLookup;

class CoupledToCatalog {

    private final JdbcCatalogLookup jdbc;

    CoupledToCatalog(JdbcCatalogLookup jdbc) {
        this.jdbc = jdbc;
    }
}
```

The class above can compile when `JdbcCatalogLookup` is `public`. However, importing an internal implementation from another module breaks `catalog`'s ability to change privately, and Spring Modulith verification must catch it.

### 6.3. Invalid Example: Dependency on a Disallowed Module

```java
// ANTI-PATTERN: the orders module must not call notifications.
package com.example.shop.orders.internal;

import com.example.shop.notifications.NotificationDispatcher;

class CoupledToNotifications {

    private final NotificationDispatcher dispatcher;

    CoupledToNotifications(NotificationDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }
}
```

`NotificationDispatcher` is an assumed API type of the `notifications` module. **Even if it resides in the public base package**, the `orders → notifications` relationship remains forbidden under the declared contract.

A more suitable option is often for `orders` to publish an event and let `notifications` register a listener; however, transaction requirements and processing timing must be verified rather than applying events out of habit.

## 7. Allowed Dependencies Are Direct, Not Transitive Passes

Consider this graph:

```text
orders  ──>  catalog  ──>  pricing
  │
  └────>  billing::authorization
```

If `catalog` uses `pricing` as an implementation detail, `orders` is **not automatically allowed** to directly import `pricing`'s API just because `orders` may call `catalog`. The source module's `allowedDependencies` rule must still be evaluated for its own direct dependencies.

**Contracts apply per pair of modules.** "A may depend on B" does not automatically mean "A may depend on every module B uses."

Contrast this with `BootstrapMode.ALL_DEPENDENCIES`: that mode can bootstrap modules along the transitive dependency chain for integration tests. It **does not replace allowed-dependencies checks on direct code imports**.

| Concern | Responsibility |
| --- | --- |
| `orders` directly imports `catalog.CatalogLookup` | Check `orders → catalog` is allowed and public API |
| `catalog` imports `pricing.PricePolicy` | Check `catalog`'s dependency contract |
| `orders` directly imports `pricing.PricePolicy` | Needs its own contract if this relationship is genuinely required |
| `ALL_DEPENDENCIES` loads `pricing` in integration tests | Only affects runtime module scope; grants no architectural permission |

If many transitive shortcuts start appearing, check whether the intermediate module is missing a proper API or whether responsibilities need restructuring.

## 8. Allowed Dependency Contracts Forbid Dependency Cycles

Suppose `orders` calls `billing` to authorize payment. If `billing` calls back into `orders.OrderService`, we have a cycle:

```mermaid
flowchart LR
    O["orders"] -->|PaymentAuthorizer| B["billing"]
    B -->|OrderService| O
```

Even when both sides use Java-public interfaces, a dependency cycle between application modules generally violates modulith principles and is checked by `ApplicationModules.verify()`.

Do not use `@Lazy`, `ObjectProvider`, or circular constructor injection through interfaces just to let Spring start up. Those techniques alter bean instantiation timing but **do not eliminate bidirectional code dependencies**.

Redesign options may include:

- Assigning one module to orchestrate while the other exposes a pure API.
- Moving outcomes into a domain event published by the owning module for consumers to handle when eventual consistency fits.
- Creating an independent contract with a clear owner when multiple modules truly share a concept.
- Separating synchronous operations from asynchronous events based on business invariants, not merely to make the dependency graph green.

Do not use events as a "loophole" if payloads depend back on implementations or events are abused to pass internal entities around.

## 9. Real Use Case Code: Importing Only Allowed Dependencies

The `orders` module owns the event:

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(
    String orderId, String sku, long amountCents) {
}
```

Internal policy of `orders`:

```java
// src/main/java/com/example/shop/orders/internal/OrderPolicy.java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;

@Component
public class OrderPolicy {

    public void validate(
            String orderId, String sku, long amountCents) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "Order ID is required");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU is required");
        }
        if (amountCents <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive");
        }
    }
}
```

`orders`'s real service depends **only** on `catalog`'s API and the `billing::authorization` named interface:

```java
// src/main/java/com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.billing.api.PaymentAuthorizer;
import com.example.shop.catalog.CatalogLookup;
import com.example.shop.orders.internal.OrderPolicy;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final OrderPolicy policy;
    private final CatalogLookup catalog;
    private final PaymentAuthorizer billing;
    private final ApplicationEventPublisher events;

    public OrderService(
            OrderPolicy policy,
            CatalogLookup catalog,
            PaymentAuthorizer billing,
            ApplicationEventPublisher events) {
        this.policy = policy;
        this.catalog = catalog;
        this.billing = billing;
        this.events = events;
    }

    public String place(
            String orderId, String sku, long amountCents) {

        policy.validate(orderId, sku, amountCents);

        if (!catalog.exists(sku)) {
            throw new IllegalArgumentException(
                "Unknown SKU: " + sku);
        }

        if (!billing.authorize(orderId, amountCents)) {
            throw new IllegalStateException(
                "Payment authorization declined");
        }

        events.publishEvent(new OrderPlaced(
            orderId, sku, amountCents));

        return "PLACED:" + orderId;
    }
}
```

Module-level contract:

1. `orders` uses only `catalog.CatalogLookup` and `billing.api.PaymentAuthorizer` from external modules.
2. `orders.internal.OrderPolicy` belongs to `orders` itself, so it is not an external dependency.
3. On invalid input, neither `catalog` nor `billing` is called.
4. If the SKU does not exist, `billing` is not called and no event is published.
5. If payment is declined, `OrderPlaced` is not published.
6. On success, the exact event is published with the specified payload.

**Note:** the `RemotePaymentAuthorizer` implementation above is illustrative; this logic test does not verify real bank transactions, idempotency, or timeouts. If the production service involves transactions/migrations, separate integration tests are needed.

## 10. One Architecture Test Locks Rules into CI

With the Spring Boot application root:

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Create a JUnit test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void respectsAllowedModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check analyzes the application module model and enforces the rules supported by Spring Modulith, including:

- Modules cannot introduce dependencies outside the allowed list when `allowedDependencies` is declared.
- Cross-module access must respect exposed API/named interface surfaces.
- Invalid module dependency cycles under the model are disallowed.
- Additional architectural constraints integrated with `verify()` (if present in the project) are handled via the corresponding mechanism.

**There is no requirement to boot a Spring Boot `ApplicationContext` to run this test.** It needs no DataSource, PostgreSQL, Kafka, or HTTP server. Therefore it fits well as one of the earliest gates in CI.

### 10.1. Testing Across Change Sequences

When a developer adds `import com.example.shop.notifications.NotificationDispatcher` into `orders`, the architecture gate will catch the out-of-list dependency against the model. When a developer changes `OrderService` from `CatalogLookup` to `catalog.internal.JdbcCatalogLookup`, it will catch internal API access.

**Do not resolve violations by deleting architecture tests or adding every module to the allowed list.** Review the use case and behavioral ownership instead.

### 10.2. Very Important Limitations

`ApplicationModules.verify()` analyzes code relationships observable by the model; it is **not responsible for automatically proving**:

- String SQL in `JdbcTemplate` does not modify another module's tables.
- An HTTP client does not call an off-contract endpoint at runtime.
- Payment data is processed idempotently.
- Kafka event schemas stay compatible with older consumer versions.
- Transactions and listeners work properly.
- Business rules in `OrderService` return accurate results.

That is why module behavior tests and integration tests are also necessary. A green architecture test is **architectural evidence**, not certification that the entire system is correct.

## 11. Distinguishing `verify()` Errors from Module Test Startup Errors

Suppose `orders` declares `allowedDependencies = {"catalog", "billing::authorization"}`. You write an `@ApplicationModuleTest` in the `orders` package and hit:

```text
UnsatisfiedDependencyException:
  No qualifying bean of type
  'com.example.shop.catalog.CatalogLookup' available
```

This error **does not contradict** `ApplicationModules.verify()` passing.

- **Architecturally**, `orders` is allowed to depend on `catalog.CatalogLookup`.
- **At bootstrap**, `@ApplicationModuleTest` defaults to `STANDALONE`, which does not instantiate business implementations from the `catalog` module.
- **In Spring DI**, `OrderService`'s constructor requires a `CatalogLookup` bean to be created.

Remediation depends on the test's goal:

| Goal | Solution | What Is Verified |
| --- | --- | --- |
| Verify `orders` rules | Mock/fake `CatalogLookup` and `PaymentAuthorizer` | `OrderService` logic and events |
| Verify `orders` collaborating with real `catalog` implementation | `DIRECT_DEPENDENCIES` for direct dependencies, with required infrastructure | Cross-module wiring and behavior |
| Verify deep integration across multiple dependencies | Intentional broader integration mode/scope | Flow across selected modules |
| Block `orders` from importing `catalog.internal` | `ApplicationModules.verify()` | Code dependency boundaries |

`@ApplicationModuleTest` in `STANDALONE` **does not automatically disable all auto-configuration**; framework beans like `ApplicationEventPublisher` or `DataSource` may still appear per Spring Boot conditions. Therefore, do not infer module scope merely by counting total beans.

## 12. Module Behavior Tests Keep Real Behavior and Mock Boundaries Appropriately

With Spring Framework 6.2+ and compatible Spring Boot/Spring Modulith stacks, `@MockitoBean` can be used:

```java
// src/test/java/com/example/shop/orders/OrdersModuleContractTest.java
package com.example.shop.orders;

import com.example.shop.billing.api.PaymentAuthorizer;
import com.example.shop.catalog.CatalogLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest
class OrdersModuleContractTest {

    @Autowired
    OrderService orders;

    @MockitoBean
    CatalogLookup catalog;

    @MockitoBean
    PaymentAuthorizer billing;

    @Test
    void placesOrderThroughPermittedAPIs(
            PublishedEvents events) {

        given(catalog.exists("SKU-1"))
            .willReturn(true);
        given(billing.authorize("ORD-1", 12000))
            .willReturn(true);

        String result =
            orders.place("ORD-1", "SKU-1", 12000);

        assertThat(result).isEqualTo("PLACED:ORD-1");

        assertThat(events.ofType(OrderPlaced.class))
            .anySatisfy(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-1");
                assertThat(event.sku())
                    .isEqualTo("SKU-1");
                assertThat(event.amountCents())
                    .isEqualTo(12000);
            });
    }

    @Test
    void doesNotCallOutsideForInvalidInput(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.place("ORD-2", "", 12000))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(catalog, billing);
        assertThat(events.ofType(OrderPlaced.class))
            .isEmpty();
    }

    @Test
    void doesNotPublishAfterPaymentDeclined(
            PublishedEvents events) {

        given(catalog.exists("SKU-1"))
            .willReturn(true);
        given(billing.authorize("ORD-3", 12000))
            .willReturn(false);

        assertThatThrownBy(() ->
            orders.place("ORD-3", "SKU-1", 12000))
            .isInstanceOf(IllegalStateException.class);

        assertThat(events.ofType(OrderPlaced.class))
            .isEmpty();
    }
}
```

Key points:

1. `OrderService` and `OrderPolicy` of the `orders` module execute for real.
2. `@MockitoBean` supplies the two **external module** APIs as test doubles.
3. `PublishedEvents` confirms the event was published without requiring the `notifications` listener to be present.
4. Tests assert return values, exceptions, and side effects that **must not happen**.
5. `allowedDependencies` protects **code relationships**, while the assertions above protect use case **semantics**.

In projects on older Spring Boot versions, `@MockBean` may be used as appropriate for that version; this annotation was deprecated in Boot 3.4 in favor of Spring Framework 6.2+'s `@MockitoBean`. Do not mix incompatible mechanisms in the same test suite.

**Do not mock `OrderService` when it is the very subject under verification.** Mocking every service lets tests turn green without protecting business rules.

## 13. Testing Real Dependent Modules: `BootstrapMode` Differs from `allowedDependencies`

When you need to test real collaboration between `orders` and `catalog`, you can use:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealCollaboratorsTest {

    @Test
    void testsCrossModuleWiring() {
        // Requires real integration setup and assertions.
        // This is only a skeleton illustrating BootstrapMode.
    }
}
```

`DIRECT_DEPENDENCIES` selects the target module and the modules it directly depends on according to the model, completely distinct from `allowedDependencies` expressing what it is **permitted** to depend on. If `catalog`'s real implementation uses JDBC and `billing` uses an HTTP payment provider, the test may require a database, HTTP stubs, and extra configuration.

Three modes:

| `BootstrapMode` | Runtime Scope | Does Not Automatically Prove |
| --- | --- | --- |
| `STANDALONE` | Only the target module | Does not prove external modules work |
| `DIRECT_DEPENDENCIES` | Target module + direct dependencies | Does not automatically create DB/provider/network |
| `ALL_DEPENDENCIES` | Target module + direct/transitive dependencies | Does not mean every independent module is loaded |

**Do not loosen `allowedDependencies` merely to run an integration test.** If a new module is genuinely needed in the use case, make an architectural decision and update the rules; if only a bean is missing in a behavioral test, use an appropriate test double.

## 14. Event Contracts and Dependency Direction

The `orders` module publishes `OrderPlaced`. The `notifications` module can listen to the event:

```java
// src/main/java/com/example/shop/notifications/internal/OrderPlacedListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedListener {

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        // In real implementation: call NotificationPort,
        // update status, or emit notifications.
    }
}
```

The code dependency is `notifications → orders` because the consumer imports the event type owned by `orders`. The `orders` module **does not need** to know who `notifications` is in order to publish the event.

You may add `@ApplicationModule(allowedDependencies = "orders")` on `notifications`'s base package if you want to **explicitly constrain** the consumer to depend only on the source module's API. However, base this on `notifications`'s actual needs; do not copy this list when a module has other permitted dependencies.

### 14.1. Do Not Confuse Events with Contract Immunity

- If `OrderPlaced` sits in `orders.internal`, consumers import an internal type, violating API contracts.
- If `OrderPlaced`'s payload contains a `catalog.internal` entity, the event leaks another module's implementation.
- If a consumer processes the event by calling `orders.internal.OrderJpaRepository` directly, it breaks data ownership.
- If the event is externalized to Kafka, code dependencies must still be valid alongside schema/serialization/version compatibility for out-of-JVM consumers.

`PublishedEvents` tests that an event was published. A separate listener integration test verifies that the event **was processed** under proper transaction, async, and idempotency semantics. With `@ApplicationModuleListener`, consider transaction completion and assertion timing, potentially using Spring Modulith Test's `Scenario` to await conditions with a timeout.

Do not create `orders → notifications` solely to send an email synchronously if the designed responsibility is asynchronous event handling. Conversely, do not force every notification into an event when business requirements demand synchronous confirmation or different transaction semantics; contracts must follow requirements.

## 15. Data Ownership: Java Type Dependencies and SQL Access Are Different Things

Suppose `catalog` owns the `catalog_products` table and repository `CatalogJpaRepository` inside `catalog.internal`. `orders` only needs `CatalogLookup`.

Two distinct mistakes:

**Mistake 1 — importing the internal repository:**

```java
// ANTI-PATTERN:
import com.example.shop.catalog.internal.CatalogJpaRepository;
```

This is a direct Java dependency crossing boundaries and must be caught by `verify()`.

**Mistake 2 — string SQL accessing a table outside ownership:**

```java
// Illustrative ANTI-PATTERN:
jdbcTemplate.update(
    "UPDATE catalog_products SET price_cents = ? WHERE sku = ?",
    newPrice,
    sku);
```

A SQL string does not necessarily create a Java dependency relationship to a class in `catalog`. Thus `ApplicationModules.verify()` **is not guaranteed** to detect every data-ownership violation through dynamic SQL. Module ownership reviews, integration tests, schema/DB permissions, or additional inspection rules are needed if applied by the project.

### 15.1. If You Want to Prove Real JPA/SQL

A persistence integration test must keep the real repository, entities, and database in the test environment, such as PostgreSQL Testcontainers:

```java
// Illustrative skeleton; requires proper entity/repository/schema/fixtures.
@Testcontainers
@ApplicationModuleTest
class CatalogPersistenceTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {

        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void verifiesCatalogQuery() {
        // Call the real repository and assert data/queries.
    }
}
```

This condensed example intentionally omits package/imports and concrete assertions; it requires Testcontainers dependencies, PostgreSQL driver, a container runtime, migrations, and fixtures. This test targets **adapter/data contracts**, not replacing `ApplicationModules.verify()`.

If `orders` tests already mock `CatalogLookup`, that **does not** prove `catalog`'s JDBC implementation works. Splitting tests across the two modules keeps the quality gate fast and properly scoped.

## 16. An Allowed Dependency Can Still Cause Excessive Coupling

Declaring `"catalog"` only states that `orders` may depend on `catalog`'s API. However, if the `catalog` base package holds too many public types, `orders` can easily attach to unnecessary details.

Example initial base package:

```text
catalog/
├── CatalogLookup.java          // actually needed API
├── CatalogJpaRepository.java   // should not be exposed
├── CatalogEntity.java          // ORM detail
├── CatalogHttpClient.java      // adapter
└── CatalogScheduler.java       // internal job
```

Cleaner layout:

```text
catalog/
├── CatalogLookup.java
├── ProductSummary.java
├── internal/
│   └── CatalogLookupService.java
├── persistence/
│   ├── CatalogEntity.java
│   └── CatalogJpaRepository.java
└── integration/
    └── CatalogHttpClient.java
```

`allowedDependencies` carries much stronger meaning when **the target module's API surface is small, stable, and intentional**. If the API is overly broad, dependency permissions remain technically valid while reducing independence.

When multiple API groups are needed, consider named interfaces. For example, `catalog::pricing` exposes quoting contracts to `billing`, while `catalog::lookup` exposes product lookup. Declare them only after real consumers and use cases exist; avoid creating dozens of unnecessary named interfaces.

## 17. Anti-Pattern: Editing Rules Just to Clear Red Builds

A team sees `ApplicationModules.verify()` report that `orders` cannot depend on `notifications`. They edit:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog",
        "billing::authorization",
        "notifications"
    }
)
package com.example.shop.orders;
```

If added merely because `orders` calls `notifications.NotificationDispatcher` to send an email, that can signal a skewed design: dispatching notifications should be `notifications`'s responsibility while `orders` publishes an event when an order is accepted.

**Of course, not every dependency on `notifications` is wrong in every domain.** If business rules require synchronous delivery and `notifications` is an intentional API in the agreed architecture, that relationship can be allowed. Yet every expansion of the list requires a justified decision and matching tests, not just editing an annotation to make the pipeline green.

### Three Bad Fixes to Avoid

1. **Allow all dependencies:** permitting every module to bypass rules.
2. **Expose all internals:** adding `@NamedInterface` to implementation/repository packages instead of switching callers to the proper contract.
3. **Hide dependencies via reflection/service locators:** avoiding static imports so `verify()` cannot see them while retaining runtime coupling.

These shortcuts weaken contracts. When a dependency is truly needed, document the owner, API, rationale, and accompanying checks instead of seeking workarounds.

## 18. Limitations and Special Cases to Remember

### 18.1. A Cross-Module API Can Exist Without an Implementation Bean

The `CatalogLookup` interface is a public contract, yet it is not a Spring bean without an implementation or test override. `@ApplicationModuleTest` in `STANDALONE` may lack this bean. That is a bootstrap error matching the isolation goal, **not evidence of an `allowedDependencies` violation**.

### 18.2. `@ComponentScan` and `@Import` Do Not Grant Architectural Permission

If a test imports a configuration outside the module and adds a `catalog.internal` bean into the context, the bean's presence does not permit `orders`'s Java source to import internals. Separate DI outcomes from the dependency graph.

### 18.3. An Indirect Dependency Can Leak Through API Signatures

A public interface whose method returns `catalog.internal.CatalogRowEntity` forces consumers to bind to internal types. Do not inspect only imports in services: inspect parameters, return types, generic types, and event payloads. That is why contract DTOs should stay separate from entities/repositories.

### 18.4. Not Every Coupling Is Visible via Java Types

SQL strings, HTTP endpoint strings, Kafka topics, reflection, and runtime lookups do not necessarily create static module dependencies recognized by `verify()`. These must be guarded by reviews, API/contract tests, and dedicated integration tests.

### 18.5. Custom Module Detection May Exist

Spring Modulith supports customizing how application modules are detected. If a project does not follow the "one direct subpackage per module" rule, verify the actual **module ID** and named interfaces from the live model before writing `allowedDependencies` strings. Never copy values from an assumed package layout and treat them as correct.

### 18.6. Dependency Checks Do Not Replace Compile Errors or Behavioral Tests

Wrong Java visibility fails compilation; wrong architecture rules fail `verify()`; wrong bean/runtime wiring fails module tests; wrong business logic fails assertions. These are signals at **different layers** that can occur together.

## 19. Diagnosing Based on Error Messages

| Symptom | Likely Issue Category | Investigate First |
| --- | --- | --- |
| `ApplicationModules.verify()` reports disallowed dependency | Target module contract mismatch | `allowedDependencies`, owner, dependency direction |
| `verify()` reports internal access | Public/internal contract mismatch | Base package, named interface, implementation imports |
| `verify()` reports cycle | Bidirectional dependency | Analyze responsibilities and graph; do not use `@Lazy` to dodge |
| Java fails to compile due to package-private class | Java visibility error | Switch to public contract instead of widening internal visibility |
| `NoSuchBeanDefinitionException` for `CatalogLookup` | Missing runtime bean in module test | `BootstrapMode`, mocks/fakes, profiles |
| `BeanCreationException` for JDBC adapter | Bean selected but infrastructure failed | Driver, DataSource, schema, properties |
| Module test passes, event listener does not run | Mismatch between publication and consumption goals | Listener module scope, transactions/async, assertions |
| JPA test passes with mocked repository | Persistence never exercised | Keep real repository and test DB |
| Older Kafka consumer version fails deserialization | Event/schema contract changed | Serialization/schema compatibility tests |
| CI does not block new internal imports | Architecture gate missing or skipped | Test tasks and mandatory CI policy |

**Do not fix these errors using tools from a different layer.** For example, adding `@MockitoBean` does not solve an import violating `allowedDependencies`; conversely, loosening dependencies does not fix a wrong JDBC URL.

## 20. Refactoring Workflow When a New Dependency Appears

Suppose `orders` now needs pricing logic from `pricing`, whereas currently it may only use `catalog` and `billing::authorization`.

### Step 1 — Identify the Business Capability

Does `orders` need to **read current prices**, **compute custom pricing**, or **negotiate payment terms**? Do not rush to depend on the entire `pricing` module when only a narrow contract is needed.

### Step 2 — Pick the Right Owner

If pricing already belongs to `catalog`, adding a `CatalogPricing` API to `catalog` might avoid `orders` calling a third module. If `pricing` is the true owner, design a public API/named interface and matching contract.

### Step 3 — Evaluate Dependency Direction

Will `orders → pricing` form a cycle through `pricing → orders`? Can events or a split contract keep direction one-way? Loosening allowed dependencies must not introduce overlooked cycles.

### Step 4 — Intentionally Update Metadata

Only once the relationship is agreed upon, add `"pricing"` or `"pricing::quotes"` per the real module model into `orders`'s `allowedDependencies`. Do not expose every implementation package.

### Step 5 — Add Matching Tests

- Architecture: `ApplicationModules.verify()` must pass for valid relationships and fail for violations.
- Behavior: `orders` tests pricing rules using mocks/fakes of the pricing API when isolation is needed.
- Adapter: `pricing` tests real quote generation; verify currency, rounding, and error handling.
- Integration: a representative cross-module scenario verifies real collaboration and transactions where needed.
- CI: essential checks run automatically as required gates.

### Step 6 — Review Version/Consumer Impact

If the new API introduces DTOs or events, specify fields/units/error semantics. Especially with monetary values, never casually use `double` while ignoring precision/rounding contracts.

## 21. Case Study: Keeping `orders` from Calling Notifications Directly

**Requirement:** after an order is accepted, send a confirmation email.

**Coupled design:**

```java
// ANTI-PATTERN inside OrderService:
notificationDispatcher.sendOrderPlacedEmail(orderId);
```

`NotificationDispatcher` belongs to `notifications`; `orders` was only permitted to depend on `catalog` and `billing::authorization`. Adding a direct dependency forces `orders` to know email APIs and handle notification module failures.

**Event-driven design:**

```java
events.publishEvent(
    new OrderPlaced(orderId, sku, amountCents));
```

`orders` owns the event contract. `notifications` imports `orders.OrderPlaced` and implements its own listener. Verify by responsibility:

- `ApplicationModules.verify()`: `orders` has no code dependency on `notifications`.
- `OrdersModuleContractTest`: `OrderPlaced` is published after payment is authorized, and suppressed when declined.
- `NotificationsModuleTest`: real listener reacts to the event and invokes the notification port properly; test config picks the right module scope.
- Messaging/email integration: real adapter works with a broker or stub provider if required.

Make explicit decisions on eventual consistency. If business rules strictly require sending the email synchronously **before** returning success, async events may not satisfy that requirement. Architectural contracts must serve business behavior, not vice versa.

## 22. CI Quality Gates: Separating Three Evidence Groups

`SPRING_MODULITH_VERIFICATION_TESTING` emphasizes both keeping architecture sound **and** catching runtime regressions. You can use a matrix:

| Gate | Representative Tests | Catches |
| --- | --- | --- |
| **Compile & unit** | Java compilation, policy unit tests | Type/visibility errors and pure algorithmic bugs |
| **Architecture** | `ApplicationModules.of(ShopApplication.class).verify()` | Out-of-allowlist dependencies, internal access, cycles |
| **Module behavior** | `@ApplicationModuleTest` with mocks/fakes on external APIs | Service wiring, validation, event payloads |
| **Persistence** | JPA/JDBC + database tests | Queries, mappings, transactions, schemas/migrations |
| **Event consumer** | `@ApplicationModuleListener` integration tests | Unhandled listeners, transaction/async mismatches |
| **Messaging/HTTP** | Broker/client tests, `MockMvc`/HTTP integration | Topics, serialization, statuses, DTO contracts |
| **Selected cross-module** | Appropriate dependency mode + real fixtures | Wiring/integration of critical flows |

An architecture gate should run early because it is faster than integration suites requiring DBs/brokers. However, never skip persistence/event tests just because the dependency graph is green.

### 22.1. Pull Request Review Rules

- [ ] New dependencies have clear owners/module IDs and business rationale.
- [ ] When only one capability is needed, named interfaces were considered instead of exposing broad APIs.
- [ ] No imports of `*.internal.*` from other modules.
- [ ] No internal DTOs/entities leaked in public module signatures.
- [ ] No dependency cycles created between modules.
- [ ] `allowedDependencies` updates are justified, not merely added to silence test failures.
- [ ] `ApplicationModules.verify()` runs mandatorily and is never disabled.
- [ ] Module tests keep real logic of the target module and mock/fake APIs at proper boundaries.
- [ ] Integration tests exist when behavior depends on real data, event listeners, HTTP, or brokers.
- [ ] Significant API/event changes include compatibility and negative case tests.

### 22.2. Two Essential Questions

**"Is this dependency allowed?"** → answered by the module model and `ApplicationModules.verify()`.

**"Given valid dependencies, does the system behave properly?"** → answered by `@ApplicationModuleTest`, business assertions, and suitable integration tests.

One answer cannot substitute for the other.

## 23. Practice Exercise: Spotting Bad Dependencies

Given the current contracts:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"catalog", "billing::authorization"}
)
package com.example.shop.orders;
```

`billing.api` is marked `@NamedInterface("authorization")`; `catalog.CatalogLookup` is an API in the base package; `notifications` consumes `orders.OrderPlaced`.

Classify each case:

| Scenario | Verdict Under Example Architecture |
| --- | --- |
| `orders` injects `catalog.CatalogLookup` | Valid when using the public API |
| `orders` injects `catalog.internal.JdbcCatalogLookup` | Invalid: uses internal |
| `orders` injects `billing.api.PaymentAuthorizer` | Valid: `billing::authorization` is allowed |
| `orders` injects `billing.internal.RemotePaymentAuthorizer` | Invalid: internal implementation |
| `orders` calls `notifications.NotificationDispatcher` | Invalid under the current allowed list |
| `notifications` imports `orders.OrderPlaced` | Potentially valid if public API and permitted by `notifications` contract |
| `orders` calls `pricing.PriceCalculator` because `catalog` uses `pricing` | Not automatically valid: direct dependencies require separate approval |
| `STANDALONE` test needs to mock `CatalogLookup` | Fully compatible with valid architecture |
| `ALL_DEPENDENCIES` loads extra modules in a test | Not an act of granting architectural permission |

### Reasoning Questions

1. If `billing.api` lacks `@NamedInterface` and exists only as an ordinary subpackage, what happens to the `billing::authorization` contract?
2. If a developer moves `PaymentAuthorizer` into `billing.internal` and updates callers to import from there, which check should fail?
3. If `orders` is allowed `catalog` yet holds a direct dependency on `notifications`, should you look for the cause in Spring component scanning?
4. If `OrderService` uses reflection to invoke an internal class of another module, why might architecture tests fall short?
5. If a service is architecturally valid yet its constructor lacks a `CatalogLookup` bean in `STANDALONE`, how should you resolve it based on test goals?

**Suggested answers:** (1) the referenced named interface must exist in the model; proper declaration/exposure is required; (2) architecture verification, plus compilation if visibility prevents it; (3) no, that is a forbidden code relationship; (4) runtime lookup does not necessarily reveal static type dependencies; (5) mock/fake when testing `orders` logic or bootstrap real dependencies when testing cross-module collaboration.

## 24. Self-Check Questions

1. What **does** `allowedDependencies` restrict, and what does it not do?
2. Why does `"catalog"` not mean `orders` can use `catalog.internal.CatalogJpaRepository`?
3. How does `"billing::authorization"` differ from `"billing"`?
4. Does the named interface name come from the folder name or from this lesson's `@NamedInterface` declaration?
5. Is a `public` interface inside an internal subpackage automatically a module API?
6. If `orders` depends on `catalog` and `catalog` depends on `pricing`, is `orders` automatically allowed to import `pricing`?
7. Which test should run to verify `allowedDependencies` and dependency cycles?
8. Why can an `@ApplicationModuleTest` in `STANDALONE` mode miss a bean from an allowed dependency module?
9. When is `DIRECT_DEPENDENCIES` a better choice than `@MockitoBean`?
10. Does `PublishedEvents` prove that `notifications`'s consumer processed the event?
11. If `orders` uses string SQL to modify a `catalog` table, is `verify()` guaranteed to detect it?
12. Does `@Lazy` architecturally fix a circular code dependency between modules?
13. Should every module be added to the allowed list just to make the architecture gate green?
14. When changing `billing`'s API, what tests are needed beyond `verify()`?
15. Why can valid architecture still fail in CI because of PostgreSQL or Kafka?

**Suggested answers:** (1) constrains module dependencies in source code, does not register beans; (2) API exposure/internal boundaries must still be respected; (3) the second form specifies a particular named interface of the module; (4) the exposure annotation, named `authorization` in the example; (5) no; (6) no, direct dependencies must be evaluated individually; (7) `ApplicationModules.of(ShopApplication.class).verify()`; (8) external module implementations are not automatically bootstrapped; (9) when verifying real implementations of direct dependencies; (10) no, publication differs from consumption; (11) not guaranteed, SQL strings do not always create type dependencies; (12) no, it only affects wiring/runtime; (13) no, a design decision is required; (14) module behavior, adapter/consumer integration, and compatibility tests; (15) because runtime infrastructure is distinct from architectural constraints.

## 25. Checklist Before Merging a New Dependency

- [ ] **Source module**, **target module**, and dependency direction are identified.
- [ ] Imported types belong to a default API or exposed named interface, not internal.
- [ ] `allowedDependencies` strings use the **exact module/named interface names** from the real model.
- [ ] The change is justified by business need, not merely a test failure.
- [ ] No module dependency cycles are introduced.
- [ ] No entities/repositories/implementations are leaked through public method signatures or event payloads.
- [ ] Keeping the contract narrow was evaluated instead of depending on the whole module.
- [ ] `ApplicationModules.verify()` runs in CI and blocks architectural violations.
- [ ] `@ApplicationModuleTest` uses real beans of the target module under test and mocks/fakes external collaborators appropriately.
- [ ] Integration tests use real adapters/infrastructure when verifying SQL, HTTP, or messaging.
- [ ] Events have publication conditions, payloads, and consumer semantics verified.
- [ ] Test data, transactions, Testcontainers lifecycles, and async completion timing are controlled.
- [ ] Dependencies, component scans, or `BootstrapMode` are not widened just to mask an error at another layer.

**Remember:** an **allowed dependency** is a verifiable architectural commitment, not a request for Spring to instantiate beans. Use `@ApplicationModule(allowedDependencies = ...)` to express dependency direction, `@NamedInterface` to intentionally expose sub-APIs, and `ApplicationModules.verify()` to block violations. Then use `@ApplicationModuleTest` and event, JPA, and HTTP/messaging integration tests to prove that dependencies **valid on paper** also **behave properly** at runtime.
