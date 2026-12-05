# JUnit 5 Extension and Spring TestContext in Spring Modulith Testing

## 1. Why Do We Need to Understand Both JUnit 5 and Spring TestContext?

A Spring Modulith application is divided into **application modules** such as `order`, `inventory`, `billing`, and `notification`. When testing a module, developers typically want to run familiar JUnit Jupiter test methods (`@Test`, `@BeforeEach`, assertions) while still needing Spring capabilities: creating an `ApplicationContext`, injecting real beans, selecting profiles, managing transactions, and recording application events.

JUnit 5 by itself does **not** create Spring beans. Nor does Spring decide which test cases to run, how to name tests, or how to perform assertions. The two frameworks collaborate through the **JUnit Jupiter Extension API** and the **Spring TestContext Framework**. Spring Modulith adds another layer to restrict the context to application module boundaries.

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, this skill serves the goal of verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, testing events/databases/integrations, and integrating verifications into a **CI quality gate** to detect invalid dependencies or regressions.

### After This Lesson, You Will Be Able To

- Distinguish between **JUnit Platform**, **JUnit Jupiter**, `Extension`/`ParameterResolver`, and **Spring TestContext**.
- Explain the roles of `SpringExtension`, `TestContextManager`, and `TestExecutionListener` implementations.
- Use `@SpringJUnitConfig`, `@SpringBootTest`, and `@ApplicationModuleTest` for their intended purposes.
- Write module tests using real beans, JUnit `TestInfo`, and Spring Modulith `PublishedEvents` in the same `@Test` method.
- Know when `Scenario` requires a transaction manager, when `@Transactional` rolls back, and why async listeners are a special case.
- Manage lifecycle, context caching, mocks, profiles, and test groups in CI, combined with `ApplicationModules.verify()` to protect boundaries.

## 2. Three Layers of Responsibility: JUnit → Spring TestContext → Spring Modulith

```mermaid
flowchart TD
    J[JUnit Jupiter Engine] --> E[JUnit Extension API]
    E --> SE[SpringExtension]
    SE --> TM[TestContextManager]
    TM --> TC[TestContext + TestExecutionListeners]
    TC --> AC[Spring ApplicationContext]
    AC --> BEAN[Spring beans / transaction / events]
    E --> MP[Modulith ParameterResolvers]
    MP --> PE[PublishedEvents / Scenario]
    M[ApplicationModuleTest / Module slicing] --> AC
    AC --> T[Test assertions]
    PE --> T
```

| Layer | Representative Components | Primary Role |
| --- | --- | --- |
| **JUnit Platform/Jupiter** | `@Test`, `@BeforeEach`, `@ParameterizedTest`, `TestInfo`, `@Tag` | Discover, schedule, and run tests, and provide extensions/lifecycle |
| **Spring TestContext** | `SpringExtension`, `TestContextManager`, `@ContextConfiguration`, `@Autowired`, `@Transactional` | Create and reuse contexts, inject beans, manage test transactions/data |
| **Spring Boot Test** | `@SpringBootTest`, `@ActiveProfiles`, `@AutoConfigureMockMvc` | Bootstrap Spring Boot and relevant auto-configurations |
| **Spring Modulith Test** | `@ApplicationModuleTest`, `BootstrapMode`, `PublishedEvents`, `Scenario` | Bootstrap only selected modules, record events, and support integration scenarios |

Several important distinctions:

1. **JUnit Jupiter** executes `@Test` methods; it does not know which `OrderService` is a Spring bean.
2. **`SpringExtension`** is the bridge between JUnit Jupiter and Spring TestContext, not a `BootstrapMode` of Spring Modulith.
3. **Spring Modulith** identifies the target module and limits the context scope. It does not replace the JUnit engine or TestContext.
4. **`PublishedEvents` and `Scenario`** are Modulith testing utilities that can be provided as test method parameters via JUnit parameter resolvers.

## 3. How Does the JUnit Jupiter Extension API Work?

JUnit 5 consists of JUnit Platform, Jupiter, and other components. The **Jupiter Extension API** enables frameworks to extend the test lifecycle without requiring developers to manually invoke object initialization/destruction functions.

An extension can implement one or more interfaces such as:

| Extension API | Timing / Capability | Use Case |
| --- | --- | --- |
| `BeforeAllCallback` | Before tests in the class | Prepare shared resources |
| `BeforeEachCallback` | Before each test case | Prepare per-test state |
| `TestInstancePostProcessor` | After JUnit creates the test instance | Inject dependencies into the test instance |
| `ParameterResolver` | When a test/lifecycle method needs parameters | Provide `TestInfo`, Spring beans, or test-specific objects |
| `BeforeTestExecutionCallback` / `AfterTestExecutionCallback` | Around the execution of a `@Test` method | Execution timing, tracing |
| `AfterEachCallback` | After a test | Clean up resources or listener state |
| `ExecutionCondition` | Before deciding whether to run a test | Conditionally enable/disable tests |

### A JUnit Extension Without Spring

This example measures the execution time of a `@Test` method using two callbacks. File `TimingExtension.java`:

```java
package com.example.shop.testing;

import org.junit.jupiter.api.extension.AfterTestExecutionCallback;
import org.junit.jupiter.api.extension.BeforeTestExecutionCallback;
import org.junit.jupiter.api.extension.ExtensionContext;

public class TimingExtension
        implements BeforeTestExecutionCallback, AfterTestExecutionCallback {

    private static final ExtensionContext.Namespace NAMESPACE =
            ExtensionContext.Namespace.create(TimingExtension.class);

    @Override
    public void beforeTestExecution(ExtensionContext context) {
        context.getStore(NAMESPACE).put("start", System.nanoTime());
    }

    @Override
    public void afterTestExecution(ExtensionContext context) {
        Long start = context.getStore(NAMESPACE).remove("start", Long.class);
        if (start != null) {
            long elapsedNanos = System.nanoTime() - start;
            System.out.printf("%s: %d ns%n",
                    context.getDisplayName(), elapsedNanos);
        }
    }
}
```

Register the extension using `@ExtendWith`:

```java
package com.example.shop.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

@ExtendWith(TimingExtension.class)
class SimpleJUnitTests {

    @Test
    void addsNumbers() {
        assertEquals(4, 2 + 2);
    }
}
```

The extension above does **not** create a Spring context and does **not** inject beans. This is a foundational example showing how JUnit registers callbacks; `SpringExtension` is also built on the Extension API, but performs tasks related to Spring TestContext.

## 4. SpringExtension and TestContextManager

`SpringExtension` is the component that integrates Spring TestContext into JUnit Jupiter. When a test has `@ExtendWith(SpringExtension.class)`, the extension can:

- Prepare the `TestContext` and load the `ApplicationContext` according to configuration.
- Inject beans into Spring-supported fields/constructors/method parameters.
- Invoke `TestExecutionListener` instances before and after test execution.
- Apply test transactions, SQL scripts, profiles, bean overrides, and many other utilities.
- Reuse the `ApplicationContext` based on the Spring TestContext cache key.

`TestContextManager` coordinates the `TestExecutionListener` instances; for example, `DependencyInjectionTestExecutionListener` supports bean injection and `TransactionalTestExecutionListener` supports test transactions. You **do not need to manually instantiate a `TestContextManager` or invoke listeners** in regular tests.

### Example with `@SpringJUnitConfig`

The following snippet shows using JUnit Jupiter + Spring **without** Spring Boot or Spring Modulith:

```java
package com.example.shop.testing;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInfo;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(PriceCalculatorTests.TestConfig.class)
class PriceCalculatorTests {

    @Autowired PriceCalculator calculator;

    @Test
    void calculatesTotal(@Autowired PriceCalculator fromParameter,
                         TestInfo testInfo) {
        assertThat(calculator.total(10, 3)).isEqualTo(30);
        assertThat(fromParameter).isSameAs(calculator);
        assertThat(testInfo.getDisplayName()).isNotBlank();
    }

    static class PriceCalculator {
        int total(int price, int quantity) {
            return price * quantity;
        }
    }

    @Configuration
    static class TestConfig {
        @Bean
        PriceCalculator priceCalculator() {
            return new PriceCalculator();
        }
    }
}
```

In this example, `@SpringJUnitConfig` combines registering `SpringExtension` with `@ContextConfiguration`. Spring provides `PriceCalculator` to the `@Autowired` field **and** the `@Autowired` parameter; JUnit Jupiter provides `TestInfo`. These are two different parameter resolution sources that can coexist.

### Registering Extensions in Spring Boot and Spring Modulith

With the Spring Boot 3.x/JUnit Jupiter 5 stack, `@SpringBootTest` is already meta-annotated with `SpringExtension`. `@ApplicationModuleTest` also integrates Spring Boot Test and Modulith's extensions/parameter resolvers. Therefore, you typically **do not need to add**:

```java
// Usually redundant on an @ApplicationModuleTest:
// @ExtendWith(SpringExtension.class)
// @ApplicationModuleTest
```

Adding `@ExtendWith` for **application-specific extensions** may still be necessary, such as `TimingExtension` or a `ScenarioCustomizer`. Simply avoid registering duplicate extensions already provided by the composite annotations.

> **Regarding versions:** This lesson presents usage familiar with Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5 (choose compatible BOM versions). In Spring Framework 7.0, `SpringExtension` requires JUnit Jupiter 6 or higher. Therefore, when upgrading to Spring Boot 4.x/Spring Modulith 2.x, consult the new version's documentation and configure the corresponding test engine.

## 5. Creating a Sample Project and Placing Module Tests Correctly

The following sample is sufficient to demonstrate **JUnit lifecycle + Spring DI + Modulith context slicing + event assertions** without needing a database or message broker.

### 5.1. Dependencies and Structure

With Maven and Spring Boot 3.x, add the following typical dependencies; versions are managed by compatible Spring Boot/Spring Modulith BOMs:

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

`spring-boot-starter-test` provides JUnit Jupiter, AssertJ, Mockito, and Spring Test support for the respective stack. `spring-modulith-starter-test` provides module testing capabilities along with `PublishedEvents`/`Scenario`. You do not need to add the `spring-modulith-junit` artifact yet: that artifact is for **change-aware test execution** and will be introduced separately in Section 11.

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── order/
│   │   ├── OrderService.java
│   │   └── OrderSubmitted.java
│   └── billing/
│       └── BillingFacade.java
└── test/java/com/example/shop/
    ├── order/
    │   └── OrderModuleIntegrationTests.java
    └── ModuleArchitectureTests.java
```

With the default module detection mechanism, `order` and `billing` are two application modules. A test placed in `com.example.shop.order` will select `order` as the target module when annotated with `@ApplicationModuleTest`.

### 5.2. Root Spring Boot Configuration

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

### 5.3. Event and Real Bean in the `order` Module

File `src/main/java/com/example/shop/order/OrderSubmitted.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderSubmitted(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID submit(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        UUID id = UUID.randomUUID();
        events.publishEvent(new OrderSubmitted(id, sku, quantity));
        return id;
    }
}
```

The example uses a real `ApplicationEventPublisher` in the Spring context. It only demonstrates **publishing an event**, not simulating order persistence or event processing via a database.

### 5.4. Bean in the `billing` Module Outside the Test Target

```java
package com.example.shop.billing;

import org.springframework.stereotype.Service;

@Service
public class BillingFacade {
    public String status() {
        return "billing-ready";
    }
}
```

With a `STANDALONE` test belonging to `order` and no special imports/custom scanning, Spring does not automatically component-scan the `BillingFacade` bean in the `billing` module.

## 6. An `@ApplicationModuleTest` Using Both JUnit and Spring/Modulith

File `src/test/java/com/example/shop/order/OrderModuleIntegrationTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import com.example.shop.billing.BillingFacade;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInfo;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@Tag("module")
@ApplicationModuleTest
class OrderModuleIntegrationTests {

    @Autowired OrderService orders;
    @Autowired ApplicationContext context;

    @BeforeEach
    void checksJUnitLifecycle(TestInfo info) {
        assertThat(info.getDisplayName()).isNotBlank();
    }

    @Test
    @DisplayName("Valid order publishes OrderSubmitted")
    void publishesOrderEvent(PublishedEvents events) {
        UUID id = orders.submit("SKU-01", 2);

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::orderId, id))
                .hasSize(1);

        assertThat(context.getBeansOfType(BillingFacade.class)).isEmpty();
    }

    @Test
    void rejectsInvalidOrder(PublishedEvents events) {
        assertThatThrownBy(() -> orders.submit("", 1))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

Precise breakdown of what happens:

1. **JUnit Jupiter** sees `@Test`, runs `@BeforeEach` before each test, supplies `TestInfo`, and renders `@DisplayName`.
2. **SpringExtension/TestContext** creates or reuses the `ApplicationContext` and injects `OrderService` and `ApplicationContext` into the `@Autowired` fields.
3. **Spring Modulith** selects the `order` module based on the test class's package, defaulting to `BootstrapMode.STANDALONE`; therefore, it does not automatically create the `BillingFacade` bean.
4. **Modulith parameter resolver** provides `PublishedEvents` as a `@Test` method parameter, capturing events published during the test run.
5. **AssertJ** verifies the event has the right type/correlation ID and that no event is published when the request is rejected.

The example focuses on JUnit/TestContext mechanics, so it does not start a web server, use a datasource, or require mocking out-of-module dependencies. It does **not** prove that a listener in another module received or processed the event.

### Why Check Events by `orderId`?

If you only assert "there is at least one `OrderSubmitted`", events from unrelated scenarios could produce a false green result. Using `matching(OrderSubmitted::orderId, id)` ties the assertion to the **specific trigger of the current test**, which is especially important in suites with asynchronous events.

## 7. ParameterResolver: Distinguishing Who Provides Each Parameter

Multiple parameter types can appear in a JUnit method:

| Parameter | Provider / Parameter Resolver | Example |
| --- | --- | --- |
| `TestInfo` | JUnit Jupiter built-in | `void test(TestInfo info)` |
| `TestReporter` | JUnit Jupiter built-in | `void test(TestReporter reporter)` |
| `ApplicationContext` | `SpringExtension` / Spring TestContext | `void test(ApplicationContext context)` |
| Any Spring bean | `SpringExtension` when parameter has `@Autowired`, `@Qualifier`, or `@Value` as appropriate | `void test(@Autowired OrderService orders)` |
| `PublishedEvents` or `AssertablePublishedEvents` | Spring Modulith test extension | `void test(PublishedEvents events)` |
| `Scenario` | Spring Modulith scenario extension | `void test(Scenario scenario)` |
| Data from `@CsvSource`/`@MethodSource` | JUnit Jupiter parameterized test | `void test(String sku, int quantity)` |

An example combining three parameter sources in the **same test**:

```java
@Test
void combinesResolvers(TestInfo info,
                       @Autowired OrderService service,
                       PublishedEvents events) {
    assertThat(info.getDisplayName()).isNotBlank();

    UUID id = service.submit("SKU-02", 1);
    assertThat(events.ofType(OrderSubmitted.class)
            .matching(OrderSubmitted::orderId, id))
            .hasSize(1);
}
```

The snippet above is an **additional method inside the `OrderModuleIntegrationTests` class** from Section 6; it uses the imports and types already declared there.

### Warning About Constructor Injection

Spring supports injecting beans into test constructors using `@Autowired` or `@TestConstructor(autowireMode = ALL)`. Some versions of `@ApplicationModuleTest` are also meta-annotated with `@TestConstructor(autowireMode = ALL)`. When **Spring claims full responsibility for resolving the constructor**, another `ParameterResolver` may not be used for that same constructor.

For `PublishedEvents`/`Scenario`, the cleanest and least conflict-prone approach is to **declare them as parameters of the `@Test` method**, just as the Spring Modulith documentation illustrates. Do not register another resolver for those exact same parameter types when the Modulith extension already provides them.

If you encounter a `ParameterResolutionException`, check for: missing annotation/extension, missing test dependency, unsupported parameter type, or multiple `ParameterResolver` instances claiming the same parameter. Do not solve the error by randomly adding multiple `@ExtendWith` annotations.

## 8. `Scenario`: JUnit Parameter Injection for Event Flows

`PublishedEvents` tells you **an event was published**. When a test needs to wait for a listener to process asynchronously, a resulting event, or a state change, Spring Modulith provides `Scenario`.

A **structural example**, requiring an `OrderWorkflow` bean, `OrderHandled`, and appropriate transaction/listener infrastructure in a real application:

```java
@Test
void waitsForAsyncFlow(Scenario scenario) {
    UUID id = UUID.randomUUID();

    scenario.stimulate(() -> workflow.request(id, "SKU-01"))
            .andWaitAtMost(Duration.ofSeconds(5))
            .forEventOfType(OrderHandled.class)
            .matching(event -> event.orderId().equals(id))
            .toArriveAndVerify(event ->
                    assertThat(event.orderId()).isEqualTo(id));
}
```

Unlike the complete example in Section 6, this snippet **cannot be copied and run standalone yet**: `workflow`, `OrderHandled`, and transaction infrastructure must be declared. An appropriate `PlatformTransactionManager` or `TransactionOperations` needs to be configured for the stimulus/transactional listeners to work as designed.

Key points to remember about Spring TestContext and JUnit:

- `Scenario` is injected by the Modulith extension into the test method; it cannot be `@Autowired` into a regular application bean.
- `Scenario.stimulate(...)` and `Scenario.publish(...)` use transactional execution for the stimulus so `@TransactionalEventListener`s run after commit.
- Waiting for events/state has an explicit timeout; do not use `Thread.sleep(...)` as the sole completion criterion.
- When a stimulus commits in a separate transaction or a listener runs on another thread/transaction, the test method's default rollback does **not** cover all side effects. Use isolated cleanup/fixtures if a database is involved.

## 9. JUnit Lifecycle and Transactions in Spring TestContext

With `@ApplicationModuleTest`, you still use JUnit annotations such as `@BeforeEach`, `@AfterEach`, `@BeforeAll`, and `@AfterAll`. However, you must distinguish between the **test instance lifecycle**, the **Spring context lifecycle**, and the **test transaction lifecycle**.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant S as SpringExtension
    participant M as TestContextManager
    participant C as ApplicationContext
    J->>S: Prepare test instance
    S->>M: prepareTestInstance(...)
    M->>C: Retrieve context from cache or create new
    C-->>M: Bean definitions and beans
    M-->>J: Inject dependencies
    J->>S: beforeEach / beforeTestExecution
    S->>M: Activate listeners / transaction if present
    J->>J: @BeforeEach and @Test
    J->>S: afterTestExecution / afterEach
    S->>M: Rollback or cleanup per configuration
```

### `@TestInstance` Is Not Context Scope

JUnit Jupiter normally creates a **new test instance per method** (`PER_METHOD`), unless configured otherwise. `PER_CLASS` uses a single shared instance for the test class. Some versions of `@ApplicationModuleTest` are meta-annotated with `@TestInstance(PER_CLASS)` to adjust lifecycle behavior; check the Javadoc for the **exact version** in your project before relying on it.

Whether JUnit creates a new test instance or not, the **Spring `ApplicationContext` may still be cached and reused**. Do not assume "JUnit creates a new instance so all Spring singleton beans are automatically reset." For state held in singletons, reset fixtures properly.

### `@Transactional` for Tests

Spring TestContext supports `@Transactional` on a test class or test method if the `ApplicationContext` has a `PlatformTransactionManager`. By default, the test transaction is **rolled back** after the test.

```java
package com.example.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
class OrderJpaModuleTests {

    @Test
    @Transactional
    void savesAndReadsEntity() {
        // Assumes the test already has an appropriate repository/entity/datasource.
        // Data written synchronously within the test-managed transaction will roll back.
    }
}
```

This snippet is a **configuration template**, not a complete persistence test: to run it, you must declare JPA/JDBC repositories, a datasource, schema, and assertions. `@Transactional` also does **not** create a transaction manager if the application does not have one.

In particular:

1. JUnit's `@BeforeEach` and `@AfterEach` run inside the test-managed transaction if the test method uses `@Transactional` under TestContext rules.
2. `@BeforeAll` and `@AfterAll` do **not** automatically participate in each test method's transaction.
3. An `AFTER_COMMIT` listener will not take the after-commit branch if the test transaction ultimately **rolls back** instead of committing.
4. `Scenario` or HTTP requests through a real server typically run in a separate transaction/thread; side-effect data may **not** roll back with the test method.
5. *Preemptive* timeouts in tests may execute the body on a different thread from the one Spring bound the transaction to, causing unintended data leaks.

For JPA tests, use per-test isolated data, an explicit schema, and `@Sql`, cleanup, or Testcontainers when needed. Do not use `@DirtiesContext` as a substitute for routine database cleanup.

## 10. Profiles, Context Cache, Mocks, and Test Isolation

Spring TestContext caches the `ApplicationContext` for equivalent test configurations. The cache key considers factors such as configuration classes, profiles, properties, context customizers, bean overrides, and other related configuration details.

| Option | Common Effect |
| --- | --- |
| `@ActiveProfiles("test")` | Selects beans/properties by profile; may produce a different context cache key |
| `@TestPropertySource` | Overrides properties; different properties result in a different context |
| `@MockitoBean`/`@TestBean` | Replaces or adds beans in the test context; different mocks/qualifiers may change the cache key |
| `@ApplicationModuleTest(mode = ...)` | Loads a different set of modules; typically requires a different context |
| `@DirtiesContext` | Tells Spring to evict the context from cache and recreate it when needed |
| JUnit `@TestInstance(PER_CLASS)` | Changes the **test instance** lifecycle, not a request for Spring to create a new context |

If the `order` module depends on a public API from `inventory` while the test runs in `STANDALONE` mode, you can use `@MockitoBean InventoryAvailability inventory`. This annotation creates or replaces a bean for the out-of-module dependency in a Spring Test-supported way. For tests needing the real implementation, intentionally switch to `DIRECT_DEPENDENCIES` and omit that mock.

**Avoid practices that cause flaky tests:**

- Using mutable `static` state or shared singletons without resetting them.
- Relying on the execution order of `@Test` methods to prepare data.
- Putting `@DirtiesContext` on every test "just to be safe": this defeats caching benefits and makes the suite slow.
- Changing `System.setProperty(...)` between tests without cleaning up, making tests order-dependent.
- Triggering an async listener and concluding the test is complete before verifying processing results.

To observe cache effectiveness:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.springframework.modulith=DEBUG
```

Modulith logs show which modules were selected and the scanning scope; TestContext cache logs show when a context is created or reused. The two logs answer two different questions.

## 11. JUnit Integration in CI: `@Tag` and Change-Aware Test Selection Extension

JUnit Jupiter supports `@Tag` to group tests. For example:

```java
@Tag("module")
@ApplicationModuleTest
class OrderModuleIntegrationTests {
    // @Test methods belonging to the module group.
}
```

This snippet illustrates how to apply a tag (not a redefinition of the sample class from Section 6). Maven/Gradle can filter tags via the corresponding plugin/test task configuration. Gradle Kotlin DSL example for a test task:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("module")
    }
}
```

If you apply `includeTags("module")` on the default test task, **tests without that tag will not be executed by that task**. Organize separate tasks/stages so architecture tests and full integration tests still run in mandatory pipelines.

### Spring Modulith `spring-modulith-junit` and Change-Aware Execution

Starting with **Spring Modulith 1.3**, the project includes a JUnit Jupiter extension that supports **selecting tests affected by source changes**. This artifact is **distinct from** `spring-modulith-starter-test`:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-junit</artifactId>
    <scope>test</scope>
</dependency>
```

When enabled, the mechanism evaluates:

1. Modules that have changes.
2. Modules that **directly or transitively depend on** changed modules.
3. The root module and conditions where the extension decides not to optimize, such as intentional runs from an IDE or changes to build/classpath resources.

**Example:** `order → inventory`. If code in `inventory` changes, tests belonging to `order` may be affected and selected to run; conversely, if only `order` changes, tests in `inventory` are not assumed to be affected along that dependency direction.

In CI, computing changes relative to the last successful build requires configuring the appropriate `spring.modulith.test.reference-commit` property and ensuring git checkout has the relevant commit history. If there are no eligible changes to optimize on, the extension may fall back to running all tests; **never assume it always skips unrelated tests**.

**Quality gate note:** Selective execution reduces feedback time, but **does not replace** a scheduled full regression suite and mandatory architecture verification tests. Ensure dependency-rule tests run in CI even when a change is confined to a small module.

## 12. Verifying Architectural Boundaries with a Separate JUnit Test

Integration tests can still pass even if code improperly depends on an `internal` package of another module. To check **architectural rules**, use `ApplicationModules.verify()` in a standalone JUnit test:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void modulesDoNotViolateBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test uses **JUnit Jupiter** without needing to start a Spring `ApplicationContext`, because `ApplicationModules` analyzes the application structure. It enforces dependency rules, such as forbidding one module from accessing an unexposed internal package of another module.

Recent versions of `@ApplicationModuleTest` also support automatic architecture verification via `verifyAutomatically = true` by default. Even so, an explicit architecture test is still worth having so **CI reports failures clearly** even when module integration tests are filtered by tags or change-aware selection.

A sensible quality gate sequence:

1. **Architecture tests**: verify `ApplicationModules` boundaries.
2. **Module tests**: JUnit Jupiter + `@ApplicationModuleTest` checking real beans, public APIs, and published events.
3. **Cross-module event/database tests**: `Scenario`, real repositories, and an appropriate datasource/broker when needed.
4. **Full-application tests**: at least one `@SpringBootTest` suite to catch errors when multiple modules initialize together.

Depending on the project, CI runs JUnit via `./mvnw test` or `./gradlew test`, with test tasks/tags configured so mandatory test groups are not missed.

## 13. Diagnosing Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| JUnit does not run `@Test` methods | Missing Jupiter engine or build configuration not using JUnit Platform | Check test starter, test engine, and Maven Surefire/Gradle test task |
| `@Autowired` field is `null` | Test is running as plain JUnit without SpringExtension/Boot TestContext | Use `@SpringJUnitConfig`, `@SpringBootTest`, or `@ApplicationModuleTest` as appropriate |
| `Failed to load ApplicationContext` | Bean, datasource, profile, or component scanning error | Read the root cause; distinguish missing business beans from infrastructure errors |
| `ParameterResolutionException` on `PublishedEvents` | Missing Modulith extension/starter or mismatched test configuration | Use `@ApplicationModuleTest` with `spring-modulith-starter-test` |
| `ParameterResolutionException` on `Scenario` | Missing resolver or required infrastructure for Scenario | Check annotation/starter and transaction manager |
| `ParameterResolutionException` on a Spring bean | Missing `@Autowired`/qualifier, bean type absent from context, or conflicting resolvers | Check signature, type, and module scope |
| Out-of-module bean is not injected | `STANDALONE` does not load external dependencies | Mock the public API or choose `DIRECT_DEPENDENCIES` when needed |
| `@Transactional` test still leaves data behind | Async/HTTP/new thread or separate transaction committed | Use cleanup and isolated fixtures; do not rely on global rollback |
| Tests slow down as more test classes are added | Different context cache keys due to profiles/mocks/modes, or overusing `@DirtiesContext` | Reduce unnecessary configuration differences, inspect cache logs |
| CI skips failing tests | Tag filter/change-aware configuration lacks a full gate | Add mandatory architecture and full regression stages |
| Event published but consumer does not run | Listener in another module not bootstrapped, or transaction not committed | Include the appropriate listener, use `Scenario` or persisted state to prove handling |

When investigating errors, ask questions layer by layer: **Did JUnit discover the test? Did the extension run? Did the context load? Was the bean injected? Did the listener/event run within the right scope? Does the assertion provide sufficient proof?**

## 14. Practice Exercises

1. Write `TimingExtension` as in Section 3 and use `@ExtendWith` in a plain JUnit test. Explain why this extension does not provide `@Autowired`.
2. Run `PriceCalculatorTests` with `@SpringJUnitConfig`. Change the `@Autowired PriceCalculator` parameter to an unannotated `PriceCalculator`, and observe how parameter resolution responds in your version.
3. Run `OrderModuleIntegrationTests` and observe `TestInfo`, `PublishedEvents`, and the `OrderService` bean provided by three different mechanisms.
4. Remove `@ApplicationModuleTest` from a test using `PublishedEvents`, then read the `ParameterResolutionException`; explain which annotation/extension is missing.
5. Add an `inventory` module and have `order` depend on a public API. Compare a `STANDALONE` + `@MockitoBean` test against a `DIRECT_DEPENDENCIES` test with the real bean.
6. Add a JPA repository and `@Transactional` to a module test. Observe rollback after the test method; then try an `AFTER_COMMIT` listener to see why an uncommitted transaction prevents the listener from running.
7. Create `@Tag("module")` and `@Tag("architecture")`. Write Maven/Gradle configuration to run the module group quickly while keeping the mandatory architecture gate.
8. Enable DEBUG for `org.springframework.test.context.cache`, vary profiles/mocks across test classes, and explain why new contexts are created.
9. Add `spring-modulith-junit` to a project with suitable git history, modify a class in `inventory`, and inspect the affected test set. Then configure a full regression job to avoid complete reliance on selective execution.
10. Introduce an illegal dependency into `inventory.internal` and run `ApplicationModules.verify()`; explain why a passing JUnit module test does not validate that dependency.

**Conclusion:** JUnit Jupiter orchestrates tests and extensions; `SpringExtension` connects JUnit to Spring TestContext to load contexts, inject beans, and manage transactions; Spring Modulith adds application-module-scoped bootstrapping alongside `PublishedEvents`/`Scenario`. Understanding each layer helps you write cleanly scoped tests, avoid parameter resolution and context lifecycle pitfalls, verify events/databases at the right level, and use `ApplicationModules.verify()` and CI quality gates to prevent architectural regressions.

### References

- [Spring Framework 6.2 — SpringExtension and TestContext Framework](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/support-classes.html)
- [Spring Framework — Transaction Management in TestContext](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith 1.4 API — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith API — `PublishedEventsParameterResolver`](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/PublishedEventsParameterResolver.html)
- [JUnit 5 User Guide — Extension Model](https://junit.org/junit5/docs/current/user-guide/#extensions)
