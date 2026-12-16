# Keeping Integration Scope Clear When Choosing Real or Substituted Dependencies

> **Chapter:** HTTP and Spring MVC  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Learning scope:** Design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

A test returning HTTP `201 Created` can verify a great deal—or very little. The outcome depends on whether the request traveled through **real controllers, filters, services, repositories, and infrastructure**, or merely hit a controller backed by a mocked `OrderService` returning a test-fabricated response. Both approaches have value, yet **they must never claim the same verified scope**.

This lesson focuses on the decision: **which dependencies stay real, which are replaced by mocks/stubs, and what can we assert once the test passes?**

## Learning Objectives

After this lesson, you will be able to:

1. Identify **the public HTTP execution path** and the integration boundary actually exercised in Spring MVC.
2. Distinguish `MockMvc`, `@WebMvcTest`, `@SpringBootTest` + `@AutoConfigureMockMvc`, and `@SpringBootTest(RANDOM_PORT)`.
3. Choose whether services, repositories, PostgreSQL, HTTP providers, and Kafka act as **real dependencies**, **mocks**, **stubs**, or **excluded**, depending on the question under test.
4. Write JUnit 5 examples testing web contracts with Mockito, and separate integration tests verifying HTTP → Spring service → PostgreSQL with Testcontainers.
5. Use dynamically ported HTTP stubs to keep the HTTP adapter **real** while controlling external system responses.
6. Explain what remains **unverified**—such as commits, transaction rollbacks, security filters, network/TLS, broker publishing, and consumer handling.
7. Build an evidence, residual-risk, and follow-up test matrix reliable under parallel CI runs.

## 1. Scoping by the question you need to answer

Suppose we have an ordering requirement:

> When a customer sends `POST /orders` with an active SKU and valid quantity, they receive HTTP `201`, and the system creates exactly one order and one outbox event. If Inventory reports out-of-stock, the API returns an error per contract and creates no order.

Assume the application has the execution path:

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> MVC["Spring MVC filters / controller"]
    MVC --> SVC["OrderService"]
    SVC --> INV["InventoryClient"]
    INV --> PROVIDER["Inventory HTTP API"]
    SVC --> REPO["OrderRepository"]
    REPO --> PG[("PostgreSQL")]
    SVC --> OUT["OutboxRepository"]
    OUT --> PG
    PG -.-> PUB["Outbox publisher"]
    PUB -.-> K[("Kafka broker")]
    K -.-> CONS["Consumer"]
```

Break the requirement into testable questions:

| Question | What must run for real | What can be substituted if out of scope |
|---|---|---|
| Does invalid quantity JSON return `400` and the right error body? | Spring MVC binding, validation, controller advice, relevant filters | Service, DB, Inventory, Kafka |
| Does the controller invoke the service with the right request DTO? | Controller + Spring MVC | Service mocked to inspect arguments |
| Does the service write order and outbox in **the same transaction**? | Real service, real repositories, transaction manager, PostgreSQL | Inventory can be an HTTP stub; Kafka publisher need not run |
| Does the Inventory client send the right URL/headers and handle `503`? | Real HTTP client adapter, serialization | Remote provider replaced by HTTP stub |
| Does a request reach a real HTTP port and commit the order? | Embedded web server, filters, controller, service, PostgreSQL | Remote Inventory deliberately stubbed |
| Does the broker receive `OrderCreated` and the consumer process it? | Producer, Kafka broker, consumer, serializer, downstream persistence | Unrelated external providers |

A test **does not need to run every component** to be valuable. Conversely, a test can only claim the boundaries it genuinely activates and observes.

## 2. Four kinds of dependencies in an HTTP integration test

Do not use the single word "mock" for every case. How you substitute a dependency determines what the test can conclude.

| Kind | Example | Behavior actually exercised by test | Missing evidence |
|---|---|---|---|
| **Real dependency** | `OrderService` + `OrderRepository` + PostgreSQL Testcontainers | Business code and SQL on PostgreSQL | External Inventory vendor if stubbed |
| **Mockito mock** | `@MockitoBean OrderService` | Behavior scripted with `when(...).thenReturn(...)` or `thenThrow(...)` | Real service logic, transactions, and repositories |
| **In-memory fake** | `Map<String, Order>` as repository | State and semantics coded into the fake | Constraints, locks, MVCC, native SQL |
| **HTTP stub** | WireMock on a dynamic port | Client sends real HTTP to stub; stub returns scripted responses | Production provider, TLS/DNS to real provider |
| **Dependency excluded from context** | Kafka listener not loaded in `@WebMvcTest` | No execution path reaches that component | Startup/config/event handling of the listener |
| **Embedded/test database** | H2 instead of PostgreSQL | JDBC/JPA on H2 | PostgreSQL dialect, migrations, and concurrency semantics |

### Distinguishing where substitutions sit

Replacing the **service** with a mock stops the test before business logic. Replacing the **Inventory HTTP provider** with a stub can keep **the real service and `InventoryClient`**, substituting only across the network boundary. Replacing **PostgreSQL** with a mock repository stops the test before persistence; using PostgreSQL Testcontainers keeps the database real without sharing a central instance.

Therefore, when verifying **HTTP → service → DB**, a strong setup is typically:

```text
Test HTTP client (real)
    → Spring Boot server + MVC (real)
    → OrderService (real)
    → OrderRepository / OutboxRepository (real)
    → PostgreSQL Testcontainers (real)
    → InventoryClient (real) → HTTP stub (replaces external provider)
    → Kafka publisher (outside this test or separate lifecycle)
```

In test notes, state explicitly: **"Inventory provider replaced by HTTP stub; Kafka producer/consumer are out of scope for this test"** to avoid overclaiming.

## 3. Choosing `MockMvc` or a real HTTP server?

In Spring MVC, "HTTP testing" carries two distinct meanings:

- **In-process HTTP semantics:** `MockMvc` simulates requests/responses through `DispatcherServlet` and web MVC infrastructure without opening a TCP socket.
- **HTTP requests over a real socket:** `@SpringBootTest(webEnvironment = RANDOM_PORT)` boots an embedded web server; `TestRestTemplate` or an HTTP client calls the listening port.

| Test configuration | Context started | Real app TCP socket? | Guaranteed components? |
|---|---|---|---|
| `@WebMvcTest(OrderController.class)` + `MockMvc` | MVC slice focused on controller | **No** | MVC inside slice; services usually mocked/supplied |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Broader application context | Normally **no**, when default web environment is `MOCK` | Loaded real beans; any mocked beans stay mocked |
| `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` | Full context + embedded server | **Yes** | Configured HTTP stack and real beans |
| `@DataJpaTest` + PostgreSQL Testcontainers | JPA slice | **No** | Mappings, repositories, SQL on real DB |
| `@RestClientTest` + mock HTTP server | HTTP client slice | No socket needed to provider | Client request/response mapping against mock server |

**Note:** `@SpringBootTest` does not automatically prove "all dependencies are real." A bean override like `@MockitoBean OrderRepository` still replaces the repository; an in-memory DB config is still not PostgreSQL; a disabled Kafka listener is never tested simply because the context is broad.

### When is TCP unnecessary?

Want to test `@RequestMapping`, Jackson, `@Valid`, exception handlers, query/path params, and response statuses? `MockMvc` is often sufficient and faster.

Want to test port binding, real HTTP encoding, servlet container behavior, reverse proxy forwarding, server servlet filters, cookies/redirects over the wire, or out-of-process HTTP clients? You need a test **starting a real server**. Even then, an embedded server test still does not replicate production TLS, proxies, CDNs, or ingress completely.

## 4. Public entry points and the "path" a test reaches

A system's public entry point is where real clients interact, such as `POST /orders`. Two valid testing directions exist:

1. **Web contract:** verify requests parse/validate, the controller calls a collaborator, and the response matches.
2. **Business integration:** send requests to the real API, then verify committed state and corresponding side effects.

Never call `new OrderController(serviceMock).create(dto)` and claim you tested Spring MVC. Direct Java calls bypass `DispatcherServlet`, Jackson, conversion, validation, servlet filters, and web-layer error handling.

### Assumed contract template used throughout

The examples below use an illustrative Orders application **without assuming the learner's repository already contains these classes**:

```java
// Illustrative API contract types.
record CreateOrderRequest(
    String requestId,
    String sku,
    int quantity
) {}

record CreateOrderResponse(UUID orderId) {}

interface OrderService {
    UUID create(CreateOrderRequest request);
}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        UUID id = service.create(request);
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new CreateOrderResponse(id));
    }
}
```

To test validation meaningfully, system DTOs need appropriate constraints (such as `@NotBlank` on `sku` and `@Min(1)` on `quantity`). The Java record above is simplified for readability and **does not trigger validation errors on its own** without those constraints. Subsequent snippets require imports, application beans, and dependencies matching the project's Spring version.

## 5. `@WebMvcTest`: real controller, substituted service

A web-slice test can declare a mock service explicitly:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.UUID;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(OrderController.class)
class OrderControllerWebTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderService service;

    @Test
    void mapsRequestToServiceAndResponds201() throws Exception {
        UUID id = UUID.randomUUID();
        when(service.create(argThat(request ->
            request != null
                && request.quantity() == 2
                && request.sku().equals("BOOK-001"))))
            .thenReturn(id);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-001","sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.orderId").value(id.toString()));

        verify(service).create(argThat(request ->
            request != null
                && request.requestId().equals("it-001")
                && request.sku().equals("BOOK-001")
                && request.quantity() == 2));
    }
}
```

**Versioning:** `@MockitoBean` belongs to Spring Framework 6.2+'s bean-override mechanism (matching newer Spring Boot releases). Older Spring Boot projects use `org.springframework.boot.test.mock.mockito.MockBean` instead. Never mix incompatible imports across versions.

### What this test verified

- `POST /orders` is routed by Spring MVC to the controller.
- JSON is converted into `CreateOrderRequest` to call the mock service.
- The controller returns HTTP `201`, `Content-Type`, and matching `orderId` field.
- Web infrastructure **present in the slice** (converters, exception advice, loaded filters/security) executes.

### What this test has NOT verified

- Whether real `OrderService.create` executes properly.
- Inventory availability, idempotency, and business authorization.
- Transaction propagation/rollback, SQL mappings, and constraints on PostgreSQL.
- Outbox/Kafka publishing or the Inventory HTTP provider.

Calling `verify(service)` verifies **interaction with a Mockito mock**, not evidence of a persisted row. When the goal is request mapping, mocking the service makes complete sense; when the goal is persistence, mocking the service is **substituting at the wrong boundary**.

## 6. Input errors, security filters, and controller advice

A controller test with only the `201` happy path easily misses error contracts. If the API requires `quantity >= 1`, send invalid input through the web layer:

```java
// Assumes CreateOrderRequest.quantity carries @Min(1).
@Test
void rejectsNonPositiveQuantityBeforeCallingService() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"requestId":"it-invalid","sku":"BOOK-001","quantity":0}
                """))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(service);
}
```

This snippet needs static import `org.mockito.Mockito.verifyNoInteractions` and validation dependencies. If the DTO lacks constraints or the controller omits `@Valid`, HTTP `400` will not happen automatically. Never patch around that by throwing an exception from the mock service and claiming it proves MVC validation.

### Security can be a mandatory boundary

If Spring Security's filter chain requires authentication/CSRF, `MockMvc` may return `401`/`403` instead of `201`. Set up valid principals/tokens/CSRF for happy-path tests and keep separate tests for invalid requests. Disabling filters with `@AutoConfigureMockMvc(addFilters = false)` is only justified when **intentionally excluding security from scope**; such tests cannot prove authorization/CSRF works.

Likewise, if the app uses `@RestControllerAdvice` to convert domain errors into uniform responses, make sure the advice loads in the slice. A `404` produced from a mocked exception only proves **advice mapping for that constructed exception**, not that the real service throws it in the real business scenario.

## 7. `@SpringBootTest` + `@AutoConfigureMockMvc`: real service, not necessarily an HTTP socket

One step beyond the web slice is running a broader application context while still dispatching requests via `MockMvc`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderApiInProcessIT {

    @Autowired MockMvc mvc;

    @Test
    void createsOrderThroughSpringBeanGraph() throws Exception {
        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"example-unique-id",
                     "sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated());
    }
}
```

**This is a structural example** requiring SKU fixtures, a datasource, Inventory provider/stub, and application beans. The fixed ID `example-unique-id` is only for readability; real tests need unique IDs per scenario.

### How it differs from `@WebMvcTest`

The controller can call the **real service**, real repositories, and scanned application-context beans unless overridden by mocks or test configs. Still, verify:

- Is the datasource real PostgreSQL or H2/embedded?
- Does `InventoryClient` call a real provider, HTTP stub, or Mockito mock?
- Are `OrderService`/`OrderRepository` replaced by `@MockitoBean`?
- Is the outbox publisher running in the background, and are Kafka listeners enabled?
- Do assertions inspect only HTTP status or also read committed data?

### What does NOT differ

`MockMvc` processes requests **in-process**; it does not test a web server listening on TCP, network routing, or TLS handshakes. When risks sit in the servlet container, HTTP ports, or out-of-process clients, add a `RANDOM_PORT` test.

**Do not confuse "full context" with "end-to-end."** Full context describes the shape of the Spring bean graph; end-to-end describes the scope of real interactions exercised and observed. A full context with Kafka and DB mocked still tests neither Kafka nor DB.

## 8. `RANDOM_PORT`: proving requests genuinely go over HTTP

When you need to verify the public HTTP entry point through a listening server, use:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiHttpIT {
    @Autowired TestRestTemplate client;

    @Test
    void sendsHttpRequestToRealServer() {
        // TestRestTemplate targets the embedded server on its dynamic port.
        ResponseEntity<String> response =
            client.getForEntity("/actuator/health", String.class);
        // Assert this endpoint only if the app enables real Actuator/health.
    }
}
```

This example illustrates only the `RANDOM_PORT`/`TestRestTemplate` mechanism; it is not proof of an ordering transaction, and `/actuator/health` must be enabled by the app. `@LocalServerPort` can retrieve the actual port when configuring other clients.

**Key distinction:** Spring's embedded server random port is unrelated to the port Docker maps for PostgreSQL. With PostgreSQL Testcontainers, the in-JVM app gets its URL via `postgres.getJdbcUrl()`; the HTTP test calls the app via `TestRestTemplate` or `localhost:localServerPort`.

### What does a dynamic HTTP port solve?

- Avoids port collisions among servers on the same machine/CI runner.
- Lets multiple test application contexts open servers on separate ports.
- Combined with a real HTTP client, checks request/response encoding, servlet stack, and part of server configuration.

**Dynamic ports do not automatically isolate data:** two tests can still share a PostgreSQL schema, Kafka topic, HTTP stub mappings, or output files. Unique request IDs and namespaces remain essential.

### Do not inflate scope arbitrarily

A test proving `@RequestBody` binds JSON can stay on `MockMvc`. Use `RANDOM_PORT` when you need to prove **HTTP server integration** or a real HTTP path to service/DB. Conversely, a `RANDOM_PORT` test asserting only `200` from a mocked service still fails to verify business transactions.

## 9. Picking the right substitution seam: keep `InventoryClient` real, stub the external provider

This balanced pattern is often ideal for an Orders API: you want to test **HTTP request → controller → service → PostgreSQL**, yet the external Inventory provider is unstable or lacks test accounts. Keep the **real `InventoryClient`** (URL, method, headers, response mapping), replacing only the remote server with **WireMock**.

```mermaid
flowchart LR
    T["JUnit HTTP client"] -->|"Real HTTP port"| C["Spring MVC"]
    C --> S["Real OrderService"]
    S --> G["Real InventoryClient"]
    G -->|"HTTP to dynamic port"| W["WireMock Inventory stub"]
    S --> R["Real Order/Outbox repositories"]
    R --> DB[("PostgreSQL Testcontainers")]
    S -.-> P["Publisher outside boundary"]
```

### Example combining Testcontainers and WireMock

The code below illustrates a test following this approach. Assume the app configures `InventoryClient` via `inventory.base-url`, `GET /api/inventory/{sku}` returns JSON `{"available":true}`, `POST /orders` returns `{"orderId":"..."}`, and migrations create `products`, `orders`, and `outbox_events`.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.Map;
import java.util.UUID;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiBoundaryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    static final WireMockServer inventory =
        new WireMockServer(options().dynamicPort());

    static {
        // Start before Spring context resolves inventory.base-url.
        inventory.start();
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("inventory.base-url", inventory::baseUrl);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void orderUsesRealHttpServiceDatabaseAndStubbedInventory() {
        String suffix = UUID.randomUUID().toString();
        String sku = "BOOK-" + suffix;
        String requestId = "it-" + suffix;

        // Seed only reference data: never insert the order manually.
        jdbc.update(
            "INSERT INTO products (sku, status) VALUES (?, ?)",
            sku, "ACTIVE");

        inventory.stubFor(get(urlEqualTo("/api/inventory/" + sku))
            .willReturn(okJson("{\"available\":true}")));

        ResponseEntity<JsonNode> response = http.postForEntity(
            "/orders",
            Map.of("requestId", requestId, "sku", sku, "quantity", 2),
            JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID id = UUID.fromString(
            response.getBody().path("orderId").asText());

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND request_id = ?",
            Long.class, id, requestId);
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, id, "OrderCreated");

        assertThat(orders).isEqualTo(1L);
        assertThat(outbox).isEqualTo(1L);
        inventory.verify(1, getRequestedFor(
            urlEqualTo("/api/inventory/" + sku)));
    }

    @AfterAll
    static void stopInventory() {
        inventory.stop();
    }
}
```

**Limitations and conditions:** this is **architectural sample code**, not compiled/executed against a specific repository. It requires the real application and DTOs, migrations/schema, Spring/JUnit/JDBC/AssertJ, PostgreSQL Testcontainers, WireMock, container runtime, and `InventoryClient` reading the matching property. If the app uses a different Inventory response schema, endpoint, or auth, adjust the stub **to match the real contract**—never change production code to match an invented response.

### Analyzing the example's evidence

| Observed evidence | What can be concluded |
|---|---|
| `TestRestTemplate` gets `201` from `RANDOM_PORT` | HTTP server, Spring MVC, and request path were exercised |
| WireMock receives one `GET` on the right URL | Real `InventoryClient` sent HTTP to the stub per configured request contract |
| `orders` has matching row for `requestId` | Post-request persistence on real PostgreSQL |
| `outbox_events` has row linked to order | Outbox written on happy path |
| External Inventory provider not called | Test **has not** proved compatibility with real provider |
| No Kafka broker/consumer assertion | Test **has not** proved outbox published or consumer processed |

**Lifecycle caution:** the example uses a static WireMock server stopped in `@AfterAll`; `@DirtiesContext` prevents reusing a Spring context whose `inventory.base-url` points to a stopped stub. In real suites, ensure methods in the class do not run in parallel resetting stubs; scope mappings by unique SKU/URL. Depending on the project, use WireMock's JUnit extension or manage stubs via test configuration. Never call `resetAll()` while other tests share the same stub.

**Outbox caution:** if the app runs a background publisher that deletes or moves outbox rows immediately after commit, asserting "exactly one row remains in outbox" may no longer hold. When testing only HTTP → DB atomic writes, disable/isolate the publisher intentionally or assert durable state matching the real design; Kafka publishing belongs to a separate scenario.

## 10. Why not mock both `InventoryClient` and `OrderRepository`?

Suppose a test is written like this:

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class TooBroadClaimIT {
    @MockitoBean OrderService service;
    @MockitoBean OrderRepository repository;
    @MockitoBean InventoryClient inventoryClient;

    // Test may return 201 from mocks without writing anything to the DB.
}
```

Although the test starts a real embedded HTTP server, most of the business logic and persistence have been stripped out of the execution path. It has value only if the question is **HTTP wiring or controller behavior inside a full context**; it cannot substantiate "the system creates orders and outbox records properly."

### Three substitution choices and their trade-offs

| Where do we substitute? | What stays intact? | Which evidence is lost? |
|---|---|---|
| `OrderService` → Mockito mock | Spring MVC routing, controller, and HTTP server | All service, repository, transaction, and Inventory orchestration |
| `InventoryClient` → Mockito mock | Controller, service, PostgreSQL transactions can stay real | Real Inventory client URL/headers/serialization/HTTP errors |
| Inventory **provider** → WireMock | Controller, service, HTTP client adapter, PostgreSQL can all be real | Compatibility with external provider environment, real DNS/TLS |
| PostgreSQL → H2 | Service, repository/JPA on H2 | PostgreSQL dialect, native queries, constraints, and specific MVCC |
| Kafka producer → mock | HTTP → service → DB/outbox if still real | Kafka serialization, networking, retries, broker acks |

Pick the **substitution seam furthest from the behavior under test** while keeping the test independent and stable. For example, to catch a bug in `InventoryClient`'s request headers, do not mock the client; stub the server so real request formation executes.

### Avoid "full-context tests" that only verify mock calls

A `@SpringBootTest(RANDOM_PORT)` with real services/repositories should assert post-request DB or event state. If it only calls `verify(mock).called()`, it wastes context startup cost while skipping real integration checks. By contrast, a small web slice targeting the right question is faster and clearer.

## 11. Testing failure branches without losing integration scope

The happy path is only half the API contract. Failures such as out-of-stock, provider `503`, duplicate idempotency keys, and DB transaction errors quickly reveal whether dependencies were substituted at the right boundary.

### Case A: invalid request — prefer a web slice

**Given:** `quantity=0` violates `@Min(1)`. **When:** calling `POST /orders`. **Then:** controller returns a validation error and does not call the service. The necessary scope is Spring MVC validation and error mapping; no need to boot PostgreSQL/Kafka for every invalid-value variant when the service is never invoked.

### Case B: provider out-of-stock — keep the real HTTP client

**Given:** Inventory HTTP stub returns `{"available":false}`. **When:** creating an order. **Then:** the API returns the error code defined by the **business contract** and writes no order/outbox for the request. The real service must handle the real `InventoryClient` response.

```java
// Additional test snippet for OrderApiBoundaryIT in section 9.
String sku = "BOOK-" + UUID.randomUUID();
String requestId = "it-" + UUID.randomUUID();

jdbc.update(
    "INSERT INTO products (sku, status) VALUES (?, ?)",
    sku, "ACTIVE");

inventory.stubFor(get(urlEqualTo("/api/inventory/" + sku))
    .willReturn(okJson("{\"available\":false}")));

ResponseEntity<JsonNode> response = http.postForEntity(
    "/orders",
    Map.of("requestId", requestId, "sku", sku, "quantity", 1),
    JsonNode.class);

// Example contract defines 409 for out-of-stock.
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CONFLICT);

Long count = jdbc.queryForObject(
    "SELECT COUNT(*) FROM orders WHERE request_id = ?",
    Long.class, requestId);
assertThat(count).isZero();
```

This snippet assumes the business chose `409 Conflict` for out-of-stock and creates no order. If the system uses `422` or another error contract, update the oracle to match confirmed requirements—never pick a status just to turn the test green. If the app records an audit entry for failed requests, an audit row is acceptable per contract, yet **no falsely confirmed order may exist**.

### Case C: Inventory returns `503` — testing resilience policies

The HTTP stub can return status `503`, a `Retry-After` header, or deliberately delay responses. Verify application behavior against policy:

| Application policy | What to assert |
|---|---|
| Fail fast and surface upstream error | Appropriate HTTP status/error body, no unintended order created |
| Bounded retries | Upstream call count stays within limit; does not create multiple orders |
| Circuit breaker | Once open, requests fail/fallback per contract without hanging indefinitely |
| Cache fallback | Cached values are fresh enough and obey rules rather than guessing stock availability |
| Timeout | Bounded deadline and error response; never hangs or leaks resources |

If a mocked `InventoryClient` throws `RuntimeException` directly, the test exercises **the service branch** without checking HTTP status-to-exception mapping, headers, timeouts, or client-adapter retries. To test those, keep the real adapter and stub over HTTP.

### Case D: duplicate requests

Two HTTP requests sharing the same `requestId` may arrive concurrently. Only tests using real service and DB verify unique constraints, transaction isolation, and idempotency logic. A web slice whose mock returns the same `orderId` across two calls **does not prove** the database prevents duplicate rows.

When testing replay, **keep the same `requestId` within one scenario** while generating fresh IDs across separate scenarios. The oracle must reflect the contract: returning the original response, returning `409`, or a pending status, plus the exact permitted count of durable orders/outbox rows.

## 12. HTTP boundaries easily missed when substituting dependencies

A working route is not enough to claim the HTTP interface is protected and behaves properly in other dimensions.

| Boundary | What should run for real | What risk remains if excluded/mocked? |
|---|---|---|
| **Authentication** | Spring Security filter chain, authentication setup | `401`/`403`/redirects or token verification differ from production |
| **Authorization** | Principal/roles/tenant and policy services if in scope | Users may access another tenant's data |
| **CSRF** | Servlet security and `POST` mutations | Tests disabling filters miss CSRF enforcement |
| **Validation** | Jackson, Bean Validation, controller advice | Bad data reaches service or returns wrong error shape |
| **Headers** | `Content-Type`, `Accept`, correlation IDs, caching/security headers | Proxies/clients fail contract expectations |
| **Encoding** | Real HTTP client/server, charsets, non-ASCII | Body/files or paths/queries corrupted |
| **Cookies & redirects** | Servlet server/session behavior if used | Clients fail to retain sessions or follow redirects properly |
| **Size/time limits** | Server/client config and controlled slow dependencies | Hanging requests, oversized payloads, missing client timeouts |
| **Error format** | `@RestControllerAdvice`, `ProblemDetail`/custom error DTO | Business failures return `500` violating contract |

If validation runs with security disabled, describe the test as **validation outside the security boundary**. When testing authorization, an HTTP integration test with appropriate principals or tokens and real services may be needed because policies often extend beyond the controller.

### Distinguishing unit auth helpers from the HTTP filter chain

For instance, `@WithMockUser` provides a test authentication context for a `MockMvc` test with Spring Security support; it does not prove the JWT filter parses token signatures from real HTTP headers. When token parsers, issuers/audiences, signatures, or tenant claims are the risk, write tests with the real filter and valid/invalid test tokens matching the actual auth configuration.

Conversely, when the goal is strictly controller mapping for an already authenticated user, `@WithMockUser` is a sensible tool to reduce setup overhead.

### A request can be rejected by a filter before reaching the controller

When a test expects `400` for an invalid body yet receives `403`, do not immediately blame validation: the request may lack CSRF or authorization. Inspect the response/filter chain, set up proper security preconditions, and only then evaluate validation.

## 13. Test-thread transactions vs. HTTP-server transactions

A frequent source of false conclusions in Spring integration tests:

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
@Transactional
class MisleadingRollbackIT {
    // TestRestTemplate executes HTTP requests on a server thread,
    // outside JUnit's test-managed transaction.
}
```

Spring TestContext can start a transaction for the **test thread** and roll it back when the method finishes. However, requests sent through `TestRestTemplate` are handled by the embedded server on **a different thread**, with its own transaction if the service declares `@Transactional`. Data committed by the server **is not rolled back** just because the test method has `@Transactional`.

```mermaid
sequenceDiagram
    participant J as JUnit test thread
    participant H as HTTP server thread
    participant DB as PostgreSQL
    J->>H: POST /orders
    H->>DB: BEGIN; INSERT orders; INSERT outbox
    DB-->>H: COMMIT succeeds
    H-->>J: 201 Created
    J->>DB: SELECT verify order/outbox
    Note over J,DB: Rolling back test thread does not undo H's commit
```

### Consequences for fixture design

- `Given` data must be committed before the HTTP server reads it if setup runs inside an uncommitted test transaction. Otherwise, the server may **fail to see the fixture** or block on locks.
- Use unique UUID-based `requestId`/SKU with scoped cleanup, or separate containers/schemas per test class.
- Query oracles against **committed** data rather than reading only entities cached in the test's JPA persistence context.
- Avoid table-wide `TRUNCATE` in `@AfterEach` when multiple tests share a DB in parallel.

### Rollback tests must fail at the exact right moment

To prove order and outbox are **atomic in PostgreSQL**:

1. Seed valid fixtures so the request passes validation and Inventory.
2. Induce an outbox write failure **inside the order-writing transaction** (e.g., a controlled constraint failure).
3. Send the HTTP request through the real controller and service.
4. Assert the error response per contract, then query the DB over another connection.
5. Assert **zero committed order/outbox rows** for `requestId`.

Inducing a failure when the publisher sends to Kafka **after DB commit** cannot roll back the order/outbox because the DB transaction already ended. That tests outbox publishing failure paths, not DB rollback.

### `saveAndFlush` differs from `commit`

In `@DataJpaTest`, `saveAndFlush` sends SQL to PostgreSQL while the test still rolls back at method end. Constraints deferred until commit or post-commit logic are not fully proven by flushing alone. Whenever claims require a commit boundary, commit inside the test design and observe state from a separate transaction.

## 14. Kafka and outbox: messaging boundaries do not appear automatically with HTTP

Many systems use an outbox to reduce the risk of a DB commit succeeding while Kafka publishing fails. Keep claims separated:

| Test setup | What can be concluded | What cannot yet be concluded |
|---|---|---|
| HTTP → DB + outbox row | Order/outbox persisted per happy-path transaction | Broker received event |
| Mocked publisher; `verify(send)` | Code called mock with constructed event | Real Kafka producer/serializer/network |
| Real publisher + Kafka Testcontainers | Message reached the test broker | Consumer processed message |
| Real listener + Kafka Testcontainers | Consumer deserialized/handled event per setup | HTTP → outbox → publisher wired if event was injected manually |
| Full flow HTTP → DB → publisher → Kafka → consumer | Observed business flow in test environment | Production provider, HA, production network, unmodeled races |

When testing **consumer side effects**, await with bounded polling by event ID instead of `Thread.sleep`:

```java
// Assumes a real event was published to Kafka Testcontainers.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

This pattern uses Awaitility; repositories and event IDs belong to the hypothetical application. To test redelivery/idempotency, prove **the redelivery actually went through the listener** before asserting side effects did not increment. Seeing a single notification row right after the first delivery does not prove the second event was processed.

### Do not let background publishers pollute HTTP → DB tests

In a class testing order/outbox transactions, you can disable background publishers via an application-supported test property or isolate worker lifecycles so outbox rows are not consumed between commit and assertion. This is a **deliberate boundary decision**, not hiding bugs: a dedicated end-to-end Kafka test will keep the publisher and real broker enabled to verify the rest.

## 15. HTTP provider: stub the real contract, not "every response is 200"

An HTTP stub is only trustworthy when it models a **grounded contract**. If the real provider returns `202 Accepted` with a task ID while the test scripts `200 OK` with a boolean body, client code can be wrong while the test passes.

Stub design must address:

- Exact HTTP method, URL/path/query, including encoding of SKUs with special characters.
- `Authorization`, `Accept`, `Content-Type`, correlation ID headers, and timeouts.
- Response status, body, and error schema matching the contract version.
- Cases where the provider returns `404`, `409`, `429`, `503`, or malformed data under permitted conditions.
- Retry/backoff, time budgets, and circuit breakers if required by the application.
- Idempotency rules when the client may replay mutating requests.

### Choosing an HTTP test-double mechanism

| Mechanism | Real HTTP socket to fake provider? | When is it appropriate? |
|---|---|---|
| Mockito mock of `InventoryClient` | No | Only testing service orchestration and branches |
| `MockRestServiceServer` | No, intercepts client integration | Focusing on request builder / response parser inside JVM |
| WireMock / dynamic HTTP server | Yes, to HTTP stub | Testing URLs/headers/serialization and client network stack |
| Provider sandbox/staging | Yes, to externally operated provider | Checking live compatibility/behavior within managed quotas/contracts |

**Do not assume "having a socket means the provider is tested."** WireMock is still a test-controlled server differing from the real provider in authentication, rate limits, timing, TLS, error bodies, or behavior when deployments evolve. Use contract testing or authorized sandbox checks for that part of integration.

## 16. Correctness of URLs, ports, and network locations

A common mistake is using the same hostname for every client when the Spring app and dependencies live in different network locations.

| Client | Server | Principally correct endpoint |
|---|---|---|
| Test JVM | Spring Boot `RANDOM_PORT` in same JVM | `TestRestTemplate` or `localhost:@LocalServerPort` |
| Spring Boot JVM | PostgreSQL Testcontainers | `postgres.getJdbcUrl()` |
| Spring Boot JVM | WireMock running in JVM | `inventory.baseUrl()` containing dynamic port |
| Test JVM | App container started by Testcontainers | `app.getHost()` + `app.getMappedPort(8080)` |
| App container | PostgreSQL container on same Docker network | `orders-db:5432` if DB has network alias `orders-db` |
| App container | HTTP stub container on same Docker network | `inventory-mock:8080` via alias and internal port |

Do not pass `orders-db:5432` to a Spring Boot JVM on the host expecting the Docker alias to resolve; nor pass `localhost:5432` to an app container expecting it to reach a separate PostgreSQL container. **Host-mapped ports** and **network aliases + internal ports** serve different client placements.

If tests pass locally and fail in CI, check dynamic ports, Docker availability, `getHost()`, network aliases, and lifecycles before blindly increasing timeouts.

## 17. Decision matrix: real dependencies, substituted dependencies, and residual risk

A matrix helps reviewers distinguish **test class names** from **the evidence tests actually produce**. This matrix illustrates requirement `REQ-ORDER-01` introduced at the start.

| Scenario | Entry point / tools | Real components | Substituted/excluded components | Oracle | Residual risk |
|---|---|---|---|---|---|
| `WEB-VALID` | `@WebMvcTest` + MockMvc | MVC, controller, JSON | Service mocked, DB/Kafka absent | `201`, body, request mapping | Service/DB/transactions |
| `WEB-INVALID` | `@WebMvcTest` + MockMvc | Loaded validation/advice | Service mocked | `400`, service not called | Error behavior when real service throws |
| `SEC-AUTH` | MVC with real security | Security filters + controller | Service mocked if out of scope | `401/403` per policy | Business authorization inside service |
| `HTTP-DB-OK` | `RANDOM_PORT` + HTTP client | Web, service, repositories, PostgreSQL | Inventory provider HTTP stub; Kafka not running | `201`, order + outbox committed | External provider, broker/consumer |
| `HTTP-DB-ROLLBACK` | `RANDOM_PORT` + injected DB fault | Service transaction + PostgreSQL | Inventory stub, publisher not running | No order/outbox after error | Kafka delivery/retries |
| `HTTP-UPSTREAM-503` | `RANDOM_PORT` + WireMock | `InventoryClient`, service, web | External provider stubbed | Error policy, HTTP attempt count, DB state | Real provider, production rate limits |
| `DB-QUERY` | `@DataJpaTest` + PostgreSQL | Entities/repositories, SQL/DB | Controller/service absent | Queries/constraints on PG | HTTP/service orchestration |
| `EVENT-CONSUMER` | Kafka Testcontainers | Kafka listener, deserializer, DB side effect | HTTP controller not running | Notification by event ID | HTTP → producer → broker |
| `HTTP-FULL-FLOW` | HTTP + DB + Kafka Testcontainers | Entire chain in test env | Inventory provider may be stubbed | Order and consumer outcome | Production provider and unmodeled failure modes |

### How to read the matrix

An entry reading "dependency absent" **is not a flaw** if the verification question lies outside that dependency. The issue is **the claim**: never cite a passing `WEB-VALID` test to claim `OrderService` persisted orders, nor cite `HTTP-DB-OK` to claim the Kafka consumer processed events.

A good integration test is not necessarily the longest one. It has **the right scope**, sufficient fixtures, stable setup, and oracles proving the targeted critical behavior. Once slices verify mapping and JSON, dedicate a smaller set of full-path tests to seams with high transaction, wiring, or concurrency risk instead of repeating every input permutation.

### Decision record template for pull requests

```text
Requirement: REQ-ORDER-01 / successful order creation
Test: OrderApiBoundaryIT.orderUsesRealHttpServiceDatabaseAndStubbedInventory
Public entry: POST /orders over RANDOM_PORT server
Real: controller, enabled filters, service, repositories, PostgreSQL,
      InventoryClient, HTTP transport to WireMock
Replaced: external Inventory provider with WireMock
Excluded: Kafka publisher/consumer from this scenario
Oracle: HTTP 201; 1 orders row; 1 outbox row; 1 GET inventory stub
Not proven: production provider; Kafka publish/consume; DB rollback
Follow-up test: DB rollback; Kafka consumer; provider contract
```

This template lets reviewers see **the exact cut points** without guessing from the word "integration" or a specific annotation.

## 18. Keeping scope stable in CI runs

When moving from an IDE to CI, tests must never silently switch from real PostgreSQL to H2, from WireMock to a staging provider, or disable security filters just to bypass environment errors. Doing so **changes the evidence** the test checks.

### Three common sources of drift

**1. Environment config:** Local machines set `INVENTORY_BASE_URL` pointing to sandbox, CI sets a test property pointing to a stub, and some profiles register `@MockitoBean InventoryClient`. Three distinct setups must be named or configured explicitly; one class must not silently change boundaries by environment.

**2. Spring TestContext cache:** A context holding dynamic datasource/stub URLs is cached for reuse while the previous class's PostgreSQL container or WireMock instance stopped at class end. The next class then hits `Connection refused`. Align container lifecycles with contexts, separate contexts when properties change, or use `@DirtiesContext` deliberately. Never add context-clearing annotations blindly to every test due to startup cost.

**3. Shared data/namespaces:** Two parallel tests simultaneously reset WireMock, delete from `orders`, or share request IDs or Kafka groups. `RANDOM_PORT` does not prevent this. Use unique fixtures, SKU/ID-scoped stub mappings, and ownership-based cleanup; for destructive DB tests, use isolated PostgreSQL containers or schemas.

### Execution environment checklist

| Condition | How to verify | What happens if wrong? |
|---|---|---|
| Container runtime available | Testcontainers starts PostgreSQL container | Tests cannot start dependencies |
| Matching DB image/version | Pin supported image version, migrations run | SQL/constraints differ from expected |
| Dynamic ports passed accurately | `getJdbcUrl()`, `WireMockServer.baseUrl()`, `TestRestTemplate` | Connection refused or calling wrong server |
| Consistent security/validation | Deliberate active profile, filter/advice chain | `403`/`400` statuses change unexpectedly |
| Independent fixtures | Unique `requestId`, SKU, event ID per scenario | Unique conflicts, false positives |
| Clear publisher/consumer lifecycles | Enabled/disabled at exact boundary | Outbox races, stray events, flaky assertions |
| Safe context cache | Containers/stubs stay alive while context uses URL | Class passes alone, fails in suite |
| Bounded async assertions | Poll by event ID with timeout | Flaky sleeps or hung CI |
| Accurate test reporting | JUnit report shows executed tests, not skipped | Green build without actual verification |

### A rule for CI-only failures

Instead of bumping `Thread.sleep(5000)` or enabling endless retries, determine **where client and server run, whether dependencies are ready, which fixtures belong to the test, and which action truly completed**. For PostgreSQL, read committed transactions; for Kafka, await consumer side effects; for WireMock, inspect the request journal by URL/ID. Keep timeouts bounded and preserve logs correlated to the scenario.

## 19. Practical exercise: choosing dependencies along the Orders API boundary

**Context:** You own `POST /orders` in a Spring Boot service. The API takes `requestId`, `sku`, and `quantity`, checks Inventory over HTTP, persists `orders` and `outbox_events` in PostgreSQL, and a publisher sends events to Kafka. There are four requirements:

- `REQ-A`: invalid `quantity` in body must return standard validation errors.
- `REQ-B`: if Inventory has stock, create exactly one order and one outbox record.
- `REQ-C`: if writing the outbox fails before commit, the entire order transaction rolls back.
- `REQ-D`: a consumer receiving `OrderCreated` creates one notification, with no duplicates on redelivery.

### Part A — Pick the smallest test layer

For `REQ-A`, write a `@WebMvcTest` using `MockMvc` and `@MockitoBean OrderService`. Test payloads: missing SKU, zero quantity, negative quantity, and mistyped JSON. Include only cases defined by the real contract/validation; assert HTTP status, error body, and **service is not called** when rejected at the web layer.

**Question:** if security filters return `403` before validation, what setup is needed to test `REQ-A` properly? When should you add a separate security test rather than disabling filters?

### Part B — Wire HTTP → service → PostgreSQL

For `REQ-B`, write `@SpringBootTest(RANDOM_PORT)` with PostgreSQL Testcontainers. Run real `OrderService`/repositories and use WireMock on a dynamic port as the Inventory provider. Generate fresh SKU/`requestId`, seed only reference data, send HTTP, and assert:

1. `201` and body contains a valid order ID.
2. Exactly one order for `requestId` and one linked outbox record.
3. Inventory HTTP stub recorded the right method/URL and required headers per contract.
4. Do not assume Kafka received the event; keep publisher/consumer verification separate.

**Question:** if you replace `OrderRepository` with a mock because Testcontainers starts slowly, does the test still prove `REQ-B`? Why or why not?

### Part C — Inject a fault and verify transactions

For `REQ-C`, force an outbox write failure **inside the transaction** after creating the tentative order. Use a unique `requestId`, call the API over HTTP, and query the DB once the request finishes. Assert **zero committed order/outbox rows**.

**Question:** why is a post-commit Kafka publisher failure not proof of transaction rollback? Why does `@Transactional` on the test method not clean up commits made by the server thread?

### Part D — Test messaging

For `REQ-D`, build a Kafka Testcontainers test triggering the real listener with an event carrying a unique `eventId`; await the matching notification row and observe redelivery behavior. Resend **the same event ID within the scenario**, while using different IDs across scenarios. Make sure to confirm the second message was processed or deliberately rejected by the consumer before concluding zero duplicate side effects.

**Question:** if an HTTP IT only checks `verify(kafkaTemplateMock).send(...)`, which parts of `REQ-D` remain unverified?

### Part E — Build the results matrix

Fill in the table based on the exact tests you wrote:

| Test | Real HTTP? | Real Service? | Real PostgreSQL? | Real Inventory provider? | Real Kafka broker/consumer? | Oracle |
|---|---|---|---|---|---|---|
| `WEB-VALIDATION` | No, MockMvc | No, mock | No | No | No | `400` and mock not called |
| `HTTP-ORDER-IT` | Yes | Yes | Yes | No, WireMock | Not in scenario | `201` + order/outbox + stub request |
| `HTTP-ROLLBACK-IT` | Yes | Yes | Yes | May be stubbed | Not needed | Zero partial commits |
| `KAFKA-CONSUMER-IT` | Not needed | Real listener/service | Depends on side effect | Unrelated | Yes | Notification and idempotency by event ID |

**Passing criterion:** ability to explain in one concrete sentence **which dependency was substituted, why, and what remains unverified** for each test. Never mock core components merely to get a fast green test.

## 20. Practices that create the illusion of integration without evidence

| Practice | Why evidence is missing | Fix |
|---|---|---|
| Naming a test `OrderIntegrationTest` using only `@WebMvcTest` + mock service | Test runs only at MVC boundary | Rename scope or add HTTP → DB test |
| Using `@SpringBootTest` while mocking repository | No real SQL, constraints, or transactions | Keep real repository/DB when testing persistence |
| Asserting only HTTP `201` | Cannot see whether order/outbox committed | Query by request/order ID |
| Stubbing Inventory via Mockito boolean return | Does not test HTTP client adapter | Use HTTP stub when verifying request/response protocol |
| Using H2 to claim PostgreSQL transactions work | Different dialect, constraints, MVCC | Use PostgreSQL Testcontainers |
| Wiping all tables in `@AfterEach` | Can delete parallel tests' data | Clean up by scenario or separate container |
| Hardcoding `localhost:5432` for Testcontainers | Host port mapping is dynamic | `getJdbcUrl()` |
| Disabling security filters in all tests | Does not verify authentication/authorization | Keep filters as required or maintain separate security tests |
| Using an outbox row to claim Kafka consumer processed it | No broker/consumer evidence | Add Kafka test and side-effect oracle |
| Failing Kafka post-commit and expecting DB rollback | DB transaction already ended | Inject fault **before DB commit** to test atomic rollback |
| Test only passes when run after another class | Hidden fixture or context dependency | Independent setup; clear lifecycles |
| Infinite retries when CI is flaky | Masks timing and real bugs | Coordinate readiness, bounded awaits, log causes |

## 21. Review checklist for an HTTP/Spring MVC integration test

- [ ] Verification question defines the **public entry point** and business invariants/HTTP contract to assert.
- [ ] Explicitly lists **real**, **mock/spy/fake**, **HTTP stub**, and **unloaded** beans.
- [ ] `MockMvc` is described as **in-process**, never claiming TCP/socket verification.
- [ ] `RANDOM_PORT` is used when a real embedded HTTP server is needed; client reads dynamic port.
- [ ] Web slice includes validation, advice, and security filters matching chosen scope.
- [ ] Never claims service/DB/Kafka correctness purely from successful Mockito `verify`.
- [ ] For transaction tests, real service, repositories, and PostgreSQL stay on the execution path.
- [ ] Uses PostgreSQL Testcontainers when testing PostgreSQL SQL/constraints/isolation; never mistakes H2.
- [ ] `InventoryClient` remains real when checking URLs/headers/serialization; provider may be stubbed per contract.
- [ ] HTTP stubs use dynamic ports and return grounded responses; never treat stubs as production providers.
- [ ] Test assertions verify both responses **and** committed data/side effects by request/event ID.
- [ ] `@Transactional` on the test thread is not confused with the HTTP request's server transaction.
- [ ] Rollback tests inject faults inside the DB transaction before commit and re-read state post-failure.
- [ ] Outbox rows are not treated as proof of Kafka broker/consumer processing.
- [ ] Messaging tests use a real broker/consumer and poll side effects with a timeout.
- [ ] Fixtures, request IDs, SKUs, event IDs, and stub mappings are scoped for parallel execution.
- [ ] Spring TestContext caching matches container and stub lifecycles; never reuses stopped endpoints.
- [ ] Ports, profiles, image versions, migrations, security, and test dependencies match across local/CI.
- [ ] Maintains a **verified / unverified / follow-up** matrix for high-risk requirements.
- [ ] Reports exact executed test counts rather than taking 0 tests/skipped or mock-only passes as system proof.

**Conclusion:** Keeping integration scope clear does not mean "more real dependencies is always better," but rather **keeping real everything needed to prove the requirement while substituting out-of-scope dependencies transparently**. `@WebMvcTest` checks web contracts fast; `@SpringBootTest(RANDOM_PORT)` exercises real HTTP paths; PostgreSQL Testcontainers verifies persistence/transactions; HTTP stubs keep client adapters real while replacing providers; Kafka Testcontainers checks message handling. For every test, state explicitly **which path is activated, which oracle is observed, and which risks remain**, building an integration suite that is stable, explainable, and trustworthy in CI.
