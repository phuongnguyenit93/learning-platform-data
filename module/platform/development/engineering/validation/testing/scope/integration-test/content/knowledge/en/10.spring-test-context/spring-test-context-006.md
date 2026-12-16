# Context Caching and Changes That Break Reusability

## 1. Why Can Tests Using Spring Boot Have Vastly Different Runtimes?

A Spring application may initialize many components when building an `ApplicationContext`: datasource configuration, JPA, transaction managers, MVC infrastructure, security filters, message listeners, schedulers, HTTP clients, and migrations. When an integration test runs only a few SQL statements or sends a single HTTP request, **the cost of building the Spring context** can exceed the time spent running every assertion.

Suppose a project has 80 API → service → PostgreSQL test classes. If each class had to build its own context, total runtime could be dominated by Spring startup, migrations, and container connections rather than the logic under verification. The Spring TestContext Framework addresses this by **caching loaded `ApplicationContext` instances**, allowing test classes with compatible configurations to reuse the context.

However, "both use `@SpringBootTest`" **does not mean** "they are guaranteed to share a context." A single differing `@ActiveProfiles`, a distinct set of mock beans, an overridden property, a different slice configuration, or a `@DirtiesContext` can cause a cache miss or force the context to close.

This lesson belongs to the **Spring TestContext** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module focuses on designing integration tests for real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to maintain a stable CI test suite.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the lifecycle of creating, storing, retrieving, evicting, and closing a Spring test `ApplicationContext`.
2. Explain the groups of metadata contributing to the Spring TestContext **cache key**.
3. Identify changes that prevent two superficially similar test classes from sharing a context.
4. Distinguish context caching from **Testcontainers lifecycles**, **test data**, and **transaction rollbacks**.
5. Use `@DirtiesContext` for its intended purpose rather than as a substitute for fixture cleanup.
6. Organize JUnit + Spring Boot + PostgreSQL Testcontainers so multiple test classes can safely reuse contexts.
7. Measure cache hits/misses and diagnose slow startups or datasources pointing to stopped containers in CI.

## 2. How Does the Spring TestContext Cache Work?

### 2.1. Contexts Differ from Test Instances

JUnit Jupiter may instantiate a fresh test class object per method (its default `PER_METHOD` mode), yet doing so **does not require** Spring to create a new `ApplicationContext`. Spring TestContext maintains a shared cache for tests running within a JVM/classloader capable of accessing the same static cache.

~~~mermaid
flowchart TD
    A[JUnit test class starts] --> B[TestContextManager builds merged context configuration]
    B --> C[Compute cache key]
    C --> D{Valid ApplicationContext in cache?}
    D -- Yes --> H[Cache hit: reuse context]
    D -- No --> M[Cache miss: load ApplicationContext]
    M --> P[Store context in cache]
    P --> T[Inject beans and execute test]
    H --> T
    T --> E{Context marked dirty or evicted?}
    E -- Yes --> X[Close / evict context from cache]
    E -- No --> K[Retain for other test classes to use]
~~~

*Test instances*, *test transactions*, *fixtures*, and *ApplicationContext* are separate entities:

| Component | Example | Typical lifecycle |
| --- | --- | --- |
| JUnit test instance | `new CreateOrderIT()` | Per test method under JUnit Jupiter's default |
| Spring `ApplicationContext` | Bean graph, `DataSource`, `MockMvc` | Cached and potentially shared across multiple methods/classes |
| Test-managed transaction | Transaction created by Spring TestContext for `@Transactional` tests | Per test method, typically rolled back at test end |
| Test data | Orders, outbox records, event IDs | Per scenario; must be explicitly isolated/cleaned up |
| Testcontainer | PostgreSQL/Kafka process | Per method, class, context, or JVM by design |
| HTTP mock mapping | WireMock stubs, request journal | Per explicit setup/teardown; not automatically reset by caching |

**Consequence:** a reused context does not automatically delete orders in PostgreSQL, reset Kafka offsets, or restore singleton beans mutated by tests.

### 2.2. Scope of the Cache

The Spring TestContext cache is a **static cache within the test process**, not a system-wide cache:

- Two classes in the same test JVM with compatible cache keys can share an `ApplicationContext`.
- Two Maven/Gradle invocations running in separate JVMs do not share Java static caches.
- With forked test JVMs or separate CI jobs, each process maintains its own cache.
- If tooling or settings launch each class in a fresh process, reuse rates will be very low.
- Sharing an external container across processes **does not** mean the Spring `ApplicationContext` is shared.

Therefore, when evaluating CI duration, know how many test JVMs, tasks, forks, and jobs the suite runs across.

## 3. What Forms Spring's Cache Key?

Spring does not simply key contexts by test class name. It computes keys from the **merged context configuration**, comprising configuration metadata captured by Spring TestContext.

Key contributing groups include:

| Key component | Typical configuration source | When changed |
| --- | --- | --- |
| `locations` | XML/Groovy resource locations in `@ContextConfiguration` | Can produce a distinct key |
| `classes` | Classes in `@ContextConfiguration`, `@SpringBootTest(classes=...)` | Can produce a distinct key |
| `contextInitializerClasses` | `@ContextConfiguration(initializers=...)` | Can produce a distinct key |
| `contextCustomizers` | Context customizers, e.g., from Spring Boot test support, mock/spy overrides, `@DynamicPropertySource` | Can produce a distinct key |
| `contextLoader` | `@ContextConfiguration(loader=...)` | Can produce a distinct key |
| `parent` | Context hierarchy/parent | Can produce a distinct key |
| `activeProfiles` | `@ActiveProfiles` | Can produce a distinct key |
| `propertySourceDescriptors` | Declared test property sources | Can produce a distinct key |
| `propertySourceProperties` | Inline properties from test annotations | Can produce a distinct key |
| `resourceBasePath` | `@WebAppConfiguration` | Can produce a distinct key |

These names represent the metadata groups in Spring TestContext's cache mechanism. Exact implementation details may vary by Spring Framework/Spring Boot version, yet the principle holds: **configurations identified as different must not arbitrarily share a context**.

### 3.1. Example of Two Classes That Can Share a Context

~~~java
@SpringBootTest
@ActiveProfiles("it")
class CreateOrderIT {
    @Test
    void createsOrder() { /* ... */ }
}

@SpringBootTest
@ActiveProfiles("it")
class FindOrderIT {
    @Test
    void findsOrder() { /* ... */ }
}
~~~

If both tests are discovered in the same JVM without differing hierarchy, annotations, or customizers, and the context is neither dirty nor evicted, they **have the opportunity** to share one Spring context.

You cannot guarantee a cache hit solely from the four annotations shown above: package scanning, bootstrap configuration, customizers, context hierarchy, and superclass effects also matter.

### 3.2. Two Classes That Produce Two Different Keys

~~~java
@SpringBootTest(properties = "app.feature.payment-mode=stub")
@ActiveProfiles("it")
class PaymentStubIT {
    @Test
    void usesStubMode() { /* ... */ }
}

@SpringBootTest(properties = "app.feature.payment-mode=live")
@ActiveProfiles("it")
class PaymentLiveIT {
    @Test
    void usesLiveMode() { /* ... */ }
}
~~~

The two inline property values differ, so Spring must not reuse a context configured for stub mode in live mode.

This separation **is right** when scenarios require different beans or config. The optimization goal is not forcing every test onto a single key, but **eliminating unnecessary fragmentation**.

## 4. Changes That Cause Cache Misses or Break Reusability

### 4.1. Different Active Profiles

~~~java
@ActiveProfiles("it")
@SpringBootTest
class OrderRepositoryIT { /* ... */ }

@ActiveProfiles({"it", "kafka"})
@SpringBootTest
class PaymentConsumerIT { /* ... */ }
~~~

Different sets of active profiles produce different keys. That makes sense when profiles genuinely change beans or config under test. Yet if every class invents its own profile name, the suite spawns many functionally identical contexts.

**Tip:** standardize a few meaningful test profiles, such as `it` and `it-messaging`. Do not create `it-order-test-1` per class.

### 4.2. Different Inline Test Properties

~~~java
@SpringBootTest(properties = "app.shipping.retry-count=1")
class ShippingRetryOnceIT { /* ... */ }

@SpringBootTest(properties = "app.shipping.retry-count=3")
class ShippingRetryThreeTimesIT { /* ... */ }
~~~

Inline properties enter the merged configuration. As a result, two classes receive separate contexts even for a single value change.

When the goal is purely testing retry logic, consider narrow tests without a full Spring context. When a property alters how beans initialize, separate contexts are genuinely needed for meaningful results.

### 4.3. Inconsistent `@TestPropertySource`

~~~java
@TestPropertySource(properties = "app.test.clock-mode=fixed")
@SpringBootTest
class FixedClockIT { /* ... */ }

@TestPropertySource(properties = "app.test.clock-mode=system")
@SpringBootTest
class SystemClockIT { /* ... */ }
~~~

Both classes declare different properties. With `@TestPropertySource(locations=...)`, resource locations/descriptors enter the key as well.

**Avoid** adding a harmless property merely to log a class name inside the Spring context; if logs need correlation, log in the test or logger instead of creating a separate context for observability metadata.

### 4.4. Overriding Mock/Spy Beans in the Context

Spring test bean override annotations such as `@MockitoBean` and `@MockitoSpyBean` (Spring Framework 6.2+), or `@MockBean`/`@SpyBean` in older Spring Boot releases, can alter `contextCustomizers`.

Example with two classes:

~~~java
@SpringBootTest
class OrderWithShippingMockIT {
    @MockitoBean
    ShippingClient shippingClient;
}

@SpringBootTest
class OrderWithPaymentMockIT {
    @MockitoBean
    PaymentGateway paymentGateway;
}
~~~

They define different bean overrides, so their context keys differ. Even when overriding the same bean type, details such as bean name/qualifier or annotation metadata can affect how the customizer is constructed. Standardizing mock configurations should therefore be verified with actual logs.

**Version note:** `@MockitoBean` comes from Spring Framework 6.2+, typically paired with Spring Boot 3.4+. Older projects must use compatible annotations/mocking APIs; never copy an annotation absent from your classpath.

**Test quality warning:** optimizing the cache by mocking more dependencies is not automatically better. If a test must verify real communication with PostgreSQL/Kafka, do not mock repositories/brokers merely for faster startup.

### 4.5. Different Test Slices

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerMvcTest { /* ... */ }

@DataJpaTest
class OrderRepositoryJpaTest { /* ... */ }

@SpringBootTest
class CreateOrderIT { /* ... */ }
~~~

These three test types load distinct sets of beans and config. They cannot share one context:

- `@WebMvcTest` focuses on the MVC slice: routing, validation, serialization, and MVC filters/config depending on setup.
- `@DataJpaTest` focuses on the JPA/repository slice; when configured for real PostgreSQL, Testcontainers/infrastructure is still required.
- `@SpringBootTest` loads a broader application configuration.

Having three distinct contexts **is not an architectural flaw**. The mistake is forcing every test onto `@SpringBootTest` when a narrow slice suffices, and then trying to optimize by enlarging the cache.

### 4.6. Different Test Configurations or Imports

~~~java
@SpringBootTest
@Import(TestShippingConfig.class)
class ShippingIT { /* ... */ }

@SpringBootTest
@Import(TestPaymentConfig.class)
class PaymentIT { /* ... */ }
~~~

Adding test configurations alters the bean graph and context customization. Likewise, differing `@ContextConfiguration(classes=...)` produce distinct keys.

If several classes genuinely need the same dependency group, share a common test configuration or composed annotation. Never build one giant configuration containing Kafka, Redis, WireMock, and all mocks just so two tests share a cache key.

### 4.7. `@DynamicPropertySource` and Runtime Properties

`@DynamicPropertySource` typically supplies JDBC URLs, credentials, Kafka bootstrap servers, or mapped ports from Testcontainers to Spring.

~~~java
@DynamicPropertySource
static void registerProps(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
}
~~~

Distinguish two facts:

1. **The method registering dynamic properties** may be reflected in the context customizer/cache key.
2. **Runtime values returned by suppliers** (such as dynamically mapped host ports) are not automatically used to partition container instances in the key.

Therefore, **inheriting the same dynamic-property method from a base class** does not mean subclasses with different containers automatically get separate contexts. Conversely, declaring separate dynamic-property methods per class can create distinct context customizers and reduce reuse.

Do not rely on guesswork: observe real context caching and container lifecycles in a multi-class suite run.

### 4.8. Contexts Explicitly Marked Dirty

`@DirtiesContext` instructs Spring to evict/close the corresponding context from the cache before or after a test according to the specified mode.

Example:

~~~java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest
class ReconfigureGlobalBeanIT { /* ... */ }
~~~

After this class finishes, the context closes and the next class needing that key must reload it. This is right when a test mutates Spring context state in ways unsafe for other tests. However, adding `@DirtiesContext` merely to wipe PostgreSQL data pays unnecessary startup overhead while **shared DB rows can still remain**.

### 4.9. Changes Due to Eviction or Process Forks

Even when two classes share the same key, they may fail to reuse if:

- The context was evicted due to cache size limits (LRU eviction).
- Another class dirtied that context.
- The test ran in a different JVM/classloader.
- The JVM terminated between runs.
- The prior `ApplicationContext` failed to initialize.

Thus, **a cache miss is not always caused by the current test class's own annotations**.

## 5. Decision Table: Which Changes Affect Reuse?

| Change in the test suite | Risk to context cache | Explanation / verification |
| --- | --- | --- |
| Adding a `@Test` method to the same class | Usually does not alter key | Test methods do not define context configuration on their own |
| Two classes with identical `@SpringBootTest` and fully equivalent config | Can reuse | Same JVM, not dirtied/evicted, and keys must truly match |
| Changing `@ActiveProfiles` | Produces different key | Profiles are part of the cache key |
| Adding properties to `@SpringBootTest(properties=...)` | Produces different key | Inline properties enter the key |
| Changing `@TestPropertySource` | Produces different key | Resource/inline properties are part of the key |
| Adding a different `@MockitoBean` | Can produce different key | Bean overrides enter context customizers |
| Switching `@WebMvcTest` to `@SpringBootTest` | Different context | Slice vs. full application have different bean graphs |
| Adding `@Import` test config | Can produce different context | Recognized classes/customizers differ |
| Two classes declare different dynamic-property methods | Can produce different key | Method/customizer metadata differs |
| Container runtime port changes while registration method stays identical | Key not guaranteed to change | Supplier values are not a safe cache-partitioning mechanism |
| Adding `@DirtiesContext` | Intentionally discards old context | Evicts/closes context per mode |
| Test mutates rows in `orders` table | Does not create a new key | Database state and context cache are separate concerns |
| Increasing methods with unique fixtures | Does not change key | Must maintain cleanup and test independence |
| `maxParallelForks` spawns multiple test JVMs | Loses cross-process reuse | Each process has its own static cache |

A helpful rule: **every context variation must have a real testing reason**, not be an accidental artifact of copy-pasted and tweaked test setups.

## 6. `@DirtiesContext`: The Right Tool, Easily Abused

### 6.1. When to Use It?

`@DirtiesContext` is appropriate when a test **modifies the state of the Spring context itself** in ways that cannot be reliably restored:

- Altering bean definitions or internal configuration that persists after the test.
- Intentionally mutating shared context state so other tests cannot safely reuse it.
- Affecting a specific cache or singleton that cannot be safely reset per test.
- Exercising a lifecycle mechanism that leaves the current context invalid.

Common modes include `BEFORE_CLASS`, `AFTER_CLASS`, and per-method modes. Choose the mode based on when the context becomes unusable, not out of habit.

### 6.2. Business Data Is Not the Context

Misguided example:

~~~java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest
class CreateOrderIT {
    @Test
    void createsOrder() {
        // INSERTs into shared PostgreSQL.
    }
}
~~~

When the class ends, Spring closes the context, yet if the PostgreSQL container keeps running and holds data, the inserted order does not vanish.

Prefer instead:

- Test-managed rollbacks **when aligned with threads/transactions and test goals**.
- Unique IDs per scenario and ID-based cleanup.
- Dedicated schemas/databases/containers when tests alter schema structure or cannot isolate by keys.
- Controlled resets for mocks/stubs or mutable singleton state instead of tearing down the entire context unnecessarily.

### 6.3. Cost of `@DirtiesContext`

If a context takes 8 seconds to load and is dirtied after every method in a 20-test class, startup cost repeats many times. This is an illustrative example; actual timings must be measured.

Do not remove the annotation if the test genuinely invalidates the context. Instead, consider **moving dirtying state out of singletons/contexts**, designing independent fixtures, or isolating that behavior into a dedicated class/config to contain its scope.

## 7. Pitfall: Spring Caches the Context While Testcontainers Has Stopped

### 7.1. Two Lifecycles Do Not Synchronize Automatically

Spring TestContext may keep an `ApplicationContext` cached across multiple classes. Meanwhile, the Testcontainers JUnit Jupiter extension manages:

- Instance field `@Container`: container per test method.
- Static field `@Container`: container per test class.

Suppose two classes have compatible context configurations allowing Spring reuse, yet each defines its own static `@Container` PostgreSQL instance:

~~~java
@Testcontainers
@SpringBootTest
class FirstOrderIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", postgres::getJdbcUrl);
        r.add("spring.datasource.username", postgres::getUsername);
        r.add("spring.datasource.password", postgres::getPassword);
    }
}
~~~

When the class ends, the JUnit extension stops its container. If the next class **reuses** the Spring context holding a `DataSource` pointed at the old container, subsequent queries fail to connect. This surfaces especially often with base test classes sharing `@DynamicPropertySource` or configs sharing cache keys while dependency lifecycles change.

~~~mermaid
sequenceDiagram
    participant A as Test class A
    participant J as JUnit/Testcontainers
    participant C as Spring context cache
    participant DB as PostgreSQL container
    participant B as Test class B

    J->>DB: Start container for A
    A->>C: Load context and cache DataSource
    C->>DB: JDBC connection
    A-->>J: Finish tests
    J->>DB: Stop container after class A
    B->>C: Cache hit, retrieve old context
    B->>DB: Query via stale DataSource
    DB--xB: Connection refused / stale port
~~~

**Remember:** the context cache does not know that a Docker container stopped. Likewise, `@DynamicPropertySource` does not turn every new mapped port into a distinct cache key.

### 7.2. Root-Cause Fixes

| Approach | When to use | Trade-offs |
| --- | --- | --- |
| Shared container per test JVM, started once and kept alive long enough | Many classes with equivalent contexts and identical dependency sets | Must isolate data and ensure cleanup |
| Container as a Spring test-managed bean, e.g. `@ServiceConnection` | Spring Boot project supporting it and wanting context-bound lifecycles | Requires compatible dependencies/config |
| Per-class container without reusing stale contexts | Tests mutate schemas or require a fresh process per class | More context reloads, slower runs |
| Deliberate `@DirtiesContext` at the right boundary | Context genuinely invalid after class | More cache misses; must understand ordering and teardown |
| Standardize test config and container lifecycles | Large suite with many classes sharing boundaries | Requires clean test infra design without bundling every dependency |

Never "fix" a stale JDBC URL with `Thread.sleep` or longer timeouts. When the endpoint has shut down, the bug is **resource lifecycle**, not startup speed.

## 8. Example: Organizing Multiple Classes Sharing PostgreSQL and a Spring Context

### 8.1. Goal and Assumptions

Suppose an ordering app exposes `POST /api/orders`, the service writes `orders` and `outbox_events` in the same transaction, and the PostgreSQL schema is applied by migrations when Spring Boot starts.

We want:

- One PostgreSQL Testcontainer **alive for the entire test JVM**.
- Integration test classes sharing the Spring configuration to reuse the context.
- Each test generating unique IDs without relying on other tests' data.
- No `static @Container` stopped by the JUnit extension after each class.
- No Kafka/Redis launched if tests only verify persistence.

This is an integration pattern whose imports, dependencies, and schemas must be adapted to a real project.

### 8.2. Base Class Providing Stable Infrastructure

~~~java
package com.example.shop.testinfra;

import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("it")
public abstract class SharedPostgresIntegrationTest {

    // One instance per JVM/classloader loading this base class.
    protected static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
~~~

In this pattern, the container starts manually, **without** `@Container` causing the JUnit extension to stop it after one class. Container cleanup follows the JVM-wide policy; Testcontainers' resource reaper typically cleans up containers when the JVM exits if enabled and functioning, though CI must also handle killed processes or specialized container runtimes.

Test classes inherit the same configuration. Never call `POSTGRES.stop()` in a subclass's `@AfterAll` while other classes still use it.

### 8.3. First Class: Creating Orders

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.example.shop.testinfra.SharedPostgresIntegrationTest;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

class CreateOrderIT extends SharedPostgresIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndOutboxEvent() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "clientOrderId": "%s",
                      "sku": "BOOK-001",
                      "quantity": 1
                    }
                    """.formatted(clientOrderId)))
            .andExpect(status().isCreated());

        Integer orders = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE client_order_id = ?",
                Integer.class, clientOrderId);

        Integer events = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM outbox_events
                WHERE aggregate_key = ? AND event_type = 'OrderCreated'
                """,
                Integer.class, clientOrderId);

        assertThat(orders).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }
}
~~~

### 8.4. Second Class: Querying Orders

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.testinfra.SharedPostgresIntegrationTest;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

class FindOrderIT extends SharedPostgresIntegrationTest {

    @Autowired JdbcTemplate jdbc;

    @Test
    void readsFixtureCreatedByThisTest() {
        String clientOrderId = UUID.randomUUID().toString();

        jdbc.update(
                """
                INSERT INTO orders(client_order_id, status)
                VALUES (?, 'PENDING')
                """,
                clientOrderId);

        String status = jdbc.queryForObject(
                """
                SELECT status FROM orders
                WHERE client_order_id = ?
                """,
                String.class, clientOrderId);

        assertThat(status).isEqualTo("PENDING");
    }
}
~~~

**Assumptions for both examples:** the application has compatible schemas, migrations, controllers, datasources, and authentication config. The `INSERT` in `FindOrderIT` is an abbreviated fixture; real schemas may require additional columns/foreign keys. When testing the order-reading API, start from HTTP GET or a public service rather than raw SQL alone.

Neither class depends on execution order. `FindOrderIT` creates its own state and **does not** expect `CreateOrderIT` to have created any order beforehand.

### 8.5. What This Pattern Does Not Automatically Guarantee

- The Spring context is reused only if **the entire merged context key** matches; a base class and shared profile enable reuse without forcing it.
- Caching is per JVM. Maven/Gradle spawning multiple test worker JVMs creates multiple PostgreSQL singletons.
- Data is not auto-cleaned when contexts are reused. You still need ID-based cleanup, separate schemas, or goal-appropriate transactions.
- Under parallel execution, whole-table/tenant cleanups or mutable static fixtures can still cause flakiness.
- If tests need real Kafka or HTTP providers, add infrastructure for those boundaries rather than extrapolating from PostgreSQL.
- Changing `@SpringBootTest(properties=...)` or adding dedicated mocks on a subclass gives that subclass a separate context.

### 8.6. Option to Let Spring Manage the Container per Context

With Spring Boot supporting Testcontainers service connections (e.g., Spring Boot 3.1+ with matching dependencies), you can write:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class PostgresITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Classes needing this config can use `@Import(PostgresITConfig.class)`. Spring Boot manages the container bean alongside the `ApplicationContext` lifecycle and supplies connection details to supported auto-configurations. Import annotations/types matching your Spring Boot, Spring Framework, and Testcontainers versions.

The upside is tighter coupling between container and context lifecycles than a `static @Container` stopping after one class. The trade-off: if differing test configs cause cache misses, multiple container beans may start. **Never mix JUnit extension and Spring bean lifecycle management on the same instance** without fully understanding how they interact.

## 9. `@DynamicPropertySource` via a Base Class: A Subtle Trap

A base test supplies the same dynamic-property method to multiple subclasses:

~~~java
abstract class DatabaseBaseIT {

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                () -> currentDatabaseUrl());
    }
}
~~~

If `currentDatabaseUrl()` returns a different URL per subclass or points to a new container per class, Spring may still reuse the previously built context because **the dynamic-property method descriptor in the key does not reflect every future value returned by the supplier**.

Bad example:

~~~text
Class A: dynamic-property method = DatabaseBaseIT.databaseProperties
         → container A, URL A
         → context cache holds DataSource A

Class B: still inherits the same dynamic-property method
         → container B, URL B
         → cache hit may return context holding DataSource A
         → container A already stopped → connection refused
~~~

When dynamic properties genuinely vary across subclasses, one Spring TestContext-permitted approach is dirtying the context at the right boundary so subclasses do not reuse stale state. However, that increases startup cost and requires confirming that closing the context does not stop resources needed by other tests.

Usually three cleaner choices exist:

1. Use **one long-lived shared container** with consistent datasource properties across classes intended to reuse contexts.
2. Use a **Spring-managed container** whose lifecycle tracks the application context.
3. Use **intentionally separate contexts** for scenarios genuinely needing different databases/ports/profiles, paying the load cost explicitly.

Never try to "trick" the cache with random properties; model real infrastructure differences accurately.

## 10. Context Caching Does Not Replace Fixture and Transaction Isolation

### 10.1. One Shared Context, Multiple Independent Scenarios

Suppose two tests share `JdbcTemplate` and PostgreSQL:

~~~java
String idA = UUID.randomUUID().toString();
String idB = UUID.randomUUID().toString();
~~~

Both can use the same Spring context and datasource, yet assertions must query by the test's own ID:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE client_order_id = ?;
~~~

Avoid `SELECT COUNT(*) FROM orders` as proof the API just inserted a record, since rows may belong to another test.

### 10.2. Test Rollbacks Have a Specific Scope

Spring TestContext can open a test-managed transaction for `@Transactional` test methods and roll it back afterward. This helps in certain repository slice tests; it does **not** mean:

- Data committed by an HTTP server on another thread automatically rolls back with the test transaction.
- Data written by a Kafka consumer on a background thread rolls back when the JUnit method finishes.
- Redis caches, Kafka offsets, or HTTP stub mappings automatically revert.
- A test reading uncommitted data inside the same transaction proves the application committed successfully.

To test transaction commits or outbox atomicity, understand transaction boundaries, observe state after operations complete, and clean up appropriately.

### 10.3. Cleanup Must Tie to Ownership

| State | Isolation recommendation | Avoid doing |
| --- | --- | --- |
| PostgreSQL order/outbox rows | Unique UUIDs/correlation IDs, delete by ID when safe | `TRUNCATE` shared tables during parallel runs |
| Kafka messages | Unique event IDs/keys, topic/group isolation if needed | Reading "the first message" regardless of origin |
| Redis keys | Unique prefixes/TTLs, cleanup by owner | `FLUSHALL` on shared Redis |
| WireMock mappings | Dedicated stubs per test/class, reset when no other test is calling | `resetAll` while another test is active |
| Mutable singleton beans | Reset state via clean methods or intentionally separate contexts | Using `@DirtiesContext` to mask hard-to-control mutable state |
| Migrations/schemas | Versioned reference state, dedicated environments for schema changes | Having one test drop a schema used by another class |

### 10.4. When to Use `@Sql`?

`@Sql` can set up or clean up database fixtures via scripts or statements. However, you must understand `@SqlConfig` and test-managed transaction semantics. When seeding fixtures for a consumer running on another thread/transaction, data must **commit before the consumer reads it**. A script running inside an uncommitted test transaction can prevent the listener from seeing the row.

Therefore, do not treat `@Sql` and `@Transactional` as a "magic clean-data charm"; define transaction boundaries, ownership, and wait conditions per scenario.

## 11. Measuring and Diagnosing Cache Hits and Misses

### 11.1. Enabling Spring Cache Statistics

Spring TestContext logs cache statistics via:

~~~properties
logging.level.org.springframework.test.context.cache=DEBUG
~~~

Or the equivalent setting in your test logging configuration. Depending on the test runner and bootstrap timing, configure the logger early enough in your test logging backend so Spring TestContext logs are captured.

Once DEBUG is active, logs show entries like:

~~~text
Spring test ApplicationContext cache statistics:
[DefaultContextCache@... size = ...,
 maxSize = ...,
 parentContextCount = ...,
 hitCount = ...,
 missCount = ...,
 failureCount = ...]
~~~

This is a **format illustration**, not actual project output. Watch **hitCount**, **missCount**, **size/maxSize**, and context load/close events across class execution order rather than comparing raw runtimes alone.

### 11.2. Cache Limits and Eviction

Spring TestContext uses an LRU (least-recently-used) eviction cache. The default limit is typically **32 contexts**, configurable via `spring.test.context.cache.maxSize`, for example via JVM system properties:

~~~bash
mvn test -Dspring.test.context.cache.maxSize=64
~~~

In CI suites with Spring Boot and many integration classes, consider tuning this if logs confirm frequent evictions and runner RAM suffices. **Do not blindly raise it very high**: each cached context holds connection pools, caches, executor threads, or Testcontainers-managed beans, so increasing cache size raises memory and resource demand.

Optimization usually starts by reducing **unnecessary context variants**, then revisiting cache capacity.

### 11.3. How to Investigate a Slow Suite

1. Record class counts, test counts, JVM forks, and total duration.
2. Enable `org.springframework.test.context.cache` DEBUG logging in a diagnostic run.
3. Inspect how hits/misses grow across groups of test classes.
4. List annotation/config differences among classes expected to share contexts.
5. Audit active profiles, test properties, mock/spy overrides, `@Import`, `@DynamicPropertySource`, and `@DirtiesContext`.
6. Check whether contexts are evicted due to excessive keys or a small `maxSize`.
7. Check whether container lifecycles align with the context cache.
8. Modify configuration only after confirming which differences are genuinely needed by test goals.
9. Re-measure duration, context loads, cache hits/misses, and CI flakiness.

### 11.4. Diagnosing "Passes Alone, Fails in Full Suite"

This can stem from ordering/state bugs or lifecycle mismatches:

~~~text
Run CreateOrderIT alone:
  container starts → context loads → test PASSES

Run CreateOrderIT + FindOrderIT:
  first class finishes → container stops
  context stays in Spring cache
  next class reuses context with stale JDBC URL
  test FAILS: connection refused
~~~

Log Testcontainers endpoints/mapped ports (redacting credentials), inspect context cache hits, and track when containers stop. Never increase `Thread.sleep` to cure connections to a stopped container.

## 12. Organizing Test Groups for Reuse Without Losing Coverage

### 12.1. Grouping by Boundary and Dependency Set

| Group | Spring context | Infrastructure | Example |
| --- | --- | --- | --- |
| MVC validation | `@WebMvcTest` with compatible controllers/config | No PostgreSQL needed | Invalid SKU returns 400 |
| Persistence | `@DataJpaTest` or tailored Spring config | Real PostgreSQL if risks involve SQL/transactions | Unique constraints, mappings |
| API → service → DB | Shared `@SpringBootTest` for group | PostgreSQL | Create order + outbox |
| Kafka consumer → DB | Spring context with listeners/DB | Kafka + PostgreSQL | Payment event updates state |
| HTTP client → stub | Appropriate context/client slice | WireMock or HTTP stub | Headers, retries, fallbacks |

A suite with a few **purpose-built context types** beats one monolithic context loading the entire system for every test.

### 12.2. Standardizing Test Infrastructure per Group

If 25 `Order...IT` classes genuinely share an API + PostgreSQL configuration, consider:

- A base class or composed annotation consistently declaring `@SpringBootTest`, `@ActiveProfiles`, and required test properties.
- A shared `@TestConfiguration` when a bean, test clock, or HTTP client must be replaced uniformly.
- Containers living at least as long as the Spring context in use.
- Subclasses refraining from adding unrelated mocks, properties, or profiles.
- Independent fixtures, test IDs, and cleanup.

**Do not turn a base class into a monolith booting Kafka, Redis, PostgreSQL, and every provider stub just to achieve one shared cache key.** Cache reuse is a performance optimization, not an excuse to compromise the real integration boundaries you need to protect.

### 12.3. Balancing Fast Tests and Infrastructure Tests

Pure MVC validation tests belong in fast runs without needing a full Spring context. Tests verifying PostgreSQL constraints or migrations must run against real PostgreSQL even when contexts are reused. Never classify a test as "fast" just because contexts are warm on a laptop; on clean CI, Docker and migrations remain real dependencies.

## 13. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Adding distinct `@SpringBootTest(properties="test.name=...")` per class | Each class gets an unnecessary unique key | Log test names outside context configuration |
| Each class defines arbitrary sets of mock beans | Divergent context customizers, repeated startups | Standardize mocks across slices with shared goals |
| Putting `@DirtiesContext` on every class | Zero reuse opportunity | Dirty only when the context is genuinely invalid |
| Using `@DirtiesContext` to clear `orders` table | Context reloads while DB rows remain | Clean up by ID or use proper transactions/schemas |
| `static @Container` stops after class while context is reused | Stale datasource URL | Synchronize container and context lifecycles |
| One base class starts Kafka/DB/Redis for everything | Wastes resources on unrelated tests | Group infrastructure by seam |
| Using `@DynamicPropertySource` with subclass-varying URLs without accounting for caching | Reuses context with wrong endpoint | Separate contexts deliberately or use a stable shared container |
| Sharing mutable fixtures/static DTOs | Tests interfere despite valid caching | Fresh fixtures per test and immutable value objects |
| Increasing cache size without measuring | Retains too many contexts in RAM | Measure misses/evictions and fix root causes |
| Running multiple JVM forks expecting static cache sharing | Contexts/containers boot multiple times | Budget forks/tasks into CI execution |
| Treating a cache hit as proof of test correctness | Can false-pass from shared state | Assert by ID and against real contracts |
| Retrying CI until green | Masks races and lifecycle bugs | Inspect cache logs, container logs, and fixture ownership |

## 14. Practice Exercises

### Exercise 1 — Distinguishing Cache Keys

Two classes:

~~~java
@SpringBootTest
@ActiveProfiles("integration")
class OrderIT { /* ... */ }

@SpringBootTest(properties = "app.debug-flag=true")
@ActiveProfiles("integration")
class PaymentIT { /* ... */ }
~~~

**Question:** are they guaranteed to share a context? If `app.debug-flag` does not alter behavior under test, how should you clean this up?

**Hint:** different properties create different merged configurations; reuse cannot be assumed. Remove the unnecessary test property and log metadata via a logger rather than a context property.

### Exercise 2 — Why Does `@DirtiesContext` Not Delete DB Rows?

A test inserts an order into a singleton PostgreSQL container and uses:

~~~java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest
class CreateOrderIT { /* ... */ }
~~~

**Question:** after the class completes, is the order automatically deleted? What is the primary cost of this annotation?

**Hint:** no—if PostgreSQL stays up, the record remains. The annotation closes/evicts the Spring context, forcing later tests to reload it; clean up data by ownership instead.

### Exercise 3 — Context Reuse with a Short-Lived Container

Classes A and B both extend `BaseIT` with `@DynamicPropertySource`, yet `static @Container` stops when A finishes. B passes alone, then fails with connection refused after A.

**Question:** does the bug lie in the cache key, container lifecycle, or transactions? Propose two fixes.

**Hint:** container lifetime is shorter than the reusable context; use a long-lived per-JVM container or a Spring-managed container tied to the context. If a fresh container per class is mandatory, separate or close contexts at the right boundary.

### Exercise 4 — Measuring Cache Effectiveness

A module has 40 IT classes. Run statistics show `missCount` climbing almost 1-to-1 with class count, and many classes declare different `@MockitoBean`s while testing only API validation.

**Question:** what strategy makes sense?

**Hint:** consider moving validation tests to `@WebMvcTest`, reducing full application contexts, standardizing needed overrides, and re-measuring. Do not strip needed mocks or cram the whole suite into one giant context.

### Exercise 5 — Will Raising `maxSize` Fix It?

A suite uses 55 distinct configurations with a default 32-context cache limit. Logs show heavy eviction, while CI runners are RAM-constrained.

**Question:** what should you do before raising the limit to 64?

**Hint:** inventory context variants, eliminate meaningless profile/property/customizer differences, use slices where appropriate, and measure memory and hit rates. Raise `maxSize` only if the resource trade-off is acceptable.

### Exercise 6 — Transactions and Shared Data

Two test classes reuse the same `ApplicationContext` and PostgreSQL. Test A creates orders via real HTTP on a server thread; Test B asserts the total `orders` count and occasionally passes even when B's API is broken.

**Question:** did context reuse itself cause the bug? What should Test B change?

**Hint:** context reuse did not directly break the assertion; Test B relied on shared data. Generate a dedicated `clientOrderId` for B, query the record by ID, and handle post-commit/async cleanup rather than counting the entire table.

## 15. Review Checklist for a Spring Integration Test

- [ ] Knows whether the test uses `@SpringBootTest`, a test slice, or explicit context configuration.
- [ ] Has a clear reason for each active profile and test property override.
- [ ] Knows which mock/spy bean overrides alter context customizers.
- [ ] When using `@DynamicPropertySource`, verified runtime value lifetimes and container sources.
- [ ] Does not assume container host ports automatically enter the cache key.
- [ ] Context does not outlive dependencies connected by its datasources or HTTP clients.
- [ ] Does not use `@DirtiesContext` merely because database writes occurred.
- [ ] Fixtures have unique IDs without depending on previously executed test classes.
- [ ] Transaction rollbacks align with test boundaries and do not mask real commits.
- [ ] Consumers/background jobs are awaited with completion conditions and finite timeouts.
- [ ] Under parallel execution, shared mutable resources are isolated appropriately.
- [ ] Checked context cache hits/misses after modifying large suite configurations.
- [ ] Considered LRU eviction and memory usage before changing `spring.test.context.cache.maxSize`.
- [ ] Factored Maven/Gradle forks and CI jobs into the reuse strategy.
- [ ] Test verifies the real interactions it aims to protect rather than mocking everything to cut startup time.
- [ ] On failures, Spring context logs, container logs, test/correlation IDs, and reports are available for diagnosis.

## 16. Conclusion

**The Spring TestContext cache reuses `ApplicationContext` instances by recognized configuration, not by test class name or developer intent.** Differences in profiles, inline properties, test property sources, mock/spy overrides, context customizers, test slices, or `@DirtiesContext` can create new contexts or evict existing ones.

In integration tests using PostgreSQL/Kafka/Testcontainers, pay close attention to **two independent lifecycles**: a cached Spring context can span multiple classes, whereas a JUnit-managed container can stop after one class. Keep dependencies alive long enough for the contexts using them, while keeping business data, transactions, and fixtures isolated per scenario.

Good optimization is not forcing every test class into one context, but **reusing genuinely equivalent configurations**, keeping verified integration boundaries real, and measuring outcomes via cache hits/misses and CI stability.
