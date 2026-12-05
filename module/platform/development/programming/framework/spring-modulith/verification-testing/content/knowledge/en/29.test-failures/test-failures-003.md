# NoSuchBeanDefinitionException Due to Overly Narrow Bootstrap

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, `NoSuchBeanDefinitionException` can occur when running `@ApplicationModuleTest` even though the same application starts normally with `@SpringBootTest`. A characteristic cause in modular applications is an **overly narrow bootstrap scope**: the test starts only the module under test, while a service in that module needs an implementation bean residing in a dependent module.

After this lesson, you will be able to:

- Explain why **a class existing on the classpath** does not mean **a bean exists in the ApplicationContext**.
- Read the `Failed to load ApplicationContext → UnsatisfiedDependencyException → NoSuchBeanDefinitionException` chain and pinpoint the missing dependency.
- Understand `@ApplicationModuleTest` modes: `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES`, along with their impact on component scanning and the test context.
- Choose between a **test double for a public API** and **bootstrapping real dependent modules** depending on the test objective.
- Write Spring Modulith tests illustrating both the `@TestConfiguration` fix and the `BootstrapMode.DIRECT_DEPENDENCIES` fix.
- Distinguish an overly narrow bootstrap failure from beans unregistered due to `@Profile`, `@Conditional`, missing `@Component`, qualifiers, classpath issues, or initialization failures.
- Combine `ApplicationModules.verify()`, `PublishedEvents`, database integration testing, and CI quality gates without sacrificing module boundary verification.

## 1. The Problem: Application Runs, Module Test Lacks a Bean

Suppose a Spring Boot application has two application modules:

- `orders`: receives order requests and publishes `OrderPlaced`.
- `inventory`: provides the public API `StockAvailability` to answer whether stock is available.

`OrderCheckoutService` in `orders` receives `StockAvailability` through its constructor. The implementation `DatabaseStockAvailability` resides in the internal package `inventory.internal`, registered as a Spring bean.

When running the full application, Spring can create beans in both modules:

```text
Full application ApplicationContext
  orders.OrderCheckoutService
    └─ inventory.StockAvailability (public interface)
         └─ inventory.internal.DatabaseStockAvailability (@Service)
```

However, an `@ApplicationModuleTest` for `orders` in `STANDALONE` mode focuses on bootstrapping the `orders` module. The `inventory` module **is not automatically started** just because `orders` has a Java type dependency on it.

```text
orders module test ApplicationContext (STANDALONE)
  orders.OrderCheckoutService       [Present]
    └─ requires StockAvailability    [No matching bean]

  inventory.internal.DatabaseStockAvailability
                                   [Outside bootstrap scope]
```

The result is usually an error when Spring creates `OrderCheckoutService`, before the `@Test` method executes.

> **“Overly narrow bootstrap” does not mean Spring Modulith is broken.** `STANDALONE` intentionally isolates the module to keep tests fast and make dependency APIs explicit. Choose the right way to supply the dependency rather than loading the entire application by default just to make the error vanish.

## 2. How Does a Class on the Classpath Differ from a Bean in the Context?

To understand `NoSuchBeanDefinitionException`, distinguish three layers.

| Layer | Question | Example |
| --- | --- | --- |
| **Classpath** | Can the JVM load the class/interface? | `com.example.shop.inventory.StockAvailability` compiles and can be imported |
| **Bean definition** | Did the Spring context register a matching bean? | Is `DatabaseStockAvailability`'s bean definition scanned/imported? |
| **Bean instance / injection** | Can Spring instantiate the bean and inject it into the service? | Did `OrderCheckoutService` receive a `StockAvailability`? |

In a narrow-bootstrap failure, the `StockAvailability` interface **is on the classpath**, yet its implementation is not registered in the current context. Therefore:

- There is not necessarily a `ClassNotFoundException`.
- There is not necessarily a compilation error.
- There may be a `NoSuchBeanDefinitionException` because there is no qualifying bean candidate.
- If, after widening module scope, the implementation is registered yet the database cannot connect, the error may turn into a `BeanCreationException` or datasource exception.

The failure is in the **test context's bean graph**, not proof that order logic or the `OrderPlaced` event is wrong.

## 3. Reading the Stack Trace to Recognize Bootstrap Failures

Here is an **abbreviated simulated stack trace** for `OrderCheckoutModuleTests`:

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

Reading the log in sequence:

1. **Test name:** `OrderCheckoutModuleTests` in package `orders`.
2. **Outer error:** `Failed to load ApplicationContext` indicates the context failed to initialize; no assertions ran.
3. **Bean that failed to instantiate:** `orderCheckoutService`.
4. **Injection point:** `constructor parameter 0` is the first dependency.
5. **Specific cause:** no bean candidate of type `com.example.shop.inventory.StockAvailability`.
6. **Hypothesis to verify:** the real implementation in the `inventory` module was not included in `orders`'s `STANDALONE` scope.

Do not draw conclusions from the `Failed to load ApplicationContext` line alone; read the `Caused by` chain and the **fully qualified type**. Nor should you see a missing interface and immediately add `@ComponentScan("com.example.shop")`, because doing so can defeat the purpose of a module test.

### 3.1. Read Exceptions Outside-In, Then Verify Inside-Out

```mermaid
flowchart TD
    A["Failed to load ApplicationContext"] --> B["UnsatisfiedDependencyException"]
    B --> C["Bean: orderCheckoutService"]
    C --> D["Constructor parameter 0"]
    D --> E["NoSuchBeanDefinitionException: StockAvailability"]
    E --> F{"Where is the implementation?"}
    F -->|"Inside orders"| G["Check @Component, @Bean, profile, qualifier"]
    F -->|"Module inventory"| H["Check BootstrapMode and dependency graph"]
    H --> I{"Test goal?"}
    I -->|"Contract of orders"| J["Test stub at public interface"]
    I -->|"Real orders + inventory"| K["DIRECT_DEPENDENCIES/integration test"]
```

**The deepest cause** is usually a good starting point, though not always the final conclusion. If `NoSuchBeanDefinitionException` occurs because `@Qualifier("primaryStock")` does not match a bean name, adding more modules might not solve it. Inspect the injection point and bean selection rules.

## 4. STANDALONE, DIRECT_DEPENDENCIES, and ALL_DEPENDENCIES

Spring Modulith's `@ApplicationModuleTest` starts the test context based on the module containing the test. Bootstrap modes define the allowed startup scope:

| Bootstrap mode | Meaning | Suitable when |
| --- | --- | --- |
| `STANDALONE` | Bootstraps only the module under test per Spring Modulith rules; external dependencies may need test doubles | Unit/module integration tests focused on a single module's API and behavior |
| `DIRECT_DEPENDENCIES` | Bootstraps the module under test plus **the modules it directly depends on** | Testing integration between the module and its direct dependencies |
| `ALL_DEPENDENCIES` | Bootstraps the module under test plus **required transitive dependency modules** | Test flows needing multiple layers of real dependencies |

`ALL_DEPENDENCIES` **does not mean all unrelated modules are started too**. It differs from a full-application `@SpringBootTest`. Depending on project structure, Spring Modulith also has dedicated settings for module detection, exposed APIs, and dependency constraints; therefore actual scope must be understood from the module graph, not just the mode name.

Declaration patterns:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
        mode = BootstrapMode.STANDALONE)
class OrdersAloneTests {
    // Only orders; provide test doubles if external APIs are needed.
}

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithInventoryTests {
    // Orders + direct dependency modules.
}

@ApplicationModuleTest(
        mode = BootstrapMode.ALL_DEPENDENCIES)
class OrdersWithTransitiveDependenciesTests {
    // Orders + direct/transitive dependency modules.
}
```

The classes above only illustrate annotations/modes, not three complete tests. You should not put them all in one source file with real test setup and assume all of them need to run in a project.

**No mode guarantees every required bean will be created.** If an implementation lacks `@Service`, is disabled by a profile, or needs an unconfigured DB, expanding bootstrap can still fail for another reason.

## 5. Complete Example: Missing StockAvailability in the orders Module

Assume Java 17+, Spring Boot, JUnit Jupiter, AssertJ, and Spring Modulith. `ShopApplication` with `@SpringBootApplication` resides in package `com.example.shop`, while `orders` and `inventory` are detected as two direct application modules under the root package.

Example directory layout:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderPlaced.java
│   └── OrderCheckoutService.java
└── inventory/
    ├── StockAvailability.java
    └── internal/
        └── InMemoryStockAvailability.java

src/test/java/com/example/shop/orders/
├── OrderCheckoutBrokenTests.java
├── OrderCheckoutModuleTests.java
└── OrderInventoryIntegrationTests.java
```

Add `spring-modulith-starter-test` in test scope via Maven dependency; use a Spring Boot–compatible BOM to manage the version:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 5.1. Public Interface of the inventory Module

File `src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

import java.util.UUID;

public interface StockAvailability {

    boolean isAvailable(UUID productId);
}
```

The interface is placed in the **root package of the `inventory` module** to represent the API that `orders` may use. If placed in a subpackage, a real application might need a **named interface** or exposed API conforming to module rules.

### 5.2. Real Bean Inside the inventory Module

File `src/main/java/com/example/shop/inventory/internal/InMemoryStockAvailability.java`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class InMemoryStockAvailability
        implements StockAvailability {

    @Override
    public boolean isAvailable(UUID productId) {
        // Demo: stock is always sufficient. Production would use a repository.
        return true;
    }
}
```

In the full application, this `@Service` is an injectable bean for `StockAvailability`. However, since it belongs to the **inventory module**, we **do not assume** it is present in an `orders` module test under `STANDALONE`.

Do not move this implementation class into `orders` just to make a test pass: that mixes inventory responsibilities into the orders module, weakening modularity.

### 5.3. Service of the orders Module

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
import java.util.Objects;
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
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(productId, "productId");

        if (!stock.isAvailable(productId)) {
            throw new IllegalStateException("Out of stock");
        }

        publisher.publishEvent(new OrderPlaced(
                orderId, productId));
    }
}
```

When Spring creates `OrderCheckoutService`, it needs a `StockAvailability` bean before `checkout(…)` is ever called. If the bean does not exist, a **bootstrap failure** occurs; `PublishedEvents` never gets a chance to record `OrderPlaced`.

### 5.4. Test Failing Due to Overly Narrow Bootstrap

Demo file `src/test/java/com/example/shop/orders/OrderCheckoutBrokenTests.java`:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class OrderCheckoutBrokenTests {

    @Autowired
    OrderCheckoutService service;

    @Test
    void shouldPlaceOrder() {
        // If StockAvailability is missing, the test never reaches this line.
    }
}
```

**Expected error:** without a `StockAvailability` bean, `OrderCheckoutService` instantiation fails and Spring Test reports `Failed to load ApplicationContext`. This test is **intentionally broken** to reproduce the issue; do not keep it in the CI suite after completing the exercise.

Note: exact exception names and messages may vary slightly by Spring Boot/Spring Framework version. The constant diagnostic signal is that **a dependency required for injection has no candidate in the context**.

## 6. Fix A: Test Double for Cross-Module Dependency

If the goal is to test the **business contract of the orders module** — publish `OrderPlaced` when in stock, do not publish when out of stock — we do not need to boot the real `inventory` module implementation. Provide a stub bean for the public `StockAvailability` interface in the test context.

### 6.1. Module Test with @TestConfiguration and @Import

File `src/test/java/com/example/shop/orders/OrderCheckoutModuleTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderCheckoutModuleTests.TestStockConfiguration.class)
class OrderCheckoutModuleTests {

    @Autowired
    OrderCheckoutService service;

    @Autowired
    StubStockAvailability stock;

    @AfterEach
    void resetStock() {
        stock.setAvailable(true);
    }

    @Test
    void publishesOrderPlacedWhenStockIsAvailable(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();

        stock.setAvailable(true);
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

    @Test
    void doesNotPublishWhenOutOfStock(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();

        stock.setAvailable(false);

        assertThatThrownBy(() ->
                service.checkout(orderId, productId))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("Out of stock");

        assertThat(events.ofType(OrderPlaced.class)
                .matching(event ->
                        orderId.equals(event.orderId())))
                .isEmpty();
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestStockConfiguration {

        @Bean
        StubStockAvailability stockAvailabilityStub() {
            return new StubStockAvailability();
        }
    }

    static class StubStockAvailability
            implements StockAvailability {

        private final AtomicBoolean available =
                new AtomicBoolean(true);

        void setAvailable(boolean value) {
            available.set(value);
        }

        @Override
        public boolean isAvailable(UUID productId) {
            return available.get();
        }
    }
}
```

**Why does this solve the right problem?**

1. `@ApplicationModuleTest` still bootstraps only the `orders` module.
2. `@Import(TestStockConfiguration.class)` registers a test bean in the context.
3. `StubStockAvailability` implements the public `StockAvailability` interface, giving Spring a candidate to inject into `OrderCheckoutService`.
4. The test controls the external dependency's outcome per scenario; `PublishedEvents` verifies that `orders`'s own service published the proper event.

Both tests verify the **behavior contract** of `orders`, without claiming production inventory code works. Using the public interface rather than accessing `inventory.internal` keeps Spring Modulith boundaries clear.

### 6.2. Why Use a Stub Instead of Mocking the Entire Service?

If you mock `OrderCheckoutService`, you no longer verify its `checkout(…)` branches or its `ApplicationEventPublisher` calls. Stubbing a **dependency outside the test scope** makes sense; mocking **the very subject under test** produces tests that do not reflect production behavior.

Different Spring Framework/Spring Boot versions provide test bean overrides via `@MockitoBean` or `@MockBean`. Mocking mechanisms can also replace stubs when appropriate for your project's version. However, the `@TestConfiguration` example here does not rely on a mocking API and clearly shows **a bean provided for the exact interface**, with no production code changes required.

### 6.3. Be Careful with the Test Context Cache

Spring Test can cache contexts and reuse beans across test methods. `StubStockAvailability` in the example holds state, so tests call `setAvailable(true/false)` before acting and reset in `@AfterEach`.

If the suite runs tests in parallel within the same context, a shared mutable stub can cause tests to interfere with each other. In that case, use more isolated fixtures, stateless stubs, dedicated test configurations, or restrict parallel execution on stateful shared beans.

Do not treat context caching as a framework bug; it is an optimization. Tests must manage their own shared state.

## 7. Fix B: Bootstrapping the Real inventory Module

If the test goal is that **orders uses inventory's actual implementation** — for instance to verify real wiring, repositories, or transactions — a stub is not enough. You can choose a wider mode:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderInventoryIntegrationTests {

    @Autowired
    OrderCheckoutService service;

    @Test
    void publishesWhenRealInventoryBeanSaysAvailable(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();

        service.checkout(orderId, productId);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(event ->
                        orderId.equals(event.orderId())))
                .hasSize(1);
    }
}
```

In the sample layout, `orders` has a direct dependency on `inventory`'s public API. `DIRECT_DEPENDENCIES` mode allows the test to bootstrap matching dependency modules, so the `InMemoryStockAvailability` bean in `inventory.internal` can be created and injected into `orders`.

This is a **module integration test**, no longer isolating `orders` like option A. If `inventory`'s real implementation accesses JPA, a datasource, migrations, or Testcontainers, the test must provide the corresponding infrastructure. A new DB context failure does not prove `DIRECT_DEPENDENCIES` is wrong; it simply shows the scope widened and proper integration configuration is needed.

### 7.1. When to Choose ALL_DEPENDENCIES?

Suppose `orders` depends on `inventory`, and `inventory` depends on `catalog` via a valid API. If an integration test needs the full chain of modules, `ALL_DEPENDENCIES` may be appropriate:

```java
@ApplicationModuleTest(
        mode = BootstrapMode.ALL_DEPENDENCIES)
class OrderWithInventoryAndCatalogTests {
    // Bootstraps appropriate transitive dependency modules.
}
```

The snippet above illustrates the annotation, not a complete test. Do not pick `ALL_DEPENDENCIES` out of habit if a public port stub is all you need. Wider scope increases startup time, fixture data demands, and infrastructure noise.

### 7.2. Comparing the Two Options

| Criterion | Stub + STANDALONE | DIRECT_DEPENDENCIES |
| --- | --- | --- |
| Goal | Isolated contract of `orders` | Integration of `orders` with dependent modules |
| `StockAvailability` | Fake bean in test | Real implementation bean of `inventory` |
| Speed / isolation | Usually fast, easy to control | May be slower, more infrastructure |
| Catches bugs in inventory | No | Possible, if the test exercises real code |
| Database and migrations | Not required for the example | May be required by the implementation |
| Verifies public dependency | Can use public API | Can use public API |
| Guarantees whole app works | No | No: only the selected bootstrap module scope |

**Suite design recommendation:** maintain many small module tests using stubs at boundaries alongside targeted integration tests running real implementations on critical flows. Combine with architecture tests and database tests where the contract genuinely requires durability.

## 8. Checklist to Confirm It Really Is “Overly Narrow Bootstrap”

Not every `NoSuchBeanDefinitionException` is caused by `STANDALONE`. Before widening mode or adding stubs, ask yourself:

1. **Which type does the exception request?** Read the fully qualified type from `NoSuchBeanDefinitionException`.
2. **Where is the injection point?** Bean name/constructor parameter from `UnsatisfiedDependencyException`.
3. **Which module owns this type?** Do not guess from the simple name when the package provides clear evidence.
4. **Is there a real Spring implementation bean?** Check `@Service`, `@Component`, or `@Bean` annotations in the described design.
5. **Is that bean bootstrapped?** Check `@ApplicationModuleTest`, bootstrap mode, and the module dependency graph.
6. **Was the bean excluded by a condition?** `@Profile`, `@ConditionalOnProperty`, qualifiers, or test configuration can omit a bean.
7. **Can the implementation instantiate once loaded?** A bean can be registered yet fail initialization due to DB/config.
8. **What is the test proving?** One module's contract or real integration across a boundary?

Only when the issue is at **item 5** and the goal at **item 8** is clear should you pick a stub or change the bootstrap mode. This prevents fixing the wrong cause.

## 9. Errors That Look Similar but Are Not Narrow Bootstrap

| Symptom / exception | Common meaning | Correct line of action |
| --- | --- | --- |
| `NoSuchBeanDefinitionException`, implementation in another module | Bootstrap may be missing a dependent module | Public stub or integration mode |
| `NoSuchBeanDefinitionException`, implementation in the **same module** | Component not scanned/registered or excluded by condition | Check `@Service`, `@Bean`, `@Import`, profile |
| `NoSuchBeanDefinitionException` with `@Qualifier("primaryStock")` | Bean may exist with a different qualifier/name | Check injection point and candidate qualifiers |
| `NoUniqueBeanDefinitionException` | Multiple candidates of the same type | Choose `@Primary`, `@Qualifier`, or redesign |
| `BeanDefinitionOverrideException` | Two definitions compete for the same bean name | Rename/remove duplicate definition; do not widen bootstrap blindly |
| `BeanCreationException` | Bean definition exists, but instantiation fails | Read `Caused by` for constructor, property, DB |
| `ClassNotFoundException` / `NoClassDefFoundError` | Class missing from runtime classpath or unloadable | Check build dependencies/versions |
| `Not a managed type` | Entity not managed by JPA in the context | Check `@Entity` and JPA scan scope |
| `Cannot load driver class` / `Connection refused` | Datasource missing driver or DB unreachable | Configure test database/infrastructure |
| `ApplicationModules.verify()` failure | Module structure/API/dependency cycle violation | Fix architectural dependency graph |

### 9.1. @Profile or @Conditional Making Beans Disappear

Suppose `inventory` has:

```java
@Profile("prod")
@Service
class DatabaseStockAvailability
        implements StockAvailability {
    // ...
}
```

If the test uses the `test` profile, this bean **is not registered even when bootstrapping inventory**. Enabling `DIRECT_DEPENDENCIES` is not enough; you must configure a bean suitable for the test profile or a dedicated test implementation.

For `@ConditionalOnProperty`, verify whether the condition and property are supplied. When seeing `NoSuchBeanDefinitionException`, do not assume missing package scanning; inspect **bean creation conditions** as well.

### 9.2. Unsatisfied Qualifier

For example, a consumer requests:

```java
public OrderCheckoutService(
        @Qualifier("primaryStock") StockAvailability stock,
        ApplicationEventPublisher publisher) {
    this.stock = stock;
    this.publisher = publisher;
}
```

This illustrative constructor requires importing `org.springframework.beans.factory.annotation.Qualifier`. If a `StockAvailability` bean exists **without a matching qualifier/name**, Spring can still report no candidate for this injection point. Adding a stub by type without the right qualifier will not solve the error.

Key point: **having a bean of the same type** does not mean **having a bean matching the injection point**.

### 9.3. Dependency Cycles Between Modules

If a design requires:

```text
orders → inventory → orders
```

then widening bootstrap can lead to circular bean dependencies or module architecture violations. Do not enable `spring.main.allow-circular-references=true` as a default fix. Revisit boundaries, public APIs, domain events, and dependency rules. `ApplicationModules.verify()` helps detect invalid module relationships.

## 10. Why Not Fix Everything with @SpringBootTest?

Switching `@ApplicationModuleTest` to `@SpringBootTest` may make the `inventory` bean appear because the test loads more broadly. However, that can introduce three problems:

1. **Loss of focus:** an `orders` contract test must start many unrelated beans.
2. **Hidden boundary flaws:** a module test that should explicitly declare a public dependency silently uses another module's implementation.
3. **Pulling infrastructure into tests:** JPA, migrations, brokers, or gateways from other modules can make tests slow/flaky.

`@SpringBootTest` is completely reasonable for an **intentional end-to-end integration test**. It is just not an automatic fix for every `NoSuchBeanDefinitionException`.

Similarly, adding `@ComponentScan("com.example.shop")` to scan the entire application into a module test breaks isolation; only widen scanning when it genuinely belongs to the test's bootstrap design.

## 11. Reading Logs When Context Caching Hides the First Error

Spring Test has an **ApplicationContext cache**. In Spring Framework versions supporting a context failure threshold, once a context configuration fails, later tests sharing the same cache key may emit:

```text
ApplicationContext failure threshold (1) exceeded:
skipping repeated attempt to load context
```

This is usually **not the root cause**. It says the framework is skipping retries for a configuration that already failed.

Workflow:

1. Locate the **first occurrence** of `Failed to load ApplicationContext` for that context in the build log.
2. Read the entire `Caused by` chain of that first occurrence, especially the missing bean type.
3. Identify the bootstrap mode, test module, active profiles, and `@Import`.
4. Fix the true cause and re-run the smallest test.

Do not raise the threshold just to keep the build running longer; it will not create the missing bean.

## 12. Valid Module Dependencies Do Not Automatically Create Beans

`ApplicationModules.verify()` verifies the dependency graph and architectural boundaries across application modules. For example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative root Spring Boot application class; substitute your real class. If `orders` only references `inventory.StockAvailability` as a public API, the dependency may be **architecturally valid**. However, `ApplicationModules.verify()` passing **does not guarantee** that a `STANDALONE` Spring test context has a bean implementing that interface.

The two checks answer different questions:

| Check | Question answered |
| --- | --- |
| `ApplicationModules.verify()` | Do cross-module dependencies and API access follow the rules? |
| `@ApplicationModuleTest` `STANDALONE` with stub | Does `orders` fulfill its contract when the dependency satisfies the public API? |
| `@ApplicationModuleTest` `DIRECT_DEPENDENCIES` | Do `orders` beans and direct dependency beans integrate properly? |
| `PublishedEvents` | Does the publisher emit events of the right type, payload, and count? |
| `Scenario` and listener tests | Do async/post-commit consumers produce the expected result? |
| Repository integration tests | Are data side effects persisted and committed properly? |

Therefore, quality gates must combine **architecture**, **bootstrap/wiring**, **event behavior**, and **database/integration** checks when course objectives require them.

## 13. Debugging Workflow Template Locally and in CI

When an `@ApplicationModuleTest` fails, take small steps:

### Step 1 — Collect the stack trace of the first failing test

Record the test class/method name, `Caused by` chain, and missing fully qualified type. Do not copy only the `Failed to load ApplicationContext` line.

### Step 2 — Formulate a concrete hypothesis

For example: "`OrderCheckoutService` in `orders` injects `StockAvailability` from `inventory`, yet `STANDALONE` does not bootstrap `inventory`, so there is no bean candidate."

A good hypothesis **can be falsified**: if inspection reveals the implementation actually belongs to `orders`, return to scanning/profiles rather than pursuing module dependencies.

### Step 3 — Clarify the test goal

Pick one of two:

- **Module contract:** only test `orders`'s behavior against the public port; supply a stub.
- **Dependency integration:** need `inventory`'s real implementation; use `DIRECT_DEPENDENCIES` if the direct dependency is valid.

### Step 4 — Make the minimal change

Do not change multiple things at once: changing bootstrap mode, enabling app-wide component scan, adding mocks, and switching profiles together makes it hard to know which change actually fixed the error.

### Step 5 — Re-run the exact test

When test execution is part of the QA workflow, you can run:

```bash
./mvnw -Dtest=OrderCheckoutModuleTests test
```

Or:

```bash
./gradlew test --tests "com.example.shop.orders.OrderCheckoutModuleTests" --stacktrace
```

These are **illustrative commands**, not results executed for this lesson. If the context starts successfully yet `PublishedEvents` assertions fail, that is a **post-bootstrap behavioral failure** to inspect separately: `checkout` branches, `orderId` matching, publish counts, and payload.

### Step 6 — Re-run related quality gates

Run `ApplicationModules.verify()` to prevent boundary violations introduced by your fix. If you changed bootstrap mode or added real implementations, also run integration tests with appropriate datasource/transaction setup.

### Step 7 — Document root cause and prevention

A good pull request note should include:

```text
Failure: NoSuchBeanDefinitionException for inventory.StockAvailability
Test: orders.OrderCheckoutModuleTests
Mode: STANDALONE
Root cause: inventory implementation outside module test bootstrap
Fix: import test stub for public StockAvailability interface
Validation: module test passes; architecture verification passes
Integration coverage: separate DIRECT_DEPENDENCIES test
```

The "passes" line above is a **template note after actually re-running successfully**; never write it without having run the tests.

## 14. Anti-Patterns and Why to Avoid Them

| Anti-pattern | Consequence | Solution |
| --- | --- | --- |
| Reading only `Failed to load ApplicationContext` | Cannot tell which dependency is missing | Read `Caused by` and injection point |
| Adding app-wide `@ComponentScan` | Masks bootstrap scope, loads too many beans | Stub public port or choose the right mode |
| Turning every module test into `@SpringBootTest` | Heavy tests, loss of isolation | Keep module tests small, separate integration tests |
| Moving `inventory.internal` into `orders` to turn tests green | Breaks ownership and architecture | Use public API and proper bootstrap |
| Mocking `OrderCheckoutService` in its own test | Fails to verify checkout logic | Mock/stub external dependencies |
| Enabling production profile to surface beans | May connect to real external services | Configure dedicated test beans/profiles |
| Enabling circular references to hide cycles | Preserves cyclic design flaws | Fix dependency graph, verify architecture |
| Fixing with `@Primary` when a bean is missing | Does not create the missing candidate | Register a stub or bootstrap real bean |
| Only asserting source events when context fails | Assertions never ran | Fix wiring first, then verify events |
| Ignoring database failures after widening mode | Integration test still lacks infrastructure | Configure DB/test infrastructure purposefully |

## 15. Practice Exercises

Using `OrderCheckoutService`, `StockAvailability`, and the example tests in sections 5–7:

1. **Reproduce the error:** run (in a practice environment) `OrderCheckoutBrokenTests` in `STANDALONE` without a stub. Record the failing bean name, required injection type, and `Caused by` layer.
2. **Read the log:** locate `UnsatisfiedDependencyException`, `constructor parameter 0`, and `NoSuchBeanDefinitionException`. Distinguish a class on the classpath from a bean in the context.
3. **Fix with a stub:** add `@TestConfiguration` containing a `StockAvailability` bean. Verify `OrderPlaced` is published exactly once when in stock.
4. **Rejection branch:** change the stub to return `false`; verify the service throws `IllegalStateException` and publishes no `OrderPlaced` for the order.
5. **Fix with mode:** remove the stub and use `DIRECT_DEPENDENCIES`. Explain why `inventory`'s implementation is bootstrapped when the dependency graph is valid.
6. **Transitive mode:** add a valid `inventory → catalog` dependency and use `ALL_DEPENDENCIES`. Compare the scope against `STANDALONE` and `DIRECT_DEPENDENCIES`.
7. **A different failure:** add `@Profile("prod")` to the inventory implementation. Explain why widening bootstrap is not enough if the test runs under a different profile.
8. **Qualifier:** add a qualifier to the constructor and provide a stub with the wrong qualifier. Diagnose the difference between a bean existing and a bean matching the injection point.
9. **Database:** replace the dummy implementation with a JPA repository requiring a datasource. Distinguish missing-bean errors due to mode from driver/schema errors after widening scope.
10. **Architecture gate:** use `ApplicationModules.of(ShopApplication.class).verify()` (following the illustrated `ApplicationModules.of(...)` usage) to verify `orders → inventory` respects the public API and does not access `inventory.internal`.

**Completion criteria:** the learner identifies *which bean is missing and why bootstrap is narrow*, selects either a stub or an integration mode according to the contract, never breaks module boundaries to make tests pass, and distinguishes context failures from event assertion failures.

## 16. Self-Check Questions

**Question 1.** `StockAvailability` has source code and Java imports compile. Why can `@ApplicationModuleTest` still throw `NoSuchBeanDefinitionException`?

**Answer:** A class/interface on the classpath is different from a bean candidate in `ApplicationContext`. The implementation belonging to the `inventory` module may not be bootstrapped in an `orders` test running in `STANDALONE` mode.

**Question 2.** When seeing `UnsatisfiedDependencyException` for `orderCheckoutService` at constructor parameter 0, what should you do next?

**Answer:** Inspect the fully qualified type needed for injection in the `Caused by` chain, identify which module owns the implementation, and check bean registration conditions. Do not edit event logic while the context is not running.

**Question 3.** If a test only checks `OrderPlaced` in the `orders` module, should you choose a stub or `DIRECT_DEPENDENCIES`?

**Answer:** A stub of public `StockAvailability` is usually better for isolating the module and controlling business branches. Separate integration tests verify the real implementation.

**Question 4.** Does `DIRECT_DEPENDENCIES` automatically fix an implementation missing `@Service` or excluded by `@Profile`?

**Answer:** No. The mode determines module scope; it does not auto-generate beans or bypass registration conditions.

**Question 5.** Is `ALL_DEPENDENCIES` the same as a full-application `@SpringBootTest`?

**Answer:** No. `ALL_DEPENDENCIES` opens the modules that the module under test depends on directly and transitively, which does not mean every independent module in the application.

**Question 6.** Does `ApplicationModules.verify()` passing guarantee `@ApplicationModuleTest` will find all beans?

**Answer:** No. Verification protects module dependency structure; bean availability still depends on bootstrap scope, Spring configuration, profiles, and infrastructure.

**Question 7.** After switching to `DIRECT_DEPENDENCIES`, the error changes to `Cannot load driver class`. Is it still a `NoSuchBeanDefinitionException` from narrow bootstrap?

**Answer:** Not necessarily. The dependent module was brought into the context, yet that bean needs a JDBC driver or unconfigured database; diagnose the datasource error separately.

**Question 8.** Why shouldn't you enable `@ComponentScan("com.example.shop")` in every module test?

**Answer:** It can pull the entire application into the context, mask cross-module dependencies, make tests heavy, and reduce the boundary-checking value of `@ApplicationModuleTest`.

## Conclusion

`NoSuchBeanDefinitionException` in `@ApplicationModuleTest` is sometimes a sign of **overly narrow bootstrap**, not a missing Java class or broken Spring Modulith. Read `Caused by` to pinpoint the injection point and type, then compare the module holding the implementation bean against `STANDALONE` scope. If the test only needs the contract of the module under test, supply a **test double via the public interface**; if testing real integration, use `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` per the dependency graph. Do not open app-wide scanning or move implementations across ownership boundaries just to silence the error. Combine `ApplicationModules.verify()` with `PublishedEvents`, database tests, and CI quality gates to both preserve architecture and catch behavioral regressions.

## References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith API — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith API — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Framework Javadoc — NoSuchBeanDefinitionException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/NoSuchBeanDefinitionException.html)
- [Spring Framework Javadoc — UnsatisfiedDependencyException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/UnsatisfiedDependencyException.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
