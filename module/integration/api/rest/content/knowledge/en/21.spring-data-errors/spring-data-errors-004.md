# Distinguishing Binding, Conversion, Validation, and Business Errors

## 1. Why Classify Errors Before Returning an HTTP Status?

In Spring MVC, an endpoint can receive invalid data at multiple layers. For example:

~~~http
POST /v1/orders?notify=true HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"productId":"SKU-21","quantity":2}
~~~

A client may send invalid JSON, pass `notify=maybe`, leave `productId` blank, set `quantity=0`, or attempt to buy a discontinued product. The outcome in all cases is “order could not be created,” yet the **root cause, check location, remediation, and HTTP status** differ.

In the **Spring Data and Errors** chapter of the **INTEGRATION_API_REST** module, the focus is on four categories:

1. **Binding:** mapping request data to Java parameters or objects.
2. **Conversion/deserialization:** transforming input values into appropriate Java types.
3. **Validation:** checking structural and data constraints after an object has been constructed.
4. **Business/domain rules:** checking whether an operation **is permitted by current system state and business policies**.

**Key point:** these are *layered error sources*, not mutually exclusive exceptions. Conversion often happens **inside binding**; distinguish them by **failure condition and responsibility**, not merely by exception name.

## 2. Path of a Request in Spring MVC

~~~mermaid
flowchart TD
    A["HTTP request"] --> S["Security filters: preliminary authN/authZ"]
    S --> H["Handler mapping: path + method + consumes"]
    H --> B["Argument resolution: path/query/header/body"]
    B --> C["Conversion, JSON deserialization"]
    C --> V["Bean Validation / method validation"]
    V --> D["Service: resource permissions, business rules"]
    D --> T["Repository, transaction, DB constraints"]
    T --> O["HTTP response / exception mapping"]
    S --> O
    H --> O
    B --> O
    C --> O
    V --> O
    D --> O
~~~

Actual ordering depends on configuration. Security typically runs before the controller; JSON goes through `HttpMessageConverter` differently from form/query binding; validation can run via MVC or AOP. Return statuses **according to the cause**, rather than defaulting every error to `400` or `500`.

### 2.1. Quick Identification Matrix

| Category | Example | Detecting Component | Typically Suitable HTTP Status |
|---|---|---|---|
| **Routing/media type** | `POST` to a URL with no handler; sending XML to a JSON-only endpoint | Handler mapping, message converter | 404/405/415; not a DTO validation error |
| **Binding: missing data** | Missing required `@RequestParam("page")` | MVC argument resolver | **400 Bad Request** |
| **Conversion** | `page=abc` for `int`; malformed UUID | `ConversionService`, argument resolver | **400** |
| **JSON deserialization** | Malformed JSON, `quantity: "abc"` for `int` | Jackson via `HttpMessageConverter` | **400** |
| **Validation** | Violated `@Min(1)`; blank `@NotBlank` | Bean Validation / method validation | **400** under common contracts |
| **Business** | Ordering discontinued product; modifying `PAID` order | Domain service/state machine | **409 Conflict**, sometimes **422** per contract |
| **Concurrency** | Stale `If-Match`, changed version | HTTP precondition + transaction/CAS | **412 Precondition Failed** |
| **Authorization** | Cross-tenant resource, user lacks permission | Spring Security + service policy | **401/403/404** per semantics |
| **Infrastructure** | Database connection lost, storage timeout | Repository/driver/downstream | Appropriate **500/503**, not default 400/409 |

`422 Unprocessable Content` can fit certain semantic errors, but **Spring does not map all Bean Validation failures to 422 automatically**. This lesson uses **400** for input/validation, **409** for domain conflicts, and **412** for preconditions.

## 3. Binding: Linking HTTP Sources to Java Parameters

### 3.1. Missing Parameters, Wrong Names, and Structural Errors

~~~java
@GetMapping("/v1/orders")
Page<OrderView> list(
    @RequestParam("page") int page,
    @RequestParam(name = "size", defaultValue = "20") int size
) {
    return orderService.findPage(page, size);
}
~~~

With `GET /v1/orders?size=20`, the request omits the required `page`. Spring MVC typically throws `MissingServletRequestParameterException`, resulting in **400** via the default error handler or custom advice. If the API intends `page` to be optional, **fix the contract** with `defaultValue`/`required=false`/`Optional` rather than catching every missing-parameter error and silently applying an undocumented default.

`@RequestHeader`, `@CookieValue`, and `@PathVariable` have their own missing-value behavior. Path variables come from URI templates; an **unmatched route** typically produces **404**, whereas a matched handler missing a parameter due to internal mapping misconfiguration may be a server configuration bug, not always invalid client input.

### 3.2. Binding a Form Object

~~~java
record OrderFilter(
    String status,
    Integer page,
    Integer size
) {}

@GetMapping("/v1/orders/search")
List<OrderView> search(@ModelAttribute OrderFilter filter) {
    return orderService.search(filter);
}
~~~

`@ModelAttribute` binds query/form data into an object. `?page=abc` produces a **field error** when converting to `Integer`; depending on the Spring version and signature, the error may surface through `MethodArgumentNotValidException`, `BindException`, or `BindingResult`.

You can place `BindingResult` **immediately after** a model attribute; REST APIs typically use `@RestControllerAdvice` to standardize errors centrally.

**Beware of mass assignment:** do not bind directly to entities with `role`, `price`, `tenantId`, or `approved` fields from client-supplied values. Use a dedicated DTO with editable fields, an allowlist, and authorization checks. Successful binding only proves **values were placed into the object**, never that **the user is allowed to change those values**.

## 4. Conversion and JSON Deserialization

### 4.1. Converting Query/Path/Header Values to Java Types

~~~java
@GetMapping("/v1/orders/{orderId}")
OrderView get(
    @PathVariable("orderId") UUID orderId,
    @RequestParam(name = "includeItems", defaultValue = "false")
        boolean includeItems
) {
    return orderService.get(orderId, includeItems);
}
~~~

| Input | Target Type | Outcome |
|---|---|---|
| `/v1/orders/not-a-uuid` | `UUID` | `MethodArgumentTypeMismatchException` or equivalent conversion error; typically 400 |
| `?includeItems=maybe` | `boolean` | 400 if not among boolean values accepted by converter |
| `?from=2026-13-40` | `LocalDate` with `@DateTimeFormat` | 400 because date is invalid |
| `?sort=invalidValue` | enum `SortMode` | 400 if enum converter rejects it |

Spring uses `ConversionService`/formatters; a custom `Converter<String,T>` alters accepted values and must be tested. **Failed path conversion does not default to 404**; however, a route regex can prevent the route from matching, in which case 404 is returned.

### 4.2. JSON Bodies Take a Different Processing Path

~~~java
record CreateOrderRequest(
    @NotBlank String productId,
    @NotNull @Min(1) Integer quantity
) {}

@PostMapping(path = "/v1/orders",
             consumes = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<OrderView> create(
    @Valid @RequestBody CreateOrderRequest request
) {
    OrderView created = orderService.create(request);
    return ResponseEntity
        .created(URI.create("/v1/orders/" + created.id()))
        .body(created);
}
~~~

| Body | Error Stage | Common Exception |
|---|---|---|
| `{"productId":` | Invalid JSON syntax | `HttpMessageNotReadableException` |
| `{"productId":"SKU","quantity":"abc"}` | Jackson cannot convert to `Integer` | `HttpMessageNotReadableException` with Jackson cause |
| Missing body when `@RequestBody` is required | No readable content | `HttpMessageNotReadableException` |
| `{"productId":" ","quantity":0}` | Object deserializes, but constraints fail | `MethodArgumentNotValidException` |
| `Content-Type: text/plain` for JSON-only endpoint | Unsupported content type | `HttpMediaTypeNotSupportedException`, typically **415** |

Type errors in JSON typically become `HttpMessageNotReadableException`, **distinct from** `MethodArgumentTypeMismatchException` for query/path parameters. Return enough field/type details to fix the error without exposing raw bodies or stack traces.

### 4.3. Successful Deserialization Says Nothing About Business Rules

Jackson may create an object with `quantity=10` and Bean Validation may pass `@Min(1)`, yet the product only permits buying at most 5 units due to allocation policy or stock. This is a **business rule depending on system data**, which must be checked by the service/repository inside a transaction rather than hardcoded into `@Min`.

## 5. Validation: Properly Typed Objects Violating Data Contracts

### 5.1. What Does Bean Validation Guarantee?

When `@Valid @RequestBody CreateOrderRequest` is processed, Spring MVC can invoke Bean Validation after Jackson constructs the object. Common constraints:

| Constraint | Used For | Failing Example |
|---|---|---|
| `@NotNull` | Must have a non-null value | `quantity=null` |
| `@NotBlank` | String not solely whitespace | `productId="   "` |
| `@Min(1)`, `@Max(100)` | Numeric bounds | `quantity=0` |
| `@Size(min=...,max=...)` | Length/collection size | Note too long |
| `@Pattern(regexp=...)` | Agreed string syntax | Reference code wrong format |
| `@Email` | Standard email syntax check | `email="not-an-email"` |
| `@Valid` on child object | Nested validation | `address.city` empty |

This validation fits **data contracts independent of database state** and does not check access permissions. `@NotNull` on primitive `int` is unhelpful when distinguishing “omitted” from zero; use `Integer` + `@NotNull` for clearer errors.

~~~java
record ShippingAddress(
    @NotBlank String city,
    @NotBlank String street
) {}

record NewOrderRequest(
    @NotBlank String productId,
    @NotNull @Min(1) @Max(100) Integer quantity,
    @Valid @NotNull ShippingAddress address
) {}
~~~

If `address=null`, `@NotNull` on address reports an error. If `address.city=""`, `@Valid` ensures nested fields are checked. Without `@Valid` on the nested property, do not assume child object constraints will run.

### 5.2. DTO Validation Differs from Method Validation

Two cases to distinguish:

~~~java
// DTO/body validation: MethodArgumentNotValidException is typical.
ResponseEntity<OrderView> create(
    @Valid @RequestBody NewOrderRequest body
) { /* ... */ }

// Constraint directly on method parameter:
List<OrderView> list(
    @RequestParam(defaultValue = "20") @Min(1) @Max(100) int limit
) { /* ... */ }
~~~

With Spring Framework **6.1+**, MVC includes **built-in method validation**; constraints directly on method parameters can lead to `HandlerMethodValidationException`. In other configurations, `@Validated`/AOP may raise a different exception such as `ConstraintViolationException`. When catching these, align with your exact **Framework version and actual validation mechanism**.

Annotations alone are not enough: you need a Bean Validation provider (typically `spring-boot-starter-validation`), proper method validation setup, and a `limit=1000` test. On Spring MVC 6.1+, class-level `@Validated` can switch validation onto the AOP path.

### 5.3. Cross-Field Checks and Processing Order

For example, `startDate <= endDate` is validation depending on **two fields within the same request**; a class-level constraint/custom validator can handle this. However, “end date must precede the tenant's current closing cutoff” touches business state; keep that check in the service alongside authoritative data.

Do not expose raw annotation exception messages (which might contain internal class names or sensitive values) directly in the error body. Return **field/path and stable error codes** with appropriate translated messages, never the full request object.

## 6. Business Errors: Valid Data, Invalid Operation

### 6.1. An Operation Can Be Rejected After Validation

Client sends:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "productId": "SKU-21",
  "quantity": 2,
  "address": {"city":"Hà Nội","street":"10 Phố Huế"}
}
~~~

JSON is valid, the object builds cleanly, and every DTO constraint passes. The service still must check:

- Is the principal authorized to create orders for the active tenant?
- Does product `SKU-21` exist **within the visible scope**?
- Is the product active, within limits, and sufficiently stocked?
- Has the cart/checkout session already been processed?
- Is the same `Idempotency-Key` a retry of the same intent or reused with a different payload?

These questions cannot be answered by conversion or `@NotBlank`. The service must read **authoritative state at execution time** and use transactions/constraints to handle races. Never check stock once in the controller and assume it remains true after another transaction buys it out.

### 6.2. Defining Meaningful Domain Exceptions

~~~java
public class ProductUnavailableException extends RuntimeException {
    public ProductUnavailableException() {
        super("Product cannot be ordered now");
    }
}

public class OrderAlreadySubmittedException extends RuntimeException {
    public OrderAlreadySubmittedException() {
        super("Order already submitted");
    }
}
~~~

Avoid throwing `IllegalArgumentException` for all domain errors: it is easily confused with programming bugs or input conversion errors and hard to map to the right status. **Dedicated exceptions or strongly typed domain results** keep contracts stable without coupling controllers to arbitrary message strings.

### 6.3. 409, 422, 404, and 403: Choose by Semantics

| Situation | Appropriate Status | Rationale |
|---|---|---|
| JSON/constraint data violates input contract | **400** | Client must fix syntax/values |
| Order is `PAID`, request tries to revert to `DRAFT` | **409 Conflict** | Conflicts with **current state** |
| Item in cart went out of stock after client read it | **409** or **422** per API contract | Business rule cannot be satisfied; describe remediation |
| Understandable content violating state-independent invariant | **422** if chosen and documented by API | Not a deserialization error; no universal rule across all domains |
| Resource does not exist or is hidden | **404 Not Found** | Prevent cross-tenant IDs from acting as an existence oracle |
| Authenticated user may know resource exists but lacks write permission | **403 Forbidden** | Insufficient permissions |
| No valid credentials | **401 Unauthorized** | Usually paired with appropriate `WWW-Authenticate` |
| `If-Match` sent but stale | **412 Precondition Failed** | Failure of an **HTTP precondition** |
| API requires `If-Match` but request omits it | **428 Precondition Required** | Policy mandates precondition |

**409 is not for every DB error.** Unique constraints may map to 409 when representing a business conflict; foreign key bugs or schema drift, deadlocks, and DB outages must be handled by cause rather than blindly mapped to 409.

### 6.4. Concurrency Errors Must Be Caught at the Write Point

Suppose two transactions both read order version 7 and both attempt a state transition. Both pass `if (status == DRAFT)` in the service, yet **only one** commits if using `@Version`, locking, or an appropriate CAS SQL update:

~~~sql
UPDATE orders
SET status = 'SUBMITTED',
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
~~~

If affected rows equals 0, re-check **within the authorized scope** to distinguish invisible resource, wrong version, and domain state. If the client sent `If-Match` and the condition failed, **412** is typically right; if a business command had no HTTP precondition and state forbids it, **409** is typically right. `ObjectOptimisticLockingFailureException` from Spring Data/JPA must not be hard-mapped to a single status across all endpoints: it depends on the precondition contract.

### 6.5. Database Errors Must Not Be Exposed Verbatim

Never return table/constraint names, SQL, stack traces, or driver messages like “duplicate key violates unique index ...” to clients. Map to a meaningful business `code`, such as `ORDER_REFERENCE_ALREADY_EXISTS`, after identifying the specific handleable constraint. Internal logs need a correlation ID and enough non-sensitive context to investigate, without logging raw tokens or full personal payloads.

## 7. Standardizing HTTP Errors with Problem Details

Instead of each controller returning ad-hoc error bodies, an API can use **RFC 9457 Problem Details** with media type `application/problem+json`. Standard fields are `type`, `title`, `status`, `detail`, `instance`; applications can add extensions such as `code` and `invalidParams`.

### 7.1. Two Different Error Causes, Same 400

**Query parameter conversion error:**

~~~http
GET /v1/orders?page=abc HTTP/1.1

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-parameter",
  "title": "Invalid parameter",
  "status": 400,
  "code": "INVALID_PARAMETER",
  "detail": "Tham số page phải là số nguyên."
}
~~~

**Request body Bean Validation error:**

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"productId":" ","quantity":0}

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Validation failed",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "invalidParams": [
    {"name":"productId","code":"NotBlank"},
    {"name":"quantity","code":"Min"}
  ]
}
~~~

Both responses carry status **400**, yet `code` tells the client whether to fix **parameter syntax/type** or **field values**. Field names in `invalidParams` must be public contract names, not sensitive internal paths. `detail` can be localized for users; clients **should not parse text** to determine error types.

### 7.2. Spring @RestControllerAdvice

The code below illustrates mapping for **Spring Boot 3 / Spring Framework 6.1+**. Routine imports are omitted. This is a standalone handler **not extending `ResponseEntityExceptionHandler`** to avoid conflicts between custom handlers and superclass handlers.

~~~java
@RestControllerAdvice
class ApiProblemHandler {

    @ExceptionHandler(MissingServletRequestParameterException.class)
    ResponseEntity<ProblemDetail> missingQuery(
            MissingServletRequestParameterException ex) {
        return error(HttpStatus.BAD_REQUEST, "MISSING_PARAMETER",
            "Missing required parameter: " + ex.getParameterName());
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    ResponseEntity<ProblemDetail> conversion(
            MethodArgumentTypeMismatchException ex) {
        return error(HttpStatus.BAD_REQUEST, "INVALID_PARAMETER",
            "Invalid data type for: " + ex.getName());
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> unreadableBody(
            HttpMessageNotReadableException ex) {
        return error(HttpStatus.BAD_REQUEST, "INVALID_JSON_BODY",
            "Cannot read request body according to required schema.");
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidBody(
            MethodArgumentNotValidException ex) {
        ProblemDetail pd = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        pd.setTitle("Validation failed");
        pd.setType(URI.create(
            "https://api.example.com/problems/validation-failed"));
        pd.setProperty("code", "VALIDATION_FAILED");
        pd.setProperty("invalidParams",
            ex.getBindingResult().getFieldErrors().stream()
                .map(f -> Map.of(
                    "name", f.getField(),
                    "code", String.valueOf(f.getCode())))
                .toList());
        return ResponseEntity.badRequest()
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(pd);
    }

    @ExceptionHandler(HandlerMethodValidationException.class)
    ResponseEntity<ProblemDetail> invalidMethodArgument(
            HandlerMethodValidationException ex) {
        return error(HttpStatus.BAD_REQUEST, "VALIDATION_FAILED",
            "One or more parameters failed constraints.");
    }

    @ExceptionHandler(OrderAlreadySubmittedException.class)
    ResponseEntity<ProblemDetail> orderConflict(
            OrderAlreadySubmittedException ex) {
        return error(HttpStatus.CONFLICT, "ORDER_ALREADY_SUBMITTED",
            "Order has already been submitted and cannot be resubmitted.");
    }

    private ResponseEntity<ProblemDetail> error(
            HttpStatus status, String code, String detail) {
        ProblemDetail pd =
            ProblemDetail.forStatusAndDetail(status, detail);
        pd.setType(URI.create(
            "https://api.example.com/problems/"
            + code.toLowerCase(Locale.ROOT).replace('_', '-')));
        pd.setProperty("code", code);
        return ResponseEntity.status(status)
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(pd);
    }
}
~~~

`HandlerMethodValidationException` targets MVC method validation on Spring Framework 6.1+. If a project uses older Boot/Framework or AOP validation, the exception type may differ; adjust handlers to the version and test. Add imports for `ProblemDetail`, `HttpStatus`, `ResponseEntity`, `URI`, `Locale`, `Map`, Spring MVC exceptions, and defined domain exceptions.

This handler does not yet cover `MissingRequestHeaderException`, `HttpMediaTypeNotSupportedException`, `BindException`, security errors, optimistic locking, or infrastructure failures; **those paths must be added per actual contract**. Never write a catch-all returning 400, as it hides bugs and infrastructure outages.

### 7.3. Error Taxonomy and Internal Logs

Align **HTTP statuses** (400/403/404/409/412/500) with **application codes** (`INVALID_PARAMETER`, `VALIDATION_FAILED`, ...). Include a standardized `requestId`/`traceId` for lookup; system errors must return neutral messages while keeping SQL/stack traces in protected logs.

## 8. Security: Validation Does Not Replace Authorization

Suppose a user sends `GET /v1/orders/{uuid}` with a valid UUID: that is **successful conversion**, not permission to view the order. Likewise, `@NotBlank String tenantId` only confirms tenant ID is non-empty, not that the tenant belongs to the principal.

**Safe reasoning order:** authenticate the principal; determine tenant/scope from a trusted source; query the resource within that scope; check permissions and business state; only when authorized, return an error that might reveal resource state. If an ID belongs to another tenant, APIs typically return a **neutral 404** instead of 409 “order already paid,” because 409 reveals the order exists.

Security filters can reject requests before the controller. `@RestControllerAdvice` does not automatically define `401/403` filter bodies; configure `AuthenticationEntryPoint` and `AccessDeniedHandler` if unified Problem Details are needed. Never enable `permitAll` to “fix” an error.

For untrusted request bodies, limit upload size, JSON depth, unknown fields, and rate limits at the gateway/app. Never bind database entities directly; validate DTOs, and **re-check authorization when writing**. In particular, uniqueness/inventory/state depend on transactions: Bean Validation cannot prevent two concurrent requests from racing to write the same resource.

## 9. Testing: Prove Every Error Branch

### 9.1. HTTP Test Matrix

| Test | Request/Scenario | Expectation |
|---|---|---|
| E01 | Missing required `page` | **400**, `MISSING_PARAMETER` |
| E02 | `page=abc` when Java expects `int` | **400**, `INVALID_PARAMETER` |
| E03 | `/orders/not-a-uuid` | **400** if route matches and UUID conversion fails |
| E04 | `Content-Type: text/plain` to JSON-only endpoint | **415 Unsupported Media Type** |
| E05 | JSON missing a closing brace | **400**, `INVALID_JSON_BODY` |
| E06 | `quantity="xyz"` when DTO expects `Integer` | **400**, deserialization error |
| E07 | `quantity=0`, `productId=" "` | **400**, `VALIDATION_FAILED` and field errors |
| E08 | `limit=1000` violating method constraint | **400** after configuring method validation properly |
| E09 | Valid payload but order already SUBMITTED | **409**, `ORDER_ALREADY_SUBMITTED` |
| E10 | Stale `If-Match` on PATCH | **412**; no side effects |
| E11 | Tenant B user calls tenant A order | **404** neutral, does not reveal status |
| E12 | Missing/expired token; insufficient permission | **401/403** via Spring Security |
| E13 | DB outage during processing | Appropriate **5xx**, not mapped to validation 400 |
| E14 | Two concurrent update requests | No lost update; status per precondition/domain contract |

### 9.2. MockMvc with Invalid Data Across Three Layers

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ApiErrorContractTest {
    @Autowired MockMvc mvc;

    @Test
    void wrongQueryTypeIsConversionError() throws Exception {
        mvc.perform(get("/v1/orders").param("page", "abc")
                .with(jwt()))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_PARAMETER"));
    }

    @Test
    void malformedJsonIsNotBeanValidationError() throws Exception {
        mvc.perform(post("/v1/orders")
                .with(jwt())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_JSON_BODY"));
    }

    @Test
    void validJsonWithBadFieldsTriggersValidation() throws Exception {
        mvc.perform(post("/v1/orders")
                .with(jwt())
                .contentType(MediaType.APPLICATION_JSON)
                .content(
                    "{\"productId\":\" \",\"quantity\":0}"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
            .andExpect(jsonPath("$.invalidParams").isArray());
    }
}
~~~

Tests use Spring Security Test `jwt()`, which only simulates an authorized principal; it **does not verify real JWT signatures/issuer/audience**. Service/repository fixtures, JUnit/MockMvc imports, and the DTOs/handlers from the examples are needed. If the API requires `Idempotency-Key`, tests must supply a valid header to **reach the intended layer**. For business errors, use explicit domain-state fixtures; besides HTTP status, assert **database unchanged** and no sensitive information leaked in responses.

### 9.3. Testing Transaction and Security Boundaries

Test lost updates/unique constraints with two concurrent transactions against a production-equivalent database; check rollbacks and outcomes. Test `401/403` from filters separately, and compare runtime responses against OpenAPI to detect drift.

## 10. Error Classification Exercise

**Problem:** endpoint `PATCH /v1/orders/{orderId}` receives JSON `{"quantity":...}`, uses `@Valid`, `If-Match`, and checks that order status is DRAFT. Identify the **error layer and status** for each case:

1. `orderId=hello`, controller expects `UUID`.
2. Body `{"quantity":"two"}` with an `Integer` field.
3. Body `{"quantity":0}`, DTO has `@Min(1)`.
4. Body `{"quantity":2}` valid, but order is already PAID.
5. Valid body, order is DRAFT, but `If-Match` is stale.
6. Valid UUID, but belongs to an order in another tenant.

**Reference answers:**

| Case | Root-Cause Layer | Outcome |
|---|---|---|
| 1 | Path **conversion** | **400** if route matches |
| 2 | JSON **deserialization/conversion** | **400** |
| 3 | **Bean Validation** | **400** per example contract |
| 4 | **Domain state conflict** | **409** |
| 5 | **HTTP precondition** | **412** |
| 6 | **Authorization/visibility** | **Neutral 404** per policy, not 409 revealing state |

**Follow-up question:** if two requests both pass validation and both decrement stock, can `@Min` prevent negative inventory? **No.** That is an invariant depending on shared state; enforce it at the database/transaction level via CAS or appropriate locking, and map conflicts meaningfully.

## 11. Design Checklist and References

- [ ] Distinguish **routing/binding**, **conversion/deserialization**, **validation**, and **domain rules** in both code and docs.
- [ ] Missing params, wrong types, malformed JSON, and failed constraints have distinct `code` values and consistent statuses.
- [ ] Do not confuse JSON type errors with query/path `MethodArgumentTypeMismatchException`.
- [ ] `@Valid` and method validation are enabled and tested for your exact Spring version.
- [ ] Domain exceptions have clear semantics; do not map every `DataIntegrityViolationException` to 409.
- [ ] HTTP preconditions 412/428 are separated from business conflicts 409.
- [ ] `ProblemDetail` uses a stable schema without leaking SQL, tokens, raw bodies, or stack traces.
- [ ] Authentication/authorization and tenant isolation have dedicated tests; never use Bean Validation for access control.
- [ ] Transactions/CAS/unique constraints prevent races rather than relying on service pre-checks alone.
- [ ] OpenAPI documents actual responses/errors; MockMvc tests successes, failures, and side effects.

**Further reading:** [Spring MVC validation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-validation.html), [Method arguments](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/arguments.html), [Spring MVC exception handling](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-exceptionhandler.html), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).

**Conclusion:** binding maps HTTP input to parameters/objects; conversion and JSON deserialization build typed data; validation checks constraints; and the domain service decides whether the operation is valid given **current state and permissions**. Placing checks at the right layer, mapping HTTP statuses/Problem Details consistently, and verifying with MockMvc and database concurrency tests yields usable, secure, and maintainable APIs.
