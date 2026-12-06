# ProblemDetail, ErrorResponse, and Extension Members

## 1. Why Does an API Need a Unified Error Contract?

In a REST API, the same order creation request can fail because of **invalid JSON**, **a missing required field**, **a non-existent product**, **a duplicate order reference**, **insufficient permissions**, or **a database outage**. If controllers return ad-hoc JSON like **{"error":"bad"}**, **{"message":"conflict"}**, or an HTML error page, clients struggle to branch on behavior or correlate issues.

**Problem Details (RFC 9457)** provides a standard structure for HTTP error responses. In **Spring Framework 6**, **ProblemDetail** represents the body, **ErrorResponse** encapsulates status/headers/body, and **ResponseEntityExceptionHandler** handles many MVC errors. Extension members allow an API to publish **stable error codes, field validation lists, and request IDs** without inventing a non-standard wrapper envelope.

This lesson belongs to the **Spring Data and Errors** chapter of **INTEGRATION_API_REST**. Content connects resource/URI design, HTTP methods and statuses, JSON/OpenAPI contracts, authentication/authorization, and API testing with Java 17+, Spring Boot 3.x, or equivalent stacks.

After this lesson, you will be able to:

1. Distinguish **type/title/status/detail/instance** from **extension members**.
2. Use **ProblemDetail, ErrorResponse, and ErrorResponseException** for their intended responsibilities.
3. Standardize Spring MVC errors using **@RestControllerAdvice**.
4. Map validation, business, optimistic locking, and database errors to accurate statuses.
5. Preserve HTTP 401/403 per Spring Security without leaking SQL, stack traces, or unauthorized data.
6. Author OpenAPI 3.1 specs and test **MockMvc, security, and concurrency**.

**Error codes such as ORDER_REFERENCE_CONFLICT and VALIDATION_FAILED, along with example URIs, are API conventions used in this lesson**, not names mandated by Spring or the RFC.

## 2. Problem Details Structure Under RFC 9457

Suppose a client sends a POST to create an order with an already-used reference:

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "externalReference": "checkout-739",
  "productId": "prod-42",
  "quantity": 2
}
~~~

Server returns:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/order-reference-conflict",
  "title": "Order reference conflict",
  "status": 409,
  "detail": "Order reference has already been used.",
  "instance": "/api/v1/orders",
  "code": "ORDER_REFERENCE_CONFLICT",
  "requestId": "req-9fb2"
}
~~~

| Field | Meaning |
| --- | --- |
| **type** | URI identifying the **problem type**; should be stable and may point to remediation docs. |
| **title** | Short summary of the error type; may be localized. |
| **status** | Corresponding HTTP status; must match the actual status line. |
| **detail** | Specific error explanation safe for clients. |
| **instance** | URI-reference identifying the specific occurrence/request path per contract. |
| **code, requestId** | **Extension members**, not standard RFC fields. |

The five standard fields are not always mandatory. When **type** is omitted, its default meaning is **about:blank**; clients still inspect the **actual HTTP status** rather than trusting `body.status` blindly. Returning status 409 in the body on an HTTP 200 line is a **broken contract**.

**Do not use detail or title as branching keys in client code.** Wording and language can change. Rely on the **type URI**, documented **`code`**, and HTTP status. Successful GET responses or **204/304** responses must not be mixed with Problem Details since those responses have no body.

## 3. ProblemDetail, ErrorResponse, and Spring Classes

| Component | Role |
| --- | --- |
| **ProblemDetail** | Value object holding status, type, title, detail, instance, and extension properties. |
| **ErrorResponse** | Spring interface combining **HttpStatusCode, HttpHeaders, ProblemDetail body**, and message resolution support. |
| **ErrorResponseException** | Exception implementing ErrorResponse, carrying status/ProblemDetail when thrown directly. |
| **ResponseStatusException** | Exception carrying an HTTP status/reason; suitable for simple errors. |
| **ResponseEntityExceptionHandler** | Base advice for standard Spring MVC errors, providing override hooks for body consistency. |
| **@RestControllerAdvice** | Applies handlers to controllers; does not automatically catch all Spring Security filter errors. |

**ProblemDetail is the error body; ErrorResponse wraps the body together with status and headers.** For instance, 401 requires **WWW-Authenticate**, and 429/503 may need **Retry-After**. Those headers must not be replaced by arbitrary JSON properties.

Creating a body in Spring:

~~~java
ProblemDetail body = ProblemDetail.forStatusAndDetail(
    HttpStatus.CONFLICT,
    "Order reference has already been used.");

body.setType(URI.create(
    "https://api.example.com/problems/order-reference-conflict"));
body.setTitle("Order reference conflict");
body.setProperty("code", "ORDER_REFERENCE_CONFLICT");
~~~

When Spring/Jackson serializes `ProblemDetail`, entries in **properties** are promoted to **top-level extension members**: **`"code"` appears alongside `"type"`**, not nested inside `"properties"`. Avoid naming extensions after the five standard fields, and write contract tests to catch serializer mismatches.

Spring Boot can enable Problem Details for framework exceptions via **spring.mvc.problemdetails.enabled=true** depending on the Boot version. This does not automatically give every domain exception, security filter, or component your custom **`code`**; proper exception mapping is still required.

## 4. Extension Members: Designing for Machine Processing

Validation example with multiple errors:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Validation failed",
  "status": 400,
  "detail": "Request data is invalid.",
  "instance": "/api/v1/orders",
  "code": "VALIDATION_FAILED",
  "requestId": "req-bc12",
  "violations": [
    {"field":"externalReference","reason":"must not be blank"},
    {"field":"quantity","reason":"must be greater than or equal to 1"}
  ]
}
~~~

Design rules:

- **code** is a stable machine-readable string such as **VALIDATION_FAILED** or **ORDER_REFERENCE_CONFLICT**. Never change it just because prose changed.
- **violations** is a clearly typed list (field/reason); path or violationCode can be added if needed, but never return arbitrary rejected values.
- **requestId/traceId** comes from trusted infrastructure for log correlation. Never trust raw client-sent IDs without validation/normalization.
- **retryable** is only meaningful when backed by a published retry rule; 409 is not retryable by default, and a timeout does not prove a transaction failed to commit.
- **type URI** is a stable identifier independent of Java class names, build versions, and tenants. If documentation exists at the URI, it should explain how to resolve the error.

**Never reflect tokens, passwords, emails, SQL, rejectedValue, or stack traces in detail/violations**. Every extension must keep a consistent type between runtime responses and OpenAPI; never change `violations` from an array to an object without versioning/migration.

## 5. Mapping HTTP Statuses by Actual Cause

| Situation | Typically Suitable Status | Notes |
| --- | --- | --- |
| JSON syntax/type deserialization error | **400 Bad Request** | Genuine request error. |
| Bean Validation failure | **400 Bad Request** | Produce controlled violations list. |
| Resource absent within authorized scope | **404 Not Found** | Do not leak existence across tenants. |
| Duplicate unique business key, state forbids operation | **409 Conflict** | Only when exact conflict is confirmed. |
| **If-Match** fails to match current validator | **412 Precondition Failed** | HTTP precondition failure. |
| Syntactically valid data unprocessable semantically | **422 Unprocessable Content** or contract code | Do not substitute arbitrarily for 400/409. |
| Lacks valid authentication | **401 Unauthorized** | Keep scheme challenge. |
| Authenticated but lacks permission | **403 Forbidden** | May use 404 to hide resources per policy. |
| Rate limit | **429 Too Many Requests** | Retry-After if an appropriate wait time applies. |
| Database disconnected/unavailable | **503** or **500** depending on case | Never return SQL errors to clients. |
| Bug or unexpected failure | **500 Internal Server Error** | Generic message, detailed internal logs. |

**409 is not synonymous with 412.** If a client sends If-Match with a stale ETag, 412 communicates the failed HTTP condition; if a state-transition command violates business rules without an HTTP precondition, 409 can fit. An internal optimistic-lock exception **does not prove by itself** that the client sent If-Match.

**400 and 422** may be chosen differently across APIs; document the rule clearly. Never turn all exceptions into 400 or return a database error inside HTTP 200 with **`status: 500`** in the body.

## 6. Order Creation API with Validation

Record DTO describing client-submittable input:

~~~java
public record CreateOrderRequest(
    @NotBlank String externalReference,
    @NotBlank String productId,
    @NotNull @Min(1) Integer quantity
) {}

public record OrderResponse(
    String id, String externalReference, String status
) {}

@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest body,
            Authentication caller) {

        OrderResponse created =
            service.createForAuthorizedTenant(caller, body);

        URI location = URI.create("/api/v1/orders/" + created.id());
        return ResponseEntity.created(location)
            .cacheControl(CacheControl.noStore())
            .body(created);
    }
}
~~~

**OrderService** is an application component you implement: check permissions via the principal, never trust tenantId from the body, persist inside a transaction, and return the DTO upon success. **@Valid** triggers Bean Validation; it does not replace authorization, unique constraints, or transactions.

Under concurrent POSTs using the same externalReference, **exists → insert** code has a race. The database should enforce **UNIQUE (tenant_id, external_reference)**, and the service must distinguish that constraint conflict from other data failures.

## 7. ResponseEntityExceptionHandler: Standardizing Validation and JSON Errors

An advice extending **ResponseEntityExceptionHandler** to customize Spring MVC errors:

~~~java
@RestControllerAdvice
public class ApiErrors extends ResponseEntityExceptionHandler {

    private static final MediaType PROBLEM_JSON =
        MediaType.parseMediaType("application/problem+json");

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            status, "Request data is invalid.");
        problem.setType(URI.create(
            "https://api.example.com/problems/validation-failed"));
        problem.setTitle("Validation failed");
        problem.setProperty("code", "VALIDATION_FAILED");

        List<Map<String, String>> violations =
            ex.getBindingResult().getFieldErrors().stream()
                .map(error -> Map.of(
                    "field", error.getField(),
                    "reason", error.getDefaultMessage() == null
                        ? "invalid" : error.getDefaultMessage()))
                .toList();

        problem.setProperty("violations", violations);

        HttpHeaders outgoing = new HttpHeaders();
        outgoing.putAll(headers);
        outgoing.setContentType(PROBLEM_JSON);
        return handleExceptionInternal(
            ex, problem, outgoing, status, request);
    }

    @Override
    protected ResponseEntity<Object> handleHttpMessageNotReadable(
            HttpMessageNotReadableException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            status, "JSON is invalid or has wrong data types.");
        problem.setType(URI.create(
            "https://api.example.com/problems/invalid-json"));
        problem.setTitle("Invalid JSON");
        problem.setProperty("code", "INVALID_JSON");

        HttpHeaders outgoing = new HttpHeaders();
        outgoing.putAll(headers);
        outgoing.setContentType(PROBLEM_JSON);
        return handleExceptionInternal(
            ex, problem, outgoing, status, request);
    }
}
~~~

Override signatures match Spring Framework 6.x; add matching imports. **`Map.of` disallows null values**, so the example supplies a fallback default message. Return only **field/reason**, omitting raw rejected values, especially passwords/PII. Cap violation counts when payloads contain large collections, and ensure validator messages are safe.

When modifying framework exception headers, **preserve HTTP-meaningful headers** (e.g., Allow on 405 or negotiation metadata) instead of dropping them. The code copies headers. Spring Boot provides default ProblemDetail handling, yet advice is where **`type/code/violations`** are standardized to the API contract.

### Mapping Domain Exceptions in the Same Advice

You can add a handler for a **pure-Java** business exception:

~~~java
public final class DuplicateOrderReference
        extends RuntimeException {}

@ExceptionHandler(DuplicateOrderReference.class)
public ResponseEntity<ProblemDetail> onDuplicate(
        DuplicateOrderReference ex) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.CONFLICT,
        "Order reference has already been used.");
    problem.setType(URI.create(
        "https://api.example.com/problems/order-reference-conflict"));
    problem.setTitle("Order reference conflict");
    problem.setProperty("code", "ORDER_REFERENCE_CONFLICT");

    return ResponseEntity.status(HttpStatus.CONFLICT)
        .contentType(MediaType.parseMediaType("application/problem+json"))
        .cacheControl(CacheControl.noStore())
        .body(problem);
}
~~~

This handler method **belongs inside `ApiErrors`**, after the two overrides, not as a top-level method outside a class. In practice, extract a shared formatter to avoid repeating standard fields while preserving status/headers.

## 8. ErrorResponseException Is Another Option

If you want an exception to carry the HTTP error body directly, **ErrorResponseException** implements `ErrorResponse`:

~~~java
public final class OrderConflictException
        extends ErrorResponseException {

    public OrderConflictException() {
        super(HttpStatus.CONFLICT, problem(), null);
    }

    private static ProblemDetail problem() {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "Reference has already been used.");
        p.setType(URI.create(
            "https://api.example.com/problems/order-reference-conflict"));
        p.setProperty("code", "ORDER_REFERENCE_CONFLICT");
        return p;
    }
}
~~~

This constructor takes **HttpStatusCode, ProblemDetail, Throwable cause**. Spring MVC supports `ErrorResponseException` through its error-handling infrastructure, especially when using `ResponseEntityExceptionHandler`.

**Pick one approach per error category:** either throw domain exceptions and translate in advice, or throw `ErrorResponseException` already carrying the contract. For business layers reused by batch jobs or message consumers, **pure-Java domain exceptions** avoid Spring Web coupling. Do not scatter HTTP serialization logic across repositories and services.

## 9. Data Errors: Do Not Map Mechanically by Exception Name

Spring Data/JDBC uses the **DataAccessException** hierarchy, yet a single exception can have multiple causes:

| Category | Common Causes | Handling |
| --- | --- | --- |
| **DataIntegrityViolationException** | Unique, foreign key, NOT NULL, check violation | Return **409** only if it matches the exact business conflict constraint; never assume every DB error is “duplicate order.” |
| **ObjectOptimisticLockingFailureException** | Entity version changed | **412** if If-Match mismatched; 409 may fit other conflicts. |
| **DataAccessResourceFailureException** | Database/connection unavailable | 503 or 500 depending on nature; never return 400. |
| **QueryTimeoutException** | Query exceeded deadline | Transaction outcome may be unknown; do not assume rollback solely from timeout. |

PostgreSQL schema example:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    external_reference VARCHAR(120) NOT NULL,
    product_id VARCHAR(120) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    UNIQUE (tenant_id, external_reference)
);
~~~

Two concurrent requests with the same tenant and externalReference can both pass an **exists** check before INSERT. The **unique constraint** atomically decides that only one transaction wins.

~~~text
POST /orders
  -> Authentication/authorization + validate
  -> INSERT inside transaction
     -> Commit succeeds: 201 + Location
     -> Exact unique(tenant, external_reference) conflict:
          DuplicateOrderReference -> 409
     -> Other constraint/broken DB:
          classify error, do not pretend 409
~~~

In JPA, unique violations may appear at **flush/commit**, not necessarily at **repository.save**. Exception translation sites and transaction boundaries must be tested against a real database. Never expose raw SQL/constraint messages in ProblemDetail; log internally under access control.

If the client sent **If-Match** and the precondition failed, return **412 Precondition Failed**. An optimistic-lock exception occurring without If-Match **does not prove by itself** that an HTTP precondition failed.

## 10. 401/403 and the Spring Security Boundary

Many auth errors originate in the **Spring Security filter chain** before controllers. **AuthenticationEntryPoint** handles unauthenticated requests, while **AccessDeniedHandler** handles denied access per configuration. **`@RestControllerAdvice` does not automatically catch every `AuthenticationException`/`AccessDeniedException`** thrown in filters.

With Bearer tokens, 401 must preserve **WWW-Authenticate**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED"
}
~~~

When customizing the body with ProblemDetail, keep the scheme challenge; you can leverage Spring Security's Bearer-aware AuthenticationEntryPoint and verify real output. **403** fits an authenticated caller lacking permission; sometimes **404** is used to hide resource existence across tenants. Never let detail/extensions leak owner, data, or unauthorized IDs.

Error responses containing private context should use an appropriate **`Cache-Control: no-store`** policy. Obtain **`requestId`** from trusted infrastructure; never turn raw client headers into investigation evidence. Limit body size, violation counts, and logs; never print tokens/PII/stack traces.

### Structured Localization

Spring **ErrorResponse** and **ResponseEntityExceptionHandler** support MessageSource for locale-specific messages when configured. You can translate **title/detail** into Vietnamese per Accept-Language while keeping **type, code, and status** fixed. When caching localized responses, use **`Vary: Accept-Language`** appropriately; never make clients branch on prose.

Metrics should aggregate by **HTTP status, code, and endpoint template**. Never use detail, user ID, raw URLs with PII, or requestId as high-cardinality labels.

## 11. OpenAPI 3.1 for ErrorResponse and Extensions

~~~yaml
openapi: 3.1.0
info: { title: Orders API, version: 1.0.0 }
paths:
  /api/v1/orders:
    post:
      summary: Create an order
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [externalReference, productId, quantity]
              properties:
                externalReference: { type: string, minLength: 1 }
                productId: { type: string, minLength: 1 }
                quantity: { type: integer, minimum: 1 }
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema:
                type: object
                properties:
                  id: { type: string }
                  externalReference: { type: string }
                  status: { type: string }
        '400':
          description: Invalid JSON or validation
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '401':
          description: Unauthenticated
          headers:
            WWW-Authenticate:
              schema: { type: string }
        '403': { description: Forbidden }
        '404': { description: Related resource not found }
        '409':
          description: Business key or state conflict
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '415': { description: Request media type not supported }
        '500':
          description: Unexpected server error
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  schemas:
    ApiProblem:
      type: object
      description: RFC 9457 with API-specific extensions
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        instance: { type: string, format: uri-reference }
        code: { type: string }
        requestId: { type: string }
        violations:
          type: array
          items:
            type: object
            required: [field, reason]
            properties:
              field: { type: string }
              reason: { type: string }
~~~

If the API **guarantees every error includes `code`**, add **`required: [code]`** and ensure **MVC advice, Security filters, and gateways** all honor it. If **`violations`** appears only on 400 validation, do not mark it required for 500 responses; consider a dedicated **`ValidationProblem`** schema.

**HTTP status and body.status must match.** OpenAPI documents behavior; it does not create extensions, enable Problem Details, or enforce authN/authZ. Place success and error schemas under their exact response codes and media types; never put a generic error schema under status 200.

## 12. MockMvc: Checking Body, Status, and Media Type

~~~java
@Test
void invalidOrderReturnsProblemDetails() throws Exception {
    mockMvc.perform(post("/api/v1/orders")
            .with(user("buyer").roles("BUYER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"externalReference":"",
                 "productId":"prod-42",
                 "quantity":0}
                """))
        .andExpect(status().isBadRequest())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.parseMediaType("application/problem+json")))
        .andExpect(jsonPath("$.status").value(400))
        .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
        .andExpect(jsonPath("$.violations").isArray());
}

@Test
void invalidJsonIsSafeProblem() throws Exception {
    mockMvc.perform(post("/api/v1/orders")
            .with(user("buyer").roles("BUYER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"quantity\":"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("INVALID_JSON"));
}
~~~

Tests require the controller/advice, fixtures, and Spring Security Test. With cookie sessions/CSRF protection, POST needs a valid CSRF token; for Bearer APIs, simulate authentication appropriately. **Never disable security just to make tests pass.**

## 13. Practical Test Matrix

MockMvc with a mocked service only proves handler formatting, not unique constraints or transactions. Combine **`@WebMvcTest` or MockMvc context**, **database integration tests**, and tests traversing the **Security filter chain**.

| Scenario | Expected Outcome |
| --- | --- |
| Missing field/quantity=0 | 400 VALIDATION_FAILED; violations exclude sensitive inputs |
| Malformed JSON or wrong type | 400 INVALID_JSON, no Jackson stack trace leaked |
| Content-Type text/plain | 415 per contract, not treated as validation error |
| Product missing or unauthorized | 404 per policy, owner not leaked |
| externalReference already exists | 409 ORDER_REFERENCE_CONFLICT, no extra row created |
| Two concurrent POSTs with same business key | Exactly one commits, one receives conflict |
| Stale If-Match on resource update | 412, no overwrite |
| Missing/expired Bearer token | 401 + valid WWW-Authenticate |
| Valid token lacking permission | 403 or 404 per policy, no data leaked |
| Database outage or bug | 503/500, generic body, internal logs with correlation |
| ProblemDetail JSON extensions | code/violations at top level, status matches HTTP |
| Changing Accept-Language | title/detail may change; type/code unchanged |

Testing **409** by having a mocked service throw `DuplicateOrderReference` only tests mapping; add tests against a real or equivalent DB to verify the unique index and exception timing at **flush/commit**. Test 401 through Spring Security, since controller advice does not guarantee catching filter errors.

Include an OpenAPI schema validator in CI; compare runtime statuses, media types, headers, and extensions against it. When adding a new error code, update **`code/type`**, documentation, and tests in the same change.

## 14. Mistakes to Avoid

| Mistake | Risk | Fix |
| --- | --- | --- |
| HTTP 200 with body.status=400 | Clients/caches misinterpret | Use true HTTP status |
| Client branching on detail/title | Breaks when language changes | Use stable code/type |
| Returning SQL or rejectedValue in errors | Leaks PII/secrets | Safe detail, internal logs |
| Mapping all DataIntegrityViolationException to 409 | Masks FK/NOT NULL/infra bugs | Classify constraint |
| Mapping all optimistic locking to 412 | Wrong when no precondition exists | Check If-Match and contract |
| Naming extensions after standard fields | Ambiguous JSON | Use distinct names like code, violations |
| Relying only on MVC advice for authentication | Misses filter-chain errors | EntryPoint/AccessDeniedHandler |
| Customizing 401 and dropping WWW-Authenticate | Violates HTTP auth semantics | Preserve challenge |
| Error response exposing tenant/owner | Information disclosure | Consistent authZ and 403/404 |

## 15. Hands-On Exercise: Seat Reservation with Data Contention

Design **POST /api/v1/reservations**:

~~~json
{
  "eventId": "evt-204",
  "seatCode": "A-12",
  "attendeeName": "Nguyễn An"
}
~~~

Requirements: eventId/seatCode/attendeeName are required; a seat in an event can be reserved only once enforced by **UNIQUE(event_id, seat_code)**. Callers may only book within their authorized scope; never reveal to others who holds a seat. Two concurrent requests for the same seat must create **only one** reservation.

Tasks:

1. Write DTOs, controller/service, and atomic constraints/transactions; explain how commit-time constraint failures are handled.
2. Build a table mapping **cause → status → ProblemDetail.type → code → extensions**: 400 validation, 404 missing event, 409 SEAT_ALREADY_RESERVED, 401/403 security, and 500/503 infrastructure.
3. Use **ResponseEntityExceptionHandler** for JSON/Bean Validation errors and **@ExceptionHandler** for seat conflicts; explain the alternative using `ErrorResponseException`.
4. Write OpenAPI 3.1 for 201 + Location success and all errors; define code/violations/requestId without exposing attendeeName in errors.
5. Write at least **8 MockMvc/integration tests** covering 400, 401, 403, 404, 409, 415, 500/503, unique races, top-level extensions, and zero PII leaks.
6. Test concurrency against a real database: only one row inserted, and never turn foreign key errors into `SEAT_ALREADY_RESERVED`.
7. Write a short ADR covering statuses, stable error codes, localization, logging, and retry limits.

**Deliverables:** HTTP contract, Java/Spring code, OpenAPI spec, database schema, test matrix, and verified error scenarios.

## 16. Checklist and Conclusion

Before shipping an API to production:

- HTTP status is **accurate** and `body.status` (if present) matches.
- **ProblemDetail** has safe type/title/detail, and `instance` leaks no sensitive data.
- **ErrorResponse** is treated as **status + headers + body**, not just JSON.
- **code/violations/requestId** are extensions with stable schemas and behavior.
- Parsing, validation, business, and database errors are properly classified.
- 401/403 via Spring Security preserve challenges and permissions.
- Unique constraints, optimistic locking, and concurrency are tested in practice.
- OpenAPI, MVC advice, HTTP tests, and monitoring are aligned.

**Conclusion:** **ProblemDetail** standardizes error representation; **ErrorResponse** pairs the body with status/headers; **extension members** give clients structured error codes and validation details. Designing for root causes, security, and thorough testing keeps APIs stable without coupling clients to message prose or internal exception details.
