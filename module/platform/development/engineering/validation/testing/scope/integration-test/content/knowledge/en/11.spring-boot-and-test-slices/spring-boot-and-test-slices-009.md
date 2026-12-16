# Choosing a Slice, Selective Context, or Full Context by Objective

## 1. How much Spring context does a test need?

A test verifying controller JSON validation may need only Spring MVC infrastructure. A test verifying JPA mappings needs an `EntityManager`, repository, and PostgreSQL. Yet a test verifying that an HTTP request traverses controller, service, transaction, and database needs more components. If every test boots the entire Spring Boot application, the suite becomes slow, hard to isolate on failure, and often forces configuring Kafka, Redis, or unrelated providers. If every test uses narrow slices, we risk falsely concluding the whole integration path works even though key beans were never wired together.

In the **Spring Boot and Test Slices** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we select JUnit/Spring TestContext setups to verify real interactions across **APIs, services, databases, messaging, and external dependencies**. The focus is using **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to design well-scoped tests that stay stable in CI and produce evidence matching the objective.

**Core principle:** choose the **smallest context that still keeps intact every boundary your assertions must prove**. “Smallest” does not always mean a slice; sometimes the smallest option meeting the goal is the full application context. Conversely, a “full context” does not automatically prove real dependencies ran if those beans are mocked or the data path was never exercised.

### After this lesson, you will be able to

1. Explain the differences among a **test slice**, a **selective context**, and a **full Spring Boot context**.
2. Choose `@WebMvcTest`, `@DataJpaTest`, `@JdbcTest`, `@SpringJUnitConfig`, or `@SpringBootTest` to fit the goal.
3. Distinguish `@SpringBootTest(webEnvironment = MOCK)` + MockMvc from `RANDOM_PORT` + a real HTTP client.
4. Determine which beans/configurations load, which dependencies are replaced, and the limits of the test's evidence.
5. Combine PostgreSQL Testcontainers with a JPA slice or full context without accidentally falling back to H2.
6. Recognize traps around slice transaction rollback, test-managed transactions, context caching, and container lifecycles.
7. Build a suite matrix balancing CI runtime, fault diagnosis, and integration confidence.

## 2. “Slice”, “selective”, and “full” are three distinct options

### 2.1. Test slice: Spring Boot supplies specialized auto-configuration

Spring Boot provides annotations such as `@WebMvcTest`, `@DataJpaTest`, `@JdbcTest`, `@JsonTest`, `@RestClientTest`, and other technology slices. They focus on one application layer, enable supporting components for that layer, and typically **do not scan all application services**.

Examples:

- `@WebMvcTest(OrdersController.class)` focuses on the controller and MVC, using MockMvc to send simulated requests into Spring MVC.
- `@DataJpaTest` focuses on entities, JPA repositories, `EntityManager`, and the database for persistence tests.
- `@JsonTest` focuses on JSON serialization/deserialization without starting an HTTP server.

A slice can perform **real integration testing within its loaded scope**. For example, `@DataJpaTest` wired to PostgreSQL Testcontainers tests SQL/JPA mappings against a real database. However, it **does not verify** the HTTP → controller → service → repository path.

### 2.2. Selective context: the test author selects beans and configuration

With `@SpringJUnitConfig` (or `@ExtendWith(SpringExtension.class)` combined with `@ContextConfiguration`), you explicitly list which components/configurations to load. These tests can be lean and make the dependency graph across a few beans explicit.

Characteristics:

- Does not automatically include full Spring Boot auto-configuration unless intentionally imported/configured.
- Requires specifying dependent beans, `@Configuration`, datasources, transaction managers, or HTTP clients needed.
- Can combine real services + real repositories/datasources or a test double for out-of-scope parts.
- Fits when verifying wiring/behavior of **a well-bounded cluster of beans** rather than the entire application.

A selective context **is not the same as a test slice**. Slices are prebuilt per-technology configurations; a selective context is a scope designed explicitly by the team.

### 2.3. Full context: `@SpringBootTest`

`@SpringBootTest` loads the Spring Boot application context from the chosen application configuration. It is usually the right fit when multiple layers must operate together: controllers, services, repositories, transactions, security, serializers, event publishers, and integration config.

However:

- `webEnvironment = MOCK` does not start a real TCP-listening HTTP server; MockMvc can attach to exercise Spring MVC on a broad context.
- `webEnvironment = RANDOM_PORT` starts an embedded web server on a random port; clients such as `TestRestTemplate` can send real HTTP requests.
- Full context **does not automatically start PostgreSQL, Kafka, or real external providers**; dependencies still require Testcontainers, test services, or an explicitly stated replacement.
- Full context can be slower or harder to isolate, especially if the application has startup hooks, scheduled tasks, or external clients.

### Overview comparison

| Criterion | Test slice | Selective context | Full `@SpringBootTest` |
|---|---|---|---|
| Bean selection | Boot slice auto-config + restricted scanning | Test explicitly lists configs/components | Loads app configuration per Boot conventions |
| Relative speed | Usually faster than full | Depends on chosen bean graph | Usually higher startup overhead |
| Realism to production app | One selected layer | An intentional integration cluster | Many app layers in one context |
| Web server socket | Usually no, e.g. `@WebMvcTest` | Only if manually configured | Yes with `RANDOM_PORT` or `DEFINED_PORT` |
| Real database | Possible if slice connects to Testcontainers | Possible if datasource is wired manually | Possible if datasource points to real DB |
| App-wide security/filters/wiring | Not guaranteed | Only selected beans | Yes if loaded from app config |
| Best suited for | MVC contract, JPA/SQL, JSON, client serialization | Scoped wiring/service cluster | Multi-layer journeys and integration config |
| Evidence **not** automatic | Layers outside slice | Excluded beans/dependencies | Unrun external dependencies, unasserted paths |

**Startup cost** is only one criterion. A fast test that skips the boundary you need to verify is worth less than a full-context test that actually catches regressions.

## 3. Start from the verification objective, not from the annotation

Before picking a context type, answer five questions.

**1. Which boundary is the target under test?** HTTP mapping, validation, SQL migrations, JPA mappings, service transactions, message producer/consumer, or the entire chain?

**2. Which components must run for real?** Do we need the real controller, real security filters, real transaction manager, real PostgreSQL, real Kafka broker, or can an external service be replaced by an HTTP stub?

**3. Where is the final evidence observed?** MockMvc response, reloaded entity, PostgreSQL row, Kafka record, post-consumer projection, HTTP response from a real socket?

**4. What may be replaced?** Is mocking the service reasonable when testing MVC mapping? Can a REST provider be replaced by WireMock when testing client error handling? How do these replacements limit conclusions?

**5. Which risk matters more than cost?** If the goal is catching broken wiring after refactoring or transaction commit bugs, picking an overly narrow slice is premature optimization.

A well-stated objective:

> “When a client sends a valid `POST /api/orders`, the application must return 201 and commit one `orders` row into real PostgreSQL; the test runs through a real HTTP server while the payment provider is simulated.”

From this objective, `@WebMvcTest` is insufficient because it normally mocks the service and skips persistence. `@SpringBootTest(RANDOM_PORT)` + Testcontainers PostgreSQL + an HTTP stub is a fitting candidate.

Conversely:

> “When `quantity` is negative, `OrdersController` returns 400 with a properly structured validation error; the service is not called.”

`@WebMvcTest(OrdersController.class)` with a mock service and MockMvc proves that exact objective without starting PostgreSQL.

## 4. Decision diagram by boundary to protect

```mermaid
flowchart TD
    A["From test goal and Then assertions"] --> B{"Only HTTP mapping / validation / MVC filters?"}
    B -- "Yes" --> W["@WebMvcTest + MockMvc"]
    B -- "No" --> C{"Mainly entity/JPA queries/schema?"}
    C -- "Yes" --> J["@DataJpaTest + matching DB engine"]
    C -- "No" --> D{"Only a selected cluster of beans/config?"}
    D -- "Yes" --> S["@SpringJUnitConfig / @ContextConfiguration"]
    D -- "No" --> E{"Need full-app multi-layer wiring?"}
    E -- "Yes" --> F{"Need real HTTP socket?"}
    F -- "No" --> M["@SpringBootTest(MOCK) + MockMvc"]
    F -- "Yes" --> H["@SpringBootTest(RANDOM_PORT) + HTTP client"]
    E -- "No" --> O["Redefine objective/test type"]
    W --> G["Document mocked dependencies"]
    J --> G
    S --> G
    M --> G
    H --> G
    G --> T["Assert at the right boundary; do not overclaim"]
```

These are **selection guidelines**, not rigid laws. A complex controller security test might use `@WebMvcTest` with imported security config, or a full context if testing app-wide security wiring. A repository test needing real queries might choose `@DataJdbcTest` instead of `@DataJpaTest` if the app uses Spring JDBC rather than JPA.

## 5. `@WebMvcTest`: the right place for controllers and HTTP contracts

Suppose the application provides:

- `POST /api/orders` accepting JSON with `sku` and `quantity`.
- Validation enforcing `quantity >= 1`.
- `OrdersController` calling `OrdersService.place(...)` and returning 201 with an `OrderReceipt` body.

When the goal is strictly verifying **routing, parsing, validation, and response mapping**, `OrdersService` can be mocked. The example illustrates Spring Framework 6.2+ with `@MockitoBean`; on older Spring Boot/Framework releases, projects may use `@MockBean` per compatible version. Do not mix annotations from the two APIs without checking your project version.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(OrdersController.class)
class OrdersControllerWebSliceTest {

    @Autowired MockMvc mvc;

    @MockitoBean OrdersService ordersService;

    @Test
    void validJson_returns201AndMappedResponse() throws Exception {
        when(ordersService.place(any(CreateOrderRequest.class)))
            .thenReturn(new OrderReceipt("ord-31", "SKU-42", 2));

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-42","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").value("ord-31"))
            .andExpect(jsonPath("$.quantity").value(2));
    }

    @Test
    void quantityZero_returns400BeforeCallingService() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-42","quantity":0}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(ordersService);
    }
}
```

**Preconditions for running this example:** `OrdersController` has matching mappings and validation, `CreateOrderRequest`/`OrderReceipt` are application DTOs; class and package names must match the project. If Spring Security is on the classpath, filters and CSRF/authentication rules may block requests; configure matching security test setup (e.g., mock users, CSRF tokens when needed) or make clear which filter policy is under test—**never** disable all filters merely to get a green test.

### What does this test prove?

- MVC receives JSON and routes to the controller loaded in the slice.
- Validation and response mapping for components inside the slice match expectations.
- The controller interacts with the mock service as configured.

### What has this test NOT proven?

- That `OrdersService` executes real business logic.
- That the repository writes to PostgreSQL, transactions commit, or migrations succeed.
- That Kafka messages are emitted or consumers run.
- That an HTTP request traversed a real socket/network, because MockMvc executes requests through in-JVM MVC test infrastructure.

A rule: **if you mock the service and assert 201, you only prove the controller returns 201 when the mock service returns a receipt**. Never name the test `endToEndOrderIsPersisted` when the database was never touched.

## 6. `@DataJpaTest`: persistence integration within JPA scope

Suppose you want to catch bugs in `request_id` column mappings, unique constraints, or JPQL queries on PostgreSQL. A JPA slice fits if the test needs:

- Real JPA entity mappings and repositories.
- `EntityManager` and persistence-supporting auto-configurations.
- SQL/migrations or schema setup matching the engine.
- No controller, HTTP socket, Kafka consumer, or full service graph.

### 6.1. Watch out for embedded databases

When a project has H2/HSQL/Derby and uses default `@DataJpaTest`, Spring Boot may replace the datasource with an embedded test database depending on auto-configuration and dependencies. If the target is **PostgreSQL**, make sure the slice connects to PostgreSQL Testcontainers:

```java
import java.util.UUID;
import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryJpaSliceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_jpa_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository repository;
    @Autowired EntityManager entityManager;

    @Test
    void findByRequestId_loadsMappedQuantityFromPostgres() {
        String requestId = "it-" + UUID.randomUUID();

        // Entities/repositories and migrations are real app components.
        repository.saveAndFlush(
            new OrderEntity(requestId, "SKU-42", 2)
        );
        entityManager.clear();

        var reloaded = repository.findByRequestId(requestId);

        assertThat(reloaded).isPresent();
        assertThat(reloaded.orElseThrow().getQuantity()).isEqualTo(2);
    }
}
```

**Assumptions:** `OrderEntity` has the matching constructor, `OrderRepository` is a Spring Data JPA repository with `findByRequestId(String)` returning `Optional<OrderEntity>`; the app provides matching migrations/schema. This snippet illustrates slice and datasource selection and does not include entity/repository definitions.

### 6.2. What else must be verified beyond annotations?

- `@AutoConfigureTestDatabase(replace = NONE)` keeps the configured datasource instead of accidentally swapping in an embedded database.
- `@DynamicPropertySource` passes the PostgreSQL container's JDBC URL/credentials into the Spring context.
- Proper migrations/schema run inside the slice. **Do not assume** Flyway/Liquibase or data SQL setup ran if the test profile disables them.
- `saveAndFlush()` forces SQL synchronization with the DB; `entityManager.clear()` prevents reads from merely pulling the entity out of the first-level cache.
- **`@DataJpaTest` is typically transactional and rolls back after each method.** Seeing a row read back inside the same test transaction proves mappings/queries, **yet does not prove the use case commits successfully over HTTP or in an independent transaction**.

If the goal is verifying commit/rollback of a service with its own transaction boundary, write a service integration test without an outer JUnit transaction, or use a full/selective context managing that exact boundary.

### 6.3. Other persistence slices by technology

| Annotation | Typical scope | What usually remains untested |
|---|---|---|
| `@DataJpaTest` | JPA entities, `EntityManager`, Spring Data JPA repositories | Controllers, full service orchestration, brokers, external HTTP. |
| `@JdbcTest` | JDBC + `DataSource`/`JdbcTemplate` and supporting test setups | JPA mappings or web flows. |
| `@DataJdbcTest` | Spring Data JDBC repositories and related config | JPA/Hibernate, controllers, brokers. |
| `@DataMongoTest` | MongoDB mappings/repositories, depending on stack and real connection | SQL transactions and PostgreSQL paths. |
| `@JsonTest` | Jackson/JSON binding within serialization scope | Controller routing, filters, DB. |

Do not pick an annotation just because its name sounds like “integration test.” Identify the **data path to observe** and the real engine used.

## 7. Selective context with `@SpringJUnitConfig`

When a test needs only a small group of Spring-managed beans to verify their wiring/interactions, you can build a context manually instead of using Boot's full context or a technology slice.

For example, `PriceQuoteService` takes `DiscountPolicy` and `Clock`. The goal is verifying Spring DI wires both dependencies properly, with time fixed for deterministic results:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig(classes = PricingWiringIT.SelectedBeans.class)
class PricingWiringIT {

    @Autowired PriceQuoteService pricing;

    @Test
    void selectedBeans_applyPolicyAtFixedClock() {
        var quote = pricing.quote("SKU-42", 100_000L);
        assertThat(quote.discountedTotal()).isEqualTo(90_000L);
    }

    @Configuration(proxyBeanMethods = false)
    static class SelectedBeans {

        @Bean
        Clock clock() {
            return Clock.fixed(
                Instant.parse("2026-01-15T10:00:00Z"),
                ZoneOffset.UTC
            );
        }

        @Bean
        DiscountPolicy discountPolicy() {
            return new TenPercentDiscountPolicy();
        }

        @Bean
        PriceQuoteService pricing(
            DiscountPolicy discountPolicy, Clock clock) {
            return new PriceQuoteService(discountPolicy, clock);
        }
    }
}
```

**Assumptions:** `PriceQuoteService`, `DiscountPolicy`, `TenPercentDiscountPolicy`, and `quote(...)` are application classes with the described contract. This is an example of **selected bean wiring**, not persistence testing; no PostgreSQL, HTTP server, or Kafka is involved.

### 7.1. When a selective context needs a real DB

You can import a repository implementation, datasource, transaction manager, and relevant migration config using PostgreSQL Testcontainers. Be explicit about:

- Which beans enter the context and which are excluded.
- Which datasource/transaction manager governs SQL.
- Which mechanism initializes migrations/schema.
- Whether fixtures are committed or live only in a test transaction.
- Whether you are accidentally rebuilding half of production config while missing an important transaction/security interceptor.

There is no real benefit in manually importing dozens of beans and auto-configurations just to avoid `@SpringBootTest`. Once the selective graph turns complex, a Boot-supported full context or slice is clearer and less error-prone.

### 7.2. `@SpringJUnitConfig` is not a mini `@SpringBootTest`

`@SpringJUnitConfig` combines Spring TestContext's JUnit Jupiter support with `@ContextConfiguration`. It **does not automatically activate** all Boot auto-configurations, `TestRestTemplate`, or a web server. Any auto-configured beans you need must be explicitly provided/imported or obtained via a fitting configuration.

Pick the context intentionally so tests neither pass via fake dependencies nor fail because out-of-scope beans were not loaded.

## 8. Full context with MockMvc: testing multiple layers without HTTP sockets

A very useful middle ground is using a **full application context** while sending requests via **MockMvc**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrderApplicationMockMvcIT {

    @Autowired MockMvc mvc;

    @Test
    void validOrder_returns201ThroughApplicationBeans() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-31","sku":"SKU-42","quantity":2}
                    """))
            .andExpect(status().isCreated());
    }
}
```

**Example limitations:** fixtures, datasource, and app dependencies must be supplied; a fixed `requestId` is unsuitable for repeated or parallel runs without DB isolation. The sample illustrates only the **context style and invocation**. In a real test, use unique IDs, clean up rows, assert DB data, and configure external providers as required.

This approach verifies wiring across controller → service → repository in the full app context when both repository and DB are real. However, it **does not send HTTP over TCP sockets**, so it cannot prove issues that arise only with real network connections or embedded server runtimes.

### `@WebMvcTest` + MockMvc vs. `@SpringBootTest` + MockMvc

Both use the `MockMvc` API, yet their **bean graphs** differ. `@WebMvcTest` restricts to the MVC slice and typically requires mocking services; `@SpringBootTest` can load real services and repositories. Thus reviews must inspect not just `mvc.perform(...)` calls, but also annotations, beans, and replaced dependencies.

## 9. Full context with `RANDOM_PORT`: real HTTP to real PostgreSQL

If the objective is protecting **client → embedded HTTP server → Spring MVC → service → transaction → PostgreSQL**, choose full context with a random port and Testcontainers PostgreSQL. Here is a fuller example illustrating how it differs from a slice.

Assume the application has:

- `POST /api/orders` accepting `requestId`, `sku`, and `quantity`.
- When valid, the service inserts into `orders(id, request_id, sku, quantity)` on PostgreSQL and returns 201.
- Production migrations create the schema and the controller maps JSON to `OrderResponse`.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_full_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createOrder_returns201AndPersistsExactlyOneRow() {
        requestId = "it-" + UUID.randomUUID();

        var payload = new CreateOrderRequest(
            requestId, "SKU-42", 2
        );

        ResponseEntity<OrderResponse> response =
            http.postForEntity(
                "/api/orders", payload, OrderResponse.class
            );

        // Real HTTP: API contract condition.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().requestId())
            .isEqualTo(requestId);

        // Real persistence: verify saved data.
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE request_id = ? AND sku = ? AND quantity = ?
            """,
            Long.class, requestId, "SKU-42", 2
        );
        assertThat(count).isEqualTo(1L);
    }

    @AfterEach
    void cleanup() {
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderResponse(
        Long id, String requestId
    ) {}
}
```

### 9.1. Evidence this test delivers

- Embedded server receives HTTP requests on a **real random port** in the test environment.
- JSON → controller → service → repository must be wired properly to return HTTP 201.
- PostgreSQL Testcontainers receives real data; the JDBC probe reads back the matching row by request ID.
- When the server's transaction commits before returning the synchronous response, the row is observable after the HTTP response.

**Evidence not automatic:** Kafka producer and consumer, external payment HTTP, retries, outbox, rollback failures, or performance. Full context does not mean every external dependency ran for real; if the code path does not traverse the message broker, the test does not verify messaging.

### 9.2. Test-managed transactions do not roll back server transactions

Do not annotate an HTTP test with `@Transactional` expecting server-created rows to roll back automatically. The test method runs on the **JUnit thread**, while real requests run on a **separate web server thread** with its own transaction. Therefore:

- Fixtures must commit before HTTP requests so the server can read them.
- Cleanup must delete committed data or use isolated databases/schemas.
- If async outbox/consumers exist, wait for completion and clean up in FK order.
- Do not rely solely on repository caches to infer durability; a JDBC probe gives clearer persistence proof.

## 10. Testcontainers and `@ServiceConnection`: wiring dependencies at the right layer

In both JPA slices and full contexts, test dependencies must be wired properly. Problems often arise when tests point to H2 by mistake, PostgreSQL runs on a different host port, or a cached Spring context holds a stopped container's URL.

### 10.1. Dynamic connection wiring

`@DynamicPropertySource` injects datasource URL/username/password into the Spring `Environment` when Spring TestContext constructs the context. This is a flexible way to use Testcontainers. In Spring Boot versions supporting `@ServiceConnection` (Spring Boot 3.1+ with matching integration modules), service connection metadata can replace manual property declarations for supported containers.

Do not assume both mechanisms automatically combine as intended. Choose the mechanism matching your version and verify the datasource or Kafka bootstrap servers truly point to the container.

### 10.2. Container ready differs from app ready

- Testcontainers manages starting the service inside a container.
- The Spring context must create datasources, transaction managers, beans, and migrations.
- Scenario fixtures must exist and be committed if an HTTP server or consumer on another thread needs to read them.
- After Act, assertions verify business outcomes.

For Kafka, broker readiness does not mean topics exist, listeners have partition assignments, or consumers have updated projections. When testing a real Kafka path, ensure topic/consumer readiness and use Awaitility for asynchronous outcomes.

### 10.3. Context caching and container lifecycle

Spring TestContext caches `ApplicationContext` instances across tests with compatible configurations. Meanwhile, Testcontainers JUnit `static @Container` fields typically have a per-test-class lifecycle. When a cached context points a datasource to a stopped container's port, subsequent classes fail intermittently when running the whole suite.

Designs must align container and context lifecycles: share containers at an appropriate scope, use distinct contexts for distinct configurations, or use project-supported lifecycle management. Never fix this with `Thread.sleep(...)` when the URL already points to a dead container.

## 11. Messaging and external dependencies: choosing context by evidence chain

### 11.1. Example of four Kafka goals

| Goal | Candidate context | Evidence and limits |
|---|---|---|
| Verify serializer builds right JSON for `OrderCreated` | `@JsonTest` or very small context | Serialization works in code; does not prove Kafka broker received a record. |
| Verify producer bean/config sends record to broker | Selective context with Kafka config + Kafka Testcontainers, or full context | Broker holds record with expected topic/key/payload if probed for real; does not prove business consumer ran. |
| Verify consumer reads event and updates DB projection | Context with real listener + Kafka/PostgreSQL Testcontainers | With real listener and DB, can assert projection state; does not necessarily test HTTP routes. |
| Verify POST → DB/outbox → Kafka → consumer → projection | Full context or integration environment with all needed beans and services | End-to-end chain evidence if producer and consumer run and final state is asserted. |

### 11.2. Do not substitute mocks into “full context” by name

A `@SpringBootTest` with `@MockitoBean KafkaTemplate`, followed by `verify(mockKafkaTemplate).send(...)`, only proves the app called a mock inside a full context. It does not prove a record was published to the broker. If the goal is network messaging, use Kafka Testcontainers or a real test broker and observe resulting records/data.

### 11.3. External HTTP providers: replace intentionally

To test how a client handles 200/400/500 responses, timeouts, and headers, WireMock/MockWebServer acts as a real HTTP dependency over a local socket, even though the **real business provider has been replaced**.

- `@RestClientTest` fits certain client/serialization tests on Spring-supported APIs.
- Full context + WireMock fits when testing service orchestration with a provider stub.
- A real sandbox/provider is needed only when the goal requires external contracts/behavior and the environment is safe and stable.

Always document clearly: **which parts are real, which are mocked, which are HTTP stubs**, and how that bounds the test's conclusions.

## 12. Decision table from realistic scenarios

| Scenario to protect | Recommended starting option | Key assertions | Avoid overclaiming |
|---|---|---|---|
| Controller rejects negative quantity with HTTP 400 | `@WebMvcTest` | Status + validation response; service not called | Does not prove DB or business transactions. |
| JSON datetime/enum in DTO serializes properly | `@JsonTest` | JSON fields and round-trip rules | Does not prove HTTP routing. |
| JPA query by `requestId` on PostgreSQL | `@DataJpaTest` + Testcontainers | Reload entity and real fields/queries | Does not prove use case commits over HTTP. |
| Spring Data JDBC saves/reads aggregate | `@DataJdbcTest` + matching DB | Real SQL/row mappings | Does not test JPA or controllers. |
| Wiring service with policy and clock | `@SpringJUnitConfig` | Bean interactions, rule outcomes | Does not test Boot full auto-config. |
| Security filters, validation, and service mapping together | `@SpringBootTest(MOCK)` + MockMvc | Responses/filters + DB side effects if present | No TCP HTTP server yet. |
| API creates order and genuinely persists to PostgreSQL | `@SpringBootTest(RANDOM_PORT)` + PostgreSQL | HTTP 201 + right row, committed | Kafka/external providers if untested. |
| Kafka consumer creates projection | Context with listener + Kafka/Postgres Testcontainers | Topic/record + right projection | Does not prove HTTP if not invoked via API. |
| Rollback failure after two SQL UPDATEs | Context with service proxy + real DB; test not `@Transactional` | Exception + DB snapshot before/after | Auto-rollback slices can hide bugs. |
| Staging E2E across services | System environment, not just one Spring context | Cross-service observable contracts | Single-JVM context does not replace real topology. |

**There is no single “best” annotation for every goal.** One application can and should use multiple test types across different CI tiers.

## 13. Transactions and test data: how context choice affects them

### 13.1. Persistence slices usually roll back by default

`@DataJpaTest` and some data slices normally open a test-managed transaction and roll back after each method. This keeps repository tests independent, yet:

- Queries inside the same transaction see uncommitted rows.
- Passing results cannot prove the service commits at the right boundary.
- Flush/commit exceptions/constraints may surface at different times than expected.
- For listeners or HTTP requests on other threads, uncommitted fixtures can be invisible.

When tests must verify real commits, design without an outer JUnit transaction, or manage transactions explicitly with test tools (e.g., `TestTransaction` where appropriate) and inspect state post-commit.

### 13.2. Full context does not automatically roll back

`@SpringBootTest` only loads a context; **there is no general rule that SpringBootTest tests automatically roll back data**. If you explicitly add `@Transactional` to the test, behavior depends on how the SUT is invoked and transaction boundaries:

- Calling the service directly on the same thread: the service may join the test's transaction.
- Calling an HTTP server with `RANDOM_PORT`: requests run in a different thread/transaction.
- Kafka consumers: listeners run asynchronously, usually in their own transactions.

Therefore use dedicated cleanup or isolated databases/schemas for tests with committed side effects.

### 13.3. Isolate data to match the target

Use a unique `requestId`/`eventId` per scenario, and query by exact ID rather than table-wide `SELECT COUNT(*)`. Under parallel execution, check container/schema scope, transaction isolation, and fixture conflicts. When consumers can write asynchronously, wait for side effects to finish or isolate/stop workers before teardown.

### 13.4. Do not let annotations “rescue” broken fixtures

If a slice fails due to a missing datasource or a controller slice lacks a service bean, verify your context choice. Never blindly add `@SpringBootTest` just to get beans or add `@MockitoBean` on critical services and declare “integration tests complete.” Every change alters the **scope of evidence**.

## 14. Performance, context cache, and CI stability

A suite can become slow because many distinct contexts boot repeatedly, not just because individual tests run slowly.

### Factors that make contexts differ

Spring TestContext caches contexts by a **configuration key** comprising classes, active profiles, test properties, initializers, context customizers, and how bean overrides apply. Two classes with differing configurations may not share the cache.

- Adding `@MockBean`/`@MockitoBean` with different mocked types changes context customization and reduces reuse.
- `@DirtiesContext` forces closing/evicting the context from cache; use only when state genuinely cannot be reset safely.
- Changing profiles/properties across classes spawns multiple costly contexts.
- Reusing a cached context whose container already stopped causes connection errors. **Cache reuse is valid only while dependencies remain alive.**

### Keeping the suite reasonable

1. Use slices for tests focused on MVC/JPA/JSON, running many cases against the same context configuration.
2. Use selective contexts for stable wiring clusters, not for rebuilding half-baked replicas of production.
3. Reserve full context + Testcontainers for high-value integration paths and startup/wiring verification.
4. Reuse fixture helpers while avoiding shared mutable data across tests.
5. Pin Testcontainers images/tags intentionally with protocol-accurate readiness and bounded timeouts.
6. Separate provisioning failures (Docker/DB not ready) from business assertion failures.
7. Measure context boot time, new context count, container latency, and total job time before optimizing.

**Do not sacrifice key boundaries just to shave a few CI seconds.** Trim unnecessary duplication, keep targeted full-context smoke/integration cases, and keep plenty of focused slice cases.

## 15. Common wrong choices

### Mistake 1 — Using `@WebMvcTest` to “prove the DB saves orders”

Services in the slice are usually mocked or absent; HTTP 201 comes only from mock responses, with no DB row. **Fix:** narrow the goal to the controller contract, or use a context with real service/repository/DB and assert persistence.

### Mistake 2 — Using `@DataJpaTest` and assuming the HTTP endpoint works

A JPA slice loads no controllers, filters, or embedded HTTP server. **Fix:** add full-context/MockMvc or `RANDOM_PORT` tests as appropriate.

### Mistake 3 — Calling every `@SpringBootTest` end-to-end

A full context inside one JVM does not supply a real broker or external providers. MockMvc HTTP does not cross sockets either. **Fix:** state real boundaries and replaced dependencies explicitly; reserve E2E for matching environments/evidence.

### Mistake 4 — JPA tests silently falling back to H2

H2-compatible mappings/queries may fail on production PostgreSQL. **Fix:** `@AutoConfigureTestDatabase(replace = NONE)` with a real Testcontainers datasource, verifying real migrations and engine.

### Mistake 5 — Mocking the very component under test

If the goal is `OrdersService` transactions yet `OrdersService` is mocked, tests can pass without using the transaction manager. **Fix:** keep the SUT and dependencies at the boundary under verification real; replace only out-of-scope parts.

### Mistake 6 — Picking too small a context and patching missing beans with dozens of `@Import`s

Such a selective context poorly represents real config while forcing you to manually reconstruct auto-configurations. **Fix:** consider full context or redesign tests into genuinely independent narrow goals.

### Mistake 7 — Using a rollback test to prove server commits

Test-managed transactions can roll everything back post-test, creating false evidence. **Fix:** test commit/rollback at the real boundary and query committed data from an appropriate connection/context.

### Mistake 8 — Lacking security test setup and disabling filters to fix 403

If security filters are the target, disabling them removes what needed testing. **Fix:** use authentication/CSRF fixtures and proper config imports; disable filters only when intentionally scoping to other mapping/validation rules.

### Mistake 9 — Using class-scoped static Testcontainers while contexts cache across classes

Cached contexts can keep pointing to a stopped container's datasource port. **Fix:** align container/context lifecycles rather than trying sleeps.

### Mistake 10 — CI running only unit tests despite having full-context ITs

Heavy tests may go undiscovered due to task/source-set or tag filters. **Fix:** configure Gradle `integrationTest` or Maven Failsafe, and verify XML reports show required test cases ran rather than skipped.

## 16. Practice: choosing contexts for six scenarios

**Context:** A Spring Boot order service has `OrdersController`, `OrdersService`, `OrderRepository` (PostgreSQL), `OutboxPublisher`, a Kafka consumer updating `order_projection`, and an HTTP inventory provider replaced by WireMock in tests.

### Case A — Controller rejects JSON missing a field

**Goal:** send `POST /api/orders` missing `quantity` and assert 400 with field error. Do not test the database.

**Suggestion:** `@WebMvcTest(OrdersController.class)` + MockMvc, mocking services outside MVC; keep validation/security per requirements. Do not start PostgreSQL just because the app has repositories.

### Case B — JPA query filters orders by customer

**Goal:** on real PostgreSQL, a repository query returns only orders belonging to the target customer; test data contains two customers.

**Suggestion:** `@DataJpaTest` + PostgreSQL Testcontainers + `replace = NONE`. Seed two customers, save/flush/clear, then query and assert. Note explicitly that the test does not prove the controller.

### Case C — Pricing policy and time

**Goal:** `PriceQuoteService` picks the right discount policy at a fixed point in time; no web/DB dependencies.

**Suggestion:** `@SpringJUnitConfig` with required beans and an injected fixed `Clock`. Assert outcomes without booting the entire application.

### Case D — API saves order and commits

**Goal:** real POST returns 201 and creates one order in PostgreSQL after the server responds.

**Suggestion:** `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` + Testcontainers PostgreSQL, committed fixtures, JDBC readback, cleanup by `requestId`. Do not put `@Transactional` on the test and rely on rollback.

### Case E — Filters, controller, service, repository across the application

**Goal:** check security/filters and service wiring with the database without requiring a real HTTP socket.

**Suggestion:** `@SpringBootTest(MOCK)` + `@AutoConfigureMockMvc`, using a real test datasource and matching auth/CSRF fixtures. Assert both response and DB if required.

### Case F — Kafka consumer updates projection

**Goal:** emit an event into real Kafka, Spring listener processes it, and writes to `order_projection` in PostgreSQL.

**Suggestion:** context containing listener, serializer/deserializer, real Kafka and PostgreSQL; full context or selective integration context if wiring is faithful. Use Testcontainers for broker/DB, listener readiness, and Awaitility asserting the projection—never just `verify` on a mock `KafkaTemplate`.

### Extension Questions

1. For each scenario, which beans must run **for real**? Which can be mocked/stubbed?
2. Moving from a slice to a full context, what new evidence appears and what costs increase?
3. Keeping MockMvc while changing `@WebMvcTest` to `@SpringBootTest`, does the HTTP socket limitation change?
4. When using PostgreSQL Testcontainers, how do you detect if a test silently fell back to embedded H2?
5. Which tests need to prove real transaction commit/rollback, and how must fixtures be cleaned?
6. In CI, how do you confirm all required integration tests genuinely executed rather than being skipped due to Docker or tags?

**Passing criteria:** context choices must flow from desired assertions, not annotation preference; every conclusion must state real vs. fake boundaries and how outcomes are observed.

## 17. Checklist before merging a Spring integration test

- [ ] Do the test name and assertions clarify which boundary must be proven?
- [ ] Was a slice, selective context, or full context chosen based on the objective?
- [ ] If `@WebMvcTest`, is it clear which services/repositories are mocked or unloaded?
- [ ] If `@DataJpaTest`, are the real database engine, migrations, and queries used?
- [ ] If selective context, are all needed beans/configs and evidence limits documented?
- [ ] If `@SpringBootTest(MOCK)` + MockMvc, does it avoid claiming a real HTTP socket was used?
- [ ] If real HTTP is needed, is `RANDOM_PORT` used with an HTTP client hitting the embedded server?
- [ ] Are external dependencies like PostgreSQL/Kafka/providers declared as real, mocked, or HTTP stub?
- [ ] Do assertions verify target outcomes on responses, DB, broker, or projections?
- [ ] Are JUnit transactions distinguished from service/server/consumer transactions?
- [ ] Are fixtures committed before another thread reads them, using unique IDs and scoped cleanup?
- [ ] Do JPA tests flush/clear when verifying DB queries rather than first-level cache?
- [ ] Do context caching and Testcontainers lifecycles avoid pointing to stopped endpoints?
- [ ] Is security/filter configuration retained when that boundary is in scope?
- [ ] Do tests run standalone, in the suite, and in CI via matching tags/tasks?
- [ ] Is JUnit XML inspected to confirm required tests were not skipped or filtered out?
- [ ] Are evidence limits, uncovered risks, and scope rationale recorded?
- [ ] When tests fail, can setup/context failures be distinguished from behavior assertion failures?

## 18. Self-Check Questions

**1. Is `@WebMvcTest` a plain-Java unit test?** Not quite. It uses a Spring MVC slice with real Spring components within its loaded scope, though it typically mocks services and starts neither the full app nor the DB.

**2. Is `@DataJpaTest` connected to PostgreSQL Testcontainers considered an integration test?** Yes, it checks JPA/repositories and real PostgreSQL within persistence scope; however, it does not prove HTTP/controllers or service workflows.

**3. Why is `@AutoConfigureTestDatabase(replace = NONE)` needed in the JPA example?** To prevent embedded-test-database replacement from changing the engine when the target is real PostgreSQL.

**4. Does `@SpringJUnitConfig` automatically load all Spring Boot auto-configuration?** No. It uses Spring TestContext per declared configuration; required beans and infrastructure must be imported or supplied explicitly.

**5. Does `@SpringBootTest(MOCK)` with MockMvc send requests over a real HTTP socket?** No. It runs MVC requests through in-JVM test infrastructure, even when using a full application context.

**6. Does `@SpringBootTest(RANDOM_PORT)` mean every external dependency like Kafka is real?** No. It starts the HTTP server and context; brokers/providers still depend on configuration and supplied Testcontainers/stubs.

**7. Why can `@DataJpaTest` default rollback produce false-green commit tests?** Because end-of-test rollback may come from the test-managed transaction, while the real use case has not been proven to commit/roll back at its own boundary.

**8. If a controller slice returns 403, should you disable all security filters?** Only if you intentionally exclude security from scope. If the test needs to protect security, provide matching authentication/CSRF fixtures and configuration.

**9. Why can two tests using the same full-context annotation still spin up two contexts?** Because cache keys also depend on classes, profiles, properties, overrides, and other context customizers.

**10. Does choosing a slice or full context solve Testcontainers stopping before the context cache stops using it?** No. Container and Spring context lifecycles must be designed consistently.

**11. Does using `@MockitoBean KafkaTemplate` in a full context and verifying `send` prove the broker received the event?** No. It proves only a mock call; a real broker and appropriate probe/outcome are required.

**12. What is the most important criterion for choosing a context type?** Which boundaries must actually operate so assertions can prove the target contract, at reasonable cost and diagnosability.

**Conclusion:** Choosing between a **test slice, selective context, or full Spring Boot context** is a decision about **evidence scope**, not merely test speed. Use slices when verifying one layer, selective contexts when targeting a specific bean cluster, and full contexts when multi-layer wiring is required; pick `MOCK` or `RANDOM_PORT` based on real HTTP needs. Pair these properly with PostgreSQL/Kafka Testcontainers, transaction boundaries, fixtures, and CI verification so every test answers accurately what it was designed to prove—no less, and never beyond its real scope.
