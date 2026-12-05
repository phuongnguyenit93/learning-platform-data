# Reading ApplicationContext Failure Stack Traces

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, the `Failed to load ApplicationContext` error is one of the most common obstacles when running `@ApplicationModuleTest`, `@SpringBootTest`, or integration tests with a database. This message only tells you that Spring could not build the test context; the actual cause usually lies deeper in the exception chain.

After this lesson, you will be able to:

- Recognize the multi-layer structure of a stack trace: the JUnit/Spring Test error on the outside, the bean instantiation error in the middle, and the **actionable root cause** inside.
- Read `Caused by:`, `Suppressed:`, bean names, constructor parameters, configuration, and classes/packages to isolate the failure.
- Distinguish between error categories such as `NoSuchBeanDefinitionException`, `UnsatisfiedDependencyException`, `BeanCreationException`, property errors, DataSource/JPA errors, migrations, and component scanning.
- Analyze why `@ApplicationModuleTest` in `STANDALONE` mode might not create beans belonging to another module even though the full application runs.
- Choose the appropriate fix: adding a test double via `@TestConfiguration`, intentionally bootstrapping dependent modules, fixing configuration/profiles, or fixing production code.
- Avoid confusing `ApplicationContext` loading errors with `ApplicationModules.verify()` failures, `PublishedEvents` assertions, or `Scenario` timeouts.
- Integrate the failure investigation method into CI quality gates to reduce diagnosis time and avoid "fixing" failures by blindly expanding the context.

## 1. What Does ApplicationContext Do When a Test Starts?

The Spring `ApplicationContext` is the container that holds and coordinates beans. When a Spring test starts up, the framework must locate the application configuration, scan or import the components within the required scope, read properties, apply auto-configuration conditions, build the dependency graph, instantiate beans, and run the corresponding callbacks.

Spring Modulith's `@ApplicationModuleTest` adds an important factor: **the bootstrapped module scope**. A test for the `orders` module does not necessarily load all beans from `inventory`, `billing`, or `notifications`. This keeps tests fast and protects boundaries, yet a dependency outside the module may lack a bean when the test starts.

```mermaid
flowchart TD
    A["JUnit runs test"] --> B["Spring Test resolves test context"]
    B --> C["Find Spring Boot configuration and module"]
    C --> D["Scan/import beans + auto-configuration"]
    D --> E["Read properties, profiles, dependencies, and infrastructure"]
    E --> F{"ApplicationContext created successfully?"}
    F -->|"Yes"| G["Run @Test and event assertions"]
    F -->|"No"| H["Failed to load ApplicationContext"]
    H --> I["Find Caused by + root bean/config"]
    G --> J{"Test assertion succeeded?"}
    J -->|"No"| K["AssertionError / timeout / verification failure"]
```

Therefore, if the context has not been created, `PublishedEvents` or `Scenario` assertions inside `@Test` **have not even had a chance to run**. Do not investigate event logic before resolving bootstrap errors.

### 1.1. Three Groups of Information to Collect

| Information | Example | Purpose |
| --- | --- | --- |
| **Which test failed?** | `OrderCheckoutModuleTests` | Identifies the module and the scope the test is bootstrapping |
| **Which bean could not be created?** | `orderCheckoutService`, constructor parameter `0` | Points to where Spring is trying to wire dependencies |
| **What is the lower-level cause?** | `NoSuchBeanDefinitionException` for `StockAvailability` | Reveals the specific missing dependency |

The `Failed to load ApplicationContext` message **is not the final diagnosis**; it is the starting point for reading further.

## 2. Anatomy of a Multi-Layer Stack Trace

Suppose a test in the `orders` module fails. The abbreviated log below is an **illustrative example**, not the output from an actual run:

```text
java.lang.IllegalStateException:
  Failed to load ApplicationContext for
  [MergedContextConfiguration@... testClass =
   com.example.shop.orders.OrderCheckoutModuleTests, ...]
    at org.springframework.test.context.cache.
       DefaultCacheAwareContextLoaderDelegate.loadContext(...)

Caused by: org.springframework.beans.factory.
  UnsatisfiedDependencyException:
  Error creating bean with name 'orderCheckoutService':
  Unsatisfied dependency expressed through constructor parameter 0
    at org.springframework.beans.factory.support.
       ConstructorResolver.createArgumentArray(...)

Caused by: org.springframework.beans.factory.
  NoSuchBeanDefinitionException:
  No qualifying bean of type
  'com.example.shop.inventory.StockAvailability' available:
  expected at least 1 bean which qualifies as autowire candidate
    at org.springframework.beans.factory.support.
       DefaultListableBeanFactory.raiseNoMatchingBeanFound(...)
```

Read it in two directions:

1. **Top to bottom:** identify the failing test, context type, bean name that failed to initialize, and bootstrap steps.
2. **From the deepest `Caused by` back up:** locate the specific cause and trace back to the component that requested that dependency.

From the log excerpt we get:

| Layer | Segment to note | Meaning |
| --- | --- | --- |
| Outer wrapper | `IllegalStateException: Failed to load ApplicationContext` | The context could not start |
| Dependent bean | `UnsatisfiedDependencyException` | `orderCheckoutService` did not receive all required dependencies |
| Wiring site | `constructor parameter 0` | The first constructor parameter needs inspection |
| Specific cause | `NoSuchBeanDefinitionException` | The context has no matching bean of type `StockAvailability` |
| Module clue | `com.example.shop.inventory.StockAvailability` | The type belongs to the `inventory` module API, which may be outside the bootstrap scope |

**Initial conclusion:** this is an issue about **available beans in the test context**, with no evidence that `OrderCheckoutService` miscalculates business logic or publishes `OrderPlaced` incorrectly.

### 2.1. Is the “Deepest Error” Always the One to Fix?

Not always. The deepest `Caused by` in a chain might just be a `ClassNotFoundException`, `SQLException`, or parsing error, while the right fix belongs in the dependency declaration, migration, or property above it. You need to combine:

- **Technical cause near the bottom**: missing class, unable to connect to DB, invalid property value.
- **Bean/config depending on that cause**: service, datasource, entity manager, auto-configuration.
- **Module test context**: which module the bean belongs to, whether it is bootstrapped, and whether `@Profile`/`@Conditional` conditions excluded it.

In other words, "reading the last line" is a step to gather clues, **not a substitute for reasoning about the dependency graph**.

### 2.2. Which Stack Frames Are Valuable?

Most `at org.springframework...` lines describe the path taken through the framework. They are useful for knowing the bootstrap stage, but usually not where code needs fixing. Prioritize:

1. Messages containing a **specific bean name**.
2. Messages containing a **fully qualified type including package**.
3. `Caused by` lines explaining the **reason**.
4. The first stack frame belonging to an **application package** if the exception originates from your own code.
5. The test configuration and Spring Modulith scope determined from the test class.

As for `Suppressed:`, you should not ignore it outright: it may indicate another error occurring while closing resources or destroying the context. However, if the primary error is already `NoSuchBeanDefinitionException` during bootstrap, do not fix a `Suppressed` error thrown during cleanup before addressing the initialization cause.

## 3. A Six-Step Log-Reading Workflow

A repeatable workflow when a test goes red:

### Step 1 — Identify which phase the failure occurred in

Find the test name and the initial section indicating:

- `Failed to load ApplicationContext` → **bootstrap did not complete**.
- `AssertionFailedError` or `AssertionError` after the test ran → **assertion failed**, not necessarily due to the context.
- `Timeout` while `Scenario` waits for a listener → could be async processing, transaction, matching condition, or listener scope.
- `ApplicationModules.verify()` failure → could be an **architectural rule**, which does not necessarily mean a bean is missing.

### Step 2 — Find the Caused by chain of the first failure

Scroll to the relevant `Caused by:` in the **first** failure and read down to the most specific cause. A long log may contain multiple tests or multiple framework attempts to reuse the same context; do not mechanically pick the very last exception.

### Step 3 — Record the bean name, type, and constructor parameter

For example:

```text
bean: orderCheckoutService
constructor parameter: 0
required type: com.example.shop.inventory.StockAvailability
test: com.example.shop.orders.OrderCheckoutModuleTests
```

From there, cross-check the constructor and package in the failing example/code snippet itself. **The fully qualified type matters more than the simple name**, because a project can have multiple interfaces with the same simple name.

### Step 4 — Cross-check the context scope

Check the test's annotations: `@ApplicationModuleTest` or `@SpringBootTest`? For a module test, is it running in `STANDALONE` mode? Does the dependency bean belong to another module? For any Spring test, are there `@Profile`, `@ConditionalOnProperty`, qualifiers, or test configurations?

### Step 5 — Choose the **smallest targeted** change

For example, a test focused on `orders` can provide a `StockAvailability` stub in the test context; an integration test requiring a real implementation can bootstrap the dependent module. Do not convert every test to `@SpringBootTest` just to avoid finding the missing bean.

### Step 6 — Re-run the exact test and evaluate any new error

After fixing bootstrap, run the specific test first. If the context now loads but a business assertion fails, that is **a different failure layer** and needs its own diagnosis. Only afterwards should you expand to the full suite/CI.

## 4. Case Study: Missing Bean in @ApplicationModuleTest

This is the core scenario of the lesson. In the example project, the `orders` module uses a public interface of the `inventory` module to check stock before publishing an event.

### 4.1. Module Structure

```text
com.example.shop
├── ShopApplication.java                # @SpringBootApplication
├── orders
│   ├── OrderPlaced.java
│   ├── OrderCheckoutService.java
│   └── [test] OrderCheckoutModuleTests.java
└── inventory
    ├── StockAvailability.java           # Public API
    └── internal
        └── DatabaseStockAvailability.java
```

In this example, `orders` **is allowed** to depend on the public interface `inventory.StockAvailability` according to the designed boundaries. The `inventory` module owns the implementation inside `inventory.internal`.

File `src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

import java.util.UUID;

public interface StockAvailability {

    boolean available(UUID productId);
}
```

File `src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID productId) {
}
```

File `src/main/java/com/example/shop/orders/OrderCheckoutService.java`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderCheckoutService {

    private final StockAvailability stock;
    private final ApplicationEventPublisher publisher;

    public OrderCheckoutService(
            StockAvailability stock,
            ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.publisher = publisher;
    }

    public void checkout(UUID orderId, UUID productId) {
        if (!stock.available(productId)) {
            throw new IllegalStateException("Product unavailable");
        }

        publisher.publishEvent(
                new OrderPlaced(orderId, productId));
    }
}
```

The service has two dependencies injected by Spring via constructor: `StockAvailability` at parameter **0**, and `ApplicationEventPublisher` at parameter **1**.

### 4.2. Initial Test Without Providing the Dependent Bean

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderCheckoutModuleTests {

    @Autowired
    OrderCheckoutService service;

    @Test
    void checkoutPublishesEvent() {
        // The test will not reach here if the context fails to load.
    }
}
```

With the hypothetical module layout above, this test bootstraps the `orders` module by default. The implementation bean `DatabaseStockAvailability` belongs to the `inventory` module and is not within the bootstrap scope. Spring sees `OrderCheckoutService` but cannot find a `StockAvailability` bean to pass into the constructor.

Therefore, a log like `UnsatisfiedDependencyException → NoSuchBeanDefinitionException` makes complete sense. **It is not that the interface is "missing" from the classpath**; the class exists for compilation, but **there is no matching bean instance in the current context**.

This is a very memorable distinction:

| Issue | How to recognize it | Direction to handle |
| --- | --- | --- |
| Class missing from classpath | `ClassNotFoundException` / `NoClassDefFoundError` | Check dependencies/module build |
| Class exists, but no Spring bean | `NoSuchBeanDefinitionException` | Check scanning, bootstrap scope, profile, configuration |
| Multiple beans of the same type | `NoUniqueBeanDefinitionException` | Inspect `@Qualifier`, `@Primary`, bean design |
| Bean exists, but instantiation fails | `BeanCreationException` with a deeper cause | Read the specific constructor/config/DB error |

### 4.3. Targeted Fix Using @TestConfiguration

If the test only wants to prove that **the orders module publishes `OrderPlaced` when stock is available**, the `StockAvailability` dependency can be a **stub** within the test scope:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderCheckoutModuleTests.AvailableStock.class)
class OrderCheckoutModuleTests {

    @Autowired
    OrderCheckoutService service;

    @TestConfiguration(proxyBeanMethods = false)
    static class AvailableStock {

        @Bean
        StockAvailability stockAvailability() {
            return productId -> true;
        }
    }

    @Test
    void checkoutPublishesEvent(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();

        service.checkout(orderId, productId);

        var placed = events.ofType(OrderPlaced.class)
                .matching(event ->
                        orderId.equals(event.orderId()));

        assertThat(placed)
                .hasSize(1)
                .allSatisfy(event ->
                        assertThat(event.productId())
                                .isEqualTo(productId));
    }
}
```

The stub satisfies the public interface that `OrderCheckoutService` actually uses. The test remains focused on `orders`; it does not need to load the database, repositories, or all internal implementations of `inventory`. Once the context starts up, `PublishedEvents` can verify the event published by the service.

**Two notes on test quality:**

1. A stub that always returns `true` is only suitable for testing the "in stock" branch. You should add a separate test with a stub returning `false` or a controllable configuration if you want to guard the rejection branch.
2. A module test using a stub **does not** prove that the `DatabaseStockAvailability` implementation works, does not verify DB connectivity, and does not replace an integration test between `orders` and `inventory`.

### 4.4. Alternative: Bootstrapping Dependent Modules

If the test goal is to verify **real integration** between `orders` and beans in `inventory`, Spring Modulith allows selecting a broader bootstrap mode. Annotation example:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderInventoryIntegrationTests {
    // Integration test with the actual dependency module.
}
```

Modes such as `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` have different scopes; how actual dependencies are determined depends on module structure and project configuration. For this example, `DIRECT_DEPENDENCIES` makes sense if `inventory` is a validly modeled direct dependency of `orders`.

Choosing a bootstrap mode is a **testing scope decision**, not a universal "fix missing bean" trick:

- Testing only `orders`'s contract: prefer stubbing the public dependency.
- Integration testing `orders + inventory`: bootstrap the real implementation and required infrastructure.
- End-to-end multi-module testing: a broader integration test, when explicitly required.

If switching to a broader mode introduces DataSource/JPA errors, it may be because you just brought a module requiring a database into the context; read the **new error** rather than guessing from the old message.

## 5. One Error That Looks the Same but Has Different Causes

`UnsatisfiedDependencyException` only states that a bean did not receive its dependency. Several root causes can be completely different:

### 5.1. Component Outside the Scan Scope

For example, `StockAvailability` has an implementation:

```java
public class DatabaseStockAvailability
        implements StockAvailability {
    // ...
}
```

If a class is expected to be a Spring component but lacks `@Component`/`@Service`, is not returned from a `@Bean` method, and is not imported, Spring will not create the bean.

However, in a modular architecture, **do not automatically add `@ComponentScan("com.example.shop")` to every module test**. Doing so can cause the test to load too many beans, mask an incorrect bootstrap scope, and weaken the value of `@ApplicationModuleTest`.

### 5.2. Bean Excluded by Profile or Property

```java
@Profile("prod")
@Service
class DatabaseStockAvailability
        implements StockAvailability {
    // ...
}
```

If the test runs under the `test` profile, this implementation **will not appear**. Similarly, a bean with `@ConditionalOnProperty` is only created when the matching property is set. When the log reports no bean available, inspect **bean registration conditions**, not just the package.

The fix is to use a bean suitable for tests or explicitly declare the intended profile/property. Do not enable the production profile just to make a test pass if it pulls in unnecessary credentials and real integrations.

### 5.3. Multiple Beans for the Same Interface

```text
Caused by: NoUniqueBeanDefinitionException:
  No qualifying bean of type '...StockAvailability' available:
  expected single matching bean but found 2:
  databaseStockAvailability, cachedStockAvailability
```

This is not a "missing bean" but **multiple candidates**. Check whether the constructor has `@Qualifier`, which bean is designed as the default, and whether `@Primary` should be used. Do not enable bean-definition overriding to make bean competition errors disappear without clarifying each implementation's responsibility.

### 5.4. Circular Dependencies

```text
Caused by: BeanCurrentlyInCreationException:
  Error creating bean with name 'orderService':
  Requested bean is currently in creation
```

The code may have formed a cycle `OrderService → PaymentService → OrderService`. With Spring Modulith, a circular bean dependency can also signal that module boundaries are misaligned. Split responsibilities or use events/appropriate public APIs, and run `ApplicationModules.verify()`. Do not default to enabling `spring.main.allow-circular-references=true` as an architectural fix.

## 6. ApplicationContext Errors Related to DataSource, JPA, and Migrations

An `@ApplicationModuleTest` may load repository/JPA beans if the module actually needs a database. In that case, a `Failed to load ApplicationContext` log can stem from infrastructure rather than a business dependency.

| Prominent log line | Cause to check | Diagnostic action |
| --- | --- | --- |
| `Failed to configure a DataSource` | Missing URL/driver or no suitable embedded DB | Check test profile, driver dependency, datasource configuration |
| `Cannot load driver class` | Missing JDBC driver or wrong class name | Check dependency on the proper test/runtime classpath |
| `Connection refused` / `SQLTransientConnectionException` | Database not running, wrong host/port, network | Check test infrastructure, connection URL |
| `FlywayException` / `LiquibaseException` | Migration syntax error, ordering, or schema state | Find the specific migration and SQL in `Caused by` |
| `BeanCreationException: entityManagerFactory` | Entity mapping, schema, dialect, or datasource | Read further into `Caused by` to differentiate |
| `Not a managed type` | Repository references an entity not managed by JPA | Check `@Entity`, package scan, and bootstrap scope |
| `Schema-validation: missing table` | Test schema differs from entity mapping | Check migrations/DDL and test profile |

### 6.1. DataSource Error Example

```text
java.lang.IllegalStateException:
  Failed to load ApplicationContext ...
Caused by: org.springframework.beans.factory.BeanCreationException:
  Error creating bean with name 'dataSource' ...
Caused by: java.lang.IllegalStateException:
  Cannot load driver class: org.postgresql.Driver
```

This is an **illustrative example** of a classpath-related error. Do not start by editing `OrderService`; first check the JDBC driver dependency and how the test profile configures the datasource.

For projects using H2 for tests, you need the H2 dependency at test runtime and appropriate schema/test data. If using Testcontainers, ensure the test is properly configured to create a datasource from the container and that the environment supports it. Do not replace a DB error by mocking every repository if the test's purpose is to verify persistence.

### 6.2. "Database Failure" Does Not Mean Every Test Needs a Database

If a test only aims to verify an event from a small service, check whether it can run at module scope with a suitable fake repository/interface. Conversely, when the module requires testing the database and post-commit transactions, you need an integration test with real infrastructure or a properly configured test DB.

**Selection principle:** narrow test scope to match the contract under test, never narrow it to avoid catching errors belonging to that contract.

## 7. Spring Boot Configuration and Test Class Errors

### 7.1. @SpringBootConfiguration Not Found

```text
IllegalStateException:
  Unable to find a @SpringBootConfiguration by searching
  packages upwards from the test
```

Spring Boot tests typically search for configuration up the package hierarchy from the test class. Verify whether the test is located under the application's root package and whether an appropriate `@SpringBootApplication` class exists. If the test is in an unrelated package, you may need to explicitly declare the application configuration according to the test type.

Do not add a second `@SpringBootApplication` in tests just to silence the message without understanding how Spring Modulith detects the root module; it can alter the scan scope and architectural verification.

### 7.2. Unresolved Property

```text
Caused by: IllegalArgumentException:
  Could not resolve placeholder 'payment.gateway.url'
  in value "${payment.gateway.url}"
```

The cause is that **the property is not provided in the test environment** or the right profile/source is not loaded. For a module test that does not call the real gateway, you can supply a valid dummy value or a test double at the appropriate boundary. For a real integration test, configure the corresponding environment/infrastructure.

When the log mentions a specific property, prioritize checking the property name, test profile, config sources, and bean conditions before changing the entire application context.

### 7.3. Code Execution Error During Bean Initialization

```text
Caused by: BeanCreationException:
  Error creating bean with name 'someInitializer' ...
Caused by: IllegalArgumentException:
  Invalid range: maximum must be greater than minimum
    at com.example.shop.orders.internal.SomeInitializer.initialize(...)
```

Here the cause may lie inside `@PostConstruct`, a constructor, a `@Bean` factory method, or an initialization callback. The stack frame belonging to the `com.example.shop...` package is the priority place to inspect. Adding fake beans will not fix production code that is genuinely failing during bootstrap.

## 8. Reading Logs When Context Caching and Failure Thresholds Appear

Spring Test has an **ApplicationContext caching** mechanism so tests with equivalent configurations do not repeatedly rebuild the context. In Spring Framework versions that support a *context failure threshold*, once a context configuration has failed, subsequent attempts may be skipped with a message like:

```text
ApplicationContext failure threshold (1) exceeded:
skipping repeated attempt to load context
```

This message **is not the root cause**. It means the framework already knows loading that context configuration failed within the current cache scope and is avoiding futile retries. The error to fix is in the **first failed context load** earlier in the log.

How to investigate:

1. Find the first occurrence of `Failed to load ApplicationContext` corresponding to that test context.
2. Read the `Caused by` of that occurrence instead of only the `failure threshold exceeded` line at the end of the report.
3. If CI runs many tests in a suite, isolate the first failing test so the log is short and easy to inspect.
4. After fixing the root issue, re-run the tests; you do not need to "disable" the threshold as a long-term solution.

Differences in Spring Framework versions can affect the exact wording and display of the message; do not assume every older Spring Boot project prints the exact `failure threshold` line shown above.

## 9. Distinguishing Bootstrap Errors from Architecture Errors and Event Assertions

In this module there are at least four common failure categories:

| Category | Symptom | Primary investigation path |
| --- | --- | --- |
| **Context bootstrap** | `Failed to load ApplicationContext` | Beans, profiles, bootstrap scope, datasource, configuration |
| **Module architecture** | `ApplicationModules.verify()` reports dependency violation | Module relationships, public API, named interfaces, dependency cycles |
| **Event assertion** | AssertJ `Expected size: 1 but was: 0` or different payload | Publisher, transaction, ID, publish count, payload |
| **Async/transaction completion** | `Scenario` wait times out | Listener registration, executor, transaction commit, matching predicate |

### 9.1. Architecture Tests Can Run Standalone

For example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Here `ShopApplication` is the root Spring Boot application class, to be replaced with your real class. This test checks dependency rules between modules and can fail **without loading a full Spring ApplicationContext at all**. Do not fix an `ApplicationModules.verify()` failure by adding `@MockBean` or profiles if the cause is a module referencing another module's internal package.

### 9.2. Event Tests Must Run After Context Initialization

```java
@Test
void publishesOrderPlaced(PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID productId = UUID.randomUUID();

    service.checkout(orderId, productId);

    assertThat(events.ofType(OrderPlaced.class)
            .matching(e -> orderId.equals(e.orderId())))
            .hasSize(1);
}
```

This is an **illustrative test body**, requiring the `service` bean, related class imports, `PublishedEvents`, and AssertJ. If the failure happens inside `hasSize(1)`, the context loaded successfully; at that point inspect event publishing logic, business conditions, and transactions, rather than going back to tweak component scanning vaguely.

### 9.3. Scenario Timeout Does Not Automatically Mean the Listener Is Wrong

An `@ApplicationModuleListener` or `@TransactionalEventListener(AFTER_COMMIT)` listener might not run because the source transaction rolled back. An asynchronous listener might also be outside the bootstrap scope or finish after the wait limit. When `Scenario` times out, verify **whether the event was published, whether the transaction committed, whether the listener is in the context, and whether the predicate matches** before concluding the listener implementation is broken.

## 10. How to Collect Useful Logs Without Information Overload

When permitted to run tests in the project, prioritize **one specific failing test** and keep its full stack trace intact in your report. The commands below are usage examples for later, **not results executed in this lesson**.

With Maven Wrapper:

```bash
./mvnw -Dtest=OrderCheckoutModuleTests test
```

With Gradle Wrapper:

```bash
./gradlew test --tests "com.example.shop.orders.OrderCheckoutModuleTests" --stacktrace
```

On Windows PowerShell, the wrappers are typically `.\mvnw.cmd` or `.\gradlew.bat`. Gradle's `--stacktrace` flag makes task logs more detailed, though the key error may still reside in the test report and the `Caused by` chain of the exception raised by Spring.

If Spring Boot auto-configuration is hard to explain, you can enable condition logging during a controlled diagnostic run (for example enabling debug for the test context) to inspect the **condition evaluation report**. The report shows which auto-configurations matched or did not match; it assists investigation rather than replacing reading bean names and root causes.

Information to include when reporting an error to teammates:

- Test class/method name and bootstrap annotation.
- Exception chain from `Failed to load ApplicationContext` down to the specific `Caused by`, not just the first line.
- Bean name, fully qualified type, and relevant properties.
- Test profile, bootstrap mode, and expected module dependencies.
- Recent changes to configuration, dependencies, module boundaries, or migrations.
- After fixing, the re-run results for that test and the full quality gate.

There is no need to paste thousands of lines of unrelated framework logs if a concise exception chain already captures the cause and context completely.

## 11. Quick Investigation Decision Tree

```mermaid
flowchart TD
    A["Test reports Failed to load ApplicationContext"] --> B["Find first failure + Caused by chain"]
    B --> C{"Specific exception?"}
    C -->|"NoSuchBeanDefinition"| D["Check type, scope, profile, @Bean, module dependencies"]
    C -->|"NoUniqueBeanDefinition"| E["Check @Qualifier / @Primary and candidates"]
    C -->|"BeanCurrentlyInCreation"| F["Analyze bean cycle and module boundaries"]
    C -->|"BeanCreation / IllegalArgument"| G["Read constructor, initializer, application code"]
    C -->|"SQLException / DataSource"| H["Check driver, URL, DB, migrations"]
    C -->|"Property placeholder"| I["Check profile and config sources"]
    C -->|"ClassNotFound"| J["Check dependencies/classpath/versions"]
    D --> K["Fix in the right scope"]
    E --> K
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["Re-run smallest test"]
    L --> M["Context green -> check assertions"]
```

In Spring Modulith, the extra question to ask upon seeing a missing bean is: "Does this bean belong to **the module under test**, a **public dependency of another module**, or a Spring Boot infrastructure bean?" Those three cases lead to different fixes.

## 12. Anti-Patterns When Fixing ApplicationContext Errors

### 12.1. Reading Only the First Line

`Failed to load ApplicationContext` does not tell you whether a bean is missing or a migration failed. You must read `Caused by` and the bean context.

### 12.2. Opening the Whole Context Just to Pass the Test

Changing every `@ApplicationModuleTest` to `@SpringBootTest` may make the bean appear, but it slows down tests, loads unnecessary infrastructure, and defeats the purpose of testing module boundaries. Only expand the scope when the contract being verified genuinely needs those modules.

### 12.3. Mocking Every Dependency, Including What Needs Verification

If a test aims to verify repository/DB wiring, mocking the repository stops the test from verifying persistence. Use test doubles for boundaries **outside the target scope**, not for the core outcome you need to prove.

### 12.4. Fixing by Ignoring the Error

Do not simply mark `@Disabled`, remove assertions, enable circular references, or allow bean overriding just to turn CI green without explaining the cause. Those changes can hide genuine architectural or configuration bugs.

### 12.5. Confusing a Secondary Error with the First Error

After a bootstrap failure, context cache/threshold or cleanup logs can dominate the end of the output. Find the **initial failure**; the final line is not necessarily the main cause.

### 12.6. Ignoring Test Packages and Profiles

Having the right implementation class but the wrong profile, qualifier, or package scan can still prevent a bean from being created. Check **bean registration conditions**, not just class contents.

## 13. Quality Gates in CI

The broader goal of **Spring Modulith Verification & Testing** is to prevent two complementary regressions: **broken architectural constraints** and **incorrect runtime behavior**. A stack trace is diagnostic information when a quality gate fails, not something to eliminate by relaxing tests.

A solid pipeline should include:

| Gate | Goal | When it fails, what to read first? |
| --- | --- | --- |
| `ApplicationModules.verify()` | Module boundaries and dependency rules | Violated module/dependency path |
| Small `@ApplicationModuleTest` | Module beans and business contracts | `Caused by`, test bootstrap scope |
| Event assertions | Correct event, payload, publish count | AssertJ diff, transaction, correlation ID |
| Database/integration test | JPA, migrations, commit, and side effects | DataSource/JPA/migration exceptions |
| Async/`AFTER_COMMIT` listener | Processing completion and post-commit outcome | Timeout, executor, rollback, bean registration |

For CI:

1. Preserve the raw stack trace in build log artifacts.
2. Separate fast module tests from the smaller set of integration tests requiring real infrastructure.
3. Use reproducible test configurations, avoiding unstable external service dependencies unless they are the target.
4. When changing module dependencies or component scanning, run architecture tests and affected module tests.
5. When a bootstrap test fails, fix the root cause and re-run to see whether any other assertion fails.

**Do not "fix" an architectural flaw by adding fake beans to production.** A stub is only a tool for testing a boundary, not proof that modules are properly separated. Always run `ApplicationModules.verify()` to govern the design.

## 14. Practice Exercises

Using the `OrderCheckoutService` and `OrderCheckoutModuleTests` example:

1. **Log reading:** from the stack trace in section 2, record the test class, the bean that failed to initialize, the constructor parameter, the missing type, and the corresponding module.
2. **Intentional error reproduction:** remove `@Import(AvailableStock.class)` from the `@ApplicationModuleTest`. Predict the exception type before looking at the log, then restore the configuration.
3. **Scope classification:** explain why `StockAvailability` already has source code yet still lacks a bean in the `orders` context under `STANDALONE` mode.
4. **Two fix strategies:** compare a test using a `StockAvailability` stub with a `DIRECT_DEPENDENCIES` integration test. Choose the right approach when the goal is `orders` events and when the goal is real integration with `inventory`.
5. **Wrong business branch:** change the stub to `productId -> false`. Predict whether the context will fail and where the `checkoutPublishesEvent` test will fail.
6. **Property:** suppose a new bean requires `payment.gateway.url`; describe the exception chain you might encounter and the test configuration sources to inspect.
7. **DB:** examine an `entityManagerFactory` stack trace accompanied by an SQL error. Contrast fixing the entity mapping with mocking the repository in a way that defeats DB testing.
8. **Context cache:** explain why `ApplicationContext failure threshold exceeded` is not the root cause and why you must find the first failing bootstrap attempt.
9. **CI:** write a diagnostic checklist to follow before opening a pull request to fix a failing test, including the original log, minimal change, test re-run, and architecture gate.

**Completion criteria:** the learner does not stop at `Failed to load ApplicationContext`; they identify the broken dependency/config and the minimal fix matching the test goal, while distinguishing bootstrap errors from assertion errors or timeouts.

## 15. Self-Check Questions

**Question 1.** A stack trace ends with `NoSuchBeanDefinitionException` for `inventory.StockAvailability`. Can we conclude the Java interface failed to compile?

**Answer:** No. This is an error indicating **no matching bean in the Spring context**; the class can still exist and compile normally. You need to check scanning, bootstrap mode, bean registration, and profiles.

**Question 2.** Why might an `@ApplicationModuleTest` in the `orders` module lack an implementation from `inventory`?

**Answer:** `STANDALONE` scope focuses on the module under test and does not bootstrap implementations from dependent modules by default. You can use a stub of the public interface or deliberately expand bootstrap when integration is needed.

**Question 3.** How does the line `Unsatisfied dependency expressed through constructor parameter 0` help?

**Answer:** It pinpoints the constructor parameter position that Spring could not satisfy. Combine it with the type in `NoSuchBeanDefinitionException` to locate the exact dependency.

**Question 4.** Why shouldn't you change all module tests to `@SpringBootTest` when encountering context failures?

**Answer:** Tests can lose isolation, become slow, load unnecessary infrastructure, and hide boundary design flaws. Only broaden the scope when the contract truly requires it.

**Question 5.** A `PublishedEvents` test reports the wrong event count without `Failed to load ApplicationContext`. Should you focus on fixing component scanning first?

**Answer:** Not necessarily. The context already loaded and the assertion failed; inspect whether the business logic publishes the event properly, along with transactions and filter conditions.

**Question 6.** Is `ApplicationContext failure threshold (1) exceeded` the root error?

**Answer:** No. This mechanism avoids retrying a context that already failed within the cache scope. Find the `Caused by` error from the first context load attempt.

**Question 7.** A `BeanCreationException` has a deeper cause of `Cannot load driver class`. Should you fix the service injecting the repository or the database dependency first?

**Answer:** Check the driver/classpath and DataSource configuration first. `BeanCreationException` is the wrapper; the driver error is the specific technical cause to resolve.

## Conclusion

When reading a **`Failed to load ApplicationContext`** stack trace, trace from the **bootstrapping test** to the **failing bean** and down to the **specific `Caused by`**, while checking module scope, profiles, properties, and infrastructure. In Spring Modulith, many `NoSuchBeanDefinitionException` errors in `@ApplicationModuleTest` result from an intentionally restricted scope rather than a broken service: stub public dependencies when testing a module independently, or deliberately expand bootstrap when integration is required. Only once the context starts up should you evaluate `PublishedEvents`, `Scenario`, and business assertions; run `ApplicationModules.verify()` separately to protect architectural boundaries. This triage approach fixes the right root cause, keeps tests stable, and makes CI quality gates genuinely valuable.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework Reference — Context Failure Threshold](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/failure-threshold.html)
- [Spring Framework Javadoc — NoSuchBeanDefinitionException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/NoSuchBeanDefinitionException.html)
- [Spring Framework Javadoc — UnsatisfiedDependencyException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/UnsatisfiedDependencyException.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
