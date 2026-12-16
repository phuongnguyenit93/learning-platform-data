# Profiles, Property Sources, and Test-Only Configuration

## 1. Why Is Configuration Part of Integration Testing?

A test can run PostgreSQL and Kafka via Testcontainers and still accidentally connect to a development database or a live Inventory API if the Spring `ApplicationContext` reads the wrong configuration. Conversely, a test meant to verify real transactions can turn false green because the test profile swapped the repository for a mock. In both cases, assertions alone cannot guarantee the result: **configuration determines which boundaries are actually verified**.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, learners design integration tests to verify real interactions across **API, service, database, messaging, and external dependencies**, practicing **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build CI-stable suites. This lesson in the **Spring TestContext** chapter focuses on selecting and verifying **profiles, property sources, and test-only configuration**.

After this lesson, you will be able to:

- Explain the differences among `@ActiveProfiles`, `application-<profile>.yml`, `@TestPropertySource`, `@SpringBootTest(properties = ...)`, and `@DynamicPropertySource`.
- Design a test profile consistent with integration goals without accidentally mocking away every dependency.
- Inject dynamic URLs and credentials for PostgreSQL/Kafka/HTTP stubs using Testcontainers and Spring TestContext.
- Use `@TestConfiguration`, `@Profile`, `@ConditionalOnProperty`, and dependency injection deliberately.
- Analyze precedence, Spring context caching, profile inheritance, and leftover state across test classes.
- Build a configuration matrix that runs reliably on laptops, Docker, and clean CI runners.

**Key idea:** profiles decide *which configurations/beans participate*, property sources decide *which values are selected*, and tests must prove *the beans actually use the right values*.

## 2. Running Scenario: Order API, Database, Broker, and Inventory

Suppose the Order system has this flow:

1. `POST /orders` calls the Order Service.
2. The service writes `orders` and `outbox_events` inside a single PostgreSQL transaction.
3. The outbox publisher emits `order.created` to Kafka.
4. A consumer receives the event and calls `POST /reservations` on the Inventory HTTP API.
5. The consumer persists the order status, such as `CONFIRMED` or `REJECTED`.

```mermaid
flowchart LR
    J["JUnit + Spring TestContext"] --> A["Order API / Service"]
    A --> DB[("PostgreSQL Testcontainer")]
    A --> P["Outbox publisher"]
    P --> K[("Kafka Testcontainer")]
    K --> C["Reservation consumer"]
    C --> H["Inventory HTTP stub"]
    C --> DB
    CFG["Profiles + PropertySources"] -.-> A
    CFG -.-> C
```

In production, the datasource may live on managed PostgreSQL, Kafka is a dedicated cluster, and Inventory is an API owned by another team. In integration tests, we need **real PostgreSQL and Kafka in containers** to test SQL, schemas, transactions, listeners, and serialization, while using an **Inventory HTTP stub** to produce controlled success, timeout, and 503 responses.

If a test connects to the wrong dependency, its purpose changes. Therefore, test configuration is a **verification contract**: we must know precisely which dependencies are real, which are stubbed, and why.

## 3. Understanding Spring Configuration Layers

Spring `Environment` can hold multiple `PropertySource`s; when a key appears in several places, the higher-precedence source determines the effective value. Spring Boot also provides **Config Data** to load `application.yml`, `application.properties`, profile-specific documents, and other configuration sources.

| Mechanism | Primary role | Example usage in integration tests |
| --- | --- | --- |
| `@ActiveProfiles` | Specifies active profiles for Spring TestContext | `@ActiveProfiles("integration")` |
| `application-integration.yml` | Static profile-specific configuration loaded by Spring Boot Config Data | Small pool size, test retry policy, feature flags |
| `@TestPropertySource` | Declares properties/locations for the test ApplicationContext | Overriding a few keys for a test class |
| `@SpringBootTest(properties = ...)` | Adds inline properties to a Spring Boot integration test | Selecting specific behavior on a test class |
| `@DynamicPropertySource` | Registers dynamic properties via `Supplier` | JDBC URL, Kafka bootstrap URL, stub base URL |
| `@TestConfiguration` | Supplements test-specific beans | Fixed `Clock`, test-only adapter, recorder |
| Environment variables / JVM properties | Runtime configuration outside Spring test annotations | CI flags, proxies, injected test credentials |

**Do not confuse a profile with a single PropertySource.** `@ActiveProfiles("integration")` does not automatically create a database, make `@Transactional` roll back all side effects, or block outbound networking. Profiles are only one part of choosing which configuration documents and conditional beans get selected.

```mermaid
flowchart TD
    A["@ActiveProfiles: select profile"] --> B["Spring Boot Config Data + property sources"]
    D["@TestPropertySource / @SpringBootTest properties"] --> B
    E["@DynamicPropertySource: dynamic container endpoints"] --> B
    B --> C["Spring Environment: effective values"]
    C --> F["@ConfigurationProperties / @Value / Bean factory"]
    F --> G["DataSource, Kafka client, HTTP client, scheduler"]
    G --> H["Integration test: observe real behavior"]
```

This diagram is a mental model. It does not imply that all properties share the same priority or load at the exact same moment. Across different Spring Boot versions, certain configuration sources and override rules may differ; check your actual version rather than copying a generic precedence table verbatim from another project.

## 4. Selecting Profiles with `@ActiveProfiles`

With JUnit Jupiter and Spring TestContext, declare:

```java
@SpringBootTest
@ActiveProfiles("integration")
class OrderServiceIT {

    @Test
    void createsOrder() {
        // Test runs under the integration profile.
    }
}
```

`@ActiveProfiles` is processed by Spring TestContext, not plain JUnit. In Spring Boot, `application-integration.yml` can be loaded alongside the base configuration. Names like `integration`, `it`, or `test` are project conventions, not mandatory framework names.

### 4.1. What Should Profiles Be Used For?

Appropriate uses:

- Configuring shorter timeouts/retries while keeping production mechanics for faster tests.
- Enabling a specific bean or adapter to verify in the integration environment.
- Disabling background jobs **outside** the boundary under test via explicit application flags.
- Selecting test logging/observability to reduce noise and aid investigation.
- Separating test configuration from staging/production endpoints to prevent accidental connections.

Needs that **should not by default be solved with profiles alone**:

- Generating dynamic container JDBC URLs/host ports: use `@DynamicPropertySource` or an appropriate Testcontainers–Spring Boot integration.
- Deleting data from prior tests: use explicit transactions, cleanup, or namespaces.
- Replacing all real repositories with mocks: this destroys the integration test's value if the repository is a boundary under verification.
- Supplying production secrets/credentials: tests must use resources and identities suited for the test environment.

### 4.2. `@Profile` Applied to Beans

```java
@Configuration(proxyBeanMethods = false)
class InventoryIntegrationConfiguration {

    @Bean
    @Profile("integration")
    InventoryDiagnostics inventoryDiagnostics() {
        return new InventoryDiagnostics();
    }
}
```

The `InventoryDiagnostics` bean only participates when the `integration` profile is active. If a core production bean must be conditionally selected, `@Profile("prod")` or `@ConditionalOnProperty` can be used, but avoid assuming `!prod` is a safe environment: a fresh runner with no active profiles also satisfies that negated condition.

**Bean selection behavior should be explicit and testable.** If a test runs under the `integration` profile and still needs a real HTTP client, keep the real client bean and only change its **base URL** to point at the stub; do not replace the client with a mock just to make the test turn green falsely.

### 4.3. Multiple Profiles and Inheritance

```java
@ActiveProfiles({"integration", "kafka"})
@SpringBootTest
class OrderCreatedConsumerIT {
    // ...
}
```

Multiple profiles allow composing configurations. However, if they declare overlapping properties, the override order depends on how Spring/Boot loads Config Data, profile activation, and value sources; do not design tests around undocumented conflicts.

In suites with a base test class, `@ActiveProfiles` follows annotation inheritance rules; a subclass can inherit profiles from its superclass. You can set `inheritProfiles = false` when you do not want inheritance. Always verify the **actual active profiles** at runtime rather than inferring them solely from annotations on a subclass.

## 5. Static Configuration with `application-integration.yml`

In Spring Boot, a common pattern is placing a test configuration file on the test classpath:

```text
src/
  main/resources/application.yml
  test/resources/application-integration.yml
```

Illustrative contents of `application-integration.yml`:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 4
  jpa:
    open-in-view: false
  flyway:
    enabled: true
  kafka:
    consumer:
      auto-offset-reset: earliest

order:
  inventory:
    connect-timeout: 500ms
    response-timeout: 800ms
  outbox:
    enabled: false
    poll-interval: 200ms
```

This is a **documentation example**, not a file to create for the current task. The `order.*` keys are **application-specific properties**: they only take effect if application code actually binds and uses them. For instance, `order.outbox.enabled: false` must be wired to appropriate bean conditions or scheduling; if the application ignores this property, the publisher will keep running.

Guidelines when authoring the file:

- Keep configuration static and consistent between laptops and CI: timeouts, pool sizes, intentional feature flags.
- Do not put JDBC URLs, Testcontainers host ports, production tokens, or fixed staging URLs here.
- Run production-like migrations when the test goal covers schemas/transactions.
- Do not switch `spring.jpa.hibernate.ddl-auto` to `create-drop` if you need to prove real Flyway/Liquibase migrations.
- Set Kafka `auto-offset-reset` intentionally for the test while also isolating groups/topics; setting `earliest` does not automatically erase messages from other tests.

### 5.1. A Profile-Specific File Is Not Where Profiles Are Activated

Do not rely on `spring.profiles.active: integration` inside `application-integration.yml` itself: the document is only chosen **after** the profile is determined, and modern Config Data restricts where profile-activating properties may appear.

Use `@ActiveProfiles("integration")`, intentional runtime flags, or the project's profile activation mechanism. Features such as profile groups and `spring.config.activate.on-profile` belong to Spring Boot Config Data; use them in the right place and understand how they differ from `@ActiveProfiles` in tests.

### 5.2. `application.yml` on Main vs. Test Classpaths

If both `src/main/resources` and `src/test/resources` contain a file with the same name, classpath resource resolution and build settings can cause the test file to replace the original content rather than merely supplementing it. A clearer design keeps shared defaults in main `application.yml` and test overrides in a profile file like `application-integration.yml`, unless you truly intend to replace the entire configuration.

## 6. `@TestPropertySource` for Narrow-Scope Overrides

`@TestPropertySource` is a **Spring TestContext Framework** mechanism useful when one class needs to override a few properties without creating another profile:

```java
@SpringBootTest
@ActiveProfiles("integration")
@TestPropertySource(properties = {
    "order.inventory.response-timeout=250ms",
    "order.retry.max-attempts=2"
})
class InventoryTimeoutIT {

    @Test
    void timesOutWithinConfiguredBudget() {
        // ...
    }
}
```

The `order.*` keys represent the illustrative application's contract; verify that the HTTP client/retry scheduler actually reads them.

Or point to a `.properties` file on the classpath:

```java
@TestPropertySource(
    locations = "classpath:integration-order.properties"
)
class OrderSettingsIT {
    // The file above must exist in actual test resources.
}
```

By default, `@TestPropertySource` supports property resource formats handled by Spring TestContext. **Do not assume you can point directly to a YAML file and have it loaded automatically like Spring Boot Config Data**; supporting YAML through this annotation requires an appropriate `PropertySourceFactory` or using Spring Boot's `application-integration.yml` instead.

### 6.1. Differences Between `@ActiveProfiles` and `@TestPropertySource`

| Question | `@ActiveProfiles` | `@TestPropertySource` |
| --- | --- | --- |
| Selects active profiles? | Yes | Not directly |
| Selects `@Profile`-annotated beans? | Yes, via active profiles | Not its primary purpose |
| Directly overrides a property? | Typically indirectly via profile config | Yes |
| Suitable when multiple classes share config? | Can use shared annotation/meta-annotation | Can be inherited or use shared annotation |
| Supplies random container endpoints? | No | Inconvenient; use a dynamic source |

Test subclasses can also inherit `@TestPropertySource` locations/inline properties depending on configuration. When a subclass requires its own scope, `inheritLocations` and `inheritProperties` attributes are available; avoid stacking multiple override layers without checking actual runtime values.

## 7. `@SpringBootTest(properties = ...)` and Scope Selection

Spring Boot offers inline test properties:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "order.outbox.enabled=false",
        "order.inventory.response-timeout=500ms"
    }
)
@ActiveProfiles("integration")
class CreateOrderHttpIT {
    // ...
}
```

This is convenient for **a single Spring Boot test class**. `@TestPropertySource` is a general Spring TestContext mechanism usable outside `@SpringBootTest`. Avoid using both to set the same property without a clear reason: having one key overridden across multiple layers makes it harder for others to tell which value is effective.

**Pragmatic selection rules:**

- **Configuration shared** by many tests: profile file on the test classpath.
- **A few static differences** for one class: inline `@TestPropertySource` or `@SpringBootTest(properties = ...)`.
- **Endpoints or credentials generated after container start:** `@DynamicPropertySource`, or Spring Boot's Testcontainers integration if supported by your version.
- **Changing bean behavior:** `@TestConfiguration`, `@Primary`, `@Import`, or conditional beans matching the contract.

Separating these decisions helps reviewers see which values are defaults, which are specific test intentions, and which are runtime outcomes.

## 8. `@DynamicPropertySource`: Wiring Real Containers into Spring

Mapped ports for PostgreSQL, Kafka, or an Inventory stub typically change on every run. Putting them in static YAML is wrong; Spring TestContext provides `@DynamicPropertySource` to register `Supplier`s that supply values when needed.

Example using PostgreSQL Testcontainers and a containerized HTTP stub:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class CreateOrderHttpIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> INVENTORY =
        new GenericContainer<>(
            DockerImageName.parse("wiremock/wiremock:3.10.0")
        )
            .withExposedPorts(8080)
            .waitingFor(
                Wait.forHttp("/__admin/mappings")
                    .forPort(8080)
                    .forStatusCode(200)
            );

    @DynamicPropertySource
    static void testEndpoints(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", POSTGRES::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", POSTGRES::getUsername
        );
        registry.add(
            "spring.datasource.password", POSTGRES::getPassword
        );
        registry.add(
            "order.inventory.base-url",
            () -> "http://" + INVENTORY.getHost()
                + ":" + INVENTORY.getMappedPort(8080)
        );
    }
}
```

The illustrative code assumes JUnit Jupiter, Spring Boot Test, Testcontainers, PostgreSQL driver, WireMock image dependencies, and corresponding imports. `order.inventory.base-url` is an application-specific key; the HTTP client must actually bind it.

`@DynamicPropertySource` is commonly a **static method** taking `DynamicPropertyRegistry` and registering `Supplier`s instead of reading endpoints at field declaration time. Values inside `Supplier`s are resolved when Spring needs them, so you must ensure containers are **started** by the time values are accessed. Using `@Testcontainers` with `static @Container` typically coordinates the lifecycle extension with context bootstrapping per supported patterns; never stop a container while the context still uses its datasource or HTTP client.

### 8.1. Kafka Testcontainers

For a real Kafka broker:

```java
@Container
static final KafkaContainer KAFKA =
    new KafkaContainer(
        DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
    );

@DynamicPropertySource
static void kafkaEndpoint(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.kafka.bootstrap-servers",
        KAFKA::getBootstrapServers
    );
}
```

This snippet should be integrated into a class/suite already configured with `@Testcontainers` rather than declaring two `@DynamicPropertySource` methods with duplicate keys. Kafka container APIs and supporting artifacts vary by Testcontainers version; some setups use `ConfluentKafkaContainer`. Choose a valid type for your actual build version, and do not assume the snippet runs standalone without proper image/module setup.

When the client runs **in the host test JVM**, `getBootstrapServers()` supplies the Testcontainers-mapped endpoint. If the Order app runs **inside another container**, Kafka's internal listener must advertise the proper Docker network hostname/port; do not copy a host-mapped bootstrap URL into a containerized app and assume it will work.

### 8.2. `@ServiceConnection` in Spring Boot

Some Spring Boot versions offer **Testcontainers service connections** via `@ServiceConnection` and the corresponding test module. For supported container/service types, the framework can derive `ConnectionDetails` to wire datasources or brokers, reducing `@DynamicPropertySource` boilerplate.

Do not assume every custom HTTP stub or `GenericContainer` is automatically recognized. If the app reads `order.inventory.base-url`, you will likely still need `@DynamicPropertySource` or custom test config to pass that URL. Stick to a single mechanism for wiring a datasource where possible, avoiding overlapping properties and connection details that complicate debugging when configuring the same client.

## 9. Property Precedence Order: Understand Principles, Verify Results

When a key appears in multiple sources, Spring resolves properties according to `PropertySource` order in `Environment`. Common reference points:

1. **Dynamic test properties** registered via `@DynamicPropertySource` have higher precedence than standard sources such as `@TestPropertySource`, environment variables, JVM system properties, and application property sources under the Spring TestContext contract.
2. **Inline test properties** from `@TestPropertySource` and Spring Boot test annotations are commonly used to override application configuration for a test context.
3. **Spring Boot Config Data**, environment variables, JVM properties, command-line arguments, and other sources have precedence determined by Spring Boot version and startup mode.
4. `application-integration.yml` supplies profile-specific values, but should not be assumed to override higher-priority runtime sources.

**This is not an absolute ranking across all sources and versions.** For example, command-line sources, JSON environment configs, config imports, test properties, and startup hooks can have specific rules. Whenever a value affects test correctness, read `Environment` from the running context and confirm real bean behavior rather than deducing it solely from file order.

### Example When Three Places Define One URL

```text
application-integration.yml:
  order.inventory.base-url = http://localhost:9999

@TestPropertySource:
  order.inventory.base-url = http://localhost:8088

@DynamicPropertySource:
  order.inventory.base-url = http://<container-host>:<mapped-port>
```

In this setup, a properly registered dynamic property wins for that key under TestContext rules. Yet if the Spring HTTP client was built with a **hardcoded URL** or reads from a different config key, seeing the right `Environment.getProperty(...)` still **does not prove** the client uses that URL. Run a real HTTP test checking that the stub receives the request.

### 9.1. Do Not Mix Mechanisms Just to "Be Safe"

If a profile already configures a 500 ms retry timeout, do not duplicate the same key into `@TestPropertySource` and again into `@SpringBootTest(properties)` unless the test genuinely intends to override it. Each key should have **one primary owner**, and overrides should have a reason visible in the test.

Values can also be misleading due to naming: `ORDER_INVENTORY_BASE_URL` matches Spring Boot relaxed binding for `order.inventory.base-url` in many cases; however, verify exact naming, binding sources, and casing for your version. Never guess how environment variables map across contexts and risk silently falling back to a production URL.

## 10. Verifying That Configuration Bound to the Real Client

A test checking `Environment` is a useful **diagnostic check**:

```java
@Autowired Environment environment;

@Test
void usesIntegrationProfileAndContainerInventoryUrl() {
    assertThat(environment.getActiveProfiles())
        .contains("integration");

    String url = environment.getRequiredProperty(
        "order.inventory.base-url"
    );
    assertThat(url).startsWith("http://");
    assertThat(url).doesNotContain("inventory.prod.example");
}
```

But a stronger test must invoke **the client the application actually uses**:

```java
@Autowired InventoryClient client;

@Test
void givenInventoryStub_whenReserving_thenActualClientCallsStub() {
    String orderId = "it-" + UUID.randomUUID();
    arrangeInventoryStubReturnsReserved(orderId);

    Reservation result = client.reserve(
        orderId, "BOOK-1", 2
    );

    assertThat(result.status()).isEqualTo("RESERVED");
    assertInventoryStubReceivedRequestFor(orderId);
}
```

`InventoryClient`, `Reservation`, and the two helpers are illustrative domain APIs. To prove the environment is wired correctly, HTTP traffic must cross a real socket to the configured stub rather than just doing `verify(mockClient)`. If TLS/proxies need verification, configure real test TLS/proxy endpoints matching production mechanics.

For databases, run real migrations on PostgreSQL Testcontainers and assert on committed data or relevant constraints/queries. `@DataJpaTest` typically rolls back the test transaction; that is not equivalent to proving a service commit on a separate HTTP server thread.

## 11. Test-Only Beans with `@TestConfiguration`

Properties alter configuration values; when you need to add a bean with test-specific logic, use **Spring Boot `@TestConfiguration`**. It fits objects that preserve the target boundary, such as a fixed `Clock` for testing business expiration or a recorder collecting side effects.

```java
@SpringBootTest
@ActiveProfiles("integration")
@Import(OrderTimeIT.FixedTimeConfiguration.class)
class OrderTimeIT {

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedTimeConfiguration {
        @Bean
        @Primary
        Clock testClock() {
            return Clock.fixed(
                Instant.parse("2030-01-01T10:00:00Z"),
                ZoneOffset.UTC
            );
        }
    }

    @Autowired Clock clock;

    @Test
    void usesFixedBusinessTime() {
        assertThat(Instant.now(clock))
            .isEqualTo(Instant.parse("2030-01-01T10:00:00Z"));
    }
}
```

This example assumes the application injects `Clock` wherever business time is computed. `@Primary` makes Spring prefer this bean when multiple candidates exist and injection is by type; if production code injects by a fixed qualifier/bean name, adjust accordingly. `@TestConfiguration` lives in test sources; Spring Boot processes nested static test configurations by dedicated rules, while `@Import` makes usage intent explicit.

**Do not** use a test bean to replace a real repository when testing transactions and persistence. If a unit test only needs a fake repository, label it accurately as a unit/slice test. Conversely, a fake `Clock` is completely reasonable when measuring expiration logic while still using real PostgreSQL and Kafka.

### 11.1. `@Configuration` vs. `@TestConfiguration`

- `@Configuration` is standard bean configuration and may be picked up by component scanning depending on packages and setup.
- `@TestConfiguration` is Spring Boot's mechanism for test-only configuration, with scanning/importing behavior tailored to test environments.
- A nested `@Configuration` class inside a test can sometimes replace how Spring Boot discovers the main application configuration, preventing expected beans from loading. Use `@TestConfiguration` when you want to **supplement** test configuration following Spring Boot conventions.
- Avoid enabling global bean definition overriding merely to replace beans ambiguously; prefer `@Primary`, explicit names/qualifiers, or clean conditional composition, and verify via tests which bean was chosen.

## 12. `@ConditionalOnProperty` and Controlling Background Tasks

In a full integration test, the outbox publisher/scheduler sometimes needs to run for real to verify events. Yet in a test solely checking API validation, that same scheduler might read half-prepared fixture data and introduce a race.

An intentional design supports toggling it via configuration:

```java
@Configuration(proxyBeanMethods = false)
class OutboxPublisherConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "order.outbox",
        name = "enabled",
        havingValue = "true",
        matchIfMissing = true
    )
    OutboxPublisher outboxPublisher(
            OutboxRepository repository,
            KafkaTemplate<String, String> kafka) {
        return new OutboxPublisher(repository, kafka);
    }
}
```

In an API/database-only test:

```java
@SpringBootTest(properties = "order.outbox.enabled=false")
class CreateOrderHttpIT {
    // Does not initialize OutboxPublisher bean through this condition.
}
```

This is an **example of an application designed to support a flag**, not a built-in Spring property. If the real publisher is created elsewhere or a `@Scheduled` method resides on another bean, this flag alone will not suffice. A Kafka-connected test must re-enable the publisher when that is the boundary under test.

When disabling background workers to isolate a test, ensure you do not accidentally omit a critical part of the business path. For instance, an outbox transaction test can disable the publisher while still asserting the outbox insert; a full-flow test must keep the publisher enabled and assert consumer completion.

## 13. Test Slices and Configuration: Lighter Does Not Mean More Mocked

Spring Boot offers test slices such as `@DataJpaTest` and `@WebMvcTest`, alongside full contexts via `@SpringBootTest`.

| Goal | Typical choice | Configuration checks needed |
| --- | --- | --- |
| JPA mappings, constraints, SQL | `@DataJpaTest` + PostgreSQL Testcontainers | `@AutoConfigureTestDatabase(replace = NONE)`, real datasource |
| Controller validation, MVC contract | `@WebMvcTest` | Service typically mocked or explicitly supplied; do not claim DB verified |
| Service transaction + outbox | `@SpringBootTest` or right-sized test config | Real PostgreSQL, proper transactions, controlled publisher |
| Kafka listener + DB | `@SpringBootTest` + Kafka/PostgreSQL Testcontainers | Topic/group, broker URL, consumer readiness |
| HTTP client adapter | Lean Spring context + WireMock/HTTP stub | Base URL, timeout, serialization, error mapping |
| Full API → Kafka → Inventory | `@SpringBootTest(RANDOM_PORT)` + multiple dependencies | All endpoints, feature flags, and async workers accurate |

With `@DataJpaTest`, default settings may **replace the datasource with an embedded database** if one is on the classpath. Set `@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)` when targeting PostgreSQL Testcontainers, and verify the app is not silently falling back to H2.

```java
@Testcontainers
@DataJpaTest
@ActiveProfiles("integration")
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDb(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    // Test insert/flush/query on real PostgreSQL.
}
```

Imports, repositories, and fixtures are omitted in this snippet. `@DataJpaTest` uses a test-managed rollback transaction by default; `saveAndFlush` helps test constraints/mappings, **not commits**. For HTTP server threads or Kafka listeners running their own transactions, rolling back the JUnit test thread will not erase data committed on other threads.

## 14. Spring TestContext Cache: Speed vs. Risk of Stale Endpoints

Spring TestContext caches `ApplicationContext` instances across tests with sufficiently equivalent configurations. This cuts startup overhead, yet introduces an issue if class A's container stops before the cached context is destroyed.

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant DB1 as PostgreSQL A
    participant CTX as Spring Context Cache
    participant B as Test Class B
    participant DB2 as PostgreSQL B
    A->>DB1: start, mapped port P1
    A->>CTX: create DataSource with URL P1
    A->>DB1: stop after class
    B->>DB2: start, mapped port P2
    B->>CTX: reuse context/cached DataSource P1
    CTX--xDB1: Connection refused or timeout
```

**Supplying a property via `Supplier` does not mean every bean automatically refreshes its value when the container changes.** Once Spring builds a `DataSource`, Kafka client, or HTTP client from the initial URL, that bean may hold onto the endpoint for the context's lifetime. Defining `@DynamicPropertySource` on another class does not automatically force a cached context to rebuild for a different runtime value.

### 14.1. Two Sound Design Directions

1. **JVM/context-scoped singleton container:** the resource outlives the shared context; each test isolates via business keys, schemas, topics, or cleanup. Avoid having `@Container` extension tear down a singleton after the first class if the context still needs it.
2. **Per-class container and context:** intentionally separate context configurations or use `@DirtiesContext` where needed, accepting the cost of recreating Spring contexts.

Do not sprinkle `@DirtiesContext` onto every test unnecessarily: it can slow the suite dramatically. Also avoid mixing global static mutable properties with context caching while expecting parallel safety.

### 14.2. What Contributes to the Cache Key?

Spring TestContext uses context configuration, active profiles, test property sources, and context customizers to decide whether a context can be reused. Methods registering dynamic properties contribute to context configuration, yet **a new container's runtime value does not necessarily create a distinct cache key**.

Therefore, standardize annotations and configurations across classes that genuinely share a container; for classes needing distinct endpoints, make context lifecycles explicit. Test extensions that mutate JVM-wide system properties between classes are another source of flakiness to eliminate.

### 14.3. Context Caching Is Not Container Reuse

Reusing a Spring context does not mean the database is clean. Conversely, Testcontainers might keep PostgreSQL running within the JVM while Spring still builds a separate context whenever profiles or test properties differ. Measure these two costs independently rather than lumping everything under "reuse."

## 15. Configuration Inheritance and Base Classes: Avoiding Hidden State

A base class can centralize shared integration settings:

```java
@ActiveProfiles("integration")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
abstract class BaseOrderIntegrationIT {
    // Shared test configuration, if every subclass shares the same scope.
}
```

This helps when all subclasses share the same topology, but becomes dangerous if the base class also:

- Starts Kafka for every test, even classes testing only repositories.
- Registers two property sources for the same key with unclear precedence.
- Enables or disables publishers unbeknownst to subclasses.
- Uses a static PostgreSQL container torn down while the cached context remains active.
- Has a `@BeforeEach` creating rows or emitting events not needed by every test.

Prefer **purpose-scoped shared infrastructure** over a "boot the world" base class—for example, separating `PostgresIntegrationSupport` from dedicated Kafka messaging config. When reusing annotations, composed annotations work well as long as you understand how Spring TestContext inherits and merges attributes.

**Design rule:** reading a test class should reveal its profile, main effective properties, and real dependencies without opening multiple parent classes hiding side effects.

## 16. Preventing Environment Drift Between Laptops and CI

Common sources of divergence:

| Source of drift | Symptom | Mitigation |
| --- | --- | --- |
| `SPRING_PROFILES_ACTIVE` on developer machine | Test loads wrong beans/config | Use explicit `@ActiveProfiles`, verify effective active profiles |
| JVM `-D...` flags in CI | Unexpected property overrides | Document valid overrides, assert real endpoints |
| `application.yml` from another environment | Staging/production base URL inherited | Dynamic test endpoints and fail-fast if URL is non-test |
| Random Docker mapped ports | Hardcoded `localhost:5432` fails | `getJdbcUrl()`, `getHost()`, `getMappedPort()` |
| Spring context cache | DataSource/HTTP client retains stopped container URL | Synchronize lifecycles or separate contexts |
| Runner proxy/DNS | HTTP client routes via wrong proxy or fails resolution | Configure/bypass per real client, check connectivity |
| TLS truststore/certs | Local trusts CA, CI does not | Deterministic test CA and trust config; never disable verification |
| External secrets/config imports | Tests depend on real accounts | Supply test credentials and block production connections |
| Leftover Kafka topics/groups | Old messages or offsets affect new runs | Dedicated namespaces, readiness, and cleanup |
| Schedulers/retry workers | Side effects occur after teardown | Control flags or wait for quiescence per scope |

An integration test suite should never require "someone's preconfigured machine." It must declare its permitted dependencies and fail clearly if Docker, networking, or test credentials are unavailable.

### 16.1. Security and Secrets Configuration

- Never commit production passwords, API keys, or real truststore passwords into test resources.
- Testcontainers can generate dedicated credentials for test databases; Spring retrieves them via suppliers/connection details.
- When proxy or TLS client certificates are required, use test-specific secrets, controlled provisioning, and log redaction.
- Never disable TLS hostname verification or use `trustAll` to "fix flaky CI."
- Never dump the entire `Environment`, as it may contain credentials. Log or assert only an **allowlist** of non-sensitive keys and mask secrets.

A reliable test endpoint setup should **fail closed**: if a dynamic URL is unconfigured, the test should error loudly rather than falling back to staging or production.

## 17. Profiles and Properties for Kafka, Transactions, and Async Workflows

When an integration test includes Kafka, properties heavily influence behavior:

- `spring.kafka.bootstrap-servers`: must point to the test broker matching the topology.
- Consumer `group.id`: needs class/suite isolation when sharing a broker.
- Topic names: created/registered properly, avoiding production topics.
- `auto.offset.reset`: only a fallback when the group lacks an offset; does not replace waiting for consumer readiness.
- Listener auto-startup: toggle per test scope; a repository-only test may not need listeners.

For transactions:

- Test datasource config must point to real PostgreSQL; schema migrations and constraints should run on the real dialect.
- If production uses Flyway/Liquibase, verify migrations on a clean DB instead of auto-generating schemas and claiming migrations were tested.
- `@Transactional` on `@DataJpaTest` can roll back test-thread fixtures, whereas HTTP requests and Kafka consumers typically use separate transactions.
- `@TestPropertySource` does not alter transaction boundaries or make published messages roll back.

For async workflows, a sound test verifies final state through bounded polling:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadCommittedOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

`loadCommittedOrderStatus` is an illustrative helper that must query via a suitable transaction/connection **after commit**. Do not use `Thread.sleep(5000)` in place of condition polling. If a test disables background consumers via properties, neither its name nor its assertions may claim to have tested the real consumer.

## 18. Configuration Matrix by Test Goal

A suite can document its scopes and profiles transparently:

| Suite | Profile | Key property/bean overrides | Real dependencies | Not needed / replaced |
| --- | --- | --- | --- | --- |
| `OrderRepositoryIT` | `integration` | Dynamic JDBC URL, embedded DB replacement disabled | PostgreSQL Testcontainer | HTTP/Kafka need not load |
| `OrderTransactionIT` | `integration` | Outbox publisher disabled if measuring only atomic insert | PostgreSQL, real transactions | Kafka may be omitted |
| `CreateOrderHttpIT` | `integration` | Web `RANDOM_PORT`, dynamic DB URL, deliberate feature flags | HTTP server + PostgreSQL | Inventory/Kafka if out of scope |
| `OrderCreatedConsumerIT` | `integration,kafka` | Dynamic Kafka bootstrap/topic/group, Inventory base URL | Kafka + PostgreSQL + HTTP stub | Real staging Inventory unnecessary |
| `InventoryClientIT` | `integration` | Stub URL/timeouts per test | Real HTTP client, WireMock server | Full Spring context if unnecessary |
| `OrderReservationFlowIT` | `integration,kafka` | DB, Kafka, stub endpoint; publisher/consumer enabled | API + DB + Kafka + HTTP client | Do not mock verified boundaries |

Profile and suite names are design conventions; actual annotations and CI jobs must match the project build. What matters is checking that the **actual topology** matches the table.

### 18.1. A Class Should Not Use Profiles Just to Turn "Everything Fake"

`@ActiveProfiles("test")` may suit unit/slice tests, whereas integration tests need real dependencies. If a test profile replaces all repositories, brokers, and HTTP clients with mocks, a full-flow test ceases to be an integration test regardless of its name. Replace **only external dependencies outside scope or requiring fault injection**, keeping verified business boundaries real.

## 19. Diagnosing Misconfiguration Systematically

When behavior diverges from expectations, check in this order:

1. **Profile:** which profiles are actually active in the Spring context? Is an unexpected profile inherited?
2. **Property source:** is the target key present in `Environment`? Which value is effective? Where was it declared?
3. **Bean:** is the right bean type injected? Did `@Primary`, `@Profile`, conditional beans, or test config pick the wrong adapter?
4. **Endpoint:** which host/port are the HTTP client/Kafka producer/DataSource connecting to? Are Docker networks, proxies, TLS, or mapped ports involved?
5. **Lifecycle:** has the container started and passed readiness, or is the context holding a stopped container's URL?
6. **Data:** on which database did migrations run; is a test transaction hiding commits from a server thread?
7. **Async:** has the Kafka listener subscribed, are group/topic right, or are schedulers/retries still running post-teardown?

Flowchart:

```mermaid
flowchart TD
    A["Test uses wrong dependency / unexpected behavior"] --> B{"Effective profile right?"}
    B -->|No| C["Fix @ActiveProfiles / inheritance"]
    B -->|Yes| D{"Environment property right?"}
    D -->|No| E["Check sources/precedence/Config Data"]
    D -->|Yes| F{"Real bean uses right property?"}
    F -->|No| G["Check binding, @Primary, @Profile, cached context"]
    F -->|Yes| H{"Endpoint reachable / ready?"}
    H -->|No| I["Check Docker, DNS, Kafka listener, proxy/TLS"]
    H -->|Yes| J["Check transactions, fixtures, async assertions"]
```

### Error A: "Passes Locally, CI Reports Connection Refused"

`application-integration.yml` contains `localhost:5432`, while Testcontainers maps PostgreSQL to a dynamic port. Register the JDBC URL using `POSTGRES::getJdbcUrl`. If the URL is already dynamic, check whether a cached DataSource points to a stopped container or whether the CI runner cannot reach the host-mapped port.

### Error B: "Set Property to False, Yet Scheduler Still Runs"

`order.outbox.enabled=false` has no effect if the app does not bind the property via `@ConditionalOnProperty` or scheduling configuration. Verify the bean/scheduler is genuinely disabled rather than merely checking the YAML key.

### Error C: "Thought Test Used PostgreSQL, Actually Ran H2"

`@DataJpaTest` automatically picks an embedded datasource when dependencies and defaults align. Set `@AutoConfigureTestDatabase(replace = NONE)`, inject the Testcontainers URL, and assert against real SQL/constraints.

### Error D: "Second Test Class Fails Even Though New Container Started"

The Spring context cache still holds a DataSource/HTTP client with the old mapped port. Use a singleton resource whose lifecycle aligns with the context, or separate/dirty the context while keeping class data isolated.

### Error E: "`@TestPropertySource` Points to YAML, Yet Values Do Not Appear"

By default, `@TestPropertySource` does not process YAML the same way Boot Config Data does. Place YAML in `application-integration.yml` or configure an appropriate `PropertySourceFactory`, then assert on both `Environment` and the bean.

### Error F: "Kafka Bootstrap Succeeds, Yet Consumer Sees No Events"

A valid bootstrap address is not enough; broker metadata/advertised listeners must be reachable, the consumer needs proper subscription/assignment, and group offsets and topics must match. Tests must use isolated fixtures and wait for outcomes instead of `Thread.sleep`.

## 20. Workflow for Building Reliable Integration Test Configuration

**Step 1 — Define test boundaries.** Write one sentence: "This test uses real PostgreSQL and Kafka, Inventory is an HTTP stub, and Order uses a real HTTP server." Out-of-scope components may be disabled by policy; never mix up mocks and reals.

**Step 2 — Choose profiles.** For example, `integration` for all integration suites, plus `kafka` where genuinely distinct capabilities are required. Use explicit `@ActiveProfiles` instead of relying on environment variables left on a laptop.

**Step 3 — Separate static and dynamic config.** Timeouts, pool sizes, and feature flags go in profile files; datasource URLs, Kafka bootstrap servers, and Inventory stub URLs come from Testcontainers/dynamic sources or connection details.

**Step 4 — Protect bean boundaries.** Use `@TestConfiguration` for `Clock` and genuinely needed test-specific beans; avoid accidentally mocking repositories or consumers under test. Confirm application conditional flags are actually honored.

**Step 5 — Define ownership and lifecycle.** If multiple classes share a Spring context, containers must outlive them; if containers are per-class, caching/configuration must match. Isolate IDs, topics, groups, and stub scenarios.

**Step 6 — Verify both config and behavior.** Asserting active profiles and effective URLs is fine, yet still execute real HTTP/SQL/Kafka operations and inspect business outcomes.

**Step 7 — Run on clean CI.** No leftover DBs or dev-machine credentials; retain selective logs without printing secrets. On failure, inspect in order: profile → property → bean → endpoint → transaction/async.

## 21. Practice Exercises

### Exercise 1 — Profiles and Timeouts

Create `application-integration.yml` per application design with `order.inventory.response-timeout=800ms`. Write `InventoryTimeoutIT` using `@ActiveProfiles("integration")`, overriding the timeout to `250ms` via `@TestPropertySource`. Configure the HTTP stub to delay `500ms` and verify that the **real client** times out. Explain why asserting `Environment.getProperty(...) == "250ms"` is not enough.

### Exercise 2 — PostgreSQL Testcontainers

Create `OrderRepositoryIT` with `@DataJpaTest`, `@AutoConfigureTestDatabase(replace=NONE)`, and `@DynamicPropertySource`. Verify a unique constraint and reading/writing JSONB or PostgreSQL-specific types if present in the project schema. Compare against running on an embedded database to explain which boundaries are not equivalent.

### Exercise 3 — Full Flow with Three Property Sources

Create `OrderReservationFlowIT` using PostgreSQL, Kafka, and an Inventory stub. Intentionally set `order.inventory.base-url` in the profile file and `@TestPropertySource` to unreachable addresses, then register the container endpoint via `@DynamicPropertySource`. Verify the effective value **and** that the Inventory stub actually receives the HTTP request. Afterward, remove the dynamic property to observe how the test fails and explain why.

### Exercise 4 — Spring Context Caching

Design two classes with similar Spring configurations where each creates its own PostgreSQL container. Observe the risk of the cached context/DataSource holding the prior class's endpoint. Propose two solutions: a JVM-scoped shared container with isolated data, or separate per-class contexts. Compare startup time and isolation.

### Self-Check Questions

1. How does `@ActiveProfiles` differ functionally from `@TestPropertySource`?
2. Why should fixed Testcontainers mapped ports not be placed in `application-integration.yml`?
3. Why does `@DynamicPropertySource` register a `Supplier` rather than assigning a plain string?
4. Why does reading the right URL from `Environment` not guarantee the HTTP client uses that URL?
5. How do `@TestConfiguration` and `@Profile` solve two different problems?
6. Why can an HTTP test running over `RANDOM_PORT` commit data that `@Transactional` on the JUnit method fails to roll back?
7. What changes are needed so a `@DataJpaTest` truly runs against PostgreSQL Testcontainers rather than an embedded DB?
8. Why can a cached Spring context retain the URL of a stopped container?
9. In Kafka tests, why is a valid `bootstrap-servers` value insufficient to ensure the consumer receives events?
10. How do you prove a feature flag actually disabled a worker rather than merely sitting in a config file?

## 22. Checklist Before Merging Test Configuration into CI

- [ ] Test clearly states which dependencies are real and which are stubbed/mocked.
- [ ] `@ActiveProfiles` selects profiles explicitly; inheritance/combinations are checked.
- [ ] Profile files contain only static configuration suited for test environments.
- [ ] `@TestPropertySource`/`@SpringBootTest(properties)` only override keys needed by that class.
- [ ] Dynamic JDBC URLs, Kafka bootstrap servers, and HTTP stub URLs are injected via proper Testcontainers mechanisms.
- [ ] No hardcoded mapped ports, production/staging addresses, or secrets exist in test resources.
- [ ] Effective properties **and** actual bean/client usage of those values are verified.
- [ ] Real repositories are not replaced by mocks when SQL/transactions are the test target.
- [ ] `@TestConfiguration` adds beans with clear responsibilities and no ambiguous overrides.
- [ ] Flags for publishers/consumers/schedulers are actually read by the app; tests toggle them strictly per scope.
- [ ] Container lifecycles match the Spring context cache without retaining stopped endpoints.
- [ ] PostgreSQL migrations, Kafka topics/groups, HTTP stubs, and fixtures are properly isolated.
- [ ] Boundaries between test-managed transaction rollbacks and HTTP/Kafka worker transactions are understood.
- [ ] Async tests wait for business outcomes with bounded timeouts instead of fixed sleeps.
- [ ] TLS verification and proxy policies are never disabled just to mask environment issues.
- [ ] CI runs from a clean runner; logs retain sanitized profiles/endpoints for diagnosis.
- [ ] Configuration is reviewed like production code, not treated as "invisible boilerplate just to turn tests green."

## 23. Summary

**Profiles, property sources, and test configuration** establish the real boundaries of every Spring integration test. `@ActiveProfiles` selects configuration groups and beans; Spring Boot Config Data supplies static values; `@TestPropertySource` and `@SpringBootTest(properties)` apply test-scoped overrides; `@DynamicPropertySource` or service connections wire dynamic Testcontainers endpoints; and `@TestConfiguration` adds test-only beans. Only when these mechanisms are aligned with **Spring context lifecycles**, **real transactions**, **isolated fixtures**, and **assertions on real behavior** will the suite be both trustworthy and stable in CI. Never stop at reading the expected property: verify that the application connected to the right dependency and produced the right business outcome.
