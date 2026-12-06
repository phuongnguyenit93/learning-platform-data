# Standardizing JSON Parsing, Missing Parameter, and Media Type Errors

> **Chapter:** Spring Data and Errors  
> **Module:** `INTEGRATION_API_REST` — learn REST API design around resources, URIs, and HTTP statuses; practice authorization, OpenAPI, error handling, and testing with Java/Spring.

An invoice creation API can encounter **malformed JSON**, **missing `page`/`Idempotency-Key`**, **wrong `Content-Type`**, or a client **rejecting JSON responses**. These are distinct error layers and must not be lumped together into an arbitrary “Bad request” message.

This lesson builds a **stable HTTP error contract** using Problem Details and `@RestControllerAdvice`, distinguishing parse/binding errors, missing parameters/headers, and media negotiation, then verifying them with MockMvc, OpenAPI, and security tests. Business and database errors appear only to clarify boundaries.

## Objectives

- Distinguish JSON syntax/type errors, missing query/headers, validation, and content negotiation.
- Map Spring MVC exceptions to `400`, `415`, `406`, and corresponding application error codes.
- Use `ProblemDetail` and stable `code` values without leaking secrets or PII.
- Preserve `401/403`, `404/405`, `409`, and `5xx` semantics; test over real HTTP.

## 1. HTTP Error Map

| Error | HTTP | Illustrative `code` |
| --- | --- | --- |
| Malformed JSON syntax/type or missing required body | **400** | `INVALID_JSON_BODY` |
| Missing query parameter | **400** | `MISSING_QUERY_PARAMETER` |
| Missing business header | **400** | `MISSING_REQUIRED_HEADER` |
| Parameter present but cannot convert to Java type | **400** | `INVALID_PARAMETER_TYPE` |
| `@Valid` DTO failure | **400** common default, or **422** per contract | `VALIDATION_FAILED` |
| Unsupported `Content-Type` | **415** | `UNSUPPORTED_MEDIA_TYPE` |
| `Accept` incompatible with representation | **406** | May have no body |
| Unmatched URL/method | **404 / 405** | Do not merge with body errors; 405 needs `Allow` |
| Unauthenticated/unauthorized | **401 / 403** | Handled by security policy |
| Conflicting business state | **409** | E.g., `INVOICE_ALREADY_PAID` |
| Body exceeds limit | **413** | Gateway or server limit |
| DB/system failure | Appropriate **5xx** | Do not call it validation |

`422 Unprocessable Content` is for content whose syntax and media type are understood, yet whose instructions cannot be processed. Spring MVC typically uses **400** for `@Valid @RequestBody` failures; using 422 requires an explicit error contract and handler. Truncated JSON must never be turned into 422.

## 2. Error-Handling Boundaries in Spring MVC

```mermaid
flowchart TD
    A["HTTP method / URI / headers / body"] --> B["Gateway, filters, Security"]
    B --> C["HandlerMapping: path, method, consumes, produces"]
    C --> D["Argument resolver / converter"]
    D --> E{"Body and parameters<br/>bindable?"}
    E -- "No" --> F["400 / 415 per cause"]
    E -- "Yes" --> G["@Valid / method validation"]
    G --> H["Controller / Service<br/>authz + business + DB"]
    H --> I["HTTP response"]
```

`DispatcherServlet` selects a handler; `@RequestBody` typically goes through `HttpMessageConverter`/Jackson, while `@RequestParam`, `@RequestHeader`, and `@PathVariable` use dedicated resolvers. Only after the DTO binds can `@Valid` check constraints. Gateway/Spring Security can reject a request **before** conversion; exact ordering and statuses depend on configuration.

Never catch `Exception.class` to return `400`: that masks permission errors, database outages, and bugs. Standardize **each error type at its originating layer** rather than blaming “bad JSON” for everything.

## 3. Invalid JSON: Syntax, Types, and Missing Body

Three scenarios commonly producing `HttpMessageNotReadableException` and **400**:

**Truncated JSON:**

```http
POST /api/invoices HTTP/1.1
Content-Type: application/json

{"customerId":15,"items":[
```

**Syntactically valid JSON unbindable to DTO** expecting `Integer quantity`:

```json
{"customerId":15,"items":[{"productId":7,"quantity":{}}]}
```

**Empty body** when `@RequestBody(required=true)`:

```http
POST /api/invoices HTTP/1.1
Content-Type: application/json
Content-Length: 0
```

Clients can receive `400 INVALID_JSON_BODY` for all three; never reflect Jackson exceptions or stack traces. Coercion such as `"2"` → integer depends on configuration and must be tested.

Conversely, `{"quantity":0}` binds cleanly yet violates `@Min(1)` ⇒ **`VALIDATION_FAILED`**, not a parser error. **Missing** JSON fields typically bind as `null` and are caught by `@NotNull/@NotEmpty`; certain strict Jackson creator settings can reject them early. Verify against the actual DTO.

## 4. Missing Query/Header and Parameter Type Conversion

```java
@GetMapping("/api/invoices")
ResponseEntity<?> list(@RequestParam("page") Integer page) {
    return ResponseEntity.ok().build();
}
```

- `GET /api/invoices` → typically `MissingServletRequestParameterException` ⇒ **400 MISSING_QUERY_PARAMETER**.
- `GET /api/invoices?page=abc` → typically `MethodArgumentTypeMismatchException` ⇒ **400 INVALID_PARAMETER_TYPE**.
- `GET ...?page=0` → parses as integer, yet may violate `@Min(1)` or a business rule.
- `@RequestParam(defaultValue="1")` turns missing `page` into a default; keep OpenAPI synchronized.

With `@RequestHeader("Idempotency-Key")`, a missing header typically produces `MissingRequestHeaderException` ⇒ **400 MISSING_REQUIRED_HEADER**. A present but blank header still needs `@NotBlank` or a dedicated policy; also check key length, tenant scope, and reuse.

**Do not treat `Authorization` like a missing business header**: Spring Security must return `401`/Bearer challenge or `403` based on permissions. For `/api/invoices/{id}`, omitting the `id` segment usually causes a **route mismatch** (404 or another route), not `MissingServletRequestParameterException`. `MissingPathVariableException` usually indicates a server-side handler/binding misconfiguration; do not blame the client with 400 automatically.

## 5. Content-Type and Accept: 415 Differs from 406

`Content-Type` describes **the body the client sends**; `Accept` describes **the representation the client wants back**. Spring's `consumes` and `produces` enforce the corresponding constraints:

```java
@PostMapping(path="/api/invoices",
    consumes="application/json", produces="application/json")
ResponseEntity<InvoiceView> create(
        @Valid @RequestBody CreateInvoiceRequest input) { /* ... */ }
```

| Situation | Result |
| --- | --- |
| `Content-Type: text/plain`, body looks like JSON, endpoint consumes JSON only | **415**, typically `HttpMediaTypeNotSupportedException`. |
| `Content-Type: application/json`, malformed body | **400**, JSON parse error; **not** 415. |
| Body sent without `Content-Type`, endpoint requires JSON | May return **415** depending on mapping/converter. |
| `Accept: text/plain`, handler produces JSON only | **406**, typically `HttpMediaTypeNotAcceptableException`. |
| `Accept: application/json` or `*/*` | Can receive JSON when response matches. |

**406 may have no body.** If the client refuses JSON, forcing `application/problem+json` despite `Accept` is contradictory. Do not promise a JSON error envelope for every negotiation failure. Security filters/mappings may reject earlier, so status precedence is not absolute.

## 6. Problem Details: Accurate Status, Stable Codes

Use `application/problem+json` per RFC 9457; parse error example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-json-body",
  "title": "Invalid request body",
  "status": 400,
  "detail": "Send a valid JSON request body.",
  "code": "INVALID_JSON_BODY"
}
```

`type` identifies the error category, `title` is a short name, `status` matches the HTTP response, and `detail` is a safe explanation. `code` and `errors[]` are **API extension fields**, optional in the RFC; clients rely on stable codes rather than parsing prose.

Missing query example:

```json
{
  "type": "https://api.example.test/problems/missing-parameter",
  "title": "Required parameter missing",
  "status": 400,
  "code": "MISSING_QUERY_PARAMETER",
  "errors": [{"in":"query","name":"page","code":"REQUIRED"}]
}
```

Never return raw requests, tokens, stack traces, Java classes, SQL, or rejected PII. Add `instance`/`traceId` only from trusted sources without echoing queries or client headers containing secrets. For private errors, `Cache-Control: no-store` is a prudent default.

## 7. REST Controller Example: A Clear Input Contract

Spring Boot 3 / Spring Framework 6:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.net.URI;
import java.security.Principal;
import java.util.List;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

record InvoiceLineRequest(
    @NotNull @Positive Long productId,
    @NotNull @Min(1) @Max(100) Integer quantity
) {}

record CreateInvoiceRequest(
    @NotNull @Positive Long customerId,
    @NotEmpty List<@Valid InvoiceLineRequest> items
) {}

record InvoiceView(long id, String state) {}

interface InvoiceService {
    InvoiceView createAuthorized(
        String principal, String idempotencyKey, CreateInvoiceRequest request);
    List<InvoiceView> listVisible(String principal, int page);
}

@RestController
@RequestMapping("/api/invoices")
class InvoiceController {
    private final InvoiceService service;

    InvoiceController(InvoiceService service) {
        this.service = service;
    }

    @PostMapping(
        consumes=MediaType.APPLICATION_JSON_VALUE,
        produces=MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<InvoiceView> create(
            Principal principal,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateInvoiceRequest input) {
        InvoiceView result =
            service.createAuthorized(principal.getName(), key, input);

        return ResponseEntity
            .created(URI.create("/api/invoices/" + result.id()))
            .body(result);
    }

    @GetMapping(produces=MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<List<InvoiceView>> list(
            Principal principal,
            @RequestParam(name="page") Integer page) {
        return ResponseEntity.ok(
            service.listVisible(principal.getName(), page));
    }
}
```

This controller accepts **both input styles**: `POST` takes a JSON body and required header; `GET` takes a required `page` query parameter. It lets you test errors originating from **different resolvers** rather than assuming everything passes through Jackson.

**Skeleton limitations:** lacks security filters, service implementation, persistence, error handlers, and `page>=1` validation. In real projects, validate idempotency keys (blank/length/reuse with different payloads), tenant/owner per principal, and invoice state in the service. Never deserialize requests directly into JPA entities holding `paid`, `tenantId`, or `totalAmount`.

## 8. Spring @RestControllerAdvice: Mapping the Right Exceptions

A clean, controllable pattern is a **standalone `@RestControllerAdvice`** without extending `ResponseEntityExceptionHandler` in the same class below. If your app **already extends `ResponseEntityExceptionHandler`**, override the framework-provided `handle...` methods instead of adding duplicate `@ExceptionHandler` methods for exceptions the base class handles; overlapping registrations can cause ambiguous exception mapping.

The example deliberately handles only the error groups within this lesson's scope:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.net.URI;
import java.util.List;
import java.util.Map;

import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotAcceptableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.bind.MissingRequestHeaderException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice
class ApiInputErrorAdvice {

    private ResponseEntity<ProblemDetail> error(
            HttpStatus status, String slug, String code, String detail) {

        ProblemDetail p = ProblemDetail.forStatusAndDetail(status, detail);
        p.setType(URI.create(
            "https://api.example.test/problems/" + slug));
        p.setTitle(status.getReasonPhrase());
        p.setProperty("code", code);

        return ResponseEntity.status(status)
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> jsonUnreadable(
            HttpMessageNotReadableException ex) {
        return error(HttpStatus.BAD_REQUEST, "invalid-json-body",
            "INVALID_JSON_BODY", "Send a valid JSON request body.");
    }

    @ExceptionHandler(MissingServletRequestParameterException.class)
    ResponseEntity<ProblemDetail> queryMissing(
            MissingServletRequestParameterException ex) {

        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST, "A required query parameter is missing.");
        p.setType(URI.create(
            "https://api.example.test/problems/missing-parameter"));
        p.setTitle("Required parameter missing");
        p.setProperty("code", "MISSING_QUERY_PARAMETER");
        p.setProperty("errors", List.of(Map.of(
            "in", "query",
            "name", ex.getParameterName(),
            "code", "REQUIRED")));

        return ResponseEntity.badRequest()
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }

    @ExceptionHandler(MissingRequestHeaderException.class)
    ResponseEntity<ProblemDetail> headerMissing(
            MissingRequestHeaderException ex) {
        return error(HttpStatus.BAD_REQUEST, "missing-required-header",
            "MISSING_REQUIRED_HEADER",
            "A required request header is missing.");
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    ResponseEntity<ProblemDetail> parameterWrongType(
            MethodArgumentTypeMismatchException ex) {
        return error(HttpStatus.BAD_REQUEST, "invalid-parameter-type",
            "INVALID_PARAMETER_TYPE",
            "A path or query parameter has an invalid type.");
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> dtoInvalid(
            MethodArgumentNotValidException ex) {
        return error(HttpStatus.BAD_REQUEST, "validation-failed",
            "VALIDATION_FAILED",
            "One or more request fields are invalid.");
    }

    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    ResponseEntity<ProblemDetail> unsupportedMediaType(
            HttpMediaTypeNotSupportedException ex) {
        return error(HttpStatus.UNSUPPORTED_MEDIA_TYPE,
            "unsupported-media-type",
            "UNSUPPORTED_MEDIA_TYPE",
            "Use a supported request Content-Type.");
    }

    @ExceptionHandler(HttpMediaTypeNotAcceptableException.class)
    ResponseEntity<Void> unacceptable(
            HttpMediaTypeNotAcceptableException ex) {
        // Do not force application/problem+json when Accept forbids JSON.
        return ResponseEntity.status(HttpStatus.NOT_ACCEPTABLE)
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

**Why not catch everything here?**

- `MissingPathVariableException` usually points to a server-side handler config or binding bug; returning `400` “missing input” wrongly blames the client.
- `AccessDeniedException` and auth errors typically flow through Spring Security and require the matching status, `WWW-Authenticate`/policy.
- `DataIntegrityViolationException` is not automatically an input error; some cases are `409` unique domain conflicts, while others are 5xx failures.
- `NoResourceFoundException`/`NoHandlerFoundException`, `HttpRequestMethodNotSupportedException`, and size limits have their own handlers and are not JSON parsing errors.
- With constraints directly on method parameters, newer Spring can raise `HandlerMethodValidationException`; handle it specifically per config instead of assuming `MethodArgumentNotValidException`.

In the example, `dtoInvalid` returns a generic `VALIDATION_FAILED` code to stay focused on flow; production can add `errors[]` from `BindingResult` with **safe field names and codes**, omitting `rejectedValue`. Responses from every handler should be tested with actual filters/advice: error status and Content-Type can be affected when a client accepts only restricted media types.

## 9. Security and Error Precedence

A request with both an invalid token and malformed JSON has no immutable “priority” status. Spring Security or a gateway can return `401/403` before MVC ever parses the body.

- **Authorization** is an auth/security concern, not a generic business `MissingRequestHeaderException`.
- Only the service/repository decides whether the caller has permission on `customerId`/invoice; `404` may be used to hide existence.
- Never return `ex.getMessage()` or rejected bodies; parser errors can expose sensitive values.
- Idempotency keys are length-bounded and scoped per tenant/payload; never log them verbatim.
- DTOs accept only required fields; never mass-assign `paid`/`ownerId`/`roles`.

Never query resource existence inside a JSON parse error handler to pick a status: it violates layering and risks leaking information.

## 10. Observing Errors Without Leaking Data

| Place | What to Store | What to Avoid |
| --- | --- | --- |
| Client | HTTP status, `type`, `code`, safe field names | Parser messages, SQL, stack traces, PII |
| Internal logs/traces | Route template, trusted correlation ID, exception class, error code | Raw JSON body, bearer tokens, cookies |
| Metrics | Error counts by `route/status/code` and post-deploy ratios | User/order/token as high-cardinality labels |

Spikes in `INVALID_JSON_BODY` after a release may indicate serializer/SDK changes; spikes in `MISSING_QUERY_PARAMETER` usually mean clients are unaware of a required input; `415` spikes occur when `Content-Type`/`consumes` changes; `406` spikes occur when `Accept` or `produces` changes. Investigate via redacted internal logs rather than reflecting raw exceptions in responses.

## 11. OpenAPI 3.1 Must Reflect the Runtime Error Contract

A condensed contract excerpt:

```yaml
openapi: 3.1.0
info:
  title: Invoices API
  version: 1.0.0
servers:
  - url: https://api.example.test
security:
  - bearerAuth: []

paths:
  /api/invoices:
    get:
      operationId: listInvoices
      parameters:
        - name: page
          in: query
          required: true
          schema: { type: integer, minimum: 1 }
      responses:
        '200':
          description: Invoices visible to caller
          content:
            application/json:
              schema:
                type: array
                items: { $ref: '#/components/schemas/InvoiceView' }
        '400':
          $ref: '#/components/responses/BadRequest'
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '406': { description: No acceptable representation }

    post:
      operationId: createInvoice
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string, minLength: 1, maxLength: 128 }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/CreateInvoiceRequest' }
      responses:
        '201':
          description: Created
          headers:
            Location:
              description: URI of new invoice
              schema: { type: string }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/InvoiceView' }
        '400':
          $ref: '#/components/responses/BadRequest'
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '409': { description: Domain or idempotency conflict }
        '415':
          $ref: '#/components/responses/UnsupportedMediaType'
        '406': { description: No acceptable representation }

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    InvoiceLineRequest:
      type: object
      required: [productId, quantity]
      properties:
        productId: { type: integer, format: int64, minimum: 1 }
        quantity: { type: integer, minimum: 1, maximum: 100 }
    CreateInvoiceRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId: { type: integer, format: int64, minimum: 1 }
        items:
          type: array
          minItems: 1
          items: { $ref: '#/components/schemas/InvoiceLineRequest' }
    InvoiceView:
      type: object
      required: [id, state]
      properties:
        id: { type: integer, format: int64 }
        state: { type: string }
    ApiProblem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        code: { type: string }

  responses:
    BadRequest:
      description: JSON body, required parameter or validation invalid
      content:
        application/problem+json:
          schema: { $ref: '#/components/schemas/ApiProblem' }
    UnsupportedMediaType:
      description: Send application/json request body
      content:
        application/problem+json:
          schema: { $ref: '#/components/schemas/ApiProblem' }
```

**Note:** schemas for `401/403/409/422` in the example are simplified, not full production schemas. Never publish `422` if the runtime does not return it; `GET` missing `page` must return `400` as contracted. `requestBody.content.application/json` documents `Content-Type`, whereas `Authorization` belongs in `securitySchemes` and `Accept` is implied by response media types—**do not** declare them as regular header parameters.

SDK generators use error statuses and schemas, yet they do not enforce security policies or server-side field validation. Runtime testing remains mandatory.

## 12. MockMvc: Testing Real Error Paths, Not Direct Controller Calls

MockMvc routes requests through Spring MVC mappings, argument resolvers, and converters; it is well suited to verifying exception mapping. The following examples assume a test context with controller, advice, mocked service, and Spring Security Test.

### 12.1 Invalid JSON Syntax Becomes 400

```java
@Test
void malformedJsonHasStableProblemCode() throws Exception {
    mvc.perform(post("/api/invoices")
            .with(user("alice")).with(csrf())
            .header("Idempotency-Key", "invoice-test-1")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON, MediaType.APPLICATION_PROBLEM_JSON)
            .content("{\"customerId\":15,\"items\":["))
        .andExpect(status().isBadRequest())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
        .andExpect(jsonPath("$.code").value("INVALID_JSON_BODY"));

    verifyNoInteractions(invoiceService);
}
```

### 12.2 Missing Query and Header

```java
@Test
void missingPageReturns400WithQueryCode() throws Exception {
    mvc.perform(get("/api/invoices")
            .with(user("alice"))
            .accept(MediaType.APPLICATION_JSON, MediaType.APPLICATION_PROBLEM_JSON))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("MISSING_QUERY_PARAMETER"))
        .andExpect(jsonPath("$.errors[0].name").value("page"));
}

@Test
void missingIdempotencyKeyIsNotJsonError() throws Exception {
    mvc.perform(post("/api/invoices")
            .with(user("alice")).with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"customerId\":15,\"items\":[]}"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("MISSING_REQUIRED_HEADER"));
}
```

### 12.3 Request Media Type 415 and Accept 406

```java
@Test
void textPlainRequestIs415() throws Exception {
    mvc.perform(post("/api/invoices")
            .with(user("alice")).with(csrf())
            .header("Idempotency-Key", "invoice-test-2")
            .contentType(MediaType.TEXT_PLAIN)
            .accept(MediaType.APPLICATION_JSON, MediaType.APPLICATION_PROBLEM_JSON)
            .content("{\"customerId\":15}"))
        .andExpect(status().isUnsupportedMediaType())
        .andExpect(jsonPath("$.code").value("UNSUPPORTED_MEDIA_TYPE"));
}

@Test
void unacceptableResponseTypeIs406() throws Exception {
    mvc.perform(get("/api/invoices")
            .with(user("alice"))
            .param("page", "1")
            .accept(MediaType.TEXT_PLAIN))
        .andExpect(status().isNotAcceptable());
}
```

**Tests must explicitly configure CSRF/filters and authorization:** `with(user(...))` supplies a mocked principal in Spring Security Test, which does not prove production security blocks cross-tenant access. When testing a controller in isolation, `invoiceService` is mocked; integration tests with a real database and security configuration are required.

### Minimum CI Matrix

| ID | Request | Status and Invariant |
| --- | --- | --- |
| T01 | Valid POST JSON, headers, and permissions | `201` + `Location`; service creates exactly one invoice. |
| T02 | POST malformed JSON | `400 INVALID_JSON_BODY`; service not called. |
| T03 | POST wrong JSON type, `quantity={}` | `400`; nothing written. |
| T04 | POST empty body, required `@RequestBody` | `400` per contract. |
| T05 | POST missing `Idempotency-Key` | `400 MISSING_REQUIRED_HEADER`. |
| T06 | GET missing `page` | `400 MISSING_QUERY_PARAMETER`. |
| T07 | GET `page=banana` | `400 INVALID_PARAMETER_TYPE`. |
| T08 | POST `quantity=0`, DTO has `@Min(1)` | `400 VALIDATION_FAILED` per policy. |
| T09 | POST `Content-Type: text/plain` | `415 UNSUPPORTED_MEDIA_TYPE`. |
| T10 | GET `Accept: text/plain` | `406`; do not force Problem JSON when unacceptable. |
| T11 | Missing/invalid token | `401` and valid auth challenge; not treated as JSON error. |
| T12 | Tenant B user sends tenant A customerId | `403/404`; data unchanged. |
| T13 | Body exceeds gateway limit | `413` or contract limit; no OOM. |
| T14 | Changing Jackson strictness/`consumes` | Legacy client test detects drift. |
| T15 | Reused idempotency key with different payload | `409` if specified by API; no second side effect. |

**Never test only by calling `controller.create(new CreateInvoiceRequest(...))` directly:** that skips Jackson, Servlet parameter resolution, media negotiation, and exception advice.

## 13. Deployment and Spring Upgrade Notes

- If extending `ResponseEntityExceptionHandler`, **override the appropriate `handle...` methods**; never add duplicate `@ExceptionHandler` methods in the same class. With multiple advices, verify scopes/`@Order` to avoid overlapping handlers.
- Security/gateways can return `401/413/431` **before the application**, so never promise that every error carries Spring Problem Details. Aligning across gateways requires dedicated configuration and end-to-end tests.
- Never pass `ex.getMostSpecificCause().getMessage()` directly into `detail`; enforce request size/depth limits, redaction, and no-store.
- Changing `code` or status values is **API evolution**; test old clients/SDKs when upgrading Spring, Jackson, or changing `consumes/produces`.

## 14. Practice Exercise: Standardizing Refund API Errors

Design `POST /api/refunds` accepting:

```json
{"paymentId":"pay_123","amountMinor":150000,"reason":"DUPLICATE_CHARGE"}
```

Contract: requires `Content-Type: application/json`, `Idempotency-Key`; `amountMinor` positive, `reason` in enum; `GET /api/refunds` requires positive integer `page`. Only callers authorized on the payment may refund it. Success returns `201 + Location`; refundable balance is checked inside a transaction.

**Tasks:** write DTO/controller and handlers for `HttpMessageNotReadableException`, `MissingServletRequestParameterException`, `MissingRequestHeaderException`, `MethodArgumentTypeMismatchException`, and `HttpMediaTypeNotSupportedException`. Decide the response for `Accept: text/plain` when the server only produces JSON. Write OpenAPI schemas/statuses and eight MockMvc tests: malformed JSON/empty body/wrong type, missing key, missing page, `page=abc`, 415, 406; add security/concurrency tests.

| Error | Response |
| --- | --- |
| `{"paymentId":` | `400 INVALID_JSON_BODY` |
| Missing key or `page` | `400` with corresponding missing code |
| `page=abc` | `400 INVALID_PARAMETER_TYPE` |
| `Content-Type: text/plain` | `415 UNSUPPORTED_MEDIA_TYPE` |
| `Accept: text/plain` | `406`, optionally empty body |
| `amountMinor=-1` | `400/422 VALIDATION_FAILED` per contract |
| Cross-tenant payment / insufficient refundable balance | `403/404` per auth or `409` domain conflict |

## 15. Checklist

- [ ] JSON syntax/type/empty body are separated from Bean Validation and missing query/header.
- [ ] Wrong `Content-Type` → 415; unsatisfied `Accept` → 406 when negotiation fails.
- [ ] Route missing a path segment is not mislabeled as missing query; unsupported methods preserve 405.
- [ ] Advice registers no duplicate handlers alongside `ResponseEntityExceptionHandler`.
- [ ] Problem Details has stable `type/code` and leaks no rejected PII/secrets.
- [ ] Security, domain conflicts, and 5xx are classified separately.
- [ ] OpenAPI documents required inputs, media types, and error schemas matching runtime.
- [ ] MockMvc tests 400/415/406; integration tests cover security, gateway limits, and DB.
- [ ] Metrics/traces apply redaction; CI detects error contract changes.

**Conclusion:** standardizing API errors means distinguishing **error sources**, not forcing every exception into an identical envelope. Spring MVC provides resolvers, converters, and advice to return accurate `400/415/406` responses; overall reliability and safety also depend on HTTP contracts, security, gateways, and testing.
