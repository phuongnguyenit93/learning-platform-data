# @Valid, @Validated, and Method Validation

A client sends `POST /api/v1/orders` with `quantity = -2`. Spring can return `400 Bad Request` right after reading the JSON, **before entering the controller**. However, if the same `@Positive` condition is placed on a `@RequestParam` parameter, the validation flow and exception type can differ. When `@Validated` is placed on a service, calls passing through the Spring proxy are validated via AOP; internal calls within the same object can bypass this mechanism.

Understanding these boundaries ensures an API does not merely “have annotations” but actually rejects invalid input, avoids data leaks, and returns consistent HTTP codes. This lesson belongs to the **Spring Data and Errors** chapter of the **INTEGRATION_API_REST** module, connecting Bean Validation with resource design, HTTP methods/statuses, OpenAPI contracts, authentication/authorization, and Java/Spring testing.

Examples use **Java 17, Jakarta Validation, Spring Boot 3/Spring MVC**. Specifically, *built-in MVC method validation* is described for **Spring Framework 6.1 and later** (commonly seen from Spring Boot 3.2). For Spring Framework 6.0/older Boot versions, check the actual AOP mechanism and exception types; do not assume 6.1 exception names apply to every project.

## 1. Three Different Questions: Data, Authorization, and Business Logic

| Question | Example | Responsible Layer | Typically Suitable HTTP Status |
|---|---|---|---|
| Does the data match **local shape/constraints**? | `quantity > 0`, non-blank SKU, basic email format | Jakarta Bean Validation + MVC | `400` per illustrative contract |
| Is the caller authorized to perform this operation on this resource? | Tenant A actor modifies tenant B order | Spring Security + service authorization | `401`, `403`, or hiding `404` |
| Does the system state allow the operation? | Cannot cancel shipped order; insufficient inventory | Service/domain + database constraints/transactions | `409` or appropriate business code |

**Boundary:** Bean Validation does not replace authorization, domain policies, or database transactions.

### 1.1. Distinguishing @Valid and @Validated in One Sentence

- **`@Valid`** belongs to **Jakarta Validation**: marks an object to be validated, notably enabling **cascaded validation** for nested properties/elements; defaults to the **Default** group when no other group is specified.
- **`@Validated`** belongs to **Spring**: provides **validation hints/groups** and, when placed on a suitable Spring bean type, can enable **method validation via an AOP proxy**. Having an annotation does not mean placing it anywhere immediately invokes a validator.
- **Constraints** such as `@NotBlank`, `@Min`, `@Positive`, `@Email`, and `@Size` define validation rules. **`@Valid` by itself does not mean “all fields must be non-null.”**

## 2. Components Running When a REST Request Arrives

```mermaid
flowchart TD
    A[HTTP request] --> S[Servlet filters + Spring Security]
    S --> P{Authenticated / route authorized?}
    P -- No --> E1[401 / 403, controller does not run]
    P -- Yes --> M[DispatcherServlet + HandlerMapping]
    M --> B[Argument resolver + JSON converter]
    B --> V{Binding and Bean Validation}
    V -- Invalid --> E2[400 or mapped MVC error]
    V -- Valid --> C[Controller]
    C --> D[Service: resource authorization + domain rules]
    D --> R{Business logic and database valid?}
    R -- No --> E3[403/404, 409, 412 or appropriate 5xx]
    R -- Yes --> OK[201/200/204 + response body]
```

The diagram shows a common flow and does not claim every error happens in this exact order. For instance, JSON errors may be caught by the converter before validation; unsupported methods and media types may be rejected during handler selection; **return value** method validation runs after the controller and may report a server-side error.

When no token is present, the API can return `401` **before** inspecting the body. Therefore, to genuinely test `@Valid`, send valid credentials or mock authentication properly. Do not attribute every `400` to Bean Validation: malformed JSON, unparseable path UUIDs, or missing/wrong-type query parameters also commonly return 400 due to **binding/conversion**.

## 3. Configuring Jakarta Validation for Spring Boot

Spring Boot 3 uses the `jakarta.validation.*` namespace rather than `javax.validation.*` from older projects. With Web MVC and Bean Validation starters:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

This is an **illustrative Gradle snippet**; actual dependency versions are managed by the project's Spring Boot BOM/plugin. The validation starter brings in a compatible provider (usually Hibernate Validator). Having annotations **without a provider/activation mechanism** prevents checks from running as expected; test behavior rather than just checking imports.

### 3.1. Choosing Type-Appropriate Constraints

| Constraint | Used With | Notes |
|---|---|---|
| `@NotNull` | Any reference object | Does not ensure a String has content; null `Integer` differs from `0` |
| `@NotBlank` | `CharSequence` | Rejects null, empty, or whitespace-only strings |
| `@NotEmpty` | String, collection, map, array per spec | Does not guarantee each element is valid |
| `@Size(min,max)` | String, collection, array/map | Do not use instead of `@Min` for numeric value comparison |
| `@Positive`, `@Min`, `@Max` | Supported numeric types | Checks value range; nullable values may still pass without `@NotNull` |
| `@Email` | String | Checks syntax at validator level; **does not prove the address exists** |
| `@Pattern` | String | Checks format; does not grant authorization or replace parameterized SQL queries |
| `@Past`, `@Future` | Supported date/time types | Depends on time reference; tests need clock control |

Do not apply `@NotBlank` to `Integer` or `@Positive` to `String`: some combinations lack a compatible validator and can cause `UnexpectedTypeException`, which is a **misconfiguration/programming bug**, not a reason to default to returning 400 to the client.

## 4. @Valid with DTOs, Records, and Nested Validation

Example order creation request:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

record AddressInput(
    @NotBlank String street,
    @NotBlank String city
) {}

record CreateOrderRequest(
    @NotBlank @Size(max = 64) String sku,
    @NotNull @Positive Integer quantity,
    @NotNull @Valid AddressInput shippingAddress
) {}
```

An invalid HTTP request:

```http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "sku": "  ",
  "quantity": -2,
  "shippingAddress": {
    "street": "",
    "city": "Hà Nội"
  }
}
```

With `@Valid @RequestBody CreateOrderRequest`, Spring MVC reads JSON into the record and validates it: `sku` is rejected by `@NotBlank`; `quantity` fails `@Positive`; `shippingAddress.street` fails `@NotBlank`. It can return 400 with normalized field paths. Which field names/paths are exposed must be part of the error contract and must not reflect sensitive data.

**Role of nested annotations:**

- `@NotNull` on `shippingAddress` requires the object to exist, while `@Valid` on that field **cascades** into `street`/`city` when the object is present.
- `@Valid` **does not forbid null by itself**. If you put only `@Valid` and omit `@NotNull`, a null value usually does not violate cascaded validation.
- For collections, you can place constraints on elements, e.g., `List<@NotBlank String> tags`, and cascade objects via `List<@Valid LineInput> lines` if the container/validation provider supports that structure.
- For partial PATCH updates, do not reuse a POST DTO that requires all fields: use a dedicated PATCH model/nullable semantics to avoid treating absent fields as errors or overwriting data.

### 4.1. Do Not Confuse Missing Values with Zero

The `quantity` field uses `Integer` instead of `int` so `@NotNull` and `@Positive` can be combined. Using primitive `int` cannot represent null on the bound object; a missing field can result in a default value depending on Jackson instantiation/binding or a parse error. Choose types and JSON settings explicitly if the API must distinguish **omitting a field** from **sending 0**.

## 5. Controller: Validation Happens Before the Method

```java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record OrderView(String id, String status) {}

@RestController
@RequestMapping("/api/v1/orders")
class OrderController {
    private final OrderService orders;
    OrderController(OrderService orders) { this.orders = orders; }

    @PostMapping(consumes = "application/json", produces = "application/json")
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request,
            Authentication principal) {
        OrderView order = orders.createAuthorized(principal, request);
        return ResponseEntity.created(
                URI.create("/api/v1/orders/" + order.id()))
            .cacheControl(CacheControl.noStore()).body(order);
    }
}
```

MVC uses an argument resolver + JSON converter (typically Jackson) to build the DTO and then validate it. If the body is invalid, the controller **is not called**: a `@Valid` failure typically raises `MethodArgumentNotValidException` (unless covered by method validation as in Section 7). JSON parsing errors happen even before the validator. `OrderService` is an abstraction and must enforce actor/tenant checks, business rules, and transactions separately; passing validation does not grant authorization or guarantee `POST` idempotency.

You can declare `BindingResult` **immediately after** the `@Valid @RequestBody` parameter so the controller inspects `errors.hasErrors()` in some situations. However, larger APIs should use `@RestControllerAdvice` to standardize errors rather than letting each handler emit ad-hoc JSON. With `@ModelAttribute`, query, and form binding, validation handling differs from JSON bodies.

## 6. @Validated and Validation Groups

Spring's `@Validated` lets you choose a **validation group** for a request DTO. Suppose creation does not accept a client-supplied ID, while updating requires an ID:

```java
import java.math.BigDecimal;
import java.util.UUID;
import jakarta.validation.constraints.*;
import org.springframework.validation.annotation.Validated;

interface OnCreate {}
interface OnUpdate {}

record ProductInput(
    @Null(groups = OnCreate.class)
    @NotNull(groups = OnUpdate.class) UUID id,

    @NotBlank(groups = {OnCreate.class, OnUpdate.class})
    String name,

    @NotNull(groups = {OnCreate.class, OnUpdate.class})
    @DecimalMin(value = "0.01", groups = {OnCreate.class, OnUpdate.class})
    BigDecimal price
) {}

@PostMapping("/products")
ResponseEntity<?> createProduct(
        @Validated(OnCreate.class) @RequestBody ProductInput input) {
    // Call service and return status per contract.
    return ResponseEntity.status(201).build();
}

@PutMapping("/products/{id}")
ResponseEntity<?> updateProduct(
        @PathVariable UUID id,
        @Validated(OnUpdate.class) @RequestBody ProductInput input) {
    // Verify path ID == body ID or omit ID from body;
    // service still checks tenant, If-Match, and business state.
    return ResponseEntity.noContent().build();
}
```

The mapping methods above are **illustrative snippets meant to live inside a controller**; pasting them outside a class does not create working endpoints. `@Validated(OnCreate.class)` runs constraints belonging to the `OnCreate` group, while update runs `OnUpdate`.

**Important trap:** constraints **without an explicit group** belong to `Default`. When running only `OnCreate` or `OnUpdate`, do not assume `Default` constraints will automatically apply alongside them. You can list groups, extend `Default`, or use a group sequence as required; verify the exact constraint set with tests. Groups select **validation policies**, not authorization roles.

When payloads differ significantly, **separate DTOs for Create/Update/Patch are usually clearer than complex groups**. Groups make sense when reusing a model with closely aligned conditions; avoid making OpenAPI schemas unable to accurately represent required fields per operation.

## 7. Method Validation on Controllers (Spring MVC 6.1+)

Example paginated GET without a JSON body:

```java
import jakarta.validation.constraints.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@GetMapping("/api/v1/orders")
List<OrderView> list(
        @RequestParam(defaultValue = "0") @Min(0) int page,
        @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
        Authentication principal) {
    return orders.listAuthorized(principal, page, size);
}
```

This is an **illustrative method to place inside a controller** with an `orders` dependency. On Spring Framework **6.1+**, constraints placed **directly on method parameters** such as `@Min @RequestParam` are checked by MVC via *built-in method validation*. When input violates them, `HandlerMethodValidationException` typically yields **HTTP 400**. When a constraint on a handler's **return value** is violated, it is a server error, typically **HTTP 500**.

| Declaration | Common Mechanism/Exception (MVC 6.1+) |
|---|---|
| Plain `@Valid @RequestBody Dto` | Per-argument validation → `MethodArgumentNotValidException` |
| `@Validated(Group.class) @RequestBody Dto` | Per-argument group validation → `MethodArgumentNotValidException`, if no other method constraints |
| `@Min @RequestParam int page` or `@NotBlank @PathVariable String code` | Method validation → `HandlerMethodValidationException` |
| Combined `@Valid` body and direct method constraint | Method validation may cover object arguments too → `HandlerMethodValidationException` |
| Constraint on controller return value | `HandlerMethodValidationException`, status 500 |
| Service bean `@Validated` via AOP | Typically `ConstraintViolationException`; some configs use `MethodValidationException` |

**Two important traps:** `@Valid` only enables cascading, not direct constraints like `@Min`; and `@Validated` **at the controller class level** can trigger AOP method validation **instead of MVC 6.1 built-in validation**. To use the new MVC mechanism, avoid placing `@Validated` on controller classes. With Spring Framework 6.0/older Boot, check the AOP method validation path separately.

Distinguish **conversion** from **constraints**: `page=abc` cannot convert to `int` and can fail with 400 at binding; `page=-1` parses successfully and then fails `@Min(0)`. Both return 400, but from different error sources.

## 8. Service Method Validation with @Validated and Spring AOP

Outside controllers, to validate **Java calls to a service bean**, `@Validated` is typically placed at the **class level** with constraints on parameters/return values:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;
import org.springframework.transaction.annotation.Transactional;

record ReserveCommand(@NotNull String sku, @Positive int quantity) {}

@Service
@Validated
public class InventoryReservationService {
    private final ReservationRepository repository;

    public InventoryReservationService(ReservationRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Reservation reserve(@NotNull @Valid ReserveCommand command) {
        // Authentication/tenant context and domain constraints must be handled separately.
        return repository.reserveAtomically(command.sku(), command.quantity());
    }
}
```

With a configured provider/`MethodValidationPostProcessor`, a Spring AOP interceptor performs method validation when another bean calls `reserve(...)` **through the proxy**—for instance, from a controller or another service via dependency injection. `@Validated` on a service does not automatically turn exceptions into HTTP 400; a violation may be a **programming bug between trusted components** rather than direct client input.

**Easy-to-miss points:**

1. **Self-invocation:** `this.reserve(...)` from another method in the same object usually **does not go through the proxy**, so AOP method validation may not run.
2. **Final/private/non-public methods:** interception depends on JDK/CGLIB proxies and how the bean is invoked; do not rely on private methods as automatically validated APIs.
3. **Interceptor ordering with transactions:** AOP advices run in configured order; do not use method validation to replace database constraints or transactions, and test rollback when errors occur.
4. **Return value violations:** `@NotNull` on a service return value is an **internal** contract; if a service returns null, do not blame the client.
5. **Direct instantiation `new InventoryReservationService(...)`** outside the Spring container has no AOP method validation.

When validating calls from **jobs, message listeners, or CLIs**, service-level validation is useful, provided annotations actually execute through the proxy or you explicitly invoke `jakarta.validation.Validator`. If business logic needs to check order state, stock levels, versions, or per-tenant quotas, enforce those with **domain policies + transactions/unique constraints**.

## 9. Boundaries of @Valid: Database, Optimistic Locking, and HTTP

Suppose two clients concurrently create products with the same SKU in a tenant. Both DTOs pass `@NotBlank`, yet only a database unique constraint accurately arbitrates **duplicates at write time**. A `SELECT exists then INSERT` pattern has a race condition. When a unique constraint is violated, the domain adapter can map it to `409 Conflict` **if the specific business rule is confirmed**, rather than assuming every `DataIntegrityViolationException` is a 409.

Similarly, JPA `@Version` is an optimistic locking mechanism, **not a validation annotation**. For a `PATCH` with a mismatched `If-Match`, `412 Precondition Failed` is usually appropriate; if the API carries a version in JSON without an HTTP precondition, the contract may choose 409. `@Validated` does not prevent lost updates by itself.

| Tool | What It Protects | What It Does Not Protect |
|---|---|---|
| Bean Validation | Local object/parameter constraints | Races, tenant authorization, cross-record logic |
| Spring Security | Credentials, coarse roles/scopes, auth mechanisms | Does not prove per-resource ownership by itself |
| Domain service | State machines, quotas, and business policies | Does not replace atomic unique constraints/locks |
| Unique constraint/transaction | Database invariants under concurrency | Does not choose the right HTTP status for every error |
| JPA `@Version`/If-Match + CAS | Prevents stale-version overwrites if implemented properly | Does not replace content validation or authorization |

## 10. Exceptions and HTTP Statuses: Do Not Conflate All Errors

| Exception/Context | Source | Behavior |
|---|---|---|
| `MethodArgumentNotValidException` | `@Valid` DTO in MVC argument resolver | 400 with Problem Details |
| `HandlerMethodValidationException` | Built-in MVC 6.1+ method validation | **400 input**, **500 return** |
| `HttpMessageNotReadableException`, type mismatch, missing query | JSON/binding/conversion | Usually 400, not Bean Validation |
| `ConstraintViolationException`, `MethodValidationException` | Service AOP or manual validation depending on config | **Do not default to 400**; distinguish client vs internal error |
| `DataIntegrityViolationException` | Database constraint/transaction | Map to 409 only when the exact business conflict is verified |
| Authentication/authorization | Spring Security + service | 401 + challenge, 403, or hiding 404 |
| Domain conflict | Resource state forbids the operation | 409; stale ETag `If-Match` is typically 412 |
| Media type, payload too large | MVC/container/proxy | 415/413; may occur outside Advice scope |

`422 Unprocessable Content` may also be chosen by a contract for understood inputs that cannot be processed. Examples in this lesson **choose 400 for input validation**, staying consistent across controllers and OpenAPI. Do not return 400 for invalid return constraints or broken databases, and do not leak raw framework exceptions to clients.

## 11. Standardizing Errors with Problem Details

RFC 9457 defines Problem Details. With Spring Framework 6.1+, a `@RestControllerAdvice` can handle the two MVC error types separately:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.http.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.method.annotation.HandlerMethodValidationException;

@RestControllerAdvice
class ValidationErrorAdvice {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidDto(
            MethodArgumentNotValidException ex) {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        p.setType(URI.create("https://api.example.com/problems/invalid-input"));
        p.setTitle("Invalid request body");
        p.setProperty("code", "INVALID_INPUT");
        p.setProperty("violations",
            ex.getBindingResult().getFieldErrors().stream()
                .map(e -> Map.of(
                    "field", e.getField(),
                    "code", "INVALID_FIELD"))
                .toList());
        return ResponseEntity.badRequest().body(p);
    }

    @ExceptionHandler(HandlerMethodValidationException.class)
    ResponseEntity<ProblemDetail> invalidMethod(
            HandlerMethodValidationException ex) {
        HttpStatusCode status = ex.getStatusCode();
        boolean clientError = status.is4xxClientError();
        ProblemDetail p = ProblemDetail.forStatus(status);
        p.setType(URI.create(clientError
            ? "https://api.example.com/problems/invalid-parameter"
            : "https://api.example.com/problems/invalid-server-response"));
        p.setTitle(clientError
            ? "Invalid request parameter" : "Internal response validation error");
        p.setProperty("code", clientError
            ? "INVALID_PARAMETER" : "INVALID_SERVER_RESPONSE");
        return ResponseEntity.status(status).body(p);
    }
}
```

Sample response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-input",
  "title": "Invalid request body",
  "status": 400,
  "code": "INVALID_INPUT",
  "violations": [
    {"field": "sku", "code": "INVALID_FIELD"},
    {"field": "quantity", "code": "INVALID_FIELD"}
  ]
}
```

`code` and `violations` are **application-defined extensions**, not required RFC 9457 fields. The advice snippet does not automatically add `Cache-Control: no-store`; configure response cache/security headers appropriately if the response must match the sample completely. Set `Content-Type: application/problem+json` via message converter/ProblemDetail support and verify in tests.

**Do not include `rejectedValue`, raw JSON, stack traces, SQL statements, or secrets in Problem Details.** You may expose controlled/i18n field paths, rule IDs, and messages. For return value errors (typically status 500), do not reflect return DTO details because that is a **server-side failure**. To handle `ConstraintViolationException` from services, determine whether it represents client input or an internal failure before mapping the status; never blindly write a handler returning 400 for every instance.

## 12. Security and Performance

- **Authorization before data:** Security filters can reject 401/403 before MVC; services must verify tenant/owner before revealing resource existence or state. A client-sent `@NotNull tenantId` does not grant access to that tenant.
- **Payload limits:** enforce limits at the gateway/Servlet and converter for large JSON, large arrays, and multipart uploads; validators generally run **after binding**, not replacing quotas/rate limits.
- **Custom validators:** avoid expensive database/network calls or non-atomic uniqueness checks. Use domain services + unique constraints/transactions for race-sensitive invariants.
- **Do not confuse format checks with safety:** `@Pattern` does not replace parameterized SQL/output encoding; `@Email` does not prove a mailbox exists.
- **Errors and logs:** expose controlled error codes/field paths, never rejectedValue, sensitive bodies, SQL, tokens, or stack traces. Log request IDs/route templates and error codes.

## 13. MockMvc: Testing the Right Validation Layer

Example for MVC 6.1+, assuming the POST and GET list controller from earlier sections, security filters, and valid actor/tenant fixtures:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderValidationApiTest {
    @Autowired MockMvc mvc;

    @Test
    void invalidNestedDtoReturns400() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                  {"sku":"","quantity":-2,
                   "shippingAddress":{"street":"","city":"Hà Nội"}}
                  """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_INPUT"));
    }

    @Test
    void invalidQueryParameterReturns400() throws Exception {
        mvc.perform(get("/api/v1/orders?page=-1&size=10")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_PARAMETER"));
    }
}
```

`jsonPath("$.code")` depends on the advice in Section 11. `jwt()` only mocks the principal and **does not verify real JWT signatures/issuer/audience/JWKS**; an integration test with a real decoder is needed. If the controller has class-level `@Validated`, exceptions and query errors can differ: verify the version and configuration before modifying tests.

| Test | What to Prove |
|---|---|
| Blank SKU body, negative quantity, null address/empty field | `@NotBlank`/`@Positive`/`@NotNull` and `@Valid` cascade work |
| Broken JSON body and page=abc | 400 from conversion, not mistaken for constraint violation |
| Create with ID; Update missing ID; Default group | `@Validated` picks the right group without implicitly running other Default rules |
| GET page=-1; invalid controller return | Input → 400; return contract failure → 500 (MVC 6.1+) |
| Service call via proxy and self-invocation | AOP validation runs or is bypassed per proxy boundary |
| Missing token, missing scope, different tenant | 401/403/404 per policy, no resource leakage |
| Two concurrent requests for unique SKU/version | DB constraint/CAS preserves invariant without relying on `@Valid` |

Beyond MockMvc, use `Validator` to test DTOs/groups, a Spring context to test AOP proxies, and a real database to test transactions/concurrency. Check **side effects and disclosed information**, not just HTTP statuses.

## 14. Exercise: Multi-Tenant Orders API

An API includes `POST /orders` (SKU, quantity, address, 201 + Location), `GET /orders?page=&size=` (0 ≤ page, 1 ≤ size ≤ 100), POST/PUT products with distinct ID rules; the ordering service uses `@Validated` and a database unique constraint.

**Tasks:** (1) write record DTOs with `@NotNull/@NotBlank/@Positive/@Valid`; (2) design `OnCreate/OnUpdate` groups or separate DTOs; (3) controller validates request body and query method parameters; (4) advice distinguishes `MethodArgumentNotValidException`/`HandlerMethodValidationException` and 500 return errors; (5) tenant authorization + unique constraint/domain conflict; (6) at least 10 tests covering malformed JSON, 401/403, groups, nested cascade, self-invocation, and races.

**Guided solution:** Bean Validation checks the input contract; Security/service checks authorization; the database arbitrates invariants under contention. Do not turn every `ConstraintViolationException` into 400, and do not place class-level `@Validated` on an MVC 6.1+ controller if you want built-in method validation.

## 15. Checklist and Reference Materials

- [ ] Verify Framework/Boot version, Jakarta namespace, and Validation provider.
- [ ] Use type-appropriate constraints; `@Valid` for cascading, `@NotNull` for required fields; nullable/primitive semantics clearly defined.
- [ ] `@Validated` groups and Default behavior tested; never use groups as roles.
- [ ] Know when MVC uses argument validation vs method validation; do not accidentally switch to controller AOP.
- [ ] `@Validated` service calls go through the proxy; test self-invocation and return constraints.
- [ ] Advice distinguishes 400 input from 500 return errors without exposing rejected values, tokens, or SQL.
- [ ] Tenant authorization, domain conflicts, DB uniqueness, and optimistic locking remain independent of `@Valid`.
- [ ] OpenAPI and MockMvc/integration tests reflect statuses, error payloads, side effects, and security.

**References:** Jakarta Validation Specification (*cascading, groups, executable validation*); Spring Framework Reference (*Validation*, *Spring MVC Method Validation*); Spring Boot Reference (*Validation*); RFC 9110 (HTTP Semantics), RFC 9457 (Problem Details). Check your Spring version before relying on `HandlerMethodValidationException`.

**Key takeaway:** **`@Valid` validates objects/cascading; `@Validated` selects groups and can enable service AOP; direct parameter/return constraints trigger method validation.** On MVC 6.1+, `MethodArgumentNotValidException` differs from `HandlerMethodValidationException`; return errors are typically 500, not 400. Distinguish validation from authorization, domain policies, and database constraints, and test at the exact point where each error arises.
