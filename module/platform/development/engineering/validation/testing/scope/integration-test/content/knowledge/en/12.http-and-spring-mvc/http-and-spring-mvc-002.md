# MockMvc and the Scope of the Simulated HTTP Pipeline

## 1. Learning Objectives

In the **HTTP and Spring MVC** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Tools such as JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help build a reliable test suite in CI. For HTTP APIs built with Spring MVC, **MockMvc** is the central tool for testing requests passing through MVC components without starting an HTTP server on a real network port.

That characteristic is both a strength and a limitation. A MockMvc test can confirm that the controller receives JSON, invokes the service, performs validation, and returns a response matching the contract. However, merely seeing HTTP `201 Created` in a MockMvc result **is not enough** to conclude that TCP connections, reverse proxies, TLS, the embedded servlet container, or a Kafka broker are working.

After this lesson, learners will be able to:

1. Explain accurately what MockMvc simulates and which Spring MVC components can run for real.
2. Distinguish `MockMvcBuilders.standaloneSetup`, `@WebMvcTest`, and `@SpringBootTest + @AutoConfigureMockMvc`.
3. Choose test doubles along the intended boundary without accidentally mocking out the integration under test.
4. Design assertions for HTTP mapping, JSON serialization, validation, security filters, and exception handling.
5. Know when to use real HTTP combined with PostgreSQL/Kafka Testcontainers instead of relying solely on MockMvc.
6. Avoid false-green tests caused by test transactions, shared fixtures, or MVC configurations that differ from production.

> **Principle:** MockMvc simulates the **Servlet request/response** layer and lets Spring MVC process the request in the same process. How much "real integration" happens behind the controller depends on **the ApplicationContext and the beans used by the test**, not on the name MockMvc.

## 2. Which pipeline does MockMvc actually go through?

In a Spring MVC application on the Servlet stack, a real HTTP request passes through the server container, then the filter chain, and into `DispatcherServlet`. MockMvc replaces the network and container with simulated request/response objects, then executes the Spring MVC pipeline inside the test process.

```mermaid
flowchart TB
    subgraph LIVE["Real HTTP"]
      CLIENT["External client"] --> NET["TCP/TLS + HTTP parser"]
      NET --> CONTAINER["Tomcat/Jetty/Undertow and container config"]
      CONTAINER --> FILTERS["Servlet Filter chain"]
    end
    subgraph MOCK["MockMvc"]
      JUNIT["JUnit test"] --> MREQ["MockHttpServletRequest"]
      MREQ --> MF["Configured filters (if any)"]
    end
    FILTERS --> DISPATCH["DispatcherServlet"]
    MF --> DISPATCH
    DISPATCH --> MAP["HandlerMapping / HandlerAdapter"]
    MAP --> CTRL["Controller + argument binding / validation"]
    CTRL --> SVC["Service"]
    SVC --> ADAPT["Repository / messaging adapter"]
    ADAPT --> DEP["Database / broker / external dependency"]
    CTRL --> RESP["MessageConverter / exception resolver"]
    RESP --> MRES["MockHttpServletResponse in MockMvc"]
```

The diagram distinguishes **two paths** into the MVC layer; a real HTTP response returns through the servlet container and network, whereas MockMvc writes to `MockHttpServletResponse`. Components behind the service may be **real beans, mocks, fakes, or real containers** depending on the test type.

### 2.1. Components that can be tested with MockMvc

Depending on how the context and MockMvc are built, a request can run through:

- Real Spring MVC `DispatcherServlet`, `HandlerMapping`, and `HandlerAdapter`.
- Annotations such as `@GetMapping`, `@PostMapping`, `@PathVariable`, `@RequestParam`, and `@RequestBody`.
- JSON/XML serialization and deserialization through configured `HttpMessageConverter`s.
- Bean Validation on request DTOs, such as `@Valid`, `@NotBlank`, and `@Positive`.
- `HandlerExceptionResolver`, `@ControllerAdvice`, and error response rules.
- `HandlerInterceptor`, servlet filters, and the Spring Security filter chain **if included in MockMvc**.
- Real services, repositories, transactions, and dependencies **if the test context actually loads them**.

Notice the word "if": `MockMvcBuilders.standaloneSetup` does not automatically load all production configurations. `@WebMvcTest` intentionally narrows the Spring context. `@SpringBootTest` can load nearly the entire application, yet still use mocks/stubs or a test profile.

### 2.2. Things MockMvc does not prove on its own

| What to verify | Does MockMvc verify it automatically? | How to supplement when needed |
| --- | --- | --- |
| Request mapping, status, JSON response, validation in Spring MVC | **Yes**, if MVC configuration is appropriate | `@WebMvcTest` or full-context MockMvc. |
| Controller calls service with correct arguments | **Yes**, via mock verification or real effects | Mockito in a slice or real DB test. |
| Spring service commits data to PostgreSQL | **Only when** service/repository/DB are real and the test observes the right transaction boundary | `@SpringBootTest + MockMvc + PostgreSQL Testcontainers`. |
| Broker receives Kafka event | **No**, unless running a real publisher and observing real Kafka | Testcontainers Kafka + consumer test and message assertions. |
| HTTP request goes over sockets, embedded web server, real network execution | **No** | `@SpringBootTest(RANDOM_PORT)` + real HTTP client. |
| TLS termination, ingress/proxy, load balancer, HTTP/2, or network timeouts | **No** | Test against a real server/network in a suitable environment. |
| Container-specific error dispatch, encoding, session/container config behavior | **Not completely** | Real server or staging tests based on risk. |
| Real payment partner service accepts request | **No** if adapter is mocked/stubbed | Separate provider sandbox/contract tests. |

A test can pass through the controller, service, and PostgreSQL using MockMvc and still **not be end-to-end HTTP over the network**. State the test scope clearly: "Spring MVC dispatch + service + PostgreSQL" rather than "production HTTP server tested".

## 3. Three ways to construct MockMvc and their differing scopes

### 3.1. `MockMvcBuilders.standaloneSetup`: minimal MVC, manually wired pieces

`standaloneSetup` creates a minimal Spring MVC environment around the controller objects supplied by the test:

```java
OrderService service = Mockito.mock(OrderService.class);
OrderController controller = new OrderController(service);

MockMvc mvc = MockMvcBuilders
        .standaloneSetup(controller)
        .setControllerAdvice(new ApiExceptionHandler())
        .build();
```

This example assumes `OrderController` and `ApiExceptionHandler` exist. It requires no Spring Boot `ApplicationContext`, is typically fast, and allows unit/component testing of the MVC layer.

**Limitation:** standalone setup provides the builder's default MVC mechanisms, but does not automatically bring in all `@ControllerAdvice`, filters, security, custom converters, interceptors, and application configurations. Important pieces must be declared explicitly. It can easily produce green tests while the real application fails on MVC wiring or security.

It is suitable when only controller logic and explicitly configured MVC rules need testing; it should not be treated as evidence for the entire production HTTP pipeline.

### 3.2. `@WebMvcTest`: Spring MVC slice

`@WebMvcTest(OrderController.class)` builds a Spring TestContext dedicated to the web layer: the selected controller, MVC infrastructure, and related web components according to Spring Boot's auto-configuration/scanning rules. It **does not mean** all application `@Service`, `@Repository`, or datasource beans are available.

```java
@WebMvcTest(OrderController.class)
class OrderControllerWebMvcTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderService orders;
}
```

`@MockitoBean` is a bean-override API in Spring Framework 6.2+ (used by compatible Spring Boot versions). In older Spring Boot versions, `@MockBean` was common; choose according to the actual version rather than mixing imports.

The purpose of `@MockitoBean` here is to supply `OrderService` inside the MVC slice. If the test needs to check service transaction rules or SQL, **do not** replace the service/repository with mocks and claim database integration was tested.

**Strengths:** tests MVC wiring and more realistic web auto-configuration than standalone; usually lighter than a full application context. **Limitation:** slicing deliberately excludes non-web beans, including beans used by the endpoint in production.

### 3.3. `@SpringBootTest + @AutoConfigureMockMvc`: broad context, HTTP transport remains mocked

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class OrderFlowIT {
    @Autowired MockMvc mvc;
}
```

Spring Boot loads the application context per test configuration; `@AutoConfigureMockMvc` provides MockMvc to dispatch to Spring MVC. **`WebEnvironment.MOCK` does not open a real HTTP server port.** If real service, repository, and PostgreSQL beans are configured, a MockMvc request can execute the full flow down to the real DB.

This is useful when you want to catch wiring, validation, mapping, transaction, and persistence issues in an integration test without the overhead of starting a socket server.

**Limitation:** it does not test TCP/TLS/container layers. In addition, test profiles, `@MockitoBean`, `@TestConfiguration`, or property overrides can replace production adapters. Clearly declare which boundaries are substituted.

### 3.4. Quick decision table

| Setup | Spring context | Default Service/DB | Real HTTP socket | Typical goal |
| --- | --- | --- | --- | --- |
| `standaloneSetup(controller)` | No full Spring context | Constructed/wired by test | No | Single mapping/controller; minimal MVC setup. |
| `@WebMvcTest` | MVC slice | Usually does not load arbitrary services/repositories; requires explicit mocks/imports | No | Request/response contract, validation, security/advice at the web layer. |
| `@SpringBootTest(MOCK) + @AutoConfigureMockMvc` | Broad application context | Can be real beans or test overrides | No | Spring MVC → service → DB/messaging in-process. |
| `@SpringBootTest(RANDOM_PORT)` with HTTP client | Broad application context + embedded server | Can be real beans or test overrides | **Yes** | HTTP transport, web server config, and real integration flows. |

No approach is always "better" in every situation. Decide based on **what needs to be proved** and **the acceptable CI cost**.

## 4. Example HTTP contract for practice

Assume an order management service exposes the endpoint:

```text
POST /api/orders
Content-Type: application/json

{"productId":"SKU-42","quantity":2}

201 Created
Location: /api/orders/<UUID>
Content-Type: application/json

{"orderId":"<UUID>","status":"PENDING"}
```

The contract rejects an invalid quantity with HTTP `400` and does not invoke the order-creation service when Bean Validation reports errors. This is a **hypothetical contract for the lesson**, not a mandatory rule for all APIs.

Java 17+ example using Jakarta Bean Validation:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;
import java.util.UUID;

record CreateOrderRequest(
        @NotBlank String productId,
        @Positive int quantity
) {}

record CreateOrderCommand(String productId, int quantity) {}

record CreateOrderResponse(UUID orderId, String status) {}

interface OrderService {
    UUID create(CreateOrderCommand command);
}

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        UUID id = orders.create(new CreateOrderCommand(
                request.productId(), request.quantity()
        ));

        return ResponseEntity
                .created(URI.create("/api/orders/" + id))
                .body(new CreateOrderResponse(id, "PENDING"));
    }
}
```

This snippet intentionally leaves `OrderService` as an interface: in the MVC slice test, the service is replaced by Mockito; in broader integration tests, the application needs a real implementation registered as a bean. `@Positive` on `int` treats `0` as invalid. For validation to activate, the project needs a Bean Validation provider and corresponding Spring Boot configuration (typically via the validation starter).

The snippet illustrates mapping and validation; it omits service implementation, repositories, migrations, and security mechanisms. When applying this to a real project, those parts must be provided properly, and this snippet should not be assumed to be a complete standalone runnable application.

## 5. Writing `@WebMvcTest` with clear enough assertions

A good web slice test answers **one question about the HTTP contract** per test method:

- Valid payload → controller binds JSON, invokes the right service command, and returns status/body/Location.
- Invalid quantity payload → MVC validation returns `400` and the service is **not** called.
- Syntactically invalid JSON → message converter rejects the request per contract, rather than failing in transaction/DB.

For example, assume the application has Spring Security and the endpoint allows an authenticated user with a CSRF token to create an order. If the application **does not use Spring Security**, remove `@WithMockUser`, `with(csrf())`, and the security-test dependency:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.security.test.context.support.WithMockUser;

import java.util.UUID;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.never;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@WebMvcTest(OrderController.class)
@WithMockUser(username = "tester", roles = "USER")
class OrderControllerWebMvcTest {

    @Autowired MockMvc mvc;
    @MockitoBean OrderService orders;

    @Test
    void validJsonReturns201AndCorrectLocation() throws Exception {
        UUID id = UUID.randomUUID();
        given(orders.create(any(CreateOrderCommand.class)))
                .willReturn(id);

        mvc.perform(post("/api/orders")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .accept(MediaType.APPLICATION_JSON)
                        .content("""
                                {"productId":"SKU-42","quantity":2}
                                """))
                .andExpect(status().isCreated())
                .andExpect(header().string(
                        "Location", "/api/orders/" + id))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.orderId").value(id.toString()))
                .andExpect(jsonPath("$.status").value("PENDING"));

        then(orders).should().create(
                new CreateOrderCommand("SKU-42", 2)
        );
    }

    @Test
    void invalidQuantityReturns400WithoutCallingService()
            throws Exception {
        mvc.perform(post("/api/orders")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"productId":"SKU-42","quantity":0}
                                """))
                .andExpect(status().isBadRequest());

        then(orders).should(never())
                .create(any(CreateOrderCommand.class));
    }

    @Test
    void malformedJsonReturns400() throws Exception {
        mvc.perform(post("/api/orders")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{"))
                .andExpect(status().isBadRequest());

        then(orders).should(never())
                .create(any(CreateOrderCommand.class));
    }
}
```

**Conditions for the example:** Spring Framework/Spring Boot supporting `@MockitoBean`, JUnit Jupiter, Mockito, Spring MVC Test, Jackson, Jakarta Validation, and—if security is enabled—Spring Security Test with the matching authentication/authorization/CSRF policy. If the project uses a different security configuration, the actual status may be `401`, `403`, or a redirect; the test must adapt to the **actual security contract** rather than disabling filters to match the example.

### 5.1. What the test above actually proves

The test confirms:

1. Spring MVC locates the handler for `POST /api/orders`.
2. The JSON body is parsed into the request DTO and validation takes effect in the MVC slice.
3. The controller calls `OrderService` with the intended `CreateOrderCommand`.
4. The response is serialized to JSON with the specified HTTP status, headers, and fields.

The test **does not prove**:

- The real `OrderService` is registered or works properly.
- PostgreSQL persists successfully or the transaction commits.
- Kafka receives `OrderCreated`.
- The endpoint works over a real HTTP socket/embedded server.
- Full production application-level security is imported identically if the slice only includes partial configuration.

Mocking the service isolates the HTTP contract while removing evidence from the mocked layers. Do not call this "end-to-end API-to-database testing".

### 5.2. Why not assert only the status?

Consider a test with only:

```java
mvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(validJson))
    .andExpect(status().isCreated());
```

It can pass even if the response omits `Location`, returns the wrong `orderId` in JSON, renames `status`, or the controller forwards the wrong quantity to the service. You need a cohesive set of assertions for **one API behavior**, not necessarily just one `andExpect`.

However, do not cram transaction rollback checks, duplicate requests, Kafka retries, and emails into the same test. Those are distinct scenarios needing separate tests so that a failure points immediately to where to investigate.

## 6. Exception handling, validation, and content negotiation

MockMvc is especially helpful for verifying failures right at the web boundary:

| Condition | Possible error source | Appropriate assertion |
| --- | --- | --- |
| Syntactically invalid JSON | Jackson/HttpMessageConverter cannot parse | HTTP `400`; error body per `@ControllerAdvice` if present. |
| Invalid field (`quantity=0`) | Bean Validation on `@RequestBody` | HTTP `400`; field error if API commits to returning it. |
| Unsupported Content-Type | Mapping/HttpMessageConverter | HTTP `415 Unsupported Media Type` per contract. |
| Client requests unsupported response format | Content negotiation | HTTP `406 Not Acceptable` if contract and config specify it. |
| Path has no handler | Handler mapping | HTTP `404` or routing behavior per configuration. |
| Service throws business exception | `@ControllerAdvice`/`HandlerExceptionResolver` | HTTP `409`/`422`/`500` per specific mapping. |
| Missing authentication/role/CSRF | Security filter chain | HTTP `401`/`403`/redirect per security policy. |

Do not assume every application uses the same error JSON. Spring Boot may use `ProblemDetail`/RFC-style errors or a custom structure; Spring Security and MVC also have distinct error-handling paths. Tests must verify the project's published contract and avoid snapshotting the entire error body with dynamic timestamps or trace IDs that make the suite flaky.

### 6.1. Example testing exception mapping via advice

Suppose `OrderService` can throw `DuplicateRequestException`, and the application maps it to HTTP `409`:

```java
@RestControllerAdvice
class OrderErrorAdvice {

    @ExceptionHandler(DuplicateRequestException.class)
    ResponseEntity<Map<String, String>> duplicate(
            DuplicateRequestException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(Map.of("code", "DUPLICATE_ORDER"));
    }
}
```

In `@WebMvcTest`, the mock service can throw the exception:

```java
given(orders.create(any(CreateOrderCommand.class)))
        .willThrow(new DuplicateRequestException("request-id reused"));

mvc.perform(post("/api/orders")
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"productId":"SKU-42","quantity":2}
                        """))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code").value("DUPLICATE_ORDER"));
```

`DuplicateRequestException`, `Map`, `HttpStatus`, `ResponseEntity`, and their imports are assumed to fit the project. Crucially, the advice must **be registered in the test context**. `@WebMvcTest` usually discovers `@ControllerAdvice` matching the slice; when advice sits outside the scan scope or has special configuration, use `@Import(OrderErrorAdvice.class)` intentionally. With `standaloneSetup`, declare `setControllerAdvice(...)`.

This test confirms **exception → HTTP response mapping**; it does not prove a real database actually raised a duplicate error or that a unique constraint guards concurrency. That scenario requires another repository/transaction integration test.

### 6.2. Common causes of HTTP 400 outside business logic

A `400` can come from JSON parsing, missing required fields, invalid data types, validation failures, or a custom resolver. When a test turns red, inspect `MvcResult.getResolvedException()`, the request content, binding/validation errors, and MVC logs to avoid confusing "the service rejected the order" with "the controller never received a valid request".

You can enable:

```java
mvc.perform(post("/api/orders")
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
        .andDo(print());
```

`print()` is useful during development, but in CI consider log size and redaction: request bodies, headers, or cookies can hold tokens and sensitive data. Do not enable printing full personal payloads on shared pipelines.

## 7. The security filter chain is part of the test boundary

In applications using Spring Security, the filter chain is often a critical layer before the request reaches the controller. If a MockMvc test omits the corresponding filter chain, it may return `201` even though production would return `401 Unauthorized` or `403 Forbidden`.

Scenarios to separate:

| Scenario | Goal | Notes |
| --- | --- | --- |
| Unauthenticated request | Verify blocking policy for unauthenticated users | Expect `401`/redirect per actual auth mechanism. |
| User with required role | Verify endpoint access | With Spring Security Test, use `@WithMockUser` or appropriate request post-processor. |
| User lacking role | Verify authorization | Commonly `403`, depending on policy. |
| POST without CSRF token | Verify CSRF when policy is enabled | Commonly `403` for browser/session-based security. |
| POST with CSRF token | Separate CSRF checks from validation/controller tests | Use `.with(csrf())` when the app enables CSRF. |

**Do not use `@AutoConfigureMockMvc(addFilters = false)` just to make tests pass** if the goal includes verifying security. That option prevents filters from being added to MockMvc; it can be useful for a completely isolated controller test, provided you state explicitly that **security is out of scope** and have separate tests guarding the security policy.

Likewise, `@WithMockUser` establishes a test security context; it **does not verify** JWT decoding, session validation, the identity provider, or real token transmission over the network. When you need to verify authentication filters with signed JWTs, supply real/test tokens and configure the matching decoder; when verifying proxies/TLS/IdP, use integration tests in an appropriate real environment.

## 8. Filters, interceptors, and async MVC: do not assume everything runs by default

### 8.1. Filters and interceptors

MockMvc can run servlet filters registered in the WebApplicationContext. However, with `standaloneSetup`, filters, interceptors, or related MVC configurations must be added explicitly. Example:

```java
MockMvc mvc = MockMvcBuilders
        .standaloneSetup(controller)
        .addFilters(correlationIdFilter)
        .addInterceptors(localeInterceptor)
        .build();
```

This illustrates cases where `correlationIdFilter` and `localeInterceptor` are pre-constructed instances. Testing controller responses without running critical production filters can miss bugs in correlation IDs, security, audit headers, or locale negotiation.

Conversely, running mock filters does not prove container mapping/filter ordering in a production web server is identical; add real deployment/server tests if container-specific filter order is a primary risk.

### 8.2. Asynchronous endpoints

Spring MVC supports controllers returning `Callable`, `DeferredResult`, or equivalent async mechanisms. With MockMvc, do not assume a single `perform()` already holds the final response:

```java
MvcResult pending = mvc.perform(get("/api/reports/42"))
        .andExpect(request().asyncStarted())
        .andReturn();

mvc.perform(asyncDispatch(pending))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(42));
```

This example assumes the endpoint returns a JSON response after async dispatch and imports `get`, `asyncDispatch`, `MvcResult`, `request`, `status`, and `jsonPath`. If the async task has timing tied to workers/executors, enforce explicit timeouts and isolated test fixtures. An async MockMvc test still **does not** simulate network characteristics or thread scheduling of an embedded server under production load.

### 8.3. JSON serialization is integration too

MVC slice tests can catch Jackson bugs:

- Record/DTO properties renamed or `@JsonProperty` misconfigured.
- Enums serialized to strings differing from the contract.
- Dates/times formatted differently than expected due to modules/timezones.
- Optional/null fields unexpectedly appearing or disappearing.
- API returning a response type with no suitable converter.

When a JSON schema is a public contract, assert the relevant fields and types. Avoid comparing raw full JSON strings if field ordering is not part of the contract; use `jsonPath` or deserialize the response into an object for meaningful assertions.

## 9. Real integration from MockMvc to PostgreSQL with Spring Boot and Testcontainers

To prove "the controller calls the service, the transaction commits, and PostgreSQL holds the order," you can use MockMvc with a **full Spring TestContext** and a real database container. This remains an **in-process HTTP dispatch** test, while the service, repository, and persistence are real.

Assume the system has:

- `OrderController` using the contract from section 4.
- A real `@Transactional` `OrderService` implementation writing to `orders(product_id, quantity, status, ...)`; the system accepts test productIds without requiring a fixed product catalog.
- PostgreSQL schema created by application migrations, datasource managed by Spring Boot.
- Test dependencies for Spring Boot test, `spring-boot-starter-jdbc` or equivalent, PostgreSQL driver, Testcontainers JUnit Jupiter/PostgreSQL, JUnit, AssertJ, and MVC/security dependencies if needed.
- If security is enabled, test requests are authenticated and supplied with CSRF per policy; the example below uses a mock user to illustrate entering the controller.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
@Testcontainers
@WithMockUser(username = "tester", roles = "USER")
class OrderHttpToDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void postOrderPersistsPendingOrderInRealPostgres()
            throws Exception {
        String sku = "IT-" + UUID.randomUUID();

        try {
            mvc.perform(post("/api/orders")
                            .with(csrf())
                            .contentType(MediaType.APPLICATION_JSON)
                            .content("""
                                    {"productId":"%s","quantity":2}
                                    """.formatted(sku)))
                    .andExpect(status().isCreated())
                    .andExpect(jsonPath("$.status").value("PENDING"));

            Integer count = jdbc.queryForObject(
                    """
                    select count(*) from orders
                    where product_id = ? and quantity = 2
                          and status = 'PENDING'
                    """,
                    Integer.class, sku
            );

            assertThat(count).isEqualTo(1);
        } finally {
            jdbc.update("delete from orders where product_id = ?", sku);
        }
    }
}
```

**This is an illustrative model:** table/column names, schema, business rules, and security policy must be adapted to the application. If `productId` has a foreign-key constraint to a products table, create a **valid product fixture** for the unique SKU before the request and clean up dependent rows in the proper order. Do not relax production constraints just to make the example run.

### 9.1. Why is this test deeper than `@WebMvcTest`?

In `@WebMvcTest`, `OrderService` is a mock, so only JSON mapping and controller–mock interaction are checked. In `OrderHttpToDatabaseIT`, when the application context uses real service/repository/DB beans, the request flows from `DispatcherServlet` through the controller, service, transaction, and PostgreSQL. The `JdbcTemplate` query after the request provides evidence that the data appeared in the real database.

However, **it still does not test the HTTP network**. `MockMvc.perform` does not connect to a socket, does not prove embedded Tomcat/Jetty is configured properly, and does not verify ingress/proxies or TLS.

### 9.2. Crucial point about transactions

MockMvc dispatch typically runs on the **test thread**; if the test method is annotated with `@Transactional`, a service using `REQUIRED` propagation can **join the test-managed transaction**. When that happens:

- DB queries inside the test can see uncommitted data from that same transaction.
- Spring TestContext may roll back when the test finishes.
- Passing an assertion that "the row exists" **does not prove the record was durably committed**.
- `@TransactionalEventListener(AFTER_COMMIT)` listeners may not execute if the test transaction ultimately rolls back.

The example above intentionally **does not place `@Transactional` on the test method**, allowing the service's `@Transactional` (if present) to open and complete transactions as designed. Cleanup is performed via JDBC using the unique SKU.

By contrast, with `@SpringBootTest(webEnvironment = RANDOM_PORT)` and a real HTTP client, the server processes requests on **a different thread**; a test transaction does not automatically wrap or roll back transactions created by the server. This distinction is easy to overlook when migrating from MockMvc to HTTP integration tests.

### 9.3. Do not turn full-context integration into out-of-scope testing

If creating an order also invokes payments or Kafka during startup or the use case, `@SpringBootTest` may require those dependencies. Decide clearly:

- If the goal is "HTTP → service → PostgreSQL," you may replace the payment client with a controlled stub **at the declared boundary**.
- If the goal is "a successfully created order must publish an event," you need real Kafka or an observed outbox—do not mock the publisher and claim the message was sent.
- If you use `@MockitoBean` for the repository, the test no longer protects PostgreSQL SQL/migrations/transactions even though the database container still starts.

Starting a real container **does not automatically prove** requests went through it. Assertions must observe data belonging to **the current test's request ID/SKU**.

## 10. When should you switch to a real HTTP server?

Some bugs only appear when requests travel across the network and an embedded servlet container:

- Connector/port binding, context path, request URI rewriting, HTTP parser header/body size limits.
- TLS/HTTPS, proxy headers, load balancers, ingress, redirect URLs.
- Session/cookie behavior affected by container and transport.
- Connection timeouts, keep-alive, client disconnects, streaming/chunked transfer.
- Error dispatch, encoding, and filter registration cases that depend on the container or deployment.

When these risks matter, run:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RealHttpTransportIT {

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate http;

    @Test
    void healthEndpointRespondsOverRealHttp() {
        ResponseEntity<String> response =
                http.getForEntity("/actuator/health", String.class);

        assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
    }
}
```

The example assumes the application enables `/actuator/health` and permits access under its security policy; imports are omitted for brevity. In Spring Boot, `TestRestTemplate` can use a base URL with the local random port in an appropriate test environment. If the configuration/project does not auto-configure the base URL or you want to be explicit, construct the URL from `http://localhost:` + `port` and verify the host per environment. You can also use `WebTestClient` bound to the running server, REST Assured, or an equivalent HTTP client.

**Real HTTP over a socket** does not mean the entire system is production-like: datasources and services can still be test doubles. When a true end-to-end journey is required, run the service/repository against suitable PostgreSQL/Kafka Testcontainers and assert on DB/message state after the request.

### 10.1. Dividing responsibility across test types

| Test type | How many tests needed? | Primary bugs to catch |
| --- | --- | --- |
| MVC slice with MockMvc | Many cases for mapping, validation, errors, auth | HTTP contract at the web layer. |
| Full-context MockMvc + real DB/broker | Main flows and integration error cases | Spring wiring, transactions, SQL, message contracts. |
| Real HTTP `RANDOM_PORT` | A few representative flows; more if transport is a key risk | Embedded server, HTTP networking, real connector/filter config. |
| Staging/sandbox through real proxy/IdP | Based on operational risk and external contracts | TLS, ingress, real authentication, provider interactions. |

You do not need to repeat all 100 validation scenarios at every level. Choose tests that provide complementary evidence, and avoid running the same assertion four times while still missing commits or security.

## 11. Diagnosing MockMvc failures by layer

| Symptom | First area to inspect | Troubleshooting tip |
| --- | --- | --- |
| `Failed to load ApplicationContext` in `@WebMvcTest` | Missing controller dependency, slice not loading service, config/advice import | Check the exception chain; use `@MockitoBean` if testing only MVC. |
| HTTP `404` | Handler mapping/path/context path, method/URI | Verify `@RequestMapping`, path, HTTP verb, MVC config. |
| HTTP `405` | Path has a handler but method is wrong | Check `@GetMapping`/`@PostMapping` and request method. |
| HTTP `415` | Incompatible `Content-Type` and converter/`consumes` | Check media type, converters, input DTO. |
| HTTP `406` | `Accept`/`produces` or response converter | Check content negotiation and endpoint contract. |
| HTTP `400` | JSON parse, field binding, Bean Validation | Inspect `getResolvedException`, field errors, and request body. |
| HTTP `401`/`403` | Auth, roles, CSRF, security filters | Supply matching security context/token; do not hastily disable filters. |
| HTTP `500` | Service/exception mapping, bean/runtime error | Read exception chain; separate application errors from mock HTTP. |
| HTTP succeeds but DB has no row | Mocked service/repository, transaction/commit, querying wrong datasource | Check real beans and read DB post-transaction using the exact test ID. |
| Passes in MockMvc, fails in real HTTP | Transaction threads, server/container, network/proxy, differing security | Compare both pipelines and configurations; do not lump into "flaky". |
| Async response missing result | Async not dispatched or worker unfinished | Use `asyncDispatch`, finite timeouts, observe the right phase. |

### 11.1. Extracting diagnostic info when a response is wrong

```java
MvcResult result = mvc.perform(post("/api/orders")
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
        .andReturn();

int status = result.getResponse().getStatus();
Exception resolved = result.getResolvedException();
String responseBody = result.getResponse().getContentAsString();
```

On test failures, preserve status, error type, request method/path, content type, active profiles, test name, and correlation ID if available. **Do not** dump passwords, bearer tokens, or PII from requests/responses into uncontrolled CI logs or artifacts.

For database/broker failures, include sanitized Testcontainers, migration, and datasource/bootstrap logs. If the test fails before `perform` starts, inspect Spring context startup rather than trying to debug an uncreated response.

## 12. Fixture management and CI stability

MockMvc is faster than HTTP over sockets in some scenarios, but does not automatically eliminate other sources of flakiness:

1. **Shared data:** two tests create the same order ID or SKU, causing random unique constraint failures. Use unique UUIDs/correlation IDs; verify and clean up only your own data.
2. **Assumed transactions:** `@Transactional` on the test lets queries see uncommitted data or rolls back at test end, unlike a real HTTP server.
3. **Spring context caching:** tests mutate singleton/cache state or bean config, affecting other tests. Reset state; do not overuse `@DirtiesContext`.
4. **Asynchronous messages:** MockMvc receives a success response before the consumer runs. Use conditional waiting with finite timeouts; do not use `Thread.sleep(5000)` to guess timing.
5. **Differing filters/security:** slice fails to import config or tests intentionally disable filters. State the tested scope explicitly and keep separate security tests.
6. **Differing DB migrations:** H2 in MVC/full tests may not match production PostgreSQL. When SQL/constraints are the target, use the matching database engine and real migrations.
7. **Unisolated shared containers:** shared Redis keys, Kafka topics, broker consumer groups, or DB schemas create order-dependent tests.
8. **CI environment conditions:** Docker not ready, drifting image tags, port/network mismatches. Distinguish startup failures from HTTP assertion failures.

Example with a post-request consumer:

```java
// When the scenario truly requires waiting for the consumer to update the projection:
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    Integer count = jdbc.queryForObject(
            "select count(*) from order_projection where order_id = ?",
            Integer.class, orderId
    );
    assertThat(count).isEqualTo(1);
});
```

This snippet assumes Awaitility, PostgreSQL/JdbcTemplate, the projection schema, and `orderId` are available in the test. This is an assertion at the **consumer result boundary**, not something MockMvc performs itself. If you only want to check that the controller returns early, separate that test from the consumer test so failure causes remain clear.

### 12.1. Separating logs and reports by failure category

When a suite containing both MVC slice and full-context tests runs in CI, apply clear tags/groups and test names:

```java
@Tag("integration")
@Tag("http")
class OrderHttpToDatabaseIT {
    // ...
}
```

Tags are JUnit Platform metadata and do not change execution scope. A class tagged `http` might still use mock transport; if differentiation is needed, teams can use `mvc-slice`, `mvc-db`, and `real-http` with clear documentation. Monitor executed test counts so a CI filter does not silently skip critical integration tests.

## 13. Practical exercises

### Scenario A — Controller test passes, production misses a bean

In `@WebMvcTest`, `@MockitoBean OrderService` lets the context start. When the real application boots, Spring cannot find an `OrderService` implementation.

**Question:** is the MVC slice test wrong?

**Hint:** not necessarily; it only proves MVC mapping and the contract against a test double. Add at least one full-context test with real service beans and proper adapters to catch component-scan/`@Profile`/`@ConditionalOnProperty` bugs. Do not force a slice to do full integration's job.

### Scenario B — MockMvc sees the order in DB, real HTTP does not

A MockMvc test marked `@Transactional` calls the service, queries inside the same transaction, and sees the order row. When switching to a real server, a logic bug causes the server transaction to roll back and no order exists.

**Question:** did the old assertion prove a commit?

**Hint:** no. MockMvc can run in the test-managed transaction and observe uncommitted writes. Change the test so the service commits on its own or use `TestTransaction` with control, then query outside the transaction; in real HTTP tests, read the DB after the response and clean up by ID.

### Scenario C — Request receives `403` before validation

A POST test with an invalid payload expects `400` but receives `403`. The application enables CSRF protection.

**Hint:** ensure the request is authenticated and supply a valid CSRF token for the validation test. Write **another test** without CSRF to protect the security policy; do not set `addFilters=false` to bypass all security when both boundaries matter.

### Scenario D — A MockMvc request misses the advice

`standaloneSetup` instantiates the controller, yet `DuplicateRequestException` is thrown instead of turning into HTTP `409`.

**Hint:** add `setControllerAdvice(new OrderErrorAdvice())` or switch to an MVC slice where the advice is scanned/imported; assert `$.code` and status, not just exception text.

### Scenario E — Full-context MockMvc misses TLS bugs

The MockMvc suite passes, but once deployed behind an HTTPS reverse proxy, `Location` redirects have the wrong scheme and cookies miss protective attributes.

**Hint:** MockMvc does not traverse real proxies/TLS. Add real HTTP/deployment integration tests with a proxy and forwarded headers/HTTPS to check URLs and cookies per contract; do not overstate MockMvc's promise as "all production HTTP tested".

### Capstone exercise: designing three layers of evidence

For `POST /api/orders` and PostgreSQL:

1. **MVC contract:** use `@WebMvcTest`, mock service. Verify valid/invalid JSON, status, Location, serialization, and that the service is not called when validation fails.
2. **Component-flow:** use `@SpringBootTest(MOCK) + @AutoConfigureMockMvc`, real service/repository, and PostgreSQL Testcontainers. Verify a valid request creates a committed `PENDING` row; do not attach a test transaction that masks the result.
3. **Real HTTP:** use `RANDOM_PORT`, a real HTTP client, and equivalent profiles/fixtures. Verify the endpoint over a socket; if proxy/TLS are present, add appropriate deployment-environment tests.

For each test, explicitly write **Given/When/Then**, which beans are real vs. fake, which dependencies run, what observations can be proved, and what remains **unverified**. Then explain how to distinguish `400` from validation, `403` from security, and `500` from repository/DB.

## 14. Checklist before evaluating a MockMvc test

- [ ] Clearly states whether `standaloneSetup`, `@WebMvcTest`, or full `@SpringBootTest + @AutoConfigureMockMvc` is used.
- [ ] Acknowledges that MockMvc **does not open a real HTTP socket** in this setup.
- [ ] Identifies which controllers, advice, converters, interceptors, and filters are actually loaded.
- [ ] If security exists, tests handle authentication/authorization/CSRF per policy without arbitrarily disabling filters.
- [ ] Contains assertions for HTTP method/path, status, headers, and JSON/error contract at the right scope.
- [ ] If using a mock service, conclusions are limited to the controller–mock contract without inferring DB/broker success.
- [ ] If testing persistence, real service/repository/DB are wired, migrations/fixtures are valid, and reads occur post-transaction.
- [ ] `@Transactional` on the test does not cause uncommitted writes to be mistaken for committed data.
- [ ] If HTTP transport/server/proxy/TLS matter, separate tests exist over real HTTP.
- [ ] Async/consumer scenarios use bounded conditional waits and isolated correlation IDs.
- [ ] Suite isolates data and does not depend on test ordering or leftover container resources.
- [ ] CI reporting records the executed test set, setup/HTTP/DB/broker failures, and evidence for investigation.

## Conclusion

**MockMvc is not "a fake HTTP server identical to production"**; it is a tool that executes Spring MVC over simulated requests and responses **without a real network**. Its testing value depends on how the test is constructed: `standaloneSetup` isolates a controller, `@WebMvcTest` protects the web contract via an MVC slice, and `@SpringBootTest + @AutoConfigureMockMvc` can exercise real services, transactions, and PostgreSQL—still without a socket. When embedded servers, proxies, or TLS need verification, use real HTTP integration tests. Stating boundaries accurately, matching assertions to behavior, and isolating fixtures and transactions ensure your JUnit–Spring TestContext–Testcontainers suite delivers trustworthy evidence rather than just a green CI indicator.
