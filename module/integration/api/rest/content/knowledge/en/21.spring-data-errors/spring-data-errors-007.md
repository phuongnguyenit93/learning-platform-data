# `@ExceptionHandler` and `@RestControllerAdvice`

> **Module:** `INTEGRATION_API_REST` — **Spring Data and Errors** chapter. This lesson builds an error contract for REST APIs using **Spring MVC, Java 17+, `@ExceptionHandler`, `@RestControllerAdvice`, `ResponseEntityExceptionHandler`, and `ProblemDetail`**. Learners distinguish errors from HTTP, validation, business logic, data access, and security; write APIs with stable status codes, error payloads, MockMvc tests, and clear OpenAPI documentation.

## 1. When a REST API Returns Inconsistent Errors

For example, `GET /v1/orders/ord_missing` cannot find an order, `POST /v1/orders` with `{"quantity":0}` fails validation, and `POST /v1/orders/ord_916/cancellations` tries to cancel a delivered order. If all of these become `500 Internal Server Error` or `200 {"success":false}`, clients cannot tell whether to **fix input**, **re-read state**, or **report an infrastructure outage**.

A solid contract simultaneously ensures:

1. **HTTP statuses reflect root causes** — 400, 404, 409… instead of 500 for everything.
2. **Stable, machine-readable error bodies**, e.g., `application/problem+json` with `type` and `code`.
3. **No sensitive data leaks** — never return stack traces, SQL, tokens, or another tenant's records.
4. **Separation between where errors are detected and where they are translated** — services express business meaning; the HTTP boundary maps them to responses.

**Objective:** implement local/global handlers, `ProblemDetail`, security, JPA error handling, and contract testing.

## 2. What Do `@ExceptionHandler` and `@RestControllerAdvice` Solve?

`@ExceptionHandler` handles one or more exceptions on a **specific controller** or a **global advice**. `@RestControllerAdvice` combines `@ControllerAdvice` and `@ResponseBody` behavior, allowing handlers to return JSON/`ProblemDetail` without adding `@ResponseBody` per method. See Section 6 for a complete example; avoid copying the same handler into every controller.

| Approach | Scope | Typically Used When |
|---|---|---|
| `@ExceptionHandler` inside a controller | That controller only | A specialized exception meaningful only on that endpoint |
| `@RestControllerAdvice` | Multiple controllers, optionally scoped | Standardizing domain, validation, input, and technical errors |
| `ResponseEntityExceptionHandler` | Base class for MVC advice | Customizing handling for exceptions Spring MVC already supports |
| Spring Security entry point / access denied handler | Security filter chain | Authentication/authorization errors occurring **before MVC** |
| Spring Boot error dispatch (`/error`) | Remaining error path depending on config | Fallback not handled by MVC exception resolvers |

Do not force every error source into a single `@RestControllerAdvice`. **Pre-controller authentication failures** and certain servlet filter errors generally do not go through MVC exception handling.

### 2.1. Exception Handling Flow

~~~mermaid
flowchart TD
    A["HTTP request"] --> S{"Security filter chain"}
    S -- "401/403" --> SE["AuthenticationEntryPoint / AccessDeniedHandler"]
    S -- "Allowed" --> M["DispatcherServlet, handler mapping, MVC"]
    M --> C["Controller -> Service -> Repository"]
    C --> X{"Exception?"}
    X -- "No" --> OK["2xx response"]
    X -- "Yes" --> R["HandlerExceptionResolver chain"]
    R --> H{"Matching @ExceptionHandler?"}
    H -- "Yes" --> PD["Status + ProblemDetail"]
    H -- "No" --> F["Default resolver or /error fallback"]
~~~

In Spring MVC, relevant exception resolvers include `ExceptionHandlerExceptionResolver` (supporting `@ExceptionHandler`), `ResponseStatusExceptionResolver` (e.g., `@ResponseStatus`, `ResponseStatusException`), and `DefaultHandlerExceptionResolver` (many standard MVC errors). Application configuration may add or customize resolvers. **Never claim every exception passes through one single method.**

### 2.2. Local Handlers, Global Advice, and Precedence

Among matching MVC handlers, a **controller-local `@ExceptionHandler`** normally takes precedence over global advice. With multiple `@ControllerAdvice` beans, `@Order`/`Ordered` influences precedence; specific exception types and cause chains also participate in handler selection.

Design to avoid conflicts:

- Have **one single place** responsible for each framework error group (validation, JSON parsing, media type) within a given scope.
- Use one shared global advice for common domain errors; use local handlers only when a difference has a business reason.
- Avoid multiple advices defining high-priority catch-all `Exception.class` handlers, which can shadow specialized handlers in other advices.
- Never rely on Java method names to choose a handler; **exception type and scope** are what matter.

`@RestControllerAdvice(basePackages = "com.example.orders.api")` can restrict which controllers it applies to. Filters like `assignableTypes` and `annotations` are also available; test against your actual package layout. Avoid overly broad advice that accidentally alters the error contract of admin/actuator endpoints or HTML-serving controllers.

## 3. Pick HTTP Statuses Before Writing Exception Handlers

Exceptions are a Java control-flow mechanism; **HTTP statuses must be driven by the meaning of the failure**.

| Condition | Typically Suitable Status | Client Handling Hint |
|---|---|---|
| Malformed JSON, missing body, or unparseable query/path | **400 Bad Request** | Fix request |
| DTO violates Bean Validation (e.g., `quantity=0`) | **400** (or 422 per contract) | Display field errors |
| Authenticated, but resource is outside permissions | **403**, or **404** per existence-hiding policy | Do not probe other resources |
| No valid token | **401 Unauthorized** | Re-authenticate per appropriate flow |
| Visible resource not found | **404 Not Found** | Stop using ID or check URI |
| Business state disallows action | **409 Conflict** | Re-GET resource or change action |
| `If-Match` sent but mismatched | **412 Precondition Failed** | Fetch latest version and resolve conflict |
| Endpoint mandates precondition but request omits it | **428 Precondition Required** | Send strong ETag/If-Match per contract |
| Syntactically valid request violating a defined content rule | **422 Unprocessable Content** if chosen by contract | Fix data |
| Exceeded rate/quota | **429 Too Many Requests** | Back off, inspect `Retry-After` |
| Unexpected DB/network error or bug | **500/503** depending on type | Do not retry indefinitely; inspect server |

Do not default every `DataIntegrityViolationException` to 409: business unique constraints may be conflicts, whereas FK/schema bugs can be 5xx. Services must classify by constraint and domain.

### 3.1. Errors Are Part of the API Contract

A REST API publishes resources, URIs, methods, and success statuses, and must also publish **predictable client failures**. For example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "code": "ORDER_NOT_CANCELLABLE",
  "detail": "Đơn hàng đã giao, không thể yêu cầu hủy."
}
~~~

`code` is an application-defined **extension member**; Spring does not automatically supply a standard business code set. Clients should rely on HTTP status, `type`, and/or a stable `code`, **never matching `detail` verbatim** because `detail` wording or language may change.

## 4. Use `ProblemDetail` Instead of Ad-Hoc Error JSON

Spring Framework 6 supports `ProblemDetail` and `ErrorResponse` to represent **Problem Details for HTTP APIs (RFC 9457)**. For older systems, RFC 7807 was its predecessor; new APIs can follow RFC 9457.

| Property | Meaning | Recommended Rule |
|---|---|---|
| `type` | URI identifying the problem category | Stable, optionally linking to docs |
| `title` | Short, human-readable summary | Contains no sensitive data |
| `status` | HTTP status code of this error response | Matches the status line |
| `detail` | Specific error explanation | Safe, leaks no SQL/stack trace |
| `instance` | URI referencing this occurrence if applicable | Contains no tokens, secrets, or sensitive paths |
| `code` | API extension business code | For client branching, version-stable |
| `errors` | Extension list of field errors | Cap element count, return only safe field/code |
| `traceId` | Extension tracing ID | Use system-issued value, never trust arbitrary raw headers |

Validation example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Invalid request",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "errors": [
    {"field": "productId", "code": "NotBlank"},
    {"field": "quantity", "code": "Min"}
  ]
}
~~~

Avoid echoing `rejectedValue`: inputs such as passwords, cards, identifiers, or free-form text can appear in validation errors. For nested field errors, normalize field names/paths and limit length to avoid oversized responses.

`ResponseStatusException` is handy for simple HTTP errors in controllers. Services and repositories should not depend directly on HTTP; use domain exceptions and advice so the same service can also serve batch/job consumers.

## 5. Java/Spring Example: Controller, Service, and Domain Exceptions

Examples use Java 17, Spring Boot 3.x, Spring MVC 6.x, Bean Validation, and Spring Security. These are slices illustrating separation of responsibilities; running them in production requires dependencies, authentication configuration, entities/repositories, and transactions.

### 5.1. Request DTO Accepts No Internal Fields

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record NewOrderRequest(
    @NotBlank String productId,
    @NotNull @Min(1) Integer quantity
) {}

public record OrderView(
    String id,
    String status,
    String currency,
    String totalAmount
) {}
~~~

Do not let clients supply `ownerId`, `tenantId`, `status=PAID`, or `totalAmount` by binding request JSON directly to an entity. The server must verify identity, look up the product, and run business calculations.

### 5.2. Controller Expresses the Happy Path Without Building Error JSON

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderView read(@PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        return service.getVisible(jwt.getSubject(), id);
    }

    @PostMapping(consumes = "application/json",
                 produces = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    public ResponseEntity<OrderView> create(
            @AuthenticationPrincipal Jwt jwt,
            @Valid @RequestBody NewOrderRequest input) {
        OrderView created = service.create(jwt.getSubject(), input);
        return ResponseEntity.created(
            URI.create("/v1/orders/" + created.id()))
            .body(created);
    }

    @PostMapping("/{id}/cancellations")
    @PreAuthorize("hasAuthority('SCOPE_orders.cancel')")
    public ResponseEntity<Void> requestCancellation(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        service.cancel(jwt.getSubject(), id);
        return ResponseEntity.noContent().build();
    }
}

public interface OrderService {
    OrderView getVisible(String subject, String id);
    OrderView create(String subject, NewOrderRequest request);
    void cancel(String subject, String id);
}
~~~

In this example contract, successful `GET` returns `200`, `POST` creating a resource returns `201 Location`, and synchronous cancellation returns `204`. If cancellation runs asynchronously, the contract can use `202 Accepted` and an operation monitor. `@Valid` makes Spring validate the DTO; errors can become `MethodArgumentNotValidException` and be handled in advice.

**Security note:** `jwt.getSubject()` is only trustworthy once the OAuth2 Resource Server has validated the token. The service must add tenant/project scope from a trusted source and **object-level authorization**. If an order is outside permissions, it can throw `OrderNotFoundException` per an existence-hiding policy. `@PreAuthorize` requires method security to be enabled; it does not replace per-order authorization.

### 5.3. Domain Exceptions Are HTTP-Independent

Services can throw dedicated `RuntimeException` classes such as `OrderNotFoundException`, `OrderNotCancellableException`, `InvalidOrderRuleException`, or `StaleOrderVersionException`. Each class is application-defined; they **carry neither HTTP statuses nor public messages**. Advice translates the domain cause to HTTP instead of exposing `exception.getMessage()` directly as `detail`.

## 6. `@RestControllerAdvice` Standardizes Domain Errors

Spring Framework 6 provides `ProblemDetail.forStatusAndDetail(...)`. The advice below handles domain exceptions while extending `ResponseEntityExceptionHandler` to customize certain MVC errors.

~~~java
import java.net.URI;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@Order(Ordered.HIGHEST_PRECEDENCE)
@RestControllerAdvice
public class OrderErrorAdvice
        extends ResponseEntityExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> notFound(
            OrderNotFoundException ex) {
        return response(HttpStatus.NOT_FOUND,
            "order-not-found", "ORDER_NOT_FOUND",
            "Order not found",
            "No accessible order was found.");
    }

    @ExceptionHandler(OrderNotCancellableException.class)
    public ResponseEntity<ProblemDetail> notCancellable(
            OrderNotCancellableException ex) {
        return response(HttpStatus.CONFLICT,
            "order-not-cancellable", "ORDER_NOT_CANCELLABLE",
            "Order cannot be cancelled",
            "Current state does not allow cancelling this order.");
    }

    private ResponseEntity<ProblemDetail> response(
            HttpStatus status, String typeSlug, String code,
            String title, String publicDetail) {
        ProblemDetail problem =
            ProblemDetail.forStatusAndDetail(status, publicDetail);
        problem.setType(URI.create(
            "https://api.example.test/problems/" + typeSlug));
        problem.setTitle(title);
        problem.setProperty("code", code);

        return ResponseEntity.status(status)
            .contentType(MediaType.parseMediaType(
                "application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }
}
~~~

This snippet implements two mappings: `OrderNotFoundException → 404` and `OrderNotCancellableException → 409`. In a real API, add `@ExceptionHandler(InvalidOrderRuleException.class)` returning **422** per contract and `@ExceptionHandler(StaleOrderVersionException.class)` returning **412** when `If-Match` actually fails to match; missing a required precondition is **428**.

Do not throw `StaleOrderVersionException` for every `OptimisticLockingFailureException` on every endpoint: only use `412` when a corresponding HTTP precondition was evaluated. For commands without `If-Match`, examine the contract and conflict cause before choosing `409` or a retry strategy.

`@Order(Ordered.HIGHEST_PRECEDENCE)` merely illustrates advice ordering; an overly broad handler at high precedence can shadow other handlers.

### 6.1. Field Validation Differs from Domain Validation

`@Valid @RequestBody` validates the DTO (e.g., `quantity < 1`) → **400 VALIDATION_FAILED** in this contract. A discontinued product is a domain error → **422 ORDER_RULE_VIOLATION**. Other APIs might use 422 for both; keep docs and tests consistent.

## 7. Customizing Spring MVC Errors via `ResponseEntityExceptionHandler`

Spring MVC includes built-in exceptions for body reading, validation, media types, argument conversion, and more. If an advice **already extends `ResponseEntityExceptionHandler`**, the right approach is to **override the supported `handle...` methods** rather than adding another `@ExceptionHandler(MethodArgumentNotValidException.class)` for an exception type already registered by the superclass. Adding both can create duplicate or ambiguous handlers.

### 7.1. Overriding Validation and JSON Parsing

Add these methods **inside `OrderErrorAdvice` in Section 6** rather than declaring a second advice with overlapping handlers:

~~~java
// Imports for URI, List, Map, HTTP types, WebRequest,
// and MVC exceptions should be added to OrderErrorAdvice.
@Override
protected ResponseEntity<Object> handleMethodArgumentNotValid(
        MethodArgumentNotValidException ex,
        HttpHeaders headers,
        HttpStatusCode status,
        WebRequest request) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.BAD_REQUEST, "Input data is invalid.");
    problem.setType(URI.create(
        "https://api.example.test/problems/validation-failed"));
    problem.setTitle("Invalid request");
    problem.setProperty("code", "VALIDATION_FAILED");

    List<Map<String, String>> errors =
        ex.getBindingResult().getFieldErrors().stream()
            .limit(20)
            .map(err -> Map.of(
                "field", err.getField(),
                "code", err.getCode() == null
                    ? "INVALID" : err.getCode()))
            .toList();
    problem.setProperty("errors", errors);
    return mvcProblem(ex, headers, problem, request);
}

@Override
protected ResponseEntity<Object> handleHttpMessageNotReadable(
        HttpMessageNotReadableException ex,
        HttpHeaders headers,
        HttpStatusCode status,
        WebRequest request) {
    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.BAD_REQUEST, "Body is unreadable or has invalid types.");
    problem.setType(URI.create(
        "https://api.example.test/problems/malformed-body"));
    problem.setTitle("Invalid request body");
    problem.setProperty("code", "MALFORMED_BODY");
    return mvcProblem(ex, headers, problem, request);
}

private ResponseEntity<Object> mvcProblem(
        Exception ex, HttpHeaders originalHeaders,
        ProblemDetail body, WebRequest request) {
    HttpHeaders safe = new HttpHeaders();
    safe.putAll(originalHeaders);
    safe.setContentType(MediaType.parseMediaType(
        "application/problem+json"));
    safe.setCacheControl(CacheControl.noStore());
    return handleExceptionInternal(ex, body, safe,
        HttpStatus.BAD_REQUEST, request);
}
~~~

The override signatures use Spring Framework 6's `HttpStatusCode`; add imports matching your version. These are **methods added to the advice**, not a standalone file. Parsing/validation can happen before the controller runs.

For validation on `@RequestParam`/`@PathVariable` or method-level constraints, Spring can throw an exception **other than `MethodArgumentNotValidException`** (e.g., `HandlerMethodValidationException` in supported versions). Test your exact version and validation usage rather than assuming one override covers every case.

### 7.2. What Happens with 405, 406, and 415?

`ResponseEntityExceptionHandler` already provides framework handling for **405** (method not allowed), **406** (unacceptable `Accept`), and **415** (unsupported request `Content-Type`). No need to re-register them just to return default statuses. When customizing bodies, test content negotiation: a client accepting only XML might not read `application/problem+json`; an empty-body `406` may be more appropriate than forcing JSON.

## 8. Security: `@RestControllerAdvice` Does Not Replace Spring Security

Spring Security typically inspects requests in the **filter chain before reaching controllers**. Thus:

- Missing or invalid token → **401** via `AuthenticationEntryPoint`.
- Authenticated caller lacking permission → **403** via `AccessDeniedHandler` or the appropriate security mechanism.
- Caller knows an order ID from another tenant → enforce **object-level authorization** in service/repository; may return **404** if policy hides existence.

A generic MVC `@ExceptionHandler(SecurityException.class)` **does not guarantee** handling errors emitted by security filters before `DispatcherServlet`. Configure entry point and denied handler for JSON APIs.

### 8.1. Wiring Error Handlers into the Filter Chain

Example **partial `HttpSecurity` configuration** (entry point/denied handler beans and authorization rules must be defined separately):

~~~java
http.exceptionHandling(errors -> errors
    .authenticationEntryPoint(apiAuthenticationEntryPoint)
    .accessDeniedHandler(apiAccessDeniedHandler));
// Then configure authorizeHttpRequests, OAuth2 Resource Server/JWT,
// and call http.build() in the SecurityFilterChain bean.
~~~

`apiAuthenticationEntryPoint` writes status **401**, a `WWW-Authenticate` header matching the Bearer contract, and a public `ProblemDetail`; `apiAccessDeniedHandler` writes **403**. You can use Jackson `ObjectMapper` to serialize `ProblemDetail` after setting `Content-Type: application/problem+json` and `Cache-Control: no-store`. Extract a shared problem factory if you want the exact same format as MVC. **Never** put `exception.getMessage()`, tokens, or stack traces into the body; handle detailed `WWW-Authenticate` rules per OAuth2 Bearer specs.

### 8.2. Hiding Information While Staying Observable

A `404` can mask both non-existent resources and unauthorized resources. Internal audits distinguish causes if needed without leaking owner/tenant. For `traceId`, use an ID verified by the gateway/server rather than raw headers, URLs, or queries containing tokens.

## 9. Spring Data: Classifying Persistence Exceptions

Spring Data/JPA provides technical exceptions. They **do not decide** HTTP statuses on their own:

| Exception/Mechanism | Common Cause | Decision at Service/Boundary |
|---|---|---|
| `EmptyResultDataAccessException` / empty Optional | No matching row | Translate to `OrderNotFoundException` if appropriate per policy |
| `DataIntegrityViolationException` | Unique/FK/constraint | Inspect specific constraint; domain conflict may be 409, other bugs 5xx |
| `OptimisticLockingFailureException` | Stale version or concurrent update | `412` for failed `If-Match` per contract, otherwise consider 409/retry |
| `DataAccessResourceFailureException` | DB connection/infrastructure | 503/500 depending on state; log and alert, never expose JDBC URL |
| Transaction rollback/commit failure | Transaction did not complete | Never emit success before commit; verify state and idempotency |

For example, a `@Transactional` service checks tenant permission, loads the entity, verifies state, updates, and commits. If optimistic locking throws on flush/commit, **the transaction has failed**; never catch the exception and return `200` as if the write succeeded. For conditional writes with `If-Match`, the adapter/service must identify the failed precondition to map `412` accurately.

**Never map every `RuntimeException` to 400**, because bugs, misconfigurations, SQL errors, or response serialization failures would be disguised as client errors. Unexpected errors should hit a 5xx fallback path, log with a correlation ID, hide details, and increment metrics; never catch broadly and swallow errors without alerting operations.

## 10. OpenAPI 3.1: Documenting Errors as Part of the Contract

Document meaningful statuses for clients, not just `200` and `500`. A concise OpenAPI snippet:

~~~yaml
openapi: 3.1.0
info: {title: Orders API, version: 1.0.0}
paths:
  /v1/orders:
    post:
      security: [{bearerAuth: []}]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId, quantity]
              additionalProperties: false
              properties:
                productId: {type: string, minLength: 1}
                quantity: {type: integer, minimum: 1}
      responses:
        '201':
          description: Order created successfully
          headers:
            Location:
              schema: {type: string, format: uri-reference}
        '400': {$ref: '#/components/responses/ProblemResponse'}
        '401': {description: Unauthenticated}
        '403': {description: Forbidden}
        '422': {$ref: '#/components/responses/ProblemResponse'}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  responses:
    ProblemResponse:
      description: Error following Problem Details
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/Problem'}
  schemas:
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
~~~

In a full spec, also document `GET /orders/{id}` (404), cancellation (409), conditional updates (412/428), and 429/503 with `Retry-After` where applicable. `errors` is an optional `ProblemDetail` extension. **OpenAPI does not map exceptions by itself**; runtime code and tests must enforce the contract.

## 11. Testing with MockMvc and Persistence Tests

The matrix must cover **HTTP status, safe body, and unchanged data on failure**:

| Test | Expectation |
|---|---|
| GET authorized ID that does not exist | `404` + `ORDER_NOT_FOUND` |
| GET ID outside tenant | `404` per policy; no owner/tenant leaked |
| POST malformed body | `400` + `MALFORMED_BODY` |
| POST missing productId/quantity=0 | `400` + `VALIDATION_FAILED`, bounded field list |
| POST violating domain rule | `422` + `ORDER_RULE_VIOLATION` |
| POST cancellation when order already shipped | `409` + `ORDER_NOT_CANCELLABLE` |
| Update with stale `If-Match` | `412` and no overwrite |
| Missing/invalid token | `401` from security filter, service not called |
| Missing scope | `403`, service not called |
| Unexpected DB exception | 5xx hiding SQL/stack; logged internally |
| `Accept: application/xml` when only JSON supported | Appropriate negotiation error; do not force JSON |
| Two advices with overlapping handlers | Context startup test catches ambiguous mapping |

Example assertions (assuming `@WebMvcTest`, Spring Security Test, `OrderErrorAdvice`, and mocked `OrderService`):

~~~java
// Static imports for MockMvc, Mockito BDD, SecurityMockMvc,
// jsonPath, status, content...
given(service.getVisible("user_A", "ord_missing"))
    .willThrow(new OrderNotFoundException());

mockMvc.perform(get("/v1/orders/ord_missing")
        .with(jwt()
            .jwt(token -> token.subject("user_A"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.read")))
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isNotFound())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.parseMediaType("application/problem+json")))
    .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"))
    .andExpect(jsonPath("$.status").value(404));

mockMvc.perform(post("/v1/orders")
        .with(jwt().authorities(new SimpleGrantedAuthority(
            "SCOPE_orders.write")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"productId\":\"\",\"quantity\":0}"))
    .andExpect(status().isBadRequest())
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));
~~~

MockMvc checks the HTTP boundary, **not DB rollbacks or real ACLs**. Use integration tests for constraints, versions, tenants, and commits; verify `errors` does not leak sensitive inputs. 401/403 tests must traverse real security filters.

## 12. Hands-On Exercise: Standardizing Order API Errors

**Context:** An API has `GET /v1/orders/{id}`, `POST /v1/orders`, and `POST /v1/orders/{id}/cancellations`. Currently, controllers catch every `Exception` and return `200 {"error": "..."}`. Refactor it to:

1. Separate request DTO, entity, and response DTO; apply Bean Validation to `productId` and `quantity`.
2. Define exceptions `OrderNotFound`, `OrderNotCancellable`, and a domain validation error; justify choosing `404/409/422`.
3. Write `@RestControllerAdvice` returning `ProblemDetail` with safe `type`, `status`, `code`, and `detail`.
4. Extend `ResponseEntityExceptionHandler` and override malformed JSON/`@Valid` handling; avoid duplicate handler registrations.
5. Design `AuthenticationEntryPoint`/`AccessDeniedHandler` so 401/403 align with policy; never trust guessable IDs.
6. Document error codes in OpenAPI; use MockMvc to test at least eight scenarios, including DB errors and cross-tenant users.

**Hints:** for a `POST` with a missing field, the controller is not even called, yet the advice still handles it. For a shipped order, the service throws a domain exception and the advice returns 409. If the DB temporarily drops connection, never turn it into 400 or return SQL errors. **Security does not live in the error JSON structure**: every GET/POST must still verify permissions and tenant on the server.

## 13. Remember

`@ExceptionHandler` handles exceptions **meaningful within a controller's scope**, while `@RestControllerAdvice` standardizes error mapping across controllers. With Spring 6, `ProblemDetail` and `ResponseEntityExceptionHandler` enforce consistent HTTP statuses and Problem Details; for MVC exceptions already handled by the superclass, **override** rather than registering duplicates.

Classify errors by root cause, **not merely by Java exception class name**. Use 400 for invalid requests, 404/409/412 for appropriate resource/state situations, 401/403 via security, and 5xx for unexpected failures. Always verify **status, leak-free body, access control, and update integrity** with tests.
