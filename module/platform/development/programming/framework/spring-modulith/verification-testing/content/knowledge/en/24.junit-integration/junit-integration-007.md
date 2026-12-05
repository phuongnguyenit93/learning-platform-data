# Context Caching and Configuration Changes in JUnit Jupiter and Spring Modulith

## 1. Why Does `ApplicationContext` Caching Matter for Module Tests?

In Spring Boot, an integration test typically has to build an **`ApplicationContext`**, evaluate auto-configurations, instantiate beans, wire datasources, and possibly run migrations before JUnit executes the first assertion. Reloading the entire context for every test method is both slow and increases the risk of environment-resource errors.

The Spring TestContext Framework solves this with **context caching**: once an `ApplicationContext` loads successfully, it stores the context in a **static cache** so other test classes with **equivalent context configurations** can reuse it within the same JVM. Spring Modulith leverages this infrastructure because `@ApplicationModuleTest` also runs on Spring Boot Test / Spring TestContext, while bootstrapping only the selected application modules.

For example, two business tests both verifying the `order` module, using the `test` profile, the same properties, and the same external dependency mocks are able to share a context. If each class changes properties, adds different mocks, or imports different configurations, Spring must consider a different **cache key** and may create a new context.

**Note:** The *Spring TestContext context cache* is completely different from the *Spring Cache abstraction* (such as `@Cacheable` on a service). The context cache stores **the Spring container**; it does **not** automatically clear repository data, reset business singletons, or invalidate `@Cacheable` result caches.

The lesson **"Context caching and configuration changes"** belongs to the **JUnit integration** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module. The module builds skills in verifying boundaries via `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, combined with CI quality gates to prevent invalid dependencies and regressions.

### Learning Objectives

After this lesson, you will be able to:

- Explain the lifecycle and **cache key** of Spring TestContext, and why two test classes may or may not reuse a context.
- Distinguish **context caching**, **JUnit test instance lifecycle**, **mock resets**, **transaction rollbacks**, and **business data cleanup**.
- Predict the impact of `@ApplicationModuleTest`, `@ActiveProfiles`, `@TestPropertySource`, `@MockitoBean`, `@TestConfiguration`, and `@DynamicPropertySource`.
- Write an `order` module test suite with independent fixtures and consistent configuration to leverage caching appropriately.
- Use `@DirtiesContext` **only when necessary**, never as a substitute for DB/mock cleanup; interpret cache statistics, LRU eviction, and failure thresholds.
- Design CI with efficient context reuse while maintaining `ApplicationModules.verify()` and real integration tests.

## 2. Three Distinct Lifecycles: JUnit, Spring Context, and Data

A common misconception is: "JUnit creates a new test instance so Spring also creates a new context," or "Because the context is cached, all test-case data rolls back automatically." Neither is **true**.

| Subject | Who Manages It? | Can It Be Reused? | Appropriate Cleanup Mechanism |
| --- | --- | --- | --- |
| **Test instance** | JUnit Jupiter: `PER_METHOD` / `PER_CLASS` | Depends on `@TestInstance` | Per-test fixtures, resetting mutable fields |
| **Spring `ApplicationContext`** | Spring TestContext, static cache | Yes, for equivalent context cache keys within the same JVM | `@DirtiesContext` when the context was genuinely altered beyond recovery |
| **Spring singleton bean** | The `ApplicationContext` itself | Yes, when the context is reused | Reset business state, stateless design, per-test cleanup |
| **Mockito mock from `@MockitoBean`** | Spring Test bean override | Mock bean belongs to context, reset per policy | Stub/verify per test; check reset mode |
| **DataSource / database records** | JDBC/JPA and real/container database | Can outlive context/JUnit lifecycles | Test transaction rollback, controlled truncation, unique IDs |
| **Event listener / broker / async executor** | Spring and external resources | May still have work running after the test case finishes | Wait for completion, correlation IDs, cleanup and isolation |

In Spring Modulith **1.4**, `@ApplicationModuleTest` meta-annotates `@TestInstance(PER_CLASS)`. Thus, **the test instance itself may be shared within a class** even before considering the Spring context cache. This is a **version-specific** detail; check the Javadoc of your actual stack when using Modulith 2.x.

```mermaid
flowchart TD
    A[Test class A] --> K[Spring TestContext: compute cache key]
    B[Test class B] --> K
    K --> Q{Cache hit?}
    Q -->|Yes| C[Existing ApplicationContext]
    Q -->|No| L[Load Spring Boot / Modulith context]
    L --> P[Store context in cache]
    P --> C
    C --> T1[Test invocation 1: own fixture]
    C --> T2[Test invocation 2: own fixture]
    T1 --> X[Rollback / clean up test 1 data]
    T2 --> Y[Rollback / clean up test 2 data]
```

Two test cases can share one `ApplicationContext`, yet each case **must still set up its own preconditions**. Reusing a context optimizes infrastructure startup; it is not an excuse to pass state between methods.

## 3. What Does Spring TestContext Build the Cache Key From?

According to the official Spring Framework 6.2 documentation, the **cache key** is determined from the combination of context configuration attributes. Key components include:

| Key Component | Common Source | Example Change Producing a Different Config |
| --- | --- | --- |
| `locations` | `@ContextConfiguration` | Different XML/config locations |
| `classes` | `@ContextConfiguration` and matching Spring Boot configuration | `ShopApplication.class` vs. another configuration |
| `contextInitializerClasses` | `@ContextConfiguration(initializers = ...)` | Adding an `ApplicationContextInitializer` |
| `contextCustomizers` | `ContextCustomizerFactory`, Spring Boot Test, `@DynamicPropertySource`, bean overrides | Adding `@MockitoBean` or changing `@TestBean`/dynamic property method |
| `contextLoader` | `@ContextConfiguration(loader = ...)` | Selecting a different loader mechanism |
| `parent` | `@ContextHierarchy` | Changing the parent context |
| `activeProfiles` | `@ActiveProfiles` | `test` vs. `integration` |
| `propertySourceDescriptors` | `@TestPropertySource(locations = ...)` | Using a different test properties file |
| `propertySourceProperties` | `@TestPropertySource(properties = ...)` | `orders.max-quantity=3` vs. `=5` |
| `resourceBasePath` | `@WebAppConfiguration` | Changing the web application resource path |

**The test class name itself is not the entire cache key.** Two differently named classes **can** share a context when their *merged context configurations* are equivalent. Conversely, the same class with different test configurations via context inheritance, properties, or customizers can still result in distinct contexts.

### An Example of Key Reasoning

| Test Class | Notable Configuration | Expectation |
| --- | --- | --- |
| `OrderAcceptsTests` | `order`, `test`, max=3, mock `InventoryAvailability` | Can reuse with adjacent test if entire key is equivalent |
| `OrderRejectsTests` | Same values above and equivalent customizers | Cache **hit** is the optimization goal |
| `OrderHigherLimitTests` | max=5 instead of max=3 | Different property key; context typically loaded separately |
| `OrderWithRealInventoryTests` | `DIRECT_DEPENDENCIES`, no mock | Different bean scope; inspect actual cache key/context |
| `OrderWithDifferentProfileTests` | `@ActiveProfiles("external")` | Different cache key due to different active profiles |

Do not jump to conclusions of **guaranteed reuse** solely from an annotation table: Spring Boot and Spring Modulith may contribute additional `ContextCustomizer`s, and test inheritance/module slicing must be evaluated on the **actual merged configuration**. Enable cache logging and observe *hit/miss* statistics along with context identity when you need proof.

### What Is **Not** Normally Part of the Key

The name of a `@Test` method, the data of each `@ParameterizedTest`, `@DisplayName`, and `@Tag` do **not by themselves** create a new Spring context cache key. Hence 20 invocations with varying inputs in an `@ApplicationModuleTest` class typically still use one context, unless test code dirties the context or genuinely changes context configuration.

## 4. The Cache Is Static per JVM and Has a Size Limit

Spring TestContext stores contexts in a **static cache**. Consequences:

1. Test classes A and B must run in the **same JVM/test suite** to have any chance of reusing a context.
2. If Maven/Gradle forks **different JVM processes** across test groups, the static cache is **not shared across processes**; each JVM maintains its own cache.
3. Running a test in the IDE today and re-running it in a new JVM later still requires loading the context again.
4. By default, the cache holds at most **32 contexts**. When full, Spring uses a **least recently used (LRU)** policy to evict and close the least recently used context.
5. You can change the limit via the **JVM system property** `spring.test.context.cache.maxSize`, though keeping more contexts in memory also increases RAM/resource usage.

Example JVM argument for a build/test runner:

```text
-Dspring.test.context.cache.maxSize=64
```

This is **not a standalone build command**. Ensure the property is passed to the **JVM running JUnit**; setting `-D` on a parent launcher process does not guarantee adjusting the test runner's cache.

```mermaid
flowchart LR
    C1[Cache key A] --> S[(Static cache in JVM #1)]
    C2[Cache key B] --> S
    S --> R[ApplicationContext A/B]
    J2[JVM #2 / another fork] --> S2[(Separate static cache)]
    S -. Not shared across processes .-> S2
```

**The proper optimization is reducing unnecessary configuration variants before raising `maxSize`.** A suite with hundreds of profile/property/mock combinations will be slow if it keeps loading new contexts; LRU eviction can then force an earlier context to reload later.

## 5. Module-Scoped Bootstrapping Affects Which Beans Are Loaded

Spring Modulith limits **component scanning**, **auto-configuration packages**, and **entity scanning packages** to the selected application modules. This changes bootstrap scope compared to a whole-application `@SpringBootTest`.

Consider this graph:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> C[catalog]
    N[notification] --> O
```

For a test in the `order` package:

| `@ApplicationModuleTest` Mode | Application Modules Considered | Best Suited When |
| --- | --- | --- |
| `STANDALONE` (default) | `order` | Testing order business logic with mocks/fakes for external dependencies |
| `DIRECT_DEPENDENCIES` | `order` + `inventory` | Needing the real inventory implementation |
| `ALL_DEPENDENCIES` | `order` + `inventory` + `catalog` | Needing the full dependency chain |
| `STANDALONE` + `extraIncludes = "notification"` | `order` + `notification` | Deliberately loading a consumer to test an event flow |

**Do not use `mode` as a trick to force Spring cache hits.** Two tests with different goals (mocking an external API vs. integrating with a real bean) need different configurations if that is the right way to prove behavior. Conversely, do not select `ALL_DEPENDENCIES` for every test merely to reduce context types: doing so weakens module isolation and can increase bootstrap overhead.

**Distinguish two factors:** `BootstrapMode` defines **application module scope**; Spring TestContext's cache key reflects **merged context configuration**. Do not treat the `BootstrapMode` enum name as one of the ten formal key fields in Section 3's table. For `mode`/`extraIncludes` changes, check both context scope and cache logs in your actual version.

## 6. Preparing the Hands-On Example: Two Test Classes Wishing to Reuse One Context

The example uses **Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5** with compatible BOMs. Spring Test's `@MockitoBean` appeared in Spring Framework 6.2; older stacks may need `@MockBean`. The example omits a database so you can observe **context reuse vs. test state** without DB infrastructure overshadowing it.

### 6.1. Project Structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── inventory/
│   │   ├── InventoryAvailability.java
│   │   └── InventoryService.java
│   └── order/
│       ├── OrderRecord.java
│       ├── OrderStore.java
│       ├── OrderPlaced.java
│       └── OrderService.java
└── test/java/com/example/shop/
    ├── order/
    │   ├── OrderModuleTestSupport.java
    │   ├── OrderAcceptsTests.java
    │   ├── OrderRejectsTests.java
    │   ├── OrderHigherLimitTests.java
    │   └── OrderWithRealInventoryTests.java
    └── ModuleArchitectureTests.java
```

### 6.2. Maven Dependencies (in a Project with Existing Spring Boot/BOM)

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

This is a **dependency excerpt**, not a complete `pom.xml`. Choose compatible dependency management before copying the example.

### 6.3. Root Application Class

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

### 6.4. `inventory` Module: Public API and Real Implementation

File `src/main/java/com/example/shop/inventory/InventoryAvailability.java`:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {
    boolean available(String sku, int quantity);
}
```

File `src/main/java/com/example/shop/inventory/InventoryService.java`:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryService implements InventoryAvailability {

    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

`InventoryAvailability` resides in the root package of `inventory`, serving as the **default public API** under standard module organization. `order` depends only on the interface and does not import types in `inventory.internal`.

### 6.5. Event, Record, and In-Memory Repository of `order`

File `src/main/java/com/example/shop/order/OrderRecord.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderRecord(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderStore.java`:

```java
package com.example.shop.order;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.stereotype.Repository;

@Repository
public class OrderStore {

    private final ConcurrentMap<UUID, OrderRecord> records =
            new ConcurrentHashMap<>();

    public void save(OrderRecord record) {
        if (records.putIfAbsent(record.orderId(), record) != null) {
            throw new IllegalStateException("DUPLICATE_ORDER");
        }
    }

    public Optional<OrderRecord> findById(UUID id) {
        return Optional.ofNullable(records.get(id));
    }

    public void deleteById(UUID id) {
        records.remove(id);
    }
}
```

`OrderStore` is a **Spring singleton** backed by an in-memory map. When the context is reused, records created by an earlier test **do not vanish automatically**. We chose this deliberately to highlight the difference between context caching and data cleanup. In a production system, the repository may use JPA/JDBC or another persistence technology.

### 6.6. Service of the `order` Module

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryAvailability inventory;
    private final OrderStore store;
    private final ApplicationEventPublisher events;
    private final int maxQuantity;

    public OrderService(InventoryAvailability inventory,
                        OrderStore store,
                        ApplicationEventPublisher events,
                        @Value("${orders.max-quantity:3}") int maxQuantity) {
        this.inventory = inventory;
        this.store = store;
        this.events = events;
        this.maxQuantity = maxQuantity;
    }

    public void place(UUID orderId, String sku, int quantity) {
        if (orderId == null || sku == null || sku.isBlank()
                || quantity <= 0 || quantity > maxQuantity) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        if (!inventory.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        store.save(new OrderRecord(orderId, sku, quantity));
        events.publishEvent(new OrderPlaced(orderId, sku, quantity));
    }
}
```

The `orders.max-quantity` property determines the ordering limit. A test with max=3 and a test with max=5 **do not share the same business outcome configuration**, so they should not be forced into one context just to trim startup time.

## 7. Shared Configuration for Two Module Test Classes

The goal here is organizing **two separate classes** that share the same set of annotations/module/dependency overrides. They can share a context when merged config matches, **without sharing record data**.

File `src/test/java/com/example/shop/order/OrderModuleTestSupport.java`:

```java
package com.example.shop.order;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
@ActiveProfiles("test")
@TestPropertySource(properties = "orders.max-quantity=3")
abstract class OrderModuleTestSupport {

    @Autowired OrderService orders;
    @Autowired OrderStore store;
    @Autowired ApplicationContext context;

    @MockitoBean InventoryAvailability inventory;
}
```

Design notes:

- This class is an **abstract test support class** with no `@Test` methods of its own; it provides shared configuration and fields.
- Spring Modulith's `@ApplicationModuleTest` is an inherited class-level annotation; Spring TestContext also inherits `@ActiveProfiles` and `@TestPropertySource` by default.
- `@MockitoBean` on the superclass field is recognized by Spring Test in subclasses. Each test case stubs for itself.
- No fake singleton holds other test data besides `OrderStore`; therefore, cleanup by ID after each test case is required.

### 7.1. Test Class A: Accepting Orders

File `src/test/java/com/example/shop/order/OrderAcceptsTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import java.util.UUID;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.PublishedEvents;

@Tag("module")
@DisplayName("Order — accepts orders with max=3 configuration")
class OrderAcceptsTests extends OrderModuleTestSupport {

    @Test
    void storesOrderAndPublishesEvent(PublishedEvents events) {
        UUID id = UUID.randomUUID();

        try {
            given(inventory.available("SKU-01", 2)).willReturn(true);

            orders.place(id, "SKU-01", 2);

            assertThat(store.findById(id))
                    .contains(new OrderRecord(id, "SKU-01", 2));
            assertThat(events.ofType(OrderPlaced.class)
                    .matching(OrderPlaced::orderId, id))
                    .hasSize(1);

            System.out.println("contextId=" +
                    System.identityHashCode(context));
        } finally {
            store.deleteById(id);
        }
    }
}
```

`System.identityHashCode(context)` is used to **observe a context instance** within the same JVM while debugging. It is not a global identifier or an API for comparing cache equivalence across JVMs. In production test code, Spring TestContext cache logging is usually sufficient.

### 7.2. Test Class B: Rejecting Invalid Orders

File `src/test/java/com/example/shop/order/OrderRejectsTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.PublishedEvents;

@Tag("module")
@DisplayName("Order — rejects quantity exceeding max=3")
class OrderRejectsTests extends OrderModuleTestSupport {

    @Test
    void rejectsQuantityBeforeCallingInventory(PublishedEvents events) {
        UUID id = UUID.randomUUID();

        try {
            assertThatThrownBy(() ->
                    orders.place(id, "SKU-01", 4))
                    .isInstanceOf(IllegalArgumentException.class)
                    .hasMessage("INVALID_ORDER");

            then(inventory).shouldHaveNoInteractions();
            assertThat(store.findById(id)).isEmpty();
            assertThat(events.ofType(OrderPlaced.class)).isEmpty();

            System.out.println("contextId=" +
                    System.identityHashCode(context));
        } finally {
            store.deleteById(id);
        }
    }
}
```

Both classes inherit `OrderModuleTestSupport`, sharing the `order` module, `test` profile, max=3 property, and `InventoryAvailability` bean override. This is the configuration style that **can enable Spring to reuse the context** across classes, depending on the actual stack's merged configuration.

Do not put assertions like "A's contextId must equal B's contextId" inside those two test classes: doing so turns an **initialization optimization detail** into an **execution-order dependency**, breaking isolated IDE runs of each class. Cache hits/misses should be observed **via logs or reports**, never elevated into a business assertion.

### 7.3. Why Must `@MockitoBean` Be Consistent?

Spring Framework 6.2 notes that when using `@MockitoBean` or `@MockitoSpyBean` on fields, **qualifiers or fallback field names** can participate in identifying the mock and the context cache key. If the same bean is overridden across multiple test classes, standardize the field name (e.g., always `inventory`) or specify an explicit bean name where appropriate.

The two declarations below **can produce different context customizers** if used in separate classes:

```java
@MockitoBean InventoryAvailability inventory;

// In another class:
@MockitoBean InventoryAvailability stock;
```

If only one bean of that type exists, both may work for injection, yet **never assume they always share the same cache key**. Place the mock override in a superclass or create a reusable composed annotation to cut down on variants. Also, when `STANDALONE` has no real implementation bean, `@MockitoBean` defaults to **replace-or-create**; enabling `enforceOverride = true` in that case can fail because there is no bean to replace.

## 8. Changing `@TestPropertySource` Creates a New Configuration Target

Now we want to verify a different policy: allowing orders up to quantity=5 instead of the limit of 3. The test class must receive a **different property in the `ApplicationContext`**; this is not merely method input data.

File `src/test/java/com/example/shop/order/OrderHigherLimitTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import java.util.UUID;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.test.context.TestPropertySource;

@Tag("module")
@DisplayName("Order — max=5 configuration creates a different test context")
@TestPropertySource(
    properties = "orders.max-quantity=5",
    inheritProperties = false
)
class OrderHigherLimitTests extends OrderModuleTestSupport {

    @Test
    void acceptsQuantityFiveUnderNewPolicy() {
        UUID id = UUID.randomUUID();

        try {
            given(inventory.available("SKU-01", 5)).willReturn(true);

            orders.place(id, "SKU-01", 5);

            assertThat(store.findById(id))
                    .contains(new OrderRecord(id, "SKU-01", 5));
        } finally {
            store.deleteById(id);
        }
    }
}
```

Setting `inheritProperties = false` on the subclass's `@TestPropertySource` **prevents inheriting inline properties from the superclass**; this class receives the limit of 5. Because `propertySourceProperties` in the merged context configuration differs from the two classes in Section 7, the cache key will differ under Spring TestContext rules.

**Do not change properties with `System.setProperty(...)` inside `@BeforeEach` expecting `OrderService` to automatically re-read the value.** The bean may already be instantiated before `@BeforeEach` runs; `@Value` was injected at construction time. Mutating JVM-wide system properties also makes other test cases order-dependent. When two different bean configurations are needed, use **different test/context configurations** as shown here.

## 9. Real Module Instead of Mock: Changes the Nature of Verification Too

An `order` test may need the **real `inventory` implementation**, not just a mock. That represents a different integration goal from the two classes in Section 7.

File `src/test/java/com/example/shop/order/OrderWithRealInventoryTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@DisplayName("Order + Inventory — using real dependency bean")
@ActiveProfiles("test")
@TestPropertySource(properties = "orders.max-quantity=3")
@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderWithRealInventoryTests {

    @Autowired OrderService orders;
    @Autowired OrderStore store;

    @Test
    void placesOrderWhenRealInventoryApprovesSku() {
        UUID id = UUID.randomUUID();

        try {
            orders.place(id, "SKU-READY", 2);
            assertThat(store.findById(id)).isPresent();
        } finally {
            store.deleteById(id);
        }
    }
}
```

This class has **no `@MockitoBean`**: `DIRECT_DEPENDENCIES` loads `inventory` because `order → inventory` is a direct dependency, and the real `InventoryService` decides which SKUs are valid. Do not force this test class to share a context with `STANDALONE` + mock: that difference **serves the reliability of assertions**, not pointless waste.

### What Can and Cannot Be Concluded from the Example

- `STANDALONE` + mock tests verify **`order` behavior against external API responses**.
- `DIRECT_DEPENDENCIES` tests verify **collaboration with the real `inventory` implementation**.
- Both can run with JUnit/Spring TestContext caching, yet you must compare *merged config*, module scope, and cache logs to know for sure which context is reused.
- Using `@ApplicationModuleTest(mode = ALL_DEPENDENCIES)` neither guarantees sharing a cache key with other tests nor makes an invalid architecture valid.

In the **Spring Modulith 1.4** stack, `@ApplicationModuleTest` is meta-annotated with `@SpringBootTest` and module-testing extensions/auto-configurations. You do not need to add an explicit `@SpringBootTest` to every class; nor should you stack two conflicting bootstrapping annotations on one test class just to experiment with caching.

## 10. Configuration Changes That Commonly Increase Context Count

In a large project, cache misses usually climb not from adding more `@Test` methods, but because **each class has its own configuration set**. The annotations below must be managed as variables of the test suite.

### 10.1. `@ActiveProfiles`: Switching Bean Sets or Properties

```java
@ActiveProfiles("test")
@ApplicationModuleTest
class OrderTestProfileCases {
    // @Test verifying test profile configuration.
}

// In another class:
@ActiveProfiles("external")
@ApplicationModuleTest
class OrderExternalProfileCases {
    // @Test verifying external profile.
}
```

The snippets above are **annotation templates**, lacking full assertions. Two different active profiles generate **different cache keys**. Having an `external` profile is only meaningful when the application defines beans/properties for that profile; the annotation does not conjure an integration environment out of thin air.

When testing the same module, prefer a **shared test profile** when goals align, and split profiles only when test cases genuinely must verify a different configuration branch.

### 10.2. `@TestPropertySource`: Changing Inline Properties

Two declarations:

```java
@TestPropertySource(properties = "orders.max-quantity=3")

// Versus:
@TestPropertySource(properties = "orders.max-quantity=5")
```

will contribute **different `propertySourceProperties`** to the merged context configuration. This is why `OrderHigherLimitTests` in Section 8 should not reuse a context that initialized `OrderService` with a threshold of 3.

By contrast, passing quantities `1` and `2` into `orders.place(...)` in two methods does **not** alter inline properties or the cache key. That is solely a **data** difference, suited for `@ParameterizedTest`.

### 10.3. `@Import` and `@TestConfiguration`: Adding Test Configuration Beans

If one class imports a fixed `Clock` and another does not, the two tests have different **bean definitions** and context configurations.

```java
package com.example.shop.testing;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class FixedClockTestConfiguration {

    @Bean
    Clock clock() {
        return Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC
        );
    }
}
```

A test class can import it:

```java
@ApplicationModuleTest
@Import(FixedClockTestConfiguration.class)
class OrderWithFixedClockTests {
    // @Autowired Clock clock; @Test using clock.
}
```

The second snippet is a **configuration skeleton**, requiring imports for `ApplicationModuleTest`, `Import`, and `FixedClockTestConfiguration`. Import beans per class only when needed; do not add them to every test for "uniformity" if doing so alters the verification target.

**Do not assume:** "`@TestConfiguration` is only for test setup, so every bean declared there is recreated per method." They still belong to the Spring context and can be cached.

### 10.4. `@MockitoBean`/`@MockitoSpyBean`: Differing Override Configurations

Mocks/spies participate in `contextCustomizers` in the cache key. Two tests with the same dependency class but differing **override kinds**, qualifiers, bean names, or override policies can create distinct contexts:

```java
@MockitoBean InventoryAvailability inventory;

// Versus:
@MockitoSpyBean InventoryAvailability inventory;
```

A mock replaces the bean with a Mockito mock; a spy wraps a real bean and has different requirements for an existing bean. Do not switch from `@MockitoBean` to `@MockitoSpyBean` merely trying to optimize caching: that changes **test semantics**.

**Important:** Changing stubbing inside `@BeforeEach` or individual methods, such as `given(inventory.available(...)).willReturn(true)`, **does not by itself alter the context cache key**. Stubbing is **runtime mock state** and should be reset between tests per Spring Test policy; it is not a new bean override annotation.

### 10.5. `webEnvironment`, Slice Tests, and `@AutoConfigureMockMvc`

Moving from a module service test to a REST adapter test may require a web environment and different auto-configured test beans:

```java
@ApplicationModuleTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrderWebAdapterTests {
    // @Autowired MockMvc and @Test checking status/response.
}
```

This example is a **test skeleton**, using **Spring Boot 3.x**'s `@AutoConfigureMockMvc` import at `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc`. Spring Boot 4.x relocated several MVC testing packages. `MOCK` does not open a real HTTP port; `RANDOM_PORT` starts an embedded server if the web stack supports it.

Web tests typically require a Spring `WebApplicationContext` and different context customizers from service-only tests. Do not force these test types to share a context when their actual infrastructure differs.

## 11. `@DynamicPropertySource` and Dynamic Values from Test Infrastructure

With Testcontainers or a service running on a random port, you may need to supply the JDBC URL, username, port, or endpoint **after** test resources have started. Spring TestContext supports `@DynamicPropertySource`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
@TestPropertySource(properties = "orders.max-quantity=3")
class OrderWithDynamicPropertyTests {

    @Autowired OrderService orders;
    @Autowired OrderStore store;
    @MockitoBean InventoryAvailability inventory;

    @DynamicPropertySource
    static void dynamicOrderPolicy(DynamicPropertyRegistry properties) {
        properties.add("orders.max-quantity", () -> "4");
    }

    @Test
    void dynamicPropertyOverridesInlineTestValue() {
        UUID id = UUID.randomUUID();

        try {
            given(inventory.available("SKU-01", 4)).willReturn(true);
            orders.place(id, "SKU-01", 4);
            assertThat(store.findById(id)).isPresent();
        } finally {
            store.deleteById(id);
        }
    }
}
```

In this example:

1. `@DynamicPropertySource` requires a **`static`** method taking exactly one `DynamicPropertyRegistry`.
2. `properties.add(...)` registers a supplier; dynamic values have **higher precedence than `@TestPropertySource`** in Spring TestContext, so max=4 wins over max=3.
3. The `dynamicOrderPolicy(...)` method contributes to **`contextCustomizers`**; this can make the merged context configuration differ from classes without a dynamic method.
4. Keep dynamic datasources/endpoints in the corresponding test support or test class; do **not** arbitrarily mutate JVM-wide `System.setProperty(...)` between methods.

### Trap When Multiple Subclasses Share One Dynamic Method

**The cache key considers the `@DynamicPropertySource` method in the context customizer, rather than simply hashing each supplier's return value as a key.** If an inherited method in a base test uses the same supplier while the underlying data behind the supplier **changes across subclasses** (e.g., different container URLs/ports), the framework may reuse the old context while you expect the new endpoint.

The Spring Framework documentation notes that when dynamic values change between subclasses, `@DirtiesContext` on the base class may be needed so each subclass gets a new context. Better yet, evaluate whether the two test groups truly need **two different containers** or can manage isolated fixtures against the same infrastructure. Do not apply `@DirtiesContext` habitually to all Testcontainers tests.

A realistic example when PostgreSQL Testcontainers is present (illustrating only the registration snippet; container and dependencies must be declared accordingly):

```java
@DynamicPropertySource
static void configurePostgres(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Here `postgres` must be a container variable created/started via the project's Testcontainers setup. Do not copy this method alone and assume it creates a database.

## 12. `@DirtiesContext`: When Must a Context Be Removed from Cache?

`@DirtiesContext` is used when a test has **mutated or corrupted Spring container state** in a way that subsequent tests cannot safely reuse the context. Spring TestContext **evicts the context from the cache and closes it**; the next test needing the same configuration will have to reload it.

An intentional example:

```java
package com.example.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.annotation.DirtiesContext;

@ApplicationModuleTest
class MutatesContainerConfigurationTests {

    @Test
    @DirtiesContext(
        methodMode = DirtiesContext.MethodMode.AFTER_METHOD
    )
    void changesAnUnrecoverableSingletonState() {
        // Assumes the test deliberately alters a singleton
        // that cannot be restored via normal cleanup.
    }
}
```

This is a **scenario skeleton**; the method lacks assertions and should not be put into CI just to count context loads. Common modes:

| Placement | Option | When the Context Is Marked Dirty |
| --- | --- | --- |
| Method | `BEFORE_METHOD` | Before the current method |
| Method | `AFTER_METHOD` *(method default)* | After the current method |
| Class | `BEFORE_CLASS` | Before the test class runs |
| Class | `AFTER_CLASS` *(class default)* | After the test class runs |
| Class | `BEFORE_EACH_TEST_METHOD` | Before each method in the class |
| Class | `AFTER_EACH_TEST_METHOD` | After each method in the class |

**Do not use `@DirtiesContext` as a replacement for data cleanup:**

- If `OrderStore` holds a record just created by a test, deleting that record by ID is far more accurate than shutting down the whole context.
- If a test uses a PostgreSQL repository outside the JVM, **closing the Spring context does not delete database records**.
- If a Mockito mock retains stubbing/interactions, rely on mock reset policies and isolated fixtures before demanding a fresh context.
- If an async listener is still running, closing the context mid-flight can introduce race errors; wait for completion and clean up side effects properly.

Every dirty context can force Spring to reload beans, datasources, migrations, web servers, and message listeners, slowing down the suite. With `@ContextHierarchy`, `@DirtiesContext` also accepts `hierarchyMode` to select cache eviction scope; the default may affect multiple contexts in the same hierarchy. If your project does not use context hierarchies, avoid adding extra configuration that complicates tests.

### LRU Eviction Is Not the Same as `@DirtiesContext`

`@DirtiesContext` is an **explicit decision by the test**: the context must no longer be reused. LRU eviction is a **cache capacity management mechanism**: when `maxSize` is exceeded, the least recently used context is evicted and closed. Both can cause a **cache miss** next time, yet their causes and remedies differ.

## 13. Reusing Contexts While Still Isolating JPA and Event Flows

The most critical principle when optimizing caching is **never sacrificing test-case independence**. Context reuse reduces bootstrap cost, yet databases, event listeners, and business singletons can still persist across tests.

### 13.1. JPA/JDBC: Test-Case Rollback vs. Context Eviction

When the `order` module has a real repository, `@ApplicationModuleTest` can load JPA/JDBC and a datasource for the selected module packages. An illustrative JPA test:

```java
package com.example.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@ActiveProfiles("test")
class OrderJpaCases {

    @Test
    @Transactional
    void persistsRecordOnlyWithinThisTestTransaction() {
        // Create entity with a unique ID, save via real repository,
        // flush / query / assert, then let Spring Test roll back.
    }
}
```

**This is a test skeleton**, not runnable standalone with Section 6's in-memory `OrderStore` example because there are no entities, JPA repository, datasource, or schema yet. With real infrastructure configured, `@Transactional` on a test normally opens a **test-managed transaction** and rolls back by default after the method. Thus, multiple tests can **reuse the same context + datasource** while keeping transaction data isolated.

Important limitations:

- The test must have an appropriate `PlatformTransactionManager`.
- Data written in **another transaction** or `REQUIRES_NEW` may commit and not roll back with the test.
- `@BeforeEach`/`@AfterEach` run inside the test-managed transaction when the test uses `@Transactional`; `@BeforeAll`/`@AfterAll` do not automatically participate in per-test transactions.
- With a real embedded server (`webEnvironment = RANDOM_PORT`), HTTP requests execute on **another server thread**, so server-side transactions do not roll back with the client test's transaction.
- Closing the context via `@DirtiesContext` **does not wipe a real database**. Use rollback, cleanup SQL, isolated schemas, or Testcontainers as appropriate.

If a test must prove *data survives after commit*, commit and observe the data **inside the same test case**, then clean up the persisted record. Never write test case A to commit data and force test case B to run afterward.

### 13.2. `PublishedEvents`: Assertions Tied to One Stimulus

`OrderAcceptsTests` in Section 7 used `PublishedEvents` to verify `OrderPlaced`. Regardless of whether the context is reused, assertions should rely on the **correlation ID** of the scenario itself:

```java
UUID id = UUID.randomUUID();

orders.place(id, "SKU-01", 2);

assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, id))
        .hasSize(1);
```

This is an **excerpt inside an existing test case** that already has `orders`, `events`, and suitable mock stubs, not a standalone test file. Asserting only "there is some `OrderPlaced`" easily catches events from other scenarios in suites with multiple events or asynchronous listeners.

**Context caching is not event storage semantics.** `PublishedEvents` is provided by Modulith for the test run; meanwhile, event publication registries, outboxes, or listener-written DB rows have their own lifecycles depending on the application.

### 13.3. `Scenario`: Requires Waiting for Completion and Cleanup

In cross-module event communication, a listener may run after commit or on another thread. If the `notification` module receives `OrderPlaced` and publishes `NotificationHandled`, an integration test should keep both the stimulus and wait condition inside **the same test case**.

The template below illustrates **structure only**; the application must add `NotificationHandled`, a real listener, and an appropriate transaction manager:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.notification.NotificationHandled;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(extraIncludes = "notification")
class OrderNotificationFlowTests {

    @MockitoBean InventoryAvailability inventory;

    @Test
    void handlesCurrentOrderWithoutSharingPreviousTestEvents(
            Scenario scenario) {

        UUID id = UUID.randomUUID();

        scenario.publish(new OrderPlaced(id, "SKU-01", 1))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(NotificationHandled.class)
                .matching(event -> event.orderId().equals(id))
                .toArriveAndVerify(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
```

This test uses `extraIncludes = "notification"` to load the listener in the event-receiving module. `Scenario.publish(...)` can trigger `@TransactionalEventListener`s using a Scenario-managed transaction. **Without a transaction manager, never assume `Scenario` behaves like production.**

If the listener writes to a database, clean up committed data **after the listener finishes**, rather than merely closing the context. If the listener depends on an external broker, caching the `ApplicationContext` also cannot substitute for protocol, serialization, or retry testing via Testcontainers/appropriate integration tests.

## 14. Observing Caching in Practice: DEBUG Logs and Context Identity

Do not time a single test case and guess whether a cache hit occurred. Timing can be skewed by JVM warmup, I/O, migrations, and the runner. Spring TestContext exposes **cache statistics**.

In test logging configuration, enable:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.springframework.modulith=DEBUG
```

If application logging settings are applied only **after** Spring TestContext starts initializing, you may need to configure logging at the **test logging backend** level (such as `logback-test.xml`) to see everything as early as possible. Valid logging setup depends on the project and is not necessarily identical across runners.

When logging is enabled, the cache typically prints information like:

```text
Spring test ApplicationContext cache statistics:
size=2, maxSize=32, hitCount=18, missCount=2
```

**These are synthetic numbers** to illustrate the metrics, not an actual run of this project. Exact log lines and field names vary by version.

### Interpreting the Numbers Properly

| Metric | Meaning | What to Check on Unexpected Spikes |
| --- | --- | --- |
| **cache hit** | TestContext found a matching context in cache | Usually a good sign, though it does not prove clean fixtures |
| **cache miss** | No matching context; had to load a context | New configuration, `@DirtiesContext`, LRU eviction, or another process |
| **cache size** | Number of contexts stored at log time | Too many variants of profiles, bean overrides, or module scopes? |
| **maxSize** | Configured cache capacity | Repeated eviction because capacity is too small for real key count? |
| **failure count / skipped load** | A context previously failed to bootstrap | Read the **first load's root cause** and failure threshold |

To compare the two classes in Section 7, run them **in the same JVM** and watch the **miss** count during context loading. Then add `OrderHigherLimitTests` and observe the new cache miss. Do not hardcode class execution order or assert exact hit counts: CI runners may execute extra tests, fork processes, or load other contexts beforehand.

### Why Is Context Identity Only a Diagnostic Tool?

`System.identityHashCode(context)` can help recognize a context object in logs **within the same JVM**, yet hash collisions are possible and each process has its own identity space. A more reliable way to study caching is combining cache DEBUG stats with merged configurations and startup log inspection.

## 15. Context Failure Threshold: Why Do Later Tests Report "Skipped Load"?

Starting with **Spring Framework 6.1**, TestContext enforces a **context failure threshold policy**. The default threshold is **1**, meaning that for a **cache key** whose context already failed to load, Spring avoids repeatedly attempting pointless initializations for subsequent tests sharing that key.

For example:

1. `OrderAcceptsTests` starts bootstrapping the context, but a missing bean or datasource error causes loading to fail.
2. Spring records a failure for that cache key.
3. `OrderRejectsTests` uses the same key; instead of trying to load the context from scratch again, Spring may throw an `IllegalStateException` with a message like **"ApplicationContext failure threshold exceeded; skipping repeated attempt to load"**.

**This does not mean test B is the initial culprit.** When encountering a "preemptively skipped" error, find the **root cause of the first context load attempt** in the suite logs — such as `UnsatisfiedDependencyException` or a misconfigured database.

You can adjust the threshold via a JVM system property:

```text
-Dspring.test.context.failure.threshold=2
```

This is a **JVM argument** for the runner, not a build command. Raising the threshold can help when diagnosing transient infrastructure failures, yet **should never be used to mask a permanent wiring error**, which slows down the suite and duplicates logs. The default threshold of 1 provides fast, clear failure reporting for unloadable contexts.

### Distinguishing Failure Threshold from Cache Miss

- **Cache miss**: no matching context is in the cache yet; Spring will attempt to load one.
- **Context load failure**: loading failed; the root cause must be analyzed.
- **Failure threshold exceeded**: a matching load has already failed up to the threshold; further attempts may be blocked immediately.
- **`@DirtiesContext`**: a test deliberately removes a **loaded context** from the cache; it is not a fix for the root cause of a context that fails to load.

If tests A and B have **different cache keys**, A's failure threshold does not automatically explain B's failure. Verify the merged configs before grouping failures under one cause.

## 16. Diagnosing Caching and Configuration-Change Issues

When a suite runs slowly or fails intermittently, investigate along **two independent axes**: are there too many context configuration variants, and are tests leaving state behind?

| Symptom | Common Cause | Check / Remediation |
| --- | --- | --- |
| Every module test class reloads a context | Different profiles, inline properties, bean overrides, or context customizers | Compare annotations/merged config; inspect `org.springframework.test.context.cache=DEBUG` |
| Two seemingly identical classes miss | Different `@MockitoBean` field qualifier/name; different `@Import` or dynamic property method | Standardize overrides and shared config where appropriate |
| Many cache hits yet later tests fail | Singletons/data from earlier tests not cleaned up | Use isolated fixtures, unique IDs, and proper resource cleanup |
| `@TestInstance(PER_METHOD)` yet Spring beans retain state | Test instance lifecycle differs from Spring context | Reset business state; do not confuse the two lifecycles |
| `@Transactional` test leaves DB data behind | Transaction on another thread, `REQUIRES_NEW`, or separate listener commit | Check propagation, transaction boundaries, and cleanup |
| Adding `@DirtiesContext` slows down the suite | Context closed and reloaded too frequently | Replace with rollback/cleanup; dirty context only when truly required |
| Context uses old property despite `System.setProperty` | Bean was already initialized with old value; cache key unchanged | Use class-level `@TestPropertySource`/dynamic properties |
| Different dynamic port yet subclass hits old endpoint | Same dynamic method/config cache key even though supplier state changed | Organize container lifecycle/fixtures properly or deliberately dirty context |
| Lost cache reuse between IDE and CI | Build runner forks JVMs, different test filtering, or plugin settings | Check fork count and which JVM runs tests |
| `size` hits `maxSize`, misses rise near end of suite | LRU evicts and later reloads previously used contexts | Reduce variants; raise cache size only with sufficient RAM and measurements |
| "failure threshold exceeded" across multiple tests | One key previously failed to load a context | Find root cause on the first failure; do not patch each "skipped" test |
| Module test loads out-of-scope beans | Custom `@ComponentScan`/`@Import`/broad bootstrap mode | Inspect module scope; remove unnecessary imported configs |
| `DIRECT_DEPENDENCIES` test fails while `STANDALONE` passes | Real dependency implementation or infra is broken | Do not mock away integration bugs; fix the dependency or test infra |
| Module tests pass while architecture is still invalid | Working behavior does not guarantee valid dependencies | Run mandatory `ApplicationModules.verify()` |
| Cache works fine yet process runs out of RAM | Many heavy contexts kept alive, plus external resources | Monitor heap, `maxSize`, LRU, and shutdown lifecycles |

### Checklist When Suspecting Cache Keys

1. **Right module?** Do the `@ApplicationModuleTest` class package and `BootstrapMode` select the intended bean set?
2. **Right main config?** Did the test accidentally pick a different `classes` or `@ContextConfiguration`?
3. **Matching profiles/properties?** Compare `@ActiveProfiles` and `@TestPropertySource` including inherited configuration.
4. **Matching bean overrides?** Check `@MockitoBean`, `@MockitoSpyBean`, `@TestBean`, qualifiers, and field names.
5. **Changing dynamic sources?** Inspect `@DynamicPropertySource`, Testcontainers lifecycles, and assigned ports.
6. **Context dirtied or evicted?** Look for `@DirtiesContext`, cache `maxSize`/LRU, and process forks.
7. **Leftover application state?** Check singleton beans, transactions, databases, event listeners, and async tasks.
8. **First failure or skipped?** For failure threshold errors, find the root cause of the very first context load failure.

If you see **many cache misses** while assertions stay accurate, that is primarily a **performance/configuration** issue. If you see **cache hits** while test cases lose independence, that is a **test design/isolation** issue. Never "treat" one problem with the cure meant for the other.

## 17. Optimizing Context Reuse Without Weakening Module Boundaries

Several practices keep suites both fast and trustworthy:

### 17.1. Standardize Configuration When Goals Align

Two `order` module test classes sharing the limit of 3 can inherit `OrderModuleTestSupport` as in Section 7. Place shared settings in one easy-to-audit spot:

```text
OrderModuleTestSupport
├── @ApplicationModuleTest (STANDALONE)
├── @ActiveProfiles("test")
├── @TestPropertySource("orders.max-quantity=3")
└── @MockitoBean InventoryAvailability inventory
    ├── OrderAcceptsTests
    └── OrderRejectsTests
```

For larger groups, you can also build a **composed annotation** for test configurations sharing the same purpose. Still, avoid extracting an annotation just to look terse if it obscures **which module is bootstrapped and which mocks exist**.

### 17.2. Separate Tests with Different Infrastructure and Contracts

A suite of `@ApplicationModuleTest(STANDALONE)` tests with mocks usually starts fast; `DIRECT_DEPENDENCIES` tests with real repositories and Testcontainers require heavier setup. Layer them deliberately:

| Test Group | Context / Infrastructure | Appropriate Optimization |
| --- | --- | --- |
| **Unit** | No Spring needed | Pure Java tests; do not drag in the context cache |
| **Module behavior** | `STANDALONE` + mocked/faked external APIs | Share common support config; avoid pointless profile/property variants |
| **Module dependency integration** | Intentional `DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES` | Pick the smallest scope sufficient to test coupling, not everything |
| **DB integration** | Datasource, entities, migrations, transactions | Reuse container/context where valid; roll back/clean up per-case data |
| **Event-flow integration** | Listeners, transactions, sometimes broker | Use `Scenario` and correlation IDs; wait for completion |
| **Full-application smoke** | Whole-app `@SpringBootTest` | Smaller set sufficient to catch startup/integration wiring errors |
| **Architecture verification** | `ApplicationModules` analysis, no context needed | Runs fast; isolated mandatory gate |

**Do not share contexts purely for benchmarks.** A test requiring a real web server and a test checking a server-free service have different responsibilities. Forcing both to load the full stack just to reduce cache keys can actually increase total runtime while making tests harder to isolate.

### 17.3. Keep `@DirtiesContext` as the Exception

Before adding `@DirtiesContext`, ask:

- Can a field on a fake/bean be reset without rebuilding the whole context?
- Can transaction rollback or record cleanup by ID be used instead?
- Can we wait for async listeners to finish and clean up afterward?
- Can a test that genuinely mutates container configuration be isolated into its own class?

Only when every reasonable answer is "no" does `@DirtiesContext` deserve consideration. Optimizing the cache **does not mean retaining arbitrary state**; it is a deliberate balance between bootstrap cost and clean isolation.

## 18. CI Quality Gates: Fast Context Cache, Yet Architecture Must Still Be Valid

Spring Modulith provides two complementary forms of evidence:

1. **Module behavior/integration tests:** `@ApplicationModuleTest` proves services, repositories, and event flows behave properly within the selected module scope.
2. **Architecture verification:** `ApplicationModules.verify()` validates the model's dependency boundaries regardless of whether Spring contexts are cached.

Dedicated JUnit architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void applicationModulesRespectArchitecturalRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` catches violations of rules enforced by Spring Modulith, such as dependency cycles or illegal access to internal packages. It **needs no Spring `ApplicationContext`** in the test case above, so there is **no reason to force this test into a cached Spring context** just to "optimize" runtime.

A pipeline can use these stages:

```mermaid
flowchart TD
    P[Pull request] --> A[Architecture gate: ApplicationModules.verify]
    A --> U[JUnit unit tests]
    U --> M[Module tests: STANDALONE, common config]
    M --> I[Cross-module / DB / event tests]
    I --> F[Full SpringBootTest smoke / regression]
    M -. Observe performance .-> C[TestContext cache DEBUG stats]
    I -. Observe performance .-> C
    C --> R[Tune configuration based on evidence]
```

### When CI Runs Multiple JVMs

Maven Surefire, Gradle, or CI systems may run tests across **forked JVMs** or independent jobs. Because the static cache is **not shared across JVMs**, never extrapolate a hit/miss number from a laptop to guarantee behavior on parallel runners. When comparing performance, record at least:

- JDK, Spring Framework/Spring Boot/Spring Modulith versions, and test runner.
- Fork count or process groups; test ordering/filtering and parallel execution settings.
- Number of **unique context configurations**, cache hits/misses, and `maxSize`.
- DB/Redis/broker/Testcontainers infrastructure, migrations, and context startup logs.
- Heap/RAM usage and whether any contexts were closed, evicted, or dirtied.

There is no need to **cram all tests into a single JVM** just to boost cache hits if doing so triggers out-of-memory errors or cross-test interference. Choose fork/parallel strategies based on resource limits and suite reliability.

### Avoid Skipping Architecture via Tag Filters

`OrderAcceptsTests` and `OrderRejectsTests` use `@Tag("module")`, while `ModuleArchitectureTests` uses `@Tag("architecture")`. If Gradle only runs:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("module")
    }
}
```

then tests tagged `architecture` will not be run by that task. Configure a separate stage/task or proper filters so the **architecture gate is mandatory**. Caching is never a substitute for correctness: a fast suite that ignores module boundaries is a harmful optimization.

## 19. Practice Exercises

1. Run `OrderAcceptsTests` and `OrderRejectsTests` **in the same JVM** with cache DEBUG logs enabled. Record hits/misses before and after; explain why you should not assert equal context identity by passing data across test methods.
2. Add `OrderHigherLimitTests` with max=5 and `inheritProperties=false`. Observe the cache key change and verify quantity=5 is accepted only when configuration allows it.
3. Rename `@MockitoBean InventoryAvailability inventory` to `stock` in another test class (without modifying the shared superclass). Inspect context customizer/cache logs and explain the **fallback qualifier** role of field names.
4. Add `@ActiveProfiles("external")` to a test class. Explain why the new profile alters the cache key even when the `@Test` methods themselves are unchanged.
5. Create `FixedClockTestConfiguration` and import it into a module test class. Verify the `Clock` bean is used properly and observe cache behavior.
6. Use `@DynamicPropertySource` setting `orders.max-quantity=4` to override `@TestPropertySource` max=3. Vary the supplier value across two subclasses sharing the method and investigate the risk of reusing a context injected with the stale value.
7. Add `@DirtiesContext(methodMode = AFTER_METHOD)` to a test, measuring context loads and runtime. Then remove the annotation and replace it with record cleanup by ID; compare performance.
8. Run multiple test classes with varying properties/mocks/profiles until unique context count grows. Observe eviction when exceeding the default `maxSize` of 32 in a large enough suite; do **not** assume going faster always means raising `maxSize`.
9. Deliberately leave a record in `OrderStore` from an earlier test and rerun methods in a different order. Fix it with unique IDs and `finally` cleanup; explain why the bug was unmanaged state leakage, not the cache hit.
10. Add JPA/H2 or Testcontainers, use `@Transactional`, and verify data rolls back in synchronous tests. Then try `REQUIRES_NEW` or an async listener and add appropriate cleanup.
11. Add a `notification` listener module, a resulting event, and a transaction manager. Use `Scenario` inside one test case with a unique correlation ID; do not rely on events from an earlier test.
12. Introduce a missing-bean error so context loading fails. On Spring Framework 6.2, observe the failure threshold message on a subsequent test sharing the key and locate the root cause in the first load.
13. Split the suite into two forked JVMs (if your build runner supports it) and compare cache statistics against single-JVM mode. Evaluate trade-offs between speed, RAM, and isolation.
14. Intentionally make `order` depend on `inventory.internal`; run `ApplicationModules.verify()` and demonstrate that successful context reuse **does not make an invalid dependency valid**.
15. Configure CI with both `module` and `architecture` tag groups, ensuring the architecture gate is never skipped when the module test job filters tests to save time.

### Pre-Merge Checklist

| Question | Passing Criterion |
| --- | --- |
| Are test instances and the context cache distinguished? | Do not expect `PER_METHOD` to rebuild Spring singletons |
| Do test classes with the same goal use consistent configuration? | Profiles, properties, and mocks/qualifiers are explicitly managed |
| Are configuration changes isolated to separate classes intentionally? | Semantic differences are preserved rather than forcing invalid reuse |
| Do tests create state in singletons/DB/brokers? | Every case has isolated fixtures and proper cleanup/rollback |
| Is `@DirtiesContext` overused? | Contexts are dirtied only when unrecoverable |
| Are dynamic values and Testcontainers lifecycles well defined? | No stale URLs/ports read from a cached context |
| Were cache hits/misses measured instead of guessed from wall-clock time? | DEBUG statistics and JVM runner details reviewed |
| Is the failure threshold understood? | On skipped loads, locate the first bootstrap error |
| Is `@ApplicationModuleTest` treated as a module slice? | `mode`/`extraIncludes` fit the verification target |
| Does the architecture quality gate run? | Mandatory `ApplicationModules.verify()` |
| Does CI use multiple JVMs or parallel tests? | Test isolation does not depend on cross-process reuse |

**Key takeaway:** Spring TestContext caches `ApplicationContext` instances by **merged configuration**, not merely test class names. `@ActiveProfiles`, `@TestPropertySource`, `@MockitoBean`, `@Import`, `@DynamicPropertySource`, and module bootstrap choices can increase context counts, yet not every variant should be eliminated. Share configuration **when test contracts match**, keep contexts separate **when goals differ**, clean up data **at the right lifecycle boundary**, and use `@DirtiesContext` sparingly. Context caching is a speed optimization tool; `ApplicationModules.verify()` and event/database/integration assertions remain the foundation for architectural quality in CI.

### References

- [Spring Framework 6.2 Reference — Context Caching](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework 6.2 Reference — Context Failure Threshold](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/failure-threshold.html)
- [Spring Framework 6.2 Reference — Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Framework 6.2 Reference — @DirtiesContext](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-dirtiescontext.html)
- [Spring Framework 6.2 Reference — @MockitoBean/@MockitoSpyBean](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework Reference — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Modulith 1.4 Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
