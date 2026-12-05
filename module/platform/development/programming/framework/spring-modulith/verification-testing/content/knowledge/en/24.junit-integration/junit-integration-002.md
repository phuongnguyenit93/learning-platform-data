# Configuring Module Test Classes with JUnit Jupiter and Spring Modulith

## 1. Why Does Test Class Configuration Determine Module Verification Quality?

In a **modular monolith** architecture, a Spring Boot application may consist of application modules such as `order`, `inventory`, `payment`, and `notification`. These modules run in the same process but must respect dependency boundaries. A test placed in the wrong package, configured with the wrong bootstrap mode, or importing an overly broad Spring configuration can defeat the purpose of module-level testing.

For example, suppose you want to prove that `OrderService` rejects orders exceeding a quantity limit. If the test accidentally bootstraps the entire application, a configuration error in `notification` could cause the `order` test to fail before running any assertions. Conversely, if a test mocks every dependency yet claims to verify real integration with `inventory`, a passing result still does not prove that the `inventory` implementation works properly.

**Test class configuration** is the set of decisions regarding package placement, annotations, module scope, profiles, properties, replacement beans, infrastructure, and JUnit lifecycle. With Spring Modulith, `@ApplicationModuleTest` is the central annotation: it combines Spring Boot Test/Spring TestContext with scoping the `ApplicationContext` to an application module.

This lesson is part of the **JUnit integration** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** module. The goal of the module is to build skills in verifying boundaries via `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, testing events/databases/integrations, and establishing a **CI quality gate** to prevent invalid dependencies and regressions.

After this lesson, you will be able to:

- Place test classes in the right package so Spring Modulith identifies the target module.
- Choose `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES` based on the integration level you need to prove.
- Use `module`, `classes`, `extraIncludes`, and `webEnvironment` according to their responsibilities.
- Use `@ActiveProfiles`, `@TestPropertySource`, `@MockitoBean`, and `@TestConfiguration` appropriately.
- Write JUnit tests with real beans, `PublishedEvents`, business assertions, and bean-boundary checks.
- Manage transactions, context caching, test isolation, and CI architecture.

## 2. Test Class Location Is Part of the Configuration

Suppose the application is organized as follows:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── order/
│   │   ├── OrderService.java
│   │   └── OrderPlaced.java
│   ├── inventory/
│   │   ├── StockChecker.java
│   │   └── StockCheckerService.java
│   └── notification/
│       └── NotificationFacade.java
└── test/java/com/example/shop/
    └── order/
        ├── OrderModuleTests.java
        ├── OrderWithInventoryTests.java
        └── OrderWithFakeStockTests.java
```

Under default application module detection, `com.example.shop.order`, `com.example.shop.inventory`, and `com.example.shop.notification` are separate modules. When `OrderModuleTests` resides in `com.example.shop.order` or a subpackage like `com.example.shop.order.web`, Spring Modulith identifies **`order` as the target module**.

```mermaid
flowchart LR
    T[Test in package order] --> O[Target module: order]
    O --> I[Public API of inventory]
    N[notification] --> O
    T -. STANDALONE does not load .-> N
```

The arrow `A → B` means **A depends on B**. `order` references the public API of `inventory`; `notification` may listen to events from `order`, so the relationship points in the opposite direction.

**Practical rule:** Whenever possible, place tests inside the package of the module being verified. Do not put all module test classes into a shared `com.example.integrationtests` package and assume the framework automatically infers the target module.

## 3. Core Annotation: `@ApplicationModuleTest` and JUnit Jupiter

A minimal module test class:

```java
package com.example.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleTests {

    @Test
    void runsInsideOrderContext() {
        // Add real business assertions in the following sections.
    }
}
```

Under the hood:

1. **JUnit Jupiter** discovers and executes `@Test` methods.
2. **Spring TestContext/SpringExtension** loads the context and supports dependency injection, transactions, and test execution listeners.
3. **Spring Boot Test** creates the test application and evaluates auto-configurations.
4. **Spring Modulith** restricts component scanning, auto-configuration packages, and entity scanning packages to the selected application modules.

According to the current Javadoc, `@ApplicationModuleTest` is meta-annotated with `@SpringBootTest` and `@ModuleSlicing`. Therefore, for regular module tests you **do not need to add** `@SpringBootTest` or `@ExtendWith(SpringExtension.class)` just to get a Spring context. Only add custom extensions when the test truly needs them.

**By default**, `@ApplicationModuleTest` uses `BootstrapMode.STANDALONE` and `SpringBootTest.WebEnvironment.MOCK`. `MOCK` does not mean Spring Boot automatically creates `MockMvc` in all cases: Spring MVC tests typically also need `@AutoConfigureMockMvc`.

## 4. Test Class Attributes and Their Separate Responsibilities

| Attribute | Example | Role |
| --- | --- | --- |
| `mode` | `BootstrapMode.STANDALONE` | Selects the depth of module dependencies to load |
| `value` | `BootstrapMode.DIRECT_DEPENDENCIES` | Alias for `mode`; pick one consistent style |
| `extraIncludes` | `"notification"` | Adds one or more specific modules by logical name |
| `module` | `"order"` | Selects the target module when the test is outside a module package (Spring Modulith 1.3+) |
| `classes` | `ShopApplication.class` | Selects the root Spring Boot configuration class (Spring Modulith 1.3+) |
| `webEnvironment` | `SpringBootTest.WebEnvironment.MOCK` | Selects the web environment, not business modules |
| `verifyAutomatically` | `true` | Automatically verifies module structure on bootstrap (default `true`) |

There are no `testProfile`, `replaceWithMocks`, or `useMainMethod` attributes on `@ApplicationModuleTest`. For profiles/properties, use Spring Test annotations; for mock beans, use `@MockitoBean`. `useMainMethod` is an attribute of `@SpringBootTest`, not `@ApplicationModuleTest`.

### Module Sets by `BootstrapMode`

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    N[notification] --> O
```

| Mode for `order` Test | Modules Loaded in Graph Above | Goal |
| --- | --- | --- |
| `STANDALONE` (default) | `order` | Isolate business logic; mock or fake external APIs |
| `DIRECT_DEPENDENCIES` | `order`, `inventory` | Need real implementations of direct dependencies |
| `ALL_DEPENDENCIES` | `order`, `inventory`, `catalog` | Need the direct and transitive dependency chain |

`notification` is **not automatically added** to `ALL_DEPENDENCIES` of `order` because it depends *on* `order`. If you need to test a `notification` listener in the context of an `order` test, use `extraIncludes = "notification"` or write a test in the event-receiving module.

The sets above refer to **business application modules**, not all Spring beans. Spring Boot can still auto-configure datasources, transaction managers, security, and relevant infrastructure components.

## 5. Preparing the End-to-End Example

The example uses Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter according to **compatible** BOMs. `@MockitoBean` was introduced in Spring Framework 6.2. When upgrading to Boot 4/Modulith 2.x, check the starters and package imports for that version.

Maven dependencies excerpt for the project:

```xml
<dependencies>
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
</dependencies>
```

This is an addition for a Spring Boot Maven project that already manages versions and plugins, not a complete `pom.xml`. The basic example avoids databases/servers to isolate the topic of test class configuration.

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

File `src/main/java/com/example/shop/inventory/StockChecker.java` (public API):

```java
package com.example.shop.inventory;

public interface StockChecker {
    boolean available(String sku, int quantity);
}
```

File `src/main/java/com/example/shop/inventory/StockCheckerService.java` (real bean):

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class StockCheckerService implements StockChecker {

    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

Placing the interface in the root package of `inventory` allows the `order` module to call the **public API** without importing `inventory.internal` classes.

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.StockChecker;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockChecker stock;
    private final ApplicationEventPublisher events;
    private final int maxQuantity;

    public OrderService(StockChecker stock,
                        ApplicationEventPublisher events,
                        @Value("${orders.max-quantity:5}") int maxQuantity) {
        this.stock = stock;
        this.events = events;
        this.maxQuantity = maxQuantity;
    }

    public UUID place(String sku, int quantity) {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || quantity > maxQuantity) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        UUID id = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(id, sku, quantity));
        return id;
    }
}
```

`OrderService` depends on the `StockChecker` API, Spring's `ApplicationEventPublisher` infrastructure, and the `orders.max-quantity` property. Thus, the example demonstrates **module scope, property overrides, dependency mocking, and event assertions** without needing a database.

Add an independent bean in `notification`:

```java
package com.example.shop.notification;

import org.springframework.stereotype.Service;

@Service
public class NotificationFacade {

    public String status() {
        return "notification-ready";
    }
}
```

## 6. Standard Configuration: `STANDALONE`, Profile, Property, and Mock

File `src/test/java/com/example/shop/order/OrderModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import com.example.shop.inventory.StockChecker;
import com.example.shop.notification.NotificationFacade;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@ActiveProfiles("test")
@TestPropertySource(properties = "orders.max-quantity=4")
@ApplicationModuleTest
class OrderModuleTests {

    @Autowired OrderService orders;
    @Autowired ApplicationContext context;
    @Autowired Environment environment;

    @MockitoBean StockChecker stock;

    @Test
    @DisplayName("Valid order publishes the expected event")
    void acceptsOrderAndPublishesEvent(PublishedEvents events) {
        given(stock.available("SKU-01", 2)).willReturn(true);

        UUID id = orders.place("SKU-01", 2);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);
        then(stock).should().available("SKU-01", 2);

        assertThat(environment.getProperty(
                "orders.max-quantity", Integer.class)).isEqualTo(4);
        assertThat(context.getBeansOfType(NotificationFacade.class)).isEmpty();
    }

    @Test
    void rejectsQuantityAboveTestLimit(PublishedEvents events) {
        assertThatThrownBy(() -> orders.place("SKU-01", 5))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
        then(stock).shouldHaveNoInteractions();
    }

    @Test
    void rejectsUnavailableStock(PublishedEvents events) {
        given(stock.available("SKU-OUT", 1)).willReturn(false);

        assertThatThrownBy(() -> orders.place("SKU-OUT", 1))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("OUT_OF_STOCK");

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
        then(stock).should().available("SKU-OUT", 1);
    }
}
```

This test class includes several groups of configuration:

1. **`@ApplicationModuleTest`:** derives the target module from `com.example.shop.order`, defaulting to `STANDALONE`.
2. **`@ActiveProfiles("test")`:** activates the `test` profile; if the project has `application-test.yml`, Spring Boot loads the corresponding configuration.
3. **`@TestPropertySource`:** overrides the quantity limit, replacing the default `5` in `@Value` with `4`.
4. **`@MockitoBean StockChecker`:** registers a mock for the out-of-module API; does not load the `inventory` implementation.
5. **`@Autowired`:** injects the real `order` bean and test infrastructure.
6. **`PublishedEvents`:** Modulith utility via test parameter resolution, tracking published events.
7. **`@Tag`, `@DisplayName`, `@Test`:** from JUnit Jupiter, organizing and executing test cases.

**Scope of proof:** this is a module integration test checking the real `OrderService` with mocked stock responses. It **does not prove** that the real `StockCheckerService` algorithm works or that a `notification` listener processed the event.

By default, `@MockitoBean` can create a bean even when no implementation is in the context. **Do not use** `enforceOverride = true` here, because that option requires an existing real bean to replace. On older Spring Boot versions, `@MockBean` may be required; choose the annotation matching your actual stack version.

## 7. Configuring to Use Real Module Dependencies

When you need to prove that `OrderService` works with the real `inventory` implementation, remove the mock and choose:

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
    void callsRealInventoryImplementation() {
        UUID id = orders.place("SKU-READY", 2);
        assertThat(id).isNotNull();
    }
}
```

In this example, the `order → inventory` relationship is detected by the `ApplicationModules` model because `order` references the public API `StockChecker`. `DIRECT_DEPENDENCIES` loads `inventory`, so Spring creates the real `StockCheckerService` bean. `notification` is not automatically included because it is not a dependency of `order`.

If `inventory` depends on a bean from `catalog` (`inventory → catalog`), `DIRECT_DEPENDENCIES` may still miss the `catalog` bean. When the test needs the real dependency chain, consider `ALL_DEPENDENCIES`; otherwise, mocking or faking deeper dependencies may make more sense.

**Do not widen `mode` merely to hide errors:** A bean belonging to the current module might be missing due to `@Profile`, `@Conditional`, or misconfigured datasource settings. Those issues are not properly solved by loading every module.

## 8. Specifying `module` and `classes` When Tests Live Outside Module Packages

A project might centralize integration tests in a `com.example.integrationtests` package, which is **not** under `com.example.shop.order`. In that case, Spring Modulith cannot infer the target module from the test class package alone.

Since **Spring Modulith 1.3**, `@ApplicationModuleTest` supports:

- `module = "order"`: selects the **target module by logical name**.
- `classes = ShopApplication.class`: specifies the **root Spring Boot configuration class** when `@SpringBootApplication` cannot be discovered through parent packages.

File `src/test/java/com/example/integrationtests/ExternalOrderModuleTests.java`:

```java
package com.example.integrationtests;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import java.util.UUID;
import com.example.shop.ShopApplication;
import com.example.shop.inventory.StockChecker;
import com.example.shop.order.OrderPlaced;
import com.example.shop.order.OrderService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
    module = "order",
    classes = ShopApplication.class
)
class ExternalOrderModuleTests {

    @Autowired OrderService orders;
    @MockitoBean StockChecker stock;

    @Test
    void selectsOrderModuleExplicitly(PublishedEvents events) {
        given(stock.available("SKU-01", 1)).willReturn(true);

        UUID id = orders.place("SKU-01", 1);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);
    }
}
```

Here `module` selects the **business boundary**, while `classes` selects the **application configuration**. Supplying `ShopApplication.class` **does not disable module slicing** in `@ApplicationModuleTest`. If the test is already inside the `order` package and Spring Boot can find the root configuration, these two attributes are usually unnecessary.

The value `"order"` is the **logical** name recognized by the `ApplicationModules` model. In projects with custom module naming, the logical name does not necessarily match the folder name.

## 9. Adding Event-Receiving Modules with `extraIncludes`

Suppose `order` publishes `OrderPlaced`; the `notification` module receives the event and sends a notification. If the listener in `notification` depends on the public event type from `order`, the dependency graph may be `notification → order`. This is the **reverse** direction of dependencies outgoing from `order`.

An `order` test class wanting to additionally load the listener can declare:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(extraIncludes = "notification")
class OrderNotificationFlowTests {
    // @Test verifying the outcome produced by the notification listener.
}
```

The snippet above illustrates **scope configuration** only, not a complete event test. You must implement a real listener, assertions on the processing result, and event infrastructure. Moreover, `OrderService` in our example still needs `StockChecker`: when the test only loads `order` + `notification`, add a mock/fake for that API or choose a mode that loads real `inventory`.

`extraIncludes` does not legitimize an illegal dependency, nor does it automatically create a database or message broker. If the listener is asynchronous/transactional, use `Scenario` to wait for resulting events or persisted state once infrastructure requirements are met.

## 10. Configuring Test Beans with `@TestConfiguration` and `@Import`

Not every test needs Mockito. A **fake** with deterministic rules is sometimes easier to read and reuse. `@TestConfiguration` defines beans meant for the test environment; `@Import` adds that configuration to the context.

File `src/test/java/com/example/shop/order/StubStockConfiguration.java`:

```java
package com.example.shop.order;

import com.example.shop.inventory.StockChecker;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration
class StubStockConfiguration {

    @Bean
    StockChecker stockChecker() {
        return (sku, quantity) ->
                "SKU-FAKE".equals(sku) && quantity <= 2;
    }
}
```

File `src/test/java/com/example/shop/order/OrderWithFakeStockTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(StubStockConfiguration.class)
class OrderWithFakeStockTests {

    @Autowired OrderService orders;

    @Test
    void acceptsPredefinedFixture() {
        UUID id = orders.place("SKU-FAKE", 2);
        assertThat(id).isNotNull();
    }
}
```

The test still uses `STANDALONE`, while `@Import` registers **a specific bean** managed by the test. This differs from loading the **entire `inventory` module** via `mode`. Do not attach both a mock and a fake for the same API on a single test class unless you are intentionally testing bean override behavior.

| Dependency Provisioning Approach | Best Used When | Limitations |
| --- | --- | --- |
| `@MockitoBean` | Stubbing and verifying external API calls per test case | Does not test the real implementation |
| `@TestConfiguration` + `@Import` | Needing a test fake/adapter with fixed behavior | Must manage fake state if mutable |
| Spring Test's newer `@TestBean` | Providing a test bean from a factory method | Depends on Spring Framework version |
| `DIRECT_DEPENDENCIES` | Needing the real implementation of a dependent module | May pull in datasources and transitive dependencies |

## 11. Web Adapters, Persistence, and Choosing Test Slices

`@ApplicationModuleTest` tests **multiple layers within a module**, not just plain services. Test class configuration changes when the target shifts to HTTP adapters or repositories.

### 11.1. Web Adapter with `MockMvc`

If the `order` module has a REST controller in package `order.web`, you can use:

```java
package com.example.shop.order.web;

import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrderWebAdapterTests {
    // @Autowired MockMvc and @Test assertions on HTTP status/JSON.
}
```

This is a **configuration skeleton**, requiring the web starter, a real controller, and corresponding `MockMvc` assertions. `MOCK` does not open a real HTTP port. If you must test an embedded server over the network, use `webEnvironment = RANDOM_PORT` with an appropriate HTTP client.

**Compatibility:** The `@AutoConfigureMockMvc` import above is for **Spring Boot 3.x**. Spring Boot 4.x uses package `org.springframework.boot.webmvc.test.autoconfigure`. Check your project's exact dependencies and versions before copying.

### 11.2. Repository/JPA

When the `order` module has `OrderRepository`, entities, and a test datasource, the test class can use transactions:

```java
package com.example.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@ActiveProfiles("test")
class OrderJpaModuleTests {

    @Test
    @Transactional
    void persistsAndReadsOrder() {
        // @Autowired OrderRepository and assertions:
        // requires JPA starter, datasource, entities, and appropriate schema.
    }
}
```

This is **not yet a runnable standalone persistence test**: you must add repositories, data, and assertions. `@Transactional` on a test typically rolls back synchronous transactions managed by Spring Test, but it does not automatically create a datasource or transaction manager.

If a listener runs `AFTER_COMMIT`, on an async thread, or in a separate transaction, JUnit transaction rollback **does not guarantee** rolling back all side effects. With `Scenario`, transaction infrastructure and cleanup for committed data are needed.

### 11.3. Slicing by Module vs. Slicing by Technical Layer

`@WebMvcTest` or `@DataJpaTest` creates a **horizontal slice by technical layer**. `@ApplicationModuleTest` creates a **vertical slice by business module**, which can include controllers, services, and repositories when properly configured.

Starting with **Spring Modulith 2.1**, `@ModuleSlicing` is published as the foundation for combining module slicing with Spring Boot slice tests. **In Spring Modulith 1.4**, `@ApplicationModuleTest` already provides module tests, but does not expose a standalone `@ModuleSlicing` annotation like the 2.1 API; do not copy 2.1 snippets into a 1.4 application if the dependency lacks it. Avoid putting both `@SpringBootTest` and `@DataJpaTest` on the same class and assuming Spring combines the two test bootstrappers.

## 12. JUnit Lifecycle, Transactions, and Spring Context Cache

In an `@ApplicationModuleTest` class, JUnit Jupiter still runs `@BeforeEach`, `@AfterEach`, `@Test`, `@Tag`, and assertions. However, the **test instance lifecycle** differs from the **Spring `ApplicationContext` lifecycle**.

| Component | Effect |
| --- | --- |
| `@BeforeEach` | Prepares fixtures before each test method |
| `@TestInstance(PER_METHOD/PER_CLASS)` | Determines whether JUnit creates a new test instance or reuses one |
| `@ActiveProfiles` | Selects beans/properties by profile; may create a new context cache key |
| `@TestPropertySource` | Overrides properties of the test context |
| `@MockitoBean` / `@Import` | Customizes beans, affecting context configuration |
| `mode` / `extraIncludes` | Changes module scope, typically creating a different context configuration |
| `@DirtiesContext` | Instructs Spring to remove the context from cache and recreate it when needed |

Spring TestContext caches contexts with **equivalent configurations** to reuse them across test classes. Using many unnecessary variations of profiles/properties/mocks or annotating every test with `@DirtiesContext` can slow down the suite.

In Spring Modulith **1.4**, the `@ApplicationModuleTest` Javadoc includes meta-annotations `@TestInstance(PER_CLASS)` and `@TestConstructor(autowireMode = ALL)`; keep this in mind when using constructor injection and test instance state. Regardless of whether JUnit creates one or multiple test instances, **Spring singletons and databases are not automatically reset** per method.

To observe caching:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.springframework.modulith=DEBUG
```

TestContext logs help determine whether a context was reused or newly created; Modulith logs show which modules are bootstrapped. Do not rely on test execution order, mutable static variables, or leftover data from previous tests.

## 13. Diagnosing Test Class Configuration Errors

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| Cannot determine target module | Test class is outside any module package | Place the test inside the module or use `module`/`classes` if supported by your version |
| Cannot find `@SpringBootApplication` class | Spring Boot cannot discover the root configuration via parent packages | Declare `classes = ShopApplication.class` when needed |
| `UnsatisfiedDependencyException` on an out-of-module API | `STANDALONE` does not load external implementations | Use `@MockitoBean`/fake or widen `mode` purposefully |
| Bean belonging to current module is still missing | Missing `@Service`/`@Bean`, unsatisfied profile, or conditional | Check package, scanning, and bean configuration |
| `@MockitoBean` fails to compile | Spring Framework is too old or wrong import | Check BOM; use `@MockBean` if supported on an older stack |
| `PublishedEvents` fails to resolve | Missing Modulith extension/starter or wrong test annotation | Check `spring-modulith-starter-test` and `@ApplicationModuleTest` |
| `Scenario` times out | Listener not loaded, transaction not committed, or async error | Check `mode`/`extraIncludes`, transaction manager, and listener logs |
| JPA datasource/schema error | Persistence infrastructure not ready | Configure H2/Testcontainers, migrations, and entities/repositories properly |
| Web test receives `401`/`403` | Security filter or CSRF | Configure test users/roles, CSRF, and `spring-security-test` appropriately |
| Out-of-module bean appears unexpectedly | `@Import`, custom `@ComponentScan`, or test configuration creating the bean | Check the bean source and narrow the configuration |
| Module test passes but architecture test fails | Code depends on an internal API of another module | Fix the dependency/architectural violation; do not just widen `mode` |
| Suite is slow due to many created contexts | Inconsistent profiles, properties, mocks/modes, or excessive `@DirtiesContext` | Reduce unnecessary configuration variants; inspect cache logs |

When investigating, ask in order: **Did JUnit discover the test? Did the Spring context load? Is the target module right? Which beans are missing/extra? Which properties/profiles were applied? Do the assertions prove the right goal?**

## 14. Architectural Verification and CI Quality Gates

A module test that starts up successfully **does not prove** that all dependencies across the application are valid. For instance, `order` could import a class from `inventory.internal`, and an expanded test could still run even though boundaries were broken.

Write a JUnit test **without a Spring context** to verify architecture:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void modulesRespectDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` validates architectural constraints and dependencies between application modules. `@ApplicationModuleTest` also has `verifyAutomatically = true` by default, but a dedicated architecture test provides a **clear quality gate** even when CI runs only a subset of module integration tests.

A balanced pipeline may include:

1. **JUnit unit tests:** pure Java rules, no Spring needed.
2. **`STANDALONE` module tests:** real beans inside the module, mocked/faked external APIs, verifying outbound events.
3. **Module integration tests:** `DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES` or `extraIncludes` for multi-module flows.
4. **DB/event/web tests:** datasources, transactions, brokers, and HTTP as required.
5. **Full `@SpringBootTest`:** at least a small suite guarding whole-application startup and wiring.
6. **Architecture gate:** mandatory `ApplicationModules.verify()`, never skipped just because functional tests are green.

With Maven or Gradle, JUnit tests run through configured test tasks (e.g., `./mvnw test` or `./gradlew test`). `@Tag("module")` helps group tests, yet the pipeline must still run the architecture gate and full regression according to project policy.

## 15. Practice Exercises

1. Put `OrderModuleTests` in `com.example.shop.order`, then move it to `com.example.integrationtests`. Try omitting `module`/`classes` to observe the failure; explain what problem each attribute solves.
2. Run the test with `orders.max-quantity=4`. Change it to `2` and add business assertions proving the new setting is applied correctly.
3. Remove `@MockitoBean StockChecker` from the `STANDALONE` test and rerun. Read the context startup root cause, then fix it first with a mock and next with `DIRECT_DEPENDENCIES`.
4. Have `inventory` depend on `catalog`. Explain why `DIRECT_DEPENDENCIES` may still lack `catalog` beans and when to use a fake or `ALL_DEPENDENCIES`.
5. Write `OrderWithFakeStockTests` with `@TestConfiguration` + `@Import`; compare it with Mockito in terms of verification, stability, and context caching.
6. Create an `OrderPlaced` listener in `notification`. Compare a `STANDALONE` test checking event publication with an `extraIncludes`/`Scenario` test verifying consumer handling.
7. Add a JPA repository for `order`, test datasource/schema, and `@Transactional`. Explain why an after-commit listener may need separate cleanup.
8. Add a REST adapter in `order.web`; write an `@AutoConfigureMockMvc` module test with HTTP assertions, then compare it with `@WebMvcTest` testing only the controller.
9. Enable DEBUG for `org.springframework.test.context.cache`, run two test classes with different profiles/properties, and analyze how many contexts are created.
10. Intentionally make `order` depend on `inventory.internal`. Run `ApplicationModules.verify()` and explain why `ALL_DEPENDENCIES` cannot fix an architectural violation.

### Pre-Commit Checklist for Module Test Classes

| Question | Passing Criterion |
| --- | --- |
| Is the test class in the right module package? | Spring Modulith selects the intended target module |
| Does `mode` match the assertion goal? | Scope is not widened to mask errors |
| Are out-of-module dependencies controlled? | Target module uses real beans; mocks/fakes target APIs properly |
| Are profiles/properties independent of CI environments? | No reliance on production config or test execution order |
| Is DB/web/event infrastructure sufficient where needed? | Infra errors are not mistaken for module scoping issues |
| Do event assertions include a correlation ID? | Verifies the exact event triggered by the current test case |
| Are fixtures/transactions cleaned up appropriately? | Results do not depend on previous runs |
| Is the architecture quality gate active? | `ApplicationModules.verify()` blocks invalid dependencies |

**Key takeaway:** Configuring a module test class is more than slapping on `@ApplicationModuleTest`. Package placement selects the target module; `mode`/`extraIncludes` choose which modules load; `@ActiveProfiles`/`@TestPropertySource` shape the environment; `@MockitoBean`/`@TestConfiguration` control dependencies; and JUnit Jupiter alongside Spring TestContext orchestrates the lifecycle. Combine these deliberate choices with `ApplicationModules.verify()` to verify both behavior and architectural boundaries in CI.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Javadoc — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith 1.4 Javadoc — `ApplicationModuleTest` and JUnit Lifecycle](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — Testing with Environment Profiles](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/env-profiles.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework Reference — `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [JUnit User Guide — Test Lifecycle and Organization](https://docs.junit.org/current/user-guide/)
