# Testing via an HTTP Client with a Server Running on a Real Port

## 1. Goal: verifying HTTP behavior that direct controller calls miss

A controller can return the expected DTO when invoked as a Java method while the real API still fails: a servlet filter rejects the request, a JSON converter misinterprets `Content-Type`, security fails to recognize the token, exception mapping returns the wrong HTTP status, or the transaction commits while the response violates the contract. To catch such issues, tests must let the application **open an HTTP server on a real port** and send requests to that port with an HTTP client.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, we learn to design integration tests that verify real interactions across **APIs, services, databases, messaging, and external dependencies**. Tools include **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build a suite that stays stable in CI. This lesson in the **HTTP and Spring MVC** chapter focuses on inbound HTTP testing while a Spring Boot server is genuinely running.

After this lesson, you will be able to:

- Distinguish direct controller calls, `MockMvc`, and sending HTTP over a socket to a real server.
- Boot the application with `@SpringBootTest(webEnvironment = RANDOM_PORT)` and retrieve the port via `@LocalServerPort`.
- Use `TestRestTemplate`, `RestClient`, or another HTTP client to test requests/responses over loopback.
- Combine PostgreSQL Testcontainers, Spring TestContext, and fixtures to assert **committed** data after an HTTP request.
- Test headers, validation, error mapping, authentication, idempotency, transactions, and asynchronous workflows.
- Isolate data, ports, brokers, HTTP stubs, and background jobs so the suite stays reliable when run repeatedly or in parallel on CI.

**Principle:** test names and assertions must reflect **which parts run for real**. Socket-based HTTP testing does not automatically mean Kafka, a database, or an external API is real; that depends on how the application's dependencies are configured.

## 2. Diagram: where does the test run and which layers does a request traverse?

Consider an order management application:

1. Client calls `POST /orders`.
2. `OrderController` maps JSON to a command and calls `OrderService`.
3. The service creates `orders` and `outbox_events` in one PostgreSQL transaction.
4. The outbox publisher sends `order.created` to Kafka.
5. A consumer calls the Inventory HTTP API and writes status `CONFIRMED` or `REJECTED`.

```mermaid
flowchart LR
    subgraph JVM["JVM running JUnit and Spring Boot test server"]
      J["JUnit test thread"]
      HC["HTTP client"]
      WS["Random-port web server"]
      F["Servlet filters / Spring Security"]
      MVC["DispatcherServlet / MVC"]
      CTRL["OrderController"]
      S["OrderService"]
    end
    J --> HC
    HC -->|"HTTP over loopback/TCP"| WS
    WS --> F
    F --> MVC
    MVC --> CTRL
    CTRL --> S
    S --> DB[("PostgreSQL Testcontainer")]
    S --> O["Outbox publisher"]
    O --> K[("Kafka Testcontainer")]
    K --> C["Reservation consumer"]
    C --> I["Inventory HTTP stub"]
    C --> DB
```

Here, the HTTP client and web server typically live in the **same JVM**, but execute on different threads and communicate over HTTP via a real TCP port. PostgreSQL, Kafka, or the Inventory HTTP stub can run in separate Testcontainers. When the test runs the application in a separate process or container, topology and addresses change; we distinguish that in the environment section.

### 2.1. What does "real HTTP" prove?

| Boundary | Verified if the real server runs | What still needs separate configuration/verification |
| --- | --- | --- |
| Application TCP listener | Server listens, client connects to port | TLS/proxy if using unencrypted loopback HTTP |
| Servlet container / HTTP adapter | Request parsing, headers, status, filters, routing | Production reverse proxy, ingress, API gateway behavior |
| Spring MVC | Handler mapping, JSON converters, validation, advice | DB or Kafka data if mocked/disabled |
| Security | Filter chain and authentication mechanism receive real requests | Production rules if test profile disables filters |
| Service/database | Transactions and persistence if using real service/repository | Commits must be asserted at the right time from an appropriate source |
| Messaging | Broker and consumers if enabled/configured properly | Returning HTTP 202 does not prove the consumer processed the event |
| External dependency | Outbound HTTP if real client calls a real stub/server | Compatibility with the production external service if only a stub is used |

A `@SpringBootTest(RANDOM_PORT)` test might still skip database checks if repositories are mocked; conversely, `@DataJpaTest` can verify real PostgreSQL without an HTTP server.

## 3. MockMvc, RANDOM_PORT, and DEFINED_PORT: choosing by contract

Ways to start the Spring Boot web environment differ in their real boundaries:

| Option | Opens HTTP socket? | How HTTP client reaches it | Best suited for |
| --- | --- | --- | --- |
| Direct controller method call | No | Java call | Thin controller logic; insufficient to prove HTTP |
| `@WebMvcTest` + `MockMvc` | No | Mock servlet request/response | Mapping, converters, validation, exception handlers, selected filters |
| `@SpringBootTest(webEnvironment = MOCK)` + `MockMvc` | No | Mock servlet environment | MVC interactions with broader context without needing sockets |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | **Yes** | `http://localhost:<port>` or suitable bound address | Real inbound HTTP, servlet stack, cross-thread transactions |
| `@SpringBootTest(webEnvironment = DEFINED_PORT)` | **Yes** | Fixed configured port | Testing a deliberately specified port/binding configuration |
| `@SpringBootTest(webEnvironment = NONE)` | No | No web server | Service/application context without web layer |

`@SpringBootTest` does not always open a listener automatically: **the default web environment is `MOCK`** unless specified otherwise. Therefore, a `@SpringBootTest` without `RANDOM_PORT` cannot automatically be called an HTTP-over-socket test.

### 3.1. Why prefer RANDOM_PORT?

`RANDOM_PORT` tells the server to bind an available OS-assigned port (equivalent to `server.port=0` in standard Boot mechanisms). This:

- Avoids port conflicts with apps running on a developer's machine.
- Allows multiple test workers/JVMs on the same runner without fighting over port 8080.
- Avoids hardcoding ports in code and CI configuration.
- Still lets tests query the actual port via `@LocalServerPort`.

Do not pick a "random port" manually via `new Random().nextInt(...)` and set `server.port`: there is a race window between picking and binding where another test can grab the port. Let the server/kernel allocate it.

### 3.2. Is DEFINED_PORT appropriate?

`DEFINED_PORT` is needed when **the contract requires an exact port or specific bind config**, or when testing an out-of-JVM service at a known endpoint. It is usually inconvenient in CI because parallel jobs, running dev apps, and container environments collide. Default to `RANDOM_PORT` for Spring Boot HTTP integration tests.

## 4. Example Order HTTP contract

To keep the lesson self-contained, assume the API follows this contract (an **illustrative domain**, not a mandatory standard):

| Request | Condition | Expected response | Side effect |
| --- | --- | --- | --- |
| `POST /orders` | Valid JSON, new `externalOrderId` | `202 Accepted`, body has `orderId` | Order and outbox committed |
| `POST /orders` | Missing `sku` | `400 Bad Request` with error code | No order created |
| `POST /orders` | `quantity` is 0 or negative | `400 Bad Request` | No order created |
| `POST /orders` | Duplicate `externalOrderId` | `409 Conflict` (per example contract) | No second duplicate created |
| `GET /orders/{id}` | ID exists | `200 OK`, business state | No mutation |
| `GET /orders/{id}` | ID does not exist | `404 Not Found` | No mutation |

Sample payload:

```http
POST /orders HTTP/1.1
Host: localhost:<dynamic-port>
Content-Type: application/json
Accept: application/json
X-Correlation-ID: it-order-123

{"externalOrderId":"it-order-123","sku":"BOOK-1","quantity":2}
```

Sample response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /orders/67b4a9df-2480-47d0-a5c2-9d31523a0999

{"orderId":"67b4a9df-2480-47d0-a5c2-9d31523a0999","status":"PENDING"}
```

`202 Accepted` here expresses that the server accepted and recorded the request, while the reservation workflow may continue later. Another system might return 201 or 200 per its contract; tests must verify the API being built rather than imposing an arbitrary status.

## 5. Starting the HTTP server and PostgreSQL Testcontainer

Standard pattern: JUnit Jupiter + Spring Boot Test + PostgreSQL Testcontainers + `@LocalServerPort` + HTTP client.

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

    @DynamicPropertySource
    static void configureDataSource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate rest;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void serverUsesAllocatedPort() {
        assertThat(port).isGreaterThan(0);
    }
}
```

Full imports, dependencies, domain entities, migrations, and specific configurations are omitted for brevity. The example assumes the Spring Boot application has `@SpringBootConfiguration`, a Servlet web server such as Tomcat, the PostgreSQL driver, and datasource auto-configuration.

**Reading the snippet accurately:**

- `@SpringBootTest(RANDOM_PORT)` initializes the **full ApplicationContext** and a real HTTP server.
- `@LocalServerPort` retrieves the port after the embedded server starts; do not read `port` in a static initializer/`@BeforeAll` assuming it is already ready.
- `@Container static` instructs the Testcontainers Jupiter extension to manage PostgreSQL across the class lifecycle.
- `@DynamicPropertySource` registers suppliers so Spring obtains the URL and credentials provided by the container.
- `TestRestTemplate` is an integration-test HTTP client configured by Spring Boot for `RANDOM_PORT`; relative URLs execute against the context's test server.
- `JdbcTemplate` inspects database state via a query client independent of the request.

If the project has Kafka consumers, scheduled outbox publishers, or an Inventory client initialized on context load, those dependencies also need explicit configuration. Declaring only PostgreSQL above is a **class skeleton example**, not a promise that every full application can start with only one dependency.

### 5.1. Spring TestContext vs. JUnit request thread

JUnit runs test methods on the test thread; the embedded web server handles HTTP requests on its own request thread. `TestRestTemplate` sends requests over a socket to the server; `OrderService` and the transaction manager run on the server thread. This is a fundamental difference from calling `orderService.create(...)` directly from the test.

### 5.2. Targeting the effective endpoint, not hardcoding 8080

Do not write `http://localhost:8080` unless the server is deliberately configured to use that port. With `TestRestTemplate`, relative paths like `/orders` work when Boot auto-configures it for the test web server. With other HTTP clients, assemble the base URL using the **injected port**.

## 6. Sending requests with TestRestTemplate

`TestRestTemplate` is a convenient HTTP client for Spring Boot integration tests. It handles requests and responses against a real server without requiring mock servlets.

JSON request example:

```java
String externalId = "it-" + UUID.randomUUID();

CreateOrderRequest request =
    new CreateOrderRequest(externalId, "BOOK-1", 2);

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("X-Correlation-ID", externalId);

HttpEntity<CreateOrderRequest> entity =
    new HttpEntity<>(request, headers);

ResponseEntity<CreateOrderResponse> response = rest.exchange(
    "/orders",
    HttpMethod.POST,
    entity,
    CreateOrderResponse.class
);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.ACCEPTED);
assertThat(response.getBody()).isNotNull();
assertThat(response.getBody().orderId()).isNotNull();
```

Here `CreateOrderRequest`/`CreateOrderResponse` are hypothetical domain types. If DTOs use Java records, the project's Jackson configuration must support them. Requests explicitly set `Content-Type: application/json` and `Accept: application/json`, helping surface JSON conversion or content-negotiation errors.

### 6.1. TestRestTemplate and 4xx/5xx responses

`TestRestTemplate` is designed to be test-friendly: it normally **does not throw an exception purely on receiving HTTP 4xx/5xx**, unlike `RestTemplate` or `RestClient.retrieve()` defaults with different status handling. As a result, you receive a `ResponseEntity` and can assert both status and error body.

However, transport failures such as DNS failure, connection refused, or read timeout can still throw exceptions. Distinguish "the server returned a valid error status" from "the client never received an HTTP response".

Example:

```java
HttpEntity<String> request = new HttpEntity<>(
    "{\"externalOrderId\":\"it-1\",\"quantity\":2}",
    jsonHeaders()
);

ResponseEntity<String> response = rest.exchange(
    "/orders",
    HttpMethod.POST,
    request,
    String.class
);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.BAD_REQUEST);
assertThat(response.getBody()).contains("sku");
```

`jsonHeaders()` is an illustrative helper setting `Content-Type/Accept` per contract. In real tests, external IDs should also be unique to avoid colliding with other tests' data.

## 7. Using RestClient when you want direct control over the HTTP client

If the application uses Spring `RestClient`, tests can also create a dedicated instance once `@LocalServerPort` has a value:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderRestClientIT {

    @LocalServerPort
    int port;

    RestClient client;

    @BeforeEach
    void createHttpClient() {
        client = RestClient.builder()
            .baseUrl("http://localhost:" + port)
            .build();
    }

    @Test
    void canReadUnknownOrderAsHttpResponse() {
        UUID missingId = UUID.randomUUID();

        ResponseEntity<String> response = client.get()
            .uri("/orders/{id}", missingId)
            .exchange((request, httpResponse) ->
                ResponseEntity.status(httpResponse.getStatusCode())
                    .headers(httpResponse.getHeaders())
                    .body(new String(
                        httpResponse.getBody().readAllBytes(),
                        StandardCharsets.UTF_8
                    ))
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.NOT_FOUND);
    }
}
```

This example demonstrates handling the response **directly inside `exchange`**, rather than calling `retrieve()`, which can throw `RestClientResponseException` on 4xx/5xx. The snippet requires Java 9+ for `readAllBytes()` and appropriate imports. `OrderRestClientIT` still needs the required full-context dependencies configured just like the other examples.

You can use `retrieve().onStatus(...)` with a policy-specific error handler, or test `RestClient.retrieve()` exception mapping as a separate contract. **Do not write tests expecting `ResponseEntity<ErrorDto>` from `retrieve()` on 400 without configuring status handling.**

### 7.1. Choosing an HTTP client

| Client | Strengths | Things to watch |
| --- | --- | --- |
| `TestRestTemplate` | Boot-configured for the test server; easy 4xx/5xx assertions | Specific to Spring Boot Test; semantics differ from `RestClient.retrieve()` |
| `RestClient` | Fluent synchronous client; can reuse the app's request factory | Configure base URL yourself; error handler may throw exceptions |
| Java `HttpClient` | JDK API, tests HTTP socket independently of Spring | Handle JSON, redirects, timeouts, and headers manually |
| `WebTestClient` | Fluent assertions; can bind to a running server | Ensure it binds to the **real server URL**, not just the application context |
| `MockMvc` | Fast, MVC diagnostics, no socket needed | Does not prove HTTP listener, TLS, or TCP |

Within a suite, pick clients aligned with the goal: to test the **inbound HTTP protocol**, a client independent of server implementation details is helpful; when testing the application's own `RestClient`, use the production client construction/configuration.

## 8. Happy path: POST succeeds and data is actually committed

When testing that `POST /orders` returns 202, asserting only status and body proves only the HTTP layer. For HTTP → service → PostgreSQL scope, verify the rows **have been committed**.

```java
@Test
void givenValidOrder_whenPostingHttp_thenOrderAndOutboxAreCommitted() {
    String externalId = "it-" + UUID.randomUUID();

    CreateOrderRequest payload =
        new CreateOrderRequest(externalId, "BOOK-1", 2);

    ResponseEntity<CreateOrderResponse> response = rest.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(payload, jsonHeaders()),
        CreateOrderResponse.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.ACCEPTED);
    assertThat(response.getBody()).isNotNull();
    UUID orderId = response.getBody().orderId();

    Integer orders = jdbc.queryForObject(
        "SELECT count(*) FROM orders WHERE id = ?",
        Integer.class,
        orderId
    );
    Integer outboxEvents = jdbc.queryForObject(
        "SELECT count(*) FROM outbox_events WHERE aggregate_id = ?",
        Integer.class,
        orderId.toString()
    );

    assertThat(orders).isEqualTo(1);
    assertThat(outboxEvents).isEqualTo(1);
}
```

The `aggregate_id` column, statuses, types, and response contract are **assumed**. Projects must adapt the SQL to their real schema; if the outbox publisher deletes events immediately after publishing, either disable the publisher outside test scope **or** assert appropriate event/ledger evidence instead of counting rows that may have been cleaned up. Do not disable the publisher in a full-flow test meant to verify Kafka.

**Why can commits be verified here?** When a synchronous HTTP response returns after the service transaction completes, querying from the test thread via `JdbcTemplate` in a separate transaction or auto-commit mode observes committed data. However, if the application returns 202 **before** writing to the DB, use Awaitility and identify the commit point per contract. Do not assume transactions always finish before the HTTP response in every architecture.

### 8.1. If the contract uses 201 Created and Location

For a synchronous resource-creation API, another contract might assert:

```java
assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.CREATED);
URI location = response.getHeaders().getLocation();
assertThat(location).isNotNull();
assertThat(location.getPath()).startsWith("/orders/");
```

Do not apply 201/Location assertions to an API intentionally returning 202 for an asynchronous workflow. Pick one consistent contract and verify status, URL, body, and DB state accordingly.

## 9. Negative path: HTTP validation and zero side effects

An invalid request must not create an order, outbox event, or unintended external reservation.

```java
@Test
void givenMissingSku_whenPostingHttp_thenReturns400WithoutPersisting() {
    String externalId = "it-" + UUID.randomUUID();
    String body = """
        {"externalOrderId":"%s","quantity":2}
        """.formatted(externalId);

    HttpEntity<String> request = new HttpEntity<>(
        body,
        jsonHeaders()
    );

    ResponseEntity<String> response = rest.exchange(
        "/orders",
        HttpMethod.POST,
        request,
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.BAD_REQUEST);

    Integer count = jdbc.queryForObject(
        "SELECT count(*) FROM orders WHERE external_order_id = ?",
        Integer.class,
        externalId
    );
    assertThat(count).isZero();
}
```

This example assumes the controller applies `@Valid` or a validation policy rejecting a missing `sku`. Java text blocks and `String.formatted` require a modern Java version. To make it stronger, assert the error code, field path, and `Content-Type` of the error response (for example `application/problem+json` if the API uses Problem Details).

**Do not assert only 400.** If the service saves the order first and throws a validation exception afterward, the response can still be 400 while leaving the DB dirty. Asserting **zero side effects** is part of the integration contract.

### 9.1. HTTP error matrix to keep separate

| Condition | Typical status if defined by contract | Additional assertions |
| --- | --- | --- |
| Unparseable JSON | 400 | Error schema and no DB write |
| Missing required field | 400 | Field-level error and no DB write |
| Wrong media type | 415 | Service not called / no DB write |
| Unsupported `Accept` | 406 if negotiation fails | Appropriate headers/body |
| Wrong HTTP method | 405 | `Allow` header if present |
| Duplicate business key | 409 in example | No duplicate order or reservation |
| Resource does not exist | 404 | No leakage of internal details |
| Unauthenticated | 401 per security contract | `WWW-Authenticate` if policy requires |
| Insufficient permissions | 403 per security contract | No side effects |

Exact status codes depend on the API contract, security, and exception mapping; for instance, `422 Unprocessable Content` may be chosen for certain semantic validation errors. Do not write tests based on "statuses that sound right in general" without aligning with the service contract.

## 10. Headers, cookies, content negotiation, and encoding

Real HTTP is valuable because it tests traits that never appear when calling a controller as a method:

- `Content-Type`: does the server parse JSON properly and return the right media type?
- `Accept`: what format does the client request, and is the response compatible?
- `Location`: does it point to the exact new resource path?
- `Cache-Control`/`ETag`: do GET responses obey caching policies?
- `Set-Cookie`: do session and cookie attributes match the contract?
- `X-Correlation-ID` or trace headers: are they accepted/propagated as specified?
- UTF-8, Vietnamese characters, Unicode surrogates/escaping: does JSON round-trip preserve data?
- Compression/redirect handling: do server/client behave properly when enabled?

Example:

```java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("X-Correlation-ID", "it-" + UUID.randomUUID());

ResponseEntity<String> response = rest.exchange(
    "/orders",
    HttpMethod.POST,
    new HttpEntity<>(
        "{\"externalOrderId\":\"it-123\",\"sku\":\"SÁCH-1\",\"quantity\":2}",
        headers
    ),
    String.class
);

assertThat(response.getHeaders().getContentType())
    .isCompatibleWith(MediaType.APPLICATION_JSON);
```

This merely illustrates content negotiation/Unicode; do not use a fixed external ID in a suite sharing a DB. For strict testing, verify JSON fields with Jackson/JsonPath instead of comparing raw JSON strings if property order or whitespace is not part of the contract.

### 10.1. Cookies and sessions

An isolated request does not automatically retain cookies across turns. If a test needs session-based authentication or CSRF cookies, the client must have a **cookie store** or extract `Set-Cookie` and send `Cookie` back in the next request. Do not assume `TestRestTemplate` always reuses sessions/cookies like a browser; configure the request factory/cookie handling or use a client built for that scenario.

When responses include `HttpOnly`, `Secure`, `SameSite`, or `Path`, assert according to the contract and runtime environment (HTTP and HTTPS handle cookies differently). Do not remove authentication filters merely because replicating a login session in an HTTP client takes extra setup.

### 10.2. Redirects

Some HTTP clients automatically follow 3xx responses depending on configuration. If you need to prove an exact `302`/`307` or `Location`, **disable auto-follow redirects** or use a client/request factory that returns the initial 3xx response. If the test only cares about the final outcome, following redirects is another choice, but state the verified boundary explicitly.

## 11. Security: real requests do not use the test thread's security context

An important trap: `@WithMockUser` from Spring Security Test can work with `MockMvc`, but with an HTTP client over a real socket, authentication must be presented through **the mechanism the server reads from HTTP requests**.

The test thread and server request thread have different `SecurityContext`s. Do not assume `@WithMockUser` on a JUnit method authenticates HTTP requests inside the server.

| Production mechanism | How to test on a real port |
| --- | --- |
| Bearer JWT | Send `Authorization: Bearer <test-token>` valid for the test environment's issuer/key |
| HTTP Basic | Client sends Basic auth against a test user store, never production accounts |
| Session/cookie | Perform login/test token flow, then send cookie and CSRF token properly |
| mTLS | Configure client certificate and server trust policy, send real HTTPS request |
| API key | Send header/key issued for the test environment |

If the scope is validation unrelated to security, you may configure a test-only security policy, but must state that the test **does not verify authentication**. If the scope is authentication/authorization, keep filters active and test both positive and negative paths with appropriate test identities.

### 11.1. HTTP bearer header example

```java
HttpHeaders headers = jsonHeaders();
headers.setBearerAuth(testJwtFor("customer-it-001"));

ResponseEntity<String> response = rest.exchange(
    "/orders",
    HttpMethod.POST,
    new HttpEntity<>(validOrderRequest(), headers),
    String.class
);
```

`testJwtFor` is a **hypothetical** helper producing a valid token via a test identity provider or test signing key configured for the app; it is not a built-in Spring API. Never hardcode production tokens or disable signature verification just to let requests through. With JWTs, you may need to configure a test issuer/audience/JWK set so the server still executes the real security filter chain.

## 12. Transaction boundary: why `@Transactional` on the test is not enough

A common misconception: putting `@Transactional` on an HTTP integration test and expecting Spring to roll back everything created by `POST /orders` once the method finishes.

That is **not true** for an HTTP server request running on another thread.

```mermaid
sequenceDiagram
    participant T as JUnit test thread
    participant S as HTTP server thread
    participant DB as PostgreSQL
    T->>T: test-managed transaction (if any)
    T->>S: POST /orders over TCP
    S->>DB: BEGIN service transaction
    S->>DB: INSERT orders + outbox
    S->>DB: COMMIT
    S-->>T: HTTP 202
    T->>DB: SELECT committed state
    T->>T: rollback test transaction
    Note over T,DB: Rolling back test thread does not roll back server COMMIT
```

With `@DataJpaTest` or synchronous service tests running on the test thread, the test-managed transaction can wrap operations and Spring TestContext typically rolls back by default. But when requests cross a socket, application transactions open and commit on the **server thread**. Kafka listeners and schedulers also have their own transactions.

Therefore, for HTTP integration:

1. Generally **do not put `@Transactional` on test methods** unless there is a special reason, to avoid reading stale cache state or inconsistent snapshots.
2. Generate a unique `externalOrderId` per test instead of sharing keys.
3. Verify both the response and DB state after a defined commit point.
4. Clean up committed data via targeted cleanup or a dedicated database/schema.
5. If the service returns 202 before async processing, use bounded polling to await the final state.

### 12.1. Do not confuse flush with commit

`repository.saveAndFlush(order)` inside a test transaction sends SQL to the DB and can trigger constraints. It **does not mean** the transaction has committed. For HTTP endpoints, commit evidence should be read from a data source outside the creating transaction or verified via an independent HTTP GET workflow.

### 12.2. Do not turn data cleanup into the main hazard

If a test sends an HTTP request successfully and then runs an unconditional `DELETE FROM orders`, it can delete data in use by another test, especially when CI runs in parallel. Clean up only resources owned by that test, along with related outbox rows, retry states, and external stub effects.

## 13. HTTP 202 and asynchronous workflows: accepted is not confirmed

In the Order flow, a `202 Accepted` response may only prove the server **recorded the request**, while the outbox publisher, Kafka consumer, and Inventory run afterward. A test asserting only HTTP 202 does not fully verify API → DB → Kafka → external dependency interactions.

Two-stage diagram:

```mermaid
sequenceDiagram
    participant T as JUnit HTTP client
    participant API as Order HTTP server
    participant DB as PostgreSQL
    participant K as Kafka
    participant I as Inventory HTTP stub
    T->>API: POST /orders
    API->>DB: INSERT order PENDING + outbox / COMMIT
    API-->>T: 202 Accepted + orderId
    DB->>K: Outbox publisher sends order.created
    K->>I: Consumer calls POST /reservations
    I-->>K: 200 RESERVED
    K->>DB: UPDATE order CONFIRMED / COMMIT
    T->>API: GET /orders/{id} (poll)
    API-->>T: 200 + CONFIRMED
```

To test the entire flow, a test should have two groups of assertions:

- **Inbound HTTP:** POST accepts the payload, returns status/body/headers per contract, and creates the right business identifier.
- **Final post-conditions:** the order reaches the expected terminal state, events are not misprocessed, and idempotency/side effects hold.

### 13.1. Waiting via HTTP GET instead of querying the database directly

If you want to test from the **API consumer** perspective, polling a real GET endpoint makes sense:

```java
@Test
void givenInventoryAccepts_whenPostingOrder_thenEventuallyConfirmed() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeInventoryAcceptsReservation(externalId);

    ResponseEntity<CreateOrderResponse> created = rest.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(
            new CreateOrderRequest(externalId, "BOOK-1", 2),
            jsonHeaders()
        ),
        CreateOrderResponse.class
    );

    assertThat(created.getStatusCode())
        .isEqualTo(HttpStatus.ACCEPTED);
    UUID orderId = Objects.requireNonNull(
        created.getBody()
    ).orderId();

    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(250))
        .untilAsserted(() -> {
            ResponseEntity<OrderView> current = rest.getForEntity(
                "/orders/{id}",
                OrderView.class,
                orderId
            );

            assertThat(current.getStatusCode())
                .isEqualTo(HttpStatus.OK);
            assertThat(current.getBody()).isNotNull();
            assertThat(current.getBody().status())
                .isEqualTo("CONFIRMED");
        });
}
```

`arrangeInventoryAcceptsReservation`, `CreateOrderRequest`, `CreateOrderResponse`, and `OrderView` are illustrative helpers/types; implement them per the project's contract. The test must genuinely enable the publisher, consumer, Kafka Testcontainer, and Inventory stub in the right places. If you only want to test API/DB, write a separate narrower-scoped test.

**Why use Awaitility?** It waits for an **observable condition** within a time limit instead of sleeping a fixed number of seconds and guessing the consumer finished. The max wait must reflect retry/CI policies; do not raise it to infinity to mask connection bugs or deadlocks.

### 13.2. Race when publishing events before the consumer is ready

The broker having started does not mean the Kafka listener has subscribed or received partition assignments. If a test emits an event too early and the consumer uses an unsuitable offset policy, an event may not be processed as expected by the test.

Make sure to:

1. Wait for topics to exist/be ready and listeners to start via the framework's mechanisms.
2. When necessary, confirm consumer assignment/readiness signals before publishing.
3. Use properly isolated topics/groups/event IDs to avoid offsets from other tests.
4. Check business state after commit rather than merely counting `send` calls.

A `PENDING` order status immediately after POST is not necessarily a bug if the contract allows an asynchronous workflow.

### 13.3. Do not overuse polling

An HTTP validation error test expected to return 400 synchronously should not use Awaitility to wait for 400. Conversely, a consumer with legitimate retries and backoff should not be asserted `CONFIRMED` immediately after POST. Classify what is **synchronous** and what is **eventually consistent** before writing assertions.

## 14. External HTTP dependency: real inbound server, real outbound Inventory

A full integration test can involve two separate HTTP paths:

1. **Inbound:** JUnit client → Order Spring Boot embedded server on a real port.
2. **Outbound:** Order HTTP client → Inventory HTTP stub server on a real port.

If you use `MockRestServiceServer` for outbound, the test still has real inbound HTTP, but **has not verified the outbound client's socket**. That may be the right choice for a given scope; describe it accurately so the two are not conflated.

### 14.1. WireMock Testcontainer for Inventory

An illustrative setup:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class OrderWithInventoryHttpIT {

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
    static void endpoints(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.datasource.url",
            POSTGRES::getJdbcUrl
        );
        properties.add(
            "spring.datasource.username",
            POSTGRES::getUsername
        );
        properties.add(
            "spring.datasource.password",
            POSTGRES::getPassword
        );
        properties.add(
            "inventory.base-url",
            () -> "http://" + INVENTORY.getHost()
                + ":" + INVENTORY.getMappedPort(8080)
        );
    }

    @LocalServerPort int serverPort;
}
```

`inventory.base-url` is an **assumed** property actually bound by the Order HTTP client. Testcontainers `getHost()` and `getMappedPort(8080)` apply when **the Order app runs on the host JVM**. If the Order app runs inside another container, it needs an endpoint/alias **on the Docker network**, not automatically the host-mapped URL.

The snippet above only declares infrastructure. To test the workflow, the test must configure WireMock mappings before POST and inspect the request journal afterward. Use a unique external ID per case, reset mappings/scenario state when sharing a server, and manage the publisher/consumer.

### 14.2. Injecting faults at the right layer

| Failure to simulate in Inventory | How to produce it | What the inbound HTTP test should observe |
| --- | --- | --- |
| Inventory returns 200 + valid body | WireMock 200 response | Order eventually `CONFIRMED` |
| Inventory returns 503 | Stub `503 Service Unavailable` | Retries per policy; order not falsely confirmed |
| Inventory returns 200 + invalid JSON | Stub malformed body | Client classifies parse error; state remains consistent |
| Inventory responds slowly | Stub response delay > read timeout | Bounded timeout/retry |
| TCP reset | Fault proxy/Toxiproxy or server closes socket | Connection exception classified; not treated as HTTP 503 |
| DNS fails to resolve | Configure unresolvable endpoint where client runs | DNS error; do not expect an HTTP response status |
| Untrusted TLS certificate | HTTPS stub with untrusted test CA | TLS handshake fails; do not disable verification |

A WireMock returning 503 **does not test** connection refused, DNS failures, or TCP resets. Use an appropriate fault model if networking is the goal.

### 14.3. How does a stub differ from a production API?

An HTTP stub provides controlled faults and request journals, yet may not fully simulate authentication, DNS, TLS, rate limiting, or real Inventory side effects. If interoperability with a provider is a major goal, add contract tests or tests against an authorized provider environment. Do not accidentally hit production sandboxes or use real API keys.

## 15. Testing idempotency over real HTTP

A client may resend `POST /orders` if a response is lost. With `externalOrderId` or `Idempotency-Key`, the application needs a clear policy:

- Return the same resource/result for an identical duplicate request; or
- Return a defined business conflict error; or
- Apply specific rules when a different payload reuses the same key.

Tests must assert **the outcome after both requests**, not only the second request's status.

```java
@Test
void givenSameKey_whenPostingTwice_thenDoesNotCreateDuplicateOrder() {
    String externalId = "it-" + UUID.randomUUID();
    CreateOrderRequest payload =
        new CreateOrderRequest(externalId, "BOOK-1", 2);

    ResponseEntity<String> first = rest.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(payload, jsonHeaders()),
        String.class
    );
    ResponseEntity<String> second = rest.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(payload, jsonHeaders()),
        String.class
    );

    assertThat(first.getStatusCode())
        .isEqualTo(HttpStatus.ACCEPTED);
    assertThat(second.getStatusCode())
        .isIn(HttpStatus.ACCEPTED, HttpStatus.CONFLICT);

    Integer count = jdbc.queryForObject(
        "SELECT count(*) FROM orders WHERE external_order_id = ?",
        Integer.class,
        externalId
    );
    assertThat(count).isEqualTo(1);
}
```

`isIn(ACCEPTED, CONFLICT)` here merely expresses **two possible policies**; in a real production test, replace it with **a single status matching the contract**. If the application returns the same order ID, assert both the identifier and payload; if it returns 409, assert the error code/conflict reason. Do not leave assertions so loose that they accept conflicting behaviors.

With Kafka at-least-once delivery, verifying idempotency also requires checking for **a single business reservation effect** per operation key, not just counting `orders` rows.

## 16. Real-time responses: HTTP errors and transport errors differ

An HTTP client can encounter three classes of outcomes:

1. **Normal HTTP response:** 200/201/202 with successfully parsed body/headers.
2. **Error HTTP response:** 400/401/403/409/500/503...; the server still speaks HTTP and returns a status.
3. **No valid HTTP response:** connection refused, DNS failure, TLS handshake exception, connect/read timeout, or socket reset.

Thus, a test named `givenServerUnavailable_thenReturns503` makes no sense if you try to **stop the web server**: when no server is listening, the client typically gets connection refused, not HTTP 503. To test a controller returning 503, the server must **be running**, and a handler/filter/gateway must actively return 503 per contract.

### 16.1. Inspecting errors through observable endpoints

Example with global API error handling:

```json
{
  "code": "ORDER_VALIDATION_FAILED",
  "message": "Invalid order request",
  "details": [
    {"field": "sku", "reason": "must not be blank"}
  ],
  "correlationId": "it-order-123"
}
```

When asserting, separate the elements:

- HTTP status: `400`.
- Media type: `application/json` or `application/problem+json` per contract.
- Error code: stable and meaningful to clients.
- Details: contains accurate field path/rule, avoiding list-order dependency when unnecessary.
- Correlation ID: supplied by client or server per policy, returned/logged properly.
- No leakage of stack traces, passwords, SQL queries containing sensitive data, or internal exception details.

Do not merely use `contains("error")` on the raw body when the API has a clear JSON schema. Use Jackson or JSON assertions to check fields and avoid failures due to whitespace/ordering.

### 16.2. Timeout testing requires client-side timeouts

If the HTTP client does not configure suitable connect/read timeouts, a "slow server" test can hang for a long time and block CI. Set deliberate timeouts, simulate an appropriate delay, and assert the error type/behavior rather than asserting "exactly 500 ms" on runners with scheduling jitter.

When an application returns `202` and processes asynchronously, do not use the HTTP client's network timeout as the workflow completion criterion: HTTP response timeout and workflow timeout are two different concepts.

## 17. Web server readiness and bind addresses

Spring Boot `RANDOM_PORT` starts the web server when the ApplicationContext is ready during bootstrap. However, if the app has startup listeners, async initialization, or external dependencies that are not ready, an initial request can fail even after the port is bound. Tests should:

- Ensure Testcontainers dependencies have passed appropriate wait strategies before the context uses them.
- For databases, ensure migrations/schema are ready, not only that the TCP port is open.
- For Kafka, consider consumer readiness/assignment separately if the workflow depends on it.
- If the API exposes a readiness endpoint, you can check it per contract before workflows requiring higher readiness.
- Avoid `Thread.sleep(5000)` in place of observable conditions.

### 17.1. Which port is injected?

`@LocalServerPort` targets the application's HTTP server port in the corresponding web environment. If Spring Boot manages **management/actuator endpoints on a separate port**, the management address/port may need a separate annotation/property. Do not assume one port serves both application and management endpoints when configured separately.

### 17.2. `localhost` is only valid when the client runs on the host JVM

When JUnit and the embedded server share the host:

```text
JUnit HTTP client (host JVM) --> http://localhost:<@LocalServerPort>
```

When the application runs in a separate Docker container:

```text
JUnit on host --> http://<dockerHost>:<mappedHostPort>
Other container on same network --> http://<serviceAlias>:<containerPort>
```

Do not use `localhost` inside an application container to call a PostgreSQL container: `localhost` belongs to the **app container's** network namespace, not the DB's. Similarly, when Testcontainers runs with a remote Docker daemon, the host for reaching mapped ports may not be `localhost`; use `container.getHost()` and `getMappedPort(...)`.

### 17.3. HTTP and HTTPS are two different test levels

A test hitting `http://localhost:<port>` proves the HTTP socket, but **does not verify TLS**. If you need to test TLS termination, certificate chains, SANs, client truststores, or mTLS, run an HTTPS server/test proxy and let the real client verify certificates. Never disable hostname verification just to turn an HTTPS test green.

## 18. Fixtures, cleanup, and safe parallel execution

Testing over real HTTP is often where data outlives the test method: requests commit, scheduled publishers keep running, and Kafka consumers may update the DB **after** the response returns.

A solid fixture design distinguishes:

| Resource | How created | How isolated | Risk if shared |
| --- | --- | --- | --- |
| `externalOrderId`, `eventId` | Generate UUID per test | Unique key | Duplicate keys, reading wrong order |
| PostgreSQL rows | POST or deliberate setup | Dedicated schema/DB or cleanup by ID | Another test deletes the row |
| Outbox records | Service transaction | By aggregate/event ID | Publisher processes after teardown |
| Kafka topic/group | Infrastructure setup | Scoped per suite or per test as needed | Old messages, wrong offsets, cross-reading consumers |
| Inventory WireMock | Per-test setup | Dedicated server or reset mappings/scenarios/journal | 503→200 test affected by stale state |
| Redis/cache | Isolated setup | Key prefixes / separate instance | Cache hits, rate-limit state |
| Spring singletons | Context startup | Separate context/bean state or controlled reset | Residual circuit breaker or in-memory cache |
| HTTP session/cookie | Client login/setup | Separate client cookie jar | Tests accidentally reuse sessions |

### 18.1. Cleaning up at the right time

Do not delete the order right after receiving 202 if you are testing eventual consumer completion. Follow this order:

1. Send the request with a unique business key.
2. Wait for the workflow to reach the asserted state or recorded error state.
3. Verify the final outcome via HTTP GET or committed DB read.
4. Ensure publishers/consumers/retry jobs are no longer operating on that key or are isolated.
5. Clean up by exact ID, or let a disposable database/container be destroyed when the suite finishes.

In parallel runs, `TRUNCATE orders` inside `@AfterEach` can wipe rows used by another test. Key-scoped cleanup or schema/database-level isolation is usually safer.

### 18.2. Spring context caching is also shared state

If multiple test classes share equivalent context configurations, Spring may reuse the ApplicationContext. A singleton `DataSource` or HTTP client pointing to a stopped container's URL/port is a common failure. Ensure:

- Shared containers live at least as long as the shared context; **or**
- Create a fresh context when each class needs its own container/endpoint, e.g. with deliberate `@DirtiesContext`.

Do not overuse `@DirtiesContext` since it increases startup time. Yet never rely on context caching as an excuse for tests depending on data from a previous class.

## 19. Designing reliable CI for HTTP over a real port

A CI workflow should maintain these properties:

| Item | Expectation | How to verify |
| --- | --- | --- |
| Port | Dynamically allocated, never hardcoded 8080 | `RANDOM_PORT` and `@LocalServerPort` |
| Runtime | Embedded server starts inside test process | Test successfully sends real HTTP requests |
| Database | Matching PostgreSQL version/schema | Testcontainers, migrations, and DB assertions |
| Messaging | Real Kafka if required by scope | Broker endpoint, consumer assignment, eventual state |
| External API | Controlled stub | Request journal, response/failure scenarios |
| Test profile | Does not connect to production/staging | Effective properties, allowlisted endpoints |
| Fixtures | Independent of prior orders/events | Unique business keys, repeatable/reordered runs |
| Parallelism | No conflicting shared mutable state | Topic/group/schema/stub isolation |
| Resource cleanup | No leaked containers/processes/ports | Teardown, clean runner state |
| Failure diagnostics | Includes HTTP status, correlation ID, DB state | Test reports, sanitized logs, container logs |

### 19.1. Do not "reduce CI errors" by dropping real boundaries

A test named `CreateOrderHttpIT` switched from `RANDOM_PORT` to `MockMvc` just to run faster has **changed its verification scope**. That can be reasonable when intentionally split into `CreateOrderWebMvcTest`, but keep tests that genuinely require HTTP sockets, filter chains, and server-thread transactions.

Similarly, do not replace PostgreSQL Testcontainers with H2 when PostgreSQL-specific transactions, constraints, or SQL matter; do not replace a Kafka broker with a mock when consumer groups and event delivery matter.

### 19.2. Capturing diagnostic trails for investigation

When a test fails, useful information includes:

- Test name showing condition → interaction → expected result.
- Application server port; client type and effective URL (sanitized).
- HTTP method, path, status, content type, correlation ID, and response error code.
- Related PostgreSQL transaction/row state; orderId/externalOrderId/eventId.
- Kafka topic, group, offset if applicable; readiness and retry/dead-letter state.
- WireMock request journal and scenario state if Inventory is stubbed.
- Container lifecycle, Spring context ID, or signs of a datasource pointing to an old port.

Never dump DB passwords, bearer tokens, session cookies, or real PII into CI logs. A real-HTTP test failure is much harder to diagnose if it only prints "expected 202 but was 500" without the error body.

## 20. Suggested scenario matrix for an HTTP integration test suite

| ID | Given | When via real HTTP client | Then observable |
| --- | --- | --- | --- |
| `HTTP01` | Valid order creation JSON | POST /orders | Right status/body, order/outbox per contract |
| `HTTP02` | Missing SKU | POST /orders | 400, field error, no order in DB |
| `HTTP03` | Non-positive quantity | POST /orders | 400, zero side effects |
| `HTTP04` | Unparseable JSON | POST /orders | 400, error schema, no DB write |
| `HTTP05` | Wrong Content-Type | POST /orders | 415 if defined by contract/framework |
| `HTTP06` | Incompatible Accept | POST/GET | 406 if content negotiation fails |
| `HTTP07` | Nonexistent ID | GET /orders/{id} | 404 and matching error body |
| `HTTP08` | Duplicate external ID | POST twice | Idempotency/conflict policy, single record |
| `HTTP09` | Missing token | POST protected endpoint | 401, no mutation |
| `HTTP10` | Token lacks permission | POST protected endpoint | 403, no mutation |
| `HTTP11` | Valid permissions | POST protected endpoint | Request passes filters, creates order per contract |
| `HTTP12` | Inventory returns success | POST then poll GET | Order eventually CONFIRMED |
| `HTTP13` | Inventory temporary 503 | POST then poll GET/DB | Retries and state follow policy |
| `HTTP14` | Inventory returns bad body | POST then inspect state | Does not falsely confirm success |
| `HTTP15` | Kafka consumer not ready yet | Start/publish per workflow | Test awaits assignment; no lost event from race |
| `HTTP16` | Outbox write fails | POST /orders | Error response per contract, no partial commit |
| `HTTP17` | Unicode in SKU/note | POST then GET | Values not corrupted by encoding |
| `HTTP18` | Request carries correlation header | POST /orders | Propagated/traced per contract |
| `HTTP19` | Application uses sessions | Login then POST | Valid cookie/CSRF flow |
| `HTTP20` | Multi-class/parallel execution | Send requests with unique IDs | No port clashes, no cross-reading data |

Not every API needs to implement the entire matrix. Select cases matching the real contract and module boundaries; prioritize a few deep tests proving commits and side effects over simply multiplying tests that only assert status codes.

## 21. Troubleshooting workflow for HTTP integration tests

```mermaid
flowchart TD
    A["HTTP integration test fails"] --> B{"Did HTTP client get a response?"}
    B -->|No| C["Check host/port, server bind, TLS, DNS, timeout"]
    B -->|Yes| D{"Is HTTP status right?"}
    D -->|No| E["Check filters/security, MVC, JSON, advice, route"]
    D -->|Yes| F{"Are response headers/body right?"}
    F -->|No| G["Check converters, content negotiation, serialization"]
    F -->|Yes| H{"Are data/side effects right?"}
    H -->|No| I["Check commit, fixtures, Kafka, retries, background jobs"]
    H -->|Yes| J["PASS within defined scope"]
```

### Failure A: Connection refused on localhost:8080

You used `@SpringBootTest(RANDOM_PORT)` while the HTTP client hardcoded 8080. Replace it with the port obtained via `@LocalServerPort`, or use `TestRestTemplate` configured by Boot for the test server.

If the client runs **inside another container**, `localhost` does not point to the Spring Boot server container. Use the network alias/port suitable for where the client runs.

### Failure B: HTTP 404 even though the route exists

Check the request path, `server.servlet.context-path`, `spring.mvc.servlet.path`, version prefix, HTTP method, controller mappings, and the host/port being called. A route enabled only under a different profile may also be absent in the test context.

Do not just increase timeouts: HTTP 404 is a valid response; check the routing contract.

### Failure C: HTTP 401/403 when expecting 400

The request was rejected by the filter chain/security before validation. Over a real HTTP socket, `@WithMockUser` on the test thread normally does not authenticate the server thread. Supply proper test credentials/tokens/cookies, or intentionally define a separate MVC test scope that excludes security.

### Failure D: HTTP 415 when expecting 202

The client omitted `Content-Type: application/json` or used a media type unsupported by the server. Set the proper header and inspect the actual Spring MVC converters.

### Failure E: HTTP 202 but no order in DB

Check the contract and commit timing: the service may write asynchronously; `@Transactional` may have rolled back on an exception; the test may be querying the wrong database or schema; or a consumer/worker may have modified the row. Inspect the effective datasource URL, migrations, transaction logs, and row state by external ID.

If the contract requires committing before 202, a missing row right after the response is a bug to fix. If the contract permits deferred processing, use bounded polling.

### Failure F: Kafka consumer does not run or runs too early

Check the broker bootstrap URL, advertised listeners, topic/group, offset policy, listener assignment, and whether the publisher is enabled. HTTP 202 does not prove the event was processed. Do not use a fixed `Thread.sleep` instead of readiness checks.

### Failure G: Second test class fails on datasource

Spring TestContext cache may reuse a `DataSource` pointing to a stopped container's mapped port. Align context/container lifecycles or create a separate context. Do not try to fix this by increasing connection timeouts.

## 22. Practical exercises

### Exercise A — Converting MockMvc to a real-socket test

Given a `@WebMvcTest` verifying that `POST /orders` returns 400 when `sku` is missing, write an additional test that:

1. Uses `@SpringBootTest(webEnvironment=RANDOM_PORT)`.
2. Injects `@LocalServerPort` and `TestRestTemplate`.
3. Sends the JSON body over a real HTTP socket.
4. Asserts status/body/content type.
5. Verifies the database has no corresponding order, using an isolated fixture key.

Explain **what new things are verified**: server listener, servlet request thread, and real context wiring; and **what remains unverified** if Kafka is disabled.

### Exercise B — Commit and rollback over HTTP

Create two scenarios:

- Success: order and outbox commit in the same transaction.
- Failure: outbox insert fails, and the order is not committed either.

Check both the response and committed database state via an independent `JdbcTemplate`/GET without relying on `@Transactional` on the JUnit method. Isolate data, actively control background publishers, and state the PASS criteria clearly.

### Exercise C — 202 then polling until CONFIRMED

Combine PostgreSQL + Kafka Testcontainers + Inventory WireMock:

1. HTTP client `POST /orders` receives 202 and `orderId`.
2. Inventory stub receives `POST /reservations` and returns a valid reservation.
3. Consumer processes the event and the order transitions to `CONFIRMED`.
4. HTTP client polls `GET /orders/{id}` over the real port until the terminal state.
5. Verify idempotency key or business effect if the event is replayed.

In this test, do not mock the entire `OrderService` or disable the Kafka consumer and still call it full-flow integration.

### Exercise D — Distinguishing error responses from network failures

Design two separate tests:

- Running server returns HTTP 503 matching the error contract; client receives `ResponseEntity` and asserts 503.
- Server is not listening or a fault proxy cuts the socket; client hits connection refused/reset with no HTTP status.

Explain why the two outcomes require different assertion styles and fault setups.

### Self-check questions

1. Does `@SpringBootTest` without specifying `webEnvironment` guarantee a real HTTP server socket?
2. Why is `@LocalServerPort` better than hardcoding `localhost:8080`?
3. Which parts does `MockMvc` verify similarly to real HTTP, and which parts does it not verify?
4. Why is `TestRestTemplate` helpful when asserting HTTP 400/500 statuses?
5. When using `RestClient.retrieve()`, what can happen before you receive a `ResponseEntity` for HTTP 404?
6. Does `@Transactional` on a test method roll back commits made by the HTTP server thread? Why?
7. Does an HTTP 202 response prove the Kafka consumer has processed the order?
8. Why does `@WithMockUser` on a test method not automatically authenticate requests sent over a socket?
9. When does a test need real WireMock/Toxiproxy instead of `MockRestServiceServer`?
10. Why must you reset WireMock scenarios and isolate the database/Kafka when running in parallel?

## 23. Pre-merge checklist

- [ ] Test uses `RANDOM_PORT` when the goal is a real HTTP socket, not mistakenly `MOCK`.
- [ ] HTTP client calls the allocated port; 8080 is never hardcoded.
- [ ] Client handles 4xx/5xx according to the semantics of the library in use.
- [ ] Requests test method/path/headers/JSON/body per the real contract.
- [ ] Response assertions cover status, content type, headers, and JSON contract when needed.
- [ ] Security filters/authentication/CSRF run at the right scope; JUnit thread security context is not confused with server auth.
- [ ] Test does not stop at asserting 202, and includes DB commit/outbox evidence when that is the goal.
- [ ] For async workflows, terminal state is awaited with Awaitility or bounded polling.
- [ ] PostgreSQL/Kafka and external stubs connect via test endpoints, never production/staging.
- [ ] WireMock/Toxiproxy inject faults at the right layer: HTTP responses differ from DNS/TCP/TLS failures.
- [ ] `@Transactional` on tests is not relied upon to clean up server-thread committed side effects.
- [ ] Fixtures use isolated external IDs/event IDs; cleanup deletes only owned data without touching other tests.
- [ ] Publishers/consumers/schedulers have clear lifecycles and do not write data after teardown.
- [ ] Spring context cache and Testcontainers lifecycles do not retain stopped URLs/ports.
- [ ] CI runners use dynamic ports without depending on pre-running local services.
- [ ] Failure reports/logs include correlation ID, status, and committed state without secrets.
- [ ] Test names reflect actual scope: MVC mock test, HTTP socket IT, or full-flow IT.

## 24. Summary

**Testing via an HTTP client with a server running on a real port** verifies boundaries that direct controller calls or `MockMvc` do not fully cover: sockets, servlet request threads, filter chains, content negotiation, and how business transactions behave on external requests. `@SpringBootTest(webEnvironment=RANDOM_PORT)`, `@LocalServerPort`, and an HTTP client such as `TestRestTemplate` or `RestClient` form the foundation of this approach. Combining them with PostgreSQL/Kafka Testcontainers, controlled HTTP stubs, independent fixtures, and post-commit state polling turns HTTP tests into **meaningful integration evidence**, rather than merely checking that a status code came back as expected. Always define scope clearly, configure endpoints according to where the client runs, and keep tests repeatable on clean CI.
