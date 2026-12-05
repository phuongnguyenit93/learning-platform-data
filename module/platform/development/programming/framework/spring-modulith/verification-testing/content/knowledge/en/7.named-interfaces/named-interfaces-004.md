# Limiting the types allowed to be exported through an API

An application module in Spring Modulith should expose **only the types genuinely needed by other modules**. This design reduces coupling to implementation details, keeps contracts stable when changing databases or business algorithms, and creates boundaries verifiable by `ApplicationModules.verify()`.

This lesson belongs to the **Named interfaces** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**: building skills in verifying architectural boundaries with `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event testing, database/integration tests, and CI quality gates. The focus here is **restricting the set of exposed types** (*exported/public API types*) and protecting that set across changes.

In this context, "exported through an API" means **placing a Java type into the architectural interface that other modules may validly depend on**. It does not mean automatically generating REST endpoints, Java module descriptor `exports`, Spring beans, or runtime access control mechanisms.

## 1. Why limit exposed types?

Suppose a system has two application modules:

- `catalog`: manages products, pricing, and promotion rules.
- `checkout`: needs to know current prices and sellability to calculate orders.

If `checkout` directly references `catalog.internal.ProductEntity`, `ProductRepository`, or `DiscountCalculator`, changing database tables or algorithms in `catalog` will force changes in `checkout`.

A better goal is for `catalog` to expose only two types:

1. `CatalogOffers`: the contract for looking up price quotes by SKU.
2. `OfferQuote`: the read model containing minimal fields for `checkout`.

Persistence and implementation types stay inside `catalog.internal`, letting `catalog` convert internal data into `OfferQuote` itself.

| Type | Include in exposed API? | Reason |
| --- | --- | --- |
| `CatalogOffers` | **Yes** | Other modules need to call a meaningful business capability |
| `OfferQuote` | **Yes** | Appears in the public contract signature; valid consumer data |
| `ProductEntity` (JPA entity) | **No** | Tied to persistence, lazy-loading associations, and storage schema |
| `ProductRepository` | **No** | Opens data manipulation operations and couples callers to Spring Data |
| `DiscountCalculator` | **No** if only used internally | An algorithm that can change without changing the contract |
| `ProductController` | **No** in an internal module API, absent special need | An HTTP adapter; does not need to be a cross-module call contract |

These decisions stem from **consuming module needs**, not merely from whether a type has the `public` modifier.

## 2. Three distinct layers of control

Spring Modulith adds an architectural rule layer on top of Java's accessibility rules:

| Layer | Configuration/mechanism | Question answered |
| --- | --- | --- |
| **Java** | `public`, `protected`, package-private, `private` | Is Java code permitted to reference the type name under language rules? |
| **Providing module API** | Root package, `@NamedInterface`, closed/open module scope | Has the owning module exposed this type as part of its API? |
| **Consuming module rules** | `@ApplicationModule(allowedDependencies = ...)` | Is the calling module allowed to depend on that exposed API? |

In a **closed application module** (the standard choice), `public` types in the **root package** belong to the default API (*unnamed interface*). Unexposed **subpackages** are internal by architectural rule, even if they contain `public` classes. A subpackage intended to become an API can be marked with `@NamedInterface`.

Therefore, making a type `public` only addresses the **Java** layer. Exposing a named interface only addresses the **providing module** layer. For a specific dependency to be accepted, the consuming module must also satisfy any `allowedDependencies` constraints if declared.

## 3. Structuring packages to expose only the necessary types

A clear layout:

```text
com.acme.shop
├── ShopApplication.java
├── catalog/                         ← application module: catalog
│   ├── api/
│   │   └── offers/
│   │       ├── package-info.java   ← @NamedInterface("offers")
│   │       ├── CatalogOffers.java  ← exposed type #1
│   │       └── OfferQuote.java     ← exposed type #2
│   └── internal/
│       ├── ProductEntity.java
│       ├── ProductRepository.java
│       ├── DiscountCalculator.java
│       └── JpaCatalogOffers.java
└── checkout/                        ← application module: checkout
    ├── package-info.java
    └── CheckoutPricingService.java
```

Place only `CatalogOffers` and `OfferQuote` in the `catalog.api.offers` package. File `src/main/java/com/acme/shop/catalog/api/offers/package-info.java`:

```java
/**
 * Quote and availability lookup API for other modules.
 *
 * <p>Exposes only CatalogOffers and OfferQuote. Entities, repositories,
 * discount policies, and storage mechanisms belong to catalog.internal.
 */
@org.springframework.modulith.NamedInterface("offers")
package com.acme.shop.catalog.api.offers;
```

The name `offers` is the **named interface** name. Consumers can declare permission for it using the string **`catalog::offers`**. This is the module name plus interface name, not a Java package path.

> **Scope note:** When annotating a package with `@NamedInterface`, eligible types in that package are treated as exposed API. Thus, if someone later adds a public `CatalogDebugHelper` class to `catalog.api.offers`, they risk **expanding the API surface**, even without editing `package-info.java`. Do not treat an annotated package as a catch-all folder for related classes.

### Writing contracts with stable data types

```java
// src/main/java/com/acme/shop/catalog/api/offers/OfferQuote.java
package com.acme.shop.catalog.api.offers;

import java.math.BigDecimal;
import java.util.Currency;

/** Minimal quote data exposed to consuming modules. */
public record OfferQuote(
        String sku,
        BigDecimal amount,
        Currency currency,
        boolean available
) {}
```

```java
// src/main/java/com/acme/shop/catalog/api/offers/CatalogOffers.java
package com.acme.shop.catalog.api.offers;

import java.util.Optional;

/** Quote lookup without revealing how catalog calculates prices or stores data. */
public interface CatalogOffers {

    /** Returns Optional.empty() when the SKU is not found. */
    Optional<OfferQuote> findBySku(String sku);
}
```

The input is `String`, and the output consists of `Optional`, `OfferQuote`, and JDK types (`BigDecimal`, `Currency`). No parameter forces `checkout` to import `ProductEntity` or `ProductRepository`. In a real system, add rules for SKU validation, price consistency, and quote validity windows, and write corresponding behavioral tests.

An implementation of `CatalogOffers` can reside **entirely inside the providing module**:

```java
// src/main/java/com/acme/shop/catalog/internal/DefaultCatalogOffers.java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.api.offers.CatalogOffers;
import com.acme.shop.catalog.api.offers.OfferQuote;
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
class DefaultCatalogOffers implements CatalogOffers {

    @Override
    public Optional<OfferQuote> findBySku(String sku) {
        // Fixed price for illustration; in practice, the catalog module uses
        // its own repository and pricing policies.
        return Optional.of(new OfferQuote(
                sku,
                new BigDecimal("149000"),
                Currency.getInstance("VND"),
                true
        ));
    }
}
```

Here the implementation class is also **package-private**, so Java reduces the likelihood of direct references from outside the package. Spring can still manage the bean via `@Service`; other modules inject it through `CatalogOffers`. In practice, some internal types may need to be `public` because frameworks or Java APIs require it; placing them in `catalog.internal` and running architectural verification still protects the module boundary.

## 4. Preventing internal type leaks through API signatures

This mistake is more common than intentionally importing a repository: an interface looks public yet returns a type from internal packages.

**Flawed design** example:

```java
// catalog/api/offers/CatalogOffers.java — DO NOT USE
package com.acme.shop.catalog.api.offers;

import com.acme.shop.catalog.internal.ProductEntity;
import java.util.Optional;

public interface CatalogOffers {
    Optional<ProductEntity> findBySku(String sku);
}
```

Even though `CatalogOffers` lives in an exposed package, consumers must depend on `ProductEntity` to read the result. This locks the API into JPA mappings, entity associations, and persistence details.

The fix is to **map internal results to an exposed DTO**:

```java
public interface CatalogOffers {
    Optional<OfferQuote> findBySku(String sku);
}
```

Similarly, check every part of a public signature:

| Place where types can leak | Example to watch out for | Appropriate design direction |
| --- | --- | --- |
| Parameters | `reserve(ProductEntity entity)` | Public parameters like `sku`, `quantity`, or a command DTO |
| Return type | `ProductEntity find(...)` | `OfferQuote`, `Optional<OfferQuote>` |
| Generic type arguments | `List<ProductEntity>`, `Page<ProductEntity>` | `List<OfferQuote>`, contract page representation if truly needed |
| Checked exceptions | `throws InternalPricingException` | Exposed error contract or a stable domain exception type |
| Inheritance/public methods | API `extends InternalRepository` | Inherit only contracts that genuinely belong to the API |
| Event payloads | `OrderPaid(ProductEntity entity)` | Value-based events carrying only necessary fields |

A type's "public" status does not automatically grant valid usage for **every type appearing in its signature**. Custom types used as parameters, return values, payloads, or generic type arguments must also belong to an appropriate API, or be shared Java/library types chosen deliberately.

`record` types are often convenient for representing DTOs because they convey clear data semantics. However, a `record` is only **shallowly immutable**: if a field is a collection or mutable object, you must still protect state, such as copying lists with `List.copyOf(...)` when designing the contract.

## 5. Do not place implementations in API packages just for Spring scanning

A common myth is that every `@Service` must live in a public package for Spring to inject that bean into another module. Spring scans beans according to component scanning configuration; **the ability to create/inject a bean** and **the set of types exposed to other modules** are two separate concerns.

Design should flow in this direction:

```mermaid
flowchart LR
    subgraph C["catalog — providing module"]
        API["offers: CatalogOffers + OfferQuote"]
        IMPL["internal: DefaultCatalogOffers"]
        DB["internal: ProductRepository / ProductEntity"]
        IMPL -->|"implements"| API
        IMPL --> DB
    end
    subgraph H["checkout — consuming module"]
        SVC["CheckoutPricingService"]
    end
    SVC -->|"catalog::offers"| API
    SVC -. "dependency not allowed" .-> IMPL
    SVC -. "dependency not allowed" .-> DB
```

`DefaultCatalogOffers` and the repository remain on `catalog`'s side. Only `CatalogOffers` and `OfferQuote` form the exchange contract. When changing the implementation from JPA to JDBC or another adapter, `checkout` does not need to change any imports.

If a class plays multiple roles, separate the contract interface from its implementation rather than moving the implementation into the root package or a named interface package.

## 6. Restricting dependency permissions of the consuming module

Exposing types in `catalog::offers` only handles the **provider side**. On `checkout`'s side, you can restrict the exact API it may use in `src/main/java/com/acme/shop/checkout/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::offers"
)
package com.acme.shop.checkout;
```

A consuming service:

```java
// src/main/java/com/acme/shop/checkout/CheckoutPricingService.java
package com.acme.shop.checkout;

import com.acme.shop.catalog.api.offers.CatalogOffers;
import com.acme.shop.catalog.api.offers.OfferQuote;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CheckoutPricingService {

    private final CatalogOffers offers;

    public CheckoutPricingService(CatalogOffers offers) {
        this.offers = offers;
    }

    public Optional<OfferQuote> priceFor(String sku) {
        return offers.findBySku(sku);
    }
}
```

Now two verification questions apply whenever `checkout` wants to import a type from `catalog`: **does that type belong to `catalog`'s API?** and **is `checkout` permitted to depend on that part of the API?**

| Reference from `checkout` | Result with `allowedDependencies = "catalog::offers"` | Reason |
| --- | --- | --- |
| `catalog.api.offers.CatalogOffers` | **Valid** | Belongs to the exposed named interface and is allowed |
| `catalog.api.offers.OfferQuote` | **Valid** | Belongs to the same named interface |
| `catalog.internal.ProductEntity` | **Violation** | Internal type of a closed module |
| `catalog.internal.ProductRepository` | **Violation** | Repository is not part of the exposed API |
| A public type in `catalog`'s root package | **Violation in this setup** | Belongs to the default API, but `checkout` may only use `catalog::offers` |
| A type in `catalog::events` (if present) | **Violation in this setup** | Different named interface not listed |

Without declaring `allowedDependencies`, a consuming module can generally use **exposed APIs** of other modules (unless other rules are violated), yet it still cannot reach into internal types of closed modules. `allowedDependencies` is a way to **narrow the consuming module's allowed dependencies**; it does not promote an internal type into the providing module's API.

### Avoid widening permissions with unnecessary wildcards

Options like `catalog::*` or `catalog::**` allow referencing broader parts of the API than a single specific named interface. If the sole need is price quotes, declaring `catalog::offers` is clearer and ensures adding new dependencies requires an explicit design decision. Do not switch to wildcards just to silence an architecture verification failure.

Also keep the module's **root package** clean: public types in the root package belong to the default API, so putting implementations inside the root package unintentionally expands the API surface even without `@NamedInterface`.

## 7. Verifying with `ApplicationModules.verify()`

After designing the API, write a JUnit architecture test:

```java
// src/test/java/com/acme/shop/ModulithArchitectureTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void modulesOnlyDependOnPublishedContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class in `com.acme.shop`, enclosing the module packages. The example assumes the project includes the appropriate Spring Modulith and JUnit dependencies.

`verify()` checks core architectural constraints, including valid dependencies through module APIs, `allowedDependencies`, and the absence of module dependency cycles. It operates at the **structural level**, without executing database queries or booting the full application to verify class/package contracts.

To see the mechanism clearly, run a controlled experiment:

1. **Baseline:** use only `CatalogOffers` and `OfferQuote` from `checkout`. The architecture test should pass if the rest of the system obeys the rules.
2. **Test an internal violation:** make a `catalog.internal.ProductRepository` type `public` so Java allows the import, then import it directly from `checkout`. The architecture test must detect the invalid dependency.
3. **Test revoking exposure:** temporarily remove `@NamedInterface("offers")` from `catalog.api.offers`. Types in the unexposed subpackage cease to be part of the closed module's API.
4. **Test revoking consumption permission:** restore the annotation, but change `checkout`'s `allowedDependencies` to only `catalog::events` (assuming such a named interface exists). Importing `CatalogOffers` now violates the allowlist.
5. **Test leaking an internal DTO:** intentionally change `CatalogOffers`'s signature to return `ProductEntity`. Re-examine the API surface and observe how consumers get pulled into internal dependencies; add signature/contract checks where needed.
6. **Restore code:** return to the valid structure and re-run the test until it passes.

The items above describe **practice expectations**, not execution output in this repository. When testing violations, distinguish Java visibility compile errors from Spring Modulith module boundary errors. If `ProductRepository` is package-private, Java blocks it first; to test architectural verification, use a simulated public internal type.

### Verification does not replace API design review

`verify()` can catch invalid cross-module references, yet cannot decide by itself whether `OfferQuote` has **too many fields**, whether a public Java type **truly needs exporting**, or whether a DTO satisfies **data security** policies. Those decisions require code review, contract documentation, and behavioral tests. When using complex or generic API signatures, add appropriate tests if you want full control over input/output contracts.

## 8. Combining behavioral testing and CI quality gates

Within the architectural verification track, limiting the set of exposed types is one part of a complete quality suite:

| Test type | Question | Example tied to `catalog::offers` |
| --- | --- | --- |
| `ApplicationModules.verify()` | Does any module improperly depend on internal types or exceed `allowedDependencies`? | `checkout` cannot import `ProductEntity` |
| `@ApplicationModuleTest` | Does the module within test scope provide expected beans and behavior? | `CatalogOffers` has an implementing bean and returns valid data |
| Database/repository tests | Is data mapping accurate? | Entities map to `OfferQuote` without leaking persistence |
| Event tests | Do exposed events have appropriate payloads and get handled properly? | Public event types carry only data consumers need |
| Integration tests | Do modules collaborate properly via exposed contracts? | Checkout calculates pricing from catalog via the interface |
| CI quality gate | Did a change break boundaries or behavior? | Block merge when architecture or behavioral tests fail |

If the JUnit test above is part of the main test suite, a command like `./gradlew test` (or `gradlew.bat test` on Windows) runs it alongside other tests. With Maven, `mvn test` can be used. The CI pipeline must treat a failing test as a **failed quality gate**, rather than merely printing a warning.

For events, apply the same type-limiting principle: public payloads should contain necessary values/identifiers; never send JPA entities or internal adapters across boundaries. `ApplicationModules.verify()` verifies **dependency relationships**; event tests verify publishing/receiving, transactions, and event reprocessing.

## 9. Common mistakes

**"Just make the interface public and all related types are fine."** False. Consumers must also handle parameter, return, generic, and exception types declared in the API. If the signature depends on `ProductEntity`, the API leaks internals.

**"Mark the API package once and add as many public classes as you want."** Bad contract governance. Adding new public classes inside an already-exposed package can accidentally widen the dependency surface; verify whether each addition truly belongs in the API role.

**"Move `ProductRepository` up to the root package so the architecture test passes."** Does not fix the root cause. The root package is the default API; moving a repository there can accidentally turn persistence details into a public contract.

**"Only `allowedDependencies` on the consuming module is needed."** Insufficient. `allowedDependencies` does not turn a type inside an internal package into one exposed by the providing module.

**"Spring beans must live in a package with `@NamedInterface`."** Incorrect. Beans can live in `internal`; consuming modules use them through the exposed interface injected by Spring.

**"Switch to an open module so you don't have to control types."** Open modules relax access boundaries for incremental legacy migrations. They are unsuitable as a way to evade strict contract design for new modules.

**"A passing `verify()` means the API is safe and business-correct."** Incorrect. You still need to review exposed data types, test behavior, check data access controls, and run integration tests.

## 10. Checklist when reviewing a type proposed for exposure

Before placing a Java type into a named interface or a module's root package, answer:

1. **Who uses it?** Is there a real consuming module and a clear business need?
2. **Which responsibility does it belong to?** Do the API name and package accurately represent a specific group of capabilities?
3. **Does it expose implementation details?** Does its signature reference JPA entities, repositories, adapters, configuration classes, or internal data types?
4. **Is the data minimal?** Does the DTO/event contain extra fields or sensitive data that should not be distributed?
5. **Is it stable?** If the database schema or internal algorithm changes, will consumers have to change their code?
6. **Is consumption permission narrow?** Can you allow only `catalog::offers` rather than all of `catalog`?
7. **Is there regression verification?** Do architecture, module, database, event, and relevant integration tests protect the contract?

If the answer to question 1 is "no", generally keep the type in `internal` until a genuine need arises. If the answer to question 3 is "yes", design an API DTO or interface instead of exporting the implementation.

## 11. Practice exercise: shrinking `catalog`'s API

Suppose the `catalog` package initially contains five `public` types: `ProductEntity`, `ProductRepository`, `DiscountCalculator`, `CatalogOffers`, and `OfferQuote`. Because all five sit in the root package, all of them risk being treated as the module's default API.

Perform an architectural refactoring:

1. **Classify responsibilities:** identify the two types other modules must use (`CatalogOffers`, `OfferQuote`); the remaining three are internal details.
2. **Reorganize packages:** move the two contract types into `catalog.api.offers` and the rest into `catalog.internal`. Ensure contract signatures never mention internal types.
3. **Expose the right package:** create `package-info.java` with `@NamedInterface("offers")`; add JavaDoc explaining purpose and boundaries.
4. **Restrict the consumer:** in `checkout`, set `allowedDependencies = "catalog::offers"`; remove `catalog.internal.*` imports.
5. **Run `verify()`:** verify the valid baseline; then deliberately import a public internal type to watch the test catch the violation.
6. **Add behavioral tests:** test an existing SKU, a missing SKU, and price/currency mapping; if backed by a real database, verify entity-to-DTO mapping.
7. **Lock rules in CI:** include the test in the pipeline. During code review, try adding a public helper to `catalog.api.offers` and explain why it should move to `internal` if consumers do not need it.

**Completion criteria:** `checkout` imports only `CatalogOffers` and `OfferQuote`; repositories/entities are absent from API signatures; `ApplicationModules.verify()` catches invalid dependencies; modifying internal implementations does not force code changes in consuming modules.

## 12. Takeaways

**Limiting types exported through an API** starts on the providing module's side: choose only essential contract types, place them in packages exposed with `@NamedInterface`, keep entities/repositories/adapters in `internal`, and prevent internal types from leaking via parameters or return values. On the consuming module's side, restrict permissions further with `allowedDependencies`. `ApplicationModules.verify()` blocks invalid dependencies in CI; `@ApplicationModuleTest`, event, database, and integration tests guarantee the behavior of the exposed API.

### References

- [Spring Modulith Reference — Fundamentals, Named Interfaces section](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
