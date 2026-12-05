# Keeping Tests from Creating Architectural Shortcuts

**Tests must never become a "backdoor" that undermines module boundaries.** A test can run fast and always stay green because it directly instantiates another module's entities, imports internal repositories, pulls in external-module beans with `@Import`, or mocks away every step that genuinely needed real integration. Those tricks sometimes make assertions easier to write, yet they can make **the tested module model differ from the path the test actually exercises**.

In the **Module boundaries** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, the goal is not to forbid mocks, fakes, SQL fixtures, or internal unit tests. The goal is **picking the right path** for each test category, keeping module owners and public APIs clear, and having checks proving those boundaries have not been bypassed accidentally.

Direct answer to "how do we keep tests from creating architectural shortcuts?":

1. **Test other modules via published contracts**, not via `internal` repositories, entities, or implementations.
2. **Keep fixtures and fakes in test scope**, without modifying production public APIs for test convenience.
3. **Allow the owning module's own tests to know its internals**, without granting that privilege to other modules' tests.
4. **Never let mocks or test configuration substitute for integration evidence** when the goal demands real beans, databases, event handling, or commits.
5. **Protect both sides with independent checks**: `ApplicationModules.verify()` for the production module graph; test-source rules, artifact checks, and integration tests for shortcuts that `verify()` may not catch automatically.

## 1. What Exactly Counts as a "Shortcut" in Tests?

A test creates a shortcut when it **bypasses an essential system interface or condition** while still claiming that interface or condition works.

For example, a shipping test wants to prove it can handle an order event, yet directly instantiates `orders.internal.OrderEntity` and writes to `orders.internal.OrderRepository`. The test now knows orders's internal storage layout when it only needed the event contract.

Or an integration test aims to prove "orders collaborates with real catalog," yet uses `@MockitoBean ProductLookup` and claims catalog integration was verified. Technically the mock is valid, **yet the scope claim is false**.

### 1.1. Shortcut Detection Matrix

| Pattern in Tests | Why It Easily Misleads | Remedy and Evidence |
|---|---|---|
| Module A test imports `B.internal.*` | Coupling to B's implementation | Use public API/events; add test-source dependency rules |
| `@Import(BInternalService.class)` in A's module test | Manually pulls out-of-scope bean | Mock public port or run scoped collaboration test |
| Test fake `@Component` under `src/main` | Fake can leak into production runtime | Use `@TestConfiguration`/test sources; inspect artifacts |
| Writing directly to another module's table | Bypasses invariants and public use cases | Seed by owner, call use cases, or document integration exceptions |
| Mocking repository in a test claiming "DB committed" | Never hit real database/transaction | DB integration with commits and final assertions |
| Mocking event publisher then claiming listener ran | Proves only mock invocation | `PublishedEvents` and separate consumer test |
| Using `@SpringBootTest` for every module test | Masks context boundaries and missing dependencies | `@ApplicationModuleTest` with right module/mode |
| `@ApplicationModuleTest(ALL_DEPENDENCIES)` to "silence errors" | Context bloats and can obscure test goals | Define right dependencies/fixtures; keep isolated tests isolated |
| Reflection calling B's internal class | Avoids imports yet still breaks ownership | Public API/contract or B's own test |
| Shared helper `createEverything()` | Hides setup, side effects, and transactions | Separate Arrange–Act–Assert; organize helpers by owner |

Not every row in column one is forbidden in all circumstances. **When testing the owning module's own implementation**, internal access is normal. What matters is **owner, test goal, and claimed evidence**.

## 2. Decision Criterion: Whose Contract Is the Test Protecting?

Before writing a test, identify **the module under test** and its collaborators.

Suppose a modular monolith has three modules:

- `catalog`: manages product data, exposes `ProductLookup`.
- `orders`: accepts orders via `PlaceOrder`, calls `catalog.ProductLookup`, emits `OrderSubmitted`.
- `shipping`: consumes `OrderSubmitted` and maintains its own state.

Expected type dependency graph:

```mermaid
flowchart LR
    Orders["orders"] -->|"ProductLookup"| Catalog["catalog"]
    Shipping["shipping"] -->|"OrderSubmitted"| Events["orders::events"]
```

There is **no** `shipping → orders.internal` edge and **no** `orders → shipping` edge.

During test review, ask:

- If an **orders** test only verifies order acceptance, must it understand catalog's product tables? **No**: it can stub `ProductLookup`.
- If a **shipping** test only verifies event handling, must it run `PlaceOrder` or orders's repository? **No**: it can publish the public event contract.
- If a **collaboration** test must prove the real catalog adapter, may it mock `ProductLookup`? **No**, because mocking removes the exact component under verification.
- If a **database integration** test must prove commits and unique constraints, may it use an in-memory projection? **No**.

The right path depends on **the contract under verification**, not merely whether the test compiles and passes.

## 3. Minimal Production APIs to Prevent Shortcuts

The Java snippets below follow one consistent setup: Java 17+ for `record`, matching Spring Boot and Spring Modulith, JUnit 5, and AssertJ. The example does not persist orders to a DB; database integration is distinguished separately.

### 3.1. Catalog Exposes a Read Contract

File `src/main/java/com/acme/shop/catalog/ProductLookup.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

A JDBC/JPA implementation inside `catalog.internal` can exist in a real project. Orders tests **must not** import that implementation merely to prepare a product.

### 3.2. Orders Exposes Use Case and Event

File `orders/PlaceOrder.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface PlaceOrder {
    UUID place(UUID productId, int quantity);
}
```

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

File `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

The `OrderSubmitted` contract signifies **the request passed validation in the example**. It does not automatically prove the order committed, stock was reserved, or shipment occurred.

### 3.3. Dependency Rules for Both Modules

File `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

File `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

These two annotations define **permitted interfaces**. Never turn `orders.internal` into a public named interface just for shipping test convenience.

### 3.4. Orders's Real Implementation Lives in internal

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

    private final ProductLookup catalog;
    private final ApplicationEventPublisher publisher;

    DefaultPlaceOrder(
            ProductLookup catalog,
            ApplicationEventPublisher publisher) {
        this.catalog = catalog;
        this.publisher = publisher;
    }

    @Override
    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        if (!catalog.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        UUID orderId = UUID.randomUUID();
        publisher.publishEvent(new OrderSubmitted(
            orderId, productId, quantity
        ));

        return orderId;
    }
}
```

`DefaultPlaceOrder` is **package-private**. It uses public `catalog.ProductLookup`, importing nothing from `catalog.internal.*` or `shipping.internal.*`.

### 3.5. Layout Separating Ownership

```text
src/main/java/com/acme/shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java
│   └── internal
│       └── ...                # catalog's real provider if needed
├── orders
│   ├── package-info.java
│   ├── PlaceOrder.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── DefaultPlaceOrder.java
└── shipping
    ├── package-info.java
    ├── ShippingStatus.java
    └── internal
        ├── ShippingProjection.java
        └── OnOrderSubmitted.java

src/test/java/com/acme/shop
├── ModuleArchitectureTests.java
├── ModuleDiscoveryTests.java
├── orders
│   ├── OrdersModuleTests.java
│   └── internal
│       └── DefaultPlaceOrderUnitTests.java
├── shipping
│   └── ShippingModuleTests.java
└── testing
    └── TestSourceBoundaryRules.java
```

The `src/test` path differs from `src/main` at the **build source set** level, while a test's Java package can match the production package it tests.

## 4. Shortcut 1: Tests Importing Another Module's Internal Repository

A pattern to avoid in `shipping` tests:

```java
package com.acme.shop.shipping;

// CODE ILLUSTRATING AN ARCHITECTURAL VIOLATION.
// Assumes these internal types have Java public visibility.
import com.acme.shop.orders.internal.OrderEntity;
import com.acme.shop.orders.internal.OrderRepository;

class ShippingSetup {

    // createOrderByWritingOrdersRepository(...)
}
```

Even when `OrderEntity` and `OrderRepository` are Java `public`, in Spring Modulith they remain **orders's implementation API**. Shipping tests suddenly know the schema and repository that production `shipping` is forbidden to use.

### 4.1. Fix with Shipping's Input Contract

File `src/test/java/com/acme/shop/shipping/ShippingEvents.java`:

```java
package com.acme.shop.shipping;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;

// Test-only: builds public event contract, never touches orders.internal.
final class ShippingEvents {

    private ShippingEvents() {}

    static OrderSubmitted submitted(UUID orderId) {
        return new OrderSubmitted(
            orderId,
            UUID.randomUUID(),
            2
        );
    }
}
```

When the goal is solely **the consumer reacting to an event**, the event contract is sufficient input. There is no need to instantiate orders entities/repositories and hope an event fires.

### 4.2. What If Committed Data Is Truly Needed?

That is a **different integration test**. Then invoke orders's public use case and let transactions commit, or seed data using an explicitly controlled fixture owned by orders, and observe cross-module results. Never rebrand a test using internal SQL as a "module boundary test" merely because it produced the desired outcome.

## 5. Shortcut 2: @Import Pulling in Out-of-Scope Internal Beans

Suppose an `orders` test wants real catalog data, yet instead of writing a collaboration test, it directly imports an adapter:

```java
package com.acme.shop.orders;

import com.acme.shop.catalog.internal.JdbcProductLookup;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

// INTENTIONALLY WRONG IN INTENT.
// Compiles only if JdbcProductLookup is Java public.
@ApplicationModuleTest
@Import(JdbcProductLookup.class)
class OrdersWithHiddenCatalogAdapterTests {}
```

Problems:

- Orders tests know catalog's internal implementation.
- `@Import` injects out-of-scope beans while **the production module graph isn't structured accordingly**.
- `STANDALONE` tests lose their expected isolation.
- Once the adapter adds DataSource/transaction dependencies, the test drags in extra infrastructure and muddies its goal.

### 5.1. Right Way When Testing Only Orders Logic

Keep `@ApplicationModuleTest` in `STANDALONE` and supply a **mock of the public interface** `ProductLookup`. The test knows nothing of JDBC/JPA adapters.

### 5.2. Right Way When Testing Real Collaboration

Use `DIRECT_DEPENDENCIES` for orders when the module graph has `orders → catalog`, letting Spring Modulith Test load real beans, supply matching DB/test infrastructure, and **avoid mocking the exact collaborator under verification**.

### 5.3. Key Distinction

Both approaches are valuable, provided they are named and reported accurately:

| Test | Catalog Collaborator | Can It Conclude the Real Catalog Adapter Works? |
|---|---|---|
| Orders isolated module test | `@MockitoBean ProductLookup` | No |
| Orders with direct dependencies | Real catalog bean | Potentially, if test triggers and asserts full behavior |
| Orders full system/API test | Full app and needed infrastructure | Potentially, within test environment scope |
| Orders test manually `@Import`ing internal adapter | Hand-pulled bean | May run, yet test obscures boundaries/ownership |

## 6. Orders Module Tests Must Not Widen Public APIs Due to Missing Beans

A `STANDALONE` `@ApplicationModuleTest` can lack `ProductLookup` because catalog isn't loaded. **A missing bean is a TestContext setup matter**, not a reason to move `JdbcProductLookup` to the root package or make `orders` depend on `catalog.internal`.

Valid example, file `src/test/java/com/acme/shop/orders/OrdersModuleTests.java`:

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
    void acceptsKnownProductAndPublishesEvent(
            PublishedEvents events) {
        UUID productId = UUID.randomUUID();
        when(catalog.exists(productId)).thenReturn(true);

        UUID orderId = orders.place(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });

        verify(catalog).exists(productId);
    }

    @Test
    void rejectsUnknownProductWithoutPublishing(
            PublishedEvents events) {
        UUID productId = UUID.randomUUID();
        when(catalog.exists(productId)).thenReturn(false);

        assertThatThrownBy(() -> orders.place(productId, 2))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessage("Unknown product");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
        verify(catalog).exists(productId);
    }

    @Test
    void invalidQuantityDoesNotTouchCatalog(
            PublishedEvents events) {
        assertThatThrownBy(() ->
            orders.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order item");

        verifyNoInteractions(catalog);
        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

### 6.1. Why Does This Test Take No Shortcuts?

- The test calls **`orders.PlaceOrder` public API**, without instantiating internal implementations.
- The mock sits on **`catalog.ProductLookup` public contract**, not an internal repository.
- Spring constructs orders's real `DefaultPlaceOrder` bean.
- `PublishedEvents` observes events published inside the context.
- Assertions claim **orders behavior** under simulated collaborators, without overclaiming "catalog integration succeeded."

`@MockitoBean` is a Spring Framework 6.2+ API; older Spring Boot setups must use the mock-bean annotation supported by that version. Plain Mockito `@Mock` does not become a Spring bean automatically.

### 6.2. How a Test Loses Its Value

If you replace `@Autowired PlaceOrder` itself with a Mockito mock and stub it:

```java
// Pointless test if the goal is proving real PlaceOrder logic.
@MockitoBean PlaceOrder orders;
```

the test may verify only **what the test itself stubbed**, never exercising the implementation under verification.

**Mock only the external boundary around the subject**, never the subject itself.

## 7. Shortcut 3: Moving Fixtures into src/main for Spring Scanning

A test-only class like:

```java
// MUST NOT be placed in src/main/java
package com.acme.shop.catalog;

import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class AlwaysTrueProductLookup implements ProductLookup {

    @Override
    public boolean exists(UUID productId) {
        return true;
    }
}
```

can accidentally be scanned by Spring in production. When a real adapter exists, the application ends up with **two `ProductLookup` candidates** or worse, runs the fake in production by mistake.

### 7.1. Properly Scoped Test-Specific Beans

Replace it with `@TestConfiguration` in `src/test` and explicit `@Import`:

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

    static final UUID KNOWN = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Autowired PlaceOrder orders;

    @Test
    void publishesUsingTestOnlyCatalog(PublishedEvents events) {
        UUID orderId = orders.place(KNOWN, 2);

        assertThat(events.ofType(OrderSubmitted.class))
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

Limits of this test mirror mocked tests: it **does not** test the real catalog adapter. Yet it leaks no fakes into production and requires no extra public production APIs.

### 7.2. Avoid Unintentionally Registering Competing Providers

One context might simultaneously carry `@MockitoBean ProductLookup`, a fake `@Bean ProductLookup`, and a real catalog bean if the mode widens. That invites confusing overrides, qualifier mismatches, or bean ambiguity.

Each test should intentionally pick **one strategy**: mocks/fakes for isolation, or real adapters for integration.

## 8. Shortcut 4: @SpringBootTest for Every Module Test

`@SpringBootTest` builds a full application context per test configuration. It is great for **full-context wiring** and integration tests, yet poor as a default when the goal is keeping module tests isolated.

A test like:

```java
@SpringBootTest
class OrdersModuleTests {
    // Test uses every bean in the application.
}
```

does not prove `orders` works in `STANDALONE` scope against controlled contracts. It can stay green simply because providers from catalog, shipping, and many other modules happen to be present.

### 8.1. Pick Scope by What Must Be Proven

| Goal | Initial Scope Choice | Reason |
|---|---|---|
| Orders logic, public contracts | `@ApplicationModuleTest` STANDALONE | Makes external-module collaborators explicit |
| Orders with real catalog implementation | `DIRECT_DEPENDENCIES` | Matches outgoing `orders → catalog` dependency |
| Orders with transitive dependency chain | `ALL_DEPENDENCIES` when needed | Wider scope, must be justified |
| Full-app Spring wiring | `@SpringBootTest` | Verifies real providers and configuration |
| Transactions/databases/after-commit events | Integration tests with matching transaction infra | Wide context does not replace commit assertions |

### 8.2. Bootstrap Modes Do Not Fix the Architecture Graph

`ALL_DEPENDENCIES` does not make an `orders → catalog.internal` import valid. It only chooses which modules load into TestContext. If `ApplicationModules.verify()` reports an out-of-policy dependency, fix **the production type reference**, rather than changing test mode to "make it run."

### 8.3. Never Equate a Green Spring Context with a Green Module Graph

An `@SpringBootTest` can boot cleanly even when production modules form a **type dependency cycle** solely through non-bean DTOs/records. Independent `verify()` is essential.

## 9. How Much Internal Access May the Owning Module's Own Tests Have?

There is no reason to forbid `orders` from testing its own implementation. For example, `DefaultPlaceOrder` is package-private:

```text
src/main/java/com/acme/shop/orders/internal/DefaultPlaceOrder.java
src/test/java/com/acme/shop/orders/internal/DefaultPlaceOrderUnitTests.java
```

Unit tests in **the same Java package** can call its package-private constructor without altering production visibility:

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

class DefaultPlaceOrderUnitTests {

    @Test
    void publishesTheExpectedEventToThePublisher() {
        ProductLookup catalog = mock(ProductLookup.class);
        ApplicationEventPublisher publisher =
            mock(ApplicationEventPublisher.class);

        UUID productId = UUID.randomUUID();
        when(catalog.exists(productId)).thenReturn(true);

        DefaultPlaceOrder subject =
            new DefaultPlaceOrder(catalog, publisher);

        UUID orderId = subject.place(productId, 2);

        ArgumentCaptor<OrderSubmitted> captured =
            ArgumentCaptor.forClass(OrderSubmitted.class);
        verify(publisher).publishEvent(captured.capture());

        assertThat(captured.getValue().orderId())
            .isEqualTo(orderId);
        assertThat(captured.getValue().quantity())
            .isEqualTo(2);
    }
}
```

### 9.1. Differences Between Unit Tests and Module Tests

This unit test knows **orders's own** internal class without crossing module boundaries; it verifies a call on a **mock publisher**.

`OrdersModuleTests` in Section 6 invokes the public interface with real Spring-managed beans and uses `PublishedEvents`. Both tests serve **different purposes**.

Never make `DefaultPlaceOrder` `public` just to put unit tests in `com.acme.shop.tests`. Putting tests close to implementations leaks far less API surface.

## 10. Consumer Shipping Tests Need Not Route Through Orders Implementation

Shipping's public observation API:

```java
package com.acme.shop.shipping;

import java.util.UUID;

public interface ShippingStatus {
    boolean hasReceived(UUID orderId);
}
```

Demo projection, file `shipping/internal/ShippingProjection.java`:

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
    public boolean hasReceived(UUID orderId) {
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

Consumer test in package `shipping`:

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
    void handlesPublicOrderEventWithoutOrdersRepository() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(new OrderSubmitted(
            orderId, UUID.randomUUID(), 2
        ));

        assertThat(status.hasReceived(orderId)).isTrue();
    }
}
```

This test imports neither `orders.internal.*` nor `PlaceOrder`. It tests **consumer behavior against the input contract**.

Condition: `@EventListener` currently dispatches synchronously under default Spring config, and the projection stores IDs in memory only. Switching to after-commit/async listeners requires changing transaction triggers and result waiting.

### 10.1. Separate Three Levels of Evidence

```mermaid
flowchart LR
    Producer["Orders test"] -->|"PublishedEvents"| Contract["OrderSubmitted"]
    Contract -->|"Consumer test"| Handled["Shipping projection receives"]
    Handled -->|"DB integration"| Committed["Post-commit state"]
```

**Published** does not prove **Handled**. **Handled in-memory** does not prove **Committed**.

A helper `submitAndAssertShipping()` that runs multiple steps and returns a boolean should not be used to claim all three levels were verified without explicit assertions and transaction boundaries.

## 11. Shortcut 5: Replacing Persistence with Mocks and Claiming DB Was Tested

If production code uses orders's `OrderRepository`, unit/module tests can mock the repository to verify when `save(...)` is called. Yet an assertion like:

```java
verify(repository).save(any());
```

proves only **that the mock method was invoked**, not that:

- Rows were written to the database.
- Transactions committed.
- Constraints, foreign keys, or unique indexes held.
- Data can be read back from another transaction.
- JPA mappings, migrations, or DB-specific behavior work.

### 11.1. When Is Mocking a Repository Reasonable?

When the subject is a domain service or branch logic and persistence is an out-of-scope collaborator. Name the test after the behavior verified, such as `callsRepositoryForValidOrder`.

### 11.2. When Is Mocking a Dangerous Shortcut?

When tests or quality reports state "verified order persists after commit," "verified duplicate protection," or "verified transaction rollback" based solely on Mockito interactions. Real database integration tests are required.

### 11.3. How Does Testcontainers Help?

Testcontainers lets tests run against a production-aligned database engine, yet a running container alone is insufficient. Tests must execute the use case, cross commits, and assert stored state and constraints.

Never treat `@SpringBootTest` or `@DataJpaTest` alone as proof. Assertions and transaction setup determine what a test proves.

## 12. Shortcut 6: Fixtures Writing Directly to Another Module's Database

A shipping test doing:

```sql
-- ILLUSTRATIVE DATA SAMPLE, not a recommended default setup.
INSERT INTO orders_internal_order (id, status)
VALUES ('00000000-0000-0000-0000-000000000001', 'ACCEPTED');
```

easily bypasses orders's schema invariants without going through public use cases. The row may exist without passing orders's validation, event publishing, or transaction semantics.

### 12.1. Distinguish Three Test-Data Tiers

| Goal | Better Preparation | When Direct SQL May Be Needed |
|---|---|---|
| Consumer receives event | Publish public `OrderSubmitted` directly | Usually unnecessary |
| Orders–catalog collaboration | Call public use case / owner-backed fixture provider | When specific DB states are needed, documented explicitly |
| Persistence / migrations / constraints | Seed data inside owning module's tests and assert DB | Can be reasonable |
| Cross-module system workflow | Call entry points/APIs like production | Background seeding possible with cleanup and justification |

**We do not forbid SQL in every test.** Yet cross-schema/module SQL is a dependency outside the type graph; `ApplicationModules.verify()` may not detect it. Review ownership, migration contracts, and impact when schemas change.

### 12.2. Exceptions Must Be Documented Explicitly

If an integration test genuinely needs multi-module database seeding, document:

- Why public APIs are insufficient.
- Which table belongs to which module.
- Whether seeded data honors minimal invariants.
- How transactions, commits, and cleanup are handled.
- Who updates fixtures when the provider's schema changes.
- That the test does not prove behaviors bypassed by seeding.

## 13. Shortcut 7: Reflection, String Bean Lookups, and Component Scanning

Direct Java imports are not the only source of coupling.

Example:

```java
// CODE TO SCRUTINIZE: avoids type imports yet still knows internal names.
Class<?> type = Class.forName(
    "com.acme.shop.orders.internal.DefaultPlaceOrder"
);
```

Or:

```java
Object bean = context.getBean("defaultPlaceOrder");
```

A shipping test doing this still depends on orders's implementation, even though static type-dependency rules may miss string/reflection relationships.

Likewise, an overly broad `@ComponentScan("com.acme.shop")` or `@Import` in a module test can pull unintended beans into the context.

### 13.1. When Is Reflection Still Legitimate?

Framework/library tests, serialization compatibility checks, migrations, or special operational checks may use reflection intentionally. Document **goal**, **scope**, and **owner**, rather than using it casually to bypass another module's public API.

### 13.2. Practical Review Checklist

Look for warning signs:

- `Class.forName("...internal...")`.
- `getBean("name")` referencing another module's implementation name.
- `@Import` of another module's internals.
- `@ComponentScan` in tests widening context scope unexpectedly.
- Test helpers calling `setAccessible(true)` via reflection to mutate another module's state.
- SQL touching tables owned by another module.

Never rely solely on `verify()` for these dynamic links.

## 14. Architecture Tests Guard Production Code

File `src/test/java/com/acme/shop/ModuleArchitectureTests.java`:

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

App root:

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

`verify()` checks Spring Modulith-supported rules on the application module model, typically module cycles, implementation/internal API access, and `allowedDependencies`.

### 14.1. Check Model Scope to Avoid "False PASS"

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void discoversAllExpectedModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("shipping")).isPresent();
    }
}
```

If `ShopApplication` is in the wrong package or module detection is customized, `verify()` on a model missing protected modules provides incomplete evidence. Discovery tests catch that risk.

### 14.2. Negative Test Catching Internal Production Dependencies

On a test branch:

1. Create a Java `public` type in `catalog.internal`.
2. Make a **production** class in `orders` use that type in a field, constructor, or method signature.
3. Run `ModuleArchitectureTests`; expect a violation.
4. Remove the out-of-policy dependency and use `catalog.ProductLookup`.
5. Re-run `verify()`.

Adding only an unused import may not produce a dependency visible to class-file analysis. Use a real type reference, and **never leave violating code** on the main branch.

## 15. Why Is verify() Insufficient to Catch Shortcuts in Test Sources?

In an application where:

```text
src/main/java:
  shipping --> orders::events

src/test/java:
  ShippingTest --> orders.internal.OrderEntity
```

`ApplicationModules.verify()` typically focuses on the module model and production type dependencies. **Never assume** every class in `src/test` and every reflective/SQL dependency is analyzed under the exact same policy.

To stop cross-module internal imports in test sources, add a **test-only architecture rule** with verified scope.

### 15.1. A Dedicated ArchUnit Rule for Test Classes

Example using ArchUnit core, executed from JUnit 5:

```java
package com.acme.shop.testing;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;

class TestSourceBoundaryRules {

    @Test
    void shippingTestsMustNotDependOnOrdersInternals() {
        JavaClasses testClasses = new ClassFileImporter()
            .withImportOption(new ImportOption.OnlyIncludeTests())
            .importPackages("com.acme.shop");

        noClasses()
            .that().resideInAPackage("com.acme.shop.shipping..")
            .should().dependOnClassesThat()
                .resideInAPackage("com.acme.shop.orders.internal..")
            .check(testClasses);
    }
}
```

**Point to confirm:** `OnlyIncludeTests` recognizes class-file locations per ArchUnit conventions; with custom source layouts/classpaths, confirm the importer actually loads the right test classes and helpers. The negative test in Section 15.2 matters more than merely seeing JUnit pass.

### 15.2. Negative Test for the Test-Source Rule

1. Add a **real type reference** from a shipping test to `orders.internal.SomePublicInternalType`, assuming Java public visibility so the test compiles.
2. Run `TestSourceBoundaryRules` alone.
3. Confirm the rule fails and points to the offending edge.
4. Remove the reference and re-run to confirm it passes.

If the importer misses the new test class, the rule can show a "false green." Verify class import conditions—for instance by asserting imported class counts or using a build-appropriate canary.

### 15.3. Do Not Make the Rule Overly Broad

A unit test `orders.internal.DefaultPlaceOrderUnitTests` **is allowed** to access internal classes of **orders itself**. Rules must distinguish **cross-module violations**, not ban every package named `internal`.

### 15.4. ArchUnit Also Misses Dynamic Coupling

SQL, reflection, and bean name strings need code review, tests, or separate checks. Never write "test-source boundaries are completely protected" just because ArchUnit compiles and passes.

## 16. Shortcut 8: Shared Test Utilities Obscuring Ownership

A shared helper like:

```text
src/test/java/com/acme/shop/testing/ShopTestUtils.java

createProduct()
saveOrderByRepository()
createShipment()
publishEvent()
waitForProcessing()
assertAllDatabaseRows()
```

makes writing tests convenient, yet stops module tests from distinguishing cleanly:

- Was data created via public APIs or internal repositories?
- Did the use-case transaction commit?
- Was the event really published or mocked?
- Did the consumer actually run, or did the helper write results directly?
- Which assertions belong to producer, consumer, or DB?

### 16.1. Split Utilities by Owner and Contract

| Need | Preferred Placement | Public Surface |
|---|---|---|
| Orders input samples | `orders` test sources | `UUID`, quantity, and public request types |
| `OrderSubmitted` sample for shipping | `shipping` test sources | `orders::events` |
| Factory for catalog JPA entities | `catalog.internal` test sources | Owner's own internal scope |
| PostgreSQL Testcontainers config | Integration-test infrastructure | Infrastructure management only |
| Cross-module data setup | Dedicated owned integration test | Document public API/DB exceptions |
| Assertions for HTTP flows | System/API test helpers | Outcomes observed via public endpoints |

You do not need a shared factory just because two tests repeat a couple of lines constructing `new OrderSubmitted(...)`. Shared abstractions carry coupling and ownership costs.

### 16.2. Test-Only Artifacts Are Not Public Production Module APIs

If multiple Gradle projects truly need a shared contract fixture, `java-test-fixtures` can publish a dedicated test variant; yet that is **build-level sharing**, not authorization for other modules' tests to import production implementations.

In a single Gradle project holding multiple Spring Modulith application modules, local `src/test` helpers are often sufficient.

## 17. Shortcut 9: Isolated Tests Reported as Integration Tests

This is not a syntax bug, but a **quality-reporting error**.

| Test Executed | Actual Evidence Proven | Claim That Must Never Be Made |
|---|---|---|
| Mockito unit test | Method invoked mock properly | "Persistence committed" |
| Orders `@ApplicationModuleTest` with `@MockitoBean ProductLookup` | Orders logic and published events | "Real catalog adapter integrated" |
| Shipping module test with in-memory projection | Listener handled input event | "Shipment persisted to DB" |
| `@SpringBootTest` contextLoads | Configuration suffices to boot that context | "Module dependency graph is acyclic" |
| `ApplicationModules.verify()` | Analyzed architectural rules pass | "Event and DB behavior works" |
| Testcontainers container-start test | Container infrastructure starts | "Migrations, constraints, and transactions are right" |

### 17.1. Name Tests After the Contract They Prove

Clear names:

- `publishesOrderSubmittedForKnownProduct`.
- `doesNotPublishForUnknownProduct`.
- `shippingHandlesOrderSubmitted`.
- `reservationIsUniqueAfterDuplicateDelivery`.
- `orderWriteCommitsBeforeAfterCommitListenerProcesses`.

Vague names:

- `works`.
- `endToEndSuccess` when all downstream components are mocked.
- `savesOrder` when only calling `verify(repository).save(...)`.
- `allModulesValid` when running only `@SpringBootTest`.

Every good test name reveals **the path and outcome** under verification.

## 18. Shortcut 10: @Transactional Tests Masking Commit Boundaries

In Spring Test, a test method marked `@Transactional` typically runs inside a test transaction rolled back afterward. If production listeners use `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener`, they may not execute as expected because **the producer/test never crossed a matching commit**.

Tests can fail in two directions:

- **False green:** asserting an entity sitting in the persistence context and claiming it committed.
- **False red:** expecting an after-commit listener to fire even though the test transaction never committed.

### 18.1. Checklist for Testing After Commit

1. Clarify transactions created by **the production use case** and by **the test**.
2. Use isolated data and let paths **genuinely commit** when the contract requires it.
3. For async listeners, wait on **observable conditions** instead of fixed sleeps.
4. Read data from a separate post-commit transaction/context.
5. Test that rollbacks create no out-of-contract side effects.
6. On retries/replays, assert idempotency via **durable outcomes**, not just booleans.
7. If using an event publication registry, verify incomplete-publication policies for your specific version and config.

### 18.2. Never Call Every Event Listener Asynchronous

`@EventListener` with Spring's default event multicaster typically runs synchronously on publish. `@TransactionalEventListener(AFTER_COMMIT)` and `@ApplicationModuleListener` carry distinct transaction/async semantics.

Swapping annotations can leave the **module dependency graph** unchanged while altering runtime behavior. Hence `verify()` can never replace event/transaction integration tests.

## 19. Testing Idempotency Without Shortcuts

An event can be processed multiple times. Never claim "idempotent" solely because an in-memory `Set`-backed projection returns `hasReceived(orderId) == true` after two publishes.

Suppose a reservation/shipment must create at most **one record** per order:

```sql
CREATE TABLE shipping_request (
    request_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_shipping_request_order UNIQUE (order_id)
);
```

This is an **illustrative schema**, assuming one shipping request per order. A domain with multiple packages/shipments needs a different key.

### 19.1. What Must a Valid Integration Test Include?

- Send the same event with one `orderId` multiple times using the real listener mechanism under test.
- Wait for processing if asynchronous.
- Ensure involved transactions have completed.
- Query the table from an appropriate context.
- Assert row counts and business status, not merely `boolean seen`.
- Test races/concurrency if multiple workers operate.
- Clean up data without relying on test execution order.

Mocking a repository and verifying `save` once checks **only an invocation in a mocked execution path**, proving nothing about atomicity or unique constraints under duplicate deliveries.

## 20. Decision Table: When to Mock vs. Use Real Components

| Component | Internal Unit Test | Module Test STANDALONE | Collaboration / Integration |
|---|---|---|---|
| Subject core logic | Real | Real | Real |
| External-module public port | Mock/fake usually suitable | `@MockitoBean`/fake suitable | Real bean if testing integration |
| External-module internal implementation | Do not import | Do not `@Import` | Used only indirectly via valid public API/config |
| ApplicationEventPublisher | Mock if checking calls | Real when using `PublishedEvents` | Real |
| Database repository | Can mock | Depends on goal | Real when checking DB semantics |
| Transaction / commit | N/A for pure logic | Not necessarily verified | Must cross real commit when contract demands |
| Async listener | Can test handler logic directly | Module test with matching setup | Wait for observable outcome |
| Downstream consumer | Not needed | Not loaded by default | Included when flow requires |

This is a **goal-based selection matrix**, not a ranking of good vs. bad tests. A heavily mocked test remains valuable whenever it accurately reports what it checks.

## 21. CI Quality Gate Blocking Recurring Shortcuts

Do not rely solely on code reviews: many shortcuts can be blocked automatically.

```mermaid
flowchart TD
    PR["Pull request"] --> MOD["ApplicationModules.verify() + discovery"]
    PR --> TS["Test-source ArchUnit checks"]
    PR --> PK["Build/test artifact inspection"]
    MOD --> GATE{"Boundary gates pass?"}
    TS --> GATE
    PK --> GATE
    GATE -->|No| REWORK["Fix source, fixtures, or dependencies"]
    GATE -->|Yes| UNIT["Unit + @ApplicationModuleTest"]
    UNIT --> INT["Event / DB / transaction integration"]
    INT --> FINAL{"All required checks pass?"}
    FINAL -->|Yes| REVIEW["Eligible for review/merge"]
    FINAL -->|No| REWORK
```

**Three distinct gate types:**

- **Module architecture gate:** blocks production code violations: cycles, `internal`, `allowedDependencies`.
- **Test/source-set hygiene gate:** blocks cross-module internal imports in test fixtures, fakes leaking into production artifacts, or test configs leaking into runtime.
- **Behavior/integration gate:** blocks mocks/fixtures from stripping required evidence, enforced through concrete test assertions and coverage.

### 21.1. Common Check Commands

```bash
# Run only the architecture test if the build configures Surefire/JUnit accordingly.
./mvnw -Dtest=ModuleArchitectureTests test

# Run full lifecycle through verify per active Maven configuration.
./mvnw verify

# Gradle: select only the architecture test.
./gradlew test --tests "com.acme.shop.ModuleArchitectureTests"

# Gradle: run configured test task.
./gradlew test
```

These commands are **not execution results** from this lesson. Real builds may use separate profiles/Failsafe, Gradle `integrationTest` tasks, and container services. CI must confirm required test groups actually ran without skips.

### 21.2. Artifact and Source-Set Checks

After building the production artifact, check:

- Are `OrdersModuleTests.class` or `ShippingEvents.class` inside the JAR?
- Were `FakeCatalogConfig.class` or SQL test data copied into the runtime artifact?
- Were test-only dependencies accidentally declared in `implementation`/runtime scope?
- Does production have fake `@Component` beans added solely to make tests pass?
- Do test sources reference `B.internal` across modules, and did the rule scan those classes?

Example manual check on an existing JAR:

```bash
# Replace path with your real project build output.
jar tf build/libs/shop.jar
```

`ApplicationModules.verify()` does not prove test classes were excluded from production packaging. That is a separate question.

## 22. Negative Testing: Making Tests Turn Red for the Right Reason

A quality gate is only trustworthy once you know **it actually catches the target fault**.

| Experiment on Temporary Branch | Gate That Must Turn Red | What to Confirm |
|---|---|---|
| Production orders imports and uses `catalog.internal` type | `verify()` | Analyzer sees the dependency |
| Shipping test references `orders.internal` type | Test-source ArchUnit rule | Importer loaded the test classes |
| Fake test bean moved into `src/main` | Build/artifact policy | Real artifact check/rule exists |
| `DefaultPlaceOrder` emits wrong quantity | `PublishedEvents` test | Test asserts payload, not just event existence |
| `OnOrderSubmitted` listener removed | Shipping module test | Test asserts consumer effect |
| Real catalog bean swapped for mock in collaboration test | Collaboration test review/gate | Real contract still verified |
| Producer rolls back yet after-commit consumer creates side effect | Transaction/event integration | Test inspects post-rollback data |
| Duplicate event creates two shipping rows | DB idempotency test | Constraint/assertion catches duplicate effect |

**Never keep these violations on the main branch.** After proving the gate fails, revert, re-run, and record results for the merge-candidate commit.

### 22.1. Common Pitfall: Skipped Tests Leaving the Pipeline Green

If a test-source rule or DB integration test was `@Disabled`, excluded from Maven/Gradle tasks, or omitted from required checks, a green pipeline **does not** mean shortcuts are blocked.

Quality reports must record **test counts, failures, skips, commit SHA, and environment scope**.

## 23. PR Review Checklist for New Tests or Fixtures

Use this table directly in code reviews. The "Required Evidence" column asks authors to point to real tests or checks rather than answering "looks good."

| # | Question | Expected Evidence |
|---|---|---|
| 1 | Which module and contract does the test verify? | Test name, public API, or internal owner |
| 2 | Does it import `<other-module>.internal`? | Diff and test-source rule |
| 3 | Does the test use reflection/bean names to invoke internal classes? | String search, `@Import`, component scans |
| 4 | Is `@ApplicationModuleTest` in the right module package? | Package declaration, bootstrap scope |
| 5 | Why was STANDALONE/DIRECT/ALL chosen? | Rationale for real vs. mocked collaborators |
| 6 | Does `@MockitoBean` mock only collaborators, never the subject? | Bean wiring in test |
| 7 | Do fakes/fixtures stay inside test scope? | Source set/build/artifact checks |
| 8 | Were any classes/entities/repositories turned `public` solely for tests? | Production API diff |
| 9 | Do event tests assert count, type, and payload? | `PublishedEvents` assertions |
| 10 | Do consumer tests go through public event contracts? | Imports and input path |
| 11 | Do tests claiming DB commit use a real DB and commit assertions? | Integration test + final data |
| 12 | Are retries/idempotency verified via business effects? | Constraints, row counts, post-handling state |
| 13 | Did `ApplicationModules.verify()` and discovery run? | CI test report |
| 14 | Did test-source and artifact boundary checks run? | Rule result, JAR inspection |
| 15 | Were matching negative tests run for new gates? | Red–green results on test branch |
| 16 | Were any tests skipped or run against a different commit? | Required checks on active revision |

**Review criterion:** not every change requires every test kind. Yet every major claim in a PR must have **matching execution paths and measurements**, never bypassing the very contract it purports to verify.

## 24. Workflow for Fixing a "Shortcut" Test Without Losing Coverage

When discovering a test importing another module's internals, do not immediately delete the test or mock everything. Proceed in order:

1. **Record original behavior:** what does the test currently prove? Which assertions are genuinely worth keeping?
2. **Identify owners** of every type, repository, and data fixture.
3. **Trace the valid production path** from input to outcome.
4. **Split the test by goal** if the old test mixed producer, consumer, and DB reads.
5. **Switch setup** to public APIs, event contracts, or fixtures owned by the owning module.
6. **Keep internal unit tests** inside the owning module's test sources when verifying details.
7. **Write module tests** using `@MockitoBean`/fakes for out-of-scope collaborators.
8. **Add real collaboration tests** if the contract demands real providers or databases.
9. **Add gates blocking shortcuts**: `verify()` for main, test-source rules for tests, artifact checks for packaging.
10. **Run red–green checks**, restore valid code, and confirm all required checks pass.

This refactors **the verification path**, not merely swapping imports to silence a linter. If the test stops exercising a critical behavior after refactoring, add a replacement test.

## 25. Hands-On Exercise: Blocking Cross-Module Shortcuts

**Context:** a Spring Boot app with `catalog`, `orders`, and `shipping`. Shipping tests currently use `orders.internal.OrderRepository` to create orders; orders tests directly import `catalog.internal.JdbcProductLookup`; a `FakeCatalog` sits in production main sources.

### Part A — Point Out Every Shortcut

1. Draw the intended production graph `orders → catalog` and `shipping → orders::events`.
2. List internal imports inside tests.
3. Classify helpers by owning module and source set.
4. Flag production classes converted to `public` solely so tests could call them.
5. Identify conclusions backed only by mocks yet described as integration.

### Part B — Establish Proper Contracts

1. Create `catalog.ProductLookup` in the root API.
2. Create `orders.PlaceOrder` and package-private implementation `DefaultPlaceOrder`.
3. Create `orders.events.OrderSubmitted` and `@NamedInterface("events")`.
4. Declare `orders` may use `catalog` and `shipping` may use only `orders::events`.
5. Write `ModuleArchitectureTests` and `ModuleDiscoveryTests`.

### Part C — Fix Module Tests

1. Write `OrdersModuleTests` in `com.acme.shop.orders` with `@MockitoBean ProductLookup`.
2. Assert `PublishedEvents` contains one `OrderSubmitted` with matching payload.
3. Write negative tests for unknown product and quantity 0.
4. Write internal unit tests in `orders.internal` calling the package-private implementation.
5. Remove `JdbcProductLookup` from `@Import` when the goal is isolated logic.
6. To test the real provider, create a dedicated collaboration test with matching mode and infrastructure.

### Part D — Fix Consumer and Fixtures

1. Write `ShippingEvents.submitted(orderId)` in shipping's test sources.
2. Write `ShippingModuleTests` publishing the input event and asserting `ShippingStatus`.
3. Remove all `orders.internal` imports from shipping tests.
4. If testing a real DB, create a dedicated integration test asserting post-commit state.
5. Never treat an in-memory boolean projection as proof of durable idempotency.

### Part E — Guard Boundaries with Gates

1. Run `ApplicationModules.verify()` on production modules.
2. Add an ArchUnit test-source rule blocking `shipping tests → orders internal`.
3. Inject an intentional type reference in shipping tests to confirm the importer/rule fails.
4. Move `FakeCatalog` out of production main sources; use `@TestConfiguration` or mocks.
5. Inspect production artifacts to ensure fakes and test configs are absent.
6. Corrupt the event payload so the producer test fails; remove the listener so the consumer test fails.
7. Revert faults and run required checks on the merge-candidate commit.
8. Report evidence: every rule/test, executed/skipped counts, environment, and limits.

**Expected outcome:** zero cross-module internal access in production or tests per policy, no fixtures leaking into runtime, module tests mock only genuinely out-of-scope collaborators, integration tests preserve provider/DB evidence, and CI catches regressions.

## 26. Review Questions

**1. Is a `shipping` test importing a Java `public` class in `orders.internal` valid because the Java compiler allows it?**

Not from Java visibility alone. The test couples to another module's implementation; follow boundary policies and use public/named interfaces.

**2. When may a unit test use an internal implementation?**

When the implementation is **owned by the exact module under test**, typically placing the test in the same Java package to access package-private constructors/classes.

**3. Why can `@Import(catalog.internal.JdbcProductLookup.class)` be a shortcut?**

Because it drags an external module's implementation into the test context and couples tests to catalog details instead of the `ProductLookup` contract.

**4. Is `@MockitoBean ProductLookup` valid in orders STANDALONE tests?**

Yes, when testing orders logic with a simulated catalog collaborator. Still, never claim the real catalog implementation was tested.

**5. Why avoid mocking `PlaceOrder` itself inside orders's module test?**

Because then the implementation under test never executes; assertions end up testing only what the test stubbed.

**6. What is `@TestConfiguration` used for?**

It registers intentional test-only beans without forcing fake `@Component` classes into `src/main`.

**7. Does a green `@SpringBootTest` prove the module graph obeys `allowedDependencies`?**

No. You need `ApplicationModules.verify()` independently.

**8. Does `verify()` automatically check every class in `src/test`?**

Do not assume so. Check analysis scope and add test-source rules to block cross-module internal imports.

**9. Why avoid using reflection to invoke another module's internal beans?**

It still creates implementation coupling, merely shifting from an explicit type dependency to a harder-to-detect dynamic dependency.

**10. What does `PublishedEvents` prove?**

That the producer emitted asserted event types, counts, and payloads inside the test context; it does not prove consumer handling or database commits.

**11. When should `DIRECT_DEPENDENCIES` be used?**

When real beans from direct dependency modules are needed to test collaboration; never to hide an out-of-policy production dependency.

**12. Why are two publishes and one boolean `hasReceived` insufficient to prove idempotency?**

Because two buggy side effects can still yield boolean `true`; assert durable data/effects and constraints.

**13. What shortcut does Testcontainers help prevent?**

It supplies a truer DB engine when verifying persistence and constraints; still, tests must cross commits and assert outcomes.

**14. Should a test-source ArchUnit rule ban every `internal` package?**

No. An owning module's tests may inspect its own internal implementations; block **cross-module internal dependencies**.

**15. Why do quality gates need negative testing?**

To ensure rules and tests truly detect target bugs rather than passing because an importer missed classes or tests were skipped.

## Conclusion

**Keeping tests from creating architectural shortcuts** means keeping **verification paths aligned with real contracts**. Owning-module tests may inspect their own internal implementations, while cross-module tests should rely on public APIs or named event interfaces. Mocks and fakes are valid for testing isolated behavior, not substitutes for integration evidence. Fixtures belong strictly in test scope, never as excuses to widen production public APIs or pull implementations arbitrarily into TestContext.

In **SPRING_MODULITH_VERIFICATION_TESTING**, sustainable protection combines **`ApplicationModules.verify()`** for the production module graph, **test-source rules** for cross-module test dependencies, **artifact checks** keeping fixtures out of production, **`@ApplicationModuleTest`/`PublishedEvents`** for behavior, and **DB/transaction integration tests** for durable outcomes. Turn these checks into a **CI quality gate**, validate critical shortcuts with negative tests, and always report accurately what each test actually proves.
