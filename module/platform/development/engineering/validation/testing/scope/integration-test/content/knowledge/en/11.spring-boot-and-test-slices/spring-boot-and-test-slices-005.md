# `@WebFluxTest` for the Reactive Web Layer

> **Chapter:** Spring Boot and Test Slices  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Learning Scope:** Designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain that **@WebFluxTest** is a Spring Boot **test slice** for the reactive web layer, not a test of the entire application.
2. Use **WebTestClient** to verify routing, JSON serialization/deserialization, validation, HTTP statuses, and error handling through Spring WebFlux.
3. Replace out-of-slice services with controlled mocks, understanding why **Mono/Flux** must be stubbed with appropriate publishers.
4. Know when to include **@ControllerAdvice**, **WebFilter**, security configuration, or functional routers in the slice and how to avoid creating an overly large context.
5. Choose among **@WebFluxTest**, **@SpringBootTest**, persistence slices, and Testcontainers based on the goal of proving real interactions across APIs, services, databases, and Kafka.
6. Design fast tests with isolated fixtures, minimal order dependence, and reliable reporting in CI.

## 1. Problem: wanting to verify the reactive HTTP layer without starting the whole system

A Spring WebFlux backend receives an HTTP request, decodes JSON, validates inputs, passes through filters/security, and invokes an application service. The service may return a **Mono** (zero or one element) or **Flux** (multiple elements), fetch data from R2DBC/PostgreSQL, or handle messages.

For example, **POST /v1/reservations** accepts an order ID, SKU, and quantity to reserve. Risks at the **web layer** include:

- The request routes to the wrong handler or binds field names or path variables incorrectly.
- JSON missing **quantity** is still accepted in violation of the contract.
- The controller returns **200** when the contract requires **201**.
- A **Mono.empty()** from the service leads to an empty body with the wrong status.
- A business error emitted via **Mono.error(...)** is mapped to **500** instead of **409**.
- Headers, content type, filters, authentication/authorization, or JSON structure violate the contract.

To catch these faults, you do not need to start PostgreSQL, Kafka, and every application service. You can initialize just the **web layer** and place a mock at the service boundary.

**@WebFluxTest** is Spring Boot's tool for building a **partial ApplicationContext focused on the reactive counterpart of Spring WebFlux MVC**: controllers, required web components, codecs, and WebFlux HTTP test mechanics, instead of scanning all **@Service**, **@Repository**, or persistence infrastructure.

Therefore, a test using `@WebFluxTest` is accurately called a **web slice test** or a **component integration test for the web layer**. It tests real web components collaborating together, yet it **does not prove real services, databases, or message brokers are working**.

## 2. Where do slice tests sit in an integration testing strategy?

~~~mermaid
flowchart LR
    W[WebTestClient] --> F[WebFilter/Security]
    F --> C[Reactive Controller]
    C --> M[Mock application service]
    S[Full application test] --> A[Reactive API + real service]
    A --> R[R2DBC Repository]
    R --> DB[(PostgreSQL Testcontainers)]
    A --> K[(Kafka Testcontainers if applicable)]
~~~

The two paths in the diagram answer **two different questions**:

| Question | Appropriate tool | What it proves |
|---|---|---|
| Is request JSON bound and validated properly? | **@WebFluxTest + WebTestClient** | HTTP binding, validation, and web-layer responses |
| Does the controller map business errors to the right status? | **@WebFluxTest** + mock publisher/error | Controller, exception handler, and HTTP contract |
| Do web-layer filters/security handle requests properly? | **@WebFluxTest** + required config/filters/security | Only the real filters included in the test slice |
| Do SQL/migrations/constraints work against PostgreSQL? | **@DataR2dbcTest** (when applicable) or integration test with real DB | Loaded repositories and persistence dependencies |
| Does HTTP → service → repository write the right data? | **@SpringBootTest** + PostgreSQL Testcontainers | In-application integration flow, real DB |
| Does the Kafka consumer receive and apply events? | Spring integration test with real Kafka and dependencies | Consumer processing outcome, not just mock publisher |
| Do two real services interact properly after deployment? | System integration test with both apps and dependencies | Cross-system state in a test environment |

**A small web slice is not a “low-quality” test.** It gives fast, accurate feedback on the web contract. What to avoid is extrapolating slice results to out-of-scope behavior—such as claiming “PostgreSQL transactions are tested” when the real repository was replaced by a mock.

## 3. What does `@WebFluxTest` load?

When using **@WebFluxTest(controllers = SomeController.class)**, Spring Boot focuses on configuring a context for one or a group of **@Controller / @RestController** beans. Web components such as **@ControllerAdvice**, JSON components/converters, WebFlux config, and `WebFilter`s may be picked up according to slice auto-configuration and component-scanning rules.

What **must not be assumed**:

- The slice does **not** automatically load all business **@Service**, **@Component**, repository beans, or database connections.
- The slice does **not** automatically prove **Kafka producers/consumers**, caches, or external services run for real.
- If the controller injects an unloaded service, Spring fails with a missing bean error unless you **supply a mock/test bean**.
- Selecting a specific controller **does not guarantee** every filter, advice, or custom security policy across the application is loaded; inspect the bean list and explicitly import components required by the test goal.
- **@WebFluxTest** does not open a network-listening HTTP server port. **WebTestClient** in the slice talks to the WebFlux handler inside the test application context.

### Distinguishing from `@WebMvcTest`

| Aspect | `@WebFluxTest` | `@WebMvcTest` |
|---|---|---|
| Web stack | **Spring WebFlux** reactive | **Spring MVC** servlet |
| Common HTTP test tool | **WebTestClient** | **MockMvc** |
| Typical return types | **Mono**, **Flux**, `ResponseEntity`, other reactive types | `ResponseEntity`, objects, or async servlet handlers |
| Filters/infrastructure | `WebFilter`, `WebFluxConfigurer`, `WebExceptionHandler`... per slice | Servlet `Filter`, `HandlerInterceptor`, MVC config... |
| Suitable for | Applications/controllers running on WebFlux | Applications/controllers running on Spring MVC |

Do not choose `@WebFluxTest` just because a controller returns a **Mono** if the actual application is configured by Boot as an MVC stack. If both **spring-boot-starter-web** and **spring-boot-starter-webflux** are present, Spring Boot defaults to preferring the servlet/MVC application type; verify the SUT's actual web stack.

## 4. Business example: inventory reservation API

We will use an illustrative contract for **Inventory Reservation**:

| HTTP | Meaning | Expectation |
|---|---|---|
| **POST /v1/reservations** | Create a reservation for an order | **201**, JSON with `reservationId` and `status` |
| **GET /v1/reservations/{orderId}** | Look up reservation by order ID | **200** and JSON when found |
| GET non-existent `orderId` | Reservation not found | **404** |
| POST with non-positive `quantity` | Invalid input | **400**, service not called |
| POST when service reports out of stock | Business error | **409**, code **OUT_OF_STOCK** |

The response/status conventions are a **hypothetical lesson contract**, not mandatory for all applications. In real projects, adapt tests to the API contract agreed upon by teams.

Web slice flow diagram:

~~~text
WebTestClient
    |
    v
WebFlux handler mapping
    |
    +--> Codec: decode JSON into ReservationRequest
    +--> Bean Validation
    +--> Controller
             |
             +--> ReservationService (mock returning Mono)
             |
             +--> Exception handler for business errors
    |
    v
HTTP status, headers, JSON response
~~~

In a web slice test, **fixtures** are typically **request JSON** and return values from the mock service; there is no need to insert **stock** or **reservation** rows into PostgreSQL yet. In full integration tests, fixtures shift to real data and real state in the DB/broker.

## 5. Minimal production code: contract and reactive controller

The example uses Java **records**, a WebFlux-compatible Spring Boot version, and Jakarta Bean Validation. For request validation, the project needs an appropriate validation dependency (such as Spring Boot's validation starter in the Boot 3.x line). The classes below illustrate only the contract/web path; the real service implementation is outside slice scope.

### 5.1. DTOs and service boundary

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import reactor.core.publisher.Mono;

record ReservationRequest(
        @NotBlank String orderId,
        @NotBlank String sku,
        @NotNull @Positive Integer quantity
) {}

record ReservationResponse(
        String reservationId,
        String orderId,
        String status
) {}

interface ReservationService {
    Mono<ReservationResponse> reserve(ReservationRequest request);
    Mono<ReservationResponse> findByOrderId(String orderId);
}
~~~

Using **Integer** allows **@NotNull** to reject a missing or null **quantity**, while **@Positive** rejects **0** and negative numbers. With a primitive **int**, some binding paths default a missing field to 0, making it hard to distinguish “missing” from “sent 0.” This is an input-contract detail worth testing over HTTP.

### 5.2. WebFlux controller

~~~java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationService service;

    ReservationController(ReservationService service) {
        this.service = service;
    }

    @PostMapping
    Mono<ResponseEntity<ReservationResponse>> reserve(
            @Valid @RequestBody ReservationRequest request) {
        return service.reserve(request)
                .map(body ->
                    ResponseEntity.status(HttpStatus.CREATED).body(body)
                );
    }

    @GetMapping("/{orderId}")
    Mono<ResponseEntity<ReservationResponse>> getByOrderId(
            @PathVariable String orderId) {
        return service.findByOrderId(orderId)
                .map(ResponseEntity::ok)
                .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
~~~

Notice **Mono.empty()** on GET: instead of returning success with an empty body, the controller turns it into **404** via **defaultIfEmpty(...)**. This is a **web-layer decision** that can be tested without real PostgreSQL.

For POST, the example assumes the service always emits a result on success or **Mono.error(...)** on failure; if the service returned **Mono.empty()**, the handler might not produce the expected status/body. That case requires explicit contract rules rather than treating an empty publisher as success by default.

### 5.3. Business error mapping

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String message) {
        super(message);
    }
}

record ApiError(String code, String message) {}

@RestControllerAdvice
class ReservationExceptionAdvice {
    @ExceptionHandler(OutOfStockException.class)
    ResponseEntity<ApiError> outOfStock(OutOfStockException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ApiError("OUT_OF_STOCK", ex.getMessage()));
    }
}
~~~

What needs testing: when the service **emits an error via the publisher**, the WebFlux pipeline routes to **@ExceptionHandler**, returning **409** with JSON containing the specific code. In a slice test, proactively **@Import** the advice if you want to be sure the configuration under test is loaded. Framework validation errors may follow a different format than `ApiError` here unless the application defines a shared handler.

## 6. Testing with `@WebFluxTest` and `WebTestClient`

The test below assumes **Spring Boot 3.4+ with Spring Framework 6.2+**, which provides **@MockitoBean** in Spring Test. In older Spring Boot 3.x projects, Spring Boot's **@MockBean** can be used if supported by that version; **@MockBean** has been deprecated in newer branches, so choose according to the version in use. Do not copy both annotations for the same dependency.

The test uses **WebTestClient** to send requests into the **WebFlux context** without opening a real HTTP port. The example assumes Spring Security is not enabled; if the application has a security filter chain, prepare authentication/CSRF and appropriate slice configuration (Section 9).

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@WebFluxTest(controllers = ReservationController.class)
@Import(ReservationExceptionAdvice.class)
class ReservationControllerWebFluxTest {

    @Autowired WebTestClient client;
    @MockitoBean ReservationService service;

    @Test
    void validRequestReturns201AndJson() {
        var request = new ReservationRequest("ORD-42", "SKU-42", 2);
        var response = new ReservationResponse(
                "RSV-42", "ORD-42", "RESERVED");
        when(service.reserve(request)).thenReturn(Mono.just(response));

        client.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(request)
                .exchange()
                .expectStatus().isCreated()
                .expectHeader()
                    .contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
                .expectBody()
                .jsonPath("$.reservationId").isEqualTo("RSV-42")
                .jsonPath("$.orderId").isEqualTo("ORD-42")
                .jsonPath("$.status").isEqualTo("RESERVED");

        verify(service).reserve(request);
    }

    @Test
    void missingReservationBecomes404() {
        when(service.findByOrderId("ORD-MISSING"))
                .thenReturn(Mono.empty());

        client.get()
                .uri("/v1/reservations/ORD-MISSING")
                .exchange()
                .expectStatus().isNotFound();

        verify(service).findByOrderId("ORD-MISSING");
    }

    @Test
    void zeroQuantityIsRejectedBeforeService() {
        var invalid = new ReservationRequest(
                "ORD-INVALID", "SKU-42", 0);

        client.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(invalid)
                .exchange()
                .expectStatus().isBadRequest();

        verifyNoInteractions(service);
    }

    @Test
    void outOfStockMapsReactiveErrorTo409() {
        var request = new ReservationRequest("ORD-43", "SKU-42", 4);
        when(service.reserve(request))
                .thenReturn(Mono.error(
                    new OutOfStockException("Không đủ hàng")
                ));

        client.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(request)
                .exchange()
                .expectStatus().isEqualTo(409)
                .expectBody()
                .jsonPath("$.code").isEqualTo("OUT_OF_STOCK")
                .jsonPath("$.message").isEqualTo("Không đủ hàng");

        verify(service).reserve(request);
    }
}
~~~

**Four important points about the example:**

1. **@WebFluxTest** loads the web slice containing **ReservationController**. The service is not loaded for real because it is outside the web slice, so **@MockitoBean** supplies a mock.
2. **WebTestClient** executes requests through routing, binding, validation, controller, and advice. This tests real web components collaborating, not merely calling a Java method directly.
3. The mock returns **Mono.just(...)**, **Mono.empty()**, or **Mono.error(...)** to represent three scenarios at the **controller/service boundary**. No DB queries occur in these tests.
4. **verifyNoInteractions(service)** in the invalid-input case proves validation blocked the request before the service was called. For systems with filters/security, tests must ensure the 400 response genuinely came from validation rather than being rejected earlier by security.

### 6.1. Why use `Mono.error(...)` instead of throwing immediately when stubbing?

In Reactor, an error is typically a **signal inside the publisher** emitted upon subscription. If you want to test how the controller handles an error from a reactive pipeline, using **Mono.error(new OutOfStockException(...))** reflects the real reactive interface.

A synchronous exception thrown when invoking **service.reserve(...)** may take a different handling path in WebFlux, and it is **not the same** as a publisher emitting an error on subscribe. Choose the error style that matches what you need to prove.

### 6.2. When testing `Flux` returning multiple items

For a list endpoint, the service might return **Flux<ReservationResponse>**:

~~~java
// On the mock service:
when(service.listBySku("SKU-42"))
    .thenReturn(Flux.just(firstReservation, secondReservation));

// With WebTestClient:
client.get().uri("/v1/reservations?sku=SKU-42")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$[0].reservationId").isEqualTo("RSV-1")
    .jsonPath("$[1].reservationId").isEqualTo("RSV-2");
~~~

This is an **extended illustration**, assuming the real controller has the corresponding endpoint, service method, and objects; it cannot be pasted directly into the class above without adding those implementations.

If the API uses **streaming** such as Server-Sent Events or NDJSON instead of collecting the whole `Flux` into a JSON array, assertions must match the stream format and subscription-cancellation semantics rather than mechanically applying array JSONPath.

## 7. Designing a test matrix for the web contract

Instead of testing only one successful request, describe the different classes of behavior:

| Scenario | Fixture from mock service | HTTP request | Web-layer assertion |
|---|---|---|---|
| **Created successfully** | **Mono.just(response)** | Valid POST JSON | 201; correct JSON/headers; service receives bound DTO |
| **Input missing quantity** | No service stub needed | POST JSON missing field | 400 from validation; service not called |
| **Quantity = 0** | No service stub needed | POST quantity 0 | 400; service not called |
| **Malformed request JSON** | No service stub needed | POST malformed JSON | 400; binding does not call service |
| **Missing valid Content-Type** | No service stub needed | POST wrong media type | 415 if contract/handler requires JSON and rejects request |
| **GET with data** | **Mono.just(response)** | GET by `orderId` | 200; correct JSON |
| **GET without data** | **Mono.empty()** | GET non-existent `orderId` | 404 per example contract |
| **Out of stock** | **Mono.error(OutOfStockException)** | Valid POST | 409, standard error code |
| **Unexpected service error** | **Mono.error(...)** | Valid POST | 5xx/error shape per app policy; no sensitive data leaked |
| **Security rejects** | No service stub needed | Unauthenticated/unauthorized request | 401 or 403 per policy; service not called |
| **Filter adds header** | Unrelated mock | GET/POST through WebFilter | Expected headers and behavior from loaded real filter |

A test should not assert properties ambiguously. For instance, a **quantity=0** test must confirm **400 from validation**, not **403 from CSRF**. When multiple middleware layers exist, supply proper auth/CSRF fixtures or check response details to distinguish causes.

### 7.1. Testing raw JSON to prove a field is genuinely absent

Tests using **bodyValue(new ReservationRequest(...))** usually serialize every record field. To test the **missing quantity** case, send a **JSON literal**:

~~~java
@Test
void missingQuantityIsBadRequest() {
    client.post()
        .uri("/v1/reservations")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("""
            {"orderId":"ORD-EMPTY","sku":"SKU-42"}
            """)
        .exchange()
        .expectStatus().isBadRequest();

    verifyNoInteractions(service);
}
~~~

This is an additional method that can go into the **ReservationControllerWebFluxTest** class from Section 6. **Absent quantity** and **quantity = 0** are two distinct inputs; per contract they may both return 400, yet they trigger two separate validation constraints.

When using **@NotNull**, **@Positive**, and Jakarta Validation, verify that the Bean Validation dependency is actually present. If the validation provider is misconfigured, this test can detect that invalid input is not blocked even though annotations appear on the DTO.

### 7.2. Distinguishing different meanings of “empty”

In reactive web, **empty** has several meanings:

- **Missing request body**: not necessarily identical to a JSON object missing a field. With a required body, the framework typically rejects it before calling the method.
- **A null field**: check constraints and binding per DTO type, e.g., **Integer** with **@NotNull**.
- **Flux.empty()**: may be a valid empty list, returning JSON **[]** for list APIs or emitting no events on streams depending on how the controller produces the body.
- **Mono.empty()** when fetching one resource: the controller must decide on **404** or another representation of absence per contract.
- **Mono.error(...)**: an asynchronous error signal, mapped via an exception handler.

Do not write blanket assertions like “no data always means 404”: for list APIs, **200 []** is usually right; for single-resource lookups, **404** may be right.

## 8. Reactive semantics: what does WebTestClient verify and not verify?

### 8.1. WebTestClient checks the HTTP contract

**WebTestClient** offers a fluent API:

~~~text
client.get()/post()/put()/delete()
      → uri(...)
      → headers/contentType/bodyValue(...)
      → exchange()
      → expectStatus()/expectHeader()/expectBody()
~~~

Inside a **@WebFluxTest**, it routes requests through the WebFlux infrastructure built in the ApplicationContext. What it can verify includes:

- **Handler mapping**: paths, HTTP methods, query/path variables.
- **Codecs**: JSON ↔ DTO conversion, response formatting, and content type.
- **Bean Validation**: checking inputs before calling business logic.
- **Controller composition**: mapping responses and service publishers into HTTP responses.
- **Loaded controller advice/web exception handlers**: error statuses and error payloads.
- **Loaded WebFilter/Security**: auth, headers, logging/tracing, or web-layer policies.

WebTestClient **does not by itself prove**:

- Database behavior, transactions, constraints, migrations, or isolation.
- Kafka serializers/consumers outside the slice.
- A real server binding a network port, TLS, proxies, load balancers, or DNS.
- Whether a publisher from the real service handles schedulers/backpressure properly if the service is mocked.

### 8.2. Do not call `block()` in a reactive HTTP handler just to make tests easier

A reactive controller should **return a publisher** so WebFlux subscribes and executes asynchronously. Calling **.block()** inside a handler on an event-loop thread can stall request processing and cause runtime errors. Slice tests can catch some issues when they happen, yet they are not a full load/performance measurement.

To test complex **Mono/Flux** transformations, write service-layer tests with **StepVerifier**; to test the HTTP contract, use **WebTestClient**. The two assertion styles complement one another:

| Target | Typically appropriate tool |
|---|---|
| HTTP status, headers, JSON body | **WebTestClient** |
| Order of values from publisher, completion, errors, cancellation | **StepVerifier** or Reactor Test tools |
| Virtual time for delay/retry/backoff operators | **StepVerifier.withVirtualTime** when publisher is built appropriately |
| R2DBC queries, real transactions | Spring integration test + real R2DBC/PostgreSQL |
| Full HTTP → DB → Kafka path | **@SpringBootTest** with real dependencies in the chosen scope |

### 8.3. Streaming APIs and cancellation

For Server-Sent Events (**text/event-stream**) or NDJSON, the response may never “complete” in the sense of a single JSON document. The approach is to obtain **FluxExchangeResult**, check the expected elements, and intentionally cancel the subscription:

~~~java
// Streaming API illustration: requires matching endpoint, DTO, and data.
var result = client.get()
    .uri("/v1/reservation-events")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .exchange()
    .expectStatus().isOk()
    .returnResult(ReservationEventView.class);

StepVerifier.create(result.getResponseBody())
    .expectNextCount(2)
    .thenCancel()
    .verify();
~~~

This snippet is illustrative and does **not** belong to the Section 5 controller unless the **/v1/reservation-events** endpoint and **ReservationEventView** type are added. It demonstrates why you should not use **expectBody().jsonPath("$[1]...")** against an infinite stream.

For cancellation, timeout, and virtual-time tests, make sure the publisher source is controlled by the test; if a mock returns a prebuilt **Flux.just(...)**, the test only proves the HTTP layer serializes elements, not real-system backpressure under load.

## 9. Spring Security, WebFilter, and `@ControllerAdvice` in the slice

### 9.1. Web security can cause tests to fail before the controller

If the project has Spring Security on the classpath, **@WebFluxTest** can apply auto-configuration and security filter chains according to the loaded config. A POST request lacking authentication or a CSRF token can then be blocked with **401/403** before reaching Bean Validation.

Therefore, before diagnosing a test as “broken validation,” determine:

1. Is a **SecurityWebFilterChain** loaded in the slice?
2. What is the authorization policy for the endpoint?
3. Did the test request supply a user/role/JWT or CSRF token when required?
4. Is the application's custom security configuration included in the test slice?

With **spring-security-test** on the reactive stack, you can configure a mock authenticated user and CSRF token directly on `WebTestClient`:

~~~java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

// Illustration when the app requires USER and CSRF for POST.
client.mutateWith(mockUser("tester").roles("USER"))
    .mutateWith(csrf())
    .post()
    .uri("/v1/reservations")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(new ReservationRequest("ORD-S", "SKU-42", 2))
    .exchange()
    .expectStatus().isCreated();
~~~

This pattern depends on the real security policy and a suitably stubbed mock service. **Do not assume every POST requires CSRF**: a stateless bearer-token API may explicitly disable CSRF; tests must match the application's policy.

### 9.2. Test real policies instead of disabling security arbitrarily

If the goal is to verify **web authorization**, bring the **security configuration** under test into the context (if the slice does not load it automatically), along with any required collaborators. You can `@Import` the security config and mock dependent services.

If security is not the specific target of a mapping test, the test should still set up an authenticated request or valid test context rather than disabling all security by default without noting what was excluded from evidence.

With a JWT resource server, you can use test helpers like **mockJwt()** or an appropriate authentication mechanism. Tests with a mock security context only prove the filter/policy logic loaded in the slice; they do not prove the IdP, token signatures, JWKS fetching, TLS, or audience verification against a real identity provider.

### 9.3. Advice and WebFilters can be missing or overly broad

For **@ControllerAdvice**, assert both **HTTP status** and **error codes** in the response. In our example, **@Import(ReservationExceptionAdvice.class)** makes the test goal clear and reduces reliance on out-of-scope package scanning.

For **WebFilter**, identify which filters affect the contract: correlation ID, security, request headers, or response headers. Slice tests can load certain `WebFilter`s via auto-configuration, yet you should not assume every filter across a multi-module system is present. When testing a specific `WebFilter`, import the corresponding configuration and assert on that filter's own response/behavior.

### 9.4. Avoid using `@SpringBootTest` to “fix” every missing bean

When **@WebFluxTest** reports a missing service bean, that is usually the **intended behavior** of the slice. Instead of converting every test to **@SpringBootTest**, do the following:

- Mock the service or collaborator at the web boundary.
- Import only the advice/filters/configuration under verification.
- If the controller has too many dependencies to mock, revisit controller/service boundaries.
- Upgrade to a full application integration test only when the goal genuinely requires traversing those dependencies.

A slice pulled into loading JPA/R2DBC, Kafka, scheduled jobs, and unrelated services loses its advantages of speed, isolation, and readable failures.

## 10. Controllers with functional routing instead of `@RestController`

Spring WebFlux supports both **annotated controllers** and **functional endpoints** such as **RouterFunction<ServerResponse>** with handlers. **@WebFluxTest** targets controller slices; do not assume every **RouterFunction** or **@Component** handler is automatically found and loaded as in the full application.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.server.RouterFunction;
import org.springframework.web.reactive.function.server.ServerResponse;

import static org.springframework.web.reactive.function.server
    .RouterFunctions.route;
import static org.springframework.web.reactive.function.server
    .RequestPredicates.GET;

@Configuration
class InventoryRoutes {
    @Bean
    RouterFunction<ServerResponse> inventoryRouter(
            InventoryHandler handler) {
        return route(GET("/v1/stock/{sku}"), handler::getStock);
    }
}
~~~

Here **InventoryHandler** is a business handler provided by the application; that type is not declared in the snippet. To test functional endpoints, you can **@Import(InventoryRoutes.class)** into the slice, supply an appropriate test/mock handler, and invoke the route with **WebTestClient**. Another option is **WebTestClient.bindToRouterFunction(...)** to test the route standalone; in that case, accurately state that the test does not use a full Spring Boot slice.

Do not try to pass a functional handler to **@WebFluxTest(controllers = ...)** and assume the router was loaded. If the goal is to verify full wiring of routing, filters, and application configuration, **@SpringBootTest** may be more appropriate.

## 11. Where does `@WebFluxTest` differ from `@SpringBootTest` + Testcontainers?

### 11.1. Scope comparison table

| Property | `@WebFluxTest` | `@SpringBootTest(webEnvironment = MOCK)` | `@SpringBootTest(webEnvironment = RANDOM_PORT)` |
|---|---|---|---|
| Context | Only the reactive web portion per slice | Broad ApplicationContext matching app config | Broad ApplicationContext, real web server on random port |
| HTTP client | `WebTestClient` bound to context | Can configure appropriate `WebTestClient` | `WebTestClient` calls real HTTP server when configured properly |
| Database | No real repository/DB by default | Can connect to real DB if configured | Can connect to real DB if configured |
| Kafka | No real publisher/consumer by default | Can load integration listeners/brokers | Can load integration listeners/brokers |
| Mock services | Usually needed for out-of-slice dependencies | Depends on test goal; can use real services | Depends on test goal; usually prefers real integration paths |
| HTTP network stack | Opens no network port | Does not open a network port by default | Has a real listener and HTTP path over sockets |
| Speed | Usually faster when kept lean | Can be slower due to many beans/dependencies | Adds web server and dependency overhead |
| Evidence | Web routing/binding/validation/advice | Loaded app components; depends on real dependencies | HTTP + app + real dependencies in scope |

**@SpringBootTest** by itself **does not make a real database appear**. You still need an appropriate datasource, migrations, and service dependencies, for example via Testcontainers. Nor does having a Kafka container mean the consumer is running; you must design listener readiness and post-processing assertions.

### 11.2. Full integration skeleton example with PostgreSQL

If the goal shifts to verifying **HTTP → real ReservationService → real R2DBC/PostgreSQL**, a different test is needed:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive
    .AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection
    .ServiceConnection;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@AutoConfigureWebTestClient
class ReservationFullIntegrationIT {
    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired WebTestClient client;

    @Test
    void reservationIsCommittedToRealDatabase() {
        // Given: seed stock into PostgreSQL test container.
        // When: POST over real HTTP to the server on random port.
        // Then: query real DB back, confirm reservation exists
        // and available decreased properly; clean up test-created resources.
    }
}
~~~

This is only a **layering skeleton**, not a complete test: it requires application implementation, migrations, fixture setup, and DB assertions. The **@ServiceConnection** example is for Spring Boot versions with Testcontainers integration support (such as Boot 3.1+ with matching dependencies); depending on whether the app uses JDBC or R2DBC, connection details, drivers, and migrations must be configured compatibly. If not using **@ServiceConnection**, supply URL/user/password via **@DynamicPropertySource** for the matching driver type; a JDBC URL **cannot** be used verbatim as an R2DBC URL.

In full integration tests, seed data with an appropriate tool like **DatabaseClient/R2dbcEntityTemplate** if the app uses R2DBC, or controlled SQL fixtures. When setup calls **.block()** on the JUnit thread outside the reactive event loop, set explicit timeouts/cleanup and avoid breaking async behavior in runtime application code.

### 11.3. Does `@DataR2dbcTest` replace `@WebFluxTest`?

**@DataR2dbcTest** is a slice focused on **reactive database access**, not checking HTTP routing. If the goal is queries, mappings, constraints, or transactions at the repository level, testing against a real DB and persistence slice fits. However, it does not prove controller JSON/validation.

A reasonably balanced coverage strategy:

1. **@WebFluxTest**: checks HTTP contract, controller, validation, advice, filters.
2. **Repository integration tests** using real R2DBC/PostgreSQL: checks SQL, mappings, transactions, and data.
3. **@SpringBootTest** for critical flows: HTTP → service → real database, plus Kafka if business logic requires it.
4. **System integration tests**: multiple real services coordinating over network/broker while observing receiver-side state.

There is no need to write hundreds of full application tests repeating every validation case already well covered in the web slice. Conversely, having only web slice tests is not enough to protect migrations and transactions.

## 12. Dependency, context cache, and fixture configuration for CI

### 12.1. Required libraries

In a Gradle-based Spring Boot project, web slice tests typically need:

- **spring-boot-starter-webflux** in the production application.
- **spring-boot-starter-test** in test scope: JUnit Jupiter, Spring Test, `WebTestClient`, and related test libraries for the Boot version.
- **spring-boot-starter-validation** if controllers/DTOs rely on Jakarta Bean Validation.
- **Mockito integration** compatible with Spring Test; Spring Framework 6.2+ provides **@MockitoBean**. For Boot 3.3 or older environments, use the mock bean API appropriate to that version.
- **spring-security-test** in test scope when testing security with **mockUser**, **mockJwt**, or **csrf**.
- **reactor-test** if using **StepVerifier** directly for reactive publishers.

A Gradle Kotlin DSL snippet in a Spring Boot project already managing versions:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")

    // Only needed when genuinely testing reactive security:
    testImplementation("org.springframework.security:spring-security-test")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is a **build script fragment** from a Spring Boot project with active BOM/dependency management, not a full **build.gradle.kts**. If the project uses separate Gradle Test Suites or an **integrationTest** source set, make sure dependencies are added to **that suite/source set's classpath**; do not assume **testImplementation** is inherited.

For real tests with PostgreSQL/Kafka, add the corresponding Testcontainers modules and drivers to the **integration-test scope**; do not pull them into a slice that only mocks services. Keeping fewer dependencies usually helps slices boot faster and reduces unrelated configuration errors.

### 12.2. Context caching does not mean test data resets automatically

Spring TestContext can cache and reuse **ApplicationContext** instances across test classes with equivalent configurations. This is a major slice advantage:

- Builds the web layer once and reuses it across many methods, cutting startup cost.
- **@MockitoBean** and Spring-managed test mocks support resetting between tests under appropriate default config; nevertheless, each test must still stub the outputs it needs.
- Mutable **static** fields, stateful singletons, mutable `WebFilter`s, or caches modified explicitly by a test do not disappear merely because a new method starts.
- Different combinations of **@Import**, profiles, properties, and bean overrides can create **different cache keys**, leading to multiple contexts and slower startup.

Do not add **@DirtiesContext** to every **@WebFluxTest** class just because one test changed data in a mock service. Use mock reset mechanisms, build clean fixtures, and evict contexts only when beans/context state are mutated in ways unsafe for reuse.

### 12.3. Good fixtures for a web slice

Unlike database fixtures in full integration tests, fixtures in a web slice typically consist of:

| Fixture | Example | What to ensure |
|---|---|---|
| Request JSON | `orderId`, `sku`, `quantity` per contract | Clear which field creates the scenario |
| Service mock result | `Mono.just`, `Mono.empty`, `Mono.error` | Right publisher and branch under test |
| Authentication | Mock user/JWT, roles, CSRF per policy | Does not trigger unintended 401/403 |
| Custom advice/filters | `@Import` needed configuration | Do not pass while the component under test was never loaded |
| Serialization config | Jackson modules/custom codecs | Test uses the same codec the app commits to |
| Test properties | Profiles, converters, body size limits | Does not silently diverge web slice far from production contract |

A scenario with clear **Given–When–Then**:

~~~gherkin
Scenario: Web layer returns 409 when service signals out of stock
  Given mock ReservationService emits Mono.error(OutOfStockException)
  And ReservationExceptionAdvice is loaded
  And the request satisfies security if the endpoint is protected
  When POST /v1/reservations with valid JSON
  Then HTTP status is 409
  And response has code OUT_OF_STOCK
  And controller called service with the right DTO
~~~

**Do not** use a SQL fixture to set up “out of stock” in this test while merely mocking the service to return 409: that SQL is never accessed by the controller and misleads readers about scope. To prove real inventory triggers the service error, use a full integration test with a real database.

## 13. Application in the module's integration test suite

In this module, the ultimate objective is verifying interactions across **APIs, services, databases, messaging, and external dependencies**. A web slice is a **complementary protective layer** that pinpoints HTTP contract defects before exercising the entire path.

### 13.1. Tiered strategy for the reservation API

| Test layer | Example | Dependencies running for real | Primary assertion |
|---|---|---|---|
| Unit test | Function checking `available >= quantity` | None needed | Business rule correctness |
| **@WebFluxTest** | POST `quantity=0`; service emits `OutOfStockException` | WebFlux routing/validation/advice, mock service | 400/409/JSON/service not called when invalid |
| Repository integration | R2DBC queries, unique keys, migrations | Real PostgreSQL | Correct SQL/mapping/constraints |
| Component full integration | POST reservation then read DB | Real WebFlux app/service and PostgreSQL | 201 + one reservation + stock decremented properly |
| Messaging integration | Consumer receives `reservation.requested` | Real Kafka, consumer, and DB | Event processed, no duplicate writes on replay |
| System integration | Order emits event, Inventory handles it | Two real applications with related infrastructure | Consistent cross-system state |

When a full integration test fails with **409** instead of **201**, web slice results help localize the fault:

- If the web slice also fails with a mocked successful publisher: likely a bug in the controller, codec, or validation.
- If the web slice passes yet full integration fails: inspect service logic, repositories, fixtures, transactions, real data, or dependencies.
- If only system integration fails: inspect networking, auth, inter-team contracts, Kafka routing, rollout compatibility, and cross-system state.

This is a **diagnostic strategy**, not a mathematical proof that other layers are bug-free. One bug can affect multiple layers simultaneously; what matters is that each test clearly states the limits of its evidence.

### 13.2. Reactive API flow and transactions

Web slice tests using **mock services** create no DB transactions. Thus they cannot verify whether data commits/rolls back, isolation under concurrent requests, or whether R2DBC queries work properly.

In full integration tests, seed and observe real state:

~~~text
Given:
  SKU-A has available=3 in real PostgreSQL
  No reservation exists for ORD-A

When:
  POST /v1/reservations with quantity=3 through real server

Then:
  HTTP 201
  available is 0
  exactly one RESERVED reservation was saved
~~~

If the full test uses **RANDOM_PORT**, the JUnit method's transaction may differ from the server's transaction; do not rely on the test's **@Transactional** to roll back server-side commits. Fixture cleanup/DB reset must match the actual scope.

### 13.3. Messaging, retries, and eventual data

A WebFlux controller may only call a service returning **Mono<ReservationResponse>**, while the real service publishes events to Kafka. Inside **@WebFluxTest**, only the mock service exists, so it **does not prove** any event was published.

To test Kafka:

1. Start a real broker and consumer within test scope, usually via Testcontainers.
2. Create initial-state fixtures in the relevant database.
3. Trigger the real publish/consume path.
4. Wait for expected business state using deadline-bounded polling, avoiding fixed sleeps.
5. For duplicates/replay, conclude **idempotency** only with evidence that subsequent messages were consumed/processed or ignored; seeing one row after only the first publish can be a false positive.

**@WebFluxTest verifies the web-layer contract**, while transaction/message checks belong to broader integration suites.

## 14. Common configuration errors and anti-patterns

| Symptom | Possible cause | Resolution |
|---|---|---|
| **Failed to load ApplicationContext** due to missing `ReservationService` | `@WebFluxTest` does not load `@Service` | Add a mock bean at the web boundary; do not blindly switch to `@SpringBootTest` |
| **WebTestClient not injected** | Wrong WebFlux slice / auto-config, or wrong web stack | Check `@WebFluxTest`, webflux dependency, and test setup |
| **404 for a route that should exist** | Wrong controller selected, router not imported, wrong path mapping | Specify controllers, import router under test, verify path |
| **403 instead of 400 validation** | Security/CSRF blocked request before controller | Provide matching authentication/CSRF or verify test policy |
| **200 empty body instead of 404** | Controller received `Mono.empty()` without `defaultIfEmpty`/`switchIfEmpty` | Define empty mapping per contract and test it |
| **500 instead of 409** | Advice not loaded or `Mono.error` unmapped | `@Import` matching advice, assert code/status |
| **400 missing when `quantity=0`** | Missing validation provider/annotations or request bypassed validation | Check `@Valid`, constraints, and `starter-validation` |
| **Mock always returns null** | Reactive method unstubbed; Mockito default may not supply proper publisher | Explicitly stub `Mono`/`Flux` for the scenario |
| **Test only asserts `verify(service)`** | Does not check routing, JSON, status, or response body | Use `WebTestClient` to check the HTTP contract |
| **Test claims PostgreSQL works** | Service in slice is a mock | Run full integration test with real DB |
| **Tests unusually slow** | Importing too much config, mock variations creating distinct contexts, or `@DirtiesContext` abuse | Trim scope, share cache wisely, review bean overrides |
| **Both MVC and WebFlux enabled but wrong stack runs** | Boot prefers servlet when both starters exist | Confirm application type and pick `@WebMvcTest` or `@WebFluxTest` properly |
| **Unit tests green yet CI fails on Kafka** | Web slice does not load Kafka; failure is in another suite | Read messaging integration report and check broker/consumer |

### Anti-pattern 1: mocking the web controller itself

If a test directly calls **controller.reserve(...)** or stubs the controller/mapping with a mock, you bypass WebFlux handler mapping, binding, and validation. That is a unit/controller-method test, not a properly targeted **@WebFluxTest**.

### Anti-pattern 2: using a slice to claim transactions are right

A test mocking **ReservationService.reserve()** to return **Mono.just(RESERVED)** does not prove the repository committed. Put transaction assertions in tests with a real database, and keep web slice tests focused on status/contracts.

### Anti-pattern 3: pulling full application config into a slice

If you import all services, Kafka config, R2DBC config, and listeners, you bloat the web slice while still potentially missing conditions a full integration test needs. Pick the **right test level** instead of building a confusing hybrid.

### Anti-pattern 4: abusing sleep or testing async without subscribing

In reactive tests, a publisher may emit signals only when subscribed to. Inspecting a state variable **immediately after creating a Mono** without subscription can yield wrong results. `WebTestClient` handles HTTP exchanges properly; for deep Reactor logic or async messaging, use `StepVerifier`/Awaitility and goal-appropriate completion conditions.

## 15. Practical Exercises

### Exercise A — Create a web slice for an e-wallet API

Suppose **Wallet API** has:

~~~http
POST /v1/transfers
Content-Type: application/json

{"transferId":"TR-10","from":"A","to":"B","amount":500}
~~~

The application service returns **Mono<TransferResult>** or emits **InsufficientFundsException**. Propose:

1. **TransferRequest** using validation for `amount > 0` and required fields.
2. Controller returning **201** when the service succeeds.
3. **@RestControllerAdvice** mapping `InsufficientFundsException` to **409** with code **INSUFFICIENT_FUNDS**.
4. **@WebFluxTest** containing at least four cases: success, `amount=0`, missing `from`, and service error emission.
5. Assertion confirming the service is not called when validation fails.

**Hint:** Use `Mono.just`/`Mono.error` and `WebTestClient`. Do not seed a ledger in the web slice; testing “never double-debit” requires a real DB/ledger in another integration suite.

### Exercise B — Identify evidence and limits

A team claims: “Our WebFluxTest checks that Order Service successfully publishes to Kafka because mock OrderService returns `Mono.just(order)`.” Explain why that conclusion is invalid.

Redesign three tests:

- **Web slice:** verifies JSON, status, validation, and advice on Order Controller.
- **Component integration:** runs real Order Service, PostgreSQL, and Kafka; asserts order saved and event published.
- **System integration:** runs real Inventory consumer and checks post-event state.

Explain how to isolate **orderId**, **eventId**, topic/group, and cleanup under parallel CI execution.

### Exercise C — Investigate 403, 400, and 409

A POST test with `quantity=0` gets **403** instead of **400**. After adding a mock user, the test gets **403** again. Upon adding a CSRF token, it gets **400**. Another test mocks **Mono.error(OutOfStockException)** yet returns **500**.

Analyze the layers:

1. Authentication/authorization and CSRF before the controller.
2. Bean Validation and `@RequestBody` binding.
3. Reactive service publisher.
4. Controller advice and exception mapping.

Propose assertions at each layer and how to avoid making every test depend on an overly broad security configuration.

### Exercise D — Choose slice vs. full integration

Classify the following requirements into the appropriate test:

| Requirement | Option to consider | Explanation to present |
|---|---|---|
| GET non-existent `orderId` must return 404 | `@WebFluxTest` | `Mono.empty` → HTTP status |
| Negative quantity must be rejected before service | `@WebFluxTest` | Validation and no service invocation |
| R2DBC query must use the right SQL dialect | Repository integration + real PostgreSQL | No real DB in the web slice |
| Two concurrent orders compete for the last unit | Full integration with real DB | Transactions, concurrency, and invariants |
| Kafka consumer receives duplicate event without double-deducting stock | Messaging integration | Real consumer and target data |
| TLS between gateway and real API | HTTP/system integration | Context-bound `WebTestClient` opens no network |

Add **Given–When–Then** for at least two rows and state where assertions belong so results carry sufficient evidence.

## 16. Checklist before putting `@WebFluxTest` into CI

- [ ] Identified the SUT as the **reactive web layer**, not mistaken for a full integration test.
- [ ] Chose **@WebFluxTest** for Spring WebFlux and **@WebMvcTest** for Spring MVC matching the application stack.
- [ ] Specified controllers or routers/configuration to load; limited out-of-target imports.
- [ ] Out-of-slice service dependencies are supplied via mocks or test beans with clear roles.
- [ ] Selected **@MockitoBean** or compatible mock API matching the Spring Boot/Spring Framework version in use.
- [ ] Mocks return appropriate **Mono/Flux**; distinguished `Mono.just`, `Mono.empty`, `Mono.error`.
- [ ] Used **WebTestClient** to verify routing, HTTP status, headers, JSON, and validation.
- [ ] Invalid input tests send payloads proving absent field / null / 0 are distinct cases.
- [ ] Invalid tests verify the service is not called, avoiding false positives from earlier security rejection.
- [ ] Critical controller advice and `WebFilter`s are loaded and genuinely verified.
- [ ] If `SecurityWebFilterChain` is present, authentication and CSRF/JWT fixtures match production policy.
- [ ] For functional routing, imported the right `RouterFunction`/handler or picked an appropriate functional testing method.
- [ ] Do not use `@WebFluxTest` to claim databases, transactions, Kafka, or real external services work.
- [ ] Separate suites exist with PostgreSQL/R2DBC/Kafka Testcontainers and full `@SpringBootTest` for key integration invariants.
- [ ] Fixtures do not share mutable global state; context cache is used properly without abusing `@DirtiesContext`.
- [ ] Async/streaming tests handle subscription, cancellation/timeouts, and appropriate verification conditions.
- [ ] CI has Gradle/JUnit Platform running the right test groups, saving reports, and failing when assertions fail.

**Key Takeaways:** **@WebFluxTest** verifies the **real reactive web layer**—routing, binding, validation, filters, security, and how controllers turn **Mono/Flux** into HTTP responses—within a small, fast, clearly responsible Spring test slice. It does not prove persistence or messaging outside the slice. Paired properly with **@SpringBootTest**, **JUnit**, **Spring TestContext**, and **Testcontainers**, it forms a testing strategy that gives fast feedback on HTTP contracts while still protecting real data and interactions in CI.
