# @TestPropertySource and Test Properties

In a Spring Modulith application, an `@ApplicationModuleTest` can boot the right module and inject all required Spring beans, yet still test **under the wrong conditions** if configuration properties differ from what is expected. For example, the `orders` module might allow at most two items in a boundary test, while the application's default configuration sets a limit of ten items. Without controlling `shop.orders.limit`, a test asserting that "ordering three items must be rejected" may produce wrong results or accidentally depend on the CI runner's configuration.

**Spring Framework TestContext**'s `@TestPropertySource` lets you declare **inline properties or `.properties` files dedicated to a single test class**. Those values are placed into the **`Environment` of the test `ApplicationContext`**, typically with higher precedence than standard application configuration. It works seamlessly with `@ActiveProfiles`, `@TestConfiguration`, and `@ApplicationModuleTest`, yet **does not replace** module selection, does not alter production architecture, and does not automatically test databases or events.

This lesson belongs to the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The goal is to control test data so modules can be tested under deterministic conditions, use `ApplicationModules.verify()` to preserve dependency rules, and combine module tests, event tests, database/integration tests, and CI quality gates to prevent regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State clearly what `@TestPropertySource` adds to the Spring Test `Environment` and what its scope of effect is.
2. Write properties directly via `properties = {...}` and read values using `@Value` or `Environment`.
3. Load data from `src/test/resources/*.properties` via `locations` or its `value` alias.
4. Explain the precedence order among application files, profile files, `@TestPropertySource(locations)`, `@TestPropertySource(properties)`, and `@DynamicPropertySource`.
5. Recognize that leaving `@TestPropertySource` **without attributes** triggers default file discovery.
6. Control `inheritLocations`, `inheritProperties`, and repeated annotation declarations when a test has a superclass.
7. Distinguish `@TestPropertySource` from `@ActiveProfiles`, `@TestConfiguration`, `@Profile`, and Testcontainers dynamic configuration.
8. Create `@ApplicationModuleTest` tests that use test configuration while still verifying events, databases, and architectural boundaries independently.

## 2. What Does @TestPropertySource Solve?

Annotation to import:

```java
import org.springframework.test.context.TestPropertySource;
```

Two basic usages:

```java
// Option A: supply inline values directly on the test class.
@TestPropertySource(properties = {
    "shop.orders.limit=2",
    "shop.orders.publish-events=true"
})
class OrdersInlinePropertiesTest {
}

// Option B: read values from a .properties file on the test classpath.
@TestPropertySource(
    locations = "classpath:/orders-strict.properties"
)
class OrdersFilePropertiesTest {
}
```

These are **two annotation declaration snippets**; in a real project, each class also needs `@ApplicationModuleTest` or a corresponding Spring Test configuration. `@TestPropertySource` is processed by Spring TestContext through a compatible `SmartContextLoader`; Spring Modulith's `@ApplicationModuleTest` uses the appropriate Spring Test infrastructure for these module integration tests.

| Test author's intent | Appropriate mechanism |
| --- | --- |
| A specific test needs limit equal to 2 | `@TestPropertySource(properties = "shop.orders.limit=2")` |
| Multiple keys belonging to one test scenario | `@TestPropertySource(locations = "classpath:/orders-strict.properties")` |
| A shared set of values for all tests with profile `test` | `@ActiveProfiles("test")` + `application-test.yml` |
| Registering a fake `StockAvailability` | `@TestConfiguration` + `@Bean` |
| Registering a JDBC URL provided when a container starts | `@DynamicPropertySource` |
| Checking packages/modules and dependency relationships | `ApplicationModules.of(...).verify()` |

**A property is data; a bean is an object; an application module is an architectural boundary.** Using `@TestPropertySource` does not create beans, replace beans, or create application modules.

## 3. Running Example: orders Depends on inventory

The retail application has three modules:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/
│       └── DatabaseStockAvailability.java
├── orders/
│   ├── OrderOperations.java
│   ├── OrderId.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       └── DefaultOrderOperations.java
└── notifications/
    └── internal/
        └── OrderPlacedListener.java

src/main/resources/
└── application.yml

src/test/java/com/acme/shop/
├── ArchitectureVerificationTest.java
└── orders/
    ├── OrdersInlinePropertiesTest.java
    ├── OrdersFilePropertiesTest.java
    ├── OrdersCombinedPropertiesTest.java
    └── OrdersDynamicDatabaseTest.java

src/test/resources/
├── application-test.yml
├── orders-strict.properties
└── orders-standard.properties
```

Application class:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Under default detection, the direct subpackages under `com.acme.shop` become three application modules: `orders`, `inventory`, `notifications`.

```mermaid
flowchart LR
    N["notifications"] -->|"OrderPlaced"| O["orders"]
    O -->|"StockAvailability"| I["inventory"]
```

`orders` code references the `inventory.StockAvailability` interface, creating the **`orders → inventory`** dependency edge. `notifications`'s listener references `orders`'s `OrderPlaced` event, creating the **`notifications → orders`** edge. Test properties **do not alter these edges**; they only alter the data used by Spring beans.

## 4. Default and Profile-Based Application Configuration

Default configuration file:

```yaml
# src/main/resources/application.yml
shop:
  orders:
    limit: 10
    publish-events: true
```

File for the `test` profile:

```yaml
# src/test/resources/application-test.yml
shop:
  orders:
    limit: 4
    publish-events: true
```

Based on the configuration above, assuming no higher-precedence source:

| Case | `shop.orders.limit` |
| --- | ---: |
| Default application configuration | 10 |
| Spring Test context with `@ActiveProfiles("test")` | 4 |
| Test additionally annotated with `@TestPropertySource(properties = "shop.orders.limit=2")` | 2 |

**`@ActiveProfiles` selects profiles**; `application-test.yml` supplies profile-specific values; `@TestPropertySource` declares a test-scoped source taking higher precedence than standard application configuration files.

There is no need to edit `application-test.yml` every time a test wants to check a different limit. Constantly modifying shared values affects other tests and makes it hard to tell which scenario is being safeguarded.

## 5. Production Classes of the Example

### 5.1. Inventory port belonging to the inventory module

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

This interface sits in `inventory`'s **base package**, making it the default public API of the closed module. The `inventory.internal.DatabaseStockAvailability` implementation may access a database, yet `orders` should only use the public interface.

### 5.2. Orders API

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

### 5.3. Business event

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;

public record OrderPlaced(OrderId orderId, String sku, int quantity) {
}
```

If `notifications` references the event, expose the subpackage:

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

### 5.4. Real service reading properties from Environment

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
    private final int limit;
    private final boolean publishEvents;

    DefaultOrderOperations(
            StockAvailability stock,
            ApplicationEventPublisher publisher,
            @Value("${shop.orders.limit}") int limit,
            @Value("${shop.orders.publish-events:true}") boolean publishEvents
    ) {
        this.stock = stock;
        this.publisher = publisher;
        this.limit = limit;
        this.publishEvents = publishEvents;
    }

    @Override
    public OrderId place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order data");
        }
        if (quantity > limit) {
            throw new IllegalArgumentException("Exceeds maximum quantity");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        OrderId id = new OrderId(UUID.randomUUID());
        if (publishEvents) {
            publisher.publishEvent(new OrderPlaced(id, sku, quantity));
        }
        return id;
    }
}
```

This is a simplified implementation without persisting orders or managing transactions. Therefore, the following tests prove **limits, stock checks, and event publication**, and do **not** prove JPA mappings, stock deduction, or committed transactions.

With `limit=2`, a request to order 3 items is rejected immediately at validation; with `limit=10`, that request passes the limit check alone. This shows the property is a **real input** to production logic, not merely a string for tests to assert.

## 6. @TestPropertySource(properties = ...): Inline Values

Place the test in package `com.acme.shop.orders` so `@ApplicationModuleTest` selects the `orders` module. The default `STANDALONE` mode does not bootstrap the entire `inventory` module, so we supply a fake `StockAvailability` via nested `@TestConfiguration`.

```java
// src/test/java/com/acme/shop/orders/OrdersInlinePropertiesTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

@ApplicationModuleTest
@ActiveProfiles("test")
@TestPropertySource(properties = {
    "shop.orders.limit=2",
    "shop.orders.publish-events=true"
})
class OrdersInlinePropertiesTest {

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
    void usesInlinePropertyInsteadOfProfileDefault() {
        assertThat(environment.getProperty(
                "shop.orders.limit", Integer.class))
                .isEqualTo(2);
    }

    @Test
    void placesTwoProductsAndPublishesEvent(
            PublishedEvents publishedEvents) {
        OrderId id = orders.place("SKU-1", 2);

        assertThat(publishedEvents.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id)).hasSize(1);
    }

    @Test
    void rejectsThreeProducts() {
        assertThrows(IllegalArgumentException.class,
                () -> orders.place("SKU-1", 3));
    }
}
```

### Why does the test read the value 2?

1. `@ActiveProfiles("test")` activates the `test` profile, so `application-test.yml` sets `limit=4`.
2. `@TestPropertySource(properties = ...)` supplies `limit=2` as an **inline test property**.
3. Spring TestContext places the inline property source into `Environment` with higher precedence than properties from standard Config Data.
4. The real `DefaultOrderOperations` receives `limit=2` in its constructor via `@Value`.
5. Asserting on `Environment` and asserting on business behavior together confirm the test runs with the intended data.

**Do not assert only `Environment`.** If the service accidentally stopped using `shop.orders.limit`, the property would still equal 2 while the business rule would be broken. You need both **property assertions and behavioral assertions**.

### What to note about inline syntax?

Spring Framework supports formats matching Java `.properties`, for example:

```java
@TestPropertySource(properties = {
    "shop.orders.limit=2",
    "shop.orders.publish-events:true",
    "shop.orders.channel email"
})
```

In practice, **stick to one convention**, such as `key=value` only, to keep code reviews clean and cache keys stable. Inconsistent whitespace changes can produce distinct test metadata even when parsed values are identical.

For multiple properties, put strings as array elements as shown. Modern Spring Framework versions also allow text blocks, though string array syntax works broadly across Java baselines.

## 7. @TestPropertySource(locations = ...): Reading .properties Files

When a test scenario has many parameters, a separate file is usually easier to maintain than a long annotation.

Create:

```properties
# src/test/resources/orders-strict.properties
shop.orders.limit=1
shop.orders.publish-events=true
```

Then use it:

```java
// src/test/java/com/acme/shop/orders/OrdersFilePropertiesTest.java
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
@TestPropertySource(
    locations = "classpath:/orders-strict.properties"
)
class OrdersFilePropertiesTest {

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
    void usesPropertiesFile() {
        assertThat(environment.getProperty(
                "shop.orders.limit", Integer.class))
                .isEqualTo(1);

        assertThrows(IllegalArgumentException.class,
                () -> orders.place("SKU-1", 2));
    }
}
```

This creates **a test-scoped property source** declared by location. Under Spring Framework's mechanism, `locations` supports `.properties` and `.xml` files via standard `java.util.Properties`, and can use a custom factory for other formats in supported versions.

### classpath: paths and relative paths

| Syntax | Meaning |
| --- | --- |
| `classpath:/orders-strict.properties` | From the test classpath root |
| `classpath:/com/acme/shop/orders/orders-strict.properties` | Specific location under a classpath package |
| `orders-strict.properties` | Path can be interpreted **relative to the test class's package** when given as a relative resource path |
| `value = "classpath:/orders-strict.properties"` | Alias for `locations` |

If you use `locations = "classpath:/orders-strict.properties"`, placing the file at `src/test/resources/orders-strict.properties` is clear and unambiguous. Do not rely on relative paths without knowing which package they resolve against.

### Multiple files can be used

```java
@TestPropertySource(locations = {
    "classpath:/orders-standard.properties",
    "classpath:/orders-strict.properties"
})
```

Files are registered in declaration order, and later sources can override duplicate keys from earlier sources. To avoid surprises, keep files focused on clear responsibilities (e.g., defaults and strict overrides), and assert the effective values of critical keys.

## 8. Combining locations and properties in the Same Annotation

`@TestPropertySource` supports using `locations` and `properties` **simultaneously**:

```properties
# src/test/resources/orders-standard.properties
shop.orders.limit=5
shop.orders.publish-events=true
shop.orders.channel=email
```

A test wants to keep channel and event policy from the file while changing the limit to 3:

```java
// Annotation fragment on an @ApplicationModuleTest class.
@TestPropertySource(
    locations = "classpath:/orders-standard.properties",
    properties = "shop.orders.limit=3"
)
```

When no `@DynamicPropertySource` registers the same key, the limit value is **3**, not 5. **Inline `properties` have higher precedence than properties from `locations`**. This lets you share a base file across scenarios while overriding very few individual keys.

| Source | `shop.orders.limit` value | Effective outcome |
| --- | ---: | --- |
| `application.yml` | 10 | Overridden |
| `application-test.yml` | 4 | Overridden |
| `orders-standard.properties` via `locations` | 5 | Overridden |
| `@TestPropertySource(properties = "...=3")` | 3 | **Selected** |

**Note:** the precedence difference here is the rule specific to `@TestPropertySource`. When adding multiple Config Data or dynamic property sources, review the actual order rather than treating this table as a list of all Spring `PropertySource`s.

## 9. Omitting locations/properties: Default File Auto-Discovery

A behavior that often surprises developers:

```java
@ApplicationModuleTest
@TestPropertySource
class OrdersDefaultFileTest {
}
```

When the annotation is **completely empty**, Spring TestContext attempts to locate a default `.properties` file based on the test class name and package. For class:

```text
com.acme.shop.orders.OrdersDefaultFileTest
```

the expected default path is:

```text
classpath:com/acme/shop/orders/OrdersDefaultFileTest.properties
```

Meaning the file must exist at:

```text
src/test/resources/com/acme/shop/orders/OrdersDefaultFileTest.properties
```

If that default file does not exist, context loading can throw **`IllegalStateException`** because no default property resource was found.

**An empty `@TestPropertySource` does not mean "override nothing and ignore."** If you do not need a default properties file, **omit the annotation** rather than leaving an empty one accidentally.

This behavior differs from `@ActiveProfiles("test")`: having `application-test.yml` is unrelated to the class-named path that an empty `@TestPropertySource` looks for.

## 10. Does @TestPropertySource Inherit Superclass Configuration?

Yes. Under Spring TestContext, the two declaration groups have separate inheritance flags:

- `inheritLocations`: inherits **file locations** from the superclass/enclosing test.
- `inheritProperties`: inherits **inline property strings** from the superclass/enclosing test.

By default **both are `true`**. Example:

```java
// Example illustrating test class structure.
@TestPropertySource(
    locations = "classpath:/orders-standard.properties",
    properties = "shop.orders.publish-events=true"
)
abstract class BaseOrdersTest {
}
```

Subclass:

```java
@ApplicationModuleTest
@TestPropertySource(properties = "shop.orders.limit=1")
class OrdersStrictSubclassTest extends BaseOrdersTest {
}
```

Expected configuration model:

- Inherits `orders-standard.properties` from the base class.
- Inherits the inline property `publish-events=true`.
- Adds the inline property `limit=1` from the subclass.
- On duplicate keys, subclass declarations can override inherited values.

### Replacing only inline properties from the base class

```java
@TestPropertySource(
    properties = "shop.orders.limit=2",
    inheritProperties = false
)
class OrdersNoInheritedInlineTest extends BaseOrdersTest {
}
```

Here `locations` are still inherited, while **inline properties from the superclass are not inherited** into the new configuration.

### Replacing both inherited files and inline properties

```java
@TestPropertySource(
    locations = "classpath:/orders-strict.properties",
    properties = "shop.orders.publish-events=false",
    inheritLocations = false,
    inheritProperties = false
)
class OrdersIndependentPropertiesTest extends BaseOrdersTest {
}
```

These two flags prevent a subclass from accidentally sharing the base test's files or properties. The class snippets in this section are **annotation illustrations**, without providing the dependent `StockAvailability` bean or test methods; when implementing, pair them with the right module bootstrap and fixture.

**Do not set `inheritLocations=false` thinking it also disables `inheritProperties`**: they are two independent mechanisms.

## 11. Repeated Annotations and Composed Annotations

`@TestPropertySource` is a **repeatable annotation**, so it can appear multiple times on a test class. Sources from later declarations can override same-named keys from earlier declarations per TestContext rules.

```java
@TestPropertySource(
    locations = "classpath:/orders-standard.properties"
)
@TestPropertySource(
    properties = "shop.orders.limit=2"
)
class OrdersRepeatedPropertySourceTest {
}
```

Spring Test also allows **composed annotations**, such as a team-internal meta-annotation carrying `@TestPropertySource` to reuse test conventions. When multiple sources are declared both directly and via meta-annotations, **direct declarations on the test class take precedence over meta-annotations** for overlapping values.

However, as inheritance layers and meta-annotations grow, determining which source wins becomes hard to read. **Avoid building an annotation "maze" just to share a property.** A few `.properties` files or one clearly named test annotation is usually easier to maintain.

### Why shouldn't you casually vary how a property is formatted?

```java
@TestPropertySource(properties = "shop.orders.limit=2")

// Property semantics may be similar:
@TestPropertySource(properties = "shop.orders.limit = 2")
```

Even though parsed values may be equivalent, **different test configuration metadata strings** can cause Spring TestContext to compute different cache keys. Standardizing formatting optimizes caching and avoids puzzling differences across test classes.

## 12. YAML Files with @TestPropertySource: Different from Config Data

A common mistake:

```java
// Do not assume YAML is read by the default factory by default.
@TestPropertySource(locations = "classpath:/orders-case.yml")
```

`@TestPropertySource`'s default factory supports resources in standard `java.util.Properties` formats, including `.properties` and `.xml`. It **does not automatically interpret YAML** via Spring Boot's `application-test.yml` mechanism.

There are two directions:

1. **Prefer simplicity:** use `application-test.yml` with `@ActiveProfiles("test")` when you want profile-based configuration in YAML.
2. **When `@TestPropertySource` truly must read YAML:** Spring Framework **6.1+** supports the `factory` attribute to specify a custom `PropertySourceFactory`.

YAML example:

```yaml
# src/test/resources/orders-case.yml
shop:
  orders:
    limit: 2
    publish-events: true
```

Example custom factory for tests:

```java
// src/test/java/com/acme/shop/testsupport/YamlTestPropertySourceFactory.java
package com.acme.shop.testsupport;

import java.io.IOException;
import java.util.Objects;
import java.util.Properties;
import org.springframework.beans.factory.config.YamlPropertiesFactoryBean;
import org.springframework.core.env.PropertiesPropertySource;
import org.springframework.core.env.PropertySource;
import org.springframework.core.io.support.EncodedResource;
import org.springframework.core.io.support.PropertySourceFactory;

public final class YamlTestPropertySourceFactory
        implements PropertySourceFactory {

    @Override
    public PropertySource<?> createPropertySource(
            String name,
            EncodedResource resource
    ) throws IOException {
        YamlPropertiesFactoryBean yaml = new YamlPropertiesFactoryBean();
        yaml.setResources(resource.getResource());

        Properties properties =
                Objects.requireNonNull(yaml.getObject());

        String sourceName = name != null
                ? name
                : "orders-test-yaml";

        return new PropertiesPropertySource(sourceName, properties);
    }
}
```

Declaration on the test:

```java
@TestPropertySource(
    locations = "classpath:/orders-case.yml",
    factory = YamlTestPropertySourceFactory.class
)
```

In real use, import the factory class and appropriate test annotations. The `factory` attribute requires Spring Framework 6.1+; verify against your project's Spring Boot/Framework version. If there are only a few keys and YAML is unnecessary, **a `.properties` file or inline `properties` is simpler**.

## 13. Comparing @TestPropertySource, @ActiveProfiles, and @DynamicPropertySource

| Tool | Selects profile? | Adds values to Environment? | Best suited for |
| --- | --- | --- | --- |
| `@ActiveProfiles("test")` | **Yes** | Not directly; enables Config Data evaluation / profile conditions | Selecting overall test mode |
| `application-test.yml` | No | Yes when `test` profile is active | Shared default test configuration |
| `@TestPropertySource(locations=...)` | No | **Yes** from properties file | Scenarios with many static keys |
| `@TestPropertySource(properties=...)` | No | **Yes** from inline strings | A few specific overrides |
| `@DynamicPropertySource` | No | **Yes** from runtime suppliers | JDBC URLs/random ports/containers |
| `@TestConfiguration` | No | Can configure beans, primarily adds bean definitions | Fake dependencies or fixtures |

**Key precedence order:**

1. `application.yml` and `application-test.yml` belong to Spring Boot Config Data, with specific profile/location rules.
2. Files loaded via `@TestPropertySource(locations)` have higher precedence than standard application property sources.
3. `@TestPropertySource(properties)` has higher precedence than `locations`.
4. `@DynamicPropertySource` has higher precedence than `@TestPropertySource`.

This is the **precedence relationship among the sources covered in this lesson**, not the exhaustive Spring Boot property order list. When in doubt, use `Environment.getProperty(...)` inside a test to check the effective value.

### Dynamic data from Testcontainers

Example module integration test with PostgreSQL Testcontainers (illustrative skeleton):

```java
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
class OrdersDynamicDatabaseTest {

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
    void testsRealRepositoryAndTransaction() {
        // Add assertions for real repositories/schema/transactions.
    }
}
```

**This is a skeleton**, not runnable without a JDBC driver, Testcontainers integration, Spring Data/JPA, a Docker runtime, migrations, schema, and fixtures. `DIRECT_DEPENDENCIES` opens direct dependency modules; ensure the test has the corresponding real beans and infrastructure.

`@TestPropertySource` fits **static** values. `@DynamicPropertySource` fits when properties are only known **after a container or mock server starts**, and it can override test properties with the same key.

## 14. Context Cache: Test Properties Affect Bean Lifetimes

Spring TestContext caches the `ApplicationContext` based on configuration. Two test classes with different `@TestPropertySource` annotations can produce **two distinct cache keys**, avoiding reuse of a context already bound to different values.

```text
OrdersInlinePropertiesTest
    @TestPropertySource(limit=2)
       -> Context A: DefaultOrderOperations(limit=2)

OrdersFilePropertiesTest
    @TestPropertySource(orders-strict.properties)
       -> Context B: DefaultOrderOperations(limit=1)
```

**`@TestPropertySource` is applied when creating the context**, not as a "temporary property" per method. If you call `System.setProperty(...)` between two methods, a bean already bound via `@Value` in its constructor will **not automatically pick up the new value**.

Therefore:

- Split scenarios requiring different configurations into separate **test classes**.
- Use `@TestPropertySource` consistently in paths and property formatting so Spring caches efficiently.
- Prefer stateless fakes; reset fixture state if singletons are reused across tests.
- Avoid mutating system properties/global environment during parallel tests.
- Use `@DirtiesContext` selectively when a context genuinely must be recreated; do not use it as a default solution.

### Remember that caching does not guarantee data isolation

Even when two tests have different contexts, they may share **the same database**, broker, or filesystem. When external state is shared, you need database cleanup, proper transaction rollback/commit, container isolation, or controlled randomized data. `@TestPropertySource` **does not create a separate database**.

## 15. @ConfigurationProperties, Validation, and Property Tests

As property counts grow, scattering `@Value` expressions becomes hard to maintain. You can group configuration using `@ConfigurationProperties`:

```java
// src/main/java/com/acme/shop/orders/internal/OrderPolicyProperties.java
package com.acme.shop.orders.internal;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "shop.orders")
public record OrderPolicyProperties(
        int limit,
        boolean publishEvents
) {
}
```

For this record bean to be registered, the application needs `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(OrderPolicyProperties.class)`. Declaring the record alone does not make Spring create the bean in every configuration.

Example of how a test can inject and assert it:

```java
@Autowired
OrderPolicyProperties policy;

@Test
void bindsTestProperties() {
    assertThat(policy.limit()).isEqualTo(2);
    assertThat(policy.publishEvents()).isTrue();
}
```

The snippet above is an **illustrative method/field** to place in a test class with proper binding configuration. If limits must be positive, the project should add Bean Validation and a test proving invalid configuration is rejected at bootstrap time.

**Do not use `@TestPropertySource` to mask a configuration missing in production.** Default/production configurations must be verified appropriately; tests using overrides only prove behavior under the supplied test conditions.

## 16. Relation to Event Testing

In the `orders` example, `shop.orders.publish-events` controls whether the `OrderPlaced` event is published.

A test could accidentally run with `publish-events=false` while only asserting `orders.place(...)` returns an `OrderId`, causing **an event regression to go unnoticed**. The `PublishedEvents` test in section 6 prevents this by inspecting the event payload.

```java
@TestPropertySource(properties = {
    "shop.orders.limit=2",
    "shop.orders.publish-events=true"
})
```

**Distinguish two contracts:**

| Contract | How to verify |
| --- | --- |
| Did `orders` publish the right `OrderPlaced`? | `PublishedEvents` in `@ApplicationModuleTest` on the publishing module |
| Did `notifications` receive and send the notification? | Consumer module test or multi-module integration test |

In `STANDALONE` mode, `PublishedEvents` capturing the event **does not mean `notifications`'s listener ran**. For post-commit or asynchronous events, verify transactions, delivery, retries, and outcomes with appropriate tests.

Do not fake `ApplicationEventPublisher` if the goal is to observe real events via `PublishedEvents`; test properties set business conditions rather than replacing the event publication mechanism under test.

## 17. Relation to Database and Integration Testing

In the `orders` module, you might fake the `StockAvailability` port to test validation while keeping the real `OrderRepository` to test order persistence. Identify clearly **what the test target is**:

| Goal | Configuration/fixture to use | Risk if chosen wrongly |
| --- | --- | --- |
| Testing limits and validation | `@TestPropertySource(properties = "shop.orders.limit=2")` + fake stock | Asserting only the property without asserting behavior |
| Testing JPA mappings of `orders` | Real test DB, matching datasource/schema/migrations | Fake repository hides SQL/constraint errors |
| Integrating `orders` with `inventory` | Bootstrap needed dependency modules and database fixtures | `STANDALONE` + fake does not prove real integration |
| Events handled after commit | Real transaction commits and matching consumer | Test rollback prevents `AFTER_COMMIT` listeners from firing |
| Testing HTTP/broker adapters | Mock server or staging/test infrastructure | Accidentally pointing at production endpoints |

### Special care with transactions

A `@Transactional` test method usually rolls back at the end of the test. This rollback helps clean up data, yet **is not equivalent to a production commit**. If a consumer uses `@TransactionalEventListener(phase = AFTER_COMMIT)`, write a test that actually commits and verifies side effects; do not wrongly conclude the listener is broken simply because a rollback test skipped it.

`@TestPropertySource` only changes **data fed into the context**. It does not configure rollback, guarantee database isolation, or perform event retries.

## 18. @TestPropertySource Does Not Alter Spring Modulith Boundaries

At the architectural layer, `DefaultOrderOperations` still depends on the `inventory.StockAvailability` interface. Having a fake `StockAvailability` in the test context does not make the `inventory` module disappear from the dependency graph.

You can constrain dependency direction:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

And verify independently of test data:

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void expectedModulesAreDiscovered() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("notifications").isPresent());
    }

    @Test
    void productionDependenciesRespectModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` protects essential rules of the module model:

- No cyclic dependencies between application modules.
- No use of internal types of another module in the closed module model.
- Compliance with `allowedDependencies` when source modules restrict dependencies.

**Distinction:** `verify()` does not know whether a test limit should be 2 or 4; `@TestPropertySource` does not check whether importing `inventory.internal` is legal. Both **structural verification and runtime testing** are needed to protect quality from both angles.

## 19. Common Errors and Diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Test reads `limit=10` instead of 2 | Annotation had no effect or another property source won | Check `Environment`, annotation imports, and context loader |
| Empty `@TestPropertySource` makes context fail | No default `TestClassName.properties` file exists | Specify `locations`/`properties` explicitly or remove the annotation |
| `orders-strict.properties` file not found | Wrong `classpath:` path or file missing from test classpath | Check `src/test/resources` and path |
| Test uses `.yml` in `locations` and fails to parse properly | Default factory does not support YAML | Use Config Data or a custom factory (Framework 6.1+) |
| Inline property does not override file as expected | Mismatched key, typo, or a `@DynamicPropertySource` shares the key | Verify keys and precedence |
| Values from base test class still apply | `inheritLocations`/`inheritProperties` default to `true` | Check the independent flags |
| Multiple tests fail to reuse contexts | Varying inline strings, locations, or test configs | Standardize property metadata and fixtures |
| Module test lacks `StockAvailability` bean | `STANDALONE` excludes `inventory`; properties do not create beans | Supply `@TestConfiguration`/`@MockitoBean` or load dependency |
| Test with `test` profile still hits real database | Wrong datasource URL/property source or overly broad bootstrap | Assert datasource backend; use Testcontainers/fakes appropriately |
| `PublishedEvents` sees event but consumer does not run | `STANDALONE` does not load consumer | Write consumer/integration tests |
| `verify()` fails even though JUnit module test passes | Production code depends on internal API or has a cycle | Fix production boundaries, not just fixtures |
| Post-commit test does not execute | Test transaction rolled back | Create a real commit scenario and check event phase |

### An ordered investigation workflow

1. Check which `@ApplicationModuleTest` mode the test uses and which module package it belongs to.
2. Print/inspect `Environment.getActiveProfiles()`.
3. Assert key property values via `Environment.getProperty(...)` or `@ConfigurationProperties`.
4. Check `@TestPropertySource`: `locations`, `properties`, hyphens, classpath, and inheritance flags.
5. Check whether `@DynamicPropertySource`, Config Data, or environment variables override them.
6. Check beans created by `@TestConfiguration` and which dependency modules are bootstrapped.
7. Run business, event, and DB/integration assertions aligned with your objective.
8. Run `ApplicationModules.verify()` to separate test configuration bugs from architectural bugs.

## 20. CI Quality Gate: Both Test Values and Architecture Must Be Correct

A pipeline should include at least three verification groups:

```mermaid
flowchart TD
    PR["Pull request"] --> BUILD["Compile + architecture"]
    BUILD --> MODEL{"All modules found and verify() passes?"}
    MODEL -->|"No"| FAIL["Block merge"]
    MODEL -->|"Yes"| MODULE["Module tests<br/>@TestPropertySource + scoped fakes"]
    MODULE --> DATA{"Property values and behavior valid?"}
    DATA -->|"No"| FAIL
    DATA -->|"Yes"| INTEGRATION["Event / database / integration tests"]
    INTEGRATION --> GATE{"Required tests pass?"}
    GATE -->|"No"| FAIL
    GATE -->|"Yes"| OK["Allow merge per workflow"]
```

Illustrative commands when the project has configured wrappers and test tasks:

```bash
# Maven Wrapper
./mvnw test

# Or Gradle Wrapper
./gradlew test
```

If Testcontainers, migrations, or integration tests run in separate tasks, CI must include those corresponding required steps. The commands above are for reference only and **are not executed during lesson authoring**.

**Suggested assertions for the quality gate:**

| Risk | Assertion / test |
| --- | --- |
| Property unintentionally overridden | `environment.getProperty("shop.orders.limit", Integer.class) == 2` |
| Validation threshold wrong | Ordering 2 succeeds; ordering 3 is rejected |
| Event disabled or wrong payload | `PublishedEvents` contains the expected `OrderPlaced` |
| Consumer handles incorrectly or transaction fails | Consumer module / integration test |
| DB schema/constraint error | Repository test with real DB and migrations |
| Module dropped from model | `getModuleByName(...)` assertion |
| Internal API used or cyclic dependency | `ApplicationModules.verify()` |

**Never update expected property values using the actual value read at runtime.** A test like `assertEquals(actualLimit, actualLimit)` protects no contract.

## 21. Practice Exercise: Determining Which Value Is Used

Given a ticketing application with modules `booking`, `payment`, and `notifications`. The `booking` module reads:

```text
ticket.booking.max-seats
ticket.booking.publish-events
ticket.booking.channel
```

Files:

```yaml
# src/main/resources/application.yml
ticket:
  booking:
    max-seats: 8
    publish-events: true
    channel: email
```

```yaml
# src/test/resources/application-test.yml
ticket:
  booking:
    max-seats: 4
    publish-events: true
    channel: fake-email
```

```properties
# src/test/resources/booking-strict.properties
ticket.booking.max-seats=2
ticket.booking.channel=sandbox
```

Test:

```java
@ApplicationModuleTest
@ActiveProfiles("test")
@TestPropertySource(
    locations = "classpath:/booking-strict.properties",
    properties = "ticket.booking.max-seats=1"
)
class BookingStrictTest {
    // Assumes a fake PaymentGateway is provided
    // and the real booking service receives the properties above.
}
```

### Questions

1. What is the value of `ticket.booking.max-seats` in `BookingStrictTest`'s context? Why?
2. What value does `ticket.booking.channel` have assuming no higher-precedence source?
3. What value does `ticket.booking.publish-events` read?
4. If you remove `properties = "ticket.booking.max-seats=1"` while keeping `booking-strict.properties`, what will the limit be?
5. If you remove `@TestPropertySource` altogether while keeping `@ActiveProfiles("test")`, what will the limit be?
6. If the annotation becomes `@TestPropertySource` with no arguments, which file does the framework try to find?
7. If a superclass has `@TestPropertySource(properties = "ticket.booking.channel=base")`, and the subclass sets `inheritProperties=false`, is the base value still inherited?
8. If an added `@DynamicPropertySource` registers `ticket.booking.max-seats=6`, which value wins?
9. Why might putting `booking-strict.yml` directly in `locations` fail to work as expected?
10. If `booking` depends directly on `payment.internal.HttpPaymentGateway`, do test properties legitimize that import?
11. If `booking` publishes `BookingConfirmed` but `notifications` fails to receive it, what tests should be added?
12. Why must CI run both property/behavior tests and `ApplicationModules.verify()`?

### Answers and Explanations

1. **1**, because inline `properties` on `@TestPropertySource` take higher precedence than `locations` and Config Data.
2. **sandbox**, because `booking-strict.properties` overrides the value from `application-test.yml`.
3. **true**, supplied by the `test` profile file or default file; no other override exists in the prompt.
4. **2**, read from `booking-strict.properties`.
5. **4**, read from `application-test.yml` when the `test` profile is enabled.
6. Spring looks for a default file named after the test class, e.g., `classpath:com/example/ticket/booking/BookingStrictTest.properties` if the class is in package `com.example.ticket.booking`. A missing file can throw `IllegalStateException`.
7. **No**, `inheritProperties=false` disables inheriting inline properties from the superclass; it **does not automatically disable `inheritLocations`**.
8. **6**, because dynamic properties have higher precedence than `@TestPropertySource`.
9. The default factory does not parse YAML; you can use Spring Boot Config Data or a custom `factory` with Spring Framework 6.1+.
10. **No**. `payment.internal` remains internal to the `payment` module under the closed model; refactor to use public APIs and run `verify()`.
11. Module tests for `notifications` or event integration tests with the real listener, transactions, and appropriate delivery/retry mechanisms.
12. Property tests verify **data and behavior**; `verify()` verifies **dependency structure between modules**. Each group guards against different risks.

### Extension Exercise

Create three independent tests:

- `BookingDefaultProfileTest` using only `@ActiveProfiles("test")`, testing limit 4.
- `BookingStrictPropertiesTest` using `@ActiveProfiles("test")` and `@TestPropertySource(locations = "classpath:/booking-strict.properties")`, testing limit 2.
- `BookingOverrideTest` using the strict file plus `properties = "ticket.booking.max-seats=1"`, testing limit 1.

If you want to test a real DB, create a fourth test with `@DynamicPropertySource` obtaining the JDBC URL from a container and verifying repositories/transactions. Compare why **separating contexts by test class** is more reliable than mutating a singleton `Environment` between methods.

## 22. Pre-Merge Checklist

- [ ] Test class resides in the package of the application module under test.
- [ ] `@TestPropertySource` specifies `properties` or `locations` explicitly, not left empty accidentally.
- [ ] `.properties` files are on the test classpath and paths are specified accurately.
- [ ] Inline properties follow a consistent convention, e.g., `key=value`.
- [ ] Precedence of `properties` over `locations` and `@DynamicPropertySource` has been verified.
- [ ] `@ActiveProfiles` and profile-specific files are not confused with `@TestPropertySource`.
- [ ] `@TestPropertySource` is not assumed to parse YAML without a custom factory.
- [ ] Tests with superclasses/nested classes have checked `inheritLocations` and `inheritProperties`.
- [ ] Tests assert real property values and boundary behavior, not just `contextLoads()`.
- [ ] `@ApplicationModuleTest` uses an appropriate bootstrap mode; beans from other modules are intentionally faked or loaded.
- [ ] Fakes do not replace the core logic of the module under test.
- [ ] Event publisher, DB, transactions, and consumers are tested with infrastructure suited to the goal.
- [ ] No production secrets or sensitive data appear in test resources.
- [ ] `ApplicationModules.verify()` and module-set assertions always run in CI.
- [ ] Additional integration tests/tasks are also mandatory quality gates when corresponding risks exist.

**Key takeaway:** `@TestPropertySource` is a **Spring TestContext tool for supplying properties to the test `ApplicationContext`**, via inline `properties` or `locations` from test files. It has its own precedence, inheritance, and caching rules; it **does not select modules, create beans, or grant access to internal APIs**. Combine `@ApplicationModuleTest` with property assertions and event/database tests, while keeping `ApplicationModules.verify()` in CI to protect both configuration data and architectural boundaries.

## References

- [Spring Framework Reference — Context Configuration with Test Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/property-sources.html)
- [Spring Framework API — TestPropertySource](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/context/TestPropertySource.html)
- [Spring Framework Reference — Context Configuration with Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
