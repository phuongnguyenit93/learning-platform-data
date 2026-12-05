# Practice Project: Writing a Scenario That Triggers a Command and Waits for an Event

> **Spring Modulith Verification & Testing** — practice project for the **Practice Project** chapter. The focus is using Spring Modulith's `Scenario` to invoke a real command, wait for an asynchronous event from another module, match correlation IDs, verify JPA state, and uphold architectural boundaries. The example is a standalone project ready to build and run with Gradle.

## 1. Problem Statement, Deliverables, and Completion Criteria

In a sales application, the `orders` module receives a **place order** command, persists the order to the database, and publishes `OrderPlaced`. The `receipts` module listens for this event after the order transaction commits, creates a receipt record, and publishes `ReceiptPrepared`. You must write a **scenario test that triggers the command** and **waits for that order's specific receipt event** to arrive before declaring the test passed.

The goals align with Spring Modulith architecture verification skills: using `ApplicationModules` to check module dependencies, `@ApplicationModuleTest` to bootstrap the right set of modules, `Scenario` for asynchronous integration testing, database assertions, and putting the tests into a CI quality gate to stop regressions.

**Definition of Done**:

1. `ApplicationModules.of(ShopApplication.class).verify()` finds no dependency cycles or accesses to another module's internal types.
2. The test resides in the `receipts` module and uses `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` to load `receipts` and `orders`.
3. `scenario.stimulate(...)` calls the real `OrderOperations.place(...)`; never substitute the command by directly publishing an event from the test.
4. `Scenario` waits for `ReceiptPrepared` matching the command's **orderId**; timeout is finite, without `Thread.sleep`.
5. The event carries the exact ID and receipt code; the repository reads the receipt record **after commit**.
6. Invalid commands publish neither `OrderPlaced` nor `ReceiptPrepared` and create no records; CI runs both architectural and scenario tests.

## 2. Interaction Diagram and Two Transaction Boundaries

```mermaid
sequenceDiagram
    participant T as ReceiptScenarioTest
    participant O as orders: OrderOperations
    participant DB as H2/JPA
    participant R as receipts: ReceiptHandler
    T->>O: Scenario.stimulate(place(command))
    O->>DB: INSERT purchase_orders
    O-->>R: publish OrderPlaced(orderId)
    Note over O,DB: Order transaction commits
    R->>R: @ApplicationModuleListener (async)
    R->>DB: INSERT receipts (new transaction)
    R-->>T: publish ReceiptPrepared(orderId)
    T->>T: andWaitForEventOfType + matching(orderId)
    Note over R,DB: Receipt transaction may not have committed when event is observed
    T->>DB: Wait for receipts.findById(orderId) to see committed data
```

`orders` does not import code from `receipts`. `receipts` imports only the **public event** `orders.OrderPlaced`, which is a valid dependency direction: `receipts → orders`. The test sits in `receipts` so Spring Modulith bootstraps this module together with the module it directly depends on (`orders`).

**Common pitfall:** `@ApplicationModuleListener` acts as an after-commit, asynchronous listener running in a new transaction. `Scenario.stimulate(...)` also triggers the stimulus in its own transaction so transactional listeners can fire. Consequently, rows created by the command **do not automatically roll back with a test transaction**; fixtures must be cleaned up explicitly. Moreover, seeing `ReceiptPrepared` does not prove the listener's receipt-writing transaction has committed — a separate assertion waiting on database state is required.

## 3. Bootstrapping the Project and Test Dependencies

The example runs consistently on **Java 21, Spring Boot 3.5.x, Spring Modulith 1.4.x, JUnit Jupiter, AssertJ, Awaitility, Spring Data JPA, and H2**. `spring-modulith-starter-test` provides `Scenario` and `@ApplicationModuleTest`. For Spring Boot 4.x / Modulith 2.x, re-verify the compatibility matrix and BOM before applying the template verbatim.

`build.gradle`:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.6'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'dev.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain { languageVersion = JavaLanguageVersion.of(21) }
}

repositories { mavenCentral() }

dependencyManagement {
    imports {
        mavenBom 'org.springframework.modulith:spring-modulith-bom:1.4.14'
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    runtimeOnly 'com.h2database:h2'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test') { useJUnitPlatform() }
```

`src/test/resources/application.properties`:

```properties
spring.datasource.url=jdbc:h2:mem:scenario-orders;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.jpa.hibernate.ddl-auto=create-drop
spring.jpa.open-in-view=false
logging.level.org.springframework.modulith=DEBUG
```

H2 and `ddl-auto=create-drop` serve demo/test purposes; for production databases, add migrations and Testcontainers to verify constraints, dialects, and isolation properly. The example below keeps business logic simple to highlight **command → commit → event → listener → event → assertion**.

## 4. Organizing Packages and Defining Public Contracts

```text
src/
├── main/java/dev/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── PlaceOrder.java
│   │   ├── OrderOperations.java
│   │   ├── OrderPlaced.java
│   │   └── internal/
│   │       ├── OrderEntity.java
│   │       ├── OrderRepository.java
│   │       └── DefaultOrderOperations.java
│   └── receipts/
│       ├── package-info.java
│       ├── ReceiptPrepared.java
│       └── internal/
│           ├── ReceiptEntity.java
│           ├── ReceiptRepository.java
│           └── ReceiptHandler.java
├── test/java/dev/example/shop/
│   ├── ArchitectureVerificationTest.java
│   └── receipts/internal/ReceiptScenarioTest.java
└── test/resources/application.properties
```

`ShopApplication.java` resides in the parent package of both modules. `@EnableAsync` makes the listener's `@Async` execution explicit:

```java
package dev.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@EnableAsync
@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Three public types in the root `orders` package form the cross-module contract (each snippet belongs in the file matching its name):

```java
// orders/PlaceOrder.java
package dev.example.shop.orders;

import java.util.UUID;

public record PlaceOrder(UUID orderId, String sku, int quantity) {}
```

```java
// orders/OrderOperations.java
package dev.example.shop.orders;

import java.util.UUID;

public interface OrderOperations {
    UUID place(PlaceOrder command);
}
```

```java
// orders/OrderPlaced.java
package dev.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

The client supplies `orderId` via `UUID.randomUUID()` so the test holds a deterministic **correlation ID** before firing the command. Production may use backend-generated IDs and a separate correlation ID, yet the core rule remains: events must carry a linking key sufficient to distinguish concurrent executions.

`receipts/package-info.java` permits the `receipts` module to depend on the public API of `orders`:

```java
@org.springframework.modulith.ApplicationModule(allowedDependencies = "orders")
package dev.example.shop.receipts;
```

Do not import `orders.internal` into `receipts`; even if an internal class is declared `public`, Spring Modulith still treats it as **not part of the module's public API** when outside the root package or a named interface.

## 5. Implementing the Command in the `orders` Module

`orders/internal/OrderEntity.java`:

```java
package dev.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
class OrderEntity {
    @Id
    private UUID id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderEntity() {} // JPA

    OrderEntity(UUID id, String sku, int quantity) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
    }
}
```

`orders/internal/OrderRepository.java`:

```java
package dev.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {}
```

`orders/internal/DefaultOrderOperations.java`:

```java
package dev.example.shop.orders.internal;

import dev.example.shop.orders.OrderOperations;
import dev.example.shop.orders.OrderPlaced;
import dev.example.shop.orders.PlaceOrder;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
class DefaultOrderOperations implements OrderOperations {
    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    DefaultOrderOperations(OrderRepository repository,
                           ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Override
    @Transactional
    public UUID place(PlaceOrder command) {
        if (command == null || command.orderId() == null
                || command.sku() == null || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }

        repository.save(new OrderEntity(
                command.orderId(), command.sku(), command.quantity()));

        events.publishEvent(new OrderPlaced(
                command.orderId(), command.sku(), command.quantity()));
        return command.orderId();
    }
}
```

The order is persisted and `OrderPlaced` is published in the same order transaction. A `@TransactionalEventListener` in the receiving module executes **only after the source transaction commits successfully**. If the command is rejected before `save` and `publish`, there is no data or event for the listener to process.

## 6. Implementing the Asynchronous Listener in `receipts`

Public event `receipts/ReceiptPrepared.java`:

```java
package dev.example.shop.receipts;

import java.util.UUID;

public record ReceiptPrepared(UUID orderId, String code) {}
```

`receipts/internal/ReceiptEntity.java`:

```java
package dev.example.shop.receipts.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "receipts")
class ReceiptEntity {
    @Id
    private UUID orderId;

    @Column(nullable = false)
    private String code;

    protected ReceiptEntity() {} // JPA

    ReceiptEntity(UUID orderId, String code) {
        this.orderId = orderId;
        this.code = code;
    }

    String code() { return code; }
}
```

`receipts/internal/ReceiptRepository.java`:

```java
package dev.example.shop.receipts.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

interface ReceiptRepository extends JpaRepository<ReceiptEntity, UUID> {}
```

`receipts/internal/ReceiptHandler.java`:

```java
package dev.example.shop.receipts.internal;

import dev.example.shop.orders.OrderPlaced;
import dev.example.shop.receipts.ReceiptPrepared;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReceiptHandler {
    private final ReceiptRepository repository;
    private final ApplicationEventPublisher events;

    ReceiptHandler(ReceiptRepository repository,
                   ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Illustrates duplicate avoidance in sequential processing; PK orderId is the DB guard.
        if (repository.existsById(event.orderId())) {
            return;
        }

        String code = "RCPT-" + event.orderId();
        repository.save(new ReceiptEntity(event.orderId(), code));
        events.publishEvent(new ReceiptPrepared(event.orderId(), code));
    }
}
```

`@ApplicationModuleListener` combines **after-commit** execution, `@Async`, and a new transaction (`REQUIRES_NEW`); thus the two modules never call each other's implementations directly. `existsById` illustrates simple duplicate handling; production needs concurrent idempotency guarantees, unique constraints, retries, and an **event publication registry** to prevent event loss on listener failures. `ReceiptPrepared` may be emitted before `ReceiptHandler`'s transaction finishes committing — the scenario below handles that exact behavior.

## 7. Writing the Module Boundary Verification Gate

`src/test/java/dev/example/shop/ArchitectureVerificationTest.java`:

```java
package dev.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {
    @Test
    void verifiesModuleArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In this example, `receipts.internal.ReceiptHandler` imports only the event `orders.OrderPlaced` from the source module's root package; `receipts` allows depending on `orders`, while `orders` knows nothing about `receipts`. To observe a red gate, temporarily create a `public` type in `orders.internal`, reference it from `ReceiptHandler`, or create a dependency cycle `orders → receipts → orders`, and run the architecture test by itself; then **revert** the fault-inducing edits. The structural verification gate does not depend on whether the scenario test is green.

## 8. Writing the Command → Event Scenario with Correlation ID

Place the test at `src/test/java/dev/example/shop/receipts/internal/ReceiptScenarioTest.java`. Because the annotation sits in the **receiving module**, `DIRECT_DEPENDENCIES` loads both `receipts` and `orders`; `STANDALONE` loads only `receipts` and omits `OrderOperations`. `Scenario` is injected by Spring Modulith as a test method parameter.

```java
package dev.example.shop.receipts.internal;

import dev.example.shop.orders.OrderOperations;
import dev.example.shop.orders.OrderPlaced;
import dev.example.shop.orders.PlaceOrder;
import dev.example.shop.receipts.ReceiptPrepared;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

import java.time.Duration;
import java.util.UUID;
import java.util.function.Supplier;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.awaitility.Awaitility.await;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class ReceiptScenarioTest {
    @Autowired OrderOperations orders;
    @Autowired ReceiptRepository receipts;
    @Autowired JdbcTemplate jdbc;

    @AfterEach
    void cleanCommittedRows() {
        // Scenario creates real transactions: @Transactional on the test is not enough to roll back.
        jdbc.update("delete from receipts");
        jdbc.update("delete from purchase_orders");
    }

    @Test
    void commandProducesMatchingReceiptEvent(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        PlaceOrder command = new PlaceOrder(orderId, "BOOK-01", 2);
        Supplier<UUID> invokeCommand = () -> orders.place(command);

        scenario.stimulate(invokeCommand)
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(ReceiptPrepared.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArriveAndVerify((event, returnedOrderId) -> {
                    assertThat(returnedOrderId).isEqualTo(orderId);
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.code()).isEqualTo("RCPT-" + orderId);

                    // Event may be published before the listener's transaction commits.
                    await().atMost(Duration.ofSeconds(5))
                            .untilAsserted(() ->
                                    assertThat(receipts.findById(orderId))
                                            .isPresent()
                                            .get()
                                            .satisfies(saved ->
                                                    assertThat(saved.code())
                                                            .isEqualTo(event.code())));
                });
    }

    @Test
    void invalidCommandProducesNoEvents(PublishedEvents published) {
        assertThatThrownBy(() -> orders.place(
                new PlaceOrder(UUID.randomUUID(), "", 0)))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        assertThat(published.ofType(OrderPlaced.class)).isEmpty();
        assertThat(published.ofType(ReceiptPrepared.class)).isEmpty();
        assertThat(receipts.count()).isZero();
        assertThat(jdbc.queryForObject(
                "select count(*) from purchase_orders", Long.class)).isZero();
    }
}
```

**Reading the scenario in exact order:**

| Step | API | Invariant Verified |
| --- | --- | --- |
| 1. Trigger | `stimulate(Supplier<UUID>)` | Invokes the **real command** and retains the return value for comparison |
| 2. Bound | `andWaitAtMost(Duration.ofSeconds(5))` | Explicit timeout; the test never waits indefinitely |
| 3. Specify event | `forEventOfType(ReceiptPrepared.class)` | Waits for the end-of-flow outcome, not just the initial `OrderPlaced` |
| 4. Correlate | `matching(event -> event.orderId().equals(orderId))` | Never mistakes an event from another request |
| 5. Verify | `toArriveAndVerify((event, returnedId) -> ...)` | Exact ID, receipt code, and command result |
| 6. Check DB | `await().untilAsserted(...)` | Receipt is visible through the repository after the listener commits |

`PublishedEvents` fits well for checking **published events** on negative paths. `Scenario` fits better when outcomes are processed asynchronously and you must wait for a **completion condition**. Avoid `Thread.sleep(2000)` because fixed sleeps are both slow and flaky under heavy CI load.

## 9. Testing Failures, Timeouts, and the State-Change Variant

Run these experiments on a **temporary edit**, then revert:

1. In `ReceiptHandler`, temporarily omit `events.publishEvent(new ReceiptPrepared(...))`; the positive case must **time out**, even if a `receipts` row still exists. This proves the test genuinely waits for the end-of-flow event.
2. Restore the event, yet assign the wrong `orderId` inside `ReceiptPrepared`; `.matching(...)` rejects the mismatched event and the test times out. Because of the correlation ID, another event of the same type produces no false positive.
3. Temporarily change the receipt code to another value; the event with the right ID arrives, and the `code` assertion fails immediately inside `toArriveAndVerify`.
4. Temporarily remove `@ApplicationModuleListener` or misconfigure bootstrap mode; the listener does not run and the scenario turns red, showing that module scope selection must be deliberate.

When the primary need is **waiting for database state changes** instead of an event, use `andWaitForStateChange` in **a separate test**, without reusing the same command/ID from the already-created order case:

```java
UUID orderId = UUID.randomUUID();
Supplier<UUID> invoke = () -> orders.place(new PlaceOrder(orderId, "NOTE-02", 1));

scenario.stimulate(invoke)
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(() -> receipts.findById(orderId))
        .andVerify(found -> assertThat(found).isPresent());
```

`Optional.empty()` is not a terminal state, whereas a populated `Optional` satisfies the condition; no `Thread.sleep` is needed. This option verifies the database outcome yet **does not prove `ReceiptPrepared` was published**; to verify both, keep the event-waiting scenario and repository assertion from section 8.

### Distinguishing Three Types of Failures

| Symptom | Diagnosis | Resolution |
| --- | --- | --- |
| Context fails to start, missing `OrderOperations` | `receipts` test uses `STANDALONE` yet needs a command in `orders` | Use `DIRECT_DEPENDENCIES` with proper dependency direction; do not use `@SpringBootTest` to mask boundaries |
| Scenario times out after 5 seconds | Event not published, listener not registered/running, wrong ID predicate, or async too slow | Inspect logs of both modules; verify transaction commit, annotation, and IDs; raise timeout only after identifying root cause |
| Event matches yet DB assertion fails | Event published before commit; listener transaction rolled back; saved value differs from expected | Wait for post-commit state change, check constraints and listener transaction errors; never infer DB commit from event arrival |

## 10. Running Tests and Configuring the CI Quality Gate

In the **demo project** directory with all Java files and Gradle Wrapper created:

```bash
./gradlew test --tests '*ArchitectureVerificationTest'
./gradlew test --tests '*ReceiptScenarioTest'
./gradlew clean test
```

On Windows, use `./gradlew.bat`. Because the demo includes asynchronous listeners and tests use real JPA data, **do not enable parallel test execution** to keep fixtures under control unless full database/correlation isolation is in place. Once tests run green locally, add `clean test` to the project's workflow:

```yaml
# .github/workflows/modulith-test.yml (in the demo project)
name: spring-modulith-quality-gate
on: [push, pull_request]

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: gradle
      - run: ./gradlew clean test --no-daemon
```

The quality gate maintains two protections simultaneously: `ApplicationModules.verify()` blocks dependency cycles / invalid internal access, and `ReceiptScenarioTest` blocks command → event → listener → database regressions. For critical business logic, add real-database tests with Testcontainers, idempotency/retry tests, and an event publication registry to manage redelivery on handler failures. **Do not interpret a green scenario test as a guarantee of external message broker delivery** when the demo uses only in-process application events.

## 11. Self-Grading Checklist and Extension Exercises

- [ ] Built proper `orders` and `receipts` structure; `receipts` depends only on public API `orders.OrderPlaced`.
- [ ] `ArchitectureVerificationTest` runs green; temporarily referencing `orders.internal` turns verification red, and is reverted.
- [ ] Test resides in `receipts.internal`, bootstraps with `DIRECT_DEPENDENCIES`, and injects real `OrderOperations`.
- [ ] `Scenario.stimulate` calls `place(PlaceOrder)` and retains the returned command ID.
- [ ] `Scenario` waits for `ReceiptPrepared` matching each run's ID, with a finite timeout.
- [ ] Assertions verify matching `orderId`/`code` on the event, and the repository returns the receipt with the same code after commit.
- [ ] Invalid command throws `INVALID_ORDER`, publishes no events, and inserts no records.
- [ ] Experiment disabling event emission causes scenario timeout; wrong event ID fails the matcher; source code reverted.
- [ ] Test data is cleaned up explicitly after the scenario, never assuming test transactions roll back the stimulus.
- [ ] `./gradlew clean test` and the CI quality gate exit with code 0 in the demo project.

**Extension exercises:** inject a simulated failure inside the listener to observe retries/idempotency; run two commands concurrently with two distinct `orderId` values to confirm predicate filtering; or move `receipts` to listen via a real broker and design a matching broker/Testcontainers integration test. Keep one clear verification goal per test so any failure pinpoints the broken stage.

**Official API references:** [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html), [Scenario 1.4 Javadoc](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.html), [Scenario.When 1.4 Javadoc](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.When.html), [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/1.4/events.html).
