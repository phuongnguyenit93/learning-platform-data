# Practice Project: Verifying State Change After an Asynchronous Listener

> **Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — practicing architectural boundary verification with `ApplicationModules`, module testing with `@ApplicationModuleTest`, events, JPA, and CI integration pipelines. This lesson belongs to the **Practice Project** chapter, focusing on **verifying changed state after an asynchronous listener completes**.

## 1. Problem Statement, Outputs, and Acceptance Criteria

Build a Spring Modulith application with two modules: `orders` (order creation) and `shipping` (shipment preparation). When a user places an order, `orders` saves the order inside a transaction and publishes `OrderPlaced`. An `@ApplicationModuleListener` in `shipping` receives the event **after commit**, runs asynchronously in a new transaction, and transitions the shipment record from `PENDING` to `READY`.

Write a JUnit integration test using `Scenario` to **trigger the place-order command**, **poll JPA data until the status becomes `READY`**, and assert both the outcome and the matching `orderId`. The lesson must make clear why merely checking that an event was published or using `Thread.sleep` is insufficient to prove post-commit state.

**Required outcomes:**

1. `ApplicationModules.of(ShopApplication.class).verify()` runs green, ensuring `shipping` depends only on `orders`' public API.
2. The `shipping` module test uses `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)`, loading real `shipping` and `orders` with JPA/H2.
3. Before the command, the fixture in `shipping` has `ShipmentStatus.PENDING`; after the listener runs, querying reads `ShipmentStatus.READY`.
4. `Scenario.stimulate(...)` calls the real command; `andWaitForStateChange(...)` uses a predicate accepting only `READY` status for the **exact `orderId`**.
5. The test expires with a finite timeout if the listener is disabled or fails to persist changes; never use arbitrary sleeps.
6. An invalid command creates no order and does not transition shipment status to `READY`; CI runs both architectural verification and the scenario.

## 2. Understanding What to Wait For: Events vs. Post-Commit State

```mermaid
sequenceDiagram
    participant T as ShippingStateScenarioTest
    participant O as orders.OrderOperations
    participant DB as H2 / JPA
    participant L as shipping.ShippingListener
    participant Q as shipping.ShippingQuery
    T->>DB: Fixture: shipment = PENDING
    T->>O: Scenario.stimulate(placeOrder)
    O->>DB: Save order (transaction 1)
    O-->>L: publish OrderPlaced(orderId)
    Note over O,DB: Transaction 1 COMMITs
    L->>L: @ApplicationModuleListener runs async
    L->>DB: UPDATE shipment = READY (transaction 2)
    Note over L,DB: Transaction 2 COMMITs
    loop Scenario polling, with timeout
        T->>Q: findByOrderId(orderId)
        Q->>DB: SELECT shipment
        Q-->>T: PENDING or READY
    end
    T->>T: Complete only when READY for matching orderId is observed
```

`OrderPlaced` indicates that the command published an event; it **does not guarantee** the listener ran, persisted data successfully, or committed. With `@ApplicationModuleListener`, the callback is an after-commit `@TransactionalEventListener` executing `@Async` and `@Transactional(propagation = REQUIRES_NEW)`. Therefore, after the command returns, the test thread may still read `PENDING` across several polls.

The `Scenario` API solves synchronizing tests with asynchronous outcomes: `andWaitForStateChange(Supplier)` polls a read operation; by default, a result is treated as complete when non-`null`, present for `Optional`, or `true` for `boolean`. **This exercise must use a predicate** because an `Optional<ShipmentView>` in `PENDING` state is already present: omitting the predicate lets the test pass **before the listener modifies anything**.

## 3. Bootstrapping the Project and Test Configuration

Use a compatible reference version pair: **Java 21, Spring Boot 3.5.x, and Spring Modulith 1.4.x**. The project below uses Spring Data JPA, H2, JUnit 5, and Spring Modulith Test. If your real project uses Boot 4.x, pick the corresponding Modulith 2.x line and re-verify APIs/BOMs; never mix major versions arbitrarily.

`build.gradle` (Gradle Groovy DSL):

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
    implementation 'org.springframework.modulith:spring-modulith-events-api'
    runtimeOnly 'com.h2database:h2'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test') { useJUnitPlatform() }
```

`src/test/resources/application.properties`:

```properties
spring.datasource.url=jdbc:h2:mem:shipping-state;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.jpa.hibernate.ddl-auto=create-drop
spring.jpa.open-in-view=false
logging.level.org.springframework.modulith=DEBUG
```

`create-drop` and H2 are for practice; when you need to test production database SQL syntax, constraints, or isolation specifics, add Testcontainers PostgreSQL/MySQL and proper migrations. Each test uses a fresh UUID, and committed data is cleaned up explicitly because `Scenario` executes commands inside real transactions.

## 4. Module Structure and Public APIs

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
│   └── shipping/
│       ├── package-info.java
│       ├── ShippingStatus.java
│       ├── ShipmentView.java
│       ├── ShippingQuery.java
│       └── internal/
│           ├── ShipmentEntity.java
│           ├── ShipmentRepository.java
│           ├── DefaultShippingQuery.java
│           └── ShippingListener.java
├── test/java/dev/example/shop/
│   ├── ArchitectureVerificationTest.java
│   └── shipping/internal/ShippingStateScenarioTest.java
└── test/resources/application.properties
```

`ShopApplication.java` resides in the parent package of both modules; `@EnableAsync` enables asynchronous method execution infrastructure in both the application and integration tests:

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

`shipping/package-info.java` declares the allowed dependency direction:

```java
@org.springframework.modulith.ApplicationModule(allowedDependencies = "orders")
package dev.example.shop.shipping;
```

Layering rules: `orders` exposes its command/event in its root package; `shipping` imports only those public types. Classes under `orders.internal` are implementation details inaccessible to other modules. `shipping` exposes `ShippingQuery` in its root package so tests and other modules can read status via a stable contract rather than depending on an internal JPA repository.

## 5. `orders` Module: Command, Transaction, and Event

Create three public types in their respective files under `orders`:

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

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {}
```

`orders/internal/DefaultOrderOperations.java`:

```java
package dev.example.shop.orders.internal;

import dev.example.shop.orders.OrderOperations;
import dev.example.shop.orders.OrderPlaced;
import dev.example.shop.orders.PlaceOrder;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultOrderOperations implements OrderOperations {
    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    DefaultOrderOperations(OrderRepository repository, ApplicationEventPublisher events) {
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

`orderId` is created before triggering the command so every poll queries **the exact record**. Publishing `OrderPlaced` inside the transaction does not mean the listener has finished; transactional listeners are triggered only when the source transaction commits. If the order transaction rolls back, side effects in `shipping` never start via this event path.

## 6. `shipping` Module: JPA State and Async Listener

Three public types in the root package (each snippet is its own file):

```java
// shipping/ShippingStatus.java
package dev.example.shop.shipping;

public enum ShippingStatus { PENDING, READY }
```

```java
// shipping/ShipmentView.java
package dev.example.shop.shipping;

import java.util.UUID;

public record ShipmentView(UUID orderId, ShippingStatus status) {}
```

```java
// shipping/ShippingQuery.java
package dev.example.shop.shipping;

import java.util.Optional;
import java.util.UUID;

public interface ShippingQuery {
    Optional<ShipmentView> findByOrderId(UUID orderId);
}
```

`shipping/internal/ShipmentEntity.java`:

```java
package dev.example.shop.shipping.internal;

import dev.example.shop.shipping.ShipmentView;
import dev.example.shop.shipping.ShippingStatus;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "shipment_tasks")
class ShipmentEntity {
    @Id
    private UUID orderId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private ShippingStatus status;

    protected ShipmentEntity() {} // JPA

    ShipmentEntity(UUID orderId, ShippingStatus status) {
        this.orderId = orderId;
        this.status = status;
    }

    void markReady() { this.status = ShippingStatus.READY; }

    ShipmentView toView() { return new ShipmentView(orderId, status); }
}
```

`shipping/internal/ShipmentRepository.java`:

```java
package dev.example.shop.shipping.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface ShipmentRepository extends JpaRepository<ShipmentEntity, UUID> {}
```

`shipping/internal/DefaultShippingQuery.java`:

```java
package dev.example.shop.shipping.internal;

import dev.example.shop.shipping.ShipmentView;
import dev.example.shop.shipping.ShippingQuery;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultShippingQuery implements ShippingQuery {
    private final ShipmentRepository repository;

    DefaultShippingQuery(ShipmentRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<ShipmentView> findByOrderId(UUID orderId) {
        return repository.findById(orderId).map(ShipmentEntity::toView);
    }
}
```

`shipping/internal/ShippingListener.java`:

```java
package dev.example.shop.shipping.internal;

import dev.example.shop.orders.OrderPlaced;
import dev.example.shop.shipping.ShippingStatus;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingListener {
    private final ShipmentRepository repository;

    ShippingListener(ShipmentRepository repository) {
        this.repository = repository;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // If PENDING exists, transition to READY; if absent, create a READY record.
        ShipmentEntity shipment = repository.findById(event.orderId())
                .orElseGet(() -> new ShipmentEntity(
                        event.orderId(), ShippingStatus.PENDING));

        shipment.markReady();
        repository.save(shipment);
    }
}
```

In the main test, we deliberately create `PENDING` before sending the command so the **state transition** is clearly visible, rather than just seeing a new row appear. The listener uses a new transaction and JPA dirty checking/save; the test does not need to know when the async thread starts or stops, only **the committed, queryable state**. The upsert logic above is minimal and does not guard against two concurrent listeners creating the same record; real systems need idempotency, unique keys, locking/retries, and a proper event publication registry.

## 7. Verifying Architectural Boundaries Before Running the Scenario

`src/test/java/dev/example/shop/ArchitectureVerificationTest.java`:

```java
package dev.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {
    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The project's valid dependency direction is `shipping → orders`: `ShippingListener` imports only `orders.OrderPlaced` from the public API, and `orders` imports no `shipping` implementation. `verify()` catches module cycles, disallowed dependencies per `allowedDependencies`, and cross-module usage of internal APIs.

**Controlled architectural experiment:** temporarily create a `public` type under `orders.internal`, have `ShippingListener` import it directly, and run `ArchitectureVerificationTest`. The verification must turn red; revert the edit to return to the valid design. Never modify `allowedDependencies` just to legalize internal access and never disable verification in CI.

## 8. JUnit Scenario: Waiting Specifically for Post-Commit `READY` State

Place the test at `src/test/java/dev/example/shop/shipping/internal/ShippingStateScenarioTest.java`, i.e., in the **event-receiving module's** package. `DIRECT_DEPENDENCIES` boots both `shipping` and `orders` (its direct dependency), whereas `STANDALONE` boots only `shipping` and cannot inject the real `OrderOperations`. Inject `Scenario` as a JUnit method parameter.

```java
package dev.example.shop.shipping.internal;

import dev.example.shop.orders.OrderOperations;
import dev.example.shop.orders.OrderPlaced;
import dev.example.shop.orders.PlaceOrder;
import dev.example.shop.shipping.ShipmentView;
import dev.example.shop.shipping.ShippingQuery;
import dev.example.shop.shipping.ShippingStatus;
import java.time.Duration;
import java.util.UUID;
import java.util.function.Supplier;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class ShippingStateScenarioTest {
    @Autowired OrderOperations orders;
    @Autowired ShippingQuery shipping;
    @Autowired ShipmentRepository shipments;
    @Autowired JdbcTemplate jdbc;

    @AfterEach
    void cleanCommittedData() {
        // Stimulus/listener commit in separate transactions; must clean up the real DB.
        jdbc.update("delete from shipment_tasks");
        jdbc.update("delete from purchase_orders");
    }

    @Test
    void waitsForReadyStateAfterAsyncListener(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        shipments.saveAndFlush(new ShipmentEntity(orderId, ShippingStatus.PENDING));
        assertThat(shipping.findByOrderId(orderId))
                .map(ShipmentView::status).contains(ShippingStatus.PENDING);

        PlaceOrder command = new PlaceOrder(orderId, "BOOK-01", 2);
        Supplier<UUID> invokeCommand = () -> orders.place(command);

        scenario.stimulate(invokeCommand)
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> shipping.findByOrderId(orderId),
                        found -> found.map(ShipmentView::status)
                                .filter(status -> status == ShippingStatus.READY)
                                .isPresent())
                .andVerify((found, returnedId) -> {
                    assertThat(returnedId).isEqualTo(orderId);
                    assertThat(found).isPresent().get().satisfies(view -> {
                        assertThat(view.orderId()).isEqualTo(orderId);
                        assertThat(view.status()).isEqualTo(ShippingStatus.READY);
                    });
                });
    }

    @Test
    void invalidCommandDoesNotUpdateShipment(PublishedEvents published) {
        UUID orderId = UUID.randomUUID();
        shipments.saveAndFlush(new ShipmentEntity(orderId, ShippingStatus.PENDING));

        assertThatThrownBy(() -> orders.place(new PlaceOrder(orderId, "", 0)))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        assertThat(shipping.findByOrderId(orderId))
                .map(ShipmentView::status).contains(ShippingStatus.PENDING);
        assertThat(published.ofType(OrderPlaced.class)).isEmpty();
        assertThat(jdbc.queryForObject(
                "select count(*) from purchase_orders", Long.class)).isZero();
    }
}
```

**Explanation of each assertion:**

| Checkpoint | Purpose | Bug Caught |
| --- | --- | --- |
| `saveAndFlush(PENDING)` then read back | Fixture exists in DB before command | Test lacks an explicit initial state |
| `stimulate(() -> orders.place(...))` | Calls production command and keeps `returnedId` | Test only fakes an event, skipping order persistence logic |
| `andWaitAtMost(5s)` | Finite wait | Hung or unprocessed listener fails the test clearly |
| `forStateChange(supplier, predicate)` | Polls `shipping.findByOrderId(orderId)` until `READY` | Returning `PENDING` early or matching another order's row |
| `andVerify((found, returnedId) -> ...)` | Cross-checks observed state against invoked command | Wrong status or correlation ID |
| Invalid branch and `PublishedEvents` | No DB update, no `OrderPlaced` published | Side effect happening before validation or emitting spurious events |

Do not put `@Transactional` on the test class assuming both `stimulate` and the listener will roll back automatically: they execute in separate transactions, so the test cleans tables in `@AfterEach` in order. Never run these DB-sharing tests in parallel without isolating per-case data/fixtures and transactions.

## 9. Comparing Wait Conditions and Intentionally Turning Tests Red

`Scenario` accepts a non-empty `Optional` by default; since the fixture already starts in `PENDING`, the following is a **false-positive trap**:

```java
// WRONG for PENDING -> READY requirement: Optional was already present before stimulus.
Supplier<UUID> invokeCommand = () -> orders.place(command);
scenario.stimulate(invokeCommand)
        .andWaitForStateChange(() -> shipping.findByOrderId(orderId))
        .andVerify(found -> assertThat(found).isPresent());
```

The proper condition checks the **expected status value**:

```java
// RIGHT: terminates only when the query reads READY for the matching orderId.
Supplier<UUID> invokeCommand = () -> orders.place(command);
scenario.stimulate(invokeCommand)
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(
                () -> shipping.findByOrderId(orderId),
                found -> found.map(ShipmentView::status)
                        .filter(s -> s == ShippingStatus.READY).isPresent())
        .andVerify(found ->
                assertThat(found).map(ShipmentView::status)
                        .contains(ShippingStatus.READY));
```

The right snippet is an **illustrative variant** of section 8's positive test — do not paste it into the same method and re-trigger the command with the same ID. For `boolean`, `true` is the default completion condition; for integers or non-null DTOs, use a predicate to avoid overly broad defaults. Returned data should be a fresh snapshot/DTO per read rather than a mutable entity still attached to an old persistence context, which can make state comparisons unreliable.

**Fault injection experiments** (temporary edits only, then revert):

1. Remove `shipment.markReady()` in `ShippingListener`: the positive test must time out because the DB stays `PENDING`.
2. Assign `ShippingStatus.PENDING` instead of `READY`: the event is processed yet the predicate fails; the test still times out.
3. Have the listener `throw new IllegalStateException("SIMULATED_FAILURE")` before `repository.save`: the listener transaction rolls back; the state-wait test fails.
4. Change `DIRECT_DEPENDENCIES` to `STANDALONE`: context lacks `OrderOperations`; this failure is distinct from an unhandled-event timeout.
5. In the flawed test at the top of this section, remove `markReady()`: it **can still stay green**, proving an explicit predicate is essential.

When a test times out, inspect async/transaction logs and database rows; never raise timeouts blindly to hide failures. If real processing legitimately takes several seconds, size timeouts to a sensible SLA and use metrics to distinguish slow infrastructure from business failures. Only checking post-commit state answers the problem statement accurately.

## 10. Running Locally and Wiring into the CI Quality Gate

In the demo project with all Java files and Gradle Wrapper created:

```bash
./gradlew test --tests '*ArchitectureVerificationTest'
./gradlew test --tests '*ShippingStateScenarioTest'
./gradlew clean test
```

On Windows PowerShell, use `./gradlew.bat` with the same arguments. CI file in the **demo project** (`.github/workflows/modulith-quality-gate.yml`):

```yaml
name: modulith-quality-gate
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

CI must fail if an invalid dependency appears, the listener does not run, a transaction rolls back, state fails to transition to `READY`, or an invalid command creates side effects. Add Testcontainers matching your target database if you need production-accurate transaction/constraint verification. With real message brokers or an event publication registry, add failure/resubmission tests; **single-process tests** here only prove event receipt and post-commit database state, and do not guarantee cross-process delivery or exactly-once semantics.

## 11. Self-Check Checklist and Extension Path

- [ ] `orders` and `shipping` are two application modules; only `shipping` depends on `orders`' public API.
- [ ] `ArchitectureVerificationTest` runs green, turns red when accessing another module's internal class, and is reverted.
- [ ] Fixture `ShipmentEntity(PENDING)` exists for the exact UUID; before the command, querying returns `PENDING`.
- [ ] `ShippingListener` has `@ApplicationModuleListener` from `org.springframework.modulith.events` and `@EnableAsync` is enabled.
- [ ] `ShippingStateScenarioTest` sits in `shipping.internal` and uses `DIRECT_DEPENDENCIES` to boot real `OrderOperations`.
- [ ] `Scenario` calls the real command via `stimulate`, sets `andWaitAtMost`, and uses `forStateChange` with a `READY` predicate.
- [ ] `andVerify` matches exact status, ID, and command return value.
- [ ] Invalid command publishes no `OrderPlaced`, creates no `purchase_orders`, and leaves shipment `PENDING`.
- [ ] Disabling the update step in the listener makes the state test time out rather than stay green; source code restored.
- [ ] Cleanup runs after committed transactions, and parallel execution is disabled on tests sharing fixtures.
- [ ] `./gradlew clean test` is green and CI runs the same checks.

**Advanced exercises:** turn `PENDING → RESERVED → READY` into an optimistic-locked state machine (`@Version`); add a predicate waiting for `READY` by `orderId` while measuring listener execution count; replay the same event to test idempotency. Keep *verifying event publication* separate from *verifying state commit* when evaluating each test case.

**References:** [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html), [Scenario.When JavaDoc 1.4.x](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.When.html), [StateChangeResult JavaDoc 1.4.x](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.When.StateChangeResult.html), [Working with Application Events](https://docs.spring.io/spring-modulith/reference/1.4/events.html).
