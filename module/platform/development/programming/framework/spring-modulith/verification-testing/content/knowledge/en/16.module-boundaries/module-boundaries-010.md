# Test Packages and Main Packages

In Java, a class placed in `src/test/java/com/acme/shop/orders/internal` can declare the exact same `package com.acme.shop.orders.internal;` as a production class in `src/main/java/com/acme/shop/orders/internal`. The two files live in **different source sets**, yet on a standard Java classpath they belong to **the same Java package**: tests can exercise a package-private class owned by that module without changing the implementation to `public`.

Conversely, placing an `@ApplicationModuleTest` in a `com.acme.shop.testing` package outside any business module can prevent tooling from identifying which application module to bootstrap, or cause it to test an unintended Spring context. **Test directory paths, Java package declarations, Spring Modulith boundaries, and Spring TestContext scope must be kept distinct.**

In **SPRING_MODULITH_VERIFICATION_TESTING**, we practice verifying Spring Boot architectural boundaries using `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event, database, and integration tests, plus a **CI quality gate** to stop invalid dependencies and regressions. This lesson belongs to the **Module boundaries** chapter and explains how to structure test and main packages so those checks carry their intended meaning.

**Key takeaway:** You can use **the same Java package name** for the owning module's tests to exercise package-private implementations. However, **test sources are not production sources**, and a test being able to access a class **grants no permission** for other application modules to depend on that internal class.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **directory path**, **`package` declaration**, **Java source set**, **application module**, and **Spring test context**.
2. Explain why `src/test/java` and `src/main/java` can hold classes in **the same Java package** while having separate build lifecycles.
3. Place module integration tests in the right package so `@ApplicationModuleTest` detects the target module accurately.
4. Place unit tests in the same `internal` package as an implementation when accessing **package-private** classes or constructors.
5. Avoid making implementations `public` solely so tests or classes in other modules can import them.
6. Place `@ApplicationModule` and `@NamedInterface` metadata strictly on **production packages**.
7. Use `ApplicationModules.verify()` to protect the **production module graph** and recognize limits when rules are also desired for test sources.
8. Supply test collaborators with `@MockitoBean` or `@TestConfiguration` in the right source set and test context.
9. Separate producer, consumer, database, and transaction tests into targeted layers of evidence.
10. Establish package layout conventions and CI checks preventing fixtures from leaking into production or tests from misusing another module's internal APIs.

## 2. Five Distinct Concepts Often Lumped Together

| Concept | Example | Practical Meaning |
|---|---|---|
| **Source set** | `src/main/java`, `src/test/java` | Compiled code and classpath by build purpose |
| **Java package** | `com.acme.shop.orders.internal` | Java namespace and package-private access scope |
| **Application module** | `orders` detected by Spring Modulith | Architectural boundary, public/internal API, and dependency rules |
| **Spring bean graph** | `OrderPlacement` injects `ProductLookup` | Beans instantiated inside an ApplicationContext |
| **Test context** | `@ApplicationModuleTest` for `orders` | Beans/configs loaded for a specific test |

A class can sit in the **test source set** and share **the same Java package** as production while remaining absent from production artifacts. A class in `orders.internal` can be Java `public` while still being an **internal application-module API**. A test that boots `ApplicationContext` cleanly can still fail to prove sound module architecture.

### 2.1. Side-by-Side Comparison

```text
A. src/main/java/com/acme/shop/orders/internal/DefaultPlaceOrder.java
   package com.acme.shop.orders.internal;

B. src/test/java/com/acme/shop/orders/internal/DefaultPlaceOrderUnitTests.java
   package com.acme.shop.orders.internal;

C. src/test/java/com/acme/shop/orders/OrdersModuleTests.java
   package com.acme.shop.orders;

D. src/test/java/com/acme/shop/testing/OrdersModuleTests.java
   package com.acme.shop.testing;
```

- A and B share **the same Java package**, even across different source sets.
- C lives in **orders's module root package**, suited for testing via public APIs.
- D lives in a shared testing package; do not assume `@ApplicationModuleTest` will pick `orders` from the class name.
- A and B do not automatically create a public API for `shipping`.

## 3. Java Reads Packages from the Package Declaration, Not Directly from Folder Names

Java determines a compilation unit's package from its declaration line:

```java
package com.acme.shop.orders.internal;
```

The `com/acme/shop/orders/internal` directory layout is an **important build-tooling and IDE convention**, yet in Java language semantics the `package` declaration defines the package. Build tools can discover and compile mismatched paths unpredictably, so **always keep directories and declarations aligned** for maintainability and reliable tool detection.

### 3.1. Similarly Named Packages Are Not Parent–Child for Access Control

```text
com.acme.shop.orders
com.acme.shop.orders.internal
```

These are **two separate Java packages**. Package-private members in `orders.internal` cannot be accessed directly from classes in `orders`.

Example:

```java
package com.acme.shop.orders.internal;

class DefaultPlaceOrder {
    DefaultPlaceOrder() {}
}
```

A test in `com.acme.shop.orders` cannot call `new DefaultPlaceOrder()` when the class is package-private. A test under `com.acme.shop.orders.internal` can do so under standard classpath compilation.

### 3.2. Why Not Fix This with public?

Making `DefaultPlaceOrder` `public` solely so a root-package test can call its constructor will:

- Enlarge the surface other code **can import at the Java level**.
- Increase the likelihood that other modules couple to the implementation.
- Bind tests to a concrete class instead of the `OrderPlacement` contract.
- Leave unsolved the module boundary question `ApplicationModules.verify()` checks.

Better path: **module tests inject the public interface**, while **implementation unit tests sit in the same internal package**.

### 3.3. Caution with Java Module System Projects

In standard Maven/Gradle classpath builds, test classes and main classes compile and load so same-package tests can access package-private members. With **JPMS named modules** or custom builds, readability, module patching, and split-package rules can affect visibility. When a project uses `module-info.java`, verify your test compiler/runtime setup explicitly rather than assuming unnamed-module classpath behavior.

## 4. main and test Source Sets: Same Package, Different Purpose

A typical Spring Boot layout:

```text
project/
├── src/
│   ├── main/
│   │   ├── java/com/acme/shop/...
│   │   └── resources/...
│   └── test/
│       ├── java/com/acme/shop/...
│       └── resources/...
├── pom.xml           # if using Maven
└── build.gradle      # or if using Gradle
```

In most setups:

- **Main compile:** compiles production sources and compile-scope dependencies.
- **Test compile:** compiles test sources with main classes and test libraries on the classpath.
- **Production packaging:** packages main classes/resources with runtime dependencies.
- **Test execution:** runs test classes on the test runtime classpath.

Details still depend on build configuration. If a project customizes source sets, never assume fixtures are excluded from artifacts; **inspect actual build outputs**.

### 4.1. Visualizing the Right Relationship

```mermaid
flowchart TD
    Main["src/main/java"] --> Prod["Production classes"]
    Test["src/test/java"] --> Prod
    Test --> Fixtures["Test-only helpers"]
    Prod -. "Must not depend" .-> Fixtures
    Package["Java package name"] -. "Can match" .-> Main
    Package -. "Can match" .-> Test
```

`test → production` is normal. **`production → test-only helper`** signals a configuration or design mistake.

### 4.2. Never Duplicate the Same Fully Qualified Name in main and test

Having two sources:

```text
src/main/java/com/acme/shop/orders/OrderPlacement.java
src/test/java/com/acme/shop/orders/OrderPlacement.java
```

both declaring `package com.acme.shop.orders; public interface OrderPlacement` creates a **duplicate fully qualified name**. Depending on tooling and classpath ordering, the test class can shadow the production class, causing confusing compile or runtime errors. **Never** use duplicate FQCNs to "replace" a production type during testing.

To swap an implementation in a Spring context, use **interface-based mock/fake beans** or supported configuration overrides, never class-name shadowing.

### 4.3. Never Put Tests in the Default Package

Avoid classes without a `package` declaration. Spring Boot and Spring Modulith rely heavily on root packages for component scanning and application module detection. Tests in the default package can trigger surprising scan/discovery behavior and obscure module resolution.

## 5. How Does Spring Modulith Detect Modules by Package?

With default organization, direct subpackages of the package containing `@SpringBootApplication` are candidate application modules.

Example:

```text
com.acme.shop                   # root
├── ShopApplication.java
├── catalog                     # catalog application module
│   ├── ProductLookup.java      # default public API
│   └── internal                # implementation package
├── orders                      # orders application module
│   ├── OrderPlacement.java     # default public API
│   ├── events                  # named interface, if exposed
│   └── internal                # implementation
└── fulfillment                 # fulfillment application module
    ├── ReceiptQuery.java
    └── internal
```

If the project uses `@Modulithic`, custom module detection strategies, or custom metadata, the module list may differ. **Do not guess from folder names alone**; inspect the model Spring Modulith actually builds.

### 5.1. Java public Types Differ from an Application Module's Public API

```java
package com.acme.shop.catalog.internal;

public class JdbcProductAdapter {
    // Public in Java, yet still inside catalog's internal package.
}
```

This class is not automatically `catalog`'s public API merely because of the `public` modifier. In the default module model, `catalog.ProductLookup` in the root package is the contract for other modules, while `catalog.internal` is implementation.

### 5.2. Tests in the Same internal Package Grant No Rights to Other Modules

`DefaultPlaceOrderUnitTests` sits in the Java package `orders.internal` to test the implementation. That **does not** mean production `fulfillment` may import `orders.internal.DefaultPlaceOrder`.

Java access rules and Spring Modulith architectural rules govern different questions; unit-testing convenience must be judged inside the owning module's context.

## 6. Running Example: catalog → orders and fulfillment → orders::events

Let us use a retail application:

- `catalog` exposes `ProductLookup` to check product IDs.
- `orders` exposes `OrderPlacement`, uses `ProductLookup`, and publishes `OrderAccepted`.
- `fulfillment` receives `OrderAccepted` to update a demo projection.
- An internal test checks orders's implementation directly, while module tests verify via **public APIs**.

### 6.1. Main and Test File Layout

```text
src/main/java/com/acme/shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java
│   └── internal
│       └── SampleCatalogAdapter.java
├── orders
│   ├── package-info.java
│   ├── OrderPlacement.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderAccepted.java
│   └── internal
│       └── DefaultOrderPlacement.java
└── fulfillment
    ├── package-info.java
    ├── ReceiptQuery.java
    └── internal
        ├── ReceiptProjection.java
        └── OnOrderAccepted.java

src/test/java/com/acme/shop
├── ModuleArchitectureTests.java
├── orders
│   ├── OrdersModuleTests.java
│   ├── OrdersWithFakeCatalogTests.java
│   ├── OrderTestInputs.java
│   └── internal
│       └── DefaultOrderPlacementUnitTests.java
├── fulfillment
│   ├── FulfillmentModuleTests.java
│   └── AcceptedOrderSamples.java
└── testing
    └── TestSourceBoundaryRules.java   # if dedicated test-source rules are needed
```

Only files needed for the demonstrated snippets are shown; `SampleCatalogAdapter` is a sample implementation for the demo app, **not a test fixture meant for real production**. Real production deployments require real adapters meeting system requirements.

### 6.2. Production Dependency Graph

```mermaid
flowchart LR
    Orders["orders"] -->|"ProductLookup"| Catalog["catalog"]
    Fulfillment["fulfillment"] -->|"OrderAccepted"| Events["orders::events"]
```

**Read arrows as module holding type reference → module owning type.** At runtime, orders publishes events toward fulfillment, yet fulfillment is the side importing `orders.events.OrderAccepted`. Do not invert dependency direction by looking at runtime data flow.

## 7. Bootstrapping the Spring Boot Application in the Root Package

File `src/main/java/com/acme/shop/ShopApplication.java`:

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

Placing the application in the root package lets standard component scanning cover `catalog`, `orders`, and `fulfillment`, and provides a clear starting point for `ApplicationModules.of(ShopApplication.class)`.

If a test sits in a package outside `ShopApplication`'s package tree or lacks boot configuration, Spring Boot test configuration lookup may fail to locate the expected root. With `@ApplicationModuleTest`, test class location also affects which module is inferred for bootstrapping.

**Never add an extra `@SpringBootApplication` inside `src/test` to mask package placement issues** if doing so alters module scope or component scanning. When custom bootstrap configuration is needed, declare it explicitly and document the test goal.

## 8. Public APIs and Production Implementations

File `catalog/ProductLookup.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

File `orders/OrderPlacement.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface OrderPlacement {
    UUID place(UUID productId, int quantity);
}
```

File `orders/events/OrderAccepted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderAccepted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

### 8.1. package-info.java Metadata on the Main Side

File `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

File `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `fulfillment/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.fulfillment;
```

These annotations describe **production architecture**. Never copy a conflicting `package-info.java` into `src/test/java` to "change rules in tests": doing so creates unpredictable models and diverges tests from production.

### 8.2. allowedDependencies Does Not Permit Every Type in the Target Module

`orders` is allowed to depend on `catalog`, yet that does not allow importing `catalog.internal.SampleCatalogAdapter`.

`fulfillment` is allowed to use `orders::events`, yet cannot thereby access `orders.internal.DefaultOrderPlacement` or orders's repository.

Named interfaces determine **which target API surface is exposed**; `allowedDependencies` determines **which interfaces the source module may use**. Valid edges must obey all relevant rules and form no module cycles.

## 9. Production Implementation in an internal Package

File `orders/internal/DefaultOrderPlacement.java`:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.OrderPlacement;
import com.acme.shop.orders.events.OrderAccepted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderPlacement implements OrderPlacement {

    private final ProductLookup products;
    private final ApplicationEventPublisher events;

    DefaultOrderPlacement(
            ProductLookup products,
            ApplicationEventPublisher events) {
        this.products = products;
        this.events = events;
    }

    @Override
    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order input");
        }

        if (!products.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        UUID orderId = UUID.randomUUID();

        events.publishEvent(new OrderAccepted(
            orderId, productId, quantity
        ));

        return orderId;
    }
}
```

Key points:

- `DefaultOrderPlacement` is **package-private**, not a public Java API.
- It implements public `OrderPlacement` owned by **the orders module itself**.
- It calls public `catalog.ProductLookup`, not catalog's implementation.
- `ApplicationEventPublisher` is a Spring API, creating no Java dependency from orders to fulfillment.
- Spring instantiates the package-private `@Service` via normal component scanning.

This is an **illustrative application**: there is no persistence repository and no transaction. `OrderAccepted` is merely the demo contract name for valid inputs where catalog reports the product exists; it does **not** prove an order committed or stock was reserved. Real projects must refine event names/semantics if "accepted" implies further business guarantees.

### 9.1. Demo Implementation of catalog

So the demo app has a `ProductLookup` bean when booting the full context, it can provide a simple adapter:

```java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.ProductLookup;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class SampleCatalogAdapter implements ProductLookup {

    private static final UUID SAMPLE_PRODUCT = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Override
    public boolean exists(UUID productId) {
        return SAMPLE_PRODUCT.equals(productId);
    }
}
```

This is a **sample adapter for the demo application**, not a production persistence solution. In real projects, catalog may use repositories/databases and needs dedicated integration tests.

The `STANDALONE` `@ApplicationModuleTest` for orders below mocks the public API, so it does not load `SampleCatalogAdapter`. A collaboration test with `DIRECT_DEPENDENCIES` can load catalog's real bean depending on the test goal.

## 10. Placement of the Three Primary Test Groups

Starting from an `orders` module, there are three typical groups:

| Group | Test Java Package | How It Accesses Production | Goal |
|---|---|---|---|
| Public module contract | `com.acme.shop.orders` | Injects `OrderPlacement` | Behavior with Spring module TestContext |
| Internal unit test | `com.acme.shop.orders.internal` | Package-private `DefaultOrderPlacement` constructor | Internal algorithm/branches, no Spring needed |
| Whole-app architecture | `com.acme.shop` | `ApplicationModules.of(ShopApplication.class)` | Module graph, APIs, allowed dependencies |

This does not mean **every JUnit test in a project** is forced into exactly these three packages. Yet it sets clear conventions:

- Tests close to APIs reflect **contracts**.
- Tests close to implementations intentionally check **internal details**.
- Architecture tests in the root package **analyze all application modules**.

### 10.1. Why Not Put All Tests in One tests Package?

A shared `com.acme.shop.tests` package may look tidy visually, yet:

- It hides which module a test belongs to.
- It can prevent `@ApplicationModuleTest` from inferring the intended module.
- It encourages global base test classes and overly broad shared mocks.
- When governing test-source dependencies, assigning fixture ownership becomes difficult.

Shared test infrastructure can still live in `com.acme.shop.testing`, while **module tests belong under their respective module packages**.

## 11. Unit Tests Sharing the Package of an Internal Class

File `src/test/java/com/acme/shop/orders/internal/DefaultOrderPlacementUnitTests.java`:

```java
package com.acme.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderAccepted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.context.ApplicationEventPublisher;

class DefaultOrderPlacementUnitTests {

    @Test
    void createsEventForKnownProduct() {
        ProductLookup products = mock(ProductLookup.class);
        ApplicationEventPublisher publisher =
            mock(ApplicationEventPublisher.class);

        UUID productId = UUID.randomUUID();
        when(products.exists(productId)).thenReturn(true);

        // Test shares the Java package of the implementation.
        DefaultOrderPlacement subject =
            new DefaultOrderPlacement(products, publisher);

        UUID orderId = subject.place(productId, 2);

        ArgumentCaptor<OrderAccepted> captor =
            ArgumentCaptor.forClass(OrderAccepted.class);

        verify(publisher).publishEvent(captor.capture());

        OrderAccepted event = captor.getValue();
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.productId()).isEqualTo(productId);
        assertThat(event.quantity()).isEqualTo(2);
    }

    @Test
    void rejectsInvalidQuantityBeforeCatalogCall() {
        ProductLookup products = mock(ProductLookup.class);
        ApplicationEventPublisher publisher =
            mock(ApplicationEventPublisher.class);

        DefaultOrderPlacement subject =
            new DefaultOrderPlacement(products, publisher);

        assertThatThrownBy(() ->
            subject.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(products, publisher);
    }
}
```

### 11.1. Evidence Gathered

- Can invoke the package-private constructor **without altering production visibility**.
- Tests logic branches directly, quickly, without starting a Spring context.
- Mockito `verify(publisher).publishEvent(...)` proves only that **the mock method was called** with the expected event.

### 11.2. What Unit Tests Do Not Prove

- Spring `@Service` was scanned and wired properly.
- Events actually dispatched via the real `ApplicationEventPublisher`.
- Consumers received the event.
- Databases/transactions committed.
- All module dependencies are valid.

That is why separate module tests and architecture tests are needed. Never call a unit test "module integration" merely because it sits inside a module package.

## 12. @ApplicationModuleTest Belongs in the Matching Module Package

File `src/test/java/com/acme/shop/orders/OrdersModuleTests.java` declares:

```java
package com.acme.shop.orders;
```

Using `@ApplicationModuleTest` bootstraps **the application module tied to the test's package** according to Spring Modulith Test's module-resolution mechanism. Placing tests in **the module's root package** is therefore clear and least error-prone.

If placed under `com.acme.shop.testing` or outside recognized modules, never assume naming a class `OrdersModuleTests` makes the framework pick orders automatically. Put tests in the right module namespace or use explicit bootstrap configuration supported by your framework version.

### 12.1. Module Test via Public Interface with a Spring Mock Bean

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderAccepted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired OrderPlacement orders;

    @MockitoBean ProductLookup products;

    @Test
    void publishesOrderAccepted(PublishedEvents events) {
        UUID productId = UUID.randomUUID();
        when(products.exists(productId)).thenReturn(true);

        UUID orderId = orders.place(productId, 2);

        assertThat(events.ofType(OrderAccepted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });

        verify(products).exists(productId);
    }

    @Test
    void missingProductIsRejectedWithoutEvent(
            PublishedEvents events) {
        UUID productId = UUID.randomUUID();
        when(products.exists(productId)).thenReturn(false);

        assertThatThrownBy(() ->
            orders.place(productId, 2)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Unknown product");

        assertThat(events.ofType(OrderAccepted.class)).isEmpty();
        verify(products).exists(productId);
    }

    @Test
    void invalidQuantitySkipsCatalogAndEvent(
            PublishedEvents events) {
        assertThatThrownBy(() ->
            orders.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order input");

        verifyNoInteractions(products);
        assertThat(events.ofType(OrderAccepted.class)).isEmpty();
    }
}
```

The test uses:

- `@Autowired OrderPlacement`: **orders's public API**.
- `@MockitoBean ProductLookup`: public collaborator from **catalog**, another module.
- Orders's real package-private bean `DefaultOrderPlacement`, managed by Spring.
- `PublishedEvents` to observe type, count, and payload of events emitted in the test context.
- Negative tests ensuring failure paths emit **no** events.

### 12.2. @MockitoBean and @Mock Differ

`@MockitoBean` belongs to Spring TestContext (Spring Framework 6.2+) and creates/overrides **beans in the Spring context**. On older Spring Boot versions, projects may use Spring Boot Test's `@MockBean`. Pick the annotation matching your dependency version; never mix both on the same bean.

`@Mock` is a plain Mockito object; it **does not automatically register** a Spring bean. When `DefaultOrderPlacement` needs `ProductLookup` during `@ApplicationModuleTest`, a plain `@Mock ProductLookup` will not satisfy constructor injection unless registered through other configuration.

### 12.3. Why Is PublishedEvents Better Than Mocking the Publisher Alone?

When the goal is proving events are published in Spring TestContext, keep the real `ApplicationEventPublisher` and use `PublishedEvents`. Mocking the publisher proves only mock calls—fine for unit tests, not equivalent to module event tests.

### 12.4. Scope Caveat

`STANDALONE` normally omits beans from catalog and fulfillment. When another module has no bean in the context, that may be an **intentional consequence of bootstrap mode**, not automatically a production dependency bug.

## 13. Can @ApplicationModuleTest Live Under orders.internal?

In Java packages, a test in `orders.internal` still sits under orders's namespace branch. However, which module Spring Modulith Test selects **depends on the module model and how the framework infers modules from test classes**. Placing the class directly in the module root package `orders` clarifies intent and reduces confusion between "module-level tests" and "implementation tests."

Practical guidelines:

- **Class-specific unit tests:** `orders.internal.DefaultOrderPlacementUnitTests`, direct constructor, no `@ApplicationModuleTest` needed.
- **Module behavioral tests:** `orders.OrdersModuleTests`, injecting public `OrderPlacement`.
- **Cross-module integration tests:** entry-point/use-case owner's package with explicit bootstrap mode; add system tests separately when needed.
- **Architecture tests:** application root package, using `ApplicationModules`.

If a project customizes module detection or uses nested modules, verify how `@ApplicationModuleTest` resolves modules on that version and log the expected test scope.

## 14. @ApplicationModuleTest and the Three Bootstrap Modes

Putting tests in the right package is only part of the picture; **`mode`** selects which modules load.

| Mode | Expected Scope | When Suitable |
|---|---|---|
| `STANDALONE` (default) | Module under test | Logic, public APIs, published events of one module |
| `DIRECT_DEPENDENCIES` | Module and direct dependencies | Testing collaboration with real beans from adjacent modules |
| `ALL_DEPENDENCIES` | Module and transitive dependencies | Testing multi-tier paths needing real beans |

Example:

```java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersWithCatalogTests {
    // Test needs real catalog implementation and matching fixtures/infra.
}
```

In `orders → catalog`, `DIRECT_DEPENDENCIES` loads catalog's `SampleCatalogAdapter` bean. It fits when the test targets **wiring between the two modules**, unlike `STANDALONE` tests mocking `ProductLookup`.

### 14.1. Choosing a Mode Does Not Change Production Structure

An orders class importing `catalog.internal.SampleCatalogAdapter` violates module API boundaries even if a test runs in `ALL_DEPENDENCIES` and Spring constructs every bean. **Runtime test scope grants no new dependency permissions.**

Always run `ApplicationModules.verify()` independently of bootstrap modes.

### 14.2. Reverse-Direction Consumers Are Not Loaded Automatically

`fulfillment` depends on `orders::events`; orders does not depend on fulfillment. Hence never expect orders's `ALL_DEPENDENCIES` to load every event consumer. To test fulfillment listeners, write a **fulfillment module test** or an integration/system test intentionally loading both.

## 15. @TestConfiguration in src/test Instead of Fake Beans in main

Sometimes Mockito mocks feel awkward when a test wants a small fake with readable behavior. Use `@TestConfiguration` and `@Import` in test sources:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderAccepted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrdersWithFakeCatalogTests.FakeCatalogConfig.class)
class OrdersWithFakeCatalogTests {

    private static final UUID KNOWN = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Autowired OrderPlacement orders;

    @Test
    void usesOnlyTestConfiguration(PublishedEvents events) {
        UUID orderId = orders.place(KNOWN, 2);

        assertThat(events.ofType(OrderAccepted.class))
            .singleElement()
            .satisfies(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class FakeCatalogConfig {

        @Bean
        ProductLookup productLookup() {
            return KNOWN::equals;
        }
    }
}
```

Traits:

- Fake lives strictly in `src/test`; not a production component.
- `@Import` makes active test configuration explicit.
- Fake implements **public contract `ProductLookup`**, importing no catalog implementation.
- In a `STANDALONE` context, ensure no competing `ProductLookup` bean causes ambiguity.
- Never declare `@MockitoBean ProductLookup` and a fake `@Bean ProductLookup` simultaneously unless intentionally overriding.

### 15.1. Spring Context Cache and Test State

Beans created by `@TestConfiguration` follow Spring TestContext lifecycle rather than recreating per **test method**. If a fake holds mutable state, tests sharing a cached context can interfere with each other.

Prefer immutable fakes and factories generating fresh IDs. When mutable fakes are unavoidable, verify explicit setup/reset/cleanup without relying on JUnit method ordering.

### 15.2. Never Add a Separate @SpringBootApplication in src/test for "Easier Scanning"

An unintentional extra boot configuration can:

- Alter component scanning.
- Pull out-of-scope fakes/mocks into tests.
- Confuse Spring Boot's root configuration lookup.
- Strip module tests of isolation.
- Mask missing production dependencies.

Keep test-specific configurations narrow and explicitly imported, avoiding turning `src/test` into an uncontrolled shadow application.

## 16. Same-Package Test Helpers: Within What Scope Are They Good?

A helper dedicated to orders tests can reside in:

```text
src/test/java/com/acme/shop/orders/OrderTestInputs.java
```

and declare:

```java
package com.acme.shop.orders;

import java.util.UUID;

final class OrderTestInputs {

    private OrderTestInputs() {}

    static UUID newProduct() {
        return UUID.randomUUID();
    }

    static int validQuantity() {
        return 2;
    }
}
```

This helper:

- Is package-private, readable, and clearly owned.
- Is not a Spring bean.
- Depends on neither catalog internal nor fulfillment internal.
- Gives tests valid data without exposing a shared API.

A unit test in `orders.internal` trying to use a package-private helper in `orders` will not see it, because **their Java packages differ**. Inline simple inputs or keep a separate local helper rather than making a three-line helper `public` just for reuse.

### 16.1. Fixtures in Test Root Are Not Public Production APIs

`OrderTestInputs` in `src/test/java/com.acme.shop.orders` is absent from production artifacts under normal build configurations. Even if a fixture becomes `public` to share across a test artifact, it **does not become orders's production API**.

Still, if a helper is moved into `src/main` or test classes are packaged by mistake, source-set boundaries break. Inspect builds and artifacts to confirm.

## 17. Unit Test Main and Test Packages: Two Key Patterns

### 17.1. Pattern A — Matching Package Names to Test Internals

```text
MAIN:
  src/main/java/com/acme/shop/orders/internal/DefaultOrderPlacement.java
  package com.acme.shop.orders.internal;

TEST:
  src/test/java/com/acme/shop/orders/internal/DefaultOrderPlacementUnitTests.java
  package com.acme.shop.orders.internal;
```

Used for owning-module unit tests exercising package-private algorithms and constructors.

### 17.2. Pattern B — Tests Placed in the Public Module API Package

```text
MAIN:
  src/main/java/com/acme/shop/orders/OrderPlacement.java
  package com.acme.shop.orders;

  src/main/java/com/acme/shop/orders/internal/DefaultOrderPlacement.java
  package com.acme.shop.orders.internal;

TEST:
  src/test/java/com/acme/shop/orders/OrdersModuleTests.java
  package com.acme.shop.orders;
```

Used for module behavioral tests with a Spring context, focused on **published contracts** rather than implementation details.

### 17.3. Pattern C — Consumer Tests Using Only the Producer's Named Interface

```text
MAIN:
  src/main/java/com/acme/shop/orders/events/OrderAccepted.java
  package com.acme.shop.orders.events;

TEST:
  src/test/java/com/acme/shop/fulfillment/FulfillmentModuleTests.java
  package com.acme.shop.fulfillment;
```

Consumer tests import `orders.events.OrderAccepted` because that named interface is exposed. Never import `orders.internal.DefaultOrderPlacement` solely to trigger the consumer.

## 18. Where Should Module Architecture Tests Live?

Place tests in the application's root package, e.g.:

```text
src/test/java/com/acme/shop/ModuleArchitectureTests.java
```

Code:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the model from the application. `verify()` checks Spring Modulith-supported rules, typically:

- No dependency cycles between application modules.
- No usage of another module's internal types.
- Adherence to `allowedDependencies`, including declared named interface constraints.

### 18.1. Check Module Discovery, Not Just a Green verify()

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void findsExpectedModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("fulfillment")).isPresent();
    }
}
```

If the project uses non-default module names, adjust assertions accordingly. **A green verify() only matters when the model covers the modules needing verification.**

### 18.2. Never Substitute @ApplicationModuleTest for verify()

An `@ApplicationModuleTest` mocking collaborators can pass while another production class imports `catalog.internal.JdbcProductAdapter`. Behavioral tests only exercise a scoped flow. **Architectural rules require dedicated verification.**

## 19. Same-Named Test Packages Never Legalize Production Module Dependencies

Suppose `fulfillment`'s production source adds:

```java
// INTENTIONALLY WRONG: fulfillment imports orders's implementation.
import com.acme.shop.orders.internal.OrderRepository;
```

If `OrderRepository` is Java `public` and on the compile classpath, that import compiles. Yet because `fulfillment` may only use `orders::events`, it is an **out-of-policy dependency** violating orders's internals.

Having tests in:

```text
src/test/java/com/acme/shop/orders/internal/...
```

does not authorize `fulfillment` to use that implementation. **Owning-module test rights and cross-module production dependency permissions are separate matters.**

### 19.1. Negative Test Ensuring verify() Works

On a practice branch:

1. Create a `public` Java type inside `catalog.internal`.
2. Make an orders **production class** use that type in a field, constructor parameter, or method signature.
3. Run `ModuleArchitectureTests` and expect an internal API violation.
4. Remove the internal reference; replace with `catalog.ProductLookup`.
5. Re-run the architecture test.

Adding only an unused import may not produce a bytecode dependency visible to the analyzer. Keep negative tests **off the main branch**, and never commit intentional violations.

## 20. Test-Source Dependencies Can Also Cross Boundaries

Valid production example:

```text
fulfillment -> orders::events
```

Yet a fulfillment test does:

```java
// Fulfillment test package, importing orders's internal production type.
import com.acme.shop.orders.internal.OrderRepository;
```

A Java `public` repository can be imported in tests on the classpath even though architecturally it belongs to orders's internals.

### 20.1. Does verify() Catch Every Import in src/test?

**Do not assume so.** `ApplicationModules.verify()` operates on the application module model built by the active configuration and class importer. To enforce rules on **all test sources**, inspect the tool's actual analysis scope and add dedicated rules when needed.

A green architecture test for the production graph **does not prove** fulfillment tests are decoupled from orders implementations.

### 20.2. Sensible Governance for Test Sources

- **Allow** `orders` unit tests to inspect `orders`'s own `orders.internal`.
- **Restrict** `fulfillment` tests from importing `orders.internal`.
- **Allow** fulfillment tests to import `orders.events.OrderAccepted` when it is a published named interface.
- For cross-module data setup, prefer public use cases or integration fixtures with clear ownership and cleanup.
- Inspect real packages and classpaths, not just file names.

### 20.3. An Additional ArchUnit Rule

Example test-only architecture rule:

```java
package com.acme.shop.testing;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

@AnalyzeClasses(
    packages = "com.acme.shop",
    importOptions = ImportOption.OnlyIncludeTests.class
)
class TestSourceBoundaryRules {

    @ArchTest
    static final ArchRule fulfillmentTestsAvoidOrdersInternals =
        noClasses()
            .that().resideInAPackage("com.acme.shop.fulfillment..")
            .should().dependOnClassesThat()
                .resideInAPackage("com.acme.shop.orders.internal..");
}
```

This is an **approach that must be verified against your actual version/layout**: `OnlyIncludeTests` identifies test paths according to ArchUnit's class importer; in custom builds, confirm the rule scans the intended test classes and helpers. Rules should **block cross-module internal access**, not block owners from unit-testing their own implementations.

If not using the ArchUnit JUnit runner, import test classes and evaluate rules with an appropriate JUnit test. What matters is **proving scope and behavior with a negative test**.

## 21. Where Should Test Factories Live Without Blurring Boundaries?

Suppose both orders and fulfillment need to construct `OrderAccepted` test data.

You can:

- Put `OrdersEventSamples` in `orders` test sources when only orders uses it.
- Put `AcceptedOrderSamples` in `fulfillment` test sources when only fulfillment needs input events.
- When multiple consumers genuinely need a shared contract fixture, use an owned **test-only artifact/source set** returning only public event records.

### 21.1. Consumer Fixture Example

File `src/test/java/com/acme/shop/fulfillment/AcceptedOrderSamples.java`:

```java
package com.acme.shop.fulfillment;

import com.acme.shop.orders.events.OrderAccepted;
import java.util.UUID;

final class AcceptedOrderSamples {

    private AcceptedOrderSamples() {}

    static OrderAccepted withOrderId(UUID orderId) {
        return new OrderAccepted(
            orderId,
            UUID.randomUUID(),
            2
        );
    }
}
```

This is a small, clearly owned test fixture touching neither `orders.internal` nor orders repositories.

### 21.2. When Is a testFixtures Source Set Needed?

In projects split into multiple **Gradle projects**, the `java-test-fixtures` plugin shares fixtures via a test-only variant:

```groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}
```

Consumer test projects can declare:

```groovy
dependencies {
    testImplementation(testFixtures(project(':orders')))
}
```

This example applies **only when an actual `:orders` Gradle project exists**. Many Spring Modulith application modules can coexist inside **one build project**; never confuse a Spring application module with a Gradle/Maven module.

Even with a test-fixtures artifact, share only necessary contract data/utilities rather than exporting repositories, entities, and internal implementations wholesale.

## 22. Consumer Fulfillment Test in the Module Root Package

To test the listener, create a public query API for the demo outcome:

```java
package com.acme.shop.fulfillment;

import java.util.UUID;

public interface ReceiptQuery {
    boolean received(UUID orderId);
}
```

In-memory implementation, file `fulfillment/internal/ReceiptProjection.java`:

```java
package com.acme.shop.fulfillment.internal;

import com.acme.shop.fulfillment.ReceiptQuery;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ReceiptProjection implements ReceiptQuery {

    private final Set<UUID> receivedIds =
        ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        receivedIds.add(orderId);
    }

    @Override
    public boolean received(UUID orderId) {
        return receivedIds.contains(orderId);
    }
}
```

Listener, file `fulfillment/internal/OnOrderAccepted.java`:

```java
package com.acme.shop.fulfillment.internal;

import com.acme.shop.orders.events.OrderAccepted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderAccepted {

    private final ReceiptProjection receipts;

    OnOrderAccepted(ReceiptProjection receipts) {
        this.receipts = receipts;
    }

    @EventListener
    void on(OrderAccepted event) {
        receipts.record(event.orderId());
    }
}
```

Module test, file `src/test/java/com/acme/shop/fulfillment/FulfillmentModuleTests.java`:

```java
package com.acme.shop.fulfillment;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class FulfillmentModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired ReceiptQuery receipts;

    @Test
    void reactsToPublicEventContract() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(
            AcceptedOrderSamples.withOrderId(orderId)
        );

        assertThat(receipts.received(orderId)).isTrue();
    }
}
```

### 22.1. Why Doesn't This Test Call Orders's Implementation?

Fulfillment's input contract is `OrderAccepted` exposed by `orders::events`. To prove **consumer behavior**, the test simply publishes a valid event type and checks fulfillment's outcome. It never needs to inject `DefaultOrderPlacement` or build orders entities.

### 22.2. Evidence and Limits

In the example, `@EventListener` uses default synchronous dispatch and `ReceiptProjection` stores IDs in JVM memory. The test proves the listener reacts to matching event types and updates the projection.

It does **not** prove a shipment persisted to a database, that the consumer runs after commit, or that the orders producer publishes accurately in production. Those require separate verification layers.

## 23. Published, Handled, and Committed Are Not the Same

```mermaid
flowchart LR
    P["Published: orders emits"] --> H["Handled: fulfillment processes"]
    H --> C["Committed: durable data saved"]
```

| Evidence Level | Typical Test | Can Conclude | Cannot Conclude Alone |
|---|---|---|---|
| **Published** | `OrdersModuleTests` + `PublishedEvents` | Producer emitted right type/payload per assertions | Consumer ran |
| **Handled** | `FulfillmentModuleTests` | Listener handled input event and updated observable state | DB committed |
| **Committed** | DB/transaction integration | Post-commit data is accurate | Retries/concurrency work unless explicitly tested |

### 23.1. Test Packages Help Assign Responsibility

- `orders.OrdersModuleTests` guards the producer.
- `fulfillment.FulfillmentModuleTests` guards the consumer.
- An explicitly named and scoped integration test guards **cross-module flows**.
- `com.acme.shop.ModuleArchitectureTests` guards the dependency graph.

Placing tests in the owning module makes **gaps in evidence easier to spot** than a giant `AllApplicationTests` packed with unscoped helpers.

## 24. @EventListener, @TransactionalEventListener, and @ApplicationModuleListener

The difference lies not in test packages, but in **dispatch and transaction semantics**.

| Mechanism | Typical Characteristics | Testing Focus |
|---|---|---|
| `@EventListener` with default synchronous multicaster | Invoked during publish in call chain | Can assert right after publish in demo |
| `@EventListener` with async config | May run on another thread | Wait on observable outcome |
| `@TransactionalEventListener(AFTER_COMMIT)` | Runs only after associated transaction commits per config | Test must cross an actual commit |
| `@ApplicationModuleListener` | Spring Modulith listener geared toward after-commit/async handling & separate transaction per support | Transaction setup, recovery, idempotency, and async waiting |

Never treat every event annotation as interchangeable. If you switch the demo listener to `@ApplicationModuleListener` while the producer lacks a transaction, tests may not run as expected; align the use case and test setup with after-commit semantics.

### 24.1. Fragment Illustrating a Transactional Producer

```java
@Service
class TransactionalOrderPlacement {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;

    TransactionalOrderPlacement(
            OrderRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public UUID place(UUID productId, int quantity) {
        Order order = Order.create(productId, quantity);
        repository.save(order);

        publisher.publishEvent(new OrderAccepted(
            order.id(), productId, quantity
        ));

        return order.id();
    }
}
```

**This is a directional fragment, not a runnable class:** you must create `Order`, `OrderRepository`, imports, schema/adapters, and exact domain definitions for `OrderAccepted`. If "accepted" only holds after commit, design the event contract and reaction timing to match.

### 24.2. Test Transactions Can Skew After-Commit Expectations

A `@Transactional` test in Spring Test normally rolls back after the test method. An `AFTER_COMMIT` listener may not trigger as in a live production commit.

When testing:

1. Identify use-case transactions and test transactions.
2. Ensure real commits occur when the contract requires it.
3. Wait for listeners on resulting state/events if asynchronous.
4. Re-read data in an appropriate context/transaction.
5. Test that rollbacks create no invalid side effects.
6. Test idempotency when events replay or retry.

**Never** conclude data committed just because an entity sits in an uncommitted persistence context.

## 25. Database Integration Tests and Fixture Packages

When modules own repositories, database fixtures need ownership too:

- Data factories testing catalog repositories → `catalog` tests.
- SQL/data setup for orders entities → `orders` tests.
- Fulfillment receipt persistence → `fulfillment` tests.
- Cross-module flows → clearly scoped integration fixtures, never turned into public production APIs.

### 25.1. Do Not Write Directly to Another Module's Tables Just for Simple Inputs

If testing only fulfillment's listener, use the `OrderAccepted` contract as in Section 22. There is no need to insert directly into orders tables just to produce an input event.

If an integration test requires a committed order, call orders's **public use case** and observe downstream effects, or use controlled DB setup with explicit rationale. Avoid letting fulfillment tests silently couple to orders's internal schema.

### 25.2. Testcontainers Solves Infrastructure, Not Boundaries

Testcontainers can provide PostgreSQL/MySQL or dependent services. Yet:

- A clean container start does not prove schemas are right.
- Successful SQL fixture inserts do not prove business logic works.
- In-memory H2 does not automatically replicate PostgreSQL constraints/locking.
- Default test rollback does not prove after-commit listeners executed.
- Shared data can create flaky tests.

Treat container execution as only **part** of the evidence. Assert real state and transactions.

### 25.3. Illustrative Idempotency Table

```sql
CREATE TABLE fulfillment_receipt (
    receipt_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    state VARCHAR(30) NOT NULL,
    CONSTRAINT uq_fulfillment_receipt_order UNIQUE (order_id)
);
```

The demo schema assumes **one receipt per order**. If orders support multiple line items or multiple fulfillment operations, use a different key. Integration tests should send **the same event multiple times** and assert a single durable side effect per business key, including concurrency where critical.

A single `ReceiptQuery.received(orderId) == true` after two publishes is **insufficient** to prove idempotency, as the system could have performed two side effects while the boolean still reads true.

## 26. Main/Test Packages When Split into Multiple Build Modules

In a **single-project** Gradle/Maven modular monolith, `src/main` and `src/test` share module source sets per the conventions described above.

In a project split into multiple build projects, such as:

```text
shop-root
├── catalog
│   ├── src/main/java/...
│   └── src/test/java/...
├── orders
│   ├── src/main/java/...
│   └── src/test/java/...
└── fulfillment
    ├── src/main/java/...
    └── src/test/java/...
```

each project also has **its own compile/test classpath**. A test class sharing a Java `package` with a class in another project **does not automatically see that class** without a declared dependency. With JPMS, named modules introduce additional access rules.

### 26.1. Distinguishing Three Meanings of "Module"

| Term | Meaning | Tooling |
|---|---|---|
| **Spring Modulith application module** | Business boundary detected from packages/metadata | `ApplicationModules`, `@ApplicationModuleTest` |
| **Gradle/Maven module/project** | Build, dependency classpath, and artifact unit | `build.gradle`, `pom.xml` |
| **Java module (JPMS)** | `module-info.java` with `requires/exports` | Java compiler/module path |

These three levels can align yet do not automatically match.

### 26.2. What Is the testFixtures Source Set For?

Gradle's `java-test-fixtures` plugin can publish test utilities in a **test-only variant** for other projects. Example:

```groovy
// Project providing fixtures.
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}
```

```groovy
// Project consuming fixtures exported for tests.
dependencies {
    testImplementation(testFixtures(project(':orders')))
}
```

This is a **build-level sharing** mechanism valid only when a matching `:orders` project exists. It does not authorize production fulfillment to import `orders.internal` under Spring Modulith policies.

When using a Maven test JAR or separate artifact, declare dependency scopes and published contents carefully. Never assume being inside a "test JAR" stops a class from leaking implementations.

## 27. Common Mistakes in Test Package Layout

### 27.1. Putting All Tests in com.acme.shop.test

Plain JUnit tests still run, yet module scope becomes harder to determine. For `@ApplicationModuleTest`, place tests in the matching module package instead of relying on class-name inference.

### 27.2. Putting Module Tests in internal and Injecting Concrete Classes

Tests may run while coupling directly to implementations. Use the module root package and public interfaces when testing contracts; keep internal unit tests separate.

### 27.3. Making Implementations public Just for Easy Testing

Unnecessary when unit tests share the internal package or module tests inject public APIs. Widening visibility invites cross-module coupling.

### 27.4. Copying package-info.java into src/test

Can create conflicting metadata or cause the test model to diverge from production. Metadata defining application boundaries belongs in production packages; tests verify it.

### 27.5. Using the Same FQCN in test and main

Risks unpredictable shadowing and classpath conflicts. Use distinct mock/fake classes implementing the public interface rather than duplicating type names.

### 27.6. @Mock Is Not Injected by Spring

Plain Mockito `@Mock` does not supply Spring beans. Use `@MockitoBean` or a `@TestConfiguration` fake when tests need a Spring context.

### 27.7. @SpringBootTest on Every Test

Loading the whole application blurs module scope, masks missing beans/dependencies, and slows execution. Use `@ApplicationModuleTest` for module tests, and `@SpringBootTest` for integration/system tests genuinely needing the full context.

### 27.8. Fulfillment Tests Importing orders.internal

Tests may compile if types are public on the classpath, yet couple tests to implementations. Use public event contracts and add test-source rules if enforcement is desired.

### 27.9. Assuming verify() Checks Every Source Set

Never assume `verify()` automatically governs all test helpers. Check the importer's actual scope or add ArchUnit/test-source rules.

### 27.10. Mixing Spring Fixtures into Production Scanning

Fake `@Component` classes under `src/main` can leak into production. Keep `@TestConfiguration` in test sources and import it intentionally.

### 27.11. Sharing Static Mutable State Across Tests

Causes order dependence and flakiness, especially in parallel runs or shared DBs. Use fresh IDs, fake state resets, and cleanup.

### 27.12. Producer Tests Claiming Consumers Committed

`PublishedEvents` proves only that events published. Consumer handling and database commits require separate evidence layers.

## 28. CI Quality Gate: Checking Source Sets, Modules, and Runtime

A strong gate suite protects three dimensions:

1. **Production architecture:** module discovery, `ApplicationModules.verify()`.
2. **Test/build hygiene:** test-source dependencies, fixture leaks into artifacts, test configs in proper source sets.
3. **Behavior/integration:** `@ApplicationModuleTest`, producer–consumer tests, database/transaction/system tests.

```mermaid
flowchart TD
    PR["PR / commit"] --> DISC["Module discovery and verify()"]
    PR --> TESTS["Test source package/dependency rules"]
    PR --> ART["Artifact/source-set inspection"]
    DISC --> BOUNDARY{"Boundary checks PASS?"}
    TESTS --> BOUNDARY
    ART --> BOUNDARY
    BOUNDARY -->|No| FIX["Block merge, fix structure"]
    BOUNDARY -->|Yes| MOD["Module tests + PublishedEvents"]
    MOD --> INTEG["Consumer, DB, transaction integration"]
    INTEG --> GATE{"All required checks pass?"}
    GATE -->|Yes| REVIEW["Eligible for review/merge"]
    GATE -->|No| FIX
```

Jobs can run in parallel or fail-fast depending on needs. What matters is **every required check passes on the merge-candidate revision**, never relying on JUnit method execution order.

### 28.1. Example Commands with Maven

```bash
# Run only the architecture test if Surefire is configured accordingly.
./mvnw -Dtest=ModuleArchitectureTests test

# Run through the verify lifecycle per active plugins/profiles.
./mvnw verify
```

If a project splits integration tests via Maven Failsafe or profiles, CI must guarantee required tests **actually execute**.

### 28.2. Example Commands with Gradle

```bash
# Select architecture test by FQCN.
./gradlew test --tests "com.acme.shop.ModuleArchitectureTests"

# Configured test task for the project.
./gradlew test
```

If an `integrationTest` task exists, invoke it when required. Never assume a green `test` task means all integration tests passed.

### 28.3. Inspecting Production Artifacts

Once the build produces a JAR/Boot JAR:

```bash
# Substitute your project's actual artifact path before running.
jar tf build/libs/shop.jar
```

Use the listing to check:

- Did `OrdersModuleTests.class` sneak into the production artifact?
- Did `OrderTestInputs.class` or `FakeCatalogConfig.class` appear?
- Were `application-test.yml` and SQL test fixtures copied by mistake?
- Were test-only dependencies declared in production runtime scope?
- Does production bootstrap scan test-only beans?

`ApplicationModules.verify()` does not replace build artifact inspection.

## 29. Evidence Matrix by Test/Main Package

| ID | Contract / Risk | Verification | Evidence |
|---|---|---|---|
| PKG-01 | Same-package internal test accesses package-private | Java/JUnit unit test | No need to open implementation |
| PKG-02 | Public module test calls `OrderPlacement` | `@ApplicationModuleTest` | Behavior through contract |
| PKG-03 | Tests reside in matching module packages | Test bootstrap + module discovery | Scope matches intent |
| SRC-01 | Main does not depend on test helpers | Build/source-set inspection | Test-only code stays out of main |
| SRC-02 | No duplicate FQCNs | Compile/classpath hygiene | Avoids shadowing |
| ARCH-01 | Orders uses only catalog public APIs | `ApplicationModules.verify()` | No catalog internal access |
| ARCH-02 | Fulfillment uses only `orders::events` | `verify()` + `allowedDependencies` | Consumer decoupled from orders internal |
| ARCH-03 | Graph has no module cycles | `verify()` | Acyclic |
| TEST-01 | Fulfillment tests import no orders internal | Test-source ArchUnit rule | Boundaries preserved in tests |
| EVT-01 | Producer emits right event | `PublishedEvents` | Expected type, count, payload |
| EVT-02 | Consumer processes event | `FulfillmentModuleTests` | Receipt projection updated |
| DB-01 | Consumer saves accurately after commit | DB/transaction integration | Durable state |
| DB-02 | Duplicate events cause no wrong effects | Idempotency/concurrency tests | Unique business effect |
| CI-01 | Required checks run on active commit | CI reports/branch protection | No unplanned skips |

This is an **evidence-design matrix**, not a report that tests ran on a live repository. When applying it, fill in real test names, commit, environment, executed counts, and actual results.

## 30. Hands-On Exercise: Reorganizing Test Packages to Match Boundaries

**Context:** a Spring Boot project using Spring Modulith has `catalog`, `orders`, and `fulfillment`. The team currently puts all tests in `com.acme.shop.test`, had to make `DefaultOrderPlacement` `public` to test its constructor, and uses full-app `@SpringBootTest` everywhere.

### Round A — Survey Current Structure

1. Map the current `src/main/java` and `src/test/java` layouts.
2. List each class's **`package` declaration**, not just its folder path.
3. Identify application modules from `ShopApplication` and `ApplicationModules`.
4. Classify tests: class unit, module behavior, architecture, consumer event, DB integration.
5. Note which tests inject internal classes and which can switch to public APIs.

### Round B — Place Packages Properly

1. Move implementation unit tests into `com.acme.shop.orders.internal`.
2. Place `OrdersModuleTests` in `com.acme.shop.orders`.
3. Place `FulfillmentModuleTests` in `com.acme.shop.fulfillment`.
4. Place architecture tests in `com.acme.shop`.
5. Keep `DefaultOrderPlacement` package-private without widening visibility for tests.
6. Ensure no duplicate FQCNs exist across main and test.

### Round C — Practice Spring Modulith

1. Expose `orders::events` via `@NamedInterface("events")` in `src/main`.
2. Set `allowedDependencies = "catalog"` for orders, `"orders::events"` for fulfillment.
3. Write the architecture test `ApplicationModules.of(ShopApplication.class).verify()`.
4. Write module discovery tests confirming all three expected modules are detected.
5. Use `STANDALONE` `@ApplicationModuleTest` and `@MockitoBean ProductLookup`.
6. Assert `PublishedEvents` contains `OrderAccepted` and no event on invalid inputs.

### Round D — Unit Tests and Fake Test Configurations

1. Write unit tests directly instantiating `DefaultOrderPlacement` in `orders.internal`.
2. Use plain Java Mockito mocks for `ProductLookup` and `ApplicationEventPublisher`.
3. Compare unit test evidence against module test evidence.
4. Write a nested `@TestConfiguration` in another module test class using `@Import` for a fake `ProductLookup`.
5. Keep fakes out of `src/main` and never register duplicate mock and fake beans for one type in the same context.

### Round E — Consumers and Databases

1. Build `ReceiptQuery`, `ReceiptProjection`, and the listener in fulfillment.
2. Use `AcceptedOrderSamples` fixture inside `fulfillment` tests to build valid events.
3. Write `FulfillmentModuleTests` observing in-memory results.
4. If production uses a DB, add integration tests for schemas, commits, rollbacks, and idempotency.
5. For after-commit/async listeners, use proper wait conditions and transaction setup; avoid fixed `Thread.sleep`.
6. Document which tests prove "published," "handled," and "committed."

### Round F — Gates for Package/Main/Test Hygiene

1. Add `verify()` and test discovery to CI.
2. Add a test-source rule forbidding fulfillment tests from importing `orders.internal` if your team adopts that policy.
3. Verify production artifacts contain no test classes, fakes, or test resources.
4. Intentionally add an internal dependency in production and confirm the architecture gate fails.
5. Intentionally add a cross-module internal import in tests and confirm the test-source rule fails.
6. Intentionally corrupt the event payload and confirm the `PublishedEvents` test fails.
7. Revert changes and run all required checks on the latest commit.
8. Record a report covering package placement, modes, real/mock/fake beans, executed/skipped tests, and unproven limits.

**Completion criteria:** you can explain **why** a test belongs in a root or internal package, keep implementations from being opened publicly without cause, protect the production graph with `verify()`, apply test-source rules where needed, and gather matching behavioral/event/database evidence.

## 31. Review Questions

**1. Is `src/test/java` a Java package?**

No. It is a **source directory/source set**. Java packages are determined by `package ...;` declarations inside files.

**2. Can classes in src/main and src/test share the same Java package?**

Yes, under standard Java classpath setups. That lets same-package unit tests access package-private members when classpath/module rules allow.

**3. Is `com.acme.shop.orders` a parent package with package-private access into `com.acme.shop.orders.internal`?**

No. Different package names are distinct Java packages with no parent–child access privileges.

**4. Why put orders's `@ApplicationModuleTest` in `com.acme.shop.orders`?**

To clearly identify the tested module and let Spring Modulith Test's package-based module resolution work as intended.

**5. When should a test live in `orders.internal`?**

When it is a unit test for **an implementation owned by orders**, needing access to package-private classes/constructors in the same Java package.

**6. Why not turn DefaultOrderPlacement public solely for tests?**

Because module tests can inject public `OrderPlacement` and internal unit tests can live in the same package. Opening implementations increases coupling unnecessarily.

**7. Does a same-named package test in another project automatically see main classes?**

No. Visibility still depends on build classpath/project dependencies; with JPMS, module accessibility adds further rules.

**8. What role does `@MockitoBean` play in `@ApplicationModuleTest`?**

It supplies or overrides a mock **Spring bean** for a collaborator through Spring TestContext on supported versions.

**9. Does plain Mockito `@Mock` automatically replace a Spring bean?**

No. It creates a Mockito object without registering it in TestContext.

**10. Should `package-info.java` containing `@NamedInterface` live in src/main or src/test?**

Normally in the **production package** owning the contract, such as `src/main/java/.../orders/events/package-info.java`.

**11. Should a consumer test import `orders.internal.OrderRepository` merely because the type is public?**

No. That couples consumer tests to implementations; prefer public/named event contracts or clearly owned integration fixtures.

**12. What does `ApplicationModules.verify()` check?**

Architectural rules supported by Spring Modulith on the module model, typically dependency cycles, internal API access, and `allowedDependencies`.

**13. Does a green `verify()` automatically prove all test-source imports are valid?**

Do not assume so. Check importer/rule scope and add test-source checks when enforcing cross-module test boundaries.

**14. Does `PublishedEvents` prove the consumer committed?**

No. It proves the producer emitted the asserted events; consumer handling and data commits need separate tests.

**15. When should `DIRECT_DEPENDENCIES` be used?**

When the goal requires **real beans from direct dependency modules**, not merely to fix a missing bean in an isolated logic test.

**16. Why avoid creating a class with the same FQCN in main and test to mock it?**

Because it can cause unpredictable class duplication or shadowing. Use interface-based mocks/fakes and supported Spring test overrides.

**17. Is a `@TestConfiguration` in src/test guaranteed to create a fresh bean per test method?**

No. Beans follow Spring TestContext lifecycle/caching; mutable fixtures need isolation or resets.

**18. Does Testcontainers replace transaction testing?**

No. Containers supply the environment, while tests must still cross commit/rollback paths and assert data state.

**19. Why should producer and consumer tests live in two separate module packages?**

To keep ownership and evidence clear: producer emits events, consumer processes the input contract. Integration tests guard the combined flow when needed.

**20. Which boundaries must CI protect?**

At minimum: production module graph, source set/artifact packaging, cross-module test-source dependencies per policy, and behavioral/integration correctness.

## Conclusion

**Test packages and main packages can share Java package names while belonging to two different source sets.** This is a practical technique: owning-module unit tests sit in the same package as package-private implementations, while module behavioral tests sit in the root package to test via **public APIs** and `@ApplicationModuleTest`. Yet test sources never become production APIs, nor do other modules gain permission to depend on `internal` packages.

In **SPRING_MODULITH_VERIFICATION_TESTING**, combine **`ApplicationModules.verify()`** to guard the production dependency graph, `@ApplicationModuleTest` and `PublishedEvents` for producer behavior/events, consumer tests for receivers, database/transaction integration tests for durable outcomes, plus test-source dependency and build artifact checks in a **CI quality gate**. With proper package placement, bootstrap scope, and evidence interpretation, every test reinforces module boundaries instead of inadvertently blurring them.
