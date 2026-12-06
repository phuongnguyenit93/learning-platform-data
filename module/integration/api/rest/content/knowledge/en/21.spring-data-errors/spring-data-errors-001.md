# Jakarta Bean Validation and Constraints on DTOs

## 1. Why Does a REST API Need Data Validation Right at the Boundary?

REST clients can send JSON with missing fields, negative quantities, or invalid nested data. **Jakarta Bean Validation** declares constraints on DTOs; **Spring MVC** triggers validation at the boundary and returns structured HTTP errors.

In the **INTEGRATION_API_REST** module, this is the junction between contracts, HTTP status codes, security, and Java/Spring testing.

For example, a buyer orders two books:

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "customerId": "cus-17",
  "items": [{"sku": "BOOK-01", "quantity": 2}]
}
~~~

An invalid request:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": " ",
  "items": [{"sku": "", "quantity": 0}]
}
~~~

It can be rejected with **400 Bad Request** before creating an order, with errors attached to fields. However, verifying that **customerId exists and belongs to the caller**, **SKU is in stock**, **price is calculated by the server**, or **the order is not created twice** must be enforced at other appropriate layers, and must not be mistaken as the sole responsibility of Bean Validation.

After this lesson, learners will know how to: declare constraints, use @Valid/@Validated, handle nested DTOs and request parameters, return consistent Problem Details, protect sensitive data, and design unit/MockMvc/integration tests.

> **Remember:** Bean Validation answers “does the data satisfy the declared constraints?”, **not** “is the caller authorized?”, “does the business logic allow it?”, or “is the transaction safe when two requests run concurrently?”.

## 2. Components and Responsibilities

**Jakarta Validation API** defines annotations/Validator, while a **provider** such as Hibernate Validator executes them. **Spring MVC** binds the request and triggers validation at the entry point; **Jackson** parses JSON beforehand. **Service/domain** checks authorization, business rules, and transactions; the **database** enforces unique/FK/concurrency invariants. **OpenAPI** documents schemas/statuses so clients understand the contract; it does not enforce constraints itself.

### 2.1. Appropriate Dependencies

With a Spring Boot line using Jakarta Validation (for example Spring Boot 3.x), you typically add the starter:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

Dependency versions should be managed by the **BOM of the chosen Spring Boot line**. When upgrading to a different Boot major version, check the starter name, compatibility matrix, and corresponding Jakarta API—do not manually mix and match the latest JAR versions. With modern Spring Boot, use **jakarta.validation.\*** imports; do not use javax.validation.\* from the older Java EE era in a Jakarta application unless a library requires/supports it.

**Note:** Simply adding annotations without a proper provider/validation integration may prevent constraints from being enforced. Test actual invalid-request behavior instead of inferring it from dependencies present on the classpath.

## 3. Identifying Basic Constraints

| Annotation | Typical Target | Semantics |
|---|---|---|
| **@NotNull** | Object, wrapper Integer, enum, collection | Disallows null; empty string is still valid |
| **@NotEmpty** | String, collection, map, array | Not null and not empty; whitespace-only string may still be valid |
| **@NotBlank** | CharSequence/String | Not null, not empty, and must contain a non-whitespace character |
| **@Size(min, max)** | String/collection/array/map | Limits length or element count; does not forbid null by default |
| **@Min/@Max** | Appropriate numeric types | Integer lower/upper bound limits |
| **@Positive/@PositiveOrZero** | Number | Positive or non-negative |
| **@DecimalMin/@DecimalMax** | BigDecimal/compatible numeric types | String-based bounds for exact decimal representation |
| **@Email** | Email string | Checks address format per provider; **does not verify mailbox existence** |
| **@Pattern** | String | Must match a regular expression; does not automatically block all dangerous Unicode/paths |
| **@Past/@Future** | Supported date/time types | Compared against the validator's ClockProvider |
| **@AssertTrue/@AssertFalse** | Boolean/property method | Checks a simple boolean invariant |
| **@Valid** | Object/collection element with inner constraints | Triggers **cascaded validation**; does not forbid null by itself |

### 3.1. Commonly Confused Distinctions

~~~java
@NotNull  String a; // "" and "   " still pass @NotNull
@NotEmpty String b; // "   " passes @NotEmpty
@NotBlank String c; // "   " violates @NotBlank

@Min(1) Integer qty; // null does not violate @Min
@NotNull @Min(1) Integer requiredQty; // both null and 0 violate it
~~~

**Do not treat primitive int as sufficient to detect a missing JSON field.** When deserialization produces a default value of 0, you may not be able to distinguish “omitted” from “sent 0”. For fields that must be present, use wrapper Integer + @NotNull and an appropriate numeric constraint, combined with the JSON schema/contract.

**@Size is not a byte limit on the request body.** A 100-character Unicode string can have a UTF-8 size different from 100 bytes. You need payload limits at the HTTP gateway/server and when reading streams to prevent resource abuse.

### 3.2. Constraints Always Correspond to a Contract Message

For a product code, for example:

~~~java
@NotBlank
@Size(max = 40)
@Pattern(regexp = "[A-Z0-9][A-Z0-9_-]*")
String sku;
~~~

This contract accepts SKUs starting with an uppercase letter or digit, followed by uppercase letters, digits, underscores, or hyphens. It **does not** prove the SKU exists, belongs to an orderable catalog, or is currently permitted for sale. If the system allows Unicode or another SKU structure, replace the rule according to business requirements—do not copy the regex as a universal standard.

## 4. Input DTOs: Declaring Constraints Where Clients Can Understand Them

### 4.1. Using Java Records and Constraints on Components

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;

record OrderItemInput(
        @NotBlank @Size(max = 40) String sku,
        @NotNull @Min(1) @Max(100) Integer quantity) {}

record CreateOrderRequest(
        @NotBlank @Size(max = 64) String customerId,
        @NotEmpty @Size(max = 50)
        List<@NotNull @Valid OrderItemInput> items) {}
~~~

Cases:

| Data | Result |
|---|---|
| customerId = "cus-17", items with sku BOOK-01 and quantity 2 | Passes DTO constraints |
| customerId = "   " | Violates @NotBlank |
| items = null or [] | Violates @NotEmpty |
| items has more than 50 elements | Violates @Size(max = 50) |
| An element of items = null | Violates @NotNull on element |
| items[0].quantity = 0 | Violates @Min via nested @Valid |
| items[0].sku longer than 40 characters | Violates @Size |

**Why both @NotEmpty and @Valid?** @NotEmpty checks that the collection has at least one element; @Valid checks the constraints **inside each OrderItemInput**. Without @Valid, the collection's structural check could still pass even if quantity = 0. Container element constraints like List<@NotNull @Valid OrderItemInput> require a provider that supports this capability.

### 4.2. Separating Request DTO, Domain Model, and Response DTO

**Do not bind @RequestBody directly to a JPA entity:** clients could overwrite tenantId, price, status, or internal flags (**mass assignment**). Use a request DTO with an allowlist of fields and an explicit mapper; the server calculates prices itself and determines the tenant/owner from the authenticated identity. @NotBlank only checks the format of customerId; it **does not grant authorization** or replace DB uniqueness/transactions.

### 4.3. Create and Update May Have Different Contracts

POST order creation requires customerId/items, whereas PATCH might update only a single field; **separate DTOs** are usually clearer than complex groups. When **validation groups** are needed, use @Validated(Group.class) and test each entrypoint: constraints belonging to the Create group **do not automatically run in the Default group**.

## 5. Triggering Validation in Spring MVC

### 5.1. @Valid @RequestBody in a Controller

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderCreated(String id, String status) {}

interface CreateOrderUseCase {
    // Check tenant, customer, SKU, inventory, and idempotency in the service.
    OrderCreated create(
            Authentication caller,
            String idempotencyKey,
            CreateOrderRequest request);
}

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final CreateOrderUseCase service;

    OrdersController(CreateOrderUseCase service) {
        this.service = service;
    }

    @PostMapping(consumes = "application/json", produces = "application/json")
    ResponseEntity<OrderCreated> create(
            @Valid @RequestBody CreateOrderRequest request,
            @RequestHeader("Idempotency-Key") String key,
            Authentication caller) {

        OrderCreated created = service.create(caller, key, request);
        return ResponseEntity.created(
                URI.create("/api/orders/" + created.id()))
                .cacheControl(CacheControl.noStore())
                .body(created);
    }
}
~~~

This is an **illustrative fragment**; it requires a CreateOrderUseCase implementation, security, exception handling, and a database. When the JSON body can be parsed but violates a DTO constraint, Spring MVC typically throws **MethodArgumentNotValidException** before calling the service (with this @Valid @RequestBody usage and without handling BindingResult directly).

**Important:** If you forget @Valid on the request object, annotations inside the DTO **do not run by default at that entry point**. Conversely, @Valid on the controller **does not automatically check** idempotency, authorization, or transactions. If the Idempotency-Key header is missing in the example, Spring handles the required-header error per contract; distinguish transport/header errors from DTO constraint errors.

### 5.2. Distinguishing Parse Errors from Validation Errors

**Malformed JSON or unconvertible types** typically cause HttpMessageNotReadableException → **400**; **a parsed DTO with quantity = 0** typically causes MethodArgumentNotValidException → **400**. Unsupported Content-Type → **415**; request exceeding limits → **413**. A customer from another tenant, an idempotency key reused for a different payload, and unique constraint contention belong to **authorization/service/DB**, typically returning status **403/404/409** per contract, not DTO shape errors.

Spring MVC typically returns **400** for a failed @Valid. Only use **422** under an explicit contract distinguishing syntactically valid data that cannot be processed business-wise, accompanied by mappings and tests.

### 5.3. @RequestParam, @PathVariable, and Method Validation

Constraints do not live only in JSON bodies. For example, reading an order collection:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping("/api/orders")
PageResult list(
        @RequestParam(defaultValue = "20")
        @Min(1) @Max(100) int limit) {
    return query.findPage(limit);
}

@GetMapping("/api/orders/{id}")
OrderView get(
        @PathVariable
        @Pattern(regexp = "ord-[A-Za-z0-9_-]{1,40}")
        String id) {
    return query.findVisible(id);
}
~~~

These are **two handler fragments** requiring corresponding queries and DTOs, not standalone classes. Starting with Spring Framework 6.1, Spring MVC has **built-in method validation** for applicable cases; constraints placed directly on method parameters can lead to **HandlerMethodValidationException**. If `@Validated` is used at the controller/class level to trigger AOP method validation in some configurations, the execution path and exception type can differ. **Check your specific Spring Framework version and test actual HTTP errors** instead of assuming every violation becomes MethodArgumentNotValidException.

Choose the right constraint type: limit is a numeric parameter; id only checks **shape**, not whether the resource exists or the caller has permission. If the converter cannot parse limit=abc, that is a binding/type error, not an @Min violation.

### 5.4. How Do @Valid and @Validated Differ?

- **@Valid** belongs to Jakarta Validation, triggers validation/cascading, and uses the **Default group** unless group conversion is specified.
- **@Validated** belongs to Spring, supports passing validation groups, and in certain contexts triggers method validation via AOP.
- With standard **@Valid @RequestBody**, there is no need to scatter @Validated on every controller. In particular, class-level @Validated can route some method validation through a proxy differently from built-in MVC.

If an endpoint has separate update requirements, prefer a separate DTO, or only use groups when rules are clearly documented and all method entrypoints are tested.

## 6. Nested Validation and Multi-Field Dependent Constraints

### 6.1. Cascaded Validation

If a request has a nested object:

~~~java
record ShippingAddress(
        @NotBlank String recipient,
        @NotBlank String city,
        @NotBlank String street) {}

record ShipmentInput(
        @NotBlank String orderId,
        @NotNull @Valid ShippingAddress address) {}
~~~

An address = null is caught by @NotNull; a present address with street = "" has validation propagated into ShippingAddress by @Valid. Do not attach @Valid to every scalar field; it is intended for nested objects with constraints and container elements.

Error paths may be **address.street** or **items[0].quantity**, depending on the framework's mapping rules. The error contract must use stable paths rather than forcing clients to decode internal Java class names.

### 6.2. When a Field Is Only Valid in the Context of Another Field

Home delivery (SHIP) requires address; counter pickup (PICKUP) requires pickupPointId. Two independent @NotBlank annotations would require both, so **cross-field validation** is needed. For a simple condition:

~~~java
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;

enum DeliveryMode { SHIP, PICKUP }

record DeliveryChoice(
        @NotNull DeliveryMode mode,
        String address,
        String pickupPointId) {

    @AssertTrue(message = "Invalid delivery selection")
    public boolean isValidConfiguration() {
        if (mode == null) return true; // @NotNull handles this separately
        return switch (mode) {
            case SHIP -> address != null && !address.isBlank();
            case PICKUP -> pickupPointId != null
                           && !pickupPointId.isBlank();
        };
    }
}
~~~

This is a constraint on a **boolean property**, typically reporting the error on validConfiguration. If you need the error attached directly to address/pickupPointId, write a **custom class-level @Constraint** with **ConstraintValidator** and **ConstraintValidatorContext.addPropertyNode(...)**; test the error path. Add @NotNull @Valid when embedding DeliveryChoice in a parent DTO.

Do not call the DB or network inside a validator to check inventory, authorization, or verify a pickup point: these checks require service/domain logic, transactions, and authorization. The example rule only checks field completeness, not whether an address is real or its operational status.

## 7. Returning Consistent Validation Errors with Problem Details

A helpful response tells the client **why the request is invalid**, without exposing sensitive data, Java classes, stack traces, or database details. A contract following **Problem Details (RFC 9457)**:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "detail": "One or more request fields are invalid",
  "code": "VALIDATION_FAILED",
  "invalidParams": [
    {"name": "customerId", "reason": "must not be blank"},
    {"name": "items[0].quantity", "reason": "must be greater than or equal to 1"}
  ]
}
~~~

**type, title, status, detail, instance** are Problem Details members with standard semantics; **code and invalidParams** are API-defined *extension members*. Avoid letting the frontend rely on reason strings that may be translated or contextualized; a stable code and well-contracted field path are more reliable. Do not echo the entire rejectedValue in the error response.

### 7.1. Spring MVC Handling @Valid @RequestBody Errors

Example of a global handler for **MethodArgumentNotValidException** in Spring Framework 6.x:

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation
        .ResponseEntityExceptionHandler;

@RestControllerAdvice
class ApiValidationAdvice extends ResponseEntityExceptionHandler {

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        List<Map<String, String>> errors =
            ex.getBindingResult().getFieldErrors().stream()
                .map(e -> Map.of(
                    "name", e.getField(),
                    "reason", Objects.toString(
                        e.getDefaultMessage(), "Invalid field")))
                .toList();

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setType(URI.create(
                "https://api.example.test/problems/invalid-request"));
        problem.setTitle("Invalid request");
        problem.setDetail("One or more request fields are invalid");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("invalidParams", errors);

        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

The example above focuses on **field errors**; **global/object errors** from class-level constraints not tied to a field must be added to a real mapper (or use property node creation as in Section 6). If a default constraint message contains sensitive data generated by the validator, **mask** it before sending. When building on a different Spring Boot version, verify the override signature corresponding to the Spring Framework version managed by Boot.

In multilingual environments, the provider may interpolate messages via MessageSource and locale. **Translated messages** are for humans; **machine-readable codes** must remain stable—do not use Vietnamese/English text for business branching conditions.

### 7.2. Method Validation and Other Errors Requiring Separate Handling

- Failing DTO @Valid @RequestBody typically raises **MethodArgumentNotValidException → 400**; unparseable JSON typically raises **HttpMessageNotReadableException → 400**.
- Constraints directly on method parameters can raise **HandlerMethodValidationException** with modern Spring MVC built-in method validation: **400 for input, 500 for return value**.
- With class-level @Validated/AOP or validation in service/JPA, you may encounter **ConstraintViolationException** or other exceptions; determine the source before mapping the status.

**Do not catch every ConstraintViolationException and return 400**: invariant violations on internal data or return values are server errors that must be logged and alerted. Exception signatures and method-validation activation must be verified with tests for your specific Spring version.

### 7.3. When Should 422, 409, or 412 Be Used?

- **400 Bad Request:** syntactically valid JSON request failing input constraints under common contracts; also the standard status for parse/binding errors.
- **422 Unprocessable Content:** an API may choose this for requests with valid syntax/media type that fail a defined processing rule; the boundary must be documented.
- **409 Conflict:** resource/command state conflict, e.g., the same idempotency key attached to two different payloads.
- **412 Precondition Failed:** If-Match fails during a conditional update.
- **401/403/404:** authentication, authorization, or resource existence-hiding policy.

Avoid returning 400 for everything just because “we can produce uniform error JSON.” **Accurate HTTP statuses** help retry policies, SDKs, gateway metrics, and clients handle errors properly.

## 8. Security and Performance of Validation

### 8.1. Three Non-Interchangeable Boundaries

**HTTP/gateway** blocks size, media type, and rate (413/415/429); **Bean Validation DTO** checks structure/fields; **service/domain/DB** checks authorization, state, uniqueness/concurrency. @Size(max=50) does not stop a multi-hundred-MB JSON payload **before deserialization**, so body limits must be set at the gateway/server; multipart uploads have separate limits.

### 8.2. Do Not Let Regexes and Validators Become Attack Vectors

- Avoid regexes with **catastrophic backtracking** on long strings; always pair with length limits.
- Do not make HTTP/DB calls to check authorization or inventory inside a ConstraintValidator running per item.
- Do not use @Email or @Pattern in place of identity verification, access control, or injection prevention.
- Avoid error messages containing passwords, access tokens, card numbers, stack traces, SQL, or internal table names.
- Use allowlist DTOs for client-editable fields; do not bind JPA entities directly.
- Cap the number of errors returned/logged if a payload has many items, while still indicating enough errors for the client to fix.

SQL injection requires **parameterized queries** and least-privilege DB permissions; XSS requires encoding/output policies; Bean Validation does not replace these measures.

### 8.3. Access Control Before Business Processing

For POST /api/orders, security filters must verify the token and scope. The service must verify that **customerId belongs to the caller's scope**. If a user sends a well-formatted customerId belonging to another tenant, syntactic validation may pass; **the service must still reject it** and not create an order.

An invalid request can be blocked before the service, so controller validation tests do not prove authorization. Conversely, tests using only @Valid without configuring Spring Security do not prove 401/403. **Two separate test groups plus combined integration tests** are required.

## 9. Documenting Constraints and Errors in OpenAPI

OpenAPI lets clients know required fields, limits, and error codes. Example **OAS 3.1 fragment**:

~~~yaml
paths:
  /api/orders:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201': {description: Order created}
        '400':
          description: Invalid request
          content:
            application/problem+json:
              schema: {type: object}
        '401': {description: Authentication required}
        '403': {description: Forbidden}
        '409': {description: Conflict}
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId: {type: string, minLength: 1, maxLength: 64}
        items:
          type: array
          minItems: 1
          maxItems: 50
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku: {type: string, minLength: 1, maxLength: 40}
              quantity: {type: integer, minimum: 1, maximum: 100}
~~~

This snippet intentionally omits **info, securitySchemes, Problem Details schema, and response metadata**; real APIs must declare everything required by the OAS version. **minLength: 1 does not reject whitespace-only strings like @NotBlank**; clarify semantics and test them. Annotations do not guarantee that generated OpenAPI schemas are automatically accurate.

When generating OpenAPI from Java annotations, distinguish **public HTTP constraints** from storage/internal-only constraints; do not expose entity constraints or uneditable fields in the request schema.

## 10. Testing from Constraints to HTTP

### 10.1. Unit Testing Validator Without a Server

~~~java
import jakarta.validation.Validation;
import jakarta.validation.ValidatorFactory;
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderValidationTest {
    @Test
    void rejectsNestedInvalidItem() {
        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {
            var dto = new CreateOrderRequest(
                    "cus-17", List.of(new OrderItemInput("BOOK-01", 0)));
            var errors = factory.getValidator().validate(dto);
            assertTrue(errors.stream().anyMatch(e ->
                    e.getPropertyPath().toString()
                            .contains("quantity")));
        }
    }
}
~~~

This test proves **cascaded validation** and numeric constraints. Add cases for items=null/empty, element=null, more than 50 elements, whitespace-only customerId, quantity=null, boundaries 1/100, and custom delivery constraints. Do not rely on a single valid test to conclude that all constraint branches work.

### 10.2. MockMvc Checking Status and Problem Details

Fragment inside a test with MockMvc, Spring Security test configuration, and the controller/advice above:

~~~java
mockMvc.perform(post("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.write")))
        .header("Idempotency-Key", "test-order-001")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"customerId":" ",
             "items":[{"sku":"","quantity":0}]}
            """))
    .andExpect(status().isBadRequest())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
    .andExpect(jsonPath("$.invalidParams").isArray());
~~~

Static imports for MockMvc, Spring Security Test, and result matchers are needed; the service is mocked and must **not be invoked** when the DTO is invalid. Using the **jwt() test postprocessor** only tests mocked Authentication/authority handling; it **does not prove production JWT signatures, issuer/audience, or tenant isolation**.

### 10.3. Integration/Negative Test Matrix

| Scenario | What Must Be Verified |
|---|---|
| Invalid JSON syntax/field type | 400 MALFORMED_JSON, no 500/stack trace |
| Valid JSON violating @Valid | 400 VALIDATION_FAILED, points to the right field |
| GET list limit=0 or 101 | Method parameter validation works on the exact Spring version |
| @Valid omitted from controller | Regression test must fail |
| Missing/expired token or wrong scope | 401/403, does not reach order creation |
| customerId from another tenant despite valid format | Service rejects, no record created |
| Very large request or many items | Gateway/server and @Size protect at the right layer |
| Two POSTs with the same business key | Transaction/unique constraint prevents duplicates, not just DTO |

Add response schema tests against OpenAPI, DB rollback/constraint tests, and multi-error cases; **do not assert exact translated message wording** as a machine-readable contract.

## 11. Practice Exercises

**Exercise 1 — Choosing constraints.** A required quantity field accepts only values from 1 to 100. **Answer:** Use Integer with @NotNull, @Min(1), @Max(100); do not use int if missing fields need to be detected.

**Exercise 2 — Why is @NotEmpty not enough?** customerId = "   " still passes @NotEmpty. **Answer:** Use @NotBlank (plus @Size for bounds) when whitespace-only values must not be allowed.

**Exercise 3 — Nested validation.** A DTO has List<OrderItemInput> items; items[0].quantity=0 is not caught even though @Min(1) is inside. **Answer:** Add @Valid on the container element or field/collection to cascade, along with @NotEmpty and @NotNull as needed.

**Exercise 4 — 400 or 403?** A caller sends a well-formatted customerId belonging to another tenant. **Answer:** Bean Validation does not grant authorization; the service must check ACLs and return 403/404 per policy, not treat it as a mere 400 shape error.

**Exercise 5 — Mis-mapped server error.** A return DTO violates an internal constraint, and the advice catches every ConstraintViolationException and returns 400. **Answer:** Classify the error source. Server invariant/return violations must be handled as server errors and alerted; do not blame the client.

## 12. Checklist and Conclusion

- [ ] Request DTO separated from JPA entity/response; contains only caller-submittable fields?
- [ ] @NotNull/@NotEmpty/@NotBlank and numeric bounds used with accurate semantics, including null?
- [ ] @Valid cascades into nested objects and collection elements, with size limits?
- [ ] Different Create/PATCH contracts use intentional DTOs/groups?
- [ ] Controller triggers validation and returns stable HTTP errors per contract?
- [ ] JSON parsing, method validation, business conflicts, auth, and server errors are not conflated?
- [ ] Problem Details includes field path/code without leaking rejectedValue, PII, or stack traces?
- [ ] Body size/rate limits and DB queries/authorization are protected at the proper layers?
- [ ] OpenAPI/MockMvc/unit/integration tests cover boundaries, nested data, and cross-tenant cases?

**Conclusion:** Use Jakarta Bean Validation on request DTOs, @Valid/@Validated, and consistent Problem Details to reject invalid data. Authorization, business rules, transactions, and resource limits must be protected separately, backed by HTTP and DB tests.
