# Contract Tests for a Module's Public API

> **Chapter:** Test types  
> **Training Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Goal:** Build contract checks for a Spring Modulith application module's public API, combining package/dependency verification via `ApplicationModules.verify()` with behavioral testing via `@ApplicationModuleTest` and a CI quality gate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **application module's public API** from Java `public`, REST APIs, and internal implementation.
2. List what makes up the contract between a provider module and a consumer module: signatures, data types, input preconditions, outputs, exceptions, consistency, and events.
3. Design a provider contract test using the real implementation inside `@ApplicationModuleTest`.
4. Design a consumer-facing integration test verifying a module calling through a supported public API.
5. Use `ApplicationModules.verify()`, `@ApplicationModule(allowedDependencies = ...)`, and `@NamedInterface` to protect package boundaries.
6. Assess contract-breaking risks when changing names, parameters, return values, DTOs/records, or event schemas.
7. Integrate these checks into CI to catch regressions early while keeping module responsibilities clear.

In Spring Modulith, multiple application modules live inside the same Spring Boot application and can call Java interfaces or pass events directly through Spring. **Contract tests for a module's public API** focus on confirming that *what a module exposes* retains the right meaning and behavior for callers. Successful compilation is necessary, but not sufficient to prove behavioral contracts.

## 2. What Layers Comprise a Module Contract?

Suppose the `pricing` module supplies product prices to the `ordering` module:

~~~mermaid
flowchart LR
    C["ordering<br/>consumer"] -->|"PriceCatalog.quote(...)"| A["pricing API<br/>PriceCatalog / PriceQuote"]
    A --> P["pricing.internal<br/>DefaultPriceCatalog"]
    T1["Provider contract test"] --> A
    T2["Consumer integration test"] --> C
    T3["ApplicationModules.verify()"] -.-> C
    T3 -.-> A
~~~

The consumer only needs to know `pricing`'s API. The provider can change its algorithms, repository structures, or adapters without forcing `ordering` to know those details.

| Contract element | What must be agreed upon | Example |
| --- | --- | --- |
| **API shape** | Class/interface names, methods, visibility, parameters, and return types | `PriceCatalog.quote(String, int)` |
| **Input semantics** | Valid values, boundary conditions, nullability, and validation | Quantity must be greater than 0 |
| **Output semantics** | Field meanings, units, empty values, and invariants | `Optional.empty()` when SKU does not exist |
| **Errors** | Which exceptions may be thrown, when, and whether transactions roll back | `IllegalArgumentException` for invalid quantity |
| **Data and transactions** | What point in time returned data reflects, and whether consistency is eventual | Price is computed during synchronous call |
| **Events** | Name/type, payload, emission timing, redelivery, and schema compatibility | `OrderPlaced` includes ID and contract version |
| **Architectural boundaries** | Which module may import which API | `ordering → pricing` allowed; `ordering → pricing.internal` forbidden |

**Three distinct verification layers** must work together:

- *Compilation/type checking* detects removed classes/methods or incompatible parameters.
- *Architectural tests* detect a module using classes outside the public API or violating dependency rules.
- *Behavioral contract tests* verify outputs and exceptions against defined contract scenarios.

A passing `ApplicationModules.verify()` test does not prove `quote(...)` calculates the right total. Likewise, a passing provider test does not by itself prove the consumer module isn't importing an internal package.

## 3. What Is Spring Modulith's Public API?

Suppose a Java 17+ application has this layout:

~~~text
com.example.shop
├── ShopApplication.java
├── pricing/
│   ├── PriceCatalog.java               # public API
│   ├── PriceQuote.java                 # public DTO
│   └── internal/
│       ├── DefaultPriceCatalog.java    # implementation
│       └── persistence/                # optional JPA adapter
└── ordering/
    ├── package-info.java               # restricts allowedDependencies
    ├── OrderTotals.java                # ordering API
    └── internal/
        └── DefaultOrderTotals.java
~~~

Under the default detection strategy, `pricing` and `ordering` are application modules directly beneath the application package `com.example.shop`. Types in **each module's root package** belong to its default public API; types in subpackages such as `pricing.internal` belong to implementation scope unless exposed via a named interface.

### Java Scope vs. Module Scope

~~~java
// Java public, yet located in an internal implementation package:
package com.example.shop.pricing.internal;

public class PricingJpaAdapter {
    // ...
}
~~~

The `ordering` module can still compile if it imports `PricingJpaAdapter` when the class is `public` and on the classpath. However, under Spring Modulith's default boundary model, that reference is **invalid** if the `internal` package is not exposed.

An allowed import in this example is:

~~~java
import com.example.shop.pricing.PriceCatalog;
import com.example.shop.pricing.PriceQuote;
~~~

The `ApplicationModules.verify()` test in Section 8 catches invalid access. Thus, **the word "public" in this lesson's title refers to the application module's API**, not merely Java's `public` modifier.

### Do Not Equate Public Module APIs with HTTP APIs

| API | Caller | Invocation style | Appropriate test approach |
| --- | --- | --- | --- |
| Modulith public API | Other Java modules in the same app | Interface/DTO calls or typed event subscriptions | Module/provider/consumer contract tests and `verify()` |
| REST API | HTTP client | JSON, status codes, headers, and URLs | `@WebMvcTest`, REST contract tests, or E2E |
| External message contract | Consumer over a broker | Event schema/serialization, topic, key | Contract/schema and broker integration tests |
| Internal JPA entities/repositories | The module's own implementation | SQL/JPA | `@DataJpaTest` and module/integration tests |

An API may be exposed over REST without its REST DTOs serving as a public API for Java modules; conversely, a module's Java public API does not necessarily have an HTTP endpoint.

## 4. Building a Sample API: pricing Provides Quotes

Let us choose illustrative business rules:

1. `pricing` manages a price table: `BOOK-01` has unit price 120.00 and `PEN-02` has unit price 10.00 (currency unit assumed uniform in this example app).
2. `quote(sku, quantity)` returns `Optional<PriceQuote>`. An unknown SKU returns `Optional.empty()`.
3. `sku` must not be null/blank; `quantity` must be positive; invalid input throws `IllegalArgumentException`.
4. `total = unitPrice × quantity`, using `BigDecimal` to preserve decimal precision.
5. `pricing` returns immutable API data types and never leaks JPA entities or `internal` classes to other modules.

Hardcoded prices here are only an **illustrative contract fixture**, not advice to store production prices as constants. In real deployments, price catalogs usually reside in a database or controlled configuration source; the API contract and provider tests can remain unchanged even when internal adapters change.

### 4.1. Application Entry Point

**`src/main/java/com/example/shop/ShopApplication.java`**

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

### 4.2. Public Interfaces

**`src/main/java/com/example/shop/pricing/PriceCatalog.java`**

~~~java
package com.example.shop.pricing;

import java.util.Optional;

public interface PriceCatalog {

    /**
     * Returns a quote for a known SKU.
     * Empty means the SKU is not known.
     *
     * @throws IllegalArgumentException if sku is blank
     *         or quantity is not positive
     */
    Optional<PriceQuote> quote(String sku, int quantity);
}
~~~

**`src/main/java/com/example/shop/pricing/PriceQuote.java`**

~~~java
package com.example.shop.pricing;

import java.math.BigDecimal;

public record PriceQuote(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total
) {}
~~~

Choosing `Optional` expresses "not found" directly in the signature, and `record` provides structurally immutable results. This is part of the **contract consumers must understand accurately**. Switching to returning `null` or throwing an exception for unknown SKUs is a semantic change even when the compiler does not flag some call sites.

In multi-currency systems, include currency in the contract and specify rounding/precision rules; this example assumes a single currency unit to focus on testing techniques.

### 4.3. Internal Implementation

**`src/main/java/com/example/shop/pricing/internal/DefaultPriceCatalog.java`**

~~~java
package com.example.shop.pricing.internal;

import java.math.BigDecimal;
import java.util.Map;
import java.util.Optional;

import org.springframework.stereotype.Service;

import com.example.shop.pricing.PriceCatalog;
import com.example.shop.pricing.PriceQuote;

@Service
class DefaultPriceCatalog implements PriceCatalog {

    private static final Map<String, BigDecimal> PRICES = Map.of(
            "BOOK-01", new BigDecimal("120.00"),
            "PEN-02", new BigDecimal("10.00"));

    @Override
    public Optional<PriceQuote> quote(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }

        return Optional.ofNullable(PRICES.get(sku))
                .map(unitPrice -> new PriceQuote(
                        sku,
                        quantity,
                        unitPrice,
                        unitPrice.multiply(
                                BigDecimal.valueOf(quantity))));
    }
}
~~~

Consumers must not instantiate `new DefaultPriceCatalog()` or reference this class; they receive `PriceCatalog` as a dependency. That lets the provider swap implementations without breaking consumer imports.

## 5. Provider Contract Test: Verifying the Provided API

Place the test inside the `pricing` module package so Spring Modulith recognizes the test's module correctly.

**`src/test/java/com/example/shop/pricing/PriceCatalogContractTest.java`**

~~~java
package com.example.shop.pricing;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class PriceCatalogContractTest {

    @Autowired
    PriceCatalog catalog;

    @Test
    void returns_a_quote_with_expected_fields_and_total() {
        var result = catalog.quote("BOOK-01", 2);

        assertThat(result).contains(new PriceQuote(
                "BOOK-01",
                2,
                new BigDecimal("120.00"),
                new BigDecimal("240.00")));
    }

    @Test
    void returns_empty_for_an_unknown_sku() {
        assertThat(catalog.quote("UNKNOWN", 1)).isEmpty();
    }

    @Test
    void rejects_a_non_positive_quantity() {
        assertThatThrownBy(() ->
                catalog.quote("BOOK-01", 0))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("quantity");
    }

    @Test
    void rejects_blank_sku() {
        assertThatThrownBy(() ->
                catalog.quote("   ", 1))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("sku");
    }
}
~~~

### Evidence Provided by This Test

- **Spring wiring:** A bean implementing `PriceCatalog` exists in the module context; the test injects by interface without depending on the implementation.
- **Output contract:** SKU, quantity, unit price, and total match published rules.
- **"Not found" contract:** Unknown SKU returns `Optional.empty()`.
- **Error contract:** Invalid inputs are rejected with meaningful exceptions.

Do not mock `PriceCatalog` inside a **provider contract test**. If you configure a mock to return a canned result and then assert that exact result, the test only confirms mock behavior rather than proving the real provider meets its contract.

### What This Test Does Not Verify Yet

| Unproven area | How to cover it |
| --- | --- |
| Consumer `ordering` calls the API properly | Consumer/module integration test in Section 6 |
| Whether a module imports an `internal` package illegally | `ApplicationModules.verify()` in Section 8 |
| Prices are read accurately from a production database | JPA/integration tests with an appropriate database |
| Java API changes remain compatible with pre-built clients | Source/binary compatibility checks per release policy |
| Events are processed by consumers after commit | Multi-module integration/event tests |

**Note on `BigDecimal`:** A `record` uses its fields' `equals` methods. `BigDecimal.equals` takes `scale` into account, so `120.00` and `120.0` are not `equals`. In this example, `scale = 2` is part of the expected fixture. If the contract specifies only numeric values, tests can use `compareTo(...) == 0` for amounts while separately checking any required rounding/formatting rules.

## 6. Consumer-Facing Test: Verifying the Module Using the API

The `ordering` module uses `PriceCatalog`, **not** `DefaultPriceCatalog`. Let us define an `ordering` API to compute totals:

**`src/main/java/com/example/shop/ordering/OrderTotals.java`**

~~~java
package com.example.shop.ordering;

import java.math.BigDecimal;
import java.util.Optional;

public interface OrderTotals {

    Optional<BigDecimal> totalFor(String sku, int quantity);
}
~~~

**`src/main/java/com/example/shop/ordering/internal/DefaultOrderTotals.java`**

~~~java
package com.example.shop.ordering.internal;

import java.math.BigDecimal;
import java.util.Optional;

import org.springframework.stereotype.Service;

import com.example.shop.ordering.OrderTotals;
import com.example.shop.pricing.PriceCatalog;
import com.example.shop.pricing.PriceQuote;

@Service
class DefaultOrderTotals implements OrderTotals {

    private final PriceCatalog catalog;

    DefaultOrderTotals(PriceCatalog catalog) {
        this.catalog = catalog;
    }

    @Override
    public Optional<BigDecimal> totalFor(
            String sku, int quantity) {

        return catalog.quote(sku, quantity)
                .map(PriceQuote::total);
    }
}
~~~

To restrict permitted dependency directions in the architecture, `ordering` can declare:

**`src/main/java/com/example/shop/ordering/package-info.java`**

~~~java
@ApplicationModule(allowedDependencies = "pricing")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
~~~

### 6.1. Testing the Consumer Against the Real Provider Implementation

Place the test in the `ordering` package:

**`src/test/java/com/example/shop/ordering/OrderTotalsContractIntegrationTest.java`**

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderTotalsContractIntegrationTest {

    @Autowired
    OrderTotals totals;

    @Test
    void ordering_consumes_pricing_public_api() {
        assertThat(totals.totalFor("BOOK-01", 2))
                .contains(new BigDecimal("240.00"));
    }

    @Test
    void unknown_product_stays_unknown_to_consumer() {
        assertThat(totals.totalFor("UNKNOWN", 1))
                .isEmpty();
    }
}
~~~

In this example, `ordering` directly depends on `pricing`, so `DIRECT_DEPENDENCIES` bootstraps both the module under test and its direct dependency. This verifies **two real implementations communicating over a public API**, inside a narrower scope than a full-application `@SpringBootTest`.

If the provider needs a database, HTTP client, or another module, configure the test environment and select the bootstrap mode matching real dependencies. Switching every test to `ALL_DEPENDENCIES` just to silence missing-bean errors widens the test scope and obscures failure causes.

### 6.2. When to Mock the Provider?

In an isolated unit test of `DefaultOrderTotals`, using a fake/mock `PriceCatalog` can verify consumer branches quickly and independently. However:

| Goal | Test approach |
| --- | --- |
| Consumer logic handling `Optional.empty()` | Unit test with fake/mock `PriceCatalog` |
| Real provider honors its contract | Provider `@ApplicationModuleTest`, injecting real `PriceCatalog` |
| Real consumer and provider are compatible | `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` or matching integration test |
| Valid module relationships | `ApplicationModules.verify()` |

Tests using mocks typically **do not prove runtime compatibility with the real provider**. Never write only consumer mock tests and call that end-to-end contract verification.

## 7. Expanding APIs with @NamedInterface While Keeping Boundaries

When you want multiple named groups of public APIs, Spring Modulith supports `@NamedInterface` on packages. This is an **alternative structural option** to the root-package default API in Section 4; do not maintain duplicate structures for the same types without updating imports.

For example, moving the port into `pricing.spi`:

~~~text
com.example.shop.pricing
├── spi/
│   ├── package-info.java
│   ├── PriceCatalog.java
│   └── PriceQuote.java
└── internal/
    └── DefaultPriceCatalog.java
~~~

**`src/main/java/com/example/shop/pricing/spi/package-info.java`**

~~~java
@NamedInterface("quotes")
package com.example.shop.pricing.spi;

import org.springframework.modulith.NamedInterface;
~~~

Then the `ordering` module uses:

~~~java
@ApplicationModule(allowedDependencies = "pricing::quotes")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
~~~

And the consumer imports `com.example.shop.pricing.spi.PriceCatalog`. The `DefaultPriceCatalog` implementation also imports the interface from the new path. As a result:

- `pricing::quotes` is explicitly exposed as part of `pricing`'s API.
- `ordering` is restricted to the agreed named interface.
- `pricing.internal` remains implementation-only and inaccessible to consumers.
- `verify()` catches dependencies deviating from the configured contract.

**Do not expose an entire persistence package as a named interface** just to eliminate import errors. Public APIs should represent stable contracts; repositories, entities, and business implementations are not contracts for other modules by default.

## 8. Structural Contract Verification with ApplicationModules.verify()

Provider and consumer tests can pass even if `ordering` directly imports a `public` class in `pricing.internal`. Therefore, add an architectural test.

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void public_apis_and_dependencies_are_respected() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test verifies the Spring Modulith dependency model, checking:

- **Module dependency cycles:** e.g., `ordering → pricing → ordering`.
- **Public API access:** preventing `ordering` from depending on `pricing.internal.DefaultPriceCatalog`.
- **Allowed dependency list:** if `ordering` declares only `pricing`, importing any unlisted module is flagged.
- **Named interfaces:** when switching to `pricing::quotes`, only properly exposed packages may be referenced per contract.

Example violation:

~~~java
// Inside module ordering: do not use internal pricing types.
import com.example.shop.pricing.internal.DefaultPriceCatalog;
~~~

Even when the implementation is Java `public`, Spring Modulith still recognizes that it lies outside the module API. However, `verify()` does not check the 120.00 price, validation rules, or `PriceQuote` structure; that is the job of behavioral contract tests.

### A Pre-Merge Verification Matrix

| Change in `pricing` | Compilation | Architecture verification | Behavioral contract test |
| --- | --- | --- | --- |
| Remove `quote(...)` method | Callers of old method usually fail to compile | Does not replace the compiler | Never reaches assertions |
| Move API into `internal` package | May still compile if imports update | Catches boundary bypass | May pass if only checking values |
| Change `Optional.empty()` to an exception | May compile if signature stays unchanged | May still pass | Caught by provider/consumer tests |
| Change unit price/total calculation against contract | Compiles | Passes if structure is valid | Price/total assertions fail |
| Add `pricing → ordering` cycle | May compile | Catches dependency cycle | Behavior may still pass |
| Add new API per permitted design | Compiles after updating callers | Passes if boundaries respected | Requires new contract test cases |

Having independent verification layers lets the quality gate protect **both structure and semantics** of the API.

## 9. Contract Tests for Public Inter-Module Events

Not every public API is a synchronous method. The `ordering` module can publish an `OrderPlaced` event for `fulfillment` or `notifications` to react to.

**Example event type in a module API:**

~~~java
package com.example.shop.ordering;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        String customerId,
        int schemaVersion
) {}
~~~

Event contract elements to clarify:

| Aspect | Example constraint |
| --- | --- |
| Event meaning | Order has been business-accepted |
| Publication timing | Inside order-creation transaction; listeners configured to run after commit if needed |
| Payload | Non-null `orderId`, valid `customerId`, version per specification |
| Duplicate delivery | Consumer must be idempotent if infrastructure may retry/redeliver |
| Event ordering | Do not assume global ordering without explicit guarantees |
| Compatibility | Changing event type/package or fields can break consumers |
| Consumer outcome | Event is received and side effects occur inside the data-owning module |

### Producer Contract Tests vs. Consumer Integration Tests

A **producer test** can use `PublishedEvents` inside `@ApplicationModuleTest` to prove the module emits the expected type/payload when executing a use case. The assertion sketch below is **complete only when the project already has a corresponding `OrderManagement` port with a `placeOrder(...)` method**:

~~~java
// Illustrative snippet placed in an @ApplicationModuleTest
// of the ordering module after implementing the placeOrder use case.
@Test
void publishes_public_event_contract(PublishedEvents events) {
    UUID orderId = orders.placeOrder("CUS-001");

    assertThat(events.ofType(OrderPlaced.class))
            .anySatisfy(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.customerId()).isEqualTo("CUS-001");
                assertThat(event.schemaVersion()).isEqualTo(1);
            });
}
~~~

Note that this is an **illustrative snippet for an extended scenario**, not part of the complete Java files of the `pricing` quote example in Sections 4–6. When using it in practice, declare JUnit/AssertJ dependencies, import `PublishedEvents`, and initialize the corresponding use case.

A **consumer test** must verify that the module receives the event and executes its behavior in the proper context. When using asynchronous/after-commit `@ApplicationModuleListener`, observe side effects using a bounded condition such as Awaitility or Spring Modulith's scenario testing utilities. `PublishedEvents` proves only that an event **was published**, not that other listeners completed.

### When Events Leave the JVM to an External Broker

Typed Java records fit internal events running within the same application. If an event is serialized to Kafka/RabbitMQ or an HTTP callback, the contract also covers JSON/Avro/Protobuf schemas, headers, routing keys, compatibility, and serialization. That requires dedicated schema/contract tests and integration tests with a broker or suitable fake server.

**Do not equate Java API contract tests with consumer-driven contract testing (CDC)** between independently deployed services. CDC with tools like Pact generates/verifies protocol-level contracts between separate producers and consumers; it serves a related purpose, but differs in scope from module APIs inside a monolith.

## 10. How to Evolve a Public API Without Breaking Consumers

In a modulith, providers and consumers are typically built in the same repository, so the compiler quickly catches signature changes. Yet there are still changes that **do not cause compile errors** while breaking behavioral contracts:

- Previously an unknown SKU returned `Optional.empty()`; now it throws an exception.
- Previously `quantity` of 0 was rejected; now it returns total 0.
- Previously unit price included tax; now it returns pre-tax price without renaming the field.
- Previously totals fixed `scale = 2`; now a rounding policy change breaks consumers using strict equality.
- `OrderPlaced` publication timing shifts from after transaction success to a different point.
- Event payload alters the type or semantics of `orderId`.

### Classifying Changes

| Change category | Example | Risk |
| --- | --- | --- |
| Additive compatible change | Adding a new method old clients do not need | Often behaviorally safe, though source/binary compatibility still matters |
| Public signature change | Changing `quote(String, int)` to `quote(Sku, long)` | Callers must change code; may break compilation |
| Record field change | Adding/removing/reordering components of `PriceQuote` | May break constructors, pattern matching, or serialization |
| Semantic change | `Optional.empty()` → exception | Easily breaks behavior despite identical signatures |
| Error contract change | Switching `IllegalArgumentException` to another error | Consumers may handle errors incorrectly |
| Event schema change | Changing package, fields, or version | Listeners/serializers/consumers may become incompatible |
| Expanded dependency | `pricing` suddenly imports `ordering.internal` | Violates module direction and scope |

**Watch out with Java `record`s:** Adding a component to a `record` alters its canonical constructor, `equals`/`hashCode`, and serialized shape; do not assume every "field addition only" is backward compatible with existing consumers.

### Safe Contract Evolution Workflow

1. **Identify callers:** Which modules import the API? Are there external HTTP/broker consumers outside the repo?
2. **Document the current contract:** signatures, data, errors, semantics, and event timing.
3. **Add or update tests:** provider contract and consumer use-case tests expressing the new behavior.
4. **Prefer a transition phase:** introduce a new method/DTO or event version when old clients must remain supported.
5. **Run architecture verification:** confirm dependencies and packages remain valid.
6. **Run module/integration/E2E tests:** ensure wiring, persistence, and events collaborate properly.
7. **Remove old APIs on schedule:** once consumers have migrated and compatibility policy permits.

If a library/API is published independently to external clients, also check **binary compatibility** against released artifacts; JUnit tests within the same source tree are not enough to prove binary compatibility.

## 11. When Implementations Use Databases or Other Dependencies

The `DefaultPriceCatalog` example uses a `Map` to illustrate the contract. In real systems, a provider may use a `JpaRepository`, HTTP client, cache, or its own database. **The public contract should remain stable** while the implementation evolves.

### Provider Tests with JPA

When an API serves data from a database:

- Seed reproducible data via migrations, test fixtures, or dedicated setup.
- Use `@ApplicationModuleTest` with a test database and real beans to verify the full provider contract.
- Add `@DataJpaTest` for fine-grained query/entity mapping checks.
- When production SQL dialects, constraints, or transactions matter, use Testcontainers with the matching database engine.
- Avoid mocking repositories in tests whose goal is verifying both the API and real data persistence.

If a provider references another module, choose `BootstrapMode.STANDALONE` with boundary fakes or expand to `DIRECT_DEPENDENCIES` when the contract requires the real dependency. Widen bootstrap modes intentionally, because larger contract tests make root-cause isolation harder.

### Transactions and Eventual Consistency

Synchronous APIs like `PriceCatalog.quote(...)` usually return results immediately within the call. Event APIs may guarantee "the event is published," while downstream effects appear only **after commit** or once an async listener finishes.

Do not mix those two contracts in the same assertion. When testing event-driven integration, await an **observable condition** within a bounded timeout; never use fixed `Thread.sleep(...)` calls, and never assume `PublishedEvents` proves durable delivery, retries, or consumer completion.

## 12. Common Pitfalls When Writing Contract Tests

| Symptom or anti-pattern | Why it is wrong | How to fix |
| --- | --- | --- |
| Provider test mocks `PriceCatalog` itself | Only verifies pre-programmed mock data | Inject the provider's real implementation |
| Test calls `DefaultPriceCatalog` directly from consumer | Couples consumer to internal implementation | Import only public `PriceCatalog` and `PriceQuote` |
| Asserting only that no exception is thrown | Misses wrong return data, nulls, and semantics | Assert all fields and boundary cases |
| Relying solely on `verify()` | Checks structure, not business behavior | Add provider/consumer contract tests |
| Relying solely on provider tests | Consumers may misuse the API or expect different behavior | Add consumer-facing tests for key use cases |
| Hardcoding production data in tests | Changes unpredictably or leaks sensitive data | Use dedicated test fixtures with clear contracts |
| Unconditionally expanding to `ALL_DEPENDENCIES` | Slows tests and exposes them to unrelated modules | Choose the minimal bootstrap mode satisfying the contract |
| Changing a public record without updating consumer tests | Can break construction/serialization | Check source, binary, semantics, and schema |
| Checking only that an event was published | Does not prove listeners executed | Add after-commit integration tests |
| Disabling architecture rules to pass tests | Masks module boundary violations | Fix dependencies or perform a reviewed architecture change |

**Signs of a good contract test:** test names clearly describe public API behavior; tests initialize minimal dependencies while keeping the real provider where verification is needed; assertions inspect API outputs/exceptions; and breaking the contract makes the test fail meaningfully.

## 13. CI Quality Gate for Public Module APIs

A CI pipeline for Spring Modulith should layer checks according to cost and purpose:

~~~mermaid
flowchart LR
    PR["Pull request"] --> C["Compile and unit tests"]
    C --> A["ApplicationModules.verify()"]
    A --> P["Provider contract tests"]
    P --> U["Consumer contract tests"]
    U --> I["Module/integration tests"]
    I --> G{"All mandatory<br/>gates pass?"}
    G -- "Yes" --> M["Allow merge"]
    G -- "No" --> F["Fix contract violation"]
~~~

| Gate | Defects targeted | Relative speed |
| --- | --- | --- |
| Compile/test compilation | Incompatible source types/methods | Fast |
| Architectural tests | Internal imports, cycles, whitelist violations | Usually fast |
| Unit tests | Pure Java logic and validation | Fast |
| Provider contract tests | Broken public API semantics | Fast to moderate depending on Spring context |
| Consumer integration tests | Misuse of real module APIs | Moderate |
| Integration/E2E tests | Database, transaction, event, and HTTP boundary bugs | Can be slower |

**Key pipeline requirements:**

- Run `ModuleArchitectureTest` and mandatory contract tests on every pull request.
- If splitting test suites, configure includes/tags/JUnit discovery carefully so architecture or consumer tests are never silently skipped.
- On failure, logs should clearly show the API, module, input, expected/actual values, and violated dependency.
- Test data must be order-independent; test databases/containers must be reproducible.
- When changing a public API, review affected consumers and event/REST schemas; green provider tests alone are not enough.
- Allow merges only when all mandatory jobs pass per project policy.

With standard Gradle, JUnit tests can run via `./gradlew test` once JUnit Platform is configured. On Windows use the `gradlew.bat test` wrapper. If integration tests live in a separate task, CI must execute that task as part of the quality gate.

## 14. Hands-On Exercises

### Exercise A — Provider Contract Test

Implement `PriceCatalog` and `PriceQuote` as in Section 4. Write `PriceCatalogContractTest` covering at least:

1. Known SKU and valid quantity → right `unitPrice`, `quantity`, `total`.
2. Unknown SKU → `Optional.empty()`.
3. Zero/negative quantity → `IllegalArgumentException`.
4. Null/blank SKU → error matching contract.
5. Total across multiple quantities without `double` precision errors.

**Pass criteria:** Deliberately altering the `total` calculation or unknown-SKU return value must turn the test red.

### Exercise B — Verifying Consumer Usage of the Public API

Implement `OrderTotals` and `DefaultOrderTotals`; do not import `pricing.internal`. Use `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` to test the contract through the `ordering` module. Confirm the module returns the right total and handles unknown SKUs.

### Exercise C — Controlled Contract Breakage

On a practice branch, temporarily change:

- `Optional.empty()` to throwing an exception for unknown SKUs.
- `PriceQuote.total` to the unmultiplied unit price.
- `PriceQuote` by adding a field without updating consumers.

For each change, predict whether the failure happens at **compilation**, **architecture verification**, or **behavioral contract tests**, then run the checks and restore contract-compliant code.

### Exercise D — Named Interfaces and Whitelists

Move `pricing`'s API into `pricing.spi`, declare `@NamedInterface("quotes")`, and set `@ApplicationModule(allowedDependencies = "pricing::quotes")` on `ordering`. Run `ApplicationModules.verify()`, then try importing `pricing.internal` to see the architectural test fail.

### Exercise E — Event Contract

Suppose `ordering` publishes `OrderPlaced` and `fulfillment` listens for it. Write two separate tests: a provider test verifying the published event payload, and a consumer/integration test verifying the listener's after-commit side effect. Explain why an event being published does not mean it has been processed or durably delivered.

### Self-Assessment Questions

- Why should `ordering` not import a `public class` inside `pricing.internal`?
- Can Java code compile cleanly while breaking a behavioral contract? Give two examples.
- Does `ApplicationModules.verify()` guarantee `quote(...)` computes totals accurately?
- What does a provider contract test prove if it mocks the provider itself?
- Is modifying an event record while keeping its class name always compatible?
- When is testing with `@ApplicationModuleTest` sufficient, and when are database/event/HTTP integration tests needed?

## 15. Key Takeaways

**Contract tests for a module's public API** safeguard what a provider promises its consumers: signatures, data, outputs, errors, and business semantics. With Spring Modulith, write provider tests against **public interfaces backed by real implementations**, add consumer-facing tests for critical caller flows, and verify boundaries via `ApplicationModules.verify()`. `@NamedInterface` exposes grouped APIs; `allowedDependencies` specifies which APIs a source module is permitted to use.

Keep JPA entities, repositories, and business implementations inside internal packages; never treat Java `public` as cross-module permission. For events, verify publishing, after-commit handling, and delivery reliability separately. Combining contract, architecture, module, database, and integration tests in a **CI quality gate** preserves architectural boundaries while catching consumer-breaking changes early.
