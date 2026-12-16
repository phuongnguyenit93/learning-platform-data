# `@DynamicPropertySource` for Wiring Dynamic Infrastructure Configuration

> **Chapter:** Spring TestContext  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests that verify real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI execution.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why endpoints, ports, credentials, and resource names of test dependencies must be supplied **at runtime** rather than hardcoded in source code.
2. Properly declare a `static @DynamicPropertySource` method accepting `DynamicPropertyRegistry` and register properties via `Supplier`.
3. Wire PostgreSQL Testcontainers, Kafka, and HTTP stubs into the Spring application context, distinguishing their usage from `@ServiceConnection`, `@TestPropertySource`, and profiles.
4. Understand initialization order, property precedence, lazy evaluation, and the impact of the **Spring TestContext cache** on container/stub lifecycles.
5. Design fixtures, cleanup, and post-commit assertions so tests verify real integration rather than merely proving a URL was injected.
6. Analyze common CI configuration failures: connection refused, wrong ports, reading properties too early, data leaks, and reusing contexts pointing to stopped dependencies.

## 1. Why Is Dynamic Configuration Required for Integration Tests?

Suppose `Order API` running in Spring Boot requires PostgreSQL and calls `Payment API`. On machine A, PostgreSQL might map to `127.0.0.1:49152`; in CI, the port might be `51627`. HTTP stubs also pick an available port on every startup. If a test file hardcodes `localhost:5432` or `http://localhost:8089`, the test will only work in one specific environment—or worse, connect to another service listening on that port.

The issue goes beyond the port number itself. Spring must know the address **before creating the `DataSource`, HTTP client, Kafka producer, and dependent beans**. Updating a Java field after the context has already initialized does not guarantee that beans pick up the new value.

`@DynamicPropertySource` is a **Spring TestContext Framework** mechanism allowing tests to register properties into the application context's `Environment` during context preparation. Those properties can pull values from resources known only after runtime initialization, such as:

- JDBC URL, username, and password of a `PostgreSQLContainer`.
- Bootstrap servers of a Kafka container.
- Base URL assigned on a random port by WireMock or MockWebServer.
- Redis host/port or an object-storage emulator endpoint.
- Namespace, topic, or consumer group for a **test context**.

As a result, business code simply reads properties like `spring.datasource.url` or `app.payment.base-url`. The test supplies **connection values**, while services, repositories, and clients keep their production logic intact.

## 2. Understanding `@DynamicPropertySource` Accurately

### 2.1. Core Syntax

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

class ExampleIntegrationTest {

    @DynamicPropertySource
    static void registerDynamicProperties(DynamicPropertyRegistry registry) {
        registry.add("app.remote.base-url",
                () -> "http://127.0.0.1:12345");
    }
}
```

This snippet **illustrates syntax**, not recommended configuration, since the port is hardcoded. In real tests, the `Supplier` must read the endpoint actually provided by the container or stub.

Important rules:

1. The method annotated with `@DynamicPropertySource` must be **`static`**, discovered by Spring TestContext when preparing the application context.
2. It takes exactly one parameter of type `DynamicPropertyRegistry`.
3. `registry.add(String name, Supplier<Object> valueSupplier)` registers the property name and a supplier function.
4. The `Supplier` is typically invoked **when the property is resolved**, not necessarily at the line `registry.add(...)`.
5. Registered values are consumed by **Spring Environment/property binding**; they do not automatically mutate previously built beans or start containers.

### 2.2. A `Supplier` Is Different from a Static Value

Recommended pattern once `postgres` is declared:

```java
registry.add("spring.datasource.url", postgres::getJdbcUrl);
registry.add("spring.datasource.username", postgres::getUsername);
registry.add("spring.datasource.password", postgres::getPassword);
```

Here, `postgres::getJdbcUrl` is a method reference; the code does not read the container address during static field initialization. When Spring binds the datasource, the property is supplied from a container that already has a live endpoint.

**Common misconception:** a lazy supplier **does not start the container automatically**. The container/stub must be initialized and ready via an appropriate lifecycle mechanism (JUnit extension, initializer, fixture lifecycle). If Spring resolves a property before the dependency is ready, fetching the URL or opening a connection will fail.

Avoid side effects inside a supplier:

```java
// Anti-pattern: generates a new namespace every time the property is read.
registry.add("app.integration.namespace",
        () -> "it-" + UUID.randomUUID());
```

Because a supplier can be invoked multiple times, different beans may receive different namespaces. Compute a stable value once per **context lifecycle**:

```java
static final String NAMESPACE =
        "it-" + UUID.randomUUID().toString().substring(0, 12);

@DynamicPropertySource
static void register(DynamicPropertyRegistry registry) {
    registry.add("app.integration.namespace", () -> NAMESPACE);
}
```

If you need distinct IDs per HTTP call or per test method, generate **request IDs, correlation IDs, or fixture keys** at the method level instead of forcing the Spring context to reinitialize per invocation.

### 2.3. Property Precedence

Properties added via `@DynamicPropertySource` have **high priority** in Spring's test property resolution order—higher than common sources like `@TestPropertySource`, system properties, environment variables, and application property sources.

This helps when a test must guarantee it points to a stub URL, but creates a risk: if a profile sets `app.payment.base-url` to a sandbox, a `@DynamicPropertySource` in the test can still override that property to point to the stub.

Therefore:

- Register only the properties that genuinely need overriding.
- Use separate test classes/profiles for **local stubs** and **provider sandboxes**.
- Inspect effective values during troubleshooting, while **never printing passwords or tokens**.
- Do not assume a change in `application-test.yml` takes effect when a dynamic property of the same name exists.

### 2.4. It Is Not a Standalone DI Container

`@DynamicPropertySource` only registers **configuration**. It does not:

- Create database schemas or run Flyway/Liquibase for the application.
- Create Kafka topics or start consumers automatically.
- Guarantee services return correct business results.
- Provision real secrets or connect to sandboxes automatically.
- Reset data, transactions, caches, mocks, or stubs after each test.

A sound integration test still requires fixtures, actions, and assertions across the target boundary.

## 3. Lifecycle from JUnit to Spring TestContext

In a test class using JUnit Jupiter, Spring Boot, and Testcontainers, the typical flow is:

```mermaid
flowchart TD
    A["JUnit Jupiter discovers test class"] --> B["Testcontainers extension<br/>manages static @Container"]
    B --> C["Container starts and obtains mapped port"]
    C --> D["Spring TestContext prepares<br/>ApplicationContext"]
    D --> E["@DynamicPropertySource<br/>registers Suppliers into Environment"]
    E --> F["Spring creates DataSource,<br/>HTTP client, and beans"]
    F --> G["Test exercises real HTTP/JDBC/broker"]
    G --> H["Assert post-commit state<br/>and clean up fixtures"]
    H --> I["Class ends: release<br/>context / container / stub"]
```

This diagram shows **common coordination**, not a substitute for verifying extension and application lifecycles. Steps can overlap across frameworks and versions. The strict requirement is that dependencies have valid connection details **before the beans that need them initialize**.

### 3.1. `static @Container`

With JUnit 5 and `@Testcontainers`, a `static @Container` typically starts before tests in the class and stops after the class completes. Instance-level containers have shorter lifecycles. In examples sharing a Spring context, a static container lets invocations in the class share one PostgreSQL engine.

Note: **static does not mean the container runs for the entire test suite**. If Spring caches the application context across classes while the Testcontainers extension stops the first class's container, datasources/clients in the reused context may point to a dead resource.

### 3.2. Spring Contexts Can Be Cached

Spring TestContext caches application contexts by test/context configuration. Methods in the same class typically share one context; other classes with equivalent configuration may also reuse it. Dynamic properties are registered per context method/metadata, not as a promise that the context rebuilds whenever a container or static field changes.

Two common strategies:

- **Per-class lifecycle:** use `@DirtiesContext(classMode = AFTER_CLASS)` when containers/stubs stop at the end of the class so subsequent classes do not reuse the stale context. The trade-off is more frequent context startups across the suite.
- **Per-suite lifecycle:** keep containers and stubs alive long enough for all contexts using them, with explicit startup/shutdown and data isolation rules.

If test subclasses inherit the same `@DynamicPropertySource` yet produce different dynamic values, context caching can cause confusion. Spring recommends `@DirtiesContext` when subclasses need distinct dynamic values so contexts rebuild with the right config.

### 3.3. HTTP Stubs Must Be Ready Before Clients Bind URLs

A Spring Boot HTTP client is usually constructed during context refresh. If WireMock starts **inside `@BeforeEach`**, while the dynamic supplier resolves earlier, the client may receive an empty URL or an unbound port. Start the stub in a static initializer or a lifecycle mechanism ready before the context boots, then stop it when the class finishes and handle context caching accordingly.

## 4. Integration Example: PostgreSQL Testcontainers and WireMock

### 4.1. Sample Application Assumptions

Assume the Order application has:

- `POST /orders` accepting `requestId`, `sku`, and `quantity`.
- `OrderService` calling `PaymentHttpClient` over HTTP to `POST /charges`, then writing `orders` to PostgreSQL.
- The HTTP client reading `app.payment.base-url` and `app.payment.api-token` from Spring configuration.
- When the provider (stubbed in test) returns `AUTHORIZED`, the API returns `201 Created` and stores `payment_status = 'AUTHORIZED'`.
- Schemas/migrations, PostgreSQL driver, and client beans already exist in the application.

We want to **keep the real HTTP server, real HTTP client, and real PostgreSQL**, replacing only the payment provider with a controllable HTTP stub.

### 4.2. JUnit 5 / Spring Boot Code Sample

```java
import java.util.Map;
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderDynamicPropertiesIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static final WireMockServer paymentStub =
            new WireMockServer(options().dynamicPort());

    static final String namespace =
            "it-" + UUID.randomUUID().toString().substring(0, 12);

    static {
        // Start before Spring creates the payment client.
        paymentStub.start();
    }

    @DynamicPropertySource
    static void dynamicProperties(DynamicPropertyRegistry registry) {
        // PostgreSQL connection details provided by Testcontainers.
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        // HTTP stub port assigned by WireMock at runtime.
        registry.add("app.payment.base-url", paymentStub::baseUrl);
        registry.add("app.payment.api-token", () -> "stub-only-token");

        // Stable value scoped to the Spring test context.
        registry.add("app.integration.namespace", () -> namespace);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void clearPaymentStub() {
        paymentStub.resetAll();
    }

    @AfterAll
    static void stopPaymentStub() {
        paymentStub.stop();
    }

    @Test
    void writesAuthorizedOrderThroughRealHttpAndDatabase() {
        String requestId = namespace + "-" + UUID.randomUUID();

        paymentStub.stubFor(post(urlEqualTo("/charges"))
                .withHeader("Authorization",
                        equalTo("Bearer stub-only-token"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId)))
                .willReturn(aResponse()
                        .withStatus(200)
                        .withHeader("Content-Type", "application/json")
                        .withBody("""
                                {"authorizationId":"auth-test-1",
                                 "status":"AUTHORIZED"}
                                """)));

        try {
            var response = http.postForEntity("/orders",
                    Map.of("requestId", requestId,
                           "sku", "BOOK-1",
                           "quantity", 1),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);

            // Real HTTP client sent the request to the stub.
            paymentStub.verify(1, postRequestedFor(urlEqualTo("/charges"))
                    .withHeader("Authorization",
                            equalTo("Bearer stub-only-token"))
                    .withRequestBody(matchingJsonPath(
                            "$.idempotencyKey", equalTo(requestId))));

            // State has been committed in real PostgreSQL.
            Integer rows = jdbc.queryForObject("""
                    select count(*) from orders
                    where request_id = ?
                      and payment_status = 'AUTHORIZED'
                    """, Integer.class, requestId);
            assertThat(rows).isEqualTo(1);
        } finally {
            // Delete only this run's fixture; if schema has FKs/outbox,
            // cleanup must cover related tables in the proper order.
            jdbc.update(
                    "delete from orders where request_id = ?", requestId);
        }
    }
}
```

### 4.3. Why Is This a Meaningful Integration Test?

1. `@SpringBootTest(RANDOM_PORT)` starts a real HTTP server in the test; `TestRestTemplate` makes requests across the HTTP boundary.
2. `PostgreSQLContainer` provides a real PostgreSQL engine and dynamic port. `@DynamicPropertySource` pulls the exact JDBC URL/credentials supplied by the container rather than guessing `localhost:5432`.
3. The application's `PaymentHttpClient` uses the exact same property names in production and tests. In the test, the base URL points to WireMock while HTTP serialization, headers, status handling, and client code all execute for real.
4. `paymentStub.verify(...)` observes real requests arriving at the stub; the SQL query verifies real post-commit state.
5. Unique `requestId` isolates fixtures; `paymentStub.resetAll()` isolates mappings and the request journal per test; DB cleanup runs explicitly because the server commits data.

**Evidence boundaries:** the test above does not test the real provider, provider TLS/authentication, Kafka delivery, or production database cluster behavior. Where needed, build dedicated sandbox/contract or messaging tests. `@DynamicPropertySource` does not widen the boundaries under test; it simply wires dependencies properly.

**Runnability notes:** the code is a template for compatible Spring Boot, Testcontainers, and WireMock versions; endpoints, schemas, DTOs, property names, transactions, migrations, and libraries must be adapted to your project. The example assumes Spring Boot 3.1+ or compatible, Java 17+, and WireMock supporting the shown APIs.

## 5. When to Use `@ServiceConnection`?

Since Spring Boot 3.1, `@ServiceConnection` supports generating **connection details** for container services recognized by Spring Boot. For PostgreSQL, the three JDBC properties in the example can be replaced with:

```java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;

@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
```

With `spring-boot-testcontainers` and a supported container type, Spring Boot uses these connection details to build the datasource. Then the `@DynamicPropertySource` method in our example only needs **application-defined** properties such as the HTTP stub base URL, fake API token, and namespace:

```java
@DynamicPropertySource
static void dynamicProperties(DynamicPropertyRegistry registry) {
    registry.add("app.payment.base-url", paymentStub::baseUrl);
    registry.add("app.payment.api-token", () -> "stub-only-token");
    registry.add("app.integration.namespace", () -> namespace);
}
```

**Do not automatically use both `@ServiceConnection` and `@DynamicPropertySource` for the same datasource without a clear reason.** They operate through different configuration mechanisms (connection details vs. Environment properties); when both are present, you must know which component reads which to avoid inconsistent endpoints.

| Scenario | Recommendation |
| --- | --- |
| PostgreSQL/Redis/Kafka container supported by Spring Boot on Boot 3.1+ | Prefer `@ServiceConnection` where appropriate |
| Custom services, custom HTTP clients, stub base URLs | `@DynamicPropertySource` for application-specific property names |
| Using Spring TestContext without Spring Boot Testcontainers integration | `@DynamicPropertySource` is the general mechanism |
| Needing endpoints/credentials from an existing staging or sandbox | Profiles + environment/secret manager config; dynamic registration only if helpful |

`@DynamicPropertySource` belongs to Spring TestContext; it **does not require** Spring Boot 3.1+. `@ServiceConnection` is specifically Spring Boot's integration with Testcontainers in supported versions.

## 6. Wiring Kafka, Redis, and Other Dependencies

### 6.1. Kafka Bootstrap Servers and Namespaces

For producer/consumer tests, a real broker must run when verifying Kafka protocol, serialization, topics, keys, and offsets. Configuration may look like:

```java
// Assumes a static Kafka container managed by JUnit is declared,
// and topic/group names have a stable lifecycle for the test context:
static final String TOPIC = "it-" + UUID.randomUUID() + ".orders";
static final String GROUP = "it-" + UUID.randomUUID() + ".projection";

@DynamicPropertySource
static void registerMessaging(DynamicPropertyRegistry registry) {
    registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    registry.add("app.events.order-topic", () -> TOPIC);
    registry.add("app.events.consumer-group", () -> GROUP);
}
```

This is an **illustrative snippet**, not a standalone compilable class: `kafka` must be declared using the Testcontainers module in use, and application code must read `app.events.order-topic`/`app.events.consumer-group`. When running producer/consumer tests, create topics or design auto-creation intentionally, ensure consumers are ready before emitting events, and verify side effects with deadline-bounded polling.

**Distinguish two concerns:** `spring.kafka.bootstrap-servers` directs broker connectivity; `TOPIC`/`GROUP` are resource names isolating data and offsets. Connecting to the right broker is not enough if two suites share the same topic/group and consume each other's events.

### 6.2. Redis Host/Port

For a Redis container, properties might be:

```java
registry.add("spring.data.redis.host", redis::getHost);
registry.add("spring.data.redis.port", redis::getFirstMappedPort);
registry.add("app.cache.key-prefix", () -> NAMESPACE + ":");
```

This example targets **Spring Boot 3.x** if the app uses those properties and a Redis container is declared. Mapped ports are only valid once the container has started. Key prefixes help separate data, but do not replace reset/cleanup mechanisms or protect against `FLUSHALL` on a shared Redis instance.

### 6.3. Cloud Emulators or HTTP Mocks

For an S3 emulator, local cloud service, or HTTP stub, declare the application client's properties (e.g., `app.storage.endpoint`). Still decide what the test actually proves: an emulator shows SDK/serialization compatibility with a simulated implementation, not real cloud IAM, quotas, or cloud behavior; an HTTP stub tests the client over HTTP without proving the real provider is compatible.

## 7. Dynamic Data and Configuration Should Not Be Mixed Up

| Data | Example | When should it be generated? | Why |
| --- | --- | --- | --- |
| **Context-level endpoints** | JDBC URL, stub base URL | Before beans needing connections are created | DataSources/clients typically bind config during context refresh |
| **Local test secrets** | Testcontainers password, fake stub token | When dependency initializes; passed via registry | Avoids hardcoding external system tokens/ports |
| **Sandbox secrets** | Provider token | CI secret manager/workload identity | Never commit, never log, enforce least privilege |
| **Context-level namespaces** | Topic name, Redis prefix | Once per context lifecycle | Producer/consumer beans may lock resource names at startup |
| **Invocation-level fixtures** | `requestId`, `eventId`, unique SKU | `@BeforeEach` or inside each `@Test` | Prevents prior test data from affecting later tests |
| **Outcomes/evidence** | HTTP status, DB rows, broker records | After real action finishes | Gather post-commit/post-consume for meaningful evidence |

A classic mistake is writing `registry.add("app.events.topic", () -> UUID...)` and finding the producer and consumer connected to two different topics. A supplier is **not a per-request ID generator**. When properties must vary between tests, design separate contexts/classes or pass request-scoped runtime context properly per architecture.

## 8. Comparison with Other Spring TestContext Configuration Mechanisms

| Mechanism | Where does it supply values? | When to use | Caveats |
| --- | --- | --- | --- |
| `@ActiveProfiles("integration")` | Activates profiles, selects matching property sources/beans | Selecting static test config, timeouts, log levels | Profiles do not automatically know dynamic container ports |
| `application-integration.yml` | Spring Boot profile property source | Non-sensitive, stable config | Never commit real tokens or production endpoints |
| `@TestPropertySource` | TestContext property source | Overriding known values in tests | Inconvenient for runtime-assigned mapped ports |
| `@DynamicPropertySource` | Dynamic test property source with suppliers | JDBC URL, stub URL, Kafka bootstrap, context namespace | Must manage lifecycles, static method, high precedence |
| `@ServiceConnection` | Spring Boot connection details | Boot-supported service containers | Depends on Boot/Testcontainers integration; does not replace custom properties |
| Environment variables/secret manager | Process or workload runtime config | Sandbox URLs, credentials, identities | Requires fail-fast and secret leakage protection |

Example:

```java
@ActiveProfiles("integration")
@TestPropertySource(properties = {
    "app.payment.connect-timeout=1s",
    "app.background-jobs.enabled=false"
})
@SpringBootTest
class PaymentIntegrationIT {
    // @DynamicPropertySource is declared if dynamic endpoints are needed.
}
```

`@TestPropertySource` suits static parameters, whereas a base URL relying on a WireMock port is the canonical case for `@DynamicPropertySource`. The `app.*` names are examples; the application must actually have beans reading those properties.

## 9. Common Pitfalls and How to Diagnose Them

### 9.1. Registering Properties After Context Initialization

**Symptom:** the HTTP client still calls the default URL even though `@BeforeEach` updated a static field.

**Cause:** the client was constructed during Spring context refresh; mutating a Java variable afterward does not alter prior bindings.

**Fix:** start the stub/container and supply the base URL via a dynamic property before the context builds the client. If you need different endpoints per invocation, use separate test classes/contexts or explicitly design the client for per-request endpoints.

### 9.2. Supplier Reads Mapped Port of an Unstarted Container

**Symptom:** unmapped port error or failure connecting to the database while creating the datasource.

**Cause:** container lifecycle did not ensure the resource started before properties were read.

**Fix:** declare `@Testcontainers` + `static @Container` properly, or manage early startup consistently. Never call `getMappedPort` assuming a container might not yet be running.

### 9.3. Spring Context Cache Points to a Stopped Container

**Symptom:** the first test class passes, the next fails with `Connection refused` despite having the same `@DynamicPropertySource`.

**Cause:** the context cache retained the `DataSource`/client while the previous class's container/stub stopped.

**Fix:** align resource lifecycles with the context cache; use `@DirtiesContext(AFTER_CLASS)` for class-scoped resources, or use suite-scoped containers/stubs with clear lifecycle management. `@DirtiesContext` incurs context-rebuild cost, so weigh the trade-off.

### 9.4. Two Configuration Sources Write the Same Property

**Symptom:** editing `application-integration.yml` leaves the test connecting to the old endpoint.

**Cause:** a dynamic property with the same key has higher precedence.

**Fix:** audit profiles, `@TestPropertySource`, and `@DynamicPropertySource`; maintain a single primary owner per connection scenario. Never fall back a sandbox URL to a production URL when a variable is missing.

### 9.5. Hardcoding Ports and Mistaking `localhost`

**Symptom:** passes locally, yet the CI container fails to connect to `127.0.0.1`.

**Cause:** `localhost` is scoped to the current process/container's network namespace. When the test JVM runs inside its own container, `localhost` is not necessarily the Docker daemon host or dependency container.

**Fix:** use `getJdbcUrl()`/`getHost()`/`getMappedPort()` or an actual topology-aware endpoint; do not assemble `localhost:5432` manually. Across multiple containers on a shared Docker network, use configured service aliases/DNS rather than host-mapped ports.

### 9.6. Assuming Passing the Right URL Means the Test Verified Behavior

**Symptom:** context loads cleanly, yet migrations fail, repositories do not save, or Kafka consumers miss events.

**Cause:** property injection only **wires the path**. Proving integration requires observable actions and assertions.

**Fix:** invoke real APIs/services; check committed rows, HTTP requests hitting stubs, topics, and consumers when in scope. For async flows, use deadline-bounded polling; avoid fixed `Thread.sleep` in place of evidence.

### 9.7. Printing Secrets While Debugging

**Symptom:** tokens/passwords leak into test logs, custom stack traces, or CI artifacts.

**Fix:** log only environment type, property names, and non-sensitive endpoints; redact `Authorization`, `password`, private keys, and personal data. Real sandbox credentials must come from CI secret managers and never be used in tests calling stubs.

### 9.8. Parallel Tests Sharing Namespaces and Cleanup

**Symptom:** tests pass individually but fail randomly across the full suite.

**Cause:** containers are shared while fixtures/topics/groups/Redis prefixes are not isolated; one test's teardown deletes another test's data.

**Fix:** use per-run/context request IDs, event IDs, schemas/topics/groups, or prefixes; delete only test-owned resources. Never `TRUNCATE`, `FLUSHALL`, or delete shared topics unless exclusively owned.

### Troubleshooting Reference Table

| Observed failure | First thing to check | Direction to fix |
| --- | --- | --- |
| `Connection refused` creating `DataSource` | Is the container running; which JDBC URL is effective? | Lifecycle + dynamic JDBC properties |
| `IllegalStateException` reading mapped port | Has the container started? | Start/wait before resolving properties |
| HTTP client calls unintended host | Property binding, dynamic overrides, profile | Single URL source; check allowlist in sandbox tests |
| Kafka receives wrong events | Topic, group ID, event correlation, offsets | Dedicated namespace and exact event assertions |
| Later test context fails after earlier passes | Stopped resource, cache reuse | `@DirtiesContext` or shared lifecycle |
| Flaky DB assertions | Colliding fixtures, wrong transaction/cleanup | Unique data; commit before reading |
| Sandbox test gets 401/429 | Secrets/scopes/quotas/endpoints | Verify config safely, separate provider errors from business errors |

## 10. Transactions, Fixtures, and Asynchronous Tests

Suppose a test calls `POST /orders` against a real HTTP server. Even if the JUnit test has `@Transactional`, a transaction on the test method **will not roll back** transactions committed on the server's HTTP handler thread. `@DynamicPropertySource` does not change that rule.

A sound strategy:

1. Seed fixtures with unique business keys and **commit before the HTTP request**; avoid holding locks in a test transaction when the server needs to read the same rows.
2. Execute the HTTP request via a real client against the Spring Boot server.
3. Read the database after the response confirms commit, or poll when business logic runs asynchronously.
4. Query by the exact business/correlation key so you never read another test's data.
5. Clean up in foreign-key order or use separate databases/schemas; wait for async workers to finish if present.

When testing Kafka producers/consumers, supplying the right `bootstrap-servers` via the registry **does not mean** the producer published or the consumer processed the message. Verify records or downstream effects using a wait condition such as:

```java
// Illustrative; orderId, repository, and Awaitility are configured in real tests.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    var state = orderReadModelRepository.findByOrderId(orderId);
    assertThat(state).isPresent();
    assertThat(state.get().status()).isEqualTo("RESERVED");
});
```

Where messages may be redelivered, assert **idempotent side effects** rather than assuming the listener runs only once. If no observable output exists, add test recording/readers rather than waiting indefinitely.

## 11. Exercise: Replacing Hardcoded Values with Dynamic Properties

### Prompt

You inherit an integration test class configured as follows:

```java
@SpringBootTest
class SubscriptionIT {
    // Anti-pattern: hardcoded infrastructure, brittle in CI.
    static final String JDBC = "jdbc:postgresql://localhost:5432/subscriptions";
    static final String KAFKA = "localhost:9092";
    static final String PAYMENT = "http://localhost:8089";
}
```

The application exposes `POST /subscriptions`, writes to PostgreSQL, records an outbox entry, and uses a payment HTTP client. Another messaging test requires real Kafka.

**Requirements:**

1. Keep real PostgreSQL, but run it via Testcontainers on a random port.
2. Have the real HTTP client call WireMock on a random port, handling `AUTHORIZED` and `503` in two separate tests.
3. In the messaging test, fetch bootstrap servers from Kafka Testcontainers and use dedicated topic/group namespaces.
4. Keep every business key unique per test without deleting other runners' data.
5. Explain when `@DirtiesContext` is needed versus when a shared resource lifecycle should be used.

### Sample Solution for the Configuration Section

```java
// In the test class with postgres, paymentStub, and namespace already declared:
@DynamicPropertySource
static void testConnections(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
    registry.add("app.payment.base-url", paymentStub::baseUrl);
    registry.add("app.integration.namespace", () -> namespace);
}
```

For Kafka, add `registry.add("spring.kafka.bootstrap-servers", kafka::getBootstrapServers)` inside **the messaging test class declaring the appropriate Kafka container**. If the app requires topic/group names, register those real application properties as well, while ensuring topic provisioning and consumer readiness.

**Verification answer:** in the API → DB test, do not just assert HTTP 201; verify the corresponding subscription/outbox rows after commit. In the HTTP client test, verify the actual request arriving at WireMock, its payload, and business state after `503`. In the Kafka test, verify the event through the broker and downstream effect by correlation ID. None of these can be inferred merely from the registry returning the right URL.

### Self-Assessment Questions

- **Why use a `Supplier` instead of constructing a fixed URL?** Because dependency addresses/ports are known only at runtime, and properties resolve when Spring configures beans.
- **Can you start WireMock in `@BeforeEach` and then supply its base URL to beans?** Avoid doing so if beans are created before `@BeforeEach`; a valid endpoint must exist before the context constructs clients.
- **Does a `static @Container` guarantee the Spring context is evicted from cache after the class?** No; context caching and container lifecycles are separate mechanisms.
- **Does registering `spring.datasource.url` automatically create schemas?** No; migrations/schemas must be prepared by the application or tests.
- **Why is invoking `@DynamicPropertySource` per `@ParameterizedTest` invocation inappropriate?** Because it belongs to context preparation, not per-method property updates; pass varying inputs through fixtures or requests instead.
- **If a test aims to verify the real provider, is WireMock enough?** No; you need contract verification or sandbox tests with test credentials and controlled endpoints.

## 12. CI Readiness Checklist

- [ ] `@DynamicPropertySource` method is `static` and takes `DynamicPropertyRegistry`.
- [ ] Every property name matches a real application bean/configuration; no invented `app.*` keys with no consumer code.
- [ ] Suppliers read real addresses from containers/stubs without hardcoding dynamic ports.
- [ ] Containers/stubs are ready before Spring resolves endpoints or builds clients.
- [ ] Suppliers do not generate new IDs/namespaces every time a property is read.
- [ ] Checked highest-precedence property sources to prevent unintended overrides from profiles/sandboxes.
- [ ] Used `@ServiceConnection` only where Spring Boot and container types support it, without overlapping datasource config.
- [ ] Spring context cache and container/stub lifecycles align; `@DirtiesContext` is justified where used.
- [ ] Fixtures, request IDs, and event IDs are unique per invocation; teardown deletes only test-owned data.
- [ ] HTTP tests against a real server do not rely on JUnit test-transaction rollbacks.
- [ ] Messaging tests explicitly handle topic/group/consumer readiness and eventual consistency.
- [ ] Sandbox configs/real credentials come from secret managers and never appear in logs or source.
- [ ] Assertions check outcomes at the target boundary, not merely context loading or property injection.
- [ ] On test failure, reporting distinguishes configuration, infrastructure, transaction, and business errors.

## Key Takeaway

`@DynamicPropertySource` connects Spring TestContext to **runtime-only infrastructure details** through `DynamicPropertyRegistry` and `Supplier`s. Combined properly with JUnit, Testcontainers, WireMock, and Spring context lifecycles, it enables suites to run real HTTP, SQL, and messaging without depending on developer laptop or CI runner ports. Still, registering properties is only **the wiring step**: a reliable integration test also requires ready environments, isolated fixtures, clear transaction boundaries, post-commit/post-consume side-effect checks, and safe cleanup.
