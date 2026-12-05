# Compatibility Contracts When Modules Change

## 1. Changing an Implementation Does Not Mean Changing the Contract

The `orders` module calls `catalog.CatalogQuotes.quote("SKU-1", 2)` to retrieve a price quote. The `catalog` team wants to add promotional pricing. A quick edit is changing `quote(...)` to return a new DTO and removing the old exception. The new code may make sense on `catalog`'s side, yet callers relying on V1 APIs will hit compile errors, runtime failures, or—more dangerously—receive a result with the **same Java type but a different meaning**.

This is the challenge of **compatibility contracts when modules change**: the providing module must know **which promises consumers already rely on**, and then verify that new changes preserve those promises or provide a clear migration path.

In the **Architectural contracts** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, the goal is guarding module boundaries with `ApplicationModules` and dependency rules, using `@ApplicationModuleTest`, event tests, data tests, integration tests, and CI quality gates to prevent regressions. This lesson focuses on the question:

> After a module is refactored or extended, how do we prove **the modules using it still work properly**?

A strong compatibility contract must be expressed as **testable conditions**, not merely a verbal promise that "backward compatibility was kept."

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **Java source**, **binary**, **architectural boundary**, **behavioral**, **event**, **configuration**, and **data** compatibility.
2. Design **additive** changes that do not break existing V1 APIs in use.
3. Write JUnit provider contract tests for real implementations and consumer tests for calling module assumptions.
4. Run selected cross-module tests with `BootstrapMode.DIRECT_DEPENDENCIES` and verify boundaries via `ApplicationModules.verify()`.
5. Classify breaking changes, decide migration paths, and place matching quality gates in CI.

## 2. Compatible With Whom, and Within What Scope?

In a **single-repository modulith**, modules typically compile and deploy as one application. That lets the compiler catch many API changes. However, the compiler does **not** verify business rules; furthermore, externalized events or databases may be consumed by external consumers/deployments.

| Compatibility Axis | Example Change | Verification Tool |
| --- | --- | --- |
| **Source compatibility** | Renaming a method or parameter breaks caller compilation | Recompile dependent modules, JUnit |
| **Binary compatibility** | Changing constructor/method signatures when older compiled JARs exist | Binary API diff, testing old client artifacts if any |
| **Architectural compatibility** | Moving a public type into `internal`, adding a dependency cycle | `ApplicationModules.verify()` |
| **Behavioral compatibility** | Missing SKU used to throw an exception, now returns `null` | Provider contract + consumer behavior tests |
| **Data semantics** | `totalMinor` stays `long` yet changes units | Concrete value assertions, integration tests |
| **Event compatibility** | Changing logical type, payload/schema version, or topic | Producer/consumer contract + broker tests |
| **Configuration compatibility** | Renaming a required property, changing default adapter toggle | Binding/bootstrapping smoke tests |
| **Persistence compatibility** | Changing tables, columns, unique constraints | DB migration/integration, expand–migrate–contract |

**No single test protects every axis.**

`ApplicationModules.verify()` catches structural module violations; it does not know that an amount changed from "dong" to "thousands of dong." `@ApplicationModuleTest` may use Mockito for providers; in that case it never runs the provider implementation. Complementary evidence at the right layers is required.

### Distinguishing "Backward" and "Forward"

- **Backward compatibility:** existing consumers continue working with APIs/messages released by the new provider.
- **Forward compatibility:** new consumers can read/understand data or messages from older versions, vital for event replay and migrations.
- **Concurrent-version compatibility:** during a transition window, both V1 and V2 producers/consumers must work side by side.

In a co-deployed monolith, you can migrate all Java callers in a single commit. However, **events on brokers, persisted data, and independently deployed consumers** do not vanish when the application rebuilds.

## 3. Running Example: Keeping `catalog` V1 While Adding V2

The example contains two application modules:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── catalog/
│   ├── CatalogQuotes.java             // V1 API
│   ├── PriceQuote.java                // V1 DTO
│   ├── UnknownSkuException.java       // V1 Error
│   ├── CatalogPromotions.java         // New API
│   ├── PromotionalQuote.java          // New DTO
│   └── internal/
│       ├── PriceBook.java
│       ├── InMemoryPriceBook.java
│       └── CatalogPricingService.java
└── orders/
    ├── package-info.java
    ├── CheckoutService.java
    ├── CheckoutReceipt.java
    └── CheckoutAccepted.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── catalog/CatalogCompatibilityContractTest.java
├── orders/OrdersLegacyConsumerTest.java
└── orders/OrdersCatalogIntegrationTest.java
```

Under standard default Spring Modulith package detection, `catalog` and `orders` are two modules. `catalog.internal` is private implementation of `catalog`, even if classes there are Java `public`.

```mermaid
flowchart LR
    subgraph C["catalog · provider"]
        V1["CatalogQuotes + PriceQuote · V1"]
        V2["CatalogPromotions + PromotionalQuote · New API"]
        IMPL["internal.CatalogPricingService"]
        IMPL --> V1
        IMPL --> V2
    end
    subgraph O["orders · legacy consumer"]
        CS["CheckoutService"]
    end
    CS -->|"Continues using V1"| V1
    NEW["New consumer"] -->|"Opts into new API"| V2
    T1["Provider contract test"] --> IMPL
    T2["Consumer module test"] --> CS
```

**Strategy:** keep the signature, DTO, and semantics of `CatalogQuotes` V1 intact; expose a separate new API instead of forcing all callers to change immediately. That allows the team to expand capabilities and migrate consumers gradually.

## 4. The Already-Published V1 Contract

### 4.1. Public Interface

```java
// src/main/java/com/example/shop/catalog/CatalogQuotes.java
package com.example.shop.catalog;

public interface CatalogQuotes {
    PriceQuote quote(String sku, int quantity);
}
```

### 4.2. DTO with Stable Semantics

```java
// src/main/java/com/example/shop/catalog/PriceQuote.java
package com.example.shop.catalog;

public record PriceQuote(
    String sku,
    int quantity,
    String currency,
    long unitPriceMinor,
    long totalMinor
) {
}
```

### 4.3. Exceptions Also Belong to the API

```java
// src/main/java/com/example/shop/catalog/UnknownSkuException.java
package com.example.shop.catalog;

public class UnknownSkuException extends RuntimeException {

    public UnknownSkuException(String sku) {
        super("Unknown SKU: " + sku);
    }
}
```

**V1 Contract**:

| Scenario | Provider Commitment |
| --- | --- |
| `quote("SKU-1", 2)` | Returns quote with matching SKU, quantity, currency, and total |
| `SKU-1` priced at 120000 VND/unit | `unitPriceMinor=120000`, `totalMinor=240000` |
| Quantity `0` or negative | Throws `IllegalArgumentException` |
| `null` or blank SKU | Throws `IllegalArgumentException` |
| Missing SKU | Throws `UnknownSkuException`; **never returns `null`** |
| Total exceeds `long` | Fails explicitly; never silently overflows |
| Data unit | `totalMinor` is the contracted currency unit; example uses VND |
| Side effects | `quote` only computes a quote; creates no orders / charges no payment |

**These are commitments V2 must never silently violate.** Even when method signatures stay unchanged, altering exceptions or currency units remains a breaking behavioral change.

## 5. New API: Adding Rather Than Mutating V1

Suppose `catalog` wants to provide promotional quotes with a **10%** discount, rounding the discount down to the nearest minor unit.

Create a new type rather than changing `PriceQuote`'s canonical constructor:

```java
// src/main/java/com/example/shop/catalog/PromotionalQuote.java
package com.example.shop.catalog;

public record PromotionalQuote(
    PriceQuote base,
    long discountMinor,
    long payableMinor
) {
}
```

New interface:

```java
// src/main/java/com/example/shop/catalog/CatalogPromotions.java
package com.example.shop.catalog;

public interface CatalogPromotions {
    PromotionalQuote quoteWithPromotion(
        String sku, int quantity);
}
```

**V1 stays untouched.** New consumers can inject `CatalogPromotions`; legacy consumers keep injecting `CatalogQuotes`.

### Why Not Just Add a Component to the V1 Record?

Suppose you replaced it with:

```java
public record PriceQuote(
    String sku,
    int quantity,
    String currency,
    long unitPriceMinor,
    long totalMinor,
    long discountMinor
) {
}
```

That change is hazardous because:

- Code invoking the old 5-argument record constructor stops compiling unless a compatible overload is kept.
- Old binaries calling the 5-argument constructor can hit `NoSuchMethodError` if that constructor disappears.
- `equals`, `hashCode`, `toString`, and record shape change.
- Serializers/consumers may see unexpected extra fields or altered required properties.

**Pattern in this lesson:** create a new `PromotionalQuote`, leaving `PriceQuote` V1 unchanged. Never rely on the assumption that "adding a field is always compatible."

### Why Not Add an Abstract Method Straight onto the V1 Interface?

Adding an abstract method to an interface might preserve some binary linkage for older classes, yet **source implementers** must supply the new method when recompiling; if a new client calls that method on an older implementation, `AbstractMethodError` can occur. A `default method` with a compatible implementation is an option in some cases, yet it too must maintain proper semantics.

Separating a new interface clarifies consumer opt-in and avoids forcing older implementations to understand new behavior immediately.

## 6. Provider Implementation Fulfilling Both Contracts Simultaneously

Use an in-memory price source so the example focuses on compatibility without database dependencies.

### 6.1. Internal PriceBook

```java
// src/main/java/com/example/shop/catalog/internal/PriceBook.java
package com.example.shop.catalog.internal;

import java.util.Optional;

interface PriceBook {
    Optional<UnitPrice> find(String sku);
}

record UnitPrice(String currency, long amountMinor) {
}
```

```java
// src/main/java/com/example/shop/catalog/internal/InMemoryPriceBook.java
package com.example.shop.catalog.internal;

import java.util.Map;
import java.util.Optional;
import org.springframework.stereotype.Repository;

@Repository
class InMemoryPriceBook implements PriceBook {

    private final Map<String, UnitPrice> prices = Map.of(
        "SKU-1", new UnitPrice("VND", 120000L),
        "SKU-2", new UnitPrice("VND", 99000L));

    @Override
    public Optional<UnitPrice> find(String sku) {
        return Optional.ofNullable(prices.get(sku));
    }
}
```

`PriceBook` and `UnitPrice` sit in an internal package; no other module may import them as APIs. This code is an illustrative fixture; JPA integration must be evaluated separately when production uses a database.

### 6.2. Implementation Preserving Old Behavior and Adding New Behavior

```java
// src/main/java/com/example/shop/catalog/internal/CatalogPricingService.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogPromotions;
import com.example.shop.catalog.CatalogQuotes;
import com.example.shop.catalog.PriceQuote;
import com.example.shop.catalog.PromotionalQuote;
import com.example.shop.catalog.UnknownSkuException;
import org.springframework.stereotype.Service;

@Service
class CatalogPricingService
        implements CatalogQuotes, CatalogPromotions {

    private final PriceBook priceBook;

    CatalogPricingService(PriceBook priceBook) {
        this.priceBook = priceBook;
    }

    @Override
    public PriceQuote quote(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }

        UnitPrice price = priceBook.find(sku)
            .orElseThrow(() -> new UnknownSkuException(sku));

        if (price.amountMinor() <= 0) {
            throw new IllegalStateException(
                "Invalid price book value");
        }

        long total;
        try {
            total = Math.multiplyExact(
                price.amountMinor(), quantity);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                "Total out of range", ex);
        }

        return new PriceQuote(
            sku, quantity, price.currency(),
            price.amountMinor(), total);
    }

    @Override
    public PromotionalQuote quoteWithPromotion(
            String sku, int quantity) {

        PriceQuote standard = quote(sku, quantity);

        // Example policy: 10% discount, rounded down
        // to the smallest currency unit.
        long discount = standard.totalMinor() / 10L;
        long payable = standard.totalMinor() - discount;

        return new PromotionalQuote(
            standard, discount, payable);
    }
}
```

Three notable points:

1. V1's `quote(...)` still runs the real implementation and upholds its original postconditions.
2. `quoteWithPromotion(...)` reuses V1 quoting instead of duplicating pricing logic, then applies a newly owned policy.
3. No internal API changed in a way that forces `orders` to import `PriceBook` or implementations.

Compatibility is **not proven** by code review alone. We need regression tests exercising both APIs on the **same provider implementation**.

## 7. Provider Compatibility Tests: V1 Must Keep Working

Place the test in `com.example.shop.catalog` so `@ApplicationModuleTest` bootstraps the provider module.

```java
// src/test/java/com/example/shop/catalog/CatalogCompatibilityContractTest.java
package com.example.shop.catalog;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
class CatalogCompatibilityContractTest {

    @Autowired
    CatalogQuotes legacyQuotes;

    @Autowired
    CatalogPromotions promotions;

    @Test
    void v1QuoteKeepsOriginalContract() {
        PriceQuote quote = legacyQuotes.quote("SKU-1", 2);

        assertThat(quote).isEqualTo(
            new PriceQuote(
                "SKU-1", 2, "VND", 120000L, 240000L));
    }

    @Test
    void v1UnknownSkuStillThrowsThePublicException() {
        assertThatThrownBy(() ->
            legacyQuotes.quote("MISSING", 1))
            .isInstanceOf(UnknownSkuException.class);
    }

    @Test
    void v1RejectsInvalidQuantity() {
        assertThatThrownBy(() ->
            legacyQuotes.quote("SKU-1", 0))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void v2AddsDiscountWithoutChangingV1() {
        PromotionalQuote offer =
            promotions.quoteWithPromotion("SKU-1", 2);

        assertThat(offer.base()).isEqualTo(
            new PriceQuote(
                "SKU-1", 2, "VND", 120000L, 240000L));
        assertThat(offer.discountMinor()).isEqualTo(24000L);
        assertThat(offer.payableMinor()).isEqualTo(216000L);

        // A V2 call must not skew V1 behavior.
        assertThat(legacyQuotes.quote("SKU-1", 2))
            .isEqualTo(offer.base());
    }
}
```

**Evidence provided by this test:** the real `CatalogPricingService` bean satisfies both V1 and V2 contracts, asserting concrete values rather than types alone. The behavior "missing SKU throws exception" is preserved across refactors.

**Limitations:** `InMemoryPriceBook` does not prove JPA queries, transactions, migrations, or remote price sources. If the module uses a real DB in production, a dedicated persistence integration test is needed. This test also does not prove binary compatibility with client JARs compiled against older versions.

### 7.1. Why Do Concrete Value Assertions Matter?

If a developer changes `totalMinor` to "thousands of dong" while still returning `long`, both the Java compiler and `ApplicationModules.verify()` can pass. A test expecting **240000L** catches that semantic shift—a breaking change more dangerous than a compile error.

## 8. Consumer Contract Test: Legacy `orders` Module Keeps Working

`orders` is a consumer of the V1 API. It knows nothing about `CatalogPromotions`.

### 8.1. Public Types of the Caller

```java
// src/main/java/com/example/shop/orders/CheckoutReceipt.java
package com.example.shop.orders;

public record CheckoutReceipt(
    String orderId,
    String currency,
    long totalMinor
) {
}
```

```java
// src/main/java/com/example/shop/orders/CheckoutAccepted.java
package com.example.shop.orders;

public record CheckoutAccepted(
    String orderId,
    String sku,
    String currency,
    long totalMinor
) {
}
```

Real service of `orders`:

```java
// src/main/java/com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogQuotes;
import com.example.shop.catalog.PriceQuote;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final CatalogQuotes catalog;
    private final ApplicationEventPublisher events;

    public CheckoutService(
            CatalogQuotes catalog,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.events = events;
    }

    public CheckoutReceipt checkout(
            String orderId, String sku, int quantity) {

        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "Order ID must not be blank");
        }

        PriceQuote quote = catalog.quote(sku, quantity);

        events.publishEvent(
            new CheckoutAccepted(
                orderId, quote.sku(), quote.currency(),
                quote.totalMinor()));

        return new CheckoutReceipt(
            orderId, quote.currency(), quote.totalMinor());
    }
}
```

This is a **minimal database-free use case** focused on verifying compatibility. `CheckoutAccepted` means the example flow accepted checkout after receiving a quote—**not** that payment completed or a real transaction committed. Production needs domain state and dedicated transactions.

### 8.2. Testing Caller-Side Assumptions

```java
// src/test/java/com/example/shop/orders/OrdersLegacyConsumerTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogQuotes;
import com.example.shop.catalog.PriceQuote;
import com.example.shop.catalog.UnknownSkuException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;

@ApplicationModuleTest
class OrdersLegacyConsumerTest {

    @Autowired
    CheckoutService checkout;

    @MockitoBean
    CatalogQuotes catalog;

    @Test
    void legacyCallerKeepsItsExpectedOutcome(
            PublishedEvents events) {

        given(catalog.quote("SKU-1", 2))
            .willReturn(new PriceQuote(
                "SKU-1", 2, "VND", 120000L, 240000L));

        CheckoutReceipt receipt =
            checkout.checkout("ORD-1", "SKU-1", 2);

        assertThat(receipt)
            .isEqualTo(
                new CheckoutReceipt("ORD-1", "VND", 240000L));
        verify(catalog).quote("SKU-1", 2);

        assertThat(events.ofType(CheckoutAccepted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo("ORD-1");
                assertThat(event.sku()).isEqualTo("SKU-1");
                assertThat(event.totalMinor())
                    .isEqualTo(240000L);
            });
    }

    @Test
    void legacyErrorPathStillRejectsMissingSku(
            PublishedEvents events) {

        given(catalog.quote("MISSING", 1))
            .willThrow(new UnknownSkuException("MISSING"));

        assertThatThrownBy(() ->
            checkout.checkout("ORD-2", "MISSING", 1))
            .isInstanceOf(UnknownSkuException.class);

        assertThat(events.ofType(CheckoutAccepted.class))
            .isEmpty();
    }
}
```

`@MockitoBean` is a Spring Framework 6.2+ API used with compatible Boot/Modulith stacks; on older Spring Boot you may need `@MockBean`. `@ApplicationModuleTest` sits in package `orders`, so `catalog`'s implementation is **not loaded in `STANDALONE` context**; mocking the public API is intentional.

**What is proven:** caller code still handles committed outcomes and exceptions, publishing/suppressing events properly.

**What is not proven:** that the new provider still emits matching outcomes. Mocks reflect consumer-defined data; if the provider changed semantics while stubs stayed stale, consumer tests can still pass. That is why both the earlier provider test **and** the following integration test are required.

## 9. Cross-Module Integration: Exercising Real Caller with Real Provider

When both modules reside in the same modulith and `orders` directly depends on `catalog`, they can be bootstrapped together.

First declare the permitted dependency:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.orders;
```

Small integration test:

```java
// src/test/java/com/example/shop/orders/OrdersCatalogIntegrationTest.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersCatalogIntegrationTest {

    @Autowired
    CheckoutService checkout;

    @Test
    void legacyCallerWorksAgainstRealNewProvider() {
        CheckoutReceipt receipt =
            checkout.checkout("ORD-IT-1", "SKU-1", 2);

        assertThat(receipt)
            .isEqualTo(
                new CheckoutReceipt(
                    "ORD-IT-1", "VND", 240000L));
    }
}
```

In this example:

- `orders` directly imports `CatalogQuotes`, so `catalog` is a dependency recognized by Spring Modulith.
- `DIRECT_DEPENDENCIES` selects the tested module and its **direct** dependencies, not "the entire application."
- There is no `@MockitoBean CatalogQuotes`; `catalog`'s real service is called.
- The test verifies **wiring + semantics when both modules run together**, not merely caller stubbing.

If the production provider uses JPA/Kafka/HTTP, the integration test must provide appropriate infrastructure and fixtures. Switching to `ALL_DEPENDENCIES` just to stop missing beans without knowing which dependencies are required **is not** a compatibility strategy.

### Why Are Three Separate Tests Needed?

| Test | Real Provider? | Real Caller? | Primary Focus |
| --- | --- | --- | --- |
| `CatalogCompatibilityContractTest` | Yes | No | V1 and V2 provider semantics |
| `OrdersLegacyConsumerTest` | Mock | Yes | Caller assumptions, error paths, and events |
| `OrdersCatalogIntegrationTest` | Yes | Yes | Cross-module wiring and real outcomes |

A trustworthy compatibility suite is not just two sets of mocks agreeing with each other.

## 10. Architectural Compatibility: Protecting Public APIs

`CatalogQuotes`, `PriceQuote`, and `UnknownSkuException` are exposed in `catalog`'s base package. `CatalogPricingService` and `PriceBook` remain in `catalog.internal`.

Architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesPublicApiAndAllowedDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If a refactor moves `PriceQuote` into `catalog.internal` while `orders` still imports that type, `ApplicationModules.verify()` can detect the boundary violation even if the Java class is declared `public`.

If you want to expose an API in subpackage `catalog.pricing`, use `@NamedInterface`, intentionally update dependencies like `catalog::pricing`, and migrate consumer imports. Never expose the entire `internal` package merely to clear `verify()` errors.

### Two-Level Compatibility Table

| Change | Caller Compile | Architecture `verify()` |
| --- | --- | --- |
| Refactor internal implementation while keeping public API | Usually PASS | Usually PASS |
| Move public API type to internal and update imports | May PASS | May FAIL |
| Add caller import of `catalog.internal.PriceBook` | If Java-visible, may PASS | FAIL per default rules |
| Add reverse dependency `catalog → orders` creating cycle | May PASS | FAIL on cycle violation |
| Add `CatalogPromotions` in public API | PASS for old callers | PASS if graph remains valid |
| Change business rule "missing SKU returns null" | May PASS | May PASS; behavioral tests required |

Never treat architectural compatibility as a guarantee of business behavior.

## 11. Checking Source and Binary Compatibility Pragmatically

Java source compatibility and binary compatibility differ:

- **Source:** does recompiling `orders` against the new `catalog` version succeed?
- **Binary:** can **previously compiled** `orders` bytecode link and run against the new `catalog` JAR?

In a single-build/single-deploy modulith, compiling the whole repository is a vital gate. If an organization distributes shared module JARs to other applications or keeps older binaries at runtime, **binary API diffing or tests against old compiled consumers** are needed, since compiling fresh source does not check older JARs.

### 11.1. Reflection Example Locking V1 Signatures

```java
// src/test/java/com/example/shop/catalog/CatalogApiShapeTest.java
package com.example.shop.catalog;

import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class CatalogApiShapeTest {

    @Test
    void oldMethodAndConstructorStillExist()
            throws NoSuchMethodException {

        Method operation = CatalogQuotes.class.getMethod(
            "quote", String.class, int.class);

        assertThat(operation.getReturnType())
            .isEqualTo(PriceQuote.class);

        assertThat(PriceQuote.class.getConstructor(
            String.class, int.class, String.class,
            long.class, long.class))
            .isNotNull();
    }
}
```

This reflection test locks V1 method and record constructor shapes, yet **is not a full binary compatibility proof**: it does not execute old consumer JARs or check the entire public ABI.

Binary diff tools like Revapi/japicmp or test fixtures using **old compiled artifacts** can supplement when modules are distributed separately. Do not enforce heavy binary compatibility policies on internal non-API classes.

### 11.2. Classifying Common Java Changes

| Change | Assessment |
| --- | --- |
| Refactor private/package-internal implementation | Usually compatible if behavior and bean wiring stay intact |
| Add a new public interface/record | Usually additive for existing callers |
| Remove/rename `CatalogQuotes.quote` | Source-breaking and potentially binary-breaking |
| Change return type or parameter types | Breaking for current callers |
| Add a component to a V1 Java record | Can break constructors and binary/API/serialization semantics |
| Add an abstract method to an old interface | Can break source implementers; invoking on old binaries can throw `AbstractMethodError` |
| Add a default method to an interface | More compatible, though conflicts/semantics must be checked |
| Replace `UnknownSkuException` with `null` | Behavioral break despite unchanged method signature |
| Change total currency unit while still returning `long` | Semantic break invisible to the compiler |
| Add another bean implementation of the same type in Spring context | Can cause `NoUniqueBeanDefinitionException` at bootstrap |

"Additive" must be judged **from the viewpoint of active consumers**, not merely by counting added lines of code.

## 12. Event Compatibility When Modules Emit Events

In the example, `CheckoutService` publishes `CheckoutAccepted` in `orders`'s API. If `notifications` in the same JVM imports that record, changing package/name/constructor breaks Java compatibility.

If the event is **externalized to Kafka**, the boundary becomes **logical type, schema version, key/topic, and consumer contract**, not just Java types.

Published V1 wire example:

```json
{
  "type": "shop.orders.checkout-accepted",
  "schemaVersion": 1,
  "data": {
    "orderId": "ORD-1",
    "currency": "VND",
    "totalMinor": 240000
  }
}
```

### What Must Be Preserved When Changing Events?

| Change | Risk | Gate |
| --- | --- | --- |
| Rename Java package while keeping wire mapper | JVM consumers may need migration; external wire may stay intact | Compile + architecture + mapper tests |
| Change `type` literal | External dispatchers fail to recognize | Producer/consumer contracts |
| Rename `totalMinor` to `totalAmount` | JSON V1 consumers miss the field | Schema compatibility |
| Change integer minor units to decimal major units | Semantically breaking even when consumers parse | Value-based contract examples |
| Add optional field | Potentially compatible | Old consumers must ignore unknown fields per policy |
| Change Kafka topic/key | Consumer subscriptions/ordering impacted | Broker integration |
| Change event publish condition | Business consumers receive events at different times/states | `PublishedEvents` and transaction tests |

A **producer mapping test** should verify `type`/version and concrete business values. Example with Jackson:

```java
// JUnit sketch checking serialized payload of wire V1.
// wireJson must come from the production mapper/serializer.
com.fasterxml.jackson.databind.JsonNode root =
    objectMapper.readTree(wireJson);

assertThat(root.path("type").asText())
    .isEqualTo("shop.orders.checkout-accepted");
assertThat(root.path("schemaVersion").asInt())
    .isEqualTo(1);
assertThat(root.path("data")
    .path("totalMinor").asLong())
    .isEqualTo(240000L);
```

This is a **fragment** because `objectMapper` and `wireJson` come from the project's real fixtures/mapper. Never handcraft a JSON string inside a test and claim you tested the producer. Run the **production mapper**, and compatibility-test consumers by running their real reader/validator against golden fixtures.

**`PublishedEvents` only proves a domain event was published in the Spring context**; it does not prove the Kafka broker received it or out-of-JVM consumers handled it.

## 13. Database Compatibility: Schemas Also Have Consumers

Even within a single modulith, changing `catalog`'s schema can affect:

- `catalog` code still using old entities/repositories.
- Multi-stage rollout migrations.
- Authorized jobs/reports or external readers.
- Persisted historical data needing safe conversion.
- Transaction tests, unique constraints, and query semantics.

### Expand–Migrate–Contract

Suppose you want to rename column `price_minor` to `unit_price_minor`:

1. **Expand:** add the new column and compatible read/write code while supporting transitional state.
2. **Migrate:** backfill data and verify row counts, nullability, and monetary values.
3. **Switch:** deploy new code, verifying readers/writers and business logic.
4. **Contract:** remove the old column only after all consumer/migration obligations finish.

With a **genuine single-step deployment**, an atomic migration may suffice. Never assume every data consumer deploys simultaneously.

### Meaningful Tests

- Schema migrations from **real V1 data** to V2 preserve prices and currency.
- Real entities/repositories read/write properly after migration.
- Unique constraints and transactions continue protecting invariants.
- When old/new apps coexist, both read/write per the rollout contract.
- Never mock repositories to claim a schema is compatible.

Testcontainers/PostgreSQL is a solid choice to verify real SQL/dialects; `@ApplicationModuleTest` scopes business modules yet **does not create migrations/fixtures automatically**.

## 14. Configuration Compatibility: Never Casually Rename Required Keys

A change can preserve Java APIs while breaking bootstrap across every legacy environment.

V1 example:

```yaml
catalog:
  pricing:
    currency: VND
```

V2 renames the key to `catalog.pricing.default-currency` without alias/migration support. Deployments that have not updated config can fail startup or fall back to bad defaults.

**Configuration contracts must state:**

- Is the legacy key still accepted?
- If both old and new keys exist, what is the precedence?
- Is there a safe default, or must startup fail-fast?
- Did property types/units change?
- Did bean toggle profiles/conditions change behavior?
- Is there an explicit deprecation removal date for legacy keys?

Use `ApplicationContextRunner` to test bootstrapping with both **V1 property sets** and new property sets, including negative cases. If V2 enables a Kafka adapter by default, add bean/producer integration gates; context loading can pass even when the broker is unreachable.

### Minimal Configuration Compatibility Test

```java
// Idea running alongside catalog's real configuration binding.
runner.withPropertyValues(
    "catalog.pricing.currency=VND"
).run(context -> {
    assertThat(context.getStartupFailure()).isNull();
    assertThat(context.getBean(PricingProperties.class)
        .currency()).isEqualTo("VND");
});
```

This is a fragment; `runner` must register **`PricingProperties` implementing compatibility aliases**. `PricingProperties` was not part of the main Java example in Sections 3–9, so do not treat this snippet as runnable without adding your project's real model/config.

**Never accept** a property changing semantics without migration merely because Java classes still compile.

## 15. Change Workflow: Compatibility Matrix First, Code Second

Before editing `catalog`, reviewers fill out a change matrix:

| Question | Example Answer | Evidence |
| --- | --- | --- |
| Which APIs belong to the public contract? | `CatalogQuotes.quote` and `PriceQuote` | Module model/architecture test |
| Who currently uses V1? | `orders`, plus possible standalone consumers | Dependency graph, consumer inventory |
| Which compatibility axes change? | Behavioral and additive public API | Diff + contract card |
| Is V1 preserved? | Yes: method/DTO/error unchanged | Provider regression tests |
| What is the new API? | `CatalogPromotions.quoteWithPromotion` | New provider test |
| Do old callers still work? | Yes against the new implementation | `OrdersCatalogIntegrationTest` |
| Do events/schemas change? | No in the main Java example | Event/producer contracts if externalized |
| Do config/DB change? | No in the in-memory example | Binding/persistence gates if applicable |
| Is versioning/migration needed? | No for V1; consumers opt into V2 | Review decision + CI |

**Rule:** compatibility is judged against **the contracts consumers actually use**, not merely the provider class being edited.

### A Small Decision Tree

```mermaid
flowchart TD
    A["Propose change to provider module"] --> B{"Changes public API or semantics?"}
    B -->|No| C["Run architecture + provider regression"]
    B -->|Yes| D{"Can old callers keep their contract?"}
    D -->|Yes| E["Add new API; keep V1 tests"]
    D -->|No| F["Breaking change: migration/version/rollout plan"]
    C --> G["Risk-based cross-module tests"]
    E --> G
    F --> H["Controlled consumer updates + compatibility gates"]
    H --> G
    G --> I["CI and owner review"]
```

## 16. CI Quality Gates Focused on Preventing Compatibility Regressions

| Gate | Verification | Failure Condition |
| --- | --- | --- |
| **Compile/source** | Compile entire app and caller modules | Legacy consumers fail to compile |
| **Architecture** | `ApplicationModules.verify()` | Public/internal, allowed dependency, cycle violation |
| **V1 provider contract** | `CatalogCompatibilityContractTest` | V1 DTO/error/semantics changed |
| **New provider contract** | `CatalogPromotions` tests | New API breaks its promises |
| **Consumer module** | `OrdersLegacyConsumerTest` | Caller mishandles outcomes, errors, or events |
| **Cross-module integration** | `OrdersCatalogIntegrationTest` | Real caller + new provider fail to collaborate |
| **Binary API** | Old/new artifact diff if distributing JARs | Off-policy ABI break |
| **Wire compatibility** | Golden fixtures, consumer readers | V1 event/schema broken |
| **Config bootstrap** | Old/new property sets | App with old config fails to boot |
| **Persistence migration** | DB tests starting from V1 data | Incompatible schema/state |

You do not need Kafka or PostgreSQL for pure V1 API tests in the example. However, **when changing real events/schemas/adapters/DBs**, add the matching integration gate; green mock tests are never enough to skip that layer.

### Mutation Checklist: Which Mistake Turns Which Test Red?

| Bad Refactor | Gate That Must Fail |
| --- | --- |
| Change `quote` return type | Compile/API shape |
| Add component to `PriceQuote` and drop old constructor | Compile, API shape/binary diff |
| Replace `UnknownSkuException` with `null` | V1 provider contract |
| Divide `totalMinor` by 1000 | Provider semantic assertion + cross-module |
| `orders` imports `catalog.internal.PriceBook` | `ApplicationModules.verify()` |
| `CatalogPricingService` stops being a bean | Provider bootstrap/integration |
| Two unqualified `CatalogQuotes` bean implementations | Context bootstrap |
| `CheckoutAccepted` emitted on error branch | Consumer `PublishedEvents` test |
| Wire V1 renames `type` or JSON field | Producer/consumer schema tests |
| V2 drops DB column while old reader runs | Migration compatibility test |
| V2 renames required key without alias | Old-config bootstrap test |

A trustworthy test has assertions specific enough to **turn red when contracts break**, not merely asserting "context loads."

## 17. Case Study Exercises: Classifying Three Changes

**Scenario A:** `catalog` changes its internal price lookup algorithm in `catalog.internal`, while `CatalogQuotes`, `PriceQuote`, exceptions, and observable outputs stay unchanged.

Approach: this can be an **implementation-compatible refactor**. Run V1 provider regression, architecture tests, and persistence integration if the real price store changed.

**Scenario B:** a developer adds `discountMinor` to V1 `PriceQuote` and drops the 5-argument constructor. Legacy orders no longer compile; old binaries risk linkage errors.

Approach: prefer a **new DTO/API**, or retain compatible constructors/mappings with explicit tests; also analyze serialization and semantics if DTOs cross the wire.

**Scenario C:** the V1 method signature stays intact, yet missing SKUs now return `null`.

Approach: this is a **behavioral breaking change**. Provider contracts must fail; if new behavior is genuinely needed, expose a new API returning `Optional` or a result type while preserving V1 promises during migration.

### Self-Assessment

1. **Why is green Java compilation not enough?** — Because behavioral bugs, data unit shifts, event schemas, or runtime wiring issues can still occur.
2. **Why are consumer tests with mocks not enough?** — Mocks reflect stale assumptions and never execute the new provider implementation.
3. **Why run both provider tests and cross-module tests?** — One verifies provider promises; the other verifies real collaboration with callers.
4. **What does `ApplicationModules.verify()` check?** — Module boundaries and dependency relationships per the Spring Modulith model.
5. **When is a binary compatibility gate needed?** — When pre-compiled consumer JARs are not rebuilt or deployed simultaneously.
6. **Why can adding a record field be breaking?** — Canonical constructors/APIs and serialization can change.
7. **Do externalized events automatically version with Java classes?** — No; logical types/schemas are separate contracts.
8. **Does changing a required property affect compatibility?** — Yes; existing deployment configs may fail to bootstrap.

## 18. Checklist Before Merging Module Changes

- [ ] Owner and consumer inventory exist for affected APIs/events/configs/data.
- [ ] Changes are classified across source/binary/architecture/behavior/wire/config/persistence.
- [ ] V1 public interfaces, DTOs, and exceptions remain intact, or a clear migration exists.
- [ ] Data units and semantics are not changed silently under unchanged types.
- [ ] New APIs have clear names/types/owners; internal packages are not casually opened.
- [ ] Provider contract tests run **real implementations** with positive and negative cases.
- [ ] Consumer module tests confirm proper outcomes and error handling.
- [ ] Selected integration tests exercise the real provider rather than Mockito stubs alone.
- [ ] `ApplicationModules.verify()` runs in CI with zero dependency cycles.
- [ ] If old binaries exist, ABI and old-client compatibility were evaluated.
- [ ] If externalized events changed, schemas/golden fixtures and consumer migrations exist.
- [ ] If config changed, bootstrap tests cover both legacy and new property sets.
- [ ] If DB changed, migration/integration tests run on real V1 data.
- [ ] CI gates are never bypassed just to pass a refactor.
- [ ] Breaking changes include versioning/rollout/rollback strategies and a V1 retirement milestone.

## 19. Summary

When a Spring Modulith module changes, the goal is not freezing implementations. The goal is **letting implementations evolve while consumers keep relying on published promises**.

The core practical exercise is preserving **`CatalogQuotes` V1**, introducing the new **`CatalogPromotions`** API, and verifying along three axes: provider contract tests, caller `@ApplicationModuleTest`, and selected integration with `DIRECT_DEPENDENCIES`. Add `ApplicationModules.verify()` to block refactors that cross boundaries.

**Remember:** compatibility is more than "it compiles." Protect **API shapes, behavior, data semantics, and dependency paths** with Java/JUnit; whenever a module publishes events, alters configs, or migrates DBs, add contract/integration gates at those exact boundaries. That is how CI quality gates prevent local changes from becoming cross-module regressions.
