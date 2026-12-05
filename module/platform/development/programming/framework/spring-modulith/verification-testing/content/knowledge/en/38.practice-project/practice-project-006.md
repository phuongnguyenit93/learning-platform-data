# Practice Project: Bootstrapping a Module with a Replaced Collaborator

> **Topic:** Spring Modulith Verification & Testing — verifying modules with `ApplicationModules`, bootstrapping a single module via `@ApplicationModuleTest`, and replacing an out-of-boundary collaborator for isolated testing.

## 1. Context, Goals, and Expected Outcomes

A modular-monolith sales application has two application modules: `orders` accepts orders and `stock` manages inventory. When creating an order, `orders` needs to ask `stock` whether the requested quantity can be reserved. Running the entire application just to test `orders` inadvertently couples the test to `stock`'s configuration and state. We need to **bootstrap `orders` in isolation**, replace the `StockGateway` collaborator with a controllable mock, and still use the **real Spring Context, real transactions, and real JPA repository** of `orders`.

This is a vertical slice of the *Spring Modulith Verification & Testing* skill: both verifying architectural boundaries and inter-module dependency rules, and using `@ApplicationModuleTest`, application events, databases, and CI quality gates to prevent invalid dependencies and regressions.

**After this practice exercise, you can:**

1. Separate the public API of the `stock` module from its internal implementation and declare `orders`' `allowedDependencies`.
2. Use `ApplicationModules.of(...).verify()` to catch access into internal packages, disallowed dependencies, or module cycles.
3. Explain why `@ApplicationModuleTest(mode = STANDALONE)` fails when a collaborator bean outside the module is missing.
4. Use `@MockitoBean` to provide a deterministic collaborator and successfully bootstrap the target module.
5. Verify both success and rejection branches: collaborator invocation count, H2/JPA records, and `OrderPlaced` events.
6. Put architectural verification together with module integration tests in the CI quality gate.

**Acceptance criteria:** the `orders` test runs in `STANDALONE` mode with the mock; removing the mock fails context creation due to missing `StockGateway`; the valid flow persists exactly one order and publishes exactly one event; the out-of-stock flow persists no order and publishes no event; the architectural verification test passes.

## 2. Architectural Boundaries and Business Contract

```mermaid
flowchart LR
    Test[OrderModuleTest] -->|bootstrap STANDALONE| Orders[orders module]
    Orders -->|references public API only| Gateway[stock.StockGateway]
    Gateway -. actual runtime .-> Stock[stock.internal.DemoStockGateway]
    Test -->|@MockitoBean replaces collaborator| Mock[Mock StockGateway]
    Mock -. bean used in test .-> Orders
    Orders --> Repo[(orders JPA repository)]
    Orders --> Event[OrderPlaced event]
```

With the startup class placed at `dev.example.shop.ShopApplication`, Spring Modulith by default detects the direct subpackages `dev.example.shop.orders` and `dev.example.shop.stock` as application modules. Public types in a **module's root package** form the default API; the `internal` package is implementation that other modules must not call directly. `orders` is allowed to depend on `stock` only through the `StockGateway` contract.

| Component | Module | Role in `STANDALONE` Run |
| --- | --- | --- |
| `OrderService`, `OrderRepository`, `OrderEntity` | `orders.internal` | Real bean/repository/entity handling business logic and persisting to H2 |
| `OrderPlaced` | `orders` | Public event used to verify behavior after order creation |
| `StockGateway` | `stock` | API type `orders` is allowed to depend on at source level |
| `DemoStockGateway` | `stock.internal` | Real implementation bean, not scanned when testing `orders` alone |
| `@MockitoBean StockGateway` | `orders` test | Supplies a replacement bean in the context and defines per-case outcomes |

Distinguish two protection layers: **structural verification** (`ApplicationModules.verify()`) inspects relationships between Java types; **module integration tests** (`@ApplicationModuleTest`) restrict which beans/entities/repositories are booted and verify runtime behavior. Mocks help assemble the context, yet they do not turn an invalid architectural dependency into a valid one.

## 3. Creating the Project and Declaring Dependencies

The example uses **Java 21, Spring Boot 3.5.x, Spring Modulith 1.4.x, JUnit 5, Mockito, Spring Data JPA, and H2**. This is a compatible version set; if a project has its own BOM, use uniformly managed versions and never mix Spring Boot 4.x with Modulith 1.4.x.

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
        mavenBom 'org.springframework.modulith:spring-modulith-bom:1.4.13'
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

In `src/test/resources/application.properties`:

```properties
spring.datasource.url=jdbc:h2:mem:modulith-orders;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.jpa.hibernate.ddl-auto=create-drop
spring.jpa.open-in-view=false
logging.level.org.springframework.modulith=DEBUG
```

`create-drop` is strictly for test/demo environments; in production use migrations (Flyway/Liquibase) and an appropriate database. This exercise verifies database integration with H2, but **does not replace** dedicated testing against the production database when SQL dialect, isolation, or transaction differences matter.

## 4. Package Layout and Entry Point

Create the following layout (each `.java` name is a file; code snippets in the following sections match the exact filenames):

```text
src/
├── main/java/dev/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── package-info.java
│   │   ├── OrderPlaced.java
│   │   └── internal/
│   │       ├── OrderEntity.java
│   │       ├── OrderRepository.java
│   │       └── OrderService.java
│   └── stock/
│       ├── StockGateway.java
│       └── internal/DemoStockGateway.java
├── test/java/dev/example/shop/
│   ├── ArchitectureVerificationTest.java
│   └── orders/internal/OrderModuleTest.java
└── test/resources/application.properties
```

`ShopApplication.java`:

```java
package dev.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

`orders/package-info.java` declares that this module depends only on `stock`:

```java
@org.springframework.modulith.ApplicationModule(allowedDependencies = "stock")
package dev.example.shop.orders;
```

Do not place `ShopApplication` inside `orders`: Spring Modulith identifies modules based on subpackages of the main application package. The `orders` test is placed in `orders.internal` so it can access package-private classes inside the module while still being recognized by `@ApplicationModuleTest` as a test for `orders`.

## 5. Building the Collaborator in the `stock` Module

`stock/StockGateway.java` is the only public interface `orders` needs to know:

```java
package dev.example.shop.stock;

public interface StockGateway {
    boolean reserve(String sku, int quantity);
}
```

So the sample application can start in full runs, add `stock/internal/DemoStockGateway.java`:

```java
package dev.example.shop.stock.internal;

import dev.example.shop.stock.StockGateway;
import org.springframework.stereotype.Service;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Service
class DemoStockGateway implements StockGateway {
    private final Map<String, Integer> available =
            new ConcurrentHashMap<>(Map.of("PEN-01", 10));

    @Override
    public synchronized boolean reserve(String sku, int quantity) {
        int current = available.getOrDefault(sku, 0);
        if (quantity <= 0 || current < quantity) {
            return false;
        }
        available.put(sku, current - quantity);
        return true;
    }
}
```

This is an **in-memory demo adapter**, not a production inventory design: it does not participate in the order database transaction and has no compensation mechanism if saving the order fails. Real systems must reserve inventory with atomic database updates/transactions or proper reservation/compensation workflows. For this lesson, `orders` sees only `StockGateway`; the implementation sits in `stock.internal` and **is excluded from** the `STANDALONE` test context.

## 6. Implementing Order Creation, Persistence, and Event Publication

`orders/OrderPlaced.java` is an event in the module API:

```java
package dev.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

`orders/internal/OrderEntity.java`:

```java
package dev.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
class OrderEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderEntity() {} // JPA requires a no-arg constructor

    OrderEntity(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    UUID id() { return id; }
    String sku() { return sku; }
    int quantity() { return quantity; }
}
```

`orders/internal/OrderRepository.java`:

```java
package dev.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {}
```

`orders/internal/OrderService.java`:

```java
package dev.example.shop.orders.internal;

import dev.example.shop.orders.OrderPlaced;
import dev.example.shop.stock.StockGateway;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
class OrderService {
    private final StockGateway stock;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderService(StockGateway stock, OrderRepository orders,
                 ApplicationEventPublisher events) {
        this.stock = stock;
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        if (!stock.reserve(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        OrderEntity saved = orders.save(new OrderEntity(sku, quantity));
        events.publishEvent(new OrderPlaced(saved.id(), sku, quantity));
        return saved.id();
    }
}
```

Success flow: validate input → call collaborator `stock.reserve` → save `OrderEntity` with JPA → publish `OrderPlaced` → return ID. The out-of-stock branch exits before database operations and event publication. `@Transactional` manages `orders`' JPA transaction; calling `stock.reserve` across the API is a cross-module interaction that requires clear consistency conventions in production.

## 7. Setting Up the Architecture Verification Gate with `ApplicationModules`

`src/test/java/dev/example/shop/ArchitectureVerificationTest.java`:

```java
package dev.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {
    @Test
    void applicationModulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test does not need to boot a Spring Context. `verify()` checks at least three kinds of violations: module dependency cycles; direct dependencies on another module's internal types (instead of public API/named interfaces); and dependencies outside `allowedDependencies` when declared. In this example, `orders.internal.OrderService` is allowed to reference `stock.StockGateway` because it is a public API in the root `stock` package and `orders` allows depending on `stock`.

**Controlled failure probe:** suppose you add a `public` class in `stock.internal` and directly import it from `orders.internal`; running `ArchitectureVerificationTest` must report a boundary violation. Similarly, adding a reference from `orders` to an undeclared `billing` module must turn the test red. Revert the fault-inducing edits before verifying the success case. Never use mocks to bypass an architectural warning: mocks only solve runtime **bean wiring**.

## 8. Reproducing the Bootstrap Failure When a Collaborator Is Missing

First create a test skeleton in `src/test/java/dev/example/shop/orders/internal/OrderModuleTest.java`:

```java
package dev.example.shop.orders.internal;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest // STANDALONE is the default
class OrderModuleTest {
    @Test
    void startsOrdersModule() {}
}
```

Run `./gradlew test --tests '*OrderModuleTest'` **without a replacement collaborator**. `@ApplicationModuleTest` scans only beans/entities/repositories of `orders`, so `OrderService` cannot be instantiated: its constructor needs `StockGateway`, whose real implementation sits in `stock.internal` and has not been loaded. The error typically contains `UnsatisfiedDependencyException` or `NoSuchBeanDefinitionException` mentioning `StockGateway`.

This is an **intentional failure** in the practice sequence, not a reason to rush to `@SpringBootTest` or `ALL_DEPENDENCIES`. It reveals that the target module has an *efferent dependency* (an outgoing dependency). The next step supplies a replacement bean right at that boundary.

## 9. Replacing the Collaborator and Testing End-to-End Within Module Scope

Replace the entire skeleton with `OrderModuleTest.java` below. Import Spring Framework's `@MockitoBean` (`org.springframework.test.context.bean.override.mockito.MockitoBean`); do not use plain Mockito `@Mock`, because `@Mock` does not register a bean in the Spring Context.

```java
package dev.example.shop.orders.internal;

import dev.example.shop.orders.OrderPlaced;
import dev.example.shop.stock.StockGateway;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;

@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.STANDALONE)
class OrderModuleTest {
    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    @MockitoBean StockGateway stock;

    @BeforeEach
    void cleanDatabase() {
        repository.deleteAll();
    }

    @Test
    void placesOrderPersistsItAndPublishesEvent(PublishedEvents published) {
        given(stock.reserve("PEN-01", 2)).willReturn(true);

        UUID orderId = service.place("PEN-01", 2);

        assertThat(repository.findById(orderId))
                .isPresent()
                .get()
                .satisfies(order -> {
                    assertThat(order.sku()).isEqualTo("PEN-01");
                    assertThat(order.quantity()).isEqualTo(2);
                });

        assertThat(published.ofType(OrderPlaced.class)
                .matching(event -> event.orderId().equals(orderId)
                        && event.sku().equals("PEN-01")
                        && event.quantity() == 2))
                .hasSize(1);

        verify(stock).reserve("PEN-01", 2);
    }

    @Test
    void rejectsOutOfStockWithoutDataOrEvent(PublishedEvents published) {
        given(stock.reserve("MISSING-01", 3)).willReturn(false);

        assertThatThrownBy(() -> service.place("MISSING-01", 3))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("OUT_OF_STOCK");

        assertThat(repository.count()).isZero();
        assertThat(published.ofType(OrderPlaced.class)).isEmpty();
        verify(stock).reserve("MISSING-01", 3);
    }

    @Test
    void rejectsInvalidInputBeforeCallingStock(PublishedEvents published) {
        assertThatThrownBy(() -> service.place("PEN-01", 0))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        assertThat(repository.count()).isZero();
        assertThat(published.ofType(OrderPlaced.class)).isEmpty();
        org.mockito.Mockito.verifyNoInteractions(stock);
    }
}
```

**Why is this a module integration test?** `OrderService` is a real Spring bean; the Spring Data repository and EntityManager run against real H2; transactions and `ApplicationEventPublisher` are real; only `StockGateway` is mocked. `PublishedEvents` is injected into test methods by Spring Modulith, capturing emitted events for assertions. `@MockitoBean` adds or replaces a bean of the required type in the test context, allowing `OrderService` to boot even when `stock` is outside scan scope.

Interpret the results across three layers:

| Layer | Assertion / Observation | Regressions Caught |
| --- | --- | --- |
| Collaborator | `verify(stock).reserve(sku, quantity)`; `true`/`false` stubs | Wrong arguments, forgotten API call, mishandled out-of-stock branch |
| Database | `findById`, `repository.count()` | Order not saved, wrong SKU/quantity saved, order persisted despite failed reservation |
| Event | `published.ofType(OrderPlaced.class)` and predicate | Missing event, wrong payload, event emitted for rejected order |

`@BeforeEach` clears data between tests because the service call creates a committed transaction. Do not assume `@ApplicationModuleTest` automatically rolls back the entire test like putting `@Transactional` on the test itself. When verifying asynchronous event listeners or *after-commit* behavior, see Spring Modulith's `Scenario` and clean up data proactively; the `PublishedEvents` assertions above only prove **the event was published**, not that downstream listeners succeeded.

## 10. Choosing the Bootstrap Mode and Collaborator Replacement Type

| `@ApplicationModuleTest` Mode | Beans Loaded | When to Use |
| --- | --- | --- |
| `STANDALONE` (default) | Module under test | Verify business logic and persistence of one module; mock dependent beans from other modules |
| `DIRECT_DEPENDENCIES` | Module under test and modules it directly depends on | Verify integration with real collaborators of adjacent modules |
| `ALL_DEPENDENCIES` | Module under test and the entire outgoing dependency tree | Verify broader flows requiring multiple modules working together |

Example extending to real integration testing:

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersWithRealStockIntegrationTest {
    // Do not declare @MockitoBean StockGateway in this class.
    // Prepare stock fixtures and clean up state after each test.
}
```

The snippet above is **an outline for a separate test class**, not code to merge into `OrderModuleTest`. Changing modes changes test scope rather than automatically fixing bad dependencies; always run `ApplicationModules.verify()`.

When a collaborator has complex state, a fake using `@TestConfiguration` + `@Import` and `@Bean StockGateway` is also a solid choice in **a separate test class**; fakes express stable rules while mocks express interaction expectations. Do not register both a fake and a `@MockitoBean` of the same type in the same context without clear intent, as bean replacement behavior becomes hard to reason about.

## 11. Run Workflow, Error Interpretation, and CI Quality Gate

Run in order inside the demo project with Gradle Wrapper:

```bash
./gradlew test --tests '*ArchitectureVerificationTest'
./gradlew test --tests '*OrderModuleTest'
./gradlew clean test
```

On Windows PowerShell, use the equivalent `./gradlew.bat`. Enable `org.springframework.modulith` DEBUG logs to observe Spring Modulith selecting the `orders` module and narrowing scan scope. Never rely on logs casually printing package names instead of assertions: tests must verify real behavior.

Configure `.github/workflows/modulith-quality-gate.yml` in the **demo project**:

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

CI will expose **a red gate** if architecture is violated, the module context fails to start, persisted data is wrong, or events are wrong. In real projects, separate contract tests running against a production-like database (e.g., Testcontainers PostgreSQL) from H2 smoke tests when SQL dialects, constraints, or transaction behavior differ; mock only at boundaries requiring isolation, and avoid mocking the very repository or service under test.

| Symptom | Common Cause | How to Check / Fix |
| --- | --- | --- |
| `NoSuchBeanDefinitionException: StockGateway` | `STANDALONE` excludes `stock` beans, no replacement present | Put `@MockitoBean StockGateway` on the test class and check the import |
| Still loads `stock.internal` | Using broad `@SpringBootTest` or `DIRECT_DEPENDENCIES` | Return to `@ApplicationModuleTest(mode = STANDALONE)`, inspect DEBUG bootstrap logs |
| Mock present yet `reserve(...)` returns `false` | Mockito defaults to `false` for unstubbed `boolean` methods | `given(stock.reserve(...)).willReturn(true)` on success cases |
| Repository assertions fail across runs | Test data persists between tests | Use an isolated DB; clear in `@BeforeEach`, or use controlled transactions/fixtures |
| `verify()` reports a violation | Accessing another module's internals, wrong `allowedDependencies`, cycle | Fix API/module constraints; never disable `verifyAutomatically` to hide errors |
| Missing downstream side effect after event | `PublishedEvents` only confirms publish; listener may run async/after-commit | Use `Scenario`/integration tests with condition waiting and cleanup |

## 12. Acceptance Checklist and Extension Exercises

Cross-check expected results (these are criteria for **you to run and verify** in the demo project):

- [ ] `ArchitectureVerificationTest` is green when `orders` depends only on public API `stock.StockGateway`.
- [ ] Intentionally referencing `stock.internal` turns `verify()` red, then is reverted.
- [ ] Removing `@MockitoBean` under `STANDALONE` fails with missing `StockGateway`; restoring the mock lets the context boot.
- [ ] `reserve(...) == true` saves one order with matching `sku`/`quantity`, publishes one `OrderPlaced`, and calls the gateway once.
- [ ] `reserve(...) == false` saves no order and publishes no `OrderPlaced`.
- [ ] Invalid input does not invoke the gateway, write to the database, or publish events.
- [ ] `./gradlew clean test` exits with code 0 and CI runs the exact same test suite.

**Level up:** add `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` to verify against the real adapter; add Testcontainers tests for a production database; or replace synchronous `StockGateway` calls with an `OrderRequested` event and build an asynchronous reservation flow. When changing architecture, explicitly update module contracts and add corresponding architectural verification tests.

**Official reference documentation:** [Spring Modulith — Module integration tests](https://docs.spring.io/spring-modulith/reference/1.4/testing.html), [Verifying application module structure](https://docs.spring.io/spring-modulith/reference/1.4/verification.html), [Fundamentals / module boundaries](https://docs.spring.io/spring-modulith/reference/1.4/fundamentals.html), [Working with application events](https://docs.spring.io/spring-modulith/reference/1.4/events.html).
