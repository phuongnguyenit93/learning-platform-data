# @ActiveProfiles and Configuration Data

An `@ApplicationModuleTest` can boot the right module and have all required Spring beans, yet still test **the wrong scenario** because configuration data is wrong. For instance, the `orders` module in production might allow up to 20 items per order, while a test wants a limit of 3 items to verify the rejection branch. If the test accidentally reads production configuration, a passing result may fail to verify the intended requirement.

Spring TestContext's `@ActiveProfiles` specifies **the profiles activated when loading the Spring `ApplicationContext` for a test**. Combined with Spring Boot Config Data (`application-test.yml`), `@TestPropertySource`, `@DynamicPropertySource`, and `@TestConfiguration`, it creates a predictable test environment without modifying production code or deployment configuration.

This lesson belongs to the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. It focuses on supplying configuration data to `@ApplicationModuleTest`, testing events, databases, integration, and placing `ApplicationModules.verify()` alongside runtime tests in CI quality gates to prevent invalid dependencies and regressions.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish `@ActiveProfiles`, `@Profile`, `@TestConfiguration`, and property sources.
2. Structure `application.yml` alongside `application-test.yml` so a property has distinct test and production values.
3. Write an `@ApplicationModuleTest` with `@ActiveProfiles("test")`, fake beans for external module dependencies, and configuration assertions.
4. Override a property for a single test class using `@TestPropertySource` without editing shared files.
5. Use `@DynamicPropertySource` when JDBC URLs or service ports are only known at runtime.
6. Explain inherited profiles, multiple profiles, property precedence, and context caching.
7. Differentiate module, event, persistence, and real-infrastructure integration tests.
8. Combine architectural verification via `ApplicationModules.verify()` with configuration/behavior tests in CI.

## 2. Three Questions That Must Be Kept Separate

| Concept | Question | Tool |
| --- | --- | --- |
| **Active profile** | "Which profiles are enabled when the test context is initialized?" | `@ActiveProfiles("test")` |
| **Property value** | "Which source provides the value for `shop.orders.max-quantity`?" | `application.yml`, `application-test.yml`, `@TestPropertySource`, `@DynamicPropertySource` |
| **Bean registration** | "Which bean implementing `StockAvailability` is present?" | `@Profile`, `@Configuration`, `@TestConfiguration`, `@MockitoBean` |

These concepts are related, not interchangeable:

- `@ActiveProfiles("test")` **activates the test profile** in Spring TestContext; by itself, it does not produce `max-quantity = 3`.
- `application-test.yml` **supplies values when the `test` profile is active**; merely having the file does not activate the profile.
- `@Profile("test")` is a condition for Spring to register a bean; it does not guarantee the bean exists only on the test classpath.
- `@TestConfiguration` brings **test-focused beans** into the context if discovered or imported properly; it does not alter module ownership.

```mermaid
flowchart TD
    T["JUnit @ApplicationModuleTest"]
    A["@ActiveProfiles('test')"]
    ENV["Spring Environment of test context"]
    CONFIG["application.yml<br/>application-test.yml<br/>property overrides"]
    BEANS["Beans + @Profile + @TestConfiguration"]
    USE["Real service receives properties and dependencies"]
    ASSERT["JUnit assertions"]
    T --> A --> ENV
    CONFIG --> ENV --> BEANS --> USE --> ASSERT
```

**Key point:** configuration data is part of the *test fixture*. For repeatable tests, you must control **both property sources and created beans**.

## 3. Sample Layout: orders, inventory, notifications

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/DatabaseStockAvailability.java
├── orders/
│   ├── OrderId.java
│   ├── OrderOperations.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/DefaultOrderOperations.java
└── notifications/
    └── internal/OrderPlacedListener.java

src/main/resources/application.yml

src/test/java/com/acme/shop/
├── ArchitectureVerificationTest.java
└── orders/
    ├── OrdersWithTestProfileTest.java
    └── OrdersWithOverrideTest.java

src/test/resources/application-test.yml
```

The application class sits at the shared root:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Under default detection, `inventory`, `orders`, and `notifications` are three application modules. The `orders` service references `inventory.StockAvailability`, creating the **`orders → inventory`** dependency edge. The `notifications` listener references events from `orders`, creating the **`notifications → orders`** edge.

```mermaid
flowchart LR
    N["notifications"] -->|"OrderPlaced"| O["orders"]
    O -->|"StockAvailability"| I["inventory"]
```

**Test goal:** keep the real `orders` service, fake the external inventory port, read the order limit via the `test` profile, and verify validation as well as `OrderPlaced` publication.

## 4. Default Data and Profile-Specific Data

Configuration for the production application:

```yaml
# src/main/resources/application.yml
shop:
  orders:
    max-quantity: 20
    publish-events: true
```

Configuration solely for tests:

```yaml
# src/test/resources/application-test.yml
shop:
  orders:
    max-quantity: 3
    publish-events: true
```

Assuming no other property source overrides them:

| Property | Without `test` profile | With `@ActiveProfiles("test")` |
| --- | --- | --- |
| `shop.orders.max-quantity` | `20` | `3` |
| `shop.orders.publish-events` | `true` | `true` |

Spring Boot supports files following the `application-{profile}.properties` or `application-{profile}.yml` convention. When a profile is activated, corresponding files are evaluated alongside default sources in the Config Data system. Profile-specific files normally override matching keys in non-profile files within the same location group.

Placing `application-test.yml` in **`src/test/resources`** puts the file on the test classpath and keeps it out of production artifacts under standard build workflows. That does not replace secrets protection: **never commit production passwords into any test file**.

### Avoid activating profiles inside profile-specific files

The following example is **invalid**:

```yaml
# DO NOT put in application-test.yml:
spring:
  profiles:
    active: test
```

In modern Spring Boot Config Data, `spring.profiles.active` and `spring.profiles.default` are only valid in **non-profile-specific** configuration documents and must not be declared in documents activated via `spring.config.activate.on-profile`. For JUnit, use `@ActiveProfiles("test")` to designate profiles.

## 5. Production Types Affected by Configuration

### 5.1. Interface of the inventory module

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

An interface in the `inventory` base package is the default public API of the closed module. The implementation `inventory.internal.DatabaseStockAvailability` is not a type `orders` should import directly.

### 5.2. API of the orders module

```java
// src/main/java/com/acme/shop/orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

```java
// src/main/java/com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderId place(String sku, int quantity);
}
```

### 5.3. Event from the orders module

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;

public record OrderPlaced(OrderId orderId, String sku) {
}
```

If the `notifications` module references the event, expose the package via a named interface:

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

### 5.4. Service receiving values via @Value

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final StockAvailability stock;
    private final ApplicationEventPublisher publisher;
    private final int maxQuantity;
    private final boolean publishEvents;

    DefaultOrderOperations(
            StockAvailability stock,
            ApplicationEventPublisher publisher,
            @Value("${shop.orders.max-quantity}") int maxQuantity,
            @Value("${shop.orders.publish-events:true}") boolean publishEvents
    ) {
        this.stock = stock;
        this.publisher = publisher;
        this.maxQuantity = maxQuantity;
        this.publishEvents = publishEvents;
    }

    @Override
    public OrderId place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        if (quantity > maxQuantity) {
            throw new IllegalArgumentException("Exceeds limit");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        OrderId id = new OrderId(UUID.randomUUID());
        if (publishEvents) {
            publisher.publishEvent(new OrderPlaced(id, sku));
        }
        return id;
    }
}
```

With `max-quantity = 3`, ordering 4 units is rejected due to the limit. With `20`, this limit check alone does not reject quantity 4. That difference comes **from context configuration**, not from changing Java code.

`@Value` is used to keep the example short. With many properties and validation needs, consider `@ConfigurationProperties` and explicit binding tests.

## 6. @ApplicationModuleTest with @ActiveProfiles("test")

`@ApplicationModuleTest` defaults to `STANDALONE` mode, bootstrapping only the module containing the test package. The `inventory` module does not need to be loaded yet, so we provide a fake `StockAvailability` bean via nested `@TestConfiguration`.

```java
// src/test/java/com/acme/shop/orders/OrdersWithTestProfileTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

@ApplicationModuleTest
@ActiveProfiles("test")
class OrdersWithTestProfileTest {

    @Autowired
    OrderOperations orders;

    @Autowired
    Environment environment;

    @TestConfiguration(proxyBeanMethods = false)
    static class StockFixture {
        @Bean
        StockAvailability stockAvailability() {
            return (sku, quantity) ->
                    "SKU-1".equals(sku) && quantity <= 100;
        }
    }

    @Test
    void readsTestProfileValues() {
        assertThat(environment.acceptsProfiles(Profiles.of("test")))
                .isTrue();
        assertThat(environment.getProperty(
                "shop.orders.max-quantity", Integer.class))
                .isEqualTo(3);
    }

    @Test
    void placesOrderAndPublishesEvent(PublishedEvents events) {
        OrderId id = orders.place("SKU-1", 2);
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id)).hasSize(1);
    }

    @Test
    void rejectsQuantityAboveTestLimit() {
        assertThrows(IllegalArgumentException.class,
                () -> orders.place("SKU-1", 4));
    }
}
```

Step by step:

1. `@ApplicationModuleTest` identifies the `orders` module from the test package.
2. `@ActiveProfiles("test")` instructs TestContext to load the context with the `test` profile.
3. Spring Boot evaluates `application.yml` and `application-test.yml`; by assumption, `max-quantity` has value **3**.
4. Nested `@TestConfiguration` creates the fake `StockAvailability` bean so the **real** `orders` service can initialize.
5. The test verifies **profile, property, business outcome, and event** — not merely `contextLoads()`.

**Do not confuse:** `@ActiveProfiles` does not create the `StockAvailability` bean. If you omit `StockFixture` without mocking or bootstrapping the dependent module, the context will lack the bean and fail.

## 7. @TestPropertySource: Overriding Within One Test Class

Suppose you still want the `test` profile, but want to allow at most **1** item in another test. You do not need to edit the shared `application-test.yml`:

```java
// src/test/java/com/acme/shop/orders/OrdersWithOverrideTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

@ApplicationModuleTest
@ActiveProfiles("test")
@TestPropertySource(properties = "shop.orders.max-quantity=1")
class OrdersWithOverrideTest {

    @Autowired
    OrderOperations orders;

    @Autowired
    Environment environment;

    @TestConfiguration(proxyBeanMethods = false)
    static class StockFixture {
        @Bean
        StockAvailability stockAvailability() {
            return (sku, quantity) -> true;
        }
    }

    @Test
    void appliesInlineOverride() {
        assertThat(environment.getProperty(
                "shop.orders.max-quantity", Integer.class))
                .isEqualTo(1);
        assertThrows(IllegalArgumentException.class,
                () -> orders.place("SKU-1", 2));
    }
}
```

Here `@ActiveProfiles("test")` selects the profile and `@TestPropertySource(properties = ...)` supplies an **inline property** with higher precedence than standard application data. Thus only this test's context receives the value 1 as specified.

Another option is a dedicated properties file:

```java
@TestPropertySource(locations = "classpath:orders-overrides.properties")
```

This requires `orders-overrides.properties` to be on the test classpath. **Do not pass a `.yml` path directly to `@TestPropertySource(locations=...)` assuming the default parser supports YAML**; if you want YAML, use Spring Boot Config Data or a compatible custom `PropertySourceFactory`.

### Scope of change is the context, not a single method

`@TestPropertySource` adjusts property sources when **the test context is built**. It does not guarantee each `@Test` method gets a new context or bean. Test methods in the same class may share singletons initialized with that property.

## 8. Precedence of Configuration Data Sources

Spring Boot has many property sources: Config Data, environment variables, system properties, test annotations, dynamic properties, launch arguments, etc. Do not memorize a simplified ranking table as if it describes every precedence rule, since results also depend on **location groups** and additional sources.

| Source | Meaning for this lesson |
| --- | --- |
| `application.yml` | Default application values |
| `application-test.yml` | Profile-specific values when `test` is active; normally overrides keys from default files in the same Config Data group |
| `@TestPropertySource(locations = "...properties")` | Supplies properties from test resources with higher precedence than regular application properties |
| `@TestPropertySource(properties = "...")` | Inline properties, higher precedence than location-based `@TestPropertySource` |
| `@DynamicPropertySource` | Runtime properties, **higher precedence than `@TestPropertySource`** |

For example, if `application-test.yml` specifies `max-quantity = 3` but the test reads `10`, inspect **which source is winning** in `Environment` instead of editing YAML files at random:

1. Is there a `@TestPropertySource` on the test class or superclass?
2. Is a `@DynamicPropertySource` registering the same key?
3. Are there test bootstrap properties, environment variables, or external Config Data configurations?
4. Are there `spring.config.location`, `spring.config.import`, or duplicate keys across multiple files?
5. Ultimately, what is the actual value of `Environment.getProperty(...)`?

## 9. @Profile Controls Bean Creation

`@ActiveProfiles` selects profiles; `@Profile` uses those profiles to **condition bean definitions**. For instance, a test configuration that should only register a clock when the `test` profile is active:

```java
// src/test/java/com/acme/shop/orders/testsupport/FixedClockTestConfiguration.java
package com.acme.shop.orders.testsupport;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;

@TestConfiguration(proxyBeanMethods = false)
@Profile("test")
public class FixedClockTestConfiguration {

    @Bean
    Clock testClock() {
        return Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);
    }
}
```

A test configuration can import this class:

```java
@ApplicationModuleTest
@ActiveProfiles("test")
@Import(FixedClockTestConfiguration.class)
class OrdersClockTest {
    // Useful if a bean actually injects Clock.
}
```

This illustration assumes the required imports are added and no second `Clock` bean causes a conflict. `@Import` brings the configuration into consideration; `@Profile("test")` determines whether beans from that configuration are registered.

**Do not treat `@Profile("test")` as production artifact protection.** If a fake `@Component @Profile("test")` lives in `src/main/java`, it is still packaged by standard production builds and can run if the `test` profile is accidentally activated. JUnit-only fakes belong in `src/test/java`.

## 10. Inheriting @ActiveProfiles and Multiple Profiles

When multiple tests need the same profile, you can declare it on a base class:

```java
package com.acme.shop.testsupport;

import org.springframework.test.context.ActiveProfiles;

@ActiveProfiles("test")
public abstract class AbstractShopTest {
}
```

Subclass test:

```java
package com.acme.shop.orders;

import com.acme.shop.testsupport.AbstractShopTest;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersInheritedProfileTest extends AbstractShopTest {
    // Inherits the "test" profile by default.
}
```

If the subclass declares an additional annotation:

```java
@ActiveProfiles("integration")
class OrdersIntegrationTest extends AbstractShopTest {
}
```

then `integration` can be **combined with** the inherited `test`; the new annotation does not automatically erase the superclass value. When you need to replace it:

```java
@ActiveProfiles(profiles = "integration", inheritProfiles = false)
class OrdersIntegrationTest extends AbstractShopTest {
}
```

These snippets illustrate test class configuration; add bootstrap annotations and imports per your project structure when using them for real.

### Two profiles active simultaneously

```java
@ActiveProfiles({"test", "postgres"})
```

When using multiple profiles, both `application-test.yml` and `application-postgres.yml` may be evaluated. Spring Boot has ordering and location-group override rules, but **do not assume one profile always wins over every property source**. Assert critical values to eliminate ambiguity.

### Is @ActiveProfiles the same as SPRING_PROFILES_ACTIVE?

Not quite. Spring TestContext uses `@ActiveProfiles` to determine active profiles when a test class declares that annotation, rather than simply taking `spring.profiles.active` from the system/environment. If you want the CI environment to determine profiles instead of the annotation, use an explicit customization mechanism such as `ActiveProfilesResolver` and test that behavior.

## 11. @DynamicPropertySource for Runtime Values

Database addresses started by Testcontainers, random HTTP ports, or message broker URLs may only be known **once the integration test starts**. These should not be hard-coded into `application-test.yml`.

Example module test with PostgreSQL Testcontainers:

```java
// Skeleton example: requires full infrastructure, schema, and test dependencies.
package com.acme.shop.orders;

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
@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
@ActiveProfiles("integration")
class OrdersWithPostgresIntegrationTest {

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
    void moduleContextLoadsWithDatabase() {
        // Add assertions for actual repositories/transactions.
    }
}
```

**This is a skeleton, not a standalone runnable test.** The project needs the PostgreSQL JDBC driver, Testcontainers/JUnit, a container runtime, JPA/DataSource dependencies, schema/migrations, and matching production beans. `DIRECT_DEPENDENCIES` may also load `inventory` if it is a direct dependency of `orders`.

`@ActiveProfiles("integration")` only selects the profile; it **does not know the container's random port**. `@DynamicPropertySource` registers suppliers providing URL, username, and password at runtime and has higher precedence than `@TestPropertySource`.

If sharing `@DynamicPropertySource` from a superclass while containers/endpoints differ between subclasses, watch out for context caching. You may need to adjust the design or selectively use `@DirtiesContext` to avoid reusing a context with stale data source settings.

## 12. Database Testing by Objective

Many projects name the `test` profile for fast module tests and `integration` for database or external service tests. **These names are project conventions**, not automatic Spring features.

| Goal | Suitable fixture | Do not conclude |
| --- | --- | --- |
| Validation and limits of `orders` | `test` + fake `StockAvailability` | That `inventory` JPA is tested |
| Repositories and constraints of `orders` | Real test database, matching schema/migrations | That a fake repository proves SQL is right |
| `orders → inventory` integration | `DIRECT_DEPENDENCIES` and an appropriate test backend | That mocks alone verified real integration |
| Post-commit event listeners | Real transaction commit and observing side effects | That rollback tests fully exercise `AFTER_COMMIT` |
| Package boundaries and cycles | `ApplicationModules.verify()` | That database profiles affect static analysis results |

A `@Transactional` test normally rolls back when the method finishes. `@TransactionalEventListener(phase = AFTER_COMMIT)` may not run without an actual commit. To test post-commit handling, design integration tests that trigger real commits and verify events/side effects.

## 13. Event Testing and Property Flags

The `shop.orders.publish-events` property in the example controls whether the service publishes `OrderPlaced`. In `application-test.yml`, we set `publish-events: true` and verify:

```java
@Test
void publishesAnEventWithTheTestProfile(PublishedEvents publishedEvents) {
    OrderId id = orders.place("SKU-1", 1);

    assertThat(publishedEvents.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, id)).hasSize(1);
}
```

This is an **additional method** for `OrdersWithTestProfileTest` in section 6. `PublishedEvents` confirms the `orders` producer published the event in the test context; it **does not prove** the `notifications` module received and handled it. For consumers or asynchronous events, use dedicated module tests, `Scenario`, or appropriate integration tests.

If `publish-events` is turned off in the test environment and the test does not assert it, the test can skip the exact business branch it was meant to protect. Therefore:

1. Verify which profiles are active.
2. Verify the relevant property values.
3. Call the real use case and assert the event payload.
4. For listeners, test event delivery, commits, and handling outcomes at the appropriate integration level.

## 14. Profiles Do Not Alter Spring Modulith Architecture

In Java code, `orders` still imports `inventory.StockAvailability`. Using a fake bean under the `test` profile **does not remove the `orders → inventory` edge** from the module graph.

`@ActiveProfiles` does not grant permission to use `inventory.internal` types, does not break dependency cycles, and does not change `allowedDependencies`.

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void findsTheRequiredModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("notifications").isPresent());
    }

    @Test
    void verifiesArchitecturalRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Restricting dependencies on the `orders` module:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

`verify()` checks core structural rules: no cyclic dependencies, no access to internal APIs of other modules in the closed model, and compliance with `allowedDependencies` when declared.

**Distinguish the two assurances:** `verify()` does not check order quantity limits or connection strings; a passing test under the `test` profile does not prove all production imports are valid. Both test groups should run in CI.

## 15. Context Cache and Unchanging Configuration Across Test Methods

Spring TestContext caches `ApplicationContext` instances based on configuration. Factors such as active profiles, `@TestPropertySource`, configuration classes, or bean overrides determine context reuse.

```text
OrdersWithTestProfileTest
  @ActiveProfiles("test")
  --> Context A: maxQuantity = 3

OrdersWithOverrideTest
  @ActiveProfiles("test")
  @TestPropertySource(maxQuantity = 1)
  --> Context B: maxQuantity = 1
```

Due to different configurations, the two tests typically use separate cache entries. However, **methods within the same test class may share singletons and the context**. Do not mutate `Environment` between methods expecting `@Value` in already-created beans to automatically pick up the new value.

For repeatable tests:

- Declare fixed properties per test class.
- Use stateless fakes, or reset state in `@BeforeEach`.
- Do not rely on arbitrary profiles from individual developers' IDEs.
- For dynamic parameters, control infrastructure lifecycle and `@DynamicPropertySource`.
- Avoid mutating global system properties across parallel tests.
- Only use `@DirtiesContext` when a distinct context is truly required; it carries high cost.

## 16. Sensitive Configuration and CI

Certain values **must not be stored in Git**, even if the file name contains `test`:

| Data | How to handle |
| --- | --- |
| Production passwords/credentials | Keep out of test resources; use isolated test environments and appropriately scoped secrets |
| Container JDBC URL/port | Use `@DynamicPropertySource` or compatible integration mechanisms |
| Third-party API tokens | Fake endpoints/mock servers; real tests only with controlled test credentials |
| Real customer data | Use synthetic data |
| Limits and feature flags for testing logic | Can be placed in `application-test.yml` and explicitly asserted |

Never treat `@ActiveProfiles("test")` as a security boundary. It does not prevent connecting to production if a datasource URL is misconfigured; tests should verify the actual backend in use.

## 17. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `application-test.yml` has no effect | `test` is not active or file is missing from classpath | Check `@ActiveProfiles` and `src/test/resources` |
| Limit reads as 20 instead of 3 | Profile inactive or overridden by another property source | Assert `Environment` and trace precedence |
| `@TestPropertySource` does not override as expected | Wrong key or `@DynamicPropertySource` holds a higher-precedence value | Check key and dynamic sources |
| Cannot read YAML file in `@TestPropertySource(locations=...)` | Default parser does not support YAML directly | Use Config Data or a custom factory |
| Test activates both `test` and `integration` | Profile inherited from superclass | Check `inheritProfiles` and active profile list |
| Missing `StockAvailability` bean | Profile supplies data but does not create the bean | Use `@TestConfiguration`, `@MockitoBean`, or bootstrap dependent modules |
| Test accidentally hits real database | Wrong profile/URL config or overly broad bootstrap | Assert datasource backend and choose the right scope |
| Test A affects Test B | Cached mutable singleton/fake or global properties | Reset state; configure per class |
| Post-commit listener does not run | Test rolls back or transaction differs from production | Write a proper committing test |
| Runtime test passes yet `verify()` fails | Production relationship violates module API/`allowedDependencies` | Fix imports/contracts, not just profiles |

### Diagnostic workflow

1. Check the test package and `@ApplicationModuleTest` mode.
2. Check `Environment.getActiveProfiles()` and the resolved property values.
3. Inspect Config Data files, `@TestPropertySource`, and overriding sources.
4. Check which beans use `@Profile`, `@TestConfiguration`, or mock overrides.
5. Verify the test runs against the intended database, broker, event publisher, and transaction behavior.
6. Check whether inherited profiles or context caching cause unintended interactions.
7. Run business tests alongside `ApplicationModules.verify()`.

## 18. CI Quality Gate

A minimal pipeline should retain both structural tests and runtime tests:

```mermaid
flowchart TD
    P["Pull request"] --> B["Compile + architecture tests"]
    B --> V{"ApplicationModules.verify() passes?"}
    V -->|"No"| F["Block merge"]
    V -->|"Yes"| M["Module test<br/>@ActiveProfiles('test')"]
    M --> C{"Profile, properties, behavior valid?"}
    C -->|"No"| F
    C -->|"Yes"| I["Event / database / integration tests"]
    I --> D{"Required tests pass?"}
    D -->|"No"| F
    D -->|"Yes"| OK["Allow merge per workflow"]
```

Illustrative commands for a project with configured build:

```bash
# Maven Wrapper:
./mvnw test

# Or Gradle Wrapper:
./gradlew test
```

If integration tests, Testcontainers, or migration tests run in separate tasks, CI must include those required tasks. The commands above are **illustrative examples only** and are not executed during lesson authoring.

| Condition to safeguard | Recommended assertion |
| --- | --- |
| `test` profile is selected | `environment.acceptsProfiles(Profiles.of("test"))` |
| Property comes from test data | `max-quantity == 3` |
| Rejection branch works | Ordering 4 units throws the designed exception |
| Event is published | `PublishedEvents` contains matching `OrderPlaced` |
| Repository persists properly | Integration test with appropriate DB and transaction |
| Module boundaries are valid | `ApplicationModules.of(...).verify()` |

## 19. Practice Exercise: Predicting Which Property Source Wins

Suppose a ticketing system has modules `booking`, `payment`, and `notifications`. `booking` reads `ticket.booking.max-seats` and `ticket.booking.publish-events`.

```yaml
# src/main/resources/application.yml
ticket:
  booking:
    max-seats: 8
    publish-events: true
```

```yaml
# src/test/resources/application-test.yml
ticket:
  booking:
    max-seats: 2
    publish-events: true
```

Test placed in the `booking` package:

```java
@ApplicationModuleTest
@ActiveProfiles("test")
@TestPropertySource(properties = "ticket.booking.max-seats=1")
class BookingLimitTest {
    // Assumes a fake PaymentGateway bean
    // and real service reading ticket.booking.max-seats.
}
```

### Questions

1. Assuming no higher-precedence source exists, what value of `max-seats` does this test read? Why?
2. If you remove `@TestPropertySource` while keeping `@ActiveProfiles("test")`, what is the value?
3. If the `test` profile is not activated and only `application-test.yml` exists, is that file loaded automatically?
4. Does `@ActiveProfiles("test")` automatically provide the `payment.PaymentGateway` bean in a `STANDALONE` test?
5. A base class declares `@ActiveProfiles("integration")`, and a subclass declares `@ActiveProfiles("test")`. By default, which profiles can be active?
6. To use only `test` without inheriting `integration`, which annotation attributes are needed?
7. If `@DynamicPropertySource` registers `ticket.booking.max-seats=4`, which value wins against `@TestPropertySource`?
8. Does a passing `PublishedEvents` test prove the `notifications` module handled the event properly?
9. If `booking` imports `payment.internal.HttpPaymentGateway`, does the `test` profile make that import valid?
10. Outline a CI quality gate to catch configuration errors, architectural boundary violations, and data/event regressions.

### Answers

1. **1**, because inline properties in `@TestPropertySource` have higher precedence than standard Config Data.
2. **2**, because the `test` profile brings `application-test.yml` into configuration.
3. **No**, profile-named files require the corresponding profile to be active (under standard loading rules).
4. **No**. Profiles select configuration data and bean conditions, whereas `STANDALONE` scope does not load the `payment` module; a fake/mock or another bootstrap mode is needed.
5. Both `integration` and `test` can be active due to profile inheritance.
6. `@ActiveProfiles(profiles = "test", inheritProfiles = false)` on the subclass.
7. **4**, because `@DynamicPropertySource` has higher precedence than `@TestPropertySource`.
8. **Not yet**. It only proves the producer published; the consumer needs its own test.
9. **No**. Importing internal types still violates module boundaries in the closed model; fix the code and run `verify()`.
10. Combine `ApplicationModules.verify()` + module presence assertions, `@ApplicationModuleTest` checking profiles/properties/behavior, and event, DB, and transaction integration tests with appropriate test infrastructure.

### Advanced Practice

Create three independent test classes: (A) `@ActiveProfiles("test")` using limit 2; (B) the same profile plus `@TestPropertySource` using limit 1; (C) `@ActiveProfiles("integration")` + `@DynamicPropertySource` reading a PostgreSQL container URL. Compare why you should not mutate `Environment` between methods of the same context after services have already been instantiated.

## 20. Checklist

- [ ] Test class resides in the package of the module under test.
- [ ] `@ActiveProfiles` explicitly sets profiles for tests needing determinism.
- [ ] `application-test.yml` is on the test classpath and contains no production secrets.
- [ ] `spring.profiles.active` is not placed in profile-specific files.
- [ ] Critical property values and corresponding behaviors are asserted.
- [ ] `@TestPropertySource` is used for test-scoped overrides; do not assume the default parser reads YAML.
- [ ] `@DynamicPropertySource` is used for runtime container/infrastructure values.
- [ ] Profile inheritance, multiple profiles, and Config Data precedence are accounted for.
- [ ] Fake beans for dependent modules are provided properly without conflicting with real beans.
- [ ] Real publisher is retained when checking `PublishedEvents`.
- [ ] Database and transaction tests do not fake out the exact parts requiring verification.
- [ ] `ApplicationModules.verify()` alongside required module/integration tests run in CI.
- [ ] Test configuration does not depend on arbitrary profiles/secrets on developer or CI machines.

**Key takeaway:** `@ActiveProfiles` determines **the profiles of the Spring Test `ApplicationContext`**; `application-test.yml`, `@TestPropertySource`, and `@DynamicPropertySource` determine **configuration data**; `@Profile` and `@TestConfiguration` control **which beans are created**. All of them serve test runtime and **do not alter Spring Modulith architectural boundaries**. Always combine `@ApplicationModuleTest` and event/database tests with `ApplicationModules.verify()` in CI.

## References

- [Spring Framework — Environment Profiles in TestContext](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/env-profiles.html)
- [Spring Framework — @ActiveProfiles](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-activeprofiles.html)
- [Spring Framework — Test Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/property-sources.html)
- [Spring Framework — Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
