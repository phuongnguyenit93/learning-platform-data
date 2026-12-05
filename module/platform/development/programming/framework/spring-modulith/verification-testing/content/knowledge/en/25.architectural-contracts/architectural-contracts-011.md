# Turning Contracts into Automated Tests

## 1. From Architectural Statements to Evidence Running in CI

A requirement is often written like this:

> The `orders` module may only call `catalog`'s public API; `catalog` must return accurate prices; when order placement fails, no success event is published.

This statement expresses design intent, yet **is not enough to block regressions**. If after a refactoring `orders` imports `catalog.internal`, or `catalog` returns wrong prices while Java still compiles, who will catch it before merging?

In `SPRING_MODULITH_VERIFICATION_TESTING`, we use `ApplicationModules` and dependency rules to protect architectural boundaries, `@ApplicationModuleTest` to run a module's behavior, event and database/integration tests at the right scope, and assemble those pieces of evidence into a CI quality gate. This lesson belongs to the **Architectural contracts** chapter and focuses on **turning contracts into automated tests**.

A contract testable enough to verify needs four parts:

1. **Owner:** which module is responsible for upholding the promise?
2. **Preconditions:** which inputs and states trigger the behavior?
3. **Observable outcomes:** which values, exceptions, events, beans, database state, or dependency graph must hold?
4. **Evidence:** which test must fail if a condition is broken?

Examples of conversion:

| Ambiguous Contract | Verifiable Contract |
| --- | --- |
| "Do not use another module's internals" | `orders` depends only on `catalog.CatalogPrices`; `ApplicationModules.verify()` must PASS |
| "Quote prices accurately" | `quote("SKU-1", 2)` returns `PriceQuote("SKU-1", 2, "VND", 120000, 240000)` |
| "Invalid data must error" | Quantity `0` → `IllegalArgumentException`; no quote returned |
| "Placing an order must publish an event" | Success → exact single `OrderPlaced` with `orderId`/`totalMinor`; error → no `OrderPlaced` |
| "Modules must integrate" | `orders` runs with the real `catalog` implementation and output matches the contract |

**Key rule:** choose assertions based on **what users/other modules observe**, not just which code lines were called. `verify(repository).save(...)` does not prove SQL commits; `PublishedEvents` does not prove brokers received messages; context startup does not prove business rules are right.

## 2. Building a Contract ID → Scenario → Test Matrix

Use stable contract IDs so reviewers, developers, and CI can cross-reference easily:

| Contract ID | Given / When | Then Assert | Responsible Test |
| --- | --- | --- | --- |
| `ARCH-01` | Dependency change between `orders` and `catalog` | No internal API access, no disallowed dependencies/cycles | `ModuleArchitectureTest` |
| `CAT-01` | `SKU-1` priced 120000 VND, quantity 2 | Total equals 240000 VND | `CatalogProviderContractTest` |
| `CAT-02` | Quantity 0 | Throws `IllegalArgumentException` | `CatalogProviderContractTest` |
| `CAT-03` | Nonexistent SKU | Throws public `UnknownSkuException` | `CatalogProviderContractTest` |
| `ORD-01` | `orders` receives valid quote | Returns receipt and publishes exact single `OrderPlaced` | `OrdersConsumerContractTest` |
| `ORD-02` | `catalog` rejects SKU | Exception propagates properly; **no** `OrderPlaced` published | `OrdersConsumerContractTest` |
| `INT-01` | `orders` runs with real `catalog` | Receipt and event payload accurate | `OrdersCatalogIntegrationTest` |
| `CFG-01` | Price property missing or `0` | Startup fails fast | `CatalogConfigurationContractTest` |

Each contract ID usually needs **positive and negative cases**. `ORD-01` asserting only `receipt != null` is insufficient: the service could still return the wrong money or emit two events. `ORD-02` asserting only the exception is insufficient: the service could have emitted the event before throwing.

### Selecting the Right Test Layer

```mermaid
flowchart TD
    A["A contract clause"] --> B{"Observable evidence needed?"}
    B -->|Inter-module relationships| C["ApplicationModules.verify()"]
    B -->|Provider business rule| D["@ApplicationModuleTest provider"]
    B -->|Consumer reaction to API| E["@ApplicationModuleTest + mock port"]
    B -->|Two modules collaborating for real| F["DIRECT_DEPENDENCIES integration"]
    B -->|Property binding/startup failure| G["ApplicationContextRunner"]
    B -->|Real SQL/commit/Kafka| H["Database/broker integration"]
```

After every change, ask: **"If I intentionally break this contract, which concrete test turns red?"** If you cannot answer, the contract has not yet become a reliable automated gate.

## 3. Minimal Production Code: `catalog` Provider

Examples use Java 17+, Spring Boot with a compatible Spring Modulith module, and Jakarta Bean Validation. We intentionally choose a fixed price source to test **contract behavior**, without pretending to test JPA or out-of-JVM gateways.

### 3.1. Root Application and Public API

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
// src/main/java/com/example/shop/catalog/CatalogPrices.java
package com.example.shop.catalog;

public interface CatalogPrices {
    PriceQuote quote(String sku, int quantity);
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

Place `CatalogPrices`, `PriceQuote`, and `UnknownSkuException` in `catalog`'s base package so they belong to the module API under default conventions. In production, error codes and currency semantics are contract clauses that must remain stable.

### 3.2. Validated Configuration

```java
// src/main/java/com/example/shop/catalog/internal/CatalogPriceProperties.java
package com.example.shop.catalog.internal;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "shop.catalog")
public record CatalogPriceProperties(
    @NotBlank String currency,
    @Min(1) long unitPriceMinor
) {
}
```

```java
// src/main/java/com/example/shop/catalog/internal/CatalogConfiguration.java
package com.example.shop.catalog.internal;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(CatalogPriceProperties.class)
class CatalogConfiguration {
}
```

`@ConfigurationProperties` must be registered as a bean; here `@EnableConfigurationProperties` handles that. With `spring-boot-starter-validation`, `@Validated` guards two preconditions: non-blank currency and positive unit price. The example uses **120000 VND per SKU-1**; tests supply this explicitly.

### 3.3. Real Provider Implementation

```java
// src/main/java/com/example/shop/catalog/internal/CatalogPricing.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogPrices;
import com.example.shop.catalog.PriceQuote;
import com.example.shop.catalog.UnknownSkuException;
import org.springframework.stereotype.Service;

@Service
class CatalogPricing implements CatalogPrices {

    private final CatalogPriceProperties config;

    CatalogPricing(CatalogPriceProperties config) {
        this.config = config;
    }

    @Override
    public PriceQuote quote(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                "SKU and quantity must be valid");
        }

        if (!"SKU-1".equals(sku)) {
            throw new UnknownSkuException(sku);
        }

        long total = Math.multiplyExact(
            config.unitPriceMinor(), quantity);

        return new PriceQuote(
            sku,
            quantity,
            config.currency(),
            config.unitPriceMinor(),
            total);
    }
}
```

Because `Math.multiplyExact` is used, multiplication never silently overflows `long`. In a real product with many SKUs, you need a data source and tests for that source. **Never conclude that this in-memory class tested schemas/transactions/databases.**

## 4. `orders` Consumer Code and Module Boundaries

`orders` uses `catalog`'s API and publishes its own event.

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

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(
    String orderId,
    String sku,
    int quantity,
    String currency,
    long totalMinor
) {
}
```

```java
// src/main/java/com/example/shop/orders/OrderPlacementService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogPrices;
import com.example.shop.catalog.PriceQuote;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final CatalogPrices catalog;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(
            CatalogPrices catalog,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.events = events;
    }

    public OrderReceipt place(
            String orderId, String sku, int quantity) {

        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "Order ID must not be blank");
        }

        PriceQuote quote = catalog.quote(sku, quantity);

        events.publishEvent(new OrderPlaced(
            orderId,
            quote.sku(),
            quote.quantity(),
            quote.currency(),
            quote.totalMinor()));

        return new OrderReceipt(
            orderId,
            quote.currency(),
            quote.totalMinor());
    }
}
```

This class intentionally has **no repository or `@Transactional`**. It demonstrates contracts `ORD-01/02` for a service and domain publication, **without** claiming orders were saved to a database, committed, or sent to Kafka.

Place dependency metadata on the calling module:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.orders;
```

`orders` may import `catalog.CatalogPrices` and `catalog.PriceQuote`; it must not depend on `catalog.internal.CatalogPricing`. `allowedDependencies` is an architectural constraint, **not** something causing Spring to auto-load the provider in every `@ApplicationModuleTest`.

## 5. Turning `ARCH-01` into an Architecture Test

We need a test **independent of Mockito and not requiring full application bootstrap**.

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void modulesRespectDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` inspects the application module model recognized by Spring Modulith, including public/internal boundary violations, disallowed dependencies, and cycles per declared rules.

**Mutation proving the gate:** intentionally have `orders` import `catalog.internal.CatalogPricing`. If the type has visibility allowing Java compilation, `verify()` must catch the public API violation under the default module model. Do not open internal APIs or loosen `allowedDependencies` to "fix" the test; move genuinely needed behavior into an intentionally exposed API.

What the test does **not** prove: accurate price computation, accurate event payloads, property binding, or Kafka/database operation. Those assertions belong to the subsequent tests.

## 6. Turning `CAT-01/02/03` into Provider Module Tests

Provider tests must run the **real `CatalogPricing`**, never mocking `CatalogPrices`. Supply transparent input properties with `@TestPropertySource`.

```java
// src/test/java/com/example/shop/catalog/CatalogProviderContractTest.java
package com.example.shop.catalog;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
@TestPropertySource(properties = {
    "shop.catalog.currency=VND",
    "shop.catalog.unit-price-minor=120000"
})
class CatalogProviderContractTest {

    @Autowired
    CatalogPrices catalog;

    @Test
    void cat01_returnsExactQuote() {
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
    void cat03_rejectsUnknownSkuWithPublicException() {
        assertThatThrownBy(() ->
            catalog.quote("MISSING", 1))
            .isInstanceOf(UnknownSkuException.class);
    }
}
```

Readable **Arrange–Act–Assert** structure:

- **Arrange:** `@TestPropertySource` sets exact price; `CatalogPriceProperties` bean is validated.
- **Act:** invoke `CatalogPrices` through the real provider Spring bean.
- **Assert:** verify complete return values and public error types.

This test turns red if a developer changes `totalMinor` to another unit, returns `null` for unknown SKUs, or accidentally excludes `CatalogPricing` from component scanning. That is a **provider contract test**—far more trustworthy than writing `willReturn(new PriceQuote(...))` in a stub and assuming the provider is right.

**Classpath requirements:** compatible Spring Boot Test, Spring Modulith Test, Jakarta Bean Validation provider, JUnit, and AssertJ. Without a validation provider, certain negative configuration contracts will not execute properly.

## 7. Turning `ORD-01/02` into Consumer Module Tests with `PublishedEvents`

The test lives in package `orders`. In `STANDALONE`, the `catalog` module is not loaded; we mock **the provider's public port** to run real `OrderPlacementService`.

```java
// src/test/java/com/example/shop/orders/OrdersConsumerContractTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogPrices;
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
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest
class OrdersConsumerContractTest {

    @Autowired
    OrderPlacementService orders;

    @MockitoBean
    CatalogPrices catalog;

    @Test
    void ord01_returnsReceiptAndPublishesExactEvent(
            PublishedEvents events) {

        given(catalog.quote("SKU-1", 2))
            .willReturn(new PriceQuote(
                "SKU-1", 2, "VND",
                120000L, 240000L));

        OrderReceipt result =
            orders.place("ORD-1", "SKU-1", 2);

        assertThat(result).isEqualTo(
            new OrderReceipt("ORD-1", "VND", 240000L));

        verify(catalog).quote("SKU-1", 2);

        assertThat(events.ofType(OrderPlaced.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-1");
                assertThat(event.sku())
                    .isEqualTo("SKU-1");
                assertThat(event.quantity())
                    .isEqualTo(2);
                assertThat(event.currency())
                    .isEqualTo("VND");
                assertThat(event.totalMinor())
                    .isEqualTo(240000L);
            });
    }

    @Test
    void ord02_doesNotPublishSuccessOnProviderFailure(
            PublishedEvents events) {

        given(catalog.quote("MISSING", 1))
            .willThrow(new UnknownSkuException("MISSING"));

        assertThatThrownBy(() ->
            orders.place("ORD-2", "MISSING", 1))
            .isInstanceOf(UnknownSkuException.class);

        assertThat(events.ofType(OrderPlaced.class))
            .isEmpty();
    }

    @Test
    void badOrderIdIsRejectedBeforeCallingCatalog(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.place("", "SKU-1", 1))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(catalog);
        assertThat(events.ofType(OrderPlaced.class))
            .isEmpty();
    }
}
```

`@MockitoBean` belongs to Spring Framework 6.2+; on older stacks use compatible `@MockBean`. Test bean override and mock reset behavior must match your version; this example assumes Spring Test's default reset management between tests.

**What this test protects:**

- Real `OrderPlacementService` processes quotes and errors.
- `OrderPlaced` has all exact fields and appears only on the success branch.
- Validation failures never invoke the provider.
- The `orders` module does not depend on `catalog`'s implementation to test its own behavior.

**What it does not protect:** whether real `CatalogPricing` returns right prices, what was written to a DB, whether transactions committed, or whether events were externalized. `PublishedEvents` records **domain events published inside the Spring context**, not Kafka delivery confirmation.

## 8. Turning `INT-01` into a Real Two-Module Integration Test

We need a test without mocking `CatalogPrices` to catch cases where individual modules pass yet fail the contract when wired together.

```java
// src/test/java/com/example/shop/orders/OrdersCatalogIntegrationTest.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
@TestPropertySource(properties = {
    "shop.catalog.currency=VND",
    "shop.catalog.unit-price-minor=120000"
})
class OrdersCatalogIntegrationTest {

    @Autowired
    OrderPlacementService orders;

    @Test
    void int01_callerWorksWithRealProvider(
            PublishedEvents events) {

        OrderReceipt receipt =
            orders.place("ORD-IT-1", "SKU-1", 2);

        assertThat(receipt).isEqualTo(
            new OrderReceipt(
                "ORD-IT-1", "VND", 240000L));

        assertThat(events.ofType(OrderPlaced.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-IT-1");
                assertThat(event.totalMinor())
                    .isEqualTo(240000L);
            });
    }
}
```

Because `orders` **directly** depends on `catalog.CatalogPrices`, `BootstrapMode.DIRECT_DEPENDENCIES` loads the target module and its direct dependencies per the Modulith model. Both real `CatalogPricing` and real `CatalogPriceProperties` are active; there is no `@MockitoBean CatalogPrices`.

Three tests serve distinct roles:

| Test | `orders` Service | `catalog` Service | Evidence |
| --- | --- | --- | --- |
| Provider contract | Not loaded | **Real** | Provider upholds its contract |
| Consumer contract | **Real** | Public port mocked | Caller handles promised outcomes |
| Cross-module integration | **Real** | **Real** | Both modules work together |

Bugs in interfaces, bean registration, property binding, or real provider values surface in integration tests. Never switch every test to `ALL_DEPENDENCIES` just to clear missing beans; identify the exact dependencies required for the contract.

## 9. Turning `CFG-01` into a Negative Startup Test

An `@ApplicationModuleTest` class with intentionally bad properties usually dies **before running any JUnit method**. That is a poor way to assert "startup must fail as contracted." Use `ApplicationContextRunner` to inspect context creation outcomes inside assertions.

```java
// src/test/java/com/example/shop/catalog/CatalogConfigurationContractTest.java
package com.example.shop.catalog;

import com.example.shop.catalog.internal.CatalogPriceProperties;
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class CatalogConfigurationContractTest {

    private final ApplicationContextRunner runner =
        new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(
                ValidationAutoConfiguration.class))
            .withUserConfiguration(PropertiesOnly.class);

    @Test
    void cfg01_validValuesBindCorrectly() {
        runner.withPropertyValues(
            "shop.catalog.currency=VND",
            "shop.catalog.unit-price-minor=120000"
        ).run(context -> {
            assertThat(context.getStartupFailure()).isNull();

            CatalogPriceProperties properties =
                context.getBean(CatalogPriceProperties.class);

            assertThat(properties.currency()).isEqualTo("VND");
            assertThat(properties.unitPriceMinor())
                .isEqualTo(120000L);
        });
    }

    @Test
    void cfg01_missingCurrencyFailsAtBootstrap() {
        runner.withPropertyValues(
            "shop.catalog.unit-price-minor=120000"
        ).run(context ->
            assertThat(context.getStartupFailure()).isNotNull());
    }

    @Test
    void cfg01_zeroPriceFailsAtBootstrap() {
        runner.withPropertyValues(
            "shop.catalog.currency=VND",
            "shop.catalog.unit-price-minor=0"
        ).run(context ->
            assertThat(context.getStartupFailure()).isNotNull());
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(
        CatalogPriceProperties.class)
    static class PropertiesOnly {
    }
}
```

**Two explicit boundaries:**

- This runner only binds and validates `CatalogPriceProperties`. It does **not** prove the `CatalogPricing` bean is scanned or `orders` injects the provider properly; `CatalogProviderContractTest` and `OrdersCatalogIntegrationTest` cover that.
- The test requires `spring-boot-starter-validation` or a compatible Bean Validation provider; if missing, fix dependencies rather than deleting negative assertions.

This turns the clause "missing currency or invalid unit price must fail fast" into an automated check rather than discovering it during CI/production startup.

### What About Transactions, Databases, and External Events?

The demo application **has no database or transaction boundaries yet**. Therefore, never attribute promises like "committed" or "sent to Kafka" to the tests above. When extending the system:

| New Contract | Test to Add | Observable Assertion |
| --- | --- | --- |
| `DB-01`: orders persist durably | JPA/repository with Postgres Testcontainers | Record readable **after commit**; absent after rollback |
| `TX-01`: listener runs only after commit | `TransactionTemplate`/`TestTransaction` + listener probe | `AFTER_COMMIT` callback runs after commit, never after rollback |
| `EVT-02`: event is externalized | Kafka producer/broker integration | Topic, key, payload, acknowledgement per contract |
| `DEL-01`: replay creates no duplicate side effects | Consumer DB/idempotency integration | Resending one event ID never duplicates business effects |

Using `@TransactionalEventListener(phase = AFTER_COMMIT)` does not create durable publication records on its own; `@ApplicationModuleListener` or the event publication registry also requires proper dependencies/backends/recovery semantics. A dedicated test must execute a **real commit or rollback** when contracts involve transactions. Green `PublishedEvents` is no substitute.

In JPA tests, calling `repository.save(...)` does not mean SQL committed; you may need flush/clear and reading in a new transaction. Likewise, `verify(kafkaTemplate).send(...)` is not broker acknowledgement. **Only build gates for layers your code actually contains, and place proper integration tests as contracts expand.**

## 10. Promoting Tests into CI Quality Gates

A strong test suite is useless if it does not run before merging or gets skipped when failures appear.

### 10.1. Dependencies and Test Runner Configuration

With Gradle and a version-managed Spring Boot/Modulith combination, dependencies might look like:

```groovy
dependencies {
    implementation "org.springframework.modulith:spring-modulith-starter-core"
    implementation "org.springframework.boot:spring-boot-starter-validation"

    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.modulith:spring-modulith-starter-test"
}

tasks.named("test") {
    useJUnitPlatform()
}
```

This is a **dependency sample**, not a `build.gradle` edit in this task. Projects must use aligned Spring Boot BOM/Spring Modulith BOM versions to avoid version mixing. `@MockitoBean` requires Spring Framework 6.2+; on older stacks, adjust annotations and dependencies accordingly.

Gradle pipeline command:

```bash
./gradlew test
```

This script may not exist in every repository: if the project uses Maven, use Maven Surefire/Failsafe and the appropriate lifecycle. **No build steps were executed while writing this lesson.**

### 10.2. Mapping Contract IDs to Tests and Mandatory Conditions

| CI Gate | Test | Contract |
| --- | --- | --- |
| Architecture | `ModuleArchitectureTest` | `ARCH-01` |
| Provider behavior | `CatalogProviderContractTest` | `CAT-01/02/03` |
| Consumer behavior/event | `OrdersConsumerContractTest` | `ORD-01/02` |
| Cross-module integration | `OrdersCatalogIntegrationTest` | `INT-01` |
| Invalid config | `CatalogConfigurationContractTest` | `CFG-01` |
| DB/transaction (when present) | Testcontainers/transaction integration | `DB-01/TX-01` |
| Messaging (when present) | Broker + consumer contracts | `EVT-02/DEL-01` |

In code review, minimum merge criteria are: clean compile, green architecture gate, green provider/consumer module tests, and green selected integration. For real systems with DB/Kafka, corresponding integration gates must run before release; never leave them permanently `@Disabled`.

### 10.3. Verifying Tests Have "Teeth" Using Mutations

| Intentional Bad Edit | Gate That Must Turn Red |
| --- | --- |
| `orders` imports `catalog.internal` | `ModuleArchitectureTest` |
| Provider returns total 120000 instead of 240000 | `CatalogProviderContractTest` and `OrdersCatalogIntegrationTest` |
| Provider returns `null` for missing SKU | Provider/consumer error contracts; cross-module if negative case added |
| `orders` publishes `OrderPlaced` before calling catalog | `OrdersConsumerContractTest` negative path |
| `orders` publishes two success events | `singleElement()` assertion in consumer/integration tests |
| Remove `@EnableConfigurationProperties` | Provider/integration bootstrap |
| `unitPriceMinor=0` bypasses validation | `CatalogConfigurationContractTest` |
| External event changes schema while consumers exist | Added producer/consumer wire contract gates |

**Evidence note:** a consumer test using Mockito to throw `UnknownSkuException` will **not automatically fail** if the real provider switches to returning `null`; the provider contract test must catch that bug. When proving cross-module error handling, add a negative integration test with the real provider.

## 11. Practice Exercises and Completion Checklist

### Exercise 1 — Adding Contract `CAT-04`

Set the requirement: **total price calculation must never overflow**. Given a sufficiently large `unitPriceMinor` and quantity 2, `Math.multiplyExact` throws `ArithmeticException` instead of returning a negative total.

Add a provider test with suitable unit-price test properties in a dedicated context or test the pricing calculation with controllable fixtures. **Do not** cram an overflow price into the test expecting `120000`, as that couples scenarios together. Explicitly state the desired public exception type (keeping `ArithmeticException` or mapping to a domain exception) before implementing.

### Exercise 2 — Adding a Negative Integration Case

Inside `OrdersCatalogIntegrationTest`, add:

```java
@Test
void missingSkuMustNotPublishOrderPlaced(
        PublishedEvents events) {

    assertThatThrownBy(() ->
        orders.place("ORD-IT-2", "MISSING", 1))
        .isInstanceOf(UnknownSkuException.class);

    assertThat(events.ofType(OrderPlaced.class))
        .isEmpty();
}
```

Place this method **inside the integration test class from Section 8** and add imports:

```java
import com.example.shop.catalog.UnknownSkuException;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
```

This is a small yet valuable addition: it calls the **real provider** and verifies the consumer emits no success event when the provider rejects.

### Exercise 3 — Swapping Implementation Without Breaking Contracts

Replace `CatalogPricing` with an implementation querying a real repository. Keep `CatalogPrices`, `PriceQuote`, `UnknownSkuException`, and tests `CAT-01/02/03` intact. Then:

- Re-run provider/consumer/cross-module tests to catch behavioral regressions.
- Add database integration tests with schemas/migrations and `SKU-1` priced at 120000 if using JPA.
- Never mock the repository in tests claiming to verify SQL.
- If transactions or post-commit events exist, add matching commit/rollback tests.
- Run `ApplicationModules.verify()` to guarantee consumers never directly import internal repositories.

### Definition of Done Checklist

- [ ] Every clause has a contract ID, owner, input conditions, observable outcomes, and responsible test.
- [ ] Both positive and negative cases exist for key failure paths.
- [ ] Provider contract tests execute the real implementation without mocking the service under test.
- [ ] Consumer module tests run the real caller and mock only external module APIs.
- [ ] `PublishedEvents` asserts **payload and count**, not merely `isNotEmpty()`.
- [ ] Selected cross-module tests run without mocking the provider.
- [ ] `ApplicationModules.verify()` runs as an independent gate.
- [ ] Missing/invalid configurations have negative bootstrap tests.
- [ ] When using DB/transactions/Kafka, integration tests assert actual commits/acks instead of inferring from Mockito.
- [ ] Test fixtures are explicit and independent of developer machine state.
- [ ] Required CI checks actually run and fail merges/releases when contracts break.

**Remember:** turning an architectural contract into automated tests means translating **"what the module must do"** into **"what JUnit must observe and when it must fail."** `ApplicationModules.verify()` preserves dependency boundaries; `@ApplicationModuleTest` preserves provider/caller behavior; `PublishedEvents` preserves domain publication; selected integration preserves real collaboration; bootstrap/DB/broker tests verify runtime commitments where applicable. Only a traceable, ID-backed set of checks enforced in CI becomes an effective **anti-regression quality gate**.
