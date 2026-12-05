# Quality Gate for Module Tests and Event Contracts

## 1. Defining the Gate by Evidence, Not by "BUILD SUCCESSFUL"

In a Spring Modulith application, the `orders` team updates order processing; the PR compiles cleanly and `ApplicationModules.verify()` reports zero violations. Even so, a refactor might drop `sku` from `OrderPlaced`, emit the event twice for a single command, or cause a listener to handle the event **before the source transaction commits**. Module architecture remains valid, yet **behavioral and event contracts are broken**.

A quality gate for **module tests and event contracts** must protect observable promises:

- The target module boots with properly scoped collaborators, without arbitrarily loading the entire application.
- Success and failure produce **distinct outcomes and events** per contract.
- Events are published with exact identities, fields, quantities, and no false-success state.
- Post-commit listeners handle events only when transactions commit; rollbacks trigger no corresponding side effects.
- If events are externalized, wire schema/type/version and keys are tested separately.
- CI **actually runs the mandatory tests**, never silently passing when filters match nothing, tests are `@Disabled`, or tests are excluded.

This lesson belongs to the **CI and quality gates** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`: building skills to verify architectural boundaries with `ApplicationModules`, practice `@ApplicationModuleTest`, test events, databases, and integrations, and turn that evidence into regression-blocking gates. Here, the focus is **selecting the right module and event tests, then turning them into required checks in CI**.

### Contract Matrix for the Example

| ID | Commitment | Test That Must Turn Red on Regression |
| --- | --- | --- |
| `MOD-01` | `orders` receives public API `inventory.StockCheck` via test double in `STANDALONE` | `OrdersModuleContractTest` |
| `MOD-02` | In-stock SKU → returns `true` and emits exactly one `OrderPlaced` with exact fields | `OrdersModuleContractTest` |
| `MOD-03` | Out-of-stock SKU or invalid input → emits no `OrderPlaced` | `OrdersModuleContractTest` |
| `INT-01` | `orders` collaborates properly with real `inventory` implementation | `OrdersInventoryEventContractTest` |
| `EVT-01` | Listener processes `OrderPlaced` **after commit**, ignoring rolled-back transaction events | `OrderPlacedListenerEventContractTest` |
| `WIRE-01` | External V1 event preserves literal type/version, identity, and payload | `OrderPlacedWireContractTest` |
| `ARCH-01` | No internal API imports, no dependency cycles | `ModuleArchitectureTest` |
| `CI-01` | Every mandatory contract test executes and is not skipped | Gradle filter + JUnit XML check in CI |

**Evidence boundaries:** `PublishedEvents` proves a domain event was published inside the Spring context; listener tests prove in-JVM handling per transaction phase; wire mapper tests prove the intended outbound format. **None of those three by itself proves Kafka received the message.** When broker delivery is a commitment, dedicated producer/broker integration tests are required.

## 2. Small Production Sample with Real Module Boundaries

Example using Java 17+, Spring Boot 3.x, and compatible Spring Modulith, with three application modules `inventory`, `orders`, and `notifications`:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── StockCheck.java
│   └── internal/InMemoryStockCheck.java
├── orders/
│   ├── package-info.java
│   ├── OrderPlaced.java
│   ├── OrderPlacementService.java
│   └── internal/OrderPlacedWireMapper.java
└── notifications/
    ├── package-info.java
    ├── NotificationInbox.java
    └── internal/
        ├── InMemoryNotificationInbox.java
        └── OrderPlacedListener.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── orders/
│   ├── OrdersModuleContractTest.java
│   ├── OrdersInventoryEventContractTest.java
│   └── OrderPlacedWireContractTest.java
└── notifications/OrderPlacedListenerEventContractTest.java
```

```mermaid
flowchart LR
    I["inventory · public StockCheck"]
    O["orders · OrderPlacementService"]
    E["orders · OrderPlaced"]
    N["notifications · listener"]
    W["orders.internal · wire mapper"]
    O -->|"reads StockCheck"| I
    O -->|"publishes"| E
    N -->|"consumes Java event"| E
    W -->|"maps event"| E
```

Valid dependencies: `orders → inventory` and `notifications → orders`. `orders` **does not** import `notifications`, avoiding dependency cycles.

Application root:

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

`inventory` module API:

```java
// src/main/java/com/example/shop/inventory/StockCheck.java
package com.example.shop.inventory;

public interface StockCheck {
    boolean available(String sku, int quantity);
}
```

Real implementation inside `inventory.internal`:

```java
// src/main/java/com/example/shop/inventory/internal/InMemoryStockCheck.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockCheck;
import org.springframework.stereotype.Service;

@Service
class InMemoryStockCheck implements StockCheck {
    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-1".equals(sku)
            && quantity > 0
            && quantity <= 5;
    }
}
```

Domain event of `orders`:

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    String orderId,
    String sku,
    int quantity
) {
}
```

Service in the `orders` module:

```java
// src/main/java/com/example/shop/orders/OrderPlacementService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockCheck;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPlacementService {

    private final StockCheck stock;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(
            StockCheck stock,
            ApplicationEventPublisher events) {
        this.stock = stock;
        this.events = events;
    }

    @Transactional
    public boolean place(String orderId, String sku, int quantity) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid order command");
        }

        if (!stock.available(sku, quantity)) {
            return false;
        }

        events.publishEvent(new OrderPlaced(
            UUID.randomUUID(), orderId, sku, quantity));
        return true;
    }
}
```

Dependency declaration:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

**Intentional design limitations:** the service does not persist orders to a database yet and has no idempotency registry. `@Transactional` only illustrates transaction phases when tests supply a `PlatformTransactionManager`; **it does not prove durable order persistence**. `UUID.randomUUID()` generates a fresh identity per call; production must persist the identity of **a business transition** so replays do not mint new IDs. The goal of this example is testing publication contracts and gates, not finishing a checkout workflow.

## 3. Module Contract Test: Running the Real Service, Mocking Only External Ports

An `@ApplicationModuleTest` in the `orders` package normally bootstraps the target module in `STANDALONE` mode. It does not load `inventory.internal.InMemoryStockCheck`; it replaces public port `StockCheck` with `@MockitoBean`. **Never mock `OrderPlacementService`**, since that is the code under protection.

```java
// src/test/java/com/example/shop/orders/OrdersModuleContractTest.java
package com.example.shop.orders;

import com.example.shop.inventory.StockCheck;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest
class OrdersModuleContractTest {

    @Autowired
    OrderPlacementService orders;

    @MockitoBean
    StockCheck stock;

    @Test
    void mod02_publishesOneEventWithExactPayload(
            PublishedEvents events) {

        given(stock.available("SKU-1", 2)).willReturn(true);

        assertThat(orders.place("ORD-1", "SKU-1", 2)).isTrue();

        assertThat(events.ofType(OrderPlaced.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.eventId()).isNotNull();
                assertThat(event.orderId()).isEqualTo("ORD-1");
                assertThat(event.sku()).isEqualTo("SKU-1");
                assertThat(event.quantity()).isEqualTo(2);
            });
    }

    @Test
    void mod03_doesNotPublishWhenUnavailable(
            PublishedEvents events) {

        given(stock.available("SKU-X", 2)).willReturn(false);

        assertThat(orders.place("ORD-2", "SKU-X", 2))
            .isFalse();

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }

    @Test
    void mod03_invalidInputDoesNotCallInventory(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.place("", "SKU-1", 2))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(stock);
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

### Which Assertions Matter?

- `singleElement()` enforces **exactly one event**, not merely `isNotEmpty()`.
- Asserting each field protects the public event contract; refactoring away `quantity` fails the test or fails compilation.
- Unavailable and invalid branches prevent **false-positive success events**.
- `verifyNoInteractions(stock)` specifically checks that validation runs before calling the port; this assertion adds value because the `quantity`/`orderId` precondition is owner-defined.
- The test mocks the cross-module API so CI doesn't need to boot the full inventory adapter for every module test.

**Transaction manager requirement:** because the service has `@Transactional`, the context needs a `PlatformTransactionManager`. The test dependencies in section 8 include JDBC/H2 to illustrate transaction phases. In production setups that already have a JPA/DataSource transaction manager, use the real configuration rather than introducing a competing manager. If a real use case needs no transaction, omit `@Transactional` and test transactions in a separate flow, updating `AFTER_COMMIT` expectations accordingly.

`@MockitoBean` belongs to Spring Framework 6.2+; older stacks may need the matching Spring Boot `@MockBean`. Pick one consistent version rather than mixing annotations from two generations.

### What This Module Test Does Not Prove

It does not prove the real `inventory` implementation works, the `notifications` listener fired, SQL data committed, or a broker acknowledged. That is why we **separate collaboration gates from event-consumer gates**, instead of pulling the entire application into every module test.

## 4. Module Integration: Don't Just Let Two Mock Sets Agree

When two modules belong to the same modulith, a `DIRECT_DEPENDENCIES` test proves `orders` calls the real `inventory` implementation. Do not add `@MockitoBean StockCheck` in this test.

```java
// src/test/java/com/example/shop/orders/
// OrdersInventoryEventContractTest.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersInventoryEventContractTest {

    @Autowired
    OrderPlacementService orders;

    @Test
    void int01_realStockAcceptsAndPublishes(
            PublishedEvents events) {

        assertThat(orders.place("ORD-IT-1", "SKU-1", 2))
            .isTrue();

        assertThat(events.ofType(OrderPlaced.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-IT-1");
                assertThat(event.sku()).isEqualTo("SKU-1");
                assertThat(event.quantity()).isEqualTo(2);
            });
    }

    @Test
    void int01_realStockRejectsUnknownSku(
            PublishedEvents events) {

        assertThat(orders.place("ORD-IT-2", "MISSING", 1))
            .isFalse();

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

Because `orders` directly depends on `inventory.StockCheck`, `DIRECT_DEPENDENCIES` loads the target module and its direct dependencies per the Spring Modulith model. `notifications` is a consumer of `orders`, **not a dependency of `orders`**, so its listener is not necessarily in this module test's context.

| Test | `OrderPlacementService` | `StockCheck` | What It Proves |
| --- | --- | --- | --- |
| `OrdersModuleContractTest` | Real | Mocked API | Caller module validates input and publishes properly |
| `OrdersInventoryEventContractTest` | Real | Real implementation | Both modules collaborate properly |
| `OrderPlacedListenerEventContractTest` | Real in full context | Real implementation | Listener reacts properly after commit/rollback |

When the real `inventory` uses a database/HTTP, this test must provide matching infrastructure or a clearly defined test fixture. Never switch `DIRECT_DEPENDENCIES` to `ALL_DEPENDENCIES` merely because an unrelated internal bean was missing; identify the true dependency and test scope instead.

**Note:** both tests above verify only **domain publication** via `PublishedEvents`. They do not guard listener completion timing or consumer side effects.

## 5. Consumer-Side Event Contract: Proving AFTER_COMMIT and Rollback

A complete in-JVM event contract needs more than "publisher called `publishEvent`". If `notifications` may only notify after the order transaction commits, test **the listener's phase** in an integration test with a real transaction manager.

### 5.1. Consumer Bean and Observable State

Sample in-memory inbox for test observation, **not a durable notification system**:

```java
// src/main/java/com/example/shop/notifications/NotificationInbox.java
package com.example.shop.notifications;

import com.example.shop.orders.OrderPlaced;

public interface NotificationInbox {
    void record(OrderPlaced event);
    boolean containsOrder(String orderId);
}
```

```java
// src/main/java/com/example/shop/notifications/internal/
// InMemoryNotificationInbox.java
package com.example.shop.notifications.internal;

import com.example.shop.notifications.NotificationInbox;
import com.example.shop.orders.OrderPlaced;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
class InMemoryNotificationInbox implements NotificationInbox {

    private final ConcurrentMap<String, OrderPlaced> recorded =
        new ConcurrentHashMap<>();

    @Override
    public void record(OrderPlaced event) {
        recorded.putIfAbsent(event.orderId(), event);
    }

    @Override
    public boolean containsOrder(String orderId) {
        return recorded.containsKey(orderId);
    }
}
```

Synchronous post-commit listener using Spring Framework's standard annotation:

```java
// src/main/java/com/example/shop/notifications/internal/
// OrderPlacedListener.java
package com.example.shop.notifications.internal;

import com.example.shop.notifications.NotificationInbox;
import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderPlacedListener {

    private final NotificationInbox inbox;

    OrderPlacedListener(NotificationInbox inbox) {
        this.inbox = inbox;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        inbox.record(event);
    }
}
```

Declare the valid dependency direction `notifications → orders`:

```java
// src/main/java/com/example/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.shop.notifications;
```

Here we choose **synchronous `@TransactionalEventListener`** to assert the phase deterministically. If production uses Spring Modulith's `@ApplicationModuleListener` (typically combining async execution and a separate transaction), never write synchronous assertions assuming the listener has finished: await the business condition via `Scenario`/Awaitility with a timeout, and test the publication registry/recovery against the real dependencies/backend.

### 5.2. JUnit Integration Running a Real Transaction Commit

Place the test in `notifications`, using the full Spring context, a `PlatformTransactionManager`, and `TransactionTemplate`. Do **not** annotate the test class with an outer `@Transactional`, which would cause Spring Test to roll back after each method and prevent `AFTER_COMMIT` callbacks from firing.

```java
// src/test/java/com/example/shop/notifications/
// OrderPlacedListenerEventContractTest.java
package com.example.shop.notifications;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.OrderPlacementService;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class OrderPlacedListenerEventContractTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    NotificationInbox inbox;

    @Autowired
    PlatformTransactionManager transactionManager;

    @Test
    void evt01_listenerHandlesEventAfterCommit() {
        String orderId = "ORD-COMMIT-" + UUID.randomUUID();

        // OrderPlacementService uses @Transactional;
        // method returns after the transaction commits.
        assertThat(orders.place(orderId, "SKU-1", 2))
            .isTrue();

        assertThat(inbox.containsOrder(orderId)).isTrue();
    }

    @Test
    void evt01_rolledBackEventIsNotHandled() {
        String orderId = "ORD-ROLLBACK-" + UUID.randomUUID();
        var transactions =
            new TransactionTemplate(transactionManager);

        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, "SKU-1", 2));
            assertThat(inbox.containsOrder(orderId)).isFalse();

            status.setRollbackOnly();
        });

        assertThat(inbox.containsOrder(orderId)).isFalse();
    }
}
```

**What the test accurately proves:**

- In the commit test, the service runs through the Spring proxy, the transaction manager commits, and the listener receives the event in `AFTER_COMMIT` before the synchronous call finishes.
- In the rollback test, the event is published **inside an active transaction** yet never handled by the `AFTER_COMMIT` listener.
- `NotificationInbox` is only an in-memory consumer state, so the test does not prove an email was sent or a database persisted durably.
- The test does not confirm the publisher serialized/sent the payload to Kafka; that is a separate contract.

**Prerequisite:** the test runtime must have a real transaction manager, such as the `spring-boot-starter-jdbc` and H2 dependencies in section 8. If the production service isn't invoked through a proxy or has no active transaction, default `AFTER_COMMIT` callbacks may **never run**; this is a contract bug to catch, not a reason to blindly enable `fallbackExecution`.

**Especially with a real DB:** `AFTER_COMMIT` does not mean a consumer-side JPA repository committed a new transaction. When a listener writes to a database post-commit, define transaction propagation carefully and verify data in a separate transaction. This example writes to a `ConcurrentMap` and does not simulate notification DB commits.

## 6. Wire Events Are Another Contract Requiring Regression Tests

When `OrderPlaced` is externalized to Kafka/RabbitMQ/HTTP, independently deployed consumers do not read Java records directly. They depend on **logical type, version, identity, routing, and payload**. Never let Java package refactors silently rename events on the wire.

Illustrative V1 mapper:

```java
// src/main/java/com/example/shop/orders/internal/
// OrderPlacedWireMapper.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedWireMapper {

    public static final String TYPE =
        "shop.orders.order-placed";

    public WireEventV1 toV1(OrderPlaced event) {
        return new WireEventV1(
            TYPE,
            1,
            event.eventId().toString(),
            event.orderId(),
            event.sku(),
            event.quantity());
    }

    public record WireEventV1(
        String type,
        int schemaVersion,
        String eventId,
        String orderId,
        String sku,
        int quantity
    ) {
    }
}
```

JUnit needs no broker to verify the **mapping contract**:

```java
// src/test/java/com/example/shop/orders/
// OrderPlacedWireContractTest.java
package com.example.shop.orders;

import com.example.shop.orders.internal.OrderPlacedWireMapper;
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderPlacedWireContractTest {

    private final OrderPlacedWireMapper mapper =
        new OrderPlacedWireMapper();

    @Test
    void wire01_keepsV1TypeVersionAndPayload() {
        var id = UUID.fromString(
            "1b2bb5da-6de6-4279-b92b-a3c8b9052841");

        var domain = new OrderPlaced(
            id, "ORD-1", "SKU-1", 2);

        var wire = mapper.toV1(domain);

        assertThat(wire.type())
            .isEqualTo("shop.orders.order-placed");
        assertThat(wire.schemaVersion()).isEqualTo(1);
        assertThat(wire.eventId()).isEqualTo(id.toString());
        assertThat(wire.orderId()).isEqualTo("ORD-1");
        assertThat(wire.sku()).isEqualTo("SKU-1");
        assertThat(wire.quantity()).isEqualTo(2);

        assertThat(mapper.toV1(domain)).isEqualTo(wire);
    }
}
```

This test locks down **the DTO mapper's shape and semantics**, not yet JSON/Avro/Protobuf bytes or topic/key routing. If production producers use Jackson, Schema Registry, or routing DSLs, add tests with **real serializers + golden fixtures/schemas**, plus broker integration for routing/acks. If consumers deploy separately, run the consumer's reader against V1 fixtures and enforce V2 forward/backward compatibility policies.

### Never Confuse Four Levels of Event Proof

| Test | Evidence | Not Yet Proven |
| --- | --- | --- |
| `PublishedEvents` in module test | Module emits domain event accurately and completely | Listener ran; transaction committed; broker acknowledged |
| `@TransactionalEventListener(AFTER_COMMIT)` test | In-JVM listener handles after commit, ignores rollback | Broker delivery, distributed exactly-once |
| `OrderPlacedWireContractTest` | V1 mapper keeps type/version/payload | Serializer bytes, Kafka topic/key |
| Broker/consumer integration | Message traverses broker, consumer reader handles per test | Every failure/replay outside tested scenarios |

**Never declare an "event contract PASS" gate backed only by `verify(kafkaTemplate).send(...)`.** A method call is not an acknowledgement and does not protect consumer schemas.

## 7. Companion Architecture Gate: Module Tests Don't Guard the Dependency Graph

Modules `orders`, `inventory`, and `notifications` form a one-way graph per section 2. If any class in `inventory.internal` imports `orders.OrderPlaced` while `orders` already imports `inventory.StockCheck`, the graph has a cycle even while every mocked event behavior test stays green.

Therefore, add a standalone architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesDeclaredModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test is **pure JUnit**, without `@SpringBootTest`, to verify architecture. In CI, run it early in a separate lane or within required tests. `verify()` catches violations recognized by Spring Modulith's model: dependencies violating `allowedDependencies`, internal API access, or dependency cycles.

Never replace `ApplicationModules.verify()` with "green context load"; beans can still initialize even when a public class from `internal` is imported illegally. Nor can architecture tests replace behavioral tests: a valid dependency graph does not prove `OrderPlaced.quantity` is accurate.

### Choosing CI Priorities

| Gate | Goal | Recommendation |
| --- | --- | --- |
| Architecture | Catch broken graphs right away | Required, run early |
| Module contract | Catch broken behavior and false-positive events | Required on PRs |
| Direct dependency integration | Catch drift between caller and real provider | Required on PRs if cost is moderate |
| AFTER_COMMIT listener | Catch phase/rollback bugs | Required for critical events |
| Wire mapper/schema | Catch renamed types/versions/fields | Required when externalized events have consumers |
| Broker/DB durability | Catch lost messages/duplicates/SQL commits | Required pre-release per risk; never pretend module tests replace this |

Split lanes to save time, without removing critical checks from the **mandatory path before merge/release** defined by policy.

## 8. Gradle: Dedicated Task and Test Discovery Must Not Silently Vanish

Sample **single-project Gradle Groovy DSL** with Java/Spring Boot plugins and `test` source set. Create a task running the exact four contract classes:

```groovy
// build.gradle — addition using compatible BOM/versions.

dependencies {
    implementation(
        'org.springframework.modulith:spring-modulith-starter-core')

    testImplementation(
        'org.springframework.boot:spring-boot-starter-test')
    testImplementation(
        'org.springframework.modulith:spring-modulith-starter-test')

    // For transaction phase test in section 5.
    testImplementation(
        'org.springframework.boot:spring-boot-starter-jdbc')
    testRuntimeOnly('com.h2database:h2')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}

tasks.register('moduleEventContractTest', Test) {
    group = 'verification'
    description =
        'Run required module and event contract tests'

    dependsOn tasks.named('testClasses')
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    filter {
        includeTestsMatching(
            'com.example.shop.orders.OrdersModuleContractTest')
        includeTestsMatching(
            'com.example.shop.orders.OrdersInventoryEventContractTest')
        includeTestsMatching(
            'com.example.shop.notifications.OrderPlacedListenerEventContractTest')
        includeTestsMatching(
            'com.example.shop.orders.OrderPlacedWireContractTest')

        failOnNoMatchingTests = true
    }

    reports {
        junitXml.required = true
        html.required = true
    }
}

tasks.named('check') {
    dependsOn tasks.named('moduleEventContractTest')
}
```

**Critical note on filters:** `failOnNoMatchingTests=true` guards against **zero tests matching**, yet it **does not guarantee each of the four `includeTestsMatching` classes ran** if others still match. Hence CI must inspect the JUnit XML report **for every mandatory class**, not just a `BUILD SUCCESSFUL` line.

### Running on a Developer Machine

```bash
./gradlew --no-daemon moduleEventContractTest
```

By default, Gradle writes task reports to:

```text
build/test-results/moduleEventContractTest/
build/reports/tests/moduleEventContractTest/
```

Paths may differ in multi-project builds or when report directories are overridden. `./gradlew check` also includes this task via `dependsOn`; if the default `test` task also runs those classes, you may see some tests run twice. You can separate test suites as cost grows, **but never drop all contract tests from required gates**.

### What Is the H2 Dependency For Here?

The sample code is largely in-memory. JDBC/H2 in **test runtime** provides a `PlatformTransactionManager` so `@Transactional` and `AFTER_COMMIT` listeners have a real transaction in the test. It **does not** prove durability of orders or notifications. If production uses JPA/PostgreSQL and the event publication registry, add tests with production-compatible schemas/transactions/backends, typically via Testcontainers.

If your Spring Boot stack is incompatible with `@MockitoBean`, adjust annotations/dependencies to the right version. **Do not run Gradle or edit build files as part of authoring this lesson**; these configuration snippets are examples to apply in your study project.

## 9. GitHub Actions: Required Check with Per-Class Evidence

The workflow below runs module/event contracts before the full test lane. It uses no `continue-on-error` or `-x test`. The key step is **Verify each required contract**: each class must produce JUnit XML, execute tests, and have zero skipped tests.

```yaml
# Example .github/workflows/modulith-contract-gate.yml
name: Modulith module and event contract gate

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  module-event-contracts:
    name: Module and event contract gate
    runs-on: ubuntu-latest
    timeout-minutes: 25

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Run module and event contract tests
        run: >
          ./gradlew --no-daemon --console=plain
          moduleEventContractTest

      - name: Verify each required contract executed
        shell: bash
        run: |
          for klass in \
            com.example.shop.orders.OrdersModuleContractTest \
            com.example.shop.orders.OrdersInventoryEventContractTest \
            com.example.shop.notifications.OrderPlacedListenerEventContractTest \
            com.example.shop.orders.OrderPlacedWireContractTest; do
            file="build/test-results/moduleEventContractTest/TEST-$klass.xml"
            test -s "$file"
            grep -Eq 'tests="[1-9][0-9]*"' "$file"
            grep -q 'skipped="0"' "$file"
            grep -q 'failures="0"' "$file"
            grep -q 'errors="0"' "$file"
          done

      - name: Preserve evidence after success or failure
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: module-event-contract-reports
          path: |
            build/test-results/moduleEventContractTest/
            build/reports/tests/moduleEventContractTest/
          if-no-files-found: warn
          retention-days: 7

  full-tests:
    name: Full JUnit and integration suite
    needs: module-event-contracts
    runs-on: ubuntu-latest
    timeout-minutes: 40

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Run application test suite
        run: ./gradlew --no-daemon --console=plain test
```

### Which "False Greens" Does This Gate Block?

| Situation | What Must Happen |
| --- | --- |
| Test class renamed while another class still matches | Evidence step FAILS due to missing required class XML |
| Entire test filter matches nothing | Gradle task FAILS via `failOnNoMatchingTests` |
| One test marked `@Disabled` | XML `skipped>0`; evidence step FAILS |
| Event assertion fails | Gradle task FAILS; artifact contains failure details |
| Test reports disabled/missing | Evidence step FAILS |
| Listener bean not registered | `AFTER_COMMIT` integration assertion FAILS |
| Task has `enabled=false` | No fresh XML on clean runner; evidence FAILS |
| Test task FAILS yet artifact needed for debugging | `if: always()` uploads reports when available |

**Limitation of `grep`:** this syntax fits Gradle's single-class JUnit XML in the demo project. With report aggregators or custom runners, use an XML parser counting test cases and statuses rather than relying on grep. A test class with many methods can have skipped methods; `skipped="0"` at the testsuite level blocks that case.

**Mandatory step outside YAML:** configure the **Module and event contract gate** job as a **required status check** in GitHub branch rulesets/protection. Workflow YAML alone does not block PRs if the repository doesn't require the job. Run the workflow on every protected pull request, without adding path filters that skip changes to sources, package metadata, or test configs.

When adding a separate architecture gate, run `ModuleArchitectureTest` before this job and mark it as a matching required check. Do not fold `ApplicationModules.verify()` into a heavy `@SpringBootTest` just to save one job name.

## 10. Negative Drills, Failure Triage, and Handoff Checklist

To evaluate the gate, **intentionally break a promise** on a test branch, observe the red build, and revert. Don't wait for an accidental regression to strike.

### Mandatory Drill Matrix

| Drill | Mutation | Gate That Must Turn Red |
| --- | --- | --- |
| **M1** | In `OrderPlacementService`, remove `events.publishEvent(...)` | `OrdersModuleContractTest` |
| **M2** | Publish the same `OrderPlaced` twice for one call | `singleElement()` in module contract |
| **M3** | Publish event even when `stock.available(...)` is false | Negative module test |
| **M4** | Hardcode `quantity=1` in the event | Payload assertions |
| **M5** | `InMemoryStockCheck` returns true for unknown SKU | `OrdersInventoryEventContractTest` |
| **M6** | Change listener from `AFTER_COMMIT` to `BEFORE_COMMIT` | Rollback-phase integration if listener causes immediate side effects |
| **M7** | Change `OrderPlacedWireMapper.TYPE` or version from 1 to 2 | `OrderPlacedWireContractTest` |
| **M8** | Add import from `inventory.internal` into `orders` | `ModuleArchitectureTest` |
| **M9** | Add `@Disabled` to a contract test | CI per-class XML evidence |
| **M10** | Rename a test class without updating Gradle filter | CI per-class XML evidence |

**Note on M6:** if you only switch the listener to `BEFORE_COMMIT` without adjusting the test and the listener writes to a transaction-participating resource, rollback may erase the side effect, keeping the final assertion false. To clearly prove phase ordering, use a **non-transactional probe** or assert invocation timing during the transaction, not merely counting DB rows post-rollback. With the example's `ConcurrentMap` inbox, `BEFORE_COMMIT` writes outside the transaction, so the rollback case catches it immediately. If switching to a JPA inbox, adjust the test design to distinguish callback invocation from post-rollback final state.

### Triage When CI Fails

1. **Missing JUnit XML:** check Gradle filters, task `enabled`, source sets, test discovery, report paths, and CI event triggers.
2. **Context fails in `STANDALONE`:** is the missing bean inside the target module or a public port of another module? Mock only true boundaries; never load the whole app needlessly.
3. **Wrong `PublishedEvents`:** check which fields, counts, and business branches failed; never add `Thread.sleep` for synchronous publication.
4. **`DIRECT_DEPENDENCIES` fails:** inspect the real `inventory` implementation and its config; don't blame Mockito stubs since this test uses none.
5. **`AFTER_COMMIT` listener doesn't fire:** check transaction manager, `@Transactional` proxy, whether the transaction committed or rolled back, and whether the listener is in the context.
6. **Listener fires too early/flakily:** verify whether synchronous `@TransactionalEventListener` or async `@ApplicationModuleListener` is used; for async, await conditions with timeouts and inspect context/fixtures.
7. **Wire V1 fails:** inspect mapper/serializer and version changes; never update expected values to match new code if V1 consumers still rely on the old contract.
8. **Architecture FAILS:** inspect the offending import/type or cycle; never expand `allowedDependencies` just to silence the warning.
9. **CI job is green yet not required:** fix branch rulesets; an optional green job is not a quality gate.
10. **Flaky test:** fix races/isolation; never use infinite retries to turn failures into clean passes.

### Definition of Done Checklist

- [ ] Every contract has an owner, ID, given/when/then, and JUnit test name.
- [ ] Module tests run real services and mock only cross-module ports.
- [ ] Success paths assert **exactly one event** and complete payloads.
- [ ] Business failures/invalid inputs assert **zero success events**.
- [ ] `DIRECT_DEPENDENCIES` test exists without mocking the real provider.
- [ ] Critical event consumers are tested under proper transaction phases and rollbacks.
- [ ] Never conflate `PublishedEvents`, after-commit handling, wire mapping, and broker acknowledgements.
- [ ] Externalized events have type/schema-version/payload tests and consumer reader checks where needed.
- [ ] `ApplicationModules.verify()` remains an independent required architecture gate.
- [ ] Gradle tasks select the right classes; zero silent zero-test PASSES.
- [ ] CI inspects JUnit XML **per class** and rejects skipped tests.
- [ ] Gate is a required branch check; no `continue-on-error` or `-x`.
- [ ] Artifacts suffice for investigation without containing tokens or PII.
- [ ] Negative drills M1–M10 were tested on a temporary branch and reverted.
- [ ] When using real DBs/brokers, integration tests match actual durability/delivery commitments.

**Remember:** a quality gate for module and event contracts is more than running `@ApplicationModuleTest`. You must **assert what the module promises**, **test failure branches**, **separate publication from post-commit handling and wire format**, and **force CI to prove every mandatory test actually executed**. Combining `ApplicationModules.verify()`, module tests, event-phase/integration tests, and required CI checks ensures a small mistake breaking an API, event, or module boundary is caught **before merge**, instead of after consumers break.
