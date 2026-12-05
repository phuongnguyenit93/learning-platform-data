# Handling Beans Outside the Target Module

## 1. Scenario: Testing One Module, Yet Spring Reports a Missing Bean from Another Module

You write an `@ApplicationModuleTest` for the `orders` module to verify order placement rules. However, `OrderService` requires a `CatalogLookup` published by the `catalog` module. When Spring builds the `ApplicationContext`, the test fails with an error similar to:

```text
UnsatisfiedDependencyException:
  Error creating bean with name 'orderService' ...
  No qualifying bean of type
  'com.example.shop.catalog.CatalogLookup' available
```

This error is a prompt to **identify bean origins and test goals**, not automatically a Spring Modulith bug or proof of broken architecture. In `BootstrapMode.STANDALONE`, a module test selects only the target business module; `catalog` being on the classpath or `orders` being allowed to reference `catalog`'s API does not mean `catalog`'s real implementation is loaded.

The converse question is equally important: if a test is `STANDALONE` yet still contains a `DataSource`, `ObjectMapper`, a mock `CatalogLookup`, or a bean from `@Import`, have module boundaries been broken? **You cannot conclude that solely from the package of a bean's type**. You must classify each bean and know which mechanism registered it.

This lesson belongs to the **Bootstrap context** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` learning module. The goal is practicing boundary-aligned `@ApplicationModuleTest` design, verifying dependency rules with `ApplicationModules.verify()`, testing events/databases/integrations, and organizing CI quality gates to block architectural violations and runtime regressions.

### By the End of This Lesson, You Should Be Able To

- Distinguish **business beans of another module**, **framework infrastructure beans**, **test-added beans**, and **unintentionally imported beans**.
- Resolve missing beans via **mocks, fakes, test configurations**, or expanding `BootstrapMode` purposefully.
- Avoid confusing beans present in `ApplicationContext` with architecturally permitted module dependencies.
- Read the root cause of context errors, inspect beans by type/name, and trace registration sources.
- Know when to keep real adapters to test databases, event listeners, or integrations.
- Combine module tests with `ApplicationModules.verify()` in CI.

## 2. Classifying “Beans Outside the Target Module”

Saying “external bean” without specifying *external in what sense* easily leads to the wrong fix.

| Category | Example when testing `orders` | Registration source and interpretation |
| --- | --- | --- |
| **Business bean of a dependent module** | `DatabaseCatalogLookup` from `catalog` | Loaded only when bootstrap scope or supplemental config permits; `orders` can use `catalog`'s public API without automatically getting its real implementation |
| **Business bean of an unrelated module** | `NewsletterScheduler` from `marketing` | Should not be present if the test isolates `orders`; inspect scan/import configs or active mode |
| **Spring/Boot infrastructure bean** | `ApplicationEventPublisher`, `Environment`, `DataSource`, `ObjectMapper` | Created by the framework or auto-configuration; does not necessarily belong to a business application module |
| **Test-supplied bean** | `@MockitoBean CatalogLookup`, `@Bean Clock` from `@TestConfiguration` | Belongs to the test's `ApplicationContext`, yet does not prove the module owning that contract type was bootstrapped |
| **Bean with an external return type owned by target config** | `java.time.Clock` from `orders.OrderConfiguration` | Registration source is `orders`'s configuration, even though the return type lives in the Java standard library |
| **Unintentionally pulled-in bean** | Service from an `@Import` config with an overly broad `@ComponentScan` | Can inject unintended dependencies, causing conflicts or side effects |

For example, a `record OrderPlaced` is an event object and **does not automatically become a Spring bean** just because the record sits in `orders`. Likewise, a JPA entity is not a Spring singleton bean merely because it has `@Entity`.

**Practical classification rule:** ask “**which mechanism registered** this bean?” rather than only “which package does the bean's class live in?”.

## 3. Understand Module Dependency Direction Before Modifying the Context

Suppose the application layout is:

```text
src/main/java/com/example/shop/
├── ShopApplication.java                 // @SpringBootApplication
├── orders/                              // target module
│   ├── OrderService.java                // @Service
│   ├── OrderPlaced.java                 // event record
│   └── internal/
│       └── OrderPolicy.java             // internal @Component
├── catalog/                             // another module
│   ├── CatalogLookup.java               // public API
│   └── internal/
│       └── JpaCatalogLookup.java        // real adapter
└── notifications/                       // another module
    └── OrderPlacedListener.java         // consumes event

src/test/java/com/example/shop/orders/
└── OrdersModuleTest.java                // @ApplicationModuleTest
```

With the common default module model, the direct sub-packages `orders`, `catalog`, and `notifications` are recognized as application modules. Custom modulith settings can alter detection, so rely on the **actual module model** when evaluating a project.

```mermaid
flowchart LR
    O[orders module] -->|uses CatalogLookup API| C[catalog module]
    N[notifications module] -.->|listens for OrderPlaced| O
    T[OrdersModuleTest] -->|bootstraps STANDALONE| O
```

The `orders → catalog` arrow denotes a code dependency from `orders` to `catalog`'s API. Yet **valid design-time dependency** and **runtime bean presence** are two distinct things:

- `ApplicationModules.verify()` can confirm valid dependency direction and package boundaries.
- `@ApplicationModuleTest` in `STANDALONE` can still fail if `OrderService` requires a `CatalogLookup` bean that the test context has not supplied.
- `notifications` consuming events from `orders` does not automatically load `notifications` into an `orders` test; dependency direction may be the opposite of what you assumed.

Never fix a missing-bean error by having `orders` directly call an implementation in `catalog.internal`. That creates a cross-boundary dependency that should be prevented, even if it happens to produce a bean in a given context.

## 4. End-to-End Example: Real Service in the Target Module

The `catalog` module publishes an API:

```java
// src/main/java/com/example/shop/catalog/CatalogLookup.java
package com.example.shop.catalog;

public interface CatalogLookup {
    boolean contains(String sku);
}
```

The `orders` module owns an event:

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(String orderId, String sku) {
}
```

And the real use case:

```java
// src/main/java/com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final CatalogLookup catalog;
    private final ApplicationEventPublisher events;

    public OrderService(
            CatalogLookup catalog,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.events = events;
    }

    public String placeOrder(String orderId, String sku) {
        if (!catalog.contains(sku)) {
            throw new IllegalArgumentException(
                "Unknown product: " + sku);
        }

        events.publishEvent(new OrderPlaced(orderId, sku));
        return "PLACED:" + orderId;
    }
}
```

Suppose `catalog.internal`'s real `JpaCatalogLookup` implementation is Spring-registered and accesses a JPA repository. When testing `orders` in `STANDALONE`, Spring selects `OrderService` because it belongs to the target module, yet **does not automatically select** `JpaCatalogLookup` because it belongs to `catalog`.

An `UnsatisfiedDependencyException` on `OrderService`'s constructor tells you there is currently no bean satisfying `CatalogLookup`. It does NOT mean:

- The dependency model between `orders` and `catalog` is wrong.
- `catalog`'s JPA layer is broken.
- You must switch straight to `ALL_DEPENDENCIES`.
- You can arbitrarily import `catalog.internal.JpaCatalogLookup` from the test without consequences.

Before picking a solution, determine **the intended verification level**: `orders` logic, `catalog`'s contract, or real interaction between them.

## 5. Strategy A — Keep `STANDALONE` and Use a Mock at the Boundary

For tests that only verify order rules when the catalog answers “yes” or “no”, a mock is usually ideal.

On Spring Framework versions supporting `@MockitoBean` (6.2+), you can write:

```java
// src/test/java/com/example/shop/orders/OrdersModuleTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;

@ApplicationModuleTest // STANDALONE
class OrdersModuleTest {

    @Autowired
    OrderService orders;

    @MockitoBean
    CatalogLookup catalog;

    @Test
    void acceptsKnownProduct() {
        given(catalog.contains("SKU-1")).willReturn(true);

        assertThat(orders.placeOrder("ORD-1", "SKU-1"))
            .isEqualTo("PLACED:ORD-1");

        verify(catalog).contains("SKU-1");
    }

    @Test
    void rejectsUnknownProduct() {
        given(catalog.contains("SKU-X")).willReturn(false);

        assertThatThrownBy(
            () -> orders.placeOrder("ORD-2", "SKU-X"))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("SKU-X");
    }
}
```

### Meaning

1. `@ApplicationModuleTest` identifies `orders` as the target module.
2. `OrderService` is the **real production bean** instantiated by the test.
3. `@MockitoBean` creates or replaces a `CatalogLookup` bean in the test context using Spring Test's override mechanism.
4. Mockito actively supplies responses for the out-of-module API.
5. Assertions verify `orders` logic; `verify(...)` confirms how it invokes the contract.

In `STANDALONE`, `catalog`'s real implementation may not exist in the context at all; the mock is then a **newly created bean** rather than necessarily replacing an instantiated production bean.

Projects on older Spring Boot versions can use `@MockBean` from `org.springframework.boot.test.mock.mockito.MockBean`. That annotation is marked deprecated as of Spring Boot 3.4 in favor of Spring Framework's mock override mechanism. Always pick the API compatible with your project's Spring Boot/Framework/Modulith versions; never carelessly mix both annotations for the same collaborator.

### When Not to Mock?

If the goal is verifying `catalog`'s JPA query or how `orders` talks to the real adapter, mocking `CatalogLookup` skips the entire path under test. In that case, add a separate integration test rather than turning every logic test into an integration test.

## 6. Strategy B — Supply a Fake via `@TestConfiguration`

A fake works well when you want to model a contract with simple, consistent logic without scripting `given(...)` in every test.

Example of a static nested configuration inside the module test class:

```java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
class OrdersWithFakeCatalogTest {

    @Autowired
    OrderService orders;

    @Test
    void acceptsCatalogItem() {
        assertThat(orders.placeOrder("ORD-3", "SKU-1"))
            .isEqualTo("PLACED:ORD-3");
    }

    @Test
    void rejectsOtherItem() {
        assertThatThrownBy(
            () -> orders.placeOrder("ORD-4", "SKU-9"))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class CatalogFakeConfiguration {

        @Bean
        CatalogLookup catalogLookup() {
            return sku -> "SKU-1".equals(sku);
        }
    }
}
```

Spring Boot Test typically recognizes `static nested @TestConfiguration` and adds its beans to the test class's context. The fake `CatalogLookup` can be a lambda even though the interface belongs to `catalog`. **The bean registration origin is the test configuration**, not `catalog`'s `JpaCatalogLookup`.

For a fake shared across multiple test classes, place a top-level `@TestConfiguration` under `src/test/java/.../testsupport` and import it explicitly:

```java
import com.example.shop.testsupport.CatalogFakeConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(CatalogFakeConfiguration.class)
class OrdersWithSharedFakeTest {
    // Test uses fake from the imported top-level configuration.
}
```

Here, top-level `CatalogFakeConfiguration` is an illustrative class created in test sources; actual test/`@Bean` methods must be declared accordingly. Unlike nested `@TestConfiguration`, do not expect top-level configurations to be auto-discovered by Spring Boot component scanning.

### Watch Out for Stateful Fakes

Spring Test can cache `ApplicationContext` across tests with compatible configurations. A singleton fake holding mutable state such as `Set<String> availableSkus` can retain data from a previous test, making tests order-dependent. When using stateful fakes:

- Reset them in `@BeforeEach` or a dedicated setup method.
- Prefer immutable input data for small scenarios.
- Avoid sharing mutable fakes across multiple test classes.
- Do not slap `@DirtiesContext` onto every test case just because fake state isn't managed.

## 7. Strategy C — Load Real Dependent Modules via `BootstrapMode`

If the goal is testing wiring and behavior between `orders` and the real `catalog`, widening the bootstrap mode can be more appropriate than mocking.

`@ApplicationModuleTest` supports:

| Mode | Business modules when testing `orders` | Use when |
| --- | --- | --- |
| `STANDALONE` | Only `orders` | Testing module behavior with external dependencies mocked/faked |
| `DIRECT_DEPENDENCIES` | `orders` and modules `orders` directly depends on | Testing real collaborators from immediate dependencies |
| `ALL_DEPENDENCIES` | `orders` and direct/transitive dependent modules | Deliberately testing a multi-layer real dependency chain |

Example:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersCatalogIntegrationTest {

    @Test
    void placesOrderUsingRealCatalogAdapter() {
        // Prepare data for real catalog/repository.
        // Invoke OrderService and assert outcomes/side effects.
        // This is only a test skeleton: write setup and assertions
        // matching the project's actual entities/schema.
    }
}
```

If `orders → catalog` is a **direct** dependency recognized by the module model, `DIRECT_DEPENDENCIES` can include `catalog`'s business beans as well. Still:

- The real `JpaCatalogLookup` may need a `DataSource`, entities, repositories, migrations, and matching transactions.
- A module may contain listeners, schedulers, or clients requiring extra infrastructure; bootstrapping may activate those dependencies.
- This mode does not load modules that merely **depend back on `orders`** (such as an event-listening `notifications` module) if they are outside the dependency set selected by the mode.
- `ALL_DEPENDENCIES` does not mean “load every application module”. It only expands along the dependency graph.

Never use a wider mode as a blanket fix for every `UnsatisfiedDependencyException`. Larger contexts slow down tests, introduce side effects, and make it harder to pinpoint which module caused a failure.

## 8. Strategy D — Add One Specific Infrastructure Bean Without Pulling an Entire Module

Some dependencies are not business services of another module. For instance, `OrderService` might need a `Clock` for timestamps, or a serializer used by `orders`. You can supply a targeted test bean:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class FixedClockConfiguration {

    @Bean
    Clock testClock() {
        return Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

Tests wanting this top-level configuration need `@Import(FixedClockConfiguration.class)` or a corresponding explicit registration. If production also creates a `Clock`, two beans of the same type can cause ambiguous injection; check bean names, `@Qualifier`, or intentional replacement strategies.

Framework beans such as `ApplicationEventPublisher` or transaction managers can be supplied by Spring and rarely need manual declaration. Avoid mocking/overriding core infrastructure beans when the test relies on their real semantics, such as transactions or event publication.

## 9. When Is an “Out-of-Module” Bean a Signal to Investigate?

There are two opposite observations:

### 9.1. Missing Out-of-Module Bean

For example, `orders` is missing `CatalogLookup` in `STANDALONE`. Steps:

1. Confirm the interface is a public API of `catalog`, not an improperly used internal class.
2. Check the test goal: `orders` logic or the real `catalog` adapter?
3. If only testing `orders` logic: use a mock or fake.
4. If testing real integration: widen the mode appropriately and prepare infrastructure and fixtures.
5. If the missing bean is infrastructure: check auto-configuration, profiles, properties, `@Import`, and bean dependencies.

### 9.2. An Unexpected Out-of-Module Bean Appears

For example, in `STANDALONE`, the context contains `marketing.NewsletterScheduler`. Do not assume this is a bug in `@ApplicationModuleTest`. Check:

- Was a production configuration of `marketing` imported with `@Import`?
- Did a custom `@ComponentScan(basePackages = "com.example.shop")` widen bean registration?
- Which module does that class actually belong to in Spring Modulith's model?
- Did a `@TestConfiguration` register a bean of that type?
- Is the bean an infrastructure proxy or auto-configuration rather than a business bean despite its name?
- Was `DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES` used, pulling that module in via the graph?

The goal is tracing **the origin of the `BeanDefinition`**, not deleting a bean solely because its class sits in another package.

## 10. `@Import` Is Not a Substitute for Module Boundaries

Spring Framework lets `@Import` bring a specific configuration or class into the context:

```java
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(CatalogTestConfiguration.class)
class OrdersImportTest {
    // CatalogTestConfiguration is a small configuration
    // created specifically for testing.
}
```

This fits when `CatalogTestConfiguration` is a **small test configuration** supplying needed fakes/stubs or infrastructure beans. Directly importing a production configuration that scans all of `catalog`, however, can drag in many adapters, listeners, repositories, clients, and transitive dependencies—breaking the intended `STANDALONE` isolation.

Keep the two mechanisms distinct:

- `BootstrapMode` determines **which application modules** Spring Modulith selects.
- `@Import` adds **specific configurations/beans** to Spring's `ApplicationContext`.

A bean created by `@Import` may have a type belonging to an external module, **yet that does not alter static dependency rules in production code**. A test booting cleanly does not prove access to `catalog.internal` is valid either.

## 11. Duplicate Beans and Replacing the Wrong Collaborator

When transitioning from a mock/fake to real dependent modules, two beans satisfying `CatalogLookup` may appear:

```text
catalogLookup             -> fake created by @TestConfiguration
jpaCatalogLookup          -> real implementation from catalog
```

If `OrderService` injects by type without clear resolution, the context can throw `NoUniqueBeanDefinitionException`. If both beans are registered under the same name, Spring Boot can raise a bean definition overriding error.

Relevant mechanisms:

| Mechanism | Meaning | What it does NOT do |
| --- | --- | --- |
| `@Qualifier` | Selects the bean to inject by qualifier/name | Does not make a missing bean appear |
| `@Primary` | Gives precedence to one bean among compatible candidates | Does not delete other beans or fix duplicate definition names |
| `@MockitoBean` | Creates a mock or overrides a bean via Spring Test | Does not expand `BootstrapMode` or test the real implementation |
| `@MockitoBean(enforceOverride = true)` | Requires an existing target bean to replace on supported versions | Unsuitable when `STANDALONE` intentionally omits external implementations |
| `@TestConfiguration` | Creates supplemental fakes/beans for tests | Does not automatically remove production beans of the same type |
| `@Profile`/`@ConditionalOnProperty` | Controls bean registration conditionally | Does not make an invalid architectural dependency valid |

Example selecting a bean by mock name when needed:

```java
import com.example.shop.catalog.CatalogLookup;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

// Declaration placed inside a test class with matching bootstrap.
@MockitoBean(name = "primaryCatalogLookup")
CatalogLookup primaryCatalogLookup;
```

Use this only when `primaryCatalogLookup` is the exact bean name matching your configuration or test intent. In `STANDALONE` with no production bean present, declaring a named mock can create a new bean with that name; when your goal is **replacing an existing bean**, enable strict override enforcement where supported.

Do not combine a mock and a fake for the same API just to “be sure no bean is missing”. It obscures whether assertions run against a mock, fake, or real implementation.

## 12. Observing Which Beans Are Actually in the Context

When suspecting an external bean was loaded or omitted, query `ApplicationContext`:

```java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mockingDetails;

@ApplicationModuleTest
class OrdersBeanDiagnosticsTest {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    CatalogLookup catalog;

    @Test
    void identifiesTheTestDouble() {
        String[] names =
            context.getBeanNamesForType(CatalogLookup.class);

        assertThat(names).hasSize(1);
        assertThat(
            mockingDetails(context.getBean(CatalogLookup.class))
                .isMock())
            .isTrue();
    }
}
```

This test assumes no other configuration registers an extra `CatalogLookup`. If bean counts differ from expectations, inspect the filtered bean names and trace their registration origins. A `@MockitoBean` may be named by Spring Test per override rules; avoid asserting non-guaranteed bean names if the test only needs type/behavior verification.

You can use `ConfigurableApplicationContext` and `BeanDefinition` to trace configuration origins:

```java
// Snippet placed inside a test method where context is injected.
ConfigurableApplicationContext configurable =
    (ConfigurableApplicationContext) context;

for (String name : context.getBeanNamesForType(CatalogLookup.class)) {
    var definition = configurable
        .getBeanFactory()
        .getBeanDefinition(name);

    System.out.println(
        name + " -> " + definition.getResourceDescription());
}
```

This requires importing `org.springframework.context.ConfigurableApplicationContext`. `getResourceDescription()` may be incomplete or `null` for some proxy/registrar-created beans; combine it with bean classes, factory methods, conditions, and test configurations to determine the origin. Avoid noisy logging in CI, especially around sensitive configuration details.

### Interpreting a Context Accurately

- `CatalogLookup` mock present: proves **the test supplied a bean of the API type**, not that real `catalog` ran.
- `DataSource` present: may be Boot auto-configured infrastructure, not proof that all data modules were bootstrapped.
- `OrderPlacedListener` in `notifications` absent: may be expected under `STANDALONE`, not a bug in `orders` event publishing.
- `ObjectMapper` present: serialization/framework bean, does not mean Spring loaded a related business module.
- `Clock` bean returned from `orders.OrderConfiguration`: bean's class lives in `java.time`, yet the owning configuration resides in the target module.

## 13. Distinguishing Missing Beans from Bean Initialization Failures

Two errors are often conflated:

| Symptom | Typical meaning | Investigation path |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for `CatalogLookup` | No matching bean candidate | Module scope, mock/fake, `@Import`, profiles/conditions |
| `UnsatisfiedDependencyException` on `OrderService` | Dependency of a selected bean is unsatisfied | Read the **root cause** and actual missing dependency |
| `NoUniqueBeanDefinitionException` | Multiple matching beans without disambiguation | Fake vs. production, qualifiers, primary, mock override |
| `BeanCreationException` on `JpaCatalogLookup` | Bean was selected yet failed during instantiation | `DataSource`, JPA, schema, properties, external client |
| `Failed to configure a DataSource` | Persistence infrastructure missing config/driver/URL | Testcontainers, profiles, auto-configuration, real DB need |
| Event published yet listener does not run | Listener absent or event/transaction setup differs | Listener module, registration, async/transactions |
| Unexpected out-of-module bean appears | Scan/import/mode/auto-configuration or test config | Inspect `BeanDefinition` and actual scope |

If the context fails to start, `@Test` methods never run; adding assertions cannot fix startup errors. Resolve dependencies and conditions at bootstrap time.

An effective debugging workflow:

1. Read the root exception at the bottom of the stack trace rather than stopping at `Failed to load ApplicationContext`.
2. Identify the bean being constructed and the missing/duplicate dependency type.
3. Map that dependency against the module graph: target `orders`, dependent module, or infrastructure?
4. Check `BootstrapMode`, test annotations, active profiles, and test property sources.
5. Inspect `@Import`, nested `@TestConfiguration`, mock overrides, and related auto-configurations.
6. Pick the fix matching the test goal and add assertions to guard against regressions.

## 14. Out-of-Module Beans in Event Testing

Suppose `OrderService` from Section 4 publishes `OrderPlaced` when the catalog has the product. The `notifications` module has a listener that generates an email. Separate two tests:

**`orders` module test:** verifies `OrderPlaced` is published with the expected data, mocking `CatalogLookup` to reach the success branch.

```java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class OrdersEventsTest {

    @Autowired
    OrderService orders;

    @MockitoBean
    CatalogLookup catalog;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        given(catalog.contains("SKU-1")).willReturn(true);

        orders.placeOrder("ORD-5", "SKU-1");

        assertThat(events.ofType(OrderPlaced.class))
            .anySatisfy(event -> {
                assertThat(event.orderId()).isEqualTo("ORD-5");
                assertThat(event.sku()).isEqualTo("SKU-1");
            });
    }
}
```

Spring Modulith Test's `PublishedEvents` verifies events published during the test. **This does not prove `notifications`'s real listener finished processing**: the listener bean may not be bootstrapped because it is outside the target module, or it may have its own transactional/async semantics.

**Integration test for the listener:** write a test containing the real `OrderPlacedListener`, appropriate transaction/async configuration, and a fake/mock for the *external email-sending gateway* if you don't want to call a live email service. Assert that the listener created the notification, updated state, or called the port properly—not just that the event appeared in `PublishedEvents`.

**Do not import all of `notifications` into an `orders` test just to make an event test pass** when the original goal is solely event publication. Keeping a dedicated test for the listener makes isolating bugs far easier.

## 15. Out-of-Module Beans in Database and Integration Testing

`catalog`'s real `JpaCatalogLookup` implementation may require a database. There are two distinct goals:

| Goal | Beans to use | Infrastructure required |
| --- | --- | --- |
| Testing `orders`'s “reject unknown products” rule | Real `OrderService` + mocked/faked `CatalogLookup` | No `catalog` database needed if no other module bean needs DB |
| Testing product catalog queries | Real `catalog` repository/adapter | Entity scan, repository, `DataSource`, migrations/schema, fixtures |
| Testing `orders` interacting with real `catalog` | Real `OrderService` and `JpaCatalogLookup` | Matching module mode, consistent data, transactions |
| Testing event publication from `orders` | Real service + mocked external collaborators | `ApplicationEventPublisher` and `PublishedEvents` |
| Testing a listener using a repository/broker | Real listener + matching adapters/infra | Transactions, test database/broker, async checks, and cleanup |

To provide a database for integration tests, use Testcontainers. Skeleton example:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersCatalogDatabaseIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void verifiesRealCatalogCollaboration() {
        // Seed catalog data via fixture/repository.
        // Invoke the real OrderService.
        // Assert results and actual persistence side effects.
    }
}
```

This is a **configuration skeleton**, not a full integration test yet because data models, migrations, and concrete assertions depend on your project. It requires Testcontainers/PostgreSQL dependencies and a compatible Docker runtime. `DIRECT_DEPENDENCIES` only selects modules along the graph; `@DynamicPropertySource` only provides dynamic JDBC properties; neither creates schemas or seed data automatically.

If you add a mocked `CatalogLookup` in the test above, the real `JpaCatalogLookup` won't run—defeating the integration goal. Keep module tests with fakes separate from integration tests with real beans.

## 16. Combining Runtime Verification with `ApplicationModules.verify()`

An `@ApplicationModuleTest` with mocks can boot and pass even when `orders` production code imports internal class `com.example.shop.catalog.internal.JpaCatalogLookup`, violating module boundaries. Conversely, `ApplicationModules.verify()` confirms valid architectural dependencies without knowing whether database/test context configuration is missing.

Both layers are needed:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void enforcesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

| Verification check | Proves | Does NOT prove by itself |
| --- | --- | --- |
| `ApplicationModules.verify()` | Code dependencies between application modules obey modeled architectural rules | That beans start, datasources connect, or listeners execute |
| `@ApplicationModuleTest` + mock/fake | Target module bootstraps with test collaborators; logic passes assertions | That real implementations of other modules work |
| Expanded `@ApplicationModuleTest` / integration test | Wiring/logic across selected real modules, data, and events per scenario | That all static architectural boundaries are valid |
| Inspecting `ApplicationContext` / `BeanDefinition` | Which beans exist and traceable registration sources | Business correctness or validity of all module relationships |

Keeping architecture checks independent of database/broker bootstrapping makes CI easier to reason about: when a failure belongs to **code relationships**, fix imports/boundaries; when it belongs to **Spring context**, fix bean configuration; when it belongs to **integration**, fix infrastructure/fixtures and execution conditions.

## 17. CI Quality Gate: Don't Let External Beans Mask Bugs

A CI strategy can be organized as:

1. **Architecture gate:** run `ApplicationModules.of(ShopApplication.class).verify()` to catch inverted dependencies or internal package access. This test needs no full Spring Boot context.
2. **Module behavior tests:** run `@ApplicationModuleTest` in `STANDALONE` for core use cases; supply fakes/mocks for out-of-module APIs while keeping real business services.
3. **Module integration tests:** pick `DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES` only when verifying real wiring/collaboration, preparing appropriate infrastructure.
4. **Event & data tests:** verify published events, real listeners, repositories/transactions, and messaging per concrete responsibility; avoid a single test claiming everything works.
5. **Configuration regression checks:** maintain clear assertions on expected beans/test doubles in critical contexts; catch an `@Import` or new profile accidentally pulling out-of-scope production services.
6. **Reproducible environments:** use test profiles, test containers, and isolated fixtures; bound async timeouts; avoid calling live external services.

A change shifting a test from mocked `CatalogLookup` to the real adapter can be right **if the test's intent changed**. If it happened unintentionally via scan/import configuration, treat it as a test-scope regression.

### Pre-Merge Review Criteria

- [ ] Clearly identified the test class's **target module** and `BootstrapMode`.
- [ ] Classified every external collaborator required by the service.
- [ ] Mocks/fakes substitute only **out-of-scope boundaries**, not the core logic under test.
- [ ] Real external beans are loaded **deliberately**; no application-wide scanning configuration imported just to bypass errors.
- [ ] Assertions check business outcomes, events, or real data matching the goal.
- [ ] Infrastructure beans are created via proper profiles/auto-configuration without calling production services.
- [ ] `ApplicationModules.verify()` runs alongside module/integration tests in CI.

## 18. Self-Check Exercise

Consider the `shop` application from Section 3: `orders` uses `CatalogLookup` published by `catalog`, `catalog` has a JPA implementation, and `notifications` listens for `OrderPlaced`.

1. Why can `@ApplicationModuleTest` in `STANDALONE` report a missing `CatalogLookup` even though `JpaCatalogLookup` is on the classpath?
2. If you create a `CatalogLookup` bean via `@MockitoBean`, can you conclude that real `catalog` was bootstrapped?
3. If you need to test **`catalog`'s JPA SQL**, should you pick a mock or the real bean? What else must be prepared?
4. When a shared fake is needed, why is `@Import`-ing a top-level `@TestConfiguration` clearer than importing a production configuration with a broad `@ComponentScan`?
5. Two `CatalogLookup` beans exist in the context; why does adding `@Primary` alone not solve every conflict?
6. What does `DataSource` being present in an `orders` test prove, and what does it **not** prove?
7. Does an `OrderPlaced` event recorded by `PublishedEvents` mean `notifications` sent an email?
8. Why does `ALL_DEPENDENCIES` not mean bootstrapping **every** module in the application?
9. If `orders` directly references `catalog.internal.JpaCatalogLookup` and the module test still passes thanks to a mock, which check catches the error?
10. When `Failed to load ApplicationContext` appears, what should your first three questions be?

**Suggested answers:** (1) `STANDALONE` does not automatically load business implementations of other modules; (2) no, that is a test bean that may have been freshly created; (3) use the real adapter/repository with matching database/schema/transactions/fixtures; (4) a small, explicit test configuration avoids pulling in unintended modules/adapters; (5) `@Primary` only prioritizes by type, does not remove beans, and does not solve duplicate definition names; (6) an infrastructure bean exists, not that `catalog` bootstrapped; (7) no, test the real listener separately; (8) it only loads direct/transitive module dependencies; (9) `ApplicationModules.verify()`; (10) which module/`BootstrapMode` is running, which bean is missing or failed to instantiate, and which module/registration mechanism owns it.

**Takeaway:** When encountering **beans outside the target module**, neither delete nor load them blindly. Classify the bean's origin, clarify the test goal, choose **a mock/fake, a specific infrastructure bean, or real dependent modules** at the right verification level. Finally, run `ApplicationModules.verify()` to protect architectural rules alongside `@ApplicationModuleTest` and integration tests in your CI quality gate.
