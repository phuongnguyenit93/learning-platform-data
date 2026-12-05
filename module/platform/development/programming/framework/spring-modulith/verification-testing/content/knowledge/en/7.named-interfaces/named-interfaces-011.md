# Contract testing for named interfaces

A Spring Modulith **named interface** defines the group of Java types exposed by an application module to other modules. However, adding `@NamedInterface` only answers the question **"which types belong to the module API?"**; it does not prove the API is used properly or executes its promised behavior.

Therefore, **contract testing a named interface** requires combining at least two perspectives:

1. **Architectural contract:** the providing module exposes the right package/types, while consuming modules depend only on permitted API parts and never touch internal classes.
2. **Behavioral contract:** API calls satisfy the input, output, state, error, transaction, and event rules that consuming modules rely on.

This lesson belongs to the **Named interfaces** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The focus is architectural verification via `ApplicationModules.verify()`, practicing `@ApplicationModuleTest`, event testing, database and integration tests, and integrating checks into a **CI quality gate** to block invalid dependencies and regressions.

> **Important distinction:** `ApplicationModules.verify()` is not a tool that automatically executes consumer contract tests. It verifies **dependency structure**. Expectations like "what is returned when a SKU is missing", "which event is published", or "does the transaction roll back" require dedicated behavioral tests.

## 1. What does a named interface contract include?

Consider the `catalog` module exposing a price lookup contract to the `checkout` module. Its architectural name is `catalog::pricing`, and the Java package containing the contract is `com.acme.shop.catalog.pricing`.

A complete contract should answer these questions:

| Aspect | Rule to specify | How to verify |
| --- | --- | --- |
| **Exposed surface** | Package `catalog.pricing` belongs to named interface `pricing` | `@NamedInterface`, `ApplicationModules.verify()`, review |
| **Consumer scope** | `checkout` depends only on `catalog::pricing` | `allowedDependencies`, architecture tests |
| **Java signature** | `findBySku(String)` returns `Optional<PriceQuote>` | Compilation, signature/API compatibility tests |
| **Valid values** | Existing SKU returns quote with defined amount and currency | Producer/module tests |
| **Missing case** | Non-existent SKU returns `Optional.empty()` | Producer tests and consumer tests |
| **Invalid input** | Null/blank SKU is rejected explicitly | Error handling, validation tests |
| **Data consistency** | DTO accurately reflects price in the data store | Database/integration tests |
| **Change compatibility** | Does not break consuming modules when refactoring implementation | Compilation, contract tests, and CI |
| **Events (if any)** | Payload, emission timing, and event consumers are defined | Event tests, module/integration tests |

A named interface may contain only DTOs or event types without necessarily containing a Java `interface` or facade. When an API has synchronous behavior, documenting method semantics is mandatory; when an API exposes only events, document event meaning and lifecycle.

## 2. Illustrative context: `catalog::pricing` and `checkout`

Suppose the application has a `@SpringBootApplication` class named `ShopApplication` in `com.acme.shop`. By default module detection conventions, the two subpackages `catalog` and `checkout` are two application modules.

```text
com.acme.shop
├── ShopApplication.java
├── catalog/
│   ├── pricing/
│   │   ├── package-info.java        ← @NamedInterface("pricing")
│   │   ├── PriceCatalog.java        ← synchronous contract
│   │   └── PriceQuote.java          ← public DTO
│   ├── events/
│   │   ├── package-info.java        ← @NamedInterface("events"), extension example
│   │   └── PriceChanged.java
│   └── internal/
│       ├── InMemoryPriceCatalog.java
│       └── ...                      ← can be replaced with JPA/repository
├── checkout/
│   ├── package-info.java            ← allowedDependencies = "catalog::pricing"
│   └── CheckoutPricingService.java
└── billing/
    └── package-info.java            ← uses only catalog::events, if needed
```

In a **closed application module**, the `catalog.internal` subpackage is not automatically exposed API even if classes inside have the `public` modifier. The contract lives in `catalog.pricing` so consumers do not need to know how `catalog` stores or calculates prices.

```mermaid
flowchart LR
    subgraph CAT["catalog: providing module"]
        API["pricing: PriceCatalog + PriceQuote"]
        EVT["events: PriceChanged"]
        IMPL["internal: InMemoryPriceCatalog / repository"]
        IMPL -->|"implements"| API
    end
    subgraph CO["checkout: consuming module"]
        USE["CheckoutPricingService"]
    end
    subgraph BI["billing: event-consuming module"]
        LISTENER["PriceChanged listener"]
    end
    USE -->|"catalog::pricing"| API
    LISTENER -->|"catalog::events"| EVT
    USE -.->|"not allowed to depend on"| IMPL
```

The **testing goal** is keeping the valid arrows as shown while verifying the actual results returned by `PriceCatalog`.

## 3. Exposing the contract in the right package

File `src/main/java/com/acme/shop/catalog/pricing/package-info.java`:

```java
/**
 * Price quote lookup contract for other application modules.
 *
 * <p>Missing SKU: Optional.empty().
 * Null or blank SKU: IllegalArgumentException.
 * Prices are expressed in VND and are non-negative.
 * Entities, repositories, and pricing algorithms belong to catalog.internal.
 */
@org.springframework.modulith.NamedInterface("pricing")
package com.acme.shop.catalog.pricing;
```

Exposed types:

```java
// src/main/java/com/acme/shop/catalog/pricing/PriceQuote.java
package com.acme.shop.catalog.pricing;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record PriceQuote(
        String sku,
        BigDecimal amount,
        Currency currency
) {
    public PriceQuote {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (sku.isBlank() || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid price quote");
        }
    }
}
```

```java
// src/main/java/com/acme/shop/catalog/pricing/PriceCatalog.java
package com.acme.shop.catalog.pricing;

import java.util.Optional;

/** Read-only API; does not expose catalog repositories or entities. */
public interface PriceCatalog {

    /**
     * @return quote if SKU exists, Optional.empty() otherwise
     * @throws IllegalArgumentException if sku is null or blank
     */
    Optional<PriceQuote> findBySku(String sku);
}
```

Here, **`PriceCatalog` and `PriceQuote` both belong to `catalog::pricing`**. A public Java interface is insufficient if parameter or return types needed by consumers reside in `catalog.internal`.

A small implementation testable without a database:

```java
// src/main/java/com/acme/shop/catalog/internal/InMemoryPriceCatalog.java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.pricing.PriceCatalog;
import com.acme.shop.catalog.pricing.PriceQuote;
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Map;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
class InMemoryPriceCatalog implements PriceCatalog {

    private static final Map<String, BigDecimal> PRICES = Map.of(
            "SKU-101", new BigDecimal("159000"),
            "SKU-202", new BigDecimal("249000")
    );

    @Override
    public Optional<PriceQuote> findBySku(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }

        return Optional.ofNullable(PRICES.get(sku))
                .map(amount -> new PriceQuote(
                        sku, amount, Currency.getInstance("VND")
                ));
    }
}
```

This example uses fixed data to stay focused on the contract; in a real project the implementation can be swapped for JPA, JDBC, or an external service **without changing the public contract** as long as semantics are preserved. `@NamedInterface` **does not create beans**; beans are registered through Spring mechanisms like `@Service`.

## 4. Consumer side: restrict dependencies and state assumptions

File `src/main/java/com/acme/shop/checkout/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::pricing"
)
package com.acme.shop.checkout;
```

This configuration expresses two distinct points: `catalog` **exposes** `pricing`, while `checkout` **may only depend on** that part of `catalog`'s API per the allowlist.

Consuming code:

```java
// src/main/java/com/acme/shop/checkout/CheckoutPricingService.java
package com.acme.shop.checkout;

import com.acme.shop.catalog.pricing.PriceCatalog;
import com.acme.shop.catalog.pricing.PriceQuote;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class CheckoutPricingService {

    private final PriceCatalog prices;

    public CheckoutPricingService(PriceCatalog prices) {
        this.prices = prices;
    }

    /** This example assumes all quotes use VND. */
    public BigDecimal totalFor(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        PriceQuote quote = prices.findBySku(sku)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Unknown SKU: " + sku
                ));

        return quote.amount().multiply(BigDecimal.valueOf(quantity));
    }
}
```

`CheckoutPricingService` imports only `PriceCatalog` and `PriceQuote`, never implementations or repositories. The example assumes a single currency (`VND`); multi-currency systems must return value objects carrying currency units and handle conversion/rounding explicitly rather than silently adding mismatched currencies.

**A contract is more than a signature:** if `catalog` unilaterally switches from `VND` to `USD`, or from tax-inclusive to pre-tax prices while still returning `BigDecimal`, Java compiles and `verify()` still PASSES, yet `checkout` calculates wrong totals under its original assumption.

## 5. Test layer 1 — Architecture with `ApplicationModules.verify()`

Before testing data, verify that inter-module relationships are valid. Create the test:

```java
// src/test/java/com/acme/shop/ModulithArchitectureTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleDependenciesStayWithinPublishedContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test covers **the entire application module model** discovered from the startup class, not just `catalog` and `checkout`. Key rules Spring Modulith can verify include:

- Consuming modules do not reference internal types in unexposed subpackages of **closed modules**.
- When `allowedDependencies` is specified, dependencies do not exceed the listed modules/named interfaces.
- Dependency relationships between application modules do not form cycles forbidden by verification rules.

### Matrix of positive and negative scenarios

| Code or config after change | `verify()` expectation | Reason |
| --- | --- | --- |
| `checkout` uses `catalog.pricing.PriceCatalog` | **PASS** if remaining modules are also valid | Matches `catalog::pricing` |
| `checkout` uses `catalog.internal.InMemoryPriceCatalog` | **FAIL** if type is public and actually referenced | Accessing unexposed implementation |
| `checkout` uses an exposed `catalog::events` | **FAIL** under current permissions | `checkout` is only allowed `catalog::pricing` |
| Remove `@NamedInterface("pricing")` while `checkout` still uses DTO/API | **FAIL** | Subpackage is no longer part of exposed API |
| Change annotation to `@NamedInterface("prices")` while keeping `allowedDependencies = "catalog::pricing"` | **FAIL** | Permission name mismatches named interface name |
| Change logic to return wrong price while keeping signature/dependencies | May **PASS** | Behavioral contracts are not `verify()`'s responsibility |
| Add a public repository to `catalog.pricing` | May **PASS** | Over-exposing may pass configuration checks yet be bad design |

**Controlled practice:** introduce one error at a time, run the test, observe the violation type, then restore clean code. For internal access errors, a package-private type may be rejected by Java at compile time; use a simulated `public` type in `catalog.internal` to isolate the architectural check. Adding an unused `import` alone may not create an actual dependency in compiled bytecode; use the type temporarily in a field, method parameter, or call.

`verify()` is a **structural** check, not a behavioral contract test. Specifically, it does not know what `PriceQuote.amount()` should equal, whether prices include tax, or what `Optional.empty()` means in business terms.

## 6. Test layer 2 — Producer contract test with `@ApplicationModuleTest`

The **producer** is the `catalog` module: it owns the implementation and must guarantee results match the exposed contract. A module test can inject the **public API type itself** and assert key scenarios.

```java
// src/test/java/com/acme/shop/catalog/PricingContractTest.java
package com.acme.shop.catalog;

import com.acme.shop.catalog.pricing.PriceCatalog;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
class PricingContractTest {

    @Autowired
    PriceCatalog prices;

    @Test
    void existingSkuReturnsExpectedQuote() {
        var quote = prices.findBySku("SKU-101").orElseThrow();

        assertThat(quote.sku()).isEqualTo("SKU-101");
        assertThat(quote.amount()).isEqualByComparingTo("159000");
        assertThat(quote.currency().getCurrencyCode()).isEqualTo("VND");
    }

    @Test
    void missingSkuReturnsEmptyOptional() {
        assertThat(prices.findBySku("UNKNOWN")).isEmpty();
    }

    @Test
    void blankSkuIsRejected() {
        assertThatThrownBy(() -> prices.findBySku("  "))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void nullSkuIsRejected() {
        assertThatThrownBy(() -> prices.findBySku(null))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
```

`@ApplicationModuleTest` initializes the appropriate application module scope and tests module beans within a Spring test context. To run the example, the project needs the Spring Modulith test starter (or equivalent dependencies), JUnit, AssertJ, and a configured startup class. If the implementation relies on a database or infrastructure beans, provide matching test/datasource configuration.

The cases above verify the **input and output contract**:

| Given (input) | When | Then (guarantee) |
| --- | --- | --- |
| SKU `SKU-101` has a price | `findBySku("SKU-101")` | Returns `PriceQuote`, amount `159000`, currency `VND` |
| SKU missing from catalog | `findBySku("UNKNOWN")` | Returns `Optional.empty()` |
| Blank SKU | `findBySku("  ")` | Throws `IllegalArgumentException` |
| `null` SKU | `findBySku(null)` | Throws `IllegalArgumentException` |

When replacing the implementation from in-memory to JPA, **keep the producer contract test suite** and supply appropriate test data. What matters is that both implementations satisfy the same guarantees consumers depend on.

### Avoid testing "implementation specifics"

A test asserting exact SQL statements, repository names, or internal adapter classes is a poor contract gauge. Those details can change while `catalog::pricing` keeps identical behavior.

Conversely, asserting `Optional.empty()`, exceptions, currency codes, and return values tests **behavior observable through the public API**. That is what consumers need guaranteed.

## 7. Test layer 3 — Consumer contract test

The **consumer** is `checkout`: it needs to make its assumptions about received results explicit. Consumer tests typically use a test double for the public interface, letting you test the consuming module's logic independently.

JUnit/Mockito example:

```java
// src/test/java/com/acme/shop/checkout/CheckoutPricingServiceTest.java
package com.acme.shop.checkout;

import com.acme.shop.catalog.pricing.PriceCatalog;
import com.acme.shop.catalog.pricing.PriceQuote;
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CheckoutPricingServiceTest {

    private final PriceCatalog prices = mock(PriceCatalog.class);
    private final CheckoutPricingService checkout =
            new CheckoutPricingService(prices);

    @Test
    void calculatesTotalUsingPublishedPriceQuote() {
        when(prices.findBySku("SKU-101")).thenReturn(Optional.of(
                new PriceQuote(
                        "SKU-101",
                        new BigDecimal("159000"),
                        Currency.getInstance("VND")
                )
        ));

        assertThat(checkout.totalFor("SKU-101", 2))
                .isEqualByComparingTo("318000");
    }

    @Test
    void rejectsUnknownSku() {
        when(prices.findBySku("UNKNOWN"))
                .thenReturn(Optional.empty());

        assertThatThrownBy(() -> checkout.totalFor("UNKNOWN", 1))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
```

This test depends solely on the two public types in `catalog::pricing`, so it never accidentally locks `checkout` to entities or repositories. It clarifies the **consumer's assumptions**: a SKU priced at `159000` VND yields a total of `318000` VND for quantity two; an unknown SKU is rejected.

However, **mocks do not prove the real producer obeys those assumptions**. Producer contract tests and consumer tests can both PASS individually while the system still fails when wiring or real data mismatches. Therefore, you must also have integration tests running both real modules.

### Integration test using the real contract

```java
// src/test/java/com/acme/shop/CheckoutPricingIntegrationTest.java
package com.acme.shop;

import com.acme.shop.checkout.CheckoutPricingService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class CheckoutPricingIntegrationTest {

    @Autowired
    CheckoutPricingService checkout;

    @Test
    void checkoutUsesRealPricingContract() {
        assertThat(checkout.totalFor("SKU-101", 2))
                .isEqualByComparingTo("318000");
    }
}
```

The example uses the in-memory implementation defined above. When switching to a real database, seed controlled test data so results do not depend on ambient environment state. This integration test checks Spring wiring and real collaboration between `checkout` and `catalog`; **it does not replace `ApplicationModules.verify()`**.

## 8. Checking signatures and exposed type sets

There are two issues that producer/consumer behavioral tests can miss:

- A public API accidentally returns `catalog.internal.ProductEntity` inside generics, pulling consumers into internal types.
- A public repository/adapter is mistakenly placed into a `@NamedInterface` package. By declaration, it becomes part of the exposed API; `verify()` may not treat this as a violation.

For basic signature protection, you can add a reflection test for a specific contract:

```java
// src/test/java/com/acme/shop/catalog/PricingSignatureTest.java
package com.acme.shop.catalog;

import com.acme.shop.catalog.pricing.PriceCatalog;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class PricingSignatureTest {

    @Test
    void pricingContractDoesNotExposeInternalReturnType()
            throws Exception {
        Method method = PriceCatalog.class.getMethod(
                "findBySku", String.class
        );

        assertThat(method.getGenericReturnType().getTypeName())
                .doesNotContain(".internal.");
    }
}
```

This is an **illustrative check**, not a comprehensive API scanner: it does not analyze all parameters, methods, exceptions, inheritance, annotations, deeply nested generics, or newly added public types in the package. For larger projects, use reflection/ArchUnit or dedicated API governance rules to verify the approved list of exposed types.

**Key takeaway:** `@NamedInterface` describes the API package permitted for use. It does not judge whether a repository, entity, or sensitive datum **should** belong to that API. Review the exposed surface and write appropriate contract tests.

## 9. Contract testing a named interface containing events

A named interface does not have to be a synchronous facade. A module can separately expose event types so other modules react without directly calling repositories or methods on the providing module.

For example, `catalog` exposes `catalog::events`:

```java
// src/main/java/com/acme/shop/catalog/events/package-info.java

/**
 * Public pricing events for modules permitted to consume them.
 */
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.catalog.events;
```

```java
// src/main/java/com/acme/shop/catalog/events/PriceChanged.java
package com.acme.shop.catalog.events;

import java.math.BigDecimal;
import java.time.Instant;

public record PriceChanged(
        String sku,
        BigDecimal newAmount,
        Instant occurredAt
) {}
```

If `billing` genuinely needs to reference that event type, it can declare separately:

```java
// src/main/java/com/acme/shop/billing/package-info.java

@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::events"
)
package com.acme.shop.billing;
```

An **event contract** must clarify: what fact the event represents, before/after which transaction success it is emitted, what each field means, whether listeners may receive duplicates, and how late-arriving data is handled. Having `PriceChanged` inside `catalog::events` **only checks type reference permissions**; it does not guarantee events are actually published or handled.

A simplified internal publisher:

```java
// src/main/java/com/acme/shop/catalog/internal/PriceChangePublisher.java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.events.PriceChanged;
import java.math.BigDecimal;
import java.time.Instant;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class PriceChangePublisher {

    private final ApplicationEventPublisher events;

    PriceChangePublisher(ApplicationEventPublisher events) {
        this.events = events;
    }

    void announce(String sku, BigDecimal newAmount) {
        events.publishEvent(
                new PriceChanged(sku, newAmount, Instant.now())
        );
    }
}
```

A test verifying the event **is published into the Spring test context** (test file placed in the same internal package to call the package-private method):

```java
// src/test/java/com/acme/shop/catalog/internal/PriceEventContractTest.java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.events.PriceChanged;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@RecordApplicationEvents
class PriceEventContractTest {

    @Autowired
    PriceChangePublisher publisher;

    @Autowired
    ApplicationEvents events;

    @Test
    void publishesPriceChangedWithPublicPayload() {
        publisher.announce("SKU-101", new BigDecimal("169000"));

        assertThat(events.stream(PriceChanged.class).anyMatch(
                event -> event.sku().equals("SKU-101")
                        && event.newAmount().compareTo(
                                new BigDecimal("169000")
                        ) == 0
                        && event.occurredAt() != null
        )).isTrue();
    }
}
```

This example only verifies that the event was **published to the application event infrastructure** in the test; it does **not** prove durable delivery, retries, after-commit transaction behavior, or listener completion on `billing`'s side. For `@ApplicationModuleListener` or asynchronous processing, separately test timing, retry/idempotency, and real end-to-end coordination; you can use Spring Modulith's event/scenario testing utilities matching your library version.

## 10. Contracts when migrating from in-memory to a database

One way to verify the stability of a named interface is **swapping the implementation inside `catalog`** while keeping API types and semantics unchanged.

Suppose `InMemoryPriceCatalog` is replaced by `JpaPriceCatalog`. Then:

| Refactoring risk | Appropriate test | Guarantee to preserve |
| --- | --- | --- |
| Query fails to find stored SKU | Database/module test | Returns `PriceQuote` for existing SKU |
| Missing SKU returns `null` instead of empty | Producer contract test | Preserves `Optional.empty()` |
| Wrong currency or wrong price precision | Database + contract tests | Price and currency match business data |
| Lazy-loaded entity escapes outward | Signature review + integration tests | Returns only public DTOs |
| Transaction rolls back/commits improperly | Integration/database tests | Consistency per contract |
| Two modules create a new dependency cycle | `ApplicationModules.verify()` | Proper module dependency direction |
| App boots without a `PriceCatalog` bean | `@ApplicationModuleTest`, integration tests | Interface-based injection continues working |

When using a test database, seed explicit data, isolate tests with transactions or resettable environments, and check at least: existing record, missing record, malformed data, and state transitions. If price updates occur, add concurrency tests and corresponding post-transaction event emission tests.

**Do not embed JPA entities inside `PriceQuote`** to "reuse data": that can leak schemas, persistence state, or unsharable fields. Design API contracts around consuming module needs, not table layouts.

## 11. When a contract changes: who must re-test?

Multiple kinds of changes can occur together while evolving `catalog::pricing`:

| Change | Priority tests | Why |
| --- | --- | --- |
| Renaming `@NamedInterface("pricing")` to `"offers"` | `verify()`, `allowedDependencies` checks, compile | Architectural name changed even if Java classes did not |
| Moving `PriceQuote` to another package | Compile, `verify()`, contract tests | Java names and exposure scope may change |
| Adding a field to the `PriceQuote` record | Compile, serialization/event/integration tests | Constructors and data consumers may be impacted |
| Changing `amount` meaning from tax-inclusive to pre-tax | Producer + consumer + integration tests | Signatures and architecture can remain fully valid |
| Replacing the JPA repository | Producer module + database tests | Ensure public behavior stays unchanged |
| `checkout` directly imports `catalog.internal` | `verify()` | Boundary violation |
| Adding a public class to `catalog.pricing` | API review/allowlist tests | May accidentally widen exposed surface |

**Consumer-driven contract testing** is often discussed when independent services communicate over HTTP or message brokers. In Spring Modulith, modules may live in one codebase and communicate via Java interfaces; thus producer, consumer, and integration tests can run in the same pipeline. You do not necessarily need an external contract broker just to test internal Java APIs. However, if modules genuinely communicate over HTTP/messaging, add protocol/serialization contract tests accordingly.

## 12. CI quality gate for named interface contracts

To keep contracts protected long-term, do not run `verify()` only at project kickoff. Make checks part of the pipeline for every change.

Example running the test suite with Gradle:

```bash
./gradlew test
```

Or with Maven:

```bash
mvn test
```

If the project separates integration tests into another task or plugin, ensure the pipeline invokes that step per project setup. A plain `test` command **does not automatically guarantee** every integration test ran in all projects.

| Gate | Goal | When to reject a change |
| --- | --- | --- |
| **Compile** | Valid Java API, signatures, imports | Consumers still call old methods/DTOs |
| **Architecture** | `ApplicationModules.verify()` | Internal dependencies, invalid `allowedDependencies`, cycles |
| **API surface** | No internal type leaks, no unneeded public classes exposed | Signatures/API packages violate policy |
| **Producer contract** | Implementation fulfills promised inputs/outputs | Wrong price, wrong currency, broken empty cases |
| **Consumer contract** | Consumer handles results, errors, and assumptions properly | `checkout` miscalculates totals or fails on missing SKUs |
| **Event / DB / integration** | Wiring, transactions, event publishing/handling, data mapping | Runtime behavior fails requirements |
| **Contract review** | Assess necessity and compatibility of API updates | Permissions widened or repositories moved into API just to pass tests |

The gate must cause the **CI job to truly fail** whenever a mandatory test fails; never just log a warning. Never fix an architecture test failure by deleting `verify()`, turning whole modules open, or adding wildcards to `allowedDependencies` to legitimize internal type usage.

## 13. Practice exercise: protecting the contract when swapping implementations

### Prompt

The `catalog` module exposes `catalog::pricing`. The `checkout` module uses that contract to calculate order totals. The team is about to migrate from `InMemoryPriceCatalog` to `JpaPriceCatalog`, risking changes to API behavior.

### Steps

1. **Write a contract specification:** document rules for valid SKUs, missing SKUs, `amount` values, `currency` units, and invalid inputs. Identify the public Java types belonging to `catalog::pricing`.
2. **Create the named interface:** place `@NamedInterface("pricing")` in `catalog/pricing/package-info.java`; define `PriceCatalog` and `PriceQuote`.
3. **Restrict the consumer:** `checkout` declares only `allowedDependencies = "catalog::pricing"`; import no repositories or entities.
4. **Architecture test:** create `ApplicationModules.of(ShopApplication.class).verify()` and run the baseline.
5. **Producer contract test:** use `@ApplicationModuleTest` to test a priced SKU, a missing SKU, and invalid inputs.
6. **Consumer contract test:** use a `PriceCatalog` test double to confirm `checkout` multiplies unit price by quantity and handles missing SKUs.
7. **Integration test:** boot both modules with the real implementation, verifying wiring and totals match stored data.
8. **Create violations:** have `checkout` use `catalog.internal`, remove `@NamedInterface`, rename the interface without updating `allowedDependencies`; observe architecture tests fail.
9. **Create a behavioral regression:** keep the signature unchanged yet return `159` instead of `159000`. Confirm `verify()` may PASS while producer/integration tests must FAIL.
10. **Swap implementation:** migrate to a repository/database with seeded test data; keep the named interface and contract tests intact, adding mapping and transaction tests.
11. **Test events (if present):** expose `catalog::events`, verify the `PriceChanged` payload and matching listener behavior.
12. **Restore and lock CI:** remove intentional bugs, run compile + architecture + producer + consumer + event/DB/integration tests, and ensure the pipeline blocks regressions.

### Completion criteria

- Able to explain why `@NamedInterface` together with `allowedDependencies` protects **dependency relationships**, not return-value accuracy.
- Architecture tests catch imports into `internal` or misuse of named interfaces when code is compilable.
- Producer contract tests verify at least **one success case, one missing case, and one invalid-input case**.
- Consumer tests express **the API consumer's assumptions**, while integration tests exercise the real producer.
- When swapping implementations, consuming modules need not import or invoke the new implementation class.
- An intentionally introduced structural or behavioral defect causes the **CI quality gate** to fail.

## 14. Self-assessment questions

**1. Why can `verify()` PASS yet a contract still be broken?** Because `verify()` checks dependency structure, not pricing accuracy, currency units, database data, or event handling.

**2. Why is a consumer test using Mockito insufficient?** Because mocks are defined by the consumer; they do not prove the real producer returns those results. Producer contract tests and integration tests are required.

**3. When a public DTO returns `ProductEntity` in generics, where is the flaw?** The contract leaks an internal type. Replace it with an appropriate public DTO, and verify cross-module dependencies and API signatures.

**4. Why might adding a public repository to a named interface package not fail `verify()`?** Because the repository then sits within the declared exposed type set; whether exposing it **makes sense** must be judged by review or separate API policies.

**5. How does an event contract differ from a method contract?** It also covers payload, event meaning, emission timing, transactions, duplicate handling, retries, and listener behavior; `@NamedInterface` only determines which event types may be referenced.

## 15. Takeaways

**Contract testing for named interfaces must protect both "who may depend on what" and "what the API actually promises."** Use **`@NamedInterface`** to expose a type set, **`allowedDependencies`** to restrict consumers, and **`ApplicationModules.verify()`** to verify dependency relationships. Then use **`@ApplicationModuleTest`** for producers, consumer unit tests, integration tests for real collaboration, plus event, database, and public-signature tests as needed. Maintain all of them in the **CI quality gate** so internal module refactorings never break exposed contracts.

### References

- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
