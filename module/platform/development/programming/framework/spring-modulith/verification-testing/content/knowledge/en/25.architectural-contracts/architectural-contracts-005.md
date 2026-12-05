# API Contracts Between Calling and Called Modules

## 1. A Successful Java Call Is Not Enough to Guarantee a Contract

In a Spring Modulith application, the `orders` module needs product pricing information from the `catalog` module. A developer declares `CatalogQuotes.quote(sku, quantity)`, injects the interface into the ordering service, and writes a Mockito test returning a valid quote. The test passes. Later, however, the `catalog` module changes behavior: where a missing SKU previously threw `UnknownSkuException`, it now returns `null`. Code still compiles because the signature did not change, and the `orders` test stays green because the mock retains the old behavior.

That is a form of **contract drift between the calling module (consumer/caller) and the called module (provider/callee)**.

A module-level API contract must answer more than "which interface is imported?":

- **What does the caller need?** Which inputs are allowed, which results does it rely on, and which errors can it handle?
- **What does the provider promise?** Preconditions, postconditions, invariants, errors, currency/identity semantics, and data state?
- **How are the two sides allowed to depend on each other?** Does the caller module use only the provider's public API/named interfaces, or does it touch `internal` implementations?
- **Where is it verified?** Do caller tests simulate the contract accurately, and do provider tests prove the real implementation upholds it?
- **When the API changes, how are regressions blocked?** Architecture gates, module behavior tests, contract examples, integration tests, and CI.

This lesson belongs to the **Architectural contracts** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The module's learning objective is to verify architectural boundaries with `ApplicationModules` and dependency rules; practice `@ApplicationModuleTest`, event testing, database testing, and integration testing; and combine these layers of evidence into a CI quality gate to prevent bad dependencies and regressions.

**Core principle:** a module's API is a **promise about behavior and boundaries**, not just a class name, method signature, or Spring finding a bean.

## 2. Clearly Defining Caller, Provider, and Three Kinds of Contracts

In the shop example:

```mermaid
flowchart LR
    subgraph ORD["orders · caller"]
        OS["OrderApplicationService"]
        OP["OrderPolicy"]
        OS --> OP
    end
    subgraph CAT["catalog · provider"]
        API["CatalogQuotes · public API"]
        CS["internal.CatalogPricingService"]
        PB["internal.PriceBook"]
        CS --> API
        CS --> PB
    end
    OS -->|"quote(sku, quantity)"| API
    T1["OrdersModuleTest"] -->|"mock API, verify decisions"| OS
    T2["CatalogContractTest"] -->|"real implementation"| API
```

Do not throw around the word "contract" loosely and write only one test. There are at least three layers:

| Layer | Protected Contract | Suitable Verification |
| --- | --- | --- |
| **Dependency contract** | `orders` may depend on `catalog` and uses only exposed APIs | `ApplicationModules.verify()`, public/internal, `allowedDependencies` |
| **Behavioral API contract** | `CatalogQuotes.quote(...)` returns accurate prices, throws proper errors, does not return `null` off-contract | Provider module contract tests and caller behavior tests |
| **Integration contract** | Provider queries real repository/database/remote adapters; mappings and transactions are right | JPA/JDBC or HTTP integration tests, selected cross-module tests |

Order of responsibilities:

1. **Provider** owns the API contract and real implementation.
2. **Caller** makes explicit the assumptions it relies on from that contract.
3. **Architecture test** verifies both sides use public surfaces without touching internal implementations.
4. **Integration test** protects paths mocked out in module behavior tests.

A Mockito test on the caller does not prove the provider; a green provider test does not prove the caller handles errors properly; `ApplicationModules.verify()` does not verify SQL queries or prices.

## 3. Contract Card: Writing Down What Can Be Tested

Before writing Java interfaces, prepare a concrete specification.

| Attribute | Contract of `CatalogQuotes.quote` |
| --- | --- |
| **Owner/provider** | `catalog` module |
| **Caller** | `orders` module |
| **API type** | `com.example.shop.catalog.CatalogQuotes` |
| **Operation** | `ProductQuote quote(String sku, int quantity)` |
| **Valid inputs** | `sku` non-`null`/non-blank; `quantity > 0` |
| **Missing SKU** | Throws `UnknownSkuException`, never returns `null` |
| **Invalid inputs** | Throws `IllegalArgumentException` before looking up prices |
| **Valid output** | Contains `sku` and `quantity` matching input; `currency`; `unitPriceMinor > 0`; `totalMinor = unitPriceMinor × quantity` |
| **Currency** | Integer values in minor units per `currency` convention; in this example, `VND` only |
| **Overflow** | Never silently overflows `long`; rejects quantities exceeding representable bounds |
| **Side effects** | Price lookup creates no orders and triggers no payment charges |
| **Consistency level** | Price at quote time; does not guarantee reservation/price lock |
| **Error/DTO ownership** | `ProductQuote` and `UnknownSkuException` belong to `catalog` module API |
| **Verification** | Provider contract tests, caller expectations, architecture gate, DB adapter tests |

This specification intentionally includes **negative contracts**: no returning `null`, no silent overflow, no payment side effects. They matter just as much as the happy path.

State clearly what is *not* promised yet. For example, `quote(...)` does not guarantee prices stay valid for 30 minutes, does not hold inventory, and does not provide payment idempotency. If a caller relies on something the provider never promised, design bugs can still happen even when individual module tests pass.

## 4. Java Structure Expressing API Ownership

Example application layout:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── package-info.java
│   ├── OrderApplicationService.java
│   ├── OrderReceipt.java
│   ├── OrderAccepted.java
│   └── internal/
│       └── OrderPolicy.java
├── catalog/
│   ├── CatalogQuotes.java
│   ├── ProductQuote.java
│   ├── UnknownSkuException.java
│   └── internal/
│       ├── CatalogPricingService.java
│       ├── PriceBook.java
│       └── InMemoryPriceBook.java
└── notifications/
    └── internal/
        └── OrderAcceptedListener.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── orders/OrdersConsumerContractTest.java
├── orders/OrdersCatalogIntegrationTest.java
└── catalog/CatalogProviderContractTest.java
```

Under the common default Spring Modulith model, `orders`, `catalog`, and `notifications` are application modules located in direct subpackages of the root application package. `catalog.internal` and `orders.internal` belong to their owning modules; they are not APIs other modules are permitted to import by default.

If a project customizes module detection, module names, or named interfaces, use the **actual model** discovered by Spring Modulith instead of inferring from folder names.

### 4.1. Spring Boot Application Root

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

## 5. Provider Public API: Without Exposing Implementations

The `catalog` module exposes its interface in the base package:

```java
// src/main/java/com/example/shop/catalog/CatalogQuotes.java
package com.example.shop.catalog;

public interface CatalogQuotes {

    /**
     * @throws IllegalArgumentException when sku/quantity is invalid
     * @throws UnknownSkuException when sku does not exist
     */
    ProductQuote quote(String sku, int quantity);
}
```

Returned DTO in the same public API:

```java
// src/main/java/com/example/shop/catalog/ProductQuote.java
package com.example.shop.catalog;

public record ProductQuote(
    String sku,
    int quantity,
    String currency,
    long unitPriceMinor,
    long totalMinor
) {
}
```

Exceptions are part of the contract:

```java
// src/main/java/com/example/shop/catalog/UnknownSkuException.java
package com.example.shop.catalog;

public class UnknownSkuException extends RuntimeException {

    public UnknownSkuException(String sku) {
        super("Unknown SKU: " + sku);
    }
}
```

**Crucial point:** `ProductQuote` and `UnknownSkuException` live in `catalog`'s public API. If you place them inside `catalog.internal` and use them in `CatalogQuotes.quote(...)`'s method signature, callers will depend on internal types even though the main interface sits in the base package.

A Java `public` class in `catalog.internal` is not automatically treated as a public API of the application module. Spring Modulith's public/internal model and Java visibility are two separate rules.

### 5.1. Do Not Expose JPA Entities

Do not declare:

```java
// ANTI-PATTERN: do not use as a public contract.
public interface CatalogQuotes {
    com.example.shop.catalog.internal.ProductEntity
        quote(String sku, int quantity);
}
```

This snippet intentionally illustrates an anti-pattern and assumes `ProductEntity` is a public class in internal. It forces callers to know about entities, lazy-loading, mappings, and schema changes.

Replace it with `ProductQuote` free of JPA/proxies, while `catalog` handles internal data mapping. Contract DTOs should never push database or HTTP client details onto callers.

## 6. Real Provider Implementation Inside the `catalog` Module

In this educational example, an in-memory `PriceBook` lets provider tests run without a database. It is an internal implementation, **not a production JPA test**.

### 6.1. Internal Port Reading the Price Book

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

Both types are package-private; only classes in package `catalog.internal` can reference them directly. The Java compiler adds one visibility guard, while Spring Modulith guards module access at the architectural level.

### 6.2. Sample Data Adapter

```java
// src/main/java/com/example/shop/catalog/internal/InMemoryPriceBook.java
package com.example.shop.catalog.internal;

import java.util.Map;
import java.util.Optional;
import org.springframework.stereotype.Repository;

@Repository
class InMemoryPriceBook implements PriceBook {

    private final Map<String, UnitPrice> prices = Map.of(
        "SKU-1", new UnitPrice("VND", 120000),
        "SKU-2", new UnitPrice("VND", 99000));

    @Override
    public Optional<UnitPrice> find(String sku) {
        return Optional.ofNullable(prices.get(sku));
    }
}
```

The `Map` here holds hardcoded data; tests need dedicated fixtures when switching to a real repository. Never use an in-memory adapter to conclude that SQL, indexes, migrations, or database transactions work properly.

### 6.3. Implementation Protecting the Contract

```java
// src/main/java/com/example/shop/catalog/internal/CatalogPricingService.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogQuotes;
import com.example.shop.catalog.ProductQuote;
import com.example.shop.catalog.UnknownSkuException;
import org.springframework.stereotype.Service;

@Service
class CatalogPricingService implements CatalogQuotes {

    private final PriceBook priceBook;

    CatalogPricingService(PriceBook priceBook) {
        this.priceBook = priceBook;
    }

    @Override
    public ProductQuote quote(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }

        UnitPrice unit = priceBook.find(sku)
            .orElseThrow(() -> new UnknownSkuException(sku));

        if (unit.amountMinor() <= 0) {
            throw new IllegalStateException(
                "Invalid price book entry");
        }

        long total;
        try {
            total = Math.multiplyExact(
                unit.amountMinor(), quantity);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                "Total amount out of range", ex);
        }

        return new ProductQuote(
            sku, quantity, unit.currency(),
            unit.amountMinor(), total);
    }
}
```

Contract upheld by the implementation:

- Invalid input → `IllegalArgumentException` before lookup.
- Nonexistent SKU → `UnknownSkuException`, never returns `null`.
- Valid input → `ProductQuote` with consistent quantity and currency.
- Total computed via multiplication with overflow checking.
- The `PriceBook` adapter stays internal and can swap to JPA/HTTP without callers knowing.

In a real product, you also need rules for promotional pricing, decimals, taxes, validity windows, and price snapshotting. Those requirements must be added to the API contract when actually committed; never infer them from a demo.

## 7. Caller Knows Only Public Interfaces and DTOs

The `orders` module uses `CatalogQuotes`. It never imports `CatalogPricingService`, `PriceBook`, or `InMemoryPriceBook`.

### 7.1. DTO Returned by the Caller's Use Case

```java
// src/main/java/com/example/shop/orders/OrderReceipt.java
package com.example.shop.orders;

public record OrderReceipt(
    String orderId,
    String currency,
    long totalMinor
) {
}
```

### 7.2. Public Event of the Caller

```java
// src/main/java/com/example/shop/orders/OrderAccepted.java
package com.example.shop.orders;

public record OrderAccepted(
    String orderId,
    String sku,
    int quantity,
    String currency,
    long totalMinor
) {
}
```

`OrderAccepted` is owned by `orders`. The `notifications` module may depend on `orders`'s public event type; `orders` does not need to call notification implementations directly.

### 7.3. Validation Owned by the Caller

```java
// src/main/java/com/example/shop/orders/internal/OrderPolicy.java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;

@Component
public class OrderPolicy {

    public void validate(
            String orderId, String sku, int quantity) {

        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "Order ID must not be blank");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
    }
}
```

The caller owns validation of its own use case inputs, yet it should not recompute prices under a different rule if the provider already commits to `totalMinor`. When a caller recomputes prices incorrectly or ignores currency, the two modules can diverge semantically despite matching types.

### 7.4. Real Service Using the API Contract

```java
// src/main/java/com/example/shop/orders/OrderApplicationService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogQuotes;
import com.example.shop.catalog.ProductQuote;
import com.example.shop.orders.internal.OrderPolicy;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final OrderPolicy policy;
    private final CatalogQuotes catalog;
    private final ApplicationEventPublisher events;

    public OrderApplicationService(
            OrderPolicy policy,
            CatalogQuotes catalog,
            ApplicationEventPublisher events) {
        this.policy = policy;
        this.catalog = catalog;
        this.events = events;
    }

    public OrderReceipt place(
            String orderId, String sku, int quantity) {

        policy.validate(orderId, sku, quantity);

        ProductQuote quote = catalog.quote(sku, quantity);

        if (!sku.equals(quote.sku())
                || quote.quantity() != quantity) {
            throw new IllegalStateException(
                "Catalog quote mismatches the request");
        }

        var accepted = new OrderAccepted(
            orderId, quote.sku(), quote.quantity(),
            quote.currency(), quote.totalMinor());

        events.publishEvent(accepted);

        return new OrderReceipt(
            orderId, quote.currency(), quote.totalMinor());
    }
}
```

Execution flow:

```mermaid
sequenceDiagram
    participant U as Caller of orders
    participant O as OrderApplicationService
    participant P as OrderPolicy
    participant C as CatalogQuotes
    participant E as ApplicationEventPublisher
    U->>O: place(orderId, sku, quantity)
    O->>P: validate(...)
    P-->>O: valid
    O->>C: quote(sku, quantity)
    C-->>O: ProductQuote
    O->>O: verify quote matches request
    O->>E: publish OrderAccepted
    O-->>U: OrderReceipt
```

This is a **minimal ordering model**. It does not persist orders to a database yet, nor reserve inventory or charge payments. Hence `OrderAccepted` in the example indicates the use case accepted the request after quoting; do not assume it means "order paid" or "committed" in a real product.

### 7.5. How Far Can the Caller Trust the Provider?

The service above checks that the quote matches `sku` and `quantity`, without re-checking every invariant (such as `totalMinor` being positive) because the **provider already promised** them. If a caller needs defensive boundaries around untrusted data (external HTTP providers), extra validation can live at the adapter boundary. Design responsibilities clearly: avoid two competing business implementations without a source of truth.

A provider contract test must prove the postconditions callers rely on.

## 8. Dependency Rules: Right API Is Not Enough If Direction Is Wrong

Suppose `orders` is only permitted to depend on `catalog`:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.orders;
```

Then:

- `orders → catalog.CatalogQuotes`: valid per example.
- `orders → catalog.ProductQuote`: valid, DTO belongs to public API.
- `orders → catalog.UnknownSkuException`: valid, exception belongs to public API.
- `orders → catalog.internal.CatalogPricingService`: **invalid**, even though the implementation is declared Java `public`.
- `orders → notifications.internal.OrderAcceptedListener`: **invalid** and risks reverse coupling.
- Any new dependency on `billing`: requires an architectural decision and intentional `allowedDependencies` update.

If the provider wants to expose an API in a subpackage, it can use `@NamedInterface` and scope it like `catalog::pricing`. However, never expose the entire `internal` subpackage solely to make `verify()` pass.

### 8.1. Dependency Graph Differs from Spring Bean Graph

`allowedDependencies` does not:

- instantiate the `CatalogQuotes` bean;
- include `catalog` as a runtime dependency in `STANDALONE`;
- control `@ComponentScan` or `@Import`;
- prove `CatalogPricingService` obeys its contract.

It guards **permitted code relationships**. Runtime composition is governed by `@ApplicationModuleTest`, `BootstrapMode`, bean registration, and test doubles.

## 9. Structural Verification with `ApplicationModules.verify()`

Create a JUnit test in the root package:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesCallerProviderBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check analyzes the application module model and Spring Modulith's supported rules: no depending on other modules' internals, no violating `allowedDependencies`, and no invalid dependency cycles.

A particularly important point: **there is no need to start a full Spring Boot `ApplicationContext`** to verify architecture. This test needs no PostgreSQL, Kafka, or payment gateway.

### A Typical Architectural Mistake

```java
// ANTI-PATTERN in orders module:
import com.example.shop.catalog.internal.CatalogPricingService;
```

If the internal class is Java-public, the import may compile. Yet the application loses the freedom to change `catalog`'s implementation without affecting `orders`. `ApplicationModules.verify()` must serve as the architecture gate catching that error against the declared module model.

**Do not fix it by moving the internal class to the base package or unconditionally widening `allowedDependencies`.** Return to `CatalogQuotes`, the API owned by the provider.

## 10. Provider Contract Test: Proving the Implementation Keeps Its Promise

Now write a test in package `com.example.shop.catalog` to bootstrap the **provider** module. Here we use the real in-memory `PriceBook` to verify `CatalogPricingService`'s contract through the public interface.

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
    CatalogQuotes catalog;

    @Test
    void returnsQuoteWithCorrectBusinessMeaning() {
        ProductQuote quote = catalog.quote("SKU-1", 2);

        assertThat(quote.sku()).isEqualTo("SKU-1");
        assertThat(quote.quantity()).isEqualTo(2);
        assertThat(quote.currency()).isEqualTo("VND");
        assertThat(quote.unitPriceMinor())
            .isEqualTo(120000L);
        assertThat(quote.totalMinor())
            .isEqualTo(240000L);
    }

    @Test
    void rejectsUnknownSkuWithPublicException() {
        assertThatThrownBy(() ->
            catalog.quote("SKU-X", 1))
            .isInstanceOf(UnknownSkuException.class)
            .hasMessageContaining("SKU-X");
    }

    @Test
    void rejectsInvalidInput() {
        assertThatThrownBy(() ->
            catalog.quote("", 1))
            .isInstanceOf(IllegalArgumentException.class);

        assertThatThrownBy(() ->
            catalog.quote("SKU-1", 0))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void neverReturnsNegativeOrNullQuoteForValidSku() {
        ProductQuote quote = catalog.quote("SKU-2", 3);

        assertThat(quote).isNotNull();
        assertThat(quote.unitPriceMinor()).isPositive();
        assertThat(quote.totalMinor()).isPositive();
        assertThat(quote.totalMinor())
            .isEqualTo(
                quote.unitPriceMinor() * quote.quantity());
    }
}
```

**What is proven:**

- `CatalogQuotes` is a bean exposed by the `catalog` module.
- The real `CatalogPricingService` implementation executes quotes.
- Core postconditions do not rely on caller mocks.
- Callers can depend on `UnknownSkuException` rather than `null` for missing SKUs.

**Limitation:** the demo uses `InMemoryPriceBook`, so this test does not prove real databases, SQL queries, JPA mappings, or transactions. When replacing the adapter with JPA, the provider contract test may need appropriate fixtures and a datasource; additionally, a dedicated persistence integration test is needed.

### Why Test Through the Interface Rather Than Injecting the Implementation?

Injecting `CatalogQuotes` verifies the exact **API surface visible to callers**. If the implementation changes its class name or package, the test still retains its purpose. Separate internal tests can inject implementation classes when truly needed, but cannot replace public contract verification.

## 11. Caller Contract Test: Simulating Valid and Error Responses per Spec

The module test in `orders` checks that the caller uses the provider API properly. Under `STANDALONE`, `catalog`'s real implementation is normally absent; mock `CatalogQuotes`.

```java
// src/test/java/com/example/shop/orders/OrdersConsumerContractTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogQuotes;
import com.example.shop.catalog.ProductQuote;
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
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest
class OrdersConsumerContractTest {

    @Autowired
    OrderApplicationService orders;

    @MockitoBean
    CatalogQuotes catalog;

    @Test
    void usesQuoteAndPublishesAcceptedOrder(
            PublishedEvents events) {

        given(catalog.quote("SKU-1", 2))
            .willReturn(new ProductQuote(
                "SKU-1", 2, "VND", 120000, 240000));

        OrderReceipt receipt =
            orders.place("ORD-1", "SKU-1", 2);

        assertThat(receipt.orderId()).isEqualTo("ORD-1");
        assertThat(receipt.currency()).isEqualTo("VND");
        assertThat(receipt.totalMinor()).isEqualTo(240000);

        assertThat(events.ofType(OrderAccepted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-1");
                assertThat(event.sku())
                    .isEqualTo("SKU-1");
                assertThat(event.quantity()).isEqualTo(2);
                assertThat(event.currency()).isEqualTo("VND");
                assertThat(event.totalMinor())
                    .isEqualTo(240000);
            });

        verify(catalog).quote("SKU-1", 2);
    }

    @Test
    void doesNotCallProviderForInvalidQuantity(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.place("ORD-2", "SKU-1", 0))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(catalog);
        assertThat(events.ofType(OrderAccepted.class))
            .isEmpty();
    }

    @Test
    void doesNotPublishWhenProviderRejectsSku(
            PublishedEvents events) {

        given(catalog.quote("SKU-X", 1))
            .willThrow(new UnknownSkuException("SKU-X"));

        assertThatThrownBy(() ->
            orders.place("ORD-3", "SKU-X", 1))
            .isInstanceOf(UnknownSkuException.class);

        assertThat(events.ofType(OrderAccepted.class))
            .isEmpty();
    }

    @Test
    void rejectsInconsistentQuoteInsteadOfPublishing(
            PublishedEvents events) {

        given(catalog.quote("SKU-1", 2))
            .willReturn(new ProductQuote(
                "SKU-OTHER", 2, "VND", 120000, 240000));

        assertThatThrownBy(() ->
            orders.place("ORD-4", "SKU-1", 2))
            .isInstanceOf(IllegalStateException.class);

        assertThat(events.ofType(OrderAccepted.class))
            .isEmpty();
    }
}
```

In this example:

1. Real `OrderApplicationService` and `OrderPolicy` are instantiated in the `orders` module.
2. `@MockitoBean` supplies a test double for the external `CatalogQuotes` collaborator.
3. The test documents **caller assumptions** about a conforming provider.
4. `PublishedEvents` confirms the caller's events were/were not published appropriately.
5. No `PriceBook`/JPA adapter of `catalog` runs in this test path.

**Version note:** `@MockitoBean` is in Spring Framework 6.2 and above, with compatible Spring Boot/Spring Modulith stacks. Older Spring Boot projects may need `@MockBean`; that Boot annotation was deprecated starting in 3.4. Choose the right API for your stack.

### Mocks Cannot Automatically Verify the Provider

If the provider changes `quote(...)` to return `null` for missing SKUs, the Mockito test in `orders` still stubs `UnknownSkuException` and continues passing. **That is why provider contract tests are mandatory for key caller assumptions.**

Do not create a false sense of security by mocking `OrderApplicationService` itself and asserting what the mock returned. That fails to execute the caller logic we need to protect.

## 12. Bilateral Matrix: Same Contract, Different Responsibilities

| Scenario | What Caller Tests Must Prove | What Provider Tests Must Prove |
| --- | --- | --- |
| SKU `SKU-1`, qty `2` | Caller invokes `quote("SKU-1", 2)`, uses total, and publishes `OrderAccepted` accurately | Provider actually returns `currency=VND`, `totalMinor=240000` |
| Missing SKU | Caller publishes no event and propagates/handles `UnknownSkuException` properly | Provider throws `UnknownSkuException` instead of returning `null` |
| Quantity `0` | Caller rejects before calling provider | Provider still validates if the API is called directly |
| Total overflows `long` | Caller does not compute wrong prices itself | Provider explicitly rejects overflow |
| Provider returns mismatched SKU quote | Caller rejects inconsistent state | Provider does not produce mismatched SKU quotes under normal conditions |
| Currency changes | Caller treats currency as contract data, not converting units itself | Provider emits accurate currency/amount per definition |
| Provider switches from in-memory to JPA | Caller stays unchanged because the API contract is stable | Provider/adapter tests verify mappings, SQL, and real fixtures |
| API bumps version/changes DTO | Caller checks assumptions against the new contract | Provider preserves backward compatibility or migration |

**A contract is well protected when both sides have tests**, yet the two tests must not copy the same stub without ever verifying real production behavior. Tie contract examples to the real provider.

## 13. Contract Examples: Establishing a Shared Source of Truth, Avoiding "Imaginary Mocks"

A common problem in large projects is consumers writing mocks from imagination:

```java
given(catalog.quote("SKU-X", 1))
    .willReturn(null); // Caller imagines unknown SKUs return null.
```

Meanwhile, the provider's contract is "throw `UnknownSkuException`." All caller tests end up resting on behavior the provider never produces.

One solution is maintaining **contract examples** reviewed jointly by provider and caller:

| ID | Input | Provider Outcome | Caller Expectation |
| --- | --- | --- | --- |
| `CAT-001` | `SKU-1`, `2` | Quote VND, unit 120000, total 240000 | `OrderReceipt` total 240000, accurate event |
| `CAT-002` | `SKU-X`, `1` | `UnknownSkuException` | Do not publish `OrderAccepted` |
| `CAT-003` | `SKU-1`, `0` | `IllegalArgumentException` | Caller rejects before calling |
| `CAT-004` | Blank SKU | `IllegalArgumentException` | Caller rejects before calling |
| `CAT-005` | Valid SKU, excessive qty | Reject on total overflow | Do not create order with overflowed total |

Shared examples can be expressed via fixtures, parameterized tests, or a shared contract test library **within project scope**. However, do not turn test contracts into a third production module merely to share a few constants; test support placement must respect build and ownership rules.

### 13.1. Provider Owns the Contract, Consumer Expresses Needs

In **consumer-driven contracts (CDC)**, consumers publish the minimal expectations they require, and providers verify them against real implementations. This fits especially well when multiple applications deploy independently over HTTP/message APIs.

In a **single-repository modulith**, compile-time APIs + `ApplicationModules.verify()` block many structural violations. Yet behavioral contracts still require provider assertions; semantic changes might not trigger compile errors. Consumer-driven examples are a complementary technique, not a replacement for architecture tests.

### 13.2. Should You Reuse One Test Class Across Both Modules?

You can use a JUnit 5 test interface/abstract contract test to ensure core assertions execute against the provider implementation. However, avoid letting provider tests run against **the consumer's mock**: that gives zero evidence the real implementation complies.

A simpler strategy is writing clear contract cards and scenario IDs, then writing independent provider and consumer tests from the same table. When a scenario changes, code review checks both sides.

## 14. Expanding Scope: Testing Both Real Caller and Real Provider

When you need to verify Spring wiring and real collaboration between `orders` and `catalog`, use `@ApplicationModuleTest` in `orders` with `BootstrapMode.DIRECT_DEPENDENCIES` when `catalog` is a direct dependency recognized by Spring Modulith.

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
    OrderApplicationService orders;

    @Test
    void callerUsesRealCatalogProvider() {
        OrderReceipt receipt =
            orders.place("ORD-INT-1", "SKU-1", 2);

        assertThat(receipt.totalMinor()).isEqualTo(240000L);
        assertThat(receipt.currency()).isEqualTo("VND");
    }
}
```

**Conditions of this example:** `orders` actually has a direct dependency on `catalog`, the `catalog` module uses the in-memory implementation in the sample code, and no beans or auto-configurations fail. If the production provider uses JPA or an HTTP adapter, the test must set up a database/test server, schema, and fixtures before it is meaningful.

### Bootstrap Mode Differs from Allowed Dependencies

| Mechanism | Controls | Does Not Automatically Guarantee |
| --- | --- | --- |
| `@ApplicationModule(allowedDependencies = "catalog")` | Permission for `orders` **code** to depend on `catalog`'s API | `CatalogQuotes` bean exists in module test |
| `STANDALONE` | Selects target module `orders` for test context | Real `catalog` implementation is loaded |
| `DIRECT_DEPENDENCIES` | Selects `orders` and direct module dependencies | Database/schema/provider service works |
| `ALL_DEPENDENCIES` | Selects direct and transitive dependencies | Every independent module is loaded |
| `@MockitoBean CatalogQuotes` | Adds/replaces mock collaborator in test context | Real provider works properly |
| `ApplicationModules.verify()` | Checks boundaries/module dependencies | Business behavior, SQL, and transactions are right |

**Do not switch every test to `ALL_DEPENDENCIES` just to "stop missing beans."** Use test doubles when checking caller logic; expand mode when genuinely exercising the provider.

## 15. When an API Changes: Classify Before Editing Code

Some changes trigger compiler errors; others are more dangerous because the compiler stays silent.

| Change on Provider | Risk Category | Detection Technique |
| --- | --- | --- |
| Rename `CatalogQuotes` or `quote` method | Source/binary compatibility | Compile, dependent module tests |
| Change return type `ProductQuote` to `String` | Source compatibility | Compile and contract tests |
| Move `ProductQuote` into `catalog.internal` | Module boundary | `ApplicationModules.verify()` |
| Return `null` instead of `UnknownSkuException` | Behavioral breaking change | Provider contract + consumer expectation tests |
| Change `totalMinor` to another unit while keeping `long` | Semantic breaking change | Concrete contract values, currency/unit assertions |
| Remove `currency` field | API/data contract | Compile, serialization/DTO tests |
| Add optional field on wire JSON | Potentially compatible | Consumer compatibility tests |
| Use `double` instead of `long` for money | Precision/semantics | Provider boundary/rounding tests |
| Switch in-memory provider to JPA | Adapter/runtime | JPA integration, migrations/fixtures |
| Add remote call inside `quote` | Latency/timeout/failure modes | Adapter tests, timeout contracts |
| Add payment-charging side effect inside `quote` | Violates API responsibility | Negative contract/integration review |
| Change behavior under concurrent updates | Consistency/temporal contract | Concurrency/integration tests |

If a change is breaking, pick one strategy: release a new API/DTO version; maintain a compatible overload during migration; update caller and provider in the same tested change set; or extract a new interface with clear ownership.

**Never loosen `allowedDependencies` or expose internals solely to make compilation/tests pass** when the change violates module responsibilities.

## 16. API Contracts Include Errors and Distinguishing Business vs. Infrastructure Failures

Callers need to understand which cases are **business outcomes** and which are **technical failures**.

Example:

| Situation | Proposed Contract | What Can the Caller Do? |
| --- | --- | --- |
| SKU does not exist | `UnknownSkuException` | Return business error / reject order |
| Quantity is `0` | `IllegalArgumentException` | Reject input early in use case |
| Invalid price in PriceBook | `IllegalStateException` | Report system error, do not create order |
| DB timeout | Appropriate technical exception with clear policy | Retry/circuit breaker depending on context |
| Network provider 5xx | Adapter maps per designed contract | Do not assume SKU does not exist |
| Price changes between quote and commit | Business consistency policy | Requote, reserve, or snapshot price |
| Concurrent orders for same SKU | Does not imply inventory is reserved | Needs dedicated reservation/transaction contract |

Do not turn every exception into `UnknownSkuException` just to make caller handling convenient; database failures could be misinterpreted as "product missing." Conversely, never let the provider return `null` for every failure and force callers to guess semantics.

### 16.1. Java Exceptions Are Also a Form of Public API

When callers catch `UnknownSkuException`, that class must belong to `catalog`'s public API or exposed named interface. If the exception lives in `catalog.internal`, callers are forced to import an internal type to follow the error contract.

An alternative is returning typed results (sealed interfaces, result types) instead of exceptions. Whichever style is chosen, agree on and verify the outcomes callers may rely upon.

## 17. Contracts for Idempotency, Retries, and Time

An in-JVM API may look like a pure method call while actually touching databases, locks, or remote services. Commitments must state:

1. **Idempotency:** does calling twice with identical inputs produce two side effects?
2. **Consistency:** what point-in-time snapshot does returned data represent?
3. **Timeout:** can callers block indefinitely; who sets the timeout?
4. **Retries:** which exceptions are retryable, and do retries create duplicate effects?
5. **Concurrency:** are there races when two requests touch the same entity/stock?
6. **Transactions:** must caller and provider share a transaction, or communicate via events/sagas?
7. **Caching:** how long is data cached, and are stale reads acceptable?

For `CatalogQuotes.quote(...)` in our example, the contract is solely **computing a quote**, not reserving stock. If the business requires locking prices/stock until payment completes, design an API with an expiration/reservation ID and transaction semantics rather than letting callers silently assume prices are "locked."

**Mock providers are usually too idealized:** they do not automatically simulate latency, transaction rollbacks, or connection failures. That is why provider adapter/integration tests must examine real failure modes whenever an API performs I/O.

## 18. Data Ownership: Callers Must Not Borrow Repositories to Bypass APIs

An anti-pattern in moduliths:

```java
// ANTI-PATTERN in orders:
import com.example.shop.catalog.internal.CatalogJpaRepository;

class BadOrderService {
    // Directly read/write catalog's internal persistence model.
}
```

This shortcut may feel "fast" yet breaks boundaries: `orders` becomes tightly coupled to `catalog`'s JPA entities, repositories, schemas, transactions, and rules.

Expose an API like `CatalogQuotes` or a specific owner use case instead of exposing repositories.

### 18.1. String SQL Can Also Violate Ownership

A snippet like:

```java
// ANTI-PATTERN: creates no direct Java dependency on catalog.
jdbcTemplate.update(
    "UPDATE catalog_products SET stock = stock - 1 WHERE sku = ?",
    sku);
```

is not necessarily detected by `ApplicationModules.verify()` because a SQL string is not a Java type dependency on the `catalog` package. Data ownership needs extra protection via query reviews, database/schema permissions, integration tests, and custom architectural rules if used by the project.

### 18.2. When the Provider Switches from In-Memory to JPA

A provider test must verify real queries instead of mocking repositories and declaring persistence sound.

PostgreSQL Testcontainers setup skeleton inside the `catalog` module:

```java
// src/test/java/com/example/shop/catalog/CatalogDatabaseContractTest.java
package com.example.shop.catalog;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class CatalogDatabaseContractTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void quoteUsesRealCatalogPersistence() {
        // Prepare ProductEntity/fixtures in catalog.
        // Call the real CatalogQuotes implementation.
        // Assert prices/currency/UnknownSkuException
        // and transaction constraints per contract.
    }
}
```

This is a **configuration skeleton**, not yet a complete integration test: it needs Spring Data/JPA, entities/repositories, drivers, migrations/schemas, fixtures, Docker, and real assertions. In a project having both `InMemoryPriceBook` and `JpaPriceBook`, only one `PriceBook` implementation must be selected cleanly via profiles/conditions; otherwise you may hit `NoUniqueBeanDefinitionException`.

A test intended to verify PostgreSQL that still invokes `InMemoryPriceBook` is a classic example of *a context with a DB whose behavioral path never touches the DB*.

## 19. Synchronous APIs and Event Contracts: Two Different Dependency Types

The call `orders → catalog.CatalogQuotes` is a **synchronous API**: the caller waits for a result to proceed. When `OrderApplicationService` publishes `OrderAccepted`, receiving modules can react via events:

```java
// Example listener in the notifications module:
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderAccepted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderAcceptedListener {

    @ApplicationModuleListener
    void on(OrderAccepted event) {
        // Generate notification; add real port and logic in production.
    }
}
```

The code dependency here is `notifications → orders` because the listener imports the public event type. The `orders` module does not have to depend directly on `notifications`.

Two distinct kinds of contract tests are required:

| Synchronous API | Event API |
| --- | --- |
| Preconditions/return DTOs/exceptions | Publication conditions, payload, name/version if externalized |
| Caller invokes and receives result | Consumers may receive events asynchronously |
| Call transaction/timeouts | Transaction phase, retries, duplicate delivery |
| Provider tests real implementation | Source tests `PublishedEvents`, listener tests, and broker tests |
| API source-level compile compatibility | Event schema/consumer compatibility if out-of-JVM |

`PublishedEvents` confirms the event was published in a module test. It does **not** prove `notifications`'s `@ApplicationModuleListener` finished processing, nor does it guarantee Kafka sent/received the message. For async listeners, check completion conditions with timeouts using appropriate utilities like `Scenario` in Spring Modulith Test when supported by your version.

If event externalization uses schemas/versions, add mapper/serialization contract tests alongside Java module boundary verification.

## 20. Using Bidirectional Contract Tests to Prevent Drift Over Time

A safe API change workflow:

```mermaid
flowchart TD
    A["Propose change to CatalogQuotes"] --> B["Compare contract card and caller assumptions"]
    B --> C{"Breaking change?"}
    C -->|No| D["Update provider and tests"]
    C -->|Yes| E["Design version/migration or new contract"]
    D --> F["Run provider contract tests"]
    E --> F
    F --> G["Run caller module tests"]
    G --> H["ApplicationModules.verify()"]
    H --> I["Adapter/integration tests if relevant"]
    I --> J["CI gate + API owner review"]
```

If there are multiple callers, the provider owner must review documented consumer assumptions. Never accept an exception/type change solely because updated provider tests are green; unmigrated callers may still break.

### Three Common Drift Signals

- **Provider drift:** implementation changes behavior while caller mocks stay outdated.
- **Consumer drift:** caller begins relying on fields/behaviors the provider never promised.
- **Infrastructure drift:** provider contract logic passes on fakes, yet new JPA/HTTP adapters fail at runtime.

To stop all three, test at the **provider side, caller side, and real adapters**; add an architecture gate to protect dependency paths.

## 21. When Is Consumer-Driven Contract Testing Needed Outside Modulith?

Not every communication inside a modulith needs HTTP contract testing tools like Pact. When two modules share a JVM and repository, a Java public interface plus architecture verification can be a sensible starting point.

**Consumer-driven contract (CDC)** techniques are especially useful when:

- Providers and callers deploy independently (microservices or standalone plugins).
- Communication crosses HTTP, gRPC, Kafka, or message schemas rather than direct Java interfaces.
- Consumers use only a slice of a large API and need publishers to verify specific expectations.
- Multiple producer/consumer versions coexist.
- Compatibility must be verified prior to rolling out API changes.

However, CDC has limits too: if tests only check DTO shapes and skip semantics, a provider can still send wrong currency units. Capture business outcomes and negative cases in the contract.

In this lesson, **the direct contract between `orders` and `catalog` is a Java module API**. Contract examples and two module test suites already produce strong evidence without needing a new contract broker service.

## 22. Observing Context Beans and Separating Errors by Layer

If `OrdersConsumerContractTest` in `STANDALONE` lacks the `CatalogQuotes` bean, the error may be:

```text
UnsatisfiedDependencyException:
  No qualifying bean of type
  'com.example.shop.catalog.CatalogQuotes' available
```

This does not prove `orders` depends on `catalog` improperly in architecture. It usually means **the module test did not load provider implementations** and no test double was provided.

If `CatalogProviderContractTest` lacks the `CatalogQuotes` bean, the causes are different:

- `CatalogPricingService` is not recognized as a component.
- `@Profile`/`@ConditionalOnProperty` prevented bean creation.
- The service has a missing dependency inside `catalog`.
- Multiple `CatalogQuotes` implementations cause ambiguity.
- The test class is in the wrong package or custom module detection differs from expectations.

### 22.1. Inspecting Beans by API Type

Inside a bootstrapped test:

```java
// Inside a test class with ApplicationContext context injected.
String[] candidates =
    context.getBeanNamesForType(CatalogQuotes.class);

assertThat(candidates).hasSize(1);
```

To confirm an instance is a Mockito mock in a consumer test:

```java
// Inside a consumer @ApplicationModuleTest.
assertThat(
    org.mockito.Mockito.mockingDetails(
        context.getBean(CatalogQuotes.class))
        .isMock())
    .isTrue();
```

Conversely, a provider test must not mock `CatalogQuotes` and claim it verified the real implementation. Contract protection requires running the right bean.

### 22.2. Error Classification Table

| Symptom | Likely Layer | Action Required |
| --- | --- | --- |
| `verify()` reports `catalog.internal` import | Architecture | Switch to public API; do not casually expose internal |
| `verify()` reports cycle | Architecture | Redesign dependency direction |
| `NoSuchBeanDefinitionException` in `STANDALONE` consumer | Context bootstrap | Mock/fake API or choose integration mode |
| Provider test reports wrong total | Behavioral contract | Fix provider rules and align caller assumptions |
| Caller test fails on `UnknownSkuException` | Caller contract | Check branch/negative event behavior |
| JPA adapter fails migration | Data integration | Check schemas/fixtures/transactions |
| Kafka listener does not run | Event integration | Check scope, profiles, commits, async |
| API still compiles yet currency unit changed | Semantic contract | Add/fix value assertions, version/migration |
| Test passes alone yet fails in full suite | State/cache/fixtures | Reset fakes, DB state, async completion |

**Never fix an error at one layer by weakening another layer.** Loosening `allowedDependencies` does not create a datasource. Adding a Mockito mock does not fix an internal import. Booting the full context does not prove API semantics.

## 23. Designing Risk-Based CI Quality Gates

A verification strategy for `SPRING_MODULITH_VERIFICATION_TESTING` can divide gates as follows:

| Gate | Example | Protects |
| --- | --- | --- |
| **Compile/unit** | Java compile, policy unit tests | Visibility, pure algorithms |
| **Architecture** | `ApplicationModules.of(ShopApplication.class).verify()` | Public/internal, allowed dependencies, cycles |
| **Provider contract** | `CatalogProviderContractTest` | Preconditions/postconditions/exceptions/DTOs |
| **Consumer contract** | `OrdersConsumerContractTest` | Caller assumptions and business outcomes |
| **Selected module integration** | `OrdersCatalogIntegrationTest` | Real caller and provider in same context |
| **Persistence/adapter** | JPA/Testcontainers or HTTP stubs | Mappings, SQL, timeouts, transactions |
| **Event contract** | `PublishedEvents` and listener tests | Publication conditions and consumption |
| **Messaging/serialization** | Kafka/JSON schema tests | Topics, event versions, payloads |
| **Selected end-to-end** | Critical order flow | Collaboration along high-risk paths |

Layers can be split across pull request, integration, and pre-release pipelines based on resources. What matters is that **every critical contract has a mandatory check before changes ship**.

### What Evidence Should an API-Changing PR Require?

Before merging a change to `CatalogQuotes`:

- [ ] The `catalog` owner identified API impact and consumers.
- [ ] Signature/DTO/exception changes are classified as compatible or breaking.
- [ ] If breaking, a migration/versioning plan or coordinated caller update exists.
- [ ] Provider contract tests prove new behavior with the real implementation.
- [ ] Consumer module tests protect assumptions and negative cases.
- [ ] `ApplicationModules.verify()` runs to block internal imports and bad allowed dependencies.
- [ ] If JPA/HTTP adapters changed, integration tests run against real adapters.
- [ ] Currency, price units, overflow, and technical failures have explicit assertions.
- [ ] Events published/not published per API outcomes are verified.
- [ ] If out-of-JVM consumers exist, serialization/schema compatibility was evaluated.
- [ ] Full-app `@SpringBootTest` was not added merely to paper over missing beans in module tests.
- [ ] Components the test claims to verify were not mocked away.

## 24. Case Study Exercise: Provider Changes Yet Caller Tests Stay Green

**Context.** Initially, `CatalogQuotes.quote("SKU-X", 1)` threw `UnknownSkuException`. The provider refactors to return `null` for missing SKUs, while `OrdersConsumerContractTest` still has:

```java
given(catalog.quote("SKU-X", 1))
    .willThrow(new UnknownSkuException("SKU-X"));
```

### Questions

1. Why can the caller test still pass?
2. Which test must turn red to block the incompatible provider change?
3. If left unfixed, what runtime risk faces the caller?
4. Should `catalog`'s contract immediately switch to "return null" and update every caller?
5. If multiple consumers already rely on the old exception, what migration paths exist?

### Solution Outline

1. Mockito uses stubbing declared by the caller; it never runs `CatalogPricingService`.
2. `CatalogProviderContractTest` must assert the exception on missing SKUs and fail when the provider returns `null`.
3. `OrderApplicationService` can throw `NullPointerException` when calling `quote.sku()`, or publish bad events if `null` handling is undefined.
4. Do not alter the contract solely to make new provider tests pass; obtain an owner decision and assess every consumer.
5. Keep exception semantics, introduce a separate API such as `Optional<ProductQuote> findQuote(...)` if newly required, or perform verified versioning/migration across all callers.

**Conclusion:** API consistency must be verified **at both ends**. Consumer tests alone cannot verify providers; provider tests cannot foresee every decision callers make with the response.

## 25. Practice Exercise: Using an API Contract When Adding a New Module

Suppose a new `promotions` module needs `catalog` to compute promotional pricing.

### Step 1 — Identify What Is Needed

Does `promotions` need `ProductQuote`, or the whole `CatalogPricingService`? Usually it should only use `CatalogQuotes` or a smaller contract exposed by `catalog`, never importing `catalog.internal`.

### Step 2 — Define Dependency Rules

If `promotions` is allowed to depend on `catalog`, declare it in `promotions`'s metadata or per project architecture rules. Verify the graph does not create a `catalog → promotions → catalog` cycle.

### Step 3 — Document Consumer Assumptions

For instance, promotions requires:

- Quotes include explicit currency.
- Totals are non-negative and do not overflow.
- Missing SKUs are signaled via contract errors.
- Do not assume prices remain locked until checkout.

### Step 4 — Write Two-Sided Tests

- Provider `catalog`: test quote postconditions using the real implementation.
- Caller `promotions`: mock/fake `CatalogQuotes` and assert discount logic.
- Selected integration: test both modules together when a cross-module formula carries high risk.
- Architecture: `ApplicationModules.verify()` to block internal imports and cycles.

### Step 5 — Record Review Checklist

If adding a `discountEligible` field to `ProductQuote`, ask: is that truly `catalog`'s responsibility or does it belong to `promotions`? A good API contract also guards **ownership boundaries of business knowledge**.

## 26. Self-Check Questions

1. How does a contract between caller and provider differ from a Java interface containing only method signatures?
2. Why can a consumer test using Mockito stay green after the production provider changed behavior?
3. Who owns `CatalogQuotes`, `ProductQuote`, and `UnknownSkuException` in the example?
4. Is a public class in `catalog.internal` automatically an API `orders` is allowed to use?
5. Does `allowedDependencies = "catalog"` automatically create a `CatalogQuotes` bean in `STANDALONE`?
6. Should an `@ApplicationModuleTest` of `catalog` inject `CatalogQuotes` or mock the whole API when targeting provider contracts?
7. Why does testing the provider with `InMemoryPriceBook` not prove the JPA SQL adapter works?
8. Which collaborator must `@ApplicationModuleTest(STANDALONE)` of `orders` mock in the example?
9. What kind of change is a provider returning `null` instead of `UnknownSkuException`?
10. Can changing `totalMinor` from dong to another unit while keeping `long` be caught by the compiler?
11. Why should a public API not return an internal `CatalogJpaEntity`?
12. When is `DIRECT_DEPENDENCIES` more meaningful than mocking `CatalogQuotes`?
13. Does `PublishedEvents` automatically prove `notifications` handled the event or Kafka sent a message?
14. If a caller needs prices locked for 30 minutes, can it infer that from the current `quote(...)`?
15. Is SQL string manipulation writing directly to a `catalog` table from `orders` guaranteed to be caught by `verify()`?
16. Why does `@Lazy` not architecturally resolve dependency cycles?
17. Changing exception semantics while keeping the signature requires which test layers?
18. How do you avoid having two modules both own a total-calculation formula?
19. When caller and provider deploy independently over HTTP, what extra value does consumer-driven contract testing provide?
20. Pick the four most important gates to block public/internal violations, provider drift, caller regressions, and JPA integration failures.

**Suggested answers:** (1) contracts also include pre/postconditions, errors, units, ownership, and semantics; (2) mocks run only stubbed behavior; (3) the `catalog` module; (4) no; (5) no; (6) inject the API and run the real implementation; (7) DB/schemas/transactions were never exercised; (8) `CatalogQuotes`; (9) breaking behavioral change; (10) no; (11) leaks schema/internal types; (12) when verifying real wiring and collaboration; (13) no, that tests publication; (14) no, a reservation/price-lock contract is required; (15) not guaranteed, SQL strings are not Java type dependencies; (16) only changes injection timing without removing code relationships; (17) provider contract and caller expectation/integration tests; (18) designate `catalog` as pricing owner and have callers consume `ProductQuote`; (19) verifies consumer expectations with providers across boundaries/schemas during independent rollouts; (20) `ApplicationModules.verify()`, provider contract tests, consumer module tests, and JPA integration tests.

## 27. Checklist for Designing a New API Between Two Modules

- [ ] **Owner/provider module** and permitted callers are identified.
- [ ] Public APIs/types/DTOs/exceptions sit in the base package or intentionally exposed named interfaces.
- [ ] Implementations, repositories, and HTTP/JPA adapters do not leak through signatures.
- [ ] `allowedDependencies` reflects valid code dependency direction with no cycles.
- [ ] Preconditions, postconditions, nullability, errors, and data units are explicit.
- [ ] Extra idempotency, transactions, or latency guarantees are not assumed unless promised by the provider.
- [ ] A contract scenario table exists covering positive **and negative** cases.
- [ ] Provider contract tests run real implementations and assert observable outcomes.
- [ ] Caller module tests keep real caller logic and accurately mock/fake provider contracts.
- [ ] At least one joint integration test exists if real collaboration carries high risk.
- [ ] Database/HTTP/messaging adapters are tested at appropriate levels whenever real I/O exists.
- [ ] Events published/suppressed per API outcomes are verified, with dedicated listener tests if needed.
- [ ] API changes are reviewed for source compatibility **and** semantic compatibility.
- [ ] `ApplicationModules.verify()` runs mandatorily in CI.
- [ ] Boundaries are not loosened and test contexts are not expanded arbitrarily just to clear errors.

## 28. Conclusion: Contracts Must Be Guarded at Both Calling and Responding Ends

A Java interface lets two modules' code **talk**; a solid API contract lets them **understand each other accurately** while evolving independently.

Remember four layers:

1. **Who may call whom?** — `ApplicationModules.verify()`, public/internal APIs, and `allowedDependencies`.
2. **What does the provider promise?** — provider contract tests running real implementations, verifying results, errors, and invariants.
3. **What does the caller rely on?** — caller `@ApplicationModuleTest`, semantically faithful mocks/fakes, business assertions, and events.
4. **Do integration paths actually work?** — selected cross-module tests, JPA/database, HTTP/messaging, and transaction tests.

**Remember:** never mistake **caller-side mocks** for proof that the provider kept its contract, and never mistake a **green architecture test** for proof of correct runtime behavior. In `SPRING_MODULITH_VERIFICATION_TESTING`, guarding API contracts between calling and called modules means placing **boundary verification**, **two-sided tests**, and **integration gates** into CI so a small change cannot silently break a module's consumers.
