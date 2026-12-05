# Choosing a Module with Easily Verifiable Boundaries

During **Refactoring an existing app**, breaking a long-lived monolith into application modules often stalls when teams start with the largest or most entangled business area. A more practical approach is **picking a module first that is small enough, has a clear responsibility, and produces observable behavior**. That first module becomes the template for applying the same design, verification, and testing approach to harder areas.

This lesson belongs to **SPRING_MODULITH_VERIFICATION_TESTING**, aiming to build skills in verifying Spring Modulith boundaries with `ApplicationModules` and inter-module dependency rules; testing modules with `@ApplicationModuleTest`; cross-checking results via events, databases, and integration; and establishing CI quality gates to prevent invalid dependencies or regressions.

**Expected outcome:** you select **one concrete module** with verifiable reasoning, define its API and internal implementation, write illustrative Java/JUnit tests, prove the module's boundaries through tests, and have a checklist to decide when to expand the refactoring.

## 1. What does "easily verifiable" mean in a legacy application?

An easily verifiable module is not necessarily a module with only a handful of classes. What matters is whether its boundary invariants can be stated and tested:

1. **One clear business responsibility:** you can describe the module in a single sentence, such as "manages product information available for sale."
2. **Small public API:** other modules use meaningful business operations or DTOs rather than accessing internal repositories/entities.
3. **Few outgoing dependencies:** the module does not need to know many other modules to perform its core job.
4. **Owned data:** the module's tables or records have clear update rules and are not mutated directly from scattered places.
5. **Observable outcomes:** tests can assert return values, data changes, or published events.
6. **Buildable fixtures:** tests require few external services, modest datasets, and minimal unrelated configuration.

Do not confuse **incoming dependencies** into a module with **outgoing dependencies** from a module. A module called by many consumers can still be an ideal first candidate if it exposes a stable API and rarely depends back on those callers.

For example, many order flows use `catalog` to look up products, yet `catalog` has no need to know `orders`, `billing`, or `inventory`. That dependency direction is easy to explain and easy to verify.

## 2. Establish module selection criteria before moving packages

To avoid choosing by gut feeling, score each criterion on a **0–2** scale. This is a practical rubric for this lesson, **not an official Spring Modulith scoring rule**.

| Criterion | 0 points: hard | 1 point: medium | 2 points: easy |
| --- | --- | --- | --- |
| Business ownership | Responsibilities span multiple domains | Mostly clear with exceptions | One clear domain |
| Outgoing dependencies | Many modules and cycles | A few necessary modules | None or very few |
| API and internal code | Hard to separate | Separable via small refactoring | Small, stable public contract |
| Data and transactions | Multi-module writes, long transactions | A few cross-module transactions | Clear data ownership and testable |
| Test fixture difficulty | Many external systems, complex fixtures | Some mocks/containers needed | Local tests with minimal fixtures |

The maximum score is **10**. You can use `8–10` as priority to try first, `5–7` for candidates needing extra refactoring, and `0–4` to defer; these are only **internal discussion thresholds**, not official pass/fail rules.

When scoring, record **evidence** beside each number: which imports create dependencies, which tables other modules write, which external services must run, and which APIs are used. Without evidence, mark "unknown" instead of awarding high scores.

A high-scoring module must still fit business priorities: if changing it carries unacceptable operational risk, pick another candidate that is safer to roll out.

## 3. Map current dependencies while preserving evidence

Suppose `ShopApplication` resides in `com.acme.shop`, with top-level packages:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
├── orders
├── inventory
└── billing
```

Under Spring Modulith's default detection, direct packages below the application root package are modeled as application modules. If the project customizes module detection, verify against the actual configuration.

Sketch relationships in the direction **consumer module → provider module**:

```mermaid
flowchart LR
    O["orders"] --> C["catalog"]
    O --> I["inventory"]
    O --> B["billing"]
    I --> B
    B --> O
```

This example graph shows:

- `orders → catalog` is how `orders` looks up products via `catalog`.
- `catalog` currently has **no outgoing edges**, making independent testing easier.
- `orders → billing → orders` is a cycle elsewhere in the system to tackle later.

**Never infer the true graph solely from a package diagram.** Trace static dependencies in code: types in method signatures, fields, constructors, inheritance, annotations, and calls. For data-level or HTTP links, inspect runtime flows too, since not every dependency appears in the Java type graph.

A guiding rule when selecting candidates: **do not wait for the entire system to be spotless before testing the first module's behavior**. Start with an isolated module test while logging global architectural violations as backlog items. The `ApplicationModules.verify()` test must still honestly reflect the state of the whole application.

## 4. Compare candidates and choose `catalog`

The table below is a **hypothetical assessment for the illustrative app**, showing how to reason; real scores must be verified against your project's code and data:

| Candidate | Hypothetical observation | Assessment | Decision |
| --- | --- | --- | --- |
| `catalog` | Small lookup API, dedicated data, calls no other business modules | Easily verifiable | **Select as first module** |
| `orders` | Orchestrates multiple flows, calls inventory/billing, participates in cycle | High risk | Defer until refactoring pattern is proven |
| `inventory` | Manages stock holds, concurrency, and critical transactions | Medium/high complexity | Needs additional concurrency and rollback tests |
| `billing` | Payment provider integrations, error handling, retries | High complexity | Needs dedicated integration environment |
| `common` | Mixes utilities with business types from many places | Unclear ownership | **Do not treat as a template business module** |

`catalog` is chosen because its boundary can be stated concisely:

> The `catalog` module owns product information. Other modules only read and request product changes through its public API; no other module directly accesses `catalog`'s entities or repositories.

This decision must be confirmed by three tests: **can the API be constrained**, **do module-scoped tests run**, and **does architectural verification catch boundary violations**.

Verifiability is a testable property—it cannot be assumed just because a package has a clean name or few files.

## 5. Design the external API and internal implementation

Place public types in the `catalog` root package; put persistence and internal business logic in `catalog.internal`.

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── catalog/
│   ├── ProductCatalog.java
│   ├── ProductView.java
│   ├── ProductDeactivated.java
│   └── internal/
│       ├── ProductEntity.java
│       ├── ProductRepository.java
│       └── JpaProductCatalog.java
├── orders/
├── inventory/
└── billing/
```

`catalog`'s API exposes only what other modules need:

**`catalog/ProductCatalog.java`**

```java
package com.acme.shop.catalog;

import java.util.Optional;

public interface ProductCatalog {

    Optional<ProductView> findBySku(String sku);

    void deactivate(String sku);
}
```

**`catalog/ProductView.java`**

```java
package com.acme.shop.catalog;

public record ProductView(
        String sku,
        String displayName,
        boolean active
) {
}
```

**`catalog/ProductDeactivated.java`**

```java
package com.acme.shop.catalog;

public record ProductDeactivated(String sku) {
}
```

`ProductCatalog` is the business contract, `ProductView` is an immutable DTO, and `ProductDeactivated` is the public event emitted when a product is deactivated. All three sit in the module's root package; none expose `JpaRepository` or JPA entities.

In Spring Modulith's default layout, a module's root package is its default API, while sub-packages like `internal` are not automatically exposed to other modules. If your project uses named interfaces, verify them explicitly; **never turn all of `internal` into API just to make tests pass**.

`orders` can call `ProductCatalog.findBySku(...)`. It should never import `com.acme.shop.catalog.internal.ProductRepository` or `ProductEntity`. This rule forms a concrete boundary so `ApplicationModules.verify()` catches violations.

## 6. Implement internals minimal enough to test

The example below uses Spring Data JPA and application events. Files in `catalog.internal` serve only the `catalog` module.

**`catalog/internal/ProductEntity.java`**

```java
package com.acme.shop.catalog.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "catalog_product")
class ProductEntity {

    @Id
    private String sku;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(nullable = false)
    private boolean active;

    protected ProductEntity() {
    }

    ProductEntity(String sku, String displayName, boolean active) {
        this.sku = sku;
        this.displayName = displayName;
        this.active = active;
    }

    String sku() {
        return sku;
    }

    String displayName() {
        return displayName;
    }

    boolean active() {
        return active;
    }

    void deactivate() {
        this.active = false;
    }
}
```

**`catalog/internal/ProductRepository.java`**

```java
package com.acme.shop.catalog.internal;

import org.springframework.data.jpa.repository.JpaRepository;

interface ProductRepository extends JpaRepository<ProductEntity, String> {
}
```

**`catalog/internal/JpaProductCatalog.java`**

```java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.ProductCatalog;
import com.acme.shop.catalog.ProductDeactivated;
import com.acme.shop.catalog.ProductView;
import java.util.NoSuchElementException;
import java.util.Optional;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class JpaProductCatalog implements ProductCatalog {

    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    JpaProductCatalog(
            ProductRepository repository,
            ApplicationEventPublisher events
    ) {
        this.repository = repository;
        this.events = events;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<ProductView> findBySku(String sku) {
        return repository.findById(sku)
                .map(product -> new ProductView(
                        product.sku(),
                        product.displayName(),
                        product.active()));
    }

    @Override
    @Transactional
    public void deactivate(String sku) {
        ProductEntity product = repository.findById(sku)
                .orElseThrow(() -> new NoSuchElementException(
                        "Unknown product: " + sku));

        product.deactivate();
        events.publishEvent(new ProductDeactivated(sku));
    }
}
```

This code deliberately keeps the candidate simple: one repository owning one table, one service implementing one public interface, and an event published within the transaction. Real production code needs explicit idempotency rules if `deactivate` is called repeatedly, authorization checks, and confirmation of whether business requirements actually call for an event. Not every module needs to emit events.

**Prerequisites to run the example:** the project includes Spring Boot, Spring Data JPA, Jakarta Persistence, database/schema configuration for `catalog_product`, and the appropriate Spring Modulith dependency. If using Flyway/Liquibase migrations, manage schema via migrations; this example does not assume JPA auto-creates tables in production.

## 7. Add architectural verification with `ApplicationModules`

Create a JUnit 5 test in the application's root package:

**`src/test/java/com/acme/shop/ArchitectureVerificationTests.java`**

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void modulesRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class in `com.acme.shop`. `verify()` analyzes the application modules model and verifies constraints supported by Spring Modulith, notably **no dependency cycles**, **no illegal access past module APIs**, and **no violations of declared dependency restrictions**.

Important note: **`verify()` checks the architecture of all detected modules, not only `catalog`.** If `orders` and `billing` still have a cycle, the global test can fail even when `catalog` has spotless boundaries. Do not misread that global failure as "`catalog` cannot be tested."

Rollout approach for legacy apps:

1. Run `verify()` to record a **baseline** of existing violations.
2. Separate violations directly involving `catalog` from violations in other modules.
3. Remove imports from `catalog` to other modules lacking business justification; move legitimate contracts to their proper owners' APIs.
4. Write `catalog` tests at module scope and make them pass.
5. Continue resolving remaining cycles so `verify()` can become a green, mandatory gate for the whole application.

Never disable `verify()` outright, dump all types into root packages, or arbitrarily add `allowedDependencies` to hide violations. `@ApplicationModule(allowedDependencies = …)` adds rules about **permitted dependencies**; it does not break cycles automatically.

## 8. Test the chosen module itself with `@ApplicationModuleTest`

An `@ApplicationModuleTest` placed in package `com.acme.shop.catalog` bootstraps module scope as supported by Spring Modulith. It practically confirms `catalog`'s core can run with its own components without standing up all other modules.

The example below checks **database**, **API contract**, and **published events**:

**`src/test/java/com/acme/shop/catalog/CatalogModuleTests.java`**

```java
package com.acme.shop.catalog;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@Transactional
class CatalogModuleTests {

    @Autowired ProductCatalog catalog;
    @Autowired JdbcTemplate jdbc;

    @Test
    void returnsProductThroughItsPublicApi() {
        insertProduct("SKU-101", "Notebook", true);

        assertThat(catalog.findBySku("SKU-101"))
                .contains(new ProductView("SKU-101", "Notebook", true));
    }

    @Test
    void publishesEventWhenProductIsDeactivated(
            PublishedEvents publishedEvents
    ) {
        insertProduct("SKU-202", "Fountain pen", true);

        catalog.deactivate("SKU-202");

        assertThat(catalog.findBySku("SKU-202"))
                .contains(new ProductView("SKU-202", "Fountain pen", false));

        assertThat(publishedEvents.ofType(ProductDeactivated.class))
                .anySatisfy(event ->
                        assertThat(event.sku()).isEqualTo("SKU-202"));
    }

    private void insertProduct(
            String sku,
            String displayName,
            boolean active
    ) {
        jdbc.update(
                "insert into catalog_product " +
                "(sku, display_name, active) values (?, ?, ?)",
                sku, displayName, active);
    }
}
```

Because these tests carry `@Transactional`, data written inside the test transaction normally rolls back after each test. Run them against a **dedicated test database** with an entity-compatible schema—configured via H2, Testcontainers, or the project's test environment. Never run against production databases. If schemas come from migrations, migrations must run in the test context.

`PublishedEvents` verifies that `ProductDeactivated` was published with the right payload. **It does not prove an async after-commit listener succeeded.** In fact, test transaction rollback can prevent after-commit listeners from running at all. Listener verification belongs in dedicated integration tests.

When a module requires modules it directly depends on, Spring Modulith lets you widen test scope with:

```java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
```

Since `catalog` has no outgoing dependencies, stick with the default configuration to keep tests lean. Raising bootstrap mode makes sense only when a test scenario requires extra modules; it never fixes broken architecture.

## 9. Distinguish three layers of evidence: boundaries, data, integration

An "easily verifiable" module needs **evidence matched to each claim**:

| Question | Verification tool | Valid conclusion |
| --- | --- | --- |
| Are there cycles or invalid API accesses? | `ApplicationModules.of(...).verify()` | Static module-level dependencies satisfy active rules |
| Does the module bootstrap itself and honor its API? | `@ApplicationModuleTest` + JUnit | Module contracts execute properly within configured scope |
| Do operations read/write the right tables? | Module test with real test DB | Mappings, queries, and local transactions meet expectations |
| Was the event published with the right payload? | `PublishedEvents` | Producer emitted the expected event |
| Did after-commit listeners and other modules process it? | Integration test with real commit + outcome observation | Runtime collaboration reaches the expected final state |

If `ProductDeactivated` is consumed by another module via `@ApplicationModuleListener`, you need an integration test with **an actually committed transaction**, the consumer bootstrapped, and observable state checked in the consumer's database or API. For asynchronous handling, await a completion condition within a bounded timeout, such as with Awaitility; avoid fixed `Thread.sleep(...)` calls.

An **integration-oriented** JUnit pattern, applicable only once the project has `SearchIndexProbe` and matching fixtures:

```java
@Test
void consumerEventuallyObservesDeactivation() {
    // Fixtures must be saved/committed before the operation under test.
    transactions.executeWithoutResult(status ->
            catalog.deactivate("SKU-303"));

    await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                    assertThat(searchIndex.isInactive("SKU-303"))
                            .isTrue());
}
```

Here `transactions` is `TransactionTemplate`, `searchIndex` is an API observing consumer state, and `await()` comes from Awaitility; **this is a skeleton requiring real implementations**, not a copy-paste standalone test. Use `@SpringBootTest` or an integration setup ensuring the real consumer boots.

Even when static architecture tests are green, hidden dependencies via direct queries against `catalog_product` from other modules, HTTP calls, message brokers, or reflection still need extra checks. Spring Modulith does not replace evaluating data ownership and runtime communication.

## 10. Fix failures at the exact boundary where they occur

After picking `catalog`, all of these outcomes provide actionable feedback:

| Test result | Likely cause | How to handle |
| --- | --- | --- |
| `verify()` reports `orders` accessing `catalog.internal` | External module uses internal entity/repository | Switch consumer to `ProductCatalog`/`ProductView` |
| `verify()` reports cycle unrelated to `catalog` | Legacy cycle in another business area | Record baseline and fix cycle edges; do not blame `catalog` |
| `@ApplicationModuleTest` fails to create beans | Service needs out-of-scope dependency or missing auto-config | Inspect constructors, APIs, datasource, and test mode; do not widen context blindly |
| DB test turns red | Schema/fixture mismatch or bad mapping | Run test migrations, verify transaction and seed data |
| `PublishedEvents` green yet consumer never updates | Listener not loaded, commit did not happen, async/retry error | Write integration test with real commit and assert final state |
| Module test passes only when booting entire app | Unclear boundaries or tightly coupled test setup | Trace specific dependencies and put contracts in the right place |

During refactoring, record **before → after** for each deliberate change. For example:

- Before: `orders` imported `catalog.internal.ProductEntity` and read its fields.
- After: `orders` calls `ProductCatalog.findBySku` and receives `ProductView`.
- Evidence: `CatalogModuleTests` passes; architectural checks show zero API access violations on this edge; `orders` business tests still verify lookup behavior.

Not every warning is solved by adding abstractions. Create interfaces, events, or orchestration modules only when they express an owned business contract and genuinely reduce coupling.

## 11. Handover checklist for the first module and CI quality gates

Check off these items when submitting the `catalog` module in a pull request:

- [ ] One-sentence module responsibility description and explicit list of **out-of-scope** functions.
- [ ] Candidate scoring table backed by import, API, database, and fixture evidence; selection agreed upon.
- [ ] Application root package and Spring Modulith module detection behavior verified.
- [ ] Small API in package `catalog` exposing only required contracts; entities/repositories in `internal`.
- [ ] Zero direct imports from other modules into `catalog.internal` and zero unjustified reverse dependencies from `catalog`.
- [ ] `ApplicationModules.verify()` exists and any remaining global violations are understood.
- [ ] `@ApplicationModuleTest` runs with small fixtures, asserting both return values and persisted data.
- [ ] If events exist, `PublishedEvents` checks payloads; post-commit consumers have separate integration tests where needed.
- [ ] Critical failure paths tested: missing SKU, duplicate calls, DB constraints, update errors.
- [ ] CI runs architecture tests and module/integration tests at appropriate levels; every gate has explicit pass criteria.

Example commands for a Maven Wrapper project:

```bash
./mvnw -B -Dtest=CatalogModuleTests test
./mvnw -B -Dtest=ArchitectureVerificationTests test
```

For a Gradle project:

```bash
./gradlew test --tests "*CatalogModuleTests"
./gradlew test --tests "*ArchitectureVerificationTests"
```

While the system **still has global architectural violations**, the second command is expected to stay red. The team must track and resolve the baseline to promote it to a mandatory quality gate; never declare the whole app clean simply because `catalog`'s isolated tests pass. If CI already requires a green global gate, resolve existing cycles before enabling merge blocking.

**45–60 minute exercise:** Pick one small module in an existing application, build the scoring table from section 2, and draw its dependency graph. Separate at least one public API from its internal implementation, write an `@ApplicationModuleTest` checking database or business results, then intentionally add an import from another module into `internal` to confirm `verify()` catches the violation. After removing the illegal import, re-run tests and record the results.

**Completion criteria:** you have **one evidence-backed module selection**, clear API/internal boundaries, isolated module tests at the right scope, an accurate grasp of `ApplicationModules.verify()`'s scope, and a concrete path into CI checks. Thus selecting the first module becomes a verifiable engineering decision rather than cosmetic package shuffling.
