# Determining Whether the Goal Is Structural or Behavioral Verification

A team is modifying the `orders` module of a Spring Modulith application. The pull request has two changes: a service begins using a type in `catalog.internal`, and the quoting rule changes from "accept only when sufficient stock is available" to "accept even when stock is short." The two bugs require **two different types of verification**. The first bug can be detected by analyzing relationships between modules without running the quoting flow; the second is only exposed when executing business logic with intentional data.

That is the testing strategy question: **is the current goal structural verification or behavioral verification?** Classifying correctly helps select the right assertions, Spring context scope, test data, and CI placement. Misclassification typically leads to one of two outcomes: tests pass without protecting the intended invariant, or tests become heavy/flaky because they spin up unnecessary infrastructure.

This lesson belongs to the **Choosing a Testing Strategy** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The goal is to build explainable testing decisions using **Java/JUnit examples with Spring Modulith**, focusing on `ApplicationModules.verify()`, `@ApplicationModuleTest`, dependency rules, event/DB integration, and quality gate placement. We do not treat structural and behavioral verification as opposing camps: an important feature often needs **both**, but each test must make **one precise assertion**.

> **Quick selection rule:** If the claim is about **"which module's code is allowed to depend on which code,"** prioritize structural verification. If the claim is about **"given input X, the system returns result Y / publishes event Z / persists state S,"** prioritize behavioral verification. If a requirement contains both, write **two independent test groups** rather than relying on a single PASS result as evidence for every aspect.

## 1. Defining by What Must Be Proven, Not by Tool Name

### Structural verification: verifying relationships and boundaries

Structural verification checks the **architectural shape of the code**: how application modules are detected, whether cyclic dependencies exist, whether consuming modules access unexposed packages/types, and whether `allowedDependencies` are respected.

In Spring Modulith, the primary tool is:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

`verify()` inspects the application module model and the rules supported by Spring Modulith. The test does not need to invoke business services or create invoice records to confirm whether an `orders → catalog` relationship is valid. The strongest signal is that **the test FAILS when an unauthorized static dependency appears**, even if that code branch is never executed.

Structural verification **does not automatically** confirm that constructor injection succeeds across all profiles, that SQL runs correctly, that events reach listeners, or that transactions commit.

### Behavioral verification: verifying execution outcomes

Behavioral verification checks **what the system does in a concrete scenario**: returning values, throwing exceptions, publishing events, updating the database, or collaborating with dependent modules.

Commonly used tools:

- Plain Java JUnit/AssertJ unit tests for business rules that do not require Spring.
- `@ApplicationModuleTest` for bean wiring and behavior within the selected module scope.
- `@RecordApplicationEvents` / `ApplicationEvents`, or `Scenario` when verifying stimulus → event flows.
- Database/integration tests and `@SpringBootTest` when real transactions, repositories, listeners, or multiple modules bootstrapping together are needed.

Behavioral verification **does not automatically** prove that all static dependencies are valid. A flow can return the right result by directly accessing another module's internal repository; the behavior test may PASS, yet the architecture is still broken.

### Scope comparison table

| Criterion | Structural | Behavioral |
| --- | --- | --- |
| Primary target | Dependency graph, module API, cycles, rules | Return values, exceptions, events, DB state, side effects |
| Typical question | "Which module is allowed to import which part?" | "What does this input lead to?" |
| Requires business execution? | Usually no | Yes |
| Requires Spring ApplicationContext? | Usually no with `ApplicationModules.verify()` | Depends on level: no for unit tests; yes for module/integration tests |
| Requires test data? | Mainly code and dependency graph | Usually requires inputs, fixtures, events, or DB |
| Bugs easily caught | Internal imports, cycles, disallowed dependencies | Broken business rules, missing beans, wrong events, transaction/DB bugs |
| Bugs insufficient to catch | Wrong outputs, runtime wiring/DB/event failures | Cross-boundary references not executed during the test |
| Typical negative test | Introduce a dependency into `catalog.internal` | Change return rule or remove `publishEvent` |

One pitfall to avoid: **"structural" does not mean all forms of static analysis**. In this lesson, we focus on **the application module structure detected by Spring Modulith**. Class-internal rules, security policies, database schemas, or dynamic forms of dependency may require additional checks or tools.

## 2. Turning Requirements into Testable *Invariants*

Before choosing annotations, write a falsifiable statement:

- **S1 — structural:** "`orders` may only depend on the public API of `catalog`."
- **S2 — structural:** "`orders` has no cyclic dependency through `catalog` or other modules."
- **B1 — behavioral:** "If a SKU has 7 items and 3 are requested, the quote must be accepted."
- **B2 — behavioral:** "If 8 are requested when only 7 remain, the quote must not be accepted."
- **B3 — behavioral:** "A valid quote publishes exactly one `QuoteEvaluated` carrying the `correlationId` and the correct result."
- **B4 — behavioral integration:** "With the real `catalog` component, `orders` collaborates properly via Spring DI."

Add a **FAIL condition** right under each invariant. If you cannot describe a situation that makes the test FAIL, you may just have a logging script or demo program rather than a verification check.

| Invariant | Type | Primary check | Intentional mutation to confirm |
| --- | --- | --- | --- |
| S1 | Structural | `verify()` | Have `orders` call a public type in `catalog.internal` |
| S2 | Structural | `verify()` | Introduce a compilable dependency cycle |
| B1/B2 | Behavioral | JUnit / `@ApplicationModuleTest` | Change comparison operator `>=` to `>` or `<` |
| B3 | Behavioral | `ApplicationEvents` and payload assertions | Omit publish or populate wrong correlation ID |
| B4 | Behavioral integration | Module test with `DIRECT_DEPENDENCIES` | Prevent the `CatalogLookup` bean from being registered |

Note: a test can **verify both wiring and logic** in the same method, yet it remains **behavioral verification**. To prove that dependencies are architecturally valid, you must have a dedicated architectural check.

## 3. Decision Tree for a Pull Request Change

```mermaid
flowchart TD
    R["PR requirement / change"] --> Q{"Does the claim address module boundaries, APIs, or cycles?"}
    Q -->|"Yes"| S["Write structural invariant and JUnit verify()"]
    Q -->|"No"| B{"Are there outputs, exceptions, events, transactions, or state?"}
    B -->|"Yes"| H["Write behavioral invariant and result assertions"]
    B -->|"Unclear"| C["Clarify acceptance criteria before choosing tests"]
    S --> M{"Does the change also affect behavior?"}
    M -->|"Yes"| H
    M -->|"No"| CI["Add structural gate to CI"]
    H --> L{"Does it need Spring, DB, event listeners, or other modules?"}
    L -->|"No"| U["Plain JUnit unit test"]
    L -->|"Yes, single-module scope"| AM["ApplicationModuleTest"]
    L -->|"Yes, transactions / multiple modules"| IT["Appropriate integration test"]
    U --> CI2["Quality gates run the appropriate suites"]
    AM --> CI2
    IT --> CI2
```

**Do not choose `@SpringBootTest` just because the code lives in Spring Boot.** If what needs verification is a pure Java rule, a unit test usually costs far less. **Do not choose `verify()` just because the task title contains the word "module"**: for instance, "the `orders` module must return the right quote" is a behavioral question.

### Four quick identification questions

1. **Can the bug exist before the program ever runs?** For example, a module directly calls another's internal subpackage → structural.
2. **Does the bug require a specific input and state to surface?** For example, stock 7, requested 8 → behavioral.
3. **Is the bug tied to Spring wiring/transactions/events/DB?** Behavioral at the module/integration level, not just a unit test.
4. **Does one PR change both an API contract and processing logic?** Write both a structural gate and behavioral tests; separate failure messages for fast review.

## 4. Unified Example: `catalog` and `orders`

Let's use a minimal application to clearly see **the same change verified along both axes**.

```text
com.example.shop
├── ShopApplication.java
├── catalog/                         ← catalog application module
│   ├── CatalogLookup.java          ← API in root package
│   └── internal/
│       └── FixedCatalogLookup.java ← internal implementation
└── orders/                          ← orders application module
    ├── package-info.java           ← allowedDependencies = "catalog"
    ├── OrderService.java
    ├── OrderQuote.java
    └── QuoteEvaluated.java         ← use-case event
```

Dependency model:

```mermaid
flowchart LR
    subgraph Catalog["catalog — closed module"]
        API["CatalogLookup: public API"]
        Impl["internal: FixedCatalogLookup"]
        Impl -->|"implements"| API
    end
    subgraph Orders["orders — closed module"]
        Service["OrderService"]
        Quote["OrderQuote"]
        Event["QuoteEvaluated"]
        Service --> Quote
        Service -->|"publish"| Event
    end
    Service -->|"allowed dependency"| API
    Service -.->|"do not use directly"| Impl
```

### 4.1. Spring Boot root class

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

With the default module detection strategy, `catalog` and `orders` are two application modules. If a project uses a custom detection strategy or excludes modules from the classpath, verify that **the model detects the right scope** before interpreting `verify()` results.

### 4.2. Module `catalog`: exposing the contract, hiding the implementation

```java
// src/main/java/com/example/shop/catalog/CatalogLookup.java
package com.example.shop.catalog;

@FunctionalInterface
public interface CatalogLookup {
    int available(String sku);
}
```

```java
// src/main/java/com/example/shop/catalog/internal/FixedCatalogLookup.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogLookup;
import org.springframework.stereotype.Service;

@Service
class FixedCatalogLookup implements CatalogLookup {

    @Override
    public int available(String sku) {
        return "SKU-101".equals(sku) ? 7 : 0;
    }
}
```

`CatalogLookup` resides in the module's root package and serves as the default public API for other modules. `FixedCatalogLookup` resides in the `internal` subpackage; other modules do not need to import or instantiate that class directly.

### 4.3. Module `orders`: declaring allowed dependencies

File `src/main/java/com/example/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.orders;
```

`allowedDependencies = "catalog"` permits `orders` to depend on the **default API** of `catalog`; it does **not** grant access to internal subpackages. If `catalog` exposes additional named interfaces, declare the required relationships explicitly by design.

The token `catalog` is a module name in Spring Modulith metadata, **not** a Java import statement. Even though Java permits importing a `public` class in `catalog.internal`, closed-module rules will reject that dependency.

### 4.4. Result and event contracts

```java
// src/main/java/com/example/shop/orders/OrderQuote.java
package com.example.shop.orders;

public record OrderQuote(
        String sku,
        int requested,
        boolean accepted
) {}
```

```java
// src/main/java/com/example/shop/orders/QuoteEvaluated.java
package com.example.shop.orders;

import java.util.UUID;

public record QuoteEvaluated(
        UUID correlationId,
        OrderQuote quote
) {}
```

`QuoteEvaluated` is the application event for the E1 verification example. It belongs to the default API of `orders` in this example, though **it has no consuming module yet**. If a project has dedicated consumers, design the published event API intentionally rather than exporting every internal class.

### 4.5. Use case with logic to verify

```java
// src/main/java/com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final CatalogLookup catalog;
    private final ApplicationEventPublisher events;

    public OrderService(
            CatalogLookup catalog,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.events = events;
    }

    public OrderQuote quote(
            UUID correlationId, String sku, int quantity) {

        Objects.requireNonNull(correlationId, "correlationId");

        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        boolean accepted = catalog.available(sku) >= quantity;

        OrderQuote quote = new OrderQuote(
                sku, quantity, accepted
        );

        events.publishEvent(new QuoteEvaluated(
                correlationId, quote
        ));

        return quote;
    }
}
```

**Important semantics:** `quote` only evaluates stock availability against a snapshot; it **does not reserve inventory, create an order, or perform a database transaction**. An `accepted=true` result here is not a guarantee that concurrent order placement will succeed. That is the contract boundary under test, which should not be overstated.

Where the two verification types arise:

- **Structural:** `OrderService` depends on `CatalogLookup`, i.e., the **default API** of `catalog`, and `orders` only declares `catalog` as an allowed dependency.
- **Behavioral:** given defined stock levels, `quote(...)` returns the right result and publishes the right `QuoteEvaluated`.

## 5. Writing Structural Verification with JUnit

Place the test in the root package rather than `orders` to make clear it applies to the entire application module model:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

### What must this single test protect?

In the example:

1. `orders` uses only the published API of `catalog`.
2. `orders` obeys `allowedDependencies = "catalog"`.
3. No dependency cycles appear among detected application modules.
4. Other architectural rules supported by the Spring Modulith verifier are not violated.

`ApplicationModules.verify()` is a **structural gate**. It does not start services to compute `accepted`, read stock, or wait for `QuoteEvaluated` to be published.

### Negative test S1: importing internal implementation

To construct a compilable violation clearly caught by `verify()`, suppose `catalog.internal` adds a **public** class (strictly for demonstration):

```java
// catalog/internal/PublicCatalogCache.java
package com.example.shop.catalog.internal;

public class PublicCatalogCache {
    public int value() {
        return 7;
    }
}
```

If an actual dependency appears inside `orders`:

```java
// Counterexample placed in the orders module: DO NOT KEEP.
package com.example.shop.orders;

import com.example.shop.catalog.internal.PublicCatalogCache;

class UnsafeOrderAdapter {

    private final PublicCatalogCache cache;

    UnsafeOrderAdapter(PublicCatalogCache cache) {
        this.cache = cache;
    }

    int cachedStock() {
        return cache.value();
    }
}
```

Java compiles because `PublicCatalogCache` is `public`, yet `catalog.internal` is not an API exposed by `catalog`. The architecture test must **FAIL** once the tool detects this dependency.

**Note:** adding an unused `import` line may not emit a dependency in bytecode. To test the boundary, there must be a **real field, signature, or invocation**. If the class is package-private, Java blocks it at compile time before the Modulith test even runs.

### Negative test S2: unlisted dependency

If `orders` is modified to depend on a `payments` module not present in `allowedDependencies`, `verify()` must flag the disallowed relationship when both are detected as application modules. **Do not fix it by adding `payments` to the allowlist just to turn the test green**; first answer whether that relationship matches the intended design.

### When `verify()` PASSES, review is still required

A team might accidentally widen exposed packages or convert a module to open to make an error disappear. In that case, the test PASSES under **the new rules**, yet the API surface has changed. Therefore, reviewing changes to `package-info.java`, named interfaces, module detection, and dependency conventions must accompany the architecture gate.

## 6. Writing Behavioral Verification with `@ApplicationModuleTest`

For B1/B2/B3, what we want to test is **the logic and events of the `orders` module**. There is no need to instantiate the real `FixedCatalogLookup` bean from the external module; a test implementation can set stock intentionally and isolate behavior.

```java
// src/test/java/com/example/shop/orders/OrdersModuleTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
@Import(OrdersModuleTest.CatalogStub.class)
@RecordApplicationEvents
class OrdersModuleTest {

    @Autowired
    OrderService orders;

    @Autowired
    ApplicationEvents recordedEvents;

    @Test
    void acceptsWhenEnoughStockAndPublishesMatchingEvent() {
        UUID correlationId = UUID.randomUUID();

        OrderQuote quote = orders.quote(
                correlationId, "SKU-101", 3
        );

        assertThat(quote.accepted()).isTrue();
        assertThat(quote.requested()).isEqualTo(3);
        assertThat(quote.sku()).isEqualTo("SKU-101");

        var matching = recordedEvents.stream(QuoteEvaluated.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matching).hasSize(1);
        assertThat(matching.get(0).quote()).isEqualTo(quote);
    }

    @Test
    void rejectsWhenStockIsInsufficient() {
        UUID correlationId = UUID.randomUUID();

        OrderQuote quote = orders.quote(
                correlationId, "SKU-101", 5
        );

        assertThat(quote.accepted()).isFalse();
        assertThat(quote.requested()).isEqualTo(5);
    }

    @Test
    void invalidQuantityFailsWithoutPublishingEvent() {
        UUID correlationId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.quote(correlationId, "SKU-101", 0))
                .isInstanceOf(IllegalArgumentException.class);

        long emitted = recordedEvents.stream(QuoteEvaluated.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .count();

        assertThat(emitted).isZero();
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class CatalogStub {

        @Bean
        CatalogLookup catalogLookup() {
            return sku -> "SKU-101".equals(sku) ? 4 : 0;
        }
    }
}
```

### Why is this behavioral verification?

- The test invokes **real `OrderService` behavior** via a Spring bean.
- `CatalogStub` returns stock **4** to deliberately test the **sufficient stock** branch with request 3 and the **insufficient stock** branch with request 5.
- `@RecordApplicationEvents` captures `QuoteEvaluated` published in the Spring test context; assertions match **correlation ID** and payload.
- It does not rely on a `LOG.info("Quote accepted")` line or output formatting.
- If the code changes `>=` to always-`true` logic, the insufficient-stock rejection test FAILS. If `publishEvent` is removed, the event assertion FAILS.

`@TestConfiguration` and `@Import` supply a **test double** to the context. This is test-specific configuration, not a claim that the real `catalog` module provides this bean in production. `STANDALONE` does not automatically load implementations from other modules; if `OrderService` needs `CatalogLookup`, supply an appropriate test dependency or pick a broader mode according to your goal.

### What has this test not proven yet?

It **does not** prove that the real `catalog` module bootstraps, does not exercise a database, has no consumer handling the event, and does not prove that `orders` avoids accessing `catalog.internal` in some other class. That is why structural verification and, when required, integration tests are needed.

**Bootstrap note:** `@ApplicationModuleTest` narrows the scope of **application modules**, yet Spring Boot auto-configuration and test configurations can still add infrastructure beans to the context. Do not equate "STANDALONE" with "the Spring context contains strictly beans from one package."

## 7. When the Goal Is Real Wiring with Dependent Modules

If the requirement changes to **"does `orders` work with the real `catalog`?"**, a stub is not enough. Choose `DIRECT_DEPENDENCIES` to bootstrap the `orders` module together with the application modules it directly depends on.

```java
// src/test/java/com/example/shop/orders/OrdersCatalogIntegrationTest.java
package com.example.shop.orders;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersCatalogIntegrationTest {

    @Autowired
    OrderService orders;

    @Test
    void wiresRealCatalogAndEvaluatesQuote() {
        OrderQuote accepted = orders.quote(
                UUID.randomUUID(), "SKU-101", 7
        );
        OrderQuote rejected = orders.quote(
                UUID.randomUUID(), "SKU-101", 8
        );

        assertThat(accepted.accepted()).isTrue();
        assertThat(rejected.accepted()).isFalse();
    }
}
```

This is a **module-scoped behavioral integration test**. It verifies that the real `FixedCatalogLookup` (with sample stock 7) is wired by Spring into `OrderService` and that the two beans interact properly. However, stock values in the example are **hard-coded** to avoid requiring a DB; in a real project, you can use a test database/fixture if `catalog` uses a JPA repository.

### Comparing the two behavioral tests

| Test | Dependency used | Proves | When to choose |
| --- | --- | --- | --- |
| `OrdersModuleTest` | `CatalogLookup` stub = 4 | Acceptance/rejection rules and `orders` event contract | Need to isolate logic from integration and cover edge cases |
| `OrdersCatalogIntegrationTest` | Real `catalog` bean = 7 | DI configuration and collaboration between directly dependent modules | Need to catch wiring errors, bean registration, integration contracts |

If a `STANDALONE` test fails due to a missing bean, do not assume it is an architecture error. It may simply be that **the test did not provide an out-of-module dependency**. Conversely, a PASS in `DIRECT_DEPENDENCIES` does not replace `ApplicationModules.verify()`, because working wiring does not guarantee the module only accesses valid APIs.

### Three modes in testing decisions

| Mode | Meaning of bootstrapped modules | Appropriate when |
| --- | --- | --- |
| `STANDALONE` | Target module, without automatically loading implementations from dependent modules | Testing isolated logic and module/API contracts |
| `DIRECT_DEPENDENCIES` | Target module and directly dependent modules | Testing wiring and immediate collaboration |
| `ALL_DEPENDENCIES` | Target module and transitive dependencies | Testing deep dependency chains when necessary |

`ALL_DEPENDENCIES` **does not** mean "every module in the application." Choose the mode based on the dependency graph and acceptance criteria; do not widen scope just so the test can find more beans.

## 8. Choosing `Scenario` or `ApplicationEvents` for Event-Driven Behavior?

`@RecordApplicationEvents` + `ApplicationEvents` fits when the test wants to **inspect the list of published events** directly in the test context. Spring Modulith's `Scenario` expresses **"trigger stimulus and wait for a matching event"**, which is useful when events are processed asynchronously or when a scenario-oriented test DSL is preferred.

Example with the same `OrderService`, placed in `OrdersScenarioTest` under package `com.example.shop.orders`, using `@ApplicationModuleTest(STANDALONE)` and importing `CatalogStub` as in section 6:

```java
// Excerpted test method; enclosing class requires @ApplicationModuleTest,
// @Import(CatalogStub.class), and field OrderService orders.
@Test
void waitsForQuoteEventBelongingToThisStimulus(Scenario scenario) {
    UUID correlationId = UUID.randomUUID();

    scenario.stimulate(() ->
                orders.quote(correlationId, "SKU-101", 3)
            )
            .andWaitForEventOfType(QuoteEvaluated.class)
            .matching(event ->
                    correlationId.equals(event.correlationId()))
            .toArriveAndVerify(event ->
                    assertThat(event.quote().accepted()).isTrue()
            );
}
```

Import `org.springframework.modulith.test.Scenario` and the other types used in the snippet. Depending on the Spring Modulith version, timeout DSLs and wait options may vary; consult the documentation for your actual library version.

**Two things to distinguish:**

1. The event is **published** and observed by the recorder/test.
2. A listener in another module **handles the event** and updates DB state.

If the acceptance criterion only states "publishes the right `QuoteEvaluated`," test E1 suffices for **that claim**. If it states "the `billing` module creates an invoice after the event," you must use a test with the consumer and state assertions. `Scenario.andWaitForEventOfType(...)` does not automatically prove completion of another listener.

### Using correlation IDs to avoid false PASSES

A test that only looks for "any `QuoteEvaluated`" could pick up an event from a different stimulus. The `.matching(event -> correlationId.equals(event.correlationId()))` predicate makes the claim specific. In integration tests, combine the correlation ID with the aggregate ID (`orderId`) to be certain you are observing the exact outcome.

Do not use `Thread.sleep(1000)` as proof that a listener finished; use an **observable condition** with a bounded timeout.

## 9. When Must Behavioral Verification Go Down to the Database/Transaction?

Not every behavior test needs a database. For example, `quote()` only reads a stub value and emits an event, so the module test can be fast and self-contained. However, if the requirement is:

- "Creating an order must be persisted before the invoicing listener runs."
- "A transaction rollback must not trigger side effects in the receiving module."
- "Two concurrent stock reservation requests must not drive inventory negative."
- "Listener retries must not create duplicate invoices."
- "A still-pending publication can be reprocessed."

…then **behavioral verification must reach transaction/DB/event integration**, rather than merely asserting `OrderQuote.accepted()`.

### Selecting checks by behavioral milestone

| Milestone | What to confirm | Appropriate evidence |
| --- | --- | --- |
| **E1: publish** | Event with correct payload was published | `ApplicationEvents` / `Scenario` |
| **E2: commit** | Order data was committed | Post-commit query, transaction/DB test |
| **E3: listener side effect** | Invoice created for the right order | Consuming module query / `JdbcTemplate` / repository test |
| **E4: publication completed** | Registry marked publication complete | Appropriate Event Publication Registry API or backend |
| **Duplicate/retry** | No duplicate side effects | Unique constraint + integration/concurrency test |

**Do not infer E4 from E1.** `ApplicationEvents` is a Spring Test recorder, not Spring Modulith's persistent Event Publication Registry. The registry requires configured listeners and a backend; retry semantics, persistence, and APIs depend on the version.

### Integration test example for a database-backed variant

Suppose a real project replaced `OrderService` with a `@Transactional` `placeOrder` use case, the `billing` module's listener uses `@ApplicationModuleListener`, and a `billing_invoices(order_id, correlation_id, status)` table has been migrated. Then a test can use:

```java
// Snippet inside a @SpringBootTest injecting:
// OrderPlacementService orders; JdbcTemplate jdbc.
UUID correlationId = UUID.randomUUID();

UUID orderId = orders.placeOrder(
        "SKU-101", 2, correlationId
);

await()
    .atMost(java.time.Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Integer count = jdbc.queryForObject(
                "select count(*) from billing_invoices "
                        + "where order_id = ? and correlation_id = ?",
                Integer.class, orderId, correlationId
        );
        assertThat(count).isEqualTo(1);
    });
```

**This is an illustrative variant and cannot be used verbatim with `quote()` from section 4**: it requires `OrderPlacementService`, a transaction manager, schema, listener, datasource, Awaitility, and test fixtures. It is included to show **when to switch behavioral test types**, not to create an extra introductory event/database tutorial.

In particular, do not add `@Transactional` at the end-to-end test class level out of habit when listeners run **`AFTER_COMMIT`**: Spring Test typically rolls back test-managed transactions; if the service joins that transaction, the listener may **never execute before the test ends**. Let business transactions commit for real or intentionally use `TestTransaction`/`TransactionTemplate`.

## 10. Classifying FAILs by Strategy, Not Fixing the Wrong Layer

A FAIL result is easily misinterpreted if you do not know whether it belongs to the structural or behavioral group.

| Symptom | Group to investigate first | Diagnostic direction |
| --- | --- | --- |
| `verify()` reports dependency on `catalog.internal` | Structural | Check public API / module boundary, fix import/contract |
| `verify()` reports a cycle | Structural | Analyze dependency direction, split contract/event if appropriate |
| `@ApplicationModuleTest(STANDALONE)` misses `CatalogLookup` | Behavioral bootstrap | Supply a test double or choose `DIRECT_DEPENDENCIES` for the right goal |
| Bean exists but `accepted` is wrong | Behavioral logic | Check `available >= requested` rule, edge cases |
| Quote returns right value but no `QuoteEvaluated` | Behavioral event | Check publish / recorded events and correlation ID |
| Event test PASSES but consumer has no invoice | Behavioral integration | Check commit, listener registration, executor/DB |
| CI runs green despite broken code | Testing/CI configuration | Are tests actually discovered/executed, and asserting the right thing? |
| High production p95 while module tests PASS | Operational/performance outside both tests' claims | Gather metrics/traces under appropriate load, write separate performance tests |

**Do not fix a structural error by switching the test to `@SpringBootTest`.** Spring booting successfully does not make an unauthorized dependency valid. **Do not fix a behavioral bug by loosening `allowedDependencies`.** Valid boundaries do not turn a wrong calculation into a right one.

### Matrix of coexisting outcomes

| Structural gate | Behavioral gate | Meaning |
| --- | --- | --- |
| PASS | PASS | Checked boundaries are valid and checked behavioral scenario passes; does not prove every path/production |
| PASS | FAIL | Graph is valid, but wiring/business rule/event/DB in the test scenario has a bug |
| FAIL | PASS | Tested flow may run fine even though the dependency graph violates rules |
| FAIL | FAIL | Both architecture and behavior need fixes; read each error report separately |

A mature testing team **never ignores a structural FAIL just because behavioral tests PASS**, and **never stops writing behavioral tests just because `verify()` PASSES**.

## 11. Testing Cost and Scope of Evidence

Choose the narrowest test capable of **catching the target bug**. Not to optimize runtime at all costs, but to keep the cause of any FAIL crystal clear.

| Test tier | Typically initializes | Strongest for | Insufficient for |
| --- | --- | --- | --- |
| Pure JUnit unit | Plain Java objects/fixtures | Pure rules/edge cases | Spring component wiring |
| `ApplicationModules.verify()` | Dependency model/classpath | Module boundaries and cycles | Runtime logic, database |
| `@ApplicationModuleTest(STANDALONE)` | Module Spring context + test support | Isolated bean/module behavior | Out-of-module consumers, end-to-end transactions |
| `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` | Module + direct dependencies | Integration among directly related modules | Any consumer outside the dependency graph |
| `@SpringBootTest` + test DB | Broad context, DB/infrastructure | End-to-end event/transaction/state | Production load, all failure modes |
| Load/production observability | Controlled environment and traffic | Latency, queues, throughput under load | Static architecture rules |

Actual cost depends on Spring context caching, Testcontainers, JDK, configuration, and CI resources. This lesson does not mandate a rigid "test pyramid" for every project; the principle is **strong enough to verify the claim, narrow enough to reproduce easily**.

### What if one test is both structural and behavioral?

A single JUnit class can contain both:

```java
@Test
void architectureIsValid() {
    ApplicationModules.of(ShopApplication.class).verify();
}

@Test
void orderQuoteWorks() {
    // Call service and assert result.
}
```

Technically possible, but **separating class/file names by purpose** is usually better to:

- Run the architecture gate quickly and receive clear dependency errors.
- Run module tests with appropriate fixtures or test doubles.
- Avoid giving the impression that an "architecture test" replaces logic tests.
- Categorize CI reports by regression type.

## 12. Using Manual Mutation to Check Test Strength

Seeing PASS on a baseline is not enough to confirm tests truly protect an invariant. Introduce a **controlled** broken change, run the corresponding gate, then revert.

### Mutation A — Breaking a structural rule

Add a real dependency from `orders` to a `public` class in `catalog.internal`. Expected:

- Compilation may still PASS.
- `ModulithArchitectureTest` **FAILS**.
- `OrdersModuleTest` may still PASS if the invalid dependency branch does not affect the test.

Inference: **behavior tests are not an oracle for module boundaries**.

### Mutation B — Breaking a business rule

Change:

```java
boolean accepted = catalog.available(sku) >= quantity;
```

to:

```java
// Wrong at the equality boundary; used only to test the test suite.
boolean accepted = catalog.available(sku) > quantity;
```

With the tests in section 6 using only values 3 and 5 while stock is 4, **those two tests would fail to catch `>=` changing to `>`**. This is an important lesson: test cases must cover the **equality boundary**.

Add to `OrdersModuleTest`:

```java
@Test
void acceptsExactlyAvailableQuantity() {
    OrderQuote quote = orders.quote(
            UUID.randomUUID(), "SKU-101", 4
    );

    assertThat(quote.accepted()).isTrue();
}
```

When `>=` changes to `>`, this test **FAILS**, while the architecture test may still PASS. This demonstrates that the behavioral assertion genuinely catches the chosen mutation.

### Mutation C — Dropping publication

Remove:

```java
events.publishEvent(new QuoteEvaluated(
        correlationId, quote
));
```

Expect `acceptsWhenEnoughStockAndPublishesMatchingEvent()` to **FAIL** because the matching event list is empty, even though `OrderQuote` remains right. If the test only asserts the return value, it will miss an event contract regression.

### Mutation D — Changing log text

Change `"Quote accepted"` to `"Quote evaluated"` or turn off `INFO` when there is no logging contract. Structural and behavioral tests **must still PASS** if behavior has not changed. If a test FAILS solely due to log formatting, it is coupled to an unstable implementation detail.

### Reading mutation results properly

Never keep mutations on the main branch. The goal is not an arbitrary "mutation score" but **aligning the right test case with the right claim**. If an intended mutation fails to break the test, check: did the test run, do fixtures touch the boundary, are assertions strong enough, and how can the test be improved to protect the invariant better?

## 13. Test Design Matrix for Real-World Changes

A PR often contains multiple kinds of changes. Strategy can be defined right during review:

| PR change | Structural test | Behavioral test | Why |
| --- | --- | --- | --- |
| Move class from `catalog.internal` to API | **Must review topology and `verify()`** | Contract tests if the new API is called | Changes dependency surface and behavioral expectations |
| Add dependency `orders → payments` | **Yes** | Yes if new collaborative logic exists | `allowedDependencies` is an architectural decision |
| Change stock threshold from `>=` to `>` | Usually adds no structural coverage | **Yes, especially boundary value** | Bug is runtime logic |
| Switch constructor to another `CatalogLookup` bean | Yes if module dependency changes | **Yes, module wiring test** | Code may be valid while Spring DI fails |
| Add `QuoteEvaluated` event | Yes if event is exposed to other modules | **Yes, payload and emission condition** | Both event API and emission semantics need protection |
| Move listener to `AFTER_COMMIT` | Yes if dependency graph changes | **Yes, transaction/integration** | Timing and side effects change |
| Extract logic from monolith into a new module | **Yes** | **Yes** | Changes both boundaries and behavior/wiring |
| Change only non-contract log format | No new test needed if graph stays intact | Business tests should not change outcome | Logs are not a business oracle |
| Add repository for `catalog` | Yes if exposed to other modules | Yes, data/transaction test | Must ensure both boundaries and persistence are sound |

**Note:** "Structural test: yes" in the table means architecture must be verified/reviewed appropriately when the PR changes relationships, not that a new JUnit class must be added for every line of code. One model-wide `verify()` test is a solid foundation; what matters is that it **actually runs in CI**.

## 14. Designing CI Quality Gates That Do Not Draw False Conclusions

The goal of CI is to **block merges when critical invariants are broken**, and provide clear enough reporting to triage failures. One way to organize it:

1. **Compile:** ensure Java compiles and signatures are consistent.
2. **Structural gate:** run `ModulithArchitectureTest` or the full suite containing it; a `verify()` FAIL must fail the job.
3. **Module behavior gate:** run `OrdersModuleTest` and tests for other module contracts.
4. **Integration gate when infrastructure exists:** run dependency/DB/event listener/retry tests per repository configuration.
5. **Failure evidence:** retain JUnit reports, stack traces, non-sensitive config data, and correlation IDs if available.

With Gradle/JUnit 5:

```bash
./gradlew test
```

With configured Maven/Surefire:

```bash
mvn -B test
```

**Do not assume** a single `test` command runs integration tests separated into Gradle `integrationTest` or Maven Failsafe. If a project uses dedicated source sets/tasks, CI must invoke the right task/plugin.

### GitHub Actions example

```yaml
name: Modulith structural and behavioral gates

on:
  pull_request:

jobs:
  verify-modulith:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Run architecture and module behavior tests
        run: bash ./gradlew --no-daemon test

      # Enable only if the project defines an integrationTest task:
      # - name: Run database/event integration tests
      #   run: bash ./gradlew --no-daemon integrationTest

      - name: Preserve test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-verification-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

This is an **illustrative workflow**, not executed against the provided repository. It assumes a Gradle wrapper at the root, compatible Java, and JUnit/Spring Modulith dependencies available; database-backed integration tests require their own environment setup.

To prevent bad merges, branch protection/rulesets must require the `verify-modulith` job to PASS. `if: always()` only preserves reports when tests fail—it **does not turn FAIL into PASS**.

### Do not use logs instead of assertions

A job might print `"Architecture verified"` and exit successfully without ever running `ModulithArchitectureTest`. Therefore, verify via **exit codes, executed test counts, JUnit reports, and required status checks**, not merely by grepping `SUCCESS`.

A `verify()` PASS also does not prove that all behavioral tests ran, and a green behavioral suite does not prove structural rules were enforced.

## 15. Hands-On Exercise: Choosing Strategy Before Writing Tests

### Context

A team needs to update `OrderService.quote()` and will soon add a `payments` module. Reviewers specify four requirements: (1) `orders` must not use internal APIs of `catalog`; (2) quoting must handle equal-to-stock quantities properly; (3) events must carry the right correlation ID; (4) the `orders` module must work with the real `CatalogLookup`. Learners must map each requirement to the **right test category** and then prove each gate can FAIL.

### Execution

1. **Write four invariants:** express them as "if ... then ..." or "must not ..." statements.
2. **Label S/B:** identify (1) as structural; (2), (3), and (4) as behavioral at different scopes.
3. **Create modules:** follow the `catalog` and `orders` layout from section 4, declaring `allowedDependencies = "catalog"`.
4. **Write structural test:** `ApplicationModules.of(ShopApplication.class).verify()`.
5. **Write module behavioral test:** use `@ApplicationModuleTest(STANDALONE)`, a `CatalogLookup` stub, and `@RecordApplicationEvents`.
6. **Write at least three boundary inputs:** request 3, 4, and 5 when the stub returns stock 4; add `0` to verify validation.
7. **Assert event contract:** filter `QuoteEvaluated` by `correlationId` and verify payload matches `OrderQuote`.
8. **Write direct integration test:** `@ApplicationModuleTest(DIRECT_DEPENDENCIES)`, invoke the real `catalog` bean, and verify results against stock 7.
9. **Inject bug S1:** from `orders`, reference a simulated public type in `catalog.internal`; confirm `verify()` FAILS.
10. **Inject bug B1:** change `>=` to `>`; confirm the quantity 4 case FAILS.
11. **Inject bug B3:** omit publishing the event; confirm the event test FAILS even though the quote result is right.
12. **Inject wiring bug:** remove annotation/bean registration from `FixedCatalogLookup` in a practice branch; the `DIRECT_DEPENDENCIES` test must FAIL due to no matching bean.
13. **Restore code:** restore proper structure, run suites in CI, and verify the test runner executes every class.
14. **Write report:** for each claim, record test type, inputs/conditions, assertions, expected FAIL mutation, and uncovered scopes.

### Acceptance matrix

| Intentional bug | `verify()` | Module behavior test with stub | Integration test with real catalog |
| --- | --- | --- | --- |
| No bugs, valid structure and logic | PASS | PASS | PASS |
| Use `catalog.internal` outside module | **FAIL** | May PASS if the bad branch is not executed | May PASS |
| Change `>=` to `>` | May PASS | **FAIL** at quantity equal to stock | **FAIL** at quantity 7 if boundary tested |
| Omit publishing `QuoteEvaluated` | May PASS | **FAIL** at event assertion | May PASS if only asserting quote result |
| Stub returns wrong data vs. fixture | May PASS | FAILS on affected cases | Unaffected when using real bean |
| Real catalog bean not registered | May PASS | May PASS because a stub is used | **FAIL** at bootstrap/injection |
| Widen `allowedDependencies` to legitimize bad dependency | May PASS under new rules | May PASS | May PASS; **requires design review** |

The table reflects **experimental model expectations**, not Gradle/JUnit output executed in the workspace.

### Self-assessment questions

**1. Which category does a requirement "module A must not access B's internals" belong to?** Structural verification, because it states a dependency constraint between application modules.

**2. Why is a PASS from `@ApplicationModuleTest` insufficient to protect boundaries?** It runs a set of behaviors and wiring inside a test context; it may never touch an unauthorized dependency in another code branch.

**3. When should `DIRECT_DEPENDENCIES` be used instead of `STANDALONE`?** When the real goal is verifying wiring and collaboration with modules that the target module directly depends on, not isolated logic alone.

**4. Why must tests include a quantity equal to stock?** It is the boundary value distinguishing `>=` from `>`; testing only 3 and 5 when stock = 4 could miss that wrong mutation.

**5. Does the recorder seeing an event prove the listener updated the DB?** No. `ApplicationEvents` only proves publishing; post-commit integration tests are needed to confirm side effects.

**6. Why not use `verify()` to check the `OrderQuote.accepted()` result?** `verify()` inspects module structure and rules; it does not execute business rules against inputs.

**7. When CI PASSES but a PR widened `@ApplicationModule(allowedDependencies = "...")`, what should you do?** Review the expanded permissions because the structural verifier only checks against currently declared rules; it does not know the team's design intent.

**8. Is a `@SpringBootTest` a good substitute for all structural tests?** No. The context can boot normally even if the dependency graph uses unauthorized internal APIs.

## 16. Strategy Finalization Checklist for a PR

Before merging, verify:

- [ ] Every requirement has a clearly written invariant and **a check capable of FAILING** when the invariant breaks.
- [ ] Claims about **dependency graph/module API** are protected by `ApplicationModules.verify()` and API surface review.
- [ ] Claims about **values, exceptions, and event payloads** have behavioral tests with strong boundary data.
- [ ] Claims about **Spring wiring** are verified at the right `BootstrapMode` or integration scope, not just via test doubles.
- [ ] If **commits, listeners, or databases** are involved, corresponding integration tests exist; do not infer from event recorders.
- [ ] Tests do not rely on logs, bean counts, or `toString()` formatting as evidence in place of behavior/architecture.
- [ ] CI genuinely runs required tests, preserves reports on FAIL, and enforces required status checks.
- [ ] Uncovered limitations (concurrency, production load, retries, SLOs) are documented explicitly instead of reporting a blanket PASS.

## 17. Key Takeaways

**Choose structural or behavioral verification by looking at the invariant you need to protect.** Structural verification with **`ApplicationModules.verify()`** checks dependencies, exposed APIs, `allowedDependencies`, and cycles; it does not need to run business logic to catch unauthorized code relationships. Behavioral verification with **JUnit, `@ApplicationModuleTest`**, `ApplicationEvents`/`Scenario`, and integration tests checks **execution outcomes, events, wiring, transactions, and state**; it does not automatically prove every static dependency is valid. A large change may need both, yet **each test needs a clear claim and FAIL scenario**. Choose the narrowest scope strong enough to verify the claim, supply boundary data, test negative mutations, and let CI block when any mandatory invariant fails.

### References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
