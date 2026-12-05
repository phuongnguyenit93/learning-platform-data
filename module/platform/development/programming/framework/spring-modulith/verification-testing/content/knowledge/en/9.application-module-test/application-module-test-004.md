# Scoping `ApplicationContext` to the Module Under Test

## 1. Why Must `ApplicationContext` Be Scoped?

In a modular monolith Spring Boot application, modules like `order`, `inventory`, `payment`, and `reporting` all live within the same process. Running `@SpringBootTest` for every scenario typically causes Spring to initialize most of the application: business beans, configuration, repositories, and dependencies of unrelated modules. A configuration error in `reporting` could cause an `order` logic test to fail before any assertion executes.

Spring Modulith's `@ApplicationModuleTest` solves this by **initializing a Spring `ApplicationContext` scoped to the selected application modules**. Tests still use dependency injection and real beans, while application component scanning is restricted to the module under test and its permitted dependencies.

Within the **SPRING_MODULITH_VERIFICATION_TESTING** curriculum, this technique helps build skills in verifying architectural boundaries with `ApplicationModules`, dependency rules, event/database testing, and CI quality gates to prevent invalid dependencies or regressions.

After this lesson, you will be able to:

- Explain precisely what Spring Modulith restricts when bootstrapping a module test and what can still exist in the context.
- Write an `@ApplicationModuleTest` verifying both business behavior and the presence/absence of beans.
- Determine when to use `STANDALONE`, mock external module dependencies, or load valid additional dependencies.
- Distinguish component/entity scanning scope errors from datasource, Spring configuration, or architectural violation errors.
- Use logs and architecture verification tests to clarify test scope in CI.

## 2. What Is `ApplicationContext` in a Module Test?

`ApplicationContext` is the Spring container holding the beans, dependencies, and configuration initialized for a test run. `@ApplicationModuleTest` builds on Spring Boot Test mechanisms while altering bootstrapping to **create a slice along a business module**.

Suppose the application has this structure:

```text
com.example.shop
├── ShopApplication.java        # @SpringBootApplication
├── order/
│   ├── OrderCalculator.java
│   └── internal/
├── inventory/
│   └── InventoryFacade.java
├── catalog/
│   └── CatalogFacade.java
├── billing/
│   └── BillingFacade.java
└── reporting/
    └── ReportService.java
```

With a test in `com.example.shop.order` and no extra configuration, `@ApplicationModuleTest` defaults to bootstrapping the `order` module in `STANDALONE` mode. Business beans belonging only to `billing` or `reporting` will not be discovered by standard application component scanning in that slice.

```mermaid
flowchart LR
    subgraph All[Full Spring Boot Application]
        O[order]
        I[inventory]
        C[catalog]
        B[billing]
        R[reporting]
    end
    T[@ApplicationModuleTest for order] --> S[Module-scoped ApplicationContext]
    S --> O
    S -. Not scanned by default .-> B
    S -. Not scanned by default .-> R
```

Here, "not scanned" describes limiting **bean registration in the container**, not removing classes, libraries, or modules from the classpath. Java can still load a class from `billing` if code references it, but that **does not mean** Spring created a `BillingFacade` bean.

## 3. Exactly Which Parts Are Restricted?

Spring Modulith documentation describes two primary adjustments when bootstrapping `@ApplicationModuleTest`:

1. **Component scanning:** restricts scanning of Spring components (`@Component`, `@Service`, `@Repository`, `@Controller`, `@Configuration` discovered via standard scanning) to the packages of the selected module(s). Business beans in unselected modules are not automatically registered simply because they reside under the application root package.
2. **Auto-configuration packages and entity scanning packages:** packages used by auto-configuration to locate application components and JPA entities are adjusted to the module scope. This avoids automatically discovering entities/repositories from modules outside the test slice.

The actual scope also depends on `mode`, `extraIncludes`, and explicitly imported Spring configurations. You can picture it as follows:

| Component | Under `STANDALONE` `@ApplicationModuleTest` for `order` | What to watch out for |
| --- | --- | --- |
| `@Service` in the `order` package | Can be scanned and instantiated as a bean | The bean must satisfy required dependencies |
| `@Component` in sub-package `order.internal` | Still belongs to `order`; can be scanned | `internal` is normally an internal package, not an independent module |
| `@Service` only in `billing` | Normally not scanned | Can appear if tests/configuration explicitly import or supply the bean |
| `@Entity` and JPA repositories in `order` | Considered within the relevant scanning scope | Requires JPA, datasource, schema, and compatible persistence config |
| `@Entity` in `billing` | Outside the default entity scanning scope of the `order` slice | Explicit `@EntityScan`, `@Import`, or custom configuration can affect this |
| Infrastructure beans (datasource, transaction manager, event publisher, etc.) | May still be auto-configured by Spring Boot | Do not interpret `STANDALONE` as "contains strictly `order` business beans only" |
| Beans created via `@TestConfiguration`, `@MockitoBean` | Can be added directly into the test context | Must justify why the test needs those extra beans |

**Important:** Restricting *auto-configuration packages* does not mean all Spring Boot auto-configuration is turned off. Infrastructure configurations still activate based on dependencies, properties, profiles, or application conditions. Likewise, manual `@Import`s or expanded scanning can bring external module beans into the context.

## 4. Hands-On Example: Proving Bean Scope for the `order` Module

This sample needs no database, making it suitable as a first example to distinguish bootstrapped beans from classes merely present on the classpath. The project requires `spring-modulith-starter-test`, JUnit Jupiter, AssertJ, and compatible Spring Boot / Spring Modulith versions.

With Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

### Step 1: Create the application and beans in two modules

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

File `src/main/java/com/example/shop/order/OrderCalculator.java`:

```java
package com.example.shop.order;

import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class OrderCalculator {

    public BigDecimal total(BigDecimal unitPrice, int quantity) {
        if (unitPrice.signum() < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid price or quantity");
        }
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

File `src/main/java/com/example/shop/billing/BillingFacade.java`:

```java
package com.example.shop.billing;

import org.springframework.stereotype.Service;

@Service
public class BillingFacade {
    public String ping() {
        return "billing-ready";
    }
}
```

With the default module structure, `order` and `billing` are two distinct application modules. `OrderCalculator` does not need `BillingFacade` to be instantiated or to calculate totals.

### Step 2: Verify beans and actual behavior

File `src/test/java/com/example/shop/order/OrderModuleContextTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.billing.BillingFacade;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest // Default: BootstrapMode.STANDALONE
class OrderModuleContextTests {

    @Autowired OrderCalculator calculator;
    @Autowired ApplicationContext context;

    @Test
    void loadsOrderBeanButNotUnrelatedBillingBean() {
        assertThat(calculator.total(new BigDecimal("12.50"), 2))
                .isEqualByComparingTo("25.00");

        assertThat(context.getBeansOfType(OrderCalculator.class))
                .hasSize(1);
        assertThat(context.getBeansOfType(BillingFacade.class))
                .isEmpty();
    }
}
```

The test verifies three things:

1. `OrderCalculator` is registered as a real bean in the `order` context and works properly.
2. `BillingFacade` exists in source/classpath, yet **no bean of this type** is present in the `STANDALONE` test context under this example setup.
3. The `billing` module does not need to be started to test `order` calculations.

The `getBeansOfType(...)` assertion is a helpful observation tool while learning the bootstrap mechanism. In long-lived test suites, prefer business assertions; avoid pinning the entire list of Spring Boot beans because infrastructure bean lists can change across framework upgrades.

> **Example assumption:** There is no `@Import`, custom `@ComponentScan`, test configuration, or additional auto-configuration explicitly creating `BillingFacade`. If a project includes such configuration, observed results must be interpreted against the actual setup.

## 5. When an `order` Bean Needs a Bean from Another Module

Context scoping becomes clearly visible when a bean under test depends on a bean in another module. Suppose `order` needs to check inventory via a public API of `inventory`:

```mermaid
flowchart LR
    O[order: CheckoutService] --> API[inventory: StockLookup API]
    API --> Impl[inventory: StockLookupImpl]
```

The code below is an **independent scenario** from the `OrderCalculator` example in section 4. File for `inventory`'s public API:

```java
package com.example.shop.inventory;

public interface StockLookup {
    boolean available(String sku);
}
```

File for the service in `order`:

```java
package com.example.shop.order;

import com.example.shop.inventory.StockLookup;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final StockLookup stockLookup;

    public CheckoutService(StockLookup stockLookup) {
        this.stockLookup = stockLookup;
    }

    public boolean canCheckout(String sku) {
        return stockLookup.available(sku);
    }
}
```

If the `StockLookup` implementation only exists under `inventory`, running `STANDALONE` without supplying a replacement bean prevents Spring from satisfying `CheckoutService`'s constructor dependency. The failure typically manifests as `UnsatisfiedDependencyException` or `NoSuchBeanDefinitionException` in the exception chain **before any assertion runs**.

### Keeping `order` boundaries: replace external beans with mocks

If the goal is to test `order`'s own behavior, mock the `StockLookup` API. With Spring Framework 6.2+ and the corresponding Spring Boot stack, use `@MockitoBean`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import com.example.shop.inventory.StockLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class CheckoutModuleTests {

    @MockitoBean StockLookup stockLookup;
    @Autowired CheckoutService checkout;

    @Test
    void delegatesAvailabilityCheckToInventoryApi() {
        given(stockLookup.available("SKU-01")).willReturn(true);

        assertThat(checkout.canCheckout("SKU-01")).isTrue();
        then(stockLookup).should().available("SKU-01");
    }
}
```

`@MockitoBean` registers/replaces the bean in the Spring test context, letting `CheckoutService` initialize without loading the `inventory` implementation. In older Spring Boot stacks, you may see `@MockBean`; check your project's version before choosing the annotation. This tests **interaction from the `order` side**, without proving the real `inventory` implementation works correctly.

### When you need real cross-module collaboration tests

If the goal is to verify that `CheckoutService` works with the real `inventory` implementation, intentionally widen the scope:

```java
package com.example.shop.order;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class CheckoutWithInventoryTests {
    // @Test with real beans from order and order's direct dependencies.
}
```

In this case, `inventory` must belong to `order`'s **valid direct dependency set** according to `ApplicationModules`. Expanding scope may bring in requirements for inventory data, datasources, or integration configuration. If the dependency only exists due to unintended coupling, refactoring the design may be better than loading entire extra modules.

## 6. How `BootstrapMode` Changes Context Scope

Consider this **hypothetical** dependency model:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    B[billing]
    R[reporting]
```

| Mode on `order` test | Loaded application modules | Characteristics |
| --- | --- | --- |
| `STANDALONE` *(default)* | `order` | Focuses on `order`'s boundary; external dependencies must be mocked if present |
| `DIRECT_DEPENDENCIES` | `order`, `inventory` | Adds modules that `order` directly depends on |
| `ALL_DEPENDENCIES` | `order`, `inventory`, `catalog` | Adds the entire transitive dependency chain |

This describes **business module scope**, not a list of every bean in the container. `billing` and `reporting` remain excluded in the graph above. When there is a clear integration reason, `extraIncludes` lets you add a module by **logical name**:

```java
@ApplicationModuleTest(
    mode = BootstrapMode.STANDALONE,
    extraIncludes = "billing"
)
class OrderWithBillingIntegrationTests {
    // Target module: order; billing is added for this scenario.
}
```

If writing this extra snippet as a standalone Java file, import `org.springframework.modulith.test.ApplicationModuleTest` and `ApplicationModuleTest.BootstrapMode`. `extraIncludes` neither changes the target module nor legitimizes an invalid architectural dependency. Choose a bootstrap mode based on the scenario under test rather than widening scope merely to bypass missing bean errors.

## 7. Impact on JPA, Transactions, Events, and the Web Layer

Scoping `ApplicationContext` affects different parts of a module's infrastructure differently:

**JPA and databases.** Spring Modulith adjusts packages used for entity scanning per module, yet `@ApplicationModuleTest` **does not automatically create databases, schemas, or data**. When `order` contains JPA repositories, you need a datasource, migrations, transaction manager, and test data isolation strategy. Errors like `relation does not exist` or database connection failures are typically infrastructure issues, not wrong module selection. If using `@EntityScan` or custom persistence configuration, inspect their impact on actual entity scope.

**Application events.** A bean in `order` can call `ApplicationEventPublisher` to emit an event and use `PublishedEvents` to verify publication, even when listeners in `billing` are not bootstrapped. This fits when verifying the **event-publishing contract from the source module**. To confirm that a listener in another module actually ran and updated data, load the relevant listener/module and check outcomes, optionally using `Scenario` for asynchronous/transactional flows.

**Web and security.** `@ApplicationModuleTest` targets multi-layer testing within a module rather than running only controllers or repositories by default. However, web/security contexts also depend on auto-configuration, `webEnvironment` settings, test configuration, and application dependencies. Do not assume every servlet filter, endpoint, or real server starts in every test mode. If you need cross-cutting MVC or JPA slice testing, explore combining `@ModuleSlicing` with the corresponding slice tests in your **version** of Spring Modulith / Spring Boot.

**Transactions and asynchrony.** A test annotated with `@Transactional` can roll back synchronous operations within the test's transaction, but events processed in another transaction or thread do not necessarily roll back with it. When using `Scenario`, actively wait for expected outcomes and clean up or isolate data between tests.

## 8. Observing and Diagnosing Bootstrap Scope

When configuring test logging:

```properties
logging.level.org.springframework.modulith=DEBUG
```

Spring Modulith can log details about the selected module, bootstrap mode, and scanning customizations. Interpret logs for your actual version since exact wording is not a stable API. Reading beans directly from `ApplicationContext`, such as `context.getBeansOfType(...)` in the example, lets you inspect exactly what was registered.

| Symptom | Likely possibilities | How to inspect / resolve |
| --- | --- | --- |
| `@Autowired` cannot find a bean in the current module | Bean not scanned, missing `@Component`/`@Bean`, unmet conditional config | Check package, annotations, `@Profile`, `@Conditional`, and component scan config |
| Missing bean from an external module | `STANDALONE` does not load dependent modules | Mock the external API or choose an appropriate integration mode |
| `billing` bean appears even when testing only `order` | `@Import`, `@TestConfiguration`, auto-configuration, or custom scanning creates the bean | Trace the bean/configuration source; narrow it if contrary to test goals |
| Test cannot identify target module | Test class sits outside module packages or uses a custom module model | Place the test in the module package; supported versions allow `module` and `classes` |
| Context fails creating JPA repository | Missing datasource, entity, schema/migration, or transaction manager | Check persistence configuration and entity scan scope |
| Context starts but business test fails | Having beans present does not guarantee correct behavior | Write assertions for results, events, or post-execution state |
| CI reports architectural dependency violation | Module calls internal API or breaks dependency rules | Verify with `ApplicationModules.verify()` and fix the dependency relationship |

To avoid confusion, always separate three questions: **Is the class on the classpath? Is the bean in the context? Is the module dependency architecturally valid?** These three questions require three different kinds of evidence and can yield different answers.

## 9. Combining Context Tests with Architecture Verification in CI

An `ApplicationContext` that starts successfully does not prove module boundaries are valid in every case. For instance, an `order` class could depend directly on `inventory.internal`; even if the context is configured broadly enough to run, that dependency can still violate architecture rules. Include the following test in your suite:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`@ApplicationModuleTest` can verify structure automatically via `verifyAutomatically` (defaulting to `true` in supported APIs), yet a dedicated architecture test provides a clearer quality gate target when CI filters test groups. You can organize testing layers as:

1. **Architecture tests:** `ApplicationModules.verify()` checks boundaries and dependency rules.
2. **Module integration tests:** `@ApplicationModuleTest` verifies single-module bootstrapping and real bean behavior.
3. **Cross-module / infrastructure tests:** verify cross-module flows, handled events, repositories/databases, and required integration configuration.

Ensure these tests run in the appropriate Maven/Gradle pipeline (`./mvnw test` or `./gradlew test` depending on the project). If the system requires Testcontainers, databases, or brokers, CI runners must supply the matching environment. Never shrink architecture verification coverage just because some integration tests depend on slower infrastructure.

## 10. Self-Check Exercises

1. Create `order` and `billing` modules, each with one `@Service`. Write an `@ApplicationModuleTest` in `order` to confirm the `billing` bean is absent from the `STANDALONE` test context.
2. Make `order` depend on a public API of `inventory`. Observe the missing-bean error in `STANDALONE`, then test both `@MockitoBean` and `DIRECT_DEPENDENCIES`; explain when each approach is appropriate.
3. Add a JPA repository to `order`. If the test fails due to database issues, describe how to tell whether it is a datasource/schema issue or a module-scoping issue.
4. Add an event published by `order` and a listener in `billing`. Write one test verifying **event publication** in `STANDALONE` and another test verifying **successful listener execution** with a widened scope.
5. Create an illegal dependency into another module's internal package, run `ApplicationModules.verify()`, and explain why checking bean presence/absence alone is insufficient.

**Takeaway:** `@ApplicationModuleTest` scopes **application component bootstrapping by module**, particularly component scanning and packages used for auto-configuration and entity scanning. It does not remove classes from the classpath and does not turn off all infrastructure beans. Understanding this scope helps you write reliable module tests, detect tight coupling, verify events/databases at the right level, and protect Spring Modulith boundaries in CI.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Javadoc — `ApplicationModuleTest`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
