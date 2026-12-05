# Logging Module Test Context and Bean Bootstrap

In a Spring Modulith application, a test can fail **while initializing the Spring ApplicationContext**: a bean from a dependent module is missing, multiple beans match the same type, a datasource is absent, or a test configuration accidentally pulls in too many components. At that point, the `@Test` method has not even executed, so looking at assertions alone is rarely enough to tell where the failure lies.

**Logging module test context and bean bootstrap** is how you observe what Spring is initializing during a module test: **which module is being tested, which bootstrap mode is selected, which beans are in the context, which configurations/profiles are active, and at which step initialization failed**. That information distinguishes a test-configuration mistake from an architectural boundary violation or a business regression.

This lesson belongs to the **Observability tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. We will use `@ApplicationModuleTest`, analyze the three bootstrap modes, log safely from `ApplicationContext`, verify architecture independently with `ApplicationModules.verify()`, and tie module, event, database/integration tests together with CI quality gates.

> **Core point:** Logs tell you **what the test context observes**; a bean name appearing in the registry does not guarantee it was instantiated or executes business logic properly. `ApplicationModules.verify()` verifies **architectural constraints**, while `@ApplicationModuleTest` and other tests verify **bootstrap and runtime behavior**. All three forms of evidence are needed and cannot replace one another.

## 1. Why Observe Bootstrap at the Module Scope?

Suppose an application contains modules `inventory`, `order`, and `payment`. `order` calls a stock-lookup API owned by `inventory`, yet does not need to load the entire payment subsystem when testing order logic.

A plain Java unit test does not start a Spring context, so it will not catch dependency injection, bean configuration, or component-scanning mistakes. An application-wide `@SpringBootTest` can catch them, but sometimes drags in unrelated beans and infrastructure, making failures harder to isolate. Spring Modulith's `@ApplicationModuleTest` boots **the selected module scope** and, depending on mode, adds required dependency modules.

When seeing `NoSuchBeanDefinitionException`, you must identify which situation applies:

1. The module under test genuinely lacks an internal bean.
2. The module needs another module's API, yet the test is running in an isolated bootstrap mode.
3. A test bean/configuration was not loaded or was excluded by `@Profile` conditions.
4. A repository or infrastructure piece is missing because database/test configuration is not ready.
5. The dependency between the two modules was designed across the wrong boundary.

These causes lead to **different fixes**. Observing the mode, active profiles, bean definitions, and context failure report prevents the knee-jerk reaction of "widening component scan until the error goes away," which easily breaks module isolation.

## 2. Three Layers of Evidence: Model, Context, and Behavior

| Layer | Tools/evidence | Primary question | What remains unproven |
| --- | --- | --- | --- |
| **Static model** | `ApplicationModules.of(...)`, `verify()` | Are dependencies between modules valid? | Whether Spring creates beans and executes business logic properly |
| **Test runtime bootstrap** | `@ApplicationModuleTest`, context startup logs, bean registry | Does the module test start, and which beans are in the context? | Whether beans execute transactions, queries, or events accurately |
| **Runtime behavior** | AssertJ/JUnit, event tests, database/integration tests | Do outcomes and side effects satisfy contracts? | Does not automatically prove all static dependencies are valid |

Additionally, production metrics, logs, and distributed tracing observe live request flows, yet they are **not what `@ApplicationModuleTest` automatically verifies**. Test logs are a development/CI observability layer, not production monitoring.

## 3. Sample Application: Two Modules with a One-Way Dependency

Suppose the `@SpringBootApplication` class resides at `com.example.shop.ShopApplication`. Under default module detection conventions, direct subpackages `inventory` and `order` are application modules.

```text
com.example.shop
├── ShopApplication.java
├── inventory/                          ← module owning stock
│   ├── StockAvailability.java          ← default API in root package
│   └── internal/
│       └── FixedStockAvailability.java ← implementing bean
└── order/                              ← module consuming stock
    ├── package-info.java               ← allowedDependencies = "inventory"
    └── OrderService.java
```

Here `inventory` is a **closed module** under standard organization. `StockAvailability` is exposed from its root package, while `inventory.internal` is not an API for external modules.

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

Define the contract in `inventory`:

```java
// src/main/java/com/example/shop/inventory/StockAvailability.java
package com.example.shop.inventory;

/** Read-only API; does not reserve or deduct stock. */
public interface StockAvailability {

    int availableToPromise(String sku);
}
```

Simple implementation requiring no database:

```java
// src/main/java/com/example/shop/inventory/internal/FixedStockAvailability.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class FixedStockAvailability implements StockAvailability {

    @Override
    public int availableToPromise(String sku) {
        return "SKU-101".equals(sku) ? 7 : 0;
    }
}
```

Restrict `order`'s dependencies in `order/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

The consuming service imports only the contract:

```java
// src/main/java/com/example/shop/order/OrderService.java
package com.example.shop.order;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockAvailability stocks;

    public OrderService(StockAvailability stocks) {
        this.stocks = stocks;
    }

    public boolean canPlace(String sku, int quantity) {
        return quantity > 0
                && stocks.availableToPromise(sku) >= quantity;
    }
}
```

```mermaid
flowchart LR
    subgraph INV["Application module: inventory"]
        API["API: StockAvailability"]
        IMPL["internal: FixedStockAvailability"]
        IMPL -->|"implements"| API
    end
    subgraph ORD["Application module: order"]
        SVC["OrderService"]
    end
    SVC -->|"allowedDependencies = inventory"| API
    SVC -.->|"no direct access"| IMPL
```

One distinction to note: **`OrderService.canPlace` only looks up availability**; it does not reserve inventory. If a business flow requires actual stock reservation, you must design a write API and test transactions/concurrency separately; naming a method `canPlace` must not give the false impression that stock has been locked.

## 4. How `@ApplicationModuleTest` Determines Which Module Bootstraps

A test in `com.example.shop.inventory` can use:

```java
// src/test/java/com/example/shop/inventory/InventoryModuleTest.java
package com.example.shop.inventory;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class InventoryModuleTest {

    @Autowired
    StockAvailability availability;

    @Test
    void publicStockContractWorks() {
        assertThat(availability.availableToPromise("SKU-101"))
                .isEqualTo(7);
    }
}
```

Spring Modulith infers the target module from the test class's package location using the configured module detection rules. **Placing the test class in the right module package** matters more than trying to derive the module name from the class name. When a test package does not belong to the intended module or uses custom detection configuration, inspect bootstrap messages and fix the test location/configuration.

`@ApplicationModuleTest` leverages Spring's test bootstrap capabilities, yet **does not mean booting every application module**. Depending on the mode, it restricts which application components are considered; meanwhile, infrastructure beans provided by Spring Boot auto-configuration or test configurations can still be present.

### Three Bootstrap Modes

`@ApplicationModuleTest` supports these commonly used `BootstrapMode` options:

| Mode | Application module scope | When to use |
| --- | --- | --- |
| **`STANDALONE`** | Only the target module's application components; does not automatically load implementations from dependent modules | Testing isolation, using test doubles for external dependencies |
| **`DIRECT_DEPENDENCIES`** | The target module and the application modules it depends on directly | Testing integration with direct dependencies |
| **`ALL_DEPENDENCIES`** | The target module plus modules in its transitive dependency chain | When logic also needs deeper transitive dependencies |

The usual default is `STANDALONE`; specifying the mode explicitly keeps readers from guessing:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class InventoryModuleBootstrapTest {
    // ...
}
```

**Do not mistake `ALL_DEPENDENCIES` for "boot every module in the application."** It refers to modules in **the dependency graph of the module under test**, not completely unrelated modules. Actual Spring bean scope is still influenced by auto-configuration, test configuration, and library version.

### Scenario Where `order` Needs `inventory`

`OrderService`'s constructor requires `StockAvailability`. If you try booting **only `order` in `STANDALONE`** without a test double for `StockAvailability`, context startup **may fail when creating the `OrderService` bean** because the implementation in `inventory` has not been loaded.

Switching to `DIRECT_DEPENDENCIES` is an intentional choice when testing real collaboration with `inventory`:

```java
// src/test/java/com/example/shop/order/OrderModuleIntegrationTest.java
package com.example.shop.order;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderModuleIntegrationTest {

    @Autowired
    OrderService orders;

    @Autowired
    StockAvailability stocks;

    @Test
    void bootsOrderWithItsDirectDependency() {
        assertThat(stocks.availableToPromise("SKU-101"))
                .isEqualTo(7);
        assertThat(orders.canPlace("SKU-101", 3)).isTrue();
        assertThat(orders.canPlace("SKU-101", 8)).isFalse();
    }
}
```

This test needs no database because the sample implementation is in-memory. If `inventory` moves to JPA, the test must provide an appropriate datasource and test data, or use a test double when the goal is solely to test `order` in isolation.

## 5. Enabling Logs for Module Tests and Spring Context Creation

Distinguish two sources of logs:

1. **Framework logs:** emitted by Spring Modulith, Spring Test, Spring Boot, and the bean factory during bootstrap. Logger names and exact message wording vary by version.
2. **Intentional test logs:** written by us to expose active profiles, bean definitions, and loaded contracts.

Do not depend on an exact log sentence as if it were a stable API. What you need to read is **bootstrap status and failure root causes**.

### Configuring Logs via a Test Profile

Example test configuration file `src/test/resources/application-test.yml`:

```yaml
logging:
  level:
    org.springframework.modulith: DEBUG
    org.springframework.test.context: DEBUG
    org.springframework.beans.factory.support: INFO
```

For tests using the `test` profile, declare:

```java
import org.springframework.test.context.ActiveProfiles;

@ActiveProfiles("test")
@ApplicationModuleTest
class InventoryModuleTest {
    // ...
}
```

These are **illustrative configurations**: when a project already has `application-test.yml` or custom test properties, merge them according to project conventions. Avoid turning on `DEBUG` logging for every package across every pipeline if log volume becomes excessive.

When investigating a bean-creation issue deeply, you can temporarily raise:

```yaml
logging:
  level:
    org.springframework.beans.factory.support: DEBUG
```

Logs at this level can grow very verbose, so enable them selectively. Furthermore, raising log levels **does not guarantee every bean-creation step emits its own line**; Spring and auto-configuration control actual output. Do not conclude a bean is absent simply because you could not spot its name in a few log lines.

### Logs and Bootstrap Timing

A Spring test context typically passes through phases: resolve configuration → register bean definitions / evaluate conditions → refresh `ApplicationContext` → instantiate required singletons → inject into test → execute `@Test` method.

If **context creation fails before injection**, logging code inside the `@Test` method **never runs**. In that case, inspect the **exception, nested cause, Spring Test bootstrap logs**, and test reports rather than looking for a `LOGGER.info` statement that never had a chance to execute.

## 6. Explicitly Logging Beans Recognized by a Module Test

A transparent observation technique is injecting `ConfigurableApplicationContext` and inspecting bean definition names and resolvable types from the bean factory **without calling `getBean()` across the entire context**.

```java
// src/test/java/com/example/shop/inventory/InventoryBeanBootstrapTest.java
package com.example.shop.inventory;

import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class InventoryBeanBootstrapTest {

    private static final Logger LOG =
            LoggerFactory.getLogger(InventoryBeanBootstrapTest.class);

    @Autowired
    ConfigurableApplicationContext context;

    @Autowired
    StockAvailability stockAvailability;

    @Test
    void logsBeanDefinitionsAndChecksPublicContract() {
        var factory = context.getBeanFactory();

        LOG.info("Active profiles: {}",
                Arrays.toString(context.getEnvironment().getActiveProfiles()));
        LOG.info("Registered bean definitions: {}",
                factory.getBeanDefinitionCount());

        for (String beanName : factory.getBeanDefinitionNames()) {
            // false: avoid forcing FactoryBean initialization just to resolve type.
            Class<?> beanType = factory.getType(beanName, false);

            if (beanType != null
                    && beanType.getName().startsWith("com.example.shop")) {
                LOG.info("Application bean: name={}, type={}",
                        beanName, beanType.getName());
            }
        }

        assertThat(stockAvailability.availableToPromise("SKU-101"))
                .isEqualTo(7);
    }
}
```

**Notable details:**

- `context.getEnvironment().getActiveProfiles()` verifies which profiles are active, avoiding accidental `dev`/test config mix-ups.
- `getBeanDefinitionCount()` counts **bean definitions**, not the number of instantiated bean objects or bootstrapped modules.
- `getBeanDefinitionNames()` lists registered bean names. These may be Spring-generated names or `@Bean` method names, **not necessarily matching class names**.
- `factory.getType(beanName, false)` attempts type resolution without initializing `FactoryBean` instances just to inspect types. Some types may remain unresolved or represent proxies/factories; a `null` value does not prove a bean is missing.
- The `startsWith("com.example.shop")` filter simply reduces log noise. Beans created via `@Bean`, AOP proxies, or factories may not report a type in this package; thus **this is a diagnostic filter, not an authoritative check of module membership**.
- The final assertion verifies observable behavior through the public API. Logs do not replace assertions.

**Do not call `getBean(name)` on every bean definition just to print a list.** Doing so can trigger lazy bean creation, initialize connections/infrastructure, and distort the very bootstrap state you want to observe.

### Example Self-Emitted Log Output

The following illustrates **the format produced by the test code**, not an executed output or a format guaranteed by Spring Modulith:

```text
INFO  InventoryBeanBootstrapTest - Active profiles: [test]
INFO  InventoryBeanBootstrapTest - Registered bean definitions: <N>
INFO  InventoryBeanBootstrapTest - Application bean: name=fixedStockAvailability, type=com.example.shop.inventory.internal.FixedStockAvailability
```

The count `<N>`, bean names, and types may differ due to Spring versions, annotations, proxies, auto-configuration, and test setups. Do not copy this output as a rigid "expected snapshot" across environments.

## 7. Bean Definition, Bean Instance, and "Bootstrapped Module" Are Not Synonyms

A common analysis mistake is treating every logged bean name as proof that a component works properly. Separate these concepts:

| Concept | Observation example | What can be concluded |
| --- | --- | --- |
| **Bean definition** | Bean factory lists `orderService` | Registration metadata exists; does not guarantee an instance was created |
| **Bean type** | `getType(name, false)` returns `OrderService.class` | Spring resolved the type at inspection time |
| **Bean instance** | `context.getBean(OrderService.class)` succeeds | Bean was retrieved/instantiated successfully at call time |
| **Spring context refresh** | Test reaches the `@Test` method | Appropriate refresh phase completed; does not prove all business call paths |
| **Application modules included in bootstrap** | `BootstrapMode.DIRECT_DEPENDENCIES` or module test logs | Module selection policy; bean count does not equal module count |
| **Valid behavior** | Assertions on return values, database, and events | A specific contract meets tested expectations |
| **Valid architecture** | `ApplicationModules.verify()` PASSES | Verified dependency rules are not violated |

In other words, seeing `OrderService` instantiated by Spring **does not prove `order` avoids depending on `inventory.internal`**. You need `verify()` to check boundaries. Conversely, `verify()` PASSING does not prove `StockAvailability` has a live bean or that a datasource connects.

## 8. Diagnosing Three Different Bootstrap Cases

### Case A: `inventory` Bootstraps Independently

With `InventoryBeanBootstrapTest` in `STANDALONE`, the `inventory` module contains the internal implementation `FixedStockAvailability`. Expected outcome: the context boots with a `StockAvailability` bean, and the sample data assertion PASSES.

If the `StockAvailability` bean is missing, check whether the implementation carries `@Service`/`@Bean`, whether the class package lies inside the tested module, and whether a profile or conditional configuration excluded the bean.

### Case B: `order` Bootstraps `STANDALONE` Missing an External Dependency

`OrderService` requires `StockAvailability`, yet isolated mode does not bring implementations from `inventory` into the context. Without a test double or supporting configuration, creating `OrderService` may fail.

The right fix depends on **the test goal**:

- Want to test `order` logic in isolation? Provide a **test double** for the `StockAvailability` interface using the mocking/test-configuration mechanism appropriate for your Spring Boot version.
- Want to test real collaboration with `inventory`? Use `DIRECT_DEPENDENCIES`, as shown in section 4.
- Want to exercise transitive dependent modules? Consider `ALL_DEPENDENCIES`, but avoid widening scope just to work around a configuration mistake.

**Never fix this by importing or injecting `inventory.internal.FixedStockAvailability` from `order`.** That can introduce a boundary violation even if it lets the test locate an implementation.

### Case C: `DIRECT_DEPENDENCIES` Still Fails

If `order` pulls in `inventory` yet context startup still fails, possible causes include:

- The `StockAvailability` bean is unregistered or multiple implementations cause ambiguity.
- `inventory` needs another piece of infrastructure (datasource, messaging) absent from the test environment.
- A `@Profile` or conditional configuration excluded the bean from the context.
- A transitive dependent module was omitted when using direct-dependencies-only mode.
- Spring/`TestConfiguration` or component wiring has an error independent of module scope.

Use **the exception's root cause** and configuration logs to pinpoint the issue. **Do not raise mode to `ALL_DEPENDENCIES` by reflex**: a wider context makes tests harder to isolate and hides undocumented dependency contracts.

### Quick Reference Matrix

| Symptom | What to read in logs/test reports | Solution to consider |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` | Missing bean type, mode, dependency's module | Test double or appropriate dependency bootstrap |
| `NoUniqueBeanDefinitionException` | Candidate list, qualifier/primary | Disambiguate semantically rather than broadening scans recklessly |
| `BeanCreationException` | First nested cause, involved bean/configuration | Fix constructor, config, infrastructure, or test data |
| Datasource/schema error | Auto-config, active profile, JDBC/JPA cause | Use appropriate test DB/schema/migrations |
| Context starts but behavior missing | Are test assertions sufficient? | Add contract/module/integration tests |
| Context starts but uses internal | `verify()` and dependency paths | Switch to exposed API |
| Test logs missing | Did test reach the method, logging level/report config | Read startup exceptions, enable framework logs or test output |

## 9. Architectural Verification Must Be an Independent Test

Bean bootstrap logs do not verify that modules **depend on the right APIs**. Place a JUnit architecture test in the root package:

```java
// src/test/java/com/example/shop/ModulithArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void dependencyBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` analyzes the application module model and normally **does not need to boot the full Spring ApplicationContext** to check dependencies. For closed modules, a reference from another module into an unexposed subpackage is rejected; `allowedDependencies` constrains allowed relationships and detects dependency cycles.

For example, if `order` references a `public` class in `inventory.internal`, Java may allow compilation, yet `ApplicationModules.verify()` must flag the boundary-crossing relationship. If the class is package-private, Java blocks it earlier. Meanwhile, `@ApplicationModuleTest` might still start if the context happens to have all beans—**a passing bootstrap does not prove passing architecture**.

Comparison table:

| Scenario | Context/log test | `verify()` |
| --- | --- | --- |
| `inventory` boots standalone, valid bean | May PASS | PASS if model has no violations |
| `order` `STANDALONE` missing `inventory` bean without test double | **FAILS** creating context | May PASS because architectural dependency is valid |
| `order` uses `public` class in `inventory.internal` | May PASS if wiring happens to succeed | **FAILS** due to dependency on unexposed internals |
| `order` forms cycle with another module | May start or fail depending on wiring | **FAILS** per cycle rule |
| Valid bean returning wrong data | Context may PASS | May PASS; behavior assertions must FAIL |

All outcomes reflect **expectations from the sample design**, not build reports from Gradle/Maven on a specific repository.

## 10. Event, Database, and Integration Testing: Reading Logs at the Right Layer

### 10.1. Event Tests

When `order` emits `OrderPlaced` and `shipping` listens, context logs show whether the listener bean was registered/initialized. However, that **does not prove the event was published or processed**.

Dedicated tests are required:

1. When placing an order succeeds, an `OrderPlaced` event with valid payload is published.
2. When the order-creation transaction fails, the event is not processed spuriously.
3. The listener performs the right side effects; retry/idempotency policies exist where needed.
4. When using `@ApplicationModuleListener`, verify processing timing, transactions, and retries according to your actual Spring Modulith version's configuration.

In Spring Test, you can use `@RecordApplicationEvents` and `ApplicationEvents` to record events within the test context; for asynchronous or transaction-bound flows, add appropriate scenario or integration testing tools.

**A "listener bean registered" log differs from asserting "event was received,"** and both differ from proving durable event persistence/delivery.

### 10.2. Database Tests

If `FixedStockAvailability` is replaced with Spring Data JPA, module bootstrap may require a datasource, migrations, and test data. A "repository bean initialized" log does not prove queries are accurate or transactions are safe under concurrency.

Questions to verify separately:

| Question | Appropriate evidence |
| --- | --- |
| Was the repository bean created? | Context test and bean inspection |
| Which datasource was selected? | Active profile, vetted datasource config, test setup |
| Does the query return the right stock count? | Database test with seed data |
| Can concurrent reservation requests oversell stock? | Concurrency/integration test |
| Is entity-to-DTO mapping accurate? | Contract + database tests |
| Does another module import the repository directly? | `ApplicationModules.verify()` |
| Does the transaction roll back on errors? | Integration/transaction test |

Never log **passwords, JDBC URLs containing credentials, access tokens, or customer data** purely for diagnostic convenience. If you need to confirm the target database, log profile names, vetted environment labels, or safe test container metadata.

### 10.3. Integration Tests

A multi-module integration test can use `@SpringBootTest` or an intentionally broadened `@ApplicationModuleTest` scope. If a failure appears when booting the full application context but not in isolated module tests, compare:

- Active profiles, test properties, and bean conditions.
- Modules included in the context.
- Duplicate-type beans or auto-configuration differences.
- Database/event infrastructure data in each environment.

Do not blindly blame Spring Modulith or turn up logging everywhere indiscriminately. Using **targeted traces + clear assertions** shortens investigation far better than dumping the entire bean registry to logs.

## 11. Logging Helpfully Without Creating Flaky Tests

Distinguish **logs for human inspection** from **assertions used as quality gates**.

| Content | Should you log it? | Should you hard-assert it? |
| --- | --- | --- |
| Target module name and `BootstrapMode` | Yes, when diagnosing | Can check config/target via appropriate mechanisms rather than log text |
| Active profiles | Yes, in test logs | Assert only when strictly invariant |
| Total bean definition count | Can log | **Do not** assert exact volatile numbers |
| Names of all Spring Boot beans | Only during deep investigation | Never snapshot the entire list |
| Presence of `StockAvailability` API | Can log | **Yes**, via injection/`getBean` and behavioral assertions |
| Specific internal repository bean | Can log in module tests | Never turn into a cross-module contract |
| Business outcomes | Log enough to diagnose, avoiding sensitive data | **Yes**, with explicit expected values |
| Valid module boundaries | `toString()` helps reading | **Yes**, via `ApplicationModules.verify()` |

A common anti-pattern:

```java
// NOT RECOMMENDED: exact bean counts are not a stable contract.
assertThat(context.getBeanFactory().getBeanDefinitionCount()).isEqualTo(143);
```

Different Spring Boot versions, starters, proxies, and test configurations alter bean definition counts even when architecture and logic remain sound. Assert that **contract beans are present and behave properly**, using total counts strictly as diagnostic hints.

Similarly, do not write tests parsing a specific Spring Modulith log sentence to infer bootstrap mode. Logger naming and output formatting **are not business contracts**.

## 12. Configuring CI So Logs Are Preserved When Bootstrap Fails

A test whose context fails before entering `@Test` still produces JUnit/build reports, provided the test runner and CI are configured to keep output. Preserving **test results and stack traces** is therefore crucial.

### Gradle/JUnit

In a project using Groovy DSL:

```groovy
tasks.named('test') {
    useJUnitPlatform()

    testLogging {
        events 'failed', 'skipped'
        exceptionFormat = 'full'
        showStandardStreams = true
    }
}
```

This configuration helps during investigation, though `showStandardStreams = true` can make CI logs very long. Once the pipeline is stable, you can disable continuous stdout and enable it selectively in diagnostic jobs; prioritize preserving informative test reports and exceptions.

Run command:

```bash
./gradlew test
```

Or with Maven in a project configured for Surefire/JUnit 5:

```bash
mvn -B test
```

**Note:** Gradle's `test` task or Maven's `test` goal may **exclude** integration tests separated into their own task/plugin. CI must execute mandatory suites according to the project's actual setup.

### GitHub Actions Example Saving Test Reports

```yaml
name: Modulith test diagnostics

on:
  pull_request:

jobs:
  module-tests:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Run architecture and module tests
        run: bash ./gradlew --no-daemon test

      - name: Preserve JUnit reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-test-reports
          path: |
            **/build/test-results/test/*.xml
            **/build/reports/tests/test/**
          if-no-files-found: warn
```

This illustrates **a possible workflow when the Gradle wrapper sits at the root**. Java version, paths, and integration test invocation must be tailored to your project; there is no assumption that this workflow has been executed or configured in the current workspace.

`if: always()` preserves reports even when the test step fails. However, uploading reports does not change test outcomes. To block bad merges, the repository must configure branch protection/rulesets requiring the test job to succeed.

### Three Required Gate Types

1. **Architecture gate:** `ApplicationModules.of(ShopApplication.class).verify()` fails JUnit on structural violations.
2. **Module bootstrap/contract gate:** `@ApplicationModuleTest` with `STANDALONE` or appropriate expanded mode, asserting beans and behavior.
3. **Behavior/integration gate:** events, database, transactions, and other runtime dependencies verified in their respective suites.

If a job passes `-x test`, `-DskipTests`, or skips the source set containing architecture tests, a green pipeline **does not prove the gate is still active**.

## 13. Exercise: Investigating a Module Test Context That Fails to Start

### Context

Module `inventory` has `StockAvailability` and `FixedStockAvailability`. Module `order` requires `StockAvailability`. A PR adds `OrderService`; an `@ApplicationModuleTest` test sits in package `order`, yet bootstrap fails with a missing bean error.

### Tasks in Sequence

1. **Set up baseline:** create the `ShopApplication`, `inventory`, and `order` structure with API and implementation as shown in the example.
2. **Write architecture test:** call `ApplicationModules.of(ShopApplication.class).verify()` and confirm `order -> inventory` via the default API is valid.
3. **Test module in isolation:** place a class in package `order` with `@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)` without supplying a test double for `StockAvailability`. Observe why the context fails.
4. **Read stack trace:** find the missing bean type, its owning module, and verify the selected mode. Explain why a missing bean in the context **does not necessarily mean the architecture is wrong**.
5. **Switch to direct-dependency testing:** use `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` and confirm `OrderService`/the inventory API inject as designed.
6. **Add controlled logging:** print active profiles, total bean definition count, and resolvable types under `com.example.shop` from the bean factory. Do not instantiate every bean just to log.
7. **Test a configuration change:** temporarily stop registering the `StockAvailability` implementation. Compare the context error in `DIRECT_DEPENDENCIES` against the missing-module error in `STANDALONE`.
8. **Create a separate architectural violation:** make `order` actually reference a dummy `public` type in `inventory.internal`. Run `verify()` and explain why this failure differs from a missing bean.
9. **Create a behavioral bug:** change the sample stock count from `7` down to `2` while keeping the bean and API; confirm the context can boot while business assertions must fail.
10. **Try expanded infrastructure:** if switching the implementation to JPA, provide a datasource/seed data and database tests; if emitting events, add payload and listener tests.
11. **Restore clean code:** remove intentional faults; run architecture tests, module tests, and related suites.
12. **Integrate into CI:** run mandatory tests, preserve stack traces/JUnit reports when bootstrap fails, and ensure required checks block merges on FAIL.

### Acceptance Matrix

| State | Context bootstrap | `verify()` | Behavior assertions |
| --- | --- | --- | --- |
| `inventory` standalone with valid bean | PASS | PASS if whole model is valid | PASS with sample stock |
| `order` standalone missing `StockAvailability` and no test double | **FAIL** during bean creation | May PASS | Not yet executed |
| `order` direct dependencies with matching bean | PASS | PASS if whole model is valid | PASS with valid data |
| `order` references public `inventory.internal` | May PASS | **FAIL** | May PASS |
| Bean exists but returns wrong count | PASS | May PASS | **FAIL** if expected value is checked |
| Database test missing schema | **FAIL** or fails on query | May PASS | **FAIL/Not run**, depending on phase |

Table outcomes are **exercise expectations**, not execution logs from a live repository.

### Self-Assessment Questions

**1. Why do `InventoryBeanBootstrapTest` logs not appear when the test context fails?** Because the `@Test` method may never have executed; inspect Spring bootstrap logs and nested exceptions captured by the test runner.

**2. How do `STANDALONE` and `DIRECT_DEPENDENCIES` differ?** `STANDALONE` focuses on the target module; `DIRECT_DEPENDENCIES` also includes the application modules that the target module directly depends on in bootstrap scope.

**3. Does the list of bean definitions confirm every bean has finished initializing?** No. The registry can hold lazy beans, factories, and uninstantiated metadata; distinguish definition, type, and instance.

**4. Why can a test that finds the `StockAvailability` bean still violate architecture?** Because bean wiring can succeed while code depends on `inventory.internal` classes or forms cycles; `ApplicationModules.verify()` is still needed.

**5. What information should you log when debugging?** Mode, target module, active profiles, selective bean definitions/types, and error root causes; never log secrets or snapshot all beans as an assertion.

**6. How does CI protect both structure and behavior?** By running `verify()` alongside `@ApplicationModuleTest`, contract, event/database/integration tests, archiving failure reports, and requiring the job to pass before merging.

## 14. Common Pitfalls

**"`@ApplicationModuleTest` must load the whole application."** No. It is designed to initialize an intentional application module scope; `BootstrapMode` controls how it expands to dependent modules.

**"Seeing a bean in logs means the bean was created and works."** No. Distinguish bean definition, type, and instance; only behavioral assertions or integration tests confirm real functionality.

**"A missing bean means `allowedDependencies` is wrong."** Not necessarily. A valid architectural dependency can still be absent in `STANDALONE`; inspect mode, mocks, and test configuration first.

**"Switching to `ALL_DEPENDENCIES` is always the fastest fix."** The context may pull in more modules than needed and lose isolation. Identify the test goal, direct/transitive dependencies, and truly required infrastructure.

**"Context logs PASS so `verify()` does not need to run."** Wrong. Successful bootstrap is runtime evidence; it does not prove dependency boundaries are respected.

**"`verify()` PASSES so databases and events are also valid."** Wrong. Transactions, consistency, retries, event payloads, and mappings require separate tests.

**"Asserting bean count equals a constant protects the module."** Brittle. Bean counts and names shift across starter/auto-configuration versions; assert meaningful contracts instead.

**"Turning on `TRACE` for all of Spring on every PR gives the best observability."** Not necessarily; excessive logs obscure causes, slow pipelines, and risk leaking configuration data. Enable selectively in scope and duration.

## 15. Key Takeaways

**Logging module test context and bean bootstrap** lets developers see what `@ApplicationModuleTest` is actually loading, especially when tuning `BootstrapMode`, active profiles, and dependency injection. Use `ConfigurableApplicationContext` and the bean factory to inspect **bean definitions/types** selectively; read **root causes in startup logs** when tests fail before reaching `@Test`. Never substitute bean counts, log strings, or context startup for behavioral assertions. Run **`ApplicationModules.verify()`** to protect static boundaries; combine **`@ApplicationModuleTest`**, event tests, database tests, integration tests, and CI reports to catch both configuration errors and regressions. A valuable quality gate both **fails when structure or behavior is wrong** and provides enough diagnostics to pinpoint the cause without breaking module boundaries.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
