# Dependencies Replaced in Slices and What Remains Untested

> **Chapter:** Spring Boot and Test Slices  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Scope:** Designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create a stable test suite in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Explain where a **test slice** cuts the Spring application context and why a passing slice test does not mean the entire system integrates properly.
2. Identify which beans, adapters, HTTP servers, datasources, and external dependencies are **real**, **excluded from context**, **auto-replaced by the framework**, or **supplied by the test as mocks/stubs**.
3. Design tests with `@WebMvcTest`, `@DataJpaTest`, `@JsonTest`, and `@RestClientTest`, and distinguish the evidence each type can provide.
4. Use `@MockitoBean` in supported Spring Framework versions (or `@MockBean` in older Spring Boot projects) without mistaking mock interactions for real persistence/transactions.
5. Know when to expand to `@SpringBootTest` combined with `MockMvc`, `RANDOM_PORT`, Testcontainers, HTTP stubs, or Kafka to verify real execution paths.
6. Build a **verified vs. remaining-risk matrix** and choose compensating integration tests deliberately.
7. Diagnose false-green tests caused by missing filters, altered contexts, H2 replacing PostgreSQL, mistaken transaction-rollback assumptions, or unactivated messaging.

## 1. Test slices are a way of choosing a verification boundary

Spring Boot provides several **slice** testing annotations. Rather than starting the whole application, they configure only a **context slice** suited to the layer under test: MVC controllers, JPA persistence, JSON serialization, or HTTP client adapters.

The payoff is fast startup, fewer hard-to-control dependencies, and focused failure messages. In return, components **outside the slice are absent or replaced by test doubles**, so a PASS result must be interpreted strictly within that scope.

Consider an order-creation flow:

```mermaid
flowchart LR
    HTTP["HTTP client"] --> MVC["Spring MVC controller"]
    MVC --> SVC["OrderService"]
    SVC --> INV["Inventory HTTP client"]
    SVC --> REPO["OrderRepository"]
    REPO --> DB[("PostgreSQL")]
    SVC --> OUT["Outbox publisher"]
    OUT --> K[("Kafka")]
```

A `@WebMvcTest(OrderController.class)` can verify the path:

```text
MockMvc → Spring MVC mapping / converters / validation / controller
                                               |
                                        OrderService mock
```

Yet it **does not** automatically verify the path:

```text
Real OrderService → JPA transaction → PostgreSQL → outbox → Kafka
```

Therefore, describe it as **“verified request mapping, validation, and HTTP response when the service returns X”**, rather than writing **“verified order placement is saved and events are emitted successfully”** when the service is merely mocked.

### Slices, integration tests, and end-to-end tests have no rigid absolute dividers

A slice test can still be a **narrow-scope integration test**: it integrates Spring MVC routing, argument resolvers, exception handling, JSON converters, and the real controller. A `@DataJpaTest` using PostgreSQL Testcontainers integrates JPA mappings, repositories, the transaction manager, and a real DB. Yet **using a Spring context** or **using Testcontainers** does not automatically prove the entire API → DB → messaging chain.

What makes a label most useful is **which boundaries actually ran and what the oracle observes**.

## 2. Four dependency states that must be classified clearly

“Replaced dependency” can mean several distinct things:

| State | Typical mechanism | When the test PASSES, what does it prove? | What does it NOT prove? |
|---|---|---|---|
| **Real bean loaded** | Controller, Jackson, JPA repository, transaction manager | Interaction among real beans inside that scope | That out-of-context beans still work properly |
| **Bean not loaded** | Slice excludes services, schedulers, Kafka listeners, or out-of-scope auto-config | Loaded slice runs without needing external beans | That excluded beans have no config/runtime bugs |
| **Bean replaced by test mock** | `@MockitoBean`/`@MockBean` | Caller passes right arguments and reacts properly to **programmed mock behavior** | Real bean implementation, SQL, HTTP provider, side effects |
| **Infrastructure replaced implicitly or via test config** | Embedded datasource in `@DataJpaTest`, fake clock, in-memory broker | Behavior against the dependency **actually used in the test** | Full compatibility with production dependencies |
| **Standalone protocol stub** | WireMock, `MockRestServiceServer`, contract server | Client builds requests / reads responses matching the stub | That the real external provider behaves identically |

**Not every test slice automatically creates mocks for missing beans.** For example, `@WebMvcTest` usually does not load business `@Service` beans; if a controller constructor-injects a service, the test must supply an appropriate bean/mock or context startup fails.

**Not every test slice automatically replaces the database.** `@DataJpaTest` typically auto-configures a test datasource per present configuration and dependencies; when using PostgreSQL Testcontainers, ensure no embedded database silently replaces the declared datasource.

### Diagram for interpreting evidence

```mermaid
flowchart TD
    T["Test passes"] --> B{"Boundary under test?"}
    B -->|"Web MVC slice"| W["Routes, validation, converters, controller"]
    B -->|"JPA slice + real PG"| J["Mappings, queries, constraints, DB transaction"]
    B -->|"JSON slice"| JS["Serialization/deserialization per config"]
    B -->|"Rest client slice"| RC["Request builder / client mapping against stub"]
    B -->|"Full context HTTP + DB"| F["Requests traverse real API/service/DB"]
    W --> R["Out-of-slice adapters/mocks still carry risk"]
    J --> R
    JS --> R
    RC --> R
    F --> P["Messaging/external providers still require checking real vs. double"]
```

## 3. Matrix of common Spring Boot test slices

| Annotation / run mode | Focused configuration | Dependencies commonly excluded or replaced | Core evidence | Missing evidence |
|---|---|---|---|---|
| `@WebMvcTest` | MVC controllers, web MVC infrastructure, serializers, validation, filters brought into context | Services/repositories usually unscanned; services may be mocked | Routing, status, validation, headers, response JSON, exception mapping | Service algorithms, real transactions, DB/HTTP/Kafka |
| `@WebFluxTest` | WebFlux controllers/functional web layer per config | Downstream services/repositories may be mocked | Reactive routes, bodies, validation/error mapping | Real broker/DB, network server if client binds only to context |
| `@DataJpaTest` | Entities, Spring Data JPA repositories, JPA/transaction infrastructure | MVC/controllers/services out of scope; DB may be replaced with embedded | Entity mappings, repository queries, constraints on chosen DB | HTTP mapping, service orchestration, Kafka; production DB if using H2 |
| `@JdbcTest` | JDBC infrastructure/`JdbcTemplate` | Non-JDBC layers; test DB may be embedded | SQL/JDBC conversion and DB operations | ORM mappings, APIs, messaging |
| `@JsonTest` | JSON mapper and serialization infrastructure | Controllers/services/DB unneeded | JSON shape, (de)serialization, custom serializers/modules | HTTP status, controller advice, DB |
| `@RestClientTest` | HTTP client beans/JSON/mocking REST server per version and config | Remote provider replaced by mock HTTP server; app server/DB usually unloaded | Client request headers/body/URL, response handling | Real networking, TLS/DNS, provider business semantics |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Broader application, HTTP via in-process MockMvc | Beans can still be mocked; opens no real port under `MOCK` web environment | Controller → service → repository **if all are real beans** | TCP/server binding, any dependency still mocked |
| `@SpringBootTest(RANDOM_PORT)` | Fuller context, embedded web server on dynamic port | Can still mock beans, use H2, or stub external services | HTTP over sockets, wired real beans | Anything still mocked, stubbed, disabled, or excluded |

An annotation is **not a complete contract of loaded beans**: auto-configuration, explicit imports, test security configs, filter definitions, and Spring Boot version behavior can vary. When in doubt, inspect the actual application context and confirm the beans responsible at the boundary under test are present.

### Choosing a slice by test question

| Question | Appropriate starting point |
|---|---|
| “Does `POST /orders` missing `quantity` return a JSON 400 matching the contract?” | `@WebMvcTest` with appropriate validation and controller advice |
| “Does our custom Jackson serializer format fields in `snake_case`?” | `@JsonTest` |
| “Does the repository query finding orders by status and date work on PostgreSQL?” | `@DataJpaTest` + Testcontainers PostgreSQL |
| “Does the Inventory client send the right `Authorization` header and handle HTTP 503?” | `@RestClientTest` + mock HTTP server or HTTP stub depending on scope |
| “Does `POST /orders` actually write order/outbox in one transaction?” | `@SpringBootTest` + real PostgreSQL + entry point request |
| “Does creating an order lead to the Kafka consumer updating the projection?” | Integration test with real Kafka broker, producer/consumer, and eventual outcome checks |

## 4. `@WebMvcTest`: real controller, mock service

Suppose a controller accepts JSON to create an order, calls `OrderService`, and returns HTTP `201 Created`. The test focuses on mapping, validation, and JSON responses, so it supplies a mock `OrderService`.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.util.UUID;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(OrderController.class)
class OrderControllerWebSliceTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @MockitoBean OrderService orderService;

    @Test
    void postValidOrderReturns201AndJsonId() throws Exception {
        UUID id = UUID.randomUUID();
        when(orderService.create(any(CreateOrderRequest.class)))
            .thenReturn(new CreateOrderResult(id));

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"req-001","sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.orderId").value(id.toString()));

        verify(orderService).create(any(CreateOrderRequest.class));
    }
}
```

**Example preconditions:** the application is assumed to have `OrderController`, `OrderService`, `CreateOrderRequest`, `CreateOrderResult`, and a mapping contract matching the test. The snippet uses `@MockitoBean` from **Spring Framework 6.2+** (commonly paired with Spring Boot 3.4+); older Spring Boot projects may need `org.springframework.boot.test.mock.mockito.MockBean`. Do not mix imports from different versions arbitrarily. Building requires JUnit Jupiter, Spring Boot Test, Mockito, Jackson, and MockMvc dependencies.

If security requires authentication or CSRF, the create-order request may return `401`/`403` instead of `201`. Tests must configure principals/CSRF **per contract** or create dedicated tests verifying security. Do not disable filters by default just to make happy paths pass.

### What this test verifies

- `/orders` maps to the intended controller method.
- The JSON body parses into the request object and reaches the mock service.
- The controller turns the mock result into the expected status, headers/content-type, and JSON response.
- Any MVC converters, validation, exception handlers, and security **actually present in the slice** execute.

### What this test does NOT verify

- Whether `OrderService.create(...)` checks inventory, idempotency, or transactions properly.
- Whether JPA queries and constraints match real PostgreSQL.
- Whether order/outbox commit atomically.
- Whether the HTTP client adapter calls the real Inventory API or a socket stub.
- Whether Kafka events serialize, publish, consume, or retry properly.

`verify(orderService).create(any())` only proves a call **to the mock**, not that data was persisted. When you need to verify exact argument mapping, use `ArgumentCaptor` or `argThat` with clear predicates; avoid `any()` for the entire request payload when field transfer itself is what you intend to verify.

## 5. Validation, security, and advice in a web slice

A good web slice does more than test `201` on the happy path. It must exercise all web layers you intend to include within the boundary.

### Testing input errors

Suppose the DTO requires `quantity >= 1`:

```java
@Test
void negativeQuantityIsRejectedBeforeCallingService() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"requestId":"req-invalid","sku":"BOOK-001","quantity":-1}
                """))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(orderService);
}
```

**Valid only when validation is active** (e.g., the controller uses `@Valid` and the DTO declares constraints). If the test fails because validation did not run, do not fix it by programming the mock service to throw an exception: doing so stops the test from proving the controller rejected the request before reaching the service.

### Controller advice

If the application has a `@RestControllerAdvice` mapping `OrderNotFoundException` to JSON `404`, ensure that advice **is inside the test context** (e.g., selected by component filters or imported appropriately), then test the error contract body. Do not assume all production advice/cross-cutting aspects are present in every `@WebMvcTest`.

### Security filter chain

`MockMvc` can pass through the Spring Security filter chain when security is configured in the slice. Running `@AutoConfigureMockMvc(addFilters = false)` or disabling security auto-configuration for a test may make sense for a very narrow check, yet **you cannot use those results as proof that authorization/CSRF work properly**.

If a JWT filter, request-id filter, or tenant-routing filter is excluded, the corresponding risks remain untested. Separate a web-security test or expand the context when verifying filters and controllers working together.

## 6. Mocks, stubs, fakes, and real adapters: replace only what needs replacing

| Replacement approach | Example | Appropriate when | Risk if over-interpreted |
|---|---|---|---|
| **Mockito mock** | `@MockitoBean OrderService` | Want to test caller and response mapping independently of service logic | Test runs only the scenario fabricated by `when(...).thenReturn(...)` |
| **Mockito spy** | `@MockitoSpyBean` on a bean via supported mechanism | Need to observe a real bean while altering one part | Partial stubbing can mask behavior and complicate setup |
| **In-memory fake** | Repository backed by a `Map` | Algorithm/domain tests independent of DB | Lacks SQL constraints, isolation, transactions |
| **HTTP stub** | WireMock Inventory | Want the client to send real HTTP while controlling provider responses | Does not prove the real external provider honors the contract |
| **Mock HTTP client test support** | `MockRestServiceServer` | Picking responses and inspecting HTTP client requests inside JVM | Does not test real TCP/TLS/DNS |
| **Testcontainers real dependency** | PostgreSQL/Kafka/Redis containers | Want real protocols, SQL, transactions, or broker semantics | Does not automatically verify external systems or end-to-end contracts |
| **Live sandbox** | Staging provider via test account | Checking contracts against a real provider | Flaky due to environment, quotas, data, and side effects |

**Rule:** test doubles belong at boundaries **outside what you want to prove**. If testing JPA transactions, **do not mock the repository**. If testing controller JSON mapping, mocking the service can be completely reasonable.

However, **the closer a mock matches hardcoded expectations, the easier the test passes**. Add compatibility verification between mock/stub assumptions and real implementations (contract tests, integration tests, or provider checks) according to system risk.

## 7. `@JsonTest`: verifying JSON schema, not HTTP

The JSON slice is useful when contracts involve field names differing from Java properties, date/time formats, enums, polymorphic types, custom modules, or null-omission rules.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.json.JsonTest;
import org.springframework.boot.test.json.JacksonTester;

import static org.assertj.core.api.Assertions.assertThat;

@JsonTest
class OrderCreatedJsonTest {
    @Autowired JacksonTester<OrderCreatedEvent> json;

    @Test
    void writesOrderIdAndSchemaVersion() throws Exception {
        OrderCreatedEvent event = new OrderCreatedEvent(
            "event-001", "order-001", 2);

        assertThat(json.write(event))
            .extractingJsonPathStringValue("$.orderId")
            .isEqualTo("order-001");
        assertThat(json.write(event))
            .extractingJsonPathNumberValue("$.schemaVersion")
            .isEqualTo(2);
    }
}
```

**Example preconditions:** `OrderCreatedEvent` is a hypothetical DTO with a matching schema and serializer; the test uses `JacksonTester` from Spring Boot test utilities and Jackson. You can add `assertThat(json.write(event)).isEqualToJson("...")` to match a concrete wire-contract payload.

### Verified

Serialization/deserialization through the JSON mapper configured in the slice, including loaded modules. If the object carries a `schemaVersion` field, JSON shape and values can be checked.

### Not yet verified

- Whether controllers or Kafka producers **actually use the same mapper/modules** under full context.
- HTTP status, `Content-Type`, headers, exception handling.
- Schema registry, broker serialization, Kafka headers, consumer deserialization, and compatibility with older versions.
- DB transactions and side effects.

When testing event compatibility, keep v1/v2 payloads independent. A `@JsonTest` roundtrip of Java object v2 → JSON → Java object v2 does not prove the consumer accepts a **raw v1 payload**.

## 8. `@DataJpaTest`: real repository, but which database?

`@DataJpaTest` selects JPA entities, Spring Data repositories, JPA/Hibernate, and transaction infrastructure without loading all controllers/services like a typical `@SpringBootTest`. Some projects have an embedded DB on the test classpath; test datasource auto-configuration may **replace the DataSource with H2/HSQL/Derby** depending on configuration rules.

If production uses PostgreSQL, a JPA test passing on H2 **does not guarantee**:

- Compatibility of `jsonb`, `uuid`, array, or enum column mappings.
- That native SQL queries, dialects, `ON CONFLICT`, `RETURNING`, CTEs, and functions work.
- Unique constraints, indexes, foreign keys, and check constraints match production.
- Isolation, locking, and rollback semantics reflect PostgreSQL.
- Flyway/Liquibase migrations and schemas actually execute on the target DB.

### Choosing a real database with Testcontainers

This example uses a PostgreSQL container and configures the test not to let an embedded DB replace the datasource.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
@Testcontainers
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
class OrderRepositoryPostgresSliceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDb(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository repository;

    @Test
    void savesAndFindsOrderThroughJpa() {
        String requestId = "it-" + UUID.randomUUID();
        OrderEntity entity = OrderEntity.newOrder(
            requestId, "BOOK-001", 2);

        repository.saveAndFlush(entity);

        OrderEntity loaded = repository.findByRequestId(requestId)
            .orElseThrow();
        assertThat(loaded.getQuantity()).isEqualTo(2);
        assertThat(loaded.getRequestId()).isEqualTo(requestId);
    }
}
```

**Preconditions:** `OrderEntity` and `OrderRepository` are hypothetical project code; the repository must expose `findByRequestId`, and the matching schema/migrations/sequences must be loaded in the JPA slice. Requires JUnit, Spring Data JPA, PostgreSQL JDBC, Testcontainers, and AssertJ. Spring Boot runs migrations automatically only per the chosen auto-configuration; verify migrations actually ran rather than guessing.

### Evidence this test has

- The real repository operates through JPA/Hibernate.
- `saveAndFlush` forces pending SQL in the persistence context to the DB; the test reads back through the repository.
- The PostgreSQL container ensures SQL/dialect/constraints match the chosen engine.
- The test is not a mock repository or fake collection.

### What remains unproven

- That the controller converts JSON requests into domain objects properly.
- That `OrderService` invokes the repository, enforces business rules, and uses proper isolation/propagation.
- That an HTTP transaction from a server thread commits and becomes visible after the request.
- Kafka producer/consumer or real HTTP adapter calls to Inventory.

**Important about transactions:** `@DataJpaTest` typically runs each test in a test-managed transaction and **rolls back after the test**. Thus `saveAndFlush()` is not synonymous with `commit()`; a slice test can verify generated SQL and constraints checked on flush, yet may miss checks at the **commit boundary**. Some constraints can be deferred until commit; testing commits requires explicit transaction boundaries or appropriate integration tests.

### Is Spring Boot `@ServiceConnection` a default replacement?

In Spring Boot versions supporting Testcontainers integration (such as Boot 3.1+), `@ServiceConnection` can supply connection details from a container without manually declaring `@DynamicPropertySource`. However, it **does not turn a JPA slice into a full application test**, nor guarantee test-database replacement behaves as intended if other configuration interferes. When using it, check dependency modules, Boot version specifics, and container lifecycles. `@DynamicPropertySource` above explicitly shows where the URL is wired, making PostgreSQL's dynamic port easy to see.

## 9. `@RestClientTest`: real HTTP client talking to a mock server

`@RestClientTest` targets the client adapter layer. If the application uses `RestTemplate` or `RestClient` in a framework-supported way, Spring Boot can configure `MockRestServiceServer` to **intercept client requests and return programmed responses inside the JVM**.

Hypothetical Inventory client calling `GET /api/inventory/{sku}` on a provider:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

@RestClientTest(InventoryClient.class)
class InventoryClientSliceTest {

    @Autowired InventoryClient client;
    @Autowired MockRestServiceServer server;

    @Test
    void parsesInventoryAvailability() {
        server.expect(requestTo(
                "https://inventory.example.test/api/inventory/BOOK-001"))
            .andExpect(method(HttpMethod.GET))
            .andRespond(withSuccess(
                "{\"available\":true}", MediaType.APPLICATION_JSON));

        boolean available = client.isAvailable("BOOK-001");
        assertThat(available).isTrue();
        server.verify();
    }
}
```

**Example preconditions:** `InventoryClient` must be a bean created by the test slice, using an HTTP client compatible with `MockRestServiceServer`, with the assumed base URL and API. If the client is constructed via a custom factory bypassing auto-configured builders/instrumentation, the mock server may **fail to intercept requests**. Check your Spring Boot version's dependencies and HTTP client API.

### Verified

The adapter constructs the expected method/URL per config, decodes JSON properly, and returns the expected result when the dependency returns `200`. You can add tests for `404`, `429`, `503`, malformed JSON, headers, and exception mapping.

### Not verified

- DNS/networking, TLS handshakes, proxies, and real HTTP servers.
- Whether the real Inventory provider actually returns that response/contract.
- Whether `OrderService` invokes the adapter at the right moment in a transaction.
- Retries, timeouts, circuit breakers, and idempotency beyond what was **actually triggered and observed** inside the slice.

When you want HTTP requests to cross a real socket while still controlling provider responses, use WireMock or an HTTP stub actually listening on a **dynamic port**, and point the client at that endpoint. That widens the boundary to the network stack, though the **real provider** remains unproven.

## 10. `@WebFluxTest`, `@JdbcTest`, and custom slices

### Reactive web slice

`@WebFluxTest` focuses on WebFlux controllers and reactive web infrastructure. `WebTestClient` can bind to the application context **without crossing a real network socket**. Consequently:

- You can test routing, validation, response bodies, and reactive error mapping in the web layer.
- A `Mono`/`Flux` returned by a mock service does not prove reactive DB drivers, Redis, Kafka, transactions, or real backpressure.
- To verify requests over TCP/Netty and real downstream dependencies, use an appropriate Spring Boot integration config (e.g., `RANDOM_PORT` and real runtime) with unmocked adapters.
- When testing timeouts/cancellation/backpressure, put real data and schedulers under the conditions to verify; a trivial `StepVerifier` over `Flux.just(...)` does not prove network flow.

### JDBC slice

`@JdbcTest` usually fits testing `JdbcTemplate`, SQL, and JDBC mappings. It does not prove JPA entity mappings or controller/service orchestration. As with JPA, verify whether the DB used is embedded or real PostgreSQL; to evaluate PostgreSQL-specific SQL or transaction semantics, use Testcontainers PostgreSQL.

### Custom slices via `@Import` risk widening the boundary

If `@WebMvcTest` fails due to a missing service, a common reaction is `@Import`ing all service/repository configuration so “the context starts.” Yet when services drag in datasources, Kafka producers, scheduling, and HTTP clients, the test can become a **near-full context with messy lifecycles**.

That is not inherently wrong if intentional, but you must update the boundary description and manage real infrastructure. If the goal is solely the MVC contract, supplying a mock service or a narrowly scoped collaborator is cleaner.

## 11. Full context does not mean every dependency is real

`@SpringBootTest` requests initializing a broader application context than a slice. Nevertheless, a full-context test can still degenerate into a **test of mock orchestration** if all collaborators at critical boundaries are replaced.

| Configuration | Actual execution path | Missing evidence |
|---|---|---|
| Default `@SpringBootTest`, MockMvc if auto-configured | Runs web layer/beans in JVM without HTTP sockets | Network/TCP port and any mocked beans |
| `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` | HTTP through real server from test client | DB if DataSource is H2/mock; Inventory/Kafka if stubbed |
| `@SpringBootTest(RANDOM_PORT)` + `@MockitoBean OrderService` | Real HTTP to controller, then mock service | Business logic, DB transactions, outbox |
| `@SpringBootTest(RANDOM_PORT)` + PostgreSQL Testcontainers | Real HTTP, service, and DB **if unmocked** | External providers, broker/consumer if not participating |
| HTTP + PostgreSQL + Kafka Testcontainers | Can test API → DB → producer → broker → consumer | Live external providers and replaced parts, production traffic/timeouts |

### Test using `MockMvc` in a full context

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiFullContextMockMvcIT {
    @Autowired MockMvc mvc;

    @Test
    void orderApiUsesRealService() throws Exception {
        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-example","sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated());
    }
}
```

The example needs corresponding imports and matching fixtures/DB/Inventory setup. Even with a full context and real service, `MockMvc` is not an HTTP request over a socket. Moreover, a single `201` assertion is not enough to prove order/outbox were written properly; proving persistence requires querying the DB by request ID.

### Test over socket and real DB

```mermaid
flowchart LR
  TEST["JUnit TestRestTemplate"] -->|"HTTP to RANDOM_PORT"| API["Spring Boot HTTP server"]
  API --> SERVICE["Real OrderService"]
  SERVICE --> REPO["Real OrderRepository"]
  REPO --> DB[("PostgreSQL Testcontainers")]
  SERVICE --> OUT[("Outbox table")]
  SERVICE -.->|"may be stubbed"| INV["Inventory provider"]
```

In this configuration, a **stubbed Inventory remains an unproven boundary with the real provider**, yet the API → DB portion can be verified by final behavior and SQL. Explicitly stating a stubbed dependency does not diminish a test's value; it makes conclusions accurate and guides choosing the next compensating test.

## 12. Example integration test compensating web slices with HTTP + PostgreSQL

Suppose `OrderControllerWebSliceTest` already verified HTTP response mapping with a mock `OrderService`. To prove the real write path, add a test using PostgreSQL Testcontainers.

```java
import com.fasterxml.jackson.databind.JsonNode;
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

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDb(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate client;
    @Autowired JdbcTemplate jdbc;

    @Test
    void postOrderCommitsOrderAndOutbox() {
        String requestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "requestId", requestId,
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            client.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();

        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND request_id = ?",
            Long.class, orderId, requestId);
        Long outboxCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, orderId, "OrderCreated");

        assertThat(orderCount).isEqualTo(1L);
        assertThat(outboxCount).isEqualTo(1L);
    }
}
```

**Explicit assumptions:** the project must have `POST /orders`, JSON request/response matching the example, migrations creating `orders` and `outbox_events`, real service/repository, valid SKU fixtures, and configured Inventory dependency. This test has not been compiled or run in a concrete repository; it illustrates architecture and oracles. Requires JUnit 5, Spring Boot Test/JDBC, AssertJ, and PostgreSQL Testcontainers dependencies.

### Differences in evidence

| Test | Controller | Service | Repository | PostgreSQL | HTTP socket | Kafka |
|---|---|---|---|---|---|---|
| `OrderControllerWebSliceTest` | Real | **Mock** | Absent | Absent | No | Absent |
| `OrderRepositoryPostgresSliceIT` | Absent | Absent | Real | Real | No | Absent |
| `OrderApiPostgresIT` | Real | Real if unmocked | Real | Real | Yes | Unconfirmed |

Each test has distinct value. Passing **two separate slices** does not prove the controller calls the real production service/repository or honors transaction boundaries; the **full-context integration** test is the layer of evidence bridging those two boundaries.

### Adding failure paths if testing atomicity

A happy-path test finding **one order + one outbox row** only proves both rows exist after a successful request. To verify **rollback**, induce a failure inside the same DB transaction while writing the outbox (e.g., a controlled constraint violation), and assert **neither an order nor an outbox row committed** for that request ID. Do not cause a **post-commit** Kafka publish error and expect it to roll back already-committed DB rows.

## 13. Measuring residual risk left after each slice

In a real feature, several slice tests can all PASS while the system still breaks at the seams between them. That is not because slice tests are “useless,” but because **each test answers one narrow question**.

Suppose requirement `REQ-ORDER-01` states: “A valid order request returns `201`, creates one order and one outbox event; the consumer eventually creates one notification, without duplicates when the event is redelivered.”

| Evidence | Existing test | What is known | Unverified residual risk |
|---|---|---|---|
| Request JSON binds properly | `@WebMvcTest` | Controller receives fields and returns response | Real service handling/transactions |
| Entity mappings and queries work | `@DataJpaTest` on PostgreSQL | ORM works with real schema | Controller/service orchestration |
| Inventory adapter parses `200`/`503` | `@RestClientTest` | Client logic against simulated responses | Real provider, network, operational timeouts |
| Outbox event JSON serializes properly | `@JsonTest` | Jackson mapping of payload | Producer sending and consumer receiving real schema |
| HTTP → real `orders`/outbox | `@SpringBootTest(RANDOM_PORT)` + PostgreSQL | API/service/DB commit on real path | Kafka publishing/consumer and external providers |
| Kafka → real notification | Spring + Kafka Testcontainers + repository | Broker/consumer/deserializer and side effects | HTTP → outbox → Kafka if consumer tested only with crafted event |
| HTTP → outbox → broker → consumer | Full integration scenario | Chained interaction observed in test environment | External provider contract, load, HA, unsimulated failure modes |

### Easily missed gap: both sides tested, yet the wire between them untested

For example:

- The web slice has `@MockitoBean OrderService` and `verify(service).create(any())`.
- The JPA slice proves `OrderRepository.saveAndFlush()` works.

**Gap:** the service implementation could call the wrong repository method, omit `@Transactional`, skip the outbox, or map DTOs inconsistently between layers. Neither test forces the **real controller to invoke the real service and write to the real DB**.

Hence a full-path integration test can be essential even when both slices are green. Conversely, there is no need to duplicate the entire web-slice validation table across full-context tests if those risks are already well covered at the web layer.

### From test cases to verifiable statements

| Claim | Accuracy |
|---|---|
| “Web slice PASSES, so the ordering feature works.” | **Too broad**: service, DB, and messaging never ran |
| “Web slice PASSES when mock service returns an ID, controller returns `201` and JSON ID.” | **Properly scoped** |
| “JPA slice on PostgreSQL PASSES, so API transactions roll back properly.” | **Insufficient**: API/server transactions never ran |
| “HTTP IT creates order and outbox; post-request DB query finds both.” | **Accurate for the happy path** |
| “Kafka IT processes v2 event properly; consumer creates one notification per event ID.” | **Accurate if real consumer ran and side effect was read** |
| “All production environments are guaranteed bug-free.” | **Cannot be inferred** from any finite test suite |

## 14. TestContext caching, overrides, and production-unlike contexts

Spring TestContext caches `ApplicationContext` instances to avoid restarting repeatedly. This cuts CI time, yet must be understood when slice or full-context tests use bean overrides and dynamic endpoints.

### Mock beans can alter the cached context

If one class declares `@MockitoBean OrderService` and another does not, the two tests do not share the same bean definitions/overrides. Spring may compute different context cache keys per configuration. Never assume “both tests use `@WebMvcTest`, so they definitely share one context.”

Conversely, if a context is reused and a collaborator holds shared mutable state, tests can interfere with each other. Avoid unreset static state, order-dependent fixtures, or resetting an HTTP stub while another test uses it.

### Overriding a bean by exact name and type

When multiple `InventoryClient` implementations exist, specifying only the type without identifying the target bean can cause confusion or setup errors. Depending on Spring version and bean-override mechanisms, use explicit qualifiers/bean names. Mechanisms such as `@MockitoBean(enforceOverride = true)` in supporting versions require **the real bean to exist to be replaced**, avoiding accidentally creating a new mock instead of overriding the intended collaborator.

The goal is not “being able to mock everything,” but making the test's dependency diagram **match intent**.

### Dynamic endpoints and container lifecycles

`@DynamicPropertySource` is commonly used to pass `getJdbcUrl()` from PostgreSQL Testcontainers and URLs from HTTP stubs. When contexts are cached, a resolved URL may still point to a container **stopped** in a prior class; tests pass standalone yet the suite fails with `Connection refused`.

The fix is aligning container lifecycles with context/suite lifecycles, or intentionally invalidating contexts. `@DirtiesContext` marks a context not to be reused when necessary, yet overusing it slows tests down. Never pair a class-scoped `static @Container` with a cached context that keeps using the stopped dependency.

### Beans never created in a slice can still fail in full context

A controller slice does not load Kafka listeners, schedulers, workflow configuration, or datasource migrations; therefore it cannot detect:

- Misconfigured `@KafkaListener`, serializers, or consumer groups.
- Missing environment variables for an external adapter.
- Circular dependencies in the bean graph outside the MVC slice.
- Flyway migrations failing on real PostgreSQL.
- AOP/transaction proxies that only engage when beans are invoked by external callers.

At minimum, maintain a context smoke test or full-path integration test at an appropriate scope to catch startup/wiring failures outside slices.

## 15. Transactions, fixtures, and false-green conclusions

### JPA slices usually roll back; real HTTP requests usually commit

`@DataJpaTest` typically has a test-managed transaction rolling back after each method. That is a convenient isolation mechanism when verifying mappings/queries. With `@SpringBootTest(RANDOM_PORT)`, however, HTTP requests arrive on a server thread separate from the test caller, opening their own transaction and **committing before returning the response**.

`@Transactional` on the JUnit method does not roll back server-committed changes. Therefore:

- Use distinct `requestId`/`eventId` values per scenario.
- Seed isolated fixtures or tear down containers/schemas per lifecycle.
- Clean up by scenario keys on shared DBs; avoid truncating entire tables across parallel tests.
- When verifying commit/rollback, query from an independent transaction/connection after the action completes.

### JPA first-level cache can mask database state

Suppose `repository.findById(id)` places an entity into the persistence context, and then another transaction modifies the row. Reading the same entity via the repository in the old context may return the cached object. Receiving identical data **does not prove `REPEATABLE READ`**.

To test isolation, use two independent transactions against real PostgreSQL, set explicit isolation, coordinate read/commit schedules, and use a SQL oracle. When testing JPA mappings, use `flush()`/`clear()` appropriately so assertions query the database rather than reading an already-cached entity.

### A mock repository can also accidentally hide logic bugs

Example:

```java
when(orderRepository.save(any(OrderEntity.class)))
    .thenAnswer(call -> call.getArgument(0));
```

The mock hands back the exact object passed in even if the entity lacks required columns, violates a foreign key, or duplicates a unique request ID. Unit tests may PASS, yet you cannot conclude persistence is valid. `@DataJpaTest` against real PostgreSQL and real migrations catches many bugs mocks cannot faithfully emulate.

### Bad fixtures are a failure cause, not a reason to drop boundaries

If a full-path IT fails because the Inventory provider is unavailable, replace the external provider with a **contract-accurate HTTP stub** to keep real HTTP → service → PostgreSQL intact. Do not mock `OrderService` or the repository just to “ease the pain” if those very parts are the target.

Note explicitly: tests with an Inventory stub **do not prove real Inventory compatibility**. A separate consumer/provider contract test or sandbox integration test should address that risk.

## 16. Troubleshooting table and spotting replaced parts

| Symptom | Possible cause | Investigation step |
|---|---|---|
| `@WebMvcTest` startup fails missing `OrderService` | Service is not scanned into the slice | Supply a mock or intentionally import the collaborator |
| Web slice `201` passes yet production API returns `500` | Service/repository/DB never executed | Add an HTTP + service + DB integration test |
| Invalid request test returns `403` instead of `400` | Security filter/CSRF ran before validation | Configure auth/CSRF per contract, test security separately |
| Web slice returns `400` as expected yet full context does not | Advice/filters/validators differ between contexts | Compare auto-configurations and explicit imports |
| JPA slice passes on H2, fails on PostgreSQL | Dialect/schema/constraint differences | Run JPA slice with PostgreSQL Testcontainers |
| JPA `saveAndFlush` passes, error occurs at commit | Deferred constraints or commit hooks | Test real transaction commits at an appropriate boundary |
| Rest client test passes, production times out | Stub does not test DNS/TLS/networking/provider | Test HTTP sockets/sandbox with controlled timeouts |
| JSON test passes, Kafka consumer fails deserializing | Wire format/schema/headers/mapper differ | Publish raw payload via Kafka Testcontainers to real listener |
| Full-context `@SpringBootTest` passes yet DB has no data | Repository or service is still mocked; asserted only response | Inspect bean replacements; query PostgreSQL by request ID |
| Full-context class 1 passes, class 2 gets `Connection refused` | Container stopped while Spring context cached endpoint | Align container/context lifecycles |
| Passes standalone, fails in parallel suite | Shared static fixtures, consumer groups, ports, or cleanup | Namespace and scope ownership per scenario |
| HTTP IT has `@Transactional` yet rows remain in DB | Server thread committed independently | Clean up by key or isolated DB; do not rely on test rollback |

### Quick checklist to audit a newly inherited test

For any test class, answer:

1. **Which annotation boots the context?** `@WebMvcTest`, `@DataJpaTest`, or `@SpringBootTest`?
2. **Which beans are mocks/spies/fakes?** List exact types/qualifiers.
3. **Which dependencies are completely absent?** Kafka listeners, DB, adapters, schedulers?
4. **What is the database really?** H2, PostgreSQL Testcontainers, or an external DB?
5. **Does HTTP traverse a network socket?** `MockMvc` or `TestRestTemplate`?
6. **What do assertions rely on?** Mock invocations, JSON, post-commit SQL, or Kafka consumer side effects?
7. **Which failure modes outside the slice could this test fail to catch?**

After auditing, narrow overly broad claims into accurate descriptions, then design the **smallest set of additional tests that closes the highest-risk gaps**.

## 17. Choosing compensating integration tests by risk instead of testing everything twice

Do not turn every web-slice test into `@SpringBootTest` just to feel “more thorough.” That usually creates slow context startups, repetitive fixture setup, and sluggish CI suites that may still miss brokers/providers.

Layer by **verification goal**:

```mermaid
flowchart TD
    R["Business requirements / contracts"] --> S["Slice tests: fast, focused feedback"]
    R --> B["Boundary integration tests: connect real components"]
    R --> E["End-to-end critical paths: limited count"]
    S --> WS["MVC / JSON / JPA / client mappings"]
    B --> BI["HTTP + service + DB, Kafka consumer, provider stubs"]
    E --> EI["Full chained flows in representative environment"]
    WS --> M["Matrix of evidence and gaps"]
    BI --> M
    EI --> M
```

### Selection rules

1. **Many input variants under one web contract** → keep most cases in `@WebMvcTest` (400, 401/403, invalid enums, missing fields, path/query binding).
2. **Many SQL/dialect/constraint variants** → keep in `@DataJpaTest` against a real DB.
3. **Client mapping 429/503 errors, malformed JSON** → `@RestClientTest` or HTTP stub depending on network risk.
4. **Controller–service–repository intersection** → at least one integration test through the public entry point for each critical happy/error transaction.
5. **Real events, retries, consumer groups, and idempotency** → Kafka Testcontainers or an equivalent broker environment; assert final side effects by `eventId`.
6. **Live provider compatibility** → contract tests or controlled sandbox integration, never inferred from stubs.

### Two priority failure paths

**DB write fails mid-transaction:** When the order inserts yet the outbox insert fails **before commit**, the DB must roll back both changes per transactional contract. A web slice mocking the service cannot prove this, and a happy-path full IT proves only successful commit. Inject a fault at the right point against real PostgreSQL.

**Consumer receives duplicate of the same event:** The broker may redeliver an event after a crash/rebalance. The consumer must honor the idempotency contract without creating two notifications. `@JsonTest` proves the payload deserializes, yet skips consumer offsets/acks, DB writes, and retry paths. Trigger the listener through real messaging and inspect the DB across deliveries.

### When combining with Kafka, the oracle must follow real outcomes

```java
// Illustrative assertion after a real producer publishes an event to the test broker
// and the listener is configured with the right topic/consumer group.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

This is an illustrative assertion using Awaitility; `notificationRepository`/`eventId` belong to the hypothetical app. Calling `listener.handle(event)` directly is not sufficient to prove Kafka. To test duplicate handling, prove that **the redelivery actually entered the consumer** before concluding side effects did not grow; seeing one row right after the first publish alone can be a false positive.

## 18. Practice: building a replaced-dependency matrix for Orders

**Context:** The Orders service has a controller, application service, repository, PostgreSQL, an Inventory HTTP client, and outbox/Kafka. The team wrote:

- `OrderControllerWebSliceTest` using `@WebMvcTest` and `@MockitoBean OrderService`.
- `OrderRepositoryPostgresSliceIT` using `@DataJpaTest` initially on H2, later upgraded to PostgreSQL Testcontainers.
- `InventoryClientSliceTest` using `@RestClientTest` and `MockRestServiceServer`.
- `OrderCreatedJsonTest` using `@JsonTest` for the v2 event.

All four tests pass. Yet a production bug shows `POST /orders` returns `201` while **no outbox row exists** when a certain feature flag is enabled.

### Task A — Track down what went untested

Build a table with columns: **test**, **real beans**, **mocked/excluded beans**, **real infrastructure**, **oracle**, **remaining risk**.

Hint:

| Test | Real beans | Replaced/absent | Infrastructure | What cannot be inferred |
|---|---|---|---|---|
| Web slice | Controller + MVC | Mock service, absent repo | No DB | Service outbox/transactions |
| JPA slice on PostgreSQL | Entity/repository | Controller/service absent | Real DB | Service invocation flow and feature flag |
| Rest client slice | Inventory adapter | Provider mocked | Mock HTTP server | Real provider/network timeouts |
| JSON slice | Mapper | Kafka producer/consumer absent | No broker | Real publish/consume |

**Question:** Why could the missing-outbox bug slip past all four tests? Your answer must reference concrete execution paths rather than merely saying “add integration tests.”

### Task B — Write a test bridging the execution path

Design a `@SpringBootTest(RANDOM_PORT)` test with PostgreSQL Testcontainers, a unique SKU fixture, the bug-triggering feature flag enabled, and requests sent via `TestRestTemplate`. Afterward:

1. Assert `201` and body/ID.
2. Query `orders` by `requestId` and `orderId`.
3. Query `outbox_events` by `aggregate_id`.
4. Assert **committed** presence of exactly one order and one outbox record.
5. On an in-transaction failure, assert no scenario rows remain after rollback.

**Boundary distinction:** Inventory can use an HTTP stub, yet service/repository/DB/outbox must be real. Test documentation must note that the real provider and Kafka publishing remain unproven.

### Task C — Do not mask bugs by replacing more dependencies

Someone suggests adding `@MockitoBean OrderRepository` to the integration test to make it run faster. Explain why doing so makes the test **unable** to catch the missing-outbox/transaction defect. Propose keeping fast cases in the web slice and reserving full integration for high-risk flows.

### Task D — Verifying DB schema upgrades

In another JPA slice, H2 lets the test PASS while PostgreSQL fails on a `jsonb` column and an `ON CONFLICT` SQL statement. Explain:

1. Why an H2 test cannot guarantee PostgreSQL compatibility.
2. How to switch to `@AutoConfigureTestDatabase(replace = NONE)` with PostgreSQL Testcontainers.
3. Why `saveAndFlush` is still not proof of commit when the test transaction rolls back.
4. When a dedicated **schema migration test** starting from legacy data is needed.

### Task E — Verifying events and consumers

The v2 JSON test passes yet notifications are not created. Design a Kafka Testcontainers test sending a real event to a namespaced topic; await DB side effects via bounded polling and check consumer group/event ID. To test v1 compatibility, send a **raw v1 payload** rather than merely deserializing/re-serializing a v2 event with defaults.

### Acceptance Criteria

| Objective | Evidence required |
|---|---|
| Test scope description | Lists real beans, mocks, excluded beans, database, and HTTP/broker boundaries |
| MVC tests | Routing/validation/status/JSON, no DB persistence claims |
| JPA tests | Repository mappings/queries on target PostgreSQL with matching migrations |
| HTTP + DB tests | Real server on dynamic port, real service, committed order/outbox queried |
| Rollback tests | Failure induced **inside the DB transaction**, no partial side effects left |
| Kafka tests | Event crosses real broker/consumer, side effect asserted by event ID |
| Parallel CI tests | Independent fixtures, topics/groups, request IDs, and container lifecycles |

## 19. Workflow for reviewing test slices and expanding coverage in CI

A pragmatic workflow to keep suite execution time reasonable:

1. **Start from the requirement/bug:** state inputs and final outcomes to prove, not an annotation choice.
2. **Trace the real execution path:** HTTP/MVC → service → DB/HTTP adapter → outbox/Kafka, marking which parts must run for real.
3. **Pick the right slice:** MVC for web contracts, JPA for persistence, JSON for payloads, REST client for adapters.
4. **Document replaced or absent dependencies:** class/bean names, mock/stub responses, and reasons for replacement.
5. **Write matching oracles:** narrow-boundary assertions for slices; real DB rows/events/HTTP outcomes for integration tests.
6. **Build a residual-risk matrix:** what did not run, and what is the highest risk if relying only on slices?
7. **Add targeted high-value full-path tests:** prioritize transaction commit/rollback, request ID/idempotency, provider errors, and Kafka message handling.
8. **Keep fixtures independent:** UUID per scenario, schema-accurate SQL seeds, `@TempDir` for files, dynamic ports for stubs/Testcontainers, never delete shared resources.
9. **Verify CI runtime:** Java/build wrapper, Docker availability, image versions, DB migrations, timing/readiness, logs, and reports.
10. **Read the evidence:** actual executed test counts, statuses, assertions, and exercised boundaries; never treat a build PASS with 0 tests or skipped tests as coverage.

### Organizing the pipeline by cost

| Test group | Objective | Suggested cadence | Reason |
|---|---|---|---|
| Web/JSON slices | Fast feedback on API payloads/validation | Every pull request | Narrow context, easy diagnosis |
| JPA/client slices | Mappings and queries/adapters | Every pull request if cost is reasonable | Catches SQL/contract defects early |
| HTTP + DB ITs | Bridges service–persistence, commit/rollback | Every pull request for critical flows | Closes gaps between slices |
| Kafka/provider integration | Retries, event compatibility, network semantics | Per criticality/CI infrastructure capacity | Catches broker/adapter bugs |
| Full end-to-end | A few critical business journeys | Gate or dedicated stage | High cost; does not replace narrow tests |

This is an organizational guide, not a rigid schedule. If a system relies heavily on Kafka, broker integration tests may need to run on **every pull request**. If an external provider has an unstable sandbox, contract/provider integration can live in a separate pipeline; never use that as an excuse to drop all HTTP adapter logic from CI.

### CI failures to record properly rather than hide

- `No qualifying bean` in a web slice: service unmocked or bean out of slice; do not reflexively load the entire app.
- `Connection refused` in full-context DB tests: mapped ports, Testcontainers lifecycles, and context caching—not a controller routing bug.
- Wrong HTTP status when security is enabled: filter chain differs between slice and full context.
- Kafka timeouts: listener/topic/group/serialization/readiness—not always an `Awaitility` timeout being too short.
- Tests passing only on H2: PostgreSQL dialect/migrations need verification; do not disable a constraint to appease an embedded DB.
- Passes standalone yet fails in parallel suite: fixture, port, context/cache, or cleanup collision; never add sleeps as a default fix.

## 20. Final Checklist: claiming accurately what a test proved

- [ ] Identified whether the test goal is web mapping, JSON, JPA, HTTP adapter, or full integration flow.
- [ ] Listed real beans and beans excluded from the slice's Spring application context.
- [ ] Clarified **which bean** `@MockitoBean`/`@MockBean` replaces and which Spring version supports it.
- [ ] Verified mocks/stubs match real contracts rather than supplying “rosy” behavior causing false greens.
- [ ] `@WebMvcTest` checks **loaded** validation, controller advice, JSON, and security filters accurately.
- [ ] Do not claim a web slice proves services, repositories, transactions, or Kafka work.
- [ ] `@DataJpaTest` uses the right engine when testing PostgreSQL SQL/constraints/isolation; never mistake H2 for Postgres.
- [ ] Distinguished `saveAndFlush` from transaction commit and default test rollback.
- [ ] `@RestClientTest` asserts adapter request/response behavior; never infers the real external provider was tested.
- [ ] `@JsonTest` uses versioned payload fixtures; never infers Kafka consumer compatibility.
- [ ] `MockMvc` is recognized as in-process, not HTTP over a real TCP port.
- [ ] Full-context tests do not accidentally mock services/repositories in the area under verification.
- [ ] HTTP + PostgreSQL tests use dynamic Testcontainers URLs/ports and query data after the request.
- [ ] Rollback tests induce faults before DB commit and verify no partial state remains.
- [ ] Messaging tests traverse a real broker when testing consumer offsets, retries, or event propagation.
- [ ] Context caching, dynamic properties, and container/stub lifecycles are managed consistently.
- [ ] Fixtures/request IDs/event IDs are unique per scenario; cleanup never breaks other tests' data.
- [ ] Built a “verified / unverified” matrix for high-risk requirements.
- [ ] CI pipeline confirms tests genuinely executed and retains logs/reports on failure.
- [ ] Documented out-of-scope risks accurately, never equating PASS with whole-system coverage.

**Conclusion:** Test slices inspect **one part** of Spring Boot quickly and deeply, yet loading only part of the context and substituting collaborators leaves many interactions **unexecuted**. A `@WebMvcTest` with a mock `OrderService` proves the web contract, not database commits; a `@DataJpaTest` on PostgreSQL proves JPA mappings/queries, not HTTP orchestration; a `@RestClientTest` with mock HTTP does not prove a real provider; and `@JsonTest` does not prove a Kafka consumer ran. Building a trustworthy test suite means **keeping slices sharply scoped, making replaced dependencies explicit, and adding real API/service/database/messaging integration tests across the high-risk gaps**.
