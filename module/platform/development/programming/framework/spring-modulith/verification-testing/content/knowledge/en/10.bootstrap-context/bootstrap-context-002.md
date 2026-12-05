# Beans in the Target Module vs. Beans Outside It

## 1. Why Distinguish Between These Two Groups of Beans?

When testing with `@ApplicationModuleTest`, a more important question than “Does Spring Boot start?” is **which beans are actually present in the test's `ApplicationContext` and where did each bean come from?** Distinguishing beans belonging to the target module from beans of other modules and infrastructure beans helps uncover hidden dependencies, select the right test scope, and avoid accidentally turning a module test into a full-application test.

In Spring Modulith, an **application module** is an architectural unit identified from package structure and module configuration. A **Spring bean** is an object managed by the IoC container. The two concepts are related but not identical:

- A module can contain many beans, yet also contain plain classes such as records, enums, entities, events, and value objects that are **not beans**.
- An `ApplicationContext` for a module test can contain beans from the target module along with infrastructure beans registered by Spring Boot, Spring Framework, or test configuration.
- Beans from another module are only brought into the bootstrap scope when configuration allows it or when explicitly added via configuration/test mechanisms. Do not infer from a class being on the classpath that Spring registered it as a bean.

In the **SPRING_MODULITH_VERIFICATION_TESTING** learning module, understanding bean origins is foundational for practicing `@ApplicationModuleTest`, testing data/events, and combining the results with `ApplicationModules.verify()` as a CI quality gate protecting architectural boundaries.

## 2. Look at the Module Structure Before Looking at the Context

Suppose a shop application has the root package `com.example.shop`:

```text
com.example.shop
├── ShopApplication.java                 // @SpringBootApplication
├── orders/                              // orders module: target module
│   ├── OrderApplicationService.java     // @Service
│   ├── OrderNumberGenerator.java        // @Component
│   ├── OrderPlaced.java                 // event record, not a bean
│   └── OrderConfiguration.java          // @Configuration, provides @Bean
├── inventory/                           // inventory module: another module
│   ├── ProductCatalog.java              // public API (interface)
│   └── DatabaseProductCatalog.java      // @Service implementing the API
└── notifications/                       // notifications module: another module
    └── OrderPlacedListener.java         // @ApplicationModuleListener

src/test/java/com/example/shop/orders/
└── OrdersModuleTest.java                // @ApplicationModuleTest
```

With modules recognized as direct sub-packages of the root package, `orders`, `inventory`, and `notifications` are three application modules. Because `OrdersModuleTest` resides in `com.example.shop.orders`, **`orders` is the target module**. Assuming code in `orders` references `inventory`'s API, the architectural dependency graph can be represented as:

```mermaid
flowchart LR
    O[orders] -->|uses ProductCatalog| I[inventory]
    N[notifications] -.->|receives OrderPlaced| O
```

The solid arrow represents a code dependency from `orders` to `inventory`. The dashed arrow depicts the concept of event handling in `notifications`, **not implying that `notifications` is loaded into the context of an `orders` test**. An event may cross multiple modules at runtime, yet the test's bootstrap scope still needs to be chosen explicitly.

## 3. Beans Belonging to the Target Module

In the default `STANDALONE` mode, Spring Modulith scopes bootstrapping to **the module containing the test class**. Spring components in `orders` can be registered through standard mechanisms: `@Component`, `@Service`, `@Repository`, beans declared via `@Configuration`/`@Bean`, or other registration mechanisms compatible with the active configuration. Which beans are actually present still depends on conditions, profiles, auto-configuration, component scanning, and the dependencies required for each bean to initialize successfully.

Example of a purely internal bean:

```java
package com.example.shop.orders;

import org.springframework.stereotype.Component;

@Component
class OrderNumberGenerator {

    String nextFor(long sequence) {
        return "ORD-" + sequence;
    }
}
```

And a configuration owned by the `orders` module:

```java
package com.example.shop.orders;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Clock;

@Configuration(proxyBeanMethods = false)
class OrderConfiguration {

    @Bean
    Clock orderClock() {
        return Clock.systemUTC();
    }
}
```

`OrderNumberGenerator` is a bean because it carries `@Component`. `Clock` is a bean because it is created by a `@Bean` method in a configuration belonging to `orders`. **`Clock` itself belongs to the Java standard library, not the `orders` package; bean ownership is determined by the configuration that registers it**, rather than inferred purely from the package of the returned object type.

Conversely, a `record OrderPlaced(String orderId)` is just a data type and **does not automatically become a bean**. When published as an application event, that record remains an event instance and does not need to be managed by Spring as a singleton bean.

Do not misinterpret `STANDALONE` as “every class in the package is instantiated”. Spring only instantiates beans that satisfy IoC container registration criteria; a JPA entity, a POJO, or a plain interface does not get a bean simply by sitting in the module package.

## 4. What Categories of Beans Exist Outside the Target Module?

The “outside” group should be broken down before concluding there is a boundary violation:

| Bean category | Example | Why can it appear in a module test? |
| --- | --- | --- |
| Business beans belonging to **another module** | `DatabaseProductCatalog` from `inventory` | Included when expanding `BootstrapMode` appropriately, or explicitly registered via additional configuration. |
| **Framework infrastructure** beans | `ApplicationContext`, transaction infrastructure, Boot auto-configuration beans | Spring/Test infrastructure needed by the application slice under test; does not necessarily belong to a business application module. |
| **Test-provided** beans | Mock `ProductCatalog`, `@TestConfiguration` beans | Present because the test actively creates or substitutes collaborators to isolate behavior. |
| Beans from **configurations outside the intended scope** | Beans from manual `@Import` or overly broad scanning config | May appear unintentionally and require reviewing configuration choices. |

Therefore, concluding that “the context contains a bean whose class is outside the `orders` package, so the module test is broken” is **premature**. A `DataSource` or `Clock` created by an appropriate configuration is not the same as loading all business services of the `inventory` module.

At the same time, `orders` being *allowed* to depend on `inventory` by architectural rules does not mean every `orders` test **automatically** loads real `inventory` beans. Design-time dependency permission and runtime bean loading are two separate decisions.

## 5. `BootstrapMode` Determines Which Business Modules Are Loaded

`@ApplicationModuleTest` supports three bootstrap modes:

| Mode | Application modules selected when testing `orders` | Impact on external beans |
| --- | --- | --- |
| `STANDALONE` (default) | `orders` | Business beans owned by `inventory` or `notifications` are not automatically loaded just because they exist on the classpath. |
| `DIRECT_DEPENDENCIES` | `orders` and modules `orders` directly depends on | May include `inventory` if `orders → inventory`; does not mean loading the entire application. |
| `ALL_DEPENDENCIES` | `orders` and all modules it depends on directly/transitively | Suitable when a real multi-module collaborator chain is needed; still excludes modules outside the selected dependency set. |

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

// Only business beans of the orders module are selected.
@ApplicationModuleTest
class OrdersIsolatedTest {
}

// Includes orders and modules that orders directly uses.
@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithInventoryTest {
}

// Includes the full transitive dependency chain of orders.
@ApplicationModuleTest(mode = BootstrapMode.ALL_DEPENDENCIES)
class OrdersWithTransitiveDependenciesTest {
}
```

These are three declarations illustrating **bootstrap scope**, not complete business tests yet. Here, *dependency* means a relationship between **application modules** analyzed by Spring Modulith—not an arbitrary Spring algorithm walking every constructor and expanding the context until no beans are missing.

Pay special attention to dependency direction: if `notifications` listens to events from `orders`, that does not make `notifications` a **dependency of `orders`** by default. To test the real listener, you need an integration test scope that loads the listener or a separate module test inside `notifications`.

## 6. Example: A Target Module Service Requires a Bean from Another Module

Suppose the `inventory` module exposes the following API:

```java
package com.example.shop.inventory;

public interface ProductCatalog {
    boolean exists(String sku);
}
```

The `orders` module uses that API via constructor injection:

```java
package com.example.shop.orders;

import com.example.shop.inventory.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
class OrderApplicationService {

    private final ProductCatalog catalog;

    OrderApplicationService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    String place(String sku) {
        if (!catalog.exists(sku)) {
            throw new IllegalArgumentException("Unknown SKU: " + sku);
        }
        return "ORDERED:" + sku;
    }
}
```

Suppose `inventory` has a `@Service` implementation named `DatabaseProductCatalog`. Under `STANDALONE`, the `OrderApplicationService` bean may be selected while the `inventory` implementation is not. Without a replacement bean for `ProductCatalog`, Spring cannot satisfy the `OrderApplicationService` constructor, typically throwing `UnsatisfiedDependencyException` during context startup, **before any assertions execute**.

This failure does not necessarily mean the dependency design is wrong; it usually indicates that **the test needs an explicit decision on how to handle the module boundary**.

### Option A — Use a Test Double for the External API When Testing `orders`

The following example applies to Spring Framework versions supporting `@MockitoBean` (Spring Framework 6.2+); older Spring Boot projects typically use `@MockBean`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.ProductCatalog;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest // STANDALONE
class OrdersModuleTest {

    @MockitoBean
    ProductCatalog productCatalog;

    @Autowired
    OrderApplicationService orders;

    @Test
    void acceptsExistingProduct() {
        given(productCatalog.exists("SKU-1")).willReturn(true);

        assertThat(orders.place("SKU-1")).isEqualTo("ORDERED:SKU-1");
    }

    @Test
    void rejectsUnknownProduct() {
        given(productCatalog.exists("SKU-X")).willReturn(false);

        assertThatThrownBy(() -> orders.place("SKU-X"))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("SKU-X");
    }
}
```

In this example:

1. `orders` remains the application module bootstrapped in default mode.
2. The `OrderApplicationService` bean is the real object under test.
3. `ProductCatalog` is a **mock bean inside the test context**, which does not mean `inventory`'s real `DatabaseProductCatalog` implementation was loaded.
4. Assertions verify order-processing rules under specific conditions without requiring a real database or the `inventory` module.

This is the right choice when the goal is to test **target module behavior at the boundary**. Mocks should simulate meaningful cases rather than merely verifying interactions without checking outcomes.

### Option B — Use Real Beans from Dependent Modules for Integration Testing

If the goal is to verify that `OrderApplicationService` interacts with the real `ProductCatalog` implementation, you can expand the scope:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersInventoryIntegrationTest {

    @Autowired
    OrderApplicationService orders;

    @Test
    void integratesWithInventory() {
        // Prepare inventory data via fixture/repository/test setup.
        // Then execute orders.place(...) and verify the real outcome.
    }
}
```

The snippet above makes sense when `inventory` is actually a direct dependency recognized by Spring Modulith and the test infrastructure is configured sufficiently for its beans to initialize. If `DatabaseProductCatalog` accesses a JPA repository, you also need a DataSource, schema, and appropriate test data. Using `DIRECT_DEPENDENCIES` **does not automatically set up a database or fixtures**. The `@Test` method here is an illustrative skeleton; a real integration test must include concrete assertions and data preparation.

## 7. How to Observe Actual Beans in `ApplicationContext`

You don't need to guess which components were loaded. You can inject `ApplicationContext` and query Spring for beans by type:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersBeanInventoryTest {

    @Autowired
    ApplicationContext context;

    @Autowired
    OrderNumberGenerator numbers;

    @Test
    void moduleOwnedBeanIsPresent() {
        assertThat(context.getBeanNamesForType(OrderNumberGenerator.class))
            .isNotEmpty();
        assertThat(numbers.nextFor(7)).isEqualTo("ORD-7");
    }
}
```

For the `OrderApplicationService` example requiring `ProductCatalog`, you must supply a mock or expand the bootstrap mode **before** the context can start; an assertion inside `@Test` cannot prevent a missing-bean failure that happens earlier.

When checking a specific collaborator, do not call `containsBean("productCatalog")` alone and conclude the real implementation is present. That bean might be a mock/test double. Verify its configuration source and, when mocks may be present, use `org.mockito.Mockito.mockingDetails(bean).isMock()` to tell them apart. Similarly, `context.getBeanDefinitionNames().length` only reflects the total bean count, **not the number of modules**: that number typically grows due to auto-configuration or Spring Test.

Things to check when reading logs and inspecting the context:

| Observation | Question to ask |
| --- | --- |
| Business beans from `orders` are present | Was the bean picked up via component scan, `@Bean`, or an import? Are relevant profiles/conditionals enabled? |
| `inventory` beans are absent | Is the context in `STANDALONE`, or has `inventory` not been recognized as a dependency of `orders`? |
| `ProductCatalog` exists, but integration logic does not run | Is the bean a mock or the real implementation? Is there a test override configuration? |
| `DataSource` or transaction manager is present | This is test/framework infrastructure; how are the database and transactions configured? |
| A service outside the intended scope is present | Did `@Import`, `@TestConfiguration`, component scanning, or the bootstrap mode widen the scope? |

## 8. Common Pitfalls When Testing Events, Data, and Integration

### Event Is Published, Yet a Listener in Another Module Does Not Run

`OrderPlaced` is just the event payload. If a bean in `orders` uses `ApplicationEventPublisher` to publish an event, a module test can verify **event publication** using Spring Modulith Test utilities such as `PublishedEvents`. However, `notifications`'s `OrderPlacedListener` only executes if **the listener bean is registered in the context** (and transaction/event-processing conditions are met). An event passing through the context does not automatically materialize listeners from un-bootstrapped modules.

Therefore, you can separate two test levels: a module test confirming `orders` publishes `OrderPlaced` with the right data; and an integration test with the real listener to confirm the side effect in `notifications`. This separation helps pinpoint whether a failure stems from the publisher, listener configuration, or cross-module interaction.

### Module Test Has a JPA Repository, Yet the Database Is Not Ready

An `orders` repository can be instantiated as a bean when the corresponding Spring Data configuration is active. Yet **the repository bean existing** does not mean the database is seeded properly, migrations have run, or tests are data-isolated. Test profiles, Testcontainers, schema, transactions, and cleanup strategies must be configured deliberately. If you are only testing calculation rules independent of persistence, avoid expanding the context just to force a real database.

### External Beans Appear via Test Configuration

`@TestConfiguration` or `@Import` may intentionally provide a fake clock, fake gateway, or test helper beans. These are useful for controlling test conditions, but importing an entire configuration class from another module can pull in more components than intended. After adding a test configuration, review the test's objective and why each external bean is included.

## 9. Successful Context Startup Is Not Enough to Prove Architecture

A module test can pass because all collaborators were mocked, while production code actually holds an illegal dependency on another module's internals. Conversely, `ApplicationModules.verify()` can confirm valid architectural boundaries without knowing whether a DataSource or test bean is misconfigured. The two verification layers solve **two different problems**:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

| Verification layer | What does it prove? | What does it NOT prove by itself? |
| --- | --- | --- |
| `ApplicationModules.verify()` | Module dependencies comply with the boundaries and rules enforced by the Spring Modulith model. | That Spring beans instantiate cleanly, data connections work, or event listeners handle events properly. |
| `@ApplicationModuleTest` in `STANDALONE` | The target module can bootstrap with the required test collaborators; internal behavior matches assertions. | That real beans from dependent modules or full integration flows execute correctly. |
| Expanded module test or integration test | Wiring and behavior across the modules present in the context for specific test scenarios. | That static dependencies across all modules comply with architectural rules. |

In CI, run an architecture test alongside module tests with business assertions and essential integration tests. When CI reports an `ApplicationModules.verify()` failure, focus on inter-module dependency relationships; when a module test reports `UnsatisfiedDependencyException`, inspect **bean origin and bootstrap scope**; when data/event assertions fail, check fixtures, transactions, and whether listeners are present in the context.

## 10. Troubleshooting Workflow for Missing or Extra Beans

1. **Locate the target module:** confirm the test package and how the application defines application modules.
2. **Check the bootstrap mode:** inspect `@ApplicationModuleTest` to see if it uses `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`.
3. **Classify the bean in question:** does it belong to the target module, a dependent module, Spring Boot infrastructure, or test-specific configuration?
4. **Inspect the constructor and root cause:** is the missing bean another module's API, an infrastructure bean, or simply missing a fixture/configuration?
5. **Choose a deliberate resolution:** keep the context isolated with a mock, load real dependent modules, or add test infrastructure. Avoid expanding the entire application just to mask an unanalyzed failure.
6. **Confirm with assertions:** test the real bean's behavior, verify mock setup, and assert events or data side effects where needed.
7. **Re-verify boundaries with `ApplicationModules.verify()`:** fixing a Spring context error must never silently legitimize architecturally invalid code dependencies.

### Common Misconceptions Table

| Misconception | Accurate understanding |
| --- | --- |
| “A class resides in the module, so it definitely has a bean.” | Only classes/objects registered by Spring under active configuration become beans. |
| “A class outside the module means a boundary-violating bean.” | Infrastructure and test beans can be valid; inspect **registration source and purpose**. |
| “Having a `ProductCatalog` bean means `inventory` was loaded.” | That bean could be a mock that exists only for the test. |
| “`DIRECT_DEPENDENCIES` always resolves every `UnsatisfiedDependencyException`.” | It only adds direct dependent modules; failures can come from transitive dependencies, missing configuration, or infrastructure. |
| “Listeners in other modules will always receive events.” | The listener bean must be present in the context and satisfy handling conditions. |
| “If the module test boots, the architecture is valid.” | You need dedicated rule verification with `ApplicationModules.verify()`. |

## 11. Self-Practice Questions

Consider the sample application: `orders` uses the `ProductCatalog` API from `inventory`; `notifications` handles the `OrderPlaced` event from `orders`; `orders` has `OrderNumberGenerator` and a `@Bean Clock` in `OrderConfiguration`.

1. When testing `orders` in `STANDALONE`, can `OrderNumberGenerator` and `Clock` beans be present? Why?
2. `OrderPlaced` is a record without Spring annotations. Is it a bean in the context?
3. If `OrderApplicationService` requires `ProductCatalog` via constructor injection but `inventory` is not bootstrapped, what happens when no mock is provided?
4. When providing `@MockitoBean ProductCatalog`, can you conclude that the real implementation from `inventory` appeared?
5. What kind of test is needed to confirm `notifications` actually handles the event? Can `ApplicationModules.verify()` replace that test?
6. Why is having a `DataSource` in the context insufficient to conclude that the module test loaded the entire application?

**Suggested answers:** (1) Yes, if Spring registers those beans and dependencies/conditionals allow, because `OrderNumberGenerator` and `OrderConfiguration` belong to the target module; (2) no, a record is just a data/event type; (3) typically a context startup failure due to a missing dependency; (4) no, it is a test mock bean; (5) a test with the real listener in the context—architecture verification does not replace behavioral assertions; (6) `DataSource` is an infrastructure bean that Boot can configure to serve the selected module.

**Takeaway:** Whenever evaluating a bean in `@ApplicationModuleTest`, always ask three questions: **who owns/registers the bean, which modules are being bootstrapped, and which boundary is the test meant to verify?** Answering these three questions helps you choose mocks, real beans, and quality gates purposefully, avoiding both overly isolated tests and accidentally dragging all dependencies into a single module test.
