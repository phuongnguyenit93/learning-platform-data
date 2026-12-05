# Selecting Module Test Groups in the Pipeline

Not all `@ApplicationModuleTest` suites have the same purpose or the same cost. A test that only checks order placement logic with two mocked dependencies can run quickly on every pull request. A test using PostgreSQL Testcontainers or Kafka requires additional infrastructure startup and covers transaction, schema, and message delivery risks that isolated tests cannot detect. **Selecting module test groups in the pipeline** means designing a policy: *which tests must always run, when selecting a subset is allowed, and how to prove that subset sufficiently protects the change under review*.

This lesson belongs to the **CI and quality gates** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The focus is on **classifying and selecting `@ApplicationModuleTest` groups by module, integration level, risk, and CI event**. `ApplicationModules.verify()` remains an independent architectural quality gate running on every PR, and will only be mentioned when clarifying boundaries of responsibility; this article dives deep into **runtime module-test selection** with JUnit `@Tag`, Maven Surefire, Gradle, and pipeline configuration.

## 1. Defining Selection Criteria: Which Module, Which Risk, When to Run?

There are three questions to answer before building a pipeline:

1. **Which contract changed?** Internal logic of `orders`, public API of `payments`, schema of `inventory`, event `OrderPlaced`, or HTTP/broker adapter?
2. **What level of verification must be real?** Keep only the service under test real, or also include dependent modules, database, event consumers, or external adapters?
3. **When is the cost acceptable?** Every PR, risk-relevant PRs per policy, pre-merge on protected branches, post-merge, or nightly/full regression?

A sound policy always has a **safe default path**:

- **Every PR** runs independent architecture verification plus a fast, stable set of module tests with business assertions.
- **PRs with corresponding risk** must also run integration tests for affected modules, including modules with **reverse dependencies** on the modified public API or event.
- **Hard-to-classify changes** (build/test config, module discovery, shared libraries, dependency versions) must **broaden scope** rather than assuming "zero risk".
- **The main branch or full regression schedules** run all critical groups to catch gaps in the selector; never use nightly runs as a substitute for a needed required PR gate.

| Wrong Selection | Common Consequence | How to Fix |
| --- | --- | --- |
| Running only unit tests when `orders` changes | Spring module doesn't boot; DI/event wiring bugs slip through | Have a `module-fast` group on PRs |
| Running only `orders` when `payments.PaymentGateway` changes signature | Consumer `orders` may not have integration behavior tested | Select **reverse dependents** |
| Running only `STANDALONE` when DB migration changes | SQL queries/constraints are never touched | Enable `module-db` |
| Enabling all broker/DB tests on every minor edit | Slow CI, poor feedback, high flakiness risk | Separate fast group from policy-driven integration groups |
| No periodic full regression group | Gaps in selection logic accumulate | Full suite on main/nightly |
| Green job when filter selects zero tests | No actual guarantee | Assert JUnit report has expected test count |

**Grouping does not mean lowering quality.** The goal is to **run the right tests at the right time**, with an unbypassable boundary for risks that break merges.

## 2. Two Independent Axes: @ApplicationModuleTest Mode and JUnit @Tag

The most common misconception is thinking `STANDALONE` means "fast test" or `DIRECT_DEPENDENCIES` means "integration test". **Bootstrap mode only decides which modules are loaded into the Spring context.** Actual cost also depends on DB, broker, HTTP adapters, bean count, and transactions. `@Tag` is processed by the JUnit Platform to **select test classes/methods at runtime**, without changing Spring Modulith's bootstrap scope.

| Attribute | Effect | Example |
| --- | --- | --- |
| Default `@ApplicationModuleTest` / `STANDALONE` | Loads the module under test | `orders` with mocked `StockAvailability` |
| `mode = DIRECT_DEPENDENCIES` | Loads the module under test and direct dependencies | `orders` and `inventory`/`payments` |
| `mode = ALL_DEPENDENCIES` | Loads the current module and dependency tree | Use-case module needing the full integration tree |
| `@Tag("module-fast")` | Lets JUnit runner include/exclude tests | Runs on every PR |
| `@Tag("module-db")` | Marks tests with a real DB | Runs on migration/repository/transaction risk |
| `@Tag("module-events")` | Marks event consumer contracts | Runs when events/listeners change |
| `@Tag("orders")` | Marks **test owner** | Used to filter/identify `orders` module tests |

Spring Modulith documentation defines `STANDALONE` as the default, `DIRECT_DEPENDENCIES` as direct dependencies, and `ALL_DEPENDENCIES` as transitive dependencies. When external dependencies have no bean, `@MockitoBean` can create mocks for `STANDALONE` tests; this **does not verify the real implementation of the target module**.

### Recommended Tag Set

| Execution Group | Verification Scope | Expected Cost | Recommended Trigger |
| --- | --- | --- | --- |
| `module-fast` | Real service/use case, mocked/faked cross-module dependencies, output & event producer assertions | Low | **Every PR** |
| `module-direct` | Wiring and collaboration between module and real direct dependencies | Medium | Public API/module wiring changes; full regression |
| `module-db` | Real repository/SQL/schema/transactions via test DB | Medium–high | Migrations, repositories, transactions; full regression |
| `module-events` | Listeners, after-commit, async events, side effects | Medium–high | Event contracts, producers/consumers, registry; full regression |
| `module-contract` | HTTP/broker/externalization adapters, JSON/routing/timeouts | High | Adapters, serializers, broker config; full regression |

**Tags are test metadata**, not proof that a test actually uses a DB or broker: putting `@Tag("module-db")` on a fully Mockito-mocked test does not turn it into a DB integration test. Tests must be reviewed to ensure real beans/infrastructure are preserved and assertions reflect the contract.

```mermaid
flowchart LR
    CHANGE["PR changes"] --> RISKS["Identify risks / dependency graph"]
    RISKS --> FAST["module-fast (mandatory)"]
    RISKS --> DIRECT["module-direct if wiring affected"]
    RISKS --> DB["module-db if persistence affected"]
    RISKS --> EVENTS["module-events if events affected"]
    RISKS --> CONTRACT["module-contract if adapters affected"]
    FAST --> GATE["Required PR quality gate"]
    DIRECT --> GATE
    DB --> GATE
    EVENTS --> GATE
    CONTRACT --> GATE
```

Do not simply run the "selected" groups and assume all other groups PASSED: CI reports should clearly state **which tests were selected, which groups did not run, and why**.

## 3. Selecting by Module Graph: Provider Changes Also Affect Consumers

Consider an e-commerce app with four Spring Modulith modules:

```text
com.acme.shop
├── ShopApplication
├── orders/
│   ├── OrderOperations.java
│   ├── events/OrderPlaced.java
│   └── internal/DefaultOrderOperations.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/JdbcStockAvailability.java
├── payments/
│   ├── PaymentGateway.java
│   └── internal/HttpPaymentGateway.java
└── notifications/
    └── internal/OrderPlacedListener.java
```

```mermaid
flowchart LR
    O["orders"] -->|"StockAvailability"| I["inventory"]
    O -->|"PaymentGateway"| P["payments"]
    N["notifications"] -->|"OrderPlaced (named interface)"| O
```

**Java dependency direction:** `orders → inventory` and `orders → payments`, while `notifications → orders` via event type. If the public API `inventory.StockAvailability` is modified, **the consuming module `orders`** is where regressions may appear. Selecting only tests inside `inventory` is incomplete.

### Impact-Based Decision Matrix

| Change Type | Groups to Select on PR | Why |
| --- | --- | --- |
| Edit internal logic of `orders` | `module-fast` for `orders`; specialized groups if logic touches DB/events/HTTP | Protects use case; no Kafka needed for pure logic changes |
| Change `inventory.StockAvailability` public API | `inventory` + `orders` `module-fast`, relevant `module-direct` | Tests consumers and bean wiring |
| Change `inventory.internal.JdbcStockAvailability` SQL | `inventory` `module-db`, tests using `inventory` API; `module-direct` if integration needed | Protects SQL/dialect, not just mocks |
| Change `orders.events.OrderPlaced` event | Producer `orders` + consumer `notifications` `module-events` | Event schema/consumer mapping could break |
| Change HTTP contract of `payments` | `payments` `module-contract`; `orders` `module-direct` if domain result mapping affected | JSON/status/adapter + use case |
| Change dependency versions/BOM, package scan, build/test plugins | **All mandatory groups / full suite per policy** | Impact scope is unpredictable |
| Edit only non-runtime documentation | `module-fast` and architecture gate still run | Prevents uncontrolled bypass paths |

### Reverse Dependencies Differ from Bootstrap Mode

When `payments` changes its API, the pipeline needs to select tests in **`orders` because `orders` depends on `payments`**. However, an `@ApplicationModuleTest` placed in `payments` with `DIRECT_DEPENDENCIES` **does not automatically load `orders`**: it only loads modules that `payments` depends on, not modules that depend back on `payments`.

Thus:

- **The CI selector** looks at the **impact graph**, especially dependent modules.
- **Each test's bootstrap mode** looks at the **dependency graph to load** for that specific test.

These two directions are opposite in many cases. If confused, consumer test groups may be skipped even when an adapter/provider just changed.

### Rule When Uncertain

If a change involves a public API, event contract, or shared configuration and all consumers cannot be determined, select **more groups** and update the mapping. A change detector that fails to recognize a package/rename should choose **full regression**, never return an empty test set.

## 4. Tagging module-fast While Still Running the Real Service

For JUnit to filter groups, a consistent tagging convention across modules is needed. For example, using two tag types:

- **Tier tag**: indicates test level, such as `module-fast`, `module-db`, `module-events`.
- **Owner tag**: indicates the application module owning the test, such as `orders`, `inventory`, `payments`, `notifications`.

JUnit `@Tag` can be placed on a **class** or **method**. Put it on the class when the whole class shares the same purpose; if methods require different infrastructure, **split the class** rather than mixing ultra-fast tests and Docker-dependent tests in one class. A test can carry **multiple tags** (e.g., `module-events` and `module-db`) when it genuinely requires both types of infrastructure.

### 4.1. Minimal Production Contract

Root Spring Boot class for Spring Modulith to infer submodules:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/shop/payments/PaymentGateway.java
package com.acme.shop.payments;

import java.util.UUID;

public interface PaymentGateway {

    Authorization authorize(UUID orderId, long amountCents);

    record Authorization(boolean approved, String reference) {
    }
}
```

```java
// src/main/java/com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

import java.util.UUID;

public interface OrderOperations {
    UUID place(String sku, int quantity, long amountCents);
}
```

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        String sku,
        int quantity,
        String authorizationReference
) {
}
```

Because `notifications` needs to reference events from `orders`, the event package is a named interface:

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

The real service in `orders` checks stock, calls payments, and publishes the event:

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.payments.PaymentGateway;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final StockAvailability stock;
    private final PaymentGateway payments;
    private final ApplicationEventPublisher events;

    DefaultOrderOperations(
            StockAvailability stock,
            PaymentGateway payments,
            ApplicationEventPublisher events
    ) {
        this.stock = stock;
        this.payments = payments;
        this.events = events;
    }

    @Override
    public UUID place(String sku, int quantity, long amountCents) {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || amountCents <= 0) {
            throw new IllegalArgumentException("Order invalid");
        }

        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("Out of stock");
        }

        UUID id = UUID.randomUUID();
        PaymentGateway.Authorization authorization =
                payments.authorize(id, amountCents);

        if (!authorization.approved()) {
            throw new IllegalStateException("Payment declined");
        }

        events.publishEvent(new OrderPlaced(
                id, sku, quantity, authorization.reference()));
        return id;
    }
}
```

This is illustrative logic focused on the use case/event producer, **without yet persisting orders to a database**. The fast test below must not be used as proof of correct SQL or transactions. `StockAvailability` and `PaymentGateway` are public APIs of other modules; their implementations are not loaded when testing `orders` in `STANDALONE`.

### 4.2. JUnit Class in the module-fast Group

```java
// src/test/java/com/acme/shop/orders/OrdersFastModuleTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.payments.PaymentGateway;
import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@Tag("module-fast")
@Tag("orders")
@ApplicationModuleTest
class OrdersFastModuleTest {

    @Autowired
    OrderOperations orders;

    @MockitoBean
    StockAvailability stock;

    @MockitoBean
    PaymentGateway payments;

    @Test
    void publishesEventWhenAuthorized(PublishedEvents events) {
        when(stock.available("SKU-7", 2)).thenReturn(true);
        when(payments.authorize(any(UUID.class), eq(12_500L)))
                .thenReturn(new PaymentGateway.Authorization(
                        true, "PAY-7"));

        UUID id = orders.place("SKU-7", 2, 12_500L);

        verify(stock).available("SKU-7", 2);
        verify(payments).authorize(id, 12_500L);
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::authorizationReference, "PAY-7"))
                .hasSize(1);
    }

    @Test
    void doesNotCallPaymentWhenStockUnavailable(
            PublishedEvents events) {
        when(stock.available("SKU-7", 9)).thenReturn(false);

        assertThrows(IllegalStateException.class,
                () -> orders.place("SKU-7", 9, 12_500L));

        verifyNoInteractions(payments);
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

### Why Does This Test Belong to the Fast Group?

1. `@ApplicationModuleTest` defaults to `STANDALONE`, so Spring bootstraps **the `orders` module**.
2. Mockito mocks only provide the two **cross-module ports**; the `DefaultOrderOperations` bean and publisher remain real.
3. The test asserts outputs, error conditions, and event payloads via `PublishedEvents`.
4. No Docker, PostgreSQL, Kafka, HTTP server, or transaction data store is needed to run the current logic.
5. `@Tag("module-fast")` lets JUnit Platform select the class; `@Tag("orders")` helps mark the owner during impact analysis.

**Limitations:** does not test the real `HttpPaymentGateway`, `inventory` SQL, `notifications` consumer, or `AFTER_COMMIT` events. Therefore, specialized integration groups must be selected when a PR touches those contracts.

**Version/configuration conditions:** the example uses `@MockitoBean` from Spring Framework 6.2+ (typically with Spring Boot 3.4+); projects on older Spring Boot must use compatible APIs. A `STANDALONE` test is still a **Spring Boot test**; if the application's classpath/auto-configuration initializes a `DataSource` or other infrastructure, an intentional test profile/auto-configuration may be needed to keep the `module-fast` group free of Docker or database dependencies. Never drop business-critical beans just to force a test green.

## 5. More Expensive Groups: Database, module-direct, and Event Consumers

Do not attach `module-db` merely because a test has `@ApplicationModuleTest`. It requires **real repositories and a real database** with data assertions. Similarly, `module-events` must verify consumers/after-commit behavior when the goal is event processing, rather than only counting producer events in `PublishedEvents`.

### 5.1. Actually Testing the inventory Module's Database

Illustrative production implementation:

```java
// src/main/java/com/acme/shop/inventory/internal/JdbcStockAvailability.java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class JdbcStockAvailability implements StockAvailability {

    private final JdbcTemplate jdbc;

    JdbcStockAvailability(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public boolean available(String sku, int quantity) {
        Integer available = jdbc.queryForObject(
                "SELECT available_quantity " +
                "FROM inventory_stock WHERE sku = ?",
                Integer.class,
                sku);
        return available != null && available >= quantity;
    }
}
```

For the test to run, a Flyway/Liquibase migration must create the `inventory_stock` table in the test PostgreSQL instance, for example:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0)
);
```

JUnit test placed in `com.acme.shop.inventory`:

```java
// src/test/java/com/acme/shop/inventory/InventoryDbModuleTest.java
package com.acme.shop.inventory;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("module-db")
@Tag("inventory")
@Testcontainers
@ApplicationModuleTest
@ActiveProfiles("integration")
class InventoryDbModuleTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    StockAvailability stock;

    @BeforeEach
    void resetRows() {
        jdbc.update("DELETE FROM inventory_stock");
    }

    @Test
    void queriesRealInventoryData() {
        jdbc.update(
                "INSERT INTO inventory_stock " +
                "(sku, available_quantity) VALUES (?, ?)",
                "SKU-7", 3);

        assertThat(stock.available("SKU-7", 2)).isTrue();
        assertThat(stock.available("SKU-7", 4)).isFalse();
    }
}
```

**Evidence this group requires:** PostgreSQL Testcontainers starts up, migrations create the table, `JdbcStockAvailability` is a real bean, and assertions depend on SQL. If the test replaces `StockAvailability` with `@MockitoBean`, the `module-db` tag becomes a **false label**. The cleanup example `DELETE FROM inventory_stock` assumes an isolated test DB and **should not run concurrently against the same schema**; larger projects can use distinct fixture keys or schemas.

### 5.2. Selecting module-direct to Verify Real Dependency Wiring

A test in `orders` that needs to test both `inventory` and `payments` can use:

```java
// Skeleton for module integration testing; must supply DB/HTTP test infrastructure.
@Tag("module-direct")
@Tag("orders")
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersDependenciesModuleTest {

    @Autowired
    OrderOperations orders;

    @Test
    void usesRealDependencyModules() {
        // Seed inventory in test DB.
        // Stub HTTP payment provider, DO NOT mock PaymentGateway.
        // Call orders.place(...) then assert result, requests, and events.
    }
}
```

This is an **intentional skeleton**, not a complete test: the project must supply the datasource, migrations, stub endpoint for the HTTP adapter, and real beans from direct dependencies. `DIRECT_DEPENDENCIES` only expands Spring component scan/module bootstrap; it **does not automatically spin up PostgreSQL, brokers, or mock servers**.

If the `payments` module changes an interface or wiring, the `module-direct` group in `orders` can catch errors that `module-fast` using `@MockitoBean` misses.

### 5.3. Selecting module-events When Consumers Need Verification

Place the test in the `notifications` package, which owns the event listener:

```java
// JUnit snippet in the notifications module; projection and DB fixture
// are project beans and must be configured per the real listener.
@Tag("module-events")
@Tag("notifications")
@ApplicationModuleTest
class NotificationsEventModuleTest {

    @Autowired
    NotificationProjection projection;

    @Test
    void handlesOrderPlacedAfterEvent(Scenario scenario) {
        UUID id = UUID.randomUUID();
        var event = new OrderPlaced(
                id, "SKU-7", 2, "PAY-7");

        scenario.publish(event)
                .andCleanup(() -> projection.delete(id))
                .andWaitForStateChange(
                        () -> projection.exists(id),
                        Boolean.TRUE::equals)
                .andVerify(found -> assertThat(found).isTrue());
    }
}
```

`NotificationProjection` is an API/bean **defined by the example application**, not a Spring type; you must import `Scenario`/`OrderPlaced`/JUnit/AssertJ and configure the corresponding listener, transaction/database. `Scenario.publish(...)` triggers the stimulus within a transaction so transactional listeners can handle it; `andCleanup(...)` cleans up committed data. If the projection uses a real DB, **also add `@Tag("module-db")`**; JUnit will select the test in both groups, which is expected behavior.

**Note on naming and test location:** `@ApplicationModuleTest` picks the module based on package or explicit `module` configuration. Putting a consumer test in the `orders` package and merely adding `@Tag("notifications")` **does not make the test bootstrap `notifications`**. Tags are strictly runner metadata.

### 5.4. Module-contract for Real Adapters/Brokers

`payments` tests using a real `RestClient` and MockWebServer/WireMock, or event externalization tests using Kafka/RabbitMQ Testcontainers, should carry `@Tag("module-contract")`. If a real DB/event registry is involved, add `module-db`/`module-events` as needed, while avoiding excessive multi-group tagging that **re-runs expensive tests multiple times** across parallel jobs without adding extra assurance.

The `module-contract` group should assert **requests/responses, headers, body, status, routing, serializers**, not just `Mockito.verify(client).send(...)`. Integration depth depends on the real contract being protected.

## 6. Maven and Gradle: Filtering JUnit Tags Without Missing Tests

A tagging convention only works when Maven/Gradle **is configured so JUnit Platform reads tags**. Choose **one explicit execution mechanism** per build tool, then archive JUnit XML reports to prove the group's tests actually ran.

### 6.1. Maven Surefire with groups / excludedGroups

For JUnit Jupiter, Maven Surefire can use the `groups` property to **include a tag or tag expression**, and `excludedGroups` to exclude. For example:

```bash
# Run the fast module test group:
./mvnw -B -ntp -Dgroups=module-fast test

# Run repository/database integration tests:
./mvnw -B -ntp -Dgroups=module-db test

# Select both event and contract tests:
./mvnw -B -ntp '-Dgroups=module-events | module-contract' test

# Only fast tests belonging to the orders module:
./mvnw -B -ntp '-Dgroups=module-fast & orders' test
```

These examples assume the project has `spring-boot-starter-test`, `spring-modulith-starter-test`, and Maven Surefire supporting JUnit Platform. The `|`/`&` syntax belongs to **JUnit tag expressions**; quote them per your shell so special characters aren't interpreted prematurely. In Windows PowerShell, also quote the entire argument as shown in the example.

**Class naming issue:** Surefire searches by default for names like `*Test`, `*Tests`, `Test*`, `*TestCase`. `OrdersFastModuleTest` and `InventoryDbModuleTest` above match. If named `InventoryDbModuleIT`, Maven Failsafe typically uses `*IT` for the integration phase, while Surefire `test` may not pick it up automatically. In that case, configure Failsafe/lifecycle accordingly rather than assuming `-Dgroups` covers every test on the classpath.

### 6.2. Explicit Surefire Version and Test Engine Configuration

```xml
<!-- pom.xml, reference configuration snippet for JUnit Platform -->
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`failIfNoTests` causes a **module build required to have tests** to fail if no tests are found. However, in a multi-module Maven reactor, a library module with legitimately no tests might fail unexpectedly. Apply fail-on-empty **to specific test-owning modules or jobs**, rather than blindly across the whole reactor.

**Extra caution with tag filters:** a runner may discover test classes yet **execute zero methods** after tag filtering. Thus, `failIfNoTests` alone is not a complete guarantee that the `module-db` group has tests. CI should verify the executed `testcase`/`tests` count in the JUnit XML of the **right module**, or include a tag inventory check ensuring mandatory groups are non-empty.

### 6.3. Gradle: Creating Test Tasks per Tier

Gradle Groovy DSL example, assuming Java plugin and JUnit Platform are configured:

```groovy
// build.gradle, test selection configuration snippet only.
tasks.named('test', Test) {
    useJUnitPlatform()
}

tasks.register('moduleFastTest', Test) {
    group = 'verification'
    description = 'Run fast Spring Modulith module tests'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'module-fast'
    }
}

tasks.register('moduleDbTest', Test) {
    group = 'verification'
    description = 'Run module tests with real database'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'module-db'
    }
}

tasks.register('moduleEventsTest', Test) {
    group = 'verification'
    description = 'Run event consumer/module integration tests'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'module-events'
    }
}
```

Commands:

```bash
./gradlew moduleFastTest
./gradlew moduleDbTest
./gradlew moduleEventsTest

# To run the entire test source set as configured on the test task:
./gradlew test
```

The custom tasks above share `sourceSets.test` while filtering by tag; if `moduleDbTest` and `moduleEventsTest` share a class with both tags, that test may **run twice** when both tasks are invoked. This is not necessarily a bug, but cost must be accounted for and fixtures/DB must remain isolated.

**Note:** the default `test` task can still run heavy tests if all classes sit in the same source set without `excludeTags`. To keep the pipeline fast, **invoke the exact custom task**. If you add custom tasks to `check.dependsOn(...)`, every `./gradlew check` will run them too; don't assume merely splitting tasks automatically makes builds faster.

### 6.4. Post-Filter Reports Are Part of the Quality Gate

| Runner | Typical Report | Must Verify |
| --- | --- | --- |
| Maven Surefire | `target/surefire-reports/TEST-*.xml` | Contains tests for selected tag, no failures/errors, not 0 tests |
| Gradle custom task | `build/test-results/moduleFastTest/TEST-*.xml` (and similarly for other tasks) | Task not SKIPPED and testcases executed |
| CI job | Process exit code + JUnit report artifact | Nonzero exit if test fails or mandatory group did not execute |

**Recommended check:** before promoting a group into required checks, intentionally misspell `@Tag("module-db")` on a test branch and see whether the pipeline reports **"required module-db group empty"** or quietly passes green. This tests your test-selection policy, not just business logic.

## 7. Change-Based Group Selector: Safe Defaults and Auditability

Once `module-fast` runs on every PR, the next step is **selecting additional expensive groups based on changes**. However, simple file-path matching is insufficient to understand dependencies in Spring Modulith:

- A change to `orders/events/OrderPlaced.java` needs both producer tests **and** `notifications` consumer tests.
- Changing types on public interface `inventory.StockAvailability` can affect `orders` even if no `orders` files changed.
- Changing `pom.xml` or `build.gradle` can alter **all test contexts/serializers**.
- Renaming/moving a package can cause `ApplicationModuleTest` to bootstrap the wrong module.

### Proposed Selection Policy

```text
function selectTestGroups(changedFiles, impactGraph):
    selected = { "module-fast" }              // always included

    if changedFiles unknown, parse error, or changes affect
       build/plugin/dependency/module discovery/shared configuration:
        return ALL_GROUPS                      // fail closed

    owners = classifyChangedModules(changedFiles)
    impacted = owners + reverseDependents(owners, impactGraph)

    if public API / named interface / wiring changed:
        selected += { "module-direct" }
        include impacted owners' tests

    if SQL / migration / repository / transaction changed:
        selected += { "module-db" }
        include impacted modules' tests

    if event schema / producer / consumer / publication registry changed:
        selected += { "module-events" }
        include event producer and consumer tests

    if HTTP / Kafka / Rabbit / serializer / external client changed:
        selected += { "module-contract" }
        include adapter and affected consumer tests

    if module mapping unclear or required tag group is empty:
        return ALL_GROUPS                      // never auto-green

    return selected with reasons
```

This is **policy pseudocode**, not a built-in repository script. To automate it, build a version-controlled, independently tested selector. The selection rationale log should look like:

```text
PR #123:
changed:
  - src/main/java/com/acme/shop/orders/events/OrderPlaced.java
selected groups:
  - module-fast       [mandatory]
  - module-events     [event schema changed]
affected owners:
  - orders            [event producer]
  - notifications     [event consumer / reverse dependency]
not selected:
  - module-db         [no persistence contract change known]
  - module-contract   [no external adapter change known]
fallback:
  - full suite if dependency graph/classification unavailable
```

### Minimum Requirements for a Trustworthy Selector

1. **Owner mapping** from packages/test classes to real application modules.
2. **Reverse dependency awareness** or manual policy for public events/APIs.
3. **Detects file renames/deletes**, not only newly added lines.
4. **Knows global changes** that force a full-suite run.
5. **Never trusts self-declared test tags as full proof**; maintain a test inventory check.
6. **Logs/archives the selection plan** and reasons on each PR.
7. **Falls back to all groups** when the selector errors or lacks sufficient data.
8. **Periodic full regression** to cross-check what the selector might miss.

### Don't Turn Optimization into Check Skipping

An `@ApplicationModuleTest` tagged `module-contract` may be costly, yet a PR modifying shared Spring Boot config must still run it if config can affect clients. **Running only the "changed path" group without accounting for dependencies and config is architecturally wrong selection.**

A second optimization that often yields better returns before smart selection is **running groups in parallel with isolated infrastructure**, caching dependencies, splitting test classes into stable shards, and trimming context startup time. Not every project needs a complex selector from day one.

## 8. Sample Pipeline: Mandatory Groups, Focused Groups, and Required Gate

A trustworthy pipeline should evolve in two phases:

- **Initial safe phase:** run `module-fast` along with focused groups that have real tests in an explicit matrix on **every PR**. This is conservative and easy to audit; the team can measure costs before optimizing.
- **Verified optimization phase:** add the section 7 selector to choose a subset of focused groups on PRs while **never dropping `module-fast` or the architecture gate**, and falling back to the full suite if the selector fails.

### 8.1. Sample GitHub Actions Workflow Running Defined Groups

Assumes a **single-application Maven project** with tagged tests across all five groups, test classes matching Surefire patterns, Java 21 on the runner, and Testcontainers infrastructure supported by the runner:

```yaml
# .github/workflows/modulith-module-tests.yml
name: modulith-module-tests

on:
  pull_request:
  merge_group:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  module-fast:
    name: module-fast
    runs-on: ubuntu-latest
    timeout-minutes: 12
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven
      - name: Run fast module tests
        run: ./mvnw -B -ntp -Dgroups=module-fast test
      - name: Save fast JUnit report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-module-fast
          path: target/surefire-reports/TEST-*.xml
          if-no-files-found: error

  module-focused:
    name: module-focused / ${{ matrix.group }}
    runs-on: ubuntu-latest
    timeout-minutes: 25
    strategy:
      fail-fast: false
      matrix:
        group:
          - module-direct
          - module-db
          - module-events
          - module-contract
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven
      - name: Run selected module-test group
        run: ./mvnw -B -ntp "-Dgroups=${{ matrix.group }}" test
      - name: Save group JUnit report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-${{ matrix.group }}
          path: target/surefire-reports/TEST-*.xml
          if-no-files-found: error

  module-tests-gate:
    name: module-tests-gate
    needs: [module-fast, module-focused]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - name: Require successful module test jobs
        env:
          FAST_RESULT: ${{ needs.module-fast.result }}
          FOCUSED_RESULT: ${{ needs.module-focused.result }}
        run: |
          test "$FAST_RESULT" = "success"
          test "$FOCUSED_RESULT" = "success"
```

### What This Sample Does and Does Not Do

1. `module-fast` is a **separate job**, independent of whether Docker or HTTP servers for other groups can start.
2. `module-focused` runs **four groups** in a matrix; each group produces its own report artifact to pinpoint failures easily.
3. `module-tests-gate` uses `if: always()` and checks `needs.*.result`. If any job fails, cancels, or unexpectedly skips, the gate **does not treat it as PASS**.
4. The workflow has no `paths` filter, so build config/test config or docs changes **cannot drop the gate from the PR**.
5. `merge_group` is present for repositories using merge queues.
6. The `module-tests-gate` check only prevents merges when added to **branch protection/rulesets**. The architecture verifier must remain a **separate required check**, not replaced by the module tests gate.

**Intentional limitation:** this workflow is **conservative and runs all four focused groups**, without diff-based selection yet. If those groups do not yet have real tests, **do not copy the matrix into required CI and assume verification is achieved**. Before enforcing on protected branches, ensure at least one appropriate test exists in each enabled group and verify the report shows **tests > 0**. For multi-module Maven, target the exact module owning tests/reports or configure the reactor rather than assuming root `target/surefire-reports` always exists.

### 8.2. Moving Safely to a Selective Matrix

Once the section 7 selector is proven with test PRs:

1. Generate a **selection plan** containing tag groups and reasons, saved as an artifact.
2. Run `module-fast` and the architecture gate **unconditionally**.
3. Replace the static `module-focused` matrix with the list generated from the plan.
4. **Never use an empty matrix** without explicit handling: an empty matrix can cause a job not to run or throw errors depending on configuration.
5. You may run a baseline focused group always or emit an explicit "no focused group" status, but the **required aggregator must cross-check the plan** rather than assuming a skipped job passed.
6. If the planner errors/lacks data, output **all focused groups**; never return an empty list.
7. The required `module-tests-gate` must fail if a **planned group** did not execute, lacks a report, or did not PASS.
8. Periodically run the full suite on `main`/nightly and compare new incidents against PR selections to refine policy.

**Warning:** on GitHub Actions, a job skipped by `if` can report **Success/Skipped**, which is enough to satisfy a direct required check. Therefore, a **required aggregator** must verify the **planned** group list, execution status, and results, instead of setting every optional job directly as a required check and hoping GitHub distinguishes "intentional skip" from "tests never ran".

### 8.3. Preventing Different Test Groups from Dangerous Resource Sharing

Matrix jobs running concurrently on separate runners usually have isolated environments, but:

- Two `module-db` groups sharing a CI database can delete each other's data.
- Two event/broker groups sharing a consumer group or queue name can consume the wrong messages.
- Spring TestContext caching within a single job can still reuse singleton mock/fake/server state.
- If one test has both `module-db` and `module-events` tags, it can run **twice** across two matrix jobs; cleanup and idempotency must be sound.

Prefer Testcontainers/dynamic HTTP mock server ports, separate fixture keys, dedicated schemas/consumer groups, proper lifecycles, and per-group test reports. Do not force integration tests into unbounded parallelism solely to shave PR time.

## 9. Diagnosing Selection Bugs and Measuring Pipeline Effectiveness

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| `module-fast` passes green, but JUnit report lacks `OrdersFastModuleTest` | Wrong class name, source set, test filter, or profile | Check XML report and test discovery; fail on empty group |
| `module-db` runs with no PostgreSQL connection | Test mocked the repository or was mistagged | Inspect real beans/infrastructure; add SQL/constraint assertions |
| Changing `PaymentGateway` doesn't run `orders` tests | Selector only inspects modified files, ignoring reverse dependencies | Expand impact graph and run consumer tests |
| Changing `OrderPlaced` doesn't run `notifications` | Selected only producer; missed event consumers | Map event contracts → producer + consumers |
| `DIRECT_DEPENDENCIES` of `payments` doesn't include `orders` | Misunderstood dependency direction | CI must select **tests in `orders`**, not expand mode in `payments` |
| Same test class runs twice | Class has multiple tier tags and jobs run separately | Accept/measure cost, or split tier ownership cleanly |
| CI stays green despite typo in a group tag | Tag filter selects 0 tests while runner exits 0 | Guard JUnit testcase counts and test inventory |
| PR editing only `build.gradle` skips CI | Workflow has a `paths` filter | Remove path filter on required workflows |
| Optional job skipped yet merge still allowed | Required check attached directly to conditional job | Use a required aggregator cross-checking the selection plan |
| DB test passes alone, fails in suite | Shared schema/transaction, context cache, or container lifecycle | Check isolation and teardown per group |
| CI remains too slow despite split tags | `gradlew check`/`mvn test` still runs everything or cache misses | Invoke the right task/tag; measure test count and duration |
| A new module has no tags/no tests | Selector lacks inventory/owner mapping | Enforce test registration, full-suite fallback, and coverage review |

### Metrics to Track After Each PR

| Metric | Why It Matters |
| --- | --- |
| **Test count per group** | Detects empty groups or dropped tags |
| **PASS/FAIL rate and causes** | Separates business bugs from infrastructure failures |
| **Duration by group, median/p95** | Identifies real bottlenecks instead of guessing |
| **Spring context/container startup count** | Spots groups with excessive bootstrap overhead |
| **Flaky/retry rate** | Prevents integration groups from becoming false-alarm noise |
| **Selector fallback/full-suite frequency** | Shows whether the classifier is overly conservative or too weak |
| **Bugs caught only in full regression** | Measures miss rate of risk-based selection |

Do not set a goal to "minimize PR test count as much as possible". The decisive metric is **feedback time alongside a low escaped-defect rate**. If nightly runs repeatedly catch bugs that PRs should have caught, the selection policy is too weak and required groups must be expanded.

### A Useful Selector Validation Test

Make an intentional change to the **public API** of `payments`:

1. The selector must record owner `payments`.
2. The impact map must add **reverse dependent `orders`**.
3. The selection plan must include `orders`'s `module-direct` and relevant contract tests.
4. If contract tests are missing/mistagged, the gate must report **missing coverage** or trigger the full suite.
5. Once code is reverted to valid, the selected test suite must pass on the new commit.

Practice the same with `orders.events.OrderPlaced` to ensure both the `orders` producer and `notifications` consumer are selected.

## 10. Hands-on Exercise: Selecting Groups, Verifying, and Accepting

### Problem Statement

A team owns four modules—`orders`, `inventory`, `payments`, and `notifications`—per the diagram in section 3. The test inventory consists of:

```text
ArchitectureVerificationTest                [architecture, every PR]
OrdersFastModuleTest                       [module-fast, orders]
InventoryFastModuleTest                    [module-fast, inventory]
PaymentsFastModuleTest                     [module-fast, payments]
NotificationsFastModuleTest                [module-fast, notifications]
OrdersDependenciesModuleTest               [module-direct, orders]
InventoryDbModuleTest                      [module-db, inventory]
NotificationsEventModuleTest               [module-events, notifications]
PaymentsHttpContractModuleTest             [module-contract, payments]
KafkaExternalizationModuleTest             [module-events, module-contract]
```

Each `*ModuleTest` class can be executed via tag filter. `ArchitectureVerificationTest` lives in a **separate** structural quality gate, not as a tag inside the runtime module-test matrix.

### 10 Scenario Questions

1. PR A only edits an error message in `orders.internal.DefaultOrderOperations` without changing any contract. What is the minimum mandatory group to run?
2. PR B changes the return type of `payments.PaymentGateway`. Why is running only `PaymentsFastModuleTest` insufficient?
3. PR C changes the `inventory_stock` migration from `INTEGER` to `BIGINT`. Which group must use a real DB?
4. PR D adds a field to `OrderPlaced` and updates the `notifications` listener. Why doesn't testing the producer alone provide enough protection?
5. PR E changes the Kafka serializer and routing topic. Does a passing `PublishedEvents` test prove broker messages are right?
6. PR F only edits `pom.xml` to upgrade Spring Boot/Modulith versions. What might a path-only selector miss?
7. After adding `@Tag("module-db")` to a test that completely mocks `StockAvailability`, should it be considered as testing the database?
8. A test carries two tier tags: `module-events` and `module-db`. What happens if both corresponding Gradle tasks are run?
9. The GitHub Actions optional `module-contract` job is skipped, yet a direct required check still turns green. How should the gate design change?
10. Why run periodic full regression even when a risk-based selector has shortened PR times?

### Suggested Answers

1. **`module-fast` for `orders`** and the architecture verifier (every PR); if other event/DB rules are involved, add groups based on actual risk.
2. Because **`orders` is a consumer of `payments`'s public API**. You must select `orders` tests (and appropriate `module-direct`) to verify new wiring/contracts.
3. **`module-db` for `inventory`** with PostgreSQL/Testcontainers, real migrations, and SQL assertions. Mocked repositories do not catch column-type errors.
4. Both **producer `orders` and consumer `notifications`** must run; event schema mismatches can break listener deserialization/mapping/handling.
5. **No.** `PublishedEvents` observes Spring application events. You need `module-contract` with a real Kafka/broker and real serializer/routing, along with reviewing event externalization.
6. Framework version changes can alter auto-configuration, context bootstrap, TestContext, serializers, module discovery, and even the test engine; **full-suite fallback** is needed.
7. **No.** Tags only assist test selection; the test body must exercise real repositories/SQL/database.
8. The test may **execute twice** when both groups run independently; fixtures must be isolated and CI must account for cost.
9. Use a **required aggregator** that always runs, reads the selection plan, and verifies each requested group executed/passed, rather than trusting an optional job's "skipped success".
10. To catch **selector blind spots**, measure regressions that only surface in the full suite, then refine mappings/selection policy.

### Acceptance Procedure on a Test PR

1. Tag per the matrix, run `module-fast` on a local build, and verify the JUnit report contains `OrdersFastModuleTest`.
2. Make a dummy edit in `inventory.internal.JdbcStockAvailability`, and verify the selector picks `module-db`.
3. Make an edit in `orders.events.OrderPlaced`, and verify the selector picks `module-events` for `notifications`.
4. Temporarily misspell `@Tag("module-db")`, and verify the gate reports missing tests instead of PASS.
5. Edit build configuration, and verify fallback to **all groups**.
6. On a real PR, verify both the required `module-tests-gate` and architecture gate are bound to the commit under review.
7. Post-merge/periodically, run full regression and reconcile against selection logs from recent PRs.

### Pre-Rollout Checklist

- [ ] Clear inventory of module tests and module owners exists.
- [ ] Tier tags signify **verified against real infrastructure**, not just naming.
- [ ] `module-fast` runs on every PR, with no path filter that can bypass it.
- [ ] Bootstrap mode (`STANDALONE`, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`) is chosen according to the scope of **real beans** under test.
- [ ] When public APIs change, the selector accounts for **reverse dependencies**; event contract changes cover both producer/consumer.
- [ ] Build/plugin/module-discovery/shared-config changes have a **full-suite fallback**.
- [ ] Maven Surefire/Gradle JUnit Platform runs the right groups; no test classes are dropped due to naming/source sets.
- [ ] Reporting step checks **executed test count > 0** for every selected mandatory group.
- [ ] Test DBs, brokers, and HTTP servers have proper isolation/lifecycle when running concurrently.
- [ ] Selection plan and reasons for selecting/omitting groups are recorded on the PR.
- [ ] Required gate does not treat requested groups that were skipped/cancelled as PASS.
- [ ] Architecture verifier still runs on every PR **independently** of module-test selection.
- [ ] Full regression runs on main/nightly and tracks bugs caught exclusively there.

**Conclusion:** Selecting module test groups is not merely placing `@Tag` and filtering by package name. You must combine **the dependency graph (including reverse impact), change risk, level of real infrastructure in tests, CI cost, and execution evidence**. Keep `module-fast` and the architecture gate always running; select `module-direct`, `module-db`, `module-events`, and `module-contract` when relevant; fall back to the full suite when uncertain; and never let a skipped or empty group become a false-green quality gate.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [JUnit User Guide — Tags and Filtering](https://docs.junit.org/current/user-guide/#writing-tests-tagging-and-filtering)
- [Apache Maven Surefire — Using JUnit Platform and Tag Filtering](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven Surefire — Test Inclusion Patterns](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [Gradle — Testing in Java & JVM Projects, Tags](https://docs.gradle.org/current/userguide/java_testing.html)
- [Spring Boot — Testing with Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [GitHub Actions — Workflow Syntax and Matrix](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub Actions — Skipped Jobs and Conditions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-jobs-with-conditions)
- [GitHub — Troubleshooting Required Status Checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)
