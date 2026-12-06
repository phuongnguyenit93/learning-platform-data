# ResponseEntityExceptionHandler and Framework Error Handling

> **Module:** INTEGRATION_API_REST — learn REST API design around resources, URIs, HTTP methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, errors, and testing with Java/Spring.  
> **Chapter:** Spring Data and Errors.  
> **Focus:** Use `ResponseEntityExceptionHandler` in Spring MVC to convert **framework-detected errors** into consistent HTTP responses, distinguishing them from business errors and Spring Security errors.

## 1. Why Do Framework Errors Need a Separate Contract?

Consider an order creation endpoint:

```http
POST /api/orders HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{"customerId":"cus-17","quantity":"hai"}
```

`quantity` should be an integer. Before calling the service, Spring MVC must decode the JSON and convert types into the DTO. If the string `"hai"` cannot convert to `int`, the controller may **never be invoked**, yet the client still needs a clear response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/malformed-request",
  "title": "Invalid request payload",
  "status": 400,
  "detail": "JSON body does not match the data format required by the API."
}
```

Another request has a well-typed body that violates `@Min(1)`:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{"customerId":"cus-17","quantity":0}
```

This may also be `400`, yet it goes through **validation failure**, not JSON parsing failure. If a resource already exists and is business-locked, the service needs `409`. If unauthorized, Spring Security may block at the filter before Spring MVC.

**Objective:** establish a unified error-handling layer without conflating these causes, leaking internal exceptions, or dropping protocol headers such as `Allow` or `WWW-Authenticate`.

After this lesson, you will be able to:

1. Explain the role of `ResponseEntityExceptionHandler` in Spring MVC's error-handling chain.
2. Recognize exceptions from **binding, validation, converters, routing, and content negotiation**.
3. Override the right `handle...` hooks without registering duplicate handlers.
4. Return `ProblemDetail` (RFC 9457) with status and sufficient safe details, without leaking data.
5. Connect Spring Data, domain services, and Spring Security errors properly.
6. Write OpenAPI specs and MockMvc tests verifying **status + headers + body**.

## 2. Where Can Errors Occur Along the HTTP Path?

```mermaid
flowchart TD
    C["HTTP client"] --> F["Servlet filters / Spring Security"]
    F --> D["DispatcherServlet + HandlerMapping"]
    D --> A["Argument binding + converters + validation"]
    A --> CTRL["Controller → Application service"]
    A -->|Framework error| E["HandlerExceptionResolver / ControllerAdvice"]
    CTRL -->|Domain error| E
    CTRL -->|Success| R["ResponseEntity / message converter"]
    E --> P["ProblemDetail + status + headers"]
    P --> C
    R --> C
    F -->|401/403 before MVC| SEC["AuthenticationEntryPoint / AccessDeniedHandler"]
    SEC --> C
```

In **Spring MVC**, `@ControllerAdvice` and `@ExceptionHandler` are used by the framework to pick a handler when an exception occurs within MVC processing. `ResponseEntityExceptionHandler` is a base class for `@ControllerAdvice` that already implements handling for many standard Spring MVC exceptions.

Responsibilities to separate:

| Layer | Example Error | Typically Handled By? |
|---|---|---|
| Servlet/filter/security | Missing token, invalid token, insufficient permission | Spring Security entry point/denied handler |
| Routing/HTTP method | Path not matched, `POST` on GET-only route | Spring MVC exception resolver |
| Message conversion | Broken JSON, unreadable type, wrong `Content-Type` | Spring MVC + `ResponseEntityExceptionHandler` |
| Binding/validation | Missing query param, `@Valid` failure | Spring MVC + `ResponseEntityExceptionHandler` |
| Domain/application service | Expired order, duplicate code, stale version | Business exception + advice |
| Repository/database | Unique constraint, optimistic lock, lost DB connection | Service translates meaningfully; 500/503 if unexpected |
| Response serialization | DTO fails to serialize to JSON | Server error, never blamed on client |

**Key point:** centralized error handling does not mean every exception becomes 400. Distinguish whether the sender can fix the request or the server must fix its own failure.

## 3. What Is ResponseEntityExceptionHandler?

`ResponseEntityExceptionHandler` is a **Spring MVC** base class providing `@ExceptionHandler` methods for many framework errors and `protected handle...` hooks to customize status, headers, and body. In Spring 6.x, it supports `ProblemDetail`/`ErrorResponse`.

```java
@RestControllerAdvice
class ApiErrorAdvice extends ResponseEntityExceptionHandler {
    // Override protected handle... for framework errors.
    // Use @ExceptionHandler for custom business exceptions.
}
```

| Important Hook | Reason to Customize |
|---|---|
| `handleMethodArgumentNotValid` | Return field/code details from Bean Validation |
| `handleHttpMessageNotReadable` | Hide Jackson internals/raw input details |
| `handleHttpMediaTypeNotSupported` | Report supported request media types |
| `handleHttpMediaTypeNotAcceptable` | Report Accept/negotiation errors |
| `handleHttpRequestMethodNotSupported` | Preserve 405 and the `Allow` header |
| `handleHandlerMethodValidationException` | Preserve input vs return validation distinction |
| `handleExceptionInternal`, `createResponseEntity` | Standardize responses in a common hook |

**Do not re-declare `@ExceptionHandler(MethodArgumentNotValidException.class)`** inside a class extending `ResponseEntityExceptionHandler`: the superclass already registers a handler for it, which can cause ambiguous mapping. **Override** the matching hook instead. Only add dedicated `@ExceptionHandler` methods for domain exceptions such as `OrderNotFoundException`.

This class is not a catch-all for every library or Spring Security filter. Hook signatures depend on the Spring Framework version; examples below use `HttpStatusCode` from Spring MVC 6.x, not the older `HttpStatus` signature.

## 4. Distinguishing Framework Exceptions

| Exception | Cause | Typical Status |
|---|---|---|
| `HttpMessageNotReadableException` | Invalid JSON syntax or un-deserializable content | 400 |
| `MethodArgumentNotValidException` | `@Valid` on DTO fails after binding | 400 |
| `HandlerMethodValidationException` | Constraint directly on method | 400 **input**, 500 **return** |
| `MissingServletRequestParameterException` / binding | Missing required query/header | 400 |
| `TypeMismatchException` | Path/query fails to convert to Long/int | 400 |
| `HttpMediaTypeNotSupportedException` | Unsupported request `Content-Type` | 415 |
| `HttpMediaTypeNotAcceptableException` | Cannot satisfy `Accept` | 406 |
| `HttpRequestMethodNotSupportedException` | Wrong HTTP method for route | 405 + `Allow` |
| `NoHandlerFoundException`/`NoResourceFoundException` | URI has no handler/resource | 404 depending on config |
| `MaxUploadSizeExceededException` | Multipart exceeds limit | 413 |
| `AsyncRequestTimeoutException` | Async request timeout | Usually 503 |
| `HttpMessageNotWritableException` | Server cannot serialize response body | 500 |
| `ResponseStatusException`/`ErrorResponseException` | Exception carrying explicit status | Exception's status |

### 4.1. Three Errors on POST with Different Causes

```java
record CreateOrder(@NotBlank String customerId,
                   @Min(1) int quantity) {}

@PostMapping(path="/api/orders", consumes="application/json",
             produces="application/json")
ResponseEntity<OrderView> create(
        @Valid @RequestBody CreateOrder body) {
    OrderView order = service.create(body);
    return ResponseEntity.created(
        URI.create("/api/orders/" + order.id())).body(order);
}

@GetMapping(path="/api/orders/{id}", produces="application/json")
OrderView get(@PathVariable Long id) {
    return service.findVisible(id);
}
```

| Request | Error Path |
|---|---|
| Body `{"quantity":"abc"}` | Conversion/JSON → `HttpMessageNotReadableException`, 400 |
| Body `{"customerId":"cus-17","quantity":0}` | DTO bound; `@Min(1)` → `MethodArgumentNotValidException`, 400 |
| `Content-Type: text/plain` | Handler only accepts JSON → 415 |
| `Accept: application/xml`, controller only `produces=json` | 406 |
| DELETE on GET-only URI | 405, `Allow` |
| `@PathVariable Long id` receives `abc` | Type mismatch, 400 |

`@Valid` **cannot** fix malformed JSON: the converter must build the DTO before Bean Validation runs. `HandlerMethodValidationException` in Spring MVC 6.1+ can occur on `@RequestParam @Min(1)`; if using proxy-style `@Validated` or another framework/version, you may see `ConstraintViolationException`. Test the actual exception type; **never turn return-value validation failures into 400** since those indicate a server error.

Handlers for 404/405/415 depend on routing, static-resource configuration, and Spring version. Never assume every bad URI goes through the same exception.

## 5. Problem Details and Error Code Semantics

Spring supports `ProblemDetail` per **RFC 9457**. Illustrative error body:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/request-validation",
  "title": "Invalid data",
  "status": 400,
  "detail": "One or more fields do not satisfy the API contract.",
  "violations": [{"field":"quantity","code":"Min"}]
}
```

`type` identifies a stable error category; `title` summarizes; `status` must match HTTP; `detail` contains only safe text; `instance` (if present) identifies the occurrence. `violations` is an **API extension**, not a mandatory RFC field. Clients should branch on `type`/field codes rather than regex-parsing `detail`.

| Status | When Used | Distinguished From |
|---|---|---|
| `400` | Input JSON/binding/validation invalid per policy | 500 caused by server |
| `404` / `405` | Resource/route missing; method disallowed | 405 requires `Allow` |
| `406` / `415` | Cannot produce response matching Accept; unsupported request Content-Type | Opposite negotiation directions |
| `413` | Payload too large | 415 wrong media type |
| `409` | Business state conflict | 412 for stale precondition |
| `412` / `428` | Stale `If-Match`; missing required precondition | 409 |
| `422` | Understandable content violating processing rules | 400 malformed |
| `500` | Server/serialization error | Never coerce into 400 |

There is no need to move all Bean Validation to `422`: pick a consistent policy and publish it in OpenAPI.

## 6. Implementing @RestControllerAdvice Properly

Spring MVC 6.x example, overriding existing hooks instead of registering duplicate handlers. DTOs, services, and business exceptions are assumed project types.

```java
import java.net.URI;
import java.util.Map;
import java.util.Objects;

import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation
        .ResponseEntityExceptionHandler;

@RestControllerAdvice
class ApiErrorAdvice extends ResponseEntityExceptionHandler {
    private static final String BASE =
            "https://api.example.com/problems/";

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers, HttpStatusCode status,
            WebRequest request) {

        ProblemDetail p = ProblemDetail.forStatusAndDetail(
                status, "Some fields are invalid.");
        p.setTitle("Invalid data");
        p.setType(URI.create(BASE + "request-validation"));

        var violations = ex.getBindingResult().getFieldErrors()
                .stream().map(e -> Map.of(
                        "field", e.getField(),
                        "code", Objects.toString(e.getCode(), "invalid")))
                .distinct().toList();
        p.setProperty("violations", violations);

        return handleExceptionInternal(ex, p, headers, status, request);
    }

    @Override
    protected ResponseEntity<Object> handleHttpMessageNotReadable(
            HttpMessageNotReadableException ex,
            HttpHeaders headers, HttpStatusCode status,
            WebRequest request) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
                status, "JSON body has invalid syntax or invalid data types.");
        p.setType(URI.create(BASE + "malformed-request"));
        // Do not expose ex.getMessage(): it may contain sensitive data.
        return handleExceptionInternal(ex, p, headers, status, request);
    }

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound(OrderNotFoundException ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Order not found.");
        p.setType(URI.create(BASE + "order-not-found"));
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(p);
    }
}
```

**Design choices worth preserving:**

1. `handleMethodArgumentNotValid` exposes only field name/code, **never rejected values**, SQL, or traces.
2. `handleHttpMessageNotReadable` hides Jackson internals and avoids blaming body parsing on business conflicts.
3. Pass the framework's `headers` and `status` through to `handleExceptionInternal`: never turn 415/405/406 into 400 or drop computed headers.
4. `OrderNotFoundException` is a domain exception **outside** the superclass's handled set, so a dedicated `@ExceptionHandler` is valid.
5. In production, keep validation/JSON handling consistent across every controller, including statuses returned by advice.

### 6.1. Customizing 415 or 405

Override `handleHttpMediaTypeNotSupported(...)`, construct a `ProblemDetail` with its own `type`, and call `handleExceptionInternal(ex, problem, headers, status, request)`. **Preserve provided headers**: 405 notably requires `Allow`; 415 may carry metadata about supported media types. Never replace framework headers with an empty `new HttpHeaders()`.

### 6.2. Method Validation and Common Hooks

For `HandlerMethodValidationException` (Spring 6.1+), if overriding `handleHandlerMethodValidationException(...)`, keep the framework-supplied status: request input errors are typically 400, **return value violations are 500**.

`createResponseEntity(...)` is the final hook for adding shared correlation headers or `Cache-Control`. When overriding, **copy and preserve framework headers and status**. Never use `@ExceptionHandler(Exception.class)` to “convert everything into ProblemDetail 400”; unexpected failures must remain 5xx and be safely logged.

## 7. Spring Data: Translating Persistence Errors at the Right Layer

`ResponseEntityExceptionHandler` handles Spring **MVC** errors; Spring Data errors must be classified in the application/service layer before mapping to HTTP.

| Exception | Safe Interpretation |
|---|---|
| `DataIntegrityViolationException` | Could be unique/FK/NOT NULL; **does not automatically mean 409** |
| `OptimisticLockingFailureException` | Concurrent update; `412` if HTTP precondition was stale, or 409 per domain contract |
| Other `DataAccessException` | Unexpected DB/driver/connection issue; usually 5xx |
| `MethodArgumentNotValidException` | Request boundary validation before hitting repository |

Example translating a known constraint:

```java
try {
    return orderWriter.createWithReference(request);
} catch (DataIntegrityViolationException ex) {
    if (isKnownOrderReferenceConflict(ex)) {
        throw new DuplicateOrderReferenceException();
    }
    throw ex; // Do not lump every constraint error into 409.
}
```

`isKnownOrderReferenceConflict` is a **project-written helper** identifying the specific constraint. With JPA, errors may only surface at `flush` or commit; choose transaction boundaries and translation points that do not miss them. Never return raw SQL or driver messages in `ProblemDetail`.

Use DB unique/version checks to handle races; response formatting **does not make transactions atomic**. Every write path must enforce tenant authorization and business invariants before returning 201/204.

## 8. Spring Security: 401 and 403 Do Not Always Pass Through Advice

A request without a Bearer token may be blocked by **Spring Security filters** before `DispatcherServlet` invokes the controller. In that case:

- `AuthenticationEntryPoint` handles `401 Unauthorized` and the appropriate challenge.
- `AccessDeniedHandler` handles `403 Forbidden` when an authenticated caller lacks permission.
- With OAuth 2.0 Bearer, `WWW-Authenticate` must be emitted per the relevant standard (e.g., `Bearer` and appropriate error codes), not dropped in favor of pretty JSON.

Conceptual configuration example:

```java
@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        AuthenticationEntryPoint apiEntryPoint,
        AccessDeniedHandler apiDeniedHandler) throws Exception {

    http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/**").authenticated()
            .anyRequest().permitAll());

    http.exceptionHandling(ex -> ex
            .authenticationEntryPoint(apiEntryPoint)
            .accessDeniedHandler(apiDeniedHandler));

    // Configure resource server/JWT and CSRF according to the application.
    return http.build();
}
```

`apiEntryPoint` and `apiDeniedHandler` must be implemented or delegate properly to the security provider; the snippet above **is not enough to run Bearer/JWT** without configuring `oauth2ResourceServer(...).jwt(...)` and related policies. When customizing Problem Details in the entry point, preserve `WWW-Authenticate` and never write tokens or user details into the body.

**Key distinction:** an `AccessDeniedException` thrown inside MVC may be handled by a resolver depending on configuration, whereas errors from the **security filter chain** are not guaranteed to pass through `@RestControllerAdvice`. Only HTTP tests running through the real filter chain give reliable proof.

## 9. Spring Boot, Localization, and Correlation IDs

With compatible Spring Boot 3.x, default Problem Details support can be enabled:

```yaml
spring:
  mvc:
    problemdetails:
      enabled: true
```

However, `@ControllerAdvice` beans, filters/security, or Spring versions can alter behavior; **test actual responses** rather than relying solely on configuration.

`MessageSource` and `Accept-Language` can localize `title`/`detail`; keep `type` and `violations[].code` machine-stable. When caching by language, consider `Vary: Accept-Language`, and never public-cache errors containing private data.

Attach a **validated** `traceId`/correlation ID to aid log reconciliation; never expose stack traces, SQL, tokens, passwords, or raw request bodies. Internal logs should record route template, error type, status, and trace ID while avoiding PII.

## 10. OpenAPI: Document Framework Errors Before Release

Contracts do not stop at `200` and `201`; document the errors clients will actually receive.

```yaml
openapi: 3.1.2
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders:
    post:
      operationId: createOrder
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [customerId, quantity]
              properties:
                customerId:
                  type: string
                  minLength: 1
                quantity:
                  type: integer
                  minimum: 1
      responses:
        "201":
          description: Order created
          headers:
            Location:
              schema: {type: string}
        "400":
          description: Invalid JSON/binding/validation
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "401": {description: Unauthenticated}
        "403": {description: Insufficient permissions}
        "405": {description: Method not supported}
        "406": {description: Response media type does not satisfy Accept}
        "409":
          description: Business conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "415": {description: Request Content-Type not supported}
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        instance: {type: string, format: uri-reference}
        violations:
          type: array
          items:
            type: object
            required: [field, code]
            properties:
              field: {type: string}
              code: {type: string}
```

This example focuses on the error schema; a complete implementation must document the `201` response body if present, plus statuses like 404/412/428/413 on their endpoints. `bearerFormat: JWT` is metadata only; it **does not validate tokens**.

If the framework returns a default body different from the Problem Details promised by OpenAPI, the contract is broken. Pick **one consistent error strategy**, then test framework handlers, domain advice, and security entry point/denied handler against that strategy.

## 11. MockMvc: Testing Real Error Paths

Calling an advice method directly in a unit test **does not prove** routing, converters, validation, or Security filters work. Use MockMvc with appropriate configuration and fixtures.

| Test | Input | Expected Outcome |
|---|---|---|
| ERR-01 | Malformed JSON / wrong type | 400, Problem Details hiding Jackson |
| ERR-02 | DTO `quantity=0` | 400, accurate `violations` |
| ERR-03 | `Content-Type: text/plain` on JSON route | 415 |
| ERR-04 | `Accept: application/xml` when JSON-only | 406 |
| ERR-05 | DELETE on GET-only route | 405, `Allow` |
| ERR-06 | Long path param receives `abc`; missing param/header | 400 |
| ERR-07 | Non-existent URI/resource | 404 per policy |
| ERR-08 | Multipart file exceeds limit | 413, nothing written |
| ERR-09 | Return-value validation fails | 500 |
| ERR-10 | Stale If-Match / known unique conflict | 412/409, no side effects |
| ERR-11 | Missing token / wrong permissions | 401 + challenge / 403 |
| ERR-12 | DB/serialization error | 5xx, no details leaked |

### 11.1. MockMvc Example

Sample assumes `ApiErrorAdvice` is registered, principal/tenant is valid, and `POST /api/orders` controller exists. **Not executed in a live project.**

```java
@SpringBootTest
@AutoConfigureMockMvc
class FrameworkErrorContractTest {
    @Autowired MockMvc mvc;

    @Test
    void malformedJsonIs400() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"customerId\":"))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.type").value(
                "https://api.example.com/problems/malformed-request"));
    }

    @Test
    void validationReturnsFieldCode() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"customerId\":\"cus-17\",\"quantity\":0}"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.violations[0].field")
                    .value("quantity"));
    }

    @Test
    void wrongMediaTypeIs415() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.TEXT_PLAIN)
                .content("not-json"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void wrongMethodPreservesAllow() throws Exception {
        mvc.perform(delete("/api/orders/42"))
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().string(
                HttpHeaders.ALLOW, containsString("GET")));
    }
}
```

Add JUnit, MockMvc, and Hamcrest imports along with appropriate fixtures; also test 406, 404, 413, and DB rollback cases. If the API requires JWTs, supply an accepted test principal/token; otherwise **401 from the filter will occur before the framework error under test**.

### 11.2. Security and Gateway Tests

Test **missing Bearer token** → 401 and valid `WWW-Authenticate`; **valid token lacking permission** → 403, without leaking other tenants' resources. This exercises `AuthenticationEntryPoint`/`AccessDeniedHandler` rather than just running advice unit tests.

MockMvc does not cover external proxies, CORS, gateways, or external body-size limits. Add end-to-end HTTP integration tests when middleware can alter statuses, headers, or error bodies.

## 12. Common Anti-Patterns

| Anti-Pattern | Problem | Fix |
|---|---|---|
| Adding `@ExceptionHandler(MethodArgumentNotValidException)` in a subclass | Duplicates superclass handler | Override `handleMethodArgumentNotValid` |
| Returning `400` for every `Exception` | Masks server errors, hinders retries/diagnostics | Classify framework/domain/server errors |
| Returning `ex.getMessage()` | Leaks Jackson/SQL, raw input, PII | Safe message and stable error code |
| Dropping original `headers` when overriding 405/415 | Loses `Allow` or negotiation metadata | Preserve framework headers and call `handleExceptionInternal` |
| Turning every validation exception into 400 | Return-value validation failures can be 500 | Keep Spring's assigned status |
| Relying on `ResponseEntityExceptionHandler` for all 401/403 | Security filters follow a different path | Configure entry point/denied handler |
| Assigning `409` to every database error | Constraint failures are not always user-fixable conflicts | Translate exceptions in service when cause is known |
| Skipping tests for `@RequestParam`/`Accept`/`Content-Type` | Misses pre-controller framework errors | MockMvc HTTP boundary tests |
| Returning stack traces in 500 | Leaks code structure and secrets | Generic problem + internal trace ID |
| OpenAPI schema drifts from runtime | SDKs cannot predict errors | Contract tests and artifact review |

## 13. Practice Exercises

### A — Error Classification

Given JSON `{"quantity":"abc"}`, JSON `{"quantity":0}` with `@Min(1)`, `Content-Type: text/plain`, `Accept: application/xml`, DELETE wrong method, `/orders/abc` with Long id, missing token, unique constraint, and DB timeout: state the **exception**, HTTP status, and **responsible layer**. Do not say everything is handled by `@RestControllerAdvice`.

### B — Complete the Handler

Add `handleHttpMediaTypeNotSupported` returning a stable type while **preserving original headers**; a domain handler for duplicate reference → 409; method validation preserving 400 input/500 return. Add a safe `traceId` and `MessageSource` for title/detail. Write a test for malformed JSON **with no fake violations**.

### C — Security Error Contract

Design `AuthenticationEntryPoint` and `AccessDeniedHandler` for 401/403 in `application/problem+json` format, preserving `WWW-Authenticate` for the Bearer scheme. Test through the real filter chain with missing tokens and valid tokens lacking permissions.

### D — Test Suite

Write at least eight tests: JSON parse, Bean Validation, missing param, 405+Allow, 406, 415, domain 404, and 401/403. Add a DB rollback test for conflict errors and gateway response tests if a proxy is present.

## 14. Pre-Production Checklist

- [ ] `ResponseEntityExceptionHandler` signatures match the Spring MVC version.
- [ ] Override `handle...`; no duplicate `@ExceptionHandler` for superclass exceptions.
- [ ] Parsing/binding/validation/method/media-type errors return accurate HTTP statuses.
- [ ] `Allow`, `WWW-Authenticate`, and required framework headers are preserved.
- [ ] Problem Details has stable type, safe detail, and extensions documented in OpenAPI.
- [ ] Return-value validation and serialization failures keep 5xx semantics.
- [ ] Domain/DB errors are classified without leaking SQL/stack traces/PII.
- [ ] AuthN/AuthZ 401/403 from security filters have dedicated handlers/tests; tenant isolation holds.
- [ ] Spring Boot/advice/error controller adhere to one verified error contract.
- [ ] MockMvc asserts **status + content type + body + headers** and verifies no side effects.
- [ ] Trace IDs, safe logs, and gateway integration tests exist where needed.

## 15. Remember

**`ResponseEntityExceptionHandler` is the foundation for handling many Spring MVC errors**, especially binding/validation, JSON reading, HTTP methods, and content negotiation. When customizing, **override `handle...` hooks**, preserve statuses/headers, return clear `ProblemDetail` payloads, and prevent internal information leaks.

**Business errors** must be translated from the service to HTTP by semantics; **authentication/authorization errors** emitted by security filters must be handled and tested along the Spring Security path. A reliable REST API has not only clean error bodies, but also accurate **protocol handling, data safety, transactions, and OpenAPI contracts**—backed by tests for both valid and invalid inputs.
