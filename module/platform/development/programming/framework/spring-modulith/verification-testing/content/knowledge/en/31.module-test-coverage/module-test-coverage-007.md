# Failure, Retry, and Rollback Coverage in Spring Modulith Module Testing

## 1. Measure **Failure Paths and Postconditions**, Not Just Line Counts

A module with 90% *line coverage* may still fail to prove the most critical requirement: **when a dependency fails, does the module retry the right error types, stop on time, and roll back any written data?** For example, a test walking only the happy path of `OrderService.place(...)` can execute nearly the entire method without catching infinite stock calls, writing orders before stock confirmation, or publishing events despite a transaction rollback.

This lesson, **“Failure, Retry, and Rollback Coverage”**, belongs to the **Module Coverage** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The goal of the module is to verify boundaries with `ApplicationModules`, practice `@ApplicationModuleTest`, test events/databases/integrations, and add CI quality gates to prevent illegal dependencies and regressions. Here we focus on **semantic coverage of failure paths**, without repeating JUnit basics or all bootstrap modes.

A concrete business requirement: the `order` module accepts an order and calls `inventory`'s public API to reserve stock; only upon reservation success does it write the order to H2/JDBC and emit `OrderAccepted`. The stock API can suffer transient or unrecoverable failures. We must prove every path affecting data and events.

### Coverage Matrix Before Writing Tests

| Scenario | Expected Stock Calls | Return / Exception | DB `orders` | Event Published | `AFTER_COMMIT` Listener |
| --- | ---: | --- | --- | --- | --- |
| Stock confirms immediately | **1** | Success | Exactly 1 order | 1 `OrderAccepted` | Runs |
| Transient failure twice, 3rd succeeds | **3** | Success | Exactly 1 order | Exactly 1 event | Runs exactly once |
| Transient failure all three attempts | **3** | `TransientStockFailure` | No order | No event | Does not run |
| Permanent failure on first attempt | **1** | `PermanentStockFailure` | No order | No event | Does not run |
| Written/published then outer tx rolls back | **1** | Intentional error in outer tx | No order remains | **May have been published on bus** | **Does not run** |
| Checked exception after write, with `rollbackFor` | N/A | `CheckoutCheckedException` | No order remains | No need to publish | N/A |

**Crucial:** “Event published” differs from “event handled by consumer after commit.” Spring `ApplicationEventPublisher` can emit events mid-transaction; `PublishedEvents` can observe publication **even when the transaction ultimately rolls back**. Only `@TransactionalEventListener(phase = AFTER_COMMIT)` or an actual consumer postcondition proves post-commit reaction.

Coverage is evaluated by the **combination input → error → attempt count → state change → event → transaction outcome**, not a single exception or assertion. The scenario count in the table is the **learning example's contract**, not a coverage ratio computed automatically by JaCoCo.

## 2. Choosing the Right Fault-Injection Points and Module Boundaries

Minimal diagram:

```mermaid
flowchart LR
    API[OrderService.place] --> RETRY[RetryTemplate: max 3 attempts]
    RETRY --> PORT[Inventory.StockReservation]
    PORT --> ADAPTER[Inventory adapter / external service]
    API --> JDBC[JdbcOrderStore]
    JDBC --> DB[(H2 orders)]
    API --> EVENT((OrderAccepted))
    EVENT --> COMMIT[AFTER_COMMIT observer]
```

- `order` **only depends on public interfaces and exceptions** in `inventory`'s root package; never import `inventory.internal`.
- `@ApplicationModuleTest` resides in package `order` to bootstrap this module specifically. `@MockitoBean StockReservation` replaces the out-of-scope dependency with a mock, allowing reproducible transient/permanent faults **without loading the real `inventory` implementation**.
- `RetryTemplate` inside `order` decides retries by exception class. This is **Spring Retry**, not a feature appearing automatically from `@ApplicationModuleTest`.
- `JdbcOrderStore` is a **real bean of `order`** operating against a **real H2** database in tests; do not mock the repository when the goal is verifying DB rollback.
- `@Transactional` on the service defines the DB transaction boundary. One test uses an outer `TransactionTemplate` to force rollback after the service publishes an event, verifying the difference between **publication** and **AFTER_COMMIT**.

### Choosing “Failure Paths” Instead of Mocking the Whole Module

| Where to Inject Faults? | What It Can Prove | What It Does Not Prove |
| --- | --- | --- |
| `@MockitoBean StockReservation` throws transient/permanent exception | Error classification policy, retry count, DB/events after error | Whether real `inventory` handles network retries/side effects cleanly |
| Real repository + H2 | SQL insert/query, transaction rollback in test DB | PostgreSQL-specific behavior or production deadlocks |
| `TransactionTemplate` wraps service then throws | Rollback when service joins outer tx; `AFTER_COMMIT` skipped | All failure modes of an external broker |
| Test listener `@TransactionalEventListener` | Correct `AFTER_COMMIT`/`AFTER_ROLLBACK` phase in context | Whether email/Kafka actually delivered |
| Architecture `ApplicationModules.verify()` | Dependency graph obeys Modulith rules | Whether retry/rollback policy is right |

**Principle:** Mock **external ports** to inject reproducible faults; keep the **component responsible for postconditions** real. If you mock both stock and the repository and only `verify(repository).save(...)`, you have zero proof the DB rolls back.

## 3. Illustrative Environment: Dependencies, SQL, and Module Layout

The example targets **Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, Spring Retry 2.0.x, JUnit Jupiter 5**, using compatible BOMs. For Spring Boot 4/Modulith 2.x, re-verify packages/imports before applying.

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── inventory/
│   │   ├── StockReservation.java
│   │   ├── TransientStockFailure.java
│   │   └── PermanentStockFailure.java
│   └── order/
│       ├── OrderAccepted.java
│       ├── OrderRow.java
│       ├── JdbcOrderStore.java
│       ├── RetryConfiguration.java
│       └── OrderService.java
└── test/
    ├── resources/schema.sql
    └── java/com/example/shop/
        ├── ModuleArchitectureTests.java
        └── order/
            └── OrderFailureCoverageTests.java
```

### Maven dependencies

Add these dependencies to a POM that already includes Spring Boot and Spring Modulith dependency management (this is **not** a complete `pom.xml`):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.retry</groupId>
    <artifactId>spring-retry</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
```

The example uses `RetryTemplate` **programmatically**, so **neither `@EnableRetry` nor Spring AOP starter is needed**. If a project uses `@Retryable` via proxies instead, add compatible infrastructure and verify **proxy ordering between retry and transaction**—never assume they are identical.

### H2 schema for rollback testing

`src/test/resources/schema.sql`:

```sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL
);
```

With embedded H2, Spring Boot can automatically execute `schema.sql` when initializing the datasource; there is no Flyway/Liquibase or other schema generation mechanism in this example. If the project already uses migrations, **pick one single mechanism** to initialize the schema to avoid duplicate table errors. For non-embedded databases, default SQL init may not run unless `spring.sql.init.mode=always` is configured.

`src/main/java/com/example/shop/ShopApplication.java`:

```java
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

To maintain clean boundaries, the next section declares `StockReservation` and its exceptions inside the **public API** of module `inventory`. Package structure is the exact input `ApplicationModules.verify()` uses to analyze dependency rules.

## 4. Sample Production Code: Fault Classification, Three Retries, Write and Publish in Transaction

### `inventory` module API: transient vs. permanent failures

`src/main/java/com/example/shop/inventory/StockReservation.java`:

```java
package com.example.shop.inventory;

import java.util.UUID;

public interface StockReservation {
    void reserve(UUID orderId, String sku, int quantity);
}
```

`src/main/java/com/example/shop/inventory/TransientStockFailure.java`:

```java
package com.example.shop.inventory;

public class TransientStockFailure extends RuntimeException {
    public TransientStockFailure(String message) {
        super(message);
    }
}
```

`src/main/java/com/example/shop/inventory/PermanentStockFailure.java`:

```java
package com.example.shop.inventory;

public class PermanentStockFailure extends RuntimeException {
    public PermanentStockFailure(String message) {
        super(message);
    }
}
```

Both exceptions sit in **`inventory`'s root package** so `order` can rely on a public contract. The example treats temporary network failures as `TransientStockFailure` and invalid SKUs as `PermanentStockFailure`; in production, the real adapter must **classify provider errors** according to explicit business rules.

> In this example running only the `order` module test, `StockReservation` is supplied via `@MockitoBean`. To boot the **full application**, add a `StockReservation` bean implementation inside `inventory` to complete wiring. This lesson does not claim to have verified a real network adapter.

### Retry configuration strictly for transient errors

`src/main/java/com/example/shop/order/RetryConfiguration.java`:

```java
package com.example.shop.order;

import com.example.shop.inventory.TransientStockFailure;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.support.RetryTemplate;

@Configuration(proxyBeanMethods = false)
public class RetryConfiguration {

    @Bean
    RetryTemplate stockRetry() {
        return RetryTemplate.builder()
                .maxAttempts(3)
                .retryOn(TransientStockFailure.class)
                .fixedBackoff(1)
                .build();
    }
}
```

With Spring Retry 2.0.x:

- `maxAttempts(3)` = **initial call + up to two retries**; **not three retries after the initial call**.
- `retryOn(TransientStockFailure.class)` selects only transient failures (and matching subclasses). `PermanentStockFailure` must exit immediately without retries.
- `fixedBackoff(1)` = **1 ms wait between attempts**, keeping tests fast. **Never** use 1 ms as a default policy for production network APIs; production typically needs bounded backoff, jitter, timeouts, and load observation.
- `RetryTemplate` does not make remote operations **idempotent** by itself. Therefore `orderId` is passed to the stock port so adapters can implement an idempotency key when integrating a real provider.

### Event and row for `order`

`src/main/java/com/example/shop/order/OrderAccepted.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderAccepted(UUID orderId, String sku, int quantity) {}
```

`src/main/java/com/example/shop/order/OrderRow.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderRow(UUID orderId, String sku, int quantity) {}
```

### **Real** JDBC repository

`src/main/java/com/example/shop/order/JdbcOrderStore.java`:

```java
package com.example.shop.order;

import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class JdbcOrderStore {

    private final JdbcTemplate jdbc;

    public JdbcOrderStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void insert(UUID id, String sku, int quantity) {
        jdbc.update(
                "INSERT INTO orders(order_id, sku, quantity) VALUES (?, ?, ?)",
                id, sku, quantity);
    }

    public Optional<OrderRow> findById(UUID id) {
        List<OrderRow> rows = jdbc.query(
                "SELECT order_id, sku, quantity FROM orders WHERE order_id = ?",
                (rs, rowNum) -> new OrderRow(
                        UUID.fromString(rs.getString("order_id")),
                        rs.getString("sku"),
                        rs.getInt("quantity")),
                id);

        return rows.stream().findFirst();
    }

    public void deleteById(UUID id) {
        jdbc.update("DELETE FROM orders WHERE order_id = ?", id);
    }
}
```

In tests, querying `findById(...)` after `OrderService.place(...)` returns and the transaction finishes proves **the row actually exists in H2**. In the rollback scenario, running the same query after `TransactionTemplate` finishes confirms **no row remains in the database**. Never replace the repository with `@MockitoBean` in these tests.

### Order placement service: retry first, write and publish afterward

`src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.StockReservation;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final StockReservation stock;
    private final RetryTemplate stockRetry;
    private final JdbcOrderStore orders;
    private final ApplicationEventPublisher events;

    public OrderService(StockReservation stock,
                        RetryTemplate stockRetry,
                        JdbcOrderStore orders,
                        ApplicationEventPublisher events) {
        this.stock = stock;
        this.stockRetry = stockRetry;
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID place(UUID id, String sku, int quantity) {
        if (id == null || sku == null || sku.isBlank() || quantity < 1) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }

        stockRetry.execute(context -> {
            stock.reserve(id, sku, quantity);
            return null;
        });

        orders.insert(id, sku, quantity);
        events.publishEvent(new OrderAccepted(id, sku, quantity));
        return id;
    }
}
```

**Verified boundaries:** When stock fails *before insert*, the transaction terminates with an exception and leaves zero rows/events. When the final retry succeeds, insert and publish run **once** because they sit **after** the retry block. When an outer transaction rolls back after the service publishes, data must be reverted and the `AFTER_COMMIT` listener must not run.

**Production design limitation:** In this example, `@Transactional` wraps the retried stock call. If an external provider is slow, the DB transaction may hold connections/locks too long. More importantly, rolling back the database **does not undo a stock reservation already completed over the network**. Production systems often decouple orchestration/retries from DB transactions, using idempotency keys, compensations/sagas, outboxes, or the event publication registry. The tests here prove **DB rollback within the chosen boundary**, not distributed atomicity.

## 5. Real Tests: Successful Retry, Permanent Error, and Exhausted Attempts

A good test does not merely see a method throw an exception; it proves **error classification**, **exact attempt counts**, and **postconditions** after all attempts finish.

The test below is split by comments for readability; it is **one complete Java file**. Database and transaction assertions use the real `JdbcOrderStore`. Stock exceptions are injected via `@MockitoBean`.

`src/test/java/com/example/shop/order/OrderFailureCoverageTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

import com.example.shop.inventory.PermanentStockFailure;
import com.example.shop.inventory.StockReservation;
import com.example.shop.inventory.TransientStockFailure;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@Tag("module")
@Tag("failure-path")
@ApplicationModuleTest
@Import(OrderFailureCoverageTests.ProbeConfig.class)
class OrderFailureCoverageTests {

    @Autowired OrderService service;
    @Autowired JdbcOrderStore store;
    @Autowired PlatformTransactionManager transactionManager;
    @Autowired TransactionPhaseProbe phaseProbe;

    @MockitoBean StockReservation stock;

    private static final String SKU = "SKU-READY";

    @Test
    void transientFailsTwice_thenSucceedsAndCommitsOneOrder(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        doThrow(new TransientStockFailure("stock timeout #1"))
                .doThrow(new TransientStockFailure("stock timeout #2"))
                .doNothing()
                .when(stock).reserve(id, SKU, 2);

        try {
            UUID result = service.place(id, SKU, 2);

            assertAll("Two retries, one business outcome",
                () -> assertThat(result).isEqualTo(id),
                () -> verify(stock, times(3)).reserve(id, SKU, 2),
                () -> assertThat(store.findById(id))
                        .contains(new OrderRow(id, SKU, 2)),
                () -> assertThat(events.ofType(OrderAccepted.class)
                        .matching(OrderAccepted::orderId, id))
                        .singleElement()
                        .satisfies(event -> assertAll(
                            () -> assertThat(event.sku()).isEqualTo(SKU),
                            () -> assertThat(event.quantity()).isEqualTo(2)
                        )),
                () -> assertThat(phaseProbe.committed(id)).isTrue(),
                () -> assertThat(phaseProbe.rolledBack(id)).isFalse()
            );
        } finally {
            clean(id);
        }
    }

    @Test
    void permanentFailure_isNotRetriedAndDoesNotWrite(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        doThrow(new PermanentStockFailure("SKU rejected"))
                .when(stock).reserve(id, SKU, 2);

        try {
            assertThatThrownBy(() -> service.place(id, SKU, 2))
                    .isInstanceOf(PermanentStockFailure.class)
                    .hasMessage("SKU rejected");

            assertAll("Permanent = stop immediately, no side effect",
                () -> verify(stock, times(1)).reserve(id, SKU, 2),
                () -> assertThat(store.findById(id)).isEmpty(),
                () -> assertThat(events.ofType(OrderAccepted.class)
                        .matching(OrderAccepted::orderId, id)).isEmpty(),
                () -> assertThat(phaseProbe.committed(id)).isFalse()
            );
        } finally {
            clean(id);
        }
    }

    @Test
    void transientFailureExhaustsThreeAttempts_withoutWrite(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        doThrow(new TransientStockFailure("stock unavailable"))
                .when(stock).reserve(id, SKU, 2);

        try {
            assertThatThrownBy(() -> service.place(id, SKU, 2))
                    .isInstanceOf(TransientStockFailure.class)
                    .hasMessage("stock unavailable");

            assertAll("Exhausted = 3 attempts, 0 orders",
                () -> verify(stock, times(3)).reserve(id, SKU, 2),
                () -> assertThat(store.findById(id)).isEmpty(),
                () -> assertThat(events.ofType(OrderAccepted.class)
                        .matching(OrderAccepted::orderId, id)).isEmpty(),
                () -> assertThat(phaseProbe.committed(id)).isFalse()
            );
        } finally {
            clean(id);
        }
    }

    @Test
    void rollbackAfterPublish_doesNotTriggerAfterCommit(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        TransactionTemplate template =
                new TransactionTemplate(transactionManager);

        try {
            assertThatThrownBy(() ->
                    template.executeWithoutResult(status -> {
                        service.place(id, SKU, 2);
                        // Outer transaction is aborted after service publishes.
                        throw new IllegalStateException("abort outer tx");
                    }))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage("abort outer tx");

            assertAll("Rollback DB and block AFTER_COMMIT",
                () -> verify(stock, times(1)).reserve(id, SKU, 2),
                () -> assertThat(store.findById(id)).isEmpty(),
                () -> assertThat(phaseProbe.committed(id)).isFalse(),
                () -> assertThat(phaseProbe.rolledBack(id)).isTrue(),
                // Publication != commit: source event was already published.
                () -> assertThat(events.ofType(OrderAccepted.class)
                        .matching(OrderAccepted::orderId, id))
                        .hasSize(1)
            );
        } finally {
            clean(id);
        }
    }

    private void clean(UUID id) {
        store.deleteById(id);
        phaseProbe.forget(id);
    }

    // Test-only bean: observes transaction outcome instead of
    // treating every published event as processed after commit.
    @TestConfiguration(proxyBeanMethods = false)
    static class ProbeConfig {
        @Bean
        TransactionPhaseProbe transactionPhaseProbe() {
            return new TransactionPhaseProbe();
        }
    }

    public static class TransactionPhaseProbe {
        private final Set<UUID> committed =
                ConcurrentHashMap.newKeySet();
        private final Set<UUID> rolledBack =
                ConcurrentHashMap.newKeySet();

        @TransactionalEventListener(
                phase = TransactionPhase.AFTER_COMMIT)
        public void afterCommit(OrderAccepted event) {
            committed.add(event.orderId());
        }

        @TransactionalEventListener(
                phase = TransactionPhase.AFTER_ROLLBACK)
        public void afterRollback(OrderAccepted event) {
            rolledBack.add(event.orderId());
        }

        boolean committed(UUID id) {
            return committed.contains(id);
        }

        boolean rolledBack(UUID id) {
            return rolledBack.contains(id);
        }

        void forget(UUID id) {
            committed.remove(id);
            rolledBack.remove(id);
        }
    }
}
```

### Details That Make These Testcases Trustworthy

1. **Do not put `@Transactional` on test methods**: we want the service's or outer template's transaction to **finish before asserting database state and listeners**. If the test opens its own rolling-back transaction around the method, `AFTER_COMMIT` will not have fired when assertions execute.
2. `doThrow(...).doThrow(...).doNothing()` chains three responses on the **same invocation pattern** of the mock. `verify(times(3))` proves exact retry budget usage, not merely eventual success.
3. `PermanentStockFailure` is not retryable: `times(1)` must fail if the implementation retries the wrong exception type.
4. `@MockitoBean StockReservation` only simulates `inventory`'s error contract; it does not prove a real adapter handles request timeouts or idempotent side effects.
5. Each testcase creates a fresh `UUID` and cleans **DB rows plus probe state** in `try/finally`. `@ApplicationModuleTest` may reuse the Spring context/singletons across methods.
6. `TransactionPhaseProbe` is imported **only in tests**; its listener does not prove real email/broker delivery. It provides concrete evidence of the **commit/rollback phase** inside the Spring transaction.
7. `PublishedEvents` records emitted events. In the rollback test, publication **may exist** even though `AFTER_COMMIT` never ran; the two assertions across these two layers deliberately diverge.

**One limitation to remember:** `verify(stock, times(3))` confirms invocation count on the **mock**, not that only one reservation succeeded at the real provider. With a real adapter, add idempotency tests using the same `orderId` and simulate lost responses after the provider performs its side effect.

## 6. Adding Easily Overlooked Failure Branches: Error Transition and DB Constraints

The four tests in section 5 are foundational; for reliable **error-path coverage**, verify **state transitions** that an “always transient” testcase never touches.

### Transient to permanent: must stop on the second attempt

Some systems allow retries after a timeout, yet the next response indicates the SKU was permanently rejected. It must not attempt a third call simply because the retry policy allows up to three attempts.

The following method can be **added to `OrderFailureCoverageTests`** in section 5:

```java
@Test
void transientThenPermanent_stopsOnPermanentFailure(
        PublishedEvents events) {
    UUID id = UUID.randomUUID();

    doThrow(new TransientStockFailure("network glitch"))
            .doThrow(new PermanentStockFailure("invalid SKU"))
            .when(stock).reserve(id, SKU, 2);

    try {
        assertThatThrownBy(() -> service.place(id, SKU, 2))
                .isInstanceOf(PermanentStockFailure.class)
                .hasMessage("invalid SKU");

        assertAll("Stop when error category switches to permanent",
            () -> verify(stock, times(2)).reserve(id, SKU, 2),
            () -> assertThat(store.findById(id)).isEmpty(),
            () -> assertThat(events.ofType(OrderAccepted.class)
                    .matching(OrderAccepted::orderId, id)).isEmpty()
        );
    } finally {
        clean(id);
    }
}
```

**Expected outcome:** Two calls (1st transient, 2nd permanent), no insert, no event. If a test only uses `verify(stock, atLeastOnce())`, it cannot catch a broken retry policy making excessive calls. Correctness of **attempt count** matters because excessive retries amplify load or cause duplicate external side effects.

### Duplicate key error after successful stock reservation

DB errors also need dedicated coverage. A testcase must distinguish an **existing record from setup** vs. a **duplicate record attempted by the stimulus**. The following test uses the real repository:

```java
@Test
void duplicateOrderId_doesNotPublishANewEvent(
        PublishedEvents events) {
    UUID id = UUID.randomUUID();
    // GIVEN: existing record, committed via JdbcTemplate.
    store.insert(id, "OLD-SKU", 1);

    try {
        // WHEN: mock stock succeeds by default, then DB rejects duplicate PK.
        assertThatThrownBy(() -> service.place(id, SKU, 2))
                .isInstanceOf(
                        org.springframework.dao.DataIntegrityViolationException.class);

        assertAll("Do not overwrite record or publish bogus event",
            () -> verify(stock, times(1)).reserve(id, SKU, 2),
            () -> assertThat(store.findById(id))
                    .contains(new OrderRow(id, "OLD-SKU", 1)),
            () -> assertThat(events.ofType(OrderAccepted.class)
                    .matching(OrderAccepted::orderId, id)).isEmpty()
        );
    } finally {
        clean(id);
    }
}
```

The repository uses `INSERT`, not `UPSERT`; H2 rejects the duplicate primary key. Event publishing sits **after insert**, so no event is published if insert fails. The test must not claim “no external stock reservation occurred”—the mock already received one successful call. In production, if a provider actually reserved stock before the DB failed, **idempotency/compensation** is required rather than relying on H2 rollback alone.

### Early validation also belongs to failure coverage

The `place(...)` method must reject null IDs, blank SKUs, or invalid quantities **before calling stock**. A `@ParameterizedTest` can supply quantities `0` and `-1`, yet must **not** assert only the exception while ignoring side effects.

Example method to add to `OrderFailureCoverageTests`:

```java
@ParameterizedTest
@ValueSource(ints = {0, -1})
void invalidQuantity_doesNotCallStockOrWrite(int quantity) {
    UUID id = UUID.randomUUID();

    try {
        assertThatThrownBy(() -> service.place(id, SKU, quantity))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        verifyNoInteractions(stock);
        assertThat(store.findById(id)).isEmpty();
    } finally {
        clean(id);
    }
}
```

This snippet requires adding imports `org.junit.jupiter.params.ParameterizedTest`, `org.junit.jupiter.params.provider.ValueSource`, and static `org.mockito.Mockito.verifyNoInteractions`. You can inject `PublishedEvents` into the method per the project's JUnit parameter resolution policy to check absence of events, or keep a dedicated invalid-quantity test with equivalent assertions. When using `@ParameterizedTest`, each invocation needs independent state/mocks; in Spring Modulith 1.4 `@ApplicationModuleTest` uses `PER_CLASS` test-instance lifecycle, so **never use a shared static UUID field**.

### Extended Coverage Matrix

| Failure Path | Mandatory Assertions | Common Omission in Weak Tests |
| --- | --- | --- |
| Invalid validation | Exception + **0 stock calls** + **0 rows/events** | Only `assertThrows` without checking side effects |
| Transient → success | `times(3)` + **1 row/event** + after-commit | Verifying success without counting attempts |
| Transient → transient → exhausted | `times(3)` + exception preserved + **0 rows/events** | Catching exception and letting test pass |
| Transient → permanent | `times(2)`, stops on exact error type | Retrying every exception blindly |
| Duplicate key | Existing row unchanged, **0 new events** | Mocking repository and missing SQL constraint |
| Rollback after publication | No DB row + **0 AFTER_COMMIT** | Treating `PublishedEvents` presence as committed |

It is not necessary to write a test method for every input combination; select **each distinct consequence** and places prone to retry/rollback policy bugs. Useful coverage is **risk-weighted**: prioritize faults capable of losing data, emitting bogus events, or repeating external operations.

## 7. Real Rollback with Unchecked and Checked Exceptions

Spring declarative transactions depend on **exceptions escaping a method through the transactional proxy**:

| Exception Escaping `@Transactional` Method | Spring Framework 6.2 Default Rule | How to Prove |
| --- | --- | --- |
| `RuntimeException` or `Error` | Marks rollback | Query DB **after method/proxy finishes** |
| Checked `Exception` | **Does not auto-rollback** by default | Throw after INSERT, check DB still has row if unconfigured |
| Checked with `@Transactional(rollbackFor = X.class)` | Rolls back when exception matches X | Test must observe **no row** |
| Exception caught and swallowed inside method | Transaction proxy sees normal return, may commit | Never treat a swallowed exception as a rollback signal |
| Exception from another `REQUIRES_NEW` transaction | New transaction has its own commit/rollback | Check each transaction's state; outer rollback doesn't undo inner commit |

**Do not confuse two concepts:** When a stock error occurs before INSERT, “no row” **does not prove** transaction rollback undid data. To verify real rollback, **write a row inside the transaction and trigger a failure afterward**. `rollbackAfterPublish_doesNotTriggerAfterCommit` in section 5 does this via an outer `TransactionTemplate`.

### Checked exception after INSERT: rollback rule must be explicit

The example below is an **independent educational use case** designed to test transaction rules; in production, do not add methods purely to throw errors for tests. The same mechanism applies to genuine checked exceptions declared by business/service contracts.

`src/main/java/com/example/shop/order/CheckoutCheckedException.java`:

```java
package com.example.shop.order;

public class CheckoutCheckedException extends Exception {
    public CheckoutCheckedException(String message) {
        super(message);
    }
}
```

`src/main/java/com/example/shop/order/CheckedFailureWriter.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckedFailureWriter {
    private final JdbcOrderStore store;

    public CheckedFailureWriter(JdbcOrderStore store) {
        this.store = store;
    }

    @Transactional(rollbackFor = CheckoutCheckedException.class)
    public void insertThenReject(UUID id)
            throws CheckoutCheckedException {
        store.insert(id, "SKU-READY", 2);
        throw new CheckoutCheckedException("CHECKOUT_REJECTED");
    }
}
```

`src/test/java/com/example/shop/order/CheckedRollbackCoverageTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import com.example.shop.inventory.StockReservation;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class CheckedRollbackCoverageTests {

    @Autowired CheckedFailureWriter writer;
    @Autowired JdbcOrderStore store;
    // OrderService is also bootstrapped in this module,
    // so a bean for the inventory dependency is still required.
    @MockitoBean StockReservation stock;

    @Test
    void checkedExceptionRollsBackBecauseOfExplicitRule() {
        UUID id = UUID.randomUUID();

        try {
            assertThatThrownBy(() -> writer.insertThenReject(id))
                    .isInstanceOf(CheckoutCheckedException.class)
                    .hasMessage("CHECKOUT_REJECTED");

            assertThat(store.findById(id))
                    .as("INSERTed row must disappear after rollback")
                    .isEmpty();
        } finally {
            store.deleteById(id);
        }
    }
}
```

**Red-control check:** Temporarily remove `rollbackFor = CheckoutCheckedException.class` while keeping `@Transactional`. Under **Spring Framework 6.2 default rules**, checked exceptions do not trigger rollback: the row can **commit**, causing `isEmpty()` to fail. Restoring `rollbackFor` makes the test green again. This proves the rule itself is verified, not merely the exception.

### Transaction mistakes that create “false-green” coverage

1. **Test method has `@Transactional` with default rollback:** If you call the service and query the DB **before the test-managed transaction ends**, you may see the row exist and wrongly assume it committed. In these lessons, test methods are **not** marked transactional so assertions run after the service-managed transaction completes.
2. **Self-invocation:** Calling `this.insertThenReject(...)` from another method on the same bean can **bypass the transactional proxy**. Test the service through the injected Spring bean, never via `new CheckedFailureWriter(...)` when testing interceptors.
3. **Catching an exception and returning normally:** The proxy may commit when no exception escapes. If business logic must roll back even while catching an error to build a response, design explicit rollback rules or transaction boundaries—not just `log.error(...)`.
4. **`REQUIRES_NEW` or async workers:** Inner transactions or separate threads commit independently. An outer rollback **does not undo** rows committed there. Verify and clean them separately.
5. **Preemptive JUnit timeouts:** `assertTimeoutPreemptively(...)` runs the executable on another thread; Spring TestContext binds test-managed transactions to the thread, so JDBC writes may escape test rollback. Prefer `@Timeout(threadMode = SAME_THREAD)` and DB driver timeouts.

### Why is `AFTER_COMMIT` worth testing separately?

In the rollback test in section 5, `OrderAccepted` is published **before the outer transaction throws**. `PublishedEvents` can observe the publication, yet the `AFTER_COMMIT` observer is **not invoked** and the `AFTER_ROLLBACK` observer **is invoked**. This is a far deeper form of **rollback coverage** than `assertThrows(...)` alone:

```text
publish(OrderAccepted) → event exists on bus
                     → transaction ROLLBACK
                     → JDBC row does not exist
                     → AFTER_COMMIT listener does not run
                     → AFTER_ROLLBACK listener runs
```

When moving to a real consumer module, an `AFTER_COMMIT` listener may start another transaction, publish to a broker, or write to an outbox. A single module test only verifies the phase inside Spring; it does not automatically prove every outer-layer side effect.

## 8. Retry After Network Failure and Event Replay: Verifying **Idempotency** at the Right Layer

A response timeout **does not mean the external operation failed**. Dangerous scenario:

```text
order → reserve(orderId) → inventory reserved stock
                      ✕ response lost on the network
order → retry reserve(same orderId) → inventory receives command again
```

If the `inventory` adapter does not recognize the same `orderId`, two calls can reserve stock **twice**. `@MockitoBean` in section 5 tests only proves attempt count—it **does not prove** real `inventory` handles duplicates idempotently. Therefore, complete retry coverage requires **two test layers**:

1. **`order` module:** attempt counts, error classification, DB/event postconditions after retry.
2. **`inventory` adapter/provider:** when the same idempotency key is re-sent, the provider produces **only one business side effect**.

### Unit contract example with an idempotent fake

The standalone example below proves **the contract of a fake adapter**, not a real network provider. It simulates an applied request whose first ACK was lost:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.retry.support.RetryTemplate;

class IdempotentReservationContractTests {

    @Test
    void lostAcknowledgementDoesNotDoubleReserve() {
        UUID id = UUID.randomUUID();
        LostAckFakeAdapter adapter = new LostAckFakeAdapter();

        RetryTemplate retry = RetryTemplate.builder()
                .maxAttempts(3)
                .retryOn(TransientStockFailure.class)
                .fixedBackoff(1)
                .build();

        retry.execute(context -> {
            adapter.reserve(id, "SKU-READY", 2);
            return null;
        });

        assertThat(adapter.attempts.get()).isEqualTo(2);
        assertThat(adapter.businessWrites.get()).isEqualTo(1);
    }

    static final class LostAckFakeAdapter implements StockReservation {
        private final Set<UUID> applied = ConcurrentHashMap.newKeySet();
        final AtomicInteger attempts = new AtomicInteger();
        final AtomicInteger businessWrites = new AtomicInteger();

        @Override
        public void reserve(UUID id, String sku, int quantity) {
            // Simulate provider side effect: write exactly once per ID.
            if (applied.add(id)) {
                businessWrites.incrementAndGet();
            }

            // First attempt response lost AFTER side effect already occurred.
            if (attempts.incrementAndGet() == 1) {
                throw new TransientStockFailure("ACK lost");
            }
        }
    }
}
```

After writing the fake contract, continue testing the **real adapter** at integration level: verify the idempotency key in HTTP/message payloads, simulate timeouts, retry the same ID, and query the target system or stub/proxy state to confirm the side effect happened once. A fake holding a `Set<UUID>` is insufficient to prove database unique constraints or production provider endpoints obey the contract.

### Avoiding layered retry amplification

| Retry Layer | Risk When Stacked | Required Testing |
| --- | --- | --- |
| `RetryTemplate` in `order` | Calls stock up to 3 times | Verify attempts and exception class |
| HTTP client/service mesh retry | Can multiply actual call count | WireMock/network integration counting real requests |
| Broker consumer retry | One event can be handled multiple times | Listener idempotency by event/order ID |
| Spring Modulith event publication registry resubmission | **Incomplete** publications can be re-delivered to listeners | Test saving to registry, failing listener, recovering, and confirming completion |

**Do not confuse `RetryTemplate` with the Spring Modulith Event Publication Registry.** `RetryTemplate` in this example only retries the stock port **inside one use case**. Storing and resubmitting incomplete publications to `@ApplicationModuleListener` is a **different** mechanism requiring the appropriate persistence/registry starter and dedicated integration tests.

In Spring Modulith **1.4**, the registry can store incomplete publications, and `IncompleteEventPublications` exposes resubmission APIs; automatic resubmission on startup is not always enabled by default. Do not copy Modulith 2.x status APIs (`FAILED/RESUBMITTED/ABANDONED`) directly into tests targeting 1.4 without checking the version.

### Retry matrix with transactions and event consumers

```mermaid
flowchart TD
    O[Order command] --> G{Stock result}
    G -->|Transient| R{Attempts remaining?}
    R -->|Yes| G
    R -->|Exhausted| X[Exception; no order written]
    G -->|Permanent| X
    G -->|Success| DB[INSERT in transaction]
    DB --> C{Commit?}
    C -->|Yes| E[AFTER_COMMIT listener/event delivery]
    C -->|Rollback| B[AFTER_COMMIT not invoked]
    E --> ID[Consumer idempotency on replay]
```

**Coverage targets:** Test the edges **Transient → Retry**, **Transient → Exhausted**, **Permanent → Stop**, **Success → Commit**, and **Success → Rollback**, and separately verify **replaying the same ID creates no duplicate side effects**. Testing only `Success → Commit` leaves module coverage unprotected against the gravest failures.

## 9. CI Quality Gate for Fault-Path Coverage: Architecture, State, and Mutation

To prevent regressions, CI needs at least three **distinct** types of evidence:

| Gate | Question | Failing Condition |
| --- | --- | --- |
| **Architecture** | Do modules still obey dependency rules? | Cycles, unauthorized internal API imports, `allowedDependencies` violations |
| **Fault-path module tests** | Do failures and retries/rollbacks produce the right postconditions? | Wrong attempt counts, writes on failure, wrong publish/after-commit phase |
| **Integration reliability** | Are real adapters and consumers idempotent and replay-safe? | Duplicate external effects, incomplete registry/outbox |

### Architecture gate as a dedicated JUnit test

`src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void moduleDependenciesRespectArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` enforces structural rules applied by Spring Modulith. In **Spring Modulith 1.4**, `@ApplicationModuleTest` defaults to `verifyAutomatically = true`, yet a **separate architecture gate** is valuable when CI uses tags or runs targeted test groups based on changed files. A test tagged `@Tag("architecture")` that **does not call `verify()`** protects nothing.

### Gradle: a dedicated task for failure-path tests

With Gradle Java already having JUnit Platform and test classpath configured:

```kotlin
import org.gradle.api.tasks.testing.Test

val failurePathTest by tasks.registering(Test::class) {
    group = "verification"
    description = "Verify retry, error and rollback paths"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("failure-path")
    }
}

val architectureTest by tasks.registering(Test::class) {
    group = "verification"
    description = "Verify Spring Modulith dependencies"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("architecture")
    }
}

tasks.named("check") {
    dependsOn(failurePathTest, architectureTest)
}
```

Ensure rollback/checked-exception tests carry the `failure-path` tag or run via **another task**. This configuration is an **addition** to `build.gradle.kts`, not a full build file, and does not replace the project's test suites or JUnit dependencies.

In the example, `OrderFailureCoverageTests` already carries `@Tag("failure-path")`. For this task to pick up the checked-exception test in section 7 as well, tag it similarly:

```java
@Tag("failure-path")
@ApplicationModuleTest
class CheckedRollbackCoverageTests {
    // Body as in section 7.
}
```

When applying, add `import org.junit.jupiter.api.Tag`. If you prefer not to edit tags, ensure `CheckedRollbackCoverageTests` belongs to **another mandatory test task**. Never assume `includeTags("failure-path")` automatically discovers every test whose name includes “rollback.”

**On zero-test gates:** A CI job turning green when filters select 0 testcases cannot count as full coverage. For mandatory stages, inspect JUnit XML/reports to verify **executed test count is greater than 0**, while builds must fail on assertion failures. This rule matters far more than decorating reports with a round coverage percentage.

### JaCoCo, branch coverage, and mutation testing

JaCoCo line/branch coverage helps expose unexecuted `catch`/`throw` branches. However, it **does not know** whether a retry called stock exactly 3 times or whether a DB rollback actually succeeded. Combine code coverage numbers with the **postcondition matrix** in section 1.

Mutation testing can deliberately flip:

- `.maxAttempts(3)` to `.maxAttempts(2)`: the two-transient-errors-then-success test must fail.
- Removing `.retryOn(TransientStockFailure.class)` or mistakenly retrying `PermanentStockFailure`: exhaustion/permanent tests must fail.
- Deleting `orders.insert(...)`: the success test checking missing row must fail.
- Changing `events.publishEvent(...)` to skip publishing: the event cardinality test must fail.
- Removing `rollbackFor = CheckoutCheckedException.class`: the checked rollback test must fail.
- Changing the listener to `AFTER_ROLLBACK` instead of `AFTER_COMMIT`: the phase test must fail.

These are **deliberate red controls**; never leave mutations in production code. If a test only fails because the Spring context cannot start under a mutation, investigate which postcondition the mutation actually proved.

### Readable Per-Module Coverage Report

| Module / Boundary | Covered Branches with Testcases | Evidence in Assertions | Still Missing |
| --- | --- | --- | --- |
| `order → inventory` | Transient retry + permanent stop + exhausted | `verify(times(N))`, exception type | Real adapter, timeout/network retries |
| `order → orders DB` | Success + duplicate PK + outer rollback | JDBC query after commit/rollback | Production DB deadlocks/constraints |
| `order → OrderAccepted` | Published once, no event on failure | `PublishedEvents` cardinality/payload | Durable outbox/registry |
| Transaction phase | AFTER_COMMIT / AFTER_ROLLBACK | Test probe by `orderId` | Independent async consumer commit |
| Inventory adapter | Lost ACK replay fake | Single side effect in fake | Real provider sandbox and idempotency key |
| Architecture | `ApplicationModules.verify()` | JUnit architecture assertion | Custom rules outside the model if any |

Only mark **“covered”** when a test can fail upon violating the claimed condition. Items under “Still Missing” represent **follow-up integration work** and cannot be crossed off merely because JaCoCo hits 100% line coverage.

## 10. Verification Exercises, Common Traps, and Handover Checklist

### Observable Red–Green Practice

1. **Wrong retry count:** Lower max attempts from 3 to 2. Confirm “two transient errors then succeed” fails; after reverting, it passes.
2. **Retrying permanent faults:** Change policy to retry every `RuntimeException`. Confirm the permanent case fails at `times(1)`.
3. **Failing to stop on error transition:** Inject transient then permanent; prove the service stops on the second attempt with zero rows/events.
4. **Publishing without DB write:** Remove `orders.insert(...)`. The success test must fail when reading the real row, even though the event exists.
5. **Wrong event payload:** Publish same ID with `quantity + 1`; ensure section 5's payload assertion turns red in the right spot.
6. **Rollback after publish:** Remove the outer `IllegalStateException("abort outer tx")`. The test expecting empty row and `AFTER_COMMIT == false` must fail; revert to confirm rollback.
7. **Checked exception missing rollback rule:** Remove `rollbackFor`. H2 retains the row after the exception, so `CheckedRollbackCoverageTests` must fail.
8. **Duplicate key error:** Pre-insert a row then place an order with the same UUID. Prove the DB is not overwritten, no new event emits, and the stock mock was called once.
9. **Retry causing double reserve:** Use the “lost ACK” fake and build a version ignoring the idempotency key. Watch `businessWrites` jump to 2; fix the adapter and re-test.
10. **Architecture gate:** Have `order` import a class from `inventory.internal`, run `ApplicationModules.verify()`. Why can the retry test with `@MockitoBean` still stay green if the architecture gate is skipped?
11. **CI zero-test:** Change the `failure-path` task tag filter to a nonexistent tag. Check reports and CI config to **fail when 0 testcases execute**.
12. **Credible expansion:** Swap H2 for PostgreSQL Testcontainers, add real provider unique constraint/transaction tests, and claim coverage strictly within the verified scope.

### Technical Traps to Catch Immediately in Code Review

| Symptom | What to Check | Fix |
| --- | --- | --- |
| `@Transactional` test passes yet never committed | Is the test reading rows **inside a transaction about to roll back**? | Assert after the transaction ends |
| Retry test passes yet hits external API 5 times | Are HTTP client/service mesh layers retrying too? | Integration test counting requests outside JVM |
| Exhausted test only asserts exception | Were attempts, empty DB, and zero events verified? | Add all postconditions |
| Permanent failure gets retried | Exception classifier too broad | `retryOn(...)` exact class + `times(1)` test |
| Checked exception still commits | Missing `rollbackFor`/transaction rule | Write INSERT-then-throw-checked test |
| `PublishedEvents` sees event after rollback | Confusing publication with after-commit delivery | Observe `@TransactionalEventListener(AFTER_COMMIT)` |
| `@DirtiesContext` used to clean DB | Context eviction doesn't wipe external DBs | Proper transaction cleanup/rollback |
| Retry finishes yet stock reserved twice | Lost ACK and non-idempotent adapter | Idempotency key, compensation, integration test |
| Listener skipped because module was sliced out | Consumer outside bootstrap scope | `extraIncludes` or consumer test with `Scenario` |
| Green result yet zero testcases executed | Tag/filter/naming/engine mismatch | Verify discovery and test count |

### Pre-Merge Checklist

| Question | Passing Criterion |
| --- | --- |
| Are critical faults classified? | Transient/permanent, validation, DB constraints, post-write exceptions |
| Does retry have a finite budget? | Explicit `maxAttempts`, test asserting exact attempt count |
| Do permanent faults stop immediately? | Single call and zero side effects |
| Does retry success yield one business outcome? | One real DB row + one event with right ID/payload |
| Does exhaustion leave state clean? | Empty DB query, no source event emitted |
| Is rollback checked after transaction completion? | Row absent, `AFTER_COMMIT` not invoked |
| Do checked exceptions have explicit policy? | `rollbackFor` and red-control proof |
| Can retries repeat external side effects? | Idempotency key and real adapter/provider test |
| Do async listeners/registries need dedicated tests? | Integration tests awaiting completion and recovery when applicable |
| Is test state isolated? | Fresh UUIDs, mock resets, `finally` cleanup |
| Are event layers kept distinct? | Publish ≠ `AFTER_COMMIT` ≠ provider delivery |
| Does CI enforce architecture and failure-path gates? | `ApplicationModules.verify()` and mandatory test count |

**Remember:** *Module coverage* is not merely the ratio of code lines touched. A trustworthy suite proves **which errors are retried, how many times, when retries stop, which data rolls back, and which events actually process after commit**. `@ApplicationModuleTest` with boundary mocks and a real DB isolates module rules; adapter idempotency and event registries need separate integration tests. The ultimate quality gate is the combination of **behavior tests + transaction assertions + architecture verification**, never a single coverage number.

### References

- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — Working with Application Events and the Publication Registry](https://docs.spring.io/spring-modulith/reference/1.4/events.html)
- [Spring Modulith — Verification of Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith 1.4 Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Retry 2.0 — RetryTemplateBuilder](https://docs.spring.io/spring-retry/docs/2.0.x/apidocs/spring.retry/org/springframework/retry/support/RetryTemplateBuilder.html)
- [Spring Retry — RetryTemplate](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/support/RetryTemplate.html)
- [Spring Framework — Declarative Transaction Rollback Rules](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Boot — Database Initialization with SQL Scripts](https://docs.spring.io/spring-boot/how-to/data-initialization.html)
