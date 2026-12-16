# Distinguishing a Mock Web Environment from a Server Running on a Real Port

> **Chapter:** Spring Boot and Test Slices  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **mock HTTP requests/responses inside the JVM** from HTTP requests sent over a **socket to a real server**.
2. Choose properly among `@WebMvcTest`, `@SpringBootTest(webEnvironment = MOCK)`, `RANDOM_PORT`, `DEFINED_PORT`, and `NONE` based on the boundary to be proven.
3. Explain which components actually participate when running `MockMvc`, `TestRestTemplate`, or `WebTestClient`, avoiding treating every HTTP API test as end-to-end.
4. Write tests comparing the same `POST /orders` behavior using MockMvc and a server running on a random port, while PostgreSQL is provisioned with Testcontainers.
5. Design fixtures, transactions, cleanup, test security, and asynchronous handling suited to each execution mode, especially when using Spring TestContext in CI.
6. Avoid overclaiming: a test running a real server does not automatically verify browsers, TLS, load balancers, Kafka, or a real payment service.

## 1. Context: “HTTP tests” have multiple levels of realism

A Spring Boot application receives:

```text
POST /orders
Content-Type: application/json

{"requestId":"it-123","sku":"BOOK-1","quantity":2}
```

A request may pass through filters/security, binding and validation, controller, service, repository, and PostgreSQL. When testing this flow, teams have two common options:

- **Simulating HTTP requests in the JVM:** `MockMvc` creates mock servlet request/response objects and routes them through Spring MVC infrastructure without starting an HTTP socket listening on a port.
- **Sending real HTTP requests:** Spring Boot starts an embedded web server (such as Tomcat/Jetty/Undertow or a reactive server depending on the stack), and a client sends HTTP requests to the port opened by the server.

Both options can test real business logic, real validation, and a real database. The core difference is **whether the network/web server boundary is executed**.

> Do not confuse a “mock HTTP request” with a “mock controller”. MockMvc can invoke **real controllers, filters, services, and repositories**. What gets mocked depends on the test's *Spring context configuration*, not on the name MockMvc.

## 2. Execution Flow Model

```mermaid
flowchart TB
    subgraph MockPath["Mock environment: no HTTP port opened"]
        TestA["JUnit + MockMvc"] -->|"MockHttpServletRequest"| DispatcherA["Spring MVC DispatcherServlet"]
        DispatcherA --> ControllerA["Controller / validation / advice"]
        ControllerA --> ServiceA["Service / repository"]
        ServiceA --> DBA[("Real or fake DB per test config")]
    end
    subgraph PortPath["Real server: opens HTTP port"]
        TestB["JUnit + HTTP client"] -->|"TCP + HTTP to localhost:randomPort"| ServerB["Embedded web server"]
        ServerB --> DispatcherB["Spring MVC DispatcherServlet"]
        DispatcherB --> ControllerB["Controller / validation / advice"]
        ControllerB --> ServiceB["Service / repository"]
        ServiceB --> DBB[("Real or fake DB per test config")]
    end
```

**Similarity:** when using the same full Spring application context, both can invoke real business code and PostgreSQL. **Difference:** the MockMvc path does not go through a real listening socket/container connector; the `RANDOM_PORT` path has a server receiving HTTP requests outside the test method.

Even with `RANDOM_PORT`, requests sent to the server during testing still **do not automatically prove** production load balancers, API gateways, DNS/TLS, or browser-enforced cookie/CORS policies.

## 3. Distinguishing Ways to Start Spring Boot

### 3.1. `@WebMvcTest`: web-layer test slice

`@WebMvcTest(OrderController.class)` loads only the components needed for a **Spring MVC slice**: the selected controller, JSON/binding support, validation, controller advice, MVC-related configuration, and relevant security/filters depending on configuration. It typically does **not** load the application's services, repositories, or data sources in full.

When the controller depends on `OrderService`, you must provide a mock/test bean or import the required configuration. With Spring Framework 6.2+ / Spring Boot 3.4+, `@MockitoBean` is one way to replace a dependency in the context; in older Boot 3.x versions, `@MockBean` is commonly used.

```java
// Structural illustration for Spring Framework 6.2+:
@WebMvcTest(OrderController.class)
class OrderControllerSliceTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;

    // Configure Mockito responses and assert JSON/status from the controller.
    // Do not conclude that SQL, transactions, or the broker were tested.
}
```

Benefits: few beans initialized, fast feedback, focused on routing, binding, validation, filters, and error mapping at the web layer. Limitation: if the repository/service is mocked, a passing test still provides **no evidence** about SQL, transactions, Kafka, or external dependencies.

### 3.2. `@SpringBootTest(webEnvironment = MOCK)`: broad context, simulated web requests

This is the default web mode of `@SpringBootTest`. For servlet applications, Spring initializes a **mock web application context** without running an embedded servlet container on a port. To drive requests with MockMvc, it is usually combined with:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class FullContextMockWebIT {
    @Autowired MockMvc mockMvc;
}
```

Unlike `@WebMvcTest`, this approach can load controllers, services, repositories, security, and full application configuration. If wired to PostgreSQL via Testcontainers without mocking the repository, the test can verify MVC → service → PostgreSQL integration **even without an HTTP socket**.

**Note:** `@SpringBootTest(MOCK)` **does not automatically mean MockMvc is injected**; `@AutoConfigureMockMvc` is the common way to register MockMvc in a Boot test. Nor is there any guarantee that all background jobs and external clients are automatically disabled: each test must configure them appropriately.

### 3.3. `@SpringBootTest(webEnvironment = RANDOM_PORT)`: real server, random port

`RANDOM_PORT` starts a real web server with `server.port=0` so the operating system picks an available port. The test can:

- Inject `TestRestTemplate` in a Spring Boot servlet environment and call relative URLs such as `/orders`.
- Inject `@LocalServerPort int port` to build URLs for an appropriate HTTP client.
- Use `WebTestClient` bound to the **live server** with a real base URL, if the test setup supports it.

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersLiveHttpIT {
    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate http;

    // http.postForEntity("/orders", body, ...);
    // or create a client using "http://localhost:" + port + "/orders"
}
```

This is the right choice when you want to catch bugs related to real network requests, server connectors, HTTP headers/cookies, client/server serialization, and threading differences between the test thread and server threads.

### 3.4. `DEFINED_PORT` and `NONE`

- `DEFINED_PORT` also starts a real web server, but on a configured port (`server.port`) or the default; this can be useful when an external tool requires a known port. It **easily causes port collisions** on developer machines and parallel CI runners, so most integration tests should use `RANDOM_PORT`.
- `NONE` creates a Spring application context **without a web environment**. Suitable when testing only services/repositories/batch jobs that do not need MVC/HTTP; it is not a way to test web APIs.

### Quick Summary Table

| Configuration | Listening HTTP port? | Typical context/beans | Test client | Scope proven |
| --- | --- | --- | --- | --- |
| `@WebMvcTest` | **No** | Web MVC slice, service usually mocked | `MockMvc` | Routing, binding, validation, web advice, loaded filters/security |
| `@SpringBootTest(MOCK)` + `@AutoConfigureMockMvc` | **No** | Broad/full Spring context | `MockMvc` | MVC flow to real service/DB if configured |
| `@SpringBootTest(RANDOM_PORT)` | **Yes** | Spring context + embedded server | `TestRestTemplate` / HTTP `WebTestClient` | HTTP/TCP flow into the server and downstream |
| `@SpringBootTest(DEFINED_PORT)` | **Yes** | Similar to RANDOM_PORT | Real HTTP client | Real HTTP flow, but requires managing a fixed port |
| `@SpringBootTest(NONE)` | **No** | Non-web context | Direct service/repository calls | Integration without the web layer |

The modes above are primarily illustrated on the **Spring MVC servlet stack**. With Spring WebFlux, creating a mock context and test client differs; do not copy MockMvc examples verbatim into a purely reactive WebFlux application.

## 4. What does `MockMvc` simulate and what does it not?

### 4.1. Parts executed for real

With `MockMvc` wired to a Spring MVC application context, the typical execution path passes through:

1. A `MockHttpServletRequest` carrying the HTTP method, path, headers, and body.
2. Servlet filter chains installed for MockMvc, such as Spring Security filters if configured.
3. `DispatcherServlet`, handler mappings, argument resolvers, converters, and validation.
4. Controllers, `@ControllerAdvice`, and exception handling.
5. Services/repositories/DB **if** they are actually loaded and not replaced by test doubles.
6. A `MockHttpServletResponse` to assert status, headers, content, and cookies.

MockMvc is **not** a Mockito mock of the controller. You can test from JSON request to a real repository using `@SpringBootTest(MOCK)` + PostgreSQL Testcontainers.

### 4.2. Parts not verified over a real socket

MockMvc does not make a real TCP connection to an HTTP listener; thus, it does not automatically test:

- Port binding, networking, or whether the server accepts real HTTP connections.
- Connector/container behavior for header limits, request body limits, compression, and protocol errors.
- Real HTTP client interactions with cookie jars, redirects, connection pooling, or socket timeouts.
- Real TLS/HTTPS policies on the server port.
- Reverse proxy, gateway, load balancer, and network path configuration in the deployment environment.

MockMvc can still execute registered security/CORS filters and assert the corresponding headers. However, that **does not mean** a browser has enforced CORS, SameSite, or secure cookie policies. To prove browser behavior, use an appropriate browser/end-to-end level.

### 4.3. `MockMvcBuilders.standaloneSetup(...)` is a different level

`MockMvc` can be built in *standalone* mode from just a few controllers; this does not load full Spring MVC/Security configuration unless explicitly registered. Do not assume every MockMvc test covers filters, exception handlers, and security equally. In Spring configuration integration tests, prefer MockMvc **bound to a WebApplicationContext** via Spring Boot test auto-configuration.

## 5. Example 1 — MockMvc with real PostgreSQL

### 5.1. Assumed contract

For a fair comparison, both examples below share the same contract:

- `POST /orders` accepts JSON containing `requestId`, `sku`, and `quantity`.
- For `quantity > 0` and a new request, the service inserts one row into `orders(request_id, sku, quantity)` and returns `201 Created`.
- The response body has a `requestId` field.
- Flyway/Liquibase or a real migration mechanism has created the table before the test runs.
- No mandatory payment/Kafka calls occur in this scenario; if the real application has background jobs, stubs/dependencies must be provided or disabled via appropriate test configuration.

The example is a **template for a project with a matching API/schema**, not a standalone runnable class without `OrderController`/service/migrations.

### 5.2. The MockMvc test

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderMockMvcIntegrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void createsOrderThroughMockMvcAndPersistsToPostgres() throws Exception {
        String requestId = UUID.randomUUID().toString();

        try {
            mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                            {"requestId":"%s","sku":"BOOK-1","quantity":2}
                            """.formatted(requestId)))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.requestId").value(requestId));

            Integer count = jdbc.queryForObject("""
                    select count(*) from orders
                    where request_id = ? and sku = ? and quantity = ?
                    """, Integer.class, requestId, "BOOK-1", 2);
            assertThat(count).isEqualTo(1);
        } finally {
            jdbc.update("delete from orders where request_id = ?", requestId);
        }
    }
}
```

**Required test dependencies:** `spring-boot-starter-test`, `spring-boot-testcontainers`, `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql`, and the PostgreSQL JDBC driver. The `@ServiceConnection` example uses Spring Boot 3.1+; if the application uses a different version, choose a compatible connection mechanism such as `@DynamicPropertySource`.

### 5.3. Why is this still an integration test?

Mock HTTP requests do not cross a socket, yet the **controller/service/repository run for real** and JDBC queries reach a **real PostgreSQL engine**. The test can catch bugs in binding, validation, SQL mapping, constraints, or persistence state within the exercised scenario.

What the test **has not** proven: the embedded server listening on a port, real HTTP networking, external HTTP client serialization, or gateway behavior. Nor is there any reason to call this snippet end-to-end production coverage.

If the application enables Spring Security, a `POST` request may require authentication and a CSRF token. In that case, set up `spring-security-test`, `@WithMockUser`, or `SecurityMockMvcRequestPostProcessors` such as `csrf()` according to the project's security contract; do not disable all filters just to get HTTP 201.

## 6. Example 2 — Same API, real server on `RANDOM_PORT`

This time the test sends real HTTP requests to the web server opened by Spring Boot. It still uses the same PostgreSQL Testcontainers setup and the same post-commit assertions.

```java
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderLiveServerIntegrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void createsOrderThroughRealHttpAndPersistsToPostgres() {
        String requestId = UUID.randomUUID().toString();

        try {
            var response = http.postForEntity(
                    "/orders",
                    Map.of("requestId", requestId,
                           "sku", "BOOK-1",
                           "quantity", 2),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(response.getBody()).isNotNull();
            assertThat(response.getBody().get("requestId"))
                    .isEqualTo(requestId);

            Integer count = jdbc.queryForObject("""
                    select count(*) from orders
                    where request_id = ? and sku = ? and quantity = ?
                    """, Integer.class, requestId, "BOOK-1", 2);
            assertThat(count).isEqualTo(1);
        } finally {
            jdbc.update("delete from orders where request_id = ?", requestId);
        }
    }
}
```

**Compared with the MockMvc example:**

- Spring Boot actually starts an HTTP listener; `TestRestTemplate` sends an HTTP request to the dynamically assigned port.
- The HTTP client and server execute across a real loopback network/runtime boundary, and then the controller/service call PostgreSQL.
- The test can catch additional faults that the mock web path skips—such as issues where the application only fails when opening the server or when the client sends real protocol headers/bodies.
- The SQL assertions are identical: **opening a real port does not remove the need to verify business state**.
- The test still runs against the test application and resources; it does not pass through production load balancers/ingress.

`TestRestTemplate` is Spring Boot's convenient test client for the servlet test model. If the application uses the reactive stack or needs another test client, you can use `WebTestClient` in server-bound mode, or any HTTP client with the base URL from `@LocalServerPort`.

## 7. Biggest pitfall: transaction boundaries and rollback

Execution-threading differences between the two models directly affect fixture design:

| Situation | MockMvc with synchronous Spring MVC | RANDOM_PORT |
| --- | --- | --- |
| Where does the request run? | Usually executes directly on the test thread calling MockMvc, through mock servlet infrastructure | The server handles requests on a web server thread/event loop |
| `@Transactional` on the test method | Can wrap synchronous operations joining the same test transaction and rolling back after the test | Does **not** roll back transactions committed by the server |
| Uncommitted setup data | Synchronous controller/service may see it within the same test transaction | The server may **not** see it under default isolation |
| Post-call DB state assertions | Note that data may still belong to the uncommitted test transaction | Usually read after response once the app transaction has committed; async flows must wait for convergence |
| Data cleanup | Rollback helps within appropriate scope, but cannot replace all cleanup | Explicit post-commit cleanup or isolated database/schema |

### 7.1. Why does MockMvc sometimes “mask” bugs?

A test annotated with `@Transactional` that seeds `inventory` and then calls synchronous MockMvc can run all operations inside the test-managed transaction. If production uses multiple transactions or fires `@Async`/post-commit events, the test may fail to exercise the real behavior at the commit boundary.

For example, `@TransactionalEventListener(phase = AFTER_COMMIT)` does not necessarily fire when the test transaction is rolled back. The MockMvc test may turn green because it checked the order inside the test transaction, while **failing to prove** the post-commit event was actually dispatched.

### 7.2. Why does `RANDOM_PORT` often expose issues?

When a real HTTP server handles requests in its own transaction, `@Transactional` on the test thread does not automatically govern that transaction. If the test seeds data inside an uncommitted transaction, the real endpoint may return 404 or an unexpected conflict. Do the following:

1. Create fixtures in a separate transaction and **commit before** sending the HTTP request.
2. Call the real HTTP client and verify the response.
3. Query the data again after the request by unique business key.
4. For asynchronous messages/outbox/consumers, wait on the target condition with deadline-bounded polling.
5. Clean up only resources owned by the test.

That is why in **both Java examples above**, `@Transactional` is omitted from the test method and a unique `requestId` is used with cleanup in `finally`. This is an intentional choice so the comparison focuses on web-boundary differences without interference from test transactions.

## 8. Spring Security, filters, CORS, and HTTP clients

Do not oversimplify this into “MockMvc cannot test security; only a real server can test security.” That is incorrect. If the security filter chain is attached to MockMvc, tests can verify:

- Requests missing a token are rejected.
- Insufficient roles receive 403 according to configuration.
- CSRF protection when applicable.
- Authorization rules, response headers/cookies, and error mapping in Spring MVC.

However, confirm that the **filter chain is actually loaded**. With `@AutoConfigureMockMvc`, filters are registered per Boot configuration; disabling filters with `addFilters=false` alters the verification scope.

With a real server, tests expand to cover:

- The HTTP connector and how the client sends requests.
- Redirect handling and cookies/headers against the real application.
- Network/timeout behavior in the test environment.
- Web container or real codec differences, if triggered by the scenario.

Even a real server does not replace a **browser test**: CORS is a policy enforced by browsers, and SameSite/Secure cookies depend on browser and HTTPS context. To verify an entire user journey through a browser, use a test suite with a browser/frontend app and an appropriate environment.

### Representative Authentication Checks

| Question | MockMvc suitable? | Real server suitable? | Notes |
| --- | --- | --- | --- |
| Missing token returns 401? | Yes, if security filters are loaded | Yes | Do not disable security just to pass tests |
| `@Valid` returns proper field errors? | Yes | Yes | Verify the response contract |
| Sends correct CORS headers? | Can assert headers/filter | Can assert headers over HTTP | Does not prove a browser accepts all requests |
| Client preserves cookies across redirects? | Can inspect individual response | More realistic with an HTTP client managing cookies/redirects | If browser semantics are needed, use a browser |
| Real TLS handshake works? | No | Yes **if** test configures real HTTPS | Default HTTP `RANDOM_PORT` does not prove TLS |
| Container header size limits? | Incomplete | Can be verified with a real web server | Configure connector to match target environment |

## 9. `WebTestClient`: one name, two binding modes

`WebTestClient` can be used with WebFlux, and it also supports multiple web testing models. Look at **how the client is bound**, not just the object type.

### 9.1. Bound to application context or controller: no socket opened

A `WebTestClient` configured via `bindToApplicationContext(...)` or `bindToController(...)` (WebFlux) can run tests in-JVM without requiring a real HTTP listener. Conceptually this resembles a mock web environment, even though its framework internals differ from MockMvc.

### 9.2. Bound to a live server: real HTTP requests

When using `bindToServer().baseUrl("http://localhost:" + port).build()`, WebTestClient actually sends HTTP requests through a client connector. In Spring Boot tests, when environment and dependencies support it, `@AutoConfigureWebTestClient` can also configure an appropriate client; **confirm whether it binds to a mock context or a live server** based on your test setup.

Illustrative example for a server running on `RANDOM_PORT`:

```java
@LocalServerPort
int port;

@Test
void readsHealthThroughLiveHttp() {
    WebTestClient client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .build();

    client.get().uri("/actuator/health")
            .exchange()
            .expectStatus().isOk();
}
```

**Assumptions:** the project has the appropriate `WebTestClient` dependency, the application exposes `/actuator/health`, and access is permitted under test policy. Do not assume an application context or a real server merely from the name `WebTestClient`.

## 10. Choose the test type according to real risk

| Objective to prove | Prefer | Why |
| --- | --- | --- |
| Controller mapping, request validation, JSON error body | `@WebMvcTest` + MockMvc | Compact, easy service isolation, fast feedback |
| Spring MVC + real service + DB transactions/migrations | `@SpringBootTest(MOCK)` + MockMvc + PostgreSQL Testcontainers | Verifies code/DB integration without starting a web server |
| Real HTTP client compatibility with endpoints, headers, serialization, server connector | `@SpringBootTest(RANDOM_PORT)` + TestRestTemplate/live WebTestClient | Exercises a real HTTP/network boundary |
| Post-commit behavior and async workers | `RANDOM_PORT` with real DB/broker or dedicated integration test | Clearer transaction boundaries and convergence; requires polling |
| Kafka consumer reads event and updates DB | Dedicated broker/consumer integration test | No need to open an HTTP server if the flow does not go through the API |
| Cloud IAM/TLS, gateway, ingress, load balancer | Staging/managed test environment | A local embedded server does not represent deployment infrastructure |
| User journey in a browser, real cookie policies | Browser/E2E test | Servlet test clients are not browsers |

**`RANDOM_PORT` is not always better than `MockMvc`.** If the objective is only JSON mapping and validation, starting a full server/DB increases cost without adding needed evidence. Conversely, if the objective is real HTTP client behavior, connection handling, or transaction boundaries over HTTP, a MockMvc test cannot substitute for a real server test.

### Effective layering in CI

A test suite can be organized into:

1. **Fast web slices:** `@WebMvcTest` covering valid/invalid cases, authentication, and error mapping.
2. **In-process integration:** `@SpringBootTest(MOCK)`, MockMvc, PostgreSQL Testcontainers to verify SQL/JPA/transactions in synchronous scenarios.
3. **Selective live HTTP integration:** `@SpringBootTest(RANDOM_PORT)` for critical flows, especially real HTTP client/server behavior and post-commit state.
4. **Messaging & external integration:** Kafka/Redis Testcontainers, HTTP stubs, and contract/sandbox tests per specific risk.

This ordering is a **suggested** layering, not mandatory. What matters is that each test reports the exact **boundary it verified**.

## 11. Test data, configuration, and CI stability

### 11.1. Dynamic ports and endpoints

`RANDOM_PORT` avoids port collisions when CI runs in parallel. Never hardcode `localhost:8080`; inject `@LocalServerPort` or use auto-configured `TestRestTemplate`. For container dependencies, use `@ServiceConnection` or `@DynamicPropertySource` to retrieve the runtime mapped port/URL. `MockMvc` has no HTTP server port, so you cannot use `curl http://localhost:...` to hit the same mock request handler.

### 11.2. Database/fixture isolation

A real PostgreSQL container does not automatically clear tables after each method. Use distinct test identifiers (`requestId`, `sku`, tenant/schema) and clean up by owned data. If there are foreign keys, outbox rows, or audit rows, cleanup order must cover all related tables. Never `TRUNCATE` entire tables on a database shared with other tests.

### 11.3. Context cache and container lifecycle

A `static @Container` in JUnit typically has a **per-test-class** lifecycle; Spring TestContext may cache the ApplicationContext longer. If a cached context holds a DataSource pointing to a stopped container, another class may fail with `Connection refused`. `@DirtiesContext(AFTER_CLASS)` in the examples prevents reusing that context, at the cost of startup time. A large suite can manage containers at the suite lifecycle level with an explicit cleanup strategy.

### 11.4. Startup/readiness

An HTTP server starting does not mean background jobs are finished. PostgreSQL opening a socket does not mean migrations are done; Kafka being connectable does not mean the consumer has subscribed. Tests must wait on genuine readiness conditions and use deadline-bounded polling for async data, never arbitrary `Thread.sleep`.

### 11.5. Environment faults vs. business faults

| Symptom | What to inspect |
| --- | --- |
| MockMvc passes, RANDOM_PORT fails | Server/HTTP client config, filters, transaction boundary, port, networking |
| MockMvc returns 403 when expecting 201 | Security filter chain, authentication/CSRF, or permission contract |
| RANDOM_PORT gets connection refused | Server startup, `@LocalServerPort`, client base URL, lifecycle |
| DB test fails only when running the full suite | Duplicate fixtures, wrong cleanup, context using a stopped container |
| Order visible in MockMvc test but missing in another HTTP request | Uncommitted data in test transaction or different database/schema |
| HTTP 201 returned but projection does not show the order yet | Async event/consumer; requires convergence check and deadline |
| Test fails due to port already in use | `DEFINED_PORT` or fixed port; switch to `RANDOM_PORT` where appropriate |

## 12. Practical Exercise: choosing boundaries for an Enrollment system

**Context:** `Enrollment API` accepts `POST /enrollments`, validates input, calls `EnrollmentService`, writes to PostgreSQL, and saves an outbox record. A separate worker publishes Kafka events and a consumer updates the read model. Security requires a valid token on the endpoint.

### Requirements

| Code | What must be verified | Appropriate choice | Evidence |
| --- | --- | --- | --- |
| A | JSON missing `courseId` returns 400 with proper error body | `@WebMvcTest` + MockMvc | Binding/validation/controller advice |
| B | Missing token or wrong role is rejected | `@WebMvcTest`/`@SpringBootTest(MOCK)` with real security filters | 401/403 per policy; filters not disabled |
| C | API saves enrollment and outbox in the same transaction | `@SpringBootTest(MOCK)` + MockMvc + real PostgreSQL **or** `RANDOM_PORT` | Both tables commit together and roll back on failure |
| D | Request sent over an HTTP socket to the embedded server is accepted | `@SpringBootTest(RANDOM_PORT)` | HTTP response and post-commit DB state |
| E | `EnrollmentCreated` event reaches the Kafka consumer | Kafka Testcontainers + real relay/consumer | Record and downstream effect verified via polling |
| F | Staging HTTPS/gateway handles tokens/headers properly | Staging/sandbox with appropriate client | TLS/ingress/security config in target environment |

### Self-Check Questions

**1. Can `@WebMvcTest` be used for requirement C?** Usually unsuitable if it only loads the MVC slice and mocks the service; proving real transactions requires the real service/repository and DB. You can expand a slice by importing many beans, though that easily loses slice advantages; consider `@SpringBootTest`.

**2. If `@SpringBootTest(MOCK)` uses MockMvc and PostgreSQL Testcontainers, is that an integration test?** Yes, if the real service/repository flow and real database are executed, even though the web request is at the mock servlet level.

**3. If you add `@AutoConfigureMockMvc` to a `RANDOM_PORT` test and call `mockMvc.perform(...)`, does it test the HTTP socket?** No. That test has a running server, yet the **MockMvc request itself** still goes through the mock servlet pipeline; to prove the socket, call via a real HTTP client.

**4. Why can `@Transactional` on a test produce different results between MockMvc and `RANDOM_PORT`?** With synchronous MockMvc, operations can run inside the test transaction and get rolled back; with a real server, requests typically run in a separate transaction and commit, without automatically rolling back with JUnit's transaction.

**5. Why is HTTP 201 not enough to prove the Kafka event reached the consumer?** Writing the outbox row does not mean the relay has published it or the consumer has processed it. You need a broker/consumer test and downstream assertions after convergence.

### Extension Exercise

Build two tests yourself for the same `POST /enrollments`:

1. Using `@SpringBootTest(MOCK)` + `@AutoConfigureMockMvc`, PostgreSQL Testcontainers, a dedicated `requestId` fixture, and asserting the `enrollments` row after the request.
2. Using `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate`, keeping the same input/output contract, verifying the response over real HTTP and the committed row.

Then fill out an evidence table:

```text
Test: MockMvc or RANDOM_PORT
Entry point:
Boundaries actually executed:
Is there an HTTP listening socket?
Real DB or fake? Which version?
Which thread owns the transaction?
Expected HTTP response:
Expected post-commit state:
Fixtures and cleanup:
What remains unproven:
```

Compare the two tables to avoid using the phrase “full integration test” without specifying concrete boundaries.

## 13. Checklist before choosing MockMvc vs. a real server

- [ ] I have identified whether the defect to catch lies in MVC mapping/validation, service/DB, or HTTP connector/networking.
- [ ] I distinguish `@WebMvcTest` (web slice) from `@SpringBootTest(MOCK)` (broad context without opening a port).
- [ ] If using MockMvc, I know which filters/security are actually applied.
- [ ] If a real HTTP socket is needed, I use `RANDOM_PORT` and send requests with a real HTTP client instead of MockMvc.
- [ ] I do not default to `DEFINED_PORT` for parallel CI without a clear need.
- [ ] I know whether `WebTestClient` is bound to a mock application context or a live server.
- [ ] I understand that `@Transactional` on the test thread does not roll back transactions committed by an HTTP server thread.
- [ ] Fixtures are committed before real server requests; data and cleanup are isolated by business key/test namespace.
- [ ] PostgreSQL/Redis/Kafka use real dependencies when correctness relies on engine/protocol; avoid non-equivalent fakes.
- [ ] I do not infer the Kafka consumer processed an event just because the API returned 201 or an outbox row exists.
- [ ] I check context caching and container/stub lifecycles to prevent clients pointing at stopped resources.
- [ ] Tests assert state across the boundary under verification, not just `contextLoads()` or a single status code.
- [ ] I document limitations: browser behavior, TLS, gateway, IAM, and production providers are unproven when not traversed.
- [ ] The pipeline reports distinguish configuration/environment errors from business logic and transaction bugs.

## Key Takeaways

**A mock web environment** (MockMvc with `@WebMvcTest` or `@SpringBootTest(MOCK)`) can verify Spring MVC, services, and real PostgreSQL deeply **without opening an HTTP socket**. **A server running on a real port** (`@SpringBootTest(RANDOM_PORT)`) adds the HTTP/TCP boundary and real request-handling lifecycle, while making test transaction rollback boundaries explicit. Choose the execution mode based on the **evidence you need to gather**, combining Spring TestContext, JUnit, Testcontainers, fixtures, and cleanup so integration tests stay fast, properly scoped, and stable in CI.
