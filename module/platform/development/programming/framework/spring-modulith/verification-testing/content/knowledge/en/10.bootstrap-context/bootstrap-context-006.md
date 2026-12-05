# Profiles, Property Sources, and Test Configuration

## 1. Why These Three Mechanisms Determine Whether a Module Test Starts Properly

When running `@ApplicationModuleTest` in Spring Modulith, Spring Boot constructs an `ApplicationContext` for the selected module scope. Which beans enter the context depends not only on packages and `BootstrapMode`; it also depends on **active profiles, configuration values in `Environment`, and additional beans from test configuration**.

Consider an `orders` module calling `inventory`'s stock API. In `STANDALONE` mode, business implementations from `inventory` are not loaded automatically. We can write a fake for the test, yet that fake might be annotated with `@Profile("module-test")` and read the property `orders.test.max-quantity`. If you forget to activate the profile, miss the property, or misplace the `@TestConfiguration` class, the context can fail before any `@Test` runs.

Each of the three components plays a distinct role:

| Mechanism | Decides | Example |
| --- | --- | --- |
| **Profile** | Which components/configurations are activated per environment | `@ActiveProfiles("module-test")` activates beans annotated with `@Profile("module-test")` |
| **Property source** | Where configuration values come from and which source takes precedence | `@TestPropertySource(properties = "orders.test.max-quantity=5")` |
| **Test configuration** | How test-only supplemental beans are registered | `static @TestConfiguration` or `@Import(FakeInventoryConfiguration.class)` |

Meanwhile, `@ApplicationModuleTest` and `BootstrapMode` determine **the scope of application modules selected for bootstrapping**. Test configuration can add beans, but it does not alter architectural boundary definitions.

In the `SPRING_MODULITH_VERIFICATION_TESTING` learning module, the goal is to use these mechanisms to write reproducible module tests, test events/databases/integrations, and combine them with `ApplicationModules.verify()` as a CI quality gate that catches invalid dependencies and regressions.

## 2. The Big Picture When Spring Builds a Test Context

```mermaid
flowchart TD
    T[Module test: orders] --> M[@ApplicationModuleTest]
    T --> P[@ActiveProfiles]
    T --> S[@TestPropertySource]
    T --> C[@TestConfiguration / @Import]
    M --> B[BootstrapMode selects application modules]
    P --> E[Environment: active profiles]
    S --> E
    C --> R[Supplemental test beans]
    B --> X[ApplicationContext]
    E --> X
    R --> X
    X --> V[Instantiate beans and run @Test]
```

You can picture a logical sequence, even though in practice Spring interleaves bootstrap phases and configuration conditions:

1. Identify the Spring Boot configuration class and the module containing the test.
2. Apply `BootstrapMode` to select business modules.
3. Build `Environment` with active profiles and property sources.
4. Process configurations, component scanning, auto-configuration, `@Profile`, and `@Conditional...` conditions.
5. Register beans provided by test configuration or mock overrides.
6. Instantiate beans, inject dependencies, start the context, and execute assertions.

If a bean is missing, ask whether it is **outside the module scope**, **excluded by a profile/property condition**, or **not imported/registered yet**. All three causes produce the same “missing bean” symptom yet require different fixes.

## 3. `@ActiveProfiles`: Selecting Profiles for a Test

### 3.1. Activating a Profile

Spring Test provides the `@ActiveProfiles` annotation:

```java
package com.example.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;

@ApplicationModuleTest
@ActiveProfiles("module-test")
class OrdersModuleTest {
    // Test uses the active profile "module-test".
}
```

`@ActiveProfiles` defines which profiles Spring Test activates in the `ApplicationContext`. This is a **per-test-class** decision, distinct from launching the whole application via `--spring.profiles.active=...`.

Profiles can gate beans:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
class InventoryAdapterConfiguration {

    @Bean
    @Profile("production")
    InventoryGateway productionGateway() {
        return new RemoteInventoryGateway();
    }
}
```

The snippet above only illustrates `@Profile` syntax; `InventoryGateway` and `RemoteInventoryGateway` are illustrative application types. When only the `module-test` profile is active, the `@Profile("production")` bean will not be registered by this configuration.

**Note:** a `@Configuration` class carrying `@Profile` only takes effect when that class is included in an active configuration source or component scan. Enabling a profile does not cause Spring to scan a business module outside the `STANDALONE` scope.

### 3.2. Profiles and Spring Boot Configuration Files

With Spring Boot, if the project has `src/test/resources/application-module-test.yml`, profile-specific properties can be loaded when the `module-test` profile is active:

```yaml
# Illustrates application-module-test.yml content, not a file created in this lesson
orders:
  test:
    max-quantity: 3
logging:
  level:
    com.example.shop.orders: DEBUG
```

`application.yml` can hold shared defaults; `application-module-test.yml` provides values for the active profile. The file takes effect only if it actually exists on the classpath and is processed by Spring Boot Config Data; `@ActiveProfiles` does not create files or beans on its own.

Avoid naming a profile `production` in module tests if your goal is isolating external integrations. A test profile distinct from production helps prevent accidentally activating beans that call live services.

### 3.3. Common Misunderstandings About Profiles

- `@ActiveProfiles("module-test")` **does not mean** `BootstrapMode.ALL_DEPENDENCIES`. It does not tell Spring Modulith to bootstrap every module.
- A profile does not guarantee a database, broker, or external service exists. It only affects conditional configuration/bean selection.
- A bean without `@Profile` can still appear under multiple profiles if its other registration conditions are satisfied.
- Multiple profiles can be activated—e.g. `@ActiveProfiles({"module-test", "integration"})`—but if multiple profiles supply beans of the same type, check for conflicts and precedence.

## 4. `@TestPropertySource`: Providing Concrete Values for a Test

### 4.1. Declaring Properties Directly

`@TestPropertySource` belongs to Spring Test; it adds properties to the test's `Environment`:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@ActiveProfiles("module-test")
@TestPropertySource(properties = {
    "orders.test.max-quantity=5",
    "orders.test.allow-backorder=false"
})
class OrdersWithTestProperties {
}
```

If `application-module-test.yml` sets `orders.test.max-quantity: 3` as in the earlier example, the inline value `5` from `@TestPropertySource` takes precedence over that config data file when Spring resolves the property for the same key.

Placeholders can be used in beans or `@ConfigurationProperties`:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;

@TestConfiguration(proxyBeanMethods = false)
class InventoryRuleConfiguration {

    @Bean
    InventoryRule inventoryRule(
            @Value("${orders.test.max-quantity:1}") int maxQuantity) {
        return quantity -> quantity > 0 && quantity <= maxQuantity;
    }
}
```

`InventoryRule` is an illustrative functional interface. The `:1` suffix in the placeholder provides **a fallback value when the property is not found**, not validation that the configuration is right. For mandatory properties in integration tests, omitting the default is often better so missing configuration fails loudly.

### 4.2. Loading a Dedicated `.properties` File for a Test

For longer configurations, use `locations`:

```java
@ApplicationModuleTest
@ActiveProfiles("module-test")
@TestPropertySource(
    locations = "classpath:/orders-module-test.properties")
class OrdersFromPropertyFileTest {
}
```

This example assumes `src/test/resources/orders-module-test.properties` **already exists** in the project. Spring Test loads the location into a property source, making many keys easier to manage when configuration does not vary per test class.

With Spring Framework's default resource loading, `@TestPropertySource` is best suited for `.properties` or XML properties; do not assume an arbitrary `.yml` file will be parsed like Spring Boot Config Data without a matching factory. To use `application-<profile>.yml`, prefer Spring Boot's profile-based config data mechanism.

### 4.3. Differences Between Profiles and Properties

| Declaration | Function | What it does NOT do automatically |
| --- | --- | --- |
| `@ActiveProfiles("module-test")` | Selects active profiles | Does not set `orders.test.max-quantity=5` |
| `@TestPropertySource(properties = "...")` | Sets property values for the test | Does not activate the `module-test` profile |
| `@Profile("module-test")` on a bean | Registers bean only when profile condition holds | Does not discover classes outside module/bootstrap sources |
| `@ConditionalOnProperty(...)` | Registers bean based on property value | Does not create the property if missing |
| `@TestConfiguration` | Declares test beans | Does not take effect if a top-level config isn't imported |

You must configure both **the activation condition** and **the value source**. Putting `@Profile` on a fake while forgetting `@ActiveProfiles` is a frequent reason a module test fails to start.

## 5. `@TestConfiguration`: Where Test-Only Beans Are Registered

Spring Boot provides `@TestConfiguration` for test-only beans such as fixed clocks, fake gateways, or in-memory adapters.

There are two common ways to organize it.

### 5.1. Static Nested Configuration Inside the Test

```java
package com.example.shop.orders;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

class OrdersExampleTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedClockConfiguration {

        @Bean
        Clock fixedClock() {
            return Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);
        }
    }
}
```

This is an abbreviated example showing **where configuration is declared**; an actual `OrdersExampleTest` class needs appropriate test/bootstrap annotations. Spring Boot test typically detects a `static nested @TestConfiguration` automatically and **adds** its declared beans to the enclosing test class's context.

### 5.2. Top-Level Configuration and `@Import`

If a fake is shared across multiple tests, place it in `src/test/java/com/example/shop/testsupport`:

```java
// src/test/java/com/example/shop/testsupport/FixedClockTestConfig.java
package com.example.shop.testsupport;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class FixedClockTestConfig {

    @Bean
    Clock clock() {
        return Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

And import it on the test class:

```java
import com.example.shop.testsupport.FixedClockTestConfig;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(FixedClockTestConfig.class)
class OrdersWithFixedClockTest {
}
```

Unlike static nested configurations, a top-level `@TestConfiguration` class is typically **not automatically picked up by Spring Boot component scanning**, so `@Import` makes the choice to use it explicit.

Note that if a production `Clock` also exists, two beans of the same type can cause ambiguous injection; if they also share the same bean name, bean definition override errors can occur. Choose a single bean, use qualifiers/primary deliberately, or use an appropriate bean override mechanism. Do not enable `spring.main.allow-bean-definition-overriding=true` across all tests just to hide conflicts.

## 6. Complete Example: Combining Profile, Property Source, and Test Configuration

Let's build a module test in the `com.example.shop` application containing two application modules:

```text
src/main/java/com/example/shop/
├── ShopApplication.java              // @SpringBootApplication
├── orders/
│   └── CheckoutService.java           // @Service
└── inventory/
    ├── InventoryAvailability.java     // public API
    └── DatabaseInventoryAvailability.java // real implementation

src/test/java/com/example/shop/orders/
└── CheckoutModuleTest.java
```

In this example, `orders` calls an API published by `inventory`. When testing `orders` in `STANDALONE`, `inventory`'s real implementation is not loaded automatically. We declare a fake enabled only when the `module-test` profile is active and control its limit via a property.

### Step 1. Define the Module Boundary API

```java
// src/main/java/com/example/shop/inventory/InventoryAvailability.java
package com.example.shop.inventory;

public interface InventoryAvailability {
    boolean isAvailable(String sku, int quantity);
}
```

### Step 2. Create the Real Service in the Target Module

```java
// src/main/java/com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final InventoryAvailability inventory;

    public CheckoutService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }

    public String submit(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
        if (!inventory.isAvailable(sku, quantity)) {
            throw new IllegalStateException(
                "Inventory rejected: " + sku);
        }
        return "ACCEPTED:" + sku;
    }
}
```

### Step 3. Write a Module Test Using All Three Mechanisms

```java
// src/test/java/com/example/shop/orders/CheckoutModuleTest.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
@ActiveProfiles("module-test")
@TestPropertySource(
    properties = "orders.test.max-quantity=5")
class CheckoutModuleTest {

    @Autowired
    CheckoutService checkout;

    @Autowired
    Environment environment;

    @Test
    void usesPropertyFromTheTestEnvironment() {
        assertThat(environment.acceptsProfiles(
            org.springframework.core.env.Profiles.of("module-test")))
            .isTrue();
        assertThat(environment.getProperty(
            "orders.test.max-quantity", Integer.class))
            .isEqualTo(5);
    }

    @Test
    void acceptsQuantityWithinConfiguredLimit() {
        assertThat(checkout.submit("SKU-1", 4))
            .isEqualTo("ACCEPTED:SKU-1");
    }

    @Test
    void rejectsQuantityAboveConfiguredLimit() {
        assertThatThrownBy(() -> checkout.submit("SKU-1", 6))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("SKU-1");
    }

    @TestConfiguration(proxyBeanMethods = false)
    @Profile("module-test")
    static class InventoryStubConfiguration {

        @Bean
        InventoryAvailability inventoryAvailability(
            @Value("${orders.test.max-quantity}") int maxQuantity) {

            return (sku, quantity) ->
                sku.startsWith("SKU-")
                    && quantity > 0
                    && quantity <= maxQuantity;
        }
    }
}
```

### Exact Analysis of the Created Context

1. `@ApplicationModuleTest` identifies `orders` as the target module and defaults to `STANDALONE`.
2. `@ActiveProfiles("module-test")` activates the profile in Spring Test's `Environment`.
3. `@TestPropertySource` adds `orders.test.max-quantity=5` scoped to this test class.
4. Spring Boot finds the nested `@TestConfiguration`; the `@Profile("module-test")` condition allows that configuration to register.
5. The `@Bean` method reads the property, creates the fake `InventoryAvailability`, and Spring injects it into the real `CheckoutService`.
6. Assertions verify the active profile, property value, and both business branches.

Therefore, having a fake bean typed as an `inventory` API **does not prove that the real `inventory` module was bootstrapped**. The test verifies `CheckoutService` logic against a simulated boundary response; it does not test the real inventory repository or adapter.

If you remove `@ActiveProfiles("module-test")` without activating the profile another way, the fake configuration is excluded by its condition. Since `CheckoutService` needs `InventoryAvailability`, the context may fail with `UnsatisfiedDependencyException`. If you remove the property without an alternative source, the `${orders.test.max-quantity}` placeholder fails to resolve and the context typically fails to instantiate the fake bean.

## 7. Property Sources Have Precedence Rules: Avoid Local vs. CI Drift

A property like `orders.test.max-quantity` may be declared simultaneously in:

- `application.yml`: default configuration.
- `application-module-test.yml`: configuration tied to the `module-test` profile.
- `@TestPropertySource(locations = "...")`: a dedicated property file for the test class.
- `@TestPropertySource(properties = "...")`: inline properties on the annotation.
- `@DynamicPropertySource`: dynamic values obtained from a test container or server.

Spring applies property source precedence rules to pick one value when keys overlap. Within Spring Test, **inline properties in `@TestPropertySource` take precedence over properties loaded from files by `@TestPropertySource` itself**, and these test properties can override ordinary application config data values. `@DynamicPropertySource` takes higher precedence than `@TestPropertySource` under Spring Test's mechanism, making it suitable for dynamically allocated addresses and ports.

Do not guess the final value when multiple sources set the same key. Observe it directly:

```java
@Autowired
Environment environment;

@Test
void readsTheEffectiveValue() {
    assertThat(environment.getProperty(
        "orders.test.max-quantity", Integer.class))
        .isEqualTo(5);
}
```

This snippet goes **inside** a test class that already has `@ApplicationModuleTest` and the appropriate assertion imports; it is not a standalone Java class.

When a test fails only in CI, inspect the effective property values and active profiles (avoiding logging secrets), and verify the configuration passed by the pipeline. Profile or property differences between environments can trigger different bean conditions, swap which adapter is initialized, or point services at the wrong address.

### Easily Overlooked Configuration Mistakes

| Scenario | Consequence |
| --- | --- |
| Mistyping `orders.test.max-quantity` as `orders.tests.max-quantity` | Required placeholder may fail to resolve; original property is not overridden |
| Providing a placeholder default | Bean starts with the default; test may pass while using the wrong config |
| Same property name appears in multiple sources | Effective value depends on precedence order |
| Also activating the `production` profile | Risks activating live adapters, scheduled jobs, or real clients |
| Importing both a fake and a production configuration | Can produce two beans of the same type/name or unintended side effects |

## 8. `@DynamicPropertySource` for Databases and Per-Run Dynamic Infrastructure

Inline properties fit fixed values. With Testcontainers, JDBC URLs, usernames, passwords, or ports may be assigned dynamically. Spring Test's `@DynamicPropertySource` lets you register values via a supplier.

Example illustrating a module integration test using PostgreSQL Testcontainers, assuming corresponding Testcontainers dependencies are configured:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
@ActiveProfiles("integration-test")
class OrdersDatabaseIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDataSource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void validatesPersistenceWithProjectFixtures() {
        // Prepare data and repositories matching the real project;
        // add assertions for reads/writes and transactions.
    }
}
```

This example illustrates **how to feed dynamic JDBC properties into `Environment`**; it is not a complete integration test yet because the test method only outlines the steps to implement against a real data model. The Testcontainers JUnit extension manages the static container's lifecycle; real code requires the Testcontainers/PostgreSQL dependencies and a compatible Docker environment.

Keep these distinctions clear:

- `@DynamicPropertySource` registers **values** computed at runtime; it does not create repository beans or run migrations.
- `BootstrapMode.DIRECT_DEPENDENCIES` expands the selected **business modules**; it does not start PostgreSQL by itself.
- `@ActiveProfiles("integration-test")` selects the **configuration profile**; it does not supply URLs or schemas.

When using a test database, verify schema, migrations, transaction rollback or cleanup, fixture data, and isolation between tests. A single query succeeding still does not prove every cross-module business rule is correct.

## 9. Combining `@ConditionalOnProperty` with Profiles

Alongside `@Profile`, Spring Boot supports conditions that toggle beans based on properties:

```java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ExternalAdapterConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "inventory.remote",
        name = "enabled",
        havingValue = "true")
    RemoteInventoryClient remoteInventoryClient() {
        return new RemoteInventoryClient();
    }
}
```

The example illustrates syntax, with `RemoteInventoryClient` as an illustrative type. When `inventory.remote.enabled=false` or the property does not satisfy the condition, this bean is not registered by that configuration. If another module requires that bean without a fallback candidate, startup can fail.

Be careful with `matchIfMissing`: if configuration sets `matchIfMissing = true`, the bean can be created even when the test sets no property. While convenient for production defaults, this can cause integration tests to hit external services inadvertently. Inspect conditions and specify explicit properties when reproducibility matters.

`@ConditionalOnProperty` and `@Profile` govern **bean registration after a configuration is selected**. They do not bypass module boundaries enforced by Spring Modulith's bootstrap mode.

## 10. Profiles and Test Configuration in Event Testing

Suppose `orders` publishes `OrderSubmitted`, and `notifications` has an email-sending listener.

In a `STANDALONE` test for `orders`:

- Use `@ActiveProfiles("module-test")` to ensure conditional test adapters/beans are activated.
- Use `@TestConfiguration` or `@MockitoBean` to supply simulated inventory/payment boundaries.
- Keep `orders` logic and `ApplicationEventPublisher` real; use Spring Modulith Test's `PublishedEvents` utility to verify that the event is published with the expected payload.

If the real listener resides in `notifications` outside the bootstrap scope, that listener does not appear automatically when the event is published. Therefore, asserting “`OrderSubmitted` was published” is **different** from asserting “the email was sent successfully”. To test the listener and messaging integration, write a test that includes the real listener bean along with the appropriate broker, email adapter, or test fixture profiles/properties.

If a profile disables the listener, an integration test can produce misleading results even when the module is selected. When debugging, check **module scope**, **active profiles**, and **property conditions** on the listener simultaneously.

## 11. Module Architecture and Context Bootstrapping Are Two Separate Checks

`@ApplicationModuleTest` can pass using a fake provided by `@TestConfiguration`, while `orders` production code still wrongly depends on `inventory`'s internal package. To check module relationships, use `ApplicationModules`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesArchitectureBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check verifies dependency rules of the application module model. It **does not need to boot a Spring Boot context to test beans**. Conversely, a module test must resolve profiles, properties, and configurations before instantiating beans and running behavioral assertions.

| Verification check | Catches | Does NOT catch automatically |
| --- | --- | --- |
| `ApplicationModules.verify()` | Inverted dependencies or cross-boundary access violations | Wrong profile, missing placeholder, broken DataSource connection |
| `@ApplicationModuleTest` + fake/mock | Target module fails to bootstrap or handles a business branch wrongly | Broken real implementation of an external collaborator |
| Module test with real dependencies / integration test | Wiring, JPA, transactions, event listeners, and integration APIs per assertions | All static dependency violations across modules |
| Checking `Environment` values | Wrong profile/property source in test context | Business rule correctness without business assertions |

Therefore, never “fix” an architecture warning by widening `BootstrapMode`, toggling another profile, or importing extra test beans. Those changes only alter the runtime context; code dependencies must be fixed at the source and verified against module rules.

## 12. Designing a Reproducible CI Quality Gate

A stable test pipeline clearly states which profiles and properties are active. A practical structure is:

1. **Architecture verification:** run `ApplicationModules.of(ShopApplication.class).verify()` to block boundary violations even when fakes let module tests pass.
2. **Module behavior tests:** run `@ApplicationModuleTest` with explicit active profiles and test properties; keep external collaborators mocked/faked when that matches the goal.
3. **Database/event integration tests:** run tests with real repositories/listeners/adapters and deterministic infrastructure via test config or containers.
4. **Configuration assertions:** for properties controlling critical branches (such as toggling an adapter), assert the effective value and selected bean in the context.
5. **Isolate sensitive environments:** never put secrets, production URLs, or real credentials in test sources; supply properties via CI environment or proper test resources.

When using many test classes with differing configurations, Spring Test can cache and reuse `ApplicationContext` for compatible setups. Changing profiles, property overrides, or test configurations produces distinct cache keys and creates additional contexts, impacting execution time. Use `@DirtiesContext` only when truly required because context state was mutated; for stateful fakes, prefer explicit resets to avoid test-order coupling.

**A genuine quality gate** does more than count green tests. Each test group should prove its assigned responsibility: module rules, module logic, or integration behavior backed by real infrastructure.

## 13. Troubleshooting Along Three Axes: Profile, Property, Configuration

When a module test fails to start or introduces unexpected beans, check in order:

1. **Target module:** Is the test class package matching the module to verify? What is the active `BootstrapMode`?
2. **Profile:** Is `@ActiveProfiles` placed on the test; which `@Profile` beans/configurations are enabled or disabled?
3. **Property source:** Does the test have `@TestPropertySource` or a matching profile file? What is the effective value for the key?
4. **Conditions:** Does the bean have `@ConditionalOnProperty`, `@ConditionalOnBean`, or other auto-configuration conditions?
5. **Test configuration:** Is the `@TestConfiguration` class static nested or top-level? If top-level, is `@Import` present?
6. **Bean collisions:** Does the fake collide in type/name with a production bean or mock override?
7. **Infrastructure:** Is the error coming from a DataSource, migration, HTTP client, or broker unconfigured for the test profile?
8. **Assertions:** Does the test aim to prove module logic or real integration? Does it exercise that exact path?

### Common Symptom Table

| Symptom | Likely check | Resolution |
| --- | --- | --- |
| `UnsatisfiedDependencyException` despite writing a fake | Fake's `@Profile` is inactive; top-level `@TestConfiguration` wasn't imported | Activate the matching profile or `@Import` the configuration |
| `Could not resolve placeholder` | Missing key, typo, or property source not loaded | Inspect `Environment`, locations, and exact key spelling |
| Test bean ignores new property value | Higher-precedence source overrides it; reading wrong property | Check effective property and overriding source |
| Unexpected real adapter bean present | Production profile/condition active; overly broad configuration imported | Constrain test config and profiles |
| Two beans of same type/name | Fake and production bean both loaded | Choose test double or real bean, or specify qualifier/override explicitly |
| Passes locally, fails in CI | Different active profiles, env vars, or Testcontainers setup | Stabilize config, data, infrastructure, and dynamic properties |
| Event published, listener does not run | Listener is in un-bootstrapped module or excluded by profile/condition | Check module scope, listener bean, and transaction/event setup |

A helpful rule of thumb is identifying **which bean is needed**, **the condition required to register it**, and **the property source driving that condition** before modifying a test. That prevents masking errors behind piles of imported configurations.

## 14. Self-Check Exercise

Suppose `CheckoutModuleTest` in `orders` uses `@ApplicationModuleTest` in `STANDALONE`. `CheckoutService` requires `InventoryAvailability` from `inventory`, and a fake is registered via a `static @TestConfiguration` annotated with `@Profile("module-test")` reading `orders.test.max-quantity`.

1. If you remove `@ActiveProfiles("module-test")`, what happens to the fake bean and why?
2. If `application-module-test.yml` sets `max-quantity: 3` while `@TestPropertySource(properties = "orders.test.max-quantity=5")` sets `5`, what value will the test typically read?
3. Does `@TestPropertySource(properties = "orders.test.max-quantity=5")` automatically activate the `module-test` profile?
4. If you extract the nested `@TestConfiguration` into a top-level `FakeInventoryConfiguration`, which explicit mechanism should you use to load it?
5. If mocking the inventory API makes the module test pass, can you conclude that the real inventory repository works and module dependencies are valid?
6. When using PostgreSQL Testcontainers with a dynamically assigned port, which annotation injects the JDBC URL into `Environment`?
7. When a listener bean in `notifications` does not run, besides checking event publication, which three configuration factors should you inspect?
8. Why combine `ApplicationModules.verify()` with module tests in CI?

**Reference answers:** (1) the fake is excluded by `@Profile` and the context may lack `InventoryAvailability`; (2) `5`, because inline test properties override regular profile config data values; (3) no; (4) `@Import(FakeInventoryConfiguration.class)`; (5) no, the test only proves logic with a fake; (6) `@DynamicPropertySource`; (7) module scope, active profile, and the listener's property/condition, plus transaction/event infrastructure; (8) one verifies architectural dependencies while the other verifies bootstrapping and runtime behavior.

**Takeaway:** When debugging `@ApplicationModuleTest`, inspect **which modules `BootstrapMode` selects, which conditions `@ActiveProfiles` activates, which values `@TestPropertySource`/`@DynamicPropertySource` provide, and how `@TestConfiguration` registers beans**. Answering those four questions keeps module tests intentionally isolated, expands to integration when truly needed, and builds CI capable of catching both dependency bugs and behavioral regressions.
