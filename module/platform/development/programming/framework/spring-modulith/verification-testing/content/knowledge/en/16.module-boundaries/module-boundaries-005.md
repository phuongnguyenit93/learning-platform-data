# Testing Public APIs Instead of Implementation Packages

In a Spring Boot application built with Spring Modulith, class A being able to call class B is not enough to confirm a valid relationship between two modules. A type inside `catalog.internal` may be declared `public` in Java, Spring may still instantiate its bean, and even unit tests may pass. Yet that **does not turn that type into the public API of the `catalog` application module**.

Practicing **testing public APIs instead of implementation packages** keeps business boundaries stable: other modules see only **published contracts**, without directly depending on repositories, entities, adapters, listeners, or persistence mechanics of the target module. Spring Modulith supports this model through package conventions, `@NamedInterface`, `@ApplicationModule(allowedDependencies = ...)`, and `ApplicationModules.verify()`.

This lesson belongs to the **Module boundaries** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Beyond verifying architectural boundaries, it shows how to write `@ApplicationModuleTest` suites against public APIs, test producer–consumer events and data/integration, and build a **CI quality gate** to prevent invalid dependencies or regressions during refactoring.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **Java `public`** from the **public API of a Spring Modulith application module**.
2. Identify what constitutes an **implementation package** and why other modules must not import from it.
3. Design a narrow public API that avoids leaking JPA entities, repositories, and implementation classes.
4. Intentionally expose a subpackage via `@NamedInterface` and constrain dependencies with `allowedDependencies`.
5. Write `ApplicationModules.of(...).verify()` to catch implementation-package access, disallowed dependencies, and module cycles.
6. Write `@ApplicationModuleTest` suites calling **public interfaces** and replacing external-module collaborators with appropriate mocks rather than mocking another module's internal implementations.
7. Verify event contracts on both sides without conflating "published," "handled," and "committed."
8. Design a regression test suite and code review checklist to protect public APIs in CI.

## 2. Core Answer: Public at Which Layer?

A call from module `orders` to `catalog` is only valid when evaluated across all of these layers.

| Layer | Question to Ask | Example |
|---|---|---|
| **Java visibility** | Does Java allow using the type? | `catalog.internal.JpaProductCatalog` declared `public` |
| **Module API visibility** | Does the type belong to the API published by `catalog`? | `catalog.ProductCatalog` in the module's root package |
| **Dependency policy** | Is `orders` permitted to depend on `catalog` or the specified sub-interface? | `allowedDependencies = "catalog"` |
| **Module graph** | Does the new edge create a dependency cycle or break an architectural rule? | `orders → catalog → orders` |
| **Business responsibility** | Is this a contract meant to be shared or an implementation detail? | Calling `ProductCatalog.find(...)` instead of `ProductJpaRepository.findById(...)` |

Spring Modulith can automatically verify many **structural rules**, especially internal API usage, forbidden dependencies, and module cycles. However, it **does not automatically infer the full business semantics** of an interface, event compatibility across versions, or database table ownership. Those require additional design and testing.

A helpful practical rule:

> Module A should depend on **the contract B commits to maintaining**, not on **how B currently implements that contract**.

## 3. Running Problem: catalog, orders, shipping

Suppose a retail application has three business capabilities:

- `catalog` owns the product catalog and supplies minimal information for ordering use cases.
- `orders` accepts requests, reads catalog's **public API**, and publishes an event.
- `shipping` observes events published by orders; it does not need access to orders's internal repositories or services.

Proposed package structure:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java           # public API
│   ├── ProductSnapshot.java          # public data contract
│   └── internal
│       ├── DemoProductCatalog.java   # implementation
│       ├── ProductEntity.java        # persistence model (hypothetical)
│       └── ProductJpaRepository.java # persistence adapter (hypothetical)
├── orders
│   ├── package-info.java
│   ├── PlaceOrder.java               # public API
│   ├── events
│   │   ├── package-info.java         # named interface
│   │   └── OrderSubmitted.java
│   └── internal
│       ├── DefaultPlaceOrder.java    # use case implementation
│       └── OrderRepository.java      # persistence adapter (hypothetical)
└── shipping
    ├── package-info.java
    ├── ShippingStatus.java
    └── internal
        ├── ShippingProjection.java
        └── OnOrderSubmitted.java
```

Under Spring Modulith's **default** module detection, direct subpackages of `com.acme.shop` are typically recognized as three application modules. Projects customizing module detection must check against the actual model produced by `ApplicationModules`.

### 3.1. Desired Type Dependency Graph

```mermaid
flowchart LR
    Orders["orders"] -->|"ProductCatalog and ProductSnapshot"| CatalogAPI["catalog public API"]
    Shipping["shipping"] -->|"OrderSubmitted"| OrdersEvent["orders::events"]
```

Read each arrow in the direction **module using type → module owning type**. In this diagram:

- `orders` is permitted to use `catalog.ProductCatalog` and `catalog.ProductSnapshot`.
- `orders` does not reference `catalog.internal.DemoProductCatalog` or `ProductJpaRepository`.
- `shipping` depends on `orders::events`, not on `orders.internal.DefaultPlaceOrder`.
- `orders` does not need to know `shipping`'s listener classes.

### 3.2. Why Is This Boundary Valuable?

If `catalog` switches from JPA to JDBC, or changes entities, indexes, and caching, `orders` still relies solely on the `ProductCatalog` contract. When an implementation change **preserves the committed behavior of the API**, orders code may not need any changes.

If `orders` directly imports `ProductJpaRepository`, every storage change in catalog risks cascading into orders. That creates **implementation coupling**, reducing the independence of application modules.

The examples below use in-memory demo data. They focus on **boundary verification**, not proving inventory, transactions, or production orders are durably saved.

## 4. An Application Module's Public API Is More Than the public Modifier

In the standard Spring Modulith model:

- The module's root package, such as `catalog`, forms the **default API surface**.
- Subpackages such as `catalog.internal` are treated as **internal** unless explicitly exposed with an appropriate mechanism.
- `@NamedInterface` can designate a set of types/subpackage as a named public interface.

Java still applies its own access rules. For instance, a package-private class in the module root package does not become accessible from code in other packages. Conversely, a `public` class in an `internal` package does not automatically become part of the module's public API.

### 4.1. Three Snippets Often Confused

**Public API in the module model:**

```java
package com.acme.shop.catalog;

public interface ProductCatalog {
    // Contract surface other modules are permitted to use.
}
```

**Internal implementation despite being Java public:**

```java
package com.acme.shop.catalog.internal;

public class LegacyProductService {
    // public in Java, yet still an internal implementation of catalog.
}
```

**Internal implementation more strongly hidden via package-private:**

```java
package com.acme.shop.catalog.internal;

class JpaProductCatalog {
    // Only types in the same Java package can access it directly.
}
```

Where possible, package-private lets the Java compiler add an extra defense layer. Yet **you cannot rely solely on package-private**: some implementations must be `public` for frameworks or internal subpackage structure. Spring Modulith architecture verification is still needed to enforce module relationships.

### 4.2. Public Interfaces Are Commitments, Not Convenience Dumping Grounds

Moving every repository, entity, mapper, or service into the root package just to make `verify()` pass is a sign of weak design. Every public type expands what other modules can couple to.

Expose only genuinely needed capabilities:

| External Need | API to Consider | Avoid Exposing by Default |
|---|---|---|
| Check whether product exists | `ProductCatalog.find(...)` or `exists(...)` | `ProductJpaRepository` |
| Fetch minimal product data | `ProductSnapshot` or appropriate value object | JPA `ProductEntity` |
| Submit an order request | `PlaceOrder.submit(...)` | `DefaultPlaceOrder` implementation |
| Notify that request was accepted | `OrderSubmitted` event contract | Internal `OrderAggregate` |
| Check shipment status | `ShippingStatus.seen(...)` | `ShippingProjection` and storage schema |

**A narrow API does not mean minimizing method count at all costs.** It must be clear enough to fulfill business responsibilities without leaking implementation details the owning module might change.

## 5. Designing catalog's Contract Around orders's Needs

File `catalog/ProductSnapshot.java`:

```java
package com.acme.shop.catalog;

import java.math.BigDecimal;
import java.util.UUID;

public record ProductSnapshot(
    UUID productId,
    boolean available,
    BigDecimal unitPrice
) {}
```

File `catalog/ProductCatalog.java`:

```java
package com.acme.shop.catalog;

import java.util.Optional;
import java.util.UUID;

public interface ProductCatalog {
    Optional<ProductSnapshot> find(UUID productId);
}
```

This is a **public query contract**. It expresses precisely the information orders needs: ID, availability flag, and unit price. It reveals nothing about which JPA relationships, tables, or caches a product entity uses.

### 5.1. Why Return ProductSnapshot Instead of ProductEntity?

Suppose `ProductEntity` has implementation-oriented fields such as:

- Primary key ID and version for optimistic locking;
- Relationship mappings to category and supplier;
- Storage status or soft-delete flags;
- Hibernate annotations and lazy-loading collections.

If a public API returns the entity directly, consumers can accidentally couple to catalog's persistence model. Later database changes become difficult because other modules rely on that type.

`ProductSnapshot` is a data structure **committed to by the API owner**, constructible from entities, caches, or external services. Even so, this record remains a contract, so changing its fields or semantics must be treated as a real API change.

### 5.2. A Demo Implementation Kept Inside catalog.internal

The illustrative example intentionally uses a fixed product ID to avoid needing a database:

```java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.ProductCatalog;
import com.acme.shop.catalog.ProductSnapshot;
import java.math.BigDecimal;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class DemoProductCatalog implements ProductCatalog {

    private static final UUID DEMO_ID = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Override
    public Optional<ProductSnapshot> find(UUID productId) {
        if (!DEMO_ID.equals(productId)) {
            return Optional.empty();
        }

        return Optional.of(new ProductSnapshot(
            DEMO_ID,
            true,
            new BigDecimal("12.50")
        ));
    }
}
```

Module `orders` **does not need to import** `DemoProductCatalog`. It knows only `ProductCatalog`. If catalog switches to a JPA adapter, orders stays unchanged because the contract stays unchanged.

This implementation is illustrative only: a real application must resolve products, sellability, pricing, and staleness windows; reading a snapshot **is not equivalent to reserving stock or locking a price**.

## 6. Defining orders's Public API

So consumers of the use case need not know the implementation class, `orders` also exposes a narrow interface.

File `orders/PlaceOrder.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface PlaceOrder {
    UUID submit(UUID productId, int quantity);
}
```

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderSubmitted(
    UUID requestId,
    UUID productId,
    int quantity,
    BigDecimal total
) {}
```

Returning a `UUID` here merely represents an accepted request ID in the demo use case. No order is persisted in the example; thus `OrderSubmitted` means **the request passed minimal checks and was published**, not that an order committed to the database.

### 6.1. Orders Is Permitted to Depend on catalog

In `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

`allowedDependencies` limits **the permitted dependency direction from orders** to other application modules. Types in catalog's public API can be used by orders; internal implementations still do not become public.

### 6.2. Registering a Named Interface for the Event Contract

In `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

The `orders::events` interface lets other modules consume the event contract without accessing orders's internal implementation.

In `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

Shipping may only reference orders's `events` interface in this design; it may not call `orders.internal.DefaultPlaceOrder` or `orders.internal.OrderRepository`.

## 7. Proper Implementation: Depend on Interfaces Rather Than Implementations

File `orders/internal/DefaultPlaceOrder.java`:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.ProductCatalog;
import com.acme.shop.catalog.ProductSnapshot;
import com.acme.shop.orders.PlaceOrder;
import com.acme.shop.orders.events.OrderSubmitted;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultPlaceOrder implements PlaceOrder {

    private final ProductCatalog catalog;
    private final ApplicationEventPublisher events;

    DefaultPlaceOrder(
            ProductCatalog catalog,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.events = events;
    }

    @Override
    public UUID submit(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order input");
        }

        ProductSnapshot product = catalog.find(productId)
            .orElseThrow(() ->
                new IllegalArgumentException("Unknown product")
            );

        if (!product.available()) {
            throw new IllegalStateException("Product unavailable");
        }

        if (product.unitPrice() == null
                || product.unitPrice().signum() <= 0) {
            throw new IllegalStateException("Invalid product price");
        }

        BigDecimal total = product.unitPrice()
            .multiply(BigDecimal.valueOf(quantity));

        UUID requestId = UUID.randomUUID();

        events.publishEvent(new OrderSubmitted(
            requestId, productId, quantity, total
        ));

        return requestId;
    }
}
```

Key relationships in this code:

- `DefaultPlaceOrder` is an implementation inside `orders.internal` implementing **orders's own public API `PlaceOrder`**.
- `DefaultPlaceOrder` calls `catalog.ProductCatalog`, never `catalog.internal.DemoProductCatalog`.
- `ProductSnapshot` is a data contract in catalog's public API, not a persistence entity.
- `OrderSubmitted` sits in a subpackage exposed by orders for consumers; orders using its own event type creates no cross-module dependency.
- `ApplicationEventPublisher` is a Spring Framework API; publishing the event creates no type dependency from orders to shipping.

This design lets tests verify **orders's behavior through `PlaceOrder`**, rather than forcing tests or other modules to know what concrete class `DefaultPlaceOrder` is.

## 8. Invalid Case: Using Another Module's Implementation Package

Suppose a developer has an internal catalog repository, `public` in Java for implementation convenience:

```java
package com.acme.shop.catalog.internal;

import java.util.UUID;

// Illustrative example of an internal type with Java public visibility.
public interface ProductJpaRepository {
    boolean existsById(UUID productId);
}
```

A new service in orders does this:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.internal.ProductJpaRepository;

// INTENTIONALLY VIOLATING MODULE BOUNDARIES.
class BadOrderValidation {

    private final ProductJpaRepository repository;

    BadOrderValidation(ProductJpaRepository repository) {
        this.repository = repository;
    }

    boolean productExists(java.util.UUID productId) {
        return repository.existsById(productId);
    }
}
```

If `ProductJpaRepository` is Java `public` and on the classpath, the code compiles. Spring may create the bean and inject the repository if configured. A unit test mocking the repository can even return `true` and pass.

**Yet orders now depends on a type inside `catalog.internal`.** That breaks catalog's API boundary, even though `orders` has `allowedDependencies = "catalog"`.

### 8.1. Why Doesn't allowedDependencies = "catalog" Save It?

Two independent rules:

1. Is orders allowed to create a dependency edge to **module catalog**? — Yes.
2. Is orders allowed to use **any type in catalog**, including internal packages? — No.

Satisfying only the first condition is insufficient. `ApplicationModules.verify()` must catch references to internal APIs within the analyzed model.

### 8.2. Fix via Contracts, Not Visibility

Preferred fixes:

- Use `ProductCatalog.find(...)` or design a public API fitting the real use case.
- Keep repositories and entities inside catalog.
- Do not move `ProductJpaRepository` to the root package just to silence warnings.
- Do not add `@NamedInterface("internal")` to the implementation package as a quick workaround.
- Update tests to verify **the public contract**.

A change that merely turns `verify()` green while exposing storage details publicly can make the architecture harder to maintain long-term.

## 9. Even a Public API Type Can Be Misused Against Policy

There is another error unrelated to `internal`: using a **genuinely public API** in violation of the source module's dependency policy.

Suppose `shipping` tries to call `catalog.ProductCatalog`. That type is published, yet shipping is only allowed to depend on `orders::events`.

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.catalog.ProductCatalog;

// Fragment intentionally creating a dependency violating shipping's policy.
class DirectCatalogQuery {

    private final ProductCatalog products;

    DirectCatalogQuery(ProductCatalog products) {
        this.products = products;
    }
}
```

This creates a `shipping → catalog` edge. Target API visibility is valid, yet **shipping's policy forbids that edge**.

| Situation | Target API Public? | Dependency Direction Allowed? | Verdict |
|---|---|---|---|
| Orders uses `catalog.ProductCatalog` | Yes | Yes | Valid in example |
| Orders uses `catalog.internal.ProductJpaRepository` | No | Allowed to depend on catalog generally | Still forbidden |
| Shipping uses `orders.events.OrderSubmitted` | Yes, via `orders::events` | Yes | Valid in example |
| Shipping uses `catalog.ProductCatalog` | Yes | No | Forbidden by policy |
| Shipping uses `orders.internal.DefaultPlaceOrder` | No | Only allowed `orders::events` | Forbidden on both layers |
| Orders calls `shipping.ShippingStatus` | Public if in root package | No | Forbidden and risks a cycle |

**Conclusion:** "public API" and "permitted dependency" are **two conditions that must be evaluated together**.

## 10. Named Interface: When Public APIs Belong in a Subpackage

Some teams prefer separating public contracts from the root package like this:

```text
catalog
├── api
│   ├── package-info.java
│   ├── ProductCatalog.java
│   └── ProductSnapshot.java
└── internal
    ├── JpaProductCatalog.java
    └── ProductJpaRepository.java
```

This is an **alternative design choice** to putting `catalog.ProductCatalog` in the root package, not two structures meant to coexist. If moving APIs into subpackage `catalog.api`, expose it intentionally:

File `catalog/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.catalog.api;
```

If orders needs only this interface, declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::api"
)
package com.acme.shop.orders;
```

And orders code imports `com.acme.shop.catalog.api.ProductCatalog`, instead of importing `catalog.internal.*`.

### 10.1. Difference Among the Three Notations

| Notation | Meaning |
|---|---|
| `catalog` | Target module by name, with its public API allowed by policy |
| `catalog::api` | Named interface `api` exposed by catalog |
| `catalog.internal` | Java subpackage, **not automatically public API** |

`::` is Spring Modulith metadata syntax referencing a **named interface**; dots in a Java package name do not automatically turn a package into a named interface.

### 10.2. Named Interfaces Are Not a Way to Open Every Implementation

Exposing `catalog::api` is useful when keeping public contracts cleanly in their own subpackage. However, putting `@NamedInterface("api")` on the same package containing repository/entity implementations expands the dependency surface unintentionally.

Expose **business contracts**, not a "technical backdoor" package.

### 10.3. Avoid Dependency Cycles Even When Both Interfaces Are Public

If catalog starts using `orders.PlaceOrder` while orders uses `catalog.ProductCatalog`, the graph becomes cyclic:

```mermaid
flowchart LR
    Orders["orders"] --> Catalog["catalog"]
    Catalog --> Orders
```

Both ends being public API does not make a cycle valid. Architecture verification and business responsibility review remain essential.

## 11. Architecture Verification: Catching Internal Access Directly in JUnit

In the root package `com.acme.shop`, create:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class PublicApiBoundaryTests {

    @Test
    void verifiesModuleApisAndDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model; `verify()` checks rules supported by Spring Modulith, typically:

- No dependency cycles between application modules.
- No usage of types belonging to another module's **internal part**.
- No violations of `@ApplicationModule(allowedDependencies = ...)`.

### 11.1. What Makes Verification Trustworthy

A green test must be accompanied by confirming **the right module scope was detected**. For this lesson's example:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void findsBusinessModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("shipping")).isPresent();
    }
}
```

If the project uses custom module names or detection rules, tests must reflect the actual configuration. A green `verify()` on a model missing the packages meant to be protected creates a false sense of security.

### 11.2. Testing a Violation to Prove the Architecture Test Fails

On a test branch, add a real type reference from orders to `catalog.internal.ProductJpaRepository`:

```java
// Intentionally invalid fragment, only for use on a test branch.
private final com.acme.shop.catalog.internal
    .ProductJpaRepository repository;
```

Merely adding an unused `import` may not produce a detectable dependency in compiled bytecode. Make sure the type is genuinely referenced in a field, constructor parameter, or signature while keeping valid Java compilation.

Expectations:

1. Java compilation succeeds because the type is `public`.
2. The architecture test reports a module boundary violation.
3. Fix the code to use public `ProductCatalog`.
4. Re-run and confirm the architecture test passes.

Never commit intentional violations to the main branch. If the test does not turn red, inspect which rule runs, how modules are detected, and whether the type reference was analyzed.

### 11.3. What verify() Does Not Replace

`verify()` does **not** automatically prove:

- Prices, quantities, or business states are accurate.
- Spring beans actually wire cleanly under every profile.
- Events were handled by consumers.
- Database data committed or transactions rolled back properly.
- Dynamic links via reflection, SQL, URLs, or string class names obey ownership.
- Public APIs did not undergo breaking semantic changes while preserving signatures.

Therefore architecture tests must accompany module tests and integration tests rather than replace them.

## 12. Testing Behavior Through Public Interfaces, Not Implementations

After architecture tests check dependency permissions, we must verify `orders` behavior. In `@ApplicationModuleTest`, tests should use **`PlaceOrder`**, not `DefaultPlaceOrder`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductCatalog;
import com.acme.shop.catalog.ProductSnapshot;
import com.acme.shop.orders.events.OrderSubmitted;
import java.math.BigDecimal;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrdersPublicApiTests {

    @Autowired PlaceOrder orders;

    @MockitoBean ProductCatalog products;

    @Test
    void publishesEventThroughPublicUseCase(
            PublishedEvents events) {

        UUID productId = UUID.randomUUID();

        when(products.find(productId)).thenReturn(
            Optional.of(new ProductSnapshot(
                productId, true, new BigDecimal("12.50")
            ))
        );

        UUID requestId = orders.submit(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.requestId()).isEqualTo(requestId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
                assertThat(event.total())
                    .isEqualByComparingTo(new BigDecimal("25.00"));
            });

        verify(products).find(productId);
    }

    @Test
    void rejectsMissingProductWithoutEvent(
            PublishedEvents events) {

        UUID productId = UUID.randomUUID();
        when(products.find(productId)).thenReturn(Optional.empty());

        assertThatThrownBy(() -> orders.submit(productId, 2))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessage("Unknown product");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }

    @Test
    void rejectsInvalidInputBeforeCallingCatalog(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.submit(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order input");

        verifyNoInteractions(products);
        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

Here:

- `@Autowired PlaceOrder orders` depends solely on the **public API of the module under test**.
- `@MockitoBean ProductCatalog products` replaces **the catalog module's public collaborator**, rather than mocking a class in `catalog.internal`.
- Internal beans like `DefaultPlaceOrder` are still created by Spring inside module scope and exposed through the interface.
- `PublishedEvents` observes real events published within Spring TestContext.
- Tests assert **payloads, return values, and failure paths**, not merely bean existence.

### 12.1. Spring Version Note

`@MockitoBean` lives in `org.springframework.test.context.bean.override.mockito` in Spring Framework versions supporting this mechanism (6.2+). Older Spring Boot projects may use Spring Boot Test's `@MockBean`.

Pick the annotation matching your project's dependency management; **never put both `@MockitoBean` and `@MockBean`** on the same type just to fix an import error. This lesson demonstrates syntax for environments providing `@MockitoBean`.

### 12.2. Why Not @Autowired the Implementation?

A test injecting:

```java
// Should not be treated as a public contract test:
@Autowired DefaultPlaceOrder implementation;
```

binds directly to a concrete implementation class. If that class is renamed or replaced by a decorator or adapter while **the `PlaceOrder` contract stays intact**, tests may break unnecessarily.

For **boundary contract tests**, invoke the API consumers are allowed to use. Internal implementation tests still have a place, yet they should be named and scoped accurately: they are **implementation tests**, not proof of public API stability.

### 12.3. Mocked Tests Do Not Prove Catalog Works

`OrdersPublicApiTests` can pass even if catalog's real JPA adapter has SQL bugs or missing migrations, because catalog was mocked. The accurate conclusion is:

> Given the simulated catalog responses, orders's public use case processes inputs and emits events per the executed assertions.

To conclude that catalog's implementation works, write separate catalog module/integration tests.

## 13. Testing the catalog Module Through Its Own Public API

The module owning an implementation may test internal details, yet it should also have tests checking **behavior through its public contract**.

Example placed in package `com.acme.shop.catalog`:

```java
package com.acme.shop.catalog;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class CatalogPublicApiTests {

    private static final UUID DEMO_ID = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Autowired ProductCatalog products;

    @Test
    void exposesProductThroughContract() {
        ProductSnapshot snapshot = products.find(DEMO_ID)
            .orElseThrow();

        assertThat(snapshot.productId()).isEqualTo(DEMO_ID);
        assertThat(snapshot.available()).isTrue();
        assertThat(snapshot.unitPrice())
            .isEqualByComparingTo(new BigDecimal("12.50"));
    }

    @Test
    void returnsEmptyForUnknownProduct() {
        assertThat(products.find(UUID.randomUUID())).isEmpty();
    }
}
```

This test uses the in-memory `DemoProductCatalog` from Section 5, so its evidence applies only to that demo implementation. If the real catalog uses PostgreSQL, replace or complement it with **database integration tests** covering real schema and adapters.

Key point: **consumer tests know nothing of the implementation; provider tests may know it yet should still verify the public contract consumers rely on**.

### 13.1. Two Test Suites Hold Two Different Responsibilities

| Test Suite | Owner | What It Checks |
|---|---|---|
| `CatalogPublicApiTests` | catalog | The `ProductCatalog` contract is fulfilled by catalog's implementation |
| `OrdersPublicApiTests` | orders | Orders's use case handles `ProductCatalog` responses properly |
| `PublicApiBoundaryTests` | application-wide | Orders does not access catalog internal or create bad dependencies |
| Orders + catalog integration test | collaboration scope | Real beans of both modules wire and work together |

No single suite fully replaces the others.

## 14. DIRECT_DEPENDENCIES: Testing Two Modules Collaborating via Real Public APIs

When you need to prove `orders` initializes with the real `ProductCatalog` bean, expand `@ApplicationModuleTest`:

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

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersCatalogCollaborationTests {

    @Autowired PlaceOrder orders;

    @Test
    void usesCatalogBeanThroughPublicApi(PublishedEvents events) {
        UUID productId = UUID.fromString(
            "00000000-0000-0000-0000-000000000001"
        );

        UUID requestId = orders.submit(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.requestId()).isEqualTo(requestId);
                assertThat(event.total())
                    .isEqualByComparingTo("25.00");
            });
    }
}
```

With `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)`, module test scope covers orders and **modules orders directly depends on**, here catalog.

The example assumes `DemoProductCatalog` is registered as a bean with no competing implementation causing ambiguous injection. The test exercises the real demo implementation in the context, **not catalog's SQL**. If a real adapter requires a DataSource, the test needs corresponding infrastructure.

### 14.1. Three Bootstrap Modes Are Not Three Architectural Permission Levels

| Bootstrap Mode | Test Scope | Key Reminder |
|---|---|---|
| `STANDALONE` | Module under test | Can mock/fake external-module APIs |
| `DIRECT_DEPENDENCIES` | Module and direct dependencies | Can run real beans of dependency modules |
| `ALL_DEPENDENCIES` | Module and transitive dependencies | Does not mean all consumers are loaded |

A dependency on `catalog.internal` remains wrong even if `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` lets Spring locate catalog's bean. **Runtime test scope never overrides architectural access permissions**.

### 14.2. Never Use ALL_DEPENDENCIES to Fix a Broken Architecture

Suppose catalog depends back on orders, forming a cycle; widening the test context does not break the cycle. You must refactor responsibilities, change coordination direction, or relocate contracts, then re-verify with `ApplicationModules.verify()`.

## 15. Event Contracts Are Also a Kind of Public API

A module does not expose only synchronous Java interfaces. Event contracts are part of **the interface consumed by other modules**.

In the example:

- Orders publishes `OrderSubmitted`.
- Shipping uses type `orders.events.OrderSubmitted`.
- `@NamedInterface("events")` makes that subpackage a published API.
- `allowedDependencies = "orders::events"` restricts shipping to that contract alone.

Runtime sequence:

```mermaid
sequenceDiagram
    participant Client
    participant Orders as orders.PlaceOrder
    participant Catalog as catalog.ProductCatalog
    participant Events as Spring event publisher
    participant Shipping as shipping listener

    Client->>Orders: submit(productId, quantity)
    Orders->>Catalog: find(productId)
    Catalog-->>Orders: ProductSnapshot
    Orders->>Events: publish OrderSubmitted
    Events-->>Shipping: dispatch event
    Orders-->>Client: requestId
```

Here shipping's type dependency goes **from shipping to orders::events**, opposite to runtime event delivery.

### 15.1. Consumers Need Only the Event Contract, Not the Producer's Implementation

Shipping can implement an in-memory projection for independent testing:

File `shipping/ShippingStatus.java`:

```java
package com.acme.shop.shipping;

import java.util.UUID;

public interface ShippingStatus {
    boolean seen(UUID requestId);
}
```

File `shipping/internal/ShippingProjection.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.shipping.ShippingStatus;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ShippingProjection implements ShippingStatus {

    private final Set<UUID> seenIds =
        ConcurrentHashMap.newKeySet();

    void record(UUID requestId) {
        seenIds.add(requestId);
    }

    @Override
    public boolean seen(UUID requestId) {
        return seenIds.contains(requestId);
    }
}
```

File `shipping/internal/OnOrderSubmitted.java`:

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
        projection.record(event.requestId());
    }
}
```

The listener uses only the event type in the named interface, without injecting `DefaultPlaceOrder` or orders's `OrderRepository`.

`ConcurrentHashMap.newKeySet()` records results only in demo JVM memory; it is not a production shipment system or proof of durable idempotency across restarts.

### 15.2. Consumer Module Test via Event Contract

```java
package com.acme.shop.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class ShippingPublicContractTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired ShippingStatus shipping;

    @Test
    void processesPublicEventContract() {
        UUID requestId = UUID.randomUUID();

        publisher.publishEvent(new OrderSubmitted(
            requestId,
            UUID.randomUUID(),
            2,
            new BigDecimal("25.00")
        ));

        assertThat(shipping.seen(requestId)).isTrue();
    }
}
```

This proves the consumer processes the incoming event within the context using the default synchronous `@EventListener`. It **does not** prove the producer publishes properly in production—that is verified by `OrdersPublicApiTests`.

### 15.3. Published, Handled, and Committed Are Three Separate Questions

```mermaid
flowchart LR
    P["Published: producer emits"] --> H["Handled: consumer processes"]
    H --> C["Committed: state durably saved"]
```

- `PublishedEvents` helps assert the producer published the right type, count, and payload.
- Consumer tests prove the listener handles a specific input event.
- Database/transaction integration tests prove required data committed cleanly.

If the listener is switched to `@ApplicationModuleListener` or an after-commit `@TransactionalEventListener`, asserting immediately after `publishEvent(...)` may fail. In that case, define the producer transaction and wait on a resulting state/event condition, optionally using Spring Modulith Test's `Scenario`.

## 16. Keeping Public APIs Stable Across Implementation Changes

Suppose catalog switches adapters:

```mermaid
flowchart TD
    Orders["orders"] --> API["catalog.ProductCatalog"]
    API --> OLD["JPA implementation"]
    API --> NEW["JDBC implementation"]
    OLD -. "replaced by" .-> NEW
```

The design goal is that consumers are not forced to alter imports when the provider switches from JPA to JDBC. Yet preserving the interface name alone is insufficient; the **semantics** of the contract must also be protected.

Example questions to document explicitly:

- Does `find(id)` return `Optional.empty()` when the product does not exist or also when hidden?
- Does `available` mean "listed for sale," "in stock," or "orderable"?
- Which currency is `unitPrice` in, and does it include taxes or discounts?
- Is price data a point-in-time snapshot at request time or mutable immediately?
- How long may callers cache results?
- How are system exceptions and timeouts handled?

If the meaning changes from "available = listed for sale" to "available = present in one specific warehouse" without updating the contract, structural tests stay green while business behavior breaks.

### 16.1. Two Protection Layers Must Work Together

| Kind of Change | Architecture Verification | Contract / Behavior Tests |
|---|---|---|
| Orders imports catalog's internal repository | Must fail if model detects modules properly | May stay green if mocked |
| Catalog switches JPA to JDBC while preserving API | Likely keeps passing | Must verify API behavior remains intact |
| `ProductSnapshot` changes fields/types | Compilation and dependencies may break | Check both producer and consumer contracts |
| `find(...)` changes semantics while keeping types | Not necessarily caught | Behavior/contract tests must catch |
| Shipping depends on API outside `orders::events` | `allowedDependencies` should fail | Isolated consumer test may miss |
| Event published right yet listener fails | Does not catch runtime failures | Consumer/integration tests catch |

A good public API needs **clear business semantics** so other teams know what they can rely on, not merely a list of Java signatures.

## 17. Database Ownership and Implementation Packages

Spring Modulith organizes module boundaries inside a modular monolith, yet does not automatically allocate separate databases per module. Modules may share a `DataSource`, transaction manager, or schema.

Thus one module can still access another module's data via dynamic SQL without creating an explicit Java type reference. For example, `orders` running native SQL against a table owned by catalog is data coupling requiring separate review; never assume `ApplicationModules.verify()` detects all of it.

### 17.1. A Public API Is Not Permission to Write Any Provider Table

Suppose `ProductCatalog.find(...)` is a read API. It **does not** permit orders to update prices or inventory quantities directly via SQL.

Data-boundary questions to make explicit:

- Which module owns each table and migration?
- Which APIs have authority to mutate state?
- Which flows require synchronous transactions?
- Are locks or versions needed against concurrent updates?
- After a module emits an event, has state already committed?
- If a consumer fails, how does the system retry or compensate?

### 17.2. Testing Data According to Real Risks

| Risk | Appropriate Test | What to Observe |
|---|---|---|
| Entity/repository mapping bug | Catalog database integration test | Data saves and reads back accurately |
| Migration missing column/constraint | Schema startup and CRUD tests | Schema matches code |
| Two requests race for the same stock | Concurrency integration test | No overselling per design |
| Re-processed event creates duplicate shipment | Consumer DB/idempotency test | Single durable side effect per business key |
| Producer commits yet consumer fails | Event/transaction integration test | Tracking publication, retries, and final state |
| Orders reads catalog tables directly | Ownership review + extra checks | No shortcut bypassing contracts |

**Testcontainers** can supply PostgreSQL/MySQL or matching infrastructure for integration tests. Yet starting a container alone proves nothing if tests do not assert transactions, constraints, and business outcomes.

### 17.3. Beware Transactions in Spring Test

A test method annotated with `@Transactional` typically runs inside a test transaction rolled back at completion. Listeners executing in `AFTER_COMMIT` or separate transactions have different observation points.

Therefore, to conclude an event was handled and data committed, design tests around **real transaction boundaries** rather than inspecting entities still sitting in an uncommitted persistence context.

## 18. When a Public API Is Not Enough Yet, What to Do Instead of Importing Internal?

A consumer might say: "`ProductCatalog` does not expose what I need, so I must call the internal repository." That is a signal to redesign the contract, not an excuse to break boundaries.

Preferred workflow:

1. **Pinpoint the exact business need:** what question must the consumer answer?
2. **Confirm ownership:** which module owns the data or decision?
3. **Design a narrow API on the provider:** return a meaningful value object or DTO without leaking storage.
4. **Check dependency direction:** is the source module permitted to use that API?
5. **Check for cycles:** would adding the new edge or API form a dependency cycle?
6. **Choose synchronous vs. event:** if the consumer needs data immediately, a query API fits; if notifying about a past occurrence, an event may fit.
7. **Write contract tests:** provider tests return the right semantics, consumer tests handle the right data; architecture tests guard boundaries.
8. **Enforce in CI gate:** the new rule must be checked on every change.

For instance, if shipping needs package weight, design a contract provided by the owning module rather than turning `shipping` into a reader of catalog's JPA entity.

### 18.1. Avoid Creating a Fake "Public API"

An interface like:

```java
public interface UniversalCatalogAccess {
    Object invoke(String operation, Object[] parameters);
}
```

may appear to hide repository types, yet it opens a backdoor: consumers depend on string operation names, compile-time checking weakens, and the business contract becomes ambiguous.

A good public API has **clear types and semantics**, narrow enough to protect ownership and stable enough for consumers to rely on.

## 19. Evidence Matrix: What Verifies APIs Instead of Implementations?

| Contract / Risk | Verification | Expected Evidence | Limit |
|---|---|---|---|
| Orders does not import `catalog.internal.*` | `ApplicationModules.verify()` | Internal violation turns red | Does not check SQL/reflection automatically |
| Orders depends only on catalog | `allowedDependencies` + `verify()` | Out-of-allowlist edge turns red | Depends on accurate module model |
| Shipping uses only `orders::events` | Named interface + `verify()` | No access to orders internal | Does not prove consumer runtime |
| Catalog implements `ProductCatalog` properly | Catalog module/contract tests | Inputs/responses match contract | In-memory demo does not prove DB |
| Orders uses catalog API properly | Orders module test + mock `ProductCatalog` | Validation, ID, event correct | Real catalog bean does not run |
| Orders wires to real catalog bean | `DIRECT_DEPENDENCIES` | Wiring and path asserted | Test scope/infra may be narrow |
| Shipping handles `OrderSubmitted` | Shipping module test | Projection/state matches event | Does not prove production commit |
| Post-commit database state is valid | DB/transaction integration test | Durable state and constraints valid | Requires matching environment |
| Every change is re-verified | CI required checks | Report tied to commit, no unplanned skips | Depends on CI configuration |

This table describes **an evidence-collection plan**, not executed results from a live project. When implementing, fill in actual test names, revisions, and pipeline reports.

## 20. CI Quality Gate: Protecting Public APIs Across Every Pull Request

A pull request can change an implementation and accidentally add a direct import into an internal package. Unit tests may stay green because logic is mocked; the architecture test must fail.

```mermaid
flowchart TD
    PR["Pull request / commit"] --> ARCH["Architecture test<br/>ApplicationModules.verify()"]
    PR --> PROVIDER["Provider public API tests<br/>catalog"]
    PR --> CONSUMER["Consumer module tests<br/>orders + PublishedEvents"]
    CONSUMER --> EVENT["Event/DB integration<br/>when needed"]
    ARCH --> GATE{"Required checks pass?"}
    PROVIDER --> GATE
    EVENT --> GATE
    GATE -->|Yes| REVIEW["Eligible for merge review"]
    GATE -->|No| FIX["Block merge, fix dependency/behavior"]
```

Essential setup:

- Run architecture verification on **the commit to be merged**, not on a prior green run.
- Verify expected modules are detected, avoiding green passes caused by missing scope.
- Run provider and consumer module tests with contract assertions, not merely context loading.
- For significant event/database/transaction changes, run required integration tests with appropriate infrastructure.
- Archive JUnit XML/test reports with executed, failed, and skipped counts.
- Mark required checks so failures or skipped mandatory tests cannot pass the gate.

Common commands when the project provides wrappers:

```bash
# Maven: tests in the test phase
./mvnw test

# Maven: phases up through verify per plugin config
./mvnw verify

# Gradle: configured test task
./gradlew test
```

Do not assume all integration tests run in those three commands. Some projects separate Maven Failsafe or a Gradle `integrationTest` task; CI must invoke the exact jobs defined by the team.

### 20.1. Testing Gate Effectiveness with Intentional Failures

On a test branch:

1. Make orders genuinely reference `catalog.internal.ProductJpaRepository`.
2. Confirm the architecture test fails, even if orders module tests stay green.
3. Restore the public `ProductCatalog` dependency.
4. Alter the producer to emit the wrong `quantity` or `total`.
5. Confirm `OrdersPublicApiTests` fails on its event assertion.
6. Restore valid code and verify both architecture and behavioral checks pass.

The test suite must prove **which bug is caught by which test group**. That matters far more than a large test count disconnected from real risks.

## 21. Code Review Checklist: Are Public APIs Used Properly?

When reviewing a change in an application module, ask:

- Which **module** owns the imported type?
- Is it in the module root package, a published named interface, or an implementation package?
- Is the type `public` only in Java, or truly part of the public module API?
- What `allowedDependencies` does the source module declare? Is the new edge permitted?
- Does the new edge create a module dependency cycle?
- Does the public API leak JPA entities, repositories, adapters, or storage internals?
- Does the consumer call a **contract** or depend on a concrete implementation class?
- Do tests inject the **public interface** rather than `internal.Default...`?
- When external-module collaborators are mocked, are test results interpreted within their true scope?
- If data/event APIs change, which provider and consumer tests catch regressions?
- Does `ApplicationModules.verify()` run in CI on the current commit?
- Is there any cross-boundary SQL or dynamic linking invisible to architecture verification?

If an answer is unclear, document the verification limit or add tests before treating the change as safe.

## 22. Hands-On Exercise: Blocking Implementation-Package Access

**Context:** build a Spring Boot application with three modules `catalog`, `orders`, and `shipping`. The goal is to prove only **public contracts** are consumed across modules; implementations can change while public behavior stays intact.

### Round A — Create Public APIs

1. Place `ShopApplication` in `com.acme.shop`.
2. Create `catalog.ProductCatalog` and `catalog.ProductSnapshot`.
3. Create `catalog.internal.DemoProductCatalog` as the demo implementation.
4. Create `orders.PlaceOrder` and `orders.internal.DefaultPlaceOrder`.
5. Create `orders::events` with `OrderSubmitted` and `@NamedInterface("events")`.
6. Constrain `orders` to depend only on `catalog`; `shipping` only on `orders::events`.
7. Draw the graph and explain the direction of each edge.

### Round B — Architecture Verification

1. Write `PublicApiBoundaryTests` calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Write `ModuleDiscoveryTests` confirming all three expected modules are detected.
3. Add a `public` type in `catalog.internal` and reference it in a field/constructor of orders.
4. Run the architecture test; observe the internal or illegal dependency violation.
5. Remove the bad reference, switch back to `ProductCatalog`, and re-run.
6. Try making shipping depend on `catalog.ProductCatalog`; confirm the `allowedDependencies` violation even though the target API is public.
7. Restore valid relationships.

### Round C — Testing Public Behavior

1. Write `OrdersPublicApiTests` in `@ApplicationModuleTest` STANDALONE.
2. Inject `PlaceOrder`, not `DefaultPlaceOrder`.
3. Mock `ProductCatalog` via `@MockitoBean` or the version-compatible mock-bean API.
4. Assert `OrderSubmitted` has matching ID, quantity, and total when catalog returns valid data.
5. Assert nothing is published when the product is unknown or quantity is invalid.
6. Write `CatalogPublicApiTests` using `ProductCatalog` to test the demo implementation's contract.
7. Compare **consumer mock tests** against **provider implementation tests**.

### Round D — Integration and CI Regression

1. Write a `DIRECT_DEPENDENCIES` test for orders using the real `DemoProductCatalog`.
2. Write `ShippingPublicContractTests` publishing `OrderSubmitted` directly and asserting shipping state.
3. If using a real database, add integration tests verifying migrations, transactions, data, and idempotency.
4. Add architecture tests, module tests, and required integration tests to CI.
5. Intentionally introduce an internal dependency and an event payload regression; confirm each corresponding test group fails.
6. Record the report: commit, `verify()` output, module tests, environment, skipped cases, and unproven scope.

**Completion criteria:** when catalog's implementation changes while preserving its contract, consumer code and public-API tests do not depend on implementation classes. Conversely, if an `internal` dependency appears, the architecture test catches it. If behavioral contracts change, corresponding provider/consumer tests fail.

## 23. Review Questions

**1. Is a `public` class in `catalog.internal` part of catalog's public API?**

Not by default. The `public` modifier is only Java-level visibility. An application module's public API depends on the package model and explicitly exposed interfaces.

**2. Why should orders inject `ProductCatalog` instead of `DemoProductCatalog`?**

Because the interface is the contract catalog commits to; implementations can swap without orders needing to know storage details.

**3. Does `allowedDependencies = "catalog"` allow orders to use `catalog.internal.ProductJpaRepository`?**

No. Permitted dependency direction and published API scope are two independent conditions.

**4. When should `@NamedInterface("api")` be used?**

When exposing a subpackage containing contracts, such as `catalog.api`, instead of placing contracts in the module's root package. Both declaration and reference must use the matching interface name.

**5. Why shouldn't you move a repository to the root package to make the architecture test stop failing?**

Because doing so turns an implementation detail into a public contract and increases coupling. Design a narrow API suited to the business need instead.

**6. What does `ApplicationModules.verify()` check here?**

Under Spring Modulith's supported model and rules, it detects type dependencies into internal parts, dependencies outside `allowedDependencies`, and module cycles.

**7. Does an `@ApplicationModuleTest` mocking catalog verify catalog's real repository?**

No. It verifies orders's behavior given simulated catalog responses. Separate provider/integration tests are needed for the real implementation.

**8. Which test should inject `PlaceOrder` instead of `DefaultPlaceOrder`?**

Tests verifying orders's **public use-case contract**, because consumers should not depend on internal implementation classes.

**9. If a public API keeps its signature yet changes data semantics, will `verify()` report it?**

Not necessarily. Behavior/contract tests are needed to guard data semantics and consumer assumptions.

**10. Does `PublishedEvents` prove shipping saved data successfully?**

No. It verifies the event was published. Consumer handling and database commits require separate tests.

**11. Are public APIs in a subpackage automatically exposed because their types are `public`?**

Not by default. `@NamedInterface` or appropriate interface detection configuration is generally required.

**12. Why must CI run both architecture tests and module tests?**

Because architecture can be broken while mocked behavioral tests pass, or architecture can hold while logic/events break. The two groups protect different contracts.

## Conclusion

**Testing public APIs instead of implementation packages** is a core principle for keeping application module boundaries resilient. In Spring Modulith, other modules should depend on **published interfaces, DTO/value contracts, or named interfaces**, obey `allowedDependencies`, and avoid dependency cycles. Types inside `internal` remain implementation details even when Java allows declaring them `public`.

To turn that principle into evidence, use `ApplicationModules.verify()` to guard the module graph and API surface, `@ApplicationModuleTest` to verify behavior through public interfaces, producer/consumer tests to verify event contracts, and database/transaction integration tests to verify durable effects. When relevant checks are required in a **CI quality gate**, implementation changes can proceed safely while invalid dependencies and contract regressions are caught early.
