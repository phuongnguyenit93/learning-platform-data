# Context Caching Across Module Tests

## 1. Why Can Two Module Tests Share an `ApplicationContext`?

In Spring Modulith, an `@ApplicationModuleTest` typically needs to boot a Spring Boot `ApplicationContext`: locating application configuration, determining application module scope, registering beans, performing dependency injection, and initializing required infrastructure components. These steps take time, especially when a module uses JPA, transactions, listeners, or integration adapters.

**Spring TestContext Framework caches `ApplicationContext` instances.** When a subsequent test requests a context configuration compatible with an already-cached context, the framework can reuse that context instead of rebooting. This speeds up a suite of module tests, while also introducing risks such as state leaking between tests, connections pointing to a stopped container, or an annotation tweak fragmenting the cache.

Get two things right from the start:

- **Reusing a context does not mean reusing test results.** Each test method still needs to prepare its own inputs and assert its own outputs.
- **Reusing a context does not merge two application modules into one.** Spring Modulith still scopes each test class's bootstrap via `@ApplicationModuleTest` and `BootstrapMode`; caching only optimizes instantiating contexts that have compatible configurations.

This topic belongs to the **Bootstrap context** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. We use caching knowledge to write reliable module tests, keep dependency rules verified with `ApplicationModules`, avoid event/database/integration regressions, and design CI quality gates that are both fast and reproducible.

## 2. Cache Lifecycle in Spring TestContext

Conceptually, Spring TestContext operates as follows:

```mermaid
flowchart TD
    T[Test class starts running] --> K[Build context configuration metadata]
    K --> Q{Compatible context in cache?}
    Q -->|Hit| R[Reuse ApplicationContext]
    Q -->|Miss| B[Bootstrap ApplicationContext]
    B --> C[Store context in cache]
    C --> R
    R --> M[Run setup and test methods]
    M --> D{Context marked dirty?}
    D -->|Yes| X[Evict/close context per DirtiesContext semantics]
    D -->|No| N[Retain for other tests to reuse]
```

Spring TestContext's default cache lives in **static memory of the JVM running the tests**, not in a database or a cache file persisted across CI runs. Within the same JVM and the same TestContext mechanism, multiple test classes can share a context if their configuration metadata matches.

Practical consequences:

1. Two test classes with identical configuration **can** receive a previously bootstrapped context.
2. Two test classes in different modules **should not be expected** to share a context when their module scopes or bootstrap conditions differ.
3. A context can be evicted due to `@DirtiesContext` or cache capacity limits.
4. Separate forked test JVMs do not share the in-memory static cache.
5. Booting once does not mean singleton beans are recreated before every test method.

Caching is not meant to “remember business data” or “skip” similar tests. It solely reuses context infrastructure objects when Spring determines the configurations match.

## 3. What Is the Cache Key Based On?

Spring TestContext uses `MergedContextConfiguration` details to decide whether contexts are compatible. Key elements typically include:

| Configuration component | Example | Potential impact |
| --- | --- | --- |
| Configuration classes or resources | `@ContextConfiguration(classes = ...)` | Different configuration sources can produce different cache keys |
| Context loader and initializers | `@ContextConfiguration(initializers = ...)` | Alters how the context is constructed |
| Active profiles | `@ActiveProfiles("module-test")` | Different profiles normally do not share a cache key |
| Property sources and inline properties | `@TestPropertySource(...)` | Different locations or property values produce distinct configs |
| Context customizers | Mockito bean overrides, `@DynamicPropertySource`, Boot test customizers | Different mocks/overrides or dynamic property sources can change the key |
| Parent context | When using context hierarchies | Different parent structure affects caching |
| Web resource base path | When using `@WebAppConfiguration` | Different base paths can change the key |

**The test class name itself is not a general “one context per class” rule.** Two different classes can share a context if all relevant configuration aligns. Conversely, two classes in the same package can spin up two contexts due to differing profiles, mocks, properties, or modes.

Factors such as test execution order, cache eviction, and JVM fork count also determine whether a matching cache key actually results in a cache hit. Therefore, saying “same annotations guarantee sharing” is usually an oversimplification.

### Specifics for `@ApplicationModuleTest`

Spring Modulith Test builds on Spring Boot test infrastructure and adds application module selection. **The selected module scope must be preserved in the test's context configuration**. When an `orders` test and an `inventory` test bootstrap different modules, never assume they share the same bean set just because both carry `@ApplicationModuleTest`.

If two test classes both sit in `orders`, use the same mode, and match on profiles, bean overrides, test configurations, and remaining factors, they are **candidates for context reuse**. The reliable way to confirm in your project's environment is enabling cache statistics or checking startup logs rather than guessing from annotations alone.

## 4. Scenario Table: Which Tests Can Share a Context?

Suppose both tests live under `com.example.shop.orders`:

| Test A | Test B | Reasonable expectation |
| --- | --- | --- |
| Same `STANDALONE`, profiles, mocks, and properties | Equivalent configuration | **Can reuse** the context |
| `STANDALONE` | `DIRECT_DEPENDENCIES` | Different module scope; **do not expect** the same context |
| `@ActiveProfiles("module-test")` | `@ActiveProfiles("integration-test")` | Different active profiles, normally a different cache key |
| `@TestPropertySource(properties = "x=1")` | `@TestPropertySource(properties = "x=2")` | Different test properties create distinct configs |
| Mock `CatalogLookup` | Mock `CatalogLookup` and `PaymentGateway` | Different bean override set, normally a different context |
| Same `@TestConfiguration` | One test imports an extra configuration | Different imported configuration, likely a different context |
| No `@DirtiesContext` | Previous test marked dirty | Context evicted; subsequent test must reboot |
| Run in the same test JVM | Run in a different JVM fork | Static cache is not shared |

This table describes general principles, not a guarantee on hit counts. A test can still miss even with an identical key if the context was evicted or an earlier class marked it dirty.

## 5. Sample Application: `orders` Uses an Out-of-Module API

Suppose the root package and modules are:

```text
src/main/java/com/example/shop/
├── ShopApplication.java                 // @SpringBootApplication
├── orders/
│   ├── CheckoutService.java             // @Service
│   └── CheckoutCompleted.java            // event record
├── catalog/
│   ├── CatalogLookup.java               // public API
│   └── internal/
│       └── DatabaseCatalogLookup.java   // real adapter
└── notifications/
    └── CheckoutListener.java

src/test/java/com/example/shop/orders/
├── CheckoutRulesTest.java
└── CheckoutEventsTest.java
```

With standard module layout, `orders`, `catalog`, and `notifications` are application modules. In a `STANDALONE` `@ApplicationModuleTest`, `orders` business beans are selected; `catalog` implementation beans are not auto-loaded. To test `orders` logic, we provide an identical `CatalogLookup` mock in both test classes.

API belonging to `catalog`:

```java
// src/main/java/com/example/shop/catalog/CatalogLookup.java
package com.example.shop.catalog;

public interface CatalogLookup {
    boolean exists(String sku);
}
```

Event belonging to `orders`:

```java
// src/main/java/com/example/shop/orders/CheckoutCompleted.java
package com.example.shop.orders;

public record CheckoutCompleted(
    String orderId, String sku) {
}
```

Real service in `orders`:

```java
// src/main/java/com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final CatalogLookup catalog;
    private final ApplicationEventPublisher events;

    public CheckoutService(
            CatalogLookup catalog,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.events = events;
    }

    public String checkout(String orderId, String sku) {
        if (!catalog.exists(sku)) {
            throw new IllegalArgumentException(
                "Unknown SKU: " + sku);
        }

        events.publishEvent(
            new CheckoutCompleted(orderId, sku));

        return "ACCEPTED:" + orderId;
    }
}
```

`CheckoutService` does not write to a database in this example. When JPA verification is needed, we add a separate integration test instead of forcing persistence into this logic test unnecessarily.

## 6. Two Compatible Test Classes Can Reuse a Context

### 6.1. First Test: Order Rules

The following example uses `@MockitoBean` available in Spring Framework 6.2+:

```java
// src/test/java/com/example/shop/orders/CheckoutRulesTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
@ActiveProfiles("module-test")
@TestPropertySource(properties = "orders.testing.mode=isolated")
class CheckoutRulesTest {

    @Autowired
    CheckoutService checkout;

    @MockitoBean(name = "catalogLookup")
    CatalogLookup catalogLookup;

    @Test
    void acceptsKnownSku() {
        given(catalogLookup.exists("SKU-1"))
            .willReturn(true);

        assertThat(checkout.checkout("ORD-1", "SKU-1"))
            .isEqualTo("ACCEPTED:ORD-1");
    }

    @Test
    void rejectsUnknownSku() {
        given(catalogLookup.exists("SKU-X"))
            .willReturn(false);

        assertThatThrownBy(() ->
            checkout.checkout("ORD-2", "SKU-X"))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

### 6.2. Second Test: Published Events

```java
// src/test/java/com/example/shop/orders/CheckoutEventsTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
@ActiveProfiles("module-test")
@TestPropertySource(properties = "orders.testing.mode=isolated")
class CheckoutEventsTest {

    @Autowired
    CheckoutService checkout;

    @MockitoBean(name = "catalogLookup")
    CatalogLookup catalogLookup;

    @Test
    void publishesEvent(PublishedEvents publishedEvents) {
        given(catalogLookup.exists("SKU-7"))
            .willReturn(true);

        checkout.checkout("ORD-7", "SKU-7");

        assertThat(publishedEvents.ofType(CheckoutCompleted.class))
            .anySatisfy(event -> {
                assertThat(event.orderId()).isEqualTo("ORD-7");
                assertThat(event.sku()).isEqualTo("SKU-7");
            });
    }
}
```

Both tests:

- Share the target module `orders` and default `STANDALONE` mode.
- Share the active profile `module-test`.
- Share the inline property `orders.testing.mode=isolated`.
- Declare the same Mockito bean with name `catalogLookup` and type `CatalogLookup`.
- Add no distinct test configurations in the snippets above.

Hence they are **reasonable candidates for Spring TestContext context reuse**, provided other configuration elements also match and the context remains cached. Still, the second test receives its own per-test event observation session; do not assume events from the first test carry over into the second.

**Version note:** older Spring Boot projects may need `@MockBean` instead of `@MockitoBean`. The two mechanisms can affect context customizers and cache keys differently; choose consistently with your project stack.

## 7. Does Sharing a Context Mean Mocks Share and Retain Old Stubbing?

A mock is registered as a Spring bean and therefore resides inside the cached context. However, Spring Test's Mockito integrations normally manage **resetting mocks between test methods** according to the default reset policy.

Never write a test relying on `given(...)` from an earlier test staying active. Each test must declare the exact stubs it needs:

```java
@Test
void explicitBehaviorForThisScenario() {
    given(catalogLookup.exists("SKU-9"))
        .willReturn(true);

    assertThat(checkout.checkout("ORD-9", "SKU-9"))
        .isEqualTo("ACCEPTED:ORD-9");
}
```

This snippet sits **inside a test class** with `checkout` and `catalogLookup` fields injected; it is not a standalone Java class.

Distinguish three things:

1. **Spring bean instance:** the singleton `CheckoutService` can persist across multiple test methods when the context is cached.
2. **Mockito stubbing/invocations:** normally reset by the framework's test execution listener; configurable otherwise, so avoid arbitrary assumptions.
3. **Mutable data on real beans:** counters, internal caches, in-memory queues, and stateful fakes **are not automatically reset** simply because a new test method begins.

If you explicitly change the mock reset mode, be aware that state and interactions from earlier tests can leak into later tests. In integration tests involving async work, late calls from another thread can also touch a mock after you thought the test finished.

## 8. Annotations That Fragment the Context Cache

When two seemingly similar test classes boot multiple contexts, compare every configuration element.

### 8.1. `@ActiveProfiles`

```java
@ApplicationModuleTest
@ActiveProfiles("module-test")
class OrdersWithModuleProfile {
}

@ApplicationModuleTest
@ActiveProfiles("database-test")
class OrdersWithDatabaseProfile {
}
```

The two classes have different active profiles, so Spring TestContext normally uses distinct cache keys. Beyond caching, profiles can enable different `@Profile` beans or data configurations, meaning **the runtime contexts genuinely differ**.

### 8.2. `@TestPropertySource`

```java
@ApplicationModuleTest
@TestPropertySource(properties =
    "orders.max-items=3")
class OrdersLimitThreeTest {
}

@ApplicationModuleTest
@TestPropertySource(properties =
    "orders.max-items=5")
class OrdersLimitFiveTest {
}
```

Different property values create distinct context configurations. Do not “standardize” these two tests onto the same property just to raise cache hits if your goal is verifying two genuinely distinct configuration modes.

With `@TestPropertySource(locations = ...)`, resource paths and property source config also define the context. If an external file is modified while a test suite is running, the cache is not obligated to re-check values and build a new context.

### 8.3. `@MockitoBean` and `@Import`

```java
@ApplicationModuleTest
class OrdersCatalogMockTest {
    @MockitoBean
    CatalogLookup catalogLookup;
}

@ApplicationModuleTest
class OrdersCatalogAndPaymentMockTest {
    @MockitoBean
    CatalogLookup catalogLookup;

    @MockitoBean
    PaymentGateway paymentGateway;
}
```

The snippet illustrates **differing sets of bean overrides**; `CatalogLookup` and `PaymentGateway` are illustrative APIs from the application. These classes show only configuration, without `@Test` methods yet.

Spring TestContext inspects context customizers related to bean overrides, so do not expect these two setups to share a context. With `@MockitoBean`, even **the field name used as a qualifier fallback** can affect bean identity and cache keys. Keep field/qualifier names consistent when intending equivalent configs, yet never rename variables solely for micro-optimization if doing so obscures dependency intent.

Similarly, one class with `@Import(FixedClockTestConfiguration.class)` and another without it produce different contexts; supplemental `@TestConfiguration` classes also factor into bootstrap decisions.

## 9. `@DynamicPropertySource`: A Common Misconception About Cache Keys

Integration tests using Testcontainers often need dynamically allocated JDBC URLs or broker addresses:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

class DatabaseTestSupport {

    @DynamicPropertySource
    static void registerProperties(
            DynamicPropertyRegistry registry) {

        registry.add("spring.datasource.url",
            SharedDatabase::jdbcUrl);
    }
}
```

`SharedDatabase` is an illustrative helper with a static `jdbcUrl()` method demonstrating a supplier; the snippet does not launch a container or access a database.

**Crucial point:** `@DynamicPropertySource` contributes to context customization and cache keys via the dynamic property method configuration. Do not assume **each new URL returned by the supplier** automatically generates a new cache key. If subclasses inherit the same method yet point to different dynamic resources, Spring Test can reuse a context whose beans were already initialized with the old value.

Risk example:

1. Test A registers a JDBC URL from Container A and initializes `DataSource`.
2. Container A stops once the test class finishes.
3. Test B uses an equivalent test configuration and receives the cached context.
4. `DataSource` still points to Container A's connection/URL; Test B fails even though Container B is running.

Do not claim every class-scoped container test hits this bug: actual keys depend on `@DynamicPropertySource`, `@ServiceConnection`, configuration classes, annotations, lifecycle, and framework behavior. Yet **infrastructure lifetime must be at least as long as cached context lifetime** is a sound rule for designing integration tests.

## 10. Testcontainers and Caching: Choosing a Stable Lifecycle

Two design approaches are common:

| Strategy | Idea | What to watch out for |
| --- | --- | --- |
| Stable shared container per test JVM/suite | Provides an unchanging endpoint for multiple contexts/test classes | Container lifecycle must outlive all contexts using it; reset data between tests |
| Dedicated container per test class/group | Stronger infrastructure isolation | Avoid reusing a context whose endpoint has stopped; use distinct config/keys or selective `@DirtiesContext` |

Example of **one** test with a PostgreSQL container managed by JUnit/Testcontainers:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class OrdersDatabaseTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void executesRepositoryAssertions() {
        // Prepare fixtures and call the real repository.
        // Assert data and transactions per the application model.
    }
}
```

This is a **test skeleton**: running it for real requires JPA/repositories/entities, migrations, Testcontainers dependencies, and a compatible container runtime. The snippet demonstrates wiring dynamic properties into `Environment`.

Because `@Container static` here has a lifecycle managed per test class by the JUnit extension, never casually reuse that cached context across classes expecting the container to stay alive after its owning class finishes. For large suites, choose an explicit container lifecycle and cache-splitting strategy.

If subclasses inherit the same `@DynamicPropertySource` from a base class while **dynamic properties change between subclasses**, Spring Test guidance often recommends `@DirtiesContext` on the base class when necessary so each subclass gets a fresh config. However, that carries bootstrap cost; grouping tests with equivalent endpoints onto a stable shared resource is better whenever it does not weaken isolation.

## 11. State Leaking Across Tests: A Bigger Problem Than Performance

Because Spring caches `ApplicationContext`, singleton beans inside that context can persist too. Suppose a test uses a fake catalog holding mutable data:

```java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersWithMutableFakeTest {

    @Autowired
    CheckoutService checkout;

    @Autowired
    MutableCatalogFake catalog;

    @BeforeEach
    void resetCatalog() {
        catalog.clear();
    }

    @Test
    void acceptsItemAddedByThisTest() {
        catalog.add("SKU-1");

        assertThat(checkout.checkout("ORD-1", "SKU-1"))
            .isEqualTo("ACCEPTED:ORD-1");
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class FakeConfiguration {

        @Bean
        MutableCatalogFake catalogLookup() {
            return new MutableCatalogFake();
        }
    }

    static class MutableCatalogFake implements CatalogLookup {

        private final Set<String> available =
            ConcurrentHashMap.newKeySet();

        void add(String sku) {
            available.add(sku);
        }

        void clear() {
            available.clear();
        }

        @Override
        public boolean exists(String sku) {
            return available.contains(sku);
        }
    }
}
```

Thanks to `@BeforeEach`, every test starts with a clean fake even though the singleton bean sits inside a cached context. Without resetting, a subsequent test case could accidentally see `SKU-1` from the earlier test. **A test that passes because of leftover state is an untrustworthy test.**

Remember `@BeforeEach` only resets the fake in this example. If another test sharing **the same context** uses this fake without resetting, or if tests run concurrently and mutate the same fake, the hazard remains.

### States That Commonly Require Cleanup

| Component | Automatically reset just because Spring caches contexts? | Strategy |
| --- | --- | --- |
| Mutable singleton fake | No | Reset in `@BeforeEach` or use an immutable fake |
| Mockito mock | Typically reset by Spring Test per mock policy | Stub/verify per test; check lifecycle and async work |
| In-memory service cache | No | Clear caches explicitly; avoid global state |
| Test database | No | Appropriate transaction rollback, isolated fixtures, cleanup |
| Async event processing | Not automatically awaited | Synchronize conditionally with bounded timeouts |
| Kafka topic / Rabbit queue | No | Isolate by topic/queue/group, clean up, mind consumer offsets |
| Static fields / non-Spring singletons | No | Avoid mutable statics or reset explicitly |

## 12. `@DirtiesContext`: When Forcing Context Recreation Is Truly Needed

`@DirtiesContext` is a Spring Test annotation marking a cached context as mutated in a way that makes reuse unsafe. The context is evicted from the cache and closed at the declared point; subsequent tests with matching configuration must reboot.

Example:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import com.example.shop.catalog.CatalogLookup;

@ApplicationModuleTest
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrdersContextMutationTest {

    @MockitoBean
    CatalogLookup catalogLookup;

    @Test
    void exercisesScenarioThatMutatesContextWideState() {
        // A real scenario might mutate bean definitions,
        // environment, or singleton state that cannot be reset safely.
        // Add matching business assertions in the project.
    }
}
```

This illustrates **annotation usage**, not a complete business test case. Mark a context dirty only for a concrete reason; normally stubbing a mock is no reason to dirty the entire context.

Common modes:

- `@DirtiesContext` on a method with `methodMode = AFTER_METHOD`: marks the context dirty after that single test method.
- `@DirtiesContext(classMode = AFTER_CLASS)`: evicts the context after the entire test class.
- `@DirtiesContext(classMode = AFTER_EACH_TEST_METHOD)`: refreshes after every test method; usually expensive.
- Corresponding `BEFORE_*` modes exist when a fresh context is required before a test, though use sparingly and understand their impact on neighboring classes.

**Never overuse `@DirtiesContext` to cure dirty test data.** If only a fake's list or a database table holds leftover data, scoped resets/cleanup are far more efficient.

## 13. Databases, Transactions, and the Truth About Rollback

A common misconception is “the test has `@Transactional`, so data cannot leak between tests.” That holds only within the transaction managed by Spring Test and for operations participating in that transaction.

Example of a test method performing JPA work inside one transaction:

```java
import org.junit.jupiter.api.Test;
import org.springframework.transaction.annotation.Transactional;

@Transactional
class OrdersRepositoryTest {

    @Test
    void writesAndReadsOrder() {
        // Real repository writes/reads data inside the test transaction.
        // By default, Spring Test typically rolls back test transactions
        // after the test method completes.
    }
}
```

This is an illustrative skeleton; a real test needs bootstrap annotations, repositories, entities, fixtures, and assertions. `@Transactional` neither starts an `ApplicationContext` nor guarantees a configured database.

Cases that can **escape rollback**:

1. Logic opening a separate transaction, such as `REQUIRES_NEW`, commits independently of the test transaction.
2. Async listeners/events executing on another thread and opening their own transactions.
3. Messages sent to Kafka/RabbitMQ or HTTP calls outside the JVM.
4. Data seeded in a setup step outside the test method's transaction.
5. Scheduled tasks or background workers continuing after the test method returns.

Context reuse makes such leaks more prone to order-dependent failures, yet **disabling caching does not replace actual data cleanup**. Databases or brokers outside the JVM can retain state even after a Spring context closes.

When designing JPA tests, consider `@Sql` with isolated datasets, explicit cleanup, transaction isolation, or separate databases/containers per test group. Pick strategies by goal rather than wiping the entire database between every method.

## 14. Events and Listeners Can Make Shared Contexts Harder to Control

Suppose `CheckoutService` publishes `CheckoutCompleted`. A `STANDALONE` module test can use Spring Modulith Test's `PublishedEvents` to verify the event was published, while `notifications`'s listener is normally absent if outside the bootstrap scope.

In integration tests with real listeners, however, processing can be **asynchronous** or bound to transaction completion. If a test finishes while the listener is still running:

- The listener may write to the database after the test has rolled back.
- The listener may interact with a singleton/mock just reset for the next test.
- Context reuse keeps threads, executors, and event infrastructure alive.
- `@DirtiesContext` may shut down the context mid-task, without guaranteeing external brokers/databases return to a clean state.

When testing events:

1. Verify **only event publication** in module behavior tests when that is the goal.
2. Verify **real listener completion** in a dedicated integration test with bounded waits (such as Spring Modulith Test's `Scenario` utility).
3. Avoid fixed `Thread.sleep(...)` calls and avoid asserting before async work has a chance to finish.
4. Clean up real data/messages per scenario rather than relying on mock resets or context eviction.
5. Keep listener, executor, profile, and event publication registry configurations consistent within each test group.

**A cache hit does not prove test independence.** A suite can be fast yet flaky if multiple tests share event consumers, tables, or singletons without managing state.

## 15. Read Cache Statistics Instead of Guessing

Spring TestContext provides the `org.springframework.test.context.cache` logger. Enabling `DEBUG` reveals statistics such as current context count, max size, hit/miss counts, and failure counts where supported by the framework.

Example test logging configuration:

```properties
# Example in application-module-test.properties or
# an equivalent loaded logging config source.
logging.level.org.springframework.test.context.cache=DEBUG
```

Or enable this logger in Logback/Spring Boot configuration matching your project framework.

You may see conceptual output like:

```text
Spring test ApplicationContext cache statistics:
size = 5, maxSize = 32,
hitCount = 14, missCount = 5
```

These numbers are **illustrative only**, not actual output from running a test suite. Interpretation:

- `hitCount` increases: context requests were served from the cache.
- `missCount` increases: the framework handled configurations without a cached context available.
- `size` reflects how many contexts are currently held in the cache, not the number of business modules.
- `maxSize` is the active cache capacity limit.

TestContext cache hits may be recorded at multiple points when the framework accesses a context; **do not equate hit count with the number of test classes run**. Observing actual startup counts and test execution times alongside logs gives the true cost.

### Maximum Number of Contexts

Spring TestContext's default cache holds up to **32 contexts** using a **least recently used (LRU)** eviction policy. On versions/frameworks supporting it, this can be tuned via a JVM system property:

```text
-Dspring.test.context.cache.maxSize=64
```

This is a **Spring Test cache configuration parameter**, not a business test property, so do not put it in `@TestPropertySource` expecting one test class to control every test JVM.

Increasing cache size can cut repeated startups when many configurations exist, yet increases memory usage because cached contexts retain infrastructure beans, thread pools, connection pools, JPA metadata, and other resources. Never raise it indefinitely to hide a suite with excessive test configuration variants.

## 16. Why Do Identical Configurations Still Miss the Cache in CI?

Common reasons:

| Symptom | Possible cause | Investigation |
| --- | --- | --- |
| Every test class starts a new context | Different profiles/properties/mocks/`@Import` | Compare annotations and context customizers |
| Context evicted after each class | `@DirtiesContext` present | Check placement and class/method mode |
| Miss count climbs in long suites | Cache full and LRU eviction | Inspect `size`/`maxSize` stats, group test configs |
| Hits locally, misses in CI | Tests split across multiple JVM forks | Check Maven Surefire/Failsafe or Gradle test worker config |
| Context cached, yet test fails DB connection | Old container/resource stopped | Check Testcontainers lifecycle and dynamic properties |
| Mock behavior from previous test appears | Mock reset mode altered or async work still running | Check reset mode and async task completion |
| Fails only when running full suite | Singleton fake, DB, queue, or static field leaking state | Run isolated and grouped; reset/clean up proper resources |
| Many hits, yet suite remains slow | JPA/migrations, brokers, SQL fixtures, async listeners take time | Profile startup vs. execution time separately |

### JVM Forks Are a Natural Cache Boundary

Because the static cache lives inside a single JVM, builds that split tests across multiple processes do not share contexts across processes. That is normal behavior, not a cache bug. Settings like Gradle's `forkEvery` or Maven forking strongly influence hit rates even when test annotations never change.

If a suite has only a handful of classes, do not optimize caching before measuring. In many projects, a single integration test with database migrations and external brokers takes far longer than the savings from pure module test cache hits.

## 17. Context Failure Threshold and the “No Retry” Behavior

Starting in Spring Framework 6.1, TestContext applies a **context failure threshold policy**. The default threshold is **1**: once a cache key fails to load a context enough times, subsequent attempts with that same key can be rejected immediately rather than repeating costly bootstraps.

An easily misunderstood consequence:

- Test A fails context startup due to a missing `CatalogLookup` bean.
- Test B shares the same context configuration, so instead of printing the full bootstrap failure chain again, it reports that the failure threshold was exceeded.
- The root error remains in the first load attempt; locate the earliest stack trace.

This keeps suites from endlessly repeating the same configuration failure, though it **does not fix the error** and does not mean Test B has an independent defect. You can adjust the threshold with JVM property `spring.test.context.failure.threshold` when investigating on supported versions; never raise the threshold just to bury missing-bean errors.

Common CI situation: multiple `@ApplicationModuleTest` classes for one module share a mock/config; if that context configuration breaks, a wave of tests fail together. Look for **the first initialization error** before editing individual test methods.

## 18. Balancing Speed and Isolation

The goal is not “maximum cache hit rate at all costs.” The goal is **trustworthy tests in reasonable runtime**.

### Preferred Practices

1. Keep configurations for module tests serving the same purpose **consistent** across profiles, properties, modes, and mock declarations.
2. Introduce distinct test configurations only when verifying genuinely distinct behaviors.
3. Use immutable fakes or reset mutable fakes in `@BeforeEach`.
4. Avoid mutating bean definitions, global system properties, or mutable statics in one test and expecting subsequent tests to stay unaffected.
5. For databases/brokers, prepare isolated data and resource-specific cleanup rather than relying on context shutdown to wipe state.
6. With Testcontainers, align container lifetime with the lifetime of the cached contexts reusing it.
7. With async events, await completion conditions instead of letting work spill into the next test.
8. Use `@DirtiesContext` only when a context genuinely cannot be reused safely.
9. Enable cache statistics when scaling the suite or optimizing CI runtime.
10. Keep `ApplicationModules.verify()` and critical integration tests; never drop a necessary test simply because it creates a new cache key.

### Anti-Patterns

**Bad:** duplicating the same `@ApplicationModuleTest` across many classes, each with a different `@TestPropertySource` just to set an unused variable. This causes needless context fragmentation.

**Bad:** sharing a stateful fake across multiple classes while only the first class resets it. Tests pass alone yet fail in the full suite.

**Bad:** putting `@DirtiesContext` on every method, forcing DataSource/JPA/transaction infrastructure to rebuild repeatedly when real state could be cleaned via rollbacks/fixtures.

**Good:** standardize test profiles and configs by behavior group, use explicit test doubles at module boundaries, and reset actual state sources.

## 19. Context Caching Does Not Replace Architecture Verification

A cached context may have enough `CatalogLookup` mocks for every `orders` test to pass, while production code still imports a `catalog.internal` class illegally. Or the context boots cleanly while the real `JpaCatalogLookup` has broken SQL because tests always mock it.

Therefore, complementary verification layers are essential:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

| Verification | Question answered | Can caching replace it? |
| --- | --- | --- |
| `ApplicationModules.verify()` | Do inter-module dependencies obey rules? | No; caching only concerns runtime contexts |
| `@ApplicationModuleTest` with mocks/fakes | Is target module logic right given boundary responses? | No; assertions must still run |
| `PublishedEvents` / listener integration tests | Was the event published, and did the real listener process it as expected? | No; must await and assert at the right layer |
| Repository/transaction integration tests | Are mappings, SQL, data, and transactions right? | No; requires real infrastructure and fixtures |
| Test cache statistics | Are contexts being reused efficiently? | This is a performance metric, not a business check |

A solid CI quality gate catches **architectural dependency errors**, **bootstrap/context errors**, and **integration regressions**, rather than merely maximizing context reuse.

## 20. CI Quality Gate and Test Grouping Strategy

A pipeline can be structured as:

1. **Architecture verification:** run `ApplicationModules.verify()` early to block boundary violations fast.
2. **Module behavior tests:** group `@ApplicationModuleTest` classes sharing modes and configs, using mocks/fakes for out-of-module APIs.
3. **Context diagnostics:** when suites slow down or fail at bootstrap, selectively enable cache logs and condition reports.
4. **Database integration:** use databases/containers with explicit lifecycles, separate migrations/fixtures, and verified rollback/cleanup.
5. **Event/messaging integration:** ensure async work finishes before assertions and clean up messages.
6. **Parallel/fork settings:** tune JVM fork counts and parallelism based on CPU, memory, and test state isolation.
7. **Regression checks:** add corresponding tests when altering `@ActiveProfiles`, `@MockitoBean`, `@Import`, `BootstrapMode`, or real adapter configurations.

Adjusting cache configuration is a **performance decision**, not an architectural one. Raising `maxSize` can speed up some suites, yet must never be relied upon for test correctness. Accurate results must hold when tests run individually, in a different order, or on a cache miss.

## 21. Checklist for Diagnosing Unexpected Context Reuse

When tests become flaky or boot too many contexts:

- [ ] Confirm which module the test class sits in and what scope `@ApplicationModuleTest(mode = ...)` selects.
- [ ] Compare `@ActiveProfiles`, `@TestPropertySource`, `@Import`, test configurations, and bean overrides.
- [ ] Check dynamic property methods, container lifecycles, and effective datasource/broker addresses.
- [ ] Check for `@DirtiesContext` on methods, classes, or inherited base classes.
- [ ] Enable DEBUG for `org.springframework.test.context.cache` to inspect hit/miss/size.
- [ ] Check whether mock names, qualifiers, or test customizers alter the cache key.
- [ ] Verify mutable singleton beans/fakes are reset after each test.
- [ ] Check databases and message brokers for leftover data or unfinished async work.
- [ ] Compare local vs. CI JVM fork and parallel execution settings.
- [ ] When a context fails to load, inspect **the first exception** before the failure threshold message.
- [ ] Run `ApplicationModules.verify()` separately to confirm passing mocked tests aren't hiding module boundary violations.

## 22. Self-Check Exercise

Suppose module `orders` has two test classes `CheckoutRulesTest` and `CheckoutEventsTest`. Both use default `@ApplicationModuleTest`, `@ActiveProfiles("module-test")`, identical `@TestPropertySource`, and identical `@MockitoBean CatalogLookup`.

1. Are the two test classes guaranteed to share the same `ApplicationContext`? Name conditions beyond annotations that affect the outcome.
2. If the second test switches to `DIRECT_DEPENDENCIES`, what should you expect regarding module scope and caching?
3. If the second test adds `@MockitoBean PaymentGateway`, what likely happens to the cache key?
4. When Spring TestContext reuses a context, should `given(catalog.exists(...))` stubbing from the earlier test be relied upon for the next test to pass?
5. Is a singleton fake holding a `Set<String>` automatically cleaned by the context cache?
6. What impact does `@DirtiesContext(classMode = AFTER_CLASS)` have on subsequent tests with equivalent configuration?
7. Why does `@Transactional` not guarantee that Kafka messages already sent roll back with the test transaction?
8. If Testcontainers stops Container A while the cache keeps a `DataSource` connected to A, what failure can later tests hit?
9. When a context fails once and equivalent tests report “failure threshold exceeded”, where should you look for the root cause?
10. Does `ApplicationModules.verify()` need the `ApplicationContext` cache to detect invalid module dependencies?
11. What is the default cache size, and why can raising it too high cause problems?
12. If a suite has a high hitCount yet still fails due to async events, what should you investigate before turning off caching?

**Suggested answers:** (1) not guaranteed; full cache keys, eviction, dirty state, JVM forks, and execution order also matter; (2) the bootstrapped module set changes, so do not expect sharing with `STANDALONE`; (3) bean override set differs, typically producing a separate context; (4) no, each test must set up independently; (5) no, explicit reset is needed; (6) that context is evicted after the class finishes, so the next matching test must reboot if needed; (7) the broker is external to the test transaction and side effects commit independently; (8) stale JDBC URL / connection pool and connection failures; (9) the stack trace of the first context load attempt; (10) no, it inspects the architectural dependency model; (11) default 32, too many cached contexts consume heap, threads, and connections; (12) listener completion, database/broker state, transactions, and cleanup.

**Takeaway:** **Context caching optimizes bootstrapping—it does not guarantee state isolation or test correctness**. In Spring Modulith, keep `@ApplicationModuleTest` configs consistent where appropriate, use `@DirtiesContext` selectively, and align Testcontainers lifecycles and event/database cleanup with scope. Maintain `ApplicationModules.verify()` alongside module tests and integration tests so your CI quality gate stays fast while protecting architectural boundaries.
