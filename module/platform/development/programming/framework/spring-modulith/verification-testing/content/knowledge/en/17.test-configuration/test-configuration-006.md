# DynamicPropertySource for Dynamically Running Dependencies

In a Spring Modulith integration test, not every dependency has a fixed address. PostgreSQL running via Testcontainers may be assigned a random port; Redis, Kafka, or a mock HTTP server may also only know their address after startup. If you hard-code `localhost:5432` or use a URL from a developer's machine, tests easily fail in CI, connect to the wrong environment, or pass against a service that does not belong to the test.

Spring Framework provides `@DynamicPropertySource` together with `DynamicPropertyRegistry` to **inject values generated during test execution into the Spring `Environment`**. When a Spring bean needs a JDBC URL, hostname, or port, it reads the property supplied by the active test resource instead of relying on a static address.

This lesson belongs to the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Its goal is to verify architectural boundaries with `ApplicationModules`, practice `@ApplicationModuleTest` with dynamically running external dependencies, check events/databases/integration, and put these checks into CI quality gates to prevent invalid dependencies and regressions.

> **Clarify from the start:** a "dynamically running dependency" here means **external infrastructure or services started during a test** (databases, brokers, mock servers), **not** a mechanism to discover or permit a new application module. `@DynamicPropertySource` does not change the module graph analyzed by `ApplicationModules.verify()`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why tests with databases/containers/HTTP servers on dynamic ports need `@DynamicPropertySource`.
2. Write a `static` method accepting a `DynamicPropertyRegistry` and registering properties with a `Supplier`.
3. Understand the mechanism whereby **values are retrieved when properties are resolved**, rather than all captured eagerly at registration time.
4. Combine `@ApplicationModuleTest` and Testcontainers to test **real repositories/JDBC** within a module.
5. Know when to use `@DynamicPropertySource`, `@TestPropertySource`, `@ActiveProfiles`, `@TestConfiguration`, and `@ServiceConnection`.
6. Avoid bugs caused by **containers not yet started**, reading mapped ports too early, context caches reusing stale endpoints, or unexpected property overrides.
7. Distinguish event producer tests, event consumer tests, and post-commit transaction tests.
8. Build a CI quality gate verifying both module architecture and runtime dependencies and data.

## 2. Static Dependencies and Dynamically Running Dependencies Are Two Different Layers

Suppose the retail application has three application modules:

```text
com.acme.shop
├── ShopApplication
├── inventory/
│   ├── StockAvailability
│   └── internal/
│       └── JdbcStockAvailability
├── orders/
│   ├── OrderOperations
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       └── DefaultOrderOperations
└── notifications/
    └── internal/
        └── OrderPlacedListener
```

`orders` code references the `inventory.StockAvailability` interface, so the architecture graph has an **`orders → inventory`** edge. `notifications`'s listener references `orders.events.OrderPlaced`, creating a **`notifications → orders`** edge. These are **static dependencies between Java types**, used by Spring Modulith to verify module boundaries.

```mermaid
flowchart LR
    N["notifications"] -->|"OrderPlaced"| O["orders"]
    O -->|"StockAvailability"| I["inventory"]
```

Meanwhile, `JdbcStockAvailability` in the `inventory` module connects to PostgreSQL. PostgreSQL is an **external runtime service**, not a fourth application module:

```mermaid
flowchart LR
    O["orders"] -->|"interface"| I["inventory"]
    I -->|"dynamic JDBC URL"| DB[("PostgreSQL container<br/>host + port assigned by Testcontainers")]
```

| Question | Tool that answers it |
| --- | --- |
| Is `orders` allowed to reference `inventory`'s API? | `ApplicationModules.verify()`, `allowedDependencies`, public API |
| Does the test run only `inventory` or also load `orders`? | `@ApplicationModuleTest` and bootstrap mode |
| Which host/port is PostgreSQL listening on? | Testcontainers or test infrastructure tooling |
| How is that JDBC URL passed into Spring? | `@DynamicPropertySource` / `DynamicPropertyRegistry` |
| Do queries, transactions, or schemas actually work? | Database/integration tests with data assertions |

**Do not confuse:** supplying `spring.datasource.url` to the test context **does not mean** the test checked application module boundaries; and `verify()` passing **does not mean** the database is ready for connections.

## 3. Mechanism of @DynamicPropertySource

Annotation and registry to import:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
```

Standard method shape:

```java
@DynamicPropertySource
static void registerDynamicValues(DynamicPropertyRegistry registry) {
    registry.add("external.api.base-url", () -> "http://localhost:12345");
}
```

The example above only illustrates **syntax**; a fixed URL is not the main reason to use `@DynamicPropertySource`. For dynamically running services, the supplier retrieves the real host/port at runtime.

### Key requirements

1. The method annotated with `@DynamicPropertySource` must be **`static`**.
2. The method accepts **exactly one parameter** of type `DynamicPropertyRegistry`.
3. `registry.add(name, supplier)` requires a **`Supplier`**, not a precomputed string/int value.
4. When building the test `ApplicationContext`, Spring TestContext registers the dynamic properties into `Environment`.
5. The supplier is invoked **when the property is resolved**; do not assume it is called only once.
6. `@DynamicPropertySource` does not start containers, wait for arbitrary services to be ready, or register application beans.

Example with a declared container:

```java
@DynamicPropertySource
static void postgresProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Here `postgres` is a `static PostgreSQLContainer<?>` field managed by Testcontainers. `postgres::getJdbcUrl` is a **method reference**, equivalent to the supplier `() -> postgres.getJdbcUrl()`.

### Supplier vs. eager value

```java
// CORRECT: pass a function that retrieves the value when Spring resolves the property.
registry.add("spring.datasource.url", postgres::getJdbcUrl);

// CORRECT: a lambda is also a Supplier.
registry.add("spring.datasource.url", () -> postgres.getJdbcUrl());

// WRONG: a String result is not a Supplier.
// registry.add("spring.datasource.url", postgres.getJdbcUrl());
```

**A practical detail:** a lazy supplier does not guarantee the container will start at the right moment by itself. If Spring resolves a property before the service is ready, the supplier can still throw an error or return an unusable endpoint. Infrastructure lifecycle must be managed **separately** and coordinated with test bootstrapping.

## 4. How Does @DynamicPropertySource Participate in Property Precedence?

In Spring TestContext, properties registered via `@DynamicPropertySource` have **higher precedence** than values from `@TestPropertySource`, system properties, environment variables, and many standard application sources.

Example:

```yaml
# src/test/resources/application-integration.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/fallback
```

```java
@TestPropertySource(properties = {
    "spring.datasource.url=jdbc:postgresql://localhost:5433/test"
})
```

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
}
```

If all three sources are active, **the value returned by the container via the dynamic property** wins over the two statically declared URLs.

| Source | Example | Result when sharing the same key |
| --- | --- | --- |
| Profile-specific Config Data | `application-integration.yml` | Standard configuration source |
| Inline test property | `@TestPropertySource(properties = "...")` | Higher precedence than Config Data |
| Dynamic property | `registry.add("spring.datasource.url", postgres::getJdbcUrl)` | **Higher precedence than `@TestPropertySource`** |

This shows the precedence among sources **relevant to this lesson**, not an exhaustive summary table of all Spring Boot configuration sources. Mechanisms such as `ConnectionDetails` created by `@ServiceConnection` have their own connection-selection rules; do not reduce them to a simple row in a `PropertySource` table.

### Assert actual values instead of guessing

```java
@Autowired
Environment environment;

@Test
void datasourceUrlComesFromThisContainer() {
    assertThat(environment.getProperty("spring.datasource.url"))
            .isEqualTo(postgres.getJdbcUrl());
}
```

The snippet above is a method/field placed **inside the test class that declared the container and dynamic property**, with appropriate `Environment` and AssertJ imports. For JDBC URLs containing username/password, **do not log full credentials** to CI; only compare necessary values and keep secrets out of failure messages.

## 5. Production Example: The inventory Module Uses Real JDBC

To illustrate dynamic infrastructure meaningfully, we use real PostgreSQL in Testcontainers. Production code knows nothing about containers; it only depends on Spring's `JdbcTemplate` and `DataSource` configured for the target environment.

Application class:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

### 5.1. Public API of inventory

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

Because the interface sits in the `inventory` base package, the `orders` module can use it as the default public API. SQL queries and repositories/adapters remain inside `inventory.internal`.

### 5.2. JDBC implementation internal to inventory

```java
// src/main/java/com/acme/shop/inventory/internal/JdbcStockAvailability.java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
class JdbcStockAvailability implements StockAvailability {

    private final JdbcTemplate jdbc;

    JdbcStockAvailability(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public boolean available(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            return false;
        }

        List<Integer> quantities = jdbc.query(
                "SELECT available_quantity FROM inventory_stock WHERE sku = ?",
                (rs, rowNum) -> rs.getInt("available_quantity"),
                sku
        );

        return !quantities.isEmpty() && quantities.get(0) >= quantity;
    }
}
```

This is a minimal JDBC implementation. The `inventory_stock` table must be created by the project's migrations/schema or by a test fixture. In real production environments, transactions, concurrency control, negative-quantity validation, locking, and reservation workflows may be needed — those behaviors are **not yet verified** by `available(...)` alone.

## 6. @ApplicationModuleTest Using a PostgreSQL Container

Place the test in `inventory`'s package so Spring Modulith bootstraps only that module under the default `STANDALONE` mode:

```java
// src/test/java/com/acme/shop/inventory/InventoryPostgresModuleTest.java
package com.acme.shop.inventory;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ApplicationModuleTest
@ActiveProfiles("integration")
class InventoryPostgresModuleTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    StockAvailability inventory;

    @BeforeEach
    void prepareData() {
        jdbc.execute("""
                CREATE TABLE IF NOT EXISTS inventory_stock (
                    sku VARCHAR(64) PRIMARY KEY,
                    available_quantity INTEGER NOT NULL
                )
                """);

        jdbc.update("DELETE FROM inventory_stock");
        jdbc.update(
                "INSERT INTO inventory_stock (sku, available_quantity) " +
                "VALUES (?, ?)",
                "SKU-42", 5
        );
    }

    @Test
    void readsStockFromRealPostgres() {
        assertThat(inventory.available("SKU-42", 3)).isTrue();
        assertThat(inventory.available("SKU-42", 6)).isFalse();
        assertThat(inventory.available("SKU-UNKNOWN", 1)).isFalse();
    }
}
```

### What does this test verify?

1. `@Testcontainers` and `@Container` coordinate to manage the PostgreSQL container lifecycle for the test class.
2. Docker may map the container's PostgreSQL port to a **non-fixed host port**.
3. `@DynamicPropertySource` registers the **actual JDBC URL, username, and password** provided by the container.
4. Spring Boot auto-configuration creates `DataSource`/`JdbcTemplate` using those connection details when the required JDBC dependencies are on the test classpath.
5. `@ApplicationModuleTest` selects the `inventory` module; Spring instantiates the real `JdbcStockAvailability` instead of a fake.
6. `@BeforeEach` creates the minimal table and seeds data for each test method.
7. Assertions verify **real queries against PostgreSQL** return results matching the fixture.

**Boundary:** this test does not test the entire `orders → inventory` workflow, nor does it verify stock-reservation transactions or event consumers. It only verifies the `inventory` module against a real database within the illustrated scope.

### Requirements for the code to run

The example assumes the project uses a Java version supporting text blocks and includes:

- Spring Boot JDBC starter or configuration providing `JdbcTemplate` and `DataSource`.
- PostgreSQL JDBC driver.
- Spring Boot test and Spring Modulith test starter.
- Testcontainers `postgresql` along with `junit-jupiter`.
- A working Docker/container runtime locally and in CI.
- No other schema initializer/migration conflicting with the illustrative `inventory_stock` table.

**Writing this article does not run Gradle, Maven, Docker, or real tests.** Code snippets must be cross-checked against your project's build, Java/Spring versions, and database schema when applied.

## 7. Startup Sequence: Container → Property → Bean → Assertion

```mermaid
flowchart TD
    A["JUnit starts the test"]
    B["Testcontainers manages PostgreSQL"]
    C["Container receives dynamic mapped port"]
    D["@DynamicPropertySource registers Suppliers"]
    E["Spring Environment resolves JDBC properties"]
    F["Boot creates DataSource and JdbcTemplate"]
    G["Modulith bootstraps inventory module"]
    H["JUnit writes fixture and checks real SQL"]
    A --> B --> C --> D --> E --> F --> G --> H
```

The diagram shows the **logical ordering that must be guaranteed**, not a claim that every JUnit, Spring TestContext, and Testcontainers callback runs in a single linear order across all versions. The mandatory invariant is: **when `DataSource` resolves the JDBC URL and connects, the container must already be ready**. Using static `@Container` following the pattern supported by Testcontainers/Spring coordinates lifecycles without hard-coding ports.

### Why not use a fixed port 5432?

```properties
# Example prone to failure in CI if port is not explicitly fixed:
spring.datasource.url=jdbc:postgresql://localhost:5432/shop
```

Risks:

- A developer's machine already has PostgreSQL occupying port 5432.
- A CI runner has no service listening at that address.
- Two parallel jobs contend over the same port.
- The test may accidentally connect to a database it did not initialize.

With containers using random mapped ports, tests are more independent of host environments and easier to run in parallel when data/isolation is managed properly.

## 8. Registering Many Dynamic Properties, Not Just JDBC URLs

There is no limit restricting `@DynamicPropertySource` to databases. Common use cases:

| Infrastructure | Properties you can register | Typical supplier |
| --- | --- | --- |
| PostgreSQL | `spring.datasource.url`, `username`, `password` | `postgres::getJdbcUrl`, `getUsername`, `getPassword` |
| Redis | `spring.data.redis.host`, `spring.data.redis.port` (depends on Boot version) | `redis::getHost`, `redis::getFirstMappedPort` |
| Kafka | `spring.kafka.bootstrap-servers` | `kafka::getBootstrapServers` |
| HTTP mock server | `shop.payment.base-url` | Lambda retrieving random host/port |
| Other message brokers | Test host/port/credentials | Supplier from running container or server |

**Verify property keys against your project's Spring Boot version and actual clients.** A misspelled key can be registered without immediate failure, yet the bean will never read it.

### Redis example with mapped host and port

```java
@Container
static GenericContainer<?> redis =
        new GenericContainer<>("redis:7-alpine")
                .withExposedPorts(6379);

@DynamicPropertySource
static void redisProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.data.redis.host", redis::getHost);
    registry.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
}
```

This snippet is a **fragment to place inside a test with `@Testcontainers`**, requiring imports for `GenericContainer`, `Container`, `DynamicPropertySource`, and `DynamicPropertyRegistry`. The example uses modern Spring Boot property keys; on older versions, Redis keys may differ.

**Do not call `redis.getMappedPort(6379)` too early**, before the container starts. A lambda supplier defers port retrieval until Spring resolves the property.

## 9. HTTP Dependencies with Random Endpoints

When testing an HTTP-calling adapter, we often start a mock server on port `0` (OS-assigned ephemeral port) or run a container with a random mapped port.

Suppose production code reads:

```java
@Value("${shop.payment.base-url}")
String paymentBaseUrl;
```

A test using an HTTP-simulating container can register:

```java
@DynamicPropertySource
static void paymentEndpoint(DynamicPropertyRegistry registry) {
    registry.add("shop.payment.base-url", () ->
            "http://" + paymentServer.getHost()
            + ":" + paymentServer.getMappedPort(8080)
    );
}
```

This is an **illustrative configuration fragment**, assuming `paymentServer` is a `static` Testcontainers-managed container exposing port 8080. Images, HTTP routes, status codes, and response bodies must be configured separately according to the adapter's real protocol.

### Choosing the right mocking level

| Goal | Testing direction |
| --- | --- |
| `orders` logic when payment succeeds/fails | Mock or fake the payment interface in module tests |
| Adapter JSON request/response, timeouts, HTTP status codes | Dynamically running mock HTTP server + base URL property |
| Connecting to real payment in staging | Integration/contract test with dedicated permitted credentials and endpoints |
| Architectural dependency of `orders` on `payment` | `ApplicationModules.verify()` and `allowedDependencies` |

`@DynamicPropertySource` **only supplies the URL**; it does not simulate HTTP responses, configure stubs, or verify that the adapter sent a request. Those responsibilities belong to the mock server and integration test assertions.

## 10. @DynamicPropertySource Compared to @ActiveProfiles and @TestPropertySource

| Mechanism | Effect | Creates services/beans itself? | When to choose? |
| --- | --- | --- | --- |
| `@ActiveProfiles("integration")` | Activates profiles for the Spring Test context | No | Selecting an integration configuration group |
| `application-integration.yml` | Supplies static values per profile | No | Defaults, timeouts, flags |
| `@TestPropertySource(properties=...)` | Overrides static properties for a test class | No | A fixed scenario |
| `@DynamicPropertySource` | Registers suppliers returning runtime values | No | Hosts, ports, URLs assigned by containers/servers |
| `@TestConfiguration` + `@Bean` | Creates beans only for selected test contexts | Yes, for declared beans | Fake ports or test helpers |
| `@MockitoBean` | Uses Spring Test's bean override/mock mechanism | Yes, via mock/override | Replacing a dependency with Mockito |
| `@ApplicationModuleTest` | Chooses Spring Modulith bootstrap scope | Does not create external services | Module integration tests |

**A maintainable pattern:**

- `@ActiveProfiles("integration")` sets shared flags and non-sensitive settings.
- `@DynamicPropertySource` supplies only **values that genuinely vary** when dependencies run.
- `@TestConfiguration`/`@MockitoBean` is used only for ports outside the test target.
- `@ApplicationModuleTest` defines which module code is bootstrapped.

Do not add dozens of dynamic properties for static values like `shop.orders.max-quantity=2`; `@TestPropertySource` or profile files are cleaner and easier to read.

## 11. Comparing with Spring Boot's @ServiceConnection

Spring Boot supports **service connections** when integrating Testcontainers. For service types supported by Boot, you can place `@ServiceConnection` directly on the container so Boot produces the corresponding `ConnectionDetails`.

Conceptual example for PostgreSQL:

```java
@Testcontainers
@ApplicationModuleTest
class InventoryWithServiceConnectionTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject JdbcTemplate and test the database as in the main example.
}
```

The snippet requires importing `org.springframework.boot.testcontainers.service.connection.ServiceConnection` and the `spring-boot-testcontainers` test dependency; your Boot version and container type must be supported. You do not need both `@ServiceConnection` **and** `@DynamicPropertySource` registering `spring.datasource.url` in the same test without a clear reason.

| Criterion | `@DynamicPropertySource` | `@ServiceConnection` |
| --- | --- | --- |
| How connection is supplied | Adds properties to `Environment` | Creates `ConnectionDetails` for compatible auto-configurations |
| Prerequisite | Know the property keys beans read | Container/service type has a supporting factory |
| Flexibility | Very high; fits custom HTTP endpoints and arbitrary properties | Concise for Boot-supported databases, Redis, and brokers |
| What to watch | Key names, suppliers, precedence, cache | `spring-boot-testcontainers` dependency and `ConnectionDetails` precedence |

**`ConnectionDetails` provided by a service connection may take precedence over connection-related properties in auto-configuration.** So if a test uses `@ServiceConnection`, do not inspect only `Environment.getProperty("spring.datasource.url")` and assume that is the connection being used.

For **custom application endpoints** like `shop.payment.base-url`, `@DynamicPropertySource` remains direct, clear, and flexible.

## 12. When an External Dependency Is Managed by a Spring Bean: DynamicPropertyRegistrar

`@DynamicPropertySource` works well when the data source is accessible from a **static test field/method**. Another case is when a test-support server is created as a **Spring bean** and needs to register its URL after bean creation.

In modern Spring Framework lines supporting `DynamicPropertyRegistrar` (Spring Framework 6.2+), you can register a callback bean as follows:

```java
@TestConfiguration(proxyBeanMethods = false)
class HttpTestInfrastructure {

    @Bean
    TestApiServer testApiServer() {
        return new TestApiServer();
    }

    @Bean
    DynamicPropertyRegistrar apiUrlRegistrar(TestApiServer apiServer) {
        return registry ->
                registry.add("shop.payment.base-url",
                        apiServer::getBaseUrl);
    }
}
```

This is an **illustrative configuration fragment**: `TestApiServer` is a project-defined abstraction that must actually start the server and expose `getBaseUrl()`. Required imports include `TestConfiguration`, `Bean`, and `org.springframework.test.context.DynamicPropertyRegistrar`.

`DynamicPropertyRegistrar` is a bean recognized and initialized by Spring TestContext **early, prior to singleton pre-instantiation**. It can access other beans, though it can also pull dependency initialization earlier than expected.

**Do not confuse the two options:** `@DynamicPropertySource` is a **static method on a test class**; `DynamicPropertyRegistrar` is a **bean integrated into the test context**. If your project uses a Spring Framework version prior to `DynamicPropertyRegistrar`, continue using `@DynamicPropertySource` or a compatible test infrastructure solution.

## 13. Context Cache, Inheritance, and Expired Endpoints

Spring TestContext caches `ApplicationContext` instances per configuration combination, including context customizers tied to `@DynamicPropertySource`. Caching reduces bootstrap overhead, yet can cause a subtle bug: **a context is reused after its original container or mock server has stopped**.

Consider this scenario:

```text
Test A creates a PostgreSQL container on mapped port 49152
    |
    +--> ApplicationContext A creates DataSource(URL port 49152)

Test A finishes, container stops

Test B reuses the old configuration/context
    |
    +--> DataSource still points to port 49152
          but container B runs on port 49201
```

This is a risk diagram, not a claim that every `@Testcontainers` setup hits this error. The error occurs when **infrastructure lifecycle** and **Spring context lifecycle/caching** are uncoordinated.

### When using a base test class

`@DynamicPropertySource` can be **inherited** from a superclass, test interface, or enclosing class per Spring TestContext rules. If multiple subclasses share the same dynamic property registration method while running **different containers**, the context cache may hold an inappropriate binding.

Ways to handle this:

1. Use **a single stable container** for the group of tests sharing a context with a controlled lifecycle.
2. If each subclass needs a different backend, **separate context configurations** explicitly.
3. Use `@DirtiesContext` selectively when you must force context recreation after an endpoint changes.
4. Do not stop a container or mock server earlier than contexts still using it.
5. Avoid creating/stopping a new container on **every test method** while keeping a singleton `DataSource` from an earlier context.

**Note on cache keys:** dynamic property suppliers are typically evaluated via method/configuration metadata, **without automatically guaranteeing that the URL returned by a supplier at any given moment creates a new cache key**.

### A supplier is not a bean-refresh mechanism

Suppose `DataSource` reads `spring.datasource.url` at initialization. Later, the container changes ports and the supplier returns a different URL. The already-created `DataSource` **does not automatically reconfigure its connections** simply because the supplier can return a new value.

Hence `@DynamicPropertySource` is not a "hot database swap" mechanism for an existing Spring singleton. When an endpoint truly changes, tests must coordinate **context/bean lifecycles** appropriately.

## 14. Why Is @BeforeAll Sometimes Too Late?

An easy-to-write pattern that is hard to guarantee correct:

```java
// RACE-PRONE PATTERN; do not use without guaranteed lifecycle ordering.
static MockHttpServer server = new MockHttpServer();

@BeforeAll
static void startServer() {
    server.start();
}

@DynamicPropertySource
static void properties(DynamicPropertyRegistry registry) {
    registry.add("shop.payment.base-url", server::getBaseUrl);
}
```

This is illustrative pseudocode; `MockHttpServer` is not a standard Spring class. The issue is that Spring TestContext may build the context and resolve `shop.payment.base-url` **before your `@BeforeAll` callback has started the server**, depending on extensions, lifecycles, and test configuration.

Therefore:

- Prefer Testcontainers' `@Testcontainers` + `@Container static` pattern integrated with Spring Test.
- If managing a server manually, ensure it **starts before the context resolves properties**, using appropriate lifecycle hooks and shutdown logic.
- Avoid calling getters like `getMappedPort(...)` before the service has started.
- Do not paper over races with `Thread.sleep(...)` or infinite retries; fix the bootstrap/readiness order properly.

**Separate two milestones:** supplier registration can happen earlier, but when the supplier is **actually invoked**, the server must already be ready.

## 15. Testing Data, Transactions, and Post-Commit Events

A test using real PostgreSQL does not automatically prove every transaction and event runs properly. Choose assertions by objective:

| Goal | Recommended test scope | Common mistake |
| --- | --- | --- |
| Testing `JdbcStockAvailability` stock queries | `@ApplicationModuleTest` for `inventory` + real PostgreSQL | Faking the repository so SQL never runs |
| Testing order placement and stock check | `@ApplicationModuleTest` for `orders` + fake `StockAvailability` | Using a real DB when only narrow logic is needed, slowing tests |
| Testing real `orders` + `inventory` collaboration | `DIRECT_DEPENDENCIES` + database fixture | Testing each module separately and assuming interaction works |
| Testing `OrderPlaced` publication | `PublishedEvents` in `orders` module test | Asserting only that the method returns an ID |
| Testing `notifications` handling of `OrderPlaced` | Consumer module test or integration test | Inferring from producer-side `PublishedEvents` |
| Testing post-commit events and retries | Real transaction/commit and event infrastructure test | Rolling back `@Transactional` tests while expecting `AFTER_COMMIT` |

Example `orders` module code publishing an event:

```java
// src/main/java/com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderId place(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/shop/orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;

public record OrderPlaced(OrderId orderId, String sku) {
}
```

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final StockAvailability stock;
    private final ApplicationEventPublisher publisher;

    DefaultOrderOperations(StockAvailability stock,
                           ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.publisher = publisher;
    }

    @Override
    public OrderId place(String sku, int quantity) {
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }
        OrderId id = new OrderId(UUID.randomUUID());
        publisher.publishEvent(new OrderPlaced(id, sku));
        return id;
    }
}
```

### Producer test with fake dependency

Not every test needs PostgreSQL:

```java
// src/test/java/com/acme/shop/orders/OrdersEventModuleTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersEventModuleTest {

    @Autowired
    OrderOperations orders;

    @TestConfiguration(proxyBeanMethods = false)
    static class InventoryFixture {
        @Bean
        StockAvailability stockAvailability() {
            return (sku, quantity) -> quantity > 0 && quantity <= 5;
        }
    }

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        OrderId id = orders.place("SKU-42", 2);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id)).hasSize(1);
    }
}
```

This test **does not need `@DynamicPropertySource`**, because `StockAvailability` is faked in `STANDALONE` and no external endpoint needs dynamic wiring. **Omitting dynamic properties when unnecessary** is also a sound test design decision.

To verify an event consumer or `@TransactionalEventListener(phase = AFTER_COMMIT)`, write a separate test where transactions actually commit and listeners are bootstrapped. `PublishedEvents` only proves the event **was published** in the producer's context; it does not guarantee the consumer processed it.

## 16. Verifying Architectural Boundaries Independently of Dynamic Infrastructure

A test against PostgreSQL can pass even if `orders` code imports `inventory.internal.JdbcStockAvailability`, provided that Java type is `public` and on the classpath. Yet Spring Modulith treats the `inventory.internal` subpackage as private to `inventory`, not part of the default public API.

Restricting the `orders` module:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

If `notifications` may only use `orders`'s events:

```java
// src/main/java/com/acme/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events"
)
package com.acme.shop.notifications;
```

Architectural JUnit test **requiring no Docker**:

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void discoversExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("notifications").isPresent());
    }

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks three core rule categories:

1. **No cyclic dependencies** between application modules.
2. **No references to internal types** of other modules under the closed module model.
3. **Compliance with `allowedDependencies`** when a source module declares a list.

**Separate responsibilities:** `@DynamicPropertySource` feeds URLs/ports into the test `Environment`, without altering the dependency graph. Conversely, `verify()` does not test SQL queries, database connections, or broker readiness.

## 17. When Dynamic Data Does Not Match Beans

Common errors and diagnostic steps:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `IllegalArgumentException` or mapped port missing | Port getter called before container started | Use a supplier; check `@Container` lifecycle/readiness |
| `Connection refused` even though registry has URL | Container stopped or server not ready yet | Check mapped host/port and service lifetime |
| Test still uses `localhost:5432` | Wrong property key, unresolved property, or other `ConnectionDetails` took precedence | Inspect `Environment` and actual DataSource/`ConnectionDetails` |
| `@DynamicPropertySource` never invoked | Method not `static`, wrong signature, or class not using Spring TestContext | Ensure method is `static void` accepting `DynamicPropertyRegistry` |
| `DataSource` missing driver | PostgreSQL driver/JDBC starter absent from test classpath | Add required build dependency per project |
| Context cache reuses previous test's endpoint | Context reused after old container stopped | Fix lifecycle, cache config, or use `@DirtiesContext` where needed |
| `@ActiveProfiles("integration")` yet no database exists | Profiles do not start Testcontainers automatically | Use `@Container` or corresponding infrastructure tooling |
| Test only verifies API yet requires Docker | Unnecessarily using real DB for a narrow scenario | Switch to `STANDALONE` and fake external ports |
| SQL reports table does not exist | Schema/migrations not run or wrong `@BeforeEach` fixture | Create schema; verify actual datasource and migrations |
| Queries run but wrong data returned | Test hits wrong DB, seed data not cleaned up, or broken isolation | Check JDBC URL, dataset, and transactions |
| `PublishedEvents` captures event but notification does not run | Producer test in `STANDALONE` does not load consumer | Add consumer/integration tests |
| `ApplicationModules.verify()` fails even though DB test passes | Production code has internal access/cycle/wrong dependency | Fix module boundaries; do not tweak URLs to dodge errors |

### Investigation workflow

1. Confirm **which application module the test class belongs to** and which `@ApplicationModuleTest` mode is used.
2. Check that the container/service is declared and **has actually started**.
3. Confirm `@DynamicPropertySource` has the right signature and registers the right keys.
4. Check the actual mapped host/port or JDBC URL, **without printing passwords to logs**.
5. Confirm Spring beans (`DataSource`, HTTP client, Redis client, Kafka client) **read the right keys**.
6. Check whether `@ServiceConnection` is supplying `ConnectionDetails` that override connection-related properties.
7. If failures appear when running the whole suite, examine **context caching and container lifecycles**.
8. Check schema/fixtures, transactions, and integration targets.
9. Run `ApplicationModules.verify()` to separate test infrastructure bugs from architectural bugs.

## 18. CI Quality Gate for Dynamic Dependencies

CI should have two **independent** assurance groups, which can run sequentially to save resources:

```mermaid
flowchart TD
    PR["Pull request"] --> COMPILE["Compile + unit/architecture tests"]
    COMPILE --> ARCH{"Module set and verify() pass?"}
    ARCH -->|"No"| FAIL["Block merge"]
    ARCH -->|"Yes"| FAST["Fast module tests with fakes"]
    FAST --> F{"Basic behavior / PublishedEvents pass?"}
    F -->|"No"| FAIL
    F -->|"Yes"| INFRA["Start Testcontainers / mock servers"]
    INFRA --> INT["Integration tests<br/>@DynamicPropertySource"]
    INT --> G{"DB/event/API contracts pass?"}
    G -->|"No"| FAIL
    G -->|"Yes"| OK["Quality gate PASS"]
```

### CI infrastructure requirements

- Runners have Docker/container runtimes or compatible test services.
- Images/containers and database versions are pinned explicitly, avoiding unexpectedly shifting tags.
- Tests use controlled timeouts/retries rather than arbitrary `Thread.sleep`.
- Container host ports are never hard-coded.
- Production credentials are never used; fake tokens and integration-specific secrets are managed safely.
- Schema migrations and seed/cleanup data follow deterministic paths.
- Test cases can run in parallel if containers/databases/ports are properly isolated.
- CI jobs check both `verify()` and required integration tests before merge.

Illustrative commands depending on build setup:

```bash
# Maven Wrapper (when integration tests are part of the configured lifecycle):
./mvnw verify

# Gradle Wrapper (if integration tests are wired into check):
./gradlew check
```

**Do not assume** Maven `verify` or Gradle `check` runs every integration test in every project: the team must configure Failsafe/test suites/tasks appropriately. During authoring of this lesson, **Gradle, Maven, Python, or Docker are not executed**.

### Why keep the architecture step fast?

A bug where `orders` imports an internal repository of `inventory` can be caught by `ApplicationModules.verify()` **without connecting to PostgreSQL**. Failing fast reduces container execution cost and makes root causes clearer. Yet when `verify()` passes, DB/integration tests are still needed to catch bad SQL, mappings, transactions, and network behavior.

## 19. Practice Exercise: Finding the Right Property Source and Lifecycle Bug

Given an application with modules `booking`, `payment`, and `notifications`. The `payment` module uses PostgreSQL and a mock HTTP server to confirm payments; both dependencies are started specifically during the test.

Suppose the test properties file contains:

```properties
# src/test/resources/payment-test.properties
spring.datasource.url=jdbc:postgresql://localhost:5432/old_db
payment.gateway.base-url=http://localhost:8080
payment.retry-count=2
```

In the test class:

```java
@TestPropertySource(
    locations = "classpath:/payment-test.properties"
)
@DynamicPropertySource
static void externalServices(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
    registry.add("payment.gateway.base-url",
            () -> mockGateway.getBaseUrl());
}
```

**Assumptions:** `postgres` and `mockGateway` are test resources whose lifecycles are started and managed properly. `mockGateway.getBaseUrl()` returns the real URL once the server is ready. The snippet above is an **annotation/method fragment inside a test class**, not a standalone program.

### Questions

1. Which `spring.datasource.url` wins: the URL in `payment-test.properties` or `postgres.getJdbcUrl()`?
2. Where does `payment.gateway.base-url` in Spring `Environment` come from?
3. Which source supplies `payment.retry-count` if no other property source overrides it?
4. Why does `registry.add("spring.datasource.url", postgres.getJdbcUrl())` fail to match the API signature?
5. Can a `@DynamicPropertySource` method be an instance method? What parameter does it take?
6. If `postgres.getMappedPort(5432)` is called before the container starts, what is the risk?
7. If the Spring context has already created `DataSource`, and then the container changes ports so the supplier returns a new value, does `DataSource` automatically update?
8. If sharing the same `@DynamicPropertySource` from a superclass while each subclass runs a different container, what should you watch out for?
9. Does `@ActiveProfiles("integration")` automatically start PostgreSQL?
10. If using `@ServiceConnection` for PostgreSQL, why might reading `spring.datasource.url` alone be insufficient to tell which connection is used?
11. Does an `@ApplicationModuleTest` in `booking` automatically load `notifications` merely because `booking` publishes `BookingConfirmed`?
12. If the DB integration test passes while `booking` imports `payment.internal.HttpPaymentGateway`, what must be checked?
13. Why are an event producer test and an event consumer test two distinct responsibilities?
14. Design a minimal quality gate covering architecture, database, HTTP, and event handling.

### Suggested Answers

1. **The dynamic property from `postgres::getJdbcUrl` wins**, due to higher precedence than `@TestPropertySource`.
2. From the `() -> mockGateway.getBaseUrl()` supplier, when Spring resolves the key.
3. **`2`** from `payment-test.properties` unless overridden by a higher-precedence source.
4. `registry.add` expects a **`Supplier<?>`**, not a precomputed String; use a method reference or lambda.
5. **No.** The method must be `static` and take a single `DynamicPropertyRegistry`.
6. The port mapping does not exist yet or the getter can throw an exception; coordinate container lifecycle and retrieve ports after startup.
7. **Not automatically.** A bean that already read the URL at initialization may keep pointing to the old endpoint; manage context/bean lifecycles properly.
8. Spring TestContext may reuse cached contexts by method configuration while the runtime endpoint changes. Consider a stable shared container or `@DirtiesContext` where appropriate.
9. **No.** Profiles select configuration; containers require Testcontainers/JUnit or separate management.
10. `@ServiceConnection` can provide `ConnectionDetails` prioritized over connection-related properties by auto-configuration.
11. **No.** `STANDALONE` bootstraps only the module under test; a producer test does not prove listeners in other modules ran.
12. Run `ApplicationModules.of(...).verify()` and refactor the import to use `payment`'s public API; dynamic database URLs do not legitimize internal access.
13. Producer tests only verify publication; consumer tests verify processing, side effects, and transaction/async/retry behavior as needed.
14. Module discovery + `verify()` test, fast module tests with fakes, integration tests with dynamic PostgreSQL/HTTP, consumer/after-commit event tests, and CI blocking merges whenever any required quality gate fails.

### Advanced Practice

Create two test classes:

- `PaymentDatabaseIntegrationTest` running PostgreSQL Testcontainers, using `@DynamicPropertySource` to supply the JDBC URL and testing the real repository.
- `PaymentGatewayContractTest` running a mock HTTP server on a dynamic port, using `@DynamicPropertySource` to supply `payment.gateway.base-url` and testing requests/responses and timeout errors.

Then run both tests in one suite, experiment with sharing a container via a superclass, and explain why **an endpoint can become stale while the context remains cached**. Propose a lifecycle organization so tests run independently and reliably in CI.

## 20. Pre-Merge Checklist

- [ ] Dynamically running dependencies are clearly identified as databases, brokers, mock HTTP servers, or external services; not confused with application modules.
- [ ] Test class resides in the package of the `@ApplicationModuleTest` module under test.
- [ ] `@DynamicPropertySource` is placed on a `static` method accepting only `DynamicPropertyRegistry`.
- [ ] `registry.add(...)` uses a supplier/method reference, not a direct getter result.
- [ ] Containers/servers are started and ready before properties are resolved.
- [ ] Hosts, mapped ports, JDBC URLs, and property names match the real framework/client.
- [ ] Testcontainers host ports are never hard-coded in tests.
- [ ] Dynamic properties have proper precedence; if using `@ServiceConnection`, actual `ConnectionDetails` are verified.
- [ ] Real database passwords/tokens are never logged or committed in test resources to Git.
- [ ] Container lifecycle is compatible with Spring TestContext caching; stale endpoints across classes/subclasses are avoided.
- [ ] Assertions verify real queries or behavior, not merely `contextLoads()`.
- [ ] Event producers use `PublishedEvents` in the right scope; consumer/after-commit behavior has dedicated tests when needed.
- [ ] Database/transaction tests do not fake out the exact component under verification.
- [ ] `ApplicationModules.verify()` and module-presence assertions run in CI.
- [ ] CI runners have suitable container infrastructure, schemas/migrations, test data, and timeouts.

**Key takeaway:** `@DynamicPropertySource` injects **runtime values from active test dependencies** into the Spring `Environment` via **`Supplier`s**, making it ideal for URLs, hosts, and mapped ports of Testcontainers or mock servers. It **does not start dependencies, refresh already-created beans, or alter Spring Modulith boundaries**. Use `@ApplicationModuleTest` to select module scope, database/event/integration tests to verify real behavior, and `ApplicationModules.verify()` to keep the dependency graph valid in CI quality gates.

## References

- [Spring Framework — Context Configuration with Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework — Test Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/property-sources.html)
- [Spring Boot — Testcontainers and Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Testcontainers for Java — JUnit 5 Quickstart](https://java.testcontainers.org/test_framework_integration/junit_5/)
