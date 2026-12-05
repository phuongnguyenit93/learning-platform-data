# `@Import` in Module Tests

## 1. The Problem to Solve

When using `@ApplicationModuleTest` in Spring Modulith, we often want to start the application slice belonging to a specific module—such as `orders`—to test module logic without depending on the entire system. However, a service in `orders` might require `PaymentGateway`, published by the `payments` module. In the default bootstrap mode, the real implementation from `payments` is not automatically included in the context. Without a substitute bean, Spring cannot instantiate the service under test.

Spring Framework's `@Import` lets you **explicitly bring one or more designated configuration components into the test's `ApplicationContext`**. Used properly, it establishes a well-defined test boundary: retaining the target module's business beans, supplying fakes or infrastructure configuration as needed, and observing outcomes. Used indiscriminately, `@Import` can pull in many beans from outside the module, undermining the isolation `@ApplicationModuleTest` provides.

In the `SPRING_MODULITH_VERIFICATION_TESTING` learning module, this technique ties into three tasks: practicing module tests, verifying architectural dependencies with `ApplicationModules`, and designing CI quality gates to catch boundary, event, data, and integration failures.

After this lesson, you should understand what `@Import` loads, where to place it, how it interacts with `BootstrapMode`, and when to choose a fake, a mock, or a real dependency.

## 2. What Does `@Import` Do in Spring?

`@Import` belongs to the `org.springframework.context.annotation` package. This annotation lets a configuration or component class directly import specified configuration/bean types.

Simple example:

```java
import org.springframework.context.annotation.Import;

@Import(ExampleTestConfiguration.class)
class ExampleTest {
}
```

When Spring processes the test configuration, it can register the beans declared in `ExampleTestConfiguration` into the same `ApplicationContext` of the test. `@Import` accepts multiple classes:

```java
@Import({
    FixedClockTestConfiguration.class,
    FakePaymentTestConfiguration.class
})
class ExampleTest {
}
```

It is not limited to `@Configuration`: at the Spring Framework level, `@Import` also supports importing regular classes as beans, `ImportSelector`, and `ImportBeanDefinitionRegistrar`. In module tests, the clearest and least surprising option is **importing a small `@TestConfiguration` class dedicated to providing the required test beans**.

Distinguish the following mechanisms:

| Mechanism | What does it decide? | Example |
| --- | --- | --- |
| `@ApplicationModuleTest` | Creates a Spring Boot test context based on the module containing the test | Test located in the `orders` package |
| `BootstrapMode` | Which application modules are selected for bootstrapping | `STANDALONE`, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES` |
| `@Import` | Which configurations/beans are explicitly added to the context | `@Import(FakePaymentsConfiguration.class)` |
| `@MockitoBean` | Which bean is replaced by or created as a Mockito mock in the test context, per Spring Test version | Mocking the `PaymentGateway` API |
| `ApplicationModules.verify()` | Whether inter-module dependency relationships follow architectural rules | Blocking calls into another module's internal package |

**Key point:** `@Import` adds configuration for Spring Test; it does not change `BootstrapMode` by itself or turn an imported module into an architecturally valid dependency.

## 3. Sample Scenario: `orders` Needs an API from `payments`

Consider an e-commerce application with the root package `com.example.shop`:

```text
src/main/java/com/example/shop/
├── ShopApplication.java            // @SpringBootApplication
├── orders/
│   └── OrderService.java           // @Service
├── payments/
│   ├── PaymentGateway.java         // public API of payments
│   └── RemotePaymentGateway.java   // real implementation
└── notifications/
    └── OrderPlacedListener.java    // handles order events

src/test/java/com/example/shop/
├── orders/
│   └── OrdersModuleTest.java
└── testsupport/
    └── FakePaymentsConfiguration.java
```

With the module model derived from direct sub-packages of the application package, `orders`, `payments`, and `notifications` are application modules. Suppose `orders` uses `payments`'s public API while `notifications` is not a dependency of `orders`.

```mermaid
flowchart LR
    O[orders] -->|PaymentGateway API| P[payments]
    N[notifications] -.->|handles OrderPlaced event| O
```

`PaymentGateway` is the contract published by `payments`:

```java
package com.example.shop.payments;

public interface PaymentGateway {
    boolean authorize(String orderId, long amountInCents);
}
```

The real service in the `orders` module:

```java
package com.example.shop.orders;

import com.example.shop.payments.PaymentGateway;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final PaymentGateway paymentGateway;

    OrderService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    String place(String orderId, long amountInCents) {
        if (!paymentGateway.authorize(orderId, amountInCents)) {
            throw new IllegalArgumentException(
                "Payment refused for " + orderId);
        }
        return "PLACED:" + orderId;
    }
}
```

Suppose `RemotePaymentGateway` is a `@Service` bean located in the `payments` module. In an `orders` test using the default `@ApplicationModuleTest`, business beans of `payments` are not selected for bootstrapping under the `STANDALONE` scope. Without a test-supplied `PaymentGateway` bean, creating `OrderService` typically fails with `UnsatisfiedDependencyException` before `@Test` runs.

We can keep `STANDALONE` and use `@Import` to supply a fake right at the API boundary.

## 4. Complete Example: Importing a `@TestConfiguration` to Test a Module

First, create a test-specific configuration in `src/test/java`:

```java
// src/test/java/com/example/shop/testsupport/FakePaymentsConfiguration.java
package com.example.shop.testsupport;

import com.example.shop.payments.PaymentGateway;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class FakePaymentsConfiguration {

    @Bean
    PaymentGateway paymentGateway() {
        return (orderId, amountInCents) ->
            orderId.startsWith("OK-") && amountInCents > 0;
    }
}
```

This configuration creates a single fake `PaymentGateway` bean without touching the network or database. It approves transactions whose order ID starts with `OK-` and whose amount is positive.

Next, import the configuration on the module test class:

```java
// src/test/java/com/example/shop/orders/OrdersModuleTest.java
package com.example.shop.orders;

import com.example.shop.testsupport.FakePaymentsConfiguration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
@Import(FakePaymentsConfiguration.class)
class OrdersModuleTest {

    @Autowired
    OrderService orders;

    @Test
    void acceptsOrderWhenPaymentIsAuthorized() {
        assertThat(orders.place("OK-123", 2_000))
            .isEqualTo("PLACED:OK-123");
    }

    @Test
    void rejectsOrderWhenPaymentIsDenied() {
        assertThatThrownBy(() -> orders.place("FAIL-123", 2_000))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("FAIL-123");
    }
}
```

How this test works:

1. Spring Modulith identifies `orders` as the target module from the package containing `OrdersModuleTest`.
2. `@ApplicationModuleTest` picks `STANDALONE` because no other `mode` is specified.
3. `@Import(FakePaymentsConfiguration.class)` brings the fake configuration into the same test context.
4. The `@Bean` method creates a `PaymentGateway` sufficient to satisfy `OrderService`'s constructor.
5. The two tests verify order acceptance/rejection behavior using the real `OrderService`.

`OrderService` is a real bean from the `orders` module; `PaymentGateway` is a fake supplied by the test. Consequently, this test **does not prove** that the real `RemotePaymentGateway` or an external payment system works. Keep this distinction explicit when naming tests and designing test quality.

### Context Structure Illustration

```mermaid
flowchart TB
    T[OrdersModuleTest] --> M[@ApplicationModuleTest: orders]
    T --> I[@Import FakePaymentsConfiguration]
    M --> C[Test ApplicationContext]
    I --> C
    C --> S[Real OrderService]
    C --> F[Fake PaymentGateway]
    S -->|constructor injection| F
```

Both the business bean and the fake bean live inside **one** test context. `@Import` does not create a separate child container.

## 5. Where to Put `@Import`? Nested vs. Top-Level

When configuration is used by only a single test class, you can define a **`static` nested `@TestConfiguration`** directly inside the test class:

```java
package com.example.shop.orders;

import com.example.shop.payments.PaymentGateway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersWithLocalFakeTest {

    @Autowired
    OrderService orders;

    @Test
    void authorizesOrder() {
        assertThat(orders.place("OK-NESTED", 10))
            .isEqualTo("PLACED:OK-NESTED");
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class LocalPaymentsConfiguration {

        @Bean
        PaymentGateway paymentGateway() {
            return (orderId, amountInCents) ->
                orderId.startsWith("OK-") && amountInCents > 0;
        }
    }
}
```

Spring Boot test typically detects a `static nested @TestConfiguration` class and adds it to the test's configuration, so this case **does not require an extra `@Import` just to load the nested configuration**.

Conversely, `FakePaymentsConfiguration` is a top-level class in `src/test/java/com/example/shop/testsupport`. Spring Boot typically excludes top-level `@TestConfiguration` classes from ordinary component scanning. If a test wants to use it, an explicit import mechanism such as `@Import` is needed.

| Declaration location | Typical loading mechanism | When to choose |
| --- | --- | --- |
| `static nested @TestConfiguration` in test class | Auto-detected by Spring Boot test | Small fake/fixture serving only one class |
| Top-level `@TestConfiguration` alongside test | `@Import` | Separating a lengthy configuration from test code |
| Top-level `@TestConfiguration` in `testsupport` | `@Import` on each test that uses it | Multiple test classes sharing a stateless fake |
| `@Configuration` in `src/main/java` | Production bootstrap/configuration mechanism | Beans for real runtime operation, not test fakes |

**Placing a class in the same package or in `src/test/java` is not enough for it to become a bean.** There must be a corresponding discovery or import mechanism. For top-level test configurations, `@Import` most clearly expresses which configuration is being used.

A shared test configuration should favor beans that **do not hold mutable state**. Spring Test can cache the `ApplicationContext` across tests with compatible configurations; a stateful singleton fake that is never reset can make test outcomes depend on execution order.

## 6. How Does Directly `@Import`-ing a Plain Class Differ from Importing a Configuration?

`@Import` is not restricted to `@Configuration` classes. Spring Framework can register an imported plain class as a bean. For example, a concrete fake placed in test sources:

```java
// src/test/java/com/example/shop/testsupport/FixedPaymentGateway.java
package com.example.shop.testsupport;

import com.example.shop.payments.PaymentGateway;

public class FixedPaymentGateway implements PaymentGateway {

    @Override
    public boolean authorize(String orderId, long amountInCents) {
        return true;
    }
}
```

The test can declare:

```java
import com.example.shop.testsupport.FixedPaymentGateway;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(FixedPaymentGateway.class)
class OrdersAlwaysAuthorizedTest {
    // Spring can register FixedPaymentGateway as a bean.
}
```

However, this is usually less explicit than `@TestConfiguration` when multiple beans, custom bean names, or conditional configuration are needed. A test configuration class lets reviewers immediately see which `@Bean` is provided and why. When using direct class imports, you must still ensure that the class's constructor and dependencies can be satisfied by Spring.

`@Import` also accepts `ImportSelector` and `ImportBeanDefinitionRegistrar`. Those two mechanisms allow programmatic bean registration, but they fit framework configuration or advanced scenarios. For module tests needing a few fakes or fixtures, **avoid adding unnecessary dynamic registration layers**.

## 7. `@Import` Does Not Mean Expanding `BootstrapMode`

Spring Modulith Test offers the following scopes:

| `BootstrapMode` | Application modules selected when testing `orders` | Role of `@Import` |
| --- | --- | --- |
| `STANDALONE` (default) | `orders` | Supplements with specific fakes or test beans; does not automatically load all of `payments` |
| `DIRECT_DEPENDENCIES` | `orders` and modules `orders` directly depends on | May add specific test beans; real dependencies are still selected from the module graph |
| `ALL_DEPENDENCIES` | `orders` and direct/transitive module dependencies | May add test configurations for special integration cases |

Example testing interaction with the real `payments` module:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersPaymentsIntegrationTest {

    @Test
    void placesOrderUsingRealPaymentAdapter() {
        // Set up test server/database and required fixtures.
        // Invoke OrderService; assert result or integration side effects.
    }
}
```

This is a skeleton illustrating context selection. It is not a complete integration test yet without concrete setup and assertions. If `payments` is a direct dependency recognized by Spring Modulith, `DIRECT_DEPENDENCIES` can bring its beans into the context. Still, starting the real adapter successfully requires appropriate dependent configurations, mock servers, or databases.

Distinguish the two cases:

- `@Import(FakePaymentsConfiguration.class)` in `STANDALONE`: **supplies a test bean** satisfying the interface, keeping application scope centered on `orders`.
- `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)`: **expands the set of bootstrapped application modules** along the dependency graph; real beans of the related modules can be instantiated.

Do not use `@Import` to pull an entire `PaymentsProductionConfiguration` into an `orders` test just to dodge `UnsatisfiedDependencyException`. That configuration might register HTTP clients, repositories, queue consumers, and numerous transitive dependencies the test does not want.

## 8. Why Can `@Import` Leak Test Scope?

Suppose the `payments` module has a configuration:

```java
package com.example.shop.payments;

import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.ComponentScan;

@Configuration
@ComponentScan("com.example.shop.payments")
public class PaymentsProductionConfiguration {
    // Example of a production configuration scanning multiple adapters.
}
```

If an `orders` test writes:

```java
@ApplicationModuleTest
@Import(PaymentsProductionConfiguration.class)
class OrdersTest {
}
```

Spring is instructed to process **`payments`'s production configuration**. If that configuration scans the whole package or imports additional configurations, it can register many beans that `STANDALONE` intentionally excluded. Exact behavior depends on filtering rules, bean conditions, and the configuration of your Spring Modulith/Spring Boot version, so verify the actual context.

Potential consequences:

1. Slower context startup and reliance on external services.
2. Unexpected beans appearing, making the test look like real integration even when unintended.
3. Two beans of the same type conflicting with a test-declared fake.
4. A listener or scheduled component getting registered and causing side effects.
5. Tests behaving differently locally versus on CI because profiles or infrastructure are inconsistent.

`@Import` is a Spring configuration tool, **not an automatic Spring Modulith boundary guard**. If your goal is to test a real dependent module, selecting the matching `BootstrapMode` and testing the real adapter's behavior is much more transparent.

## 9. Common Errors: Missing Beans, Duplicate Names, Duplicate Types

### 9.1. Created `@TestConfiguration` Yet the Bean Is Still Missing

Suppose `FakePaymentsConfiguration` is a top-level class, yet the test only has:

```java
@ApplicationModuleTest
class OrdersWithoutImportTest {
    // Missing @Import(FakePaymentsConfiguration.class)
}
```

Spring Boot does not automatically pick up top-level configurations in `src/test/java`. Without another `PaymentGateway` bean, the context cannot create `OrderService`.

**How to fix:** add `@Import` with the right class; verify package/classpath; check whether the bean is gated by `@Profile`, `@Conditional`, or another dependency.

### 9.2. Two `PaymentGateway` Beans Exist

If you bootstrap the real `payments` module while also importing a fake:

```java
@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
@Import(FakePaymentsConfiguration.class)
class AmbiguousPaymentsTest {
}
```

When both the real bean and the fake exist with the same `PaymentGateway` type, type-based injection can fail with `NoUniqueBeanDefinitionException`. If both beans share the same name `paymentGateway`, you also risk duplicate bean definition errors or unintended overrides.

Ways to resolve this include: providing the dependency through only one source; selecting a bean with `@Qualifier`; marking a preferred bean `@Primary` when appropriate; or using Spring Test's override mechanism when you genuinely need to replace a production bean.

Example of `@Primary` in a test configuration **only prioritizing selection when multiple type-compatible beans exist**, without deleting the real bean:

```java
import com.example.shop.payments.PaymentGateway;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
public class PreferredFakePaymentConfiguration {

    @Bean("preferredFakePaymentGateway")
    @Primary
    PaymentGateway preferredFakePaymentGateway() {
        return (orderId, amountInCents) -> true;
    }
}
```

Never use `@Primary` to paper over a mis-scoped import configuration. Ask why two beans exist, which test needs which implementation, and whether bean names collide.

### 9.3. Import Succeeds, Yet Fails on a Downstream Dependency

`@Import`-ing a configuration does not automatically initialize everything completely. For example, an imported bean might require a `DataSource`, `EntityManager`, or HTTP client that has not been configured. The root exception may shift from a missing `PaymentGateway` to another missing infrastructure bean. This is a cue to re-evaluate **the size of the imported configuration** and the test's objective.

### 9.4. Annotation Placed in the Wrong Spot

`@Import` works on configuration/test classes processed by Spring's annotation handling; it has no effect merely by appearing on a class the framework never loads. For instance, putting `@Import` on an unreferenced helper class will not cause that helper to be auto-discovered.

## 10. When to Use a Mock Instead of `@Import`?

If you only need to define return values per test scenario, you do not necessarily need to write a fake with `@TestConfiguration`. With Spring Framework 6.2+, Spring Test supports `@MockitoBean`:

```java
package com.example.shop.orders;

import com.example.shop.payments.PaymentGateway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class OrdersWithMockTest {

    @MockitoBean
    PaymentGateway paymentGateway;

    @Autowired
    OrderService orders;

    @Test
    void acceptsPaymentApprovedByMock() {
        given(paymentGateway.authorize("A-100", 5_000L))
            .willReturn(true);

        assertThat(orders.place("A-100", 5_000L))
            .isEqualTo("PLACED:A-100");
    }
}
```

On older Spring Boot stacks, you may encounter `@MockBean`. Choose the annotation matching your project's actual stack version.

| Need | Approach |
| --- | --- |
| A fake with stable behavior reused across many tests | `@Import` a `@TestConfiguration` |
| Stubbing outcomes per test / verifying calls | `@MockitoBean` (or `@MockBean` if the stack requires it) |
| Fixed clock or in-memory adapter | `@TestConfiguration` and `@Import` |
| Running real code of dependent modules | Appropriate `BootstrapMode` + integration test infrastructure |
| Checking validity of module dependency direction | `ApplicationModules.verify()` |

Within a single context, avoid both importing a fake and mocking the same API without an explicit reason. Reading a test should make immediately clear whether assertions exercise a fake, a mock, or a production adapter.

## 11. Verifying That `@Import` Registered the Right Bean

A test can inject `ApplicationContext` to inspect loaded beans. Below is a standalone test that still imports the fake configuration from Section 4's example:

```java
package com.example.shop.orders;

import com.example.shop.payments.PaymentGateway;
import com.example.shop.testsupport.FakePaymentsConfiguration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@Import(FakePaymentsConfiguration.class)
class ImportedBeanVisibilityTest {

    @Autowired
    ApplicationContext context;

    @Test
    void importRegistersTestGateway() {
        assertThat(context.getBeanNamesForType(PaymentGateway.class))
            .hasSize(1);

        PaymentGateway gateway = context.getBean(PaymentGateway.class);
        assertThat(gateway.authorize("OK-CHECK", 100L)).isTrue();
        assertThat(gateway.authorize("NO-CHECK", 100L)).isFalse();
    }
}
```

The `hasSize(1)` assertion assumes the context contains only the fake `PaymentGateway`, with no other beans of that type from other configurations. If an actual test has multiple beans, inspect the bean list, `@Import`, profiles, and qualifiers before fixing expectations.

You can also query:

- `context.getBeanNamesForType(PaymentGateway.class)` to inspect beans by type.
- `context.getBean(PaymentGateway.class).getClass()` to inspect the runtime class (keep proxies and mocks in mind).
- `ConfigurableApplicationContext.getBeanFactory().getBeanDefinition(...)` to trace registration origin when deeper diagnostics are needed.

**Do not infer from a bean's Java type alone** that the module owning that type was bootstrapped. The test's fake `PaymentGateway` shares the same interface as the production adapter, but its purpose and registration origin differ.

## 12. `@Import` in Event, Data, and Integration Testing

### 12.1. Testing Event Publication from a Module

The `orders` module may publish `OrderPlaced` upon placing an order. If the goal is to verify the emitted payload, Spring Modulith Test provides `PublishedEvents` and `Scenario` utilities. An `@Import` supplying a fake `PaymentGateway` can let the order placement scenario succeed without a real payment system.

However, an event listener belonging to `notifications` does not appear automatically just because we imported a fake gateway. To verify that the real listener receives and processes the event, create an integration test with the real listener in the context and proper event-handling conditions. `@Import`-ing a fake listener only proves that stubbed behavior, not that the production listener works.

### 12.2. Testing JPA/Database

A module test may import a test configuration providing database-related properties or an in-memory adapter. When testing real Spring Data/JPA, ensure proper `DataSource`, migrations, transactions, schema, fixtures, and cleanup. `@Import` does not automatically supply a database or isolate data between tests.

If you import a fake repository into a test named “database integration”, the test can pass even while JPA mappings or real SQL are broken. Align assertions and configuration with the layer under test.

### 12.3. Testing Cross-Module Dependencies

If the goal is to test the real contract between `orders` and `payments`, substituting the adapter with a fake only verifies how `orders` consumes the API. Add an integration test with real beans under an appropriate `BootstrapMode`, or a contract test for the adapter. These tests complement each other because they target different risks.

## 13. Combining with Architecture Verification and CI Quality Gates

A module test with `@Import` and a valid fake can pass while production code still accesses an `internal` class of another module, violating architectural boundaries. Therefore, also run module verification:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationArchitectureTest {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check operates on the application module model and dependency rules; it is **not** a Spring test context startup. Conversely, `@ApplicationModuleTest` verifies bootstrapping, wiring, and behavioral assertions within the selected context; a passing test does not automatically guarantee all module relationships are valid.

A well-structured CI quality gate includes:

1. Running `ApplicationModules.verify()` to catch inverted dependencies or illegal module access.
2. Running narrow module tests with appropriate `@Import`/mocks to verify core logic.
3. Running critical integration tests to verify real adapters, databases, transactions, and event handling.
4. Mapping each failure to the layer that needs fixing: architectural dependency violation, bean/configuration wiring issue, or behavioral/integration regression.

Exact CI wiring depends on Maven/Gradle, test environments, and how the project splits test suites. What matters is giving every test layer a clear responsibility so fakes never mask failures in real integration flows.

## 14. Diagnostic Workflow When Using `@Import`

When a test fails to start or behaves unexpectedly, check in order:

1. **Target module:** Which package is the test class in? Which module is `@ApplicationModuleTest` detecting?
2. **Bootstrap mode:** Is it using `STANDALONE` or adding dependent modules?
3. **Configuration placement:** Is the test configuration class `static` nested or top-level? If top-level, does `@Import` reference the right class?
4. **Registered beans:** Is the `@Bean` method actually active? Are `@Profile`/`@Conditional` annotations preventing the bean from appearing?
5. **Bean collisions:** Does the context have multiple beans of the same type/name? Is `@Primary`, `@Qualifier`, or a mock override deciding which bean gets injected?
6. **Transitive dependencies:** Does the imported bean require an extra database, HTTP client, or listener?
7. **Test goal:** Are assertions running on the real service + fake, or expecting real cross-module interaction?
8. **Architectural boundaries:** Does `ApplicationModules.verify()` run and catch any invalid production dependencies?

### Common Misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| “`@Import` turns `STANDALONE` into `ALL_DEPENDENCIES`.” | `@Import` only adds specified configurations/beans into the test context; mode is still controlled by `@ApplicationModuleTest`. |
| “A top-level `@TestConfiguration` class in `src/test/java` is auto-loaded.” | Usually requires explicit `@Import`; unlike a nested `static @TestConfiguration`. |
| “Having `PaymentGateway` means the `payments` module bootstrapped.” | The bean may be a fake or mock registered by the test. |
| “Importing any production configuration is safe for a module test.” | A production configuration can pull in extra scans, adapters, repositories, and unintended side effects. |
| “`@Primary` deletes the production bean.” | It only gives precedence to a candidate during injection when applicable; it does not remove the existing bean. |
| “A passing module test with fakes proves the entire architecture.” | You still need `ApplicationModules.verify()` and integration tests for real flows. |

## 15. Self-Check Exercise

Given module `orders` depending on `payments`'s `PaymentGateway` API, answer:

1. Why can `@ApplicationModuleTest` in `STANDALONE` report a missing `PaymentGateway` bean even though `RemotePaymentGateway` exists in the project?
2. When `FakePaymentsConfiguration` is a top-level class in `src/test/java`, which annotation must be added so the module test can use the fake?
3. If the configuration class is a `static nested @TestConfiguration`, is `@Import` always required?
4. Does `@Import(FakePaymentsConfiguration.class)` allow `orders` to access `payments`'s internal package?
5. If you switch to `DIRECT_DEPENDENCIES` while still importing a fake sharing the interface with the real implementation, what issue should you watch out for?
6. If a test needs to verify that `notifications`'s real listener handles `OrderPlaced`, is importing a fake `PaymentGateway` enough?
7. Which two groups of checks should both appear in CI to catch architectural bugs as well as runtime/integration bugs?

**Suggested answers:** (1) `STANDALONE` does not automatically load business beans of external modules, even though the class is on the classpath; (2) `@Import(FakePaymentsConfiguration.class)`; (3) normally no, Spring Boot test auto-detects static nested configurations; (4) no, architectural rules are independent of supplemental test configuration; (5) duplicate beans or injecting the fake by mistake—clearly specify which bean is used; (6) no, the real listener must be in the context along with assertions on the handling flow; (7) `ApplicationModules.verify()` together with module tests/integration tests containing clear assertions.

**Takeaway:** `@Import` is the mechanism to **explicitly register supplemental beans/configurations in a test context**. `BootstrapMode` selects **the set of application modules** the test bootstraps. `ApplicationModules.verify()` verifies **architectural rules**. Keeping these three layers distinct yields module tests that are stable, easy to diagnose, and valuable in CI quality gates.
