# Do Shared Test Utilities Blur Module Boundaries?

**They can.** Shared test utilities reduce duplication and keep setup for data, events, mocks, or containers consistent. Yet if a "convenient everywhere" helper forces `shipping` tests to import `orders.internal.OrderRepository`, or if a test fake is placed in `src/main` and becomes a production Spring bean, it **blurs application module boundaries** rather than helping testing.

The real question is not "should we use shared utilities?", but: **which contracts do they share, who owns them, which classpath do they live on, and which boundaries do they let tests cross?**

In **SPRING_MODULITH_VERIFICATION_TESTING**, we verify Spring Modulith architectural boundaries with `ApplicationModules` and dependency rules, combine them with `@ApplicationModuleTest`, producer–consumer event tests, database/integration testing, and a **CI quality gate**. A good utility makes tests easier to write **without producing false evidence** about dependency permissions, wiring, or runtime outcomes.

This lesson belongs to the **Module boundaries** chapter and focuses on test utilities reused across tests or modules; we neither condemn all sharing nor rubber-stamp any "test helper" merely because it sits under `src/test`.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **when a shared test utility helps** and **when it hides cross-module coupling**.
2. Distinguish **application module**, **Java package**, **source set/build artifact**, and **Spring TestContext** boundaries.
3. Spot dangerous patterns: helpers importing another module's `internal` package, base test classes booting the whole application, global mutable fixtures, and utilities misplaced in `src/main`.
4. Design small test utilities with **clear ownership**, constructing inputs or events solely from **public APIs/named interfaces**.
5. Distinguish owning-module internal utilities from **shareable contract fixtures**.
6. Write `@ApplicationModuleTest` cases using `@MockitoBean` or `@TestConfiguration` without opening production implementations.
7. Pair `ApplicationModules.verify()` with supplementary rules if the organization wants to govern test-source dependencies as well.
8. Test producers and consumers independently without letting utilities hide multi-step orchestration inside one method.
9. Manage database fixtures, transactions, Testcontainers, test IDs, and shared state to prevent flaky tests.
10. Design a quality gate verifying architecture, test-source hygiene, artifact packaging, and real behavior.

## 2. Direct Answer: What Is Shared Is What Matters

Compare three very different examples:

**Conditionally safe sharing:** a utility takes a `UUID` and returns `OrderSubmitted`—a record in the published `orders::events` named interface. The utility knows nothing of producer implementations and writes nothing to a database.

**Questionable sharing:** a utility calls `orders.internal.OrderRepository`, constructs a JPA entity, and hands that entity to shipping tests. Consumer tests become coupled to orders's schema and storage.

**Dangerous sharing:** a shared base class annotated with `@SpringBootTest` loads all modules and auto-registers dozens of mocks/fakes. A test named `ShippingModuleTests` may pass via out-of-scope beans without anyone noticing, masking module boundary drift.

### 2.1. Five Conditions for a Relatively Safe Shared Utility

| Condition | Check Question | Positive Sign |
|---|---|---|
| **Ownership** | Who maintains the helper when contracts change? | Clear owning module/team |
| **Surface** | Which types does the helper depend on? | Needed public APIs or named interfaces |
| **Scope** | Where is the helper packaged? | Test source / test-only artifact |
| **Behavior** | What does the helper do? | Creates transparent fixtures without hiding business flows |
| **Evidence** | What does the test actually assert? | Explicit outcomes/events/state, not just calling the helper and assuming correctness |

If any of these five questions lacks a clear answer, revisit the utility before spreading it across modules.

### 2.2. Three Reuse Levels to Prefer

1. **Local to a test class/module:** best default for module-specific data and behavior.
2. **Shared along public contracts:** appropriate when many tests build the same stable payload/value object.
3. **Intentional test infrastructure:** container setup, HTTP stubs, integration data with clear versioning/lifecycle; never masquerading as domain APIs.

A modest amount of simple fixture duplication is often **an acceptable cost** to keep boundaries crisp.

## 3. Four Boundaries to Keep Separate

| Boundary | Unit | Tool or Rule | What It Does Not Guarantee |
|---|---|---|---|
| **Java package** | `public`, package-private | Java compiler | Public module API |
| **Spring Modulith application module** | Module, API, named interface, dependency edge | `ApplicationModules.verify()` | Every test-source import is checked |
| **Build / source set** | `src/main`, `src/test`, `testFixtures` | Maven/Gradle classpath/artifact | Business correctness or test isolation |
| **Spring TestContext** | Beans loaded/overridden | `@ApplicationModuleTest`, `@MockitoBean`, `@Import` | Production dependencies are valid |

For instance, a test under `src/test/java/com/acme/shop/orders/internal` can call a package-private class in `orders.internal`. That is **valid Java access for the owner's tests**, not permission for module `shipping` to import that class.

Meanwhile, if a helper uses `orders.events.OrderSubmitted` from a published named interface, shipping's dependency on that contract can be architecturally valid, while test-source and build policies still require explicit attention.

### 3.1. A Two-Tier Graph

```mermaid
flowchart LR
    subgraph Production["Production modules"]
        O["orders"] --> C["catalog"]
        S["shipping"] --> EV["orders::events"]
    end
    subgraph Test["Test-only"]
        OT["orders tests"] --> OF["Orders fixture"]
        ST["shipping tests"] --> SF["Shipping event samples"]
        SF --> EV
    end
```

We want utilities to **serve** a module test, not accidentally create a `shipping → orders.internal` edge in test code and then pressure production to open an API just to keep the helper working.

## 4. Running Example: catalog, orders, and shipping

Application `com.acme.shop` has three application modules:

- `catalog` owns product data and exposes `ProductLookup`.
- `orders` checks products through catalog's public API and publishes `OrderSubmitted`.
- `shipping` receives the event and records handling requests.

Minimal production layout:

```text
src/main/java/com/acme/shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java
│   └── internal
│       └── JpaProductLookup.java       # hypothetical implementation
├── orders
│   ├── package-info.java
│   ├── PlaceOrder.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       ├── DefaultPlaceOrder.java
│       └── OrderRepository.java       # hypothetical persistence
└── shipping
    ├── package-info.java
    ├── ShippingStatus.java
    └── internal
        ├── OnOrderSubmitted.java
        └── ShippingProjection.java
```

And an owner-organized test layout:

```text
src/test/java/com/acme/shop
├── ModuleArchitectureTests.java
├── orders
│   ├── OrdersModuleTests.java
│   ├── OrderInputSamples.java
│   └── internal
│       └── DefaultPlaceOrderUnitTests.java
├── shipping
│   ├── ShippingModuleTests.java
│   └── ShippingEventSamples.java
└── testing
    └── Uuids.java                    # only if genuinely needed across tests
```

`JpaProductLookup` and `OrderRepository` are hypothetical adapters in the tree, left unimplemented. Runnable module test code below uses mocks for catalog and an in-memory projection for shipping.

### 4.1. Public APIs and Event Contracts

Desired production edges:

```mermaid
flowchart LR
    O["orders"] -->|"ProductLookup"| C["catalog"]
    S["shipping"] -->|"OrderSubmitted"| E["orders::events"]
```

Notice: `shipping` consumes events published by orders, yet orders imports no shipping implementation. That is why shipping tests can construct input events **from the public contract** rather than creating an orders aggregate inside a repository.

## 5. Bad Pattern: A SharedShopTestUtils That Knows Every Implementation

An overused helper often starts "for convenience":

```java
// INTENTIONALLY WRONG: helper depends on implementations of multiple modules.
package com.acme.shop.testing;

import com.acme.shop.catalog.internal.ProductJpaRepository;
import com.acme.shop.orders.internal.OrderRepository;
import com.acme.shop.shipping.internal.ShippingRepository;

public class SharedShopTestUtils {

    // createProductViaRepository(...)
    // createOrderAggregateViaRepository(...)
    // createShipmentViaRepository(...)
    // assertEverythingWasSaved(...)
}
```

The three repositories are hypothetical names to analyze the anti-pattern, not production files to create for the main example.

### 5.1. How Does It Blur Boundaries?

- Shipping tests gain direct knowledge of orders's and catalog's repositories.
- An implementation change in catalog breaks shipping test compilation even when public contracts stay identical.
- Fixtures can write data bypassing the owning module's invariants and use cases.
- Transaction boundaries blur: helpers may flush/commit on behalf of production code.
- A test calling `setupEverything()` and `assertEverything()` hides **which execution path was actually verified**.
- Teams feel tempted to move repositories from `internal` to public packages "so test code can use them."
- If placed under `src/main`, the helper also risks shipping inside production artifacts.

### 5.2. Is It Safe Simply Because the Helper Lives Under src/test?

**No.** Test code still carries type dependencies and can couple to implementations. `ApplicationModules.verify()` typically targets the production application module model; **do not assume** it checks every class in `src/test` with the same scope as production code.

A project can pass `verify()` while shipping tests import `orders.internal.OrderRepository`. That is why test-source hygiene may need a dedicated rule.

### 5.3. The Right Remedy Is Not Widening Production APIs

Never do this:

```java
package com.acme.shop.orders;

// Moving repository to root API solely for test imports: avoid this.
public interface OrderRepository {
    // ...
}
```

Instead, clarify the test's goal:

- Need an input event? **Construct the record from the public event contract.**
- Need a real order placed? **Call orders's public use case.**
- Need to test orders JPA mapping? **Put integration tests within orders's scope.**
- Need multi-module setup simultaneously? **Design an integration fixture with explicit ownership, setup, and cleanup**, without making it a public runtime API.

## 6. Source Sets: Shared Fixtures Belong in Test Scope

In a standard Java project:

```text
src/main/java      # production
src/main/resources # production
src/test/java      # tests and test-only helpers
src/test/resources # test data/config
src/testFixtures/java  # only if the build supports this source set
```

### 6.1. src/main Is No Place for Test-Only Fakes or Factories

Never put `FakeCatalog` with `@Component` in `src/main` merely because a Spring Boot test missed a bean. It can be picked up by production component scanning, cause bean ambiguity, or alter application behavior.

Production contracts belong in main:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

Whereas test-only fakes belong in `src/test` or a controlled test-fixtures artifact.

### 6.2. src/test Has No Automatic "Special Architectural Exemption"

The Java compiler knows only classpath and visibility. Test sources can access a Java `public` type in `orders.internal` if it is on the classpath. **Spring Modulith boundaries** do not magically turn Java into compile-time access control for every test reference.

Hence code review and test-source dependency rules remain vital.

### 6.3. testFixtures Exists at the Build Level

Gradle's `java-test-fixtures` provides a dedicated variant for sharing test utilities across **Gradle projects**. It does not mean every package-based Spring Modulith application module is a Gradle project.

Keep the two concepts distinct:

- **Application module:** business boundary recognized by Spring Modulith.
- **Gradle/Maven module/project:** build and artifact dependency unit.

Build structure and application module structure may align, though they do not have to.

## 7. Ownership Rules: Who Owns a Fixture?

Suppose a helper constructs `OrderSubmitted`. There are three choices:

1. `shipping` owns the helper because only shipping tests need that event input.
2. `orders` owns **contract samples** if multiple consumers share the same canonical payload.
3. A dedicated test-contracts artifact owns the factory if the project has **multiple build projects** and an explicit sharing policy.

Never let an arbitrary `testing.shared` package own event samples, JPA entities, HTTP stubs, DB repositories, and Spring context boot utilities all at once.

### 7.1. Ownership Guidance Table

| Utility / Fixture | Appropriate Owner | Share Broadly? |
|---|---|---|
| `OrderInputSamples` creating UUID/quantity | Orders tests | Usually no |
| `OrderSubmittedSamples` building only public event records | Orders contract tests or consumer tests | Possibly, if duplication is clear |
| `ProductEntityFactory` building internal JPA entities | Catalog internal tests | Not by default |
| `ShippingProjectionFactory` building internal state | Shipping tests | Not by default |
| PostgreSQL container lifecycle helper | Integration-test infrastructure | Possibly, with lifecycle/versioning |
| Authenticated HTTP test client | API/integration test infrastructure | Possibly, if it hides no business logic |
| `AllModulesTestBase` with all beans and mocks | Discouraged by default | High risk |
| Generic `Uuids.newId()` | Inline `UUID.randomUUID()` works fine | Usually needs no shared library |

### 7.2. Evaluating Real Reuse Value

A three-line helper wrapping `UUID.randomUUID()` can make code harder to trace without saving meaningful effort. Do not invent an abstraction just because two tests invoke the same constructor.

A factory encoding **valid contract defaults**, updated alongside the event schema and reused across dozens of consumer tests, can deliver real value.

## 8. Minimal Production Files Used in the Example

Orders public API:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface PlaceOrder {
    UUID place(UUID productId, int quantity);
}
```

Event contract:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

Exposing named interface `orders::events`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Permitting orders to use catalog:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

Constraining shipping:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

### 8.1. Why Does allowedDependencies Not Allow Every Import?

`allowedDependencies = "catalog"` lets orders use catalog's public API **but does not let** orders use `catalog.internal.ProductRepository`.

Likewise, `shipping` may only use `orders::events` in the example design, never `orders.internal.DefaultPlaceOrder`.

**Named interfaces and dependency policies are two independent checks:** whether the subpackage is exposed, and whether the source module is allowed to depend on that interface.

## 9. Orders Implementation Needs No public Modifier Just for Tests

File `orders/internal/DefaultPlaceOrder.java`:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.PlaceOrder;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultPlaceOrder implements PlaceOrder {

    private final ProductLookup products;
    private final ApplicationEventPublisher events;

    DefaultPlaceOrder(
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

The implementation is package-private in `orders.internal`. Contract tests inject `PlaceOrder` in the module root package, while internal algorithm unit tests can live in **the same `orders.internal` package**.

Do not change this class to `public` solely so a generic shared helper in another package can invoke its constructor.

### 9.1. Demo Has No Persistence Yet

The example only validates inputs, calls catalog, and publishes an event. `OrderSubmitted` represents **an accepted request in the demo**, not that an order was saved or a transaction committed. Tests below must state this exact scope.

## 10. Local Utility: OrderInputSamples

File under `src/test/java/com/acme/shop/orders/OrderInputSamples.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;

final class OrderInputSamples {

    private OrderInputSamples() {}

    static UUID productId() {
        return UUID.randomUUID();
    }

    static int validQuantity() {
        return 2;
    }
}
```

Good traits:

- Package-private, not forced `public` for other modules.
- Lives strictly in test sources, not a production component.
- Imports no types from `catalog.internal` or `shipping.internal`.
- Generates fresh IDs so tests stay independent when using data.
- Every method makes sense for **orders tests**, without trying to handle the whole application.

If a helper method is trivial and used in one test, inlining `UUID.randomUUID()` is completely fine. There is no requirement to build utilities for every fixture.

### 10.1. An Easy-to-Hit Anti-Pattern

```java
// Do not put in orders helpers:
static OrderEntity persistedOrder(
        ProductJpaEntity product,
        ShippingProjection projection) {
    // ...
}
```

That helper combines internal types from three distinct modules, coupling test code to implementations and data ownership. Separate each fixture by its owning module.

## 11. @ApplicationModuleTest with Public APIs and Mocked Collaborators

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

    @Autowired PlaceOrder orders;

    @MockitoBean ProductLookup catalog;

    @Test
    void publishesEventForKnownProduct(PublishedEvents published) {
        UUID productId = OrderInputSamples.productId();
        when(catalog.exists(productId)).thenReturn(true);

        UUID orderId = orders.place(
            productId,
            OrderInputSamples.validQuantity()
        );

        assertThat(published.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });

        verify(catalog).exists(productId);
    }

    @Test
    void rejectsMissingProductWithoutEvent(
            PublishedEvents published) {
        UUID productId = OrderInputSamples.productId();
        when(catalog.exists(productId)).thenReturn(false);

        assertThatThrownBy(() -> orders.place(productId, 2))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessage("Unknown product");

        assertThat(published.ofType(OrderSubmitted.class)).isEmpty();
        verify(catalog).exists(productId);
    }

    @Test
    void rejectsInvalidInputBeforeCallingCatalog(
            PublishedEvents published) {
        assertThatThrownBy(() ->
            orders.place(OrderInputSamples.productId(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order item");

        verifyNoInteractions(catalog);
        assertThat(published.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

The test:

- Uses `@ApplicationModuleTest`, defaulting to `STANDALONE`.
- Injects **public contract `PlaceOrder`** instead of the internal implementation.
- Uses `@MockitoBean` for catalog module's **public API `ProductLookup`**.
- Keeps real Spring `ApplicationEventPublisher` so `PublishedEvents` observes events.
- Asserts behavior and payloads, not just context startup.
- Needs neither shipping nor shipping's repository loaded.

**Version condition:** `@MockitoBean` in `org.springframework.test.context.bean.override.mockito` requires a Spring Framework version supporting this API (6.2+). In some older Spring Boot 3.x projects, the corresponding mechanism is `@MockBean`. Pick according to your actual version; never stack both annotations on the same bean.

### 11.1. Did the Utility Hide Anything?

`OrderInputSamples.productId()` only generates an ID; it never calls catalog, writes a database, or publishes events. Each test clearly displays `when`, `orders.place`, and `assertThat`. This is how a helper **avoids hiding the flow under verification**.

Conversely, a helper like `ShopTestUtils.placeApprovedOrderAndCheckEverything()` leaves readers guessing which logic was mocked, which beans ran for real, which events were asserted, and which transactions committed.

## 12. Unit Testing Internal Classes Owned by the Module

A test can exercise `DefaultPlaceOrder` directly **without** making the class `public` if it sits in the exact Java package:

```text
src/main/java/com/acme/shop/orders/internal/DefaultPlaceOrder.java
src/test/java/com/acme/shop/orders/internal/DefaultPlaceOrderUnitTests.java
```

Example:

```java
package com.acme.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;
import org.springframework.context.ApplicationEventPublisher;

class DefaultPlaceOrderUnitTests {

    @Test
    void sendsCorrectEventToPublisher() {
        ProductLookup catalog =
            Mockito.mock(ProductLookup.class);
        ApplicationEventPublisher publisher =
            Mockito.mock(ApplicationEventPublisher.class);

        UUID productId = UUID.randomUUID();
        when(catalog.exists(productId)).thenReturn(true);

        DefaultPlaceOrder subject =
            new DefaultPlaceOrder(catalog, publisher);

        UUID orderId = subject.place(productId, 2);

        ArgumentCaptor<OrderSubmitted> captor =
            ArgumentCaptor.forClass(OrderSubmitted.class);

        verify(publisher).publishEvent(captor.capture());

        assertThat(captor.getValue().orderId()).isEqualTo(orderId);
        assertThat(captor.getValue().quantity()).isEqualTo(2);
    }
}
```

This test:

- Boots no Spring TestContext.
- Uses plain Java Mockito objects.
- Tests **orders's internal implementation**, owned by orders itself.
- Requires no shipping test to import internal classes.
- Does not prove Spring actually dispatched the event, since the publisher is mocked.

A public-contract test and an implementation unit test need not overlap in goals; keep whichever yields clear evidence and avoid testing trivial details unnecessarily.

## 13. Consumer Tests: Utilities Build Only the Event Contract

Shipping must verify that upon receiving `OrderSubmitted`, the module records a request.

Public query contract:

```java
package com.acme.shop.shipping;

import java.util.UUID;

public interface ShippingStatus {
    boolean received(UUID orderId);
}
```

Demo implementation, file `shipping/internal/ShippingProjection.java`:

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

### 13.1. ShippingEventSamples Is Owned by Consumer Tests

```java
package com.acme.shop.shipping;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;

final class ShippingEventSamples {

    private ShippingEventSamples() {}

    static OrderSubmitted submitted(UUID orderId) {
        return new OrderSubmitted(
            orderId, UUID.randomUUID(), 2
        );
    }
}
```

This is a clean utility because it depends only on `orders.events.OrderSubmitted` from the published named interface, importing nothing from `orders.internal`.

### 13.2. Shipping Module Test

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

    @Autowired ApplicationEventPublisher events;
    @Autowired ShippingStatus status;

    @Test
    void handlesOrderSubmittedContract() {
        UUID orderId = UUID.randomUUID();

        events.publishEvent(
            ShippingEventSamples.submitted(orderId)
        );

        assertThat(status.received(orderId)).isTrue();
    }
}
```

The test's target is **consumer behavior**, not booting the orders producer. `@EventListener` with the default synchronous multicaster lets assertions check immediately after publishing in the demo.

It does **not** prove shipping durably saved a shipment: the projection lives only in the JVM. With an asynchronous/after-commit `@ApplicationModuleListener`, transaction setup and result waiting must change.

## 14. Should One Event Sample Be Shared Across orders and shipping Tests?

It can be, provided you do not invent a `global.helpers` package and force every test to depend on it.

### 14.1. Option A — Each Consumer Owns Its Own Samples

`ShippingEventSamples` lives in `shipping` tests, constructing valid `OrderSubmitted` instances. It may duplicate a few lines with `notifications` fixtures, yet ownership and intent stay crystal clear.

Pros:

- Consumers state the exact input conditions they require.
- Fewer test build dependencies.
- Easy to vary examples when each consumer cares about different fields.
- No need to expose a project-wide helper.

Con: if many consumers share a 20-field event with identical defaults, duplication can grow large.

### 14.2. Option B — Owner Exposes Contract-Only Test Samples

When multiple consumers share a large event contract, `orders` can own a **test-only** helper:

```java
package com.acme.shop.orders.testing;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;

public final class OrderSubmittedSamples {

    private OrderSubmittedSamples() {}

    public static OrderSubmitted validFor(UUID orderId) {
        return new OrderSubmitted(
            orderId, UUID.randomUUID(), 2
        );
    }
}
```

Crucial caveats:

- This class must live in a **test-only source set/artifact**, never `src/main`.
- It imports only **the public event contract**, never `orders.internal.*`.
- `public` here permits consumer tests to use the **fixture artifact**, **not** to expose a public **production API** of orders.
- Fixture ownership/versioning must track the event contract; consumers still keep their own assertions.

In a single-project Maven/Gradle build with multiple Spring Modulith application modules, a shared utility under `src/test/java` is visible to other test classes on the test classpath. Across multiple **build projects**, a build-supported test-fixtures dependency is required.

### 14.3. Never Put Business Workflows Inside Sample Factories

A sample factory should only construct inputs:

```java
OrderSubmitted event =
    OrderSubmittedSamples.validFor(orderId);
```

Never hide this silently:

```java
// Avoid:
OrderSubmitted event =
    SharedShopUtils.insertOrderAndShipIt(orderId);
```

The second helper might invoke production use cases, touch multiple modules' DBs, emit events, and assert side effects; when a test fails, it is hard to see which step broke. If an integration workflow helper is truly needed, give it an explicit name and separate setup/act/assert structure.

## 15. Gradle testFixtures Only Solves Sharing at the Build Level

When `orders` and `shipping` are **two actual Gradle projects**, `java-test-fixtures` can package a provider's test-only helpers.

In project `:orders`:

```groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}
```

Helper file:

```text
orders/src/testFixtures/java/com/acme/shop/orders/testing/
    OrderSubmittedSamples.java
```

In consumer project `:shipping`:

```groovy
dependencies {
    // Use only when :orders project and test-fixtures plugin actually exist.
    testImplementation(testFixtures(project(':orders')))
}
```

Meaning:

- Shipping tests can use helpers exported in the **test fixture variant**.
- Shipping production code must never use that variant.
- This is a **test-only Gradle build dependency**, not permission for `shipping` to import `orders.internal`.
- If the helper references unexported internal types, that dependency can still drag in unwanted coupling.

### 15.1. Distinguish the Two Kinds of Modules

| Concept | Example | Tooling |
|---|---|---|
| Spring Modulith application module | package-based `orders` | `ApplicationModules`, `@ApplicationModuleTest` |
| Gradle project | `:orders` | `project(...)`, `java-test-fixtures` |
| Java package | `com.acme.shop.orders.events` | Java visibility |
| Maven module | `orders/pom.xml` if a separate project | Maven reactor/dependencies |

A modular monolith can hold dozens of application modules **inside a single build project**. Never split into Gradle subprojects solely for a three-line event factory helper.

### 15.2. With Maven

A multi-module Maven setup can build a test JAR or dedicated fixture artifact via appropriate plugins/configuration. However, test JARs do not isolate **every** internal dependency by default; inspect scopes, artifact contents, and transitive dependencies.

Specific configuration depends on your build setup; never copy test-JAR snippets without understanding your project's Maven compiler/surefire/failsafe and publishing configuration.

## 16. Shared @TestConfiguration and Fake Beans: Controlling Scope

Sometimes multiple module tests need a `ProductLookup` fake with deterministic behavior. Rather than placing `@Component FakeProductLookup` in `src/main`, use test-only Spring configuration.

Example `orders` test:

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
@Import(OrdersWithFakeCatalogTests.FakeCatalogConfig.class)
class OrdersWithFakeCatalogTests {

    private static final UUID KNOWN_PRODUCT = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Autowired PlaceOrder orders;

    @Test
    void usesFakeThroughCatalogPublicApi(PublishedEvents events) {
        UUID orderId = orders.place(KNOWN_PRODUCT, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class FakeCatalogConfig {

        @Bean
        ProductLookup productLookup() {
            return KNOWN_PRODUCT::equals;
        }
    }
}
```

Here:

- `@TestConfiguration` declares a test-only bean.
- `@Import` makes test scope explicit.
- The fake implements catalog's **public API `ProductLookup`**.
- The Spring module test does not need to load catalog's production implementation.
- There is no helper "scanning all test beans" and no fake entering production runtime.

### 16.1. Do Not Stack Mocks, Fakes, and Real Beans Unintentionally

In one context, avoid having simultaneously:

- `@MockitoBean ProductLookup`;
- `@TestConfiguration` supplying a fake `ProductLookup`;
- a `JpaProductLookup` bean from catalog due to a wide bootstrap mode;

unless you intentionally control `@Qualifier`/overrides for the test's goal.

A test passing because of a different bean than the author thought was active is an **evidence error**.

### 16.2. @TestConfiguration Is Not Per-Method Lifecycle

Fake beans live for the lifecycle of the Spring TestContext and context cache; they can retain mutable state across test methods unless reset. Avoid global state, prefer immutable fixtures, or perform explicit resets/cleanups.

## 17. Shared Base Test Classes Can Undermine @ApplicationModuleTest

A common pattern:

```java
// Pattern to scrutinize, not recommended by default:
@SpringBootTest
abstract class EverythingIntegrationTest {

    // @MockBean on dozens of services
    // @Autowired on every repository
    // seed entire schema
    // start every listener
}
```

Then every module test `extends EverythingIntegrationTest`.

Consequences:

- An `OrdersModuleTests` class no longer proves orders's isolated configuration in `STANDALONE` scope.
- Missing direct dependencies or beans get masked by global mocks.
- Execution slows down due to the broad context.
- A broken shipping fixture fails unrelated orders tests.
- Readers cannot tell which beans are real and which are overridden.
- Debugging failures is harder because setup hides inside a superclass.

### 17.1. Preferred Alternatives

Split utilities by **role**:

- Pure Java sample data: small factories, no Spring context.
- Collaborator mocks/fakes: declared near the test with `@MockitoBean` or `@Import`.
- Database integration: container/data setup scoped cleanly per suite.
- Contract fixtures: helpers using only published API types.
- System tests: a broad base class can fit **when explicitly named and scoped as end-to-end or integration**, never pretending to isolate modules.

### 17.2. When Base Test Classes Still Have Value

A base class setting up **only** a Testcontainers lifecycle, clock, or test security authentication can be worthwhile when many tests genuinely share that need. Yet ensure it:

1. Never activates all domain modules when a test intends isolation.
2. Never overrides business beans silently without explicit declaration.
3. Never couples tests via mutable state across classes.
4. Has a narrow, test-specific API and clear owner.
5. Is verified in CI as part of test infrastructure.

## 18. BootstrapMode Does Not Legitimize Cross-Boundary Utilities

`@ApplicationModuleTest` common modes:

| Mode | Spring Application Module Scope | Utility Risk |
|---|---|---|
| `STANDALONE` (default) | Module under test | Global utilities may register out-of-scope mocks/beans |
| `DIRECT_DEPENDENCIES` | Module and direct dependencies | Easy to confuse real beans with imported fakes |
| `ALL_DEPENDENCIES` | Module and transitive dependencies | Broad context hides what a shared setup supplies |

Example:

```java
package com.acme.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersCatalogCollaborationTests {
    // Use real catalog beans when collaboration is the goal.
}
```

If you want to verify wiring between orders and catalog, **do not import a shared catalog fake** into this test. Provide real implementations and matching infrastructure.

### 18.1. Do Not Confuse "Missing Bean" with "Module Violation"

In `STANDALONE`, a missing `ProductLookup` bean can be expected because catalog is out of scope. Mock/fake the public API when testing orders's behavior; pick `DIRECT_DEPENDENCIES` when real beans are needed. Still, a dependency on `catalog.internal.ProductRepository` remains wrong regardless of whether a test can mock it.

## 19. Architecture Verification Guards the Production Graph

An architecture test in the root package:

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

`verify()` enforces Spring Modulith-supported rules on the application module model, typically:

- Module dependency cycles.
- References to another module's internal API.
- `allowedDependencies` and named interface policies.

It prevents `shipping`'s production source from calling `orders.internal.OrderRepository`. **It does not replace build artifact policies and should not be assumed to cover every test helper.**

### 19.1. Confirming Module Discovery

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void recognizesExpectedModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("shipping")).isPresent();
    }
}
```

If root package or module detection is customized, tests must reflect reality. A green `verify()` missing an expected module is insufficient proof of boundary enforcement.

### 19.2. A Negative Test for Production Dependencies

On a test branch:

1. Create a `public` Java type under `catalog.internal`.
2. Make a class in `orders` use that type as a field or constructor parameter.
3. Run `ModuleArchitectureTests`; expect a violation.
4. Remove the invalid reference and use `catalog.ProductLookup`.
5. Re-run the test and confirm it passes.

Do not merely add an unused import: an unused import may not create a type dependency visible to analysis. **Never commit intentionally violating code to the main branch.**

## 20. Dedicated Rules for Dependencies in Test Sources

An often-missed scenario:

```text
Production:
  shipping -> orders::events  (follows policy)

Test source:
  shipping tests -> orders.internal.OrderRepository  (coupling)
```

Do not assume `ApplicationModules.verify()` reads every test helper file with the same scope as production. Outcomes depend on how the model is built, classpath configuration, and which classes the analyzer actually imports.

If the team wants to **forbid module A's tests from referencing module B's internals**, add an ArchUnit rule targeting **test classes**.

### 20.1. Example ArchUnit Rule Targeting Test Sources

An example with ArchUnit JUnit 5 when configured with matching dependencies/plugins:

```java
package com.acme.shop;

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
    static final ArchRule shippingTestsDoNotUseOrdersInternals =
        noClasses()
            .that().resideInAPackage("com.acme.shop.shipping..")
            .should().dependOnClassesThat()
                .resideInAPackage("com.acme.shop.orders.internal..");
}
```

**Condition:** how `ImportOption.OnlyIncludeTests` detects test classes, test classpath, source layout, and ArchUnit syntax must be verified against your project's version and setup. Never assume this rule imported every helper if some helpers are packaged outside paths recognized by the importer.

### 20.2. Never Forbid Owners from Testing Their Own Implementations

Do not enforce a blanket rule "no test may touch `..internal..`." Tests inside `orders.internal` may legitimately call package-private classes owned by **orders itself**.

Rules should target **cross-module internal dependencies**, such as shipping tests → orders internals, rather than blocking orders's own internal unit tests.

### 20.3. Maintain Symmetry Across Production and Test Artifacts

A thorough verification suite can include:

1. `ApplicationModules.verify()` for production module boundaries.
2. ArchUnit/test-source rules for cross-module internal imports in `src/test`.
3. Build configuration checks for test-only artifacts.
4. Module/event/DB behavioral tests for runtime contracts.

These four checks answer **four distinct questions**.

## 21. What If a Shared Helper Uses Reflection or SQL?

A utility can avoid importing internal Java types while still breaking ownership another way:

```java
// Illustrative dynamic coupling inside a fixture:
Class.forName("com.acme.shop.orders.internal.OrderEntity");
```

Or:

```sql
-- Test SQL setup owned by shipping yet inserting into a table owned by orders.
INSERT INTO orders_internal_order (id, status)
VALUES ('00000000-0000-0000-0000-000000000001', 'ACCEPTED');
```

String/reflection/SQL links should not be assumed to be caught completely by rules inspecting Java type dependencies.

### 21.1. When Are SQL Fixtures Still Reasonable?

In database integration tests, you sometimes seed multiple tables to build prerequisite inputs. Document clearly:

- Who owns each table and fixture?
- Which integration test does this setup serve?
- Can data be created via a public use case instead?
- Is the test intentionally checking the provider's mapping/schema?
- Who maintains it when the schema changes?
- How are transactions and cleanup handled?

If merely testing that shipping's listener handles `OrderSubmitted`, publishing the event directly creates far less coupling than inserting an order entity via another module's SQL.

### 21.2. Do Not Abuse "Shared Infrastructure Fixtures"

A `seedAllTables()` helper may feel convenient initially yet gradually obscures database ownership. Replace it with clearly named domain/provider fixtures—such as `catalogSeed.availableProduct(...)` or `ordersSetup.acceptedOrder(...)`—with explicit test scope and exposed APIs.

## 22. Should Testcontainers and Database Fixtures Be Shared?

**Yes, potentially**, if the utility manages **infrastructure only** without hiding business decisions.

For instance, sharing a PostgreSQL container across an integration suite can save startup time. Still, each test needs:

- Proper migrations/schema applied.
- Per-test data or controlled cleanup.
- Assertions on commits/rollbacks and constraints.
- Isolation under parallel test runs.
- Clear Testcontainers/Docker availability in CI.
- A DB environment matching the verified feature.

### 22.1. Sharing a Container Differs from Sharing Mutable Data

```text
Acceptable to share infrastructure lifecycle
       |
       +-- Test A uses isolated schema/data
       +-- Test B uses isolated schema/data
       +-- Test C intentionally tests concurrency

Avoid:
       shared mutable database state
       +-- Test A inserts a fixed ID
       +-- Test B depends on that ID
       +-- Test C running earlier breaks B
```

A long-lived container **does not automatically** isolate tests. Pick unique IDs, transactions, truncation, schema isolation, or other setup/teardown mechanisms proportional to risk.

### 22.2. @Transactional Tests Can Mislead After-Commit Checks

In Spring Test, tests annotated with `@Transactional` typically wrap execution in an outer transaction rolled back at completion. For `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener`, skipping a real commit can produce misleading behavior.

When after-commit evidence is required:

1. Clarify producer transactions and test transactions.
2. Ensure real commits occur when the contract requires it.
3. Wait on observable conditions for async consumers.
4. Re-read post-commit data from an appropriate context/transaction.
5. Test rollback and duplicate-event paths.

**A green container does not mean data committed or events finished.**

## 23. Producer, Consumer, and Durable State Need Separate Tests

Shared utilities make it tempting for one method to "run every step" and encourage overbroad claims.

```mermaid
flowchart LR
    P["Orders producer test"] -->|"PublishedEvents"| C["OrderSubmitted contract"]
    C --> S["Shipping consumer test"]
    S --> D["DB/transaction integration test"]
```

Three questions:

- **Published:** did the producer emit the right event type, count, and payload?
- **Handled:** did the consumer react to the input event and produce an observable outcome?
- **Committed:** was durable data written accurately after transactions?

`PublishedEvents` fits producer tests; `ShippingModuleTests` checks the consumer; DB/transaction integration tests verify persistence. Never let a shared helper blur the boundary among these assertions.

### 23.1. When Listeners Are Asynchronous

When switching from synchronous `@EventListener` to `@ApplicationModuleListener` or async/after-commit listeners, consumer tests must use proper transactions and wait mechanisms.

Spring Modulith Test's `Scenario` can trigger actions and wait on events/state. Directional example:

```java
@Autowired Scenario scenario;
@Autowired ApplicationEventPublisher publisher;

@Test
void waitsForProcessingResult() {
    UUID orderId = UUID.randomUUID();

    scenario
        .stimulate(() -> publisher.publishEvent(
            new OrderSubmitted(orderId, UUID.randomUUID(), 2)
        ))
        .andWaitForEventOfType(ShippingRecorded.class)
        .toArriveAndVerify(result ->
            assertThat(result.orderId()).isEqualTo(orderId));
}
```

**Illustrative fragment, not standalone copy-paste runnable:** you must define `ShippingRecorded`, the outcome-emitting listener, proper transaction/event config, and API matching your Spring Modulith version. The core idea is **waiting on observable conditions**, never guessing durations with `Thread.sleep(...)`.

### 23.2. Idempotency Cannot Be Proven by a Simple Boolean

If shipping receives the same event twice:

```java
events.publishEvent(event);
events.publishEvent(event);

assertThat(status.received(event.orderId())).isTrue();
```

that boolean proves only that the ID was recorded, not that two shipments or double stock deductions didn't happen. For real business rules, assert record counts, unique constraints, transactions, and race conditions where concurrency applies.

Shared test utilities should help build events **with identical idempotency keys** for duplicate tests, never assert "everything is idempotent" via a single boolean.

## 24. Matrix: Which Shared Utilities Are Acceptable?

| Utility | Boundary Potentially Affected | Recommendation |
|---|---|---|
| Helper generating fresh UUIDs | Virtually none | Keep local or inline |
| Builder creating `OrderSubmitted` from public contract | Test → named interface | Shareable with clear owner/version |
| Builder creating `orders.internal.OrderEntity` for shipping | Test → internal implementation | Avoid; use contract or use case |
| `ProductLookup` fake strictly inside orders tests | TestContext + public API | Reasonable if scope is explicit |
| Global fake catalog `@Component` under `src/main` | Production artifact/bean graph | Never do this |
| Base `@SpringBootTest` for all module tests | TestContext boundary | Avoid by default; reserve for real integration suites |
| Shared PostgreSQL container helper | Test infrastructure | Acceptable with isolation/cleanup |
| Shared `seedAllTables` SQL | Database ownership | High risk; split by module |
| Helper `assertOrderAndShippingSaved()` | Blurs producer/consumer/commit evidence | Use only if internal assertions are clear and integration is the true goal |
| Gradle `testFixtures` exporting only contract samples | Build test variant | Acceptable when multiple projects need it |
| Tooling checking cross-module imports | Test-source boundary | Recommended when risk warrants |
| Reflection helper locating another module's internal class | Runtime implementation coupling | Avoid |

**The criterion is not lines of code saved**, but dependency cost, test transparency, and the ability to swap implementations while contracts remain protected.

## 25. Decision Workflow for Moving a Helper to Shared

When noticing two tests sharing code, ask in order:

**Step 1 — Which business responsibility does it belong to?** If internal to orders, keep fixtures inside orders tests.

**Step 2 — Which types does it return or import?** If a consumer touches `catalog.internal` or `orders.internal`, stop and redesign.

**Step 3 — Does it only build data or execute behavior?** Record-building helpers carry far less risk than helpers writing DBs and publishing events.

**Step 4 — Does it need a Spring context?** If not, keep it a plain Java factory; never add `@SpringBootTest`.

**Step 5 — Must it be exported across build projects?** Single-project test helpers differ from Gradle test-fixtures variants or Maven test artifacts.

**Step 6 — Who maintains it when API/event contracts change?** Ownership must be explicit.

**Step 7 — Can readers still read Arrange–Act–Assert?** If a helper hides all three phases, split it up.

**Step 8 — Could runtime artifacts get polluted by fixtures?** Inspect source sets and packaging.

**Step 9 — Do any tests silently change scope?** Did a module test accidentally turn into an all-context integration test?

**Step 10 — Which gates protect it?** Architecture verification, test-source import rules, behavioral/integration tests, and artifact inspection.

```mermaid
flowchart TD
    A["Helper duplicated across tests"] --> B{"Uses internal types of another module?"}
    B -->|Yes| C["Keep with owner or redesign via public contract"]
    B -->|No| D{"Builds only transparent contract/data?"}
    D -->|No| E["Revisit integration/setup scope"]
    D -->|Yes| F{"Multiple tests/build projects truly need it?"}
    F -->|No| G["Keep fixture local"]
    F -->|Yes| H["Test-only shared contract fixture<br/>with owner + versioning + CI"]
```

There is no mandatory "minimum usage threshold." A simple factory used in two places may still stay local; a critical infrastructure helper used by one suite may merit early investment.

## 26. Common Mistakes and How to Fix Them

### 26.1. "Since it's in src/test, any import is fine"

False. Compile-time test dependencies can still couple module A to implementation B. If protection is needed, add dedicated test-source rules rather than abusing green architecture tests.

### 26.2. "Shared helpers make tests more isolated"

Not necessarily. A helper carrying `@SpringBootTest` or creating extra real beans widens test scope. Judge isolation by **Spring TestContext and real vs. mocked collaborators**, not helper names.

### 26.3. "To test an internal class, make it public"

Unnecessary. Owning-module unit tests can share the same Java package; public-contract module tests inject interfaces.

### 26.4. "A named interface just for test helpers is harmless"

Putting `@NamedInterface` on a production implementation package widens the real public module API. Never expose internal packages merely for fixtures. Test-only contract fixtures should be distributed via build/test scope, not by opening production module APIs arbitrarily.

### 26.5. "Put every builder into common"

A `common` package containing entities and repositories from multiple modules creates cross-ownership dependencies. Organize builders per module/contract; share only genuinely common utilities.

### 26.6. "@MockitoBean fixes every missing-bean error"

It supplies/overrides beans in Spring TestContext where supported, yet guarantees neither sound production dependencies nor working real implementations.

### 26.7. "@Mock is a Spring bean"

Plain Mockito `@Mock` never registers a Spring bean. Use `@MockitoBean`, `@MockBean` per version, or `@TestConfiguration` when a test boots a Spring context.

### 26.8. "Shared Testcontainers means shared data is fine"

Sharing a container can save bootstrap time, yet data isolation remains essential. Static IDs, mutable test state, and skipped cleanups cause flakiness.

### 26.9. "Green PublishedEvents means shipping committed"

No. It observes producer-published events; consumer handling and database commits need separate evidence.

### 26.10. "ApplicationModules.verify() catches every violation in test code"

Do not assume this. Verify which class set is analyzed. To forbid cross-module test imports, add explicit rules targeting test sources.

### 26.11. "A shared fixture should pack in as many assertions as possible"

An `assertEverything()` helper obscures evidence. Keep key outcome assertions visible inside each test; shared matchers should express only narrow contracts.

### 26.12. "All duplicate fixtures must be refactored"

No. Dependencies across test modules carry costs too. Repeating a few default values is often cheaper than maintaining a large shared utility library.

## 27. CI Quality Gate for Shared Test Utilities

A trustworthy suite needs at least four check groups:

1. **Production architecture:** `ApplicationModules.verify()` verifying module APIs, `allowedDependencies`, and no cycles.
2. **Test-source hygiene:** cleanly scoped rule/scan catching module A tests using module B's internal types.
3. **Build artifact/scope:** test-only classes and dependencies absent from production artifacts/runtime classpaths.
4. **Behavior/integration:** producer/consumer modules, transactions, databases, and API contracts verified with assertions.

```mermaid
flowchart TD
    PR["Pull request / commit"] --> ARCH["Production: ApplicationModules.verify()"]
    PR --> TESTSRC["Test source: cross-module import rules"]
    PR --> PACK["Build: fixture/test-only artifact check"]
    ARCH --> GATE{"Boundary checks PASS?"}
    TESTSRC --> GATE
    PACK --> GATE
    GATE -->|No| FIX["Block merge and fix dependency/scope"]
    GATE -->|Yes| MOD["Module tests: @ApplicationModuleTest"]
    MOD --> INT["Selected event/DB integration"]
    INT --> FINAL{"All required checks pass?"}
    FINAL -->|Yes| REVIEW["Eligible for merge review"]
    FINAL -->|No| FIX
```

Jobs need not run sequentially; they can run in parallel. However, **merges must require all mandatory checks to PASS on the active commit**.

### 27.1. Illustrative Build Commands

```bash
# Maven: architecture test if Surefire is configured with this name
./mvnw -Dtest=ModuleArchitectureTests test

# Maven: run phases through verify per configured plugins/profiles
./mvnw verify

# Gradle: architecture test when the test task includes this class
./gradlew test --tests "com.acme.shop.ModuleArchitectureTests"

# Gradle: run configured test task
./gradlew test
```

Do not treat those commands as running **every integration test**: Maven Failsafe/profiles and Gradle's `integrationTest` task may run separately. CI must invoke the right targets for your actual build.

### 27.2. Inspecting Production Artifacts

Depending on packaging, check:

- Is `OrderInputSamples.class` present in the JAR/Boot JAR?
- Did `FakeCatalogConfig.class` or any SQL test fixture sneak into the artifact?
- Was a `testImplementation` dependency added to `implementation`/`runtimeOnly` by mistake?
- Are test-only profiles or configurations scanned in production runtime?
- Is a Gradle test-fixtures variant consumed by production code?

Example using the JDK to **manually inspect** a built JAR:

```bash
# Replace JAR path with your real output; not a command executed in this lesson.
jar tf build/libs/shop.jar
```

Do not rely solely on the `src/test` folder name; custom builds can alter which classes/resources enter artifacts.

### 27.3. Negative Tests Proving Gates Work

On a test branch:

1. Add a production field from `orders` to `catalog.internal.ProductRepository` → architecture test must fail.
2. Have `shipping` tests import `orders.internal.OrderRepository` → test-source rule must fail **if configured to catch this**.
3. Move a fake `@Component` from tests into `src/main` → packaging/quality policy must catch it per active rules.
4. Make the producer publish `quantity + 1` → `PublishedEvents` assertion must fail.
5. Remove the shipping listener → consumer module test must fail.
6. Make the database consumer insert two records for the same event → idempotency integration test must fail.
7. Revert all changes and confirm required checks turn green.

Never interpret "tests didn't fail" as "we are safe"; verify whether rules actually ran with the right scope and strong enough assertions.

## 28. Risk → Evidence Traceability Matrix

| ID | Risk / Contract | Test / Check Group | Expected Result |
|---|---|---|---|
| ARCH-01 | Orders uses catalog internal API | `ApplicationModules.verify()` | Invalid edge caught |
| ARCH-02 | Shipping uses only `orders::events` | `allowedDependencies` + `verify()` | No production internal access |
| ARCH-03 | Module graph has no cycles | `verify()` | Graph is acyclic |
| TEST-01 | Shipping tests do not import orders internal | Test-source ArchUnit rule | Cross-module internal dependency blocked |
| TEST-02 | Internal orders unit tests still test package-private classes | JUnit unit tests in same Java package | No need to open implementation |
| PACK-01 | Fakes/helpers do not leak into production artifacts | Build/artifact inspection | Test-only classes/resources absent |
| ORD-01 | Orders rejects invalid inputs | `OrdersModuleTests` | No publish, no catalog call |
| ORD-02 | Event payload accurate | `PublishedEvents` | One event with matching ID/quantity |
| SHIP-01 | Consumer receives public event | `ShippingModuleTests` | Observable state matches |
| DB-01 | Post-commit shipping writes cleanly | DB/transaction integration | Matching durable record |
| DB-02 | Duplicate events cause no duplicate effects | Idempotency/concurrency tests | No out-of-contract duplicates |
| CI-01 | Required checks run on merge candidate revision | CI reports / branch protection | No unplanned skips |

This is an **evidence plan**, not a claim that those tests were executed against a specific repository.

## 29. Hands-On Exercise: Turning a Monolithic Shared Helper into Bounded Fixtures

**Context:** Spring Boot application with `catalog`, `orders`, and `shipping`. The team currently has a `SharedShopTestUtils` creating product entities, saving orders, publishing events, and asserting shipping through internal repositories.

### Round A — Map Dependencies

1. Draw the production module graph `orders → catalog` and `shipping → orders::events`.
2. Inspect root packages, named interfaces, and `allowedDependencies`.
3. List every method of `SharedShopTestUtils`, the types it imports, and the modules owning those types.
4. Flag **Java public yet internal module APIs**, public contracts, and dynamic SQL/reflection data access.
5. Separate methods used by a single module from methods genuinely needed by multiple consumers.

### Round B — Split Utilities by Owner

1. Place `OrderInputSamples` under `src/test/.../orders`.
2. Place `ShippingEventSamples` under `src/test/.../shipping`.
3. Keep `ProductEntityFactory` inside catalog tests if it needs internal JPA entities.
4. Remove shared helpers referencing internal repositories across modules.
5. Do not turn internal classes `public` merely so helpers can call them.
6. Decide whether a shared contract-only `OrderSubmittedSamples` is truly needed; if not, keep it local.

### Round C — Write Module Tests

1. Create public API `PlaceOrder` and package-private `DefaultPlaceOrder`.
2. Write `OrdersModuleTests` with `@ApplicationModuleTest` and version-appropriate `@MockitoBean ProductLookup`.
3. Use `PublishedEvents` to verify one `OrderSubmitted` with matching payload.
4. Write negative cases asserting no publish and no catalog call on invalid inputs.
5. Write implementation unit tests in the `orders.internal` test package without opening the class.
6. Write `ShippingModuleTests` using only the public event contract.

### Round D — Practice Controlled Sharing

1. Assume two consumer tests need a large `OrderSubmitted` payload with identical defaults.
2. Write `OrderSubmittedSamples` importing only the event record.
3. For a single build project, keep the helper in `src/test`; across multiple Gradle projects, consider `java-test-fixtures` with test-only dependencies.
4. Ensure the helper imports no internal entities or repositories.
5. Change one field on the event contract and observe which tests/providers/consumers need updating.
6. Document the fixture's owner and change policy.

### Round E — Enforce Architecture and Build Rules

1. Write `ModuleArchitectureTests` calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Confirm the model detects `catalog`, `orders`, and `shipping`.
3. Add a test-source rule forbidding shipping tests from referencing `orders.internal`.
4. Run a negative test with a cross-module import in test sources.
5. Inspect production artifacts to ensure no fixtures or test-only configurations remain inside.
6. Confirm the build excludes test-only dependencies from the runtime classpath.

### Round F — Data, Events, and CI

1. If using a real DB, create owner-aligned fixtures with explicit cleanup.
2. Test producer and consumer events separately; for async listeners wait on observable conditions.
3. Send duplicate events and assert **durable effects** where idempotency is required.
4. Put architecture, test-source hygiene, packaging, and behavioral/integration checks into CI.
5. Introduce intentional faults for each gate group, then revert.
6. Report commit, executed/skipped checks, how fixtures are shared, which mocks/fakes/real beans ran, and any remaining evidence gaps.

**Completion criteria:** utilities stay in test scope with clear owners, import no other modules' implementations outside documented exceptions, production APIs never widen for fixtures, module/event/database tests assert real outcomes, and architecture plus CI enforce the rules.

## 30. Review Questions

**1. Do shared test utilities always blur boundaries?**

No. Utilities that build only public contract data and stay scoped to tests can be helpful. Problems arise when they obscure ownership, import internal types, or widen tests/contexts excessively.

**2. Why is a shared helper using three modules' repositories a bad sign?**

Because test code couples to multiple implementations and internal schemas, so refactoring one module breaks other modules' tests and may bypass public use-case invariants.

**3. Is a Java `public` class in `orders.internal` automatically public module API?**

No. Java visibility and Spring Modulith module APIs are two distinct rule layers.

**4. What is `@NamedInterface("events")` used for?**

Exposing a subpackage of a module as a named contract, such as `orders::events`, so consumers may reference it when their dependency policy permits.

**5. Does `allowedDependencies = "orders::events"` allow shipping to use `orders.internal.OrderRepository`?**

No. It restricts shipping to the published event interface, not orders's implementation.

**6. Why is putting a fake `@Component` in `src/main` risky?**

It can be scanned and packaged into production runtime, causing bean ambiguity or wrong behavior. Test fakes belong in test sources/configurations.

**7. Is `src/test` exempt from all dependency rules?**

No. Test code still carries type dependencies; preventing cross-module internal imports requires dedicated test-source rules rather than assuming `verify()` checks everything.

**8. May tests in `orders.internal` test package-private `DefaultPlaceOrder`?**

Yes, when sharing the exact Java package on the test compile classpath. Those are internal tests of the owning module, not permission for other modules to use the implementation.

**9. Which types should shared event samples depend on?**

Published public event contracts, never internal aggregates, entities, or repositories of the producer.

**10. Is Gradle `testFixtures` the same as a Spring Modulith application module?**

No. `java-test-fixtures` is a Gradle build/variant mechanism; application modules are business structures detected by Spring Modulith from the code model.

**11. How do `@Mock` and `@MockitoBean` differ?**

`@Mock` creates a Mockito object without registering a Spring bean; `@MockitoBean` supplies or overrides mock beans in Spring TestContext on supported versions.

**12. What problems can a shared `@SpringBootTest` base class cause across module tests?**

It loads a broad context, masks missing dependencies, slows runs, and makes tests named "module tests" no longer reflect isolated scope.

**13. Does `ApplicationModules.verify()` replace artifact inspection?**

No. Module verification checks modeled dependencies; production artifact inspection ensures test-only classes and resources are never packaged into runtime.

**14. Does green `PublishedEvents` prove shipping committed data?**

No. It proves the producer published events per the test's assertions. Consumer handling and database commits require separate tests.

**15. Why do static mutable fixtures cause flaky tests?**

Because data leaks across test methods, test classes, or threads, making results order- and concurrency-dependent. Use isolation and reset/cleanup.

**16. When should Testcontainers setup be shared?**

When multiple integration tests genuinely need the same infrastructure and have a clear lifecycle and data-isolation strategy. Sharing a container never authorizes sharing mutable fixture data.

**17. What must an ArchUnit test-source rule distinguish?**

It should block module A's tests from importing module B's internals while still letting an owning module's tests verify its own internal implementation.

**18. Why avoid packing all assertions into one shared helper?**

Because it hides which outputs and contracts are actually tested. Important outcome assertions should stay visible in each test; shared matchers should express only narrow contracts.

## Conclusion

**Shared test utilities do not inherently blur module boundaries**, yet they become a source of coupling when they know internal repositories/entities across multiple application modules, boot overly broad Spring contexts, share uncontrolled mutable state, or slip into production artifacts. The fix is **explicit test scope, clear ownership, and narrow contract surfaces**: owner tests may inspect their own internals, while cross-module shared fixtures should rely on public APIs or named event contracts.

In **SPRING_MODULITH_VERIFICATION_TESTING**, use `ApplicationModules.verify()` to verify the production dependency graph; add test-source rules if blocking cross-module internal imports; use `@ApplicationModuleTest` with `@MockitoBean`/`@TestConfiguration` to test the intended bean scope; and use `PublishedEvents`, consumer tests, and database/transaction integration tests to verify behavior. Pairing these with artifact checks and a **CI quality gate** cuts test duplication **without sacrificing architectural boundaries or the trustworthiness of test evidence**.
