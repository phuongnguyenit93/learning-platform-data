# When to Use Module Tests Instead of `@SpringBootTest`?

## 1. The Question: Does a Small Change Need to Boot the Entire Application?

A **modular monolith** Spring Boot application might comprise application modules `order`, `inventory`, `payment`, `notification`, and `reporting`. When updating order-placement rules, the team needs to prove `OrderService` processes properly, emits the right domain event, and does not illegally depend on other modules. If every test boots the entire application, a datasource or configuration issue in `reporting` could fail `order` tests before assertions even execute.

`@SpringBootTest` and `@ApplicationModuleTest` both work with a **real Spring `ApplicationContext`**, yet they differ in scope:

- **`@SpringBootTest`**: typically bootstraps the configuration of the **entire application**, suitable for testing components collaborating system-wide or verifying overall startup configuration.
- **`@ApplicationModuleTest`**: bootstraps a **vertical slice along an application module** using Spring Boot Test mechanisms, loading only the module containing the test class by default. It fits verifying real wiring and behavior **within one module's boundaries** without dragging in every business module.

Neither annotation is "universally better." **Choose based on the evidence the test must provide**, not merely the desire to shorten execution time.

This lesson belongs to the **ApplicationModuleTest** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** curriculum. The content supports verifying boundaries with `ApplicationModules`, testing with `@ApplicationModuleTest`, event, database, and integration testing, and building CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will be able to choose among unit tests, Spring Boot slice tests, module integration tests, and full-application integration tests; handle external module dependencies; distinguish testing event publication from testing an entire event flow; and combine test layers in CI.

## 2. Differences in Bootstrap Scope

Suppose application packages and dependencies are organized as follows:

```text
com.example.shop
├── ShopApplication.java   # @SpringBootApplication
├── order/                 # order application module
├── inventory/             # inventory application module
├── payment/               # payment application module
├── notification/          # notification application module
└── reporting/             # reporting application module
```

```mermaid
flowchart LR
    O[order] --> I[inventory]
    O --> P[payment]
    N[notification] --> O
    R[reporting]
```

Arrow `A → B` means **A depends on B**. Here `order` depends on `inventory` and `payment`; `notification` depends on `order`. `reporting` participates in none of the drawn relationships.

If a test class sits in `com.example.shop.order`, its scope can be:

| Annotation | Expected bootstrapped application modules | What it aims to prove |
| --- | --- | --- |
| `@ApplicationModuleTest` | `order` (default `STANDALONE`) | The `order` module can initialize with external dependencies under control |
| `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` | `order`, `inventory`, `payment` | Real integration with `order`'s direct dependencies |
| `@ApplicationModuleTest(mode = ALL_DEPENDENCIES)` | `order` and the entire outgoing dependency tree from `order` | Interaction across multiple dependency layers, if present |
| `@SpringBootTest` | Standard application beans from `order`, `inventory`, `payment`, `notification`, `reporting` | Configuration and collaborative behavior of the full application |

This is the **set of business application modules**, not a list of every Spring bean. Even in `STANDALONE`, Spring Boot may still instantiate datasources, transaction managers, event publishers, security filters, or other infrastructure beans based on dependencies, profiles, and auto-configuration.

According to the Spring Modulith Reference, `@ApplicationModuleTest` restricts **component scanning**, **auto-configuration packages**, and **entity scanning packages** to the selected modules. It does not remove classes from the classpath or turn tests into pure Mockito unit tests.

### Relationship with `@SpringBootTest`

`@ApplicationModuleTest` is **meta-annotated with `@SpringBootTest`** and customized by Spring Modulith to perform module slicing. Both therefore use Spring TestContext and can verify dependency injection, configuration, transactions, or the web layer depending on configuration. The key difference is that **you actively restrict which application modules enter the context**.

`@SpringBootTest` defaults to the `MOCK` web environment and does **not** automatically start a server on a real port. When HTTP over sockets is needed, use `webEnvironment = RANDOM_PORT` or `DEFINED_PORT`. Likewise, `@ApplicationModuleTest` supports the `webEnvironment` attribute in current APIs; **module tests do not preclude testing controllers**.

## 3. Decision Table: Which Test Type Should You Choose?

| Question to answer | Typically suitable choice | Rationale |
| --- | --- | --- |
| Is a pure Java total-calculation function correct? | **JUnit unit test** | No Spring context required |
| Does a controller map JSON/status/validation properly? | **`@WebMvcTest`** or matching slice test | Loads only the web slice; mocks use cases if needed |
| Are JPA repository mappings/queries right? | **`@DataJpaTest`** | Focuses on the persistence slice and test database |
| Do `order`'s service and real beans inside the module work together? | **`@ApplicationModuleTest` `STANDALONE`** | Verifies wiring and behavior within a single module |
| Does `order` call `inventory`'s real API properly? | **`@ApplicationModuleTest(DIRECT_DEPENDENCIES)`** | Verifies collaboration with a direct dependency module |
| Does an event emitted by `order` carry the right payload? | **Module test + `PublishedEvents`** | No need to load listeners in other modules just to check publication |
| Did a listener in another module handle it and persist data? | **Module test scoping the listener + `Scenario`**, or cross-module integration test | Must observe post-processing outcomes, not just the source event |
| Does the whole application start with all production-like configs? | **`@SpringBootTest`** | Needs coverage across all enabled configurations and dependencies |
| Does an end-to-end flow across modules, web, security, DB, or broker work? | **`@SpringBootTest`** with proper infrastructure; some cases can use expanded module tests | Must verify real collaboration across involved components |
| Do modules violate architectural boundaries? | **`ApplicationModules.verify()`** | Structural verification, not merely context startup |

To test a controller that **both** belongs to a specific module **and** uses a web slice, Spring Modulith provides `@ModuleSlicing` paired with Spring Boot slice annotations on supported versions. However, only add this tool when you genuinely need both slices; for testing internal module services, `@ApplicationModuleTest` is usually simpler.

### Quick selection diagram

```mermaid
flowchart TD
    A[Start from the assertion goal] --> B{Need a Spring context?}
    B -->|No| U[JUnit unit test]
    B -->|Yes| C{Need only one MVC/JPA layer?}
    C -->|Yes| H[Spring Boot slice test]
    C -->|No| D{Need full-app startup and wiring?}
    D -->|Yes| F[@SpringBootTest]
    D -->|No| M[@ApplicationModuleTest]
    M --> E{Need real beans outside the target module?}
    E -->|No| S[STANDALONE + boundary mocks/fakes]
    E -->|Yes| G[Choose DIRECT/ALL DEPENDENCIES or extraIncludes]
    U --> V[Assertions aligned with goal]
    H --> V
    F --> V
    S --> V
    G --> V
```

## 4. When Should You Prefer `@ApplicationModuleTest`?

**Case 1 — Verifying module independence.** You want to ensure `order` beans initialize even when `reporting` is misconfigured or not ready. `STANDALONE` surfaces mandatory outgoing dependencies and minimizes noise from uninvolved modules.

**Case 2 — Testing multiple layers inside a module.** A use case calls a repository in the same module, writes data, and emits an event: you need real injection, transactions, and event publisher without booting the whole system. A module integration test fits better than pure mock unit tests while staying narrower than a full-application test.

**Case 3 — Catching coupling early.** If `OrderService` injects many beans from other modules, `STANDALONE` forces the author to specify which dependencies are mocked and which truly need loading. Too many mocks can signal a need to review APIs or switch to domain events. **A missing-bean error does not automatically prove an architecture violation**; check module rules and test goals.

**Case 4 — Testing contracts between adjacent modules.** When `order` directly depends on `inventory`'s public API, `DIRECT_DEPENDENCIES` lets you use `inventory`'s real implementation. Coverage is broader than `STANDALONE` without loading modules outside `order`'s dependency tree.

**Case 5 — Focused testing while developing a module.** Narrower-scope tests typically initialize fewer configurations and beans, bringing failures closer to root causes. Still, **there is no guarantee it is always faster**: Spring context caching, databases, auto-configuration, and loaded module counts all influence actual cost.

## 5. When Should You Keep `@SpringBootTest`?

**Full-system startup.** A release must verify that all standard modules can share one Spring context without bean name collisions, auto-configuration conflicts, or migration clashes when loaded together. An isolated `@ApplicationModuleTest` does not represent that scenario.

**Flows crossing modules outside the static dependency tree.** For instance, `order` emits an event listened to by `notification`: since `notification → order` points the opposite way, `ALL_DEPENDENCIES` on an `order` test will not add the `notification` listener. You can use `extraIncludes = "notification"` or test in `notification`; yet to prove **full-system flows**, `@SpringBootTest` is sometimes simpler and more comprehensive.

**Application-wide infrastructure and coordination.** When verifying a shared security filter chain, multiple datasources, startup listeners, external adapters, or an HTTP→DB→broker flow under production-like config, a full-application integration test can yield stronger evidence. Even then, `@SpringBootTest` **does not automatically supply** databases, Kafka, RabbitMQ, or external infrastructure; you must still configure Testcontainers or fakes accordingly.

**Catching bugs caused by modules coexisting.** A `@Configuration` conflict that only triggers when both `payment` and `reporting` are present will not appear in an `order` `STANDALONE` test. Full-context tests are designed to catch these integration issues.

**Verifying real startup or a real HTTP server.** Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` when real HTTP sockets and an embedded server are required. `@ApplicationModuleTest(webEnvironment = RANDOM_PORT)` can also test the server within module scope, yet if acceptance requires *every* application module, prefer the full context.

**Do not equate `@SpringBootTest` with production end-to-end tests.** A full-context test backed by in-memory H2 and a mocked broker still does not prove live production infrastructure works. Test scope and **infrastructure fidelity** are two independent dimensions.

## 6. Complete Example: Same Use Case, Two Test Scopes

The Java example below uses three modules: `order`, `inventory`, and `reporting`. The goal is comparing a **mocked module test** with a **full-application test using real beans**. Hardcoded data without a database keeps the focus on bootstrap differences; section 9 addresses adding persistence.

### 6.1. Dependencies and structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── order/
│   │   ├── OrderService.java
│   │   └── OrderSubmitted.java
│   ├── inventory/
│   │   ├── InventoryAvailability.java
│   │   └── InventoryAvailabilityService.java
│   └── reporting/
│       └── ReportingHeartbeat.java
└── test/java/com/example/shop/
    ├── order/
    │   ├── OrderModuleTests.java
    │   └── OrderWithInventoryTests.java
    ├── FullApplicationIntegrationTests.java
    └── ModuleArchitectureTests.java
```

Required dependencies (Maven; use a **compatible** Spring Boot / Spring Modulith BOM to manage versions):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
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
```

The sample below uses `@MockitoBean` (Spring Framework 6.2+, e.g., Spring Boot 3.4+ with compatible versions). On older Spring Boot versions, you may need `@MockBean` instead; check your BOM before copying code.

### 6.2. Create the application configuration class

File `src/main/java/com/example/shop/ShopApplication.java`:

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

### 6.3. Create the `inventory` API and real bean

File `src/main/java/com/example/shop/inventory/InventoryAvailability.java`:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {
    boolean available(String sku, int quantity);
}
```

File `src/main/java/com/example/shop/inventory/InventoryAvailabilityService.java`:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryAvailabilityService implements InventoryAvailability {

    @Override
    public boolean available(String sku, int quantity) {
        // Sample data instead of a real inventory query.
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

The interface lives in the root package of `inventory`, serving as the **default public API** under standard module detection. `order` must not depend directly on classes inside `inventory.internal`.

### 6.4. Real `order` business bean and event

File `src/main/java/com/example/shop/order/OrderSubmitted.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderSubmitted(UUID orderId, String sku) {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryAvailability inventory;
    private final ApplicationEventPublisher events;

    public OrderService(InventoryAvailability inventory,
                        ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    public UUID submit(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        if (!inventory.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(new OrderSubmitted(orderId, sku));
        return orderId;
    }
}
```

The code has one valid module dependency `order → inventory`, one infrastructure dependency `ApplicationEventPublisher`, and no datasource. This makes it easy to observe loading real beans versus mocking.

Add an independent bean in the `reporting` module:

```java
package com.example.shop.reporting;

import org.springframework.stereotype.Service;

@Service
public class ReportingHeartbeat {
    public boolean ready() {
        return true;
    }
}
```

### 6.5. Run `@ApplicationModuleTest` with a mocked external API

File `src/test/java/com/example/shop/order/OrderModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest // Default: BootstrapMode.STANDALONE
class OrderModuleTests {

    @Autowired OrderService orders;
    @MockitoBean InventoryAvailability inventory;

    @Test
    void publishesEventWhenStockIsAvailable(PublishedEvents events) {
        given(inventory.available("SKU-01", 2)).willReturn(true);

        UUID id = orders.submit("SKU-01", 2);

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::orderId, id))
                .hasSize(1);
        then(inventory).should().available("SKU-01", 2);
    }

    @Test
    void rejectsOrderWhenStockIsUnavailable(PublishedEvents events) {
        given(inventory.available("SKU-EMPTY", 1)).willReturn(false);

        assertThatThrownBy(() -> orders.submit("SKU-EMPTY", 1))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("OUT_OF_STOCK");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

**This test verifies:** Spring instantiates the real `OrderService` bean in `order`; the external `InventoryAvailability` API is supplied by a mock; accept/reject rules and emitted events behave properly. It **does not** verify the stock algorithm inside `InventoryAvailabilityService`.

Why does `@MockitoBean` work in `STANDALONE`? Spring Test creates a mock bean for a type not yet present in the context, satisfying `OrderService`'s constructor dependency. `@MockitoBean(enforceOverride = true)` is **unsuitable** when the external real bean is intentionally absent, because that option requires an existing bean to override.

### 6.6. When you want real integration strictly along the dependency tree

File `src/test/java/com/example/shop/order/OrderWithInventoryTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderWithInventoryTests {

    @Autowired OrderService orders;

    @Test
    void submitsUsingRealInventoryBean() {
        UUID id = orders.submit("SKU-READY", 2);
        assertThat(id).isNotNull();
    }
}
```

In this example, the real implementation from `inventory` is loaded because `order` directly depends on `inventory`. There is no `@MockitoBean`. `reporting` remains excluded per the dependency graph. This answers **"Do `order` and `inventory` collaborate properly in reality?"**—a different question from the isolated test.

### 6.7. Running a full-application test to verify all application beans

File `src/test/java/com/example/shop/FullApplicationIntegrationTests.java`:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import com.example.shop.order.OrderService;
import com.example.shop.reporting.ReportingHeartbeat;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class FullApplicationIntegrationTests {

    @Autowired OrderService orders;
    @Autowired ReportingHeartbeat reporting;

    @Test
    void bootsWholeApplicationAndUsesRealInventory() {
        assertThat(reporting.ready()).isTrue();

        UUID id = orders.submit("SKU-READY", 2);
        assertThat(id).isNotNull();
    }
}
```

In the full-application context, Spring creates real `InventoryAvailabilityService` and `ReportingHeartbeat` beans. The test also catches wiring/configuration issues preventing an independent module like `reporting` from starting. Compared with `OrderModuleTests`, coverage of **system-wide startup** is higher, while error signals inside `order` itself can be less focused.

Note this is a full-application **integration test**, not an end-to-end test over HTTP, database, or broker. Sample data was kept simple intentionally to compare both bootstrap mechanisms without provisioning external infrastructure.

## 7. Handling Dependencies When a Module Test Fails to Start

A common failure in `STANDALONE` is:

```text
UnsatisfiedDependencyException: ... OrderService ...
No qualifying bean of type 'InventoryAvailability' available
```

Do not immediately replace every `@ApplicationModuleTest` with `@SpringBootTest` or switch everything to `ALL_DEPENDENCIES`. Identify the goal first, then choose the fix:

| Cause / Goal | Resolution | What gets verified |
| --- | --- | --- |
| Module needs an external API, but test only checks its own logic | `@MockitoBean`/fake on public API | Target module behavior against simulated responses |
| Test needs real implementation of a direct dependency | `DIRECT_DEPENDENCIES` | Real wiring and interaction with adjacent module |
| Test needs a transitive dependency chain | Intentional `ALL_DEPENDENCIES` | Part of a multi-module integration flow |
| Event-consuming module depends backward on source module | `extraIncludes` or dedicated test in consumer module | Listener actually loads and outcomes can be observed |
| Missing bean belongs to the target module itself | Check `@Component`, `@Bean`, profiles, conditional config | Fix real wiring instead of hiding bugs with mocks |
| Dependency reaches into another module's `internal` package | Fix design/API, run `ApplicationModules.verify()` | Architectural validity; changing mode never fixes bad dependencies |

`STANDALONE` is meant to **isolate scope**; it does not deny that production code has valid dependencies on other modules. If a module requires too many external mocks, take it as a signal to evaluate coupling and business boundaries, not just test performance.

## 8. Events, Persistence, and Web Layer: Avoiding the Wrong Scope

### 8.1. Events: successful publication differs from successful processing

In the example, `PublishedEvents` confirms `OrderSubmitted` was emitted with the right `orderId`. It **does not** prove a listener in `notification` received it or updated data.

If the goal is testing the **consumer** and asynchronous outcomes, load the module containing the listener. Use `@ApplicationModuleTest(extraIncludes = "notification")` when the logical module name matches, then use `Scenario` to await the result event or database state change. If the goal is verifying the **entire application** receives and processes event chains across modules, `@SpringBootTest` with appropriate assertions and infrastructure is also valuable.

With `@TransactionalEventListener(AFTER_COMMIT)`, listeners only fire along the after-commit path when a real transaction exists. A `Scenario` test must have an active transaction manager and matching infrastructure; using `PublishedEvents` alone does not replace transaction and delivery verification.

### 8.2. Databases: module test does not mean database-free test

If `order` has a JPA repository, `@ApplicationModuleTest` can still load the module's repositories/entities and test reads/writes with **H2 or Testcontainers**. You must still supply a datasource, schema/migrations, and appropriate fixtures. Missing tables, datasource config, or transaction manager errors are infrastructure failures; changing bootstrap modes alone will not resolve them.

Choose a **module test** when proving `order`'s own persistence works. Choose a **full-app test** when proving migrations, cross-module data relationships, or repositories across modules work together under shared configuration. Tests involving servers/brokers or listeners in separate transactions need explicit cleanup strategies rather than assuming every side effect rolls back with the JUnit method's transaction.

### 8.3. Web: a module test can still test HTTP adapters

If a controller resides in package `order.web`, `@ApplicationModuleTest` can initialize `order`'s controller and service. With Spring MVC and matching Spring Boot Test support:

```java
@ApplicationModuleTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrderWebModuleTests {
    // Inject MockMvc then assert HTTP status, JSON, and interactions.
}
```

This is a configuration illustration; import `SpringBootTest`, `ApplicationModuleTest`, and `AutoConfigureMockMvc` matching your Spring Boot version along with a real controller. In Spring Boot 3.x, `@AutoConfigureMockMvc` lives in `org.springframework.boot.test.autoconfigure.web.servlet`; in Spring Boot 4.x, MVC test packages were reorganized. If you only want to test the controller with mocked services, `@WebMvcTest` is usually lighter and sharper.

When a real HTTP server is needed, use `webEnvironment = RANDOM_PORT`. To test the **full application** over HTTP, combine `@SpringBootTest(webEnvironment = RANDOM_PORT)` with an appropriate client; if only the target module is needed, a module test with a server is also an option.

## 9. Architecture Verification: What No Bootstrap Annotation Can Replace

A passing `@SpringBootTest` does not prove `order` only calls `inventory`'s public API. Likewise, a module test starting with mocks does not prove all dependencies conform to architecture rules. Spring Modulith provides the `ApplicationModules` model to verify structural constraints:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void applicationModulesFollowDependencyRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` enforces Spring Modulith's architectural rules, including package/module boundaries and valid dependencies. `@ApplicationModuleTest` in current APIs also sets `verifyAutomatically = true` by default. Still, a **dedicated** architecture test keeps the CI quality gate explicit and independent of whether the pipeline runs a given group of module integration tests.

If your project needs stricter custom dependency constraints, declare those rules explicitly in the architectural model and/or matching architecture tests. Never rely on "Spring context starts" to conclude the architecture is sound.

## 10. Troubleshooting and Assessing Performance Realistically

| Symptom | Issue category to check | Action |
| --- | --- | --- |
| Module test reports missing bean in another module | `STANDALONE` scope omits dependencies | Mock the public API or choose an appropriate integration mode |
| Module test cannot resolve target module | Test sits outside module packages or uses custom module model | Place test inside module package; supported versions offer `module` and `classes` |
| Full-app test fails due to unrelated module config | Full application startup | Fix the system issue; keep module tests isolated to continue module work |
| Module test is green but full-app test is red | Conflict or dependency only triggers when whole app initializes | Investigate cross-module config/beans/migrations; keep both test types |
| Module test is unexpectedly slow | Auto-configuration, database, web server, context cache | Measure startup, inspect created beans/infra, narrow `mode` and test config |
| Event test times out | Listener not loaded, transaction uncommitted, or listener error | Verify listener module, transactions, executor, and correlation ID |
| HTTP test gets `401`/`403` | Security filter/CSRF, not necessarily a module bug | Configure authentication/CSRF in test as required |
| `ApplicationModules.verify()` reports error | Source code violates boundary dependencies | Fix module/API; do not mask with `@SpringBootTest` or `ALL_DEPENDENCIES` |

To see which modules load in an `@ApplicationModuleTest`, configure:

```properties
logging.level.org.springframework.modulith=DEBUG
```

Spring Modulith logs typically report the selected module and how scanning is restricted. Exact wording varies by version. When proving bean presence or absence, inject `ApplicationContext` and inspect `getBeansOfType(...)`, while avoiding hardcoding **total Spring bean counts** since infrastructure beans can shift across upgrades.

**Never assume module tests are always faster.** If two test classes create different contexts due to profiles, mocks, `mode`, or `@Import`, Spring Test may spin up additional contexts instead of reusing cached ones. Measure runtimes in your real pipeline; the primary benefit of module tests is **scoping failures and verifying boundaries**, not speed alone.

## 11. Suggested Test Suite Design and CI Quality Gates

A balanced test suite can be organized into layers, each answering a different question:

1. **Fast unit tests:** pure Java calculations, pure validation, and functions needing no Spring container.
2. **Targeted slice tests:** controllers (`@WebMvcTest`), repositories (`@DataJpaTest`), or other narrow slices.
3. **Module integration tests (`STANDALONE`):** real module beans, mocked external module APIs, business assertions, and `PublishedEvents`.
4. **Selected cross-module tests:** `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, `extraIncludes`, or `Scenario` when the goal genuinely spans modules.
5. **Full-application smoke/integration tests:** at least a few `@SpringBootTest` tests proving startup and critical end-to-end paths, backed by real test infrastructure where needed.
6. **Architecture quality gate:** mandatory `ApplicationModules.verify()` to block invalid dependencies even when business tests are green.

For Maven/Gradle JUnit projects, configure CI to run `./mvnw test` or `./gradlew test` alongside integration/quality-gate stages matching project layout. If Testcontainers or brokers are required, CI runners must supply that infrastructure; avoid mixing every heavy test into developers' fast feedback loop without layering.

When a failure occurs, layering lets the team quickly identify whether it involves **internal business rules**, **cross-module wiring**, **full-system startup**, **events/databases**, or **architectural rules**. That is the practical purpose of using module tests *alongside*, rather than completely replacing, `@SpringBootTest`.

## 12. Practice Exercises and Review Questions

1. Create `order → inventory` and an independent `reporting` module. Run `OrderModuleTests` in `STANDALONE` and `FullApplicationIntegrationTests` with `@SpringBootTest`. Explain which beans load and what each test verifies.
2. Remove `@MockitoBean` from `OrderModuleTests` and re-run. Read the missing-bean root cause and propose two different fixes matching **two distinct test goals**.
3. Use `DIRECT_DEPENDENCIES` with the real `InventoryAvailabilityService` implementation. Introduce an intentional bug in `inventory`; compare which tests catch it and which stay green.
4. Add an `OrderSubmitted` listener in `notification`. Why doesn't `ALL_DEPENDENCIES` on an `order` test automatically load that listener? Write an appropriate integration test scenario.
5. Add a JPA repository to `order` and an H2 or Testcontainers datasource. When is a module test sufficient evidence, and when should you run a full-application test checking multiple repositories/migrations together?
6. Write a `POST /orders` web adapter. Compare `@WebMvcTest`, `@ApplicationModuleTest` + `MockMvc`, and `@SpringBootTest(webEnvironment = RANDOM_PORT)` regarding boundaries and layers verified.
7. Introduce a dependency on `inventory.internal`, then run `ApplicationModules.verify()`. Why does switching from a module test to full `@SpringBootTest` fail to resolve that violation?
8. Measure actual execution time for a module test class and a full-app test class in CI. Analyze the impact of context caching, profiles, databases, and auto-configuration instead of guessing from annotation names alone.

### Pre-Test Selection Checklist

| Self-check question | If the answer is "yes" |
| --- | --- |
| Only need to test logic independent of Spring? | Choose a JUnit unit test |
| Need only an MVC/JPA slice without full real use cases? | Choose a slice test |
| Need real beans and behavior of a single application module? | Start with `@ApplicationModuleTest` `STANDALONE` |
| Need real beans from direct or transitive dependencies? | Widen the module test **deliberately** |
| Need to prove all modules' configurations boot together? | Add `@SpringBootTest` |
| Need to prove end-to-end event/database processing outcomes? | Add outcome-observing tests and matching infrastructure |
| Need to ensure no cross-module dependency violations? | Require `ApplicationModules.verify()` |

**Takeaway:** `@ApplicationModuleTest` is the right choice when testing integration **inside module boundaries** with real Spring beans and controlled external dependencies. `@SpringBootTest` fits when evidence must cover **configuration and coordination across the entire application**. The two complement each other; combine them with unit/slice tests, event/database integration tests, and `ApplicationModules.verify()` to build a CI quality gate that is both fast and effective at catching architectural errors and regressions.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — `ApplicationModuleTest` and `BootstrapMode`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Reference — Testing Published Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
