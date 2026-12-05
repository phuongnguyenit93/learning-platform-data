# Separating Fast Structural Tests from Slow Integration Tests

## 1. Separate by Kind of Evidence, Not Just Execution Seconds

A tiny change in a Spring Modulith application—such as `orders` importing a class from `inventory.internal`—can violate module boundaries without **needing a database, application context, or broker** to detect. If that check lives inside `@SpringBootTest`, every architectural tweak has to wait for context bootstrapping, migrations, and possibly Testcontainers—cost wholly unrelated to the defect being caught.

Conversely, a passing `ApplicationModules.verify()` test **does not prove** that `OrderRepository` was created by Spring Data JPA, that the real `StockAvailability` bean wires properly, that a transaction commits, or that `OrderSubmitted` traveled through Spring's event publisher.

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, the goal is verifying architectural boundaries via `ApplicationModules` and module dependency rules, practicing `@ApplicationModuleTest` for events, databases, and integration, and combining CI quality gates to prevent invalid dependencies and regressions. This lesson belongs to the **Performance tests** chapter and directly addresses **“Separating Fast Structural Tests from Slow Integration Tests.”**

**Rule:** Choose **the cheapest test tier capable of delivering the right evidence**, while never using a cheap test to infer something only a real integration test can prove.

| Classification axis | Structural test | Integration test |
| --- | --- | --- |
| **Core question** | Do modules obey the dependency graph and API boundaries? | Does Spring bootstrap the right beans and execute transactions/DB/events properly? |
| **Example** | `ApplicationModules.of(ShopApplication.class).verify()`. | `@ApplicationModuleTest`, real JPA repositories, `PublishedEvents`. |
| **Spring ApplicationContext?** | **Not needed** for the structural example below. | **Yes**, bootstraps module or application scope. |
| **DB/broker?** | No, when verifying module structure alone. | Depends on contract; real DB for persistence, broker for externalization. |
| **Primary failure types** | Module cycles, internal imports, invalid `allowedDependencies`. | Missing beans, SQL/migrations, rollbacks, wiring, listeners/transport. |
| **Typical cost** | No Spring context/DB startup; usually low. | Context scan/bean creation, migrations, containers, and I/O. |
| **Conclusions you cannot infer** | That context starts up, DB commits, or listeners finish. | That architecture is valid merely because a happy path passes. |

“Fast” and “slow” are **measured properties of a suite**, not fixed framework speed guarantees. `ApplicationModules.verify()` still analyzes the classpath/bytecode and may trigger additional jMolecules/ArchUnit rules depending on the classpath. Conversely, a small `@ApplicationModuleTest` hitting the context cache can run fairly quickly on warm passes. Even so, **not requiring a Spring context** remains the key boundary reserving structural checks for early feedback.

### Diagram of the Two Verification Paths

~~~mermaid
flowchart TD
    C["Java / module dependency change"] --> S["Structural gate: JUnit + ApplicationModules.verify"]
    S -->|"PASS"| I["Integration gate: @ApplicationModuleTest"]
    S -->|"FAIL"| F["Fix import / cycle / allowedDependencies"]
    I -->|"PASS"| E["Full wiring / DB / event / external integration by risk"]
    I -->|"FAIL"| D["Fix Spring bean / transaction / database / listener"]
~~~

An effective workflow is **fail fast**: if architecture is broken, there is no reason to pay integration infrastructure costs just to discover a PR is ineligible. Once structural checks pass, integration tests supply runtime evidence. Both gates can run in parallel when total wall-clock time matters more than saving compute; to actually save CI compute, make integration depend on the fast gate.

## 2. Structural Tests with `ApplicationModules.verify()`: Zero Spring Context Needed

Assume the application's root package is `com.example.shop`:

~~~text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── api
│   │   ├── StockAvailability.java
│   │   └── package-info.java
│   └── internal
│       └── StockRepository.java
└── orders
    ├── OrderService.java
    ├── package-info.java
    ├── events
    │   ├── OrderSubmitted.java
    │   └── package-info.java
    └── internal
        ├── OrderEntity.java
        └── OrderRepository.java
~~~

The `inventory` module publishes an API that `orders` is allowed to use:

~~~java
// com/example/shop/inventory/api/StockAvailability.java
package com.example.shop.inventory.api;

import java.util.UUID;

public interface StockAvailability {
    boolean isAvailable(UUID skuId, int quantity);
}
~~~

~~~java
// com/example/shop/inventory/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
~~~

The `orders` module restricts its dependencies:

~~~java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory :: api")
package com.example.shop.orders;
~~~

Structural verification **needs no** `@SpringBootTest`, `@Autowired`, `@ApplicationModuleTest`, datasource, or `@MockitoBean`:

~~~java
// src/test/java/com/example/shop/ModuleStructureTests.java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("structural")
class ModuleStructureTests {

    @Test
    void moduleDependenciesFollowPublishedBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This is a plain JUnit 5 test: `ApplicationModules` reads the application module model and verifies structural rules without **bootstrapping a Spring `ApplicationContext`**. `verify()` throws an exception upon violations. Core rule groups include:

- No dependency cycles between application modules.
- No access to types inside another module's **internal packages** unless published via public API/named interfaces (with exceptions under open-module models).
- Adherence to `@ApplicationModule(allowedDependencies = ...)` when declared.
- Optional additional rules when jMolecules/ArchUnit integrations are on the classpath.

### 2.1. A Structural Mutation Must Turn the Test Red

Suppose a developer replaces `StockAvailability` with the internal repository:

~~~java
// WRONG: class in orders imports an inventory implementation detail.
import com.example.shop.inventory.internal.StockRepository;
~~~

From JPA's perspective, the code may still compile; from Spring Modulith's perspective, this is an **architecturally illegal dependency path**. `ModuleStructureTests` must fail due to accessing an unpublished type and/or violating `allowedDependencies`.

Likewise, if `orders` is permitted to call `inventory :: api` yet imports `billing.api.PaymentGateway` without an allowed dependency, the structural gate must catch it—even if a full `@SpringBootTest` happens to have all beans available to boot.

**Key evidence:** The test detects *the structural violation itself*, without sending HTTP requests, rolling back transactions, or inspecting DB state.

### 2.2. A Structural Error Is Not a Bootstrap Error

Do not “fix” a structural violation by adding:

~~~java
@MockitoBean StockRepository inventoryRepository;
~~~

Mocking only replaces a bean inside the Spring context; the compile-time dependency from `orders` to `inventory.internal.StockRepository` remains. The real fix is **going through `inventory.api.StockAvailability`**, publishing a valid named interface if genuinely warranted, or adjusting module design.

Another misconception: slapping `@ApplicationModuleTest` onto `ModuleStructureTests` makes it “stronger.” That merely adds bootstrap overhead and blurs the structural check into a hard-to-diagnose hybrid; **there is zero technical reason to start a context just to invoke `verify()`**.

### 2.3. Why Not Merge It into Other Unit Tests?

You can run structural and unit tests inside the same Gradle `test` task since neither needs a Spring context, yet keep **a separate class** and `@Tag("structural")` so you can:

1. Immediately tell whether a change broke architecture or a business rule.
2. Run structural checks standalone for instant feedback.
3. Track structural gate duration independently from the unit suite.
4. Ensure Gradle/CI configs **never skip** structural tests.

## 3. Integration Tests: Verifying Runtime Behavior Invisible to Structural Tests

To draw a sharp distinction, use **the exact same `orders`/`inventory` system** to write a test with a different goal: when stock suffices, does the Spring-managed `OrderService` save `OrderEntity` and publish `OrderSubmitted` correctly?

This is where `@ApplicationModuleTest`, JPA, and transactions **are required**.

### 3.1. Minimal Use-Case Code

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.UUID;

@Entity
@Table(name = "shop_orders")
public class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "sku_id", nullable = false)
    private UUID skuId;

    @Column(nullable = false)
    private int quantity;

    protected OrderEntity() {} // For JPA.

    public OrderEntity(UUID id, UUID skuId, int quantity) {
        this.id = id;
        this.skuId = skuId;
        this.quantity = quantity;
    }

    public UUID getId() { return id; }
    public UUID getSkuId() { return skuId; }
    public int getQuantity() { return quantity; }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

File `orders/events/OrderSubmitted.java`:

~~~java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
        UUID orderId, UUID skuId, int quantity) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.inventory.api.StockAvailability;
import com.example.shop.orders.events.OrderSubmitted;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
public class OrderService {

    private final StockAvailability stock;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(StockAvailability stock,
                        OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.stock = stock;
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void place(UUID orderId, UUID skuId, int quantity) {
        if (orderId == null || skuId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        if (!stock.isAvailable(skuId, quantity)) {
            throw new IllegalStateException("Out of stock");
        }

        orders.save(new OrderEntity(orderId, skuId, quantity));
        events.publishEvent(
                new OrderSubmitted(orderId, skuId, quantity));
    }
}
~~~

**Design limitation:** `StockAvailability.isAvailable` is not an atomic stock reservation; the example only verifies module behavior. A real inventory contract must handle concurrent reservations if required by business rules.

### 3.2. `@ApplicationModuleTest(STANDALONE)` with Real DB and Events

Place the test class in `com.example.shop.orders`:

~~~java
package com.example.shop.orders;

import com.example.shop.inventory.api.StockAvailability;
import com.example.shop.orders.events.OrderSubmitted;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;

@Tag("integration")
@ApplicationModuleTest
class OrdersModuleIntegrationTests {

    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    // Mock public API belonging to inventory, outside STANDALONE scope.
    @MockitoBean StockAvailability stock;

    @Test
    void acceptsOrderAndPublishesEvent(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID skuId = UUID.randomUUID();
        when(stock.isAvailable(skuId, 2)).thenReturn(true);

        service.place(orderId, skuId, 2);

        assertThat(repository.findById(orderId))
                .get()
                .satisfies(order -> {
                    assertThat(order.getSkuId()).isEqualTo(skuId);
                    assertThat(order.getQuantity()).isEqualTo(2);
                });

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::orderId, orderId))
                .singleElement()
                .satisfies(event ->
                        assertThat(event.quantity()).isEqualTo(2));
    }

    @Test
    void rejectsOrderWithoutPersistenceOrEvent(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID skuId = UUID.randomUUID();
        when(stock.isAvailable(skuId, 2)).thenReturn(false);

        assertThatThrownBy(() ->
                service.place(orderId, skuId, 2))
                .isInstanceOf(IllegalStateException.class);

        assertThat(repository.existsById(orderId)).isFalse();
        assertThat(events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::orderId, orderId))
                .isEmpty();
    }
}
~~~

These two tests require the Spring Data JPA starter, a transaction manager, a test datasource/schema for `shop_orders`, and the Spring Modulith test starter. On Spring Framework 6.2+, `@MockitoBean` is the bean override annotation; older Boot versions use `@MockBean` from a different package. In `STANDALONE`, mocking external public collaborators is **intentional isolation**, not mocking `orders`'s own internals.

**Do not put `@Transactional` on the test class** if you want `service.place` to open and commit its own transaction before reading back the row. An outer test transaction keeps rows uncommitted and rolls them back at test end.

### 3.3. Evidence Added by This Test

| Structural passes | Module integration passes |
| --- | --- |
| `orders` depends solely on `inventory :: api`. | `OrderService` is instantiated and injected by Spring. |
| No illegal imports or cycles in the module model. | Real JPA repository is created and reads/writes orders. |
| API dependency graph is valid. | Real transaction/service behavior executes for both success and failure. |
| **Says nothing** about event publication. | `PublishedEvents` observes the exact event emitted by the producer. |

`PublishedEvents` **does not prove** that another module's listener completed or a broker delivered the message. Likewise, a JPA test with a mocked `inventory` port does not prove the real `inventory` provider bean exists. Those belong to separate integration contracts.

## 4. Real Integration Cross-Check: `DIRECT_DEPENDENCIES` and Producer Contracts

If you only run structural tests and `OrdersModuleIntegrationTests` with a mocked `StockAvailability`, both can stay green even when `inventory` **has zero beans implementing `StockAvailability`**. The structural gate does not boot Spring; the isolated integration gate intentionally swaps out the external module with a mock. That is not a flaw in either test individually—it is an **evidence gap across the suite**.

Add a **wiring-focused integration test**:

~~~java
package com.example.shop.orders;

import com.example.shop.inventory.api.StockAvailability;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mockingDetails;

@Tag("integration")
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersInventoryWiringTests {

    @Autowired OrderService service;
    @Autowired StockAvailability stock;

    @Test
    void realInventoryPortIsAvailable() {
        assertThat(service).isNotNull();
        assertThat(stock).isNotNull();
        assertThat(mockingDetails(stock).isMock()).isFalse();
    }
}
~~~

**Do not add `@MockitoBean StockAvailability` to this wiring test.** `DIRECT_DEPENDENCIES` starts `orders` and `inventory` (its direct dependency module). If `inventory` is supposed to supply a `StockAvailability` implementation but fails to due to component scanning, `@Profile`, `@ConditionalOnProperty`, or broken config, the context **must fail**. By default `@MockitoBean` creates a new bean if none exists, masking the exact bootstrap failure this test protects against.

For a real bean to exist, `inventory` can implement the port using Spring Data JPA:

~~~java
// inventory/internal/InventoryStock.java
package com.example.shop.inventory.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.UUID;

@Entity
@Table(name = "inventory_stock")
public class InventoryStock {
    @Id private UUID id;

    @Column(nullable = false)
    private int available;

    protected InventoryStock() {}

    public InventoryStock(UUID id, int available) {
        this.id = id;
        this.available = available;
    }

    public UUID getId() { return id; }
    public int getAvailable() { return available; }
}
~~~

~~~java
// inventory/internal/InventoryStockRepository.java
package com.example.shop.inventory.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryStockRepository
        extends JpaRepository<InventoryStock, UUID> {}
~~~

~~~java
// inventory/internal/JpaStockAvailability.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.api.StockAvailability;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class JpaStockAvailability implements StockAvailability {

    private final InventoryStockRepository stocks;

    public JpaStockAvailability(
            InventoryStockRepository stocks) {
        this.stocks = stocks;
    }

    @Override
    public boolean isAvailable(UUID skuId, int quantity) {
        if (quantity <= 0) return false;
        return stocks.findById(skuId)
                .map(row -> row.getAvailable() >= quantity)
                .orElse(false);
    }
}
~~~

`OrdersInventoryWiringTests` boots real beans and catches autowiring failures, yet checks only **bean presence**. To verify producer behavior, add a test **inside the `inventory` module**, where access to its own internal repository is allowed:

~~~java
package com.example.shop.inventory;

import com.example.shop.inventory.api.StockAvailability;
import com.example.shop.inventory.internal.InventoryStock;
import com.example.shop.inventory.internal.InventoryStockRepository;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("integration")
@ApplicationModuleTest
class InventoryContractTests {

    @Autowired InventoryStockRepository stocks;
    @Autowired StockAvailability availability;

    @Test
    void stockQueryUsesPersistedQuantity() {
        UUID skuId = UUID.randomUUID();
        stocks.save(new InventoryStock(skuId, 3));

        assertThat(availability.isAvailable(skuId, 2)).isTrue();
        assertThat(availability.isAvailable(skuId, 4)).isFalse();
    }
}
~~~

`InventoryContractTests` requires a real datasource/schema `inventory_stock` and transaction manager. The test method does not open a transaction; repository calls manage their own transactions per Spring Data defaults, and persisted values are queried for real. If you need to verify concurrency or reservations, write dedicated tests since `isAvailable` is read-only.

### 4.1. Speed and Evidence Boundaries After Adding the Cross-Check

| Gate | If `@Service` is removed from `JpaStockAvailability` | If `OrderService` imports `inventory.internal` |
| --- | --- | --- |
| `ModuleStructureTests` | May stay green: package/dependency graph is unchanged. | **Red**, violates public boundary/allowed dependency. |
| `OrdersModuleIntegrationTests` with mock | May stay green: external port is intentionally mocked. | Does not legitimize the structural violation. |
| `OrdersInventoryWiringTests` without mock | **Red** because implementation bean is missing. | Might still bootstrap if structural gate were missing. |
| `InventoryContractTests` | **Red** due to missing producer implementation. | Does not necessarily catch consumer's illegal import. |

This explains **why structural and integration tests must stay separate yet both remain present**. Neither replaces the other.

### 4.2. When to Use `ALL_DEPENDENCIES` or Full `@SpringBootTest`?

If `inventory` itself depends on another module, `DIRECT_DEPENDENCIES` may omit that transitive module. Be explicit about your goal:

- `STANDALONE`: `orders` behavior only; external modules can be mocked at public APIs.
- `DIRECT_DEPENDENCIES`: direct wiring between `orders` ↔ `inventory`.
- `ALL_DEPENDENCIES`: bootstrapping the entire transitive dependency tree.
- `@SpringBootTest`: smoke-testing the full bean graph/auto-configuration under a test profile.

**A wider mode does not automatically make a test better**; it merely expands context scope and often cost, while assertions might still be weak. Pick the mode matching the question being asked—never switch modes just to make a missing-bean error go away without understanding why.

## 5. Separating with JUnit 5 Tags and Gradle Test Tasks

The configuration goals are:

- **`./gradlew test`** runs fast structural and unit tests, **without starting** properly tagged integration tests.
- **`./gradlew integrationTest`** runs only integration tests marked `@Tag("integration")`.
- Structural classes/tags can be executed standalone when investigating architecture.
- Test code can remain inside `src/test/java` to start simply; there is no need to move files prematurely into a new source set just for classification.

### 5.1. Class-Level Tags by Purpose

Structural:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("structural")
class ModuleStructureTests {
    @Test
    void dependenciesFollowArchitectureRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This is an **abbreviated snippet** needing the `ApplicationModules` import and `ShopApplication` class from section 2. It uses no Spring Test annotations.

Integration:

~~~java
import org.junit.jupiter.api.Tag;
import org.springframework.modulith.test.ApplicationModuleTest;

@Tag("integration")
@ApplicationModuleTest
class OrdersModuleIntegrationTests {
    // All @Test methods belong to the integration group.
}
~~~

Tests can apply `@Tag("integration")` at the class level to avoid repeating it on every method. **Do not put `@Tag("structural")` on a class using `@ApplicationModuleTest`** expecting pure-architecture speed: tags only select tests; they do not change bootstrap behavior.

### 5.2. Practical Gradle Groovy DSL Configuration

Example in `build.gradle` (task configuration snippet; assuming Java/Spring Boot plugins and JUnit Platform are applied):

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        // Unit + structural; keep integration out of the fast task.
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    description = 'Run Spring/DB/module integration tests.'
    group = 'verification'

    // Reuse compiled test classes from the test source set.
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }

    shouldRunAfter tasks.named('test')
}
~~~

When running:

~~~bash
./gradlew test
./gradlew integrationTest
./gradlew test integrationTest
~~~

`test` excludes `@Tag("integration")`, while `integrationTest` includes only that tag. `shouldRunAfter` **only sets ordering when both tasks are requested**; it **does not** make `integrationTest` depend on `test`.

**Important note:** Defining `integrationTest` as above **does not automatically wire Gradle `check` to run `integrationTest`**. If you want `check` to run integration tests too:

~~~groovy
tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
~~~

However, when CI needs separate **fast** and **slow** gates, you might **avoid** linking `check` to `integrationTest`, invoking the integration task explicitly in another pipeline stage instead. Pick **one policy**, document it in README/build conventions, and enforce it via branch protection. Never leave `integrationTest` defined yet unexecuted by any job.

### 5.3. Mis-Tagging Lets Slow Suites Run in the Fast Task

This separation only works if every Spring/DB integration test is **tagged accurately**. If a class says:

~~~java
@ApplicationModuleTest
class AnotherOrdersIntegrationTests {
    // Forgot @Tag("integration"): Gradle test still runs it!
}
~~~

that class runs inside `test`, because `excludeTags 'integration'` only filters out tests **carrying the tag**. Inspect test reports and add a test-code convention or architecture rule if needed, rather than trusting `*IntegrationTests` class names to be auto-classified by JUnit.

Conversely, a class **missing the `integration` tag that was meant for `integrationTest`** will be skipped there and may run inside `test`, slowing down the fast gate.

### 5.4. Optional Separate Source Set

As integration tests grow, you can split out `src/integrationTest/java` and a dedicated source set to isolate dependencies, resources, Testcontainers, and parallelism. That is an **organizational measure**, not mandatory from day one. With a modest number of tests, tags + two `Test` tasks usually separate execution times cleanly. If adopting a separate source set, configure compile/runtime classpaths and tasks properly; do not merely create a directory expecting Gradle to auto-discover tests inside it.

## 6. CI Pipeline: Fast Feedback First, Integration Evidence Second

A pipeline should explicitly answer **two distinct questions**:

1. *Are there module structure or unit rule violations?* → answered quickly.
2. *Do modules bootstrap, query the DB, commit transactions, and publish real events?* → answered in the integration stage, potentially using Testcontainers.

Example dependent jobs in GitHub Actions (**illustrative template**; adjust JDK, caching, database services, and branch protection to match your project):

~~~yaml
name: modulith-verification

on:
  pull_request:
  push:
    branches: [main]

jobs:
  fast:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Unit and structural checks
        run: ./gradlew test --no-daemon

  integration:
    needs: fast
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Module and database integration checks
        run: ./gradlew integrationTest --no-daemon
~~~

`integration` runs **after `fast` succeeds**. If `ModuleStructureTests` catches an illegal import, integration does not spin up containers in that workflow run. Organizations prioritizing lower wall-clock latency can run both jobs in parallel, accepting wasted compute whenever the structural gate fails.

### 6.1. Branch Protection Must Not Check Only the Fast Job

If PRs only require `fast` to merge while `integration` stays perpetually “optional,” DB/bean/event regressions can still merge. Establish a clear policy:

| Scenario | Appropriate policy |
| --- | --- |
| Integration finishes within PR SLA | Require both `fast` and `integration` green before merge. |
| Integration is very heavy | Run a **critical module integration subset** on PRs and the full suite in merge queue/nightly, with automatic blocking/revert on failure. |
| Pure code changes that easily break architecture | Keep structural checks mandatory on every PR. |
| Changes to migrations, transactions, or event consumers | Require matching scoped integration gates; never rely solely on structural checks. |

Never invent an arbitrary second limit to eject integration tests from CI. Measure real cost, regression risk, and each gate's reliability before choosing a cadence.

### 6.2. Avoid False Greens When Tasks Discover Zero Tests

An `integrationTest` task can exit **successfully while running 0 tests** due to missing tags, broken classpaths, or misconfigured engines. That failure is far more dangerous than a slow suite:

- Inspect XML/JUnit reports or Gradle test summaries to confirm executed test names and counts.
- Verify `@Tag("integration")` is applied properly at class level.
- Ensure the task points to the right compiled test classes/classpath or properly configured source set.
- Keep at least one mandatory integration smoke test discovered in the integration stage.
- Re-check filters and task wiring whenever upgrading JUnit or Gradle plugins.

**“BUILD SUCCESSFUL” does not mean “every important test ran.”** Splitting tasks is only valuable when test discovery and reporting are verified.

## 7. Measuring Costs Properly: Cold Start, Warm Context, Execution, and CI Wall-Clock

Separating structural checks from integration checks is a **feedback-cost decision**. Never use a gut feeling that “that test is slow” to strip vital tests from the pipeline. Measure consistently:

| Metric | Meaning | What to record |
| --- | --- | --- |
| **Structural execution time** | Time for `ApplicationModules.verify()` to analyze modules. | Structural logic cost without Spring bootstrap. |
| **Integration test execution time** | Duration of `@ApplicationModuleTest` and method assertions. | May include Spring context startup on the first method/class. |
| **ApplicationContext startup time** | Time to create beans, scan, datasource, migrations. | Cold context vs. cached context. |
| **Container startup time** | DB/broker Testcontainers pull/start/health check. | Cold Docker/image cache vs. container reused within run. |
| **Gradle task duration** | Duration of `test` or `integrationTest`, including worker startup and orchestration. | Build cache, test filtering, and fork settings. |
| **PR job wall-clock** | From CI job pickup to status report. | Checkout, dependency download, compile, queue time, tests. |

Never substitute metrics for one another. For example, `OrdersModuleIntegrationTests` might take seconds per suite because container/database startup runs at the start; calling it a “slow test method” points optimization at the wrong place.

### 7.1. Gathering Metrics from Gradle and JUnit Reports

Reference commands for real workflows:

~~~bash
# Fast suite: unit + structural.
./gradlew test

# Slow suite: module/DB/wiring integration.
./gradlew integrationTest

# Timing profile of a build running both tasks.
./gradlew test integrationTest --profile
~~~

`--profile` writes a Gradle performance report under build reports (exact path depends on Gradle version/build setup). JUnit XML/HTML reports record suite/test-case durations and test counts; pair them with task timings to separate bootstrap from execution. **Do not run these commands during this STEP_4 authoring step**; they merely describe how learners measure when integrating into a project.

### 7.2. Comparing Cold and Warm Fairly

Conduct two well-documented measurement sets:

1. **Cold run:** do not rely on an already-created Spring context inside the test worker JVM; note whether Docker images, caches, dependencies, and the Gradle daemon were warm.
2. **Warm run:** re-run the same test set in a similar environment ensuring tasks are not skipped by build cache; record Spring context caching **within each worker process**.
3. Repeat enough times to observe variance; never treat a single lucky run as a baseline.
4. Separate **test-logic elapsed time** from startup, DB migrations, and compilation.
5. Compare across identical JDK, CPU, container, heap, parallelism, and test counts.

If Gradle reports a task as `UP-TO-DATE` or `FROM-CACHE`, that run **did not measure test execution**. Trigger re-execution deliberately and inspect JUnit reports; when using `--rerun-tasks`, note that it can re-run upstream tasks such as compilation, inflating build wall-clock time.

### 7.3. Illustrative Budget Discussion Figures

The following table uses **hypothetical figures**, not a Spring Modulith benchmark or workspace measurement:

| Group | Hypothetical time | Contents |
| --- | ---: | --- |
| Structural | 2 seconds | Dependency graph verification across 20 modules. |
| Unit | 9 seconds | Pure Java business rules. |
| Module integration | 70 seconds | Contexts/JPA/migrations and several module tests. |
| External integration | 150 seconds | Broker, fake network server, recovery scenarios. |

If the fast gate holds only structural + unit tests, developers get import-error feedback far sooner than waiting on all integration tests. Still, CI must **run slow gates at a risk-appropriate cadence** to catch bean, migration, and event failures.

### 7.4. Never Turn Timing into a Flaky JUnit Assertion

This is an **anti-pattern** when structural test duration fluctuates with CPU, CI queues, or caches:

~~~java
// NOT recommended as an architectural correctness gate.
assertTimeoutPreemptively(
        Duration.ofSeconds(2),
        () -> ApplicationModules
                .of(ShopApplication.class).verify());
~~~

A 2-second cap is not an architectural invariant; on a busy runner, the test can fail even when the dependency graph is completely valid. `assertTimeoutPreemptively` also runs the executable on a separate thread, introducing context/thread-local differences if misused.

Instead of hardcoding timeouts onto structural correctness, **track trends** of task/test durations, alert when agreed budgets drift, and investigate causes. A generous timeout to protect CI infrastructure against hangs can make sense, but that is an **operational safeguard**, not “verifying module correctness.”

## 8. Optimizing Integration Suites Without Losing Evidence

When the integration gate feels slow, identify **the cost layer** before “optimizing” by mocking away repositories or publishers.

### 8.1. Use the Smallest Bootstrap Scope That Satisfies the Contract

| What does the test need? | Choose | Avoid |
| --- | --- | --- |
| Module boundary rules | `ApplicationModules.verify()` without Spring context. | Putting it inside `@SpringBootTest` just to inspect the graph. |
| `orders` use case, DB, and event producer | `@ApplicationModuleTest(STANDALONE)` + mocked external APIs. | `@SpringBootTest` when the full app is unneeded. |
| Real `orders` ↔ `inventory` wiring | `DIRECT_DEPENDENCIES`. | Mocking `StockAvailability` inside the wiring test itself. |
| Transitive integration | `ALL_DEPENDENCIES` when the full tree must be checked. | Loading the entire tree in every module test just to dodge missing beans. |
| Full application bootstrap, REST wiring | `@SpringBootTest` or appropriate web tests. | Extrapolating full-app wiring from a `STANDALONE` test. |
| Specific repository mappings/constraints | `@DataJpaTest` or JPA integration with a real DB. | Mocking the repository and calling `verify(save)`. |

`STANDALONE` generally narrows component/entity scanning, yet if a test still boots a DB and numerous auto-configurations, it does not become a pure unit test. **Do not expect structural speed merely by swapping `@SpringBootTest` for `@ApplicationModuleTest`**; for pure structural checks, drop Spring Test bootstrapping altogether.

### 8.2. Leverage Spring Test Context Caching Deliberately

Spring Test caches `ApplicationContext` instances by context configuration. Suites with many slight variations end up booting multiple contexts:

- Differing `@ActiveProfiles`, `@TestPropertySource`, or `@DynamicPropertySource`.
- Differing `@MockitoBean` lists, qualifiers/names, or test configuration overrides.
- Overusing `@DirtiesContext`, evicting contexts from the cache.
- Running across many forked JVMs; caches **are not shared across JVM workers**.

Ways to improve:

1. Group tests sharing the same bootstrap mode and context configuration.
2. Keep test configurations consistent rather than inventing a new profile or bean override per method.
3. Use `@DirtiesContext` only when context state truly cannot be restored otherwise.
4. Avoid arbitrary `@MockBean`/`@MockitoBean` name/qualifier variations.
5. Never collapse every `@ApplicationModuleTest` into one giant full context solely to “cache once”; cost, coupling, and assertion clarity matter too.

**Never sacrifice state isolation:** The context cache **does not clean DB rows, business caches, or broker offsets**. Use unique UUIDs/fixtures, controlled cleanup, and proper test transactions. You can optimize bootstrapping while keeping data independent.

### 8.3. Testcontainers and Migrations: Conditional Reuse

Testcontainers can dominate integration cold startup. Practical guidelines:

- Run the same database vendor/dialect as production when testing native SQL, constraints, locking, or migrations.
- Avoid spinning up a fresh container for **every test method** when data can be isolated by other means.
- Use shared setup with an explicit lifecycle; container reuse across suites/JVMs requires weighing isolation, CI environment, and data consistency.
- Run migrations in tests verifying schema/compatibility; never replace production migration evidence with Hibernate auto-DDL.
- When sharing a container, isolate each test's data via transactions, cleanup, schemas, or unique keys; never let startup savings create flaky tests.

**Never** replace Testcontainers with `@MockitoBean OrderRepository` and claim the suite is faster while still testing persistence. You changed **the kind of evidence**, not just performance.

### 8.4. Parallelism Does Not Automatically Cut Wall-Clock Time

Raising `maxParallelForks` or enabling JUnit parallel execution can:

- Reduce total duration when tests are CPU-bound and resources are plentiful.
- **Increase** duration and flakiness when tests contend on a single DB container, connection pool, file lock, or singleton mock.
- Reduce Spring context cache effectiveness when multiple JVM processes spawn.
- Make async listener ordering and transaction observations less predictable.

Scale parallelism based on measurements and shared-state scope, not raw CPU core count. Structural/ArchUnit scanning can run independently of integration containers, whereas integration tests sharing a database require strict isolation and tuned connection limits.

### 8.5. Never Use Mocks to Mask Bootstrap Failures

An isolated module test failing to start because external `StockAvailability` is absent in `STANDALONE`: mocking the public API makes complete sense. However, if startup fails due to a missing `OrderRepository`, broken datasource, `BeanCreationException`, or bad migration, adding mocks destroys the exact evidence you need.

Keep **structural tests** to verify the dependency graph, **isolated module tests** to verify use cases, and **real wiring tests** to verify external implementations are registered. That is deliberate optimization—not stripping out real components until tests run fast.

## 9. Mutation Verification: Which Gate Must Catch Which Defect?

A great way to audit suite separation is building a table of **intentional mutations**: change an architectural or runtime invariant and predict **which gate must turn red**. If all tests stay green after an important mutation, the team has **false confidence**, no matter how fast CI runs.

| Hypothetical mutation/defect | Structural gate | Module integration gate | Mandatory additional gate |
| --- | --- | --- | --- |
| `orders` imports `inventory.internal.InventoryStockRepository` | **Must fail** for internal package/allowed-dependency violation. | May stay green if that code path is unexercised. | Standalone architecture check suffices for this rule. |
| Introduce `orders → billing → orders` cycle | **Must fail** on module dependency cycle. | May fail bootstrap without explaining architectural cause. | Standalone architecture check. |
| Remove `@Service` from `JpaStockAvailability` | May pass because class dependency graph remains valid. | `STANDALONE` with mocked stock may pass. | **`DIRECT_DEPENDENCIES`**/real wiring must fail. |
| `OrderRepository` bean missing due to broken scan/config | May pass. | **Must fail** unless repository is mocked. | JPA/bootstrap gate. |
| Change `orders.save(...)` to skip DB write | May pass. | **Must fail** on real DB read-back. | Module persistence. |
| Remove `events.publishEvent(...)` | May pass. | **Must fail** on `PublishedEvents`. | Producer event test. |
| Unregistered `AFTER_COMMIT` listener | May pass. | Producer test may still pass. | **Receiver/transaction integration test** must fail. |
| Migration drops unique constraint | May pass. | Happy-path insert may pass. | **DB/schema constraint test** must fail. |
| HTTP provider renames JSON field | May pass. | Gateway mock may pass. | **Adapter/provider contract test** must fail. |
| Add `@DirtiesContext` across integration classes | Structural correctness unchanged. | Assertions may pass, though slower. | **Duration/context-cache observability** catches performance regression. |
| Forget `@Tag("integration")` on slow class | Architecture unrelated. | Test may run accidentally in fast task. | **Test discovery/tag audit** flags misclassification. |

**Do not expect every column to turn red.** The purpose of tiering is giving each regression class a **clear owning gate**: architecture → structural; wiring/DB/events → integration. Error messages become faster and clearer than a massive `@SpringBootTest` failing mysteriously.

### 9.1. Two Anti-Patterns That Make Structural Checks “Artificially Slow”

**Anti-pattern A: booting a context just to verify architecture.**

~~~java
// @SpringBootTest is unneeded for structural-only rules.
@SpringBootTest
class OverBootstrappedArchitectureTests {
    @Test
    void architecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This snippet still catches dependency violations yet pays for Spring bootstrapping, auto-configuration, DB connections, or migrations. Replace it with the plain JUnit class from section 2.

**Anti-pattern B: substituting an integration happy path for a structural test.**

~~~java
@SpringBootTest
class MisleadingArchitectureTests {

    @Autowired OrderService orders;

    @Test
    void orderServiceExists() {
        assertThat(orders).isNotNull();
    }
}
~~~

A bean existing does not prove `orders` avoids `inventory.internal` or lacks module cycles. That is a **weak wiring smoke test**, not a structural architecture test. Keep it if you genuinely need a smoke test, but never relabel it as architecture verification.

### 9.2. False-Green Integration Tests Caused by Mocks or Transaction Contexts

An `@ApplicationModuleTest` containing:

~~~java
@MockitoBean OrderRepository repository;
~~~

and only calling `verify(repository).save(...)` will miss migration, table, or commit bugs. Putting `@Transactional` on the entire test class lets queries inside that transaction see uncommitted entities; that is not proof that the producer's transaction committed. For events, `PublishedEvents` records **producer-side publication**, not that out-of-module listeners completed.

**Speed is only an optimization after defining the right evidence.** Never keep PRs fast and green by removing the exact infrastructure a test claims to verify.

### 9.3. Never Move Flaky Integration Tests into the Structural Task to “Fix CI”

If an async listener needs state settling, add `Awaitility` or `Scenario` at the right boundary and control transactions/executors. If a test depends on timing, brokers, or networks, fix the failure mode at the integration layer. Re-tagging it from `integration` to `structural` cures zero flakiness and makes **the fast gate slow and unstable**.

A trustworthy structural gate gives early feedback on compile/dependency errors. If it requires Docker, credentials, networking, or thread sleeps to execute, revisit **the misclassified test**.

## 10. Exercises, Checklist, and Adoption Decisions

### 10.1. Case Study: A PR Takes Four Minutes Just to Catch a Bad Import

A Spring Modulith project has 14 modules. Its current test suite:

~~~text
ShopApplicationTests
  @SpringBootTest
  ApplicationModules.of(ShopApplication.class).verify()
  Assert OrderRepository exists
  Publish OrderSubmitted and verify listener

CheckoutTests
  @SpringBootTest
  @MockitoBean InventoryStockRepository
  verify(save(...))

BillingTests
  @SpringBootTest
  Testcontainers PostgreSQL
~~~

This is a **hypothetical scenario**, not a summary of the current workspace repo. A PR adding `import inventory.internal.InventoryStockRepository` inside `orders` takes four minutes to surface the error; a developer proposes dropping all integration tests from PRs to “speed things up.”

**Propose an alternative design** aligned with evidence types:

1. Write a pure JUnit `ModuleStructureTests` with `@Tag("structural")` and `ApplicationModules.verify()`.
2. Move the `OrderRepository` existence and event publication checks into **module integration tests** with real JPA and publishers, outside structural tests.
3. Remove `@MockitoBean InventoryStockRepository` for persistence checks; if `inventory` needs isolation, mock **its public API `StockAvailability`**.
4. Add a `DIRECT_DEPENDENCIES` or wiring test without mocking `StockAvailability` so real implementation registration stays verified.
5. Tag Spring/DB tests with `@Tag("integration")` and split into two Gradle tasks as in section 5.
6. Have the CI fast gate run `test`, and the slow gate run `integrationTest` while verifying actual test execution.
7. Measure cold/warm startups, test reports, and context caching before reducing integration gate frequency.
8. Keep listener commit/retry and DB migration tests in the appropriate integration stage, without pretending structural checks guard them.

### 10.2. Self-Check Questions

**Question 1.** `ApplicationModules.verify()` passes, yet the full Spring context lacks a `StockAvailability` bean. Why isn't this a contradiction?

**Answer:** Structural checks verify the dependency graph and public APIs, without bootstrapping Spring to instantiate beans. `DIRECT_DEPENDENCIES` or real-wiring smoke tests are responsible for proving implementation beans are registered.

**Question 2.** An `@ApplicationModuleTest` runs in `STANDALONE` using `@MockitoBean StockAvailability`. Is it structural or integration?

**Answer:** An **integration test**, because the Spring context, service, transactions/JPA, and events execute for real (when unmocked). Mocking an external module does not turn it into a structural test.

**Question 3.** If integration takes 90 seconds mainly due to Testcontainers cold start, should you replace `OrderRepository` with a mock?

**Answer:** Not when verifying persistence. Measure startup separately and evaluate container lifecycle, context caching, scopes, and fixtures; never throw away database evidence.

**Question 4.** A Gradle `integrationTest` task exists, yet CI only runs `./gradlew test`. Did integration tests run?

**Answer:** Under section 5's setup, **no**: `test` excludes the `integration` tag, and `integrationTest` was never invoked. Configure the appropriate CI job or task dependency.

**Question 5.** `./gradlew integrationTest` prints `BUILD SUCCESSFUL`, yet zero test cases appear in the JUnit report. Safe to merge?

**Answer:** Never treat that as a green integration gate. Inspect tag discovery, source sets, test classpath, engines, and filter settings; the gate produced zero evidence.

**Question 6.** A test inside `@SpringBootTest` only asserts `ApplicationModules.verify()`. Does it catch architectural violations?

**Answer:** It can catch them, while paying **unnecessary** bootstrap cost. Move it to a pure JUnit structural test for fast feedback independent of infrastructure.

**Question 7.** Does putting `@DirtiesContext` on every module integration test improve reliability or speed?

**Answer:** Neither by default. It forces repeated context bootstraps, slows the suite, and does not clean databases or brokers on its own. Use it only when context state truly cannot be restored via proper fixture cleanup.

**Question 8.** Will a structural gate detect a missing `AFTER_COMMIT` listener?

**Answer:** Not if the code still respects the module dependency graph. You need a real receiver/transaction integration test with positive controls and observable side effects.

### 10.3. Pre-CI Adoption Checklist for Both Test Groups

- [ ] Have a **pure JUnit** structural test invoking `ApplicationModules.of(ShopApplication.class).verify()`.
- [ ] Ensure structural tests carry **no** `@SpringBootTest`, `@ApplicationModuleTest`, or DB/network requirements.
- [ ] Ensure module cycles, public APIs, and `allowedDependencies` each have an owning gate.
- [ ] Ensure integration tests use `@ApplicationModuleTest` with the right bootstrap scope, without needlessly expanding to a full context.
- [ ] Keep real repositories and transactions in persistence tests, reading back across appropriate transaction boundaries.
- [ ] Use real publishers/`PublishedEvents` in producer event tests, with dedicated completion tests for receivers where needed.
- [ ] Allow `STANDALONE` to mock external public APIs, paired with an **unmocked** real-wiring test for the same API.
- [ ] Give structural and integration tests **explicit tags**, never relying on class names for JUnit auto-classification.
- [ ] Configure Gradle `test` to exclude `integration` and `integrationTest` to include only `integration`.
- [ ] Verify CI actually invokes both tasks according to policy, never leaving the integration task unexecuted.
- [ ] Confirm JUnit XML/reports show **executed test-case counts** in each group, not just `BUILD SUCCESSFUL`.
- [ ] Place the fast gate ahead of the slow gate when aiming for fail-fast feedback or compute savings.
- [ ] Measure context startup, container startup, test methods, and Gradle job wall-clock separately.
- [ ] Tie cold/warm baselines to specific environments and configurations rather than comparing apples to oranges.
- [ ] Avoid overly tight hard timeouts on structural tests that flake under CPU/cache variance.
- [ ] Leverage context caching intentionally, limit `@DirtiesContext`, and maintain proper fixture isolation and DB cleanup.
- [ ] Tune shared containers and parallelism from measurements, never replacing real dependencies with mocks just for speed.
- [ ] Maintain a mutation matrix proving at least one gate turns red for illegal imports, missing beans, DB mapping errors, or event regressions.
- [ ] Never drop slow tests from branch protection purely for runtime; choose cadence based on risk and SLAs.

**Conclusion:** Separating fast structural tests from slow integration tests means **assigning evidence ownership across two verification tiers**. `ApplicationModules.verify()` is a pure-JUnit structural check requiring no Spring startup; it must give immediate feedback on boundary-violating imports, dependency cycles, and `allowedDependencies`. `@ApplicationModuleTest` and slower integration stages verify beans, transactions, JPA, events, and real wiring. Use JUnit tags and Gradle tasks to separate execution budgets, measure cold/warm costs to tune contexts and containers, and verify CI **actually runs** both fast and slow gates according to risk. Fast tests are only valuable when they do not discard runtime conditions they were never meant to prove.

### References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`, module cycles, public APIs, and allowed dependencies.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `STANDALONE`, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, `PublishedEvents`.
- [Spring Framework — TestContext Framework, Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): cache keys, lifecycle, and `@DirtiesContext`.
- [Spring Framework — MockitoBean and MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean overrides and TestContext impact.
- [Gradle — Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html): JUnit Platform tags, `Test` tasks, and test reports.
- [JUnit 5 — Tagging and Filtering](https://junit.org/junit5/docs/current/user-guide/#writing-tests-tagging-and-filtering): `@Tag`, filtering, and test discovery.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): test contexts, JPA slices, and full-context bootstrap.
- [Testcontainers — Java](https://java.testcontainers.org/): lifecycle and database containers for integration tests.

> Applicability note: Examples assume Java 17+, JUnit 5, Spring Modulith, Spring Boot/Spring Data JPA, and Spring Framework 6.2+ for `@MockitoBean`; older projects may use different annotations or imports. Gradle snippets use **Groovy DSL**, CI YAML is illustrative, and packages/fixtures/schemas must be adapted to your project. **No real benchmark numbers** appear in this lesson; all table durations are hypothetical values explaining the technique. Per STEP_4, this is documentation authoring without running Gradle/Python or dedicated Content QA.
