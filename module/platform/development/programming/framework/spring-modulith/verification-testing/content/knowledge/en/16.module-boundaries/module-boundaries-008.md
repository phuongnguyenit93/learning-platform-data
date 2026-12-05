# Boundaries Between Test Fixtures and Production Packages

In a Spring Boot application built with Spring Modulith, not every class created for testing belongs in production code. **Test fixtures** (sample data, builders, fakes, test configs, stubs, helpers, and test-specific adapters) exist to help verify behavior. **Production packages** contain the contracts and implementations the live application must maintain. If these two layers get mixed, modules easily expose test-only APIs by mistake, fixtures couple to another module's internal implementations, or tests pass under custom setups that do not reflect real application modules.

The topic **"Boundaries between test fixtures and production packages"** belongs to the **Module boundaries** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will use `ApplicationModules` to verify application dependencies, `@ApplicationModuleTest` to select Spring TestContext scope, master mock/fake registration, verify producer–consumer events and databases, and place critical checks into a **CI quality gate**.

> **Principle:** Keep fixtures inside test scope and close to the module they serve. Never create public production APIs, open `internal` packages, or add cross-module dependencies merely so a test can call a class. At the same time, never assume production-focused architecture verification automatically governs every dependency in `src/test`.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **application module boundary**, **Java package boundary**, **source-set/build boundary**, and **Spring TestContext boundary**.
2. Choose the right home for fixtures: `src/test/java`, `src/test/resources`, a `testFixtures` source set, or a test-support module when genuinely warranted.
3. Keep production public APIs independent of test-only fixtures, builders, and fakes.
4. Test package-private classes within the same Java package without making them `public` for other modules.
5. Supply external-module collaborators via `@MockitoBean`, `@TestConfiguration`, and `@Import` aligned with the test goal.
6. Distinguish `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` testing in `@ApplicationModuleTest`.
7. Use `ApplicationModules.of(...).verify()` to guard **production code** boundaries and recognize gaps regarding test-source dependencies.
8. Test event producers, consumers, and data without letting fixtures leak implementations across modules.
9. Design order-independent fixtures per test, avoiding shared mutable state, transaction bugs, and flaky test data.
10. Build a quality gate protecting production structure, module behavior, and packaging so fixtures never ship in production artifacts.

## 2. Four Boundaries That Must Not Be Conflated

When a test class accesses a type, identify **which boundary** it is crossing.

| Boundary | Unit | Question to Check | Tool / Evidence |
|---|---|---|---|
| **Java package** | Package, modifier | Can the test access a package-private class? | Java compiler |
| **Application module** | Module, public/named interface, dependency graph | May module A reference B's API? | `ApplicationModules.verify()` |
| **Build / source set** | `main`, `test`, `testFixtures`, artifacts | Does the fixture land on production runtime classpath/artifacts? | Build config, dependency graph, artifact inspection |
| **Spring TestContext** | Bean definitions in the test | Which mocks/fakes/real beans are loaded? | `@ApplicationModuleTest`, Spring Test, assertions |

Examples:

- Class `orders.internal.DefaultOrderPlacement` is **package-private**. Tests in the exact Java package `orders.internal` can invoke its constructor.
- Module `shipping` code **is not** thereby permitted to use `DefaultOrderPlacement`, even if a developer changed the class to `public`.
- A fake in `src/test/java/com/acme/shop/orders/...` exists only for tests; it must never appear in production artifacts.
- `@ApplicationModuleTest` can register a fake bean in the test context, yet does not turn that fake into the module's public API or alter `allowedDependencies`.

**Conclusion:** "Tests can see a class" does not mean "other production modules may use that class."

## 3. What Are Test Fixtures and What Are They Not?

A **test fixture** is a condition or helper supporting repeatable test scenarios.

It can include:

- Object Mothers, builders, or factories generating valid and invalid inputs.
- Fake implementations of a public interface.
- Mockito mocks/stubs and configured responses.
- `@TestConfiguration` supplying test-only beans.
- Database seed data, test-only migrations, container setup, and cleanup.
- Event factories creating payloads with consistent IDs/metadata.
- Helpers observing state via public APIs.

Test fixtures are **not**:

- A production domain service moved into a `test` package while still expected in production.
- Production repositories or APIs opened as `public` solely so tests can call them directly.
- "Shared utilities" that any module can import freely, including another module's implementations.
- Standalone proof that behavior, transactions, or architecture are sound.

### 3.1. Fixtures Can Be Data or Code

| Fixture | Example | Risk to Control |
|---|---|---|
| Data builder | `OrderTestData.validItem()` | Implicitly reusing fixed IDs causing collisions in parallel runs |
| Fake | `FakeProductLookup implements ProductLookup` | State leaking across tests; behavior drifting from real contract |
| Mock bean | `@MockitoBean ProductLookup` | Wrong stubbing or mocks masking provider wiring |
| Spring test config | `@TestConfiguration` | Fake bean unintentionally scanned/imported |
| SQL fixture | `src/test/resources/sql/orders.sql` | Coupling to another module's internal schema |
| Container fixture | PostgreSQL Testcontainers | Green startup lacking constraint/commit assertions |
| Event factory | `OrderSubmitted` with test ID | Payload changing semantics without consumer tests catching it |
| HTTP stub | Stub server for external client | Real contract/network failures left untested |

**Good design:** fixtures make tests clearer and more reliable without spawning new production APIs solely for convenience.

## 4. Source Set Layout: main, test, and testFixtures

In a typical Java project:

```text
project
├── src
│   ├── main
│   │   ├── java
│   │   │   └── com/acme/shop/...
│   │   └── resources
│   ├── test
│   │   ├── java
│   │   │   └── com/acme/shop/...
│   │   └── resources
│   └── testFixtures
│       └── java            # depends on build config, not default in every project
└── build.gradle / pom.xml
```

### 4.1. Production Source Set

`src/main/java` and `src/main/resources` hold types and resources compiled or packaged for the live application.

In Spring Modulith, business packages such as `com.acme.shop.orders` and `com.acme.shop.catalog` are normally detected as application modules from production code.

**Do not** place `FakeProductLookup` or `OrderFixtures` under `src/main/java` and annotate them with `@Component` just so tests find a bean. That risks shipping test-only implementations in artifacts and production Spring component scans.

### 4.2. Test Source Set

`src/test/java` and `src/test/resources` are normally included only in **test compilation/test runtime** by build conventions. They are the right home for JUnit tests, mocks, fixtures, and test configuration.

Still, separation **must be confirmed in the actual build**. Custom configurations can accidentally copy test resources into production artifacts or pull in test classes from other modules.

### 4.3. Dedicated Test-Fixtures Source Set

With Gradle's `java-test-fixtures` plugin, a project can define `src/testFixtures/java` and publish a **test fixture variant** for controlled use by other test projects. This is a **source set/build artifact** concept, not a Spring Modulith annotation.

Example dependency across **Gradle projects** (illustrative):

```groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}

dependencies {
    // In a consumer-test project, when needing fixtures from a provider project:
    testImplementation(testFixtures(project(':catalog')))
}
```

The snippet above applies to a **multi-project Gradle build** having a `:catalog` project. A Spring Modulith app can be a **single Gradle project with multiple package-based application modules**; never equate "application module" with "Gradle project."

In Maven, separate test JAR/fixture artifacts may exist depending on plugin config, with consumption/distribution differing from Gradle. Create shared test artifacts only when genuinely needed and after defining which dependencies are exposed for testing.

### 4.4. Never Let Test Source Sets Invert Production Dependencies

Rule to protect:

```mermaid
flowchart LR
    Prod["src/main/java"] --> API["Production APIs and implementations"]
    Tests["src/test/java"] --> Prod
    Fixtures["src/testFixtures/java (if any)"] --> API
    Tests --> Fixtures
```

Arrows depict illustrative **classpath/type usage**. A **production → test fixtures** relationship is a design smell: runtime code depending on data, classes, or libraries meant exclusively for tests.

## 5. Package Paths in Tests Are Not Production Packages

Java lets you put test classes and production classes in the **same package name** even across different source sets.

Example:

```text
src/main/java/com/acme/shop/orders/internal/DefaultOrderPlacement.java
src/test/java/com/acme/shop/orders/internal/DefaultOrderPlacementTests.java
```

If `DefaultOrderPlacement` is package-private, the test above can use it because it shares the **exact Java package**.

Conversely:

```text
src/test/java/com/acme/shop/orders/OrdersModuleTests.java
```

in package `com.acme.shop.orders` **does not** have Java package-private access into subpackage `orders.internal`. Java treats `orders` and `orders.internal` as two unrelated packages with no special parent–child access privileges.

### 5.1. Package-Private Is a Tool for Protecting Implementations

Keep:

```java
package com.acme.shop.orders.internal;

@Service
class DefaultOrderPlacement implements OrderPlacement {
    // implementation
}
```

instead of making it `public` merely so a test class in package `orders` can invoke its constructor directly.

Right approach:

- **Contract/module tests:** put tests under `com.acme.shop.orders` and inject public `OrderPlacement`.
- **Internal unit tests:** put tests under `com.acme.shop.orders.internal`, using the package-private constructor when verifying internal details.
- **Integration tests:** observe behavior via APIs, events, databases, or HTTP instead of importing implementations just for test convenience.

### 5.2. How Much Implementation Knowledge May a Test Have?

A unit test **belonging to the orders module itself** may test `DefaultOrderPlacement`'s specific algorithm, even though it is an internal implementation. That does not mean **an inventory module test** should import `orders.internal.DefaultOrderPlacement`.

A rule of thumb:

> Tests owned by a module may have the internal knowledge they need; tests of other modules should interact via **published contracts**, barring explicitly designed and controlled test-fixture tooling.

## 6. Running Example: catalog, orders, and shipping

Let us use three application modules:

- `catalog`: owns product lookup data.
- `orders`: accepts requests, checks products via catalog's API, and publishes `OrderSubmitted`.
- `shipping`: receives events and records handling requests at demo level.

Code structure:

```text
src/main/java/com/acme/shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java                 # public contract
│   └── internal
│       └── DatabaseProductLookup.java     # hypothetical implementation
├── orders
│   ├── package-info.java
│   ├── OrderPlacement.java                # public contract
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── DefaultOrderPlacement.java     # package-private
└── shipping
    ├── package-info.java
    ├── ShippingStatus.java
    └── internal
        ├── ShippingProjection.java
        └── OnOrderSubmitted.java

src/test/java/com/acme/shop
├── ModuleArchitectureTests.java
├── orders
│   ├── OrderFixtures.java                 # test-only fixture
│   ├── OrdersModuleTests.java             # public contract test
│   ├── OrdersWithFakeCatalogTests.java    # test-only bean config
│   └── internal
│       └── DefaultOrderPlacementUnitTests.java
└── shipping
    └── ShippingModuleTests.java
```

In this example, `DatabaseProductLookup` is a **hypothetical unimplemented production adapter**. Minimal runnable `orders` tests use `@MockitoBean` or test-only fakes, requiring no real database.

### 6.1. Valid Module Graph

```mermaid
flowchart LR
    Orders["orders"] -->|"ProductLookup"| Catalog["catalog"]
    Shipping["shipping"] -->|"OrderSubmitted"| Events["orders::events"]
```

Events are published by orders at runtime for shipping, yet the consumer's type dependency goes from `shipping` to `orders::events`. Never let fixtures invert production dependency directions or open extra edges just because a test needs data.

## 7. Production APIs of catalog and orders

Catalog public contract:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

Orders public contract:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface OrderPlacement {
    UUID place(UUID productId, int quantity);
}
```

Orders event:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

### 7.1. Architectural Metadata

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

File `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

`allowedDependencies` constrains **the source module's dependency direction**, while `@NamedInterface` exposes the target module's API surface. No annotation turns `src/test` into a public production API.

### 7.2. Orders Implementation in an Internal Package

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.OrderPlacement;
import com.acme.shop.orders.events.OrderSubmitted;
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

`DefaultOrderPlacement` is a **package-private implementation**, while `OrderPlacement` is orders's public contract. Spring component scanning still detects and instantiates the bean per application configuration; consumers and root-package tests need only the interface.

The example persists no orders. `OrderSubmitted` means the request passed demo checks and was published; it does not prove database commit or shipping processing.

## 8. Designing Simple Fixtures Using Only Public Contracts

File `src/test/java/com/acme/shop/orders/OrderFixtures.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;

// Used only in src/test; no @Component.
final class OrderFixtures {

    static final int VALID_QUANTITY = 2;

    private OrderFixtures() {}

    static UUID newProductId() {
        return UUID.randomUUID();
    }

    static UUID newCustomerId() {
        return UUID.randomUUID();
    }
}
```

This class:

- Resides only in `src/test`.
- Has no annotation making it a production bean.
- Has package-private visibility usable by tests in package `orders`.
- Imports no catalog repository, entity, or adapter.
- Generates fresh IDs per case, avoiding collisions in parallel test runs.

`newCustomerId()` is included to illustrate fixture extensibility and is not yet used by the demo `OrderPlacement`. Keep only helpers actually serving tests in a concrete application; never let a fixture grow into an unowned "miscellaneous helper dump."

### 8.1. Why Should Fixtures Return Public Contract Types?

If an orders fixture returns `catalog.internal.ProductEntity`, orders tests become coupled to catalog's persistence model. An entity refactor can break non-catalog tests even when public `ProductLookup` is unchanged.

Better:

- Orders fixtures construct orders inputs.
- Catalog fixtures test entities/repositories **inside catalog's own tests**.
- Cross-module tests use public DTOs/records/APIs, not the opposite module's implementation types.

### 8.2. Never Create a Fake "Fixture Production Package"

Avoid creating:

```text
src/main/java/com/acme/shop/orders/test/OrderFixtures.java
```

just so all tests can import it.

If code is genuinely shared between production and tests, ask whether it is a **real production domain value object** or business API. If yes, put it in the owning module and design/name it as production code. If not, keep it in a test-only source set.

## 9. @ApplicationModuleTest STANDALONE with @MockitoBean

Orders module tests can mock the external-module collaborator `catalog.ProductLookup` while running real orders beans.

File `src/test/java/com/acme/shop/orders/OrdersModuleTests.java`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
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
    void publishesEventForKnownProduct(PublishedEvents events) {
        UUID productId = OrderFixtures.newProductId();
        when(products.exists(productId)).thenReturn(true);

        UUID orderId = orders.place(
            productId, OrderFixtures.VALID_QUANTITY
        );

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity())
                    .isEqualTo(OrderFixtures.VALID_QUANTITY);
            });

        verify(products).exists(productId);
    }

    @Test
    void rejectsUnknownProductWithoutEvent(
            PublishedEvents events) {
        UUID productId = OrderFixtures.newProductId();
        when(products.exists(productId)).thenReturn(false);

        assertThatThrownBy(() -> orders.place(productId, 2))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessage("Unknown product");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
        verify(products).exists(productId);
    }

    @Test
    void rejectsInvalidQuantityBeforeCatalogCall(
            PublishedEvents events) {
        assertThatThrownBy(() ->
            orders.place(OrderFixtures.newProductId(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order item");

        verifyNoInteractions(products);
        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

`@ApplicationModuleTest` in default `STANDALONE` mode focuses on the `orders` module. `@MockitoBean ProductLookup` replaces/supplies a **Spring mock bean** for the external-module collaborator. The test calls public **`OrderPlacement`** instead of `DefaultOrderPlacement` inside `orders.internal`.

### 9.1. Version Note

Importing `org.springframework.test.context.bean.override.mockito.MockitoBean` requires a Spring Framework version providing this API (6.2+). Some older Spring Boot 3.x projects use `org.springframework.boot.test.mock.mockito.MockBean`. Pick the mechanism matching your dependency management; never declare both annotations on the same type arbitrarily.

### 9.2. Why Keep ApplicationEventPublisher Real?

Because the goal is testing events published through Spring TestContext and observed via `PublishedEvents`. If you mock the publisher too, tests only verify mock calls and stop proving in-context event dispatch.

### 9.3. What This Module Test Does Not Prove

- Catalog actually queries the database properly.
- Catalog's production beans instantiate cleanly.
- Shipping handled the event.
- Reservations were saved after commit.
- Production code has no cycles or internal imports in other classes.

That is why you need architecture tests and differently scoped integration tests, **not** opening fixtures or implementations outward.

## 10. Testing Package-Private Implementations in the Same Java Package

When an internal algorithm is complex, unit tests can live right inside `orders.internal` to test the implementation without making it `public`.

File `src/test/java/com/acme/shop/orders/internal/DefaultOrderPlacementUnitTests.java`:

```java
package com.acme.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.context.ApplicationEventPublisher;

class DefaultOrderPlacementUnitTests {

    @Test
    void buildsCorrectEventWithoutSpringContext() {
        ProductLookup catalog = mock(ProductLookup.class);
        ApplicationEventPublisher publisher =
            mock(ApplicationEventPublisher.class);

        UUID productId = UUID.randomUUID();
        when(catalog.exists(productId)).thenReturn(true);

        // Same-package test can access package-private class/constructor.
        DefaultOrderPlacement subject =
            new DefaultOrderPlacement(catalog, publisher);

        UUID orderId = subject.place(productId, 2);

        ArgumentCaptor<OrderSubmitted> captor =
            ArgumentCaptor.forClass(OrderSubmitted.class);

        verify(publisher).publishEvent(captor.capture());

        OrderSubmitted event = captor.getValue();
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.productId()).isEqualTo(productId);
        assertThat(event.quantity()).isEqualTo(2);
    }
}
```

Characteristics of this test:

- Needs no Spring context.
- Uses plain Mockito objects.
- Knows internal classes **of its own owning module**, requiring no other module to import implementations.
- Verifies the event passed to the mock publisher, **not** real Spring event dispatch.

This is unit test evidence. `OrdersModuleTests` in Section 9 is what verifies bean wiring and event publication in the module TestContext.

### 10.1. When Should You Avoid Unit-Testing Internal Classes Directly?

If all behavior can be clearly checked via the public `OrderPlacement` contract, contract-based tests are usually more resilient to refactoring. Reserve internal tests for tricky algorithms, invariants, or edge cases awkward to verify through a module integration test.

**Never turn an internal class `public` just to make tests convenient.** Pick the right package/source set for the kind of test you need.

## 11. Fake Beans via @TestConfiguration and @Import

Sometimes a stateful, explicit fake is cleaner than many Mockito stubs. You can register a fake **only inside the test** using `@TestConfiguration`, rather than placing a `@Component` under `src/main`.

Test file `src/test/java/com/acme/shop/orders/OrdersWithFakeCatalogTests.java`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrdersWithFakeCatalogTests.CatalogFixtureConfig.class)
class OrdersWithFakeCatalogTests {

    @Autowired OrderPlacement orders;

    private static final UUID KNOWN_PRODUCT = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Test
    void usesFakeCatalogThroughPublicInterface(
            PublishedEvents events) {
        UUID orderId = orders.place(KNOWN_PRODUCT, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class CatalogFixtureConfig {

        @Bean
        ProductLookup productLookup() {
            return productId -> KNOWN_PRODUCT.equals(productId);
        }
    }
}
```

This assumes `orders` bootstraps in `STANDALONE` and **no other `ProductLookup` bean** exists in the test context. `@Import` explicitly declares which fixture configuration applies, avoiding accidental scanning of arbitrary helper packages.

### 11.1. Comparing Mocks and Fakes

| Criterion | `@MockitoBean` | `@TestConfiguration` + fake |
|---|---|---|
| Defining responses | `when(...).thenReturn(...)` per test | Fake logic implementing interface |
| Interaction checks | Convenient Mockito `verify(...)` | Must record state/counters if desired |
| Setup cost | Low for simple cases | Grows if fake duplicates substantial logic |
| Reusability | Easy per test class | Shareable within controlled test scope |
| Risk | Stubs diverging from real contract | Fake growing into a second production implementation |
| Verifies provider DB? | No | No, if fake skips real DB |

Do not build an overly clever fake and assume it proves the real database adapter works. Fakes test **consumer logic under controlled responses**.

### 11.2. Avoid Mixing Competing Bean Definitions Unnecessarily

Avoid combining in the same test:

- `@MockitoBean ProductLookup`;
- a fake `@Bean ProductLookup`;
- a real bean from `catalog` loaded via a wide bootstrap mode;

unless you **intend it and fully understand override/qualifier rules**. Multiple candidates or unexpected overrides can cause tests to run against the wrong collaborator.

## 12. Choosing Bootstrap Modes Without Dragging Fixtures into Production

`@ApplicationModuleTest` typically provides three scopes:

| Mode | Application Modules in Test | Typical Fixture |
|---|---|---|
| `STANDALONE` (default) | Module under test | Mock/fake external-module collaborators |
| `DIRECT_DEPENDENCIES` | Module under test and direct dependencies | Can use real beans, DB/fixtures for involved modules |
| `ALL_DEPENDENCIES` | Module under test and transitive dependencies | Use only when a real multi-tier integration chain is needed |

Test modes **do not alter production dependencies** and grant no permission to use another module's `internal` packages.

### 12.1. When Using DIRECT_DEPENDENCIES

For example, orders directly depends on catalog:

```java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersWithRealCatalogTests {
    // Provide real catalog beans and data, then assert behavior.
}
```

This test may load real catalog beans and need a DataSource, JPA migrations, or a matching test environment. **Do not use `@MockitoBean` for catalog here** if the goal is verifying wiring and behavior of catalog's real implementation.

### 12.2. When Using ALL_DEPENDENCIES

If `catalog` depends on another module, `ALL_DEPENDENCIES` expands to transitive dependencies. Yet an event consumer module like `shipping` **depends on `orders::events` in the reverse direction**; it is not automatically included in every `orders` test just because it consumes events.

Write consumer tests in their own module rather than widening producer scope arbitrarily.

### 12.3. Fixtures Are Not a Cure for Architectural Bugs

If `orders` depends on `catalog.internal.DatabaseProductLookup`, adding a fake or `@MockitoBean` for that implementation class does not make the dependency valid. Fix production code to use `catalog.ProductLookup` and re-verify with `ApplicationModules.verify()`.

## 13. Other Modules' Tests Should Not Import Internal Fixtures

Suppose a `shipping` test wants to create an order to trigger its listener. A tempting but dangerous shortcut:

```java
// Pattern TO AVOID in shipping module tests:
import com.acme.shop.orders.internal.OrderRepository;
import com.acme.shop.orders.internal.DefaultOrderPlacement;
```

Where classes are Java-accessible, the test may compile. Yet it couples shipping tests to orders's implementation, breaking whenever orders refactors while **the event contract stays identical**.

### 13.1. Replace with an Event Contract Factory

File `src/test/java/com/acme/shop/shipping/ShippingEvents.java`:

```java
package com.acme.shop.shipping;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;

// Fixture owned by shipping tests; uses only the public event contract.
final class ShippingEvents {

    private ShippingEvents() {}

    static OrderSubmitted submitted(UUID orderId) {
        return new OrderSubmitted(
            orderId, UUID.randomUUID(), 2
        );
    }
}
```

Shipping tests can publish this event directly without knowing how orders persists entities.

### 13.2. What If Real Production Data Is Needed?

If the goal is testing an **integration** flow from orders to shipping with committed data, the test can:

- Call the public `OrderPlacement` use case.
- Prepare test data via APIs/fixtures validly exposed by the owning module.
- Use scoped/owned database seeding in integration tests with proper cleanup.
- Read final state via public query APIs or intentional observable mechanisms.

Never grant consumer tests license to write directly to `orders` tables and treat that as a module contract. Integration tests may inspect deeper data when necessary, yet must document why and their boundaries.

### 13.3. Shared Fixtures Do Not Mean Shared Implementations

If multiple tests need a factory for `OrderSubmitted`, create a **test-only event contract fixture** with clear ownership and API. Avoid exporting orders's internal repositories/entities under a "test fixtures" label.

Better: share builders producing **public contract values**, and keep implementation helpers inside the owning module's test scope.

## 14. Test Sources Have Dependencies Too: How Far Does verify() Protect?

This is easily overlooked. A project can have:

```text
src/main/java/com/acme/shop/shipping
    -> uses only orders::events

src/test/java/com/acme/shop/shipping
    -> imports orders.internal.OrderRepository
```

If architecture tests analyze primarily the production model/classes, violations inside **test sources** may not be reported as expected. Actual coverage depends on how Spring Modulith/ArchUnit imports classes and configures test/build classpaths.

**Never claim:** `ApplicationModules.of(...).verify()` automatically enforces production rules on **every test helper** and every `src/test` class.

### 14.1. Two Policy Layers Are Needed

**Layer A: Production boundaries (mandatory).**

Use `ApplicationModules.verify()` to check module dependencies in the application model, including `internal`, `allowedDependencies`, and cycles.

**Layer B: Dependency hygiene for tests (per team goals).**

If you want to forbid module A's tests from importing `B.internal`, add an explicit rule over test classes/source sets, or check package imports and build dependencies appropriately. Separate ArchUnit rules or test package structure checks can be used, provided you verify **the exact set of classes analyzed**.

### 14.2. Why Not Simply "Forbid All Internal Imports in Tests"?

Unit tests belonging to **the owning module** may need package-private types in `orders.internal` to verify internal algorithms. Forbidding all `internal` imports would break legitimate internal unit testing.

A sounder policy:

- Tests in **the same module** may test internal implementations of that module.
- Tests in **other modules** should not access external implementation packages.
- Cross-module integration tests prefer APIs/named interfaces; special exceptions must be documented and kept in test scope without opening production APIs.
- Shared fixtures contain only owner-approved contracts/data with controlled build artifacts.

### 14.3. A Passing Architecture Test Does Not Prove Good Fixtures

Even if a rule banning cross-module internal imports passes, fixtures can still:

- Hold unreset static state.
- Mutate shared DB state without cleanup.
- Stub unrealistic responses.
- Inject fake Spring beans into the wrong context.
- Depend on execution order or timezone.
- Assert only context startup instead of business outcomes.

Hence code review, data isolation, and real behavioral assertions remain essential.

## 15. Verifying Production Boundaries with ApplicationModules.verify()

Place the architecture test in the application's root package:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesProductionModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check enforces structural rules supported by Spring Modulith, typically:

- Module dependency cycles.
- Access to types in another module's internal API.
- Dependency edges violating declared `allowedDependencies`.

### 15.1. Verifying Module Discovery

You can add:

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

If root package or module detection is customized, adjust assertions to match reality. A passing architecture test when a protected module wasn't detected is incomplete evidence.

### 15.2. Negative Test for Boundaries

On a practice branch:

1. Create a `public` Java type in `catalog.internal`.
2. In **production source** `orders`, add a field or constructor parameter using that type.
3. Run the architecture test; expect an internal violation to be reported.
4. Remove the bad dependency and use `catalog.ProductLookup`.
5. Re-run the architecture test.
6. Confirm orders's fixtures **do not become a reason** to open a new public API on catalog.

Adding only an unused `import` line may not create a detectable bytecode dependency, so the test needs a real type reference.

## 16. Testing Event Producers: Fixtures Must Not Mix Consumer Implementations

`OrdersModuleTests` in Section 9 uses `PublishedEvents` to assert the producer emitted one `OrderSubmitted`. It **does not need** shipping's listener inside its test context.

This keeps fixture boundaries crisp:

- Orders fixtures supply inputs and stub `ProductLookup`.
- Events publish for real via Spring events in the test context.
- Consumer shipping has its own test verifying event-handling logic.
- Databases/transactions are tested at the appropriate integration layer.

```mermaid
flowchart LR
    OTest["orders module test"] -->|"PublishedEvents"| Contract["OrderSubmitted"]
    Contract -->|"event input"| STest["shipping module test"]
    STest --> DB["DB/transaction integration test"]
```

### 16.1. Producer Fixtures Should Not Instantiate Consumer Repositories

If `OrdersModuleTests` creates `shipping.internal.ShippingRepository` to assert side effects, the producer test crosses boundaries and couples to downstream implementations.

Instead:

- Producer tests: assert event type, count, and payload.
- Consumer tests: assert shipping receives the event.
- Integration tests: assert durable post-commit state if needed.

**Published** differs from **Handled**, and **Handled** differs from **Committed**.

## 17. Testing Consumers via Public Event Contracts

Shipping's observation API:

```java
package com.acme.shop.shipping;

import java.util.UUID;

public interface ShippingStatus {
    boolean received(UUID orderId);
}
```

In-memory implementation at `shipping/internal/ShippingProjection.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.shipping.ShippingStatus;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ShippingProjection implements ShippingStatus {

    private final Set<UUID> ids =
        ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        ids.add(orderId);
    }

    @Override
    public boolean received(UUID orderId) {
        return ids.contains(orderId);
    }
}
```

Listener at `shipping/internal/OnOrderSubmitted.java`:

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

File `src/test/java/com/acme/shop/shipping/ShippingModuleTests.java`:

```java
package com.acme.shop.shipping;

import static org.assertj.core.api.Assertions.assertThat;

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
    void handlesEventWithoutOrdersImplementation() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(
            ShippingEvents.submitted(orderId)
        );

        assertThat(shipping.received(orderId)).isTrue();
    }
}
```

The consumer test uses the `ShippingEvents` fixture from Section 13, importing only `orders.events.OrderSubmitted` through the public named interface. It neither calls nor depends on `orders.internal.DefaultOrderPlacement`.

**Limit:** `@EventListener` in this example uses default synchronous dispatch and in-memory storage. It is not yet proof that shipping created a real shipment or persisted to a database after commit.

## 18. Fixtures and Databases: Who May Create Whose Data?

An integration test may need both catalog and orders data. However, **fixtures inserting directly into another module's tables** easily turn schema knowledge into tight coupling.

### 18.1. Preferred Ways to Seed Data

1. Through the owning module's **public API** when the operation is a valid use case.
2. Through internal seeds/fixtures belonging to the **provider module's test scope**, used in a controlled way in integration setup.
3. Through dedicated test resources or database seeding when testing persistence layers, with documented ownership.
4. Through direct SQL into another module's schema **only when** integration goals genuinely demand it and maintenance cost is controlled.

If your producer/consumer only needs an event contract, **publish the input event directly** in consumer tests instead of constructing an entire orders aggregate in the DB.

### 18.2. Testcontainers Does Not Guarantee Fixtures Are Sound

Testcontainers can supply PostgreSQL/MySQL or matching services. However:

- A green container does not prove migrations are right.
- Successful fixture insertion does not prove transactions commit.
- Calling a repository without asserting outcomes does not prove persistence.
- Shared data across tests can make duplicate/concurrency cases unreliable.
- An H2-backed test cannot automatically substitute for all production PostgreSQL behaviors.

### 18.3. Cleanup and Transactions

In Spring Test, `@Transactional` on a test usually runs inside a transaction rolled back at test completion. While convenient for cleanup, it can alter the behavior of `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener`.

When commit behavior matters:

- Clarify both the producer's transaction **and** the test's transaction.
- Let paths genuinely commit when listeners require after-commit.
- Wait on observable conditions for async consumers.
- Inspect post-commit data with an appropriate mechanism.
- Clean up test data systematically.
- Include rollback and idempotency cases when matching risks exist.

A fixture that "creates enough data for tests to pass" is not yet **proof of transaction correctness**.

## 19. Idempotency and Shared Fixture State

Tests must never depend on leftover state from prior tests. For event-based modules, an in-memory ID set can let tests pass even if a listener handles duplicates multiple times.

Example test with weak assertions:

```java
publisher.publishEvent(event);
publisher.publishEvent(event);

assertThat(shipping.received(orderId)).isTrue();
```

A boolean assertion only proves the ID is present; if each publish inserted a new DB shipment, the boolean could still be `true`.

To prove idempotency:

- Use a business key like `orderId` or `orderLineId` per domain rules.
- Enforce unique constraints/transactions or atomic mechanisms.
- Publish the same event multiple times.
- Check durable row counts/effects **after commit**.
- Add concurrent race tests when multiple workers operate.

### 19.1. Avoid Shared Mutable Static Fixtures

A `static final UUID` shares the same ID across every case; when tests share a DB, they collide.

Prefer:

- Factory methods like `newProductId()` or per-test IDs.
- Immutable data where appropriate.
- Resetting fakes or creating fresh fakes per test.
- Database cleanup rather than JUnit execution order.
- Never sharing one mutable singleton fixture across multiple test classes without explicit lifecycle control.

### 19.2. Watch Out for Parallel Test Execution

A fake using `HashSet` is not thread-safe. Never assume tests run sequentially when CI enables parallel execution.

Use concurrent collections when genuinely needed, or better yet, **share no mutable state across tests**. Thread safety never replaces data isolation.

## 20. Test Resources and Profiles Are Also Part of the Boundary

Not only Java classes—test resources must be isolated too.

```text
src/test/resources/
├── application-test.yml
├── sql/
│   └── catalog-test-data.sql
└── contracts/
    └── order-submitted-example.json
```

These files can serve profile configs, SQL seeds, or event contract fixtures. Yet ensure:

- Test profiles never activate in production.
- No real passwords or sensitive data sit in fixtures.
- SQL test data belongs to the proper schema/provider owner and cleans up cleanly.
- Sample JSON events are compatibility-checked when schemas evolve.
- The build never copies `src/test/resources` into production artifacts.

### 20.1. @TestConfiguration vs @Configuration

A misplaced `@Configuration` class can be picked up unexpectedly by component scanning in tests or even production if placed in the main source set. Spring Boot Test's `@TestConfiguration` is specialized for test configs; keep it in test sources and import it deliberately.

Suitable pattern:

```java
@ApplicationModuleTest
@Import(MyTestConfig.class)
class SomeModuleTests {
    // ...
}

@TestConfiguration(proxyBeanMethods = false)
class MyTestConfig {

    @Bean
    ExternalPort externalPort() {
        return request -> predefinedResponse();
    }
}
```

This is a **fragment**: `ExternalPort`, `request`, and `predefinedResponse()` must be defined for your app. Do not treat it as a standalone copy-paste class.

### 20.2. @TestConfiguration Does Not Mean One Bean Per Method

Because Spring TestContext caches contexts, beans inside `@TestConfiguration` live for the **lifecycle of the context**, not a single test method invocation. Mutable fakes can retain state across methods unless properly reset or refreshed.

Keep fixture state explicit, prefer immutable inputs, and design resets/setups where necessary.

## 21. When Should Test Fixtures Be Shared Across Modules?

Not all fixture duplication is bad. Short local helpers often avoid unwanted coupling.

Consider sharing when:

- Multiple consumer tests rely on the same **public contract**.
- The factory reflects stable contract rules.
- It pulls in no provider entities, repositories, or internal adapters.
- The build publishes a clean **test-only** artifact.
- Contract and fixture changes have a clear owner.

Avoid sharing when:

- The fixture serves only one internal implementation.
- It requires importing `internal` types from multiple modules.
- Helpers hold global state or touch multiple schemas directly.
- Sharing forces changing production modifiers to `public`.
- Different consumers have distinct semantics yet are forced into one "universal builder."

### 21.1. Decision Patterns

| Need | Sensible Handling |
|---|---|
| One orders test needs IDs and quantity | Small fixture in `orders` tests |
| Multiple shipping consumer tests need `OrderSubmitted` | Test-only event factory in shipping or owned shared contract fixture |
| Catalog test needs JPA entities | Catalog internal test fixture, not exported to orders |
| Multiple Gradle projects need public DTO builders | `java-test-fixtures` variant with test-only dependency |
| Production runtime needs the same value object | Put **real production value object** in owning module's API, do not "borrow" a fixture |
| Integration test needs DB data across two modules | Design an integration fixture with explicit boundaries/ownership and cleanup |

Never optimize for "fewer files" above all else. A little local fixture duplication is usually cheaper than an overly broad shared test dependency.

## 22. Common Mistakes to Avoid

### 22.1. Putting Test Fixtures in src/main for Spring Scanning

Consequence: production artifacts ship test fakes/helpers, risking bean ambiguity or wrong runtime behavior. Keep fixtures in test sources and import them intentionally.

### 22.2. Turning Implementations Public for Testing

Keeping `DefaultOrderPlacement` package-private never blocks testing via `OrderPlacement`. Unit tests needing direct access can sit in the same Java package. Never open APIs merely because of test placement.

### 22.3. Letting Module A's Tests Import Module B's Internals

Even when it compiles, tests couple to B's implementation and break when B refactors. Prefer public APIs/event contracts; add test-source hygiene rules if required by the team.

### 22.4. Using @Mock Instead of Spring Mock Beans

Mockito's `@Mock` does not automatically register a bean in `@ApplicationModuleTest`'s context. For constructor injection in Spring tests, use `@MockitoBean` (or the version-compatible API), or `@TestConfiguration` providing a fake.

### 22.5. Choosing ALL_DEPENDENCIES Just to Silence Missing Beans

Widening the mode pulls in extra modules, DataSources, listeners, and infrastructure. Match the test contract: mock collaborators when testing isolated logic, or widen mode when real collaboration is the goal.

### 22.6. Assuming verify() Automatically Checks All Test Code

Never assume `ApplicationModules.verify()` covers every class in `src/test`. If test-source dependency boundaries are mandatory, define and verify explicit scope rules.

### 22.7. Producer Tests Using Consumer Repositories for Assertions

This mixes responsibilities and fixtures. Separate producer event tests, consumer tests, and integration tests for final state.

### 22.8. Using Stateful Singleton Shared Fixtures

Results become order- or concurrency-dependent and flaky. Use per-test IDs, state resets, and cleanup.

### 22.9. Assuming Green Testcontainers Means Valid Data

False. Containers provide only the environment. Assert schemas, data, and transaction boundaries per real risks.

### 22.10. Thinking Every Fixture Must Become a Shared Library

Unnecessary. Local fixtures clarify ownership and prevent wide test coupling; share only when benefits clearly outweigh coupling costs.

## 23. Evidence Matrix for Fixture and Production Boundaries

| ID | Contract or Risk | Verification | Valid Conclusion |
|---|---|---|---|
| ARCH-01 | No dependencies from orders into `catalog.internal` | `ApplicationModules.verify()` | Production module boundary passes |
| ARCH-02 | `shipping` uses only `orders::events` | `allowedDependencies` + `verify()` | Modeled type/module dependencies valid |
| ARCH-03 | No module cycles | `verify()` | Graph has no cycles under analyzed rules |
| TEST-01 | Orders tests use only public catalog APIs | Code review / test-source dependency rule | Fixtures do not rely on catalog implementation |
| TEST-02 | Test fixtures are not packaged into runtime | Build dependency / artifact inspection | Production artifact omits test code/resources |
| TEST-03 | Mockito mocks/fakes exist only in intended test contexts | Test bootstrap / bean assertions | Collaborator beans supplied per test goal |
| ORD-01 | Invalid input rejected | Orders module test | No publish, no catalog call |
| ORD-02 | Right event count and payload | `PublishedEvents` | Producer emitted right event in test |
| SHIP-01 | Consumer handles input event | Shipping module test | Listener updates observable state |
| DB-01 | Post-commit data is accurate | DB/transaction integration test | Durable state matches contract |
| DB-02 | Duplicate events cause no wrong side effects | Idempotency/concurrency integration | No duplicates per business key |
| CI-01 | All required checks run on latest revision | CI reports / required checks | No essential test groups skipped |

This table is an **evidence-building plan**. It is not an execution report from a specific repository.

## 24. CI Quality Gate Protecting Both Sides of the Boundary

A pipeline should protect simultaneously:

1. **Production architecture boundaries:** module graph and public/internal APIs.
2. **Test/source-set boundaries:** fixtures do not leak into production artifacts and cross-module test imports are controlled.
3. **Behavioral/integration correctness:** concrete assertions on use cases, events, and databases/transactions.

```mermaid
flowchart TD
    PR["Pull request / commit"] --> ARCH["Module discovery + verify()"]
    PR --> BUILD["Compile main/test + check source-set boundaries"]
    ARCH --> GATE1{"Architecture and packaging PASS?"}
    BUILD --> GATE1
    GATE1 -->|No| FIX["Block merge, fix root cause"]
    GATE1 -->|Yes| MOD["@ApplicationModuleTest + contract tests"]
    MOD --> INT["Event / DB / transaction integration"]
    INT --> GATE2{"Required checks pass with no skips?"}
    GATE2 -->|Yes| REVIEW["Eligible for review/merge"]
    GATE2 -->|No| FIX
```

Jobs can run in parallel when CI cost favors it. The goal of "architecture first" is **prioritizing evidence and failing fast**, not relying on JUnit method execution order.

### 24.1. Illustrative Build Commands

```bash
# Maven: specific architecture test when configured with JUnit/Surefire
./mvnw -Dtest=ModuleArchitectureTests test

# Maven: phases through verify per project plugins/profiles
./mvnw verify

# Gradle: run specific architecture test
./gradlew test --tests "com.acme.shop.ModuleArchitectureTests"

# Gradle: run tests configured in the test task
./gradlew test
```

These commands only illustrate gate layout. Do not infer all integration tests ran; if Maven Failsafe/profiles or a Gradle `integrationTest` task exists, CI must invoke them explicitly.

### 24.2. Checking That Fixtures Are Not Packaged into Production

Depending on Maven/Gradle, inspect:

- Source sets and classpaths for main/test/testFixtures.
- Which dependencies are strictly in testImplementation/test scope.
- Whether JAR/Boot JAR accidentally includes `OrderFixtures`, `@TestConfiguration`, or SQL test data.
- Whether production bean scanning is overly broad.
- Whether any `src/main/.../test` package contains test-only helpers.

This is **artifact/build verification**, which cannot be replaced by a single `ApplicationModules.verify()` call.

### 24.3. Regression Gates Must Catch Real Faults

On a test branch:

- Add a production field in orders using `catalog.internal.ProductRepository` → architecture test must fail.
- Move `OrderFixtures` into `src/main/java` and wire it as a production bean → packaging/quality policy must fail per configured rules.
- Break producer event `quantity` → `PublishedEvents` assertion must fail.
- Remove shipping listener → consumer test must fail.
- Introduce duplicate DB side effects → idempotency integration test must fail.

After negative testing, revert and verify required checks pass on **the commit to be merged**. Never leave negative-test violations in production.

## 25. Review Workflow for a New Test Fixture

When a PR introduces a fixture, ask:

**Question 1 — Is it truly test-only?** If so, why would it live in `src/main`?

**Question 2 — Who owns the fixture?** Which module does it serve, or is it an owner-shared contract factory?

**Question 3 — Which types does it import?** Does it touch another module's implementation/internal package?

**Question 4 — What does the test aim to prove?** Public behavior, internal algorithm, real bean wiring, or DB transactions?

**Question 5 — Is the source set right?** Does it appear only at test compile/test runtime, or get packaged into artifacts?

**Question 6 — Is a `public` modifier needed?** Or is a package-private class/helper in the matching Java package enough?

**Question 7 — How are fake Spring beans registered?** Are `@MockitoBean`, `@TestConfiguration`, and `@Import` clearly scoped?

**Question 8 — Does the fixture hold shared state?** Are there resets, unique IDs, and cleanup?

**Question 9 — Which rules govern test sources?** What does `verify()` currently check, and are extra rules needed for cross-module test imports?

**Question 10 — Are evidence layers sufficient?** Are producer tests, consumer tests, and database/integration tests placed in the right modules asserting relevant contracts?

**Question 11 — Does CI run the test?** What do revision reports, counts, skips, artifact inspection, and required checks show?

If any question lacks a clear answer, note the verification limit before declaring the fixture or module boundary sound.

## 26. Hands-On Exercise: From Production-Mixed Fixtures to Bounded Fixtures

**Context:** build `com.acme.shop` with `catalog`, `orders`, and `shipping` as above. The goal is to redesign fixtures so each module verifies its own responsibilities without exposing implementations to other modules.

### Part A — Set Up Valid Application Modules

1. Place `ShopApplication` in the root package.
2. Create public interface `catalog.ProductLookup`.
3. Create public interface `orders.OrderPlacement` and package-private `orders.internal.DefaultOrderPlacement`.
4. Create `orders.events.OrderSubmitted` and expose `@NamedInterface("events")`.
5. Configure `orders` to depend only on `catalog`; `shipping` only on `orders::events`.
6. Draw the graph and explain each edge's direction.

### Part B — Separate Fixtures from Production

1. Create `OrderFixtures` under `src/test/java/com/acme/shop/orders`.
2. Ensure no `@Component` or test resource targets production.
3. Create unit tests under `src/test/java/com/acme/shop/orders/internal` invoking the package-private constructor.
4. Do not turn `DefaultOrderPlacement` public just so another package's JUnit class can call it.
5. Inspect build artifacts after compile/package to confirm fixtures are absent from the runtime JAR.

### Part C — Module Tests and Fakes

1. Write `@ApplicationModuleTest` STANDALONE for orders.
2. Use `@MockitoBean ProductLookup` or the version-compatible annotation to mock the external collaborator.
3. Assert event payload with `PublishedEvents`; add negative tests for quantity and unknown products.
4. Write another test using `@TestConfiguration` and `@Import` to register a fake implementing the public interface.
5. Do not register duplicate mock and fake beans in the same context without a clear reason.

### Part D — Cross-Module Fixture Hygiene

1. Write `ShippingEvents.submitted(orderId)` in shipping's test package, using only `orders.events.OrderSubmitted`.
2. Write a shipping module test publishing the event and asserting `ShippingStatus.received(orderId)`.
3. Try importing an `orders.internal` type in a shipping test; explain why that is undesirable test coupling even if Java permits it.
4. Design a dedicated rule checking test-source dependencies if required by team standards.
5. Ensure orders repositories are not made public just so shipping fixtures work.

### Part E — Database, Transactions, and CI

1. If using persistence, add catalog/orders database integration tests with owner-managed test data.
2. Test transaction commit/rollback, migrations, and unique constraints around real risks.
3. For async/after-commit events, wait on observable conditions instead of fixed sleeps.
4. Place `ApplicationModules.verify()` in the CI gate.
5. Verify fixtures are excluded from production artifacts.
6. Intentionally add a bad internal dependency to confirm the architecture gate turns red; fix and re-run.
7. Record report: revision, packages/source sets, detected modules, mocks/fakes used, executed/skipped tests, and missing evidence.

**Completion criteria:** production public APIs do not expand solely for tests; fixtures stay in test scope with clear owners; module tests use public contracts; architecture verification guards production dependencies; event/DB tests observe real outcomes; and CI catches targeted faults.

## 27. Review Questions

**1. How do test fixtures differ from production code?**

Fixtures supply data, stubs, fakes, or configs for verification; production code implements contracts the live application must uphold.

**2. Can a test in `src/test/java` sharing the same package name as a package-private class access that class?**

Yes, provided it shares the exact Java package and the type is on the test compile classpath. Separate source sets do not turn package-private visibility into a cross-module public API.

**3. Why shouldn't `DefaultOrderPlacement` be made `public` just for testing?**

Because testing via the public `OrderPlacement` contract or unit tests in the same internal package suffices; opening implementations enlarges the production dependency surface.

**4. Does `@ApplicationModuleTest` automatically allow test code to use every internal package of other modules?**

No. Bootstrap scope and architectural dependency rights are distinct; test imports also require dedicated policies and source-set checks.

**5. Why doesn't `@Mock` automatically replace a Spring bean in a module test?**

`@Mock` creates a plain Mockito object without registering a bean in Spring TestContext. You need `@MockitoBean`, `@MockBean` in older versions, or test configuration supplying a fake.

**6. When should `@TestConfiguration` be used?**

When registering clearly scoped test-only beans or configuration, typically paired with `@Import`, instead of putting fakes into production component scans.

**7. Does using `DIRECT_DEPENDENCIES` make a dependency into `catalog.internal` valid?**

No. The mode only widens which modules load into Spring TestContext; `ApplicationModules.verify()` still checks source/module boundaries.

**8. Does `ApplicationModules.verify()` automatically scan every `src/test` class?**

Do not assume so. Coverage depends on the model, classpath, and analysis setup; controlling test-source dependencies requires explicit rules/checks.

**9. Why should shipping module tests construct `OrderSubmitted` directly from the contract?**

To test the consumer independently without coupling to orders's repositories, entities, or implementations.

**10. Is `PublishedEvents` enough to prove shipping wrote to the database properly?**

No. It only verifies the event was emitted in the test. Consumer handling and post-commit persistence require separate tests.

**11. What risk comes from a fixture using one fixed static ID?**

When sharing a database/state or running tests in parallel, cases collide and flake; prefer unique IDs per test and data isolation.

**12. Why doesn't Testcontainers replace transaction assertions?**

Containers supply the DB environment, yet tests still need to exercise commit/rollback paths and assert constraints/final data.

**13. What does a build artifact check protect that `verify()` does not directly guard?**

It detects test-only code/resources accidentally packaged into production JARs or test dependencies leaking onto the runtime classpath.

**14. When should Gradle's `java-test-fixtures` be used?**

When multiple **Gradle projects** need shared test fixtures managed via a dedicated variant; not every Spring Modulith application module is a separate Gradle project.

**15. Why can a shared fixture make tests brittle?**

It can pull in dependencies on internal types, hold global state, or force multiple consumers to rely on an ambiguously owned helper.

**16. Which groups of evidence are needed to protect fixture and production boundaries?**

At minimum: architecture verification, build/source-set checks, module behavioral tests and appropriate integration tests, plus CI required checks on the active revision.

## Conclusion

**Boundaries between test fixtures and production packages** must be guarded at both the **source-set/build level** and the **application module level**. Fixtures belong strictly in test scope, under a clear owning module, using public APIs or named interfaces when crossing module boundaries. Owning-module tests can exercise package-private implementations within the same Java package without opening public production APIs.

For trustworthy evidence, use `ApplicationModules.verify()` to check production model dependencies, `@ApplicationModuleTest` with intentionally registered mocks/fakes for behavior, producer/consumer tests for event contracts, database/transaction integration tests for durable state, and build artifact checks to keep fixtures out of production. Placing these checks in a **CI quality gate** lets both module architecture and test quality evolve without sacrificing boundaries for fixture convenience.
