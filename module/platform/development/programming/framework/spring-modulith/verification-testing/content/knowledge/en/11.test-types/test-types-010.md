# Context Startup Cost Across Test Types

> **Chapter:** Test types  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Evaluating Spring TestContext startup costs per test type, choosing test scopes for Spring Modulith, and optimizing CI duration without losing evidence about dependencies, databases, events, or cross-module communication.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **JVM/test engine startup**, **Spring `ApplicationContext` creation**, **database/container provisioning**, and **test method execution**.
2. Explain why unit tests without Spring incur lower environment overhead, whereas slice/module/integration/E2E tests build differently scoped contexts.
3. Choose `@WebMvcTest`, `@DataJpaTest`, `@JsonTest`, `@ApplicationModuleTest`, `@SpringBootTest`, or architectural tests based on **required evidence**, not solely execution speed.
4. Predict the impact of `BootstrapMode.STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` in Spring Modulith.
5. Understand and observe the **Spring TestContext cache**: cache keys, hits/misses, eviction, `@DirtiesContext`, test profiles, and bean overrides.
6. Design *cold/warm* measurements, separate container latency from build overhead, and avoid conclusions from a single run.
7. Build a multi-layered CI quality gate allocating test cost proportionally to architectural and behavioral risk.

**Key message:** Smaller tests typically give faster feedback, yet **fast does not mean sufficient evidence**. If you need to prove an after-commit event listener or a PostgreSQL unique constraint works, you cannot substitute a mock just to shave off a few seconds of startup.

## 2. What Costs Actually Count as "Context Startup"?

In JUnit/Spring Test, total suite runtime has several components:

~~~mermaid
flowchart LR
    J["JVM startup<br/>Gradle/JUnit"] --> C["Create or retrieve<br/>ApplicationContext"]
    C --> B["Initialize beans,<br/>proxies, auto-config"]
    B --> D["Database/container,<br/>schema, migration"]
    D --> T["Run each test method"]
    T --> X["Cleanup/teardown"]
~~~

This diagram is a conceptual breakdown; **actual steps may overlap**. For example, a container might start before the context requests a datasource, and migrations may execute during context initialization.

Total duration can be approximated as:

\[
T_{\text{suite}} \approx T_{\text{JVM/engine}} + \sum_{c \in C_{\text{unique}}} T_{\text{context},c} + T_{\text{external infrastructure}} + \sum_{i=1}^{n} T_{\text{test},i} + T_{\text{cleanup}}
\]

Where:

- `C_unique` is the set of **distinct Spring test contexts that must be created** within a test process, not necessarily equal to the number of test classes.
- `T_context,c` covers configuration discovery, component scanning, auto-configuration, bean creation, proxying, and steps triggered during context refresh.
- `T_external infrastructure` covers starting PostgreSQL/Kafka/Testcontainers or other test infrastructure; part of this time can overlap with `T_context,c` in wall-clock measurements, so **never add raw log numbers naively**.
- `T_test,i` is execution time for fixtures, assertions, HTTP calls, event waits, transactions, and database queries per test.
- `T_cleanup` includes data cleanup, resource closing, and container shutdown when needed.

This model helps reason about costs; it is **not an exact timing formula**. Real-world measurements must still record start/end timestamps and environmental conditions.

### Cold Start vs. Warm Start

**Cold start:** A context is not yet in the process's Spring TestContext cache; the framework must construct and refresh it.

**Warm reuse:** Another test requests the exact same cached configuration and the context has not been invalidated/evicted; the framework reuses the context, avoiding the full startup cost again.

Consequently, claiming "every `@SpringBootTest` pays a full application startup" is **not always true**. Two test classes sharing the same cache key inside one JVM can share a context. Conversely, ten test classes that look nearly identical yet differ in `@ActiveProfiles` or `@MockitoBean` can spawn multiple contexts.

## 3. Never Assign a Fixed Number to Each Annotation

Startup time is influenced by:

- Number of beans loaded into the context, auto-configuration, and component scanning.
- Number of application modules/dependencies actually bootstrapped.
- Flyway/Liquibase migrations, JPA entity scanning, Hibernate metadata, and query validation.
- Database connections, connection pools, networking, DNS, TLS, and external services if present.
- Spring Security, messaging, scheduling, and async executor configuration.
- Developer laptops vs. CI runners, CPU/RAM, filesystem, caches, I/O, and container images.
- Spring Boot/Spring Modulith/JDK versions; AOT or native images if used.
- Spring TestContext cache hits/misses, JVM fork count, class count, and test execution order.

Therefore, the comparison table below uses **relative cost levels**, not a promise that tests will finish in a specific number of milliseconds.

| Test type | Has Spring `ApplicationContext`? | Typical startup cost | Primary evidence |
| --- | --- | --- | --- |
| **Pure Java unit test** | No | Lowest context cost | Algorithms, validation, domain rules |
| **Architectural test `ApplicationModules.verify()`** | No Spring context needed | Low to moderate from class/module analysis | Package APIs, cycles, and dependency whitelists |
| **`@JsonTest`** | Yes, narrow slice | Usually low | Jackson serialization/deserialization |
| **`@WebMvcTest`** | Yes, web slice | Low to moderate | Controllers, MVC mapping, validation, security slice |
| **`@DataJpaTest`** | Yes, persistence slice | Moderate; can grow with JPA/schema/database | Repositories, entity mappings, queries |
| **`@RestClientTest`** | Yes, client slice | Usually low to moderate | HTTP client adapters and mappings |
| **`@ApplicationModuleTest(STANDALONE)`** | Yes, module-scoped | Depends on module size and auto-config | Module services, wiring, transactions, events, persistence |
| **`@ApplicationModuleTest(DIRECT_DEPENDENCIES)`** | Yes, module + direct dependencies | Can exceed `STANDALONE` | Behavior combined with direct dependencies |
| **`@ApplicationModuleTest(ALL_DEPENDENCIES)`** | Yes, plus transitive dependencies | Can exceed the two modes above | Flows requiring the dependency chain |
| **`@SpringBootTest(webEnvironment = NONE)`** | Yes, full application | Typically larger than slices | Cross-module integration logic without starting a server |
| **`@SpringBootTest(RANDOM_PORT)`** | Yes, full app + real HTTP server | Typically higher than `NONE` | Network request/response and API flows |
| **Tests with Testcontainers/brokers** | Depends on base annotation | Significant extra infrastructure cost | Behavior with real engines/services in test scope |

**Do not assume a strict total ordering:** A `@DataJpaTest` running heavy migrations against an external database can be slower than a simple `@SpringBootTest` hitting a cached context. An `@ApplicationModuleTest` with JPA and several dependencies is also not automatically cheaper than every `@SpringBootTest`.

## 4. Unit Tests: Eliminating Spring Context Overhead When Unneeded

Suppose the domain has a total calculation rule:

~~~java
package com.acme.shop.orders.internal.domain;

import java.math.BigDecimal;

public final class OrderTotalCalculator {

    public BigDecimal calculate(
            BigDecimal unitPrice, int quantity) {

        if (unitPrice == null || unitPrice.signum() < 0
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }

        return unitPrice.multiply(
                BigDecimal.valueOf(quantity));
    }
}
~~~

A corresponding JUnit test:

~~~java
package com.acme.shop.orders.internal.domain;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {

    @Test
    void multiplies_price_without_floating_point_error() {
        var calculator = new OrderTotalCalculator();

        var result = calculator.calculate(
                new BigDecimal("19.99"), 3);

        assertThat(result)
                .isEqualByComparingTo("59.97");
    }
}
~~~

There is no `@SpringBootTest`, `@ExtendWith(SpringExtension.class)`, or bean injection. JUnit still needs the engine/JVM, but **incurs zero Spring `ApplicationContext` creation cost**.

**Sufficient evidence:** Decimal multiplication yields the right result for tested inputs.

**Missing evidence:** Whether the real service uses this calculator, whether transaction configuration is right, or whether data passing through repositories or HTTP is corrupted. Those claims require higher-level tests.

### Common Performance Mistake

~~~java
@SpringBootTest
class OrderTotalCalculatorTest {
    // Only calls new OrderTotalCalculator() and calculate(...)
}
~~~

If a test does not use Spring, this annotation forces context startup or cache lookup, adding cost **without adding evidence** about the calculation. Removing the annotation is a sound optimization because no tested behavior is lost.

## 5. Slice Tests: Starting Only the Contract's Infrastructure

Spring Boot provides test slices that narrow beans and auto-configuration to a target layer. They typically initialize faster than a full context, yet they are not "Spring-free unit tests".

### 5.1. Web Slice with @WebMvcTest

~~~java
package com.acme.shop.orders.internal.web;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import com.acme.shop.orders.OrderManagement;

@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OrderManagement orders;

    @Test
    void rejects_missing_customer_id() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"customerId":"","amount":25.00}
                        """))
                .andExpect(status().isBadRequest());
    }
}
~~~

This is a **snippet depending on `OrderController` having `@Valid` and a matching request DTO**, not a complete application. `@MockitoBean` is available from Spring Framework 6.2 (typically Spring Boot 3.4+); older Boot versions may use `@MockBean`. Choose the API matching your project version.

**Why is the slice faster?** It avoids creating all services, repositories, and other modules. The test observes request mapping, JSON, validation, MVC infrastructure, and any security filters loaded into the slice.

**Does not prove:** That JPA repositories and `OrderPlaced` consumers work. Mocking `OrderManagement` in a web slice is sound **because the contract under test is the controller**, not the service.

### 5.2. JPA Slice with @DataJpaTest

~~~java
package com.acme.shop.orders.internal.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    OrderRepository repository;

    @Test
    void persists_and_queries_an_order() {
        var saved = repository.save(
                new OrderEntity("CUS-1"));

        repository.flush();

        assertThat(repository.findById(saved.getId()))
                .isPresent();
    }
}
~~~

This snippet assumes `OrderEntity` has constructor `OrderEntity(String customerId)` and the repository uses JPA. `@DataJpaTest` may configure default transaction rollbacks and an embedded datasource when applicable. **Costs** include creating the persistence context, DataSource/JPA metadata, and database/schema. With many entities, migrations, or real databases, the slice can start slower than expected.

**Does not prove:** That HTTP endpoints work or transactions commit outside the test's rollback transaction. When you need to test production PostgreSQL native SQL or locking, swap the test database for PostgreSQL Testcontainers.

### 5.3. JSON/Client Slices

`@JsonTest` needs only serialization/deserialization and relevant mapper configuration; `@RestClientTest` targets outbound HTTP client adapters against a mock server. Neither needs to boot the full Spring Modulith application. Still, a client adapter with complex OAuth, SSL, or custom configuration can carry noticeable startup cost.

**Slice selection principle:** Keep real the infrastructure **that determines your assertion's answer**; components outside that boundary can be replaced with fakes/mocks.

## 6. @ApplicationModuleTest: Costs Based on Module Scope and Bootstrap Mode

With Spring Modulith, `@ApplicationModuleTest` initializes a context for the module matching the test's package, optionally adding module dependencies per mode. It typically offers a balanced middle ground between unit/slice tests and full-application integration.

Example layout:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders/
│   ├── OrderManagement.java             # public API
│   ├── OrderPlaced.java                 # public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/OrderRepository.java
├── inventory/
│   └── StockAvailability.java          # public API
└── fulfillment/
    └── internal/OrderPlacedListener.java
~~~

Test placed in package `com.acme.shop.orders`:

~~~java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTest {

    @Autowired
    OrderManagement orders;

    @Test
    void creates_order_through_module_api() {
        long id = orders.placeOrder("CUS-100");

        assertThat(id).isPositive();
    }
}
~~~

This is an **illustrative skeleton**: `OrderManagement.placeOrder` and persistence/test datasource must be implemented in the project. Asserting only `id > 0` provides weak evidence; a complete test should read state back through the module API and check events when required by the contract.

### 6.1. Three Bootstrap Modes

| Mode | Application module scope | Cost and evidence impact |
| --- | --- | --- |
| `STANDALONE` (default) | Test's module | Typically fewer application beans; suits standalone modules or dependencies explicitly stubbed at the boundary |
| `DIRECT_DEPENDENCIES` | Test's module and its direct dependencies | Widens scope to test against real beans in direct dependencies |
| `ALL_DEPENDENCIES` | Test's module and its transitive dependency chain | Larger context; use only when the contract genuinely requires the dependency tree |

Example declaration:

~~~java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithInventoryTest {
    // Placed under package orders, testing flows needing real inventory.
}
~~~

Loading more modules **usually** increases bean counts and startup cost, though there is no strict invariant ordering because of auto-configuration, context caching, and attached infrastructure. A `STANDALONE` class building a cold context can finish slower on a specific run than a `DIRECT_DEPENDENCIES` class reusing a cached context.

### 6.2. Static Dependency Direction Does Not Match Runtime Event Flow

If `fulfillment` imports `orders.OrderPlaced`, the static dependency is `fulfillment → orders`. A test in `orders` with `DIRECT_DEPENDENCIES` does not automatically load `fulfillment`, because `fulfillment` is a **consumer depending on orders**, not a dependency of orders.

To prove the consumer processes events properly, place a test in `fulfillment` with the right mode or write an integration test including both modules. **Never optimize a context by accidentally excluding beans needed to gather evidence.**

### 6.3. Costs Do Not Come Solely from Module Count

A single module using JPA, Flyway, Kafka adapters, or remote clients can still load heavy infrastructure. Conversely, several small pure-Java modules do not necessarily produce an equally heavy context. Measure actual context counts, loaded beans, auto-configuration, and initialized resources rather than merely counting packages.

## 7. Architectural Tests: Verifying Structure Without Bootstrapping Spring

To catch invalid cross-module dependencies, **no Spring `ApplicationContext` is needed**.

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void module_dependencies_are_valid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` enforces architectural rules under the Spring Modulith model, including dependency cycles, access outside module APIs, and declared dependency limits if configured.

The cost here is primarily **analyzing classes/packages and the dependency graph**, not instantiating beans, opening datasources, or starting servlet containers. This test is typically a prime candidate for a quality gate running on every pull request.

**Evidence obtained:** The `orders` module does not import `inventory`'s internal implementation, and configured dependency relationships are valid.

**Does not prove:** That the application context starts cleanly; services inject; SQL is right; or after-commit listeners execute. Fast architectural tests cannot replace runtime tests.

### Optimization Mistake to Avoid

If you delete `ApplicationModules.verify()` to save time while keeping E2E tests, an invalid import into `inventory.internal` can still compile and leave E2E green. Dropping architectural tests **loses module boundary evidence** with negligible real time savings.

## 8. @SpringBootTest: Full Application and HTTP Server

### 8.1. Do Not Start an HTTP Server When HTTP Is Not Needed

~~~java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersFulfillmentIntegrationTest {
    // Inject module APIs and verify events/DB.
}
~~~

`NONE` lets you verify multiple beans/modules inside the application context **without starting an embedded HTTP server**. Choose this when your observation points are Java APIs and database state after events.

`WebEnvironment.MOCK` (the default for `@SpringBootTest`) prepares a mock web environment when applicable without opening a network port. It is not equivalent to `RANDOM_PORT`. If MVC/web layers are unneeded, `NONE` avoids unnecessary web infrastructure.

### 8.2. RANDOM_PORT When Real HTTP Is Part of the Evidence

~~~java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpE2ETest {
    // Send HTTP requests via TestRestTemplate or WebTestClient
    // depending on application type and libraries.
}
~~~

`RANDOM_PORT` boots an embedded server on a random port; tests send requests over real HTTP. This scope fits when you want to verify routing, Jackson, validation, filters/security, and the full path from HTTP entry point to final outcome.

**Additional costs** can include server startup, port binding, web infrastructure, and network calls. Still, E2E tests also wait on events, databases, and external services—and most of that time **is not context startup**.

### 8.3. Value of Full-Context Startup Tests

A `contextLoads` test can catch broken application bootstrapping; that is useful evidence in certain situations. However, creating dozens of separate `@SpringBootTest` classes merely repeating "context loads" creates duplicate overhead, especially when each class tweaks configurations, profiles, or mocks.

**Do not replace every test with full context:** Keep pure Java logic in unit tests; keep controller validation in web slices when deeper layers are unnecessary; keep module-level wiring in `@ApplicationModuleTest` when its scope suffices.

## 9. Testcontainers and Databases: Infrastructure Cost Differs from Context Cost

Testcontainers often lengthens test runs due to image pulls (first run), container startup, readiness waits, connection setup, and migrations. **This is test infrastructure cost** and must be separated from the Spring context cache.

Skeleton example with PostgreSQL:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersPostgresIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void persists_with_postgres() {
        // Inject module API, write/read data, then assert.
    }
}
~~~

This is a configuration skeleton, not a complete test. It requires Testcontainers Jupiter/PostgreSQL dependencies, Spring Boot Testcontainers, a JDBC driver, and a container runtime. `@ServiceConnection` exists in modern Spring Boot (from Boot 3.1), requiring compatible versions.

### 9.1. One Context Creation Does Not Equal One Container Creation

Two distinct reuse mechanisms exist:

- **Spring TestContext cache:** caches `ApplicationContext` instances by configuration inside one test JVM.
- **Testcontainers lifecycle:** manages containers according to declarations and lifecycles controlled by Testcontainers/the test framework.

Never assume the context cache keeps a container alive, or that a live container automatically causes context reuse. When using static `@Container` fields inside individual test classes, containers usually live for that class's lifecycle. **Warning:** If multiple test classes share a cached Spring context whose earlier class's container was stopped, the datasource can point at a dead container. Align container and context lifecycles—such as via a singleton-container pattern or explicitly managed shared fixtures—rather than mixing lifecycles haphazardly.

### 9.2. When Is Infrastructure Cost Necessary?

| Claim | Appropriate infrastructure | Reason |
| --- | --- | --- |
| Exact `BigDecimal` multiplication | No DB needed | DB is outside the claim |
| Controller returns `400` for bad requests | MockMvc web slice | No DB needed when validation lives in web layer |
| Repository runs native PostgreSQL JSONB queries | PostgreSQL Testcontainers | H2 may differ in dialect |
| Event consumer writes task after commit | Real/matching test DB | Requires real transactions and observable state |
| Event publication survives restarts | Durable registry and restart scenario | In-memory events are insufficient |
| HTTP requests route properly over a port | `RANDOM_PORT` | Requires real embedded server |

**Do not spin up a real database just to prove a calculation**, and **do not mock the database** when verifying real SQL, constraints, or transactions.

## 10. Spring TestContext Cache: The Suite's Biggest Lever

The Spring TestContext Framework maintains a static `ApplicationContext` cache per test process. Its goal is avoiding rebuilding an identical context configuration for every test class.

~~~mermaid
flowchart TD
    A["JUnit test class"] --> K["Build cache key from test config"]
    K --> H{"Context in cache?"}
    H -- "Hit" --> R["Reuse ApplicationContext"]
    H -- "Miss" --> N["Create and cache new context"]
    N --> R
    R --> T["Execute test methods"]
    T --> D{"@DirtiesContext or eviction?"}
    D -- "Yes" --> X["Close/evict context when appropriate"]
    D -- "No" --> P["Retain context for reuse"]
~~~

### 10.1. Factors That Produce Distinct Cache Keys

In the Spring TestContext Framework, the cache key is determined by test configuration, including factors such as:

- `@ContextConfiguration`: classes, locations, context initializers, loaders, parents.
- **Context customizers**, including bean overrides like `@MockitoBean` / `@MockBean`, `@DynamicPropertySource`, and other test integration settings.
- `@ActiveProfiles`.
- `@TestPropertySource`: property sources and inline properties.
- `@WebAppConfiguration`: resource base paths where applicable.

Thus, two distinct test classes can still achieve a **cache hit** if their effective configuration matches. Yet adding a profile, a differently named/typed mock bean, or changing a property creates a second context.

**Do not conclude "two classes with the same annotation share a cache key."** In Spring Modulith, module scope and bootstrap mode also affect how the context is configured. Check cache statistics rather than guessing solely from `@ApplicationModuleTest`.

### 10.2. Examples Causing Cache Fragmentation

~~~java
@SpringBootTest(properties = "feature.shipping=false")
class OrdersFeatureOffTest {
    // Context configuration A
}

@SpringBootTest(properties = "feature.shipping=true")
class OrdersFeatureOnTest {
    // Context configuration B: different inline property
}
~~~

These two configurations serve **two distinct claims**, so having two contexts is justified. However, if every test class introduces unnecessary properties or mocks, the suite spawns many contexts purely from test authoring style.

Another example:

~~~java
@ActiveProfiles("test")
@SpringBootTest
class OrdersTestA {
}

@ActiveProfiles({"test", "integration"})
@SpringBootTest
class OrdersTestB {
}
~~~

Different active profiles produce different cache keys. Standardize profiles and test properties when tests share the same environment needs; **do not merge contexts** if doing so erases behavioral distinctions you need to prove.

### 10.3. @DirtiesContext: Use Only When the Context Is Truly "Dirty"

`@DirtiesContext` instructs Spring TestContext not to reuse a context per the annotation's semantics, forcing context disposal/closing and subsequent recreation.

~~~java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(classMode =
        DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest
class MutatesGlobalBeanConfigurationTest {
    // Example only when the test genuinely makes the context unsafe to reuse.
}
~~~

Using `@DirtiesContext` merely to "clean the database after each test" is usually an expensive and misplaced workaround. **Test data** can be cleaned via appropriate transaction rollbacks, isolated fixtures, controlled truncation, or separate schemas; the **Spring context** does not need to be torn down.

Some after-commit event tests **should not** roll back on the test method because listeners run only after commit. In those cases, design unique test data, contract-based cleanup, and proper isolation rather than reflexively adding `@Transactional` or `@DirtiesContext`.

### 10.4. Cache Size, Eviction, and JVM Forks

The Spring TestContext cache defaults to a maximum of **32 contexts** and evicts entries when exceeded. This can be configured via system property `spring.test.context.cache.maxSize`, for instance when you actually observe valid contexts being evicted.

Example passing the property to the Gradle test JVM:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    systemProperty("spring.test.context.cache.maxSize", "64")
}
~~~

**Caution:** Increasing cache size raises memory retention because more contexts stay alive. It will not speed up tests if CI lacks RAM or tests are bottlenecked by databases. Any adjustment should rest on observed cache hit/miss rates, evictions, and RAM usage.

The context cache is **static per process**. If a build spawns multiple JVM test workers/forks, those processes do not share caches. Splitting tests across multiple CI jobs/machines likewise separates caches. Increasing `maxParallelForks` can reduce wall-clock time when infrastructure has headroom, while increasing parallel cold context startups and resource pressure.

## 11. Measure Cache Hits/Misses Instead of Guessing

You can enable DEBUG logging for the Spring TestContext cache to inspect statistics such as cache size, hits, and misses.

Example test logging configuration:

~~~properties
# src/test/resources/application-test.properties (illustrative)
logging.level.org.springframework.test.context.cache=DEBUG
~~~

Or configure equivalent logging in Logback/your test runner, ensuring it applies when TestContext runs. Exact log lines vary across Spring versions; do not hardcode expectations on one exact log string.

### Signals to Record

| Metric | Meaning | How to interpret |
| --- | --- | --- |
| **Cache hit count** | Context requests satisfied by a reusable cached context | High hits are usually positive, though they say nothing about evidence sufficiency |
| **Cache miss count** | Requests requiring a new context for an unseen/evicted key | Rapidly climbing misses may indicate configuration fragmentation |
| **Cache size** | Number of currently retained contexts | Compare against max cap and available RAM |
| **Eviction/close** | Contexts evicted or closed | Check `@DirtiesContext`, cache limits, and lifecycle |
| **Spring startup log** | Per-context/application startup duration | Useful for relative analysis, not equal to total suite runtime |
| **Suite wall-clock** | How long developers/CI wait | Includes JVM, build overhead, containers, and test methods |

Some DEBUG logs are verbose. Enable them during diagnostics or dedicated measurement runs rather than leaving DEBUG enabled on every CI run where log volume carries overhead.

## 12. Fair Measurement: Cold, Warm, and Cost Layers

To compare two test approaches, run in **the same environment** and record experimental conditions.

### 12.1. Three-Layer Experiment

**Tier A — Cold isolated:** Run a single test class in a fresh JVM process; record wall-clock and startup details. This estimates the "first-run startup" price including test-runner overhead.

**Tier B — Warm context reuse:** Run multiple classes with **compatible context configurations** in the same test process; inspect cache hits/misses and total suite time. This captures reuse benefits.

**Tier C — Full CI representative:** Run the suite exactly as CI executes it, including Testcontainers, migrations, test forks, and parallelism settings. This is the key number for quality gate decisions.

Gradle examples (do not run these commands inside this lesson):

~~~bash
# Single test class: useful for relative comparison.
./gradlew test --tests "com.acme.shop.orders.OrdersModuleTest" --rerun-tasks

# Architecture test class without a Spring context.
./gradlew test --tests "com.acme.shop.ArchitectureVerificationTest" --rerun-tasks

# Full suite after configuring the Gradle test task.
./gradlew test --rerun-tasks
~~~

`--rerun-tasks` tells Gradle to re-execute tasks rather than reusing up-to-date task outputs; **it does not guarantee cold JVM, filesystem, Docker image, or Spring context caches if the test framework runs inside the same process as part of a suite**. To measure cold starts, control fork/process boundaries and infrastructure explicitly.

On Windows, you can use `gradlew.bat test ...`. Gradle reports total task duration, **not solely `ApplicationContext` startup time**, so cross-reference Spring logs and container metrics.

### 12.2. Measurement Table Template for Real Numbers

| Run | Test type | JVM fork | Cache hits/misses | Container startup | Total wall-clock | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Unit | Fresh | N/A | None | *Measure* | Pure logic |
| 2 | `@WebMvcTest` | Fresh | *Log* | None | *Measure* | MVC slice |
| 3 | `@ApplicationModuleTest(STANDALONE)` | Fresh | *Log* | Optional | *Measure* | Orders |
| 4 | `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` | Fresh | *Log* | Optional | *Measure* | Orders + inventory |
| 5 | `@SpringBootTest(NONE)` | Fresh | *Log* | Optional | *Measure* | Cross-module |
| 6 | `@SpringBootTest(RANDOM_PORT)` | Fresh | *Log* | Optional | *Measure* | HTTP E2E |
| 7 | Full suite | Per CI | *Log* | Per CI | *Measure* | Reuse/parallel |

**Never fill the table with fake numbers** because results depend on project and hardware. If benchmarks run repeatedly, report median and variance (e.g., p95 or min/max) rather than cherry-picking the fastest single run.

### 12.3. Conditions to Hold Constant

- Same JDK, Spring Boot/Modulith versions, and Gradle/JUnit setup.
- Same RAM/CPU allocation, container runtime, and image-pull policy.
- Same dataset/migrations and machine load.
- Same thread/fork/parallelism settings, or explicitly document differences.
- Same cache state when comparing cold-to-cold and warm-to-warm.
- Count actually initialized contexts, not merely test class count.

When contexts are heavily reused, total suite time can be much lower than the sum of individual class runtimes because **context startup is paid once**.

## 13. Cost Model of a Spring Modulith Suite

Suppose an application has:

- 60 pure Java unit tests.
- 20 web/JPA slice tests.
- 12 `@ApplicationModuleTest` classes across `orders`, `inventory`, `fulfillment`.
- 4 cross-module integration tests with PostgreSQL.
- 2 HTTP E2E tests.

**You cannot infer the number of `ApplicationContext`s solely from 98 test methods.** For example:

| Organization style | Contexts likely created | Characteristics |
| --- | --- | --- |
| Multiple module test classes sharing module/mode/profile | Can reuse context | Fewer cold starts when cache keys match |
| Each class adds a different mock or inline property | Spawns many contexts | Cache misses climb despite similar behavior |
| Multiple classes use `@DirtiesContext` | Contexts invalidated | Repeated re-initialization cost |
| Running across multiple Gradle forks | Separate cache per JVM | Can increase parallel cold contexts |
| Per-class Testcontainers | Extra container lifecycles | Distinct from context cache |
| Splitting tests into independent CI jobs | Each job has its own JVM/cache | Can lower total wall-clock if resources allow, while raising total compute |

### Cost Reasoning Example

Suppose (symbolically, **not measured data**) a context `C_orders` initializes once and subsequent test classes reuse it:

~~~text
Without reuse:
    6 × T_start(C_orders) + Σ T_methods

With reuse:
    1 × T_start(C_orders) + Σ T_methods
~~~

This justifies **standardizing compatible configurations**, not forcing tests with differing contracts to share one context. A shared context stuffed with mocks can start faster while invalidating real wiring evidence.

### Trade-Offs: Speed, Confidence, and Diagnosability

One large `@SpringBootTest` can cover many steps, yet when it fails you must debug across web, service, database, events, and consumers. A focused pyramid of unit/slice/module tests usually surfaces failures closer to their root cause. Keep **a small set of critical E2E tests** to prove end-to-end journeys while maximizing logic coverage at faster layers.

## 14. Optimizing Without Losing Evidence

### 14.1. Usually Safe Optimizations

1. Remove `@SpringBootTest` from pure Java unit tests.
2. Use `@WebMvcTest` for database-independent validation/mapping, and `@DataJpaTest` for repository mappings and queries.
3. Use `@ApplicationModuleTest(STANDALONE)` when the claim stays inside one module; expand dependencies when real behavior from other modules is required.
4. Use Spring-free architectural tests to block invalid dependencies instead of booting the entire app just to check imports.
5. Standardize `@ActiveProfiles` and test properties for tests sharing identical environment needs.
6. Reduce `@DirtiesContext` when the real issue is test data cleanup; clean data with dedicated strategies.
7. Tune JVM forks and Testcontainers lifecycles after measuring bottlenecks, not by intuition.
8. Run low-level and architecture tests on every PR; keep integration/E2E tests mandatory for corresponding high-risk flows.

### 14.2. "Optimizations" That Destroy Evidence

| Practice | Potentially faster? | Why invalid for the claim |
| --- | --- | --- |
| Mocking `OrderRepository` when verifying JPA mapping | Yes | Real SQL/JPA never executes |
| Mocking `OrderManagement` when verifying service + transactions | Yes | Real service wiring/logic never runs |
| Asserting only `PublishedEvents` when proving the consumer committed | Yes | Consumer side effect is never observed |
| Switching PostgreSQL integration to H2 when testing native SQL/locking | Yes | Dialects and semantics differ |
| Dropping `ApplicationModules.verify()` because E2E passed | Possibly | Loses package/dependency verification |
| Using very short `Thread.sleep` for async waits | Possibly | Creates flakiness and false negatives |
| Disabling Security filters in auth E2E tests | Yes | Fails to verify real security boundaries |
| Using `ALL_DEPENDENCIES` so every bean exists | Usually not | Increases cost and blurs test scope |

**Question to answer before optimizing:** Does the component removed from the context belong to the **evidence** required by the claim? If yes, that optimization is not permitted.

## 15. Contexts and Event-Driven Tests: Modulith-Specific Pitfalls

Event-driven module tests must separate at least three claims:

1. Producer **publishes** `OrderPlaced` with the right payload.
2. Producer transaction **commits** and after-commit listeners trigger.
3. Consumer completes its **side effect** in the database, potentially asynchronously.

Minimum scopes differ:

| Claim | Choice | Acceptable cost |
| --- | --- | --- |
| Right event published | `@ApplicationModuleTest` + `PublishedEvents` | Producer context, possibly with DB |
| Consumer receives and creates task after commit | Integration test with producer + consumer | Context with listener, transactions, DB, and async wait |
| Events survive restarts | Reliability test with durable publication registry | Durable storage, failure/restart, and replay |
| Consumer does not import producer's internal repository | `ApplicationModules.verify()` | Module graph analysis, no DB needed |

### Why Can a "Fast Test" Mislead About Transactions?

If a test is marked `@Transactional` and the framework rolls back afterward, `@TransactionalEventListener(phase = AFTER_COMMIT)` or `@ApplicationModuleListener` listeners **may not run** because no real commit occurred. The test fails to verify after-commit communication even though all beans are present in the context.

Conversely, removing rollback to allow real commits without cleaning up data can pollute the suite. The proper solution is **unique/isolated data, proper cleanup**, and timeout-bounded assertions—not wiping every context with `@DirtiesContext`.

### Async Timeouts Are Test Method Cost, Not Startup Cost

A test using Awaitility to wait up to 10 seconds for `fulfillment.hasTask(orderId)` can take time in the consumer, connection pool, or scheduler—even when the Spring context was reused from cache. When a test feels slow, never assume "Spring starts slowly." Break down the time:

~~~text
Total test: 12.0 s (illustrative)
    Context startup/cache lookup: ? s
    Container + migration: ? s
    Business method: ? s
    Async wait: ? s
    Cleanup: ? s
~~~

Each question mark must be replaced with **real measurements**, not inferred from an illustrative 12.0 seconds total.

## 16. Troubleshooting: Why Is the Suite Slow?

| Symptom | Likely cause | How to inspect |
| --- | --- | --- |
| First test class slow, subsequent ones fast | Cold context, then cache reuse | Check Spring startup logs and cache hits |
| Every `@SpringBootTest` class restarts context | Different cache keys, `@DirtiesContext`, or separate JVM forks | Compare profiles, properties, mocks, and cache stats |
| Continuous cache misses across "similar" tests | Different context customizers/bean overrides | Check `@MockitoBean`, `@DynamicPropertySource`, and configuration |
| Suite slows down after adding `ALL_DEPENDENCIES` | More modules/beans or attached infrastructure | Compare startup logs, scope, and actual bean counts |
| JPA slice runs slowly | Hibernate metadata, schema/migrations, or datasource | Measure DB readiness/migrations and queries separately |
| Testcontainers slow only on first run | Image pull / container startup / readiness | Check container logs, image cache, and lifecycle |
| Cache hits yet tests remain slow | Test methods, SQL, async waits, I/O | Instrument individual test steps |
| CI much slower than local | CPU/RAM, I/O, network, concurrency | Compare environments and phased timings |
| Suite consumes high RAM after raising cache size | Keeping many live contexts in memory | Monitor heap and reduce fragmentation/forks |
| Event integration test hangs | Listener failure/rollback/not registered, Awaitility timeout | Check consumer logs, transactions, and database state |
| Tests pass individually yet fail together | Shared data, execution order, container lifecycle | Isolate fixtures and verify resource ownership |

When bottlenecks come from database migrations or containers, changing Spring annotations will not address the root cause. When delays come from context cache misses, tuning SQL will not fix bootstrap overhead. **Diagnose the right cost layer before optimizing.**

## 17. Designing a Cost- and Risk-Aligned CI Quality Gate

A practical quality gate can layer checks while ensuring critical verifications still run:

~~~mermaid
flowchart LR
    PR["Pull request"] --> F["Fast gate<br/>unit + architecture"]
    F --> M["Module gate<br/>slice + @ApplicationModuleTest"]
    M --> I["Integration gate<br/>DB + event"]
    I --> E["Critical E2E<br/>HTTP + workflow"]
    E --> G{"Mandatory pass?"}
    G -- "Yes" --> OK["Allow merge/release"]
    G -- "No" --> NO["Diagnose and fix"]
~~~

| Gate | Risk protected | Suggested cadence |
| --- | --- | --- |
| Unit tests | Domain logic | Every PR |
| `ApplicationModules.verify()` | Cycles/API/dependency violations | Every PR, mandatory |
| Slice tests | MVC/JPA/JSON/client adapters | Every PR |
| `@ApplicationModuleTest` | Module bean wiring and use cases | Every PR touching the module |
| Cross-module integration | Transactions, events, database, and consumers | Every PR for critical flows |
| Reliability tests | Retries, rollbacks, idempotency, registry | Infra-enabled CI, risk-based |
| API E2E | HTTP entry points and end-of-flow outcomes | Selected essential flows as gate |

Splitting jobs enables parallel execution, yet **each job brings its own cache/JVM/infrastructure**; total compute and cold startups may increase. Evaluate three metrics together: *PR wait time*, *total CPU/container cost*, and *test stability*.

Do not adopt a blanket rule like "E2E is slow so always drop it from PRs" for every system. If a flow carries severe business risk, protecting it before merge/release outweighs saving a few seconds. Conversely, you do not need a giant E2E test to verify calculation branches already covered quickly by unit tests.

### Baselines and Performance Regression Alerts

A team can track:

- **Cold context startup** for representative test groups.
- **Total suite wall-clock** at the PR gate.
- **Cache hits/misses and distinct context counts**.
- **Container startup/migration times**.
- **p50/p95** durations for integration/E2E groups.
- **Flaky/retry rates** for asynchronous tests.

Alert thresholds should rest on measured baselines from your own repository and CI. For instance, a target like "do not regress more than 20% above baseline across stable runs" can serve as an optional team policy, **not a mandatory Spring Modulith standard**. Before failing a PR solely on performance, check whether CI runners changed or experienced abnormal contention.

## 18. Hands-On Exercises

### Exercise A — Classifying Costs

For each test below, determine whether a Spring `ApplicationContext` is created, what infrastructure starts, and what evidence is gathered:

1. JUnit calculating a `BigDecimal` total.
2. `ApplicationModules.of(ShopApplication.class).verify()`.
3. `@WebMvcTest(OrderController.class)` with `MockMvc`.
4. `@DataJpaTest` using H2.
5. `@ApplicationModuleTest` for the `orders` module.
6. `@SpringBootTest(NONE)` for `orders → fulfillment`.
7. `@SpringBootTest(RANDOM_PORT)` combined with PostgreSQL Testcontainers.

### Exercise B — Designing a Benchmark

Build a results table following Section 12's template, running at least three repetitions in the same environment for each test type. Record:

- JVM/fork and cache state.
- Context hits/misses.
- Whether Testcontainers was used.
- Total wall-clock time.
- Where most time was spent.

Compare cold-to-cold and warm-to-warm. Never conclude "annotation A is always faster than B" from a single measurement.

### Exercise C — Investigating Cache Fragmentation

Create two nearly identical test classes differing by one `@TestPropertySource`. Inspect Spring TestContext cache stats, then standardize configurations when both classes genuinely share the same goal.

**Explain:** Why did they get different cache keys, and when is keeping two separate contexts the right choice?

### Exercise D — Using @DirtiesContext

Pick a test currently using `@DirtiesContext` to wipe the database. Redesign fixtures using unique data and proper cleanup/rollback. Measure cache misses and suite duration before and after. Do not use rollback on `AFTER_COMMIT` event tests when committing itself is the behavior under verification.

### Exercise E — Comparing Spring Modulith Bootstrap Modes

Place a module test in `orders`, and try `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` in turn. Record which dependencies enter the context and cold startup durations. Explain why modes loading more modules are not necessarily needed for producer-only `PublishedEvents` tests.

### Exercise F — Optimizing While Preserving Evidence

An existing test uses `@SpringBootTest(RANDOM_PORT)` merely to test a total multiplication. Convert it to a unit test and document that no evidence was lost. Next, consider an `orders → fulfillment` test requiring an after-commit listener: may it be converted into a unit test mocking the publisher to cut costs? Explain what evidence would be lost.

### Self-Assessment Questions

1. Why does the number of test classes **not equal** the number of `ApplicationContext` creations?
2. How do `@SpringBootTest(NONE)` and `RANDOM_PORT` differ in components and evidence?
3. Is a `@DataJpaTest` always faster than every `@SpringBootTest`?
4. What does `@DirtiesContext` do to context reuse?
5. When increasing `maxParallelForks`, is the Spring TestContext cache shared across JVMs?
6. Why are Testcontainers lifecycles and the TestContext cache not the same mechanism?
7. When `PublishedEvents` contains an event, what remains unproven about listeners and transactions?
8. If architectural tests are very fast, why are database-backed integration tests still required?

## 19. Checklist Before Choosing or Optimizing a Test Type

- [ ] The claim to prove is clearly stated.
- [ ] Assertions observe real outcomes, not just mocks.
- [ ] Mandatory Spring/infrastructure components that must be real are identified.
- [ ] The smallest scope among unit, slice, module, integration, or E2E with **sufficient evidence** is chosen.
- [ ] Context startup is distinguished from container/database startup and test method duration.
- [ ] Cold/warm runs and Spring TestContext cache hits/misses are observed if context overhead is suspected.
- [ ] Profiles, test properties, and bean overrides are consistent across tests sharing a configuration.
- [ ] `@DirtiesContext` is not used merely to wipe data when better options exist.
- [ ] Event tests use real commits, bounded async waits, and isolated data.
- [ ] `ApplicationModules.verify()` rules still run in CI.
- [ ] Expensive-infrastructure tests are kept whenever that infrastructure belongs to required evidence.
- [ ] What the test does not prove is clearly documented.

## 20. Key Takeaways

**Context startup cost** depends not only on annotations, but also on bean counts, auto-configuration, module scope, transactions/databases, container lifecycles, the Spring TestContext cache, and JVM forks. Unit and architectural tests avoid creating a Spring context; slice tests load only relevant technology layers; `@ApplicationModuleTest` scopes by application module and bootstrap mode; `@SpringBootTest` serves broader integration, with `RANDOM_PORT` when a real HTTP server is part of the contract.

When optimizing a Spring Modulith test suite, **measure cold/warm runs and cache hits/misses first**, trim unnecessary contexts, and **never mock or drop components essential to your evidence**. Combine `ApplicationModules.verify()` with module tests, event/database integration tests, and key E2E tests in your **CI quality gate** to keep feedback fast while blocking invalid dependencies and behavioral regressions.
