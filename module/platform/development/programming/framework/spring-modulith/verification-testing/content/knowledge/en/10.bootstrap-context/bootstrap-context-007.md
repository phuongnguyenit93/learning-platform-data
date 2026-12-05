# Component Scanning and Package Scope

## 1. Core Question of This Lesson

In a Spring Modulith application, why is a bean in `orders.internal` created when testing `orders`, while a `@Service` in `inventory` is absent? Why do infrastructure beans from Spring packages still appear? And how do you tell whether component scanning is accidentally crossing module boundaries?

To answer this, distinguish **three scopes**:

1. **Spring Boot package scope:** the ordinary component scan mechanism starting from the root package identified by the application configuration.
2. **Spring Modulith application module scope:** the architectural model identifying modules, API/internal boundaries, and dependency relationships.
3. **Actual test `ApplicationContext` scope:** beans registered by the module test, Boot configuration, import mechanisms, repository infrastructure, and test-only beans.

These three scopes are related, yet **they are not the same concept**. Spring Modulith Test narrows business-component bootstrapping along module boundaries; that does not mean the context holds only classes from one directory, nor does it mean every class in that directory becomes a bean.

This lesson sits in the **Bootstrap context** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`: the goal is understanding package scope to write `@ApplicationModuleTest` tests capable of catching wiring errors, while using `ApplicationModules.verify()` and CI quality gates to prevent architectural dependency violations as well as event, data, and integration regressions.

## 2. How Does Spring Component Scanning Work?

### 2.1. Standard Behavior in Spring Boot

`@SpringBootApplication` includes component scanning through `@ComponentScan`. Under the standard layout, a bootstrap class is placed in the root package:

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

In **normal application execution**, default component scanning from `com.example.shop` can detect components in sub-packages such as `com.example.shop.orders`, `com.example.shop.orders.internal`, and `com.example.shop.inventory`. By default, component scanning looks for classes carrying `@Component` or annotations meta-annotated with `@Component`, such as:

- `@Service` for business services.
- `@Repository` for Spring-managed data-access components.
- `@Controller`/`@RestController` for web handlers.
- `@Configuration` to register configuration classes and `@Bean` methods.
- Custom project annotations meta-annotated with `@Component`.

However, **discovering a class** does not automatically mean **a bean is instantiated successfully**. Spring also evaluates profiles, configuration conditions, dependency injection, bean conflicts, and initialization steps. A domain event record or a plain JPA entity does not automatically become a Spring bean simply by sitting under a scanned package.

### 2.2. Root Package Placement Matters More Than Disk Folders

Consider two placement options for `ShopApplication`:

```text
Matches standard module structure:
com.example.shop.ShopApplication
com.example.shop.orders.OrderService
com.example.shop.inventory.InventoryService

Prone to default scanning issues:
com.example.shop.orders.ShopApplication
com.example.shop.orders.OrderService
com.example.shop.inventory.InventoryService
```

In the second option, default component scanning starts at `com.example.shop.orders`; beans in the sibling package `com.example.shop.inventory` are **not automatically discovered** in a normal application run. Placing the Spring Boot configuration class at a well-chosen root package makes application scanning, entity/repository discovery, and application module recognition predictable.

Conversely, placing the bootstrap class in too high a package—such as `com.example`—can widen component scanning beyond what you intended. In multi-app or multi-library repositories, this easily drags unrelated beans into the context.

## 3. Distinguishing Spring Packages from Spring Modulith Application Modules

Under standard default conventions, Spring Modulith recognizes direct sub-packages of the root application package as application modules:

```text
com.example.shop
├── ShopApplication
├── orders/                      ← orders module
│   ├── OrderService
│   ├── OrderSubmitted
│   └── internal/
│       └── OrderPolicy
├── inventory/                   ← inventory module
│   ├── StockPort
│   └── internal/
│       └── JdbcStockAdapter
└── notifications/               ← notifications module
    └── OrderSubmittedListener
```

Here, `orders.internal` is a **sub-package belonging to the `orders` module** in this sample layout. It does not become a separate application module simply because it is named `internal`. Spring Modulith provides mechanisms to customize module detection and named interfaces; if a project uses them, rely on the actual module model rather than guessing from the directory tree alone.

Crucially:

- **The API/internal boundary** is an inter-module access rule, not a directive telling `@ComponentScan` to skip all beans inside `internal` packages.
- A `@Component` class inside `orders.internal` can still be a valid bean owned by the `orders` module.
- The `inventory.internal.JdbcStockAdapter` bean belongs to the `inventory` module and is not treated as an `orders` bean just because `orders` uses an interface published by `inventory`.

```mermaid
flowchart TB
    subgraph ORD["orders module"]
        OS["OrderService · @Service"]
        OP["orders.internal.OrderPolicy · @Component"]
        OS --> OP
    end
    subgraph INV["inventory module"]
        SP["StockPort · API"]
        JA["inventory.internal.JdbcStockAdapter · @Repository"]
        JA -.-> SP
    end
    subgraph NOTI["notifications module"]
        NL["OrderSubmittedListener"]
    end
    OS -->|calls API| SP
    OS -.->|publishes event| NL
```

The `OrderService → StockPort` arrow represents a **code dependency through a module API**, not that an `orders` module test automatically loads the real `JdbcStockAdapter`. The event arrow illustrates business communication; it does not guarantee `notifications`'s listener bean exists in a test context scoped to `orders`.

## 4. How Does `@ApplicationModuleTest` Change Bootstrap Scope?

A test class is placed in the target module's package:

```java
package com.example.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTest {
    // @Test methods are declared here.
}
```

Spring Modulith Test determines the module from the test class's package and configures bootstrapping according to `BootstrapMode`. The three main options:

| Mode | Application module scope when testing `orders` | Impact on bean scanning |
| --- | --- | --- |
| `STANDALONE` (default) | `orders` | Business beans of `orders`, including eligible internal sub-packages; does not auto-bootstrap `inventory` |
| `DIRECT_DEPENDENCIES` | `orders` and modules `orders` directly depends on | May include `inventory` if recognized as a direct dependency |
| `ALL_DEPENDENCIES` | `orders` and direct/transitive dependencies | Expands to transitive dependencies; does not automatically include unrelated modules |

Example explicitly selecting a mode:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithInventoryTest {
}
```

`DIRECT_DEPENDENCIES` relies on **the dependency graph between application modules**, not a Spring mechanism walking every constructor to infinitely pull in missing modules. Misdeclared or unrecognized dependencies can keep the context from starting.

A module test still uses a Spring Boot `ApplicationContext`. Hence infrastructure, auto-configurations, mocks, fakes, or test-added beans may originate outside the selected application packages. Using total bean count to infer “how many modules were bootstrapped” is inaccurate.

## 5. Complete Example: Sub-Package Beans Loaded, Other-Module Beans Replaced

Suppose `orders` needs an internal policy and `inventory`'s stock API. Let's write minimal production code to verify scanning scope.

### 5.1. API Published by the `inventory` Module

```java
// src/main/java/com/example/shop/inventory/StockPort.java
package com.example.shop.inventory;

public interface StockPort {
    boolean isAvailable(String sku, int quantity);
}
```

This is just an interface. It is **not a Spring bean** until an implementation or bean registration mechanism satisfies it.

### 5.2. Bean Inside a Sub-Package of `orders`

```java
// src/main/java/com/example/shop/orders/internal/OrderPolicy.java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;

@Component
public class OrderPolicy {

    public boolean isValidQuantity(int quantity) {
        return quantity > 0 && quantity <= 10;
    }
}
```

`OrderPolicy` sits in `orders.internal` to highlight that “internal” is still part of the `orders` module. In this example the class is declared `public` so the test class can reference its Java type directly; language-level `public` visibility does not turn a class into a module API permitted for other modules.

### 5.3. Real Service in the Target Module

```java
// src/main/java/com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockPort;
import com.example.shop.orders.internal.OrderPolicy;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final StockPort stockPort;
    private final OrderPolicy orderPolicy;

    public CheckoutService(
            StockPort stockPort,
            OrderPolicy orderPolicy) {
        this.stockPort = stockPort;
        this.orderPolicy = orderPolicy;
    }

    public String checkout(String sku, int quantity) {
        if (!orderPolicy.isValidQuantity(quantity)) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        if (!stockPort.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Out of stock: " + sku);
        }
        return "ACCEPTED:" + sku;
    }
}
```

In `STANDALONE`, Spring Modulith selects the `orders` module beans needed for the test. `OrderPolicy` is discovered in the module's sub-package, while the `StockPort` implementation in `inventory` may be absent. Without a test double, Spring reports a missing bean error when constructing `CheckoutService`.

### 5.4. Module Test Verifying Registered Beans and Behavior

Example using Spring Framework 6.2+'s `@MockitoBean`; older Spring Boot projects can use `@MockBean` accordingly:

```java
// src/test/java/com/example/shop/orders/CheckoutModuleTest.java
package com.example.shop.orders;

import com.example.shop.inventory.StockPort;
import com.example.shop.orders.internal.OrderPolicy;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mockingDetails;

@ApplicationModuleTest // STANDALONE
class CheckoutModuleTest {

    @Autowired
    ApplicationContext context;

    @Autowired
    CheckoutService checkout;

    @MockitoBean
    StockPort stockPort;

    @Test
    void findsBeansFromModuleAndItsSubpackages() {
        assertThat(context.getBeanNamesForType(CheckoutService.class))
            .hasSize(1);
        assertThat(context.getBeanNamesForType(OrderPolicy.class))
            .hasSize(1);
        assertThat(mockingDetails(context.getBean(StockPort.class)).isMock())
            .isTrue();
    }

    @Test
    void runsRealModuleLogicWithMockedBoundary() {
        given(stockPort.isAvailable("SKU-1", 2))
            .willReturn(true);

        assertThat(checkout.checkout("SKU-1", 2))
            .isEqualTo("ACCEPTED:SKU-1");
    }
}
```

The test proves three things at runtime:

1. The real `CheckoutService` is registered in the target module.
2. `OrderPolicy` in `orders.internal` is also discovered and instantiated.
3. Spring Test creates a `StockPort` mock to satisfy the constructor, yet **having a bean of type `StockPort` does not prove the `inventory` module was bootstrapped**.

Business assertions verify the real code of `CheckoutService` and `OrderPolicy`. The `mockingDetails(...).isMock()` assertion helps distinguish replacement beans from real adapters.

In applications where other test configurations register additional `StockPort` beans, `getBean(StockPort.class)` may no longer be a unique lookup. In that case, inspect qualifiers, bean names, or registration origins instead of assuming “there is only one bean”.

## 6. Which Classes Are Scanned and Which Are Not?

| Element | Becomes a bean via default component scan? | Explanation |
| --- | --- | --- |
| `@Component`/`@Service` under scanned package scope | Usually yes, if other conditions hold | Stereotypes recognized by component scanning |
| `@Configuration` under scanned scope | Usually yes | Configuration can declare further beans via `@Bean` |
| Plain unannotated POJO | No | Needs another bean registration mechanism |
| Plain `StockPort` interface | No | An interface is only a contract; needs an implementation/mock/fake bean |
| Plain `OrderSubmitted` record | No | Event payloads do not need to be singleton beans |
| Plain `@Entity` entity | Not a component bean because of `@Entity` | Entities are managed separately by JPA, not as Spring IoC beans |
| Spring Data repository interface | Not via component scan alone | Repository proxies are normally registered by Spring Data repository configuration |
| Bean returned by a `@Bean` method | Can be registered even if the return type is outside the package | Depends on whether the configuration holding `@Bean` is processed |
| Bean created by `@Import` / test override | Can be present | Registered via supplemental mechanisms without needing a stereotype on the returned class |
| Spring Boot auto-configuration bean | Can be present | Does not necessarily go through application component scanning |

**Do not conflate the package of a Java type with the package of the configuration class creating the bean.** A `Clock` from `java.time` can still be a bean created by `@Bean` in `orders`'s configuration. Conversely, a class in `orders` without annotations or registration is not a bean even though its package is within scan scope.

## 7. Ways Beans Are Registered Outside Component Scanning

To diagnose context scope, remember beans can come from multiple sources.

### 7.1. `@Bean` Methods in Module Configuration

```java
package com.example.shop.orders;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrderTimeConfiguration {

    @Bean
    Clock orderClock() {
        return Clock.systemUTC();
    }
}
```

The `Clock` bean is registered because `OrderTimeConfiguration` is processed. The returned bean's type does not have to live in the `orders` package. If another `Clock` bean already exists in the test, ambiguous injection can occur.

### 7.2. `@Import` and `@TestConfiguration`

A test can supply a fake by importing a top-level configuration in `src/test/java`:

```java
package com.example.shop.orders;

import com.example.shop.testsupport.StockFakeConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(StockFakeConfiguration.class)
class CheckoutWithFakeStockTest {
}
```

This example assumes `StockFakeConfiguration` is defined in test sources. `@Import` can bring configuration beans into the test context even when the configuration class sits outside the target module's package. With a `static nested @TestConfiguration` directly inside the test, Spring Boot Test normally auto-detects it without needing a separate `@Import`.

**Note:** `@Import`-ing a production configuration class with broad component scanning can register unintended services. Limit imports to small, easy-to-inspect fake/test configurations. When you need real beans from dependent modules, consider `BootstrapMode.DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` as appropriate for your test goals.

### 7.3. Mockito Mocks from Spring Test

`@MockitoBean StockPort` or `@MockBean StockPort` supplies a mock bean for constructor injection. This is a **test bean override/registration** mechanism; it does not mean the mocked type was discovered by component scanning. Distinguish this from plain Mockito `@Mock`, which does not register itself into Spring's `ApplicationContext`.

### 7.4. Infrastructure and Auto-Configuration

`ApplicationContext` may contain `Environment`, `ApplicationEventPublisher`, transaction infrastructure, and various framework beans. Spring Boot can also configure `DataSource`, Jackson, validation, or repository infrastructure depending on dependencies and conditions. Those beans are not proof that every application package was scanned.

## 8. Impact of Custom `@ComponentScan` and Overly Broad Scanning

An explicit configuration like this broadens scanning intent:

```java
package com.example.shop.orders;

import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@ComponentScan(basePackages = "com.example.shop")
class BroadScanConfiguration {
}
```

In a **normal application run**, that configuration scans the entire root package and registers components across multiple modules. In a **module test**, Spring Modulith applies mechanisms to constrain bootstrapping; the final outcome still depends on how the configuration is introduced into the context and the bean filtering/registration behavior of your version. Never assume unconditionally that every custom `@ComponentScan` always bypasses module filters.

What you must always do is **verify actual beans** whenever broad scans, `@Import`, or bean definition registrars are involved. Broad scanning configs can:

- Cause beans from other modules to appear, or introduce duplicate-type candidates.
- Activate repositories, listeners, or clients requiring external infrastructure.
- Trigger hard-to-diagnose transitive dependency failures.
- Slow down tests and weaken isolation of architectural errors.

Too narrow a scan scope also breaks things. For example:

```java
@ComponentScan(basePackages = "com.example.shop.orders.api")
class NarrowScanConfiguration {
}
```

In a context configured to use this scan, `OrderPolicy` in `orders.internal` may go undiscovered. However, evaluate all participating `@ComponentScan` annotations and configurations/imports together; a single annotation alone does not dictate which beans end up present or missing.

**Preferred practice:** keep the root bootstrap configuration in a clean root package, use `@ApplicationModuleTest` to choose module scope, and add only genuinely needed test beans. Customize component scanning only with a clear architectural reason and verifying assertions.

## 9. `@Profile`, `@Conditional`, and Properties Can Alter Scan Outcomes

A class discovered within scan scope can still produce no bean due to configuration conditions:

```java
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("integration-test")
class IntegrationConfiguration {
    // Beans in this configuration are only registered
    // when the profile condition is satisfied.
}
```

This example illustrates profile conditions; actual packages and imports depend on the project. In a module test, activate the matching profile if you want that configuration active:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;

@ApplicationModuleTest
@ActiveProfiles("integration-test")
class OrdersIntegrationTest {
}
```

Similarly, `@ConditionalOnProperty` and auto-configuration conditions can make beans appear or vanish depending on `Environment`. Some missing beans have nothing to do with package scanning, stemming instead from wrong profiles/properties or unmet bean conditions.

Diagnostic table:

| Symptom | Possible cause | Check |
| --- | --- | --- |
| `OrderPolicy` in `orders.internal` has no bean | Scan filter, annotation, profile, or test configuration | Class annotations and registration conditions |
| `inventory` implementation absent in `STANDALONE` | Module outside bootstrap scope | `BootstrapMode` and dependency model |
| `@Bean Clock` present even though type is in `java.time` | Bean created by `@Configuration` inside the module | Bean definition source |
| Fake `StockPort` bean present | Supplemental mock/test configuration | `@MockitoBean`/`@Import`, actual runtime class of the bean |
| Listener bean not firing | Listener absent from context or excluded by condition | Module scope, profile, transaction/event setup |

## 10. Component Scanning Differs from JPA Entity and Repository Scanning

When testing data, separate three distinct scans:

1. **Component scanning** discovers Spring components such as `@Service` and `@Configuration`.
2. **Entity scanning** identifies JPA `@Entity` classes belonging to the persistence unit.
3. **Repository scanning** registers `JpaRepository`/Spring Data repository proxies via Spring Data's configuration mechanism.

Annotations like `@EntityScan` or `@EnableJpaRepositories` can target different packages than component scanning. For example:

```java
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EntityScan(basePackages = "com.example.shop.orders.persistence")
@EnableJpaRepositories(
    basePackages = "com.example.shop.orders.persistence")
class OrderJpaConfiguration {
}
```

This is syntax for a project using Spring Data JPA. It selects entity/repository packages for persistence; it is **not equivalent** to `@ComponentScan` and does not register every `@Service` in that package.

When an `orders` test hits JPA errors, in addition to checking which modules are bootstrapped, check:

- Is the entity within JPA scan scope?
- Is the repository interface recognized by Spring Data and proxied?
- Are `DataSource`, dialect, schema/migrations, and transactions ready?
- Is the JPA configuration accidentally scanning another module's entities/repositories?
- Is the test using a real database, an in-memory database, or a fake repository?

**Having entity metadata or repository proxies in the context does not mean the corresponding business module was selected by `BootstrapMode`.** Scanning and configuration mechanisms coordinate across separate layers.

## 11. Events Also Follow Listener Bean Scope

Suppose `orders` publishes `OrderSubmitted`, while `notifications` holds the listener handling it. The event record does not need to be a bean:

```java
package com.example.shop.orders;

public record OrderSubmitted(String orderId) {
}
```

The listener is a component and must be registered in `ApplicationContext` to process events:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderSubmittedListener {

    @EventListener
    void on(OrderSubmitted event) {
        // Handle notifications inside the notifications module.
    }
}
```

In a `STANDALONE` `orders` module test, `OrderSubmittedListener` in `notifications` is normally absent, even though `orders` can publish the event cleanly. You can use Spring Modulith Test's `PublishedEvents` to verify **that the event was published**, yet that does not prove the production listener handled it.

To verify cross-module side effects, write an integration test with the real listener in the context alongside transaction/event adapter configuration and matching assertions. Do not add an application-wide `@ComponentScan` just to “make the listener show up” without clarifying the test's scope and goal.

## 12. Observing Actual Beans and Tracing Registration Origins

When unsure what the context scanned, query Spring Test directly:

```java
package com.example.shop.orders;

import com.example.shop.orders.internal.OrderPolicy;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderPolicyVisibilityTest {

    @Autowired
    ApplicationContext context;

    @Test
    void scansModuleInternalComponent() {
        assertThat(context.getBeanNamesForType(OrderPolicy.class))
            .isNotEmpty();
    }
}
```

**Note:** if the `orders` module also has `CheckoutService` requiring `StockPort` without a supplied fake/mock, the context may fail before the test above runs. In that case, add `@MockitoBean StockPort`, supply a boundary test configuration, or select a matching bootstrap mode. Assertions cannot rescue startup failures.

You can use `ConfigurableApplicationContext` and `BeanFactory` to inspect `BeanDefinition` when tracing origins:

```java
// Illustrative snippet inside a test method.
ConfigurableApplicationContext configurable =
    (ConfigurableApplicationContext) context;

String[] names = context.getBeanNamesForType(OrderPolicy.class);
for (String name : names) {
    var definition = configurable.getBeanFactory()
        .getBeanDefinition(name);

    System.out.println(
        name + " from " + definition.getResourceDescription());
}
```

This assumes `context` is injected and `org.springframework.context.ConfigurableApplicationContext` is imported. `BeanDefinition`'s resource description may be `null` or sparse for certain beans, proxies, or dynamic registrations. Treat it as a diagnostic clue rather than the sole “truth oracle”. Avoid dumping all beans or secrets in CI logs; filter to the specific bean types or packages under analysis.

Combine these inspection methods:

- Check startup logs to identify the module and `BootstrapMode` of `@ApplicationModuleTest`.
- Inspect beans by type/name and, where needed, `BeanDefinition` origins.
- Check profiles, properties, `@Import`, and bean conditions.
- Run `ApplicationModules.verify()` to check **code dependency relationships**, which bean listings cannot substitute for.

## 13. Package Boundaries, Internal APIs, and Dependency Rules

Spring Modulith analyzes application module boundaries, including which packages are public APIs and which are internal per module conventions/configuration. A `public` class in `inventory.internal` may be syntactically importable from `orders` in Java, yet that dependency **may violate Spring Modulith rules**.

Example of a valid dependency via API:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockPort; // API of the inventory module

class StockCheckingUseCase {
    private final StockPort stockPort;

    StockCheckingUseCase(StockPort stockPort) {
        this.stockPort = stockPort;
    }
}
```

Example to avoid:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.JdbcStockAdapter;
// Accessing an internal implementation of the inventory module
// from the orders module creates a cross-boundary dependency.

class DirectAdapterUseCase {
    private final JdbcStockAdapter adapter;

    DirectAdapterUseCase(JdbcStockAdapter adapter) {
        this.adapter = adapter;
    }
}
```

`@ComponentScan` can discover annotated classes, yet **it does not decide whether a dependency is architecturally valid**. A context starting cleanly does not prove internal packages are respected either. Verify against the module model:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When a project defines `allowedDependencies` or named interfaces, ensure actual dependencies conform to them. `ApplicationModules.verify()` catches dependency violations against the architectural model; it is not a test of whether Spring can instantiate every bean.

## 14. Designing a CI Quality Gate for Scan Scope

A quality gate can combine three layers:

| Layer | Representative test | Catches |
| --- | --- | --- |
| Architecture | `ApplicationModules.of(ShopApplication.class).verify()` | Module boundary violations and dependency rule breaches |
| Module bootstrap/behavior | `@ApplicationModuleTest` with explicit mode and mocks/fakes | Missing components, unsatisfied dependencies, wrong business assertions |
| Data/event integration | Tests with real repositories/adapters/listeners and matching test environment | Wiring, persistence, transactions, event delivery, and cross-module regressions |

Pick focused tests: a `STANDALONE` `orders` test using a fake `StockPort` checks quantity rules; an integration test using the real `inventory` adapter verifies queries; an architecture test verifies `orders` does not import `inventory.internal`.

When CI fails, localize by layer:

1. **Architecture failure:** fix code imports, module relationships, and access rules.
2. **Bootstrap failure:** inspect package scanning, module scope, profiles, properties, test configuration, and missing beans.
3. **Integration failure:** inspect database, test data, transactions, event listeners, and test service configuration.

Never widen `@ComponentScan` or switch every test to `ALL_DEPENDENCIES` just to turn tests green; those changes can mask dependencies that ought to be surfaced clearly.

## 15. Diagnostic Checklist When a Component Is Missing

When a `@Service` or `@Component` exists in source code yet has no bean in a module test:

1. **Check test class location:** is the test's package inside the target module? Did Spring Boot find the proper root bootstrap configuration?
2. **Check stereotypes:** does the class carry `@Component`/`@Service` or get registered via `@Bean`/`@Import`?
3. **Check package:** does the class belong to the target module, an internal sub-package, a dependent module, or an independent module?
4. **Check `BootstrapMode`:** is `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES` active?
5. **Check custom scanning:** are `@ComponentScan`, exclude filters, imported configurations, or registrars affecting results?
6. **Check conditions:** are `@Profile`, `@ConditionalOnProperty`, bean conditions, or property sources excluding the bean?
7. **Check other infrastructure:** is the component actually a JPA entity or Spring Data-managed repository?
8. **Check dependencies:** is the missing-bean failure coming from the constructor of a component that *was* selected?
9. **Inspect via context:** use `getBeanNamesForType`/`BeanDefinition` when needed.
10. **Verify architecture separately:** run `ApplicationModules.verify()` so cross-boundary violations aren't overlooked.

### Common Misconceptions

| Misconception | Accurate interpretation |
| --- | --- |
| “`@SpringBootApplication` scans the entire classpath.” | Default component scanning starts at the application configuration package and its sub-packages. |
| “`orders.internal` is internal, so it cannot be scanned.” | It can hold real beans of the `orders` module itself; `internal` primarily governs external module access. |
| “Every class under a scanned package becomes a bean.” | Proper registration mechanisms and bean conditions are required; plain records, POJOs, and entities are not component beans. |
| “`@ApplicationModuleTest` loads all modules like standard `@SpringBootTest`.” | Module tests select an application slice per `BootstrapMode`, plus needed infrastructure/test configuration beans. |
| “Having a `StockPort` bean means the `inventory` module loaded.” | That bean could be a mock or fake supplied by the test. |
| “Entity scan and component scan are the same thing.” | Entities/JPA repositories are managed by separate mechanisms and may target different packages. |
| “If the context boots, module architecture must be valid.” | Architecture must be checked with `ApplicationModules.verify()`. |

## 16. Self-Check Exercise

The sample application has `ShopApplication` in `com.example.shop`; module `orders` contains `CheckoutService` and `orders.internal.OrderPolicy`; module `inventory` has the `StockPort` API and `inventory.internal.JdbcStockAdapter`. `CheckoutModuleTest` in `com.example.shop.orders` runs with default `@ApplicationModuleTest`.

1. Why can `OrderPolicy` still be a bean in `STANDALONE` even though it sits in a package named `internal`?
2. Does the `StockPort` interface automatically become a bean simply by residing in an application package?
3. If `JdbcStockAdapter` belongs to `inventory`, should the default `orders` test expect this bean to be loaded?
4. If you add `@MockitoBean StockPort`, does that change the module bootstrap scope or only add/replace a bean in the test context?
5. Why can placing `ShopApplication` in `com.example.shop.orders` prevent a normal application run from scanning `com.example.shop.inventory`?
6. Why does an `@Entity` existing in the JPA context not mean it is a Spring `@Component`?
7. When testing the real inventory adapter with JPA, besides module scope, which configurations must you check?
8. Which check catches `orders` directly importing `inventory.internal.JdbcStockAdapter` even if module tests using fakes pass?
9. Must a `Clock` bean created via `@Bean` in `orders` belong to the `orders` package by its Java type?
10. When a module test lacks a bean, which three categories of causes should you distinguish before making changes?

**Reference answers:** (1) `internal` is a sub-package of the target module, not a directive excluding beans from scanning; (2) no, interfaces require a registered implementation/mock/fake; (3) no in `STANDALONE` without extra configuration; (4) it changes a test bean, not the bootstrap mode; (5) sibling packages fall outside the configuration class's default component scan scope; (6) entities are managed separately by JPA; (7) entity/repository scanning, `DataSource`, migrations, transactions, and test data; (8) `ApplicationModules.verify()`; (9) no, the bean's source configuration matters more than `java.time.Clock`'s package; (10) module scope, registration/scan mechanism, and configuration conditions/infrastructure.

**Takeaway:** **Component scan** scope decides which classes/configurations Spring considers for registration; **`@ApplicationModuleTest` and `BootstrapMode`** constrain the application slice along the module model; and **`ApplicationModules.verify()`** checks architectural dependency boundaries. When diagnosing why a bean is present or absent, trace back the exact bean creation mechanism and verify actual behavior in the test context rather than looking solely at package names.
