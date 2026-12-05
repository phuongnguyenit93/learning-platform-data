# Tiering Fast Tests and Infrastructure Tests

A Spring Modulith application pipeline typically faces two competing demands: **early feedback for developers** and **catching bugs that only real infrastructure reveals**. If every `@ApplicationModuleTest` boots PostgreSQL, a broker, and a mock web server together, pull requests become slow and prone to environment errors. If only Mockito is run, migration, transaction, serialization, and post-commit event handling bugs can slip through even while every test is green.

The lesson **"Tiering Fast Tests and Infrastructure Tests"** belongs to the **CI and quality gates** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`: verifying architectural boundaries with `ApplicationModules`, testing module behavior with `@ApplicationModuleTest`, guarding events/databases/integrations, and turning the results into CI quality gates. The focus here is **not selecting tags based on which module just changed**, but designing **the assurance boundaries of each tier**, implementing those tiers in Java/JUnit, and separating execution times in the pipeline without leaving verification gaps.

## 1. Tiering by Real Risk, Not Just Annotation Names

A test tier is defined by **what real components are running and what kinds of bugs the assertions can observe**. `@ApplicationModuleTest` does not automatically make a test "fast" or "infrastructure"; bootstrap mode only limits which application modules are loaded. A `STANDALONE` test can still use a real database. A `DIRECT_DEPENDENCIES` test can run fast if dependencies are purely in-memory.

| Tier | What Remains Real? | What Is Typically Substituted? | Primary Bugs to Catch |
| --- | --- | --- | --- |
| **A — Architecture & pure unit** | Java classes, module dependency model, pure domain functions | Does not boot Spring context | Cycles, internal API access, logic rule errors |
| **B — Fast module** | Spring beans/use cases of **one module**, publisher | Mock/fake **cross-module ports** | Intra-module wiring, business branches, event producers |
| **C — Persistence & transactions** | Repositories, `DataSource`, database dialect, migrations, transaction manager | Production database replaced by **same-type test DB** | SQL, constraints, rollbacks, commits |
| **D — Events & external adapters** | Transactional listeners, event state, HTTP/broker clients, serialization | External services replaced by test server/broker | Post-commit, side effects, routing, HTTP status, message format |
| **E — Risk-driven broad flows** | Multiple real modules, possibly including DB and broker | External production dependencies stay isolated | Cross-module contracts, multi-boundary regressions |

The tiers are **not a mutually exclusive hierarchy**. A Tier D test does not make `ApplicationModules.verify()` redundant; Tier B does not prove SQL is valid; Tier C does not prove a consumer received an event. A **complementary set of evidence** matched to the risk level is needed.

### Don't Set Budgets Using Arbitrary Gut-Feel Numbers

| Decision | Measurement Principle |
| --- | --- |
| Tier A/B run on every PR | Prioritize short feedback; measure median/p95 and number of Spring contexts actually bootstrapped |
| Tier C/D may run longer | Separate tasks/jobs for appropriate timeouts, logs, and infrastructure |
| Tier E | Focus on a few critical journeys rather than duplicating every lower-tier test |
| Time limits | Set after measuring the project; never assume "all integration tests must finish under N seconds" |

**Anti-pattern:** relabeling a Testcontainers test as `fast` to reduce CI time. The tag changes, yet Docker, migrations, and lifecycle issues remain; split the test scope properly or optimize fixtures instead.

```mermaid
flowchart TD
    PR["Pull request changes"]
    PR --> A["Tier A: architecture + pure unit"]
    A --> B["Tier B: fast module, no external infra"]
    B --> C["Tier C: PostgreSQL/migration/transaction"]
    C --> D["Tier D: post-commit events, HTTP/broker"]
    D --> E["Tier E: multi-module critical journey"]
    A --> G["Required CI policy"]
    B --> G
    C --> G
    D --> G
    E --> G
```

The diagram depicts **expanding assurance scope**, not an obligation for jobs to run sequentially along the arrows. CI can run Tiers A/B and C/D in parallel after compilation. What matters is that **required jobs execute and pass**, never skipped yet counted as successful.

## 2. A Sample Application and Infrastructure Boundaries to Verify

Consider `ShopApplication` with three main modules:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderOperations.java
│   ├── events/
│   │   ├── OrderPlaced.java
│   │   └── package-info.java
│   └── internal/
│       ├── OrderInputPolicy.java
│       └── DefaultOrderOperations.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/JdbcStockAvailability.java
└── notifications/
    └── internal/OrderPlacedListener.java

src/main/resources/db/migration/
├── V1__inventory_stock.sql
└── V2__notification_receipts.sql
```

Root application:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

The `orders` module only references the public port of `inventory`:

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

import java.util.UUID;

public interface OrderOperations {
    UUID place(String sku, int quantity);
}
```

The event is an immutable value object. Since `notifications` uses this type, the `orders.events` package must be exposed via a named interface:

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {
}
```

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Pure validation logic to serve as the target for unit testing:

```java
// src/main/java/com/acme/shop/orders/internal/OrderInputPolicy.java
package com.acme.shop.orders.internal;

final class OrderInputPolicy {

    static void requireValid(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order input");
        }
    }

    private OrderInputPolicy() {
    }
}
```

Production service using the stock port and Spring event publisher:

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final StockAvailability stock;
    private final ApplicationEventPublisher publisher;

    DefaultOrderOperations(
            StockAvailability stock,
            ApplicationEventPublisher publisher
    ) {
        this.stock = stock;
        this.publisher = publisher;
    }

    @Override
    public UUID place(String sku, int quantity) {
        OrderInputPolicy.requireValid(sku, quantity);
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        UUID orderId = UUID.randomUUID();
        publisher.publishEvent(
                new OrderPlaced(orderId, sku, quantity));
        return orderId;
    }
}
```

This version **does not persist orders to a database** so that Tier B stays genuinely isolated. When testing the database, we test the repository in `inventory`. When testing after-commit events, `notifications` has a transaction manager/database and a transactional stimulus from `Scenario`.

```mermaid
flowchart LR
    N["notifications"] -->|"References OrderPlaced API"| O["orders"]
    O -->|"StockAvailability API"| I["inventory"]
    I --> DB[("Test PostgreSQL<br/>inventory_stock")]
    N --> LOG[("Test PostgreSQL<br/>notification_receipts")]
    O -.->|"Runtime publish"| N
```

Notice the Java arrow direction: `notifications → orders` because the listener imports `OrderPlaced`; the runtime event direction is reversed. Do not infer that `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` in `orders` loads the `notifications` consumer; it only loads **dependencies** of the module under test.

## 3. Tier A: Architecture and Pure Unit Tests Must Not Depend on Spring Context

The two tests below require **compiled classes/JUnit**, with no Docker or DB connection needed.

### 3.1. Verifying the Right Application Module Graph

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void verifiesArchitectureAndExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertAll(
            () -> assertTrue(modules.getModuleByName("orders").isPresent()),
            () -> assertTrue(modules.getModuleByName("inventory").isPresent()),
            () -> assertTrue(modules.getModuleByName("notifications").isPresent())
        );

        modules.verify();
    }
}
```

`verify()` checks Spring Modulith architectural rules such as **dependency cycles, internal API access, and allowed dependencies**. Asserting the discovered modules prevents the check from passing green on an **incomplete module graph**. Architecture is not verified by booting the full Spring context and asserting `contextLoads()`.

**Keep this test outside any excluded filter in the fast job**; it must execute on every PR, even before database/broker tests run.

### 3.2. Testing Input Conditions Without Starting Spring

```java
// src/test/java/com/acme/shop/orders/internal/OrderInputPolicyTest.java
package com.acme.shop.orders.internal;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderInputPolicyTest {

    @Test
    void acceptsValidSkuAndQuantity() {
        assertDoesNotThrow(
                () -> OrderInputPolicy.requireValid("SKU-7", 2));
    }

    @Test
    void rejectsInvalidInput() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderInputPolicy.requireValid("", 2));
        assertThrows(IllegalArgumentException.class,
                () -> OrderInputPolicy.requireValid("SKU-7", 0));
        assertThrows(IllegalArgumentException.class,
                () -> OrderInputPolicy.requireValid(null, 1));
    }
}
```

Pure unit tests run fast and give sharp diagnostics when only validation rules change. However, they **do not detect** a missing `StockAvailability` bean in the module context or `OrderPlaced` failing to publish. Those failures belong to Tier B.

### Negative Testing for Tier A

- Temporarily change `quantity <= 0` to `quantity < 0`: the unit test must turn red on the zero-quantity case.
- Make `orders` import a `public`-declared `inventory.internal.JdbcStockAvailability`: `verify()` must turn red even though the compiler allows it (assuming closed module model).
- Revert both changes: tests return to PASS.

If the test is skipped by a filter or swallows exceptions so the process exits 0, Tier A **is no longer a quality gate**, even if the logs contain the word "verify".

## 4. Tier B: Fast @ApplicationModuleTest with Mocked Cross-Module Dependencies

Tier B does not boot PostgreSQL or Kafka just to test order placement rules. It keeps **`DefaultOrderOperations` and Spring's `ApplicationEventPublisher` real**, while mocking `StockAvailability` from `inventory` because this tier does not yet verify `inventory`'s repository.

```java
// src/test/java/com/acme/shop/orders/OrdersFastModuleTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@Tag("fast")
@ApplicationModuleTest
class OrdersFastModuleTest {

    @Autowired
    OrderOperations orders;

    @MockitoBean
    StockAvailability stock;

    @Test
    void publishesOrderEventWhenStockIsAvailable(
            PublishedEvents events) {
        when(stock.available("SKU-7", 2)).thenReturn(true);

        UUID orderId = orders.place("SKU-7", 2);

        verify(stock).available("SKU-7", 2);
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::quantity, 2))
                .hasSize(1);
    }

    @Test
    void rejectsInvalidInputBeforeCallingInventory(
            PublishedEvents events) {
        assertThrows(IllegalArgumentException.class,
                () -> orders.place("SKU-7", 0));

        verifyNoInteractions(stock);
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }

    @Test
    void doesNotPublishWhenInventoryRejects(
            PublishedEvents events) {
        when(stock.available("SKU-7", 9)).thenReturn(false);

        assertThrows(IllegalStateException.class,
                () -> orders.place("SKU-7", 9));

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

**Execution conditions:** the example uses Spring Framework 6.2+ with `@MockitoBean`, the Spring Modulith test starter, and JUnit Jupiter. The class sits in the `orders` package so `@ApplicationModuleTest` detects the corresponding module. If the classpath contains auto-configuration that initializes an unrelated `DataSource`, the team needs a controlled test profile/configuration isolating infrastructure; **never assume `STANDALONE` disables all external auto-configuration**.

### Why Is This Still a Valuable Test?

1. Spring actually instantiates the service and injects correctly typed fake/mocked beans.
2. The real use case verifies validation and success/failure branches.
3. `PublishedEvents` receives events **from the real publisher** rather than mocking `ApplicationEventPublisher`.
4. No Docker required, yielding fast feedback and minimal environmental coupling.

### Don't Extrapolate Beyond What the Test Proves

| Proven | Not Yet Proven |
| --- | --- |
| `OrderOperations.place(...)` calls `StockAvailability` properly | `JdbcStockAvailability` SQL is valid |
| Event `OrderPlaced` is **published** in the test context | Consumer `notifications` ran |
| Bean wiring in `orders` module matches | Transaction committed or `AFTER_COMMIT` fired |
| Stock allow/reject logic | Database constraints or broker contracts are valid |

**Negative test:** modify production code to publish `OrderPlaced` even when stock is insufficient; `doesNotPublishWhenInventoryRejects` must turn red. Yet when intentionally breaking an SQL query in `inventory.internal`, these tests can remain green because `StockAvailability` is mocked—**which is why Tier C exists**.

## 5. Tier C: PostgreSQL, Migrations, and Transactions Must Be Real

Suppose `inventory` owns the `inventory_stock` table. When a PR edits SQL, migrations, or transactions, a test that only mocks the interface is insufficient. Tier C runs **the real adapter/repository** connected to a **test PostgreSQL**, not production or an H2 database with a different dialect.

### 5.1. Minimal Implementation and Migration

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
        Integer actual = jdbc.queryForObject(
                "SELECT available_quantity FROM inventory_stock " +
                "WHERE sku = ?",
                Integer.class, sku);
        return actual != null && actual >= quantity;
    }
}
```

```sql
-- src/main/resources/db/migration/V1__inventory_stock.sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0)
);
```

This is a PostgreSQL Flyway migration. If your project uses Liquibase, substitute the equivalent changelog; do not add two migration tools just for "extra test safety". With recent Flyway versions, the `flyway-database-postgresql` artifact may be required alongside `flyway-core` and the PostgreSQL driver. Test data must be created on a **fresh/isolated** DB, never using production credentials.

### 5.2. Module Test Using Spring-Managed @ServiceConnection

The following example uses **Spring Boot test-managed Testcontainers** instead of JUnit's `@Container`. The container bean follows the Spring context lifecycle, which is convenient when TestContext caches contexts across multiple test classes.

```java
// src/test/java/com/acme/shop/inventory/InventoryDatabaseIT.java
package com.acme.shop.inventory;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Tag("infra")
@Tag("infra-db")
@ApplicationModuleTest
@ActiveProfiles("infra")
@Import(InventoryDatabaseIT.DatabaseFixture.class)
class InventoryDatabaseIT {

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    StockAvailability inventory;

    @Autowired
    PlatformTransactionManager transactions;

    @TestConfiguration(proxyBeanMethods = false)
    static class DatabaseFixture {

        @Bean
        @ServiceConnection
        PostgreSQLContainer<?> postgres() {
            return new PostgreSQLContainer<>("postgres:16-alpine");
        }
    }

    @BeforeEach
    void cleanPreviousFixtures() {
        jdbc.update(
                "DELETE FROM inventory_stock WHERE sku LIKE 'TEST-%'");
    }

    @Test
    void readsDataInsertedIntoRealPostgres() {
        jdbc.update(
                "INSERT INTO inventory_stock " +
                "(sku, available_quantity) VALUES (?, ?)",
                "TEST-SKU-7", 3);

        assertThat(inventory.available("TEST-SKU-7", 2)).isTrue();
        assertThat(inventory.available("TEST-SKU-7", 4)).isFalse();
    }

    @Test
    void rollsBackBothStatementsOnDuplicateKey() {
        TransactionTemplate tx =
                new TransactionTemplate(transactions);

        assertThatThrownBy(
                () -> tx.executeWithoutResult(status -> {
                    jdbc.update(
                        "INSERT INTO inventory_stock " +
                        "(sku, available_quantity) VALUES (?, ?)",
                        "TEST-DUPLICATE", 2);
                    jdbc.update(
                        "INSERT INTO inventory_stock " +
                        "(sku, available_quantity) VALUES (?, ?)",
                        "TEST-DUPLICATE", 3);
                })
        ).isInstanceOf(DataIntegrityViolationException.class);

        Long count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM inventory_stock WHERE sku = ?",
                Long.class, "TEST-DUPLICATE");
        assertThat(count).isZero();
    }
}
```

### 5.3. Accompanying Profile and Dependencies

Sample `src/test/resources/application-infra.yml`:

```yaml
spring:
  flyway:
    enabled: true
  sql:
    init:
      mode: never
```

`@ServiceConnection` dynamically supplies JDBC connection details from the container; never hard-code `spring.datasource.url` to a production address. The test requires `spring-boot-starter-jdbc`, the PostgreSQL driver, Flyway/Liquibase, `spring-boot-testcontainers`, and Testcontainers PostgreSQL. When using `@Bean @ServiceConnection`, Spring Boot manages start/stop of the container bean; **do not also attach JUnit's `@Container` to the same instance**.

### 5.4. What Tier C Actually Proves

- The real repository/SQL reads data from the migrated schema.
- PostgreSQL detects duplicate primary keys; the transaction rolls back **both inserts**, not merely failing on the second statement.
- There is no `@Transactional` wrapping the test method in the example; assertions outside `TransactionTemplate` read state after rollback. If test-level `@Transactional` were placed on the method, uncommitted data could still be visible within the same transaction, misleading conclusions about production commits.
- Does not verify event publishers/consumers or Kafka/HTTP contracts. Those obligations belong to Tier D.

**Negative test:** change the SQL in `JdbcStockAvailability` to reference a nonexistent column: the DB test must turn red, while `OrdersFastModuleTest` can still pass green. This is an important sanity check: if even the DB test stays green, check whether the repository was accidentally replaced by a `@MockitoBean`.

## 6. Tier D: Testing Post-Commit Listeners, Not Just Published Events

Event processing carries different risks from standalone SQL: listeners may run asynchronously, only after commit, or be retried. A Tier B `PublishedEvents` test only proves **the producer emitted the event**; it is not proof that the `notifications` listener persisted data.

Sample real consumer in the `notifications` module:

```java
// src/main/java/com/acme/shop/notifications/internal/OrderPlacedListener.java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final JdbcTemplate jdbc;

    OrderPlacedListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        jdbc.update(
                "INSERT INTO notification_receipts (order_id, sku) " +
                "VALUES (?, ?)",
                event.orderId(), event.sku());
    }
}
```

Corresponding migration:

```sql
-- src/main/resources/db/migration/V2__notification_receipts.sql
CREATE TABLE notification_receipts (
    order_id UUID PRIMARY KEY,
    sku VARCHAR(80) NOT NULL
);
```

`@ApplicationModuleListener` is Spring Modulith's shortcut for a transactional/async module event listener. The consumer imports `orders.events.OrderPlaced` via a valid named interface, yet a test placed in `notifications` must **bootstrap the `notifications` module itself**, not `orders` in `STANDALONE`.

### JUnit Using Scenario to Await Real Side Effects

```java
// src/test/java/com/acme/shop/notifications/NotificationsEventIT.java
package com.acme.shop.notifications;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("infra")
@Tag("infra-events")
@ApplicationModuleTest
@ActiveProfiles("infra")
@Import(NotificationsEventIT.DatabaseFixture.class)
class NotificationsEventIT {

    @Autowired
    JdbcTemplate jdbc;

    @TestConfiguration(proxyBeanMethods = false)
    static class DatabaseFixture {

        @Bean
        @ServiceConnection
        PostgreSQLContainer<?> postgres() {
            return new PostgreSQLContainer<>("postgres:16-alpine");
        }
    }

    @Test
    void persistsNotificationAfterTransactionalEvent(
            Scenario scenario) {
        UUID id = UUID.randomUUID();
        OrderPlaced event = new OrderPlaced(id, "SKU-7", 2);

        scenario.publish(event)
                .andCleanup(() -> jdbc.update(
                        "DELETE FROM notification_receipts WHERE order_id = ?",
                        id))
                .andWaitAtMost(Duration.ofSeconds(8))
                .andWaitForStateChange(
                        () -> jdbc.queryForObject(
                                "SELECT COUNT(*) FROM notification_receipts " +
                                "WHERE order_id = ?",
                                Long.class, id),
                        count -> count != null && count == 1L)
                .andVerify(count -> assertThat(count).isEqualTo(1L));
    }
}
```

**Why `Scenario`?** It creates a transaction for the stimulus and awaits a condition, fitting transactional listeners. Instead of `Thread.sleep(...)` with an arbitrary duration, the test observes **a record written by the real consumer** within a finite timeout. `Scenario.publish(...)` uses its own transaction; committed data does not automatically roll back with an outer test method, making `andCleanup(...)` essential.

This setup requires PostgreSQL/Flyway like Tier C and real listener infrastructure bootstrapped; projects enabling the Event Publication Registry may also require its persistence schema. If your listener sends HTTP/email instead of writing to a DB, use a fake external gateway **at the far end** while keeping the real listener and asserting an observable side effect.

### Distinguishing Three Levels of Conclusions

| Assertion | Valid Conclusion |
| --- | --- |
| `PublishedEvents` contains `OrderPlaced` | Producer published the Spring application event |
| `Scenario` waits for `notification_receipts` row to appear | Consumer/transaction path created a side effect in the test DB |
| Broker consumer receives a real message | Message crossed transport and consumer probe; does not guarantee an external business consumer processed it |

Do not conflate these conclusions; that is why tiering must rely on **real observed side effects**, rather than tests sharing annotations.

## 7. Extended Tier D: Real HTTP/Broker on the Client Side, Simulated Partner

The infrastructure tier does not always require Docker. When testing **outbound HTTP**, a mock server listening on a loopback socket already delivers more value than mocking `RestClient` or mocking the entire adapter. When testing Kafka/RabbitMQ, a Testcontainers broker matching the production infrastructure type is better than `Mockito.verify(template).send(...)`.

### 7.1. A Small HTTP Adapter Testable Without Booting All of Spring

Place the adapter in `notifications.internal` to keep the example within existing modules:

```java
// src/main/java/com/acme/shop/notifications/internal/WebhookHttpClient.java
package com.acme.shop.notifications.internal;

import java.util.Map;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

final class WebhookHttpClient {

    private final RestClient client;

    WebhookHttpClient(RestClient client) {
        this.client = client;
    }

    void send(UUID orderId) {
        client.post()
                .uri("/hooks/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .body(Map.of("orderId", orderId.toString()))
                .retrieve()
                .toBodilessEntity();
    }
}
```

This is a webhook notification helper adapter; it is not an auto-scanned bean because we omitted `@Component`. That is **intentional**: the test below checks the **transport contract** without bootstrapping `OrderPlacedListener`, PostgreSQL, or the application context.

```java
// src/test/java/com/acme/shop/notifications/internal/WebhookHttpIT.java
package com.acme.shop.notifications.internal;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("infra")
@Tag("infra-http")
class WebhookHttpIT {

    @Test
    void sendsJsonRequestOverLoopbackHttp() throws Exception {
        MockWebServer stub = new MockWebServer();
        stub.start();

        try {
            stub.enqueue(new MockResponse().setResponseCode(202));

            WebhookHttpClient client = new WebhookHttpClient(
                    RestClient.builder()
                            .baseUrl(stub.url("/").toString())
                            .build());

            UUID id = UUID.fromString(
                    "00000000-0000-0000-0000-000000000042");
            client.send(id);

            RecordedRequest request =
                    stub.takeRequest(2, TimeUnit.SECONDS);

            assertThat(request).isNotNull();
            assertThat(request.getMethod()).isEqualTo("POST");
            assertThat(request.getPath()).isEqualTo("/hooks/orders");
            assertThat(request.getHeader("Content-Type"))
                    .contains("application/json");
            assertThat(request.getBody().readUtf8())
                    .contains(id.toString());
        } finally {
            stub.shutdown();
        }
    }
}
```

With OkHttp MockWebServer 4.x, `start()` opens a socket on a dynamic test port and `shutdown()` closes the server. `try/finally` guarantees resource cleanup even if assertions fail. The JUnit method exercises the **real** adapter and `RestClient`; only the upstream provider is stubbed.

**Proven:** method/path/header/body are transmitted over loopback HTTP, the server responds 202, and the adapter does not throw. **Not yet proven:** the adapter is properly injected via Spring or invoked by the production listener; checking wiring requires an `@ApplicationModuleTest` with the appropriate test beans/configuration.

If your project uses WebFlux `WebClient`, requests trigger on subscribing to `Mono`/`Flux`; you must use `StepVerifier` or a subscriber rather than only constructing the publisher. For retries/timeouts, configure the real production client settings and simulate response delays/socket faults; never treat "server returned 503" as "connection refused".

### 7.2. When a Broker and Event Externalization Are Needed

A Kafka/RabbitMQ smoke test belongs to the infrastructure tier if:

- There is a **real test broker** (e.g., Testcontainers Kafka/RabbitMQ) and the client connects over the mapped port.
- For Kafka, assert topic/key/payload and a test consumer receiving the record; for RabbitMQ, assert exchange/routing/queue/binding plus delivery result.
- If the goal is Spring Modulith externalization, trigger **the business use case that publishes the event** rather than calling `KafkaTemplate.send(...)` directly and concluding externalization works.
- Distinguish producer send acknowledgement from consumer committed side effects; retry cases require idempotency tests.

A supported configuration snippet for Spring Boot 3.1+ with Testcontainers Kafka:

```java
// Example test fixture: requires spring-boot-testcontainers,
// Testcontainers Kafka/JUnit, Spring Kafka, and Docker runtime.
@Testcontainers
class KafkaTransportIT {

    @Container
    @ServiceConnection
    static ConfluentKafkaContainer kafka =
            new ConfluentKafkaContainer(
                    "confluentinc/cp-kafka:7.8.1");

    // @Test: real KafkaTemplate sends a record, real consumer probe reads
    // and asserts topic/key/payload with a finite timeout.
}
```

This is only a **Kafka infrastructure skeleton**, not a complete test: the `org.testcontainers.kafka.ConfluentKafkaContainer` namespace depends on the Testcontainers version, and `@ServiceConnection` depends on Spring Boot's integration. Without a broker consumer assertion, starting the container alone proves nothing about the messaging contract.

### Avoid Turning the Infrastructure Tier into "The Whole Application"

Tier D can be **very narrow adapter tests**: HTTP transport tests do not necessarily need database modules loaded; listener tests do not need `orders` loaded because the event type is already public API. That is the value of tiering: **each test brings only the real dependencies required to establish its evidence**.

## 8. Separating Fast and Infrastructure Execution with Gradle/Maven

### 8.1. A Single Identification Convention

A straightforward convention:

- Tests requiring real infrastructure carry **`@Tag("infra")`** plus detailed tags such as `infra-db`, `infra-events`, `infra-http`.
- Architecture, unit, and fast module tests **do not carry `infra`**; they may carry `@Tag("fast")` for clearer reporting.
- Each test class should have one **primary assurance goal**. A test needing both a database and a broker still carries `infra`; if goals grow too broad, split into independent classes for easier failure diagnosis.

**Do not classify solely by `*IT` filename** if the team already uses explicit tags, because an `@ApplicationModuleTest` needing a DB could be named `*Test` and accidentally run in the fast tier. Conversely, if Maven Failsafe is organized around `*IT`, both names and tags must stay consistent.

### 8.2. Gradle: One Source Set, Two Test Tasks

Sample `build.gradle` (Groovy DSL) once Java/Spring Boot and JUnit Platform are configured:

```groovy
// Default test task runs architecture + unit + module-fast.
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'infra'
    }
}

// Runs all tests carrying @Tag("infra").
tasks.register('infrastructureTest', Test) {
    group = 'verification'
    description = 'Run tests using real DB, events or HTTP/broker'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'infra'
    }

    shouldRunAfter tasks.named('test')
}
```

Sample commands:

```bash
# Fast tier: excludes tests tagged infra
./gradlew test

# Infrastructure tier: selects tests tagged infra
./gradlew infrastructureTest

# Both tiers, when running manually:
./gradlew test infrastructureTest
```

`shouldRunAfter` only expresses **relative order when both tasks are requested**; it **does not automatically wire `infrastructureTest` into `check`**. If `./gradlew check` must also cover infrastructure in a pre-merge pipeline, attach an explicit task dependency/policy. Never invoke `check` and assume a newly registered task ran.

Note that untagged tests still run in the `test` task. Therefore, to keep the fast tier truly fast, **verify no Docker/broker test forgot the `infra` tag**.

### 8.3. Maven: Fast Surefire, Infrastructure Failsafe

With Maven, an explicit option is:

- JUnit tests in the fast tier named `*Test`, executed during **Surefire/`test`**.
- Infrastructure tests named `*IT` (such as `InventoryDatabaseIT`, `NotificationsEventIT`, and `WebhookHttpIT`), executed during **Failsafe/`integration-test` and `verify`**.

Sample Failsafe snippet for `pom.xml` (plugin version managed/pinned per project policy):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

```bash
# Maven fast tests:
./mvnw -B -ntp test

# Run full lifecycle through verify: Surefire + Failsafe.
./mvnw -B -ntp verify
```

**Difference from Gradle above:** `mvn verify` typically runs fast tests and then integration tests, not "infrastructure only". If split into two CI jobs both starting from source, the `verify` job may re-run the fast group; acceptable when simplicity wins, or create a separate Maven profile/module when cost is genuinely high.

**Warning:** adding the Failsafe plugin alone **is insufficient** if tests don't match inclusion patterns, lack the JUnit Platform engine, or get suppressed by `-DskipITs`/`-DskipTests`. In a multi-module reactor, reports reside inside the test-owning module directory, not necessarily at root. Verify both `target/surefire-reports` and `target/failsafe-reports` contain the expected testcases.

### Mandatory Rule: A Selected Tier Must Actually Have Tests

A command exiting 0 with **0 JUnit testcases** is not proof of a passing quality gate. In CI, after running each tier, you must:

1. Verify the JUnit XML report for **the exact test task** exists.
2. Count executed tests, subtracting skipped tests if required by policy.
3. Fail the job if a mandatory group is empty, skipped, or missing its report.
4. Archive reports as artifacts and display test counts per tier.

Never use `-x test`, `-DskipTests`, `-DskipITs`, or `|| true` in a required gate. When a project has no infrastructure tests yet, **state the coverage gap explicitly** rather than promoting an empty job as verified integration.

## 9. Two-Tier CI: Fast Feedback, Fail-Closed, and Evidence-Backed

A pipeline can **run the fast tier first** to save infrastructure when a PR already fails architecture or logic, and then run Tiers C/D. To reduce wall-clock latency when infrastructure is stable, both tiers can also run in parallel; quality policy remains unchanged as long as **all required checks must pass**.

### 9.1. Illustrative Gradle Workflow

The following example uses two jobs `fast` and `infrastructure`, plus an aggregator job `module-tier-gate`. Assumes the project declared the Gradle test tasks from section 8 and CI runners support Docker for Testcontainers:

```yaml
# .github/workflows/modulith-test-tiers.yml
name: modulith-test-tiers

on:
  pull_request:
  merge_group:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  fast:
    name: modulith-fast
    runs-on: ubuntu-latest
    timeout-minutes: 12
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - uses: gradle/actions/setup-gradle@v4

      - name: Run architecture + unit + fast module tests
        run: ./gradlew test --no-daemon

      - name: Require non-empty JUnit evidence
        run: |
          python3 - <<'PY'
          from pathlib import Path
          import xml.etree.ElementTree as ET

          files = list(Path("build/test-results/test").glob("TEST-*.xml"))
          if not files:
              raise SystemExit("FAST gate has no JUnit reports")

          suites = [ET.parse(path).getroot() for path in files]
          tests = sum(int(s.get("tests", "0")) for s in suites)
          skipped = sum(int(s.get("skipped", "0")) for s in suites)
          if tests - skipped <= 0:
              raise SystemExit("FAST gate executed zero non-skipped tests")
          print(f"FAST: {tests - skipped} executed JUnit tests")
          PY

      - name: Keep fast reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-fast
          path: build/test-results/test/TEST-*.xml
          if-no-files-found: warn

  infrastructure:
    name: modulith-infrastructure
    needs: fast
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - uses: gradle/actions/setup-gradle@v4

      - name: Run database, event and external adapter tests
        run: ./gradlew infrastructureTest --no-daemon

      - name: Require non-empty infrastructure evidence
        run: |
          python3 - <<'PY'
          from pathlib import Path
          import xml.etree.ElementTree as ET

          files = list(Path("build/test-results/infrastructureTest")
                       .glob("TEST-*.xml"))
          if not files:
              raise SystemExit("INFRA gate has no JUnit reports")

          suites = [ET.parse(path).getroot() for path in files]
          tests = sum(int(s.get("tests", "0")) for s in suites)
          skipped = sum(int(s.get("skipped", "0")) for s in suites)
          if tests - skipped <= 0:
              raise SystemExit("INFRA gate executed zero non-skipped tests")
          print(f"INFRA: {tests - skipped} executed JUnit tests")
          PY

      - name: Keep infrastructure reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-infrastructure
          path: build/test-results/infrastructureTest/TEST-*.xml
          if-no-files-found: warn

  module-tier-gate:
    name: module-tier-gate
    needs: [fast, infrastructure]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - name: Require both tiers
        env:
          FAST_RESULT: ${{ needs.fast.result }}
          INFRA_RESULT: ${{ needs.infrastructure.result }}
        run: |
          test "$FAST_RESULT" = "success"
          test "$INFRA_RESULT" = "success"
```

**Verifiable explanation:**

1. `fast` runs **without Docker** by design, covering architecture and isolated module tests.
2. `infrastructure` runs only after `fast` passes; this **saves resources** at the cost of longer total wall-clock time compared to parallel execution. Teams can remove `needs: fast` to optimize latency.
3. Each job requires XML reports from **the exact task**, with total non-skipped tests > 0. A job with zero tests **fails**, never counting as PASS.
4. `if: always()` on the aggregator ensures it still evaluates if an upstream tier fails or skips. Both `needs.*.result` variables must equal `success`.
5. `pull_request` has no path filters; `merge_group` supports GitHub merge queues. When protecting branches via ruleset, add **`module-tier-gate`** as a required status check.
6. Actions use major version pins for readability. In strict supply-chain environments, replace with **reviewed full commit SHAs**.

### Two Limitations to Address Before Copying

- This is a **single-application Gradle** example. In multi-project builds, reports may live under `shop-app/build/test-results/...` and tasks must be `:shop-app:test`/`:shop-app:infrastructureTest`. Never treat another subproject's report as proof.
- The `tests - skipped > 0` guard guarantees **at least one test executed**, not that **all critical tests** were included. Teams should add a test inventory/minimum test count or check critical class names in reports, e.g., `ArchitectureVerificationTest` and `InventoryDatabaseIT`.

**With Maven:** the fast job runs `./mvnw test`, and the infrastructure job can run `./mvnw verify` once Failsafe is bound. Inspect reports in `target/surefire-reports` and `target/failsafe-reports`, not Gradle directories.

### 9.2. Required Status Does Not Appear Automatically from the Workflow

When protecting `main`, an admin must go to **GitHub repository Rulesets / Branch protection**, enable **Require status checks to pass before merging**, select the exact name `module-tier-gate`, and verify against a failing test PR. Individual `fast`/`infrastructure` jobs can also be required if organizational policy desires, but **never rely on an optional job with `if` to block merges** because "skipped" can sometimes count as a successful check.

To accept the gate: break one test in `OrdersFastModuleTest` and confirm `fast` turns red and `module-tier-gate` turns red; revert and break `InventoryDatabaseIT`, confirming `infrastructure` and the gate turn red. If a job turns red yet the PR remains mergeable, the issue lies in the **branch ruleset/required check**, not JUnit annotations.

### 9.3. Cost, Flakiness, and Resources Must Be Measured

| Symptom | What to Analyze | What Not to Do |
| --- | --- | --- |
| Fast test starts Docker | Out-of-scope bean/auto-configuration, missing `infra` tag | Increase fast job timeout and still call it fast |
| DB test only fails in full suite | Testcontainers lifecycle, context cache, shared schema | Enable infinite reruns and ignore the failure |
| Listener test fails intermittently | Post-commit transactions, async completion, premature cleanup | Use `Thread.sleep(...)` with arbitrary delays |
| HTTP test occasionally fails on port | Hard-coded port, server shut down before context | Pin a fixed host port in CI |
| Green job with 0 tests | Tag/filter/source set failed to select any tests | Remove the JUnit report guard |
| Infrastructure too slow | Migration/container time, context count, duplicate tests | Drop all infrastructure tests from required gates |

Track executed JUnit tests per tier, median/p95 duration, Spring context/container startup counts, timeout/flaky rates, and failure causes. If CI retries are used to detect flakiness, **first-attempt failure records must still be preserved and investigated**, never erased from quality metrics.

**Intentional cleanup:** JUnit `@Container` static fields typically stop when the test class finishes, while the Spring context may stay cached. If a cached context holds a `DataSource` pointing at a stopped container endpoint, subsequent reuse in the suite fails. Use Spring-managed container beans as in Tiers C/D or align context/container lifetimes. `Scenario` opens its own transaction, so committed event records need explicit cleanup; never assume test-level rollback covers them.

## 10. Hands-on Exercise: Proving Each Tier Catches the Right Regression

The purpose of this exercise is not just "getting commands to pass green", but **intentionally breaking something and watching the test in the corresponding tier turn red**. Perform only on a learning branch; revert all violations before submitting a real PR for review.

### Red–Green Verification Matrix

| Intentional Change | Test That Must Catch It | Test That Cannot Replace It |
| --- | --- | --- |
| `orders` references `inventory.internal` via a public class | `ArchitectureVerificationTest` (`verify()`) | Pure HTTP/SQL tests |
| Allow `quantity=0` in validation | `OrderInputPolicyTest` | Context startup check only |
| Publish `OrderPlaced` even when stock is rejected | `OrdersFastModuleTest` | `InventoryDatabaseIT` (SQL only) |
| Change `inventory_stock.available_quantity` to a wrong column name in query | `InventoryDatabaseIT` | `OrdersFastModuleTest` (inventory is mocked) |
| Remove `@ApplicationModuleListener` from consumer | `NotificationsEventIT` awaiting state will timeout/fail | `PublishedEvents` on producer |
| Change path `/hooks/orders` to `/hooks/order` | `WebhookHttpIT` asserting `RecordedRequest.getPath()` | Mockito `verify(webhookClient).send(...)` |
| Remove `@Tag("infra")` from an integration test | CI test inventory/tag audit must catch **tiering mistake** | Counting total tests in one job only |
| Force the `infrastructure` job to be skipped | `module-tier-gate` must FAIL | Required check directly on a skipped optional job |

### Immediate Java/JUnit Exercises

**A — Testing the boundary between fast and DB tiers.** Edit `JdbcStockAvailability` from:

```java
"SELECT available_quantity FROM inventory_stock WHERE sku = ?"
```

to:

```java
// Broken SQL illustration: column does not exist in migration V1.
"SELECT quantity_available FROM inventory_stock WHERE sku = ?"
```

Run `./gradlew test`: since fast logic doesn't hit the real repository, it may **PASS**. Run `./gradlew infrastructureTest`: `InventoryDatabaseIT` must **FAIL** as PostgreSQL reports the missing column. This proves **Mockito cannot replace database validation**.

**B — Testing the boundary between publication and consumer.** In `OrderPlacedListener`, temporarily remove the `jdbc.update(...)` call. `OrdersFastModuleTest` may still observe `OrderPlaced` and PASS. Yet `NotificationsEventIT` must **FAIL due to missing the record** before timeout. This proves `PublishedEvents` and `Scenario` protect **two distinct behaviors**.

**C — Testing the HTTP adapter.** Change `WebhookHttpClient` from `.uri("/hooks/orders")` to `.uri("/hooks/order")`, keeping the 202 response. If a test only asserts "does not throw", it could PASS. The test using `RecordedRequest` to verify the path must **FAIL**. The goal is assertions reflecting the **contract**, not merely a dummy HTTP status.

**D — Testing workflow quality.** Try removing the `infra` tag from `InventoryDatabaseIT`. With the Gradle config in section 8, the DB test risks falling into the `test` task and running Docker inside the fast tier; `infrastructureTest` might still have other tests, so an "empty infrastructure group" guard **is not enough** to catch it. Add a test inventory/audit step in CI: approved infrastructure-tier classes must carry the tag or live in a separate source set. Re-run and confirm policy catches the tiering mistake.

### 10 Self-Assessment Questions

1. Why doesn't `@ApplicationModuleTest` `STANDALONE` automatically mean "fast test"?
2. Does pure JUnit testing of `OrderInputPolicy` catch a missing `StockAvailability` bean in the Spring context?
3. Is `PublishedEvents` enough to prove `@ApplicationModuleListener` committed its side effect?
4. If the repository is replaced by `@MockitoBean`, does an `infra-db` test still prove SQL correctness?
5. Why did `InventoryDatabaseIT` intentionally omit `@Transactional` on the test method when testing `TransactionTemplate` rollback?
6. Why does `Scenario` have `andCleanup(...)` in the event test?
7. Does `MockWebServer` send HTTP over a socket? Does it by itself prove production Spring bean wiring?
8. With the Gradle setup in section 8, does `./gradlew check` run `infrastructureTest` by default?
9. If `module-tier-gate` sees `infra=skipped`, should merging be allowed?
10. Can a JUnit report with 10 tests where all 10 were skipped be considered a verified gate?

### Answers with Explanations

1. Because mode limits **loaded modules**, not auto-configuration, DBs, or brokers required by test beans.
2. **No.** It only tests pure logic; Tier B verifies Spring wiring and the real use case.
3. **No.** That is producer publication; Tier D must wait for consumer side effects and proper commits.
4. **No.** Mocks never execute JDBC, migrations, unique keys, or real database rollbacks.
5. So assertions outside `TransactionTemplate` observe **a truly completed transaction**, rather than being misled by an outer test-managed transaction.
6. `Scenario` opens a transaction for the stimulus; committed records do not automatically roll back with an outer test transaction.
7. **Yes** for the loopback mock HTTP server; **no** for Spring injection wiring, since the example constructs the client directly.
8. **No.** Registering a custom task alone does not wire it into Gradle `check`; CI must call the exact task or add an explicit dependency.
9. **No.** Policy-required groups that skip/fail/cancel must all cause the required gate to fail.
10. **No.** Non-skipped executed testcases and expected critical test classes must be present.

### Pre-Enforcement Checklist for Required CI Tiers

- [ ] Tier A contains `ApplicationModules.verify()` and at least critical unit assertions, without Docker.
- [ ] Tier B keeps the real service and publisher; mocks only cross-module dependencies.
- [ ] Tier C keeps real repositories, `DataSource`, migrations, and transaction manager.
- [ ] Tier D awaits listeners/side effects or tests real HTTP/broker transport per contract.
- [ ] Red–green testing has been performed for **every tier** to verify assertions catch regressions.
- [ ] The `infra` tag or `*IT` convention is applied consistently; no Docker tests leak into the fast task.
- [ ] Gradle `test` and `infrastructureTest` or Maven Surefire/Failsafe actually run their assigned tests.
- [ ] CI inspects JUnit reports for executed testcases; empty sets are rejected.
- [ ] Reports/diagnostics identify which tier failed, not merely "build failed".
- [ ] Testcontainers, HTTP mock servers, DB fixtures, and listeners have clean lifecycle teardown.
- [ ] No production endpoints, data, or credentials are used for integration tests.
- [ ] Required branch checks run for PRs and merge queues appropriately, never letting skipped jobs unlock merges.
- [ ] High-risk multi-module journeys still have Tier E/full regression per policy.
- [ ] Median/p95 durations, flakiness, and bugs caught only in the full suite are measured periodically.

**Remember:** tiering fast tests and infrastructure tests is not dividing filenames into "unit" and "integration", but separating **types of real evidence**. The fast tier answers early: "are module architecture, logic, and wiring still valid?". The infrastructure tier answers: "do SQL/transactions, post-commit listeners, and HTTP/brokers work with real dependencies?". When each tier has sound assertions, clear responsibilities, valid lifecycles, and unbypassable required CI gates, you achieve both fast feedback and strong protection against critical regressions.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verification of Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Boot — Testcontainers and Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Framework — Transactional Test Execution](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [JUnit — User Guide: Tags and Filtering](https://docs.junit.org/current/user-guide/#writing-tests-tagging-and-filtering)
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Maven Surefire — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Maven Failsafe — Integration Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [GitHub Actions — Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub — Required Status Checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)
