# Keeping Implementation Details Out of the Public API

In a Spring Modulith application, splitting code into packages like `catalog`, `ordering`, and `billing` does not guarantee that modules can evolve independently. If `ordering` calls `catalog.internal.ProductJpaRepository` directly or a `catalog` API returns `ProductEntity`, implementation details still cross the boundary. As a result, changing a database table, ORM, pricing algorithm, or internal state in `catalog` can force consuming modules to change alongside it.

**Keeping implementation details out of the public API** means exposing only **a business contract meaningful to consumers**, while storage entities, repositories, frameworks, adapters, algorithms, and orchestration structures stay behind the boundary. This lesson belongs to the **Module Design** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. After refining the contract, we will use `ApplicationModules.verify()`, `@ApplicationModuleTest`, event, database, and integration tests together with CI quality gates to prevent invalid dependencies and regressions.

## 1. Learning Outcomes

Upon completing this lesson, you can:

1. Identify leaks of implementation details via API parameters, return types, generics, exceptions, events, and behavior.
2. Design request/response DTOs, value objects, and interfaces expressing business capabilities without publishing JPA entities or repositories.
3. Place APIs properly in the root package or a `@NamedInterface`, keeping implementations in internal packages of closed modules.
4. Refactor a widely consumed API using a verified roadmap that minimizes behavioral regressions.
5. Distinguish defects caught by `ApplicationModules.verify()` from contract, transaction, concurrency, event, and data issues requiring additional tests.

## 2. When Has an Implementation Detail Leaked?

An internal type, technology, or decision has **leaked out of a module** when consumers must know about it or comply with it to use public functionality. There are two kinds of leaks:

- **Structural leak:** the API signature or caller code contains classes such as `ProductEntity`, `JpaRepository`, `EntityManager`, `Pageable`, `ResponseEntity`, internal DTOs, or `internal` packages.
- **Behavioral leak:** the API forces callers to perform internal workflows themselves, such as calling `findStock()` followed by `saveStock()` to deduct stock, or inferring business state from persistence columns.

A method can look deceptively simple yet still leak:

```java
// catalog/CatalogApi.java — problematic design
package com.example.shop.catalog;

import com.example.shop.catalog.internal.persistence.ProductEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface CatalogApi {
    ProductEntity load(String sku);
    Page<ProductEntity> search(Pageable pageable);
    JpaRepository<ProductEntity, Long> repository();
}
```

The API sits in the **root package**, the location recognized as the public interface of a `CLOSED` application module. However, its signatures expose JPA structure and Spring Data pagination to callers. Returning a `JpaRepository` also hands overly broad data access to callers: API consumers could bypass `catalog`'s business validations.

Renaming `ProductEntity` to `ProductDto` while keeping ORM annotations attached and letting callers mutate and call `save()` does not solve the underlying issue. You must look at the **data, decision authority, and behavior** crossing the boundary.

### 2.1. Leak-Detection Table

| Sign | Coupling created | What to replace it with |
| --- | --- | --- |
| API returns `ProductEntity` or `List<ProductEntity>` | Callers learn entity mapping and lifecycle | DTOs/records carrying only needed business data |
| API returns `JpaRepository` / `EntityManager` | Callers dictate how data is read/written | Use-case-driven commands and queries |
| API returns `Page<ProductEntity>` | Callers learn entities and infrastructure paging types | Contract-owned paged result, if genuinely needed |
| Command accepts `Specification<ProductEntity>` | Callers must understand the persistence model | Explicitly defined business filter criteria |
| API throws JDBC/JPA exceptions as expected errors | Callers must understand drivers/schemas | Stable business errors; handle unexpected infra failures separately |
| Event contains `ProductEntity` | Listeners depend on persistence and lazy loading | Immutable event carrying business facts that occurred |
| API returns service or factory classes from `internal` | Callers depend on the implementation graph | Public interfaces and independent DTOs |
| Callers must `load → mutate → save` | Callers hold state-mutation rules | Atomic business command, e.g., `reserveStock(...)` |

**Not every library type is wrong.** `UUID`, `BigDecimal`, `Instant`, or `Optional` can be sound contract choices. Even a framework type like `Page` may be acceptable if the team **intentionally** adopts it as a controlled public dependency. The trade-off is coupling cost and responsibility: how stable must the API be, who may modify it, and whether consumers need to know that detail.

### 2.2. Check Indirect Leak Paths Too

When reviewing an API, do not inspect only the outermost return type:

```java
// The signatures below can still leak implementation.
Optional<ProductEntity> find(String sku);
List<Map<String, StockRow>> lookup(List<String> skus);
Result<ProductJpaModel, RepositoryException> query(QuerySpec spec);
void registerListener(Consumer<InternalOrderEvent> listener);
```

Generic type arguments, collection elements, checked exceptions, callbacks, and superclasses or interfaces inherited by public types can also drag internal types into the contract. Just because an entity does not appear directly in the method name does not mean it is hidden.

For data serialized to JSON or events, also evaluate the **serialized schema**, field names, status semantics, and compatibility. Even a JPA-independent DTO can be a poor contract if it exposes unnecessary internal fields.

## 3. Running Example: Catalog and Ordering Modules

Suppose `catalog` manages products and list prices. When placing an order, `ordering` needs to know whether a product is sellable and the price to lock in at order time. `ordering` **does not need to know** whether `catalog` stores data via JPA, JDBC, or an external product system.

Before fixing, `ordering` code worked directly with the entity:

```java
// ordering/internal/PlaceOrderService.java — invalid dependency
package com.example.shop.ordering.internal;

import com.example.shop.catalog.internal.persistence.ProductEntity;
import com.example.shop.catalog.internal.persistence.ProductJpaRepository;

class PlaceOrderService {

    private final ProductJpaRepository products;

    PlaceOrderService(ProductJpaRepository products) {
        this.products = products;
    }

    void place(String sku) {
        ProductEntity product = products.findBySku(sku)
            .orElseThrow();
        if (!product.isActive()) {
            throw new IllegalStateException("Not available for sale");
        }
        // ordering reads data from persistence entity to lock in the order.
    }
}
```

This snippet can compile if Java classes have sufficient visibility. Architecturally, however, `ordering` reaches into an internal package of a closed `catalog` module; during verification, Spring Modulith can flag a violation. On the business side, `ordering` also risks misinterpreting the `active` field, pricing rules, or product lifecycle.

### 3.1. Select Only What Consumers Actually Need

Discuss with the owners of `ordering` and `catalog` before naming DTOs:

| Question | Illustrative decision |
| --- | --- |
| What does `ordering` want to decide? | Can an order line with this SKU and quantity be accepted? |
| What does `catalog` own? | Whether the product is still for sale; what the current list price means |
| What does `ordering` own? | Locked-in unit price on the order line, order status, and total at order time |
| Which data must be returned? | SKU, display name, price, currency, and sellable status |
| What must not be returned? | Internal JPA ID, ORM version, lazy associations, entity lifecycle, repository |
| When is a command needed instead of a query? | If stock must be held, `inventory` needs an atomic reservation API; `ordering` does not deduct stock itself |

For reading product details, we will build a **business-oriented query** `ProductQueries` and a snapshot `ProductSnapshot`. If pricing rules require buyer-specific discounts, a real API might need customer context and a concept like `PriceQuote`; the example below assumes list price suffices to demonstrate removing ORM leaks.

## 4. Designing an Implementation-Independent Public Contract

Target structure:

```text
com/example/shop/
├── ShopApplication.java
├── catalog/                                # application module
│   ├── package-info.java                  # CLOSED (default)
│   ├── queries/
│   │   ├── package-info.java              # @NamedInterface("queries")
│   │   ├── ProductQueries.java            # public contract
│   │   └── ProductSnapshot.java           # public DTO
│   ├── events/
│   │   ├── package-info.java              # @NamedInterface("events")
│   │   └── ProductPriceChanged.java
│   └── internal/
│       ├── ProductQueriesAdapter.java     # contract implementation
│       ├── CatalogDomainService.java
│       └── persistence/
│           ├── ProductEntity.java
│           └── ProductJpaRepository.java
└── ordering/
    ├── package-info.java
    └── internal/
        ├── PlaceOrderService.java
        └── OrderRepository.java
```

Under default module detection, `catalog` and `ordering` are direct application modules under the application root package. `catalog.internal` does not have to be named literally `internal` to be treated as internal, yet that name makes intent clear.

### 4.1. Exposing a Named Interface for Product Queries

Create `catalog/queries/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("queries")
package com.example.shop.catalog.queries;
```

The DTO contains only fields consumers need:

```java
// catalog/queries/ProductSnapshot.java
package com.example.shop.catalog.queries;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record ProductSnapshot(
    String sku,
    String displayName,
    BigDecimal price,
    Currency currency,
    boolean sellable
) {
    public ProductSnapshot {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(displayName, "displayName");
        Objects.requireNonNull(price, "price");
        Objects.requireNonNull(currency, "currency");
    }
}
```

Naming it `ProductSnapshot` emphasizes a value **at read time**, not an entity tracked by a persistence context. It is immutable at the record-field level; the chosen field types (`String`, `BigDecimal`, `Currency`) also offer no direct mutation handle into the ORM.

Query contract:

```java
// catalog/queries/ProductQueries.java
package com.example.shop.catalog.queries;

import java.util.Optional;

public interface ProductQueries {
    Optional<ProductSnapshot> findForSale(String sku);
}
```

Document clearly whether `Optional.empty()` means the SKU does not exist, is hidden, or is not for sale. In this example, `findForSale` is defined to **return a snapshot with `sellable` when the SKU exists, and empty when the SKU does not exist**. If the product exists but is not sellable, callers receive `sellable = false`; they do not infer that from not-found.

Naming and semantics must stay consistent with actual business rules. If you do not want callers deciding "whether it can be sold", reshape the API into a specific business behavior such as `checkOrderability(...)` or `quoteProduct(...)`.

### 4.2. Putting Entity Mapping Inside an Internal Adapter

In `catalog.internal`, a bean implements the contract:

```java
// catalog/internal/ProductQueriesAdapter.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.internal.persistence.ProductJpaRepository;
import com.example.shop.catalog.queries.ProductQueries;
import com.example.shop.catalog.queries.ProductSnapshot;
import java.util.Optional;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ProductQueriesAdapter implements ProductQueries {

    private final ProductJpaRepository products;

    ProductQueriesAdapter(ProductJpaRepository products) {
        this.products = products;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<ProductSnapshot> findForSale(String sku) {
        return products.findBySku(sku)
            .map(entity -> new ProductSnapshot(
                entity.getSku(),
                entity.getDisplayName(),
                entity.getListPrice(),
                entity.getCurrency(),
                entity.isActive()
            ));
    }
}
```

`ProductJpaRepository` and `ProductEntity` belong to **the `catalog` module itself**, so the adapter is permitted to know them. The snippet assumes the entity has matching getters and the repository has `findBySku(...)`; those must be implemented and configured in a real project. If `sellable` involves complex rules, calculating it should belong to an internal `catalog` domain service rather than simply reading `isActive()`.

The adapter translates between the **internal model** and the **public contract**. When migrating from JPA to JDBC, the team can replace `ProductQueriesAdapter` and persistence without changing consumers as long as API semantics stay intact.

### 4.3. Callers Depend Only on the Contract

In `ordering/internal/PlaceOrderService.java`:

```java
package com.example.shop.ordering.internal;

import com.example.shop.catalog.queries.ProductQueries;
import com.example.shop.catalog.queries.ProductSnapshot;
import java.math.BigDecimal;

class PlaceOrderService {

    private final ProductQueries catalog;

    PlaceOrderService(ProductQueries catalog) {
        this.catalog = catalog;
    }

    BigDecimal priceForOrderLine(String sku) {
        ProductSnapshot product = catalog.findForSale(sku)
            .orElseThrow(() -> new IllegalArgumentException("SKU does not exist"));

        if (!product.sellable()) {
            throw new IllegalStateException("Product is no longer for sale");
        }

        // Price will be locked into order data owned by ordering.
        return product.price();
    }
}
```

This snippet focuses on the price-lookup boundary; it does not yet handle currency conversion, discounts, quantities, price-consistency rules, or stock reservation. Notably, `ProductSnapshot` grants `ordering` no authority to modify products; commands mutating products must go through behaviors owned by `catalog`.

**The decisive shift:** `ordering` imports `catalog.queries.ProductQueries` and `ProductSnapshot`, rather than `catalog.internal.persistence.ProductEntity` or `ProductJpaRepository`.

## 5. Enforcing Boundaries with Spring Modulith

A well-designed API must be **explicitly published** and **properly bounded for consumers**.

### 5.1. `@NamedInterface` Is the Published Surface

In a default `CLOSED` module:

- Accessible types in the application module's **root package** form the default API.
- Sub-packages like `catalog.queries` are APIs only when published with an appropriate named interface.
- Sub-packages `catalog.internal` or `catalog.internal.persistence` remain internal, even when Java classes are declared `public`.

`@NamedInterface("queries")` marks **the group of types in package** `catalog.queries`, without automatically exposing all other sub-packages. `OPEN` relaxes encapsulation checks; do not turn `catalog` into `OPEN` simply because a caller needs two product fields.

### 5.2. `allowedDependencies` Constrains Dependency Direction

In `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::queries"
)
package com.example.shop.ordering;
```

`catalog::queries` is **module name + named interface**, distinct from a Java FQCN. This rule expresses that `ordering` may only reference the published `queries` slice of `catalog` under this example setup.

```mermaid
flowchart LR
    subgraph O["ordering"]
        P["PlaceOrderService"]
    end
    subgraph C["catalog — CLOSED"]
        Q["queries / ProductQueries<br/>@NamedInterface"]
        A["internal / ProductQueriesAdapter"]
        R["internal.persistence / ProductJpaRepository"]
    end
    P -->|"valid reference"| Q
    A -->|"implements"| Q
    A --> R
    P -.->|"must not depend directly"| R
```

Arrows here depict **source-code references**. Even though `ProductQueriesAdapter` implements `ProductQueries` from another sub-package, both packages belong to **the same `catalog` module**, so they do not create a cross-application-module dependency.

### 5.3. `public` in Java Does Not Mean Module Public API

Suppose `ProductJpaRepository` is a `public` Java interface so classes in sibling sub-packages can use it. That **does not** publish the repository to `ordering` when `catalog` is a closed application module.

Java can compile cross-module references because everything sits on the same classpath. Spring Modulith protects boundaries through its module model and architectural verification such as `ApplicationModules.verify()`. It does not create barriers like JPMS `module-info.java` or process isolation like microservices.

## 6. Refactoring a Leaky API: From Consumer Needs to New Contracts

Do not merely drag classes from the root package down into `internal` and fix imports in bulk. When multiple consumers already depend on the old structure, doing so can cause build failures or alter business semantics. The following roadmap separates API decisions from implementation details.

### Step 1 — Inventory the Entire Surface Currently in Use

For each public method, list:

- Who calls it? Which module, which use case?
- Which outcome does the caller actually need?
- Which signatures or exceptions expose internal or framework types?
- Should the caller **read data**, **issue a mutation command**, or **listen to events**?
- Which parts must remain compatible during the transition?

Example inventory record:

| Consumer | Current dependency | Real need | Proposed API |
| --- | --- | --- | --- |
| `ordering` | `ProductJpaRepository.findBySku(...)` | Price, currency, sellable status | `ProductQueries.findForSale(sku)` |
| `promotion` | `ProductEntity.setPrice(...)` | Request a valid price change | `ProductPricing.changePrice(...)` |
| `reporting` | `ProductEntity` inside event | Know a product's price changed | `ProductPriceChanged` with stable payload |
| `admin` | `Page<ProductEntity>` | Filter and paginate products | `ProductSearch.search(Filter, PageRequest)` with intentional DTOs/contracts |

### Step 2 — Separate Contracts from Persistence

Create appropriate interfaces and DTOs in the root package or named interfaces. Inspect **entire signatures**, including parameters, generics, DTO fields, exceptions, event payloads, and type inheritance. A `ProductSnapshot` containing a `ProductEntity entity` field still leaks internals even if the outer name changed.

### Step 3 — Translate Data Inside the Owning Module

Mapping entity → DTO takes place inside an **internal** adapter or service of `catalog`. When multiple data sources exist, `catalog` decides how to coordinate them and compute business values. Consumers must not join data from multiple repositories themselves to derive decisions owned by `catalog`.

### Step 4 — Migrate Consumers Use Case by Use Case

In a live application, you can temporarily keep legacy APIs for compatibility while migrating callers one by one to the new API. Mark old parts deprecated **with a removal plan**, rather than treating them as long-term contracts. If legacy internal imports fail `verify()`, manage the transition deliberately; do not widen all `allowedDependencies` or enable `OPEN` permanently just to make the pipeline green.

If enforcing violations must be deferred in a brownfield system, document the scope of architectural debt and exit criteria explicitly. You can apply exception management or module-by-module migration under an agreed plan; what matters is not letting verification policy silently accept new invalid dependencies.

### Step 5 — Narrow the API and Lock Rules

Once no consumers use the old path, remove methods exposing repositories/entities, move all implementation components into internal packages, and keep only named interfaces actually in use. Run `ApplicationModules.verify()` to confirm module surface and dependency directions are sound. Continue behavioral and data testing to prove refactoring did not alter business outcomes.

## 7. Designing Contracts for Errors, Pagination, and Status

Even after replacing entities with DTOs, **implementation details can still slip out in another form**.

### 7.1. Do Not Pass Raw Infrastructure Exceptions as Business Errors

For instance, never force consumers to catch `SQLIntegrityConstraintViolationException` to detect a duplicate SKU or `DataAccessException` to learn a product does not exist. A contract might choose:

```java
public sealed interface ProductLookupResult
    permits ProductLookupResult.Found, ProductLookupResult.Missing {

    record Found(ProductSnapshot product) implements ProductLookupResult {}

    record Missing(String sku) implements ProductLookupResult {}
}
```

This example can live in `ProductLookupResult.java` under `catalog.queries`: both nested records inside the interface are public contract types. You can use `Optional<ProductSnapshot>` when only presence/absence matters; there is no need to build a result hierarchy for every query.

An unexpected database failure **is different from** a missing product: do not swallow every exception and return `ProductMissing`, as that hides infrastructure failures needing observability and handling. Clearly separate expected business errors, input errors, and technical/retryable failures.

### 7.2. Designing Pagination at the API Meaning Level

A list-reading API does not have to return `Page<ProductEntity>`. It can expose dedicated types:

```java
// catalog/queries/ProductSearchRequest.java
package com.example.shop.catalog.queries;

public record ProductSearchRequest(
    String searchText,
    int pageNumber,
    int pageSize
) {}
```

```java
// catalog/queries/ProductPage.java
package com.example.shop.catalog.queries;

import java.util.List;

public record ProductPage(
    List<ProductSnapshot> items,
    int pageNumber,
    boolean hasNext
) {
    public ProductPage {
        items = List.copyOf(items);
    }
}
```

If callers need total counts or cursors, add them per genuine need and document ordering, page-size, and data-consistency semantics. Decoupling from `Pageable`/`Page` keeps the API free of Spring Data coupling, though not every system must hand-roll pagination abstractions. It is a design trade-off with a cost; weigh context before switching.

### 7.3. Expose Only Meaningful Business States

Do not force consumers to interpret `databaseStatus = 7` or `deletedFlag = 0` to decide whether an item is sellable. Expose `sellable` or a business status like `ProductSaleStatus` when consumers genuinely need to distinguish multiple reasons. **Internal state representations** may evolve; **published rules** must preserve agreed contract semantics.

## 8. Events Are Public APIs Too

When a module publishes events for other modules, event types and payloads are **contracts** as well, even without synchronous calls. An event like:

```java
// Invalid: event contains catalog's JPA entity.
public record ProductUpdated(ProductEntity product) {}
```

forces listeners to know the entity and risks persistence-context issues, lazy loading, serialization problems, and leaking unneeded internal data.

Replace it with an event carrying clear business meaning:

```java
// catalog/events/ProductPriceChanged.java
package com.example.shop.catalog.events;

import java.math.BigDecimal;
import java.util.Currency;

public record ProductPriceChanged(
    String sku,
    BigDecimal previousPrice,
    BigDecimal currentPrice,
    Currency currency
) {}
```

And expose the package properly:

```java
// catalog/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.catalog.events;
```

The `reporting` module can subscribe to `ProductPriceChanged` and declare `allowedDependencies = "catalog::events"` if it only needs events. **Event flow direction** from `catalog` to `reporting` differs from **source-code type dependency direction** from `reporting` to `catalog`'s event API.

Do not mechanically copy query API `ProductSnapshot` into events: the two contracts serve different lifecycles, timing, and consumers. An event reflects **what occurred**; a query DTO reflects **a data snapshot at inquiry time**. When evolving event schemas, verify listener compatibility and event storage/replay mechanics.

**Note on reliability:** Using `@NamedInterface` does not guarantee exactly-once delivery. Asynchronous listeners must account for post-commit transactions, handler failures, replay, and idempotency. Event and integration tests must prove those guarantees according to how your application deploys Spring Modulith.

## 9. Verifying Structure with `ApplicationModules`

Create a JUnit 5 test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesRespectPublishedContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With `CLOSED` modules, `verify()` checks Spring Modulith's architectural rules, typically including:

- Cyclic dependencies between application modules.
- References into unpublished internals of other modules.
- Dependencies exceeding `allowedDependencies` where declared.

### 9.1. Failure Example and Fix

Suppose `ordering` directly references an internal type again:

```java
package com.example.shop.ordering.internal;

import com.example.shop.catalog.internal.persistence.ProductJpaRepository;

class WrongDependency {
    private final ProductJpaRepository catalogRepository;

    WrongDependency(ProductJpaRepository catalogRepository) {
        this.catalogRepository = catalogRepository;
    }
}
```

This is a **real** dependency in the field and constructor signatures, so the architecture checker can analyze it. If `ProductJpaRepository` has sufficient Java visibility, this code can still compile, yet it must be treated as a boundary violation when `catalog` is closed and the caller is restricted to `catalog::queries`.

Fix the field to `ProductQueries`, keep mapping and persistence inside `catalog`, and maintain `ProductSnapshot` as the public contract.

### 9.2. `verify()` Does Not Automatically Prove an API Is Leak-Free

This is a crucial limitation: an API placed in the right public package **can still be poorly designed**. For instance, if `catalog` exposes a `JpaRepository` in its root package and callers use it through that permitted API, structural dependencies may satisfy Modulith rules while still leaking persistence.

`ApplicationModules.verify()` is **not** a tool guaranteeing that every method signature is pure domain or every DTO field is meaningful. You still need **API surface reviews** and, where warranted, custom architecture rules using ArchUnit/source checks or reflection tests to forbid `EntityManager`, `JpaRepository`, or `internal` types in public APIs. Only add rules that serve a concrete, maintainable policy.

## 10. Behavioral Testing After Refactoring

Migrating consumers from entities to DTOs easily introduces **semantic** bugs even when the new architecture is clean. For instance, list prices may return `BigDecimal` in the wrong currency, discontinued items may still pass ordering checks, or data read outside a transaction may drift from the value at order confirmation.

### 10.1. `@ApplicationModuleTest` in the Owning Module

Test the query contract directly inside `catalog`:

```java
// src/test/java/com/example/shop/catalog/CatalogModuleTests.java
package com.example.shop.catalog;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.catalog.queries.ProductQueries;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class CatalogModuleTests {

    @Autowired ProductQueries queries;

    @Test
    void unknownSkuProducesNoSnapshot() {
        assertThat(queries.findForSale("SKU-NOT-PRESENT")).isEmpty();
    }
}
```

This test assumes the fixture/database does not contain that SKU and Spring infrastructure for `catalog` is configured. A complete test suite must also load valid products, verify all DTO fields, and check `sellable = false`. `@ApplicationModuleTest` scopes the context by module; when the tested module needs external collaborators, pick the bootstrap mode (`STANDALONE`, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`) and test doubles suited to the goal.

### 10.2. Testing Consumers No Longer Understand Entities

In `ordering`, test the order-placement use case via `ProductQueries`. For example, when the API returns `ProductSnapshot("A-1", "Shirt", 100000 VND, true)`, the system locks in the matching price and currency; when `sellable = false`, no order is created. Isolated tests can mock `ProductQueries`, while integration tests exercise real catalog data. These **differ** from tests that merely assert the constructor receives the right interface.

### 10.3. Database, Transaction, and Concurrency Tests

If `inventory` exposes a reservation API, the invariant "never reserve over available stock" must be tested inside the owning module with an appropriate database/infrastructure setup. For example, with stock `1` and two concurrent `reserve(1)` requests: at most one request succeeds, stock stays non-negative, and reservation persistence stays consistent. Never replace this operation with `getStock → setStock` in the API thinking DTOs solved all leaks.

For refactored catalog queries, integration tests must verify entity-to-snapshot mapping, currency handling, sellable status, and behavior when updates occur concurrently with reads. A `readOnly = true` transaction does not automatically guarantee price snapshots remain consistent across a broader business operation; explicit rules are needed for locking in prices and consistency levels.

### 10.4. Event Tests

When `catalog` publishes `ProductPriceChanged`, verify the payload contains only published data; the `reporting` listener handles changes accurately; replayed events do not create unintended duplicate results; and rollbacks or handler errors follow the chosen mechanism.

### 10.5. Quality Gate Matrix

| Test | What it protects | Regression to block |
| --- | --- | --- |
| `ApplicationModules.verify()` | Valid dependencies, no internal access or cycles | `ordering` injects `ProductJpaRepository` again |
| API surface review / checks | Signatures do not unintentionally expose persistence/framework types | `ProductQueries` returns `ProductEntity` |
| `@ApplicationModuleTest` | DTO carries accurate data and semantics | Wrong `sellable` flag or missing currency |
| Consumer / module contract test | Consumers interpret new API results properly | Orders lock in wrong unit price |
| Database / transaction / concurrency test | Data invariants, isolation, rollback | Stock reservation suffers a race condition |
| Event / integration test | Payloads, listeners, retries, and idempotency | Reports get updated twice on duplicate event |
| CI quality gate | Mandatory tests run before merge | New code reintroduces internal dependencies |

A Maven pipeline can run `./mvnw test` if tests belong to the project's unit/integration suites; Gradle uses its equivalent test task. Ensure `ModularityTests` is never excluded from test discovery and that a `verify()` failure actually fails the pipeline. Splitting fast and slow tests depends on CI capacity, yet protected rules must have a clear enforcement point.

## 11. Wrong Choices When Trying to Hide Implementation Details

| Approach | Why it fails to solve the problem | Better direction |
| --- | --- | --- |
| Renaming `ProductEntity` to `ProductDto` while still letting callers call `save()` | Callers still own write workflow and invariants | Provide transactional business commands |
| Moving the repository into a package named `api` | New package name does not change responsibility | Expose queries/commands tailored to needs |
| Creating a facade that calls `repository.findAll()` and returns entities | Facade is a thin wrapper still leaking ORM | Internal mapper returning dedicated DTOs |
| Exposing all of `internal` via `@NamedInterface` | Keeps coupling intact, merely legalizes the dependency | Create small API groups and translate data |
| Switching a module to `OPEN` when `verify()` fails | Widens access to implementation details | Fix contracts or use `OPEN` temporarily with a migration plan |
| Dumping every shared type into a `common` module | Loses business ownership and contract lifecycle | Keep types in the owning module and expose selectively |
| Returning SQL/JPA errors for callers to interpret | Couples callers to schema/driver | Standardize business errors, handle technical errors separately |
| Putting JPA entities inside events | Leaks lazy loading, persistence, unnecessary data | Immutable events with business payloads |
| Running only `verify()` and skipping other tests | Does not prevent wrong DTOs, race conditions, or event bugs | Add module, DB, event, and integration tests |

## 12. Practice Exercise: Removing Leaks from the Inventory Module

A team has an `inventory` module containing `StockEntity`, `StockJpaRepository`, and `StockService`. They exposed:

```java
package com.example.shop.inventory;

import com.example.shop.inventory.internal.StockEntity;
import java.util.Optional;

public interface InventoryApi {
    Optional<StockEntity> findStock(String sku);
    void saveStock(StockEntity entity);
}
```

`ordering` calls `findStock()`, subtracts `available` itself, and calls `saveStock()`. Under two concurrent order requests, stock gets corrupted. Complete the following tasks:

1. Identify the **structural** leak and **behavioral** leak in `InventoryApi`.
2. Design a new API for the "reserve stock" operation with command, result, and business exception; do not return entities.
3. Identify which module is responsible for checking and updating stock concurrently.
4. Place interfaces/DTOs in the root package or a named interface and move implementations to internal packages.
5. Declare `allowedDependencies` for `ordering` and write an architecture test checking boundaries.
6. List the database, transaction, event, and integration tests needed to prove the refactoring causes no regressions.

### Suggested Answer

The structural leak is `StockEntity` appearing in `Optional<StockEntity>` and the `saveStock(...)` parameter. The behavioral leak is `ordering` executing the *read, compute, write* sequence owned by `inventory`, leaving the invariant "never reserve over available stock" unprotected in one central place.

Create contracts such as:

```java
// inventory/api/InventoryReservations.java
package com.example.shop.inventory.api;

import java.util.UUID;

public interface InventoryReservations {
    UUID reserve(ReserveStock command);
}
```

```java
// inventory/api/ReserveStock.java
package com.example.shop.inventory.api;

public record ReserveStock(String sku, int quantity) {}
```

In a real project, add input validation, `reservationId` semantics, out-of-stock errors, reservation expiration, and duplicate-request handling; these define contract quality. The `inventory` module implements `reserve(...)` in `internal`, using concurrency-safe data updates inside the same transaction when recording the reservation.

Declarations:

```java
// inventory/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
```

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.example.shop.ordering;
```

`ordering` imports only `InventoryReservations` and `ReserveStock`. Run `ApplicationModules.of(ShopApplication.class).verify()` to catch any return to importing `inventory.internal`, then test two competing reservation commands on the same SKU, rollback when saving the reservation fails, and rejected reservation cases. If a reservation-succeeded event is emitted, test its payload, post-commit publication, and duplicate handling per system policy.

**Follow-up question:** If `ordering` only needs to **display** available stock before placing an order, you can create a `StockAvailabilityQuery` API with a read DTO. However, the read value can become stale immediately after being returned; it **does not replace** calling `reserve(...)` when confirming the order.

## 13. Checklist Before Considering an API Implementation-Independent

- [ ] Every API method expresses a concrete business need of consumers.
- [ ] Signatures, generics, DTOs, exceptions, and event payloads do not unintentionally leak internal types.
- [ ] `EntityManager`, repositories, and persistence entities are never exposed for cross-module manipulation.
- [ ] Data mapping and invariant protection happen inside the owning module.
- [ ] Public DTOs have documented semantics, units, statuses, and errors.
- [ ] APIs live in the root package or a named interface; implementation classes live in internal packages.
- [ ] `allowedDependencies` permits only required dependency directions and interfaces.
- [ ] Consumers still depending on legacy APIs are removed or have a clear migration plan.
- [ ] `ApplicationModules.verify()` runs in CI and detects imports into internals.
- [ ] Module and consumer tests confirm data and outcomes retain the same business meaning after refactoring.
- [ ] Database, transaction, concurrency, and event tests protect critical invariants and side effects.
- [ ] API reviews check both **structural leaks** and **behavioral leaks**, not just class or package names.

**Key takeaway:** A good public API in Spring Modulith exposes **what the module commits to do and the data exchanged**, while hiding **how the module fulfills that promise**. Separating contracts from implementation details limits blast radius when internal technologies or models change; architectural verification and behavioral testing preserve that separation over time.
