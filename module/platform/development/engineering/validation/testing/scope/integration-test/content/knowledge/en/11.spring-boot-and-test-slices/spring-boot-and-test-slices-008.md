# Service Connections with Containers on Supported Spring Boot Versions

> **Chapter:** Spring Boot and Test Slices  
> **Module scope:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Content is illustrated with JUnit Jupiter, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **service connection** in Spring Boot and why it helps connect application beans to containers used in integration tests.
2. Identify version requirements: Spring Boot **3.1 introduced** `@ServiceConnection` alongside the `spring-boot-testcontainers` module; do not treat this annotation as available in every Spring Boot version.
3. Declare a PostgreSQL Testcontainers instance as a `@TestConfiguration` bean annotated with `@ServiceConnection` so Spring's datasource receives the container's URL, port, and credentials.
4. Distinguish the test scopes of `@DataJpaTest`, `@JdbcTest`, and `@SpringBootTest`, preventing slices from swapping out the real database or omitting business beans under test.
5. Compare `@ServiceConnection` with `@DynamicPropertySource`, handle custom containers not auto-recognized, and control lifecycles when Spring TestContext caches contexts.
6. Write a real-PostgreSQL connectivity smoke test and organize fixtures, transactions, cleanup, and CI around the boundary under verification.

## 2. Problem: the container is running, yet where does Spring connect?

An integration test might start PostgreSQL with Testcontainers:

~~~java
PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
postgres.start();
~~~

However, **a running container does not automatically mean the application's datasource uses it**. Spring requires matching JDBC connection configuration:

- The container's actual host and mapped port.
- Database name, username, and password.
- Driver type and required datasource properties.
- In some systems, R2DBC or another client configuration instead of JDBC.

Docker may map container port `5432` to an arbitrary host port, such as `32783`. If a test hardcodes `spring.datasource.url=jdbc:postgresql://localhost:5432/app`, the application may connect to the wrong database or fail even while the container is healthy.

~~~mermaid
flowchart TD
    J[JUnit + Spring TestContext] --> T[Testcontainers PostgreSQL]
    T --> D[(Real PostgreSQL in Docker)]
    T --> CD[Service connection / ConnectionDetails]
    CD --> DS[Spring DataSource]
    DS --> R[Repository / Service]
    R --> D
    X["application.yml with fixed port"] -. "May point to wrong endpoint" .-> DS
~~~

`@ServiceConnection` lets Spring Boot supply **connection details** from the container to supporting auto-configurations so the application uses the dynamic endpoint created by Testcontainers. It does not replace deciding which layer the test checks, nor does it automatically guarantee isolated transactions or fixtures.

## 3. What is a service connection really?

In Spring Boot versions supporting Testcontainers integration, a container marked `@ServiceConnection` acts as a source describing how to connect to a service. Spring Boot uses matching **ContainerConnectionDetailsFactory** implementations to produce **ConnectionDetails** beans; auto-configurations consume those instead of looking up static host/port/credential properties.

For PostgreSQL over JDBC, the needed output is datasource connection details. For certain other services, Spring Boot provides factories for Redis, Kafka, MongoDB, etc., depending on the Boot version and present libraries.

~~~mermaid
sequenceDiagram
    participant T as TestContext
    participant C as PostgreSQLContainer bean
    participant F as ConnectionDetails factory
    participant D as DataSource auto-config
    participant R as Repository
    T->>C: Create and start container
    T->>F: Detect @ServiceConnection
    F->>C: Read URL / credentials / mapped port
    F-->>D: JDBC ConnectionDetails
    D->>R: Provide DataSource connected to real DB
    R->>C: Execute SQL over JDBC
~~~

**Distinctions:**

| Component | Role | What it does NOT do automatically |
|---|---|---|
| Testcontainers | Creates/manages dependencies running in containers | Does not automatically pick the datasource in every application |
| `@ServiceConnection` | Marks a container to produce connection details | Does not fix schemas, seed fixtures, or assert outcomes |
| `ConnectionDetails` | Supplies endpoints/credentials to matching auto-config | Does not implement retry/idempotency logic |
| Spring datasource auto-config | Builds `DataSource` from connection details | Does not verify business requirements |
| Spring TestContext | Initializes and caches application contexts for equivalent configs | Does not automatically clean all data between methods |
| JUnit assertions | Observes and concludes pass/fail | Does not prove a real database if testing only mocks |

For recognized connection details, dynamic configuration from a service connection takes appropriate precedence over ordinary connection properties. Even so, do not assume **every custom client bean** automatically reads `ConnectionDetails`: if an application builds its own client from a custom config string, you still need to wire that config to the test endpoint using the appropriate API.

## 4. Version and dependency requirements

### 4.1. Check versions before choosing an approach

| Project environment | Practical choice | Notes |
|---|---|---|
| Spring Boot **3.1+** with matching integration | `@ServiceConnection` and `spring-boot-testcontainers` | Usage, supported factories, and test DB replacement rules can vary across Boot releases |
| Spring Boot **3.0 or 2.x** | `@DynamicPropertySource` or manual config supported in that version | Do not import `@ServiceConnection`, as the annotation does not exist yet |
| Spring Framework TestContext without Spring Boot auto-config | `@DynamicPropertySource` and client wiring matching real config | No default Spring Boot service connection mechanism |
| Container/image not auto-recognized by a factory | `@ServiceConnection(name = ...)` when a factory supports it, or `@DynamicPropertySource` | Do not assume every Docker image has a factory |

**Compatibility limits:** Spring Boot 3.1 marks the introduction of `@ServiceConnection`, yet not every newer feature exists in 3.1. Spring Boot 4.x, Testcontainers versions, and packages/modules may introduce compatibility changes; in real usage, follow the BOM and documentation of the **project's actual version**, never mixing mismatched dependency versions on the same classpath.

### 4.2. Gradle dependency example (Groovy DSL)

Assuming the Spring Boot project manages versions via an appropriate BOM/dependency management:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'

    // Needed only if using @Testcontainers and @Container
    // from the JUnit Jupiter extension.
    testImplementation 'org.testcontainers:junit-jupiter'

    // If the PostgreSQL JDBC driver is not already on the runtime/test classpath.
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

These dependencies are **not mandatory templates for every project**. For example, a pure JDBC repository can use `spring-boot-starter-jdbc` instead of JPA; the main application often already declares the PostgreSQL driver at runtime. With Maven, manage versions via the Spring Boot BOM and declare matching artifacts in test scope.

External conditions beyond libraries must also hold: Docker Engine/Docker Desktop or a Docker-API-compatible runtime must run the image; CI runners need permissions, networking, CPU/RAM, and image-pull access.

## 5. Standard example: PostgreSQL bean with `@ServiceConnection`

### 5.1. Centralizing the container in `@TestConfiguration`

With Spring Boot 3.1+ and `spring-boot-testcontainers`:

~~~java
// src/test/java/com/example/orders/support/PostgresITConfig.java
package com.example.orders.support;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

When this configuration is imported into Spring TestContext, the container bean's lifecycle is managed with the context and can supply datasource connection details. You do not need to call `postgres.start()` manually in test methods to start this style of container bean.

**Why declare the concrete return type `PostgreSQLContainer<?>`?** Spring Boot can select factories based on the **container type**. If you declare a `GenericContainer<?>` bean, inferring the service from the image name may require specifying `name`, as shown in Section 9.

### 5.2. Importing into a full integration test

~~~java
// src/test/java/com/example/orders/integration/DataSourceSmokeIT.java
package com.example.orders.integration;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.orders.support.PostgresITConfig;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
@Import(PostgresITConfig.class)
class DataSourceSmokeIT {

    @Autowired JdbcTemplate jdbc;

    @Test
    void actualSpringDataSourceConnectsToPostgresContainer() {
        String serverInfo = jdbc.queryForObject(
            "select version()", String.class);

        assertThat(serverInfo).contains("PostgreSQL");
        assertThat(jdbc.queryForObject(
            "select 1", Integer.class)).isEqualTo(1);
    }
}
~~~

This check verifies not only that the container started, but also that **Spring's `DataSource` actually queries PostgreSQL**. `select version()` reflects the connected engine; `select 1` confirms JDBC works. It does not yet prove migrations, business services, transaction commits, or Kafka.

If the service does not use `JdbcTemplate`, autowire `DataSource` and run a standard JDBC query. Crucially, use the **same `DataSource` that production code receives from Spring**, rather than opening a separate JDBC connection directly to the container URL outside Spring and concluding the app is wired properly.

### 5.3. Do not infer data/schema health solely from a service connection

Even when the smoke test PASSES:

- It is not proven that Flyway/Liquibase migrations ran cleanly across the entire business schema.
- It is not proven that JPA mappings, unique/FK constraints, and repository queries work.
- It is not proven that controllers use real beans or that no service was accidentally mocked.
- It is not proven that transactions committed or `AFTER_COMMIT` listeners executed.

After the smoke test, expand with goal-specific integration tests: repository constraints, API → service → database, or outbox → Kafka. Keep test boundaries explicit instead of treating a Testcontainers setup as an “automatically complete integration test.”

## 6. Do `@DataJpaTest` and test slices receive service connections?

### 6.1. Purpose of a test slice

`@DataJpaTest` normally builds **one slice** of the context covering JPA, repositories, `EntityManager`, and needed data auto-configuration. It does not start every controller/service/broker like `@SpringBootTest`. Its purpose is testing mappings, SQL, queries, and constraints faster when only the persistence layer is needed.

Under default behavior in various Spring Boot versions, data slices may **replace the datasource with an embedded test database** if found; replacement policies have evolved across Boot releases. When verifying real PostgreSQL, be explicit:

~~~java
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresITConfig.class)
class RepositorySliceIT {
    // JPA/repository tests against real PostgreSQL.
}
~~~

`replace = NONE` makes clear the intent not to let test-database replacement overwrite the container-provided datasource. Newer Spring Boot versions distinguish datasources supplied by the test environment and avoid replacing them by default; staying explicit avoids ambiguity across version upgrades.

### 6.2. Smoke test inside a slice

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresITConfig.class)
class RepositorySliceIT {

    @Autowired DataSource dataSource;

    @Test
    void repositorySliceUsesPostgres() throws Exception {
        try (Connection c = dataSource.getConnection();
             Statement statement = c.createStatement();
             ResultSet rs = statement.executeQuery("select version()")) {
            assertThat(rs.next()).isTrue();
            assertThat(rs.getString(1)).contains("PostgreSQL");
        }
    }
}
~~~

This is a smoke test verifying the datasource inside the **slice**, not a business repository test. When writing real repository tests, add assertions for inserts/updates, FKs, unique constraints, optimistic locking, SQL queries, or mappings as needed.

**Transaction note:** `@DataJpaTest` normally runs each test in a test-managed transaction that rolls back when the method ends. That is convenient for many repository tests, yet **insufficient** to prove data committed or an `AFTER_COMMIT` listener fired. When the goal is service commit/rollback, use appropriate transaction boundaries and query post-commit from an independent transaction.

### 6.3. `@JdbcTest` and `@DataJdbcTest`

If the system uses Spring JDBC or Spring Data JDBC, choose `@JdbcTest` or `@DataJdbcTest` to load only the relevant beans. For a real datasource, the approach is identical: import the container configuration, prevent unintended database replacement, and confirm the database engine with a query. Do not copy a JPA slice simply because an example uses JPA when the app does not.

### 6.4. When is a test slice not enough?

| Objective | Test type to consider | Real boundary needed |
|---|---|---|
| JPA mappings, SQL, constraints | `@DataJpaTest` + PostgreSQL Testcontainers | Entity/repository → PostgreSQL |
| JDBC repository, SQL mappers | `@JdbcTest`/`@DataJdbcTest` + PostgreSQL | JDBC components → PostgreSQL |
| Standalone MVC mapping/request/response | `@WebMvcTest` with appropriate mock dependencies | Controller + MVC, **not DB by default** |
| API creates order and writes outbox in one transaction | `@SpringBootTest` + `@AutoConfigureMockMvc` | MVC → service → PostgreSQL |
| Real HTTP sockets and filter/network behavior | `@SpringBootTest(webEnvironment = RANDOM_PORT)` | HTTP server → service → DB |
| Producer/broker/consumer | Spring integration + Kafka Testcontainers per scope | Real messaging protocol and side effects |

If `@DataJpaTest` does not scan `OrderService`, that is usually **correct slice behavior**, not a Spring bug. Do not fix it by importing the whole app or mocking everything if the real goal is just the repository. Conversely, if you need the service's `@Transactional` proxy, use a full context or intentionally import the target service while controlling accompanying beans.

## 7. Combining service connections with an API → service → database test

Verifying a real integration flow requires more than `select 1` succeeding. Suppose the application has:

1. `POST /orders` receiving JSON with `requestKey`, `sku`, and `quantity`.
2. Service checking inventory, saving an order as `PENDING_PAYMENT`, and writing an `OrderCreated` outbox row in the **same transaction**.
3. API returning HTTP `201` on order creation; on insufficient stock, returning `409` per contract.
4. A publisher processing the outbox asynchronously; in this API–DB test, it is disabled **via a genuinely supported application config** so database results stay deterministic.

Example migration:

~~~sql
create table inventory (
    sku varchar(100) primary key,
    available integer not null check (available >= 0)
);

create table orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null references inventory(sku),
    quantity integer not null check (quantity > 0),
    status varchar(40) not null
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null
);
~~~

The controllers/services, migrations, and properties below are **illustrative examples to understand the architecture**, not pre-existing repository files. They must be implemented appropriately before the test code can run.

~~~yaml
# src/test/resources/application-it.yml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate

orders:
  outbox:
    publisher:
      enabled: false
~~~

`orders.outbox.publisher.enabled` is a **hypothetical property**: the application must have real conditional configuration/feature flags to stop the publisher. Setting a property the application never reads allows the background worker to keep mutating the outbox or emitting events to the broker.

### 7.1. Example test with MockMvc and a PostgreSQL container

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("it")
@Import(PostgresITConfig.class)
class CreateOrderApiIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOneOrderAndOutboxEventWithRealPostgres()
            throws Exception {
        String sku = "sku-it-" + UUID.randomUUID();
        String key = "req-it-" + UUID.randomUUID();

        // Given: test-owned data with unique identifiers.
        jdbc.update(
            "insert into inventory(sku, available) values (?, ?)",
            sku, 5);

        try {
            // When: passes through real application MVC and service.
            String request = """
                {"requestKey":"%s","sku":"%s","quantity":2}
                """.formatted(key, sku);

            mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated());

            // Then: query PostgreSQL state after the request.
            Integer orderRows = jdbc.queryForObject(
                "select count(*) from orders " +
                "where request_key = ? and sku = ? " +
                "and quantity = 2 and status = 'PENDING_PAYMENT'",
                Integer.class, key, sku);
            Integer stock = jdbc.queryForObject(
                "select available from inventory where sku = ?",
                Integer.class, sku);
            Integer eventRows = jdbc.queryForObject(
                "select count(*) from outbox_events " +
                "where event_type = 'OrderCreated' " +
                "and order_id in " +
                "(select id from orders where request_key = ?)",
                Integer.class, key);

            assertThat(orderRows).isEqualTo(1);
            assertThat(stock).isEqualTo(3);
            assertThat(eventRows).isEqualTo(1);
        } finally {
            // Clean up in FK order, deleting only test-owned data.
            jdbc.update(
                "delete from outbox_events where order_id in " +
                "(select id from orders where request_key = ?)", key);
            jdbc.update("delete from orders where request_key = ?", key);
            jdbc.update("delete from inventory where sku = ?", sku);
        }
    }
}
~~~

This example can be shortened further with fixtures, API clients, and probes for cleaner Given–When–Then structure. `@ServiceConnection` handles **datasource wiring**, not turning SQL seed data into auto-cleaned fixtures.

**Transaction note:** do not put `@Transactional` on this entire API–DB test if you need to prove order and outbox **committed**. With `MockMvc`, the test and application can execute in the same process/thread and share the test-managed transaction; when the test rolls back at the end of the method, reads inside the test do not necessarily reflect production after-commit behavior. To verify commit/after-commit strictly, choose appropriate transaction boundaries and independent probes.

### 7.2. What constitutes a real test boundary?

`MockMvc` uses Spring MVC without opening a real HTTP socket. To check the HTTP protocol over a network port, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and an HTTP client. Service connection still supplies PostgreSQL to the application context, while HTTP server-thread transactions **do not roll back** merely because the test client has a transaction.

For Kafka, rather than making the API test depend unnecessarily on the broker, write a separate test with Kafka Testcontainers, real producer/consumer, and assertions by `eventId`. A committed outbox row **does not prove** the broker received the event or the consumer created a downstream payment.

## 8. Alternative: `@DynamicPropertySource`

`@ServiceConnection` cuts wiring boilerplate, yet cannot always be used. For Spring Boot versions lacking the annotation or containers/services without a matching connection-details factory, Spring TestContext can supply dynamic properties via `@DynamicPropertySource` (when supported by the project's Spring Framework version).

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class DataSourceWithDynamicPropertiesIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void someIntegrationTest() {
        // Execute through application beans to verify intended scope.
    }
}
~~~

**Key difference:** `@DynamicPropertySource` registers suppliers for **named properties**, whereas `@ServiceConnection` creates **ConnectionDetails beans** consumed by matching auto-configurations. Explicit properties help when an application uses custom property names or a service lacks a factory.

### 8.1. Container lifecycle with static fields

In the `@Testcontainers` and `@Container` example, the JUnit extension manages the container over the test class's lifecycle (for `static` fields). Spring TestContext **can cache the application context** for reuse across other test classes. If the context/`DataSource` is cached after a class's static container stopped, another test may try connecting to an endpoint that no longer exists.

Therefore:

- Prefer **Spring-context-managed container beans** when multiple classes reuse a context with the same service connection.
- If choosing static fields + JUnit extension, understand cache keys and lifecycles; never implicitly reuse a datasource after its container stops.
- If intentionally using a long-lived singleton container, maintain explicit startup/cleanup policies and prevent uncontrolled data sharing across tests.
- Never scatter `@DirtiesContext` everywhere just to clean data: it destroys caching and restarts containers repeatedly.

### 8.2. Do not mix both mechanisms unintentionally

A **hard-to-diagnose** example:

~~~java
@ServiceConnection
PostgreSQLContainer<?> postgres = /* ... */;

@DynamicPropertySource
static void override(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url",
                 () -> "jdbc:postgresql://localhost:5432/wrong-db");
}
~~~

In real environments, combining `ConnectionDetails` and properties follows auto-configuration precedence; this can make an override ineffective or mislead readers about which datasource is active. Once a service connection works, do not leave a competing static URL left over from old configs. **Verify the active `DataSource`** with a query and keep only the wiring mechanism needed.

## 9. When a container is not recognized automatically

Spring Boot cannot synthesize `ConnectionDetails` for **every** Docker image. It needs a factory that knows which service is running and which client to configure.

A common example is `GenericContainer<?>`. For container beans, Spring Boot does not invoke the `@Bean` method merely to inspect the image name prior to factory selection; thus, image-name-based cases require specifying `name`.

### 9.1. Redis example using `GenericContainer`

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.GenericContainer;

@TestConfiguration(proxyBeanMethods = false)
class RedisITConfig {
    @Bean
    @ServiceConnection(name = "redis")
    GenericContainer<?> redis() {
        return new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);
    }
}
~~~

This example works only when the Spring Boot version includes a **Redis factory** and the matching Redis/client auto-configuration is present. `name="redis"` helps identify the service; it does not magically create a Redis client bean in an app lacking a Redis starter.

If using a private registry/mirror for images, the image name may not match the standard name a factory recognizes. For factories relying on image names, supply the appropriate `name`. For container subclasses recognized **by type**, such as `PostgreSQLContainer<?>`, Spring Boot can pick the factory by type without inferring from the repository name.

### 9.2. When must you fall back to dynamic properties?

| Situation | Approach |
|---|---|
| Supported container type, auto-config reads `ConnectionDetails` | `@ServiceConnection` |
| `GenericContainer` recognized by factory via service name | `@ServiceConnection(name = "...")` with matching client dependency |
| Custom HTTP stub lacking a factory | Start server/container and register base URL via `@DynamicPropertySource` |
| App builds client from `custom.api.base-url` | Inject host/mapped port into custom property or write a matching adapter |
| Spring Boot project prior to 3.1 | `@DynamicPropertySource` per Spring Framework version or supported config |
| Multiple containers of the same service type | Distinguish beans/connection roles explicitly and bind per config; do not rely on random auto-selection |

With auto-configurations producing **multiple `ConnectionDetails` types** from one container or environments having both JDBC and R2DBC, you can restrict connection details types when supported by your Boot version's API. Still, add fine-grained config only after observing a factory mis-registering or competing beans; do not invent abstractions prematurely.

## 10. Kafka, messaging, and external dependencies

When testing producers/consumers, Testcontainers can launch a Kafka broker and Spring Boot can supply Kafka connection details if the corresponding module/factory supports it in your project version. **Do not copy `KafkaContainer` imports from another version's example** without verifying the API: Testcontainers has changed Kafka container variants and packages across releases.

Across all versions, testing principles stay the same:

1. Start a broker reachable by the real test/application clients.
2. Supply **dynamic bootstrap servers**, never hardcoded `localhost:9092`.
3. Use explicit topics/consumer groups and `eventId`/correlation IDs per scenario.
4. Wait on publish/consume with bounded-timeout conditions, never fixed `Thread.sleep`.
5. Assert events, serialization, and side effects at the **exact required boundary**.

~~~mermaid
flowchart TD
    IT[Integration test] --> SC[ServiceConnection / DynamicProperty]
    SC --> K[Kafka client auto-config]
    K --> B[(Kafka Testcontainers)]
    IT --> A[Real API/service]
    A --> DB[(PostgreSQL Testcontainers)]
    A --> O[Committed outbox]
    O --> B
    B --> C[Test consumer or app consumer]
    C --> P[Side effect / payment DB]
~~~

**Distinguish three milestones:** outbox committed, broker received the event, and consumer processed it successfully. A service connection only configures endpoints; it does not guarantee exactly-once effects or distributed transactions spanning database and Kafka. Under at-least-once delivery, consumers typically need idempotency.

HTTP stubs are similar: when running WireMock/MockServer in a separate container or server, pass the dynamic URL into the application's HTTP client; do not assume `@ServiceConnection` has a factory for a custom HTTP API. Without a factory, use `@DynamicPropertySource` or an equivalent test configuration mechanism.

## 11. Container lifecycle and Spring TestContext cache

### 11.1. Three distinct lifecycles

When reading an integration test using Testcontainers, distinguish:

| Component | Typical lifecycle | Common mistake |
|---|---|---|
| JUnit method | Per test method execution | Assuming data from the previous method vanishes automatically |
| Spring `ApplicationContext` | May be **cached and reused** across test classes with equivalent config | Thinking a fresh context is built for every method |
| Testcontainers container | Governed by JUnit extension, Spring bean lifecycle, or manual code | Stopping the container while a cached `DataSource` still points to it |

When declaring a `@ServiceConnection` bean inside `@TestConfiguration`, the container lifecycle aligns with Spring's application context per the Boot version's supported mechanism. This works well when multiple tests share a context config and database, since the container endpoint stays alive as long as the context.

### 11.2. Context reuse does not mean fixture reuse

Suppose two tests share the same PostgreSQL container:

~~~text
JUnit A:
  Given inventory SKU-A = 5
  When ordering quantity 2
  Then inventory SKU-A = 3

JUnit B:
  Given inventory SKU-B = 1
  When ordering quantity 2
  Then no order is created
~~~

Two tests can share **infrastructure** without sharing **business data**. Each test needs its own SKU, request key, event ID, and owner-scoped cleanup, or separate schemas/databases. If B uses `SKU-A` carrying state left over from A, results become order-dependent.

Common strategies:

1. For repository slices, test-managed transaction rollback works when the oracle does not require commit/after-commit.
2. For API integration, seed fixtures in a committed transaction, call the API, and query post-request; use scoped cleanup or isolated databases.
3. For messaging, isolate topics/groups/correlation IDs and downstream side effects, since PostgreSQL rollback does not delete Kafka messages.
4. For tests mutating beans/configuration, consider a distinct context or `@DirtiesContext` only when truly needed; never use it in place of data-row cleanup.

### 11.3. Parallel execution and global state

If the runner enables parallel tests, avoid:

- Mutable `static currentOrderId` or `static requestKey` fields shared across tests.
- A `cleanup()` running `delete from orders` without an owner predicate.
- Shared topics/consumer groups where tests steal messages or offsets from each other.
- Mutating shared WireMock server mappings without isolation/reset.
- Enabling reusable Testcontainers databases in CI without a data-partitioning strategy.

When a suite shares a context across multiple integration tests with distinct data, test it **standalone, repeated, and in parallel**. Caching helps speed, yet cannot replace sound fixture design.

## 12. Diagnosis: why isn't the container setup working yet?

### 12.1. Ordered diagnostic flow

~~~mermaid
flowchart TD
    A[JUnit test fails to connect to dependency] --> B{Docker daemon available?}
    B -->|No| B1[Check Docker, permissions, registry, CI runner]
    B -->|Yes| C{Container actually started and ready?}
    C -->|No| C1[Check image, logs, wait strategy]
    C -->|Yes| D{ServiceConnection/Properties correct?}
    D -->|No| D1[Check Boot version, dependencies, factory, @Import]
    D -->|Yes| E{DataSource/Client points to right endpoint?}
    E -->|No| E1[Check test DB replacement, custom clients, host port]
    E -->|Yes| F{Migrations/fixtures/requests correct?}
    F -->|No| F1[Check schema, transactions, SQL, and data isolation]
    F -->|Yes| G[Analyze business assertions]
~~~

A `Connection refused` error does not automatically blame `@ServiceConnection`. Conversely, a healthy container does not prove Spring clients use the right endpoint. Pinpoint **which layer failed** before editing code.

### 12.2. Common symptoms

| Symptom | Possible cause | Right check |
|---|---|---|
| `ServiceConnection` annotation not found at compile time | Spring Boot older than 3.1 or missing `spring-boot-testcontainers` | Check Boot BOM and test dependencies; use appropriate fallback |
| Test starts yet still uses H2 | Test DB replacement or another test datasource config | Add `replace = NONE` if needed, run `select version()` on `DataSource` |
| Container starts yet Spring uses old URL | `ConnectionDetails` not applied to custom client/datasource | Check whether bean is auto-configured or manually built, and property sources |
| Spring fails to recognize `GenericContainer` | Factory needs image/service name or specific container type | Specify `name` per supported factory or use dynamic properties |
| `NoSuchBeanDefinition` for service in `@DataJpaTest` | Slice intentionally skips business services | Use full `@SpringBootTest` if API/service is needed |
| Postgres container stopped while datasource stayed active | Context cache and `static @Container` lifecycle mismatch | Bind bean lifecycle to context or manage cache/lifecycle deliberately |
| Container fails to pull image | Registry, proxy, DNS, image architecture | Test pull/logs from the **exact runner** |
| Database runs yet migrations fail | Migration schema/dialect/version incompatibility | Inspect Flyway/Liquibase errors, run against identical real Postgres |
| Passes solo, fails in suite | Fixtures, shared context, cleanup, or background worker interference | Separate keys, clean up by owner, check parallel execution |
| Kafka producer starts yet no event arrives | Topic/group/serializer/broker advertised listener or consumer not processing | Inspect event ID, offsets, consumer logs, and side effects |

### 12.3. Check the exact process running tests

On a laptop, `docker info` in PowerShell may PASS while JUnit inside WSL, an IDE, or a CI container cannot reach the same daemon. Verify the environment of the **JVM executing the tests** and run a Testcontainers smoke test from that exact environment.

Never expose unauthenticated Docker TCP APIs or open Docker socket permissions to all users to “fix” Testcontainers. The Docker socket grants root-equivalent host privileges; in CI, use isolated runners and policy-compliant permission grants.

### 12.4. Surface real failures instead of turning infrastructure errors into “skipped tests”

If an integration job is required to verify real PostgreSQL or Kafka, missing Docker is a **CI environment failure**, not a reason to quietly mark the pipeline green. Some projects maintain a policy running only unit tests on machines without Docker; in that case, separate test tasks/CI jobs cleanly so the mandatory integration suite still runs on capable runners.

Never solve startup timeouts with fixed `Thread.sleep` or infinite timeouts. Read logs, verify wait strategies, CPU/RAM capacity, and connectivity from the JVM to the mapped port. Fix root causes rather than hiding signals.

## 13. Pattern for designing a CI suite with service connections

A pipeline can split tests by scope:

| Group | Real components | Spring configuration | Cadence by risk |
|---|---|---|---|
| Unit tests | No Docker needed | No Spring context if pure logic | Every commit |
| Repository IT | PostgreSQL Testcontainers | `@DataJpaTest`/`@JdbcTest` + service connection | PRs touching SQL/schema and required pipelines |
| API integration | PostgreSQL, Spring MVC/services | `@SpringBootTest` + `@AutoConfigureMockMvc` | PRs/main branch |
| Messaging integration | PostgreSQL and Kafka when needed | Spring context + service connection/test broker | Matching messaging scope |
| E2E | Multi-service system | Dedicated deployed integration environment | Pre/post-release per risk |

### 13.1. Runner preflight

Before running Testcontainers, CI needs:

1. Compatible Java/Gradle/Maven versions and reachable Testcontainers dependencies.
2. Running Docker daemon with permissions for the user to invoke the Docker API.
3. Pullable PostgreSQL/broker images matching CPU architecture.
4. Sufficient RAM/CPU/disk for concurrently running containers.
5. Working network connectivity from the JUnit process to mapped ports.

A basic preflight check example for Docker-enabled runners:

~~~bash
docker version
docker info
docker run --rm alpine:3.20 uname -s
~~~

Those commands do not replace the JUnit `select version()` smoke test: Docker can run Linux containers while the application's JDBC still points at the wrong endpoint.

### 13.2. Optimizing performance without sacrificing correctness

- **Pin PostgreSQL images** to an organization-approved version/digest; avoid `latest`, which hurts reproducibility.
- Use one standard container configuration across tests sharing the same boundary to maximize context cache hits.
- Avoid starting Kafka inside repository slices that need no broker.
- Run real migrations in appropriate test environments; never synthesize schemas differing from production just to pass tests.
- Keep fixtures small with unique IDs per test; clean up in FK order by ownership.
- Do not default to `@Transactional` + rollback on API/consumer tests when after-commit must be proven.
- Collect container and application logs on failure; log keys/correlation IDs without logging credentials.
- Set bounded timeouts for Docker startup, message polling, and asynchronous tasks.

### 13.3. Do not miss integration tests due to naming conventions

`*IT.java` is easy to recognize, yet Maven Surefire/Failsafe and Gradle test tasks have their own discovery rules. A **passing compile** does not prove `*IT` tests actually executed. Inspect logs reporting how many JUnit tests ran; for separate groups, configure matching build tasks and failure conditions.

## 14. Process for choosing between service connection and dynamic properties

When starting a new integration test, follow this order:

1. **Identify the boundary:** testing repository, API–DB, or messaging?
2. **Check Spring Boot version:** 3.1+ with `spring-boot-testcontainers`?
3. **Pick real dependencies:** do PostgreSQL, Redis, Kafka, or an HTTP stub need containers?
4. **Check factory recognition:** does the container type/service name create `ConnectionDetails` for the target client?
5. **Declare the container:** prefer `@TestConfiguration` bean + `@ServiceConnection` when aligned with Spring context lifecycle.
6. **Clean fallback:** if unsupported by a factory or older framework, use `@DynamicPropertySource`/dynamic endpoint config.
7. **Select test scope:** `@DataJpaTest`/`@JdbcTest` for data slices; `@SpringBootTest` when services/APIs are needed.
8. **Verify real datasource/client:** query `select version()` through the application's bean instead of assuming container start suffices.
9. **Add fixtures and business oracles:** dedicated data, proper transactions, and assertions at the right boundary.
10. **Verify CI:** Docker, images, test discovery, parallel runs, logs, and cleanup.

~~~mermaid
flowchart TD
    A[Choose dependencies and boundary] --> B{Boot supports @ServiceConnection?}
    B -->|No| C[DynamicPropertySource or equivalent config]
    B -->|Yes| D{Factory exists for container/client?}
    D -->|Yes| E[TestConfiguration + ServiceConnection]
    D -->|No| C
    E --> F{Persistence only?}
    C --> F
    F -->|Yes| G[Data slice + real Postgres]
    F -->|No| H[Full SpringBootTest / messaging integration]
    G --> I[Query real endpoint + assertions]
    H --> I
    I --> J[Isolated fixtures + Docker-enabled CI]
~~~

## 15. Practical Exercises

### Exercise A — Evaluate a broken configuration

A test declares:

~~~java
@DataJpaTest
class InventoryRepositoryIT {
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired InventoryRepository repository;
}
~~~

Yet there is no `@Container`, `@ServiceConnection`, `@DynamicPropertySource`, or other start/wiring mechanism. The project also has H2 on the test classpath.

**Questions:**

1. Why is merely declaring the container field insufficient?
2. Why might the repository be using H2 and still PASS?
3. On Spring Boot 3.1+, which annotations/configuration would you add?
4. What evidence proves real PostgreSQL is being used?

**Solution guide:** declare a `@ServiceConnection` container bean in `@TestConfiguration`, import it into the slice, and add `@AutoConfigureTestDatabase(replace = NONE)` if needed to keep the datasource; ensure `spring-boot-testcontainers` and PostgreSQL driver dependencies are present. Then execute `select version()` via the Spring-injected `DataSource`. On older projects, use `static @Container` with `@Testcontainers` and `@DynamicPropertySource` as supported.

### Exercise B — Add Kafka to the right test group

An application has three groups: validation unit tests, inventory repository tests, and a Kafka consumer handling `OrderCreated`. Currently all tests import one PostgreSQL + Kafka configuration even though unit tests use no broker.

Propose separating into:

- Unit tests that start neither a Spring context nor Docker.
- Repository slices using only the PostgreSQL service connection.
- Kafka integration starting only the broker and databases genuinely touched by handlers.
- Consumer tests using dedicated `eventId`/correlation IDs, asserting a final side effect rather than merely confirming the producer sent.

**Open question:** When the Kafka consumer runs in an independent transaction from the test sending the event, does `@Transactional` on the test client automatically roll back the consumer-committed payment? **No**; downstream isolation and cleanup, or dedicated environments, are required.

### Exercise C — Migrate an older project to service connections

A project has:

~~~java
@DynamicPropertySource
static void database(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
~~~

Check the Boot version milestone, test dependencies, container lifecycle declaration, and datasource replacement policy. Then consider migrating to a `@ServiceConnection` bean **only if the project actually runs a supporting version**. Do not leave two competing endpoint configurations behind. Verify with smoke tests and re-run migration, transaction, and parallel-fixture scenarios.

## 16. Checklist before accepting an integration test

- [ ] Spring Boot version supports `@ServiceConnection` (3.1+) or uses an appropriate fallback.
- [ ] `spring-boot-testcontainers`, Testcontainers modules, and service JDBC/drivers are on the test classpath.
- [ ] Docker daemon, registry access, runner permissions, and image architecture support starting the container.
- [ ] Container bean is imported into the right Spring test context, or static container lifecycle is managed properly.
- [ ] Auto-configuration has a matching factory for the service/container; `GenericContainer` declares `name` when needed.
- [ ] `@DataJpaTest`/`@JdbcTest` do not silently swap PostgreSQL for an embedded database.
- [ ] Application `DataSource`/client beans are verified through real operations against the container.
- [ ] Test slice selection is sound: never use a repository slice to claim API/service paths were tested.
- [ ] Spring TestContext caching and container lifecycles do not drift out of sync.
- [ ] Fixtures have unique keys and clean up by ownership and FK order; never depend on prior-run data.
- [ ] Tests verifying commit are not masked by default test-managed transaction rollback.
- [ ] Messaging and HTTP dependencies are wired at the right boundaries with event IDs and bounded timeouts.
- [ ] CI actually executes integration test classes, not merely compiles them, and preserves diagnostics on failure.

## 17. Summary

`@ServiceConnection` is a **`ConnectionDetails`-based auto-wiring mechanism** introduced with Spring Boot 3.1's Testcontainers integration. With compatible versions and factories, Spring reads a PostgreSQL container's JDBC URL, credentials, and mapped port directly to configure the datasource, reducing boilerplate and avoiding hardcoded ports. Still, it **does not pick test slices, seed data, guarantee commits, or replace business assertions**. For older projects or services lacking factories, `@DynamicPropertySource` remains the right choice. To keep integration tests stable in CI, combine accurate connection details, proper test scopes, real PostgreSQL/Kafka when needed, owned fixtures, and verification at real transaction or messaging boundaries.
