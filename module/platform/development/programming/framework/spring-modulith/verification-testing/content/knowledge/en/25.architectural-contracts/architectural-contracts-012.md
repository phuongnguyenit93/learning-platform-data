# Distinguishing Contract Tests from Implementation Tests

## 1. Same Feature, Two Different Testing Questions

Suppose the `catalog` application module provides quotes to the `orders` module. Currently `catalog` reads prices from an in-memory `Map`. After a refactor, the team switches to a database and adds caching. An older test contains this assertion:

```java
verify(priceStore).findBySku("SKU-1");
```

It turns red because caching prevents the store from being queried on the second lookup. Yet the `orders` module still receives the right quote and error types; no public contract broke.

In that situation, the test is **coupled to how the implementation works**, rather than directly proving the promise `catalog` makes to consumers.

Contrast that with this assertion:

```java
assertThat(catalog.quote("SKU-1", 2))
    .isEqualTo(new PriceQuote(
        "SKU-1", 2, "VND", 120000L, 240000L));
```

If switching from `Map` to JPA produces the right result, this assertion stays green. If the total is wrong, it turns red—regardless of repositories, caches, or new algorithms. That is the hallmark of a **contract test**.

This lesson belongs to the **Architectural contracts** chapter in `SPRING_MODULITH_VERIFICATION_TESTING`. The goal is clearly separating what must remain stable across refactors, using `ApplicationModules.verify()` to verify boundaries, `@ApplicationModuleTest` to test inter-module promises, and placing meaningful checks in the CI quality gate.

**Working definitions:**

- **Contract test** verifies behavior or structure that **consumers are permitted to depend on**: APIs, inputs/outputs, errors, events, committed ordering/transactions, and module boundaries.
- **Implementation test** verifies how a specific implementation achieves results: repository calls, caching, algorithm choices, internal branches, and interactions with private dependencies.

Implementation tests are not "bad." They help catch algorithmic bugs and verify optimizations. The risk is **mistaking an internal detail for a public contract**, forcing valid refactors to rewrite piles of tests, or imagining mocked tests proved the production provider works.

## 2. Identify by Asking: What Must Hold When Swapping Implementations?

| Criterion | Contract Test | Implementation Test |
| --- | --- | --- |
| Primary beneficiary | Caller/consumer, API/event owner | Team maintaining the algorithm or adapter |
| Observed subject | Public outputs, errors, events, boundaries | Private/internal collaborators, call counts, caches, queries |
| Replacing `Map` with DB | Ideally unchanged | Likely needs rewriting |
| Changing price 240000 to 240 | **Must turn red** if units are part of the contract | May stay green if only asserting `verify(findBySku)` |
| Changing public exception | **Must turn red** | May not even check |
| Adding cache with valid semantics | Usually stays green | May turn red because repo call count changed |
| Maintenance cost | Tied to contract changes | Tied to internal structural changes |
| Common pitfall | Testing only happy paths, mocking the provider itself | Over-testing interactions/call counts |

**Classification does not depend on annotations.** A plain JUnit unit test can be a contract test if it invokes a public API and verifies outcomes. Conversely, an `@SpringBootTest` or `@ApplicationModuleTest` can still be an implementation test if it merely asserts `verify(repository).save(...)`. Mockito does not automatically decide the category either; what matters is **which real subject executes and what is asserted**.

### Two Meanings of "Contract Test" to Distinguish

Within a modulith, the term usually refers to **module/API contract tests**: provider and consumer jointly guard promises at module boundaries.

In independently deployed systems, **consumer-driven contract tests** also carry a specific meaning: consumers publish HTTP/message communication expectations, and providers verify they satisfy those expectations. This lesson focuses on **internal contracts between application modules**, noting extension points when communicating over Kafka or HTTP without claiming to implement a consumer-driven contract tool like Pact.

## 3. Running Example: Public Contracts and Private Implementations of `catalog`

We use a Spring Boot application with two application modules: `catalog` and `orders`. Under common default module detection conventions, direct subpackages of the root application package are modules.

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── catalog/
│   ├── CatalogQuotes.java
│   ├── PriceQuote.java
│   ├── UnknownSkuException.java
│   └── internal/
│       ├── PriceStore.java
│       ├── StaticPriceStore.java
│       └── CatalogPricingService.java
└── orders/
    ├── package-info.java
    ├── OrderQuoteService.java
    ├── OrderQuoteResult.java
    └── OrderQuoted.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── catalog/
│   └── CatalogProviderContractTest.java
├── catalog/internal/
│   └── CatalogPricingServiceInternalTest.java
└── orders/
    ├── OrdersConsumerContractTest.java
    └── OrdersCatalogIntegrationTest.java
```

### Public API Owned by `catalog`

```java
// src/main/java/com/example/shop/catalog/CatalogQuotes.java
package com.example.shop.catalog;

public interface CatalogQuotes {
    PriceQuote quote(String sku, int quantity);
}
```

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

```java
// src/main/java/com/example/shop/catalog/UnknownSkuException.java
package com.example.shop.catalog;

public class UnknownSkuException extends RuntimeException {
    public UnknownSkuException(String sku) {
        super("Unknown SKU: " + sku);
    }
}
```

**V1 Contract** `orders` is permitted to rely on:

| Contract ID | Input | Public Outcome |
| --- | --- | --- |
| `CAT-01` | `quote("SKU-1", 2)`; unit price 120000 VND | `PriceQuote("SKU-1", 2, "VND", 120000, 240000)` |
| `CAT-02` | Quantity `0` or negative, or blank SKU | `IllegalArgumentException` |
| `CAT-03` | Nonexistent SKU | `UnknownSkuException`, never returns `null` |
| `CAT-04` | Same price data and same valid input | Results share identical semantics regardless of storage type |
| `ARCH-01` | `orders` uses `catalog` | Imports public API only, never `catalog.internal` |

`CAT-04` does not promise *how many DB reads happen* or *whether caching is used*. If a latency SLA is genuinely committed, add a dedicated **performance contract test** with appropriate thresholds/measurements rather than freezing `verify(store)` into an API contract.

### Internal Implementation

```java
// src/main/java/com/example/shop/catalog/internal/PriceStore.java
package com.example.shop.catalog.internal;

import java.util.Optional;

interface PriceStore {
    Optional<UnitPrice> find(String sku);
}

record UnitPrice(String currency, long amountMinor) {
}
```

```java
// src/main/java/com/example/shop/catalog/internal/StaticPriceStore.java
package com.example.shop.catalog.internal;

import java.util.Map;
import java.util.Optional;
import org.springframework.stereotype.Repository;

@Repository
class StaticPriceStore implements PriceStore {

    private final Map<String, UnitPrice> prices = Map.of(
        "SKU-1", new UnitPrice("VND", 120000L),
        "SKU-2", new UnitPrice("VND", 99000L));

    @Override
    public Optional<UnitPrice> find(String sku) {
        return Optional.ofNullable(prices.get(sku));
    }
}
```

```java
// src/main/java/com/example/shop/catalog/internal/CatalogPricingService.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogQuotes;
import com.example.shop.catalog.PriceQuote;
import com.example.shop.catalog.UnknownSkuException;
import org.springframework.stereotype.Service;

@Service
class CatalogPricingService implements CatalogQuotes {

    private final PriceStore store;

    CatalogPricingService(PriceStore store) {
        this.store = store;
    }

    @Override
    public PriceQuote quote(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                "SKU and quantity must be valid");
        }

        UnitPrice price = store.find(sku)
            .orElseThrow(() -> new UnknownSkuException(sku));

        if (price.amountMinor() <= 0) {
            throw new IllegalStateException(
                "Invalid price configuration");
        }

        long total = Math.multiplyExact(
            price.amountMinor(), quantity);

        return new PriceQuote(
            sku, quantity, price.currency(),
            price.amountMinor(), total);
    }
}
```

`CatalogPricingService` is purely an implementation. `PriceStore` and `UnitPrice` are package-private types in `catalog.internal`; the `orders` module cannot use them.

Root application class:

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

The example uses `Map` to avoid mixing in database setup here. When production uses JPA, integration tests are needed for SQL, transactions, and migrations, yet **clauses `CAT-01/02/03` remain unchanged**.

## 4. Provider Contract Test: Running the Real Implementation via Public Interface

The test sits in the `catalog` package so `@ApplicationModuleTest` bootstraps the provider module. Do not mock `CatalogQuotes` or `CatalogPricingService`: doing so only tests stubs written by the test itself.

```java
// src/test/java/com/example/shop/catalog/CatalogProviderContractTest.java
package com.example.shop.catalog;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
class CatalogProviderContractTest {

    @Autowired
    CatalogQuotes catalog;  // Real production bean.

    @Test
    void cat01_returnsPublicQuoteContract() {
        PriceQuote quote = catalog.quote("SKU-1", 2);

        assertThat(quote).isEqualTo(
            new PriceQuote(
                "SKU-1", 2, "VND",
                120000L, 240000L));
    }

    @Test
    void cat02_rejectsNonPositiveQuantity() {
        assertThatThrownBy(() ->
            catalog.quote("SKU-1", 0))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void cat03_rejectsUnknownSkuWithPublicError() {
        assertThatThrownBy(() ->
            catalog.quote("MISSING", 1))
            .isInstanceOf(UnknownSkuException.class);
    }

    @Test
    void cat04_sameRequestKeepsSameMeaning() {
        assertThat(catalog.quote("SKU-1", 2))
            .isEqualTo(catalog.quote("SKU-1", 2));
    }
}
```

**Why is this a contract test?**

- The test calls the **public interface `CatalogQuotes`**, never `PriceStore`.
- Assertions check outputs and exceptions that callers are allowed to rely on.
- It does not depend on whether the implementation reads a `Map`, JPA, or a cache.
- When swapping internal adapters while preserving semantics, the test stays untouched.
- When the provider changes currency units or returns `null` for unknown SKUs, the test turns red.

**What must not be inferred from this test:** that JPA commits, SQL constraints, Kafka delivery, or out-of-JVM providers work. `@ApplicationModuleTest` creates a module-scoped context; this test contains only the pricing bean and in-memory store. It verifies **provider behavior under chosen fixtures**, not that all production data is valid.

### Important Improvement: Test Data Must Express the Contract

An assertion like:

```java
assertThat(catalog.quote("SKU-1", 2))
    .isNotNull();
```

is too weak: it stays green if `totalMinor=240` instead of `240000`. A contract test must lock **the values and data semantics consumers depend on**.

For public events or DTOs, verify fields, types, currency/units, and negative paths—not merely that an object exists.

## 5. Implementation Test: Checking `PriceStore`, Caching, and Collaboration

An implementation test can run **without a Spring context**, since it focuses on an internal class and private dependencies.

```java
// src/test/java/com/example/shop/catalog/internal/
// CatalogPricingServiceInternalTest.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.PriceQuote;
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class CatalogPricingServiceInternalTest {

    @Test
    void delegatesValidSkuToPriceStore() {
        PriceStore store = mock(PriceStore.class);

        when(store.find("SKU-1"))
            .thenReturn(Optional.of(
                new UnitPrice("VND", 120000L)));

        var service = new CatalogPricingService(store);

        PriceQuote quote = service.quote("SKU-1", 2);

        assertThat(quote.totalMinor()).isEqualTo(240000L);
        verify(store).find("SKU-1");
    }

    @Test
    void invalidInputNeverQueriesStore() {
        PriceStore store = mock(PriceStore.class);
        var service = new CatalogPricingService(store);

        org.assertj.core.api.Assertions
            .assertThatThrownBy(() ->
                service.quote("", 1))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(store);
    }
}
```

**Where is it useful?**

- Verifying specific collaboration branches between service and store.
- Catching bugs that accidentally query the datastore on invalid input.
- When implementing caching, verifying hit/miss policies if performance is a requirement.
- When writing a JPA adapter, verifying query mappings or updates via separate integration tests.

**Where is it brittle?** `verify(store).find("SKU-1")` assumes the service always calls the store directly. Refactoring to a cache that still returns accurate quotes turns this test red **not because the public contract broke**, but because internal details changed. When that happens, review the implementation test and adjust it to the new design—never distort public contracts to satisfy old internal assertions.

### An Anti-Pattern to Recognize

```java
@Test
void shouldQuote() {
    CatalogQuotes catalog = mock(CatalogQuotes.class);

    when(catalog.quote("SKU-1", 2))
        .thenReturn(new PriceQuote(
            "SKU-1", 2, "VND",
            120000L, 240000L));

    assertThat(catalog.quote("SKU-1", 2).totalMinor())
        .isEqualTo(240000L);
}
```

This is **not a provider contract test**: the test merely confirms Mockito returns the exact data it was just told to return. Not a single line of production provider code executes. Mockito is great for **isolating callers**, not as evidence substituting for the provider implementation.

**Flexible classification:** an implementation test can also check outcomes, and a provider contract test can fake *out-of-module adapters* as long as it still runs real provider logic. What decides is **which promise is tested and which layer actually executes**.

## 6. Consumer Contract Test: Caller Uses the API as Promised

To see the other direction, the `orders` module calls the public `CatalogQuotes` API:

```java
// src/main/java/com/example/shop/orders/OrderQuoteResult.java
package com.example.shop.orders;

public record OrderQuoteResult(
    String orderId,
    String currency,
    long totalMinor
) {
}
```

```java
// src/main/java/com/example/shop/orders/OrderQuoted.java
package com.example.shop.orders;

public record OrderQuoted(
    String orderId,
    String sku,
    int quantity,
    String currency,
    long totalMinor
) {
}
```

```java
// src/main/java/com/example/shop/orders/OrderQuoteService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogQuotes;
import com.example.shop.catalog.PriceQuote;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderQuoteService {

    private final CatalogQuotes catalog;
    private final ApplicationEventPublisher events;

    public OrderQuoteService(
            CatalogQuotes catalog,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.events = events;
    }

    public OrderQuoteResult quoteForOrder(
            String orderId, String sku, int quantity) {

        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "Order ID must not be blank");
        }

        PriceQuote quote = catalog.quote(sku, quantity);

        events.publishEvent(new OrderQuoted(
            orderId,
            quote.sku(),
            quote.quantity(),
            quote.currency(),
            quote.totalMinor()));

        return new OrderQuoteResult(
            orderId, quote.currency(), quote.totalMinor());
    }
}
```

Note that `OrderQuoted` is a **domain event indicating a quote was produced**, not proof an order was paid/committed or a message reached a broker. The example service has no transaction or repository.

### Testing the `orders` Module with a Mock Collaborator

```java
// src/test/java/com/example/shop/orders/OrdersConsumerContractTest.java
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
class OrdersConsumerContractTest {

    @Autowired
    OrderQuoteService orders; // Real caller.

    @MockitoBean
    CatalogQuotes catalog; // External module API.

    @Test
    void consumesKnownQuoteAndPublishesMatchingEvent(
            PublishedEvents events) {

        given(catalog.quote("SKU-1", 2))
            .willReturn(new PriceQuote(
                "SKU-1", 2, "VND",
                120000L, 240000L));

        OrderQuoteResult result =
            orders.quoteForOrder("ORD-1", "SKU-1", 2);

        assertThat(result).isEqualTo(
            new OrderQuoteResult(
                "ORD-1", "VND", 240000L));

        verify(catalog).quote("SKU-1", 2);

        assertThat(events.ofType(OrderQuoted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-1");
                assertThat(event.sku()).isEqualTo("SKU-1");
                assertThat(event.quantity()).isEqualTo(2);
                assertThat(event.currency()).isEqualTo("VND");
                assertThat(event.totalMinor())
                    .isEqualTo(240000L);
            });
    }

    @Test
    void noSuccessEventWhenProviderRejectsSku(
            PublishedEvents events) {

        given(catalog.quote("MISSING", 1))
            .willThrow(new UnknownSkuException("MISSING"));

        assertThatThrownBy(() ->
            orders.quoteForOrder("ORD-2", "MISSING", 1))
            .isInstanceOf(UnknownSkuException.class);

        assertThat(events.ofType(OrderQuoted.class))
            .isEmpty();
    }
}
```

`@MockitoBean` comes from Spring Framework 6.2+ on compatible Boot/Modulith stacks; on older stacks, use a compatible alternative like `@MockBean`.

### Why Is This Called a Consumer Contract Test?

- **Real `OrderQuoteService` executes**; the caller is not mocked.
- `CatalogQuotes` from the external module is simulated with outcomes/errors promised by the provider.
- The test verifies the caller uses `currency`/`totalMinor` accurately and suppresses `OrderQuoted` on error.
- `PublishedEvents` verifies **events published inside the Spring context**, not externalization.

**Key limitation:** this test can stay green even if the production provider switched `UnknownSkuException` to `null`—because Mockito keeps throwing the exception per caller assumptions. Therefore, an independent **provider contract test** is mandatory; when risk warrants it, add an integration test running both real modules.

## 7. Cross-Module Integration Test: Checking Whether Both Sides Still Agree

Set module boundaries in `orders/package-info.java`:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.orders;
```

In `orders`'s `@ApplicationModuleTest`, choose the mode loading direct dependencies:

```java
// src/test/java/com/example/shop/orders/OrdersCatalogIntegrationTest.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersCatalogIntegrationTest {

    @Autowired
    OrderQuoteService orders;

    @Test
    void realCallerWorksWithRealProvider(
            PublishedEvents events) {

        OrderQuoteResult result =
            orders.quoteForOrder("ORD-IT-1", "SKU-1", 2);

        assertThat(result).isEqualTo(
            new OrderQuoteResult(
                "ORD-IT-1", "VND", 240000L));

        assertThat(events.ofType(OrderQuoted.class))
            .singleElement()
            .satisfies(event ->
                assertThat(event.totalMinor())
                    .isEqualTo(240000L));
    }
}
```

In this example, `orders` imports `CatalogQuotes`, creating a direct dependency on `catalog` in the module model; `DIRECT_DEPENDENCIES` loads the real provider and real `StaticPriceStore` without `@MockitoBean CatalogQuotes`.

**Three evidence layers do not replace each other:**

| Test | Real Caller | Real Provider | Verification Target |
| --- | --- | --- | --- |
| Provider contract | No | Yes | `catalog` upholds V1 API behavior |
| Consumer contract | Yes | No (API mocked) | `orders` relies accurately on promises |
| Cross-module integration | Yes | Yes | Real wiring and outcomes across both modules |

You do not need a giant `@SpringBootTest` just to verify quoting. However, if real integration uses DataSources/JPA/HTTP or messaging, provide the matching test infrastructure; `DIRECT_DEPENDENCIES` **does not auto-create** brokers or databases.

### Extending Negative Integration

When changing provider implementations, add a case calling `MISSING` against the real provider and asserting `OrderQuoted` is empty. Then, if the provider accidentally returns `null` or changes exceptions, the integration test catches it at the real boundary rather than only in stubs.

## 8. Architectural Contracts Differ from All Behavioral Tests Above

Provider and consumer can return accurate data even while the caller accidentally imports `catalog.internal` in some other class. To block that, run independent structural verification:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesDeclaredModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` enforces architectural constraints supported by Spring Modulith's model: inter-module dependencies, API/internal access, and configured cycles/allowed dependencies. This is an **architectural contract test**: it protects structural promises without inspecting runtime flow.

The `orders` module **must not** depend on `catalog.internal.PriceStore`. In this example internal types are package-private, so the Java compiler already blocks some access. If someone widens visibility to `public`, that still does not turn them into module APIs; architecture verification is the next line of defense.

**Do not attribute too much power to a single gate:**

- `ApplicationModules.verify()` does **not** check that `quote("SKU-1", 2)` returns 240000.
- `@ApplicationModuleTest` does **not automatically** block bad dependencies merely because the context starts.
- `PublishedEvents` does **not** confirm database commits or Kafka broker acks.
- Mockito `verify(store).find(...)` does **not** prove consumers still use the API properly.
- Testcontainers JPA does **not** replace schema/version compatibility of externalized events.

A single change can involve **several different contracts**, each backed by its proper kind of evidence.

## 9. Trial Refactor: Which Tests Stay, and Which May Change?

Suppose the `catalog` team migrates from `StaticPriceStore` to a cached `JdbcPriceStore`. The public `CatalogQuotes` API and `PriceQuote` semantics do not change.

### Expectations After Refactoring

| Test | Expectation | Rationale |
| --- | --- | --- |
| `CatalogProviderContractTest` | **Unchanged** assertions, passes when prices are right | Protects public contract |
| `OrdersConsumerContractTest` | **Unchanged** | Caller still uses old interface |
| `OrdersCatalogIntegrationTest` | Keep behavior, add DB fixtures if needed | Real outcomes across both modules |
| `CatalogPricingServiceInternalTest` | **May need updating** | `verify(store)` tied to internal orchestration/caching |
| `ModuleArchitectureTest` | Unchanged | `orders → catalog` boundary remains intact |
| New JDBC/repository integration | Add | Only this layer proves SQL/mapping/commits |

**Try breaking each contract to evaluate test strength:**

| Intentional Mutation | Test That Must Fail |
| --- | --- |
| Change `unitPriceMinor` 120000 to 120 | Provider contract and integration |
| Change unknown SKU from exception to `null` | Provider contract; negative integration if present |
| `orders` returns right receipt yet publishes two `OrderQuoted` events | Consumer `singleElement()` |
| `orders` imports a public class inside `catalog.internal` | Architecture verification |
| Keep right quote yet serve from cache instead of store | Contract stays green; internal interaction test may need update |
| JDBC query reads wrong column or drops unique constraint | JDBC/DB integration if added |

### When Is an Implementation Test Worth Keeping?

Keep it when there is a **genuine internal risk that needs observation**: cache invalidation, concurrency, transaction isolation, batching, query counts defined as a performance budget, or recovery algorithms. Document clearly that **it guards an invariant of the current implementation**, and update the test when internal solutions evolve without breaking public APIs.

Never alter a provider contract test to match a wrong new output just to turn a pipeline green while consumers rely on the old value. Conversely, never force a team to preserve an obsolete repository call solely because a `verify(...)` assertion lost meaning after a refactor.

### Do Not Confuse Isolation Level with Test Goal

Common misconceptions:

- "Unit tests are always implementation tests." — False: a unit test calling an API and verifying contract outcomes is a contract test.
- "Integration tests are always contract tests." — False: an integration test might merely assert internal bean call counts.
- "Using `@ApplicationModuleTest` automatically makes it a contract test." — False: the annotation only controls context bootstrapping.
- "Only mock-free tests are contract tests." — Not necessarily: consumer contract tests mock providers to verify **caller assumptions**; provider contract tests must run real provider logic or suitable adapters.
- "Contract tests catch every breaking change." — False: Java methods/exceptions, wire JSON, configs, DBs, and side-effect delivery are distinct contracts needing distinct tests.

## 10. Checklist for Choosing Tests and CI Quality Gates

When receiving a new requirement, decide using three questions:

1. **Does this promise face outward beyond the implementation?** If yes, test public results/errors/events or architectural boundaries.
2. **Does the assertion observe internal mechanics?** If yes, identify which risk it guards and whether it should change on refactor.
3. **Are external systems involved?** If yes, add database/broker/HTTP integration only when it is part of the real contract.

### Recommended CI Matrix

| Gate | Test | Evidence Type |
| --- | --- | --- |
| Compile/Java source API | Compile all dependent modules | Signatures remain usable |
| Module architecture | `ModuleArchitectureTest` | Public/internal boundaries, allowed dependencies |
| Provider behavior | `CatalogProviderContractTest` | Quote/error contracts |
| Consumer behavior/events | `OrdersConsumerContractTest` | Assumptions and `OrderQuoted` |
| Small cross-module integration | `OrdersCatalogIntegrationTest` | Real compatibility between both sides |
| Internal unit | `CatalogPricingServiceInternalTest` | Store collaboration; keep only while valuable |
| DB integration (if JDBC/JPA added) | Testcontainers + migration/transaction assertions | SQL, constraints, commits/rollbacks |
| External messaging (if added) | Producer/consumer schemas + broker integration | Payloads, routes, acks, replay/idempotency |

With Gradle/JUnit 5, a workflow can run the test suite via:

```bash
./gradlew test
```

Projects need JUnit Platform, Spring Boot Test/Spring Modulith Test dependencies, and compatible versions configured. This command illustrates CI usage; **no Gradle/Python commands were executed while authoring this lesson**.

### Quick Review Checklist

- [ ] Public APIs have positive/negative tests asserting concrete values and exceptions.
- [ ] Provider contract tests actually execute the provider implementation.
- [ ] Consumer tests execute the real caller; mocks replace only external module APIs where needed.
- [ ] When events belong to the contract, assertions verify **payloads and counts**, not just `isNotEmpty()`.
- [ ] Selected integration tests run real provider/caller for key risks.
- [ ] `ApplicationModules.verify()` is a mandatory independent CI gate.
- [ ] Internal interaction tests have clear rationale and do not turn optimizations into API contracts.
- [ ] Changing storage does not force rewriting public contract assertions when behavior is unchanged.
- [ ] When databases exist, SQL/commits are verified with a real DB; when brokers exist, transport and real consumers are tested appropriately.
- [ ] When a contract changes intentionally, owners/consumers, tests, and migration plans update together.

### Self-Check Exercises

**A.** A developer adds caching. `catalog.quote(...)` still returns accurate prices, yet `verify(store).find("SKU-1")` fails on the second call. Which test do you update?  
**Answer:** the implementation test covering store/cache access, provided caching behavior is approved; never weaken `CAT-01`.

**B.** A developer changes `UnknownSkuException` to `null`. The consumer module test using Mockito stays green. Which test must catch it?  
**Answer:** `CatalogProviderContractTest`; add negative cross-module integration if this risk needs cross-module protection.

**C.** A developer renames `PriceQuote.totalMinor`, and the receiving service still compiles after migration. Can it be treated as compatible?  
**Answer:** not necessarily. This is a public API/contract change; check consumer source/binary compatibility and semantics, plus wire events if the DTO is serialized externally.

**D.** A developer adds `@SpringBootTest` and asserts only that the context loads. Is that a contract test?  
**Answer:** no concrete evidence exists yet. Identify which promise is guarded and which assertion fails when that promise breaks.

**Remember:** **contract tests protect *what a module promises*; implementation tests protect *how a module fulfills its promise*.** In Spring Modulith, use `ApplicationModules.verify()` for code boundaries, `@ApplicationModuleTest` for provider/consumer behavior, `PublishedEvents` for domain publication, and selected integration for real collaboration. When tests target the right layer, internal refactoring proceeds freely while CI still catches changes that break consumers.
