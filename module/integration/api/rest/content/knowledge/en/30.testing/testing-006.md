# Testing Schemas, Validation, and Problem Details

A REST API can return `200 OK` for syntactically valid JSON that is semantically wrong, or return `500 Internal Server Error` for `quantity: -1` which should have been rejected immediately. When frontends, mobile apps, and partners share an API, such bugs make client handling brittle, let test gaps slip through, and cause silent contract drift.

In the **Testing** section of the REST API design module, we combine three layers:

1. **Schema/contract**: specifies and verifies data shapes, types, required fields, structural bounds, and responses published in OpenAPI.
2. **Validation**: verifies input constraints across layers, from the JSON parser to DTOs, business logic, and the database.
3. **Problem Details**: returns structured, stable, testable HTTP errors per **RFC 9457**, replacing ad-hoc error strings or stack traces.

The learning goal is to write automated tests covering happy paths, boundary cases, and security errors while understanding **what each test proves**. Examples throughout use Java 17+, Spring Boot 3.x/Spring MVC, Jakarta Bean Validation, and OpenAPI 3.1; the principles apply equally to Jakarta REST or equivalent frameworks.

## 1. Separating Verification Layers So No Behavior Slips Through

Consider `POST /v1/orders` with JSON:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "customerEmail": "linh@example.com",
  "items": [
    {"sku": "BOOK-42", "quantity": 2}
  ],
  "deliveryAddressId": "ADDR-100"
}
~~~

The server must answer distinct questions:

| Layer | Question | Example Failure | Typical Outcome |
| --- | --- | --- | --- |
| **HTTP/media type** | Can headers and body be processed? | `Content-Type: text/plain` on a JSON-only endpoint | `415 Unsupported Media Type` |
| **JSON parser** | Is the body syntactically valid and decodable into expected types? | Missing `}`, `quantity` is an object instead of a number | `400 Bad Request` |
| **Schema** | Does the structure conform to the contract? | Missing `items`, array > 100 elements, unknown field | `400` or `422` per published policy |
| **Bean Validation** | Do DTO values satisfy constraints? | `quantity: 0`, blank `customerEmail` | `422 Unprocessable Content` in this example |
| **Business/authorization** | Is the command valid in the current context? | Duplicate SKU, address belongs to another caller, out of stock | `422`, `403`, `404`, or `409` depending on scenario |
| **Database/concurrency** | Do invariants hold under races? | Two requests creating the same unique order code | Unique constraint, conditional update; controlled error mapping |
| **Response contract** | Do responses and errors match documentation? | Server advertises 201 yet returns wrong type for `id` | Contract test must fail |

**Schemas do not equal complete validation.** A schema can specify `quantity` is an integer between 1 and 1,000, yet cannot know whether the tenant has sufficient stock or whether the user owns `deliveryAddressId`. Conversely, checking only inside the service is too late if the parser already allocated an oversized body; enforce size and depth limits prior to deserialization.

### 1.1. HTTP Status Codes Must Match Real Behavior

In this example, we adopt the convention:

- `400`: malformed/unreadable JSON, missing required headers, or unreadable structure.
- `422`: JSON decoded into a DTO, but value constraints failed, e.g., `quantity` < 1 or empty `items`.
- `409`: conflict with current resource state, e.g., out of stock at order creation or idempotency key reused with a different payload.
- `415`: unsupported media type; `413`: payload too large; `401`/`403`: failed authentication or authorization.

This is **a contract choice**, not a universal HTTP mandate requiring all Bean Validation errors to return 422. Spring MVC defaults to **400** for `MethodArgumentNotValidException`. Using 400 consistently for all input errors is also valid if documented clearly in OpenAPI. Tests must follow the **chosen convention**, avoiding arbitrary mixing of 400/422 across endpoints.

## 2. Writing Schemas as the Source of Reference for Requests and Responses

OpenAPI 3.1 aligns more closely with JSON Schema 2020-12. Minimal contract example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the order
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderCreated'
        '400':
          description: Malformed or unreadable JSON
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '409':
          description: Business state conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '422':
          description: Data failed value constraints
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '415':
          description: Unsupported media type
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerEmail, items, deliveryAddressId]
      additionalProperties: false
      properties:
        customerEmail:
          type: string
          minLength: 1
          maxLength: 254
          format: email
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            required: [sku, quantity]
            additionalProperties: false
            properties:
              sku:
                type: string
                minLength: 1
                maxLength: 64
              quantity:
                type: integer
                minimum: 1
                maximum: 1000
        deliveryAddressId:
          type: string
          minLength: 1
          maxLength: 64
    OrderCreated:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [CREATED]
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        violations:
          type: array
          items:
            type: object
            required: [field, code, message]
            properties:
              field: {type: string}
              code: {type: string}
              message: {type: string}
~~~

A production spec also needs `security`, 401/403/413/429/5xx responses, examples, header limits, links, and related GET endpoints. The snippet above focuses solely on **testing schemas and errors**.

### 2.1. Do Not Assume Every Tool Enforces Every Keyword Identically

Points that require explicit testing:

1. `required` mandates **property presence**, not every value constraint unless the property schema restricts it. With `type: string`, `null` is invalid; nullable fields in OpenAPI 3.1 must be declared explicitly, e.g., `type: [string, 'null']`.
2. `minLength: 1` does not automatically forbid `"   "`. Java `@NotBlank` rejects whitespace; align contracts and implementations with explicit rules if needed.
3. `format: email` or `format: uri-reference` may be treated as **annotations** rather than assertions depending on validator configuration and dialect. Never rely on `format` alone as proof of business validation.
4. `additionalProperties: false` specifies that requests reject fields outside the schema. However, a project's default Jackson config may **ignore unknown fields**. Configure the deserializer or run runtime schema checks to match the contract; if pursuing forward compatibility, permit unknown fields intentionally in both docs and code.
5. Between JSON and Java, **type coercion** can occur—such as converting string `"2"` into integer 2 depending on Jackson settings. Standalone schema tests on docs do not prove the live API rejects coerced types; verify via HTTP tests.
6. `uniqueItems` (if used) compares uniqueness across whole JSON elements, which does not mean “no duplicate `sku`” when `quantity` differs. Unique-SKU constraints belong in DTO/domain checks or custom validators.

Contracts should define behavior for **missing fields, `null` fields, empty strings, whitespace, out-of-range numbers, extra fields, and `null` array elements**. These are commonly missed when testing only a single valid JSON payload.

## 3. Bean Validation in Spring: Checking in the Right Place

With Spring Boot 3, include the Jakarta Bean Validation starter if not already present. Build DTOs containing only fields clients are permitted to supply:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;

public record CreateOrderRequest(
    @NotBlank
    @Email
    @Size(max = 254)
    String customerEmail,

    @NotEmpty
    @Size(max = 100)
    List<@Valid LineItem> items,

    @NotBlank
    @Size(max = 64)
    String deliveryAddressId
) {
    public record LineItem(
        @NotBlank @Size(max = 64) String sku,
        @NotNull @Min(1) @Max(1000) Integer quantity
    ) {}
}
~~~

When a controller uses `@Valid @RequestBody`, Spring deserializes JSON via Jackson and then invokes Bean Validation. Each annotation plays a distinct role:

| Annotation | Checks | Notes |
| --- | --- | --- |
| `@NotNull` | Disallows `null` | Use `Integer` to distinguish missing/`null` from 0; primitive `int` defaults to 0 |
| `@NotEmpty` | Non-empty collection/string | Does not validate elements inside |
| `@NotBlank` | Non-null string with at least one non-whitespace char | Suited for required IDs/strings, unlike pure `minLength` |
| `@Size` | Limits string length or collection item count | Not a byte limit on the entire HTTP request |
| `@Min`/`@Max` | Numeric bounds | Does not cover business rules like inventory limits |
| `@Email` | Email syntax per validation provider | Does not prove mailbox existence or ownership |
| `@Valid` | Cascades validation into nested objects | Must be placed correctly so `items[0]` is not skipped |

For example, `items: []` is rejected by `@NotEmpty`; `items: [{"sku":"BOOK-42","quantity":0}]` by `@Min(1)`; missing `quantity` becomes `null` on `Integer` and is rejected by `@NotNull`. If `items` contains `null`, `@Valid` alone does not forbid null elements. When contracts disallow null items, use `List<@NotNull @Valid LineItem>` and add corresponding tests.

When enforcing `additionalProperties: false` from the schema, align Jackson configuration across the app—for example in Spring Boot:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

This is an **application-wide** setting; evaluate backward compatibility before enabling it when live clients exist. Never assume DTO annotations automatically block unknown fields. For numbers, booleans, enums, and dates, decide whether coercion is accepted and test real HTTP requests rather than only post-deserialization Java objects.

### 3.1. Insufficient When Business Rules Fail

A valid DTO can still contain two line items with the same SKU, a delivery address belonging to another tenant, or an out-of-stock product. The service must enforce these rules within the authenticated context, e.g.:

~~~java
Set<String> seen = new HashSet<>();
for (CreateOrderRequest.LineItem item : request.items()) {
    if (!seen.add(item.sku())) {
        throw new InvalidOrderException("DUPLICATE_SKU");
    }
}
// Verify address belongs to authenticated principal/tenant.
// Verify stock inside a transaction with required locking/conditional update.
~~~

The snippet above is a service excerpt; `Set`/`HashSet` come from `java.util`. Error codes like `DUPLICATE_SKU` should map to Problem Details. Never send raw internal exception details to clients.

**Validation also has race conditions.** Checking “order code does not exist yet” before writing allows two concurrent requests to pass simultaneously. Database unique/foreign-key constraints or conditional updates provide the final safeguard. Contention failures must map cleanly to 409/422 rather than leaking SQL exceptions or returning 500 for anticipated conflicts.

### 3.2. Validation Is Not Authorization

DTOs must never accept `role`, `isAdmin`, `tenantId`, or `unitPrice` as trusted client input. Prices, owners, tenants, and resource permissions must be resolved **server-side** from the principal and authoritative business data. Schema-valid JSON does not prove the caller has permission. Verifying user A cannot read/modify user B's order is a **security integration test**, never replaceable by schema checks.

## 4. Problem Details: Standardized Error Contracts

**RFC 9457 Problem Details** defines a standard way to describe HTTP errors. Its JSON media type is `application/problem+json`. Illustrative validation error response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/validation",
  "title": "Invalid request data",
  "status": 422,
  "detail": "One or more fields failed validation constraints.",
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "OUT_OF_RANGE",
      "message": "Value is outside the allowed range."
    }
  ]
}
~~~

**Standard** Problem Details members:

| Member | Meaning | Recommended Rule |
| --- | --- | --- |
| `type` | URI reference identifying the **problem type** | Use a stable URI, ideally documented for developers; defaults to `about:blank` |
| `title` | Short summary of the problem type | Should stay stable per type; may be localized |
| `status` | HTTP status code described | Must match the actual response HTTP status; never substitutes for it |
| `detail` | Explanation for this specific occurrence | Keep safe and helpful; never expose stack traces or sensitive data |
| `instance` | URI reference identifying this specific occurrence | Optional; need not equal the called resource URI |

`code` and `violations` in the example are **application-defined extension members**, not mandatory RFC 9457 fields. Clients therefore rely on API documentation to interpret them. Keep `code` stable across display-language changes; never parse prose in `detail` to drive client logic.

**Consistent schema for field violations:** this example uses Bean Validation-style paths such as `items[0].quantity`. If an API adopts **JSON Pointer (RFC 6901)** like `/items/0/quantity`, apply it uniformly, escape `~`/`/` properly, and document it. Never mix both path styles across endpoints.

### 4.1. When Are `violations` Unnecessary?

A 409 due to out-of-stock does not necessarily stem from an invalid field; it stems from changed **current state**:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/inventory-conflict",
  "title": "Cannot create order in current state",
  "status": 409,
  "detail": "An item no longer has sufficient stock.",
  "code": "INVENTORY_CONFLICT"
}
~~~

For `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, and `500`, messages may need **less detail** to avoid leaking resources, identities, or system internals. Response origin also varies: some errors are produced by Spring Security filters or reverse proxies **before** reaching controllers/advice; test the full real path.

### 4.2. Pitfalls to Avoid

- Returning `HTTP 200` with `{"success": false}` for input errors; clients, gateways, and metrics misinterpret it as success.
- Returning `status: 422` in JSON while actual HTTP status is `500` or `400`; the two layers disagree.
- Including exception messages, SQL, access tokens, emails, addresses, or raw secret field values inside `detail` or `violations`.
- Varying `type` URL per request; `type` identifies the **error category**, whereas `instance` identifies the occurrence.
- Letting clients depend on `violations` array ordering; choose stable field codes, and sort in handlers/tests for deterministic output.
- Logging raw request bodies on every validation error; log concisely with error code, endpoint, and traceId after redacting sensitive fields.

## 5. Spring MVC: Returning Structured, Testable Errors

Assume `OrderService` handles authorization and business logic; the controller focuses on the HTTP contract:

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping(value = "/v1/orders",
                 consumes = MediaType.APPLICATION_JSON_VALUE,
                 produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderCreated> create(
            @Valid @RequestBody CreateOrderRequest request,
            Authentication authentication) {
        // SecurityFilterChain requires login and the service checks real permissions.
        String principal = authentication.getName();
        OrderCreated created = orders.create(principal, request);
        return ResponseEntity
            .created(URI.create("/v1/orders/" + created.id()))
            .body(created);
    }
}

record OrderCreated(String id, String status) {}

interface OrderService {
    OrderCreated create(String trustedPrincipal,
                        CreateOrderRequest request);
}
~~~

In production, the principal must be authenticated by Spring Security; the service must verify tenant/resource access and treat server-side data as the source of truth. Security filters may block requests with 401/403 before the controller runs. Valid requests are expected to return `201 Created` and `Location` per the OpenAPI contract above.

### 5.1. Mapping DTO, JSON Parser, and Business Conflict Errors

Create a `@RestControllerAdvice` with explicit HTTP statuses and error codes:

~~~java
import java.net.URI;
import java.util.Comparator;
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.validation.FieldError;
import org.springframework.validation.ObjectError;

@RestControllerAdvice
public class ApiProblemAdvice {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> validation(
            MethodArgumentNotValidException exception) {

        List<Violation> fields = exception.getBindingResult()
            .getAllErrors()
            .stream()
            .map(error -> new Violation(
                error instanceof FieldError fe ? fe.getField() : "$",
                safeCode(error),
                safeMessage(error)
            ))
            .sorted(Comparator
                .comparing(Violation::field)
                .thenComparing(Violation::code))
            .toList();

        ProblemDetail p = newProblem(
            422, "validation", "Invalid request data",
            "VALIDATION_FAILED",
            "One or more fields failed validation constraints."
        );
        p.setProperty("violations", fields);
        return asResponse(422, p);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ProblemDetail> invalidJson(
            HttpMessageNotReadableException exception) {
        ProblemDetail p = newProblem(
            400, "invalid-json", "Unreadable JSON",
            "INVALID_JSON", "Malformed body syntax or invalid data type."
        );
        return asResponse(400, p);
    }

    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    public ResponseEntity<ProblemDetail> unsupportedMedia(
            HttpMediaTypeNotSupportedException exception) {
        ProblemDetail p = newProblem(
            415, "unsupported-media-type", "Unsupported media type",
            "UNSUPPORTED_MEDIA_TYPE",
            "Endpoint requires Content-Type: application/json."
        );
        return asResponse(415, p);
    }

    @ExceptionHandler(OrderConflictException.class)
    public ResponseEntity<ProblemDetail> conflict(
            OrderConflictException exception) {
        ProblemDetail p = newProblem(
            409, "inventory-conflict",
            "Cannot create order in current state",
            "INVENTORY_CONFLICT",
            "An item no longer has sufficient stock."
        );
        return asResponse(409, p);
    }

    private static ProblemDetail newProblem(
            int status, String type, String title,
            String code, String detail) {
        ProblemDetail p = ProblemDetail.forStatus(status);
        p.setType(URI.create("https://api.example.com/problems/" + type));
        p.setTitle(title);
        p.setDetail(detail);
        p.setProperty("code", code);
        return p;
    }

    private static ResponseEntity<ProblemDetail> asResponse(
            int status, ProblemDetail p) {
        return ResponseEntity.status(status)
            .contentType(MediaType.valueOf("application/problem+json"))
            .header("Cache-Control", "no-store")
            .body(p);
    }

    private static String safeCode(ObjectError error) {
        String raw = error.getCode();
        return switch (raw == null ? "" : raw) {
            case "NotBlank", "NotEmpty", "NotNull" -> "REQUIRED";
            case "Min", "Max", "Size" -> "OUT_OF_RANGE";
            case "Email" -> "INVALID_EMAIL";
            default -> "INVALID_VALUE";
        };
    }

    private static String safeMessage(ObjectError error) {
        return switch (safeCode(error)) {
            case "REQUIRED" -> "Field is required.";
            case "OUT_OF_RANGE" -> "Value is outside the allowed range.";
            case "INVALID_EMAIL" -> "Invalid email format.";
            default -> "Invalid value.";
        };
    }

    public record Violation(
        String field, String code, String message
    ) {}
}

class OrderConflictException extends RuntimeException {}
~~~

This snippet uses Spring MVC `ProblemDetail` (Spring Framework 6+) and returns the body with the standard media type. `ProblemDetail` supports extension properties; when serialized by Spring MVC/Jackson, `code` and `violations` appear as extended JSON fields. Emit only **mapped error codes** and fixed safe messages—never serialize `exception.getMessage()` or `FieldError.getRejectedValue()` to clients. For class-level validation, `"$"` in this example indicates a constraint not tied to a single field.

Above, `MethodArgumentNotValidException` maps to 422 per contract. If an API selects 400, keep handler, OpenAPI, and tests synchronized. For `ConstraintViolationException` from `@RequestParam`/`@PathVariable` or service method validation, add dedicated handlers matching error semantics; Spring Framework 6.1+ also has `HandlerMethodValidationException`. Never assume a single advice covers every validation source.

For HTTP 401/403 generated by Spring Security filters, configure `AuthenticationEntryPoint`/`AccessDeniedHandler` for consistent error formatting. For 413 at a gateway, the ingress may return HTML; test through the gateway as well if all errors must conform to `application/problem+json`. For cross-origin browser APIs, error responses to **allowed origins** also require CORS headers, otherwise the frontend sees only a CORS error.

## 6. Writing Tests for Valid, Invalid, and Boundary Conditions

A **schema test** verifies sample data matches a schema; an **HTTP integration test** verifies the real server returns the right response. Both are needed: a valid OpenAPI spec is useless if the controller accepts or rejects data differently from the contract.

| Request | Layer Under Test | Example Expectation |
| --- | --- | --- |
| Valid, authorized request | HTTP + DTO + service | 201, `Location`, JSON `OrderCreated` |
| JSON body missing closing brace | Parser | 400, `INVALID_JSON` |
| `quantity` is an object | Jackson binding | 400, `INVALID_JSON` |
| `items: []` | Bean Validation | 422, `VALIDATION_FAILED` |
| `quantity: 0` | Nested Bean Validation | 422, `violations` points to `items[0].quantity` |
| Missing `quantity` | `@NotNull` | 422 |
| `customerEmail` whitespace only | `@NotBlank` | 422 |
| `items` has 101 elements | `@Size(max = 100)` | 422 |
| Added `isAdmin` field at root | Parser with strict unknown fields | 400 |
| `Content-Type: text/plain` | HTTP media negotiation | 415 |
| Address belonging to another tenant | Business authorization | 403/404 per contract, no order created |
| Order conflicts due to out-of-stock | Domain/DB | 409, `INVENTORY_CONFLICT` |
| Payload exceeds byte or depth limit | Ingress/parser | 413/400 per configured limits |

### 6.1. MockMvc: Verifying Problem Details at the HTTP Level

Example test snippet using `MockMvc` with the controller, validation starter, and advice above:

~~~java
// Assumes mockMvc is injected and ApiProblemAdvice,
// OrderController, ObjectMapper/Bean Validation exist in the test context.
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

@Test
void quantityZeroReturns422ProblemDetail() throws Exception {
    mockMvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "customerEmail": "linh@example.com",
                  "items": [{"sku": "BOOK-42", "quantity": 0}],
                  "deliveryAddressId": "ADDR-100"
                }
                """))
        .andExpect(status().is(422))
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.valueOf("application/problem+json")))
        .andExpect(jsonPath("$.status").value(422))
        .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
        .andExpect(jsonPath("$.violations[0].field")
            .value("items[0].quantity"))
        .andExpect(jsonPath("$.violations[0].code")
            .value("OUT_OF_RANGE"));
}

@Test
void malformedJsonReturns400WithoutStackTrace() throws Exception {
    mockMvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"items\": ["))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("INVALID_JSON"))
        .andExpect(jsonPath("$.detail")
            .value("Malformed body syntax or invalid data type."))
        .andExpect(jsonPath("$.stackTrace").doesNotExist());
}

@Test
void unsupportedMediaTypeReturns415() throws Exception {
    mockMvc.perform(post("/v1/orders")
            .contentType(MediaType.TEXT_PLAIN)
            .content("hello"))
        .andExpect(status().isUnsupportedMediaType())
        .andExpect(jsonPath("$.code")
            .value("UNSUPPORTED_MEDIA_TYPE"));
}
~~~

In a test context with Spring Security enabled, those three requests may be blocked with **401/403 before validation** unless authenticated. Supply a test principal (`@WithMockUser` or mock JWT with matching claims), provide CSRF tokens when policy requires them, or create a separate MVC slice for validation tests alongside standalone security integration tests. **Never disable security in production just to pass 422 tests.**

### 6.2. Verifying Valid Requests and That Services Are Not Called on Invalid Input

For valid requests, mock `OrderService` to return a resource; assert 201, `Location`, and schema-compliant body fields. For requests rejected at the parser/Bean Validation stage, add Mockito `verifyNoInteractions(orders)` to prove business logic **never executes** on invalid input.

~~~java
// Assumes orders is a Mockito mock injected into the controller.
@Test
void missingQuantityNeverCallsService() throws Exception {
    mockMvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "customerEmail": "linh@example.com",
                  "items": [{"sku": "BOOK-42"}],
                  "deliveryAddressId": "ADDR-100"
                }
                """))
        .andExpect(status().is(422))
        .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"));

    verifyNoInteractions(orders);
}
~~~

Never assert only the response code. Assert `Content-Type`, `type`, `status` matching HTTP status, stable `code`, required fields in `violations`, and **absence of sensitive data**. When multiple errors exist, do not depend on validator iteration order; use set/JSONPath assertions or sort deterministically in the handler as shown.

### 6.3. Creating Boundary Test Data

For `items` capped at 100 elements, test at least 0, 1, 100, and 101. For `quantity` from 1 to 1,000, test 0, 1, 1,000, and 1,001. Add null, missing properties, and wrong types. For `sku` max length 64, test ASCII and Unicode strings; `@Size` counts Java/Bean Validation character length, **not UTF-8 bytes**.

Do not generate >1 MiB JSON and claim DTO validation is responsible for returning 413: byte limits belong to HTTP servers/gateways and should be tested in a real integration environment. Likewise, deeply nested JSON is rejected by Jackson before Bean Validation; the error occurs at the parser stage, typically returning 400. When requests use `Transfer-Encoding: chunked` without `Content-Length`, byte limits must still be enforced on actual received bytes.

## 7. Schema Tests and Contract Tests: Checking Both Directions

### 7.1. Validating JSON Samples Against the Schema

Build valid and invalid sample payloads and run a **JSON Schema validator** against `CreateOrderRequest`. For OpenAPI 3.1, ensure the tool uses the right dialect and configures `format` assertions intentionally. Example:

~~~json
{
  "customerEmail": "linh@example.com",
  "items": [{"sku": "BOOK-42", "quantity": 2}],
  "deliveryAddressId": "ADDR-100"
}
~~~

Counter-examples:

~~~json
{"customerEmail":"linh@example.com","items":[],"deliveryAddressId":"ADDR-100"}
~~~

~~~json
{
  "customerEmail": "linh@example.com",
  "items": [{"sku": "BOOK-42", "quantity": 1001}],
  "deliveryAddressId": "ADDR-100"
}
~~~

~~~json
{
  "customerEmail": "linh@example.com",
  "items": [{"sku": "BOOK-42", "quantity": 2}],
  "deliveryAddressId": "ADDR-100",
  "role": "ADMIN"
}
~~~

In this set, all three counter-examples must fail schema validation due to `minItems`, `maximum`, or `additionalProperties: false`. Schema validation results alone **are insufficient** to conclude the HTTP app returns 422: the server may deserialize/bind differently. Therefore, run the same samples against the real API to confirm alignment.

### 7.2. Validating API Responses Against OpenAPI

A solid contract test does more than validate requests; it catches regressions such as:

- `201` missing `Location` when required by contract.
- `OrderCreated.id` turning into a number or `status` returning an undeclared enum value.
- `422` returning `text/html` from a gateway, or `application/json` shaped like `{"error":"bad"}` instead of `application/problem+json`.
- `ProblemDetail.status` mismatching the real HTTP status; `type`/`code` mismatching the error category.
- A release accidentally removing a required field or changing a type without updating the version/contract.

You can use an OpenAPI request/response validator in tests or build a test harness driven by OpenAPI over HTTP, without tying exclusively to a single library. For public partner APIs, run **provider contract tests** alongside **consumer-driven contracts** for key clients. Schemas describe data shapes, while business invariants like “`GET` after `POST` returns the owner's record” require additional scenario/integration tests.

### 7.3. Defining Compatibility as the API Evolves

Adding a **required** request field can break older clients. Changing `quantity` from integer to string, lowering `maxItems`, changing `type`/`code`, or switching 400 to 422 can also break contracts. Adding an optional response field is usually more compatible **if** clients tolerate unknown fields; strict client decoders can still break.

When changing schemas, archive representative payloads and responses from client versions, run regressions with OpenAPI diffs and contract tests, and publish deprecation/versioning policies. Never automatically treat “new schema validates” as proof that older clients still work.

## 8. Negative Testing, Security, and Load

Validation is part of the attack surface. Include these alongside functional tests:

| Category | Inputs to Test | What to Verify |
| --- | --- | --- |
| **JSON parser** | JSON nested hundreds of levels deep, huge strings/numbers | Depth/token limits; controlled response, never 500 |
| **Payload size** | Body exceeding limit, including chunked or compressed payloads | 413; no unbounded body allocation |
| **Coercion** | `"quantity": "2"`, `1.5`, `true`, `null` | Server accepts or rejects per published type policy |
| **Duplicate JSON keys** | Two different `quantity` keys in one object | Layers do not interpret inconsistently; consider rejecting |
| **Mass assignment** | Client adds `tenantId`, `isAdmin`, `price` | Sensitive fields never written; strict schema if declared |
| **Authorization** | ID belonging to another tenant | 403/404 with no info leak; validation leaks no data |
| **Multiple violations** | 10 invalid fields at once | Safe messages, bounded error response size |
| **Content negotiation** | Unacceptable Accept, unsupported media type | 406/415 as appropriate; consistent error representation |
| **Rate/concurrency** | Flood of valid payloads and parallel requests | 429/503/admission limits; service stays healthy |
| **Error path** | Database timeout, unexpected exception, gateway 502 | No internal leaks; traceId and metrics aid debugging |

In particular, **never echo full rejected values** in `violations`. For `password`, token, email, or delivery address fields, a format error must never become a data-exfiltration vector. Never log raw requests unredacted. Cap the number of `violations` and message lengths so attackers cannot abuse validation errors for response amplification.

### 8.1. Practicing Fuzz / Property-Based Testing

Instead of hand-writing hundreds of cases, use generators to produce:

- JSON objects with missing/extra/null fields, strings of length 0–300, arrays of 0–150 items.
- Numbers on boundaries and out of range, Unicode characters, escape sequences, duplicate keys.
- Combinations of `Content-Type` headers, authentication, and payloads.

Define **invariants**: every invalid input is rejected before invoking the service; every error response has HTTP status matching JSON `status`; zero stack traces appear; oversized requests never trigger out-of-memory; unauthorized requests leak zero data. Log generator seeds to reproduce failures, and bound execution time and payload size for load/fuzz tests.

### 8.2. Multi-Layer Testing

~~~mermaid
flowchart TD
    S[OpenAPI 3.1 + JSON Schema] --> C[Contract tests]
    V[DTO + Bean Validation] --> U[Unit tests]
    A[Spring MVC Advice] --> M[MockMvc HTTP tests]
    B[Business + Database] --> I[Integration tests]
    G[Gateway / Spring Security] --> E[End-to-end tests]
    C --> R[Regression / CI]
    U --> R
    M --> R
    I --> R
    E --> R
~~~

**Unit tests** suit custom validators and boundary objects. **MockMvc** suits HTTP controllers/advice, JSON bodies, media types, and error codes. **Integration tests** need a real DB or faithful equivalent for unique constraints, transactions, and concurrent conflicts. **End-to-end tests** check gateways, byte limits, TLS, CORS, Spring Security, and proxy error responses. Avoid duplicating every case across all layers; place each test where it proves the exact behavior and select a few cross-layer critical journeys.

## 9. Diagnostic Workflow When Tests Fail

Suppose `quantity=0` should return 422, yet returns 400, 401, or 500. Trace in order:

1. **401/403**: Did Spring Security block before the controller? Missing token/CSRF? Does the test principal have the right authorities?
2. **415**: Wrong `Content-Type` or endpoint `consumes` mismatch?
3. **400**: Did Jackson fail deserialization, or is Bean Validation using Spring's default 400 convention? Inspect the handled exception **server-side** without exposing raw exceptions to clients.
4. **422 without `violations`**: Is the advice loaded, is `@Valid` in the right place, and is a Bean Validation provider on the classpath?
5. **200/201 despite invalid input**: Is `@Valid` present on `@RequestBody`? Does the DTO have nested constraints? Is the mapper ignoring unknown fields or coercing types?
6. **500**: Unmapped business exception or DB error? Unhandled race or uniqueness violation?
7. **Frontend reports CORS error**: The API may have returned 422/401, yet the browser blocked reading it due to missing CORS headers on the error path. Inspect the request and response in the Network tab.

Inspect redacted logs/traces to pinpoint **which layer actually handled the request**, then fix the root cause. Never turn exceptions into 200 just to make tests “green”, and never disable validation/CSRF without a compensating security design.

## 10. Practice Exercises

**Exercise 1 — Aligning Schema and DTO.** Based on `CreateOrderRequest`, identify every discrepancy between JSON Schema and Bean Validation regarding whitespace-only strings, email format, extra fields, coercion, and null array elements. Propose edits to the schema, DTO, or Jackson config so all three enforce the same contract.

**Exercise 2 — Completing the Exception Handler.** Extend `ApiProblemAdvice` to handle class-level errors and query/path parameter validation according to your Spring version. Standardize 400/422 statuses, `type`, and `code`; write tests confirming neither rejected values nor stack traces reach clients.

**Exercise 3 — Boundary Test Suite.** Write `MockMvc` tests for `items` with 0, 1, 100, and 101 elements; `quantity` of 0, 1, 1,000, and 1,001; `sku` lengths 0, 1, 64, and 65; missing fields, null values, wrong types, and extra fields outside the schema. Verify `OrderService` is never invoked on any parser/DTO error.

**Exercise 4 — Contract Drift.** The API currently returns `201` with `{"id":"ord-1","status":"CREATED"}`. A refactor changes `id` to numeric `1`, and a gateway turns 422 error responses into HTML. Design a test suite using OpenAPI/schemas and HTTP integration to catch both regressions; explain why testing input DTOs alone is not enough.

**Exercise 5 — Security Testing.** User A submits a `deliveryAddressId` belonging to user B, along with `unitPrice` and `tenantId` in the JSON. Identify the controls across schema/parser, authorization, and service/DB; design assertions proving no order is created, no sensitive resource existence is leaked, and client-supplied prices are never trusted.

**Guidance answers:** (1) `minLength` is not equivalent to `@NotBlank`, `format` may go unenforced, and unknown fields/coercion/null items require explicit policies. (2) Never expose exception messages or rejected values; apply consistent 400/422 conventions and test the right layers. (3) Combine boundary + negative cases, verifying HTTP responses and zero service calls. (4) Validate response schemas, media types, and statuses; drift can happen at gateways. (5) Schemas only check shape; server-side principal/tenant resolution and service-level authorization checks are mandatory.
